"""FPSGAME Isolated Colab Motion Worker Server for NVIDIA Kimodo (SOMA-RP v1.2).

Runs inside Google Colab (isolated from HY-Motion's `transformers<5.0` environment;
Kimodo requires `transformers==5.1.0` + `peft>=0.18`).
Optimized for Tesla T4 (15-16 GB VRAM) as well as L4 / A100 / H100 GPUs:
  - >= 22 GB VRAM (L4/A100/H100): official upstream LLM2Vec Llama-3-8B on CUDA (bf16).
  - < 22 GB VRAM (T4 15-16 GB): automatic 4-bit NF4 FP16 quantization for Llama-3-8B
    + dual LLM2Vec LoRA adapters (~5.2 GB text encoder + <3 GB 282M Kimodo denoiser
    = ~7.5-8.5 GB total VRAM, <3 GB CPU RAM), with optional CPU offload fallback
    (`KIMODO_TEXT_ENCODER_MODE=cpu`, <3 GB VRAM on High-RAM >= 24 GB instances).

Exposes the exact same Bearer-authenticated FastAPI HTTP API (Cloudflare Quick Tunnel)
AND Google Drive inbox/outbox queue watcher as `colab_motion_server.py`, isolated under
`MyDrive/FPSGAME_KimodoBridge/` so it never collides with HY-Motion sessions.

Primary engines (commercial-ready NVIDIA Open Model License):
  - kimodo_soma      : nvidia/Kimodo-SOMA-RP-v1.2 (default, 30 fps, max 10s/segment,
                       multi-prompt + keyframe/path/EE constraints + foot-skate cleanup)
  - kimodo_soma_ardy : nvidia/Kimodo-SOMA-RP-ArdyRep-v1.2 (ARDY global-root representation)

Every generated variant is exported as:
  - Standardized SMPL-H 22-joint `.npz` (`poses[T,52,3]`, `trans[T,3]`, `joints3d[T,22,3]`,
    `fps`, `joint_names`, `seed`, `prompt`, `source_skeleton="somaskel77"`, `foot_contacts`)
    -> 100% plug-and-play with `colab_motion_client.py` previews & `retarget_polish_blender.py`!
  - Native lossless Kimodo SOMA-77 `*_soma77.npz` (full 77 joints, local/global rot mats,
    smooth_root_pos, foot_contacts — reusable for Kimodo keyframe constraints!)
  - Native SOMA-77 standard T-pose `.bvh` (with pure-Python 22-joint BVH fallback)
  - Self-contained interactive 3D wireframe `.html` viewer (zero CDN dependency)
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
import tempfile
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
# Configuration (Strictly Isolated from HY-Motion Bridge)
# ---------------------------------------------------------------------------

WORK_DIR = Path(os.environ.get("KIMODO_WORK_DIR", "/content/kimodo_worker_jobs"))
DRIVE_BRIDGE_DIR = Path(os.environ.get("DRIVE_BRIDGE_DIR", "/content/drive/MyDrive/FPSGAME_KimodoBridge"))
AUTH_TOKEN = os.environ.get("KIMODO_WORKER_TOKEN", os.environ.get("MOTION_WORKER_TOKEN", "")).strip()
HF_TOKEN = os.environ.get("HF_TOKEN", "").strip() or None
TUNNEL_URL_FILE = Path(os.environ.get("TUNNEL_URL_FILE", "/content/kimodo_worker_tunnel_url.txt"))
KIMODO_REPO_DIR = Path(os.environ.get("KIMODO_REPO_DIR", "/content/kimodo"))
KIMODO_TEXT_ENCODER_MODE = os.environ.get("KIMODO_TEXT_ENCODER_MODE", "auto").strip().lower()

WORK_DIR.mkdir(parents=True, exist_ok=True)
if KIMODO_REPO_DIR.exists() and str(KIMODO_REPO_DIR) not in sys.path:
    sys.path.insert(0, str(KIMODO_REPO_DIR))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def system_ram_gb() -> float:
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return round(kb / (1024 * 1024), 2)
    except Exception:
        pass
    return 0.0


def gpu_info() -> Dict[str, Any]:
    if not torch.cuda.is_available():
        return {
            "available": False,
            "name": "CPU",
            "vram_total_gb": 0.0,
            "vram_used_gb": 0.0,
            "bf16": False,
            "ram_total_gb": system_ram_gb(),
        }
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
        "ram_total_gb": system_ram_gb(),
    }


def has_pkg(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


ENGINE_CATALOG: Dict[str, Dict[str, Any]] = {
    "kimodo_soma": {
        "category": "text2motion",
        "model_id": "nvidia/Kimodo-SOMA-RP-v1.2",
        "kimodo_key": "kimodo-soma-rp-v1.2",
        "license": "NVIDIA Open Model License (Commercial-Ready) + Apache-2.0 Code",
        "fps": 30.0,
        "duration_range": [0.5, 10.0],
        "supports_video": False,
        "supports_constraints": True,
        "supports_multiprompt": True,
        "vram_recommended_gb": 8.0,
        "description": (
            "NVIDIA Kimodo SOMA-RP v1.2 (282M Two-Stage Denoiser, 700h commercial mocap). "
            "Supports full-quality inference on Tesla T4 via 4-bit NF4 LLM2Vec (~8 GB VRAM), "
            "multi-prompt chaining, keyframe/2D-path/EE constraints, and foot-skate cleanup."
        ),
    },
    "kimodo_soma_ardy": {
        "category": "text2motion",
        "model_id": "nvidia/Kimodo-SOMA-RP-ArdyRep-v1.2",
        "kimodo_key": "kimodo-soma-rp-ardyrep-v1.2",
        "license": "NVIDIA Open Model License (Commercial-Ready) + Apache-2.0 Code",
        "fps": 30.0,
        "duration_range": [0.5, 10.0],
        "supports_video": False,
        "supports_constraints": True,
        "supports_multiprompt": True,
        "vram_recommended_gb": 8.0,
        "description": (
            "NVIDIA Kimodo SOMA-RP ArdyRep v1.2 (raw hips global-root ARDY motion representation, "
            "commercial-ready NVIDIA Open Model License)."
        ),
    },
}


def is_engine_installed(name: str) -> bool:
    if name not in ENGINE_CATALOG:
        return False
    return has_pkg("kimodo") or (KIMODO_REPO_DIR / "kimodo" / "model" / "load_model.py").exists()


# ---------------------------------------------------------------------------
# Canonical SMPL-H 22-Joint Kinematics, SOMA-77 -> SMPL-H Mapping & Exports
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

# Exact correspondence from canonical SMPL-H 22 body joints to Kimodo SOMASkeleton77 bone names.
# Both SMPL-H and SOMA-77 (standard T-pose) share identical world axes:
#   +X = character left, +Y = up, +Z = character forward, identity R_global = T-pose.
# SOMA's Neck1 -> Neck2 -> Head chain collapses cleanly when deriving SMPL-H local rotations from
# global rotations: R_loc[Head] = R_glob[Neck1]^T @ R_glob[Head], preserving 100% exact global Head orientation.
SOMA77_FOR_SMPLH_22: List[str] = [
    "Hips",           # 0  Pelvis
    "LeftLeg",        # 1  L_Hip
    "RightLeg",       # 2  R_Hip
    "Spine1",         # 3  Spine1
    "LeftShin",       # 4  L_Knee
    "RightShin",      # 5  R_Knee
    "Spine2",         # 6  Spine2
    "LeftFoot",       # 7  L_Ankle
    "RightFoot",      # 8  R_Ankle
    "Chest",          # 9  Spine3
    "LeftToeBase",    # 10 L_Foot
    "RightToeBase",   # 11 R_Foot
    "Neck1",          # 12 Neck
    "LeftShoulder",   # 13 L_Collar
    "RightShoulder",  # 14 R_Collar
    "Head",           # 15 Head
    "LeftArm",        # 16 L_Shoulder
    "RightArm",       # 17 R_Shoulder
    "LeftForeArm",    # 18 L_Elbow
    "RightForeArm",   # 19 R_Elbow
    "LeftHand",       # 20 L_Wrist
    "RightHand",      # 21 R_Wrist
]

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

SMPLH_EDGES: List[Tuple[int, int]] = [
    (0, 1), (1, 4), (4, 7), (7, 10),
    (0, 2), (2, 5), (5, 8), (8, 11),
    (0, 3), (3, 6), (6, 9), (9, 12), (12, 15),
    (9, 13), (13, 16), (16, 18), (18, 20),
    (9, 14), (14, 17), (17, 19), (19, 21),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rotmat_to_axis_angle(R: np.ndarray) -> np.ndarray:
    """Numerically stable (..., 3, 3) rotation matrix -> (..., 3) Rodrigues axis-angle via quaternion."""
    R = np.asarray(R, dtype=np.float64)
    shape = R.shape[:-2]
    M = R.reshape(-1, 3, 3)
    N = M.shape[0]
    q = np.zeros((N, 4), dtype=np.float64)
    for i in range(N):
        m = M[i]
        tr = m[0, 0] + m[1, 1] + m[2, 2]
        if tr > 0.0:
            s = math.sqrt(tr + 1.0) * 2.0
            q[i] = [0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = math.sqrt(max(1e-12, 1.0 + m[0, 0] - m[1, 1] - m[2, 2])) * 2.0
            q[i] = [(m[2, 1] - m[1, 2]) / s, 0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s]
        elif m[1, 1] > m[2, 2]:
            s = math.sqrt(max(1e-12, 1.0 + m[1, 1] - m[0, 0] - m[2, 2])) * 2.0
            q[i] = [(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s]
        else:
            s = math.sqrt(max(1e-12, 1.0 + m[2, 2] - m[0, 0] - m[1, 1])) * 2.0
            q[i] = [(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s]
    q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
    # Canonicalize hemisphere w >= 0 so angle is in [0, pi]
    neg = q[:, 0] < 0.0
    q[neg] = -q[neg]
    xyz = q[:, 1:]
    sin_half = np.linalg.norm(xyz, axis=-1, keepdims=True)
    w = np.clip(q[:, 0:1], -1.0, 1.0)
    angle = 2.0 * np.arctan2(sin_half, w)
    small = sin_half < 1e-8
    scale = np.where(small, 2.0, angle / np.where(small, 1.0, sin_half))
    aa = xyz * scale
    return aa.reshape(*shape, 3)


def axis_angle_to_rotmat(aa: np.ndarray) -> np.ndarray:
    aa = np.asarray(aa, dtype=np.float64)
    shape = aa.shape[:-1]
    v = aa.reshape(-1, 3)
    theta = np.linalg.norm(v, axis=-1, keepdims=True)
    small = theta < 1e-8
    safe = np.where(small, 1.0, theta)
    k = v / safe
    kx, ky, kz = k[:, 0], k[:, 1], k[:, 2]
    z = np.zeros_like(kx)
    K = np.stack(
        [
            np.stack([z, -kz, ky], axis=-1),
            np.stack([kz, z, -kx], axis=-1),
            np.stack([-ky, kx, z], axis=-1),
        ],
        axis=-2,
    )
    eye = np.broadcast_to(np.eye(3, dtype=np.float64), (v.shape[0], 3, 3))
    R = eye + np.sin(theta)[..., None] * K + (1.0 - np.cos(theta)[..., None]) * (K @ K)
    R = np.where(small[..., None], eye, R)
    return R.reshape(*shape, 3, 3)


def rotmat_to_euler_zxy_deg(R: np.ndarray) -> np.ndarray:
    R = np.asarray(R, dtype=np.float64)
    sx = np.clip(R[..., 2, 1], -1.0, 1.0)
    x = np.arcsin(sx)
    cx = np.cos(x)
    gimbal = np.abs(cx) < 1e-6
    z = np.where(gimbal, np.arctan2(R[..., 1, 0], R[..., 0, 0]), np.arctan2(-R[..., 0, 1], R[..., 1, 1]))
    y = np.where(gimbal, 0.0, np.arctan2(-R[..., 2, 0], R[..., 2, 2]))
    return np.rad2deg(np.stack([z, x, y], axis=-1))


def export_smplh_to_bvh(
    poses_aa: np.ndarray,
    trans: np.ndarray,
    out_path: Path,
    fps: float = 30.0,
    scale: float = 100.0,
) -> None:
    """Fallback pure-Python 22-joint BVH exporter (cm, Y-up)."""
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
    R_all = axis_angle_to_rotmat(body_aa)
    eulers = rotmat_to_euler_zxy_deg(R_all)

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


def soma77_to_canonical_smplh(
    global_rot_mats: np.ndarray,
    posed_joints: np.ndarray,
    root_positions: np.ndarray,
    bone_index: Dict[str, int],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Convert Kimodo SOMA-77 (standard T-pose) outputs to canonical FPSGAME SMPL-H 22 format.

    Args:
        global_rot_mats: (T, J, 3, 3) global rotation matrices in standard T-pose (Y-up, +Z fwd, +X left).
        posed_joints: (T, J, 3) global 3D joint positions in meters.
        root_positions: (T, 3) Hips root translation in meters.
        bone_index: mapping from SOMA bone name -> joint index in global_rot_mats/posed_joints.

    Returns:
        poses_52: (T, 52, 3) float32 axis-angle local rotations (first 22 body joints populated).
        trans: (T, 3) float32 root translation in meters.
        joints3d_22: (T, 22, 3) float32 global joint positions in SMPL-H 22 order.
    """
    idx_22 = [int(bone_index[name]) for name in SOMA77_FOR_SMPLH_22]
    R_glob_22 = np.asarray(global_rot_mats[:, idx_22, :, :], dtype=np.float64)  # (T, 22, 3, 3)
    joints3d_22 = np.asarray(posed_joints[:, idx_22, :], dtype=np.float32)      # (T, 22, 3)
    trans = np.asarray(root_positions, dtype=np.float32).reshape(-1, 3)

    T = R_glob_22.shape[0]
    R_loc_22 = np.zeros((T, 22, 3, 3), dtype=np.float64)
    for j in range(22):
        p = SMPLH_BODY_PARENTS[j]
        if p < 0:
            R_loc_22[:, j] = R_glob_22[:, j]
        else:
            R_loc_22[:, j] = np.einsum("tji,tjk->tik", R_glob_22[:, p], R_glob_22[:, j])

    aa_22 = rotmat_to_axis_angle(R_loc_22).astype(np.float32)  # (T, 22, 3)
    poses_52 = np.zeros((T, 52, 3), dtype=np.float32)
    poses_52[:, :22, :] = aa_22
    return poses_52, trans, joints3d_22


def analyze_motion_metrics(joints3d: np.ndarray, fps: float) -> Dict[str, Any]:
    j = np.asarray(joints3d, dtype=np.float64)
    T = int(j.shape[0])
    dt = 1.0 / max(float(fps), 1.0)
    duration = (T - 1) * dt if T > 1 else 0.0
    pelvis = j[:, 0, :]
    root_disp = float(np.linalg.norm(pelvis[-1, [0, 2]] - pelvis[0, [0, 2]])) if T > 1 else 0.0
    root_path = float(np.sum(np.linalg.norm(np.diff(pelvis[:, [0, 2]], axis=0), axis=-1))) if T > 1 else 0.0

    foot_ids = [7, 8, 10, 11]
    feet = j[:, foot_ids, :]
    min_y = float(np.min(feet[:, :, 1])) if T > 0 else 0.0
    contact_thresh = min_y + 0.06
    if T > 1:
        foot_vel_xz = np.linalg.norm(np.diff(feet[:, :, [0, 2]], axis=0), axis=-1) / dt
        in_contact = (feet[:-1, :, 1] <= contact_thresh) & (feet[1:, :, 1] <= contact_thresh)
        contact_ratio = float(np.mean(in_contact))
        slide_cm_s = float(np.mean(foot_vel_xz[in_contact]) * 100.0) if np.any(in_contact) else 0.0
    else:
        contact_ratio = 0.0
        slide_cm_s = 0.0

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


def write_interactive_html_preview(
    variants_joints: List[Tuple[str, np.ndarray, float, int]],
    prompt: str,
    out_path: Path,
) -> None:
    """Write a zero-dependency interactive 3D HTML5 Canvas viewer for all variants."""
    payload = []
    for label, j3, fps, seed in variants_joints:
        # Round to 4 decimals (~0.1 mm) to keep HTML compact
        payload.append(
            {
                "label": label,
                "seed": int(seed),
                "fps": float(fps),
                "joints": np.round(np.asarray(j3, dtype=np.float32), 4).tolist(),
            }
        )
    data_json = json.dumps({"prompt": prompt, "edges": SMPLH_EDGES, "variants": payload}, ensure_ascii=False)
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>FPSGAME Kimodo 3D Motion Preview</title>
<style>
  body {{ margin:0; background:#10141b; color:#e6edf6; font-family:system-ui,sans-serif; }}
  header {{ padding:10px 16px; background:#171d27; border-bottom:1px solid #2a3444; display:flex; gap:14px; align-items:center; flex-wrap:wrap; }}
  button, input[type=range] {{ cursor:pointer; }}
  button {{ background:#263449; color:#eef5ff; border:1px solid #3d5270; border-radius:6px; padding:5px 12px; }}
  button:hover {{ background:#334663; }}
  #grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(340px, 1fr)); gap:10px; padding:12px; }}
  .card {{ background:#151b24; border:1px solid #283241; border-radius:8px; padding:8px; }}
  .title {{ font-size:13px; color:#b8c7dc; margin-bottom:6px; display:flex; justify-content:space-between; }}
  canvas {{ width:100%; height:320px; display:block; background:#0e131a; border-radius:6px; cursor:grab; }}
  .hint {{ font-size:12px; color:#8fa2bc; }}
</style>
</head>
<body>
<header>
  <button id="playBtn">Pause</button>
  <input id="scrub" type="range" min="0" max="1" value="0" style="width:240px;" />
  <span id="timeLbl">0.00s</span>
  <button id="resetCam">Reset Orbit</button>
  <span class="hint">Drag any canvas to orbit 3D view &bull; Prompt: <b id="promptTxt"></b></span>
</header>
<div id="grid"></div>
<script>
const DATA = {data_json};
document.getElementById('promptTxt').textContent = DATA.prompt;
const grid = document.getElementById('grid');
const scrub = document.getElementById('scrub');
const timeLbl = document.getElementById('timeLbl');
const playBtn = document.getElementById('playBtn');
let playing = true, frame = 0, yaw = 0.55, pitch = 0.24, dragging = false, lx = 0, ly = 0;
const maxT = Math.max(...DATA.variants.map(v => v.joints.length));
const fps = DATA.variants[0]?.fps || 30;
scrub.max = Math.max(0, maxT - 1);

const canvases = DATA.variants.map((v, idx) => {{
  const card = document.createElement('div'); card.className = 'card';
  const title = document.createElement('div'); title.className = 'title';
  title.innerHTML = `<span>#${{idx+1}} ${{v.label}} (seed ${{v.seed}})</span><span>${{v.joints.length}}f @ ${{v.fps}}fps</span>`;
  const cv = document.createElement('canvas'); cv.width = 480; cv.height = 360;
  card.appendChild(title); card.appendChild(cv); grid.appendChild(card);
  cv.addEventListener('mousedown', e => {{ dragging = true; lx = e.clientX; ly = e.clientY; }});
  let minY = 999, sx = 0, sz = 0;
  for (const fr of v.joints) {{
    sx += fr[0][0]; sz += fr[0][2];
    for (const fi of [7,8,10,11]) if (fr[fi][1] < minY) minY = fr[fi][1];
  }}
  const n = Math.max(1, v.joints.length);
  return {{ cv, ctx: cv.getContext('2d'), v, center: [sx/n, minY + 0.9, sz/n], floorY: minY }};
}});
window.addEventListener('mouseup', () => dragging = false);
window.addEventListener('mousemove', e => {{
  if (!dragging) return;
  yaw += (e.clientX - lx) * 0.01; pitch = Math.max(-1.2, Math.min(1.2, pitch + (e.clientY - ly) * 0.01));
  lx = e.clientX; ly = e.clientY;
}});
playBtn.onclick = () => {{ playing = !playing; playBtn.textContent = playing ? 'Pause' : 'Play'; }};
scrub.oninput = () => {{ frame = Number(scrub.value); playing = false; playBtn.textContent = 'Play'; }};
document.getElementById('resetCam').onclick = () => {{ yaw = 0.55; pitch = 0.24; }};

function proj(pt, ctr, w, h) {{
  const x = pt[0]-ctr[0], y = pt[1]-ctr[1], z = pt[2]-ctr[2];
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  const x1 = x*cy + z*sy, z1 = -x*sy + z*cy;
  const y2 = y*cp - z1*sp;
  const s = 140;
  return [w*0.5 + x1*s, h*0.56 - y2*s];
}}
function draw() {{
  for (const item of canvases) {{
    const {{ctx, cv, v, center, floorY}} = item;
    const w = cv.width, h = cv.height;
    ctx.clearRect(0, 0, w, h);
    // Floor grid
    ctx.strokeStyle = '#222d3d'; ctx.lineWidth = 1;
    for (let g = -1.2; g <= 1.21; g += 0.4) {{
      const a = proj([center[0]+g, floorY, center[2]-1.2], center, w, h);
      const b = proj([center[0]+g, floorY, center[2]+1.2], center, w, h);
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
      const c = proj([center[0]-1.2, floorY, center[2]+g], center, w, h);
      const d = proj([center[0]+1.2, floorY, center[2]+g], center, w, h);
      ctx.beginPath(); ctx.moveTo(c[0], c[1]); ctx.lineTo(d[0], d[1]); ctx.stroke();
    }}
    const fi = Math.min(Math.floor(frame), v.joints.length - 1);
    const pts = v.joints[fi].map(p => proj(p, center, w, h));
    for (const [a, b] of DATA.edges) {{
      ctx.strokeStyle = [1,4,7,13,16,18].includes(a) ? '#6ec8ff' : [2,5,8,14,17,19].includes(a) ? '#ffb067' : '#e2ebf5';
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(pts[a][0], pts[a][1]); ctx.lineTo(pts[b][0], pts[b][1]); ctx.stroke();
    }}
    for (let j = 0; j < pts.length; j++) {{
      const contact = [7,8,10,11].includes(j) && (v.joints[fi][j][1] <= floorY + 0.06);
      ctx.fillStyle = contact ? '#4ef28f' : '#ffffff';
      ctx.beginPath(); ctx.arc(pts[j][0], pts[j][1], contact ? 4.5 : 2.5, 0, Math.PI*2); ctx.fill();
    }}
  }}
  scrub.value = Math.floor(frame);
  timeLbl.textContent = (frame / fps).toFixed(2) + 's';
}}
let lastTs = performance.now();
function tick(ts) {{
  const dt = (ts - lastTs) / 1000; lastTs = ts;
  if (playing) frame = (frame + dt * fps) % maxT;
  draw();
  requestAnimationFrame(tick);
}}
requestAnimationFrame(tick);
</script>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")


# ---------------------------------------------------------------------------
# T4-Friendly 4-bit NF4 LLM2Vec Text Encoder + Kimodo Model Adapter
# ---------------------------------------------------------------------------

LLAMA3_BASE_REPO = "meta-llama/Meta-Llama-3-8B-Instruct"
LLM2VEC_MNTP_REPO = "McGill-NLP/LLM2Vec-Meta-Llama-3-8B-Instruct-mntp"
LLM2VEC_SUP_REPO = "McGill-NLP/LLM2Vec-Meta-Llama-3-8B-Instruct-mntp-supervised"


def _verify_hf_llama3_access() -> None:
    """Give an immediate, clear message if HF_TOKEN is missing or Llama-3 license is not yet accepted."""
    from huggingface_hub import HfApi

    api = HfApi(token=HF_TOKEN)
    try:
        api.model_info(LLAMA3_BASE_REPO, token=HF_TOKEN)
    except Exception as exc:
        msg = str(exc)
        if "401" in msg or "403" in msg or "gated" in msg.lower() or "access" in msg.lower():
            raise RuntimeError(
                f"无法访问门禁模型 {LLAMA3_BASE_REPO}（Kimodo 的 LLM2Vec 文本编码器底座）。\n"
                "请完成以下两步（免费，无需注册码）：\n"
                "  1. 打开 https://huggingface.co/meta-llama/Meta-Llama-3-8B-Instruct 点击同意协议（通常几分钟内自动通过）；\n"
                "  2. 在 https://huggingface.co/settings/tokens 新建 Read Token，填入 Colab Secrets 的 `HF_TOKEN` "
                "或 Drive `MyDrive/FPSGAME_KimodoBridge/config/hf_token.txt` 后重跑 Cell 1。"
            ) from exc


class NF4LLM2VecEncoder:
    """Drop-in replacement for `kimodo.model.LLM2VecEncoder` using 4-bit NF4 on <22 GB GPUs (Tesla T4).

    Cuts Llama-3-8B LLM2Vec VRAM from ~16.5 GB -> ~5.2 GB while keeping full FP32 embeddings for
    Kimodo's denoiser and guarding `.to()` calls inside `LLM2Vec.encode()`.
    """

    def __init__(self, llm_dim: int = 4096) -> None:
        self.llm_dim = llm_dim
        self._device = "cuda:0" if torch.cuda.is_available() else "cpu"

        if not has_pkg("bitsandbytes"):
            print("[Kimodo][T4-NF4] Installing bitsandbytes...", flush=True)
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "bitsandbytes"], check=True)

        from peft import PeftModel
        from transformers import AutoTokenizer, BitsAndBytesConfig
        from kimodo.model.llm2vec.llm2vec import LLM2Vec
        from kimodo.model.llm2vec.models.bidirectional_llama import LlamaBiModel

        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        compute_dtype = torch.bfloat16 if gpu_info().get("bf16", False) else torch.float16
        cache_dir = os.environ.get("HUGGINGFACE_CACHE_DIR") or os.environ.get("HF_HOME") or None

        print(
            f"[Kimodo][T4-NF4] Loading {LLAMA3_BASE_REPO} in 4-bit NF4 (compute={compute_dtype}) on cuda:0...",
            flush=True,
        )
        tokenizer = AutoTokenizer.from_pretrained(LLM2VEC_MNTP_REPO, cache_dir=cache_dir, token=HF_TOKEN)
        tokenizer.pad_token = tokenizer.eos_token
        tokenizer.padding_side = "left"

        bnb_cfg = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=compute_dtype,
        )
        try:
            base_model = LlamaBiModel.from_pretrained(
                LLAMA3_BASE_REPO,
                quantization_config=bnb_cfg,
                torch_dtype=compute_dtype,
                device_map={"": 0},
                low_cpu_mem_usage=True,
                cache_dir=cache_dir,
                token=HF_TOKEN,
            )
        except Exception as first_exc:
            print(f"[Kimodo][T4-NF4] Retry without double_quant after: {first_exc}", flush=True)
            gc.collect()
            torch.cuda.empty_cache()
            bnb_cfg_fb = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=False,
                bnb_4bit_compute_dtype=compute_dtype,
            )
            base_model = LlamaBiModel.from_pretrained(
                LLAMA3_BASE_REPO,
                quantization_config=bnb_cfg_fb,
                torch_dtype=compute_dtype,
                device_map={"": "cuda:0"},
                low_cpu_mem_usage=True,
                cache_dir=cache_dir,
                token=HF_TOKEN,
            )

        # Attach both LLM2Vec LoRA adapters (MNTP + Supervised) on top of 4-bit base.
        # Prefer dual active adapters (zero 4-bit requantization drift); fallback to merge_and_unload if needed.
        print(f"[Kimodo][T4-NF4] Attaching LLM2Vec LoRA adapters ({LLM2VEC_MNTP_REPO} + supervised)...", flush=True)
        peft_model = PeftModel.from_pretrained(
            base_model,
            LLM2VEC_MNTP_REPO,
            adapter_name="mntp",
            is_trainable=False,
            token=HF_TOKEN,
        )
        peft_model.load_adapter(
            LLM2VEC_SUP_REPO,
            adapter_name="supervised",
            is_trainable=False,
            token=HF_TOKEN,
        )
        dual_ok = False
        try:
            # Verify multi-adapter activation works in installed PEFT version
            peft_model.base_model.set_adapter(["mntp", "supervised"])
            dual_ok = True
            print("[Kimodo][T4-NF4] Activated dual LoRA adapters ['mntp', 'supervised'] (zero requant drift).", flush=True)
        except Exception as dual_exc:
            print(f"[Kimodo][T4-NF4] Dual set_adapter unavailable ({dual_exc}); falling back to merge_and_unload...", flush=True)
            peft_model.delete_adapter("supervised")
            peft_model.set_adapter("mntp")
            merged = peft_model.merge_and_unload()
            peft_model = PeftModel.from_pretrained(merged, LLM2VEC_SUP_REPO, is_trainable=False, token=HF_TOKEN)

        # Critical: LLM2Vec.prepare_for_tokenization checks `config._name_or_path == "meta-llama/Meta-Llama-3-8B-Instruct"`
        peft_model.config._name_or_path = LLAMA3_BASE_REPO
        if hasattr(peft_model, "base_model") and hasattr(peft_model.base_model, "config"):
            peft_model.base_model.config._name_or_path = LLAMA3_BASE_REPO

        # Guard `.to()` / `_apply()` so `LLM2Vec.encode()`'s internal `self.to(device)` won't error on 4-bit weights
        peft_model.to = lambda *a, **kw: peft_model
        peft_model._apply = lambda fn, recurse=True: peft_model

        self.model = LLM2Vec(
            model=peft_model,
            tokenizer=tokenizer,
            pooling_mode="mean",
            max_length=512,
        )
        self.model.to = lambda *a, **kw: self.model
        self.model.eval()
        for p in self.model.parameters():
            p.requires_grad = False
        self.dual_adapters_active = dual_ok
        print(f"[Kimodo][T4-NF4] Text encoder ready ({gpu_info()}).", flush=True)

    def to(self, device: Any):
        return self

    def eval(self):
        self.model.eval()
        return self

    def get_device(self):
        return torch.device(self._device)

    def __call__(self, text: List[str] | str):
        is_string = False
        if isinstance(text, str):
            text = [text]
            is_string = True

        with torch.no_grad():
            encoded_text = self.model.encode(
                text,
                batch_size=1,
                show_progress_bar=False,
                device=self._device,
            )

        assert len(encoded_text.shape) >= 2 and self.llm_dim == encoded_text.shape[-1], (
            f"Unexpected LLM2Vec output shape: {tuple(encoded_text.shape)}"
        )
        encoded_text = encoded_text[:, None]
        lengths = np.ones(len(encoded_text), dtype=int).tolist()
        if is_string:
            encoded_text = encoded_text[0]
            lengths = lengths[0]

        if isinstance(encoded_text, torch.Tensor):
            out = encoded_text.detach().clone().to(device=self._device, dtype=torch.float32)
        else:
            out = torch.tensor(encoded_text, device=self._device, dtype=torch.float32)
        return out, lengths


def build_shared_text_encoder() -> Tuple[Any, str]:
    """Select and instantiate the best LLM2Vec text encoder for the current Colab GPU/RAM."""
    _verify_hf_llama3_access()
    g = gpu_info()
    vram_gb = float(g.get("vram_total_gb", 0.0))
    ram_gb = float(g.get("ram_total_gb", 0.0))
    mode = KIMODO_TEXT_ENCODER_MODE

    if mode == "auto":
        if vram_gb >= 22.0:
            mode = "full"
        elif vram_gb > 0.0:
            mode = "nf4"
        else:
            mode = "cpu"

    if mode == "nf4":
        try:
            enc = NF4LLM2VecEncoder(llm_dim=4096)
            return enc, "nf4_cuda"
        except Exception as nf4_exc:
            print(f"[Kimodo] NF4 text encoder failed ({nf4_exc}); checking CPU offload fallback...", flush=True)
            if ram_gb >= 20.0 or ram_gb == 0.0:
                mode = "cpu"
            else:
                raise RuntimeError(
                    f"T4 4-bit NF4 LLM2Vec 加载失败且系统内存仅 {ram_gb:.1f} GB（不足以 CPU 卸载 8B 编码器）。原错误: {nf4_exc}"
                ) from nf4_exc

    from kimodo.model.llm2vec.llm2vec_wrapper import LLM2VecEncoder

    if mode == "cpu":
        if 0.0 < ram_gb < 18.0:
            print(
                f"[Kimodo][WARN] System RAM is {ram_gb:.1f} GB; CPU-offloading Llama-3-8B may OOM on non-High-RAM runtimes.",
                flush=True,
            )
        os.environ["TEXT_ENCODER_DEVICE"] = "cpu"
        dtype_str = "bfloat16" if g.get("bf16", False) else "float32"
        print(f"[Kimodo] Loading official LLM2VecEncoder on CPU (dtype={dtype_str})...", flush=True)
        enc = LLM2VecEncoder(
            base_model_name_or_path=LLM2VEC_MNTP_REPO,
            peft_model_name_or_path=LLM2VEC_SUP_REPO,
            dtype=dtype_str,
            llm_dim=4096,
            device="cpu",
        )
        return enc, f"cpu_{dtype_str}"

    # mode == "full" (L4 24GB / A100 / H100)
    os.environ["TEXT_ENCODER_DEVICE"] = "cuda"
    dtype_str = "bfloat16" if g.get("bf16", False) else "float16"
    print(f"[Kimodo] Loading official LLM2VecEncoder on CUDA (dtype={dtype_str})...", flush=True)
    enc = LLM2VecEncoder(
        base_model_name_or_path=LLM2VEC_MNTP_REPO,
        peft_model_name_or_path=LLM2VEC_SUP_REPO,
        dtype=dtype_str,
        llm_dim=4096,
        device="cuda",
    )
    return enc, f"cuda_{dtype_str}"


class KimodoAdapter:
    def __init__(self, variant: str, shared_text_encoder: Any, te_mode_label: str) -> None:
        self.variant = variant
        self.te_mode_label = te_mode_label
        meta = ENGINE_CATALOG[variant]
        self.model_id = meta["model_id"]
        self.license = meta["license"]
        self.kimodo_key = meta["kimodo_key"]
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"

        os.environ["TEXT_ENCODER_MODE"] = "local"
        from kimodo import load_model

        print(f"[Kimodo] Loading diffusion model '{self.kimodo_key}' ({self.model_id}) on {self.device}...", flush=True)
        self.model, self.resolved_name = load_model(
            self.kimodo_key,
            device=self.device,
            eval_mode=True,
            default_family="Kimodo",
            return_resolved_name=True,
            text_encoder=shared_text_encoder,
        )
        self.fps = float(getattr(self.model, "fps", 30.0))
        self.output_skeleton = self.model.output_skeleton
        self.motion_correction_available = has_pkg("motion_correction")
        print(
            f"[Kimodo] Loaded '{self.resolved_name}' | output_skeleton={self.output_skeleton.name} "
            f"| fps={self.fps} | motion_correction={self.motion_correction_available} | te={te_mode_label}",
            flush=True,
        )

    def generate(self, req: Dict[str, Any], job_dir: Path) -> List[Dict[str, Any]]:
        from kimodo.constraints import load_constraints_lst
        from kimodo.exports.motion_io import save_kimodo_npz
        from kimodo.tools import seed_everything

        prompt = str(req.get("prompt", "")).strip()
        duration = float(req.get("duration", 4.0))
        num_variants = int(req.get("num_variants", 4))
        base_seed = int(req.get("seed", 42))
        guidance_scale = req.get("guidance_scale", None)
        prefix = str(req.get("prefix", "motion"))
        extra = req.get("extra") or {}

        # Multi-prompt support: extra={"prompts": [...], "durations": [...], "num_transition_frames": 5}
        if isinstance(extra.get("prompts"), list) and len(extra["prompts"]) > 0:
            texts = [str(p).strip() for p in extra["prompts"]]
            raw_durs = extra.get("durations")
            if isinstance(raw_durs, list) and len(raw_durs) == len(texts):
                durations = [float(d) for d in raw_durs]
            else:
                durations = [duration for _ in texts]
        else:
            texts = [prompt]
            durations = [duration]

        num_frames = [max(10, min(300, int(round(d * self.fps)))) for d in durations]
        num_transition_frames = int(extra.get("num_transition_frames", 5))
        diffusion_steps = int(extra.get("diffusion_steps", 100))
        want_postprocess = bool(extra.get("post_processing", True))
        use_postprocess = want_postprocess and self.motion_correction_available
        if want_postprocess and not self.motion_correction_available:
            print("[Kimodo] motion_correction C++ extension not installed; running with post_processing=False.", flush=True)

        # CFG handling: Kimodo default is separated [2.0, 2.0] (not HY-Motion's 5.0).
        cfg_kwargs: Dict[str, Any] = {}
        if "cfg_type" in extra or "cfg_weight" in extra:
            if "cfg_type" in extra:
                cfg_kwargs["cfg_type"] = extra["cfg_type"]
            if "cfg_weight" in extra:
                cfg_kwargs["cfg_weight"] = extra["cfg_weight"]
        elif guidance_scale is not None:
            gs = float(guidance_scale)
            cfg_kwargs["cfg_type"] = "separated"
            cfg_kwargs["cfg_weight"] = [gs, gs]

        # Optional Kimodo constraints JSON (inline list/dict in extra["constraints"])
        constraint_lst: List[Any] = []
        constraints_obj = extra.get("constraints")
        if constraints_obj is not None:
            tmp_c = job_dir / "_constraints_input.json"
            tmp_c.write_text(json.dumps(constraints_obj, indent=2), encoding="utf-8")
            constraint_lst = load_constraints_lst(str(tmp_c), self.model.skeleton)
            print(f"[Kimodo] Loaded {len(constraint_lst)} constraint set(s).", flush=True)

        bvh_standard_tpose = bool(extra.get("bvh_standard_tpose", True))

        # Generate all variants in a single batched pass (much faster on T4 than sequential loops),
        # seeded deterministically from base_seed.
        seed_everything(base_seed)
        t0 = time.time()
        output = self.model(
            texts,
            num_frames,
            constraint_lst=constraint_lst,
            num_denoising_steps=diffusion_steps,
            num_samples=num_variants,
            multi_prompt=True,
            num_transition_frames=num_transition_frames,
            post_processing=use_postprocess,
            return_numpy=True,
            **cfg_kwargs,
        )
        elapsed_total = round(time.time() - t0, 2)

        posed_all = np.asarray(output["posed_joints"])
        if posed_all.ndim == 3:
            # Unbatched single-sample safety
            output = {
                k: (np.asarray(v)[None, ...] if hasattr(v, "shape") else v)
                for k, v in output.items()
            }
            posed_all = np.asarray(output["posed_joints"])

        n_samples = int(posed_all.shape[0])
        bone_index = dict(self.output_skeleton.bone_index)

        variants: List[Dict[str, Any]] = []
        preview_items: List[Tuple[str, np.ndarray, float, int]] = []
        html_path = job_dir / f"{prefix}_preview.html"

        for idx in range(n_samples):
            cur_seed = base_seed + idx
            stem = f"{prefix}_v{idx + 1:02d}"
            npz_out = job_dir / f"{stem}.npz"
            soma_npz_out = job_dir / f"{stem}_soma77.npz"
            bvh_out = job_dir / f"{stem}.bvh"

            single = {
                k: (v[idx] if hasattr(v, "shape") and len(v.shape) > 0 and v.shape[0] == n_samples else v)
                for k, v in output.items()
            }

            # 1. Save lossless native Kimodo SOMA-77 NPZ
            save_kimodo_npz(str(soma_npz_out), single)

            # 2. Convert to canonical FPSGAME SMPL-H 22 NPZ (direct plug-in for local preview + Blender 60fps polish)
            g_rots = np.asarray(single["global_rot_mats"], dtype=np.float64)
            p_joints = np.asarray(single["posed_joints"], dtype=np.float64)
            r_pos = np.asarray(single["root_positions"], dtype=np.float64)
            poses_52, trans, joints3d_22 = soma77_to_canonical_smplh(g_rots, p_joints, r_pos, bone_index)

            save_kwargs: Dict[str, Any] = {
                "poses": poses_52,
                "trans": trans,
                "joints3d": joints3d_22,
                "fps": np.float32(self.fps),
                "joint_names": np.array(SMPLH_BODY_NAMES, dtype=str),
                "seed": np.int64(cur_seed),
                "prompt": np.array([" | ".join(texts)], dtype=str),
                "source_skeleton": np.array([self.output_skeleton.name], dtype=str),
                "source_engine": np.array([self.variant], dtype=str),
            }
            if "foot_contacts" in single:
                save_kwargs["foot_contacts"] = np.asarray(single["foot_contacts"], dtype=np.float32)
            np.savez_compressed(str(npz_out), **save_kwargs)

            # 3. Export native SOMA-77 BVH (fallback to pure-Python 22-joint BVH if bvhio missing)
            try:
                from kimodo.exports.bvh import save_motion_bvh

                l_rots_t = torch.from_numpy(np.asarray(single["local_rot_mats"], dtype=np.float32)).to(self.device)
                r_pos_t = torch.from_numpy(np.asarray(single["root_positions"], dtype=np.float32)).to(self.device)
                save_motion_bvh(
                    str(bvh_out),
                    l_rots_t,
                    r_pos_t,
                    skeleton=self.output_skeleton,
                    fps=self.fps,
                    standard_tpose=bvh_standard_tpose,
                )
            except Exception as bvh_exc:
                print(f"[Kimodo] Native SOMA BVH export fallback ({bvh_exc}); writing 22-joint BVH.", flush=True)
                export_smplh_to_bvh(poses_52, trans, bvh_out, fps=self.fps, scale=100.0)

            metrics = analyze_motion_metrics(joints3d_22, self.fps)
            preview_items.append((stem, joints3d_22, self.fps, cur_seed))
            files_list = [npz_out.name, soma_npz_out.name, bvh_out.name]

            variants.append(
                {
                    "variant_index": idx + 1,
                    "seed": cur_seed,
                    "elapsed_sec": round(elapsed_total / max(1, n_samples), 2),
                    "npz_filename": npz_out.name,
                    "soma_npz_filename": soma_npz_out.name,
                    "bvh_filename": bvh_out.name,
                    "fbx_filename": None,
                    "html_filename": html_path.name,
                    "files": files_list,
                    "sha256": sha256_file(npz_out),
                    "bytes": npz_out.stat().st_size,
                    "post_processed": use_postprocess,
                    "text_encoder_mode": self.te_mode_label,
                    **metrics,
                }
            )

        write_interactive_html_preview(preview_items, " | ".join(texts), html_path)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        return variants


# ---------------------------------------------------------------------------
# Engine Manager (Shares One LLM2Vec Text Encoder Across Kimodo Variants)
# ---------------------------------------------------------------------------


class EngineManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._load_lock = threading.Lock()
        self._cache: "OrderedDict[str, KimodoAdapter]" = OrderedDict()
        self._shared_te: Optional[Any] = None
        self._shared_te_mode: str = "unloaded"
        self.max_resident = 1

    def loaded_names(self) -> List[str]:
        with self._lock:
            return list(self._cache.keys())

    def text_encoder_mode(self) -> str:
        return self._shared_te_mode

    def _free_vram(self) -> None:
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def unload_all(self) -> List[str]:
        with self._load_lock:
            with self._lock:
                names = list(self._cache.keys())
                self._cache.clear()
                self._shared_te = None
                self._shared_te_mode = "unloaded"
            self._free_vram()
            return names

    def get(self, name: str) -> KimodoAdapter:
        if name not in ENGINE_CATALOG:
            raise ValueError(f"Unknown Kimodo engine: {name}. Available: {list(ENGINE_CATALOG.keys())}")
        with self._lock:
            if name in self._cache:
                self._cache.move_to_end(name)
                return self._cache[name]

        with self._load_lock:
            with self._lock:
                if name in self._cache:
                    self._cache.move_to_end(name)
                    return self._cache[name]
                while len(self._cache) >= self.max_resident:
                    evicted, _ = self._cache.popitem(last=False)
                    print(f"[KimodoManager] Evicting {evicted} (keeping shared text encoder)...", flush=True)
                    self._free_vram()

            t0 = time.time()
            try:
                if self._shared_te is None:
                    self._shared_te, self._shared_te_mode = build_shared_text_encoder()
                inst = KimodoAdapter(name, self._shared_te, self._shared_te_mode)
            except Exception:
                self._free_vram()
                raise
            print(f"[KimodoManager] Loaded '{name}' in {time.time() - t0:.1f}s ({gpu_info()})", flush=True)

            with self._lock:
                self._cache[name] = inst
                self._cache.move_to_end(name)
            return inst


# ---------------------------------------------------------------------------
# Async Job Queue
# ---------------------------------------------------------------------------


class JobRequest(BaseModel):
    engine: str = Field(default="kimodo_soma")
    prompt: str = Field(default="")
    duration: float = Field(default=4.0, ge=0.5, le=30.0)
    num_variants: int = Field(default=4, ge=1, le=8)
    seed: int = Field(default=42)
    guidance_scale: float = Field(default=2.0, ge=0.0, le=15.0)
    prefix: str = Field(default="motion")
    extra: Dict[str, Any] = Field(default_factory=dict)
    mirror_to_drive: bool = Field(default=False)


class JobRunner:
    def __init__(self, engines: EngineManager) -> None:
        self.engines = engines
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._jobs_lock = threading.Lock()
        self._q: "queue.Queue[Tuple[str, Dict[str, Any]]]" = queue.Queue()
        self._worker = threading.Thread(target=self._run_loop, name="kimodo-job-worker", daemon=True)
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
        source: str = "http",
    ) -> Dict[str, Any]:
        jid = job_id or f"kjob_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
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
        self._q.put((jid, req))
        return dict(rec)

    def _save_job_json(self, jid: str) -> None:
        rec = self.get_job(jid)
        if not rec:
            return
        (WORK_DIR / jid / "job.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")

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
            jid, req = self._q.get()
            try:
                self._execute(jid, req)
            except Exception as exc:
                tb = traceback.format_exc()
                print(f"[KimodoJobRunner] Job {jid} failed: {exc}\n{tb}", flush=True)
                with self._jobs_lock:
                    self._jobs[jid]["status"] = "failed"
                    self._jobs[jid]["finished_at"] = utc_now_iso()
                    self._jobs[jid]["error"] = f"{type(exc).__name__}: {exc}\n{tb[-3500:]}"
                self._save_job_json(jid)
                rec = self.get_job(jid)
                if rec and (rec.get("source") == "drive" or req.get("mirror_to_drive")):
                    self._mirror_job_to_drive(jid)
            finally:
                self._q.task_done()

    def _execute(self, jid: str, req: Dict[str, Any]) -> None:
        with self._jobs_lock:
            self._jobs[jid]["status"] = "running"
            self._jobs[jid]["started_at"] = utc_now_iso()
        self._save_job_json(jid)

        job_dir = WORK_DIR / jid
        adapter = self.engines.get(req["engine"])
        variants = adapter.generate(req, job_dir)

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
        "worker": "kimodo",
        "status": "online",
        "updated_at": utc_now_iso(),
        "tunnel_url": read_current_tunnel_url(),
        "gpu": gpu_info(),
        "max_resident_engines": engines.max_resident,
        "text_encoder_mode": engines.text_encoder_mode(),
        "motion_correction_available": has_pkg("motion_correction"),
        "hf_token_present": bool(HF_TOKEN),
        "engines_installed": [k for k in ENGINE_CATALOG if is_engine_installed(k)],
        "engines_loaded": engines.loaded_names(),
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
                    for sub in ("config", "inbox", "outbox", "processed", "failed", "refs"):
                        (DRIVE_BRIDGE_DIR / sub).mkdir(parents=True, exist_ok=True)
                    if now - last_hb >= 20.0:
                        write_drive_session_heartbeat(engines, runner)
                        last_hb = now
                    inbox = DRIVE_BRIDGE_DIR / "inbox"
                    for item in sorted(inbox.glob("*.json")):
                        try:
                            raw = json.loads(item.read_text(encoding="utf-8"))
                            jid = str(raw.get("job_id") or item.stem)
                            req = JobRequest(
                                engine=raw.get("engine", "kimodo_soma"),
                                prompt=raw.get("prompt", ""),
                                duration=float(raw.get("duration", 4.0)),
                                num_variants=int(raw.get("num_variants", 4)),
                                seed=int(raw.get("seed", 42)),
                                guidance_scale=float(raw.get("guidance_scale", 2.0)),
                                prefix=raw.get("prefix", "motion"),
                                extra=raw.get("extra") or {},
                                mirror_to_drive=True,
                            ).model_dump()
                            runner.submit(req, job_id=jid, source="drive")
                            shutil.move(str(item), str(DRIVE_BRIDGE_DIR / "processed" / item.name))
                            print(f"[KimodoDriveWatcher] Picked up Drive job {jid}", flush=True)
                        except Exception as item_err:
                            print(f"[KimodoDriveWatcher] Failed parsing {item.name}: {item_err}", flush=True)
                            try:
                                shutil.move(str(item), str(DRIVE_BRIDGE_DIR / "failed" / item.name))
                            except Exception:
                                pass
            except Exception as err:
                print(f"[KimodoDriveWatcher] Loop warning: {err}", flush=True)
            time.sleep(2.5)

    threading.Thread(target=_loop, name="drive-kimodo-watcher", daemon=True).start()


# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

engines_mgr = EngineManager()
job_runner = JobRunner(engines_mgr)
start_drive_watcher(engines_mgr, job_runner)

app = FastAPI(title="FPSGAME Colab Kimodo Motion Worker", version="1.2.0")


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
    return {"ok": True, "worker": "kimodo", "ts": utc_now_iso()}


@app.get("/v1/health", dependencies=[Depends(require_auth)])
def health() -> Dict[str, Any]:
    return {
        "worker": "kimodo",
        "status": "ok",
        "ts": utc_now_iso(),
        "gpu": gpu_info(),
        "tunnel_url": read_current_tunnel_url(),
        "drive_mounted": DRIVE_BRIDGE_DIR.exists(),
        "max_resident_engines": engines_mgr.max_resident,
        "text_encoder_mode": engines_mgr.text_encoder_mode(),
        "motion_correction_available": has_pkg("motion_correction"),
        "hf_token_present": bool(HF_TOKEN),
        "engines_installed": [k for k in ENGINE_CATALOG if is_engine_installed(k)],
        "engines_loaded": engines_mgr.loaded_names(),
        "queue_size": job_runner.queue_size(),
    }


@app.get("/v1/engines", dependencies=[Depends(require_auth)])
def list_engines() -> Dict[str, Any]:
    loaded = set(engines_mgr.loaded_names())
    out = {}
    for name, meta in ENGINE_CATALOG.items():
        out[name] = {
            **{k: v for k, v in meta.items() if k != "kimodo_key"},
            "installed": is_engine_installed(name),
            "loaded": name in loaded,
        }
    return {"worker": "kimodo", "engines": out}


@app.post("/v1/engines/{engine_name}/load", dependencies=[Depends(require_auth)])
def load_engine(engine_name: str) -> Dict[str, Any]:
    if engine_name not in ENGINE_CATALOG:
        raise HTTPException(status_code=404, detail=f"Unknown engine: {engine_name}")
    try:
        engines_mgr.get(engine_name)
    except Exception as exc:
        tb = traceback.format_exc()
        raise HTTPException(status_code=500, detail=f"{exc}\n{tb[-3500:]}")
    write_drive_session_heartbeat(engines_mgr, job_runner)
    return {
        "loaded": engines_mgr.loaded_names(),
        "text_encoder_mode": engines_mgr.text_encoder_mode(),
        "gpu": gpu_info(),
    }


@app.post("/v1/engines/unload", dependencies=[Depends(require_auth)])
def unload_engines() -> Dict[str, Any]:
    evicted = engines_mgr.unload_all()
    write_drive_session_heartbeat(engines_mgr, job_runner)
    return {"evicted": evicted, "gpu": gpu_info()}


@app.get("/v1/logs", dependencies=[Depends(require_auth)])
def get_logs(lines: int = 80) -> Dict[str, Any]:
    log_path = Path("/content/kimodo_worker_server.log")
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
        raise HTTPException(status_code=400, detail=f"Unknown Kimodo engine: {parsed.engine}")

    rec = job_runner.submit(parsed.model_dump(), source="http")
    return JSONResponse(status_code=202, content=rec)


@app.get("/v1/jobs/{job_id}", dependencies=[Depends(require_auth)])
def get_job(job_id: str) -> Dict[str, Any]:
    rec = job_runner.get_job(job_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return rec


@app.get("/v1/jobs/{job_id}/files/{filename}", dependencies=[Depends(require_auth)])
def download_job_file(job_id: str, filename: str) -> FileResponse:
    safe_name = Path(filename).name
    target = WORK_DIR / job_id / safe_name
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {safe_name}")
    return FileResponse(str(target), filename=safe_name)
