"""Submit and download Meshy latest Multi-Image-to-3D (Body + Close-Up Head) + Auto-Rig for ForemanZombie.

Security:
  - Reads MESHY_API_KEY strictly from environment variable (never stored on disk or printed).
  - Strips signed query strings from all URLs before writing receipt JSONs.
  - Uses local proxy 127.0.0.1:7897 when available.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, label
import requests

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie")
REV_ROOT = Path(r"F:\FPSGAMEData\ArtReviews\ForemanZombie\MeshyViews")
CONCEPT_DIR = SRC_ROOT / "Concept"
BODY_SHEET = CONCEPT_DIR / "ForemanZombie_Body_3View.jpg"
HEAD_SHEET = CONCEPT_DIR / "ForemanZombie_Head_3View.jpg"

API_BASE = "https://api.meshy.ai/openapi/v1/"
LOCAL_PROXY = "http://127.0.0.1:7897"


def sanitize_url(url: str | None) -> str | None:
    if not url:
        return None
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, p.path, "", ""))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def make_session(api_key: str = "") -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=1.0):
            s.proxies.update({"http": LOCAL_PROXY, "https": LOCAL_PROXY})
    except OSError:
        pass
    if api_key:
        s.headers["Authorization"] = f"Bearer {api_key}"
    s.headers["User-Agent"] = "FPSGAME-ForemanZombie-Meshy/1.0"
    return s


def split_three_views(sheet_path: Path, out_dir: Path, prefix: str, pad_ratio: float = 0.12) -> list[Path]:
    """Split a 3-panel uniform-background turnaround into 3 aligned 1024x1024 views (Front / Side / Back)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    REV_ROOT.mkdir(parents=True, exist_ok=True)

    im = Image.open(sheet_path).convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.float32)

    border = np.concatenate([
        arr[:16, :16].reshape(-1, 3),
        arr[:16, -16:].reshape(-1, 3),
        arr[-16:, :16].reshape(-1, 3),
        arr[-16:, -16:].reshape(-1, 3),
    ], axis=0)
    bg = np.median(border, axis=0)
    bg_u8 = tuple(int(round(c)) for c in bg)

    dist = np.linalg.norm(arr - bg[None, None, :], axis=2)
    fg = dist > 12.0
    # Erase any full-width studio ground reference line near the bottom so Meshy won't extrude a floor strip
    row_counts = fg.sum(axis=1)
    for y in range(int(h * 0.85), h):
        if row_counts[y] > w * 0.70:
            arr[y, :, :] = bg
            fg[y, :] = False
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    col_counts = fg.sum(axis=0)

    c1_lo, c1_hi = int(w * 0.27), int(w * 0.43)
    c2_lo, c2_hi = int(w * 0.57), int(w * 0.73)
    v1 = c1_lo + int(np.argmin(col_counts[c1_lo:c1_hi]))
    v2 = c2_lo + int(np.argmin(col_counts[c2_lo:c2_hi]))
    slices = [(0, v1), (v1, v2), (v2, w)]

    cleaned = []
    for a, b in slices:
        sub_rgb = np.asarray(im.crop((a, 0, b, h)), dtype=np.uint8).copy()
        sub_dist = np.linalg.norm(sub_rgb.astype(np.float32) - bg[None, None, :], axis=2)
        sub_fg = sub_dist > 12.0
        labeled, num = label(sub_fg)
        if num > 0:
            counts = np.bincount(labeled.ravel())
            counts[0] = 0
            # Keep main figure component + any substantial part (>2% of main) so slight gaps don't drop limbs
            main_cnt = int(counts.max())
            keep_ids = np.where(counts >= max(80, int(main_cnt * 0.015)))[0]
            keep = np.isin(labeled, keep_ids)
            keep_pad = binary_dilation(keep, iterations=4)
            sub_rgb[~keep_pad] = np.array(bg_u8, dtype=np.uint8)
        fg2 = np.linalg.norm(sub_rgb.astype(np.float32) - bg[None, None, :], axis=2) > 10.0
        ys = np.where(fg2.any(axis=1))[0]
        xs = np.where(fg2.any(axis=0))[0]
        cleaned.append((sub_rgb, int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1))

    y0 = max(0, min(s[2] for s in cleaned) - 8)
    y1 = min(h, max(s[4] for s in cleaned) + 8)
    span_y = y1 - y0
    max_w = max(s[3] - s[1] for s in cleaned)
    box_sz = int(max(span_y, max_w) * (1.0 + pad_ratio * 2.0))

    names = [f"{prefix}_01_front.png", f"{prefix}_02_side.png", f"{prefix}_03_back.png"]
    saved = []
    thumbs = []
    for (sub_rgb, x0, _, x1, _), fname in zip(cleaned, names):
        crop_arr = sub_rgb[y0:y1, max(0, x0 - 6):min(sub_rgb.shape[1], x1 + 6), :]
        sub_im = Image.fromarray(crop_arr, mode="RGB")
        canvas = Image.new("RGB", (box_sz, box_sz), bg_u8)
        ox = (box_sz - sub_im.width) // 2
        oy = (box_sz - span_y) // 2
        canvas.paste(sub_im, (ox, oy))
        sq = canvas.resize((1024, 1024), Image.Resampling.LANCZOS)
        dst = out_dir / fname
        sq.save(dst, optimize=True)
        saved.append(dst)
        thumbs.append(sq.resize((340, 340), Image.Resampling.LANCZOS))

    strip = Image.new("RGB", (340 * 3, 340), bg_u8)
    for i, t in enumerate(thumbs):
        strip.paste(t, (i * 340, 0))
    strip.save(out_dir / f"{prefix}_views_strip.png")
    strip.save(REV_ROOT / f"{prefix}_views_strip.png")
    print(f"[{prefix}] Prepared 3 aligned 1024x1024 views: cuts=({v1},{v2}), y=({y0},{y1}), box={box_sz}", flush=True)
    return saved


def img_data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def download_binary(url: str, dst: Path) -> dict:
    s = make_session("")
    for attempt in range(5):
        try:
            with s.get(url, stream=True, timeout=(25, 180)) as resp:
                resp.raise_for_status()
                tmp = dst.with_suffix(dst.suffix + ".part")
                with tmp.open("wb") as f:
                    for chunk in resp.iter_content(1024 * 1024):
                        if chunk:
                            f.write(chunk)
                tmp.replace(dst)
            sha = hashlib.sha256(dst.read_bytes()).hexdigest()
            return {"file": str(dst), "bytes": dst.stat().st_size, "sha256": sha, "source_url": sanitize_url(url)}
        except Exception as exc:
            if attempt == 4:
                raise RuntimeError(f"Download failed for {dst.name}: {exc}") from None
            time.sleep(4)
    raise RuntimeError("Unreachable")


def run_task(api_key: str, role: str, out_dir: Path, endpoint: str, payload: dict, views: list[Path] | None = None) -> tuple[str, dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    job_file = out_dir / "task.json"
    s = make_session(api_key)

    if job_file.exists():
        job = json.loads(job_file.read_text(encoding="utf-8"))
        task_id = job["id"]
        print(f"[{role}] Resuming existing task: {task_id}", flush=True)
    else:
        req_body = dict(payload)
        req_record = dict(payload)
        if views:
            req_body["image_urls"] = [img_data_uri(v) for v in views]
            req_record["views"] = [
                {"file": v.name, "sha256": hashlib.sha256(v.read_bytes()).hexdigest()} for v in views
            ]
        resp = s.post(API_BASE + endpoint, json=req_body, timeout=(30, 160))
        if resp.status_code not in (200, 202):
            safe_txt = resp.text.replace(api_key, "[REDACTED]")[:400]
            raise RuntimeError(f"[{role}] POST {endpoint} HTTP {resp.status_code}: {safe_txt}")
        task_id = resp.json()["result"]
        write_json(job_file, {"id": task_id, "endpoint": endpoint, "request": req_record, "submitted_at": time.time()})
        print(f"[{role}] Submitted task: {task_id}", flush=True)

    last_line = ""
    while True:
        try:
            r = s.get(f"{API_BASE}{endpoint}/{task_id}", timeout=(20, 60))
            r.raise_for_status()
            data = r.json()
        except Exception as exc:
            print(f"[{role}] Poll transient error: {exc}", flush=True)
            time.sleep(8)
            continue

        status = data.get("status", "UNKNOWN")
        progress = data.get("progress", 0)
        line = f"[{role}] status={status} progress={progress}%"
        if line != last_line:
            print(line, flush=True)
            last_line = line
        if status == "SUCCEEDED":
            break
        if status in ("FAILED", "CANCELED", "EXPIRED"):
            write_json(out_dir / "failed_status.json", {
                "id": task_id, "status": status, "task_error": data.get("task_error")
            })
            raise RuntimeError(f"[{role}] Task {task_id} ended with {status}: {data.get('task_error')}")
        time.sleep(8)

    downloads = {}
    if endpoint == "rigging":
        res = data.get("result", {})
        for k, fname in [
            ("rigged_character_glb_url", f"{role}.glb"),
            ("rigged_character_fbx_url", f"{role}.fbx"),
        ]:
            u = res.get(k)
            if u:
                dst = out_dir / fname
                if not dst.exists():
                    downloads[k] = download_binary(u, dst)
                else:
                    downloads[k] = {"file": str(dst), "bytes": dst.stat().st_size, "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(), "source_url": sanitize_url(u)}
        basic_anims = res.get("basic_animations", {})
        if isinstance(basic_anims, dict):
            for ak, au in basic_anims.items():
                if isinstance(au, str) and (ak.endswith("_glb_url") or ak.endswith("_fbx_url")):
                    ext = ".glb" if ak.endswith("_glb_url") else ".fbx"
                    dst = out_dir / f"basic_{ak.replace('_glb_url','').replace('_fbx_url','')}{ext}"
                    if not dst.exists():
                        downloads[f"basic_{ak}"] = download_binary(au, dst)
    else:
        murls = data.get("model_urls", {})
        for fmt in ("glb", "fbx"):
            u = murls.get(fmt)
            if u:
                dst = out_dir / f"{role}.{fmt}"
                if not dst.exists():
                    downloads[f"model_{fmt}"] = download_binary(u, dst)
                else:
                    downloads[f"model_{fmt}"] = {"file": str(dst), "bytes": dst.stat().st_size, "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(), "source_url": sanitize_url(u)}
        turls = data.get("texture_urls", [])
        if isinstance(turls, list):
            tex_dir = out_dir / "Textures"
            tex_dir.mkdir(exist_ok=True)
            for idx, td in enumerate(turls):
                if isinstance(td, dict):
                    for map_name, u in td.items():
                        if isinstance(u, str) and u.startswith("http"):
                            dst = tex_dir / f"{role}_{idx}_{map_name}.png"
                            if not dst.exists():
                                downloads[f"tex_{idx}_{map_name}"] = download_binary(u, dst)

    receipt = {
        "role": role,
        "id": task_id,
        "endpoint": endpoint,
        "status": "SUCCEEDED",
        "model_version": payload.get("ai_model"),
        "consumed_credits": data.get("consumed_credits"),
        "downloads": downloads,
        "completed_at": time.time(),
    }
    write_json(out_dir / "receipt.json", receipt)
    print(f"[{role}] Completed and saved {len(downloads)} files.", flush=True)
    return task_id, receipt


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--views-only", action="store_true")
    args = ap.parse_args()

    body_views = split_three_views(BODY_SHEET, SRC_ROOT / "MeshyBody" / "Views", "body")
    head_views = split_three_views(HEAD_SHEET, SRC_ROOT / "MeshyHead" / "Views", "head")
    if args.views_only:
        print("VIEWS_ONLY_OK", flush=True)
        return

    api_key = os.environ.get("MESHY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("MESHY_API_KEY environment variable is required.")

    s = make_session(api_key)
    bal_before = s.get(API_BASE + "balance", timeout=20).json()
    print(f"Balance BEFORE: {bal_before.get('balance')}", flush=True)

    common = {
        "ai_model": "latest",
        "geometry_resolution": "2k",
        "texture_resolution": "4k",
        "enable_pbr": True,
        "should_texture": True,
        "should_remesh": True,
        "topology": "triangle",
        "image_enhancement": False,
        "target_formats": ["glb"],
    }

    body_payload = {
        **common,
        "target_polycount": 120000,
        "pose_mode": "a-pose",
        "texture_prompt": (
            "Gritty photorealistic survival-horror hulking pot-bellied mining foreman zombie, completely bald scarred head, "
            "heavy soiled olive-brown waxed canvas bib overalls with oxidized brass buckles, brass rivets, and front chest pocket, "
            "torn khaki-tan collared work shirt with rolled sleeves stained with dark coal dust and dried grime, "
            "thick weathered necrotic greyish-olive muscular arms and bare dirty feet with bruises and dried mud, "
            "ripped trouser knees, matte realistic PBR canvas fabric, tarnished brass, and skin pores, even diffuse albedo"
        ),
    }

    head_payload = {
        **common,
        "target_polycount": 90000,
        "texture_prompt": (
            "Ultra-detailed photorealistic menacing bald hulking mining foreman zombie male head, heavy Neanderthal brow ridge, "
            "weathered scarred bald scalp with deep wrinkles and old laceration scars, sunken milky-pale eyes, broad broken nose, "
            "bruised jowls, grimacing snarling mouth with stained crooked teeth, necrotic olive-grey skin with fine pores, "
            "coal dust grime and dried mud, torn khaki shirt collar, matte photorealistic PBR"
        ),
    }

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_head = pool.submit(run_task, api_key, "ForemanHead", SRC_ROOT / "MeshyHead", "multi-image-to-3d", head_payload, head_views)
        f_body = pool.submit(run_task, api_key, "ForemanBody", SRC_ROOT / "MeshyBody", "multi-image-to-3d", body_payload, body_views)

        body_id, body_rcpt = f_body.result()
        rig_id, rig_rcpt = run_task(
            api_key,
            "ForemanRig",
            SRC_ROOT / "MeshyRig",
            "rigging",
            {"input_task_id": body_id, "height_meters": 2.30},
            None,
        )
        head_id, head_rcpt = f_head.result()

    bal_after = s.get(API_BASE + "balance", timeout=20).json()
    summary = {
        "balance_before": bal_before.get("balance"),
        "balance_after": bal_after.get("balance"),
        "body_task_id": body_id,
        "head_task_id": head_id,
        "rig_task_id": rig_id,
    }
    write_json(SRC_ROOT / "meshy_base_summary.json", summary)
    print("ALL BASE MESHY TASKS COMPLETE:", json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
