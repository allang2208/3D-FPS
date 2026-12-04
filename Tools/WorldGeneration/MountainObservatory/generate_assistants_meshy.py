"""Slice approved Mountain Observatory Male Option 1 & Female Option 1 turnaround sheets
into 3 cleanly aligned 1024x1024 views (Front / 3/4 / Back) and submit BOTH in parallel to
Meshy 7.1 Multi-Image-to-3D API (2k geometry, quad topology, 45k polys, full 2K PBR GLB).

Security:
  - Reads MESHY_API_KEY strictly from environment variable (never stored on disk/logs).
  - Strips signed query strings before writing meshy_receipt.json.

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants/
    MeshyMale1/{Views,MeshyTextures,Meshy_ObsAssistantMale1_MultiView.glb,meshy_thumbnail.png,meshy_receipt.json}
    MeshyFemale1/{Views,MeshyTextures,Meshy_ObsAssistantFemale1_MultiView.glb,meshy_thumbnail.png,meshy_receipt.json}
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import socket
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import requests
from PIL import Image
from scipy.ndimage import binary_dilation, label

ENDPOINT = "https://api.meshy.ai/openapi/v1/multi-image-to-3d"
LOCAL_PROXY = "http://127.0.0.1:7897"

BASE_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants")
CONCEPT_DIR = BASE_SRC / "OutfitConcepts_R1"
REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/MountainObservatory/AssistantOutfits_R1")

JOBS = [
    {
        "key": "male",
        "sheet": CONCEPT_DIR / "male_outfit_1.jpg",
        "out_root": BASE_SRC / "MeshyMale1",
        "glb_name": "Meshy_ObsAssistantMale1_MultiView.glb",
        "texture_prompt": (
            "Photorealistic medieval-renaissance male astronomer assistant full-body standing figure in a "
            "tailored mid-thigh deep slate-indigo heavy woven wool field coat with subtle antique-brass collar "
            "and lapel embroidery, walnut-brown leather cuffs, warm charcoal-taupe double-breasted waistcoat, "
            "closed ivory-cream linen stand-collar shirt, dark walnut leather belt with snug leather scroll "
            "cylinder, pocket brass astrolabe, and leather satchel pouch, dark charcoal-navy fitted wool trousers, "
            "calf-high dark brown laced leather scholar boots, realistic matte PBR wool, waxed leather, tarnished brass"
        ),
    },
    {
        "key": "female",
        "sheet": CONCEPT_DIR / "female_outfit_1.jpg",
        "out_root": BASE_SRC / "MeshyFemale1",
        "glb_name": "Meshy_ObsAssistantFemale1_MultiView.glb",
        "texture_prompt": (
            "Photorealistic medieval-renaissance female astronomer assistant full-body standing figure in a "
            "tailored hip-length deep midnight-indigo double-breasted wool scholar bodice jacket with muted "
            "antique-gold constellation embroidery along the collar lapels and walnut-brown leather cuffs, "
            "closed ivory-cream linen collared blouse with small antique-brass star brooch, double-wrap walnut "
            "leather belt with snug leather star-journal pouch, flat brass planisphere disc, and vertical leather "
            "scroll case, structured paneled ankle-length deep navy-charcoal wool A-line skirt with subtle "
            "antique-gold geometric hem border, dark brown laced leather low-heel scholar boots, matte realistic PBR"
        ),
    },
]


def sanitize_url(url: str) -> str:
    if not url:
        return ""
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, "", ""))


def make_session() -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=1.0):
            s.proxies.update({"http": LOCAL_PROXY, "https": LOCAL_PROXY})
    except OSError:
        pass
    return s


def prepare_three_views(sheet_path: Path, out_root: Path, key: str) -> list[Path]:
    views_dir = out_root / "Views"
    views_dir.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)

    im = Image.open(sheet_path).convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.float32)

    # Sample uniform flat studio background from corners/edges
    border = np.concatenate([
        arr[:16, :16].reshape(-1, 3),
        arr[:16, -16:].reshape(-1, 3),
        arr[-16:, :16].reshape(-1, 3),
        arr[-16:, -16:].reshape(-1, 3),
    ], axis=0)
    bg = np.median(border, axis=0)
    bg_u8 = tuple(int(round(c)) for c in bg)

    dist = np.linalg.norm(arr - bg[None, None, :], axis=2)
    fg = dist > 11.0
    col_counts = fg.sum(axis=0)

    # Locate exact valley columns between the 3 side-by-side figures
    c1_lo, c1_hi = int(w * 0.28), int(w * 0.42)
    c2_lo, c2_hi = int(w * 0.58), int(w * 0.72)
    v1 = c1_lo + int(np.argmin(col_counts[c1_lo:c1_hi]))
    v2 = c2_lo + int(np.argmin(col_counts[c2_lo:c2_hi]))
    slices = [(0, v1), (v1, v2), (v2, w)]

    cleaned = []
    for a, b in slices:
        sub_rgb = np.asarray(im.crop((a, 0, b, h)), dtype=np.uint8).copy()
        sub_dist = np.linalg.norm(sub_rgb.astype(np.float32) - bg[None, None, :], axis=2)
        sub_fg = sub_dist > 11.0
        labeled, num = label(sub_fg)
        if num > 0:
            counts = np.bincount(labeled.ravel())
            counts[0] = 0
            main_id = int(np.argmax(counts))
            keep = labeled == main_id
            keep_pad = binary_dilation(keep, iterations=4)
            sub_rgb[~keep_pad] = np.array(bg_u8, dtype=np.uint8)
        fg2 = np.linalg.norm(sub_rgb.astype(np.float32) - bg[None, None, :], axis=2) > 10.0
        ys = np.where(fg2.any(axis=1))[0]
        xs = np.where(fg2.any(axis=0))[0]
        cleaned.append((sub_rgb, int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1))

    # Preserve EXACT identical vertical crown-to-sole alignment & uniform scale across all 3 views!
    y0 = max(0, min(s[2] for s in cleaned) - 8)
    y1 = min(h, max(s[4] for s in cleaned) + 8)
    span_y = y1 - y0
    max_w = max(s[3] - s[1] for s in cleaned)
    box_sz = int(max(span_y, max_w) * 1.14)

    names = ("01_front.png", "02_three_quarter.png", "03_back.png")
    out_paths = []
    thumbs = []
    for (sub_rgb, x0, _, x1, _), fn in zip(cleaned, names):
        crop_arr = sub_rgb[y0:y1, max(0, x0 - 6):min(sub_rgb.shape[1], x1 + 6), :]
        sub_im = Image.fromarray(crop_arr, mode="RGB")
        canvas = Image.new("RGB", (box_sz, box_sz), bg_u8)
        ox = (box_sz - sub_im.size[0]) // 2
        oy = (box_sz - span_y) // 2
        canvas.paste(sub_im, (ox, oy))
        sq = canvas.resize((1024, 1024), Image.Resampling.LANCZOS)
        p = views_dir / fn
        sq.save(p, optimize=True)
        out_paths.append(p)
        thumbs.append(sq.resize((340, 340), Image.Resampling.LANCZOS))

    strip = Image.new("RGB", (340 * 3, 340), bg_u8)
    for i, t in enumerate(thumbs):
        strip.paste(t, (i * 340, 0))
    strip.save(views_dir / "views_check_strip.png")
    strip.save(REV_DIR / f"views_check_{key}.png")
    print(f"[{key}] Sliced 3 aligned 1024x1024 views (v1={v1}, v2={v2}, box={box_sz}) -> {views_dir}", flush=True)
    return out_paths


def img_to_data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def download_file(sess: requests.Session, url: str, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            r = sess.get(url, timeout=(20, 180))
            r.raise_for_status()
            dst.write_bytes(r.content)
            return
        except Exception as exc:
            if attempt == 3:
                raise
            print(f"  download retry ({attempt+1}) for {dst.name}: {exc}", flush=True)
            time.sleep(4)


def run_job(job: dict, api_key: str, views_only: bool = False) -> dict:
    key = job["key"]
    out_root: Path = job["out_root"]
    out_root.mkdir(parents=True, exist_ok=True)
    view_paths = prepare_three_views(job["sheet"], out_root, key)
    if views_only:
        return {"key": key, "views": [str(p) for p in view_paths]}

    sess = make_session()
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "image_urls": [img_to_data_uri(p) for p in view_paths],
        "ai_model": "latest",
        "geometry_resolution": "2k",
        "should_remesh": True,
        "topology": "quad",
        "target_polycount": 45000,
        "symmetry_mode": "off",
        "should_texture": True,
        "enable_pbr": True,
        "texture_prompt": job["texture_prompt"],
        "target_formats": ["glb"],
    }

    t0 = time.time()
    print(f"[{key}] Submitting Meshy 7.1 multi-image-to-3d (2k quad 45k PBR)...", flush=True)
    r = sess.post(ENDPOINT, headers=headers, json=payload, timeout=(20, 120))
    if r.status_code >= 400:
        raise RuntimeError(f"[{key}] Submit HTTP {r.status_code}: {r.text[:400]}")
    res = r.json()
    task_id = res.get("result") or res.get("id")
    if not task_id:
        raise RuntimeError(f"[{key}] Missing task_id: {res}")
    print(f"[{key}] MESHY_TASK_ID={task_id}", flush=True)

    poll_url = f"{ENDPOINT}/{task_id}"
    last_st = ""
    last_p = -1
    task_data = None
    while True:
        try:
            pr = sess.get(poll_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=(20, 60))
            pr.raise_for_status()
            task_data = pr.json()
        except Exception as exc:
            print(f"[{key}] Poll transient error: {exc}, retrying...", flush=True)
            time.sleep(8)
            continue
        st = str(task_data.get("status", ""))
        prog = int(task_data.get("progress", 0) or 0)
        if st != last_st or prog != last_p:
            print(f"[{key}] [{int(time.time() - t0)}s] status={st} progress={prog}%", flush=True)
            last_st, last_p = st, prog
        if st == "SUCCEEDED":
            break
        if st in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"[{key}] Meshy {st}: {task_data.get('task_error')}")
        if time.time() - t0 > 900:
            raise TimeoutError(f"[{key}] Timed out after 900s")
        time.sleep(8)

    murls = task_data.get("model_urls") or {}
    glb_url = murls.get("glb")
    if not glb_url:
        raise RuntimeError(f"[{key}] No GLB URL in task {task_id}")

    dl_sess = make_session()
    glb_path = out_root / job["glb_name"]
    download_file(dl_sess, glb_url, glb_path)
    glb_sha = hashlib.sha256(glb_path.read_bytes()).hexdigest()
    print(f"[{key}] Downloaded GLB ({glb_path.stat().st_size:,} B, sha={glb_sha[:16]}) -> {glb_path}", flush=True)

    thumb_path = None
    if task_data.get("thumbnail_url"):
        thumb_path = out_root / "meshy_thumbnail.png"
        download_file(dl_sess, task_data["thumbnail_url"], thumb_path)
        (REV_DIR / f"meshy_thumb_{key}.png").write_bytes(thumb_path.read_bytes())

    tex_files = {}
    tex_dir = out_root / "MeshyTextures"
    for ti, tmap in enumerate(task_data.get("texture_urls") or []):
        if not isinstance(tmap, dict):
            continue
        for kind, turl in tmap.items():
            if not turl:
                continue
            ext = Path(urllib.parse.urlsplit(turl).path).suffix or ".png"
            dst = tex_dir / f"tex{ti}_{kind}{ext}"
            download_file(dl_sess, turl, dst)
            tex_files[f"tex{ti}_{kind}"] = str(dst)

    receipt = {
        "task_id": task_id,
        "endpoint": ENDPOINT,
        "ai_model": payload["ai_model"],
        "geometry_resolution": payload["geometry_resolution"],
        "topology": payload["topology"],
        "target_polycount": payload["target_polycount"],
        "symmetry_mode": payload["symmetry_mode"],
        "views": [str(p) for p in view_paths],
        "glb_path": str(glb_path),
        "glb_sha256": glb_sha,
        "glb_size_bytes": glb_path.stat().st_size,
        "thumbnail_path": str(thumb_path) if thumb_path else None,
        "textures": tex_files,
        "model_urls_sanitized": {k: sanitize_url(v) for k, v in murls.items()},
        "elapsed_sec": round(time.time() - t0, 1),
    }
    rp = out_root / "meshy_receipt.json"
    rp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[{key}] DONE in {receipt['elapsed_sec']}s -> {rp}", flush=True)
    return receipt


def main():
    views_only = "--views-only" in sys.argv
    api_key = os.environ.get("MESHY_API_KEY", "").strip()
    if not views_only and not api_key:
        raise SystemExit("MESHY_API_KEY env var required")

    results = {}
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = {ex.submit(run_job, j, api_key, views_only): j["key"] for j in JOBS}
        for fut in as_completed(futs):
            k = futs[fut]
            results[k] = fut.result()
    print(json.dumps({k: v.get("task_id", "views_only") for k, v in results.items()}, indent=2), flush=True)


if __name__ == "__main__":
    main()
