"""Slice approved 16:9 3-view turnaround sheets into 3 matched 1024x1024 orthographic PNGs
and submit them to the Meshy Multi-Image-to-3D API (meshy-7.1, 2k PBR, GLB + FBX).

Security: Reads MESHY_API_KEY strictly from process environment; never writes credentials to disk.
Storage: Writes inputs, receipts, and downloaded GLB/FBX/PBR textures into F:/FPSGAMEData/ArtProduction/
SourceAssets/WorldGeneration/MountainObservatory/Meshy/<asset_id>/ (linked at D:/FPS3D/FPSGAME/SourceAssets/MountainObservatory).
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
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import requests
from PIL import Image

API_URL = "https://api.meshy.ai/openapi/v1/multi-image-to-3d"
LOCAL_PROXY = "http://127.0.0.1:7897"
MESHY_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Meshy")

SETTINGS = {
    "ai_model": "meshy-7.1",
    "geometry_resolution": "standard",
    "should_texture": True,
    "texture_model": "meshy-7",
    "texture_resolution": "2k",
    "enable_pbr": True,
    "should_remesh": True,
    "topology": "triangle",
    "target_polycount": 25000,
    "image_enhancement": False,
    "target_formats": ["glb", "fbx"],
}


def stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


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
    # Auto-detect local Clash/Mihomo proxy at 127.0.0.1:7897
    use_proxy = False
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=1.0):
            use_proxy = True
    except OSError:
        use_proxy = False
    if use_proxy:
        s.proxies.update({"http": LOCAL_PROXY, "https": LOCAL_PROXY})
        print(f"[MESHY] Using local proxy {LOCAL_PROXY}", flush=True)
    else:
        print("[MESHY] Using direct HTTPS connection", flush=True)
    return s


def slice_three_views(sheet_path: Path, out_inputs_dir: Path, size: int = 1024) -> list[Path]:
    """Slice a 3-panel horizontal turnaround sheet cleanly into 3 square PNGs with uniform scale."""
    out_inputs_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(sheet_path).convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.float32)

    # Estimate uniform background color from border pixels
    border = np.concatenate([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]], axis=0)
    bg = np.median(border, axis=0)
    bg_u8 = tuple(int(round(c)) for c in bg)

    # Split into 3 horizontal thirds, trimming 18px near internal panel seams to exclude thin divider lines
    thirds = [(0, w // 3 - 18), (w // 3 + 18, (2 * w) // 3 - 18), ((2 * w) // 3 + 18, w)]
    crops = []
    bboxes = []
    for x0, x1 in thirds:
        panel = arr[:, x0:x1, :]
        dist = np.linalg.norm(panel - bg[None, None, :], axis=2)
        mask = dist > 14.0
        ys, xs = np.where(mask)
        if len(xs) == 0:
            crops.append(im.crop((x0, 0, x1, h)))
            bboxes.append((0, 0, x1 - x0, h))
        else:
            pad = 12
            bx0 = max(0, int(xs.min()) - pad)
            bx1 = min(x1 - x0, int(xs.max()) + pad)
            by0 = max(0, int(ys.min()) - pad)
            by1 = min(h, int(ys.max()) + pad)
            crops.append(im.crop((x0 + bx0, by0, x0 + bx1, by1)))
            bboxes.append((bx0, by0, bx1, by1))

    # Preserve EXACT relative vertical/scale consistency across all 3 views!
    max_dim = max(max(c.size[0], c.size[1]) for c in crops)
    target_span = int(size * 0.86)
    scale = target_span / max(1, max_dim)

    names = ("01_front.png", "02_side.png", "03_back.png")
    saved = []
    for name, crop in zip(names, crops):
        nw = max(1, int(round(crop.size[0] * scale)))
        nh = max(1, int(round(crop.size[1] * scale)))
        resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (size, size), bg_u8)
        ox = (size - nw) // 2
        oy = (size - nh) // 2
        canvas.paste(resized, (ox, oy))
        dst = out_inputs_dir / name
        canvas.save(dst, format="PNG")
        saved.append(dst)
    return saved


def write_json(path: Path, data):
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


import functools
import ipaddress
import subprocess
import urllib.parse

@functools.lru_cache(maxsize=24)
def resolve_public_ips(host: str) -> list[str]:
    cmd = [
        "curl.exe", "-fsS", "--proxy", LOCAL_PROXY,
        "--connect-timeout", "10", "--max-time", "20",
        "https://dns.google/resolve?type=A&name=" + urllib.parse.quote(host, safe=""),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and res.stdout.strip():
        data = json.loads(res.stdout)
        ips = [str(ipaddress.IPv4Address(a["data"])) for a in data.get("Answer", []) if a.get("type") == 1]
        if ips:
            return ips
    return []


def download_file(sess: requests.Session, url: str, dest: Path):
    if dest.is_file() and dest.stat().st_size > 0:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    host = urllib.parse.urlsplit(url).hostname or ""
    ips = resolve_public_ips(host)
    socks_proxy = LOCAL_PROXY.replace("http://", "socks5://")
    cmds = []
    for ip in ips:
        cmds.append(["curl.exe", "-fsSL", "--retry", "2", "--connect-timeout", "15", "--max-time", "240",
                     "--proxy", socks_proxy, "--resolve", f"{host}:443:{ip}", "-o", str(part), url])
        cmds.append(["curl.exe", "-fsSL", "--retry", "2", "--connect-timeout", "15", "--max-time", "240",
                     "--proxy", LOCAL_PROXY, "--resolve", f"{host}:443:{ip}", "-o", str(part), url])
    cmds.append(["curl.exe", "-fsSL", "--retry", "2", "--connect-timeout", "15", "--max-time", "240", "--proxy", socks_proxy, "-o", str(part), url])
    last_err = ""
    for cmd in cmds:
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode == 0 and part.is_file() and part.stat().st_size > 0:
            part.replace(dest)
            return
        last_err = (proc.stderr or "")[:240]
        if part.exists():
            part.unlink(missing_ok=True)
        time.sleep(1)
    raise RuntimeError(f"Download failed for {dest.name}: {last_err}")


def run_asset(asset_id: str, sheet_path: Path, key: str, polycount: int = 25000) -> dict:
    folder = MESHY_ROOT / asset_id
    inputs_dir = folder / "Inputs"
    dl_dir = folder / "downloads"
    folder.mkdir(parents=True, exist_ok=True)
    dl_dir.mkdir(parents=True, exist_ok=True)

    # Copy full sheet for reference provenance
    sheet_dst = folder / f"{asset_id}_sheet{sheet_path.suffix}"
    if not sheet_dst.exists():
        sheet_dst.write_bytes(sheet_path.read_bytes())

    views = slice_three_views(sheet_path, inputs_dir, size=1024)
    data_uris = []
    input_meta = []
    for vp in views:
        raw = vp.read_bytes()
        data_uris.append("data:image/png;base64," + base64.b64encode(raw).decode("ascii"))
        input_meta.append({"file": vp.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})

    params = dict(SETTINGS, target_polycount=polycount)
    write_json(folder / "request.json", {"endpoint": API_URL, "parameters": params, "inputs": input_meta})

    sess = make_session()
    sess.headers["Authorization"] = f"Bearer {key}"

    task_file = folder / "task.json"
    if task_file.is_file():
        job_id = json.loads(task_file.read_text(encoding="utf-8"))["id"]
        print(f"[{asset_id}] Resuming existing Meshy task {job_id}", flush=True)
    else:
        payload = dict(params, image_urls=data_uris, texture_image_urls=data_uris)
        resp = sess.post(API_URL, json=payload, timeout=(30, 180))
        if not resp.ok:
            # Fallback to meshy-6 / meshy-5 if meshy-7.1 not available for this key tier
            err_msg = sanitize(resp.text[:500], key)
            print(f"[{asset_id}] meshy-7.1 HTTP {resp.status_code}: {err_msg}", flush=True)
            if resp.status_code in (400, 422):
                params_fb = {
                    "ai_model": "latest",
                    "should_texture": True,
                    "enable_pbr": True,
                    "should_remesh": True,
                    "topology": "triangle",
                    "target_polycount": polycount,
                }
                payload_fb = dict(params_fb, image_urls=data_uris)
                resp = sess.post(API_URL, json=payload_fb, timeout=(30, 180))
                if not resp.ok:
                    raise RuntimeError(f"[{asset_id}] Fallback HTTP {resp.status_code}: {sanitize(resp.text[:500], key)}")
                write_json(folder / "request.json", {"endpoint": API_URL, "parameters": params_fb, "inputs": input_meta})
            else:
                raise RuntimeError(f"[{asset_id}] HTTP {resp.status_code}: {err_msg}")
        job_id = resp.json()["result"]
        write_json(task_file, {"id": job_id, "submitted_utc": stamp()})
        print(f"[{asset_id}] Submitted Meshy task -> {job_id}", flush=True)

    # Poll until SUCCEEDED
    while True:
        try:
            r = sess.get(f"{API_URL}/{job_id}", timeout=(20, 75))
            r.raise_for_status()
        except requests.RequestException as exc:
            print(f"[{asset_id}] Poll transient error: {type(exc).__name__}, retrying...", flush=True)
            time.sleep(10)
            continue
        task = r.json()
        write_json(folder / "status.json", sanitize(task, key))
        st = task.get("status", "UNKNOWN")
        prog = task.get("progress", 0)
        print(f"[{asset_id}] {st} ({prog}%)", flush=True)
        if st == "SUCCEEDED":
            break
        if st in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"[{asset_id}] Meshy {st}: {sanitize(task.get('task_error'), key)}")
        time.sleep(10)

    # Download GLB, FBX, thumbnail, and PBR textures
    dl_entries = []
    murls = task.get("model_urls") or {}
    for fmt in ("glb", "fbx"):
        if murls.get(fmt):
            dl_entries.append((f"model.{fmt}", murls[fmt]))
    if task.get("thumbnail_url"):
        suf = Path(urlsplit(task["thumbnail_url"]).path).suffix or ".png"
        dl_entries.append((f"thumbnail{suf}", task["thumbnail_url"]))
    for idx, tmap in enumerate(task.get("texture_urls") or []):
        for chan, url in (tmap or {}).items():
            if url:
                suf = Path(urlsplit(url).path).suffix or ".png"
                dl_entries.append((f"Textures/M{idx}_{chan}{suf}", url))

    dl_sess = make_session()
    files_rec = []
    for rel, url in dl_entries:
        dst = dl_dir / rel
        download_file(dl_sess, url, dst)
        files_rec.append({
            "file": rel,
            "bytes": dst.stat().st_size,
            "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(),
        })
    receipt = {
        "asset_id": asset_id,
        "task_id": job_id,
        "completed_utc": stamp(),
        "consumed_credits": task.get("consumed_credits"),
        "files": files_rec,
    }
    write_json(folder / "delivery.json", receipt)
    print(f"[{asset_id}] DONE! Downloaded {len(files_rec)} files -> {dl_dir}", flush=True)
    return receipt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", action="append", required=True, help="asset_id=path_to_3view_sheet[:polycount]")
    args = ap.parse_args()
    key = os.environ.get("MESHY_API_KEY", "").strip()
    if not key:
        raise SystemExit("MESHY_API_KEY env var is required")

    jobs = []
    for spec in args.job:
        aid, rest = spec.split("=", 1)
        if "::" in rest:
            p_str, poly_str = rest.rsplit("::", 1)
            poly = int(poly_str)
        else:
            p_str, poly = rest, 25000
        jobs.append((aid.strip(), Path(p_str.strip()), poly))

    results = {}
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        futs = {ex.submit(run_asset, aid, path, key, poly): aid for aid, path, poly in jobs}
        for fut in as_completed(futs):
            aid = futs[fut]
            results[aid] = fut.result()
    print(json.dumps(results, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
