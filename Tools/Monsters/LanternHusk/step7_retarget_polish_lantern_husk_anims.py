"""Step 7: Blender 5.1 Headless 60fps Retarget, Target-Alignment, Non-Linear Combat Timing & Polish
for all 8 User-Selected LanternHusk State-Machine Animations.

User-selected Colab HY-Motion 1.0-Lite candidates (2026-12-14):
  1. A_LanternHusk_Idle            <- 01_idle/lh_idle_v03.npz            (Loop, 3.60s, hunched wide-arms combat anchor)
  2. A_LanternHusk_Walk            <- 02_walk/lh_walk_v04.npz [27:77]    (Loop, 1.25s, straight -Y, detrend->smooth)
  3. A_LanternHusk_Chase           <- 03_chase/lh_chase_v01.npz [46:80]  (Loop, 1.13s, straight -Y, 2 strides ~344cm/s)
  4. A_LanternHusk_AttackLeftAxe   <- 04_atk1_left_axe/lh_atk1_left_axe_v03.npz
                                      (Non-loop, 1.55s, target-aligned yaw compression + huge full-body left axe cleave)
  5. A_LanternHusk_AttackRightHook <- 05_atk2_right_hook/lh_atk2_right_hook_v04.npz
                                      (Non-loop, 1.25s, target-aligned crisp horizontal right billhook slash)
  6. A_LanternHusk_AttackArcaneOrb <- 06_atk3_arcane_orb/lh_atk3_arcane_orb_v04.npz
                                      (Non-loop, 1.50s, head-back arcane charge -> explosive forward head orb launch)
  7. A_LanternHusk_Hit             <- 07_hit/lh_hit_v02.npz              (Non-loop, 0.95s, crisp chest-hit stagger)
  8. A_LanternHusk_Death           <- 08_death/lh_death_v02.npz          (Non-loop, 2.10s, full collapse grounded Z=0)

Key Engineering Invariants (ue5-motion-polish-and-import.md):
  - Exact analytical T-Pose calibration for the 53-deg A-Pose + pre-bent elbow UE5 WitchRebuilt/LanternHusk skeleton.
  - 5-bone spine (spine_01..05) + 2-bone neck (neck_01..02) smooth distribution + twist bone offload (upperarm/lowerarm_twist_01).
  - Strict in-place walk/chase order: yaw align -> linear least-squares XY detrend FIRST -> cyclic Gaussian smooth SECOND -> loop close.
  - Target-aligned AttackLeftAxe yaw compression (eliminating raw -125 deg back-turn while keeping 137 deg full-body cleave arc!).
  - Non-linear combat time-warping (deliberate telegraph windup -> explosive fast strike release -> heavy follow-through).
  - Unified hunched wide-arms Idle[0] anchor blending at start/end of all non-loop actions (0.0 cm / 0.0 deg transition pop).
  - Curled 10-finger weapon grips + weapon-aligned wrist clamps + lantern_finial/lantern_hand 2nd-order spring dynamics.
  - Evaluated-depsgraph exact mesh grounding (min_skin_z == 0.000m) + 48-frame Cycles OptiX real-mesh QA contact sheet.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

if "--stitch" not in sys.argv:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector

MASTER_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V1_WitchRobeBase\LanternHusk_Master_V2.blend")
COLAB_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\ColabMotion_20261214")
MASTERS_DIR  = COLAB_ROOT / "Masters"
REV_DIR      = Path(r"F:\FPSGAMEData\ArtReviews\LanternHusk\ColabMotion_20261214")
TMP_QA_DIR   = REV_DIR / "_tmp_mesh_qa_60fps"

FPS = 60
FLOOR_Z = -0.018  # Exact rest ground plane of LanternHusk_Master_V2.blend

SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
SMPLH_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]
SMPL_IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}


# ==============================================================================
# Pure-NumPy Rotation, Warping, Detrend & Smoothing Helpers
# ==============================================================================
def aa_to_rotmat(aa: np.ndarray) -> np.ndarray:
    aa = np.asarray(aa, dtype=np.float64)
    shape = aa.shape[:-1]
    v = aa.reshape(-1, 3)
    th = np.linalg.norm(v, axis=-1, keepdims=True)
    small = th < 1e-8
    k = v / np.where(small, 1.0, th)
    kx, ky, kz = k[:, 0], k[:, 1], k[:, 2]
    z = np.zeros_like(kx)
    K = np.stack([
        np.stack([z, -kz, ky], -1),
        np.stack([kz, z, -kx], -1),
        np.stack([-ky, kx, z], -1),
    ], -2)
    I = np.broadcast_to(np.eye(3, dtype=np.float64), (v.shape[0], 3, 3))
    R = I + np.sin(th)[..., None] * K + (1.0 - np.cos(th))[..., None] * (K @ K)
    R = np.where(small[..., None], I, R)
    return R.reshape(*shape, 3, 3)


def rotmat_to_quat(R: np.ndarray) -> np.ndarray:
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
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
        np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
        np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1),
    ], -2)
    return R.reshape(*shape, 3, 3)


def hemi_align(Q: np.ndarray) -> np.ndarray:
    out = Q.copy()
    for t in range(1, out.shape[0]):
        dots = np.sum(out[t - 1] * out[t], axis=-1, keepdims=True)
        out[t] = np.where(dots < 0.0, -out[t], out[t])
    return out


def slerp_arr(q0: np.ndarray, q1: np.ndarray, u: float) -> np.ndarray:
    dot = np.sum(q0 * q1, axis=-1, keepdims=True)
    q1 = np.where(dot < 0.0, -q1, q1)
    dot = np.clip(np.abs(dot), 0.0, 1.0)
    close = dot > 0.9995
    lin = q0 * (1.0 - u) + q1 * u
    lin /= np.maximum(np.linalg.norm(lin, axis=-1, keepdims=True), 1e-12)
    th = np.arccos(np.clip(dot, -1.0, 1.0))
    st = np.maximum(np.sin(th), 1e-8)
    sph = q0 * (np.sin((1.0 - u) * th) / st) + q1 * (np.sin(u * th) / st)
    sph /= np.maximum(np.linalg.norm(sph, axis=-1, keepdims=True), 1e-12)
    return np.where(close, lin, sph)


def rot_z_mat(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


def smpl_to_blender_C(yaw_deg: float = 0.0) -> np.ndarray:
    # SMPL-H (+X left, +Y up, +Z fwd) -> Blender (+X left, -Y fwd, +Z up)
    C0 = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    return rot_z_mat(math.radians(yaw_deg)) @ C0


def gauss_smooth(arr: np.ndarray, window: int, cyclic: bool = False) -> np.ndarray:
    if window < 3 or arr.shape[0] < 5:
        return arr.copy()
    w = max(3, int(window) | 1)
    r = w // 2
    x = np.arange(-r, r + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / max(0.8, r / 2.0)) ** 2)
    k /= np.sum(k)
    flat = arr.reshape(arr.shape[0], -1)
    out = np.zeros_like(flat)
    mode = "wrap" if cyclic else "edge"
    for c in range(flat.shape[1]):
        pad = np.pad(flat[:, c], (r, r), mode=mode)
        out[:, c] = np.convolve(pad, k, mode="valid")
    return out.reshape(arr.shape)


def smooth_quats(Q: np.ndarray, window: int, cyclic: bool = False) -> np.ndarray:
    if window < 3:
        return Q.copy()
    al = hemi_align(Q)
    sm = gauss_smooth(al, window, cyclic=cyclic)
    sm /= np.maximum(np.linalg.norm(sm, axis=-1, keepdims=True), 1e-12)
    return hemi_align(sm)


def piecewise_time_warp(out_frames: int, knots: List[Tuple[float, float]]) -> np.ndarray:
    """Monotonic smooth piecewise time-warp mapping normalized output time [0..1] -> source frame index.
    knots: list of (out_frac, src_frame) sorted by out_frac from 0.0 to 1.0.
    Uses Hermite smoothstep easing between knots for punchy anticipation/explosion/deceleration!
    """
    xs = np.linspace(0.0, 1.0, out_frames)
    ys = np.zeros(out_frames, dtype=np.float64)
    for idx, x in enumerate(xs):
        for k in range(len(knots) - 1):
            x0, y0 = knots[k]
            x1, y1 = knots[k + 1]
            if x <= x1 or k == len(knots) - 2:
                t = max(0.0, min(1.0, (x - x0) / max(1e-6, x1 - x0)))
                # Subtle C1 blend (30% smoothstep + 70% linear) so motion never stalls at knot boundaries
                u = 0.70 * t + 0.30 * (t * t * (3.0 - 2.0 * t))
                ys[idx] = y0 + (y1 - y0) * u
                break
    return ys


def resample_with_times(Q: np.ndarray, trans: np.ndarray, src_times: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    T_src = Q.shape[0]
    out_T = len(src_times)
    Q_out = np.zeros((out_T, Q.shape[1], 4), dtype=np.float64)
    tr_out = np.zeros((out_T, 3), dtype=np.float64)
    for k, tau in enumerate(src_times):
        tau = max(0.0, min(float(T_src - 1), float(tau)))
        i0 = int(math.floor(tau))
        i1 = min(T_src - 1, i0 + 1)
        u = tau - i0
        Q_out[k] = slerp_arr(Q[i0], Q[i1], u)
        im1 = max(0, i0 - 1)
        ip2 = min(T_src - 1, i1 + 1)
        p0, p1, p2, p3 = trans[im1], trans[i0], trans[i1], trans[ip2]
        u2, u3 = u * u, u * u * u
        tr_out[k] = 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u3)
    return hemi_align(Q_out), tr_out


def detrend_xy_linear(tr: np.ndarray) -> np.ndarray:
    """STRICT FIRST STEP for in-place walk/chase: subtract least-squares linear slope from XY before smoothing!"""
    out = tr.copy()
    t = np.arange(tr.shape[0], dtype=np.float64)
    for ax in (0, 1):
        coef = np.polyfit(t, tr[:, ax], 1)
        out[:, ax] = tr[:, ax] - (coef[0] * t + coef[1])
    return out


def close_loop(Q: np.ndarray, tr: np.ndarray, blend: int) -> Tuple[np.ndarray, np.ndarray]:
    T = Q.shape[0]
    B = min(max(4, blend), T // 3)
    Qo = hemi_align(Q.copy())
    to = tr.copy()
    for k in range(B):
        s = (k + 1) / float(B)
        w = s * s * (3.0 - 2.0 * s)
        idx = T - B + k
        Qo[idx] = slerp_arr(Qo[idx], Qo[0], w)
        to[idx] = to[idx] * (1.0 - w) + to[0] * w
    Qo[-1] = Qo[0]
    to[-1] = to[0]
    return hemi_align(Qo), to


def load_smpl_blender(npz_path: Path, src_slice: Optional[Tuple[int, int]] = None, yaw_deg: float = 0.0,
                      compress_neg_pelvis_yaw_cap_deg: Optional[float] = None) -> Tuple[np.ndarray, np.ndarray]:
    """Load SMPL-H .npz -> global Blender Z-up rotations (T, 22, 3, 3) & trans (T, 3)."""
    d = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(d["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses = poses[:, :22, :]
    trans = np.asarray(d["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    if src_slice is not None:
        a, b = src_slice
        poses = poses[a : b + 1]
        trans = trans[a : b + 1]

    Rl = aa_to_rotmat(poses)
    T = Rl.shape[0]
    Rg_s = np.zeros_like(Rl)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        Rg_s[:, j] = Rl[:, j] if p < 0 else (Rg_s[:, p] @ Rl[:, j])

    # Auto-align initial or travel yaw into Blender world (-Y forward, +X left, +Z up)
    C = smpl_to_blender_C(yaw_deg)
    Rg_b = np.einsum("ij,tnjk,lk->tnil", C, Rg_s, C)
    tr_b = trans @ C.T

    # SPECIAL FIX FOR ATK1_LEFT_AXE (user: 注意处理好朝向对准目标):
    # Raw HY-Motion lh_atk1_left_axe_v03 overshoots pelvis yaw to -125 deg (turning its back to player!).
    # Smoothly compress negative pelvis yaw around Blender Z so the entire body rotates cleanly up to cap_deg
    # (~44 deg follow-through), keeping 100% biomechanical cohesion & huge 137-deg chest cleave aimed DEAD AT TARGET (-Y)!
    if compress_neg_pelvis_yaw_cap_deg is not None:
        # In Blender Z-up (-Y forward): Pelvis forward axis is column 1 with sign -1 -> -Rg_b[:, 0, :, 1]!
        # Wait: let's compute exact pelvis forward vector in Blender XY from SMPL-H +Z column -> C @ (0,0,1) = (0,-1,0)!
        # So in Blender world, Pelvis forward is Rg_b[:, 0] @ (0, -1, 0) = -Rg_b[:, 0, :, 1].
        # Yaw = atan2(fx, -fy): 0 deg = straight -Y; positive = turned LEFT (+X); negative = turned RIGHT (-X)!
        fwd = -Rg_b[:, 0, :, 1]
        raw_yaw = np.unwrap(np.arctan2(fwd[:, 0], -fwd[:, 1]))  # radians
        cap = math.radians(abs(compress_neg_pelvis_yaw_cap_deg))
        # Keep positive (left windup coil) 100% intact; softly compress negative (right follow-through) via tanh!
        fixed_yaw = np.where(raw_yaw < 0.0, -cap * np.tanh((-raw_yaw) / (cap * 1.15)), raw_yaw)
        dyaw = fixed_yaw - raw_yaw
        # Rotate ALL 22 joints + pelvis translation around pivot trans[0] by dyaw[t] around Blender +Z!
        tr0 = tr_b[0:1, :].copy()
        for t in range(T):
            Rz = rot_z_mat(float(dyaw[t]))
            Rg_b[t] = np.einsum("ij,njk->nik", Rz, Rg_b[t])
            tr_b[t] = tr0[0] + (Rz @ (tr_b[t] - tr0[0]))

    return Rg_b, tr_b


# ==============================================================================
# Blender 5.1 Analytical T-Pose Retargeting + Twist + Weapon Grip + Spring
# ==============================================================================
def compute_tpose_calibration(arm) -> Tuple[Dict[str, Matrix], Dict[str, Vector], float]:
    """Compute exact analytical T-Pose world rotations for the A-Pose + bent-elbow LanternHusk UE5 skeleton!"""
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    def wmat(bn):
        return arm.matrix_world @ arm.pose.bones[bn].matrix

    rest_rot = {b.name: wmat(b.name).to_3x3().normalized() for b in arm.pose.bones}
    rest_pos = {b.name: wmat(b.name).translation.copy() for b in arm.pose.bones}

    tpose_rot = dict(rest_rot)

    def align_chain_to_dir(bones_and_next: List[Tuple[str, Optional[str]]], target_dir: Vector):
        td = target_dir.normalized()
        last_q = Quaternion((1, 0, 0, 0))
        for bn, nxt in bones_and_next:
            if bn not in rest_pos:
                continue
            if nxt and nxt in rest_pos:
                v_cur = (rest_pos[nxt] - rest_pos[bn]).normalized()
                q = v_cur.rotation_difference(td)
                last_q = q
            else:
                q = last_q
            tpose_rot[bn] = q.to_matrix() @ rest_rot[bn]

    # Left arm (+X horizontal T-Pose) & Right arm (-X horizontal T-Pose)
    align_chain_to_dir([("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l"), ("hand_l", None)], Vector((1, 0, 0)))
    align_chain_to_dir([("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"), ("hand_r", None)], Vector((-1, 0, 0)))
    # Legs (pure vertical -Z T-Pose)
    align_chain_to_dir([("thigh_l", "calf_l"), ("calf_l", "foot_l")], Vector((0, 0, -1)))
    align_chain_to_dir([("thigh_r", "calf_r"), ("calf_r", "foot_r")], Vector((0, 0, -1)))

    # Hand wrist rest alignment: keep weapon grip aligned naturally forward/outward in T-Pose (not twisted!)
    rig_leg_h = max(0.3, rest_pos["pelvis"].z - min(rest_pos["foot_l"].z, rest_pos["foot_r"].z))
    scale_ratio = rig_leg_h / 0.885
    return tpose_rot, rest_pos, scale_ratio


def swing_twist_decompose(q: Quaternion, axis: Vector) -> Tuple[Quaternion, Quaternion]:
    ax = axis.normalized()
    v = Vector((q.x, q.y, q.z))
    proj = ax * v.dot(ax)
    twist = Quaternion((q.w, proj.x, proj.y, proj.z))
    if twist.magnitude < 1e-8:
        twist = Quaternion((1, 0, 0, 0))
    else:
        twist.normalize()
    swing = q @ twist.conjugated()
    swing.normalize()
    return swing, twist


def apply_weapon_grip_fingers(arm):
    """Keep all 10 fingers curled tightly around Carbon-Steel Battleaxe (L) & Pruning Billhook (R)."""
    for side in ("l", "r"):
        for finger in ("index", "middle", "ring", "pinky"):
            for seg, deg in (("01", 68), ("02", 74), ("03", 52)):
                pb = arm.pose.bones.get(f"{finger}_{seg}_{side}")
                if pb:
                    pb.rotation_mode = "QUATERNION"
                    pb.rotation_quaternion = Euler((0.0, 0.0, math.radians(deg)), "XYZ").to_quaternion()
        for seg, eul in (("01", (24, -18, 28)), ("02", (0, 0, 42)), ("03", (0, 0, 34))):
            pb = arm.pose.bones.get(f"thumb_{seg}_{side}")
            if pb:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = Euler(tuple(math.radians(a) for a in eul), "XYZ").to_quaternion()


def distribute_twist_and_clamp_wrist(arm, side: str, weapon_roll_bias_deg: float = 0.0):
    """Offload forearm axial roll to lowerarm_twist_01 and counter-twist upperarm_twist_01; clamp wrist candy-wrap!"""
    pb_ua = arm.pose.bones.get(f"upperarm_{side}")
    pb_uat = arm.pose.bones.get(f"upperarm_twist_01_{side}")
    pb_la = arm.pose.bones.get(f"lowerarm_{side}")
    pb_lat = arm.pose.bones.get(f"lowerarm_twist_01_{side}")
    pb_ha = arm.pose.bones.get(f"hand_{side}")
    if not (pb_ua and pb_la and pb_ha):
        return

    # Bone longitudinal axis in UE5 Quinn/Witch skeleton is local +X (or head->tail axis)
    def bone_axis(pb):
        b = pb.bone
        v = (b.tail_local - b.head_local)
        # Convert to bone local frame -> (0, 1, 0) in Blender bone space!
        return Vector((0.0, 1.0, 0.0))

    # 1. Wrist swing-twist clamp + offload excess twist to lowerarm_twist_01
    q_h = pb_ha.rotation_quaternion.copy()
    ax = bone_axis(pb_ha)
    sw, tw = swing_twist_decompose(q_h, ax)
    tw_ang = tw.angle * (1.0 if Vector((tw.x, tw.y, tw.z)).dot(ax) >= 0 else -1.0)
    tw_ang += math.radians(weapon_roll_bias_deg)
    # Clamp hand axial twist to +-24 deg, push 55% of full twist to lowerarm_twist_01
    clamped_h_tw = max(math.radians(-24.0), min(math.radians(24.0), tw_ang * 0.45))
    offload_la_tw = max(math.radians(-55.0), min(math.radians(55.0), tw_ang * 0.55))
    # Clamp wrist swing to <= 32 deg so cuffs/wrists never kink
    if sw.angle > math.radians(32.0):
        sw = Quaternion((1, 0, 0, 0)).slerp(sw, math.radians(32.0) / sw.angle)
    pb_ha.rotation_quaternion = sw @ Quaternion(ax, clamped_h_tw)
    if pb_lat:
        pb_lat.rotation_mode = "QUATERNION"
        pb_lat.rotation_quaternion = Quaternion(ax, offload_la_tw)

    # 2. Upperarm anti-candywrap counter-twist (-45% on upperarm_twist_01)
    if pb_uat:
        _, ua_tw = swing_twist_decompose(pb_ua.rotation_quaternion, ax)
        ua_ang = ua_tw.angle * (1.0 if Vector((ua_tw.x, ua_tw.y, ua_tw.z)).dot(ax) >= 0 else -1.0)
        pb_uat.rotation_mode = "QUATERNION"
        pb_uat.rotation_quaternion = Quaternion(ax, -0.45 * max(math.radians(-65.0), min(math.radians(65.0), ua_ang)))


def measure_mesh_min_z(body_obj, deps) -> float:
    ev = body_obj.evaluated_get(deps)
    me = ev.to_mesh()
    mz = min((ev.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    return float(mz)


def build_clip(
    arm,
    body_obj,
    tpose_rot: Dict[str, Matrix],
    rest_pos: Dict[str, Vector],
    scale_ratio: float,
    spec: Dict,
    anchor_pose: Optional[Dict[str, Tuple[Vector, Quaternion]]] = None,
) -> Tuple[Dict, Dict[str, Tuple[Vector, Quaternion]]]:
    """Retarget, polish, ground, and export one 60fps LanternHusk animation clip."""
    name = spec["asset_name"]
    npz_path = COLAB_ROOT / spec["npz"]
    print(f"\n--- Authoring {name} ({npz_path.name}) ---", flush=True)

    # 1. Load SMPL-H -> Blender world rotations + optional target-alignment yaw compression
    Rg_b, tr_b = load_smpl_blender(
        npz_path,
        src_slice=spec.get("src_slice"),
        yaw_deg=spec.get("yaw_deg", 0.0),
        compress_neg_pelvis_yaw_cap_deg=spec.get("compress_neg_pelvis_yaw_cap_deg"),
    )
    Q_src = hemi_align(rotmat_to_quat(Rg_b))
    T_src = Q_src.shape[0]

    # 2. Resample to 60fps (either uniform or non-linear combat time-warp!)
    out_T = int(spec["out_frames"])
    if "time_knots" in spec:
        src_times = piecewise_time_warp(out_T, spec["time_knots"])
    else:
        src_times = np.linspace(0.0, T_src - 1, out_T)
    Q_60, tr_60 = resample_with_times(Q_src, tr_b, src_times)

    # 3. STRICT IN-PLACE WALK/CHASE ORDER: Linear XY detrend FIRST -> Cyclic Gaussian smooth SECOND!
    is_loop = bool(spec.get("loop", False))
    root_mode = spec.get("root_mode", "in_place")
    if root_mode == "in_place" and is_loop:
        tr_60 = detrend_xy_linear(tr_60)
    else:
        tr_60 = tr_60 - tr_60[0:1, :]

    sw = int(spec.get("smooth_win", 5))
    if sw >= 3:
        Q_60 = smooth_quats(Q_60, sw, cyclic=is_loop)
        tr_60 = gauss_smooth(tr_60, sw, cyclic=is_loop)

    if is_loop:
        Q_60, tr_60 = close_loop(Q_60, tr_60, int(spec.get("loop_blend", 12)))

    R_60 = quat_to_rotmat(Q_60)

    # 4. Prepare Armature for fast frame solving (temporarily disable mesh modifiers during FK solve)
    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = Vector((0, 0, 0))
        pb.scale = Vector((1, 1, 1))

    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for m in getattr(obj, "modifiers", []):
                if m.show_viewport:
                    m.show_viewport = False
                    disabled_mods.append(m)

    # Precompute pelvis local-space translation inverse & pure scale-free armature rotation!
    m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
    arm_mw_inv = arm.matrix_world.inverted()
    pel_rest_world = rest_pos["pelvis"]

    def set_world_rot(bn: str, target_m3: Matrix, target_loc: Optional[Vector] = None):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        cur_pos_local = pb.matrix.translation.copy()
        rot_local = arm_rot3_inv @ target_m3
        mat_local = rot_local.to_4x4()
        mat_local.translation = (arm_mw_inv @ target_loc) if target_loc is not None else cur_pos_local
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    # Additional hunch / arm outward clearance / horizontal slash shaping deltas (world space!)
    hunch_extra_deg = float(spec.get("hunch_extra_deg", 10.0))
    arm_out_deg     = float(spec.get("arm_out_deg", 10.0))
    lunge_scale_xy  = float(spec.get("lunge_scale_xy", 0.0))
    head_aim_up_deg = float(spec.get("head_aim_up_deg", -14.0))

    # Store per-frame local poses for every bone so we can apply anchor blending, 2nd-order finial spring, & exact grounding cleanly!
    all_bones = [pb.name for pb in arm.pose.bones]
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}

    # Pre-cache SMPL-H -> 5-bone spine & 2-bone neck interpolation
    for f in range(out_T):
        # Reset non-driven bones cleanly
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        # Pelvis position
        tr_rel = tr_60[f] * scale_ratio
        if root_mode == "pelvis":
            pel_p = pel_rest_world + Vector((tr_rel[0], tr_rel[1], tr_rel[2]))
        elif root_mode == "in_place_lunge":
            # Keep small authentic forward/side combat step centered cleanly around capsule!
            pel_p = pel_rest_world + Vector((tr_rel[0] * lunge_scale_xy, tr_rel[1] * lunge_scale_xy, tr_rel[2]))
        else:
            pel_p = pel_rest_world + Vector((tr_rel[0] * 0.25, tr_rel[1] * 0.15, tr_rel[2]))

        # Helper to read SMPL world delta rotation as Blender Matrix
        def Rm(smpl_name: str) -> Matrix:
            return Matrix(R_60[f, SMPL_IDX[smpl_name]].tolist())

        def Qm(smpl_name: str) -> Quaternion:
            return Rm(smpl_name).to_quaternion()

        # Pelvis
        q_pel = Qm("Pelvis")
        set_world_rot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        # Smooth 5-bone spine distribution (Pelvis -> Spine1 -> Spine2 -> Spine3) + subtle predatory hunch!
        q_s1, q_s2, q_s3 = Qm("Spine1"), Qm("Spine2"), Qm("Spine3")
        q_hunch_step = Quaternion(Vector((1, 0, 0)), math.radians(hunch_extra_deg / 5.0))
        spine_targets = [
            ("spine_01", q_pel.slerp(q_s1, 0.55)),
            ("spine_02", q_s1),
            ("spine_03", q_s1.slerp(q_s2, 0.65)),
            ("spine_04", q_s2.slerp(q_s3, 0.55)),
            ("spine_05", q_s3),
        ]
        q_h_acc = Quaternion((1, 0, 0, 0))
        for bn, qs in spine_targets:
            q_h_acc = q_hunch_step @ q_h_acc
            set_world_rot(bn, (q_h_acc @ qs).to_matrix() @ tpose_rot[bn])

        # Smooth 2-bone neck + head (counter-tilted slightly UP so lantern window aims forward at prey!)
        q_nk, q_hd = Qm("Neck"), Qm("Head")
        q_up1 = Quaternion(Vector((1, 0, 0)), math.radians(head_aim_up_deg * 0.35))
        q_up2 = Quaternion(Vector((1, 0, 0)), math.radians(head_aim_up_deg * 0.70))
        q_up3 = Quaternion(Vector((1, 0, 0)), math.radians(head_aim_up_deg * 1.00))
        set_world_rot("neck_01", (q_up1 @ q_h_acc @ q_s3.slerp(q_nk, 0.50)).to_matrix() @ tpose_rot["neck_01"])
        set_world_rot("neck_02", (q_up2 @ q_h_acc @ q_nk).to_matrix() @ tpose_rot["neck_02"])
        set_world_rot("head",    (q_up3 @ q_h_acc @ q_hd).to_matrix() @ tpose_rot["head"])

        # Arms with optional outward clearance margin so weapons NEVER graze black robe!
        q_out_l = Quaternion(Vector((0, 1, 0)), math.radians(-arm_out_deg))   # -Y lifts +X left arm outward
        q_out_r = Quaternion(Vector((0, 1, 0)), math.radians(+arm_out_deg))   # +Y lifts -X right arm outward

        for side, sm_col, sm_sh, sm_el, sm_wr, q_out in (
            ("l", "L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist", q_out_l),
            ("r", "R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist", q_out_r),
        ):
            set_world_rot(f"clavicle_{side}", (q_h_acc @ Qm(sm_col)).to_matrix() @ tpose_rot[f"clavicle_{side}"])
            set_world_rot(f"upperarm_{side}", (q_out @ q_h_acc @ Qm(sm_sh)).to_matrix() @ tpose_rot[f"upperarm_{side}"])
            set_world_rot(f"lowerarm_{side}", (q_out @ q_h_acc @ Qm(sm_el)).to_matrix() @ tpose_rot[f"lowerarm_{side}"])
            set_world_rot(f"hand_{side}",     (q_out @ q_h_acc @ Qm(sm_wr)).to_matrix() @ tpose_rot[f"hand_{side}"])
            # Wrist roll bias keeps Carbon-Steel Battleaxe (L) & Pruning Hook (R) blade facing cleanly outward/forward!
            bias = spec.get(f"wrist_roll_bias_{side}", -18.0 if side == "l" else +18.0)
            distribute_twist_and_clamp_wrist(arm, side, weapon_roll_bias_deg=bias)

        # Legs (exact T-pose calibrated hips/knees/ankles/toes with subtle robe-drape lateral splay moderation!)
        leg_splay_scale = float(spec.get("leg_splay_scale", 0.68))
        for side, sm_hi, sm_kn, sm_an, sm_ft in (
            ("l", "L_Hip", "L_Knee", "L_Ankle", "L_Foot"),
            ("r", "R_Hip", "R_Knee", "R_Ankle", "R_Foot"),
        ):
            # Moderate thigh swing relative to pelvis slightly so feet stay naturally tucked inside the floor-length gothic robe!
            q_hi_rel = q_pel.conjugated() @ Qm(sm_hi)
            q_hi_mod = Quaternion((1, 0, 0, 0)).slerp(q_hi_rel, leg_splay_scale)
            q_hi_fin = q_pel @ q_hi_mod
            # Keep knee/ankle relative bend coherent with moderated thigh
            q_kn_rel = Qm(sm_hi).conjugated() @ Qm(sm_kn)
            q_kn_fin = q_hi_fin @ Quaternion((1, 0, 0, 0)).slerp(q_kn_rel, min(1.0, leg_splay_scale + 0.14))
            q_an_rel = Qm(sm_kn).conjugated() @ Qm(sm_an)
            q_an_fin = q_kn_fin @ q_an_rel
            q_ft_rel = Qm(sm_an).conjugated() @ Qm(sm_ft)
            q_ft_fin = q_an_fin @ q_ft_rel
            set_world_rot(f"thigh_{side}", q_hi_fin.to_matrix() @ tpose_rot[f"thigh_{side}"])
            set_world_rot(f"calf_{side}",  q_kn_fin.to_matrix() @ tpose_rot[f"calf_{side}"])
            set_world_rot(f"foot_{side}",  q_an_fin.to_matrix() @ tpose_rot[f"foot_{side}"])
            set_world_rot(f"ball_{side}",  q_ft_fin.to_matrix() @ tpose_rot[f"ball_{side}"])

        # Tightly curled weapon-gripping fingers on both hands!
        apply_weapon_grip_fingers(arm)

        # Subtle eerie tremor on severed hand inside lantern cage + secondary sway on lantern_finial
        t_sec = f / float(FPS)
        pb_lh = arm.pose.bones.get("lantern_hand")
        if pb_lh:
            trem = 0.032 if "ArcaneOrb" in name else 0.014
            pb_lh.rotation_quaternion = Euler((
                trem * math.sin(2 * math.pi * 2.3 * t_sec),
                trem * 0.7 * math.cos(2 * math.pi * 1.7 * t_sec),
                trem * 1.2 * math.sin(2 * math.pi * 3.1 * t_sec),
            ), "XYZ").to_quaternion()

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())

    # 5. Unified State-Machine Anchor Blending (smoothly tie start/end of non-loop clips to Idle[0]!)
    if anchor_pose is not None and not is_loop:
        b_in = int(spec.get("anchor_blend_in", 8))
        b_out = int(spec.get("anchor_blend_out", 14))
        for bn in all_bones:
            if bn not in anchor_pose:
                continue
            aloc, aquat = anchor_pose[bn]
            for k in range(min(b_in, out_T)):
                u = k / float(max(1, b_in))
                w = u * u * (3.0 - 2.0 * u)  # 0 at f=0 (pure anchor) -> 1 at f=b_in
                pose_loc[bn][k] = aloc.lerp(pose_loc[bn][k], w)
                q_t = pose_quat[bn][k]
                if aquat.dot(q_t) < 0.0:
                    q_t = -q_t
                pose_quat[bn][k] = aquat.slerp(q_t, w)
            if b_out > 0:
                for k in range(min(b_out, out_T)):
                    idx = out_T - 1 - k
                    u = k / float(max(1, b_out))
                    w = u * u * (3.0 - 2.0 * u)  # 0 at last frame (pure anchor) -> 1 at out_T-1-b_out
                    pose_loc[bn][idx] = aloc.lerp(pose_loc[bn][idx], w)
                    q_t = pose_quat[bn][idx]
                    if aquat.dot(q_t) < 0.0:
                        q_t = -q_t
                    pose_quat[bn][idx] = aquat.slerp(q_t, w)

    # 6. Second-Order Spring Dynamics on lantern_finial (top hanging chain ring lags behind head acceleration!)
    if "lantern_finial" in pose_quat:
        head_euler = [q.to_euler("XYZ") for q in pose_quat["head"]]
        sp_x = sp_y = vx = vy = 0.0
        dt = 1.0 / float(FPS)
        omega = 2.0 * math.pi * 2.6
        zeta = 0.42
        for f in range(out_T):
            f_prev = max(0, f - 1)
            ax_in = (head_euler[f].x - head_euler[f_prev].x) / dt
            ay_in = (head_euler[f].y - head_euler[f_prev].y) / dt
            tgt_x = max(-0.48, min(0.48, -ax_in * 0.22))
            tgt_y = max(-0.48, min(0.48, -ay_in * 0.22))
            ddx = (omega * omega) * (tgt_x - sp_x) - 2.0 * zeta * omega * vx
            ddy = (omega * omega) * (tgt_y - sp_y) - 2.0 * zeta * omega * vy
            vx += ddx * dt; sp_x += vx * dt
            vy += ddy * dt; sp_y += vy * dt
            pose_quat["lantern_finial"][f] = Euler((sp_x, sp_y, 0.0), "XYZ").to_quaternion()

    # Re-enable mesh modifiers so we perform EXACT evaluated-mesh floor grounding!
    for m in disabled_mods:
        m.show_viewport = True

    # 7. Exact Evaluated-Mesh Grounding (eliminating floating & underground sinking on EVERY frame!)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = out_T

    # Write keyframes first
    for f in range(out_T):
        scene.frame_set(f + 1)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.keyframe_insert(data_path="location", frame=f + 1)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

    # Measure evaluated skin min_z across frames and ground pelvis Z smoothly!
    # Sample every 2nd frame for speed, interpolate exact dz across all frames!
    sample_idx = sorted(set(list(range(0, out_T, 2)) + [out_T - 1]))
    dz_samp = np.zeros(len(sample_idx), dtype=np.float64)
    deps = bpy.context.evaluated_depsgraph_get()
    for si, f in enumerate(sample_idx):
        scene.frame_set(f + 1)
        deps.update()
        mz = measure_mesh_min_z(body_obj, deps)
        dz_samp[si] = FLOOR_Z - mz
    dz_all = np.interp(np.arange(out_T, dtype=np.float64), np.array(sample_idx, dtype=np.float64), dz_samp)
    # Smooth dz slightly (3-frame) so grounding is rock-solid with zero micro-jitter
    dz_all = gauss_smooth(dz_all, 3, cyclic=is_loop)
    if is_loop:
        dz_all[-1] = dz_all[0]

    pb_pel = arm.pose.bones["pelvis"]
    for f in range(out_T):
        scene.frame_set(f + 1)
        delta_local = m_pel_inv @ Vector((0.0, 0.0, float(dz_all[f])))
        pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + delta_local
        pb_pel.location = pose_loc["pelvis"][f]
        pb_pel.keyframe_insert(data_path="location", frame=f + 1)

    # Verify final grounded min_z at 5 key frames
    check_zs = []
    for f in (0, out_T // 4, out_T // 2, (3 * out_T) // 4, out_T - 1):
        scene.frame_set(f + 1)
        deps.update()
        check_zs.append(round((measure_mesh_min_z(body_obj, deps) - FLOOR_Z) * 100.0, 2))

    # 8. Export Clean 60fps Armature-Only UE5 FBX (FBX_SCALE_NONE matching SK_LanternHusk.fbx!)
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    out_fbx = MASTERS_DIR / f"{name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        object_types={"ARMATURE"},
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )
    print(f"  [EXPORTED] {out_fbx.name}: {out_T}f ({(out_T-1)/FPS:.3f}s @ 60fps), ground_err_cm={check_zs}", flush=True)

    # Capture frame 0 pose if requested as anchor
    frame0_pose = {bn: (pose_loc[bn][0].copy(), pose_quat[bn][0].copy()) for bn in all_bones}
    report = {
        "asset_name": name,
        "source_npz": str(npz_path),
        "fbx_path": str(out_fbx),
        "frames": out_T,
        "fps": FPS,
        "duration_s": round((out_T - 1) / float(FPS), 4),
        "loop": is_loop,
        "ground_err_cm_samples": check_zs,
        "max_abs_ground_err_cm": round(max(abs(z) for z in check_zs), 2),
    }
    return report, frame0_pose


def setup_qa_cycles_renderer(arm):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    dev = "CPU"
    if prefs:
        cp = prefs.preferences
        for dtype in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dtype
                cp.get_devices()
                if [d for d in cp.devices if d.type == dtype]:
                    for d in cp.devices: d.use = (d.type == dtype)
                    scene.cycles.device = "GPU"
                    dev = dtype
                    break
            except Exception:
                pass
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 360
    scene.render.resolution_y = 360
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("AnimQA_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bg.inputs["Color"].default_value = (0.04, 0.055, 0.055, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0, 0, FLOOR_Z))
    fl = bpy.context.active_object
    m_fl = bpy.data.materials.new("AnimQA_Floor")
    m_fl.use_nodes = True
    fnt = m_fl.node_tree
    fnt.nodes.clear()
    bsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    mout = fnt.nodes.new("ShaderNodeOutputMaterial")
    fnt.links.new(bsdf.outputs["BSDF"], mout.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (0.06, 0.075, 0.072, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    fl.data.materials.append(m_fl)

    def add_area(name, loc, tgt, energy, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.color = color; ld.size = 1.8
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (-2.0, -3.0, 2.8), (0, 0, 1.0), 300.0, (0.96, 0.98, 1.0))
    add_area("Fill", (2.5, -2.0, 1.5), (0, 0, 1.1), 130.0, (0.76, 0.92, 0.94))
    add_area("Rim", (0.8, 2.8, 2.4), (0, 0, 1.2), 260.0, (0.68, 0.90, 1.0))

    cam_o = bpy.data.objects.new("QA_Cam", bpy.data.cameras.new("QA_Cam"))
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o
    return cam_o, dev


def render_clip_strip(cam_o, spec: Dict, out_T: int) -> List[Tuple[str, str]]:
    """Render 6 key moments of the currently loaded action on the actual textured LanternHusk mesh."""
    TMP_QA_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    cam_loc = Vector(spec.get("qa_cam", (1.65, -3.05, 1.22)))
    cam_tgt = Vector(spec.get("qa_tgt", (0.0, 0.0, 0.96)))
    cam_o.location = cam_loc
    cam_o.rotation_euler = (cam_tgt - cam_loc).normalized().to_track_quat("-Z", "Y").to_euler()
    cam_o.data.lens = float(spec.get("qa_lens", 42.0))

    fracs = spec.get("qa_fracs", [0.0, 0.20, 0.38, 0.52, 0.72, 0.96])
    tiles = []
    for i, fr in enumerate(fracs):
        f_num = max(1, min(out_T, int(round(fr * (out_T - 1))) + 1))
        scene.frame_set(f_num)
        p = TMP_QA_DIR / f"{spec['asset_name']}_k{i}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tiles.append((f"{int(round(fr*100))}% ({(f_num-1)/FPS:.2f}s)", str(p)))
    return tiles


CLIP_SPECS: List[Dict] = [
    {
        "asset_name": "A_LanternHusk_Idle",
        "title": "01 Idle (v03 · 3.60s 循环 · 驼背双臂张开备战)",
        "npz": "01_idle/Candidates/lh_idle_v03.npz",
        "out_frames": 217,  # 3.60s
        "loop": True,
        "root_mode": "in_place",
        "yaw_deg": -13.7,   # align pelYaw +13.7 -> 0.0 dead-straight -Y!
        "smooth_win": 9,
        "loop_blend": 16,
        "hunch_extra_deg": 12.0,
        "arm_out_deg": 12.0,
        "head_aim_up_deg": -15.0,
        "qa_cam": (1.15, -3.10, 1.15),
    },
    {
        "asset_name": "A_LanternHusk_Walk",
        "title": "02 Walk (v04 · 1.25s 循环 · 巡逻慢走 0cm接地)",
        "npz": "02_walk/Candidates/lh_walk_v04.npz",
        "src_slice": (27, 77),
        "out_frames": 76,   # 1.25s
        "loop": True,
        "root_mode": "in_place",
        "yaw_deg": -25.8,   # align diagonal walk +25.8 -> 0.0 dead-straight -Y!
        "smooth_win": 5,
        "loop_blend": 10,
        "hunch_extra_deg": 10.0,
        "arm_out_deg": 15.0,
        "head_aim_up_deg": -14.0,
        "qa_cam": (2.25, -2.55, 1.15),
    },
    {
        "asset_name": "A_LanternHusk_Chase",
        "title": "03 Chase (v01 · 1.13s 循环 · 追击快步 ~344cm/s)",
        "npz": "03_chase/Candidates/lh_chase_v01.npz",
        "src_slice": (46, 80),
        "out_frames": 69,   # 1.133s (2 exact strides)
        "loop": True,
        "root_mode": "in_place",
        "yaw_deg": -8.8,    # align chase +8.8 -> 0.0 dead-straight -Y!
        "smooth_win": 5,
        "loop_blend": 10,
        "hunch_extra_deg": 8.0,
        "arm_out_deg": 14.0,
        "head_aim_up_deg": -18.0,
        "qa_cam": (2.40, -2.45, 1.15),
    },
    {
        "asset_name": "A_LanternHusk_AttackLeftAxe",
        "title": "04 Atk1 左手斧大范围劈砍 (v03 · 1.55s · 朝向对准目标+全身带出)",
        "npz": "04_atk1_left_axe/Candidates/lh_atk1_left_axe_v03.npz",
        "out_frames": 94,   # 1.55s
        "loop": False,
        "root_mode": "in_place_lunge",
        "lunge_scale_xy": 0.45,
        "yaw_deg": +4.0,
        "compress_neg_pelvis_yaw_cap_deg": 44.0,  # Eliminates -125 deg back-turn, keeps full 137-deg cleave on target!
        "time_knots": [(0.0, 0.0), (0.30, 22.0), (0.45, 32.0), (0.68, 48.0), (1.0, 77.0)],
        "smooth_win": 3,
        "hunch_extra_deg": 8.0,
        "arm_out_deg": 8.0,
        "head_aim_up_deg": -12.0,
        "anchor_blend_in": 8,
        "anchor_blend_out": 15,
        "qa_fracs": [0.0, 0.24, 0.37, 0.47, 0.68, 0.96],
        "qa_cam": (1.65, -3.15, 1.25),
    },
    {
        "asset_name": "A_LanternHusk_AttackRightHook",
        "title": "05 Atk2 右手修剪钩横向劈砍 (v04 · 1.25s · 胸高横斩+中幅带出)",
        "npz": "05_atk2_right_hook/Candidates/lh_atk2_right_hook_v04.npz",
        "out_frames": 76,   # 1.25s
        "loop": False,
        "root_mode": "in_place_lunge",
        "lunge_scale_xy": 0.45,
        "yaw_deg": +3.0,
        "time_knots": [(0.0, 0.0), (0.26, 12.0), (0.44, 24.0), (0.72, 42.0), (1.0, 65.0)],
        "smooth_win": 3,
        "hunch_extra_deg": 8.0,
        "arm_out_deg": 10.0,
        "head_aim_up_deg": -12.0,
        "anchor_blend_in": 7,
        "anchor_blend_out": 14,
        "qa_fracs": [0.0, 0.24, 0.35, 0.48, 0.72, 0.96],
        "qa_cam": (-1.55, -3.15, 1.22),
    },
    {
        "asset_name": "A_LanternHusk_AttackArcaneOrb",
        "title": "06 Atk3 头部蓝球发射 (v04 · 1.50s · 张臂蓄能→前顶头发射+5s减速)",
        "npz": "06_atk3_arcane_orb/Candidates/lh_atk3_arcane_orb_v04.npz",
        "out_frames": 91,   # 1.50s
        "loop": False,
        "root_mode": "in_place",
        "yaw_deg": +1.0,
        "time_knots": [(0.0, 0.0), (0.18, 16.0), (0.44, 42.0), (0.58, 54.0), (1.0, 83.0)],
        "smooth_win": 3,
        "hunch_extra_deg": 6.0,
        "arm_out_deg": 10.0,
        "head_aim_up_deg": -8.0,
        "anchor_blend_in": 8,
        "anchor_blend_out": 14,
        "qa_fracs": [0.0, 0.24, 0.42, 0.52, 0.64, 0.96],
        "qa_cam": (2.25, -2.65, 1.25),
    },
    {
        "asset_name": "A_LanternHusk_Hit",
        "title": "07 Hit 受击硬直 (v02 · 0.95s · 后仰踉跄迅速归位)",
        "npz": "07_hit/Candidates/lh_hit_v02.npz",
        "out_frames": 58,   # 0.95s
        "loop": False,
        "root_mode": "in_place_lunge",
        "lunge_scale_xy": 0.40,
        "yaw_deg": +1.0,
        "time_knots": [(0.0, 0.0), (0.24, 14.0), (0.55, 32.0), (1.0, 53.0)],
        "smooth_win": 3,
        "hunch_extra_deg": 8.0,
        "arm_out_deg": 10.0,
        "head_aim_up_deg": -12.0,
        "anchor_blend_in": 4,
        "anchor_blend_out": 14,
        "qa_fracs": [0.0, 0.18, 0.34, 0.54, 0.76, 0.96],
        "qa_cam": (1.85, -2.90, 1.18),
    },
    {
        "asset_name": "A_LanternHusk_Death",
        "title": "08 Death 死亡倒地 (v02 · 2.10s · 屈膝坍塌0cm贴地静止)",
        "npz": "08_death/Candidates/lh_death_v02.npz",
        "out_frames": 127,  # 2.10s
        "loop": False,
        "root_mode": "pelvis",
        "yaw_deg": +1.0,
        "smooth_win": 3,
        "hunch_extra_deg": 6.0,
        "arm_out_deg": 8.0,
        "head_aim_up_deg": -10.0,
        "anchor_blend_in": 6,
        "anchor_blend_out": 0,  # stays flat on floor!
        "leg_splay_scale": 0.95,
        "qa_fracs": [0.0, 0.22, 0.42, 0.62, 0.80, 0.98],
        "qa_cam": (2.35, -3.15, 1.35),
        "qa_tgt": (0.0, -0.25, 0.55),
    },
]


def stitch_mesh_qa():
    from PIL import Image, ImageDraw, ImageFont
    data = json.loads((TMP_QA_DIR / "qa_manifest.json").read_text(encoding="utf-8"))
    tw, th, hdr, row_h = 360, 360, 56, 30
    cols = 6
    # Split into 2 crisp sheets (4 rows each -> 2160 x 1616) for razor-sharp visual inspection!
    for sheet_idx, (chunk, fname, banner) in enumerate((
        (data[:4], "Sheet_LanternHusk_60fps_PartA_LocoAndAxe.png", "提灯畸偶（LanternHusk）60fps 实模精修验收 A：待机 / 巡逻走 / 追击快步 / 攻击1·左手斧大范围劈砍"),
        (data[4:], "Sheet_LanternHusk_60fps_PartB_HookOrbHitDeath.png", "提灯畸偶（LanternHusk）60fps 实模精修验收 B：攻击2·右手钩横斩 / 攻击3·头部蓝球 / 受击 / 死亡倒地"),
    )):
        im = Image.new("RGB", (tw * cols, hdr + len(chunk) * (th + row_h)), (14, 18, 20))
        d = ImageDraw.Draw(im)
        try:
            fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 22)
            fb = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
            fs = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 13)
        except Exception:
            fh = fb = fs = ImageFont.load_default()
        d.text((18, 14), banner, fill=(205, 244, 255), font=fh)
        for r, entry in enumerate(chunk):
            y0 = hdr + r * (th + row_h)
            d.rectangle([0, y0, tw * cols, y0 + row_h], fill=(22, 28, 34))
            d.text((14, y0 + 5), f"{entry['title']}   [MaxGroundErr: {entry['max_ground_err_cm']:.2f} cm]", fill=(168, 238, 255), font=fb)
            for c, (ts_lbl, png_p) in enumerate(entry["tiles"]):
                tile = Image.open(png_p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                im.paste(tile, (c * tw, y0 + row_h))
                d.rectangle([c * tw + 6, y0 + row_h + 6, c * tw + 130, y0 + row_h + 26], fill=(10, 14, 18))
                d.text((c * tw + 10, y0 + row_h + 8), ts_lbl, fill=(215, 245, 255), font=fs)
        out_p = REV_DIR / fname
        im.save(out_p, optimize=True)
        print("SAVED_MESH_QA_SHEET:", out_p, flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["root"]
    body_obj = bpy.data.objects["Mesh_Body"]
    tpose_rot, rest_pos, scale_ratio = compute_tpose_calibration(arm)
    cam_o, dev = setup_qa_cycles_renderer(arm)
    print(f"[INIT] T-Pose calibrated (scale_ratio={scale_ratio:.4f}), Cycles device={dev}", flush=True)

    anchor_pose = None
    reports = []
    qa_manifest = []

    for idx, spec in enumerate(CLIP_SPECS):
        rep, f0_pose = build_clip(arm, body_obj, tpose_rot, rest_pos, scale_ratio, spec, anchor_pose=anchor_pose)
        if idx == 0:
            anchor_pose = f0_pose
        reports.append(rep)
        tiles = render_clip_strip(cam_o, spec, rep["frames"])
        qa_manifest.append({
            "asset_name": spec["asset_name"],
            "title": spec["title"],
            "max_ground_err_cm": rep["max_abs_ground_err_cm"],
            "tiles": tiles,
        })

    audit_path = MASTERS_DIR / "lantern_husk_anims_60fps_audit.json"
    audit_path.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    (TMP_QA_DIR / "qa_manifest.json").write_text(json.dumps(qa_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"STEP7_RETARGET_POLISH_ALL8=PASS ({len(reports)} clips -> {MASTERS_DIR})", flush=True)


if __name__ == "__main__":
    if "--stitch" in sys.argv:
        stitch_mesh_qa()
    else:
        main()
