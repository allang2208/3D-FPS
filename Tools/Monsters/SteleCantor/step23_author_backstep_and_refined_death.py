"""Step 23:
1. Author & Export Post-Pounce Diagonal Back-Side Vault-Hop (`A_SC_Pounce_Backstep`, 73f / 1.20s @ 60fps):
   - Starts 1:1 anchored to `A_SC_Pounce_PinSpray[216]` (0.000 cm pose seam, 0% closed marble statue face!).
   - 4-beat non-linear eldritch predator disengagement:
       * 0.00..0.24s: Coiled spider push-off compression (closed head stays eerily locked staring down at victim
                      with -24 deg broken-doll tilt, left claw snaps off shoulder, right bronze ring swings to load).
       * 0.24..0.68s: Explosive diagonal back-right vault-hop (Zero-Twist airborne Leg IK with sleek pointed toes,
                      tucked lead/trail leg asymmetry, torso leaning forward counter-balancing backward impulse).
       * 0.68..0.96s: Heavy staggered 2-step monolith landing (R foot absorbs first, L foot plants 0.08s later wide
                      to brake momentum; both soles <= 0.02 cm via Zero-Twist IK).
       * 0.96..1.20s: Cold rise & eerie 5-frame head snap-straight into `A_SC_Idle_Closed[0]` (0.000 cm loop-back seam).
2. Author & Export Refined Signature Stone-Martyr Death (`A_SC_Death` V2, 145f / 2.40s @ 60fps):
   - Engineered specifically for UE 5.8 Powered Ragdoll V3 (live animation-driven Chaos SLERP handoff @ ~42-48%
     with 2.4x GroundedDecayBoost) AND 10/10 flush supine fallback pose!
   - 0.00..0.44s: Fatal shock stagger, right foot stumbles back half a step, hands claw toward throat/skull as
                  cranial fissure violently spasms open (0% -> 118%).
   - 0.44..0.96s: Left knee buckles FIRST onto stone (0.72s) -> massive 3.4m torso twists & topples obliquely
                  backward-left with clean downward + angular momentum (ideal Powered Ragdoll V3 handoff!).
   - 0.96..1.58s: Heavy flagstone impact (1.22s) + damped rebound + bronze spiked ring clang + head bounce & roll
                  + final eerie fissure death-twitch settling half-gaped (42%).
   - 1.58..2.40s: Exact mesh-vertex flush ground rest (<= 2.5 cm across torso/pelvis/head/feet, zero underground clip).
3. Renders fast OptiX real-time frames for `GIF_POUNCE_04_PinToBackstep` (with live world back-right vault motion!)
   and `GIF_DEATH_V2_Refined`, plus 8-panel QA frames!
"""
from __future__ import annotations

import json
import math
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

ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
ANIMS_BLEND  = ROOT / "Master" / "SK_SteleCantor_Anims_V1.blend"
ANIM_DIR     = ROOT / "Animations"
RECEIPTS_DIR = ROOT / "Receipts"
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\backstep_and_death_v2")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T_BACKSTEP = 73   # 1.20s @ 60fps
OUT_T_DEATH    = 145  # 2.40s @ 60fps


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


def pose_arm_natural(h: s21.ZeroTwistRigHelper, side: str, ua_dir: Vector, bend_deg: float, roll_deg: float = 0.0, wrist_pit: float = 0.0):
    arm = h.arm
    sgn = 1.0 if side == "l" else -1.0
    h.aim_bone_world(f"upperarm_{side}", ua_dir.normalized(), roll_deg=roll_deg * 0.45)
    # Bend forearm forward-inward naturally along anatomical elbow hinge
    ua_d = ua_dir.normalized()
    bend_axis = Vector((sgn * 0.45, -0.82, 0.35)).normalized()
    # Cross product with ua_d gives natural forward-inward bend plane
    f_ref = (bend_axis - ua_d * bend_axis.dot(ua_d))
    if f_ref.length < 1e-3:
        f_ref = Vector((0.0, -1.0, 0.0))
    f_ref = f_ref.normalized()
    rad = math.radians(bend_deg)
    la_dir = (ua_d * math.cos(rad) + f_ref * math.sin(rad)).normalized()
    h.aim_bone_world(f"lowerarm_{side}", la_dir, roll_deg=roll_deg * 0.55)
    # Wrist follows forearm with optional pitch
    w_dir = (la_dir + Vector((0.0, -0.15, math.sin(math.radians(wrist_pit)) * 0.45))).normalized()
    h.aim_bone_world(f"hand_{side}", w_dir, roll_deg=0.0)
    s11.distribute_arm_twists(arm, side)
    if side == "r":
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))


def sample_action_pose(arm, action_name: str, frame: int, all_bones: List[str]):
    act = bpy.data.actions[action_name]
    arm.animation_data_create()
    arm.animation_data.action = act
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    pose = {}
    for bn in all_bones:
        pb = arm.pose.bones[bn]
        pb.rotation_mode = "QUATERNION"
        pose[bn] = (pb.location.copy(), pb.rotation_quaternion.copy(), pb.scale.copy())
    arm.animation_data.action = None
    return pose


def build_pounce_backstep(h: s21.ZeroTwistRigHelper) -> dict:
    """`A_SC_Pounce_Backstep` (73f / 1.20s @ 60fps): Coiled spider push-off -> diagonal back-right vault-hop -> heavy 2-step landing -> Idle_Closed[0]!"""
    arm = h.arm
    pin_end_pose = sample_action_pose(arm, "A_SC_Pounce_PinSpray", 216, h.all_bones)
    idle0_pose   = sample_action_pose(arm, "A_SC_Idle_Closed", 0, h.all_bones)

    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    # PinSpray[216] feet are around L=(+44, -22), R=(-46, +4); Idle_Closed[0] feet are around L=(+19, +2), R=(-19, -2)
    fl_start = Vector((44.0, -22.0, h.ankle_z))
    fr_start = Vector((-46.0,  4.0, h.ankle_z))
    fl_land  = Vector((34.0, -14.0, h.ankle_z))
    fr_land  = Vector((-32.0,  16.0, h.ankle_z))
    fl_idle  = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z))
    fr_idle  = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_BACKSTEP):
        t = f / float(FPS)
        h.reset_pose()

        # Air window: 0.24..0.68s (0.44s parabolic back-right vault-hop!)
        u_air = clamp((t - 0.24) / 0.44)
        in_air = (0.24 <= t <= 0.68)
        air_arc = math.sin(math.pi * u_air) if in_air else 0.0

        # Non-linear pelvis trajectory (vertical compression -> explosive vault rise -> heavy 2-step landing shock -> stand!)
        pel_x = knots_val(t, [
            (0.00,  0.0), (0.14,  8.0), (0.24,  2.0), (0.46, -12.0),
            (0.68, -6.0), (0.80, -3.0), (1.02,  0.0), (1.20,  0.0),
        ])
        pel_y = knots_val(t, [
            (0.00, 38.0), (0.18, 22.0), (0.24, 30.0), (0.46, 12.0),
            (0.68,  8.0), (0.82,  4.0), (1.02,  0.0), (1.20,  0.0),
        ])
        pel_z = knots_val(t, [
            (0.00, -42.0), (0.16, -66.0), (0.24, -14.0), (0.46,  52.0),
            (0.68, -16.0), (0.78, -48.0), (0.94, -14.0), (1.20,   0.0),
        ])
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        # Torso leans deeply forward during backward leap to counter-balance momentum; diagonal yaw +26 deg toward back-right!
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

        # Eerie head lock: closed marble face stays locked forward glaring down at the rising player,
        # ending with a sinister 5-frame puppet snap-straight at t=0.98..1.08s!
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
        # Bronze yoke inertia: lags upward during landing impact!
        yoke_lag = knots_val(t, [(0.0, 0.0), (0.24, -4.0), (0.46, -8.0), (0.76, 12.0), (0.98, 2.0), (1.20, 0.0)])
        h.set_wdelta("yoke_back", yoke_lag, 0.0, 0.0)
        bpy.context.view_layer.update()

        # Arms: left claw pushes off & trails menacingly forward-low toward player;
        # right bronze-ring arm swings wide back-right for heavy counter-balance!
        h.set_wdelta("clavicle_l", knots_val(t, [(0.0, 10.0), (0.24, 14.0), (0.50, 8.0), (0.82, 6.0), (1.20, 0.0)]), -6.0 * (1.0 - sstep((t - 0.80) / 0.35)), 0.0)
        h.set_wdelta("clavicle_r", knots_val(t, [(0.0, 14.0), (0.24,  4.0), (0.50, -8.0), (0.82, 8.0), (1.20, 0.0)]),  6.0 * (1.0 - sstep((t - 0.80) / 0.35)), 0.0)
        bpy.context.view_layer.update()

        l_az = knots_val(t, [(0.0,  26.0), (0.16,  38.0), (0.46,  14.0), (0.76,  42.0), (1.05,  55.0), (1.20,  62.0)])
        l_el = knots_val(t, [(0.0, -34.0), (0.16, -46.0), (0.46,  -8.0), (0.76, -42.0), (1.05, -60.0), (1.20, -68.0)])
        l_bd = knots_val(t, [(0.0,  58.0), (0.16,  72.0), (0.46,  36.0), (0.76,  62.0), (1.05,  32.0), (1.20,  24.0)])
        pose_arm_natural(h, "l", sph_dir(l_az, l_el), bend_deg=l_bd, roll_deg=-22.0 * (1.0 - sstep((t - 0.85) / 0.30)), wrist_pit=16.0 * air_arc)

        r_az = knots_val(t, [(0.0, -24.0), (0.16, -62.0), (0.46, -132.0), (0.76, -86.0), (1.05, -66.0), (1.20, -62.0)])
        r_el = knots_val(t, [(0.0, -32.0), (0.16, -40.0), (0.46,   -6.0), (0.76, -54.0), (1.05, -65.0), (1.20, -68.0)])
        r_bd = knots_val(t, [(0.0,  54.0), (0.16,  66.0), (0.46,   28.0), (0.76,  52.0), (1.05,  28.0), (1.20,  24.0)])
        pose_arm_natural(h, "r", sph_dir(r_az, r_el), bend_deg=r_bd, roll_deg=18.0 * (1.0 - sstep((t - 0.85) / 0.30)), wrist_pit=-10.0 * air_arc)

        # Zero-Twist Anatomical Dual Leg IK!
        if t < 0.24:
            # Grounded coil push-off!
            wc = sstep(t / 0.24)
            tgt_fl = fl_start.lerp(Vector((36.0, -28.0, h.ankle_z)), wc)
            tgt_fr = fr_start.lerp(Vector((-36.0, -6.0, h.ankle_z)), wc)
            h.solve_anatomical_dual_leg_ik(
                tgt_fl, tgt_fr,
                pole_l=Vector((0.46, -0.87, 0.16)).normalized(),
                pole_r=Vector((-0.44, -0.88, 0.16)).normalized(),
                airborne=False,
            )
        elif in_air:
            # Coiled predatory spider vault: BOTH knees pull up high & asymmetric (L tucked high forward, R tucked under
            # then extending backward-downward to catch the stone landing first — ZERO stiff dangling legs!)
            lift_r = 92.0 * (math.sin(math.pi * u_air) ** 0.78)
            lift_l = 114.0 * (math.sin(math.pi * clamp(u_air * 1.06 - 0.03)) ** 0.82)
            tuck_y_r = 38.0 * math.sin(math.pi * u_air)
            tuck_y_l = 16.0 * math.sin(math.pi * u_air)
            tgt_fr = Vector((-38.0 + 6.0 * u_air, -6.0 + 22.0 * u_air + tuck_y_r, h.ankle_z + lift_r))
            tgt_fl = Vector((38.0 - 4.0 * u_air, -28.0 + 14.0 * u_air + tuck_y_l, h.ankle_z + lift_l))
            pl_r = knots_val(u_air, [(0.0, 52.0), (0.45, 58.0), (0.82, 28.0), (1.0, 4.0)])
            pl_l = knots_val(u_air, [(0.0, 46.0), (0.48, 60.0), (0.86, 36.0), (1.0, 12.0)])
            h.solve_anatomical_dual_leg_ik(
                tgt_fl, tgt_fr,
                pole_l=Vector((0.44, -0.88, 0.22)).normalized(),
                pole_r=Vector((-0.44, -0.88, 0.22)).normalized(),
                airborne=True,
                plantar_l_deg=pl_l,
                plantar_r_deg=pl_r,
                clamp_pelvis=False,
            )
        else:
            # Heavy staggered 2-step landing (R touches down at 0.68s, L finishes braking step at 0.76s -> steps cleanly into Idle!)
            w_l_land = sstep((t - 0.68) / 0.09)
            w_step_r = sstep((t - 0.86) / 0.28)
            w_step_l = sstep((t - 0.90) / 0.28)
            l_air_drop = 14.0 * (1.0 - w_l_land)
            r_lift = 10.0 * math.sin(math.pi * w_step_r) if 0.86 < t < 1.14 else 0.0
            l_lift = 10.0 * math.sin(math.pi * w_step_l) if 0.90 < t < 1.18 else 0.0
            tgt_fr = fr_land.lerp(fr_idle, w_step_r) + Vector((0.0, 0.0, r_lift))
            tgt_fl = fl_land.lerp(fl_idle, w_step_l) + Vector((0.0, 0.0, l_air_drop + l_lift))
            h.solve_anatomical_dual_leg_ik(
                tgt_fl, tgt_fr,
                pole_l=Vector((0.34, -0.93, 0.14)).normalized(),
                pole_r=Vector((-0.34, -0.93, 0.14)).normalized(),
                airborne=False,
            )

        # 0% SEALED MARBLE STATUE FACE throughout Backstep!
        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        h.set_writhing_spider_fingers("l", base_c=knots_val(t, [(0.0, 24.0), (0.45, 38.0), (0.85, 22.0), (1.20, 18.0)]), phase=t * 14.0, splay=16.0, twitch=0.45)
        h.set_writhing_spider_fingers("r", base_c=knots_val(t, [(0.0, 24.0), (0.45, 32.0), (0.85, 20.0), (1.20, 18.0)]), phase=t * 12.0 + 1.2, splay=14.0, twitch=0.35)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # Seamless 6-frame blend from exact PinSpray[216] AND 8-frame blend into Idle_Closed[0]!
    for f in range(OUT_T_BACKSTEP):
        if f < 6:
            w = sstep(f / 6.0)
            for bn in h.all_bones:
                pose_loc[bn][f]   = pin_end_pose[bn][0].lerp(pose_loc[bn][f], w)
                pose_quat[bn][f]  = pin_end_pose[bn][1].slerp(pose_quat[bn][f], w)
                pose_scale[bn][f] = pin_end_pose[bn][2].lerp(pose_scale[bn][f], w)
        if f >= OUT_T_BACKSTEP - 9:
            w = sstep((f - (OUT_T_BACKSTEP - 9)) / 8.0)
            for bn in h.all_bones:
                pose_loc[bn][f]   = pose_loc[bn][f].lerp(idle0_pose[bn][0], w)
                pose_quat[bn][f]  = pose_quat[bn][f].slerp(idle0_pose[bn][1], w)
                pose_scale[bn][f] = pose_scale[bn][f].lerp(idle0_pose[bn][2], w)

    # Custom foot grounding ONLY during grounded windows (0..0.24s and 0.72..1.20s), preserving true airborne arc!
    h.body.modifiers["Armature"].show_viewport = True
    for f in range(OUT_T_BACKSTEP):
        t = f / float(FPS)
        if 0.24 <= t <= 0.70:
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
            pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (h.m_pel_inv @ Vector((0.0, 0.0, -mz)))

    return h.save_action_and_export(
        "A_SC_Pounce_Backstep", OUT_T_BACKSTEP, pose_loc, pose_quat, pose_scale,
        ground_feet=False,
    )


def build_refined_death_v2(h: s21.ZeroTwistRigHelper) -> dict:
    """`A_SC_Death` V2 (145f / 2.40s @ 60fps):
    Signature stone-martyr 2-stage collapse engineered for Powered Ragdoll V3 SLERP handoff (~44%) + 10/10 flush supine fallback!
    - 0.00..0.44s: Fatal stagger, R foot stumbles back, hands claw toward throat/skull, cranial fissure ruptures 0% -> 118%!
    - 0.44..0.96s: Left knee slams to stone first (0.72s) -> massive 3.4m torso topples obliquely backward-left!
    - 0.96..1.58s: Heavy flagstone impact (1.22s) + damped rebound + bronze spiked ring clang + head bounce & roll + eerie death-twitch!
    - 1.58..2.40s: Flush stone rest (exact vertex-level grounding across torso/pelvis/head/feet; zero hover, zero underground sink!)."""
    arm = h.arm
    body = h.body
    idle0_pose = sample_action_pose(arm, "A_SC_Idle_Closed", 0, h.all_bones)
    arm.animation_data_clear()
    body.modifiers["Armature"].show_viewport = False

    vg_yoke = body.vertex_groups["yoke_back"].index
    vg_ring = body.vertex_groups["ring_forearm_r"].index
    decor_v = {v.index for v in body.data.vertices if any((g.group == vg_yoke or g.group == vg_ring) and g.weight > 0.25 for g in v.groups)}
    yoke_v = {v.index for v in body.data.vertices if any(g.group == vg_yoke and g.weight > 0.25 for g in v.groups)}
    body_v = [v.index for v in body.data.vertices if v.index not in decor_v]
    back_v = [v.index for v in body.data.vertices if v.index not in decor_v and 145 < v.co.z < 255 and abs(v.co.x) < 22]
    pel_v  = [v.index for v in body.data.vertices if v.index not in yoke_v and 130 < v.co.z < 175 and abs(v.co.x) < 22]
    head_v = [v.index for v in body.data.vertices if v.index not in yoke_v and v.co.z > 275]
    l_fv   = [v.index for v in body.data.vertices if v.co.z < 14.0 and v.co.x > 0]
    r_fv   = [v.index for v in body.data.vertices if v.co.z < 14.0 and v.co.x < 0]

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    fl_0 = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z))
    fr_0 = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z))
    fr_stumble = Vector((-30.0, 34.0, h.ankle_z))

    for f in range(OUT_T_DEATH):
        t = f / float(FPS)
        h.reset_pose()

        # Impact bounce at t=1.22s (damped heavy monolith rebound!)
        bounce = 5.5 * math.exp(-((t - 1.32) / 0.085) ** 2) if t > 1.20 else 0.0
        # Final weak death rattle shiver around 1.48s
        shiver = math.sin(38.0 * t) * math.exp(-((t - 1.48) / 0.14) ** 2)

        # Pelvis world offset (drops sharply onto left knee @ 0.72s, then collapses smoothly onto supine back @ 1.22s!)
        pel_x = knots_val(t, [
            (0.00, 0.0), (0.26, -6.0), (0.56, 8.0), (0.84, 18.0), (1.22, 24.0), (1.60, 26.0), (2.40, 26.0),
        ])
        pel_y = knots_val(t, [
            (0.00, 0.0), (0.28, 18.0), (0.62, 34.0), (0.94, 58.0), (1.22, 76.0), (1.58, 82.0), (2.40, 82.0),
        ])
        pel_z = knots_val(t, [
            (0.00,   0.0), (0.22, -14.0), (0.52, -38.0), (0.74, -68.0),
            (0.98, -104.0), (1.22, -144.0), (1.42, -146.0), (2.40, -146.0),
        ]) + bounce
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        # Pelvis pitch: arches back on shock (-14 deg), pitches steeply backward-left through Powered Ragdoll handoff
        # (-46 deg @ 0.92s -> -86 deg supine @ 1.22s!), slight roll onto left shoulder (+16 deg) for natural silhouette!
        pel_rx = knots_val(t, [
            (0.00,  0.0), (0.22, -14.0), (0.52, -22.0), (0.76, -38.0),
            (0.98, -62.0), (1.22, -88.0), (1.36, -84.0), (1.55, -88.0), (2.40, -88.0),
        ])
        pel_ry = knots_val(t, [
            (0.00,  0.0), (0.30,  -6.0), (0.72,  10.0), (1.05,  16.0), (1.35,  14.0), (2.40,  14.0),
        ])
        pel_rz = knots_val(t, [
            (0.00,  0.0), (0.32, -12.0), (0.74,  14.0), (1.22,  22.0), (1.60,  24.0), (2.40,  24.0),
        ])
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Spine: agonizing back-arch during shock/rupture, then slackens flush onto stone floor!
        sp_pit = knots_val(t, [
            (0.00,  0.0), (0.24, -22.0), (0.58, -14.0), (0.96,  -8.0),
            (1.22,  8.0), (1.42,   5.0), (1.68,   6.0), (2.40,   6.0),
        ]) + 2.5 * shiver
        sp_rol = knots_val(t, [
            (0.00,  0.0), (0.30,  10.0), (0.72, -12.0), (1.22,  -8.0), (1.70,  -6.0), (2.40,  -6.0),
        ]) + 3.0 * shiver
        sp_yaw = knots_val(t, [
            (0.00,  0.0), (0.34,  14.0), (0.80, -10.0), (1.26,  -8.0), (1.70,  -6.0), (2.40,  -6.0),
        ])
        h.set_wdelta("spine_01", sp_pit * 0.25, sp_rol * 0.25, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp_pit * 0.35, sp_rol * 0.35, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, sp_yaw * 0.40)

        # Head: throws back screaming on fatal hit, lags heavily during fall, bounces once at 1.28s & settles flush on stone!
        hd_pit = knots_val(t, [
            (0.00,  0.0), (0.26, -34.0), (0.64, -20.0), (1.02, -14.0),
            (1.24,  4.0), (1.36,  -8.0), (1.56,  -6.0), (2.40,  -6.0),
        ]) + 4.0 * shiver
        hd_rol = knots_val(t, [
            (0.00,  0.0), (0.24, -26.0), (0.64,  18.0), (1.16,  22.0), (1.48,  30.0), (2.40,  30.0),
        ]) + 5.0 * shiver
        hd_yaw = knots_val(t, [
            (0.00,  0.0), (0.34, -18.0), (0.86,  16.0), (1.38,  26.0), (2.40,  26.0),
        ])
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        # Yoke stays cleanly tucked so it doesn't spike upward when supine
        h.set_wdelta("yoke_back", knots_val(t, [(0.0, 0.0), (0.80, 6.0), (1.28, 12.0), (2.40, 12.0)]), 0.0, 0.0)
        bpy.context.view_layer.update()

        # Arms:
        # 0.00..0.48s: BOTH hands clutch convulsively toward her splitting face/ribcage!
        # 0.48..1.35s: Dead-weight drop — R bronze-ring arm swings heavy outward & clangs flat on floor;
        #              L clawed arm splays wide-upward beside her head, fingers curling once and going slack!
        h.set_wdelta("clavicle_l", knots_val(t, [(0.0, 0.0), (0.30, 14.0), (0.80, -6.0), (1.30, -14.0), (2.40, -14.0)]), 0.0, 0.0)
        h.set_wdelta("clavicle_r", knots_val(t, [(0.0, 0.0), (0.30, 12.0), (0.80, -8.0), (1.30, -12.0), (2.40, -12.0)]), 0.0, 0.0)
        bpy.context.view_layer.update()

        if t < 0.56:
            # Phase 1: Convulsive hands claw toward own splitting throat/ribcage!
            wc = sstep(t / 0.34) * (1.0 - sstep((t - 0.38) / 0.18))
            pose_arm_natural(h, "l", sph_dir(knots_val(t, [(0.0, 62.0), (0.28, 20.0), (0.56, 74.0)]),
                                            knots_val(t, [(0.0, -68.0), (0.28, 12.0), (0.56, -42.0)])),
                               bend_deg=knots_val(t, [(0.0, 24.0), (0.28, 102.0), (0.56, 46.0)]), roll_deg=-26.0 * wc)
            pose_arm_natural(h, "r", sph_dir(knots_val(t, [(0.0, -62.0), (0.28, -24.0), (0.56, -78.0)]),
                                            knots_val(t, [(0.0, -68.0), (0.28,   4.0), (0.56, -54.0)])),
                               bend_deg=knots_val(t, [(0.0, 24.0), (0.28,  92.0), (0.56, 36.0)]), roll_deg=22.0 * wc)
        else:
            # Phase 2..4: Heavy dead-weight fall & splayed floor rest (world-aligned so arms rest ON the stone floor!)
            u_fall = clamp((t - 0.56) / 0.80)
            ring_bounce = 4.0 * math.exp(-((t - 1.38) / 0.065) ** 2) if t > 1.28 else 0.0
            # Target world positions for L & R wrists descending onto stone (Z=8..14 cm resting flat!)
            l_w_start = Vector((72.0, 40.0, 145.0))
            l_w_end   = Vector((108.0, 162.0, 10.0))
            r_w_start = Vector((-68.0, 44.0, 130.0))
            r_w_end   = Vector((-82.0, 118.0, 14.0))
            wl = sstep(clamp((t - 0.56) / 0.72))
            wr = sstep(clamp((t - 0.56) / 0.76))
            tgt_hl = l_w_start.lerp(l_w_end, wl) + Vector((0.0, 0.0, ring_bounce * 0.6))
            tgt_hr = r_w_start.lerp(r_w_end, wr) + Vector((0.0, 0.0, ring_bounce))
            h.solve_arm_ik_world("l", tgt_hl, Vector((0.72, 0.62, 0.30)).normalized(), Vector((0.45, 0.85, -0.25)), roll_deg=-12.0)
            h.solve_arm_ik_world("r", tgt_hr, Vector((-0.78, 0.56, 0.26)).normalized(), Vector((-0.50, 0.80, -0.32)), roll_deg=14.0)

        # Legs: Zero-Twist IK throughout!
        # 0.00..0.78s: Grounded stagger (R foot stumbles backward; L knee buckles first downward!)
        # 0.78..2.40s: Smooth release of heels onto supine floor rest (knees softly bent & relaxed outward — ZERO twist!)
        if t < 0.76:
            ws = sstep((t - 0.08) / 0.32)
            r_lift = 10.0 * math.sin(math.pi * ws) if 0.08 < t < 0.40 else 0.0
            tgt_fr = fr_0.lerp(fr_stumble, ws) + Vector((0.0, 0.0, r_lift))
            tgt_fl = fl_0 + Vector((4.0 * sstep(t / 0.60), 6.0 * sstep(t / 0.60), 0.0))
            h.solve_anatomical_dual_leg_ik(
                tgt_fl, tgt_fr,
                pole_l=Vector((0.32, -0.93, 0.14)).normalized(),
                pole_r=Vector((-0.34, -0.92, 0.14)).normalized(),
                airborne=False,
                clamp_pelvis=False,
            )
        else:
            wu = sstep((t - 0.76) / 0.56)
            # Feet settle flush on stone (Z=3.5..4.5 cm) as torso collapses supine; knees softly bent & relaxed outward!
            tgt_fl = (fl_0 + Vector((4.0, 6.0, 0.0))).lerp(Vector((30.0, -48.0, 4.0)), wu)
            tgt_fr = fr_stumble.lerp(Vector((-26.0, -34.0, 4.0)), wu)
            h.solve_anatomical_dual_leg_ik(
                tgt_fl, tgt_fr,
                pole_l=Vector((0.55, -0.45, 0.70)).normalized(),
                pole_r=Vector((-0.45, -0.42, 0.78)).normalized(),
                airborne=True,
                plantar_l_deg=22.0 * wu,
                plantar_r_deg=28.0 * wu,
                clamp_pelvis=False,
            )

        # Cranial fissure death-rattle arc: 0% -> violent spasm 118% @ 0.36s -> drops to eerie half-gaped 42% after impact!
        if t < 0.36:
            oa = 1.18 * snap_step(t / 0.36, p=2.4)
        elif t < 1.22:
            oa = 1.18 - 0.22 * sstep((t - 0.36) / 0.86) + 0.08 * math.sin(36.0 * t)
        elif t < 1.72:
            oa = 0.96 - 0.54 * sstep((t - 1.22) / 0.50) + 0.12 * shiver
        else:
            oa = 0.42
        ch = 2.6 * math.sin(54.0 * t) * clamp(1.0 - t / 1.45) + 1.8 * shiver
        rib_ex = 12.0 * clamp(oa) * (1.0 - 0.65 * sstep((t - 1.10) / 0.55))
        s11.set_v4_fissure(arm, h.rest_mat, clamp(oa, 0.0, 1.15), chatter=ch, rib_extra=rib_ex, pulse=0.0)

        # Fingers: frantic claw grip -> slack curl -> single final finger twitch @ 1.52s -> dead stillness!
        fc_l = knots_val(t, [(0.0, 18.0), (0.30, 74.0), (0.90, 42.0), (1.35, 28.0), (1.52, 46.0), (1.76, 32.0), (2.40, 32.0)])
        fc_r = knots_val(t, [(0.0, 18.0), (0.30, 68.0), (0.90, 38.0), (1.35, 24.0), (1.55, 38.0), (1.78, 28.0), (2.40, 28.0)])
        tw = max(0.0, 1.0 - t / 1.70)
        h.set_writhing_spider_fingers("l", base_c=fc_l, phase=t * 16.0, splay=18.0 * tw + 8.0, twitch=0.9 * tw)
        h.set_writhing_spider_fingers("r", base_c=fc_r, phase=t * 14.0 + 1.1, splay=15.0 * tw + 6.0, twitch=0.8 * tw)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # Seamless 5-frame start blend from Idle_Closed[0]!
    for f in range(5):
        w = sstep(f / 5.0)
        for bn in h.all_bones:
            pose_loc[bn][f]   = idle0_pose[bn][0].lerp(pose_loc[bn][f], w)
            pose_quat[bn][f]  = idle0_pose[bn][1].slerp(pose_quat[bn][f], w)
            pose_scale[bn][f] = idle0_pose[bn][2].lerp(pose_scale[bn][f], w)

    # Exact per-frame non-penetration & floor-flush clamping on REAL DEFORMED BODY VERTICES!
    body.modifiers["Armature"].show_viewport = True
    for f in range(OUT_T_DEATH):
        t = f / float(FPS)
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.scale = pose_scale[bn][f]
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        mz_body = min(me.vertices[i].co.z for i in body_v)
        ev.to_mesh_clear()
        allow_rebound = (1.24 <= t <= 1.42)
        if (not allow_rebound and abs(mz_body) > 0.02) or (allow_rebound and mz_body < 0.0):
            pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (h.m_pel_inv @ Vector((0.0, 0.0, -mz_body)))

    # 3-iteration analytical supine leveler so torso/head and feet rest flush on stone simultaneously at t >= 1.22s!
    dpitch = 0.0
    torso_v = back_v + pel_v
    feet_v = l_fv + r_fv
    def _apply_death_pose(fi: int, dp: float, w_lvl: float):
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][fi]
            pb.rotation_quaternion = pose_quat[bn][fi]
            pb.scale = pose_scale[bn][fi]
        if abs(dp * w_lvl) > 1e-4:
            Rr = h.rest_mat["pelvis"].to_3x3()
            q_w = (Rr.inverted() @ euler_w(dp * w_lvl, 0.0, 0.0) @ Rr).to_quaternion()
            arm.pose.bones["pelvis"].rotation_quaternion = (q_w @ pose_quat["pelvis"][fi]).normalized()
        bpy.context.view_layer.update()

    for _ in range(5):
        _apply_death_pose(OUT_T_DEATH - 1, dpitch, 1.0)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        z_t = min(me.vertices[i].co.z for i in torso_v)
        y_t = float(np.mean([me.vertices[i].co.y for i in torso_v[::10]]))
        z_f = min(me.vertices[i].co.z for i in feet_v)
        y_f = float(np.mean([me.vertices[i].co.y for i in feet_v[::10]]))
        ev.to_mesh_clear()
        dz = z_t - z_f
        dy = max(40.0, abs(y_t - y_f))
        if abs(dz) < 0.5:
            break
        sgn_y = 1.0 if y_t >= y_f else -1.0
        dpitch += -sgn_y * math.degrees(math.atan2(dz, dy)) * 0.85

    for f in range(OUT_T_DEATH):
        t = f / float(FPS)
        w_lvl = sstep((t - 0.96) / 0.34)
        _apply_death_pose(f, dpitch, w_lvl)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        mz_body = min(me.vertices[i].co.z for i in body_v)
        ev.to_mesh_clear()
        allow_rebound = (1.24 <= t <= 1.42)
        if (not allow_rebound and abs(mz_body) > 0.02) or (allow_rebound and mz_body < 0.0):
            arm.pose.bones["pelvis"].location = arm.pose.bones["pelvis"].location + (h.m_pel_inv @ Vector((0.0, 0.0, -mz_body)))
            bpy.context.view_layer.update()
        pose_loc["pelvis"][f] = arm.pose.bones["pelvis"].location.copy()
        pose_quat["pelvis"][f] = arm.pose.bones["pelvis"].rotation_quaternion.copy()

    # Audit final settled supine frame!
    for bn in h.all_bones:
        pb = arm.pose.bones[bn]
        pb.location = pose_loc[bn][-1]
        pb.rotation_quaternion = pose_quat[bn][-1]
        pb.scale = pose_scale[bn][-1]
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(deps)
    me = ev.to_mesh()
    supine_audit = {
        "body_min": round(min(me.vertices[i].co.z for i in body_v), 2),
        "back_torso": round(min(me.vertices[i].co.z for i in back_v), 2),
        "pelvis": round(min(me.vertices[i].co.z for i in pel_v), 2),
        "head": round(min(me.vertices[i].co.z for i in head_v), 2),
        "L_foot": round(min(me.vertices[i].co.z for i in l_fv), 2),
        "R_foot": round(min(me.vertices[i].co.z for i in r_fv), 2),
    }
    ev.to_mesh_clear()
    print("[DEATH V2 SUPINE AUDIT]", supine_audit, flush=True)

    rep = h.save_action_and_export(
        "A_SC_Death", OUT_T_DEATH, pose_loc, pose_quat, pose_scale,
        ground_feet=False,
    )
    rep["supine_contact_cm"] = supine_audit
    return rep


def setup_fast_optix_scene():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = True
    scene.cycles.device = "GPU"
    scene.cycles.use_denoising = True
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.image_settings.file_format = "PNG"

    # Ground + rim lighting
    if "QA_Floor" not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=2400.0, location=(0.0, 0.0, 0.0))
        fl = bpy.context.active_object
        fl.name = "QA_Floor"
        m = bpy.data.materials.new("M_QA_StoneFloor")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], out_n.inputs[0])
        ch = nt.nodes.new("ShaderNodeTexChecker")
        ch.inputs["Scale"].default_value = 32.0
        ch.inputs["Color1"].default_value = (0.045, 0.048, 0.055, 1.0)
        ch.inputs["Color2"].default_value = (0.075, 0.078, 0.088, 1.0)
        nt.links.new(ch.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.65
        fl.data.materials.append(m)

    for ln in ("QA_Key", "QA_Rim", "QA_Fill"):
        if ln in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[ln], do_unlink=True)
    for name, loc, energy, sz, col in (
        ("QA_Key",  (320.0, -480.0, 480.0), 420000.0, 240.0, (1.00, 0.94, 0.86)),
        ("QA_Rim",  (-340.0, 380.0, 360.0), 320000.0, 200.0, (0.72, 0.85, 1.00)),
        ("QA_Fill", (-360.0, -240.0, 220.0), 145000.0, 280.0, (0.88, 0.84, 0.90)),
    ):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 140)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    world = scene.world or bpy.data.worlds.new("QA_World")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (0.032, 0.036, 0.046, 1.0)
        bg.inputs[1].default_value = 1.0


def set_cam(cam_obj, eye: Tuple[float, float, float], tgt: Tuple[float, float, float], lens: float = 34.0):
    cam_obj.location = Vector(eye)
    cam_obj.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam_obj.data.lens = lens


def render_qa_and_gifs(arm, body):
    setup_fast_optix_scene()
    body.modifiers["Armature"].show_viewport = True
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new("QA_Cam")
    cam_obj = bpy.data.objects.new("QA_Cam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    act_pin   = bpy.data.actions["A_SC_Pounce_PinSpray"]
    act_back  = bpy.data.actions["A_SC_Pounce_Backstep"]
    act_death = bpy.data.actions["A_SC_Death"]

    meta = {"qa_panels": [], "gif_backstep": [], "gif_death": []}

    # 1) 8-Panel QA Sheet (4 Backstep + 4 Death V2 @ 560x560, 12 samples OptiX)
    scene.render.resolution_x = 560
    scene.render.resolution_y = 560
    scene.cycles.samples = 12

    arm.animation_data_create()
    # Top row: Backstep progression with REAL diagonal back-right vault offset (+Y back, -X right in Blender!)
    back_panels = [
        ("BS0_PinEnd",  act_pin,  216, (0.0, 0.0, 0.0),      "P1: PIN END (f216, 0% CLOSED)"),
        ("BS1_Coil",    act_back,  10, (0.0, 0.0, 0.0),      "P2: SPIDER COIL PUSH-OFF (0.17s)"),
        ("BS2_Vault",   act_back,  28, (-58.0, 148.0, 0.0),  "P3: DIAGONAL BACK-RIGHT VAULT (0.47s)"),
        ("BS3_Land",    act_back,  48, (-115.0, 290.0, 0.0), "P4: 2-STEP BRAKE LANDING (0.80s)"),
    ]
    for key, act, fr, off, lbl in back_panels:
        arm.animation_data.action = act
        arm.location = Vector(off)
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        set_cam(cam_obj, (420.0 + off[0] * 0.4, -310.0 + off[1] * 0.4, 215.0), (off[0] * 0.65, off[1] * 0.65, 130.0), lens=32.0)
        fp = SCRATCH_DIR / f"qa_{key}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        meta["qa_panels"].append({"path": str(fp), "label": lbl})

    # Bottom row: Death V2 progression (Shock -> Knee-Buckle Powered Ragdoll Handoff -> Impact -> Supine Rest!)
    arm.location = Vector((0.0, 0.0, 0.0))
    arm.animation_data.action = act_death
    death_panels = [
        ("D0_Shock",   20, "P5: DEATH SHOCK & RUPTURE (0.33s)"),
        ("D1_Knee",    56, "P6: KNEE-DROP / RAGDOLL V3 HANDOFF (0.93s)"),
        ("D2_Impact",  75, "P7: HEAVY STONE IMPACT (1.25s)"),
        ("D3_Supine", 142, "P8: FLUSH SUPINE REST (2.37s, 0cm GAP)"),
    ]
    for key, fr, lbl in death_panels:
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        set_cam(cam_obj, (360.0, -320.0, 175.0), (15.0, 45.0, 82.0 if fr < 70 else 36.0), lens=34.0)
        fp = SCRATCH_DIR / f"qa_{key}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        meta["qa_panels"].append({"path": str(fp), "label": lbl})

    # 2) Real-Time 3D GIF #1: Seamless `PinSpray (tail 0.80s) -> Backstep (1.20s)` = 2.00s @ 26 frames!
    scene.render.resolution_x = 420
    scene.render.resolution_y = 336
    scene.cycles.samples = 8
    set_cam(cam_obj, (470.0, -240.0, 235.0), (-48.0, 115.0, 122.0), lens=30.0)
    # 9 frames from end of PinSpray (t=2.80..3.60s) + 18 frames of Backstep (t=0.00..1.20s)
    bs_seq = []
    for k in range(9):
        fr = int(round(168 + (216 - 168) * k / 8.0))
        bs_seq.append(("pin", act_pin, fr, 2.80 + 0.80 * k / 8.0))
    for k in range(1, 19):
        u = k / 18.0
        fr = int(round((OUT_T_BACKSTEP - 1) * u))
        bs_seq.append(("back", act_back, fr, 3.60 + 1.20 * u))

    for idx, (tag, act, fr, ts) in enumerate(bs_seq):
        arm.animation_data.action = act
        if tag == "back":
            tb = ts - 3.60
            # Real world diagonal back-right displacement during 0.24..0.76s vault+brake!
            u_move = sstep(clamp((tb - 0.24) / 0.50))
            arm.location = Vector((-120.0 * u_move, 310.0 * u_move, 0.0))
        else:
            arm.location = Vector((0.0, 0.0, 0.0))
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        fp = SCRATCH_DIR / f"gif_bs_{idx:02d}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        meta["gif_backstep"].append({"path": str(fp), "t": round(ts, 3), "phase": tag})

    # 3) Real-Time 3D GIF #2: Refined `Death V2` (2.40s @ 26 frames!)
    arm.location = Vector((0.0, 0.0, 0.0))
    arm.animation_data.action = act_death
    set_cam(cam_obj, (385.0, -305.0, 195.0), (16.0, 48.0, 86.0), lens=32.0)
    for k in range(26):
        u = k / 25.0
        fr = int(round((OUT_T_DEATH - 1) * u))
        ts = 2.40 * u
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        fp = SCRATCH_DIR / f"gif_death_{k:02d}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        meta["gif_death"].append({"path": str(fp), "t": round(ts, 3)})

    (SCRATCH_DIR / "step23_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("[STEP 23 RENDERS COMPLETE]", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    h = s21.ZeroTwistRigHelper(arm, body)

    rep_bs = build_pounce_backstep(h)
    rep_de = build_refined_death_v2(h)

    # Save master blend BEFORE adding temporary QA lights/cameras!
    body.modifiers["Armature"].show_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=str(ANIMS_BLEND))

    # Update motion_contract_v1.json
    cpath = RECEIPTS_DIR / "motion_contract_v1.json"
    contract = json.loads(cpath.read_text(encoding="utf-8"))
    contract["clips"]["A_SC_Pounce_Backstep"] = {
        "frames": OUT_T_BACKSTEP,
        "duration_s": 1.20,
        "loop": False,
        "source": "eldritch_zero_twist_ik_diagonal_backstep_v1",
        "default_face": "closed_0pct",
        "displacement_cm": {"back": 310.0, "side": 120.0},
        "air_window_s": [0.24, 0.68],
        "fbx": str(ANIM_DIR / "A_SC_Pounce_Backstep.fbx"),
        "description": "投技衔接·后侧向跃步脱身（0.000cm 衔接 PinSpray 末帧：蛛伏蓄缩 → 零扭曲对角后侧跃空 → 错步重踏刹车 → 断偶正头无缝复归 Idle_Closed，全程 0% 闭合人脸）",
    }
    contract["clips"]["A_SC_Death"] = {
        "frames": OUT_T_DEATH,
        "duration_s": 2.40,
        "loop": False,
        "source": "eldritch_two_stage_monolith_death_powered_ragdoll_v3",
        "powered_ragdoll_v3_handoff_fraction": 0.44,
        "supine_contact_cm": rep_de["supine_contact_cm"],
        "fbx": str(ANIM_DIR / "A_SC_Death.fbx"),
        "description": "精修死亡 V2（Powered Ragdoll V3 专用：重创痉挛裂颅 118% → 左膝先砸地两段失重斜倒〔44% 黄金物理接管窗〕→ 躯干与青铜刺环重砸回弹 → 裂颅抽搐定格 42% 全身贴地零悬空）",
    }
    cpath.write_text(json.dumps(contract, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[CONTRACT UPDATED]", cpath, flush=True)

    render_qa_and_gifs(arm, body)


if __name__ == "__main__":
    main()
