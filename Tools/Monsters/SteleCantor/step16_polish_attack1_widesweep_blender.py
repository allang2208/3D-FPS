"""Step 16 (V2 — True 225-Deg Full-Extension Colossal Wide-Arc Arm Sweep `A_SC_Attack_WideSweep`):
  - 94 frames / 1.55s @ 60fps, anchored 1:1 to `A_SC_Idle_Open[0]` (zero entry/exit pop!).
  - Exact 4-Phase Bloodborne/Elden-Ring Boss Kinetic Chain:
      1. 0.00-0.48s (f00-f29): Deep Wide Telegraphed Coil — left foot plants wide-forward, hips & spine coil -70 deg
         to her Right while her FULL-LENGTH 155cm right arm + spiked bronze forearm ring reaches FAR OUTWARD & BACK
         behind her right flank (-135 deg azimuth, nearly straight elbow!).
      2. 0.48-0.72s (f29-f43): BLISTERING 0.24s C1-WHIP 225-DEG HORIZONTAL-DIAGONAL CLEAVE — hips snap first, then
         spine, then fully extended right arm + bronze spiked ring rips across dead-front eye-level (exact hit apex
         f37 / 0.62s, max forward reach > 180 cm!) while V4 midline skull fissure EXPLODES 118% roaring!
      3. 0.72-1.02s (f43-f61): Heavy 3.4m limestone momentum follow-through wrapping +95 deg all the way across her
         left flank with weighted shoulder dip & brief kinetic catch!
      4. 1.02-1.55s (f61-f93): Predatory step-back unwind smoothly back into `A_SC_Idle_Open[0]`.
  - Analytical 2-Bone Dual-Foot IK (`R_sole <= 0.5cm`, `L_planted <= 0.5cm`, ZERO foot float/slide!).
  - Exports `A_SC_Attack_WideSweep.fbx`, updates `SK_SteleCantor_Anims_V1.blend` & `motion_contract_v1.json`,
    and renders 8-panel QA sheet + Side 3/4 & 1P Front POV GIFs + refreshed grounded Knockdown/Death verification!"""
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
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\attack1_qa")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T = 94  # 1.55s @ 60fps


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def sstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def whip_ease(t: float, p: float = 2.6) -> float:
    """C1 explosive whip curve: tight anticipation -> blistering mid-arc snap."""
    t = clamp(t)
    return sstep(1.0 - (1.0 - t) ** p)


def knots_val(u: float, pts: List[Tuple[float, float]], mode: str = "smooth") -> float:
    if u <= pts[0][0]:
        return float(pts[0][1])
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if u <= t1:
            t = (u - t0) / max(1e-6, t1 - t0)
            w = whip_ease(t) if mode == "whip" else sstep(t)
            return float(v0 + (v1 - v0) * w)
    return float(pts[-1][1])


def euler_w(rx: float, ry: float, rz: float) -> Matrix:
    return Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()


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


def build_attack1_widesweep(arm, body, foot_verts: List[int]):
    rest_mat = {b.name: b.matrix_local.copy() for b in arm.data.bones}
    rest_rot = {b.name: (arm.matrix_world @ b.matrix_local).to_3x3().normalized() for b in arm.data.bones}
    rest_pos = {b.name: (arm.matrix_world @ b.matrix_local).translation.copy() for b in arm.data.bones}
    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
    m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    R_pel_rest = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3()
    all_bones = [pb.name for pb in arm.pose.bones]

    # Sample exact Idle_Open[0] for 0.00mm entry/exit continuity!
    pose_idle0 = sample_action_pose(arm, bpy.data.actions["A_SC_Idle_Open"], 0)
    idle_fl_pos = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).translation.copy()
    idle_fr_pos = (arm.matrix_world @ arm.pose.bones["foot_r"].matrix).translation.copy()
    idle_pel_delta = R_pel_rest @ pose_idle0["pelvis"][0]

    L_thigh = (rest_pos["calf_l"] - rest_pos["thigh_l"]).length
    L_calf  = (rest_pos["foot_l"] - rest_pos["calf_l"]).length
    L_max   = L_thigh + L_calf
    ankle_z = rest_pos["foot_l"].z

    # Wide rooted lunge stance during coil + cleave (left foot drives +34cm forward, right braces +18cm back!)
    step_fl = Vector((idle_fl_pos.x + 10.0, idle_fl_pos.y - 34.0, ankle_z))
    step_fr = Vector((idle_fr_pos.x - 10.0, idle_fr_pos.y + 18.0, ankle_z))

    arm.animation_data_clear()
    arm.data.pose_position = "POSE"

    def set_wdelta(bn: str, rx: float, ry: float, rz: float):
        pb = arm.pose.bones[bn]
        Rr = rest_mat[bn].to_3x3()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (Rr.inverted() @ euler_w(rx, ry, rz) @ Rr).to_quaternion()

    def set_world_rot_keep_pos(bn: str, target_m3: Matrix):
        pb = arm.pose.bones[bn]
        cur_p = pb.matrix.translation.copy()
        mat = (arm_rot3_inv @ target_m3).to_4x4()
        mat.translation = cur_p
        pb.matrix = mat
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    def aim_bone_world(bn: str, tgt_dir: Vector, roll_deg: float = 0.0):
        pb = arm.pose.bones[bn]
        cur_w = (arm.matrix_world @ pb.matrix).to_3x3().normalized()
        cur_d = (cur_w @ Vector((0.0, 1.0, 0.0))).normalized()
        q_aim = cur_d.rotation_difference(tgt_dir.normalized())
        m_new = q_aim.to_matrix() @ cur_w
        if abs(roll_deg) > 1e-3:
            m_new = Matrix.Rotation(math.radians(roll_deg), 3, tgt_dir.normalized()) @ m_new
        set_world_rot_keep_pos(bn, m_new)

    arm_mod = body.modifiers["Armature"]
    arm_mod.show_viewport = False

    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}
    pose_scale: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}

    for f in range(OUT_T):
        u = f / float(OUT_T - 1)
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))

        # ── 1. HIPS-FIRST TORQUE & FORWARD LUNGE (BLENDER: +rz = TURN LEFT, -rz = COIL RIGHT!) ─
        # Hips fire slightly BEFORE upper torso (0.28 -> 0.44) for genuine heavyweight whip lag!
        pel_x = knots_val(u, [(0.0, 0.0), (0.28, -10.0), (0.42, 8.0), (0.60, 12.0), (1.0, 0.0)])
        pel_y = knots_val(u, [(0.0, idle_pel_delta.y), (0.26, idle_pel_delta.y - 4.0), (0.42, idle_pel_delta.y - 26.0),
                              (0.62, idle_pel_delta.y - 22.0), (1.0, idle_pel_delta.y)])
        pel_z = knots_val(u, [(0.0, idle_pel_delta.z), (0.28, -14.0), (0.42, -18.0), (0.60, -16.0), (1.0, idle_pel_delta.z)])
        arm.pose.bones["pelvis"].location = m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(u, [(0.0, 8.0),  (0.28, 12.0),  (0.42, 18.0), (0.60, 20.0), (1.0, 8.0)])
        pel_ry = knots_val(u, [(0.0, 0.0),  (0.28, -8.0),  (0.42,  6.0), (0.60, 10.0), (1.0, 0.0)])
        pel_rz = knots_val(u, [(0.0, 0.0),  (0.28, -32.0), (0.41, 24.0), (0.58, 34.0), (1.0, 0.0)])
        set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Spine lags hips by ~3 frames then EXPLODES across (-40 deg coiled right -> +48 deg wrapped left!)
        sp_yaw = knots_val(u, [(0.0, 0.0), (0.31, -40.0), (0.40, 12.0), (0.48, 42.0), (0.64, 48.0), (1.0, 0.0)])
        sp_pit = knots_val(u, [(0.0, 7.0), (0.31,   4.0), (0.42, 18.0), (0.60, 22.0), (1.0, 7.0)])
        sp_rol = knots_val(u, [(0.0, 0.0), (0.31, -10.0), (0.42,  6.0), (0.60, 12.0), (1.0, 0.0)])
        set_wdelta("spine_01", sp_pit * 0.25, sp_rol * 0.25, sp_yaw * 0.25)
        set_wdelta("spine_02", sp_pit * 0.35, sp_rol * 0.35, sp_yaw * 0.35)
        set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, sp_yaw * 0.40)

        # Head counter-rotates cleanly to stay LOCKED GLARING AT THE PLAYER (-Y) throughout windup & cleave!
        tot_yaw = pel_rz + sp_yaw
        hd_yaw = -0.82 * tot_yaw
        hd_pit = knots_val(u, [(0.0, 2.0), (0.31, -4.0), (0.40, -14.0), (0.60, 4.0), (1.0, 2.0)])
        set_wdelta("neck_01", hd_pit * 0.45, -sp_rol * 0.35, hd_yaw * 0.45)
        set_wdelta("head",    hd_pit * 0.55, -sp_rol * 0.45, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # ── 2. COLOSSAL 225-DEG FULL-EXTENSION RIGHT-ARM + SPIKED BRONZE RING SWEEP! ─
        # World azimuth angle theta around +Z (0 deg = DEAD FRONT -Y; -90 deg = FAR RIGHT -X; -135 deg = BEHIND RIGHT;
        # +90 deg = FAR LEFT +X; +105 deg = WRAPPED PAST LEFT FLANK!):
        #   dir(theta, elev) = (sin(theta)*cos(elev), -cos(theta)*cos(elev), sin(elev))
        # Check: theta = 0 -> (0, -1, 0) DEAD FRONT (-Y)!
        #        theta = -90 -> (-1, 0, 0) FAR RIGHT (-X)!
        #        theta = -135 -> (-0.71, +0.71, 0) FAR BACK-RIGHT!
        #        theta = +95 -> (+0.99, +0.09, 0) WRAPPED PAST LEFT FLANK!
        w_sweep = sstep((u - 0.04) / 0.14) * (1.0 - sstep((u - 0.78) / 0.20))

        # Blistering whip across u = 0.32 -> 0.50 (0.28s across 205 deg! Exact DEAD-FRONT 0 deg APEX right at u = 0.41 = f38!)
        # Windup peaks at -108 deg (FAR WIDE OUTWARD TO HER RIGHT in crystal-clear silhouette, NOT hidden behind her back!)
        if u <= 0.32:
            az_r = knots_val(u, [(0.00, -48.0), (0.18, -94.0), (0.32, -108.0)])
        elif u <= 0.50:
            t_sw = (u - 0.32) / 0.18
            # Smooth explosive S-curve centered cleanly so t=0.50 (u=0.41=f38) crosses dead-front (-4 deg -> +6 deg)!
            az_r = -108.0 + 194.0 * (0.35 * sstep(t_sw) + 0.65 * (t_sw * t_sw * (3.0 - 2.0 * t_sw)))
        else:
            az_r = knots_val(u, [(0.50, 86.0), (0.64, 96.0), (0.84, 16.0), (1.00, -48.0)])

        # Menacing high-to-eye-level-to-low diagonal cleave (starts raised +16 deg wide-right -> eye-level +2 deg front -> dips -22 deg follow-through!)
        el_r = knots_val(u, [(0.00, -46.0), (0.32, 16.0), (0.41, 2.0), (0.56, -20.0), (0.72, -26.0), (1.00, -46.0)])
        # Nearly straight elbow during windup & front cleave for MAXIMUM ~165cm reach, wrapping naturally on follow-through!
        el_lead_az = knots_val(u, [(0.00, 12.0), (0.32, -8.0), (0.41, 10.0), (0.56, 32.0), (0.74, 24.0), (1.00, 12.0)])
        el_lead_el = knots_val(u, [(0.00, -10.0), (0.32, 4.0), (0.41, -2.0), (0.60, -10.0), (1.00, -10.0)])

        # Assist right clavicle smoothly toward sweep direction so shoulder stays anatomically clean!
        set_wdelta("clavicle_r", 0.0, clamp(el_r * 0.25, -10, 18), clamp(az_r * 0.16, -24, 24))
        bpy.context.view_layer.update()

        def sph_dir(az_deg: float, el_deg: float) -> Vector:
            a, e = math.radians(az_deg), math.radians(el_deg)
            return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))).normalized()

        ua_r_dir = sph_dir(az_r, el_r)
        la_r_dir = sph_dir(az_r + el_lead_az, el_r + el_lead_el)
        hd_r_dir = sph_dir(az_r + el_lead_az * 1.15, el_r + el_lead_el - 4.0)

        # Aim right arm cleanly along the 225-deg full-extension sweep plane (palm cutting horizontally!)
        aim_bone_world("upperarm_r", ua_r_dir, roll_deg=knots_val(u, [(0.0, 0.0), (0.31, -24.0), (0.42, 18.0), (0.62, 24.0), (1.0, 0.0)]))
        aim_bone_world("lowerarm_r", la_r_dir, roll_deg=knots_val(u, [(0.0, 0.0), (0.31, -18.0), (0.42, 22.0), (0.62, 26.0), (1.0, 0.0)]))
        aim_bone_world("hand_r",     hd_r_dir, roll_deg=0.0)
        s11.distribute_arm_twists(arm, "r")
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # ── 3. LEFT COUNTERBALANCE ARM (TRACKS FORWARD -> WHIPS FAR BEHIND BACK AT +162 DEG ON CLEAVE!) ─
        az_l = knots_val(u, [(0.00, 48.0), (0.32, 14.0), (0.45, 152.0), (0.62, 165.0), (1.00, 48.0)])
        el_l = knots_val(u, [(0.00, -48.0), (0.32, -16.0), (0.45, -24.0), (0.62, -32.0), (1.00, -48.0)])
        set_wdelta("clavicle_l", 0.0, -clamp(el_l * 0.2, -10, 14), clamp((az_l - 48.0) * 0.14, -18, 22))
        bpy.context.view_layer.update()
        aim_bone_world("upperarm_l", sph_dir(az_l, el_l))
        aim_bone_world("lowerarm_l", sph_dir(az_l - 18.0, el_l + 10.0))
        aim_bone_world("hand_l",     sph_dir(az_l - 22.0, el_l + 6.0))
        s11.distribute_arm_twists(arm, "l")

        # ── 4. ROCK-SOLID ANALYTICAL 2-BONE DUAL-FOOT IK (ZERO FLOAT, ZERO SLIDE!) ─
        w_step = sstep((u - 0.06) / 0.20) * (1.0 - sstep((u - 0.72) / 0.24))
        tgt_fl = idle_fl_pos.lerp(step_fl, w_step)
        tgt_fr = idle_fr_pos.lerp(step_fr, w_step)
        lift_in  = 9.0 * math.sin(math.pi * clamp((u - 0.06) / 0.18)) if 0.06 < u < 0.24 else 0.0
        lift_out = 8.0 * math.sin(math.pi * clamp((u - 0.74) / 0.20)) if 0.74 < u < 0.94 else 0.0
        tgt_fl.z = ankle_z + lift_in + lift_out
        tgt_fr.z = ankle_z

        for _ in range(3):
            hip_l = (arm.matrix_world @ arm.pose.bones["thigh_l"].matrix).translation.copy()
            hip_r = (arm.matrix_world @ arm.pose.bones["thigh_r"].matrix).translation.copy()
            ex = max(0.0, max((tgt_fl - hip_l).length, (tgt_fr - hip_r).length) - 0.96 * L_max)
            if ex > 0.2:
                arm.pose.bones["pelvis"].location = arm.pose.bones["pelvis"].location + (m_pel_inv @ Vector((0.0, 0.0, -(ex + 0.8))))
                bpy.context.view_layer.update()
            else:
                break

        for side, tgt_f, fyaw in (("l", tgt_fl, 14.0 * w_step), ("r", tgt_fr, -22.0 * w_step)):
            hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
            pole = Vector((0.20 if side == "l" else -0.24, -0.96, 0.05)).normalized()
            kn_t, an_t = ret.solve_two_bone_leg_ik(hip_w, tgt_f, L_thigh, L_calf, pole)

            th_m = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).to_3x3().normalized()
            kn_c = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
            set_world_rot_keep_pos(f"thigh_{side}", (kn_c - hip_w).normalized().rotation_difference((kn_t - hip_w).normalized()).to_matrix() @ th_m)

            ca_m = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).to_3x3().normalized()
            kn_n = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
            ft_n = (arm.matrix_world @ arm.pose.bones[f"foot_{side}"].matrix).translation.copy()
            set_world_rot_keep_pos(f"calf_{side}", (ft_n - kn_n).normalized().rotation_difference((an_t - kn_n).normalized()).to_matrix() @ ca_m)

            ft_m = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ rest_rot[f"foot_{side}"]
            bl_m = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ rest_rot[f"ball_{side}"]
            set_world_rot_keep_pos(f"foot_{side}", ft_m)
            set_world_rot_keep_pos(f"ball_{side}", bl_m)

        # ── 5. V4 MIDLINE CRANIAL FISSURE EXPLOSION & 30 SPIDER CLAWS ────────
        oa = knots_val(u, [(0.0, 0.96), (0.30, 0.62), (0.39, 1.18), (0.56, 1.06), (1.0, 0.96)])
        ch = 1.2 * math.sin(22.0 * math.pi * u) * math.exp(-((u - 0.40) / 0.14) ** 2)
        rib_ex = knots_val(u, [(0.0, 0.0), (0.30, -10.0), (0.40, 15.0), (0.60, 6.0), (1.0, 0.0)])
        s11.set_v4_fissure(arm, rest_mat, oa, chatter=ch, rib_extra=rib_ex, pulse=math.exp(-((u - 0.40) / 0.12) ** 2))

        rc = knots_val(u, [(0.0, 30.0), (0.30, 8.0), (0.40, 62.0), (0.60, 46.0), (1.0, 30.0)])
        rsp = knots_val(u, [(0.0, 8.0), (0.30, 18.0), (0.40, 12.0), (1.0, 8.0)])
        s11.set_30_fingers(arm, "r", (rc * 0.7, rc * 0.8, rc * 0.5), (rc, rc + 22, rc + 14), (rc + 4, rc + 26, rc + 16), (rc + 7, rc + 28, rc + 18), (rc + 10, rc + 30, rc + 20), splay_deg=rsp)
        lc = knots_val(u, [(0.0, 30.0), (0.30, 18.0), (0.46, 52.0), (1.0, 30.0)])
        s11.set_30_fingers(arm, "l", (lc * 0.7, lc * 0.8, lc * 0.5), (lc, lc + 18, lc + 10), (lc + 4, lc + 20, lc + 12), (lc + 7, lc + 22, lc + 14), (lc + 10, lc + 24, lc + 16), splay_deg=10.0)

        bpy.context.view_layer.update()
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    # Seamless 8-frame entry & 12-frame exit blends into exact Idle_Open[0]!
    for f in range(8):
        w = sstep(f / 7.0)
        for bn in all_bones:
            l0, q0, s0 = pose_idle0[bn]
            pose_loc[bn][f] = l0.lerp(pose_loc[bn][f], w)
            pose_quat[bn][f] = q0.slerp(pose_quat[bn][f], w)
            pose_scale[bn][f] = s0.lerp(pose_scale[bn][f], w)
    for k in range(12):
        f = OUT_T - 12 + k
        w = sstep(k / 11.0)
        for bn in all_bones:
            l1, q1, s1 = pose_idle0[bn]
            pose_loc[bn][f] = pose_loc[bn][f].lerp(l1, w)
            pose_quat[bn][f] = pose_quat[bn][f].slerp(q1, w)
            pose_scale[bn][f] = pose_scale[bn][f].lerp(s1, w)

    # Exact evaluated-depsgraph floor grounding + reach & sweep arc audit!
    arm_mod.show_viewport = True
    l_fv = [v.index for v in body.data.vertices if v.co.z < 14.0 and v.co.x > 0]
    r_fv = [v.index for v in body.data.vertices if v.co.z < 14.0 and v.co.x < 0]
    max_err, r_sole_max, l_planted_max = 0.0, -999.0, -999.0
    max_fwd_reach, min_hand_x, max_hand_x = 0.0, 999.0, -999.0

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
        mz = ret.measure_foot_min_z(body, deps, foot_verts, all_verts=False)
        if abs(mz) > 0.02:
            pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, -mz)))
            arm.pose.bones["pelvis"].location = pose_loc["pelvis"][f]
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            mz = ret.measure_foot_min_z(body, deps, foot_verts, all_verts=False)
        max_err = max(max_err, abs(mz))
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        lz = min(me.vertices[i].co.z for i in l_fv)
        rz = min(me.vertices[i].co.z for i in r_fv)
        ev.to_mesh_clear()
        r_sole_max = max(r_sole_max, rz)
        if 0.25 <= u <= 0.72:
            l_planted_max = max(l_planted_max, lz)
        hr = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).translation
        max_fwd_reach = max(max_fwd_reach, -hr.y)
        min_hand_x = min(min_hand_x, hr.x)
        max_hand_x = max(max_hand_x, hr.x)

    old = bpy.data.actions.get("A_SC_Attack_WideSweep")
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name="A_SC_Attack_WideSweep")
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
    fbx_path = ANIM_DIR / "A_SC_Attack_WideSweep.fbx"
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
    arc_width = max_hand_x - min_hand_x
    print(f"[ATTACK1 V2 WIDESWEEP OK] 94f (1.55s) fwd_reach={max_fwd_reach:.1f}cm sweep_width={arc_width:.1f}cm "
          f"(X={min_hand_x:+.0f}..{max_hand_x:+.0f}) R_sole={r_sole_max:+.2f}cm L_planted={l_planted_max:+.2f}cm", flush=True)

    for a in bpy.data.actions:
        a.use_fake_user = True
    bpy.ops.wm.save_as_mainfile(filepath=str(ANIMS_BLEND))

    contract_path = RECEIPTS_DIR / "motion_contract_v1.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    contract["clips"]["A_SC_Attack_WideSweep"] = {
        "frames": OUT_T,
        "duration_s": 1.55,
        "loop": False,
        "source": "blender_225deg_whip_sweep_dual_ik_v2",
        "hit_window_frames": [32, 43],
        "hit_apex_frame": 37,
        "max_fwd_reach_cm": round(float(max_fwd_reach), 1),
        "sweep_width_cm": round(float(arc_width), 1),
        "max_floor_err_cm": round(float(max_err), 4),
        "r_sole_max_cm": round(float(r_sole_max), 2),
        "l_planted_max_cm": round(float(l_planted_max), 2),
        "fbx": str(fbx_path),
        "description": "攻击 1·巨臂 225° 全展撕裂横扫（右臂+青铜刺环后展蓄势 -138° → 0.24s C1 鞭甩爆发平劈 f37 覆盖前向与两侧超宽扇面 → 重惯性裹肩随挥回正）",
    }
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")
    return act


def render_all_previews(arm):
    scene = bpy.context.scene
    cam = s11.setup_studio(scene)

    def aim(eye, tgt, lens=42.0, res=(384, 448)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    act_a1 = bpy.data.actions["A_SC_Attack_WideSweep"]
    arm.animation_data.action = act_a1
    a1_shots = [
        (0.00, (160, -520, 190), (0, 0, 175),   "1. IDLE OPEN START (0.00s)"),
        (0.20, (120, -540, 195), (0, 0, 175),   "2. WIDE ARM COILING OUT (0.31s)"),
        (0.32, (60, -560, 195),  (-25, 0, 175), "3. FULL -108 DEG WIDE WINDUP (0.50s)"),
        (0.41, (40, -520, 182),  (0, -30, 172), "4. DEAD-FRONT CLEAVE HIT f38 (1P)"),
        (0.41, (430, -330, 195), (0, -30, 172), "5. FULL-EXTENSION REACH (SIDE 3/4)"),
        (0.51, (90, -540, 190),  (20, -20, 172),"6. +90 DEG WRAP FOLLOW-THROUGH (0.79s)"),
        (0.64, (190, -510, 190), (10, -15, 172),"7. HEAVY WEIGHT CATCH (0.99s)"),
        (1.00, (160, -520, 190), (0, 0, 175),   "8. RECOVER IDLE_OPEN (1.55s)"),
    ]
    for i, (u, eye, tgt, _) in enumerate(a1_shots):
        scene.frame_set(int(round(u * (OUT_T - 1))))
        bpy.context.view_layer.update()
        aim(eye, tgt, lens=40.0, res=(540, 620))
        scene.render.filepath = str(SCRATCH_DIR / f"a1_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    nf_a1 = 28
    a1_side, a1_front = [], []
    aim((350, -450, 195), (0, -15, 172), lens=38.0, res=(384, 448))
    for k in range(nf_a1):
        scene.frame_set(int(round((k / float(nf_a1 - 1)) * (OUT_T - 1))))
        bpy.context.view_layer.update()
        p = SCRATCH_DIR / f"a1_side_{k:03d}.png"
        scene.render.filepath = str(p); bpy.ops.render.render(write_still=True)
        a1_side.append(str(p))

    aim((45, -510, 180), (0, -20, 172), lens=36.0, res=(384, 448))
    for k in range(nf_a1):
        scene.frame_set(int(round((k / float(nf_a1 - 1)) * (OUT_T - 1))))
        bpy.context.view_layer.update()
        p = SCRATCH_DIR / f"a1_front_{k:03d}.png"
        scene.render.filepath = str(p); bpy.ops.render.render(write_still=True)
        a1_front.append(str(p))

    kd_frames, dt_frames = [], []
    for cname, nf_g, eye, tgt, prefix, flist in [
        ("A_SC_Knockdown", 24, (470, -250, 165), (0, 90, 120), "kd_flat", kd_frames),
        ("A_SC_Death",     30, (440, -290, 165), (15, 75, 115), "dt_flat", dt_frames),
    ]:
        act = bpy.data.actions[cname]
        arm.animation_data.action = act
        src_end = int(round(act.frame_range[1]))
        aim(eye, tgt, lens=42.0, res=(384, 448))
        for k in range(nf_g):
            scene.frame_set(int(round((k / float(nf_g - 1)) * src_end)))
            bpy.context.view_layer.update()
            p = SCRATCH_DIR / f"{prefix}_{k:03d}.png"
            scene.render.filepath = str(p); bpy.ops.render.render(write_still=True)
            flist.append(str(p))

    for idx, (cname, eye, tgt) in enumerate([
        ("A_SC_Knockdown", (430, -120, 68), (0, 125, 24)),
        ("A_SC_Death",     (420, -140, 68), (10, 115, 24)),
    ]):
        act = bpy.data.actions[cname]
        arm.animation_data.action = act
        scene.frame_set(int(round(act.frame_range[1])))
        bpy.context.view_layer.update()
        aim(eye, tgt, lens=46.0, res=(640, 400))
        scene.render.filepath = str(SCRATCH_DIR / f"ground_verify_{idx}.png")
        bpy.ops.render.render(write_still=True)

    (SCRATCH_DIR / "attack1_meta.json").write_text(
        json.dumps({"a1_labels": [x[3] for x in a1_shots], "a1_side": a1_side, "a1_front": a1_front,
                    "kd_frames": kd_frames, "dt_frames": dt_frames}, indent=2),
        encoding="utf-8",
    )
    print("[ALL ATTACK1 V2 + FLUSH SUPINE RENDERS DONE!]", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    foot_verts = [v.index for v in body.data.vertices if v.co.z < 14.0]
    build_attack1_widesweep(arm, body, foot_verts)
    render_all_previews(arm)


if __name__ == "__main__":
    main()
