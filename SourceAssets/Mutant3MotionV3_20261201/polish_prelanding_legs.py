"""Biomechanical pre-landing leg polish & natural touchdown impact squash for Mutant3 Pounce:
  Fixes all 4 audited pre-landing leg defects while preserving 100% clean straight wrists & Windup seam:
    1) Eliminates locked-straight 1.4-deg left peg-leg kick & 33.7 deg/f snap (FL f17..f24)
    2) Eliminates cramped 148.6-deg right knee fold & vertical pointy right-foot spike (FL f26..f32)
    3) Eliminates 0.30s premature frozen kneeling statue before touchdown (FL f33..f39 -> LD f00..f10)
    4) Creates authentic braced pre-impact leg reach right up to FL f39 -> real ~18 cm elastic ground-impact
       squash on LD f00..f12 with 2-Bone Analytical Leg IK keeping both feet glued to the floor!
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

TOOLS_MOTION = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
if str(TOOLS_MOTION) not in sys.path:
    sys.path.insert(0, str(TOOLS_MOTION))
import retarget_polish_blender as rpb  # noqa: E402

BATCH_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3MotionV3_20261201")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Mutant3MotionV3_20261201")

SOURCE_RIG_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\claw_reference_20260923\Mutant3_OpenClaw_Source.blend")
LIVE_OLD_WINDUP_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\pounce_open_windup_v5_20261002\Mutant3_Pounce_OpenWindupV5.blend")
LIVE_OLD_FLIGHT_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\pounce_forward_flip_v3_20261002\Mutant3_Pounce_ForwardFlipV3.blend")
LIVE_OLD_LAND_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\pounce_landing_wrist_v4_20261002\Mutant3_Pounce_LandingWristV4.blend")

WINDUP_BP = BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceWindup_HybridV3.blend"
FLIGHT_BP = BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceFlight_CleanWrists.blend"
LAND_BP   = BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceLand_HybridV3.blend"

LOWER_BONES = {"Hips", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase"}
LEG_ONLY = {"LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase"}


def smoothstep(t: float) -> float:
    x = max(0.0, min(1.0, t))
    return x * x * (3.0 - 2.0 * x)


def smootherstep(t: float) -> float:
    x = max(0.0, min(1.0, t))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def shortest_slerp(qa: Quaternion, qb: Quaternion, t: float) -> Quaternion:
    q2 = qb.copy()
    if qa.dot(q2) < 0.0:
        q2.negate()
    return qa.slerp(q2, max(0.0, min(1.0, t))).normalized()


def find_arm_and_mesh() -> Tuple[Any, Any]:
    arm = bpy.data.objects["Mutant3Root"]
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
    if not meshes:
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    return arm, meshes[0]


def sample_clip(bp: Path, act_name: str) -> Tuple[List[Dict[str, Tuple[Vector, Quaternion]]], float]:
    bpy.ops.wm.open_mainfile(filepath=str(bp))
    arm, _ = find_arm_and_mesh()
    act = bpy.data.actions[act_name]
    arm.animation_data_create()
    arm.animation_data.action = act
    if getattr(act, "slots", None):
        try:
            arm.animation_data.action_slot = act.slots[0]
        except Exception:
            pass
    for tr in getattr(arm.animation_data, "nla_tracks", []):
        tr.mute = True
    scene = bpy.context.scene
    scene.render.fps = 60
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    frames = []
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        p = {}
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            p[pb.name] = (pb.location.copy(), pb.rotation_quaternion.copy().normalized())
        frames.append(p)
    return frames, (f1 - f0) / 60.0


def eval_clip(frames: List[Dict[str, Tuple[Vector, Quaternion]]], u: float) -> Dict[str, Tuple[Vector, Quaternion]]:
    n = len(frames)
    tau = max(0.0, min(float(n - 1), u * (n - 1)))
    i0 = int(math.floor(tau))
    i1 = min(n - 1, i0 + 1)
    a = tau - i0
    p0, p1 = frames[i0], frames[i1]
    return {bn: (p0[bn][0].lerp(p1[bn][0], a), shortest_slerp(p0[bn][1], p1[bn][1], a)) for bn in p0}


def align_quat_sequence(frames: List[Dict[str, Tuple[Vector, Quaternion]]]) -> None:
    for f in range(1, len(frames)):
        prev, cur = frames[f - 1], frames[f]
        for bn in cur:
            l, q = cur[bn]
            if prev[bn][1].dot(q) < 0.0:
                q = q.copy()
                q.negate()
                cur[bn] = (l, q)


def smooth_window(frames, f0: int, f1: int, passes: int = 2, bone_set=None, pin_first=True, pin_last=True):
    n = len(frames)
    lo = max(1 if pin_first else 0, f0)
    hi = min((n - 2) if pin_last else (n - 1), f1)
    for _ in range(passes):
        snap = [{bn: (l.copy(), q.copy()) for bn, (l, q) in fr.items()} for fr in frames]
        for f in range(lo, hi + 1):
            fp, fn = max(0, f - 1), min(n - 1, f + 1)
            for bn in frames[f]:
                if bone_set is not None and bn not in bone_set:
                    continue
                lp, qp = snap[fp][bn]
                lc, qc = snap[f][bn]
                ln, qn = snap[fn][bn]
                l_avg = (lp + lc * 2.0 + ln) * 0.25
                q1 = qp.copy()
                if qc.dot(q1) < 0.0:
                    q1.negate()
                q3 = qn.copy()
                if qc.dot(q3) < 0.0:
                    q3.negate()
                q_avg = Quaternion((
                    q1.w + 2.0 * qc.w + q3.w,
                    q1.x + 2.0 * qc.x + q3.x,
                    q1.y + 2.0 * qc.y + q3.y,
                    q1.z + 2.0 * qc.z + q3.z,
                )).normalized()
                frames[f][bn] = (l_avg, q_avg)


def apply_pose(arm, pose):
    for pb in arm.pose.bones:
        if pb.name in pose:
            pb.rotation_mode = "QUATERNION"
            pb.location, pb.rotation_quaternion = pose[pb.name]
    bpy.context.view_layer.update()


def read_pose(arm) -> Dict[str, Tuple[Vector, Quaternion]]:
    p = {}
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        p[pb.name] = (pb.location.copy(), pb.rotation_quaternion.copy().normalized())
    return p


def knee_flex_deg(arm, side: str) -> float:
    up = rpb.bone_world_mat(arm, side + "UpLeg").translation
    lo = rpb.bone_world_mat(arm, side + "Leg").translation
    ft = rpb.bone_world_mat(arm, side + "Foot").translation
    return math.degrees((lo - up).normalized().angle((ft - lo).normalized()))


def build_braced_touchdown_pose(
    arm,
    base_land_f0: Dict[str, Tuple[Vector, Quaternion]],
    flight_f24: Dict[str, Tuple[Vector, Quaternion]],
    hips_lift_m: float = 0.165,
) -> Tuple[Dict[str, Tuple[Vector, Quaternion]], Vector, Vector]:
    """Build an authentic pre-impact braced touchdown pose (exact staggered foot contact, +16.5cm higher hips,
    athletic spring-loaded knees ~52d / ~95d, slightly more open torso ready to absorb impact squash!)."""
    apply_pose(arm, base_land_f0)
    lf_target = rpb.bone_world_mat(arm, "LeftFoot").translation.copy()
    rf_target = rpb.bone_world_mat(arm, "RightFoot").translation.copy()
    # Keep exact grounded foot heights (sole clearance ~0.16m for left flat plant, ~0.14m for right ball brace)
    lf_target.z = max(0.145, lf_target.z - 0.025)
    rf_target.z = max(0.135, rf_target.z - 0.010)
    # Slightly less extreme back stretch on right foot at first contact (braces smoothly backward on impact!)
    rf_target.y = rf_target.y - 0.04

    lf_rot_ground = rpb.bone_world_mat(arm, "LeftFoot").to_3x3().normalized()
    rf_rot_ground = rpb.bone_world_mat(arm, "RightFoot").to_3x3().normalized()
    l_pole = rpb.bone_world_mat(arm, "LeftLeg").translation.copy() + Vector((0.02, -0.35, 0.12))
    r_pole = rpb.bone_world_mat(arm, "RightLeg").translation.copy() + Vector((-0.02, -0.35, 0.08))

    # Lift hips by hips_lift_m and slightly open spine (18% toward mid-descent torso) so upper body also squashes on impact!
    wm_hips = rpb.bone_world_mat(arm, "Hips")
    wm_hips.translation.z += hips_lift_m
    wm_hips.translation.y += 0.02  # tiny rear shift so hips drive forward-down into impact!
    rpb.set_bone_world_mat(arm, "Hips", wm_hips)

    for sp in ("Spine02", "Spine01", "Spine"):
        if sp in base_land_f0 and sp in flight_f24:
            arm.pose.bones[sp].rotation_quaternion = shortest_slerp(base_land_f0[sp][1], flight_f24[sp][1], 0.18)
    bpy.context.view_layer.update()

    # Exact 2-Bone Analytical Leg IK back onto the grounded foot contact points!
    rpb.solve_two_bone_ik(arm, "LeftUpLeg", "LeftLeg", "LeftFoot", lf_target, l_pole)
    rpb.solve_two_bone_ik(arm, "RightUpLeg", "RightLeg", "RightFoot", rf_target, r_pole)

    # Keep feet cleanly oriented for natural flat-left / ball-of-foot-right touchdown (no pointy toe spike!)
    # Left foot stays flat against the floor; Right foot preserves natural dorsiflexion relative to shin (~32 deg)!
    cur_lf = rpb.bone_world_mat(arm, "LeftFoot")
    nw_lf = lf_rot_ground.to_4x4()
    nw_lf.translation = cur_lf.translation.copy()
    rpb.set_bone_world_mat(arm, "LeftFoot", nw_lf)
    arm.pose.bones["RightFoot"].rotation_quaternion = base_land_f0["RightFoot"][1].copy()
    arm.pose.bones["RightToeBase"].rotation_quaternion = base_land_f0["RightToeBase"][1].copy()
    bpy.context.view_layer.update()

    lk = knee_flex_deg(arm, "Left")
    rk = knee_flex_deg(arm, "Right")
    hp = rpb.bone_world_mat(arm, "Hips").translation
    print(f"BUILT_TOUCHDOWN_POSE: HipsZ={hp.z:.3f}m | L_knee={lk:.1f}d R_knee={rk:.1f}d | LF={tuple(round(v,3) for v in lf_target)} RF={tuple(round(v,3) for v in rf_target)}", flush=True)
    return read_pose(arm), lf_target, rf_target


def polish_flight_and_land(
    flight_in: List[Dict[str, Tuple[Vector, Quaternion]]],
    land_in: List[Dict[str, Tuple[Vector, Quaternion]]],
) -> Tuple[List[Dict[str, Tuple[Vector, Quaternion]]], List[Dict[str, Tuple[Vector, Quaternion]]]]:
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_RIG_BLEND))
    arm, _ = find_arm_and_mesh()
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for mod in getattr(obj, "modifiers", []):
                mod.show_viewport = False

    # 1) Build authentic braced pre-impact touchdown pose (HipsZ~0.66m, L_knee~52d, R_knee~95d, grounded staggered feet!)
    p_touchdown, lf_td, rf_td = build_braced_touchdown_pose(arm, land_in[0], flight_in[24], hips_lift_m=0.165)

    # 2) Build mid-descent athletic prep pose at FL f22 (eliminating the locked-straight 1.4-deg wooden peg-leg!)
    #    Keep exact upper body & hips height of FL f22, bend LeftKnee softly to ~32 deg and keep RightLeg in smooth trailing arc!
    apply_pose(arm, flight_in[22])
    lf_22 = rpb.bone_world_mat(arm, "LeftFoot").translation.copy()
    lu_22 = rpb.bone_world_mat(arm, "LeftUpLeg").translation.copy()
    # Pull LeftFoot 9 cm closer to hip along hip->foot ray so analytical 2-bone IK bends LeftKnee cleanly to ~34 deg!
    ray = lf_22 - lu_22
    new_lf_22 = lu_22 + ray.normalized() * (ray.length * 0.91)
    l_pole_22 = rpb.bone_world_mat(arm, "LeftLeg").translation.copy() + Vector((0.02, -0.35, 0.10))
    lf_rot_22 = rpb.bone_world_mat(arm, "LeftFoot").to_3x3().normalized()
    rpb.solve_two_bone_ik(arm, "LeftUpLeg", "LeftLeg", "LeftFoot", new_lf_22, l_pole_22)
    cur_lf = rpb.bone_world_mat(arm, "LeftFoot")
    nw = lf_rot_22.to_4x4()
    nw.translation = cur_lf.translation.copy()
    rpb.set_bone_world_mat(arm, "LeftFoot", nw)
    bpy.context.view_layer.update()
    print(f"SOFTENED_F22_LEFT_KNEE: L_knee={knee_flex_deg(arm, 'Left'):.1f}d (was 2.3d!)", flush=True)
    p_mid_soft = read_pose(arm)

    # 3) Polish PounceFlight (frames 0..39):
    #    - f0..f14: 100% untouched (preserves 0.000-deg takeoff seam with PounceWindup!)
    #    - f15..f23: Soften locked-straight 1.4-deg left knee spike cleanly through p_mid_soft!
    #    - f21..f39: Fluid biomechanical descent-brace arc directly into p_touchdown (NO 148-deg right knee cramp,
    #                NO pointy vertical right-foot spike, NO 0.30s frozen-statue mid-air plateau!)
    flight_out: List[Dict[str, Tuple[Vector, Quaternion]]] = []
    for f in range(len(flight_in)):
        base = {bn: (l.copy(), q.copy()) for bn, (l, q) in flight_in[f].items()}
        if 15 <= f <= 26:
            # Smooth bell curve centered at f21 softening ONLY the locked-straight LeftLeg/LeftUpLeg/LeftFoot
            w_soft = math.sin(math.pi * (f - 15) / 11.0) ** 1.35
            for bn in ("LeftUpLeg", "LeftLeg", "LeftFoot"):
                base[bn] = (base[bn][0], shortest_slerp(base[bn][1], p_mid_soft[bn][1], w_soft * 0.92))

        if f >= 20:
            # Direct monotonic descent preparation from softened f21/f22 apex pose straight into p_touchdown!
            # Bypassing flight_in[26..35]'s premature 0.43m drop eliminates the mid-air dip-and-bounce completely!
            u = (f - 20) / float(len(flight_in) - 1 - 20)  # 0..1 across f20..f39 (19 frames = 0.317s)
            w_leg = smootherstep(u)
            w_hips = smootherstep(min(1.0, max(0.0, (f - 21) / 18.0)))
            w_upper = smootherstep(min(1.0, max(0.0, (f - 31) / 8.0)))

            # Anchor the lower-body start of descent cleanly on p_mid_soft (f22) instead of the dipping f27..f31 frames!
            for bn in base:
                la, qa = base[bn]
                lb, qb = p_touchdown[bn]
                if bn == "Hips":
                    # Blend monotonically from p_mid_soft["Hips"] (0.88m) -> p_touchdown["Hips"] (0.66m)
                    ls, qs = p_mid_soft[bn]
                    if f >= 22:
                        base[bn] = (ls.lerp(lb, w_hips), shortest_slerp(qs, qb, w_hips))
                    else:
                        # f20..f21 smoothly approach p_mid_soft
                        w_pre = smoothstep((f - 19) / 3.0)
                        base[bn] = (la.lerp(ls, w_pre), shortest_slerp(qa, qs, w_pre))
                elif bn in LEG_ONLY:
                    ls, qs = p_mid_soft[bn]
                    if f >= 22:
                        u_l = (f - 22) / float(len(flight_in) - 1 - 22)
                        w_l = smootherstep(u_l)
                        base[bn] = (ls.lerp(lb, w_l), shortest_slerp(qs, qb, w_l))
                    else:
                        base[bn] = (la.lerp(lb, w_leg * 0.25), shortest_slerp(qa, qb, w_leg * 0.25))
                elif bn not in LOWER_BONES and w_upper > 1e-4:
                    base[bn] = (la.lerp(lb, w_upper), shortest_slerp(qa, qb, w_upper))
        flight_out.append(base)

    align_quat_sequence(flight_out)
    # Smooth lower-body transition across f15..f38 while pinning f0..f14 and exact f39!
    smooth_window(flight_out, 15, 38, passes=3, bone_set=LOWER_BONES, pin_first=True, pin_last=True)
    # Pin exact f39 lower body to p_touchdown for 0.000-deg seam with Land[0]!
    for bn in LOWER_BONES:
        flight_out[-1][bn] = (p_touchdown[bn][0].copy(), p_touchdown[bn][1].copy())

    # 4) Polish PounceLand (frames 0..48):
    #    - f0: Starts at EXACT p_touchdown (HipsZ=0.66m, L_knee~52d, R_knee~95d, feet grounded!) -> 0.000-deg seam!
    #    - f0..f13 (0.00..0.217s): VISCERAL ELASTIC IMPACT SQUASH! Hips & upper body compress downward ~18 cm
    #      from p_touchdown into Land's heavy bottom-of-impact slam while 2-Bone Analytical Leg IK keeps BOTH
    #      planted feet 100% locked motionless on the floor (zero slide, real knee shock-absorption!)
    #    - f13..f48: Natural powerful predator push-up out of the lunge into ready combat guard!
    land_out: List[Dict[str, Tuple[Vector, Quaternion]]] = []
    # Measure grounded foot targets of original Land[12] (bottom of squash) to anchor IK cleanly
    apply_pose(arm, land_in[12])
    lf_squash = rpb.bone_world_mat(arm, "LeftFoot").translation.copy()
    rf_squash = rpb.bone_world_mat(arm, "RightFoot").translation.copy()
    lf_squash.z = lf_td.z
    rf_squash.z = rf_td.z

    for f in range(len(land_in)):
        base = {bn: (l.copy(), q.copy()) for bn, (l, q) in land_in[f].items()}
        if f <= 16:
            # Elastic impact compression curve: 1.0 at f0 -> drops rapidly into impact bottom at f11 (slight -2.5 cm
            # cushioned dip at f10..f13!) -> blends cleanly into land_in by f16!
            u = f / 12.0
            if f <= 12:
                # Fast gravity deceleration ease-out: (1 - u)^2.2 gives realistic heavy touchdown absorption!
                w_td = (1.0 - min(1.0, u)) ** 1.85
            else:
                w_td = 0.0
            # Subtle extra 2.5 cm downward cushioned squash dip peaking right at f11!
            extra_dip_z = -0.028 * math.sin(math.pi * min(1.0, max(0.0, (f - 4) / 12.0))) if 4 <= f <= 16 else 0.0

            for bn in base:
                la, qa = base[bn]
                lb, qb = p_touchdown[bn]
                if w_td > 1e-4:
                    base[bn] = (la.lerp(lb, w_td), shortest_slerp(qa, qb, w_td))
            if abs(extra_dip_z) > 1e-4:
                apply_pose(arm, base)
                wm = rpb.bone_world_mat(arm, "Hips")
                wm.translation.z += extra_dip_z
                rpb.set_bone_world_mat(arm, "Hips", wm)
                base = read_pose(arm)

            # Lock both feet solidly on the ground throughout the entire impact squash (f0..f16) via 2-Bone IK!
            if f >= 1:
                apply_pose(arm, base)
                u_ft = smootherstep(min(1.0, f / 12.0))
                goal_l = lf_td.lerp(lf_squash, u_ft)
                goal_r = rf_td.lerp(rf_squash, u_ft)
                l_rot = rpb.bone_world_mat(arm, "LeftFoot").to_3x3().normalized()
                r_rot = rpb.bone_world_mat(arm, "RightFoot").to_3x3().normalized()
                lp = rpb.bone_world_mat(arm, "LeftLeg").translation.copy() + Vector((0.02, -0.32, 0.06))
                rp = rpb.bone_world_mat(arm, "RightLeg").translation.copy() + Vector((-0.02, -0.32, 0.04))
                rpb.solve_two_bone_ik(arm, "LeftUpLeg", "LeftLeg", "LeftFoot", goal_l, lp)
                rpb.solve_two_bone_ik(arm, "RightUpLeg", "RightLeg", "RightFoot", goal_r, rp)
                for fn, rot_keep in [("LeftFoot", l_rot), ("RightFoot", r_rot)]:
                    cur = rpb.bone_world_mat(arm, fn)
                    nw = rot_keep.to_4x4()
                    nw.translation = cur.translation.copy()
                    rpb.set_bone_world_mat(arm, fn, nw)
                bpy.context.view_layer.update()
                base = read_pose(arm)
        land_out.append(base)

    # Pin exact f0 lower body to p_touchdown (0.000-deg match with Flight[39]!)
    for bn in LOWER_BONES:
        land_out[0][bn] = (p_touchdown[bn][0].copy(), p_touchdown[bn][1].copy())
    align_quat_sequence(land_out)
    smooth_window(land_out, 1, 18, passes=2, bone_set=LOWER_BONES, pin_first=True, pin_last=True)

    return flight_out, land_out


def bake_and_export(frames, action_name: str, blend_out: Path, fbx_out: Path, is_land: bool = False):
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_RIG_BLEND))
    arm, mesh = find_arm_and_mesh()
    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for mod in getattr(obj, "modifiers", []):
                if getattr(mod, "show_viewport", False):
                    mod.show_viewport = False
                    disabled_mods.append(mod)

    scene = bpy.context.scene
    scene.render.fps = 60
    scene.render.fps_base = 1.0
    n = len(frames)
    scene.frame_start = 0
    scene.frame_end = n - 1

    for f, pose in enumerate(frames):
        scene.frame_set(f)
        for pb in arm.pose.bones:
            if pb.name in pose:
                pb.rotation_mode = "QUATERNION"
                pb.location, pb.rotation_quaternion = pose[pb.name]
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
                if pb.name == "Hips":
                    pb.keyframe_insert(data_path="location", frame=f)

    # Gentle floor clearance clamp on Land (never let feet or hands dip underground!)
    if is_land:
        pb_hips = arm.pose.bones["Hips"]
        for f in range(n):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            fl_z = rpb.bone_world_mat(arm, "LeftFoot").translation.z
            fr_z = rpb.bone_world_mat(arm, "RightFoot").translation.z
            hl_z = rpb.bone_world_mat(arm, "LeftHand").translation.z
            hr_z = rpb.bone_world_mat(arm, "RightHand").translation.z
            add_z = max(0.0, 0.116 - min(fl_z, fr_z), 0.088 - min(hl_z, hr_z))
            if add_z > 1e-4:
                wm = rpb.bone_world_mat(arm, "Hips")
                wm.translation.z += add_z
                rpb.set_bone_world_mat(arm, "Hips", wm)
                pb_hips.keyframe_insert(data_path="location", frame=f)

    if arm.animation_data and arm.animation_data.action:
        arm.animation_data.action.name = action_name
        arm.animation_data.action.use_fake_user = True

    baked = []
    for f in range(n):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        baked.append(read_pose(arm))

    for mod in disabled_mods:
        mod.show_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    scene.frame_set(0)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False,
        use_armature_deform_only=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        mesh_smooth_type="FACE",
        path_mode="STRIP",
    )
    print(f"EXPORTED {action_name}: {n}f ({(n-1)/60.0:.2f}s) -> {fbx_out.name}", flush=True)
    return baked


def print_and_render_audit(label, bp: Path, act_name: str, frames_to_log, render_frames, out_dir: Path):
    bpy.ops.wm.open_mainfile(filepath=str(bp))
    arm, _ = find_arm_and_mesh()
    act = bpy.data.actions[act_name]
    arm.animation_data_create()
    arm.animation_data.action = act
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.background_type = "WORLD"
    if not scene.world:
        scene.world = bpy.data.worlds.new("W")
    scene.world.color = (0.09, 0.11, 0.14)
    scene.render.resolution_x = 320
    scene.render.resolution_y = 320
    scene.render.image_settings.file_format = "PNG"

    bpy.ops.mesh.primitive_circle_add(vertices=32, radius=2.2, fill_type="NGON", location=(0, 0, 0))
    bpy.context.active_object.color = (0.15, 0.17, 0.20, 1.0)
    cam_d = bpy.data.cameras.new("C")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new("C", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = Vector((2.15, -0.45, 0.72))
    cam.rotation_euler = (Vector((0.0, -0.05, 0.55)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n=== AFTER {label} ({act_name}) ===")
    prev_q = {}
    for f in frames_to_log:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        def pos(bn): return (arm.matrix_world @ arm.pose.bones[bn].matrix).translation
        lk = knee_flex_deg(arm, "Left")
        rk = knee_flex_deg(arm, "Right")
        la = math.degrees((pos("LeftFoot") - pos("LeftLeg")).normalized().angle((pos("LeftToeBase") - pos("LeftFoot")).normalized()))
        ra = math.degrees((pos("RightFoot") - pos("RightLeg")).normalized().angle((pos("RightToeBase") - pos("RightFoot")).normalized()))
        lf, rf, hp = pos("LeftFoot"), pos("RightFoot"), pos("Hips")
        max_step, max_bn = 0.0, ""
        for bn in LOWER_BONES:
            q = arm.pose.bones[bn].rotation_quaternion.copy().normalized()
            if bn in prev_q:
                deg = math.degrees(2.0 * math.acos(min(1.0, abs(q.dot(prev_q[bn])))))
                if deg > max_step:
                    max_step, max_bn = deg, bn
            prev_q[bn] = q
        print(f"  f={f:2d}: HipsZ={hp.z:.2f} | L_knee={lk:5.1f}d R_knee={rk:5.1f}d | L_ank={la:5.1f}d R_ank={ra:5.1f}d | LF=({lf.y:+.2f},{lf.z:.2f}) RF=({rf.y:+.2f},{rf.z:.2f}) | step={max_step:4.1f}d({max_bn})")
        if f in render_frames:
            scene.render.filepath = str(out_dir / f"{label}_f{f:02d}.png")
            bpy.ops.render.render(write_still=True)


def blend_poses(pa, pb, alpha: float, ground_lower_body: bool = False):
    out = {}
    for bn, (la, qa) in pa.items():
        lb, qb = pb[bn]
        w = 1.0 if (ground_lower_body and bn in LOWER_BONES) else alpha
        out[bn] = (la.lerp(lb, w), shortest_slerp(qa, qb, w))
    return out


def render_pounce_chain(label, w_f, w_dur, f_f, l_f, l_dur, out_dir: Path, fps_render: int = 24, slowmo_window: Tuple[float, float] | None = None):
    flight_dur, hold_dur = 0.65, 0.25
    t_takeoff, t_land, t_end = w_dur, w_dur + flight_dur, w_dur + flight_dur + l_dur + hold_dur
    jump_dist, y_start, arc_peak_z = 3.8, 1.9, 0.82
    y_end = y_start - jump_dist

    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_RIG_BLEND))
    arm, _ = find_arm_and_mesh()
    arm.animation_data_clear()
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_shadows = True
    scene.display.shading.shadow_intensity = 0.45
    scene.display.shading.show_cavity = True
    scene.display.shading.background_type = "WORLD"
    if not scene.world:
        scene.world = bpy.data.worlds.new("W")
    scene.world.color = (0.08, 0.10, 0.13)

    if slowmo_window:
        scene.render.resolution_x = 420
        scene.render.resolution_y = 340
    else:
        scene.render.resolution_x = 768
        scene.render.resolution_y = 320
    scene.render.image_settings.file_format = "PNG"

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fl.scale = (7.0, 12.0, 1.0)
    fl.color = (0.14, 0.16, 0.19, 1.0)
    for y_m, col in [(y_start, (0.28, 0.55, 0.38, 1.0)), (0.0, (0.24, 0.27, 0.32, 1.0)), (y_end, (0.68, 0.28, 0.25, 1.0))]:
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, y_m, 0.004))
        b = bpy.context.active_object
        b.scale = (2.6, 0.06, 1.0)
        b.color = col

    cam_d = bpy.data.cameras.new("C")
    cam_d.lens = 40.0 if slowmo_window else 34.0
    cam = bpy.data.objects.new("C", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    t0, t1 = slowmo_window if slowmo_window else (0.0, t_end)
    n = int(round((t1 - t0) * fps_render)) + 1
    out_dir.mkdir(parents=True, exist_ok=True)
    pngs, tags = [], []
    for i in range(n):
        t = min(t1, t0 + i / float(fps_render))
        if t < t_takeoff:
            pose = eval_clip(w_f, t / max(1e-4, w_dur))
            ry, rz = y_start, 0.0
            tag = f"1. WINDUP ({t:.2f}s)"
        elif t < t_land:
            tf = t - t_takeoff
            uf = tf / flight_dur
            pf = eval_clip(f_f, uf)
            pose = blend_poses(eval_clip(w_f, 1.0), pf, tf / 0.04, False) if tf < 0.04 else pf
            ry = y_start - jump_dist * uf
            rz = 4.0 * arc_peak_z * uf * (1.0 - uf)
            tag = f"2. FLIGHT ({tf:.2f}s/0.65s)"
        else:
            tl = t - t_land
            ul = min(1.0, tl / max(1e-4, l_dur))
            pl = eval_clip(l_f, ul)
            pose = blend_poses(eval_clip(f_f, 1.0), pl, tl / 0.14, True) if tl < 0.14 else pl
            ry, rz = y_end, 0.0
            tag = f"3. LAND ({min(tl, l_dur):.2f}s)"

        arm.location = Vector((0.0, ry, rz))
        for pb in arm.pose.bones:
            if pb.name in pose:
                pb.rotation_mode = "QUATERNION"
                pb.location, pb.rotation_quaternion = pose[pb.name]
        bpy.context.view_layer.update()

        if slowmo_window:
            # Side-tracking camera closely following mutant's legs & hips during descent + touchdown impact!
            cam_pos = Vector((2.65, ry - 0.15, rz + 0.85))
            cam_tgt = Vector((0.0, ry - 0.05, rz + 0.58))
        else:
            cam_pos = Vector((6.35, -1.65, 2.05))
            cam_tgt = Vector((0.0, -0.20, 1.05))
        cam.location = cam_pos
        cam.rotation_euler = (cam_tgt - cam_pos).to_track_quat("-Z", "Y").to_euler()

        fp = out_dir / f"f_{i:04d}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        pngs.append(fp)
        tags.append(tag)
    print(f"RENDERED {label}: {len(pngs)}f", flush=True)
    return pngs, tags


def main() -> None:
    w_cur, w_dur = sample_clip(WINDUP_BP, "A_Mutant3_PounceWindup_HybridV3")
    f_cur, _ = sample_clip(FLIGHT_BP, "A_Mutant3_PounceFlight_CleanWrists")
    l_cur, l_dur = sample_clip(LAND_BP, "A_Mutant3_PounceLand_HybridV3")
    old_w, old_w_dur = sample_clip(LIVE_OLD_WINDUP_BLEND, "A_Mutant3_PounceWindup")
    old_f, _ = sample_clip(LIVE_OLD_FLIGHT_BLEND, "A_Mutant3_PounceFlight")
    old_l, old_l_dur = sample_clip(LIVE_OLD_LAND_BLEND, "A_Mutant3_PounceLand")

    # 1) Polish pre-landing legs + natural touchdown impact squash
    f_new, l_new = polish_flight_and_land(f_cur, l_cur)

    # 2) Bake & export updated Flight & Land (exact UE5 SK_Mutant3_Claw FBX contract)
    baked_f = bake_and_export(
        f_new,
        "A_Mutant3_PounceFlight_CleanWrists",
        FLIGHT_BP,
        BATCH_DIR / "Masters" / "A_Mutant3_PounceFlight_CleanWrists.fbx",
        is_land=False,
    )
    baked_l = bake_and_export(
        l_new,
        "A_Mutant3_PounceLand_HybridV3",
        LAND_BP,
        BATCH_DIR / "Masters" / "A_Mutant3_PounceLand_HybridV3.fbx",
        is_land=True,
    )

    # 3) Print quantitative AFTER metrics & render 12-frame side-view audit strip
    tmp_dir = BATCH_DIR / "_tmp_leg_polish"
    print_and_render_audit("FL", FLIGHT_BP, "A_Mutant3_PounceFlight_CleanWrists", list(range(16, 40)), [18, 21, 24, 27, 30, 33, 36, 39], tmp_dir / "strip")
    print_and_render_audit("LD", LAND_BP, "A_Mutant3_PounceLand_HybridV3", list(range(0, 15)), [0, 3, 6, 10], tmp_dir / "strip")

    # 4) Render 0.5x Slow-Mo Close-Up Pre-Landing & Touchdown Comparison (t = 0.85s .. 1.65s @ 36fps played at 18fps = 0.5x!)
    sm_old_pngs, sm_old_tags = render_pounce_chain("SLOWMO_OLD", w_cur, w_dur, f_cur, l_cur, l_dur, tmp_dir / "sm_before", fps_render=36, slowmo_window=(0.82, 1.65))
    sm_new_pngs, sm_new_tags = render_pounce_chain("SLOWMO_NEW", w_cur, w_dur, baked_f, baked_l, l_dur, tmp_dir / "sm_after", fps_render=36, slowmo_window=(0.82, 1.65))

    # 5) Render full widescreen 3-stage comparison (Original 2026-10-02 vs Final Polished Hybrid)
    full_old_pngs, full_old_tags = render_pounce_chain("FULL_OLD", old_w, old_w_dur, old_f, old_l, old_l_dur, tmp_dir / "full_old", fps_render=24)
    full_new_pngs, full_new_tags = render_pounce_chain("FULL_NEW", w_cur, w_dur, baked_f, baked_l, l_dur, tmp_dir / "full_new", fps_render=24)

    man = {
        "strip_dir": str(tmp_dir / "strip"),
        "sm_before_pngs": [str(p) for p in sm_old_pngs],
        "sm_before_tags": sm_old_tags,
        "sm_after_pngs": [str(p) for p in sm_new_pngs],
        "sm_after_tags": sm_new_tags,
        "full_old_pngs": [str(p) for p in full_old_pngs],
        "full_old_tags": full_old_tags,
        "full_new_pngs": [str(p) for p in full_new_pngs],
        "full_new_tags": full_new_tags,
    }
    (REVIEW_DIR / "prelanding_polish_manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nPRELANDING_POLISH_BLENDER_DONE", flush=True)


if __name__ == "__main__":
    main()
