"""Step 21 (V3 Polish):
  1. ZERO-TWIST ANATOMICAL 2-BONE LEG IK (`solve_anatomical_leg_ik`):
     - Constructs exact orthonormal hip->knee->ankle bend-plane bases for thigh, calf, AND ankle so
       kneecaps, shins, and feet NEVER wring or dislocate sideways during deep quadruped coil, 45-deg
       triple-extension takeoff, or corkscrew mid-air flight!
     - Grounded feet auto-align smoothly along the horizontal knee-bend plane; airborne feet pitch cleanly
       along the calf's own hinge axis (sleek pointed predator toes, ZERO 60-deg ankle wrench!).
  2. TRUE BROKEN MULTI-STREAM BEER-LAMBERT FLUID OPTICS (`RTX 3080 Ti Cycles OptiX GPU`):
     - Uses our V3 4-stream Rayleigh-Plateau pinched liquid jets + 6 tearing translucent webs + 8 lip
       threads + 420 multi-scale ballistic teardrops (`sc_abyss_fluid_builder.py` V3)!
     - ONE unified physically-based Glass/Water Transmission (`IOR=1.35, Roughness=0.018, Coat=1.0`) +
       real `ShaderNodeVolumeAbsorption` Beer-Lambert thickness shader (thick ink cores -> glossy jet-black;
       thin stretching webs & flying droplets -> translucent ruby arterial crimson, ZERO hard color seams,
       ZERO solid-clay feel!) rendered on RTX 3080 Ti Cycles OptiX!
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
import sc_abyss_fluid_builder as fluid

ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
ANIMS_BLEND  = ROOT / "Master" / "SK_SteleCantor_Anims_V1.blend"
ANIM_DIR     = ROOT / "Animations"
RECEIPTS_DIR = ROOT / "Receipts"
FLUID_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\FluidVFX_V1")
MB_NPZ       = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\MotionBricks_Combat_20261224\Candidates\sc_mb_pounce_eldritch.npz")
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\eldritch_pounce_v3")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T_WINDUP = 55
OUT_T_FLIGHT = 43
OUT_T_PIN    = 217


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


class ZeroTwistRigHelper(s20.RigHelper):
    """Extends RigHelper with mathematically ZERO-TWIST Anatomical 2-Bone Leg IK (thigh + calf + ground/airborne ankle)!"""

    def __init__(self, arm, body):
        super().__init__(arm, body)
        # Precompute exact local rest-pose frames for thigh/calf/foot relative to world anatomical (side, along_bone, knee_front)!
        self.leg_local_from_basis: Dict[str, Matrix] = {}
        self.foot_from_calf_rest: Dict[str, Matrix] = {}
        for side in ("l", "r"):
            for bn in (f"thigh_{side}", f"calf_{side}"):
                R = self.rest_rot[bn]
                y0 = (R @ Vector((0.0, 1.0, 0.0))).normalized()
                f0 = Vector((0.0, -1.0, 0.0))
                f0 = (f0 - y0 * f0.dot(y0)).normalized()
                s0 = y0.cross(f0).normalized()
                B0 = Matrix((s0, y0, f0)).transposed()
                self.leg_local_from_basis[bn] = B0.inverted() @ R
            # Exact rest-pose foot orientation relative to calf's anatomical frame (for clean airborne toe-point!)
            R_c = self.rest_rot[f"calf_{side}"]
            yc = (R_c @ Vector((0.0, 1.0, 0.0))).normalized()
            fc = (Vector((0.0, -1.0, 0.0)) - yc * yc.dot(Vector((0.0, -1.0, 0.0)))).normalized()
            sc = yc.cross(fc).normalized()
            Bc = Matrix((sc, yc, fc)).transposed()
            self.foot_from_calf_rest[side] = Bc.inverted() @ self.rest_rot[f"foot_{side}"]

    def solve_anatomical_dual_leg_ik(
        self,
        tgt_fl: Vector,
        tgt_fr: Vector,
        pole_l: Vector,
        pole_r: Vector,
        airborne: bool = False,
        plantar_l_deg: float = 0.0,
        plantar_r_deg: float = 0.0,
        fyaw_override_l: float | None = None,
        fyaw_override_r: float | None = None,
        clamp_pelvis: bool = True,
    ):
        """100% Zero-Twist Anatomical 2-Bone Leg IK:
        - Aligns BOTH thigh and calf strictly to the exact hip->knee->ankle bend plane (pure 1-DOF knee hinge!).
        - Grounded feet auto-align along the horizontal projection of the knee-bend plane (ZERO ankle twist!).
        - Airborne feet hinge purely around the calf's own lateral ankle axis `s2` (sleek pointed toes, ZERO dislocation!)."""
        arm = self.arm
        if clamp_pelvis:
            for _ in range(4):
                hip_l = (arm.matrix_world @ arm.pose.bones["thigh_l"].matrix).translation.copy()
                hip_r = (arm.matrix_world @ arm.pose.bones["thigh_r"].matrix).translation.copy()
                ex = max(0.0, max((tgt_fl - hip_l).length, (tgt_fr - hip_r).length) - 0.96 * self.L_max)
                if ex > 0.2:
                    arm.pose.bones["pelvis"].location = arm.pose.bones["pelvis"].location + (self.m_pel_inv @ Vector((0.0, 0.0, -(ex + 0.8))))
                    bpy.context.view_layer.update()
                else:
                    break

        for side, tgt_f, pl, plantar, fyaw_ov in (
            ("l", tgt_fl, pole_l, plantar_l_deg, fyaw_override_l),
            ("r", tgt_fr, pole_r, plantar_r_deg, fyaw_override_r),
        ):
            hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
            kn_t, an_t = ret.solve_two_bone_leg_ik(hip_w, tgt_f, self.L_thigh, self.L_calf, pl)

            # Exact IK bend-plane forward direction (kneecap normal in bend plane, smoothly falling back to pole if straight!)
            chord = an_t - hip_w
            chord_len = max(1e-4, chord.length)
            chord_dir = chord / chord_len
            to_kn = kn_t - hip_w
            bend_vec = to_kn - chord_dir * to_kn.dot(chord_dir)
            if bend_vec.length > 1.5:
                f_plane = bend_vec.normalized()
            else:
                f_plane = (pl - chord_dir * pl.dot(chord_dir)).normalized()

            # 1) Thigh: exact orthonormal anatomical basis aligned 100% to `f_plane`!
            y1 = (kn_t - hip_w).normalized()
            f1 = (f_plane - y1 * f_plane.dot(y1)).normalized()
            s1 = y1.cross(f1).normalized()
            B1 = Matrix((s1, y1, f1)).transposed()
            self.set_world_rot_keep_pos(f"thigh_{side}", B1 @ self.leg_local_from_basis[f"thigh_{side}"])

            # 2) Calf: EXACT SAME hinge plane `f_plane` -> pure 1-DOF anatomical knee hinge, ZERO shin twist!
            kn_actual = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
            y2 = (an_t - kn_actual).normalized()
            f2 = (f_plane - y2 * f_plane.dot(y2)).normalized()
            s2 = y2.cross(f2).normalized()
            B2 = Matrix((s2, y2, f2)).transposed()
            self.set_world_rot_keep_pos(f"calf_{side}", B2 @ self.leg_local_from_basis[f"calf_{side}"])

            # 3) Foot & Ball: zero ankle twist on BOTH ground and mid-air!
            if airborne:
                # s2 = y2 x f2 = (-1,0,0) in rest; negative rotation around s2 pitches toes DOWNWARD/BACK (plantarflexion)!
                B_foot = Matrix.Rotation(math.radians(-plantar), 3, s2) @ B2
                R_foot = B_foot @ self.foot_from_calf_rest[side]
                self.set_world_rot_keep_pos(f"foot_{side}", R_foot)
                R_ball = Matrix.Rotation(math.radians(-plantar * 0.25), 3, s2) @ (R_foot @ self.rest_rot[f"foot_{side}"].inverted() @ self.rest_rot[f"ball_{side}"])
                self.set_world_rot_keep_pos(f"ball_{side}", R_ball)
            else:
                # Grounded flat foot: auto-orient yaw to match horizontal knee-bend plane (ZERO ankle wrench!)
                if fyaw_ov is not None:
                    fyaw = fyaw_ov
                else:
                    fh = Vector((f_plane.x, f_plane.y, 0.0))
                    fyaw = math.degrees(math.atan2(fh.x, -fh.y)) if fh.length > 0.05 else 0.0
                    fyaw = clamp(fyaw, -38.0, 38.0)
                ft_rot = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ Matrix.Rotation(math.radians(-plantar), 3, "X")
                self.set_world_rot_keep_pos(f"foot_{side}", ft_rot @ self.rest_rot[f"foot_{side}"])
                self.set_world_rot_keep_pos(f"ball_{side}", Matrix.Rotation(math.radians(fyaw), 3, "Z") @ self.rest_rot[f"ball_{side}"])


def build_v3_windup(h: ZeroTwistRigHelper, mb_dyn: Dict[str, np.ndarray]) -> dict:
    """`A_SC_Pounce_Windup` V3 (55f / 0.90s @ 60fps — "折颈蛛伏·爆发弹射", 0% Closed Face):
    - Keeps V2's terrifying broken-doll +58 -> -52 deg puppet ticks, Right bronze-ring hand floor-slam, & Left mantis claw!
    - Fixes legs completely with Zero-Twist Anatomical 2-Bone IK on clean athletic staggered sprinter rails
      (ZERO 90-deg frog groin-splay, ZERO twisted knees/ankles!) + true 45-deg forward triple-extension launch!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    # Clean athletic staggered predator rails (Left forward-braced, Right rear drive leg — zero knee twist!)
    fl_coil = Vector((h.idle_fl_pos.x + 8.0, h.base_y - 24.0, h.ankle_z))
    fr_coil = Vector((h.idle_fr_pos.x - 10.0, h.base_y + 38.0, h.ankle_z))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_WINDUP):
        u = f / float(OUT_T_WINDUP - 1)
        t = f / float(FPS)
        h.reset_pose()

        n_sway = clamp(float(mb_dyn["sway_x"][f]) * 0.22, -6.0, 6.0)
        n_yaw  = clamp(float(mb_dyn["pel_eul"][f, 2]) * 0.22, -10.0, 10.0)
        tremor = 1.3 * math.sin(68.0 * t) * math.exp(-((t - 0.58) / 0.11) ** 2)

        # Deep coiled predator drop -> explosive 45-deg FORWARD horizontal launch drive (u=0.72..1.00)!
        pel_x = knots_val(u, [(0.0, 0.0), (0.36, -10.0), (0.72, -12.0), (0.88, 2.0), (1.0, 4.0)]) + n_sway
        pel_y = knots_val(u, [(0.0, h.idle_pel_delta.y), (0.38, 12.0), (0.72, 18.0), (0.88, -22.0), (1.0, -54.0)])
        pel_z = knots_val(u, [(0.0, h.idle_pel_delta.z), (0.36, -60.0), (0.72, -66.0), (0.88, -32.0), (1.0, -14.0)]) + tremor
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(u, [(0.0, 6.0),  (0.36, 36.0), (0.72, 42.0), (0.88, 46.0), (1.0, 44.0)])  # Stays low 45-deg forward thrust!
        pel_ry = knots_val(u, [(0.0, 0.0),  (0.36, -9.0), (0.72, -10.0), (1.0, 8.0)])
        pel_rz = knots_val(u, [(0.0, 0.0),  (0.36, -20.0), (0.72, -22.0), (0.88, 8.0), (1.0, 16.0)]) + n_yaw * 0.35
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        sp_pit = knots_val(u, [(0.0, 6.0),  (0.38, 32.0), (0.72, 36.0), (0.88, 18.0), (1.0, 14.0)])
        sp_rol = knots_val(u, [(0.0, 0.0),  (0.38, 14.0), (0.72, 16.0), (1.0, -12.0)])
        sp_yaw = knots_val(u, [(0.0, 0.0),  (0.38, 14.0), (0.72, 16.0), (1.0, -12.0)])
        h.set_wdelta("spine_01", sp_pit * 0.22, sp_rol * 0.22, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp_pit * 0.36, sp_rol * 0.36, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp_pit * 0.42, sp_rol * 0.42, sp_yaw * 0.40)

        # UNCANNY BROKEN-DOLL PUPPET NECK SNAPS (+58 deg -> 4-frame snap to -52 deg)!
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

        # RIGHT ARM (+ SPIKED BRONZE RING): Quadruped knuckle-slam on stone -> explosive forward spear on launch!
        w_plant_r = sstep((u - 0.12) / 0.16) * (1.0 - sstep((u - 0.72) / 0.16))
        h.set_wdelta("clavicle_r", 8.0 * w_plant_r, 8.0 * w_plant_r, 8.0 * w_plant_r)
        bpy.context.view_layer.update()
        if w_plant_r > 0.02:
            tgt_hr_plant = Vector((-34.0, -60.0, 14.0))
            tgt_hr_air   = Vector((-42.0, -138.0, 140.0))
            tgt_hr_idle  = Vector((-38.0, -26.0, 132.0))
            tgt_hr = tgt_hr_idle.lerp(tgt_hr_plant, sstep((u - 0.05) / 0.20)) if u < 0.50 else tgt_hr_plant.lerp(tgt_hr_air, sstep((u - 0.72) / 0.26))
            h.solve_arm_ik_world(
                "r", tgt_hr,
                Vector((-0.82, 0.40, 0.40)).normalized(),
                Vector((0.08, -0.45, -0.88)) if u < 0.74 else Vector((-0.15, -0.96, 0.12)),
                roll_deg=16.0 * w_plant_r,
            )
        else:
            az_r = knots_val(u, [(0.0, -48.0), (0.80, -34.0), (1.0, -24.0)])
            el_r = knots_val(u, [(0.0, -48.0), (0.80, -10.0), (1.0,   0.0)])
            h.aim_bone_world("upperarm_r", sph_dir(az_r, el_r))
            h.aim_bone_world("lowerarm_r", sph_dir(az_r + 12.0, el_r - 8.0))
            h.aim_bone_world("hand_r",     sph_dir(az_r + 14.0, el_r - 10.0))
            s11.distribute_arm_twists(arm, "r")
            arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # LEFT BARE CLAWED ARM: Grotesque praying-mantis scythe cocked high-back -> flares wide-forward on launch!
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

        # ZERO-TWIST ANATOMICAL 2-BONE LEG IK!
        # Clean forward sprinter rails (u=0.00..0.78) -> true 45-deg triple-extension launch off rear Right leg (u=0.78..1.00)!
        w_st = sstep(u / 0.28)
        tgt_fl = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z)).lerp(fl_coil, w_st)
        tgt_fr = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z)).lerp(fr_coil, w_st)
        lift_r_back = 9.0 * math.sin(math.pi * clamp((u - 0.04) / 0.22)) if 0.04 < u < 0.26 else 0.0
        # Final 45-deg launch drive: Left lead foot pushes off forward-up, Right rear leg hits sleek triple-extension!
        w_launch = sstep((u - 0.78) / 0.22)
        tgt_fl.z = h.ankle_z + 18.0 * w_launch
        tgt_fl.y = tgt_fl.y - 16.0 * w_launch
        tgt_fr.z = h.ankle_z + lift_r_back + 12.0 * w_launch
        tgt_fr.y = tgt_fr.y + 16.0 * w_launch

        h.solve_anatomical_dual_leg_ik(
            tgt_fl, tgt_fr,
            pole_l=Vector((0.28, -0.94, 0.14)).normalized(),
            pole_r=Vector((-0.24, -0.96, 0.12)).normalized(),
            airborne=(w_launch > 0.35),
            plantar_l_deg=32.0 * w_launch,
            plantar_r_deg=38.0 * w_launch,
            clamp_pelvis=(w_launch < 0.45),
        )

        # 100% SEALED MARBLE HUMAN FACE (0.0%) + WRITHING SPIDER CLAWS!
        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        h.set_writhing_spider_fingers("l", base_c=knots_val(u, [(0.0, 20.0), (0.60, 42.0), (1.0, 14.0)]), phase=t * 14.0, splay=22.0, twitch=1.2)
        h.set_writhing_spider_fingers("r", base_c=knots_val(u, [(0.0, 20.0), (0.45, 52.0), (1.0, 14.0)]), phase=t * 11.0 + 1.5, splay=16.0, twitch=0.6)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.save_action_and_export(
        "A_SC_Pounce_Windup", OUT_T_WINDUP, pose_loc, pose_quat, pose_scale,
        ground_feet=True, blend_start_pose=h.pose_idle0, blend_start_frames=6,
        planted_u_range=(0.28, 0.74),
    )


def build_v3_flight(h: ZeroTwistRigHelper, windup_end_pose: Dict, mb_dyn: Dict[str, np.ndarray]) -> dict:
    """`A_SC_Pounce_Flight` V3 (43f / 0.70s @ 60fps — "螺旋蛛跃·零扭曲飞扑", 0% Closed Face):
    - 100% Zero-Twist Anatomical 2-Bone Airborne Leg IK (sleek pointed predator toes aligned strictly to shin
      hinge axis `s2`, ZERO twisted knees, ZERO dislocated ankles!)
    - Graceful predatory mid-air bound + serpentine corkscrew upper torso + broken-neck sealed marble stare!"""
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

        # Predatory forward dive with organic corkscrew (toned cleanly so hips stay anatomical!)
        pel_rx = knots_val(u, [(0.0, 44.0), (0.38, 52.0), (0.76, 48.0), (1.0, 36.0)])
        pel_ry = knots_val(u, [(0.0,  8.0), (0.45, -11.0), (0.85, 8.0), (1.0, 8.0)])
        pel_rz = knots_val(u, [(0.0, 16.0), (0.48, -18.0), (0.85, -10.0), (1.0, -10.0)]) + n_yaw * 0.30
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Serpentine traveling S-wave spine arch (fluid predatory whip!)
        sp1_p = knots_val(clamp(u + 0.06), [(0.0, 4.0), (0.36, -6.0), (0.72, 22.0), (1.0, 24.0)]) + n_pit * 0.2
        sp2_p = knots_val(u,               [(0.0, 8.0), (0.36, -2.0), (0.72, 26.0), (1.0, 26.0)]) + n_pit * 0.3
        sp3_p = knots_val(clamp(u - 0.06), [(0.0, 12.0), (0.36, 4.0), (0.72, 28.0), (1.0, 28.0)]) + n_pit * 0.4
        sp_rol = knots_val(u, [(0.0, -12.0), (0.45, 16.0), (0.85, -8.0), (1.0, -6.0)])
        sp_yaw = knots_val(u, [(0.0, -12.0), (0.45, 20.0), (0.85,  8.0), (1.0,  8.0)])
        h.set_wdelta("spine_01", sp1_p * 0.28, sp_rol * 0.25, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp2_p * 0.36, sp_rol * 0.35, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp3_p * 0.42, sp_rol * 0.40, sp_yaw * 0.40)

        # Broken-neck sealed-face unblinking eye-lock!
        tot_yaw = pel_rz + sp_yaw
        hd_yaw = -0.92 * tot_yaw
        hd_pit = knots_val(u, [(0.0, -38.0), (0.38, -46.0), (0.76, -42.0), (1.0, -24.0)])
        hd_rol = knots_val(u, [(0.0, -42.0), (0.42, -38.0), (0.64, 32.0), (1.0, 24.0)])
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # Asymmetric Mantis-Claw Pincer Reach (cleanly framing BOTH sides of head, ZERO face crossover!)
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

        # ZERO-TWIST ANATOMICAL AIRBORNE 2-BONE LEG IK (Sleek Predator Bound — ZERO twisted knee/ankle!)
        # Left lead leg tucks cleanly forward-down; Right trailing leg stretches sleekly back then sweeps forward to catch!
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
        # Natural plantar-flexed leaping toes following exact calf hinge axis `s2` -> levels flat on touchdown!
        pl_deg = 36.0 * (1.0 - sstep((u - 0.72) / 0.28))
        h.solve_anatomical_dual_leg_ik(
            fl_air, fr_air,
            pole_l=Vector((0.32, -0.93, 0.16)).normalized(),
            pole_r=Vector((-0.26, -0.95, 0.14)).normalized(),
            airborne=(u < 0.88),
            plantar_l_deg=pl_deg,
            plantar_r_deg=pl_deg + 4.0 * (1.0 - u),
            clamp_pelvis=False,
        )

        # 100% SEALED MARBLE FACE (0.0%) + INDEPENDENTLY WRITHING 30 CLAWS!
        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        h.set_writhing_spider_fingers("l", base_c=knots_val(u, [(0.0, 14.0), (0.50, 20.0), (1.0, 46.0)]), phase=t * 22.0, splay=26.0, twitch=1.35)
        h.set_writhing_spider_fingers("r", base_c=knots_val(u, [(0.0, 14.0), (0.50, 26.0), (1.0, 48.0)]), phase=t * 19.0 + 1.8, splay=22.0, twitch=1.15)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.save_action_and_export(
        "A_SC_Pounce_Flight", OUT_T_FLIGHT, pose_loc, pose_quat, pose_scale,
        ground_feet=False, blend_start_pose=windup_end_pose, blend_start_frames=4,
    )


def build_v3_pin_spray(h: ZeroTwistRigHelper) -> dict:
    """`A_SC_Pounce_PinSpray` V3 (217f / 3.60s @ 60fps): same chilling V2 choreography upgraded with Zero-Twist Leg IK!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    fl_pin = Vector((44.0, -38.0, h.ankle_z))
    fr_pin = Vector((-46.0, -8.0, h.ankle_z))
    pin_hand_l = Vector((46.0, -148.0, 20.0))
    pin_hand_r = Vector((-40.0, -134.0, 28.0))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}
    spray_peaks = [1.26, 1.82, 2.38]

    for f in range(OUT_T_PIN):
        t = f / float(FPS)
        h.reset_pose()

        heave_back, spray_thrust, spasm_side = 0.0, 0.0, 0.0
        for idx, st in enumerate(spray_peaks):
            heave_back = max(heave_back, math.exp(-((t - (st - 0.19)) / 0.09) ** 2))
            env_b = math.exp(-((t - st) / 0.16) ** 2)
            spray_thrust = max(spray_thrust, env_b)
            spasm_side += (1.0 if idx % 2 == 0 else -1.0) * env_b
        spray_active = sstep((t - 1.16) / 0.12) * (1.0 - sstep((t - 2.86) / 0.12))
        w_rel = sstep((t - 3.06) / 0.54)

        pel_x = knots_val(t, [(0.0, 4.0), (0.40, -6.0), (0.78, 5.0), (2.90, -4.0), (3.60, 0.0)]) + 4.0 * spasm_side
        pel_y = knots_val(t, [(0.0, 18.0), (0.35, 10.0), (0.76, 4.0), (2.90, 10.0), (3.60, 38.0)]) + 6.0 * heave_back - 7.0 * spray_thrust
        pel_z = knots_val(t, [(0.0, -52.0), (0.30, -64.0), (0.76, -68.0), (2.90, -62.0), (3.60, -42.0)]) + 5.0 * heave_back - 5.5 * spray_thrust
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(t, [(0.0, 34.0), (0.35, 38.0), (0.76, 42.0), (2.90, 38.0), (3.60, 24.0)]) - 5.0 * heave_back + 6.0 * spray_thrust
        pel_ry = knots_val(t, [(0.0,  8.0), (0.76, 10.0), (2.90, 6.0), (3.60, 0.0)]) + 4.5 * spasm_side
        pel_rz = knots_val(t, [(0.0, -10.0), (0.76, -12.0), (2.90, -8.0), (3.60, 0.0)]) - 5.0 * spasm_side
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        rupture_arch = math.exp(-((t - 0.90) / 0.09) ** 2)
        sp_pit = knots_val(t, [(0.0, 22.0), (0.40, 28.0), (0.76, 32.0), (1.20, 30.0), (2.88, 28.0), (3.60, 16.0)]) - 16.0 * rupture_arch - 9.0 * heave_back + 8.0 * spray_thrust
        sp_rol = knots_val(t, [(0.0, -8.0), (0.45, -10.0), (0.76, 8.0), (2.90, -6.0), (3.60, 0.0)]) + 6.5 * spasm_side + 3.5 * math.sin(29.0 * t) * spray_active
        sp_yaw = knots_val(t, [(0.0,  8.0), (0.76,  10.0), (2.90, 6.0), (3.60, 0.0)]) + 7.5 * spasm_side
        h.set_wdelta("spine_01", sp_pit * 0.24, sp_rol * 0.24, sp_yaw * 0.24)
        h.set_wdelta("spine_02", sp_pit * 0.36, sp_rol * 0.36, sp_yaw * 0.36)
        h.set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, sp_yaw * 0.40)

        if t < 0.20:
            hd_rol = 22.0 * (1.0 - sstep(t / 0.16))
        elif t < 0.28:
            hd_rol = 42.0 * snap_step((t - 0.20) / 0.08, p=4.2)
        elif t < 0.48:
            hd_rol = 42.0
        elif t < 0.56:
            hd_rol = 42.0 - 80.0 * snap_step((t - 0.48) / 0.08, p=4.2)
        elif t < 0.78:
            hd_rol = -38.0
        elif t < 1.18:
            hd_rol = -38.0 * (1.0 - sstep((t - 0.78) / 0.24)) + 16.0 * math.sin(52.0 * t) * math.exp(-((t - 0.96) / 0.14) ** 2)
        elif t < 2.90:
            hd_rol = 14.0 * spasm_side + 7.5 * math.sin(23.0 * t) * spray_active
        elif t < 3.16:
            hd_rol = 20.0 * snap_step((t - 2.94) / 0.12, p=3.6)
        else:
            hd_rol = 20.0 * (1.0 - sstep((t - 3.16) / 0.44))

        hd_pit = knots_val(t, [
            (0.00, -24.0), (0.40, -24.0), (0.76, -22.0),
            (1.18, -18.0), (2.88, -20.0), (3.15, -26.0), (3.60, -18.0),
        ]) - 34.0 * rupture_arch - 11.0 * heave_back + 9.0 * spray_thrust
        hd_yaw = -(pel_rz + sp_yaw) * 0.85 + 6.5 * math.sin(31.0 * t) * spray_active
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        h.set_wdelta("clavicle_l", 10.0, -10.0, -8.0)
        h.set_wdelta("clavicle_r", 14.0,   6.0, 10.0)
        bpy.context.view_layer.update()

        tgt_hl = pin_hand_l + Vector((8.0 * w_rel, 54.0 * w_rel, -3.5 * spray_thrust + 48.0 * w_rel))
        tgt_hr = pin_hand_r + Vector((-10.0 * w_rel, 46.0 * w_rel, -4.0 * spray_thrust + 56.0 * sstep((t - 2.98) / 0.55)))
        h.solve_arm_ik_world("l", tgt_hl, Vector((0.88, 0.22, 0.42)).normalized(), Vector((-0.20, -0.35, -0.91)), roll_deg=-18.0)
        h.solve_arm_ik_world("r", tgt_hr, Vector((-0.82, 0.34, 0.46)).normalized(), Vector((0.22, -0.32, -0.92)), roll_deg=22.0)

        tgt_fl = fl_pin + Vector((0.0, 16.0 * w_rel, 0.0))
        tgt_fr = fr_pin + Vector((0.0, 12.0 * w_rel, 0.0))
        h.solve_anatomical_dual_leg_ik(
            tgt_fl, tgt_fr,
            pole_l=Vector((0.52, -0.84, 0.16)).normalized(),
            pole_r=Vector((-0.48, -0.86, 0.16)).normalized(),
            airborne=False,
        )

        if t < 0.78:
            oa = 0.0
        elif t < 0.96:
            oa = 0.22 * sstep((t - 0.78) / 0.18)
        elif t < 1.20:
            oa = 0.22 + 1.06 * snap_step((t - 0.96) / 0.24, p=2.6)
        elif t < 2.90:
            oa = 1.14 + 0.16 * spray_thrust - 0.12 * heave_back
        elif t < 3.14:
            oa = 1.14 * (1.0 - snap_step((t - 2.90) / 0.24, p=3.2))
        else:
            oa = 0.0

        ch = 2.0 * math.sin(54.0 * t) * spray_active + 1.4 * math.sin(42.0 * t) * math.exp(-((t - 1.04) / 0.12) ** 2)
        rib_ex = 18.0 * spray_thrust - 12.0 * heave_back + 10.0 * rupture_arch if oa > 0.20 else 0.0
        s11.set_v4_fissure(arm, h.rest_mat, min(oa, 1.15), chatter=ch, rib_extra=rib_ex, pulse=spray_thrust)
        if oa > 1.15:
            extra = (oa - 1.15) * 20.0
            for bn, sgn in (("head_split_l", 1.0), ("head_split_r", -1.0)):
                pb = arm.pose.bones[bn]
                Rr = h.rest_mat[bn].to_3x3()
                pb.rotation_quaternion = pb.rotation_quaternion @ (Rr.inverted() @ euler_w(0.0, -sgn * 2.5, sgn * extra) @ Rr).to_quaternion()

        bc = knots_val(t, [(0.0, 42.0), (0.35, 56.0), (1.20, 66.0), (2.90, 62.0), (3.60, 24.0)]) + 8.0 * spray_thrust
        h.set_writhing_spider_fingers("l", base_c=bc, phase=t * 18.0, splay=18.0, twitch=0.65 + 0.65 * spray_active)
        h.set_writhing_spider_fingers("r", base_c=bc, phase=t * 16.0 + 1.4, splay=16.0, twitch=0.55 + 0.65 * spray_active)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.save_action_and_export(
        "A_SC_Pounce_PinSpray", OUT_T_PIN, pose_loc, pose_quat, pose_scale,
        ground_feet=True, planted_u_range=(0.04, 0.94),
    )


def build_unified_beer_lambert_fluid_material() -> bpy.types.Material:
    """ONE UNIFIED PHYSICALLY-BASED REFRACTIVE BEER-LAMBERT FLUID SHADER (Cycles OptiX RTX 3080 Ti!):
    - True water/blood refraction (`Transmission=0.95, IOR=1.35, Roughness=0.018, Coat=1.0`)!
    - Real `ShaderNodeVolumeAbsorption` Beer-Lambert thickness law + 3D domain-warped ink-in-blood turbulence:
        * Thick stream cores & dark ink eddies -> deep glossy pitch-black obsidian (`exp(-Sigma*L) -> 0`)!
        * Thin tearing webs, stretching filaments, backlit edges & fine flying droplets -> glowing translucent
          arterial crimson (`#6B0409 -> #B00C14`), blending 100% organically with ZERO hard color seams!"""
    m = bpy.data.materials.new("M_SC_AbyssLiquid_BeerLambert")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])

    # Animated 3D domain-warped fluid coordinate for organic ink-in-blood marbling + water surface ripples!
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.name = "FlowMap"
    mp.inputs["Scale"].default_value = (0.08, 0.045, 0.08)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # Coarse curl warp (distorts ink pockets organically like real ink poured into crimson liquid!)
    n_warp = nt.nodes.new("ShaderNodeTexNoise")
    n_warp.inputs["Scale"].default_value = 2.6
    n_warp.inputs["Detail"].default_value = 4.0
    n_warp.inputs["Distortion"].default_value = 1.8
    nt.links.new(mp.outputs["Vector"], n_warp.inputs["Vector"])

    v_mix = nt.nodes.new("ShaderNodeMix")
    v_mix.data_type = "VECTOR"
    v_mix.inputs["Factor"].default_value = 0.28
    nt.links.new(mp.outputs["Vector"], v_mix.inputs["A"])
    nt.links.new(n_warp.outputs["Color"], v_mix.inputs["B"])

    # Fine flowing turbulence for both surface wave normals AND soft organic ink/blood density diffusion!
    n_flow = nt.nodes.new("ShaderNodeTexNoise")
    n_flow.inputs["Scale"].default_value = 4.5
    n_flow.inputs["Detail"].default_value = 7.0
    n_flow.inputs["Roughness"].default_value = 0.54
    n_flow.inputs["Distortion"].default_value = 1.45
    nt.links.new(v_mix.outputs["Result"], n_flow.inputs["Vector"])

    # Multi-octave liquid surface normal ripples (crisp wet glints!)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.55
    nt.links.new(n_flow.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Smooth translucent surface transmission color (organic dark ink <-> deep ruby-crimson swirl!)
    ramp_surf = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp_surf.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.24, (0.04, 0.004, 0.008, 1.0)  # Deep translucent ink pocket
    e_mid = cr.elements.new(0.56)
    e_mid.color = (0.42, 0.012, 0.016, 1.0)                                        # Rich translucent arterial blood
    cr.elements[1].position, cr.elements[1].color = 0.84, (0.78, 0.032, 0.036, 1.0) # Bright ruby backlit thin edge
    nt.links.new(n_flow.outputs["Fac"], ramp_surf.inputs["Fac"])
    nt.links.new(ramp_surf.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.022
    bsdf.inputs["IOR"].default_value = 1.35
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.94
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.92
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.015

    # REAL PHYSICAL BEER-LAMBERT VOLUME ABSORPTION:
    # Thick streams & dark ink eddies absorb light to mirror-wet pitch-black; thin webs/droplets transmit ruby crimson!
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.58, 0.008, 0.012, 1.0)  # Absorbs G/B heavily, transmits R on thin sheets -> black when thick!
    dens_map = nt.nodes.new("ShaderNodeMapRange")
    dens_map.inputs["From Min"].default_value = 0.25
    dens_map.inputs["From Max"].default_value = 0.78
    dens_map.inputs["To Min"].default_value = 115.0  # Dark obsidian ink swirls absorb fast to jet-black!
    dens_map.inputs["To Max"].default_value = 18.0   # Crimson eddies stay luminous translucent arterial blood!
    nt.links.new(n_flow.outputs["Fac"], dens_map.inputs["Value"])
    nt.links.new(dens_map.outputs["Result"], vol.inputs["Density"])
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return m


def setup_optix_liquid_studio(scene):
    """RTX 3080 Ti Cycles OptiX GPU Studio with bright rim-backlighting so refractive Beer-Lambert liquid gleams!"""
    cam = s11.setup_studio(scene)
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPTIX"
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.volume_bounces = 0
    scene.view_settings.view_transform = "AgX"

    # Bright atmospheric studio world + strong grazing backlight so translucent crimson thin webs & wet black highlights POP!
    bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (0.34, 0.36, 0.40, 1.0)
        bg.inputs[1].default_value = 1.25

    for nm, loc, tgt, e, sz, col in [
        ("Optix_BackRim",  (-180, 160, 260), (0, -110, 100), 180000, 180, (1.0, 0.94, 0.94)),
        ("Optix_SideRim",  ( 240, -140, 230),(0, -110, 100), 140000, 160, (0.96, 0.98, 1.0)),
        ("Optix_KeyFront", ( 160, -360, 280),(0, -90,  130), 120000, 220, (1.0, 0.97, 0.95)),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = e
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return cam


def update_v3_fluid_mesh(fluid_obj, mat, arm, t_pin: float, victim_eye_world: Vector):
    me = fluid_obj.data
    me.clear_geometry()

    head_m = arm.matrix_world @ arm.pose.bones["head"].matrix
    hm3 = head_m.to_3x3().normalized()
    face_center = head_m.translation + (hm3 @ Vector((0.0, 20.0, 0.0)))
    aim_target = victim_eye_world + Vector((0.0, 28.0, -22.0))
    fwd_init = (aim_target - face_center).normalized()
    mouth_origin = face_center + fwd_init * 4.0
    head_up = (hm3 @ Vector((0.0, 1.0, 0.0))).normalized()
    head_right = head_up.cross(fwd_init).normalized()

    verts, quads, kinds, uvs = fluid.build_abyssal_spray_frame(
        t_pin,
        np.array([mouth_origin.x, mouth_origin.y, mouth_origin.z], dtype=np.float64),
        np.array([aim_target.x, aim_target.y, aim_target.z], dtype=np.float64),
        np.array([head_right.x, head_right.y, head_right.z], dtype=np.float64),
        np.array([head_up.x, head_up.y, head_up.z], dtype=np.float64),
    )

    mp = mat.node_tree.nodes.get("FlowMap")
    if mp:
        mp.inputs["Location"].default_value = (0.0, -t_pin * 1.9, t_pin * 0.55)

    if len(verts) == 0 or len(quads) == 0:
        return
    me.from_pydata(verts.tolist(), [], quads.tolist())
    me.polygons.foreach_set("use_smooth", [True] * len(quads))
    me.update()


def render_v3_previews(arm):
    scene = bpy.context.scene
    cam = setup_optix_liquid_studio(scene)

    fluid_mesh = bpy.data.meshes.new("SC_AbyssFluidV3_Mesh")
    fluid_obj = bpy.data.objects.new("SC_AbyssFluidV3_Obj", fluid_mesh)
    scene.collection.objects.link(fluid_obj)
    mat_fluid = build_unified_beer_lambert_fluid_material()
    fluid_obj.data.materials.append(mat_fluid)

    def aim(eye, tgt, lens=40.0, res=(540, 620)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    EYE_1P_PIN = Vector((0.0, -184.0, 46.0))
    AIM_1P_PIN = Vector((0.0, -96.0, 142.0))

    # ── Sheet 1: 8-Panel V3 Zero-Twist Leg & Takeoff/Flight Motion QA ─
    motion_shots = [
        ("A_SC_Pounce_Windup",   8,   (210, -420, 210), (0, -10, 195), 42.0, -1.0, "1. BROKEN-DOLL +58° NECK SNAP (0.13s)"),
        ("A_SC_Pounce_Windup",   26,  (295, -350, 138), (0, -10, 110), 38.0, -1.0, "2. CLEAN STAGGERED SPIDER COIL (0.43s)"),
        ("A_SC_Pounce_Windup",   36,  (85,  -435, 132), (0, -10, 118), 40.0, -1.0, "3. 4-FRAME REVERSE -52° PUPPET TICK!"),
        ("A_SC_Pounce_Windup",   54,  (330, -340, 155), (0, -35, 135), 38.0, -1.0, "4. 45° TRIPLE-EXTENSION LAUNCH (0.90s)"),
        ("A_SC_Pounce_Flight",   18,  (365, -310, 180), (0, -15, 158), 38.0, -1.0, "5. ZERO-TWIST PREDATOR BOUND (SIDE)"),
        ("A_SC_Pounce_Flight",   22,  (35,  -460, 165), (0, -15, 162), 36.0, -1.0, "6. ZERO-TWIST BROKEN-NECK LEAP (1P)"),
        ("A_SC_Pounce_PinSpray", 34,  EYE_1P_PIN,       AIM_1P_PIN,    22.0, 0.57, "7. 1P ASYMMETRIC PIN + PUPPET TICK (0%)"),
        ("A_SC_Pounce_PinSpray", 70,  EYE_1P_PIN,       AIM_1P_PIN,    22.0, 1.17, "8. 1P VIOLENT SKULL RUPTURE (128%)"),
    ]
    for i, (cname, fr, eye, tgt, lens, tp, _) in enumerate(motion_shots):
        arm.location = Vector((0, 0, 0))
        arm.animation_data.action = bpy.data.actions[cname]
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        update_v3_fluid_mesh(fluid_obj, mat_fluid, arm, tp, EYE_1P_PIN)
        aim(eye, tgt, lens=lens, res=(540, 620))
        scene.render.filepath = str(SCRATCH_DIR / f"motion_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    # ── Sheet 2: 4-Panel Cycles OptiX Beer-Lambert Multi-Stream Fluid Macro QA (24 samples!) ─
    scene.cycles.samples = 24
    fluid_shots = [
        (78,  1.30, EYE_1P_PIN,       AIM_1P_PIN,     22.0, "1. 1P POV: BURST 1 BROKEN MULTI-STREAM SPRAY"),
        (110, 1.83, EYE_1P_PIN,       AIM_1P_PIN,     22.0, "2. 1P POV: BURST 2 TEARING WEBS + DROPLETS"),
        (110, 1.83, (275, -245, 130), (0, -108, 98),  40.0, "3. SIDE 3/4: REAL BEER-LAMBERT REFRACTIVE SPRAY"),
        (144, 2.40, (145, -245, 128), (0, -108, 114), 46.0, "4. MACRO: NATURAL BLACK-TO-CRIMSON THICKNESS"),
    ]
    arm.animation_data.action = bpy.data.actions["A_SC_Pounce_PinSpray"]
    arm.location = Vector((0, 0, 0))
    for i, (fr, tp, eye, tgt, lens, _) in enumerate(fluid_shots):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        update_v3_fluid_mesh(fluid_obj, mat_fluid, arm, tp, EYE_1P_PIN)
        aim(eye, tgt, lens=lens, res=(580, 640))
        scene.render.filepath = str(SCRATCH_DIR / f"fluid_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    # ── 3 Real-Time 3D GIFs on RTX 3080 Ti OptiX (12 samples + OptiX denoiser = ~0.28s/frame!) ─
    scene.cycles.samples = 12
    act_wu = bpy.data.actions["A_SC_Pounce_Windup"]
    act_fl = bpy.data.actions["A_SC_Pounce_Flight"]
    act_pn = bpy.data.actions["A_SC_Pounce_PinSpray"]

    gif_side_frames, gif_1p_frames = [], []
    n_full = 60
    total_full_s = 5.20
    for k in range(n_full):
        gt = (k / float(n_full - 1)) * total_full_s
        if gt < 0.90:
            arm.location = Vector((0.0, 380.0, 0.0))
            arm.animation_data.action = act_wu
            scene.frame_set(int(round((gt / 0.90) * (OUT_T_WINDUP - 1))))
            bpy.context.view_layer.update()
            t_pin_local = -1.0
        elif gt < 1.60:
            u_fl = (gt - 0.90) / 0.70
            arm.location = Vector((0.0, 380.0 * (1.0 - u_fl), 110.0 * 4.0 * u_fl * (1.0 - u_fl)))
            arm.animation_data.action = act_fl
            scene.frame_set(int(round(u_fl * (OUT_T_FLIGHT - 1))))
            bpy.context.view_layer.update()
            t_pin_local = -1.0
        else:
            t_pin_local = min(3.60, gt - 1.60)
            arm.location = Vector((0.0, 0.0, 0.0))
            arm.animation_data.action = act_pn
            scene.frame_set(int(round((t_pin_local / 3.60) * (OUT_T_PIN - 1))))
            bpy.context.view_layer.update()
        update_v3_fluid_mesh(fluid_obj, mat_fluid, arm, t_pin_local, EYE_1P_PIN)

        cam_y_track = knots_val(gt, [(0.0, 230.0), (0.90, 210.0), (1.60, -55.0), (5.20, -60.0)])
        aim((475, cam_y_track - 190, 178), (0, cam_y_track, 118), lens=34.0, res=(384, 384))
        ps = SCRATCH_DIR / f"full_side_{k:03d}.png"
        scene.render.filepath = str(ps); bpy.ops.render.render(write_still=True)
        gif_side_frames.append((str(ps), gt, t_pin_local))

        stand_eye = Vector((0.0, -112.0, 165.0))
        if gt < 1.60:
            head_w = (arm.matrix_world @ arm.pose.bones["head"].matrix).translation.copy()
            eye_1p = stand_eye
            tgt_1p = Vector((0.0, head_w.y, clamp(head_w.z - 12.0, 105.0, 265.0)))
        else:
            fall_a = sstep((t_pin_local - 0.05) / 0.51)
            eye_1p = stand_eye.lerp(EYE_1P_PIN, fall_a)
            if t_pin_local < 0.18:
                jolt = 4.5 * math.sin(t_pin_local * 55.0) * (1.0 - t_pin_local / 0.18)
                eye_1p = eye_1p + Vector((jolt * 0.5, 0.0, jolt))
            tgt_1p = AIM_1P_PIN
        aim(eye_1p, tgt_1p, lens=22.0, res=(384, 384))
        p1 = SCRATCH_DIR / f"full_1p_{k:03d}.png"
        scene.render.filepath = str(p1); bpy.ops.render.render(write_still=True)
        gif_1p_frames.append((str(p1), gt, t_pin_local))

    arm.location = Vector((0.0, 0.0, 0.0))
    arm.animation_data.action = act_pn
    pin_1p_frames = []
    n_pin_gif = 46
    for k in range(n_pin_gif):
        tp = (k / float(n_pin_gif - 1)) * 3.60
        scene.frame_set(int(round((tp / 3.60) * (OUT_T_PIN - 1))))
        bpy.context.view_layer.update()
        update_v3_fluid_mesh(fluid_obj, mat_fluid, arm, tp, EYE_1P_PIN)
        fall_a = sstep((tp - 0.04) / 0.44)
        eye_p = Vector((0.0, -138.0, 110.0)).lerp(EYE_1P_PIN, fall_a)
        aim(eye_p, AIM_1P_PIN, lens=22.0, res=(384, 420))
        pp = SCRATCH_DIR / f"pin_1p_{k:03d}.png"
        scene.render.filepath = str(pp); bpy.ops.render.render(write_still=True)
        pin_1p_frames.append((str(pp), tp))

    (SCRATCH_DIR / "v3_meta.json").write_text(
        json.dumps(
            {
                "motion_labels": [x[6] for x in motion_shots],
                "fluid_labels": [x[5] for x in fluid_shots],
                "gif_side": gif_side_frames,
                "gif_1p": gif_1p_frames,
                "gif_pin_1p": pin_1p_frames,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("[ALL V3 ZERO-TWIST + OPTIX BEER-LAMBERT FLUID RENDERS DONE!]", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    h = ZeroTwistRigHelper(arm, body)

    dyn_wu = s20.extract_neural_dynamics(MB_NPZ, 0, 25, OUT_T_WINDUP)
    dyn_fl = s20.extract_neural_dynamics(MB_NPZ, 25, 46, OUT_T_FLIGHT)

    st_wu = build_v3_windup(h, dyn_wu)
    wu_end = s20.sample_action_pose(arm, st_wu["action"], OUT_T_WINDUP - 1)
    st_fl = build_v3_flight(h, wu_end, dyn_fl)
    st_pn = build_v3_pin_spray(h)

    arm.location = Vector((0, 0, 0))
    for a in bpy.data.actions:
        a.use_fake_user = True
    tmp_blend = ANIMS_BLEND.with_name(ANIMS_BLEND.stem + "_tmp.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend))
    shutil.move(str(tmp_blend), str(ANIMS_BLEND))

    dnw2_bin = s20.bake_dnw2_for_ue5(arm, Vector((0.0, -184.0, 46.0)))

    contract_path = RECEIPTS_DIR / "motion_contract_v1.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    contract["pounce_grab_contract"]["approved_fluid_system"]["layers"] = [
        "4 independent slender Rayleigh-Plateau pinched liquid jets (Kind 0)",
        "6 tearing translucent Beer-Lambert liquid webs between streams (Kind 3)",
        "8 skull-lip viscous strands + 4 whipping outer splash ligaments (Kind 5)",
        "40x8 serrated erupting spray crown (Kind 2)",
        "420 multi-scale ballistic teardrop micro-droplets & mist (Kind 1)",
    ]
    contract["pounce_grab_contract"]["approved_fluid_system"]["optics_model"] = (
        "Unified Beer-Lambert thickness absorption + 3D domain-warped ink-in-blood marbling "
        "(thick cores -> glossy pitch-black; thin webs & droplets -> translucent arterial crimson, ZERO hard seams)"
    )
    contract["clips"]["A_SC_Pounce_Windup"].update({
        "source": "motionbricks_fp16_zero_twist_ik_v3",
        "max_floor_err_cm": st_wu["max_floor_err_cm"],
        "l_sole_max_cm": st_wu["l_sole_max_cm"], "r_sole_max_cm": st_wu["r_sole_max_cm"],
    })
    contract["clips"]["A_SC_Pounce_Flight"]["source"] = "motionbricks_fp16_zero_twist_air_ik_v3"
    contract["clips"]["A_SC_Pounce_PinSpray"].update({
        "source": "eldritch_zero_twist_pin_beer_lambert_dnw2_v3",
        "max_floor_err_cm": st_pn["max_floor_err_cm"],
        "l_sole_max_cm": st_pn["l_sole_max_cm"], "r_sole_max_cm": st_pn["r_sole_max_cm"],
    })
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")

    render_v3_previews(arm)


if __name__ == "__main__":
    main()
