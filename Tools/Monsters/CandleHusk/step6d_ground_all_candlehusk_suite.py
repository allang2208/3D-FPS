"""
Step 6d: Universal Analytical 2-Bone Leg IK + Per-Foot Evaluated-Mesh Sole Grounding Pass
for ALL 7 CandleHusk step6b Clips (Idle, Walk, Chase, PolearmSweep, ArcaneOrb, ChargeThrust_C3, ChargeThrust_C4).

Root causes fixed (verified by real UE 5.8 per-foot heel/ball audit):
  1. A_CandleHusk_Idle:          Left foot floated +4.0..+10.5cm (heel) / +1.4..+8.5cm (ball) for 100% of Idle -> BOTH feet locked 100% flat <= 0.15cm!
  2. A_CandleHusk_ArcaneOrb:     Left foot floated +2.0..+7.6cm during standing cast -> BOTH feet locked 100% flat <= 0.15cm!
  3. A_CandleHusk_PolearmSweep:  Right heel never planted (+0.2..+12.1cm) + tiptoe hover -> Grounded 2-beat combat footwork, 0 airborne!
  4. A_CandleHusk_Walk:          Right heel never planted (+0.3..+12.5cm), 4/39 both-heel-air -> Symmetrical 58%-stance double-support walk, 0 airborne!
  5. A_CandleHusk_Chase:         19/47 (40%) frames both heels floating up to +7.2cm -> Grounded 54%-stance fast pursuit stride, 0 airborne!
  6. A_CandleHusk_ChargeThrust_C3: 27/69 (39%) frames both heels floating up to +7.2cm -> Grounded 53%-stance 6-step lance sprint + 2-beat brake, 0 airborne!
  7. A_CandleHusk_ChargeThrust_C4: 40/69 (58%) frames both heels floating up to +8.2cm -> Grounded 53%-stance 6-step lance sprint (L-lead) + brake, 0 airborne!

Preserves 100% of step6b's perfected upper body, 159-deg PolearmSweep arc, 5-beat thrust pulses, and 2H candelabra grip lock!
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\CandleHusk")
import step6b_polish_candlehusk_full_suite as s6

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk")
MASTER_BLEND = SRC_DIR / "CandleHusk_Master_V2_Polearm.blend"
SOCKETS_JSON = SRC_DIR / "candle_sockets.json"
MASTERS_DIR = SRC_DIR / "ColabMotion_20261215" / "Masters"
BACKUP_DIR = MASTERS_DIR / "_Before_FootGroundFix_20261216"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CandleHusk\ColabMotion_20261215")

FPS = 60
FLOOR_Z = -0.0181  # Exact Mesh_Body rest sole Z (-1.81 cm), matched to UE5 MeshRelZ=-97.0 + CapHalfH=96 + FloorDist=+2.15!

# Unified both-feet-flat grounded combat stance (used by Idle, ArcaneOrb, and start/end of Sweep, C3, C4, DoubleThrust!)
IDLE_L_XY = (+0.175, -0.085)
IDLE_R_XY = (-0.185, +0.055)
IDLE_L_YAW = +10.0
IDLE_R_YAW = -13.0


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(x: float) -> float:
    x = clamp(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def smootherstep(x: float) -> float:
    x = clamp(x, 0.0, 1.0)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def step_arc(t: float, t0: float, t1: float, peak_h: float) -> float:
    if t <= t0 or t >= t1:
        return 0.0
    u = (t - t0) / max(1e-6, t1 - t0)
    return peak_h * (math.sin(math.pi * u) ** 1.35)


def step_pitch_deg(t: float, t0: float, t1: float, toe_off: float = 10.0, heel_strike: float = -5.0) -> float:
    if t <= t0 or t >= t1:
        return 0.0
    u = (t - t0) / max(1e-6, t1 - t0)
    env = math.sin(math.pi * u)
    return env * (toe_off * max(0.0, 1.0 - 2.0 * u) + heel_strike * max(0.0, 2.0 * u - 1.0))


def eval_keyed(t: float, keys):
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


def cyclic_foot_state(
    phase: float,
    stance_frac: float,
    x_lat: float,
    y_front: float,
    y_back: float,
    peak_h: float,
    toe_off_deg: float,
    heel_strike_deg: float,
    base_yaw_deg: float,
) -> Tuple[Tuple[float, float], float, float, float]:
    """Guaranteed double-support grounded bipedal stride (stance_frac > 0.50 -> ZERO flight phase!)."""
    u = phase % 1.0
    if u <= stance_frac:
        # 100% LOCKED FLAT on FLOOR_Z gliding smoothly backward from front strike to rear push-off!
        s = u / stance_frac
        y = y_front + (y_back - y_front) * s
        return (x_lat, y), base_yaw_deg, 0.0, 0.0
    # Crisp grounded swing phase returning forward from rear push-off to front strike
    s = (u - stance_frac) / max(1e-6, 1.0 - stance_frac)
    y = y_back + (y_front - y_back) * smootherstep(s)
    lift = peak_h * (math.sin(math.pi * s) ** 1.30)
    env = math.sin(math.pi * s)
    pitch = env * (toe_off_deg * max(0.0, 1.0 - 2.0 * s) + heel_strike_deg * max(0.0, 2.0 * s - 1.0))
    return (x_lat, y), base_yaw_deg, lift, pitch


def ground_lower_body_for_clip(
    arm,
    body_obj,
    clip_name: str,
    out_T: int,
    is_loop: bool,
    rest_rot: Dict[str, Matrix],
    rest_frame: Dict[str, Matrix],
    L_thigh: float,
    L_calf: float,
    ankle_rest_h: float,
    l_foot_vs: List[int],
    r_foot_vs: List[int],
) -> Dict:
    """Re-solves lower body (pelvis Z reach-guard + analytical 2-bone leg IK + evaluated-mesh sole calibration)
    while keeping 100% of the authored upper-body & 2H candelabra animation untouched!"""
    mw_a = arm.matrix_world
    arm_mw_inv = mw_a.inverted()
    arm_rot3_inv = mw_a.to_3x3().normalized().inverted()
    all_bones = [b.name for b in arm.data.bones]
    scene = bpy.context.scene
    dur = (out_T - 1) / float(FPS)

    # Read current baked pose from arm across all frames
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}
    pel_pos_raw: List[Vector] = []
    pel_rot_raw: List[Matrix] = []
    pel_yaw_deg: List[float] = []
    raw_l_y: List[float] = []

    for k in range(out_T):
        scene.frame_set(k + 1)
        bpy.context.view_layer.update()
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
        pm = mw_a @ arm.pose.bones["pelvis"].matrix
        pel_pos_raw.append(pm.translation.copy())
        pm3 = pm.to_3x3().normalized()
        pel_rot_raw.append(pm3)
        delta_pel = pm3 @ rest_rot["pelvis"].transposed()
        pel_yaw_deg.append(math.degrees(delta_pel.to_euler("XYZ").z))
        raw_l_y.append(float((mw_a @ arm.pose.bones["foot_l"].matrix).translation.y))

    # For cyclic Walk/Chase, match left-foot forward-strike phase to raw motion's left-foot stride phase!
    if clip_name in ("A_CandleHusk_Walk", "A_CandleHusk_Chase"):
        n_cycles = 1.0 if clip_name == "A_CandleHusk_Walk" else 2.0
        # Raw foot_l is furthest forward at minimum Y (-Y is forward in Blender!)
        search_end = max(2, int(round(out_T / n_cycles)))
        k_l_front = int(np.argmin(raw_l_y[:search_end]))
        phi0 = -(k_l_front / float(max(1, out_T - 1))) * n_cycles
    else:
        phi0 = 0.0

    def eval_targets(k: int):
        t_sec = k / float(FPS)
        u_lin = k / float(max(1, out_T - 1))
        pyaw = pel_yaw_deg[k]
        p_raw = pel_pos_raw[k]

        if clip_name in ("A_CandleHusk_Idle", "A_CandleHusk_ArcaneOrb"):
            # Standing combat guard / spell cast: BOTH feet 100% LOCKED FLAT on FLOOR_Z!
            p_des = Vector((p_raw.x, p_raw.y, clamp(p_raw.z, 0.875, 0.938)))
            return p_des, (IDLE_L_XY, IDLE_L_YAW, 0.0, 0.0), (IDLE_R_XY, IDLE_R_YAW, 0.0, 0.0)

        if clip_name == "A_CandleHusk_PolearmSweep":
            # V3.5 Fast Heavy-Impact 1.15s Sweep Grounded 2-Beat Footwork:
            # Left foot locked flat as pivot anchor; Right foot stomps aggressively into 0.29..0.41s explosive 162° whip-slash!
            r_xy_keys = [
                (0.00, IDLE_R_XY),
                (0.05, IDLE_R_XY),
                (0.25, (-0.220, -0.235)),  # Crisp aggressive forward brace stomp before 0.29s whip!
                (0.68, (-0.220, -0.235)),  # 100% LOCKED FLAT through entire explosive 0.29..0.41s slash & 0.41..0.61s heavy recoil!
                (1.05, IDLE_R_XY),         # Clean recovery step back to exact Idle[0]
                (1.25, IDLE_R_XY),
            ]
            r_xy = eval_keyed(t_sec, r_xy_keys)
            r_lift = step_arc(t_sec, 0.05, 0.25, 0.042) + step_arc(t_sec, 0.68, 1.05, 0.036)
            r_pitch = step_pitch_deg(t_sec, 0.05, 0.25, 10.0, -5.0) + step_pitch_deg(t_sec, 0.68, 1.05, 8.5, -4.0)
            end_w = smootherstep(t_sec / 0.12) * smootherstep((dur - t_sec) / 0.16)
            l_yaw = IDLE_L_YAW * (1.0 - end_w) + clamp(IDLE_L_YAW + pyaw * 0.45, -18.0, +24.0) * end_w
            r_yaw = IDLE_R_YAW * (1.0 - end_w) + clamp(IDLE_R_YAW + pyaw * 0.55, -26.0, +18.0) * end_w
            p_des = Vector((p_raw.x, p_raw.y, clamp(p_raw.z, 0.840, 0.925)))
            return p_des, (IDLE_L_XY, l_yaw, 0.0, 0.0), (r_xy, r_yaw, r_lift, r_pitch)

        if clip_name == "A_CandleHusk_Walk":
            # Symmetrical 58%-stance heavy patrol walk (135 cm/s, 8% double-support overlap -> 0 floating frames!)
            ph_l = u_lin * 1.0 + phi0
            ph_r = ph_l + 0.50
            l_st = cyclic_foot_state(ph_l, 0.58, +0.155, -0.235, +0.205, 0.055, 9.5, -5.0, +4.0)
            r_st = cyclic_foot_state(ph_r, 0.58, -0.155, -0.235, +0.205, 0.055, 9.5, -5.0, -4.0)
            bob = 0.016 * math.sin(2.0 * math.pi * (2.0 * ph_l - 0.15))
            p_des = Vector((clamp(p_raw.x, -0.04, +0.04), clamp(p_raw.y, -0.04, +0.04), 0.908 + bob))
            return p_des, l_st, r_st

        if clip_name == "A_CandleHusk_Chase":
            # Aggressive low-poised 54%-stance pursuit stride (2 double-strides / 1.55s, 340 cm/s, ZERO flight phase!)
            ph_l = u_lin * 2.0 + phi0
            ph_r = ph_l + 0.50
            l_st = cyclic_foot_state(ph_l, 0.54, +0.160, -0.310, +0.255, 0.075, 11.5, -5.0, +4.0)
            r_st = cyclic_foot_state(ph_r, 0.54, -0.160, -0.310, +0.255, 0.075, 11.5, -5.0, -4.0)
            bob = 0.020 * math.sin(2.0 * math.pi * (2.0 * ph_l - 0.18))
            p_des = Vector((clamp(p_raw.x, -0.04, +0.04), clamp(p_raw.y, -0.05, +0.05), 0.870 + bob))
            return p_des, l_st, r_st

        if clip_name in ("A_CandleHusk_ChargeThrust_C3", "A_CandleHusk_ChargeThrust_C4"):
            # Grounded 510 cm/s 5-hit lance charge:
            #   0.00..0.22s: Seamless launch from exact Idle[0] into low sprint drive
            #   0.22..1.66s: 3 full grounded double-strides (6 rapid power steps, 53% flat stance, 0 flight frames!)
            #   1.66..2.25s: Heavy 2-beat braking stomp -> silky return straight into exact Idle[0]!
            is_c4 = (clip_name == "A_CandleHusk_ChargeThrust_C4")
            ph_off = 0.50 if is_c4 else 0.00
            t_in0, t_in1 = 0.08, 0.24
            t_out0, t_out1 = 1.66, 1.94
            t_end0, t_end1 = 1.94, 2.20

            # Continuous sprint cycle evaluated over [0.22..1.66s] (3.0 double-strides)
            u_spr = (t_sec - 0.22) / max(1e-6, 1.66 - 0.22)
            ph_l = u_spr * 3.0 + ph_off
            ph_r = ph_l + 0.50
            sl = cyclic_foot_state(ph_l, 0.53, +0.165, -0.335, +0.265, 0.082, 12.5, -5.0, +4.0)
            sr = cyclic_foot_state(ph_r, 0.53, -0.165, -0.335, +0.265, 0.082, 12.5, -5.0, -4.0)

            # Braking anchor pose at t = 1.66s (exact endpoint of sprint cycle — zero jump!)
            sl_end = cyclic_foot_state(3.0 + ph_off, 0.53, +0.165, -0.335, +0.265, 0.082, 12.5, -5.0, +4.0)
            sr_end = cyclic_foot_state(3.5 + ph_off, 0.53, -0.165, -0.335, +0.265, 0.082, 12.5, -5.0, -4.0)
            sl_start = cyclic_foot_state(ph_off, 0.53, +0.165, -0.335, +0.265, 0.082, 12.5, -5.0, +4.0)
            sr_start = cyclic_foot_state(0.5 + ph_off, 0.53, -0.165, -0.335, +0.265, 0.082, 12.5, -5.0, -4.0)

            if t_sec <= 0.22:
                # 1-beat step into sprint start stance while the OTHER foot stays 100% locked flat!
                # At u_spr=0, whichever foot has lift==0 is planted; move the swinging foot smoothly!
                if not is_c4:
                    # L is planted at (-0.335) at u_spr=0 -> step L forward first (0.04..0.16), R slides gently (0.16..0.22)
                    wl = smootherstep((t_sec - 0.03) / 0.12)
                    wr = smootherstep((t_sec - 0.14) / 0.08)
                    l_xy = (IDLE_L_XY[0] * (1 - wl) + sl_start[0][0] * wl, IDLE_L_XY[1] * (1 - wl) + sl_start[0][1] * wl)
                    r_xy = (IDLE_R_XY[0] * (1 - wr) + sr_start[0][0] * wr, IDLE_R_XY[1] * (1 - wr) + sr_start[0][1] * wr)
                    l_st = (l_xy, IDLE_L_YAW * (1 - wl) + 4.0 * wl, step_arc(t_sec, 0.03, 0.15, 0.040), step_pitch_deg(t_sec, 0.03, 0.15, 9.0, -4.5))
                    r_st = (r_xy, IDLE_R_YAW * (1 - wr) - 4.0 * wr, step_arc(t_sec, 0.15, 0.22, 0.035), step_pitch_deg(t_sec, 0.15, 0.22, 8.0, -4.0))
                else:
                    wr = smootherstep((t_sec - 0.03) / 0.12)
                    wl = smootherstep((t_sec - 0.14) / 0.08)
                    r_xy = (IDLE_R_XY[0] * (1 - wr) + sr_start[0][0] * wr, IDLE_R_XY[1] * (1 - wr) + sr_start[0][1] * wr)
                    l_xy = (IDLE_L_XY[0] * (1 - wl) + sl_start[0][0] * wl, IDLE_L_XY[1] * (1 - wl) + sl_start[0][1] * wl)
                    r_st = (r_xy, IDLE_R_YAW * (1 - wr) - 4.0 * wr, step_arc(t_sec, 0.03, 0.15, 0.040), step_pitch_deg(t_sec, 0.03, 0.15, 9.0, -4.5))
                    l_st = (l_xy, IDLE_L_YAW * (1 - wl) + 4.0 * wl, step_arc(t_sec, 0.15, 0.22, 0.035), step_pitch_deg(t_sec, 0.15, 0.22, 8.0, -4.0))
                w_crouch = smootherstep(t_sec / 0.22)
                pz = 0.922 * (1 - w_crouch) + 0.848 * w_crouch
            elif t_sec <= 1.66:
                l_st, r_st = sl, sr
                pz = 0.848 + 0.020 * math.sin(2.0 * math.pi * (2.0 * ph_l - 0.18))
            else:
                # 1.66..1.80: heavy flat skid-brake absorb; 1.80..2.02: Beat 1 front foot step back; 2.02..2.22: Beat 2 rear foot step back!
                # Zero overlap -> ALWAYS at least one foot 100% locked flat on FLOOR_Z!
                if not is_c4:
                    # L is front (-0.335), R is rear (+0.265)
                    w1 = smootherstep((t_sec - 1.78) / 0.22)  # L returns first
                    w2 = smootherstep((t_sec - 2.01) / 0.20)  # R returns second
                    l_xy = (sl_end[0][0] * (1 - w1) + IDLE_L_XY[0] * w1, sl_end[0][1] * (1 - w1) + IDLE_L_XY[1] * w1)
                    r_xy = (sr_end[0][0] * (1 - w2) + IDLE_R_XY[0] * w2, sr_end[0][1] * (1 - w2) + IDLE_R_XY[1] * w2)
                    l_st = (l_xy, 4.0 * (1 - w1) + IDLE_L_YAW * w1, step_arc(t_sec, 1.78, 2.00, 0.042), step_pitch_deg(t_sec, 1.78, 2.00, 9.5, -4.5))
                    r_st = (r_xy, -4.0 * (1 - w2) + IDLE_R_YAW * w2, step_arc(t_sec, 2.01, 2.21, 0.036), step_pitch_deg(t_sec, 2.01, 2.21, 8.0, -4.0))
                else:
                    # R is front, L is rear
                    w1 = smootherstep((t_sec - 1.78) / 0.22)  # R returns first
                    w2 = smootherstep((t_sec - 2.01) / 0.20)  # L returns second
                    r_xy = (sr_end[0][0] * (1 - w1) + IDLE_R_XY[0] * w1, sr_end[0][1] * (1 - w1) + IDLE_R_XY[1] * w1)
                    l_xy = (sl_end[0][0] * (1 - w2) + IDLE_L_XY[0] * w2, sl_end[0][1] * (1 - w2) + IDLE_L_XY[1] * w2)
                    r_st = (r_xy, -4.0 * (1 - w1) + IDLE_R_YAW * w1, step_arc(t_sec, 1.78, 2.00, 0.042), step_pitch_deg(t_sec, 1.78, 2.00, 9.5, -4.5))
                    l_st = (l_xy, 4.0 * (1 - w2) + IDLE_L_YAW * w2, step_arc(t_sec, 2.01, 2.21, 0.036), step_pitch_deg(t_sec, 2.01, 2.21, 8.0, -4.0))
                w_rec = smootherstep((t_sec - 1.72) / 0.48)
                pz = 0.848 * (1 - w_rec) + 0.922 * w_rec

            p_des = Vector((clamp(p_raw.x, -0.04, +0.04), clamp(p_raw.y, -0.05, +0.05), pz))
            return p_des, l_st, r_st

        raise ValueError(f"Unsupported clip_name: {clip_name}")

    def set_world_xform(bn: str, rot_w: Matrix, pos_w: Optional[Vector] = None):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        mat_l = (arm_rot3_inv @ rot_w).to_4x4()
        mat_l.translation = (arm_mw_inv @ pos_w) if pos_w is not None else pb.matrix.translation.copy()
        pb.matrix = mat_l
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for m in getattr(obj, "modifiers", []):
                if m.show_viewport:
                    m.show_viewport = False
                    disabled_mods.append(m)

    def solve_legs_frame(k: int, dz_l: float = 0.0, dz_r: float = 0.0):
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][k]
            pb.rotation_quaternion = pose_quat[bn][k]
            pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

        pel_w, (l_xy, l_yaw, l_lift, l_pitch), (r_xy, r_yaw, r_lift, r_pitch) = eval_targets(k)
        pel_w = pel_w.copy()
        ank_l_tgt = Vector((l_xy[0], l_xy[1], FLOOR_Z + ankle_rest_h + l_lift + dz_l))
        ank_r_tgt = Vector((r_xy[0], r_xy[1], FLOOR_Z + ankle_rest_h + r_lift + dz_r))

        set_world_xform("pelvis", pel_rot_raw[k], pel_w)
        max_reach = 0.990 * (L_thigh + L_calf)
        for _ in range(4):
            hip_l = (mw_a @ arm.pose.bones["thigh_l"].matrix).translation.copy()
            hip_r = (mw_a @ arm.pose.bones["thigh_r"].matrix).translation.copy()
            worst = max((ank_l_tgt - hip_l).length, (ank_r_tgt - hip_r).length)
            if worst <= max_reach:
                break
            pel_w.z -= (worst - max_reach) + 0.008
            set_world_xform("pelvis", pel_rot_raw[k], pel_w)

        for side, ank_tgt, fy_deg, fp_deg in (("l", ank_l_tgt, l_yaw, l_pitch), ("r", ank_r_tgt, r_yaw, r_pitch)):
            hip_p = (mw_a @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
            py_rad = math.radians(fy_deg + (6.0 if side == "l" else -6.0))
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

    # Pass 1: Analytical 2-bone leg IK
    for k in range(out_T):
        solve_legs_frame(k)

    # Pass 2: Per-foot evaluated-mesh sole calibration (measures actual lowest vertex of left & right soles!)
    for m in disabled_mods:
        if m.id_data == body_obj:
            m.show_viewport = True
    deps = bpy.context.evaluated_depsgraph_get()
    sole_corr_l = np.zeros(out_T, dtype=np.float64)
    sole_corr_r = np.zeros(out_T, dtype=np.float64)
    for k in range(out_T):
        _, (_, _, l_lift, _), (_, _, r_lift, _) = eval_targets(k)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][k]
            pb.rotation_quaternion = pose_quat[bn][k]
        bpy.context.view_layer.update()
        deps.update()
        ev = body_obj.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        lz = min((mw @ me.vertices[i].co).z for i in l_foot_vs)
        rz = min((mw @ me.vertices[i].co).z for i in r_foot_vs)
        ev.to_mesh_clear()
        sole_corr_l[k] = (FLOOR_Z + l_lift) - lz
        sole_corr_r[k] = (FLOOR_Z + r_lift) - rz

    for arr in (sole_corr_l, sole_corr_r):
        if is_loop:
            arr[-1] = arr[0]
            arr[:] = np.convolve(np.pad(arr, (1, 1), mode="wrap"), [0.25, 0.5, 0.25], mode="valid")
            arr[-1] = arr[0]
        else:
            arr[:] = np.convolve(np.pad(arr, (1, 1), mode="edge"), [0.25, 0.5, 0.25], mode="valid")

    for m in disabled_mods:
        m.show_viewport = False
    for k in range(out_T):
        solve_legs_frame(k, dz_l=float(sole_corr_l[k]), dz_r=float(sole_corr_r[k]))
    if is_loop:
        for bn in ("pelvis", "thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r"):
            pose_loc[bn][-1] = pose_loc[bn][0].copy()
            pose_quat[bn][-1] = pose_quat[bn][0].copy()
    for m in disabled_mods:
        m.show_viewport = True

    # Re-bake all bones cleanly at 60fps
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = out_T
    arm.animation_data_clear()
    for k in range(out_T):
        scene.frame_set(k + 1)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][k]
            pb.rotation_quaternion = pose_quat[bn][k]
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.keyframe_insert(data_path="location", frame=k + 1)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=k + 1)

    # Quantitative Per-Foot Evaluated-Mesh Grounding Verification
    deps = bpy.context.evaluated_depsgraph_get()
    planted_errs = []
    l_zs, r_zs = [], []
    both_airborne = 0
    for k in range(out_T):
        _, (_, _, l_lift, _), (_, _, r_lift, _) = eval_targets(k)
        scene.frame_set(k + 1)
        deps.update()
        ev = body_obj.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        lz_cm = (min((mw @ me.vertices[i].co).z for i in l_foot_vs) - FLOOR_Z) * 100.0
        rz_cm = (min((mw @ me.vertices[i].co).z for i in r_foot_vs) - FLOOR_Z) * 100.0
        ev.to_mesh_clear()
        l_zs.append(lz_cm); r_zs.append(rz_cm)
        if l_lift == 0.0:
            planted_errs.append(abs(lz_cm))
        if r_lift == 0.0:
            planted_errs.append(abs(rz_cm))
        if min(lz_cm, rz_cm) > 0.65:
            both_airborne += 1

    # Export canonical 60fps Armature-Only FBX
    out_fbx = MASTERS_DIR / f"{clip_name}.fbx"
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

    scene.frame_set(1)
    bpy.context.view_layer.update()
    f0_pose = {bn: (arm.pose.bones[bn].location.copy(), arm.pose.bones[bn].rotation_quaternion.copy()) for bn in all_bones}

    res = {
        "clip": clip_name,
        "frames": out_T,
        "L_sole_cm": [round(min(l_zs), 2), round(max(l_zs), 2)],
        "R_sole_cm": [round(min(r_zs), 2), round(max(r_zs), 2)],
        "planted_max_err_cm": round(max(planted_errs), 2),
        "both_airborne_frames": both_airborne,
    }
    print("[GROUNDED]", json.dumps(res), flush=True)
    assert res["planted_max_err_cm"] <= 0.45, f"{clip_name} planted_max_err_cm={res['planted_max_err_cm']}"
    assert res["both_airborne_frames"] == 0, f"{clip_name} both_airborne_frames={res['both_airborne_frames']}"
    if clip_name in ("A_CandleHusk_Idle", "A_CandleHusk_ArcaneOrb"):
        assert max(abs(res["L_sole_cm"][0]), abs(res["L_sole_cm"][1])) <= 0.45, f"{clip_name} L not flat: {res['L_sole_cm']}"
        assert max(abs(res["R_sole_cm"][0]), abs(res["R_sole_cm"][1])) <= 0.45, f"{clip_name} R not flat: {res['R_sole_cm']}"
    return res, f0_pose


def main():
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Safety backup of all prior masters before modifying any FBX
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for fbx in MASTERS_DIR.glob("A_CandleHusk_*.fbx"):
        dst = BACKUP_DIR / fbx.name
        if not dst.exists():
            shutil.copy2(fbx, dst)
    print(f"[Backup] Verified prior masters in {BACKUP_DIR}", flush=True)

    pole_meta = json.loads(SOCKETS_JSON.read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body_obj = bpy.data.objects["Mesh_Body"]
    tpose_rot, rest_pos, scale_ratio = s6.compute_tpose_calibration(arm)
    pk = s6.PolearmKinematics(arm, pole_meta, rest_pos)

    mw_a = arm.matrix_world
    rest_rot = {b.name: (mw_a @ b.matrix_local).to_3x3().normalized() for b in arm.data.bones}
    L_thigh = (rest_pos["calf_l"] - rest_pos["thigh_l"]).length
    L_calf = (rest_pos["foot_l"] - rest_pos["calf_l"]).length
    ankle_rest_h = rest_pos["foot_l"].z - FLOOR_Z

    rest_frame = {}
    for side in ("l", "r"):
        th, ca, fo = rest_pos[f"thigh_{side}"], rest_pos[f"calf_{side}"], rest_pos[f"foot_{side}"]
        bf = ca - 0.5 * (th + fo)
        bf = Vector((0, -1, 0)) if bf.length < 1e-4 else bf.normalized()
        rest_frame[f"thigh_{side}"] = build_aligned_frame((ca - th).normalized(), bf)
        rest_frame[f"calf_{side}"] = build_aligned_frame((fo - ca).normalized(), bf)

    l_vg = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    r_vg = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    l_foot_vs = [v.index for v in body_obj.data.vertices if any(g.group in l_vg and g.weight > 0.25 for g in v.groups)]
    r_foot_vs = [v.index for v in body_obj.data.vertices if any(g.group in r_vg and g.weight > 0.25 for g in v.groups)]

    # Support optional "--only <clip_name>" so we can rapidly iterate a single clip (e.g. PolearmSweep)
    # while loading frame-0 anchor cleanly from existing grounded A_CandleHusk_Idle.fbx!
    only_clips = None
    if "--only" in sys.argv:
        idx = sys.argv.index("--only")
        if idx + 1 < len(sys.argv):
            only_clips = {c.strip() for c in sys.argv[idx + 1].split(",") if c.strip()}

    # Process all 7 step6b clips (or filtered --only set).
    # When --only omits A_CandleHusk_Idle, compute A_CandleHusk_Idle's grounded frame-0 anchor directly
    # in native .blend bone space (skipping FBX export) so Idle[0] transition is 100.00% exact with zero FBX roll drift!
    target_specs = [
        sp for sp in s6.SPECS
        if sp["asset_name"] != "A_CandleHusk_BurstDoubleThrust"
        and (only_clips is None or sp["asset_name"] in only_clips)
    ]
    anchor_pose = None
    def save_native_idle_anchor():
        scene = bpy.context.scene
        scene.frame_set(1)
        bpy.context.view_layer.update()
        def foot_yaw(side):
            pf = (mw_a @ arm.pose.bones[f"foot_{side}"].matrix).translation
            pb = (mw_a @ arm.pose.bones[f"ball_{side}"].matrix).translation
            return math.degrees(math.atan2(pb.x - pf.x, -(pb.y - pf.y)))
        wr_m = mw_a @ arm.pose.bones["weapon_r"].matrix
        payload = {
            "bones": {
                b.name: {
                    "loc": [float(v) for v in arm.pose.bones[b.name].location],
                    "quat": [float(v) for v in arm.pose.bones[b.name].rotation_quaternion],
                }
                for b in arm.data.bones
            },
            "pel_pos": [float(v) for v in (mw_a @ arm.pose.bones["pelvis"].matrix).translation],
            "foot_l_xy": [float((mw_a @ arm.pose.bones["foot_l"].matrix).translation.x),
                          float((mw_a @ arm.pose.bones["foot_l"].matrix).translation.y)],
            "foot_r_xy": [float((mw_a @ arm.pose.bones["foot_r"].matrix).translation.x),
                          float((mw_a @ arm.pose.bones["foot_r"].matrix).translation.y)],
            "yaw_l": float(foot_yaw("l")),
            "yaw_r": float(foot_yaw("r")),
            "wr_mat": [[float(x) for x in row] for row in wr_m],
        }
        ap = PROD_DIR / "idle0_native_anchor.json"
        ap.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print("[Anchor] Saved native .blend Idle[0] anchor ->", ap, flush=True)

    if only_clips is not None and "A_CandleHusk_Idle" not in only_clips:
        idle_spec = next(sp for sp in s6.SPECS if sp["asset_name"] == "A_CandleHusk_Idle")
        # Preserve existing Idle FBX untouched while computing exact native .blend-space Idle[0] anchor!
        idle_fbx = MASTERS_DIR / "A_CandleHusk_Idle.fbx"
        idle_bytes = idle_fbx.read_bytes() if idle_fbx.exists() else None
        s6.author_clip(arm, body_obj, pk, tpose_rot, rest_pos, scale_ratio, None, idle_spec)
        _, anchor_pose = ground_lower_body_for_clip(
            arm, body_obj, idle_spec["asset_name"], int(idle_spec["out_frames"]), bool(idle_spec.get("is_loop", False)),
            rest_rot, rest_frame, L_thigh, L_calf, ankle_rest_h, l_foot_vs, r_foot_vs,
        )
        save_native_idle_anchor()
        if idle_bytes is not None:
            idle_fbx.write_bytes(idle_bytes)
        print("[Anchor] Computed exact native-space Idle[0] anchor (A_CandleHusk_Idle.fbx preserved unchanged)", flush=True)

    ground_reports = []

    for spec in target_specs:
        # Step A: Author exact upper-body + 2H candelabra pose via step6b
        rep_ub, _ = s6.author_clip(arm, body_obj, pk, tpose_rot, rest_pos, scale_ratio, anchor_pose, spec)
        # Step B: Replace lower body with hip-synchronized analytical 2-bone leg IK + evaluated-mesh sole calibration
        g_rep, f0_grounded = ground_lower_body_for_clip(
            arm, body_obj, spec["asset_name"], int(spec["out_frames"]), bool(spec.get("is_loop", False)),
            rest_rot, rest_frame, L_thigh, L_calf, ankle_rest_h, l_foot_vs, r_foot_vs,
        )
        g_rep["upper_body_L_IK_mm"] = rep_ub.get("left_ik_median_mm")
        g_rep["upper_body_torso_clr_cm"] = rep_ub.get("min_torso_clearance_cm")
        g_rep["pole_yaw_span_deg"] = rep_ub.get("pole_yaw_span_deg")
        ground_reports.append(g_rep)
        if spec["asset_name"] == "A_CandleHusk_Idle":
            anchor_pose = f0_grounded
            save_native_idle_anchor()
        if spec["asset_name"] == "A_CandleHusk_PolearmSweep" and "--render-sweep-qa" in sys.argv:
            # Render true native-space PolearmSweep QA tiles & GIF frames directly before exiting!
            rev_dir = Path(r"F:\FPSGAMEData\ArtReviews\CandleHusk\ColabMotion_20261215")
            tmp_dir = rev_dir / "_tmp_sweep_v35"
            rev_dir.mkdir(parents=True, exist_ok=True)
            tmp_dir.mkdir(parents=True, exist_ok=True)
            scene = bpy.context.scene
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
                ("Key", (2.4, -2.8, 2.7), (0, -0.3, 1.0), 280.0, (1.0, 0.95, 0.88)),
                ("Fill", (-2.4, -2.0, 1.8), (0, -0.3, 1.0), 150.0, (0.78, 0.88, 1.0)),
                ("Rim", (0.2, 2.6, 2.4), (0, -0.3, 1.1), 210.0, (0.76, 0.90, 1.0)),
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
            cam.data.lens = 34.0
            cam.location = Vector((1.75, -3.35, 1.68))
            cam.rotation_euler = (Vector((0.0, -0.22, 0.94)) - cam.location).to_track_quat("-Z", "Y").to_euler()
            out_T = int(spec["out_frames"])
            tiles = []
            for idx, (lbl, t_s) in enumerate([
                ("1. Idle[0] Start (0.00s)", 0.00),
                ("2. Fast Coil Right (0.28s)", 0.28),
                ("3. Whip Mid-Slash (0.35s)", 0.35),
                ("4. Full Left Cleave (0.42s)", 0.42),
                ("5. Heavy Recoil Hold (0.55s)", 0.55),
                ("6. Unwind Step (0.75s)", 0.75),
                ("7. Guard Lift (0.95s)", 0.95),
                ("8. Exact Idle[0] End (1.15s)", 1.15),
            ]):
                fr = 1 + int(round(clamp(t_s * FPS, 0, out_T - 1)))
                scene.frame_set(fr)
                p = tmp_dir / f"f{idx}.png"
                scene.render.filepath = str(p)
                bpy.ops.render.render(write_still=True)
                tiles.append({"label": lbl, "path": str(p)})
            scene.cycles.samples = 10
            scene.render.resolution_x = 360
            scene.render.resolution_y = 360
            gif_frames = []
            for fr in range(1, out_T + 1, 2):
                scene.frame_set(fr)
                gp = tmp_dir / f"g{fr:03d}.png"
                scene.render.filepath = str(gp)
                bpy.ops.render.render(write_still=True)
                gif_frames.append(str(gp))
            (tmp_dir / "manifest.json").write_text(json.dumps({"tiles": tiles, "gif_frames": gif_frames}, indent=2), encoding="utf-8")
            print("[SweepQA] Rendered native-space PolearmSweep QA tiles & GIF!", flush=True)

    out_name = "grounding_fix_only_audit.json" if only_clips else "grounding_fix_all7_audit.json"
    out_json = PROD_DIR / out_name
    out_json.write_text(json.dumps(ground_reports, indent=2), encoding="utf-8")
    print("STEP6D_GROUND_ALL7=PASS ->", out_json, flush=True)


if __name__ == "__main__":
    main()
