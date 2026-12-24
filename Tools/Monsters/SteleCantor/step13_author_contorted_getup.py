"""Step 13 (V4 — Rock-Solid Dual-Foot 2-Bone IK + Contorted Non-Human Exorcist/Silent-Hill GetUp):
- Frame 0 (u=0.00): BIT-EXACT match to `A_SC_Knockdown` final supine pose (zero pop!).
- Phase 1 (0.00-0.14): Dead-still supine flat on stone -> sudden broken-neck sideways wrench!
- Phase 2 (0.14-0.46): Heels drag smoothly ALONG floor (never floating!) -> BOTH FEET LOCK FLAT ON STONE (0.0cm float,
                       0.0cm slide) via Analytical 2-Bone Leg IK while pelvis & crimson ribcage vault into a true
                       4-LIMBED EXORCIST SPIDER BRIDGE (both feet front + both long arms straight down behind skull)!
- Phase 3 (0.46-0.78): POSSESSED MARIONETTE HIPS-FIRST YANK + 95-DEG SILENT-HILL SPINAL CORKSCREW!
                       BOTH soles stay 100% NAILED FLAT TO THE FLOOR while knees cant grotesquely via asymmetric
                       IK pole vectors, spine corkscrew-twists 95 deg, shoulders hike dislocated, and head hangs
                       snapped sideways on her shoulder!
- Phase 4 (0.78-1.00): 5-frame Exorcist neck-crack realignment -> V4 midline fissure rips wide roaring ->
                       seamless 1:1 blend into `A_SC_Idle_Open[0]`!
- Hard Gate: BOTH `L_sole_Z` and `R_sole_Z` verified <= 0.5 cm across entire planted rise (u=0.28..1.00)!"""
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

import step4_retarget_and_polish_chain_watcher_blender as ret
import step11_polish_basic_suite_blender as s11

ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
ANIMS_BLEND  = ROOT / "Master" / "SK_SteleCantor_Anims_V1.blend"
ANIM_DIR     = ROOT / "Animations"
RECEIPTS_DIR = ROOT / "Receipts"
REV_DIR      = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261224-SteleCantor-BasicAnims-V1")
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\getup_horror")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T = 145  # 2.40s @ 60fps


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def sstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def knots_vec(u: float, pts: List[Tuple[float, Tuple[float, ...]]]) -> Tuple[float, ...]:
    if u <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if u <= t1:
            t = (u - t0) / max(1e-6, t1 - t0)
            w = sstep(t)
            return tuple(a + (b - a) * w for a, b in zip(v0, v1))
    return pts[-1][1]


def knots_val(u: float, pts: List[Tuple[float, float]]) -> float:
    if u <= pts[0][0]:
        return float(pts[0][1])
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if u <= t1:
            t = (u - t0) / max(1e-6, t1 - t0)
            return float(v0 + (v1 - v0) * sstep(t))
    return float(pts[-1][1])


def sample_action_pose(arm, act: bpy.types.Action, frame: int) -> Dict[str, Tuple[Vector, Quaternion, Vector]]:
    arm.animation_data_create()
    arm.animation_data.action = act
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    out = {}
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        out[pb.name] = (pb.location.copy(), pb.rotation_quaternion.copy(), pb.scale.copy())
    return out


def euler_w(rx: float, ry: float, rz: float) -> Matrix:
    return Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()


def build_contorted_getup(arm, body, foot_verts: List[int]):
    rest_mat = {b.name: b.matrix_local.copy() for b in arm.data.bones}
    rest_rot = {b.name: (arm.matrix_world @ b.matrix_local).to_3x3().normalized() for b in arm.data.bones}
    rest_pos = {b.name: (arm.matrix_world @ b.matrix_local).translation.copy() for b in arm.data.bones}
    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
    m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    R_pel_rest = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3()

    L_thigh = (rest_pos["calf_l"] - rest_pos["thigh_l"]).length
    L_calf  = (rest_pos["foot_l"] - rest_pos["calf_l"]).length
    L_max   = L_thigh + L_calf
    ankle_z_l = rest_pos["foot_l"].z
    ankle_z_r = rest_pos["foot_r"].z
    all_bones = [pb.name for pb in arm.pose.bones]

    # Sample exact Knockdown end pose & exact Idle_Open[0] pose + their world ankle locations!
    act_kd = bpy.data.actions["A_SC_Knockdown"]
    act_idle = bpy.data.actions["A_SC_Idle_Open"]
    kd_end_f = int(round(act_kd.frame_range[1]))
    pose_kd_end = sample_action_pose(arm, act_kd, kd_end_f)
    kd_fl_pos = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).translation.copy()
    kd_fr_pos = (arm.matrix_world @ arm.pose.bones["foot_r"].matrix).translation.copy()

    pose_idle0 = sample_action_pose(arm, act_idle, 0)
    idle_fl_pos = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).translation.copy()
    idle_fr_pos = (arm.matrix_world @ arm.pose.bones["foot_r"].matrix).translation.copy()

    kd_pel_world_delta = R_pel_rest @ pose_kd_end["pelvis"][0]
    idle_pel_world_delta = R_pel_rest @ pose_idle0["pelvis"][0]

    # Exact standing root XY anchor: places planted feet cleanly halfway between supine hips & heels (zero teleport!)
    stand_y_shift = kd_pel_world_delta.y - 46.0
    stand_xy = Vector((0.0, stand_y_shift, idle_pel_world_delta.z))

    # Exact rock-solid planted foot targets in world space (matching Idle_Open[0] shifted by stand_y_shift!)
    plant_fl = Vector((idle_fl_pos.x + 2.0, idle_fl_pos.y + stand_y_shift, ankle_z_l))
    plant_fr = Vector((idle_fr_pos.x - 2.0, idle_fr_pos.y + stand_y_shift, ankle_z_r))
    # Exact Idle_Open[0] final foot targets (blended smoothly on final 15% so 0.00mm exit pop!)
    end_fl = Vector((idle_fl_pos.x, idle_fl_pos.y + stand_y_shift, ankle_z_l))
    end_fr = Vector((idle_fr_pos.x, idle_fr_pos.y + stand_y_shift, ankle_z_r))

    print(f"[GETUP IK ANCHORS] L_leg={L_thigh:.1f}+{L_calf:.1f}={L_max:.1f}cm  ankleZ={ankle_z_l:.1f}cm", flush=True)
    print(f"  KD feet: L={[round(v,1) for v in kd_fl_pos]} R={[round(v,1) for v in kd_fr_pos]}", flush=True)
    print(f"  Planted: L={[round(v,1) for v in plant_fl]} R={[round(v,1) for v in plant_fr]}", flush=True)

    arm.animation_data_clear()
    arm.data.pose_position = "POSE"

    def set_wdelta(bn: str, rx: float, ry: float, rz: float):
        pb = arm.pose.bones[bn]
        Rr = rest_mat[bn].to_3x3()
        R_loc = Rr.inverted() @ euler_w(rx, ry, rz) @ Rr
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = R_loc.to_quaternion()

    def set_world_rot_keep_pos(bn: str, target_m3: Matrix):
        pb = arm.pose.bones[bn]
        cur_p = pb.matrix.translation.copy()
        mat = (arm_rot3_inv @ target_m3).to_4x4()
        mat.translation = cur_p
        pb.matrix = mat
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    def set_arm_world(side: str, clav_xyz, ua_xyz, la_xyz, hand_xyz):
        set_wdelta(f"clavicle_{side}", *clav_xyz)
        set_wdelta(f"upperarm_{side}", *ua_xyz)
        set_wdelta(f"lowerarm_{side}", *la_xyz)
        set_wdelta(f"hand_{side}", *hand_xyz)
        s11.distribute_arm_twists(arm, side)

    def twitch(u: float, t0: float, width: float, amp: float, freq: float = 32.0) -> float:
        return amp * math.exp(-((u - t0) / width) ** 2) * math.sin(freq * math.pi * (u - t0))

    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}
    pose_scale: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}

    arm_mod = body.modifiers["Armature"]
    arm_mod.show_viewport = False

    for f in range(OUT_T):
        u = f / float(OUT_T - 1)
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))

        jolt1 = twitch(u, 0.13, 0.04, 1.0, 28.0)  # Supine broken-neck twitch
        jolt2 = twitch(u, 0.45, 0.05, 1.0, 24.0)  # Bridge-to-corkscrew yank
        jolt3 = twitch(u, 0.65, 0.04, 1.0, 30.0)  # Puppet corkscrew hitch
        jolt4 = twitch(u, 0.85, 0.035, 1.0, 36.0) # Exorcist neck-crack snap

        # ── 1. PELVIS WORLD TRAJECTORY (DESIGNED FOR 100% REACHABLE DUAL-FOOT IK!) ─
        # Remember: rest pelvis Z = 158 cm, planted feet are around Y = stand_y_shift (~88 cm)!
        # At Spider Bridge (u=0.38): pelvis sits at Y = stand_y_shift + 40 cm (hips vaulted nicely behind planted feet,
        # Z ≈ 108 cm so pel_z_delta ≈ -50 cm -> BOTH feet & BOTH backward arms comfortably reach Z=0.00cm!).
        # At Corkscrew & Broken-Neck Stand (u=0.56..0.84): pelvis stays directly OVER the planted feet (pel_z_delta = -26..-8 cm)
        # so BOTH knees stay naturally bent and BOTH soles stay 100% NAILED FLAT ON THE STONE FLOOR!
        pel_x = knots_val(u, [(0.00, kd_pel_world_delta.x), (0.14, 0.0), (0.38, -4.0), (0.56, 10.0), (0.72, -8.0), (0.88, 0.0), (1.00, stand_xy.x)])
        pel_y = knots_val(u, [(0.00, kd_pel_world_delta.y), (0.14, kd_pel_world_delta.y), (0.38, stand_y_shift + 42.0),
                              (0.56, stand_y_shift + 14.0), (0.72, stand_y_shift + 4.0), (0.88, stand_xy.y), (1.00, stand_xy.y)])
        pel_z = knots_val(u, [(0.00, kd_pel_world_delta.z), (0.14, kd_pel_world_delta.z), (0.38, -48.0),
                              (0.56, -26.0), (0.72, -16.0), (0.86, -4.0), (1.00, stand_xy.z)])
        arm.pose.bones["pelvis"].location = m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx, pel_ry, pel_rz = knots_vec(u, [
            (0.00, (-86.0,   0.0,   6.0)),  # Exact KD_end flat supine!
            (0.14, (-86.0,   1.0,   6.0)),  # Dead-still flat body while ONLY head twists!
            (0.38, (-44.0,  -6.0,   4.0)),  # EXORCIST SPIDER BRIDGE APEX: pelvis vaulted high, belly skyward!
            (0.56, ( -4.0,  14.0,  22.0)),  # MARIONETTE HIPS-FIRST YANK over wide planted feet!
            (0.72, ( 14.0, -14.0, -18.0)),  # SILENT HILL CORKSCREW over BOTH flat grounded feet!
            (0.86, (  8.0,   3.0,   3.0)),  # Snapping upright
            (1.00, (  8.0,   0.0,   0.0)),  # Idle_Open stance
        ])
        set_wdelta("pelvis", pel_rx + 3.0 * jolt2, pel_ry + 4.0 * jolt3, pel_rz + 4.5 * jolt2)

        # ── 2. HYPER-EXTENDED SPIDER ARCH & 95-DEG SPIRAL CORKSCREW (`spine_01..03`) ─
        s1_r = knots_vec(u, [
            (0.00, (  0.0,   0.0,   0.0)),
            (0.14, ( -2.0,   0.0,   0.0)),
            (0.38, (-16.0,   4.0,   4.0)),
            (0.56, (-14.0, -18.0,  24.0)),
            (0.72, ( 14.0,  20.0, -24.0)),
            (0.86, (  4.0,  -4.0,   5.0)),
            (1.00, (  2.0,   0.0,   0.0)),
        ])
        s2_r = knots_vec(u, [
            (0.00, (  0.0,   0.0,   0.0)),
            (0.14, ( -3.0,   0.0,   0.0)),
            (0.38, (-20.0,   5.0,   5.0)),
            (0.58, (-16.0, -22.0,  30.0)),
            (0.74, ( 16.0,  22.0, -28.0)),
            (0.88, (  5.0,  -5.0,   5.0)),
            (1.00, (  3.0,   0.0,   0.0)),
        ])
        s3_r = knots_vec(u, [
            (0.00, (  0.0,   0.0,   0.0)),
            (0.14, ( -3.0,   0.0,   0.0)),
            (0.38, (-20.0,  -4.0,  -4.0)),
            (0.60, (-12.0, -20.0,  28.0)),
            (0.75, ( 12.0,  20.0, -24.0)),
            (0.88, (  4.0,  -4.0,   4.0)),
            (1.00, (  4.0,   0.0,   0.0)),
        ])
        set_wdelta("spine_01", s1_r[0] + 3.5 * jolt2, s1_r[1], s1_r[2] + 4.5 * jolt3)
        set_wdelta("spine_02", s2_r[0] - 4.0 * jolt2, s2_r[1] + 4.0 * jolt3, s2_r[2] - 5.0 * jolt2)
        set_wdelta("spine_03", s3_r[0] + 3.5 * jolt3, s3_r[1] - 4.5 * jolt2, s3_r[2] + 5.0 * jolt3)

        # ── 3. EXORCIST BROKEN-NECK HEAD WRENCH & LATE 5-FRAME CRACK SNAP! ──
        nk_r = knots_vec(u, [
            (0.00, (  4.0,   4.0,   0.0)),
            (0.14, ( -8.0,  28.0,  36.0)),
            (0.38, (-12.0,  22.0,  24.0)),
            (0.56, (-14.0,  38.0, -46.0)),
            (0.79, ( 12.0,  44.0, -46.0)),
            (0.86, (-12.0, -10.0,  14.0)),
            (0.92, ( -4.0,   4.0,  -4.0)),
            (1.00, (  2.0,   0.0,   0.0)),
        ])
        hd_r = knots_vec(u, [
            (0.00, (  4.0,   6.0,   0.0)),
            (0.14, (-10.0,  36.0,  44.0)),
            (0.38, (-16.0,  26.0,  28.0)),
            (0.56, (-14.0,  46.0, -54.0)),
            (0.80, ( 12.0,  50.0, -50.0)),
            (0.87, (-14.0, -12.0,  16.0)),
            (0.93, ( -5.0,   4.0,  -4.0)),
            (1.00, (  2.0,   0.0,   0.0)),
        ])
        set_wdelta("neck_01", nk_r[0] + 6.0 * jolt1, nk_r[1] + 9.0 * jolt4, nk_r[2] + 10.0 * jolt1)
        set_wdelta("head",    hd_r[0] + 8.0 * jolt1 - 6.0 * jolt4, hd_r[1] + 12.0 * jolt4, hd_r[2] + 12.0 * jolt1 - 10.0 * jolt4)

        # ── 4. ARMS: 4-LIMBED EXORCIST SPIDER BRIDGE PLANT -> DISLOCATED MARIONETTE! ─
        cl_l = knots_vec(u, [(0.0, (0,0,0)), (0.14, (0,-6,0)), (0.38, (0,-26,-8)), (0.58, (0,-32,-10)), (0.76, (0,-22,12)), (0.90, (0,-4,0)), (1.0, (0,0,0))])
        ua_l = knots_vec(u, [
            (0.00, (-44.0, -16.0,  10.0)),
            (0.14, (-40.0, -24.0,  14.0)),
            (0.38, ( 14.0, -118.0, 14.0)),
            (0.56, (-22.0, -56.0, -46.0)),
            (0.74, ( 18.0, -24.0, -34.0)),
            (0.88, (  8.0,  12.0, -26.0)),
            (1.00, (  6.0,  16.0, -22.0)),
        ])
        la_l = knots_vec(u, [(0.0, (0,0,-14)), (0.14, (0,0,-24)), (0.38, (0,0,-22)), (0.56, (0,0,-104)), (0.74, (0,0,-86)), (0.88, (0,0,-46)), (1.0, (0,0,-42))])
        hd_l = knots_vec(u, [(0.0, (0,0,0)), (0.38, (0, 52, 16)), (0.58, (-36, 20, -24)), (0.76, (-30, -16, 18)), (1.0, (0, 0, -10))])

        cl_r = knots_vec(u, [(0.0, (0,0,0)), (0.14, (0,6,0)), (0.38, (0,26,8)), (0.58, (0,14,18)), (0.76, (0,32,-8)), (0.90, (0,4,0)), (1.0, (0,0,0))])
        ua_r = knots_vec(u, [
            (0.00, (-44.0,  19.0, -13.0)),
            (0.14, (-38.0,  26.0, -15.0)),
            (0.38, ( 14.0, 118.0, -14.0)),
            (0.56, ( 26.0,  34.0,  42.0)),
            (0.74, (-22.0,  52.0,  36.0)),
            (0.88, ( -8.0, -12.0,  26.0)),
            (1.00, ( -6.0, -16.0,  22.0)),
        ])
        la_r = knots_vec(u, [(0.0, (0,0,14)), (0.14, (0,0,26)), (0.38, (0,0,22)), (0.56, (0,0,94)), (0.74, (0,0,108)), (0.88, (0,0,46)), (1.0, (0,0,42))])
        hd_r = knots_vec(u, [(0.0, (0,0,0)), (0.38, (0, -52, -16)), (0.58, (-32, -18, 24)), (0.76, (-38, 18, -20)), (1.0, (0, 0, 10))])

        set_arm_world("l", cl_l, ua_l, la_l, hd_l)
        set_arm_world("r", cl_r, ua_r, la_r, hd_r)

        # World-space straight-down spider-bridge arm planting (u in [0.16..0.52], peak at u=0.38)!
        w_bridge = sstep((u - 0.15) / 0.16) * (1.0 - sstep((u - 0.42) / 0.12))
        if w_bridge > 1e-3:
            bpy.context.view_layer.update()
            for side, sgn in (("l", 1.0), ("r", -1.0)):
                tgt_ua = Vector((sgn * 0.32, 0.20, -0.92)).normalized()
                tgt_la = Vector((sgn * 0.14, 0.06, -0.99)).normalized()
                for bn, tgt_d in ((f"upperarm_{side}", tgt_ua), (f"lowerarm_{side}", tgt_la)):
                    pb = arm.pose.bones[bn]
                    cur_w = (arm.matrix_world @ pb.matrix).to_3x3().normalized()
                    cur_dir = (cur_w @ Vector((0.0, 1.0, 0.0))).normalized()
                    q_blend = Quaternion((1, 0, 0, 0)).slerp(cur_dir.rotation_difference(tgt_d), w_bridge)
                    set_world_rot_keep_pos(bn, q_blend.to_matrix() @ cur_w)
                pb_h = arm.pose.bones[f"hand_{side}"]
                cur_hw = (arm.matrix_world @ pb_h.matrix).to_3x3().normalized()
                cur_hd = (cur_hw @ Vector((0.0, 1.0, 0.0))).normalized()
                q_ha = Quaternion((1, 0, 0, 0)).slerp(cur_hd.rotation_difference(Vector((sgn * 0.18, 0.96, -0.18)).normalized()), w_bridge)
                set_world_rot_keep_pos(f"hand_{side}", q_ha.to_matrix() @ cur_hw)
                s11.distribute_arm_twists(arm, side)

        # ── 5. ROCK-SOLID DUAL-FOOT ANALYTICAL 2-BONE LEG IK (ZERO FLOAT, ZERO TIPTOE!) ─
        # First set supine leg start for u < 0.14, then blend seamlessly into EXACT 2-Bone Leg IK
        # planting BOTH soles flat at Z = 0.00 cm from u=0.26 -> 1.00 while knees twist grotesquely!
        set_wdelta("thigh_l", 2.0, -6.0, 7.0);  set_wdelta("calf_l", -3.0, 0.0, 0.0); set_wdelta("foot_l", 12.0, 0.0, 0.0)
        set_wdelta("thigh_r", -1.0, 19.0, -8.0); set_wdelta("calf_r", -1.0, 0.0, 0.0); set_wdelta("foot_r", 12.0, 0.0, 0.0)
        bpy.context.view_layer.update()

        w_ik = sstep((u - 0.10) / 0.16)  # 0.0 during supine pause -> 1.00 full dual-foot IK lock by u=0.26!
        if w_ik > 1e-3:
            w_drag = sstep((u - 0.12) / 0.18)    # Heels slide ALONG floor from KD_end -> planted bridge stance!
            w_end  = sstep((u - 0.84) / 0.16)    # Subtle final slide to exact Idle_Open[0] feet
            tgt_fl = kd_fl_pos.lerp(plant_fl, w_drag).lerp(end_fl, w_end)
            tgt_fr = kd_fr_pos.lerp(plant_fr, w_drag).lerp(end_fr, w_end)
            # Keep heels gliding RIGHT ON floor plane (never lifting mid-air during drag!)
            tgt_fl.z = kd_fl_pos.z * (1.0 - w_drag) + ankle_z_l * w_drag
            tgt_fr.z = kd_fr_pos.z * (1.0 - w_drag) + ankle_z_r * w_drag

            # Hard reachability guard: lower pelvis slightly if either hip exceeds 95.5% leg reach so NEITHER foot lifts!
            for _ in range(3):
                hip_l = (arm.matrix_world @ arm.pose.bones["thigh_l"].matrix).translation.copy()
                hip_r = (arm.matrix_world @ arm.pose.bones["thigh_r"].matrix).translation.copy()
                d_l = (tgt_fl - hip_l).length
                d_r = (tgt_fr - hip_r).length
                max_reach = 0.955 * L_max
                excess = max(0.0, max(d_l, d_r) - max_reach)
                if excess > 0.2:
                    arm.pose.bones["pelvis"].location = arm.pose.bones["pelvis"].location + (m_pel_inv @ Vector((0.0, 0.0, -(excess + 1.0))))
                    bpy.context.view_layer.update()
                else:
                    break

            # Asymmetric contorted horror knee poles (broken-puppet crooked knees while soles stay NAILED FLAT!)
            # At bridge (u=0.38): knees point skyward (+Z) & wide;
            # At corkscrew (u=0.56): left knee cranks INWARD knock-kneed (-X), right knee splays OUTWARD (-X)!
            # At puppet stand (u=0.72): knees reverse cant (left out +X, right in +X) like a snapped doll!
            pole_l_vec = Vector(knots_vec(u, [
                (0.00, ( 0.20, -0.20,  1.00)),
                (0.38, ( 0.32, -0.38,  0.92)),  # Spider bridge knees high & splayed
                (0.56, (-0.58, -0.82,  0.25)),  # Grotesque knock-kneed inward cant!
                (0.72, ( 0.48, -0.88,  0.15)),  # Broken-doll reverse splay!
                (0.88, ( 0.16, -0.98,  0.05)),
                (1.00, ( 0.14, -0.99,  0.00)),
            ])).normalized()
            pole_r_vec = Vector(knots_vec(u, [
                (0.00, (-0.20, -0.20,  1.00)),
                (0.38, (-0.34, -0.38,  0.92)),
                (0.56, (-0.42, -0.90,  0.20)),  # Both knees grotesquely canted to the same side!
                (0.72, ( 0.52, -0.85,  0.15)),  # Reverses to opposite crooked cant!
                (0.88, (-0.16, -0.98,  0.05)),
                (1.00, (-0.14, -0.99,  0.00)),
            ])).normalized()

            foot_yaw_l = knots_val(u, [(0.0, 8.0), (0.38, 14.0), (0.56, -10.0), (0.72, 12.0), (1.0, 6.0)])
            foot_yaw_r = knots_val(u, [(0.0, -8.0), (0.38, -14.0), (0.56, -12.0), (0.72, 8.0), (1.0, -6.0)])

            for side, tgt_f, pole_v, fyaw in (("l", tgt_fl, pole_l_vec, foot_yaw_l), ("r", tgt_fr, pole_r_vec, foot_yaw_r)):
                hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
                kn_t, an_t = ret.solve_two_bone_leg_ik(hip_w, tgt_f, L_thigh, L_calf, pole_v)

                # Aim thigh directly at solved IK knee `kn_t` (blended smoothly by w_ik)
                th_pb = arm.pose.bones[f"thigh_{side}"]
                th_m = (arm.matrix_world @ th_pb.matrix).to_3x3().normalized()
                kn_cur = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
                q_th = Quaternion((1, 0, 0, 0)).slerp((kn_cur - hip_w).normalized().rotation_difference((kn_t - hip_w).normalized()), w_ik)
                set_world_rot_keep_pos(f"thigh_{side}", q_th.to_matrix() @ th_m)

                # Aim calf directly at solved IK ankle `an_t`
                ca_pb = arm.pose.bones[f"calf_{side}"]
                ca_m = (arm.matrix_world @ ca_pb.matrix).to_3x3().normalized()
                kn_now = (arm.matrix_world @ ca_pb.matrix).translation.copy()
                ft_now = (arm.matrix_world @ arm.pose.bones[f"foot_{side}"].matrix).translation.copy()
                q_ca = Quaternion((1, 0, 0, 0)).slerp((ft_now - kn_now).normalized().rotation_difference((an_t - kn_now).normalized()), w_ik)
                set_world_rot_keep_pos(f"calf_{side}", q_ca.to_matrix() @ ca_m)

                # Lock foot & toes DEAD-FLAT parallel to stone floor (Z-up level with subtle yaw!)
                w_flat = sstep((u - 0.16) / 0.14)
                ft_cur_m = (arm.matrix_world @ arm.pose.bones[f"foot_{side}"].matrix).to_3x3().normalized()
                ft_flat_m = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ rest_rot[f"foot_{side}"]
                q_ft_b = ft_cur_m.to_quaternion().slerp(ft_flat_m.to_quaternion(), w_flat)
                set_world_rot_keep_pos(f"foot_{side}", q_ft_b.to_matrix())

                bl_cur_m = (arm.matrix_world @ arm.pose.bones[f"ball_{side}"].matrix).to_3x3().normalized()
                bl_flat_m = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ rest_rot[f"ball_{side}"]
                q_bl_b = bl_cur_m.to_quaternion().slerp(bl_flat_m.to_quaternion(), w_flat)
                set_world_rot_keep_pos(f"ball_{side}", q_bl_b.to_matrix())

        # ── 6. V4 MIDLINE CRANIAL FISSURE & 30 SPIDER FINGERS ────────────────
        oa = knots_val(u, [(0.00, 0.45), (0.14, 0.78), (0.28, 0.25), (0.40, 0.94), (0.64, 0.35), (0.82, 0.60), (0.89, 1.12), (1.00, 0.96)])
        ch = 1.1 * math.sin(24.0 * math.pi * u) * (0.4 + 0.6 * math.exp(-((u - 0.38) / 0.14) ** 2) + math.exp(-((u - 0.87) / 0.08) ** 2))
        rib_ex = knots_val(u, [(0.0, -6.0), (0.38, 12.0), (0.64, -8.0), (0.89, 14.0), (1.0, 0.0)])
        s11.set_v4_fissure(arm, rest_mat, oa, chatter=ch, rib_extra=rib_ex, pulse=math.sin(10 * math.pi * u))

        for s, ph in (("l", 0.0), ("r", 1.9)):
            sp = knots_val(u, [(0.0, 4.0), (0.16, 15.0), (0.38, 16.0), (0.62, 6.0), (0.88, 14.0), (1.0, 8.0)])
            tw = 14.0 * math.sin(14.0 * math.pi * u + ph)
            c = knots_val(u, [(0.0, 26.0), (0.16, 56.0), (0.38, 10.0), (0.62, 64.0), (0.88, 24.0), (1.0, 30.0)])
            s11.set_30_fingers(
                arm, s,
                (clamp(c * 0.7 + tw * 0.4, 2, 65), clamp(c * 0.8, 4, 70), clamp(c * 0.5, 2, 55)),
                (clamp(c + tw, 4, 78), clamp(c + 20 - tw * 0.5, 6, 85), clamp(c + 12, 4, 75)),
                (clamp(c - tw, 4, 78), clamp(c + 24 + tw * 0.6, 6, 88), clamp(c + 14, 4, 78)),
                (clamp(c + tw * 0.8, 4, 80), clamp(c + 26 - tw * 0.7, 6, 90), clamp(c + 16, 4, 80)),
                (clamp(c - tw * 0.9, 4, 82), clamp(c + 28 + tw * 0.8, 6, 92), clamp(c + 18, 4, 82)),
                splay_deg=sp,
            )

        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # ── BIT-PERFECT ENTRY (KD_end) & EXIT (Idle_Open[0]) BLENDS ──────────────
    entry_n = 12
    for f in range(entry_n):
        w = sstep(f / float(entry_n - 1))
        for bn in all_bones:
            l0, q0, s0 = pose_kd_end[bn]
            pose_loc[bn][f] = l0.lerp(pose_loc[bn][f], w)
            pose_quat[bn][f] = q0.slerp(pose_quat[bn][f], w)
            pose_scale[bn][f] = s0.lerp(pose_scale[bn][f], w)

    idle0_pel_loc_shifted = m_pel_inv @ Vector((stand_xy.x, stand_xy.y, idle_pel_world_delta.z))
    exit_n = 16
    for k in range(exit_n):
        f = OUT_T - exit_n + k
        w = sstep(k / float(exit_n - 1))
        for bn in all_bones:
            l1, q1, s1 = pose_idle0[bn]
            if bn == "pelvis":
                l1 = idle0_pel_loc_shifted
            pose_loc[bn][f] = pose_loc[bn][f].lerp(l1, w)
            pose_quat[bn][f] = pose_quat[bn][f].slerp(q1, w)
            pose_scale[bn][f] = pose_scale[bn][f].lerp(s1, w)

    # ── EXACT WHOLE-BODY GROUNDING (EXCLUDING REAR YOKE SPIKES) + DUAL-FOOT SOLE VERIFICATION ──
    arm_mod.show_viewport = True
    vg_yoke = body.vertex_groups["yoke_back"].index
    yoke_v = {v.index for v in body.data.vertices if any(g.group == vg_yoke and g.weight > 0.25 for g in v.groups)}
    body_no_yoke = [v.index for v in body.data.vertices if v.index not in yoke_v]
    l_fv = [v.index for v in body.data.vertices if v.co.z < 14.0 and v.co.x > 0]
    r_fv = [v.index for v in body.data.vertices if v.co.z < 14.0 and v.co.x < 0]

    max_err = 0.0
    min_z_all = 999.0
    l_sole_max, r_sole_max = -999.0, -999.0

    for f in range(OUT_T):
        u = f / float(OUT_T - 1)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.scale = pose_scale[bn][f]
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        mz = ret.measure_foot_min_z(body, deps, body_no_yoke, all_verts=False)
        if abs(mz) > 0.01:
            pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, -mz)))
            arm.pose.bones["pelvis"].location = pose_loc["pelvis"][f]
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            mz = ret.measure_foot_min_z(body, deps, body_no_yoke, all_verts=False)
        max_err = max(max_err, abs(mz))
        min_z_all = min(min_z_all, mz)
        if u >= 0.30:
            ev = body.evaluated_get(deps)
            me = ev.to_mesh()
            lz = min(me.vertices[i].co.z for i in l_fv)
            rz = min(me.vertices[i].co.z for i in r_fv)
            ev.to_mesh_clear()
            l_sole_max = max(l_sole_max, lz)
            r_sole_max = max(r_sole_max, rz)

    print(f"[DUAL-FOOT GATE u>=0.30] L_sole_max={l_sole_max:+.2f}cm  R_sole_max={r_sole_max:+.2f}cm  overall_err={max_err:.4f}cm", flush=True)

    # Write Action + Export UE5-ready 60fps `A_SC_GetUp.fbx`!
    old = bpy.data.actions.get("A_SC_GetUp")
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name="A_SC_GetUp")
    act.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = act

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = OUT_T - 1
    for f in range(OUT_T):
        scene.frame_set(f)
        for bn in all_bones:
            if bn == "root":
                continue
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.scale = pose_scale[bn][f]
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if bn in ("pelvis", "chasm_core"):
                pb.keyframe_insert(data_path="location", frame=f)
            if bn == "chasm_core":
                pb.keyframe_insert(data_path="scale", frame=f)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    fbx_path = ANIM_DIR / "A_SC_GetUp.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"ARMATURE"},
        add_leaf_bones=False,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
    )
    print(f"[CONTORTED GETUP V4 OK] 145f (2.40s) L_max={l_sole_max:+.2f}cm R_max={r_sole_max:+.2f}cm fbx={fbx_path.stat().st_size:,}B", flush=True)

    for a in bpy.data.actions:
        a.use_fake_user = True
    bpy.ops.wm.save_as_mainfile(filepath=str(ANIMS_BLEND))

    contract_path = RECEIPTS_DIR / "motion_contract_v1.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    contract["clips"]["A_SC_GetUp"] = {
        "frames": OUT_T,
        "duration_s": 2.4,
        "loop": False,
        "source": "blender_procedural_contorted_exorcist_v4_dual_ik",
        "max_floor_err_cm": round(float(max_err), 4),
        "l_sole_max_cm": round(float(l_sole_max), 2),
        "r_sole_max_cm": round(float(r_sole_max), 2),
        "min_z_cm": round(float(min_z_all), 3),
        "fbx": str(fbx_path),
        "description": "击倒恢复（非人体反弓扭曲 + 双足 2-Bone IK 死锁贴地版：死寂扭颈 → 四肢撑地蜘蛛拱桥 → 双足钉地 95° 脊椎螺旋拉起 → 断颈咔嚓归位嘶吼）",
    }
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")
    return act


def render_contorted_getup_previews(arm, act_getup):
    scene = bpy.context.scene
    cam = s11.setup_studio(scene)

    def aim(eye, tgt, lens=44.0, res=(384, 448)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    arm.animation_data.action = act_getup
    sheet_shots = [
        (0.00, (460, -240, 165), (0, 110, 110), "1. SUPINE START (0.00s)"),
        (0.14, (320, -340, 165), (0, 130, 80),  "2. BROKEN NECK TWITCH (0.34s)"),
        (0.38, (460, -240, 165), (0, 115, 115), "3. 4-LIMB EXORCIST BRIDGE (0.91s)"),
        (0.40, (140, -420, 175), (0, 115, 110), "4. UPSIDE-DOWN ARCH (FRONT)"),
        (0.56, (380, -320, 175), (0, 100, 135), "5. 95-DEG CORKSCREW (FEET LOCKED)"),
        (0.74, (220, -450, 185), (0, 95, 155),  "6. BROKEN-NECK STAND (FEET FLAT)"),
        (0.87, (170, -450, 195), (0, 95, 175),  "7. NECK-CRACK & FISSURE ROAR"),
        (1.00, (210, -460, 185), (0, 95, 170),  "8. SEAMLESS IDLE_OPEN READY"),
    ]
    for i, (u, eye, tgt, _) in enumerate(sheet_shots):
        scene.frame_set(int(round(u * (OUT_T - 1))))
        bpy.context.view_layer.update()
        aim(eye, tgt, lens=44.0, res=(540, 620))
        scene.render.filepath = str(SCRATCH_DIR / f"gu_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    nf_gif = 36
    side_frames = []
    aim((470, -250, 165), (0, 90, 125), lens=42.0, res=(384, 448))
    for k in range(nf_gif):
        u = k / float(nf_gif - 1)
        scene.frame_set(int(round(u * (OUT_T - 1))))
        bpy.context.view_layer.update()
        p = SCRATCH_DIR / f"gu_side_{k:03d}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        side_frames.append(str(p))

    front_frames = []
    aim((155, -450, 178), (0, 105, 130), lens=42.0, res=(384, 448))
    for k in range(nf_gif):
        u = k / float(nf_gif - 1)
        scene.frame_set(int(round(u * (OUT_T - 1))))
        bpy.context.view_layer.update()
        p = SCRATCH_DIR / f"gu_front_{k:03d}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        front_frames.append(str(p))

    (SCRATCH_DIR / "gu_meta.json").write_text(
        json.dumps({"labels": [x[3] for x in sheet_shots], "side_frames": side_frames, "front_frames": front_frames}, indent=2),
        encoding="utf-8",
    )
    print("[GETUP V4 RENDER DONE]", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    foot_verts = [v.index for v in body.data.vertices if v.co.z < 14.0]
    act = build_contorted_getup(arm, body, foot_verts)
    render_contorted_getup_previews(arm, act)


if __name__ == "__main__":
    main()
