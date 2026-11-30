"""Build ElfApprentice_BodyR1.blend and render 6-view Cycles review shots in Blender 5.1.

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/preview_elf_apprentice_blender.py"
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

PROJECT = Path("D:/FPS3D/FPSGAME")
sys.path.insert(0, str(PROJECT / "Tools/WorldGeneration/VillageWarehouse"))
import teen_male_shape as tms  # noqa: E402

R2_DIR = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs"
KEEPER_BODY_R1 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageWarehouse/Keeper/BodyR1")
PROD_APPR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Apprentice")
TEX_DIR = PROD_APPR / "Textures"
ASM_DIR = PROD_APPR / "Assembly"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/CharactersR1/Apprentice")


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


def load_ea_material(name: str, slot: str) -> bpy.types.Material:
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

    if slot == "Mannequin":
        sh.inputs["Base Color"].default_value = (0.76, 0.70, 0.64, 1.0)
        sh.inputs["Roughness"].default_value = 0.52
        return mat
    if slot == "SkinHands":
        sh.inputs["Base Color"].default_value = (0.74, 0.56, 0.45, 1.0)
        sh.inputs["Roughness"].default_value = 0.48
        return mat

    def img_node(path: Path, noncolor: bool = False):
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    for ch in ("BC", "N", "ORM"):
        p = TEX_DIR / f"T_EA_{slot}_{ch}.png"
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


def create_bl_mesh(name, p_ue, tris, uv_loops, norms_ue, slot_names, tri_mids, bone_names, weights, rig_obj, reflection):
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
    if uv_loops is not None:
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
    for vi, ws in enumerate(weights):
        for bi, val in ws:
            if val > 0.0:
                groups[int(bi)].add([vi], float(val), "REPLACE")
    ob.parent = rig_obj
    mod = ob.modifiers.new("ElfApprenticeRig", "ARMATURE")
    mod.object = rig_obj
    return ob


def apply_apprentice_idle_pose(rig_obj: bpy.types.Object, teen_bones: list[dict], reflection: np.ndarray) -> None:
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

    posed = bind.copy()
    rotate_subtree(posed, "spine_02", _axis_angle_mat3([0, 0, 1], 3.5))
    rotate_subtree(posed, "spine_04", _axis_angle_mat3([0, 0, 1], -2.5))
    rotate_subtree(posed, "clavicle_l", _axis_angle_mat3([0, 1, 0], 3.2))
    rotate_subtree(posed, "clavicle_r", _axis_angle_mat3([0, 1, 0], -3.2))

    # Friendly natural clerk arms clear of right-hip spell satchel and left-hip pouch
    arm_cfgs = (
        ("l", unit(np.array([0.23, -0.02, -0.973])), unit(np.array([0.04, 0.36, -0.932])), -10.0),
        ("r", unit(np.array([-0.24, 0.06, -0.969])), unit(np.array([-0.14, 0.28, -0.950])), 10.0),
    )
    for side, g_u, g_l, pron in arm_cfgs:
        ui, li, hi = by_name[f"upperarm_{side}"], by_name[f"lowerarm_{side}"], by_name[f"hand_{side}"]
        rotate_subtree(posed, f"upperarm_{side}", _rot_from_vec_to_vec(unit(posed[li, :3, 3] - posed[ui, :3, 3]), g_u))
        rotate_subtree(posed, f"lowerarm_{side}", _rot_from_vec_to_vec(unit(posed[hi, :3, 3] - posed[li, :3, 3]), g_l))
        l_ax = unit(posed[hi, :3, 3] - posed[li, :3, 3])
        rotate_subtree(posed, f"lowerarm_{side}", _axis_angle_mat3(l_ax, pron))

    refl4 = np.eye(4)
    refl4[:3, :3] = reflection
    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in teen_bones}
    targets: dict[str, Matrix] = {}
    for i, b in enumerate(teen_bones):
        nm = b["name"]
        pb = bone_objs.get(nm)
        if not pb:
            continue
        pb.rotation_mode = "QUATERNION"
        if nm == "root":
            targets[nm] = pb.bone.matrix_local.copy()
            pb.location = Vector((0, 0, 0))
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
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
        _, rot_q, _ = basis.decompose()
        pb.location = Vector((0, 0, 0))
        pb.rotation_quaternion = rot_q
        pb.scale = Vector((1, 1, 1))


def main() -> None:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    orig_body = json.loads((R2_DIR / "body_source.json").read_text(encoding="utf-8-sig"))
    orig_head = json.loads((R2_DIR / "head_source.json").read_text(encoding="utf-8-sig"))
    teen_pos = np.asarray(json.loads((KEEPER_BODY_R1 / "teen_body_positions.json").read_text()), dtype=np.float64)
    teen_bones = json.loads((KEEPER_BODY_R1 / "teen_bones.json").read_text())
    outfit = json.loads((ASM_DIR / "outfit.json").read_text())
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

    # 1. Apprentice Outfit
    create_bl_mesh(
        "EA_ApprenticeOutfit",
        outfit["positions"], outfit["triangles"], outfit["uv"], outfit["normals"],
        outfit["material_slots"], outfit["triangle_materials"], bone_names, outfit["weights"],
        rig_obj, reflection,
    )

    # 2. Exposed wrists & hands distal to linen cuffs (proj >= 10.5 cm past elbow)
    b_tris = np.asarray(orig_body["triangles"], dtype=np.int64)
    b_mids = np.asarray(orig_body["triangle_materials"], dtype=np.int32)
    tri_slots = np.array([orig_body["materials"][m]["slot"] for m in b_mids])
    tri_ctrs = teen_pos[b_tris].mean(axis=1)
    dir_l = unit(tbone_pos["hand_l"] - tbone_pos["lowerarm_l"])
    dir_r = unit(tbone_pos["hand_r"] - tbone_pos["lowerarm_r"])
    proj_l = (tri_ctrs - tbone_pos["lowerarm_l"]) @ dir_l
    proj_r = (tri_ctrs - tbone_pos["lowerarm_r"]) @ dir_r
    exp_mask = (tri_slots == "SkinHands") | ((tri_slots == "SkinArms") & (((tri_ctrs[:, 0] > 0) & (proj_l >= 10.2)) | ((tri_ctrs[:, 0] < 0) & (proj_r >= 10.2))))
    k_tris = b_tris[exp_mask]
    v_used, inv_ids = np.unique(k_tris, return_inverse=True)
    create_bl_mesh(
        "EA_ExposedHands",
        teen_pos[v_used], inv_ids.reshape(-1, 3), None, None,
        ["SkinHands"], np.zeros(len(k_tris), dtype=np.int32), bone_names, [orig_body["weights"][int(i)] for i in v_used],
        rig_obj, reflection,
    )

    # 3. Neutral studio plaster mannequin head/neck for collar proportion review ONLY
    teen_head = tms.transform_preview_head(orig_head, orig_body["bones"], teen_bones)
    oh_tris = np.asarray(orig_head["triangles"], dtype=np.int64)
    oh_m = np.asarray(orig_head["triangle_materials"], dtype=np.int32)
    h_tris = oh_tris[oh_m == 0]
    hv, hinv = np.unique(h_tris, return_inverse=True)
    head_idx = {b["name"]: b["index"] for b in teen_bones}
    hw_static = [[[head_idx["head"], 1.0]] if teen_head[int(i), 2] > 144.0 else [[head_idx["neck_01"], 0.7], [head_idx["spine_05"], 0.3]] for i in hv]
    create_bl_mesh(
        "EA_PreviewMannequinHead",
        teen_head[hv], hinv.reshape(-1, 3), None, None,
        ["Mannequin"], np.zeros(len(h_tris), dtype=np.int32), bone_names, hw_static,
        rig_obj, reflection,
    )

    apply_apprentice_idle_pose(rig_obj, teen_bones, reflection)
    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "ElfApprentice_BodyR1.blend"))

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
        ("02_three_quarter.png", 35.0),
        ("03_side.png", 90.0),
        ("04_back.png", 180.0),
    ]:
        render_shot(fname, ang, (0.0, -450.0, 86.0), (0.0, 0.0, 82.0), 184.0)

    render_shot("05_chest_baldric_closeup.png", 20.0, (0.0, -340.0, 124.0), (0.0, 0.0, 118.0), 62.0, res=(960, 960))
    render_shot("06_satchel_scrolls_closeup.png", 105.0, (0.0, -340.0, 92.0), (0.0, 0.0, 88.0), 54.0, res=(960, 960))
    print(f"ELF_APPRENTICE_R1_CYCLES_COMPLETE -> {REVIEW_DIR}", flush=True)


if __name__ == "__main__":
    main()
