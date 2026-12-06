"""FPSGAME Blender 5.1 V5 Studio-Grade Full-Body Unified Motion Pipeline for SupportBeamBrute.

V5 Architectural Breakthrough (fixing EVERY root cause found in V1-V4 PIE & visual audits):
  1. CANONICAL VERTICAL T-POSE LEGS (`Left/RightUpLeg`, `Left/RightLeg`):
     - Eliminates Meshy's ~14 deg pre-bent & splayed-outward rest-leg offset across ALL 10 clips!
     - Restores true athletic human leg proportions, straight tracking knees, and flat grounded boots!
  2. ORGANIC HEAVY MASS & ZERO STIFFNESS (`ArmedIdle`, `ArmedWalk`, `UnarmedWalk`):
     - `ArmedIdle` (3.60s): Retargets genuine hulking `foreman_idle_v01.npz` (upright heavy breathing +
       weight shift, 2-bone IK flat-planted boots) + relaxed ASYMMETRIC LOW-DIAGONAL beam carry
       (Right hand lower near hip/thigh, Left hand higher-forward across left chest, ~16 deg natural
       diagonal tilt) with 2nd-order mass-spring-damper inertia (18 kg timber lags organically behind torso!).
     - `ArmedWalk` (1.12s @ 165 cm/s): Hybrid neural-organic `foreman_walk_v04.npz` (real 230 cm giant
       lumbering spine, shoulders, head & pelvic list!) fused with asymmetric heavy-impact 2-Bone Leg IK
       (exact +165 cm/s flat-sole treadmill stance, roll <= 3 deg, 0.00 cm loop) + 0.10 s spring-lagged
       diagonal heavy timber carry!
     - `UnarmedWalk` (0.96s @ 225 cm/s): Hybrid neural-organic `foreman_walk_v01.npz` / aggressive hunched
       upper-body pump fused with exact +225 cm/s flat-sole 2-Bone Leg IK charging stride!
  3. 100% UPPER+LOWER BODY UNIFIED ATTACKS (`BeamThrust`, `UnarmedSlam`):
     - `BeamThrust` (1.80s): Switched from broken one-leg-hop v03 -> TRUE unified full-body
       `brute_beam_thrust_v02.npz` (weight shift back -> deep planted left-foot forward lunge + simultaneous
       two-hand chest ram -> clean recovery). ZERO hardcoded upper-body box fighting the legs! Drives the
       timber beam directly from `v02`'s OWN organic hand trajectory with gentle chest clearance & straight
       forearm-collinear wrists + grounded 2-Bone Leg IK foot-locking!
     - `UnarmedSlam` (1.45s): Switched from crooked sideways-flail v04 -> TRUE unified full-body
       `brute_unarmed_slam_v01.npz` (symmetric overhead double-fist raise -> explosive crouched double-fist
       ground slam on braced wide legs -> weighty rise). ZERO fake knee/arm hacks!
  4. 100% CONTINUOUS ZERO-POP `BeamBreak` (2.60s, Snap=0.56s, Fling=1.50s):
     - Unified full-body squat-strain -> explosive stand-up rip -> high outer-shoulder windup -> full-body
       drop whip-fling -> seamless settle into `UnarmedIdle`, with 2-Bone Leg IK feet locked 100% flat on
       floor and C2-CONTINUOUS wrist rotation across t=0.56s snap (0.00 deg 1-frame pop, ZERO twist!).
  5. AUTOMATED QUALITY GATES + REAL CYCLES ANIMATED GIFs + FILMSTRIPS:
     - Verifies max wrist bend, max wrist 1-frame velocity (< 12 deg/fr!), chest clearance (>= 49 cm),
       ankle roll, stance velocity, and loop seam; renders 6 animated Cycles GIFs + close-up & hero sheets!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
import retarget_polish_blender as rpb  # noqa: E402

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute")
FOREMAN_COLAB = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie\ColabMotion_R1")
BRUTE_COLAB = SRC / "ColabMotion_R1"
BRUTE_CHARGE_V10 = SRC / "ColabMotion_ArmedCharge_V10"
MASTER_BLEND = SRC / "BlenderMaster" / "SK_SupportBeamBrute_Master.blend"
MOUNT_META = SRC / "Exports" / "Character" / "brute_mount_meta.json"
EXP_ANIM_DIR = SRC / "Exports" / "Animations"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\SupportBeamBrute\V5_20261206")
EXP_ANIM_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

# Exact palm-pocket local offset from wrist head -> timber centerline (1:1 matched in SupportBeamBrute.cpp!)
PALM_Y_OFFSET_CM = 11.5
PALM_Z_OFFSET_CM = 9.8
# Outward grip shift on HalfL (-X inner / +X outer) & HalfR (+X inner / -X outer) so at span=80cm
# both 100 cm halves meet FLUSH at the exact center (0 cm overlap, 0 cm snap jump!)
HALF_OUTWARD_SHIFT_CM = 8.0

CLIPS: List[Dict[str, Any]] = [
    {
        "clip": "A_SupportBeamBrute_ArmedIdle",
        "npz": str(FOREMAN_COLAB / "foreman_idle/Candidates/foreman_idle_v01.npz"),
        "duration": 3.60, "loop": True, "mode": "armed_idle_organic",
        "two_hand_beam": True, "fingers": "beam_grip",
        "qa_fracs": [(0.00, "intact"), (0.25, "intact"), (0.50, "intact"), (0.75, "intact")],
        "gif": True, "gif_prop": "intact",
    },
    {
        "clip": "A_SupportBeamBrute_ArmedWalk",
        "npz": str(FOREMAN_COLAB / "foreman_walk/Candidates/foreman_walk_v04.npz"),
        "duration": 1.12, "loop": True, "mode": "walk_hybrid", "walk_speed_cm_s": 165.0,
        "two_hand_beam": True, "fingers": "beam_grip",
        "qa_fracs": [(0.00, "intact"), (0.17, "intact"), (0.33, "intact"), (0.50, "intact"), (0.67, "intact"), (0.83, "intact")],
        "gif": True, "gif_prop": "intact",
    },
    {
        "clip": "A_SupportBeamBrute_BeamThrust",
        "npz": str(BRUTE_COLAB / "brute_beam_thrust/Candidates/brute_beam_thrust_v02.npz"),
        "duration": 1.60, "loop": False, "mode": "beam_thrust_v7",
        "two_hand_beam": True, "fingers": "beam_grip",
        "qa_fracs": [(0.16, "intact"), (0.29, "intact"), (0.45, "intact"), (0.55, "intact"), (0.85, "intact")],
        "gif": True, "gif_prop": "intact",
    },
    {
        "clip": "A_SupportBeamBrute_BeamSweep",
        "npz": str(BRUTE_COLAB / "brute_beam_thrust/Candidates/brute_beam_thrust_v02.npz"),
        "duration": 1.75, "loop": False, "mode": "beam_sweep_v7",
        "two_hand_beam": True, "fingers": "beam_grip",
        "qa_fracs": [(0.20, "intact"), (0.31, "intact"), (0.42, "intact"), (0.56, "intact"), (0.85, "intact")],
        "gif": True, "gif_prop": "intact",
    },
    {
        "clip": "A_SupportBeamBrute_BeamBreak",
        "npz": str(FOREMAN_COLAB / "foreman_howl/Candidates/foreman_howl_v01.npz"),
        "duration": 2.60, "loop": False, "mode": "beam_break_unified",
        "two_hand_beam": False, "fingers": "beam_break_transition",
        "qa_fracs": [(0.16, "intact"), (0.24, "halves"), (0.38, "halves"), (0.50, "halves"), (0.585, "halves"), (0.86, "none")],
        "gif": True, "gif_prop": "beam_break_auto",
    },
    {
        "clip": "A_SupportBeamBrute_UnarmedIdle",
        "npz": str(FOREMAN_COLAB / "foreman_idle/Candidates/foreman_idle_v01.npz"),
        "duration": 3.20, "loop": True, "mode": "unarmed_idle_organic",
        "two_hand_beam": False, "fingers": "rage_fist",
        "qa_fracs": [(0.40, "none")],
        "gif": False,
    },
    {
        "clip": "A_SupportBeamBrute_UnarmedWalk",
        "npz": str(FOREMAN_COLAB / "foreman_walk/Candidates/foreman_walk_v01.npz"),
        "duration": 0.96, "loop": True, "mode": "walk_hybrid", "walk_speed_cm_s": 225.0,
        "two_hand_beam": False, "fingers": "rage_fist",
        "qa_fracs": [(0.00, "none"), (0.17, "none"), (0.33, "none"), (0.50, "none"), (0.67, "none"), (0.83, "none")],
        "gif": True, "gif_prop": "none",
    },
    {
        "clip": "A_SupportBeamBrute_UnarmedSlam",
        "npz": str(BRUTE_COLAB / "brute_unarmed_slam/Candidates/brute_unarmed_slam_v01.npz"),
        "duration": 1.50, "loop": False, "mode": "unarmed_slam_v6",
        "two_hand_beam": False, "fingers": "rage_fist",
        "qa_fracs": [(0.12, "none"), (0.32, "none"), (0.48, "none"), (0.58, "none"), (0.86, "none")],
        "gif": True, "gif_prop": "none",
    },
    {
        "clip": "A_SupportBeamBrute_ArmedCharge",
        "npz": str(BRUTE_CHARGE_V10 / "charge_v10_sled_drive/Candidates/charge_v10_sled_drive_v03.npz"),
        "ram_npz": str(BRUTE_CHARGE_V10 / "charge_v10_ram_lean/Candidates/charge_v10_ram_lean_v01.npz"),
        "duration": 2.40, "loop": False, "mode": "armed_charge_v11_sprint",
        "two_hand_beam": True, "fingers": "beam_grip",
        "qa_fracs": [(0.14, "intact"), (0.27, "intact"), (0.40, "intact"), (0.58, "intact"), (0.76, "intact"), (0.86, "intact")],
        "gif": True, "gif_prop": "intact",
    },
    {
        "clip": "A_SupportBeamBrute_UnarmedCharge",
        "npz": str(FOREMAN_COLAB / "foreman_walk/Candidates/foreman_walk_v01.npz"),
        "duration": 2.00, "loop": False, "mode": "unarmed_charge_v6",
        "two_hand_beam": False, "fingers": "rage_fist",
        "qa_fracs": [(0.18, "none"), (0.34, "none"), (0.50, "none"), (0.73, "none"), (0.92, "none")],
        "gif": True, "gif_prop": "none",
    },
    {
        "clip": "A_SupportBeamBrute_ArmedHit",
        "npz": str(BRUTE_COLAB / "brute_hit/Candidates/brute_hit_v01.npz"),
        "duration": 1.15, "loop": False, "mode": "armed_hit_v8",
        "two_hand_beam": True, "fingers": "beam_grip",
        "qa_fracs": [(0.00, "intact"), (0.16, "intact"), (0.40, "intact"), (0.68, "intact"), (0.96, "intact")],
        "gif": True, "gif_prop": "intact",
    },
    {
        "clip": "A_SupportBeamBrute_ArmedStagger",
        "npz": str(BRUTE_COLAB / "brute_stagger/Candidates/brute_stagger_v03.npz"),
        "duration": 2.40, "loop": True, "mode": "armed_dizzy_v8",
        "two_hand_beam": True, "fingers": "beam_grip",
        "qa_fracs": [(0.00, "intact"), (0.25, "intact"), (0.50, "intact"), (0.75, "intact"), (0.95, "intact")],
        "gif": True, "gif_prop": "intact",
    },
    {
        "clip": "A_SupportBeamBrute_Hit",
        "npz": str(BRUTE_COLAB / "brute_hit/Candidates/brute_hit_v01.npz"),
        "duration": 1.15, "loop": False, "mode": "unarmed_hit_v8",
        "two_hand_beam": False, "fingers": "rage_fist",
        "qa_fracs": [(0.00, "none"), (0.16, "none"), (0.40, "none"), (0.68, "none"), (0.96, "none")],
        "gif": True, "gif_prop": "none",
    },
    {
        "clip": "A_SupportBeamBrute_Stagger",
        "npz": str(BRUTE_COLAB / "brute_stagger/Candidates/brute_stagger_v03.npz"),
        "duration": 2.40, "loop": True, "mode": "unarmed_dizzy_v8",
        "two_hand_beam": False, "fingers": "relaxed_claw",
        "qa_fracs": [(0.00, "none"), (0.25, "none"), (0.50, "none"), (0.75, "none"), (0.95, "none")],
        "gif": True, "gif_prop": "none",
    },
    {
        "clip": "A_SupportBeamBrute_Death",
        "npz": str(BRUTE_COLAB / "brute_death/Candidates/brute_death_v04.npz"),
        "duration": 1.80, "loop": False, "mode": "death",
        "two_hand_beam": False, "fingers": "relaxed_claw",
        "qa_fracs": [(0.88, "none")],
        "gif": False,
    },
]


def clamp01(x: float) -> float:
    return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else float(x))


def smoothstep01(x: float) -> float:
    t = clamp01(x)
    return t * t * (3.0 - 2.0 * t)


def smootherstep01(x: float) -> float:
    t = clamp01(x)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def bump(u: float, t0: float, t_peak: float, t1: float) -> float:
    if u <= t0 or u >= t1:
        return 0.0
    if u <= t_peak:
        return smootherstep01((u - t0) / max(1e-5, t_peak - t0))
    return 1.0 - smootherstep01((u - t_peak) / max(1e-5, t1 - t_peak))


def plateau(u: float, t0: float, p0: float, p1: float, t1: float) -> float:
    if u <= t0 or u >= t1:
        return 0.0
    if u < p0:
        return smootherstep01((u - t0) / max(1e-5, p0 - t0))
    if u <= p1:
        return 1.0
    return 1.0 - smootherstep01((u - p1) / max(1e-5, t1 - p1))


def piecewise_time_warp(u: float, knots: List[Tuple[float, float]]) -> float:
    if u <= knots[0][0]:
        return knots[0][1]
    for i in range(len(knots) - 1):
        u0, s0 = knots[i]
        u1, s1 = knots[i + 1]
        if u <= u1:
            t = (u - u0) / max(1e-6, u1 - u0)
            te = 0.55 * (t * t * (3.0 - 2.0 * t)) + 0.45 * t
            return s0 + (s1 - s0) * te
    return knots[-1][1]


def make_ortho_mat(col_x: Vector, col_y: Vector, col_z: Vector) -> Matrix:
    return Matrix((
        (col_x.x, col_y.x, col_z.x),
        (col_x.y, col_y.y, col_z.y),
        (col_x.z, col_y.z, col_z.z),
    ))


def apply_30_finger_pose(arm, side: str, presets: Dict[str, Dict[str, List[float]]], style: str, strength: float = 1.0) -> None:
    if style == "beam_grip":
        cfg = {
            "Index": [42.0, 50.0, 38.0, 0.0],
            "Middle": [44.0, 52.0, 40.0, 0.0],
            "Ring": [46.0, 54.0, 40.0, 0.0],
            "Pinky": [48.0, 54.0, 38.0, 0.0],
            "Thumb": [32.0, 36.0, 26.0, 26.0],
        }
    else:
        cfg = presets[style]
    s = float(strength)
    z_sign = 1.0 if side == "Right" else -1.0
    for fname, (a1, a2, a3, z1) in cfg.items():
        for seg_i, ang in enumerate((a1, a2, a3), start=1):
            pb = arm.pose.bones.get(f"{side}Hand{fname}{seg_i}")
            if pb is None:
                continue
            pb.rotation_mode = "QUATERNION"
            qz = Quaternion((0.0, 0.0, 1.0), math.radians(z1 * s * z_sign)) if (seg_i == 1 and abs(z1) > 1e-4) else Quaternion((1, 0, 0, 0))
            qx = Quaternion((1.0, 0.0, 0.0), math.radians(ang * s))
            pb.rotation_quaternion = (qz @ qx).normalized()


def compute_canonical_tpose_rotations(bone_map: Dict[str, str], rest_rot: Dict[str, Matrix]) -> Dict[str, Matrix]:
    """V5 FULL-BODY Canonical SMPL-H T-Pose Basis — BOTH Arms AND Vertical Legs!
    Eliminates Meshy's ~14 deg pre-bent & splayed-outward leg rest offset so neural lower-body
    lunges, squats, walks & slams retarget with 100% natural human leg proportions!
    """
    tpose = {rn: rest_rot[rn].copy() for rn in bone_map.values()}
    tpose_l = Matrix(((0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, -1.0)))
    tpose_r = Matrix(((0.0, -1.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, -1.0)))
    # Vertical leg T-pose: X=(-1,0,0), Y=(0,0,-1) straight down, Z=(0,-1,0) straight forward [det=+1!]
    tpose_leg = Matrix(((-1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, -1.0, 0.0)))
    for bn in ("LeftArm", "LeftForeArm", "LeftHand"):
        tpose[bn] = tpose_l.copy()
    for bn in ("RightArm", "RightForeArm", "RightHand"):
        tpose[bn] = tpose_r.copy()
    for bn in ("LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg"):
        tpose[bn] = tpose_leg.copy()
    return tpose


def decompose_swing_twist_y(q: Quaternion) -> Tuple[Quaternion, float]:
    qn = q.normalized()
    if qn.w < 0.0:
        qn = -qn
    mag = math.hypot(qn.w, qn.y)
    if mag < 1e-8:
        return qn, 0.0
    tw_w, tw_y = qn.w / mag, qn.y / mag
    q_tw = Quaternion((tw_w, 0.0, tw_y, 0.0))
    tw_rad = 2.0 * math.atan2(tw_y, tw_w)
    while tw_rad > math.pi:
        tw_rad -= 2.0 * math.pi
    while tw_rad < -math.pi:
        tw_rad += 2.0 * math.pi
    q_sw = (qn @ q_tw.conjugated()).normalized()
    if q_sw.w < 0.0:
        q_sw = -q_sw
    return q_sw, tw_rad


def clamp_quat_angle(q: Quaternion, max_deg: float, scale: float = 1.0) -> Quaternion:
    qn = q.normalized()
    if qn.w < 0.0:
        qn = -qn
    axis, ang = qn.to_axis_angle()
    ang = min(math.radians(max_deg), ang * scale)
    if ang < 1e-7 or axis.length < 1e-7:
        return Quaternion((1.0, 0.0, 0.0, 0.0))
    return Quaternion(axis.normalized(), ang)


def align_bone_roll_to_z_hint(arm, bone_name: str, z_hint_world: Vector, strength: float = 0.65) -> None:
    wm = rpb.bone_world_mat(arm, bone_name)
    by = wm.to_3x3().col[1].normalized()
    cur_z = wm.to_3x3().col[2].normalized()
    tgt_z = z_hint_world - by * z_hint_world.dot(by)
    if tgt_z.length < 1e-4:
        return
    tgt_z.normalize()
    cos_a = max(-1.0, min(1.0, cur_z.dot(tgt_z)))
    sin_a = by.dot(cur_z.cross(tgt_z))
    ang = math.atan2(sin_a, cos_a) * strength
    if abs(ang) < 1e-5:
        return
    rpb.rotate_bone_world(arm, bone_name, Quaternion(by, ang))


def solve_arm_ik_with_hand_mat(
    arm,
    side: str,
    target_wrist_pos: Vector,
    hand_rot_world: Matrix | None,
    pole_world: Vector,
    hand_keep_if_none: float = 0.25,
    align_forearm_roll: bool = False,
) -> None:
    u_name, l_name, h_name = f"{side}Arm", f"{side}ForeArm", f"{side}Hand"
    pb_h = arm.pose.bones[h_name]
    pb_h.rotation_mode = "QUATERNION"
    q_h_local_before = pb_h.rotation_quaternion.copy()
    hand_world_before = rpb.bone_world_mat(arm, h_name).to_quaternion()

    rpb.solve_two_bone_ik(arm, u_name, l_name, h_name, target_wrist_pos, pole_world)
    bpy.context.view_layer.update()

    if hand_rot_world is not None:
        if align_forearm_roll:
            align_bone_roll_to_z_hint(arm, l_name, hand_rot_world.col[2].normalized(), strength=0.68)
            bpy.context.view_layer.update()
        hm_after = rpb.bone_world_mat(arm, h_name)
        new_hm = hand_rot_world.to_4x4()
        new_hm.translation = hm_after.translation.copy()
        rpb.set_bone_world_mat(arm, h_name, new_hm)
    else:
        pb_h.rotation_quaternion = q_h_local_before
        bpy.context.view_layer.update()
        hm2 = rpb.bone_world_mat(arm, h_name)
        q_blended = hm2.to_quaternion().slerp(hand_world_before, hand_keep_if_none)
        new_hm = q_blended.to_matrix().to_4x4()
        new_hm.translation = hm2.translation.copy()
        rpb.set_bone_world_mat(arm, h_name, new_hm)


def enforce_spine_clavicle_clamps(arm, allow_wide: bool = False) -> None:
    for side in ("Left", "Right"):
        pb_c = arm.pose.bones[f"{side}Shoulder"]
        pb_c.rotation_mode = "QUATERNION"
        pb_c.rotation_quaternion = clamp_quat_angle(pb_c.rotation_quaternion, max_deg=14.0 if allow_wide else 11.0, scale=0.58 if allow_wide else 0.48)
    limits = (("Spine02", 24.0), ("Spine01", 24.0), ("Spine", 24.0), ("neck", 24.0), ("Head", 30.0)) if allow_wide else (
        ("Spine02", 18.0), ("Spine01", 18.0), ("Spine", 20.0), ("neck", 22.0), ("Head", 26.0)
    )
    sc = 0.96 if allow_wide else 0.92
    for sp_name, max_d in limits:
        pb_s = arm.pose.bones[sp_name]
        pb_s.rotation_mode = "QUATERNION"
        pb_s.rotation_quaternion = clamp_quat_angle(pb_s.rotation_quaternion, max_deg=max_d, scale=sc)
    bpy.context.view_layer.update()


def solve_two_hand_beam_pose(
    arm,
    beam_center: Vector,
    beam_dir: Vector,
    span_cm: float = 80.0,
    min_chest_fwd_cm: float = 51.0,
    max_reach_cm: float = 66.0,
    min_z_below_sh: float = 28.0,
) -> Tuple[Vector, Vector, Matrix, Matrix]:
    """V5 Forearm-Collinear Zero-Kink Dual-Palm Beam Grip Solver. Returns (wr_L, wr_R, rot_L, rot_R)."""
    bpy.context.view_layer.update()
    sp01_wm = rpb.bone_world_mat(arm, "Spine01")
    sp_wm = rpb.bone_world_mat(arm, "Spine")
    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation.copy()
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation.copy()
    sh_mid = 0.5 * (sh_l + sh_r)

    chest_pos = 0.55 * sp01_wm.translation + 0.45 * sp_wm.translation
    chest_fwd = sp01_wm.to_3x3().col[2].normalized()
    if chest_fwd.y > 0.2:
        chest_fwd = Vector((0.0, -1.0, 0.0))

    bc = beam_center.copy()
    bc.z = min(bc.z, sh_mid.z - min_z_below_sh)
    fwd_dist = (bc - chest_pos).dot(chest_fwd)
    if fwd_dist < min_chest_fwd_cm:
        bc += chest_fwd * (min_chest_fwd_cm - fwd_dist)

    bdir = beam_dir.normalized()
    if bdir.x < 0.0:
        bdir = -bdir

    beam_fwd = chest_fwd - bdir * chest_fwd.dot(bdir)
    if beam_fwd.length < 1e-4:
        beam_fwd = Vector((0.0, -1.0, 0.0)) - bdir * (-bdir.y)
    beam_fwd.normalize()
    beam_up = beam_fwd.cross(bdir).normalized()
    if beam_up.z < 0.0:
        beam_up = -beam_up

    pole_l = sh_l + Vector((+12.0, +40.0, -44.0))
    pole_r = sh_r + Vector((-12.0, +40.0, -44.0))

    max_reach = max_reach_cm
    hand_rot_map: Dict[str, Matrix] = {}
    wr_map: Dict[str, Vector] = {}
    for pass_i in range(3):
        grip_l = bc + bdir * (0.5 * span_cm)
        grip_r = bc - bdir * (0.5 * span_cm)
        if pass_i == 0:
            for side, grip in (("Left", grip_l), ("Right", grip_r)):
                hy = (beam_fwd * 0.94 - beam_up * 0.34).normalized()
                hz = bdir.cross(hy).normalized()
                hy = hz.cross(bdir).normalized()
                hand_rot_map[side] = make_ortho_mat(bdir, hy, hz)
                wr_map[side] = grip - hy * PALM_Y_OFFSET_CM - hz * PALM_Z_OFFSET_CM

            worst = max((wr_map["Left"] - sh_l).length, (wr_map["Right"] - sh_r).length)
            if worst > max_reach:
                pull_ratio = (max_reach - 1.5) / worst
                bc = sh_mid + (bc - sh_mid) * pull_ratio
                fwd_d2 = (bc - chest_pos).dot(chest_fwd)
                if fwd_d2 < min_chest_fwd_cm - 2.5:
                    bc += chest_fwd * ((min_chest_fwd_cm - 2.5) - fwd_d2)
                grip_l = bc + bdir * (0.5 * span_cm)
                grip_r = bc - bdir * (0.5 * span_cm)
                for side, grip in (("Left", grip_l), ("Right", grip_r)):
                    hm = hand_rot_map[side]
                    wr_map[side] = grip - hm.col[1] * PALM_Y_OFFSET_CM - hm.col[2] * PALM_Z_OFFSET_CM

            solve_arm_ik_with_hand_mat(arm, "Left",  wr_map["Left"],  hand_rot_map["Left"],  pole_l, align_forearm_roll=True)
            solve_arm_ik_with_hand_mat(arm, "Right", wr_map["Right"], hand_rot_map["Right"], pole_r, align_forearm_roll=True)
            bpy.context.view_layer.update()
        else:
            for side, grip in (("Left", grip_l), ("Right", grip_r)):
                el_pos = rpb.bone_world_mat(arm, f"{side}ForeArm").translation.copy()
                wr_cur = rpb.bone_world_mat(arm, f"{side}Hand").translation.copy()
                sh_p   = rpb.bone_world_mat(arm, f"{side}Arm").translation.copy()
                sgn = 1.0 if side == "Left" else -1.0

                fa_vec = (wr_cur - el_pos).normalized()
                hy = (fa_vec - bdir * fa_vec.dot(bdir))
                hy = hy.normalized() if hy.length > 0.25 else (beam_fwd * 0.96 - beam_up * 0.28).normalized()
                up_comp = max(-0.44, min(0.32, hy.dot(beam_up)))
                fwd_comp = math.sqrt(max(0.25, 1.0 - up_comp * up_comp))
                hy = (beam_fwd * fwd_comp + beam_up * up_comp).normalized()
                hz = bdir.cross(hy).normalized()
                hy = hz.cross(bdir).normalized()
                h_rot = make_ortho_mat(bdir, hy, hz)

                wr = grip - hy * PALM_Y_OFFSET_CM - hz * PALM_Z_OFFSET_CM
                fwd_h = Vector((beam_fwd.x, beam_fwd.y, 0.0))
                fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))
                pole_ref = wr - fwd_h * 42.0 + bdir * (sgn * 4.0)
                pole_ref.z = min(sh_p.z - 26.0, wr.z - 6.0)
                solve_arm_ik_with_hand_mat(arm, side, wr, h_rot, pole_ref, align_forearm_roll=True)
                wr_map[side] = wr
                hand_rot_map[side] = h_rot
            bpy.context.view_layer.update()

    return wr_map["Left"], wr_map["Right"], hand_rot_map["Left"], hand_rot_map["Right"]


def solve_two_hand_beam_pose_v7(
    arm,
    beam_center: Vector,
    beam_dir: Vector,
    span_cm: float = 78.0,
    min_chest_fwd_cm: float = 47.0,
    max_reach_cm: float = 66.5,
    elbow_flare_cm: float = 15.0,
    elbow_drop_cm: float = 9.0,
    min_z_below_sh: float = 8.0,
    max_forearm_twist_deg: float = 999.0,
) -> Tuple[Vector, Vector, Matrix, Matrix]:
    """V7 Anatomical Zero-Kink Two-Hand Beam Solver (for ArmedCharge sprint lean, BeamThrust Push, & 145-deg BeamSweep!)."""
    bpy.context.view_layer.update()
    sp01_wm = rpb.bone_world_mat(arm, "Spine01")
    sp_wm = rpb.bone_world_mat(arm, "Spine")
    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation.copy()
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation.copy()
    sh_mid = 0.5 * (sh_l + sh_r)
    sh_axis = (sh_l - sh_r).normalized()

    chest_pos = 0.55 * sp01_wm.translation + 0.45 * sp_wm.translation
    chest_fwd = sp01_wm.to_3x3().col[2].normalized()
    bdir = beam_dir.normalized()
    if bdir.dot(sh_axis) < 0.0:
        bdir = -bdir

    beam_fwd = chest_fwd - bdir * chest_fwd.dot(bdir)
    if beam_fwd.length < 0.15:
        beam_fwd = Vector((0.0, -1.0, 0.0)) - bdir * (-bdir.y)
    beam_fwd.normalize()
    beam_up = beam_fwd.cross(bdir).normalized()
    if beam_up.z < 0.0:
        beam_up = -beam_up
    beam_fwd = bdir.cross(beam_up).normalized()
    if beam_fwd.dot(chest_fwd) < 0.0:
        beam_fwd = -beam_fwd
        beam_up = -beam_up

    bc = beam_center.copy()
    bc.z = min(bc.z, sh_mid.z - min_z_below_sh)
    fwd_dist = (bc - chest_pos).dot(beam_fwd)
    if fwd_dist < min_chest_fwd_cm:
        bc += beam_fwd * (min_chest_fwd_cm - fwd_dist)

    hand_rot_map: Dict[str, Matrix] = {}
    wr_map: Dict[str, Vector] = {}

    # V7.1 Straight-Piston Grip Geometry: wide shoulder-aligned grip span (92-96 cm on 168 cm beam!) + elbow directly behind wrist -> wrist_bend/side <= 16 deg!
    for pass_i in range(4):
        grip_l = bc + bdir * (0.5 * span_cm)
        grip_r = bc - bdir * (0.5 * span_cm)

        if pass_i == 0:
            for side, grip, sh_p in (("Left", grip_l, sh_l), ("Right", grip_r, sh_r)):
                v0 = (grip - sh_p)
                hy = v0 - bdir * v0.dot(bdir)
                hy = hy.normalized() if hy.length > 0.2 else beam_fwd.copy()
                if hy.dot(beam_fwd) < 0.25:
                    hy = (beam_fwd * 0.90 + hy * 0.44).normalized()
                hz = bdir.cross(hy).normalized()
                hy = hz.cross(bdir).normalized()
                hand_rot_map[side] = make_ortho_mat(bdir, hy, hz)
                wr_map[side] = grip - hy * PALM_Y_OFFSET_CM - hz * PALM_Z_OFFSET_CM

            worst = max((wr_map["Left"] - sh_l).length, (wr_map["Right"] - sh_r).length)
            if worst > max_reach_cm:
                pull_ratio = (max_reach_cm - 1.2) / worst
                bc = sh_mid + (bc - sh_mid) * pull_ratio
                fwd_d2 = (bc - chest_pos).dot(beam_fwd)
                if fwd_d2 < min_chest_fwd_cm - 2.0:
                    bc += beam_fwd * ((min_chest_fwd_cm - 2.0) - fwd_d2)
                grip_l = bc + bdir * (0.5 * span_cm)
                grip_r = bc - bdir * (0.5 * span_cm)
                for side, grip in (("Left", grip_l), ("Right", grip_r)):
                    hm = hand_rot_map[side]
                    wr_map[side] = grip - hm.col[1] * PALM_Y_OFFSET_CM - hm.col[2] * PALM_Z_OFFSET_CM

        for side, grip, sh_p, sgn in (("Left", grip_l, sh_l, +1.0), ("Right", grip_r, sh_r, -1.0)):
            if pass_i > 0:
                el_pos = rpb.bone_world_mat(arm, f"{side}ForeArm").translation.copy()
                wr_cur = rpb.bone_world_mat(arm, f"{side}Hand").translation.copy()
                fa_vec = (wr_cur - el_pos).normalized()
                hy = fa_vec - bdir * fa_vec.dot(bdir)
                hy = hy.normalized() if hy.length > 0.20 else beam_fwd.copy()
                up_c = max(-0.56, min(0.48, hy.dot(beam_up)))
                fwd_c = math.sqrt(max(0.25, 1.0 - up_c * up_c))
                hy = (beam_fwd * fwd_c + beam_up * up_c).normalized()
                hz = bdir.cross(hy).normalized()
                hy = hz.cross(bdir).normalized()
                hand_rot_map[side] = make_ortho_mat(bdir, hy, hz)
                wr_map[side] = grip - hy * PALM_Y_OFFSET_CM - hz * PALM_Z_OFFSET_CM

            wr = wr_map[side]
            sh_to_wr = wr - sh_p
            if sh_to_wr.length > max_reach_cm:
                wr = sh_p + sh_to_wr.normalized() * max_reach_cm
                wr_map[side] = wr
            # Place elbow pole DIRECTLY behind the wrist along -beam_fwd (zero chicken-wing lateral offset -> zero sideways wrist kink!)
            pole = wr - beam_fwd * 42.0 + bdir * (sgn * elbow_flare_cm) - Vector((0.0, 0.0, elbow_drop_cm))

            rpb.solve_two_bone_ik(arm, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", wr, pole)
            bpy.context.view_layer.update()
            if max_forearm_twist_deg < 180.0:
                # Anatomical 1-DOF elbow hinge: keep ForeArm axial twist strictly <= max_forearm_twist_deg
                # so elbow skin NEVER candy-wrappers; apply_6_twists distributes full pronation smoothly
                # across ForeArmTwist02 (38%) -> ForeArmTwist01 (78%) -> Hand (100%)!
                align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hand_rot_map[side].col[2].normalized(), strength=0.30)
                bpy.context.view_layer.update()
                pb_fa = arm.pose.bones[f"{side}ForeArm"]
                pb_fa.rotation_mode = "QUATERNION"
                q_fa_sw, fa_tw = decompose_swing_twist_y(pb_fa.rotation_quaternion)
                fa_lim = math.radians(max_forearm_twist_deg)
                fa_tw_c = max(-fa_lim, min(fa_lim, fa_tw))
                pb_fa.rotation_quaternion = (q_fa_sw @ Quaternion((0.0, 1.0, 0.0), fa_tw_c)).normalized()
                bpy.context.view_layer.update()
            else:
                align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hand_rot_map[side].col[2].normalized(), strength=0.92)
                bpy.context.view_layer.update()
            hm_after = rpb.bone_world_mat(arm, f"{side}Hand")
            new_hm = hand_rot_map[side].to_4x4()
            new_hm.translation = hm_after.translation.copy()
            rpb.set_bone_world_mat(arm, f"{side}Hand", new_hm)
        bpy.context.view_layer.update()

    return wr_map["Left"], wr_map["Right"], hand_rot_map["Left"], hand_rot_map["Right"]


def apply_6_twists(arm, lock_hands: bool = False) -> Tuple[float, float]:
    bpy.context.view_layer.update()
    for side in ("Left", "Right"):
        pb_u = arm.pose.bones[f"{side}Arm"]
        pb_utw = arm.pose.bones[f"{side}UpperArmTwist"]
        pb_u.rotation_mode = "QUATERNION"
        pb_utw.rotation_mode = "QUATERNION"
        q_sw, u_tw = decompose_swing_twist_y(pb_u.rotation_quaternion)
        u_tw_c = max(math.radians(-68.0), min(math.radians(68.0), u_tw))
        pb_u.rotation_quaternion = (q_sw @ Quaternion((0.0, 1.0, 0.0), u_tw_c)).normalized()
        pb_utw.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), -0.55 * u_tw_c)

    max_sw_deg, max_rel_tw_deg = 0.0, 0.0
    for side in ("Left", "Right"):
        pb_h = arm.pose.bones[f"{side}Hand"]
        pb_lt2 = arm.pose.bones[f"{side}ForeArmTwist02"]
        pb_lt1 = arm.pose.bones[f"{side}ForeArmTwist01"]
        for pb in (pb_h, pb_lt2, pb_lt1):
            pb.rotation_mode = "QUATERNION"

        q_sw, tw_rad = decompose_swing_twist_y(pb_h.rotation_quaternion)
        if lock_hands:
            tw_c = max(math.radians(-110.0), min(math.radians(110.0), tw_rad))
            pb_lt2.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), 0.38 * tw_c)
            pb_lt1.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), 0.78 * tw_c)
            _, sw_ang = q_sw.to_axis_angle()
            max_sw_deg = max(max_sw_deg, math.degrees(sw_ang))
            max_rel_tw_deg = max(max_rel_tw_deg, math.degrees(abs(tw_c - 0.78 * tw_c)))
            continue

        tw_c = max(math.radians(-70.0), min(math.radians(70.0), tw_rad))
        pb_lt2.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), 0.38 * tw_c)
        pb_lt1.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), 0.78 * tw_c)
        sw_axis, sw_ang = q_sw.to_axis_angle()
        if sw_ang > 1e-6 and sw_axis.length > 1e-6:
            rot_v = sw_axis.normalized() * sw_ang
            rx = max(math.radians(-28.0), min(math.radians(28.0), rot_v.x))
            rz = max(math.radians(-18.0), min(math.radians(18.0), rot_v.z))
            rv = Vector((rx, 0.0, rz))
            rv_len = min(rv.length, math.radians(28.0))
            q_sw_clean = Quaternion(rv.normalized(), rv_len) if rv_len > 1e-6 else Quaternion((1, 0, 0, 0))
            sw_deg = math.degrees(rv_len)
        else:
            q_sw_clean = Quaternion((1.0, 0.0, 0.0, 0.0))
            sw_deg = 0.0
        pb_h.rotation_quaternion = (q_sw_clean @ Quaternion((0.0, 1.0, 0.0), tw_c)).normalized()
        max_sw_deg = max(max_sw_deg, sw_deg)
        max_rel_tw_deg = max(max_rel_tw_deg, math.degrees(abs(tw_c - 0.78 * tw_c)))
    bpy.context.view_layer.update()
    return max_sw_deg, max_rel_tw_deg


def set_foot_and_toe_world(
    arm,
    side: str,
    ankle_pos: Vector,
    foot_pitch_deg: float,
    foot_yaw_deg: float,
    toe_bend_deg: float,
    rest_foot_rot: Matrix,
    rest_toe_rot: Matrix,
    knee_pole_world: Vector,
) -> None:
    u_name, l_name, f_name, t_name = f"{side}UpLeg", f"{side}Leg", f"{side}Foot", f"{side}ToeBase"
    rpb.solve_two_bone_ik(arm, u_name, l_name, f_name, ankle_pos, knee_pole_world)
    bpy.context.view_layer.update()

    hip_p = rpb.bone_world_mat(arm, u_name).translation
    kn_p = rpb.bone_world_mat(arm, l_name).translation
    an_p = rpb.bone_world_mat(arm, f_name).translation
    fwd_hint = ((kn_p - 0.5 * (hip_p + an_p)) + Vector((0.0, -18.0, 0.0))).normalized()
    align_bone_roll_to_z_hint(arm, u_name, fwd_hint, strength=0.75)
    rpb.solve_two_bone_ik(arm, u_name, l_name, f_name, ankle_pos, knee_pole_world)
    align_bone_roll_to_z_hint(arm, l_name, fwd_hint, strength=0.80)
    bpy.context.view_layer.update()

    # Strict 1-DOF knee hinge protection: prevent shin axial twist/pretzel distortion during deep sprint strides!
    pb_leg = arm.pose.bones[l_name]
    pb_leg.rotation_mode = "QUATERNION"
    q_lsw, l_tw = decompose_swing_twist_y(pb_leg.rotation_quaternion)
    l_lim = math.radians(8.0)
    pb_leg.rotation_quaternion = (q_lsw @ Quaternion((0.0, 1.0, 0.0), max(-l_lim, min(l_lim, l_tw)))).normalized()
    bpy.context.view_layer.update()

    q_yaw = Quaternion((0.0, 0.0, 1.0), math.radians(foot_yaw_deg))
    q_pitch = Quaternion((1.0, 0.0, 0.0), math.radians(-foot_pitch_deg))
    foot_rot = (q_yaw @ q_pitch).to_matrix() @ rest_foot_rot
    fm = foot_rot.to_4x4()
    fm.translation = rpb.bone_world_mat(arm, f_name).translation.copy()
    rpb.set_bone_world_mat(arm, f_name, fm)
    bpy.context.view_layer.update()

    q_toe = Quaternion((1.0, 0.0, 0.0), math.radians(-(foot_pitch_deg + toe_bend_deg)))
    toe_rot = (q_yaw @ q_toe).to_matrix() @ rest_toe_rot
    tm = toe_rot.to_4x4()
    tm.translation = rpb.bone_world_mat(arm, t_name).translation.copy()
    rpb.set_bone_world_mat(arm, t_name, tm)
    bpy.context.view_layer.update()


def level_grounded_feet_roll(arm, foot_rest_z: float) -> None:
    for side in ("Left", "Right"):
        f_name = f"{side}Foot"
        fm = rpb.bone_world_mat(arm, f_name)
        if fm.translation.z > foot_rest_z + 10.0:
            continue
        w = 1.0 - smoothstep01((fm.translation.z - (foot_rest_z + 2.0)) / 8.0)
        fx = fm.to_3x3().col[0].normalized()
        fy = fm.to_3x3().col[1].normalized()
        roll_rad = math.asin(max(-0.85, min(0.85, fx.z)))
        if abs(roll_rad) > math.radians(2.5):
            fwd_h = Vector((fy.x, fy.y, 0.0))
            if fwd_h.length > 0.2:
                rpb.rotate_bone_world(arm, f_name, Quaternion(fwd_h.normalized(), -roll_rad * 0.88 * w))
    bpy.context.view_layer.update()


def load_smpl_tracks(npz_path: Path, T_dst: int, fps: int, is_loop: bool, knots: List[Tuple[float, float]] | None = None,
                     auto_walk_cycle: bool = False, cycle_min: int = 32, cycle_max: int = 72) -> Tuple[np.ndarray, np.ndarray]:
    data = dict(np.load(str(npz_path), allow_pickle=True))
    poses = np.asarray(data["poses"], dtype=np.float64)
    trans = np.asarray(data["trans"], dtype=np.float64)
    joints3d = np.asarray(data["joints3d"], dtype=np.float64) if "joints3d" in data else None

    if auto_walk_cycle and joints3d is not None:
        T = joints3d.shape[0]
        hi, lo = min(T - 1, cycle_max), min(min(T - 1, cycle_max) - 1, cycle_min)
        rel = joints3d[:, [4, 5, 7, 8], :] - joints3d[:, [0], :]
        vel = np.diff(rel, axis=0, prepend=rel[0:1])
        best_t, best_err = hi, 1e9
        for t in range(lo, hi + 1):
            err = float(np.linalg.norm(rel[t] - rel[0])) + 1.8 * float(np.linalg.norm(vel[t] - vel[0]))
            if err < best_err:
                best_err, best_t = err, t
        poses, trans = poses[:best_t + 1], trans[:best_t + 1]

    T_src = poses.shape[0]
    poses = poses.reshape(T_src, -1, 3)[:, :22, :]
    R_local = rpb.axis_angle_to_rotmat(poses)
    R_smpl_g = np.zeros_like(R_local)
    for t in range(T_src):
        for j in range(22):
            p = rpb.SMPLH_PARENTS[j]
            R_smpl_g[t, j] = R_local[t, j] if p < 0 else (R_smpl_g[t, p] @ R_local[t, j])

    C_yup_to_zup = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    R_zup = np.einsum("ab,tjbc,cd->tjad", C_yup_to_zup, R_smpl_g, C_yup_to_zup.T)
    trans_z = (C_yup_to_zup @ trans.T).T

    if auto_walk_cycle:
        fwds = np.array([R_zup[t, 0] @ np.array([0.0, -1.0, 0.0]) for t in range(T_src)])
        mean_f = np.mean(fwds[:, :2], axis=0)
        yaw0 = math.atan2(float(mean_f[0]), float(-mean_f[1]))
    else:
        fwd0 = R_zup[0, 0] @ np.array([0.0, -1.0, 0.0])
        yaw0 = math.atan2(float(fwd0[0]), float(-fwd0[1]))
    cy, sy = math.cos(-yaw0), math.sin(-yaw0)
    Rz_align = np.array([[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    R_zup = np.einsum("ab,tjbc->tjac", Rz_align, R_zup)
    trans_z = (Rz_align @ (trans_z - trans_z[0:1]).T).T

    if auto_walk_cycle:
        u_lin = np.linspace(0.0, 1.0, T_src)[:, None]
        trans_z[:, :2] -= (trans_z[0:1, :2] + u_lin * (trans_z[-1:, :2] - trans_z[0:1, :2]))
        trans_z[:, :2] -= np.mean(trans_z[:, :2], axis=0, keepdims=True)

    Q_src = rpb.rotmat_to_quat_wxyz(R_zup)
    for j in range(22):
        for t in range(1, T_src):
            if np.dot(Q_src[t, j], Q_src[t - 1, j]) < 0.0:
                Q_src[t, j] = -Q_src[t, j]

    Q_60 = np.zeros((T_dst, 22, 4), dtype=np.float64)
    trans_60 = np.zeros((T_dst, 3), dtype=np.float64)
    for t in range(T_dst):
        u_dst = t / max(1.0, float(T_dst - 1))
        u_src = piecewise_time_warp(u_dst, knots) if knots else u_dst
        f_idx = min(T_src - 1.00001, max(0.0, u_src * (T_src - 1)))
        i0 = int(math.floor(f_idx))
        i1 = min(i0 + 1, T_src - 1)
        w = f_idx - i0
        for j in range(22):
            q0 = Quaternion(Q_src[i0, j].tolist())
            q1 = Quaternion(Q_src[i1, j].tolist())
            if q0.dot(q1) < 0.0:
                q1 = -q1
            qb = q0.slerp(q1, w).normalized()
            Q_60[t, j] = [qb.w, qb.x, qb.y, qb.z]
        trans_60[t] = (1.0 - w) * trans_z[i0] + w * trans_z[i1]

    for j_idx, freq, zeta in ((3, 5.2, 0.85), (6, 4.8, 0.84), (9, 4.4, 0.82), (12, 4.0, 0.78), (15, 3.6, 0.76)):
        Q_60[:, j_idx, :] = rpb.apply_second_order_spring(Q_60[:, j_idx, :], float(fps), freq, zeta)

    if is_loop:
        Q_60, trans_60 = rpb.close_seamless_loop(Q_60, trans_60, 14)
    return rpb.quat_to_rotmat(Q_60), trans_60


def spring_filter_vec3(arr: np.ndarray, fps: float, freq_hz: float = 3.0, zeta: float = 0.72, is_loop: bool = False) -> np.ndarray:
    """2nd-order mass-spring-damper for 18 kg timber beam secondary inertia (lags naturally behind footsteps & breath!)."""
    T = arr.shape[0]
    src = np.concatenate([arr[:-1], arr[:-1], arr], axis=0) if is_loop else arr
    dt = 1.0 / fps
    w = 2.0 * math.pi * freq_hz
    y = src[0].copy()
    v = np.zeros(3, dtype=np.float64)
    out = np.zeros_like(src)
    for t in range(src.shape[0]):
        a = (w * w) * (src[t] - y) - 2.0 * zeta * w * v
        v += a * dt
        y += v * dt
        out[t] = y
    if is_loop:
        seg = out[-T:].copy()
        # Close loop exact
        seg[-1] = seg[0]
        return seg
    return out


def apply_smpl_frame(arm, R_frame: np.ndarray, tr_cm: Vector, bone_map: Dict[str, str], tpose_rot: Dict[str, Matrix],
                     rest_pos: Dict[str, Vector], joints_list: List[int]) -> None:
    for j in joints_list:
        sname = rpb.SMPLH_BODY_NAMES[j]
        rn = bone_map.get(sname)
        if not rn or rn not in arm.pose.bones:
            continue
        R_world = Matrix(R_frame[j].tolist()) @ tpose_rot[rn]
        wm = R_world.to_4x4()
        wm.translation = (rest_pos[rn] + tr_cm) if j == 0 else rpb.bone_world_mat(arm, rn).translation
        rpb.set_bone_world_mat(arm, rn, wm)
        bpy.context.view_layer.update()


def solve_hybrid_heavy_walk_frame(
    arm,
    u: float,
    dur_s: float,
    walk_speed: float,
    is_armed: bool,
    R_neural_frame: np.ndarray,
    bone_map: Dict[str, str],
    tpose_rot: Dict[str, Matrix],
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
    beam_target_c: Vector | None = None,
    beam_target_d: Vector | None = None,
) -> None:
    """V5 HYBRID NEURAL + HEAVY-IMPACT 2-BONE LEG IK WALK!
    Combines REAL organic spine/head/shoulder lumbering from Colab ForemanZombie neural walk
    with ASYMMETRIC heavy-impact weight drop (fast impact drop after heel-strike, slow muscular heave!)
    and exact +165 / +225 cm/s flat-sole zero-slide 2-Bone Leg IK!
    """
    two_pi = 2.0 * math.pi
    stance_frac = 0.58 if is_armed else 0.50
    stance_travel = walk_speed * stance_frac * dur_s
    foot_rest_z = rest_pos["LeftFoot"].z
    toe_len_y = 15.5
    y_hip_ref = rest_pos["Hips"].y
    y_strike = y_hip_ref - stance_travel * 0.44
    y_toeoff = y_strike + stance_travel

    # Asymmetric heavy-giant vertical weight curve: drops FAST right after heel-strike (weight slams down!),
    # then heaves UP slowly and heavily over the planted leg! (Far more alive than a sterile cosine!)
    ph2 = (2.0 * u) % 1.0  # 0.0 = heel-strike, 0.14 = impact trough, 0.58 = heavy peak heave
    if ph2 < 0.16:
        drop_u = smootherstep01(ph2 / 0.16)
        bob_norm = 0.35 - 1.35 * drop_u  # plunges from +0.35 -> -1.00 right on impact!
    elif ph2 < 0.62:
        rise_u = smoothstep01((ph2 - 0.16) / 0.46)
        bob_norm = -1.00 + 2.00 * rise_u  # heavy muscular heave up to +1.00!
    else:
        fall_u = smoothstep01((ph2 - 0.62) / 0.38)
        bob_norm = 1.00 - 0.65 * fall_u   # begins falling into next strike (+0.35)!

    pelv_drop = 11.5 if is_armed else 15.0
    bob_amp   = 5.6 if is_armed else 7.6
    lat_amp   = 5.5 if is_armed else 5.8
    hip_yaw   = 7.5 if is_armed else 12.0
    hip_roll  = 3.4 if is_armed else 4.8
    fwd_lean  = 11.5 if is_armed else 18.0

    # Natural lateral weight transfer over planted leg + subtle impact forward-back inertia
    lat_x = lat_amp * math.sin(two_pi * (u - 0.04))
    surge_y = -2.8 * math.sin(two_pi * 2.0 * (u - 0.08))
    pelv_pos = Vector((lat_x, y_hip_ref + surge_y, rest_pos["Hips"].z - pelv_drop + bob_amp * bob_norm))

    yaw_h = -hip_yaw * math.cos(two_pi * u)
    roll_h = -hip_roll * math.sin(two_pi * u)
    pelv_rot = Euler((math.radians(fwd_lean * 0.35), math.radians(roll_h), math.radians(yaw_h)), "XYZ").to_matrix() @ rest_rot["Hips"]
    pm = pelv_rot.to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)
    bpy.context.view_layer.update()

    # Blend 48% REAL ORGANIC NEURAL upper-body (Spine/Neck/Head/Shoulders from ForemanZombie Colab walk!)
    # with grounded forward hunch & counter-yaw -> genuine breathing/lumbering life, zero robot stiffness!
    sp_pitch_base = (fwd_lean * 0.25) + (2.4 if is_armed else 3.2) * (-bob_norm)
    sp_yaw_base = -yaw_h * 0.36
    sp_roll_base = -roll_h * 0.35
    for j_smpl, rn, n_blend in ((3, "Spine02", 0.42), (6, "Spine01", 0.48), (9, "Spine", 0.50), (12, "neck", 0.45), (15, "Head", 0.45)):
        # Compute neural relative rotation cleanly
        R_n_w = Matrix(R_neural_frame[j_smpl].tolist()) @ tpose_rot[rn]
        wm_n = R_n_w.to_4x4()
        wm_n.translation = rpb.bone_world_mat(arm, rn).translation
        rpb.set_bone_world_mat(arm, rn, wm_n)
        q_neural_loc = arm.pose.bones[rn].rotation_quaternion.copy()

        if rn in ("Spine02", "Spine01", "Spine"):
            q_base = Euler((math.radians(sp_pitch_base), math.radians(sp_yaw_base), math.radians(sp_roll_base)), "XYZ").to_quaternion()
        elif rn == "neck":
            q_base = Euler((math.radians(-fwd_lean * 0.28), 0.0, 0.0), "XYZ").to_quaternion()
        else:
            q_base = Euler((math.radians(-fwd_lean * 0.42), math.radians(-yaw_h * 0.22), 0.0), "XYZ").to_quaternion()
        arm.pose.bones[rn].rotation_quaternion = q_base.slerp(clamp_quat_angle(q_neural_loc, 16.0), n_blend).normalized()
        bpy.context.view_layer.update()

    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        pb_sh = arm.pose.bones[f"{side}Shoulder"]
        sh_sw = (4.2 if is_armed else 8.5) * math.cos(two_pi * u) * sgn
        pb_sh.rotation_quaternion = Euler((0.0, math.radians(sh_sw), math.radians(sgn * 1.5 * bob_norm)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # Exact constant-velocity flat-sole 2-Bone Leg IK (ZERO ice-skating, ZERO ankle roll!)
    stance_x = 28.5 if is_armed else 27.0
    swing_lift = 19.0 if is_armed else 27.5
    toeoff_deg = 23.0 if is_armed else 31.0

    for side, sgn, phase_off in (("Left", 1.0, 0.0), ("Right", -1.0, 0.5)):
        ph = (u + phase_off) % 1.0
        foot_yaw = sgn * 3.5

        if ph < stance_frac:
            s = ph / stance_frac
            y_flat = y_strike + stance_travel * s
            if s < 0.14:
                k_hs = smootherstep01(s / 0.14)
                f_pitch = 12.0 * (1.0 - k_hs)
                t_bend = -f_pitch * 0.35
                z_ank = foot_rest_z + 1.3 * (1.0 - k_hs)
                y_ank = y_flat
            elif s < 0.72:
                f_pitch, t_bend, z_ank, y_ank = 0.0, 0.0, foot_rest_z, y_flat
            else:
                k_to = smootherstep01((s - 0.72) / 0.28)
                f_pitch = -toeoff_deg * k_to
                t_bend = -f_pitch
                th = math.radians(-f_pitch)
                z_ank = foot_rest_z + toe_len_y * math.sin(th)
                y_ank = y_flat + toe_len_y * (1.0 - math.cos(th)) * 0.35
            x_ank = sgn * stance_x
        else:
            sw = (ph - stance_frac) / (1.0 - stance_frac)
            s_fwd = 0.5 * (1.0 - math.cos(math.pi * sw))
            th0 = math.radians(toeoff_deg)
            y_start = y_toeoff + toe_len_y * (1.0 - math.cos(th0)) * 0.35
            z_start = foot_rest_z + toe_len_y * math.sin(th0)
            y_ank = y_start + (y_strike - y_start) * s_fwd
            arc = math.sin(math.pi * (sw ** 0.85)) ** 1.15
            z_ank = z_start * (1.0 - sw) + (foot_rest_z + 1.3) * sw + swing_lift * arc
            x_ank = sgn * (stance_x + 2.5 * math.sin(math.pi * sw))
            if sw < 0.35:
                k = smootherstep01(sw / 0.35)
                f_pitch = -toeoff_deg * (1.0 - k) - 8.0 * k
                t_bend = toeoff_deg * (1.0 - k)
            else:
                k = smootherstep01((sw - 0.35) / 0.65)
                f_pitch = -8.0 * (1.0 - k) + 12.0 * k
                t_bend = -4.2 * k

        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        knee_pole = Vector((sgn * (stance_x + 5.5), 0.5 * (hip_p.y + y_ank) - 56.0, 0.5 * (hip_p.z + z_ank) + 6.0))
        set_foot_and_toe_world(
            arm, side, Vector((x_ank, y_ank, z_ank)), f_pitch, foot_yaw, t_bend,
            rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], knee_pole,
        )

    # Arms: Spring-lagged natural diagonal timber carry (Armed) vs heavy hulking arm-pump (Unarmed)
    if is_armed and beam_target_c is not None and beam_target_d is not None:
        solve_two_hand_beam_pose_v7(
            arm, beam_target_c, beam_target_d,
            span_cm=90.0,
            min_chest_fwd_cm=49.0,
            max_reach_cm=65.5,
            elbow_flare_cm=14.0,
            elbow_drop_cm=16.0,
            min_z_below_sh=20.0,
            max_forearm_twist_deg=14.0,
        )
    else:
        sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
        sh_r = rpb.bone_world_mat(arm, "RightArm").translation
        for side, sgn, phase_off in (("Left", 1.0, 0.5), ("Right", -1.0, 0.0)):
            ph = (u + phase_off) % 1.0
            swing = math.cos(two_pi * (ph - 0.06))  # 0.06 phase lag behind legs for heavy arm mass!
            sh = sh_l if side == "Left" else sh_r
            hand_tgt = sh + Vector((sgn * (14.0 - 4.5 * swing), -20.0 - 28.0 * swing, -42.0 + 14.0 * swing))
            pole = sh + Vector((sgn * 34.0, 28.0 - 12.0 * swing, -20.0))
            solve_arm_ik_with_hand_mat(arm, side, hand_tgt, None, pole)
            fa_m = rpb.bone_world_mat(arm, f"{side}ForeArm")
            fa_y = fa_m.to_3x3().col[1].normalized()
            palm_in = Vector((-sgn * 0.85, -0.35, -0.35)).normalized()
            hz = (palm_in - fa_y * palm_in.dot(fa_y)).normalized()
            hx = fa_y.cross(hz).normalized()
            hz = hx.cross(fa_y).normalized()
            align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hz, strength=0.68)
            bpy.context.view_layer.update()
            hm = rpb.bone_world_mat(arm, f"{side}Hand")
            nm = make_ortho_mat(hx, fa_y, hz).to_4x4()
            nm.translation = hm.translation.copy()
            rpb.set_bone_world_mat(arm, f"{side}Hand", nm)


def solve_beam_break_unified_frame(
    arm,
    u: float,
    t_sec: float,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
    snap_state: Dict[str, Any],
) -> bool:
    """V6 OVER-THE-KNEE TIMBER CRACK + REAL WHIP-FLING `BeamBreak` (2.60s, Snap=0.62s, Fling=1.54s)!

    Fixes every flaw found in the 30-frame UE 5.8 D3D12 forensic audit:
      1. REAL PHYSICAL LEVERAGE (0.00 -> 0.62s): Hoists 168 cm timber HIGH (Z~160 cm) while driving Right
         knee HIGH UP (Left boot planted rock-solid!), then SLAMS the timber violently downward onto his
         raised Right knee (0.44 -> 0.62s) -> explosive V-snap recoil right over the kneecap!
      2. DYNAMIC STOMP & POWER RIP (0.62 -> 1.06s): Right boot stomps back down into a wide power stance
         with knee-catch weight drop as chest heaves upright roaring and both arms rip wide (bent muscular
         elbows below shoulders -> ZERO twisted biceps, ZERO cheerleader freeze!).
      3. TRUE INWARD-COIL -> HIGH-VELOCITY OUTWARD-FORWARD WHIP THROW (1.06 -> 1.54s -> 1.72s):
         Arms coil tight inward-up across shoulders (1.06 -> 1.32s), then WHIP explosively outward-forward
         at peak velocity right across release (t=1.54s) -> natural downward follow-through (ZERO T-pose!)
         straight into enraged Phase-2 brawler fists!
      4. 0.00 deg C2 wrist continuity across snap (t=0.62s) & natural hammer-grip palm orientation!
    """
    u_hoist  = 0.44 / 2.60   # 0.169 — peak hoist + high right knee chamber
    u_snap   = 0.62 / 2.60   # 0.238 — EXACT OVER-THE-KNEE CRACK IMPACT!
    u_vsnap  = 0.74 / 2.60   # 0.285 — instant V-bend recoil past knee
    u_stomp  = 0.88 / 2.60   # 0.338 — right boot slams flat onto floor
    u_rip    = 1.06 / 2.60   # 0.408 — wide muscular rip roar (NO cheerleader Y-hold!)
    u_coil   = 1.32 / 2.60   # 0.508 — deep inward-up throw windup
    u_rel    = 1.54 / 2.60   # 0.592 — EXACT HIGH-VELOCITY OUTWARD-FORWARD RELEASE!
    u_follow = 1.72 / 2.60   # 0.662 — fast heavy downward-inward follow-through (ZERO T-pose!)

    w_hoist  = bump(u, 0.00, u_hoist, u_snap + 0.01)
    w_crack  = bump(u, u_hoist, u_snap + 0.02, u_stomp)
    w_stomp  = bump(u, u_vsnap, u_stomp, u_rip + 0.04)
    w_rip    = bump(u, u_stomp - 0.04, u_rip, u_coil)
    w_coil   = bump(u, u_rip, u_coil, u_rel)
    w_throw  = bump(u, u_coil, u_rel + 0.02, u_follow + 0.06)
    w_settle = smootherstep01((u - u_follow) / max(1e-4, 1.0 - u_follow))

    # 1) Unified Full-Body Pelvis Drive (shifts over Left support leg during knee-lift -> crunches into crack ->
    #    absorbs heavy right-boot stomp -> tall roar -> coils for throw -> lunges into whip-fling -> enraged stance!)
    w_knee_up = plateau(u, 0.06, u_hoist, u_snap + 0.02, u_stomp)
    px = +10.5 * w_knee_up - 3.5 * w_stomp
    dy = +9.0 * w_hoist - 10.0 * w_crack - 4.0 * w_stomp + 5.0 * w_rip + 7.0 * w_coil - 15.0 * w_throw - 4.0 * w_settle
    dz = +3.5 * w_hoist - 11.0 * w_crack - 15.0 * w_stomp + 4.0 * w_rip - 11.0 * w_coil - 14.0 * w_throw - 10.0 * w_settle
    pelv_pos = rest_pos["Hips"] + Vector((px, dy, dz))

    p_pitch = -6.0 * w_hoist + 14.0 * w_crack + 8.0 * w_stomp - 6.0 * w_rip + 4.0 * w_coil + 12.0 * w_throw + 7.0 * w_settle
    p_roll  = -5.0 * w_knee_up + 3.0 * w_stomp
    p_yaw   = +8.0 * w_hoist - 10.0 * w_crack + 4.0 * w_stomp
    pm = (Euler((math.radians(p_pitch), math.radians(p_roll), math.radians(p_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    # 2) Unified Spine, Neck, Head & Shoulders (100% physically coupled to knee-crack, roar & whip-throw!)
    sp_pitch = -4.5 * w_hoist + 9.5 * w_crack + 4.5 * w_stomp - 5.5 * w_rip + 2.0 * w_coil + 8.5 * w_throw + 5.0 * w_settle
    sp_yaw   = +3.0 * w_hoist - 4.0 * w_crack
    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler((math.radians(sp_pitch), math.radians(sp_yaw), 0.0), "XYZ").to_quaternion()
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(+3.0 * w_crack - 5.0 * w_rip - 3.0 * w_settle), 0.0, 0.0), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(+9.0 * w_crack - 13.0 * w_rip + 5.0 * w_coil - 5.0 * w_throw - 6.0 * w_settle), 0.0, 0.0), "XYZ").to_quaternion()

    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        # Lift shoulders on hoist -> crunch forward-down on knee-crack -> heave back on rip -> coil in -> whip out!
        sh_y = sgn * (4.0 * w_hoist - 8.0 * w_crack + 9.0 * w_rip - 9.0 * w_coil + 7.0 * w_throw)
        sh_z = sgn * (-7.0 * w_hoist + 8.0 * w_crack - 5.0 * w_rip - 6.0 * w_coil + 6.0 * w_throw)
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # 3) UNIFIED DYNAMIC LEGS: Left boot planted rock-solid; Right leg chambers HIGH KNEE -> STOMPS DOWN!
    foot_rest_z = rest_pos["LeftFoot"].z
    l_anc = Vector((+30.0, +4.0, foot_rest_z))
    hip_l = rpb.bone_world_mat(arm, "LeftUpLeg").translation
    kp_l = Vector((+36.0, 0.5 * (hip_l.y + l_anc.y) - 56.0, 0.5 * (hip_l.z + l_anc.z) + 4.0))
    set_foot_and_toe_world(arm, "Left", l_anc, 0.0, +6.0, 0.0, rest_rot["LeftFoot"], rest_rot["LeftToeBase"], kp_l)

    # Right foot trajectory: floor -> high knee chamber (0.44s..0.64s) -> heavy stomp to wide stance (0.88s -> end)!
    r_floor_start = Vector((-30.0, +6.0, foot_rest_z))
    r_chamber     = Vector((-22.0, -26.0, foot_rest_z + 52.0))  # drives RightKnee high near horizontal (Z~114 cm)!
    r_crack_peak  = Vector((-20.0, -30.0, foot_rest_z + 56.0))  # drives RightKnee UP into timber at 0.62s!
    r_floor_wide  = Vector((-34.0, -12.0, foot_rest_z))         # wide heavy stomp stance!
    if u < u_hoist:
        k = smootherstep01(u / max(1e-4, u_hoist))
        r_anc = r_floor_start.lerp(r_chamber, k)
        r_pitch = -26.0 * k
    elif u < u_snap + 0.02:
        k = smootherstep01((u - u_hoist) / max(1e-4, (u_snap + 0.02) - u_hoist))
        r_anc = r_chamber.lerp(r_crack_peak, k)
        r_pitch = -26.0 - 4.0 * k
    elif u < u_stomp:
        k = smootherstep01((u - (u_snap + 0.02)) / max(1e-4, u_stomp - (u_snap + 0.02)))
        r_anc = r_crack_peak.lerp(r_floor_wide, k)
        r_pitch = -30.0 * (1.0 - k)
    else:
        r_anc = r_floor_wide
        r_pitch = 0.0

    hip_r = rpb.bone_world_mat(arm, "RightUpLeg").translation
    kp_r = Vector((-24.0, 0.5 * (hip_r.y + r_anc.y) - 68.0, 0.5 * (hip_r.z + r_anc.z) + 26.0 * w_knee_up + 4.0))
    set_foot_and_toe_world(arm, "Right", r_anc, r_pitch, -7.0, 0.0, rest_rot["RightFoot"], rest_rot["RightToeBase"], kp_r)
    bpy.context.view_layer.update()

    # 4) Arms & Timber Snap/Throw Choreography
    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation
    sh_mid = 0.5 * (sh_l + sh_r)
    knee_r = rpb.bone_world_mat(arm, "RightLeg").translation.copy()

    if u < u_snap:
        # Phase A (Hoist HIGH above raised knee) -> Phase B (Explosive downward SLAM onto raised Right knee!)
        bc_start = sh_mid + Vector((0.0, -54.0, -34.0))
        bc_hoist = sh_mid + Vector((-4.0, -52.0, -8.0))                # hoisted high near collarbone!
        bc_crack = Vector((knee_r.x + 8.0, min(sh_mid.y - 52.0, knee_r.y - 10.0), knee_r.z + 13.5))  # exact kiss on top of kneecap!
        if u < u_hoist:
            k = smootherstep01(u / max(1e-4, u_hoist))
            bc = bc_start.lerp(bc_hoist, k)
            bd = Vector((1.0, 0.05 * k, 0.14 * (1.0 - k) - 0.06 * k)).normalized()
        else:
            # Fast accelerating smash curve (k^1.75 -> explosive impact velocity right at t=0.62s!)
            k_lin = clamp01((u - u_hoist) / max(1e-4, u_snap - u_hoist))
            k = k_lin ** 1.65
            bc = bc_hoist.lerp(bc_crack, k)
            bd = Vector((1.0, 0.04 * (1.0 - k), -0.05 * (1.0 - k))).normalized()
        wr_l, wr_r, rot_l, rot_r = solve_two_hand_beam_pose(
            arm, bc, bd, span_cm=80.0, min_chest_fwd_cm=50.0, max_reach_cm=67.0, min_z_below_sh=6.0,
        )
        # Cache exact last pre-snap wrist poses (0.00 deg & 0.00 cm jump at t=0.62s!)
        snap_state["wr_l"] = wr_l.copy()
        snap_state["wr_r"] = wr_r.copy()
        snap_state["q_l"]  = rot_l.to_quaternion()
        snap_state["q_r"]  = rot_r.to_quaternion()
        return True

    # Post-snap continuous trajectory (0.62s -> 2.60s) starting EXACTLY from cached snap-on-knee wrists!
    s_l0 = snap_state.get("wr_l", sh_l + Vector((+4.0, -52.0, -36.0)))
    s_r0 = snap_state.get("wr_r", sh_r + Vector((-4.0, -52.0, -36.0)))
    q_l0 = snap_state.get("q_l", rpb.bone_world_mat(arm, "LeftHand").to_quaternion())
    q_r0 = snap_state.get("q_r", rpb.bone_world_mat(arm, "RightHand").to_quaternion())

    # Key post-snap hand waypoints (all muscular bent-elbow power positions — NO cheerleader Y, NO T-pose!)
    # 1) V-Snap recoil past knee (0.74s): hands punch DOWN & OUTWARD as beam snaps into a crisp V over knee!
    vsn_l  = sh_l + Vector((+24.0, -48.0, -46.0))
    vsn_r  = sh_r + Vector((-24.0, -48.0, -46.0))
    # 2) Wide muscular rip-roar (1.06s): elbows bent below shoulders, chest wide open, roaring!
    rip_l  = sh_l + Vector((+44.0, -32.0, -14.0))
    rip_r  = sh_r + Vector((-44.0, -32.0, -14.0))
    # 3) Clean inward-shoulder throw windup (1.32s): 100% clear of helmet & cheeks while loading big whip arc!
    coil_l = sh_l + Vector((+30.0, -34.0, +2.0))
    coil_r = sh_r + Vector((-30.0, -34.0, +2.0))
    # 4) Peak outward-forward whip-fling release (1.54s): explosive wide-forward whip at max velocity!
    rel_l  = sh_l + Vector((+58.0, -44.0, -10.0))
    rel_r  = sh_r + Vector((-58.0, -44.0, -10.0))
    # 5) Natural heavy downward momentum follow-through (1.72s): arms sweep cleanly DOWN past hips (ZERO T-pose!)
    fol_l  = sh_l + Vector((+34.0, -26.0, -46.0))
    fol_r  = sh_r + Vector((-34.0, -26.0, -46.0))
    # 6) Menacing Phase-2 enraged brawler settle (2.60s): matches UnarmedIdle seamlessly!
    enr_l  = sh_l + Vector((+15.0, -24.0, -45.0))
    enr_r  = sh_r + Vector((-15.0, -24.0, -45.0))

    if u < u_vsnap:
        # Instant snap breakaway (fast sqrt-like pop right out of impact!)
        k = smoothstep01((u - u_snap) / max(1e-4, u_vsnap - u_snap))
        lh_tgt, rh_tgt = s_l0.lerp(vsn_l, k), s_r0.lerp(vsn_r, k)
    elif u < u_rip:
        k = smootherstep01((u - u_vsnap) / max(1e-4, u_rip - u_vsnap))
        lh_tgt, rh_tgt = vsn_l.lerp(rip_l, k), vsn_r.lerp(rip_r, k)
    elif u < u_coil:
        k = smootherstep01((u - u_rip) / max(1e-4, u_coil - u_rip))
        lh_tgt, rh_tgt = rip_l.lerp(coil_l, k), rip_r.lerp(coil_r, k)
    elif u < u_rel:
        # Accelerating whip throw peaking right at release (u_rel = 1.54s!)
        k_lin = clamp01((u - u_coil) / max(1e-4, u_rel - u_coil))
        k = k_lin * k_lin * (2.2 - 1.2 * k_lin)  # fast acceleration into release!
        lh_tgt, rh_tgt = coil_l.lerp(rel_l, k), coil_r.lerp(rel_r, k)
    elif u < u_follow:
        # Smooth continuous momentum deceleration downward (NEVER freezes horizontally!)
        k = smoothstep01((u - u_rel) / max(1e-4, u_follow - u_rel))
        lh_tgt, rh_tgt = rel_l.lerp(fol_l, k), rel_r.lerp(fol_r, k)
    else:
        k = smootherstep01((u - u_follow) / max(1e-4, 1.0 - u_follow))
        lh_tgt, rh_tgt = fol_l.lerp(enr_l, k), fol_r.lerp(enr_r, k)

    # Natural muscular elbow poles (strictly below & behind shoulders -> ZERO twisted biceps!)
    for side, sgn, tgt, q0 in (("Left", 1.0, lh_tgt, q_l0), ("Right", -1.0, rh_tgt, q_r0)):
        sh = sh_l if side == "Left" else sh_r
        pole = Vector((sh.x + sgn * 32.0, sh.y + 38.0, min(sh.z - 26.0, tgt.z - 10.0)))
        rpb.solve_two_bone_ik(arm, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", tgt, pole)
        bpy.context.view_layer.update()

        fa_m = rpb.bone_world_mat(arm, f"{side}ForeArm")
        fa_y = fa_m.to_3x3().col[1].normalized()

        # Anatomically natural hammer/club grip orientation (100% mirror-symmetric, ZERO backward wrist kink!):
        # - At snap (u_snap): horizontal (+1, 0, 0), palm down-back -> exact match to q0!
        # - At V-snap (u_vsnap): sharp V-bend upward at center (+0.85, 0, -0.52*sgn -> jagged tips kick UP over knee!)
        # - At rip/coil/rel: diagonal inward-up club grip (+0.52, +0.25*sgn, -0.82*sgn) with palms facing INWARD-DOWN!
        # - After release (u > u_rel): natural inward-facing clenched fists matching UnarmedIdle!
        if u < u_vsnap:
            k = smoothstep01((u - u_snap) / max(1e-4, u_vsnap - u_snap))
            hx_des = Vector((1.0, 0.0, 0.0)).lerp(Vector((+0.78, 0.0, -0.63 * sgn)), k).normalized()
        elif u < u_rip:
            k = smootherstep01((u - u_vsnap) / max(1e-4, u_rip - u_vsnap))
            hx_des = Vector((+0.78, 0.0, -0.63 * sgn)).lerp(Vector((+0.55, +0.18 * sgn, -0.81 * sgn)), k).normalized()
        elif u < u_coil:
            k = smootherstep01((u - u_rip) / max(1e-4, u_coil - u_rip))
            hx_des = Vector((+0.55, +0.18 * sgn, -0.81 * sgn)).lerp(Vector((+0.42, -0.10 * sgn, -0.90 * sgn)), k).normalized()
        elif u < u_rel:
            k = smootherstep01((u - u_coil) / max(1e-4, u_rel - u_coil))
            hx_des = Vector((+0.42, -0.10 * sgn, -0.90 * sgn)).lerp(Vector((+0.50, +0.46 * sgn, -0.73 * sgn)), k).normalized()
        else:
            # Post-release unarmed fist orientation: palm smoothly faces inward toward thighs!
            k = smootherstep01((u - u_rel) / max(1e-4, 1.0 - u_rel))
            hx_des = Vector((+0.50, +0.46 * sgn, -0.73 * sgn)).lerp(Vector((+0.32, +0.10 * sgn, -0.94 * sgn)), k).normalized()

        hx = hx_des - fa_y * hx_des.dot(fa_y)
        hx = hx.normalized() if hx.length > 0.18 else Vector((1.0, 0.0, 0.0))
        hz = hx.cross(fa_y).normalized()
        hy = hz.cross(hx).normalized()
        q_nat = make_ortho_mat(hx, hy, hz).to_quaternion()

        # Seamless 5-frame C2 blend right out of snap -> 0.00 deg pop!
        k_blend = smootherstep01((u - u_snap) / 0.04)
        q_final = q0.slerp(q_nat, k_blend).normalized()
        rot_final = q_final.to_matrix()

        align_bone_roll_to_z_hint(arm, f"{side}ForeArm", rot_final.col[2].normalized(), strength=0.72)
        bpy.context.view_layer.update()
        hm = rpb.bone_world_mat(arm, f"{side}Hand")
        nm = rot_final.to_4x4()
        nm.translation = hm.translation.copy()
        rpb.set_bone_world_mat(arm, f"{side}Hand", nm)
    bpy.context.view_layer.update()
    return True


def solve_unarmed_slam_v6_frame(
    arm,
    u: float,
    t_sec: float,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
) -> bool:
    """V6 FULL-BODY DOUBLE-FIST OVERHEAD -> TRUE FLOOR-IMPACT `UnarmedSlam` (1.50s, Impact=0.72s..0.88s)!

    Replaces the lopsided waist-height air-punch (Z=87 cm) with a true earth-shattering heavyweight boss slam:
      1. Gather & spring-compress (0.00 -> 0.16s)
      2. Towering symmetric overhead double-fist raise (Z~224 cm!) + Left-boot forward lunge windup (0.16 -> 0.50s)
      3. Explosive 0.22s accelerating power-squat smash driving BOTH fists ALL THE WAY INTO THE FLOOR
         (wrists Z~24 cm, knuckles flush at Z=0..4 cm @ X_ue=+105 cm dead-center on SlamOrigin!) (0.50 -> 0.72s)
      4. Visceral 0.16s crater impact hitstop with subtle muscular shock tremor (0.72 -> 0.88s)
      5. Weighty muscular heave back upright to enraged Phase-2 brawler stance (0.88 -> 1.50s)
    """
    u_gather = 0.16 / 1.50   # 0.107
    u_apex   = 0.48 / 1.50   # 0.320 — towering overhead double-fist telegraph!
    u_impact = 0.72 / 1.50   # 0.480 — EXACT FLOOR-CRUSH IMPACT!
    u_hold   = 0.88 / 1.50   # 0.587 — end of 0.16s crater hitstop
    u_rise   = 1.24 / 1.50   # 0.827 — upright heave

    w_gath = bump(u, 0.00, u_gather, u_apex)
    w_apex = bump(u, u_gather, u_apex, u_impact)
    # Sharp accelerating curve into impact, flat plateau across hitstop [0.72..0.88s], heavy rise out!
    if u < u_apex:
        w_slam = 0.0
    elif u < u_impact:
        k_in = clamp01((u - u_apex) / max(1e-4, u_impact - u_apex))
        w_slam = k_in ** 2.15  # slow apex hang-time -> blazing smash into floor!
    elif u <= u_hold:
        w_slam = 1.0
    else:
        w_slam = 1.0 - smootherstep01((u - u_hold) / max(1e-4, 1.0 - u_hold))

    shudder = math.sin((t_sec - 0.72) * 145.0) * math.exp(-max(0.0, t_sec - 0.72) * 10.0) if (u_impact <= u <= u_hold + 0.04) else 0.0

    # 1) Unified Full-Body Pelvis: dip gather -> tall rear-back apex -> DEEP ATHLETIC SQUAT SLAM (-55 cm!) -> heavy rise!
    dz = -9.0 * (1.0 - w_apex - w_slam) - 10.0 * w_gath + 5.0 * w_apex - 55.0 * w_slam + 1.4 * shudder
    dy = +6.0 * w_gath + 10.0 * w_apex - 28.0 * w_slam - 2.0 * (1.0 - w_slam)
    pelv_pos = rest_pos["Hips"] + Vector((0.0, dy, dz))

    p_pitch = +6.0 * (1.0 - w_apex - w_slam) + 8.0 * w_gath - 12.0 * w_apex + 34.0 * w_slam + 1.5 * shudder
    pm = (Euler((math.radians(p_pitch), 0.0, 0.0), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    # 2) Unified Spine, Neck, Head & Shoulders: arch back roaring at apex -> violent forward-down crunch into floor!
    sp_pitch = +3.0 * (1.0 - w_apex - w_slam) + 4.0 * w_gath - 6.5 * w_apex + 16.5 * w_slam + 0.8 * shudder
    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler((math.radians(sp_pitch), 0.0, 0.0), "XYZ").to_quaternion()
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(-6.0 * w_apex + 4.0 * w_slam), 0.0, 0.0), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(-16.0 * w_apex + 12.0 * w_slam - 4.0 * (1.0 - w_slam)), 0.0, 0.0), "XYZ").to_quaternion()

    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        # Shoulders elevate high on overhead raise -> drive forward-down hard into floor impact!
        sh_y = sgn * (4.0 * w_apex - 11.0 * w_slam)
        sh_z = sgn * (-14.0 * w_apex + 12.0 * w_slam)
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # 3) Dynamic 2-Bone Leg IK: Right foot braces wide back; Left foot steps powerfully FORWARD into slam lunge!
    foot_rest_z = rest_pos["LeftFoot"].z
    r_start = Vector((-28.0, +4.0, foot_rest_z))
    r_brace = Vector((-34.0, +20.0, foot_rest_z))
    if u < u_apex:
        k = smootherstep01(u / max(1e-4, u_apex))
        r_anc = r_start.lerp(r_brace, k)
    elif u < u_hold:
        r_anc = r_brace
    else:
        k = smootherstep01((u - u_hold) / max(1e-4, 1.0 - u_hold))
        r_anc = r_brace.lerp(r_start, k)

    l_start = Vector((+28.0, -4.0, foot_rest_z))
    l_lunge = Vector((+34.0, -34.0, foot_rest_z))
    if u < u_gather:
        l_anc, l_pitch = l_start, 0.0
    elif u < u_impact:
        # Left foot lifts cleanly & stomps forward into deep front lunge right as fists smash down!
        k = smootherstep01((u - u_gather) / max(1e-4, u_impact - u_gather))
        l_anc = l_start.lerp(l_lunge, k)
        l_anc.z = foot_rest_z + 18.0 * math.sin(math.pi * k)
        l_pitch = -14.0 * math.sin(math.pi * k)
    elif u < u_hold + 0.06:
        l_anc, l_pitch = l_lunge, 0.0
    else:
        k = smootherstep01((u - (u_hold + 0.06)) / max(1e-4, 1.0 - (u_hold + 0.06)))
        l_anc = l_lunge.lerp(l_start, k)
        l_anc.z = foot_rest_z + 10.0 * math.sin(math.pi * k)
        l_pitch = -8.0 * math.sin(math.pi * k)

    for side, sgn, anc, fp in (("Left", 1.0, l_anc, l_pitch), ("Right", -1.0, r_anc, 0.0)):
        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        kp = Vector((sgn * (36.0 + 10.0 * w_slam), 0.5 * (hip_p.y + anc.y) - 62.0, 0.5 * (hip_p.z + anc.z) + 6.0))
        set_foot_and_toe_world(arm, side, anc, fp, sgn * 7.0, 0.0, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
    bpy.context.view_layer.update()

    # 4) SYMMETRIC DOUBLE-FIST OVERHEAD -> TRUE FLOOR-IMPACT ARMS!
    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation
    sh_mid = 0.5 * (sh_l + sh_r)

    for side, sgn, sh in (("Left", 1.0, sh_l), ("Right", -1.0, sh_r)):
        p_idle  = sh + Vector((sgn * 15.0, -22.0, -45.0))
        p_gath  = sh + Vector((sgn * 24.0, -10.0, -46.0))
        p_apex  = sh + Vector((sgn * 14.0, -20.0, +52.0))         # Towering twin-fists Z~225 cm!
        # EXACT FLOOR-CONTACT SLAM: wrist at Z=17 cm -> curled rage_fist knuckles smash FLUSH at Z=0..3 cm on floor @ X_ue=+96 cm!
        p_floor = Vector((sgn * 25.0, min(sh_mid.y - 16.0, -94.0), 17.5 + 1.0 * shudder))
        p_drag  = sh + Vector((sgn * 22.0, -34.0, -48.0))

        if u < u_gather:
            k = smootherstep01(u / max(1e-4, u_gather))
            tgt = p_idle.lerp(p_gath, k)
            pole = sh + Vector((sgn * 36.0, +28.0, -24.0))
        elif u < u_apex:
            k = smootherstep01((u - u_gather) / max(1e-4, u_apex - u_gather))
            # Wide sweeping upward power arc (hands swing slightly outward as they rise overhead!)
            tgt = p_gath.lerp(p_apex, k) + Vector((sgn * 18.0 * math.sin(math.pi * k), -14.0 * math.sin(math.pi * k), 0.0))
            pole = sh + Vector((sgn * 40.0, -22.0 * k + 28.0 * (1.0 - k), +10.0 * k - 24.0 * (1.0 - k)))
        elif u < u_impact:
            k_lin = clamp01((u - u_apex) / max(1e-4, u_impact - u_apex))
            k = k_lin ** 2.15  # Explosive downward hammer whip straight into floor!
            tgt = p_apex.lerp(p_floor, k) + Vector((0.0, -24.0 * math.sin(math.pi * k), 0.0))
            pole = sh + Vector((sgn * 42.0, -22.0 * (1.0 - k) + 26.0 * k, +10.0 * (1.0 - k) + 12.0 * k))
        elif u <= u_hold:
            tgt = p_floor
            pole = sh + Vector((sgn * 44.0, +26.0, +14.0))
        elif u < u_rise:
            k = smootherstep01((u - u_hold) / max(1e-4, u_rise - u_hold))
            tgt = p_floor.lerp(p_drag, k)
            pole = sh + Vector((sgn * 40.0, +28.0, +10.0 * (1.0 - k) - 20.0 * k))
        else:
            k = smootherstep01((u - u_rise) / max(1e-4, 1.0 - u_rise))
            tgt = p_drag.lerp(p_idle, k)
            pole = sh + Vector((sgn * 34.0, +26.0, -22.0))

        # Clamp within 66.5 cm anatomical reach so arms drive strong & straight without popping!
        dv = tgt - sh
        if dv.length > 66.5:
            tgt = sh + dv.normalized() * 66.5
        rpb.solve_two_bone_ik(arm, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", tgt, pole)
        bpy.context.view_layer.update()

        fa_y = rpb.bone_world_mat(arm, f"{side}ForeArm").to_3x3().col[1].normalized()
        palm_in = Vector((-sgn * 0.90, -0.25, -0.35)).normalized()
        hz = (palm_in - fa_y * palm_in.dot(fa_y))
        hz = hz.normalized() if hz.length > 0.2 else Vector((-sgn, 0.0, 0.0))
        hx = fa_y.cross(hz).normalized()
        hz = hx.cross(fa_y).normalized()
        align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hz, strength=0.72)
        bpy.context.view_layer.update()
        hm = rpb.bone_world_mat(arm, f"{side}Hand")
        nm = make_ortho_mat(hx, fa_y, hz).to_4x4()
        nm.translation = hm.translation.copy()
        rpb.set_bone_world_mat(arm, f"{side}Hand", nm)

    bpy.context.view_layer.update()
    return True


def _eval_charge_rush_leg_pose(ph: float, is_armed: bool, foot_rest_z: float, toe_len_y: float, side_sgn: float):
    """Exact strictly periodic heavy bull-rush sprint foot target for phase ph in [0, 1).
    V7.2 ArmedCharge upgrade: explosive high-knee forward strike (-54 cm) & powerful driving push-off (+58 cm)!
    """
    ph = ph % 1.0
    stance_frac = 0.43 if is_armed else 0.44
    y_strike = -54.0 if is_armed else -51.0
    y_toeoff = +58.0 if is_armed else +47.0
    stance_x = 29.5 if is_armed else 28.0
    swing_lift = 40.0 if is_armed else 38.0
    toeoff_deg = 44.0 if is_armed else 38.0
    foot_yaw = side_sgn * 3.5

    if ph < stance_frac:
        s = ph / stance_frac
        y_flat = y_strike + (y_toeoff - y_strike) * s
        if s < 0.14:
            k_hs = smootherstep01(s / 0.14)
            f_pitch = 14.0 * (1.0 - k_hs)
            t_bend = -f_pitch * 0.35
            z_ank = foot_rest_z + 1.5 * (1.0 - k_hs)
            y_ank = y_flat
        elif s < 0.68:
            f_pitch, t_bend, z_ank, y_ank = 0.0, 0.0, foot_rest_z, y_flat
        else:
            k_to = smootherstep01((s - 0.68) / 0.32)
            f_pitch = -toeoff_deg * k_to
            t_bend = -f_pitch
            th = math.radians(-f_pitch)
            z_ank = foot_rest_z + toe_len_y * math.sin(th)
            y_ank = y_flat + toe_len_y * (1.0 - math.cos(th)) * 0.35
        x_ank = side_sgn * stance_x
    else:
        sw = (ph - stance_frac) / (1.0 - stance_frac)
        s_fwd = 0.5 * (1.0 - math.cos(math.pi * sw))
        th0 = math.radians(toeoff_deg)
        y_start = y_toeoff + toe_len_y * (1.0 - math.cos(th0)) * 0.35
        z_start = foot_rest_z + toe_len_y * math.sin(th0)
        y_ank = y_start + (y_strike - y_start) * s_fwd
        arc = math.sin(math.pi * (sw ** 0.80)) ** 1.10
        z_ank = z_start * (1.0 - sw) + (foot_rest_z + 1.5) * sw + swing_lift * arc
        x_ank = side_sgn * (stance_x + 3.2 * math.sin(math.pi * sw))
        if sw < 0.36:
            k = smootherstep01(sw / 0.36)
            f_pitch = -toeoff_deg * (1.0 - k) - 10.0 * k
            t_bend = toeoff_deg * (1.0 - k)
        else:
            k = smootherstep01((sw - 0.36) / 0.64)
            f_pitch = -10.0 * (1.0 - k) + 14.0 * k
            t_bend = -4.5 * k
    return Vector((x_ank, y_ank, z_ank)), f_pitch, foot_yaw, t_bend


def _extract_smpl_charge_signals(npz_path: Path) -> Dict[str, np.ndarray]:
    """Extract clean pelvis-local biomechanical channels from a HY-Motion 1.0 SMPL-H `.npz` (Y-up)."""
    d = np.load(npz_path, allow_pickle=True)
    j = np.asarray(d["joints3d"], dtype=np.float64)  # (T, 22, 3)
    tr = np.asarray(d["trans"], dtype=np.float64)    # (T, 3)
    T = j.shape[0]
    out = {k: np.zeros(T, dtype=np.float64) for k in (
        "pel_h", "tr_y", "lean_deg", "lat_roll_deg", "pel_yaw_deg", "sp_yaw_deg",
        "lf_fwd", "lf_h", "lf_lat", "rf_fwd", "rf_h", "rf_lat",
        "lk_fwd", "lk_lat", "rk_fwd", "rk_lat",
    )}
    # Reference heading from overall forward travel (trans[-1] - trans[0])
    d_tr = tr[-1, [0, 2]] - tr[0, [0, 2]]
    dn = float(np.linalg.norm(d_tr))
    ref_fwd = np.array([d_tr[0] / dn, 0.0, d_tr[1] / dn]) if dn > 0.2 else np.array([0.0, 0.0, 1.0])
    ref_right = np.cross(np.array([0.0, 1.0, 0.0]), ref_fwd)
    ref_right /= (np.linalg.norm(ref_right) + 1e-8)

    for f in range(T):
        pel = j[f, 0]
        lh, rh = j[f, 1], j[f, 2]
        lk, rk = j[f, 4], j[f, 5]
        la, ra = j[f, 7], j[f, 8]
        lt, rt = j[f, 10], j[f, 11]
        sp3 = j[f, 9]
        lsh, rsh = j[f, 16], j[f, 17]

        # Local pelvis heading (aligned to travel direction so hips counter-twist naturally!)
        lr = rh - lh
        lr[1] = 0.0
        lrn = float(np.linalg.norm(lr))
        lr = lr / lrn if lrn > 1e-4 else ref_right.copy()
        fwd = np.cross(np.array([0.0, 1.0, 0.0]), lr)
        if np.dot(fwd, ref_fwd) < 0.0:
            fwd = -fwd
            lr = -lr

        # Hip yaw relative to travel forward & shoulder counter-yaw relative to pelvis
        out["pel_yaw_deg"][f] = math.degrees(math.atan2(float(np.dot(fwd, ref_right)), float(np.dot(fwd, ref_fwd))))
        sh_lr = rsh - lsh
        sh_lr[1] = 0.0
        shn = float(np.linalg.norm(sh_lr))
        if shn > 1e-4:
            sh_lr /= shn
            sh_fwd = np.cross(np.array([0.0, 1.0, 0.0]), sh_lr)
            if np.dot(sh_fwd, fwd) < 0.0:
                sh_fwd = -sh_fwd
            out["sp_yaw_deg"][f] = math.degrees(math.atan2(float(np.dot(sh_fwd, lr)), float(np.dot(sh_fwd, fwd))))

        gnd_y = min(la[1], ra[1], lt[1], rt[1])
        out["pel_h"][f] = float(pel[1] - gnd_y)
        out["tr_y"][f] = float(tr[f, 1])

        sp_v = sp3 - pel
        out["lean_deg"][f] = math.degrees(math.atan2(float(np.dot(sp_v, ref_fwd)), max(1e-4, float(sp_v[1]))))
        out["lat_roll_deg"][f] = math.degrees(math.atan2(float(np.dot(sp_v, ref_right)), max(1e-4, float(sp_v[1]))))

        # Project feet & knees in travel-aligned frame (clean forward/back stride + lateral width + height above ground!)
        out["lf_fwd"][f] = float(np.dot(la - pel, ref_fwd))
        out["rf_fwd"][f] = float(np.dot(ra - pel, ref_fwd))
        out["lf_lat"][f] = float(-np.dot(la - pel, ref_right))  # +X = Left in Blender!
        out["rf_lat"][f] = float(-np.dot(ra - pel, ref_right))  # -X = Right in Blender!
        out["lf_h"][f] = max(0.0, float(min(la[1], lt[1]) - gnd_y))
        out["rf_h"][f] = max(0.0, float(min(ra[1], rt[1]) - gnd_y))
        out["lk_fwd"][f] = float(np.dot(lk - pel, ref_fwd))
        out["rk_fwd"][f] = float(np.dot(rk - pel, ref_fwd))
        out["lk_lat"][f] = float(-np.dot(lk - pel, ref_right))
        out["rk_lat"][f] = float(-np.dot(rk - pel, ref_right))
    return out


def _gauss_smooth_1d(arr: np.ndarray, sigma: float = 1.2, periodic: bool = False) -> np.ndarray:
    if sigma <= 0.05 or len(arr) < 5:
        return arr.copy()
    rad = max(2, int(math.ceil(sigma * 3.0)))
    xs = np.arange(-rad, rad + 1, dtype=np.float64)
    k = np.exp(-0.5 * (xs / sigma) ** 2)
    k /= k.sum()
    if periodic:
        # Exclude duplicate endpoint when wrapping [0..N-1] with arr[0] == arr[-1]
        base = arr[:-1]
        pad = np.concatenate([base[-rad:], base, base[:rad]])
        sm = np.convolve(pad, k, mode="valid")
        return np.concatenate([sm, sm[:1]])
    pad = np.pad(arr, (rad, rad), mode="edge")
    return np.convolve(pad, k, mode="valid")


def _make_periodic_c1(seg: np.ndarray) -> np.ndarray:
    """Close a rush-loop segment [0..M] smoothly so seg[0] == seg[-1] AND slope[0] == slope[-1] (exact C1 seamless!)."""
    y = seg.copy()
    M = len(y) - 1
    if M < 4:
        return y
    u = np.linspace(0.0, 1.0, M + 1)
    # 1) Value closure distributed evenly across the full stride cycle
    dy = y[-1] - y[0]
    y -= dy * u
    # 2) Slope closure using gentle harmonic (zero value at u=0,1; derivative = 2*pi at u=0,1)
    d0 = (y[1] - y[0]) * M
    d1 = (y[-1] - y[-2]) * M
    dd = d1 - d0
    # Correction h(u) = -(dd / (2*pi)) * (u - 0.5) * sin(pi * u)... even cleaner: cubic Hermite with h(0)=h(1)=0, h'(0)=-dd/2, h'(1)=+dd/2
    # p(u) = (u^3 - 2u^2 + u)*(-dd/2) + (u^3 - u^2)*(+dd/2) = (-0.5*dd)*(u*(1-u)*(1-2u))? Check:
    # Let q(u) = u*(1-u)*(u - 0.5): q(0)=q(1)=0, q'(0)=-0.5, q'(1)=-0.5 (same sign!)
    # Let r(u) = u*(1-u): r(0)=r(1)=0, r'(0)=+1, r'(1)=-1 -> r'(1)-r'(0) = -2! So adding (dd/2)*u*(1-u) adds +dd/2 at 0 and -dd/2 at 1 -> exact slope match!
    y += (0.5 * dd) * (u * (1.0 - u))
    y[-1] = y[0]
    return y


def _eval_juggernaut_sprint_foot(
    ph: float,
    foot_rest_z: float,
    toe_len_y: float,
    side_sgn: float,
    pelv_y: float,
    neural_lat_m: float,
) -> Tuple[Vector, float, float, float, float]:
    """True high-impact 350 kg juggernaut sprint foot trajectory (0.60 s/cycle = 3.33 strides/s == 560 cm/s zero-slide!).
    Key differences from walking:
      - Short explosive ground stance (36% of cycle -> ZERO double-support walking shuffle!)
      - Deep forward stomp reach (-58 cm) -> full powerful rear push-off extension (+66 cm)
      - High dynamic heel-kick & violent driving knee punch (44 cm airborne recovery arc!)
    Returns (ankle_pos, foot_pitch_deg, foot_yaw_deg, toe_bend_deg, knee_drive_fwd_cm).
    """
    ph = ph % 1.0
    stance_frac = 0.36
    y_strike = pelv_y - 44.0   # ~ -72 cm world ahead of pelvis -> aggressive forward stomp!
    y_toeoff = pelv_y + 72.0   # ~ +44 cm behind pelvis -> massive 116 cm full-extension sprint push!
    stance_x = max(25.5, min(33.5, abs(neural_lat_m) * 95.0 + 19.0))
    swing_lift = 44.0
    toeoff_deg = 46.0
    foot_yaw = side_sgn * 3.0

    if ph < stance_frac:
        s = ph / stance_frac
        # Accelerated ground drive (slightly faster pull-through as foot drives under center of mass)
        y_flat = y_strike + (y_toeoff - y_strike) * (s ** 0.96)
        if s < 0.14:
            k_hs = smootherstep01(s / 0.14)
            f_pitch = 15.0 * (1.0 - k_hs)
            t_bend = -0.35 * f_pitch
            z_ank = foot_rest_z + 1.8 * (1.0 - k_hs)
            y_ank = y_flat
        elif s < 0.62:
            f_pitch, t_bend, z_ank, y_ank = 0.0, 0.0, foot_rest_z, y_flat
        else:
            k_to = smootherstep01((s - 0.62) / 0.38)
            f_pitch = -toeoff_deg * k_to
            t_bend = -f_pitch
            th = math.radians(-f_pitch)
            z_ank = foot_rest_z + toe_len_y * math.sin(th) * 0.85
            y_ank = y_flat + toe_len_y * (1.0 - math.cos(th)) * 0.35
        x_ank = side_sgn * stance_x
        # Driving knee tracks strongly forward at strike, extends straight back at push-off
        knee_fwd = -58.0 * (1.0 - s) - 24.0 * s
    else:
        sw = (ph - stance_frac) / (1.0 - stance_frac)
        th0 = math.radians(toeoff_deg)
        y_start = y_toeoff + toe_len_y * (1.0 - math.cos(th0)) * 0.35
        z_start = foot_rest_z + toe_len_y * math.sin(th0) * 0.85
        # Explosive whip-forward knee drive: slow initial heel-kick tuck (sw<0.32), then violent knee punch forward (sw=0.32..0.84), then stomp down!
        s_fwd = 0.5 * (1.0 - math.cos(math.pi * (sw ** 0.86)))
        y_ank = y_start + (y_strike - y_start) * s_fwd
        # Asymmetric sprint arc: rapid heel-snap upward early (sw~0.38 peaks at +44 cm!) then sharp drive down into stomp!
        arc = math.sin(math.pi * (sw ** 0.72)) ** 1.05
        z_ank = z_start * (1.0 - sw) + (foot_rest_z + 2.0) * sw + swing_lift * arc
        x_ank = side_sgn * (stance_x + 3.8 * math.sin(math.pi * sw))
        if sw < 0.34:
            k = smootherstep01(sw / 0.34)
            f_pitch = -toeoff_deg * (1.0 - k) - 18.0 * k
            t_bend = toeoff_deg * (1.0 - k) * 0.85
        elif sw < 0.78:
            k = smootherstep01((sw - 0.34) / 0.44)
            f_pitch = -18.0 * (1.0 - k) + 8.0 * k
            t_bend = 0.0
        else:
            k = smootherstep01((sw - 0.78) / 0.22)
            f_pitch = 8.0 * (1.0 - k) + 15.0 * k
            t_bend = -5.0 * k
        # Violent high-knee forward drive peaking around sw=0.58!
        knee_fwd = -24.0 * (1.0 - sw) - 82.0 * math.sin(math.pi * (sw ** 0.82)) - 58.0 * sw

    return Vector((x_ank, y_ank, max(foot_rest_z, z_ank))), f_pitch, foot_yaw, t_bend, knee_fwd


def _build_armed_charge_v11_sprint_tracks(
    T_dst: int,
    fps: int,
    sled_npz: Path,
    ram_npz: Path | None,
) -> Dict[str, np.ndarray]:
    """Build exact C1-seamless 60fps 2.40s V11 Explosive Juggernaut Sprint tracks from Colab A100 `sled_drive_v03` + `ram_lean_v01`.
    Exact 3-phase timing contract (zero-slide matched to ArmedChargeSpeedCM = 560 cm/s!):
      - [0.00 .. 0.50 s] (f 0..30):    Deep Sprinter Starting-Block Windup -> explosive launch at ph=0.0
      - [0.50 .. 1.70 s] (f 30..102):  TWO Full Explosive 0.60 s Heavy Sprint Cycles (3.33 strides/s == 560 cm/s!, 0.0 deg seam!)
      - [1.70 .. 2.40 s] (f 102..144): Crushing Ram Impact Lunge (1.70..1.92s) -> Violent Heel-Dig Skid-Brake (1.92..2.18s) -> V9 ArmedIdle!
    """
    sig = _extract_smpl_charge_signals(sled_npz)
    ram_sig = _extract_smpl_charge_signals(ram_npz) if (ram_npz and ram_npz.exists()) else None

    def sample_sig(sdict: Dict[str, np.ndarray], key: str, f_idx: float) -> float:
        a = sdict[key]
        f_c = max(0.0, min(float(len(a) - 1), f_idx))
        i0 = int(math.floor(f_c))
        i1 = min(len(a) - 1, i0 + 1)
        frac = f_c - i0
        return float(a[i0] * (1.0 - frac) + a[i1] * frac)

    r0 = int(round(0.50 * fps))  # 30
    r1 = int(round(1.70 * fps))  # 102 (1.20 s = 2 cycles of 0.60 s = 36 frames/cycle!)
    cyc_frames = int(round(0.60 * fps))  # 36 frames per full L+R sprint cycle

    # Extract 1 exact C1-periodic cycle of neural torso/pelvis/lateral channels from sled_drive f=16..36 (blended 25% ram_lean_v01)
    cyc_segs: Dict[str, np.ndarray] = {}
    for k in sig.keys():
        raw_c = np.zeros(cyc_frames + 1, dtype=np.float64)
        for i in range(cyc_frames + 1):
            u = i / float(cyc_frames)
            v = sample_sig(sig, k, 16.0 + 20.0 * u)
            if ram_sig is not None and k in ("lean_deg", "lat_roll_deg", "sp_yaw_deg"):
                v = 0.75 * v + 0.25 * sample_sig(ram_sig, k, 28.0 + 20.0 * u)
            raw_c[i] = v
        cyc_segs[k] = _gauss_smooth_1d(_make_periodic_c1(raw_c), sigma=1.05, periodic=True)

    tracks: Dict[str, np.ndarray] = {k: np.zeros(T_dst, dtype=np.float64) for k in sig.keys()}
    for k in sig.keys():
        arr = tracks[k]
        # 1) Rush Loop [r0 .. r1]: 2 exact periodic cycles (30..66 and 66..102 -> identical at 30, 66, 102!)
        for i in range(r1 - r0 + 1):
            arr[r0 + i] = cyc_segs[k][i % cyc_frames]
        # 2) Windup [0 .. r0]: sled_drive f=0..16 Hermite ease into rush launch
        raw_w = np.zeros(r0 + 1, dtype=np.float64)
        for i in range(r0 + 1):
            u = i / float(max(1, r0))
            f_src = 16.0 * (u * u * (3.0 - 2.0 * u))
            raw_w[i] = sample_sig(sig, k, f_src)
        dw = cyc_segs[k][0] - raw_w[r0]
        for i in range(r0):
            u = i / float(max(1, r0))
            arr[i] = raw_w[i] + dw * smootherstep01(u)
        # 3) Recovery [r1 .. T_dst-1]: sled_drive f=56 -> 63 (ram shove) -> 76 (heavy heel-dig brake) -> 114 (upright)
        M_rec = (T_dst - 1) - r1
        raw_rec = np.zeros(M_rec + 1, dtype=np.float64)
        for i in range(M_rec + 1):
            u = i / float(max(1, M_rec))
            if u < 0.30:
                f_src = 56.0 + 9.0 * (u / 0.30)
            elif u < 0.68:
                f_src = 65.0 + 21.0 * ((u - 0.30) / 0.38)
            else:
                f_src = 86.0 + 28.0 * smootherstep01((u - 0.68) / 0.32)
            raw_rec[i] = sample_sig(sig, k, f_src)
        dr = cyc_segs[k][0] - raw_rec[0]
        for i in range(1, M_rec + 1):
            u = i / float(max(1, M_rec))
            arr[r1 + i] = raw_rec[i] + dr * (1.0 - smootherstep01(min(1.0, u / 0.20)))
    return tracks


def solve_armed_charge_v11_sprint_body_frame(
    arm,
    t_idx: int,
    T_dst: int,
    fps: int,
    tracks: Dict[str, np.ndarray],
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
) -> Tuple[float, float, float, float]:
    """Solve V11.2 Clean Anatomical Juggernaut Sprint Body + Neural `sled_drive_v03` Leg IK.
    Fixes V11.1 leg collapse/distortion completely:
      - Keeps high athletic pelvis height (pelv_drop 14..22 cm, hip_z ~82..89 cm -> plenty of clearance for clean strides!)
      - Drives legs directly from Colab A100 `sled_drive_v03` at true sprint tempo (0.60 s/cycle = 3.33 strides/s == 560 cm/s!)
      - Hard anatomical hip-to-ankle distance clamp [46..79.5 cm] on 84 cm brute legs -> knee bend strictly [22..106 deg],
        ZERO shin collapse into thigh, ZERO hyperextension pop, ZERO knee twist!
    Returns (w_idle, w_sprint, w_shove, w_brake).
    """
    t_sec = t_idx / float(fps)
    dur_s = (T_dst - 1) / float(fps)
    t_r0, t_r1 = 0.50, 1.70
    cyc_s = 0.60  # 3.33 explosive strides/sec == 560 cm/s exact zero-slide!
    two_pi = 2.0 * math.pi
    foot_rest_z = rest_pos["LeftFoot"].z
    toe_len_y = max(14.0, abs(rest_pos["LeftToeBase"].y - rest_pos["LeftFoot"].y))

    # Seamless boundary blends to/from exact V9 ArmedIdle (t=0.00s & t=2.40s)
    if t_sec < 0.16:
        w_idle = 1.0 - smootherstep01(t_sec / 0.16)
    elif t_sec > dur_s - 0.24:
        w_idle = smootherstep01((t_sec - (dur_s - 0.24)) / 0.24)
    else:
        w_idle = 0.0
    w_act = 1.0 - w_idle

    if t_sec < t_r0:
        u_w = t_sec / t_r0
        w_coil = bump(u_w, 0.14, 0.50, 0.92)
        w_sprint = smootherstep01(max(0.0, (u_w - 0.35) / 0.65))
        w_shove, w_brake = 0.0, 0.0
        ph = 0.0
    elif t_sec <= t_r1:
        w_coil = 0.0
        w_sprint = 1.0
        w_shove, w_brake = 0.0, 0.0
        ph = ((t_sec - t_r0) / cyc_s) % 1.0
    else:
        tr = (t_sec - t_r1) / max(1e-4, dur_s - t_r1)
        w_coil = 0.0
        w_sprint = max(0.0, 1.0 - smootherstep01(tr / 0.18))
        w_shove = bump(tr, 0.00, 0.24, 0.54)
        w_brake = bump(tr, 0.20, 0.54, 0.88)
        ph = 0.0

    # Crisp double-frequency sprint bounce synced to neural stride (drop on boot strike, spring up on push-off!)
    bob_2f = -math.cos(two_pi * 2.0 * (ph - 0.05))  # -1 at stomp compression, +1 at mid-stride vault!
    stride_cos = math.cos(two_pi * ph)
    stride_sin = math.sin(two_pi * ph)

    pel_h_m = float(tracks["pel_h"][t_idx])
    tr_y_m = float(tracks["tr_y"][t_idx])
    lean_raw = float(tracks["lean_deg"][t_idx])
    lat_roll_raw = float(tracks["lat_roll_deg"][t_idx])
    pel_yaw_raw = float(tracks["pel_yaw_deg"][t_idx])
    sp_yaw_raw = float(tracks["sp_yaw_deg"][t_idx])
    lf_h_m = float(tracks["lf_h"][t_idx])
    rf_h_m = float(tracks["rf_h"][t_idx])
    stance_bias = max(-1.0, min(1.0, (rf_h_m - lf_h_m) / 0.14))

    # 1) High Athletic Sprint Pelvis (pelv_drop strictly 10..24 cm -> hip_z ~80..93 cm -> ZERO knee collapse!)
    drop_neural = max(13.0, min(22.0, (0.92 - 0.55 * pel_h_m - 0.45 * (tr_y_m - 0.24)) * 70.0))
    sprint_drop = 17.5 - 3.6 * bob_2f  # 21.1 cm crisp stomp compress <-> 13.9 cm springy push-off vault!
    pelv_drop = (
        10.0 * w_idle
        + (sprint_drop * w_sprint
           + 21.0 * w_coil
           + 22.0 * w_shove
           + 24.0 * w_brake
           + drop_neural * max(0.0, 1.0 - w_sprint - w_coil - w_shove - w_brake)) * w_act
    )
    # Forward COM drive (-Y is forward in Blender!): strong predatory momentum without outrunning the legs!
    pelv_y = (
        -3.0 * w_idle
        + ((-19.0 - 4.0 * (-bob_2f)) * w_sprint
           + 5.0 * w_coil
           - 29.0 * w_shove
           - 13.0 * w_brake) * w_act
    )
    pelv_x = (5.8 * stance_bias + 2.2 * stride_sin * w_sprint - 0.22 * lat_roll_raw) * w_act

    # Aggressive predatory forward sprint lean (34..40 deg Sprint, 43 deg Ram Shove, pitching BACK to 18 deg Skid-Brake!)
    neural_lean = max(14.0, min(42.0, 0.72 * lean_raw + 5.0))
    total_lean = (
        8.0 * w_idle
        + ((36.5 + 3.0 * (-bob_2f)) * w_sprint
           + 28.0 * w_coil
           + 43.0 * w_shove
           + 18.0 * w_brake
           + neural_lean * max(0.0, 1.0 - w_sprint - w_coil - w_shove - w_brake)) * w_act
    )
    p_pitch = 5.0 * w_idle + (0.45 * total_lean) * w_act
    p_yaw = max(-14.0, min(14.0, ((-11.5 * stride_cos) * w_sprint + 0.55 * pel_yaw_raw * (1.0 - w_sprint) + 6.0 * w_shove))) * w_act
    p_roll = max(-6.0, min(6.0, (-4.8 * stride_sin * w_sprint - 2.2 * stance_bias - 0.25 * lat_roll_raw))) * w_act

    pelv_pos = Vector((rest_pos["Hips"].x + pelv_x, rest_pos["Hips"].y + pelv_y, rest_pos["Hips"].z - pelv_drop))
    pm = (Euler((math.radians(p_pitch), math.radians(p_roll), math.radians(p_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    # 2) Dynamic Locomotive Spine, Counter-Pitched Crimson-Eyed Head & Alternating Shoulder Power Drive
    sp_each_pitch = 2.0 * w_idle + ((0.55 * total_lean) / 3.0) * w_act
    sp_each_yaw = max(-4.8, min(4.8, ((+3.8 * stride_cos) * w_sprint + 0.22 * sp_yaw_raw * (1.0 - w_sprint)))) * w_act
    sp_each_roll = max(-2.5, min(2.5, ((+2.0 * stride_sin) * w_sprint + 0.30 * lat_roll_raw))) * w_act
    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler(
            (math.radians(sp_each_pitch), math.radians(sp_each_yaw), math.radians(sp_each_roll)), "XYZ"
        ).to_quaternion()

    neck_p = -3.0 * w_idle + (-0.30 * total_lean) * w_act
    head_p = -4.0 * w_idle + (-0.44 * total_lean) * w_act
    head_y = max(-8.0, min(8.0, -0.35 * p_yaw)) * w_act
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(neck_p), 0.0, 0.0), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(head_p), math.radians(head_y), 0.0), "XYZ").to_quaternion()

    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        alt_drive = -2.8 * sgn * stride_cos * w_sprint
        sh_y = sgn * (-8.5 * w_sprint - 11.5 * w_shove + 3.5 * w_coil - 3.0 * w_brake) * w_act + alt_drive
        sh_z = sgn * (4.5 * w_sprint + 6.0 * w_shove + 2.5 * w_brake) * w_act
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # 3) Clean Neural `sled_drive_v03` Sprint Leg IK with HARD Anatomical Envelope Clamp!
    #    Uses real human sprint stride & foot timing from sled_drive_v03 (now running at native explosive 0.60 s/cycle!)
    #    with enhanced clean athletic lift (up to 28 cm) and strict hip-to-ankle distance clamp [46..79.5 cm]
    #    so knees bend crisply in [22..106 deg] — ZERO leg pretzel, ZERO calf crush, ZERO over-stretch!
    leg_scale = 84.0     # maps SMPL ~0.60 m stride -> crisp ~50 cm athletic stride ahead & behind hip!
    lift_scale = 128.0   # amplifies real neural swing arc into punchy 28 cm high-knee sprint lift!
    l_idle = Vector((+29.0, -6.0, foot_rest_z))
    r_idle = Vector((-29.0, +6.0, foot_rest_z))

    for side, sgn, fk_f, fk_h, fk_l, kk_f, p_id in (
        ("Left", +1.0, "lf_fwd", "lf_h", "lf_lat", "lk_fwd", l_idle),
        ("Right", -1.0, "rf_fwd", "rf_h", "rf_lat", "rk_fwd", r_idle),
    ):
        f_fwd_m = float(tracks[fk_f][t_idx])
        f_h_m = float(tracks[fk_h][t_idx])
        f_lat_m = float(tracks[fk_l][t_idx])
        k_fwd_m = float(tracks[kk_f][t_idx])
        t_prev = max(0, t_idx - 1)
        t_next = min(T_dst - 1, t_idx + 1)
        vf_fwd = (float(tracks[fk_f][t_next]) - float(tracks[fk_f][t_prev])) * (0.5 * fps)

        x_raw = sgn * max(26.0, min(34.5, abs(f_lat_m) * 98.0 + 18.5))
        # Wide powerful sprint stride (forward reach up to -48 cm, rear push-off up to +52 cm from pelvis!)
        y_rel = -max(-52.0, min(48.0, f_fwd_m * leg_scale))
        y_raw = pelv_y + y_rel

        # Clean athletic sprint lift (strictly <= 28 cm above rest_z -> ankle never rises above Z=47.5 cm while hip Z>=82 cm!)
        lift_raw = max(0.0, f_h_m - 0.082) * lift_scale
        z_raw = foot_rest_z + min(28.0, lift_raw)

        # Crisp sprinter boot roll: +14 deg heel-strike -> flat heavy stomp -> -36 deg explosive toe-off push!
        if lift_raw < 1.5:
            if f_fwd_m > 0.22 and vf_fwd > -0.3:
                fp_raw = min(14.0, (f_fwd_m - 0.22) * 36.0)
                tb_raw = -0.35 * fp_raw
            elif f_fwd_m < -0.22:
                to_k = min(1.0, (-0.22 - f_fwd_m) / 0.34)
                fp_raw = -36.0 * to_k
                tb_raw = -fp_raw
                z_raw = foot_rest_z + toe_len_y * math.sin(math.radians(-fp_raw)) * 0.72
            else:
                fp_raw, tb_raw = 0.0, 0.0
        else:
            if f_fwd_m < -0.06:
                fp_raw = max(-38.0, -20.0 - lift_raw * 0.55)
                tb_raw = -0.75 * fp_raw
            else:
                fp_raw = max(-10.0, min(14.0, -8.0 + (f_fwd_m + 0.06) * 44.0))
                tb_raw = -0.25 * max(0.0, fp_raw)

        fy_raw = sgn * (4.0 + 4.0 * w_brake)
        anc = p_id.lerp(Vector((x_raw, y_raw, z_raw)), w_act)
        anc.z = max(foot_rest_z, anc.z)

        # HARD ANATOMICAL HIP-TO-ANKLE DISTANCE ENVELOPE CLAMP (guaranteed zero leg collapse & zero hyperextension!)
        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        hv = anc - hip_p
        hlen = hv.length
        if hlen > 79.5:
            anc = hip_p + hv * (79.5 / hlen)
            anc.z = max(foot_rest_z, anc.z)
        elif hlen < 47.0 and hlen > 1e-4:
            # Push ankle cleanly DOWN/OUT along hip-to-ankle vector so shin NEVER folds inside thigh!
            anc = hip_p + hv * (47.0 / hlen)
            anc.z = max(foot_rest_z, anc.z)

        fp = fp_raw * w_act
        fy = (sgn * 5.0) * w_idle + fy_raw * w_act
        tb = tb_raw * w_act

        # Knee pole strictly in front of hip-ankle midpoint (+ slightly outward) -> clean sagittal-plane sprint knee!
        kp_y = min(0.5 * (hip_p.y + anc.y) - 58.0, pelv_y - k_fwd_m * 105.0 - 44.0)
        kp = Vector((sgn * (32.0 + 4.0 * (w_sprint + w_brake)), kp_y, 0.5 * (hip_p.z + anc.z) + 10.0))
        set_foot_and_toe_world(arm, side, anc, fp, fy, tb, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)

    bpy.context.view_layer.update()
    return w_idle, w_sprint, w_shove, w_brake


def _build_armed_charge_v10_neural_tracks(
    T_dst: int,
    fps: int,
    sled_npz: Path,
    ram_npz: Path | None,
) -> Dict[str, np.ndarray]:
    """Build exact C1-seamless 60fps 3-phase ArmedCharge V10 tracks directly from Colab A100 hymotion_1b `sled_drive_v03`
    (user-selected Group A #3) with gentle upper-torso poise blend from `ram_lean_v01` (Group B #1).
    Matches C++ timing contract 1:1:
      - [0.00 .. 0.50 s] (f 0..30):   Hermite C1 Windup from exact V9 ArmedIdle -> launch into sled_drive f=16
      - [0.50 .. 1.40 s] (f 30..84):  Exact C1 Periodic 1-Cycle Heavy Locomotive Stride (sled_drive f=16..36, 0.90s/cycle!)
      - [1.40 .. 2.10 s] (f 84..126): Crushing Low Ram Shove (f=56..64) -> Heavy Front-Foot Skid-Brake (f=64..86) -> V9 ArmedIdle!
    """
    sig = _extract_smpl_charge_signals(sled_npz)
    ram_sig = _extract_smpl_charge_signals(ram_npz) if (ram_npz and ram_npz.exists()) else None
    n_src = len(sig["lean_deg"])

    def sample_sig(sdict: Dict[str, np.ndarray], key: str, f_idx: float) -> float:
        a = sdict[key]
        f_c = max(0.0, min(float(len(a) - 1), f_idx))
        i0 = int(math.floor(f_c))
        i1 = min(len(a) - 1, i0 + 1)
        frac = f_c - i0
        return float(a[i0] * (1.0 - frac) + a[i1] * frac)

    # Phase frame indices at 60fps (dur=2.10s -> T_dst=127, r0=30 [0.50s], r1=84 [1.40s])
    r0 = int(round(0.50 * fps))
    r1 = int(round(1.40 * fps))
    M_rush = r1 - r0  # 54 frames = 0.90s

    # First construct the exact C1-periodic Rush Loop segment [0..M_rush] from sled_drive f=16..36
    # (blending 20% ram_lean_v01 upper-torso stability on lean/roll/yaw for rock-solid battering-ram posture!)
    rush_segs: Dict[str, np.ndarray] = {}
    for k in sig.keys():
        raw_r = np.zeros(M_rush + 1, dtype=np.float64)
        for i in range(M_rush + 1):
            u = i / float(M_rush)
            v = sample_sig(sig, k, 16.0 + 20.0 * u)
            if ram_sig is not None and k in ("lean_deg", "lat_roll_deg", "sp_yaw_deg"):
                v_ram = sample_sig(ram_sig, k, 28.0 + 20.0 * u)
                v = 0.80 * v + 0.20 * v_ram
            raw_r[i] = v
        closed = _make_periodic_c1(raw_r)
        rush_segs[k] = _gauss_smooth_1d(closed, sigma=1.15, periodic=True)

    # Assemble full [0..T_dst-1] timeline seamlessly joined at r0 (0.50s) and r1 (1.40s)!
    tracks: Dict[str, np.ndarray] = {k: np.zeros(T_dst, dtype=np.float64) for k in sig.keys()}
    for k in sig.keys():
        arr = tracks[k]
        # 1) Rush Loop [r0 .. r1]
        arr[r0:r1 + 1] = rush_segs[k]
        # 2) Windup [0 .. r0]: cubic Hermite time-warp f(0)=0, f'(0)=0 -> f(1)=16, f'(1)=11.111 (exact C1 velocity match!)
        raw_w = np.zeros(r0 + 1, dtype=np.float64)
        for i in range(r0 + 1):
            u = i / float(max(1, r0))
            f_src = (48.0 - 11.1111) * (u * u) + (-32.0 + 11.1111) * (u * u * u)
            raw_w[i] = sample_sig(sig, k, f_src)
        # Smooth offset correction so raw_w[r0] == rush_segs[k][0] without any jump!
        dw = rush_segs[k][0] - raw_w[r0]
        for i in range(r0):
            u = i / float(max(1, r0))
            arr[i] = raw_w[i] + dw * smootherstep01(u)
        # 3) Recovery [r1 .. T_dst-1]: sled_drive f=56 (same stride phase!) -> 62 (ram shove) -> 74 (heavy brake) -> 114 (upright)
        M_rec = (T_dst - 1) - r1
        raw_rec = np.zeros(M_rec + 1, dtype=np.float64)
        for i in range(M_rec + 1):
            u = i / float(max(1, M_rec))
            # Piece-wise smooth warp: fast explosive shove u=0..0.28 -> f=56..65, heavy skid u=0.28..0.64 -> f=65..86, rise u=0.64..1.0 -> f=86..114
            if u < 0.28:
                s = u / 0.28
                f_src = 56.0 + 9.0 * s
            elif u < 0.64:
                s = (u - 0.28) / 0.36
                f_src = 65.0 + 21.0 * s
            else:
                s = (u - 0.64) / 0.36
                f_src = 86.0 + 28.0 * smootherstep01(s)
            raw_rec[i] = sample_sig(sig, k, f_src)
        dr = rush_segs[k][-1] - raw_rec[0]
        for i in range(1, M_rec + 1):
            u = i / float(max(1, M_rec))
            arr[r1 + i] = raw_rec[i] + dr * (1.0 - smootherstep01(min(1.0, u / 0.22)))

        # Final light smoothing strictly outside Rush boundaries so Rush [r0..r1] stays 100.00% bit-exact periodic!
        sm_full = _gauss_smooth_1d(arr, sigma=1.10, periodic=False)
        for i in range(r0):
            w_edge = smootherstep01(max(0.0, (i - (r0 - 6)) / 6.0))
            arr[i] = sm_full[i] * (1.0 - w_edge) + arr[i] * w_edge
        for i in range(r1 + 1, T_dst):
            w_edge = smootherstep01(max(0.0, ((r1 + 6) - i) / 6.0))
            arr[i] = sm_full[i] * (1.0 - w_edge) + arr[i] * w_edge
    return tracks


def solve_armed_charge_v10_body_frame(
    arm,
    t_idx: int,
    T_dst: int,
    fps: int,
    tracks: Dict[str, np.ndarray],
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
) -> Tuple[float, float, float]:
    """Solve V10 Neural Heavy Locomotive Body + 2-Bone Foot IK for ArmedCharge (returns phase weights w_idle, w_rush, w_shove)."""
    t_sec = t_idx / float(fps)
    dur_s = (T_dst - 1) / float(fps)
    t_r0, t_r1 = 0.50, 1.40
    foot_rest_z = rest_pos["LeftFoot"].z
    toe_len_y = max(14.0, abs(rest_pos["LeftToeBase"].y - rest_pos["LeftFoot"].y))

    # Seamless crossfade weights to/from exact V9 ArmedIdle at clip boundaries (0.00s & 2.10s)!
    if t_sec < 0.20:
        w_idle = 1.0 - smootherstep01(t_sec / 0.20)
    elif t_sec > dur_s - 0.28:
        w_idle = smootherstep01((t_sec - (dur_s - 0.28)) / 0.28)
    else:
        w_idle = 0.0

    w_rush = 1.0 if (t_r0 <= t_sec <= t_r1) else (
        smootherstep01(t_sec / t_r0) if t_sec < t_r0 else max(0.0, 1.0 - smootherstep01((t_sec - t_r1) / 0.16))
    )
    tr = max(0.0, (t_sec - t_r1) / max(1e-4, dur_s - t_r1))
    w_shove = bump(tr, 0.00, 0.22, 0.52) if t_sec > t_r1 else 0.0
    w_brake = bump(tr, 0.18, 0.48, 0.86) if t_sec > t_r1 else 0.0
    w_act = 1.0 - w_idle

    # 1) Real Neural Pelvis Height Drop, Surge, Lateral Shift & Hip Rotation (heavy 350 kg locomotive gravity!)
    pel_h_m = float(tracks["pel_h"][t_idx])
    tr_y_m = float(tracks["tr_y"][t_idx])
    lean_raw = float(tracks["lean_deg"][t_idx])
    lat_roll_raw = float(tracks["lat_roll_deg"][t_idx])
    pel_yaw_raw = float(tracks["pel_yaw_deg"][t_idx])
    sp_yaw_raw = float(tracks["sp_yaw_deg"][t_idx])

    # Convert neural pelvis drop (~0.55..0.80 m vs standing ~0.86 m) into 218 cm Brute drop [10..33 cm]
    drop_neural = max(10.0, min(34.0, (0.94 - 0.55 * pel_h_m - 0.45 * (tr_y_m - 0.24)) * 96.0 + 4.0 * w_shove + 4.5 * w_brake))
    pelv_drop = 10.0 * w_idle + drop_neural * w_act
    # Forward COM momentum shift (-Y is forward in Blender!)
    pelv_y = -3.0 * w_idle + (-18.0 * w_rush - 30.0 * w_shove - 12.0 * w_brake - 5.0 * (1.0 - w_rush) * (t_sec < t_r0)) * w_act
    # Real lateral weight shift over the planted foot (LF_h < RF_h -> shift slightly Left +X, and vice versa!)
    lf_h_m = float(tracks["lf_h"][t_idx])
    rf_h_m = float(tracks["rf_h"][t_idx])
    stance_bias = max(-1.0, min(1.0, (rf_h_m - lf_h_m) / 0.14))  # +1 when L planted, -1 when R planted
    pelv_x = (5.5 * stance_bias - 0.30 * lat_roll_raw) * w_act

    # Commanding 26..38 deg total forward power-hunch (broad hulking silhouette — heavy & predatory, never hunched flat!)
    total_lean = max(8.0, min(39.0, 0.62 * lean_raw + 4.5 * w_shove))
    p_pitch = 5.0 * w_idle + (0.45 * total_lean) * w_act
    p_yaw = max(-14.0, min(14.0, pel_yaw_raw * 0.72)) * w_act
    p_roll = max(-6.0, min(6.0, -lat_roll_raw * 0.50 - 2.2 * stance_bias)) * w_act

    pelv_pos = Vector((rest_pos["Hips"].x + pelv_x, rest_pos["Hips"].y + pelv_y, rest_pos["Hips"].z - pelv_drop))
    pm = (Euler((math.radians(p_pitch), math.radians(p_roll), math.radians(p_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    # 2) Organic Spine, Counter-Pitched Neck/Head (crimson red eyes locked fiercely on target!) & Broad Braced Shoulders
    sp_each_pitch = 2.0 * w_idle + ((0.55 * total_lean) / 3.0) * w_act
    sp_each_yaw = max(-4.5, min(4.5, (-0.36 * p_yaw + 0.22 * sp_yaw_raw) / 3.0)) * w_act
    sp_each_roll = max(-2.4, min(2.4, (0.42 * lat_roll_raw + 1.1 * stance_bias) / 3.0)) * w_act
    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler(
            (math.radians(sp_each_pitch), math.radians(sp_each_yaw), math.radians(sp_each_roll)), "XYZ"
        ).to_quaternion()

    # Smooth eye-level stabilization (looks straight forward through heavy brow — never staring down at boots!)
    neck_p = -3.0 * w_idle + (-0.28 * total_lean) * w_act
    head_p = -4.0 * w_idle + (-0.42 * total_lean) * w_act
    head_y = max(-8.0, min(8.0, -0.35 * p_yaw)) * w_act
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(neck_p), 0.0, 0.0), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(head_p), math.radians(head_y), 0.0), "XYZ").to_quaternion()

    # Broad square braced shoulders driving forward (never pinched inward, never shrugged into ears!)
    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        sh_y = sgn * (-7.5 * w_rush - 10.5 * w_shove - 3.5 * w_brake) * w_act
        sh_z = sgn * (4.5 * w_rush + 6.0 * w_shove + 2.5 * w_brake) * w_act
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # 3) Real Neural 2-Bone Leg IK (heavy grounded pounding stride from sled_drive_v03 + strict floor lock!)
    # Note: in Blender, -Y is forward! So neural +fwd maps to -Y.
    leg_scale = 88.0  # scales SMPL ~0.60 m stride -> ~53 cm Brute heavy stride (zero knee over-stretch!)
    lift_scale = 112.0
    l_idle = Vector((+29.0, -6.0, foot_rest_z))
    r_idle = Vector((-29.0, +6.0, foot_rest_z))

    for side, sgn, fk_f, fk_h, fk_l, kk_f, kk_l, p_id in (
        ("Left", +1.0, "lf_fwd", "lf_h", "lf_lat", "lk_fwd", "lk_lat", l_idle),
        ("Right", -1.0, "rf_fwd", "rf_h", "rf_lat", "rk_fwd", "rk_lat", r_idle),
    ):
        f_fwd_m = float(tracks[fk_f][t_idx])
        f_h_m = float(tracks[fk_h][t_idx])
        f_lat_m = float(tracks[fk_l][t_idx])
        k_fwd_m = float(tracks[kk_f][t_idx])
        # Compute vertical velocity for crisp heel-strike vs toe-off ankle roll
        t_prev = max(0, t_idx - 1)
        t_next = min(T_dst - 1, t_idx + 1)
        vf_fwd = (float(tracks[fk_f][t_next]) - float(tracks[fk_f][t_prev])) * (0.5 * fps)

        # Wide powerhouse stance width (26.5 .. 35.5 cm) so massive muscular thighs NEVER clip!
        x_raw = sgn * max(26.5, min(35.5, abs(f_lat_m) * 105.0 + 18.0))
        y_raw = pelv_y - max(-54.0, min(52.0, f_fwd_m * leg_scale))

        # Ground contact threshold: below 0.095 m in SMPL -> firmly planted flat boot at Z = foot_rest_z!
        lift_raw = max(0.0, f_h_m - 0.088) * lift_scale
        z_raw = foot_rest_z + min(34.0, lift_raw)

        # Natural boot pitch: heel strike when forward & descending; flat during stance; toe-off push when rear & rising!
        if lift_raw < 1.2:
            if f_fwd_m > 0.24 and vf_fwd > -0.3:
                fp_raw = min(13.0, (f_fwd_m - 0.24) * 34.0)
                tb_raw = -0.35 * fp_raw
            elif f_fwd_m < -0.26:
                to_k = min(1.0, (-0.26 - f_fwd_m) / 0.34)
                fp_raw = -32.0 * to_k
                tb_raw = -fp_raw
                z_raw = foot_rest_z + toe_len_y * math.sin(math.radians(-fp_raw)) * 0.72
            else:
                fp_raw, tb_raw = 0.0, 0.0
        else:
            # Mid-swing athletic ankle dorsiflexion -> prepares clean heel/midfoot stomp!
            if f_fwd_m < -0.10:
                fp_raw = max(-36.0, -18.0 - lift_raw * 0.55)
                tb_raw = -0.75 * fp_raw
            else:
                fp_raw = max(-10.0, min(14.0, -8.0 + (f_fwd_m + 0.10) * 42.0))
                tb_raw = -0.25 * max(0.0, fp_raw)

        fy_raw = sgn * (4.5 + 3.5 * w_brake)
        anc = p_id.lerp(Vector((x_raw, y_raw, z_raw)), w_act)
        anc.z = max(foot_rest_z, anc.z)
        fp = fp_raw * w_act
        fy = (sgn * 5.0) * w_idle + fy_raw * w_act
        tb = tb_raw * w_act

        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        # Knee pole guided cleanly forward & outward (follows neural knee drive, zero inward valgus!)
        kp_y = min(0.5 * (hip_p.y + anc.y) - 56.0, pelv_y - k_fwd_m * 110.0 - 40.0)
        kp = Vector((sgn * (33.0 + 6.0 * (w_rush + w_brake)), kp_y, 0.5 * (hip_p.z + anc.z) + 10.0))
        set_foot_and_toe_world(arm, side, anc, fp, fy, tb, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)

    bpy.context.view_layer.update()
    return w_idle, w_rush, w_shove


def solve_charge_v6_frame(
    arm,
    t_sec: float,
    dur_s: float,
    is_armed: bool,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
) -> bool:
    """V6 Dual-Phase Bull-Rush Charge (`A_SupportBeamBrute_ArmedCharge` 2.10s / `A_SupportBeamBrute_UnarmedCharge` 2.00s):
      - [0.00 .. 0.50s] Windup Bull-Hunch Telegraph (C2 continuous into exact ph=0.0 rush launch!)
      - [0.50 .. 1.40s] Strictly Periodic 2-Stride Bull-Rush Loop (0.45s/cycle; C++ loops [0.50..1.40] seamlessly!)
          * Armed:   Low battering-ram hunch driving horizontal iron-banded timber dead-level ahead (Z~124 cm, clr>=52 cm)
          * Unarmed: Ferocious hunched right-shoulder rhino-tackle (torso -26 deg, armored R-deltoid leading, L-arm pumping)
      - [1.40 .. End]   Crushing Impact Follow-Through (beam shove / 50 deg shoulder-ram smash) + heavy booted skid-brake!
    """
    t_r0 = 0.50
    t_r1 = 1.40
    rush_period = 0.45
    two_pi = 2.0 * math.pi
    foot_rest_z = rest_pos["LeftFoot"].z
    toe_len_y = max(14.0, abs(rest_pos["LeftToeBase"].y - rest_pos["LeftFoot"].y))

    # Determine phase weights: w_rush = 1 inside [0.50..1.40], smooth transitions before & after
    if t_sec < t_r0:
        k_w = smootherstep01(t_sec / t_r0)
        ph = 0.0
        w_rush = k_w
        w_imp = 0.0
        w_brake = 0.0
        w_idle = 1.0 - k_w
    elif t_sec <= t_r1:
        ph = ((t_sec - t_r0) / rush_period) % 1.0
        w_rush = 1.0
        w_imp = 0.0
        w_brake = 0.0
        w_idle = 0.0
    else:
        tr = (t_sec - t_r1) / max(1e-4, dur_s - t_r1)  # 0..1 across recovery
        ph = 0.0
        # Fast explosive impact surge over tr=0.00..0.28 -> heavy brake tr=0.22..0.62 -> idle tr=0.55..1.00
        w_imp = bump(tr, 0.00, 0.24, 0.56)
        w_brake = bump(tr, 0.16, 0.46, 0.88)
        w_idle = smootherstep01((tr - 0.44) / 0.56)
        w_rush = max(0.0, 1.0 - smootherstep01(tr / 0.22))

    # Rush periodic oscillation at phase `ph` (note: sin(2*pi*0)=0, cos(2*pi*0)=1 -> exact match at ph=0!)
    stride_cos = math.cos(two_pi * ph)
    stride_sin = math.sin(two_pi * ph)
    # Double-frequency vertical gallop bob (drops sharply on each boot strike at ph=0.0 & 0.5!)
    bob_cyc = -math.cos(two_pi * 2.0 * ph)  # -1 at strike, +1 mid-flight!

    # 1) Pelvis & Aggressive Forward-Leaning Sprint Hunch (V7.2 Armed: ~52 deg dynamic sprint lean & bigger gallop amplitude!)
    if is_armed:
        pelv_drop = 10.0 * w_idle + (28.0 - 9.0 * bob_cyc) * w_rush + 30.0 * w_imp + 26.0 * w_brake
        pelv_y    = -3.0 * w_idle + (-26.0 - 6.0 * bob_cyc) * w_rush - 40.0 * w_imp - 14.0 * w_brake
        pelv_x    = (6.5 * stride_sin) * w_rush
        p_pitch   = 5.0 * w_idle + (22.0 + 3.5 * (-bob_cyc)) * w_rush + 25.0 * w_imp + 11.0 * w_brake
        p_yaw     = (-12.5 * stride_cos) * w_rush + 5.0 * w_imp
        p_roll    = (-5.8 * stride_sin) * w_rush
    else:
        pelv_drop = 10.0 * w_idle + (24.5 - 8.2 * bob_cyc) * w_rush + 22.0 * w_imp + 25.0 * w_brake
        pelv_y    = -3.0 * w_idle + (-16.0 - 5.0 * bob_cyc) * w_rush - 30.0 * w_imp - 12.0 * w_brake
        pelv_x    = (5.5 * stride_sin) * w_rush + 6.0 * w_imp
        p_pitch   = 6.0 * w_idle + (15.5 + 2.8 * (-bob_cyc)) * w_rush + 16.0 * w_imp + 9.0 * w_brake
        p_yaw     = (-12.0 - 9.0 * stride_cos) * w_rush + 14.0 * w_imp - 4.0 * w_brake
        p_roll    = (-5.5 * stride_sin) * w_rush + 5.0 * w_imp

    pelv_pos = Vector((rest_pos["Hips"].x + pelv_x, rest_pos["Hips"].y + pelv_y, rest_pos["Hips"].z - pelv_drop))
    pm = (Euler((math.radians(p_pitch), math.radians(p_roll), math.radians(p_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    # 2) Spine, Neck, Head & Shoulders (V7.2 Armed: 22 + 3*10 = 52 deg aggressive sprint hunch + full forward shoulder protraction!)
    if is_armed:
        sp_pitch = 2.0 * w_idle + (10.0 + 1.6 * (-bob_cyc)) * w_rush + 12.0 * w_imp + 4.5 * w_brake
        sp_yaw   = (+4.5 * stride_cos) * w_rush
        sp_roll  = (+2.2 * stride_sin) * w_rush
        neck_p   = -3.0 * w_idle - 15.0 * w_rush - 16.0 * w_imp
        head_p   = -4.0 * w_idle - 25.0 * w_rush - 24.0 * w_imp
        head_y   = (-2.5 * stride_cos) * w_rush
    else:
        sp_pitch = 2.5 * w_idle + (6.4 + 1.3 * (-bob_cyc)) * w_rush + 6.5 * w_imp + 3.5 * w_brake
        # Right-shoulder-forward rhino twist during Rush (-6 deg/joint = -18 deg torso!) -> violent +10 deg/joint (+30 deg!) Gore-Ram twist on Impact!
        sp_yaw   = (-5.5 + 2.8 * stride_cos) * w_rush + 11.0 * w_imp - 2.0 * w_brake
        sp_roll  = (+2.2 * stride_sin) * w_rush + 3.5 * w_imp
        neck_p   = -3.0 * w_idle - 7.5 * w_rush - 5.0 * w_imp
        head_p   = -4.0 * w_idle - 15.0 * w_rush - 10.0 * w_imp  # Eyes locked fiercely forward beside leading right deltoid!
        head_y   = (+18.0) * w_rush - 18.0 * w_imp               # Counter-yaw keeps glowing red eyes staring dead straight at player!

    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler((math.radians(sp_pitch), math.radians(sp_yaw), math.radians(sp_roll)), "XYZ").to_quaternion()
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(neck_p), 0.0, 0.0), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(head_p), math.radians(head_y), 0.0), "XYZ").to_quaternion()

    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        if is_armed:
            sh_y = sgn * (-15.0 * w_rush - 17.5 * w_imp - 5.0 * w_brake)
            sh_z = sgn * (5.0 * w_rush + 6.5 * w_imp + 2.0 * w_brake)
        else:
            if side == "Right":
                # Protract massive right shoulder aggressively FORWARD as the rhino battering wedge!
                sh_y = -(-15.0 * w_rush - 18.0 * w_imp)
                sh_z = -(+9.0 * w_rush - 8.0 * w_imp)
            else:
                sh_y = +(10.0 * stride_cos * w_rush + 14.0 * w_imp)
                sh_z = +(-4.0 * w_rush - 6.0 * w_imp)
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # 3) Dynamic 2-Bone Leg IK (seamless Windup -> exact Periodic Bull-Rush -> Heavy Skid-Brake -> Idle!)
    l_idle = Vector((+29.0, -6.0, foot_rest_z))
    r_idle = Vector((-29.0, +6.0, foot_rest_z))
    l_brake = Vector((+33.0, -34.0, foot_rest_z))
    r_brake = Vector((-33.0, +16.0, foot_rest_z))

    l_r_pos, l_r_fp, l_r_fy, l_r_tb = _eval_charge_rush_leg_pose(ph, is_armed, foot_rest_z, toe_len_y, +1.0)
    r_r_pos, r_r_fp, r_r_fy, r_r_tb = _eval_charge_rush_leg_pose(ph + 0.5, is_armed, foot_rest_z, toe_len_y, -1.0)

    for side, sgn, p_r, fp_r, fy_r, tb_r, p_id, p_bk in (
        ("Left", +1.0, l_r_pos, l_r_fp, l_r_fy, l_r_tb, l_idle, l_brake),
        ("Right", -1.0, r_r_pos, r_r_fp, r_r_fy, r_r_tb, r_idle, r_brake),
    ):
        if t_sec < t_r0:
            k_w = smootherstep01(t_sec / t_r0)
            anc = p_id.lerp(p_r, k_w)
            # Clean foot lift during the step into launch stance (Right foot steps back, Left steps forward)
            anc.z = max(foot_rest_z, anc.z + (14.0 if side == "Right" else 10.0) * math.sin(math.pi * k_w))
            fp = fp_r * k_w - 8.0 * math.sin(math.pi * k_w)
            fy = sgn * 5.0 * (1.0 - k_w) + fy_r * k_w
            tb = tb_r * k_w
        elif t_sec <= t_r1:
            anc, fp, fy, tb = p_r, fp_r, fy_r, tb_r
        else:
            tr = (t_sec - t_r1) / max(1e-4, dur_s - t_r1)
            if tr < 0.45:
                k_b = smootherstep01(tr / 0.45)
                anc = p_r.lerp(p_bk, k_b)
                if side == "Right":
                    # Right rear foot swings forward into wide skid-brake stance!
                    anc.z = max(foot_rest_z, anc.z + 18.0 * math.sin(math.pi * k_b))
                fp = fp_r * (1.0 - k_b)
                fy = fy_r * (1.0 - k_b) + sgn * 8.0 * k_b
                tb = tb_r * (1.0 - k_b)
            else:
                k_i = smootherstep01((tr - 0.45) / 0.55)
                anc = p_bk.lerp(p_id, k_i)
                anc.z = max(foot_rest_z, anc.z + (10.0 if side == "Left" else 7.0) * math.sin(math.pi * k_i))
                fp = -6.0 * math.sin(math.pi * k_i)
                fy = sgn * (8.0 * (1.0 - k_i) + 5.0 * k_i)
                tb = 0.0

        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        kp = Vector((sgn * (34.0 + 5.0 * (w_rush + w_brake)), 0.5 * (hip_p.y + anc.y) - 62.0, 0.5 * (hip_p.z + anc.z) + 8.0))
        set_foot_and_toe_world(arm, side, anc, fp, fy, tb, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
    bpy.context.view_layer.update()

    # 4) Arms: Armed Horizontal Battering-Ram vs Unarmed Ferocious Rhino Shoulder-Check
    sp01_wm = rpb.bone_world_mat(arm, "Spine01")
    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation
    sh_mid = 0.5 * (sh_l + sh_r)
    sh_axis = (sh_l - sh_r).normalized()
    fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0))
    fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))

    if is_armed:
        # V7.2 Full-Outstretched Battering-Ram Beam: BOTH arms extended maximally forward throughout the ENTIRE Rush & Impact!
        fwd_reach = 50.0 * w_idle + (74.0 + 3.0 * (-bob_cyc)) * w_rush + 78.0 * w_imp + 54.0 * w_brake
        z_off     = -38.0 * w_idle + (-14.0 + 2.5 * bob_cyc) * w_rush - 11.0 * w_imp - 28.0 * w_brake
        bc = sh_mid + fwd_h * fwd_reach + Vector((0.0, 0.0, z_off))
        diag_amt = w_idle + 0.45 * w_brake
        roll_z = 0.14 * diag_amt + (0.04 * stride_sin) * w_rush
        sh_lvl = Vector((sh_axis.x, sh_axis.y, sh_axis.z * 0.20 + roll_z)).normalized()
        bd = (sh_lvl * (0.94 + 0.06 * (1.0 - diag_amt)) + Vector((0.0, 0.05 * diag_amt, 0.0))).normalized()
        solve_two_hand_beam_pose_v7(
            arm, bc, bd,
            span_cm=94.0,
            min_chest_fwd_cm=48.0,
            max_reach_cm=67.5 if (w_rush > 0.25 or w_imp > 0.15) else 65.5,
            elbow_flare_cm=1.5,
            elbow_drop_cm=12.0 - 3.5 * max(w_rush, w_imp),
            min_z_below_sh=6.0,
        )
        bpy.context.view_layer.update()
        return True
    else:
        # Unarmed Charge:
        #  - Right arm (leading battering shoulder/forearm): tucked tightly across front chest like a steel bulldozer wedge during Rush,
        #    then EXPLODES forward-upward in a crushing gore-ram smash on Impact!
        #  - Left arm: massive driving power-pump out of phase with right leg during Rush, whips wide on Impact!
        for side, sgn, sh in (("Left", +1.0, sh_l), ("Right", -1.0, sh_r)):
            p_idle_h = sh + Vector((sgn * 15.0, -22.0, -45.0))
            if side == "Right":
                # Leading armored right shoulder + forearm shield guard (tucked forward-inward, ZERO chest clip!)
                p_rush_h = sh + Vector((+14.0, -44.0 - 4.0 * (-bob_cyc), -24.0 + 3.0 * bob_cyc))
                p_imp_h  = sh + Vector((+6.0, -64.0, +4.0))    # Explosive upward-forward gore-ram punch!
                p_brk_h  = sh + Vector((-18.0, -34.0, -36.0))
                pole_r   = sh + Vector((-42.0, -10.0, -14.0))  # Right elbow flares powerfully out-front like a battering wedge!
                pole_i   = sh + Vector((-36.0, +16.0, -16.0))
                pole_id  = sh + Vector((-34.0, +26.0, -22.0))
            else:
                # Driving muscular left arm pumping powerfully back & forth!
                swing = stride_cos
                p_rush_h = sh + Vector((+22.0 - 4.0 * swing, -12.0 - 34.0 * swing, -34.0 + 16.0 * swing))
                p_imp_h  = sh + Vector((+42.0, +18.0, -22.0))  # Whips wide back for violent right-shoulder impact torque!
                p_brk_h  = sh + Vector((+26.0, -26.0, -38.0))
                pole_r   = sh + Vector((+38.0, +30.0 - 12.0 * swing, -16.0))
                pole_i   = sh + Vector((+38.0, +34.0, -12.0))
                pole_id  = sh + Vector((+34.0, +26.0, -22.0))

            w_sum = max(1e-4, w_idle + w_rush + w_imp + w_brake)
            tgt = (p_idle_h * w_idle + p_rush_h * w_rush + p_imp_h * w_imp + p_brk_h * w_brake) / w_sum
            pole = (pole_id * (w_idle + w_brake) + pole_r * w_rush + pole_i * w_imp) / w_sum

            dv = tgt - sh
            if dv.length > 66.0:
                tgt = sh + dv.normalized() * 66.0
            rpb.solve_two_bone_ik(arm, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", tgt, pole)
            bpy.context.view_layer.update()

            fa_y = rpb.bone_world_mat(arm, f"{side}ForeArm").to_3x3().col[1].normalized()
            palm_in = Vector((-sgn * 0.88, -0.25, -0.35)).normalized()
            hz = palm_in - fa_y * palm_in.dot(fa_y)
            hz = hz.normalized() if hz.length > 0.2 else Vector((-sgn, 0.0, 0.0))
            hx = fa_y.cross(hz).normalized()
            hz = hx.cross(fa_y).normalized()
            align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hz, strength=0.72)
            bpy.context.view_layer.update()
            hm = rpb.bone_world_mat(arm, f"{side}Hand")
            nm = make_ortho_mat(hx, fa_y, hz).to_4x4()
            nm.translation = hm.translation.copy()
            rpb.set_bone_world_mat(arm, f"{side}Hand", nm)

        bpy.context.view_layer.update()
        return True


def solve_beam_thrust_v7_frame(
    arm,
    u: float,
    t_sec: float,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
) -> bool:
    """V7 MASSIVE TWO-HAND FORWARD PUSH (`A_SupportBeamBrute_BeamThrust`, 1.60s, Contact 0.68..0.88s)!"""
    u_coil   = 0.46 / 1.60
    u_push   = 0.70 / 1.60
    u_hold   = 0.88 / 1.60
    u_recoil = 1.12 / 1.60

    w_coil = bump(u, 0.00, u_coil, u_push - 0.02)
    if u < u_coil:
        w_push = 0.0
    elif u < u_push:
        k = clamp01((u - u_coil) / max(1e-4, u_push - u_coil))
        w_push = k ** 1.75
    elif u <= u_hold:
        w_push = 1.0
    else:
        w_push = 1.0 - smootherstep01((u - u_hold) / max(1e-4, 1.0 - u_hold))

    w_idle = max(0.0, 1.0 - w_coil - w_push)
    shudder = math.sin((t_sec - 0.70) * 135.0) * math.exp(-max(0.0, t_sec - 0.70) * 10.0) if (u_push <= u <= u_hold + 0.04) else 0.0

    pelv_y    = -2.0 * w_idle + 28.0 * w_coil - 38.0 * w_push + 1.2 * shudder
    pelv_drop = 10.0 * w_idle + 21.0 * w_coil + 27.0 * w_push - 1.0 * shudder
    p_pitch   = 4.0 * w_idle - 7.0 * w_coil + 19.0 * w_push + 1.2 * shudder
    p_yaw     = -7.0 * w_coil + 6.0 * w_push
    pelv_pos = Vector((rest_pos["Hips"].x, rest_pos["Hips"].y + pelv_y, rest_pos["Hips"].z - pelv_drop))
    pm = (Euler((math.radians(p_pitch), 0.0, math.radians(p_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    sp_pitch = 2.0 * w_idle - 3.0 * w_coil + 7.2 * w_push + 0.6 * shudder
    sp_yaw   = +2.2 * w_coil - 2.0 * w_push
    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler((math.radians(sp_pitch), math.radians(sp_yaw), 0.0), "XYZ").to_quaternion()
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(4.0 * w_coil - 10.0 * w_push), 0.0, 0.0), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(6.0 * w_coil - 17.0 * w_push), 0.0, 0.0), "XYZ").to_quaternion()

    for side, sgn in (("Left", +1.0), ("Right", -1.0)):
        sh_y = sgn * (+12.0 * w_coil - 16.0 * w_push)
        sh_z = sgn * (-5.0 * w_coil + 5.0 * w_push)
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    foot_rest_z = rest_pos["LeftFoot"].z
    r_idle  = Vector((-29.0, +6.0, foot_rest_z))
    r_brace = Vector((-33.0, +34.0, foot_rest_z))
    l_idle  = Vector((+29.0, -6.0, foot_rest_z))
    l_coil  = Vector((+30.0, +4.0, foot_rest_z))
    l_lunge = Vector((+33.0, -48.0, foot_rest_z))

    if u < u_coil:
        k = smootherstep01(u / u_coil)
        r_anc = r_idle.lerp(r_brace, k)
        r_anc.z = foot_rest_z + 12.0 * math.sin(math.pi * k)
        r_fp = -8.0 * math.sin(math.pi * k)
        l_anc = l_idle.lerp(l_coil, k)
        l_fp = 0.0
    elif u < u_push:
        k = smootherstep01((u - u_coil) / max(1e-4, u_push - u_coil))
        r_anc, r_fp = r_brace, 0.0
        l_anc = l_coil.lerp(l_lunge, k)
        l_anc.z = foot_rest_z + 20.0 * math.sin(math.pi * k)
        l_fp = -14.0 * math.sin(math.pi * k)
    elif u < u_recoil:
        r_anc, r_fp = r_brace, 0.0
        l_anc, l_fp = l_lunge, 0.0
    else:
        k = smootherstep01((u - u_recoil) / max(1e-4, 1.0 - u_recoil))
        r_anc = r_brace.lerp(r_idle, k)
        r_anc.z = foot_rest_z + 10.0 * math.sin(math.pi * k)
        r_fp = -6.0 * math.sin(math.pi * k)
        l_anc = l_lunge.lerp(l_idle, k)
        l_anc.z = foot_rest_z + 12.0 * math.sin(math.pi * k)
        l_fp = -7.0 * math.sin(math.pi * k)

    for side, sgn, anc, fp in (("Left", +1.0, l_anc, l_fp), ("Right", -1.0, r_anc, r_fp)):
        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        kp = Vector((sgn * (34.0 + 4.0 * w_push), 0.5 * (hip_p.y + anc.y) - 64.0, 0.5 * (hip_p.z + anc.z) + 6.0))
        set_foot_and_toe_world(arm, side, anc, fp, sgn * 6.0, 0.0, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
    bpy.context.view_layer.update()

    sp01_wm = rpb.bone_world_mat(arm, "Spine01")
    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation
    sh_mid = 0.5 * (sh_l + sh_r)
    sh_axis = (sh_l - sh_r).normalized()
    fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0))
    fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))

    fwd_reach = 50.0 * w_idle + 45.0 * w_coil + (76.0 + 1.5 * shudder) * w_push
    z_off     = -38.0 * w_idle - 28.0 * w_coil - 13.0 * w_push
    bc = sh_mid + fwd_h * fwd_reach + Vector((0.0, 0.0, z_off))

    diag = w_idle
    bd = Vector((sh_axis.x, sh_axis.y, sh_axis.z * 0.15 + 0.14 * diag)).normalized()

    solve_two_hand_beam_pose_v7(
        arm, bc, bd,
        span_cm=94.0,
        min_chest_fwd_cm=45.0,
        max_reach_cm=67.5 if w_push > 0.2 else 65.5,
        elbow_flare_cm=2.0,
        elbow_drop_cm=12.0 - 3.0 * w_push,
        min_z_below_sh=6.0,
    )
    bpy.context.view_layer.update()
    return True


def solve_beam_sweep_v7_frame(
    arm,
    u: float,
    t_sec: float,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
) -> bool:
    """V7.2 HUGE 145-DEGREE FORWARD HORIZONTAL SWEEP (`A_SupportBeamBrute_BeamSweep`, 1.75s, Contact 0.66..0.92s)!
    Upgraded rock-solid wide grounded warrior lower-body stance (zero knock-knee valgus, zero follow-through pop-up)!
    """
    u_wind  = 0.54 / 1.75
    u_mid   = 0.74 / 1.75
    u_end   = 0.98 / 1.75
    u_hold  = 1.18 / 1.75

    if u < u_wind:
        k = smootherstep01(u / u_wind)
        hip_yaw   = -40.0 * k
        spine_yaw = -12.0 * k
        beam_extra_yaw = -4.0 * k
        w_sweep = 0.0
        w_wind = k
        w_follow = 0.0
    elif u < u_end:
        k_lin = clamp01((u - u_wind) / max(1e-4, u_end - u_wind))
        k_hip = smootherstep01(min(1.0, k_lin * 1.15))
        k_sp  = smootherstep01(max(0.0, (k_lin - 0.06) / 0.94))
        hip_yaw   = -40.0 + (40.0 + 34.0) * k_hip
        spine_yaw = -12.0 + (12.0 + 11.0) * k_sp
        beam_extra_yaw = -4.0 + 10.0 * k_sp
        w_sweep = math.sin(math.pi * k_lin)
        w_wind = 1.0 - k_lin
        w_follow = k_lin
    elif u < u_hold:
        k = smootherstep01((u - u_end) / max(1e-4, u_hold - u_end))
        hip_yaw   = 34.0 + 3.5 * math.sin(math.pi * k)
        spine_yaw = 11.0 + 1.5 * math.sin(math.pi * k)
        beam_extra_yaw = 6.0 + 1.5 * math.sin(math.pi * k)
        w_sweep = 0.0
        w_wind = 0.0
        w_follow = 1.0
    else:
        k = smootherstep01((u - u_hold) / max(1e-4, 1.0 - u_hold))
        hip_yaw   = 34.0 * (1.0 - k)
        spine_yaw = 11.0 * (1.0 - k)
        beam_extra_yaw = 6.0 * (1.0 - k)
        w_sweep = 0.0
        w_wind = 0.0
        w_follow = 1.0 - k

    # Partition unity cleanly across base states (w_idle + w_wind + w_follow == 1.0 everywhere!)
    w_idle = max(0.0, 1.0 - w_wind - w_follow)

    # Low, heavy, rock-solid center of gravity strictly inside wide grounded warrior stance!
    # Stays deeply crouched 28 cm down through follow-through so BOTH front & rear knees remain powerfully bent!
    pelv_x    = -10.0 * w_wind + 4.0 * w_follow
    pelv_y    = -2.0 * w_idle + 6.0 * w_wind - 12.0 * w_follow - 7.0 * w_sweep
    pelv_drop = 12.0 * w_idle + 24.0 * w_wind + 28.0 * w_follow + 5.0 * w_sweep
    p_pitch   = 5.0 * w_idle + 10.0 * w_wind + 13.0 * w_follow + 8.0 * w_sweep
    p_roll    = -4.0 * w_wind + 4.0 * w_follow
    pelv_pos = Vector((rest_pos["Hips"].x + pelv_x, rest_pos["Hips"].y + pelv_y, rest_pos["Hips"].z - pelv_drop))
    pm = (Euler((math.radians(p_pitch), math.radians(p_roll), math.radians(hip_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    sp_pitch = 2.0 * w_idle + 3.5 * w_wind + 4.5 * w_follow + 3.5 * w_sweep
    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler((math.radians(sp_pitch), math.radians(spine_yaw), 0.0), "XYZ").to_quaternion()
    total_body_yaw = hip_yaw + 3.0 * spine_yaw
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(-6.0 * w_sweep - 3.0 * w_follow), math.radians(-total_body_yaw * 0.35), 0.0), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(-11.0 * w_sweep - 5.0 * w_follow), math.radians(-total_body_yaw * 0.55), 0.0), "XYZ").to_quaternion()

    for side, sgn in (("Left", +1.0), ("Right", -1.0)):
        sh_y = sgn * (-9.5 * w_sweep - 5.0 * w_follow)
        sh_z = sgn * (+3.0 * w_sweep)
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # Wide, heavy, planted warrior footwork (stance width 76..84 cm; BOTH knees stay deeply bent & rooted through Follow-Through!)
    foot_rest_z = rest_pos["LeftFoot"].z
    r_idle  = Vector((-32.0, +6.0, foot_rest_z))
    r_plant = Vector((-38.0, +8.0, foot_rest_z))
    l_idle  = Vector((+32.0, -6.0, foot_rest_z))
    l_wind  = Vector((+38.0, -4.0, foot_rest_z))
    l_lunge = Vector((+44.0, -30.0, foot_rest_z))

    if u < u_wind:
        k = smootherstep01(u / u_wind)
        r_anc = r_idle.lerp(r_plant, k)
        r_anc.z = foot_rest_z + 7.5 * math.sin(math.pi * k)
        r_fy = -8.0 - 16.0 * k
        r_fp = -4.0 * math.sin(math.pi * k)
        l_anc = l_idle.lerp(l_wind, k)
        l_anc.z = foot_rest_z + 4.0 * math.sin(math.pi * k)
        l_fy = +8.0 - 4.0 * k
        l_fp = 0.0
    elif u < u_mid:
        k = smootherstep01((u - u_wind) / max(1e-4, u_mid - u_wind))
        r_anc, r_fp, r_fy = r_plant, 0.0, -24.0 + 36.0 * k
        l_anc = l_wind.lerp(l_lunge, k)
        l_anc.z = foot_rest_z + 11.0 * math.sin(math.pi * k)
        l_fp = -7.0 * math.sin(math.pi * k)
        l_fy = +4.0 + 26.0 * k
    elif u < u_hold:
        r_anc, r_fp, r_fy = r_plant, 0.0, +12.0
        l_anc, l_fp, l_fy = l_lunge, 0.0, +30.0
    else:
        k = smootherstep01((u - u_hold) / max(1e-4, 1.0 - u_hold))
        r_anc = r_plant.lerp(r_idle, k)
        r_anc.z = foot_rest_z + 7.5 * math.sin(math.pi * k)
        r_fp = -4.0 * math.sin(math.pi * k)
        r_fy = +12.0 * (1.0 - k) - 8.0 * k
        l_anc = l_lunge.lerp(l_idle, k)
        l_anc.z = foot_rest_z + 9.0 * math.sin(math.pi * k)
        l_fp = -5.0 * math.sin(math.pi * k)
        l_fy = +30.0 * (1.0 - k) + 8.0 * k

    # Right-hand rule around +Z: Rz(fy)*(0,-1,0) = (+sin(fy), -cos(fy), 0) -> knees track strictly OUTWARD over boots!
    for side, sgn, anc, fp, fy in (("Left", +1.0, l_anc, l_fp, l_fy), ("Right", -1.0, r_anc, r_fp, r_fy)):
        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        k_rad = math.radians(fy)
        k_fwd = Vector((math.sin(k_rad), -math.cos(k_rad), 0.0))
        k_out = Vector((math.cos(k_rad), math.sin(k_rad), 0.0)) * sgn
        kp = 0.5 * (hip_p + anc) + k_fwd * 62.0 + k_out * 18.0 + Vector((0.0, 0.0, 6.0))
        set_foot_and_toe_world(arm, side, anc, fp, fy, 0.0, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
    bpy.context.view_layer.update()

    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation
    sh_mid = 0.5 * (sh_l + sh_r)
    sh_axis_xy = Vector((sh_l.x - sh_r.x, sh_l.y - sh_r.y, 0.0)).normalized()
    q_extra = Quaternion((0.0, 0.0, 1.0), math.radians(beam_extra_yaw))
    bdir_xy = (q_extra @ sh_axis_xy).normalized()
    fwd_live = Vector((bdir_xy.y, -bdir_xy.x, 0.0)).normalized()
    if fwd_live.dot(Vector((0.0, -1.0, 0.0))) < -0.6:
        fwd_live = -fwd_live
    beam_tilt_z = 0.14 * w_idle - 0.10 * w_wind + 0.02 * w_sweep + 0.08 * w_follow
    bd = Vector((bdir_xy.x, bdir_xy.y, beam_tilt_z)).normalized()

    fwd_reach = 50.0 * w_idle + 54.0 * w_wind + 64.0 * w_follow + 26.0 * w_sweep
    z_off     = -38.0 * w_idle - 26.0 * w_wind - 22.0 * w_follow + 4.0 * w_sweep
    bc = sh_mid + fwd_live * fwd_reach + Vector((0.0, 0.0, z_off))

    solve_two_hand_beam_pose_v7(
        arm, bc, bd,
        span_cm=92.0,
        min_chest_fwd_cm=46.0,
        max_reach_cm=67.5 if w_sweep > 0.2 else 65.5,
        elbow_flare_cm=2.0,
        elbow_drop_cm=13.0,
        min_z_below_sh=8.0,
    )
    bpy.context.view_layer.update()
    return True


def solve_hit_v8_frame(
    arm,
    u: float,
    t_sec: float,
    is_armed: bool,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
) -> bool:
    """V8 WEIGHTY, ORGANIC HARD-STAGGER / POISE-BREAK HIT REACTION (`ArmedHit` & `Hit`, 1.15s):
      - Starts (u=0) & ends (u=1) in exact ArmedIdle/UnarmedIdle stance for zero-snap crossfades!
      - [0.00..0.18s] Crisp heavy impact flinch: torso jolts back-right, right boot steps back 20 cm
                      to catch 170 kg weight, knees deeply absorb shock (zero statue legs!).
      - [0.18..0.66s] Heavy counter-hunch recovery heave & head shake catching balance.
      - [0.66..1.15s] Authoritative step back forward into squared combat stance!
    """
    u_peak  = 0.18 / 1.15
    u_hunch = 0.50 / 1.15
    u_step2 = 0.72 / 1.15

    # Sharp impact envelope peaking cleanly at t=0.18s, then weighty secondary forward-left recovery heave!
    if u <= u_peak:
        w_imp = smootherstep01(u / max(1e-4, u_peak))
    else:
        w_imp = 1.0 - smootherstep01((u - u_peak) / max(1e-4, 0.74 - u_peak))
    w_hunch = bump(u, u_peak * 0.70, u_hunch, 0.94)
    w_brace = plateau(u, 0.02, u_peak + 0.04, u_step2, 0.96)
    w_idle  = clamp01(1.0 - max(w_imp, w_hunch, w_brace))

    # 1) Heavy Pelvis Recoil + Deep Knee Shock Absorption + Counter-Heave
    pelv_x    = -8.5 * w_imp + 4.5 * w_hunch
    pelv_y    = -2.0 * w_idle + 16.0 * w_imp + 6.0 * w_hunch
    pelv_drop = 10.5 * w_idle + 22.0 * w_imp + 19.0 * w_hunch + 6.0 * w_brace * (1.0 - w_imp)
    p_pitch   = 4.5 * w_idle - 13.0 * w_imp + 13.5 * w_hunch
    p_yaw     = -18.0 * w_imp + 7.5 * w_hunch
    p_roll    = -6.5 * w_imp + 4.0 * w_hunch

    pelv_pos = Vector((rest_pos["Hips"].x + pelv_x, rest_pos["Hips"].y + pelv_y, rest_pos["Hips"].z - pelv_drop))
    pm = (Euler((math.radians(p_pitch), math.radians(p_roll), math.radians(p_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    # 2) Organic Spine Whip + Helmeted Head Recoil & Shake (never stares stiffly straight at ceiling!)
    sp_pitch = 2.0 * w_idle - 5.2 * w_imp + 5.8 * w_hunch
    sp_yaw   = -5.0 * w_imp + 2.5 * w_hunch
    sp_roll  = -2.2 * w_imp + 1.6 * w_hunch
    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler((math.radians(sp_pitch), math.radians(sp_yaw), math.radians(sp_roll)), "XYZ").to_quaternion()

    head_shake = math.sin((u - u_peak) * 2.0 * math.pi * 1.65) * bump(u, u_peak, 0.56, 0.90)
    neck_p = -3.0 * w_idle - 9.0 * w_imp + 11.0 * w_hunch
    head_p = -3.0 * w_idle - 13.0 * w_imp + 14.0 * w_hunch
    head_y = -11.0 * w_imp + 13.0 * head_shake
    head_r = -6.0 * w_imp + 7.0 * head_shake
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(neck_p), math.radians(head_y * 0.35), math.radians(head_r * 0.35)), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(head_p), math.radians(head_y * 0.65), math.radians(head_r * 0.65)), "XYZ").to_quaternion()

    for side, sgn in (("Left", +1.0), ("Right", -1.0)):
        # Left shoulder jolts backward on hit; both hunch forward during recovery heave
        sh_y = sgn * ((+10.0 if side == "Left" else -4.0) * w_imp - 8.0 * w_hunch)
        sh_z = sgn * ((+6.0 * w_imp) + 4.0 * w_hunch)
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # 3) Real Staggering Footwork: Right boot steps cleanly back to brace 170 kg mass, then steps back forward!
    foot_rest_z = rest_pos["LeftFoot"].z
    r_idle  = Vector((-30.0, +6.0, foot_rest_z))
    r_brace = Vector((-38.0, +25.0, foot_rest_z))
    l_idle  = Vector((+30.0, -6.0, foot_rest_z))
    l_brace = Vector((+33.0, -9.0, foot_rest_z))

    if u < u_peak + 0.04:
        k = smootherstep01(u / max(1e-4, u_peak + 0.04))
        r_anc = r_idle.lerp(r_brace, k)
        r_anc.z = foot_rest_z + 7.0 * math.sin(math.pi * k)
        r_fp = -6.0 * math.sin(math.pi * k)
        r_fy = -7.0 - 11.0 * k
        l_anc = l_idle.lerp(l_brace, k)
        l_fp = 0.0
        l_fy = +7.0 - 3.0 * k
    elif u < u_step2:
        r_anc, r_fp, r_fy = r_brace, 0.0, -18.0
        l_anc, l_fp, l_fy = l_brace, 0.0, +4.0
    else:
        k = smootherstep01((u - u_step2) / max(1e-4, 1.0 - u_step2))
        r_anc = r_brace.lerp(r_idle, k)
        r_anc.z = foot_rest_z + 7.5 * math.sin(math.pi * k)
        r_fp = -5.0 * math.sin(math.pi * k)
        r_fy = -18.0 * (1.0 - k) - 7.0 * k
        l_anc = l_brace.lerp(l_idle, k)
        l_anc.z = foot_rest_z + 2.5 * math.sin(math.pi * k)
        l_fp = 0.0
        l_fy = +4.0 * (1.0 - k) + 7.0 * k

    for side, sgn, anc, fp, fy in (("Left", +1.0, l_anc, l_fp, l_fy), ("Right", -1.0, r_anc, r_fp, r_fy)):
        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        k_rad = math.radians(fy)
        k_fwd = Vector((math.sin(k_rad), -math.cos(k_rad), 0.0))
        k_out = Vector((math.cos(k_rad), math.sin(k_rad), 0.0)) * sgn
        kp = 0.5 * (hip_p + anc) + k_fwd * 62.0 + k_out * 18.0 + Vector((0.0, 0.0, 6.0))
        set_foot_and_toe_world(arm, side, anc, fp, fy, 0.0, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
    bpy.context.view_layer.update()

    # 4) Expressive Arms: Armed V7 Zero-Kink Beam Recoil vs Unarmed Defensive Flinch Guard
    sp01_wm = rpb.bone_world_mat(arm, "Spine01")
    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation
    sh_mid = 0.5 * (sh_l + sh_r)
    sh_axis = (sh_l - sh_r).normalized()
    fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0))
    fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))
    fwd_use = (fwd_h * 0.65 + Vector((0.0, -1.0, 0.0)) * 0.35).normalized()

    if is_armed:
        # 18 kg beam jolts up-tight toward guard on impact, then dips heavily forward-low on counter-heave!
        fwd_reach = 50.0 - 3.0 * w_imp + 3.5 * w_hunch
        z_off     = -38.0 + 11.5 * w_imp - 5.0 * w_hunch
        bc = sh_mid + fwd_use * fwd_reach + Vector((0.0, 0.0, z_off))
        sh_xy = Vector((sh_axis.x, sh_axis.y * 0.55, 0.0))
        sh_xy = sh_xy.normalized() if sh_xy.length > 0.25 else Vector((1.0, 0.0, 0.0))
        beam_tilt_z = 0.16 + 0.12 * w_imp - 0.10 * w_hunch
        bd = Vector((sh_xy.x, sh_xy.y, beam_tilt_z)).normalized()
        solve_two_hand_beam_pose_v7(
            arm, bc, bd,
            span_cm=92.0,
            min_chest_fwd_cm=46.0,
            max_reach_cm=65.5,
            elbow_flare_cm=2.0,
            elbow_drop_cm=13.0,
            min_z_below_sh=8.0,
        )
    else:
        for side, sgn, sh in (("Left", +1.0, sh_l), ("Right", -1.0, sh_r)):
            p_idle_h = sh + Vector((sgn * 15.0, -22.0, -45.0))
            if side == "Left":
                # Left forearm snaps up across chest/chin defensively on impact -> heavy brawler hunch!
                p_imp_h   = sh + Vector((-2.0, -38.0, -12.0))
                p_hunch_h = sh + Vector((+12.0, -30.0, -34.0))
                pole_id   = sh + Vector((+34.0, +26.0, -22.0))
                pole_imp  = sh + Vector((+42.0, -14.0, -18.0))
            else:
                # Right heavy arm flings back-outward for natural mass counterbalance -> draws tight!
                p_imp_h   = sh + Vector((-30.0, +2.0, -34.0))
                p_hunch_h = sh + Vector((-18.0, -28.0, -36.0))
                pole_id   = sh + Vector((-34.0, +26.0, -22.0))
                pole_imp  = sh + Vector((-36.0, +34.0, -10.0))
            w_other = max(0.0, 1.0 - w_imp - w_hunch)
            w_s = max(1e-4, w_other + w_imp + w_hunch)
            tgt = (p_idle_h * w_other + p_imp_h * w_imp + p_hunch_h * w_hunch) / w_s
            pole = (pole_id * (w_other + w_hunch) + pole_imp * w_imp) / w_s
            dv = tgt - sh
            if dv.length > 65.0:
                tgt = sh + dv.normalized() * 65.0
            rpb.solve_two_bone_ik(arm, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", tgt, pole)
            bpy.context.view_layer.update()
            fa_y = rpb.bone_world_mat(arm, f"{side}ForeArm").to_3x3().col[1].normalized()
            palm_in = Vector((-sgn * 0.88, -0.25, -0.35)).normalized()
            hz = palm_in - fa_y * palm_in.dot(fa_y)
            hz = hz.normalized() if hz.length > 0.2 else Vector((-sgn, 0.0, 0.0))
            hx = fa_y.cross(hz).normalized()
            hz = hx.cross(fa_y).normalized()
            align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hz, strength=0.72)
            bpy.context.view_layer.update()
            hm = rpb.bone_world_mat(arm, f"{side}Hand")
            nm = make_ortho_mat(hx, fa_y, hz).to_4x4()
            nm.translation = hm.translation.copy()
            rpb.set_bone_world_mat(arm, f"{side}Hand", nm)

    bpy.context.view_layer.update()
    return True


def solve_dizzy_stagger_v8_frame(
    arm,
    u: float,
    t_sec: float,
    is_armed: bool,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
) -> bool:
    """V8 100% SEAMLESS PERIODIC LOOPING STUN / DIZZY SWAY (`ArmedStagger` & `Stagger`, 2.40s, loop=True)!
    Designed specifically for `MonsterStunPresentation.cpp`'s `FMath::Fmod(SwayTime, Length)` loop:
      - Exact C-infinity periodic harmonics (u=0 == u=1, zero loop pop!).
      - Asymmetric heavy figure-8 body reel with buckling/recovering knees & groggy head loll.
      - Armed: drooping heavy timber beam lagging organically in V7 zero-kink grip (wrist <= 23 deg).
      - Unarmed: left massive fist clutching/reeling near bruised temple while right arm dangles & sways!
    """
    th1 = 2.0 * math.pi * u
    th2 = 4.0 * math.pi * u

    # 1) Groggy Figure-8 Weight Shift + Buckling Knee Pump (shifts weight left <-> right with sluggish lag!)
    sway_x = math.sin(th1)
    sway_c = math.cos(th1)
    dip2   = math.sin(th2 - 0.35)
    cos2   = math.cos(th2)

    pelv_x    = 13.5 * sway_x
    pelv_y    = +5.0 + 7.5 * dip2
    pelv_drop = 20.5 + 5.5 * cos2
    p_pitch   = 11.5 + 4.0 * dip2
    p_yaw     = 11.0 * math.cos(th1 - 0.35)
    p_roll    = 6.0 * math.sin(th1 - 0.45)

    pelv_pos = Vector((rest_pos["Hips"].x + pelv_x, rest_pos["Hips"].y + pelv_y, rest_pos["Hips"].z - pelv_drop))
    pm = (Euler((math.radians(p_pitch), math.radians(p_roll), math.radians(p_yaw)), "XYZ").to_matrix() @ rest_rot["Hips"]).to_4x4()
    pm.translation = pelv_pos
    rpb.set_bone_world_mat(arm, "Hips", pm)

    # 2) Slumped Reeling Spine + Heavy Dazed Head Loll (phase-lagged behind pelvis for real 170 kg mass!)
    sp_pitch = 5.2 + 2.2 * math.sin(th2 - 0.65)
    sp_yaw   = 5.5 * math.cos(th1 - 0.60)
    sp_roll  = 4.8 * math.sin(th1 - 0.70)
    for bn in ("Spine02", "Spine01", "Spine"):
        arm.pose.bones[bn].rotation_quaternion = Euler((math.radians(sp_pitch), math.radians(sp_yaw), math.radians(sp_roll)), "XYZ").to_quaternion()

    neck_p = 12.0 + 4.5 * math.sin(th2 - 0.95)
    head_p = 15.0 + 7.5 * math.sin(th2 - 1.15)
    head_y = 22.0 * math.sin(th1 - 1.05)
    head_r = 14.5 * math.cos(th1 - 0.95)
    arm.pose.bones["neck"].rotation_quaternion = Euler((math.radians(neck_p), math.radians(head_y * 0.35), math.radians(head_r * 0.35)), "XYZ").to_quaternion()
    arm.pose.bones["Head"].rotation_quaternion = Euler((math.radians(head_p), math.radians(head_y * 0.65), math.radians(head_r * 0.65)), "XYZ").to_quaternion()

    for side, sgn in (("Left", +1.0), ("Right", -1.0)):
        sh_y = sgn * (-6.0 + 5.0 * math.sin(th1 - 0.55) * sgn)
        sh_z = sgn * (-4.0 + 3.5 * sway_c * sgn)
        arm.pose.bones[f"{side}Shoulder"].rotation_quaternion = Euler((0.0, math.radians(sh_y), math.radians(sh_z)), "XYZ").to_quaternion()
    bpy.context.view_layer.update()

    # 3) Wide Grounded Staggered Stance (rock-solid planted boots absorbing the dizzy sway; subtle heel rock!)
    foot_rest_z = rest_pos["LeftFoot"].z
    l_anc = Vector((+36.0, -8.0, foot_rest_z))
    r_anc = Vector((-36.0, +10.0, foot_rest_z))
    # Subtle micro heel-lift on unweighted side as his 170 kg weight shifts heavily left <-> right!
    l_unw = max(0.0, -sway_x) ** 2.0
    r_unw = max(0.0, +sway_x) ** 2.0
    l_anc.z = foot_rest_z + 2.2 * l_unw
    r_anc.z = foot_rest_z + 2.2 * r_unw
    l_fp = -4.5 * l_unw
    r_fp = -4.5 * r_unw
    l_fy = +12.0
    r_fy = -14.0

    for side, sgn, anc, fp, fy in (("Left", +1.0, l_anc, l_fp, l_fy), ("Right", -1.0, r_anc, r_fp, r_fy)):
        hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
        k_rad = math.radians(fy)
        k_fwd = Vector((math.sin(k_rad), -math.cos(k_rad), 0.0))
        k_out = Vector((math.cos(k_rad), math.sin(k_rad), 0.0)) * sgn
        kp = 0.5 * (hip_p + anc) + k_fwd * 62.0 + k_out * 20.0 + Vector((0.0, 0.0, 6.0))
        set_foot_and_toe_world(arm, side, anc, fp, fy, 0.0, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
    bpy.context.view_layer.update()

    # 4) Dizzy Arms: Armed Drooping Heavy Beam Lag vs Unarmed Head-Clutch + Dangling Counterbalance Arm!
    sp01_wm = rpb.bone_world_mat(arm, "Spine01")
    sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
    sh_r = rpb.bone_world_mat(arm, "RightArm").translation
    sh_mid = 0.5 * (sh_l + sh_r)
    sh_axis = (sh_l - sh_r).normalized()
    fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0))
    fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))
    fwd_use = (fwd_h * 0.65 + Vector((0.0, -1.0, 0.0)) * 0.35).normalized()

    if is_armed:
        fwd_reach = 49.0 + 3.0 * math.sin(th2 - 0.55)
        z_off     = -43.0 + 4.5 * math.cos(th2 - 0.45)
        bc = sh_mid + fwd_use * fwd_reach + Vector((0.0, 0.0, z_off))
        sh_xy = Vector((sh_axis.x, sh_axis.y * 0.65, 0.0))
        sh_xy = sh_xy.normalized() if sh_xy.length > 0.25 else Vector((1.0, 0.0, 0.0))
        beam_tilt_z = 0.08 + 0.16 * math.sin(th1 - 0.85)
        bd = Vector((sh_xy.x, sh_xy.y, beam_tilt_z)).normalized()
        solve_two_hand_beam_pose_v7(
            arm, bc, bd,
            span_cm=92.0,
            min_chest_fwd_cm=45.0,
            max_reach_cm=65.5,
            elbow_flare_cm=2.0,
            elbow_drop_cm=14.0,
            min_z_below_sh=10.0,
        )
    else:
        head_p_w = rpb.bone_world_mat(arm, "Head").translation
        for side, sgn, sh in (("Left", +1.0, sh_l), ("Right", -1.0, sh_r)):
            if side == "Left":
                # Left massive hand raised beside aching temple/brow (+30 cm left, -30 cm fwd -> guaranteed zero helmet clip!)
                tgt = head_p_w + Vector((+30.0 + 4.0 * math.sin(th1 - 0.8), -30.0 + 3.5 * sway_c, -9.0 + 4.5 * math.sin(th2 - 0.9)))
                pole = sh + Vector((+44.0, -24.0, -12.0))
                palm_in = Vector((-0.85, +0.42, -0.15)).normalized()
            else:
                # Right heavy arm dangling low & swaying sluggishly out-front for balance
                tgt = sh + Vector((-18.0 + 8.5 * math.sin(th1 - 0.65), -24.0 + 7.0 * sway_c, -47.0 + 5.0 * cos2))
                pole = sh + Vector((-34.0, +18.0, -24.0))
                palm_in = Vector((+0.88, -0.25, -0.35)).normalized()
            dv = tgt - sh
            if dv.length > 65.0:
                tgt = sh + dv.normalized() * 65.0
            rpb.solve_two_bone_ik(arm, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", tgt, pole)
            bpy.context.view_layer.update()
            fa_y = rpb.bone_world_mat(arm, f"{side}ForeArm").to_3x3().col[1].normalized()
            hz = palm_in - fa_y * palm_in.dot(fa_y)
            hz = hz.normalized() if hz.length > 0.2 else Vector((-sgn, 0.0, 0.0))
            hx = fa_y.cross(hz).normalized()
            hz = hx.cross(fa_y).normalized()
            align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hz, strength=0.72)
            bpy.context.view_layer.update()
            hm = rpb.bone_world_mat(arm, f"{side}Hand")
            nm = make_ortho_mat(hx, fa_y, hz).to_4x4()
            nm.translation = hm.translation.copy()
            rpb.set_bone_world_mat(arm, f"{side}Hand", nm)

    bpy.context.view_layer.update()
    return True


def place_intact_beam_dual_palm(arm, beam_obj) -> None:
    if beam_obj is None:
        return
    if beam_obj.parent is not None:
        beam_obj.parent = None
    l_wm = rpb.bone_world_mat(arm, "LeftHand")
    r_wm = rpb.bone_world_mat(arm, "RightHand")
    l_palm = l_wm @ Vector((0.0, PALM_Y_OFFSET_CM, PALM_Z_OFFSET_CM))
    r_palm = r_wm @ Vector((0.0, PALM_Y_OFFSET_CM, PALM_Z_OFFSET_CM))
    span = l_palm - r_palm
    if span.length < 15.0:
        return
    by = span.normalized()
    bx = Vector((0.0, -1.0, 0.0))
    bx = bx - by * bx.dot(by)
    if bx.length < 1e-4:
        bx = Vector((0.0, 0.0, 1.0)) - by * by.z
    bx.normalize()
    bz = bx.cross(by).normalized()
    bx = by.cross(bz).normalized()
    wm = make_ortho_mat(bx, by, bz).to_4x4()
    wm.translation = 0.5 * (l_palm + r_palm)
    beam_obj.matrix_world = wm


def setup_qa_scene(arm, body) -> Tuple[bpy.types.Object, bpy.types.Object | None]:
    scene = bpy.context.scene
    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = True
            mod.show_render = True

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.18

    scene.world = bpy.data.worlds.new("V5W")
    scene.world.use_nodes = True
    wnt = scene.world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs[0].default_value = (0.14, 0.15, 0.16, 1.0)
    wbg.inputs[1].default_value = 0.95
    wnt.links.new(wbg.outputs[0], wout.inputs[0])

    for nm, rot_d, e, col in (("QKey", (50, 0, -35), 3.8, (1, 0.97, 0.92)), ("QFill", (68, 0, 52), 1.35, (0.82, 0.9, 1)), ("QRim", (124, 0, 175), 2.1, (0.9, 0.95, 1))):
        ld = bpy.data.lights.new(nm, "SUN")
        ld.energy = e
        ld.angle = math.radians(16)
        ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.rotation_euler = tuple(math.radians(a) for a in rot_d)

    bpy.ops.mesh.primitive_plane_add(size=1400, location=(0, 0, -0.1))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("QGnd")
    gm.use_nodes = True
    gnt = gm.node_tree
    gnt.nodes.clear()
    gout = gnt.nodes.new("ShaderNodeOutputMaterial")
    gbsdf = gnt.nodes.new("ShaderNodeBsdfPrincipled")
    gbsdf.inputs["Base Color"].default_value = (0.055, 0.058, 0.062, 1.0)
    gbsdf.inputs["Roughness"].default_value = 0.88
    gnt.links.new(gbsdf.outputs[0], gout.inputs[0])
    gnd.data.materials.append(gm)

    cd = bpy.data.cameras.new("QCam")
    cd.lens = 38.0
    cd.clip_start, cd.clip_end = 1.0, 5000.0
    cam = bpy.data.objects.new("QCam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Align HalfL/HalfR with outward grip shift (+8cm) so at span=80cm both jagged tips meet FLUSH at exact center!
    for hname, sgn_out in (("SM_SupportBeam_HalfL", +1.0), ("SM_SupportBeam_HalfR", -1.0)):
        ho = bpy.data.objects.get(hname)
        if ho and ho.parent_bone:
            blen = arm.data.bones[ho.parent_bone].length
            ho.matrix_basis = (
                Matrix.Translation(Vector((0.0, -blen, 0.0)))
                @ Matrix.Translation(Vector((sgn_out * HALF_OUTWARD_SHIFT_CM, PALM_Y_OFFSET_CM, PALM_Z_OFFSET_CM)))
                @ Euler((0.0, 0.0, math.radians(-90.0)), "XYZ").to_matrix().to_4x4()
            )
    return cam, bpy.data.objects.get("SM_SupportBeam_Intact")


def render_qa_and_gif(arm, body, spec: Dict[str, Any], T_dst: int, fps: int) -> None:
    clip_name = spec["clip"]
    scene = bpy.context.scene
    cam, beam_obj = setup_qa_scene(arm, body)

    def set_props(pmode: str) -> None:
        for name, vis in (
            ("SM_SupportBeamBrute_Helmet", True),
            ("SM_SupportBeam_Intact", pmode == "intact"),
            ("SM_SupportBeam_HalfL", pmode == "halves"),
            ("SM_SupportBeam_HalfR", pmode == "halves"),
        ):
            o = bpy.data.objects.get(name)
            if o:
                o.hide_render = not vis
                o.hide_viewport = not vis
        bpy.context.view_layer.update()
        if pmode == "intact":
            place_intact_beam_dual_palm(arm, beam_obj)
            bpy.context.view_layer.update()

    # 1) Static keyframe strips (480x480)
    scene.render.resolution_x = 480
    scene.render.resolution_y = 480
    scene.cycles.samples = 14
    is_walk = (spec["mode"] == "walk_hybrid")
    if is_walk:
        cam.data.lens = 40.0
        cam.location = Vector((-335, -185, 118))
        cam.rotation_euler = (Vector((0, -10, 92)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    else:
        cam.data.lens = 38.0
        cam.location = Vector((-215, -345, 148))
        cam.rotation_euler = (Vector((0, -24, 108)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    for idx, (qf, qprop) in enumerate(spec["qa_fracs"]):
        fr = int(round(float(qf) * (T_dst - 1)))
        scene.frame_set(fr)
        set_props(qprop)
        scene.render.filepath = str(REV_DIR / f"_tmp_v5_{clip_name}_{idx}.png")
        bpy.ops.render.render(write_still=True)

        # 2) Animated GIF frames (360x360 @ 18-20fps -> silky smooth visual audit of explosive sprint continuity!)
    if spec.get("gif", False):
        scene.render.resolution_x = 360
        scene.render.resolution_y = 360
        scene.cycles.samples = 10
        n_gif = 48 if spec["mode"] == "armed_charge_v11_sprint" else max(14, min(36, int(round(spec["duration"] * 14.0))))
        gif_dir = REV_DIR / f"_gif_{clip_name}"
        gif_dir.mkdir(parents=True, exist_ok=True)
        for gi in range(n_gif):
            u = gi / float(n_gif if spec.get("loop") else max(1, n_gif - 1))
            fr = int(round(u * (T_dst - 1)))
            scene.frame_set(fr)
            gp = spec.get("gif_prop", "none")
            if gp == "beam_break_auto":
                t_s = fr / float(fps)
                pmode = "intact" if t_s < 0.62 else ("halves" if t_s < 1.54 else "none")
            else:
                pmode = gp
            set_props(pmode)
            scene.render.filepath = str(gif_dir / f"f_{gi:03d}.png")
            bpy.ops.render.render(write_still=True)


def retarget_one(spec: Dict[str, Any], presets: Dict[str, Dict[str, List[float]]]) -> Dict[str, Any]:
    clip_name = spec["clip"]
    mode = spec["mode"]
    out_fbx = EXP_ANIM_DIR / f"{clip_name}.fbx"
    fps = 60
    dur = float(spec["duration"])
    is_loop = bool(spec.get("loop", False))
    T_dst = max(12, int(round(dur * fps)) + 1)

    knots = None
    auto_wc = False
    if mode == "beam_thrust_unified":
        # Warp brute_beam_thrust_v02 (peak fwd at u_src=0.69) -> crisp anticipation -> peak ram at u_dst=0.47 (0.85s) -> hitstop -> recovery!
        knots = [(0.00, 0.00), (0.30, 0.34), (0.47, 0.69), (0.56, 0.74), (1.00, 1.00)]
    elif mode == "unarmed_slam_unified":
        # Warp brute_unarmed_slam_v01 (peak overhead at u_src=0.34, floor impact at u_src=0.53) -> towering raise (0.34=0.49s) -> explosive smash (0.52=0.75s) -> hitstop (0.60=0.87s) -> rise!
        knots = [(0.00, 0.00), (0.34, 0.34), (0.52, 0.54), (0.60, 0.59), (1.00, 1.00)]
    elif mode == "walk_hybrid":
        auto_wc = True

    R_60, trans_60 = load_smpl_tracks(Path(spec["npz"]), T_dst, fps, is_loop, knots=knots, auto_walk_cycle=auto_wc)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = rpb.find_armature()
    body = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == arm and o.name == "SK_SupportBeamBrute")
    arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm.animation_data.action = act
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = False

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()

    bone_map = rpb.resolve_bone_map(arm, None)
    bone_map["Spine1"] = "Spine02"
    bone_map["Spine2"] = "Spine01"
    bone_map["Spine3"] = "Spine"

    rest_rot = {rn: rpb.bone_world_mat(arm, rn).to_3x3().normalized() for rn in arm.pose.bones.keys()}
    rest_pos = {rn: rpb.bone_world_mat(arm, rn).translation.copy() for rn in arm.pose.bones.keys()}
    tpose_rot = compute_canonical_tpose_rotations(bone_map, rest_rot)

    pelvis_name = "Hips"
    foot_rest_z = 0.5 * (rest_pos["LeftFoot"].z + rest_pos["RightFoot"].z)
    toe_rest_z = 0.5 * ((arm.matrix_world @ arm.data.bones["LeftToeBase"].head_local).z +
                        (arm.matrix_world @ arm.data.bones["RightToeBase"].head_local).z)
    trans_scale = 116.0
    smpl_order = [0, 3, 6, 9, 12, 15, 13, 16, 18, 20, 14, 17, 19, 21, 1, 4, 7, 10, 2, 5, 8, 11]

    # Pre-compute spring-lagged heavy timber beam trajectory for ArmedIdle, ArmedWalk, & V10 Neural ArmedCharge!
    beam_c_track = None
    beam_d_track = None
    charge_v10_tracks = None
    if mode == "armed_charge_v11_sprint":
        ram_p = Path(spec["ram_npz"]) if spec.get("ram_npz") else None
        charge_v10_tracks = _build_armed_charge_v11_sprint_tracks(T_dst, fps, Path(spec["npz"]), ram_p)
        raw_c = np.zeros((T_dst, 3), dtype=np.float64)
        raw_d = np.zeros((T_dst, 3), dtype=np.float64)
        r0 = int(round(0.50 * fps))   # 30
        r1 = int(round(1.70 * fps))   # 102 (2 full 0.60 s sprint cycles!)
        for t in range(T_dst):
            t_sec = t / float(fps)
            for pb in arm.pose.bones:
                pb.matrix_basis = Matrix.Identity(4)
                pb.rotation_mode = "QUATERNION"
            w_id, w_sp, w_sh, w_bk = solve_armed_charge_v11_sprint_body_frame(arm, t, T_dst, fps, charge_v10_tracks, rest_pos, rest_rot)
            sp01_wm = rpb.bone_world_mat(arm, "Spine01")
            sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
            sh_r = rpb.bone_world_mat(arm, "RightArm").translation
            sh_mid = 0.5 * (sh_l + sh_r)
            sh_axis = (sh_l - sh_r).normalized()
            fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0))
            fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))
            # Sprinter starting-block coil (beam pulled tight back to 48 cm) -> AGGRESSIVE FORWARD BATTERING-RAM EXTENSION (72.5 cm!)
            # -> explosive Ram Shove (76.0 cm) -> heavy recoil on Heel-Dig Brake (55 cm) -> V9 ArmedIdle (55 cm)!
            w_coil = bump(t_sec / 0.50, 0.14, 0.50, 0.90) if t_sec < 0.50 else 0.0
            fwd_reach = (
                55.0 * w_id
                + (72.5 * w_sp + 76.0 * w_sh + 55.0 * w_bk + 56.0 * max(0.0, 1.0 - w_sp - w_sh - w_bk)) * (1.0 - w_id)
                - 8.5 * w_coil
            )
            z_off = (
                -40.0 * w_id
                + (-24.5 * w_sp - 20.5 * w_sh - 34.0 * w_bk - 32.0 * max(0.0, 1.0 - w_sp - w_sh - w_bk)) * (1.0 - w_id)
                - 4.0 * w_coil
            )
            c = sh_mid + fwd_h * fwd_reach + Vector((0.0, 0.0, z_off))
            diag_amt = w_id + 0.35 * w_bk
            roll_z = 0.14 * diag_amt + 0.045 * (sh_l.z - sh_r.z) / max(10.0, (sh_l - sh_r).length)
            sh_lvl = Vector((sh_axis.x, sh_axis.y, sh_axis.z * 0.20 + roll_z)).normalized()
            d = (sh_lvl * (0.96 + 0.04 * (1.0 - diag_amt)) + Vector((0.0, 0.02 * diag_amt, 0.0))).normalized()
            raw_c[t] = [c.x, c.y, c.z]
            raw_d[t] = [d.x, d.y, d.z]
        # 2nd-order heavy timber inertia (lively heavy stomp thump + exact periodic closure over 2 sprint cycles [30..102]!)
        beam_c_track = spring_filter_vec3(raw_c, float(fps), freq_hz=4.8, zeta=0.62, is_loop=False)
        beam_d_track = spring_filter_vec3(raw_d, float(fps), freq_hz=5.2, zeta=0.70, is_loop=False)
        rush_c = spring_filter_vec3(raw_c[r0:r1 + 1], float(fps), freq_hz=4.8, zeta=0.62, is_loop=True)
        rush_d = spring_filter_vec3(raw_d[r0:r1 + 1], float(fps), freq_hz=5.2, zeta=0.70, is_loop=True)
        beam_c_track[r0:r1 + 1] = rush_c
        beam_d_track[r0:r1 + 1] = rush_d
        dc0 = rush_c[0] - beam_c_track[r0 - 1]
        dc1 = rush_c[-1] - beam_c_track[r1 + 1]
        for k_i in range(1, 7):
            w_b = smootherstep01((7 - k_i) / 7.0)
            if r0 - k_i >= 0:
                beam_c_track[r0 - k_i] += dc0 * w_b
            if r1 + k_i < T_dst:
                beam_c_track[r1 + k_i] += dc1 * w_b
    elif mode == "armed_charge_v10_neural":
        ram_p = Path(spec["ram_npz"]) if spec.get("ram_npz") else None
        charge_v10_tracks = _build_armed_charge_v10_neural_tracks(T_dst, fps, Path(spec["npz"]), ram_p)
        raw_c = np.zeros((T_dst, 3), dtype=np.float64)
        raw_d = np.zeros((T_dst, 3), dtype=np.float64)
        r0 = int(round(0.50 * fps))
        r1 = int(round(1.40 * fps))
        for t in range(T_dst):
            t_sec = t / float(fps)
            for pb in arm.pose.bones:
                pb.matrix_basis = Matrix.Identity(4)
                pb.rotation_mode = "QUATERNION"
            w_id, w_ru, w_sh = solve_armed_charge_v10_body_frame(arm, t, T_dst, fps, charge_v10_tracks, rest_pos, rest_rot)
            sp01_wm = rpb.bone_world_mat(arm, "Spine01")
            sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
            sh_r = rpb.bone_world_mat(arm, "RightArm").translation
            sh_mid = 0.5 * (sh_l + sh_r)
            sh_axis = (sh_l - sh_r).normalized()
            fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0))
            fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))
            # Anticipation gather during early Windup -> powerful forward-extended battering-ram drive (66.5 cm, muscular ~24-36 deg elbows!)
            # -> explosive Ram Shove extension (71 cm -> clamped 66.8 cm!) -> heavy recoil back to V9 ArmedIdle (55 cm)!
            w_coil = bump(t_sec / 0.50, 0.16, 0.48, 0.88) if t_sec < 0.50 else 0.0
            tr = max(0.0, (t_sec - 1.40) / max(1e-4, dur - 1.40))
            w_brk = bump(tr, 0.22, 0.52, 0.88) if t_sec > 1.40 else 0.0
            fwd_reach = 55.0 * w_id + (68.5 * w_ru + 72.5 * w_sh + 57.5 * w_brk + 56.5 * (1.0 - w_ru - w_sh - w_brk)) * (1.0 - w_id) - 5.0 * w_coil
            z_off = -40.0 * w_id + (-26.0 * w_ru - 22.5 * w_sh - 34.5 * w_brk - 32.0 * (1.0 - w_ru - w_sh - w_brk)) * (1.0 - w_id) - 2.5 * w_coil
            c = sh_mid + fwd_h * fwd_reach + Vector((0.0, 0.0, z_off))
            diag_amt = w_id + 0.40 * w_brk
            roll_z = 0.14 * diag_amt + 0.03 * (sh_l.z - sh_r.z) / max(10.0, (sh_l - sh_r).length)
            sh_lvl = Vector((sh_axis.x, sh_axis.y, sh_axis.z * 0.22 + roll_z)).normalized()
            d = (sh_lvl * (0.95 + 0.05 * (1.0 - diag_amt)) + Vector((0.0, 0.02 * diag_amt, 0.0))).normalized()
            raw_c[t] = [c.x, c.y, c.z]
            raw_d[t] = [d.x, d.y, d.z]
        # 2nd-order heavy timber spring lag (exact periodic closure on Rush Loop [r0..r1] so loop seam = 0.00 cm!)
        beam_c_track = spring_filter_vec3(raw_c, float(fps), freq_hz=4.0, zeta=0.68, is_loop=False)
        beam_d_track = spring_filter_vec3(raw_d, float(fps), freq_hz=4.6, zeta=0.74, is_loop=False)
        rush_c = spring_filter_vec3(raw_c[r0:r1 + 1], float(fps), freq_hz=4.0, zeta=0.68, is_loop=True)
        rush_d = spring_filter_vec3(raw_d[r0:r1 + 1], float(fps), freq_hz=4.6, zeta=0.74, is_loop=True)
        beam_c_track[r0:r1 + 1] = rush_c
        beam_d_track[r0:r1 + 1] = rush_d
        # Smoothly blend windup/recovery spring tails into the exact periodic rush endpoints
        dc0 = rush_c[0] - beam_c_track[r0 - 1]
        dc1 = rush_c[-1] - beam_c_track[r1 + 1]
        for k_i in range(1, 7):
            w_b = smootherstep01((7 - k_i) / 7.0)
            if r0 - k_i >= 0:
                beam_c_track[r0 - k_i] += dc0 * w_b
            if r1 + k_i < T_dst:
                beam_c_track[r1 + k_i] += dc1 * w_b
    elif mode in ("armed_idle_organic", "walk_hybrid") and spec.get("two_hand_beam"):
        raw_c = np.zeros((T_dst, 3), dtype=np.float64)
        raw_d = np.zeros((T_dst, 3), dtype=np.float64)
        for t in range(T_dst):
            u = t / max(1.0, float(T_dst - 1))
            for pb in arm.pose.bones:
                pb.matrix_basis = Matrix.Identity(4)
            if mode == "armed_idle_organic":
                tx, ty, tz = trans_60[t] * trans_scale
                apply_smpl_frame(arm, R_60[t], Vector((tx * 0.45, ty * 0.35, tz * 0.85)), bone_map, tpose_rot, rest_pos, [0, 3, 6, 9, 13, 14])
                enforce_spine_clavicle_clamps(arm, allow_wide=False)
                sp01_wm = rpb.bone_world_mat(arm, "Spine01")
                sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
                sh_r = rpb.bone_world_mat(arm, "RightArm").translation
                sh_mid = 0.5 * (sh_l + sh_r)
                sh_axis = (sh_l - sh_r).normalized()
                fwd_h = sp01_wm.to_3x3().col[2]
                fwd_h = Vector((fwd_h.x, fwd_h.y, 0.0)).normalized()
                # V9 Natural shoulder-aligned low-diagonal heavy carry (~8 deg tilt, zero left-arm crush into torso & zero elbow twist!)
                breath = math.sin(2.0 * math.pi * u)
                c = sh_mid + fwd_h * (55.0 + 1.8 * breath) + Vector((-1.5 * math.cos(2.0 * math.pi * u), 0.0, -40.0 + 2.8 * breath))
                d = (sh_axis * 0.96 + Vector((0.0, 0.02, 0.14 + 0.03 * breath))).normalized()
            else:
                solve_hybrid_heavy_walk_frame(arm, u, dur, float(spec["walk_speed_cm_s"]), True, R_60[t], bone_map, tpose_rot, rest_pos, rest_rot)
                sp01_wm = rpb.bone_world_mat(arm, "Spine01")
                sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
                sh_r = rpb.bone_world_mat(arm, "RightArm").translation
                sh_mid = 0.5 * (sh_l + sh_r)
                sh_axis = (sh_l - sh_r).normalized()
                fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0)).normalized()
                # V9 Natural diagonal carry matching ArmedIdle seamlessly (zero left elbow twist!)
                c = sh_mid + fwd_h * 55.0 + Vector((0.0, 0.0, -38.0))
                d = (sh_axis * 0.96 + Vector((0.0, 0.02, 0.12))).normalized()
            raw_c[t] = [c.x, c.y, c.z]
            raw_d[t] = [d.x, d.y, d.z]
        # 2nd-order mass-spring-damper gives REAL 18 kg heavy timber lag behind footsteps & breathing!
        freq = 2.4 if mode == "armed_idle_organic" else 3.4
        beam_c_track = spring_filter_vec3(raw_c, float(fps), freq_hz=freq, zeta=0.72, is_loop=is_loop)
        beam_d_track = spring_filter_vec3(raw_d, float(fps), freq_hz=freq + 0.4, zeta=0.78, is_loop=is_loop)

    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = T_dst - 1
    key_bones = [b.name for b in arm.pose.bones if b.name != "SupportBeamBruteRoot"]

    raw_lf = np.zeros((T_dst, 3), dtype=np.float64)
    raw_rf = np.zeros((T_dst, 3), dtype=np.float64)
    snap_state: Dict[str, Any] = {}

    # Metrics
    max_wrist_bend, max_wrist_side, min_clr = 0.0, 0.0, 999.0
    max_wrist_vel_deg = 0.0
    prev_ql, prev_qr = None, None
    max_hand_fwd, min_hand_z, max_hand_z = -999.0, 999.0, -999.0

    for t in range(T_dst):
        scene.frame_set(t)
        frac = t / max(1.0, float(T_dst - 1))
        t_sec = t / float(fps)

        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
            pb.rotation_mode = "QUATERNION"

        lock_hands = False
        if mode == "walk_hybrid":
            bc = Vector(beam_c_track[t].tolist()) if beam_c_track is not None else None
            bd = Vector(beam_d_track[t].tolist()).normalized() if beam_d_track is not None else None
            solve_hybrid_heavy_walk_frame(
                arm, frac, dur, float(spec["walk_speed_cm_s"]), bool(spec.get("two_hand_beam")),
                R_60[t], bone_map, tpose_rot, rest_pos, rest_rot, bc, bd,
            )
            lock_hands = True
        elif mode == "beam_break_unified":
            lock_hands = solve_beam_break_unified_frame(arm, frac, t_sec, rest_pos, rest_rot, snap_state)
        elif mode == "unarmed_slam_v6":
            lock_hands = solve_unarmed_slam_v6_frame(arm, frac, t_sec, rest_pos, rest_rot)
        elif mode == "armed_charge_v11_sprint":
            w_id, w_sp, w_sh, w_bk = solve_armed_charge_v11_sprint_body_frame(arm, t, T_dst, fps, charge_v10_tracks, rest_pos, rest_rot)
            bc = Vector(beam_c_track[t].tolist())
            bd = Vector(beam_d_track[t].tolist()).normalized()
            # Straight-piston driving arms: forward-extended battering-ram reach (max_reach 66.8/67.2 cm -> muscular 24-40 deg bend!)
            # with zero elbow flare (0 cm) + low drop (23.5 cm) + strict 14-deg 1-DOF elbow hinge -> ZERO wrist kink & ZERO elbow twist!
            span_now = 90.0 * w_id + 86.0 * (1.0 - w_id)
            reach_lim = 65.0 * w_id + (66.5 * (1.0 - w_sh) + 67.0 * w_sh) * (1.0 - w_id)
            el_flare = 12.0 * w_id + 0.0 * (1.0 - w_id)
            el_drop = 18.0 * w_id + (25.5 * (1.0 - w_sh) + 23.5 * w_sh) * (1.0 - w_id)
            min_zb = 20.0 * w_id + 15.0 * (1.0 - w_id)
            solve_two_hand_beam_pose_v7(
                arm, bc, bd,
                span_cm=span_now,
                min_chest_fwd_cm=48.0,
                max_reach_cm=reach_lim,
                elbow_flare_cm=el_flare,
                elbow_drop_cm=el_drop,
                min_z_below_sh=min_zb,
                max_forearm_twist_deg=14.0,
            )
            bpy.context.view_layer.update()
            lock_hands = True
        elif mode == "armed_charge_v10_neural":
            w_id, w_ru, w_sh = solve_armed_charge_v10_body_frame(arm, t, T_dst, fps, charge_v10_tracks, rest_pos, rest_rot)
            bc = Vector(beam_c_track[t].tolist())
            bd = Vector(beam_d_track[t].tolist()).normalized()
            # Straight-piston driving arms: span 84 cm aligned closely with shoulders (~64 cm) + low elbow_drop 26 cm
            # + minimal flare (2 cm) -> ZERO chicken-wing elbows & ZERO sideways wrist kink (wrist <= 18 deg)!
            span_now = 90.0 * w_id + 82.0 * (1.0 - w_id)
            reach_lim = 65.0 * w_id + (66.2 * (1.0 - w_sh) + 67.0 * w_sh) * (1.0 - w_id)
            el_flare = 12.0 * w_id + 0.0 * (1.0 - w_id)
            el_drop = 18.0 * w_id + (24.5 * (1.0 - w_sh) + 22.5 * w_sh) * (1.0 - w_id)
            min_zb = 20.0 * w_id + 16.0 * (1.0 - w_id)
            solve_two_hand_beam_pose_v7(
                arm, bc, bd,
                span_cm=span_now,
                min_chest_fwd_cm=48.0,
                max_reach_cm=reach_lim,
                elbow_flare_cm=el_flare,
                elbow_drop_cm=el_drop,
                min_z_below_sh=min_zb,
                max_forearm_twist_deg=14.0,
            )
            bpy.context.view_layer.update()
            lock_hands = True
        elif mode == "armed_charge_v6":
            lock_hands = solve_charge_v6_frame(arm, t_sec, dur, True, rest_pos, rest_rot)
        elif mode == "unarmed_charge_v6":
            lock_hands = solve_charge_v6_frame(arm, t_sec, dur, False, rest_pos, rest_rot)
        elif mode == "beam_thrust_v7":
            lock_hands = solve_beam_thrust_v7_frame(arm, frac, t_sec, rest_pos, rest_rot)
        elif mode == "beam_sweep_v7":
            lock_hands = solve_beam_sweep_v7_frame(arm, frac, t_sec, rest_pos, rest_rot)
        elif mode == "armed_hit_v8":
            lock_hands = solve_hit_v8_frame(arm, frac, t_sec, True, rest_pos, rest_rot)
        elif mode == "unarmed_hit_v8":
            lock_hands = solve_hit_v8_frame(arm, frac, t_sec, False, rest_pos, rest_rot)
        elif mode == "armed_dizzy_v8":
            lock_hands = solve_dizzy_stagger_v8_frame(arm, frac, t_sec, True, rest_pos, rest_rot)
        elif mode == "unarmed_dizzy_v8":
            lock_hands = solve_dizzy_stagger_v8_frame(arm, frac, t_sec, False, rest_pos, rest_rot)
        else:
            # Pure unified neural full-body retargeting (Canonical Arms + Canonical Vertical Legs!)
            tx, ty, tz = trans_60[t] * trans_scale
            if mode == "death":
                dxy = Vector((tx * 0.45, ty * 0.45))
                if dxy.length > 72.0:
                    dxy *= 72.0 / dxy.length
                tr_v = Vector((dxy.x, dxy.y, tz * 0.95))
            elif mode in ("beam_thrust_unified", "unarmed_slam_unified"):
                # Keep REAL organic forward lunge / step-back from unified Colab capture (clamped softly inside capsule!)
                tr_v = Vector((tx * 0.55, max(-42.0, min(28.0, ty * 0.72)), tz * 0.92))
            else:
                tr_v = Vector((tx * 0.45, ty * 0.35, tz * 0.88))

            apply_smpl_frame(arm, R_60[t], tr_v, bone_map, tpose_rot, rest_pos, smpl_order)
            enforce_spine_clavicle_clamps(arm, allow_wide=(mode in ("beam_thrust_unified", "unarmed_slam_unified", "death")))

            if mode == "armed_idle_organic":
                bc = Vector(beam_c_track[t].tolist())
                bd = Vector(beam_d_track[t].tolist()).normalized()
                solve_two_hand_beam_pose_v7(
                    arm, bc, bd,
                    span_cm=90.0,
                    min_chest_fwd_cm=49.0,
                    max_reach_cm=65.5,
                    elbow_flare_cm=14.0,
                    elbow_drop_cm=18.0,
                    min_z_below_sh=20.0,
                    max_forearm_twist_deg=14.0,
                )
                lock_hands = True
            elif mode == "beam_thrust_unified":
                # Keep 100% of `brute_beam_thrust_v02`'s unified lower-body step-back -> deep left-foot forward lunge,
                # and drive BOTH arms smoothly from coiled chest tuck -> EXPLOSIVE FULL-ARM BATTERING RAM EXTENSION
                # straight along chest forward (`fwd_h`) with straight forearm-collinear wrists (<=24 deg)!
                sp01_wm = rpb.bone_world_mat(arm, "Spine01")
                sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
                sh_r = rpb.bone_world_mat(arm, "RightArm").translation
                sh_mid = 0.5 * (sh_l + sh_r)
                sh_axis = (sh_l - sh_r).normalized()
                fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0))
                fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))
                w_coil = bump(frac, 0.06, 0.28, 0.40)
                w_ram  = plateau(frac, 0.34, 0.46, 0.56, 0.82)
                # Coil tight (49 cm) -> explosive straight-arm forward punch (75 cm target -> ~67.5 cm 99% full extension!)
                fwd_reach = 53.0 - 3.5 * w_coil + 24.0 * w_ram
                z_off     = -37.0 - 2.0 * w_coil + 16.0 * w_ram
                bc = sh_mid + fwd_h * fwd_reach + Vector((0.0, 0.0, z_off))
                # Gentle diagonal in stance/coil -> dead-level horizontal battering ram aligned with shoulders at peak!
                sh_lvl = Vector((sh_axis.x, sh_axis.y, sh_axis.z * (1.0 - 0.72 * w_ram))).normalized()
                bd = (sh_lvl * (0.94 + 0.06 * w_ram) + Vector((0.0, 0.06 * (1.0 - w_ram), 0.14 * (1.0 - w_ram)))).normalized()
                solve_two_hand_beam_pose(
                    arm, bc, bd,
                    span_cm=80.0,
                    min_chest_fwd_cm=52.0,
                    max_reach_cm=67.5 if w_ram > 0.15 else 65.5,
                    min_z_below_sh=18.0,
                )
                lock_hands = True
            elif mode == "armed_react":
                # Keep 168 cm timber gripped cleanly in front of chest & roughly horizontal (ZERO beam-through-torso or vertical flip on Phase-1 Hit/Stagger!)
                sp01_wm = rpb.bone_world_mat(arm, "Spine01")
                sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
                sh_r = rpb.bone_world_mat(arm, "RightArm").translation
                sh_mid = 0.5 * (sh_l + sh_r)
                sh_axis = (sh_l - sh_r).normalized()
                # Heavy 18 kg beam resists extreme shoulder twist during stagger -> stay cleanly horizontal-diagonal!
                sh_horiz = Vector((sh_axis.x, sh_axis.y * 0.45, sh_axis.z * 0.22))
                if sh_horiz.x < 0.35:
                    sh_horiz = Vector((1.0, 0.0, 0.0))
                sh_horiz.normalize()
                fwd_h = Vector((sp01_wm.to_3x3().col[2].x, sp01_wm.to_3x3().col[2].y, 0.0))
                fwd_h = fwd_h.normalized() if fwd_h.length > 0.2 else Vector((0.0, -1.0, 0.0))
                # Blend chest forward with world forward (-Y) so torso wobble never drags beam behind hip!
                fwd_use = (fwd_h * 0.55 + Vector((0.0, -1.0, 0.0)) * 0.45).normalized()
                jolt = math.sin(math.pi * frac)
                bc = sh_mid + fwd_use * (54.0 - 2.0 * jolt) + Vector((0.0, 0.0, -36.0 + 4.0 * jolt))
                bd = (sh_horiz * 0.92 + Vector((0.0, 0.08, 0.20))).normalized()
                solve_two_hand_beam_pose(arm, bc, bd, span_cm=80.0, min_chest_fwd_cm=52.0)
                lock_hands = True
            elif mode == "unarmed_idle_organic":
                # Menacing Phase-2 enraged brawler breathing stance: clenched rage fists heavy at sides-front!
                sh_l = rpb.bone_world_mat(arm, "LeftArm").translation
                sh_r = rpb.bone_world_mat(arm, "RightArm").translation
                breath = math.sin(2.0 * math.pi * frac)
                for side, sgn in (("Left", 1.0), ("Right", -1.0)):
                    sh = sh_l if side == "Left" else sh_r
                    tgt = sh + Vector((sgn * (14.5 + 1.5 * breath), -22.0 - 2.0 * breath, -45.0 + 2.8 * breath))
                    pole = sh + Vector((sgn * 34.0, 26.0, -22.0))
                    solve_arm_ik_with_hand_mat(arm, side, tgt, None, pole)
                    fa_y = rpb.bone_world_mat(arm, f"{side}ForeArm").to_3x3().col[1].normalized()
                    palm_in = Vector((-sgn * 0.88, -0.28, -0.38)).normalized()
                    hz = (palm_in - fa_y * palm_in.dot(fa_y)).normalized()
                    hx = fa_y.cross(hz).normalized()
                    hz = hx.cross(fa_y).normalized()
                    align_bone_roll_to_z_hint(arm, f"{side}ForeArm", hz, strength=0.68)
                    bpy.context.view_layer.update()
                    hm = rpb.bone_world_mat(arm, f"{side}Hand")
                    nm = make_ortho_mat(hx, fa_y, hz).to_4x4()
                    nm.translation = hm.translation.copy()
                    rpb.set_bone_world_mat(arm, f"{side}Hand", nm)
                lock_hands = True
            elif mode == "unarmed_slam_unified":
                # Keep 100% of `brute_unarmed_slam_v01`'s unified full-body overhead raise & floor slam!
                # Gentle impact shudder right at ground contact (u=0.50..0.60)
                pass

            # Ground lowest foot flush at Z=0 & level grounded boot roll
            if mode != "death":
                level_grounded_feet_roll(arm, foot_rest_z)
                lf_z = rpb.bone_world_mat(arm, "LeftFoot").translation.z
                rf_z = rpb.bone_world_mat(arm, "RightFoot").translation.z
                lt_z = rpb.bone_world_mat(arm, "LeftToeBase").translation.z
                rt_z = rpb.bone_world_mat(arm, "RightToeBase").translation.z
                dz = min(lf_z - foot_rest_z, rf_z - foot_rest_z, lt_z - toe_rest_z, rt_z - toe_rest_z)
                cur_wm = rpb.bone_world_mat(arm, pelvis_name)
                cur_wm.translation.z -= dz
                rpb.set_bone_world_mat(arm, pelvis_name, cur_wm)
                bpy.context.view_layer.update()
            else:
                check_bones = ("Hips", "Spine01", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot", "LeftLeg", "RightLeg")
                min_z = min(rpb.bone_world_mat(arm, bn).translation.z for bn in check_bones)
                if min_z < 8.5:
                    cur_wm = rpb.bone_world_mat(arm, pelvis_name)
                    cur_wm.translation.z += (8.5 - min_z)
                    rpb.set_bone_world_mat(arm, pelvis_name, cur_wm)
                    bpy.context.view_layer.update()

        apply_6_twists(arm, lock_hands=lock_hands)
        raw_lf[t] = rpb.bone_world_mat(arm, "LeftFoot").translation[:]
        raw_rf[t] = rpb.bone_world_mat(arm, "RightFoot").translation[:]

        # Fingers synced to exact V6 Over-the-Knee BeamBreak snap (0.62s) & whip-fling release (1.54s)!
        fmode = spec["fingers"]
        if fmode == "beam_break_transition":
            if t_sec < 1.50:
                st, strg = "beam_grip", 1.0
            elif t_sec < 1.84:
                st, strg = "relaxed_claw", 0.45
            else:
                st, strg = "rage_fist", 1.0
            apply_30_finger_pose(arm, "Left", presets, st, strg)
            apply_30_finger_pose(arm, "Right", presets, st, strg)
        else:
            apply_30_finger_pose(arm, "Left", presets, fmode, 1.0)
            apply_30_finger_pose(arm, "Right", presets, fmode, 1.0)

        for bn in key_bones:
            pb = arm.pose.bones[bn]
            pb.keyframe_insert(data_path="rotation_quaternion", frame=t)
            if bn == pelvis_name:
                pb.keyframe_insert(data_path="location", frame=t)

    # Pass 2: Planted flat-boot 2-Bone Leg IK on ArmedIdle / UnarmedIdle / Hit / Stagger,
    # and Contact-Run Foot Locking on BeamThrust & UnarmedSlam (ZERO foot sliding while preserving real lunge steps!)
    if mode in ("armed_idle_organic", "unarmed_idle_organic", "standard_grounded", "armed_react") and "Stagger" not in clip_name:
        med_l = np.median(raw_lf, axis=0)
        med_r = np.median(raw_rf, axis=0)
        l_anc = Vector((max(26.0, min(35.0, float(med_l[0]))), max(-18.0, min(12.0, float(med_l[1]))), foot_rest_z))
        r_anc = Vector((min(-26.0, max(-35.0, float(med_r[0]))), max(-12.0, min(18.0, float(med_r[1]))), foot_rest_z))
        for t in range(T_dst):
            scene.frame_set(t)
            for side, sgn, anc in (("Left", 1.0, l_anc), ("Right", -1.0, r_anc)):
                hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
                kp = Vector((sgn * 34.0, 0.5 * (hip_p.y + anc.y) - 56.0, 0.5 * (hip_p.z + anc.z) + 4.0))
                set_foot_and_toe_world(arm, side, anc, 0.0, sgn * 6.0, 0.0, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
                for bn in (f"{side}UpLeg", f"{side}Leg", f"{side}Foot", f"{side}ToeBase"):
                    arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=t)
    elif mode in ("beam_thrust_unified", "unarmed_slam_unified"):
        # Lock stationary foot runs cleanly to Z=foot_rest_z with flat sole while letting lunge foot step freely!
        for side, sgn, raw_f in (("Left", 1.0, raw_lf), ("Right", -1.0, raw_rf)):
            # Detect planted runs in meters-equivalent scale (cm -> m for rpb helper)
            contact = rpb.detect_contact_runs(raw_f * 0.01, float(fps), height_tol=0.07, vel_tol_m_s=0.45)
            targets_m, weights = rpb.compute_locked_targets(raw_f * 0.01, contact, blend_frames=5)
            targets = targets_m * 100.0
            for t in range(T_dst):
                w = float(weights[t])
                if w <= 1e-4:
                    continue
                scene.frame_set(t)
                cur_p = rpb.bone_world_mat(arm, f"{side}Foot").translation.copy()
                tgt_p = cur_p.lerp(Vector((targets[t, 0], targets[t, 1], foot_rest_z)), w)
                hip_p = rpb.bone_world_mat(arm, f"{side}UpLeg").translation
                kp = Vector((sgn * 34.0, 0.5 * (hip_p.y + tgt_p.y) - 56.0, 0.5 * (hip_p.z + tgt_p.z) + 4.0))
                set_foot_and_toe_world(arm, side, tgt_p, 0.0, sgn * 5.0, 0.0, rest_rot[f"{side}Foot"], rest_rot[f"{side}ToeBase"], kp)
                for bn in (f"{side}UpLeg", f"{side}Leg", f"{side}Foot", f"{side}ToeBase"):
                    arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=t)

    # Final Audit Pass over baked keyframes (wrist bend, elbow roll gap, elbow bend range, rush seam, chest clearance!)
    max_elbow_roll_gap = {"Left": 0.0, "Right": 0.0}
    min_elbow_bend = {"Left": 180.0, "Right": 180.0}
    max_elbow_bend = {"Left": 0.0, "Right": 0.0}
    min_knee_bend = {"Left": 180.0, "Right": 180.0}
    max_knee_bend = {"Left": 0.0, "Right": 0.0}
    max_knee_twist = {"Left": 0.0, "Right": 0.0}
    min_hip_ank = {"Left": 999.0, "Right": 999.0}
    max_hip_ank = {"Left": 0.0, "Right": 0.0}
    rush_snap_r0: Dict[str, Quaternion] = {}
    rush_loop_seam_deg = 0.0
    r0_chk = int(round(0.50 * fps))
    r1_chk = int(round((1.70 if mode == "armed_charge_v11_sprint" else 1.40) * fps))
    for t in range(T_dst):
        scene.frame_set(t)
        bpy.context.view_layer.update()
        if mode in ("armed_charge_v10_neural", "armed_charge_v11_sprint") and t == r0_chk:
            rush_snap_r0 = {bn: arm.pose.bones[bn].rotation_quaternion.copy() for bn in key_bones}
        elif mode in ("armed_charge_v10_neural", "armed_charge_v11_sprint") and t == r1_chk and rush_snap_r0:
            for bn, q0 in rush_snap_r0.items():
                q1 = arm.pose.bones[bn].rotation_quaternion.copy()
                if q0.dot(q1) < 0:
                    q1 = -q1
                rush_loop_seam_deg = max(rush_loop_seam_deg, math.degrees(q0.rotation_difference(q1).angle))
        l_wm = rpb.bone_world_mat(arm, "LeftHand")
        r_wm = rpb.bone_world_mat(arm, "RightHand")
        ql, qr = l_wm.to_quaternion(), r_wm.to_quaternion()
        if prev_ql is not None:
            if ql.dot(prev_ql) < 0:
                ql = -ql
            if qr.dot(prev_qr) < 0:
                qr = -qr
            max_wrist_vel_deg = max(max_wrist_vel_deg, math.degrees(ql.rotation_difference(prev_ql).angle),
                                    math.degrees(qr.rotation_difference(prev_qr).angle))
        prev_ql, prev_qr = ql.copy(), qr.copy()
        mid_h = 0.5 * (l_wm.translation + r_wm.translation)
        max_hand_fwd = max(max_hand_fwd, -mid_h.y)
        min_hand_z = min(min_hand_z, mid_h.z)
        max_hand_z = max(max_hand_z, mid_h.z)

        check_beam = spec.get("two_hand_beam") or (mode == "beam_break_unified" and (t / float(fps)) < 0.62)
        if check_beam:
            sp01_wm = rpb.bone_world_mat(arm, "Spine01")
            lp = l_wm @ Vector((0.0, PALM_Y_OFFSET_CM, PALM_Z_OFFSET_CM))
            rp = r_wm @ Vector((0.0, PALM_Y_OFFSET_CM, PALM_Z_OFFSET_CM))
            min_clr = min(min_clr, (0.5 * (lp + rp) - sp01_wm.translation).dot(sp01_wm.to_3x3().col[2].normalized()))
            for side in ("Left", "Right"):
                ua = rpb.bone_world_mat(arm, f"{side}Arm").to_3x3()
                fa = rpb.bone_world_mat(arm, f"{side}ForeArm").to_3x3()
                ha = rpb.bone_world_mat(arm, f"{side}Hand").to_3x3()
                ua_y, fa_y, ha_y, ha_x = ua.col[1].normalized(), fa.col[1].normalized(), ha.col[1].normalized(), ha.col[0].normalized()
                max_wrist_bend = max(max_wrist_bend, math.degrees(fa_y.angle(ha_y)))
                max_wrist_side = max(max_wrist_side, math.degrees(math.asin(min(1.0, abs(fa_y.dot(ha_x))))))
                eb = math.degrees(ua_y.angle(fa_y))
                min_elbow_bend[side] = min(min_elbow_bend[side], eb)
                max_elbow_bend[side] = max(max_elbow_bend[side], eb)
                # Elbow roll gap (ForeArm axial twist relative to Arm via swing-twist decomposition on local pose bone)
                _, fa_tw = decompose_swing_twist_y(arm.pose.bones[f"{side}ForeArm"].rotation_quaternion)
                max_elbow_roll_gap[side] = max(max_elbow_roll_gap[side], abs(math.degrees(fa_tw)))
        for side in ("Left", "Right"):
            ul_m = rpb.bone_world_mat(arm, f"{side}UpLeg")
            lg_m = rpb.bone_world_mat(arm, f"{side}Leg")
            ft_m = rpb.bone_world_mat(arm, f"{side}Foot")
            kb = math.degrees(ul_m.to_3x3().col[1].normalized().angle(lg_m.to_3x3().col[1].normalized()))
            min_knee_bend[side] = min(min_knee_bend[side], kb)
            max_knee_bend[side] = max(max_knee_bend[side], kb)
            _, lg_tw = decompose_swing_twist_y(arm.pose.bones[f"{side}Leg"].rotation_quaternion)
            max_knee_twist[side] = max(max_knee_twist[side], abs(math.degrees(lg_tw)))
            ha_d = (ft_m.translation - ul_m.translation).length
            min_hip_ank[side] = min(min_hip_ank[side], ha_d)
            max_hip_ank[side] = max(max_hip_ank[side], ha_d)

    # Export clean 60fps UE5 FBX
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )

    render_qa_and_gif(arm, body, spec, T_dst, fps)

    rec = {
        "clip": clip_name,
        "mode": mode,
        "duration_s": round((T_dst - 1) / float(fps), 3),
        "max_hand_fwd_cm": round(max_hand_fwd, 1),
        "hand_z_range_cm": [round(min_hand_z, 1), round(max_hand_z, 1)],
        "max_wrist_bend_deg": round(max_wrist_bend, 1) if max_wrist_bend > 0 else None,
        "max_wrist_side_deg": round(max_wrist_side, 1) if max_wrist_side > 0 else None,
        "max_wrist_vel_deg_per_frame": round(max_wrist_vel_deg, 1),
        "min_beam_spine_clearance_cm": round(min_clr, 1) if min_clr < 900 else None,
        "max_forearm_twist_deg": {s: round(max_elbow_roll_gap[s], 1) for s in ("Left", "Right")} if max_wrist_bend > 0 else None,
        "elbow_bend_range_deg": {s: [round(min_elbow_bend[s], 1), round(max_elbow_bend[s], 1)] for s in ("Left", "Right")} if max_wrist_bend > 0 else None,
        "knee_bend_range_deg": {s: [round(min_knee_bend[s], 1), round(max_knee_bend[s], 1)] for s in ("Left", "Right")},
        "max_knee_twist_deg": {s: round(max_knee_twist[s], 1) for s in ("Left", "Right")},
        "hip_ankle_cm_range": {s: [round(min_hip_ank[s], 1), round(max_hip_ank[s], 1)] for s in ("Left", "Right")},
        "rush_loop_seam_deg": round(rush_loop_seam_deg, 2) if mode in ("armed_charge_v10_neural", "armed_charge_v11_sprint") else None,
        "bytes": out_fbx.stat().st_size,
    }
    w_s = f"wrist={rec['max_wrist_bend_deg']:4.1f}d(side={rec['max_wrist_side_deg']:4.1f}d) clr={rec['min_beam_spine_clearance_cm']:4.1f}cm faTw={rec['max_forearm_twist_deg']} kneeB={rec['knee_bend_range_deg']} kneeTw={rec['max_knee_twist_deg']} hipAnk={rec['hip_ankle_cm_range']} seam={rec['rush_loop_seam_deg']}d" if rec["max_wrist_bend_deg"] is not None else "unarmed"
    print(f"[V5_OK] {clip_name:32s} dur={rec['duration_s']:.2f}s fwd={rec['max_hand_fwd_cm']:5.1f}cm z={rec['hand_z_range_cm']} wvel={rec['max_wrist_vel_deg_per_frame']:4.1f}d/f {w_s}", flush=True)
    return rec


def main() -> None:
    only_set: set[str] | None = None
    if "--" in sys.argv:
        extra = sys.argv[sys.argv.index("--") + 1:]
        for i, a in enumerate(extra):
            if a == "--only" and i + 1 < len(extra):
                only_set = {x.strip() for x in extra[i + 1].split(",") if x.strip()}
    meta = json.loads(MOUNT_META.read_text(encoding="utf-8"))
    presets = meta["finger_presets_pos_x_inward"]
    rpt_path = EXP_ANIM_DIR / "brute_animations_v5_report.json"
    existing = {}
    if only_set and rpt_path.exists():
        for r in json.loads(rpt_path.read_text(encoding="utf-8")):
            existing[r["clip"]] = r
    results = []
    for spec in CLIPS:
        if only_set and spec["clip"] not in only_set:
            if spec["clip"] in existing:
                results.append(existing[spec["clip"]])
            continue
        results.append(retarget_one(spec, presets))
    rpt_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"V5_BRUTE_ANIMATIONS_OK: count={len(results)} updated={sorted(only_set) if only_set else 'ALL'}", flush=True)


if __name__ == "__main__":
    main()
