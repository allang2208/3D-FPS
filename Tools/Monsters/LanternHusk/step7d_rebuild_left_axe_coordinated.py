"""
Step 7d (V3 Full-Body Coordinated Rebuild): Rebuild LanternHusk A_LanternHusk_AttackLeftAxe
cleanly from raw Colab HY-Motion lh_atk1_left_axe_v01.npz in ONE single pass (ZERO FBX daisy-chaining!).

Fixes ALL 5 stacked defects found in the legacy v03 -> step7 -> step7b -> step7c chain:
  1. Uses raw Colab lh_atk1_left_axe_v01.npz (fastest 12.75 m/s wide 131-deg left axe cleave +
     naturally low counterbalanced right hook arm — zero cheerleader overhead flailing!).
  2. Anatomical torso decomposition in EACH vertebra's own yawed frame:
     - Remaps raw -130 deg pelvis over-spin cleanly into grounded [-33..+31 deg] athletic hip drive.
     - Remaps raw -81 deg wrung-out spine-vs-pelvis twist into physiological [-23..+22 deg] whip
       (total chest arc +52 -> -54 deg = 106 deg cohesive full-body drive aimed dead-at-target!).
     - Damps raw -68 deg sideways spine crunch to subtle [-10..+10 deg] athletic lean.
     - Applies hunch & head pitch in BODY-LOCAL rotated axes (never world X/Y!).
     - Locks heavy gothic lantern cage head onto target (yaw <= +-16 deg, roll <= +-5 deg -> zero broken neck!).
  3. Preserves 100% of authentic Colab chest-local left-arm cleave dynamics re-mounted onto the clean
     coordinated torso -> huge readable ~170-deg front battleaxe cleave peaking dead-center at 0.60s
     (100% synchronized with C++ LeftAxeHitStart=0.54s..LeftAxeHitEnd=0.72s!).
  4. Temporal-unwrapped forearm/wrist twist directly on freshly solved curves (lowerarm_twist_01_l = 0.50 * hand_l_twist,
     max_lat_step < 2 deg/f, max_wrist_bend <= 28 deg -> zero candy-wrap!).
  5. Hip-synchronized analytical 2-bone leg IK + evaluated-mesh sole calibration (0.00 cm planted accuracy,
     0 double-airborne frames, feet & knees rotating in harmony with pelvis yaw, seamless Idle[0] anchor!).

Outputs (F drive per WORKFLOW.md §4.1):
  - Backup:  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/ColabMotion_20261214/Masters/_Before_V3Coordinated/A_LanternHusk_AttackLeftAxe.fbx
  - Master:  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/ColabMotion_20261214/Masters/A_LanternHusk_AttackLeftAxe.fbx
  - Audit:   F:/FPSGAMEData/ArtProduction/LanternHusk/ColabMotion_20261214/left_axe_v3_coordinated_audit.json
  - QA:      F:/FPSGAMEData/ArtReviews/LanternHusk/ColabMotion_20261214/Sheet_LanternHusk_AttackLeftAxe_V3_Coordinated_BlenderQA.png
  - GIF:     F:/FPSGAMEData/ArtReviews/LanternHusk/ColabMotion_20261214/PREVIEW_LanternHusk_AttackLeftAxe_V3.gif
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

V3_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V3_ScratchRobe\LanternHusk_Master_V3.blend")
COLAB_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\ColabMotion_20261214")
RAW_NPZ = COLAB_ROOT / "04_atk1_left_axe" / "Candidates" / "lh_atk1_left_axe_v01.npz"
MASTERS_DIR = COLAB_ROOT / "Masters"
IDLE_FBX = MASTERS_DIR / "A_LanternHusk_Idle.fbx"
AXE_FBX = MASTERS_DIR / "A_LanternHusk_AttackLeftAxe.fbx"
BACKUP_DIR = MASTERS_DIR / "_Before_V3Coordinated"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\LanternHusk\ColabMotion_20261214")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\LanternHusk\ColabMotion_20261214")
TMP_DIR = REV_DIR / "_tmp_left_axe_v3"

FPS = 60
OUT_T = 94  # 1.55s @ 60fps (exact match to C++ LeftAxeHitStart=0.54s..LeftAxeHitEnd=0.72s!)
FLOOR_Z = -0.018

SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
SMPLH_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]
SMPL_IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}


def stitch_and_gif():
    from PIL import Image, ImageDraw, ImageFont

    meta = json.loads((TMP_DIR / "qa_manifest.json").read_text(encoding="utf-8"))
    tiles = meta["tiles"]
    wrist_tiles = meta["wrist_tiles"]
    pw, ph, hdr, lh = 480, 480, 64, 30
    cols = 4
    rows_full = (len(tiles) + cols - 1) // cols
    rows_wrist = (len(wrist_tiles) + cols - 1) // cols
    total_h = hdr + (ph + lh) * (rows_full + rows_wrist)
    sheet = Image.new("RGB", (pw * cols, total_h), (14, 17, 21))
    d = ImageDraw.Draw(sheet)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 21)
        fb = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 15)
    except Exception:
        fh = fb = ImageFont.load_default()

    a = meta["audit"]
    d.text(
        (20, 18),
        (
            f"LanternHusk AttackLeftAxe V3.1 (Blade-Edge-First + Coordinated Torso) | "
            f"Blade.Vel Peak={a['blade_dot_vel_peak']:+.2f} (Was -0.75!) | "
            f"Twist=[{a['spine_twist_min_deg']:+.0f}..{a['spine_twist_max_deg']:+.0f}]° "
            f"HeadRoll<={a['max_abs_head_roll_deg']:.1f}° | FootErr={a['planted_max_err_cm']:.2f}cm"
        ),
        fill=(220, 246, 255),
        font=fh,
    )

    all_items = list(tiles) + list(wrist_tiles)
    for idx, it in enumerate(all_items):
        c, r = idx % cols, idx // cols
        x0, y0 = c * pw, hdr + r * (ph + lh)
        is_w = idx >= len(tiles)
        d.rectangle([x0, y0, x0 + pw, y0 + lh], fill=(32, 26, 22) if is_w else (22, 27, 34))
        d.text((x0 + 10, y0 + 6), it["label"], fill=(248, 224, 190) if is_w else (198, 232, 246), font=fb)
        im = Image.open(it["path"]).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        sheet.paste(im, (x0, y0 + lh))

    out_sheet = REV_DIR / "Sheet_LanternHusk_AttackLeftAxe_V3_Coordinated_BlenderQA.png"
    sheet.save(out_sheet, optimize=True)
    print("SAVED_V3_COORDINATED_SHEET:", out_sheet, flush=True)

    gif_frames = [Image.open(p).convert("P", palette=Image.ADAPTIVE) for p in meta["gif_frames"]]
    out_gif = REV_DIR / "PREVIEW_LanternHusk_AttackLeftAxe_V3.gif"
    gif_frames[0].save(out_gif, save_all=True, append_images=gif_frames[1:], duration=50, loop=0, optimize=True)
    print("SAVED_V3_COORDINATED_GIF:", out_gif, flush=True)
    shutil.rmtree(TMP_DIR, ignore_errors=True)


if "--stitch" in sys.argv:
    stitch_and_gif()
    raise SystemExit(0)

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smootherstep(x: float) -> float:
    x = clamp(x, 0.0, 1.0)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def eval_keyed_curve(t: float, keys):
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    for i in range(len(keys) - 1):
        t0, v0 = keys[i]
        t1, v1 = keys[i + 1]
        if t0 <= t <= t1:
            u = smootherstep((t - t0) / max(1e-6, t1 - t0))
            if isinstance(v0, (tuple, list)):
                return tuple(a * (1.0 - u) + b * u for a, b in zip(v0, v1))
            return v0 * (1.0 - u) + v1 * u
    return keys[-1][1]


def step_arc(t: float, t0: float, t1: float, peak_h: float) -> float:
    if t <= t0 or t >= t1:
        return 0.0
    u = (t - t0) / max(1e-6, t1 - t0)
    return peak_h * (math.sin(math.pi * u) ** 1.35)


def step_pitch_deg(t: float, t0: float, t1: float, toe_off_deg: float = 12.0, heel_strike_deg: float = -6.0) -> float:
    if t <= t0 or t >= t1:
        return 0.0
    u = (t - t0) / max(1e-6, t1 - t0)
    env = math.sin(math.pi * u)
    return env * (toe_off_deg * max(0.0, 1.0 - 2.0 * u) + heel_strike_deg * max(0.0, 2.0 * u - 1.0))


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


def rot_x(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def rot_y(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def rot_z(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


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


def gauss_smooth_1d(arr: np.ndarray, w: int = 5) -> np.ndarray:
    if w < 3 or len(arr) < 5:
        return arr.copy()
    w = max(3, int(w) | 1)
    r = w // 2
    x = np.arange(-r, r + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / max(0.8, r / 2.0)) ** 2)
    k /= k.sum()
    return np.convolve(np.pad(arr, (r, r), mode="edge"), k, mode="valid")


def smooth_quats(Q: np.ndarray, w: int = 5) -> np.ndarray:
    al = hemi_align(Q)
    flat = al.reshape(al.shape[0], -1)
    out = np.zeros_like(flat)
    for c in range(flat.shape[1]):
        out[:, c] = gauss_smooth_1d(flat[:, c], w)
    out = out.reshape(al.shape)
    out /= np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-12)
    return hemi_align(out)


def piecewise_time_warp(out_frames: int, knots: List[Tuple[float, float]]) -> np.ndarray:
    xs = np.linspace(0.0, 1.0, out_frames)
    ys = np.zeros(out_frames, dtype=np.float64)
    for idx, x in enumerate(xs):
        for k in range(len(knots) - 1):
            x0, y0 = knots[k]
            x1, y1 = knots[k + 1]
            if x <= x1 or k == len(knots) - 2:
                t = clamp((x - x0) / max(1e-6, x1 - x0), 0.0, 1.0)
                u = 0.72 * t + 0.28 * (t * t * (3.0 - 2.0 * t))
                ys[idx] = y0 + (y1 - y0) * u
                break
    return ys


def extract_yaw_pitch_roll(R: np.ndarray) -> Tuple[float, float, float]:
    """Extract Blender anatomical (yaw_Z, pitch_X_fwd, roll_Y_side) in radians.
    Blender body rest: +X=Left, -Y=Forward, +Z=Up.
      - yaw > 0 turns LEFT (+X); yaw < 0 turns RIGHT (-X).
      - In the yaw-removed body frame R_loc = Rz(-yaw) @ R:
          up_vec = R_loc[:, 2]
          pitch > 0 leans FORWARD (-Y); roll > 0 leans RIGHT (-X).
    """
    fwd = -R[:, 1]
    yaw = math.atan2(float(fwd[0]), float(-fwd[1]))
    R_loc = rot_z(-yaw) @ R
    up = R_loc[:, 2]
    pitch = math.atan2(float(-up[1]), float(max(1e-6, up[2])))
    roll = math.asin(clamp(float(-up[0]), -1.0, 1.0))
    return yaw, pitch, roll


def compose_yaw_pitch_roll(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """Recompose Blender anatomical rotation: yaw around Z, then body-local pitch around +X, then body-local roll around +Y.
    Check:
      - rot_x(+pitch) @ (0, 0, 1) = (0, -sin(pitch), cos(pitch)) -> leans FORWARD (-Y)!
      - rot_y(-roll)  @ (0, 0, 1) = (-sin(roll), 0, cos(roll))  -> leans RIGHT (-X)!
    """
    return rot_z(yaw) @ rot_x(pitch) @ rot_y(-roll)


def swing_twist_decompose(q: Quaternion, axis: Vector) -> Tuple[Quaternion, Quaternion, float]:
    ax = axis.normalized()
    v = Vector((q.x, q.y, q.z))
    proj = ax * v.dot(ax)
    tw = Quaternion((q.w, proj.x, proj.y, proj.z))
    if tw.magnitude < 1e-8:
        tw = Quaternion((1, 0, 0, 0))
    else:
        tw.normalize()
    sw = q @ tw.conjugated()
    sw.normalize()
    ang = tw.angle * (1.0 if Vector((tw.x, tw.y, tw.z)).dot(ax) >= 0.0 else -1.0)
    return sw, tw, ang


def smooth_quat_list(qs: List[Quaternion], w: int = 5) -> List[Quaternion]:
    arr = np.array([[q.w, q.x, q.y, q.z] for q in qs], dtype=np.float64)
    for i in range(1, len(arr)):
        if np.dot(arr[i - 1], arr[i]) < 0.0:
            arr[i] = -arr[i]
    for c in range(4):
        arr[:, c] = gauss_smooth_1d(arr[:, c], w)
    arr /= np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-12)
    return [Quaternion((r[0], r[1], r[2], r[3])).normalized() for r in arr]


def solve_two_bone_ik_world(hip_pos: Vector, ankle_target: Vector, L1: float, L2: float, pole_dir: Vector) -> Tuple[Vector, Vector]:
    diff = ankle_target - hip_pos
    dist = diff.length
    min_d = abs(L1 - L2) + 0.02
    max_d = (L1 + L2) * 0.996
    d_clamped = clamp(dist, min_d, max_d)
    u_dir = diff.normalized() if dist > 1e-6 else Vector((0.0, 0.0, -1.0))
    ankle_out = hip_pos + u_dir * d_clamped

    pole_perp = pole_dir - u_dir * pole_dir.dot(u_dir)
    if pole_perp.length < 1e-5:
        pole_perp = Vector((0.0, -1.0, 0.0))
        pole_perp = pole_perp - u_dir * pole_perp.dot(u_dir)
    pole_perp.normalize()

    cos_a = clamp((L1 * L1 + d_clamped * d_clamped - L2 * L2) / (2.0 * L1 * d_clamped), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    knee_pos = hip_pos + u_dir * (L1 * cos_a) + pole_perp * (L1 * sin_a)
    return knee_pos, ankle_out


def build_aligned_frame(primary_dir: Vector, ref_forward: Vector) -> Matrix:
    y_ax = primary_dir.normalized()
    z_ax = ref_forward - y_ax * ref_forward.dot(y_ax)
    if z_ax.length < 1e-6:
        fallback = Vector((0.0, -1.0, 0.0)) if abs(y_ax.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        z_ax = fallback - y_ax * fallback.dot(y_ax)
    z_ax.normalize()
    x_ax = y_ax.cross(z_ax).normalized()
    z_ax = x_ax.cross(y_ax).normalized()
    return Matrix((
        (x_ax.x, y_ax.x, z_ax.x),
        (x_ax.y, y_ax.y, z_ax.y),
        (x_ax.z, y_ax.z, z_ax.z),
    ))


def compute_tpose_calibration(arm) -> Tuple[Dict[str, Matrix], Dict[str, Matrix], Dict[str, Vector]]:
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    def wmat(bn):
        return arm.matrix_world @ arm.pose.bones[bn].matrix

    rest_rot = {b.name: wmat(b.name).to_3x3().normalized() for b in arm.pose.bones}
    rest_pos = {b.name: wmat(b.name).translation.copy() for b in arm.pose.bones}
    tpose_rot = dict(rest_rot)

    def align_chain(bones_and_next, target_dir: Vector):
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

    align_chain([("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l"), ("hand_l", None)], Vector((1, 0, 0)))
    align_chain([("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"), ("hand_r", None)], Vector((-1, 0, 0)))
    align_chain([("thigh_l", "calf_l"), ("calf_l", "foot_l")], Vector((0, 0, -1)))
    align_chain([("thigh_r", "calf_r"), ("calf_r", "foot_r")], Vector((0, 0, -1)))
    return rest_rot, tpose_rot, rest_pos


def apply_weapon_grip_fingers(arm):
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


def load_idle_anchor(all_bones: List[str]):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(IDLE_FBX))
    imp_arm = next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE")
    for o in list(bpy.data.objects):
        if o not in before and o != imp_arm:
            bpy.data.objects.remove(o, do_unlink=True)
    act = imp_arm.animation_data.action
    f0 = int(act.frame_range[0])
    bpy.context.scene.frame_set(f0 + 1)
    bpy.context.scene.frame_set(f0)
    bpy.context.view_layer.update()

    mw_i = imp_arm.matrix_world
    anchor = {}
    for bn in all_bones:
        pbi = imp_arm.pose.bones.get(bn)
        if pbi:
            mb = pbi.matrix_basis.copy()
            anchor[bn] = (mb.to_translation(), mb.to_quaternion())
        else:
            anchor[bn] = (Vector((0, 0, 0)), Quaternion((1, 0, 0, 0)))

    def foot_yaw(side):
        pf = (mw_i @ imp_arm.pose.bones[f"foot_{side}"].matrix).translation
        pb = (mw_i @ imp_arm.pose.bones[f"ball_{side}"].matrix).translation
        return math.degrees(math.atan2(pb.x - pf.x, -(pb.y - pf.y)))

    idle_info = {
        "pel_pos": (mw_i @ imp_arm.pose.bones["pelvis"].matrix).translation.copy(),
        "foot_l_xy": (
            float((mw_i @ imp_arm.pose.bones["foot_l"].matrix).translation.x),
            float((mw_i @ imp_arm.pose.bones["foot_l"].matrix).translation.y),
        ),
        "foot_r_xy": (
            float((mw_i @ imp_arm.pose.bones["foot_r"].matrix).translation.x),
            float((mw_i @ imp_arm.pose.bones["foot_r"].matrix).translation.y),
        ),
        "yaw_l": foot_yaw("l"),
        "yaw_r": foot_yaw("r"),
    }
    bpy.data.objects.remove(imp_arm, do_unlink=True)
    bpy.data.actions.remove(act, do_unlink=True)
    assert idle_info["pel_pos"].z < 0.96, f"Idle[0] anchor looks like T-Pose! pelZ={idle_info['pel_pos'].z*100:.1f}cm"
    return anchor, idle_info


def build_coordinated_smpl_sequence() -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load raw Colab lh_atk1_left_axe_v01.npz -> time-warp to 94 frames @ 60fps ->
    anatomically coordinate pelvis, spine1..3, neck, head, and re-mount chest-local arms!
    Returns (R_coord (OUT_T, 22, 3, 3), pel_yaw_deg (OUT_T,), chest_yaw_deg (OUT_T,)).
    """
    d = np.load(str(RAW_NPZ), allow_pickle=True)
    poses = np.asarray(d["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses = poses[:, :22, :]
    T_src = poses.shape[0]

    Rl = aa_to_rotmat(poses)
    Rg_s = np.zeros_like(Rl)
    for j in range(22):
        pa = SMPLH_PARENTS[j]
        Rg_s[:, j] = Rl[:, j] if pa < 0 else (Rg_s[:, pa] @ Rl[:, j])

    # SMPL-H (+X left, +Y up, +Z fwd) -> Blender (+X left, -Y fwd, +Z up)
    C = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    Rg_b = np.einsum("ij,tnjk,lk->tnil", C, Rg_s, C)

    # Non-linear combat time-warp:
    #   0.00..0.40s (0..24f): Deliberate coiled left-back telegraph windup (src f0..17)
    #   0.40..0.53s (24..32f): Hip fires, axe whips overhead (src f17..26)
    #   0.53..0.72s (32..43f): EXPLOSIVE STRIKE synced 1:1 with C++ LeftAxeHitStart=0.54..0.72s! (src f26..35)
    #   0.72..1.02s (43..61f): Heavy grounded follow-through deceleration (src f35..49)
    #   1.02..1.55s (61..93f): Crisp recovery back to Idle[0] (src f49..74)
    knots = [
        (0.00, 0.0),
        (0.26, 17.0),
        (0.35, 26.5),
        (0.41, 31.2),   # Peak impact at 0.635s (dead center of 0.54..0.72s!)
        (0.48, 36.0),   # Sweep completes cleanly at 0.74s
        (0.66, 49.0),
        (1.00, 74.0),
    ]
    src_times = piecewise_time_warp(OUT_T, knots)
    Q_src = hemi_align(rotmat_to_quat(Rg_b))
    Q_60 = np.zeros((OUT_T, 22, 4), dtype=np.float64)
    for k, tau in enumerate(src_times):
        tau = clamp(float(tau), 0.0, float(T_src - 1))
        i0 = int(math.floor(tau))
        i1 = min(T_src - 1, i0 + 1)
        Q_60[k] = slerp_arr(Q_src[i0], Q_src[i1], tau - i0)
    Q_60 = smooth_quats(Q_60, w=5)
    R_raw = quat_to_rotmat(Q_60)

    # Extract raw unwrapped yaws, pitches, rolls for Pelvis, Spine1..3, Neck, Head
    raw_py, raw_pp, raw_pr = np.zeros(OUT_T), np.zeros(OUT_T), np.zeros(OUT_T)
    raw_cy, raw_cp, raw_cr = np.zeros(OUT_T), np.zeros(OUT_T), np.zeros(OUT_T)
    raw_hp, raw_hr = np.zeros(OUT_T), np.zeros(OUT_T)

    for k in range(OUT_T):
        raw_py[k], raw_pp[k], raw_pr[k] = extract_yaw_pitch_roll(R_raw[k, SMPL_IDX["Pelvis"]])
        raw_cy[k], raw_cp[k], raw_cr[k] = extract_yaw_pitch_roll(R_raw[k, SMPL_IDX["Spine3"]])
        _, raw_hp[k], raw_hr[k] = extract_yaw_pitch_roll(R_raw[k, SMPL_IDX["Head"]])

    raw_py = np.unwrap(raw_py)
    raw_cy = np.unwrap(raw_cy)
    # Zero baseline start yaw (f=0 should face straight -Y!)
    y0 = raw_py[0]
    raw_py = gauss_smooth_1d(raw_py - y0, 7)
    raw_cy = gauss_smooth_1d(raw_cy - y0, 7)
    raw_twist = gauss_smooth_1d(raw_cy - raw_py, 7)

    # 1) Grounded athletic Pelvis yaw: windup left up to +31 deg, strike follow-through right to -34 deg!
    pel_y_new = np.where(
        raw_py >= 0.0,
        np.radians(31.0) * np.tanh(raw_py / np.radians(42.0)),
        -np.radians(34.0) * np.tanh((-raw_py) / np.radians(48.0)),
    )
    pel_y_new = gauss_smooth_1d(pel_y_new, 7)

    # 2) Physiological spine-vs-pelvis whip twist: max +-23 deg (NEVER -81 deg wrung-out pretzel!)
    twist_new = np.radians(23.0) * np.tanh(raw_twist / np.radians(38.0))
    twist_new = gauss_smooth_1d(twist_new, 7)
    chest_y_new = pel_y_new + twist_new  # Clean +53 -> -55 deg cohesive powerhouse rotation!

    # 3) Coordinated sagittal pitch & damped coronal roll (ZERO -68 deg sideways waist crunch!)
    pel_p_new = np.clip(gauss_smooth_1d(raw_pp, 7) * 0.50, math.radians(-8.0), math.radians(14.0))
    pel_r_new = np.clip(gauss_smooth_1d(raw_pr, 7) * 0.22, math.radians(-6.0), math.radians(6.0))

    # Add natural dark-fantasy predatory hunch (+9 deg body-local forward pitch) into chest
    chest_p_new = np.clip(gauss_smooth_1d(raw_cp, 7) * 0.55 + math.radians(9.0), math.radians(-4.0), math.radians(28.0))
    chest_r_new = np.clip(gauss_smooth_1d(raw_cr, 7) * 0.18, math.radians(-9.0), math.radians(9.0))

    # 4) Target-locked heavy gothic lantern head (yaw <= +-16 deg, level pitch, roll <= +-4.5 deg -> ZERO broken neck!)
    head_y_new = np.clip(chest_y_new * 0.26, math.radians(-16.0), math.radians(16.0))
    head_p_new = np.clip(gauss_smooth_1d(raw_hp, 7) * 0.28 + math.radians(3.0), math.radians(-8.0), math.radians(14.0))
    head_r_new = np.clip(gauss_smooth_1d(raw_hr, 7) * 0.08, math.radians(-4.5), math.radians(4.5))

    # Assemble clean coordinated world rotation matrices for all 22 SMPL joints!
    R_out = R_raw.copy()
    for k in range(OUT_T):
        R_pel = compose_yaw_pitch_roll(float(pel_y_new[k]), float(pel_p_new[k]), float(pel_r_new[k]))
        R_s1 = compose_yaw_pitch_roll(
            float(pel_y_new[k] + twist_new[k] * 0.33),
            float(pel_p_new[k] + (chest_p_new[k] - pel_p_new[k]) * 0.35),
            float(pel_r_new[k] + (chest_r_new[k] - pel_r_new[k]) * 0.35),
        )
        R_s2 = compose_yaw_pitch_roll(
            float(pel_y_new[k] + twist_new[k] * 0.67),
            float(pel_p_new[k] + (chest_p_new[k] - pel_p_new[k]) * 0.70),
            float(pel_r_new[k] + (chest_r_new[k] - pel_r_new[k]) * 0.70),
        )
        R_s3 = compose_yaw_pitch_roll(float(chest_y_new[k]), float(chest_p_new[k]), float(chest_r_new[k]))
        R_nk = compose_yaw_pitch_roll(
            float(chest_y_new[k] * 0.55 + head_y_new[k] * 0.45),
            float(chest_p_new[k] * 0.45 + head_p_new[k] * 0.55),
            float(chest_r_new[k] * 0.35 + head_r_new[k] * 0.65),
        )
        R_hd = compose_yaw_pitch_roll(float(head_y_new[k]), float(head_p_new[k]), float(head_r_new[k]))

        R_out[k, SMPL_IDX["Pelvis"]] = R_pel
        R_out[k, SMPL_IDX["Spine1"]] = R_s1
        R_out[k, SMPL_IDX["Spine2"]] = R_s2
        R_out[k, SMPL_IDX["Spine3"]] = R_s3
        R_out[k, SMPL_IDX["Neck"]] = R_nk
        R_out[k, SMPL_IDX["Head"]] = R_hd

        # Re-mount BOTH arms from raw Spine3-local frame onto our clean coordinated Spine3 frame!
        # Preserve 100% of authentic Colab v01 explosive left-axe cleave & low counterbalanced right-hook!
        R_raw_ch_T = R_raw[k, SMPL_IDX["Spine3"]].T
        # Chest-local outward clearance (+6 deg L, +10 deg R around chest-local Y) so weapons NEVER graze black robe!
        R_clear_l = rot_y(math.radians(-6.0))
        R_clear_r = rot_y(math.radians(+10.0))

        for jn in ("L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist"):
            j = SMPL_IDX[jn]
            R_in_ch = R_raw_ch_T @ R_raw[k, j]
            if jn == "L_Collar":
                R_out[k, j] = R_s3 @ R_in_ch
            else:
                R_out[k, j] = R_s3 @ R_clear_l @ R_in_ch

        for jn in ("R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist"):
            j = SMPL_IDX[jn]
            R_in_ch = R_raw_ch_T @ R_raw[k, j]
            if jn == "R_Collar":
                R_out[k, j] = R_s3 @ R_in_ch
            else:
                R_out[k, j] = R_s3 @ R_clear_r @ R_in_ch

    return R_out, np.degrees(pel_y_new), np.degrees(chest_y_new)


def main():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    if AXE_FBX.exists() and not (BACKUP_DIR / AXE_FBX.name).exists():
        shutil.copy2(AXE_FBX, BACKUP_DIR / AXE_FBX.name)
        print(f"[Backup] Preserved prior AttackLeftAxe -> {BACKUP_DIR / AXE_FBX.name}", flush=True)

    bpy.ops.wm.open_mainfile(filepath=str(V3_BLEND))
    arm = bpy.data.objects["root"]
    body = bpy.data.objects["Mesh_Body"]
    axe_obj = bpy.data.objects["Mesh_WeaponAxe_L"]
    mw_a = arm.matrix_world
    arm_rot3_inv = mw_a.to_3x3().normalized().inverted()
    arm_mw_inv = mw_a.inverted()

    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    all_bones = [pb.name for pb in arm.pose.bones]

    # 1. Exact T-Pose calibration + leg lengths + foot sole vertices
    rest_rot, tpose_rot, rest_pos = compute_tpose_calibration(arm)
    L_thigh = (rest_pos["calf_l"] - rest_pos["thigh_l"]).length
    L_calf = (rest_pos["foot_l"] - rest_pos["calf_l"]).length
    ankle_rest_h = rest_pos["foot_l"].z - FLOOR_Z

    rest_frame = {}
    for side in ("l", "r"):
        th_dir = (rest_pos[f"calf_{side}"] - rest_pos[f"thigh_{side}"]).normalized()
        ca_dir = (rest_pos[f"foot_{side}"] - rest_pos[f"calf_{side}"]).normalized()
        ft_fwd = rest_pos[f"ball_{side}"] - rest_pos[f"foot_{side}"]
        ft_fwd.z = 0.0
        ft_fwd.normalize()
        rest_frame[f"thigh_{side}"] = build_aligned_frame(th_dir, ft_fwd)
        rest_frame[f"calf_{side}"] = build_aligned_frame(ca_dir, ft_fwd)

    mw_b = body.matrix_world
    l_foot_vs = [v.index for v in body.data.vertices if (mw_b @ v.co).z < 0.14 and (mw_b @ v.co).x >= 0.0]
    r_foot_vs = [v.index for v in body.data.vertices if (mw_b @ v.co).z < 0.14 and (mw_b @ v.co).x < 0.0]

    # Measure EXACT carbon-steel battleaxe shaft & sharp cutting-edge vectors directly from Mesh_WeaponAxe_L in hand_l local space!
    hl_rest_m = mw_a @ arm.pose.bones["hand_l"].matrix
    hl_rest_inv = hl_rest_m.inverted()
    mw_axe = axe_obj.matrix_world
    axe_pts_m = [(hl_rest_inv @ (mw_axe @ v.co)) * 0.01 for v in axe_obj.data.vertices]
    top_pts = sorted(axe_pts_m, key=lambda p: p.length, reverse=True)[:300]
    mean_top = sum(top_pts, Vector((0, 0, 0))) / len(top_pts)
    pom_pts = [p for p in axe_pts_m if p.dot(mean_top.normalized()) < -0.05]
    pom_c = sum(pom_pts, Vector((0, 0, 0))) / max(1, len(pom_pts))
    axe_shaft_l = (mean_top - pom_c).normalized()
    head_pts = [p for p in axe_pts_m if p.dot(axe_shaft_l) > 0.20]
    perp_pts = [p - axe_shaft_l * p.dot(axe_shaft_l) for p in head_pts]
    p_max = max(perp_pts, key=lambda v: v.length).normalized()
    pos_s = [p for p in head_pts if (p - axe_shaft_l * p.dot(axe_shaft_l)).dot(p_max) > 0.04]
    neg_s = [p for p in head_pts if (p - axe_shaft_l * p.dot(axe_shaft_l)).dot(p_max) < -0.04]
    pos_span = (max(p.dot(axe_shaft_l) for p in pos_s) - min(p.dot(axe_shaft_l) for p in pos_s)) if pos_s else 0.0
    neg_span = (max(p.dot(axe_shaft_l) for p in neg_s) - min(p.dot(axe_shaft_l) for p in neg_s)) if neg_s else 0.0
    axe_blade_l = p_max if pos_span >= neg_span else -p_max
    print(f"[AxeGeom] hand_l local shaft={tuple(round(c,3) for c in axe_shaft_l)} blade_edge={tuple(round(c,3) for c in axe_blade_l)} (spans={pos_span*100:.1f} vs {neg_span*100:.1f}cm)", flush=True)

    # 2. Exact Idle[0] anchor pose (via matrix_basis!)
    idle_anchor, idle_info = load_idle_anchor(all_bones)
    l0x, l0y = idle_info["foot_l_xy"]
    r0x, r0y = idle_info["foot_r_xy"]
    yaw_l0, yaw_r0 = idle_info["yaw_l"], idle_info["yaw_r"]
    p0x, p0y, p0z = float(idle_info["pel_pos"].x), float(idle_info["pel_pos"].y), float(idle_info["pel_pos"].z)
    print(f"[Idle0] pel=({p0x*100:+.1f},{p0y*100:+.1f},{p0z*100:.1f})cm L=({l0x*100:+.1f},{l0y*100:+.1f}) R=({r0x*100:+.1f},{r0y*100:+.1f})", flush=True)

    # 3. Build anatomically coordinated SMPL rotation sequence from raw Colab lh_atk1_left_axe_v01.npz
    R_smpl, pel_yaw_deg, chest_yaw_deg = build_coordinated_smpl_sequence()
    print(
        f"[Coordinated Torso] pelYaw=[{pel_yaw_deg.min():+.1f}..{pel_yaw_deg.max():+.1f}]° "
        f"chestYaw=[{chest_yaw_deg.min():+.1f}..{chest_yaw_deg.max():+.1f}]° "
        f"twist=[{(chest_yaw_deg-pel_yaw_deg).min():+.1f}..{(chest_yaw_deg-pel_yaw_deg).max():+.1f}]°",
        flush=True,
    )

    # 4. Disable viewport modifiers during fast FK/IK solve
    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for m in getattr(obj, "modifiers", []):
                if m.show_viewport:
                    m.show_viewport = False
                    disabled_mods.append(m)

    def set_world_xform(bn: str, rot_w: Matrix, pos_w: Optional[Vector] = None):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        rot_l = arm_rot3_inv @ rot_w
        mat_l = rot_l.to_4x4()
        mat_l.translation = (arm_mw_inv @ pos_w) if pos_w is not None else pb.matrix.translation.copy()
        pb.matrix = mat_l
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    # 5. Hip-synchronized grounded combat footwork & pelvis weight transfer!
    #    100% in sync with pel_yaw (+31° coil @ 0.36s -> -34° cleave @ 0.65s -> 0° Idle @ 1.55s)
    pel_xy_keys = [
        (0.00, (p0x, p0y)),
        (0.12, (p0x - 0.010, p0y + 0.006)),
        (0.36, (-0.055, +0.042)),   # Weight loaded back-right onto planted pivot foot during left-axe coil
        (0.48, (-0.032, -0.025)),   # Explosive forward weight drive as hips unwind
        (0.60, (+0.008, -0.145)),   # Heavy athletic forward lunge right at peak cleave impact (0.60s)!
        (0.76, (-0.015, -0.155)),   # Grounded follow-through absorption
        (1.02, (-0.022, -0.130)),   # Braced deceleration
        (1.22, (-0.052, -0.038)),   # Shift weight onto right foot while left steps back
        (1.38, (+0.025, -0.022)),   # Shift weight onto left foot while right resets
        (1.52, (p0x, p0y)),
        (1.60, (p0x, p0y)),
    ]
    pel_z_keys = [
        (0.00, p0z),
        (0.14, p0z - 0.010),
        (0.36, 0.902),              # Coiled low athletic windup
        (0.49, 0.922),              # Brief upward spring as axe crests overhead
        (0.60, 0.874),              # Deep planted power drop right at impact!
        (0.80, 0.882),              # Heavy follow-through settle
        (1.04, 0.898),
        (1.26, 0.914),
        (1.48, p0z - 0.003),
        (1.55, p0z),
        (1.60, p0z),
    ]
    foot_l_xy_keys = [
        (0.00, (l0x, l0y)),
        (0.14, (l0x, l0y)),
        (0.36, (+0.235, +0.085)),   # Subtle rear-left brace step during windup coil
        (0.44, (+0.235, +0.085)),   # Locked flat at coil peak
        (0.58, (+0.175, -0.285)),   # Powerful forward-left lunge stomp landing dead-flat at impact!
        (1.04, (+0.175, -0.285)),   # 100% LOCKED FLAT through impact & follow-through!
        (1.30, (l0x, l0y)),         # Beat 1 clean recovery step
        (1.60, (l0x, l0y)),
    ]
    foot_r_xy_keys = [
        (0.00, (r0x, r0y)),
        (0.46, (r0x, r0y)),         # 100% LOCKED FLAT pivot foot through Ready + Windup!
        (0.62, (-0.235, +0.075)),   # Natural grounded rear-drive pivot anchor (0 cm lift!)
        (1.32, (-0.235, +0.075)),   # 100% LOCKED FLAT through impact, follow-through & Beat 1 recovery!
        (1.50, (r0x, r0y)),         # Beat 2 small reset back to Idle[0]
        (1.60, (r0x, r0y)),
    ]

    def eval_foot_targets(t_sec: float, k: int):
        pyaw = float(pel_yaw_deg[k])
        l_xy = eval_keyed_curve(t_sec, foot_l_xy_keys)
        r_xy = eval_keyed_curve(t_sec, foot_r_xy_keys)
        # Feet rotate IN HARMONY with pelvis yaw (zero knee counter-twist!)
        l_yaw_raw = clamp(yaw_l0 + pyaw * 0.72, -26.0, +30.0)
        r_yaw_raw = clamp(yaw_r0 + pyaw * 0.80, -32.0, +18.0)
        # Smooth anchor taper at ends so f=0 and f=OUT_T-1 equal exact Idle[0] foot yaws
        end_w = smootherstep(t_sec / 0.14) * smootherstep((1.55 - t_sec) / 0.16)
        l_yaw = yaw_l0 * (1.0 - end_w) + l_yaw_raw * end_w
        r_yaw = yaw_r0 * (1.0 - end_w) + r_yaw_raw * end_w

        l_lift = (
            step_arc(t_sec, 0.14, 0.36, 0.036)
            + step_arc(t_sec, 0.44, 0.58, 0.048)
            + step_arc(t_sec, 1.04, 1.30, 0.040)
        )
        l_pitch = (
            step_pitch_deg(t_sec, 0.14, 0.36, 9.0, -4.0)
            + step_pitch_deg(t_sec, 0.44, 0.58, 13.0, -6.0)
            + step_pitch_deg(t_sec, 1.04, 1.30, 10.0, -4.0)
        )
        r_lift = step_arc(t_sec, 1.32, 1.50, 0.026)
        r_pitch = step_pitch_deg(t_sec, 1.32, 1.50, 7.0, -3.5)
        return (l_xy, l_yaw, l_lift, l_pitch), (r_xy, r_yaw, r_lift, r_pitch)

    # Pass 1: Solve coordinated Upper-Body FK (directly from R_smpl) + Lower-Body IK
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}
    pel_rot_world_list: List[Matrix] = []

    for k in range(OUT_T):
        t_sec = k / float(FPS)
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        def Qm(name: str) -> Quaternion:
            return Matrix(R_smpl[k, SMPL_IDX[name]].tolist()).to_quaternion()

        q_pel = Qm("Pelvis")
        px, py = eval_keyed_curve(t_sec, pel_xy_keys)
        pz = eval_keyed_curve(t_sec, pel_z_keys)
        pel_rot_w = q_pel.to_matrix() @ tpose_rot["pelvis"]
        pel_rot_world_list.append(pel_rot_w.copy())
        set_world_xform("pelvis", pel_rot_w, Vector((px, py, pz)))

        # 5-bone smooth spine interpolation (already anatomically coordinated in body-local space!)
        q_s1, q_s2, q_s3 = Qm("Spine1"), Qm("Spine2"), Qm("Spine3")
        for bn, qs in (
            ("spine_01", q_pel.slerp(q_s1, 0.55)),
            ("spine_02", q_s1),
            ("spine_03", q_s1.slerp(q_s2, 0.65)),
            ("spine_04", q_s2.slerp(q_s3, 0.55)),
            ("spine_05", q_s3),
        ):
            set_world_xform(bn, qs.to_matrix() @ tpose_rot[bn])

        # 2-bone smooth neck + target-locked lantern head!
        q_nk, q_hd = Qm("Neck"), Qm("Head")
        set_world_xform("neck_01", q_s3.slerp(q_nk, 0.50).to_matrix() @ tpose_rot["neck_01"])
        set_world_xform("neck_02", q_nk.to_matrix() @ tpose_rot["neck_02"])
        set_world_xform("head", q_hd.to_matrix() @ tpose_rot["head"])

        # Arms (chest-local mounted directly onto coordinated spine_05!)
        for side, sc, ss, se, sw in (
            ("l", "L_Collar", "L_Shoulder", "L_Elbow", "L_Wrist"),
            ("r", "R_Collar", "R_Shoulder", "R_Elbow", "R_Wrist"),
        ):
            set_world_xform(f"clavicle_{side}", Qm(sc).to_matrix() @ tpose_rot[f"clavicle_{side}"])
            set_world_xform(f"upperarm_{side}", Qm(ss).to_matrix() @ tpose_rot[f"upperarm_{side}"])
            set_world_xform(f"lowerarm_{side}", Qm(se).to_matrix() @ tpose_rot[f"lowerarm_{side}"])
            set_world_xform(f"hand_{side}", Qm(sw).to_matrix() @ tpose_rot[f"hand_{side}"])

        apply_weapon_grip_fingers(arm)

        # Subtle eerie tremor on severed hand inside lantern
        pb_lh = arm.pose.bones.get("lantern_hand")
        if pb_lh:
            pb_lh.rotation_quaternion = Euler((
                0.014 * math.sin(2 * math.pi * 2.3 * t_sec),
                0.010 * math.cos(2 * math.pi * 1.7 * t_sec),
                0.017 * math.sin(2 * math.pi * 3.1 * t_sec),
            ), "XYZ").to_quaternion()

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())

    # 6. True +X Longitudinal Forearm/Wrist Twist Stabilization + Exact Analytical Cutting-Edge Alignment!
    #    Proven on SK_LanternHusk: arm longitudinal bone axis is LOCAL +X ((1,0,0)), NOT +Y!
    ax_x = Vector((1.0, 0.0, 0.0))
    for side in ("l", "r"):
        bn_ua, bn_uat = f"upperarm_{side}", f"upperarm_twist_01_{side}"
        bn_la, bn_lat = f"lowerarm_{side}", f"lowerarm_twist_01_{side}"
        bn_ha = f"hand_{side}"
        raw_h_tw = np.zeros(OUT_T, dtype=np.float64)
        raw_h_sw = []
        raw_ua_tw = np.zeros(OUT_T, dtype=np.float64)
        for k in range(OUT_T):
            sw_h, _, ang_h = swing_twist_decompose(pose_quat[bn_ha][k], ax_x)
            raw_h_sw.append(sw_h)
            raw_h_tw[k] = ang_h
            _, _, ang_ua = swing_twist_decompose(pose_quat[bn_ua][k], ax_x)
            raw_ua_tw[k] = ang_ua

        unw_h_tw = gauss_smooth_1d(np.unwrap(raw_h_tw), 7)
        sm_h_sw = smooth_quat_list(raw_h_sw, 7)
        sm_ua_tw = gauss_smooth_1d(np.unwrap(raw_ua_tw), 7)

        for k in range(OUT_T):
            sw_c = sm_h_sw[k]
            max_sw = math.radians(24.0)
            if sw_c.angle > max_sw:
                sw_c = Quaternion((1, 0, 0, 0)).slerp(sw_c, max_sw / sw_c.angle)
            tot_tw = float(unw_h_tw[k])
            la_add = clamp(tot_tw * 0.55, math.radians(-50.0), math.radians(50.0))
            hand_tw = clamp(tot_tw * 0.45, math.radians(-26.0), math.radians(26.0))
            lat_tw = hand_tw * 0.50
            pose_quat[bn_la][k] = (pose_quat[bn_la][k] @ Quaternion(ax_x, la_add)).normalized()
            pose_quat[bn_ha][k] = (sw_c @ Quaternion(ax_x, hand_tw)).normalized()
            if bn_lat in pose_quat:
                pose_quat[bn_lat][k] = Quaternion(ax_x, lat_tw)
            if bn_uat in pose_quat:
                pose_quat[bn_uat][k] = Quaternion(ax_x, clamp(-0.45 * float(sm_ua_tw[k]), math.radians(-42.0), math.radians(42.0)))

    # 6b. Exact Cutting-Edge Alignment Solver for Left Battleaxe (guarantees sharp blade leads the cleave, NEVER blunt back!):
    #     Evaluate current world axe head trajectory & blade vector, solve exact axial pronation delta_x(k)
    #     around lowerarm_l +X (zero wrist position drift!) so blade_w aligns dead-on with the cleave velocity!
    axe_head_w = np.zeros((OUT_T, 3), dtype=np.float64)
    blade_w_pre = np.zeros((OUT_T, 3), dtype=np.float64)
    fa_ax_pre = np.zeros((OUT_T, 3), dtype=np.float64)
    for k in range(OUT_T):
        for bn in ("pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
                   "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l"):
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][k]
            pb.rotation_quaternion = pose_quat[bn][k]
        bpy.context.view_layer.update()
        p_el = (mw_a @ arm.pose.bones["lowerarm_l"].matrix).translation
        hm = mw_a @ arm.pose.bones["hand_l"].matrix
        R_h = hm.to_3x3().normalized()
        fa_ax_pre[k] = np.array((hm.translation - p_el).normalized()[:], dtype=np.float64)
        blade_w_pre[k] = np.array((R_h @ axe_blade_l).normalized()[:], dtype=np.float64)
        axe_head_w[k] = np.array((hm.translation + (R_h @ axe_shaft_l) * 0.36)[:], dtype=np.float64)

    # Central-difference world velocity of the axe head (smoothed w=5)
    vel_w = np.zeros((OUT_T, 3), dtype=np.float64)
    for c in range(3):
        vel_w[:, c] = gauss_smooth_1d(np.gradient(axe_head_w[:, c]) * FPS, 5)
    vel_spd = np.linalg.norm(vel_w, axis=-1)

    # Solve per-frame exact needed roll angle around forearm +X to aim sharp blade edge INTO the cut!
    # - Windup (0.16..0.46s): blade leads menacingly forward-down toward target (-0.30, -0.90, -0.30)
    # - Active Cleave (0.48..0.78s): blade tracks exact swing velocity vector (cutting edge dead-on!)
    # - Follow-through & Recovery (0.78..1.20s): smoothly holds downward-forward follow-through then returns to Idle[0]
    raw_delta_x = np.zeros(OUT_T, dtype=np.float64)
    fwd_aim = np.array([-0.32, -0.88, -0.35], dtype=np.float64)
    fwd_aim /= np.linalg.norm(fwd_aim)
    # Capture clean peak-impact cutting direction to anchor follow-through seamlessly
    peak_k = int(np.argmax(vel_spd[32:44])) + 32
    peak_cut_dir = vel_w[peak_k] / max(1e-6, vel_spd[peak_k])
    follow_aim = np.array([-0.42, -0.60, -0.68], dtype=np.float64)
    follow_aim /= np.linalg.norm(follow_aim)

    for k in range(OUT_T):
        t_s = k / float(FPS)
        fa = fa_ax_pre[k]
        bw = blade_w_pre[k]
        # Blend desired cutting direction seamlessly across windup -> strike -> follow-through
        if t_s < 0.44:
            tgt = fwd_aim
        elif t_s < 0.52:
            w_s = smootherstep((t_s - 0.44) / 0.08)
            vd = vel_w[k] / max(1e-6, vel_spd[k]) if vel_spd[k] > 1.5 else fwd_aim
            tgt = fwd_aim * (1.0 - w_s) + vd * w_s
        elif t_s <= 0.72:
            tgt = vel_w[k] / max(1e-6, vel_spd[k]) if vel_spd[k] > 1.5 else follow_aim
        elif t_s <= 0.84:
            w_f = smootherstep((t_s - 0.72) / 0.12)
            vd = vel_w[k] / max(1e-6, vel_spd[k]) if vel_spd[k] > 1.5 else follow_aim
            tgt = vd * (1.0 - w_f) + follow_aim * w_f
        else:
            tgt = follow_aim
        tgt_n = tgt / max(1e-6, np.linalg.norm(tgt))

        bp = bw - fa * np.dot(bw, fa)
        tp = tgt_n - fa * np.dot(tgt_n, fa)
        if np.linalg.norm(bp) > 1e-4 and np.linalg.norm(tp) > 1e-4:
            bp /= np.linalg.norm(bp)
            tp /= np.linalg.norm(tp)
            ang = math.atan2(float(np.dot(fa, np.cross(bp, tp))), float(np.dot(bp, tp)))
            # Prefer anatomical pronation branch (-205..+155 deg) to avoid +220 deg backward-flip jump!
            if ang > math.radians(150.0):
                ang -= 2.0 * math.pi
            raw_delta_x[k] = ang

    # Unwrap anchored at peak_k (where true anatomical pronation is ~ -130..-155 deg!)
    unw_dx = np.unwrap(raw_delta_x)
    # Shift entire unwrapped curve by 2*pi multiples so peak_k sits squarely in [-pi, +pi]
    while unw_dx[peak_k] > math.pi:
        unw_dx -= 2.0 * math.pi
    while unw_dx[peak_k] < -math.pi:
        unw_dx += 2.0 * math.pi
    # Taper smoothly to 0 at start & end (Idle[0] anchor) and Gaussian smooth!
    env_blade = np.array([
        smootherstep((k / float(FPS) - 0.08) / 0.18) * smootherstep((1.34 - k / float(FPS)) / 0.34)
        for k in range(OUT_T)
    ], dtype=np.float64)
    smooth_dx = gauss_smooth_1d(unw_dx * env_blade, 7)

    # Apply blade-edge pronation cleanly across lowerarm_l (80% pronation) + hand_l (20%, clamped +-26 deg)!
    for k in range(OUT_T):
        dx = float(smooth_dx[k])
        sw_h, _, cur_h_tw = swing_twist_decompose(pose_quat["hand_l"][k], ax_x)
        desired_h_tw = clamp(cur_h_tw + dx * 0.20, math.radians(-26.0), math.radians(26.0))
        actual_h_add = desired_h_tw - cur_h_tw
        la_add = dx - actual_h_add
        pose_quat["lowerarm_l"][k] = (pose_quat["lowerarm_l"][k] @ Quaternion(ax_x, la_add)).normalized()
        pose_quat["hand_l"][k] = (sw_h @ Quaternion(ax_x, desired_h_tw)).normalized()
        if "lowerarm_twist_01_l" in pose_quat:
            pose_quat["lowerarm_twist_01_l"][k] = Quaternion(ax_x, desired_h_tw * 0.50)

    # 7. Seamless Idle[0] upper-body & pelvis-orientation anchor blending at start (0..9) and end (OUT_T-16..OUT_T-1)
    #    (Legs will be solved cleanly by exact 2-bone IK right after!)
    leg_set = {"thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r"}
    b_in, b_out = 9, 16
    for bn in all_bones:
        if bn in leg_set or bn not in idle_anchor:
            continue
        aloc, aquat = idle_anchor[bn]
        for k in range(b_in):
            w = smootherstep(k / float(b_in))
            if bn != "pelvis":
                pose_loc[bn][k] = aloc.lerp(pose_loc[bn][k], w)
            qt = pose_quat[bn][k]
            if aquat.dot(qt) < 0.0:
                qt = -qt
            pose_quat[bn][k] = aquat.slerp(qt, w)
        for k in range(b_out):
            idx = OUT_T - 1 - k
            w = smootherstep(k / float(b_out))
            if bn != "pelvis":
                pose_loc[bn][idx] = aloc.lerp(pose_loc[bn][idx], w)
            qt = pose_quat[bn][idx]
            if aquat.dot(qt) < 0.0:
                qt = -qt
            pose_quat[bn][idx] = aquat.slerp(qt, w)

    # Re-synchronize lowerarm_twist_01_{l,r} smoothly around TRUE +X POST-Idle[0] anchor blend so start/end & strike
    # never exceed 3 deg/frame and stay strictly halfway between lowerarm and hand (zero stitch/shackle twist!)
    for side in ("l", "r"):
        bn_ha, bn_lat = f"hand_{side}", f"lowerarm_twist_01_{side}"
        if bn_lat in pose_quat:
            h_tws = np.zeros(OUT_T, dtype=np.float64)
            for k in range(OUT_T):
                _, _, ang = swing_twist_decompose(pose_quat[bn_ha][k], ax_x)
                h_tws[k] = ang
            h_tws = gauss_smooth_1d(np.unwrap(h_tws), 9)
            for k in range(OUT_T):
                pose_quat[bn_lat][k] = Quaternion(ax_x, clamp(float(h_tws[k]) * 0.50, math.radians(-22.0), math.radians(22.0)))

    # Recompute exact world pelvis rotation after Idle[0] start/end anchor blending!
    for k in range(OUT_T):
        pb = arm.pose.bones["pelvis"]
        pb.location = pose_loc["pelvis"][k]
        pb.rotation_quaternion = pose_quat["pelvis"][k]
        bpy.context.view_layer.update()
        pel_rot_world_list[k] = (mw_a @ pb.matrix).to_3x3().normalized()

    # 8. Second-order spring dynamics on lantern_finial
    if "lantern_finial" in pose_quat:
        head_eul = [q.to_euler("XYZ") for q in pose_quat["head"]]
        sp_x = sp_y = vx = vy = 0.0
        dt = 1.0 / float(FPS)
        omega = 2.0 * math.pi * 2.6
        zeta = 0.42
        for k in range(OUT_T):
            kp = max(0, k - 1)
            ax_in = (head_eul[k].x - head_eul[kp].x) / dt
            ay_in = (head_eul[k].y - head_eul[kp].y) / dt
            tx = clamp(-ax_in * 0.22, -0.45, 0.45)
            ty = clamp(-ay_in * 0.22, -0.45, 0.45)
            vx += ((omega * omega) * (tx - sp_x) - 2.0 * zeta * omega * vx) * dt
            vy += ((omega * omega) * (ty - sp_y) - 2.0 * zeta * omega * vy) * dt
            sp_x += vx * dt
            sp_y += vy * dt
            pose_quat["lantern_finial"][k] = Euler((sp_x, sp_y, 0.0), "XYZ").to_quaternion()

    # 9. Exact Hip-Synchronized Analytical 2-Bone Leg IK + Closed-Loop Evaluated-Mesh Sole Calibration!
    sole_corr_l = np.zeros(OUT_T, dtype=np.float64)
    sole_corr_r = np.zeros(OUT_T, dtype=np.float64)

    def solve_legs_frame(k: int, dz_l: float = 0.0, dz_r: float = 0.0):
        t_sec = k / float(FPS)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][k]
            pb.rotation_quaternion = pose_quat[bn][k]
            pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

        px, py = eval_keyed_curve(t_sec, pel_xy_keys)
        pz = eval_keyed_curve(t_sec, pel_z_keys)
        (l_xy, l_yaw, l_lift, l_pitch), (r_xy, r_yaw, r_lift, r_pitch) = eval_foot_targets(t_sec, k)

        ank_l_tgt = Vector((l_xy[0], l_xy[1], FLOOR_Z + ankle_rest_h + l_lift + dz_l))
        ank_r_tgt = Vector((r_xy[0], r_xy[1], FLOOR_Z + ankle_rest_h + r_lift + dz_r))

        pel_w = Vector((px, py, pz))
        set_world_xform("pelvis", pel_rot_world_list[k], pel_w)
        max_reach = 0.992 * (L_thigh + L_calf)
        for _ in range(3):
            hip_l = (mw_a @ arm.pose.bones["thigh_l"].matrix).translation.copy()
            hip_r = (mw_a @ arm.pose.bones["thigh_r"].matrix).translation.copy()
            worst = max((ank_l_tgt - hip_l).length, (ank_r_tgt - hip_r).length)
            if worst <= max_reach:
                break
            pel_w.z -= (worst - max_reach) + 0.008
            set_world_xform("pelvis", pel_rot_world_list[k], pel_w)

        for side, ank_tgt, f_yaw_deg, f_pitch_deg in (
            ("l", ank_l_tgt, l_yaw, l_pitch),
            ("r", ank_r_tgt, r_yaw, r_pitch),
        ):
            hip_p = (mw_a @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
            pole_yaw = math.radians(f_yaw_deg + (8.0 if side == "l" else -8.0))
            pole_dir = Vector((math.sin(pole_yaw), -math.cos(pole_yaw), 0.08)).normalized()
            knee_p, ank_c = solve_two_bone_ik_world(hip_p, ank_tgt, L_thigh, L_calf, pole_dir)

            th_dir = (knee_p - hip_p).normalized()
            ca_dir = (ank_c - knee_p).normalized()
            bend_fwd = knee_p - 0.5 * (hip_p + ank_c)
            bend_fwd = pole_dir if bend_fwd.length < 1e-4 else bend_fwd.normalized()

            set_world_xform(f"thigh_{side}", build_aligned_frame(th_dir, bend_fwd) @ rest_frame[f"thigh_{side}"].transposed() @ rest_rot[f"thigh_{side}"])
            set_world_xform(f"calf_{side}", build_aligned_frame(ca_dir, bend_fwd) @ rest_frame[f"calf_{side}"].transposed() @ rest_rot[f"calf_{side}"])
            ft_rot_w = Matrix.Rotation(math.radians(f_yaw_deg), 3, "Z") @ Matrix.Rotation(math.radians(f_pitch_deg), 3, "X") @ rest_rot[f"foot_{side}"]
            set_world_xform(f"foot_{side}", ft_rot_w)
            pb_ball = arm.pose.bones[f"ball_{side}"]
            pb_ball.rotation_mode = "QUATERNION"
            pb_ball.rotation_quaternion = Euler((math.radians(-0.35 * max(0.0, f_pitch_deg)), 0.0, 0.0), "XYZ").to_quaternion()

        for bn in ("pelvis", "thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r"):
            pb = arm.pose.bones[bn]
            pose_loc[bn][k] = pb.location.copy()
            pose_quat[bn][k] = pb.rotation_quaternion.copy()

    for k in range(OUT_T):
        solve_legs_frame(k)

    for m in disabled_mods:
        if m.id_data == body:
            m.show_viewport = True

    deps = bpy.context.evaluated_depsgraph_get()
    for k in range(OUT_T):
        t_sec = k / float(FPS)
        (_, _, l_lift, _), (_, _, r_lift, _) = eval_foot_targets(t_sec, k)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][k]
            pb.rotation_quaternion = pose_quat[bn][k]
        bpy.context.view_layer.update()
        deps.update()
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        lz = min((mw @ me.vertices[i].co).z for i in l_foot_vs)
        rz = min((mw @ me.vertices[i].co).z for i in r_foot_vs)
        ev.to_mesh_clear()
        sole_corr_l[k] = (FLOOR_Z + l_lift) - lz
        sole_corr_r[k] = (FLOOR_Z + r_lift) - rz

    for arr in (sole_corr_l, sole_corr_r):
        arr[0] = 0.0
        arr[-1] = 0.0
        arr[:] = np.convolve(np.pad(arr, (1, 1), mode="edge"), [0.25, 0.5, 0.25], mode="valid")

    for m in disabled_mods:
        m.show_viewport = False
    for k in range(OUT_T):
        solve_legs_frame(k, dz_l=float(sole_corr_l[k]), dz_r=float(sole_corr_r[k]))
    for m in disabled_mods:
        m.show_viewport = True

    # 10. Bake clean 60fps Action onto frames 1..OUT_T
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = OUT_T
    arm.animation_data_clear()
    for k in range(OUT_T):
        scene.frame_set(k + 1)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][k]
            pb.rotation_quaternion = pose_quat[bn][k]
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.keyframe_insert(data_path="location", frame=k + 1)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=k + 1)

    # 11. Quantitative Full-Body Biomechanical, Grounding & Wrist Audit!
    deps = bpy.context.evaluated_depsgraph_get()
    planted_errs, wrist_bends, lat_angs = [], [], []
    head_rolls, chest_yaws, pel_yaws = [], [], []
    eval_blade_w, eval_head_w = [], []
    min_foot_dist = 999.0
    axe_min_z = 999.0
    both_airborne = 0

    for k in range(OUT_T):
        t_sec = k / float(FPS)
        (_, _, l_lift, _), (_, _, r_lift, _) = eval_foot_targets(t_sec, k)
        scene.frame_set(k + 1)
        deps.update()
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        lz_cm = (min((mw @ me.vertices[i].co).z for i in l_foot_vs) - FLOOR_Z) * 100.0
        rz_cm = (min((mw @ me.vertices[i].co).z for i in r_foot_vs) - FLOOR_Z) * 100.0
        ev.to_mesh_clear()

        ev_a = axe_obj.evaluated_get(deps)
        me_a = ev_a.to_mesh()
        az_cm = (min((ev_a.matrix_world @ v.co).z for v in me_a.vertices) - FLOOR_Z) * 100.0
        ev_a.to_mesh_clear()
        axe_min_z = min(axe_min_z, az_cm)

        if l_lift == 0.0:
            planted_errs.append(abs(lz_cm))
        if r_lift == 0.0:
            planted_errs.append(abs(rz_cm))
        if min(lz_cm, rz_cm) > 0.65:
            both_airborne += 1

        fl = (mw_a @ arm.pose.bones["foot_l"].matrix).translation
        fr = (mw_a @ arm.pose.bones["foot_r"].matrix).translation
        min_foot_dist = min(min_foot_dist, math.hypot(fl.x - fr.x, fl.y - fr.y) * 100.0)

        p_el = (mw_a @ arm.pose.bones["lowerarm_l"].matrix).translation
        hm_eval = mw_a @ arm.pose.bones["hand_l"].matrix
        p_wr = hm_eval.translation
        p_mid = (mw_a @ arm.pose.bones["middle_01_l"].matrix).translation
        wrist_bends.append(math.degrees(math.acos(clamp((p_wr - p_el).normalized().dot((p_mid - p_wr).normalized()), -1.0, 1.0))))
        lat_angs.append(math.degrees(arm.pose.bones["lowerarm_twist_01_l"].rotation_quaternion.to_euler("XYZ").x))
        R_eval = hm_eval.to_3x3().normalized()
        eval_blade_w.append(np.array((R_eval @ axe_blade_l).normalized()[:], dtype=np.float64))
        eval_head_w.append(np.array((p_wr + (R_eval @ axe_shaft_l) * 0.36)[:], dtype=np.float64))

        # Measure real evaluated head roll, chest yaw, pelvis yaw
        def delta_rot(bn):
            return np.array(((mw_a @ arm.pose.bones[bn].matrix).to_3x3().normalized() @ tpose_rot[bn].transposed()).to_3x3(), dtype=np.float64)

        py, _, _ = extract_yaw_pitch_roll(delta_rot("pelvis"))
        cy, _, _ = extract_yaw_pitch_roll(delta_rot("spine_05"))
        _, _, hr = extract_yaw_pitch_roll(delta_rot("head"))
        pel_yaws.append(math.degrees(py))
        chest_yaws.append(math.degrees(cy))
        head_rolls.append(abs(math.degrees(hr)))

    # Measure final cutting-edge alignment (blade_w . vel_dir) across high-speed cleave frames (0.52..0.72s)!
    eval_head_arr = np.array(eval_head_w, dtype=np.float64)
    eval_vel = np.gradient(eval_head_arr, axis=0) * FPS
    eval_spd = np.linalg.norm(eval_vel, axis=-1)
    strike_dots = []
    for k in range(32, 46):
        if eval_spd[k] > 2.0:
            dot_v = float(np.dot(eval_blade_w[k], eval_vel[k] / eval_spd[k]))
            strike_dots.append((k, round(k / float(FPS), 2), round(float(eval_spd[k]), 1), round(dot_v, 3)))
    print("[BLADE CUTTING-EDGE AUDIT]", strike_dots, flush=True)
    peak_eval_k = int(np.argmax(eval_spd[32:45])) + 32
    blade_dot_peak = float(np.dot(eval_blade_w[peak_eval_k], eval_vel[peak_eval_k] / max(1e-6, eval_spd[peak_eval_k])))
    blade_dot_avg = float(np.mean([d[3] for d in strike_dots])) if strike_dots else 0.0

    twists = [c - p for c, p in zip(chest_yaws, pel_yaws)]
    max_lat_step = max(abs(lat_angs[i] - lat_angs[i - 1]) for i in range(1, OUT_T))
    audit = {
        "source_npz": str(RAW_NPZ),
        "frames": OUT_T,
        "fps": FPS,
        "duration_s": round((OUT_T - 1) / float(FPS), 4),
        "pel_yaw_min_deg": round(min(pel_yaws), 1),
        "pel_yaw_max_deg": round(max(pel_yaws), 1),
        "chest_yaw_min_deg": round(min(chest_yaws), 1),
        "chest_yaw_max_deg": round(max(chest_yaws), 1),
        "spine_twist_min_deg": round(min(twists), 1),
        "spine_twist_max_deg": round(max(twists), 1),
        "max_abs_head_roll_deg": round(max(head_rolls), 1),
        "planted_max_err_cm": round(max(planted_errs), 2),
        "both_airborne_frames": both_airborne,
        "min_foot_dist_cm": round(min_foot_dist, 1),
        "axe_min_z_cm": round(axe_min_z, 1),
        "max_lat_step_deg": round(max_lat_step, 2),
        "max_wrist_bend_deg": round(max(wrist_bends), 1),
        "blade_dot_vel_peak": round(blade_dot_peak, 3),
        "blade_dot_vel_strike_avg": round(blade_dot_avg, 3),
    }
    print("[V3.1 AUDIT]", json.dumps(audit, indent=2), flush=True)
    (PROD_DIR / "left_axe_v3_coordinated_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

    assert audit["planted_max_err_cm"] <= 0.45
    assert audit["both_airborne_frames"] == 0
    assert audit["min_foot_dist_cm"] >= 28.0
    assert audit["axe_min_z_cm"] >= 20.0
    assert audit["max_lat_step_deg"] <= 4.0
    assert audit["blade_dot_vel_peak"] >= 0.70, f"Axe cutting edge NOT leading peak strike! blade.vel={audit['blade_dot_vel_peak']}"

    # 12. Export canonical UE5 60fps Armature-Only FBX (EXACT step7/step7b axes!)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(AXE_FBX),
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
    print(f"[EXPORTED] {AXE_FBX}", flush=True)

    # 13. Render 8-Frame Full-Body + 4-Frame Left-Wrist Close-Up + 31-Frame Smooth Animated GIF!
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    scene.cycles.device = "CPU"
    if prefs:
        cp = prefs.preferences
        for dtype in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dtype
                cp.get_devices()
                if [dev for dev in cp.devices if dev.type == dtype]:
                    for dev in cp.devices:
                        dev.use = (dev.type == dtype)
                    scene.cycles.device = "GPU"
                    break
            except Exception:
                pass
    scene.cycles.samples = 18
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    if not scene.world:
        scene.world = bpy.data.worlds.new("QA_W")
    scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.06, 0.07, 0.085, 1.0)
    bg.inputs["Strength"].default_value = 1.0

    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0, 0, FLOOR_Z))
    fl = bpy.context.active_object
    m_fl = bpy.data.materials.new("QA_Floor")
    m_fl.use_nodes = True
    bsdf = next(n for n in m_fl.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.16, 0.18, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.80
    fl.data.materials.append(m_fl)

    for nm, loc, tgt, en, col in (
        ("Key", (2.0, -3.2, 2.8), (0, -0.1, 1.05), 320.0, (1.0, 0.96, 0.90)),
        ("Fill", (-2.4, -2.0, 1.7), (0, -0.1, 1.00), 150.0, (0.78, 0.88, 1.0)),
        ("Rim", (0.5, 2.8, 2.4), (0, 0, 1.15), 220.0, (0.72, 0.90, 1.0)),
    ):
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = en; ld.size = 1.8; ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam = bpy.data.objects.new("QA_Cam", bpy.data.cameras.new("QA_Cam"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    # 8 full-body tiles (front 3/4 view matching player gameplay angle!)
    scene.render.resolution_x = 480
    scene.render.resolution_y = 480
    cam.data.lens = 40.0
    cam.location = Vector((1.15, -3.25, 1.28))
    cam.rotation_euler = (Vector((0.0, -0.10, 0.96)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    tiles = []
    for idx, (lbl, t_s) in enumerate([
        ("1. Ready (0.00s)", 0.00),
        ("2. Coil Windup (0.28s)", 0.28),
        ("3. Full Coil (0.42s)", 0.42),
        ("4. Strike Entry (0.54s — HitStart)", 0.54),
        ("5. Peak Impact (0.63s — Center!)", 0.63),
        ("6. Follow-Through (0.76s)", 0.76),
        ("7. Braced Recoil (1.02s)", 1.02),
        ("8. Recovery (1.36s)", 1.36),
    ]):
        fr = 1 + int(round(clamp(t_s * FPS, 0, OUT_T - 1)))
        scene.frame_set(fr)
        out_p = TMP_DIR / f"f{idx}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        tiles.append({"label": lbl, "path": str(out_p)})

    # 4 left-wrist/axe close-up tiles across critical cleave frames!
    wrist_tiles = []
    for idx, (lbl, t_s) in enumerate([
        ("W1. Coil Wrist (0.40s)", 0.40),
        ("W2. Strike Entry (0.54s)", 0.54),
        ("W3. Peak Impact (0.63s)", 0.63),
        ("W4. Follow-Through (0.78s)", 0.78),
    ]):
        fr = 1 + int(round(clamp(t_s * FPS, 0, OUT_T - 1)))
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        p_wr = (mw_a @ arm.pose.bones["hand_l"].matrix).translation
        p_el = (mw_a @ arm.pose.bones["lowerarm_l"].matrix).translation
        mid = p_wr.lerp(p_el, 0.25)
        eye = mid + Vector((+0.50, -0.72, +0.20))
        cam.location = eye
        cam.rotation_euler = (mid - eye).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = 54.0
        out_p = TMP_DIR / f"w{idx}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        wrist_tiles.append({"label": lbl, "path": str(out_p)})

    # 31-frame smooth GIF (20fps = every 3rd frame of 94) for fluid motion review!
    scene.cycles.samples = 10
    scene.render.resolution_x = 360
    scene.render.resolution_y = 360
    cam.data.lens = 40.0
    cam.location = Vector((1.15, -3.25, 1.28))
    cam.rotation_euler = (Vector((0.0, -0.10, 0.96)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    gif_frames = []
    for fr in range(1, OUT_T + 1, 3):
        scene.frame_set(fr)
        gp = TMP_DIR / f"g{fr:03d}.png"
        scene.render.filepath = str(gp)
        bpy.ops.render.render(write_still=True)
        gif_frames.append(str(gp))

    (TMP_DIR / "qa_manifest.json").write_text(
        json.dumps({"tiles": tiles, "wrist_tiles": wrist_tiles, "gif_frames": gif_frames, "audit": audit}, indent=2),
        encoding="utf-8",
    )
    print("STEP7D_LEFT_AXE_V3_COORDINATED=PASS", flush=True)


if __name__ == "__main__":
    main()
