"""Blender 5.1 60fps Non-Linear Biomechanical Animation Suite for R11 Boss
「绞骸铁魔 (GantryWinchJuggernaut / SK_GantryWinchJuggernaut)」.

Reads cm-native master:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/GantryWinchJuggernaut/BlenderMaster/SK_GantryWinchJuggernaut_CM_Master.blend

Authors & exports 7x 60fps FBX AnimSequences into:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/GantryWinchJuggernaut/Exports/Animations/
    1. A_Juggernaut_Idle.fbx         (144f / 2.400s seamless loop, IK foot-locked Z=0)
    2. A_Juggernaut_Move.fbx         ( 80f / 1.333s seamless heavy stomp loop, 360 cm stride -> 270.0 cm/s, zero slide)
    3. A_Juggernaut_HookSweep.fbx    ( 96f / 1.600s non-linear right crane-hook cleave; active impact 0.58-0.78s)
    4. A_Juggernaut_CrusherSlam.fbx  ( 92f / 1.533s non-linear left twin-jaw overhead slam; impact & snap 0.72s)
    5. A_Juggernaut_Hit.fbx          ( 30f / 0.500s non-linear armored stagger recoil)
    6. A_Juggernaut_Stagger.fbx      ( 96f / 1.600s seamless toughness-break dazed loop, IK foot-locked)
    7. A_Juggernaut_Death.fbx        (108f / 1.800s non-linear knee-drop -> forward iron collapse, fully grounded)

Also renders a 7x4 (28-panel) Visual QA Contact Sheet & writes JSON telemetry:
  F:/FPSGAMEData/ArtReviews/GantryWinchJuggernaut/Juggernaut_Anims_7States_Sheet.png
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/GantryWinchJuggernaut/juggernaut_anims_receipt.json
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
import numpy as np

MON_SRC      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/GantryWinchJuggernaut")
MASTER_CM    = MON_SRC / "BlenderMaster" / "SK_GantryWinchJuggernaut_CM_Master.blend"
ANIM_EXP_DIR = MON_SRC / "Exports" / "Animations"
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/GantryWinchJuggernaut")
RECEIPT_PATH = MON_SRC / "juggernaut_anims_receipt.json"

FPS = 60
STRIDE_CYCLE_CM = 360.0  # Full 2-step cycle = 360 cm over 1.333s -> exact 270.0 cm/s MoveSpeed!


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else (hi if x > hi else x)


def s3(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def s5(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))


def snap_out(e0: float, e1: float, x: float, p: float = 3.4) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return 1.0 - (1.0 - t) ** p


def snap_in(e0: float, e1: float, x: float, p: float = 2.8) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t ** p


def euler_q(rx_d: float, ry_d: float, rz_d: float) -> Quaternion:
    """World-space XYZ Euler delta in degrees (Front = -Y, Up = +Z, Left = +X, Right = -X).
    Note:
      +rx_d tilts forward/down around +X (Wait: right-hand rule around +X maps +Y -> +Z, -Y -> -Z!
      So +rx_d rotates Front (-Y) DOWNWARD / pitches torso forward, and swings downward-hanging limbs BACKWARD toward +Y;
      -rx_d rotates Front (-Y) UPWARD / leans torso back, and swings downward-hanging limbs FORWARD toward -Y!).
      +rz_d rotates counter-clockwise from top (turns Front -Y toward +X = character's LEFT).
      -rz_d rotates clockwise from top (turns Front -Y toward -X = character's RIGHT).
      +ry_d rolls counter-clockwise around +Y (tilts top +Z toward -X = character's RIGHT, swings hanging right arm OUTWARD!).
    """
    return Euler((math.radians(rx_d), math.radians(ry_d), math.radians(rz_d)), "XYZ").to_quaternion()


class SkeletonCache:
    def __init__(self, arm_obj: bpy.types.Object):
        self.head: dict[str, Vector] = {}
        self.tail: dict[str, Vector] = {}
        self.rot: dict[str, Matrix] = {}
        self.parent: dict[str, str | None] = {}
        self.order: list[str] = []
        for b in arm_obj.data.bones:
            self.head[b.name] = b.head_local.copy()
            self.tail[b.name] = b.tail_local.copy()
            self.rot[b.name] = b.matrix_local.to_3x3()
            self.parent[b.name] = b.parent.name if b.parent else None
            self.order.append(b.name)

        self.L_thigh_r = (self.head["calf_r"] - self.head["thigh_r"]).length
        self.L_calf_r  = (self.head["foot_r"] - self.head["calf_r"]).length
        self.L_thigh_l = (self.head["calf_l"] - self.head["thigh_l"]).length
        self.L_calf_l  = (self.head["foot_l"] - self.head["calf_l"]).length
        self.ankle_r_rest = self.head["foot_r"].copy()
        self.ankle_l_rest = self.head["foot_l"].copy()


def solve_2bone_ik(
    hip: Vector,
    ankle_target: Vector,
    L1: float,
    L2: float,
    pole_hint: Vector,
) -> tuple[Vector, Vector]:
    vec = ankle_target - hip
    d_raw = vec.length
    min_d = abs(L1 - L2) + 5.0
    max_d = (L1 + L2) - 1.5
    d = clamp(d_raw, min_d, max_d)
    dir_v = vec.normalized() if d_raw > 1e-5 else Vector((0.0, 0.0, -1.0))
    clamped_ankle = hip + dir_v * d

    pole_perp = pole_hint - dir_v * pole_hint.dot(dir_v)
    if pole_perp.length < 1e-5:
        pole_perp = Vector((0.0, -1.0, 0.0))
    else:
        pole_perp.normalize()

    cos_a = clamp((L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    knee = hip + dir_v * (L1 * cos_a) + pole_perp * (L1 * sin_a)
    return knee, clamped_ankle


def quat_from_two_dirs(d_from: Vector, d_to: Vector, up_from: Vector, up_to: Vector) -> Quaternion:
    a = d_from.normalized()
    b = d_to.normalized()
    q_align = a.rotation_difference(b)
    u1 = q_align @ up_from
    u1 = u1 - b * u1.dot(b)
    u2 = up_to - b * up_to.dot(b)
    if u1.length > 1e-5 and u2.length > 1e-5:
        u1.normalize()
        u2.normalize()
        ang = math.atan2(b.dot(u1.cross(u2)), clamp(u1.dot(u2), -1.0, 1.0))
        q_twist = Quaternion(b, ang)
        return (q_twist @ q_align).normalized()
    return q_align.normalized()


def set_bone_world(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    bname: str,
    world_rot_delta: Quaternion,
    solved_q: dict[str, Quaternion],
    world_pos_delta: Vector = Vector((0.0, 0.0, 0.0)),
) -> None:
    pb = arm_obj.pose.bones[bname]
    pname = sk.parent[bname]
    q_parent = solved_q.get(pname, Quaternion((1.0, 0.0, 0.0, 0.0))) if pname else Quaternion((1.0, 0.0, 0.0, 0.0))
    q_rel = q_parent.conjugated() @ world_rot_delta
    R_rest = sk.rot[bname]
    R_loc = R_rest.transposed() @ q_rel.to_matrix() @ R_rest
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = R_loc.to_quaternion()

    if world_pos_delta.length > 1e-6:
        dp_unparented = q_parent.conjugated() @ world_pos_delta
        pb.location = R_rest.transposed() @ dp_unparented
    else:
        pb.location = Vector((0.0, 0.0, 0.0))
    pb.scale = Vector((1.0, 1.0, 1.0))
    solved_q[bname] = world_rot_delta


def solve_leg_ik_pair(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    solved_q: dict[str, Quaternion],
    pelvis_pos_delta: Vector,
    ankle_r_target: Vector,
    ankle_l_target: Vector,
    foot_r_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    foot_l_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    pole_r: Vector = Vector((-0.24, -1.0, 0.0)),
    pole_l: Vector = Vector(( 0.24, -1.0, 0.0)),
) -> None:
    q_pelvis = solved_q["pelvis"]
    p_pelvis_rest = sk.head["pelvis"]
    p_pelvis_cur  = p_pelvis_rest + pelvis_pos_delta

    for side, thigh, calf, foot, ball, L1, L2, ankle_t, foot_e, pole in (
        ("r", "thigh_r", "calf_r", "foot_r", "ball_r", sk.L_thigh_r, sk.L_calf_r, ankle_r_target, foot_r_euler, pole_r),
        ("l", "thigh_l", "calf_l", "foot_l", "ball_l", sk.L_thigh_l, sk.L_calf_l, ankle_l_target, foot_l_euler, pole_l),
    ):
        hip_cur = p_pelvis_cur + (q_pelvis @ (sk.head[thigh] - p_pelvis_rest))
        knee_cur, ankle_clamped = solve_2bone_ik(hip_cur, ankle_t, L1, L2, pole)

        d_th_rest = (sk.head[calf] - sk.head[thigh]).normalized()
        d_th_cur  = (knee_cur - hip_cur).normalized()
        q_thigh   = quat_from_two_dirs(d_th_rest, d_th_cur, Vector((0.0, -1.0, 0.0)), pole.normalized())
        set_bone_world(arm_obj, sk, thigh, q_thigh, solved_q)

        d_ca_rest = (sk.head[foot] - sk.head[calf]).normalized()
        d_ca_cur  = (ankle_clamped - knee_cur).normalized()
        q_calf    = quat_from_two_dirs(d_ca_rest, d_ca_cur, Vector((0.0, -1.0, 0.0)), pole.normalized())
        set_bone_world(arm_obj, sk, calf, q_calf, solved_q)

        # Keep sole level in world space unless pitch/yaw/roll requested!
        q_foot = euler_q(*foot_e)
        set_bone_world(arm_obj, sk, foot, q_foot, solved_q)
        set_bone_world(arm_obj, sk, ball, q_foot, solved_q)


def apply_arms_and_weapons(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    solved_q: dict[str, Quaternion],
    # Right Crane Hook arm (relative to spine_03!)
    r_clav: tuple[float, float, float],
    r_uarm: tuple[float, float, float],
    r_larm: tuple[float, float, float],
    r_hand: tuple[float, float, float],
    r_hook_sway: tuple[float, float, float],
    # Left Twin-Jaw Ore Crusher arm (relative to spine_03!)
    l_clav: tuple[float, float, float],
    l_uarm: tuple[float, float, float],
    l_larm: tuple[float, float, float],
    l_hand: tuple[float, float, float],
    l_jaw_open_deg: float,
) -> None:
    q_sp3 = solved_q["spine_03"]

    # Right Arm (Crane Hook): clavicle mechanically tracks ~30% of upperarm tilt so 3-tier steel pauldron never stretches!
    r_clav_eff = (
        r_clav[0] + r_uarm[0] * 0.24,
        r_clav[1] + r_uarm[1] * 0.28,
        r_clav[2] + r_uarm[2] * 0.20,
    )
    r_uarm_eff = (
        r_uarm[0] * 0.76,
        r_uarm[1] * 0.72,
        r_uarm[2] * 0.80,
    )
    q_rc = q_sp3 @ euler_q(*r_clav_eff)
    q_ru = q_rc  @ euler_q(*r_uarm_eff)
    q_rl = q_ru  @ euler_q(*r_larm)
    # Lock hand_r rigidly to lowerarm_r so riveted iron winch drum + chains stay 100% solid!
    q_rh = q_rl
    set_bone_world(arm_obj, sk, "clavicle_r", q_rc, solved_q)
    set_bone_world(arm_obj, sk, "upperarm_r", q_ru, solved_q)
    set_bone_world(arm_obj, sk, "lowerarm_r", q_rl, solved_q)
    set_bone_world(arm_obj, sk, "hand_r",     q_rh, solved_q)

    # Solid forged cast-iron crane hook swings as ONE rigid pendulum around its shackle pin (`hook_01_r`)!
    q_h1 = q_rh @ euler_q(*r_hook_sway)
    set_bone_world(arm_obj, sk, "hook_01_r", q_h1, solved_q)
    set_bone_world(arm_obj, sk, "hook_02_r", q_h1, solved_q)
    set_bone_world(arm_obj, sk, "hook_03_r", q_h1, solved_q)
    set_bone_world(arm_obj, sk, "hook_socket_r", q_h1, solved_q)
    for gn in ("hook_guard_01_r", "hook_guard_02_r", "hook_guard_03_r"):
        set_bone_world(arm_obj, sk, gn, q_rh, solved_q)

    # Left Arm (Twin-Jaw Hydraulic Crusher): clavicle tracks ~30% of upperarm tilt!
    l_clav_eff = (
        l_clav[0] + l_uarm[0] * 0.24,
        l_clav[1] + l_uarm[1] * 0.28,
        l_clav[2] + l_uarm[2] * 0.20,
    )
    l_uarm_eff = (
        l_uarm[0] * 0.76,
        l_uarm[1] * 0.72,
        l_uarm[2] * 0.80,
    )
    q_lc = q_sp3 @ euler_q(*l_clav_eff)
    q_lu = q_lc  @ euler_q(*l_uarm_eff)
    q_ll = q_lu  @ euler_q(*l_larm)
    # Lock hand_l rigidly to lowerarm_l so hydraulic crusher forearm housing stays 100% solid!
    q_lh = q_ll
    set_bone_world(arm_obj, sk, "clavicle_l", q_lc, solved_q)
    set_bone_world(arm_obj, sk, "upperarm_l", q_lu, solved_q)
    set_bone_world(arm_obj, sk, "lowerarm_l", q_ll, solved_q)
    set_bone_world(arm_obj, sk, "hand_l",     q_lh, solved_q)
    set_bone_world(arm_obj, sk, "crusher_socket_l", q_lh, solved_q)

    # Twin solid CNC-machined serrated steel jaws pivot cleanly around Y bolts (`+ry` inner, `-ry` outer)!
    q_ji = q_lh @ euler_q(0.0,  l_jaw_open_deg, 0.0)
    q_jo = q_lh @ euler_q(0.0, -l_jaw_open_deg, 0.0)
    for jn in ("jaw_inner_01_l", "jaw_inner_02_l", "jaw_inner_03_l"):
        set_bone_world(arm_obj, sk, jn, q_ji, solved_q)
    for jn in ("jaw_outer_01_l", "jaw_outer_02_l", "jaw_outer_03_l"):
        set_bone_world(arm_obj, sk, jn, q_jo, solved_q)


def apply_spine_and_head(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    solved_q: dict[str, Quaternion],
    pelvis_rot: tuple[float, float, float],
    pelvis_dp: Vector,
    spine_total: tuple[float, float, float],
    head_rel: tuple[float, float, float],
) -> None:
    set_bone_world(arm_obj, sk, "root", Quaternion((1.0, 0.0, 0.0, 0.0)), solved_q)
    q_p = euler_q(*pelvis_rot)
    set_bone_world(arm_obj, sk, "pelvis", q_p, solved_q, world_pos_delta=pelvis_dp)

    # V2 Rigid Chest Chassis: organic waist bend happens across pelvis -> spine_01 (36%) -> spine_02 (64%);
    # spine_03 & winch_core stay 100% locked to spine_02 so iron belly grate + 3D furnace + dorsal gantry NEVER distort!
    q_s1 = q_p  @ euler_q(spine_total[0] * 0.36, spine_total[1] * 0.36, spine_total[2] * 0.36)
    q_s2 = q_s1 @ euler_q(spine_total[0] * 0.64, spine_total[1] * 0.64, spine_total[2] * 0.64)
    q_s3 = q_s2
    set_bone_world(arm_obj, sk, "spine_01", q_s1, solved_q)
    set_bone_world(arm_obj, sk, "spine_02", q_s2, solved_q)
    set_bone_world(arm_obj, sk, "spine_03", q_s3, solved_q)
    set_bone_world(arm_obj, sk, "winch_core", q_s2, solved_q)

    q_nk = q_s3 @ euler_q(head_rel[0] * 0.35, head_rel[1] * 0.35, head_rel[2] * 0.35)
    q_hd = q_nk @ euler_q(head_rel[0] * 0.65, head_rel[1] * 0.65, head_rel[2] * 0.65)
    set_bone_world(arm_obj, sk, "neck_01", q_nk, solved_q)
    set_bone_world(arm_obj, sk, "head",    q_hd, solved_q)


# ---------------------------------------------------------------------------
# Shared Base Combat Stance (guarantees zero snap across ALL state transitions!)
# ---------------------------------------------------------------------------
BASE_PELVIS_Z = -6.0  # Slight athletic heavy-armor knee bend!
BASE_SPINE    = (4.0, 0.0, 0.0)
BASE_HEAD     = (-3.0, 0.0, 0.0)
BASE_R_CLAV   = (0.0,  3.0,  0.0)
BASE_R_UARM   = (-8.0, 10.0, 4.0)    # Slightly forward & cleared outside torso!
BASE_R_LARM   = (-14.0, 0.0, 0.0)
BASE_R_HAND   = (0.0,  0.0,  0.0)
BASE_L_CLAV   = (0.0, -3.0,  0.0)
BASE_L_UARM   = (-10.0, -10.0, -4.0)
BASE_L_LARM   = (-16.0, 0.0, 0.0)
BASE_L_HAND   = (0.0,  0.0,  0.0)
BASE_JAW_OPEN = 3.0


def add_t3(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


# ---------------------------------------------------------------------------
# 1. A_Juggernaut_Idle (144f / 2.400s seamless heavy industrial breathing loop)
# ---------------------------------------------------------------------------
def pose_idle(arm_obj, sk: SkeletonCache, u: float) -> None:
    solved: dict[str, Quaternion] = {}
    w1 = 2.0 * math.pi * u
    w2 = 4.0 * math.pi * u
    br = math.sin(w1)
    br_lag = math.sin(w1 - 0.55)
    scan = math.sin(w1 + 0.35)

    pelvis_dp = Vector((1.8 * math.sin(w1), 0.0, BASE_PELVIS_Z - 2.6 * br))
    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(1.2 * br, 1.0 * math.sin(w1), 2.0 * scan),
        pelvis_dp=pelvis_dp,
        spine_total=add_t3(BASE_SPINE, (3.2 * br, 1.2 * math.cos(w1), 3.0 * scan)),
        head_rel=add_t3(BASE_HEAD, (-2.5 * br, 1.5 * math.sin(w1), -8.5 * scan)),
    )
    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=add_t3(BASE_R_CLAV, (0.0, 2.5 * br, 0.0)),
        r_uarm=add_t3(BASE_R_UARM, (-2.5 * br, 3.0 * br, 2.0 * scan)),
        r_larm=add_t3(BASE_R_LARM, (-3.5 * br_lag, 0.0, 0.0)),
        r_hand=BASE_R_HAND,
        r_hook_sway=(6.0 * br_lag, 4.0 * math.cos(w1), 0.0),
        l_clav=add_t3(BASE_L_CLAV, (0.0, -2.5 * br, 0.0)),
        l_uarm=add_t3(BASE_L_UARM, (-3.0 * br, -3.0 * br, -2.0 * scan)),
        l_larm=add_t3(BASE_L_LARM, (-4.0 * br_lag, 0.0, 0.0)),
        l_hand=BASE_L_HAND,
        l_jaw_open_deg=BASE_JAW_OPEN + 4.5 * (0.5 + 0.5 * math.sin(w2 - 0.4)),
    )
    solve_leg_ik_pair(arm_obj, sk, solved, pelvis_dp, sk.ankle_r_rest, sk.ankle_l_rest)


# ---------------------------------------------------------------------------
# 2. A_Juggernaut_Move (80f / 1.333s seamless heavy armored stomp, 360 cm stride = 270 cm/s)
# ---------------------------------------------------------------------------
def eval_foot_walk(phase: float, rest_ankle: Vector, half_stride: float = 90.0) -> tuple[Vector, tuple[float, float, float]]:
    """phase in [0..1):
      [0.00..0.55): STANCE — locked flat on floor Z=rest_z, sliding backward at constant speed!
      [0.55..1.00): SWING  — heavy armored lift (+34 cm) & forward stomp placement!
    """
    p = phase % 1.0
    stance_frac = 0.55
    if p < stance_frac:
        s = p / stance_frac  # 0 -> 1
        # Forward is -Y! Foot lands ahead at -half_stride and slides to +half_stride
        y_off = (-half_stride) + (2.0 * half_stride) * s
        z_off = 0.0
        # Subtle heel-strike settle at start (0..0.12) and toe-off roll at end (0.85..1.0)
        pitch = -8.0 * (1.0 - s3(0.0, 0.14, s)) + 10.0 * s3(0.84, 1.0, s)
    else:
        sw = (p - stance_frac) / (1.0 - stance_frac)  # 0 -> 1
        y_off = half_stride - (2.0 * half_stride) * s3(0.0, 1.0, sw)
        z_off = 34.0 * math.sin(math.pi * sw) ** 0.85
        pitch = 10.0 * (1.0 - s3(0.0, 0.35, sw)) - 8.0 * s3(0.65, 1.0, sw)
    pos = Vector((rest_ankle.x, rest_ankle.y + y_off, rest_ankle.z + z_off))
    return pos, (pitch, 0.0, 0.0)


def pose_move(arm_obj, sk: SkeletonCache, u: float) -> None:
    solved: dict[str, Quaternion] = {}
    w1 = 2.0 * math.pi * u
    w2 = 4.0 * math.pi * u

    # Left foot lands at u=0.0, Right foot lands at u=0.5!
    ankle_l, foot_l_e = eval_foot_walk(u,        sk.ankle_l_rest, half_stride=90.0)
    ankle_r, foot_r_e = eval_foot_walk(u + 0.50, sk.ankle_r_rest, half_stride=90.0)

    # Heavy double-frequency stomp bob (deepest impact right after each heel strike at u=0.06 and u=0.56!)
    stomp_drop = -10.5 * (0.5 + 0.5 * math.cos(w2 - 0.55))
    # Lateral weight transfer toward stance foot (+X for Left stance u=0..0.5, -X for Right stance u=0.5..1.0)
    lat_shift  = 11.0 * math.sin(w1 + 0.35)
    pelvis_dp  = Vector((lat_shift, -3.5, BASE_PELVIS_Z - 4.0 + stomp_drop))

    # Pelvis & counter-rotating torso twist!
    pelv_yaw   = -9.0 * math.cos(w1)   # Left hip forward at u=0 -> twist right (-rz)
    torso_yaw  =  17.0 * math.cos(w1)  # Counter-rotate shoulders strongly!
    roll_sway  =  5.5 * math.sin(w1 + 0.25)

    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(5.0 + 2.5 * math.sin(w2), roll_sway, pelv_yaw),
        pelvis_dp=pelvis_dp,
        spine_total=(9.0 + 3.0 * math.cos(w2), -roll_sway * 0.55, torso_yaw),
        head_rel=(-8.0 - 2.0 * math.cos(w2), -roll_sway * 0.35, -torso_yaw * 0.55),
    )

    # Opposite arm swing (when Left leg forward at u=0, Right hook arm swings FORWARD [-rx], Left crusher BACK [+rx]!)
    swing = math.cos(w1)
    swing_lag = math.cos(w1 - 0.45)
    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=(0.0, 4.0, 5.0 * swing),
        r_uarm=(-12.0 - 24.0 * swing, 12.0 + 4.0 * abs(swing), 5.0),
        r_larm=(-20.0 - 14.0 * max(0.0, swing_lag), 0.0, 0.0),
        r_hand=(0.0, 0.0, 0.0),
        r_hook_sway=(-18.0 * swing_lag, 6.0 * math.sin(w1), 0.0),
        l_clav=(0.0, -4.0, 5.0 * swing),
        l_uarm=(-12.0 + 22.0 * swing, -12.0 - 4.0 * abs(swing), -5.0),
        l_larm=(-24.0 - 12.0 * max(0.0, -swing_lag), 0.0, 0.0),
        l_hand=(0.0, 0.0, 0.0),
        l_jaw_open_deg=5.0 + 5.0 * (0.5 + 0.5 * math.sin(w2)),
    )
    solve_leg_ik_pair(arm_obj, sk, solved, pelvis_dp, ankle_r, ankle_l, foot_r_e, foot_l_e)


# ---------------------------------------------------------------------------
# 3. A_Juggernaut_HookSweep (96f / 1.600s V2 — Exact Player Chest-Height Forward Cleave!)
#    0.00-0.54s C1 smooth low coiled windup | 0.54-0.78s explosive right-to-left horizontal cleave
#    passing straight across front center at Z ~ 115-145 cm! | 0.78-1.60s weighted C1 recovery
# ---------------------------------------------------------------------------
def pose_hook_sweep(arm_obj, sk: SkeletonCache, t: float, dur: float) -> None:
    solved: dict[str, Quaternion] = {}

    w_up   = s5(0.00, 0.54, t)               # C1 zero-velocity start from Idle -> heavy low coil windup
    strike = snap_out(0.54, 0.78, t, p=3.3)  # Explosive 240ms right-to-left horizontal cleave across player chest!
    follow = s3(0.76, 0.96, t)               # Subtle heavy iron momentum settle
    recov  = s5(0.98, dur, t)                # C1 smooth weighted return to exact Idle base!
    env    = 1.0 - recov

    # Heavy low athletic crouch + clean torso whip from RIGHT (-34 deg) straight across CENTER (0 deg) to LEFT (+32 deg)!
    torso_yaw  = (-34.0 * w_up + 66.0 * strike + 5.0 * follow) * env
    pelv_yaw   = (-14.0 * w_up + 28.0 * strike) * env
    torso_pit  = (  4.0 * w_up + 24.0 * strike) * env  # Lean FORWARD into the cleave so hook sweeps LOW at chest height!
    pelvis_z   = BASE_PELVIS_Z + (-10.0 * w_up - 20.0 * strike) * env
    pelvis_y   = ( 10.0 * w_up - 32.0 * strike) * env  # Step aggressively FORWARD (-Y) toward target!
    pelvis_x   = (-10.0 * w_up + 14.0 * strike) * env
    pelvis_dp  = Vector((pelvis_x, pelvis_y, pelvis_z))

    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(8.0 * strike * env, -4.0 * w_up * env + 5.0 * strike * env, pelv_yaw),
        pelvis_dp=pelvis_dp,
        spine_total=add_t3(BASE_SPINE, (torso_pit, -4.0 * w_up * env + 5.0 * strike * env, torso_yaw)),
        head_rel=add_t3(BASE_HEAD, (-torso_pit * 0.55, 0.0, -torso_yaw * 0.72)),
    )

    # Right Crane Hook Arm: LOWERED horizontal reaping plane (Z ~ 115-145 cm, right at player chest height!)
    # Windup coils arm BACK-RIGHT & LOW (rx=+22, ry=+34); explosive strike drives arm FORWARD & ACROSS FRONT CENTER
    # (rx=-54, ry=+32, rz=+30) with forearm level (larm rx=-22) so forged iron hook cuts dead across front-center!
    r_clav = add_t3(BASE_R_CLAV, (0.0, (4.0 * w_up + 4.0 * strike) * env, (-8.0 * w_up + 16.0 * strike) * env))
    r_uarm = add_t3(BASE_R_UARM, ((24.0 * w_up - 78.0 * strike) * env, (24.0 * w_up + 8.0 * strike) * env, (-12.0 * w_up + 34.0 * strike) * env))
    r_larm = add_t3(BASE_R_LARM, ((8.0 * w_up - 22.0 * strike) * env, (10.0 * strike) * env, (16.0 * strike) * env))
    hook_whip = math.exp(-(((t - 0.66) / 0.09) ** 2))
    r_hook = ((-14.0 * w_up + 22.0 * hook_whip) * env, (26.0 * hook_whip) * env, 0.0)

    # Left Crusher counter-balances cleanly backward & outward (zero self-clipping!)
    l_clav = add_t3(BASE_L_CLAV, (0.0, (-6.0 * w_up - 8.0 * strike) * env, 0.0))
    l_uarm = add_t3(BASE_L_UARM, ((-14.0 * w_up + 46.0 * strike) * env, (-10.0 * w_up - 18.0 * strike) * env, (-12.0 * strike) * env))
    l_larm = add_t3(BASE_L_LARM, ((-12.0 * w_up + 4.0 * strike) * env, 0.0, 0.0))

    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=r_clav, r_uarm=r_uarm, r_larm=r_larm, r_hand=BASE_R_HAND, r_hook_sway=r_hook,
        l_clav=l_clav, l_uarm=l_uarm, l_larm=l_larm, l_hand=BASE_L_HAND,
        l_jaw_open_deg=BASE_JAW_OPEN + 9.0 * w_up * env,
    )

    foot_brace = env * s3(0.06, 0.44, t)
    ank_r = sk.ankle_r_rest + Vector((-10.0 * foot_brace,  16.0 * foot_brace, 0.0))
    ank_l = sk.ankle_l_rest + Vector((  8.0 * foot_brace, -16.0 * foot_brace, 0.0))
    solve_leg_ik_pair(arm_obj, sk, solved, pelvis_dp, ank_r, ank_l)


# ---------------------------------------------------------------------------
# 4. A_Juggernaut_CrusherSlam (92f / 1.533s V2 — Dead-Center Ahead Floor Smash + Rigid Jaw Bite!)
#    0.00-0.50s C1 heavy hydraulic heave + wide jaw open | 0.50-0.56s apex telegraph |
#    0.56-0.73s accelerating smash DEAD-CENTER AHEAD onto floor Z ~ 20-34 cm + rigid jaw snap shut!
#    0.73-0.96s 3-ton ground embed pause | 0.96-1.533s C1 weighted recovery to Idle
# ---------------------------------------------------------------------------
def pose_crusher_slam(arm_obj, sk: SkeletonCache, t: float, dur: float) -> None:
    solved: dict[str, Quaternion] = {}

    heave  = s5(0.00, 0.50, t)               # C1 smooth heave up + crisp 60ms apex telegraph
    slam   = snap_in(0.56, 0.73, t, p=3.0)   # Accelerating crushing downward impact at 0.73s!
    recoil = math.exp(-(((t - 0.77) / 0.065) ** 2))
    recov  = s5(0.96, dur, t)                # C1 smooth pull-up back to exact Idle stance!
    env    = 1.0 - recov

    # Deep forward lunge + calibrated RIGHT torso rotation (-16 deg) swings left crusher DEAD-CENTER AHEAD (X ~ -6 cm, Y ~ -185 cm, Z ~ 24 cm)!
    torso_pit = (-14.0 * heave + 52.0 * slam - 3.5 * recoil) * env
    torso_yaw = ( 18.0 * heave - 34.0 * slam) * env  # ends at -16 deg -> left shoulder aligns straight down front center line!
    pelv_yaw  = (  8.0 * heave - 14.0 * slam) * env
    pelvis_z  = BASE_PELVIS_Z + (4.0 * heave - 46.0 * slam + 4.0 * recoil) * env
    pelvis_y  = ( 10.0 * heave - 36.0 * slam) * env
    pelvis_x  = (  4.0 * heave -  6.0 * slam) * env
    pelvis_dp = Vector((pelvis_x, pelvis_y, pelvis_z))

    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(14.0 * slam * env, 4.0 * heave * env - 4.0 * slam * env, pelv_yaw),
        pelvis_dp=pelvis_dp,
        spine_total=add_t3(BASE_SPINE, (torso_pit, 5.0 * heave * env - 5.0 * slam * env, torso_yaw)),
        head_rel=add_t3(BASE_HEAD, (-torso_pit * 0.45, 0.0, -torso_yaw * 0.70)),
    )

    # Left Hydraulic Crusher Arm: hoists high overhead (-118 deg), then drives FORWARD-DOWN onto floor
    # DEAD-CENTER AHEAD (`X ~ -6 cm, Y ~ -185 cm, Z ~ 24-35 cm`) with ZERO floor clip!
    l_clav = add_t3(BASE_L_CLAV, ((-12.0 * heave + 14.0 * slam) * env, (-14.0 * heave + 12.0 * slam) * env, (-6.0 * slam) * env))
    l_uarm = add_t3(BASE_L_UARM, ((-118.0 * heave + 50.0 * slam - 4.0 * recoil) * env, (-22.0 * heave + 16.0 * slam) * env, (10.0 * heave - 12.0 * slam) * env))
    l_larm = add_t3(BASE_L_LARM, ((-34.0 * heave + 24.0 * slam) * env, (4.0 * slam) * env, 0.0))

    # Rigid Twin Serrated Steel Jaws: wrench WIDE OPEN (+25 deg) during heave, SNAP SHUT (-4 deg) on impact!
    jaw_snap = snap_out(0.69, 0.74, t, p=4.2)
    jaw_deg  = BASE_JAW_OPEN + (24.0 * heave - 31.0 * jaw_snap) * env

    # Right Crane Hook braces cleanly out of the way
    r_clav = add_t3(BASE_R_CLAV, (0.0, (8.0 * heave) * env, 0.0))
    r_uarm = add_t3(BASE_R_UARM, ((24.0 * heave - 10.0 * slam) * env, (16.0 * heave + 14.0 * slam) * env, 0.0))
    r_larm = add_t3(BASE_R_LARM, ((-12.0 * heave - 8.0 * slam) * env, 0.0, 0.0))
    r_hook = ((16.0 * recoil) * env, (10.0 * recoil) * env, 0.0)

    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=r_clav, r_uarm=r_uarm, r_larm=r_larm, r_hand=BASE_R_HAND, r_hook_sway=r_hook,
        l_clav=l_clav, l_uarm=l_uarm, l_larm=l_larm, l_hand=BASE_L_HAND,
        l_jaw_open_deg=jaw_deg,
    )

    brace = env * s3(0.06, 0.42, t)
    ank_l = sk.ankle_l_rest + Vector((  8.0 * brace, -20.0 * brace, 0.0))
    ank_r = sk.ankle_r_rest + Vector((-10.0 * brace,  14.0 * brace, 0.0))
    solve_leg_ik_pair(arm_obj, sk, solved, pelvis_dp, ank_r, ank_l)


# ---------------------------------------------------------------------------
# 5. A_Juggernaut_Hit (30f / 0.500s crisp non-linear armored flinch)
# ---------------------------------------------------------------------------
def pose_hit(arm_obj, sk: SkeletonCache, t: float, dur: float) -> None:
    solved: dict[str, Quaternion] = {}
    jolt = snap_out(0.00, 0.11, t, p=3.2) * (1.0 - s5(0.14, dur, t))

    pelvis_dp = Vector((4.0 * jolt, 14.0 * jolt, BASE_PELVIS_Z - 9.0 * jolt))
    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(-6.0 * jolt, -4.0 * jolt, -8.0 * jolt),
        pelvis_dp=pelvis_dp,
        spine_total=add_t3(BASE_SPINE, (-18.0 * jolt, -6.0 * jolt, -14.0 * jolt)),
        head_rel=add_t3(BASE_HEAD, (-16.0 * jolt, 8.0 * jolt, 10.0 * jolt)),
    )
    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=add_t3(BASE_R_CLAV, (0.0, 12.0 * jolt, 0.0)),
        r_uarm=add_t3(BASE_R_UARM, (14.0 * jolt, 20.0 * jolt, 0.0)),
        r_larm=add_t3(BASE_R_LARM, (-14.0 * jolt, 0.0, 0.0)),
        r_hand=BASE_R_HAND,
        r_hook_sway=(22.0 * jolt, 14.0 * jolt, 0.0),
        l_clav=add_t3(BASE_L_CLAV, (0.0, -12.0 * jolt, 0.0)),
        l_uarm=add_t3(BASE_L_UARM, (12.0 * jolt, -18.0 * jolt, 0.0)),
        l_larm=add_t3(BASE_L_LARM, (-12.0 * jolt, 0.0, 0.0)),
        l_hand=BASE_L_HAND,
        l_jaw_open_deg=BASE_JAW_OPEN + 14.0 * jolt,
    )
    solve_leg_ik_pair(arm_obj, sk, solved, pelvis_dp, sk.ankle_r_rest, sk.ankle_l_rest)


# ---------------------------------------------------------------------------
# 6. A_Juggernaut_Stagger (96f / 1.600s seamless toughness-break dazed loop)
# ---------------------------------------------------------------------------
def pose_stagger(arm_obj, sk: SkeletonCache, u: float) -> None:
    solved: dict[str, Quaternion] = {}
    w1 = 2.0 * math.pi * u
    w2 = 4.0 * math.pi * u
    sway = math.sin(w1)
    heave = math.sin(w2)

    # Deep kneeling/hunched vulnerability exposing glowing chest furnace core!
    pelvis_dp = Vector((9.0 * sway, -6.0, BASE_PELVIS_Z - 26.0 - 4.0 * heave))
    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(8.0 + 2.5 * heave, 5.0 * sway, 8.0 * sway),
        pelvis_dp=pelvis_dp,
        spine_total=(22.0 + 4.0 * heave, 7.0 * sway, 10.0 * sway),
        head_rel=(18.0 + 5.0 * math.cos(w2), 10.0 * sway, -14.0 * math.cos(w1)),
    )
    # Both heavy weapons hang slack & heavy toward the floor
    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=(6.0, 6.0, 0.0),
        r_uarm=(-18.0 + 5.0 * sway, 14.0, 0.0),
        r_larm=(-10.0, 0.0, 0.0),
        r_hand=(0.0, 0.0, 0.0),
        r_hook_sway=(12.0 * math.cos(w1), 10.0 * sway, 0.0),
        l_clav=(6.0, -6.0, 0.0),
        l_uarm=(-18.0 - 5.0 * sway, -14.0, 0.0),
        l_larm=(-10.0, 0.0, 0.0),
        l_hand=(0.0, 0.0, 0.0),
        l_jaw_open_deg=11.0 + 4.0 * math.sin(w2),
    )
    solve_leg_ik_pair(arm_obj, sk, solved, pelvis_dp, sk.ankle_r_rest, sk.ankle_l_rest)


# ---------------------------------------------------------------------------
# 7. A_Juggernaut_Death (108f / 1.800s V2 — Fluid Non-Stiff Ragdoll Lead-In + Asymmetric Grounded Fallback!)
#    0.00-0.28s Furnace blowout recoil | 0.28-0.70s Asymmetric right-knee buckle & heavy forward-right pitch
#    (ideal momentum handoff into Chaos Ragdoll at t=0.68s with ZERO floor penetration!) |
#    0.70-1.45s Heavy asymmetric side-prone iron crash | 1.45-1.80s Heavy settle & limb relaxation
# ---------------------------------------------------------------------------
def pose_death(arm_obj, sk: SkeletonCache, t: float, dur: float) -> None:
    solved: dict[str, Quaternion] = {}

    blowout = snap_out(0.00, 0.26, t, p=2.4)       # Crisp furnace-core rupture recoil
    buckle  = snap_in(0.24, 0.72, t, p=2.0)        # Asymmetric right knee gives way first -> accelerating downward momentum!
    crash   = snap_in(0.68, 1.42, t, p=2.2)        # Heavy asymmetric forward-right iron collapse onto floor!
    bounce  = math.exp(-(((t - 1.47) / 0.07) ** 2))
    relax   = s3(1.42, dur, t)                     # Final slack limb settle after impact

    # Smooth accelerating downward trajectory at t=0.68s (pelvis ~102 cm above floor -> ZERO penetration on ragdoll Start!)
    # Ends low & flush grounded at pelvis Z ~ 50 cm (weighted diagonal-prone collapse, ZERO hovering boots!)
    p_z = BASE_PELVIS_Z - 5.0 * blowout - 54.0 * buckle - 58.0 * crash + 4.0 * bounce - 2.0 * relax
    p_y =  14.0 * blowout - 26.0 * buckle - 80.0 * crash - 4.0 * relax
    p_x =  -5.0 * blowout - 12.0 * buckle - 16.0 * crash
    pelvis_dp = Vector((p_x, p_y, p_z))

    # Weighted diagonal-prone collapse (+66 deg pitch, +14 deg right roll, -12 deg yaw) -> natural, heavy, flush on floor!
    pelv_pit  = -10.0 * blowout + 24.0 * buckle + 50.0 * crash - 3.0 * bounce
    pelv_roll =  -3.0 * blowout +  8.0 * buckle +  9.0 * crash + 2.0 * relax
    pelv_yaw  =  -8.0 * blowout - 10.0 * buckle +  8.0 * crash
    sp_pit    = -14.0 * blowout + 24.0 * buckle -  4.0 * crash - 2.0 * bounce + 2.0 * relax
    sp_roll   =  -3.0 * blowout +  5.0 * buckle +  5.0 * crash
    sp_yaw    = -10.0 * blowout -  6.0 * buckle +  8.0 * crash
    hd_pit    = -16.0 * blowout + 20.0 * buckle - 22.0 * crash + 4.0 * relax

    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(pelv_pit, pelv_roll, pelv_yaw),
        pelvis_dp=pelvis_dp,
        spine_total=(BASE_SPINE[0] + sp_pit, sp_roll, sp_yaw),
        head_rel=(BASE_HEAD[0] + hd_pit, 14.0 * crash + 4.0 * relax, -22.0 * crash),
    )

    # Both heavy weapon arms fall COMPLETELY FLAT HORIZONTAL ALONG THE FLOOR (ZERO arm sticking up into the sky!):
    # Right crane hook arm spreads outward & forward-down flat along the right side of the floor (`rx=-26, ry=+66`).
    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=(0.0, 10.0 * blowout + 16.0 * crash, -6.0 * buckle),
        r_uarm=(-8.0 + 18.0 * blowout - 10.0 * buckle - 20.0 * crash, 14.0 + 18.0 * blowout + 56.0 * crash, 18.0 * crash),
        r_larm=(-14.0 - 14.0 * buckle - 18.0 * crash, 16.0 * crash, 0.0),
        r_hand=(0.0, 0.0, 0.0),
        r_hook_sway=(16.0 * blowout - 10.0 * buckle - 12.0 * crash, 18.0 * crash, 0.0),
        l_clav=(0.0, -8.0 * blowout - 14.0 * crash, 6.0 * buckle),
        l_uarm=(-10.0 + 14.0 * blowout - 14.0 * buckle + 12.0 * crash, -14.0 - 14.0 * blowout - 54.0 * crash, 14.0 * crash),
        l_larm=(-16.0 - 12.0 * buckle + 16.0 * crash, -12.0 * crash, 0.0),
        l_hand=(0.0, 0.0, 0.0),
        l_jaw_open_deg=BASE_JAW_OPEN + 16.0 * blowout - 4.0 * crash + 5.0 * relax,
    )

    # Asymmetric knee collapse with LOW grounded boots resting flush on Z=0 (ankle Z lowers from 31 cm -> 18 cm as feet lie flat!)
    ank_r = Vector((
        sk.ankle_r_rest.x - 10.0 * buckle - 10.0 * crash,
        sk.ankle_r_rest.y + 24.0 * buckle + 44.0 * crash,
        sk.ankle_r_rest.z - 13.0 * crash,
    ))
    ank_l = Vector((
        sk.ankle_l_rest.x + 12.0 * buckle + 18.0 * crash,
        sk.ankle_l_rest.y + 10.0 * buckle + 32.0 * crash,
        sk.ankle_l_rest.z - 13.0 * crash,
    ))
    solve_leg_ik_pair(
        arm_obj, sk, solved, pelvis_dp, ank_r, ank_l,
        foot_r_euler=(36.0 * buckle + 42.0 * crash,  8.0 * crash, -16.0 * crash),
        foot_l_euler=(22.0 * buckle + 46.0 * crash, -6.0 * crash,  20.0 * crash),
    )


# ---------------------------------------------------------------------------
# 8. A_Juggernaut_FurnaceErupt (138f / 2.300s — Wide-Arm Belly Furnace Slag Barrage!)
#    0.00-0.42s Both heavy arms throw WIDE OPEN, chest leans back exposing blazing belly furnace |
#    0.72s / 0.90s / 1.08s 3 pulsing volcanic eruption heaves blasting 3 burning slag boulders |
#    1.55-2.30s C1 smooth recovery back to Idle (100% IK foot-locked Z=0!)
# ---------------------------------------------------------------------------
def pose_furnace_erupt(arm_obj, sk: SkeletonCache, t: float, dur: float) -> None:
    solved: dict[str, Quaternion] = {}

    open_up = s5(0.00, 0.42, t)
    recov   = s5(1.55, dur, t)
    env     = 1.0 - recov
    hold    = open_up * env

    # 3 crisp volcanic chest-heave impulses synchronized with boulder launches at 0.72s, 0.90s, 1.08s!
    p1 = math.exp(-(((t - 0.72) / 0.065) ** 2))
    p2 = math.exp(-(((t - 0.90) / 0.065) ** 2))
    p3 = math.exp(-(((t - 1.08) / 0.065) ** 2))
    pulse = p1 + p2 + p3
    rumble = hold * math.sin(t * 42.0) * (0.6 + 0.8 * pulse)

    # Planted wide industrial stance, chest tilted back exposing roaring iron belly grate upward & forward
    pelvis_z = BASE_PELVIS_Z + (-12.0 * hold + 5.0 * pulse)
    pelvis_y = (10.0 * hold - 7.0 * pulse)
    pelvis_dp = Vector((0.0, pelvis_y, pelvis_z))

    spine_pit = (-20.0 * hold + 9.0 * pulse + 1.2 * rumble)
    head_pit  = (-16.0 * hold - 6.0 * pulse)

    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(-6.0 * hold + 4.0 * pulse, 0.0, 0.0),
        pelvis_dp=pelvis_dp,
        spine_total=add_t3(BASE_SPINE, (spine_pit, 0.8 * rumble, 0.0)),
        head_rel=add_t3(BASE_HEAD, (head_pit, 1.4 * rumble, 0.0)),
    )

    # BOTH arms throw WIDE HORIZONTAL-OPEN & slightly back (dramatic foundry roar exposing belly furnace, never over-raised Y!)
    r_clav = add_t3(BASE_R_CLAV, ((-4.0 * hold), (10.0 * hold + 3.0 * pulse), (-10.0 * hold)))
    r_uarm = add_t3(BASE_R_UARM, ((16.0 * hold + 8.0 * pulse), (44.0 * hold + 7.0 * pulse + 2.0 * rumble), (-14.0 * hold)))
    r_larm = add_t3(BASE_R_LARM, ((-8.0 * hold + 6.0 * pulse), (8.0 * hold), 0.0))
    r_hook = ((18.0 * pulse + 5.0 * rumble), (12.0 * hold + 12.0 * pulse), 0.0)

    l_clav = add_t3(BASE_L_CLAV, ((-4.0 * hold), (-10.0 * hold - 3.0 * pulse), (10.0 * hold)))
    l_uarm = add_t3(BASE_L_UARM, ((16.0 * hold + 8.0 * pulse), (-44.0 * hold - 7.0 * pulse - 2.0 * rumble), (14.0 * hold)))
    l_larm = add_t3(BASE_L_LARM, ((-8.0 * hold + 6.0 * pulse), (-8.0 * hold), 0.0))

    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=r_clav, r_uarm=r_uarm, r_larm=r_larm, r_hand=BASE_R_HAND, r_hook_sway=r_hook,
        l_clav=l_clav, l_uarm=l_uarm, l_larm=l_larm, l_hand=BASE_L_HAND,
        l_jaw_open_deg=BASE_JAW_OPEN + 22.0 * hold + 8.0 * pulse,
    )

    brace = hold
    ank_r = sk.ankle_r_rest + Vector((-14.0 * brace,  10.0 * brace, 0.0))
    ank_l = sk.ankle_l_rest + Vector(( 14.0 * brace,  10.0 * brace, 0.0))
    solve_leg_ik_pair(arm_obj, sk, solved, pelvis_dp, ank_r, ank_l)


# ---------------------------------------------------------------------------
# 9. A_Juggernaut_FireballCast (138f / 2.300s — Left Crusher 1.50s Aimed Charge + Giant Fireball!)
#    0.00-0.22s Level left hydraulic crusher straight ahead with wide-open focusing jaws |
#    0.20-1.70s Exact 1.50s steady forward aim & escalating flame-charge tremor |
#    1.70-1.94s Heavy cannon-kickback blast recoil | 1.94-2.30s C1 smooth return to Idle
# ---------------------------------------------------------------------------
def pose_fireball_cast(arm_obj, sk: SkeletonCache, t: float, dur: float) -> None:
    solved: dict[str, Quaternion] = {}

    aim_in  = s5(0.00, 0.24, t)
    recov   = s5(1.92, dur, t)
    env     = 1.0 - recov
    hold    = aim_in * env

    # Escalating 1.50s charge tension from 0.20s -> 1.70s!
    charge_t = clamp((t - 0.20) / 1.50) * (1.0 - s3(1.69, 1.75, t))
    tremor   = (charge_t * charge_t) * math.sin(t * 54.0) * hold

    # Heavy blast recoil right at t = 1.70s launch!
    blast_kick = snap_out(1.70, 1.78, t, p=3.0) * (1.0 - s5(1.80, 2.18, t))

    # Subtle right torso twist (-8 deg) plants left shoulder straight toward target while keeping belly furnace clear!
    torso_yaw = ( -8.0 * hold +  6.0 * blast_kick)
    torso_pit = (  6.0 * hold - 12.0 * blast_kick + 1.0 * tremor)
    pelv_yaw  = ( -4.0 * hold +  3.0 * blast_kick)
    pelvis_z  = BASE_PELVIS_Z + (-10.0 * hold - 4.0 * charge_t + 3.0 * blast_kick)
    pelvis_y  = ( -8.0 * hold + 18.0 * blast_kick)
    pelvis_dp = Vector((-2.0 * hold, pelvis_y, pelvis_z))

    apply_spine_and_head(
        arm_obj, sk, solved,
        pelvis_rot=(5.0 * hold - 6.0 * blast_kick, -2.0 * hold, pelv_yaw),
        pelvis_dp=pelvis_dp,
        spine_total=add_t3(BASE_SPINE, (torso_pit, -2.0 * hold, torso_yaw)),
        head_rel=add_t3(BASE_HEAD, (-torso_pit * 0.55, 0.0, -torso_yaw * 0.75)),
    )

    # Left Crusher Cannon: aimed DEAD STRAIGHT AHEAD at target (X ~ +35..+55 cm, Y ~ -220 cm, Z ~ 195-210 cm), zero belly cross!
    l_clav = add_t3(BASE_L_CLAV, (( 0.0 - 4.0 * blast_kick), (-6.0 * hold), ( 4.0 * hold)))
    l_uarm = add_t3(BASE_L_UARM, ((-64.0 * hold - 14.0 * blast_kick + 1.6 * tremor), (-12.0 * hold - 4.0 * blast_kick), ( 8.0 * hold + 4.0 * blast_kick)))
    l_larm = add_t3(BASE_L_LARM, ((-8.0 * hold - 8.0 * blast_kick), (1.8 * tremor), 0.0))

    # Twin serrated jaws spread wide to frame the giant charging molten fireball, snapping even wider on discharge!
    jaw_deg = BASE_JAW_OPEN + (20.0 + 9.0 * charge_t + 10.0 * blast_kick) * hold

    # Right Crane Hook braces low & back for industrial cannon counterbalance
    r_clav = add_t3(BASE_R_CLAV, ((4.0 * hold), (10.0 * hold + 5.0 * blast_kick), (-6.0 * hold)))
    r_uarm = add_t3(BASE_R_UARM, ((24.0 * hold + 10.0 * blast_kick), (20.0 * hold + 8.0 * blast_kick), (-8.0 * hold)))
    r_larm = add_t3(BASE_R_LARM, ((-12.0 * hold), 0.0, 0.0))
    r_hook = ((14.0 * blast_kick + 3.0 * tremor), (10.0 * blast_kick), 0.0)

    apply_arms_and_weapons(
        arm_obj, sk, solved,
        r_clav=r_clav, r_uarm=r_uarm, r_larm=r_larm, r_hand=BASE_R_HAND, r_hook_sway=r_hook,
        l_clav=l_clav, l_uarm=l_uarm, l_larm=l_larm, l_hand=BASE_L_HAND,
        l_jaw_open_deg=jaw_deg,
    )

    brace = hold
    ank_l = sk.ankle_l_rest + Vector(( 10.0 * brace, -18.0 * brace, 0.0))
    ank_r = sk.ankle_r_rest + Vector((-12.0 * brace,  18.0 * brace, 0.0))
    solve_leg_ik_pair(arm_obj, sk, solved, pelvis_dp, ank_r, ank_l)


# ---------------------------------------------------------------------------
# Bake, Ground-Audit, Export FBX & Render 7x4 Visual QA Contact Sheet
# ---------------------------------------------------------------------------
def bake_and_export_clip(
    arm_obj: bpy.types.Object,
    mesh_obj: bpy.types.Object,
    sk: SkeletonCache,
    clip_name: str,
    num_frames: int,
    pose_fn,
    is_loop: bool,
) -> dict:
    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = num_frames

    if not arm_obj.animation_data:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm_obj.animation_data.action = act

    dur = num_frames / float(FPS)
    min_z_all = 1e9
    max_z_all = -1e9
    last_frame_min_z = 0.0
    last_frame_max_z = 0.0

    # Add automatic floor-clamp for Death clip so ZERO vertices ever sink below Z = -2.0 cm!
    for f in range(num_frames + 1):
        scene.frame_set(f)
        if is_loop:
            u = (f % num_frames) / float(num_frames)
            pose_fn(arm_obj, sk, u)
        else:
            t = f / float(FPS)
            pose_fn(arm_obj, sk, t, dur)

        if clip_name == "A_Juggernaut_Death" and f >= int(0.42 * num_frames):
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            ev = mesh_obj.evaluated_get(dg)
            me = ev.to_mesh()
            cur_min_z = min(v.co.z for v in me.vertices)
            ev.to_mesh_clear()
            if cur_min_z < 0.0:
                lift_w = Vector((0.0, 0.0, -cur_min_z))
                pb_p = arm_obj.pose.bones["pelvis"]
                pb_p.location = pb_p.location + (sk.rot["pelvis"].transposed() @ lift_w)

        # Log exact weapon strike coordinates on HookSweep & CrusherSlam active frames!
        if clip_name == "A_Juggernaut_HookSweep" and f in (35, 39, 43, 47):
            bpy.context.view_layer.update()
            p_hk = arm_obj.pose.bones["hook_socket_r"].head
            print(f"  [HOOK-ARC] f={f:2d} (t={f/FPS:.2f}s) hook_socket_r=({p_hk.x:6.1f}, {p_hk.y:6.1f}, {p_hk.z:6.1f}) cm", flush=True)
        if clip_name == "A_Juggernaut_CrusherSlam" and f in (32, 42, 44, 46):
            bpy.context.view_layer.update()
            p_cr = arm_obj.pose.bones["crusher_socket_l"].head
            print(f"  [SLAM-POS] f={f:2d} (t={f/FPS:.2f}s) crusher_socket_l=({p_cr.x:6.1f}, {p_cr.y:6.1f}, {p_cr.z:6.1f}) cm", flush=True)
        if clip_name == "A_Juggernaut_Death" and f in (40, 42, 65, 108):
            bpy.context.view_layer.update()
            p_pl = arm_obj.pose.bones["pelvis"].head
            print(f"  [DEATH-Z]  f={f:3d} (t={f/FPS:.2f}s) pelvis=({p_pl.x:6.1f}, {p_pl.y:6.1f}, {p_pl.z:6.1f}) cm", flush=True)
        if clip_name == "A_Juggernaut_FurnaceErupt" and f in (25, 43, 54, 65):
            bpy.context.view_layer.update()
            p_wc = arm_obj.pose.bones["winch_core"].head
            p_hk = arm_obj.pose.bones["hook_socket_r"].head
            p_cr = arm_obj.pose.bones["crusher_socket_l"].head
            print(f"  [ERUPT]    f={f:3d} (t={f/FPS:.2f}s) core=({p_wc.x:5.1f},{p_wc.y:5.1f},{p_wc.z:5.1f}) R_armX={p_hk.x:6.1f} L_armX={p_cr.x:6.1f}", flush=True)
        if clip_name == "A_Juggernaut_FireballCast" and f in (14, 60, 102, 108):
            bpy.context.view_layer.update()
            p_cr = arm_obj.pose.bones["crusher_socket_l"].head
            print(f"  [FIREBALL] f={f:3d} (t={f/FPS:.2f}s) crusher_socket_l=({p_cr.x:6.1f}, {p_cr.y:6.1f}, {p_cr.z:6.1f}) cm", flush=True)

        for pb in arm_obj.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("root", "pelvis"):
                pb.keyframe_insert(data_path="location", frame=f)

        # Sample mesh Z bounds on 8 evenly-spaced frames + final frame for strict grounding audit
        if f == 0 or f == num_frames or (f % max(1, num_frames // 8) == 0):
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            ev = mesh_obj.evaluated_get(dg)
            me = ev.to_mesh()
            zs = [v.co.z for v in me.vertices]
            f_min = min(zs)
            f_max = max(zs)
            ev.to_mesh_clear()
            min_z_all = min(min_z_all, f_min)
            max_z_all = max(max_z_all, f_max)
            if f == num_frames:
                last_frame_min_z = f_min
                last_frame_max_z = f_max

    # Export clean 60fps animation-only FBX!
    ANIM_EXP_DIR.mkdir(parents=True, exist_ok=True)
    out_fbx = ANIM_EXP_DIR / f"{clip_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        add_leaf_bones=False,
        armature_nodetype="NULL",
    )
    return {
        "name": clip_name,
        "frames": num_frames,
        "duration_sec": round(dur, 4),
        "loop": is_loop,
        "min_z_cm": round(min_z_all, 2),
        "max_z_cm": round(max_z_all, 2),
        "end_min_z_cm": round(last_frame_min_z, 2),
        "end_max_z_cm": round(last_frame_max_z, 2),
        "fbx": str(out_fbx),
        "action": act.name,
    }


def render_contact_sheet(arm_obj: bpy.types.Object, clips_meta: list[dict]) -> Path:
    """Renders 7 rows x 4 key-phase frames = 28 panels onto one clean QA contact sheet!"""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = REVIEW_DIR / "AnimFramesTmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    pw, ph = 256, 256
    scene.render.resolution_x = pw
    scene.render.resolution_y = ph
    scene.eevee.taa_render_samples = 8
    scene.world = bpy.data.worlds.new("AnimQAWorld")
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.09, 0.10, 0.13, 1.0)
        bg.inputs[1].default_value = 1.1

    # Add ground plane at exact Z=0.00 cm so any foot hover or floor sink is 100% obvious!
    bpy.ops.mesh.primitive_plane_add(size=1200.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("QAFloorMat")
    fmat.use_nodes = True
    bsdf = next((n for n in fmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs[0].default_value = (0.16, 0.17, 0.19, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    floor.data.materials.append(fmat)

    def add_sun(name, rot_deg, energy):
        ld = bpy.data.lights.new(name, type="SUN")
        ld.energy = energy
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)

    add_sun("AQA_Key",  (48, 0,  32), 3.2)
    add_sun("AQA_Fill", (65, 0, -52), 1.5)
    add_sun("AQA_Rim",  (52, 0, 180), 2.1)

    cam_d = bpy.data.cameras.new("AQACam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 470.0
    cam_d.clip_start = 1.0
    cam_d.clip_end = 5000.0
    cam_o = bpy.data.objects.new("AQACam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    # 3/4 Front-Right angle shows depth, foot grounding, crane hook arc, AND crusher slam clearly!
    cam_pos = Vector((-380.0, -680.0, 235.0))
    target  = Vector((0.0, -15.0, 165.0))
    cam_o.location = cam_pos
    cam_o.rotation_euler = (target - cam_pos).normalized().to_track_quat("-Z", "Y").to_euler()

    # Sample key dramatic moments per clip
    sample_fracs = {
        "A_Juggernaut_Idle":        [0.00, 0.25, 0.50, 0.75],
        "A_Juggernaut_Move":        [0.00, 0.25, 0.50, 0.75],
        "A_Juggernaut_HookSweep":   [0.05, 0.34, 0.44, 0.65],  # Start, Peak Windup, Mid Explosive Cleave, Follow-Through!
        "A_Juggernaut_CrusherSlam": [0.05, 0.34, 0.47, 0.72],  # Start, Apex Open Jaws, Slam Impact, Pull-Up!
        "A_Juggernaut_Hit":          [0.00, 0.22, 0.50, 0.90],
        "A_Juggernaut_Stagger":      [0.00, 0.25, 0.50, 0.75],
        "A_Juggernaut_Death":        [0.10, 0.45, 0.75, 1.00],  # Blowout, Kneel, Crash, Final Grounded Rest!
        "A_Juggernaut_FurnaceErupt": [0.10, 0.31, 0.47, 0.80],  # Open Arms, Pulse 1, Pulse 3, Close!
        "A_Juggernaut_FireballCast": [0.10, 0.45, 0.74, 0.82],  # Aim Raise, Mid Charge, Blast Moment, Recoil!
    }

    rows = len(clips_meta)
    cols = 4
    grid = np.zeros((rows * ph, cols * pw, 4), dtype=np.float32)

    for r_idx, cm in enumerate(clips_meta):
        cname = cm["name"]
        arm_obj.animation_data.action = bpy.data.actions[cm["action"]]
        fracs = sample_fracs.get(cname, [0.0, 0.33, 0.66, 1.0])
        for c_idx, frac in enumerate(fracs):
            f = int(round(frac * cm["frames"]))
            scene.frame_set(f)
            bpy.context.view_layer.update()
            fp = tmp_dir / f"{r_idx:02d}_{cname}_c{c_idx}.png"
            scene.render.filepath = str(fp)
            bpy.ops.render.render(write_still=True)

            img = bpy.data.images.load(str(fp))
            arr = np.empty(pw * ph * 4, dtype=np.float32)
            img.pixels.foreach_get(arr)
            arr = arr.reshape((ph, pw, 4))
            bpy.data.images.remove(img)
            # Blender image origin is bottom-left; place Row 0 at TOP of sheet!
            y0 = (rows - 1 - r_idx) * ph
            x0 = c_idx * pw
            grid[y0:y0 + ph, x0:x0 + pw, :] = arr

    sheet_path = REVIEW_DIR / "Juggernaut_Anims_9States_Sheet.png"
    out_img = bpy.data.images.new("JuggernautAnimsSheet", width=cols * pw, height=rows * ph, alpha=False)
    out_img.pixels.foreach_set(grid.ravel())
    out_img.filepath_raw = str(sheet_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    return sheet_path


def main() -> None:
    t0 = time.time()
    print("=== START author_juggernaut_anims.py ===", flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_CM))

    arm_obj  = bpy.data.objects["SK_GantryWinchJuggernaut_Armature"]
    mesh_obj = bpy.data.objects["SK_GantryWinchJuggernaut"]
    arm_obj.data.pose_position = "POSE"
    sk = SkeletonCache(arm_obj)

    specs = [
        ("A_Juggernaut_Idle",         144, pose_idle,          True),
        ("A_Juggernaut_Move",          80, pose_move,          True),
        ("A_Juggernaut_HookSweep",     96, pose_hook_sweep,    False),
        ("A_Juggernaut_CrusherSlam",   92, pose_crusher_slam,  False),
        ("A_Juggernaut_Hit",           30, pose_hit,           False),
        ("A_Juggernaut_Stagger",       96, pose_stagger,       True),
        ("A_Juggernaut_Death",        108, pose_death,         False),
        ("A_Juggernaut_FurnaceErupt", 138, pose_furnace_erupt, False),
        ("A_Juggernaut_FireballCast", 138, pose_fireball_cast, False),
    ]

    clips_meta = []
    for cname, nframes, fn, is_loop in specs:
        res = bake_and_export_clip(arm_obj, mesh_obj, sk, cname, nframes, fn, is_loop)
        clips_meta.append(res)
        print(f"[ANIM-EXPORT] {cname:26s} {nframes:3d}f ({res['duration_sec']:.3f}s) Z=[{res['min_z_cm']:.1f}..{res['max_z_cm']:.1f}] endZ=[{res['end_min_z_cm']:.1f}..{res['end_max_z_cm']:.1f}]", flush=True)

    # Save animated master blend for future tweaks!
    anim_blend = MON_SRC / "BlenderMaster" / "SK_GantryWinchJuggernaut_CM_Animated.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(anim_blend))

    sheet_path = render_contact_sheet(arm_obj, clips_meta)

    receipt = {
        "fps": FPS,
        "move_stride_cm": STRIDE_CYCLE_CM,
        "move_speed_cm_s": round(STRIDE_CYCLE_CM / (80.0 / FPS), 2),
        "animated_blend": str(anim_blend),
        "qa_contact_sheet": str(sheet_path),
        "elapsed_sec": round(time.time() - t0, 2),
        "clips": clips_meta,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ANIMS_RECEIPT=" + json.dumps(receipt, ensure_ascii=False), flush=True)
    print(f"=== DONE author_juggernaut_anims.py in {receipt['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
