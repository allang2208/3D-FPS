"""Generate Tailor Shop Clerk (Concept B, 20yo Korean Actress Face) 3D Head via Meshy 7.1 Multi-Image-to-3D API.

Security & Provenance (per skills/_shared/asset-model-workflow/references/meshy-api-pipeline.md):
  - Reads MESHY_API_KEY strictly from environment variable (NEVER hardcoded or written to disk/logs).
  - Routes through local proxy 127.0.0.1:7897 if available (falls back to direct/env proxy cleanly).
  - Strips signed query strings when writing meshy_receipt.json.
  - Supports --views-only to slice and inspect the 4 orthogonal 1024x1024 views BEFORE spending Meshy credits.

Inputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Clerk/Concept/TailorClerk_ConceptB_Head_3View_Meshy.png
Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Clerk/MeshyHead/
      Views/{01_front,02_right,03_back,04_left}.png + views_check_strip.png
      Meshy_TailorClerk_ConceptB_Head_MultiView.glb
      MeshyTextures/*
      meshy_thumbnail.png
      meshy_receipt.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import socket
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

SRC_ROOT = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop\Clerk"
)
CONCEPT_IMG = SRC_ROOT / "Concept" / "TailorClerk_ConceptB_Head_3View_Meshy.png"
OUT_ROOT = SRC_ROOT / "MeshyHead"
VIEWS_DIR = OUT_ROOT / "Views"
TEX_OUT_DIR = OUT_ROOT / "MeshyTextures"
REVIEW_DIR = Path(
    r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\Clerk\MeshyHead"
)

ENDPOINT = "https://api.meshy.ai/openapi/v1/multi-image-to-3d"
BALANCE_URL = "https://api.meshy.ai/openapi/v1/balance"
DEFAULT_PROXY = "http://127.0.0.1:7897"


def detect_proxy() -> str | None:
    for var in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=0.6):
            return DEFAULT_PROXY
    except OSError:
        return None


def make_opener(proxy_url: str | None) -> urllib.request.OpenerDirector:
    if proxy_url:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
        )
    return urllib.request.build_opener()


def prepare_clean_four_views(concept_path: Path = CONCEPT_IMG) -> list[Path]:
    """Split pure-white 3-panel turnaround (Front / 90° Right / 180° Back) into 4 aligned 1024x1024 views.

    - Finds two exact white-column valleys separating the 3 panels automatically.
    - Retains strictly the largest connected foreground island per panel (zero stray specks).
    - Preserves identical vertical height alignment across all 4 views (mirrors Right -> Left).
    """
    VIEWS_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    if not concept_path.is_file():
        raise FileNotFoundError(f"Missing 3-view turnaround image: {concept_path}")

    im = Image.open(concept_path).convert("RGB")
    w, h = im.size
    arr = np.asarray(im)
    mask = (arr < 240).any(axis=2)
    col_counts = mask.sum(axis=0)

    lo1, hi1 = int(w * 0.27), int(w * 0.42)
    lo2, hi2 = int(w * 0.58), int(w * 0.74)
    v1 = lo1 + int(np.argmin(col_counts[lo1:hi1]))
    v2 = lo2 + int(np.argmin(col_counts[lo2:hi2]))
    slices = [(0, v1), (v1, v2), (v2, w)]

    cleaned_subs = []
    for a, b in slices:
        sub_rgb = arr[:, a:b, :].copy()
        sub_fg = (sub_rgb < 243).any(axis=2)
        labeled, num = label(sub_fg)
        if num > 0:
            counts = np.bincount(labeled.ravel())
            counts[0] = 0
            main_id = int(np.argmax(counts))
            keep = labeled == main_id
            keep_pad = binary_dilation(keep, iterations=3)
            sub_rgb[~keep_pad] = 255
        bg = (sub_rgb[..., 0] > 247) & (sub_rgb[..., 1] > 247) & (sub_rgb[..., 2] > 247)
        sub_rgb[bg] = 255

        fg2 = (sub_rgb < 245).any(axis=2)
        ys = np.where(fg2.any(axis=1))[0]
        xs = np.where(fg2.any(axis=0))[0]
        if len(ys) == 0 or len(xs) == 0:
            raise RuntimeError(f"Empty foreground slice [{a}:{b}] in {concept_path}")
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
        crop_arr = sub_rgb[y0:y1, max(0, x0 - 4) : min(sub_rgb.shape[1], x1 + 4), :]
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

    # Mirror strict 90° Right -> 90° Left for symmetrical 360° geometric lock
    left_sq = ImageOps.mirror(imgs[1])
    p_left = VIEWS_DIR / "04_left.png"
    left_sq.save(p_left, optimize=True)
    out_paths.append(p_left)
    imgs.append(left_sq)

    strip = Image.new("RGB", (256 * 4, 256), (242, 242, 242))
    for i, c in enumerate(imgs):
        strip.paste(c.resize((256, 256), Image.Resampling.LANCZOS), (i * 256, 0))
    strip.save(VIEWS_DIR / "views_check_strip.png")
    strip.save(REVIEW_DIR / "views_check_strip.png")
    print(f"PREPARED 4 aligned views (splits={v1},{v2}, box={box_sz}->1024) in {VIEWS_DIR}", flush=True)
    return out_paths


def img_to_data_uri(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def sanitize_url(url: str | None) -> str | None:
    if not url:
        return None
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def sanitize_text(text: str, key: str) -> str:
    return text.replace(key, "[REDACTED]") if key else text


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def api_request(
    opener: urllib.request.OpenerDirector,
    method: str,
    url: str,
    api_key: str,
    payload: dict | None = None,
    retries: int = 5,
) -> dict:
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
            with opener.open(req, timeout=120) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = sanitize_text(e.read().decode("utf-8", errors="replace"), api_key)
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


def download_file(opener: urllib.request.OpenerDirector, url: str, dst: Path, proxy_url: str | None) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["curl.exe", "-fsSL", "--retry", "5", "--retry-delay", "2"]
    if proxy_url:
        cmd.extend(["-x", proxy_url])
    cmd.extend(["-o", str(dst), url])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and dst.is_file() and dst.stat().st_size > 0:
        return
    req = urllib.request.Request(url, headers={"User-Agent": "FPSGAME-MeshyClient/1.0"})
    with opener.open(req, timeout=180) as resp:
        dst.write_bytes(resp.read())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--views-only", action="store_true", help="Slice & verify 4 views without calling Meshy API")
    ap.add_argument("--resume-id", type=str, default="", help="Resume an existing Meshy multi-image-to-3d task ID")
    args = ap.parse_args()

    view_paths = prepare_clean_four_views()
    if args.views_only:
        print("VIEWS_ONLY_DONE")
        return

    api_key = os.environ.get("MESHY_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("MESHY_API_KEY environment variable is required (never hardcoded on disk).")

    proxy_url = detect_proxy()
    print(f"[MESHY] Proxy: {proxy_url or 'direct'}", flush=True)
    opener = make_opener(proxy_url)

    bal_before = api_request(opener, "GET", BALANCE_URL, api_key)
    print(f"[MESHY] Balance BEFORE: {bal_before}", flush=True)

    payload = {
        "image_urls": [img_to_data_uri(p) for p in view_paths],
        "ai_model": "meshy-7.1",
        "topology": "quad",
        "target_polycount": 45000,
        "should_remesh": True,
        "should_texture": True,
        "enable_pbr": True,
        "texture_model": "meshy-7",
        "geometry_resolution": "2k",
        "symmetry_mode": "auto",
        "texture_prompt": (
            "Photorealistic 20-year-old Korean female actress bust, smooth natural fair East Asian skin "
            "with subtle warm peach undertone and realistic fine skin pores, calm clear dark brown almond eyes, "
            "delicate arched dark brown eyebrows, natural muted rose-coral lips, silky sleek dark espresso-black "
            "hair pulled cleanly into a neat low twisted chignon bun at the nape, matte-natural skin and hair "
            "roughness, zero plastic shine, neutral diffuse albedo"
        ),
    }

    if args.resume_id:
        task_id = args.resume_id.strip()
        print(f"[MESHY] Resuming task {task_id}", flush=True)
    else:
        sub = api_request(opener, "POST", ENDPOINT, api_key, payload)
        task_id = sub.get("result") or sub.get("id")
        if not task_id:
            raise RuntimeError(f"Unexpected Meshy submit response: {sub}")
        print(f"[MESHY] Submitted task {task_id}", flush=True)

    poll_url = f"{ENDPOINT}/{task_id}"
    while True:
        task = api_request(opener, "GET", poll_url, api_key)
        st = task.get("status")
        prog = task.get("progress", 0)
        print(f"[MESHY] status={st} progress={prog}%", flush=True)
        if st == "SUCCEEDED":
            break
        if st in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"Meshy task {st}: {sanitize_text(json.dumps(task.get('task_error')), api_key)}")
        time.sleep(8)

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    TEX_OUT_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    downloaded: dict[str, dict] = {}
    glb_url = (task.get("model_urls") or {}).get("glb")
    if not glb_url:
        raise RuntimeError("Meshy task succeeded without model_urls.glb")
    glb_dst = OUT_ROOT / "Meshy_TailorClerk_ConceptB_Head_MultiView.glb"
    download_file(opener, glb_url, glb_dst, proxy_url)
    downloaded["glb"] = {
        "path": str(glb_dst),
        "bytes": glb_dst.stat().st_size,
        "sha256": sha256_file(glb_dst),
        "source_url": sanitize_url(glb_url),
    }

    thumb_url = task.get("thumbnail_url")
    if thumb_url:
        thumb_dst = OUT_ROOT / "meshy_thumbnail.png"
        download_file(opener, thumb_url, thumb_dst, proxy_url)
        thumb_rev = REVIEW_DIR / "meshy_thumbnail.png"
        thumb_rev.write_bytes(thumb_dst.read_bytes())
        downloaded["thumbnail"] = {
            "path": str(thumb_dst),
            "bytes": thumb_dst.stat().st_size,
            "sha256": sha256_file(thumb_dst),
            "source_url": sanitize_url(thumb_url),
        }

    for idx, tset in enumerate(task.get("texture_urls") or []):
        for key_name, turl in tset.items():
            if not turl:
                continue
            ext = Path(urllib.parse.urlsplit(turl).path).suffix or ".png"
            dst = TEX_OUT_DIR / f"tex{idx}_{key_name}{ext}"
            download_file(opener, turl, dst, proxy_url)
            downloaded[f"tex{idx}_{key_name}"] = {
                "path": str(dst),
                "bytes": dst.stat().st_size,
                "sha256": sha256_file(dst),
                "source_url": sanitize_url(turl),
            }

    bal_after = api_request(opener, "GET", BALANCE_URL, api_key)
    print(f"[MESHY] Balance AFTER: {bal_after}", flush=True)

    receipt = {
        "task_id": task_id,
        "endpoint": ENDPOINT,
        "ai_model": payload["ai_model"],
        "texture_model": payload["texture_model"],
        "geometry_resolution": payload["geometry_resolution"],
        "topology": payload["topology"],
        "target_polycount": payload["target_polycount"],
        "balance_before": bal_before,
        "balance_after": bal_after,
        "inputs": [
            {"path": str(p), "sha256": sha256_file(p)} for p in view_paths
        ],
        "downloaded": downloaded,
        "created_at": task.get("created_at"),
        "finished_at": task.get("finished_at"),
    }
    rec_path = OUT_ROOT / "meshy_receipt.json"
    rec_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MESHY] DONE -> {glb_dst} ({glb_dst.stat().st_size:,} B), receipt={rec_path}", flush=True)


if __name__ == "__main__":
    main()
