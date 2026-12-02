"""FPSGAME Colab Ultra Motion Worker Server.

Runs inside Google Colab (optimized for Colab Ultra A100 / H100 / L4 GPUs).
Exposes a Bearer-authenticated FastAPI HTTP API (for Cloudflare Quick Tunnel
direct access) AND an integrated Google Drive inbox/outbox queue watcher
(fallback transport + automatic `session.json` discovery).

Primary engines:
  - hymotion_1b   : Tencent HY-Motion 1.0 (1.0B DiT Flow Matching Text-to-3D Motion)
  - hymotion_lite : Tencent HY-Motion 1.0 Lite (0.46B DiT Flow Matching Text-to-3D Motion)
  - flowhmr       : Optional Video-to-3D Motion (V2M) built on HY-Motion-1.0 + PHC+ physics reward

Every generated variant is exported as:
  - Standardized SMPL-H `.npz` (`poses`, `trans`, `joints3d`, `fps`, `joint_names`, `seed`, `prompt`)
  - Universal pure-Python `.bvh` (22-joint SMPL-H body skeleton, zero FBX-SDK dependency)
  - Optional official `.fbx` (when `fbxsdkpy` / `SMPLH2WoodFBX` is installed)
  - Optional interactive self-contained `.html` 3D preview
"""

from __future__ import annotations

import gc
import hashlib
import hmac
import importlib.util
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

WORK_DIR = Path(os.environ.get("MOTION_WORK_DIR", "/content/motion_worker_jobs"))
DRIVE_BRIDGE_DIR = Path(os.environ.get("DRIVE_BRIDGE_DIR", "/content/drive/MyDrive/FPSGAME_MotionBridge"))
AUTH_TOKEN = os.environ.get("MOTION_WORKER_TOKEN", "").strip()
HF_TOKEN = os.environ.get("HF_TOKEN", "").strip() or None
TUNNEL_URL_FILE = Path(os.environ.get("TUNNEL_URL_FILE", "/content/motion_worker_tunnel_url.txt"))
HYMOTION_REPO_DIR = Path(os.environ.get("HYMOTION_REPO_DIR", "/content/HY-Motion-1.0"))
HYMOTION_CKPT_ROOT = Path(os.environ.get("HYMOTION_CKPT_ROOT", str(HYMOTION_REPO_DIR / "ckpts" / "tencent")))
FLOWHMR_REPO_DIR = Path(os.environ.get("FLOWHMR_REPO_DIR", "/content/flowhmr"))

WORK_DIR.mkdir(parents=True, exist_ok=True)
if HYMOTION_REPO_DIR.exists() and str(HYMOTION_REPO_DIR) not in sys.path:
    sys.path.insert(0, str(HYMOTION_REPO_DIR))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def gpu_info() -> Dict[str, Any]:
    if not torch.cuda.is_available():
        return {"available": False, "name": "CPU", "vram_total_gb": 0.0, "vram_used_gb": 0.0, "bf16": False}
    props = torch.cuda.get_device_properties(0)
    total_gb = round(props.total_memory / (1024**3), 2)
    used_gb = round(torch.cuda.memory_allocated(0) / (1024**3), 2)
    bf16 = props.major >= 8
    return {
        "available": True,
        "name": props.name,
        "vram_total_gb": total_gb,
        "vram_used_gb": used_gb,
        "compute_capability": f"{props.major}.{props.minor}",
        "bf16": bf16,
    }


def recommended_max_resident_engines() -> int:
    override = os.environ.get("MAX_RESIDENT_ENGINES")
    if override and override.isdigit():
        return max(1, int(override))
    vram = gpu_info().get("vram_total_gb", 0.0)
    if vram >= 72:
        return 2
    return 1


def has_pkg(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


ENGINE_CATALOG: Dict[str, Dict[str, Any]] = {
    "hymotion_1b": {
        "category": "text2motion",
        "model_id": "tencent/HY-Motion-1.0 (HY-Motion-1.0, 1.0B)",
        "license": "Tencent-Hunyuan Community License",
        "fps": 30.0,
        "duration_range": [1.0, 12.0],
        "supports_video": False,
        "vram_recommended_gb": 26.0,
        "description": "Primary 1.0B Flow-Matching DiT Text-to-3D Human Motion (SMPL-H 52-joint + BVH + HTML + optional FBX).",
        "subdir": "HY-Motion-1.0",
    },
    "hymotion_lite": {
        "category": "text2motion",
        "model_id": "tencent/HY-Motion-1.0 (HY-Motion-1.0-Lite, 0.46B)",
        "license": "Tencent-Hunyuan Community License",
        "fps": 30.0,
        "duration_range": [1.0, 12.0],
        "supports_video": False,
        "vram_recommended_gb": 22.0,
        "description": "Faster lightweight 0.46B Flow-Matching Text-to-3D Human Motion (ideal for L4 24GB / quick exploration).",
        "subdir": "HY-Motion-1.0-Lite",
    },
    "flowhmr": {
        "category": "video2motion",
        "model_id": "fafsaf1/flowhmr-0.46B (flowhmr_latest)",
        "license": "FlowHMR / Research-Community (see upstream repo)",
        "fps": 30.0,
        "duration_range": [1.0, 30.0],
        "supports_video": True,
        "vram_recommended_gb": 16.0,
        "description": "Optional Video-to-3D Motion (V2M) built on HY-Motion-1.0 with PHC+ physics tracking reward.",
        "subdir": "flowhmr_latest",
    },
}


def is_engine_installed(name: str) -> bool:
    if name in ("hymotion_1b", "hymotion_lite"):
        return (HYMOTION_REPO_DIR / "hymotion" / "utils" / "t2m_runtime.py").exists()
    if name == "flowhmr":
        return FLOWHMR_REPO_DIR.exists() and any(FLOWHMR_REPO_DIR.glob("*.py"))
    return False


# ---------------------------------------------------------------------------
# Pure-NumPy SMPL-H Kinematics, BVH Export & Objective Motion Quality Metrics
# ---------------------------------------------------------------------------

SMPLH_BODY_NAMES: List[str] = [
    "Pelvis",      # 0
    "L_Hip",       # 1
    "R_Hip",       # 2
    "Spine1",      # 3
    "L_Knee",      # 4
    "R_Knee",      # 5
    "Spine2",      # 6
    "L_Ankle",     # 7
    "R_Ankle",     # 8
    "Spine3",      # 9
    "L_Foot",      # 10
    "R_Foot",      # 11
    "Neck",        # 12
    "L_Collar",    # 13
    "R_Collar",    # 14
    "Head",        # 15
    "L_Shoulder",  # 16
    "R_Shoulder",  # 17
    "L_Elbow",     # 18
    "R_Elbow",     # 19
    "L_Wrist",     # 20
    "R_Wrist",     # 21
]

SMPLH_BODY_PARENTS: List[int] = [
    -1,  # 0 Pelvis
    0,   # 1 L_Hip
    0,   # 2 R_Hip
    0,   # 3 Spine1
    1,   # 4 L_Knee
    2,   # 5 R_Knee
    3,   # 6 Spine2
    4,   # 7 L_Ankle
    5,   # 8 R_Ankle
    6,   # 9 Spine3
    7,   # 10 L_Foot
    8,   # 11 R_Foot
    9,   # 12 Neck
    9,   # 13 L_Collar
    9,   # 14 R_Collar
    12,  # 15 Head
    13,  # 16 L_Shoulder
    14,  # 17 R_Shoulder
    16,  # 18 L_Elbow
    17,  # 19 R_Elbow
    18,  # 20 L_Wrist
    19,  # 21 R_Wrist
]

# Standard neutral SMPL-H T-pose offsets in meters (Y-up, +Z forward, +X character-left)
SMPLH_DEFAULT_OFFSETS_M = np.array(
    [
        [0.000, 0.000, 0.000],     # 0 Pelvis
        [0.070, -0.095, -0.005],   # 1 L_Hip
        [-0.070, -0.095, -0.005],  # 2 R_Hip
        [0.000, 0.110, -0.025],    # 3 Spine1
        [0.035, -0.390, -0.005],   # 4 L_Knee
        [-0.035, -0.390, -0.005],  # 5 R_Knee
        [0.000, 0.135, 0.005],     # 6 Spine2
        [-0.015, -0.400, -0.040],  # 7 L_Ankle
        [0.015, -0.400, -0.040],   # 8 R_Ankle
        [0.000, 0.055, 0.025],     # 9 Spine3
        [0.025, -0.055, 0.125],    # 10 L_Foot
        [-0.025, -0.055, 0.125],   # 11 R_Foot
        [0.000, 0.215, -0.040],    # 12 Neck
        [0.080, 0.120, -0.035],    # 13 L_Collar
        [-0.080, 0.120, -0.035],   # 14 R_Collar
        [0.000, 0.095, 0.045],     # 15 Head
        [0.095, 0.030, -0.015],    # 16 L_Shoulder
        [-0.095, 0.030, -0.015],   # 17 R_Shoulder
        [0.255, -0.015, -0.025],   # 18 L_Elbow
        [-0.255, -0.015, -0.025],  # 19 R_Elbow
        [0.255, 0.005, 0.005],     # 20 L_Wrist
        [-0.255, 0.005, 0.005],    # 21 R_Wrist
    ],
    dtype=np.float64,
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def axis_angle_to_rotmat(aa: np.ndarray) -> np.ndarray:
    """Convert (..., 3) axis-angle vectors to (..., 3, 3) rotation matrices."""
    aa = np.asarray(aa, dtype=np.float64)
    shape = aa.shape[:-1]
    v = aa.reshape(-1, 3)
    theta = np.linalg.norm(v, axis=-1, keepdims=True)
    small = theta < 1e-8
    safe_theta = np.where(small, 1.0, theta)
    k = v / safe_theta
    kx, ky, kz = k[:, 0], k[:, 1], k[:, 2]
    zero = np.zeros_like(kx)
    K = np.stack(
        [
            np.stack([zero, -kz, ky], axis=-1),
            np.stack([kz, zero, -kx], axis=-1),
            np.stack([-ky, kx, zero], axis=-1),
        ],
        axis=-2,
    )
    eye = np.broadcast_to(np.eye(3, dtype=np.float64), (v.shape[0], 3, 3))
    sin_t = np.sin(theta)[..., None]
    cos_t = np.cos(theta)[..., None]
    R = eye + sin_t * K + (1.0 - cos_t) * (K @ K)
    R = np.where(small[..., None], eye, R)
    return R.reshape(*shape, 3, 3)


def rotmat_to_euler_zxy_deg(R: np.ndarray) -> np.ndarray:
    """Extract intrinsic Z-X-Y Euler angles in degrees (matching BVH Zrotation Xrotation Yrotation).

    For R = Rz(z) @ Rx(x) @ Ry(y):
      R[2, 1] = sin(x)
      R[0, 1] = -sin(z) * cos(x), R[1, 1] = cos(z) * cos(x)
      R[2, 0] = -cos(x) * sin(y), R[2, 2] = cos(x) * cos(y)
    """
    R = np.asarray(R, dtype=np.float64)
    sx = np.clip(R[..., 2, 1], -1.0, 1.0)
    x = np.arcsin(sx)
    cx = np.cos(x)
    gimbal = np.abs(cx) < 1e-6
    z = np.where(gimbal, np.arctan2(R[..., 1, 0], R[..., 0, 0]), np.arctan2(-R[..., 0, 1], R[..., 1, 1]))
    y = np.where(gimbal, 0.0, np.arctan2(-R[..., 2, 0], R[..., 2, 2]))
    return np.rad2deg(np.stack([z, x, y], axis=-1))


def smplh_fk_body_joints(poses_aa: np.ndarray, trans: np.ndarray) -> np.ndarray:
    """Compute (T, 22, 3) global 3D joint positions in meters from SMPL-H axis-angle poses & root trans."""
    T = poses_aa.shape[0]
    body_aa = poses_aa[:, :22, :]
    R_local = axis_angle_to_rotmat(body_aa)  # (T, 22, 3, 3)
    R_glob = np.zeros((T, 22, 3, 3), dtype=np.float64)
    P_glob = np.zeros((T, 22, 3), dtype=np.float64)

    for j in range(22):
        p = SMPLH_BODY_PARENTS[j]
        if p < 0:
            R_glob[:, j] = R_local[:, j]
            P_glob[:, j] = trans[:, :3]
        else:
            R_glob[:, j] = R_glob[:, p] @ R_local[:, j]
            off = SMPLH_DEFAULT_OFFSETS_M[j]
            P_glob[:, j] = P_glob[:, p] + np.einsum("tij,j->ti", R_glob[:, p], off)
    return P_glob.astype(np.float32)


def export_smplh_to_bvh(
    poses_aa: np.ndarray,
    trans: np.ndarray,
    out_path: Path,
    fps: float = 30.0,
    scale: float = 100.0,
) -> None:
    """Write a universal 22-joint SMPL-H BVH file (centimeters by default, Y-up)."""
    T = poses_aa.shape[0]
    body_aa = np.asarray(poses_aa[:, :22, :], dtype=np.float64)
    trans_cm = np.asarray(trans[:, :3], dtype=np.float64) * float(scale)
    offsets_cm = SMPLH_DEFAULT_OFFSETS_M * float(scale)

    children: Dict[int, List[int]] = {i: [] for i in range(22)}
    for j, p in enumerate(SMPLH_BODY_PARENTS):
        if p >= 0:
            children[p].append(j)

    visit_order: List[int] = []
    lines: List[str] = ["HIERARCHY"]

    def _emit_joint(j: int, depth: int) -> None:
        indent = "  " * depth
        visit_order.append(j)
        name = SMPLH_BODY_NAMES[j]
        ox, oy, oz = offsets_cm[j]
        if j == 0:
            lines.append(f"{indent}ROOT {name}")
            lines.append(f"{indent}{{")
            lines.append(f"{indent}  OFFSET {ox:.5f} {oy:.5f} {oz:.5f}")
            lines.append(f"{indent}  CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation")
        else:
            lines.append(f"{indent}JOINT {name}")
            lines.append(f"{indent}{{")
            lines.append(f"{indent}  OFFSET {ox:.5f} {oy:.5f} {oz:.5f}")
            lines.append(f"{indent}  CHANNELS 3 Zrotation Xrotation Yrotation")
        kids = children[j]
        if not kids:
            # End Site slight extension along parent direction
            ext = offsets_cm[j] * 0.25
            if np.linalg.norm(ext) < 1.0:
                ext = np.array([0.0, 5.0, 0.0])
            lines.append(f"{indent}  End Site")
            lines.append(f"{indent}  {{")
            lines.append(f"{indent}    OFFSET {ext[0]:.5f} {ext[1]:.5f} {ext[2]:.5f}")
            lines.append(f"{indent}  }}")
        else:
            for c in kids:
                _emit_joint(c, depth + 1)
        lines.append(f"{indent}}}")

    _emit_joint(0, 0)

    R_all = axis_angle_to_rotmat(body_aa)  # (T, 22, 3, 3)
    eulers = rotmat_to_euler_zxy_deg(R_all)  # (T, 22, 3)

    lines.append("MOTION")
    lines.append(f"Frames: {T}")
    lines.append(f"Frame Time: {1.0 / float(fps):.8f}")

    for t in range(T):
        row: List[str] = []
        for j in visit_order:
            if j == 0:
                tx, ty, tz = trans_cm[t]
                row.extend([f"{tx:.5f}", f"{ty:.5f}", f"{tz:.5f}"])
            ez, ex, ey = eulers[t, j]
            row.extend([f"{ez:.5f}", f"{ex:.5f}", f"{ey:.5f}"])
        lines.append(" ".join(row))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def analyze_motion_metrics(joints3d: np.ndarray, fps: float) -> Dict[str, Any]:
    """Compute objective motion health metrics (does not replace visual review)."""
    j = np.asarray(joints3d, dtype=np.float64)
    T = int(j.shape[0])
    dt = 1.0 / max(float(fps), 1.0)
    duration = (T - 1) * dt if T > 1 else 0.0
    pelvis = j[:, 0, :]
    root_disp = float(np.linalg.norm(pelvis[-1, [0, 2]] - pelvis[0, [0, 2]])) if T > 1 else 0.0
    root_path = float(np.sum(np.linalg.norm(np.diff(pelvis[:, [0, 2]], axis=0), axis=-1))) if T > 1 else 0.0

    # Foot grounding & sliding speed (L_Ankle=7, R_Ankle=8, L_Foot=10, R_Foot=11)
    foot_ids = [7, 8, 10, 11]
    feet = j[:, foot_ids, :]
    min_y = float(np.min(feet[:, :, 1])) if T > 0 else 0.0
    contact_thresh = min_y + 0.06  # within 6 cm of floor
    if T > 1:
        foot_vel_xz = np.linalg.norm(np.diff(feet[:, :, [0, 2]], axis=0), axis=-1) / dt  # m/s
        in_contact = (feet[:-1, :, 1] <= contact_thresh) & (feet[1:, :, 1] <= contact_thresh)
        contact_ratio = float(np.mean(in_contact))
        slide_cm_s = float(np.mean(foot_vel_xz[in_contact]) * 100.0) if np.any(in_contact) else 0.0
    else:
        contact_ratio = 0.0
        slide_cm_s = 0.0

    # Mean normalized jerk across all 22 joints (smoothness indicator; lower = smoother)
    if T >= 4:
        vel = np.diff(j, axis=0) / dt
        acc = np.diff(vel, axis=0) / dt
        jerk = np.diff(acc, axis=0) / dt
        mean_jerk = float(np.mean(np.linalg.norm(jerk, axis=-1)))
    else:
        mean_jerk = 0.0

    return {
        "frames": T,
        "fps": round(float(fps), 2),
        "duration_sec": round(duration, 3),
        "root_displacement_m": round(root_disp, 3),
        "root_path_m": round(root_path, 3),
        "min_foot_y_m": round(min_y, 4),
        "foot_contact_ratio": round(contact_ratio, 3),
        "foot_slide_cm_s": round(slide_cm_s, 2),
        "mean_jerk_m_s3": round(mean_jerk, 2),
    }


def extract_smplh_from_npz_or_dict(data: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray], float]:
    """Normalize HY-Motion / FlowHMR output dict or NPZ into (poses[T,52,3], trans[T,3], joints3d_or_None, fps)."""
    fps = float(data.get("mocap_framerate", data.get("fps", 30.0)))
    poses = data.get("poses")
    if poses is None:
        raise ValueError(f"Motion data missing 'poses' key (keys={list(data.keys())})")
    if isinstance(poses, torch.Tensor):
        poses = poses.detach().cpu().numpy()
    poses = np.asarray(poses, dtype=np.float32)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    if poses.shape[1] < 52:
        pad = np.zeros((poses.shape[0], 52 - poses.shape[1], 3), dtype=np.float32)
        poses = np.concatenate([poses, pad], axis=1)

    trans = data.get("trans")
    if trans is None:
        trans = data.get("transl")
    if trans is None:
        trans = np.zeros((poses.shape[0], 3), dtype=np.float32)
    elif isinstance(trans, torch.Tensor):
        trans = trans.detach().cpu().numpy()
    trans = np.asarray(trans, dtype=np.float32).reshape(poses.shape[0], 3)

    # Merge Rh (global root orient) into poses[:, 0] if poses[:, 0] is zero and Rh is non-zero
    rh = data.get("Rh")
    if rh is not None:
        if isinstance(rh, torch.Tensor):
            rh = rh.detach().cpu().numpy()
        rh = np.asarray(rh, dtype=np.float32).reshape(poses.shape[0], 3)
        if np.max(np.abs(poses[:, 0, :])) < 1e-6 and np.max(np.abs(rh)) > 1e-6:
            poses = poses.copy()
            poses[:, 0, :] = rh

    joints3d = data.get("keypoints3d", data.get("joints3d"))
    if joints3d is not None:
        if isinstance(joints3d, torch.Tensor):
            joints3d = joints3d.detach().cpu().numpy()
        joints3d = np.asarray(joints3d, dtype=np.float32)
        if joints3d.ndim == 4:
            joints3d = joints3d[0]
        if joints3d.shape[1] >= 22:
            joints3d = joints3d[:, :22, :]
        else:
            joints3d = None

    return poses, trans, joints3d, fps


# ---------------------------------------------------------------------------
# Engine Loaders & LRU VRAM Manager
# ---------------------------------------------------------------------------


def ensure_hymotion_weights(subdir: str) -> Tuple[Path, Path]:
    """Download HY-Motion-1.0 or HY-Motion-1.0-Lite weights from HuggingFace if missing."""
    target_dir = HYMOTION_CKPT_ROOT / subdir
    cfg_path = target_dir / "config.yml"
    ckpt_path = target_dir / "latest.ckpt"
    if cfg_path.exists() and ckpt_path.exists():
        return cfg_path, ckpt_path

    from huggingface_hub import snapshot_download

    HYMOTION_CKPT_ROOT.mkdir(parents=True, exist_ok=True)
    print(f"[HY-Motion] Downloading tencent/HY-Motion-1.0 ({subdir}/*) -> {HYMOTION_CKPT_ROOT}...", flush=True)
    snapshot_download(
        repo_id="tencent/HY-Motion-1.0",
        allow_patterns=[f"{subdir}/*"],
        local_dir=str(HYMOTION_CKPT_ROOT),
        token=HF_TOKEN,
    )
    if not cfg_path.exists() or not ckpt_path.exists():
        raise RuntimeError(f"HY-Motion weights missing after download: {cfg_path}, {ckpt_path}")
    return cfg_path, ckpt_path


class HYMotionAdapter:
    def __init__(self, variant: str):
        self.variant = variant
        subdir = ENGINE_CATALOG[variant]["subdir"]
        cfg_path, ckpt_path = ensure_hymotion_weights(subdir)
        os.environ.setdefault("USE_HF_MODELS", "1")
        if str(HYMOTION_REPO_DIR) not in sys.path:
            sys.path.insert(0, str(HYMOTION_REPO_DIR))

        # HY-Motion's WoodenMesh reads relative paths under HYMOTION_REPO_DIR (e.g. scripts/gradio/static/assets/dump_wooden/v_template.bin)
        os.chdir(str(HYMOTION_REPO_DIR))
        v_tpl = HYMOTION_REPO_DIR / "scripts" / "gradio" / "static" / "assets" / "dump_wooden" / "v_template.bin"
        if (not v_tpl.exists()) or v_tpl.stat().st_size < 1024:
            print("[HY-Motion] Pulling Git LFS mesh assets (dump_wooden)...", flush=True)
            subprocess.run("git lfs install && git lfs pull", cwd=str(HYMOTION_REPO_DIR), shell=True, check=False)

        from hymotion.utils.t2m_runtime import T2MRuntime

        self.model_id = ENGINE_CATALOG[variant]["model_id"]
        self.license = ENGINE_CATALOG[variant]["license"]
        self.runtime = T2MRuntime(
            config_path=str(cfg_path),
            ckpt_name=str(ckpt_path),
            disable_prompt_engineering=True,
        )

    def generate(self, req: Dict[str, Any], job_dir: Path) -> List[Dict[str, Any]]:
        prompt = req["prompt"]
        duration = float(req.get("duration", 4.0))
        num_variants = int(req.get("num_variants", 4))
        base_seed = int(req.get("seed", 42))
        cfg_scale = float(req.get("guidance_scale", 5.0))
        prefix = req.get("prefix", "motion")
        extra = req.get("extra") or {}
        use_special_game_feat = bool(extra.get("use_special_game_feat", False))
        seeds = [base_seed + i for i in range(num_variants)]
        seeds_csv = ",".join(str(s) for s in seeds)

        raw_dir = job_dir / "_raw_hymotion"
        raw_dir.mkdir(parents=True, exist_ok=True)
        # Default to 'dict' (produces full SMPL-H .npz + interactive 3D HTML; avoids NumPy 2.x transforms3d bug in FBX export)
        want_fbx = bool(extra.get("export_fbx", False)) and getattr(self.runtime, "fbx_available", False)
        out_format = "fbx" if want_fbx else "dict"

        t0 = time.time()
        html_content, fbx_files, model_output = self.runtime.generate_motion(
            text=prompt,
            seeds_csv=seeds_csv,
            duration=duration,
            cfg_scale=cfg_scale,
            output_format=out_format,
            original_text=prompt,
            output_dir=str(raw_dir),
            output_filename=prefix,
            use_special_game_feat=use_special_game_feat,
        )
        elapsed_total = round(time.time() - t0, 2)

        # Save self-contained interactive 3D HTML viewer
        html_path = job_dir / f"{prefix}_preview.html"
        if isinstance(html_content, str) and len(html_content) > 64:
            html_path.write_text(html_content, encoding="utf-8")

        # Locate per-variant NPZ files written by save_visualization_data, or construct from model_output
        raw_npzs = sorted(raw_dir.glob("*.npz"))
        raw_fbxs = sorted(Path(p) for p in (fbx_files or []) if str(p).lower().endswith(".fbx") and Path(p).exists())

        kp3d_batch = None
        if isinstance(model_output, dict) and "keypoints3d" in model_output:
            k = model_output["keypoints3d"]
            kp3d_batch = k.detach().cpu().numpy() if isinstance(k, torch.Tensor) else np.asarray(k)

        variants: List[Dict[str, Any]] = []
        for idx in range(num_variants):
            cur_seed = seeds[idx]
            stem = f"{prefix}_v{idx + 1:02d}"
            npz_out = job_dir / f"{stem}.npz"
            bvh_out = job_dir / f"{stem}.bvh"
            fbx_out: Optional[Path] = None

            if idx < len(raw_npzs):
                raw_dict = dict(np.load(str(raw_npzs[idx]), allow_pickle=True))
                poses, trans, joints3d, fps = extract_smplh_from_npz_or_dict(raw_dict)
            else:
                from hymotion.pipeline.body_model import construct_smpl_data_dict

                rot6d = model_output["rot6d"][idx].clone()
                transl = model_output["transl"][idx].clone()
                smpl_d = construct_smpl_data_dict(rot6d, transl)
                poses, trans, joints3d, fps = extract_smplh_from_npz_or_dict(smpl_d)

            if joints3d is None:
                if kp3d_batch is not None and idx < kp3d_batch.shape[0] and kp3d_batch.shape[2] >= 22:
                    joints3d = kp3d_batch[idx, :, :22, :].astype(np.float32)
                else:
                    joints3d = smplh_fk_body_joints(poses, trans)

            # Save canonical standardized NPZ
            np.savez_compressed(
                str(npz_out),
                poses=poses.astype(np.float32),
                trans=trans.astype(np.float32),
                joints3d=joints3d.astype(np.float32),
                fps=np.float32(fps),
                joint_names=np.array(SMPLH_BODY_NAMES, dtype=str),
                seed=np.int64(cur_seed),
                prompt=np.array([prompt], dtype=str),
            )

            # Export universal BVH (works even without fbxsdkpy)
            export_smplh_to_bvh(poses, trans, bvh_out, fps=fps, scale=100.0)

            # Copy official FBX if produced
            if idx < len(raw_fbxs):
                fbx_out = job_dir / f"{stem}.fbx"
                shutil.copy2(raw_fbxs[idx], fbx_out)

            metrics = analyze_motion_metrics(joints3d, fps)
            files_list = [npz_out.name, bvh_out.name]
            if fbx_out and fbx_out.exists():
                files_list.append(fbx_out.name)

            variants.append(
                {
                    "variant_index": idx + 1,
                    "seed": cur_seed,
                    "elapsed_sec": round(elapsed_total / max(1, num_variants), 2),
                    "npz_filename": npz_out.name,
                    "bvh_filename": bvh_out.name,
                    "fbx_filename": fbx_out.name if fbx_out else None,
                    "html_filename": html_path.name if html_path.exists() else None,
                    "files": files_list,
                    "sha256": sha256_file(npz_out),
                    "bytes": npz_out.stat().st_size,
                    **metrics,
                }
            )

        shutil.rmtree(raw_dir, ignore_errors=True)
        return variants


class FlowHMRAdapter:
    """Optional Video-to-3D Motion wrapper invoking upstream FlowHMR CLI inside Colab."""

    def __init__(self) -> None:
        if not FLOWHMR_REPO_DIR.exists():
            raise RuntimeError(
                "FlowHMR is not installed. Set INSTALL_FLOWHMR=True in Cell 2 and rerun to enable video-to-motion."
            )
        self.model_id = ENGINE_CATALOG["flowhmr"]["model_id"]
        self.license = ENGINE_CATALOG["flowhmr"]["license"]

    def generate(self, req: Dict[str, Any], job_dir: Path, ref_video: Optional[Path] = None) -> List[Dict[str, Any]]:
        if ref_video is None or not ref_video.exists():
            raise ValueError("flowhmr engine requires --ref-video (.mp4/.mov).")
        prefix = req.get("prefix", "v2m")
        extra = req.get("extra") or {}
        camera_mode = str(extra.get("camera", "simplevo"))
        raw_out = job_dir / "_raw_flowhmr"
        raw_out.mkdir(parents=True, exist_ok=True)

        # Locate upstream CLI entrypoint
        cli = None
        for cand in ("infer.py", "demo.py", "tools/demo.py", "scripts/infer.py"):
            p = FLOWHMR_REPO_DIR / cand
            if p.exists():
                cli = p
                break
        if cli is None:
            raise RuntimeError(f"Could not find FlowHMR inference entrypoint under {FLOWHMR_REPO_DIR}")

        t0 = time.time()
        cmd = [sys.executable, str(cli), "--video", str(ref_video), "--output_dir", str(raw_out), "--camera", camera_mode]
        proc = subprocess.run(cmd, cwd=str(FLOWHMR_REPO_DIR), capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"FlowHMR CLI failed ({proc.returncode}):\n{proc.stderr[-1200:]}")

        npzs = sorted(raw_out.rglob("*.npz"))
        if not npzs:
            raise RuntimeError("FlowHMR completed without producing an .npz motion file.")

        raw_dict = dict(np.load(str(npzs[0]), allow_pickle=True))
        poses, trans, joints3d, fps = extract_smplh_from_npz_or_dict(raw_dict)
        if joints3d is None:
            joints3d = smplh_fk_body_joints(poses, trans)

        stem = f"{prefix}_v01"
        npz_out = job_dir / f"{stem}.npz"
        bvh_out = job_dir / f"{stem}.bvh"
        np.savez_compressed(
            str(npz_out),
            poses=poses.astype(np.float32),
            trans=trans.astype(np.float32),
            joints3d=joints3d.astype(np.float32),
            fps=np.float32(fps),
            joint_names=np.array(SMPLH_BODY_NAMES, dtype=str),
            seed=np.int64(int(req.get("seed", 42))),
            prompt=np.array([req.get("prompt", ref_video.name)], dtype=str),
        )
        export_smplh_to_bvh(poses, trans, bvh_out, fps=fps, scale=100.0)

        fbxs = sorted(raw_out.rglob("*.fbx"))
        fbx_out: Optional[Path] = None
        if fbxs:
            fbx_out = job_dir / f"{stem}.fbx"
            shutil.copy2(fbxs[0], fbx_out)

        metrics = analyze_motion_metrics(joints3d, fps)
        files_list = [npz_out.name, bvh_out.name] + ([fbx_out.name] if fbx_out else [])
        shutil.rmtree(raw_out, ignore_errors=True)
        return [
            {
                "variant_index": 1,
                "seed": int(req.get("seed", 42)),
                "elapsed_sec": round(time.time() - t0, 2),
                "npz_filename": npz_out.name,
                "bvh_filename": bvh_out.name,
                "fbx_filename": fbx_out.name if fbx_out else None,
                "html_filename": None,
                "files": files_list,
                "sha256": sha256_file(npz_out),
                "bytes": npz_out.stat().st_size,
                **metrics,
            }
        ]


class EngineManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: "OrderedDict[str, Any]" = OrderedDict()
        self.max_resident = recommended_max_resident_engines()

    def loaded_names(self) -> List[str]:
        with self._lock:
            return list(self._cache.keys())

    def _free_vram(self) -> None:
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def unload_all(self) -> List[str]:
        with self._lock:
            names = list(self._cache.keys())
            self._cache.clear()
        self._free_vram()
        return names

    def get(self, name: str) -> Any:
        if name not in ENGINE_CATALOG:
            raise ValueError(f"Unknown engine: {name}")
        with self._lock:
            if name in self._cache:
                self._cache.move_to_end(name)
                return self._cache[name]
            while len(self._cache) >= self.max_resident:
                evicted, _ = self._cache.popitem(last=False)
                print(f"[EngineManager] Evicting {evicted} to free VRAM...", flush=True)
                self._free_vram()

        t0 = time.time()
        print(f"[EngineManager] Loading engine '{name}'...", flush=True)
        if name in ("hymotion_1b", "hymotion_lite"):
            inst: Any = HYMotionAdapter(name)
        elif name == "flowhmr":
            inst = FlowHMRAdapter()
        else:
            raise ValueError(f"Unsupported engine: {name}")
        print(f"[EngineManager] Loaded '{name}' in {time.time() - t0:.1f}s ({gpu_info()})", flush=True)

        with self._lock:
            self._cache[name] = inst
            self._cache.move_to_end(name)
        return inst


# ---------------------------------------------------------------------------
# Async Job Queue
# ---------------------------------------------------------------------------


class JobRequest(BaseModel):
    engine: str = Field(default="hymotion_1b")
    prompt: str = Field(default="")
    duration: float = Field(default=4.0, ge=0.5, le=30.0)
    num_variants: int = Field(default=4, ge=1, le=8)
    seed: int = Field(default=42)
    guidance_scale: float = Field(default=5.0, ge=1.0, le=15.0)
    prefix: str = Field(default="motion")
    extra: Dict[str, Any] = Field(default_factory=dict)
    mirror_to_drive: bool = Field(default=False)


class JobRunner:
    def __init__(self, engines: EngineManager) -> None:
        self.engines = engines
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._jobs_lock = threading.Lock()
        self._q: "queue.Queue[Tuple[str, Dict[str, Any], Optional[Path]]]" = queue.Queue()
        self._worker = threading.Thread(target=self._run_loop, name="motion-job-worker", daemon=True)
        self._worker.start()

    def queue_size(self) -> int:
        return self._q.qsize()

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._jobs_lock:
            rec = self._jobs.get(job_id)
            return dict(rec) if rec else None

    def submit(
        self,
        req: Dict[str, Any],
        job_id: Optional[str] = None,
        ref_video_path: Optional[Path] = None,
        source: str = "http",
    ) -> Dict[str, Any]:
        jid = job_id or f"mjob_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        job_dir = WORK_DIR / jid
        job_dir.mkdir(parents=True, exist_ok=True)
        rec = {
            "job_id": jid,
            "status": "queued",
            "source": source,
            "engine": req["engine"],
            "model_id": ENGINE_CATALOG.get(req["engine"], {}).get("model_id", ""),
            "license": ENGINE_CATALOG.get(req["engine"], {}).get("license", ""),
            "created_at": utc_now_iso(),
            "started_at": None,
            "finished_at": None,
            "request": req,
            "variants": [],
            "artifacts": [],
            "error": None,
            "gpu": gpu_info().get("name", "unknown"),
        }
        with self._jobs_lock:
            self._jobs[jid] = rec
        self._save_job_json(jid)
        self._q.put((jid, req, ref_video_path))
        return dict(rec)

    def _save_job_json(self, jid: str) -> None:
        rec = self.get_job(jid)
        if not rec:
            return
        p = WORK_DIR / jid / "job.json"
        p.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")

    def _mirror_job_to_drive(self, jid: str) -> None:
        if not DRIVE_BRIDGE_DIR.exists():
            return
        src = WORK_DIR / jid
        dst = DRIVE_BRIDGE_DIR / "outbox" / jid
        dst.mkdir(parents=True, exist_ok=True)
        for item in src.iterdir():
            if item.is_file() and item.suffix.lower() in (".npz", ".bvh", ".fbx", ".html", ".json"):
                shutil.copy2(item, dst / item.name)

    def _run_loop(self) -> None:
        while True:
            jid, req, ref_video = self._q.get()
            try:
                self._execute(jid, req, ref_video)
            except Exception as exc:
                tb = traceback.format_exc()
                print(f"[JobRunner] Job {jid} failed: {exc}\n{tb}", flush=True)
                with self._jobs_lock:
                    self._jobs[jid]["status"] = "failed"
                    self._jobs[jid]["finished_at"] = utc_now_iso()
                    self._jobs[jid]["error"] = f"{type(exc).__name__}: {exc}\n{tb[-1200:]}"
                self._save_job_json(jid)
                rec = self.get_job(jid)
                if rec and (rec.get("source") == "drive" or req.get("mirror_to_drive")):
                    self._mirror_job_to_drive(jid)
            finally:
                self._q.task_done()

    def _execute(self, jid: str, req: Dict[str, Any], ref_video: Optional[Path]) -> None:
        with self._jobs_lock:
            self._jobs[jid]["status"] = "running"
            self._jobs[jid]["started_at"] = utc_now_iso()
        self._save_job_json(jid)

        job_dir = WORK_DIR / jid
        engine_name = req["engine"]
        adapter = self.engines.get(engine_name)
        if engine_name == "flowhmr":
            variants = adapter.generate(req, job_dir, ref_video=ref_video)
        else:
            variants = adapter.generate(req, job_dir)

        # Collect all downloadable artifact filenames
        artifacts: List[str] = []
        seen = set()
        for v in variants:
            for fn in v.get("files", []):
                if fn and fn not in seen:
                    seen.add(fn)
                    artifacts.append(fn)
            hfn = v.get("html_filename")
            if hfn and hfn not in seen:
                seen.add(hfn)
                artifacts.append(hfn)

        with self._jobs_lock:
            self._jobs[jid]["status"] = "succeeded"
            self._jobs[jid]["finished_at"] = utc_now_iso()
            self._jobs[jid]["variants"] = variants
            self._jobs[jid]["artifacts"] = artifacts
            self._jobs[jid]["model_id"] = getattr(adapter, "model_id", self._jobs[jid]["model_id"])
            self._jobs[jid]["gpu"] = gpu_info().get("name", "unknown")
        self._save_job_json(jid)

        rec = self.get_job(jid)
        if rec and (rec.get("source") == "drive" or req.get("mirror_to_drive")):
            self._mirror_job_to_drive(jid)


# ---------------------------------------------------------------------------
# Drive Session Heartbeat & Inbox Watcher
# ---------------------------------------------------------------------------


def read_current_tunnel_url() -> Optional[str]:
    if TUNNEL_URL_FILE.exists():
        text = TUNNEL_URL_FILE.read_text(encoding="utf-8").strip()
        if text.startswith("https://"):
            return text
    return None


_SESSION_WRITE_LOCK = threading.Lock()


def write_drive_session_heartbeat(engines: EngineManager, runner: JobRunner) -> None:
    if not DRIVE_BRIDGE_DIR.exists():
        return
    DRIVE_BRIDGE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "status": "online",
        "updated_at": utc_now_iso(),
        "tunnel_url": read_current_tunnel_url(),
        "gpu": gpu_info(),
        "max_resident_engines": engines.max_resident,
        "engines_installed": [k for k in ENGINE_CATALOG if is_engine_installed(k)],
        "engines_loaded": engines.loaded_names(),
        "fbx_sdk_available": has_pkg("fbx"),
        "queue_size": runner.queue_size(),
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    with _SESSION_WRITE_LOCK:
        tmp = DRIVE_BRIDGE_DIR / f"session.{uuid.uuid4().hex[:8]}.tmp"
        dst = DRIVE_BRIDGE_DIR / "session.json"
        tmp.write_text(text, encoding="utf-8")
        try:
            tmp.replace(dst)
        except OSError:
            dst.write_text(text, encoding="utf-8")
            tmp.unlink(missing_ok=True)


def start_drive_watcher(engines: EngineManager, runner: JobRunner) -> None:
    def _loop() -> None:
        last_hb = 0.0
        while True:
            try:
                now = time.time()
                if DRIVE_BRIDGE_DIR.exists():
                    for sub in ("inbox", "outbox", "processed", "failed", "refs"):
                        (DRIVE_BRIDGE_DIR / sub).mkdir(parents=True, exist_ok=True)
                    if now - last_hb >= 20.0:
                        write_drive_session_heartbeat(engines, runner)
                        last_hb = now
                    inbox = DRIVE_BRIDGE_DIR / "inbox"
                    for item in sorted(inbox.glob("*.json")):
                        try:
                            raw = json.loads(item.read_text(encoding="utf-8"))
                            jid = str(raw.get("job_id") or item.stem)
                            job_dir = WORK_DIR / jid
                            job_dir.mkdir(parents=True, exist_ok=True)
                            ref_video: Optional[Path] = None
                            if raw.get("ref_video_drive_rel"):
                                cand = DRIVE_BRIDGE_DIR / str(raw["ref_video_drive_rel"])
                                if cand.exists():
                                    ref_video = job_dir / f"ref_video{cand.suffix}"
                                    shutil.copy2(cand, ref_video)
                            req = JobRequest(
                                engine=raw.get("engine", "hymotion_1b"),
                                prompt=raw.get("prompt", ""),
                                duration=float(raw.get("duration", 4.0)),
                                num_variants=int(raw.get("num_variants", 4)),
                                seed=int(raw.get("seed", 42)),
                                guidance_scale=float(raw.get("guidance_scale", 5.0)),
                                prefix=raw.get("prefix", "motion"),
                                extra=raw.get("extra") or {},
                                mirror_to_drive=True,
                            ).model_dump()
                            runner.submit(req, job_id=jid, ref_video_path=ref_video, source="drive")
                            shutil.move(str(item), str(DRIVE_BRIDGE_DIR / "processed" / item.name))
                            print(f"[DriveWatcher] Picked up Drive motion job {jid}", flush=True)
                        except Exception as item_err:
                            print(f"[DriveWatcher] Failed parsing {item.name}: {item_err}", flush=True)
                            try:
                                shutil.move(str(item), str(DRIVE_BRIDGE_DIR / "failed" / item.name))
                            except Exception:
                                pass
            except Exception as err:
                print(f"[DriveWatcher] Loop warning: {err}", flush=True)
            time.sleep(2.5)

    threading.Thread(target=_loop, name="drive-motion-watcher", daemon=True).start()


# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

engines_mgr = EngineManager()
job_runner = JobRunner(engines_mgr)
start_drive_watcher(engines_mgr, job_runner)

app = FastAPI(title="FPSGAME Colab Motion Worker", version="1.0.0")


def require_auth(authorization: Optional[str] = Header(default=None)) -> None:
    if not AUTH_TOKEN:
        raise HTTPException(status_code=503, detail="Worker token not configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    provided = authorization.split(" ", 1)[1].strip()
    if not hmac.compare_digest(provided, AUTH_TOKEN):
        raise HTTPException(status_code=403, detail="Invalid token")


@app.get("/v1/ping")
def ping() -> Dict[str, Any]:
    return {"ok": True, "ts": utc_now_iso()}


@app.get("/v1/health", dependencies=[Depends(require_auth)])
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "ts": utc_now_iso(),
        "gpu": gpu_info(),
        "tunnel_url": read_current_tunnel_url(),
        "drive_mounted": DRIVE_BRIDGE_DIR.exists(),
        "max_resident_engines": engines_mgr.max_resident,
        "engines_installed": [k for k in ENGINE_CATALOG if is_engine_installed(k)],
        "engines_loaded": engines_mgr.loaded_names(),
        "fbx_sdk_available": has_pkg("fbx"),
        "queue_size": job_runner.queue_size(),
    }


@app.get("/v1/engines", dependencies=[Depends(require_auth)])
def list_engines() -> Dict[str, Any]:
    loaded = set(engines_mgr.loaded_names())
    out = {}
    for name, meta in ENGINE_CATALOG.items():
        out[name] = {
            **{k: v for k, v in meta.items() if k != "subdir"},
            "installed": is_engine_installed(name),
            "loaded": name in loaded,
        }
    return {"engines": out}


@app.post("/v1/engines/{engine_name}/load", dependencies=[Depends(require_auth)])
def load_engine(engine_name: str) -> Dict[str, Any]:
    if engine_name not in ENGINE_CATALOG:
        raise HTTPException(status_code=404, detail=f"Unknown engine: {engine_name}")
    try:
        engines_mgr.get(engine_name)
    except Exception as exc:
        tb = traceback.format_exc()
        raise HTTPException(status_code=500, detail=f"{exc}\n{tb[-1200:]}")
    write_drive_session_heartbeat(engines_mgr, job_runner)
    return {"loaded": engines_mgr.loaded_names(), "gpu": gpu_info()}


@app.post("/v1/engines/unload", dependencies=[Depends(require_auth)])
def unload_engines() -> Dict[str, Any]:
    evicted = engines_mgr.unload_all()
    write_drive_session_heartbeat(engines_mgr, job_runner)
    return {"evicted": evicted, "gpu": gpu_info()}


@app.get("/v1/logs", dependencies=[Depends(require_auth)])
def get_logs(lines: int = 80) -> Dict[str, Any]:
    log_path = Path("/content/motion_worker_server.log")
    if not log_path.exists():
        return {"lines": []}
    content = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return {"lines": content[-max(1, min(lines, 400)) :]}


@app.post("/v1/jobs", dependencies=[Depends(require_auth)])
async def create_job(
    request: Request,
    payload_json: Optional[str] = Form(default=None),
    ref_video: Optional[UploadFile] = File(default=None),
) -> JSONResponse:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        body = await request.json()
        parsed = JobRequest(**body)
    elif payload_json:
        parsed = JobRequest(**json.loads(payload_json))
    else:
        raise HTTPException(status_code=400, detail="Send application/json body or multipart field payload_json")

    if parsed.engine not in ENGINE_CATALOG:
        raise HTTPException(status_code=400, detail=f"Unknown engine: {parsed.engine}")

    jid = f"mjob_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    job_dir = WORK_DIR / jid
    job_dir.mkdir(parents=True, exist_ok=True)

    saved_video: Optional[Path] = None
    if ref_video is not None:
        ext = Path(ref_video.filename or "ref.mp4").suffix or ".mp4"
        saved_video = job_dir / f"ref_video{ext}"
        saved_video.write_bytes(await ref_video.read())

    rec = job_runner.submit(parsed.model_dump(), job_id=jid, ref_video_path=saved_video, source="http")
    return JSONResponse(status_code=202, content=rec)


@app.get("/v1/jobs/{job_id}", dependencies=[Depends(require_auth)])
def get_job(job_id: str) -> Dict[str, Any]:
    rec = job_runner.get_job(job_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Job not found")
    return rec


@app.get("/v1/jobs/{job_id}/files/{filename}", dependencies=[Depends(require_auth)])
def download_file(job_id: str, filename: str) -> FileResponse:
    if Path(job_id).name != job_id or Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid path")
    target = (WORK_DIR / job_id / filename).resolve()
    base = (WORK_DIR / job_id).resolve()
    if not str(target).startswith(str(base)) or not target.exists():
        raise HTTPException(status_code=404, detail="File not found")
    media = "text/html" if target.suffix.lower() == ".html" else "application/octet-stream"
    return FileResponse(str(target), media_type=media, filename=filename)


@app.delete("/v1/jobs/{job_id}", dependencies=[Depends(require_auth)])
def delete_job(job_id: str) -> Dict[str, Any]:
    if Path(job_id).name != job_id:
        raise HTTPException(status_code=400, detail="Invalid job_id")
    job_dir = WORK_DIR / job_id
    if job_dir.exists():
        shutil.rmtree(job_dir, ignore_errors=True)
    return {"deleted": job_id}
