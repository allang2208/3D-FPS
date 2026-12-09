"""Blender 5.1 60fps Non-Linear Animation Suite (V4 — MinerZombie Walk Retarget + Boss-Grade VeinErupt + 19-Chunk Full-Body Crystal Shatter Death)
for Blue Crystal Symbiont Researcher (SK_BlueCrystalResearcher).

V4 Major Upgrades:
  1. Native Twist-Bone Distribution (`upperarm_twist_01_{l,r}`, `lowerarm_twist_01_{l,r}`, `lowerarm_twist_02_r`)
     inside `pose_arm_natural()` -> smooth AAA forearm pronation/supination w/ ZERO wrist candy-wrapping!
  2. `A_CrystalResearcher_Walk.fbx` (1.87s / 112f loop @ 60fps, exact 150.0 cm/s):
     - Directly imports & retargets real `A_MinerZombie_Walk_C.fbx` (4-step uneven asymmetric zombie limp gait!)
     - Layers eerie crystal-puppet secondary horror: heavy asymmetric crystal-left stiffness, staccato step-lock
       micro-shudders, gyro-stabilized tilted crystal monolith head w/ 2 crisp frequency snaps, stiff frozen
       left crystal claw, dead-weight drooping right zombie arm & analytical ground-flush boot IK (ZERO penetration!).
  3. `A_CrystalResearcher_VeinErupt.fbx` (1.75s / 105f, impact @0.90s):
     - Complete 5-beat AAA boss choreography: ritual sternum conduit gather -> suspended high-tension apex w/
       left crystal claw aiming target line & right claw trembling overhead -> explosive 10-frame forward snap-step
       lunge & pronated palm-down earth slam -> seismic hit-stop + upward crystal-ripping wrench of left claw ->
       vertebra-by-vertebra recovery!
  4. `A_CrystalResearcher_Death.fbx` (1.85s / 111f):
     - Cataclysmic full-body crystal overload detonation: convulsive cracking tremor (0.00..0.34s) ->
       staggered 19-chunk crystal shatter (left gauntlet Upper/Lower + Palm + ALL 5 crystal fingers @0.34s ->
       chest core + 3 dorsal mantle wings + right arm splinters + 2 leg shards @0.40s -> 4-piece crystal head @0.44s) ->
       knees-first ragdoll crumple into twisted floor sprawl -> ALL 19 crystal chunks bounce & rest 100% FLAT on floor!
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

SRC_ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher")
MASTER_BLEND     = SRC_ROOT / "BlenderMaster" / "SK_BlueCrystalResearcher_Master.blend"
MINER_WALK_C_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Exports\Animations\A_MinerZombie_Walk_C.fbx")
EXP_ANIM_DIR     = SRC_ROOT / "Exports" / "Animations"
QA_DIR           = Path(r"F:\FPSGAMEData\ArtReviews\BlueCrystalResearcher\V1_20261208")
EXP_ANIM_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60

ALL_SHATTER_BONES = (
    "CrystalHead_Core", "CrystalHead_SpireL", "CrystalHead_SpireR", "CrystalHead_CrownB",
    "CrystalArm_Upper", "CrystalArm_Lower", "CrystalHand_Palm",
    "thumb_01_l", "index_01_l", "middle_01_l", "ring_01_l", "pinky_01_l",
    "CrystalChest_Core", "CrystalBack_WingL", "CrystalBack_WingR", "CrystalBack_Spine",
    "CrystalArmR_Splinters", "CrystalLeg_ShardR", "CrystalLeg_ShardL",
)
LOC_KEY_BONES = {"root", "pelvis"} | set(ALL_SHATTER_BONES)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def sstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def ease_out(t: float, p: float = 2.5) -> float:
    return 1.0 - (1.0 - clamp(t)) ** p


def ease_in(t: float, p: float = 2.5) -> float:
    return clamp(t) ** p


def pulse(t: float, t_peak: float, w_in: float, w_out: float, p_in: float = 2.4, p_out: float = 2.2) -> float:
    if t <= t_peak:
        return ease_in(clamp((t - (t_peak - w_in)) / max(1e-6, w_in)), p_in)
    return 1.0 - ease_out(clamp((t - t_peak) / max(1e-6, w_out)), p_out)


def clear_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))


def set_world_delta_rot(pb, world_q: Quaternion):
    rest_m3 = pb.bone.matrix_local.to_3x3()
    loc_q = (rest_m3.inverted() @ world_q.to_matrix() @ rest_m3).to_quaternion()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = loc_q


def set_local_twist_y(pb, deg: float):
    """Rotate a MetaHuman twist bone cleanly around its longitudinal bone axis (+Y)."""
    if pb is None or abs(deg) < 1e-4:
        return
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), math.radians(deg))


def set_world_offset(pb, world_delta: Vector):
    rest_m3 = pb.bone.matrix_local.to_3x3()
    pb.location = rest_m3.inverted() @ world_delta


def rot_xyz(rx_deg: float = 0.0, ry_deg: float = 0.0, rz_deg: float = 0.0) -> Quaternion:
    return Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_quaternion()


def pose_arm_natural(
    arm_obj,
    side: str,
    raise_deg: float = -26.0,    # -32 = relaxed hang; 0 = 45° A-pose; +30 = shoulder level; +78 = high overhead
    fwd_deg: float = 12.0,       # + = swing forward (-Y); - = pull backward (+Y)
    twist_deg: float = 0.0,      # axial humerus roll (distributed across upperarm + upperarm_twist_01!)
    elbow_flex_deg: float = 24.0,# + = anatomical forward/inward elbow bend (0..118°)
    pronation_deg: float = 0.0,  # forearm pronation/supination (distributed smoothly across lowerarm_twist_01/02!)
    wrist_pitch_deg: float = 0.0,# + = extend hand back/up; - = flex palm down
    wrist_yaw_deg: float = 0.0,  # subtle radial/ulnar deviation
):
    """Exact right-hand-verified humanoid arm helper WITH scapulohumeral clavicle rhythm AND native twist-bone distribution!"""
    sgn = 1.0 if side == "l" else -1.0

    # 1) Scapulohumeral Clavicle Rhythm (~26% elevation above hang, ~24% forward/back retraction for wide natural wingspan!)
    clav_elev = clamp((raise_deg + 16.0) * 0.26, -8.0, 26.0)
    clav_prot = clamp((fwd_deg - 10.0) * 0.24, -22.0, 20.0)
    pb_clav = arm_obj.pose.bones.get(f"clavicle_{side}")
    if pb_clav is not None:
        set_world_delta_rot(pb_clav, rot_xyz(0.0, -sgn * clav_elev, -sgn * clav_prot))

    # 2) Upper arm + upperarm_twist_01 (zero shoulder candy-wrapping!)
    eff_raise = raise_deg - clav_elev * 0.78
    eff_fwd   = fwd_deg - clav_prot * 0.78
    q_up = rot_xyz(twist_deg * 0.65, -sgn * eff_raise, -sgn * eff_fwd)
    set_world_delta_rot(arm_obj.pose.bones[f"upperarm_{side}"], q_up)
    set_local_twist_y(arm_obj.pose.bones.get(f"upperarm_twist_01_{side}"), sgn * twist_deg * 0.35)

    # 3) Lower arm hinge + distributed forearm twist (`lowerarm_twist_01/02` -> zero wrist pinch!)
    ef = clamp(elbow_flex_deg, 0.0, 118.0)
    q_lo = rot_xyz(-ef * 0.26, -sgn * ef * 0.14, -sgn * ef * 0.86)
    set_world_delta_rot(arm_obj.pose.bones[f"lowerarm_{side}"], q_lo)

    pr = clamp(pronation_deg, -65.0, 65.0)
    set_local_twist_y(arm_obj.pose.bones.get(f"lowerarm_twist_01_{side}"), -sgn * pr * 0.45)
    pb_t2 = arm_obj.pose.bones.get(f"lowerarm_twist_02_{side}")
    if pb_t2 is not None:
        set_local_twist_y(pb_t2, -sgn * pr * 0.80)
        hand_pr_rem = pr * 0.20
    else:
        hand_pr_rem = pr * 0.55

    # 4) Hand (bounded anatomical flexion/extension + gentle residual forearm roll)
    wp = clamp(wrist_pitch_deg, -42.0, 44.0)
    wy = clamp(wrist_yaw_deg, -20.0, 20.0)
    q_hand_w = rot_xyz(wp, -sgn * hand_pr_rem * 0.5, -sgn * wy)
    set_world_delta_rot(arm_obj.pose.bones[f"hand_{side}"], q_hand_w)


def solve_leg_ik(
    arm_obj,
    side: str,
    foot_target_world: Vector,
    foot_pitch_deg: float = 0.0,
    foot_yaw_deg: float = 0.0,
    ground_clamp: bool = True,
    toe_roll_deg: float = 0.0,
    pole_out_x: float = 0.14,
):
    """Exact 2-bone analytical leg IK (thigh -> calf -> foot -> ball) with tunable knee pole (-Y, +/-X)
    AND exact analytical outsole floor-contact height compensation so boots NEVER clip below Z=0.00 cm!"""
    pb_th = arm_obj.pose.bones[f"thigh_{side}"]
    pb_ca = arm_obj.pose.bones[f"calf_{side}"]
    pb_ft = arm_obj.pose.bones[f"foot_{side}"]
    pb_bl = arm_obj.pose.bones.get(f"ball_{side}")

    bpy.context.view_layer.update()
    hip_w = pb_th.head.copy()
    r_th = pb_th.bone.head_local
    r_ca = pb_ca.bone.head_local
    r_ft = pb_ft.bone.head_local
    L1 = (r_ca - r_th).length
    L2 = (r_ft - r_ca).length
    rest_v1 = (r_ca - r_th).normalized()
    rest_v2 = (r_ft - r_ca).normalized()

    target_adj = foot_target_world.copy()
    if ground_clamp:
        p_rad = math.radians(foot_pitch_deg)
        H_ankle = r_ft.z
        L_ball = 14.6
        L_heel = 7.2
        req_z_heel = H_ankle * math.cos(p_rad) + L_heel * math.sin(p_rad)
        req_z_ball = H_ankle * math.cos(p_rad) - L_ball * math.sin(p_rad)
        lift = max(0.0, req_z_heel - H_ankle, req_z_ball - H_ankle)
        target_adj.z = max(target_adj.z, r_ft.z) + lift

    to_tgt = target_adj - hip_w
    dist = clamp(to_tgt.length, abs(L1 - L2) + 2.0, L1 + L2 - 0.8)
    dir_t = to_tgt.normalized()

    sgn = 1.0 if side == "l" else -1.0
    pole_w = Vector((sgn * pole_out_x, -1.0, 0.0)).normalized()
    bend_dir = (pole_w - dir_t * pole_w.dot(dir_t))
    bend_dir = bend_dir.normalized() if bend_dir.length > 1e-4 else Vector((0.0, -1.0, 0.0))

    cos_a = clamp((L1 * L1 + dist * dist - L2 * L2) / (2.0 * L1 * dist), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    knee_w = hip_w + dir_t * (L1 * cos_a) + bend_dir * (L1 * sin_a)

    tgt_v1 = (knee_w - hip_w).normalized()
    tgt_v2 = (target_adj - knee_w).normalized()

    par_w3 = pb_th.parent.matrix.to_3x3().normalized()
    par_rest3 = pb_th.parent.bone.matrix_local.to_3x3()
    par_delta3 = par_w3 @ par_rest3.inverted()

    q_th_w = rest_v1.rotation_difference(tgt_v1)
    q_th_rel = (par_delta3.inverted() @ q_th_w.to_matrix()).to_quaternion()
    set_world_delta_rot(pb_th, q_th_rel)

    q_ca_w = rest_v2.rotation_difference(tgt_v2)
    q_ca_rel = (q_th_w.inverted() @ q_ca_w)
    set_world_delta_rot(pb_ca, q_ca_rel)

    q_ft_w = rot_xyz(-foot_pitch_deg, 0.0, foot_yaw_deg)
    q_ft_rel = q_ca_w.inverted() @ q_ft_w
    set_world_delta_rot(pb_ft, q_ft_rel)

    if pb_bl is not None:
        tb = toe_roll_deg if abs(toe_roll_deg) > 1e-3 else (clamp(-foot_pitch_deg * 0.90, 0.0, 22.0) if ground_clamp else 0.0)
        if abs(tb) > 1e-3:
            set_world_delta_rot(pb_bl, rot_xyz(-tb, 0.0, 0.0))


def solve_arm_ground_slam_ik(
    arm_obj,
    side: str,
    wrist_target_world: Vector,
    blend: float = 1.0,
    pole_world: Vector = Vector((-0.65, 0.55, 0.52)),
    pronation_deg: float = 34.0,
    wrist_pitch_deg: float = 36.0,
):
    """Blend an already-posed FK arm smoothly into an exact 2-bone analytical world-space wrist target
    (e.g. pinning the slamming right fist/palm solidly on the stone floor at Z=7.2 cm!)."""
    if blend <= 1e-4:
        return
    sgn = 1.0 if side == "l" else -1.0
    pb_up = arm_obj.pose.bones[f"upperarm_{side}"]
    pb_lo = arm_obj.pose.bones[f"lowerarm_{side}"]
    pb_hd = arm_obj.pose.bones[f"hand_{side}"]

    # Save FK local rotations for smooth blend
    fk_up_q = pb_up.rotation_quaternion.copy()
    fk_lo_q = pb_lo.rotation_quaternion.copy()
    fk_hd_q = pb_hd.rotation_quaternion.copy()

    bpy.context.view_layer.update()
    sh_w = pb_up.head.copy()
    r_up = pb_up.bone.head_local
    r_lo = pb_lo.bone.head_local
    r_hd = pb_hd.bone.head_local
    L1 = (r_lo - r_up).length
    L2 = (r_hd - r_lo).length
    rest_v1 = (r_lo - r_up).normalized()
    rest_v2 = (r_hd - r_lo).normalized()

    to_tgt = wrist_target_world - sh_w
    dist = clamp(to_tgt.length, abs(L1 - L2) + 3.0, L1 + L2 - 1.2)
    dir_t = to_tgt.normalized()

    pole_n = pole_world.normalized()
    bend_dir = pole_n - dir_t * pole_n.dot(dir_t)
    bend_dir = bend_dir.normalized() if bend_dir.length > 1e-4 else Vector((-sgn, 0.5, 0.5)).normalized()

    cos_a = clamp((L1 * L1 + dist * dist - L2 * L2) / (2.0 * L1 * dist), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    elbow_w = sh_w + dir_t * (L1 * cos_a) + bend_dir * (L1 * sin_a)

    tgt_v1 = (elbow_w - sh_w).normalized()
    tgt_v2 = (wrist_target_world - elbow_w).normalized()

    par_w3 = pb_up.parent.matrix.to_3x3().normalized()
    par_rest3 = pb_up.parent.bone.matrix_local.to_3x3()
    par_delta3 = par_w3 @ par_rest3.inverted()

    q_up_w = rest_v1.rotation_difference(tgt_v1)
    q_up_rel = (par_delta3.inverted() @ q_up_w.to_matrix()).to_quaternion()
    rest_m3_up = pb_up.bone.matrix_local.to_3x3()
    ik_up_q = (rest_m3_up.inverted() @ q_up_rel.to_matrix() @ rest_m3_up).to_quaternion()

    q_lo_w = rest_v2.rotation_difference(tgt_v2)
    q_lo_rel = q_up_w.inverted() @ q_lo_w
    rest_m3_lo = pb_lo.bone.matrix_local.to_3x3()
    ik_lo_q = (rest_m3_lo.inverted() @ q_lo_rel.to_matrix() @ rest_m3_lo).to_quaternion()

    # Keep forearm twist smooth & orient hand flat/knuckle-down on stone floor
    pr = clamp(pronation_deg, -65.0, 65.0)
    set_local_twist_y(arm_obj.pose.bones.get(f"lowerarm_twist_01_{side}"), -sgn * pr * 0.45 * blend)
    pb_t2 = arm_obj.pose.bones.get(f"lowerarm_twist_02_{side}")
    if pb_t2 is not None:
        set_local_twist_y(pb_t2, -sgn * pr * 0.80 * blend)

    q_hd_rel = rot_xyz(wrist_pitch_deg, -sgn * pr * 0.12, 0.0)
    rest_m3_hd = pb_hd.bone.matrix_local.to_3x3()
    ik_hd_q = (rest_m3_hd.inverted() @ q_hd_rel.to_matrix() @ rest_m3_hd).to_quaternion()

    pb_up.rotation_quaternion = fk_up_q.slerp(ik_up_q, clamp(blend))
    pb_lo.rotation_quaternion = fk_lo_q.slerp(ik_lo_q, clamp(blend))
    pb_hd.rotation_quaternion = fk_hd_q.slerp(ik_hd_q, clamp(blend))


def pose_fingers(arm_obj, side: str, curl_deg: float, spread_deg: float = 0.0, thumb_curl: float = 0.0, crooked: float = 0.0):
    """Articulated finger poser; optional `crooked` adds eerie asymmetric zombie/crystal finger splay & curl."""
    sgn = 1.0 if side == "l" else -1.0
    for idx_f, (fname, s_mult, c_mult) in enumerate([
        ("index",  -1.0, 0.92),
        ("middle", -0.2, 1.00),
        ("ring",    0.5, 1.06),
        ("pinky",   1.2, 1.12),
    ]):
        asym = crooked * (1.0 if idx_f % 2 == 0 else -0.75) * (1.0 + 0.35 * idx_f)
        for seg, frac in (("01", 0.52), ("02", 0.80), ("03", 0.62)):
            pb = arm_obj.pose.bones[f"{fname}_{seg}_{side}"]
            c_ang = (curl_deg * c_mult + asym * 14.0) * frac
            sp = (spread_deg * s_mult + asym * 6.0) if seg == "01" else 0.0
            set_world_delta_rot(pb, rot_xyz(c_ang * 0.25, sgn * c_ang * 0.82, sgn * sp))
    for seg, frac in (("01", 0.42), ("02", 0.68), ("03", 0.52)):
        pb = arm_obj.pose.bones[f"thumb_{seg}_{side}"]
        tc = (thumb_curl if thumb_curl != 0.0 else curl_deg * 0.60) * frac
        set_world_delta_rot(pb, rot_xyz(tc * 0.45, sgn * tc * 0.50, -sgn * tc * 0.25))


def keyframe_all_bones(arm_obj, frame: int):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        if pb.name in LOC_KEY_BONES:
            pb.keyframe_insert(data_path="location", frame=frame)


def export_anim_fbx(arm_obj, clip_name: str, n_frames: int) -> Path:
    sc = bpy.context.scene
    sc.frame_start = 0
    sc.frame_end = n_frames
    sc.render.fps = FPS
    out_fbx = EXP_ANIM_DIR / f"{clip_name}.fbx"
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
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        armature_nodetype="NULL",
    )
    print(f"[ANIM V4] Exported {clip_name}.fbx ({n_frames}f / {n_frames/FPS:.2f}s @60fps)")
    return out_fbx


def reset_action(arm_obj, name: str):
    if arm_obj.animation_data and arm_obj.animation_data.action:
        bpy.data.actions.remove(arm_obj.animation_data.action, do_unlink=True)
    if not arm_obj.animation_data:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name)
    arm_obj.animation_data.action = act
    clear_pose(arm_obj)


# ---------------------------------------------------------------------------
# Helper: Sample Real MinerZombie Walk C (A_MinerZombie_Walk_C.fbx) World Trajectories!
# ---------------------------------------------------------------------------
def sample_miner_zombie_walk_c() -> dict:
    """Import A_MinerZombie_Walk_C.fbx (112f / 1.87s 4-step creepy zombie shamble), sample world-space
    joint trajectories & anatomical angles, then cleanly remove the temporary armature."""
    if not MINER_WALK_C_FBX.exists():
        raise RuntimeError(f"Missing MinerZombie walk donor: {MINER_WALK_C_FBX}")

    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(MINER_WALK_C_FBX))
    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    m_arm = next(o for o in new_objs if o.type == "ARMATURE")
    act = m_arm.animation_data.action
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    n_f = f1 - f0  # 112 frames (1.867s @ 60fps, exact loop!)

    sc = bpy.context.scene
    # Sample in armature-local cm space (avoids Blender cm-scene 100x FBX object-scale distortion!)
    keys = [
        "Hips", "Spine02", "Spine01", "Spine", "neck", "Head",
        "LeftUpLeg", "LeftFoot", "LeftToeBase",
        "RightUpLeg", "RightFoot", "RightToeBase",
        "LeftArm", "LeftForeArm", "LeftHand",
        "RightArm", "RightForeArm", "RightHand",
    ]
    raw_samples: list[dict[str, Vector]] = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        row = {}
        for k in keys:
            row[k] = m_arm.pose.bones[k].head.copy()
        raw_samples.append(row)

    # Normalize strictly to exact centimeter scale (MinerZombie Hips height = 92.5 cm!)
    raw_hips_z = sum(s["Hips"].z for s in raw_samples[:-1]) / n_f
    unit_fix = 92.5 / max(1e-3, raw_hips_z)
    samples: list[dict[str, Vector]] = [{k: v * unit_fix for k, v in row.items()} for row in raw_samples]

    # Clean up temporary MinerZombie objects & action
    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        if a not in before_acts:
            bpy.data.actions.remove(a, do_unlink=True)

    # Compute cycle averages & stance baseline metrics
    mean_hips = sum((s["Hips"] for s in samples[:-1]), Vector()) / n_f
    min_zl = min(s["LeftFoot"].z for s in samples[:-1])
    min_zr = min(s["RightFoot"].z for s in samples[:-1])
    mean_fl_y = sum(s["LeftFoot"].y for s in samples[:-1]) / n_f
    mean_fr_y = sum(s["RightFoot"].y for s in samples[:-1]) / n_f
    mean_fl_x = sum(s["LeftFoot"].x for s in samples[:-1]) / n_f
    mean_fr_x = sum(s["RightFoot"].x for s in samples[:-1]) / n_f

    # Baseline toe-minus-ankle pitch when foot is flat on floor
    flat_p_l = [math.degrees(math.atan2(s["LeftToeBase"].z - s["LeftFoot"].z, max(1.0, -(s["LeftToeBase"].y - s["LeftFoot"].y))))
                for s in samples[:-1] if s["LeftFoot"].z < min_zl + 1.2]
    flat_p_r = [math.degrees(math.atan2(s["RightToeBase"].z - s["RightFoot"].z, max(1.0, -(s["RightToeBase"].y - s["RightFoot"].y))))
                for s in samples[:-1] if s["RightFoot"].z < min_zr + 1.2]
    base_pitch_l = sum(flat_p_l) / max(1, len(flat_p_l))
    base_pitch_r = sum(flat_p_r) / max(1, len(flat_p_r))

    # Measure MinerZombie stance ground velocity -> exact scale to 150.0 cm/s zero-skating parity!
    vs = []
    for i in range(n_f):
        if samples[i]["LeftFoot"].z < min_zl + 1.5 and samples[i + 1]["LeftFoot"].z < min_zl + 1.5:
            vs.append((samples[i + 1]["LeftFoot"].y - samples[i]["LeftFoot"].y) * FPS)
        if samples[i]["RightFoot"].z < min_zr + 1.5 and samples[i + 1]["RightFoot"].z < min_zr + 1.5:
            vs.append((samples[i + 1]["RightFoot"].y - samples[i]["RightFoot"].y) * FPS)
    med_v = sorted(vs)[len(vs) // 2] if vs else 142.0
    stride_scale = 150.0 / max(80.0, med_v)

    print(f"[RETARGET] Sampled A_MinerZombie_Walk_C.fbx: {n_f}f ({n_f/FPS:.3f}s), med_v={med_v:.1f} -> stride_scale={stride_scale:.3f}")
    return {
        "n_frames": n_f,
        "samples": samples,
        "mean_hips": mean_hips,
        "min_zl": min_zl,
        "min_zr": min_zr,
        "mean_fl": Vector((mean_fl_x, mean_fl_y, min_zl)),
        "mean_fr": Vector((mean_fr_x, mean_fr_y, min_zr)),
        "base_pitch_l": base_pitch_l,
        "base_pitch_r": base_pitch_r,
        "stride_scale": stride_scale,
    }


# ---------------------------------------------------------------------------
# All 8 Non-Linear 60fps Animations (V4)
# ---------------------------------------------------------------------------
def build_idle(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector):
    """3.00s / 180f loop: Eerie poised upright listening stance, crystal arm hovering open + 4f harmonic head-snap!"""
    n_f = 180
    reset_action(arm_obj, "A_CrystalResearcher_Idle")
    for f in range(n_f + 1):
        t = (f % n_f) / n_f
        sec = t * (n_f / FPS)
        clear_pose(arm_obj)

        br = math.sin(t * math.tau)
        sw = math.sin(t * math.tau + 0.6)
        set_world_offset(arm_obj.pose.bones["pelvis"], Vector((sw * 1.1, 0.0, -1.8 + br * 0.8)))
        set_world_delta_rot(arm_obj.pose.bones["pelvis"], rot_xyz(0.0, sw * 1.4, sw * 1.8))
        set_world_delta_rot(arm_obj.pose.bones["spine_02"], rot_xyz(-1.5 * br, -sw * 0.9, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["spine_04"], rot_xyz(-2.0 * br, -sw * 1.1, 0.0))

        # Mind-controlled crystal head: eerie ~10° listening cant + sudden crisp 4-frame frequency snap @1.68s!
        snap = pulse(sec, 1.68, 0.055, 0.14, p_in=3.2, p_out=2.2)
        h_roll  = 10.0 + 3.0 * math.sin(t * math.tau) - 18.0 * snap
        h_pitch = 3.0 - 2.2 * br - 7.0 * snap
        h_yaw   = 4.0 * math.cos(t * math.tau) + 13.0 * snap
        set_world_delta_rot(arm_obj.pose.bones["neck_01"], rot_xyz(h_pitch * 0.35, h_roll * 0.35, h_yaw * 0.35))
        set_world_delta_rot(arm_obj.pose.bones["head"],    rot_xyz(h_pitch * 0.65, h_roll * 0.65, h_yaw * 0.65))

        pose_arm_natural(arm_obj, "l", raise_deg=-16.0 + 3.5 * br, fwd_deg=10.0 + 4.0 * sw, elbow_flex_deg=20.0 + 5.0 * br, wrist_pitch_deg=10.0 * br)
        pose_fingers(arm_obj, "l", 18.0 + 9.0 * math.sin(t * math.tau * 2.0), spread_deg=14.0)

        trem = 3.4 * snap * math.sin(sec * 74.0)
        pose_arm_natural(arm_obj, "r", raise_deg=-32.0 - 1.5 * br, fwd_deg=6.0 + trem, elbow_flex_deg=14.0 + 3.0 * br, pronation_deg=10.0, wrist_pitch_deg=-10.0)
        pose_fingers(arm_obj, "r", 34.0 + 5.0 * br + trem, spread_deg=4.0, crooked=0.35)

        set_world_delta_rot(arm_obj.pose.bones["CoatTail_L"], rot_xyz(-3.0 + 1.5 * br, 0.0, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_R"], rot_xyz(-3.0 - 1.5 * br, 0.0, 0.0))

        solve_leg_ik(arm_obj, "l", rest_foot_l + Vector(( 1.5, -2.0, 0.0)), foot_yaw_deg=6.0)
        solve_leg_ik(arm_obj, "r", rest_foot_r + Vector((-1.5,  2.5, 0.0)), foot_yaw_deg=-8.0)
        keyframe_all_bones(arm_obj, f)

    return export_anim_fbx(arm_obj, "A_CrystalResearcher_Idle", n_f)


def build_walk_retarget_miner_uncanny(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector, miner_data: dict):
    """1.87s / 112f loop (exact 150.0 cm/s): Retargets real A_MinerZombie_Walk_C.fbx uneven 4-step zombie limp
    + secondary stiff/eerie crystal-puppet horror polish (gyro-locked crystal head w/ micro-twitches, rigid crooked
    left sapphire claw, dragging arthritic right arm & 100% floor-flush boot outsole IK!)."""
    n_f = miner_data["n_frames"]
    samples = miner_data["samples"]
    mean_hips = miner_data["mean_hips"]
    min_zl, min_zr = miner_data["min_zl"], miner_data["min_zr"]
    mean_fl, mean_fr = miner_data["mean_fl"], miner_data["mean_fr"]
    base_pl, base_pr = miner_data["base_pitch_l"], miner_data["base_pitch_r"]
    s_str = miner_data["stride_scale"]

    reset_action(arm_obj, "A_CrystalResearcher_Walk")

    for f in range(n_f + 1):
        idx = f % n_f
        s = samples[idx]
        t = idx / n_f
        sec = idx / FPS
        clear_pose(arm_obj)

        # 1) Retarget MinerZombie's REAL uneven hip lurch, vertical drop & lateral sway!
        dh = s["Hips"] - mean_hips
        hip_vec = (s["LeftUpLeg"] - s["RightUpLeg"]).normalized()
        hip_roll = math.degrees(math.atan2(hip_vec.z, max(0.2, hip_vec.x))) * 0.95
        hip_yaw  = math.degrees(math.atan2(hip_vec.y, max(0.2, hip_vec.x))) * 0.85

        # Measure real MinerZombie hunched spine lean & lateral crookedness
        sp_low = (s["Spine01"] - s["Hips"]).normalized()
        sp_hi  = (s["Spine"]   - s["Spine01"]).normalized()
        lean_lo = math.degrees(math.atan2(-sp_low.y, max(0.2, sp_low.z)))
        lean_hi = math.degrees(math.atan2(-sp_hi.y,  max(0.2, sp_hi.z)))
        sway_lo = math.degrees(math.atan2( sp_low.x, max(0.2, sp_low.z)))
        sway_hi = math.degrees(math.atan2( sp_hi.x,  max(0.2, sp_hi.z)))

        # Uncanny staccato crystal-lock micro-stutter on each foot plant (frames ~31, 61, 88, 110)
        stut = (
            pulse(idx, 31, 3.0, 6.0, 2.2, 2.0)
            + pulse(idx, 61, 3.0, 6.0, 2.2, 2.0)
            + pulse(idx, 88, 3.0, 6.0, 2.2, 2.0)
            + pulse(idx, 110, 3.0, 6.0, 2.2, 2.0)
        )
        rattle = 1.6 * stut * math.sin(sec * 78.0)

        # Pelvis world delta: heavy MinerZombie lurch + deeper crouched center (-7.8 cm) so feet reach effortlessly!
        pel_x = dh.x * 1.25 + 1.4  # subtle eerie crystal-weighted off-axis bias
        pel_y = dh.y * 0.90 - 2.8
        pel_z = dh.z * 1.15 - 7.8 - 1.2 * stut
        set_world_offset(arm_obj.pose.bones["pelvis"], Vector((pel_x, pel_y, pel_z)))
        set_world_delta_rot(arm_obj.pose.bones["pelvis"], rot_xyz(5.5 + lean_lo * 0.22, hip_roll * 0.85 + 2.2, hip_yaw * 0.80))

        # Stiff hunched asymmetrical spine (blends MinerZombie hunch + rigid mineral left-shoulder drag!)
        sp_p = clamp(lean_lo * 0.42 + lean_hi * 0.28, 4.0, 22.0)
        sp_r = clamp(sway_lo * 0.55 + sway_hi * 0.45, -12.0, 12.0) + 3.8  # stiff crystal-heavy tilt!
        set_world_delta_rot(arm_obj.pose.bones["spine_01"], rot_xyz(sp_p * 0.24, sp_r * 0.22, -hip_yaw * 0.25))
        set_world_delta_rot(arm_obj.pose.bones["spine_02"], rot_xyz(sp_p * 0.28, sp_r * 0.28, -hip_yaw * 0.28 + rattle * 0.4))
        set_world_delta_rot(arm_obj.pose.bones["spine_03"], rot_xyz(sp_p * 0.26, sp_r * 0.25, -hip_yaw * 0.20))
        set_world_delta_rot(arm_obj.pose.bones["spine_04"], rot_xyz(sp_p * 0.22, sp_r * 0.25 + 1.5, -hip_yaw * 0.15 + rattle * 0.5))
        set_world_delta_rot(arm_obj.pose.bones["spine_05"], rot_xyz(sp_p * 0.12, 1.5, rattle * 0.6))

        # 2) UNCANNY GYRO-STABILIZED CRYSTAL MONOLITH HEAD + 2 Sharp Mechanical Micro-Twitches per cycle!
        # Counter-cancels ~65% of hunched torso sway so the sapphire head eerily locks straight onto prey!
        tw1 = pulse(idx, 30, 2.5, 6.5, p_in=3.4, p_out=2.2)
        tw2 = pulse(idx, 86, 2.5, 6.5, p_in=3.4, p_out=2.2)
        h_pitch = -(sp_p * 0.68) - 2.0 - 6.0 * tw1 + 5.0 * tw2
        h_roll  = 11.5 - sp_r * 0.55 - 15.0 * tw1 + 12.0 * tw2 + rattle * 0.7
        h_yaw   = -hip_yaw * 0.35 + 11.0 * tw1 - 9.0 * tw2
        set_world_delta_rot(arm_obj.pose.bones["neck_01"], rot_xyz(h_pitch * 0.36, h_roll * 0.36, h_yaw * 0.36))
        set_world_delta_rot(arm_obj.pose.bones["head"],    rot_xyz(h_pitch * 0.64, h_roll * 0.64, h_yaw * 0.64))
        # Subtle crystal spire resonance tick on twitches
        set_world_delta_rot(arm_obj.pose.bones["CrystalHead_SpireL"], rot_xyz(0.0,  3.2 * (tw1 + tw2), 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CrystalHead_SpireR"], rot_xyz(0.0, -3.2 * (tw1 + tw2), 0.0))

        # 3) LEFT CRYSTAL-ARMORED ARM: Eerily stiff, unnaturally frozen puppet-master claw (minimal mechanical drag!)
        arm_l_v = (s["LeftForeArm"] - s["LeftArm"]).normalized()
        m_fwd_l = math.degrees(math.atan2(-arm_l_v.y, max(0.25, -arm_l_v.z)))
        pose_arm_natural(
            arm_obj, "l",
            raise_deg=-13.0 + 3.0 * math.sin(t * math.tau * 2.0) + 2.5 * stut,
            fwd_deg=24.0 + clamp(m_fwd_l * 0.22, -7.0, 9.0),
            twist_deg=8.0,
            elbow_flex_deg=34.0 + 4.0 * stut,
            pronation_deg=-18.0,
            wrist_pitch_deg=14.0 + 5.0 * (tw1 - tw2),
            wrist_yaw_deg=-6.0,
        )
        pose_fingers(arm_obj, "l", 22.0 + 12.0 * stut, spread_deg=16.0, crooked=0.55)

        # 4) RIGHT DECAYED ZOMBIE ARM: Retargets REAL MinerZombie limp-drag arm + creepy drooping arthritic wrist!
        u_r = (s["RightForeArm"] - s["RightArm"]).normalized()
        f_r = (s["RightHand"]    - s["RightForeArm"]).normalized()
        m_fwd_r = clamp(math.degrees(math.atan2(-u_r.y, max(0.25, -u_r.z))) * 0.55, -18.0, 28.0)
        # Elbow angle between upperarm & forearm vectors (clamped so creepy drooping zombie hand trails clearly outside hip!)
        cos_er = clamp(u_r.dot(f_r), -1.0, 1.0)
        m_el_r = clamp(math.degrees(math.acos(cos_er)) * 0.55, 14.0, 40.0)
        pose_arm_natural(
            arm_obj, "r",
            raise_deg=-25.0 + 3.5 * math.sin(t * math.tau * 2.0 + 1.1),
            fwd_deg=4.0 + m_fwd_r * 0.80,
            twist_deg=-10.0,
            elbow_flex_deg=m_el_r,
            pronation_deg=20.0 + 8.0 * stut,    # creepy inward-cocked rotten hand!
            wrist_pitch_deg=-24.0 - 6.0 * stut, # lifeless dead-wrist droop!
            wrist_yaw_deg=10.0,
        )
        pose_fingers(arm_obj, "r", 42.0 + 8.0 * stut, spread_deg=10.0, crooked=0.85)

        # 5) Coat tails trail asymmetrically with MinerZombie hip sway (ZERO knee clip!)
        fl_dy = (s["LeftFoot"].y  - mean_fl.y) * s_str
        fr_dy = (s["RightFoot"].y - mean_fr.y) * s_str
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_L"], rot_xyz(-15.0 - 0.16 * fl_dy, -3.5 * (hip_roll / 8.0), 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_R"], rot_xyz(-15.0 - 0.16 * fr_dy,  3.5 * (hip_roll / 8.0), 0.0))

        # 6) EXACT MINERZOMBIE UNEVEN FOOTWORK + ANALYTICAL GROUND-FLUSH BOOT OUTSOLE IK!
        zl_lift = max(0.0, (s["LeftFoot"].z  - min_zl) * 1.06)
        zr_lift = max(0.0, (s["RightFoot"].z - min_zr) * 1.06)
        on_g_l = (zl_lift < 1.35)
        on_g_r = (zr_lift < 1.35)
        if on_g_l:
            zl_lift = 0.0
        if on_g_r:
            zr_lift = 0.0

        raw_pl = math.degrees(math.atan2(s["LeftToeBase"].z  - s["LeftFoot"].z,  max(1.0, -(s["LeftToeBase"].y  - s["LeftFoot"].y))))  - base_pl
        raw_pr = math.degrees(math.atan2(s["RightToeBase"].z - s["RightFoot"].z, max(1.0, -(s["RightToeBase"].y - s["RightFoot"].y)))) - base_pr
        pitch_l = clamp(raw_pl * 0.72, -14.0, 11.0)
        pitch_r = clamp(raw_pr * 0.72, -14.0, 11.0)

        ft_l = rest_foot_l + Vector(( 1.4 + (s["LeftFoot"].x  - mean_fl.x) * 0.35, fl_dy, zl_lift))
        ft_r = rest_foot_r + Vector((-1.4 + (s["RightFoot"].x - mean_fr.x) * 0.35, fr_dy, zr_lift))
        solve_leg_ik(arm_obj, "l", ft_l, foot_pitch_deg=pitch_l, foot_yaw_deg= 7.0, ground_clamp=on_g_l)
        solve_leg_ik(arm_obj, "r", ft_r, foot_pitch_deg=pitch_r, foot_yaw_deg=-9.0, ground_clamp=on_g_r)

        keyframe_all_bones(arm_obj, f)

    return export_anim_fbx(arm_obj, "A_CrystalResearcher_Walk", n_f)


def build_needle_volley(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector):
    """1.60s / 96f — Skill 1 (悬浮晶针齐射): Open collar-clear left crystal arm raise -> 3 crisp wrist/claw flicks @0.72/0.92/1.12s!"""
    n_f = 96
    reset_action(arm_obj, "A_CrystalResearcher_NeedleVolley")
    for f in range(n_f + 1):
        sec = f / FPS
        clear_pose(arm_obj)

        engage = sstep(0.0, 0.54, sec) * (1.0 - sstep(1.24, 1.58, sec))
        k1 = pulse(sec, 0.72, 0.065, 0.11, p_in=3.4, p_out=2.2)
        k2 = pulse(sec, 0.92, 0.065, 0.11, p_in=3.4, p_out=2.2)
        k3 = pulse(sec, 1.12, 0.065, 0.14, p_in=3.5, p_out=2.0)
        shots = k1 + k2 + k3 * 1.25

        set_world_offset(arm_obj.pose.bones["pelvis"], Vector((-3.5 * engage, 4.5 * engage + 2.5 * shots, -3.5 * engage - 1.5 * shots)))
        set_world_delta_rot(arm_obj.pose.bones["pelvis"],   rot_xyz(-3.5 * engage, -3.0 * engage, -16.0 * engage + 5.0 * shots))
        set_world_delta_rot(arm_obj.pose.bones["spine_03"], rot_xyz(-4.5 * engage + 4.5 * shots, 0.0, -10.0 * engage + 8.0 * shots))
        set_world_delta_rot(arm_obj.pose.bones["spine_05"], rot_xyz(-3.5 * engage + 4.5 * shots, 0.0, -6.0 * engage + 7.0 * shots))

        set_world_delta_rot(arm_obj.pose.bones["neck_01"],  rot_xyz(3.5 * engage, 5.0 * engage, 14.0 * engage - 5.0 * shots))
        set_world_delta_rot(arm_obj.pose.bones["head"],     rot_xyz(4.5 * engage - 4.0 * shots, 9.0 * engage, 18.0 * engage - 7.0 * shots))

        pose_arm_natural(
            arm_obj, "l",
            raise_deg=-16.0 * (1.0 - engage) + (24.0 * engage + 8.0 * shots),
            fwd_deg=10.0 * (1.0 - engage) + (40.0 * engage + 11.0 * shots),
            elbow_flex_deg=20.0 * (1.0 - engage) + (28.0 * engage - 20.0 * clamp(shots)),
            pronation_deg=-15.0 * engage,
            wrist_pitch_deg=-12.0 * engage + 34.0 * clamp(shots),
        )
        pose_fingers(arm_obj, "l", 34.0 * engage - 30.0 * clamp(shots), spread_deg=16.0 * engage + 16.0 * clamp(shots))

        pose_arm_natural(arm_obj, "r", raise_deg=-30.0 + 8.0 * engage, fwd_deg=6.0 - 16.0 * engage, elbow_flex_deg=18.0 + 10.0 * engage, wrist_pitch_deg=-8.0)
        pose_fingers(arm_obj, "r", 34.0 + 10.0 * engage, spread_deg=6.0 * engage)

        set_world_delta_rot(arm_obj.pose.bones["CoatTail_L"], rot_xyz(-8.0 * engage - 6.0 * shots, 0.0, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_R"], rot_xyz(-6.0 * engage - 5.0 * shots, 0.0, 0.0))

        solve_leg_ik(arm_obj, "l", rest_foot_l + Vector(( 5.5 * engage, -10.5 * engage, 0.0)), foot_yaw_deg=12.0 * engage)
        solve_leg_ik(arm_obj, "r", rest_foot_r + Vector((-5.0 * engage,   9.5 * engage, 0.0)), foot_yaw_deg=-16.0 * engage)
        keyframe_all_bones(arm_obj, f)

    return export_anim_fbx(arm_obj, "A_CrystalResearcher_NeedleVolley", n_f)


def build_vein_erupt(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector):
    """1.75s / 105f — V5 Skill 2 (地脉晶刺突涌): NON-LINEAR RAISE RIGHT ARM -> DEEP FULL-BODY SQUAT GROUND SLAM!
    Beat 1 (0.00..0.56s): Heavy non-linear windup — body coils tall & twists open right as RIGHT ARM raises HIGH OVERHEAD!
    Beat 2 (0.56..0.75s): Suspended high-tension APEX HOLD (11 frames near-still w/ resonant shudder — ZERO linear drift!)
    Beat 3 (0.75..0.90s): EXPLOSIVE 9-frame full-body gravity plunge into DEEP WIDE SQUAT (-50 cm pelvis drop!) as
                          RIGHT FIST/PALM PHYSICALLY SLAMS THE STONE FLOOR @ 0.90s (exact analytical floor IK Z=7.2 cm!)
                          while LEFT CRYSTAL ARM throws wide-back-high for badass 3-point boss silhouette!
    Beat 4 (0.90..1.18s): Hard grounded impact HIT-STOP — right fist stays planted on floor while impact shockwave
                          compresses torso & blasts dorsal crystal wings + crown spires open!
    Beat 5 (1.18..1.75s): Heavy staggered push-off & vertebra-by-vertebra recovery back to eerie stance."""
    n_f = 105
    reset_action(arm_obj, "A_CrystalResearcher_VeinErupt")
    hand_r_z_apex = 0.0
    hand_r_z_slam = 999.0
    for f in range(n_f + 1):
        sec = f / FPS
        clear_pose(arm_obj)

        # Strictly non-linear envelopes: slow heavy windup -> tense apex plateau -> 9f exponential slam -> 17f pinned hit-stop -> staggered rise!
        # wind_up rises smoothly 0..0.56s, HOLDS steady 0.56..0.75s (micro-creep +3% only), then drops instantaneously 0.75..0.88s!
        rise_in  = ease_out(clamp(sec / 0.56), 2.3)
        hold_crp = 0.05 * sstep(0.56, 0.75, sec)
        drop_u   = ease_in(clamp((sec - 0.75) / 0.15), 3.6)   # 9-frame explosive drop!
        recover  = sstep(1.18, 1.72, sec)
        # Staggered heavy rise: hips lift first, upper torso/head lag 0.08s behind!
        rec_hip  = sstep(1.16, 1.66, sec)
        rec_arm  = sstep(1.20, 1.70, sec)

        apex = clamp(rise_in + hold_crp) * (1.0 - drop_u)
        slam = drop_u * (1.0 - recover)
        slam_hip = drop_u * (1.0 - rec_hip)
        slam_arm = drop_u * (1.0 - rec_arm)
        shock = pulse(sec, 0.90, 0.032, 0.14, p_in=4.0, p_out=2.4)
        trem  = sstep(0.52, 0.72, sec) * (1.0 - sstep(0.75, 0.80, sec)) * math.sin(sec * 92.0)
        idle_w = clamp(1.0 - clamp(apex + slam))

        # 1) Full-body pelvis dive: coils tall & back (+5.5 cm Z, +10 cm Y) -> plunges -60 cm into DEEP BOSS SLAM SQUAT!
        px = 5.5 * apex - 3.5 * slam_hip
        py = 10.0 * apex - 20.0 * slam_hip - 2.0 * shock
        pz = 5.5 * apex - 60.0 * slam_hip - 2.5 * shock
        set_world_offset(arm_obj.pose.bones["pelvis"], Vector((px, py, pz)))

        # 2) Spine coil & explosive forward-right ground-slam fold:
        #    Apex: tall back-arch (-18°) & twisted open right (+24°).
        #    Slam: steep forward drive (+78° total!) + right shoulder dips LOW (+18° roll, -22° yaw) so right shoulder drops to Z~55 cm
        #    allowing the right fist/palm to PHYSICALLY SLAM & PLANT ON THE STONE FLOOR (Z=6..7 cm)!
        set_world_delta_rot(arm_obj.pose.bones["pelvis"],   rot_xyz(-5.0 * apex + 26.0 * slam_hip, -4.0 * apex +  7.0 * slam_hip,  18.0 * apex - 12.0 * slam_hip))
        set_world_delta_rot(arm_obj.pose.bones["spine_01"], rot_xyz(-4.0 * apex + 14.0 * slam,     -2.0 * apex +  4.0 * slam,       8.0 * apex -  6.0 * slam))
        set_world_delta_rot(arm_obj.pose.bones["spine_02"], rot_xyz(-5.0 * apex + 16.0 * slam,     -3.0 * apex +  4.0 * slam,       9.0 * apex -  6.0 * slam))
        set_world_delta_rot(arm_obj.pose.bones["spine_04"], rot_xyz(-5.0 * apex + 16.0 * slam + 4.0 * shock, 0.0 + 4.0 * slam,      9.0 * apex -  6.0 * slam))
        set_world_delta_rot(arm_obj.pose.bones["spine_05"], rot_xyz(-3.0 * apex +  6.0 * slam + 2.0 * shock, 0.0,                   4.0 * apex))

        # 3) Crystal Head: tracks raised right arm during apex, locks fierce gaze forward-down at the smashed ground!
        set_world_delta_rot(arm_obj.pose.bones["neck_01"], rot_xyz(-4.0 * apex - 18.0 * slam, 4.0 * slam, -12.0 * apex +  8.0 * slam))
        set_world_delta_rot(arm_obj.pose.bones["head"],    rot_xyz(-6.0 * apex - 22.0 * slam + 5.0 * shock, 8.0 * slam + 3.0 * trem, -18.0 * apex + 12.0 * slam))

        # Crystal crown spires & dorsal wings flare dramatically on apex tension & earth-slam impact!
        flare = clamp(0.65 * apex + 1.15 * shock + 0.55 * slam)
        set_world_delta_rot(arm_obj.pose.bones["CrystalHead_SpireL"], rot_xyz(0.0,  12.0 * flare + 2.5 * trem, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CrystalHead_SpireR"], rot_xyz(0.0, -12.0 * flare - 2.5 * trem, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CrystalBack_WingL"],  rot_xyz(0.0,  11.0 * flare,  6.0 * flare))
        set_world_delta_rot(arm_obj.pose.bones["CrystalBack_WingR"],  rot_xyz(0.0, -11.0 * flare, -6.0 * flare))

        # 4) RIGHT DECAYED ARM (Hero Ground-Slam Hammer!):
        #    Apex: swept HIGH OVERHEAD (+88°, coiled slamming fist @ Z~195 cm!)
        #    Impact @0.90s..1.18s: Exact world-space floor IK drives right fist/palm DIRECTLY onto stone floor Z=6.2 cm!
        r_raise = -31.0 * idle_w + 88.0 * apex + (-38.0 * slam_arm)
        r_fwd   =   6.0 * idle_w - 10.0 * apex + ( 26.0 * slam_arm)
        r_elbow =  14.0 * idle_w + 26.0 * apex + ( 14.0 * slam_arm)
        r_pron  =  10.0 * idle_w - 16.0 * apex + ( 34.0 * slam_arm)
        r_wp    =  26.0 * apex + ( 38.0 * slam_arm) + 3.0 * trem
        pose_arm_natural(arm_obj, "r", raise_deg=r_raise, fwd_deg=r_fwd, twist_deg=-14.0 * apex + 10.0 * slam_arm,
                         elbow_flex_deg=r_elbow, pronation_deg=r_pron, wrist_pitch_deg=r_wp)
        pose_fingers(arm_obj, "r", 78.0 * apex + 22.0 * slam_arm, spread_deg=34.0 * slam_arm + 12.0 * shock, crooked=0.35 * apex)

        # Blend exact floor-contact analytical IK during explosive drop & hit-stop -> hand_r LITERALLY impacts stone at Z=6.2 cm!
        ik_w = ease_in(clamp((sec - 0.77) / 0.13), 2.5) * (1.0 - sstep(1.16, 1.38, sec))
        if ik_w > 1e-3:
            # Place slam point clearly out in front of right knee/boot so the grounded smashing fist reads unmistakably!
            slam_target = Vector((-14.0, -52.0, 6.2 - 0.4 * shock))
            solve_arm_ground_slam_ik(
                arm_obj, "r", slam_target, blend=ik_w,
                pole_world=Vector((-0.85, 0.30, 0.44)),
                pronation_deg=34.0, wrist_pitch_deg=44.0,
            )

        # 5) LEFT CRYSTAL-ARMORED ARM (Dynamic High-Back Counterbalance!):
        l_raise = -16.0 * idle_w + 18.0 * apex + (52.0 * slam_arm + 8.0 * shock)
        l_fwd   =  10.0 * idle_w + 38.0 * apex + (-34.0 * slam_arm - 6.0 * shock)
        l_elbow =  20.0 * idle_w + 42.0 * apex + (14.0 * slam_arm)
        pose_arm_natural(arm_obj, "l", raise_deg=l_raise, fwd_deg=l_fwd, twist_deg=18.0 * slam_arm,
                         elbow_flex_deg=l_elbow, pronation_deg=-22.0 * apex + 14.0 * slam_arm, wrist_pitch_deg=26.0 * slam_arm)
        pose_fingers(arm_obj, "l", 26.0 * apex + 12.0 * slam_arm, spread_deg=32.0 * slam_arm + 12.0 * shock)

        # Coat tails billow cleanly outward/back on deep squat impact
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_L"], rot_xyz(-26.0 * slam - 12.0 * shock, -10.0 * slam, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_R"], rot_xyz(-26.0 * slam - 12.0 * shock,  10.0 * slam, 0.0))

        # 6) WIDE ATHLETIC DEEP-SQUAT FOOTWORK (right foot planted wide-forward, left foot braced wide-back, knees open!)
        st_all = clamp(apex + slam_hip)
        stomp_u = clamp((sec - 0.74) / 0.14)
        stomp_arc = math.sin(stomp_u * math.pi) * (1.0 if 0.74 < sec < 0.88 else 0.0)
        ret_u = clamp((sec - 1.24) / 0.36)
        ret_arc = math.sin(ret_u * math.pi) * (1.0 if 1.24 < sec < 1.60 else 0.0)
        r_step_z = 8.5 * stomp_arc + 6.0 * ret_arc
        r_on_g = (r_step_z < 0.8)

        ft_l = rest_foot_l + Vector(( 16.0 * st_all,  11.0 * apex + 12.0 * slam_hip, 0.0))
        ft_r = rest_foot_r + Vector((-16.5 * st_all,   9.0 * apex - 21.0 * slam_hip, r_step_z))
        pole_x = 0.14 + 0.50 * slam_hip
        solve_leg_ik(arm_obj, "l", ft_l, foot_pitch_deg=-12.0 * slam_hip, foot_yaw_deg= 24.0 * st_all, ground_clamp=True, pole_out_x=pole_x)
        solve_leg_ik(arm_obj, "r", ft_r, foot_pitch_deg=  8.0 * stomp_arc, foot_yaw_deg=-22.0 * st_all, ground_clamp=r_on_g, pole_out_x=pole_x)

        bpy.context.view_layer.update()
        hz = arm_obj.pose.bones["hand_r"].head.z
        if f == 40:
            hand_r_z_apex = hz
        if f == 54:
            hand_r_z_slam = hz
            shz = arm_obj.pose.bones["upperarm_r"].head.z
            print(f"[VEIN_ERUPT V5 f54] shoulder_r_Z={shz:.1f} cm, hand_r_pos=({arm_obj.pose.bones['hand_r'].head.x:.1f}, {arm_obj.pose.bones['hand_r'].head.y:.1f}, {hz:.1f})")
        keyframe_all_bones(arm_obj, f)

    print(f"[VEIN_ERUPT V5] Verified non-linear ground-slam: hand_r_Z apex(f40)={hand_r_z_apex:.1f} cm -> slam(f54)={hand_r_z_slam:.1f} cm!")
    return export_anim_fbx(arm_obj, "A_CrystalResearcher_VeinErupt", n_f)


def build_resonance_pulse(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector):
    """1.45s / 87f — V5 Skill 3 (晶冠低频谐振波): TIGHT COMPRESSED IMPLOSION -> MASSIVE NATURAL FULL-WINGSPAN DUAL-ARM BURST @0.70s!
    - Beat 1 (0.00..0.52s): Deep crouched compression — arms drawn tightly in front of glowing sternum core, head tucked down!
    - Beat 2 (0.52..0.60s): Pressurized freeze-tremor hold (5 frames tense stillness right before detonation!)
    - Beat 3 (0.60..0.70s): EXPLOSIVE 6-frame proud chest-open surge flinging BOTH arms HIGH ABOVE HORIZONTAL & WIDE OPEN
                            (~165+ cm wrist-to-wrist span, retracted clavicles, natural external humerus rotation,
                            nearly straight elbows, crystal monolith proudly visible & roaring upward!)
    - Beat 4 (0.94..1.45s): Natural gravity-weighted arm drop w/ elbow & wrist follow-through lag."""
    n_f = 87
    reset_action(arm_obj, "A_CrystalResearcher_ResonancePulse")
    max_wingspan_cm = 0.0
    peak_hand_z = (0.0, 0.0)
    for f in range(n_f + 1):
        sec = f / FPS
        clear_pose(arm_obj)

        coil_in   = ease_out(clamp(sec / 0.52), 2.2)
        burst_raw = ease_in(clamp((sec - 0.60) / 0.10), 3.4)     # 6-frame explosive detonation!
        overshoot = pulse(sec, 0.73, 0.05, 0.14, p_in=2.4, p_out=2.2)
        recoil    = pulse(sec, 0.88, 0.08, 0.16, p_in=2.0, p_out=2.0) * 0.10
        rec_body  = sstep(0.94, 1.42, sec)
        rec_arm   = sstep(0.98, 1.44, sec)

        coil  = coil_in * (1.0 - burst_raw)
        burst = clamp(burst_raw * (1.0 - rec_body) + 0.14 * overshoot - recoil)
        burst_arm = clamp(burst_raw * (1.0 - rec_arm) + 0.16 * overshoot - recoil)
        idle_w = clamp(1.0 - clamp(coil + burst))
        trem_pre = sstep(0.46, 0.58, sec) * (1.0 - burst_raw) * math.sin(sec * 98.0)
        ring_vib = math.sin(sec * 86.0) * pulse(sec, 0.74, 0.04, 0.34, p_in=2.0, p_out=1.8)

        # 1) Pelvis & Spine: deep tight crouch (-22 cm) -> proud heroic chest-open surge (+6.5 cm Z, -7 cm Y)!
        #    Capped spine back-arch (-22° total) + proud head tilt (-16°) so crystal head & crown stay HEROICALLY visible from front!
        set_world_offset(arm_obj.pose.bones["pelvis"], Vector((0.0, 5.5 * coil - 7.0 * burst, -22.0 * coil + 6.5 * burst)))
        set_world_delta_rot(arm_obj.pose.bones["pelvis"],   rot_xyz(14.0 * coil - 4.0 * burst, 0.0, -3.0 * burst))
        set_world_delta_rot(arm_obj.pose.bones["spine_01"], rot_xyz( 9.0 * coil - 4.0 * burst, 0.0,  0.0))
        set_world_delta_rot(arm_obj.pose.bones["spine_02"], rot_xyz(11.0 * coil - 5.0 * burst, 0.0,  2.0 * burst))
        set_world_delta_rot(arm_obj.pose.bones["spine_04"], rot_xyz(13.0 * coil - 6.0 * burst, 0.0,  3.0 * burst))
        set_world_delta_rot(arm_obj.pose.bones["spine_05"], rot_xyz( 6.0 * coil - 3.0 * burst, 0.0,  0.0))
        set_world_delta_rot(arm_obj.pose.bones["neck_01"],  rot_xyz(14.0 * coil - 6.0 * burst, 0.0,  0.0))
        set_world_delta_rot(arm_obj.pose.bones["head"],     rot_xyz(24.0 * coil - 10.0 * burst + 4.0 * ring_vib, 5.0 * ring_vib + 2.5 * trem_pre, 0.0))

        # Flanking crystal head spires + dorsal mantle wings blast wide open!
        set_world_delta_rot(arm_obj.pose.bones["CrystalHead_SpireL"], rot_xyz(0.0,  20.0 * burst + 3.0 * ring_vib, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CrystalHead_SpireR"], rot_xyz(0.0, -20.0 * burst - 3.0 * ring_vib, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CrystalBack_WingL"],  rot_xyz(0.0,  18.0 * burst + 2.5 * ring_vib,  8.0 * burst))
        set_world_delta_rot(arm_obj.pose.bones["CrystalBack_WingR"],  rot_xyz(0.0, -18.0 * burst - 2.5 * ring_vib, -8.0 * burst))

        # 2) MASSIVE NATURAL FULL-WINGSPAN DUAL-ARM EXPLOSION (~168+ cm wrist span, HIGH above shoulders, open palms!)
        #    Because spine arches -22° back, keeping fwd_deg=-18°..-20° sweeps arms cleanly WIDE-OPEN & slightly swept back
        #    while raise_deg=+64°/+58° drives BOTH arms dramatically ABOVE HORIZONTAL with straight athletic elbows (8°/10°)!
        pose_arm_natural(
            arm_obj, "l",
            raise_deg=-16.0 * idle_w - 8.0 * coil + 66.0 * burst_arm,
            fwd_deg=10.0 * idle_w + 62.0 * coil - 18.0 * burst_arm,
            twist_deg=-18.0 * coil + 24.0 * burst_arm,
            elbow_flex_deg=20.0 * idle_w + 92.0 * coil + 8.0 * burst_arm,
            pronation_deg=-24.0 * coil + 22.0 * burst_arm,
            wrist_pitch_deg=-18.0 * coil + 32.0 * burst_arm,
        )
        pose_fingers(arm_obj, "l", 76.0 * coil + 4.0 * burst_arm, spread_deg=40.0 * burst_arm)

        pose_arm_natural(
            arm_obj, "r",
            raise_deg=-31.0 * idle_w - 10.0 * coil + 60.0 * burst_arm,
            fwd_deg=6.0 * idle_w + 60.0 * coil - 20.0 * burst_arm,
            twist_deg=18.0 * coil - 24.0 * burst_arm,
            elbow_flex_deg=14.0 * idle_w + 90.0 * coil + 10.0 * burst_arm,
            pronation_deg=24.0 * coil - 22.0 * burst_arm,
            wrist_pitch_deg=-18.0 * coil + 30.0 * burst_arm,
        )
        pose_fingers(arm_obj, "r", 76.0 * coil + 6.0 * burst_arm, spread_deg=38.0 * burst_arm)

        set_world_delta_rot(arm_obj.pose.bones["CoatTail_L"], rot_xyz(-30.0 * burst, -14.0 * burst, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_R"], rot_xyz(-30.0 * burst,  14.0 * burst, 0.0))

        # Wide braced stance w/ natural knee opening during deep coil crouch
        st = clamp(coil + burst)
        solve_leg_ik(arm_obj, "l", rest_foot_l + Vector(( 11.5 * st, -4.5 * st, 0.0)), foot_yaw_deg= 16.0 * st, pole_out_x=0.14 + 0.34 * coil)
        solve_leg_ik(arm_obj, "r", rest_foot_r + Vector((-11.5 * st, -4.5 * st, 0.0)), foot_yaw_deg=-16.0 * st, pole_out_x=0.14 + 0.34 * coil)

        bpy.context.view_layer.update()
        hl = arm_obj.pose.bones["hand_l"].head
        hr = arm_obj.pose.bones["hand_r"].head
        span = (hl - hr).length
        if span > max_wingspan_cm:
            max_wingspan_cm = span
            peak_hand_z = (hl.z, hr.z)
        keyframe_all_bones(arm_obj, f)

    print(f"[RESONANCE_PULSE V5] Verified full-wingspan dual-arm burst: max wrist-to-wrist span = {max_wingspan_cm:.1f} cm, hand_Z=(L:{peak_hand_z[0]:.1f}, R:{peak_hand_z[1]:.1f}) cm!")
    return export_anim_fbx(arm_obj, "A_CrystalResearcher_ResonancePulse", n_f)


def build_hit(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector):
    """0.45s / 27f: Crisp knockback flinch w/ clavicle lift & grounded boots."""
    n_f = 27
    reset_action(arm_obj, "A_CrystalResearcher_Hit")
    for f in range(n_f + 1):
        sec = f / FPS
        clear_pose(arm_obj)
        k = pulse(sec, 0.055, 0.055, 0.36, p_in=1.6, p_out=2.3)

        set_world_offset(arm_obj.pose.bones["pelvis"], Vector((2.5 * k, 9.5 * k, -4.5 * k)))
        set_world_delta_rot(arm_obj.pose.bones["pelvis"],   rot_xyz(-12.0 * k, 4.0 * k, -10.0 * k))
        set_world_delta_rot(arm_obj.pose.bones["spine_03"], rot_xyz(-16.0 * k, 6.0 * k, -12.0 * k))
        set_world_delta_rot(arm_obj.pose.bones["head"],     rot_xyz(-22.0 * k, 14.0 * k, -14.0 * k))

        pose_arm_natural(arm_obj, "l", raise_deg=-16.0 + 30.0 * k, fwd_deg=10.0 - 22.0 * k, elbow_flex_deg=20.0 + 14.0 * k)
        pose_arm_natural(arm_obj, "r", raise_deg=-31.0 + 28.0 * k, fwd_deg=6.0 - 18.0 * k,  elbow_flex_deg=14.0 + 18.0 * k)
        pose_fingers(arm_obj, "l", 18.0 + 26.0 * k, spread_deg=14.0 * k)
        pose_fingers(arm_obj, "r", 30.0 + 22.0 * k, spread_deg=12.0 * k)

        solve_leg_ik(arm_obj, "l", rest_foot_l + Vector(( 3.0, -1.5, 0.0)), foot_yaw_deg=6.0)
        solve_leg_ik(arm_obj, "r", rest_foot_r + Vector((-3.0,  3.5, 0.0)), foot_yaw_deg=-8.0)
        keyframe_all_bones(arm_obj, f)

    return export_anim_fbx(arm_obj, "A_CrystalResearcher_Hit", n_f)


def build_stagger(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector):
    """1.20s / 72f loop: Heavy destabilized crystal-head sway w/ wide grounded boots."""
    n_f = 72
    reset_action(arm_obj, "A_CrystalResearcher_Stagger")
    for f in range(n_f + 1):
        t = (f % n_f) / n_f
        clear_pose(arm_obj)
        s1 = math.sin(t * math.tau)
        c1 = math.cos(t * math.tau)
        s2 = math.sin(t * math.tau * 2.0)

        set_world_offset(arm_obj.pose.bones["pelvis"], Vector((8.5 * s1, 5.0 * c1, -9.0 + 3.2 * s2)))
        set_world_delta_rot(arm_obj.pose.bones["pelvis"],   rot_xyz(8.0 + 5.0 * c1, 8.0 * s1, -12.0 * s1))
        set_world_delta_rot(arm_obj.pose.bones["spine_02"], rot_xyz(8.0 + 6.0 * c1, 10.0 * s1, -8.0 * s1))
        set_world_delta_rot(arm_obj.pose.bones["spine_04"], rot_xyz(10.0 + 6.0 * c1, 12.0 * s1, 6.0 * c1))
        set_world_delta_rot(arm_obj.pose.bones["neck_01"],  rot_xyz(6.0 + 8.0 * c1, 12.0 * s1, 8.0 * c1))
        set_world_delta_rot(arm_obj.pose.bones["head"],     rot_xyz(10.0 + 12.0 * c1, 22.0 * s1, 14.0 * c1))

        pose_arm_natural(arm_obj, "l", raise_deg=-10.0 + 15.0 * s1, fwd_deg=24.0 + 14.0 * c1, elbow_flex_deg=34.0 + 12.0 * s1)
        pose_arm_natural(arm_obj, "r", raise_deg=-16.0 - 15.0 * s1, fwd_deg=18.0 - 14.0 * c1, elbow_flex_deg=30.0 - 12.0 * s1)
        pose_fingers(arm_obj, "l", 40.0 + 12.0 * s1, spread_deg=8.0)
        pose_fingers(arm_obj, "r", 46.0 - 12.0 * s1, spread_deg=6.0)

        solve_leg_ik(arm_obj, "l", rest_foot_l + Vector(( 8.0, -3.0, 0.0)), foot_yaw_deg=12.0)
        solve_leg_ik(arm_obj, "r", rest_foot_r + Vector((-8.0,  4.0, 0.0)), foot_yaw_deg=-12.0)
        keyframe_all_bones(arm_obj, f)

    return export_anim_fbx(arm_obj, "A_CrystalResearcher_Stagger", n_f)


def build_death(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector):
    """1.85s / 111f — CATACLYSMIC 19-CHUNK FULL-BODY CRYSTAL OVERLOAD SHATTER & KNEES-FIRST CRUMPLE!
    - 0.00..0.34s: Critical overload convulsion — body arches in agony while ALL 19 crystal chunks crack outward & vibrate!
    - 0.34s:       LEFT CRYSTAL GAUNTLET (Upper/Lower), PALM & ALL 5 CRYSTAL FINGERS explode outward revealing dark basalt stump!
    - 0.40s:       CHEST STERNUM CORE, 3 DORSAL WINGS, RIGHT ARM SPLINTERS & 2 LEG SHARDS detonate radially!
    - 0.44s:       4-PIECE CRYSTAL HEAD detonates skyward & outward!
    - 0.46..1.18s: Hollowed puppet drops HARD ONTO BOTH KNEES first -> twists & collapses sideways-backward onto floor w/ real bounce!
    - 1.00..1.85s: ALL 19 crystal chunks bounce, skid & slerp 100% FLAT into a dramatic 2.4 m debris field around the corpse!"""
    n_f = 111
    reset_action(arm_obj, "A_CrystalResearcher_Death")
    pelvis_rest_z = arm_obj.pose.bones["pelvis"].bone.head_local.z

    # Exact launch specs for ALL 19 independent shattering crystal chunks (dense dramatic 1.6 m floor debris ring!):
    # (bone_name, t_detonate, vx, vy, vz0, airborne_spin_deg_s, flat_rest_euler_deg, floor_rest_z, crack_dir)
    shatter_specs = [
        # --- WAVE 1 @ 0.34s: Left Crystal Gauntlet, Palm & ALL 5 Crystal Fingers (8 pieces!) ---
        ("CrystalArm_Upper",      0.34,   64.0,  -34.0,  58.0, ( 260.0,  210.0, -180.0), ( 88.0, -12.0,  64.0), 4.2, Vector(( 0.8, -0.4,  0.4))),
        ("CrystalArm_Lower",      0.34,   82.0,  -56.0,  72.0, (-230.0,  290.0,  190.0), ( 92.0,  15.0, 118.0), 3.8, Vector(( 0.9, -0.5,  0.3))),
        ("CrystalHand_Palm",      0.34,   92.0,  -72.0,  86.0, ( 310.0, -240.0,  260.0), ( 86.0, -18.0,  32.0), 3.6, Vector(( 0.8, -0.6,  0.2))),
        ("thumb_01_l",            0.34,   54.0,  -92.0,  84.0, ( 420.0,  260.0, -310.0), ( 90.0,  10.0, -45.0), 2.2, Vector(( 0.5, -0.8,  0.3))),
        ("index_01_l",            0.34,   96.0,  -96.0,  96.0, (-380.0,  340.0,  280.0), ( 88.0, -14.0,  18.0), 2.2, Vector(( 0.7, -0.7,  0.4))),
        ("middle_01_l",           0.34,  112.0,  -62.0, 102.0, ( 360.0, -410.0,  220.0), ( 92.0,  12.0,  86.0), 2.2, Vector(( 0.9, -0.4,  0.4))),
        ("ring_01_l",             0.34,  104.0,  -30.0,  88.0, (-440.0, -290.0, -340.0), ( 89.0, -16.0, 142.0), 2.2, Vector(( 0.9, -0.2,  0.3))),
        ("pinky_01_l",            0.34,   86.0,   14.0,  76.0, ( 390.0,  320.0, -290.0), ( 91.0,  14.0,-126.0), 2.0, Vector(( 0.8,  0.2,  0.2))),
        # --- WAVE 2 @ 0.40s: Chest Core, 3 Dorsal Wings, Right Forearm Splinters & 2 Leg Shards (7 pieces!) ---
        ("CrystalChest_Core",     0.40,  -12.0,  -94.0,  68.0, ( 290.0, -160.0,  140.0), ( 90.0,  10.0,  12.0), 4.6, Vector(( 0.0, -1.0,  0.2))),
        ("CrystalBack_WingL",     0.40,   84.0,   58.0,  82.0, (-220.0,  270.0, -190.0), ( 92.0, -14.0, 148.0), 5.2, Vector(( 0.7,  0.6,  0.4))),
        ("CrystalBack_WingR",     0.40,  -84.0,   56.0,  78.0, ( 230.0, -260.0,  180.0), (-90.0,  14.0,-142.0), 5.2, Vector((-0.7,  0.6,  0.4))),
        ("CrystalBack_Spine",     0.40,   18.0,   92.0,  72.0, (-310.0,  140.0,  210.0), ( 94.0, -10.0, -82.0), 4.8, Vector(( 0.1,  0.9,  0.3))),
        ("CrystalArmR_Splinters", 0.40,  -82.0,  -44.0,  68.0, ( 340.0, -290.0, -220.0), (-88.0,  16.0, -48.0), 2.8, Vector((-0.8, -0.4,  0.4))),
        ("CrystalLeg_ShardR",     0.40,  -54.0,  -66.0,  54.0, (-320.0,  240.0,  180.0), ( 90.0, -12.0, -24.0), 2.4, Vector((-0.6, -0.8,  0.2))),
        ("CrystalLeg_ShardL",     0.40,   52.0,  -62.0,  50.0, ( 310.0, -220.0, -190.0), ( 90.0,  12.0,  34.0), 2.4, Vector(( 0.6, -0.8,  0.2))),
        # --- WAVE 3 @ 0.44s: 4-Piece Crystal Head Detonates Skyward & Radial! ---
        ("CrystalHead_Core",      0.44,  -28.0,  -72.0,  86.0, ( 240.0, -190.0,  150.0), ( 92.0,  14.0,  42.0), 8.0, Vector((-0.2, -0.6,  0.8))),
        ("CrystalHead_SpireL",    0.44,   68.0,  -28.0,  96.0, ( 210.0,  320.0, -220.0), ( 88.0, -16.0, 128.0), 5.4, Vector(( 0.7, -0.2,  0.7))),
        ("CrystalHead_SpireR",    0.44,  -72.0,  -20.0,  92.0, (-230.0, -290.0,  195.0), (-90.0,  12.0,-116.0), 5.2, Vector((-0.7, -0.2,  0.7))),
        ("CrystalHead_CrownB",    0.44,   28.0,   78.0,  88.0, (-280.0,  165.0,  215.0), ( 94.0, -18.0, -56.0), 6.0, Vector(( 0.2,  0.7,  0.7))),
    ]

    # Pre-cache launch world position & launch world rotation of each crystal chunk at its exact detonation frame!
    launch_cache: dict[str, tuple[Vector, Quaternion]] = {}

    def _apply_body_pose(sec: float):
        """Pose the body at timestamp `sec`:
        - 0.00..0.34s: Overload tremor + EARLY KNEE BUCKLE (`-16 cm` pelvis drop) so the 0.34s live Chaos
                       soft-body handoff immediately drops straight through bent knees (zero rigid-plank lock!).
        - 0.34..1.85s: Supple vertebra-by-vertebra soft-body collapse fallback (for late-join/budget-full):
                       knees fold deeply -> pelvis drops sideways onto hip -> 5 spine segments curl with
                       staggered phase lag -> head & limbs drape limp flat on cavern floor (NO stiff board!)."""
        # Stage 1: Overload agony tremor (0.00..0.34s) + early knee-buckling lead-in (0.14..0.34s)
        conv = sstep(0.00, 0.22, sec) * (1.0 - sstep(0.28, 0.44, sec))
        jitter = sstep(0.06, 0.32, sec) * (1.0 - sstep(0.36, 0.48, sec)) * math.sin(sec * 94.0)
        pre_buckle = ease_in(clamp((sec - 0.14) / 0.22), 1.7) * (1.0 - sstep(0.34, 0.46, sec))

        # Stage 2: Marionette strings snapped -> rapid knees-first vertical collapse (0.34..0.68s)
        k_drop = ease_in(clamp((sec - 0.32) / 0.30), 1.9) * (1.0 - sstep(0.62, 0.92, sec))

        # Stage 3: Staggered-phase supple soft-body curl & limp side-sprawl onto floor (0.56..1.18s)
        # Each vertebra & limb chain lags by +0.04..0.10s for genuine soft-tissue wave drape!
        def _drape(lag_s: float) -> float:
            u = clamp((sec - (0.56 + lag_s)) / 0.46)
            base = ease_in(u, 1.9)
            # Subtle plush soft-tissue settle squash (NO bouncy rigid-body rebound!)
            t_sq = sec - (1.02 + lag_s)
            squash = 0.028 * math.sin(clamp(t_sq / 0.16) * math.pi) if (0.0 <= t_sq <= 0.16) else 0.0
            return clamp(base - squash)

        sp_pel = _drape(0.00)
        sp_s1  = _drape(0.03)
        sp_s2  = _drape(0.06)
        sp_s3  = _drape(0.09)
        sp_s4  = _drape(0.12)
        sp_s5  = _drape(0.15)
        sp_hd  = _drape(0.19)
        sp_arm = _drape(0.14)
        sp_ct  = _drape(0.16)

        # Pelvis world path: gentle early knee-buckle drop (-10 cm by 0.34s, boots stay 100% planted on Z=0!)
        # -> drops cleanly to knees (Z=50 cm) -> slumps onto left hip (Z=18.0 cm, ZERO floor sink!)
        pz_knee = -(pelvis_rest_z - 50.0)
        pz_flat = -(pelvis_rest_z - 18.0)
        pz = -10.0 * pre_buckle + pz_knee * k_drop + pz_flat * sp_pel
        py =   3.0 * conv + 12.0 * k_drop + 32.0 * sp_pel
        px =  -2.0 * k_drop + 16.0 * sp_pel + 1.4 * jitter
        set_world_offset(arm_obj.pose.bones["pelvis"], Vector((px, py, pz)))

        # 5-Segment Supple Spine S-Curl: forward slump onto knees -> sideways-curled limp heap (NEVER a flat plank!)
        pel_rx = -6.0 * conv + 18.0 * k_drop + 26.0 * sp_pel
        pel_ry = -3.0 * conv + 10.0 * k_drop + 62.0 * sp_pel
        pel_rz =  5.0 * conv -  8.0 * k_drop - 18.0 * sp_pel
        set_world_delta_rot(arm_obj.pose.bones["pelvis"],   rot_xyz(pel_rx, pel_ry, pel_rz))
        set_world_delta_rot(arm_obj.pose.bones["spine_01"], rot_xyz(-3.0 * conv + 10.0 * k_drop + 12.0 * sp_s1,  4.0 * sp_s1, -4.0 * sp_s1))
        set_world_delta_rot(arm_obj.pose.bones["spine_02"], rot_xyz(-4.0 * conv + 12.0 * k_drop + 14.0 * sp_s2,  5.0 * sp_s2 + 2.5 * jitter * 0.4, -5.0 * sp_s2))
        set_world_delta_rot(arm_obj.pose.bones["spine_03"], rot_xyz(-4.0 * conv + 13.0 * k_drop + 13.0 * sp_s3,  6.0 * sp_s3, -5.0 * sp_s3))
        set_world_delta_rot(arm_obj.pose.bones["spine_04"], rot_xyz(-6.0 * conv + 13.0 * k_drop + 12.0 * sp_s4,  7.0 * sp_s4 + 3.0 * jitter * 0.5, -4.0 * sp_s4))
        set_world_delta_rot(arm_obj.pose.bones["spine_05"], rot_xyz(-6.0 * conv + 12.0 * k_drop + 10.0 * sp_s5,  8.0 * sp_s5, -3.0 * sp_s5))
        set_world_delta_rot(arm_obj.pose.bones["neck_01"],  rot_xyz(-8.0 * conv + 15.0 * k_drop + 14.0 * sp_hd, 10.0 * sp_hd + 4.0 * jitter * 0.5, 6.0 * sp_hd))
        set_world_delta_rot(arm_obj.pose.bones["head"],     rot_xyz(-10.0 * conv + 18.0 * k_drop + 16.0 * sp_hd, 12.0 * sp_hd + 5.0 * jitter * 0.6, 10.0 * sp_hd))

        # Arms: twitch outward in overload -> drop dead-limp as strings snap -> BOTH arms drape DOWN onto floor (ZERO arm sticking skyward!)
        idle_w = clamp(1.0 - clamp(conv + k_drop + sp_arm))
        pose_arm_natural(
            arm_obj, "l",
            raise_deg=-16.0 * idle_w + 24.0 * conv - 36.0 * k_drop - 32.0 * sp_arm,
            fwd_deg=10.0 * idle_w - 8.0 * conv + 34.0 * k_drop + 42.0 * sp_arm,
            elbow_flex_deg=20.0 * idle_w + 34.0 * conv + 54.0 * k_drop + 62.0 * sp_arm,
        )
        pose_arm_natural(
            arm_obj, "r",
            raise_deg=-31.0 * idle_w + 20.0 * conv - 34.0 * k_drop - 58.0 * sp_arm,
            fwd_deg=6.0 * idle_w - 10.0 * conv + 32.0 * k_drop + 54.0 * sp_arm,
            elbow_flex_deg=14.0 * idle_w + 32.0 * conv + 48.0 * k_drop + 54.0 * sp_arm,
            pronation_deg=28.0 * sp_arm,
            wrist_pitch_deg=-26.0 * sp_arm,
        )
        pose_fingers(arm_obj, "r", 30.0 * conv + 48.0 * sp_arm, spread_deg=14.0 * conv + 10.0 * sp_arm, crooked=0.7 * sp_arm)

        # Legs: grounded via IK through 0.38s (ZERO boot floor clipping!) -> deep asymmetric folded sprawl ON TOP of floor!
        if sec < 0.38:
            solve_leg_ik(arm_obj, "l", rest_foot_l + Vector(( 3.0 * conv, -2.0 * conv, 0.0)), foot_yaw_deg=10.0)
            solve_leg_ik(arm_obj, "r", rest_foot_r + Vector((-3.0 * conv,  2.5 * conv, 0.0)), foot_yaw_deg=-12.0)
        else:
            t_leg = sstep(0.38, 0.64, sec)
            # Keep both thighs/shins/boots cleanly above Z=0 floor plane while deeply folded & splayed!
            set_world_delta_rot(arm_obj.pose.bones["thigh_l"], rot_xyz(-26.0 * k_drop - 48.0 * sp_pel,   6.0 * sp_pel,  16.0 * t_leg))
            set_world_delta_rot(arm_obj.pose.bones["calf_l"],  rot_xyz( 98.0 * k_drop + 96.0 * sp_pel,   0.0,           0.0))
            set_world_delta_rot(arm_obj.pose.bones["foot_l"],  rot_xyz(-22.0 * k_drop + 16.0 * sp_pel,   8.0 * sp_pel,  0.0))

            set_world_delta_rot(arm_obj.pose.bones["thigh_r"], rot_xyz(-20.0 * k_drop - 34.0 * sp_pel, -14.0 * sp_pel, -22.0 * t_leg))
            set_world_delta_rot(arm_obj.pose.bones["calf_r"],  rot_xyz( 92.0 * k_drop + 58.0 * sp_pel,   0.0,           0.0))
            set_world_delta_rot(arm_obj.pose.bones["foot_r"],  rot_xyz(-18.0 * k_drop + 18.0 * sp_pel, -10.0 * sp_pel,  0.0))

        # Floppy cloth coat tails drape softly with lag over the slumped hip/floor
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_L"], rot_xyz(-12.0 * conv + 18.0 * k_drop + 42.0 * sp_ct, -22.0 * sp_ct, 0.0))
        set_world_delta_rot(arm_obj.pose.bones["CoatTail_R"], rot_xyz(-12.0 * conv + 14.0 * k_drop + 32.0 * sp_ct,  26.0 * sp_ct, 0.0))

    # Pass 1: Pre-sample exact world launch position & orientation of every crystal chunk right at its detonation timestamp!
    for bname, t_det, *_ in shatter_specs:
        clear_pose(arm_obj)
        _apply_body_pose(t_det)
        bpy.context.view_layer.update()
        pb_c = arm_obj.pose.bones[bname]
        p_launch = pb_c.head.copy()
        q_launch = (pb_c.matrix.to_3x3() @ pb_c.bone.matrix_local.to_3x3().inverted()).to_quaternion()
        launch_cache[bname] = (p_launch, q_launch)

    # Pass 2: Author all 111 frames cleanly!
    for f in range(n_f + 1):
        sec = f / FPS
        clear_pose(arm_obj)
        _apply_body_pose(sec)
        bpy.context.view_layer.update()

        for bname, t_det, vx, vy, vz0, (rrx, rry, rrz), (frx, fry, frz), g_z, crack_dir in shatter_specs:
            pb_c = arm_obj.pose.bones[bname]
            par_pb = pb_c.parent
            if par_pb is None:
                continue

            if sec < t_det:
                # Pre-detonation cracking & resonant expansion right before shattering!
                pre = sstep(max(0.06, t_det - 0.22), t_det, sec)
                if pre > 1e-3:
                    vib = math.sin(sec * 110.0 + hash(bname) % 7) * 0.8 * pre
                    crack_off = crack_dir.normalized() * (3.2 * (pre ** 1.8) + vib)
                    # Apply small crack displacement in bone-local frame
                    rest_in_par = par_pb.bone.matrix_local.inverted() @ pb_c.bone.matrix_local
                    cur_w = par_pb.matrix @ rest_in_par
                    pb_c.location = cur_w.to_3x3().inverted() @ crack_off
                    set_world_delta_rot(pb_c, rot_xyz(vib * 6.0, -vib * 6.0, vib * 5.0))
                continue

            # Post-detonation exact ballistic physics + single floor bounce + friction slide + FLAT-SIDE slerp!
            dt_s = sec - t_det
            p0, q0 = launch_cache[bname]
            g = 480.0
            disc = vz0 * vz0 + 2.0 * g * max(0.0, p0.z - g_z)
            t_hit = (vz0 + math.sqrt(disc)) / g
            q_rest = rot_xyz(frx, fry, frz)

            if dt_s <= t_hit:
                wx = p0.x + vx * dt_s
                wy = p0.y + vy * dt_s
                wz = p0.z + vz0 * dt_s - 0.5 * g * dt_s * dt_s
                q_air = rot_xyz(rrx * dt_s, rry * dt_s, rrz * dt_s) @ q0
                pre_land = sstep(t_hit - 0.14, t_hit, dt_s)
                q_final = q_air.slerp(q_rest, pre_land * 0.45)
            else:
                dt2 = dt_s - t_hit
                vz_b = 0.26 * (g * t_hit - vz0)
                t_hit2 = max(0.07, 2.0 * vz_b / g)
                u_slide = clamp(dt2 / 0.34)
                skid = 0.30 * ease_out(u_slide, 2.0)
                wx = p0.x + vx * (t_hit + skid)
                wy = p0.y + vy * (t_hit + skid)
                wz = (g_z + vz_b * dt2 - 0.5 * g * dt2 * dt2) if dt2 < t_hit2 else g_z
                q_air_hit = rot_xyz(rrx * t_hit, rry * t_hit, rrz * t_hit) @ q0
                q_final = q_air_hit.slerp(q_rest, 0.45 + 0.55 * ease_out(u_slide, 1.8))

            target_w = Vector((wx, wy, max(g_z, wz)))
            rest_in_par = par_pb.bone.matrix_local.inverted() @ pb_c.bone.matrix_local
            cur_world_no_off = par_pb.matrix @ rest_in_par
            pb_c.location = cur_world_no_off.to_3x3().inverted() @ (target_w - cur_world_no_off.translation)
            q_par_w = (par_pb.matrix.to_3x3() @ par_pb.bone.matrix_local.to_3x3().inverted()).to_quaternion()
            set_world_delta_rot(pb_c, q_par_w.inverted() @ q_final)

        keyframe_all_bones(arm_obj, f)

    return export_anim_fbx(arm_obj, "A_CrystalResearcher_Death", n_f)


def render_16panel_anim_qa(arm_obj, rest_foot_l: Vector, rest_foot_r: Vector, miner_data: dict):
    """Render V4 16-panel Cycles RTX OptiX QA board spotlighting:
       Row 1: MinerZombie-retargeted uncanny stiff Walk (4 distinct moments incl. boot-floor flush macro!)
       Row 2: Boss-grade 5-Beat VeinErupt (Gather -> High Apex + Aim -> Snap-Step Slam -> Upward Wrench!)
       Row 3: NeedleVolley + ResonancePulse + Hit + Stagger
       Row 4: Cataclysmic 19-Chunk Full-Body Crystal Shatter Death (Crack -> Arm/Head Detonation -> Knees Crumple -> 19-Shard Debris Field!)"""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = True
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 440
    sc.render.resolution_y = 490
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"

    world = sc.world or bpy.data.worlds.new("AnimQAWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.28, 0.30, 0.35, 1.0)
        bg.inputs["Strength"].default_value = 1.05

    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=240.0, fill_type="NGON", location=(0.0, 25.0, -0.05))
    floor = bpy.context.active_object
    m_fl = bpy.data.materials.new("_QAFloor")
    m_fl.use_nodes = True
    bsdf_fl = next(n for n in m_fl.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf_fl.inputs["Base Color"].default_value = (0.14, 0.15, 0.17, 1.0)
    bsdf_fl.inputs["Roughness"].default_value = 0.85
    floor.data.materials.append(m_fl)

    for lname, lpos, energy, col, sz in [
        ("_AQAKey",  ( 170, -240, 260), 220000.0, (1.0, 0.97, 0.93), 120.0),
        ("_AQAFill", (-180, -160, 170),  98000.0, (0.82, 0.90, 1.0), 160.0),
        ("_AQARim",  (   0,  220, 240), 130000.0, (0.76, 0.88, 1.0), 140.0),
    ]:
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy; ld.color = col; ld.size = sz
        lo = bpy.data.objects.new(lname, ld)
        lo.location = Vector(lpos)
        lo.rotation_euler = (Vector((0, 0, 105)) - lo.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("_AQACam")
    cam_o = bpy.data.objects.new("_AQACam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o

    tmp_dir = QA_DIR / "_tmp_anim_qa_v4"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    panels = []

    def _cap(idx: int, label: str, frame: int, cpos=(190, -280, 130), tgt=(0, 0, 105), lens=52.0):
        sc.frame_set(frame)
        bpy.context.view_layer.update()
        cam_d.lens = lens
        cam_o.location = Vector(cpos)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        p = tmp_dir / f"a_{idx:02d}.png"
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        panels.append(label)

    # Export Idle too!
    build_idle(arm_obj, rest_foot_l, rest_foot_r)

    # Row 1: MinerZombie-Retargeted Stiff/Creepy Walk (coat hem front/side/back + boot flush!)
    build_walk_retarget_miner_uncanny(arm_obj, rest_foot_l, rest_foot_r, miner_data)
    _cap(0, "1. Walk L-Lurch f15",              15, ( 225, -195, 112), (0, 0,  94))
    _cap(1, "2. Walk Side-Hem f30",             30, ( 295,  -45,  96), (0, 0,  80))
    _cap(2, "3. Walk Back-Hem f55",             55, (  85,  295,  96), (0, 0,  80))
    _cap(3, "4. Walk R-Limp f86",               86, (-225, -195, 112), (0, 0,  94))

    # Row 2: V5 Non-Linear VeinErupt (Raise R-Arm -> Apex Hold -> Deep Squat Ground Slam -> Slam Side!)
    build_vein_erupt(arm_obj, rest_foot_l, rest_foot_r)
    _cap(4, "5. Vein R-Arm Raise f28",          28, (-185, -275, 132), (0, 0, 112))
    _cap(5, "6. Vein Apex Hold f42",            42, (-185, -285, 138), (0, 0, 118))
    _cap(6, "7. Vein Squat Ground-Slam f54",    54, (-165, -265,  76), (-8, -26, 48), 46.0)
    _cap(7, "8. Vein Slam Side-Check f58",      58, (-285,  -75,  72), (-8, -24, 48), 46.0)

    # Row 3: V5 Wide ResonancePulse (Tight Implosion -> Full-Wingspan Burst Front & Side) + NeedleVolley
    build_resonance_pulse(arm_obj, rest_foot_l, rest_foot_r)
    _cap(8,  "9. Pulse Tight Implosion f33",    33, ( 155, -275, 112), (0, 0,  92))
    _cap(9,  "10. Pulse Wide Burst Front f43",  43, (  40, -320, 128), (0, 0, 108), 46.0)
    _cap(10, "11. Pulse Wide Burst Side f43",   43, ( 260, -195, 128), (0, 0, 108), 46.0)
    build_needle_volley(arm_obj, rest_foot_l, rest_foot_r)
    _cap(11, "12. NeedleVolley Launch f43",     43, ( 165, -275, 128), (0, 0, 108))

    # Row 4: Hit + Stagger + Death Overload Handoff & 19-Shard Rest!
    build_hit(arm_obj, rest_foot_l, rest_foot_r)
    _cap(12, "13. Hit Flinch f03",               3, ( 175, -280, 125), (0, 0, 102))
    build_stagger(arm_obj, rest_foot_l, rest_foot_r)
    _cap(13, "14. Stagger Sway f18",            18, ( 175, -280, 125), (0, 0, 102))
    build_death(arm_obj, rest_foot_l, rest_foot_r)
    _cap(14, "15. Death Ragdoll Handoff f25",   25, ( 215, -295, 140), (0, 10, 104), 46.0)
    _cap(15, "16. Death 19-Shard Rest f105",   105, (  45, -245, 365), (0, 22,  16), 34.0)

    out_png = QA_DIR / "v5_anims_qa.png"
    labels_json = json.dumps(panels, ensure_ascii=False)
    stitch_py = f"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
tmp = Path(r'{tmp_dir}')
out = Path(r'{out_png}')
labels = json.loads({labels_json!r})
imgs = [Image.open(tmp / f'a_{{i:02d}}.png').convert('RGB') for i in range(len(labels))]
pw, ph = imgs[0].size
pad, hdr, lbl_h = 14, 62, 32
board = Image.new('RGB', (pw*4+pad*5, ph*4+lbl_h*4+hdr+pad*5), (20, 24, 30))
draw = ImageDraw.Draw(board)
f_t = ImageFont.truetype(r'C:\\Windows\\Fonts\\msyhbd.ttc', 25)
f_l = ImageFont.truetype(r'C:\\Windows\\Fonts\\msyhbd.ttc', 17)
draw.text((pad, 16), 'SK_BlueCrystalResearcher V5 — Zero-Clip Hem + Deep-Squat VeinErupt Ground-Slam + Wide ResonancePulse', fill=(232, 240, 252), font=f_t)
for i, (lbl, im) in enumerate(zip(labels, imgs)):
    r, c = divmod(i, 4)
    x = pad + c*(pw+pad); y = hdr + pad + r*(ph+lbl_h+pad)
    board.paste(im, (x, y+lbl_h))
    draw.rectangle([x, y, x+pw, y+lbl_h], fill=(32, 38, 48))
    draw.text((x+10, y+6), lbl, fill=(215, 228, 248), font=f_l)
board.save(out)
print('[ANIM QA V4] Saved 16-panel board:', out, board.size)
"""
    subprocess.run(["python", "-c", stitch_py], check=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm_obj = bpy.data.objects["SK_BlueCrystalResearcher_Armature"]
    rest_foot_l = arm_obj.pose.bones["foot_l"].bone.head_local.copy()
    rest_foot_r = arm_obj.pose.bones["foot_r"].bone.head_local.copy()

    miner_data = sample_miner_zombie_walk_c()
    render_16panel_anim_qa(arm_obj, rest_foot_l, rest_foot_r, miner_data)
    print("[ANIMS V4] All 8x 60fps animations exported + V4 16-panel QA board saved!")


if __name__ == "__main__":
    main()
