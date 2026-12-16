"""Blender 5.1 Headless 60fps Retarget, Body-Fit & Polish for Infected (FatZombie) 3 Walk Variants.

Retargets the 3 user-selected Colab HY-Motion 1.0-Lite candidates onto the original
34-bone Meshy rig (FatZombie_Meshy_Animated.blend, inverted spine Hips->Spine02->Spine01->Spine->neck->Head):
  - A_FatZombie_Walk   : walk_a_waddle v04 (heavy wide-stance waddle)
  - A_FatZombie_Walk_B : walk_b_limp   v03 (hunched asymmetric heavy limp)
  - A_FatZombie_Walk_C : walk_c_trudge v03 (deliberate stomping heavy trudge)

Key invariants (per ue5-motion-polish-and-import.md):
  1. Analytical T-Pose Reference Alignment for the 52-deg-down A-Pose Meshy armature.
  2. Strict in-place walk order: align travel axis to -Y -> remove linear yaw drift ->
     SLERP/Catmull-Rom 60fps resample -> LEAST-SQUARES LINEAR XY DETREND FIRST ->
     cyclic Gaussian smoothing SECOND -> exact seamless loop closure (frame[N] == frame[0]).
  3. Belly clearance IK (elliptical torso + arm_body_radius_m) so arms never clip the bloated stomach.
  4. Wrist longitudinal swing-twist decomposition (hand twist <= 20 deg, swing <= 28 deg; excess
     offloaded to ForeArm) to prevent wrist candy-wrapping on a twist-boneless Meshy rig.
  5. Evaluated-depsgraph exact skin grounding (min_skin_z == 0.003 m matching Idle/Attack/Death)
     plus Idle-matched foot-center XY alignment for seamless Idle <-> Walk <-> Attack blends.
  6. FBX export with apply_scale_options='FBX_SCALE_UNITS' (matching original SK_FatZombie_Meshy).
  7. Renders a multi-angle Workbench preview sheet on the real textured FatZombie mesh.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

REPO_ROOT   = Path(r"D:\FPS3D\FPSGAME")
SOURCE_BLEND = REPO_ROOT / "SourceAssets" / "FatZombieMeshy20260913" / "FatZombie_Meshy_Animated.blend"
COLAB_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\FatZombie\ColabMotion_Walk_20261213")
MASTER_DIR  = COLAB_ROOT / "Masters"
REVIEW_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\FatZombie\ColabMotion_Walk_20261213")
PROD_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\FatZombie\ColabMotion_Walk_20261213")

FPS = 60

SMPLH_NAMES: List[str] = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
SMPLH_PARENTS: List[int] = [
    -1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19
]
IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}

# Explicit 34-bone FatZombie Meshy bone mapping (NOTE inverted spine chain!)
FAT_BONE_MAP: Dict[str, str] = {
    "Pelvis":     "Hips",
    "Spine1":     "Spine02",     # lower lumbar spine
    "Spine2":     "Spine01",     # mid belly spine
    "Spine3":     "Spine",       # upper chest spine
    "Neck":       "neck",
    "Head":       "Head",
    "L_Collar":   "LeftShoulder",
    "R_Collar":   "RightShoulder",
    "L_Shoulder": "LeftArm",
    "R_Shoulder": "RightArm",
    "L_Elbow":    "LeftForeArm",
    "R_Elbow":    "RightForeArm",
    "L_Wrist":    "LeftHand",
    "R_Wrist":    "RightHand",
    "L_Hip":      "LeftUpLeg",
    "R_Hip":      "RightUpLeg",
    "L_Knee":     "LeftLeg",
    "R_Knee":     "RightLeg",
    "L_Ankle":    "LeftFoot",
    "R_Ankle":    "RightFoot",
    "L_Foot":     "LeftToeBase",
    "R_Foot":     "RightToeBase",
}

CLIP_SPECS = [
    {
        "asset_name": "A_FatZombie_Walk",
        "label": "Walk A (A4 Heavy Waddle)",
        "npz": COLAB_ROOT / "walk_a_waddle" / "Candidates" / "fat_walk_waddle_v04.npz",
        "src_slice": (69, 121),    # 52f @ 30fps, 1 full L+R cycle, posErr=0.98cm, dist=1.33m
        "out_frames": 102,         # 1.700s @ 60fps -> ~78.2 cm/s (matches WalkSpeed 78 cm/s!)
        "smooth_win": 5,
        "loop_blend": 10,
        "stance_out_m": 0.016,     # modest wide-stance clearance without rolling ankles
        "arm_out_m": 0.020,
        "hips_drop_m": 0.008,      # heavy weighted knee bend (already anchored to Idle Hips Z)
        "max_ankle_lift_m": 0.105, # heavy grounded stride (no parade high-step)
    },
    {
        "asset_name": "A_FatZombie_Walk_B",
        "label": "Walk B (B3 Hunched Limp)",
        "npz": COLAB_ROOT / "walk_b_limp" / "Candidates" / "fat_walk_limp_v03.npz",
        "src_slice": (38, 85),     # 47f @ 30fps, 1 full L+R limp cycle, posErr=2.25cm, dist=0.98m
        "out_frames": 88,          # 1.467s @ 60fps -> ~66.8 cm/s (heavy limp cadence; C++ uses per-clip RefSpeed)
        "smooth_win": 5,
        "loop_blend": 10,
        "stance_out_m": 0.020,
        "arm_out_m": 0.024,
        "hips_drop_m": 0.012,      # deep heavy limp crouch matching Idle Hips Z (~86 cm)
        "max_ankle_lift_m": 0.085, # heavy dragging limp clearance
    },
    {
        "asset_name": "A_FatZombie_Walk_C",
        "label": "Walk C (C3 Stomping Trudge)",
        "npz": COLAB_ROOT / "walk_c_trudge" / "Candidates" / "fat_walk_trudge_v03.npz",
        "src_slice": (25, 78),     # 53f @ 30fps, 1 full L+R stomp cycle, posErr=1.46cm, dist=1.41m
        "out_frames": 108,         # 1.800s @ 60fps -> ~78.3 cm/s (matches WalkSpeed 78 cm/s!)
        "smooth_win": 5,
        "loop_blend": 10,
        "stance_out_m": 0.024,     # widen narrow trudge stance slightly for bulky fat thighs
        "arm_out_m": 0.026,
        "pelv_y_scale": 0.58,      # tame stop-start stomp forward surge (< 8 cm in-place gate)
        "hips_drop_m": 0.008,      # heavy stomping center of gravity
        "max_ankle_lift_m": 0.118, # tame 24.5cm parade march lift down to heavy stomp (~11.8cm)
    },
]


# ---------------------------------------------------------------------------
# Pure-NumPy Quaternion & Signal Math
# ---------------------------------------------------------------------------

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
    K = np.stack([
        np.stack([z, -kz, ky], axis=-1),
        np.stack([kz, z, -kx], axis=-1),
        np.stack([-ky, kx, z], axis=-1),
    ], axis=-2)
    eye = np.broadcast_to(np.eye(3, dtype=np.float64), (v.shape[0], 3, 3))
    R = eye + np.sin(theta)[..., None] * K + (1.0 - np.cos(theta)[..., None]) * (K @ K)
    R = np.where(small[..., None], eye, R)
    return R.reshape(*shape, 3, 3)


def rotmat_to_quat_wxyz(R: np.ndarray) -> np.ndarray:
    R = np.asarray(R, dtype=np.float64)
    shape = R.shape[:-2]
    M = R.reshape(-1, 3, 3)
    q = np.zeros((M.shape[0], 4), dtype=np.float64)
    for i in range(M.shape[0]):
        m = M[i]
        tr = m[0, 0] + m[1, 1] + m[2, 2]
        if tr > 0.0:
            s = math.sqrt(tr + 1.0) * 2.0
            q[i] = [0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2.0
            q[i] = [(m[2, 1] - m[1, 2]) / s, 0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s]
        elif m[1, 1] > m[2, 2]:
            s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2.0
            q[i] = [(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s]
        else:
            s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2.0
            q[i] = [(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s]
    q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
    return q.reshape(*shape, 4)


def quat_to_rotmat(q: np.ndarray) -> np.ndarray:
    q = np.asarray(q, dtype=np.float64)
    shape = q.shape[:-1]
    q = q.reshape(-1, 4)
    q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    R = np.stack([
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], axis=-1),
        np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], axis=-1),
        np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], axis=-1),
    ], axis=-2)
    return R.reshape(*shape, 3, 3)


def quat_hemisphere_align(Q: np.ndarray) -> np.ndarray:
    out = Q.copy()
    for t in range(1, out.shape[0]):
        dots = np.sum(out[t - 1] * out[t], axis=-1, keepdims=True)
        out[t] = np.where(dots < 0.0, -out[t], out[t])
    return out


def slerp_pair(q0: np.ndarray, q1: np.ndarray, u: float) -> np.ndarray:
    dot = np.sum(q0 * q1, axis=-1, keepdims=True)
    q1 = np.where(dot < 0.0, -q1, q1)
    dot = np.clip(np.abs(dot), 0.0, 1.0)
    close = dot > 0.9995
    lin = q0 * (1.0 - u) + q1 * u
    lin /= np.maximum(np.linalg.norm(lin, axis=-1, keepdims=True), 1e-12)
    theta = np.arccos(np.clip(dot, -1.0, 1.0))
    sin_t = np.maximum(np.sin(theta), 1e-8)
    sph = q0 * (np.sin((1.0 - u) * theta) / sin_t) + q1 * (np.sin(u * theta) / sin_t)
    sph /= np.maximum(np.linalg.norm(sph, axis=-1, keepdims=True), 1e-12)
    return np.where(close, lin, sph)


def gaussian_smooth_1d(arr: np.ndarray, window: int, cyclic: bool = False) -> np.ndarray:
    if window < 3 or arr.shape[0] < 5:
        return arr.copy()
    w = max(3, int(window) | 1)
    r = w // 2
    x = np.arange(-r, r + 1, dtype=np.float64)
    sigma = max(0.8, r / 2.0)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= k.sum()
    flat = arr.reshape(arr.shape[0], -1)
    out = np.zeros_like(flat)
    pad_mode = "wrap" if cyclic else "edge"
    for c in range(flat.shape[1]):
        if cyclic:
            # For periodic curves where sample[-1] == sample[0], wrap without duplicating seam
            core = flat[:-1, c]
            padded = np.pad(core, (r, r), mode="wrap")
            sm = np.convolve(padded, k, mode="valid")
            out[:-1, c] = sm
            out[-1, c] = sm[0]
        else:
            padded = np.pad(flat[:, c], (r, r), mode="edge")
            out[:, c] = np.convolve(padded, k, mode="valid")
    return out.reshape(arr.shape)


def smooth_quats_cyclic(Q: np.ndarray, window: int) -> np.ndarray:
    if window < 3 or Q.shape[0] < 5:
        return Q.copy()
    al = quat_hemisphere_align(Q)
    # Ensure seam continuity for wrap
    if np.sum(al[0] * al[-1]) < 0.0:
        al[-1] = -al[-1]
    sm = gaussian_smooth_1d(al, window, cyclic=True)
    sm /= np.maximum(np.linalg.norm(sm, axis=-1, keepdims=True), 1e-12)
    return quat_hemisphere_align(sm)


def smplh_to_blender_basis() -> np.ndarray:
    """SMPL-H (+X left, +Y up, +Z fwd) -> Blender FatZombie (+X left, -Y fwd, +Z up)."""
    return np.array([
        [1.0,  0.0,  0.0],
        [0.0,  0.0, -1.0],
        [0.0,  1.0,  0.0],
    ], dtype=np.float64)


def load_and_prepare_walk_loop(spec: dict) -> Dict[str, object]:
    """Load SMPL-H NPZ slice, align travel direction to -Y, resample 60fps, linear-detrend XY FIRST,
    cyclic-smooth SECOND, and stitch exact seamless loop (frame[N] == frame[0])."""
    raw = np.load(str(spec["npz"]), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    joints_rel = np.asarray(raw["joints3d"], dtype=np.float64).reshape(poses.shape[0], 22, 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    i0, i1 = spec["src_slice"]
    poses_body = poses_body[i0 : i1 + 1]
    trans = trans[i0 : i1 + 1]
    joints_rel = joints_rel[i0 : i1 + 1]
    T_src = poses_body.shape[0]

    # Global SMPL-H rotations
    R_loc = axis_angle_to_rotmat(poses_body)
    R_glob = np.zeros_like(R_loc)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        R_glob[:, j] = R_loc[:, j] if p < 0 else (R_glob[:, p] @ R_loc[:, j])

    C = smplh_to_blender_basis()
    R_glob_b = np.einsum("ij,tnjk,lk->tnil", C, R_glob, C)
    trans_b = trans @ C.T
    joints_world_b = (joints_rel + trans[:, None, :]) @ C.T  # (T_src, 22, 3), meters, Z-up, -Y fwd

    # Step 1: Rotate whole slice around Z so net walk direction points EXACTLY along -Y!
    pelv_xy = joints_world_b[:, 0, :2]
    t_lin = np.linspace(0.0, 1.0, T_src)
    vx = float(np.polyfit(t_lin, pelv_xy[:, 0], 1)[0])
    vy = float(np.polyfit(t_lin, pelv_xy[:, 1], 1)[0])
    travel_dist_m = math.hypot(vx, vy)
    # Desired forward vector is (0, -1) -> angle atan2(vx, -vy) needs rotation +atan2(vx, -vy)
    # Wait: verify Rz(ang) @ (vx, vy) = (0, -travel_dist_m)
    cur_angle = math.atan2(vy, vx)
    target_angle = -math.pi * 0.5  # -Y axis
    align_yaw = target_angle - cur_angle
    # Normalize to [-pi, pi]
    align_yaw = ((align_yaw + math.pi) % (2.0 * math.pi)) - math.pi
    ca, sa = math.cos(align_yaw), math.sin(align_yaw)
    Rz_align = np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    R_glob_b = np.einsum("ij,tnjk->tnik", Rz_align, R_glob_b)
    trans_b = trans_b @ Rz_align.T
    joints_world_b = joints_world_b @ Rz_align.T

    # Step 2: Remove small linear yaw drift across slice so start/end facing match
    sh_vec = joints_world_b[:, IDX["L_Shoulder"], :2] - joints_world_b[:, IDX["R_Shoulder"], :2]
    y0 = math.atan2(float(sh_vec[0, 1]), float(sh_vec[0, 0]))
    y1 = math.atan2(float(sh_vec[-1, 1]), float(sh_vec[-1, 0]))
    dy = ((y1 - y0 + math.pi) % (2.0 * math.pi)) - math.pi
    for t in range(T_src):
        ang = -dy * (t / float(T_src - 1))
        c_, s_ = math.cos(ang), math.sin(ang)
        Rz = np.array([[c_, -s_, 0.0], [s_, c_, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
        R_glob_b[t] = np.einsum("ij,njk->nik", Rz, R_glob_b[t])
        p0 = joints_world_b[t, 0].copy()
        joints_world_b[t] = (joints_world_b[t] - p0[None, :]) @ Rz.T + p0[None, :]

    # Re-center raw facing so mean shoulder axis is strictly along +X (facing -Y)
    sh_vec2 = joints_world_b[:, IDX["L_Shoulder"], :2] - joints_world_b[:, IDX["R_Shoulder"], :2]
    mean_sh = np.mean(sh_vec2, axis=0)
    mean_yaw_err = math.atan2(float(mean_sh[1]), float(mean_sh[0]))  # want 0 (along +X)
    if abs(mean_yaw_err) < math.radians(35.0):
        c_, s_ = math.cos(-mean_yaw_err), math.sin(-mean_yaw_err)
        Rz_fix = np.array([[c_, -s_, 0.0], [s_, c_, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
        R_glob_b = np.einsum("ij,tnjk->tnik", Rz_fix, R_glob_b)
        trans_b = trans_b @ Rz_fix.T
        joints_world_b = joints_world_b @ Rz_fix.T

    # Step 3: Resample 30fps -> 60fps via SLERP + Catmull-Rom
    Q_src = quat_hemisphere_align(rotmat_to_quat_wxyz(R_glob_b))
    n_out = int(spec["out_frames"])
    n_samples = n_out + 1
    out_dur = n_out / float(FPS)
    natural_speed_cm_s = (travel_dist_m / out_dur) * 100.0

    tau_arr = np.linspace(0.0, T_src - 1.0, n_samples)
    Q_out = np.zeros((n_samples, 22, 4), dtype=np.float64)
    jw_out = np.zeros((n_samples, 22, 3), dtype=np.float64)
    for k, tau in enumerate(tau_arr):
        idx0 = min(T_src - 1, int(math.floor(tau)))
        idx1 = min(T_src - 1, idx0 + 1)
        u = float(tau - idx0)
        Q_out[k] = slerp_pair(Q_src[idx0], Q_src[idx1], u)
        im1 = max(0, idx0 - 1)
        ip2 = min(T_src - 1, idx1 + 1)
        u2, u3 = u * u, u * u * u
        w0 = -0.5 * u + u2 - 0.5 * u3
        w1 = 1.0 - 2.5 * u2 + 1.5 * u3
        w2 = 0.5 * u + 2.0 * u2 - 1.5 * u3
        w3 = -0.5 * u2 + 0.5 * u3
        jw_out[k] = w0 * joints_world_b[im1] + w1 * joints_world_b[idx0] + w2 * joints_world_b[idx1] + w3 * joints_world_b[ip2]

    Q_out = quat_hemisphere_align(Q_out)
    pelv_out = jw_out[:, 0, :].copy()

    # Step 4 (CRITICAL): LINEAR XY DETREND FIRST (before cyclic smoothing!)
    t_idx = np.linspace(0.0, 1.0, n_samples)
    for ax in (0, 1):
        slope, intercept = np.polyfit(t_idx, pelv_out[:, ax], 1)
        trend = intercept + slope * t_idx
        pelv_out[:, ax] -= trend
        jw_out[:, :, ax] -= trend[:, None]
    mean_xy = pelv_out[:, :2].mean(axis=0, keepdims=True)
    pelv_out[:, :2] -= mean_xy
    jw_out[:, :, :2] -= mean_xy[:, None, :]

    # Step 5: Seamless boundary alignment BEFORE cyclic smoothing
    B = min(max(6, int(spec["loop_blend"])), n_samples // 3)
    drift = pelv_out[-1] - pelv_out[0]
    j_rel_out = jw_out - pelv_out[:, None, :]
    for k in range(n_samples):
        pelv_out[k] -= drift * (k / float(n_samples - 1))
    # Smoothly blend seam across last B frames into frame 0
    for k in range(B):
        u = (k + 1) / float(B)
        w = u * u * (3.0 - 2.0 * u)
        idx = n_samples - B + k
        Q_out[idx] = slerp_pair(Q_out[idx], Q_out[0], w)
        pelv_out[idx] = pelv_out[idx] * (1.0 - w) + pelv_out[0] * w
        j_rel_out[idx] = j_rel_out[idx] * (1.0 - w) + j_rel_out[0] * w
    Q_out[-1] = Q_out[0]
    pelv_out[-1] = pelv_out[0]
    j_rel_out[-1] = j_rel_out[0]
    jw_out = j_rel_out + pelv_out[:, None, :]
    Q_out = quat_hemisphere_align(Q_out)

    # Step 6: Cyclic Gaussian smoothing AFTER linear detrend & seam alignment
    sw = int(spec["smooth_win"])
    if sw >= 3:
        Q_out = smooth_quats_cyclic(Q_out, sw)
        pelv_out = gaussian_smooth_1d(pelv_out, sw, cyclic=True)
        jw_out = gaussian_smooth_1d(jw_out, sw, cyclic=True)
        Q_out[-1] = Q_out[0]
        pelv_out[-1] = pelv_out[0]
        jw_out[-1] = jw_out[0]

    # Step 7: Phase-lock all 3 walk cycles to canonical t=0 = Left Foot Strike (L_Ankle most forward -Y & low)
    # so Walk A <-> Walk B <-> Walk C transitions at matching normalized phase never scissor legs or float mid-blend!
    la = jw_out[:-1, IDX["L_Ankle"], :]
    ra = jw_out[:-1, IDX["R_Ankle"], :]
    la_z_norm = (la[:, 2] - la[:, 2].min()) / max(1e-4, la[:, 2].max() - la[:, 2].min())
    # Score favors Left foot ahead of Right foot (-Y is forward, so ra_y - la_y > 0) AND Left foot low on ground
    strike_score = (ra[:, 1] - la[:, 1]) - 0.35 * la_z_norm
    k_start = int(np.argmax(strike_score))
    if k_start != 0:
        Q_core = np.roll(Q_out[:-1], -k_start, axis=0)
        p_core = np.roll(pelv_out[:-1], -k_start, axis=0)
        j_core = np.roll(jw_out[:-1], -k_start, axis=0)
        Q_out = np.concatenate([Q_core, Q_core[:1]], axis=0)
        pelv_out = np.concatenate([p_core, p_core[:1]], axis=0)
        jw_out = np.concatenate([j_core, j_core[:1]], axis=0)
        Q_out = quat_hemisphere_align(Q_out)

    return {
        "R": quat_to_rotmat(Q_out),
        "pelv": pelv_out,
        "joints": jw_out,
        "travel_dist_m": travel_dist_m,
        "out_dur": out_dur,
        "natural_speed_cm_s": natural_speed_cm_s,
        "phase_roll_frames": k_start,
    }


# ---------------------------------------------------------------------------
# Blender FatZombie Rig Calibration, Body-Fit, Wrist-Clean & Grounding
# ---------------------------------------------------------------------------

def clear_pose(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))


def build_fat_tpose_reference(rig) -> Dict[str, Matrix]:
    """Compute exact world 3x3 orientation of each mapped FatZombie bone when posed in
    canonical SMPL-H T-Pose (+X left arm, -X right arm, -Z straight legs, -Y forward feet)."""
    clear_pose(rig)
    bpy.context.view_layer.update()

    world_rest: Dict[str, Matrix] = {}
    for b in rig.data.bones:
        world_rest[b.name] = (rig.matrix_world @ b.matrix_local).to_3x3().normalized()

    tpose: Dict[str, Matrix] = dict(world_rest)

    def _align_bone_axis_to(bone_name: str, target_dir: Vector, blend: float = 1.0) -> Matrix:
        b = rig.data.bones[bone_name]
        h = rig.matrix_world @ b.head_local
        t = rig.matrix_world @ b.tail_local
        cur = (t - h).normalized()
        tgt = target_dir.normalized()
        dq = cur.rotation_difference(tgt)
        if blend < 1.0:
            dq = Quaternion().slerp(dq, blend)
        return (dq.to_matrix() @ world_rest[bone_name]).normalized()

    # Arms: lift from ~52-deg-down A-pose to canonical horizontal T-Pose (+X left, -X right)
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        tgt_arm = Vector((sgn, 0.0, 0.0))
        # Clavicle stays nearly horizontal (already horizontal in rest, slight +Y back offset -> level it gently)
        tpose[f"{side}Shoulder"] = _align_bone_axis_to(f"{side}Shoulder", tgt_arm, blend=0.5)
        tpose[f"{side}Arm"]      = _align_bone_axis_to(f"{side}Arm", tgt_arm, blend=1.0)
        tpose[f"{side}ForeArm"]  = _align_bone_axis_to(f"{side}ForeArm", tgt_arm, blend=1.0)
        tpose[f"{side}Hand"]     = _align_bone_axis_to(f"{side}Hand", tgt_arm, blend=1.0)

        # Legs: straighten from ~8-deg abduction / 7-deg knee bend to vertical -Z
        tgt_leg = Vector((0.0, 0.0, -1.0))
        tpose[f"{side}UpLeg"] = _align_bone_axis_to(f"{side}UpLeg", tgt_leg, blend=1.0)
        tpose[f"{side}Leg"]   = _align_bone_axis_to(f"{side}Leg", tgt_leg, blend=1.0)
        # Foot: in rest goes from ankle to toe along ~(-0.08, -0.74, -0.66) -> align toward horizontal forward -Y
        # Keep natural ankle rest pitch delta gentle so toe doesn't flip up/down excessively
        tpose[f"{side}Foot"]    = _align_bone_axis_to(f"{side}Foot", Vector((0.0, -0.75, -0.66)), blend=0.8)
        tpose[f"{side}ToeBase"] = _align_bone_axis_to(f"{side}ToeBase", Vector((0.0, -1.0, 0.0)), blend=1.0)

    # Spine: FatZombie rest spine is already nearly vertical +Z; gently verticalize neck/head slightly
    for sname in ("Spine02", "Spine01", "Spine"):
        tpose[sname] = _align_bone_axis_to(sname, Vector((0.0, 0.0, 1.0)), blend=0.8)

    return tpose


def extract_swing_twist_y(q: Quaternion) -> Tuple[Quaternion, float]:
    """Decompose local quaternion q = q_swing @ q_twist around bone longitudinal +Y axis."""
    qy = Quaternion((q.w, 0.0, q.y, 0.0))
    if qy.magnitude < 1e-8:
        return q.copy(), 0.0
    qy.normalize()
    twist_rad = 2.0 * math.atan2(qy.y, qy.w)
    if twist_rad > math.pi:
        twist_rad -= 2.0 * math.pi
    elif twist_rad < -math.pi:
        twist_rad += 2.0 * math.pi
    q_swing = q @ qy.inverted()
    return q_swing, twist_rad


def clean_wrists_and_forearms(rig) -> Tuple[float, float]:
    """Clamp axial wrist twist (<= 20 deg) & wrist swing (<= 28 deg) on LeftHand/RightHand;
    offload excess twist smoothly to ForeArm (clamped <= 36 deg)."""
    max_hand_twist_deg = 0.0
    max_hand_swing_deg = 0.0
    for side in ("Left", "Right"):
        pb_fa = rig.pose.bones[f"{side}ForeArm"]
        pb_h  = rig.pose.bones[f"{side}Hand"]
        q_h = pb_h.rotation_quaternion.normalized()
        q_swing, twist = extract_swing_twist_y(q_h)

        # Clamp twist to +-20 deg; transfer excess to ForeArm
        max_tw = math.radians(20.0)
        clamped_tw = max(-max_tw, min(max_tw, twist))
        excess_tw = twist - clamped_tw

        # Clamp swing angle to <= 28 deg
        sw_axis, sw_ang = q_swing.to_axis_angle()
        max_sw = math.radians(28.0)
        if sw_ang > max_sw:
            q_swing = Quaternion(sw_axis, max_sw)
            sw_ang = max_sw

        pb_h.rotation_quaternion = (q_swing @ Quaternion((0.0, 1.0, 0.0), clamped_tw)).normalized()
        max_hand_twist_deg = max(max_hand_twist_deg, abs(math.degrees(clamped_tw)))
        max_hand_swing_deg = max(max_hand_swing_deg, abs(math.degrees(sw_ang)))

        if abs(excess_tw) > 1e-5:
            q_fa = pb_fa.rotation_quaternion.normalized()
            q_fa_sw, fa_tw = extract_swing_twist_y(q_fa)
            new_fa_tw = max(-math.radians(36.0), min(math.radians(36.0), fa_tw + excess_tw * 0.65))
            pb_fa.rotation_quaternion = (q_fa_sw @ Quaternion((0.0, 1.0, 0.0), new_fa_tw)).normalized()
    return max_hand_twist_deg, max_hand_swing_deg


def solve_2bone_ik(rig, names: List[str], dest: Vector, pole_offset: Vector) -> None:
    """Analytical 2-bone limb IK in armature local space (matches fit_body_animation.py)."""
    first, mid, last = [rig.pose.bones[n] for n in names]
    p0 = first.matrix.translation.copy()
    p1 = mid.matrix.translation.copy()
    p2 = last.matrix.translation.copy()
    l1 = (p1 - p0).length
    l2 = (p2 - p1).length
    direction = dest - p0
    dist = max(0.0001, min(direction.length, l1 + l2 - 0.0001))
    direction.normalize()
    along = (l1 * l1 - l2 * l2 + dist * dist) / (2.0 * dist)
    pole = (p1 - p0) + pole_offset
    pole -= direction * pole.dot(direction)
    if pole.length < 0.0001:
        pole = Vector((0.0, -1.0, 0.0))
        pole -= direction * pole.dot(direction)
    pole.normalize()
    elbow = p0 + direction * along + pole * math.sqrt(max(0.0, l1 * l1 - along * along))
    target_end = p0 + direction * dist
    end_quat = last.matrix.to_quaternion()

    q0 = (p1 - p0).rotation_difference(elbow - p0) @ first.matrix.to_quaternion()
    first.matrix = Matrix.LocRotScale(p0, q0, Vector((1.0, 1.0, 1.0)))
    bpy.context.view_layer.update()

    pm = mid.matrix.translation.copy()
    pe = last.matrix.translation.copy()
    q1 = (pe - pm).rotation_difference(target_end - pm) @ mid.matrix.to_quaternion()
    mid.matrix = Matrix.LocRotScale(pm, q1, Vector((1.0, 1.0, 1.0)))
    bpy.context.view_layer.update()

    last.matrix = Matrix.LocRotScale(last.matrix.translation.copy(), end_quat, Vector((1.0, 1.0, 1.0)))
    bpy.context.view_layer.update()


def measure_torso_envelope(rig, meshes) -> Tuple[float, float, float]:
    """Compute bloated FatZombie torso cross-section in armature space (same basis as fit_body_animation.py)."""
    inv_world = rig.matrix_world.inverted()
    torso_names = {"Hips", "Spine02", "Spine01", "Spine", "neck"}
    pts = []
    for mesh in meshes:
        groups = {g.index: g.name for g in mesh.vertex_groups}
        for v in mesh.data.vertices:
            if sum(g.weight for g in v.groups if groups.get(g.group) in torso_names) > 0.65:
                pts.append(inv_world @ mesh.matrix_world @ v.co)
    body_rx = max(abs(p.x) for p in pts) + 0.038
    ymin = min(p.y for p in pts) - 0.035
    ymax = max(p.y for p in pts) + 0.035
    body_ycenter = 0.5 * (ymin + ymax)
    body_ry = 0.5 * (ymax - ymin)
    return body_rx, body_ycenter, body_ry


def measure_idle_reference(rig) -> Dict[str, object]:
    """Measure exact Hips XY/Z and flat-sole rest foot orientation from A_FatZombie_Idle so
    Idle <-> Walk <-> Attack <-> Stagger share the EXACT same capsule XY anchor and flat sole plane."""
    act = bpy.data.actions.get("A_FatZombie_Idle")
    if not act:
        return {"hips_xy": (0.0, 0.181), "hips_z": 0.861, "ankle_z": 0.142, "foot_rest_dir": {}}
    rig.animation_data_create()
    rig.animation_data.action = act
    if act.slots:
        rig.animation_data.action_slot = act.slots[0]
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    hx, hy, hz, laz, raz = [], [], [], [], []
    foot_flat_q = {"Left": [], "Right": []}
    for f in range(f0, f1 + 1, max(1, (f1 - f0) // 12)):
        bpy.context.scene.frame_set(f)
        bpy.context.view_layer.update()
        hp = rig.matrix_world @ rig.pose.bones["Hips"].matrix.translation
        lf = rig.matrix_world @ rig.pose.bones["LeftFoot"].matrix.translation
        rf = rig.matrix_world @ rig.pose.bones["RightFoot"].matrix.translation
        hx.append(hp.x); hy.append(hp.y); hz.append(hp.z)
        laz.append(lf.z); raz.append(rf.z)
        for side in ("Left", "Right"):
            pb_f = rig.pose.bones[f"{side}Foot"]
            pb_t = rig.pose.bones[f"{side}ToeBase"]
            a_w = rig.matrix_world @ pb_f.matrix.translation
            t_w = rig.matrix_world @ pb_t.matrix.translation
            foot_flat_q[side].append((t_w - a_w).normalized())
    # Canonical flat sole ankle->toe Z slope measured directly from Idle flat-planted feet
    flat_slope_z = {}
    for side in ("Left", "Right"):
        v = sum(foot_flat_q[side], Vector((0.0, 0.0, 0.0))).normalized()
        flat_slope_z[side] = float(v.z)
    return {
        "hips_xy": (float(np.mean(hx)), float(np.mean(hy))),
        "hips_z": float(np.mean(hz)),
        "ankle_z": 0.5 * (float(np.mean(laz)) + float(np.mean(raz))),
        "flat_slope_z": flat_slope_z,
    }


def collect_foot_vertex_indices(meshes) -> Dict[str, List[Tuple[int, List[int]]]]:
    """Pre-collect Left/Right foot vertex indices for fast, accurate per-foot sole grounding."""
    out = {"Left": [], "Right": []}
    for mi, mesh in enumerate(meshes):
        groups = {g.index: g.name for g in mesh.vertex_groups}
        lv = [v.index for v in mesh.data.vertices if sum(g.weight for g in v.groups if groups.get(g.group) in ("LeftFoot", "LeftToeBase", "LeftToe_end")) > 0.5]
        rv = [v.index for v in mesh.data.vertices if sum(g.weight for g in v.groups if groups.get(g.group) in ("RightFoot", "RightToeBase", "RightToe_end")) > 0.5]
        if lv:
            out["Left"].append((mi, lv))
        if rv:
            out["Right"].append((mi, rv))
    return out


def measure_foot_sole_z(meshes, foot_verts: Dict[str, List[Tuple[int, List[int]]]]) -> Dict[str, Tuple[float, float]]:
    """Evaluate deformed mesh once and return (min_z, p5_sole_z) in world meters for Left, Right, and All."""
    deps = bpy.context.evaluated_depsgraph_get()
    eval_zs: List[np.ndarray] = []
    global_min = 999.0
    for mesh in meshes:
        ob = mesh.evaluated_get(deps)
        me = ob.to_mesh()
        M = ob.matrix_world
        # Vectorized world Z via 4x4 row 2
        n = len(me.vertices)
        coords = np.empty(n * 3, dtype=np.float64)
        me.vertices.foreach_get("co", coords)
        coords = coords.reshape(n, 3)
        zs = M[2][0] * coords[:, 0] + M[2][1] * coords[:, 1] + M[2][2] * coords[:, 2] + M[2][3]
        global_min = min(global_min, float(zs.min()))
        eval_zs.append(zs)
        ob.to_mesh_clear()

    res: Dict[str, Tuple[float, float]] = {"All": (global_min, global_min)}
    for side in ("Left", "Right"):
        parts = [eval_zs[mi][idxs] for mi, idxs in foot_verts[side]]
        if parts:
            arr = np.concatenate(parts)
            res[side] = (float(arr.min()), float(np.percentile(arr, 5)))
        else:
            res[side] = (global_min, global_min)
    return res


def level_foot_to_flat_sole(rig, side: str, flat_slope_z: float, weight: float, rest_local: Dict[str, Matrix]) -> None:
    """Smoothly level a stance foot's ankle->toe pitch and medial-lateral roll so the ENTIRE sole sits
    flush on the horizontal floor (eliminating heel-corner / toe-tip hover while preserving heading yaw)."""
    if weight <= 1e-4:
        return
    pb_f = rig.pose.bones[f"{side}Foot"]
    pb_t = rig.pose.bones[f"{side}ToeBase"]
    a_m = rig.matrix_world @ pb_f.matrix
    t_m = rig.matrix_world @ pb_t.matrix
    cur_vec = (t_m.translation - a_m.translation)
    if cur_vec.length < 1e-4:
        return
    cur_dir = cur_vec.normalized()
    # Keep horizontal yaw heading of foot intact; bring vertical pitch slope toward flat_slope_z
    horiz = Vector((cur_dir.x, cur_dir.y, 0.0))
    if horiz.length < 1e-4:
        return
    horiz.normalize()
    z_tgt = max(-0.85, min(0.25, flat_slope_z))
    xy_scale = math.sqrt(max(1e-4, 1.0 - z_tgt * z_tgt))
    tgt_dir = Vector((horiz.x * xy_scale, horiz.y * xy_scale, z_tgt)).normalized()
    dq_pitch = cur_dir.rotation_difference(tgt_dir)

    # Also damp lateral ankle roll (foot local X axis tilting out of horizontal plane)
    foot_right_w = (dq_pitch.to_matrix() @ a_m.to_3x3() @ Vector((1.0, 0.0, 0.0))).normalized()
    fwd_h = Vector((horiz.x, horiz.y, 0.0)).normalized()
    side_h = Vector((foot_right_w.x, foot_right_w.y, 0.0))
    dq_roll = Quaternion()
    if side_h.length > 0.2:
        side_h.normalize()
        # Project roll correction strictly around foot forward axis
        roll_err = math.asin(max(-0.8, min(0.8, foot_right_w.z)))
        # Determine sign via cross(fwd_h, side_h).z
        cross_z = fwd_h.x * side_h.y - fwd_h.y * side_h.x
        sign = 1.0 if cross_z >= 0.0 else -1.0
        dq_roll = Quaternion(fwd_h, -sign * roll_err * 0.75)

    dq_total = Quaternion().slerp((dq_roll @ dq_pitch).normalized(), min(1.0, weight))
    inv_w = rig.matrix_world.inverted().to_3x3().to_quaternion()
    w_q = rig.matrix_world.to_3x3().to_quaternion()
    new_q_arm = (inv_w @ dq_total @ w_q @ pb_f.matrix.to_quaternion()).normalized()
    pb_f.matrix = Matrix.LocRotScale(pb_f.matrix.translation.copy(), new_q_arm, Vector((1.0, 1.0, 1.0)))
    bpy.context.view_layer.update()

    # Keep ToeBase flat (no bent-up or drooping toe during stance)
    pb_t.rotation_quaternion = pb_t.rotation_quaternion.slerp(Quaternion(), min(1.0, weight * 0.85)).normalized()
    bpy.context.view_layer.update()


def apply_body_fit_and_ground(
    rig,
    meshes,
    foot_verts: Dict[str, List[Tuple[int, List[int]]]],
    rest_local: Dict[str, Matrix],
    idle_ref: Dict[str, object],
    body_rx: float,
    body_ycenter: float,
    body_ry: float,
    stance_out_m: float,
    arm_out_m: float,
    hips_drop_m: float,
    max_ankle_lift_m: float,
) -> float:
    """Enforce heavy bent-knee pelvis height, tamed swing lift, flat-sole stance leveling,
    fat-belly arm clearance, wrist clean, and true stance-sole flush grounding."""
    inv_world = rig.matrix_world.inverted()
    base_ankle_z = float(idle_ref["ankle_z"])
    flat_slope_z = idle_ref["flat_slope_z"]

    # 1. Measure raw Left/Right ankle heights & stance weight BEFORE hip drop / leg IK
    lf_raw = (rig.matrix_world @ rig.pose.bones["LeftFoot"].matrix.translation).copy()
    rf_raw = (rig.matrix_world @ rig.pose.bones["RightFoot"].matrix.translation).copy()
    min_raw_az = min(lf_raw.z, rf_raw.z)
    # Soft-compress ankle vertical lift relative to the stance ankle so swing foot never marches 25cm high
    target_ankles = {}
    stance_weights = {}
    for side, sgn, raw_p in (("Left", 1.0, lf_raw), ("Right", -1.0, rf_raw)):
        lift = max(0.0, raw_p.z - min_raw_az)
        # Smooth stance weight: 1.0 when lift <= 1.6cm, fades smoothly to 0.0 by 6.5cm
        if lift <= 0.016:
            w_st = 1.0
        elif lift >= 0.065:
            w_st = 0.0
        else:
            u = (lift - 0.016) / (0.065 - 0.016)
            w_st = 1.0 - (u * u * (3.0 - 2.0 * u))
        stance_weights[side] = w_st

        # Soft-cap lift with tanh knee curve at max_ankle_lift_m
        if lift > 0.005 and max_ankle_lift_m > 0.01:
            tamed_lift = max_ankle_lift_m * math.tanh(lift / max_ankle_lift_m)
        else:
            tamed_lift = lift
        tgt = raw_p.copy()
        tgt.x += sgn * stance_out_m
        tgt.z = base_ankle_z + tamed_lift
        target_ankles[side] = tgt

    # 2. Lower Hips by heavy weighted knee-bend drop (brings Hips Z from 92-97cm -> 84-90cm matching Idle!)
    if hips_drop_m > 0.0:
        m = rig.pose.bones["Hips"].matrix.copy()
        m.translation += inv_world.to_3x3() @ Vector((0.0, 0.0, -hips_drop_m))
        rig.pose.bones["Hips"].matrix = m
        bpy.context.view_layer.update()

    # 3. Solve 2-bone leg IK to grounded/tamed ankle targets with slight outward knee bend
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        tgt_arm = inv_world @ target_ankles[side]
        solve_2bone_ik(
            rig,
            [f"{side}UpLeg", f"{side}Leg", f"{side}Foot"],
            tgt_arm,
            Vector((sgn * 0.025, -0.06, 0.0)),
        )

    # 4. Level stance foot sole flat to floor; gently dorsiflex swinging foot so drooping toe never hijacks ground!
    for side in ("Left", "Right"):
        w_st = stance_weights[side]
        if w_st > 0.02:
            level_foot_to_flat_sole(rig, side, float(flat_slope_z[side]), w_st * 0.90, rest_local)
        else:
            # Mildly level excessive toe-drop during swing (> -0.78 slope)
            pb_f = rig.pose.bones[f"{side}Foot"]
            pb_t = rig.pose.bones[f"{side}ToeBase"]
            a_w = rig.matrix_world @ pb_f.matrix.translation
            t_w = rig.matrix_world @ pb_t.matrix.translation
            d = (t_w - a_w).normalized()
            if d.z < float(flat_slope_z[side]) - 0.14:
                level_foot_to_flat_sole(rig, side, float(flat_slope_z[side]) - 0.10, 0.65, rest_local)

    # 5. Belly & torso arm clearance (checks wrist AND palm/fingertips; prevents rear chicken-wing)
    body_m = rig.pose.bones["Spine01"].matrix @ rest_local["Spine01"].inverted()
    body_inv = body_m.inverted()
    hips_y = rig.pose.bones["Hips"].matrix.translation.y
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        hand = rig.pose.bones[f"{side}Hand"].matrix.translation.copy()
        hand_end = rig.pose.bones[f"{side}Hand_End"].matrix.translation.copy()
        pushed = False
        max_world_rear_y = hips_y + 0.11
        if hand.y > max_world_rear_y:
            hand.y = max_world_rear_y + (hand.y - max_world_rear_y) * 0.20
            pushed = True
        p = body_inv @ hand
        p_end = body_inv @ hand_end
        if 0.48 < min(p.z, p_end.z) and max(p.z, p_end.z) < 1.50:
            yn = (p.y - (body_ycenter - 0.04)) / max(1e-4, body_ry * 1.25)
            if abs(yn) < 1.25:
                profile = math.sqrt(max(0.45, 1.0 - min(0.85, yn * yn * 0.55)))
                min_x = body_rx * profile + 0.085
                inward_tip = max(0.0, sgn * (p.x - p_end.x))
                req_x = min_x + inward_tip * 0.85
                if sgn * p.x < req_x:
                    p.x = sgn * req_x
                    pushed = True
        p.x += sgn * arm_out_m
        if pushed or arm_out_m > 0.0:
            solve_2bone_ik(
                rig,
                [f"{side}Arm", f"{side}ForeArm", f"{side}Hand"],
                body_m @ p,
                body_m.to_3x3() @ Vector((sgn * 0.09, 0.02, -0.02)),
            )

    # 6. Clean wrist twist/swing after arm IK
    clean_wrists_and_forearms(rig)
    bpy.context.view_layer.update()

    # 7. Exact flush sole grounding on the STANCE foot (0.0005m flush contact, zero floating air gap!)
    sole_z = measure_foot_sole_z(meshes, foot_verts)
    l_min, l_p5 = sole_z["Left"]
    r_min, r_p5 = sole_z["Right"]
    # Pick the true stance sole bottom (weighted average during double-support, lower foot during single-support)
    stance_p5 = min(l_p5, r_p5)
    stance_min = min(l_min, r_min)
    # Place stance foot 5th-percentile sole flush at +0.002 m (so actual lowest skin touches 0.000 m, zero hover!)
    dz = 0.002 - stance_p5
    # Guard against excessive sink: lowest vertex never sinks below -0.002 m
    if stance_min + dz < -0.002:
        dz = -0.002 - stance_min
    m = rig.pose.bones["Hips"].matrix.copy()
    m.translation += inv_world.to_3x3() @ Vector((0.0, 0.0, dz))
    rig.pose.bones["Hips"].matrix = m
    bpy.context.view_layer.update()
    return dz


def render_review_tiles(rig, meshes, actions_meta: List[Tuple[str, str, int]], tmp_dir: Path) -> List[dict]:
    """Render 3 rows x 6 columns (5 gait frames 3/4 front + 1 mid-stride side profile) via Workbench."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.background_type = "WORLD"
    if not scene.world:
        scene.world = bpy.data.worlds.new("ReviewWorld")
    scene.world.color = (0.09, 0.11, 0.14)
    scene.render.resolution_x = 320
    scene.render.resolution_y = 360
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0.0, 0.0, 0.0))
    floor_obj = bpy.context.active_object
    floor_obj.name = "_TempReviewFloor"
    fmat = bpy.data.materials.new("_TempFloorMat")
    fmat.diffuse_color = (0.18, 0.20, 0.22, 1.0)
    floor_obj.data.materials.append(fmat)

    cam_data = bpy.data.cameras.new("_TempReviewCam")
    cam_data.lens = 48.0
    cam_obj = bpy.data.objects.new("_TempReviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    def point_cam(loc: Vector, target: Vector):
        cam_obj.location = loc
        direction = target - loc
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    tmp_dir.mkdir(parents=True, exist_ok=True)
    tiles_manifest: List[dict] = []

    for row_i, (act_name, label, n_frames) in enumerate(actions_meta):
        act = bpy.data.actions[act_name]
        rig.animation_data.action = act
        if act.slots:
            rig.animation_data.action_slot = act.slots[0]
        sample_frames = [
            0,
            int(round(n_frames * 0.20)),
            int(round(n_frames * 0.40)),
            int(round(n_frames * 0.60)),
            int(round(n_frames * 0.80)),
            int(round(n_frames * 0.35)),  # side view
        ]
        for col_i, f in enumerate(sample_frames):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            target = Vector((0.0, 0.16, 0.88))
            if col_i < 5:
                point_cam(Vector((1.45, -2.45, 1.25)), target)
                tag = f"{label}  f={f}/{n_frames}" if col_i == 0 else f"f={f} ({f/FPS:.2f}s)"
            else:
                point_cam(Vector((2.75, 0.16, 0.95)), target)
                tag = f"SIDE f={f} ({f/FPS:.2f}s)"
            fp = tmp_dir / f"{act_name}_{col_i}.png"
            scene.render.filepath = str(fp)
            bpy.ops.render.render(write_still=True)
            tiles_manifest.append({"row": row_i, "col": col_i, "path": str(fp), "tag": tag})

    bpy.data.objects.remove(floor_obj, do_unlink=True)
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    return tiles_manifest


def main() -> None:
    MASTER_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))
    scene = bpy.context.scene
    scene.render.fps = FPS

    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
    ordered = list(rig.pose.bones)
    rest_local = {b.name: b.matrix_local.copy() for b in rig.data.bones}
    inv_world = rig.matrix_world.inverted()

    # Reference Idle Hips XY/Z, flat sole slope & bloated torso envelope
    idle_ref = measure_idle_reference(rig)
    idle_hips_x, idle_hips_y = idle_ref["hips_xy"]
    foot_verts = collect_foot_vertex_indices(meshes)
    clear_pose(rig)
    bpy.context.view_layer.update()
    body_rx, body_ycenter, body_ry = measure_torso_envelope(rig, meshes)
    tpose_world = build_fat_tpose_reference(rig)

    # Rest pelvis height anchored to Idle's heavy bent-knee stance (+2.0cm) instead of straight T-Pose 96.2cm!
    base_hips_z = float(idle_ref["hips_z"]) + 0.022

    print(
        f"[FAT_POLISH] Loaded rig={rig.name} bones={len(ordered)} "
        f"body_rx={body_rx:.3f}m body_y=({body_ycenter:.3f}+-{body_ry:.3f})m "
        f"idle_hips_xy=({idle_hips_x:.3f}, {idle_hips_y:.3f})m idle_hips_z={idle_ref['hips_z']:.3f}m",
        flush=True,
    )

    report = {
        "rig_source": str(SOURCE_BLEND),
        "fps": FPS,
        "idle_hips_xy_m": [round(idle_hips_x, 4), round(idle_hips_y, 4)],
        "idle_hips_z_m": round(float(idle_ref["hips_z"]), 4),
        "torso_envelope_m": {"rx": round(body_rx, 4), "y_center": round(body_ycenter, 4), "ry": round(body_ry, 4)},
        "clips": {},
    }
    actions_meta: List[Tuple[str, str, int]] = []

    for spec in CLIP_SPECS:
        act_name = spec["asset_name"]
        n_frames = int(spec["out_frames"])
        motion = load_and_prepare_walk_loop(spec)
        R_smpl = motion["R"]          # (N+1, 22, 3, 3)
        pelv_smpl = motion["pelv"]    # (N+1, 3)

        # Remove existing action of same name so we bake clean 60fps keys
        if act_name in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[act_name])
        action = bpy.data.actions.new(act_name)
        action.use_fake_user = True
        rig.animation_data_create()
        rig.animation_data.action = action
        if action.slots:
            rig.animation_data.action_slot = action.slots[0]
        for track in rig.animation_data.nla_tracks:
            track.mute = True

        # Relative pelvis delta from mean SMPL-H height
        mean_smpl_pelv_z = float(np.mean(pelv_smpl[:, 2]))
        # FatZombie leg ratio vs SMPL-H (~0.925) scales vertical/horizontal pelvis sway organically
        leg_scale = 0.92

        scene.frame_start = 0
        scene.frame_end = n_frames

        # Pass 1: Evaluate all frames & collect raw Hips XY so we align mean Hips XY EXACTLY to Idle/Attack/Stagger!
        raw_hips_xy = []
        frame_poses: List[Dict[str, Tuple[Vector, Quaternion]]] = []

        for f in range(n_frames + 1):
            clear_pose(rig)
            # Compute target world transforms top-down along skeleton hierarchy
            world_mats: Dict[str, Matrix] = {}
            for pb in ordered:
                bname = pb.name
                bone = rig.data.bones[bname]
                # Find mapped SMPL-H joint if any
                smpl_key = None
                for sk, tb in FAT_BONE_MAP.items():
                    if tb == bname:
                        smpl_key = sk
                        break

                if bname == "Hips":
                    R_s = Matrix(R_smpl[f, IDX["Pelvis"]].tolist())
                    R_tgt_w = (R_s @ tpose_world["Hips"]).normalized()
                    dp = pelv_smpl[f]
                    y_scale = float(spec.get("pelv_y_scale", 1.0))
                    pos_w = Vector((
                        float(dp[0]) * leg_scale,
                        float(dp[1]) * leg_scale * y_scale,
                        base_hips_z + float(dp[2] - mean_smpl_pelv_z) * leg_scale,
                    ))
                    m_w = Matrix.LocRotScale(pos_w, R_tgt_w.to_quaternion(), Vector((1.0, 1.0, 1.0)))
                    world_mats[bname] = m_w
                elif smpl_key is not None:
                    R_s = Matrix(R_smpl[f, IDX[smpl_key]].tolist())
                    R_tgt_w = (R_s @ tpose_world[bname]).normalized()
                    p_name = bone.parent.name
                    local_rest = rest_local[p_name].inverted() @ rest_local[bname]
                    pos_w = (world_mats[p_name] @ local_rest).translation
                    world_mats[bname] = Matrix.LocRotScale(pos_w, R_tgt_w.to_quaternion(), Vector((1.0, 1.0, 1.0)))
                else:
                    # Unmapped leaf/helper bone (head_end, headfront, Hand_End, Toe_end) inherits parent rigidly
                    p_name = bone.parent.name
                    local_rest = rest_local[p_name].inverted() @ rest_local[bname]
                    world_mats[bname] = world_mats[p_name] @ local_rest

                # Write matrix_basis from armature space
                m_arm = inv_world @ world_mats[bname]
                if bone.parent:
                    p_arm = inv_world @ world_mats[bone.parent.name]
                    local_rest = rest_local[bone.parent.name].inverted() @ rest_local[bname]
                    pb.matrix_basis = local_rest.inverted() @ p_arm.inverted() @ m_arm
                else:
                    pb.matrix_basis = rest_local[bname].inverted() @ m_arm

            bpy.context.view_layer.update()
            apply_body_fit_and_ground(
                rig, meshes, foot_verts, rest_local, idle_ref,
                body_rx, body_ycenter, body_ry,
                float(spec["stance_out_m"]), float(spec["arm_out_m"]),
                float(spec.get("hips_drop_m", 0.040)),
                float(spec.get("max_ankle_lift_m", 0.105)),
            )

            hp_w = rig.matrix_world @ rig.pose.bones["Hips"].matrix.translation
            raw_hips_xy.append((float(hp_w.x), float(hp_w.y)))

            snap = {}
            for pb in ordered:
                snap[pb.name] = (pb.location.copy(), pb.rotation_quaternion.copy())
            frame_poses.append(snap)

        # Shift all frames by constant XY offset so mean Hips XY matches Idle/Attack/Stagger (ZERO 21cm lurch!)
        mean_hx = float(np.mean([p[0] for p in raw_hips_xy]))
        mean_hy = float(np.mean([p[1] for p in raw_hips_xy]))
        shift_xy_w = Vector((idle_hips_x - mean_hx, idle_hips_y - mean_hy, 0.0))
        shift_hips_basis = rest_local["Hips"].inverted().to_3x3() @ (inv_world.to_3x3() @ shift_xy_w)

        # Force exact seamless loop closure frame[n_frames] == frame[0] AFTER all IK/grounding!
        seam_B = 6
        for k in range(seam_B):
            u = (k + 1) / float(seam_B)
            w = u * u * (3.0 - 2.0 * u)
            idx = n_frames - seam_B + k
            for bname in frame_poses[idx]:
                l_cur, q_cur = frame_poses[idx][bname]
                l_0, q_0 = frame_poses[0][bname]
                frame_poses[idx][bname] = (l_cur.lerp(l_0, w), q_cur.slerp(q_0, w))
        frame_poses[n_frames] = {k: (v[0].copy(), v[1].copy()) for k, v in frame_poses[0].items()}

        # Pass 2: Keyframe all 34 bones, verify & fine-ground seam frames, and collect FULL per-frame QA metrics!
        prev_q: Dict[str, Quaternion] = {}
        hips_x_cm, hips_y_cm, hips_z_cm = [], [], []
        sole_p5_cm, min_foot_z_cm, l_ankle_z_cm, r_ankle_z_cm = [], [], [], []
        max_hand_tw = 0.0

        for f in range(n_frames + 1):
            scene.frame_set(f)
            for pb in ordered:
                loc, q = frame_poses[f][pb.name]
                if pb.name == "Hips":
                    loc = loc + shift_hips_basis
                if pb.name in prev_q and q.dot(prev_q[pb.name]) < 0.0:
                    q = -q
                prev_q[pb.name] = q.copy()
                pb.location = loc
                pb.rotation_quaternion = q
                pb.scale = Vector((1.0, 1.0, 1.0))

            bpy.context.view_layer.update()
            # Re-check seam-blended frames (n_frames-seam_B..n_frames-1) so even 1mm float during loop closure is corrected!
            if n_frames - seam_B <= f < n_frames:
                sz_chk = measure_foot_sole_z(meshes, foot_verts)
                st_p5 = min(sz_chk["Left"][1], sz_chk["Right"][1])
                st_min = min(sz_chk["Left"][0], sz_chk["Right"][0])
                dz_fix = 0.002 - st_p5
                if st_min + dz_fix < -0.002:
                    dz_fix = -0.002 - st_min
                if abs(dz_fix) > 0.0005:
                    m_h = rig.pose.bones["Hips"].matrix.copy()
                    m_h.translation += inv_world.to_3x3() @ Vector((0.0, 0.0, dz_fix))
                    rig.pose.bones["Hips"].matrix = m_h
                    bpy.context.view_layer.update()

            for pb in ordered:
                pb.keyframe_insert("location", frame=f, group=pb.name)
                pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
                pb.keyframe_insert("scale", frame=f, group=pb.name)

            hp = rig.matrix_world @ rig.pose.bones["Hips"].matrix.translation
            lf_p = rig.matrix_world @ rig.pose.bones["LeftFoot"].matrix.translation
            rf_p = rig.matrix_world @ rig.pose.bones["RightFoot"].matrix.translation
            hips_x_cm.append(hp.x * 100.0)
            hips_y_cm.append(hp.y * 100.0)
            hips_z_cm.append(hp.z * 100.0)
            l_ankle_z_cm.append(lf_p.z * 100.0)
            r_ankle_z_cm.append(rf_p.z * 100.0)
            for side in ("Left", "Right"):
                _, tw = extract_swing_twist_y(rig.pose.bones[f"{side}Hand"].rotation_quaternion)
                max_hand_tw = max(max_hand_tw, abs(math.degrees(tw)))
            # Measure sole contact on EVERY frame (fast vectorized numpy!)
            sz = measure_foot_sole_z(meshes, foot_verts)
            sole_p5_cm.append(round(min(sz["Left"][1], sz["Right"][1]) * 100.0, 2))
            min_foot_z_cm.append(round(min(sz["Left"][0], sz["Right"][0]) * 100.0, 2))

        if action.slots:
            rig.animation_data.action_slot = action.slots[0]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for kp in curve.keyframe_points:
                            kp.interpolation = "LINEAR"

        # Export FBX WITH Skinned Mesh (matching export_final_with_skin.py -> exact BindPose in UE5!)
        scene.frame_set(0)
        bpy.ops.object.select_all(action="DESELECT")
        for o in [rig] + meshes:
            o.select_set(True)
        bpy.context.view_layer.objects.active = rig
        fbx_path = MASTER_DIR / f"{act_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            add_leaf_bones=False,
            use_armature_deform_only=False,
            bake_anim=True,
            bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,
            bake_anim_force_startend_keying=True,
            bake_anim_simplify_factor=0.0,
            axis_forward="-Y",
            axis_up="Z",
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_UNITS",
            mesh_smooth_type="FACE",
            path_mode="STRIP",
            embed_textures=False,
        )

        # In-place & Grounding QA checks across ALL frames
        hy = np.array(hips_y_cm)
        hx = np.array(hips_x_cm)
        hz = np.array(hips_z_cm)
        fwd_swing_cm = float(hy.max() - hy.min())
        lat_sway_cm = float(hx.max() - hx.min())
        vert_bob_cm = float(hz.max() - hz.min())
        max_step_y_cm = float(np.max(np.abs(np.diff(hy))))
        seam_err_cm = float(math.hypot(hx[-1] - hx[0], hy[-1] - hy[0]))
        max_sole_p5_cm = float(max(sole_p5_cm))
        max_min_foot_cm = float(max(min_foot_z_cm))
        hips_mean_xy_err_cm = float(math.hypot(float(hx.mean()) - idle_hips_x * 100.0, float(hy.mean()) - idle_hips_y * 100.0))

        clip_info = {
            "label": spec["label"],
            "source_npz": str(spec["npz"]),
            "src_slice_30fps": list(spec["src_slice"]),
            "phase_roll_frames": int(motion["phase_roll_frames"]),
            "fbx_path": str(fbx_path),
            "fps": FPS,
            "frames": [0, n_frames],
            "duration_sec": round(n_frames / float(FPS), 4),
            "source_travel_m": round(float(motion["travel_dist_m"]), 3),
            "natural_walk_speed_cm_s": round(float(motion["natural_speed_cm_s"]), 1),
            "hips_mean_xy_cm": [round(float(hx.mean()), 2), round(float(hy.mean()), 2)],
            "hips_mean_xy_err_vs_idle_cm": round(hips_mean_xy_err_cm, 2),
            "hips_z_range_cm": [round(float(hz.min()), 2), round(float(hz.max()), 2)],
            "hips_z_mean_cm": round(float(hz.mean()), 2),
            "hips_fwd_swing_cm": round(fwd_swing_cm, 2),
            "hips_lat_sway_cm": round(lat_sway_cm, 2),
            "hips_vert_bob_cm": round(vert_bob_cm, 2),
            "max_frame_step_y_cm": round(max_step_y_cm, 3),
            "seam_xy_err_cm": round(seam_err_cm, 4),
            "max_hand_twist_deg": round(max_hand_tw, 2),
            "l_ankle_z_range_cm": [round(float(min(l_ankle_z_cm)), 2), round(float(max(l_ankle_z_cm)), 2)],
            "r_ankle_z_range_cm": [round(float(min(r_ankle_z_cm)), 2), round(float(max(r_ankle_z_cm)), 2)],
            "stance_sole_p5_range_cm": [round(float(min(sole_p5_cm)), 2), round(max_sole_p5_cm, 2)],
            "min_foot_z_range_cm": [round(float(min(min_foot_z_cm)), 2), round(max_min_foot_cm, 2)],
            "gate_pass": (
                fwd_swing_cm < 10.0
                and max_step_y_cm < 2.5
                and seam_err_cm < 0.05
                and max_hand_tw <= 21.0
                and max_sole_p5_cm <= 1.25
                and max_min_foot_cm <= 0.30
                and hips_mean_xy_err_cm <= 1.0
            ),
        }
        report["clips"][act_name] = clip_info
        actions_meta.append((act_name, spec["label"], n_frames))
        print(
            f"[FAT_POLISH] {act_name}: dur={clip_info['duration_sec']}s natSpd={clip_info['natural_walk_speed_cm_s']}cm/s "
            f"roll={clip_info['phase_roll_frames']}f hipsZ={clip_info['hips_z_range_cm']} xyErr={hips_mean_xy_err_cm:.2f}cm "
            f"LA={clip_info['l_ankle_z_range_cm']} RA={clip_info['r_ankle_z_range_cm']} "
            f"soleP5={clip_info['stance_sole_p5_range_cm']} minFootZ={clip_info['min_foot_z_range_cm']} "
            f"fwdSwing={fwd_swing_cm:.2f}cm seam={seam_err_cm:.4f}cm PASS={clip_info['gate_pass']}",
            flush=True,
        )

    # Render textured mesh review tiles before saving master blend (composited by system Python PIL)
    tmp_tiles_dir = MASTER_DIR / "_tmp_preview_frames"
    tiles_manifest = render_review_tiles(rig, meshes, actions_meta, tmp_tiles_dir)
    sheet_png = REVIEW_DIR / "Sheet_FatZombie_3Walks_Blender60fps.png"
    report["review_sheet_png"] = str(sheet_png)
    report["review_tiles_manifest"] = tiles_manifest

    # Save master editable blend with Idle + Attack + Death + 3 new 60fps Walks
    master_blend = MASTER_DIR / "FatZombie_Walks_20261213.blend"
    rig.animation_data.action = bpy.data.actions["A_FatZombie_Walk"]
    scene.frame_start = 0
    scene.frame_end = 102
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    report["master_blend"] = str(master_blend)

    rep_path = PROD_DIR / "blender_polish_report.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[FAT_POLISH] Saved master blend -> {master_blend}", flush=True)
    print(f"[FAT_POLISH] Saved review sheet -> {sheet_png}", flush=True)
    print(f"[FAT_POLISH] Saved report       -> {rep_path}", flush=True)


if __name__ == "__main__":
    main()
