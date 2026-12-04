"""Generate Tavern Bard Candidate A 3D Head via Meshy Multi-Image-to-3D API (latest / Meshy 7.1).

Security:
  - Reads MESHY_API_KEY strictly from environment variable (NEVER hardcoded or written to disk/logs).
  - Strips signed query strings when writing provenance receipt JSON.

Inputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/BardFaceMeshy20261203/Concept/Bard_CandidateA_3View_Meshy.png
Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/BardFaceMeshy20261203/MeshyHead/
      Views/{01_front,02_right,03_back,04_left}.png + views_check_strip.png
      Meshy_Bard_CandidateA_Head_MultiView.glb
      MeshyTextures/*
      meshy_thumbnail.png
      meshy_receipt.json
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import binary_dilation, label

CONCEPT_IMG = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTavern\BardFaceMeshy20261203\Concept\Bard_CandidateA_3View_Meshy.png"
)
OUT_ROOT = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTavern\BardFaceMeshy20261203\MeshyHead"
)
VIEWS_DIR = OUT_ROOT / "Views"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTavern\BardFaceMeshy20261203\MeshyHead")
ENDPOINT = "https://api.meshy.ai/openapi/v1/multi-image-to-3d"


def prepare_clean_four_views() -> list[Path]:
    """Split 1376x768 3-panel pure-white Candidate A turnaround cleanly into 4 aligned 1024x1024 views.

    - Front (0 deg), Right Profile (90 deg), Back (180 deg), and Mirrored Left Profile (270 deg).
    - Keeps strictly the single largest connected foreground component per view so zero stray specks leak.
    - Preserves IDENTICAL vertical alignment (crown, eyes, ears, chin, bust bottom) across all 4 views.
    """
    VIEWS_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    im = Image.open(CONCEPT_IMG).convert("RGB")
    w, h = im.size
    arr = np.asarray(im)
    mask = (arr < 240).any(axis=2)
    col_counts = mask.sum(axis=0)

    v1 = 400 + int(np.argmin(col_counts[400:540]))
    v2 = 840 + int(np.argmin(col_counts[840:980]))
    slices = [(0, v1), (v1, v2), (v2, w)]

    cleaned_subs = []
    for a, b in slices:
        sub_rgb = arr[:, a:b, :].copy()
        sub_fg = (sub_rgb < 244).any(axis=2)
        labeled, num = label(sub_fg)
        if num > 0:
            counts = np.bincount(labeled.ravel())
            counts[0] = 0
            main_id = int(np.argmax(counts))
            keep = labeled == main_id
            keep_pad = binary_dilation(keep, iterations=3)
            sub_rgb[~keep_pad] = 255
        bg = (sub_rgb[..., 0] > 248) & (sub_rgb[..., 1] > 248) & (sub_rgb[..., 2] > 248)
        sub_rgb[bg] = 255

        fg2 = (sub_rgb < 245).any(axis=2)
        ys = np.where(fg2.any(axis=1))[0]
        xs = np.where(fg2.any(axis=0))[0]
        cleaned_subs.append((sub_rgb, int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1))

    y0 = max(0, min(s[2] for s in cleaned_subs) - 4)
    y1 = min(h, max(s[4] for s in cleaned_subs) + 4)
    span_y = y1 - y0
    max_w = max(s[3] - s[1] for s in cleaned_subs)
    box_sz = int(max(span_y, max_w) * 1.22)

    names = ["01_front.png", "02_right.png", "03_back.png"]
    out_paths: list[Path] = []
    imgs: list[Image.Image] = []
    for (sub_rgb, x0, _, x1, _), fn in zip(cleaned_subs, names):
        crop_arr = sub_rgb[y0:y1, max(0, x0 - 4):min(sub_rgb.shape[1], x1 + 4), :]
        sub_im = Image.fromarray(crop_arr, mode="RGB")
        canvas = Image.new("RGB", (box_sz, box_sz), (255, 255, 255))
        ox = (box_sz - sub_im.size[0]) // 2
        oy = (box_sz - span_y) // 2
        canvas.paste(sub_im, (ox, oy))
        sq = canvas.resize((1024, 1024), Image.Resampling.LANCZOS)
        p = VIEWS_DIR / fn
        sq.save(p, optimize=True)
        out_paths.append(p)
        imgs.append(sq)

    # Mirror 90-deg Right Profile -> 90-deg Left Profile for complete 360-deg geometric lock
    left_sq = ImageOps.mirror(imgs[1])
    p_left = VIEWS_DIR / "04_left.png"
    left_sq.save(p_left, optimize=True)
    out_paths.append(p_left)
    imgs.append(left_sq)

    strip = Image.new("RGB", (256 * 4, 256), (242, 242, 242))
    for i, c in enumerate(imgs):
        strip.paste(c.resize((256, 256), Image.Resampling.LANCZOS), (i * 256, 0))
    strip_p = VIEWS_DIR / "views_check_strip.png"
    strip.save(strip_p)
    strip.save(REVIEW_DIR / "views_check_strip.png")
    print(f"PREPARED 4 clean aligned views (box={box_sz} -> 1024) in {VIEWS_DIR}", flush=True)
    return out_paths


def img_to_data_uri(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def api_request(method: str, url: str, api_key: str, payload: dict | None = None, retries: int = 5) -> dict:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "User-Agent": "FPSGAME-MeshyClient/1.0",
    }
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    last_err = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            if e.code >= 500 and attempt + 1 < retries:
                time.sleep(3 * (attempt + 1))
                last_err = RuntimeError(f"HTTP {e.code} on {method} {url}: {body}")
                continue
            raise RuntimeError(f"HTTP {e.code} on {method} {url}: {body}") from e
        except Exception as e:
            last_err = e
            if attempt + 1 < retries:
                time.sleep(3 * (attempt + 1))
                continue
            raise
    raise last_err


def download_file(url: str, dst: Path, retries: int = 5) -> None:
    res = subprocess.run(
        ["curl.exe", "-fsSL", "--retry", str(retries), "--retry-delay", "2", "-o", str(dst), url],
        capture_output=True,
        text=True,
    )
    if res.returncode == 0 and dst.is_file() and dst.stat().st_size > 0:
        return
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "FPSGAME-MeshyClient/1.0"})
            with urllib.request.urlopen(req, timeout=180) as resp:
                dst.write_bytes(resp.read())
            return
        except Exception:
            if attempt + 1 >= retries:
                raise
            time.sleep(3 * (attempt + 1))


def sanitize_url(url: str | None) -> str | None:
    if not url:
        return None
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def main() -> None:
    view_paths = prepare_clean_four_views()
    if "--views-only" in sys.argv:
        return

    api_key = os.environ.get("MESHY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("MESHY_API_KEY environment variable is not set!")

    image_uris = [img_to_data_uri(p) for p in view_paths]

    payload = {
        "image_urls": image_uris,
        "ai_model": "latest",
        "geometry_resolution": "2k",
        "should_remesh": True,
        "topology": "quad",
        "target_polycount": 35000,
        "symmetry_mode": "off",
        "should_texture": True,
        "enable_pbr": True,
        "texture_prompt": (
            "Photorealistic 24-year-old European medieval young male tavern bard head and bare neck, "
            "clean-shaven refined masculine jawline and sculpted cheekbones, straight European nose, "
            "clear deep-set steel-blue eyes and natural dark walnut eyebrows, calm neutral closed lips, "
            "rich dark walnut-brown medium wavy hair swept cleanly back behind fully uncovered bare ears "
            "and tapering neatly at the nape above the lower neck, natural healthy fair matte skin with "
            "fine realistic pores, soft even shadowless diffuse albedo"
        ),
        "target_formats": ["glb"],
    }

    existing_task = None
    for i, arg in enumerate(sys.argv):
        if arg == "--poll-task" and i + 1 < len(sys.argv):
            existing_task = sys.argv[i + 1].strip()

    if existing_task:
        task_id = existing_task
        print(f"RESUMING EXISTING MESHY_TASK_ID={task_id}", flush=True)
    else:
        print(
            f"SUBMITTING Meshy Multi-Image-to-3D: views={len(image_uris)} ai_model={payload['ai_model']} "
            f"geom_res={payload['geometry_resolution']} topology={payload['topology']} "
            f"poly={payload['target_polycount']} sym={payload['symmetry_mode']} pbr={payload['enable_pbr']}",
            flush=True,
        )
        try:
            res = api_request("POST", ENDPOINT, api_key, payload)
        except RuntimeError as e:
            msg = str(e)
            print(f"PRIMARY_SUBMIT_ERROR: {msg}", flush=True)
            if "400" in msg or "422" in msg:
                fallback = dict(payload)
                fallback.pop("geometry_resolution", None)
                fallback.pop("target_formats", None)
                print("RETRYING without optional geometry_resolution/target_formats...", flush=True)
                res = api_request("POST", ENDPOINT, api_key, fallback)
            else:
                raise

        task_id = res.get("result") or res.get("id")
        if not task_id:
            raise RuntimeError(f"Unexpected submit response (no task_id): {res}")
        print(f"MESHY_TASK_ID={task_id}", flush=True)

    poll_url = f"{ENDPOINT}/{task_id}"
    start_t = time.time()
    last_status = ""
    last_prog = -1
    task_data = None

    while True:
        task_data = api_request("GET", poll_url, api_key)
        status = str(task_data.get("status", ""))
        prog = int(task_data.get("progress", 0) or 0)
        if status != last_status or prog != last_prog:
            elapsed = int(time.time() - start_t)
            print(f"MESHY_POLL [{elapsed}s] status={status} progress={prog}%", flush=True)
            last_status = status
            last_prog = prog
        if status == "SUCCEEDED":
            break
        if status in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"Meshy task {task_id} ended with status={status}: {task_data.get('task_error')}")
        if time.time() - start_t > 900:
            raise TimeoutError(f"Meshy task {task_id} timed out after 900s (last status={status} {prog}%)")
        time.sleep(8)

    model_urls = task_data.get("model_urls") or {}
    glb_url = model_urls.get("glb")
    if not glb_url:
        raise RuntimeError(f"No GLB URL in succeeded task {task_id}: keys={list(model_urls.keys())}")

    glb_path = OUT_ROOT / "Meshy_Bard_CandidateA_Head_MultiView.glb"
    download_file(glb_url, glb_path)
    glb_sha = hashlib.sha256(glb_path.read_bytes()).hexdigest()
    print(f"DOWNLOADED GLB: {glb_path} ({glb_path.stat().st_size} bytes, sha256={glb_sha[:16]}...)", flush=True)

    thumb_url = task_data.get("thumbnail_url")
    thumb_path = None
    if thumb_url:
        thumb_path = OUT_ROOT / "meshy_thumbnail.png"
        download_file(thumb_url, thumb_path)
        (REVIEW_DIR / "meshy_thumbnail.png").write_bytes(thumb_path.read_bytes())
        print(f"DOWNLOADED THUMB: {thumb_path}", flush=True)

    tex_files = {}
    tex_dir = OUT_ROOT / "MeshyTextures"
    tex_list = task_data.get("texture_urls") or []
    if tex_list and isinstance(tex_list, list):
        tex_dir.mkdir(parents=True, exist_ok=True)
        for ti, tmap in enumerate(tex_list):
            if not isinstance(tmap, dict):
                continue
            for kind, turl in tmap.items():
                if not turl:
                    continue
                ext = Path(urllib.parse.urlsplit(turl).path).suffix or ".png"
                dst = tex_dir / f"tex{ti}_{kind}{ext}"
                download_file(turl, dst)
                tex_files[f"tex{ti}_{kind}"] = str(dst)

    receipt = {
        "task_id": task_id,
        "endpoint": ENDPOINT,
        "ai_model": payload["ai_model"],
        "geometry_resolution": payload.get("geometry_resolution"),
        "topology": payload["topology"],
        "target_polycount": payload["target_polycount"],
        "symmetry_mode": payload["symmetry_mode"],
        "enable_pbr": payload["enable_pbr"],
        "views": [str(p) for p in view_paths],
        "status": task_data.get("status"),
        "elapsed_sec": round(time.time() - start_t, 1),
        "glb_path": str(glb_path),
        "glb_size_bytes": glb_path.stat().st_size,
        "glb_sha256": glb_sha,
        "thumbnail_path": str(thumb_path) if thumb_path else None,
        "textures": tex_files,
        "model_urls_sanitized": {k: sanitize_url(v) for k, v in model_urls.items()},
    }
    receipt_p = OUT_ROOT / "meshy_receipt.json"
    receipt_p.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MESHY-DONE] Saved receipt -> {receipt_p}", flush=True)


if __name__ == "__main__":
    main()
