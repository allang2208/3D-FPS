"""Crop Option A Deep Indigo Astronomer Long Robe 3-view turnaround sheet cleanly into 3 aligned
1024x1024 studio views (Front, Front 3/4, Back) and generate the high-detail 3D Robe Body via
Meshy Multi-Image-to-3D API (latest model / Meshy 7.1, 2k geometry, quad remesh, PBR).

Security:
  - Reads MESHY_API_KEY strictly from environment variable (NEVER hardcoded or written to disk/logs).
  - Strips signed query strings when writing provenance receipt JSON.

Inputs:
  - C:/Users/allan/.gemini/antigravity/brain/340d78f6-7e43-4f6f-8ded-5673b5d4265b/astronomer_option_a_robe_turnaround_1796222314199.jpg
Outputs -> F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist/MeshyRobeA/
  - Views/{01_front,02_three_quarter,03_back}.png + views_check_strip.png
  - Meshy_Scientist_RobeA_MultiView.glb
  - MeshyTextures/*
  - meshy_thumbnail.png
  - meshy_receipt.json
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
from PIL import Image

CONCEPT_IMG = Path(
    r"C:\Users\allan\.gemini\antigravity\brain\340d78f6-7e43-4f6f-8ded-5673b5d4265b\astronomer_option_a_robe_turnaround_1796222314199.jpg"
)
OUT_ROOT = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\MountainObservatory\Scientist\MeshyRobeA"
)
VIEWS_DIR = OUT_ROOT / "Views"
ENDPOINT = "https://api.meshy.ai/openapi/v1/multi-image-to-3d"


def smoothstep(lo: float, hi: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - lo) / max(hi - lo, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def prepare_clean_three_views() -> list[Path]:
    """Split 1376x768 3-panel Option A turnaround into 3 vertically aligned 1024x1024 full-body views."""
    VIEWS_DIR.mkdir(parents=True, exist_ok=True)
    im = Image.open(CONCEPT_IMG).convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.float32)

    bg_global = np.median(arr[:24, :24].reshape(-1, 3), axis=0)
    fg = np.linalg.norm(arr - bg_global[None, None, :], axis=2) > 16.0
    col_sum = fg.sum(axis=0)

    # Exact empty studio-gray separator columns between panels
    g1 = np.where(col_sum[int(w * 0.25) : int(w * 0.45)] < 5)[0] + int(w * 0.25)
    g2 = np.where(col_sum[int(w * 0.58) : int(w * 0.78)] < 5)[0] + int(w * 0.58)
    c1 = int(round(0.5 * (g1[0] + g1[-1]))) if len(g1) else w // 3
    c2 = int(round(0.5 * (g2[0] + g2[-1]))) if len(g2) else (2 * w) // 3

    panels = [
        ("01_front.png", 0, c1),
        ("02_three_quarter.png", c1, c2),
        ("03_back.png", c2, w),
    ]

    # Compute common vertical figure span so head crown & boot soles align identically across all 3 views!
    y_mins, y_maxs = [], []
    panel_bboxes = []
    for fname, x0, x1 in panels:
        sub_fg = fg[:, x0:x1]
        ys, xs = np.nonzero(sub_fg)
        y_mins.append(int(ys.min()))
        y_maxs.append(int(ys.max()))
        panel_bboxes.append((fname, x0, x1, int(xs.min()) + x0, int(xs.max()) + x0, int(ys.min()), int(ys.max())))

    # Target square canvas: 860x860 source pixels -> resized cleanly to 1024x1024 (~8% breathing margin top & bottom)
    box_sz = 860
    bg_u8 = tuple(int(round(v)) for v in bg_global)

    out_paths: list[Path] = []
    preview_imgs: list[Image.Image] = []

    for fname, px0, px1, fx0, fx1, fy0, fy1 in panel_bboxes:
        # Tight generous horizontal crop around foreground subject (staying strictly inside panel [px0, px1])
        pad_x = 24
        cx0 = max(px0, fx0 - pad_x)
        cx1 = min(px1, fx1 + pad_x)
        sub = arr[:, cx0:cx1, :].copy()
        sh, sw, _ = sub.shape

        # Gently feather left/right 12px outer gray edges into exact uniform bg_global so zero seam line shows!
        xx = np.arange(sw, dtype=np.float32)[None, :]
        edge_fade = smoothstep(0.0, 12.0, xx) * (1.0 - smoothstep(sw - 12.0, sw - 1.0, xx))
        is_bg_like = np.linalg.norm(sub - bg_global[None, None, :], axis=2) < 20.0
        blend_w = np.where(is_bg_like, edge_fade, 1.0)
        sub = sub * blend_w[:, :, None] + bg_global[None, None, :] * (1.0 - blend_w[:, :, None])
        sub_im = Image.fromarray(np.clip(sub + 0.5, 0, 255).astype(np.uint8), mode="RGB")

        canvas = Image.new("RGB", (box_sz, box_sz), bg_u8)
        # Center subject horizontally by actual foreground centroid (fx0+fx1)/2 and keep exact shared vertical alignment!
        fg_cx_in_sub = 0.5 * (fx0 + fx1) - cx0
        ox = int(round(box_sz * 0.5 - fg_cx_in_sub))
        oy = (box_sz - sh) // 2
        canvas.paste(sub_im, (ox, oy))
        sq = canvas.resize((1024, 1024), Image.Resampling.LANCZOS)

        out_p = VIEWS_DIR / fname
        sq.save(out_p, optimize=True)
        out_paths.append(out_p)
        preview_imgs.append(sq)
        print(f"[VIEW] {fname}: fg_x=[{fx0}..{fx1}] fg_y=[{fy0}..{fy1}] crop=[{cx0}..{cx1}] bg={bg_u8} -> {out_p}", flush=True)

    strip = Image.new("RGB", (340 * 3, 340), (90, 90, 90))
    for i, c in enumerate(preview_imgs):
        strip.paste(c.resize((340, 340), Image.Resampling.LANCZOS), (i * 340, 0))
    strip_p = VIEWS_DIR / "views_check_strip.png"
    strip.save(strip_p)
    print(f"[VIEWS-READY] Saved 3 aligned 1024x1024 full-body views + strip: {strip_p}", flush=True)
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

    payload = {
        "image_urls": image_uris,
        "ai_model": "latest",
        "geometry_resolution": "2k",
        "should_remesh": True,
        "topology": "quad",
        "target_polycount": 50000,
        "symmetry_mode": "off",
        "should_texture": True,
        "enable_pbr": True,
        "texture_prompt": (
            "Photorealistic medieval-Renaissance astronomer scholar wearing a tailored midnight-indigo "
            "matte heavy wool long robe with single-tier shoulder capelet, upright stand collar with "
            "cream buttoned inner linen shirt, subtle aged antique-brass geometric astrolabe embroidery "
            "along the front lapel split, weathered mountain dust patina on the lower robe hem, "
            "dark-brown leather forearm cuffs with brass buttons, dark-chestnut leather waist belt with "
            "brass buckle, weathered leather hip field satchel, hanging antique-brass pocket astrolabe, "
            "back-hip leather scroll case, dark charcoal trousers, and weathered buckled leather boots"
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
            f"SUBMITTING Meshy Multi-Image-to-3D (Robe A): views={len(image_uris)} ai_model={payload['ai_model']} "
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

    glb_path = OUT_ROOT / "Meshy_Scientist_RobeA_MultiView.glb"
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
                dst = tex_dir / f"tex{ti}_{kind}.png"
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
