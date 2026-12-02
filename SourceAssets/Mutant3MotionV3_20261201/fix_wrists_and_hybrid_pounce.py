"""Fix wrist joint twisting (Windup, Land, Death_V3) and rebuild reference-guided Hybrid Pounce
combining LIVE 2026-10-02 Pounce reference kinematics + NEW V3 feral expressiveness.

Outputs:
  - Masters/A_Mutant3_PounceWindup_HybridV3.fbx + PolishedBlends/...
  - Masters/A_Mutant3_PounceLand_HybridV3.fbx   + PolishedBlends/...
  - Masters/A_Mutant3_Death_V3.fbx              + PolishedBlends/... (wrist-sanitized!)
  - Close-up macro QA sheet PNGs + widescreen Hybrid Pounce comparison PNGs
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Quaternion, Vector

TOOLS_MOTION = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
if str(TOOLS_MOTION) not in sys.path:
    sys.path.insert(0, str(TOOLS_MOTION))
import retarget_polish_blender as rpb  # noqa: E402

BATCH_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3MotionV3_20261201")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Mutant3MotionV3_20261201")

LIVE_FLIGHT_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\pounce_forward_flip_v3_20261002\Mutant3_Pounce_ForwardFlipV3.blend")
REF_RAKE_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\pounce_arm_refine\Mutant3_Pounce_ReferenceRake.blend")
LIVE_OLD_WINDUP_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\pounce_open_windup_v5_20261002\Mutant3_Pounce_OpenWindupV5.blend")
LIVE_OLD_LAND_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\pounce_landing_wrist_v4_20261002\Mutant3_Pounce_LandingWristV4.blend")
LIVE_IDLE_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\claw_reference_20260923\Mutant3_OpenClaw_Animated.blend")
SOURCE_RIG_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Mutant3Khaimera20260923\claw_reference_20260923\Mutant3_OpenClaw_Source.blend")

V3_WINDUP_BLEND = BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceWindup_V3.blend"
V3_LAND_BLEND = BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceLand_V3.blend"
V3_DEATH_BLEND = BATCH_DIR / "PolishedBlends" / "A_Mutant3_Death_V3.blend"

LOWER_BONES = {"Hips", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase"}
ARM_AND_CLAW_PREFIXES = ("LeftShoulder", "RightShoulder", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand")
WRIST_BONES = ("LeftHand", "RightHand")


def is_arm_or_claw(bn: str) -> bool:
    return bn.endswith("_Claw") or bn.startswith(ARM_AND_CLAW_PREFIXES)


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


def swing_twist_y(q: Quaternion) -> Tuple[Quaternion, Quaternion, float, float]:
    """Decompose local quaternion q = swing @ twist (twist around bone longitudinal +Y axis)."""
    qn = q.normalized()
    tw = Quaternion((qn.w, 0.0, qn.y, 0.0))
    if tw.magnitude < 1e-8:
        tw = Quaternion((1.0, 0.0, 0.0, 0.0))
    else:
        tw.normalize()
    sw = (qn @ tw.inverted()).normalized()
    tw_deg = math.degrees(tw.angle)
    if tw.y < 0.0:
        tw_deg = -tw_deg
    if tw_deg > 180.0:
        tw_deg -= 360.0
    if tw_deg < -180.0:
        tw_deg += 360.0
    sw_deg = math.degrees(sw.angle)
    if sw_deg > 180.0:
        sw_deg = 360.0 - sw_deg
    return sw, tw, tw_deg, sw_deg


def clamp_quat_angle(q: Quaternion, max_deg: float) -> Quaternion:
    qn = q.normalized()
    if qn.w < 0.0:
        qn.negate()
    ang = math.degrees(qn.angle)
    if ang <= max_deg or ang < 1e-5:
        return qn
    axis = qn.axis
    return Quaternion(axis, math.radians(max_deg)).normalized()


def sanitize_wrist_pose(
    pose: Dict[str, Tuple[Vector, Quaternion]],
    max_twist_deg: float = 20.0,
    max_swing_deg: float = 38.0,
    transfer_excess_to_forearm: float = 0.55,
) -> Dict[str, Tuple[Vector, Quaternion]]:
    """Eliminate candy-wrapper wrist pinch: transfer excess axial pronation to ForeArm and clamp Hand swing/twist."""
    out = {bn: (l.copy(), q.copy()) for bn, (l, q) in pose.items()}
    for side in ("Left", "Right"):
        hand_n = side + "Hand"
        fore_n = side + "ForeArm"
        if hand_n not in out or fore_n not in out:
            continue
        hl, hq = out[hand_n]
        fl, fq = out[fore_n]
        sw, tw, tw_deg, sw_deg = swing_twist_y(hq)

        # Clamp axial wrist twist to anatomically safe [-max_twist_deg, +max_twist_deg]
        clamped_tw_deg = max(-max_twist_deg, min(max_twist_deg, tw_deg))
        excess_tw_deg = tw_deg - clamped_tw_deg

        # Transfer a gentle portion of excess pronation/supination to ForeArm around its longitudinal Y axis
        if abs(excess_tw_deg) > 1e-3 and transfer_excess_to_forearm > 0.0:
            add_fore_deg = max(-45.0, min(45.0, excess_tw_deg * transfer_excess_to_forearm))
            q_fore_tw = Quaternion((0.0, 1.0, 0.0), math.radians(add_fore_deg))
            fq = (fq @ q_fore_tw).normalized()
            out[fore_n] = (fl, fq)

        # Clamp wrist swing angle (flexion/extension/deviation) so palm never folds back into forearm
        sw_clamped = clamp_quat_angle(sw, max_swing_deg)
        tw_clamped = Quaternion((0.0, 1.0, 0.0), math.radians(clamped_tw_deg))
        out[hand_n] = (hl, (sw_clamped @ tw_clamped).normalized())
    return out


def align_quat_sequence(frames: List[Dict[str, Tuple[Vector, Quaternion]]]) -> None:
    for f in range(1, len(frames)):
        prev, cur = frames[f - 1], frames[f]
        for bn in cur:
            l, q = cur[bn]
            if prev[bn][1].dot(q) < 0.0:
                q = q.copy()
                q.negate()
                cur[bn] = (l, q)


def smooth_frame_window(
    frames: List[Dict[str, Tuple[Vector, Quaternion]]],
    f_start: int,
    f_end: int,
    passes: int = 2,
    pin_first: bool = False,
    pin_last: bool = False,
    bone_filter=None,
) -> None:
    n = len(frames)
    lo = max(1 if pin_first else 0, f_start)
    hi = min((n - 2) if pin_last else (n - 1), f_end)
    for _ in range(passes):
        snap = [{bn: (l.copy(), q.copy()) for bn, (l, q) in fr.items()} for fr in frames]
        for f in range(lo, hi + 1):
            fp, fn = max(0, f - 1), min(n - 1, f + 1)
            for bn in frames[f]:
                if bone_filter and not bone_filter(bn):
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


def find_arm_and_mesh() -> Tuple[Any, Any]:
    arm = bpy.data.objects["Mutant3Root"]
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
    if not meshes:
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    return arm, meshes[0]


def sample_clip(blend_path: Path, action_name: str) -> Tuple[List[Dict[str, Tuple[Vector, Quaternion]]], float]:
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    arm, _ = find_arm_and_mesh()
    act = bpy.data.actions[action_name]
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
    frames: List[Dict[str, Tuple[Vector, Quaternion]]] = []
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        pose: Dict[str, Tuple[Vector, Quaternion]] = {}
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pose[pb.name] = (pb.location.copy(), pb.rotation_quaternion.copy().normalized())
        frames.append(pose)
    return frames, (f1 - f0) / 60.0


def eval_clip(frames: List[Dict[str, Tuple[Vector, Quaternion]]], u: float) -> Dict[str, Tuple[Vector, Quaternion]]:
    n = len(frames)
    tau = max(0.0, min(float(n - 1), u * (n - 1)))
    i0 = int(math.floor(tau))
    i1 = min(n - 1, i0 + 1)
    a = tau - i0
    p0, p1 = frames[i0], frames[i1]
    return {bn: (p0[bn][0].lerp(p1[bn][0], a), shortest_slerp(p0[bn][1], p1[bn][1], a)) for bn in p0}


# ---------------------------------------------------------------------------
# 1) Reference-Guided Hybrid Windup (0..36 = 0.60s @ 60fps)
# ---------------------------------------------------------------------------

def build_windup_v2(
    v3_windup: List[Dict[str, Tuple[Vector, Quaternion]]],
    old_windup: List[Dict[str, Tuple[Vector, Quaternion]]],
    live_flight_f0: Dict[str, Tuple[Vector, Quaternion]],
) -> List[Dict[str, Tuple[Vector, Quaternion]]]:
    """Combines V3's ferocious deep predator coil (arms swept far back) with:
      - Zero-twist anatomical wrists throughout f0..f28 (fixing the -107/+156 deg Frame 0 pinch!)
      - Reference-guided staggered foot stance transition from OLD Windup -> V3 coil -> LIVE Flight[0] takeoff
      - Clean wrist preparation on takeoff without candy-wrapper twist!
    """
    n_out = 37
    # First sanitize every frame of V3 Windup so Frame 0..end have 0 broken wrists
    v3_clean = [sanitize_wrist_pose(p, max_twist_deg=18.0, max_swing_deg=36.0, transfer_excess_to_forearm=0.55) for p in v3_windup]
    align_quat_sequence(v3_clean)

    # Also compute a clean anatomically capped version of LIVE Flight[0] wrists for the takeoff bridge
    # Note: LIVE Flight[0] itself has tw=-28/+32, sw=117/102; we match body/arms/legs 100% to LIVE Flight[0],
    # while preparing wrists along a clean shortest path (matching OLD_Windup OpenWindupV5's wrist curve, capped smoothly!).
    flight_f0_clean_wrist = sanitize_wrist_pose(live_flight_f0, max_twist_deg=24.0, max_swing_deg=44.0, transfer_excess_to_forearm=0.35)

    out: List[Dict[str, Tuple[Vector, Quaternion]]] = []
    coil_end = eval_clip(v3_clean, 1.0)

    for f in range(n_out):
        if f <= 22:
            u = f / 22.0
            pose = eval_clip(v3_clean, u)
            # On frames 0..6, softly blend 45% -> 0% from OLD_Windup[0]'s clean guard wrists & stance so f0 opens crisply
            if f <= 6:
                w0 = 0.45 * (1.0 - smootherstep(f / 6.0))
                p_ref0 = old_windup[0]
                for bn in pose:
                    if bn in WRIST_BONES:
                        # Start with completely neutral clean wrists like OLD_Windup[0]
                        pose[bn] = (pose[bn][0], shortest_slerp(pose[bn][1], p_ref0[bn][1], 1.0 - smootherstep(f / 6.0)))
                    elif bn in LOWER_BONES and bn != "Hips":
                        pose[bn] = (pose[bn][0], shortest_slerp(pose[bn][1], p_ref0[bn][1], w0 * 0.5))
        elif f <= 24:
            # 2-frame spring anticipation compression right at bottom of coil
            s = (f - 22) / 2.0
            pose = eval_clip(v3_clean, 1.0 - 0.025 * math.sin(math.pi * s))
        else:
            # Frames 25..36 (12 frames = 0.20s): Explosive spring-off into LIVE Flight[0]
            s = (f - 24) / float(n_out - 1 - 24)
            w_core = smootherstep(min(1.0, s / 0.90))
            w_arms = smootherstep(max(0.0, (s - 0.04) / 0.96))
            pose = {}
            for bn, (la, qa) in coil_end.items():
                if bn in WRIST_BONES:
                    # Keep wrists anatomically clean & twist-free through Windup; UE5's 0.04s Flight blend handles handoff smoothly
                    lb, qb = flight_f0_clean_wrist[bn]
                    pose[bn] = (la.lerp(lb, w_arms), shortest_slerp(qa, qb, w_arms))
                else:
                    lb, qb = live_flight_f0[bn]
                    w = w_arms if is_arm_or_claw(bn) else w_core
                    if f == n_out - 1:
                        w = 1.0
                    pose[bn] = (la.lerp(lb, w), shortest_slerp(qa, qb, w))
        out.append(pose)

    # Final pass: guarantee ZERO wrist twist violations on ANY frame of Windup
    out = [sanitize_wrist_pose(p, max_twist_deg=22.0, max_swing_deg=44.0, transfer_excess_to_forearm=0.35) for p in out]
    align_quat_sequence(out)
    smooth_frame_window(out, 19, 35, passes=2, pin_first=True, pin_last=True)
    return out


# ---------------------------------------------------------------------------
# 2) Reference-Guided Hybrid Landing (0..48 = 0.80s @ 60fps)
# ---------------------------------------------------------------------------

def build_land_v2(
    v3_land: List[Dict[str, Tuple[Vector, Quaternion]]],
    old_land: List[Dict[str, Tuple[Vector, Quaternion]]],
    live_flight_end: Dict[str, Tuple[Vector, Quaternion]],
    live_idle_f0: Dict[str, Tuple[Vector, Quaternion]],
) -> List[Dict[str, Tuple[Vector, Quaternion]]]:
    """Reference-guided hybrid PounceLand solving BOTH touchdown legs AND landing wrists:
      - LOWER BODY (Hips + Legs + Feet):
          Anchored on ORIGINAL OLD_Land's rock-solid staggered predator lunge (which matches
          LIVE OLD_Flight[39] bit-for-bit on Frame 0 -> ZERO foot floating, ZERO hip pop!),
          gradually blending 30% of V3's springy recovery rise on f26..f48 while staying grounded.
      - UPPER BODY (Spine, Head, Shoulders, Arms, ForeArms):
          Starts cleanly from OLD_Land[0] / LIVE_Flight[39] arrival direction (f0..f6), drives into
          V3 PounceLand's heavier, lower ferocious impact compression & powerful rebound (f6..f40),
          then settles smoothly toward LIVE FeralIdle[0] combat guard (f38..f48).
      - WRISTS (LeftHand, RightHand):
          100% anatomically clean (twist <= 20 deg, swing <= 36 deg) from Frame 0 to Frame 48
          matching LandingWristV4's proven design — NEVER copying OLD_Flight's 120-deg folded wrists!
    """
    n_out = 49
    v3_clean = [sanitize_wrist_pose(p, max_twist_deg=18.0, max_swing_deg=34.0, transfer_excess_to_forearm=0.50) for p in v3_land]
    old_clean = [sanitize_wrist_pose(p, max_twist_deg=22.0, max_swing_deg=38.0, transfer_excess_to_forearm=0.35) for p in old_land]
    align_quat_sequence(v3_clean)
    align_quat_sequence(old_clean)

    out: List[Dict[str, Tuple[Vector, Quaternion]]] = []
    for f in range(n_out):
        u = f / float(n_out - 1)
        p_old = eval_clip(old_clean, u)
        p_v3 = eval_clip(v3_clean, u)

        # Lower body weight toward V3: 0% through entire touchdown & impact compression (f0..f24),
        # then gentle 28% blend during stand-up recovery (f24..f44) tapering back nicely toward clean combat stance!
        if f <= 24:
            w_lower_v3 = 0.0
        elif f <= 40:
            w_lower_v3 = 0.28 * smootherstep((f - 24) / 16.0)
        else:
            w_lower_v3 = 0.28 * (1.0 - 0.35 * smootherstep((f - 40) / 8.0))

        # Upper body (spine/head/arms) weight toward V3:
        # Start 15% V3 on f0 (85% OLD_Land[0] which already matches Flight[39] arrival!) -> ramp to 72% V3 slam by f10 -> hold dynamic V3 slam & rise -> settle smoothly
        w_upper_v3 = 0.15 + 0.57 * smootherstep(min(1.0, f / 10.0))

        # Gentle exit convergence toward LIVE FeralIdle[0] on final 10 frames (f38..f48)
        w_idle = 0.22 * smootherstep((f - 38) / 10.0) if f >= 38 else 0.0

        pose: Dict[str, Tuple[Vector, Quaternion]] = {}
        for bn in p_old:
            lo, qo = p_old[bn]
            lv, qv = p_v3[bn]
            if bn in LOWER_BONES:
                # Hips location & leg rotations stay anchored to OLD_Land's staggered lunge foundation!
                loc = lo.lerp(lv, w_lower_v3 * (0.5 if bn == "Hips" else 1.0))
                quat = shortest_slerp(qo, qv, w_lower_v3)
            elif bn in WRIST_BONES:
                # Always blend between clean OLD_Land wrists and clean V3 wrists — NEVER twisted Flight wrists!
                loc = lo.lerp(lv, w_upper_v3)
                quat = shortest_slerp(qo, qv, w_upper_v3)
            elif bn.endswith("_Claw"):
                # Keep V3's expressive 30-bone feral claw dynamics
                loc = lv.copy()
                quat = qv.copy()
            else:
                # Spine, Head, Shoulders, Arms, ForeArms: heavy V3 impact + rebound anchored to OLD_Land arrival
                loc = lo.lerp(lv, w_upper_v3)
                quat = shortest_slerp(qo, qv, w_upper_v3)

            if w_idle > 1e-4 and bn in live_idle_f0 and bn != "Hips" and not bn.endswith("_Claw"):
                quat = shortest_slerp(quat, live_idle_f0[bn][1], w_idle)
            pose[bn] = (loc, quat)

        out.append(sanitize_wrist_pose(pose, max_twist_deg=20.0, max_swing_deg=36.0, transfer_excess_to_forearm=0.45))

    align_quat_sequence(out)
    smooth_frame_window(out, 1, 16, passes=2, pin_first=True, pin_last=True)
    return out


# ---------------------------------------------------------------------------
# 3) Bake, Floor Guard, Leg IK, Save Blend & Export Exact UE5 FBX
# ---------------------------------------------------------------------------

def bake_and_export(
    frames: List[Dict[str, Tuple[Vector, Quaternion]]],
    action_name: str,
    blend_out: Path,
    fbx_out: Path,
    ground_mode: str,
) -> Tuple[List[Dict[str, Tuple[Vector, Quaternion]]], Dict[str, Any]]:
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
    n_frames = len(frames)
    scene.frame_start = 0
    scene.frame_end = n_frames - 1

    for f, pose in enumerate(frames):
        scene.frame_set(f)
        for pb in arm.pose.bones:
            if pb.name in pose:
                loc, quat = pose[pb.name]
                pb.rotation_mode = "QUATERNION"
                pb.location = loc
                pb.rotation_quaternion = quat
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
                if pb.name == "Hips":
                    pb.keyframe_insert(data_path="location", frame=f)

    # Floor guard
    raw_l = np.zeros((n_frames, 3), dtype=np.float64)
    raw_r = np.zeros((n_frames, 3), dtype=np.float64)
    pb_hips = arm.pose.bones["Hips"]
    for f in range(n_frames):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        fl_z = rpb.bone_world_mat(arm, "LeftFoot").translation.z
        fr_z = rpb.bone_world_mat(arm, "RightFoot").translation.z
        hl_z = rpb.bone_world_mat(arm, "LeftHand").translation.z
        hr_z = rpb.bone_world_mat(arm, "RightHand").translation.z
        if ground_mode == "windup" and f < n_frames - 4:
            add_z = max(0.0, 0.115 - min(fl_z, fr_z))
            if add_z > 1e-4:
                wm = rpb.bone_world_mat(arm, "Hips")
                wm.translation.z += add_z
                rpb.set_bone_world_mat(arm, "Hips", wm)
                pb_hips.keyframe_insert(data_path="location", frame=f)
        elif ground_mode == "land":
            add_z = max(0.0, 0.116 - min(fl_z, fr_z), 0.088 - min(hl_z, hr_z))
            if add_z > 1e-4:
                wm = rpb.bone_world_mat(arm, "Hips")
                wm.translation.z += add_z
                rpb.set_bone_world_mat(arm, "Hips", wm)
                pb_hips.keyframe_insert(data_path="location", frame=f)
        raw_l[f] = np.array(rpb.bone_world_mat(arm, "LeftFoot").translation[:])
        raw_r[f] = np.array(rpb.bone_world_mat(arm, "RightFoot").translation[:])

    pre_sl = (rpb.measure_foot_slide(raw_l, 60.0), rpb.measure_foot_slide(raw_r, 60.0))
    post_sl = pre_sl

    if ground_mode in ("windup", "land"):
        lock_limit = (n_frames - 6) if ground_mode == "windup" else n_frames
        cl = rpb.detect_contact_runs(raw_l[:lock_limit], 60.0)
        cr = rpb.detect_contact_runs(raw_r[:lock_limit], 60.0)
        tl, wl = rpb.compute_locked_targets(raw_l[:lock_limit], cl, blend_frames=3)
        tr, wr = rpb.compute_locked_targets(raw_r[:lock_limit], cr, blend_frames=3)
        pl, pr = raw_l.copy(), raw_r.copy()
        for f in range(lock_limit):
            scene.frame_set(f)
            for up, lo, end, t_arr, w_arr in [
                ("LeftUpLeg", "LeftLeg", "LeftFoot", tl, wl),
                ("RightUpLeg", "RightLeg", "RightFoot", tr, wr),
            ]:
                w = float(w_arr[f])
                if w > 1e-4:
                    cur_e = rpb.bone_world_mat(arm, end).translation.copy()
                    goal = cur_e.lerp(Vector(t_arr[f].tolist()), w)
                    pole = rpb.bone_world_mat(arm, lo).translation.copy() + Vector((0.0, -0.25, 0.0))
                    rpb.solve_two_bone_ik(arm, up, lo, end, goal, pole)
                    for bn in (up, lo, end):
                        pb = arm.pose.bones[bn]
                        pb.rotation_mode = "QUATERNION"
                        pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            pl[f] = np.array(rpb.bone_world_mat(arm, "LeftFoot").translation[:])
            pr[f] = np.array(rpb.bone_world_mat(arm, "RightFoot").translation[:])
        post_sl = (rpb.measure_foot_slide(pl, 60.0), rpb.measure_foot_slide(pr, 60.0))

    if arm.animation_data and arm.animation_data.action:
        arm.animation_data.action.name = action_name
        arm.animation_data.action.use_fake_user = True

    # Measure max wrist twist/swing across all baked frames
    max_tw_l, max_sw_l, max_tw_r, max_sw_r = 0.0, 0.0, 0.0, 0.0
    baked: List[Dict[str, Tuple[Vector, Quaternion]]] = []
    for f in range(n_frames):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        p: Dict[str, Tuple[Vector, Quaternion]] = {}
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            p[pb.name] = (pb.location.copy(), pb.rotation_quaternion.copy().normalized())
        baked.append(p)
        _, _, twl, swl = swing_twist_y(p["LeftHand"][1])
        _, _, twr, swr = swing_twist_y(p["RightHand"][1])
        max_tw_l = max(max_tw_l, abs(twl))
        max_sw_l = max(max_sw_l, swl)
        max_tw_r = max(max_tw_r, abs(twr))
        max_sw_r = max(max_sw_r, swr)

    for mod in disabled_mods:
        mod.show_viewport = True
    blend_out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    fbx_out.parent.mkdir(parents=True, exist_ok=True)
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
    meta = {
        "action": action_name,
        "frames": [0, n_frames - 1],
        "duration_sec": round((n_frames - 1) / 60.0, 4),
        "max_wrist_twist_deg": [round(max_tw_l, 1), round(max_tw_r, 1)],
        "max_wrist_swing_deg": [round(max_sw_l, 1), round(max_sw_r, 1)],
        "slide_cm_s": [round(post_sl[0], 1), round(post_sl[1], 1)],
        "fbx": str(fbx_out),
    }
    print(f"BAKED {action_name}: {n_frames}f ({meta['duration_sec']:.2f}s) | wrist twist L={max_tw_l:.1f}d R={max_tw_r:.1f}d | swing L={max_sw_l:.1f}d R={max_sw_r:.1f}d | slide L={post_sl[0]:.1f} R={post_sl[1]:.1f}", flush=True)
    return baked, meta


# ---------------------------------------------------------------------------
# 4) Close-Up Wrist/Leg Macro QA + Full Widescreen Hybrid Chain Render
# ---------------------------------------------------------------------------

def render_macro_qa(out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = [
        ("01_WindupV3_f0_W",  BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceWindup_HybridV3.blend", "A_Mutant3_PounceWindup_HybridV3", 0, "wrist"),
        ("02_WindupV3_f36_W", BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceWindup_HybridV3.blend", "A_Mutant3_PounceWindup_HybridV3", 36, "side"),
        ("03_FlightFix_f0",   BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceFlight_CleanWrists.blend", "A_Mutant3_PounceFlight_CleanWrists", 0, "side"),
        ("04_FlightFix_f9",   BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceFlight_CleanWrists.blend", "A_Mutant3_PounceFlight_CleanWrists", 9, "side"),
        ("05_FlightFix_f19",  BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceFlight_CleanWrists.blend", "A_Mutant3_PounceFlight_CleanWrists", 19, "side"),
        ("06_FlightFix_f29",  BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceFlight_CleanWrists.blend", "A_Mutant3_PounceFlight_CleanWrists", 29, "side"),
        ("07_FlightFix_f39",  BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceFlight_CleanWrists.blend", "A_Mutant3_PounceFlight_CleanWrists", 39, "side"),
        ("08_LandV3_f0_Side", BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceLand_HybridV3.blend", "A_Mutant3_PounceLand_HybridV3", 0, "side"),
        ("09_LandV3_f12_Body",BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceLand_HybridV3.blend", "A_Mutant3_PounceLand_HybridV3", 12, "body"),
        ("10_LandV3_f48_Body",BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceLand_HybridV3.blend", "A_Mutant3_PounceLand_HybridV3", 48, "body"),
        ("11_LandV3_f0_W",    BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceLand_HybridV3.blend", "A_Mutant3_PounceLand_HybridV3", 0, "wrist"),
        ("12_DeathV3_f0_W",   BATCH_DIR / "PolishedBlends" / "A_Mutant3_Death_V3.blend", "A_Mutant3_Death_V3", 0, "wrist"),
    ]
    paths: List[Path] = []
    for name, bp, act_name, frame, mode in cases:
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
        bpy.ops.mesh.primitive_circle_add(vertices=32, radius=2.0, fill_type="NGON", location=(0, 0, 0))
        bpy.context.active_object.color = (0.15, 0.17, 0.20, 1.0)
        scene.frame_set(frame)
        bpy.context.view_layer.update()

        lh = (arm.matrix_world @ arm.pose.bones["LeftHand"].matrix).translation
        rh = (arm.matrix_world @ arm.pose.bones["RightHand"].matrix).translation
        hips = (arm.matrix_world @ arm.pose.bones["Hips"].matrix).translation
        mid_h = (lh + rh) * 0.5
        cam_d = bpy.data.cameras.new("C")
        cam_d.lens = 48.0
        cam = bpy.data.objects.new("C", cam_d)
        scene.collection.objects.link(cam)
        scene.camera = cam
        if mode == "wrist":
            target = mid_h
            pos = mid_h + Vector((0.85, -1.05, 0.35))
        elif mode == "side":
            target = (lh + rh + hips) / 3.0
            pos = target + Vector((1.90, -0.25, 0.15))
        else:
            target = Vector((0.0, -0.05, 0.55))
            pos = Vector((1.75, -1.55, 0.85))
        cam.location = pos
        cam.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
        fp = out_dir / f"{name}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        paths.append(fp)
    return paths


def blend_poses(pa, pb, alpha: float, ground_lower_body: bool = False):
    out = {}
    for bn, (la, qa) in pa.items():
        lb, qb = pb[bn]
        w = 1.0 if (ground_lower_body and bn in LOWER_BONES) else alpha
        out[bn] = (la.lerp(lb, w), shortest_slerp(qa, qb, w))
    return out


def render_chain(label, w_f, w_dur, f_f, l_f, l_dur, out_dir: Path, fps_render: int = 24):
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
    cam_d.lens = 34.0
    cam = bpy.data.objects.new("C", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam_pos = Vector((6.35, -1.65, 2.05))
    cam_tgt = Vector((0.0, -0.20, 1.05))
    cam.location = cam_pos
    cam.rotation_euler = (cam_tgt - cam_pos).to_track_quat("-Z", "Y").to_euler()

    n = int(round(t_end * fps_render)) + 1
    out_dir.mkdir(parents=True, exist_ok=True)
    pngs, tags = [], []
    for i in range(n):
        t = min(t_end, i / float(fps_render))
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
            tag = f"2. LIVE FLIGHT ({tf:.2f}s/0.65s)"
        else:
            tl = t - t_land
            ul = min(1.0, tl / max(1e-4, l_dur))
            pl = eval_clip(l_f, ul)
            pose = blend_poses(eval_clip(f_f, 1.0), pl, tl / 0.14, True) if tl < 0.14 else pl
            ry, rz = y_end, 0.0
            tag = f"3. LANDING ({min(tl, l_dur):.2f}s)"
        arm.location = Vector((0.0, ry, rz))
        for pb in arm.pose.bones:
            if pb.name in pose:
                pb.rotation_mode = "QUATERNION"
                pb.location, pb.rotation_quaternion = pose[pb.name]
        bpy.context.view_layer.update()
        fp = out_dir / f"f_{i:04d}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        pngs.append(fp)
        tags.append(tag)
    print(f"RENDERED_CHAIN {label}: {len(pngs)}f", flush=True)
    return pngs, tags


def main() -> None:
    live_flight_raw, _ = sample_clip(LIVE_FLIGHT_BLEND, "A_Mutant3_PounceFlight")
    ref_rake_flight, _ = sample_clip(REF_RAKE_BLEND, "A_Mutant3_PounceFlight")
    old_windup, old_w_dur = sample_clip(LIVE_OLD_WINDUP_BLEND, "A_Mutant3_PounceWindup")
    old_land, old_l_dur = sample_clip(LIVE_OLD_LAND_BLEND, "A_Mutant3_PounceLand")
    live_idle, _ = sample_clip(LIVE_IDLE_BLEND, "A_Mutant3_FeralIdle")
    v3_windup, _ = sample_clip(V3_WINDUP_BLEND, "A_Mutant3_PounceWindup_V3")
    v3_land, _ = sample_clip(V3_LAND_BLEND, "A_Mutant3_PounceLand_V3")
    v3_death, _ = sample_clip(V3_DEATH_BLEND, "A_Mutant3_Death_V3")

    # 0) Fix OLD_Flight mid-air wrists: preserve 100% of LIVE ForwardFlipV3 body/legs/arms/claws,
    #    replacing ONLY LeftHand/RightHand with clean coherent ReferenceRake wrist rotations (twist<=21d, bend<=39d)!
    flight_clean = []
    for f, p_live in enumerate(live_flight_raw):
        p_new = {bn: (l.copy(), q.copy()) for bn, (l, q) in p_live.items()}
        p_ref = ref_rake_flight[min(f, len(ref_rake_flight) - 1)]
        for wn in WRIST_BONES:
            p_new[wn] = (p_live[wn][0].copy(), p_ref[wn][1].copy())
        flight_clean.append(p_new)
    align_quat_sequence(flight_clean)
    baked_f, meta_f = bake_and_export(
        flight_clean,
        "A_Mutant3_PounceFlight_CleanWrists",
        BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceFlight_CleanWrists.blend",
        BATCH_DIR / "Masters" / "A_Mutant3_PounceFlight_CleanWrists.fbx",
        ground_mode="none",
    )

    # 1) Rebuild Windup & Land matched cleanly to CleanWrists Flight[0] & Flight[39]
    w_poses = build_windup_v2(v3_windup, old_windup, baked_f[0])
    l_poses = build_land_v2(v3_land, old_land, baked_f[-1], live_idle[0])

    baked_w, meta_w = bake_and_export(
        w_poses,
        "A_Mutant3_PounceWindup_HybridV3",
        BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceWindup_HybridV3.blend",
        BATCH_DIR / "Masters" / "A_Mutant3_PounceWindup_HybridV3.fbx",
        ground_mode="windup",
    )
    baked_l, meta_l = bake_and_export(
        l_poses,
        "A_Mutant3_PounceLand_HybridV3",
        BATCH_DIR / "PolishedBlends" / "A_Mutant3_PounceLand_HybridV3.blend",
        BATCH_DIR / "Masters" / "A_Mutant3_PounceLand_HybridV3.fbx",
        ground_mode="land",
    )

    # 2) Keep Death_V3 wrist-sanitized FBX fresh
    d_poses = [sanitize_wrist_pose(p, max_twist_deg=22.0, max_swing_deg=40.0, transfer_excess_to_forearm=0.55) for p in v3_death]
    align_quat_sequence(d_poses)
    smooth_frame_window(d_poses, 0, len(d_poses) - 1, passes=1, bone_filter=lambda bn: bn in WRIST_BONES or bn in ("LeftForeArm", "RightForeArm"))
    _, meta_d = bake_and_export(
        d_poses,
        "A_Mutant3_Death_V3",
        BATCH_DIR / "PolishedBlends" / "A_Mutant3_Death_V3.blend",
        BATCH_DIR / "Masters" / "A_Mutant3_Death_V3.fbx",
        ground_mode="none",
    )

    # 3) Render side-view/macro QA + updated widescreen Hybrid Pounce comparison (OLD vs Clean Hybrid)
    if "--no-render" in sys.argv:
        print("FIX_WRISTS_NO_RENDER_DONE", flush=True)
        return
    tmp_dir = BATCH_DIR / "_tmp_hybrid_pounce"
    macro_pngs = render_macro_qa(tmp_dir / "macro")
    old_pngs, old_tags = render_chain("OLD", old_windup, old_w_dur, live_flight_raw, old_land, old_l_dur, tmp_dir / "old", 24)
    hyb_pngs, hyb_tags = render_chain("HYBRID_V3_CLEAN", baked_w, meta_w["duration_sec"], baked_f, baked_l, meta_l["duration_sec"], tmp_dir / "hybrid", 24)

    man = {
        "windup": meta_w,
        "flight": meta_f,
        "land": meta_l,
        "death": meta_d,
        "fps": 24,
        "macro_pngs": [str(p) for p in macro_pngs],
        "old_pngs": [str(p) for p in old_pngs],
        "old_tags": old_tags,
        "hyb_pngs": [str(p) for p in hyb_pngs],
        "hyb_tags": hyb_tags,
    }
    (REVIEW_DIR / "hybrid_pounce_manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FIX_WRISTS_AND_HYBRID_POUNCE_DONE", flush=True)


if __name__ == "__main__":
    main()
