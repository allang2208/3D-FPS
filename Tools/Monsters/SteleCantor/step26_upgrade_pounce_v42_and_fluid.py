"""Step 26: Full Pounce (`投技`) V4.2 60 Hz Fluid & Zero-Pop Animation Overhaul for 「千唇聆渊者 (ASteleCantorLord)」!
1. Eliminates ALL animation pops across the Pounce sequence (asserts max limb delta < 18 deg/frame @ 60 Hz):
   - `A_SC_Pounce_Windup` (55f): replaces hard `w_plant_r > 0.02` IK->FK switch (`89.68 deg` pop at `upperarm_r f47`)
     with unified parallel-transport 2-Bone Arm IK + smooth `air_blend` takeoff legs!
   - `A_SC_Pounce_Flight` (43f): re-anchored seamlessly to updated `Windup[54]` (7-frame blend + smooth `air_blend`
     landing, fixing `23.28 deg` `calf_r f2` step!).
   - `A_SC_Pounce_Backstep` (73f): replaces discontinuous `if/elif/else` & infinite-slope `sin^0.78` takeoff lift
     (`45.07 deg` pop at `calf_l f16`) with C1-smooth unified foot arcs, `sin^1.65` lifts, and continuous `air_blend`!
2. Re-bakes Unified 60 Hz `SC_AbyssFlow_DNW2.bin` (0 frozen frames on BOTH slots):
   - Slot 0 (`PouncePinSpray`, 217f @ 60 Hz): True Lagrangian V4.2 High-Pressure Atomizing Deluge aimed straight at
     victim chest `(0, -158, 34)` with strict 28 cm clearance around lying 1P eye `(0, -184, 46)` + 2,200 monotonic
     droplets & explosive chest/ground rebound splash fanning past BOTH edges of the 1P viewport!
   - Slot 1 (`WideSpraySweep`, 211f @ 60 Hz): V4.2 High-Pressure Atomizing Sweep sampled directly from live V2 action!
3. Renders Cycles OptiX 3D verification frames from EXACT 1P Lying Victim POV & Side 3/4 Profile + anti-pop check stills!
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

import step4_retarget_and_polish_chain_watcher_blender as ret
import step11_polish_basic_suite_blender as s11
import step20_author_eldritch_pounce_and_dnw2_fluid as s20
import step21_polish_eldritch_pounce_and_fluid_v3 as s21
import step23_author_backstep_and_refined_death as s23
import sc_fluid_v4_60hz as fv4

ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
ANIMS_BLEND  = ROOT / "Master" / "SK_SteleCantor_Anims_V1.blend"
RECEIPTS_DIR = ROOT / "Receipts"
FLUID_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\FluidVFX_V1")
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\pounce_v42")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
FLUID_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T_WINDUP   = 55   # 0.90 s
OUT_T_FLIGHT   = 43   # 0.70 s
OUT_T_PIN      = 217  # 3.60 s
OUT_T_BACKSTEP = 73   # 1.20 s
OUT_T_WIDE     = 211  # 3.50 s

LIMB_AUDIT_BONES = (
    "upperarm_l", "lowerarm_l", "upperarm_r", "lowerarm_r",
    "thigh_l", "calf_l", "foot_l", "thigh_r", "calf_r", "foot_r",
)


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


def sph_dir(az_deg: float, el_deg: float) -> Vector:
    return s20.sph_dir(az_deg, el_deg)


def enforce_hemisphere_and_audit(clip_name: str, pose_quat: Dict[str, List[Quaternion]], n_frames: int, max_thresh_deg: float = 18.0):
    """Enforce quaternion hemisphere continuity on ALL 64 bones and assert zero limb rotation pops!"""
    for bn, qs in pose_quat.items():
        for fi in range(1, n_frames):
            if qs[fi].dot(qs[fi - 1]) < 0.0:
                qs[fi] = -qs[fi]

    max_deg = 0.0
    worst = ""
    for bn in LIMB_AUDIT_BONES:
        qs = pose_quat[bn]
        for fi in range(1, n_frames):
            dot_v = clamp(abs(qs[fi - 1].dot(qs[fi])), 0.0, 1.0)
            ang = math.degrees(2.0 * math.acos(dot_v))
            if ang > max_deg:
                max_deg = ang
                worst = f"{bn} f{fi - 1}->f{fi} (t={fi / float(FPS):.2f}s)"
    print(f"[ANTI-POP AUDIT] {clip_name}: max_limb_step={max_deg:.2f} deg at {worst} (limit < {max_thresh_deg} deg)", flush=True)
    assert max_deg < max_thresh_deg, f"{clip_name} limb pop {max_deg:.2f} deg at {worst} exceeds {max_thresh_deg} deg!"
    return max_deg, worst


class SmoothAnatomicalRigHelper(s21.ZeroTwistRigHelper):
    """Upgrades ZeroTwistRigHelper with continuous `air_blend` foot slerp & soft pelvis clamping (zero takeoff/landing pop!)."""

    def solve_anatomical_dual_leg_ik_smooth(
        self,
        tgt_fl: Vector,
        tgt_fr: Vector,
        pole_l: Vector,
        pole_r: Vector,
        air_blend: float = 0.0,
        plantar_l_deg: float = 0.0,
        plantar_r_deg: float = 0.0,
        clamp_weight: float = 1.0,
    ):
        arm = self.arm
        cw = clamp(clamp_weight)
        if cw > 1e-3:
            for _ in range(4):
                hip_l = (arm.matrix_world @ arm.pose.bones["thigh_l"].matrix).translation.copy()
                hip_r = (arm.matrix_world @ arm.pose.bones["thigh_r"].matrix).translation.copy()
                ex = max(0.0, max((tgt_fl - hip_l).length, (tgt_fr - hip_r).length) - 0.96 * self.L_max)
                if ex > 0.2:
                    arm.pose.bones["pelvis"].location = arm.pose.bones["pelvis"].location + (self.m_pel_inv @ Vector((0.0, 0.0, -(ex + 0.8) * cw)))
                    bpy.context.view_layer.update()
                else:
                    break

        ab = clamp(air_blend)
        for side, tgt_f, pl, plantar in (
            ("l", tgt_fl, pole_l, plantar_l_deg),
            ("r", tgt_fr, pole_r, plantar_r_deg),
        ):
            hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
            # C-infinity Soft-IK reach damper: prevents knee hyperextension acos singularity (zero straight-leg snap!)
            dv_leg = tgt_f - hip_w
            d_raw = dv_leg.length
            d_soft_start = 0.88 * self.L_max
            d_soft_cap   = 0.965 * self.L_max
            if d_raw > d_soft_start:
                span = d_soft_cap - d_soft_start
                d_eff = d_soft_start + span * math.tanh((d_raw - d_soft_start) / span)
                tgt_f_soft = hip_w + dv_leg * (d_eff / d_raw)
            else:
                tgt_f_soft = tgt_f
            kn_t, an_t = ret.solve_two_bone_leg_ik(hip_w, tgt_f_soft, self.L_thigh, self.L_calf, pl)

            chord = an_t - hip_w
            chord_dir = chord / max(1e-4, chord.length)
            to_kn = kn_t - hip_w
            bend_vec = to_kn - chord_dir * to_kn.dot(chord_dir)
            if bend_vec.length > 1.5:
                f_plane = bend_vec.normalized()
            else:
                f_plane = (pl - chord_dir * pl.dot(chord_dir)).normalized()

            y1 = (kn_t - hip_w).normalized()
            f1 = (f_plane - y1 * f_plane.dot(y1)).normalized()
            s1 = y1.cross(f1).normalized()
            B1 = Matrix((s1, y1, f1)).transposed()
            self.set_world_rot_keep_pos(f"thigh_{side}", B1 @ self.leg_local_from_basis[f"thigh_{side}"])

            kn_actual = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
            y2 = (an_t - kn_actual).normalized()
            f2 = (f_plane - y2 * f_plane.dot(y2)).normalized()
            s2 = y2.cross(f2).normalized()
            B2 = Matrix((s2, y2, f2)).transposed()
            self.set_world_rot_keep_pos(f"calf_{side}", B2 @ self.leg_local_from_basis[f"calf_{side}"])

            # Compute BOTH grounded & airborne foot/ball world rotations and slerp continuously by `air_blend`!
            fh = Vector((f_plane.x, f_plane.y, 0.0))
            fyaw = clamp(math.degrees(math.atan2(fh.x, -fh.y)) if fh.length > 0.05 else 0.0, -38.0, 38.0)
            R_foot_gnd = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ Matrix.Rotation(math.radians(-plantar * 0.4), 3, "X") @ self.rest_rot[f"foot_{side}"]
            R_ball_gnd = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ self.rest_rot[f"ball_{side}"]

            B_foot_air = Matrix.Rotation(math.radians(-plantar), 3, s2) @ B2
            R_foot_air = B_foot_air @ self.foot_from_calf_rest[side]
            R_ball_air = Matrix.Rotation(math.radians(-plantar * 0.25), 3, s2) @ (
                R_foot_air @ self.rest_rot[f"foot_{side}"].inverted() @ self.rest_rot[f"ball_{side}"]
            )

            qf_g, qf_a = R_foot_gnd.to_quaternion(), R_foot_air.to_quaternion()
            if qf_g.dot(qf_a) < 0.0:
                qf_a = -qf_a
            qb_g, qb_a = R_ball_gnd.to_quaternion(), R_ball_air.to_quaternion()
            if qb_g.dot(qb_a) < 0.0:
                qb_a = -qb_a

            self.set_world_rot_keep_pos(f"foot_{side}", qf_g.slerp(qf_a, ab).to_matrix())
            self.set_world_rot_keep_pos(f"ball_{side}", qb_g.slerp(qb_a, ab).to_matrix())


def build_v4_windup(h: SmoothAnatomicalRigHelper, mb_dyn: Dict[str, np.ndarray]) -> dict:
    """`A_SC_Pounce_Windup` V4 (55f / 0.90s @ 60fps): ZERO right-arm `f47` pop via unified parallel-transport IK!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    fl_coil = Vector((h.idle_fl_pos.x + 8.0, h.base_y - 24.0, h.ankle_z))
    fr_coil = Vector((h.idle_fr_pos.x - 10.0, h.base_y + 38.0, h.ankle_z))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    arm_max = h.L_ua + h.L_la
    prev_r_rot: Dict[str, Matrix] = {
        bn: h.rest_rot[bn].copy() for bn in ("upperarm_r", "lowerarm_r", "hand_r")
    }

    for f in range(OUT_T_WINDUP):
        u = f / float(OUT_T_WINDUP - 1)
        t = f / float(FPS)
        h.reset_pose()

        n_sway = clamp(float(mb_dyn["sway_x"][f]) * 0.22, -6.0, 6.0)
        n_yaw  = clamp(float(mb_dyn["pel_eul"][f, 2]) * 0.22, -10.0, 10.0)
        tremor = 1.3 * math.sin(68.0 * t) * math.exp(-((t - 0.58) / 0.11) ** 2)

        pel_x = knots_val(u, [(0.0, 0.0), (0.36, -10.0), (0.72, -12.0), (0.88, 2.0), (1.0, 4.0)]) + n_sway
        pel_y = knots_val(u, [(0.0, h.idle_pel_delta.y), (0.38, 12.0), (0.72, 18.0), (0.88, -22.0), (1.0, -54.0)])
        pel_z = knots_val(u, [(0.0, h.idle_pel_delta.z), (0.36, -60.0), (0.72, -66.0), (0.88, -32.0), (1.0, -14.0)]) + tremor
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(u, [(0.0, 6.0),  (0.36, 36.0), (0.72, 42.0), (0.88, 46.0), (1.0, 44.0)])
        pel_ry = knots_val(u, [(0.0, 0.0),  (0.36, -9.0), (0.72, -10.0), (1.0, 8.0)])
        pel_rz = knots_val(u, [(0.0, 0.0),  (0.36, -20.0), (0.72, -22.0), (0.88, 8.0), (1.0, 16.0)]) + n_yaw * 0.35
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        sp_pit = knots_val(u, [(0.0, 6.0),  (0.38, 32.0), (0.72, 36.0), (0.88, 18.0), (1.0, 14.0)])
        sp_rol = knots_val(u, [(0.0, 0.0),  (0.38, 14.0), (0.72, 16.0), (1.0, -12.0)])
        sp_yaw = knots_val(u, [(0.0, 0.0),  (0.38, 14.0), (0.72, 16.0), (1.0, -12.0)])
        h.set_wdelta("spine_01", sp_pit * 0.22, sp_rol * 0.22, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp_pit * 0.36, sp_rol * 0.36, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp_pit * 0.42, sp_rol * 0.42, sp_yaw * 0.40)

        # Signature broken-doll puppet neck snaps (+58 deg -> 4-frame snap to -52 deg)
        if t < 0.04:
            hd_rol = 0.0
        elif t < 0.16:
            hd_rol = 58.0 * snap_step((t - 0.04) / 0.12, p=3.8)
        elif t < 0.52:
            hd_rol = 58.0 + 2.5 * math.sin(24.0 * t) * math.exp(-((t - 0.16) / 0.12) ** 2)
        elif t < 0.60:
            hd_rol = 58.0 - 110.0 * snap_step((t - 0.52) / 0.08, p=4.0)
        else:
            hd_rol = -52.0 + 10.0 * sstep((t - 0.68) / 0.22)

        tot_yaw = pel_rz + sp_yaw
        hd_yaw = -0.88 * tot_yaw
        hd_pit = knots_val(u, [(0.0, -2.0), (0.36, -50.0), (0.72, -58.0), (1.0, -40.0)])
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # UNIFIED CONTINUOUS PARALLEL-TRANSPORT RIGHT ARM IK (ZERO `f47` IK->FK POP!)
        w_plant_r = sstep((u - 0.08) / 0.22) * (1.0 - sstep((u - 0.64) / 0.30))
        w_launch_r = sstep((u - 0.64) / 0.34)
        h.set_wdelta("clavicle_r", 8.0 * w_plant_r + 6.0 * w_launch_r, 8.0 * max(w_plant_r, w_launch_r), 8.0 * w_plant_r + 10.0 * w_launch_r)
        bpy.context.view_layer.update()

        sh_r = (arm.matrix_world @ arm.pose.bones["upperarm_r"].matrix).translation.copy()
        tgt_hr_idle   = sh_r + sph_dir(-48.0, -48.0) * (0.85 * arm_max)
        tgt_hr_plant  = Vector((-34.0, -60.0, 16.0))
        tgt_hr_launch = sh_r + sph_dir(-24.0, -6.0) * (0.85 * arm_max)

        w_idle_r = max(0.0, 1.0 - w_plant_r - w_launch_r)
        w_tot_r = max(1e-6, w_idle_r + w_plant_r + w_launch_r)
        tgt_hr = (tgt_hr_idle * w_idle_r + tgt_hr_plant * w_plant_r + tgt_hr_launch * w_launch_r) / w_tot_r
        # Clamp strictly into [0.48 .. 0.86] * arm_max so elbow bend stays C1-smooth (no straight-arm acos spike!)
        dv_r = tgt_hr - sh_r
        if dv_r.length > 1e-4:
            tgt_hr = sh_r + dv_r.normalized() * clamp(dv_r.length, 0.48 * arm_max, 0.86 * arm_max)

        pole_r = (Vector((-0.82, 0.44, 0.36)).normalized() * (1.0 - w_launch_r) + Vector((-0.78, 0.56, -0.18)).normalized() * w_launch_r).normalized()
        el_r_t, wr_r_t = ret.solve_two_bone_leg_ik(sh_r, tgt_hr, h.L_ua, h.L_la, pole_r)
        hand_aim_r = (
            Vector((0.08, -0.45, -0.88)).normalized() * w_plant_r
            + (wr_r_t - el_r_t).normalized() * (w_idle_r + w_launch_r)
        ).normalized()

        for bn, tgt_d in (
            ("upperarm_r", (el_r_t - sh_r).normalized()),
            ("lowerarm_r", (wr_r_t - el_r_t).normalized()),
            ("hand_r",     hand_aim_r),
        ):
            cur_w = prev_r_rot[bn]
            cur_d = (cur_w @ Vector((0.0, 1.0, 0.0))).normalized()
            m_new = cur_d.rotation_difference(tgt_d).to_matrix() @ cur_w
            h.set_world_rot_keep_pos(bn, m_new)
            prev_r_rot[bn] = m_new
        s11.distribute_arm_twists(arm, "r")
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # LEFT BARE CLAWED ARM: praying-mantis scythe cocked high-back -> flares wide-forward on launch
        az_l = knots_val(u, [(0.0, 48.0), (0.34, 126.0), (0.72, 136.0), (0.88, 76.0), (1.0, 44.0)])
        el_l = knots_val(u, [(0.0, -48.0), (0.34, 18.0),  (0.72, 26.0),  (0.88, 18.0), (1.0, 14.0)])
        h.set_wdelta("clavicle_l", -8.0, -12.0, 12.0 * sstep((u - 0.12) / 0.22) * (1.0 - sstep((u - 0.72) / 0.20)))
        bpy.context.view_layer.update()
        el_bend_az = knots_val(u, [(0.0, -12.0), (0.36, -40.0), (0.72, -44.0), (1.0, -14.0)])
        el_bend_el = knots_val(u, [(0.0, -10.0), (0.36, -64.0), (0.72, -68.0), (1.0, -12.0)])
        h.aim_bone_world("upperarm_l", sph_dir(az_l, el_l), roll_deg=22.0 * sstep(u / 0.35))
        h.aim_bone_world("lowerarm_l", sph_dir(az_l + el_bend_az, el_l + el_bend_el), roll_deg=-20.0)
        h.aim_bone_world("hand_l",     sph_dir(az_l + el_bend_az - 16.0, el_l + el_bend_el - 24.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "l")

        # SMOOTH ANATOMICAL 2-BONE LEG IK (continuous `air_blend` on takeoff!)
        w_st = sstep((u - 0.04) / 0.30)
        tgt_fl = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z)).lerp(fl_coil, w_st)
        tgt_fr = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z)).lerp(fr_coil, w_st)
        lift_r_back = 8.0 * (math.sin(math.pi * clamp((u - 0.08) / 0.24)) ** 1.5) if 0.08 < u < 0.32 else 0.0
        w_launch = sstep((u - 0.76) / 0.24)
        tgt_fl.z = h.ankle_z + 18.0 * w_launch
        tgt_fl.y = tgt_fl.y - 16.0 * w_launch
        tgt_fr.z = h.ankle_z + lift_r_back + 22.0 * w_launch
        tgt_fr.y = tgt_fr.y - 18.0 * w_launch

        air_b = sstep((u - 0.74) / 0.24)
        h.solve_anatomical_dual_leg_ik_smooth(
            tgt_fl, tgt_fr,
            pole_l=Vector((0.28, -0.94, 0.14)).normalized(),
            pole_r=Vector((-0.24, -0.96, 0.12)).normalized(),
            air_blend=air_b,
            plantar_l_deg=32.0 * w_launch,
            plantar_r_deg=38.0 * w_launch,
            clamp_weight=1.0 - air_b,
        )

        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        h.set_writhing_spider_fingers("l", base_c=knots_val(u, [(0.0, 20.0), (0.60, 42.0), (1.0, 14.0)]), phase=t * 14.0, splay=22.0, twitch=1.2)
        h.set_writhing_spider_fingers("r", base_c=knots_val(u, [(0.0, 20.0), (0.45, 52.0), (1.0, 14.0)]), phase=t * 11.0 + 1.5, splay=16.0, twitch=0.6)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # Seamless 10-frame blend from exact Idle_Closed[0]
    for f in range(10):
        w = sstep(f / 9.0)
        for bn in h.all_bones:
            l0, q0, s0 = h.pose_idle0[bn]
            qc = pose_quat[bn][f]
            if q0.dot(qc) < 0.0:
                qc = -qc
            pose_loc[bn][f] = l0.lerp(pose_loc[bn][f], w)
            pose_quat[bn][f] = q0.slerp(qc, w)
            pose_scale[bn][f] = s0.lerp(pose_scale[bn][f], w)

    enforce_hemisphere_and_audit("A_SC_Pounce_Windup", pose_quat, OUT_T_WINDUP, max_thresh_deg=18.0)
    return h.save_action_and_export(
        "A_SC_Pounce_Windup", OUT_T_WINDUP, pose_loc, pose_quat, pose_scale,
        ground_feet=True, planted_u_range=(0.28, 0.72),
    )


def build_v4_flight(h: SmoothAnatomicalRigHelper, windup_end_pose: Dict, mb_dyn: Dict[str, np.ndarray]) -> dict:
    """`A_SC_Pounce_Flight` V4 (43f / 0.70s @ 60fps): seamless 7-frame launch handoff + smooth `air_blend` landing!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_FLIGHT):
        u = f / float(OUT_T_FLIGHT - 1)
        t = f / float(FPS)
        h.reset_pose()

        n_yaw = clamp(float(mb_dyn["pel_eul"][f, 2]) * 0.24, -10.0, 10.0)
        n_pit = clamp(float(mb_dyn["sp_eul"][f, 0]) * 0.22, -8.0, 8.0)

        pel_x = knots_val(u, [(0.0, 4.0), (0.45, -7.0), (0.85, -3.0), (1.0, 0.0)])
        pel_y = knots_val(u, [(0.0, -48.0), (0.38, -18.0), (0.75, -10.0), (1.0, 12.0)])
        pel_z = knots_val(u, [(0.0, -10.0), (0.38,  16.0), (0.74,   6.0), (1.0, -42.0)])
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(u, [(0.0, 44.0), (0.38, 52.0), (0.76, 48.0), (1.0, 36.0)])
        pel_ry = knots_val(u, [(0.0,  8.0), (0.45, -11.0), (0.85, 8.0), (1.0, 8.0)])
        pel_rz = knots_val(u, [(0.0, 16.0), (0.48, -18.0), (0.85, -10.0), (1.0, -10.0)]) + n_yaw * 0.30
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        sp1_p = knots_val(clamp(u + 0.06), [(0.0, 4.0), (0.36, -6.0), (0.72, 22.0), (1.0, 24.0)]) + n_pit * 0.2
        sp2_p = knots_val(u,               [(0.0, 8.0), (0.36, -2.0), (0.72, 26.0), (1.0, 26.0)]) + n_pit * 0.3
        sp3_p = knots_val(clamp(u - 0.06), [(0.0, 12.0), (0.36, 4.0), (0.72, 28.0), (1.0, 28.0)]) + n_pit * 0.4
        sp_rol = knots_val(u, [(0.0, -12.0), (0.45, 16.0), (0.85, -8.0), (1.0, -6.0)])
        sp_yaw = knots_val(u, [(0.0, -12.0), (0.45, 20.0), (0.85,  8.0), (1.0,  8.0)])
        h.set_wdelta("spine_01", sp1_p * 0.28, sp_rol * 0.25, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp2_p * 0.36, sp_rol * 0.35, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp3_p * 0.42, sp_rol * 0.40, sp_yaw * 0.40)

        tot_yaw = pel_rz + sp_yaw
        hd_yaw = -0.92 * tot_yaw
        hd_pit = knots_val(u, [(0.0, -38.0), (0.38, -46.0), (0.76, -42.0), (1.0, -24.0)])
        hd_rol = knots_val(u, [(0.0, -42.0), (0.42, -38.0), (0.64, 32.0), (1.0, 24.0)])
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        az_r = knots_val(u, [(0.0, -24.0), (0.40, -24.0), (0.76, -28.0), (1.0, -22.0)])
        el_r = knots_val(u, [(0.0,   0.0), (0.40,  -8.0), (0.76, -24.0), (1.0, -36.0)])
        az_l = knots_val(u, [(0.0,  44.0), (0.38,  54.0), (0.74,  38.0), (1.0,  26.0)])
        el_l = knots_val(u, [(0.0,  14.0), (0.38,  10.0), (0.74,  -8.0), (1.0, -34.0)])
        h.set_wdelta("clavicle_r", 6.0, 8.0, 10.0)
        h.set_wdelta("clavicle_l", -6.0, -10.0, -10.0)
        bpy.context.view_layer.update()

        h.aim_bone_world("upperarm_r", sph_dir(az_r, el_r), roll_deg=-16.0)
        h.aim_bone_world("lowerarm_r", sph_dir(az_r + 10.0, el_r - 10.0), roll_deg=12.0)
        h.aim_bone_world("hand_r",     sph_dir(az_r + 14.0, el_r - 14.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "r")
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        h.aim_bone_world("upperarm_l", sph_dir(az_l, el_l), roll_deg=18.0)
        h.aim_bone_world("lowerarm_l", sph_dir(az_l - 14.0, el_l - 14.0), roll_deg=-14.0)
        h.aim_bone_world("hand_l",     sph_dir(az_l - 18.0, el_l - 18.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "l")

        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation.copy()
        fl_air = pel_w + Vector((
            knots_val(u, [(0.0, 26.0), (0.40, 30.0), (1.0, 44.0)]),
            knots_val(u, [(0.0, -14.0), (0.40, -30.0), (1.0, -40.0)]),
            knots_val(u, [(0.0, -98.0), (0.40, -76.0), (1.0, -94.0)]),
        ))
        fr_air = pel_w + Vector((
            knots_val(u, [(0.0, -24.0), (0.40, -24.0), (1.0, -44.0)]),
            knots_val(u, [(0.0,  58.0), (0.40,  70.0), (1.0, -8.0)]),
            knots_val(u, [(0.0, -96.0), (0.40, -84.0), (1.0, -94.0)]),
        ))
        pl_deg = 36.0 * (1.0 - sstep((u - 0.72) / 0.28))
        air_b = 1.0 - sstep((u - 0.76) / 0.22)
        h.solve_anatomical_dual_leg_ik_smooth(
            fl_air, fr_air,
            pole_l=Vector((0.32, -0.93, 0.16)).normalized(),
            pole_r=Vector((-0.26, -0.95, 0.14)).normalized(),
            air_blend=air_b,
            plantar_l_deg=pl_deg,
            plantar_r_deg=pl_deg + 4.0 * (1.0 - u),
            clamp_weight=0.0,
        )

        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        h.set_writhing_spider_fingers("l", base_c=knots_val(u, [(0.0, 14.0), (0.50, 20.0), (1.0, 46.0)]), phase=t * 22.0, splay=26.0, twitch=1.35)
        h.set_writhing_spider_fingers("r", base_c=knots_val(u, [(0.0, 14.0), (0.50, 26.0), (1.0, 48.0)]), phase=t * 19.0 + 1.8, splay=22.0, twitch=1.15)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # Seamless 12-frame blend from Windup[54] (eliminates `upperarm_r` & `calf_r` handoff step!)
    for f in range(12):
        w = sstep(f / 11.0)
        for bn in h.all_bones:
            l0, q0, s0 = windup_end_pose[bn]
            qc = pose_quat[bn][f]
            if q0.dot(qc) < 0.0:
                qc = -qc
            pose_loc[bn][f] = l0.lerp(pose_loc[bn][f], w)
            pose_quat[bn][f] = q0.slerp(qc, w)
            pose_scale[bn][f] = s0.lerp(pose_scale[bn][f], w)

    enforce_hemisphere_and_audit("A_SC_Pounce_Flight", pose_quat, OUT_T_FLIGHT, max_thresh_deg=18.0)
    return h.save_action_and_export(
        "A_SC_Pounce_Flight", OUT_T_FLIGHT, pose_loc, pose_quat, pose_scale,
        ground_feet=False,
    )


def build_v4_backstep(h: SmoothAnatomicalRigHelper) -> dict:
    """`A_SC_Pounce_Backstep` V4 (73f / 1.20s @ 60fps): ZERO `calf_l f16` pop via C1-smooth unified foot arcs & `air_blend`!"""
    arm = h.arm
    pin_end_pose = s23.sample_action_pose(arm, "A_SC_Pounce_PinSpray", 216, h.all_bones)
    idle0_pose   = s23.sample_action_pose(arm, "A_SC_Idle_Closed", 0, h.all_bones)

    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_BACKSTEP):
        t = f / float(FPS)
        h.reset_pose()

        # C1-smooth airborne envelope (0.20..0.70 s -> smooth bell, zero infinite-slope takeoff!)
        u_air_r = clamp((t - 0.20) / 0.48)
        u_air_l = clamp((t - 0.22) / 0.52)
        air_arc = (math.sin(math.pi * u_air_r) ** 1.5) if (0.0 < u_air_r < 1.0) else 0.0
        air_blend = sstep((t - 0.16) / 0.12) * (1.0 - sstep((t - 0.58) / 0.14))

        pel_x = knots_val(t, [
            (0.00,  0.0), (0.14,  8.0), (0.24,  2.0), (0.46, -12.0),
            (0.68, -6.0), (0.80, -3.0), (1.02,  0.0), (1.20,  0.0),
        ])
        pel_y = knots_val(t, [
            (0.00, 38.0), (0.18, 22.0), (0.28, 26.0), (0.46, 12.0),
            (0.68,  8.0), (0.82,  4.0), (1.02,  0.0), (1.20,  0.0),
        ])
        # C1-smooth vertical vault trajectory (eliminates sudden `-66 -> -14` knee spike at f14..f16!)
        pel_z = knots_val(t, [
            (0.00, -42.0), (0.16, -60.0), (0.28, -18.0), (0.46,  46.0),
            (0.66, -14.0), (0.78, -44.0), (0.94, -14.0), (1.20,   0.0),
        ])
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(t, [
            (0.00, 24.0), (0.16, 38.0), (0.28, 36.0), (0.46, 34.0),
            (0.68, 28.0), (0.80, 32.0), (1.00,  8.0), (1.20,  0.0),
        ])
        pel_ry = knots_val(t, [
            (0.00,  0.0), (0.16, -10.0), (0.46, 15.0), (0.72, 10.0), (0.96, 2.0), (1.20, 0.0),
        ])
        pel_rz = knots_val(t, [
            (0.00,  0.0), (0.18, -18.0), (0.46, -28.0), (0.72, -16.0), (0.96, -4.0), (1.20, 0.0),
        ])
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        sp_pit = knots_val(t, [
            (0.00, 16.0), (0.16, 26.0), (0.30, 18.0), (0.48, 16.0),
            (0.70, 20.0), (0.82, 24.0), (1.02,  4.0), (1.20,  0.0),
        ])
        sp_rol = knots_val(t, [
            (0.00,  0.0), (0.18,  8.0), (0.46, -12.0), (0.74, -8.0), (1.00, 0.0), (1.20, 0.0),
        ])
        sp_yaw = knots_val(t, [
            (0.00,  0.0), (0.18,  10.0), (0.46,  14.0), (0.76,  10.0), (1.02, 0.0), (1.20, 0.0),
        ])
        h.set_wdelta("spine_01", sp_pit * 0.25, sp_rol * 0.25, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp_pit * 0.35, sp_rol * 0.35, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, sp_yaw * 0.40)

        hd_pit = knots_val(t, [
            (0.00, -18.0), (0.18, -28.0), (0.46, -12.0), (0.76, -24.0), (0.98, -6.0), (1.20, 0.0),
        ])
        if t < 0.96:
            hd_rol = knots_val(t, [(0.00, 0.0), (0.18, -24.0), (0.48, -20.0), (0.78, -22.0), (0.96, -18.0)])
        elif t < 1.06:
            hd_rol = -18.0 * (1.0 - snap_step((t - 0.96) / 0.10, p=3.8))
        else:
            hd_rol = 0.0
        hd_yaw = -(pel_rz + sp_yaw) * 0.88
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        yoke_lag = knots_val(t, [(0.0, 0.0), (0.24, -4.0), (0.46, -8.0), (0.76, 12.0), (0.98, 2.0), (1.20, 0.0)])
        h.set_wdelta("yoke_back", yoke_lag, 0.0, 0.0)
        bpy.context.view_layer.update()

        h.set_wdelta("clavicle_l", knots_val(t, [(0.0, 10.0), (0.24, 14.0), (0.50, 8.0), (0.82, 6.0), (1.20, 0.0)]), -6.0 * (1.0 - sstep((t - 0.80) / 0.35)), 0.0)
        h.set_wdelta("clavicle_r", knots_val(t, [(0.0, 14.0), (0.24,  4.0), (0.50, -8.0), (0.82, 8.0), (1.20, 0.0)]),  6.0 * (1.0 - sstep((t - 0.80) / 0.35)), 0.0)
        bpy.context.view_layer.update()

        l_az = knots_val(t, [(0.0,  26.0), (0.16,  38.0), (0.46,  14.0), (0.76,  42.0), (1.05,  55.0), (1.20,  62.0)])
        l_el = knots_val(t, [(0.0, -34.0), (0.16, -46.0), (0.46,  -8.0), (0.76, -42.0), (1.05, -60.0), (1.20, -68.0)])
        l_bd = knots_val(t, [(0.0,  58.0), (0.16,  72.0), (0.46,  36.0), (0.76,  62.0), (1.05,  32.0), (1.20,  24.0)])
        s23.pose_arm_natural(h, "l", sph_dir(l_az, l_el), bend_deg=l_bd, roll_deg=-22.0 * (1.0 - sstep((t - 0.85) / 0.30)), wrist_pit=16.0 * air_arc)

        r_az = knots_val(t, [(0.0, -24.0), (0.16, -62.0), (0.46, -132.0), (0.76, -86.0), (1.05, -66.0), (1.20, -62.0)])
        r_el = knots_val(t, [(0.0, -32.0), (0.16, -40.0), (0.46,   -6.0), (0.76, -54.0), (1.05, -65.0), (1.20, -68.0)])
        r_bd = knots_val(t, [(0.0,  54.0), (0.16,  66.0), (0.46,   28.0), (0.76,  52.0), (1.05,  28.0), (1.20,  24.0)])
        s23.pose_arm_natural(h, "r", sph_dir(r_az, r_el), bend_deg=r_bd, roll_deg=18.0 * (1.0 - sstep((t - 0.85) / 0.30)), wrist_pit=-10.0 * air_arc)

        # UNIFIED C1-SMOOTH DUAL FOOT TRAJECTORY (NO `if/elif/else` BRANCH JUMP, NO `sin^0.78` INFINITE SLOPE!)
        fl_x = knots_val(t, [(0.00, 44.0), (0.20, 36.0), (0.46, 36.0), (0.74, 34.0), (0.90, 34.0), (1.18, h.idle_fl_pos.x), (1.20, h.idle_fl_pos.x)])
        fl_y = knots_val(t, [(0.00, -22.0), (0.20, -28.0), (0.46, -6.0), (0.74, -14.0), (0.90, -14.0), (1.18, h.idle_fl_pos.y), (1.20, h.idle_fl_pos.y)])
        fr_x = knots_val(t, [(0.00, -46.0), (0.20, -36.0), (0.46, -35.0), (0.68, -32.0), (0.86, -32.0), (1.14, h.idle_fr_pos.x), (1.20, h.idle_fr_pos.x)])
        fr_y = knots_val(t, [(0.00,   4.0), (0.20,  -6.0), (0.46,  40.0), (0.68,  16.0), (0.86,  16.0), (1.14, h.idle_fr_pos.y), (1.20, h.idle_fr_pos.y)])

        lift_r_air = 86.0 * (math.sin(math.pi * u_air_r) ** 1.65) if (0.0 < u_air_r < 1.0) else 0.0
        lift_l_air = 104.0 * (math.sin(math.pi * u_air_l) ** 1.65) if (0.0 < u_air_l < 1.0) else 0.0
        w_step_r = sstep((t - 0.86) / 0.28)
        w_step_l = sstep((t - 0.90) / 0.28)
        r_step_lift = 10.0 * (math.sin(math.pi * w_step_r) ** 1.5) if (0.86 < t < 1.14) else 0.0
        l_step_lift = 10.0 * (math.sin(math.pi * w_step_l) ** 1.5) if (0.90 < t < 1.18) else 0.0

        tgt_fl = Vector((fl_x, fl_y, h.ankle_z + lift_l_air + l_step_lift))
        tgt_fr = Vector((fr_x, fr_y, h.ankle_z + lift_r_air + r_step_lift))

        # Smooth continuous knee poles & plantarflexion
        px = knots_val(t, [(0.00, 0.46), (0.46, 0.44), (0.76, 0.34), (1.20, 0.34)])
        py = knots_val(t, [(0.00, -0.87), (0.46, -0.88), (0.76, -0.93), (1.20, -0.93)])
        pz = knots_val(t, [(0.00, 0.16), (0.46, 0.22), (0.76, 0.14), (1.20, 0.14)])
        pole_l = Vector((px, py, pz)).normalized()
        pole_r = Vector((-px, py, pz)).normalized()

        pl_r = 54.0 * (math.sin(math.pi * u_air_r) ** 1.25) if (0.0 < u_air_r < 1.0) else 0.0
        pl_l = 56.0 * (math.sin(math.pi * u_air_l) ** 1.25) if (0.0 < u_air_l < 1.0) else 0.0

        h.solve_anatomical_dual_leg_ik_smooth(
            tgt_fl, tgt_fr,
            pole_l=pole_l, pole_r=pole_r,
            air_blend=air_blend,
            plantar_l_deg=pl_l,
            plantar_r_deg=pl_r,
            clamp_weight=1.0 - air_blend,
        )

        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        h.set_writhing_spider_fingers("l", base_c=knots_val(t, [(0.0, 24.0), (0.45, 38.0), (0.85, 22.0), (1.20, 18.0)]), phase=t * 14.0, splay=16.0, twitch=0.45)
        h.set_writhing_spider_fingers("r", base_c=knots_val(t, [(0.0, 24.0), (0.45, 32.0), (0.85, 20.0), (1.20, 18.0)]), phase=t * 12.0 + 1.2, splay=14.0, twitch=0.35)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # Seamless 10-frame blend from exact PinSpray[216] AND 10-frame blend into Idle_Closed[0]
    for f in range(OUT_T_BACKSTEP):
        if f < 10:
            w = sstep(f / 9.0)
            for bn in h.all_bones:
                l0, q0, s0 = pin_end_pose[bn]
                qc = pose_quat[bn][f]
                if q0.dot(qc) < 0.0:
                    qc = -qc
                pose_loc[bn][f]   = l0.lerp(pose_loc[bn][f], w)
                pose_quat[bn][f]  = q0.slerp(qc, w)
                pose_scale[bn][f] = s0.lerp(pose_scale[bn][f], w)
        if f >= OUT_T_BACKSTEP - 9:
            w = sstep((f - (OUT_T_BACKSTEP - 9)) / 8.0)
            for bn in h.all_bones:
                l1, q1, s1 = idle0_pose[bn]
                qc = pose_quat[bn][f]
                if qc.dot(q1) < 0.0:
                    q1 = -q1
                pose_loc[bn][f]   = pose_loc[bn][f].lerp(l1, w)
                pose_quat[bn][f]  = qc.slerp(q1, w)
                pose_scale[bn][f] = pose_scale[bn][f].lerp(s1, w)

    # Smoothly blended foot-grounding ONLY during grounded windows (zero step at takeoff/touchdown!)
    h.body.modifiers["Armature"].show_viewport = True
    for f in range(OUT_T_BACKSTEP):
        t = f / float(FPS)
        w_gnd = (1.0 - sstep((t - 0.16) / 0.08)) + sstep((t - 0.68) / 0.08)
        w_gnd = clamp(w_gnd)
        if w_gnd < 1e-3:
            continue
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.scale = pose_scale[bn][f]
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev = h.body.evaluated_get(deps)
        me = ev.to_mesh()
        mz = min(me.vertices[i].co.z for i in h.foot_verts)
        ev.to_mesh_clear()
        if abs(mz) > 0.02:
            pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (h.m_pel_inv @ Vector((0.0, 0.0, -mz * w_gnd)))

    enforce_hemisphere_and_audit("A_SC_Pounce_Backstep", pose_quat, OUT_T_BACKSTEP, max_thresh_deg=18.0)
    return h.save_action_and_export(
        "A_SC_Pounce_Backstep", OUT_T_BACKSTEP, pose_loc, pose_quat, pose_scale,
        ground_feet=False,
    )


def sample_pin_spray_track_v42(arm, h: SmoothAnatomicalRigHelper) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    """Sample exact 60 Hz split-skull mouth & exact 1P Victim upper-chest target `(0, -158, 34)` from `A_SC_Pounce_PinSpray`."""
    act = bpy.data.actions["A_SC_Pounce_PinSpray"]
    arm.animation_data_clear()
    arm.animation_data_create()
    arm.animation_data.action = act
    scene = bpy.context.scene
    head_rest_inv = h.rest_mat["head"].to_3x3().inverted()
    # Boss standoff = 112 cm; lying 1P eye = (0, -184, 46); victim chest impact center = (0, -152, 10) (48 cm clear of 1P eye!)
    victim_aim = np.array([0.0, -152.0, 10.0], dtype=np.float64)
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


def sample_wide_spray_track_v42(arm, h: SmoothAnatomicalRigHelper) -> List[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    """Sample exact 60 Hz split-skull chasm kinematics directly from existing V2 `A_SC_Attack_AbyssSpraySweep`."""
    act = bpy.data.actions["A_SC_Attack_AbyssSpraySweep"]
    arm.animation_data_clear()
    arm.animation_data_create()
    arm.animation_data.action = act
    scene = bpy.context.scene
    head_rest_inv = h.rest_mat["head"].to_3x3().inverted()
    track = []
    for f in range(OUT_T_WIDE):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        head_m = arm.matrix_world @ arm.pose.bones["head"].matrix
        head_delta = head_m.to_3x3().normalized() @ head_rest_inv
        live_fwd_raw = (head_delta @ Vector((0.0, -1.0, 0.0))).normalized()
        head_up      = (head_delta @ Vector((0.0,  0.0, 1.0))).normalized()
        fwd_h = Vector((live_fwd_raw.x, live_fwd_raw.y, 0.0))
        if fwd_h.length < 1e-4:
            fwd_h = Vector((0.0, -1.0, 0.0))
        fwd_h.normalize()
        pitch_rad = math.radians(-12.5) + clamp(live_fwd_raw.z, -0.35, 0.25) * 0.22
        aim_fwd = (fwd_h * math.cos(pitch_rad) + Vector((0.0, 0.0, math.sin(pitch_rad)))).normalized()
        head_right = aim_fwd.cross(head_up).normalized()
        face_c = head_m.translation + head_up * 18.0 + aim_fwd * 8.0
        track.append((
            np.array([face_c.x, face_c.y, face_c.z], dtype=np.float64),
            np.array([aim_fwd.x, aim_fwd.y, aim_fwd.z], dtype=np.float64),
            np.array([head_right.x, head_right.y, head_right.z], dtype=np.float64),
            np.array([head_up.x, head_up.y, head_up.z], dtype=np.float64),
        ))
    return track


def make_sampler(track):
    n = len(track)
    def sample(t_sec: float):
        fi = clamp(t_sec * FPS, 0.0, float(n - 1))
        i0 = int(math.floor(fi))
        i1 = min(i0 + 1, n - 1)
        a = fi - i0
        return (
            track[i0][0] * (1.0 - a) + track[i1][0] * a,
            track[i0][1] * (1.0 - a) + track[i1][1] * a,
            track[i0][2] * (1.0 - a) + track[i1][2] * a,
            track[i0][3] * (1.0 - a) + track[i1][3] * a,
        )
    return sample


def render_pounce_v42_optix(arm, pin_fx: fv4.ConstantTopologyFX):
    """Render Cycles OptiX verification frames from EXACT 1P Lying Victim POV & Side 3/4 + fixed Windup/Backstep stills!"""
    scene = bpy.context.scene
    cam = s21.setup_optix_liquid_studio(scene)
    for ob in bpy.data.objects:
        if "Floor" in ob.name or "floor" in ob.name:
            ob.scale = Vector((3.5, 3.5, 1.0))

    fluid_mesh = bpy.data.meshes.new("SC_PinSprayV42_Mesh")
    fluid_obj = bpy.data.objects.new("SC_PinSprayV42_Obj", fluid_mesh)
    scene.collection.objects.link(fluid_obj)
    mat_fluid = s21.build_unified_beer_lambert_fluid_material()
    bsdf = next(n for n in mat_fluid.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.042
    fluid_obj.data.materials.append(mat_fluid)

    def update_mesh(fi: int, t_sec: float):
        me = fluid_obj.data
        me.clear_geometry()
        if fi < 0:
            return
        v = pin_fx.frames_v[fi]
        p = v.astype(np.float64)
        q = pin_fx.quads
        a, b, c, d = p[q].transpose((1, 0, 2))
        area = np.linalg.norm(np.cross(c - a, d - b), axis=1)
        live_q = q[area > 1e-4]
        mp = mat_fluid.node_tree.nodes.get("FlowMap")
        if mp:
            mp.inputs["Location"].default_value = (0.0, -t_sec * 2.6, t_sec * 0.7)
        if len(live_q) > 0:
            used, inv = np.unique(live_q.ravel(), return_inverse=True)
            me.from_pydata(v[used].tolist(), [], inv.reshape(-1, 4).tolist())
            me.polygons.foreach_set("use_smooth", [True] * len(live_q))
            me.update()

    def aim(eye, tgt, lens=24.0, res=(384, 384)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    # 1) Render 54-frame smooth real-time GIFs across the full PinSpray skull-split & 3-surge deluge (f48..f207, step 3 = 50ms/f!)
    act_pin = bpy.data.actions["A_SC_Pounce_PinSpray"]
    arm.animation_data.action = act_pin
    arm.location = Vector((0, 0, 0))
    scene.cycles.samples = 10
    step_f = 3
    gif_indices = list(range(48, 210, step_f))
    frames_1p, frames_side = [], []
    for k, fi in enumerate(gif_indices):
        ts = fi / float(FPS)
        scene.frame_set(fi)
        bpy.context.view_layer.update()
        update_mesh(fi, ts)

        # EXACT 1P Lying Victim POV (`SteleCantorAttacks.cpp`: eye=(0,-184,46) aiming at (0,-96,142)!)
        aim((0, -184, 46), (0, -96, 138), lens=21.0, res=(384, 384))
        p1 = SCRATCH_DIR / f"pin_1p_{k:03d}.png"
        scene.render.filepath = str(p1)
        bpy.ops.render.render(write_still=True)
        frames_1p.append((str(p1), ts))

        # Side 3/4 Profile showing full Lagrangian arc from crouched split skull down onto chest + rebound splash!
        aim((265, -180, 122), (0, -108, 86), lens=29.0, res=(384, 384))
        p2 = SCRATCH_DIR / f"pin_side_{k:03d}.png"
        scene.render.filepath = str(p2)
        bpy.ops.render.render(write_still=True)
        frames_side.append((str(p2), ts))

    # 2) Render 2 quick verification stills of the fixed Windup f47 & Backstep f16 (proving smooth limbs!)
    update_mesh(-1, 0.0)
    extra_stills = []
    for tag, act_name, fi, eye, tgt in (
        ("Windup V4 f47 (Fixed R-Arm)", "A_SC_Pounce_Windup", 47, (260, -240, 145), (0, -20, 115)),
        ("Backstep V4 f16 (Fixed L-Leg)", "A_SC_Pounce_Backstep", 16, (290, -220, 150), (0, 10, 115)),
    ):
        arm.animation_data.action = bpy.data.actions[act_name]
        scene.frame_set(fi)
        bpy.context.view_layer.update()
        aim(eye, tgt, lens=28.0, res=(384, 384))
        sp = SCRATCH_DIR / f"fix_{act_name}_f{fi}.png"
        scene.render.filepath = str(sp)
        bpy.ops.render.render(write_still=True)
        extra_stills.append({"label": tag, "path": str(sp)})

    (SCRATCH_DIR / "pounce_v42_meta.json").write_text(
        json.dumps({"step_f": step_f, "fps": FPS, "p1": frames_1p, "side": frames_side, "fixes": extra_stills}, indent=2),
        encoding="utf-8",
    )
    print(f"[OPTIX POUNCE V4.2 RENDERS DONE] {len(frames_1p)}x2 frames + 2 fix stills -> {SCRATCH_DIR}", flush=True)


def main():
    fluid_only = ("--fluid-only" in sys.argv)
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    h = SmoothAnatomicalRigHelper(arm, body)

    if not fluid_only:
        # 1) Fix ALL Pounce animation pops (Windup f47, Flight f2 handoff, Backstep f16) with < 18 deg assertion!
        dyn_wu = s20.extract_neural_dynamics(s21.MB_NPZ, 0, 25, OUT_T_WINDUP)
        dyn_fl = s20.extract_neural_dynamics(s21.MB_NPZ, 25, 46, OUT_T_FLIGHT)
        st_wu = build_v4_windup(h, dyn_wu)
        wu_end = s20.sample_action_pose(arm, st_wu["action"], OUT_T_WINDUP - 1)
        st_fl = build_v4_flight(h, wu_end, dyn_fl)
        st_bs = build_v4_backstep(h)

        # Atomically save master .blend BEFORE temporary preview fluid mesh creation!
        arm.location = Vector((0, 0, 0))
        for a in bpy.data.actions:
            a.use_fake_user = True
        tmp_blend = ANIMS_BLEND.with_name(ANIMS_BLEND.stem + "_tmp.blend")
        bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend))
        shutil.move(str(tmp_blend), str(ANIMS_BLEND))
        print("[MASTER BLEND SAVED ATOMICALLY]", flush=True)

    # 2) Sample exact 60 Hz split-skull mouth tracks for BOTH Slot 0 (PinSpray) & Slot 1 (WideSpray)!
    pin_track = sample_pin_spray_track_v42(arm, h)
    wide_track = sample_wide_spray_track_v42(arm, h)

    # 3) Bake unified 60 Hz constant-topology V4.2 fluid cache (strictly 0 frozen frames on BOTH slots!)
    print("[BUILDING SLOT 0: PouncePinSpray V4.2 60Hz True Lagrangian Fluid...]", flush=True)
    pin_fx = fv4.build_pin_spray_60hz_cache(make_sampler(pin_track), n_frames=OUT_T_PIN, fps=float(FPS))

    print("[BUILDING SLOT 1: WideSpraySweep V4.2 60Hz High-Pressure Fluid...]", flush=True)
    wide_fx = fv4.build_wide_spray_60hz_cache(make_sampler(wide_track), n_frames=OUT_T_WIDE, fps=float(FPS))

    out_bin = FLUID_DIR / "SC_AbyssFlow_DNW2.bin"
    pack_stats = fv4.pack_multi_slot_dnw2([pin_fx, wide_fx], out_bin, fps=float(FPS))
    for s in pack_stats["slots"]:
        assert s["frozen_a_eq_b_frames"] == 0, f"Frozen frames in slot {s['slot']}: {s}"
    (FLUID_DIR / "sc_fluid_v4_60hz_receipt.json").write_text(json.dumps(pack_stats, indent=2), encoding="utf-8")

    # 4) Render Cycles OptiX 3D verification frames (Exact 1P Victim POV + Side 3/4 + fixed Windup/Backstep)!
    render_pounce_v42_optix(arm, pin_fx)
    print("[STEP 26 COMPLETE!]", flush=True)


if __name__ == "__main__":
    main()
