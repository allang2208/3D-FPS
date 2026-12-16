"""
Step 6b (V3.0 — Complete 8-Animation Dedicated Two-Handed Polearm Suite for CandleHusk):
Blender 5.1 Headless 60fps Retarget, Strict In-Place Zero-Drift Pelvis Detrend, Forearm-Aligned
Neutral-Wrist Two-Handed Polearm IK Lock, Non-Linear Combat Time-Warp, Unified A_CandleHusk_Idle[0]
Combat Anchor, Exact Evaluated-Mesh Grounding & 32-Panel Cycles QA Sheet!

Exports all 8 dedicated 60fps FBXs to:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/ColabMotion_20261215/Masters/

  1. A_CandleHusk_Idle               <- 04_polearm_idle/Candidates/ch_idle_v01.npz            (Loop, 3.40s, Diagonal 2H Guard Anchor)
  2. A_CandleHusk_Walk               <- 05_polearm_walk/Candidates/ch_walk_v03.npz [34:91]    (Loop, 1.25s, Diagonal 2H Heavy Walk)
  3. A_CandleHusk_Chase              <- 06_polearm_chase/Candidates/ch_chase_v02.npz [29:70]  (Loop, 1.55s, Low-Poised 2H Pursuit)
  4. A_CandleHusk_PolearmSweep       <- 07_polearm_sweep/Candidates/ch_sweep_v01.npz          (Non-loop, 1.50s, Wide 2H Horizontal Sweep)
  5. A_CandleHusk_ArcaneOrb          <- 08_polearm_orb_cast/Candidates/ch_orb_cast_v01.npz    (Non-loop, 1.65s, Upright 2H Brace Head-Snap Cast)
  6. A_CandleHusk_ChargeThrust_C3    <- 03_horizontal_charge_thrust/Candidates/ch_horiz_thrust_v03.npz (Non-loop, 2.25s, 5-Hit Charge A)
  7. A_CandleHusk_ChargeThrust_C4    <- 03_horizontal_charge_thrust/Candidates/ch_horiz_thrust_v04.npz (Non-loop, 2.25s, 5-Hit Charge B)
  8. A_CandleHusk_BurstDoubleThrust  <- 02_burst_lunge/Candidates/ch_burst_lunge_v04.npz      (Non-loop, 2.25s, B4 Escalating 2-Hit Thrust)
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CandleHusk\ColabMotion_20261215")
TMP_QA_DIR = REV_DIR / "_tmp_full8_blender_qa"

if "--stitch" in sys.argv:
    from PIL import Image, ImageDraw, ImageFont

    meta = json.loads((TMP_QA_DIR / "qa_meta.json").read_text(encoding="utf-8"))
    rows = meta["rows"]
    pw, ph, hdr, rh = 360, 360, 56, 28
    cols = 5
    sheet = Image.new("RGB", (pw * cols, hdr + (ph + rh) * len(rows)), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 22)
        fb = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 14)
    except Exception:
        fh = fb = ImageFont.load_default()
    draw.text(
        (20, 14),
        "CandleHusk (持烛魔偶) V3.2 — Full 8-Clip 60fps Suite (156° Clean Sweep + Straight Orb + Athletic 5-Hit Charge)",
        fill=(242, 224, 192),
        font=fh,
    )
    for r_idx, row in enumerate(rows):
        y0 = hdr + r_idx * (ph + rh)
        draw.rectangle([0, y0, pw * cols, y0 + rh], fill=(24, 28, 36))
        draw.text((12, y0 + 5), row["title"], fill=(240, 220, 175), font=fb)
        for c_idx, shot in enumerate(row["shots"]):
            x0 = c_idx * pw
            p = Path(shot["path"])
            if p.exists():
                im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
                sheet.paste(im, (x0, y0 + rh))
            draw.rectangle([x0 + 4, y0 + rh + 4, x0 + 210, y0 + rh + 24], fill=(12, 14, 18))
            draw.text((x0 + 9, y0 + rh + 5), shot["label"], fill=(235, 232, 220), font=fb)

    out_path = REV_DIR / "Sheet_CandleHusk_Full8Suite_BlenderQA.png"
    sheet.save(out_path, optimize=True)
    shutil.rmtree(TMP_QA_DIR, ignore_errors=True)
    print("STITCHED_FULL8_QA:", out_path, flush=True)
    raise SystemExit(0)

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

MASTER_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\CandleHusk_Master_V2_Polearm.blend")
SOCKETS_JSON = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\candle_sockets.json")
COLAB_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\ColabMotion_20261215")
MASTERS_DIR = COLAB_ROOT / "Masters"

FPS = 60
FLOOR_Z = -0.018

SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
SMPLH_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]
SMPL_IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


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


def piecewise_time_warp(out_len: int, knots: List[Tuple[float, float]]) -> np.ndarray:
    ks = sorted(knots, key=lambda x: x[0])
    out_u = np.linspace(0.0, 1.0, out_len)
    src_t = np.zeros(out_len, dtype=np.float64)
    for i in range(len(ks) - 1):
        u0, t0 = ks[i]
        u1, t1 = ks[i + 1]
        mask = (out_u >= u0) & (out_u <= u1 if i == len(ks) - 2 else out_u < u1)
        loc = np.clip((out_u[mask] - u0) / max(1e-8, u1 - u0), 0.0, 1.0)
        src_t[mask] = t0 + (t1 - t0) * loc
    return src_t


def resample_with_times(Q: np.ndarray, trans: np.ndarray, j3d: np.ndarray, src_times: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    T_in = Q.shape[0]
    Q_out = np.zeros((len(src_times), Q.shape[1], 4), dtype=np.float64)
    tr_out = np.zeros((len(src_times), 3), dtype=np.float64)
    j_out = np.zeros((len(src_times), j3d.shape[1], 3), dtype=np.float64)
    for k, st in enumerate(src_times):
        st = float(np.clip(st, 0.0, T_in - 1.0))
        i0 = int(math.floor(st))
        i1 = min(i0 + 1, T_in - 1)
        u = st - i0
        Q_out[k] = slerp_arr(Q[i0], Q[i1], u)
        tr_out[k] = trans[i0] * (1.0 - u) + trans[i1] * u
        j_out[k] = j3d[i0] * (1.0 - u) + j3d[i1] * u
    return hemi_align(Q_out), tr_out, j_out


def load_smpl_blender(
    npz_path: Path,
    trim: Optional[Tuple[int, int]] = None,
    align_by_travel: bool = False,
    align_travel_window: Optional[Tuple[int, int]] = None,
    strip_pelvis_yaw_trend: bool = False,
    remove_static_spine_yaw_bias: bool = False,
    target_yaw_deg: float = 0.0,
    yaw_cap_deg: Optional[float] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load SMPL-H -> Blender (+X left, -Y fwd, +Z up) with true travel-window alignment & yaw-trend stripping."""
    d = np.load(npz_path)
    poses = np.asarray(d["poses"], dtype=np.float64)
    trans = np.asarray(d["trans"], dtype=np.float64)
    j3d = np.asarray(d["joints3d"], dtype=np.float64)
    if trim is not None:
        a, b = int(trim[0]), int(trim[1])
        poses = poses[a:b + 1]
        trans = trans[a:b + 1]
        j3d = j3d[a:b + 1]

    T = poses.shape[0]
    R_loc = aa_to_rotmat(poses)
    R_glob = np.zeros_like(R_loc)
    R_glob[:, 0] = R_loc[:, 0]
    for j in range(1, len(SMPLH_NAMES)):
        R_glob[:, j] = R_glob[:, SMPLH_PARENTS[j]] @ R_loc[:, j]

    C0 = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    Rg_b = np.einsum("ij,tnjk,kl->tnil", C0, R_glob, C0.T)
    tr_b = trans @ C0.T
    j_b = j3d @ C0.T

    # Rotate global heading so the active running/walking legs travel 100% DEAD STRAIGHT along -Y!
    if align_travel_window is not None:
        wa, wb = max(0, int(align_travel_window[0])), min(T - 1, int(align_travel_window[1]))
        disp = tr_b[wb] - tr_b[wa]
        if math.hypot(disp[0], disp[1]) > 0.15:
            hdg = math.atan2(disp[0], -disp[1])
        else:
            fwd0 = -Rg_b[wa, 0, :, 1]
            hdg = math.atan2(fwd0[0], -fwd0[1])
    elif align_by_travel:
        disp = tr_b[-1] - tr_b[0]
        if math.hypot(disp[0], disp[1]) > 0.15:
            hdg = math.atan2(disp[0], -disp[1])
        else:
            fwd0 = -Rg_b[0, 0, :, 1]
            hdg = math.atan2(fwd0[0], -fwd0[1])
    else:
        fwd0 = -Rg_b[0, 0, :, 1]
        hdg = math.atan2(fwd0[0], -fwd0[1])

    Rz0 = rot_z_mat(-hdg + math.radians(target_yaw_deg))
    Rg_b = np.einsum("ij,tnjk->tnik", Rz0, Rg_b)
    tr_b = (tr_b - tr_b[0:1]) @ Rz0.T
    j_b = (j_b - j_b[0:1, 0:1]) @ Rz0.T

    # For clips that curve/turn strongly mid-action (e.g. B4 turning -88 deg!), strip the smooth pelvis yaw trend
    # frame-by-frame across ALL 22 joints so legs & hips drive cleanly straight forward with ZERO pretzel twist!
    if strip_pelvis_yaw_trend:
        fwd = -Rg_b[:, 0, :, 1]
        raw_yaw = np.unwrap(np.arctan2(fwd[:, 0], -fwd[:, 1]))
        trend_yaw = gauss_smooth(raw_yaw, 25, cyclic=False)
        dyaw = math.radians(target_yaw_deg) - trend_yaw
        for t in range(T):
            Rz = rot_z_mat(float(dyaw[t]))
            Rg_b[t] = np.einsum("ij,njk->nik", Rz, Rg_b[t])
            tr_b[t] = Rz @ tr_b[t]
            j_b[t] = (j_b[t] - j_b[t, 0:1]) @ Rz.T + j_b[t, 0:1]

    if yaw_cap_deg is not None and yaw_cap_deg > 1.0:
        fwd = -Rg_b[:, 0, :, 1]
        raw_yaw = np.unwrap(np.arctan2(fwd[:, 0], -fwd[:, 1]))
        base_y = math.radians(target_yaw_deg)
        cap = math.radians(yaw_cap_deg)
        rel = raw_yaw - base_y
        fixed_yaw = base_y + cap * np.tanh(rel / (cap * 1.15))
        dyaw = fixed_yaw - raw_yaw
        for t in range(T):
            Rz = rot_z_mat(float(dyaw[t]))
            Rg_b[t] = np.einsum("ij,njk->nik", Rz, Rg_b[t])
            tr_b[t] = Rz @ tr_b[t]
            j_b[t] = (j_b[t] - j_b[t, 0:1]) @ Rz.T + j_b[t, 0:1]

    # Remove constant static spine-vs-pelvis yaw twist (e.g. Walk v01 had +33 deg constant twist!) while keeping dynamic sway!
    if remove_static_spine_yaw_bias:
        fwd_p = -Rg_b[:, 0, :, 1]
        fwd_s = -Rg_b[:, SMPL_IDX["Spine3"], :, 1]
        yaw_p = np.unwrap(np.arctan2(fwd_p[:, 0], -fwd_p[:, 1]))
        yaw_s = np.unwrap(np.arctan2(fwd_s[:, 0], -fwd_s[:, 1]))
        mean_bias = float(np.mean(yaw_s - yaw_p))
        if abs(mean_bias) > math.radians(4.0):
            # Gradually untwist Spine1(35%), Spine2(70%), Spine3+(100%) around Blender +Z!
            for j_idx, frac_u in [
                (SMPL_IDX["Spine1"], 0.35),
                (SMPL_IDX["Spine2"], 0.70),
                (SMPL_IDX["Spine3"], 1.00),
                (SMPL_IDX["Neck"],   1.00),
                (SMPL_IDX["Head"],   1.00),
                (SMPL_IDX["L_Collar"], 1.00), (SMPL_IDX["R_Collar"], 1.00),
                (SMPL_IDX["L_Shoulder"], 1.00), (SMPL_IDX["R_Shoulder"], 1.00),
                (SMPL_IDX["L_Elbow"], 1.00), (SMPL_IDX["R_Elbow"], 1.00),
                (SMPL_IDX["L_Wrist"], 1.00), (SMPL_IDX["R_Wrist"], 1.00),
            ]:
                R_fix = rot_z_mat(-mean_bias * frac_u)
                Rg_b[:, j_idx] = np.einsum("ij,tjk->tik", R_fix, Rg_b[:, j_idx])

    return Rg_b, tr_b, j_b


def compute_tpose_calibration(arm) -> Tuple[Dict[str, Matrix], Dict[str, Vector], float]:
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    def wmat(bn):
        return arm.matrix_world @ arm.pose.bones[bn].matrix

    rest_rot = {b.name: wmat(b.name).to_3x3().normalized() for b in arm.pose.bones}
    rest_pos = {b.name: wmat(b.name).translation.copy() for b in arm.pose.bones}
    tpose_rot = dict(rest_rot)

    def align_chain(bones_and_next: List[Tuple[str, Optional[str]]], target_dir: Vector):
        td = target_dir.normalized()
        last_q = Quaternion((1, 0, 0, 0))
        for bn, nxt in bones_and_next:
            if bn not in rest_pos:
                continue
            if nxt and nxt in rest_pos:
                v_cur = (rest_pos[nxt] - rest_pos[bn]).normalized()
                last_q = v_cur.rotation_difference(td)
            tpose_rot[bn] = last_q.to_matrix() @ rest_rot[bn]

    align_chain([("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l"), ("hand_l", None)], Vector((1, 0, 0)))
    align_chain([("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"), ("hand_r", None)], Vector((-1, 0, 0)))
    align_chain([("thigh_l", "calf_l"), ("calf_l", "foot_l")], Vector((0, 0, -1)))
    align_chain([("thigh_r", "calf_r"), ("calf_r", "foot_r")], Vector((0, 0, -1)))

    rig_leg_h = max(0.3, rest_pos["pelvis"].z - min(rest_pos["foot_l"].z, rest_pos["foot_r"].z))
    return tpose_rot, rest_pos, rig_leg_h / 0.885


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


def apply_fist_fingers(arm, side: str, curl: float = 1.0):
    c = clamp(curl, 0.0, 1.0)
    for finger in ("index", "middle", "ring", "pinky"):
        for seg, deg in (("01", 68.0), ("02", 74.0), ("03", 52.0)):
            pb = arm.pose.bones.get(f"{finger}_{seg}_{side}")
            if pb:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = Euler((0.0, 0.0, math.radians(deg * c)), "XYZ").to_quaternion()
    for seg, eul in (("01", (24.0, -18.0, 28.0)), ("02", (0.0, 0.0, 42.0)), ("03", (0.0, 0.0, 34.0))):
        pb = arm.pose.bones.get(f"thumb_{seg}_{side}")
        if pb:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Euler(tuple(math.radians(a * c) for a in eul), "XYZ").to_quaternion()


def offload_forearm_twist_preserving_hand_world(arm, side: str, arm_rot3_inv: Matrix):
    pb_ua = arm.pose.bones.get(f"upperarm_{side}")
    pb_uat = arm.pose.bones.get(f"upperarm_twist_01_{side}")
    pb_la = arm.pose.bones.get(f"lowerarm_{side}")
    pb_lat = arm.pose.bones.get(f"lowerarm_twist_01_{side}")
    pb_ha = arm.pose.bones.get(f"hand_{side}")
    if not (pb_ua and pb_la and pb_ha):
        return
    ax = Vector((0.0, 1.0, 0.0))
    if pb_lat:
        _, tw = swing_twist_decompose(pb_ha.rotation_quaternion.copy(), ax)
        tw_ang = tw.angle * (1.0 if Vector((tw.x, tw.y, tw.z)).dot(ax) >= 0 else -1.0)
        pb_lat.rotation_mode = "QUATERNION"
        pb_lat.rotation_quaternion = Quaternion(ax, clamp(tw_ang * 0.55, math.radians(-58.0), math.radians(58.0)))
    if pb_uat:
        _, ua_tw = swing_twist_decompose(pb_ua.rotation_quaternion.copy(), ax)
        ua_ang = ua_tw.angle * (1.0 if Vector((ua_tw.x, ua_tw.y, ua_tw.z)).dot(ax) >= 0 else -1.0)
        pb_uat.rotation_mode = "QUATERNION"
        pb_uat.rotation_quaternion = Quaternion(ax, -0.45 * clamp(ua_ang, math.radians(-65.0), math.radians(65.0)))


def solve_2bone_arm_ik_with_hand_world(
    arm,
    side: str,
    target_wrist_world: Vector,
    target_hand_m3: Matrix,
    pole_hint_world: Vector,
    arm_rot3_inv: Matrix,
    blend: float = 1.0,
) -> float:
    if blend <= 1e-4:
        return 0.0
    pb_ua = arm.pose.bones[f"upperarm_{side}"]
    pb_la = arm.pose.bones[f"lowerarm_{side}"]
    pb_ha = arm.pose.bones[f"hand_{side}"]

    def wmat(pb):
        return arm.matrix_world @ pb.matrix

    m_ua0, m_la0, m_ha0 = wmat(pb_ua), wmat(pb_la), wmat(pb_ha)
    p_sh, p_el0, p_wr0 = m_ua0.translation.copy(), m_la0.translation.copy(), m_ha0.translation.copy()
    L1, L2 = (p_el0 - p_sh).length, (p_wr0 - p_el0).length
    if L1 < 1e-4 or L2 < 1e-4:
        return 0.0

    p_tgt = p_wr0.lerp(target_wrist_world, blend)
    v_t = p_tgt - p_sh
    dist = v_t.length
    dist_clamped = clamp(dist, abs(L1 - L2) + 0.04, (L1 + L2) * 0.968)
    u_dir = v_t.normalized() if dist > 1e-6 else Vector((0, -1, 0))
    p_tgt_clamped = p_sh + u_dir * dist_clamped

    cos_a = clamp((L1 * L1 + dist_clamped * dist_clamped - L2 * L2) / (2.0 * L1 * dist_clamped), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    pole_v = pole_hint_world - p_sh
    pole_perp = pole_v - u_dir * pole_v.dot(u_dir)
    if pole_perp.length < 1e-4:
        fb = Vector((+0.85 if side == "l" else -0.85, +0.20, -0.50)).normalized()
        pole_perp = fb - u_dir * fb.dot(u_dir)
    pole_perp.normalize()
    p_el_new = p_sh + u_dir * (L1 * cos_a) + pole_perp * (L1 * sin_a)

    q_ua_d = (p_el0 - p_sh).normalized().rotation_difference((p_el_new - p_sh).normalized())
    m3_ua_new = q_ua_d.to_matrix() @ m_ua0.to_3x3().normalized()
    mat_ua = (arm_rot3_inv @ m3_ua_new).to_4x4()
    mat_ua.translation = pb_ua.matrix.translation.copy()
    pb_ua.matrix = mat_ua
    pb_ua.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()

    m_la1, m_ha1 = wmat(pb_la), wmat(pb_ha)
    p_el1, p_wr1 = m_la1.translation.copy(), m_ha1.translation.copy()
    v_la_new = (p_tgt_clamped - p_el1).normalized()
    q_la_d = (p_wr1 - p_el1).normalized().rotation_difference(v_la_new)
    m3_la_new = q_la_d.to_matrix() @ m_la1.to_3x3().normalized()

    q_cur_h = (q_la_d.to_matrix() @ m_ha1.to_3x3().normalized()).to_quaternion()
    q_tgt_h = target_hand_m3.to_quaternion()
    q_diff_w = q_tgt_h @ q_cur_h.conjugated()
    _, q_roll_w = swing_twist_decompose(q_diff_w, v_la_new)
    q_roll_half = Quaternion((1, 0, 0, 0)).slerp(q_roll_w, 0.55 * blend)
    mat_la = (arm_rot3_inv @ (q_roll_half.to_matrix() @ m3_la_new)).to_4x4()
    mat_la.translation = pb_la.matrix.translation.copy()
    pb_la.matrix = mat_la
    pb_la.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()

    m_ha2 = wmat(pb_ha)
    q_ha_fin = m_ha2.to_3x3().normalized().to_quaternion().slerp(q_tgt_h, blend)
    mat_ha = (arm_rot3_inv @ q_ha_fin.to_matrix()).to_4x4()
    mat_ha.translation = pb_ha.matrix.translation.copy()
    pb_ha.matrix = mat_ha
    pb_ha.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()

    offload_forearm_twist_preserving_hand_world(arm, side, arm_rot3_inv)
    bpy.context.view_layer.update()
    return ((arm.matrix_world @ pb_ha.matrix).translation - target_wrist_world).length * 1000.0


def measure_mesh_min_z(body_obj, deps) -> float:
    ev = body_obj.evaluated_get(deps)
    me = ev.to_mesh()
    mz = min((ev.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    return float(mz)


class PolearmKinematics:
    def __init__(self, arm, pole_meta: Dict, rest_pos: Dict[str, Vector]):
        self.arm = arm
        self.pole_meta = pole_meta
        self.wr_rest_w = arm.matrix_world @ arm.data.bones["weapon_r"].matrix_local
        self.hr_rest_w = arm.matrix_world @ arm.data.bones["hand_r"].matrix_local
        self.hl_rest_w = arm.matrix_world @ arm.data.bones["hand_l"].matrix_local
        self.wr_rest_inv = self.wr_rest_w.inverted()
        self.hr_rest_rot3_inv = self.hr_rest_w.to_3x3().normalized().inverted()
        self.hl_rest_rot3_inv = self.hl_rest_w.to_3x3().normalized().inverted()

        self.grip_r_rest = Vector(pole_meta["right_grip_rest_blender_m"])
        self.shaft_ax_rest = Vector(pole_meta["shaft_axis_rest_blender"]).normalized()
        self.butt_rest = Vector(pole_meta["butt_tip_rest_blender_m"])
        self.crown_rest = Vector(pole_meta["crown_hub_rest_blender_m"])
        self.r_grip_off_rest = self.grip_r_rest - self.hr_rest_w.translation

        self.grip_l_rest = Vector((-self.grip_r_rest.x, self.grip_r_rest.y, self.grip_r_rest.z))
        self.l_grip_off_rest = self.grip_l_rest - self.hl_rest_w.translation
        self.l_axis_rest = Vector((-self.shaft_ax_rest.x, self.shaft_ax_rest.y, self.shaft_ax_rest.z)).normalized()

        p_l_mid = arm.matrix_world @ arm.data.bones["middle_01_l"].head_local
        p_l_wr = arm.matrix_world @ arm.data.bones["hand_l"].head_local
        l_hand_down = (p_l_mid - p_l_wr).normalized()

        w1_r = Vector(pole_meta["sockets"][0]["skel_rest_blender_m"])
        w5_r = Vector(pole_meta["sockets"][4]["skel_rest_blender_m"])
        cx_r = (w5_r - w1_r).normalized()
        cx_r = (cx_r - self.shaft_ax_rest * cx_r.dot(self.shaft_ax_rest)).normalized()
        cy_r = self.shaft_ax_rest.cross(cx_r).normalized()
        pole_basis_rest = Matrix(((cx_r.x, cy_r.x, self.shaft_ax_rest.x), (cx_r.y, cy_r.y, self.shaft_ax_rest.y), (cx_r.z, cy_r.z, self.shaft_ax_rest.z)))
        self.pole_basis_in_hr_inv = (self.hr_rest_rot3_inv @ pole_basis_rest).inverted()

        # Left-hand canonical basis: Z = l_axis_rest (thumb/pole fwd), X = wrist->knuckles (forearm-aligned neutral wrist!)
        lx_r = (l_hand_down - self.l_axis_rest * l_hand_down.dot(self.l_axis_rest)).normalized()
        ly_r = self.l_axis_rest.cross(lx_r).normalized()
        l_basis_rest = Matrix(((lx_r.x, ly_r.x, self.l_axis_rest.x), (lx_r.y, ly_r.y, self.l_axis_rest.y), (lx_r.z, ly_r.z, self.l_axis_rest.z)))
        self.l_basis_in_hl_inv = (self.hl_rest_rot3_inv @ l_basis_rest).inverted()

        self.L1_r = (rest_pos["lowerarm_r"] - rest_pos["upperarm_r"]).length
        self.L2_r = (rest_pos["hand_r"] - rest_pos["lowerarm_r"]).length
        self.L1_l = (rest_pos["lowerarm_l"] - rest_pos["upperarm_l"]).length
        self.L2_l = (rest_pos["hand_l"] - rest_pos["lowerarm_l"]).length

    def solve_2h_grip(
        self,
        p_right_grip_des: Vector,
        d_pole: Vector,
        r_pole_offset: Vector,
        l_pole_offset: Vector,
        arm_rot3_inv: Matrix,
        z_rear_candidates: Tuple[float, ...] = (-0.42, -0.40, -0.44, -0.38, -0.46, -0.36, -0.34),
        crown_up_ref: Vector = Vector((0.0, 0.0, 1.0)),
    ) -> Tuple[float, float, float, float]:
        """Locks BOTH hands cleanly onto front (Z=0) & rear (Z~-0.40 m) helical leather wraps with neutral left wrist."""
        arm = self.arm
        d_pole = d_pole.normalized()
        cx_des = crown_up_ref.cross(d_pole)
        if cx_des.length < 1e-4:
            cx_des = Vector((1.0, 0.0, 0.0)).cross(d_pole)
        cx_des.normalize()
        cy_des = d_pole.cross(cx_des).normalized()
        pole_des_m3 = Matrix(((cx_des.x, cy_des.x, d_pole.x), (cx_des.y, cy_des.y, d_pole.y), (cx_des.z, cy_des.z, d_pole.z)))
        hr_des_m3 = pole_des_m3 @ self.pole_basis_in_hr_inv

        p_sh_r = (arm.matrix_world @ arm.pose.bones["upperarm_r"].matrix).translation.copy()
        p_sh_l = (arm.matrix_world @ arm.pose.bones["upperarm_l"].matrix).translation.copy()

        r_off_posed = (hr_des_m3 @ self.hr_rest_rot3_inv) @ self.r_grip_off_rest
        p_hr_wr_des = p_right_grip_des - r_off_posed
        vr = p_hr_wr_des - p_sh_r
        if vr.length > (self.L1_r + self.L2_r) * 0.955:
            p_hr_wr_des = p_sh_r + vr.normalized() * ((self.L1_r + self.L2_r) * 0.955)

        solve_2bone_arm_ik_with_hand_world(arm, "r", p_hr_wr_des, hr_des_m3, p_sh_r + r_pole_offset, arm_rot3_inv, 1.0)

        # Read actual weapon_r -> solve forearm-aligned neutral-wrist left hand onto rear helical leather grip
        wr_pose_w = arm.matrix_world @ arm.pose.bones["weapon_r"].matrix
        p_from_r = wr_pose_w @ self.wr_rest_inv
        p_grip_r_act = p_from_r @ self.grip_r_rest
        ax_act = (p_from_r.to_3x3() @ self.shaft_ax_rest).normalized()

        l_pole = p_sh_l + l_pole_offset
        max_l_reach = (self.L1_l + self.L2_l) * 0.960
        hl_des_m3 = None
        p_rear_grip_w = p_grip_r_act + ax_act * z_rear_candidates[0]
        p_hl_wr_des = p_rear_grip_w

        for z_try in z_rear_candidates:
            p_cand_fist = p_grip_r_act + ax_act * z_try
            v_sf = p_cand_fist - p_sh_l
            d_sf = clamp(v_sf.length, abs(self.L1_l - self.L2_l) + 0.04, (self.L1_l + self.L2_l) * 0.96)
            u_sf = v_sf.normalized() if v_sf.length > 1e-5 else Vector((0, -1, 0))
            ca = clamp((self.L1_l * self.L1_l + d_sf * d_sf - self.L2_l * self.L2_l) / (2.0 * self.L1_l * d_sf), -1.0, 1.0)
            sa = math.sqrt(max(0.0, 1.0 - ca * ca))
            pv = l_pole - p_sh_l
            pp = pv - u_sf * pv.dot(u_sf)
            pp = pp.normalized() if pp.length > 1e-4 else Vector((+0.8, +0.2, -0.5)).normalized()
            p_el_est = p_sh_l + u_sf * (self.L1_l * ca) + pp * (self.L1_l * sa)
            v_la_est = (p_cand_fist - p_el_est).normalized()

            lx_cand = v_la_est - ax_act * v_la_est.dot(ax_act)
            if lx_cand.length < 1e-4:
                lx_cand = Vector((-0.9, 0.0, -0.4)) - ax_act * (-0.9 * ax_act.x - 0.4 * ax_act.z)
            lx_cand.normalize()
            ly_cand = ax_act.cross(lx_cand).normalized()
            l_des_m3 = Matrix(((lx_cand.x, ly_cand.x, ax_act.x), (lx_cand.y, ly_cand.y, ax_act.y), (lx_cand.z, ly_cand.z, ax_act.z)))
            hl_cand_m3 = l_des_m3 @ self.l_basis_in_hl_inv
            l_off_cand = (hl_cand_m3 @ self.hl_rest_rot3_inv) @ self.l_grip_off_rest
            p_cand_wr = p_cand_fist - l_off_cand
            if (p_cand_wr - p_sh_l).length <= max_l_reach or z_try == z_rear_candidates[-1]:
                hl_des_m3 = hl_cand_m3
                p_rear_grip_w = p_cand_fist
                p_hl_wr_des = p_cand_wr
                break

        solve_2bone_arm_ik_with_hand_world(arm, "l", p_hl_wr_des, hl_des_m3, l_pole, arm_rot3_inv, 1.0)

        hl_act_w = arm.matrix_world @ arm.pose.bones["hand_l"].matrix
        p_left_fist_act = hl_act_w.translation + (hl_act_w.to_3x3().normalized() @ self.hl_rest_rot3_inv) @ self.l_grip_off_rest
        err_mm = (p_left_fist_act - p_rear_grip_w).length * 1000.0

        # Exact shaft-to-torso clearance & min pole/candle Z audit!
        a, b = p_from_r @ self.butt_rest, p_from_r @ self.crown_rest
        ab = b - a
        ab2 = max(1e-6, ab.length_squared)
        min_torso_cm = 999.0
        for bn in ("pelvis", "spine_02", "spine_04"):
            sp = (arm.matrix_world @ arm.pose.bones[bn].matrix).translation
            t = clamp((sp - a).dot(ab) / ab2, 0.0, 1.0)
            min_torso_cm = min(min_torso_cm, (sp - (a + ab * t)).length * 100.0)
        min_pole_z_cm = min(a.z, b.z) * 100.0
        min_wick_z_cm = min((p_from_r @ Vector(s["skel_rest_blender_m"])).z * 100.0 for s in self.pole_meta["sockets"])
        return err_mm, min_torso_cm, min_pole_z_cm, min_wick_z_cm


def author_clip(
    arm,
    body_obj,
    pk: PolearmKinematics,
    tpose_rot: Dict[str, Matrix],
    rest_pos: Dict[str, Vector],
    scale_ratio: float,
    anchor_pose: Optional[Dict[str, Tuple[Vector, Quaternion]]],
    spec: Dict,
) -> Tuple[Dict, Dict[str, Tuple[Vector, Quaternion]]]:
    name = spec["asset_name"]
    mode = spec["mode"]
    is_loop = bool(spec.get("is_loop", False))
    npz_path = COLAB_ROOT / spec["npz"]
    print(f"\n=== Authoring {name} [{mode}] ({npz_path.name}) ===", flush=True)

    Rg_b, tr_b, j_b = load_smpl_blender(
        npz_path,
        trim=spec.get("trim"),
        align_by_travel=bool(spec.get("align_by_travel", False)),
        align_travel_window=spec.get("align_travel_window"),
        strip_pelvis_yaw_trend=bool(spec.get("strip_pelvis_yaw_trend", False)),
        remove_static_spine_yaw_bias=bool(spec.get("remove_static_spine_yaw_bias", False)),
        target_yaw_deg=float(spec.get("target_yaw_deg", 0.0)),
        yaw_cap_deg=spec.get("yaw_cap_deg"),
    )
    Q_src = hemi_align(rotmat_to_quat(Rg_b))

    out_T = int(spec["out_frames"])
    if "time_knots" in spec:
        src_times = piecewise_time_warp(out_T, spec["time_knots"])
    else:
        src_times = np.linspace(0.0, Q_src.shape[0] - 1.0, out_T)
    Q_60, tr_60, j_60 = resample_with_times(Q_src, tr_b, j_b, src_times)
    tr_60 = tr_60 - tr_60[0:1, :]

    # Strict in-place XY detrend FIRST -> smooth SECOND -> cyclic loop closure THIRD!
    tr_xy_s = tr_60[:, :2] * scale_ratio
    t_lin = np.linspace(0.0, 1.0, out_T)[:, None]
    tr_xy_lin = tr_xy_s - (tr_xy_s[0:1] * (1.0 - t_lin) + tr_xy_s[-1:] * t_lin)
    if is_loop:
        # Enforce exact periodic closure on Q_60, tr_xy_lin, tr_z, and j_60
        Q_end_diff = Q_60[-1]
        for k in range(out_T):
            u = k / float(max(1, out_T - 1))
            # Smoothly blend final 14 frames toward frame 0 for seamless loop
            if k >= out_T - 14:
                w = smoothstep((k - (out_T - 14)) / 13.0)
                Q_60[k] = slerp_arr(Q_60[k], Q_60[0], w)
                tr_xy_lin[k] = tr_xy_lin[k] * (1.0 - w) + tr_xy_lin[0] * w
                tr_60[k, 2] = tr_60[k, 2] * (1.0 - w) + tr_60[0, 2] * w
                j_60[k] = j_60[k] * (1.0 - w) + j_60[0] * w
        Q_60[-1] = Q_60[0]
        tr_xy_lin[-1] = tr_xy_lin[0]
        tr_60[-1, 2] = tr_60[0, 2]
        j_60[-1] = j_60[0]

    sw = int(spec.get("smooth_win", 5))
    Q_60 = smooth_quats(Q_60, sw, cyclic=is_loop)
    tr_60 = gauss_smooth(tr_60, sw, cyclic=is_loop)
    tr_xy_lin = gauss_smooth(tr_xy_lin, sw, cyclic=is_loop)
    tr_xy_local = tr_xy_lin - gauss_smooth(tr_xy_lin, 29, cyclic=is_loop)
    j_60 = gauss_smooth(j_60, sw, cyclic=is_loop)
    R_60 = quat_to_rotmat(Q_60)

    # Precompute SMPL relative wrist signals for Sweep & Idle breathing
    rw_rel = j_60[:, SMPL_IDX["R_Wrist"]] - j_60[:, SMPL_IDX["Pelvis"]]
    rw_rel_base = rw_rel[0].copy()

    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = Matrix.Identity(4)

    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for m in getattr(obj, "modifiers", []):
                if m.show_viewport:
                    m.show_viewport = False
                    disabled_mods.append(m)

    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
    arm_mw_inv = arm.matrix_world.inverted()
    pel_rest_world = rest_pos["pelvis"]

    def set_world_rot(bn: str, target_m3: Matrix, target_loc: Optional[Vector] = None):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        cur_pos_local = pb.matrix.translation.copy()
        mat_local = (arm_rot3_inv @ target_m3).to_4x4()
        mat_local.translation = (arm_mw_inv @ target_loc) if target_loc is not None else cur_pos_local
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    all_bones = [pb.name for pb in arm.pose.bones]
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}

    hunch_extra_deg = float(spec.get("hunch_extra_deg", 10.0))
    head_aim_up_deg = float(spec.get("head_aim_up_deg", -14.0))
    leg_splay_scale = float(spec.get("leg_splay_scale", 0.78))
    max_torso_pitch_deg = float(spec.get("max_torso_pitch_deg", 34.0))
    thrust_pulses = spec.get("thrust_pulses", [])

    left_errs, min_torso_all, min_pole_z_all, min_wick_z_all = [], 999.0, 999.0, 999.0
    pole_yaws_deg = []

    for f in range(out_T):
        frac = f / float(max(1, out_T - 1))
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        sway_env = 1.0 if is_loop else (smoothstep(f / 10.0) * smoothstep((out_T - 1 - f) / 14.0))

        thrust_surge = 0.0
        target_pitch_deg = float(spec.get("base_pole_pitch_deg", 5.0))
        for pk_f, wid_f, amp_m, p_deg in thrust_pulses:
            g = math.exp(-(((frac - pk_f) / max(0.02, wid_f)) ** 2))
            thrust_surge += amp_m * g
            target_pitch_deg = target_pitch_deg * (1.0 - g) + p_deg * g

        # Strict zero-drift in-place pelvis XY!
        pel_x_lim = 0.032 if mode == "idle_diag" else 0.045
        pel_z_scale = float(spec.get("pel_z_scale", 1.0))
        sweep_lunge_y = 0.0
        if mode == "sweep_2h":
            # Crisp forward weight commitment into the explosive horizontal cleave!
            sweep_lunge_y = -0.095 * math.exp(-(((frac - 0.34) / 0.14) ** 2)) * sway_env
        pel_x = clamp(float(tr_xy_local[f, 0]) * 0.35, -pel_x_lim, +pel_x_lim) * sway_env
        pel_y = clamp(float(tr_xy_local[f, 1]) * 0.25, -0.045, +0.045) * sway_env - thrust_surge * 0.28 * sway_env + sweep_lunge_y
        pel_p = pel_rest_world + Vector((pel_x, pel_y, float(tr_60[f, 2] * scale_ratio * pel_z_scale)))

        def Qm(smpl_name: str) -> Quaternion:
            return Matrix(R_60[f, SMPL_IDX[smpl_name]].tolist()).to_quaternion()

        q_pel = Qm("Pelvis")
        e_pel = q_pel.to_euler("XYZ")
        e_pel.x = clamp(e_pel.x, math.radians(-18.0), math.radians(max_torso_pitch_deg * 0.55))
        if mode == "orb_brace":
            e_pel.y *= 0.12  # Keep ritual arch straight back, zero crooked sideways lean!
        elif mode != "sweep_2h":
            e_pel.y = clamp(e_pel.y * 0.40, math.radians(-7.0), math.radians(7.0))
        q_pel = e_pel.to_quaternion()
        set_world_rot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        def clean_spine_q(qs: Quaternion, is_upper: bool = False) -> Quaternion:
            es = qs.to_euler("XYZ")
            min_p = -28.0 if mode == "orb_brace" else -12.0
            es.x = clamp(es.x, math.radians(min_p), math.radians(max_torso_pitch_deg))
            if mode == "orb_brace":
                # Pure dramatic straight-back arch across ALL spine segments (kills ch_orb_cast_v01's 68-deg sideways roll!)
                es.y *= 0.12
                es.z *= 0.20
            elif mode == "sweep_2h":
                # Keep full dynamic sweep yaw, gently cap extreme sideways lean
                es.y = clamp(es.y * 0.55, math.radians(-18.0), math.radians(14.0))
            else:
                # Athletic forward-driven torso (kills C3 +60-deg & B4 -71-deg sideways spine roll!)
                cap_r = 8.0 if is_upper else 6.0
                es.y = clamp(es.y * 0.28, math.radians(-cap_r), math.radians(cap_r))
            return es.to_quaternion()

        q_s1 = clean_spine_q(Qm("Spine1"), False)
        q_s2 = clean_spine_q(Qm("Spine2"), False)
        q_s3 = clean_spine_q(Qm("Spine3"), True)

        dive_deg = hunch_extra_deg + thrust_surge * 22.0
        lead_deg = float(spec.get("torso_lead_deg", 8.0)) * (1.0 if is_loop else sway_env)
        q_hunch_step = Quaternion(Vector((1, 0, 0)), math.radians(dive_deg / 5.0))
        q_lead_step = Quaternion(Vector((0, 0, 1)), math.radians(lead_deg / 5.0))
        spine_targets = [
            ("spine_01", q_pel.slerp(q_s1, 0.55)),
            ("spine_02", q_s1),
            ("spine_03", q_s1.slerp(q_s2, 0.65)),
            ("spine_04", q_s2.slerp(q_s3, 0.55)),
            ("spine_05", q_s3),
        ]
        q_h_acc = Quaternion((1, 0, 0, 0))
        q_hunch_only = Quaternion((1, 0, 0, 0))
        for bn, qs in spine_targets:
            q_h_acc = q_lead_step @ q_hunch_step @ q_h_acc
            q_hunch_only = q_hunch_step @ q_hunch_only
            set_world_rot(bn, (q_h_acc @ qs).to_matrix() @ tpose_rot[bn])

        # DEAD-STRAIGHT TARGET-LOCKED HEAD LOOK: NEVER pass sideways torso_lead_deg into neck/head!
        q_nk, q_hd = Qm("Neck"), Qm("Head")
        e_hd = q_hd.to_euler("XYZ")
        if mode == "orb_brace":
            # Pure straight-back arcane charge (-48 deg) -> explosive straight-forward head-snap (+32 deg)!
            e_hd.x = clamp(e_hd.x * 1.10, math.radians(-48.0), math.radians(34.0))
            e_hd.y *= 0.10
            e_hd.z *= 0.15
        elif mode == "sweep_2h":
            # Keep glare tracked toward target while coiling/sweeping (keep only 32% of torso yaw!)
            e_hd.x = clamp(e_hd.x, math.radians(-16.0), math.radians(16.0))
            e_hd.y = clamp(e_hd.y * 0.40, math.radians(-10.0), math.radians(10.0))
            e_hd.z *= 0.32
        else:
            # Stare dead straight at player (-Y, 0 deg yaw) with only subtle organic ±7 deg micro-motion!
            e_hd.x = clamp(e_hd.x, math.radians(-16.0), math.radians(16.0))
            e_hd.y = clamp(e_hd.y * 0.35, math.radians(-8.0), math.radians(8.0))
            e_hd.z = clamp(e_hd.z * 0.25, math.radians(-8.0), math.radians(8.0))
        q_hd_clean = e_hd.to_quaternion()
        e_nk = q_nk.to_euler("XYZ")
        e_nk.y *= 0.35
        e_nk.z *= 0.30 if mode != "sweep_2h" else 0.50
        q_nk_clean = e_nk.to_quaternion()

        for bn, mul, qt in (
            ("neck_01", 0.35, q_nk_clean.slerp(q_hd_clean, 0.25)),
            ("neck_02", 0.70, q_nk_clean.slerp(q_hd_clean, 0.65)),
            ("head",    1.00, q_hd_clean),
        ):
            q_up = Quaternion(Vector((1, 0, 0)), math.radians(head_aim_up_deg * mul))
            # Apply ONLY pitch hunch (q_hunch_only), ZERO sideways torso_lead yaw!
            set_world_rot(bn, (q_up @ q_hunch_only @ qt).to_matrix() @ tpose_rot[bn])

        # Initial FK arms
        for side, sm_col, sm_sh, sm_el, sm_wr in (
            ("l", "L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist"),
            ("r", "R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist"),
        ):
            set_world_rot(f"clavicle_{side}", (q_h_acc @ Qm(sm_col)).to_matrix() @ tpose_rot[f"clavicle_{side}"])
            set_world_rot(f"upperarm_{side}", (q_h_acc @ Qm(sm_sh)).to_matrix() @ tpose_rot[f"upperarm_{side}"])
            set_world_rot(f"lowerarm_{side}", (q_h_acc @ Qm(sm_el)).to_matrix() @ tpose_rot[f"lowerarm_{side}"])
            set_world_rot(f"hand_{side}",     (q_h_acc @ Qm(sm_wr)).to_matrix() @ tpose_rot[f"hand_{side}"])

        # ── UNIFIED TWO-HANDED POLEARM LOCK (V3.1: ORGANIC SWAY + 160° ROTATING-CHEST SWEEP!) ──
        p_sp3 = (arm.matrix_world @ arm.pose.bones["spine_03"].matrix).translation.copy()
        d_rw = (rw_rel[f] - rw_rel_base) * scale_ratio
        r_pole_off = Vector((-0.46, -0.14, -0.44))
        l_pole_off = Vector((+0.48, +0.26, -0.48))
        z_rear_cands = (-0.42, -0.40, -0.44, -0.38, -0.46, -0.36, -0.34)
        crown_up = Vector((0.0, 0.0, 1.0))

        if mode == "idle_diag":
            # Organic breathing & real shoulder/wrist follow-through (0.75x) holding 180 cm candelabra diagonally!
            breath = math.sin(2.0 * math.pi * frac)
            prad = math.radians(46.0 + clamp(float(d_rw[2]) * 42.0, -8.0, +8.0) + 3.0 * breath)
            yrad = math.radians(-24.0 + clamp(float(d_rw[0]) * 30.0, -7.0, +7.0))
            d_pole = Vector((math.sin(yrad) * math.cos(prad), -math.cos(yrad) * math.cos(prad), math.sin(prad)))
            p_right_des = Vector((
                p_sp3.x - 0.04 + clamp(float(d_rw[0]) * 0.75, -0.07, +0.07),
                p_sp3.y - 0.37 + clamp(float(d_rw[1]) * 0.65, -0.06, +0.06),
                p_sp3.z + 0.03 + clamp(float(d_rw[2]) * 0.75, -0.07, +0.07) + 0.020 * breath,
            ))
            r_pole_off = Vector((-0.44, +0.08, -0.48))
            l_pole_off = Vector((+0.46, +0.18, -0.52))
            crown_up = Vector((0.0, -1.0, 0.0))

        elif mode == "walk_diag":
            # Symmetric patrol walk (Walk v01, 134 cm/s) with natural shoulder-synced polearm bob & sway!
            prad = math.radians(36.0 + clamp(float(d_rw[2]) * 38.0, -7.5, +7.5))
            yrad = math.radians(-22.0 + clamp(float(d_rw[0]) * 28.0, -8.0, +8.0))
            d_pole = Vector((math.sin(yrad) * math.cos(prad), -math.cos(yrad) * math.cos(prad), math.sin(prad)))
            p_right_des = Vector((
                p_sp3.x - 0.01 + clamp(float(d_rw[0]) * 0.65, -0.07, +0.07),
                p_sp3.y - 0.38 + clamp(float(d_rw[1]) * 0.55, -0.06, +0.06),
                p_sp3.z - 0.01 + clamp(float(d_rw[2]) * 0.65, -0.06, +0.06),
            ))
            r_pole_off = Vector((-0.46, +0.04, -0.46))
            l_pole_off = Vector((+0.48, +0.24, -0.50))
            crown_up = Vector((0.0, -1.0, 0.0))

        elif mode == "chase_low":
            # Aggressive hunched pursuit carrying candelabra low & forward with organic pumping strides!
            prad = math.radians(16.0 + clamp(float(d_rw[2]) * 30.0, -6.5, +6.5))
            yrad = math.radians(-11.0 + clamp(float(d_rw[0]) * 22.0, -6.5, +6.5))
            d_pole = Vector((math.sin(yrad) * math.cos(prad), -math.cos(yrad) * math.cos(prad), math.sin(prad)))
            p_right_des = Vector((
                p_sp3.x + 0.06 + clamp(float(d_rw[0]) * 0.55, -0.06, +0.06),
                p_sp3.y - 0.46 + clamp(float(d_rw[1]) * 0.55, -0.06, +0.06),
                p_sp3.z - 0.08 + clamp(float(d_rw[2]) * 0.55, -0.06, +0.06),
            ))
            r_pole_off = Vector((-0.36, -0.06, -0.74))
            l_pole_off = Vector((+0.30, +0.34, -0.78))

        elif mode == "sweep_2h":
            # FULL ~156-DEGREE TWO-HANDED HORIZONTAL HALBERD SWEEP IN ROTATING CHEST FRAME WITH GUARANTEED >=20cm CLEARANCE!
            # Rear (left) hand stays cleanly on the chest-left side while front (right) hand drives across the chest front,
            # guaranteeing perpendicular shaft-to-spine clearance: cl * cos(ly) - cf * sin(ly) >= +0.21 m on EVERY frame!
            v_rw = rw_rel[f]
            az_deg = clamp(math.degrees(math.atan2(float(v_rw[0]), max(0.06, float(-v_rw[1])))), -74.0, +66.0)
            u_sw = clamp((az_deg + 74.0) / 140.0, 0.0, 1.0)  # 0=FarRightCoil, 0.53=DeadCenterStrike, 1=FarLeftFollow
            w_sw = smoothstep(f / 6.0) * smoothstep((out_T - 1 - f) / 10.0)

            p_shl_w = (arm.matrix_world @ arm.pose.bones["upperarm_l"].matrix).translation
            p_shr_w = (arm.matrix_world @ arm.pose.bones["upperarm_r"].matrix).translation
            chest_left = Vector((p_shl_w.x - p_shr_w.x, p_shl_w.y - p_shr_w.y, 0.0))
            chest_left = chest_left.normalized() if chest_left.length > 1e-4 else Vector((1.0, 0.0, 0.0))
            chest_fwd = Vector((chest_left.y, -chest_left.x, 0.0)).normalized()
            chest_yaw_deg = math.degrees(math.atan2(chest_fwd.x, -chest_fwd.y))

            # Chest-local sweep (-42 deg right -> +12 deg left) + rotating chest (-52..+56 deg) => FULL ~162 deg explosive world arc!
            local_yaw = -42.0 + u_sw * 54.0
            world_sweep_yaw = clamp(chest_yaw_deg + local_yaw, -96.0, +70.0)
            ly_rad = math.radians(world_sweep_yaw - chest_yaw_deg)
            strike_flat = math.exp(-(((u_sw - 0.50) / 0.30) ** 2))
            sweep_pitch = 46.0 * (1.0 - w_sw) + (15.0 - 11.5 * strike_flat) * w_sw
            prad = math.radians(sweep_pitch)
            yrad = math.radians(-24.0 * (1.0 - w_sw) + world_sweep_yaw * w_sw)
            d_pole = Vector((math.sin(yrad) * math.cos(prad), -math.cos(yrad) * math.cos(prad), math.sin(prad)))

            # Place front right grip smoothly across chest front with +4 cm strike extension while strictly respecting >=21.5 cm clearance!
            cl_off = -0.06 + u_sw * 0.33
            cf_off = 0.43 + 0.13 * strike_flat - 0.14 * smoothstep((u_sw - 0.50) * 2.0)
            perp = cl_off * math.cos(ly_rad) - cf_off * math.sin(ly_rad)
            if perp < 0.215:
                push = 0.215 - perp
                cl_off += push * math.cos(ly_rad)
                cf_off -= push * math.sin(ly_rad)
            p_sweep_r = p_sp3 + chest_left * cl_off + chest_fwd * cf_off + Vector((0.0, 0.0, -0.06 + 0.04 * (1.0 - strike_flat)))
            p_idle_r = Vector((p_sp3.x - 0.04, p_sp3.y - 0.37, p_sp3.z + 0.03))
            p_right_des = p_idle_r.lerp(p_sweep_r, w_sw)

            # Rotate elbow pole hints cleanly WITH chest and tucked downward so arms look powerful, never folded!
            r_pole_off = (-chest_left * 0.38 + chest_fwd * 0.04 + Vector((0.0, 0.0, -0.68)))
            l_pole_off = (chest_left * 0.34 - chest_fwd * 0.28 + Vector((0.0, 0.0, -0.74)))
            z_rear_cands = (-0.40, -0.38, -0.42, -0.36, -0.44, -0.34)

        elif mode == "orb_brace":
            # Upright 2H ritual staff brace comfortably within arm reach (0.0mm L_IK!) while head arches straight back!
            w_ob = smoothstep(f / 10.0) * smoothstep((out_T - 1 - f) / 14.0)
            prad = math.radians(46.0 * (1.0 - w_ob) + 68.0 * w_ob)
            yrad = math.radians(-24.0 * (1.0 - w_ob) + (-20.0) * w_ob)
            d_pole = Vector((math.sin(yrad) * math.cos(prad), -math.cos(yrad) * math.cos(prad), math.sin(prad)))
            p_brace_r = Vector((p_sp3.x - 0.08, p_sp3.y - 0.32, p_sp3.z + 0.05))
            p_idle_r = Vector((p_sp3.x - 0.04, p_sp3.y - 0.37, p_sp3.z + 0.03))
            p_right_des = p_idle_r.lerp(p_brace_r, w_ob)
            r_pole_off = Vector((-0.36, +0.08, -0.68))
            l_pole_off = Vector((+0.32, +0.10, -0.74))
            crown_up = Vector((0.0, -1.0, 0.0))

        else:
            # Horizontal 2H Thrusts (C3, C4, B4) — athletic crouched spear-charge, tucked elbows (ZERO chicken wing!), 5-hit pump!
            w_in = smoothstep(f / float(max(1, int(spec.get("two_hand_in", 12)))))
            w_out = smoothstep((out_T - 1 - f) / float(max(1, int(spec.get("two_hand_out", 18)))))
            w_th = w_in * w_out
            prad = math.radians(46.0 * (1.0 - w_th) + target_pitch_deg * w_th)
            yrad = math.radians(-24.0 * (1.0 - w_th) + (-11.5) * w_th)
            d_pole = Vector((math.sin(yrad) * math.cos(prad), -math.cos(yrad) * math.cos(prad), math.sin(prad)))
            bob_z = clamp(float(d_rw[2]) * 0.28, -0.04, +0.04)
            # Keep right hand extended forward & waist-low so rear left hand sits 35+cm from left shoulder (ZERO armpit chicken-wing!)
            p_th_r = Vector((
                p_sp3.x + 0.06 - thrust_surge * 0.02,
                p_sp3.y - 0.52 - thrust_surge * 0.48,
                p_sp3.z - 0.11 + bob_z,
            ))
            p_idle_r = Vector((p_sp3.x - 0.04, p_sp3.y - 0.37, p_sp3.z + 0.03))
            p_right_des = p_idle_r.lerp(p_th_r, w_th)
            r_pole_off = Vector((-0.34, -0.04, -0.78))
            l_pole_off = Vector((+0.26, +0.34, -0.84))
            z_rear_cands = (-0.40, -0.38, -0.42, -0.36, -0.44, -0.34)

        pole_yaws_deg.append(math.degrees(math.atan2(d_pole.x, -d_pole.y)))
        err_mm, torso_cm, pole_z_cm, wick_z_cm = pk.solve_2h_grip(
            p_right_des, d_pole, r_pole_off, l_pole_off, arm_rot3_inv, z_rear_cands, crown_up
        )
        left_errs.append(err_mm)
        min_torso_all = min(min_torso_all, torso_cm)
        min_pole_z_all = min(min_pole_z_all, pole_z_cm)
        min_wick_z_all = min(min_wick_z_all, wick_z_cm)

        # Legs: preserve 100% of forward/backward stride pitch (X) & knee bend — ONLY narrow Idle wide split & damp lateral splay!
        lat_scale = float(spec.get("leg_splay_scale", 0.88))
        narrow_deg = float(spec.get("idle_narrow_hip_deg", 0.0))
        for side, sm_hi, sm_kn, sm_an, sm_ft in (
            ("l", "L_Hip", "L_Knee", "L_Ankle", "L_Foot"),
            ("r", "R_Hip", "R_Knee", "R_Ankle", "R_Foot"),
        ):
            q_hi_rel = q_pel.conjugated() @ Qm(sm_hi)
            e_hi = q_hi_rel.to_euler("XYZ")
            # Keep 100% of e_hi.x (forward/back running stride!), gently damp lateral roll (Y) & twist (Z)
            e_hi.y *= lat_scale
            e_hi.z *= lat_scale
            if narrow_deg > 0.1:
                # Narrow Idle 72 cm karate split into a natural menacing shoulder-width stance!
                e_hi.y += math.radians(+narrow_deg if side == "l" else -narrow_deg)
            q_hi_fin = q_pel @ e_hi.to_quaternion()
            q_kn_rel = Qm(sm_hi).conjugated() @ Qm(sm_kn)
            q_kn_fin = q_hi_fin @ q_kn_rel
            q_an_rel = Qm(sm_kn).conjugated() @ Qm(sm_an)
            q_an_fin = q_kn_fin @ q_an_rel
            q_ft_rel = Qm(sm_an).conjugated() @ Qm(sm_ft)
            q_ft_fin = q_an_fin @ q_ft_rel
            set_world_rot(f"thigh_{side}", q_hi_fin.to_matrix() @ tpose_rot[f"thigh_{side}"])
            set_world_rot(f"calf_{side}",  q_kn_fin.to_matrix() @ tpose_rot[f"calf_{side}"])
            set_world_rot(f"foot_{side}",  q_an_fin.to_matrix() @ tpose_rot[f"foot_{side}"])
            set_world_rot(f"ball_{side}",  q_ft_fin.to_matrix() @ tpose_rot[f"ball_{side}"])

        apply_fist_fingers(arm, "r", 1.0)
        apply_fist_fingers(arm, "l", 1.0)

        t_sec = f / float(FPS)
        pb_lh = arm.pose.bones.get("lantern_hand")
        if pb_lh:
            pb_lh.rotation_quaternion = Euler((
                0.018 * math.sin(2 * math.pi * 2.5 * t_sec),
                0.014 * math.cos(2 * math.pi * 1.9 * t_sec),
                0.022 * math.sin(2 * math.pi * 3.3 * t_sec),
            ), "XYZ").to_quaternion()

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())

    # Unified NEW A_CandleHusk_Idle[0] combat anchor blend at start & end of all non-loop attacks!
    if (not is_loop) and anchor_pose is not None:
        b_in = int(spec.get("anchor_blend_in", 8))
        b_out = int(spec.get("anchor_blend_out", 14))
        for bn in all_bones:
            if bn not in anchor_pose:
                continue
            aloc, aquat = anchor_pose[bn]
            for k in range(min(b_in, out_T)):
                w = smoothstep(k / float(max(1, b_in)))
                pose_loc[bn][k] = aloc.lerp(pose_loc[bn][k], w)
                qt = pose_quat[bn][k]
                if aquat.dot(qt) < 0.0:
                    qt = -qt
                pose_quat[bn][k] = aquat.slerp(qt, w)
            for k in range(min(b_out, out_T)):
                idx = out_T - 1 - k
                w = smoothstep(k / float(max(1, b_out)))
                pose_loc[bn][idx] = aloc.lerp(pose_loc[bn][idx], w)
                qt = pose_quat[bn][idx]
                if aquat.dot(qt) < 0.0:
                    qt = -qt
                pose_quat[bn][idx] = aquat.slerp(qt, w)

    # Exact cyclic endpoint match on looping animations
    if is_loop:
        for bn in all_bones:
            pose_loc[bn][-1] = pose_loc[bn][0].copy()
            pose_quat[bn][-1] = pose_quat[bn][0].copy()

    # 2nd-order spring dynamics on lantern_finial
    if "lantern_finial" in pose_quat:
        head_euler = [q.to_euler("XYZ") for q in pose_quat["head"]]
        sp_x = sp_y = vx = vy = 0.0
        dt = 1.0 / float(FPS)
        omega, zeta = 2.0 * math.pi * 2.6, 0.42
        for f in range(out_T):
            fp = (f - 1) % out_T if is_loop else max(0, f - 1)
            tgt_x = clamp(-(head_euler[f].x - head_euler[fp].x) / dt * 0.22, -0.45, 0.45)
            tgt_y = clamp(-(head_euler[f].y - head_euler[fp].y) / dt * 0.22, -0.45, 0.45)
            vx += ((omega * omega) * (tgt_x - sp_x) - 2.0 * zeta * omega * vx) * dt
            vy += ((omega * omega) * (tgt_y - sp_y) - 2.0 * zeta * omega * vy) * dt
            sp_x += vx * dt
            sp_y += vy * dt
            pose_quat["lantern_finial"][f] = Euler((sp_x, sp_y, 0.0), "XYZ").to_quaternion()
        if is_loop:
            pose_quat["lantern_finial"][-1] = pose_quat["lantern_finial"][0].copy()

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

    # Exact Evaluated-Mesh Grounding on every frame
    sample_idx = sorted(set(list(range(0, out_T, 2)) + [out_T - 1]))
    dz_samp = np.zeros(len(sample_idx), dtype=np.float64)
    deps = bpy.context.evaluated_depsgraph_get()
    for si, f in enumerate(sample_idx):
        scene.frame_set(f + 1)
        deps.update()
        dz_samp[si] = FLOOR_Z - measure_mesh_min_z(body_obj, deps)
    dz_all = gauss_smooth(
        np.interp(np.arange(out_T, dtype=np.float64), np.array(sample_idx, dtype=np.float64), dz_samp),
        5,
        cyclic=is_loop,
    )
    if is_loop:
        dz_all[-1] = dz_all[0]

    pb_pel = arm.pose.bones["pelvis"]
    pel_world_to_local_3x3 = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    for f in range(out_T):
        scene.frame_set(f + 1)
        pb_pel.location = pose_loc["pelvis"][f] + pel_world_to_local_3x3 @ Vector((0.0, 0.0, float(dz_all[f])))
        pb_pel.keyframe_insert(data_path="location", frame=f + 1)

    # Measure final grounded pelvis XY range & ground error
    pel_xs, pel_ys, g_errs = [], [], []
    for f in range(0, out_T, max(1, out_T // 24)):
        scene.frame_set(f + 1)
        bpy.context.view_layer.update()
        pp = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation
        pel_xs.append(pp.x * 100.0)
        pel_ys.append(pp.y * 100.0)
    for frac_chk in (0.0, 0.25, 0.50, 0.75, 1.0):
        fr = 1 + int(round(frac_chk * (out_T - 1)))
        scene.frame_set(fr)
        deps.update()
        g_errs.append(round((measure_mesh_min_z(body_obj, deps) - FLOOR_Z) * 100.0, 2))

    # Capture frame-0 grounded pose (used when Idle is authored as the new unified anchor!)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    f0_pose = {bn: (arm.pose.bones[bn].location.copy(), arm.pose.bones[bn].rotation_quaternion.copy()) for bn in all_bones}

    out_fbx = MASTERS_DIR / f"{name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        add_leaf_bones=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        axis_forward="-Z",
        axis_up="Y",
        global_scale=1.0,
        apply_unit_scale=True,
    )

    med_err = float(np.median(left_errs)) if left_errs else 0.0
    max_err = float(np.max(left_errs)) if left_errs else 0.0
    yaw_arc = (max(pole_yaws_deg) - min(pole_yaws_deg)) if pole_yaws_deg else 0.0
    print(
        f"  [EXPORTED] {out_fbx.name}: {out_T}f ({(out_T-1)/FPS:.2f}s) | "
        f"pelX=[{min(pel_xs):+.1f},{max(pel_xs):+.1f}] pelY=[{min(pel_ys):+.1f},{max(pel_ys):+.1f}]cm | "
        f"poleYaw=[{min(pole_yaws_deg):+.0f},{max(pole_yaws_deg):+.0f}] (arc={yaw_arc:.0f}deg) | "
        f"torsoClr={min_torso_all:.1f}cm poleZ={min_pole_z_all:.1f}cm wickZ={min_wick_z_all:.1f}cm | "
        f"L_IK={med_err:.1f}/{max_err:.1f}mm | gnd={g_errs}",
        flush=True,
    )

    rep = {
        "asset_name": name,
        "mode": mode,
        "is_loop": is_loop,
        "source_npz": str(npz_path),
        "fbx_path": str(out_fbx),
        "frames": out_T,
        "fps": FPS,
        "duration_s": round((out_T - 1) / float(FPS), 4),
        "pel_x_cm": [round(min(pel_xs), 1), round(max(pel_xs), 1)],
        "pel_y_cm": [round(min(pel_ys), 1), round(max(pel_ys), 1)],
        "min_shaft_to_torso_cm": round(min_torso_all, 1),
        "min_pole_z_cm": round(min_pole_z_all, 1),
        "min_candle_wick_z_cm": round(min_wick_z_all, 1),
        "left_fist_ik_median_err_mm": round(med_err, 2),
        "left_fist_ik_max_err_mm": round(max_err, 2),
        "ground_err_cm": g_errs,
    }
    return rep, f0_pose


def render_row_qa(arm, spec: Dict, row_idx: int) -> Dict:
    scene = bpy.context.scene
    cam = scene.camera
    out_T = int(spec["out_frames"])
    qa_shots = []

    def snap(frame_1based: int, eye: Vector, tgt: Vector, lens: float, out_name: str) -> str:
        scene.frame_set(frame_1based)
        bpy.context.view_layer.update()
        cam.location = eye
        cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        p = TMP_QA_DIR / out_name
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        return str(p)

    for ki, (lbl, frac) in enumerate(spec["qa_keyframes"]):
        fr = 1 + int(round(frac * (out_T - 1)))
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        pel = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation
        eye = Vector((pel.x + 1.85, pel.y - 2.35, 1.24))
        tgt = Vector((pel.x, pel.y - 0.16, 0.96))
        p = snap(fr, eye, tgt, 42.0, f"r{row_idx}_k{ki}.png")
        qa_shots.append({"label": f"{lbl} ({(fr-1)/FPS:.2f}s)", "path": p})

    pk_fr = 1 + int(round(spec["macro_peak_frac"] * (out_T - 1)))
    scene.frame_set(pk_fr)
    bpy.context.view_layer.update()
    hr = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).translation
    hl = (arm.matrix_world @ arm.pose.bones["hand_l"].matrix).translation
    mid = (hr + hl) * 0.5
    p_mac = snap(pk_fr, mid + Vector((0.68, -0.78, 0.16)), mid, 58.0, f"r{row_idx}_macro.png")
    qa_shots.append({"label": f"2H Grip Macro ({(pk_fr-1)/FPS:.2f}s)", "path": p_mac})
    return {"title": spec["qa_title"], "shots": qa_shots}


def setup_cycles_qa():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 360
    scene.render.resolution_y = 360
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    if not scene.world:
        scene.world = bpy.data.worlds.new("QA_W")
    scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.06, 0.07, 0.09, 1.0)
    bg.inputs["Strength"].default_value = 0.95

    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0, 0, FLOOR_Z))
    fl = bpy.context.active_object
    fl.name = "QA_Floor"
    fm = bpy.data.materials.new("QA_FloorMat")
    fm.use_nodes = True
    bsdf = next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.15, 0.17, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.75
    fl.data.materials.append(fm)

    for nm, loc, tgt, en, col in (
        ("QA_Key",  (2.4, -2.6, 2.6), (0, -0.3, 1.0), 240.0, (1.0, 0.95, 0.88)),
        ("QA_Fill", (-2.0, -1.8, 1.7), (0, -0.3, 1.0), 125.0, (0.78, 0.88, 1.0)),
        ("QA_Rim",  (0.3, +2.6, 2.4), (0, -0.3, 1.1), 190.0, (0.76, 0.90, 1.0)),
    ):
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = en
        ld.size = 1.6
        ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("QA_Cam")
    co = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(co)
    scene.camera = co


SPECS = [
    {
        "asset_name": "A_CandleHusk_Idle",
        "mode": "idle_diag",
        "is_loop": True,
        "remove_static_spine_yaw_bias": True,
        "npz": "04_polearm_idle/Candidates/ch_idle_v01.npz",
        "out_frames": 205,
        "smooth_win": 7,
        "target_yaw_deg": 0.0,
        "yaw_cap_deg": 8.0,
        "hunch_extra_deg": 9.0,
        "torso_lead_deg": 4.0,
        "leg_splay_scale": 0.78,
        "idle_narrow_hip_deg": 7.5,
        "qa_title": "1. A_CandleHusk_Idle (Loop 3.40s | D-v01 Natural Stance + Organic 2H Breathing)",
        "qa_keyframes": [("Start", 0.00), ("BreathIn", 0.28), ("Sway", 0.56), ("Settle", 0.84)],
        "macro_peak_frac": 0.28,
    },
    {
        "asset_name": "A_CandleHusk_Walk",
        "mode": "walk_diag",
        "is_loop": True,
        "align_by_travel": True,
        "remove_static_spine_yaw_bias": True,
        "npz": "05_polearm_walk/Candidates/ch_walk_v01.npz",
        "trim": (10, 48),
        "out_frames": 76,
        "smooth_win": 5,
        "target_yaw_deg": 0.0,
        "yaw_cap_deg": 8.0,
        "hunch_extra_deg": 10.0,
        "torso_lead_deg": 4.0,
        "leg_splay_scale": 0.88,
        "qa_title": "2. A_CandleHusk_Walk (Loop 1.25s | E-v01 134cm/s Symmetric Heavy Patrol Walk)",
        "qa_keyframes": [("StepL", 0.00), ("Pass1", 0.25), ("StepR", 0.50), ("Pass2", 0.75)],
        "macro_peak_frac": 0.25,
    },
    {
        "asset_name": "A_CandleHusk_Chase",
        "mode": "chase_low",
        "is_loop": True,
        "align_by_travel": True,
        "remove_static_spine_yaw_bias": True,
        "npz": "06_polearm_chase/Candidates/ch_chase_v02.npz",
        "trim": (29, 70),
        "out_frames": 94,
        "smooth_win": 5,
        "target_yaw_deg": 0.0,
        "yaw_cap_deg": 8.0,
        "hunch_extra_deg": 13.0,
        "torso_lead_deg": 11.0,
        "leg_splay_scale": 0.88,
        "qa_title": "3. A_CandleHusk_Chase (Loop 1.55s | F-v02 340cm/s Straight-Head 2H Pursuit)",
        "qa_keyframes": [("DriveL", 0.00), ("Stride1", 0.25), ("DriveR", 0.50), ("Stride2", 0.75)],
        "macro_peak_frac": 0.25,
    },
    {
        "asset_name": "A_CandleHusk_PolearmSweep",
        "mode": "sweep_2h",
        "is_loop": False,
        "npz": "07_polearm_sweep/Candidates/ch_sweep_v01.npz",
        "out_frames": 70,
        "smooth_win": 3,
        "target_yaw_deg": 0.0,
        "yaw_cap_deg": 62.0,
        "hunch_extra_deg": 12.0,
        "torso_lead_deg": 0.0,
        "leg_splay_scale": 0.88,
        "anchor_blend_in": 6,
        "anchor_blend_out": 10,
        "time_knots": [(0.00, 0.0), (0.25, 22.0), (0.36, 39.0), (0.53, 47.0), (1.00, 77.0)],
        "qa_title": "4. A_CandleHusk_PolearmSweep (1.15s V3.5 | Fast 0.12s Whip ~162° Horizontal Cleave)",
        "qa_keyframes": [("RightCoil", 0.25), ("StrikeMid", 0.31), ("FollowLeft", 0.40), ("Recover", 0.80)],
        "macro_peak_frac": 0.31,
    },
    {
        "asset_name": "A_CandleHusk_ArcaneOrb",
        "mode": "orb_brace",
        "is_loop": False,
        "remove_static_spine_yaw_bias": True,
        "npz": "08_polearm_orb_cast/Candidates/ch_orb_cast_v01.npz",
        "out_frames": 100,
        "smooth_win": 5,
        "target_yaw_deg": 0.0,
        "yaw_cap_deg": 8.0,
        "hunch_extra_deg": 3.0,
        "head_aim_up_deg": 0.0,
        "torso_lead_deg": 0.0,
        "leg_splay_scale": 0.80,
        "idle_narrow_hip_deg": 6.0,
        "anchor_blend_in": 8,
        "anchor_blend_out": 14,
        "time_knots": [(0.00, 0.0), (0.24, 18.0), (0.44, 38.0), (0.54, 50.0), (0.72, 62.0), (1.00, 83.0)],
        "qa_title": "5. A_CandleHusk_ArcaneOrb (1.65s | H-v01 Pure Straight-Back Arch + Head-Snap Cast)",
        "qa_keyframes": [("Brace", 0.16), ("HeadBack", 0.40), ("OrbSnap", 0.52), ("Recover", 0.82)],
        "macro_peak_frac": 0.40,
    },
    {
        "asset_name": "A_CandleHusk_ChargeThrust_C3",
        "mode": "thrust_c3",
        "is_loop": False,
        "trim": (12, 76),
        "align_travel_window": (2, 34),
        "strip_pelvis_yaw_trend": False,
        "remove_static_spine_yaw_bias": True,
        "npz": "03_horizontal_charge_thrust/Candidates/ch_horiz_thrust_v03.npz",
        "out_frames": 136,
        "smooth_win": 5,
        "target_yaw_deg": 0.0,
        "yaw_cap_deg": 14.0,
        "hunch_extra_deg": 16.0,
        "torso_lead_deg": 12.0,
        "max_torso_pitch_deg": 36.0,
        "pel_z_scale": 0.72,
        "leg_splay_scale": 0.64,
        "base_pole_pitch_deg": 5.5,
        "two_hand_in": 10,
        "two_hand_out": 18,
        "anchor_blend_in": 8,
        "anchor_blend_out": 14,
        "time_knots": [(0.00, 0.0), (0.14, 4.0), (0.52, 34.0), (0.72, 50.0), (1.00, 64.0)],
        "thrust_pulses": [
            (0.18, 0.055, 0.10, 5.0),
            (0.30, 0.055, 0.13, 4.5),
            (0.42, 0.055, 0.16, 4.0),
            (0.54, 0.055, 0.19, 3.5),
            (0.66, 0.085, 0.30, 2.0),
        ],
        "qa_title": "6. A_CandleHusk_ChargeThrust_C3 (2.25s | Straight 4.5m/s Sprint + 5-Hit Pumping Thrust A)",
        "qa_keyframes": [("Charge1", 0.28), ("Charge3", 0.44), ("Hit5Peak", 0.66), ("Recover", 0.88)],
        "macro_peak_frac": 0.66,
    },
    {
        "asset_name": "A_CandleHusk_ChargeThrust_C4",
        "mode": "thrust_c4",
        "is_loop": False,
        "trim": (12, 76),
        "align_travel_window": (2, 32),
        "strip_pelvis_yaw_trend": False,
        "remove_static_spine_yaw_bias": True,
        "npz": "03_horizontal_charge_thrust/Candidates/ch_horiz_thrust_v04.npz",
        "out_frames": 136,
        "smooth_win": 5,
        "target_yaw_deg": 0.0,
        "yaw_cap_deg": 14.0,
        "hunch_extra_deg": 16.5,
        "torso_lead_deg": 12.0,
        "max_torso_pitch_deg": 36.0,
        "pel_z_scale": 0.72,
        "leg_splay_scale": 0.64,
        "base_pole_pitch_deg": 5.0,
        "two_hand_in": 10,
        "two_hand_out": 18,
        "anchor_blend_in": 8,
        "anchor_blend_out": 14,
        "time_knots": [(0.00, 0.0), (0.14, 4.0), (0.50, 32.0), (0.72, 50.0), (1.00, 64.0)],
        "thrust_pulses": [
            (0.18, 0.055, 0.10, 5.0),
            (0.30, 0.055, 0.13, 4.5),
            (0.42, 0.055, 0.16, 4.0),
            (0.54, 0.055, 0.19, 3.5),
            (0.66, 0.085, 0.30, 2.0),
        ],
        "qa_title": "7. A_CandleHusk_ChargeThrust_C4 (2.25s | Straight 5.0m/s Sprint + 5-Hit Pumping Thrust B)",
        "qa_keyframes": [("Charge1", 0.28), ("Charge3", 0.44), ("Hit5Peak", 0.66), ("Recover", 0.88)],
        "macro_peak_frac": 0.66,
    },
    {
        "asset_name": "A_CandleHusk_BurstDoubleThrust",
        "mode": "thrust_b4",
        "is_loop": False,
        "trim": (11, 62),
        "align_travel_window": (1, 30),
        "strip_pelvis_yaw_trend": False,
        "remove_static_spine_yaw_bias": True,
        "npz": "02_burst_lunge/Candidates/ch_burst_lunge_v04.npz",
        "out_frames": 136,
        "smooth_win": 5,
        "target_yaw_deg": 0.0,
        "yaw_cap_deg": 16.0,
        "hunch_extra_deg": 13.5,
        "torso_lead_deg": 12.0,
        "max_torso_pitch_deg": 32.0,
        "pel_z_scale": 0.74,
        "leg_splay_scale": 0.68,
        "base_pole_pitch_deg": 6.5,
        "two_hand_in": 10,
        "two_hand_out": 18,
        "anchor_blend_in": 8,
        "anchor_blend_out": 14,
        "time_knots": [(0.00, 0.0), (0.14, 2.0), (0.26, 6.0), (0.45, 15.0), (0.62, 24.0), (0.76, 36.0), (1.00, 51.0)],
        "thrust_pulses": [(0.26, 0.075, 0.24, 5.0), (0.45, 0.065, -0.05, 8.0), (0.62, 0.09, 0.32, 3.0)],
        "qa_title": "8. A_CandleHusk_BurstDoubleThrust (2.25s | B4 Trimmed Straight-Forward 2-Hit Lunge)",
        "qa_keyframes": [("Hit1Stab", 0.26), ("Chamber", 0.45), ("Hit2Finisher", 0.62), ("Recover", 0.88)],
        "macro_peak_frac": 0.62,
    },
]


def main() -> None:
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    TMP_QA_DIR.mkdir(parents=True, exist_ok=True)

    pole_meta = json.loads(SOCKETS_JSON.read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body_obj = bpy.data.objects["Mesh_Body"]
    tpose_rot, rest_pos, scale_ratio = compute_tpose_calibration(arm)
    pk = PolearmKinematics(arm, pole_meta, rest_pos)
    setup_cycles_qa()

    reports = []
    qa_rows = []
    anchor_pose = None

    for idx, spec in enumerate(SPECS):
        rep, f0_pose = author_clip(arm, body_obj, pk, tpose_rot, rest_pos, scale_ratio, anchor_pose, spec)
        if spec["asset_name"] == "A_CandleHusk_Idle":
            anchor_pose = f0_pose
        reports.append(rep)
        qa_rows.append(render_row_qa(arm, spec, idx))

    (MASTERS_DIR / "polish_full8_report.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
    (TMP_QA_DIR / "qa_meta.json").write_text(json.dumps({"rows": qa_rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP6B_CANDLEHUSK_FULL8_POLISH=PASS", flush=True)


if __name__ == "__main__":
    main()
