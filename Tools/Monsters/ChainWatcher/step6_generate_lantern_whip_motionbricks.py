"""Step 6: Generate 4 Commercial-Clean 「甩灯笼攻击 (Lantern Whip Sweep)」 Attack Candidates
for ChainWatcher using Local NVIDIA MotionBricks v0.2.0 (SOMA FP16 TensorRT on RTX 3080 Ti).

Commercial License Guarantee:
  - Uses NVIDIA MotionBricks SOMA model (NVIDIA Open Model Agreement, commercial OK).
  - ZERO evaluation-only NVIDIA demo BVH files are loaded!
  - Starting & ending context poses come directly from our own commercial `cw_idle_v03.npz`,
    and intermediate attack key poses are authored via exact world-space anatomical limb aiming
    in SOMA Y-up (+Z forward, +X left) space so windup, centrifugal horizontal whip sweep,
    and heavy follow-through match a 290cm giant slinging 6 chained iron lanterns.

Outputs (WORKFLOW.md §4.1):
  - Raw .npz / .bvh / provenance.json:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/MotionBricks_LanternWhip_20261216/
  - Multi-variant preview contact sheet & GIF:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/MotionBricks_LanternWhip_20261216/
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

MOTIONBRICKS_ROOT = Path(os.environ.get("MOTIONBRICKS_ROOT", r"E:\Tools\motionbricks"))
PIPELINE_DIR      = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
for p in (str(MOTIONBRICKS_ROOT), str(PIPELINE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

# Always run from MOTIONBRICKS_ROOT so TensorRT reuses E:\Tools\motionbricks\.trt-cache instantly!
os.chdir(str(MOTIONBRICKS_ROOT))

import warp as wp
if os.environ.get("WARP_CACHE_DIR"):
    wp.config.kernel_cache_dir = os.environ["WARP_CACHE_DIR"]

from motionbricks.inference.builder import TensorRTBuildOptions
from motionbricks.io.usd import load_skeleton_from_usd
from motionbricks.io.utils import SOMA_SKELETON_PRIM_PATH, get_asset_file
from motionbricks.model.config import MotionBricksInferenceConfig
from motionbricks.model.contract import MODEL_POSES_PER_TOKEN, MODEL_SAMPLE_RATE
from motionbricks.model.soma.contract import SOMA_N1_FP16_ONNX_PATH
from motionbricks.model.soma.engine import MotionBricksSOMAEngine

import motionbricks_bridge as mb

IDLE_SRC_NPZ = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\ColabMotion_20261216\01_idle\Candidates\cw_idle_v03.npz")
OUT_SRC_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\MotionBricks_LanternWhip_20261216")
OUT_CAND_DIR = OUT_SRC_DIR / "Candidates"
OUT_REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\MotionBricks_LanternWhip_20261216")


# ==============================================================================
# Exact World-Space Rotation & Anatomical Limb Aiming Helpers (SOMA Y-up, +Z fwd, +X left)
# ==============================================================================
def rx(deg: float) -> np.ndarray:
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float64)


def ry(deg: float) -> np.ndarray:
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float64)


def rz(deg: float) -> np.ndarray:
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float64)


def euler_yxz(yaw_y: float = 0.0, pitch_x: float = 0.0, roll_z: float = 0.0) -> np.ndarray:
    return ry(yaw_y) @ rx(pitch_x) @ rz(roll_z)


def norm3(v) -> np.ndarray:
    a = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(a))
    return a / max(n, 1e-12)


def aim_right_arm_world(aim_dir, bend_pole=(0.0, 0.0, 1.0)) -> np.ndarray:
    """Exact world rotation matrix for RightArm / RightForeArm (T-pose rest along -X, elbow bends toward +Z)."""
    u = norm3(aim_dir)
    x_ax = -u
    pole = np.asarray(bend_pole, dtype=np.float64)
    z_ax = pole - x_ax * float(np.dot(pole, x_ax))
    if np.linalg.norm(z_ax) < 1e-4:
        alt = np.array([0.0, 1.0, 0.0])
        z_ax = alt - x_ax * float(np.dot(alt, x_ax))
    z_ax = norm3(z_ax)
    y_ax = norm3(np.cross(z_ax, x_ax))
    z_ax = norm3(np.cross(x_ax, y_ax))
    return np.column_stack([x_ax, y_ax, z_ax])


def aim_left_arm_world(aim_dir, bend_pole=(0.0, 0.0, 1.0)) -> np.ndarray:
    """Exact world rotation matrix for LeftArm / LeftForeArm (T-pose rest along +X, elbow bends toward +Z)."""
    u = norm3(aim_dir)
    x_ax = u
    pole = np.asarray(bend_pole, dtype=np.float64)
    z_ax = pole - x_ax * float(np.dot(pole, x_ax))
    if np.linalg.norm(z_ax) < 1e-4:
        alt = np.array([0.0, 1.0, 0.0])
        z_ax = alt - x_ax * float(np.dot(alt, x_ax))
    z_ax = norm3(z_ax)
    y_ax = norm3(np.cross(z_ax, x_ax))
    z_ax = norm3(np.cross(x_ax, y_ax))
    return np.column_stack([x_ax, y_ax, z_ax])


def aim_leg_world(aim_dir, knee_pole=(0.0, 0.0, 1.0)) -> np.ndarray:
    """Exact world rotation matrix for Leg / Shin (T-pose rest along -Y, knee faces +Z)."""
    u = norm3(aim_dir)
    y_ax = -u
    pole = np.asarray(knee_pole, dtype=np.float64)
    z_ax = pole - y_ax * float(np.dot(pole, y_ax))
    if np.linalg.norm(z_ax) < 1e-4:
        alt = np.array([0.0, 0.0, 1.0])
        z_ax = alt - y_ax * float(np.dot(alt, y_ax))
    z_ax = norm3(z_ax)
    x_ax = norm3(np.cross(y_ax, z_ax))
    z_ax = norm3(np.cross(x_ax, y_ax))
    return np.column_stack([x_ax, y_ax, z_ax])


def rotmat_to_quat_xyzw(R: np.ndarray) -> np.ndarray:
    R = np.asarray(R, dtype=np.float64)
    shape = R.shape[:-2]
    M = R.reshape(-1, 3, 3)
    q = np.zeros((M.shape[0], 4), dtype=np.float64)
    for i in range(M.shape[0]):
        m = M[i]
        tr = m[0, 0] + m[1, 1] + m[2, 2]
        if tr > 0.0:
            s = math.sqrt(tr + 1.0) * 2.0
            q[i] = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = math.sqrt(max(1e-12, 1.0 + m[0, 0] - m[1, 1] - m[2, 2])) * 2.0
            q[i] = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
        elif m[1, 1] > m[2, 2]:
            s = math.sqrt(max(1e-12, 1.0 + m[1, 1] - m[0, 0] - m[2, 2])) * 2.0
            q[i] = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
        else:
            s = math.sqrt(max(1e-12, 1.0 + m[2, 2] - m[0, 0] - m[1, 1])) * 2.0
            q[i] = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
    q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
    return q.reshape(*shape, 4).astype(np.float32)


class SOMAPoseBuilder:
    """Exact inverse converter: Standard T-Pose world/local rotations -> MotionBricks SOMA-77 wp.transform pose."""

    def __init__(self, skel: Any):
        self.skel = skel
        self.parents = skel._np_parent_indices
        self.J = len(self.parents)
        self.names = [skel.joint_name(i) for i in range(self.J)]
        self.name_to_idx = {n: i for i, n in enumerate(self.names)}

        ref_local = skel.reference_local_transforms.numpy()  # (77, 7)
        self.P_ref_loc = ref_local[:, :3].astype(np.float64)
        self.R_ref_loc = mb.quat_xyzw_to_rotmat(ref_local[:, 3:7])
        self.R_ref_world = np.zeros((self.J, 3, 3), dtype=np.float64)
        self.P_ref_world = np.zeros((self.J, 3), dtype=np.float64)
        for j in range(self.J):
            p = int(self.parents[j])
            if p < 0:
                self.R_ref_world[j] = self.R_ref_loc[j]
                self.P_ref_world[j] = self.P_ref_loc[j]
            else:
                self.R_ref_world[j] = self.R_ref_world[p] @ self.R_ref_loc[j]
                self.P_ref_world[j] = self.P_ref_world[p] + self.R_ref_world[p] @ self.P_ref_loc[j]

        foot_idxs = [self.name_to_idx[n] for n in ("LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase")]
        self.rest_sole_y = float(min(self.P_ref_world[i, 1] for i in foot_idxs))
        self.foot_idxs = foot_idxs

    def finalize_from_std_world(
        self,
        R_std_world: np.ndarray,
        root_xz: Tuple[float, float] = (0.0, 0.0),
        extra_y: float = 0.0,
    ) -> np.ndarray:
        R_world = np.einsum("nij,njk->nik", R_std_world, self.R_ref_world)
        R_soma_loc = np.zeros_like(R_world)
        P_world = np.zeros((self.J, 3), dtype=np.float64)
        for j in range(self.J):
            p = int(self.parents[j])
            if p < 0:
                R_soma_loc[j] = R_world[j]
                P_world[j] = np.array([root_xz[0], self.P_ref_loc[0, 1], root_xz[1]], dtype=np.float64)
            else:
                R_soma_loc[j] = R_world[p].T @ R_world[j]
                P_world[j] = P_world[p] + R_world[p] @ self.P_ref_loc[j]

        cur_sole_y = float(min(P_world[i, 1] for i in self.foot_idxs))
        dy = (self.rest_sole_y - cur_sole_y) + extra_y

        out = np.zeros((self.J, 7), dtype=np.float32)
        out[:, :3] = self.P_ref_loc.astype(np.float32)
        out[0, 0] = float(root_xz[0])
        out[0, 1] = float(self.P_ref_loc[0, 1] + dy)
        out[0, 2] = float(root_xz[1])
        out[:, 3:7] = rotmat_to_quat_xyzw(R_soma_loc)
        return out

    def build_from_world_targets(
        self,
        world_rots: Dict[str, np.ndarray],
        root_xz: Tuple[float, float] = (0.0, 0.0),
        extra_y: float = 0.0,
    ) -> np.ndarray:
        """Any unspecified child bone inherits its parent's world rotation cleanly (zero accidental twist!)."""
        R_std_world = np.zeros((self.J, 3, 3), dtype=np.float64)
        for j in range(self.J):
            name = self.names[j]
            p = int(self.parents[j])
            if name in world_rots:
                R_std_world[j] = world_rots[name]
            elif p < 0:
                R_std_world[j] = np.eye(3, dtype=np.float64)
            else:
                R_std_world[j] = R_std_world[p]
        return self.finalize_from_std_world(R_std_world, root_xz=root_xz, extra_y=extra_y)

    def load_idle_context_from_npz(self, npz_path: Path) -> np.ndarray:
        """Convert our own commercial cw_idle_v03.npz (frames 0..3, auto-aligned to +Z fwd) -> SOMA-77 (4, 77, 7)."""
        d = np.load(str(npz_path), allow_pickle=True)
        poses = np.asarray(d["poses"], dtype=np.float64)
        if poses.ndim == 2:
            poses = poses.reshape(poses.shape[0], -1, 3)
        poses = poses[:4, :22, :]
        Rl = mb.axis_angle_to_rotmat(poses)

        Rg = np.zeros_like(Rl)
        for j in range(22):
            p = mb.SMPLH_BODY_PARENTS[j]
            Rg[:, j] = Rl[:, j] if p < 0 else (Rg[:, p] @ Rl[:, j])
        fwd0 = Rg[0, 0] @ np.array([0.0, 0.0, 1.0])
        yaw0 = math.atan2(fwd0[0], fwd0[2])
        R_align = ry(-math.degrees(yaw0))
        Rg = np.einsum("ij,tnjk->tnik", R_align, Rg)

        out_4 = np.zeros((4, self.J, 7), dtype=np.float32)
        for t in range(4):
            world_map: Dict[str, np.ndarray] = {}
            for j in range(22):
                world_map[mb.SOMA77_FOR_SMPLH_22[j]] = Rg[t, j]
            out_4[t] = self.build_from_world_targets(world_map, root_xz=(0.0, 0.0))
        return out_4


def build_world_combat_pose(builder: SOMAPoseBuilder, spec: Dict[str, Any]) -> np.ndarray:
    """Build an anatomically rock-solid world-space combat pose for a heavy hunched 290cm lantern giant."""
    w: Dict[str, np.ndarray] = {}
    hy, hp, hr = spec["hips_ypr"]
    cy, cp, cr = spec["chest_ypr"]
    head_y, head_p, head_r = spec.get("head_ypr", (0.0, 4.0, 0.0))

    w["Hips"]   = euler_yxz(hy, hp, hr)
    w["Spine1"] = euler_yxz(hy + (cy - hy) * 0.35, hp + (cp - hp) * 0.35, hr + (cr - hr) * 0.35)
    w["Spine2"] = euler_yxz(hy + (cy - hy) * 0.70, hp + (cp - hp) * 0.70, hr + (cr - hr) * 0.70)
    w["Chest"]  = euler_yxz(cy, cp, cr)
    w["Neck1"]  = euler_yxz(cy + (head_y - cy) * 0.45, cp + (head_p - cp) * 0.45, 0.0)
    w["Neck2"]  = euler_yxz(cy + (head_y - cy) * 0.80, cp + (head_p - cp) * 0.80, 0.0)
    w["Head"]   = euler_yxz(head_y, head_p, head_r)

    # Shoulders follow chest smoothly
    w["RightShoulder"] = euler_yxz(cy + spec.get("r_sh_yaw", 0.0), cp * 0.5, spec.get("r_sh_roll", 0.0))
    w["LeftShoulder"]  = euler_yxz(cy + spec.get("l_sh_yaw", 0.0), cp * 0.5, spec.get("l_sh_roll", 0.0))

    # Exact world-space arm aiming (zero pitch-stacking or sky-pointing bugs!)
    r_pole = spec.get("r_pole", (0.2, 0.3, 1.0))
    l_pole = spec.get("l_pole", (-0.2, 0.3, 1.0))
    w["RightArm"]     = aim_right_arm_world(spec["r_upper"], r_pole)
    w["RightForeArm"] = aim_right_arm_world(spec["r_lower"], r_pole)
    w["RightHand"]    = w["RightForeArm"]
    w["LeftArm"]      = aim_left_arm_world(spec["l_upper"], l_pole)
    w["LeftForeArm"]  = aim_left_arm_world(spec["l_lower"], l_pole)
    w["LeftHand"]     = w["LeftForeArm"]

    # Grounded wide-stance predator legs (feet always flat & pointing cleanly forward!)
    l_knee = spec.get("l_knee_pole", (0.25, 0.0, 1.0))
    r_knee = spec.get("r_knee_pole", (-0.25, 0.0, 1.0))
    w["LeftLeg"]      = aim_leg_world(spec["l_thigh"], l_knee)
    w["LeftShin"]     = aim_leg_world(spec["l_shin"],  l_knee)
    w["LeftFoot"]     = euler_yxz(spec.get("l_foot_yaw", 10.0), 0.0, 0.0)
    w["LeftToeBase"]  = w["LeftFoot"]
    w["RightLeg"]     = aim_leg_world(spec["r_thigh"], r_knee)
    w["RightShin"]    = aim_leg_world(spec["r_shin"],  r_knee)
    w["RightFoot"]    = euler_yxz(spec.get("r_foot_yaw", -12.0), 0.0, 0.0)
    w["RightToeBase"] = w["RightFoot"]

    return builder.build_from_world_targets(
        w,
        root_xz=tuple(spec.get("root_xz", (0.0, 0.0))),
        extra_y=float(spec.get("extra_y", 0.0)),
    )


# ==============================================================================
# 4 Stylized World-Space Lantern Whip Attack Variants (100% Commercial!)
# ==============================================================================
def get_whip_variants() -> List[Dict[str, Any]]:
    # Remember SOMA world axes: +X = Character LEFT, -X = Character RIGHT, +Y = UP, +Z = FORWARD
    return [
        {
            "name": "cw_atk_lantern_whip_v01",
            "title": "v01 宽幅水平离心横甩（深蹲右外满蓄→跨步180°平甩→左外展惯性收势）",
            "stages": [
                {
                    "label": "windup",
                    "tokens": (8,),
                    "root_xz": (-0.12, -0.12),
                    "hips_ypr":  (-38, 22, -6),
                    "chest_ypr": (-62, 34, -8),
                    "head_ypr":  (-4, 10, 4),
                    # Heavy lantern arm pulled WIDE OUT TO RIGHT-BACK FLANK (unmistakable silhouette!)
                    "r_upper": (-0.90, -0.26, -0.35),
                    "r_lower": (-0.86, -0.28, -0.42),
                    "r_pole":  (0.1, -0.2, 1.0),
                    # Left claw arm braces low forward-left
                    "l_upper": (0.44, -0.46, 0.77),
                    "l_lower": (0.14, -0.28, 0.95),
                    "l_pole":  (-0.3, 0.2, 1.0),
                    # Deep crouched wide brute stance (matches cw_idle_v03 heavy mass!)
                    "l_thigh": (0.28, -0.68, 0.68),
                    "l_shin":  (0.16, -0.96, 0.22),
                    "r_thigh": (-0.36, -0.74, -0.56),
                    "r_shin":  (-0.24, -0.90, -0.36),
                    "l_foot_yaw": 14.0,
                    "r_foot_yaw": -28.0,
                },
                {
                    "label": "strike_mid",
                    "tokens": (6,),
                    "root_xz": (0.04, 0.34),
                    "hips_ypr":  (26, 24, 5),
                    "chest_ypr": (44, 36, 7),
                    "head_ypr":  (4, 10, -4),
                    # EXPLOSIVE FULL-EXTENSION HORIZONTAL WHIP DEAD FRONT!
                    "r_upper": (0.14, -0.14, 0.98),
                    "r_lower": (0.22, -0.12, 0.97),
                    "r_pole":  (0.6, 0.4, 0.3),
                    # Left arm rips hard back-left for brutal shoulder torque
                    "l_upper": (0.76, -0.40, -0.51),
                    "l_lower": (0.58, -0.34, -0.74),
                    "l_pole":  (0.2, 0.3, -0.8),
                    # Deep planted front-left lunge, trailing back-right drive!
                    "l_thigh": (0.24, -0.62, 0.75),
                    "l_shin":  (0.14, -0.98, 0.14),
                    "r_thigh": (-0.32, -0.72, -0.62),
                    "r_shin":  (-0.22, -0.74, -0.64),
                    "l_foot_yaw": 10.0,
                    "r_foot_yaw": -16.0,
                },
                {
                    "label": "follow_through",
                    "tokens": (6,),
                    "root_xz": (0.08, 0.38),
                    "hips_ypr":  (52, 22, 6),
                    "chest_ypr": (78, 32, 7),
                    "head_ypr":  (12, 10, -4),
                    # Chest twisted +78 deg left so right arm extends LONG & WIDE out to far-left!
                    "r_upper": (0.92, -0.14, 0.36),
                    "r_lower": (0.96, -0.12, 0.24),
                    "r_pole":  (0.1, 0.7, -0.7),
                    "l_upper": (0.58, -0.50, -0.64),
                    "l_lower": (0.42, -0.40, -0.81),
                    "l_pole":  (0.2, 0.2, -0.8),
                    "l_thigh": (0.26, -0.66, 0.70),
                    "l_shin":  (0.16, -0.98, 0.12),
                    "r_thigh": (-0.34, -0.74, -0.58),
                    "r_shin":  (-0.24, -0.80, -0.55),
                    "l_foot_yaw": 18.0,
                    "r_foot_yaw": -6.0,
                },
                {"label": "recover", "tokens": (7,), "to_idle": True},
            ],
        },
        {
            "name": "cw_atk_lantern_whip_v02",
            "title": "v02 低位压身斜上挑甩（右低拖拽→跨步斜上45°爆发挑扫→收势）",
            "stages": [
                {
                    "label": "windup",
                    "tokens": (8,),
                    "root_xz": (-0.14, -0.10),
                    "hips_ypr":  (-40, 28, -8),
                    "chest_ypr": (-64, 40, -10),
                    "head_ypr":  (-4, 12, 4),
                    "r_upper": (-0.82, -0.48, -0.30),
                    "r_lower": (-0.78, -0.48, -0.40),
                    "r_pole":  (0.1, -0.2, 1.0),
                    "l_upper": (0.42, -0.52, 0.74),
                    "l_lower": (0.14, -0.34, 0.93),
                    "l_thigh": (0.28, -0.62, 0.73),
                    "l_shin":  (0.16, -0.95, 0.24),
                    "r_thigh": (-0.36, -0.68, -0.64),
                    "r_shin":  (-0.24, -0.86, -0.44),
                },
                {
                    "label": "strike_mid",
                    "tokens": (6,),
                    "root_xz": (0.04, 0.34),
                    "hips_ypr":  (28, 16, 5),
                    "chest_ypr": (46, 24, 6),
                    "head_ypr":  (4, 4, -4),
                    "r_upper": (0.22, 0.16, 0.96),
                    "r_lower": (0.28, 0.24, 0.93),
                    "r_pole":  (0.5, 0.4, 0.4),
                    "l_upper": (0.76, -0.44, -0.48),
                    "l_lower": (0.58, -0.40, -0.71),
                    "l_thigh": (0.24, -0.68, 0.69),
                    "l_shin":  (0.14, -0.98, 0.14),
                    "r_thigh": (-0.32, -0.76, -0.56),
                    "r_shin":  (-0.22, -0.78, -0.59),
                },
                {
                    "label": "follow_through",
                    "tokens": (6,),
                    "root_xz": (0.08, 0.38),
                    "hips_ypr":  (54, 14, 6),
                    "chest_ypr": (78, 22, 6),
                    "head_ypr":  (12, 4, -4),
                    "r_upper": (0.86, 0.34, 0.38),
                    "r_lower": (0.90, 0.36, 0.24),
                    "r_pole":  (0.1, 0.7, -0.6),
                    "l_upper": (0.58, -0.52, -0.62),
                    "l_lower": (0.42, -0.42, -0.80),
                    "l_thigh": (0.26, -0.68, 0.68),
                    "l_shin":  (0.16, -0.98, 0.12),
                    "r_thigh": (-0.34, -0.76, -0.55),
                    "r_shin":  (-0.24, -0.80, -0.55),
                },
                {"label": "recover", "tokens": (7,), "to_idle": True},
            ],
        },
        {
            "name": "cw_atk_lantern_whip_v03",
            "title": "v03 右外高扬斜劈重甩（右外扬蓄势→斜下重鞭劈扫→收势）",
            "stages": [
                {
                    "label": "windup",
                    "tokens": (8,),
                    "root_xz": (-0.12, -0.14),
                    "hips_ypr":  (-34, 14, -8),
                    "chest_ypr": (-58, 22, -12),
                    "head_ypr":  (-4, 6, 4),
                    "r_upper": (-0.88, 0.28, -0.38),
                    "r_lower": (-0.84, 0.16, -0.52),
                    "r_pole":  (0.1, 0.3, 0.9),
                    "l_upper": (0.44, -0.40, 0.80),
                    "l_lower": (0.16, -0.24, 0.96),
                    "l_thigh": (0.28, -0.70, 0.66),
                    "l_shin":  (0.16, -0.96, 0.22),
                    "r_thigh": (-0.34, -0.76, -0.55),
                    "r_shin":  (-0.22, -0.90, -0.37),
                },
                {
                    "label": "strike_mid",
                    "tokens": (6,),
                    "root_xz": (0.04, 0.36),
                    "hips_ypr":  (26, 28, 5),
                    "chest_ypr": (44, 40, 7),
                    "head_ypr":  (4, 12, -4),
                    "r_upper": (0.18, -0.32, 0.93),
                    "r_lower": (0.24, -0.34, 0.91),
                    "r_pole":  (0.5, 0.4, 0.3),
                    "l_upper": (0.76, -0.36, -0.54),
                    "l_lower": (0.58, -0.32, -0.75),
                    "l_thigh": (0.24, -0.60, 0.76),
                    "l_shin":  (0.14, -0.97, 0.16),
                    "r_thigh": (-0.32, -0.70, -0.64),
                    "r_shin":  (-0.22, -0.72, -0.66),
                },
                {
                    "label": "follow_through",
                    "tokens": (6,),
                    "root_xz": (0.08, 0.40),
                    "hips_ypr":  (50, 26, 6),
                    "chest_ypr": (74, 36, 7),
                    "head_ypr":  (12, 12, -4),
                    "r_upper": (0.88, -0.36, 0.30),
                    "r_lower": (0.92, -0.34, 0.18),
                    "r_pole":  (0.1, 0.7, -0.7),
                    "l_upper": (0.58, -0.46, -0.67),
                    "l_lower": (0.42, -0.36, -0.83),
                    "l_thigh": (0.26, -0.64, 0.72),
                    "l_shin":  (0.16, -0.97, 0.14),
                    "r_thigh": (-0.34, -0.72, -0.60),
                    "r_shin":  (-0.24, -0.78, -0.58),
                },
                {"label": "recover", "tokens": (7,), "to_idle": True},
            ],
        },
        {
            "name": "cw_atk_lantern_whip_v04",
            "title": "v04 猛踏深蹲极限满弓狂甩（超宽右蓄→前冲195°满展横鞭→重锤滞停）",
            "stages": [
                {
                    "label": "windup",
                    "tokens": (8,),
                    "root_xz": (-0.16, -0.16),
                    "hips_ypr":  (-46, 24, -7),
                    "chest_ypr": (-72, 36, -9),
                    "head_ypr":  (-6, 10, 5),
                    "r_upper": (-0.94, -0.22, -0.26),
                    "r_lower": (-0.90, -0.24, -0.36),
                    "r_pole":  (0.1, -0.2, 1.0),
                    "l_upper": (0.40, -0.42, 0.82),
                    "l_lower": (0.12, -0.26, 0.96),
                    "l_thigh": (0.30, -0.64, 0.71),
                    "l_shin":  (0.16, -0.95, 0.24),
                    "r_thigh": (-0.38, -0.72, -0.58),
                    "r_shin":  (-0.24, -0.88, -0.40),
                },
                {
                    "label": "strike_mid",
                    "tokens": (6,),
                    "root_xz": (0.06, 0.44),
                    "hips_ypr":  (32, 26, 6),
                    "chest_ypr": (52, 38, 7),
                    "head_ypr":  (4, 10, -4),
                    "r_upper": (0.28, -0.10, 0.95),
                    "r_lower": (0.34, -0.08, 0.94),
                    "r_pole":  (0.5, 0.5, 0.3),
                    "l_upper": (0.70, -0.38, -0.60),
                    "l_lower": (0.52, -0.32, -0.79),
                    "l_thigh": (0.26, -0.58, 0.77),
                    "l_shin":  (0.14, -0.97, 0.16),
                    "r_thigh": (-0.34, -0.68, -0.65),
                    "r_shin":  (-0.22, -0.70, -0.68),
                },
                {
                    "label": "follow_through",
                    "tokens": (6,),
                    "root_xz": (0.10, 0.48),
                    "hips_ypr":  (58, 24, 7),
                    "chest_ypr": (84, 34, 7),
                    "head_ypr":  (14, 10, -4),
                    "r_upper": (0.95, -0.10, 0.30),
                    "r_lower": (0.98, -0.08, 0.18),
                    "r_pole":  (0.1, 0.7, -0.7),
                    "l_upper": (0.52, -0.48, -0.70),
                    "l_lower": (0.38, -0.38, -0.84),
                    "l_thigh": (0.28, -0.62, 0.73),
                    "l_shin":  (0.16, -0.98, 0.14),
                    "r_thigh": (-0.36, -0.72, -0.60),
                    "r_shin":  (-0.24, -0.78, -0.58),
                },
                {"label": "recover", "tokens": (7,), "to_idle": True},
            ],
        },
    ]


def render_preview_sheet_and_gif(variant_records: List[Dict[str, Any]], out_dir: Path) -> Tuple[Path, Path]:
    from PIL import Image, ImageDraw, ImageFont

    out_dir.mkdir(parents=True, exist_ok=True)
    EDGES = [
        (0, 1), (1, 4), (4, 7), (7, 10),
        (0, 2), (2, 5), (5, 8), (8, 11),
        (0, 3), (3, 6), (6, 9), (9, 12), (12, 15),
        (9, 13), (13, 16), (16, 18), (18, 20),
        (9, 14), (14, 17), (17, 19), (19, 21),
    ]
    R_JOINTS = {2, 5, 8, 11, 14, 17, 19, 21}
    L_JOINTS = {1, 4, 7, 10, 13, 16, 18, 20}

    def project(pts3: np.ndarray, w: int, h: int, cx_ref: float, cz_ref: float) -> np.ndarray:
        az = math.radians(22.0)
        el = math.radians(14.0)
        ca, sa = math.cos(az), math.sin(az)
        ce, se = math.cos(el), math.sin(el)
        x = pts3[:, 0] - cx_ref
        y = pts3[:, 1] - 0.85
        z = pts3[:, 2] - cz_ref
        xr = x * ca + z * sa
        zr = -x * sa + z * ca
        yr = y * ce - zr * se
        scale = min(w, h) * 0.42
        u = w * 0.5 + xr * scale
        v = h * 0.56 - yr * scale
        return np.stack([u, v], axis=-1)

    def draw_frame(draw, j3: np.ndarray, fc: np.ndarray, x0: int, y0: int, tw: int, th: int, cx_ref: float, cz_ref: float, label: str, font):
        draw.rectangle((x0, y0, x0 + tw - 1, y0 + th - 1), fill=(20, 24, 30), outline=(44, 52, 62))
        gpts = np.array([[-0.6, 0, 0], [0.6, 0, 0], [0, 0, -0.6], [0, 0, 0.8]], dtype=np.float64)
        gp2 = project(gpts, tw, th, 0.0, 0.0)
        draw.line((x0 + gp2[0, 0], y0 + gp2[0, 1], x0 + gp2[1, 0], y0 + gp2[1, 1]), fill=(55, 65, 76), width=1)
        draw.line((x0 + gp2[2, 0], y0 + gp2[2, 1], x0 + gp2[3, 0], y0 + gp2[3, 1]), fill=(70, 95, 115), width=2)

        p2 = project(j3, tw, th, cx_ref, cz_ref)
        for a, b in EDGES:
            col = (245, 152, 66) if (b in R_JOINTS) else ((96, 185, 255) if (b in L_JOINTS) else (235, 240, 246))
            w_l = 4 if (a, b) in ((14, 17), (17, 19), (19, 21)) else 3
            draw.line((x0 + p2[a, 0], y0 + p2[a, 1], x0 + p2[b, 0], y0 + p2[b, 1]), fill=col, width=w_l)
        for idx in range(len(p2)):
            px, py = x0 + p2[idx, 0], y0 + p2[idx, 1]
            r = 5 if idx == 21 else 3
            c = (80, 245, 255) if idx == 21 else (255, 255, 255)
            draw.ellipse((px - r, py - r, px + r, py + r), fill=c)
        for ci, ji in enumerate((7, 10, 8, 11)):
            if fc is not None and fc[ci] > 0.5:
                px, py = x0 + p2[ji, 0], y0 + p2[ji, 1]
                draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(72, 235, 128))
        draw.text((x0 + 6, y0 + 5), label, fill=(210, 224, 236), font=font)

    try:
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 16)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 13)
    except Exception:
        font_b = font_s = ImageFont.load_default()

    tw, th = 260, 260
    ncols = 6
    nrows = len(variant_records)
    W = ncols * tw + 12
    H = nrows * (th + 26) + 38
    sheet = Image.new("RGB", (W, H), (14, 17, 22))
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 8), "NVIDIA MotionBricks v0.2.0 (SOMA FP16) - ChainWatcher Lantern Whip V2 (Orange=Right Arm, Cyan=Fist, Green=Contact)", fill=(235, 244, 252), font=font_b)

    for r_idx, rec in enumerate(variant_records):
        j3_all = rec["joints3d"]
        fc_all = rec["foot_contacts"]
        T = len(j3_all)
        fps = rec["fps"]
        y_hdr = 34 + r_idx * (th + 26)
        draw.text((8, y_hdr + 3), f"{rec['title']}  ({T}f / {(T-1)/fps:.2f}s · {sum(rec['gen_ms']):.1f}ms TRT)", fill=(120, 215, 255), font=font_s)
        y_row = y_hdr + 22
        cx_ref = float(np.mean(j3_all[:, 0, 0]))
        cz_ref = float(np.mean(j3_all[:, 0, 2]))
        # Sample exact key narrative beats: Idle, Windup Peak (0.30), Sweep-In (0.44), Peak Front Whip (0.54), Follow-Through (0.72), Recover (0.96)
        for c_idx, fr in enumerate((0.0, 0.30, 0.44, 0.54, 0.72, 0.96)):
            fi = min(T - 1, int(round(fr * (T - 1))))
            draw_frame(draw, j3_all[fi], fc_all[fi], 6 + c_idx * tw, y_row, tw, th, cx_ref, cz_ref, f"{fi/fps:.2f}s", font_s)

    sheet_path = out_dir / "PREVIEW_cw_atk_lantern_whip_sheet.png"
    sheet.save(str(sheet_path))

    gw, gh = 260, 260
    max_T = max(len(r["joints3d"]) for r in variant_records)
    gif_frames = []
    for f_step in range(0, max_T, 2):
        im = Image.new("RGB", (gw * 2, gh * 2 + 24), (14, 17, 22))
        gd = ImageDraw.Draw(im)
        gd.text((8, 4), f"MotionBricks FP16 Lantern Whip V2 (t={f_step/30.0:.2f}s)", fill=(230, 242, 252), font=font_s)
        for idx, rec in enumerate(variant_records[:4]):
            j3_all = rec["joints3d"]; fc_all = rec["foot_contacts"]
            fi = min(len(j3_all) - 1, f_step)
            cx_ref = float(np.mean(j3_all[:, 0, 0]))
            cz_ref = float(np.mean(j3_all[:, 0, 2]))
            gx = (idx % 2) * gw
            gy = 24 + (idx // 2) * gh
            draw_frame(gd, j3_all[fi], fc_all[fi], gx, gy, gw, gh, cx_ref, cz_ref, rec["name"].replace("cw_atk_lantern_whip_", ""), font_s)
        gif_frames.append(im)
    gif_path = out_dir / "PREVIEW_cw_atk_lantern_whip.gif"
    gif_frames[0].save(str(gif_path), save_all=True, append_images=gif_frames[1:], duration=66, loop=0)
    return sheet_path, gif_path


def main() -> None:
    OUT_CAND_DIR.mkdir(parents=True, exist_ok=True)
    OUT_REV_DIR.mkdir(parents=True, exist_ok=True)

    wp.init()
    wp.set_device("cuda:0")
    skel = load_skeleton_from_usd(
        get_asset_file("human", "soma_base_skel_minimal_no_root.usd"),
        SOMA_SKELETON_PRIM_PATH,
    )
    builder = SOMAPoseBuilder(skel)
    idle_ctx_np = builder.load_idle_context_from_npz(IDLE_SRC_NPZ)

    opts = TensorRTBuildOptions(enable_fp16=True)
    variants = get_whip_variants()
    variant_records = []
    provenance_items = []

    with MotionBricksSOMAEngine(SOMA_N1_FP16_ONNX_PATH, build_options=opts) as engine, wp.ScopedStream(engine.stream):
        context = engine.create_input(skel)
        target = engine.create_input(skel)
        output = engine.create_output(skel)

        for v_idx, vspec in enumerate(variants, start=1):
            all_poses: List[np.ndarray] = []
            all_fc: List[np.ndarray] = []
            gen_ms: List[float] = []
            stage_frames: List[Dict[str, Any]] = []

            ctx_np = idle_ctx_np.copy()
            for s_idx, stage in enumerate(vspec["stages"]):
                if stage.get("to_idle"):
                    tgt_np = idle_ctx_np[0:1].copy()
                else:
                    tgt_np = build_world_combat_pose(builder, stage)[None, :, :]

                ctx_wp = wp.array(ctx_np, dtype=wp.transform, device="cuda:0")
                tgt_wp = wp.array(tgt_np, dtype=wp.transform, device="cuda:0")
                context.update_from_poses(ctx_wp, stream=engine.stream)
                target.update_from_poses(tgt_wp, stream=engine.stream)

                cfg = MotionBricksInferenceConfig(
                    allowed_token_counts=stage["tokens"],
                    correct_generated_diff=True,
                )
                t0 = time.perf_counter()
                engine.generate_animation(context, target, output, config=cfg)
                engine.synchronize()
                dt_ms = (time.perf_counter() - t0) * 1000.0
                gen_ms.append(round(dt_ms, 2))

                n_f = int(output.num_frames)
                seg_poses = output.poses[:n_f].numpy()
                seg_fc = output.foot_contacts[:n_f].numpy()
                if s_idx > 0 and n_f > 1:
                    seg_poses = seg_poses[1:]
                    seg_fc = seg_fc[1:]
                all_poses.append(seg_poses)
                all_fc.append(seg_fc)
                stage_frames.append({"label": stage["label"], "frames": int(len(seg_poses)), "ms": round(dt_ms, 2)})
                ctx_np = output.poses[n_f - MODEL_POSES_PER_TOKEN : n_f].numpy().copy()

            merged_poses = np.concatenate(all_poses, axis=0)
            merged_fc = np.concatenate(all_fc, axis=0)
            poses_52, trans, joints3d_22, rt_err = mb.soma_local_poses_to_smplh22(merged_poses, skel)
            assert rt_err < 1e-4, f"Roundtrip error {rt_err} too high!"

            out_npz = OUT_CAND_DIR / f"{vspec['name']}.npz"
            out_bvh = OUT_CAND_DIR / f"{vspec['name']}.bvh"
            np.savez_compressed(
                str(out_npz),
                poses=poses_52,
                trans=trans,
                joints3d=joints3d_22,
                fps=np.float32(MODEL_SAMPLE_RATE),
                joint_names=np.array(mb.SMPLH_BODY_NAMES, dtype=str),
                foot_contacts=merged_fc.astype(np.float32),
                source_engine=np.array(["motionbricks_soma_fp16"], dtype=str),
                source_skeleton=np.array(["somaskel77"], dtype=str),
            )
            mb.export_smplh_bvh(poses_52, trans, out_bvh, fps=MODEL_SAMPLE_RATE)
            metrics = mb.compute_metrics(joints3d_22, MODEL_SAMPLE_RATE)

            fist_r = joints3d_22[:, 21, :]
            fist_spd = np.linalg.norm(np.diff(fist_r, axis=0), axis=-1) * MODEL_SAMPLE_RATE
            peak_fist_mps = round(float(np.max(fist_spd)), 2)
            peak_frame = int(np.argmax(fist_spd))

            item = {
                "variant_index": v_idx,
                "name": vspec["name"],
                "title": vspec["title"],
                "npz_path": str(out_npz),
                "bvh_path": str(out_bvh),
                "gen_ms_per_stage": gen_ms,
                "total_gen_ms": round(sum(gen_ms), 2),
                "stages": stage_frames,
                "roundtrip_max_err": float(f"{rt_err:.3e}"),
                "peak_right_fist_speed_mps": peak_fist_mps,
                "peak_strike_frame_30fps": peak_frame,
                "peak_strike_sec": round(peak_frame / float(MODEL_SAMPLE_RATE), 3),
                **metrics,
            }
            provenance_items.append(item)
            variant_records.append({
                "name": vspec["name"],
                "title": vspec["title"],
                "joints3d": joints3d_22,
                "foot_contacts": merged_fc,
                "fps": float(MODEL_SAMPLE_RATE),
                "gen_ms": gen_ms,
            })
            print(f"[MotionBricks OK] {vspec['name']}: {metrics['frames']}f ({metrics['duration_sec']}s), "
                  f"TRT={sum(gen_ms):.1f}ms, peakFist={peak_fist_mps}m/s @ {peak_frame/30.0:.2f}s, "
                  f"slide={metrics['foot_slide_cm_s']}cm/s, rt_err={rt_err:.2e}", flush=True)

    sheet_path, gif_path = render_preview_sheet_and_gif(variant_records, OUT_REV_DIR)
    prov = {
        "monster": "ChainWatcher",
        "attack": "LanternWhip",
        "engine": "NVIDIA MotionBricks v0.2.0 (MotionBricks-SOMA-RP-v1 FP16 TensorRT)",
        "license": "NVIDIA Open Model Agreement (commercial OK; 0 demo BVHs used)",
        "context_source": str(IDLE_SRC_NPZ),
        "preview_sheet": str(sheet_path),
        "preview_gif": str(gif_path),
        "candidates": provenance_items,
    }
    (OUT_SRC_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_REV_DIR / "provenance.json").write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] Sheet: {sheet_path}\n[DONE] GIF:   {gif_path}", flush=True)


if __name__ == "__main__":
    main()
