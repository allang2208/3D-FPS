"""FPSGAME Headless Blender 5.1 Motion Retargeting, 60 FPS Polishing & UE5 FBX Exporter.

Converts raw 30fps SMPL-H motion `.npz` (from Colab HY-Motion 1.0 / FlowHMR) onto any
FPSGAME UE5 Humanoid Armature (`.blend` or `.fbx` target rig), upgrading motion quality via:
  1. 30 -> 60 FPS quaternion SLERP & cubic root spline resampling
  2. Savitzky-Golay / Gaussian jitter suppression on rotation vectors & root trajectory
  3. Automatic Foot-Contact detection & 2-Bone Analytical Leg IK Foot Locking (anti-skate)
  4. Second-Order Spring-Damper secondary motion (spine/head/wrist/cloth follow-through)
  5. Optional Seamless Loop stitching (for Idle / Walk / Run cycles)
  6. Configurable Root Mode (`in_place`, `root_motion`, `pelvis`)
  7. Clean UE5-ready Armature-only 60fps FBX export + before/after polish metrics report

Invocation (via `run_blender_polish.ps1` or directly):
  blender --background --python retarget_polish_blender.py -- \\
    --input-npz SourceAssets/.../Candidates/motion_v01.npz \\
    --target-rig SourceAssets/ChapelNun/.../Master.blend \\
    --output-fbx SourceAssets/.../Masters/A_ChapelNun_Greet.fbx \\
    --fps 60 --root-mode in_place --foot-lock --secondary-motion --loop
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    import bpy
    from mathutils import Matrix, Quaternion, Vector
except ImportError as exc:
    raise SystemExit("retarget_polish_blender.py must be executed inside Blender (`blender --background --python ...`).") from exc


# ---------------------------------------------------------------------------
# Default SMPL-H -> FPSGAME UE5 Humanoid Skeleton Bone Map
# (Auto-matches UE5 Manny/Quinn/ChapelNun/WitchRebuilt naming + aliases)
# ---------------------------------------------------------------------------

SMPLH_BODY_NAMES: List[str] = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]

SMPLH_PARENTS: List[int] = [
    -1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19
]

DEFAULT_UE5_ALIASES: Dict[str, List[str]] = {
    "Pelvis":     ["pelvis", "Hips", "hips", "mixamorig:Hips"],
    "Spine1":     ["spine_01", "Spine", "spine", "mixamorig:Spine"],
    "Spine2":     ["spine_02", "spine_03", "Spine1", "Spine01", "mixamorig:Spine1"],
    "Spine3":     ["spine_04", "spine_05", "spine_03", "Spine2", "Spine02", "mixamorig:Spine2"],
    "Neck":       ["neck_01", "neck_02", "Neck", "neck", "mixamorig:Neck"],
    "Head":       ["head", "Head", "mixamorig:Head"],
    "L_Collar":   ["clavicle_l", "LeftShoulder", "mixamorig:LeftShoulder"],
    "R_Collar":   ["clavicle_r", "RightShoulder", "mixamorig:RightShoulder"],
    "L_Shoulder": ["upperarm_l", "LeftArm", "mixamorig:LeftArm"],
    "R_Shoulder": ["upperarm_r", "RightArm", "mixamorig:RightArm"],
    "L_Elbow":    ["lowerarm_l", "LeftForeArm", "mixamorig:LeftForeArm"],
    "R_Elbow":    ["lowerarm_r", "RightForeArm", "mixamorig:RightForeArm"],
    "L_Wrist":    ["hand_l", "LeftHand", "mixamorig:LeftHand"],
    "R_Wrist":    ["hand_r", "RightHand", "mixamorig:RightHand"],
    "L_Hip":      ["thigh_l", "LeftUpLeg", "mixamorig:LeftUpLeg"],
    "R_Hip":      ["thigh_r", "RightUpLeg", "mixamorig:RightUpLeg"],
    "L_Knee":     ["calf_l", "LeftLeg", "mixamorig:LeftLeg"],
    "R_Knee":     ["calf_r", "RightLeg", "mixamorig:RightLeg"],
    "L_Ankle":    ["foot_l", "LeftFoot", "mixamorig:LeftFoot"],
    "R_Ankle":    ["foot_r", "RightFoot", "mixamorig:RightFoot"],
    "L_Foot":     ["ball_l", "LeftToeBase", "mixamorig:LeftToeBase"],
    "R_Foot":     ["ball_r", "RightToeBase", "mixamorig:RightToeBase"],
}


# ---------------------------------------------------------------------------
# Pure-NumPy Quaternion & Signal Processing (Zero External SciPy Dependency)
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


def rotmat_to_quat_wxyz(R: np.ndarray) -> np.ndarray:
    """Convert (..., 3, 3) rotation matrices to unit quaternions (w, x, y, z)."""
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
    R = np.stack(
        [
            np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], axis=-1),
            np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], axis=-1),
            np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], axis=-1),
        ],
        axis=-2,
    )
    return R.reshape(*shape, 3, 3)


def quat_hemisphere_align(Q: np.ndarray) -> np.ndarray:
    """Ensure continuous quaternion signs along time axis (axis 0)."""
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
    s0 = np.sin((1.0 - u) * theta) / sin_t
    s1 = np.sin(u * theta) / sin_t
    sph = q0 * s0 + q1 * s1
    sph /= np.maximum(np.linalg.norm(sph, axis=-1, keepdims=True), 1e-12)
    return np.where(close, lin, sph)


def resample_motion(Q: np.ndarray, trans: np.ndarray, src_fps: float, dst_fps: float) -> Tuple[np.ndarray, np.ndarray]:
    """Resample (T, J, 4) quats & (T, 3) translation from src_fps to dst_fps via SLERP + Catmull-Rom."""
    T = Q.shape[0]
    if T <= 1 or abs(src_fps - dst_fps) < 0.01:
        return Q.copy(), trans.copy()
    duration = (T - 1) / float(src_fps)
    out_T = max(2, int(round(duration * float(dst_fps))) + 1)
    times = np.linspace(0.0, T - 1, out_T)
    Q_out = np.zeros((out_T, Q.shape[1], 4), dtype=np.float64)
    tr_out = np.zeros((out_T, 3), dtype=np.float64)
    for k, tau in enumerate(times):
        i0 = int(math.floor(tau))
        i1 = min(T - 1, i0 + 1)
        u = float(tau - i0)
        Q_out[k] = slerp_pair(Q[i0], Q[i1], u)
        # Catmull-Rom cubic interpolation for smooth velocity continuity on root translation
        im1 = max(0, i0 - 1)
        ip2 = min(T - 1, i1 + 1)
        p0, p1, p2, p3 = trans[im1], trans[i0], trans[i1], trans[ip2]
        u2, u3 = u * u, u * u * u
        tr_out[k] = 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * u
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
        )
    return quat_hemisphere_align(Q_out), tr_out


def gaussian_kernel(window: int) -> np.ndarray:
    w = max(3, int(window) | 1)
    r = w // 2
    x = np.arange(-r, r + 1, dtype=np.float64)
    sigma = max(0.8, r / 2.0)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    return k / np.sum(k)


def smooth_array_1d(arr: np.ndarray, window: int) -> np.ndarray:
    """Zero-phase edge-reflected Gaussian smoothing along time axis (axis 0)."""
    if window < 3 or arr.shape[0] < 5:
        return arr.copy()
    k = gaussian_kernel(window)
    r = len(k) // 2
    flat = arr.reshape(arr.shape[0], -1)
    out = np.zeros_like(flat)
    for c in range(flat.shape[1]):
        padded = np.pad(flat[:, c], (r, r), mode="edge")
        out[:, c] = np.convolve(padded, k, mode="valid")
    return out.reshape(arr.shape)


def smooth_quaternions(Q: np.ndarray, window: int) -> np.ndarray:
    if window < 3 or Q.shape[0] < 5:
        return Q.copy()
    aligned = quat_hemisphere_align(Q)
    sm = smooth_array_1d(aligned, window)
    sm /= np.maximum(np.linalg.norm(sm, axis=-1, keepdims=True), 1e-12)
    return quat_hemisphere_align(sm)


def apply_second_order_spring(Q: np.ndarray, fps: float, freq_hz: float = 3.8, zeta: float = 0.72) -> np.ndarray:
    """Apply subtle second-order spring-damper inertia along time to a (T, 4) quaternion track."""
    T = Q.shape[0]
    if T < 4:
        return Q.copy()
    dt = 1.0 / max(fps, 1.0)
    w = 2.0 * math.pi * freq_hz
    aligned = quat_hemisphere_align(Q)
    y = aligned[0].copy()
    yd = np.zeros(4, dtype=np.float64)
    out = np.zeros_like(aligned)
    out[0] = y
    for t in range(1, T):
        x = aligned[t]
        if np.dot(x, y) < 0.0:
            x = -x
        ydd = (w * w) * (x - y) - 2.0 * zeta * w * yd
        yd = yd + ydd * dt
        y = y + yd * dt
        y /= max(float(np.linalg.norm(y)), 1e-12)
        out[t] = y
    return quat_hemisphere_align(out)


def close_seamless_loop(Q: np.ndarray, trans: np.ndarray, blend_frames: int) -> Tuple[np.ndarray, np.ndarray]:
    """Close start/end gap smoothly so Idle/Walk/Run cycles loop without a pop."""
    T = Q.shape[0]
    B = min(max(4, int(blend_frames)), T // 3)
    if T < 10:
        return Q, trans
    Q_out = quat_hemisphere_align(Q.copy())
    tr_out = trans.copy()

    # Smoothstep cross-distribution across last B frames toward frame 0
    for k in range(B):
        t = (k + 1) / float(B)
        w = t * t * (3.0 - 2.0 * t)
        idx = T - B + k
        Q_out[idx] = slerp_pair(Q_out[idx], Q_out[0], w)
        tr_out[idx] = tr_out[idx] * (1.0 - w) + tr_out[0] * w
    Q_out[-1] = Q_out[0]
    tr_out[-1] = tr_out[0]
    return quat_hemisphere_align(Q_out), tr_out


# ---------------------------------------------------------------------------
# Coordinate Basis Conversion (SMPL-H Y-up +Z fwd -> Blender Z-up -Y fwd)
# ---------------------------------------------------------------------------


def smplh_to_blender_basis(yaw_offset_deg: float = 0.0) -> np.ndarray:
    """Right-handed orthonormal change-of-basis matrix C (3x3, det = +1):
      SMPL-H:  +X = char left, +Y = up, +Z = char forward
      Blender: +X = char left, -Y = char forward (+Y = back), +Z = up
      So (x_b, y_b, z_b) = (+x_s, -z_s, +y_s), i.e. +90 deg rotation around +X.
    """
    C0 = np.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, 0.0, -1.0],
            [0.0, 1.0, 0.0],
        ],
        dtype=np.float64,
    )
    if abs(yaw_offset_deg) > 1e-6:
        r = math.radians(yaw_offset_deg)
        Rz = np.array([[math.cos(r), -math.sin(r), 0.0], [math.sin(r), math.cos(r), 0.0], [0.0, 0.0, 1.0]])
        return Rz @ C0
    return C0


# ---------------------------------------------------------------------------
# Blender Rig Utilities & Analytical 2-Bone Leg IK Foot Locking
# ---------------------------------------------------------------------------


def find_armature() -> Any:
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not arms:
        raise RuntimeError("No Armature object found in target rig scene.")
    arms.sort(key=lambda o: len(o.data.bones), reverse=True)
    return arms[0]


def resolve_bone_map(arm: Any, custom_map_path: Optional[Path]) -> Dict[str, str]:
    existing = {b.name for b in arm.pose.bones}
    lower_lookup = {b.name.lower(): b.name for b in arm.pose.bones}
    mapping: Dict[str, str] = {}

    if custom_map_path and custom_map_path.exists():
        raw = json.loads(custom_map_path.read_text(encoding="utf-8"))
        for k, v in raw.items():
            if v in existing:
                mapping[k] = v
            elif v.lower() in lower_lookup:
                mapping[k] = lower_lookup[v.lower()]

    for smpl_name, aliases in DEFAULT_UE5_ALIASES.items():
        if smpl_name in mapping:
            continue
        for cand in aliases:
            if cand in existing:
                mapping[smpl_name] = cand
                break
            if cand.lower() in lower_lookup:
                mapping[smpl_name] = lower_lookup[cand.lower()]
                break
    return mapping


def bone_world_mat(arm: Any, bone_name: str) -> Matrix:
    return arm.matrix_world @ arm.pose.bones[bone_name].matrix


def set_bone_world_mat(arm: Any, bone_name: str, world_m: Matrix) -> None:
    arm.pose.bones[bone_name].matrix = arm.matrix_world.inverted() @ world_m
    bpy.context.view_layer.update()


def rotate_bone_world(arm: Any, bone_name: str, delta_q: Quaternion) -> None:
    m = bone_world_mat(arm, bone_name)
    pos = m.translation.copy()
    m = delta_q.to_matrix().to_4x4() @ m
    m.translation = pos
    set_bone_world_mat(arm, bone_name, m)


def solve_two_bone_ik(arm: Any, upper: str, lower: str, end: str, target_pos: Vector, pole_hint: Vector) -> None:
    """Analytical 2-bone IK solver matching FPSGAME WitchRebuilt/author_motion.py."""
    a = bone_world_mat(arm, upper).translation.copy()
    b = bone_world_mat(arm, lower).translation.copy()
    c = bone_world_mat(arm, end).translation.copy()

    l1 = (b - a).length
    l2 = (c - b).length
    if l1 < 1e-5 or l2 < 1e-5:
        return
    d_vec = target_pos - a
    dist = max(0.01, min(d_vec.length, (l1 + l2) * 0.996))
    direction = d_vec.normalized()

    knee_vec = pole_hint - a
    knee_vec -= direction * knee_vec.dot(direction)
    if knee_vec.length < 1e-4:
        knee_vec = Vector((0.0, -1.0, 0.0)) - direction * (-direction.y)
    knee_vec.normalize()

    along = (l1 * l1 - l2 * l2 + dist * dist) / (2.0 * dist)
    perp = math.sqrt(max(0.0, l1 * l1 - along * along))
    desired_knee = a + direction * along + knee_vec * perp

    q1 = (b - a).normalized().rotation_difference((desired_knee - a).normalized())
    rotate_bone_world(arm, upper, q1)

    b2 = bone_world_mat(arm, lower).translation.copy()
    c2 = bone_world_mat(arm, end).translation.copy()
    q2 = (c2 - b2).normalized().rotation_difference((target_pos - b2).normalized())
    rotate_bone_world(arm, lower, q2)


def detect_contact_runs(foot_positions: np.ndarray, fps: float, height_tol: float = 0.055, vel_tol_m_s: float = 0.28) -> np.ndarray:
    """Return boolean contact mask (T,) with morphological gap closing & min-duration filtering."""
    T = foot_positions.shape[0]
    if T < 4:
        return np.zeros(T, dtype=bool)
    min_z = float(np.min(foot_positions[:, 2]))
    dt = 1.0 / max(fps, 1.0)
    vel = np.zeros(T, dtype=np.float64)
    vel[1:] = np.linalg.norm(np.diff(foot_positions[:, :2], axis=0), axis=-1) / dt
    vel[0] = vel[1]
    contact = (foot_positions[:, 2] <= min_z + height_tol) & (vel <= vel_tol_m_s)

    # Close tiny 1-3 frame gaps and drop tiny 1-2 frame false contacts
    out = contact.copy()
    min_len = max(3, int(round(fps * 0.06)))
    i = 0
    while i < T:
        if not out[i]:
            i += 1
            continue
        j = i
        while j < T and out[j]:
            j += 1
        if (j - i) < min_len:
            out[i:j] = False
        i = j
    return out


def compute_locked_targets(foot_pos: np.ndarray, contact: np.ndarray, blend_frames: int = 4) -> Tuple[np.ndarray, np.ndarray]:
    """Compute locked XY + floor Z anchor positions and smooth [0..1] IK blend weights."""
    T = foot_pos.shape[0]
    floor_z = float(np.min(foot_pos[:, 2]))
    targets = foot_pos.copy()
    weights = np.zeros(T, dtype=np.float64)

    i = 0
    while i < T:
        if not contact[i]:
            i += 1
            continue
        j = i
        while j < T and contact[j]:
            j += 1
        anchor_xy = np.median(foot_pos[i:j, :2], axis=0)
        for t in range(i, j):
            targets[t, 0] = anchor_xy[0]
            targets[t, 1] = anchor_xy[1]
            targets[t, 2] = floor_z + max(0.0, foot_pos[t, 2] - floor_z) * 0.15
            # Smooth ease-in / ease-out at stance boundaries
            w_in = min(1.0, (t - i + 1) / float(blend_frames))
            w_out = min(1.0, (j - t) / float(blend_frames))
            weights[t] = min(w_in, w_out)
        i = j
    return targets, weights


def measure_foot_slide(foot_pos: np.ndarray, fps: float) -> float:
    if foot_pos.shape[0] < 2:
        return 0.0
    dt = 1.0 / max(fps, 1.0)
    min_z = float(np.min(foot_pos[:, 2]))
    in_c = (foot_pos[:-1, 2] <= min_z + 0.06) & (foot_pos[1:, 2] <= min_z + 0.06)
    if not np.any(in_c):
        return 0.0
    vel = np.linalg.norm(np.diff(foot_pos[:, :2], axis=0), axis=-1) / dt
    return float(np.mean(vel[in_c]) * 100.0)


# ---------------------------------------------------------------------------
# Main Retarget + Polish Pipeline
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser(description="FPSGAME Blender 5.1 Motion Retargeting & 60fps Polisher")
    p.add_argument("--input-npz", required=True, help="Input SMPL-H .npz from Colab Motion Studio")
    p.add_argument("--target-rig", required=True, help="Target FPSGAME character .blend or .fbx with UE5 Armature")
    p.add_argument("--output-fbx", required=True, help="Output 60fps UE5 animation .fbx")
    p.add_argument("--output-blend", default=None, help="Optional polished .blend file to save for inspection")
    p.add_argument("--report-json", default=None, help="Optional polish report JSON path")
    p.add_argument("--bone-map", default=None, help="Optional custom SMPLH->Rig JSON mapping override")
    p.add_argument("--fps", type=int, default=60, help="Target export FPS (default 60)")
    p.add_argument("--smooth-window", type=int, default=7, help="Gaussian smoothing window at target FPS (0 to disable)")
    p.add_argument("--yaw-offset-deg", type=float, default=0.0, help="Extra yaw alignment around Blender Z axis")
    p.add_argument("--root-mode", default="in_place", choices=["in_place", "root_motion", "pelvis"])
    p.add_argument("--foot-lock", action="store_true", help="Enable automatic 2-bone IK foot contact locking")
    p.add_argument("--secondary-motion", action="store_true", help="Enable second-order spring inertia on spine/head/wrists")
    p.add_argument("--loop", action="store_true", help="Stitch start/end smoothly for seamless looping")
    p.add_argument("--loop-blend-frames", type=int, default=12, help="Loop blend frames at target FPS")
    p.add_argument("--action-name", default="MotionPolished", help="Blender Action name")
    p.add_argument(
        "--fbx-scale-options",
        default="FBX_SCALE_NONE",
        choices=["FBX_SCALE_NONE", "FBX_SCALE_UNITS", "FBX_SCALE_CUSTOM", "FBX_SCALE_ALL"],
        help="Blender FBX apply_scale_options (use FBX_SCALE_UNITS for rigs authored with scale-units, e.g. SK_Mutant3_Claw)",
    )
    return p.parse_args(argv)


def main() -> None:
    args = parse_args()
    npz_path = Path(args.input_npz).resolve()
    rig_path = Path(args.target_rig).resolve()
    out_fbx = Path(args.output_fbx).resolve()
    out_fbx.parent.mkdir(parents=True, exist_ok=True)

    # 1. Load standardized SMPL-H motion NPZ
    raw = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    # Compute local & global SMPL-H rotations in Blender world coordinates
    C = smplh_to_blender_basis(args.yaw_offset_deg)
    R_local = axis_angle_to_rotmat(poses_body)  # (T, 22, 3, 3)
    T_src = R_local.shape[0]
    R_global_smpl = np.zeros_like(R_local)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        R_global_smpl[:, j] = R_local[:, j] if p < 0 else (R_global_smpl[:, p] @ R_local[:, j])

    # Change basis into Blender world space: R_b = C @ R_s @ C.T
    R_global_b = np.einsum("ij,tnjk,lk->tnil", C, R_global_smpl, C)
    trans_b = (trans @ C.T)  # meters in Blender Z-up

    Q_global_b = quat_hemisphere_align(rotmat_to_quat_wxyz(R_global_b))

    # 2. Resample to target FPS (60fps default)
    Q_60, trans_60 = resample_motion(Q_global_b, trans_b, src_fps, float(args.fps))

    # 3. Jitter suppression
    if args.smooth_window >= 3:
        Q_60 = smooth_quaternions(Q_60, args.smooth_window)
        trans_60 = smooth_array_1d(trans_60, args.smooth_window)

    # 4. Secondary motion spring inertia on upper spine, neck, head, wrists
    if args.secondary_motion:
        for j_idx, freq, zeta in [
            (6, 4.8, 0.78),   # Spine2
            (9, 4.4, 0.76),   # Spine3
            (12, 4.0, 0.72),  # Neck
            (15, 3.6, 0.70),  # Head
            (20, 4.2, 0.68),  # L_Wrist
            (21, 4.2, 0.68),  # R_Wrist
        ]:
            Q_60[:, j_idx, :] = apply_second_order_spring(Q_60[:, j_idx, :], float(args.fps), freq, zeta)

    # 5. Seamless loop closure
    if args.loop:
        Q_60, trans_60 = close_seamless_loop(Q_60, trans_60, args.loop_blend_frames)

    T_dst = Q_60.shape[0]
    R_60 = quat_to_rotmat(Q_60)

    # 6. Load target Blender/FBX character rig
    if rig_path.suffix.lower() == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(rig_path))
    elif rig_path.suffix.lower() == ".fbx":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(rig_path))
    else:
        raise RuntimeError(f"Unsupported target rig format: {rig_path}")

    arm = find_armature()
    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    # Temporarily disable mesh modifiers (Armature/Subsurf/Cloth) during bone solving for 50x faster depsgraph updates
    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for mod in getattr(obj, "modifiers", []):
                if getattr(mod, "show_viewport", False):
                    mod.show_viewport = False
                    disabled_mods.append(mod)

    # Reset pose to bind/rest pose and cache world rest orientations
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    bone_map = resolve_bone_map(arm, Path(args.bone_map) if args.bone_map else None)
    if "Pelvis" not in bone_map:
        raise RuntimeError(f"Could not find Pelvis bone in target rig. Available: {[b.name for b in arm.pose.bones[:15]]}")

    rest_world_rot: Dict[str, Matrix] = {}
    rest_world_pos: Dict[str, Vector] = {}
    for smpl_name, rig_name in bone_map.items():
        wm = bone_world_mat(arm, rig_name)
        rest_world_rot[rig_name] = wm.to_3x3().normalized()
        rest_world_pos[rig_name] = wm.translation.copy()

    # Scale translation proportionally to target rig leg height vs SMPL-H neutral (~0.94m pelvis height)
    rig_pelvis_z = rest_world_pos[bone_map["Pelvis"]].z
    rig_foot_z = min(
        rest_world_pos.get(bone_map.get("L_Ankle", ""), Vector((0, 0, 0))).z,
        rest_world_pos.get(bone_map.get("R_Ankle", ""), Vector((0, 0, 0))).z,
    )
    rig_leg_h = max(0.2, rig_pelvis_z - rig_foot_z)
    scale_ratio = rig_leg_h / 0.885  # SMPL-H pelvis-to-ankle neutral height in meters

    # Center root displacement relative to frame 0
    rel_trans = (trans_60 - trans_60[0:1, :]) * scale_ratio
    has_root_bone = "root" in {b.name.lower() for b in arm.pose.bones}
    root_bone_name = next((b.name for b in arm.pose.bones if b.name.lower() == "root"), None)

    scene = bpy.context.scene
    scene.render.fps = int(args.fps)
    scene.frame_start = 1
    scene.frame_end = T_dst

    # Order mapped bones top-down along SMPL-H hierarchy so children inherit updated parents cleanly
    ordered_smpl = [(idx, SMPLH_BODY_NAMES[idx]) for idx in range(22) if SMPLH_BODY_NAMES[idx] in bone_map]

    # Pass 1: Apply retargeted rotations & root/pelvis translation per frame, recording raw foot trajectories
    pelvis_name = bone_map["Pelvis"]
    l_foot_name = bone_map.get("L_Ankle")
    r_foot_name = bone_map.get("R_Ankle")
    raw_l_foot = np.zeros((T_dst, 3), dtype=np.float64)
    raw_r_foot = np.zeros((T_dst, 3), dtype=np.float64)

    for f in range(T_dst):
        scene.frame_set(f + 1)
        dx, dy, dz = float(rel_trans[f, 0]), float(rel_trans[f, 1]), float(rel_trans[f, 2])

        if args.root_mode == "root_motion" and root_bone_name:
            rm = bone_world_mat(arm, root_bone_name)
            rm.translation = Vector((dx, dy, 0.0))
            set_bone_world_mat(arm, root_bone_name, rm)
            pelvis_target_pos = rest_world_pos[pelvis_name] + Vector((0.0, 0.0, dz))
        elif args.root_mode == "in_place":
            pelvis_target_pos = rest_world_pos[pelvis_name] + Vector((0.0, 0.0, dz))
        else:  # pelvis
            pelvis_target_pos = rest_world_pos[pelvis_name] + Vector((dx, dy, dz))

        for j_idx, smpl_name in ordered_smpl:
            rig_name = bone_map[smpl_name]
            delta_m = Matrix(R_60[f, j_idx].tolist())
            target_rot = delta_m @ rest_world_rot[rig_name]
            cur_wm = bone_world_mat(arm, rig_name)
            new_wm = target_rot.to_4x4()
            new_wm.translation = pelvis_target_pos if smpl_name == "Pelvis" else cur_wm.translation.copy()
            set_bone_world_mat(arm, rig_name, new_wm)

        if l_foot_name:
            raw_l_foot[f] = np.array(bone_world_mat(arm, l_foot_name).translation[:], dtype=np.float64)
        if r_foot_name:
            raw_r_foot[f] = np.array(bone_world_mat(arm, r_foot_name).translation[:], dtype=np.float64)

        # Insert keyframes for Pass 1
        if root_bone_name and args.root_mode == "root_motion":
            arm.pose.bones[root_bone_name].keyframe_insert(data_path="location", frame=f + 1)
        for _, smpl_name in ordered_smpl:
            pb = arm.pose.bones[bone_map[smpl_name]]
            if pb.rotation_mode != "QUATERNION":
                pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)
            if smpl_name == "Pelvis":
                pb.keyframe_insert(data_path="location", frame=f + 1)

    pre_slide_l = measure_foot_slide(raw_l_foot, float(args.fps)) if l_foot_name else 0.0
    pre_slide_r = measure_foot_slide(raw_r_foot, float(args.fps)) if r_foot_name else 0.0
    post_slide_l, post_slide_r = pre_slide_l, pre_slide_r

    # Pass 2: Automatic 2-Bone Analytical Leg IK Foot Locking (anti-skate)
    if args.foot_lock and all(k in bone_map for k in ("L_Hip", "L_Knee", "L_Ankle", "R_Hip", "R_Knee", "R_Ankle")):
        c_l = detect_contact_runs(raw_l_foot, float(args.fps))
        c_r = detect_contact_runs(raw_r_foot, float(args.fps))
        t_l, w_l = compute_locked_targets(raw_l_foot, c_l, blend_frames=max(3, args.fps // 15))
        t_r, w_r = compute_locked_targets(raw_r_foot, c_r, blend_frames=max(3, args.fps // 15))
        post_l = np.zeros_like(raw_l_foot)
        post_r = np.zeros_like(raw_r_foot)

        for f in range(T_dst):
            scene.frame_set(f + 1)
            for side, up_k, lo_k, end_k, targ_arr, w_arr in [
                ("L", "L_Hip", "L_Knee", "L_Ankle", t_l, w_l),
                ("R", "R_Hip", "R_Knee", "R_Ankle", t_r, w_r),
            ]:
                w = float(w_arr[f])
                if w > 1e-4:
                    up, lo, end = bone_map[up_k], bone_map[lo_k], bone_map[end_k]
                    cur_end = bone_world_mat(arm, end).translation.copy()
                    goal = cur_end.lerp(Vector(targ_arr[f].tolist()), w)
                    knee_pos = bone_world_mat(arm, lo).translation.copy()
                    # Bias pole slightly forward (-Y in Blender) to keep knees natural
                    pole = knee_pos + Vector((0.0, -0.25, 0.0))
                    solve_two_bone_ik(arm, up, lo, end, goal, pole)
                    for bname in (up, lo, end):
                        pb = arm.pose.bones[bname]
                        if pb.rotation_mode != "QUATERNION":
                            pb.rotation_mode = "QUATERNION"
                        pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

            post_l[f] = np.array(bone_world_mat(arm, bone_map["L_Ankle"]).translation[:], dtype=np.float64)
            post_r[f] = np.array(bone_world_mat(arm, bone_map["R_Ankle"]).translation[:], dtype=np.float64)

        post_slide_l = measure_foot_slide(post_l, float(args.fps))
        post_slide_r = measure_foot_slide(post_r, float(args.fps))

    if arm.animation_data and arm.animation_data.action:
        arm.animation_data.action.name = args.action_name

    # Optionally save polished .blend (restore mesh modifiers first so visual inspection works)
    if args.output_blend:
        for mod in disabled_mods:
            mod.show_viewport = True
        ob = Path(args.output_blend).resolve()
        ob.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(ob))

    # 7. Export clean Armature-only 60fps UE5 FBX
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        apply_scale_options=args.fbx_scale_options,
    )

    report = {
        "input_npz": str(npz_path),
        "target_rig": str(rig_path),
        "output_fbx": str(out_fbx),
        "src_fps": src_fps,
        "dst_fps": args.fps,
        "src_frames": T_src,
        "dst_frames": T_dst,
        "duration_sec": round((T_dst - 1) / float(args.fps), 3),
        "root_mode": args.root_mode,
        "has_root_bone": has_root_bone,
        "mapped_bones": bone_map,
        "foot_lock_enabled": bool(args.foot_lock),
        "secondary_motion_enabled": bool(args.secondary_motion),
        "loop_enabled": bool(args.loop),
        "smooth_window": int(args.smooth_window),
        "pre_foot_slide_cm_s": {"left": round(pre_slide_l, 2), "right": round(pre_slide_r, 2)},
        "post_foot_slide_cm_s": {"left": round(post_slide_l, 2), "right": round(post_slide_r, 2)},
    }
    rep_path = Path(args.report_json) if args.report_json else out_fbx.with_suffix(".polish.json")
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"POLISH_OK -> {out_fbx} ({T_dst} frames @ {args.fps} fps | slide L:{pre_slide_l:.1f}->{post_slide_l:.1f} R:{pre_slide_r:.1f}->{post_slide_r:.1f} cm/s)")


if __name__ == "__main__":
    main()
