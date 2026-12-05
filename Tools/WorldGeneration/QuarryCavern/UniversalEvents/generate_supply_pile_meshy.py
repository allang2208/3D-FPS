"""Generate Adventurer's Relic Pile (supplyPile) 3D PBR model via Meshy 7.1 Image-to-3D API.

Security:
  - Reads MESHY_API_KEY strictly from process environment; NEVER writes keys to disk or logs.
  - Strips all presigned query strings from URLs before writing meshy_receipt.json.

Storage:
  - Inputs, raw GLB/FBX, PBR textures, and sanitized receipt saved under:
    F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/SupplyPile/Meshy/
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import socket
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import requests
from PIL import Image

API_BASE = "https://api.meshy.ai/openapi"
LOCAL_PROXY = "http://127.0.0.1:7897"
CONCEPT_SHEET = Path("F:/FPSGAMEData/ArtReviews/QuarryCavernR8/UniversalEventsConcept/supply_pile_design_sheet_v1.png")
MESHY_OUT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/SupplyPile/Meshy")


def utc_stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sanitize(obj, key: str):
    if isinstance(obj, dict):
        return {k: sanitize(v, key) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize(v, key) for v in obj]
    if isinstance(obj, str):
        if obj.startswith("data:"):
            return "[data-uri-omitted]"
        if obj.startswith(("http://", "https://")):
            u = urlsplit(obj)
            return u._replace(query="", fragment="").geturl()
        if key:
            obj = obj.replace(key, "[REDACTED]")
        return obj
    return obj


def make_session() -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=1.0):
            s.proxies.update({"http": LOCAL_PROXY, "https": LOCAL_PROXY})
            print(f"[MESHY] Using local proxy {LOCAL_PROXY}", flush=True)
    except OSError:
        print("[MESHY] Using direct HTTPS connection", flush=True)
    return s


def prepare_clean_hero_crop(sheet_path: Path, out_png: Path) -> Path:
    """Crop the left hero 3/4 view cleanly with zero technical blueprint divider lines and pad seamlessly to 1536x1536."""
    im = Image.open(sheet_path).convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.float32)

    # Detect vertical divider line using top clean studio margin (y=20..80, x=0.68..0.82*w)
    x_search_0 = int(w * 0.68)
    x_search_1 = int(w * 0.82)
    top_band = arr[20:80, x_search_0:x_search_1, :].mean(axis=(0, 2))
    bg_lum = float(np.median(arr[16:56, 16:96, :].mean(axis=2)))
    div_rel = np.where(top_band > bg_lum + 10.0)[0]
    cut_x = (x_search_0 + int(div_rel[0]) - 22) if len(div_rel) else int(w * 0.72)
    print(f"[CROP] sheet={w}x{h} bg_lum={bg_lum:.1f} detected_cut_x={cut_x}", flush=True)

    hero_arr = arr[:, :cut_x, :]
    hh, hw, _ = hero_arr.shape
    side = max(hw, hh)
    canvas_side = int(round(side * 1.06))
    pad_l = (canvas_side - hw) // 2
    pad_r = canvas_side - hw - pad_l
    pad_t = (canvas_side - hh) // 2
    pad_b = canvas_side - hh - pad_t
    # Seamless edge-color padding (zero visible rectangular border!)
    padded = np.pad(hero_arr, ((pad_t, pad_b), (pad_l, pad_r), (0, 0)), mode="edge")
    final = Image.fromarray(np.clip(padded, 0, 255).astype(np.uint8)).resize((1536, 1536), Image.Resampling.LANCZOS)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    final.save(out_png)
    print(f"[CROP] Saved seamless square hero input: {out_png} ({final.size[0]}x{final.size[1]})", flush=True)
    return out_png


def get_balance(s: requests.Session, headers: dict) -> dict:
    r = s.get(f"{API_BASE}/v1/balance", headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()


def download_file(s: requests.Session, url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with s.get(url, stream=True, timeout=180) as r:
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 16):
                if chunk:
                    f.write(chunk)
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-only", action="store_true", help="Only crop input and check Meshy balance")
    args = ap.parse_args()

    key = os.environ.get("MESHY_API_KEY", "").strip()
    if not key:
        raise SystemExit("ERROR: MESHY_API_KEY environment variable is required")

    MESHY_OUT.mkdir(parents=True, exist_ok=True)
    crop_png = MESHY_OUT / "inputs" / "supply_pile_hero_clean_1536.png"
    prepare_clean_hero_crop(CONCEPT_SHEET, crop_png)

    s = make_session()
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    bal_before = get_balance(s, headers)
    print(f"[MESHY] Balance BEFORE: {bal_before}", flush=True)
    if args.check_only:
        return

    b64 = base64.b64encode(crop_png.read_bytes()).decode("ascii")
    data_uri = f"data:image/png;base64,{b64}"

    payload = {
        "image_url": data_uri,
        "ai_model": "meshy-7.1",
        "geometry_resolution": "2k",
        "should_remesh": True,
        "topology": "triangle",
        "target_polycount": 65000,
        "symmetry_mode": "off",
        "should_texture": True,
        "texture_model": "meshy-7",
        "texture_resolution": "2k",
        "enable_pbr": True,
        "texture_prompt": (
            "Gritty realistic dark-fantasy adventurer supply relic cluster resting on rough dark slate gravel: "
            "weathered oiled-leather rucksack with rolled faded canvas bedroll and parchment map scroll tube, "
            "iron-bound battered timber crate, draped tattered dark charcoal wool cloak, rusted forged-iron "
            "chainmail hauberk and dented steel pauldron, thick coiled frayed hemp climbing rope with rusty "
            "iron pitons, weathered leather field journal, drawstring pouch with tarnished silver coins, "
            "faceted thick dark crimson and midnight blue glass potion bottles with cork stoppers, and a "
            "tarnished antique brass storm lantern. Realistic weathered PBR roughness variation, matte worn "
            "fabric and leather, pitted dark iron, subtle damp dirt and gravel grounding, no cartoon style."
        ),
        "target_formats": ["glb", "fbx"],
    }

    print("[MESHY] Submitting POST /v1/image-to-3d (meshy-7.1, geom=2k, tex=2k PBR, 65k tris)...", flush=True)
    t0 = time.time()
    resp = s.post(f"{API_BASE}/v1/image-to-3d", headers=headers, json=payload, timeout=60)
    if resp.status_code >= 400:
        print(f"[MESHY] Initial payload rejected ({resp.status_code}): {resp.text[:400]}", flush=True)
        # Fallback without optional geometry_resolution/texture_model if rejected
        fb = dict(payload)
        fb.pop("geometry_resolution", None)
        fb.pop("texture_model", None)
        fb.pop("texture_resolution", None)
        print("[MESHY] Retrying with standard compatible payload...", flush=True)
        resp = s.post(f"{API_BASE}/v1/image-to-3d", headers=headers, json=fb, timeout=60)
        resp.raise_for_status()
        payload = fb

    task_id = resp.json().get("result")
    if not task_id:
        raise RuntimeError(f"Unexpected Meshy response: {sanitize(resp.json(), key)}")
    print(f"[MESHY] Task created: id={task_id}", flush=True)

    # Poll until SUCCEEDED / FAILED
    final_data = None
    last_prog = -1
    while True:
        time.sleep(6.0)
        pr = s.get(f"{API_BASE}/v1/image-to-3d/{task_id}", headers=headers, timeout=30)
        pr.raise_for_status()
        data = pr.json()
        st = data.get("status")
        prog = int(data.get("progress", 0))
        if prog != last_prog or st not in ("PENDING", "IN_PROGRESS"):
            print(f"[MESHY] status={st} progress={prog}% elapsed={time.time()-t0:.1f}s", flush=True)
            last_prog = prog
        if st == "SUCCEEDED":
            final_data = data
            break
        if st in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"Meshy task {task_id} ended with {st}: {sanitize(data, key)}")

    # Download all models and PBR texture maps immediately (3-day retention policy!)
    downloaded = {}
    murls = final_data.get("model_urls") or {}
    for fmt in ("glb", "fbx", "obj"):
        url = murls.get(fmt)
        if url:
            dest = MESHY_OUT / f"Meshy_SupplyPile_Raw.{fmt}"
            download_file(s, url, dest)
            downloaded[f"model_{fmt}"] = {
                "path": str(dest),
                "bytes": dest.stat().st_size,
                "sha256": sha256_file(dest),
            }
            print(f"[MESHY] Downloaded {fmt}: {dest} ({dest.stat().st_size:,} B)", flush=True)

    turls = final_data.get("texture_urls") or []
    tex_dir = MESHY_OUT / "textures"
    for ti, tmap in enumerate(turls):
        if not isinstance(tmap, dict):
            continue
        for k, url in tmap.items():
            if not url:
                continue
            ext = Path(urlsplit(url).path).suffix or ".png"
            dest = tex_dir / f"T_SupplyPile_Meshy_{ti}_{k}{ext}"
            download_file(s, url, dest)
            downloaded[f"tex_{ti}_{k}"] = {
                "path": str(dest),
                "bytes": dest.stat().st_size,
                "sha256": sha256_file(dest),
            }
            print(f"[MESHY] Downloaded tex {k}: {dest.name} ({dest.stat().st_size:,} B)", flush=True)

    thumb_url = final_data.get("thumbnail_url")
    if thumb_url:
        dest = MESHY_OUT / "Meshy_SupplyPile_Thumbnail.png"
        download_file(s, thumb_url, dest)
        downloaded["thumbnail"] = {"path": str(dest), "bytes": dest.stat().st_size, "sha256": sha256_file(dest)}

    bal_after = get_balance(s, headers)
    print(f"[MESHY] Balance AFTER: {bal_after}", flush=True)

    receipt = {
        "created_utc": utc_stamp(),
        "endpoint": f"{API_BASE}/v1/image-to-3d",
        "task_id": task_id,
        "elapsed_sec": round(time.time() - t0, 1),
        "input_crop": {"path": str(crop_png), "sha256": sha256_file(crop_png)},
        "balance_before": bal_before,
        "balance_after": bal_after,
        "request_params": sanitize({k: v for k, v in payload.items() if k != "image_url"}, key),
        "task_response_sanitized": sanitize(final_data, key),
        "downloaded_files": downloaded,
    }
    rec_path = MESHY_OUT / "meshy_receipt.json"
    rec_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MESHY] DONE! Sanitized receipt saved: {rec_path}", flush=True)


if __name__ == "__main__":
    main()
