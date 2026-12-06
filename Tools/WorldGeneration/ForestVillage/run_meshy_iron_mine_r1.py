"""IronMine-R1 Meshy 7.1 Multi-Image-to-3D Runner (smart gap-based 3-view slicer + proxy + SHA-256 receipts).

Security:
  - Reads MESHY_API_KEY strictly from process environment; never writes credentials to disk or logs.
  - Strips query strings from all saved URLs per meshy-api-pipeline.md.
Storage (WORKFLOW.md 4.1):
  - Inputs:  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1/TriViews/<asset_id>_3view.png
  - Outputs: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1/Meshy/<asset_id>/
"""
from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import ipaddress
import json
import os
import socket
import subprocess
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import requests
from PIL import Image

API_URL = "https://api.meshy.ai/openapi/v1/multi-image-to-3d"
BALANCE_URL = "https://api.meshy.ai/openapi/v1/balance"
LOCAL_PROXY = "http://127.0.0.1:7897"
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1")
TRIVIEW_DIR = SRC_ROOT / "TriViews"
MESHY_ROOT = SRC_ROOT / "Meshy"

ASSET_SPECS = {
    # P0 Dual-State Core Hero Landmarks (7)
    "A1_Headframe_Restored":      {"tier": "P0", "polycount": 36000},
    "A1_Headframe_Ruined":        {"tier": "P0", "polycount": 36000},
    "A2_MineAdit_Restored":       {"tier": "P0", "polycount": 32000},
    "A2_MineAdit_Ruined":         {"tier": "P0", "polycount": 36000},
    "A3_GateArch_Restored":       {"tier": "P0", "polycount": 30000},
    "A3_GateArch_Ruined":         {"tier": "P0", "polycount": 30000},
    "A4_BlastFurnace_Ruined":     {"tier": "P0", "polycount": 32000},
    # P1 Industrial & Narrative Props (4)
    "A5_OreCrusherShed_Restored": {"tier": "P1", "polycount": 32000},
    "A5_OreCrusherShed_Ruined":   {"tier": "P1", "polycount": 32000},
    "A6_WreckedOreWagon_Ruined":  {"tier": "P1", "polycount": 28000},
    "A7_CollapsedMinerTent_Ruined": {"tier": "P1", "polycount": 24000},
}

SETTINGS = {
    "ai_model": "meshy-7.1",
    "geometry_resolution": "standard",
    "should_texture": True,
    "texture_model": "meshy-7",
    "texture_resolution": "4k",
    "enable_pbr": True,
    "should_remesh": True,
    "save_pre_remeshed_model": True,
    "topology": "triangle",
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


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def make_session() -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=1.0):
            s.proxies.update({"http": LOCAL_PROXY, "https": LOCAL_PROXY})
    except OSError:
        pass
    return s


def slice_three_views_smart(sheet_path: Path, out_inputs_dir: Path, size: int = 1024) -> list[Path]:
    """Find the 2 true pure-background vertical valleys separating the 3 orthographic views
    (never clips wide overhangs or falls back to w//3) and normalize all 3 to 1024x1024 PNGs
    with 1:1 uniform scale and shared groundline alignment."""
    out_inputs_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(sheet_path).convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.int16)

    border = np.concatenate(
        [arr[:10, :, :].reshape(-1, 3), arr[-10:, :, :].reshape(-1, 3),
         arr[:, :10, :].reshape(-1, 3), arr[:, -10:, :].reshape(-1, 3)],
        axis=0,
    )
    bg = np.median(border, axis=0)
    bg_u8 = tuple(int(round(c)) for c in bg)

    max_diff = np.max(np.abs(arr - bg[None, None, :]), axis=2)
    fg = max_diff > 16
    col_fg = fg.sum(axis=0)
    empty = col_fg <= 2

    valleys = []
    in_v = False
    v0 = 0
    for x in range(w):
        if empty[x] and not in_v:
            in_v = True
            v0 = x
        elif not empty[x] and in_v:
            in_v = False
            valleys.append((v0, x - 1, x - v0))
    if in_v:
        valleys.append((v0, w - 1, w - v0))

    internal = [(a, b, wid) for a, b, wid in valleys if a > 5 and b < w - 6 and wid >= 4]
    if len(internal) != 2:
        raise RuntimeError(
            f"{sheet_path.name}: expected exactly 2 pure background valleys, found {len(internal)}: {internal}"
        )

    cut1 = (internal[0][0] + internal[0][1]) // 2
    cut2 = (internal[1][0] + internal[1][1]) // 2
    spans = [(0, cut1), (cut1, cut2), (cut2, w)]

    # Crop each view cleanly inside its own span (strictly clamped to [x0, x1] so zero neighbor bleed!)
    view_boxes = []
    for x0, x1 in spans:
        sub_fg = fg[:, x0:x1]
        ys, xs = np.where(sub_fg)
        if len(xs) == 0:
            raise RuntimeError(f"{sheet_path.name}: empty foreground in span {(x0, x1)}")
        pad = 6
        bx0 = max(x0, x0 + int(xs.min()) - pad)
        bx1 = min(x1, x0 + int(xs.max()) + 1 + pad)
        by0 = max(0, int(ys.min()) - pad)
        by1 = min(h, int(ys.max()) + 1 + pad)
        view_boxes.append((bx0, by0, bx1, by1))

    # Share exact global vertical span so groundline and top elevation align 1:1 across Front/Side/Back
    global_by0 = min(b[1] for b in view_boxes)
    global_by1 = max(b[3] for b in view_boxes)
    crops = [im.crop((bx0, global_by0, bx1, global_by1)) for bx0, _, bx1, _ in view_boxes]

    max_dim = max(max(c.size[0], c.size[1]) for c in crops)
    scale = int(size * 0.88) / max(1, max_dim)

    names = ("01_front.png", "02_side.png", "03_back.png")
    saved = []
    for name, crop in zip(names, crops):
        nw = max(1, int(round(crop.size[0] * scale)))
        nh = max(1, int(round(crop.size[1] * scale)))
        resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (size, size), bg_u8)
        canvas.paste(resized, ((size - nw) // 2, (size - nh) // 2))
        dst = out_inputs_dir / name
        canvas.save(dst, format="PNG")
        saved.append(dst)
    return saved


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
        return [str(ipaddress.IPv4Address(a["data"])) for a in data.get("Answer", []) if a.get("type") == 1]
    return []


def download_file(url: str, dest: Path):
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
        part.unlink(missing_ok=True)
        time.sleep(1)
    raise RuntimeError(f"Download failed for {dest.name}: {last_err}")


def run_asset(asset_id: str, key: str) -> dict:
    spec = ASSET_SPECS[asset_id]
    sheet_path = TRIVIEW_DIR / f"{asset_id}_3view.png"
    assert sheet_path.is_file(), f"Missing tri-view sheet: {sheet_path}"

    folder = MESHY_ROOT / asset_id
    inputs_dir = folder / "Inputs"
    dl_dir = folder / "downloads"
    folder.mkdir(parents=True, exist_ok=True)
    dl_dir.mkdir(parents=True, exist_ok=True)

    views = slice_three_views_smart(sheet_path, inputs_dir, size=1024)
    data_uris, input_meta = [], []
    for vp in views:
        raw = vp.read_bytes()
        data_uris.append("data:image/png;base64," + base64.b64encode(raw).decode("ascii"))
        input_meta.append({"file": vp.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})

    params = dict(SETTINGS, target_polycount=spec["polycount"])
    write_json(folder / "request.json", {"endpoint": API_URL, "parameters": params, "inputs": input_meta})

    sess = make_session()
    sess.headers["Authorization"] = f"Bearer {key}"

    task_file = folder / "task.json"
    if task_file.is_file():
        job_id = json.loads(task_file.read_text(encoding="utf-8"))["id"]
        print(f"[{asset_id}] Resuming Meshy task {job_id}", flush=True)
    else:
        payload = dict(params, image_urls=data_uris, texture_image_urls=data_uris)
        resp = sess.post(API_URL, json=payload, timeout=(30, 180))
        if not resp.ok:
            raise RuntimeError(f"[{asset_id}] HTTP {resp.status_code}: {sanitize(resp.text[:600], key)}")
        job_id = resp.json()["result"]
        write_json(task_file, {"id": job_id, "submitted_utc": stamp()})
        print(f"[{asset_id}] Submitted -> {job_id}", flush=True)

    while True:
        try:
            r = sess.get(f"{API_URL}/{job_id}", timeout=(20, 75))
            r.raise_for_status()
        except requests.RequestException as exc:
            print(f"[{asset_id}] Poll error: {type(exc).__name__}, retrying...", flush=True)
            time.sleep(10)
            continue
        task = r.json()
        write_json(folder / "status.json", sanitize(task, key))
        st = task.get("status", "UNKNOWN")
        print(f"[{asset_id}] {st} ({task.get('progress', 0)}%)", flush=True)
        if st == "SUCCEEDED":
            break
        if st in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"[{asset_id}] Meshy {st}: {sanitize(task.get('task_error'), key)}")
        time.sleep(10)

    dl_entries = []
    murls = task.get("model_urls") or {}
    for fmt in ("glb", "fbx"):
        if murls.get(fmt):
            dl_entries.append((f"model.{fmt}", murls[fmt]))
    if murls.get("pre_remeshed_glb"):
        dl_entries.append(("model_pre_remeshed.glb", murls["pre_remeshed_glb"]))
    if task.get("thumbnail_url"):
        suf = Path(urlsplit(task["thumbnail_url"]).path).suffix or ".png"
        dl_entries.append((f"thumbnail{suf}", task["thumbnail_url"]))
    for idx, tmap in enumerate(task.get("texture_urls") or []):
        for chan, url in (tmap or {}).items():
            if url:
                suf = Path(urlsplit(url).path).suffix or ".png"
                dl_entries.append((f"Textures/M{idx}_{chan}{suf}", url))

    files_rec = []
    for rel, url in dl_entries:
        dst = dl_dir / rel
        download_file(url, dst)
        files_rec.append({"file": rel, "bytes": dst.stat().st_size, "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()})
    receipt = {
        "asset_id": asset_id,
        "task_id": job_id,
        "completed_utc": stamp(),
        "consumed_credits": task.get("consumed_credits"),
        "files": files_rec,
    }
    write_json(folder / "delivery.json", receipt)
    print(f"[{asset_id}] DONE ({len(files_rec)} files)", flush=True)
    return receipt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", choices=("P0", "P1", "ALL"), default="ALL")
    ap.add_argument("--asset", action="append", help="Specific asset IDs to run")
    ap.add_argument("--slice-only", action="store_true", help="Only verify smart 3-view slicing without calling API")
    args = ap.parse_args()

    selected = args.asset or [aid for aid, sp in ASSET_SPECS.items() if args.tier == "ALL" or sp["tier"] == args.tier]

    if args.slice_only:
        for aid in selected:
            views = slice_three_views_smart(TRIVIEW_DIR / f"{aid}_3view.png", MESHY_ROOT / aid / "Inputs")
            print(f"[SLICE-OK] {aid:<30} -> {[v.name for v in views]}")
        return

    key = os.environ.get("MESHY_API_KEY", "").strip()
    if not key:
        raise SystemExit("MESHY_API_KEY environment variable is required.")

    sess = make_session()
    sess.headers["Authorization"] = f"Bearer {key}"
    bal_before = sess.get(BALANCE_URL, timeout=20).json()
    print(f"[MESHY] Balance BEFORE: {bal_before}", flush=True)

    results = {}
    with ThreadPoolExecutor(max_workers=min(5, len(selected))) as ex:
        futs = {ex.submit(run_asset, aid, key): aid for aid in selected}
        for fut in as_completed(futs):
            aid = futs[fut]
            results[aid] = fut.result()

    bal_after = sess.get(BALANCE_URL, timeout=20).json()
    print(f"[MESHY] Balance AFTER: {bal_after}", flush=True)
    write_json(MESHY_ROOT / "batch_receipt.json", {
        "completed_utc": stamp(),
        "balance_before": bal_before,
        "balance_after": bal_after,
        "assets": results,
    })


if __name__ == "__main__":
    main()
