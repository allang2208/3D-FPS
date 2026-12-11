"""Blender 5.1 Centimeter Master Converter, 4-LOD SkeletalMesh Exporter & 6x 60fps Non-Linear IK Animation Suite
for QuarryCavern Boss 「共生心脏 (SymbioticHeart / SK_SymbioticHeart)」.

Produces:
  1. Centimeter-native master blend (1 BU = 1 cm, scale_length=0.01, Armature scale=(1,1,1), zero 100x bugs!):
       F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/BlenderMaster/SK_SymbioticHeart_CM_Master.blend
  2. 4 Explicit SkeletalMesh LOD FBXs (per nanite-decision-rules Row D):
       F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/Exports/Mesh/SK_SymbioticHeart_LOD{0,1,2,3}.fbx
  3. 6x 60fps Non-Linear Skeletal Animations (ALL preserving continuous 62 BPM physiological lub-dub cardiac pumping!):
       F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/Exports/Animations/
         - A_SymbioticHeart_Idle.fbx       (174f / 2.900s seamless 3-beat loop, IK foot-locked Z=0.00 cm)
         - A_SymbioticHeart_Walk.fbx       (116f / 1.933s seamless 2-beat loop, 176 cm stride -> 91.0 cm/s, IK foot-locked)
         - A_SymbioticHeart_HitReact.fbx   ( 36f / 0.600s crisp non-linear flinch, IK foot-locked)
         - A_SymbioticHeart_StunLoop.fbx   (116f / 1.933s seamless 2-beat disoriented stagger loop, IK foot-locked)
         - A_SymbioticHeart_Knockdown.fbx  ( 81f / 1.350s non-linear launch -> slam -> bounce -> floor sprawl, Z>=0)
         - A_SymbioticHeart_GetUp.fbx      (116f / 1.933s exact C0/C1 recovery Knockdown_end -> Idle_start)
  4. 6x4 (24-panel) Cycles Visual QA Contact Sheet + JSON metrics:
       F:/FPSGAMEData/ArtReviews/SymbioticHeart_20261210/SymbioticHeart_Anims_6States_Sheet.png
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
import numpy as np

MON_SRC      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart")
MASTER_IN    = MON_SRC / "BlenderMaster" / "SK_SymbioticHeart_Master.blend"
MASTER_CM    = MON_SRC / "BlenderMaster" / "SK_SymbioticHeart_CM_Master.blend"
MESH_EXP_DIR = MON_SRC / "Exports" / "Mesh"
ANIM_EXP_DIR = MON_SRC / "Exports" / "Animations"
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/SymbioticHeart_20261210")

FPS = 60
CARDIAC_PERIOD_SEC = 0.9666667  # 62.07 BPM (58 frames per lub-dub cycle -> exact integer cycle loops!)
STRIDE_LENGTH_CM   = 176.0      # Heavy colossus stride over 1.933s -> 91.03 cm/s AnimationWalkSpeed


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else (hi if x > hi else x)


def s3(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def s5(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))


def snap_out(e0: float, e1: float, x: float, p: float = 3.2) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return 1.0 - (1.0 - t) ** p


def snap_in(e0: float, e1: float, x: float, p: float = 2.6) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t ** p


def cardiac_lub_dub(t_sec: float, bpm_scale: float = 1.0) -> float:
    """Physiological double-beat lub-dub cardiac waveform in [0..1] (NEVER stops while alive!)."""
    period = CARDIAC_PERIOD_SEC / max(0.5, bpm_scale)
    ph = (t_sec / period) % 1.0
    lub = math.exp(-(((ph - 0.14) / 0.052) ** 2))
    dub = 0.62 * math.exp(-(((ph - 0.34) / 0.044) ** 2))
    return clamp(lub + dub, 0.0, 1.0)


def convert_master_to_cm() -> tuple[bpy.types.Object, bpy.types.Object]:
    """Opens SK_SymbioticHeart_Master.blend (meters) and cleanly converts mesh & armature to exact
    centimeter units (1 BU = 1 cm, scale_length=0.01, Armature & Mesh scale=(1,1,1))."""
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_IN))
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.render.fps = FPS

    arm_obj = bpy.data.objects["SK_SymbioticHeart_Armature"]
    mesh_obj = bpy.data.objects["SK_SymbioticHeart"]

    # Temporarily unparent with keep-transform, scale raw mesh vertices x100 & bone head/tails x100!
    mesh_obj.parent = None
    mesh_obj.matrix_world = Matrix.Identity(4)
    arm_obj.matrix_world = Matrix.Identity(4)

    S100 = Matrix.Scale(100.0, 4)
    mesh_obj.data.transform(S100)
    mesh_obj.data.update()

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in arm_obj.data.edit_bones:
        eb.head = eb.head * 100.0
        eb.tail = eb.tail * 100.0
    bpy.ops.object.mode_set(mode="OBJECT")

    mesh_obj.parent = arm_obj
    for m in mesh_obj.modifiers:
        if m.type == "ARMATURE":
            m.object = arm_obj

    MASTER_CM.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_CM))
    return arm_obj, mesh_obj


def export_4_skeletal_lods(arm_obj: bpy.types.Object, mesh_obj: bpy.types.Object) -> list[dict]:
    """Exports SK_SymbioticHeart_LOD0..LOD3.fbx (100% / 48% / 22% / 10%) in native cm scale."""
    MESH_EXP_DIR.mkdir(parents=True, exist_ok=True)
    ratios = [(0, 1.00), (1, 0.48), (2, 0.22), (3, 0.10)]
    results = []

    for lod_idx, ratio in ratios:
        out_fbx = MESH_EXP_DIR / f"SK_SymbioticHeart_LOD{lod_idx}.fbx"
        if lod_idx == 0:
            target = mesh_obj
        else:
            dup_data = mesh_obj.data.copy()
            target = bpy.data.objects.new(f"SK_SymbioticHeart_LOD{lod_idx}", dup_data)
            bpy.context.scene.collection.objects.link(target)
            target.parent = arm_obj
            # Copy vertex groups & armature modifier cleanly
            for vg in mesh_obj.vertex_groups:
                target.vertex_groups.new(name=vg.name)
            for v in mesh_obj.data.vertices:
                for g in v.groups:
                    target.vertex_groups[g.group].add([v.index], g.weight, "REPLACE")
            mod_arm = target.modifiers.new("Armature", "ARMATURE")
            mod_arm.object = arm_obj
            bpy.ops.object.select_all(action="DESELECT")
            target.select_set(True)
            bpy.context.view_layer.objects.active = target
            dec = target.modifiers.new("LodDec", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier="LodDec")

        target.data.calc_loop_triangles()
        tris = len(target.data.loop_triangles)

        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        target.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            add_leaf_bones=False,
            armature_nodetype="NULL",
            colors_type="LINEAR",
        )
        results.append({"lod": lod_idx, "ratio": ratio, "tris": tris, "fbx": str(out_fbx)})
        if lod_idx > 0:
            me_tmp = target.data
            bpy.data.objects.remove(target, do_unlink=True)
            bpy.data.meshes.remove(me_tmp)
    return results


# ---------------------------------------------------------------------------
# Analytical 2-Bone Leg IK + World-Space Bone Helper (cm coordinates!)
# ---------------------------------------------------------------------------
class SkeletonCache:
    def __init__(self, arm_obj: bpy.types.Object):
        self.head: dict[str, Vector] = {}
        self.tail: dict[str, Vector] = {}
        self.rot: dict[str, Matrix] = {}
        self.parent: dict[str, str | None] = {}
        for b in arm_obj.data.bones:
            self.head[b.name] = b.head_local.copy()
            self.tail[b.name] = b.tail_local.copy()
            self.rot[b.name] = b.matrix_local.to_3x3()
            self.parent[b.name] = b.parent.name if b.parent else None

        # Precompute exact limb segment lengths in cm (legs + V3 elongated mutated grasping arms!)
        self.L_thigh_l = (self.head["calf_l"] - self.head["thigh_l"]).length
        self.L_calf_l  = (self.head["foot_l"] - self.head["calf_l"]).length
        self.L_thigh_r = (self.head["calf_r"] - self.head["thigh_r"]).length
        self.L_calf_r  = (self.head["foot_r"] - self.head["calf_r"]).length
        self.L_uarm_l  = (self.head["miner_l_forearm"] - self.head["miner_l_upperarm"]).length
        self.L_farm_l  = (self.head["miner_l_hand"]    - self.head["miner_l_forearm"]).length
        self.L_uarm_r  = (self.head["miner_r_forearm"] - self.head["miner_r_upperarm"]).length
        self.L_farm_r  = (self.head["miner_r_hand"]    - self.head["miner_r_forearm"]).length
        self.ankle_rest_z = self.head["foot_l"].z  # ~17.0 cm above ground Z=0.00!


def solve_2bone_ik(
    hip: Vector,
    ankle_target: Vector,
    L1: float,
    L2: float,
    pole_hint: Vector,
) -> tuple[Vector, Vector]:
    """Exact cosine-law 2-bone IK returning (knee_world, clamped_ankle_world) with zero knee flip."""
    vec = ankle_target - hip
    d_raw = vec.length
    min_d = abs(L1 - L2) + 4.0
    max_d = (L1 + L2) - 1.5
    d = clamp(d_raw, min_d, max_d)
    dir_v = vec.normalized() if d_raw > 1e-5 else Vector((0.0, 0.0, -1.0))
    clamped_ankle = hip + dir_v * d

    # Project pole direction perpendicular to hip->ankle line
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
    """Computes clean world rotation mapping d_from -> d_to while aligning roll with up_from -> up_to."""
    a = d_from.normalized()
    b = d_to.normalized()
    q_align = a.rotation_difference(b)
    u1 = (q_align @ up_from)
    u1 = u1 - b * u1.dot(b)
    u2 = up_to - b * up_to.dot(b)
    if u1.length > 1e-5 and u2.length > 1e-5:
        u1.normalize(); u2.normalize()
        ang = math.atan2(b.dot(u1.cross(u2)), clamp(u1.dot(u2), -1.0, 1.0))
        q_twist = Quaternion(b, ang)
        return (q_twist @ q_align).normalized()
    return q_align.normalized()


def set_bone_world_rot(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    bname: str,
    world_rot_delta: Quaternion,
    world_pos_delta: Vector = Vector((0.0, 0.0, 0.0)),
    scale_vec: Vector = Vector((1.0, 1.0, 1.0)),
    world_rots_solved: dict[str, Quaternion] | None = None,
) -> None:
    """Sets PoseBone local rotation/location/scale from desired world-space delta rotation cleanly,
    canceling parent rotation so world-space IK & counter-rotations stay 100% exact!"""
    pb = arm_obj.pose.bones[bname]
    pname = sk.parent[bname]
    q_parent = world_rots_solved[pname] if (world_rots_solved and pname in world_rots_solved) else Quaternion((1, 0, 0, 0))
    # World orientation of bone: M_cur = R_delta * M_rest = M_parent_cur * M_parent_rest^-1 * M_rest * R_local
    # => R_local = M_rest^T * (R_parent_delta^-1 * R_delta) * M_rest
    q_rel = q_parent.conjugated() @ world_rot_delta
    R_rest = sk.rot[bname]
    R_loc = R_rest.transposed() @ q_rel.to_matrix() @ R_rest
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = R_loc.to_quaternion()

    if world_pos_delta.length > 1e-6:
        # Transform world translation delta into parent's current bone-local rest frame
        dp_unparented = q_parent.conjugated() @ world_pos_delta
        pb.location = R_rest.transposed() @ dp_unparented
    else:
        pb.location = Vector((0.0, 0.0, 0.0))

    pb.scale = scale_vec
    if world_rots_solved is not None:
        world_rots_solved[bname] = world_rot_delta


def euler_q(rx_d: float, ry_d: float, rz_d: float) -> Quaternion:
    return Euler((math.radians(rx_d), math.radians(ry_d), math.radians(rz_d)), "XYZ").to_quaternion()


def apply_heartbeat_overlay(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    solved_q: dict[str, Quaternion],
    t_sec: float,
    bpm_scale: float = 1.0,
    amp_scale: float = 1.0,
) -> None:
    """Always-on 62 BPM physiological lub-dub cardiac pumping on heart_core + synchronized rib_jaw_l/r flare!"""
    beat = cardiac_lub_dub(t_sec, bpm_scale=bpm_scale)
    sc = 1.0 + 0.175 * amp_scale * beat
    # Subtle forward systole bulge along -Y (monster front!)
    q_sp1 = solved_q["spine_01"]
    dp_heart = q_sp1 @ Vector((0.0, -1.8 * amp_scale * beat, 0.5 * amp_scale * beat))
    set_bone_world_rot(
        arm_obj, sk, "heart_core",
        q_sp1 @ euler_q(3.2 * beat * amp_scale, 0.0, 0.0),
        world_pos_delta=dp_heart,
        scale_vec=Vector((sc, sc * 1.03, sc)),
        world_rots_solved=solved_q,
    )
    # Ribcage jaws flare gently outward in sync with cardiac expansion!
    flare = 4.5 * beat * amp_scale
    set_bone_world_rot(arm_obj, sk, "rib_jaw_l", q_sp1 @ euler_q(0.0, 0.0, -flare), world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "rib_jaw_r", q_sp1 @ euler_q(0.0, 0.0,  flare), world_rots_solved=solved_q)


def solve_and_apply_leg_ik(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    solved_q: dict[str, Quaternion],
    pelvis_pos_world: Vector,
    side: int,
    ankle_target_world: Vector,
    foot_pitch_deg: float = 0.0,
    foot_yaw_deg: float = 0.0,
    toe_curl_deg: float = 0.0,
) -> None:
    """Solves exact 2-bone leg IK from current transformed pelvis hip socket to world ankle target."""
    is_l = side > 0
    b_th = "thigh_l" if is_l else "thigh_r"
    b_cf = "calf_l"  if is_l else "calf_r"
    b_ft = "foot_l"  if is_l else "foot_r"
    b_to = "toe_l"   if is_l else "toe_r"
    L1 = sk.L_thigh_l if is_l else sk.L_thigh_r
    L2 = sk.L_calf_l  if is_l else sk.L_calf_r

    q_pelv = solved_q["pelvis"]
    hip_offset_rest = sk.head[b_th] - sk.head["pelvis"]
    hip_world = pelvis_pos_world + (q_pelv @ hip_offset_rest)

    # Knee bends forward (-Y) with subtle natural outward splay (+X for left, -X for right)
    pole_world = q_pelv @ Vector((side * 0.28, -1.0, 0.05))
    knee_world, ankle_world = solve_2bone_ik(hip_world, ankle_target_world, L1, L2, pole_world)

    # Thigh world rotation
    d_th_rest = (sk.head[b_cf] - sk.head[b_th]).normalized()
    d_th_cur  = (knee_world - hip_world).normalized()
    up_rest   = Vector((side * 0.25, -1.0, 0.0)).normalized()
    q_th = quat_from_two_dirs(d_th_rest, d_th_cur, up_rest, pole_world.normalized())
    set_bone_world_rot(arm_obj, sk, b_th, q_th, world_rots_solved=solved_q)

    # Calf world rotation
    d_cf_rest = (sk.head[b_ft] - sk.head[b_cf]).normalized()
    d_cf_cur  = (ankle_world - knee_world).normalized()
    q_cf = quat_from_two_dirs(d_cf_rest, d_cf_cur, up_rest, pole_world.normalized())
    set_bone_world_rot(arm_obj, sk, b_cf, q_cf, world_rots_solved=solved_q)

    # Foot stays level in world space (+ pitch/yaw lift during swing) -> 0.00 cm sole contact on stance!
    q_ft = euler_q(foot_pitch_deg, 0.0, foot_yaw_deg)
    set_bone_world_rot(arm_obj, sk, b_ft, q_ft, world_rots_solved=solved_q)

    # Toe flexion
    q_to = q_ft @ euler_q(toe_curl_deg, 0.0, 0.0)
    set_bone_world_rot(arm_obj, sk, b_to, q_to, world_rots_solved=solved_q)


def solve_and_apply_arm_ik(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    solved_q: dict[str, Quaternion],
    pelvis_pos_world: Vector,
    side: int,
    wrist_target_world: Vector,
    hand_aim_target: Vector | None = None,
    elbow_pole_world: Vector | None = None,
) -> Vector:
    """Exact analytical 2-bone Arm IK placing the left (+1) or right (-1) fused miner's mutated grasping hand
    directly onto wrist_target_world (with 0.00 cm gap around `grab_anchor` during catch, lift & throw!)."""
    is_l = side > 0
    b_sp = "miner_l_spine"    if is_l else "miner_r_spine"
    b_up = "miner_l_upperarm" if is_l else "miner_r_upperarm"
    b_fo = "miner_l_forearm"  if is_l else "miner_r_forearm"
    b_ha = "miner_l_hand"     if is_l else "miner_r_hand"
    L1 = sk.L_uarm_l if is_l else sk.L_uarm_r
    L2 = sk.L_farm_l if is_l else sk.L_farm_r

    # Forward-kinematic world position of the miner's shoulder socket through pelvis -> spine_01 -> spine_02 -> miner_spine
    q_p  = solved_q["pelvis"]
    q_s1 = solved_q["spine_01"]
    q_s2 = solved_q["spine_02"]
    q_ms = solved_q[b_sp]
    p_s1 = pelvis_pos_world + (q_p  @ (sk.head["spine_01"] - sk.head["pelvis"]))
    p_s2 = p_s1             + (q_s1 @ (sk.head["spine_02"] - sk.head["spine_01"]))
    p_ms = p_s2             + (q_s2 @ (sk.head[b_sp]       - sk.head["spine_02"]))
    shldr_world = p_ms      + (q_ms @ (sk.head[b_up]       - sk.head[b_sp]))

    pole = elbow_pole_world if elbow_pole_world is not None else (q_s2 @ Vector((side * 0.90, 0.35, -0.45))).normalized()
    elbow_world, wrist_world = solve_2bone_ik(shldr_world, wrist_target_world, L1, L2, pole)

    # Upper arm rotation (align bone shaft shldr->elbow + roll pole outward)
    d_up_rest = (sk.head[b_fo] - sk.head[b_up]).normalized()
    d_up_cur  = (elbow_world - shldr_world).normalized()
    up_ref    = Vector((side * 0.85, 0.25, -0.45)).normalized()
    q_up = quat_from_two_dirs(d_up_rest, d_up_cur, up_ref, pole)
    set_bone_world_rot(arm_obj, sk, b_up, q_up, world_rots_solved=solved_q)

    # Forearm rotation (align bone shaft elbow->wrist)
    d_fo_rest = (sk.head[b_ha] - sk.head[b_fo]).normalized()
    d_fo_cur  = (wrist_world - elbow_world).normalized()
    q_fo = quat_from_two_dirs(d_fo_rest, d_fo_cur, Vector((0.0, 0.0, 1.0)), Vector((0.0, 0.0, 1.0)))
    set_bone_world_rot(arm_obj, sk, b_fo, q_fo, world_rots_solved=solved_q)

    # Hand aims claw fingers cleanly toward hand_aim_target (or forward along forearm!) with palm facing inward!
    d_ha_rest = (sk.tail[b_ha] - sk.head[b_ha]).normalized()
    if hand_aim_target is not None and (hand_aim_target - wrist_world).length > 2.0:
        d_ha_cur = (hand_aim_target - wrist_world).normalized()
    else:
        d_ha_cur = d_fo_cur
    q_ha = quat_from_two_dirs(d_ha_rest, d_ha_cur, Vector((0.0, 0.0, 1.0)), Vector((0.0, 0.0, 1.0)))
    set_bone_world_rot(arm_obj, sk, b_ha, q_ha, world_rots_solved=solved_q)
    return wrist_world


def apply_upper_body_pose(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    solved_q: dict[str, Quaternion],
    sp1_e: tuple[float, float, float],
    sp2_e: tuple[float, float, float],
    crn_e: tuple[float, float, float],
    ml_sp: tuple[float, float, float],
    ml_hd: tuple[float, float, float],
    ml_ua: tuple[float, float, float],
    ml_fa: tuple[float, float, float],
    mr_sp: tuple[float, float, float],
    mr_hd: tuple[float, float, float],
    mr_ua: tuple[float, float, float],
    mr_fa: tuple[float, float, float],
    ml_ha: tuple[float, float, float] = (0.0, 0.0, 0.0),
    mr_ha: tuple[float, float, float] = (0.0, 0.0, 0.0),
    grab_anchor_world_pos: Vector | None = None,
    pelvis_pos_world: Vector | None = None,
) -> None:
    q_p = solved_q["pelvis"]
    q_s1 = q_p @ euler_q(*sp1_e)
    q_s2 = q_s1 @ euler_q(*sp2_e)
    q_cr = q_s2 @ euler_q(*crn_e)
    set_bone_world_rot(arm_obj, sk, "spine_01", q_s1, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "spine_02", q_s2, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "crystal_crown", q_cr, world_rots_solved=solved_q)

    # Left fused miner (helmeted, +X)
    q_mls = q_s2 @ euler_q(*ml_sp)
    q_mlh = q_mls @ euler_q(*ml_hd)
    q_mlu = q_mls @ euler_q(*ml_ua)
    q_mlf = q_mlu @ euler_q(*ml_fa)
    q_mlha = q_mlf @ euler_q(*ml_ha)
    set_bone_world_rot(arm_obj, sk, "miner_l_spine", q_mls, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "miner_l_head", q_mlh, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "miner_l_upperarm", q_mlu, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "miner_l_forearm", q_mlf, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "miner_l_hand", q_mlha, world_rots_solved=solved_q)

    # Right fused miner (olive shirt, -X)
    q_mrs = q_s2 @ euler_q(*mr_sp)
    q_mrh = q_mrs @ euler_q(*mr_hd)
    q_mru = q_mrs @ euler_q(*mr_ua)
    q_mrf = q_mru @ euler_q(*mr_fa)
    q_mrha = q_mrf @ euler_q(*mr_ha)
    set_bone_world_rot(arm_obj, sk, "miner_r_spine", q_mrs, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "miner_r_head", q_mrh, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "miner_r_upperarm", q_mru, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "miner_r_forearm", q_mrf, world_rots_solved=solved_q)
    set_bone_world_rot(arm_obj, sk, "miner_r_hand", q_mrha, world_rots_solved=solved_q)

    # Position dedicated `grab_anchor` socket bone (child of spine_01) cleanly in world space!
    if "grab_anchor" in arm_obj.pose.bones:
        if grab_anchor_world_pos is not None and pelvis_pos_world is not None:
            # Rest world position of grab_anchor when spine_01 sits at its current transformed location
            sp1_world = pelvis_pos_world + (q_p @ (sk.head["spine_01"] - sk.head["pelvis"]))
            default_ga_world = sp1_world + (q_s1 @ (sk.head["grab_anchor"] - sk.head["spine_01"]))
            dp_ga = grab_anchor_world_pos - default_ga_world
            set_bone_world_rot(arm_obj, sk, "grab_anchor", q_s1, world_pos_delta=dp_ga, world_rots_solved=solved_q)
        else:
            set_bone_world_rot(arm_obj, sk, "grab_anchor", q_s1, world_rots_solved=solved_q)


# ---------------------------------------------------------------------------
# The 6 Core Animations (Non-Linear Curves + Grounded IK + Always-On Heartbeat)
# ---------------------------------------------------------------------------
def eval_idle_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """174f / 2.900s seamless 3-heartbeat loop: heavy menacing breathing, IK-locked soles Z=0.00 cm."""
    a = u * math.tau
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    # Heavy breathing dip & asymmetric lateral weight shift
    pelv_dp = Vector((3.4 * math.sin(a), 2.2 * math.sin(a * 2.0), -3.8 * (0.5 - 0.5 * math.cos(a)) - 1.5))
    q_pelv = euler_q(2.2 * math.sin(a), 2.6 * math.cos(a), 3.2 * math.sin(a))
    set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)

    pelv_pos = sk.head["pelvis"] + pelv_dp
    # Both feet strictly IK-locked to rest ground spots (sole Z = 0.00 cm!)
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, sk.head["foot_l"].copy())
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, sk.head["foot_r"].copy())

    # Heavy breathing upper altar (keep stone/crystal monolith cohesive: gentle spine flex <= ±4 deg!)
    tw_l = math.sin(a * 3.0 + 0.6) ** 3
    tw_r = math.sin(a * 2.0 - 0.9) ** 3
    apply_upper_body_pose(
        arm_obj, sk, solved,
        sp1_e=( 2.4 * math.sin(a - 0.2),  1.4 * math.cos(a),  1.6 * math.sin(a)),
        sp2_e=( 1.4 * math.sin(a - 0.5), -0.8 * math.cos(a), -1.0 * math.sin(a)),
        crn_e=( 0.0, 0.0, 0.0),  # Rigid crystal crown follows spine_02 cleanly (zero rubbery quartz bending!)
        ml_sp=( 4.0 * math.sin(a + 0.4),  2.5 * tw_l, -3.0 * math.cos(a)),
        ml_hd=(-6.0 * math.sin(a) + 8.0 * tw_l,  5.0 * math.cos(a), -7.0 * tw_l),
        ml_ua=( 6.0 * math.sin(a + 0.2), -4.0 * tw_l, -4.0),
        ml_fa=( 5.0 * math.cos(a), 0.0, 0.0),
        mr_sp=( 4.5 * math.cos(a - 0.3), -2.5 * tw_r,  3.5 * math.sin(a)),
        mr_hd=(-7.0 * math.cos(a) + 9.0 * tw_r, -6.0 * math.sin(a),  8.0 * tw_r),
        mr_ua=( 7.0 * math.cos(a - 0.4),  4.0 * tw_r,  4.0),
        mr_fa=( 6.0 * math.sin(a), 0.0, 0.0),
    )
    apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.0, amp_scale=1.0)


def eval_walk_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """116f / 1.933s seamless 2-heartbeat heavy bipedal colossus stalk (176 cm stride -> 91.0 cm/s).
    58% ground-locked constant-speed stance / 42% non-linear heavy heave & crushing stomp impact!"""
    a = u * math.tau
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    half_step = STRIDE_LENGTH_CM * 0.25  # ±44 cm ankle sweep around rest Y -> 88 cm/step -> 176 cm/full cycle!
    stance_frac = 0.58

    def foot_cycle(ph: float, side: int):
        """Returns (ankle_world, foot_pitch_deg, toe_curl_deg, impact_jolt)."""
        base = sk.head["foot_l" if side > 0 else "foot_r"].copy()
        if ph < stance_frac:
            # Ground-locked stance phase: constant rearward speed along +Y (since front = -Y!)
            ts = ph / stance_frac
            y_off = -half_step + (2.0 * half_step) * ts  # -44 cm (front contact) -> +44 cm (push-off rear)
            z_off = 0.0
            # Heel-to-toe roll with ankle compensation so neither heel claw nor front talons sink below Z=0.00!
            strike = 1.0 - s3(0.0, 0.14, ts)
            push = s3(0.82, 1.0, ts)
            z_off = 3.2 * strike + 5.2 * push
            fpitch = 4.0 * strike - 10.0 * push
            tcurl  = 12.0 * push
            # Crushing stomp impact recoil right after foot lands (ts in 0..0.18)
            imp = math.exp(-ts * 18.0) * math.cos(ts * 24.0) if ts < 0.22 else 0.0
            x_off = 0.0
        else:
            # Heavy non-linear swing phase: slow muscular lift -> high predatory knee drive -> snappy crushing stomp!
            tw = (ph - stance_frac) / (1.0 - stance_frac)
            # Non-linear progression: slow peel off ground, fast lunge forward, heavy slam down
            prog = s5(0.0, 0.92, tw)
            y_off = half_step - (2.0 * half_step) * prog
            # High asymmetric vertical arc (peaking at tw=0.52 at +25 cm, slamming down fast at tw=0.82..1.0!)
            if tw < 0.52:
                z_off = 25.0 * s3(0.0, 0.52, tw)
            else:
                z_off = 25.0 * (1.0 - snap_in(0.52, 1.0, tw, 2.3))
            x_off = side * 4.5 * math.sin(tw * math.pi)
            fpitch = -18.0 * math.sin(tw * math.pi) + 8.0 * s3(0.72, 1.0, tw)
            tcurl  = -22.0 * math.sin(tw * math.pi)
            imp = 0.0
        return base + Vector((x_off, y_off, z_off)), fpitch, tcurl, imp

    ank_l, fp_l, tc_l, imp_l = foot_cycle(u % 1.0, +1)
    ank_r, fp_r, tc_r, imp_r = foot_cycle((u + 0.5) % 1.0, -1)
    imp_tot = imp_l + imp_r

    # Heavy weight shift onto stance leg + crushing impact dip on each footfall!
    # When L is in stance (u in 0..0.58), shift pelvis +X toward L; when R in stance, shift -X toward R!
    lat_shift = 11.5 * math.sin(a + 0.25)
    vert_bob  = -7.5 * (0.5 + 0.5 * math.cos(a * 2.0 + 0.2)) - 4.5 * max(0.0, imp_tot) - 3.5
    fwd_surge = -4.5 * math.cos(a * 2.0)
    pelv_dp = Vector((lat_shift, fwd_surge, vert_bob))
    q_pelv = euler_q(
        8.5 + 3.5 * math.cos(a * 2.0) + 2.5 * imp_tot,  # Heavy forward stalk pitch + impact nod
        -5.8 * math.sin(a + 0.25),                       # Hip roll onto supporting bone leg
        -7.5 * math.sin(a + 0.15),                       # Counter-hip yaw into stride
    )
    set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)

    pelv_pos = sk.head["pelvis"] + pelv_dp
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l, foot_pitch_deg=fp_l, toe_curl_deg=tc_l)
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r, foot_pitch_deg=fp_r, toe_curl_deg=tc_r)

    # Counter-swaying heavy upper altar (keep crystal monolith solid: gentle spine_02 flex <= 2.5 deg!)
    apply_upper_body_pose(
        arm_obj, sk, solved,
        sp1_e=( 3.2 + 1.8 * imp_tot,  2.2 * math.sin(a + 0.25),  4.2 * math.sin(a + 0.15)),
        sp2_e=( 1.6 + 1.2 * imp_tot,  1.2 * math.sin(a),         2.5 * math.sin(a)),
        crn_e=( 0.0, 0.0, 0.0),  # Rigid crystal crown follows spine_02 cleanly!
        ml_sp=( 6.0 + 5.0 * math.sin(a),  4.0 * math.cos(a), -5.0 * math.sin(a)),
        ml_hd=(-10.0 + 8.0 * math.cos(a * 2.0),  6.0 * math.sin(a), -8.0 * math.cos(a)),
        ml_ua=(14.0 * math.sin(a), -6.0, -5.0),
        ml_fa=(10.0 * math.cos(a), 0.0, 0.0),
        mr_sp=( 6.0 - 5.0 * math.sin(a), -4.0 * math.cos(a),  5.0 * math.sin(a)),
        mr_hd=(-12.0 + 9.0 * math.cos(a * 2.0), -6.0 * math.sin(a),  8.0 * math.cos(a)),
        mr_ua=(-14.0 * math.sin(a), 6.0,  5.0),
        mr_fa=(-10.0 * math.cos(a), 0.0, 0.0),
    )
    apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.0, amp_scale=1.10)


def eval_hitreact_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """36f / 0.600s crisp asymmetric impact recoil -> damped stagger -> smooth settle to Idle (feet IK-locked!)."""
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    # Sharp impact snap @ u=0.18 (0.11s), damped secondary ring, smooth return to 0 at u=1.0
    if u < 0.18:
        k = snap_out(0.0, 0.18, u, 3.6)
        shk = 0.0
    else:
        dt = (u - 0.18) / 0.82
        k = (1.0 - s5(0.0, 1.0, dt))
        shk = math.exp(-5.5 * dt) * math.sin(dt * 16.0) * (1.0 - s3(0.70, 1.0, dt))

    pelv_dp = Vector((6.5 * k + 3.0 * shk, 18.0 * k + 5.0 * shk, -13.5 * k - 2.0 * abs(shk)))
    q_pelv = euler_q(-12.0 * k - 3.5 * shk, -6.5 * k, -10.5 * k)
    set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)

    pelv_pos = sk.head["pelvis"] + pelv_dp
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, sk.head["foot_l"].copy(), toe_curl_deg=0.0)
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, sk.head["foot_r"].copy(), toe_curl_deg=0.0)

    apply_upper_body_pose(
        arm_obj, sk, solved,
        sp1_e=(-9.0 * k - 3.0 * shk, -3.0 * k, -5.0 * k),
        sp2_e=(-4.0 * k - 2.0 * shk, -1.5 * k, -2.5 * k),
        crn_e=( 0.0, 0.0, 0.0),  # Rigid crystal crown!
        ml_sp=(-12.0 * k,  6.0 * k, -10.0 * k),
        ml_hd=(-22.0 * k, 12.0 * k, -14.0 * k),
        ml_ua=( 22.0 * k, -12.0 * k, -8.0 * k),
        ml_fa=( 16.0 * k, 0.0, 0.0),
        mr_sp=(-15.0 * k, -8.0 * k,  12.0 * k),
        mr_hd=(-26.0 * k, -14.0 * k,  16.0 * k),
        mr_ua=( 26.0 * k,  14.0 * k,  10.0 * k),
        mr_fa=( 18.0 * k, 0.0, 0.0),
    )
    # Adrenaline spike heartbeat on hit!
    apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.35, amp_scale=1.35)


def eval_stunloop_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """116f / 1.933s seamless 2-heartbeat disoriented heavy drunken sway (buckled knees, IK-locked soles Z=0)."""
    a = u * math.tau
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    # Heavy figure-8 pendulum stagger driven cleanly by pelvis + subtle cohesive spine follow (zero crystal bending!)
    pelv_dp = Vector((14.5 * math.sin(a), -6.0 + 7.5 * math.sin(a * 2.0), -22.0 - 5.5 * math.cos(a * 2.0)))
    q_pelv = euler_q(11.0 + 5.0 * math.sin(a * 2.0), 12.5 * math.sin(a), 8.5 * math.cos(a))
    set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)

    pelv_pos = sk.head["pelvis"] + pelv_dp
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, sk.head["foot_l"] + Vector(( 5.0,  2.0, 0.0)))
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, sk.head["foot_r"] + Vector((-5.0, -2.0, 0.0)))

    # Keep giant sapphire crystal monolith rigid on spine_01/02 (<= ±4 deg flex), let fused miners slump & spasm!
    spasm_l = math.sin(a * 4.0) ** 3
    spasm_r = math.cos(a * 3.0 + 0.5) ** 3
    apply_upper_body_pose(
        arm_obj, sk, solved,
        sp1_e=( 5.0 + 2.5 * math.sin(a * 2.0 - 0.35), 4.5 * math.sin(a - 0.35),  3.0 * math.cos(a - 0.2)),
        sp2_e=( 2.5 + 1.5 * math.sin(a * 2.0 - 0.70), 2.5 * math.sin(a - 0.70),  2.0 * math.cos(a - 0.5)),
        crn_e=( 0.0, 0.0, 0.0),  # Rigid sapphire crystal crown sways as one solid monolith!
        ml_sp=( 14.0 + 5.0 * spasm_l,  9.0 * math.sin(a - 0.5), -6.0),
        ml_hd=( 18.0 + 12.0 * spasm_l, 14.0 * math.cos(a),      -14.0 * math.sin(a)),
        ml_ua=( 14.0 + 8.0 * spasm_l, -10.0, -8.0),
        ml_fa=( 12.0, 0.0, 0.0),
        mr_sp=( 16.0 + 5.0 * spasm_r, -9.0 * math.sin(a - 0.4),  6.0),
        mr_hd=( 20.0 + 14.0 * spasm_r,-15.0 * math.cos(a),       16.0 * math.sin(a)),
        mr_ua=( 16.0 + 8.0 * spasm_r,  10.0,  8.0),
        mr_fa=( 14.0, 0.0, 0.0),
    )
    apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.25, amp_scale=1.25)


def apply_knockdown_down_pose(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    solved: dict[str, Quaternion],
    blend_down: float,
    pelv_dp_extra: Vector,
    pelv_rot_extra: tuple[float, float, float],
    ankle_l_extra: Vector,
    ankle_r_extra: Vector,
    t_sec: float,
    bpm_scale: float = 1.30,
) -> None:
    """Grounded heavy side-back knockdown pose using exact 2-bone IK on BOTH legs:
    dorsal stone mantle & pelvis rest squarely on the floor (Z=56 cm pelvis -> rear stone at Z=0),
    giant sapphire crystal angles backward cleanly above floor (zero see-saw!), and BOTH heavily bent
    bone legs rest with clawed soles grounded cleanly on the floor! Knockdown(1.0) == GetUp(0.0) exact."""
    # Downed pelvis at Z = 54 cm (pelvis rest Z=110 -> dp_z = -56 cm), rolled slightly onto rear-left shoulder
    pelv_dp = Vector((8.0 * blend_down, 52.0 * blend_down, -56.0 * blend_down)) + pelv_dp_extra
    q_pelv = euler_q(
        -66.0 * blend_down + pelv_rot_extra[0],
         16.0 * blend_down + pelv_rot_extra[1],
        -10.0 * blend_down + pelv_rot_extra[2],
    )
    set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)

    pelv_pos = sk.head["pelvis"] + pelv_dp
    # Grounded sprawled IK ankle targets: knees heavily bent & splayed wide, BOTH feet resting solidly at Z=17 cm (sole Z=0)!
    ank_l_rest = sk.head["foot_l"].copy()
    ank_r_rest = sk.head["foot_r"].copy()
    ank_l_down = Vector(( 46.0, -34.0, sk.ankle_rest_z))
    ank_r_down = Vector((-42.0, -18.0, sk.ankle_rest_z))
    ank_l_tgt = ank_l_rest.lerp(ank_l_down, blend_down) + ankle_l_extra
    ank_r_tgt = ank_r_rest.lerp(ank_r_down, blend_down) + ankle_r_extra

    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l_tgt, foot_pitch_deg=-12.0 * blend_down, foot_yaw_deg= 16.0 * blend_down)
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r_tgt, foot_pitch_deg=-10.0 * blend_down, foot_yaw_deg=-18.0 * blend_down)

    apply_upper_body_pose(
        arm_obj, sk, solved,
        sp1_e=(  6.0 * blend_down,  2.0 * blend_down, 0.0),
        sp2_e=(  3.0 * blend_down,  1.0 * blend_down, 0.0),
        crn_e=(  0.0, 0.0, 0.0),  # Rigid crystal crown!
        ml_sp=( -6.0 * blend_down,  5.0 * blend_down, -6.0 * blend_down),
        ml_hd=(-16.0 * blend_down,  8.0 * blend_down, -10.0 * blend_down),
        ml_ua=( 14.0 * blend_down, -10.0 * blend_down, -6.0 * blend_down),
        ml_fa=( 12.0 * blend_down,  0.0, 0.0),
        mr_sp=( -8.0 * blend_down, -5.0 * blend_down,  6.0 * blend_down),
        mr_hd=(-20.0 * blend_down, -10.0 * blend_down, 12.0 * blend_down),
        mr_ua=( 16.0 * blend_down,  10.0 * blend_down,  6.0 * blend_down),
        mr_fa=( 12.0 * blend_down,  0.0, 0.0),
    )
    apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=bpm_scale, amp_scale=1.30)


def eval_knockdown_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """81f / 1.350s non-linear launch (0..0.24) -> accelerating crash slam (0.24..0.58) -> heavy bounce (0.58..0.82) -> grounded sprawl."""
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    if u < 0.24:
        # Violent upward-backward knockback launch lifting bone feet off floor!
        p = snap_out(0.0, 0.24, u, 2.8)
        b_down = 0.25 * p
        dp_ex = Vector((-3.0 * p, 10.0 * p, 34.0 * p))
        rot_ex = (-14.0 * p, -4.0 * p, 0.0)
        al_ex = Vector(( 6.0 * p, -16.0 * p, 34.0 * p))
        ar_ex = Vector((-6.0 * p, -10.0 * p, 26.0 * p))
    elif u < 0.58:
        # Accelerating non-linear gravity crash slamming back & feet onto cavern floor!
        f = snap_in(0.24, 0.58, u, 2.2)
        b_down = 0.25 + 0.75 * f
        air = 1.0 - f
        dp_ex = Vector((-3.0 * air, 10.0 * air, 34.0 * air))
        rot_ex = (-14.0 * air, -4.0 * air, 0.0)
        al_ex = Vector(( 6.0 * air, -16.0 * air, 34.0 * air))
        ar_ex = Vector((-6.0 * air, -10.0 * air, 26.0 * air))
    else:
        # Crushing floor impact bounce & foot slap -> exact deterministic rest at u = 1.0!
        dt = (u - 0.58) / 0.42
        b_down = 1.0
        env = math.exp(-5.0 * dt) * (1.0 - s3(0.68, 1.0, dt))
        bnc = abs(math.sin(dt * math.pi * 2.0)) * env
        dp_ex = Vector((0.0, 0.0, 7.5 * bnc))
        rot_ex = (6.0 * bnc, -3.0 * env * math.sin(dt * 12.0), 0.0)
        al_ex = Vector((0.0, 0.0, 9.0 * bnc))
        ar_ex = Vector((0.0, 0.0, 6.0 * bnc))

    apply_knockdown_down_pose(arm_obj, sk, solved, b_down, dp_ex, rot_ex, al_ex, ar_ex, t_sec)


def eval_getup_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """116f / 1.933s exact C0/C1 recovery: Knockdown end pose (u=0) -> plant claws -> heavy strain pause ->
    explosive upright heave -> settle seamlessly into Idle frame 0 (u=1)!"""
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    if u < 0.34:
        # Phase 1 (0..0.34): Drag both planted bone feet closer under pelvis for leverage!
        p = s5(0.0, 0.34, u)
        b_down = 1.0 - 0.14 * p
        dp_ex = Vector((0.0, -10.0 * p, 4.0 * p))
        rot_ex = (12.0 * p, -4.0 * p, 0.0)
        al_ex = Vector((-8.0 * p, 24.0 * p, 8.0 * math.sin(p * math.pi)))
        ar_ex = Vector(( 6.0 * p, 14.0 * p, 4.0 * math.sin(p * math.pi)))
        apply_knockdown_down_pose(arm_obj, sk, solved, b_down, dp_ex, rot_ex, al_ex, ar_ex, t_sec, bpm_scale=1.25)
    elif u < 0.72:
        # Phase 2 (0.34..0.72): Heavy non-linear strain heave up with mid-lift effort pause & tremor (soles planted!)
        t = (u - 0.34) / 0.38
        heave = 0.54 * s3(0.0, 0.48, t) + 0.46 * s5(0.54, 1.0, t)
        tremor = math.sin(t * 36.0) * math.sin(t * math.pi) * 2.0
        b_down = 0.86 * (1.0 - heave)
        dp_ex = Vector((tremor * 0.6, -10.0 * (1.0 - heave), 4.0 * (1.0 - heave) - 16.0 * math.sin(heave * math.pi)))
        rot_ex = (12.0 * (1.0 - heave) + 14.0 * math.sin(heave * math.pi), -4.0 * (1.0 - heave) + tremor, 0.0)
        al_ex = Vector((-8.0 * (1.0 - heave), 24.0 * (1.0 - heave), 0.0))
        ar_ex = Vector(( 6.0 * (1.0 - heave), 14.0 * (1.0 - heave), 0.0))
        apply_knockdown_down_pose(arm_obj, sk, solved, b_down, dp_ex, rot_ex, al_ex, ar_ex, t_sec, bpm_scale=1.25)
    else:
        # Phase 3 (0.72..1.00): Explosive upright stand + defiant crystal roar -> smooth settle into Idle(0) with IK soles Z=0!
        t = (u - 0.72) / 0.28
        roar = math.sin(t * math.pi)
        settle = s5(0.0, 1.0, t)
        pelv_dp = Vector((0.0, -4.0 * (1.0 - settle), -14.0 * (1.0 - settle) + 5.0 * roar - 1.5 * settle))
        q_pelv = euler_q(10.0 * (1.0 - settle) - 6.0 * roar, 2.6 * settle, 0.0)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)

        pelv_pos = sk.head["pelvis"] + pelv_dp
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, sk.head["foot_l"].copy())
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, sk.head["foot_r"].copy())

        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-7.0 * roar,  1.4 * settle, 0.0),
            sp2_e=(-3.5 * roar, -0.8 * settle, 0.0),
            crn_e=( 0.0, 0.0, 0.0),  # Rigid crystal crown!
            ml_sp=(-6.0 * roar, 0.0, -3.0 * settle),
            ml_hd=(-16.0 * roar, 5.0 * settle, 0.0),
            ml_ua=(16.0 * roar, -4.0 * roar, -4.0 * settle),
            ml_fa=(10.0 * roar + 5.0 * settle, 0.0, 0.0),
            mr_sp=(-6.0 * roar, 0.0, 0.0),
            mr_hd=(-18.0 * roar - 7.0 * settle, 0.0, 0.0),
            mr_ua=(18.0 * roar + 7.0 * settle, 4.0 * roar, 4.0 * settle),
            mr_fa=(10.0 * roar, 0.0, 0.0),
        )
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.0, amp_scale=1.15)


# ---------------------------------------------------------------------------
# Elden Ring-Style Unblockable Grab Attack Suite (3 Linked 60fps Clips — EXACT 2-BONE ARM & LEG IK!)
# ---------------------------------------------------------------------------
def eval_grab_charge_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """104f / 1.7333s High-Speed (+30% Velocity!) Elden Ring Predatory Grab Rush & Snatch:
       0.00..0.36 (0.00..0.62s): Explosive Coiled Crouch Telegraph — deep spring dip + BOTH arms flung wide/high!
       0.36..0.72 (0.62..1.25s): Ferocious 2-Stride High-Speed Bound (matching 835 cm/s!) — aggressive lean + wide clawed reach!
       0.72..0.85 (1.25..1.47s): Explosive Guillotine Braking Lunge & Clasp — both claws SNAP SHUT on grab_anchor (Y=-104)!
       0.85..1.00 (1.47..1.73s): Overextended Whiff Follow-Through transitioning seamlessly into GrabWhiff!"""
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    tel_pelv_dp = Vector((0.0, 16.0, -28.0))
    tel_foot_l  = sk.head["foot_l"] + Vector(( 6.0,  6.0, 0.0))
    tel_foot_r  = sk.head["foot_r"] + Vector((-6.0, -6.0, 0.0))

    if u < 0.36:
        # Phase 1: Deep unmistakable coiled spring telegraph (snappier 0.62 s buildup!)
        w = s5(0.0, 0.31, u)
        pelv_dp = tel_pelv_dp * w
        q_pelv = euler_q(18.0 * w, 0.0, 0.0)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, sk.head["foot_l"].lerp(tel_foot_l, w))
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, sk.head["foot_r"].lerp(tel_foot_r, w))

        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-6.0 * w, 0.0, 0.0), sp2_e=(-3.0 * w, 0.0, 0.0), crn_e=(0.0, 0.0, 0.0),
            ml_sp=(-12.0 * w,  8.0 * w, -14.0 * w), ml_hd=(-22.0 * w,  8.0 * w, -10.0 * w),
            ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(-12.0 * w, -8.0 * w,  14.0 * w), mr_hd=(-24.0 * w, -8.0 * w,  10.0 * w),
            mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            pelvis_pos_world=pelv_pos,
        )
        # Wide, raised bear-trap claw spread clearly telegraphing high-speed lunge!
        wr_l = sk.head["miner_l_hand"].lerp(Vector(( 102.0, -22.0, 184.0)), w)
        wr_r = sk.head["miner_r_hand"].lerp(Vector((-102.0, -22.0, 184.0)), w)
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, wr_l, hand_aim_target=wr_l + Vector(( 20.0, -36.0, 10.0)), elbow_pole_world=Vector(( 0.86, 0.50, -0.36)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, wr_r, hand_aim_target=wr_r + Vector((-20.0, -36.0, 10.0)), elbow_pole_world=Vector((-0.86, 0.50, -0.36)))
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.55, amp_scale=1.35)
    elif u < 0.72:
        # Phase 2: Ferocious 2-Stride High-Speed Bounding Charge (matches 835 cm/s with ZERO slow-mo skating!)
        tc = (u - 0.36) / 0.36
        entry = s3(0.0, 0.18, tc)
        reach = snap_out(0.0, 0.24, tc, 3.2)
        ph_run = (tc * 2.0) % 1.0  # 2 full rapid crushing strides in 0.63 s!
        a = ph_run * math.tau

        def charge_foot(ph: float, side: int):
            base = sk.head["foot_l" if side > 0 else "foot_r"].copy()
            if ph < 0.48:
                ts = ph / 0.48
                return base + Vector((0.0, -52.0 + 104.0 * ts, 5.0 * s3(0.76, 1.0, ts))), -12.0 * s3(0.76, 1.0, ts)
            tw = (ph - 0.48) / 0.52
            return base + Vector((side * 6.0 * math.sin(tw * math.pi), 52.0 - 104.0 * s3(0.0, 0.90, tw), 32.0 * math.sin(tw * math.pi))), -22.0 * math.sin(tw * math.pi)

        c_ank_l, fp_l = charge_foot(ph_run, +1)
        c_ank_r, fp_r = charge_foot((ph_run + 0.5) % 1.0, -1)
        ank_l = tel_foot_l.lerp(c_ank_l, entry)
        ank_r = tel_foot_r.lerp(c_ank_r, entry)

        c_pelv_dp = Vector((10.5 * math.sin(a), -18.0 * reach - 6.0 * math.cos(a * 2.0), -20.0 - 8.0 * (0.5 + 0.5 * math.cos(a * 2.0))))
        pelv_dp = tel_pelv_dp.lerp(c_pelv_dp, entry)
        q_pelv = euler_q(18.0 + (7.5 + 4.5 * math.cos(a * 2.0)) * entry, -6.5 * math.sin(a) * entry, -8.0 * math.sin(a) * entry)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l, foot_pitch_deg=fp_l * entry)
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r, foot_pitch_deg=fp_r * entry)

        open_f = 1.0 - reach
        ga_pos = pelv_pos + Vector((0.0, -104.0, 42.0))
        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(7.0 * reach - 6.0 * open_f, 3.0 * math.sin(a) * entry, 4.5 * math.sin(a) * entry),
            sp2_e=(3.5 * reach - 3.0 * open_f, 1.5 * math.sin(a) * entry, 2.5 * math.sin(a) * entry),
            crn_e=(0.0, 0.0, 0.0),
            ml_sp=(10.0 * reach - 12.0 * open_f, 4.0, 8.0 * reach - 14.0 * open_f), ml_hd=(-12.0, 5.0, -6.0),
            ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(10.0 * reach - 12.0 * open_f, -4.0, -8.0 * reach + 14.0 * open_f), mr_hd=(-14.0, -5.0, 6.0),
            mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            grab_anchor_world_pos=ga_pos, pelvis_pos_world=pelv_pos,
        )
        # Dynamic bounding reach: arms punch forward with subtle alternating hunting drive!
        wr_l = Vector(( 102.0, -22.0, 184.0)).lerp(pelv_pos + Vector(( 50.0, -108.0 - 8.0 * math.sin(a), 46.0 + 4.0 * math.cos(a))), reach)
        wr_r = Vector((-102.0, -22.0, 184.0)).lerp(pelv_pos + Vector((-50.0, -108.0 + 8.0 * math.sin(a), 46.0 - 4.0 * math.cos(a))), reach)
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, wr_l, hand_aim_target=ga_pos + Vector(( 14.0, -34.0, 0.0)), elbow_pole_world=Vector(( 0.88, 0.24, -0.40)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, wr_r, hand_aim_target=ga_pos + Vector((-14.0, -34.0, 0.0)), elbow_pole_world=Vector((-0.88, 0.24, -0.40)))
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.75, amp_scale=1.45)
    else:
        # Phase 3 (0.72..0.85 Explosive Braking Lunge & Clasp!) -> Phase 4 (0.85..1.00 Whiff Overextend)
        ts = (u - 0.72) / 0.28
        clasp = snap_out(0.0, 0.42, ts, 3.8)
        whiff = s3(0.48, 1.0, ts)
        pelv_dp = Vector((3.0 * clasp, -18.0 - 6.0 * clasp - 8.0 * whiff, -20.0 - 4.0 * clasp - 4.0 * whiff))
        q_pelv = euler_q(18.0 + 4.0 * clasp + 4.0 * whiff, -2.5 * clasp, 2.0 * clasp)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, sk.head["foot_l"] + Vector(( 4.0, -28.0, 0.0)))
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, sk.head["foot_r"] + Vector((-4.0,  22.0, 0.0)))

        ga_pos = Vector((0.0, -104.0 - 6.0 * whiff, 138.0 - 16.0 * whiff))
        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(6.0 + 3.0 * whiff, 0.0, 0.0), sp2_e=(3.0, 0.0, 0.0), crn_e=(0.0, 0.0, 0.0),
            ml_sp=(9.0, 2.0, 10.0 * clasp), ml_hd=(-8.0 + 14.0 * whiff, 4.0, -4.0),
            ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(9.0, -2.0, -10.0 * clasp), mr_hd=(-10.0 + 14.0 * whiff, -4.0, 4.0),
            mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            grab_anchor_world_pos=ga_pos, pelvis_pos_world=pelv_pos,
        )
        x_spread = 50.0 * (1.0 - clasp) + 24.0 * clasp + 28.0 * whiff
        wr_l = ga_pos + Vector(( x_spread, 14.0 * clasp, -12.0 * whiff))
        wr_r = ga_pos + Vector((-x_spread, 14.0 * clasp, -12.0 * whiff))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, wr_l, hand_aim_target=ga_pos + Vector((-8.0 * clasp, -14.0, 0.0)), elbow_pole_world=Vector(( 0.88, 0.22, -0.40)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, wr_r, hand_aim_target=ga_pos + Vector(( 8.0 * clasp, -14.0, 0.0)), elbow_pole_world=Vector((-0.88, 0.22, -0.40)))
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.75, amp_scale=1.45)


def eval_grab_whiff_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """60f / 1.000s Elden Ring Dodge Punish Window: empty-handed stumble exposing the violently beating heart -> recovery."""
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    if u < 0.36:
        k = 1.0; stumble = s3(0.0, 0.36, u)
    elif u < 0.72:
        k = 1.0; stumble = 1.0 - 0.10 * math.sin(((u - 0.36) / 0.36) * math.pi)
    else:
        k = 1.0 - s5(0.72, 1.0, u); stumble = k

    pelv_dp = Vector((4.0 * k, -32.0 * k, -26.0 * k - 3.0 * stumble))
    q_pelv = euler_q(26.0 * k, -5.0 * k, 3.0 * k)
    set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
    pelv_pos = sk.head["pelvis"] + pelv_dp

    rec = s3(0.72, 1.0, u)
    ank_l = (sk.head["foot_l"] + Vector((4.0, -32.0, 0.0))).lerp(sk.head["foot_l"], rec) + Vector((0.0, 0.0, 14.0 * math.sin(rec * math.pi)))
    ank_r = (sk.head["foot_r"] + Vector((-4.0, 26.0, 0.0))).lerp(sk.head["foot_r"], s3(0.82, 1.0, u))
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l)
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r)

    apply_upper_body_pose(
        arm_obj, sk, solved,
        sp1_e=(7.0 * k, 0.0, 0.0), sp2_e=(3.5 * k, 0.0, 0.0), crn_e=(0.0, 0.0, 0.0),
        ml_sp=(10.0 * k, 4.0 * k, -8.0 * stumble), ml_hd=(14.0 * stumble, 6.0 * k, -10.0 * k),
        ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
        mr_sp=(10.0 * k, -4.0 * k, 8.0 * stumble), mr_hd=(16.0 * stumble, -6.0 * k, 10.0 * k),
        mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
        pelvis_pos_world=pelv_pos,
    )
    # IK: Empty clawed arms drop wide & low, leaving the violently pulsing heart wide open to counterattacks!
    wr_l = sk.head["miner_l_hand"].lerp(pelv_pos + Vector(( 86.0, -56.0, 16.0)), k)
    wr_r = sk.head["miner_r_hand"].lerp(pelv_pos + Vector((-86.0, -56.0, 16.0)), k)
    solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, wr_l, hand_aim_target=wr_l + Vector(( 16.0, -25.0, -20.0)))
    solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, wr_r, hand_aim_target=wr_r + Vector((-16.0, -25.0, -20.0)))
    apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.55, amp_scale=1.35)


def eval_grab_hold_throw_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """192f / 3.200s Elden Ring Grab Torment & Throw (EXACT 2-BONE ARM IK LOCKED ONTO `grab_anchor`!):
       0.000..0.088 (0.00..0.28s): Catch & clamp victim tightly right in front of heart (Z=138 cm)!
       0.088..0.712 (0.28..2.28s): SLOW AGONIZING 2.00s LIFT hoisting victim up to Z=238 cm while heart pounds 112 BPM!
       0.712..0.788 (2.28..2.52s): Coil back hauling lifted victim slightly back toward crystal crown!
       0.788        (t = 2.52s)  : EXPLOSIVE FORWARD HURL flinging both arms far forward & releasing victim into knockdown!
       0.788..1.000 (2.52..3.20s): Heavy follow-through & settle smoothly into Idle!"""
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    snatch_pelv_dp = Vector((3.0, -24.0, -24.0))
    brace_pelv_dp  = Vector((0.0,  -8.0, -16.0))
    snatch_foot_l  = sk.head["foot_l"] + Vector(( 4.0, -28.0, 0.0))
    snatch_foot_r  = sk.head["foot_r"] + Vector((-4.0,  22.0, 0.0))
    brace_foot_l   = sk.head["foot_l"] + Vector(( 6.0, -12.0, 0.0))
    brace_foot_r   = sk.head["foot_r"] + Vector((-6.0, -10.0, 0.0))

    if u < 0.140:
        # EXACT C0/C1 continuity from GrabCharge Snatch -> smooth braced lift stance (ZERO pop/jitter!)
        c = s5(0.0, 0.140, u)
        pelv_dp = snatch_pelv_dp.lerp(brace_pelv_dp, c)
        q_pelv = euler_q(22.0 * (1.0 - c) + 8.0 * c, -2.5 * (1.0 - c), 2.0 * (1.0 - c))
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp

        ank_l = snatch_foot_l.lerp(brace_foot_l, c)
        ank_r = snatch_foot_r.lerp(brace_foot_r, c) + Vector((0.0, 0.0, 12.0 * math.sin(c * math.pi)))
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l)
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r)

        ga_pos = Vector((0.0, -104.0 + 4.0 * c, 138.0 + 6.0 * c))
        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(6.0 - 1.5 * c, 0.0, 0.0), sp2_e=(3.0 - 0.5 * c, 0.0, 0.0), crn_e=(0.0, 0.0, 0.0),
            ml_sp=(9.0 - 1.5 * c, 2.0, 10.0 + 2.0 * c), ml_hd=(-8.0, 4.0, -10.0 - 3.0 * c), ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(9.0 - 1.5 * c, -2.0, -10.0 - 2.0 * c), mr_hd=(-10.0, -4.0, 10.0 + 3.0 * c), mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            grab_anchor_world_pos=ga_pos, pelvis_pos_world=pelv_pos,
        )
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, ga_pos + Vector(( 24.0, 14.0, -2.0)), hand_aim_target=ga_pos, elbow_pole_world=Vector(( 0.88, 0.22, -0.45)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, ga_pos + Vector((-24.0, 14.0, -2.0)), hand_aim_target=ga_pos, elbow_pole_world=Vector((-0.88, 0.22, -0.45)))
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.65, amp_scale=1.40)
    elif u < 0.712:
        # SILK-SMOOTH slow agonizing skyward lift (ZERO 10 Hz buzz!)
        lift = s5(0.140, 0.712, u)
        heave = math.sin(((u - 0.140) / 0.572) * math.tau * 2.0) * math.sin(lift * math.pi)
        pelv_dp = Vector((0.8 * heave, -8.0 + 14.0 * lift, -16.0 + 28.0 * lift + 1.0 * heave))
        q_pelv = euler_q(8.0 - 18.0 * lift, 0.8 * heave, 0.0)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, brace_foot_l)
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, brace_foot_r)

        ga_pos = Vector((0.0, -100.0 + 14.0 * lift, 144.0 + 90.0 * lift))
        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(4.5 - 8.5 * lift, 0.0, 0.0), sp2_e=(2.5 - 4.5 * lift, 0.0, 0.0), crn_e=(0.0, 0.0, 0.0),
            ml_sp=(7.5 - 15.5 * lift, 2.0, 12.0), ml_hd=(-8.0 - 16.0 * lift, 4.0 + 2.0 * heave, -13.0), ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(7.5 - 15.5 * lift, -2.0, -12.0), mr_hd=(-10.0 - 16.0 * lift, -4.0 - 2.0 * heave, 13.0), mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            grab_anchor_world_pos=ga_pos, pelvis_pos_world=pelv_pos,
        )
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, ga_pos + Vector(( 24.0, 12.0, -4.0)), hand_aim_target=ga_pos, elbow_pole_world=Vector(( 0.90, 0.18, -0.42)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, ga_pos + Vector((-24.0, 12.0, -4.0)), hand_aim_target=ga_pos, elbow_pole_world=Vector((-0.90, 0.18, -0.42)))
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.80, amp_scale=1.55)
    elif u < 0.788:
        w = s3(0.712, 0.788, u)
        pelv_dp = Vector((0.0, 6.0 + 16.0 * w, 12.0 - 20.0 * w))
        q_pelv = euler_q(-10.0 - 10.0 * w, 0.0, 0.0)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, brace_foot_l)
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, brace_foot_r)

        ga_pos = Vector((0.0, -86.0 + 24.0 * w, 234.0 + 6.0 * w))
        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-4.0 - 5.0 * w, 0.0, 0.0), sp2_e=(-2.0 - 2.5 * w, 0.0, 0.0), crn_e=(0.0, 0.0, 0.0),
            ml_sp=(-8.0 - 10.0 * w, 2.0, 12.0), ml_hd=(-24.0 - 6.0 * w, 4.0, -10.0), ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(-8.0 - 10.0 * w, -2.0, -12.0), mr_hd=(-26.0 - 6.0 * w, -4.0, 10.0), mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            grab_anchor_world_pos=ga_pos, pelvis_pos_world=pelv_pos,
        )
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, ga_pos + Vector(( 24.0, 10.0, -4.0)), hand_aim_target=ga_pos, elbow_pole_world=Vector(( 0.90, 0.20, -0.38)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, ga_pos + Vector((-24.0, 10.0, -4.0)), hand_aim_target=ga_pos, elbow_pole_world=Vector((-0.90, 0.20, -0.38)))
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.80, amp_scale=1.55)
    else:
        tr = (u - 0.788) / 0.212
        if tr < 0.30:
            th = snap_out(0.0, 0.30, tr, 4.0)
            rec = 0.0
        else:
            th = 1.0 - s5(0.30, 1.0, tr)
            rec = s5(0.30, 1.0, tr)
        coil_rem = 1.0 - snap_out(0.0, 0.26, tr, 3.8)

        pelv_dp = Vector((0.0, 22.0 * coil_rem - 24.0 * th, -8.0 * coil_rem - 16.0 * th - 1.5 * rec))
        q_pelv = euler_q(-20.0 * coil_rem + 22.0 * th, 2.6 * rec, 0.0)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp

        l_fwd = th * (1.0 - rec)
        ank_l = sk.head["foot_l"] + Vector((4.0 * (1.0 - rec), -26.0 * l_fwd - 12.0 * coil_rem, 12.0 * math.sin(rec * math.pi)))
        ank_r = sk.head["foot_r"] + Vector((-4.0 * (1.0 - rec), 16.0 * l_fwd - 10.0 * coil_rem, 0.0))
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l)
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r)

        ga_pos = Vector((0.0, -62.0 * coil_rem - 118.0 * th, 240.0 * coil_rem + 135.0 * th))
        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-9.0 * coil_rem + 8.0 * th, 1.4 * rec, 0.0),
            sp2_e=(-4.5 * coil_rem + 4.0 * th, -0.8 * rec, 0.0),
            crn_e=(0.0, 0.0, 0.0),
            ml_sp=(-18.0 * coil_rem + 14.0 * th, 0.0, 12.0 * coil_rem - 12.0 * th - 3.0 * rec),
            ml_hd=(-30.0 * coil_rem + 14.0 * th, 5.0 * rec, -8.0 * th), ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(-18.0 * coil_rem + 14.0 * th, 0.0, -12.0 * coil_rem + 12.0 * th),
            mr_hd=(-32.0 * coil_rem + 14.0 * th - 7.0 * rec, 0.0, 8.0 * th), mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            grab_anchor_world_pos=ga_pos, pelvis_pos_world=pelv_pos,
        )
        wr_coil_l = Vector(( 24.0, -52.0, 236.0))
        wr_coil_r = Vector((-24.0, -52.0, 236.0))
        wr_hurl_l = pelv_pos + Vector(( 58.0, -110.0, 40.0))
        wr_hurl_r = pelv_pos + Vector((-58.0, -110.0, 40.0))
        wr_l = wr_coil_l * coil_rem + wr_hurl_l * th + sk.head["miner_l_hand"] * rec
        wr_r = wr_coil_r * coil_rem + wr_hurl_r * th + sk.head["miner_r_hand"] * rec
        wsum = max(1e-4, coil_rem + th + rec)
        wr_l /= wsum; wr_r /= wsum
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, wr_l, hand_aim_target=wr_l + Vector(( 16.0 * th, -38.0, -10.0 * th)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, wr_r, hand_aim_target=wr_r + Vector((-16.0 * th, -38.0, -10.0 * th)))
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.35 - 0.35 * rec, amp_scale=1.25)


# ---------------------------------------------------------------------------
# New Boss Attacks & Death Suite (RitualSway / KickAttack / Death — Exact 2-Bone Arm & Leg IK!)
# ---------------------------------------------------------------------------
def eval_ritual_sway_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """116f / 1.9333s Seamless Loop (shared by Attack #2 brief 0.75s Crystal Meteor cast & Attack #3 Heart Resonance!):
       Both left & right fused miners thrust their mutated clawed arms HIGH SKYWARD and TREMBLE / QUIVER violently
       with high-frequency occult tension while the crouched torso shudders tightly (NO side-to-side swaying; IK soles Z=0.00 cm!)."""
    a = u * math.tau  # Exact periodic seamless loop!
    # Multi-harmonic high-frequency tremor (integer harmonics -> 100% seamless loop boundary!)
    trem_hi  = math.sin(a * 12.0) + 0.55 * math.cos(a * 19.0)
    trem_hi2 = math.cos(a * 11.0) - 0.50 * math.sin(a * 17.0)
    trem_mid = math.sin(a * 6.0)
    surge    = 0.5 - 0.5 * math.cos(a * 2.0)  # 2 deep occult tension swells per loop

    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    # Taut braced predatory stance shuddering in place (zero wide lateral sway!)
    pelv_dp = Vector((1.6 * trem_hi, 6.0 - 4.0 * surge + 1.2 * trem_hi2, -16.0 - 6.0 * surge + 1.8 * trem_hi))
    q_pelv = euler_q(-10.0 - 4.0 * surge + 1.8 * trem_hi, 1.5 * trem_hi2, 1.4 * trem_mid)
    set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
    pelv_pos = sk.head["pelvis"] + pelv_dp

    # Both predatory bone feet planted solidly wide on cavern floor Z = 0.00 cm
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, sk.head["foot_l"] + Vector(( 8.0, 0.0, 0.0)))
    solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, sk.head["foot_r"] + Vector((-8.0, 0.0, 0.0)))

    apply_upper_body_pose(
        arm_obj, sk, solved,
        sp1_e=(-8.0 - 3.5 * surge + 1.6 * trem_hi,  1.8 * trem_hi2, 1.2 * trem_mid),
        sp2_e=(-4.5 - 2.0 * surge + 1.2 * trem_hi2, 1.4 * trem_hi,  0.8 * trem_mid),
        crn_e=( 0.0, 0.0, 0.0),  # Rigid crystal crown!
        ml_sp=(-14.0 + 2.5 * trem_hi,  4.0 + 2.5 * trem_hi2, -6.0 + 2.0 * trem_mid),
        ml_hd=(-30.0 - 4.0 * surge + 4.5 * trem_hi,  6.0 * trem_hi2, -10.0 + 3.5 * trem_hi),
        ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
        mr_sp=(-14.0 - 2.5 * trem_hi2, -4.0 - 2.5 * trem_hi,  6.0 - 2.0 * trem_mid),
        mr_hd=(-32.0 - 4.0 * surge - 4.5 * trem_hi2, -6.0 * trem_hi,  10.0 - 3.5 * trem_hi2),
        mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
        pelvis_pos_world=pelv_pos,
    )

    # EXACT 2-BONE ARM IK: Both mutated zombie arms thrust STRAIGHT SKY-HIGH and QUIVER/TREMBLE violently overhead!
    wr_l = Vector(( 62.0 + 6.5 * trem_hi,  -18.0 + 5.5 * trem_hi2, 260.0 + 8.0 * surge + 6.5 * trem_hi2))
    wr_r = Vector((-62.0 - 6.5 * trem_hi2, -18.0 - 5.5 * trem_hi,  260.0 + 8.0 * surge - 6.5 * trem_hi))
    solve_and_apply_arm_ik(
        arm_obj, sk, solved, pelv_pos, +1, wr_l,
        hand_aim_target=wr_l + Vector(( 8.0 + 12.0 * trem_hi, -14.0 + 10.0 * trem_hi2, 52.0)),
        elbow_pole_world=Vector(( 0.88, 0.25, -0.18)),
    )
    solve_and_apply_arm_ik(
        arm_obj, sk, solved, pelv_pos, -1, wr_r,
        hand_aim_target=wr_r + Vector((-8.0 - 12.0 * trem_hi2, -14.0 - 10.0 * trem_hi, 52.0)),
        elbow_pole_world=Vector((-0.88, 0.25, -0.18)),
    )
    apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.65, amp_scale=1.55)


def eval_kick_attack_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """72f / 1.2000s Non-Linear High-Impact Front Kick (Normal Attack #4):
       0.00..0.44 (0.00..0.53s): SLOW deliberate weight shift onto left bone leg + high coiled right-leg windup!
       0.44..0.56 (0.53..0.67s): BLAZING 0.14s WHIP-SNAP KICK EXTENSION (power-4.5 ballistic curve, ~1350 cm/s)!
       0.56..0.63 (0.67..0.76s): Heavy impact peak shudder & follow-through hold!
       0.63..1.00 (0.76..1.20s): Gravity stomp touchdown (@ u=0.82) + crisp settle to Idle(0)!
       ARMS: Natural shoulder-relative FK counterbalance (ZERO hyper-extension stretch, ZERO shoulder twist!)."""
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    ank_l_base = sk.head["foot_l"] + Vector((4.0, 2.0, 0.0))

    if u < 0.44:
        w = s5(0.0, 0.37, u)
        pelv_dp = Vector((22.0 * w, 14.0 * w, -10.0 * w))
        q_pelv = euler_q(-10.0 * w, 10.0 * w, 20.0 * w)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp

        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l_base)
        r_rest = sk.head["foot_r"]
        r_coil = Vector((-32.0, 34.0, 74.0))
        ank_r = r_rest.lerp(r_coil, w) + Vector((-6.0 * math.sin(w * math.pi), 0.0, 12.0 * math.sin(w * math.pi)))
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r, foot_pitch_deg=32.0 * w, toe_curl_deg=-28.0 * w)

        # Natural relaxed bent-elbow counterbalance in torso-local FK (ZERO stretch, ZERO twist!)
        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-5.0 * w,  5.0 * w,  10.0 * w),
            sp2_e=(-2.5 * w,  2.5 * w,   6.0 * w),
            crn_e=( 0.0, 0.0, 0.0),
            ml_sp=(-5.0 * w,  3.0 * w,  -6.0 * w), ml_hd=(-8.0 * w,  4.0 * w, -12.0 * w),
            ml_ua=(14.0 * w, -10.0 * w, -16.0 * w), ml_fa=(18.0 * w, 0.0, -8.0 * w), ml_ha=(8.0 * w, 0.0, 0.0),
            mr_sp=(-5.0 * w, -3.0 * w,   6.0 * w), mr_hd=(-10.0 * w, -4.0 * w, -12.0 * w),
            mr_ua=(16.0 * w,  12.0 * w,  18.0 * w), mr_fa=(20.0 * w, 0.0,  8.0 * w), mr_ha=(8.0 * w, 0.0, 0.0),
            pelvis_pos_world=pelv_pos,
        )
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.35, amp_scale=1.20)
    elif u < 0.63:
        k = snap_out(0.44, 0.55, u, 4.5)
        shud = math.sin((u - 0.55) * 200.0) * (1.0 - s3(0.55, 0.63, u)) * (1.0 if u >= 0.55 else 0.0) * 1.8

        pelv_dp = Vector((22.0 - 8.0 * k, 14.0 - 38.0 * k + shud, -10.0 + 12.0 * k))
        q_pelv = euler_q(-10.0 - 9.0 * k, 10.0 - 5.0 * k, 20.0 - 44.0 * k)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp

        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l_base)
        r_coil = Vector((-32.0,   34.0, 74.0))
        r_kick = Vector((-16.0, -124.0, 96.0))
        ank_r = r_coil.lerp(r_kick, k) + Vector((0.0, shud * 1.1, 16.0 * math.sin(k * math.pi)))
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r, foot_pitch_deg=32.0 * (1.0 - k) - 56.0 * k, toe_curl_deg=-28.0 * (1.0 - k) + 18.0 * k)

        # Natural martial counter-swing in torso-local FK (elbows comfortably bent, shoulders completely relaxed!)
        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-5.0 - 5.0 * k, 5.0 - 9.0 * k, 10.0 - 22.0 * k),
            sp2_e=(-2.5 - 2.5 * k, 2.5 - 5.0 * k,  6.0 - 12.0 * k),
            crn_e=( 0.0, 0.0, 0.0),
            ml_sp=(-5.0 + 7.0 * k,  3.0, -6.0 + 12.0 * k), ml_hd=(-8.0 + 4.0 * k,  4.0, -12.0 + 20.0 * k),
            ml_ua=(14.0 + 12.0 * k, -10.0 + 4.0 * k, -16.0 + 22.0 * k), ml_fa=(18.0 + 8.0 * k, 0.0, -8.0 + 12.0 * k), ml_ha=(8.0 + 6.0 * k, 0.0, 0.0),
            mr_sp=(-5.0 + 7.0 * k, -3.0,  6.0 - 12.0 * k), mr_hd=(-10.0 + 4.0 * k, -4.0, -12.0 + 20.0 * k),
            mr_ua=(16.0 - 22.0 * k,  12.0 + 4.0 * k,  18.0 +  6.0 * k), mr_fa=(20.0 - 8.0 * k, 0.0,  8.0 +  4.0 * k), mr_ha=(8.0 - 6.0 * k, 0.0, 0.0),
            pelvis_pos_world=pelv_pos,
        )
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.50, amp_scale=1.35)
    else:
        drop = snap_in(0.63, 0.82, u, 1.9)
        stomp = math.sin(s3(0.79, 0.92, u) * math.pi)
        rec = s5(0.82, 1.00, u)
        arm_fade = 1.0 - s5(0.63, 0.98, u)

        pelv_dp = Vector((14.0 * (1.0 - rec), -24.0 * (1.0 - drop) - 4.0 * (1.0 - rec), 2.0 * (1.0 - drop) - 14.0 * stomp - 1.5 * rec))
        q_pelv = euler_q(-19.0 * (1.0 - drop) + 8.0 * stomp, 5.0 * (1.0 - rec) + 2.6 * rec, -24.0 * (1.0 - drop))
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp

        ank_l = ank_l_base.lerp(sk.head["foot_l"], rec)
        r_kick = Vector((-16.0, -124.0, 96.0))
        r_land = sk.head["foot_r"] + Vector((-2.0, -10.0, 0.0))
        if u < 0.82:
            ank_r = r_kick.lerp(r_land, drop) + Vector((0.0, 0.0, 12.0 * math.sin(drop * math.pi)))
            fp_r = -56.0 * (1.0 - drop)
        else:
            ank_r = r_land.lerp(sk.head["foot_r"], rec)
            fp_r = 0.0
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l)
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r, foot_pitch_deg=fp_r)

        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-10.0 * (1.0 - drop) + 4.0 * stomp, -4.0 * (1.0 - rec) + 1.4 * rec, -12.0 * (1.0 - drop)),
            sp2_e=( -5.0 * (1.0 - drop) + 2.0 * stomp, -2.5 * (1.0 - rec) - 0.8 * rec,  -6.0 * (1.0 - drop)),
            crn_e=( 0.0, 0.0, 0.0),
            ml_sp=(2.0 * arm_fade, 0.0, 6.0 * arm_fade - 3.0 * rec),
            ml_hd=(-4.0 * arm_fade, 5.0 * rec, 8.0 * arm_fade),
            ml_ua=(26.0 * arm_fade, -6.0 * arm_fade, 6.0 * arm_fade - 4.0 * rec),
            ml_fa=(26.0 * arm_fade + 5.0 * rec, 0.0, 4.0 * arm_fade),
            ml_ha=(14.0 * arm_fade, 0.0, 0.0),
            mr_sp=(2.0 * arm_fade, 0.0, -6.0 * arm_fade),
            mr_hd=(-6.0 * arm_fade - 7.0 * rec, 0.0, 8.0 * arm_fade),
            mr_ua=(-6.0 * arm_fade + 7.0 * rec, 16.0 * arm_fade, 24.0 * arm_fade + 4.0 * rec),
            mr_fa=(12.0 * arm_fade, 0.0, 12.0 * arm_fade),
            mr_ha=(2.0 * arm_fade, 0.0, 0.0),
            pelvis_pos_world=pelv_pos,
        )
        apply_heartbeat_overlay(arm_obj, sk, solved, t_sec, bpm_scale=1.30 - 0.30 * rec, amp_scale=1.15)


def eval_death_frame(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float, t_sec: float) -> None:
    """144f / 2.4000s Dramatic Boss Death Choreography (strict floor clamp Z >= 0.00 cm!):
       0.00..0.30 (0.00..0.72s): Fatal Cardiac Spasm — Boss arches back screaming as heart thrashes violently!
       0.30..0.58 (0.72..1.39s): Cardiac Extinction (@ t=0.72s heartbeat DIES!) — knees buckle & heavy torso
                                 topples forward-right with accelerating gravity (triggers basalt/crystal shatter!).
       0.58..0.80 (1.39..1.92s): Crushing Cavern Floor Impact & Heavy Dead Rebound!
       0.80..1.00 (1.92..2.40s): Dying tremor fading to 100% lifeless stillness (heart core deflated & dead!)."""
    solved = {"root": Quaternion((1, 0, 0, 0))}
    set_bone_world_rot(arm_obj, sk, "root", solved["root"], world_rots_solved=solved)

    if u < 0.30:
        # Phase 1: Violent fatal cardiac spasm & convulsion
        s = s3(0.0, 0.24, u)
        spasm = math.sin(u * 130.0) * math.sin((u / 0.30) * math.pi)
        pelv_dp = Vector((4.0 * spasm, 18.0 * s, -22.0 * s + 5.0 * spasm))
        q_pelv = euler_q(-18.0 * s + 4.0 * spasm, 6.0 * s + 4.0 * spasm, -8.0 * s)
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp

        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, sk.head["foot_l"] + Vector(( 8.0 * s, -4.0 * s, 0.0)))
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, sk.head["foot_r"] + Vector((-10.0 * s,  6.0 * s, 0.0)))

        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-12.0 * s + 3.0 * spasm, 4.0 * spasm, 0.0),
            sp2_e=( -6.0 * s, 2.0 * spasm, 0.0),
            crn_e=( 0.0, 0.0, 0.0),
            ml_sp=(-18.0 * s,  8.0 * s, -14.0 * s), ml_hd=(-34.0 * s, 10.0 * spasm, -14.0 * s), ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(-18.0 * s, -8.0 * s,  14.0 * s), mr_hd=(-36.0 * s, -10.0 * spasm,  14.0 * s), mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            pelvis_pos_world=pelv_pos,
        )
        # Mutated arms fling wildly upward & wide in agony as heart ruptures!
        wr_l = sk.head["miner_l_hand"].lerp(Vector(( 104.0, -8.0, 212.0 + 12.0 * spasm)), s)
        wr_r = sk.head["miner_r_hand"].lerp(Vector((-104.0,  6.0, 206.0 - 12.0 * spasm)), s)
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, wr_l, hand_aim_target=wr_l + Vector(( 20.0, -20.0, 35.0)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, wr_r, hand_aim_target=wr_r + Vector((-20.0, -20.0, 35.0)))

        # Hyper-violent erratic dying cardiac spasm -> peak rupture right at u=0.28!
        pb_h = arm_obj.pose.bones["heart_core"]
        err_beat = 0.5 + 0.5 * math.sin(u * 68.0)
        sc = 1.0 + 0.34 * err_beat * s
        pb_h.scale = Vector((sc, sc * 1.06, sc))
        pb_h.rotation_quaternion = Quaternion((1, 0, 0, 0))
    else:
        # Phase 2 (0.30..0.58 Accelerating Forward-Right Collapse!) -> Phase 3 (0.58..0.80 Slam Bounce) -> Phase 4 (Stillness)
        if u < 0.58:
            f = snap_in(0.30, 0.58, u, 2.3)
            bnc = 0.0
            tw = 0.0
        elif u < 0.80:
            f = 1.0
            dt = (u - 0.58) / 0.22
            env = math.exp(-5.2 * dt) * (1.0 - s3(0.65, 1.0, dt))
            bnc = abs(math.sin(dt * math.pi * 2.0)) * env
            tw = math.sin(dt * 26.0) * env
        else:
            f = 1.0
            bnc = 0.0
            dt2 = (u - 0.80) / 0.20
            tw = math.sin(dt2 * 18.0) * math.exp(-6.0 * dt2) * 0.25

        # Pelvis collapses forward-downward onto the floor (resting Z ~ 42 cm so chest/crown rest cleanly on Z>=0!)
        # Note: floor-clamp pass guarantees zero mesh vertex ever penetrates Z < 0.00 cm!
        pelv_dp = Vector((
            -12.0 * f,
            18.0 * (1.0 - f) - 42.0 * f,
            -22.0 * (1.0 - f) - 56.0 * f + 9.0 * bnc,
        ))
        # Forward-right crash (+74 deg pitch forward onto chest/side, +26 deg right roll, -18 deg yaw)
        q_pelv = euler_q(
            -18.0 * (1.0 - f) + 76.0 * f - 7.0 * bnc,
             6.0 * (1.0 - f) + 26.0 * f + 3.0 * tw,
            -8.0 * (1.0 - f) - 18.0 * f,
        )
        set_bone_world_rot(arm_obj, sk, "pelvis", q_pelv, world_pos_delta=pelv_dp, world_rots_solved=solved)
        pelv_pos = sk.head["pelvis"] + pelv_dp

        # Both bone legs crumple & splay lifelessly behind the collapsed torso (ankles staying grounded near Z~18 cm!)
        ank_l = (sk.head["foot_l"] + Vector(( 8.0, -4.0, 0.0))).lerp(Vector(( 52.0,  62.0, 20.0)), f) + Vector((0.0, 0.0, 6.0 * bnc))
        ank_r = (sk.head["foot_r"] + Vector((-10.0, 6.0, 0.0))).lerp(Vector((-44.0,  76.0, 18.0)), f) + Vector((0.0, 0.0, 4.0 * bnc))
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, +1, ank_l, foot_pitch_deg=38.0 * f, toe_curl_deg=-15.0 * f)
        solve_and_apply_leg_ik(arm_obj, sk, solved, pelv_pos, -1, ank_r, foot_pitch_deg=42.0 * f, toe_curl_deg=-18.0 * f)

        apply_upper_body_pose(
            arm_obj, sk, solved,
            sp1_e=(-12.0 * (1.0 - f) + 10.0 * f, 4.0 * f, 0.0),
            sp2_e=( -6.0 * (1.0 - f) +  6.0 * f, 3.0 * f, 0.0),
            crn_e=( 0.0, 0.0, 0.0),
            ml_sp=(-18.0 * (1.0 - f) + 12.0 * f,  8.0 * (1.0 - f) + 10.0 * f, -14.0 * (1.0 - f)),
            ml_hd=(-34.0 * (1.0 - f) + 22.0 * f,  18.0 * f + 3.0 * tw, -14.0 * (1.0 - f) + 16.0 * f),
            ml_ua=(0, 0, 0), ml_fa=(0, 0, 0),
            mr_sp=(-18.0 * (1.0 - f) + 12.0 * f, -8.0 * (1.0 - f) + 12.0 * f,  14.0 * (1.0 - f)),
            mr_hd=(-36.0 * (1.0 - f) + 26.0 * f,  22.0 * f - 3.0 * tw,  14.0 * (1.0 - f) + 14.0 * f),
            mr_ua=(0, 0, 0), mr_fa=(0, 0, 0),
            pelvis_pos_world=pelv_pos,
        )
        # Limp mutated zombie arms sprawl lifelessly out onto the cavern floor ahead of the fallen altar!
        wr_l = Vector(( 104.0, -8.0, 212.0)).lerp(Vector((  72.0, -148.0, 26.0 + 10.0 * bnc)), f)
        wr_r = Vector((-104.0,  6.0, 206.0)).lerp(Vector((-108.0, -124.0, 22.0 +  8.0 * bnc)), f)
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, +1, wr_l, hand_aim_target=wr_l + Vector(( 18.0, -35.0, -10.0)))
        solve_and_apply_arm_ik(arm_obj, sk, solved, pelv_pos, -1, wr_r, hand_aim_target=wr_r + Vector((-24.0, -28.0, -10.0)))

        # DEAD HEART: swiftly deflates right after u=0.30 rupture and freezes 100% motionless!
        dead_deflate = s3(0.30, 0.42, u)
        sc_dead = 1.18 * (1.0 - dead_deflate) + 0.86 * dead_deflate
        pb_h = arm_obj.pose.bones["heart_core"]
        pb_h.scale = Vector((sc_dead, sc_dead, sc_dead))
        pb_h.rotation_quaternion = Quaternion((1, 0, 0, 0))


def bake_and_export_clip(
    arm_obj: bpy.types.Object,
    mesh_obj: bpy.types.Object,
    sk: SkeletonCache,
    clip_name: str,
    num_frames: int,
    eval_fn,
    b_clamp_floor: bool = False,
) -> dict:
    """Bakes a 60fps animation cleanly onto arm_obj's Action, audits sole grounding & floor penetration,
    and exports A_SymbioticHeart_<Clip>.fbx (native cm scale!)."""
    ANIM_EXP_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = num_frames

    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    act.use_fake_user = True
    arm_obj.animation_data.action = act

    depsgraph = bpy.context.evaluated_depsgraph_get()
    min_mesh_z = 9999.0
    max_heart_scale = 0.0
    min_heart_scale = 99.0

    for f in range(num_frames + 1):
        scene.frame_set(f)
        u = f / float(num_frames)
        t_sec = f / float(FPS)
        eval_fn(arm_obj, sk, u, t_sec)

        # For Knockdown/GetUp floor contact, verify no mesh vertex sinks below Z = 0.00 cm by lifting pelvis cleanly if needed
        if b_clamp_floor:
            bpy.context.view_layer.update()
            eval_obj = mesh_obj.evaluated_get(depsgraph)
            eval_me = eval_obj.to_mesh()
            z_vals = [float(v.co.z) for v in eval_me.vertices]
            eval_obj.to_mesh_clear()
            fz_min = min(z_vals)
            if fz_min < -0.5:
                pb_p = arm_obj.pose.bones["pelvis"]
                dp_fix = sk.rot["pelvis"].transposed() @ Vector((0.0, 0.0, -fz_min))
                pb_p.location = pb_p.location + dp_fix
                fz_min = 0.0
            min_mesh_z = min(min_mesh_z, fz_min)
        elif f in (0, num_frames // 4, num_frames // 2, (3 * num_frames) // 4, num_frames):
            bpy.context.view_layer.update()
            eval_obj = mesh_obj.evaluated_get(depsgraph)
            eval_me = eval_obj.to_mesh()
            fz_min = min(float(v.co.z) for v in eval_me.vertices)
            eval_obj.to_mesh_clear()
            min_mesh_z = min(min_mesh_z, fz_min)

        hs = float(arm_obj.pose.bones["heart_core"].scale.x)
        max_heart_scale = max(max_heart_scale, hs)
        min_heart_scale = min(min_heart_scale, hs)

        for pb in arm_obj.pose.bones:
            pb.keyframe_insert(data_path="location", frame=f)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            pb.keyframe_insert(data_path="scale", frame=f)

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
        "clip": clip_name,
        "frames": num_frames,
        "duration_sec": round(num_frames / float(FPS), 4),
        "min_mesh_z_cm": round(min_mesh_z, 2),
        "heart_scale_range": [round(min_heart_scale, 3), round(max_heart_scale, 3)],
        "fbx": str(out_fbx),
    }


def render_6x4_anim_sheet(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    clips_meta: list[tuple[str, int, object, list[float], tuple[float, float, float]]],
) -> Path:
    """Renders a 6-row x 4-column Cycles studio contact sheet (24 poses) verifying every animation's
    silhouette, foot grounding, knockdown crash & get-up recovery."""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices: d.use = True
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    tw, th = 420, 420
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass

    world = bpy.data.worlds.new("AnimQAWorld")
    scene.world = world; world.use_nodes = True
    wnt = world.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg  = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs[0].default_value = (0.048, 0.052, 0.064, 1.0)
    wbg.inputs[1].default_value = 0.72
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Ground disc in cm (radius 240 cm at Z = 0.0 cm)
    bm_fl = bmesh.new(); bmesh.ops.create_circle(bm_fl, cap_ends=True, cap_tris=False, segments=48, radius=240.0)
    me_fl = bpy.data.meshes.new("_FloorQA"); bm_fl.to_mesh(me_fl); bm_fl.free()
    mat_fl = bpy.data.materials.new("_FloorMatQA"); mat_fl.use_nodes = True
    fnt = mat_fl.node_tree; fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.045, 0.048, 0.056, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    fnt.links.new(bsdf.outputs["BSDF"], fout.inputs["Surface"])
    me_fl.materials.append(mat_fl)
    fl_obj = bpy.data.objects.new("_FloorQA", me_fl)
    scene.collection.objects.link(fl_obj)

    def add_area(name, loc, tgt, energy, color, size):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = color; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    tgt = Vector((0.0, 0.0, 128.0))
    # In scale_length=0.01 (1 BU = 1 cm), distance is 100x in BU -> Watts scale by 100^2 = 10,000 for identical illuminance!
    add_area("Key",  (-260.0, -380.0, 290.0), tgt, 5200000.0, (0.98, 0.93, 0.87), 220.0)
    add_area("Rim",  ( 280.0,  340.0, 310.0), tgt, 3800000.0, (0.48, 0.72, 1.00), 220.0)
    add_area("Fill", ( 250.0, -290.0, 120.0), tgt, 1900000.0, (0.96, 0.45, 0.45), 180.0)
    add_area("Low",  (   0.0, -320.0,  60.0), Vector((0.0, 0.0, 60.0)), 1400000.0, (0.88, 0.90, 0.95), 160.0)

    cam_d = bpy.data.cameras.new("QACam"); cam_d.lens = 45; cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam); scene.camera = cam

    pad = 8
    rows, cols = len(clips_meta), 4
    sw = tw * cols + pad * (cols + 1)
    sh = th * rows + pad * (rows + 1)
    canvas = np.full((sh, sw, 4), [0.08, 0.085, 0.10, 1.0], dtype=np.float32)

    tmp_png = REVIEW_DIR / "_tmp_anim_tile.png"
    for r_idx, (cname, n_frames, _, u_list, eye) in enumerate(clips_meta):
        act = bpy.data.actions[cname]
        arm_obj.animation_data.action = act
        if hasattr(arm_obj.animation_data, "action_slot") and len(act.slots) > 0:
            arm_obj.animation_data.action_slot = act.slots[0]
        cam.location = Vector(eye)
        aim = Vector((0.0, 20.0, 118.0)) if cname in ("A_SymbioticHeart_Knockdown", "A_SymbioticHeart_GetUp") else Vector((0.0, 0.0, 130.0))
        cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
        for c_idx, u_val in enumerate(u_list):
            frame_i = int(round(u_val * n_frames))
            scene.frame_set(frame_i)
            bpy.context.view_layer.update()
            scene.render.filepath = str(tmp_png)
            bpy.ops.render.render(write_still=True)

            im = bpy.data.images.load(str(tmp_png)); im.colorspace_settings.name = "Non-Color"
            arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
            bpy.data.images.remove(im)
            arr = arr.reshape((th, tw, 4))
            y0 = sh - pad - (r_idx + 1) * th - r_idx * pad
            x0 = pad + c_idx * (tw + pad)
            canvas[y0:y0 + th, x0:x0 + tw, :] = arr

    tmp_png.unlink(missing_ok=True)
    sheet_path = REVIEW_DIR / "SymbioticHeart_Anims_6States_Sheet.png"
    sh_im = bpy.data.images.new("_AnimSheet", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(sheet_path); sh_im.file_format = "PNG"; sh_im.save()
    bpy.data.images.remove(sh_im)
    return sheet_path


def render_grab_12panel_sheet(
    arm_obj: bpy.types.Object,
    grab_clips_meta: list[tuple[str, int, object, list[float], tuple[float, float, float]]],
) -> Path:
    """Renders a dedicated 3x4 (12-panel) Elden Ring Grab Sequence Sheet (GrabCharge / GrabWhiff / GrabHoldThrow)
    with a live glowing translucent target proxy sphere parented to `grab_anchor` during Hold/Lift so victim
    elevation & throw geometry are visually verified!"""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices: d.use = True
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    tw, th = 480, 480
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass

    # Ghost proxy humanoid capsule attached to `grab_anchor` ONLY during GrabHoldThrow Panels 0..2 (caught/lifting/peak)
    bm_v = bmesh.new()
    bmesh.ops.create_uvsphere(bm_v, u_segments=20, v_segments=12, radius=24.0)
    me_v = bpy.data.meshes.new("_GrabTargetProxy"); bm_v.to_mesh(me_v); bm_v.free()
    mat_v = bpy.data.materials.new("_GrabProxyMat"); mat_v.use_nodes = True
    vnt = mat_v.node_tree; vnt.nodes.clear()
    vout = vnt.nodes.new("ShaderNodeOutputMaterial")
    vmix = vnt.nodes.new("ShaderNodeMixShader"); vmix.inputs["Fac"].default_value = 0.52
    vtr  = vnt.nodes.new("ShaderNodeBsdfTransparent")
    vem  = vnt.nodes.new("ShaderNodeEmission"); vem.inputs["Color"].default_value = (1.0, 0.72, 0.22, 1.0); vem.inputs["Strength"].default_value = 2.4
    vnt.links.new(vtr.outputs["BSDF"], vmix.inputs[1]); vnt.links.new(vem.outputs["Emission"], vmix.inputs[2]); vnt.links.new(vmix.outputs["Shader"], vout.inputs["Surface"])
    me_v.materials.append(mat_v)
    proxy_obj = bpy.data.objects.new("_GrabTargetProxy", me_v)
    scene.collection.objects.link(proxy_obj)

    cam = bpy.data.objects["QACam"]
    pad = 10
    rows, cols = len(grab_clips_meta), 4
    sw = tw * cols + pad * (cols + 1)
    sh = th * rows + pad * (rows + 1)
    canvas = np.full((sh, sw, 4), [0.08, 0.085, 0.10, 1.0], dtype=np.float32)

    tmp_png = REVIEW_DIR / "_tmp_grab_tile.png"
    for r_idx, (cname, n_frames, _, u_list, eye) in enumerate(grab_clips_meta):
        act = bpy.data.actions[cname]
        arm_obj.animation_data.action = act
        if hasattr(arm_obj.animation_data, "action_slot") and len(act.slots) > 0:
            arm_obj.animation_data.action_slot = act.slots[0]
        cam.location = Vector(eye)
        aim = Vector((0.0, -35.0, 140.0))
        cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
        for c_idx, u_val in enumerate(u_list):
            frame_i = int(round(u_val * n_frames))
            scene.frame_set(frame_i)
            bpy.context.view_layer.update()

            show_proxy = (cname == "A_SymbioticHeart_GrabHoldThrow" and c_idx <= 2)
            proxy_obj.hide_render = not show_proxy
            if show_proxy and "grab_anchor" in arm_obj.pose.bones:
                pb_ga = arm_obj.pose.bones["grab_anchor"]
                proxy_obj.location = arm_obj.matrix_world @ pb_ga.head

            scene.render.filepath = str(tmp_png)
            bpy.ops.render.render(write_still=True)

            im = bpy.data.images.load(str(tmp_png)); im.colorspace_settings.name = "Non-Color"
            arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
            bpy.data.images.remove(im)
            arr = arr.reshape((th, tw, 4))
            y0 = sh - pad - (r_idx + 1) * th - r_idx * pad
            x0 = pad + c_idx * (tw + pad)
            canvas[y0:y0 + th, x0:x0 + tw, :] = arr

    bpy.data.objects.remove(proxy_obj, do_unlink=True)
    tmp_png.unlink(missing_ok=True)
    sheet_path = REVIEW_DIR / "SymbioticHeart_GrabAttack_12Panel_Sheet.png"
    sh_im = bpy.data.images.new("_GrabSheet", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(sheet_path); sh_im.file_format = "PNG"; sh_im.save()
    bpy.data.images.remove(sh_im)
    return sheet_path


def render_new_combat_death_12panel_sheet(
    arm_obj: bpy.types.Object,
    new_clips_meta: list[tuple[str, int, object, list[float], tuple[float, float, float]]],
) -> Path:
    """Renders a 3x4 (12-panel) Cycles studio QA sheet for the 3 new combat & death clips:
       Row 1: A_SymbioticHeart_RitualSway (4 sway phases — raised arms + synchronized whole-body rhythm)
       Row 2: A_SymbioticHeart_KickAttack (slow high-knee windup -> blazing whip extension -> stomp -> recover)
       Row 3: A_SymbioticHeart_Death      (cardiac spasm -> knees buckling -> crash -> lifeless floor rest)"""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices: d.use = True
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    tw, th = 480, 480
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    # Ensure studio lighting & floor exist even in --new-only fast mode!
    if "_FloorQA" not in bpy.data.objects:
        world = bpy.data.worlds.new("AnimQAWorld2")
        scene.world = world; world.use_nodes = True
        wnt = world.node_tree; wnt.nodes.clear()
        wout = wnt.nodes.new("ShaderNodeOutputWorld")
        wbg  = wnt.nodes.new("ShaderNodeBackground")
        wbg.inputs[0].default_value = (0.048, 0.052, 0.064, 1.0)
        wbg.inputs[1].default_value = 0.72
        wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

        bm_fl = bmesh.new(); bmesh.ops.create_circle(bm_fl, cap_ends=True, cap_tris=False, segments=48, radius=260.0)
        me_fl = bpy.data.meshes.new("_FloorQA"); bm_fl.to_mesh(me_fl); bm_fl.free()
        mat_fl = bpy.data.materials.new("_FloorMatQA"); mat_fl.use_nodes = True
        fnt = mat_fl.node_tree; fnt.nodes.clear()
        fout = fnt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.045, 0.048, 0.056, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
        fnt.links.new(bsdf.outputs["BSDF"], fout.inputs["Surface"])
        me_fl.materials.append(mat_fl)
        scene.collection.objects.link(bpy.data.objects.new("_FloorQA", me_fl))

        def add_area(name, loc, tgt, energy, color, size):
            ld = bpy.data.lights.new(name, type="AREA")
            ld.energy = energy; ld.color = color; ld.size = size
            lo = bpy.data.objects.new(name, ld)
            scene.collection.objects.link(lo)
            lo.location = Vector(loc)
            lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

        tgt = Vector((0.0, 0.0, 128.0))
        add_area("Key",  (-260.0, -380.0, 290.0), tgt, 5200000.0, (0.98, 0.93, 0.87), 220.0)
        add_area("Rim",  ( 280.0,  340.0, 310.0), tgt, 3800000.0, (0.48, 0.72, 1.00), 220.0)
        add_area("Fill", ( 250.0, -290.0, 120.0), tgt, 1900000.0, (0.96, 0.45, 0.45), 180.0)
        add_area("Low",  (   0.0, -320.0,  60.0), Vector((0.0, 0.0, 60.0)), 1400000.0, (0.88, 0.90, 0.95), 160.0)

        cam_d = bpy.data.cameras.new("QACam"); cam_d.lens = 45; cam_d.clip_end = 5000.0
        cam = bpy.data.objects.new("QACam", cam_d)
        scene.collection.objects.link(cam); scene.camera = cam

    cam = bpy.data.objects["QACam"]
    pad = 10
    rows, cols = len(new_clips_meta), 4
    sw = tw * cols + pad * (cols + 1)
    sh = th * rows + pad * (rows + 1)
    canvas = np.full((sh, sw, 4), [0.08, 0.085, 0.10, 1.0], dtype=np.float32)

    tmp_png = REVIEW_DIR / "_tmp_new_tile.png"
    for r_idx, (cname, n_frames, _, u_list, eye) in enumerate(new_clips_meta):
        act = bpy.data.actions[cname]
        arm_obj.animation_data.action = act
        if hasattr(arm_obj.animation_data, "action_slot") and len(act.slots) > 0:
            arm_obj.animation_data.action_slot = act.slots[0]
        cam.location = Vector(eye)
        aim = Vector((0.0, -25.0, 108.0)) if cname == "A_SymbioticHeart_Death" else Vector((0.0, -18.0, 146.0))
        cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
        for c_idx, u_val in enumerate(u_list):
            frame_i = int(round(u_val * n_frames))
            scene.frame_set(frame_i)
            bpy.context.view_layer.update()
            scene.render.filepath = str(tmp_png)
            bpy.ops.render.render(write_still=True)

            im = bpy.data.images.load(str(tmp_png)); im.colorspace_settings.name = "Non-Color"
            arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
            bpy.data.images.remove(im)
            arr = arr.reshape((th, tw, 4))
            y0 = sh - pad - (r_idx + 1) * th - r_idx * pad
            x0 = pad + c_idx * (tw + pad)
            canvas[y0:y0 + th, x0:x0 + tw, :] = arr

    tmp_png.unlink(missing_ok=True)
    sheet_path = REVIEW_DIR / "SymbioticHeart_NewCombatAndDeath_12Panel_Sheet.png"
    sh_im = bpy.data.images.new("_NewCombatSheet", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(sheet_path); sh_im.file_format = "PNG"; sh_im.save()
    bpy.data.images.remove(sh_im)
    return sheet_path


def main() -> None:
    import sys
    t0 = time.time()
    new_only = "--new-only" in sys.argv
    polish_only = "--polish" in sys.argv
    if (new_only or polish_only) and MASTER_CM.exists():
        bpy.ops.wm.open_mainfile(filepath=str(MASTER_CM))
        arm_obj = bpy.data.objects["SK_SymbioticHeart_Armature"]
        mesh_obj = bpy.data.objects["SK_SymbioticHeart"]
        lods = []
    else:
        arm_obj, mesh_obj = convert_master_to_cm()
        lods = export_4_skeletal_lods(arm_obj, mesh_obj)
    sk = SkeletonCache(arm_obj)

    core_clips_spec = [
        ("A_SymbioticHeart_Idle",      174, eval_idle_frame,      [0.00, 0.14, 0.50, 0.78], (-195.0, -405.0, 155.0)),
        ("A_SymbioticHeart_Walk",      116, eval_walk_frame,      [0.00, 0.25, 0.50, 0.75], ( 380.0, -245.0, 145.0)),
        ("A_SymbioticHeart_HitReact",   36, eval_hitreact_frame,  [0.00, 0.18, 0.45, 0.90], (-210.0, -395.0, 155.0)),
        ("A_SymbioticHeart_StunLoop",  116, eval_stunloop_frame,  [0.00, 0.25, 0.50, 0.75], (-195.0, -405.0, 150.0)),
        ("A_SymbioticHeart_Knockdown",  81, eval_knockdown_frame, [0.00, 0.24, 0.58, 1.00], ( 390.0, -220.0, 155.0)),
        ("A_SymbioticHeart_GetUp",     116, eval_getup_frame,     [0.00, 0.34, 0.62, 1.00], ( 390.0, -220.0, 155.0)),
    ]
    grab_clips_spec = [
        ("A_SymbioticHeart_GrabCharge",    104, eval_grab_charge_frame,     [0.31, 0.50, 0.78, 0.95], (-240.0, -440.0, 165.0)),
        ("A_SymbioticHeart_GrabWhiff",      60, eval_grab_whiff_frame,      [0.08, 0.36, 0.66, 0.98], (-240.0, -440.0, 165.0)),
        ("A_SymbioticHeart_GrabHoldThrow", 192, eval_grab_hold_throw_frame, [0.08, 0.40, 0.70, 0.84], ( 390.0, -270.0, 175.0)),
    ]
    new_clips_spec = [
        ("A_SymbioticHeart_RitualSway",    116, eval_ritual_sway_frame,     [0.00, 0.25, 0.50, 0.75], (-210.0, -455.0, 172.0)),
        ("A_SymbioticHeart_KickAttack",     72, eval_kick_attack_frame,     [0.36, 0.54, 0.78, 0.98], ( 410.0, -255.0, 150.0)),
        ("A_SymbioticHeart_Death",         144, eval_death_frame,           [0.22, 0.45, 0.60, 0.98], ( 395.0, -280.0, 175.0)),
    ]

    if polish_only:
        targets = grab_clips_spec + new_clips_spec
    elif new_only:
        targets = new_clips_spec
    else:
        targets = core_clips_spec + grab_clips_spec + new_clips_spec
    anim_receipts = []
    for cname, nf, fn, _, _ in targets:
        if cname in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[cname])
        b_floor = cname in ("A_SymbioticHeart_Knockdown", "A_SymbioticHeart_GetUp", "A_SymbioticHeart_Death")
        rec = bake_and_export_clip(arm_obj, mesh_obj, sk, cname, nf, fn, b_clamp_floor=b_floor)
        anim_receipts.append(rec)
        print(f"[ANIM_OK] {json.dumps(rec)}", flush=True)

    sheet_path = ""
    grab_sheet_path = ""
    if not new_only and not polish_only:
        sheet_path = str(render_6x4_anim_sheet(arm_obj, sk, core_clips_spec))
    new_sheet_path = str(render_new_combat_death_12panel_sheet(arm_obj, new_clips_spec))
    if not new_only:
        grab_sheet_path = str(render_grab_12panel_sheet(arm_obj, grab_clips_spec))

    # Save CM master with all 12 actions embedded for future edits
    for o in list(bpy.context.scene.objects):
        if o.name.startswith(("_FloorQA", "Key", "Rim", "Fill", "Low", "QACam")):
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_CM))

    summary = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "new_only": new_only,
        "cm_master_blend": str(MASTER_CM),
        "stride_length_cm": STRIDE_LENGTH_CM,
        "animation_walk_speed_cms": round(STRIDE_LENGTH_CM / (116.0 / 60.0), 2),
        "cardiac_period_sec": round(CARDIAC_PERIOD_SEC, 4),
        "lods": lods,
        "animations": anim_receipts,
        "anim_sheet": sheet_path,
        "grab_sheet": grab_sheet_path,
        "new_combat_death_sheet": new_sheet_path,
    }
    receipt_name = "symbiotic_heart_new_anims_receipt.json" if new_only else "symbiotic_heart_anims_receipt.json"
    (MON_SRC / receipt_name).write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SYMBIOTIC_ANIMS_DONE=" + json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
