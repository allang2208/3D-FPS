"""Submit and download Meshy 7.1 Body + Close-Up Head + Auto-Rig for MineZombies shared Base Body A.

Security:
  - Reads MESHY_API_KEY strictly from environment variable (never stored on disk or printed).
  - Strips query strings from all URLs before writing receipt JSONs.
  - Uses local proxy 127.0.0.1:7897 per FPSGAME Meshy API convention.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import numpy as np
from PIL import Image
import requests

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies")
CONCEPT_DIR = SRC_ROOT / "Concept"
BODY_SHEET = CONCEPT_DIR / "MinerZombie_Body_3View.jpg"
HEAD_SHEET = CONCEPT_DIR / "MinerZombie_Head_3View.jpg"

API_BASE = "https://api.meshy.ai/openapi/v1/"
PROXY = {"http": "http://127.0.0.1:7897", "https": "http://127.0.0.1:7897"}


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


def make_session(api_key: str) -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    s.proxies.update(PROXY)
    s.headers["Authorization"] = f"Bearer {api_key}"
    s.headers["User-Agent"] = "FPSGAME-MineZombies-Meshy/1.0"
    return s


def split_three_views(sheet_path: Path, out_dir: Path, prefix: str, pad_ratio: float = 0.14) -> list[Path]:
    """Automatically split a 3-panel white-background turnaround into 3 clean 1024x1024 orthogonal views."""
    out_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(sheet_path).convert("RGB")
    arr = np.asarray(im)
    h, w, _ = arr.shape
    fg = (arr < 240).any(axis=2)
    col_has_fg = fg.sum(axis=0) > max(4, int(h * 0.01))

    # Find horizontal foreground spans (expect 3 panels: front, side, back)
    spans = []
    in_span = False
    start = 0
    for x in range(w):
        if col_has_fg[x] and not in_span:
            in_span = True
            start = x
        elif not col_has_fg[x] and in_span:
            in_span = False
            if x - start > w * 0.06:
                spans.append((start, x))
    if in_span and w - start > w * 0.06:
        spans.append((start, w))

    # Merge micro-gaps within same figure (e.g. gap between fingertips or collar)
    merged = []
    min_gap = int(w * 0.04)
    for s, e in spans:
        if merged and (s - merged[-1][1]) < min_gap:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))

    if len(merged) != 3:
        # Fallback to equal thirds trimmed to content
        third = w // 3
        merged = [(0, third), (third, 2 * third), (2 * third, w)]

    # Compute common vertical span across all 3 views for strict height alignment
    ys_all = np.where(fg.any(axis=1))[0]
    y0 = max(0, int(ys_all[0]) - 6)
    y1 = min(h, int(ys_all[-1]) + 7)
    span_y = y1 - y0

    max_panel_w = max(e - s for s, e in merged)
    box_sz = int(max(span_y, max_panel_w) * (1.0 + pad_ratio * 2.0))

    names = [f"{prefix}_01_front.png", f"{prefix}_02_side.png", f"{prefix}_03_back.png"]
    saved = []
    thumbs = []
    for (x0, x1), fname in zip(merged, names):
        sub = arr[y0:y1, max(0, x0 - 4):min(w, x1 + 4), :].copy()
        # Clean near-white background speckles
        bg_mask = (sub[..., 0] > 245) & (sub[..., 1] > 245) & (sub[..., 2] > 245)
        sub[bg_mask] = 255
        sub_im = Image.fromarray(sub, mode="RGB")
        canvas = Image.new("RGB", (box_sz, box_sz), (255, 255, 255))
        ox = (box_sz - sub_im.width) // 2
        oy = (box_sz - sub_im.height) // 2
        canvas.paste(sub_im, (ox, oy))
        sq = canvas.resize((1024, 1024), Image.Resampling.LANCZOS)
        dst = out_dir / fname
        sq.save(dst, optimize=True)
        saved.append(dst)
        thumbs.append(sq.resize((320, 320), Image.Resampling.LANCZOS))

    strip = Image.new("RGB", (320 * 3, 320), (245, 245, 245))
    for i, t in enumerate(thumbs):
        strip.paste(t, (i * 320, 0))
    strip.save(out_dir / f"{prefix}_views_strip.png")
    print(f"[{prefix}] Prepared 3 aligned views: spans={merged}, y=({y0},{y1}), box={box_sz}", flush=True)
    return saved


def img_data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def download_binary(api_key: str, url: str, dst: Path) -> dict:
    s = make_session(api_key)
    s.headers.pop("Authorization", None)  # CDN signed URLs must not get Bearer header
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

    # Poll until complete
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
        print(f"[{role}] status={status} progress={progress}%", flush=True)
        if status == "SUCCEEDED":
            break
        if status in ("FAILED", "CANCELED"):
            write_json(out_dir / "failed_status.json", {
                "id": task_id, "status": status, "task_error": data.get("task_error")
            })
            raise RuntimeError(f"[{role}] Task {task_id} ended with {status}: {data.get('task_error')}")
        time.sleep(8)

    # Download artifacts immediately (3-day retention limit!)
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
                    downloads[k] = download_binary(api_key, u, dst)
                else:
                    downloads[k] = {"file": str(dst), "bytes": dst.stat().st_size, "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(), "source_url": sanitize_url(u)}
        basic_anims = res.get("basic_animations", {})
        if isinstance(basic_anims, dict):
            for ak, au in basic_anims.items():
                if isinstance(au, str) and (ak.endswith("_glb_url") or ak.endswith("_fbx_url")):
                    ext = ".glb" if ak.endswith("_glb_url") else ".fbx"
                    dst = out_dir / f"basic_{ak.replace('_glb_url','').replace('_fbx_url','')}{ext}"
                    if not dst.exists():
                        downloads[f"basic_{ak}"] = download_binary(api_key, au, dst)
    else:
        murls = data.get("model_urls", {})
        for fmt in ("glb", "fbx"):
            u = murls.get(fmt)
            if u:
                dst = out_dir / f"{role}.{fmt}"
                if not dst.exists():
                    downloads[f"model_{fmt}"] = download_binary(api_key, u, dst)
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
                            ext = ".png"
                            dst = tex_dir / f"{role}_{idx}_{map_name}{ext}"
                            if not dst.exists():
                                downloads[f"tex_{idx}_{map_name}"] = download_binary(api_key, u, dst)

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
    api_key = os.environ.get("MESHY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("MESHY_API_KEY environment variable is required.")

    s = make_session(api_key)
    bal_before = s.get(API_BASE + "balance", timeout=20).json()
    print(f"Balance BEFORE: {bal_before.get('balance')}", flush=True)

    body_views = split_three_views(BODY_SHEET, SRC_ROOT / "MeshyBody" / "Views", "body")
    head_views = split_three_views(HEAD_SHEET, SRC_ROOT / "MeshyHead" / "Views", "head")

    common = {
        "ai_model": "meshy-7.1",
        "geometry_resolution": "2k",
        "texture_model": "meshy-7",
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
            "Gritty photorealistic survival-horror miner zombie, olive-khaki tattered collared work shirt "
            "with rolled sleeves and coal soot stains, torn charcoal-brown canvas work trousers with ripped knees, "
            "necrotic greyish-olive skin with dried blood and mud grime, bare dirty feet, realistic matte PBR fabric "
            "and skin pores, even diffuse albedo with no harsh baked shadows"
        ),
    }

    head_payload = {
        **common,
        "target_polycount": 90000,
        "texture_prompt": (
            "Ultra-detailed photorealistic gaunt rotting miner zombie male head, necrotic olive-grey weathered skin "
            "with fine pores, coal dust, dried mud, dark dried blood streaks on left temple and mouth, sunken milky eyes, "
            "stained teeth in slightly parted jaw, bald weathered scalp, detailed ears, ragged olive shirt collar"
        ),
    }

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_head = pool.submit(run_task, api_key, "MinerHead", SRC_ROOT / "MeshyHead", "multi-image-to-3d", head_payload, head_views)
        f_body = pool.submit(run_task, api_key, "MinerBody", SRC_ROOT / "MeshyBody", "multi-image-to-3d", body_payload, body_views)

        body_id, body_rcpt = f_body.result()
        rig_id, rig_rcpt = run_task(
            api_key,
            "MinerRig",
            SRC_ROOT / "MeshyRig",
            "rigging",
            {"input_task_id": body_id, "height_meters": 1.78},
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
