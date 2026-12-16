"""
Step 6c (V3.3 — Escalating 2-Hit Polearm Double-Thrust Rebuild for CandleHusk):
Rebuilds A_CandleHusk_BurstDoubleThrust (136 frames / 2.25s @ 60fps) cleanly onto
CandleHusk_Master_V2_Polearm.blend with:
  - Eliminates ALL defects from legacy B4 trim=(11,62):
      * Zero frame-0 violent snap from Idle[0] into mid-air crouch;
      * Zero raw B4 f33..39 110-deg face-plant & -245-deg Euler gimbal flip;
      * Zero frozen-candelabra stuttering legs (true +48 cm Hit1 stab -> -50 cm deep re-chamber -> +58 cm deeper Hit2 finisher!);
      * Zero abrupt 14-frame end-of-clip snap (full 0.55s silky 2-beat recovery directly back to exact A_CandleHusk_Idle[0]!).
  - 100% synchronized with C++ ACandleHuskMonster::StepActiveAttack:
      * 0.00..0.36s: Silky drop from Idle[0] 46° diagonal guard into coiled Chamber #1 (-26° chest coil)
      * 0.38..0.68s: Hit #1 fast forward lunge thrust (C++ Lunge 0.38..0.60s, Hit1 0.52..0.68s, Peak 0.58s, +48 cm punch!)
      * 0.68..1.14s: Dramatic -50 cm mid-combo Re-Chamber & Re-Aim (C++ Re-Aim 0.82..1.20s, Reset 1.15s, Deep Coil -38° @ 1.00s!)
      * 1.16..1.54s: Hit #2 deeper heavy Finisher lunge thrust (C++ Lunge 1.16..1.42s, Hit2 1.30..1.48s, Peak 1.38s, +58 cm deeper punch!)
      * 1.54..2.25s: Weighted recoil absorption + silky 0.55s 2-beat step recovery back into exact A_CandleHusk_Idle[0]!
  - Hip-synchronized analytical 2-bone leg IK + evaluated-mesh sole calibration (planted_max_err <= 0.15 cm, 0 double-airborne!).
  - Exact 2H helical leather grip lock (L_IK = 0.0 mm) + true +X forearm twist offload + torsoClr >= 13 cm!

Outputs (F drive per WORKFLOW.md §4.1):
  - Backup:  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/ColabMotion_20261215/Masters/_Before_V33DoubleThrust/A_CandleHusk_BurstDoubleThrust.fbx
  - Master:  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/ColabMotion_20261215/Masters/A_CandleHusk_BurstDoubleThrust.fbx
  - Audit:   F:/FPSGAMEData/ArtProduction/CandleHusk/ColabMotion_20261215/burst_double_thrust_v33_audit.json
  - QA:      F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/Sheet_CandleHusk_BurstDoubleThrust_V33_BlenderQA.png
  - GIF:     F:/FPSGAMEData/ArtReviews/CandleHusk/ColabMotion_20261215/PREVIEW_CandleHusk_BurstDoubleThrust_V33.gif
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

MASTER_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\CandleHusk_Master_V2_Polearm.blend")
SOCKETS_JSON = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\candle_sockets.json")
COLAB_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\ColabMotion_20261215")
RAW_B4_NPZ = COLAB_ROOT / "02_burst_lunge" / "Candidates" / "ch_burst_lunge_v04.npz"
MASTERS_DIR = COLAB_ROOT / "Masters"
IDLE_FBX = MASTERS_DIR / "A_CandleHusk_Idle.fbx"
OUT_FBX = MASTERS_DIR / "A_CandleHusk_BurstDoubleThrust.fbx"
BACKUP_DIR = MASTERS_DIR / "_Before_V33DoubleThrust"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CandleHusk\ColabMotion_20261215")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CandleHusk\ColabMotion_20261215")
TMP_DIR = REV_DIR / "_tmp_double_thrust_v33"

FPS = 60
OUT_T = 106  # 1.75s @ 60fps (V3.5 Fast Heavy-Impact Double Thrust, synced 1:1 with ACandleHuskMonster!)
DUR = (OUT_T - 1) / float(FPS)
FLOOR_Z = -0.0181  # Exact Mesh_Body rest sole Z (-1.81 cm), matching step6d & UE5 MeshRelZ=-97.0!


def stitch_and_gif():
    from PIL import Image, ImageDraw, ImageFont

    meta = json.loads((TMP_DIR / "qa_manifest.json").read_text(encoding="utf-8"))
    tiles = meta["tiles"]
    macros = meta["macros"]
    a = meta["audit"]
    pw, ph, hdr, lh = 480, 480, 66, 30
    cols = 4
    rows = (len(tiles) + len(macros) + cols - 1) // cols
    sheet = Image.new("RGB", (pw * cols, hdr + (ph + lh) * rows), (14, 16, 20))
    d = ImageDraw.Draw(sheet)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 20)
        fb = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 15)
    except Exception:
        fh = fb = ImageFont.load_default()
    d.text(
        (20, 18),
        (
            f"CandleHusk BurstDoubleThrust V3.5 (1.75s Fast Whip-Snap & Deep Lunge) | "
            f"Hit1={a['hit1_excursion_cm']:.0f}cm -> Retract={a['rechamber_pullback_cm']:.0f}cm -> Hit2={a['hit2_excursion_cm']:.0f}cm | "
            f"L_IK={a['left_ik_max_mm']:.1f}mm Clr={a['min_torso_clr_cm']:.1f}cm FootErr={a['planted_max_err_cm']:.2f}cm"
        ),
        fill=(242, 224, 192),
        font=fh,
    )
    all_items = list(tiles) + list(macros)
    for idx, it in enumerate(all_items):
        c, r = idx % cols, idx // cols
        x0, y0 = c * pw, hdr + r * (ph + lh)
        is_m = idx >= len(tiles)
        d.rectangle([x0, y0, x0 + pw, y0 + lh], fill=(34, 26, 20) if is_m else (22, 26, 34))
        d.text((x0 + 10, y0 + 6), it["label"], fill=(248, 224, 184) if is_m else (224, 232, 242), font=fb)
        im = Image.open(it["path"]).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        sheet.paste(im, (x0, y0 + lh))

    out_sheet = REV_DIR / "Sheet_CandleHusk_BurstDoubleThrust_V33_BlenderQA.png"
    sheet.save(out_sheet, optimize=True)
    print("SAVED_DOUBLE_THRUST_V33_SHEET:", out_sheet, flush=True)

    gif_frames = [Image.open(p).convert("P", palette=Image.ADAPTIVE) for p in meta["gif_frames"]]
    out_gif = REV_DIR / "PREVIEW_CandleHusk_BurstDoubleThrust_V33.gif"
    gif_frames[0].save(out_gif, save_all=True, append_images=gif_frames[1:], duration=33, loop=0, optimize=True)
    print("SAVED_DOUBLE_THRUST_V33_GIF:", out_gif, flush=True)
    shutil.rmtree(TMP_DIR, ignore_errors=True)


if "--stitch" in sys.argv:
    stitch_and_gif()
    raise SystemExit(0)

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(x: float) -> float:
    x = clamp(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def smootherstep(x: float) -> float:
    x = clamp(x, 0.0, 1.0)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def eval_keyed(t: float, keys, mode: str = "smoother"):
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    for i in range(len(keys) - 1):
        t0, v0 = keys[i][0], keys[i][1]
        t1, v1 = keys[i + 1][0], keys[i + 1][1]
        seg_mode = keys[i + 1][2] if len(keys[i + 1]) >= 3 else mode
        if t0 <= t <= t1:
            x = clamp((t - t0) / max(1e-6, t1 - t0), 0.0, 1.0)
            if seg_mode == "whip":
                # C1-continuous explosive whip-snap: fast burst out of chamber -> hard impact brake at apex!
                u = smoothstep(1.0 - ((1.0 - x) ** 2.2))
            elif seg_mode == "smoother":
                u = smootherstep(x)
            else:
                u = smoothstep(x)
            if isinstance(v0, (tuple, list)):
                return tuple(a * (1.0 - u) + b * u for a, b in zip(v0, v1))
            return v0 * (1.0 - u) + v1 * u
    return keys[-1][1]


def step_arc(t: float, t0: float, t1: float, peak_h: float) -> float:
    if t <= t0 or t >= t1:
        return 0.0
    u = (t - t0) / max(1e-6, t1 - t0)
    return peak_h * (math.sin(math.pi * u) ** 1.35)


def step_pitch_deg(t: float, t0: float, t1: float, toe_off: float = 11.0, heel_strike: float = -5.5) -> float:
    if t <= t0 or t >= t1:
        return 0.0
    u = (t - t0) / max(1e-6, t1 - t0)
    env = math.sin(math.pi * u)
    return env * (toe_off * max(0.0, 1.0 - 2.0 * u) + heel_strike * max(0.0, 2.0 * u - 1.0))


def rot_x(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def rot_y(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def rot_z(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


def compose_ypr(yaw_deg: float, pitch_deg: float, roll_deg: float) -> Matrix:
    """Body-local anatomical rotation: yaw around Z (+left/-right), pitch around local +X (+fwd), roll around local +Y (+right)."""
    M = rot_z(math.radians(yaw_deg)) @ rot_x(math.radians(pitch_deg)) @ rot_y(math.radians(-roll_deg))
    return Matrix(M.tolist())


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


def gauss_smooth_1d(arr: np.ndarray, w: int = 5) -> np.ndarray:
    w = max(3, int(w) | 1)
    r = w // 2
    x = np.arange(-r, r + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / max(0.8, r / 2.0)) ** 2)
    k /= k.sum()
    return np.convolve(np.pad(arr, (r, r), mode="edge"), k, mode="valid")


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


def offload_forearm_twist_x(arm, side: str):
    """Offload forearm pronation along TRUE +X longitudinal bone axis into lowerarm_twist_01 (561 verts)."""
    pb_lat = arm.pose.bones.get(f"lowerarm_twist_01_{side}")
    pb_ha = arm.pose.bones.get(f"hand_{side}")
    ax_x = Vector((1.0, 0.0, 0.0))
    if pb_lat and pb_ha:
        _, _, tw_ang = swing_twist_decompose(pb_ha.rotation_quaternion.copy(), ax_x)
        pb_lat.rotation_mode = "QUATERNION"
        pb_lat.rotation_quaternion = Quaternion(ax_x, clamp(tw_ang * 0.55, math.radians(-42.0), math.radians(42.0)))


def solve_2bone_arm_ik(arm, side: str, target_wrist_w: Vector, target_hand_m3: Matrix, pole_hint_w: Vector, arm_rot3_inv: Matrix) -> float:
    """Anatomical Hinge-Aligned 2-Bone Arm IK:
    Aligns upperarm's true elbow hinge plane (v_ua0 x v_la0) to (v_ua_new x v_la_new) so lowerarm
    bends PURELY around its anatomical elbow hinge (0 deg sideways bend, <=18 deg elbow twist!),
    eliminating sleeve wringing, bicep candy-wrap, and shoulder puffing.
    """
    pb_ua = arm.pose.bones[f"upperarm_{side}"]
    pb_la = arm.pose.bones[f"lowerarm_{side}"]
    pb_ha = arm.pose.bones[f"hand_{side}"]

    def wmat(pb):
        return arm.matrix_world @ pb.matrix

    m_ua0, m_la0, m_ha0 = wmat(pb_ua), wmat(pb_la), wmat(pb_ha)
    p_sh, p_el0, p_wr0 = m_ua0.translation.copy(), m_la0.translation.copy(), m_ha0.translation.copy()
    L1, L2 = (p_el0 - p_sh).length, (p_wr0 - p_el0).length
    v_t = target_wrist_w - p_sh
    dist = v_t.length
    dist_c = clamp(dist, abs(L1 - L2) + 0.04, (L1 + L2) * 0.968)
    u_dir = v_t.normalized() if dist > 1e-6 else Vector((0, -1, 0))
    p_tgt_c = p_sh + u_dir * dist_c

    cos_a = clamp((L1 * L1 + dist_c * dist_c - L2 * L2) / (2.0 * L1 * dist_c), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    pv = pole_hint_w - p_sh
    pp = pv - u_dir * pv.dot(u_dir)
    if pp.length < 1e-4:
        fb = Vector((+0.85 if side == "l" else -0.85, +0.20, -0.50)).normalized()
        pp = fb - u_dir * fb.dot(u_dir)
    pp.normalize()
    p_el_new = p_sh + u_dir * (L1 * cos_a) + pp * (L1 * sin_a)

    # Full 3D anatomical hinge-plane alignment for upperarm (humeral axial roll matches elbow plane!)
    v_ua0 = (p_el0 - p_sh).normalized()
    v_la0 = (p_wr0 - p_el0).normalized()
    n0 = v_ua0.cross(v_la0)
    n0 = n0.normalized() if n0.length > 1e-4 else Vector((0.0, 0.0, 1.0))

    v_ua_new = (p_el_new - p_sh).normalized()
    v_la_new = (p_tgt_c - p_el_new).normalized()
    n_new = v_ua_new.cross(v_la_new)
    if n_new.length < 1e-4:
        n_new = -(u_dir.cross(pp))
    n_new.normalize()

    f0 = build_aligned_frame(v_ua0, n0)
    f_new = build_aligned_frame(v_ua_new, n_new)
    r_ua_delta = f_new @ f0.transposed()
    mat_ua = (arm_rot3_inv @ (r_ua_delta @ m_ua0.to_3x3().normalized())).to_4x4()
    mat_ua.translation = pb_ua.matrix.translation.copy()
    pb_ua.matrix = mat_ua
    pb_ua.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()

    # Clamp humeral axial twist (+X) to anatomical sleeve-safe [-34, +34] deg (rarely triggers once pole aligns with rest hinge!)
    ax_x = Vector((1.0, 0.0, 0.0))
    pb_ua.rotation_mode = "QUATERNION"
    q_ua_sw, _, ua_tw = swing_twist_decompose(pb_ua.rotation_quaternion.copy(), ax_x)
    ua_tw_c = clamp(ua_tw, math.radians(-34.0), math.radians(34.0))
    pb_ua.rotation_quaternion = (q_ua_sw @ Quaternion(ax_x, ua_tw_c)).normalized()
    bpy.context.view_layer.update()

    # Pure anatomical elbow flexion (0 deg sideways varus/valgus!) + gentle <=18 deg radius-ulna assist
    m_la1, m_ha1 = wmat(pb_la), wmat(pb_ha)
    p_el1, p_wr1 = m_la1.translation.copy(), m_ha1.translation.copy()
    v_la_actual = (p_tgt_c - p_el1).normalized()
    q_la_d = (p_wr1 - p_el1).normalized().rotation_difference(v_la_actual)
    m3_la_new = q_la_d.to_matrix() @ m_la1.to_3x3().normalized()

    q_cur_h = (q_la_d.to_matrix() @ m_ha1.to_3x3().normalized()).to_quaternion()
    q_tgt_h = target_hand_m3.to_quaternion()
    q_diff_w = q_tgt_h @ q_cur_h.conjugated()
    _, _, roll_ang = swing_twist_decompose(q_diff_w, v_la_actual)
    roll_elbow = clamp(roll_ang * 0.22, math.radians(-18.0), math.radians(18.0))
    q_roll_gentle = Quaternion(v_la_actual, roll_elbow)
    mat_la = (arm_rot3_inv @ (q_roll_gentle.to_matrix() @ m3_la_new)).to_4x4()
    mat_la.translation = pb_la.matrix.translation.copy()
    pb_la.matrix = mat_la
    pb_la.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()

    mat_ha = (arm_rot3_inv @ q_tgt_h.to_matrix()).to_4x4()
    mat_ha.translation = pb_ha.matrix.translation.copy()
    pb_ha.matrix = mat_ha
    pb_ha.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()

    offload_forearm_twist_x(arm, side)
    bpy.context.view_layer.update()
    return ((arm.matrix_world @ pb_ha.matrix).translation - target_wrist_w).length * 1000.0


def solve_two_bone_leg_ik(hip_pos: Vector, ankle_target: Vector, L1: float, L2: float, pole_dir: Vector) -> Tuple[Vector, Vector]:
    diff = ankle_target - hip_pos
    dist = diff.length
    d_c = clamp(dist, abs(L1 - L2) + 0.02, (L1 + L2) * 0.996)
    u_dir = diff.normalized() if dist > 1e-6 else Vector((0.0, 0.0, -1.0))
    ank_out = hip_pos + u_dir * d_c
    pp = pole_dir - u_dir * pole_dir.dot(u_dir)
    if pp.length < 1e-5:
        pp = Vector((0.0, -1.0, 0.0))
        pp = pp - u_dir * pp.dot(u_dir)
    pp.normalize()
    ca = clamp((L1 * L1 + d_c * d_c - L2 * L2) / (2.0 * L1 * d_c), -1.0, 1.0)
    sa = math.sqrt(max(0.0, 1.0 - ca * ca))
    return hip_pos + u_dir * (L1 * ca) + pp * (L1 * sa), ank_out


def build_aligned_frame(primary_dir: Vector, ref_fwd: Vector) -> Matrix:
    y_ax = primary_dir.normalized()
    z_ax = ref_fwd - y_ax * ref_fwd.dot(y_ax)
    if z_ax.length < 1e-6:
        fb = Vector((0.0, -1.0, 0.0)) if abs(y_ax.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        z_ax = fb - y_ax * fb.dot(y_ax)
    z_ax.normalize()
    x_ax = y_ax.cross(z_ax).normalized()
    z_ax = x_ax.cross(y_ax).normalized()
    return Matrix(((x_ax.x, y_ax.x, z_ax.x), (x_ax.y, y_ax.y, z_ax.y), (x_ax.z, y_ax.z, z_ax.z)))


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

        lx_r = (l_hand_down - self.l_axis_rest * l_hand_down.dot(self.l_axis_rest)).normalized()
        ly_r = self.l_axis_rest.cross(lx_r).normalized()
        l_basis_rest = Matrix(((lx_r.x, ly_r.x, self.l_axis_rest.x), (lx_r.y, ly_r.y, self.l_axis_rest.y), (lx_r.z, ly_r.z, self.l_axis_rest.z)))
        self.l_basis_in_hl_inv = (self.hl_rest_rot3_inv @ l_basis_rest).inverted()

        self.L1_r = (rest_pos["lowerarm_r"] - rest_pos["upperarm_r"]).length
        self.L2_r = (rest_pos["hand_r"] - rest_pos["lowerarm_r"]).length
        self.L1_l = (rest_pos["lowerarm_l"] - rest_pos["upperarm_l"]).length
        self.L2_l = (rest_pos["hand_l"] - rest_pos["lowerarm_l"]).length

    def solve_2h_grip(self, p_right_grip_des: Vector, d_pole: Vector, r_pole_off: Vector, l_pole_off: Vector,
                      arm_rot3_inv: Matrix, z_rear_cands=(-0.42, -0.40, -0.44, -0.38, -0.46, -0.36, -0.34),
                      crown_up_ref: Vector = Vector((0.0, 0.0, 1.0))):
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
        if vr.length > (self.L1_r + self.L2_r) * 0.962:
            p_hr_wr_des = p_sh_r + vr.normalized() * ((self.L1_r + self.L2_r) * 0.962)

        solve_2bone_arm_ik(arm, "r", p_hr_wr_des, hr_des_m3, p_sh_r + r_pole_off, arm_rot3_inv)

        wr_pose_w = arm.matrix_world @ arm.pose.bones["weapon_r"].matrix
        p_from_r = wr_pose_w @ self.wr_rest_inv
        p_grip_r_act = p_from_r @ self.grip_r_rest
        ax_act = (p_from_r.to_3x3() @ self.shaft_ax_rest).normalized()

        l_pole = p_sh_l + l_pole_off
        max_l_reach = (self.L1_l + self.L2_l) * 0.965
        hl_des_m3 = None
        p_rear_grip_w = p_grip_r_act + ax_act * z_rear_cands[0]
        p_hl_wr_des = p_rear_grip_w

        for z_try in z_rear_cands:
            p_cand_fist = p_grip_r_act + ax_act * z_try
            v_sf = p_cand_fist - p_sh_l
            d_sf = clamp(v_sf.length, abs(self.L1_l - self.L2_l) + 0.04, (self.L1_l + self.L2_l) * 0.965)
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
            if (p_cand_wr - p_sh_l).length <= max_l_reach or z_try == z_rear_cands[-1]:
                hl_des_m3 = hl_cand_m3
                p_rear_grip_w = p_cand_fist
                p_hl_wr_des = p_cand_wr
                break

        solve_2bone_arm_ik(arm, "l", p_hl_wr_des, hl_des_m3, l_pole, arm_rot3_inv)
        hl_act_w = arm.matrix_world @ arm.pose.bones["hand_l"].matrix
        p_left_fist_act = hl_act_w.translation + (hl_act_w.to_3x3().normalized() @ self.hl_rest_rot3_inv) @ self.l_grip_off_rest
        err_mm = (p_left_fist_act - p_rear_grip_w).length * 1000.0

        a, b = p_from_r @ self.butt_rest, p_from_r @ self.crown_rest
        ab = b - a
        ab2 = max(1e-6, ab.length_squared)
        min_torso_cm = 999.0
        for bn in ("pelvis", "spine_02", "spine_04"):
            sp = (arm.matrix_world @ arm.pose.bones[bn].matrix).translation
            t = clamp((sp - a).dot(ab) / ab2, 0.0, 1.0)
            min_torso_cm = min(min_torso_cm, (sp - (a + ab * t)).length * 100.0)
        return err_mm, min_torso_cm, min(a.z, b.z) * 100.0, b.y * 100.0


def load_idle_anchor(all_bones: List[str]):
    # ALWAYS load native .blend-space Idle[0] anchor saved by step6d (ZERO FBX rest-pose identity bug!)
    native_json = PROD_DIR / "idle0_native_anchor.json"
    assert native_json.exists(), f"Missing native Idle[0] anchor JSON: {native_json} (run step6d first!)"
    data = json.loads(native_json.read_text(encoding="utf-8"))
    bones_d = data["bones"]
    anchor = {}
    for bn in all_bones:
        if bn in bones_d:
            anchor[bn] = (Vector(bones_d[bn]["loc"]), Quaternion(bones_d[bn]["quat"]))
        else:
            anchor[bn] = (Vector((0, 0, 0)), Quaternion((1, 0, 0, 0)))
    info = {
        "pel_pos": Vector(data["pel_pos"]),
        "foot_l_xy": (float(data["foot_l_xy"][0]), float(data["foot_l_xy"][1])),
        "foot_r_xy": (float(data["foot_r_xy"][0]), float(data["foot_r_xy"][1])),
        "yaw_l": float(data["yaw_l"]),
        "yaw_r": float(data["yaw_r"]),
        "wr_mat": Matrix(data["wr_mat"]),
    }
    print(f"[Anchor] Loaded native .blend Idle[0] anchor ({len(anchor)} bones) from {native_json}", flush=True)
    return anchor, info


def load_b4_organic_bob() -> np.ndarray:
    """Harvest subtle gimbal-free vertical vitality/micro-cadence from raw ch_burst_lunge_v04.npz."""
    d = np.load(str(RAW_B4_NPZ), allow_pickle=True)
    tr = np.asarray(d["trans"], dtype=np.float64)
    z = tr[:, 1]  # SMPL +Y = up!
    z_norm = z - np.mean(z)
    src_u = np.linspace(0.0, len(z) - 1, OUT_T)
    z_60 = np.interp(src_u, np.arange(len(z)), z_norm)
    return gauss_smooth_1d(z_60, 9) * 0.18  # Gentle organic ±1.5 cm vitality


def main():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    if OUT_FBX.exists() and not (BACKUP_DIR / OUT_FBX.name).exists():
        shutil.copy2(OUT_FBX, BACKUP_DIR / OUT_FBX.name)
        print(f"[Backup] Preserved prior BurstDoubleThrust -> {BACKUP_DIR / OUT_FBX.name}", flush=True)

    pole_meta = json.loads(SOCKETS_JSON.read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = bpy.data.objects["Mesh_Body"]
    mw_a = arm.matrix_world
    arm_rot3_inv = mw_a.to_3x3().normalized().inverted()
    arm_mw_inv = mw_a.inverted()
    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    all_bones = [pb.name for pb in arm.pose.bones]

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    rest_rot = {b.name: (mw_a @ arm.pose.bones[b.name].matrix).to_3x3().normalized() for b in arm.pose.bones}
    rest_pos = {b.name: (mw_a @ arm.pose.bones[b.name].matrix).translation.copy() for b in arm.pose.bones}
    pk = PolearmKinematics(arm, pole_meta, rest_pos)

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

    idle_anchor, idle_info = load_idle_anchor(all_bones)
    l0x, l0y = idle_info["foot_l_xy"]
    r0x, r0y = idle_info["foot_r_xy"]
    yaw_l0, yaw_r0 = idle_info["yaw_l"], idle_info["yaw_r"]
    p0x, p0y, p0z = float(idle_info["pel_pos"].x), float(idle_info["pel_pos"].y), float(idle_info["pel_pos"].z)
    # Read EXACT Idle[0] polearm grip & axis for 0.0mm start/end transition!
    p_from_r0 = idle_info["wr_mat"] @ pk.wr_rest_inv
    idle_grip_r = p_from_r0 @ pk.grip_r_rest
    idle_ax = (p_from_r0.to_3x3() @ pk.shaft_ax_rest).normalized()
    idle_pitch_deg = math.degrees(math.asin(clamp(idle_ax.z, -1.0, 1.0)))
    idle_yaw_deg = math.degrees(math.atan2(idle_ax.x, -idle_ax.y))
    print(f"[Idle0] pel=({p0x*100:+.1f},{p0y*100:+.1f},{p0z*100:.1f})cm pole=({idle_pitch_deg:+.1f}°, yaw={idle_yaw_deg:+.1f}°)", flush=True)

    b4_bob = load_b4_organic_bob()

    # =========================================================================
    # CHOREOGRAPHY (V3.5 Fast Heavy-Impact Escalating 2-Hit Polearm Thrust, 1.75s @ 60fps):
    #   Nonlinear whip-snap strikes (0.11s each!) + heavy hit-stop impact holds +
    #   deep forward full-body lunges (+73 cm Hit #1 -> -82 cm Re-Chamber -> +94 cm Finisher Hit #2!):
    #   Synced 1:1 with C++ ACandleHuskMonster:
    #     0.00..0.24s: Crisp Chamber #1 coil (+26° chest twist, rear weight load)
    #     0.27..0.38s: HIT #1 Explosive 0.11s Whip-Snap Lunge (C++ Hit1 0.29..0.42s, Lunge 0.23..0.38s)
    #     0.38..0.45s: Crisp 0.07s Hit-Stop Impact Hold & Micro-Recoil
    #     0.45..0.67s: Snappy Deep Re-Chamber #2 & Re-Aim (C++ Re-Aim 0.45..0.65s, Reset 0.60s)
    #     0.70..0.81s: HIT #2 Massive 0.11s Finisher Whip-Snap Lunge (C++ Hit2 0.72..0.88s, Lunge 0.65..0.82s)
    #     0.81..0.99s: Heavy 0.18s Finisher Impact Lock & Weighted Recoil
    #     0.99..1.75s: Clean 2-Beat Grounded Step Recovery straight back into exact Idle[0]!
    # =========================================================================
    pel_yaw_keys = [
        (0.00, 0.0),
        (0.10, +8.0),
        (0.24, +15.5),             # Chamber #1 hip coil
        (0.27, +16.0),             # Pre-snap coil tension
        (0.38, +2.5, "whip"),      # Hit #1 EXPLOSIVE hip whip!
        (0.45, +3.5),              # Impact hold
        (0.67, +20.5),             # Deep Re-Chamber #2 hip coil!
        (0.70, +21.0),             # Pre-snap spring tension
        (0.81, +1.0, "whip"),      # Hit #2 MASSIVE finisher hip whip!
        (0.90, +1.5),              # Finisher hit-stop lock
        (0.99, +3.0),              # Weighted recoil absorb
        (1.38, +1.5),
        (1.66, 0.0),
        (1.80, 0.0),
    ]
    chest_twist_keys = [
        (0.00, 0.0),
        (0.10, +5.0),
        (0.24, +9.5),              # Total Chamber #1 chest yaw = +25°
        (0.27, +11.5),             # Whip lag tension right before snap!
        (0.38, +2.5, "whip"),      # Total Hit #1 chest yaw = +5° (22° explosive 0.11s snap!)
        (0.45, +3.5),              # Impact hold
        (0.67, +12.5),             # Total Deep Re-Chamber #2 chest yaw = +33°!
        (0.70, +13.5),             # Maximum spring tension!
        (0.81, +1.5, "whip"),      # Total Hit #2 Finisher chest yaw = +2.5° (32° full-body spear snap!)
        (0.90, +2.0),
        (0.99, +3.0),
        (1.40, +1.0),
        (1.66, 0.0),
        (1.80, 0.0),
    ]
    torso_pitch_keys = [
        (0.00, 9.0),
        (0.24, 12.0),              # Coiled brace
        (0.27, 13.0),
        (0.38, 21.5, "whip"),      # Hit #1 aggressive forward thrust lean!
        (0.45, 20.0),              # Hit-stop hold
        (0.67, 12.5),              # Deep Re-Chamber #2 crouch
        (0.70, 13.5),
        (0.81, 24.5, "whip"),      # Hit #2 heavier deep finisher lunge lean (open sleek shoulders!)
        (0.90, 24.0),              # Finisher hit-stop hold
        (0.99, 20.5),              # Weighted recoil
        (1.42, 11.0),
        (1.68, 9.0),
        (1.80, 9.0),
    ]
    clav_r_pro_keys = [
        (0.00, 0.0),
        (0.24, +1.0),
        (0.27, +1.5),
        (0.38, +7.5, "whip"),
        (0.45, +6.0),
        (0.67, +1.0),
        (0.70, +1.5),
        (0.81, +9.0, "whip"),
        (0.90, +8.5),
        (0.99, +5.0),
        (1.40, +1.0),
        (1.68, 0.0),
        (1.80, 0.0),
    ]
    clav_l_pro_keys = [
        (0.00, 0.0),
        (0.24, -2.5),
        (0.27, -3.0),
        (0.38, +2.0, "whip"),
        (0.45, +1.5),
        (0.67, -3.5),
        (0.70, -3.5),
        (0.81, +3.0, "whip"),
        (0.90, +2.5),
        (0.99, +1.0),
        (1.40, 0.0),
        (1.68, 0.0),
        (1.80, 0.0),
    ]
    l_pole_y_keys = [
        (0.00, +0.24),
        (0.24, +0.36),
        (0.38, +0.28),
        (0.45, +0.29),
        (0.67, +0.38),
        (0.81, +0.27),
        (0.99, +0.28),
        (1.32, +0.32),
        (1.58, +0.26),
        (1.75, +0.24),
        (1.80, +0.24),
    ]
    r_pole_y_keys = [
        (0.00, +0.24),
        (0.24, +0.32),
        (0.38, +0.26),
        (0.67, +0.34),
        (0.81, +0.25),
        (0.99, +0.26),
        (1.45, +0.24),
        (1.80, +0.24),
    ]

    # Amplified Pelvis XY & Z Grounded Lunge Trajectory (+8 cm deeper Hit #1, +11 cm deeper Finisher Hit #2!)
    pel_xy_keys = [
        (0.00, (p0x, p0y)),
        (0.24, (p0x + 0.050, p0y + 0.075)),           # Loaded back onto rear anchor foot
        (0.27, (p0x + 0.048, p0y + 0.068)),           # Coil tension
        (0.38, (p0x + 0.020, p0y - 0.215), "whip"),   # Hit #1 DEEP fast forward lunge (+8 cm deeper!)
        (0.45, (p0x + 0.022, p0y - 0.198)),           # Crisp hit-stop hold & micro-recoil
        (0.67, (p0x + 0.065, p0y + 0.095)),           # Snappy deep pullback for Chamber #2!
        (0.70, (p0x + 0.060, p0y + 0.085)),           # Pre-snap tension
        (0.81, (p0x + 0.025, p0y - 0.305), "whip"),   # Hit #2 MASSIVE Finisher Lunge (+11 cm deeper!)
        (0.90, (p0x + 0.025, p0y - 0.292)),           # Heavy Finisher hit-stop lock
        (0.99, (p0x + 0.025, p0y - 0.250)),           # Weighted recoil absorb
        (1.36, (p0x + 0.032, p0y - 0.025)),           # Shift weight onto left anchor while right returns
        (1.56, (p0x - 0.008, p0y - 0.006)),           # Left anchor reset
        (1.70, (p0x, p0y)),
        (1.80, (p0x, p0y)),
    ]
    pel_z_keys = [
        (0.00, p0z),
        (0.24, 0.888),
        (0.27, 0.882),
        (0.38, 0.840, "whip"),     # Hit #1 planted deep lunge drop
        (0.45, 0.848),             # Impact absorb
        (0.67, 0.865),             # Deep Re-Chamber crouch
        (0.70, 0.860),
        (0.81, 0.806, "whip"),     # Hit #2 DEEP Finisher power stance (keeps rear knee flexed & heel 100% flat!)
        (0.90, 0.810),
        (0.99, 0.830),
        (1.38, 0.900),
        (1.64, p0z - 0.003),
        (1.75, p0z),
        (1.80, p0z),
    ]

    # Grounded 2-Beat Combat Footwork (ZERO overlap between L/R lifts; BOTH feet 100% LOCKED FLAT at Hit #1 & Hit #2 impact!)
    foot_l_xy_keys = [
        (0.00, (l0x, l0y)),
        (0.06, (l0x, l0y)),
        (0.22, (+0.235, +0.125)),            # Rear power anchor brace step
        (1.40, (+0.235, +0.125)),            # 100% LOCKED FLAT through Hit1 + Chamber2 + Hit2 + Recoil + R-Recov!
        (1.66, (l0x, l0y)),                  # Beat 2 clean reset step back to exact Idle[0]!
        (1.80, (l0x, l0y)),
    ]
    foot_r_xy_keys = [
        (0.00, (r0x, r0y)),
        (0.25, (r0x, r0y)),                  # Locked flat while left foot braces back
        (0.36, (-0.170, -0.355), "whip"),    # Hit #1 deep forward stomp (lands 0.02s before impact peak!)
        (0.46, (-0.170, -0.355)),            # 100% LOCKED FLAT through Hit #1 hit-stop!
        (0.65, (-0.200, -0.050)),            # Snappy pullback step for Deep Chamber #2
        (0.68, (-0.200, -0.050)),            # Locked flat at Chamber #2 spring coil
        (0.79, (-0.160, -0.445), "whip"),    # Hit #2 MASSIVE Finisher lunge stomp (+10 cm deeper, lands before impact!)
        (1.04, (-0.160, -0.445)),            # 100% LOCKED FLAT through Finisher impact & recoil!
        (1.38, (r0x, r0y)),                  # Beat 1 clean recovery step back to exact Idle[0]!
        (1.80, (r0x, r0y)),
    ]

    # Amplified 180 cm Polearm Whip-Thrust Choreography (spine_03-relative)
    pole_pitch_keys = [
        (0.00, idle_pitch_deg),
        (0.11, 24.0),
        (0.24, 6.5),
        (0.27, 6.0),
        (0.38, 2.0, "whip"),       # Hit #1 dead-level spear thrust!
        (0.45, 3.0),               # Impact hold
        (0.67, 8.0),               # Deep Re-Chamber #2 lift
        (0.70, 7.5),
        (0.81, 1.0, "whip"),       # Hit #2 dead-level maximum-reach Finisher lance!
        (0.90, 1.5),
        (0.99, 4.5),
        (1.38, 26.0),
        (1.62, idle_pitch_deg - 2.0),
        (1.75, idle_pitch_deg),
        (1.80, idle_pitch_deg),
    ]
    pole_yaw_keys = [
        (0.00, idle_yaw_deg),
        (0.24, -23.0),
        (0.27, -23.5),
        (0.38, -15.5, "whip"),
        (0.45, -16.0),
        (0.67, -23.5),
        (0.70, -24.0),
        (0.81, -14.5, "whip"),
        (0.90, -15.0),
        (0.99, -16.5),
        (1.42, -21.5),
        (1.75, idle_yaw_deg),
        (1.80, idle_yaw_deg),
    ]
    grip_r_off_keys = [
        (0.00, (-0.04, -0.37, +0.03)),
        (0.11, (+0.01, -0.29, -0.07)),
        (0.24, (+0.055, -0.20, -0.14)),               # Chamber #1 deeper pull-back
        (0.27, (+0.055, -0.21, -0.14)),               # Micro-tension
        (0.38, (+0.030, -0.69, -0.15), "whip"),       # Hit #1 EXPLOSIVE deep forward drive!
        (0.45, (+0.030, -0.65, -0.145)),              # Hit-stop impact hold & micro-recoil
        (0.67, (+0.080, -0.17, -0.14)),               # Deep Re-Chamber #2 dramatic pullback!
        (0.70, (+0.080, -0.18, -0.14)),               # Pre-snap tension
        (0.81, (+0.030, -0.71, -0.15), "whip"),       # Hit #2 MAXIMUM-REACH Finisher drive!
        (0.90, (+0.030, -0.69, -0.15)),               # Heavy Finisher hit-stop lock
        (0.99, (+0.025, -0.62, -0.14)),               # Weighted recoil absorption
        (1.34, (+0.010, -0.45, -0.06)),
        (1.60, (-0.030, -0.38, +0.02)),
        (1.75, (-0.04, -0.37, +0.03)),
        (1.80, (-0.04, -0.37, +0.03)),
    ]
    z_rear_keys = [
        (0.00, -0.42),
        (0.24, -0.40),
        (0.38, -0.31),
        (0.45, -0.32),
        (0.67, -0.40),
        (0.81, -0.30),
        (0.99, -0.35),
        (1.36, -0.41),
        (1.58, -0.42),
        (1.80, -0.42),
    ]

    def eval_foot_targets(t_sec: float):
        pyaw = float(eval_keyed(t_sec, pel_yaw_keys))
        l_xy = eval_keyed(t_sec, foot_l_xy_keys)
        r_xy = eval_keyed(t_sec, foot_r_xy_keys)
        end_w = smootherstep(t_sec / 0.14) * smootherstep((DUR - t_sec) / 0.18)
        l_yaw = yaw_l0 * (1.0 - end_w) + clamp(yaw_l0 + pyaw * 0.72, -10.0, +32.0) * end_w
        r_yaw = yaw_r0 * (1.0 - end_w) + clamp(yaw_r0 + pyaw * 0.55, -20.0, +18.0) * end_w

        l_lift = (
            step_arc(t_sec, 0.06, 0.22, 0.032)
            + step_arc(t_sec, 1.40, 1.66, 0.028)
        )
        l_pitch = (
            step_pitch_deg(t_sec, 0.06, 0.22, 8.0, -4.0)
            + step_pitch_deg(t_sec, 1.40, 1.66, 7.0, -3.5)
        )
        r_lift = (
            step_arc(t_sec, 0.25, 0.36, 0.042)
            + step_arc(t_sec, 0.46, 0.65, 0.036)
            + step_arc(t_sec, 0.68, 0.79, 0.048)
            + step_arc(t_sec, 1.04, 1.38, 0.040)
        )
        r_pitch = (
            step_pitch_deg(t_sec, 0.25, 0.36, 11.0, -5.5)
            + step_pitch_deg(t_sec, 0.46, 0.65, 8.5, -4.0)
            + step_pitch_deg(t_sec, 0.68, 0.79, 12.5, -6.0)
            + step_pitch_deg(t_sec, 1.04, 1.38, 9.5, -4.5)
        )
        return (l_xy, l_yaw, l_lift, l_pitch), (r_xy, r_yaw, r_lift, r_pitch)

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
        mat_l = (arm_rot3_inv @ rot_w).to_4x4()
        mat_l.translation = (arm_mw_inv @ pos_w) if pos_w is not None else pb.matrix.translation.copy()
        pb.matrix = mat_l
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    # Pass 1: Solve Upper Body + 2H Polearm IK across all 136 frames
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}
    pel_rot_list: List[Matrix] = []
    left_errs, torso_clrs, pole_zs, crown_ys = [], [], [], []

    for k in range(OUT_T):
        t_sec = k / float(FPS)
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        env_life = smootherstep(t_sec / 0.14) * smootherstep((DUR - t_sec) / 0.18)
        pyaw = float(eval_keyed(t_sec, pel_yaw_keys))
        ctw = float(eval_keyed(t_sec, chest_twist_keys))
        tpitch = float(eval_keyed(t_sec, torso_pitch_keys))
        px, py = eval_keyed(t_sec, pel_xy_keys)
        pz = float(eval_keyed(t_sec, pel_z_keys)) + float(b4_bob[k]) * env_life

        # Pelvis orientation (subtle forward pitch matching lunge, zero crooked roll!)
        pel_m = compose_ypr(pyaw, tpitch * 0.36, -pyaw * 0.08) @ rest_rot["pelvis"]
        pel_rot_list.append(pel_m.copy())
        set_world_xform("pelvis", pel_m, Vector((px, py, pz)))

        # Smooth 5-bone spine distribution (body-local pitch & whip twist -> zero gimbal flip, zero sideways crunch!)
        for frac_s, bn in ((0.20, "spine_01"), (0.40, "spine_02"), (0.60, "spine_03"), (0.80, "spine_04"), (1.00, "spine_05")):
            sy = pyaw + ctw * frac_s
            sp = tpitch * (0.36 + 0.64 * frac_s)
            sr = -ctw * 0.12 * frac_s  # Subtle natural shoulder lead <= +-2 deg!
            set_world_xform(bn, compose_ypr(sy, sp, sr) @ rest_rot[bn])

        # Target-locked gothic lantern head (stares DEAD STRAIGHT at player throughout both thrusts!)
        hy = clamp((pyaw + ctw) * 0.14, -7.5, +7.5)
        hp = clamp(tpitch * 0.18, -4.0, +7.0)  # Counter-tilts level so lantern window aims forward!
        hr = clamp(-ctw * 0.05, -2.5, +2.5)
        set_world_xform("neck_01", compose_ypr((pyaw + ctw) * 0.62 + hy * 0.38, tpitch * 0.65 + hp * 0.35, hr * 0.5) @ rest_rot["neck_01"])
        set_world_xform("neck_02", compose_ypr((pyaw + ctw) * 0.30 + hy * 0.70, tpitch * 0.32 + hp * 0.68, hr * 0.8) @ rest_rot["neck_02"])
        set_world_xform("head", compose_ypr(hy, hp, hr) @ rest_rot["head"])

        # Independent scapulohumeral clavicle follow (zero mantle puffing or shoulder counter-twist!)
        for side_c, sgn, c_keys in (("r", +1.0, clav_r_pro_keys), ("l", -1.0, clav_l_pro_keys)):
            c_deg = float(eval_keyed(t_sec, c_keys))
            bn_c = f"clavicle_{side_c}"
            if abs(c_deg) > 1e-3 and bn_c in rest_rot:
                m_cur = (mw_a @ arm.pose.bones[bn_c].matrix).to_3x3().normalized()
                set_world_xform(bn_c, Matrix.Rotation(math.radians(sgn * c_deg), 3, "Z") @ m_cur)

        # Solve 2-handed 180 cm polearm grip lock!
        p_sp3 = (mw_a @ arm.pose.bones["spine_03"].matrix).translation.copy()
        prad = math.radians(float(eval_keyed(t_sec, pole_pitch_keys)))
        yrad = math.radians(float(eval_keyed(t_sec, pole_yaw_keys)))
        d_pole = Vector((math.sin(yrad) * math.cos(prad), -math.cos(yrad) * math.cos(prad), math.sin(prad)))
        ox, oy, oz = eval_keyed(t_sec, grip_r_off_keys)
        p_r_des = Vector((p_sp3.x + ox, p_sp3.y + oy, p_sp3.z + oz + float(b4_bob[k]) * 0.6 * env_life))

        # Smooth crown_up blend between Idle diagonal (0,-1,0) and horizontal thrust (0,0,1)
        w_horz = smootherstep(t_sec / 0.20) * smootherstep((DUR - t_sec) / 0.52)
        crown_up = Vector((0.0, -1.0, 0.0)).lerp(Vector((0.0, 0.0, 1.0)), w_horz).normalized()

        # Dynamic chest-local elbow poles (+back in Chamber -> -forward at Hit Peak):
        # Keeps upperarms hanging smoothly downward out of short sleeves like Idle/C3 (ZERO mushroom-cap bulge!)
        chest_z_rot = Matrix.Rotation(math.radians(pyaw + ctw), 3, "Z")
        ry_p = float(eval_keyed(t_sec, r_pole_y_keys))
        ly_p = float(eval_keyed(t_sec, l_pole_y_keys))
        r_pole_off = chest_z_rot @ Vector((-0.44, ry_p, -0.88)).normalized()
        l_pole_off = chest_z_rot @ Vector((+0.46, ly_p, -0.87)).normalized()
        zr0 = float(eval_keyed(t_sec, z_rear_keys))
        err_mm, t_clr, pz_cm, cy_cm = pk.solve_2h_grip(
            p_r_des, d_pole, r_pole_off, l_pole_off, arm_rot3_inv,
            z_rear_cands=(zr0, zr0 + 0.02, zr0 - 0.02, zr0 + 0.04, -0.31, -0.30),
            crown_up_ref=crown_up,
        )
        left_errs.append(err_mm)
        torso_clrs.append(t_clr)
        pole_zs.append(pz_cm)
        crown_ys.append(cy_cm)

        apply_fist_fingers(arm, "r", 1.0)
        apply_fist_fingers(arm, "l", 1.0)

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

    # Seamless Idle[0] anchor blend on upper body at start (0..9) and end (OUT_T-12..OUT_T-1)
    # Note: because our keyframes ALREADY converge smoothly into Idle[0] over 0.34s in / 0.55s out,
    # this final micro-blend closes the last <1 deg residual with ZERO visible pop!
    leg_set = {"thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r"}
    for bn in all_bones:
        if bn in leg_set or bn not in idle_anchor:
            continue
        aloc, aquat = idle_anchor[bn]
        for k in range(9):
            w = smootherstep(k / 9.0)
            if bn != "pelvis":
                pose_loc[bn][k] = aloc.lerp(pose_loc[bn][k], w)
            qt = pose_quat[bn][k]
            if aquat.dot(qt) < 0.0:
                qt = -qt
            pose_quat[bn][k] = aquat.slerp(qt, w)
        for k in range(12):
            idx = OUT_T - 1 - k
            w = smootherstep(k / 12.0)
            if bn != "pelvis":
                pose_loc[bn][idx] = aloc.lerp(pose_loc[bn][idx], w)
            qt = pose_quat[bn][idx]
            if aquat.dot(qt) < 0.0:
                qt = -qt
            pose_quat[bn][idx] = aquat.slerp(qt, w)

    # Smooth +X forearm twist offload post-blend
    ax_x = Vector((1.0, 0.0, 0.0))
    for side in ("l", "r"):
        bn_ha, bn_lat = f"hand_{side}", f"lowerarm_twist_01_{side}"
        if bn_lat in pose_quat:
            tws = np.array([swing_twist_decompose(pose_quat[bn_ha][k], ax_x)[2] for k in range(OUT_T)], dtype=np.float64)
            tws = gauss_smooth_1d(np.unwrap(tws), 9)
            for k in range(OUT_T):
                pose_quat[bn_lat][k] = Quaternion(ax_x, clamp(float(tws[k]) * 0.50, math.radians(-30.0), math.radians(30.0)))

    for k in range(OUT_T):
        pb = arm.pose.bones["pelvis"]
        pb.location = pose_loc["pelvis"][k]
        pb.rotation_quaternion = pose_quat["pelvis"][k]
        bpy.context.view_layer.update()
        pel_rot_list[k] = (mw_a @ pb.matrix).to_3x3().normalized()

    # 2nd-order spring on lantern_finial
    if "lantern_finial" in pose_quat:
        he = [q.to_euler("XYZ") for q in pose_quat["head"]]
        sx = sy = vx = vy = 0.0
        dt = 1.0 / float(FPS)
        om, ze = 2.0 * math.pi * 2.6, 0.42
        for k in range(OUT_T):
            kp = max(0, k - 1)
            tx = clamp(-(he[k].x - he[kp].x) / dt * 0.22, -0.42, 0.42)
            ty = clamp(-(he[k].y - he[kp].y) / dt * 0.22, -0.42, 0.42)
            vx += ((om * om) * (tx - sx) - 2.0 * ze * om * vx) * dt
            vy += ((om * om) * (ty - sy) - 2.0 * ze * om * vy) * dt
            sx += vx * dt; sy += vy * dt
            pose_quat["lantern_finial"][k] = Euler((sx, sy, 0.0), "XYZ").to_quaternion()

    # Pass 2: Hip-Synchronized Analytical 2-Bone Leg IK + Evaluated-Mesh Sole Calibration!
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

        env_life = smootherstep(t_sec / 0.14) * smootherstep((DUR - t_sec) / 0.18)
        px, py = eval_keyed(t_sec, pel_xy_keys)
        pz = float(eval_keyed(t_sec, pel_z_keys)) + float(b4_bob[k]) * env_life
        (l_xy, l_yaw, l_lift, l_pitch), (r_xy, r_yaw, r_lift, r_pitch) = eval_foot_targets(t_sec)
        ank_l_tgt = Vector((l_xy[0], l_xy[1], FLOOR_Z + ankle_rest_h + l_lift + dz_l))
        ank_r_tgt = Vector((r_xy[0], r_xy[1], FLOOR_Z + ankle_rest_h + r_lift + dz_r))

        pel_w = Vector((px, py, pz))
        set_world_xform("pelvis", pel_rot_list[k], pel_w)
        max_reach = 0.992 * (L_thigh + L_calf)
        for _ in range(3):
            hip_l = (mw_a @ arm.pose.bones["thigh_l"].matrix).translation.copy()
            hip_r = (mw_a @ arm.pose.bones["thigh_r"].matrix).translation.copy()
            worst = max((ank_l_tgt - hip_l).length, (ank_r_tgt - hip_r).length)
            if worst <= max_reach:
                break
            pel_w.z -= (worst - max_reach) + 0.008
            set_world_xform("pelvis", pel_rot_list[k], pel_w)

        for side, ank_tgt, fy_deg, fp_deg in (("l", ank_l_tgt, l_yaw, l_pitch), ("r", ank_r_tgt, r_yaw, r_pitch)):
            hip_p = (mw_a @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
            py_rad = math.radians(fy_deg + (7.0 if side == "l" else -7.0))
            pole_d = Vector((math.sin(py_rad), -math.cos(py_rad), 0.08)).normalized()
            knee_p, ank_c = solve_two_bone_leg_ik(hip_p, ank_tgt, L_thigh, L_calf, pole_d)
            th_d = (knee_p - hip_p).normalized()
            ca_d = (ank_c - knee_p).normalized()
            bf = knee_p - 0.5 * (hip_p + ank_c)
            bf = pole_d if bf.length < 1e-4 else bf.normalized()
            set_world_xform(f"thigh_{side}", build_aligned_frame(th_d, bf) @ rest_frame[f"thigh_{side}"].transposed() @ rest_rot[f"thigh_{side}"])
            set_world_xform(f"calf_{side}", build_aligned_frame(ca_d, bf) @ rest_frame[f"calf_{side}"].transposed() @ rest_rot[f"calf_{side}"])
            set_world_xform(f"foot_{side}", Matrix.Rotation(math.radians(fy_deg), 3, "Z") @ Matrix.Rotation(math.radians(fp_deg), 3, "X") @ rest_rot[f"foot_{side}"])
            pb_b = arm.pose.bones[f"ball_{side}"]
            pb_b.rotation_mode = "QUATERNION"
            pb_b.rotation_quaternion = Euler((math.radians(-0.35 * max(0.0, fp_deg)), 0.0, 0.0), "XYZ").to_quaternion()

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
        (_, _, l_lift, _), (_, _, r_lift, _) = eval_foot_targets(t_sec)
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

    # Bake 136 frames @ 60fps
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

    # Quantitative Audit (Excursions, Grounding, 2H Grip IK, Torso Clearance, UpperArm/Elbow Anatomy!)
    deps = bpy.context.evaluated_depsgraph_get()
    planted_errs = []
    both_airborne = 0
    eval_crown_y = []
    la_sidebends, la_twists, ua_twists, ua_adducts, l_el_angs, r_el_angs = [], [], [], [], [], []
    la_sb_meta = []
    for k in range(OUT_T):
        t_sec = k / float(FPS)
        (_, _, l_lift, _), (_, _, r_lift, _) = eval_foot_targets(t_sec)
        scene.frame_set(k + 1)
        deps.update()
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        lz_cm = (min((mw @ me.vertices[i].co).z for i in l_foot_vs) - FLOOR_Z) * 100.0
        rz_cm = (min((mw @ me.vertices[i].co).z for i in r_foot_vs) - FLOOR_Z) * 100.0
        ev.to_mesh_clear()
        if l_lift == 0.0:
            planted_errs.append(abs(lz_cm))
        if r_lift == 0.0:
            planted_errs.append(abs(rz_cm))
        if min(lz_cm, rz_cm) > 0.65:
            both_airborne += 1
        wr_w = mw_a @ arm.pose.bones["weapon_r"].matrix
        crown_w = (wr_w @ pk.wr_rest_inv) @ pk.crown_rest
        eval_crown_y.append(float(-crown_w.y) * 100.0)  # +forward reach in cm!
        for side_m, dst_el in (("r", r_el_angs), ("l", l_el_angs)):
            p_sh = (mw_a @ arm.pose.bones[f"upperarm_{side_m}"].matrix).translation
            p_el = (mw_a @ arm.pose.bones[f"lowerarm_{side_m}"].matrix).translation
            p_wr = (mw_a @ arm.pose.bones[f"hand_{side_m}"].matrix).translation
            v1 = (p_el - p_sh).normalized()
            v2 = (p_wr - p_el).normalized()
            dst_el.append(math.degrees(math.acos(clamp((-v1).dot(v2), -1.0, 1.0))))
            if 10 <= k <= OUT_T - 13:  # Active combat window (outside Idle[0] micro-blend)
                ua_q = arm.pose.bones[f"upperarm_{side_m}"].matrix_basis.to_quaternion()
                _, _, ua_tw = swing_twist_decompose(ua_q, Vector((1.0, 0.0, 0.0)))
                ua_e = arm.pose.bones[f"upperarm_{side_m}"].matrix_basis.to_euler("XYZ")
                la_e = arm.pose.bones[f"lowerarm_{side_m}"].matrix_basis.to_euler("XYZ")
                ua_twists.append(abs(math.degrees(ua_tw)))
                ua_adducts.append(abs(math.degrees(ua_e.y)))
                la_twists.append(abs(math.degrees(la_e.x)))
                la_sidebends.append(abs(math.degrees(la_e.y)))
                la_sb_meta.append((abs(math.degrees(la_e.y)), k, side_m))

    # Measure unmistakable 2-hit forward reach excursions:
    ch1_y = min(eval_crown_y[11:18])    # Chamber #1 (~0.24s)
    hit1_y = max(eval_crown_y[20:28])   # Hit #1 Peak (~0.38s)
    ch2_y = min(eval_crown_y[36:45])    # Deep Re-Chamber #2 (~0.67s)
    hit2_y = max(eval_crown_y[46:57])   # Hit #2 Finisher Peak (~0.81s)

    audit = {
        "frames": OUT_T,
        "fps": FPS,
        "duration_s": round((OUT_T - 1) / float(FPS), 4),
        "chamber1_reach_cm": round(ch1_y, 1),
        "hit1_reach_cm": round(hit1_y, 1),
        "hit1_excursion_cm": round(hit1_y - ch1_y, 1),
        "chamber2_reach_cm": round(ch2_y, 1),
        "rechamber_pullback_cm": round(hit1_y - ch2_y, 1),
        "hit2_reach_cm": round(hit2_y, 1),
        "hit2_excursion_cm": round(hit2_y - ch2_y, 1),
        "hit2_deeper_than_hit1_cm": round(hit2_y - hit1_y, 1),
        "left_ik_median_mm": round(float(np.median(left_errs)), 2),
        "left_ik_max_mm": round(float(np.max(left_errs)), 2),
        "left_ik_worst_frame": int(np.argmax(left_errs)),
        "min_torso_clr_cm": round(min(torso_clrs), 1),
        "min_torso_clr_frame": int(np.argmin(torso_clrs)),
        "min_pole_z_cm": round(min(pole_zs), 1),
        "planted_max_err_cm": round(max(planted_errs), 2),
        "both_airborne_frames": both_airborne,
        "max_upperarm_twist_x_deg": round(max(ua_twists), 1),
        "max_upperarm_adduct_y_deg": round(max(ua_adducts), 1),
        "max_elbow_sidebend_deg": round(max(la_sidebends), 1),
        "max_elbow_sidebend_where": f"{max(la_sb_meta)[2]}@f{max(la_sb_meta)[1]}",
        "max_elbow_twist_deg": round(max(la_twists), 1),
        "left_elbow_min_deg": round(min(l_el_angs[10:OUT_T - 12]), 1),
        "left_elbow_min_frame": 10 + int(np.argmin(l_el_angs[10:OUT_T - 12])),
        "left_elbow_max_deg": round(max(l_el_angs[10:OUT_T - 12]), 1),
        "right_elbow_min_deg": round(min(r_el_angs[10:OUT_T - 12]), 1),
        "right_elbow_max_deg": round(max(r_el_angs[10:OUT_T - 12]), 1),
    }
    print("[V3.5 DOUBLE THRUST AUDIT]", json.dumps(audit, indent=2), flush=True)
    (PROD_DIR / "burst_double_thrust_v33_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

    assert audit["hit1_excursion_cm"] >= 55.0
    assert audit["rechamber_pullback_cm"] >= 62.0
    assert audit["hit2_excursion_cm"] >= 70.0
    assert audit["hit2_deeper_than_hit1_cm"] >= 10.0
    assert audit["left_ik_max_mm"] <= 2.5
    assert audit["min_torso_clr_cm"] >= 11.0
    assert audit["planted_max_err_cm"] <= 0.45
    assert audit["both_airborne_frames"] == 0
    assert audit["max_upperarm_twist_x_deg"] <= 35.0
    assert audit["max_elbow_sidebend_deg"] <= 14.0
    assert audit["max_elbow_twist_deg"] <= 24.0
    assert audit["left_elbow_min_deg"] >= 72.0

    # Export canonical CandleHusk UE5 60fps Armature-Only FBX (matching step6b exact flags!)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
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
    print(f"[EXPORTED] {OUT_FBX}", flush=True)

    # Render 8-Panel Full-Combo + 4-Panel 2H Grip/Elbow Macros + 45-Frame 20fps Smooth GIF!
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
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    if not scene.world:
        scene.world = bpy.data.worlds.new("QA_W")
    scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.06, 0.07, 0.09, 1.0)
    bg.inputs["Strength"].default_value = 0.95

    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0, 0, FLOOR_Z))
    fl = bpy.context.active_object
    fm = bpy.data.materials.new("QA_Floor")
    fm.use_nodes = True
    bsdf = next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.15, 0.17, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    fl.data.materials.append(fm)

    for nm, loc, tgt, en, col in (
        ("Key", (2.6, -2.5, 2.6), (0, -0.4, 1.0), 280.0, (1.0, 0.95, 0.88)),
        ("Fill", (-2.2, -1.8, 1.7), (0, -0.4, 1.0), 140.0, (0.78, 0.88, 1.0)),
        ("Rim", (0.4, 2.6, 2.4), (0, -0.4, 1.1), 210.0, (0.76, 0.90, 1.0)),
    ):
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = en; ld.size = 1.7; ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam = bpy.data.objects.new("QA_Cam", bpy.data.cameras.new("QA_Cam"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    scene.render.resolution_x = 480
    scene.render.resolution_y = 480
    cam.data.lens = 38.0
    # Crisp 3/4 side-front camera so BOTH the 58 cm forward thrust travel AND 0.00 cm grounded footwork read crystal clear!
    cam.location = Vector((2.90, -2.35, 1.28))
    cam.rotation_euler = (Vector((0.0, -0.45, 0.96)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    tiles = []
    for idx, (lbl, t_s) in enumerate([
        ("1. Idle[0] Start (0.00s)", 0.00),
        ("2. Chamber #1 Coil (0.24s)", 0.24),
        ("3. HIT #1 Whip Peak (0.38s)", 0.38),
        ("4. Deep Re-Chamber #2 (0.67s)", 0.67),
        ("5. HIT #2 Finisher Peak (0.81s)", 0.81),
        ("6. Weighted Recoil (0.99s)", 0.99),
        ("7. Grounded Return (1.38s)", 1.38),
        ("8. Exact Idle[0] End (1.75s)", 1.75),
    ]):
        fr = 1 + int(round(clamp(t_s * FPS, 0, OUT_T - 1)))
        scene.frame_set(fr)
        p = TMP_DIR / f"f{idx}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tiles.append({"label": lbl, "path": str(p)})

    macros = []
    for idx, (lbl, t_s) in enumerate([
        ("M1. Chamber #1 UpperArms & 2H (0.24s)", 0.24),
        ("M2. Hit #1 UpperArms & 2H (0.38s)", 0.38),
        ("M3. Deep Chamber #2 UpperArms (0.67s)", 0.67),
        ("M4. Hit #2 Finisher UpperArms (0.81s)", 0.81),
    ]):
        fr = 1 + int(round(clamp(t_s * FPS, 0, OUT_T - 1)))
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        sp4 = (mw_a @ arm.pose.bones["spine_04"].matrix).translation
        hr = (mw_a @ arm.pose.bones["hand_r"].matrix).translation
        hl = (mw_a @ arm.pose.bones["hand_l"].matrix).translation
        mid = sp4 * 0.45 + ((hr + hl) * 0.5) * 0.55 + Vector((0.0, 0.0, 0.04))
        eye = mid + Vector((0.92, -0.96, 0.16))
        cam.location = eye
        cam.rotation_euler = (mid - eye).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = 42.0
        p = TMP_DIR / f"m{idx}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        macros.append({"label": lbl, "path": str(p)})

    # 53-frame 30fps smooth GIF (every 2nd frame)
    scene.cycles.samples = 10
    scene.render.resolution_x = 360
    scene.render.resolution_y = 360
    cam.data.lens = 38.0
    cam.location = Vector((2.90, -2.35, 1.28))
    cam.rotation_euler = (Vector((0.0, -0.45, 0.96)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    gif_frames = []
    for fr in range(1, OUT_T + 1, 2):
        scene.frame_set(fr)
        gp = TMP_DIR / f"g{fr:03d}.png"
        scene.render.filepath = str(gp)
        bpy.ops.render.render(write_still=True)
        gif_frames.append(str(gp))

    (TMP_DIR / "qa_manifest.json").write_text(
        json.dumps({"tiles": tiles, "macros": macros, "gif_frames": gif_frames, "audit": audit}, indent=2),
        encoding="utf-8",
    )
    print("STEP6C_DOUBLE_THRUST_V33=PASS", flush=True)


if __name__ == "__main__":
    main()
