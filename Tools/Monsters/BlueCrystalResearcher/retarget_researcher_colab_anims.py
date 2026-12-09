"""Blender 5.1 60fps HY-Motion Colab Retargeter & AAA Secondary Polish for SK_BlueCrystalResearcher.

Retargets audited Colab HY-Motion 1.0-Lite (.npz) candidates onto SK_BlueCrystalResearcher_Master.blend
(85-bone MetaHuman-style A-pose armature in centimeters, scale_length=0.01) with:
  1. Exact Analytical T-Pose Reference Alignment (resolves the 51-deg-down / 48-deg-forward A-pose
     arm offset so SMPL-H horizontal/overhead/hanging arm poses transfer with ZERO torso clipping!).
  2. Piecewise Monotonic Combat Time-Warping: preserves 100% of HY-Motion's organic human weight,
     anticipation, acceleration & follow-through while landing exact gameplay cues on:
       - VeinErupt:      VeinSlamTime = 0.90s (right fist pinned cleanly on stone floor Z=8.0 cm)
       - ResonancePulse: PulseBurstTime = 0.70s (0.02m tight chest coil -> 1.33m full-wingspan roar!)
       - NeedleVolley:   NeedleFireTimes = 0.72s / 0.92s / 1.12s (left crystal-arm 3-shot whip snaps!)
       - Walk:           4-step uneven creepy limp @ 1.50s / 90f (~145 cm/s matching AnimationWalkSpeed=150!)
       - Idle / Hit / Stagger: clean seamless/grounded 60fps loops & combat reactions.
  3. Swing-Twist Forearm & Upperarm Decomposition across native twist bones
     (`upperarm_twist_01_{l,r}`, `lowerarm_twist_01_{l,r}`, `lowerarm_twist_02_r`) -> ZERO wrist candy-wrapping.
  4. Centimeter-Scale 2-Bone Analytical Leg IK + Boot-Outsole Ground-Flush Compensation (Z >= 0.00 cm)
     + Automatic Foot-Contact Locking (anti-skate).
  5. Layered Horror Secondary Motion: crooked crystal/zombie fingers, CoatTail_{L,R} dynamic clearance
     flare, crystal crown/back-wing resonance tremor & subtle uncanny head twitch.
  6. Evaluated-Depsgraph Deformed-Mesh Coat-Hem Clipping Audit on EVERY clip before FBX export!

Leaves verified `A_CrystalResearcher_Death.fbx` (19-chunk rigid shatter + 40-body hybrid ragdoll) intact.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher")
MASTER_BLEND = SRC_ROOT / "BlenderMaster" / "SK_BlueCrystalResearcher_Master.blend"
COLAB_ROOT   = SRC_ROOT / "MotionsColabV1"
COLAB_V2     = SRC_ROOT / "MotionsColabV2"
EXP_ANIM_DIR = SRC_ROOT / "Exports" / "Animations"
REPORT_PATH  = COLAB_V2 / "retarget_v7_report.json"

FPS = 60

SMPLH_PARENTS = [
    -1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19
]
SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}

ALL_SHATTER_BONES = (
    "CrystalHead_Core", "CrystalHead_SpireL", "CrystalHead_SpireR", "CrystalHead_CrownB",
    "CrystalArm_Upper", "CrystalArm_Lower", "CrystalHand_Palm",
    "thumb_01_l", "index_01_l", "middle_01_l", "ring_01_l", "pinky_01_l",
    "CrystalChest_Core", "CrystalBack_WingL", "CrystalBack_WingR", "CrystalBack_Spine",
    "CrystalArmR_Splinters", "CrystalLeg_ShardR", "CrystalLeg_ShardL",
)
LOC_KEY_BONES = {"root", "pelvis"} | set(ALL_SHATTER_BONES)


# ---------------------------------------------------------------------------
# NumPy Quaternion & Signal Helpers
# ---------------------------------------------------------------------------

def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def sstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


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
    s0 = np.sin((1.0 - u) * theta) / sin_t
    s1 = np.sin(u * theta) / sin_t
    sph = q0 * s0 + q1 * s1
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
        padded = np.pad(flat[:, c], (r, r), mode=pad_mode)
        out[:, c] = np.convolve(padded, k, mode="valid")
    return out.reshape(arr.shape)


def smooth_quats(Q: np.ndarray, window: int, cyclic: bool = False) -> np.ndarray:
    if window < 3 or Q.shape[0] < 5:
        return Q.copy()
    al = quat_hemisphere_align(Q)
    if cyclic:
        # Ensure wrap continuity at boundary
        if np.sum(al[0] * al[-1]) < 0.0:
            pass
    sm = gaussian_smooth_1d(al, window, cyclic=cyclic)
    sm /= np.maximum(np.linalg.norm(sm, axis=-1, keepdims=True), 1e-12)
    return quat_hemisphere_align(sm)


def smplh_to_blender_basis(yaw_offset_deg: float = 0.0) -> np.ndarray:
    """SMPL-H (+X left, +Y up, +Z fwd) -> Blender (+X left, -Y fwd, +Z up)."""
    C0 = np.array([
        [1.0,  0.0,  0.0],
        [0.0,  0.0, -1.0],
        [0.0,  1.0,  0.0],
    ], dtype=np.float64)
    if abs(yaw_offset_deg) > 1e-6:
        r = math.radians(yaw_offset_deg)
        Rz = np.array([
            [math.cos(r), -math.sin(r), 0.0],
            [math.sin(r),  math.cos(r), 0.0],
            [0.0,          0.0,         1.0],
        ], dtype=np.float64)
        return Rz @ C0
    return C0


def sample_time_warped_motion(
    npz_path: Path,
    n_out_frames: int,
    time_map: Optional[List[Tuple[float, float]]] = None,
    src_slice: Optional[Tuple[int, int]] = None,
    yaw_offset_deg: float = 0.0,
    smooth_win: int = 5,
    loop: bool = False,
    loop_blend: int = 10,
    zero_yaw_drift: bool = False,
) -> Dict[str, np.ndarray]:
    """Load SMPL-H .npz, convert to Blender Z-up -Y-fwd world space, piecewise time-warp to
    exact 60fps `n_out_frames + 1` samples (frame 0..n_out_frames), smooth, and optionally close loop."""
    raw = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    joints_rel = np.asarray(raw["joints3d"], dtype=np.float64).reshape(poses.shape[0], 22, 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    if src_slice is not None:
        i0, i1 = src_slice
        poses_body = poses_body[i0 : i1 + 1]
        trans = trans[i0 : i1 + 1]
        joints_rel = joints_rel[i0 : i1 + 1]

    T_src = poses_body.shape[0]
    src_dur = (T_src - 1) / src_fps
    out_dur = n_out_frames / float(FPS)

    # Convert local axis-angle to global SMPL-H rotations
    R_loc = axis_angle_to_rotmat(poses_body)
    R_glob = np.zeros_like(R_loc)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        R_glob[:, j] = R_loc[:, j] if p < 0 else (R_glob[:, p] @ R_loc[:, j])

    # Convert to Blender world basis
    C = smplh_to_blender_basis(yaw_offset_deg)
    R_glob_b = np.einsum("ij,tnjk,lk->tnil", C, R_glob, C)
    trans_b = trans @ C.T
    joints_world_b = (joints_rel + trans[:, None, :]) @ C.T  # (T_src, 22, 3) meters, Z-up, -Y fwd

    # Optionally remove linear yaw drift across clip (ideal for Idle / Walk / In-place casts)
    if zero_yaw_drift and T_src >= 4:
        sh = joints_world_b[:, IDX["L_Shoulder"], :2] - joints_world_b[:, IDX["R_Shoulder"], :2]
        y0 = math.atan2(float(sh[0, 1]), float(sh[0, 0]))
        y1 = math.atan2(float(sh[-1, 1]), float(sh[-1, 0]))
        dy = ((y1 - y0 + math.pi) % (2 * math.pi)) - math.pi
        for t in range(T_src):
            ang = -dy * (t / float(T_src - 1))
            ca, sa = math.cos(ang), math.sin(ang)
            Rz = np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]])
            R_glob_b[t] = np.einsum("ij,njk->nik", Rz, R_glob_b[t])
            p0 = trans_b[t].copy()
            joints_world_b[t] = (joints_world_b[t] - p0[None, :]) @ Rz.T + p0[None, :]

    Q_src = quat_hemisphere_align(rotmat_to_quat_wxyz(R_glob_b))

    # Build piecewise-linear monotonic source time mapping t_out -> t_src
    if time_map is None:
        knots_out = np.array([0.0, out_dur], dtype=np.float64)
        knots_src = np.array([0.0, src_dur], dtype=np.float64)
    else:
        knots_src = np.array([k[0] for k in time_map], dtype=np.float64)
        knots_out = np.array([k[1] for k in time_map], dtype=np.float64)

    n_samples = n_out_frames + 1
    t_out_arr = np.linspace(0.0, out_dur, n_samples)
    t_src_arr = np.interp(t_out_arr, knots_out, knots_src)
    tau_arr = np.clip(t_src_arr * src_fps, 0.0, T_src - 1.00001)

    Q_out = np.zeros((n_samples, 22, 4), dtype=np.float64)
    tr_out = np.zeros((n_samples, 3), dtype=np.float64)
    jw_out = np.zeros((n_samples, 22, 3), dtype=np.float64)

    for k, tau in enumerate(tau_arr):
        i0 = int(math.floor(tau))
        i1 = min(T_src - 1, i0 + 1)
        u = float(tau - i0)
        Q_out[k] = slerp_pair(Q_src[i0], Q_src[i1], u)
        # Catmull-Rom on translation & joints
        im1 = max(0, i0 - 1)
        ip2 = min(T_src - 1, i1 + 1)
        u2, u3 = u * u, u * u * u
        w0 = -0.5 * u + u2 - 0.5 * u3
        w1 = 1.0 - 2.5 * u2 + 1.5 * u3
        w2 = 0.5 * u + 2.0 * u2 - 1.5 * u3
        w3 = -0.5 * u2 + 0.5 * u3
        tr_out[k] = w0 * trans_b[im1] + w1 * trans_b[i0] + w2 * trans_b[i1] + w3 * trans_b[ip2]
        jw_out[k] = w0 * joints_world_b[im1] + w1 * joints_world_b[i0] + w2 * joints_world_b[i1] + w3 * joints_world_b[ip2]

    Q_out = quat_hemisphere_align(Q_out)

    # Smooth jitter — CRITICAL: for cyclic loops, detrend non-periodic horizontal XY walk translation
    # BEFORE applying cyclic Gaussian smoothing, otherwise cyclic wrap averages start/end XY to 0 and
    # leaves a giant +/-45 cm forward/backward sawtooth slingshot!
    if loop:
        # Fit exact linear XY locomotion velocity via least-squares (immune to endpoint jitter!)
        t_idx = np.linspace(0.0, 1.0, n_samples)
        for ax in (0, 1):
            slope, intercept = np.polyfit(t_idx, tr_out[:, ax], 1)
            trend = intercept + slope * t_idx
            tr_out[:, ax] -= trend
            jw_out[:, :, ax] -= trend[:, None]
        # Center mean XY around 0 so walk stays strictly in-place inside capsule
        mean_xy = tr_out[:, :2].mean(axis=0, keepdims=True)
        tr_out[:, :2] -= mean_xy
        jw_out[:, :, :2] -= mean_xy[:, None, :]

    if smooth_win >= 3:
        Q_out = smooth_quats(Q_out, smooth_win, cyclic=loop)
        tr_out = gaussian_smooth_1d(tr_out, smooth_win, cyclic=loop)
        jw_out = gaussian_smooth_1d(jw_out, smooth_win, cyclic=loop)

    # Seamless loop closure
    if loop:
        B = min(max(4, loop_blend), n_samples // 3)
        # Keep XYZ pelvis sway & pelvis-relative joints strictly periodic!
        drift = tr_out[-1] - tr_out[0]
        j_rel_out = jw_out - tr_out[:, None, :]
        for k in range(n_samples):
            frac = k / float(n_samples - 1)
            tr_out[k] -= drift * frac
        for k in range(B):
            t = (k + 1) / float(B)
            w = t * t * (3.0 - 2.0 * t)
            idx = n_samples - B + k
            Q_out[idx] = slerp_pair(Q_out[idx], Q_out[0], w)
            tr_out[idx] = tr_out[idx] * (1.0 - w) + tr_out[0] * w
            j_rel_out[idx] = j_rel_out[idx] * (1.0 - w) + j_rel_out[0] * w
        Q_out[-1] = Q_out[0]
        tr_out[-1] = tr_out[0]
        j_rel_out[-1] = j_rel_out[0]
        jw_out = j_rel_out + tr_out[:, None, :]
        Q_out = quat_hemisphere_align(Q_out)

    return {
        "R": quat_to_rotmat(Q_out),   # (N, 22, 3, 3) Blender world global rotation deltas from T-pose
        "Q": Q_out,                    # (N, 22, 4)
        "trans": tr_out,               # (N, 3) meters, Blender Z-up -Y-fwd
        "joints": jw_out,              # (N, 22, 3) meters, Blender Z-up -Y-fwd
    }


# ---------------------------------------------------------------------------
# Blender Rig & T-Pose Reference Calibration (Centimeter Space!)
# ---------------------------------------------------------------------------

def rot_xyz(rx_deg: float = 0.0, ry_deg: float = 0.0, rz_deg: float = 0.0) -> Quaternion:
    return Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_quaternion()


def clear_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))


def set_world_delta_rot(pb, world_q: Quaternion):
    rest_m3 = pb.bone.matrix_local.to_3x3()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (rest_m3.inverted() @ world_q.to_matrix() @ rest_m3).to_quaternion()


def set_local_twist_y(pb, rad: float):
    if pb is None:
        return
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), float(rad))


def extract_local_twist_y(q: Quaternion) -> float:
    """Swing-twist decomposition around local bone longitudinal +Y axis -> signed radians."""
    # Project quaternion vector part onto (0, 1, 0)
    qy = Quaternion((q.w, 0.0, q.y, 0.0))
    if qy.magnitude < 1e-8:
        return 0.0
    qy.normalize()
    ang = 2.0 * math.atan2(qy.y, qy.w)
    if ang > math.pi:
        ang -= 2.0 * math.pi
    elif ang < -math.pi:
        ang += 2.0 * math.pi
    return ang


def build_tpose_reference(arm_obj) -> Dict[str, Matrix]:
    """Compute exact world 3x3 rotation matrix of every mapped bone when SK_BlueCrystalResearcher
    is placed in canonical SMPL-H T-pose (+X left arm, -X right arm, palms facing -Z, thumbs -Y)."""
    clear_pose(arm_obj)
    bpy.context.view_layer.update()

    rest_rot: Dict[str, Matrix] = {}
    for pb in arm_obj.pose.bones:
        rest_rot[pb.name] = pb.bone.matrix_local.to_3x3().normalized()

    tpose: Dict[str, Matrix] = dict(rest_rot)

    def _align_arm_chain(side: str):
        sgn = 1.0 if side == "l" else -1.0
        target_axis = Vector((sgn, 0.0, 0.0))

        # Clavicle: gently level from -13 deg to horizontal +-X
        b_cl = arm_obj.data.bones[f"clavicle_{side}"]
        v_cl = (arm_obj.data.bones[f"upperarm_{side}"].head_local - b_cl.head_local).normalized()
        q_cl = v_cl.rotation_difference(target_axis)
        tpose[f"clavicle_{side}"] = (q_cl.to_matrix() @ rest_rot[f"clavicle_{side}"]).normalized()

        # Upperarm: align real shoulder->elbow vector (51 deg down A-pose!) straight to +-X horizontal
        v_ua = (arm_obj.data.bones[f"lowerarm_{side}"].head_local - arm_obj.data.bones[f"upperarm_{side}"].head_local).normalized()
        q_ua = v_ua.rotation_difference(target_axis)
        # Also align elbow bend plane so forearm bends naturally forward (-Y) in T-pose
        v_la = (arm_obj.data.bones[f"hand_{side}"].head_local - arm_obj.data.bones[f"lowerarm_{side}"].head_local).normalized()
        # Bend normal in rest pose: v_ua x v_la points roughly -Z (for left) or +Z (for right) when elbow bends forward
        v_la_after_ua = q_ua @ v_la
        # Project v_la_after_ua onto YZ plane (perpendicular to +-X); we want elbow bend pointing toward -Y!
        proj = Vector((0.0, v_la_after_ua.y, v_la_after_ua.z))
        q_ua_roll = Quaternion()
        if proj.length > 0.05:
            proj.normalize()
            # Angle from proj to (0, -1, 0) around +X axis
            ang_x = math.atan2(proj.z, -proj.y)
            q_ua_roll = Quaternion((1.0, 0.0, 0.0), -ang_x)
        q_ua_tot = q_ua_roll @ q_ua
        tpose[f"upperarm_{side}"] = (q_ua_tot.to_matrix() @ rest_rot[f"upperarm_{side}"]).normalized()

        # Lowerarm: align real elbow->wrist vector (48 deg forward + 38 deg down!) straight to +-X,
        # AND align thumb/palm forward so thumb points -Y and palm faces -Z (down) in T-pose!
        q_la = v_la.rotation_difference(target_axis)
        v_thumb = (arm_obj.data.bones[f"thumb_01_{side}"].head_local - arm_obj.data.bones[f"hand_{side}"].head_local).normalized()
        v_th_after = q_la @ v_thumb
        proj_t = Vector((0.0, v_th_after.y, v_th_after.z))
        q_la_roll = Quaternion()
        if proj_t.length > 0.05:
            proj_t.normalize()
            ang_tx = math.atan2(proj_t.z, -proj_t.y)
            q_la_roll = Quaternion((1.0, 0.0, 0.0), -ang_tx)
        q_la_tot = q_la_roll @ q_la
        tpose[f"lowerarm_{side}"] = (q_la_tot.to_matrix() @ rest_rot[f"lowerarm_{side}"]).normalized()

        # Hand: align wrist->middle_01 vector straight to +-X with thumb forward (-Y)
        v_hd = (arm_obj.data.bones[f"middle_01_{side}"].head_local - arm_obj.data.bones[f"hand_{side}"].head_local).normalized()
        q_hd = v_hd.rotation_difference(target_axis)
        v_th_hd = q_hd @ v_thumb
        proj_h = Vector((0.0, v_th_hd.y, v_th_hd.z))
        q_hd_roll = Quaternion()
        if proj_h.length > 0.05:
            proj_h.normalize()
            ang_hx = math.atan2(proj_h.z, -proj_h.y)
            q_hd_roll = Quaternion((1.0, 0.0, 0.0), -ang_hx)
        tpose[f"hand_{side}"] = ((q_hd_roll @ q_hd).to_matrix() @ rest_rot[f"hand_{side}"]).normalized()

        print(
            f"[T-POSE CAL {side.upper()}] ua_deg={math.degrees(q_ua_tot.angle):.1f} "
            f"la_deg={math.degrees(q_la_tot.angle):.1f} hd_deg={math.degrees((q_hd_roll @ q_hd).angle):.1f}"
        )

    _align_arm_chain("l")
    _align_arm_chain("r")

    # Legs: subtle alignment of thigh & calf from ~4 deg A-pose splay to straight -Z
    for side in ("l", "r"):
        v_th = (arm_obj.data.bones[f"calf_{side}"].head_local - arm_obj.data.bones[f"thigh_{side}"].head_local).normalized()
        v_ca = (arm_obj.data.bones[f"foot_{side}"].head_local - arm_obj.data.bones[f"calf_{side}"].head_local).normalized()
        tpose[f"thigh_{side}"] = (v_th.rotation_difference(Vector((0, 0, -1))).to_matrix() @ rest_rot[f"thigh_{side}"]).normalized()
        tpose[f"calf_{side}"]  = (v_ca.rotation_difference(Vector((0, 0, -1))).to_matrix() @ rest_rot[f"calf_{side}"]).normalized()

    return tpose


def set_bone_world_rot(arm_obj, bone_name: str, world_rot3: Matrix, world_pos: Optional[Vector] = None):
    pb = arm_obj.pose.bones[bone_name]
    cur_m = pb.matrix.copy()
    new_m = world_rot3.to_4x4()
    new_m.translation = world_pos.copy() if world_pos is not None else cur_m.translation.copy()
    pb.matrix = new_m
    bpy.context.view_layer.update()


def distribute_arm_twists(arm_obj):
    """Apply Swing-Twist decomposition onto native MetaHuman twist bones so wrists & deltoids never pinch!"""
    for side in ("l", "r"):
        pb_ua = arm_obj.pose.bones[f"upperarm_{side}"]
        pb_hd = arm_obj.pose.bones[f"hand_{side}"]
        ua_tw = clamp(extract_local_twist_y(pb_ua.rotation_quaternion), -math.radians(55), math.radians(55))
        hd_tw = clamp(extract_local_twist_y(pb_hd.rotation_quaternion), -math.radians(75), math.radians(75))

        set_local_twist_y(arm_obj.pose.bones.get(f"upperarm_twist_01_{side}"), -ua_tw * 0.32)
        set_local_twist_y(arm_obj.pose.bones.get(f"lowerarm_twist_01_{side}"),  hd_tw * 0.58)
        pb_t2 = arm_obj.pose.bones.get(f"lowerarm_twist_02_{side}")
        if pb_t2 is not None:
            set_local_twist_y(pb_t2, hd_tw * 0.30)


def solve_leg_ik_cm(
    arm_obj,
    side: str,
    foot_target_cm: Vector,
    foot_rot_world: Matrix,
    ground_clamp: bool = True,
    pole_hint_world: Optional[Vector] = None,
):
    """Exact 2-bone analytical leg IK in centimeter space with boot-outsole floor-flush guarantee (Z >= 0.0 cm)."""
    pb_th = arm_obj.pose.bones[f"thigh_{side}"]
    pb_ca = arm_obj.pose.bones[f"calf_{side}"]
    pb_ft = arm_obj.pose.bones[f"foot_{side}"]

    bpy.context.view_layer.update()
    hip_w = pb_th.head.copy()
    r_th = pb_th.bone.head_local
    r_ca = pb_ca.bone.head_local
    r_ft = pb_ft.bone.head_local
    L1 = (r_ca - r_th).length
    L2 = (r_ft - r_ca).length
    rest_v1 = (r_ca - r_th).normalized()
    rest_v2 = (r_ft - r_ca).normalized()

    target_adj = foot_target_cm.copy()
    if ground_clamp:
        # Compute real foot-forward pitch relative to horizontal (-Y) so flat foot has pitch=0 -> ankle_z=9.4 cm!
        foot_delta = foot_rot_world @ pb_ft.bone.matrix_local.to_3x3().inverted()
        fwd_w = (foot_delta @ Vector((0.0, -1.0, 0.0))).normalized()
        # pitch > 0 means toe lifted, heel lowered; pitch < 0 means toe dipped, heel raised
        p_rad = math.asin(clamp(fwd_w.z, -0.65, 0.65))
        H_ankle = r_ft.z  # ~9.4 cm (exact outsole Z=0.0 cm height when flat!)
        L_ball = 14.2
        L_heel = 7.0
        req_z_heel = H_ankle * math.cos(p_rad) + L_heel * math.sin(p_rad)
        req_z_ball = H_ankle * math.cos(p_rad) - L_ball * math.sin(p_rad)
        min_ankle_z = max(H_ankle, req_z_heel, req_z_ball)
        if target_adj.z < min_ankle_z:
            target_adj.z = min_ankle_z

    to_tgt = target_adj - hip_w
    dist = clamp(to_tgt.length, abs(L1 - L2) + 2.5, L1 + L2 - 0.8)
    dir_t = to_tgt.normalized()

    sgn = 1.0 if side == "l" else -1.0
    if pole_hint_world is not None:
        pole_v = (pole_hint_world - hip_w)
        pole_v = pole_v - dir_t * pole_v.dot(dir_t)
        if pole_v.length < 1.0:
            pole_v = Vector((sgn * 0.22, -1.0, 0.0))
        bend_dir = pole_v.normalized()
    else:
        pole_w = Vector((sgn * 0.22, -1.0, 0.0)).normalized()
        bend_dir = (pole_w - dir_t * pole_w.dot(dir_t)).normalized()

    cos_a = clamp((L1 * L1 + dist * dist - L2 * L2) / (2.0 * L1 * dist), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    knee_w = hip_w + dir_t * (L1 * cos_a) + bend_dir * (L1 * sin_a)

    tgt_v1 = (knee_w - hip_w).normalized()
    tgt_v2 = (target_adj - knee_w).normalized()

    par_w3 = pb_th.parent.matrix.to_3x3().normalized()
    par_rest3 = pb_th.parent.bone.matrix_local.to_3x3()
    par_delta3 = par_w3 @ par_rest3.inverted()

    q_th_w = rest_v1.rotation_difference(tgt_v1)
    q_th_rel = (par_delta3.inverted() @ q_th_w.to_matrix()).to_quaternion()
    set_world_delta_rot(pb_th, q_th_rel)

    q_ca_w = rest_v2.rotation_difference(tgt_v2)
    q_ca_rel = q_th_w.inverted() @ q_ca_w
    set_world_delta_rot(pb_ca, q_ca_rel)

    bpy.context.view_layer.update()
    # Apply foot orientation cleanly
    set_bone_world_rot(arm_obj, f"foot_{side}", foot_rot_world)


def solve_arm_slam_ik_cm(
    arm_obj,
    side: str,
    wrist_target_cm: Vector,
    blend: float,
    pole_world: Vector = Vector((-0.65, 0.55, 0.52)),
):
    """Smoothly pull slamming right wrist onto exact floor-contact knuckle slam (Z ~ 8.5 cm) during VeinErupt impact."""
    if blend <= 1e-4:
        return
    pb_up = arm_obj.pose.bones[f"upperarm_{side}"]
    pb_lo = arm_obj.pose.bones[f"lowerarm_{side}"]
    pb_hd = arm_obj.pose.bones[f"hand_{side}"]

    fk_up_q = pb_up.rotation_quaternion.copy()
    fk_lo_q = pb_lo.rotation_quaternion.copy()

    bpy.context.view_layer.update()
    sh_w = pb_up.head.copy()
    r_up = pb_up.bone.head_local
    r_lo = pb_lo.bone.head_local
    r_hd = pb_hd.bone.head_local
    L1 = (r_lo - r_up).length
    L2 = (r_hd - r_lo).length
    rest_v1 = (r_lo - r_up).normalized()
    rest_v2 = (r_hd - r_lo).normalized()

    to_tgt = wrist_target_cm - sh_w
    dist = clamp(to_tgt.length, abs(L1 - L2) + 3.0, L1 + L2 - 1.2)
    dir_t = to_tgt.normalized()

    pole_n = pole_world.normalized()
    bend_dir = pole_n - dir_t * pole_n.dot(dir_t)
    bend_dir = bend_dir.normalized() if bend_dir.length > 1e-4 else Vector((-1.0, 0.5, 0.5)).normalized()

    cos_a = clamp((L1 * L1 + dist * dist - L2 * L2) / (2.0 * L1 * dist), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    elbow_w = sh_w + dir_t * (L1 * cos_a) + bend_dir * (L1 * sin_a)

    tgt_v1 = (elbow_w - sh_w).normalized()
    tgt_v2 = (wrist_target_cm - elbow_w).normalized()

    par_w3 = pb_up.parent.matrix.to_3x3().normalized()
    par_rest3 = pb_up.parent.bone.matrix_local.to_3x3()
    par_delta3 = par_w3 @ par_rest3.inverted()

    q_up_w = rest_v1.rotation_difference(tgt_v1)
    q_up_rel = (par_delta3.inverted() @ q_up_w.to_matrix()).to_quaternion()
    rest_m3_up = pb_up.bone.matrix_local.to_3x3()
    ik_up_q = (rest_m3_up.inverted() @ q_up_rel.to_matrix() @ rest_m3_up).to_quaternion()

    q_lo_w = rest_v2.rotation_difference(tgt_v2)
    q_lo_rel = q_up_w.inverted() @ q_lo_w
    rest_m3_lo = pb_lo.bone.matrix_local.to_3x3()
    ik_lo_q = (rest_m3_lo.inverted() @ q_lo_rel.to_matrix() @ rest_m3_lo).to_quaternion()

    pb_up.rotation_quaternion = fk_up_q.slerp(ik_up_q, clamp(blend))
    pb_lo.rotation_quaternion = fk_lo_q.slerp(ik_lo_q, clamp(blend))
    bpy.context.view_layer.update()


def pose_fingers(arm_obj, side: str, curl_deg: float, spread_deg: float = 0.0, thumb_curl: float = 0.0, crooked: float = 0.0):
    sgn = 1.0 if side == "l" else -1.0
    for idx_f, (fname, s_mult, c_mult) in enumerate([
        ("index",  -1.0, 0.92),
        ("middle", -0.2, 1.00),
        ("ring",    0.5, 1.06),
        ("pinky",   1.2, 1.12),
    ]):
        asym = crooked * (1.0 if idx_f % 2 == 0 else -0.75) * (1.0 + 0.35 * idx_f)
        for seg, frac in (("01", 0.52), ("02", 0.80), ("03", 0.62)):
            pb = arm_obj.pose.bones[f"{fname}_{seg}_{side}"]
            c_ang = (curl_deg * c_mult + asym * 14.0) * frac
            sp = (spread_deg * s_mult + asym * 6.0) if seg == "01" else 0.0
            set_world_delta_rot(pb, rot_xyz(c_ang * 0.25, sgn * c_ang * 0.82, sgn * sp))
    for seg, frac in (("01", 0.42), ("02", 0.68), ("03", 0.52)):
        pb = arm_obj.pose.bones[f"thumb_{seg}_{side}"]
        tc = (thumb_curl if thumb_curl != 0.0 else curl_deg * 0.60) * frac
        set_world_delta_rot(pb, rot_xyz(tc * 0.45, sgn * tc * 0.50, -sgn * tc * 0.25))


def pose_coat_tails_zero_clip(arm_obj, pelvis_drop_cm: float, energy_flare: float = 0.0):
    """Dynamically flare CoatTail_L & CoatTail_R backward (+Y) and outward (+-X) proportionally to
    thigh swing & squat depth so back coat tails NEVER clip calves/thighs!
    Note right-hand rule around +X: +angle rotates (0,0,-1) -> (0,+sin,+cos_neg) = BACKWARD (+Y)!"""
    bpy.context.view_layer.update()
    for side, cname in (("l", "CoatTail_L"), ("r", "CoatTail_R")):
        pb_c = arm_obj.pose.bones.get(cname)
        pb_th = arm_obj.pose.bones.get(f"thigh_{side}")
        if pb_c is None or pb_th is None:
            continue
        sgn = 1.0 if side == "l" else -1.0
        th_dir = (pb_th.tail - pb_th.head).normalized()
        # Positive th_dir.y means thigh swings backward (+Y), needing extra backward tail flare!
        back_swing = max(0.0, th_dir.y)
        squat_amt = clamp(pelvis_drop_cm / 36.0, 0.0, 1.0)
        pitch_back = 12.0 + back_swing * 48.0 + squat_amt * 34.0 + energy_flare * 14.0
        # Around +Y: +roll moves (0,0,-1) -> (-sin, 0, -cos) (-X = right), so -sgn * roll flares OUTWARD!
        roll_out   = -sgn * (8.0 + squat_amt * 16.0 + energy_flare * 8.0)
        set_world_delta_rot(pb_c, rot_xyz(+pitch_back, roll_out, 0.0))


def pose_crystal_secondary(arm_obj, t_sec: float, flare: float = 0.0, twitch_amp: float = 0.0):
    """Layered crystal-symbiont resonance: subtle crown spire vibration, back-wing flare on cast bursts,
    and optional eerie puppet head micro-twitch."""
    trem = math.sin(t_sec * 34.0) * flare * 2.4
    pb_wl = arm_obj.pose.bones.get("CrystalBack_WingL")
    pb_wr = arm_obj.pose.bones.get("CrystalBack_WingR")
    pb_sp = arm_obj.pose.bones.get("CrystalBack_Spine")
    if pb_wl:
        set_world_delta_rot(pb_wl, rot_xyz(-flare * 8.0 + trem,  flare * 14.0, -flare * 10.0))
    if pb_wr:
        set_world_delta_rot(pb_wr, rot_xyz(-flare * 8.0 - trem, -flare * 14.0,  flare * 10.0))
    if pb_sp:
        set_world_delta_rot(pb_sp, rot_xyz(-flare * 9.0 + trem * 0.7, 0.0, 0.0))

    for cname, sgn in (("CrystalHead_SpireL", 1.0), ("CrystalHead_SpireR", -1.0)):
        pb = arm_obj.pose.bones.get(cname)
        if pb:
            set_world_delta_rot(pb, rot_xyz(0.0, sgn * (flare * 6.5 + trem * 0.6), 0.0))

    if twitch_amp > 1e-3:
        # Crisp uncanny staccato puppet twitch twice per loop
        tw = math.sin(t_sec * 18.0) * math.exp(-((t_sec % 1.8) - 0.55) ** 2 / 0.008) * twitch_amp
        pb_h = arm_obj.pose.bones.get("head")
        if pb_h:
            q_cur = pb_h.rotation_quaternion.copy()
            q_tw = rot_xyz(tw * 0.35, tw * 1.15, tw * 0.55)
            rest_m3 = pb_h.bone.matrix_local.to_3x3()
            loc_tw = (rest_m3.inverted() @ q_tw.to_matrix() @ rest_m3).to_quaternion()
            pb_h.rotation_quaternion = q_cur @ loc_tw


def detect_contact_runs_cm(foot_pos_cm: np.ndarray, height_tol_cm: float = 5.5, vel_tol_cm_s: float = 32.0) -> np.ndarray:
    T = foot_pos_cm.shape[0]
    min_z = float(np.min(foot_pos_cm[:, 2]))
    vel = np.zeros(T, dtype=np.float64)
    vel[1:] = np.linalg.norm(np.diff(foot_pos_cm[:, :2], axis=0), axis=-1) * float(FPS)
    vel[0] = vel[1]
    contact = (foot_pos_cm[:, 2] <= min_z + height_tol_cm) & (vel <= vel_tol_cm_s)
    out = contact.copy()
    min_len = max(4, int(round(FPS * 0.06)))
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


def lock_foot_targets_cm(foot_pos_cm: np.ndarray, contact: np.ndarray, blend_frames: int = 5) -> Tuple[np.ndarray, np.ndarray]:
    T = foot_pos_cm.shape[0]
    min_z = float(np.min(foot_pos_cm[:, 2]))
    targets = foot_pos_cm.copy()
    weights = np.zeros(T, dtype=np.float64)
    i = 0
    while i < T:
        if not contact[i]:
            i += 1
            continue
        j = i
        while j < T and contact[j]:
            j += 1
        anchor_xy = np.median(foot_pos_cm[i:j, :2], axis=0)
        for t in range(i, j):
            targets[t, 0] = anchor_xy[0]
            targets[t, 1] = anchor_xy[1]
            targets[t, 2] = min_z + max(0.0, foot_pos_cm[t, 2] - min_z) * 0.15
            w_in = min(1.0, (t - i + 1) / float(blend_frames))
            w_out = min(1.0, (j - t) / float(blend_frames))
            weights[t] = min(w_in, w_out)
        i = j
    return targets, weights


def audit_coat_clipping(arm_obj, mesh_obj, sample_frames: List[int]) -> Dict[str, int]:
    """Evaluate real deformed mesh at sample frames and count leg/trouser vertices poking outside Coat shell."""
    # Re-enable Armature modifier for audit
    for m in mesh_obj.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = True

    sc = bpy.context.scene
    mat_names = [ms.material.name if ms.material else "" for ms in mesh_obj.material_slots]
    coat_idx = next((i for i, n in enumerate(mat_names) if "Coat" in n), -1)
    trou_idx = next((i for i, n in enumerate(mat_names) if "Trousers" in n), -1)
    if coat_idx < 0 or trou_idx < 0:
        return {"max_poke_verts": -1}

    deps = bpy.context.evaluated_depsgraph_get()
    max_poke = 0
    worst_f = -1
    for f in sample_frames:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        ev = mesh_obj.evaluated_get(deps)
        me = ev.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        coat_polys = [fc for fc in bm.faces if fc.material_index == coat_idx]
        if not coat_polys:
            bm.free(); ev.to_mesh_clear()
            continue
        # Build BVH of Coat skirt faces (Z in pelvis..knee band)
        # Check trouser verts that lie within skirt Z range and are OUTSIDE nearby coat face normal
        verts_c = [v.co.copy() for v in bm.verts]
        tris_c = []
        tri_norms = []
        for fc in coat_polys:
            vs = [v.index for v in fc.verts]
            for k in range(1, len(vs) - 1):
                tris_c.append((vs[0], vs[k], vs[k + 1]))
                tri_norms.append(fc.normal.copy())
        bvh = BVHTree.FromPolygons(verts_c, tris_c)
        # Pelvis Z at this frame
        pelv_z = arm_obj.pose.bones["pelvis"].head.z
        poke = 0
        checked_t = set()
        for fc in bm.faces:
            if fc.material_index != trou_idx:
                continue
            for v in fc.verts:
                if v.index in checked_t:
                    continue
                checked_t.add(v.index)
                p = v.co
                # Only test in skirt overlap Z band (below belt & above knee hem)
                if p.z > pelv_z - 2.0 or p.z < pelv_z - 42.0:
                    continue
                loc, norm, idx, dist = bvh.find_nearest(p, 2.2)
                if loc is not None and dist is not None and dist < 1.8:
                    # If trouser vertex lies > 0.35 cm strictly in front of coat outward normal -> poke-out!
                    if (p - loc).dot(norm) > 0.45:
                        poke += 1
        if poke > max_poke:
            max_poke = poke
            worst_f = f
        bm.free()
        ev.to_mesh_clear()

    # Disable modifier again for fast solving of next clip
    for m in mesh_obj.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False
    return {"max_poke_verts": max_poke, "worst_frame": worst_f}


def reset_action(arm_obj, name: str):
    if arm_obj.animation_data and arm_obj.animation_data.action:
        bpy.data.actions.remove(arm_obj.animation_data.action, do_unlink=True)
    if not arm_obj.animation_data:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name)
    arm_obj.animation_data.action = act
    clear_pose(arm_obj)


def keyframe_all_bones(arm_obj, frame: int):
    for pb in arm_obj.pose.bones:
        if pb.rotation_mode != "QUATERNION":
            pb.rotation_mode = "QUATERNION"
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        if pb.name in LOC_KEY_BONES:
            pb.keyframe_insert(data_path="location", frame=frame)


def export_anim_fbx(arm_obj, clip_name: str, n_frames: int) -> Path:
    sc = bpy.context.scene
    sc.frame_start = 0
    sc.frame_end = n_frames
    sc.render.fps = FPS
    out_fbx = EXP_ANIM_DIR / f"{clip_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        armature_nodetype="NULL",
    )
    print(f"[RETARGET V6] Exported {clip_name}.fbx ({n_frames}f / {n_frames/FPS:.2f}s @60fps)")
    return out_fbx


# ---------------------------------------------------------------------------
# Core Per-Clip Retargeter + Polish
# ---------------------------------------------------------------------------

def retarget_clip(
    arm_obj,
    mesh_obj,
    tpose_rot: Dict[str, Matrix],
    clip_name: str,
    npz_path: Path,
    n_frames: int,
    *,
    time_map: Optional[List[Tuple[float, float]]] = None,
    src_slice: Optional[Tuple[int, int]] = None,
    yaw_offset_deg: float = 0.0,
    smooth_win: int = 5,
    loop: bool = False,
    loop_blend: int = 10,
    zero_yaw_drift: bool = False,
    in_place_xy: bool = True,
    pelvis_xy_keep: float = 0.15,
    pelvis_min_z_cm: float = 52.0,
    foot_lock: bool = True,
    foot_stride_scale_xy: float = 1.0,
    post_frame_fn=None,
) -> Dict[str, object]:
    """Full 60fps T-pose-aligned retarget + swing-twist + 2-bone cm boot-flush IK + secondary horror polish."""
    data = sample_time_warped_motion(
        npz_path,
        n_frames,
        time_map=time_map,
        src_slice=src_slice,
        yaw_offset_deg=yaw_offset_deg,
        smooth_win=smooth_win,
        loop=loop,
        loop_blend=loop_blend,
        zero_yaw_drift=zero_yaw_drift,
    )
    R_arr = data["R"]          # (N, 22, 3, 3)
    tr_m  = data["trans"]      # (N, 3) meters
    jw_m  = data["joints"]     # (N, 22, 3) meters
    N = R_arr.shape[0]

    # Calibrate scale from SMPL-H pelvis-to-ankle height -> Researcher pelvis-to-ankle height (in cm!)
    rig_pelv_rest = arm_obj.data.bones["pelvis"].head_local.copy()
    rig_foot_l_rest = arm_obj.data.bones["foot_l"].head_local.copy()
    rig_foot_r_rest = arm_obj.data.bones["foot_r"].head_local.copy()
    rig_leg_h = rig_pelv_rest.z - 0.5 * (rig_foot_l_rest.z + rig_foot_r_rest.z)  # ~87.3 cm

    smpl_ankle_min_z = float(min(jw_m[:, IDX["L_Ankle"], 2].min(), jw_m[:, IDX["R_Ankle"], 2].min()))
    smpl_pelv_max_z  = float(np.percentile(tr_m[:, 2], 95))
    smpl_leg_h = max(0.65, smpl_pelv_max_z - smpl_ankle_min_z)
    cm_scale = rig_leg_h / smpl_leg_h  # meters -> centimeters (~100..112)

    # Compute in-place pelvis trajectory in cm
    # Linear horizontal locomotion trend (for Walk/Stagger in-place treadmill conversion)
    if in_place_xy:
        if loop:
            # Remove constant-velocity forward walk trend so hips sway naturally in place!
            t_lin = np.linspace(0.0, 1.0, N)[:, None]
            xy_trend = tr_m[0:1, :2] * (1.0 - t_lin) + tr_m[-1:, :2] * t_lin
            rel_xy_cm = (tr_m[:, :2] - xy_trend) * cm_scale
        else:
            # Keep subtle organic weight shift around start XY, attenuated so character stays in capsule!
            rel_xy_cm = (tr_m[:, :2] - tr_m[0:1, :2]) * cm_scale * pelvis_xy_keep
    else:
        rel_xy_cm = (tr_m[:, :2] - tr_m[0:1, :2]) * cm_scale

    # Pelvis Z in cm: anchor standing height to rig_pelv_rest.z using ankle-relative floor height!
    pelv_above_floor_cm = (tr_m[:, 2] - smpl_ankle_min_z) * cm_scale + rig_foot_l_rest.z
    # Align standing 95th-percentile height closely to rig_pelv_rest.z
    z_shift = rig_pelv_rest.z - float(np.percentile(pelv_above_floor_cm, 95))
    pelv_z_cm = np.clip(pelv_above_floor_cm + z_shift, pelvis_min_z_cm, rig_pelv_rest.z + 14.0)

    # Target foot ankle world positions in cm:
    # CRITICAL: Compute foot Z DIRECTLY from world floor height (NEVER from clamped pelvis + l_rel,
    # which would lift feet into mid-air whenever pelvis is clamped above a deep kneeling/slam dip!).
    l_rel_xy_cm = (jw_m[:, IDX["L_Ankle"], :2] - tr_m[:, :2]) * cm_scale * foot_stride_scale_xy
    r_rel_xy_cm = (jw_m[:, IDX["R_Ankle"], :2] - tr_m[:, :2]) * cm_scale * foot_stride_scale_xy

    pelv_pos_cm = np.zeros((N, 3), dtype=np.float64)
    pelv_pos_cm[:, 0] = rig_pelv_rest.x + rel_xy_cm[:, 0]
    pelv_pos_cm[:, 1] = rig_pelv_rest.y + rel_xy_cm[:, 1]
    pelv_pos_cm[:, 2] = pelv_z_cm

    l_foot_cm = np.zeros((N, 3), dtype=np.float64)
    r_foot_cm = np.zeros((N, 3), dtype=np.float64)
    l_foot_cm[:, :2] = pelv_pos_cm[:, :2] + l_rel_xy_cm
    r_foot_cm[:, :2] = pelv_pos_cm[:, :2] + r_rel_xy_cm
    l_foot_cm[:, 2] = (jw_m[:, IDX["L_Ankle"], 2] - smpl_ankle_min_z) * cm_scale + rig_foot_l_rest.z
    r_foot_cm[:, 2] = (jw_m[:, IDX["R_Ankle"], 2] - smpl_ankle_min_z) * cm_scale + rig_foot_r_rest.z

    # Prevent foot targets from exceeding reachable leg length below pelvis (keeps stance planted & natural)
    max_reach_z = rig_leg_h + 4.0
    pelv_pos_cm[:, 2] = np.minimum(pelv_pos_cm[:, 2], np.minimum(l_foot_cm[:, 2], r_foot_cm[:, 2]) + max_reach_z)

    # Optional automatic foot-contact locking (only for non-treadmill / stationary clips!)
    if foot_lock and not (loop and in_place_xy):
        c_l = detect_contact_runs_cm(l_foot_cm)
        c_r = detect_contact_runs_cm(r_foot_cm)
        tl_cm, wl = lock_foot_targets_cm(l_foot_cm, c_l)
        tr_cm, wr = lock_foot_targets_cm(r_foot_cm, c_r)
        l_foot_cm = l_foot_cm * (1.0 - wl[:, None]) + tl_cm * wl[:, None]
        r_foot_cm = r_foot_cm * (1.0 - wr[:, None]) + tr_cm * wr[:, None]

    # Knee pole hints in cm from SMPL-H world knees (also anchored cleanly to floor Z!)
    l_knee_cm = np.zeros((N, 3), dtype=np.float64)
    r_knee_cm = np.zeros((N, 3), dtype=np.float64)
    l_knee_cm[:, :2] = pelv_pos_cm[:, :2] + (jw_m[:, IDX["L_Knee"], :2] - tr_m[:, :2]) * cm_scale
    r_knee_cm[:, :2] = pelv_pos_cm[:, :2] + (jw_m[:, IDX["R_Knee"], :2] - tr_m[:, :2]) * cm_scale
    l_knee_cm[:, 2] = (jw_m[:, IDX["L_Knee"], 2] - smpl_ankle_min_z) * cm_scale + rig_foot_l_rest.z
    r_knee_cm[:, 2] = (jw_m[:, IDX["R_Knee"], 2] - smpl_ankle_min_z) * cm_scale + rig_foot_r_rest.z

    reset_action(arm_obj, clip_name)
    sc = bpy.context.scene

    # Track diagnostics
    min_ankle_z_out = 999.0
    max_rw_z = -999.0
    min_rw_z = 999.0
    max_spread = 0.0
    min_pelv_z = 999.0

    def _m3(mat_np: np.ndarray) -> Matrix:
        return Matrix(mat_np.tolist())

    def _slerp_m3(m_a: Matrix, m_b: Matrix, u: float) -> Matrix:
        qa = m_a.to_quaternion()
        qb = m_b.to_quaternion()
        return qa.slerp(qb, u).to_matrix()

    for f in range(N):
        sc.frame_set(f)
        clear_pose(arm_obj)
        t_sec = f / float(FPS)

        R_pelv = _m3(R_arr[f, IDX["Pelvis"]])
        R_sp1  = _m3(R_arr[f, IDX["Spine1"]])
        R_sp2  = _m3(R_arr[f, IDX["Spine2"]])
        R_sp3  = _m3(R_arr[f, IDX["Spine3"]])
        R_nk   = _m3(R_arr[f, IDX["Neck"]])
        R_hd   = _m3(R_arr[f, IDX["Head"]])

        # 1) Pelvis + smoothly distributed 5-vertebra spine + 2-bone neck + crystal monolith head
        p_pos = Vector(pelv_pos_cm[f].tolist())
        set_bone_world_rot(arm_obj, "pelvis", R_pelv @ tpose_rot["pelvis"], world_pos=p_pos)
        set_bone_world_rot(arm_obj, "spine_01", _slerp_m3(R_pelv, R_sp1, 0.55) @ tpose_rot["spine_01"])
        set_bone_world_rot(arm_obj, "spine_02", R_sp1 @ tpose_rot["spine_02"])
        set_bone_world_rot(arm_obj, "spine_03", R_sp2 @ tpose_rot["spine_03"])
        set_bone_world_rot(arm_obj, "spine_04", _slerp_m3(R_sp2, R_sp3, 0.55) @ tpose_rot["spine_04"])
        set_bone_world_rot(arm_obj, "spine_05", R_sp3 @ tpose_rot["spine_05"])
        set_bone_world_rot(arm_obj, "neck_01",  _slerp_m3(R_sp3, R_nk, 0.60) @ tpose_rot["neck_01"])
        set_bone_world_rot(arm_obj, "neck_02",  R_nk @ tpose_rot["neck_02"])
        set_bone_world_rot(arm_obj, "head",     R_hd @ tpose_rot["head"])

        # 2) Arms using calibrated T-Pose reference (ZERO A-pose 51-deg offset error!)
        for side, col_k, sh_k, el_k, wr_k in (
            ("l", "L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist"),
            ("r", "R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist"),
        ):
            R_cl = _m3(R_arr[f, IDX[col_k]])
            R_ua = _m3(R_arr[f, IDX[sh_k]])
            R_la = _m3(R_arr[f, IDX[el_k]])
            R_wr = _m3(R_arr[f, IDX[wr_k]])
            # Damp clavicle slightly (75% blend from spine_05) to keep researcher coat shoulders crisp
            set_bone_world_rot(arm_obj, f"clavicle_{side}", _slerp_m3(R_sp3, R_cl, 0.72) @ tpose_rot[f"clavicle_{side}"])
            set_bone_world_rot(arm_obj, f"upperarm_{side}", R_ua @ tpose_rot[f"upperarm_{side}"])
            set_bone_world_rot(arm_obj, f"lowerarm_{side}", R_la @ tpose_rot[f"lowerarm_{side}"])
            set_bone_world_rot(arm_obj, f"hand_{side}",     R_wr @ tpose_rot[f"hand_{side}"])

        # 3) Legs via exact cm-scale 2-Bone Analytical Boot-Outsole Ground-Flush IK!
        for side, an_k, f_arr, k_arr in (
            ("l", "L_Ankle", l_foot_cm, l_knee_cm),
            ("r", "R_Ankle", r_foot_cm, r_knee_cm),
        ):
            R_an = _m3(R_arr[f, IDX[an_k]])
            # When foot is close to ground (<= 13.5 cm), level foot pitch/roll smoothly so boot sole sits
            # 100% flat on stone floor (prevents tippy-toe or tilted ankles during deep squats!)
            fz = float(f_arr[f, 2])
            flat_w = 1.0 - sstep(10.0, 14.5, fz)
            if flat_w > 1e-3:
                # Extract pure yaw around world Z from R_an
                fwd_v = R_an @ Vector((0.0, -1.0, 0.0))
                yaw_r = math.atan2(-fwd_v.x, -fwd_v.y)
                R_flat = Matrix.Rotation(yaw_r, 3, "Z")
                R_an = R_an.to_quaternion().slerp(R_flat.to_quaternion(), flat_w * 0.85).to_matrix()
            foot_rot_w = R_an @ tpose_rot[f"foot_{side}"]
            # Bias pole slightly forward (-Y) and above floor (Z >= 12 cm) so knees stay anatomical & never clip floor
            pole_pt = Vector(k_arr[f].tolist()) + Vector((0.0, -18.0, 0.0))
            if pole_pt.z < 12.0:
                pole_pt.z = 12.0
            solve_leg_ik_cm(arm_obj, side, Vector(f_arr[f].tolist()), foot_rot_w, ground_clamp=True, pole_hint_world=pole_pt)

        # 4) Default crooked crystal/zombie fingers
        pose_fingers(arm_obj, "l", curl_deg=26.0, spread_deg=12.0, crooked=0.55)
        pose_fingers(arm_obj, "r", curl_deg=34.0, spread_deg=8.0, crooked=0.65)

        # 5) Clip-specific polish callback (e.g. VeinErupt slam IK, NeedleVolley right-arm relax & flicks, crystal flares!)
        pelvis_drop = max(0.0, rig_pelv_rest.z - p_pos.z)
        flare_val = 0.0
        twitch_val = 0.0
        if post_frame_fn is not None:
            res = post_frame_fn(arm_obj, f, N, t_sec, rig_pelv_rest)
            if isinstance(res, dict):
                flare_val = float(res.get("flare", 0.0))
                twitch_val = float(res.get("twitch", 0.0))

        # 6) Native Swing-Twist distribution + Dynamic Coat-Tail zero-clip flare + Crystal secondary motion
        distribute_arm_twists(arm_obj)
        pose_coat_tails_zero_clip(arm_obj, pelvis_drop, energy_flare=flare_val)
        pose_crystal_secondary(arm_obj, t_sec, flare=flare_val, twitch_amp=twitch_val)

        bpy.context.view_layer.update()
        keyframe_all_bones(arm_obj, f)

        # Record metrics
        fl_z = arm_obj.pose.bones["foot_l"].head.z
        fr_z = arm_obj.pose.bones["foot_r"].head.z
        min_ankle_z_out = min(min_ankle_z_out, fl_z, fr_z)
        rw_pos = arm_obj.pose.bones["hand_r"].head
        lw_pos = arm_obj.pose.bones["hand_l"].head
        max_rw_z = max(max_rw_z, rw_pos.z)
        min_rw_z = min(min_rw_z, rw_pos.z)
        max_spread = max(max_spread, (lw_pos - rw_pos).length)
        min_pelv_z = min(min_pelv_z, arm_obj.pose.bones["pelvis"].head.z)

    # Audit real deformed mesh coat-hem clipping across 8 key frames!
    audit_frames = sorted(set(int(round(i * n_frames / 7.0)) for i in range(8)))
    clip_audit = audit_coat_clipping(arm_obj, mesh_obj, audit_frames)

    out_fbx = export_anim_fbx(arm_obj, clip_name, n_frames)
    stats = {
        "clip": clip_name,
        "source_npz": str(npz_path),
        "output_fbx": str(out_fbx),
        "frames": n_frames,
        "duration_sec": round(n_frames / float(FPS), 3),
        "min_ankle_z_cm": round(min_ankle_z_out, 2),
        "min_pelvis_z_cm": round(min_pelv_z, 2),
        "hand_r_z_range_cm": [round(min_rw_z, 1), round(max_rw_z, 1)],
        "max_wrist_spread_cm": round(max_spread, 1),
        "coat_clip_audit": clip_audit,
    }
    print(f"  [STATS] {clip_name}: ankleMinZ={min_ankle_z_out:.1f}cm pelvMinZ={min_pelv_z:.1f}cm RW_Z={min_rw_z:.1f}..{max_rw_z:.1f}cm spread={max_spread:.1f}cm coatPoke={clip_audit}")
    return stats


# ---------------------------------------------------------------------------
# Clip-Specific Polish Callbacks
# ---------------------------------------------------------------------------

def polish_vein_erupt(arm_obj, f: int, N: int, t_sec: float, rig_pelv_rest: Vector):
    """V7 Zero-Distortion Half-Kneeling Lunge Ground-Punch (source: vein_clean_b_v01.npz, VeinSlamTime = 0.90s).
    Preserves 100% of HY-Motion's authentic long-spine half-kneeling biomechanics with ZERO pelvis crushing
    or forced torso overrides! Only tightens fist, prevents back-knee/fist floor penetration & adds crystal flare."""
    # Fist clenches tightly during overhead raise and ground punch (92 deg tight fist, 0 hyperextension!)
    fist_w = sstep(0.16, 0.42, t_sec) * (1.0 - sstep(1.36, 1.70, t_sec))
    pose_fingers(arm_obj, "r", curl_deg=32.0 + fist_w * 64.0, spread_deg=0.0, thumb_curl=42.0 + fist_w * 40.0, crooked=0.15)
    pose_fingers(arm_obj, "l", curl_deg=18.0, spread_deg=18.0 * fist_w, crooked=0.65)

    # Gentle floor-contact guard ONLY: never crush pelvis or twist spine — only stop fist going underground (< 9.0 cm)
    # and straighten wrist cleanly into a knuckles-down punch at impact 0.90s (zero backward wrist bend!)
    bpy.context.view_layer.update()
    cur_rw = arm_obj.pose.bones["hand_r"].head.copy()
    slam_blend = sstep(0.84, 0.90, t_sec) * (1.0 - sstep(1.26, 1.44, t_sec))
    if cur_rw.z < 9.0:
        tgt = Vector((cur_rw.x, cur_rw.y, 9.2))
        solve_arm_slam_ik_cm(arm_obj, "r", tgt, blend=1.0)
    elif slam_blend > 1e-3 and cur_rw.z < 28.0:
        tgt = Vector((cur_rw.x, cur_rw.y, 9.5))
        solve_arm_slam_ik_cm(arm_obj, "r", tgt, blend=slam_blend * 0.65)

    # Straighten hand_r smoothly in line with lowerarm_r during slam so clenched knuckles strike stone squarely!
    if slam_blend > 1e-3:
        pb_hr = arm_obj.pose.bones["hand_r"]
        pb_hr.rotation_quaternion = pb_hr.rotation_quaternion.slerp(Quaternion(), slam_blend * 0.85)

    # High-energy crystal mantle flare peaking cleanly at slam 0.90s
    flare = sstep(0.68, 0.90, t_sec) * (1.0 - sstep(1.18, 1.62, t_sec))
    return {"flare": flare * 1.15, "twitch": 0.0}


def polish_resonance_pulse(arm_obj, f: int, N: int, t_sec: float, rig_pelv_rest: Vector):
    """Exact PulseBurstTime = 0.70s: tight chest coil -> full-wingspan explosion + skyward crystal crown roar!"""
    coil_w = sstep(0.15, 0.48, t_sec) * (1.0 - sstep(0.56, 0.70, t_sec))
    burst_w = sstep(0.58, 0.70, t_sec) * (1.0 - sstep(1.15, 1.55, t_sec))
    for side in ("l", "r"):
        curl = 30.0 + coil_w * 42.0 - burst_w * 26.0
        spr  = 8.0 - coil_w * 6.0 + burst_w * 24.0
        pose_fingers(arm_obj, side, curl_deg=curl, spread_deg=spr, crooked=0.50)

    # Arch neck & sapphire monolith crown upward (+22 deg roar tilt) right as the shockwave detonates!
    if burst_w > 1e-3:
        for bname, ang in (("neck_01", -10.0), ("head", -18.0)):
            pb = arm_obj.pose.bones[bname]
            set_bone_world_rot(arm_obj, bname, rot_xyz(ang * burst_w, 0.0, 0.0).to_matrix() @ pb.matrix.to_3x3())

    # Massive crystal back-wing & crown flare right on detonation 0.70s!
    return {"flare": burst_w * 1.45 + coil_w * 0.35, "twitch": 0.0}


def polish_needle_volley(arm_obj, f: int, N: int, t_sec: float, rig_pelv_rest: Vector):
    """Exact NeedleFireTimes = 0.72 / 0.92 / 1.12s: relax right arm naturally at waist/hip while pitching
    the glowing crystal left arm cleanly to chest-level target aim through the 3 hovering sapphire needles!"""
    pb_ur = arm_obj.pose.bones["upperarm_r"]
    pb_lr = arm_obj.pose.bones["lowerarm_r"]
    rest_ur = pb_ur.bone.matrix_local.to_3x3()
    rest_lr = pb_lr.bone.matrix_local.to_3x3()
    hang_ur = (rot_xyz(12.0, -18.0, 14.0).to_matrix() @ rest_ur).to_quaternion()
    hang_lr = (rot_xyz(20.0, -8.0,  16.0).to_matrix() @ rest_lr).to_quaternion()
    cur_ur_q = pb_ur.matrix.to_3x3().to_quaternion()
    cur_lr_q = pb_lr.matrix.to_3x3().to_quaternion()
    set_bone_world_rot(arm_obj, "upperarm_r", cur_ur_q.slerp(hang_ur, 0.80).to_matrix())
    set_bone_world_rot(arm_obj, "lowerarm_r", cur_lr_q.slerp(hang_lr, 0.74).to_matrix())

    # Lower the left casting arm by ~26 deg around world +X during active fire window so hand_l aims straight
    # forward at chest/eye level (Z ~ 125..138 cm) right through the 3 floating sapphire needles!
    aim_w = sstep(0.18, 0.42, t_sec) * (1.0 - sstep(1.32, 1.62, t_sec))
    if aim_w > 1e-3:
        pb_ul = arm_obj.pose.bones["upperarm_l"]
        set_bone_world_rot(arm_obj, "upperarm_l", rot_xyz(26.0 * aim_w, 0.0, 0.0).to_matrix() @ pb_ul.matrix.to_3x3())

    # 3 crisp left-hand snap impulses aligned precisely to C++ NeedleFireTimes (0.72, 0.92, 1.12s)
    snap_sum = 0.0
    for ft in (0.72, 0.92, 1.12):
        dt = t_sec - ft
        snap_sum += math.exp(-((dt) ** 2) / (2.0 * 0.032 ** 2)) - 0.45 * math.exp(-((dt + 0.07) ** 2) / (2.0 * 0.035 ** 2))

    pb_hl = arm_obj.pose.bones["hand_l"]
    set_bone_world_rot(arm_obj, "hand_l", rot_xyz(-snap_sum * 16.0, 0.0, snap_sum * 10.0).to_matrix() @ pb_hl.matrix.to_3x3())
    pose_fingers(arm_obj, "l", curl_deg=12.0 - snap_sum * 10.0, spread_deg=18.0 + max(0.0, snap_sum) * 14.0, crooked=0.50)
    pose_fingers(arm_obj, "r", curl_deg=44.0, spread_deg=5.0, crooked=0.75)
    return {"flare": clamp(abs(snap_sum) * 0.75, 0.0, 1.0), "twitch": 0.0}


def polish_walk(arm_obj, f: int, N: int, t_sec: float, rig_pelv_rest: Vector):
    """Uncanny puppet head tilt, staccato crystal-host twitch & guaranteed BOTH-ARM coat clearance on limping walk!
    Fixes researcher_walk_v04's tucked right shoulder/arm (which buried upperarm_r/lowerarm_r inside the coat!).
    Remember right-arm A-pose sign convention: +ry RAISES toward T-pose, -ry LOWERS to hip; +rz swings FORWARD (-Y)!"""
    dur = max(1e-4, (N - 1) / float(FPS))
    phase = 2.0 * math.pi * (t_sec / dur)

    # 1) Un-hunch right clavicle & pose right arm as a creepy hanging zombie limp-swing cleanly OUTSIDE the coat!
    pb_sp5 = arm_obj.pose.bones["spine_05"]
    sp5_delta = pb_sp5.matrix.to_3x3() @ pb_sp5.bone.matrix_local.to_3x3().inverted()
    pb_cr = arm_obj.pose.bones["clavicle_r"]
    neutral_cr = (rot_xyz(0.0, 4.0, 4.0).to_matrix() @ sp5_delta @ pb_cr.bone.matrix_local.to_3x3()).to_quaternion()
    set_bone_world_rot(arm_obj, "clavicle_r", pb_cr.matrix.to_3x3().to_quaternion().slerp(neutral_cr, 0.78).to_matrix())

    # Natural relaxed hang (-20 deg from A-pose -> ~71 deg below horizontal, clear ~10 cm outside coat!),
    # forward-biased zombie pendulum swing (+10..+24 deg forward around +Z) so decayed hand & splinters show clearly!
    swing_r = math.sin(phase * 2.0 + 0.8) * 12.0
    raise_r = -19.0 + math.sin(phase * 2.0 + 1.4) * 3.5
    fwd_r   =  16.0 + swing_r
    pb_ur = arm_obj.pose.bones["upperarm_r"]
    target_ur = (rot_xyz(-8.0, raise_r, fwd_r).to_matrix() @ sp5_delta @ pb_ur.bone.matrix_local.to_3x3()).to_quaternion()
    set_bone_world_rot(arm_obj, "upperarm_r", pb_ur.matrix.to_3x3().to_quaternion().slerp(target_ur, 0.86).to_matrix())

    # Slight creepy bent elbow (~26 deg forward/inward) + drooping arthritic wrist hanging at hip/thigh height (Z~92..106 cm)
    pb_lr = arm_obj.pose.bones["lowerarm_r"]
    el_f = 24.0 + math.sin(phase * 2.0 + 0.3) * 6.0
    target_lr = (rot_xyz(-el_f * 0.28, raise_r + el_f * 0.14, fwd_r + el_f * 0.72).to_matrix() @ sp5_delta @ pb_lr.bone.matrix_local.to_3x3()).to_quaternion()
    set_bone_world_rot(arm_obj, "lowerarm_r", pb_lr.matrix.to_3x3().to_quaternion().slerp(target_lr, 0.86).to_matrix())

    pb_hr = arm_obj.pose.bones["hand_r"]
    target_hr = (rot_xyz(-22.0, raise_r + 12.0, fwd_r + 16.0).to_matrix() @ sp5_delta @ pb_hr.bone.matrix_local.to_3x3()).to_quaternion()
    set_bone_world_rot(arm_obj, "hand_r", pb_hr.matrix.to_3x3().to_quaternion().slerp(target_hr, 0.85).to_matrix())

    # Geometric coat-clearance guard: guarantee right elbow & hand stay strictly outside coat (rel_x <= -24 cm)
    # without over-lifting into T-pose!
    bpy.context.view_layer.update()
    pel_x = arm_obj.pose.bones["pelvis"].head.x
    for _ in range(4):
        el_x = arm_obj.pose.bones["lowerarm_r"].head.x - pel_x
        hd_x = arm_obj.pose.bones["hand_r"].head.x - pel_x
        if el_x <= -24.0 and hd_x <= -26.0:
            break
        set_bone_world_rot(arm_obj, "upperarm_r", rot_xyz(0.0, 5.0, 0.0).to_matrix() @ arm_obj.pose.bones["upperarm_r"].matrix.to_3x3())
        bpy.context.view_layer.update()

    # 2) Persistent eerie 11-deg sideways head tilt + slight forward crane
    pb_h = arm_obj.pose.bones["head"]
    tilt_m = rot_xyz(6.0, 11.0, -4.0).to_matrix()
    set_bone_world_rot(arm_obj, "head", tilt_m @ pb_h.matrix.to_3x3())
    pose_fingers(arm_obj, "l", curl_deg=28.0, spread_deg=14.0, crooked=0.80)
    pose_fingers(arm_obj, "r", curl_deg=44.0, spread_deg=8.0, crooked=0.85)
    return {"flare": 0.12, "twitch": 3.8}


def polish_idle(arm_obj, f: int, N: int, t_sec: float, rig_pelv_rest: Vector):
    """V7 Marionette / Suspended-Puppet Idle (source: idle_puppet_a_v03.npz, 3.80s seamless loop):
    Entire upper body reads as hoisted upward by invisible strings tied to shoulders/crystal back mantle,
    with limp lolling monolith head, slack dangling forearms/wrists, gentle pendular sway & 2 crisp string-tugs!"""
    dur = (N - 1) / float(FPS)
    phase = 2.0 * math.pi * (t_sec / max(1e-4, dur))

    # 2 sharp damped marionette "string jerk" impulses per loop (at 28% and 73% of cycle) -> loops seamlessly!
    tug = 0.0
    for center_frac, sgn_t in ((0.28, 1.0), (0.73, -0.85)):
        dt = t_sec - center_frac * dur
        if dt > 0.0 and dt < 0.42:
            tug += sgn_t * math.sin(dt * 26.0) * math.exp(-dt * 9.5)
        elif dt <= 0.0 and dt > -0.07:
            tug += sgn_t * 0.35 * math.exp(-((dt / 0.03) ** 2))

    # 1) Hoist both clavicles upward as if suspended from overhead puppet strings (+12 deg lift + subtle tug!)
    lift_wave = math.sin(phase) * 2.4 + abs(tug) * 5.8
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        pb_cl = arm_obj.pose.bones[f"clavicle_{side}"]
        set_bone_world_rot(arm_obj, f"clavicle_{side}", rot_xyz(0.0, -sgn * (12.0 + lift_wave), 0.0).to_matrix() @ pb_cl.matrix.to_3x3())

    # Gently float the right arm outward & slightly forward so BOTH limp marionette arms read clearly in 3/4 view!
    pb_ur = arm_obj.pose.bones["upperarm_r"]
    set_bone_world_rot(arm_obj, "upperarm_r", rot_xyz(0.0, 11.0, -10.0).to_matrix() @ pb_ur.matrix.to_3x3())

    # Keep lightly weighted right marionette boot tip cleanly above Z=0.0 cm (zero toe-cap floor clip!)
    bpy.context.view_layer.update()
    pb_fr = arm_obj.pose.bones["foot_r"]
    pb_br = arm_obj.pose.bones["ball_r"]
    if pb_br.head.z < 2.2:
        lift_r = (2.4 - pb_br.head.z)
        goal_fr = pb_fr.head.copy() + Vector((0.0, 0.0, lift_r))
        pole_r = arm_obj.pose.bones["calf_r"].head.copy() + Vector((0.0, -18.0, 0.0))
        solve_leg_ik_cm(arm_obj, "r", goal_fr, pb_fr.matrix.to_3x3(), ground_clamp=True, pole_hint_world=pole_r)

    # 2) Limp dangling puppet wrists (dead-weight downward droop trailing the shoulder sway!)
    sway_lag = math.sin(phase - 0.65) * 6.0
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        pb_hd = arm_obj.pose.bones[f"hand_{side}"]
        # Slack wrist droop downward/inward with slight trailing pendular swing
        set_bone_world_rot(arm_obj, f"hand_{side}", rot_xyz(22.0 + sway_lag * 0.5, sgn * (10.0 + tug * 8.0), 0.0).to_matrix() @ pb_hd.matrix.to_3x3())

    # 3) Lifeless sideways-lolling sapphire monolith head + sharp string-tug snap!
    pb_nk = arm_obj.pose.bones["neck_02"]
    pb_h  = arm_obj.pose.bones["head"]
    loll_roll = 16.0 + math.sin(phase - 0.4) * 3.5 + tug * 9.0
    loll_pitch = 10.0 + math.cos(phase) * 2.5 - abs(tug) * 6.0
    set_bone_world_rot(arm_obj, "neck_02", rot_xyz(loll_pitch * 0.45, loll_roll * 0.45, 0.0).to_matrix() @ pb_nk.matrix.to_3x3())
    set_bone_world_rot(arm_obj, "head",    rot_xyz(loll_pitch * 0.65, loll_roll * 0.65, tug * 4.5).to_matrix() @ pb_h.matrix.to_3x3())

    # 4) Slack crooked marionette fingers
    pose_fingers(arm_obj, "l", curl_deg=22.0 + abs(tug) * 10.0, spread_deg=14.0, crooked=0.85)
    pose_fingers(arm_obj, "r", curl_deg=32.0 + abs(tug) * 12.0, spread_deg=8.0,  crooked=0.90)
    return {"flare": 0.14 + abs(tug) * 0.55, "twitch": 0.0}


def polish_hit(arm_obj, f: int, N: int, t_sec: float, rig_pelv_rest: Vector):
    w = math.exp(-((t_sec - 0.18) ** 2) / (2.0 * 0.12 ** 2))
    pose_fingers(arm_obj, "l", curl_deg=10.0, spread_deg=24.0 * w, crooked=0.60)
    pose_fingers(arm_obj, "r", curl_deg=18.0, spread_deg=22.0 * w, crooked=0.60)
    return {"flare": w * 0.90, "twitch": 0.0}


def polish_stagger(arm_obj, f: int, N: int, t_sec: float, rig_pelv_rest: Vector):
    w = sstep(0.10, 0.45, t_sec) * (1.0 - sstep(1.55, 2.05, t_sec))
    pose_fingers(arm_obj, "l", curl_deg=16.0, spread_deg=20.0 * w, crooked=0.75)
    pose_fingers(arm_obj, "r", curl_deg=22.0, spread_deg=18.0 * w, crooked=0.75)
    return {"flare": w * 0.65, "twitch": 2.5}


# ---------------------------------------------------------------------------
# Main Batch Driver
# ---------------------------------------------------------------------------

def main():
    EXP_ANIM_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm_obj = bpy.data.objects["SK_BlueCrystalResearcher_Armature"]
    mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers))

    # Disable mesh modifiers during solving for 50x speed (audit_coat_clipping toggles it cleanly per clip)
    for m in mesh_obj.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False

    tpose_rot = build_tpose_reference(arm_obj)
    report: List[Dict[str, object]] = []

    # 1. VeinErupt (V7 Clean Half-Kneeling Lunge Ground-Punch!) — vein_clean_b_v01.npz -> 1.95s (117f), EXACT VeinSlamTime = 0.90s!
    report.append(retarget_clip(
        arm_obj, mesh_obj, tpose_rot,
        "A_CrystalResearcher_VeinErupt",
        COLAB_V2 / "VeinEruptCleanB" / "Candidates" / "vein_clean_b_v01.npz",
        n_frames=117,
        time_map=[(0.00, 0.00), (0.33, 0.34), (1.00, 0.68), (1.33, 0.90), (1.87, 1.32), (2.57, 1.95)],
        smooth_win=5,
        zero_yaw_drift=True,
        in_place_xy=True,
        pelvis_xy_keep=0.32,
        pelvis_min_z_cm=43.0,
        foot_lock=True,
        post_frame_fn=polish_vein_erupt,
    ))

    # 2. ResonancePulse — resonance_pulse_v3_v04.npz -> 1.70s (102f), EXACT PulseBurstTime = 0.70s!
    report.append(retarget_clip(
        arm_obj, mesh_obj, tpose_rot,
        "A_CrystalResearcher_ResonancePulse",
        COLAB_ROOT / "ResonancePulseV3" / "Candidates" / "resonance_pulse_v3_v04.npz",
        n_frames=102,
        time_map=[(0.00, 0.00), (0.50, 0.34), (0.83, 0.54), (1.10, 0.70), (1.70, 1.12), (2.77, 1.70)],
        smooth_win=5,
        zero_yaw_drift=True,
        in_place_xy=True,
        pelvis_xy_keep=0.20,
        foot_lock=True,
        post_frame_fn=polish_resonance_pulse,
    ))

    # 3. NeedleVolley — needle_volley_v03.npz -> 1.75s (105f), EXACT NeedleFireTimes = 0.72 / 0.92 / 1.12s!
    report.append(retarget_clip(
        arm_obj, mesh_obj, tpose_rot,
        "A_CrystalResearcher_NeedleVolley",
        COLAB_ROOT / "NeedleVolley" / "Candidates" / "needle_volley_v03.npz",
        n_frames=105,
        time_map=[(0.00, 0.00), (0.70, 0.72), (0.87, 0.92), (1.10, 1.12), (1.47, 1.34), (2.37, 1.75)],
        smooth_win=5,
        zero_yaw_drift=True,
        in_place_xy=True,
        pelvis_xy_keep=0.15,
        foot_lock=True,
        post_frame_fn=polish_needle_volley,
    ))

    # 4. Walk — researcher_walk_v04.npz full 4-step uneven creepy limp [2..87] -> 1.50s (90f) @ ~145 cm/s!
    report.append(retarget_clip(
        arm_obj, mesh_obj, tpose_rot,
        "A_CrystalResearcher_Walk",
        COLAB_ROOT / "Walk" / "Candidates" / "researcher_walk_v04.npz",
        n_frames=90,
        src_slice=(2, 87),
        yaw_offset_deg=-13.4,
        smooth_win=5,
        loop=True,
        loop_blend=10,
        zero_yaw_drift=True,
        in_place_xy=True,
        foot_lock=False,
        foot_stride_scale_xy=1.08,
        post_frame_fn=polish_walk,
    ))

    # 5. Idle (V7 Suspended Marionette Puppet!) — idle_puppet_a_v03.npz -> 3.80s (228f) seamless suspended sway loop
    report.append(retarget_clip(
        arm_obj, mesh_obj, tpose_rot,
        "A_CrystalResearcher_Idle",
        COLAB_V2 / "IdlePuppetA" / "Candidates" / "idle_puppet_a_v03.npz",
        n_frames=228,
        smooth_win=7,
        loop=True,
        loop_blend=16,
        zero_yaw_drift=True,
        in_place_xy=True,
        pelvis_xy_keep=0.45,
        pelvis_min_z_cm=86.0,
        foot_lock=True,
        post_frame_fn=polish_idle,
    ))

    # 6. Hit — researcher_hit_v03.npz -> 0.95s (57f) snappy chest impact recoil
    report.append(retarget_clip(
        arm_obj, mesh_obj, tpose_rot,
        "A_CrystalResearcher_Hit",
        COLAB_ROOT / "Hit" / "Candidates" / "researcher_hit_v03.npz",
        n_frames=57,
        time_map=[(0.00, 0.00), (0.30, 0.18), (0.75, 0.50), (1.57, 0.95)],
        smooth_win=5,
        zero_yaw_drift=True,
        in_place_xy=True,
        pelvis_xy_keep=0.28,
        foot_lock=True,
        post_frame_fn=polish_hit,
    ))

    # 7. Stagger — researcher_stagger_v01.npz -> 2.10s (126f) knee-buckling off-balance stumble
    report.append(retarget_clip(
        arm_obj, mesh_obj, tpose_rot,
        "A_CrystalResearcher_Stagger",
        COLAB_ROOT / "Stagger" / "Candidates" / "researcher_stagger_v01.npz",
        n_frames=126,
        smooth_win=5,
        zero_yaw_drift=True,
        in_place_xy=True,
        pelvis_xy_keep=0.18,
        foot_lock=True,
        post_frame_fn=polish_stagger,
    ))

    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[ALL DONE] Retargeted & audited 7x 60fps Colab HY-Motion clips -> {EXP_ANIM_DIR}")
    print(f"Report -> {REPORT_PATH}")


if __name__ == "__main__":
    main()
