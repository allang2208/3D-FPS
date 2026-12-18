"""Step 4: Blender 5.1 Headless 60fps SMPL-H -> SK_ChainWatcher Retarget, Foot-Locking,
Gravity-Aligned 6-Lantern Shackle & Cycles Mesh QA Contact Sheet.

Key Engineering Invariants for ChainWatcher (290.0 cm giant, 47 bones):
  1. Analytical T-Pose calibration for SK_ChainWatcher (ChainWatcher_Master_V2_2.blend, facing -Y, Z=0 grounded).
  2. Auto-aligned world facing (-Y forward): computes exact median pelvis forward (Idle/Hit/Death) or
     travel heading (Walk/Chase) and rotates all 22 SMPL-H joints + root translation dead straight to -Y!
  3. Strict in-place Walk/Chase order: yaw align -> linear least-squares XY detrend FIRST ->
     cyclic Gaussian smooth SECOND -> seamless loop closure.
  4. Gravity-aligned `lantern_grip_r` shackle & `wrist_chain_l_01` broken chain:
     heavy hanging iron chains ALWAYS drape physically downward along world -Z regardless of arm/wrist swing,
     with subtle inertial sway baked on one-shot reactions (Hit/Death) and clean vertical hang on locomotion
     so runtime C++ 60Hz 6-chain damped spring-pendulums drive live momentum without double-swinging!
  5. Right-arm outward clearance guard so the 3->2->1 6-lantern grape cluster clears the right thigh & floor.
  6. Evaluated-depsgraph exact mesh grounding (min_foot_z == 0.000m) + 2-bone analytical leg IK lock on Idle.
  7. Exports clean 60fps Armature-only FBXs to:
       F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/ColabMotion_20261216/Masters/
     and renders 6-frame real-mesh Cycles OptiX QA strips to:
       F:/FPSGAMEData/ArtReviews/ChainWatcher/ColabMotion_20261216/MeshQA_60fps/
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

if "--stitch" not in sys.argv:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher")
MASTER_BLEND = SRC_ROOT / "ChainWatcher_Master_V2_2.blend"
COLAB_ROOT   = SRC_ROOT / "ColabMotion_20261216"
MASTERS_DIR  = COLAB_ROOT / "Masters"
ANCHOR_JSON  = MASTERS_DIR / "cw_idle0_anchor.json"
REV_DIR      = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\ColabMotion_20261216\MeshQA_60fps")
TMP_QA_DIR   = REV_DIR / "_tiles"

FPS = 60
FLOOR_Z = 0.000  # Exact rest sole plane of ChainWatcher_Master_V2_2.blend (290.0 cm)

SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
SMPLH_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]
SMPL_IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}


# ==============================================================================
# Pure-NumPy Rotation, Auto-Yaw, Detrend & Smoothing Helpers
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
    xs = np.linspace(0.0, 1.0, out_frames)
    ys = np.zeros(out_frames, dtype=np.float64)
    for idx, x in enumerate(xs):
        for k in range(len(knots) - 1):
            x0, y0 = knots[k]
            x1, y1 = knots[k + 1]
            if x <= x1 or k == len(knots) - 2:
                t = max(0.0, min(1.0, (x - x0) / max(1e-6, x1 - x0)))
                u = 0.72 * t + 0.28 * (t * t * (3.0 - 2.0 * t))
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


def load_smpl_blender_auto_aligned(
    npz_path: Path,
    src_slice: Optional[Tuple[int, int]] = None,
    yaw_mode: str = "pelvis",
    extra_yaw_deg: float = 0.0,
) -> Tuple[np.ndarray, np.ndarray, float]:
    """Load SMPL-H .npz -> Blender Z-up global rotations (T,22,3,3) & trans (T,3),
    automatically rotating world yaw so facing/travel points DEAD-STRAIGHT along Blender -Y!"""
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
    Rg_s = np.zeros_like(Rl)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        Rg_s[:, j] = Rl[:, j] if p < 0 else (Rg_s[:, p] @ Rl[:, j])

    # Base SMPL-H (+X left, +Y up, +Z fwd) -> Blender (+X left, -Y fwd, +Z up)
    C0 = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    Rg_raw = np.einsum("ij,tnjk,lk->tnil", C0, Rg_s, C0)
    tr_raw = trans @ C0.T

    # Measure exact current heading in Blender XY relative to target forward (0, -1)
    if yaw_mode == "travel" and np.linalg.norm(tr_raw[-1, :2] - tr_raw[0, :2]) > 0.25:
        v = tr_raw[-1, :2] - tr_raw[0, :2]
        cur_ang = math.atan2(v[0], -v[1])  # 0 => exact -Y; + => turned toward +X
    elif yaw_mode == "pelvis_start":
        # Pelvis forward in Blender = Rg_raw[t, 0] @ (0, -1, 0) = -Rg_raw[t, 0, :, 1]
        fwds = -Rg_raw[: min(6, len(Rg_raw)), 0, :2, 1]
        m = np.mean(fwds, axis=0)
        cur_ang = math.atan2(m[0], -m[1])
    else:
        fwds = -Rg_raw[:, 0, :2, 1]
        m = np.median(fwds, axis=0)
        cur_ang = math.atan2(m[0], -m[1])

    # Rotate by -cur_ang around Blender +Z so heading maps EXACTLY to (0, -1)!
    # Check: Rz(theta) @ (sin a, -cos a) = (sin(a + theta), -cos(a + theta)) -> theta = -a!
    rot_rad = -cur_ang + math.radians(extra_yaw_deg)
    Rz = rot_z_mat(rot_rad)
    C = Rz @ C0
    Rg_b = np.einsum("ij,tnjk,lk->tnil", C, Rg_s, C)
    tr_b = trans @ C.T
    return Rg_b, tr_b, math.degrees(rot_rad)


# ==============================================================================
# Blender 5.1 Analytical T-Pose, 2-Bone Leg IK & Gravity-Aligned Chain Solver
# ==============================================================================
def compute_tpose_calibration(arm) -> Tuple[Dict[str, Matrix], Dict[str, Vector], float]:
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

    align_chain_to_dir([("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l"), ("hand_l", None)], Vector((1, 0, 0)))
    align_chain_to_dir([("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"), ("hand_r", None)], Vector((-1, 0, 0)))
    align_chain_to_dir([("thigh_l", "calf_l"), ("calf_l", "foot_l")], Vector((0, 0, -1)))
    align_chain_to_dir([("thigh_r", "calf_r"), ("calf_r", "foot_r")], Vector((0, 0, -1)))

    rig_leg_h = max(0.4, rest_pos["pelvis"].z - min(rest_pos["foot_l"].z, rest_pos["foot_r"].z))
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


def clamp_wrist_pose(arm, side: str, max_swing_deg: float = 28.0, max_twist_deg: float = 22.0):
    pb = arm.pose.bones.get(f"hand_{side}")
    if not pb:
        return
    ax = Vector((0.0, 1.0, 0.0))
    sw, tw = swing_twist_decompose(pb.rotation_quaternion.copy(), ax)
    tw_ang = tw.angle * (1.0 if Vector((tw.x, tw.y, tw.z)).dot(ax) >= 0 else -1.0)
    tw_ang = max(math.radians(-max_twist_deg), min(math.radians(max_twist_deg), tw_ang))
    if sw.angle > math.radians(max_swing_deg):
        sw = Quaternion((1, 0, 0, 0)).slerp(sw, math.radians(max_swing_deg) / sw.angle)
    pb.rotation_quaternion = sw @ Quaternion(ax, tw_ang)


def solve_two_bone_leg_ik(hip_pos: Vector, ankle_target: Vector, L1: float, L2: float, pole_dir: Vector) -> Tuple[Vector, Vector]:
    diff = ankle_target - hip_pos
    dist = diff.length
    d_c = max(abs(L1 - L2) + 0.03, min((L1 + L2) * 0.996, dist))
    u_dir = diff.normalized() if dist > 1e-6 else Vector((0.0, 0.0, -1.0))
    ank_out = hip_pos + u_dir * d_c
    pp = pole_dir - u_dir * pole_dir.dot(u_dir)
    if pp.length < 1e-5:
        pp = Vector((0.0, -1.0, 0.0))
        pp = pp - u_dir * pp.dot(u_dir)
    pp.normalize()
    ca = max(-1.0, min(1.0, (L1 * L1 + d_c * d_c - L2 * L2) / (2.0 * L1 * d_c)))
    sa = math.sqrt(max(0.0, 1.0 - ca * ca))
    return hip_pos + u_dir * (L1 * ca) + pp * (L1 * sa), ank_out


def measure_foot_min_z(body_obj, deps, foot_vert_indices: List[int], all_verts: bool = False) -> float:
    ev = body_obj.evaluated_get(deps)
    me = ev.to_mesh()
    mw = ev.matrix_world
    if all_verts or not foot_vert_indices:
        mz = min((mw @ v.co).z for v in me.vertices)
    else:
        mz = min((mw @ me.vertices[vi].co).z for vi in foot_vert_indices)
    ev.to_mesh_clear()
    return float(mz)


def save_anchor(anchor_pose: Dict[str, Tuple[Vector, Quaternion]]):
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    data = {bn: {"loc": list(loc), "quat": [q.w, q.x, q.y, q.z]} for bn, (loc, q) in anchor_pose.items()}
    ANCHOR_JSON.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_anchor() -> Optional[Dict[str, Tuple[Vector, Quaternion]]]:
    if not ANCHOR_JSON.exists():
        return None
    raw = json.loads(ANCHOR_JSON.read_text(encoding="utf-8"))
    return {bn: (Vector(v["loc"]), Quaternion(v["quat"])) for bn, v in raw.items()}


def build_clip(
    arm,
    body_obj,
    foot_vert_indices: List[int],
    tpose_rot: Dict[str, Matrix],
    rest_rot: Dict[str, Matrix],
    rest_pos: Dict[str, Vector],
    scale_ratio: float,
    spec: Dict,
    anchor_pose: Optional[Dict[str, Tuple[Vector, Quaternion]]] = None,
) -> Tuple[Dict, Dict[str, Tuple[Vector, Quaternion]]]:
    name = spec["asset_name"]
    npz_path = Path(spec["npz"]) if Path(spec["npz"]).is_absolute() else (COLAB_ROOT / spec["npz"])
    if not npz_path.exists():
        raise FileNotFoundError(npz_path)
    print(f"\n--- Authoring {name} ({npz_path.name}) ---", flush=True)

    Rg_b, tr_b, applied_yaw = load_smpl_blender_auto_aligned(
        npz_path,
        src_slice=spec.get("src_slice"),
        yaw_mode=spec.get("yaw_mode", "pelvis"),
        extra_yaw_deg=float(spec.get("extra_yaw_deg", 0.0)),
    )
    Q_src = hemi_align(rotmat_to_quat(Rg_b))
    T_src = Q_src.shape[0]
    print(f"  [AutoYaw] applied={applied_yaw:+.1f} deg (mode={spec.get('yaw_mode','pelvis')}, src_frames={T_src})", flush=True)

    out_T = int(spec["out_frames"])
    if "time_knots" in spec:
        src_times = piecewise_time_warp(out_T, spec["time_knots"])
    else:
        src_times = np.linspace(0.0, T_src - 1, out_T)
    Q_60, tr_60 = resample_with_times(Q_src, tr_b, src_times)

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

    hunch_extra_deg = float(spec.get("hunch_extra_deg", 6.0))
    arm_out_l_deg   = float(spec.get("arm_out_l_deg", 6.0))
    arm_out_r_deg   = float(spec.get("arm_out_r_deg", 12.0))
    head_aim_up_deg = float(spec.get("head_aim_up_deg", -8.0))
    leg_splay_scale = float(spec.get("leg_splay_scale", 0.85))
    xy_scale        = float(spec.get("xy_scale", 0.30))
    is_death        = bool(spec.get("is_death", False))
    lock_both_feet  = bool(spec.get("lock_both_feet", False))

    L_thigh = (rest_pos["calf_l"] - rest_pos["thigh_l"]).length
    L_calf  = (rest_pos["foot_l"] - rest_pos["calf_l"]).length
    rest_foot_l_pos = rest_pos["foot_l"].copy()
    rest_foot_r_pos = rest_pos["foot_r"].copy()

    all_bones = [pb.name for pb in arm.pose.bones]
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}

    for f in range(out_T):
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        tr_rel = tr_60[f] * scale_ratio
        if root_mode == "pelvis":
            pel_p = pel_rest_world + Vector((tr_rel[0] * xy_scale, tr_rel[1] * xy_scale, tr_rel[2]))
        else:
            pel_p = pel_rest_world + Vector((tr_rel[0] * xy_scale, tr_rel[1] * xy_scale, tr_rel[2]))

        def Qm(smpl_name: str) -> Quaternion:
            return Matrix(R_60[f, SMPL_IDX[smpl_name]].tolist()).to_quaternion()

        q_pel = Qm("Pelvis")
        set_world_rot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        # Smooth 5-bone spine distribution (disable extra hunch gradually during death fall!)
        h_eff = hunch_extra_deg * (max(0.0, 1.0 - (f / max(1, out_T - 1)) * 2.5) if is_death else 1.0)
        q_s1, q_s2, q_s3 = Qm("Spine1"), Qm("Spine2"), Qm("Spine3")
        q_hunch_step = Quaternion(Vector((1, 0, 0)), math.radians(h_eff / 5.0))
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

        # Smooth 2-bone neck + giant eyeball head
        q_nk, q_hd = Qm("Neck"), Qm("Head")
        u_eff = head_aim_up_deg * (0.0 if is_death else 1.0)
        q_up1 = Quaternion(Vector((1, 0, 0)), math.radians(u_eff * 0.35))
        q_up2 = Quaternion(Vector((1, 0, 0)), math.radians(u_eff * 0.70))
        q_up3 = Quaternion(Vector((1, 0, 0)), math.radians(u_eff * 1.00))
        set_world_rot("neck_01", (q_up1 @ q_h_acc @ q_s3.slerp(q_nk, 0.50)).to_matrix() @ tpose_rot["neck_01"])
        set_world_rot("neck_02", (q_up2 @ q_h_acc @ q_nk).to_matrix() @ tpose_rot["neck_02"])
        set_world_rot("head",    (q_up3 @ q_h_acc @ q_hd).to_matrix() @ tpose_rot["head"])

        # Arms: drop right arm slightly under heavy 40kg lantern cluster weight while maintaining thigh clearance!
        # Note: in Blender (+X left, -Y fwd, +Z up), +Y rotation lifts -X right arm UP/OUTWARD; -Y drops it DOWN!
        q_out_l = Quaternion(Vector((0, 1, 0)), math.radians(-arm_out_l_deg))
        q_out_r = Quaternion(Vector((0, 1, 0)), math.radians(+arm_out_r_deg))
        r_arm_damp = float(spec.get("r_arm_motion_scale", 1.0))

        for side, sm_col, sm_sh, sm_el, sm_wr, q_out in (
            ("l", "L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist", q_out_l),
            ("r", "R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist", q_out_r),
        ):
            set_world_rot(f"clavicle_{side}", (q_h_acc @ Qm(sm_col)).to_matrix() @ tpose_rot[f"clavicle_{side}"])
            if side == "r" and r_arm_damp < 0.999:
                # For heavy lantern-carrying right arm on Hit: brace outward to the right instead of crossing stomach!
                q_r_brace = Quaternion(Vector((0, 1, 0)), math.radians(16.0))
                q_sh_tgt = q_r_brace.slerp(q_out @ q_h_acc @ Qm(sm_sh), r_arm_damp)
                q_el_tgt = q_r_brace.slerp(q_out @ q_h_acc @ Qm(sm_el), r_arm_damp * 0.75)
                q_wr_tgt = q_r_brace.slerp(q_out @ q_h_acc @ Qm(sm_wr), r_arm_damp * 0.50)
                set_world_rot("upperarm_r", q_sh_tgt.to_matrix() @ rest_rot["upperarm_r"])
                set_world_rot("lowerarm_r", q_el_tgt.to_matrix() @ rest_rot["lowerarm_r"])
                set_world_rot("hand_r",     q_wr_tgt.to_matrix() @ rest_rot["hand_r"])
            else:
                set_world_rot(f"upperarm_{side}", (q_out @ q_h_acc @ Qm(sm_sh)).to_matrix() @ tpose_rot[f"upperarm_{side}"])
                set_world_rot(f"lowerarm_{side}", (q_out @ q_h_acc @ Qm(sm_el)).to_matrix() @ tpose_rot[f"lowerarm_{side}"])
                set_world_rot(f"hand_{side}",     (q_out @ q_h_acc @ Qm(sm_wr)).to_matrix() @ tpose_rot[f"hand_{side}"])
            clamp_wrist_pose(arm, side, max_swing_deg=24.0, max_twist_deg=18.0)

        # Right-arm lantern floor & thigh clearance guard (non-death clips):
        # Prevents heavy 6-lantern grape cluster (~1.05m drop below fist) from dipping into ground or grazing right leg!
        if not is_death:
            sh_r_pos = (arm.matrix_world @ arm.pose.bones["upperarm_r"].matrix).translation.copy()
            hd_r_pos = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).translation.copy()
            pel_cur  = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation.copy()
            # 1) Keep right fist safely out to the right (-X <= pel_x - 0.44m) so 6 lanterns clear right thigh
            min_out_x = pel_cur.x - 0.46
            # 2) Keep right fist >= 1.18m above floor so bottom apex lantern (1.03m below fist) stays >= +15cm off ground!
            min_fist_z = 1.18
            lift_deg = 0.0
            if hd_r_pos.x > min_out_x:
                lift_deg = max(lift_deg, min(32.0, (hd_r_pos.x - min_out_x) * 85.0))
            if hd_r_pos.z < min_fist_z:
                lift_deg = max(lift_deg, min(42.0, (min_fist_z - hd_r_pos.z) * 78.0))
            if lift_deg > 0.5:
                q_fix = Quaternion(Vector((0, 1, 0)), math.radians(lift_deg))
                for bn in ("upperarm_r", "lowerarm_r", "hand_r"):
                    cur_m3 = (arm.matrix_world @ arm.pose.bones[bn].matrix).to_3x3().normalized()
                    set_world_rot(bn, q_fix.to_matrix() @ cur_m3)

        # Gimbal-free gravity-aligned shackle ring (`lantern_grip_r`) & left broken wrist chain (`wrist_chain_l_01`)!
        # Projects bone world forward onto horizontal XY plane via atan2 so lanterns NEVER tilt sideways or gimbal-flip!
        if "lantern_grip_r" in arm.pose.bones and not is_death:
            pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
            pel_fwd_xy = pel_w @ Vector((0.0, -1.0, 0.0))
            pel_yaw = math.atan2(pel_fwd_xy.x, -pel_fwd_xy.y)
            target_grip_m3 = Euler((0.0, 0.0, pel_yaw * 0.45), "XYZ").to_matrix() @ rest_rot["lantern_grip_r"]
            set_world_rot("lantern_grip_r", target_grip_m3)
        if "wrist_chain_l_01" in arm.pose.bones and not is_death:
            pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
            pel_fwd_xy = pel_w @ Vector((0.0, -1.0, 0.0))
            pel_yaw = math.atan2(pel_fwd_xy.x, -pel_fwd_xy.y)
            target_wch_m3 = Euler((0.0, 0.0, pel_yaw * 0.55), "XYZ").to_matrix() @ rest_rot["wrist_chain_l_01"]
            set_world_rot("wrist_chain_l_01", target_wch_m3)

        # Legs
        if lock_both_feet:
            # Analytical 2-bone leg IK locking BOTH giant feet 100% flat on rest stance (ZERO idle slide/float!)
            for side, f_tgt in (("l", rest_foot_l_pos), ("r", rest_foot_r_pos)):
                hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
                # Knee pole gently forward-outward (-Y, +-X)
                pole = Vector((0.18 if side == "l" else -0.18, -1.0, 0.0)).normalized()
                knee_w, ank_w = solve_two_bone_leg_ik(hip_w, f_tgt, L_thigh, L_calf, pole)
                v_th_rest = (rest_pos[f"calf_{side}"] - rest_pos[f"thigh_{side}"]).normalized()
                v_cf_rest = (rest_pos[f"foot_{side}"] - rest_pos[f"calf_{side}"]).normalized()
                q_th = v_th_rest.rotation_difference((knee_w - hip_w).normalized())
                q_cf = v_cf_rest.rotation_difference((ank_w - knee_w).normalized())
                set_world_rot(f"thigh_{side}", q_th.to_matrix() @ rest_rot[f"thigh_{side}"])
                set_world_rot(f"calf_{side}",  q_cf.to_matrix() @ rest_rot[f"calf_{side}"])
                set_world_rot(f"foot_{side}",  rest_rot[f"foot_{side}"])
                set_world_rot(f"ball_{side}",  rest_rot[f"ball_{side}"])
        else:
            for side, sm_hi, sm_kn, sm_an, sm_ft in (
                ("l", "L_Hip", "L_Knee", "L_Ankle", "L_Foot"),
                ("r", "R_Hip", "R_Knee", "R_Ankle", "R_Foot"),
            ):
                q_hi_rel = q_pel.conjugated() @ Qm(sm_hi)
                q_hi_mod = Quaternion((1, 0, 0, 0)).slerp(q_hi_rel, leg_splay_scale)
                q_hi_fin = q_pel @ q_hi_mod
                q_kn_rel = Qm(sm_hi).conjugated() @ Qm(sm_kn)
                q_kn_fin = q_hi_fin @ Quaternion((1, 0, 0, 0)).slerp(q_kn_rel, min(1.0, leg_splay_scale + 0.12))
                q_an_rel = Qm(sm_kn).conjugated() @ Qm(sm_an)
                q_an_fin = q_kn_fin @ q_an_rel
                q_ft_rel = Qm(sm_an).conjugated() @ Qm(sm_ft)
                q_ft_fin = q_an_fin @ q_ft_rel
                set_world_rot(f"thigh_{side}", q_hi_fin.to_matrix() @ tpose_rot[f"thigh_{side}"])
                set_world_rot(f"calf_{side}",  q_kn_fin.to_matrix() @ tpose_rot[f"calf_{side}"])
                set_world_rot(f"foot_{side}",  q_an_fin.to_matrix() @ tpose_rot[f"foot_{side}"])
                set_world_rot(f"ball_{side}",  q_ft_fin.to_matrix() @ tpose_rot[f"ball_{side}"])

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())

    # Unified State-Machine Anchor Blending (tie non-loop start/end seamlessly to Idle[0]!)
    if anchor_pose is not None and not is_loop:
        b_in = int(spec.get("anchor_blend_in", 8))
        b_out = int(spec.get("anchor_blend_out", 14))
        for bn in all_bones:
            if bn not in anchor_pose:
                continue
            aloc, aquat = anchor_pose[bn]
            for k in range(min(b_in, out_T)):
                u = k / float(max(1, b_in))
                w = u * u * (3.0 - 2.0 * u)
                pose_loc[bn][k] = aloc.lerp(pose_loc[bn][k], w)
                q_t = pose_quat[bn][k]
                if aquat.dot(q_t) < 0.0:
                    q_t = -q_t
                pose_quat[bn][k] = aquat.slerp(q_t, w)
            if b_out > 0:
                for k in range(min(b_out, out_T)):
                    idx = out_T - 1 - k
                    u = k / float(max(1, b_out))
                    w = u * u * (3.0 - 2.0 * u)
                    pose_loc[bn][idx] = aloc.lerp(pose_loc[bn][idx], w)
                    q_t = pose_quat[bn][idx]
                    if aquat.dot(q_t) < 0.0:
                        q_t = -q_t
                    pose_quat[bn][idx] = aquat.slerp(q_t, w)

    # Post-blend exact world-gravity alignment for hanging shackle (`lantern_grip_r`) & left wrist chain (`wrist_chain_l_01`)!
    for f in range(out_T):
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
        bpy.context.view_layer.update()
        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
        pel_delta = pel_w @ rest_rot["pelvis"].transposed()
        pel_yaw = pel_delta.to_euler("XYZ").z
        if not is_death:
            if "lantern_grip_r" in arm.pose.bones:
                set_world_rot("lantern_grip_r", Euler((0.0, 0.0, pel_yaw * 0.40), "XYZ").to_matrix() @ rest_rot["lantern_grip_r"])
                pose_quat["lantern_grip_r"][f] = arm.pose.bones["lantern_grip_r"].rotation_quaternion.copy()
            if "wrist_chain_l_01" in arm.pose.bones:
                set_world_rot("wrist_chain_l_01", Euler((0.0, 0.0, pel_yaw * 0.50), "XYZ").to_matrix() @ rest_rot["wrist_chain_l_01"])
                pose_quat["wrist_chain_l_01"][f] = arm.pose.bones["wrist_chain_l_01"].rotation_quaternion.copy()
        else:
            # During backward death collapse: keep 6 lanterns hanging vertically while upright, then smoothly fold
            # outward along the ground plane (-X) as right fist descends below Z=1.12m so lanterns sprawl ON the floor!
            if "lantern_grip_r" in arm.pose.bones:
                grip_z = float((arm.matrix_world @ arm.pose.bones["lantern_grip_r"].matrix).translation.z)
                u_sprawl = max(0.0, min(1.0, (1.12 - grip_z) / 0.85))
                u_s = u_sprawl * u_sprawl * (3.0 - 2.0 * u_sprawl)
                # +Y rotation swings -Z dangling lanterns outward to -X (away from fallen torso) up to 84 deg flat on floor!
                sprawl_rot = Euler((math.radians(-14.0 * u_s), math.radians(84.0 * u_s), pel_yaw * 0.25), "XYZ").to_matrix()
                set_world_rot("lantern_grip_r", sprawl_rot @ rest_rot["lantern_grip_r"])
                pose_quat["lantern_grip_r"][f] = arm.pose.bones["lantern_grip_r"].rotation_quaternion.copy()
            if "wrist_chain_l_01" in arm.pose.bones:
                w_z = float((arm.matrix_world @ arm.pose.bones["wrist_chain_l_01"].matrix).translation.z)
                uw = max(0.0, min(1.0, (0.60 - w_z) / 0.45))
                uw_s = uw * uw * (3.0 - 2.0 * uw)
                # -Y rotation swings -Z left wrist chain outward to +X onto the floor beside fallen left arm
                w_rot = Euler((0.0, math.radians(-82.0 * uw_s), pel_yaw * 0.25), "XYZ").to_matrix()
                set_world_rot("wrist_chain_l_01", w_rot @ rest_rot["wrist_chain_l_01"])
                pose_quat["wrist_chain_l_01"][f] = arm.pose.bones["wrist_chain_l_01"].rotation_quaternion.copy()

    # Re-enable mesh modifiers for exact evaluated-mesh floor grounding!
    for m in disabled_mods:
        m.show_viewport = True

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = out_T

    for f in range(out_T):
        scene.frame_set(f + 1)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.keyframe_insert(data_path="location", frame=f + 1)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

    # Measure evaluated skin min_z and ground pelvis Z smoothly to FLOOR_Z=0.000m!
    sample_idx = sorted(set(list(range(0, out_T, 2)) + [out_T - 1]))
    dz_samp = np.zeros(len(sample_idx), dtype=np.float64)
    deps = bpy.context.evaluated_depsgraph_get()
    for si, f in enumerate(sample_idx):
        scene.frame_set(f + 1)
        deps.update()
        mz = measure_foot_min_z(body_obj, deps, foot_vert_indices, all_verts=is_death)
        dz_samp[si] = FLOOR_Z - mz
    dz_all = np.interp(np.arange(out_T, dtype=np.float64), np.array(sample_idx, dtype=np.float64), dz_samp)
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

    check_zs = []
    for f in (0, out_T // 4, out_T // 2, (3 * out_T) // 4, out_T - 1):
        scene.frame_set(f + 1)
        deps.update()
        check_zs.append(round((measure_foot_min_z(body_obj, deps, foot_vert_indices, all_verts=is_death) - FLOOR_Z) * 100.0, 2))

    # Export 60fps Armature-only FBX matching SK_ChainWatcher_LOD0.fbx exact export flags!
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
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )
    print(f"  [EXPORTED] {out_fbx.name}: {out_T}f ({(out_T-1)/FPS:.3f}s @ 60fps), ground_err_cm={check_zs}", flush=True)

    frame0_pose = {bn: (pose_loc[bn][0].copy(), pose_quat[bn][0].copy()) for bn in all_bones}
    report = {
        "asset_name": name,
        "source_npz": str(npz_path),
        "fbx_path": str(out_fbx),
        "frames": out_T,
        "fps": FPS,
        "duration_s": round((out_T - 1) / float(FPS), 4),
        "loop": is_loop,
        "auto_yaw_deg": round(applied_yaw, 1),
        "ground_err_cm_samples": check_zs,
        "max_abs_ground_err_cm": round(max(abs(z) for z in check_zs), 2),
    }
    return report, frame0_pose


def setup_qa_cycles_renderer():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for dtype in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dtype
                cp.get_devices()
                if [d for d in cp.devices if d.type == dtype]:
                    for d in cp.devices:
                        d.use = (d.type == dtype)
                    scene.cycles.device = "GPU"
                    break
            except Exception:
                pass
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 380
    scene.render.resolution_y = 380
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("CW_AnimQA_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bg.inputs["Color"].default_value = (0.045, 0.055, 0.06, 1.0)
    bg.inputs["Strength"].default_value = 0.90

    bpy.ops.mesh.primitive_plane_add(size=14.0, location=(0, 0, FLOOR_Z))
    fl = bpy.context.active_object
    m_fl = bpy.data.materials.new("CW_AnimQA_Floor")
    m_fl.use_nodes = True
    fnt = m_fl.node_tree
    fnt.nodes.clear()
    bsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    mout = fnt.nodes.new("ShaderNodeOutputMaterial")
    fnt.links.new(bsdf.outputs["BSDF"], mout.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (0.07, 0.075, 0.08, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    fl.data.materials.append(m_fl)

    def add_area(name, loc, tgt, energy, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.color = color; ld.size = 2.6
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()

    add_area("Key",  (-3.2, -4.4, 3.8), (0, 0, 1.45), 650.0, (0.96, 0.98, 1.0))
    add_area("Fill", (3.6,  -3.2, 2.2), (0, 0, 1.45), 260.0, (0.76, 0.92, 0.96))
    add_area("Rim",  (1.0,   4.0, 3.2), (0, 0, 1.55), 520.0, (0.68, 0.90, 1.0))

    cam_o = bpy.data.objects.new("QA_Cam", bpy.data.cameras.new("QA_Cam"))
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o
    return cam_o


def render_clip_strip(cam_o, spec: Dict, out_T: int) -> List[Tuple[str, str]]:
    TMP_QA_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    cam_loc = Vector(spec.get("qa_cam", (-2.75, -4.15, 1.65)))
    cam_tgt = Vector(spec.get("qa_tgt", (-0.10, 0.0, 1.42)))
    cam_o.location = cam_loc
    cam_o.rotation_euler = (cam_tgt - cam_loc).normalized().to_track_quat("-Z", "Y").to_euler()
    cam_o.data.lens = float(spec.get("qa_lens", 42.0))

    fracs = spec.get("qa_fracs", [0.0, 0.20, 0.40, 0.60, 0.80, 0.98])
    tiles = []
    for i, fr in enumerate(fracs):
        f_num = max(1, min(out_T, int(round(fr * (out_T - 1))) + 1))
        scene.frame_set(f_num)
        p = TMP_QA_DIR / f"{spec['asset_name']}_k{i}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tiles.append((f"{int(round(fr*100))}% ({(f_num-1)/FPS:.2f}s)", str(p)))
    return tiles


DEFAULT_CLIP_SPECS: Dict[str, Dict] = {
    "Idle": {
        "asset_name": "A_ChainWatcher_Idle",
        "title": "01 Idle (v03 · 3.80s 循环 · 290cm 巨汉双足锁地垂提重灯)",
        "npz": "01_idle/Candidates/cw_idle_v03.npz",
        "out_frames": 229,  # 3.80s
        "loop": True,
        "root_mode": "in_place",
        "yaw_mode": "pelvis",
        "xy_scale": 0.15,
        "smooth_win": 9,
        "loop_blend": 16,
        "hunch_extra_deg": 5.0,
        "arm_out_l_deg": -8.0,
        "arm_out_r_deg": -20.0,  # Heavy 40kg lantern cluster pulls right arm down naturally beside right thigh!
        "head_aim_up_deg": -6.0,
        "lock_both_feet": True,
        "qa_cam": (-2.45, -4.35, 1.65),
    },
    "Walk": {
        "asset_name": "A_ChainWatcher_Walk",
        "title": "02 Walk (v04 [47:88] · 1.37s 循环 · 沉重蹒跚步垂提灯串)",
        "npz": "02_walk/Candidates/cw_walk_v04.npz",
        "src_slice": (47, 88),
        "out_frames": 83,   # 1.367s (1 clean L->R->L cycle)
        "loop": True,
        "root_mode": "in_place",
        "yaw_mode": "travel",
        "xy_scale": 0.28,
        "smooth_win": 5,
        "loop_blend": 10,
        "hunch_extra_deg": 5.0,
        "arm_out_l_deg": -6.0,
        "arm_out_r_deg": -16.0,  # Heavy downward hang beside right thigh (auto clearance guard prevents thigh clip!)
        "head_aim_up_deg": -7.0,
        "leg_splay_scale": 0.90,
        "qa_cam": (-3.35, -3.55, 1.60),
    },
    "Chase": {
        "asset_name": "A_ChainWatcher_Chase",
        "title": "03 Chase (v01 [29:90] · 2.03s 双步循环 · 巨汉压低快步 300cm/s)",
        "npz": "03_chase/Candidates/cw_chase_v01.npz",
        "src_slice": (29, 90),
        "out_frames": 123,  # 2.033s (2 exact strides)
        "loop": True,
        "root_mode": "in_place",
        "yaw_mode": "travel",
        "xy_scale": 0.25,
        "smooth_win": 5,
        "loop_blend": 10,
        "hunch_extra_deg": 6.0,
        "arm_out_l_deg": -5.0,
        "arm_out_r_deg": -18.0,  # Heavy loping arm posture instead of outstretched wing!
        "head_aim_up_deg": -9.0,
        "leg_splay_scale": 0.92,
        "qa_cam": (-3.55, -3.45, 1.60),
    },
    "Hit": {
        "asset_name": "A_ChainWatcher_Hit",
        "title": "04 Hit (v02 [0:28] · 0.95s · 胸头重创后仰踉跄硬直)",
        "npz": "04_hit/Candidates/cw_hit_v02.npz",
        "src_slice": (0, 28),  # Pure chest-impact backward recoil & brace (crops late 90-deg stomach slump!)
        "out_frames": 58,      # 0.95s snappy combat hit reaction
        "loop": False,
        "root_mode": "in_place",
        "yaw_mode": "pelvis_start",
        "xy_scale": 0.35,
        "time_knots": [(0.0, 0.0), (0.30, 12.0), (0.68, 22.0), (1.0, 28.0)],
        "smooth_win": 5,
        "anchor_blend_in": 6,
        "anchor_blend_out": 16,
        "hunch_extra_deg": 2.0,
        "arm_out_l_deg": -4.0,
        "arm_out_r_deg": 8.0,
        "r_arm_motion_scale": 0.28,
        "head_aim_up_deg": -5.0,
        "qa_cam": (-2.75, -4.15, 1.62),
    },
    "Death": {
        "asset_name": "A_ChainWatcher_Death",
        "title": "05 Death (cw_death_backfall_v02 [24:83] · 1.85s 即刻后仰重坠仰卧倒地)",
        "npz": "05_death_backfall/Candidates/cw_death_backfall_v02.npz",
        "src_slice": (24, 83),  # Crop pre-fall forward hunch so lethal hit snaps IMMEDIATELY backward into supine fall!
        "out_frames": 112,      # 1.85s @ 60fps
        "loop": False,
        "is_death": True,
        "root_mode": "pelvis",
        "yaw_mode": "pelvis_start",
        "xy_scale": 0.72,
        "smooth_win": 3,
        "anchor_blend_in": 6,
        "anchor_blend_out": 0,
        "hunch_extra_deg": 2.0,
        "arm_out_l_deg": -2.0,
        "arm_out_r_deg": -4.0,
        "head_aim_up_deg": 0.0,
        "leg_splay_scale": 0.95,
        "qa_cam": (-4.85, -3.25, 2.05),
        "qa_tgt": (0.0, 0.65, 0.85),
        "qa_fracs": [0.0, 0.18, 0.36, 0.56, 0.78, 0.98],
    },
}


def stitch_qa_sheet(manifest_path: Path):
    from PIL import Image, ImageDraw, ImageFont

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = data["strips"]
    if not rows:
        return
    tw, th = 380, 380
    hdr_h = 34
    pad = 8
    ncols = 6
    W = ncols * tw + (ncols + 1) * pad
    H = len(rows) * (th + hdr_h + pad) + pad + 42
    canvas = Image.new("RGB", (W, H), (14, 18, 22))
    draw = ImageDraw.Draw(canvas)
    try:
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 15)
    except Exception:
        font_b = font_s = ImageFont.load_default()

    draw.text((pad, 10), f"ChainWatcher 60fps Retarget Mesh QA ({len(rows)} clips · 290 cm · 6 Gravity Lanterns)", fill=(230, 240, 248), font=font_b)
    y = 44
    for row in rows:
        draw.text((pad, y + 4), row["title"], fill=(140, 220, 255), font=font_s)
        y += hdr_h
        for c, (lbl, img_p) in enumerate(row["tiles"]):
            x = pad + c * (tw + pad)
            im = Image.open(img_p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (x, y))
            draw.rectangle((x, y, x + 130, y + 22), fill=(10, 14, 18))
            draw.text((x + 6, y + 3), lbl, fill=(235, 240, 245), font=font_s)
        y += th + pad

    out_png = REV_DIR / f"Sheet_ChainWatcher_60fps_MeshQA_{len(rows)}clips.png"
    canvas.save(str(out_png))
    print(f"[STITCHED] {out_png}", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--stitch", action="store_true")
    ap.add_argument("--clips", nargs="+", default=["Idle", "Walk", "Chase", "Hit"])
    ap.add_argument("--death-npz", type=str, default=None)
    ap.add_argument("--no-render", action="store_true")
    args = ap.parse_args(argv)

    REV_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = REV_DIR / "mesh_qa_manifest.json"
    if args.stitch:
        stitch_qa_sheet(manifest_path)
        return

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if not arms:
        raise RuntimeError(f"No ARMATURE found in {MASTER_BLEND}! Objects: {[o.name for o in bpy.data.objects]}")
    arm = arms[0]
    # Keep exact master armature name (root.001) so exported Anim FBX root bone matches SK_ChainWatcher_Skeleton 1:1!
    body_obj = bpy.data.objects.get("Mesh_ChainWatcher_Body") or next(
        (o for o in bpy.data.objects if o.type == "MESH" and "Body" in o.name),
        max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices)),
    )
    print(f"[Blend] arm={arm.name} ({len(arm.data.bones)} bones), body={body_obj.name} ({len(body_obj.data.vertices)} verts)", flush=True)

    # Cache lower-leg/foot vertex indices (rest Z < 0.25m) for crisp sole grounding!
    foot_vert_indices = [v.index for v in body_obj.data.vertices if v.co.z < 0.25]
    tpose_rot, rest_pos, scale_ratio = compute_tpose_calibration(arm)
    rest_rot = {b.name: (arm.matrix_world @ arm.pose.bones[b.name].matrix).to_3x3().normalized() for b in arm.pose.bones}
    print(f"[Calib] 290cm rig ready: scale_ratio={scale_ratio:.3f}, foot_verts={len(foot_vert_indices)}", flush=True)

    cam_o = None if args.no_render else setup_qa_cycles_renderer()
    anchor_pose = load_anchor()

    reports = []
    strips = []
    for ck in args.clips:
        spec = dict(DEFAULT_CLIP_SPECS[ck])
        if ck == "Death" and args.death_npz:
            spec["npz"] = args.death_npz
            spec["title"] = f"05 Death ({Path(args.death_npz).stem} · 2.20s 后仰重坠倒地)"
        rep, f0 = build_clip(arm, body_obj, foot_vert_indices, tpose_rot, rest_rot, rest_pos, scale_ratio, spec, anchor_pose)
        if ck == "Idle":
            anchor_pose = f0
            save_anchor(anchor_pose)
        reports.append(rep)
        if not args.no_render and cam_o is not None:
            tiles = render_clip_strip(cam_o, spec, rep["frames"])
            strips.append({"asset_name": spec["asset_name"], "title": spec["title"], "tiles": tiles})

    if not args.no_render:
        manifest = {"monster": "ChainWatcher", "fps": FPS, "reports": reports, "strips": strips}
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] Polished {len(reports)} clips -> {MASTERS_DIR}", flush=True)


if __name__ == "__main__":
    main()
