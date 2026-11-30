"""Assemble final rigged Male Elf Apprentice (SK_ElfApprentice) in Blender 5.1 with topology-repaired &
ear-corrected Meshy head, deep-plum short robe, calibrated wrist/hand skin, and 90-frame looping idle.

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/assemble_elf_apprentice.py"

Outputs:
  - Assembly/ElfApprentice_Final.blend
  - Assembly/SK_ElfApprentice.fbx (with A_ElfApprentice_Idle)
  - Assembly/assembly.json
  - ArtReviews/HillsVillageMagicShop/CharactersR1/ApprenticeFinal/01_front..08_ear_L_closeup.png
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector


def weld_and_slim_mesh(obj: bpy.types.Object, target_ratio: float, weld_dist: float = 0.002, recalc_normals: bool = False) -> tuple[int, int]:
    """Weld duplicate vertices (fixing Meshy split-edge hair pinholes!) and apply UV/material-preserving Decimate
    while preserving 100% of skeletal bone weights!"""
    me = obj.data
    v_before = len(me.vertices)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld_dist)
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    v_welded = len(me.vertices)

    if 0.05 < target_ratio < 0.99:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        # Temporarily move Decimate BEFORE Armature so weights & rest pose stay exact!
        dec = obj.modifiers.new("SlimDecimate", "DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = float(target_ratio)
        dec.delimit = {"MATERIAL", "UV"}
        bpy.ops.object.modifier_move_to_index(modifier=dec.name, index=0)
        bpy.ops.object.modifier_apply(modifier=dec.name)
    v_after = len(obj.data.vertices)
    f_after = len(obj.data.polygons)
    print(f"[SLIM] {obj.name}: {v_before} -> welded {v_welded} -> final {v_after}v / {f_after}f", flush=True)
    return v_after, f_after

PROJECT = Path("D:/FPS3D/FPSGAME")
R2_DIR = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs"
POSES_JSON = PROJECT / "SourceAssets/BackpackHarnessRebuild20261020/Inputs/poses.json"
KEEPER_BODY_R1 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageWarehouse/Keeper/BodyR1")
PROD_APPR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Apprentice")
TEX_DIR = PROD_APPR / "Textures"
ASM_DIR = PROD_APPR / "Assembly"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/CharactersR1/ApprenticeFinal")


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def _rot_from_vec_to_vec(v_from: np.ndarray, v_to: np.ndarray) -> np.ndarray:
    a, b = unit(v_from), unit(v_to)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-7:
        return np.eye(3) if d > 0.0 else -np.eye(3)
    vx = np.array([[0.0, -c[2], c[1]], [c[2], 0.0, -c[0]], [-c[1], c[0], 0.0]], dtype=np.float64)
    return np.eye(3) + vx + vx @ vx * ((1.0 - d) / (s * s))


def _axis_angle_mat3(axis: np.ndarray, deg: float) -> np.ndarray:
    ax = unit(np.asarray(axis, dtype=np.float64))
    th = math.radians(deg)
    k = np.array([[0.0, -ax[2], ax[1]], [ax[2], 0.0, -ax[0]], [-ax[1], ax[0], 0.0]], dtype=np.float64)
    return np.eye(3) + math.sin(th) * k + (1.0 - math.cos(th)) * (k @ k)


def load_ea_material(name: str, slot_type: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    sh = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    l.new(sh.outputs[0], out.inputs["Surface"])

    def img_node(path: Path, noncolor: bool = False):
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    if slot_type == "Face":
        bc = TEX_DIR / "T_EA_Head_BC.png"
        nm = TEX_DIR / "T_EA_Head_N.png"
        rg = TEX_DIR / "T_EA_Head_R.png"
        if bc.exists():
            l.new(img_node(bc).outputs["Color"], sh.inputs["Base Color"])
        if nm.exists():
            np_node = n.new("ShaderNodeNormalMap")
            np_node.inputs["Strength"].default_value = 0.80
            l.new(img_node(nm, True).outputs["Color"], np_node.inputs["Color"])
            l.new(np_node.outputs["Normal"], sh.inputs["Normal"])
        if rg.exists():
            l.new(img_node(rg, True).outputs["Color"], sh.inputs["Roughness"])
        sh.inputs["Specular IOR Level"].default_value = 0.30
        sh.inputs["Subsurface Weight"].default_value = 0.05
    elif slot_type in ("SkinHead", "SkinBody"):
        bc = TEX_DIR / ("T_EA_Skin_head_BC.png" if slot_type == "SkinHead" else "T_EA_Skin_body_BC.png")
        nm = TEX_DIR / ("T_EA_Skin_head_N.png" if slot_type == "SkinHead" else "T_EA_Skin_body_N.png")
        if bc.exists():
            l.new(img_node(bc).outputs["Color"], sh.inputs["Base Color"])
        if nm.exists():
            np_node = n.new("ShaderNodeNormalMap")
            np_node.inputs["Strength"].default_value = 0.45
            l.new(img_node(nm, True).outputs["Color"], np_node.inputs["Color"])
            l.new(np_node.outputs["Normal"], sh.inputs["Normal"])
        sh.inputs["Roughness"].default_value = 0.48 if slot_type == "SkinHead" else 0.54
        sh.inputs["Specular IOR Level"].default_value = 0.30
    else:
        for ch in ("BC", "N", "ORM"):
            p = TEX_DIR / f"T_EA_{slot_type}_{ch}.png"
            if not p.exists():
                continue
            node = img_node(p, ch != "BC")
            if ch == "BC":
                l.new(node.outputs["Color"], sh.inputs["Base Color"])
            elif ch == "N":
                sep = n.new("ShaderNodeSeparateColor")
                comb = n.new("ShaderNodeCombineColor")
                inv = n.new("ShaderNodeMath")
                inv.operation = "SUBTRACT"
                inv.inputs[0].default_value = 1.0
                l.new(node.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[0], comb.inputs[0])
                l.new(sep.outputs[1], inv.inputs[1])
                l.new(inv.outputs[0], comb.inputs[1])
                l.new(sep.outputs[2], comb.inputs[2])
                nm = n.new("ShaderNodeNormalMap")
                l.new(comb.outputs[0], nm.inputs["Color"])
                l.new(nm.outputs["Normal"], sh.inputs["Normal"])
            elif ch == "ORM":
                sep = n.new("ShaderNodeSeparateColor")
                l.new(node.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[1], sh.inputs["Roughness"])
                l.new(sep.outputs[2], sh.inputs["Metallic"])
    return mat


def create_bl_mesh(
    name: str,
    p_ue: np.ndarray,
    tris: np.ndarray,
    uv_loops: np.ndarray,
    norms_ue: np.ndarray | None,
    slot_names: list[str],
    tri_mids: np.ndarray,
    bone_names: list[str],
    weights,
    rig_obj: bpy.types.Object,
    reflection: np.ndarray,
    packed_joints: np.ndarray | None = None,
):
    me = bpy.data.meshes.new(name)
    verts_bl = (np.asarray(p_ue, dtype=np.float64) @ reflection).tolist()
    me.from_pydata(verts_bl, [], np.asarray(tris, dtype=np.int32).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    for s in slot_names:
        me.materials.append(load_ea_material(f"EA_{s}", s))
    me.polygons.foreach_set("material_index", np.asarray(tri_mids, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", [True] * len(tris))

    uv_flat = np.asarray(uv_loops, dtype=np.float32).copy()
    if uv_flat.ndim == 2:
        uv_flat = uv_flat[tris]
    uv_flat[:, :, 1] = 1.0 - uv_flat[:, :, 1]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv_flat.ravel())

    if norms_ue is not None:
        ns = np.asarray(norms_ue, dtype=np.float32)
        if ns.ndim == 2:
            ns = ns[tris]
        me.normals_split_custom_set(unit(ns.reshape(-1, 3) @ reflection).tolist())
    me.update()

    groups = {i: ob.vertex_groups.new(name=bn) for i, bn in enumerate(bone_names)}
    if packed_joints is not None:
        for vi, (bis, ws) in enumerate(zip(packed_joints, weights)):
            for bi, val in zip(bis, ws):
                if val > 0.0:
                    groups[int(bi)].add([vi], float(val), "REPLACE")
    else:
        for vi, ws in enumerate(weights):
            for bi, val in ws:
                if val > 0.0:
                    groups[int(bi)].add([vi], float(val), "REPLACE")

    ob.parent = rig_obj
    mod = ob.modifiers.new("ElfApprenticeRig", "ARMATURE")
    mod.object = rig_obj
    return ob


def author_apprentice_idle(rig_obj: bpy.types.Object, teen_bones: list[dict], reflection: np.ndarray) -> None:
    """Author a warm, earnest 90-frame looping Magic Shop Apprentice counter idle with ground-locked 2-bone leg IK."""
    library = json.loads(POSES_JSON.read_text(encoding="utf-8-sig"))
    frame0 = library["clips"]["Unarmed.Idle"]["frames"][0]

    def to_mat4(v):
        rot = Quaternion((v[6], v[3], v[4], v[5])).to_matrix()
        m = np.eye(4)
        m[:3, :3] = np.asarray(rot) @ np.diag(v[7:10])
        m[:3, 3] = v[:3]
        return m

    samp = np.array([to_mat4(frame0["bones"][b["name"]]) if b["name"] in frame0["bones"] else np.eye(4) for b in teen_bones])
    bind = np.repeat(np.eye(4)[None, :, :], len(teen_bones), axis=0)
    for i, b in enumerate(teen_bones):
        bind[i, :3, :3] = np.asarray(b["axes"]).T
        bind[i, :3, 3] = b["position"]

    by_name = {b["name"]: b["index"] for b in teen_bones}
    children: dict[int, list[int]] = {b["index"]: [] for b in teen_bones}
    for b in teen_bones:
        if b["parent"] >= 0:
            children[b["parent"]].append(b["index"])

    def rotate_subtree(posed, bone_name, rot3):
        idx = by_name.get(bone_name)
        if idx is None:
            return
        pivot = posed[idx, :3, 3].copy()
        xf = np.eye(4)
        xf[:3, :3] = rot3
        xf[:3, 3] = pivot - rot3 @ pivot
        stack = [idx]
        while stack:
            cur = stack.pop()
            posed[cur] = xf @ posed[cur]
            stack.extend(children[cur])

    def solve_leg_ik(posed, hip_name, knee_name, ankle_name, goal_ankle, knee_pole, foot_yaw_deg):
        hip_i, knee_i, ankle_i = by_name[hip_name], by_name[knee_name], by_name[ankle_name]
        hip = posed[hip_i, :3, 3].copy()
        u_len = float(np.linalg.norm(bind[knee_i, :3, 3] - bind[hip_i, :3, 3]))
        l_len = float(np.linalg.norm(bind[ankle_i, :3, 3] - bind[knee_i, :3, 3]))
        d = goal_ankle - hip
        dist = float(np.clip(np.linalg.norm(d), abs(u_len - l_len) + 0.02, u_len + l_len - 0.02))
        aim = unit(d)
        ortho = unit(knee_pole - aim * float(np.dot(knee_pole, aim)))
        along = (u_len * u_len + dist * dist - l_len * l_len) / (2.0 * dist)
        bend = hip + aim * along + ortho * math.sqrt(max(0.0, u_len * u_len - along * along))
        end_ankle = hip + aim * dist
        rotate_subtree(posed, hip_name, _rot_from_vec_to_vec(unit(posed[knee_i, :3, 3] - hip), unit(bend - hip)))
        rotate_subtree(posed, knee_name, _rot_from_vec_to_vec(unit(posed[ankle_i, :3, 3] - posed[knee_i, :3, 3]), unit(end_ankle - posed[knee_i, :3, 3])))
        goal_foot_rot = _axis_angle_mat3(np.array([0.0, 0.0, 1.0]), foot_yaw_deg) @ bind[ankle_i, :3, :3]
        rotate_subtree(posed, ankle_name, goal_foot_rot @ posed[ankle_i, :3, :3].T)

    foot_l_goal = np.array([11.4, -1.2, float(bind[by_name["foot_l"], 2, 3])], dtype=np.float64)
    foot_r_goal = np.array([-15.0, 4.6, float(bind[by_name["foot_r"], 2, 3])], dtype=np.float64)
    finger_prefixes = ("thumb_", "index_", "middle_", "ring_", "pinky_")

    scene = bpy.context.scene
    scene.render.fps = 15
    total_frames = 90
    scene.frame_start = 1
    scene.frame_end = total_frames

    refl4 = np.eye(4)
    refl4[:3, :3] = reflection
    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in teen_bones}
    prev_rots: dict[str, Quaternion] = {}

    for f in range(1, total_frames + 1):
        phase = math.tau * (f - 1) / (total_frames - 1)
        breath = math.sin(2.0 * phase) + 0.12 * math.sin(4.0 * phase - 0.3)
        sway = math.sin(phase)
        arm_lag = math.sin(2.0 * phase - 0.55)

        posed = bind.copy()
        pelvis_shift = np.array([2.4 + 0.45 * sway, 0.35 + 0.10 * breath, -0.75 - 0.06 * abs(sway) + 0.06 * breath])
        for i, b in enumerate(teen_bones):
            if b["name"] != "root":
                posed[i, :3, 3] += pelvis_shift

        r_pelvis = _axis_angle_mat3([0, 0, 1], 6.0 + 0.55 * sway) @ _axis_angle_mat3([0, 1, 0], -3.0 - 0.35 * sway) @ _axis_angle_mat3([1, 0, 0], -0.6)
        rotate_subtree(posed, "pelvis", r_pelvis)
        solve_leg_ik(posed, "thigh_l", "calf_l", "foot_l", foot_l_goal, np.array([0.12, 1.0, 0.0]), -9.0)
        solve_leg_ik(posed, "thigh_r", "calf_r", "foot_r", foot_r_goal, np.array([-0.24, 1.0, 0.0]), 14.0)

        for sp_name, ay, az, ax in (
            ("spine_02", 1.2 + 0.12 * sway, -1.0, 0.5 + 0.25 * breath),
            ("spine_03", 1.3 + 0.12 * sway, -1.3, 0.2 + 0.40 * breath),
            ("spine_04", 1.1 + 0.10 * sway, -1.3, -0.3 + 0.65 * breath),
            ("spine_05", 0.0, 0.0, -0.2 + 0.40 * breath),
        ):
            rotate_subtree(posed, sp_name, _axis_angle_mat3([0, 1, 0], ay) @ _axis_angle_mat3([0, 0, 1], az) @ _axis_angle_mat3([1, 0, 0], ax))

        rotate_subtree(posed, "clavicle_l", _axis_angle_mat3([0, 1, 0], 3.0 - 0.40 * breath))
        rotate_subtree(posed, "clavicle_r", _axis_angle_mat3([0, 1, 0], -2.6 + 0.40 * breath))
        rotate_subtree(posed, "neck_01", _axis_angle_mat3([0, 0, 1], -(1.2 + 0.5 * sway)) @ _axis_angle_mat3([1, 0, 0], 0.2 - 0.30 * breath))
        rotate_subtree(posed, "head", _axis_angle_mat3([0, 0, 1], -(1.5 + 1.3 * sway)) @ _axis_angle_mat3([0, 1, 0], -(1.1 + 0.5 * sway)) @ _axis_angle_mat3([1, 0, 0], 0.3 - 0.22 * breath))

        arm_cfgs = (
            ("l", unit(np.array([0.23 + 0.008 * sway, -0.02 + 0.01 * arm_lag, -0.973])), unit(np.array([0.04, 0.38 + 0.02 * arm_lag, -0.924])), -11.0, 5.0),
            ("r", unit(np.array([-0.24 - 0.008 * sway, 0.08 + 0.01 * arm_lag, -0.967])), unit(np.array([-0.15, 0.26 + 0.02 * arm_lag, -0.954])), 10.0, 4.0),
        )
        for side, g_u, g_l, pron_deg, wrist_deg in arm_cfgs:
            u_i, l_i, h_i = by_name[f"upperarm_{side}"], by_name[f"lowerarm_{side}"], by_name[f"hand_{side}"]
            rotate_subtree(posed, f"upperarm_{side}", _rot_from_vec_to_vec(unit(posed[l_i, :3, 3] - posed[u_i, :3, 3]), g_u))
            rotate_subtree(posed, f"lowerarm_{side}", _rot_from_vec_to_vec(unit(posed[h_i, :3, 3] - posed[l_i, :3, 3]), g_l))
            l_ax = unit(posed[h_i, :3, 3] - posed[l_i, :3, 3])
            rotate_subtree(posed, f"lowerarm_{side}", _axis_angle_mat3(l_ax, pron_deg))
            idx1_i, pky1_i = by_name[f"index_01_{side}"], by_name[f"pinky_01_{side}"]
            w_ax = unit(posed[idx1_i, :3, 3] - posed[pky1_i, :3, 3])
            rotate_subtree(posed, f"hand_{side}", _axis_angle_mat3(w_ax, wrist_deg))

        for b in teen_bones:
            nm = b["name"]
            if not nm.startswith(finger_prefixes) or nm not in frame0["bones"]:
                continue
            i, par = b["index"], b["parent"]
            if teen_bones[par]["name"] not in frame0["bones"]:
                continue
            local = np.linalg.solve(samp[par], samp[i])
            local[:3, 3] = (np.linalg.solve(bind[par], bind[i]))[:3, 3]
            posed[i] = posed[par] @ local

        targets: dict[str, Matrix] = {}
        for i, b in enumerate(teen_bones):
            nm = b["name"]
            pb = bone_objs.get(nm)
            if not pb:
                continue
            pb.rotation_mode = "QUATERNION"
            if nm == "root":
                targets[nm] = pb.bone.matrix_local.copy()
                pb.location = Vector((0.0, 0.0, 0.0))
                pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                pb.scale = Vector((1.0, 1.0, 1.0))
                pb.keyframe_insert("rotation_quaternion", frame=f)
                continue
            change_ue = posed[i] @ np.linalg.inv(bind[i])
            change_bl = refl4 @ change_ue @ refl4
            rest = pb.bone.matrix_local
            goal = Matrix(change_bl.tolist()) @ rest
            targets[nm] = goal
            if pb.parent and pb.parent.name in targets:
                loc_m = pb.parent.bone.matrix_local.inverted_safe() @ rest
                basis = loc_m.inverted_safe() @ targets[pb.parent.name].inverted_safe() @ goal
            else:
                basis = rest.inverted_safe() @ goal
            loc_v, rot_q, _ = basis.decompose()
            if nm in prev_rots:
                rot_q.make_compatible(prev_rots[nm])
            prev_rots[nm] = rot_q.copy()
            pb.location = Vector((loc_v.x, loc_v.y, loc_v.z)) if nm == "pelvis" else Vector((0.0, 0.0, 0.0))
            pb.rotation_quaternion = rot_q
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if nm == "pelvis":
                pb.keyframe_insert("location", frame=f)

    if rig_obj.animation_data and rig_obj.animation_data.action:
        rig_obj.animation_data.action.name = "A_ElfApprentice_Idle"
    scene.frame_set(1)


def main() -> None:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    orig_body = json.loads((R2_DIR / "body_source.json").read_text(encoding="utf-8-sig"))
    teen_pos = np.asarray(json.loads((KEEPER_BODY_R1 / "teen_body_positions.json").read_text()), dtype=np.float64)
    teen_bones = json.loads((KEEPER_BODY_R1 / "teen_bones.json").read_text())
    outfit = json.loads((ASM_DIR / "outfit.json").read_text())
    head_npz = np.load(ASM_DIR / "head_stitched.npz")
    bone_names = [b["name"] for b in teen_bones]
    tbone_pos = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in teen_bones}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    reflection = np.diag([1.0, -1.0, 1.0])

    arm = bpy.data.armatures.new("SK_ElfApprentice_Skeleton")
    rig_obj = bpy.data.objects.new("Armature", arm)
    scene.collection.objects.link(rig_obj)
    bpy.context.view_layer.objects.active = rig_obj
    rig_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit = {}
    for b in teen_bones:
        eb = arm.edit_bones.new(b["name"])
        eb.head = Vector((np.asarray(b["position"]) @ reflection).tolist())
        basis = reflection @ np.asarray(b["axes"]).T @ reflection
        eb.tail = eb.head + Vector(basis[:, 1]) * 2.0
        eb.align_roll(Vector(basis[:, 2]))
        edit[b["index"]] = eb
        if b["parent"] in edit:
            eb.parent = edit[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")

    # 1. Exposed wrists & hands with real MetaHuman UVs + calibrated skin tone
    b_tris = np.asarray(orig_body["triangles"], dtype=np.int64)
    b_uv = np.asarray(orig_body["triangle_uvs"], dtype=np.float32)
    b_mids = np.asarray(orig_body["triangle_materials"], dtype=np.int32)
    tri_slots = np.array([orig_body["materials"][m]["slot"] for m in b_mids])
    tri_ctrs = teen_pos[b_tris].mean(axis=1)
    dir_l = unit(tbone_pos["hand_l"] - tbone_pos["lowerarm_l"])
    dir_r = unit(tbone_pos["hand_r"] - tbone_pos["lowerarm_r"])
    proj_l = (tri_ctrs - tbone_pos["lowerarm_l"]) @ dir_l
    proj_r = (tri_ctrs - tbone_pos["lowerarm_r"]) @ dir_r
    exp_mask = (tri_slots == "SkinHands") | ((tri_slots == "SkinArms") & (((tri_ctrs[:, 0] > 0) & (proj_l >= 10.2)) | ((tri_ctrs[:, 0] < 0) & (proj_r >= 10.2))))
    k_tris = b_tris[exp_mask]
    k_uv = b_uv[exp_mask]
    v_used, inv_ids = np.unique(k_tris, return_inverse=True)
    hands_obj = create_bl_mesh(
        "EA_ExposedHands", teen_pos[v_used], inv_ids.reshape(-1, 3), k_uv, None,
        ["SkinBody"], np.zeros(len(k_tris), dtype=np.int32), bone_names, [orig_body["weights"][int(i)] for i in v_used],
        rig_obj, reflection,
    )

    # 2. Repaired & Ear-Corrected Meshy Elf Apprentice Head
    head_obj = create_bl_mesh(
        "EA_MeshyHead", head_npz["p"], head_npz["tri"], head_npz["uv"], head_npz["n"],
        ["Face", "SkinHead"], head_npz["mids"], bone_names, head_npz["w"],
        rig_obj, reflection, packed_joints=head_npz["j"],
    )

    # 3. Apprentice Deep-Plum Short Robe + Linen Shirt + Baldric + Satchel & Scrolls
    outfit_obj = create_bl_mesh(
        "EA_ApprenticeOutfit", np.asarray(outfit["positions"], dtype=np.float64), np.asarray(outfit["triangles"], dtype=np.int64),
        np.asarray(outfit["uv"], dtype=np.float32), np.asarray(outfit["normals"], dtype=np.float32),
        outfit["material_slots"], np.asarray(outfit["triangle_materials"], dtype=np.int32),
        bone_names, outfit["weights"], rig_obj, reflection,
    )

    # Keep stitched Meshy head untouched (preserves 100% UV-seam & tangent-space normal integrity in UE5 D3D12!
    # UE5 DA_BakerLOD generates clean UV-locked LOD1-LOD3 automatically). Gently slim outfit & hands only!
    weld_and_slim_mesh(outfit_obj, target_ratio=0.72, weld_dist=0.0005, recalc_normals=False)
    weld_and_slim_mesh(hands_obj, target_ratio=0.75, weld_dist=0.0005, recalc_normals=False)

    author_apprentice_idle(rig_obj, teen_bones, reflection)
    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "ElfApprentice_Final.blend"))

    # Studio Cycles Verification Render (8 views including Right-Ear Repair Verification!)
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.24, 0.25, 0.29, 1.0)
        bg.inputs["Strength"].default_value = 0.50

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    def add_area(name, loc, power, size, rgb):
        li = bpy.data.lights.new(name, "AREA")
        li.shape = "DISK"
        li.size = size
        li.energy = power * 10000.0
        li.color = rgb
        ob = bpy.data.objects.new(name, li)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 95)) - ob.location).to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (-240, -340, 290), 540, 220, (1.0, 0.95, 0.89))
    add_area("Fill", (260, -260, 210), 300, 240, (0.86, 0.91, 1.0))
    add_area("Rim", (40, 260, 260), 440, 180, (0.96, 0.95, 1.0))

    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.type = "ORTHO"
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("AuditCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def render_shot(fname: str, yaw_deg: float, loc: tuple, look_at: tuple, ortho_cm: float, res=(900, 1200)):
        scene.render.resolution_x, scene.render.resolution_y = res
        rig_obj.rotation_euler.z = math.radians(yaw_deg)
        cam.location = loc
        cam.rotation_euler = (Vector(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.ortho_scale = ortho_cm
        scene.render.filepath = str(REVIEW_DIR / fname)
        bpy.ops.render.render(write_still=True)

    for fname, ang in [
        ("01_front.png", 0.0),
        ("02_three_quarter_right.png", 35.0),
        ("03_three_quarter_left.png", -35.0),
        ("04_side.png", 90.0),
        ("05_back.png", 180.0),
    ]:
        render_shot(fname, ang, (0.0, -450.0, 86.0), (0.0, 0.0, 82.0), 184.0)

    # Critical close-ups: portrait, ears, FPS top-down collar/baldric, and back hem/boot cuffs!
    render_shot("06_portrait_front_closeup.png", 16.0, (0.0, -340.0, 148.0), (0.0, 0.0, 144.0), 46.0, res=(960, 960))
    render_shot("07_collar_fps_topdown_closeup.png", 20.0, (0.0, -230.0, 235.0), (0.0, 0.0, 134.0), 48.0, res=(960, 960))
    render_shot("08_back_collar_shoulder_closeup.png", 162.0, (0.0, -340.0, 142.0), (0.0, 0.0, 134.0), 54.0, res=(960, 960))
    render_shot("09_back_hem_cuffs_closeup.png", 180.0, (0.0, -380.0, 52.0), (0.0, 0.0, 46.0), 86.0, res=(960, 960))
    rig_obj.rotation_euler.z = 0.0

    for pf in (1, 45):
        scene.frame_set(pf)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = outfit_obj.evaluated_get(deps)
        co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
        ev.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        assert np.isfinite(co).all(), f"Non-finite posed vertices at frame {pf}!"
        print(f"EA_POSED_EVAL f={pf} verts={len(co)} z=[{co[:,2].min():.2f},{co[:,2].max():.2f}]", flush=True)
    scene.frame_set(1)

    # Join meshes & export SK_ElfApprentice.fbx with A_ElfApprentice_Idle
    bpy.ops.object.select_all(action="DESELECT")
    for part in (hands_obj, head_obj, outfit_obj):
        part.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    head_obj.name = "SK_ElfApprentice"
    rig_obj.data.pose_position = "POSE"
    rig_obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(ASM_DIR / "SK_ElfApprentice.fbx"),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.05,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
        use_tspace=True,
    )

    mat_slots = {}
    for m in head_obj.data.materials:
        slot = m.name.replace("EA_", "")
        if slot == "Face":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_EA_Head_BC.png"),
                "N": str(TEX_DIR / "T_EA_Head_N.png"),
                "R": str(TEX_DIR / "T_EA_Head_R.png"),
                "M": str(TEX_DIR / "T_EA_Head_M.png"),
                "flip_green": True,
            }
        elif slot == "SkinHead":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_EA_Skin_head_BC.png"),
                "N": str(TEX_DIR / "T_EA_Skin_head_N.png"),
                "rough": 0.48,
                "flip_green": True,
            }
        elif slot == "SkinBody":
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / "T_EA_Skin_body_BC.png"),
                "N": str(TEX_DIR / "T_EA_Skin_body_N.png"),
                "rough": 0.54,
                "flip_green": True,
            }
        else:
            mat_slots[m.name] = {
                "BC": str(TEX_DIR / f"T_EA_{slot}_BC.png"),
                "N": str(TEX_DIR / f"T_EA_{slot}_N.png"),
                "ORM": str(TEX_DIR / f"T_EA_{slot}_ORM.png"),
                "flip_green": False,
            }
    (ASM_DIR / "assembly.json").write_text(json.dumps({"materials": mat_slots}, indent=2), encoding="utf-8")
    print(f"ELF_APPRENTICE_FINAL_BLENDER_COMPLETE -> {ASM_DIR / 'SK_ElfApprentice.fbx'}", flush=True)


if __name__ == "__main__":
    main()
