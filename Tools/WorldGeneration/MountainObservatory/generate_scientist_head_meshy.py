"""Crop Candidate A turnaround sheet cleanly into 3 aligned orthogonal/multi-view portraits
and generate the 3D Scientist Head via Meshy Multi-Image-to-3D API (latest model / Meshy 7.1).

Security:
  - Reads MESHY_API_KEY strictly from environment variable (NEVER hardcoded or written to disk/logs).
  - Strips signed query strings when writing provenance receipt JSON.

Inputs:
  - C:/Users/allan/.gemini/antigravity/brain/340d78f6-7e43-4f6f-8ded-5673b5d4265b/astronomer_turnaround_sheet_1796205398871.jpg
Outputs -> F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist/MeshyHead/
  - Views/{01_front,02_three_quarter,03_right_side}.png + views_check_strip.png
  - Meshy_Scientist_Head_MultiView.glb
  - MeshyTextures/*
  - meshy_thumbnail.png
  - meshy_receipt.json
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

CONCEPT_IMG = Path(
    r"C:\Users\allan\.gemini\antigravity\brain\340d78f6-7e43-4f6f-8ded-5673b5d4265b\astronomer_turnaround_sheet_1796205398871.jpg"
)
OUT_ROOT = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\MountainObservatory\Scientist\MeshyHead"
)
VIEWS_DIR = OUT_ROOT / "Views"
ENDPOINT = "https://api.meshy.ai/openapi/v1/multi-image-to-3d"


def smoothstep(lo: float, hi: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - lo) / max(hi - lo, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def prepare_clean_three_views() -> list[Path]:
    """Split 1376x768 3-panel Candidate A turnaround cleanly into 3 aligned 1024x1024 bust views.

    - Splits at exact detected vertical panel boundaries (c1=458, c2=916 -> 0 adjacent-panel bleed!).
    - Masks ONLY the wide coat shoulders below y=545 smoothly into exact neutral studio gray so the
      head+hair+glasses+neck+collar bust floats 100% unclipped inside the 1024x1024 square frame,
      dedicating maximum Meshy 2K geometry & 4K UV detail to face, eyes, glasses, stubble & hair!
    - Preserves identical vertical alignment (crown, eyes, chin, collar) across all 3 views.
    """
    VIEWS_DIR.mkdir(parents=True, exist_ok=True)
    im = Image.open(CONCEPT_IMG).convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.float32)

    # Detect exact panel splits around w/3 and 2w/3
    col_diff = np.abs(np.diff(arr, axis=1)).mean(axis=(0, 2))
    c1 = 420 + int(np.argmax(col_diff[420:500]))
    c2 = 880 + int(np.argmax(col_diff[880:960]))

    # Trim 2px safety margin off internal panel seams so zero adjacent border pixels leak in
    panels = [
        ("01_front.png",         0,      c1 - 1, 0.50),
        ("02_three_quarter.png", c1 + 2, c2 - 1, 0.50),
        ("03_right_side.png",    c2 + 2, w,      0.56),
    ]

    # Crop vertical band y=[12..600] (full head, hair, glasses, full bare neck + solid crisp bust base!)
    y0, y1 = 12, 600
    crop_h = y1 - y0  # 588 px
    box_sz = 680      # Clean square canvas giving generous ~14% studio margin on all 4 sides!

    out_paths: list[Path] = []
    preview_imgs: list[Image.Image] = []

    for fname, x0, x1, cx_frac in panels:
        sub = arr[y0:y1, x0:x1, :].copy()
        sh, sw, _ = sub.shape
        # Uniform neutral studio gray matching the upper/side backdrop smoothly
        bg_rgb = np.median(sub[8:40, 16:sw - 16, :].reshape(-1, 3), axis=0)

        # Crisp sculpted museum-bust mask (tight 10px AA edge — ZERO blurry fog!) so Meshy generates
        # a rock-solid watertight head+neck bust with full clean bare neck ready for Blender neck-grafting!
        yy, xx = np.mgrid[0:sh, 0:sw]
        bust_cx = sw * cx_frac
        dx_norm = np.abs(xx - bust_cx) / (sw * 0.44)
        dy_bot = (yy - 445.0) / 136.0
        ell = np.sqrt((dx_norm ** 2) + np.maximum(0.0, dy_bot) ** 2)
        keep_bust = 1.0 - smoothstep(0.95, 1.01, ell)
        edge_bot = 1.0 - smoothstep(sh - 14.0, sh - 6.0, yy)
        edge_side = smoothstep(2.0, 10.0, xx) * (1.0 - smoothstep(sw - 10.0, sw - 2.0, xx))
        above_shoulders = 1.0 - smoothstep(425.0, 445.0, yy)
        alpha = np.maximum(above_shoulders * edge_side, keep_bust * edge_bot * edge_side)

        # Gently normalize outer studio gray vignette toward uniform bg_rgb (only where pixel is already gray backdrop!)
        is_bg_like = (np.max(sub, axis=2) - np.min(sub, axis=2) < 10.0) & (np.abs(sub.mean(axis=2) - bg_rgb.mean()) < 22.0)
        bg_fade = is_bg_like.astype(np.float32) * (1.0 - smoothstep(0.0, 0.35, 1.0 - np.minimum(xx / 45.0, (sw - 1 - xx) / 45.0)))
        sub = sub * (1.0 - bg_fade[:, :, None]) + bg_rgb[None, None, :] * bg_fade[:, :, None]

        blended = sub * alpha[:, :, None] + bg_rgb[None, None, :] * (1.0 - alpha[:, :, None])
        blended_u8 = np.clip(blended + 0.5, 0, 255).astype(np.uint8)
        sub_im = Image.fromarray(blended_u8, mode="RGB")

        bg_u8 = tuple(int(round(v)) for v in bg_rgb)
        canvas = Image.new("RGB", (box_sz, box_sz), bg_u8)
        ox = (box_sz - sw) // 2
        oy = (box_sz - sh) // 2
        canvas.paste(sub_im, (ox, oy))
        sq = canvas.resize((1024, 1024), Image.Resampling.LANCZOS)

        out_p = VIEWS_DIR / fname
        sq.save(out_p, optimize=True)
        out_paths.append(out_p)
        preview_imgs.append(sq)
        print(f"[VIEW] {fname}: panel=[{x0}..{x1}]x[{y0}..{y1}] bg={bg_u8} -> {out_p}", flush=True)

    strip = Image.new("RGB", (340 * 3, 340), (90, 90, 90))
    for i, c in enumerate(preview_imgs):
        strip.paste(c.resize((340, 340), Image.Resampling.LANCZOS), (i * 340, 0))
    strip_p = VIEWS_DIR / "views_check_strip.png"
    strip.save(strip_p)
    print(f"[VIEWS-READY] Saved 3 aligned 1024x1024 views + strip: {strip_p}", flush=True)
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


def download_file(url: str, dst: Path, retries: int = 5):
    import subprocess
    res = subprocess.run(
        ["curl.exe", "-fsSL", "--retry", str(retries), "--retry-delay", "2", "-o", str(dst), url],
        capture_output=True, text=True,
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


def main():
    view_paths = prepare_clean_three_views()
    if "--views-only" in sys.argv:
        return

    api_key = os.environ.get("MESHY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("MESHY_API_KEY environment variable is not set!")

    image_uris = [img_to_data_uri(p) for p in view_paths]

    # Latest Meshy multi-image-to-3d model (meshy-7.1 / latest), 2k geometry, quad remesh, asymmetric hair!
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
            "Photorealistic 42-year-old East Asian male astronomer scholar head and bare neck, "
            "full healthy mature cheeks and refined jawline, calm composed almond dark-brown eyes, "
            "thin vintage antique-brass round spectacles with clear lenses, subtle trimmed three-day "
            "mustache and front chin stubble with clean cheeks, voluminous fluffy layered dark espresso-brown "
            "70/30 side-parted swept-back hair, natural matte skin with fine realistic pores, soft even diffuse albedo"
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
            f"geom_res={payload['geometry_resolution']} topology={payload['topology']} poly={payload['target_polycount']} "
            f"symmetry={payload['symmetry_mode']} pbr={payload['enable_pbr']}",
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

    glb_path = OUT_ROOT / "Meshy_Scientist_Head_MultiView.glb"
    download_file(glb_url, glb_path)
    glb_sha = hashlib.sha256(glb_path.read_bytes()).hexdigest()
    print(f"DOWNLOADED GLB: {glb_path} ({glb_path.stat().st_size} bytes, sha256={glb_sha[:16]}...)", flush=True)

    thumb_url = task_data.get("thumbnail_url")
    thumb_path = None
    if thumb_url:
        thumb_path = OUT_ROOT / "meshy_thumbnail.png"
        download_file(thumb_url, thumb_path)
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
                ext = ".png"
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
        "views": [str(p) for p in view_paths],
        "glb_path": str(glb_path),
        "glb_sha256": glb_sha,
        "glb_size_bytes": glb_path.stat().st_size,
        "thumbnail_path": str(thumb_path) if thumb_path else None,
        "textures": tex_files,
        "model_urls_sanitized": {k: sanitize_url(v) for k, v in model_urls.items()},
        "elapsed_sec": round(time.time() - start_t, 1),
    }
    receipt_p = OUT_ROOT / "meshy_receipt.json"
    receipt_p.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MESHY-DONE] Saved receipt -> {receipt_p}", flush=True)


if __name__ == "__main__":
    main()
