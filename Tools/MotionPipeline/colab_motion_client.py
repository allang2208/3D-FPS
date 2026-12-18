"""FPSGAME Local Client for the Colab Ultra Motion Worker.

Supports dual transport:
  1. Direct HTTPS (Cloudflare Quick Tunnel -> FastAPI worker, via local proxy 127.0.0.1:7897)
  2. Google Drive Queue fallback (via Antigravity `gdrive` CLI, auto-configured with local proxy)

Automatically discovers the active Colab tunnel URL and Bearer token from
Google Drive (`FPSGAME_MotionBridge/session.json` + `config/token.txt`), storing
credentials ONLY in `%LOCALAPPDATA%/FPSGAME/colab_motion.json` (never inside the repo).

Also renders local multi-variant 3D wireframe preview contact sheets (`PREVIEW_<prefix>_sheet.png`)
and looping animated GIFs (`PREVIEW_<prefix>.gif`) from downloaded SMPL-H `.npz` candidates so
the user can visually review motion arcs and pick a winner before Blender 60fps retargeting.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = Path(__file__).resolve().parent
DEFAULT_PROXY = "http://127.0.0.1:7897"

WORKER_PROFILES: Dict[str, Dict[str, Any]] = {
    "hymotion": {
        "drive_root": "FPSGAME_MotionBridge",
        "cache_file": "colab_motion.json",
        "notebook": TOOLS_DIR / "colab_motion_worker.ipynb",
        "shortcut_name": "FPSGAME Colab 动作工坊.url",
        "url_env": "COLAB_MOTION_URL",
        "token_env": "COLAB_MOTION_TOKEN",
        "hint": "Double-click Desktop shortcut 'FPSGAME Colab 动作工坊' and click Run All in Colab (A100/L4/T4 GPU).",
    },
    "kimodo": {
        "drive_root": "FPSGAME_KimodoBridge",
        "cache_file": "colab_kimodo.json",
        "notebook": TOOLS_DIR / "colab_kimodo_worker.ipynb",
        "shortcut_name": "FPSGAME Colab Kimodo 动作工坊.url",
        "url_env": "COLAB_KIMODO_URL",
        "token_env": "COLAB_KIMODO_TOKEN",
        "hint": "Double-click Desktop shortcut 'FPSGAME Colab Kimodo 动作工坊' and click Run All in Colab (T4/L4/A100 GPU).",
    },
}

ACTIVE_WORKER = "hymotion"
DEFAULT_NOTEBOOK = WORKER_PROFILES["hymotion"]["notebook"]
DRIVE_ROOT_NAME = WORKER_PROFILES["hymotion"]["drive_root"]
DEFAULT_SHORTCUT_NAME = WORKER_PROFILES["hymotion"]["shortcut_name"]
LOCAL_CACHE_FILENAME = WORKER_PROFILES["hymotion"]["cache_file"]
URL_ENV_KEY = WORKER_PROFILES["hymotion"]["url_env"]
TOKEN_ENV_KEY = WORKER_PROFILES["hymotion"]["token_env"]


def set_worker_profile(worker: str) -> None:
    global ACTIVE_WORKER, DEFAULT_NOTEBOOK, DRIVE_ROOT_NAME, DEFAULT_SHORTCUT_NAME
    global LOCAL_CACHE_FILENAME, URL_ENV_KEY, TOKEN_ENV_KEY
    prof = WORKER_PROFILES[worker]
    ACTIVE_WORKER = worker
    DEFAULT_NOTEBOOK = prof["notebook"]
    DRIVE_ROOT_NAME = prof["drive_root"]
    DEFAULT_SHORTCUT_NAME = prof["shortcut_name"]
    LOCAL_CACHE_FILENAME = prof["cache_file"]
    URL_ENV_KEY = prof["url_env"]
    TOKEN_ENV_KEY = prof["token_env"]

SMPLH_EDGES: List[Tuple[int, int]] = [
    (0, 1), (1, 4), (4, 7), (7, 10),    # Left leg
    (0, 2), (2, 5), (5, 8), (8, 11),    # Right leg
    (0, 3), (3, 6), (6, 9), (9, 12), (12, 15),  # Spine & Head
    (9, 13), (13, 16), (16, 18), (18, 20),      # Left arm
    (9, 14), (14, 17), (17, 19), (19, 21),      # Right arm
]


def local_cache_path() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / ".config"))
    return base / "FPSGAME" / LOCAL_CACHE_FILENAME


def load_local_cache() -> Dict[str, Any]:
    p = local_cache_path()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_local_cache(data: Dict[str, Any]) -> None:
    p = local_cache_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _detect_windows_system_proxy() -> Optional[str]:
    if os.name != "nt":
        return None
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        ) as key:
            enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
            if not enabled:
                return None
            server, _ = winreg.QueryValueEx(key, "ProxyServer")
            server = str(server).strip()
            if not server:
                return None
            if "=" in server:
                parts = dict(p.split("=", 1) for p in server.split(";") if "=" in p)
                server = parts.get("https") or parts.get("http") or next(iter(parts.values()))
            if "://" not in server:
                server = f"http://{server}"
            return server
    except Exception:
        return None


def detect_proxy(explicit_proxy: Optional[str]) -> Optional[str]:
    if explicit_proxy is not None:
        return explicit_proxy.strip() or None
    for env_key in ("COLAB_MOTION_PROXY", "COLAB_AUDIO_PROXY", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    sys_proxy = _detect_windows_system_proxy()
    if sys_proxy:
        return sys_proxy
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=0.5):
            return DEFAULT_PROXY
    except OSError:
        return None


def make_http_client(proxy: Optional[str], timeout: float = 60.0) -> httpx.Client:
    kwargs: Dict[str, Any] = {"timeout": timeout, "follow_redirects": True}
    if proxy:
        kwargs["proxy"] = proxy
    return httpx.Client(**kwargs)


# ---------------------------------------------------------------------------
# gdrive CLI Bridge Helpers (auto-injects detected local proxy)
# ---------------------------------------------------------------------------


def find_gdrive_cmd() -> Optional[str]:
    exe = shutil.which("gdrive")
    if exe:
        return exe
    fallback = Path.home() / ".gemini" / "config" / "plugins" / "gdrive" / "skills" / "gdrive" / "scripts" / "gdrive.cmd"
    if fallback.exists():
        return str(fallback)
    return None


def run_gdrive(
    args: List[str],
    check: bool = True,
    retries: int = 4,
    proxy: Optional[str] = None,
) -> Tuple[int, str, str]:
    cmd = find_gdrive_cmd()
    if not cmd:
        raise RuntimeError("gdrive CLI not found. Enable the Google Drive plugin or pass --url and --token.")
    env = os.environ.copy()
    eff_proxy = detect_proxy(proxy)
    if eff_proxy and "agy-plugin-cli" not in cmd.lower():
        env["HTTP_PROXY"] = eff_proxy
        env["HTTPS_PROXY"] = eff_proxy
        env["http_proxy"] = eff_proxy
        env["https_proxy"] = eff_proxy
        env["NO_PROXY"] = "127.0.0.1,localhost,::1"
        env["no_proxy"] = "127.0.0.1,localhost,::1"
    last_proc = None
    for attempt in range(retries):
        proc = subprocess.run([cmd, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        last_proc = proc
        if proc.returncode == 0:
            return proc.returncode, proc.stdout, proc.stderr
        combined = f"{proc.stderr}\n{proc.stdout}"
        if ("RATE_LIMIT_EXCEEDED" in combined or "rateLimitExceeded" in combined or "429" in combined) and attempt < retries - 1:
            delay = 2.0 * (2**attempt)
            print(f"[gdrive] Rate limited, retrying in {delay:.0f}s ({attempt + 1}/{retries - 1})...", flush=True)
            time.sleep(delay)
            continue
        break
    assert last_proc is not None
    if check and last_proc.returncode != 0:
        raise RuntimeError(
            f"gdrive {' '.join(args)} failed ({last_proc.returncode}): {last_proc.stderr.strip() or last_proc.stdout.strip()}"
        )
    return last_proc.returncode, last_proc.stdout, last_proc.stderr


def gdrive_json(args: List[str], proxy: Optional[str] = None) -> Any:
    _rc, out, _err = run_gdrive(["--json", *args], check=True, proxy=proxy)
    return json.loads(out) if out.strip() else {}


def gdrive_extract_items(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("files", "items", "results", "data"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return []


def gdrive_find_folder(
    name: str,
    parent_id: Optional[str] = None,
    create_if_missing: bool = False,
    proxy: Optional[str] = None,
) -> Optional[str]:
    if parent_id:
        data = gdrive_json(["readonly", "ls", parent_id, "--max", "200"], proxy=proxy)
        for item in gdrive_extract_items(data):
            if item.get("name") == name and "folder" in str(item.get("mimeType", "")):
                return item["id"]
    else:
        data = gdrive_json(["readonly", "search", "--name-exact", name, "--type", "folder"], proxy=proxy)
        items = gdrive_extract_items(data)
        if items:
            return items[0]["id"]
    if create_if_missing:
        cmd = ["mutate", "mkdir", name]
        if parent_id:
            cmd += ["--parent", parent_id]
        _rc, out, _err = run_gdrive(cmd, check=True, proxy=proxy)
        try:
            created = json.loads(out)
            if isinstance(created, dict) and created.get("id"):
                return created["id"]
        except Exception:
            pass
        return gdrive_find_folder(name, parent_id=parent_id, create_if_missing=False, proxy=proxy)
    return None


def gdrive_find_child(parent_id: str, name: str, proxy: Optional[str] = None) -> Optional[Dict[str, Any]]:
    data = gdrive_json(["readonly", "ls", parent_id, "--max", "200"], proxy=proxy)
    for item in gdrive_extract_items(data):
        if item.get("name") == name:
            return item
    return None


def gdrive_sync_session(proxy: Optional[str] = None) -> Dict[str, Any]:
    root_id = gdrive_find_folder(DRIVE_ROOT_NAME, create_if_missing=False, proxy=proxy)
    if not root_id:
        raise RuntimeError(
            f"Google Drive folder '{DRIVE_ROOT_NAME}' not found. Run deploy-notebook & start Colab Motion Studio first."
        )
    cache = load_local_cache()
    cache["drive_root_id"] = root_id

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        sess_item = gdrive_find_child(root_id, "session.json", proxy=proxy)
        if sess_item:
            sess_path = tmp / "session.json"
            run_gdrive(["readonly", "download", sess_item["id"], "--out", str(sess_path)], proxy=proxy)
            sess_data = json.loads(sess_path.read_text(encoding="utf-8"))
            cache["session"] = sess_data
            if sess_data.get("tunnel_url"):
                cache["url"] = sess_data["tunnel_url"]

        cfg_id = gdrive_find_folder("config", parent_id=root_id, create_if_missing=False, proxy=proxy)
        if cfg_id:
            tok_item = gdrive_find_child(cfg_id, "token.txt", proxy=proxy)
            if tok_item:
                tok_path = tmp / "token.txt"
                run_gdrive(["readonly", "download", tok_item["id"], "--out", str(tok_path)], proxy=proxy)
                tok = tok_path.read_text(encoding="utf-8").strip()
                if tok:
                    cache["token"] = tok

    cache["synced_at"] = utc_now_iso()
    save_local_cache(cache)
    return cache


def resolve_connection(args: argparse.Namespace, allow_drive_sync: bool = True) -> Tuple[Optional[str], Optional[str]]:
    proxy = detect_proxy(getattr(args, "proxy", None))
    cache = load_local_cache()
    url = getattr(args, "url", None) or os.environ.get(URL_ENV_KEY) or cache.get("url")
    token = getattr(args, "token", None) or os.environ.get(TOKEN_ENV_KEY) or cache.get("token")
    if (not url or not token) and allow_drive_sync and find_gdrive_cmd():
        try:
            cache = gdrive_sync_session(proxy=proxy)
            url = url or cache.get("url")
            token = token or cache.get("token")
        except Exception:
            pass
    if url:
        url = url.rstrip("/")
    return url, token


# ---------------------------------------------------------------------------
# Local Motion Preview Renderer (PIL Contact Sheet + Looping Animated GIF)
# ---------------------------------------------------------------------------


def _project_points(pts: np.ndarray, yaw_deg: float, pitch_deg: float, center: np.ndarray, scale: float, cx: float, cy: float) -> np.ndarray:
    """Orthographic 3D projection of SMPL-H Y-up coordinates to 2D canvas coordinates."""
    p = pts - center[None, :]
    yr = math.radians(yaw_deg)
    pr = math.radians(pitch_deg)
    cyw, syw = math.cos(yr), math.sin(yr)
    cp, sp = math.cos(pr), math.sin(pr)
    # Rotate around Y (yaw)
    x1 = p[:, 0] * cyw + p[:, 2] * syw
    y1 = p[:, 1]
    z1 = -p[:, 0] * syw + p[:, 2] * cyw
    # Rotate around X (pitch)
    y2 = y1 * cp - z1 * sp
    px = cx + x1 * scale
    py = cy - y2 * scale
    return np.stack([px, py], axis=-1)


def render_motion_previews(npz_paths: List[Path], out_dir: Path, prefix: str) -> Dict[str, Optional[str]]:
    """Render side-by-side keyframe contact sheet PNG and looping animated GIF from SMPL-H NPZ files."""
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return {"sheet_png": None, "preview_gif": None}

    loaded: List[Tuple[str, np.ndarray, float]] = []
    for p in npz_paths:
        if not p.exists():
            continue
        d = np.load(str(p), allow_pickle=True)
        if "joints3d" not in d:
            continue
        j3 = np.asarray(d["joints3d"], dtype=np.float32)[:, :22, :]
        fps = float(d["fps"]) if "fps" in d else 30.0
        loaded.append((p.stem, j3, fps))

    if not loaded:
        return {"sheet_png": None, "preview_gif": None}

    # --- 1) Contact Sheet PNG: each row = 1 variant, 6 evenly spaced keyframes ---
    n_cols = 6
    cell_w, cell_h = 220, 240
    header_h = 34
    sheet = Image.new("RGB", (cell_w * n_cols, header_h + cell_h * len(loaded)), (18, 22, 28))
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), f"FPSGAME Motion Candidates: {prefix}  (3/4 Isometric View, Green Dot = Foot Ground Contact)", fill=(220, 228, 238))

    for row_i, (label, j3, fps) in enumerate(loaded):
        T = j3.shape[0]
        floor_y = float(np.min(j3[:, [7, 8, 10, 11], 1]))
        center = np.array([float(np.mean(j3[:, 0, 0])), floor_y + 0.90, float(np.mean(j3[:, 0, 2]))], dtype=np.float32)
        scale = 92.0
        idxs = np.linspace(0, max(0, T - 1), n_cols).astype(int)
        y0 = header_h + row_i * cell_h
        for col_i, f_idx in enumerate(idxs):
            x0 = col_i * cell_w
            draw.rectangle([x0 + 2, y0 + 2, x0 + cell_w - 3, y0 + cell_h - 3], outline=(46, 54, 66), fill=(24, 29, 36))
            cx, cy = x0 + cell_w * 0.5, y0 + cell_h * 0.56
            # Floor grid cross
            floor_pts = np.array(
                [[-0.6, floor_y, 0.0], [0.6, floor_y, 0.0], [0.0, floor_y, -0.6], [0.0, floor_y, 0.6]],
                dtype=np.float32,
            ) + np.array([center[0], 0.0, center[2]], dtype=np.float32)
            fp = _project_points(floor_pts, 32.0, 14.0, center, scale, cx, cy)
            draw.line([tuple(fp[0]), tuple(fp[1])], fill=(52, 62, 74), width=1)
            draw.line([tuple(fp[2]), tuple(fp[3])], fill=(52, 62, 74), width=1)

            pts2d = _project_points(j3[f_idx], 32.0, 14.0, center, scale, cx, cy)
            for a, b in SMPLH_EDGES:
                col = (120, 200, 255) if a in (1, 4, 7, 13, 16, 18) else (255, 175, 110) if a in (2, 5, 8, 14, 17, 19) else (225, 235, 245)
                draw.line([tuple(pts2d[a]), tuple(pts2d[b])], fill=col, width=3)
            for j_id in range(22):
                px, py = pts2d[j_id]
                is_contact = j_id in (7, 8, 10, 11) and (j3[f_idx, j_id, 1] <= floor_y + 0.06)
                r = 4 if is_contact else 2
                c = (80, 240, 140) if is_contact else (245, 245, 245)
                draw.ellipse([px - r, py - r, px + r, py + r], fill=c)
            t_sec = f_idx / max(fps, 1.0)
            tag = f"#{row_i + 1} {t_sec:.2f}s" if col_i == 0 else f"{t_sec:.2f}s"
            draw.text((x0 + 8, y0 + 6), tag, fill=(195, 208, 224))
            if col_i == 0:
                draw.text((x0 + 8, y0 + cell_h - 18), label[-24:], fill=(135, 150, 170))

    sheet_path = out_dir / f"PREVIEW_{prefix}_sheet.png"
    sheet.save(str(sheet_path))

    # --- 2) Synchronized Side-by-Side Animated GIF (15 fps preview) ---
    n_var = len(loaded)
    tile_w, tile_h = 240, 260
    max_t = max(j3.shape[0] for _, j3, _ in loaded)
    step = max(1, int(round(loaded[0][2] / 15.0)))
    gif_frames: List[Image.Image] = []
    centers = []
    floors = []
    for _, j3, _ in loaded:
        fy = float(np.min(j3[:, [7, 8, 10, 11], 1]))
        floors.append(fy)
        centers.append(np.array([float(np.mean(j3[:, 0, 0])), fy + 0.90, float(np.mean(j3[:, 0, 2]))], dtype=np.float32))

    for t in range(0, max_t, step):
        im = Image.new("RGB", (tile_w * n_var, tile_h), (18, 22, 28))
        d2 = ImageDraw.Draw(im)
        for vi, (label, j3, fps) in enumerate(loaded):
            f_idx = min(t, j3.shape[0] - 1)
            x0 = vi * tile_w
            d2.rectangle([x0 + 2, 2, x0 + tile_w - 3, tile_h - 3], outline=(48, 56, 68), fill=(24, 29, 36))
            cx, cy = x0 + tile_w * 0.5, tile_h * 0.56
            fy = floors[vi]
            ctr = centers[vi]
            pts2d = _project_points(j3[f_idx], 32.0, 14.0, ctr, 96.0, cx, cy)
            for a, b in SMPLH_EDGES:
                col = (120, 200, 255) if a in (1, 4, 7, 13, 16, 18) else (255, 175, 110) if a in (2, 5, 8, 14, 17, 19) else (225, 235, 245)
                d2.line([tuple(pts2d[a]), tuple(pts2d[b])], fill=col, width=3)
            for j_id in (7, 8, 10, 11):
                if j3[f_idx, j_id, 1] <= fy + 0.06:
                    px, py = pts2d[j_id]
                    d2.ellipse([px - 4, py - 4, px + 4, py + 4], fill=(80, 240, 140))
            d2.text((x0 + 10, 8), f"#{vi + 1}  {f_idx / max(fps, 1.0):.2f}s", fill=(225, 232, 242))
        gif_frames.append(im)

    gif_path = out_dir / f"PREVIEW_{prefix}.gif"
    if gif_frames:
        gif_frames[0].save(
            str(gif_path),
            save_all=True,
            append_images=gif_frames[1:],
            duration=67,
            loop=0,
            optimize=True,
        )
    return {"sheet_png": str(sheet_path), "preview_gif": str(gif_path) if gif_path.exists() else None}


# ---------------------------------------------------------------------------
# Transports: HTTP & Google Drive Queue
# ---------------------------------------------------------------------------


class ColabJobError(RuntimeError):
    """Raised when Colab received the job and execution itself failed."""


def http_check_health(url: str, token: str, proxy: Optional[str]) -> Dict[str, Any]:
    with make_http_client(proxy, timeout=12.0) as client:
        r = client.get(f"{url}/v1/health", headers={"Authorization": f"Bearer {token}"})
        r.raise_for_status()
        return r.json()


def http_run_job(
    url: str,
    token: str,
    proxy: Optional[str],
    payload: Dict[str, Any],
    out_dir: Path,
    ref_video: Optional[Path],
    poll_sec: float,
    timeout_sec: float,
) -> Dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    with make_http_client(proxy, timeout=120.0) as client:
        if ref_video:
            with ref_video.open("rb") as fv:
                r = client.post(
                    f"{url}/v1/jobs",
                    headers=headers,
                    data={"payload_json": json.dumps(payload, ensure_ascii=False)},
                    files={"ref_video": (ref_video.name, fv, "application/octet-stream")},
                )
        else:
            r = client.post(f"{url}/v1/jobs", headers=headers, json=payload)
        r.raise_for_status()
        job = r.json()
        jid = job["job_id"]
        print(f"[HTTP] Submitted motion job {jid} (engine={payload['engine']}, variants={payload['num_variants']})", flush=True)

        deadline = time.time() + timeout_sec
        state = job
        while time.time() < deadline:
            time.sleep(poll_sec)
            pr = client.get(f"{url}/v1/jobs/{jid}", headers=headers)
            pr.raise_for_status()
            state = pr.json()
            st = state.get("status")
            if st == "succeeded":
                break
            if st == "failed":
                raise ColabJobError(f"Colab motion job {jid} failed: {state.get('error')}")
            print(f"[HTTP] {jid}: {st}...", flush=True)
        else:
            raise TimeoutError(f"Colab motion job {jid} timed out after {timeout_sec:.0f}s")

        cand_dir = out_dir / "Candidates"
        cand_dir.mkdir(parents=True, exist_ok=True)
        for fname in state.get("artifacts", []):
            fr = client.get(f"{url}/v1/jobs/{jid}/files/{fname}", headers=headers, timeout=180.0)
            fr.raise_for_status()
            (cand_dir / fname).write_bytes(fr.content)
        return state


def drive_run_job(
    payload: Dict[str, Any],
    out_dir: Path,
    ref_video: Optional[Path],
    poll_sec: float,
    timeout_sec: float,
    proxy: Optional[str] = None,
) -> Dict[str, Any]:
    root_id = gdrive_find_folder(DRIVE_ROOT_NAME, create_if_missing=False, proxy=proxy)
    if not root_id:
        raise RuntimeError(f"Google Drive '{DRIVE_ROOT_NAME}' not found. Start Colab Motion Studio first.")
    inbox_id = gdrive_find_folder("inbox", parent_id=root_id, create_if_missing=True, proxy=proxy)
    outbox_id = gdrive_find_folder("outbox", parent_id=root_id, create_if_missing=True, proxy=proxy)
    refs_id = gdrive_find_folder("refs", parent_id=root_id, create_if_missing=True, proxy=proxy)
    assert inbox_id and outbox_id and refs_id

    jid = f"dmjob_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    job_payload = dict(payload)
    job_payload["job_id"] = jid
    job_payload["mirror_to_drive"] = True

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        if ref_video:
            ref_name = f"{jid}_{ref_video.name}"
            ref_copy = tmp / ref_name
            shutil.copy2(ref_video, ref_copy)
            run_gdrive(["mutate", "upload", str(ref_copy), "--parent", refs_id], proxy=proxy)
            job_payload["ref_video_drive_rel"] = f"refs/{ref_name}"

        req_path = tmp / f"{jid}.json"
        req_path.write_text(json.dumps(job_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        run_gdrive(["mutate", "upload", str(req_path), "--parent", inbox_id], proxy=proxy)
        print(f"[DriveQueue] Uploaded motion job {jid} -> {DRIVE_ROOT_NAME}/inbox/{jid}.json", flush=True)

        deadline = time.time() + timeout_sec
        job_folder_id: Optional[str] = None
        state: Dict[str, Any] = {}
        while time.time() < deadline:
            time.sleep(max(poll_sec, 4.0))
            if not job_folder_id:
                job_folder_id = gdrive_find_folder(jid, parent_id=outbox_id, create_if_missing=False, proxy=proxy)
            if not job_folder_id:
                print(f"[DriveQueue] Waiting for Colab worker to pick up {jid}...", flush=True)
                continue
            jmeta = gdrive_find_child(job_folder_id, "job.json", proxy=proxy)
            if not jmeta:
                continue
            local_j = tmp / "job.json"
            run_gdrive(["readonly", "download", jmeta["id"], "--out", str(local_j)], proxy=proxy)
            state = json.loads(local_j.read_text(encoding="utf-8"))
            st = state.get("status")
            if st == "succeeded":
                break
            if st == "failed":
                raise ColabJobError(f"Drive motion job {jid} failed: {state.get('error')}")
            print(f"[DriveQueue] {jid}: {st}...", flush=True)
        else:
            raise TimeoutError(f"Drive motion job {jid} timed out after {timeout_sec:.0f}s")

        assert job_folder_id
        cand_dir = out_dir / "Candidates"
        cand_dir.mkdir(parents=True, exist_ok=True)
        listing = gdrive_json(["readonly", "ls", job_folder_id, "--max", "200"], proxy=proxy)
        for item in gdrive_extract_items(listing):
            name = item.get("name", "")
            if any(name.lower().endswith(ext) for ext in (".npz", ".bvh", ".fbx", ".html")):
                run_gdrive(["readonly", "download", item["id"], "--out", str(cand_dir / name)], proxy=proxy)
        return state


# ---------------------------------------------------------------------------
# Desktop Shortcut Helper
# ---------------------------------------------------------------------------


def write_desktop_shortcut(file_id: str, shortcut_path: Optional[Path] = None) -> Path:
    url = f"https://colab.research.google.com/drive/{file_id}"
    if shortcut_path is None:
        desktop = Path.home() / "Desktop"
        shortcut_path = desktop / DEFAULT_SHORTCUT_NAME
    shortcut_path.parent.mkdir(parents=True, exist_ok=True)
    edge_exe = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    lines = ["[InternetShortcut]", f"URL={url}"]
    if Path(edge_exe).exists():
        lines.extend([f"IconFile={edge_exe}", "IconIndex=0"])
    shortcut_path.write_text("\r\n".join(lines), encoding="utf-8")
    return shortcut_path


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def cmd_sync_session(args: argparse.Namespace) -> None:
    proxy = detect_proxy(args.proxy)
    cache = gdrive_sync_session(proxy=proxy)
    redacted = {
        "drive_root_id": cache.get("drive_root_id"),
        "notebook_file_id": cache.get("notebook_file_id"),
        "url": cache.get("url"),
        "token_present": bool(cache.get("token")),
        "synced_at": cache.get("synced_at"),
        "session": cache.get("session"),
    }
    print(json.dumps(redacted, indent=2, ensure_ascii=False))


def cmd_deploy_notebook(args: argparse.Namespace) -> None:
    proxy = detect_proxy(args.proxy)
    nb = Path(args.notebook).resolve() if args.notebook else DEFAULT_NOTEBOOK.resolve()
    if not nb.exists():
        raise SystemExit(f"Notebook not found: {nb}")
    root_id = gdrive_find_folder(DRIVE_ROOT_NAME, create_if_missing=True, proxy=proxy)
    assert root_id
    for sub in ("config", "inbox", "outbox", "processed", "failed", "refs"):
        gdrive_find_folder(sub, parent_id=root_id, create_if_missing=True, proxy=proxy)

    mime = "application/vnd.google.colaboratory"
    existing = gdrive_find_child(root_id, nb.name, proxy=proxy)
    if existing:
        run_gdrive(["mutate", "update", existing["id"], str(nb), "--mime-type", mime], proxy=proxy)
        file_id = existing["id"]
        action = "updated"
    else:
        run_gdrive(["mutate", "upload", str(nb), "--parent", root_id, "--mime-type", mime], proxy=proxy)
        created = gdrive_find_child(root_id, nb.name, proxy=proxy)
        if not created:
            raise SystemExit("Uploaded notebook but could not locate it in Drive folder.")
        file_id = created["id"]
        action = "uploaded"

    colab_url = f"https://colab.research.google.com/drive/{file_id}"
    cache = load_local_cache()
    cache["drive_root_id"] = root_id
    cache["notebook_file_id"] = file_id
    cache["colab_url"] = colab_url
    save_local_cache(cache)

    shortcut_written: Optional[str] = None
    if args.desktop_shortcut:
        sc_path = Path(args.shortcut_path) if args.shortcut_path else None
        shortcut_written = str(write_desktop_shortcut(file_id, sc_path))

    result = {
        "action": action,
        "drive_folder": DRIVE_ROOT_NAME,
        "drive_root_id": root_id,
        "notebook": nb.name,
        "file_id": file_id,
        "colab_url": colab_url,
        "desktop_shortcut": shortcut_written,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_create_shortcut(args: argparse.Namespace) -> None:
    proxy = detect_proxy(args.proxy)
    file_id = args.file_id
    if not file_id:
        cache = load_local_cache()
        file_id = cache.get("notebook_file_id")
    if not file_id and find_gdrive_cmd():
        root_id = gdrive_find_folder(DRIVE_ROOT_NAME, create_if_missing=False, proxy=proxy)
        if root_id:
            nb = gdrive_find_child(root_id, DEFAULT_NOTEBOOK.name, proxy=proxy)
            if nb:
                file_id = nb["id"]
    if not file_id:
        raise SystemExit("Notebook file_id not found. Run `deploy-notebook --desktop-shortcut` first.")
    sc = write_desktop_shortcut(file_id, Path(args.out) if args.out else None)
    print(json.dumps({"shortcut": str(sc), "colab_url": f"https://colab.research.google.com/drive/{file_id}"}, indent=2, ensure_ascii=False))


def cmd_health(args: argparse.Namespace) -> None:
    proxy = detect_proxy(args.proxy)
    url, token = resolve_connection(args, allow_drive_sync=True)
    if url and token:
        try:
            data = http_check_health(url, token, proxy)
            print(json.dumps({"transport": "http", "url": url, "health": data}, indent=2, ensure_ascii=False))
            return
        except Exception as exc:
            print(f"[HTTP] Cached tunnel failed ({exc}); syncing fresh session from Drive...", file=sys.stderr)
            if find_gdrive_cmd():
                try:
                    cache = gdrive_sync_session(proxy=proxy)
                    fresh_url = cache.get("url")
                    fresh_tok = cache.get("token") or token
                    if fresh_url and fresh_tok:
                        data = http_check_health(fresh_url, fresh_tok, proxy)
                        print(json.dumps({"transport": "http", "url": fresh_url, "health": data}, indent=2, ensure_ascii=False))
                        return
                except Exception as exc2:
                    print(f"[HTTP] Fresh tunnel failed ({exc2}).", file=sys.stderr)
    cache = load_local_cache()
    sess = cache.get("session")
    print(
        json.dumps(
            {
                "worker": ACTIVE_WORKER,
                "transport": "offline_or_drive_only",
                "colab_url": cache.get("colab_url"),
                "last_drive_session": sess,
                "hint": WORKER_PROFILES[ACTIVE_WORKER]["hint"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    sys.exit(2)


def cmd_engines(args: argparse.Namespace) -> None:
    proxy = detect_proxy(args.proxy)
    url, token = resolve_connection(args, allow_drive_sync=True)
    if not url or not token:
        raise SystemExit("No active Colab motion connection. Start Colab Motion Studio first.")
    with make_http_client(proxy, timeout=20.0) as client:
        r = client.get(f"{url}/v1/engines", headers={"Authorization": f"Bearer {token}"})
        r.raise_for_status()
        print(json.dumps(r.json(), indent=2, ensure_ascii=False))


def cmd_preload(args: argparse.Namespace) -> None:
    proxy = detect_proxy(args.proxy)
    url, token = resolve_connection(args, allow_drive_sync=True)
    if not url or not token:
        raise SystemExit("No active Colab motion connection.")
    endpoint = "/v1/engines/unload" if args.engine == "unload" else f"/v1/engines/{args.engine}/load"
    with make_http_client(proxy, timeout=900.0) as client:
        r = client.post(f"{url}{endpoint}", headers={"Authorization": f"Bearer {token}"})
        r.raise_for_status()
        print(json.dumps(r.json(), indent=2, ensure_ascii=False))


def cmd_generate(args: argparse.Namespace) -> None:
    proxy = detect_proxy(args.proxy)
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ref_video = Path(args.ref_video).resolve() if args.ref_video else None
    if ref_video and not ref_video.exists():
        raise SystemExit(f"Reference video not found: {ref_video}")

    extra: Dict[str, Any] = {}
    if args.extra_json:
        extra.update(json.loads(args.extra_json))
    if getattr(args, "constraints_json", None):
        cpath = Path(args.constraints_json).resolve()
        if not cpath.exists():
            raise SystemExit(f"Constraints JSON not found: {cpath}")
        extra["constraints"] = json.loads(cpath.read_text(encoding="utf-8"))
    if getattr(args, "diffusion_steps", None) is not None:
        extra["diffusion_steps"] = int(args.diffusion_steps)

    eff_guidance = args.guidance_scale
    if eff_guidance is None:
        eff_guidance = 2.0 if args.engine.startswith("kimodo_") else 5.0

    payload: Dict[str, Any] = {
        "engine": args.engine,
        "prompt": args.prompt,
        "duration": float(args.duration),
        "num_variants": int(args.num_variants),
        "seed": int(args.seed),
        "guidance_scale": float(eff_guidance),
        "prefix": args.prefix,
        "extra": extra,
        "mirror_to_drive": bool(args.mirror_to_drive),
    }

    transport_used = args.transport
    remote_state: Optional[Dict[str, Any]] = None

    if args.transport in ("auto", "http"):
        url, token = resolve_connection(args, allow_drive_sync=True)
        http_err: Optional[Exception] = None
        if url and token:
            try:
                http_check_health(url, token, proxy)
                remote_state = http_run_job(url, token, proxy, payload, out_dir, ref_video, args.poll_sec, args.timeout_sec)
                transport_used = "http"
            except ColabJobError as job_err:
                raise SystemExit(str(job_err))
            except Exception as exc:
                http_err = exc
                if find_gdrive_cmd():
                    try:
                        cache = gdrive_sync_session(proxy=proxy)
                        fresh_url = cache.get("url")
                        fresh_tok = cache.get("token") or token
                        if fresh_url and fresh_tok and fresh_url != url:
                            http_check_health(fresh_url, fresh_tok, proxy)
                            remote_state = http_run_job(
                                fresh_url, fresh_tok, proxy, payload, out_dir, ref_video, args.poll_sec, args.timeout_sec
                            )
                            transport_used = "http"
                            http_err = None
                    except ColabJobError as job_err:
                        raise SystemExit(str(job_err))
                    except Exception as retry_exc:
                        http_err = retry_exc
        else:
            http_err = RuntimeError("No active Colab motion tunnel URL/token found.")

        if remote_state is None:
            if args.transport == "http":
                raise SystemExit(f"HTTP generation failed: {http_err}")
            print(f"[AutoFailover] HTTP unavailable ({http_err}); switching to Google Drive queue...", flush=True)
            remote_state = drive_run_job(payload, out_dir, ref_video, args.poll_sec, args.timeout_sec, proxy=proxy)
            transport_used = "drive"
    else:
        remote_state = drive_run_job(payload, out_dir, ref_video, args.poll_sec, args.timeout_sec, proxy=proxy)
        transport_used = "drive"

    assert remote_state is not None
    cand_dir = out_dir / "Candidates"
    variants = remote_state.get("variants", [])
    npz_paths = [cand_dir / v["npz_filename"] for v in variants if v.get("npz_filename")]
    previews = render_motion_previews(npz_paths, cand_dir, args.prefix)

    provenance = {
        "schema_version": 1,
        "generated_at": utc_now_iso(),
        "transport": transport_used,
        "job_id": remote_state.get("job_id"),
        "engine": args.engine,
        "model_id": remote_state.get("model_id"),
        "license": remote_state.get("license"),
        "gpu": remote_state.get("gpu"),
        "request": payload,
        "ref_video_local": str(ref_video) if ref_video else None,
        "previews": previews,
        "candidates": variants,
        "user_reviewed": False,
        "gameplay_tested": False,
        "note": "Objective kinematics metrics assist screening only; subjective selection requires visual review.",
    }
    prov_path = out_dir / "provenance.json"
    prov_path.write_text(json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSaved {len(variants)} motion candidate(s) -> {cand_dir}")
    print(f"Provenance -> {prov_path}")
    if previews.get("sheet_png"):
        print(f"Preview Sheet -> {previews['sheet_png']}")
    if previews.get("preview_gif"):
        print(f"Preview GIF   -> {previews['preview_gif']}")
    print("\n| # | NPZ | Seed | Frames | Dur(s) | Travel(m) | FootSlide(cm/s) | Contact | Jerk | FBX |")
    print("|---:|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for v in variants:
        print(
            f"| {v.get('variant_index','')} | {v.get('npz_filename','')} | {v.get('seed','')} | "
            f"{v.get('frames',0)} | {v.get('duration_sec',0):.2f} | {v.get('root_displacement_m',0):.2f} | "
            f"{v.get('foot_slide_cm_s',0):.1f} | {v.get('foot_contact_ratio',0):.2f} | "
            f"{v.get('mean_jerk_m_s3',0):.1f} | {'YES' if v.get('fbx_filename') else 'BVH/NPZ'} |"
        )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="FPSGAME Colab Motion Pipeline Client (HY-Motion & Isolated Kimodo)")
    p.add_argument(
        "--worker",
        default="auto",
        choices=["auto", "hymotion", "kimodo"],
        help="Target isolated Colab worker profile (auto routes kimodo_* engines/notebooks to kimodo bridge)",
    )
    p.add_argument("--url", default=None, help="Colab tunnel HTTPS URL (optional if Drive session.json synced)")
    p.add_argument("--token", default=None, help="Worker Bearer token (prefer env or Drive sync)")
    p.add_argument("--proxy", default=None, help="HTTP proxy URL (default auto-detects 127.0.0.1:7897; pass '' to disable)")

    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sync-session", help="Pull active session.json and token from Google Drive into local cache")

    dp = sub.add_parser("deploy-notebook", help="Upload or update Colab worker notebook on Google Drive")
    dp.add_argument("--notebook", default=None, help="Notebook .ipynb path (defaults to active worker's notebook)")
    dp.add_argument("--desktop-shortcut", action="store_true", help="Also create/refresh Desktop .url shortcut")
    dp.add_argument("--shortcut-path", default=None, help="Override shortcut output path")

    sc = sub.add_parser("create-shortcut", help="Create/refresh Desktop one-click Colab Motion Studio shortcut")
    sc.add_argument("--file-id", default=None, help="Google Drive file ID of the Colab notebook")
    sc.add_argument("--out", default=None, help="Override shortcut output path")

    sub.add_parser("health", help="Check Colab motion worker health, GPU, and loaded engines")
    sub.add_parser("engines", help="List available motion engines and licenses")

    pl = sub.add_parser("preload", help="Preload an engine into Colab GPU VRAM (or pass 'unload')")
    pl.add_argument("engine")

    gp = sub.add_parser("generate", help="Generate candidate 3D motions on Colab and download to SourceAssets")
    gp.add_argument(
        "--engine",
        default="hymotion_1b",
        choices=["hymotion_1b", "hymotion_lite", "flowhmr", "kimodo_soma", "kimodo_soma_ardy"],
    )
    gp.add_argument("--prompt", required=True, help="Concise English physical action description")
    gp.add_argument("--duration", type=float, default=4.0, help="Duration in seconds (1-12s HY-Motion, 0.5-10s/seg Kimodo)")
    gp.add_argument("--num-variants", type=int, default=4, help="Number of seed candidates (1-8)")
    gp.add_argument("--seed", type=int, default=42, help="Base random seed (variants use seed+i)")
    gp.add_argument("--guidance-scale", type=float, default=None, help="CFG scale (default 5.0 HY-Motion, 2.0 Kimodo)")
    gp.add_argument("--diffusion-steps", type=int, default=None, help="Optional DDIM steps for Kimodo (default 100; 50 for fast T4 draft)")
    gp.add_argument("--constraints-json", default=None, help="Optional Kimodo constraints.json path (keyframes/2D path/EE)")
    gp.add_argument("--prefix", default="motion", help="Output filename prefix")
    gp.add_argument("--out-dir", required=True, help="Target batch folder (writes Candidates/ and provenance.json)")
    gp.add_argument("--ref-video", default=None, help="Optional reference video (.mp4/.mov) for flowhmr engine")
    gp.add_argument("--extra-json", default="", help="Additional JSON object merged into request.extra")
    gp.add_argument("--transport", default="auto", choices=["auto", "http", "drive"])
    gp.add_argument("--mirror-to-drive", action="store_true")
    gp.add_argument("--poll-sec", type=float, default=2.0)
    gp.add_argument("--timeout-sec", type=float, default=900.0)

    return p


def resolve_worker_from_args(args: argparse.Namespace) -> str:
    if args.worker in ("hymotion", "kimodo"):
        return args.worker
    if args.cmd == "generate" and str(getattr(args, "engine", "")).startswith("kimodo_"):
        return "kimodo"
    if args.cmd == "preload" and str(getattr(args, "engine", "")).startswith("kimodo_"):
        return "kimodo"
    if args.cmd == "deploy-notebook" and args.notebook and "kimodo" in Path(args.notebook).name.lower():
        return "kimodo"
    return "hymotion"


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    set_worker_profile(resolve_worker_from_args(args))
    dispatch = {
        "sync-session": cmd_sync_session,
        "deploy-notebook": cmd_deploy_notebook,
        "create-shortcut": cmd_create_shortcut,
        "health": cmd_health,
        "engines": cmd_engines,
        "preload": cmd_preload,
        "generate": cmd_generate,
    }
    dispatch[args.cmd](args)


if __name__ == "__main__":
    main()
