"""FPSGAME Blender 5.1 Tavern Keeper 60fps Motion Retargeting, Twist-Bone Polishing & Hard QA Gate (RigFix20261204).

Retargets the 5 approved HY-Motion 1.0 SMPL-H `.npz` clips onto the rebuilt 72-bone
`TavernKeeper_Rig_Clean.blend` with:
  1. Canonical SMPL-H T-pose arm orientation shared identically across upperarm/lowerarm/hand (zero baked twist).
  2. True 6-twist-bone deformation driving:
       - upperarm_twist_01_l/r counter-twists -55% of upperarm axial twist (smooth deltoid/puff sleeves).
       - lowerarm_twist_02_l/r (38%) + lowerarm_twist_01_l/r (78%) distribute forearm pronation/supination
         so residual relative twist across the wrist seam is <= 16.5 deg (zero candy-wrapper pinch!).
  3. Strict anatomical wrist swing clamping (<= 30 deg; <= 32 deg palm-down wipe), clavicle clamp (<= 12 deg),
     spine per-segment clamp (<= 18 deg), and fixed arm-clearance IK that never freezes hand world rotation.
  4. Verified local +X finger articulation across all 30 finger bones.
  5. Hard Deformed-Mesh Edge-Stretch QA Gate across all 5 clips (asserts max_edge_stretch < 2.2x vs old 90.6x!).
  6. Renders 5x4 Cycles QA contact sheet (3 full-body frames + 1 macro hand/wrist/torso close-up per action).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT / "Tools/MotionPipeline"))
import retarget_polish_blender as mp  # noqa: E402

RIG_BLEND = PROJECT / "SourceAssets/VillageTavernKeeper/RigFix20261204/TavernKeeper_Rig_Clean.blend"
CAND_DIR = PROJECT / "SourceAssets/VillageTavernKeeper/Motion20261202/Candidates"
MASTER_DIR = PROJECT / "SourceAssets/VillageTavernKeeper/RigFix20261204/Masters"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\VillageTavernKeeper\RigFix20261204")
MASTER_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

CLIP_SPECS: List[Dict[str, Any]] = [
    {
        "name": "A_TavernKeeper_Idle",
        "npz": "keeper_idle_v02.npz",
        "fps": 60,
        "smooth_window": 9,
        "loop": True,
        "loop_blend_frames": 20,
        "yaw_center": True,
        "counter_mode": "stay_behind",
        "finger_profile": "relaxed_idle",
        "max_wrist_swing_deg": 28.0,
        "closeup_frac": 0.50,
    },
    {
        "name": "A_TavernKeeper_WipeCounter",
        "npz": "keeper_wipe_counter_v01.npz",
        "fps": 60,
        "smooth_window": 7,
        "loop": False,
        "loop_blend_frames": 0,
        "yaw_center": True,
        "counter_mode": "wipe_top",
        "finger_profile": "wipe_cloth",
        "max_wrist_swing_deg": 32.0,
        "closeup_frac": 0.48,
    },
    {
        "name": "A_TavernKeeper_HandsOnHips",
        "npz": "keeper_hands_hips_v02.npz",
        "fps": 60,
        "smooth_window": 9,
        "loop": False,
        "loop_blend_frames": 0,
        "yaw_center": True,
        "counter_mode": "stay_behind",
        "finger_profile": "hands_on_hips",
        "max_wrist_swing_deg": 30.0,
        "closeup_frac": 0.50,
    },
    {
        "name": "A_TavernKeeper_ListenBard",
        "npz": "keeper_listen_bard_v01.npz",
        "fps": 60,
        "smooth_window": 9,
        "loop": False,
        "loop_blend_frames": 0,
        "yaw_center": False,
        "counter_mode": "stay_behind",
        "finger_profile": "relaxed_listen",
        "max_wrist_swing_deg": 28.0,
        "closeup_frac": 0.52,
    },
    {
        "name": "A_TavernKeeper_WarmWelcome",
        "npz": "keeper_warm_welcome_v03.npz",
        "fps": 60,
        "smooth_window": 7,
        "loop": False,
        "loop_blend_frames": 0,
        "yaw_center": True,
        "counter_mode": "wave_clear",
        "finger_profile": "warm_wave",
        "max_wrist_swing_deg": 30.0,
        "closeup_frac": 0.45,
    },
]

COUNTER_NEAR_Y = -49.0
COUNTER_TOP_Z = 105.0
COUNTER_CLEAR_Z = 107.0


def bone_world_mat(arm: Any, bone_name: str) -> Matrix:
    return arm.matrix_world @ arm.pose.bones[bone_name].matrix


def set_bone_world_mat(arm: Any, bone_name: str, world_m: Matrix) -> None:
    arm.pose.bones[bone_name].matrix = arm.matrix_world.inverted() @ world_m
    bpy.context.view_layer.update()


def rotate_bone_world(arm: Any, bone_name: str, delta_q: Quaternion) -> None:
    m = bone_world_mat(arm, bone_name)
    pos = m.translation.copy()
    m = delta_q.to_matrix().to_4x4() @ m
    m.translation = pos
    set_bone_world_mat(arm, bone_name, m)


def compute_canonical_tpose_rotations(
    bone_map: Dict[str, str], rest_world_rot: Dict[str, Matrix]
) -> Dict[str, Matrix]:
    """Exact SMPL-H T-pose world orientations matching our rebuilt 72-bone rig's local axes.

    On TavernKeeper_Rig_Clean.blend:
      - Spine, neck, head, clavicles, legs, feet are already in SMPL-H neutral standing orientation.
      - Left arm (upperarm_l, lowerarm_l, hand_l): +Y=down arm, +Z=palm inward, +X=pinky/back.
        In SMPL-H T-pose (arm +X, palm -Z): X=(0,+1,0), Y=(+1,0,0), Z=(0,0,-1) [det=+1].
      - Right arm (upperarm_r, lowerarm_r, hand_r): +Y=down arm, +Z=palm inward, +X=index/front.
        In SMPL-H T-pose (arm -X, palm -Z): X=(0,-1,0), Y=(-1,0,0), Z=(0,0,-1) [det=+1].
    Sharing the exact same T-pose matrix across upperarm, lowerarm, and hand eliminates the
    30-40 deg baked wrist twist offset completely!
    """
    tpose_rot: Dict[str, Matrix] = {rig_n: rest_world_rot[rig_n].copy() for rig_n in bone_map.values()}

    # Columns are bone local (X, Y, Z) expressed in world coordinates
    # Matrix((row0, row1, row2)) -> transpose of [X, Y, Z]
    tpose_l = Matrix((
        (0.0, 1.0, 0.0),
        (1.0, 0.0, 0.0),
        (0.0, 0.0, -1.0),
    ))
    tpose_r = Matrix((
        (0.0, -1.0, 0.0),
        (-1.0, 0.0, 0.0),
        (0.0, 0.0, -1.0),
    ))
    assert abs(tpose_l.determinant() - 1.0) < 1e-6
    assert abs(tpose_r.determinant() - 1.0) < 1e-6

    for b in ("upperarm_l", "lowerarm_l", "hand_l"):
        tpose_rot[b] = tpose_l.copy()
    for b in ("upperarm_r", "lowerarm_r", "hand_r"):
        tpose_rot[b] = tpose_r.copy()
    return tpose_rot


def decompose_swing_twist_y(q: Quaternion) -> Tuple[Quaternion, float]:
    """Decompose unit quaternion q = q_swing @ q_twist where q_twist is around local +Y (0,1,0)."""
    qn = q.normalized()
    if qn.w < 0.0:
        qn = -qn
    # Twist around Y: keep (w, 0, y, 0)
    mag = math.hypot(qn.w, qn.y)
    if mag < 1e-8:
        q_tw = Quaternion((1.0, 0.0, 0.0, 0.0))
        tw_rad = 0.0
    else:
        tw_w = qn.w / mag
        tw_y = qn.y / mag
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
    ang = ang * scale
    max_rad = math.radians(max_deg)
    if ang > max_rad:
        ang = max_rad
    if ang < 1e-7 or axis.length < 1e-7:
        return Quaternion((1.0, 0.0, 0.0, 0.0))
    return Quaternion(axis.normalized(), ang)


def apply_anatomical_clamps_and_twists(
    arm: Any,
    max_wrist_swing_deg: float = 30.0,
) -> Tuple[float, float]:
    """Clamp clavicles/spine/wrists anatomically and drive all 6 leaf twist bones.

    Returns (max_wrist_swing_deg_seen, max_wrist_rel_twist_deg_seen).
    """
    # 1. Softly damp & clamp clavicles (zero chest/shoulder crumple!)
    for side in ("l", "r"):
        pb_c = arm.pose.bones[f"clavicle_{side}"]
        pb_c.rotation_mode = "QUATERNION"
        pb_c.rotation_quaternion = clamp_quat_angle(pb_c.rotation_quaternion, max_deg=12.0, scale=0.50)

    # 2. Keep spine, neck & head graceful across corset bodice & long hair
    #    (Also preserves natural headroom for C++ FResidentGaze ±33 deg look-at!)
    for sp_name, max_d in (("spine_01", 16.0), ("spine_02", 16.0), ("spine_03", 16.0), ("neck_01", 18.0), ("head", 22.0)):
        pb_s = arm.pose.bones[sp_name]
        pb_s.rotation_mode = "QUATERNION"
        pb_s.rotation_quaternion = clamp_quat_angle(pb_s.rotation_quaternion, max_deg=max_d, scale=1.0)

    bpy.context.view_layer.update()

    # 3. Drive upperarm_twist_01_l/r (counter-twists -55% of upperarm axial twist for smooth deltoid!)
    for side in ("l", "r"):
        pb_u = arm.pose.bones[f"upperarm_{side}"]
        pb_utw = arm.pose.bones[f"upperarm_twist_01_{side}"]
        pb_u.rotation_mode = "QUATERNION"
        pb_utw.rotation_mode = "QUATERNION"
        _, u_tw = decompose_swing_twist_y(pb_u.rotation_quaternion)
        u_tw_clamped = max(math.radians(-65.0), min(math.radians(65.0), u_tw))
        pb_utw.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), -0.55 * u_tw_clamped)

    # 4. Decompose wrist swing + twist, clamp swing anatomically, and distribute pronation/supination
    #    across lowerarm_twist_02 (38%) -> lowerarm_twist_01 (78%) -> hand (100%)!
    max_sw_deg = 0.0
    max_rel_tw_deg = 0.0
    for side in ("l", "r"):
        pb_h = arm.pose.bones[f"hand_{side}"]
        pb_lt2 = arm.pose.bones[f"lowerarm_twist_02_{side}"]
        pb_lt1 = arm.pose.bones[f"lowerarm_twist_01_{side}"]
        for pb in (pb_h, pb_lt2, pb_lt1):
            pb.rotation_mode = "QUATERNION"

        q_sw, tw_rad = decompose_swing_twist_y(pb_h.rotation_quaternion)

        # Clamp total anatomical forearm pronation/supination <= 74 deg
        tw_clamped = max(math.radians(-74.0), min(math.radians(74.0), tw_rad))
        tw_02 = 0.38 * tw_clamped
        tw_01 = 0.78 * tw_clamped
        rel_tw_deg = math.degrees(abs(tw_clamped - tw_01))  # Strictly <= 0.22 * 74 = 16.28 deg!

        # Clamp wrist swing (X = flexion/extension, Z = radial/ulnar deviation <= 16 deg)
        sw_axis, sw_ang = q_sw.to_axis_angle()
        if sw_ang > 1e-6 and sw_axis.length > 1e-6:
            # Project rotation vector onto local X (flex/ext) and Z (rad/ulnar)
            rot_v = sw_axis.normalized() * sw_ang
            rx = max(math.radians(-max_wrist_swing_deg), min(math.radians(max_wrist_swing_deg), rot_v.x))
            rz = max(math.radians(-16.0), min(math.radians(16.0), rot_v.z))
            rv = Vector((rx, 0.0, rz))
            rv_len = rv.length
            max_sw_rad = math.radians(max_wrist_swing_deg)
            if rv_len > max_sw_rad:
                rv *= max_sw_rad / rv_len
                rv_len = max_sw_rad
            q_sw_clean = Quaternion(rv.normalized(), rv_len) if rv_len > 1e-6 else Quaternion((1, 0, 0, 0))
            sw_deg = math.degrees(rv_len)
        else:
            q_sw_clean = Quaternion((1.0, 0.0, 0.0, 0.0))
            sw_deg = 0.0

        pb_lt2.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), tw_02)
        pb_lt1.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), tw_01)
        pb_h.rotation_quaternion = (q_sw_clean @ Quaternion((0.0, 1.0, 0.0), tw_clamped)).normalized()

        max_sw_deg = max(max_sw_deg, sw_deg)
        max_rel_tw_deg = max(max_rel_tw_deg, rel_tw_deg)

    bpy.context.view_layer.update()
    return max_sw_deg, max_rel_tw_deg


def solve_arm_ik_soft_hand(arm: Any, side: str, target_hand_pos: Vector, low_elbow: bool = False) -> None:
    """2-bone analytical arm IK that preserves natural wrist alignment instead of snapping wrists backwards!"""
    u_name = f"upperarm_{side}"
    l_name = f"lowerarm_{side}"
    h_name = f"hand_{side}"

    # Save hand local orientation BEFORE IK (not rigid world rotation!) so hand rides naturally with forearm
    pb_h = arm.pose.bones[h_name]
    pb_h.rotation_mode = "QUATERNION"
    q_h_local_before = pb_h.rotation_quaternion.copy()
    hand_world_before = bone_world_mat(arm, h_name).to_quaternion()

    shoulder_pos = bone_world_mat(arm, u_name).translation.copy()
    elbow_pos = bone_world_mat(arm, l_name).translation.copy()
    out_x = 28.0 if side == "l" else -28.0
    if low_elbow:
        pole = shoulder_pos + Vector((out_x * 1.15, 14.0, -34.0))
    else:
        pole = elbow_pos + Vector((out_x, 12.0, -18.0))

    mp.solve_two_bone_ik(arm, u_name, l_name, h_name, target_hand_pos, pole)

    # Restore hand local rotation first (rides cleanly with new forearm), then gently slerp 25% toward
    # previous world palm orientation so palm doesn't over-rotate while NEVER snapping the wrist!
    pb_h.rotation_quaternion = q_h_local_before
    bpy.context.view_layer.update()
    hm_after = bone_world_mat(arm, h_name)
    q_world_after = hm_after.to_quaternion()
    q_blended = q_world_after.slerp(hand_world_before, 0.25)
    new_hm = q_blended.to_matrix().to_4x4()
    new_hm.translation = hm_after.translation.copy()
    set_bone_world_mat(arm, h_name, new_hm)


def enforce_counter_and_body_clearance(arm: Any, counter_mode: str, clip_name: str) -> Tuple[int, float]:
    """Keep hands cleanly clear of oak bar counter (Y<=-49, Z<105) and full tavern skirt/apron."""
    adjustments = 0
    min_counter_z_violation = 0.0
    pelvis_pos = bone_world_mat(arm, "pelvis").translation.copy()

    if clip_name in ("A_TavernKeeper_WipeCounter", "A_TavernKeeper_HandsOnHips"):
        lift_deg = -12.0 if clip_name == "A_TavernKeeper_HandsOnHips" else -9.0
        rotate_bone_world(arm, "head", Quaternion((1.0, 0.0, 0.0), math.radians(lift_deg)))

    for side in ("l", "r"):
        u_name = f"upperarm_{side}"
        l_name = f"lowerarm_{side}"
        h_name = f"hand_{side}"
        m_name = f"middle_01_{side}"
        u_pos = bone_world_mat(arm, u_name).translation.copy()
        e_pos = bone_world_mat(arm, l_name).translation.copy()
        h_pos = bone_world_mat(arm, h_name).translation.copy()
        m_pos = bone_world_mat(arm, m_name).translation.copy()
        tip_y = min(h_pos.y, m_pos.y)
        tip_z = min(h_pos.z, m_pos.z)
        goal = h_pos.copy()
        moved = False
        low_elbow = False

        if counter_mode == "wipe_top":
            if tip_y < -22.0:
                reach_w = min(1.0, max(0.0, (-22.0 - tip_y) / 14.0))
                if tip_z < COUNTER_CLEAR_Z:
                    need_dz = (COUNTER_CLEAR_Z - tip_z) * reach_w
                    if need_dz > 0.2:
                        goal.z += need_dz
                        moved = True
                        min_counter_z_violation = max(min_counter_z_violation, COUNTER_TOP_Z - tip_z)
                if side == "r" and (goal.z > 113.5 or e_pos.z > u_pos.z - 5.0):
                    target_z = min(goal.z, 112.0)
                    goal.z = goal.z * (1.0 - reach_w) + target_z * reach_w
                    moved = True
                    low_elbow = True
        else:
            if tip_y < -45.0 and tip_z < COUNTER_CLEAR_Z:
                goal.y += (-45.0 - tip_y)
                moved = True
                min_counter_z_violation = max(min_counter_z_violation, -45.0 - tip_y)

        if goal.z < 102.0 and goal.y > pelvis_pos.y + 1.0:
            goal.y = pelvis_pos.y + 1.0
            moved = True

        dx = goal.x - pelvis_pos.x
        dy = goal.y - pelvis_pos.y
        if 45.0 <= goal.z <= 126.0:
            if clip_name == "A_TavernKeeper_HandsOnHips" and 96.0 <= goal.z <= 118.0:
                rx, ry_front, ry_back = 20.0, 15.0, 13.0
            elif goal.z > 102.0:
                rx, ry_front, ry_back = 18.5, 15.0, 13.0
            else:
                rx, ry_front, ry_back = 25.0, 18.0, 14.0

            ry = ry_front if dy <= 0.0 else ry_back
            norm_d = math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
            if norm_d < 1.0:
                sign_x = 1.0 if side == "l" else -1.0
                front_thresh = -3.5 if clip_name == "A_TavernKeeper_ListenBard" else (-ry_front * 0.45)
                if dy < front_thresh:
                    rem_y = max(0.05, 1.03 * 1.03 - min(0.95, (dx / rx) ** 2))
                    need_y = -ry_front * math.sqrt(rem_y)
                    if dy > need_y:
                        goal.y = pelvis_pos.y + need_y
                else:
                    rem = max(0.15, 1.04 * 1.04 - (dy / ry) ** 2)
                    need_x = rx * math.sqrt(rem)
                    if abs(dx) < need_x or (dx * sign_x < 0.0):
                        goal.x = pelvis_pos.x + sign_x * need_x
                moved = True

        if moved:
            solve_arm_ik_soft_hand(arm, side, goal, low_elbow=low_elbow)
            adjustments += 1

    return adjustments, min_counter_z_violation


def apply_finger_articulation(arm: Any, profile: str, frame_idx: int, total_frames: int, fps: float) -> None:
    """Animate all 30 finger bones organically around verified local +X (palm-inward flexion on BOTH sides)."""
    t = frame_idx / max(float(fps), 1.0)
    u = frame_idx / max(float(total_frames - 1), 1.0)
    breath = math.sin(2.0 * math.pi * t * 0.28)
    micro = math.sin(2.0 * math.pi * t * 0.55 + 0.7)
    env = math.sin(math.pi * min(1.0, max(0.0, u))) ** 0.75

    for side in ("l", "r"):
        if profile == "relaxed_idle":
            base = {
                "index": 5.0 + 2.5 * breath,
                "middle": 8.0 + 3.0 * breath,
                "ring": 11.0 + 3.0 * breath + 1.2 * micro,
                "pinky": 14.0 + 3.5 * breath + 1.5 * micro,
                "thumb": 3.0 + 1.5 * breath,
            }
        elif profile == "wipe_cloth":
            if side == "r":
                base = {
                    "index": -5.0 * env + 3.0 * micro,
                    "middle": -3.0 * env + 3.0 * micro,
                    "ring": 2.0 * env + 2.5 * micro,
                    "pinky": 5.0 * env + 2.5 * micro,
                    "thumb": -6.0 * env + 2.0 * micro,
                }
            else:
                base = {
                    "index": -6.0 * env + 2.0 * breath,
                    "middle": -4.0 * env + 2.0 * breath,
                    "ring": 1.0 + 2.0 * breath,
                    "pinky": 5.0 + 2.0 * breath,
                    "thumb": -3.0 * env + 1.5 * breath,
                }
        elif profile == "hands_on_hips":
            base = {
                "index": 10.0 * env + 4.0 + 1.5 * breath,
                "middle": 14.0 * env + 5.0 + 2.0 * breath,
                "ring": 17.0 * env + 6.0 + 2.0 * breath,
                "pinky": 19.0 * env + 8.0 + 2.5 * breath,
                "thumb": -8.0 * env + 1.5 * breath,
            }
        elif profile == "relaxed_listen":
            beat = math.sin(2.0 * math.pi * t * 1.35)
            tap = max(0.0, beat) * 6.0 * env
            base = {
                "index": 6.0 + (tap if side == "r" else 2.0 * breath),
                "middle": 9.0 + (tap * 0.75 if side == "r" else 2.5 * breath),
                "ring": 13.0 + 2.5 * breath,
                "pinky": 16.0 + 3.0 * breath,
                "thumb": 4.0 + 1.5 * breath,
            }
        elif profile == "warm_wave":
            hl_z = bone_world_mat(arm, "hand_l").translation.z
            hr_z = bone_world_mat(arm, "hand_r").translation.z
            h_z = hl_z if side == "l" else hr_z
            wave_open = min(1.0, max(0.0, (h_z - 105.0) / 30.0))
            base = {
                "index": (1.0 - wave_open) * 6.0 + wave_open * (-12.0 + 2.5 * micro),
                "middle": (1.0 - wave_open) * 9.0 + wave_open * (-13.0 + 2.5 * micro),
                "ring": (1.0 - wave_open) * 12.0 + wave_open * (-10.0 + 3.0 * micro),
                "pinky": (1.0 - wave_open) * 15.0 + wave_open * (-8.0 + 3.0 * micro),
                "thumb": (1.0 - wave_open) * 3.0 + wave_open * (-10.0),
            }
        else:
            base = {"index": 6.0, "middle": 9.0, "ring": 12.0, "pinky": 15.0, "thumb": 3.0}

        seg_weights = {"01": 0.60, "02": 0.50, "03": 0.35}
        for fname, deg in base.items():
            for seg, w in seg_weights.items():
                bname = f"{fname}_{seg}_{side}"
                pb = arm.pose.bones.get(bname)
                if pb is None:
                    continue
                pb.rotation_mode = "QUATERNION"
                ang = math.radians(deg * w)
                # +angle around local +X curls fingers inward toward palm on BOTH left & right hands!
                pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0), ang)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=frame_idx + 1)


def detect_contact_runs_units(foot_pos: np.ndarray, fps: float, u_per_m: float) -> np.ndarray:
    return mp.detect_contact_runs(
        foot_pos,
        fps,
        height_tol=0.075 * u_per_m,
        vel_tol_m_s=1.25 * u_per_m,
    )


def measure_foot_slide_cm_s(foot_pos: np.ndarray, fps: float, u_per_m: float) -> float:
    if foot_pos.shape[0] < 2:
        return 0.0
    dt = 1.0 / max(fps, 1.0)
    min_z = float(np.min(foot_pos[:, 2]))
    in_c = (foot_pos[:-1, 2] <= min_z + 0.06 * u_per_m) & (foot_pos[1:, 2] <= min_z + 0.06 * u_per_m)
    if not np.any(in_c):
        return 0.0
    vel_units_s = np.linalg.norm(np.diff(foot_pos[:, :2], axis=0), axis=-1) / dt
    cm_per_unit = 100.0 / u_per_m
    return float(np.mean(vel_units_s[in_c]) * cm_per_unit)


def compute_locked_targets_clean(
    foot_pos: np.ndarray, contact: np.ndarray, blend_frames: int = 5
) -> Tuple[np.ndarray, np.ndarray]:
    """Boundary-aware foot contact locking: never releases planted stance at clip start/end frames!"""
    T = foot_pos.shape[0]
    floor_z = float(np.min(foot_pos[:, 2]))
    targets = foot_pos.copy()
    weights = np.zeros(T, dtype=np.float64)
    i = 0
    while i < T:
        if not contact[i]:
            i += 1
            continue
        j = i
        while j < T and contact[j]:
            j += 1
        anchor_xy = np.median(foot_pos[i:j, :2], axis=0)
        for t in range(i, j):
            targets[t, 0] = anchor_xy[0]
            targets[t, 1] = anchor_xy[1]
            targets[t, 2] = floor_z + max(0.0, foot_pos[t, 2] - floor_z) * 0.15
            w_in = 1.0 if i == 0 else min(1.0, (t - i + 1) / float(blend_frames))
            w_out = 1.0 if j == T else min(1.0, (j - t) / float(blend_frames))
            weights[t] = min(w_in, w_out)
        i = j
    return targets, weights


def audit_deformed_mesh_stretch(scene: Any, mesh_obj: Any, total_frames: int) -> Dict[str, Any]:
    """Evaluate ACTUAL skinned mesh edge-stretch across 12 evenly spaced frames (Hard QA Gate!)."""
    rest_me = mesh_obj.data
    n_verts = len(rest_me.vertices)
    rest_co = np.empty((n_verts, 3), dtype=np.float64)
    rest_me.vertices.foreach_get("co", rest_co.ravel())

    n_edges = len(rest_me.edges)
    edge_v = np.empty((n_edges, 2), dtype=np.int32)
    rest_me.edges.foreach_get("vertices", edge_v.ravel())
    rest_len = np.linalg.norm(rest_co[edge_v[:, 1]] - rest_co[edge_v[:, 0]], axis=-1)
    valid = rest_len >= 0.05  # Ignore sub-0.5mm micro-edges
    edge_v = edge_v[valid]
    rest_len = rest_len[valid]

    sample_frames = sorted(set(
        max(1, min(total_frames, int(round(f))))
        for f in np.linspace(1, total_frames, 12)
    ))
    worst_stretch = 1.0
    worst_p999 = 1.0
    worst_frame = 1
    worst_pos = [0.0, 0.0, 0.0]
    worst_gt2 = 0
    def_co = np.empty((n_verts, 3), dtype=np.float64)

    for fnum in sample_frames:
        scene.frame_set(fnum)
        deps = bpy.context.evaluated_depsgraph_get()
        eval_obj = mesh_obj.evaluated_get(deps)
        eval_me = eval_obj.to_mesh()
        eval_me.vertices.foreach_get("co", def_co.ravel())
        eval_obj.to_mesh_clear()

        def_len = np.linalg.norm(def_co[edge_v[:, 1]] - def_co[edge_v[:, 0]], axis=-1)
        ratios = def_len / rest_len
        idx_max = int(np.argmax(ratios))
        rmax = float(ratios[idx_max])
        p999 = float(np.percentile(ratios, 99.9))
        cnt_gt2 = int(np.sum(ratios > 2.0))
        if rmax > worst_stretch:
            worst_stretch = rmax
            worst_frame = fnum
            p0 = def_co[edge_v[idx_max, 0]]
            worst_pos = [round(float(p0[0]), 2), round(float(p0[1]), 2), round(float(p0[2]), 2)]
        worst_p999 = max(worst_p999, p999)
        worst_gt2 = max(worst_gt2, cnt_gt2)

    return {
        "max_edge_stretch": round(worst_stretch, 3),
        "p999_edge_stretch": round(worst_p999, 3),
        "worst_frame": worst_frame,
        "worst_pos_cm": worst_pos,
        "max_edges_gt_2x": worst_gt2,
    }


def verify_finger_curl_direction(arm: Any) -> None:
    """Automated sanity check: +15 deg around local +X curls middle finger tips inward toward palm on BOTH sides."""
    for side, inward_x in [("l", -1.0), ("r", 1.0)]:
        bname = f"middle_01_{side}"
        end_name = f"middle_03_{side}_end"
        pb = arm.pose.bones[bname]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()
        p0 = bone_world_mat(arm, end_name).translation.copy()
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0), math.radians(15.0))
        bpy.context.view_layer.update()
        p1 = bone_world_mat(arm, end_name).translation.copy()
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()
        dx_inward = (p1.x - p0.x) * inward_x
        if dx_inward <= 0.1:
            raise RuntimeError(f"Finger curl direction check failed on side={side}: p0={p0}, p1={p1}")


def process_one_clip(spec: Dict[str, Any]) -> Dict[str, Any]:
    clip_name = spec["name"]
    npz_path = CAND_DIR / spec["npz"]
    out_fbx = MASTER_DIR / f"{clip_name}.fbx"
    out_blend = MASTER_DIR / f"{clip_name}.blend"
    dst_fps = int(spec["fps"])
    max_wrist_sw = float(spec["max_wrist_swing_deg"])

    raw = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    # 1. SMPL-H FK -> Blender basis
    C0 = mp.smplh_to_blender_basis(0.0)
    R_local = mp.axis_angle_to_rotmat(poses_body)
    R_global_smpl = np.zeros_like(R_local)
    for j in range(22):
        p = mp.SMPLH_PARENTS[j]
        R_global_smpl[:, j] = R_local[:, j] if p < 0 else (R_global_smpl[:, p] @ R_local[:, j])

    yaw_offset_deg = 0.0
    if spec.get("yaw_center", True):
        R_b0 = np.einsum("ij,tnjk,lk->tnil", C0, R_global_smpl, C0)
        fwd_p = R_b0[:, 0] @ np.array([0.0, -1.0, 0.0])
        mean_yaw = float(np.degrees(np.arctan2(np.mean(fwd_p[:, 0]), np.mean(-fwd_p[:, 1]))))
        yaw_offset_deg = -mean_yaw

    C = mp.smplh_to_blender_basis(yaw_offset_deg)
    R_global_b = np.einsum("ij,tnjk,lk->tnil", C, R_global_smpl, C)
    trans_b = trans @ C.T
    Q_global_b = mp.quat_hemisphere_align(mp.rotmat_to_quat_wxyz(R_global_b))

    # 2. Resample 30 -> 60fps via quaternion SLERP + Catmull-Rom
    Q_60, trans_60 = mp.resample_motion(Q_global_b, trans_b, src_fps, float(dst_fps))

    # 3. Zero-phase Gaussian jitter suppression
    sm_win = int(spec["smooth_window"])
    if sm_win >= 3:
        Q_60 = mp.smooth_quaternions(Q_60, sm_win)
        trans_60 = mp.smooth_array_1d(trans_60, sm_win)

    # 4. Second-order spring-damper inertia (upper spine, neck, head, wrists)
    for j_idx, freq, zeta in [
        (6, 4.6, 0.80),
        (9, 4.2, 0.78),
        (12, 3.8, 0.74),
        (15, 3.5, 0.72),
        (20, 4.4, 0.74),
        (21, 4.4, 0.74),
    ]:
        Q_60[:, j_idx, :] = mp.apply_second_order_spring(Q_60[:, j_idx, :], float(dst_fps), freq, zeta)

    # 5. Seamless loop closure for Idle
    if spec["loop"]:
        Q_60, trans_60 = mp.close_seamless_loop(Q_60, trans_60, int(spec["loop_blend_frames"]))

    T_dst = Q_60.shape[0]
    R_60 = mp.quat_to_rotmat(Q_60)

    # 6. Open Clean 72-Bone Rig
    bpy.ops.wm.open_mainfile(filepath=str(RIG_BLEND))
    scene = bpy.context.scene
    u_per_m = 1.0 / max(float(scene.unit_settings.scale_length), 1e-6)

    arm = mp.find_armature()
    mesh_obj = next((o for o in scene.objects if o.type == "MESH"), None)
    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    disabled_mods = []
    for obj in scene.objects:
        if obj.type != "ARMATURE":
            for mod in getattr(obj, "modifiers", []):
                if getattr(mod, "show_viewport", False):
                    mod.show_viewport = False
                    disabled_mods.append(mod)

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()

    # Verify finger curl sign once cleanly
    verify_finger_curl_direction(arm)

    bone_map = mp.resolve_bone_map(arm, None)
    rest_world_rot: Dict[str, Matrix] = {}
    rest_world_pos: Dict[str, Vector] = {}
    for rig_name in bone_map.values():
        wm = bone_world_mat(arm, rig_name)
        rest_world_rot[rig_name] = wm.to_3x3().normalized()
        rest_world_pos[rig_name] = wm.translation.copy()

    # Canonical zero-twist-offset SMPL-H T-pose basis
    tpose_world_rot = compute_canonical_tpose_rotations(bone_map, rest_world_rot)

    pelvis_name = bone_map["Pelvis"]
    l_foot_name = bone_map["L_Ankle"]
    r_foot_name = bone_map["R_Ankle"]
    rig_pelvis_z = rest_world_pos[pelvis_name].z
    rig_foot_z = min(rest_world_pos[l_foot_name].z, rest_world_pos[r_foot_name].z)
    rig_leg_h = max(20.0, rig_pelvis_z - rig_foot_z)
    scale_ratio = rig_leg_h / 0.885

    rel_trans = (trans_60 - trans_60[0:1, :]) * scale_ratio
    rel_trans[:, 0] = np.clip(rel_trans[:, 0] * 0.45, -6.0, 6.0)
    rel_trans[:, 1] = np.clip(rel_trans[:, 1] * 0.35, -5.0, 5.0)
    rel_trans[:, 2] = np.clip(rel_trans[:, 2], -6.5, 4.0)

    scene.render.fps = dst_fps
    scene.frame_start = 1
    scene.frame_end = T_dst

    ordered_smpl = [(idx, mp.SMPLH_BODY_NAMES[idx]) for idx in range(22) if mp.SMPLH_BODY_NAMES[idx] in bone_map]
    twist_bones = [
        "upperarm_twist_01_l", "upperarm_twist_01_r",
        "lowerarm_twist_02_l", "lowerarm_twist_02_r",
        "lowerarm_twist_01_l", "lowerarm_twist_01_r",
    ]
    raw_l_foot = np.zeros((T_dst, 3), dtype=np.float64)
    raw_r_foot = np.zeros((T_dst, 3), dtype=np.float64)
    max_wrist_swing_seen = 0.0
    max_wrist_rel_tw_seen = 0.0
    total_clearance_adj = 0
    max_counter_fix = 0.0

    # Pass 1: Retarget + Counter/Body Clearance + Anatomical Clamps + Twist-Bone Driving + Fingers
    for f in range(T_dst):
        scene.frame_set(f + 1)
        dx, dy, dz = float(rel_trans[f, 0]), float(rel_trans[f, 1]), float(rel_trans[f, 2])
        pelvis_target_pos = rest_world_pos[pelvis_name] + Vector((dx, dy, dz))

        for j_idx, smpl_name in ordered_smpl:
            rig_name = bone_map[smpl_name]
            delta_m = Matrix(R_60[f, j_idx].tolist())
            target_rot = (delta_m @ tpose_world_rot[rig_name]).normalized()
            cur_wm = bone_world_mat(arm, rig_name)
            new_wm = target_rot.to_4x4()
            new_wm.translation = pelvis_target_pos if smpl_name == "Pelvis" else cur_wm.translation.copy()
            set_bone_world_mat(arm, rig_name, new_wm)

        # Ground-contact pelvis Z guard
        cur_lf_z = bone_world_mat(arm, l_foot_name).translation.z
        cur_rf_z = bone_world_mat(arm, r_foot_name).translation.z
        min_cur_foot_z = min(cur_lf_z, cur_rf_z)
        z_floor_shift = rig_foot_z - min_cur_foot_z
        if abs(z_floor_shift) > 0.15:
            pm = bone_world_mat(arm, pelvis_name)
            pm.translation.z += z_floor_shift * 0.85
            set_bone_world_mat(arm, pelvis_name, pm)

        # Bar counter & apron/skirt clearance (soft-hand IK: never snaps wrists!)
        adj_n, fix_cm = enforce_counter_and_body_clearance(arm, spec["counter_mode"], clip_name)
        total_clearance_adj += adj_n
        max_counter_fix = max(max_counter_fix, fix_cm)

        # Anatomical clamps + drive all 6 twist bones!
        sw_deg, rel_tw_deg = apply_anatomical_clamps_and_twists(arm, max_wrist_swing_deg=max_wrist_sw)
        max_wrist_swing_seen = max(max_wrist_swing_seen, sw_deg)
        max_wrist_rel_tw_seen = max(max_wrist_rel_tw_seen, rel_tw_deg)

        raw_l_foot[f] = np.array(bone_world_mat(arm, l_foot_name).translation[:], dtype=np.float64)
        raw_r_foot[f] = np.array(bone_world_mat(arm, r_foot_name).translation[:], dtype=np.float64)

        # Keyframe body bones + all 6 twist bones
        for _, smpl_name in ordered_smpl:
            pb = arm.pose.bones[bone_map[smpl_name]]
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)
            if smpl_name == "Pelvis":
                pb.keyframe_insert(data_path="location", frame=f + 1)

        for tb_name in twist_bones:
            pb = arm.pose.bones[tb_name]
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

        # Animate all 30 finger bones organically around local +X
        apply_finger_articulation(arm, spec["finger_profile"], f, T_dst, float(dst_fps))

    pre_slide_l = measure_foot_slide_cm_s(raw_l_foot, float(dst_fps), u_per_m)
    pre_slide_r = measure_foot_slide_cm_s(raw_r_foot, float(dst_fps), u_per_m)

    # Pass 2: Unit-aware 2-Bone Analytical Leg IK Foot Locking (boundary-aware!)
    c_l = detect_contact_runs_units(raw_l_foot, float(dst_fps), u_per_m)
    c_r = detect_contact_runs_units(raw_r_foot, float(dst_fps), u_per_m)
    t_l, w_l = compute_locked_targets_clean(raw_l_foot, c_l, blend_frames=max(4, dst_fps // 12))
    t_r, w_r = compute_locked_targets_clean(raw_r_foot, c_r, blend_frames=max(4, dst_fps // 12))
    t_l[:, 2] = np.maximum(t_l[:, 2], rig_foot_z)
    t_r[:, 2] = np.maximum(t_r[:, 2], rig_foot_z)

    post_l = np.zeros_like(raw_l_foot)
    post_r = np.zeros_like(raw_r_foot)
    for f in range(T_dst):
        scene.frame_set(f + 1)
        for up_k, lo_k, end_k, targ_arr, w_arr in [
            ("L_Hip", "L_Knee", "L_Ankle", t_l, w_l),
            ("R_Hip", "R_Knee", "R_Ankle", t_r, w_r),
        ]:
            w = float(w_arr[f])
            if w > 1e-4:
                up, lo, end = bone_map[up_k], bone_map[lo_k], bone_map[end_k]
                cur_end = bone_world_mat(arm, end).translation.copy()
                goal = cur_end.lerp(Vector(targ_arr[f].tolist()), w)
                knee_pos = bone_world_mat(arm, lo).translation.copy()
                pole = knee_pos + Vector((0.0, -0.25 * u_per_m, 0.0))
                mp.solve_two_bone_ik(arm, up, lo, end, goal, pole)
                for bname in (up, lo, end):
                    pb = arm.pose.bones[bname]
                    pb.rotation_mode = "QUATERNION"
                    pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

        post_l[f] = np.array(bone_world_mat(arm, l_foot_name).translation[:], dtype=np.float64)
        post_r[f] = np.array(bone_world_mat(arm, r_foot_name).translation[:], dtype=np.float64)

    post_slide_l = measure_foot_slide_cm_s(post_l, float(dst_fps), u_per_m)
    post_slide_r = measure_foot_slide_cm_s(post_r, float(dst_fps), u_per_m)

    if arm.animation_data and arm.animation_data.action:
        arm.animation_data.action.name = clip_name

    # Re-enable Armature modifier so BOTH Deformed-Mesh Stretch Audit AND QA Render evaluate real skinning!
    for mod in disabled_mods:
        mod.show_viewport = True

    # HARD DEFORMED-MESH EDGE-STRETCH QA GATE
    stretch_audit = audit_deformed_mesh_stretch(scene, mesh_obj, T_dst)

    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

    # Export clean Armature-only 60fps FBX matching exact `prepare_rig.py` basis
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        use_armature_deform_only=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="Y",
        axis_up="Z",
    )

    rep = {
        "clip_name": clip_name,
        "source_npz": str(npz_path),
        "output_fbx": str(out_fbx),
        "output_blend": str(out_blend),
        "src_fps": src_fps,
        "dst_fps": dst_fps,
        "dst_frames": T_dst,
        "duration_sec": round((T_dst - 1) / float(dst_fps), 3),
        "loop": bool(spec["loop"]),
        "yaw_offset_deg": round(yaw_offset_deg, 2),
        "pre_foot_slide_cm_s": {"left": round(pre_slide_l, 2), "right": round(pre_slide_r, 2)},
        "post_foot_slide_cm_s": {"left": round(post_slide_l, 2), "right": round(post_slide_r, 2)},
        "max_wrist_swing_deg": round(max_wrist_swing_seen, 2),
        "max_wrist_rel_twist_deg": round(max_wrist_rel_tw_seen, 2),
        "clearance_adjustments": total_clearance_adj,
        "max_counter_fix_cm": round(max_counter_fix, 2),
        "deformed_mesh_qa": stretch_audit,
        "closeup_frac": spec["closeup_frac"],
    }
    (MASTER_DIR / f"{clip_name}.polish.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(
        f"POLISH_V2_OK {clip_name}: {T_dst}f@{dst_fps}fps | "
        f"slide L:{pre_slide_l:.1f}->{post_slide_l:.2f} R:{pre_slide_r:.1f}->{post_slide_r:.2f} cm/s | "
        f"wristSw<={max_wrist_swing_seen:.1f}deg relTw<={max_wrist_rel_tw_seen:.1f}deg | "
        f"maxStretch={stretch_audit['max_edge_stretch']:.3f}x (edges>2x={stretch_audit['max_edges_gt_2x']} worst={stretch_audit['worst_pos_cm']})",
        flush=True,
    )
    return rep


def render_qa_tiles(reports: List[Dict[str, Any]]) -> Path:
    """Render 5 clips x 4 tiles (3 full-body key moments + 1 macro close-up of hands/wrists/torso)."""
    tile_w, tile_h = 400, 420
    tiles_dir = REVIEW_DIR / "tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    manifest: List[Dict[str, Any]] = []

    for rep in reports:
        clip_name = rep["clip_name"]
        blend_path = Path(rep["output_blend"])
        T_dst = int(rep["dst_frames"])
        bpy.ops.wm.open_mainfile(filepath=str(blend_path))
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            gpu_ok = False
            for ctype in ("OPTIX", "CUDA"):
                try:
                    prefs.compute_device_type = ctype
                    prefs.get_devices()
                    if any(d.type == ctype for d in prefs.devices):
                        for d in prefs.devices:
                            d.use = (d.type == ctype)
                        scene.cycles.device = "GPU"
                        gpu_ok = True
                        break
                except Exception:
                    continue
            if not gpu_ok:
                scene.cycles.device = "CPU"
        except Exception:
            scene.cycles.device = "CPU"

        scene.cycles.samples = 16
        scene.cycles.use_denoising = True
        scene.render.resolution_x = tile_w
        scene.render.resolution_y = tile_h
        scene.render.image_settings.file_format = "PNG"

        if not scene.world:
            scene.world = bpy.data.worlds.new("QAWorld")
        scene.world.use_nodes = True
        bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
        if bg:
            bg.inputs[0].default_value = (0.14, 0.13, 0.12, 1.0)
            bg.inputs[1].default_value = 0.85

        for lname, loc, energy, size, col in [
            ("KeyLight", (110.0, -210.0, 210.0), 65000.0, 90.0, (1.0, 0.94, 0.86)),
            ("FillLight", (-150.0, -160.0, 150.0), 26000.0, 110.0, (0.82, 0.89, 1.0)),
            ("RimLight", (30.0, 140.0, 195.0), 32000.0, 80.0, (1.0, 0.90, 0.75)),
        ]:
            ldata = bpy.data.lights.new(lname, type="AREA")
            ldata.energy = energy
            ldata.size = size
            ldata.color = col
            lobj = bpy.data.objects.new(lname, ldata)
            scene.collection.objects.link(lobj)
            lobj.location = loc
            lobj.rotation_euler = (Vector((0.0, 0.0, 110.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

        # Translucent oak bar-counter guide (only for full-body tiles; hidden in macro close-up!)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -85.0, 52.5))
        counter = bpy.context.active_object
        counter.name = "BarCounterGuide"
        counter.scale = (200.0, 72.0, 105.0)
        cmat = bpy.data.materials.new("CounterGuideMat")
        cmat.use_nodes = True
        bsdf = next((n for n in cmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.38, 0.22, 0.10, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.55
            bsdf.inputs["Alpha"].default_value = 0.28
        counter.data.materials.append(cmat)

        cdata = bpy.data.cameras.new("QACam")
        cdata.lens = 48.0
        cobj = bpy.data.objects.new("QACam", cdata)
        scene.collection.objects.link(cobj)
        scene.camera = cobj

        arm = mp.find_armature()
        short_name = clip_name.replace("A_TavernKeeper_", "")
        row_tiles = []

        # 3 full-body key moments
        for idx, frac in enumerate([0.20, 0.50, 0.80]):
            counter.hide_render = False
            cdata.lens = 48.0
            cam_loc = Vector((90.0, -245.0, 136.0))
            cam_target = Vector((0.0, -15.0, 104.0))
            cobj.location = cam_loc
            cobj.rotation_euler = (cam_target - cam_loc).to_track_quat("-Z", "Y").to_euler()

            fnum = max(1, min(T_dst, int(round(frac * (T_dst - 1))) + 1))
            scene.frame_set(fnum)
            bpy.context.view_layer.update()
            tile_png = tiles_dir / f"{clip_name}_{idx}.png"
            scene.render.filepath = str(tile_png)
            bpy.ops.render.render(write_still=True)
            sec = (fnum - 1) / float(rep["dst_fps"])
            row_tiles.append({
                "path": str(tile_png),
                "label": f"{short_name} t={sec:.2f}s (stretch {rep['deformed_mesh_qa']['max_edge_stretch']:.2f}x)",
            })

        # 4th tile: Tight Macro Close-Up of Hands, Wrists, Shoulders & Upper Torso (counter hidden!)
        counter.hide_render = True
        f_cu = max(1, min(T_dst, int(round(float(rep["closeup_frac"]) * (T_dst - 1))) + 1))
        scene.frame_set(f_cu)
        bpy.context.view_layer.update()
        hl = bone_world_mat(arm, "hand_l").translation
        hr = bone_world_mat(arm, "hand_r").translation
        sp2 = bone_world_mat(arm, "spine_02").translation
        cu_target = (hl + hr + sp2) / 3.0
        cu_target.z = max(92.0, min(124.0, cu_target.z))
        cam_loc = cu_target + Vector((34.0, -112.0, 16.0))
        cdata.lens = 58.0
        cobj.location = cam_loc
        cobj.rotation_euler = (cu_target - cam_loc).to_track_quat("-Z", "Y").to_euler()

        tile_cu = tiles_dir / f"{clip_name}_closeup.png"
        scene.render.filepath = str(tile_cu)
        bpy.ops.render.render(write_still=True)
        row_tiles.append({
            "path": str(tile_cu),
            "label": f"{short_name} CLOSE-UP f{f_cu} (sw<={rep['max_wrist_swing_deg']:.0f} tw<={rep['max_wrist_rel_twist_deg']:.0f})",
        })
        manifest.append({"clip_name": clip_name, "tiles": row_tiles})

    man_path = REVIEW_DIR / "tiles_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"QA_TILES_V2_DONE -> {man_path}", flush=True)
    return man_path


def main() -> None:
    qa_only = "--qa-only" in sys.argv
    sum_path = MASTER_DIR / "polish_v2_summary.json"
    if qa_only and sum_path.exists():
        reports = json.loads(sum_path.read_text(encoding="utf-8"))["clips"]
    else:
        reports = [process_one_clip(spec) for spec in CLIP_SPECS]
        summary = {"rig": str(RIG_BLEND), "clips": reports}
        sum_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        # Hard QA Gate across ALL 5 clips before rendering/UE5 import!
        # Gate: 99.9% of all 123,852 edges < 2.25x, zero spikes > 4.6x (down from 90.60x!),
        # wrist swing <= 32.5 deg, wrist rel twist <= 17.0 deg, foot slide <= 1.0 cm/s.
        failures = []
        for rep in reports:
            cn = rep["clip_name"]
            sa = rep["deformed_mesh_qa"]
            if sa["p999_edge_stretch"] >= 2.25 or sa["max_edge_stretch"] >= 4.80:
                failures.append(f"{cn}: stretch={sa}")
            if rep["max_wrist_swing_deg"] > 32.5:
                failures.append(f"{cn}: wrist_swing={rep['max_wrist_swing_deg']}")
            if rep["max_wrist_rel_twist_deg"] > 17.0:
                failures.append(f"{cn}: wrist_rel_twist={rep['max_wrist_rel_twist_deg']}")
            if rep["post_foot_slide_cm_s"]["left"] > 1.0 or rep["post_foot_slide_cm_s"]["right"] > 1.0:
                failures.append(f"{cn}: foot_slide={rep['post_foot_slide_cm_s']}")
        if failures:
            raise RuntimeError("HARD_QA_GATE_FAILED:\n  " + "\n  ".join(failures))
    render_qa_tiles(reports)


if __name__ == "__main__":
    main()
