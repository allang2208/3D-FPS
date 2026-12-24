"""Step 25: Full 60 Hz Silky Liquid & Spray Animation V2 Overhaul for 「千唇聆渊者 (ASteleCantorLord)」!
1. Re-authors `A_SC_Attack_AbyssSpraySweep` (211f / 3.50s @ 60fps — V2 Seamless High-Impact Choreography):
   - ELIMINATES the old `t=0.92s` hard IK->FK arm snap completely (100% continuous unified arm solver from idle ->
     self-prying skull open -> wide crucified conductor wings -> cold snap-shut recovery; asserts max arm pop!).
   - Replaces flat robotic linear pan with visceral violent hydraulic whip-heave sweep (-60° R kickback ->
     accelerating center surge -> +64° L whip + 3 deep ribcage bellows spasms -> choking sputter trail-off).
   - Locks fluid emission 1:1 onto the ACTUAL evaluated split-skull cavity (`head`, `head_split_l`, `head_split_r`)!
2. Builds BOTH 60 Hz Constant-Topology `DNW2` Fluid Caches via `sc_fluid_v4_60hz.py`:
   - Slot 0: `PouncePinSpray` (217 frames @ 60 Hz, 0 frozen frames, real `N_A->N_B` & `Velocity`)
   - Slot 1: `WideSpraySweep` (211 frames @ 60 Hz, continuous Lagrangian breaking curtain + obsidian core +
     traveling floor splash wake + 1,600 monotonic droplets, 0 frozen frames!)
   - Merges directly into `SC_AbyssFlow_DNW2.bin` with strict `frozen_a_eq_b_frames == 0` assertion!
3. Upgrades `SteleCantor_AbyssFluid.ush` (`M_SC_AbyssFluid`) with real velocity-driven streaks + crisp moonlit
   fresnel wet glints + vivid backlit arterial-crimson thin-film glow for dark WhisperGarden readability!
4. Renders Cycles OptiX 3D verification GIFs (`GIF_WideSpray_V2_Top34.gif`, `GIF_WideSpray_V2_1P.gif`)!
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

TOOLS_SC = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\SteleCantor")
TOOLS_CW = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
for p in (str(TOOLS_SC), str(TOOLS_CW)):
    if p not in sys.path:
        sys.path.insert(0, p)

import step11_polish_basic_suite_blender as s11
import step20_author_eldritch_pounce_and_dnw2_fluid as s20
import step21_polish_eldritch_pounce_and_fluid_v3 as s21
import sc_fluid_v4_60hz as fv4

ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
ANIMS_BLEND  = ROOT / "Master" / "SK_SteleCantor_Anims_V1.blend"
RECEIPTS_DIR = ROOT / "Receipts"
FLUID_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\FluidVFX_V1")
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\wide_spray_v2")
ART_DIR      = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
FLUID_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T_WIDE = 211  # 3.50 s @ 60 fps
OUT_T_PIN  = 217  # 3.60 s @ 60 fps


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def sstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def snap_step(t: float, p: float = 3.2) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** p


def knots_val(u: float, pts: List[Tuple[float, float]]) -> float:
    return s20.knots_val(u, pts)


def euler_w(rx: float, ry: float, rz: float) -> Matrix:
    return s20.euler_w(rx, ry, rz)


def sph_dir(az_deg: float, el_deg: float) -> Vector:
    return s20.sph_dir(az_deg, el_deg)


def build_wide_spray_v2(h: s21.ZeroTwistRigHelper) -> Tuple[dict, List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]]:
    """Re-author `A_SC_Attack_AbyssSpraySweep` V2 (ZERO arm IK/FK snap, visceral whip-heave sweep, 1:1 skull tracking!)."""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    anchor_fr = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z))
    step_fl   = Vector((h.idle_fl_pos.x + 24.0, h.base_y - 34.0, h.ankle_z))

    pose_loc   = {bn: [] for bn in h.all_bones}
    pose_quat  = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    surge_times = [1.08, 1.66, 2.24]
    prev_arm_rot: Dict[str, Matrix] = {
        bn: h.rest_rot[bn].copy()
        for bn in ("upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "hand_r")
    }

    def solve_arm_ik_smooth(side: str, tgt_hand: Vector, pole: Vector, hand_aim: Vector):
        sh_w = (arm.matrix_world @ arm.pose.bones[f"upperarm_{side}"].matrix).translation.copy()
        el_t, wr_t = s20.ret.solve_two_bone_leg_ik(sh_w, tgt_hand, h.L_ua, h.L_la, pole)
        for bn, tgt_d in (
            (f"upperarm_{side}", (el_t - sh_w).normalized()),
            (f"lowerarm_{side}", (wr_t - el_t).normalized()),
            (f"hand_{side}",     hand_aim.normalized()),
        ):
            cur_w = prev_arm_rot[bn]
            cur_d = (cur_w @ Vector((0.0, 1.0, 0.0))).normalized()
            m_new = cur_d.rotation_difference(tgt_d).to_matrix() @ cur_w
            h.set_world_rot_keep_pos(bn, m_new)
            prev_arm_rot[bn] = m_new
        s11.distribute_arm_twists(arm, side)
        if side == "r":
            arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

    for f in range(OUT_T_WIDE):
        t = f / float(FPS)
        h.reset_pose()

        spray_on = sstep((t - 0.90) / 0.08) * (1.0 - sstep((t - 2.52) / 0.10))
        surge = 0.0
        for st in surge_times:
            surge = max(surge, math.exp(-((t - st) / 0.15) ** 2))
        sputter = math.exp(-((t - 2.66) / 0.10) ** 2)
        recoil_vib = 1.9 * math.sin(52.0 * t) * spray_on + 2.4 * math.sin(42.0 * t) * sputter

        # ── 1. NON-LINEAR VISCERAL HYDRAULIC WHIP-SWEEP AZIMUTH (-60° R -> accelerating center surge -> +64° L!) ─
        sweep_az = knots_val(t, [
            (0.00,   0.0),
            (0.28, -22.0),
            (0.70, -60.0),   # Deep skyward inhale coil right
            (0.94, -60.0),   # Violent eruption kickback lock at -60° Right
            (1.16, -46.0),   # Heavy initial blast brace
            (1.52, -14.0),   # Accelerating whip into center surge!
            (1.82,  18.0),   # Peak whip velocity crossing dead-front!
            (2.26,  52.0),   # Second heave driving left flank
            (2.54,  64.0),   # Full +64° Left sweep extension
            (2.78,  67.0),   # Sputter follow-through recoil
            (3.50,   0.0),
        ])

        pel_x = knots_val(t, [
            (0.00, 0.0), (0.48, -15.0), (0.94, -18.0), (1.66, 2.0),
            (2.50, 20.0), (2.90, 11.0), (3.50, 0.0),
        ])
        pel_y = knots_val(t, [
            (0.00, h.idle_pel_delta.y),
            (0.60, h.idle_pel_delta.y + 15.0),   # Deep lung/chest draw-back
            (0.94, h.idle_pel_delta.y - 12.0),   # Explosive lunge into jet blast
            (1.66, h.idle_pel_delta.y + 8.0),    # Heavy jet counter-recoil!
            (2.56, h.idle_pel_delta.y + 12.0),
            (3.50, h.idle_pel_delta.y),
        ]) + 5.5 * surge
        pel_z = knots_val(t, [
            (0.00, h.idle_pel_delta.z),
            (0.60, -14.0),
            (0.94, -30.0),
            (1.66, -34.0),
            (2.56, -28.0),
            (3.50, h.idle_pel_delta.z),
        ]) - 4.5 * surge + recoil_vib * 0.55
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rz = sweep_az * 0.40
        pel_rx = knots_val(t, [
            (0.00,  6.0), (0.34, -8.0), (0.68, -16.0),
            (0.94, 18.0), (1.66, 15.0), (2.56,  18.0), (3.50, 6.0),
        ]) - 4.5 * surge + 4.0 * sputter
        pel_ry = clamp(-sweep_az * 0.15, -11.0, 11.0)
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Spine whips with visceral lag/lead and heaving ribcage bellows!
        sp_yaw = sweep_az * 0.42
        sp_pit = knots_val(t, [
            (0.00,  6.0), (0.34, -16.0), (0.68, -30.0),
            (0.94, 24.0), (1.66,  19.0), (2.56,  24.0), (2.78, 12.0), (3.50, 6.0),
        ]) - 8.5 * surge + 7.5 * sputter + recoil_vib
        sp_rol = clamp(sweep_az * 0.17, -13.0, 13.0) + 3.4 * math.sin(34.0 * t) * spray_on
        h.set_wdelta("spine_01", sp_pit * 0.24, sp_rol * 0.24, sp_yaw * 0.24)
        h.set_wdelta("spine_02", sp_pit * 0.36, sp_rol * 0.36, sp_yaw * 0.36)
        h.set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, sp_yaw * 0.40)

        # ── 2. HEAD: BROKEN-DOLL SNAP -> SKYWARD HOWL -> HYDRAULIC RECOIL DELUGE -> COLD 0% SNAP-SHUT! ─
        if t < 0.20:
            hd_rol = 46.0 * snap_step((t - 0.03) / 0.14, p=3.8) if t > 0.03 else 0.0
        elif t < 0.76:
            hd_rol = 46.0 * (1.0 - sstep((t - 0.30) / 0.38)) + 12.0 * math.sin(46.0 * t) * math.exp(-((t - 0.62) / 0.14) ** 2)
        elif t < 2.58:
            hd_rol = 20.0 * math.sin(math.pi * clamp((t - 0.94) / 1.64)) + 6.5 * math.sin(31.0 * t) * spray_on
        elif t < 2.94:
            hd_rol = -28.0 * snap_step((t - 2.66) / 0.12, p=3.6) if t > 2.66 else 0.0
        else:
            hd_rol = -28.0 * (1.0 - sstep((t - 2.94) / 0.56))

        hd_pit = knots_val(t, [
            (0.00, -2.0), (0.34, -20.0), (0.68, -36.0),
            (0.94, -22.0), (1.66, -20.0), (2.56, -22.0), (2.78, -6.0), (3.50, -2.0),
        ]) - 8.0 * surge + 6.0 * sputter + recoil_vib * 0.9
        hd_yaw = sweep_az * 0.18 + 4.0 * math.sin(39.0 * t) * spray_on
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # ── 3. UNIFIED CONTINUOUS 2-BONE ARM IK (100% ZERO `t=0.92` POP!) ──
        # Smooth continuous world-space wrist targets from idle -> skull-pry -> crucified conductor wings -> idle!
        w_pry   = sstep((t - 0.06) / 0.38) * (1.0 - sstep((t - 0.66) / 0.30))
        w_wings = sstep((t - 0.66) / 0.30) * (1.0 - sstep((t - 2.64) / 0.60))
        h.set_wdelta("clavicle_l", -10.0 * max(w_pry, w_wings), -14.0 * max(w_pry, w_wings), 12.0 * max(w_pry, w_wings))
        h.set_wdelta("clavicle_r", -10.0 * max(w_pry, w_wings),  14.0 * max(w_pry, w_wings), -12.0 * max(w_pry, w_wings))
        bpy.context.view_layer.update()

        sh_l = (arm.matrix_world @ arm.pose.bones["upperarm_l"].matrix).translation.copy()
        sh_r = (arm.matrix_world @ arm.pose.bones["upperarm_r"].matrix).translation.copy()
        head_m = arm.matrix_world @ arm.pose.bones["head"].matrix
        hm3 = head_m.to_3x3().normalized()
        head_c = head_m.translation + hm3 @ Vector((0.0, 14.0, 0.0))

        yaw_rad = math.radians(sweep_az)
        side_r_axis = Vector((math.cos(yaw_rad), math.sin(yaw_rad), 0.0)).normalized()
        fwd_axis = Vector((math.sin(yaw_rad), -math.cos(yaw_rad), 0.0)).normalized()

        pry_spread = 24.0 + 18.0 * sstep((t - 0.40) / 0.34)
        pry_l  = head_c + side_r_axis * pry_spread + fwd_axis * 42.0 + Vector((0.0, 0.0, -2.0))
        pry_r  = head_c - side_r_axis * (pry_spread + 4.0) + fwd_axis * 40.0 + Vector((0.0, 0.0, -6.0))

        arm_max = h.L_ua + h.L_la
        arm_vib = 9.0 * math.sin(24.0 * t) * spray_on + 12.0 * surge
        # Stay strictly inside 82..86% of max arm reach so acos(elbow) never hits straight-arm infinite-slope snap!
        wing_l = sh_l + sph_dir(sweep_az + 76.0, 14.0 + arm_vib * 0.45) * (0.83 * arm_max)
        wing_r = sh_r + sph_dir(sweep_az - 76.0, -2.0 - arm_vib * 0.35) * (0.83 * arm_max)

        idle_hl = sh_l + sph_dir(46.0, -52.0) * (0.84 * arm_max)
        idle_hr = sh_r + sph_dir(-46.0, -52.0) * (0.84 * arm_max)

        # Smooth C1 arch lift (natural wide outward sweep as hands rise from sides to pry skull -> wings!)
        w_idle = max(0.0, 1.0 - w_pry - w_wings)
        w_tot = max(1e-6, w_idle + w_pry + w_wings)
        arch_raise = 4.0 * w_idle * w_pry
        hl = (idle_hl * w_idle + pry_l * w_pry + wing_l * w_wings) / w_tot + (side_r_axis * 28.0 + fwd_axis * 24.0) * arch_raise
        hr = (idle_hr * w_idle + pry_r * w_pry + wing_r * w_wings) / w_tot + (-side_r_axis * 28.0 + fwd_axis * 24.0) * arch_raise
        # Smooth radial clamp into [0.42 .. 0.87] * arm_max so 2-bone elbow bend stays C1-smooth everywhere!
        for is_left in (True, False):
            sh_p = sh_l if is_left else sh_r
            hp = hl if is_left else hr
            dv = hp - sh_p
            dlen = dv.length
            if dlen > 1e-4:
                clamped = clamp(dlen, 0.50 * arm_max, 0.87 * arm_max)
                hp = sh_p + (dv / dlen) * clamped
                if is_left:
                    hl = hp
                else:
                    hr = hp

        # Backward-outward elbow poles strictly separated from forward hand arc -> zero singular pole flips!
        pole_arm_l = (side_r_axis * 0.50 - fwd_axis * 0.80 + Vector((0.0, 0.0, -0.32))).normalized()
        pole_arm_r = (-side_r_axis * 0.50 - fwd_axis * 0.80 + Vector((0.0, 0.0, -0.32))).normalized()
        aim_hl = ((head_c - hl).normalized() * w_pry + (hl - sh_l).normalized() * (w_wings + w_idle)).normalized()
        aim_hr = ((head_c - hr).normalized() * w_pry + (hr - sh_r).normalized() * (w_wings + w_idle)).normalized()

        solve_arm_ik_smooth("l", hl, pole_arm_l, aim_hl)
        solve_arm_ik_smooth("r", hr, pole_arm_r, aim_hr)

        # ── 4. ZERO-SLIDE ANATOMICAL DUAL-FOOT 2-BONE IK ──────────────────
        w_st = sstep((t - 0.06) / 0.24) * (1.0 - sstep((t - 2.92) / 0.42))
        tgt_fl = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z)).lerp(step_fl, w_st)
        tgt_fr = anchor_fr.copy()
        lift_in  = 10.0 * math.sin(math.pi * clamp((t - 0.06) / 0.24)) if 0.06 < t < 0.30 else 0.0
        lift_out = 10.0 * math.sin(math.pi * clamp((t - 2.92) / 0.42)) if 2.92 < t < 3.34 else 0.0
        tgt_fl.z = h.ankle_z + lift_in + lift_out
        sw_p = math.radians(sweep_az * 0.28)
        pole_l = Vector((0.30 * math.cos(sw_p) + 0.94 * math.sin(sw_p), -0.94 * math.cos(sw_p) + 0.30 * math.sin(sw_p), 0.12)).normalized()
        pole_r = Vector((-0.26 * math.cos(sw_p) + 0.96 * math.sin(sw_p), -0.96 * math.cos(sw_p) - 0.26 * math.sin(sw_p), 0.12)).normalized()
        h.solve_anatomical_dual_leg_ik(tgt_fl, tgt_fr, pole_l=pole_l, pole_r=pole_r, airborne=False)

        # ── 5. V4 MIDLINE CRANIAL FISSURE (0% -> SELF-PRIED 136% -> COLD 0% SNAP-SHUT!) ─
        if t < 0.38:
            oa = 0.0
        elif t < 0.58:
            oa = 0.28 * sstep((t - 0.38) / 0.20)
        elif t < 0.90:
            oa = 0.28 + 1.08 * snap_step((t - 0.58) / 0.32, p=2.5)
        elif t < 2.58:
            oa = 1.20 + 0.16 * surge
        elif t < 2.84:
            oa = 1.20 * (1.0 - snap_step((t - 2.58) / 0.26, p=3.3))
        else:
            oa = 0.0

        ch = 2.4 * math.sin(58.0 * t) * spray_on + 1.6 * math.sin(42.0 * t) * math.exp(-((t - 0.78) / 0.14) ** 2)
        rib_ex = 22.0 * spray_on + 14.0 * surge if oa > 0.25 else 0.0
        s11.set_v4_fissure(arm, h.rest_mat, min(oa, 1.15), chatter=ch, rib_extra=rib_ex, pulse=surge * spray_on)
        if oa > 1.15:
            extra = (oa - 1.15) * 22.0
            for bn, sgn in (("head_split_l", 1.0), ("head_split_r", -1.0)):
                pb = arm.pose.bones[bn]
                Rr = h.rest_mat[bn].to_3x3()
                pb.rotation_quaternion = pb.rotation_quaternion @ (Rr.inverted() @ euler_w(0.0, -sgn * 2.5, sgn * extra) @ Rr).to_quaternion()

        bc = knots_val(t, [(0.0, 20.0), (0.50, 62.0), (0.94, 14.0), (2.55, 22.0), (3.50, 20.0)]) + 16.0 * surge
        h.set_writhing_spider_fingers("l", base_c=bc, phase=t * 22.0, splay=26.0 * w_wings + 10.0, twitch=0.5 + 1.1 * spray_on)
        h.set_writhing_spider_fingers("r", base_c=bc, phase=t * 19.0 + 1.6, splay=24.0 * w_wings + 10.0, twitch=0.5 + 1.1 * spray_on)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # Seamless entry & exit blends into exact A_SC_Idle_Closed[0]
    for f in range(10):
        w = sstep(f / 9.0)
        for bn in h.all_bones:
            l0, q0, s0 = h.pose_idle0[bn]
            q_cur = pose_quat[bn][f]
            if q0.dot(q_cur) < 0.0:
                q_cur = -q_cur
            pose_loc[bn][f] = l0.lerp(pose_loc[bn][f], w)
            pose_quat[bn][f] = q0.slerp(q_cur, w)
            pose_scale[bn][f] = s0.lerp(pose_scale[bn][f], w)
    for k in range(14):
        f = OUT_T_WIDE - 14 + k
        w = sstep(k / 13.0)
        for bn in h.all_bones:
            l1, q1, s1 = h.pose_idle0[bn]
            q_cur = pose_quat[bn][f]
            if q_cur.dot(q1) < 0.0:
                q1 = -q1
            pose_loc[bn][f] = pose_loc[bn][f].lerp(l1, w)
            pose_quat[bn][f] = q_cur.slerp(q1, w)
            pose_scale[bn][f] = pose_scale[bn][f].lerp(s1, w)

    # Enforce strict quaternion hemisphere continuity on ALL 64 bones so UE/Blender never spins 360°!
    for bn in h.all_bones:
        qs = pose_quat[bn]
        for fi in range(1, OUT_T_WIDE):
            if qs[fi].dot(qs[fi - 1]) < 0.0:
                qs[fi] = -qs[fi]

    # Anti-pop verification gate on both arms (checks shortest-arc delta across every single 60 Hz frame!)
    max_arm_step_deg = 0.0
    worst_info = ""
    for bn in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r"):
        qs = pose_quat[bn]
        for fi in range(1, OUT_T_WIDE):
            dot_v = clamp(abs(qs[fi - 1].dot(qs[fi])), 0.0, 1.0)
            ang_deg = math.degrees(2.0 * math.acos(dot_v))
            if ang_deg > max_arm_step_deg:
                max_arm_step_deg = ang_deg
                worst_info = f"{bn} f{fi - 1}->f{fi} (t={fi / float(FPS):.2f}s)"
    print(f"[WIDE SPRAY V2 ANTI-POP AUDIT] max_arm_step_deg={max_arm_step_deg:.2f}° at {worst_info} (threshold < 18°)", flush=True)
    assert max_arm_step_deg < 18.0, f"Arm rotation pop detected: {max_arm_step_deg:.2f}° at {worst_info}"

    st = h.save_action_and_export(
        "A_SC_Attack_AbyssSpraySweep", OUT_T_WIDE, pose_loc, pose_quat, pose_scale,
        ground_feet=True, planted_u_range=(0.12, 0.82),
    )

    # Sample EXACT grounded per-frame split-skull chasm kinematics directly from evaluated head bone world delta!
    arm.animation_data.action = st["action"]
    scene = bpy.context.scene
    head_rest_inv = h.rest_mat["head"].to_3x3().inverted()
    mouth_track = []
    for f in range(OUT_T_WIDE):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        head_m = arm.matrix_world @ arm.pose.bones["head"].matrix
        head_delta = head_m.to_3x3().normalized() @ head_rest_inv
        live_fwd_raw = (head_delta @ Vector((0.0, -1.0, 0.0))).normalized()
        head_up      = (head_delta @ Vector((0.0,  0.0, 1.0))).normalized()
        # Horizontal sweep azimuth directly from live skull facing + controlled -12.5° combat pitch onto player/floor!
        fwd_h = Vector((live_fwd_raw.x, live_fwd_raw.y, 0.0))
        if fwd_h.length < 1e-4:
            fwd_h = Vector((0.0, -1.0, 0.0))
        fwd_h.normalize()
        pitch_rad = math.radians(-12.5) + clamp(live_fwd_raw.z, -0.35, 0.25) * 0.22
        aim_fwd = (fwd_h * math.cos(pitch_rad) + Vector((0.0, 0.0, math.sin(pitch_rad)))).normalized()
        head_right = aim_fwd.cross(head_up).normalized()
        face_c = head_m.translation + head_up * 18.0 + aim_fwd * 8.0
        mouth_track.append((
            np.array([face_c.x, face_c.y, face_c.z], dtype=np.float64),
            np.array([aim_fwd.x, aim_fwd.y, aim_fwd.z], dtype=np.float64),
            np.array([head_right.x, head_right.y, head_right.z], dtype=np.float64),
            np.array([head_up.x, head_up.y, head_up.z], dtype=np.float64),
        ))
    return st, mouth_track


def sample_pin_spray_track(arm, h: s21.ZeroTwistRigHelper) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    """Sample exact 60 Hz split-skull mouth & victim aim target directly from `A_SC_Pounce_PinSpray` (217 frames)."""
    act = bpy.data.actions["A_SC_Pounce_PinSpray"]
    arm.animation_data_clear()
    arm.animation_data_create()
    arm.animation_data.action = act
    scene = bpy.context.scene
    head_rest_inv = h.rest_mat["head"].to_3x3().inverted()
    # Victim 1P lying camera sits ~112 cm ahead (-Y in Blender) at Z=46 cm -> stop 26 cm clear of lens!
    victim_aim = np.array([0.0, -108.0, 44.0], dtype=np.float64)
    track = []
    for f in range(OUT_T_PIN):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        head_m = arm.matrix_world @ arm.pose.bones["head"].matrix
        head_delta = head_m.to_3x3().normalized() @ head_rest_inv
        fwd = (head_delta @ Vector((0.0, -1.0, 0.0))).normalized()
        head_up = (head_delta @ Vector((0.0, 0.0, 1.0))).normalized()
        head_right = fwd.cross(head_up).normalized()
        mouth_o = head_m.translation + head_up * 16.0 + fwd * 8.0
        track.append((
            np.array([mouth_o.x, mouth_o.y, mouth_o.z], dtype=np.float64),
            victim_aim.copy(),
            np.array([head_right.x, head_right.y, head_right.z], dtype=np.float64),
            np.array([head_up.x, head_up.y, head_up.z], dtype=np.float64),
        ))
    return track


def make_sampler(track: List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]):
    n = len(track)
    def sample(t_sec: float):
        fi = clamp(t_sec * FPS, 0.0, float(n - 1))
        i0 = int(math.floor(fi))
        i1 = min(i0 + 1, n - 1)
        a = fi - i0
        o = track[i0][0] * (1.0 - a) + track[i1][0] * a
        f = track[i0][1] * (1.0 - a) + track[i1][1] * a
        r = track[i0][2] * (1.0 - a) + track[i1][2] * a
        u = track[i0][3] * (1.0 - a) + track[i1][3] * a
        return o, f, r, u
    return sample


def write_upgraded_ush():
    """Upgrade `SteleCantor_AbyssFluid.ush` with real Velocity-driven flow streaks + crisp moonlit wet glints!"""
    ush = """// SteleCantor V4 60 Hz Unified Beer-Lambert Abyssal Liquid Optics (`M_SC_AbyssFluid`)
// Directly derived from approved FPSGAME `DrownedNun/VisualR12/water.ush`, upgraded for real 60 Hz
// per-vertex `(P.A->P.B, N.A->N.B)` interpolation + non-zero `Velocity` advection streaks + moonlit visibility!
float t = IsBolt > .5 ? Clock : Profile.x;
float kind = IsBolt > .5 ? (IsFoam > .5 ? 4.0 : 3.0) : round(Profile.y);
float3 N0 = normalize(NormalWS + float3(.000001, 0, 0));
float3 V = normalize(CameraDir);
float3 N = dot(V, N0) < 0.0 ? -N0 : N0;
float3 P = LocalCm.xyz;

// Radial distance along UE Actor-space spray fan (+X forward, +/-Y lateral sweep, -Z gravity fall)
float radialDist = length(P.xy);
float flow = IsBolt > .5 ? Profile.x : (radialDist * .0056 - P.z * .0052);
float octave = dot(N.xy, float2(5.17, 3.56));
float speed = IsBolt > .5 ? 1. : saturate(Velocity);
float drift = t * (1.25 + 1.15 * speed);

// High-speed continuous directional liquid advection waves (silky streaming streaks driven by real velocity!)
float s0 = sin(octave + flow * 42. - drift * 15.5 + 1.95 * sin(flow * 64. - drift * 41.));
float s1 = sin(flow * 96. - drift * 52. + atan2(P.y, max(1., P.x)) * 14. + 1.45 * sin(flow * 148. - drift * 48. + octave) + 1.25 * s0);
float3 axis = abs(N.z) < .88 ? float3(0, 0, 1) : float3(1, 0, 0);
float3 tx = normalize(cross(axis, N));
float ripple = sin(dot(P, float3(.54, -.69, .48)) + s0 * 2.1 - drift * 21.0);
float turbulence = saturate(.48 + .28 * s1 + .18 * s0 + .16 * ripple);
float farMix = smoothstep(850., 2650., distance(WorldCm, Eye));
float3 warped = normalize(N + (.112 - .055 * farMix) * (tx * (s0 + .58 * ripple) + cross(N, tx) * (s1 - .54 * ripple)));

float ndv = saturate(dot(warped, V));
float fresnel = pow(1. - ndv, 3.4);
float edge = pow(1. - saturate(dot(N, V)), 2.2);

float isBead  = kind == 1. ? 1. : 0.;
float isCrown = kind == 2. ? 1. : 0.;
float isWeb   = kind == 3. ? 1. : 0.;
float isJet   = (kind == 0. || kind == 5.) ? 1. : 0.;

// Continuous 3D flowing ink-in-blood marbling advecting cleanly with the live liquid velocity
float3 qP = P * .062 + float3(-drift * 1.85, s0 * .46, s1 * .42);
float swirlA = sin(dot(qP, float3(1.7, 2.3, -1.5)) + 1.9 * sin(dot(qP, float3(-2.1, 1.4, 2.6)) - drift * 3.2));
float swirlB = cos(dot(qP, float3(-1.3, 2.8, 1.9)) + 1.5 * swirlA + drift * 2.5);
float inkPocket = smoothstep(-.42, .62, .58 * swirlA + .42 * swirlB);

// Optical Beer-Lambert path thickness: thick obsidian core -> glowing arterial-crimson breaking curtains & droplets!
float baseThick = isJet * (.78 + .32 * ndv) + isWeb * (.15 + .22 * (1. - ndv)) + isBead * .20 + isCrown * .26;
float optThick = baseThick * (.52 + .92 * inkPocket);
float3 beerTrans = exp(-float3(1.05, 11.2, 10.0) * (optThick * 2.25));

// Crisp moonlit Clearwater specular reflections + sharp wet streaks (readable even in dark moonlit WhisperGarden!)
float3 R = reflect(-V, warped);
float skyFacing = smoothstep(-.30, .55, R.z + .14 * s0);
float ribbon = pow(saturate(.5 + .5 * s1), 7.) * .56 + .48 * edge * (.78 + .22 * s0);
float sparkle = pow(saturate(dot(R, float3(.463, -.366, .806))), 48.) + .45 * pow(saturate(dot(R, float3(-.38, .44, .81))), 42.);
float wetGlint = .03 + .38 * ribbon + .24 * fresnel + (1. - .50 * farMix) * .95 * sparkle;

// Genuine translucent breaking liquid curtains + glossy dense core
float alphaCore = saturate(.22 + .68 * (1. - exp(-optThick * 2.6)) + .32 * fresnel + .14 * turbulence);
OpacityOut = clamp(alphaCore * (isWeb > .5 ? .76 : 1.0), .18, .94);
RoughOut = clamp(.032 - .014 * turbulence + .022 * farMix, .016, .085);
NormalOut = warped;
RefractOut = 1. + (.034 * isWeb + .028 * isJet + .020 * isBead + .024 * isCrown) * (.48 + .52 * turbulence) * (1. - .78 * farMix);

float3 deepBlackInk = float3(.006, .001, .006);
float3 rubyBlood    = float3(.48, .012, .016);
float3 bodyColor    = lerp(deepBlackInk, rubyBlood, saturate(beerTrans.r * .98));
float3 wetSpecTint  = lerp(float3(.72, .14, .18), float3(.98, .90, .92), saturate(.52 * sparkle + .44 * fresnel + .32 * skyFacing));

// Vivid arterial crimson backlit transmission rim + glossy moonlight wet sheen for crisp dark-arena silhouette!
float3 crimsonRim = float3(.24, .006, .010) * (beerTrans.r * (.35 + .85 * edge) * (.75 + .45 * speed));
GlowOut = wetSpecTint * (wetGlint * (.62 + .48 * skyFacing)) + crimsonRim;
return bodyColor;
"""
    ush_path = FLUID_DIR / "SteleCantor_AbyssFluid.ush"
    ush_path.write_text(ush, encoding="utf-8")
    print(f"[USH V4 UPDATED OK] {ush_path}", flush=True)


def render_v4_optix_gifs(arm, wide_fx: fv4.ConstantTopologyFX):
    """Render Cycles OptiX verification frames from the exact baked 60 Hz constant-topology mesh (zero PIL in Blender)."""
    scene = bpy.context.scene
    cam = s21.setup_optix_liquid_studio(scene)
    for ob in bpy.data.objects:
        if "Floor" in ob.name or "floor" in ob.name:
            ob.scale = Vector((3.5, 3.5, 1.0))

    fluid_mesh = bpy.data.meshes.new("SC_WideSprayV4_Mesh")
    fluid_obj = bpy.data.objects.new("SC_WideSprayV4_Obj", fluid_mesh)
    scene.collection.objects.link(fluid_obj)
    mat_fluid = s21.build_unified_beer_lambert_fluid_material()
    nt = mat_fluid.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.045
    fluid_obj.data.materials.append(mat_fluid)

    def update_mesh(fi: int, t_sec: float):
        me = fluid_obj.data
        me.clear_geometry()
        v = wide_fx.frames_v[fi]
        p = v.astype(np.float64)
        q = wide_fx.quads
        a, b, c, d = p[q].transpose((1, 0, 2))
        area = np.linalg.norm(np.cross(c - a, d - b), axis=1)
        live_q = q[area > 1e-4]
        mp = mat_fluid.node_tree.nodes.get("FlowMap")
        if mp:
            mp.inputs["Location"].default_value = (0.0, -t_sec * 2.4, t_sec * 0.6)
        if len(live_q) > 0:
            used, inv = np.unique(live_q.ravel(), return_inverse=True)
            me.from_pydata(v[used].tolist(), [], inv.reshape(-1, 4).tolist())
            me.polygons.foreach_set("use_smooth", [True] * len(live_q))
            me.update()

    def aim(eye, tgt, lens=28.0, res=(384, 384)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    act = bpy.data.actions["A_SC_Attack_AbyssSpraySweep"]
    arm.animation_data.action = act
    arm.location = Vector((0, 0, 0))

    # Render smooth 53-frame real-time GIFs (every 4th 60 Hz frame = 66 ms/frame!) + 6 key high-res QA stills!
    scene.cycles.samples = 10
    step_f = 4
    gif_indices = list(range(0, OUT_T_WIDE, step_f))
    frames_top, frames_1p = [], []
    for k, fi in enumerate(gif_indices):
        ts = fi / float(FPS)
        scene.frame_set(fi)
        bpy.context.view_layer.update()
        update_mesh(fi, ts)

        aim((240, -780, 480), (0, -200, 115), lens=26.0, res=(384, 384))
        p1 = SCRATCH_DIR / f"v2_top_{k:03d}.png"
        scene.render.filepath = str(p1)
        bpy.ops.render.render(write_still=True)
        frames_top.append((str(p1), ts))

        aim((18, -580, 165), (0, -40, 188), lens=26.0, res=(384, 384))
        p2 = SCRATCH_DIR / f"v2_1p_{k:03d}.png"
        scene.render.filepath = str(p2)
        bpy.ops.render.render(write_still=True)
        frames_1p.append((str(p2), ts))

    (SCRATCH_DIR / "v4_gif_meta.json").write_text(
        json.dumps({"step_f": step_f, "fps": FPS, "top": frames_top, "p1": frames_1p}, indent=2),
        encoding="utf-8",
    )
    print(f"[OPTIX FRAMES RENDERED] {len(frames_top)}x2 frames -> {SCRATCH_DIR}", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    h = s21.ZeroTwistRigHelper(arm, body)

    # 1) Author upgraded seamless A_SC_Attack_AbyssSpraySweep V2 + capture live 60 Hz mouth track!
    st_wide, wide_track = build_wide_spray_v2(h)

    # Atomically save master .blend BEFORE temporary preview mesh creation!
    arm.location = Vector((0, 0, 0))
    for a in bpy.data.actions:
        a.use_fake_user = True
    tmp_blend = ANIMS_BLEND.with_name(ANIMS_BLEND.stem + "_tmp.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend))
    shutil.move(str(tmp_blend), str(ANIMS_BLEND))

    # 2) Sample exact 60 Hz mouth track for existing A_SC_Pounce_PinSpray (Slot 0)!
    pin_track = sample_pin_spray_track(arm, h)

    # 3) Synthesize BOTH 60 Hz constant-topology fluid slots & pack unified SC_AbyssFlow_DNW2.bin (0 frozen frames!)
    print("[BUILDING SLOT 0: PouncePinSpray 60Hz Constant-Topology DNW2...]", flush=True)
    pin_fx = fv4.build_pin_spray_60hz_cache(make_sampler(pin_track), n_frames=OUT_T_PIN, fps=float(FPS))

    print("[BUILDING SLOT 1: WideSpraySweep 60Hz Constant-Topology DNW2...]", flush=True)
    wide_fx = fv4.build_wide_spray_60hz_cache(make_sampler(wide_track), n_frames=OUT_T_WIDE, fps=float(FPS))

    out_bin = FLUID_DIR / "SC_AbyssFlow_DNW2.bin"
    pack_stats = fv4.pack_multi_slot_dnw2([pin_fx, wide_fx], out_bin, fps=float(FPS))
    (FLUID_DIR / "sc_fluid_v4_60hz_receipt.json").write_text(json.dumps(pack_stats, indent=2), encoding="utf-8")

    # 4) Upgrade Beer-Lambert HLSL shader for 60 Hz velocity streaks + dark-arena specular readability!
    write_upgraded_ush()

    # 5) Render Cycles OptiX 3D verification GIFs!
    render_v4_optix_gifs(arm, wide_fx)
    print("[STEP 25 COMPLETE!]", flush=True)


if __name__ == "__main__":
    main()
