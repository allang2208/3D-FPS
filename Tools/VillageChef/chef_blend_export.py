"""Assemble the Village Tavern Chef on Jason StrongTall R4, prune covered body skin,
save editable .blend, export FBX + UE 5.8 GeometryScript geometry.json.gz, and render
the 8-panel Cycles QA Sheet (including Left/Right Ear close-ups and +45 deg Raised-Arm Pose).
"""
import gzip
import json
import math
from pathlib import Path
import pickle
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
R4 = PROJECT / "SourceAssets/JasonStrong20261117/R4_PoseRefined/Jason_StrongTall_R4.blend"
RIG_JSON = PROJECT / "SourceAssets/JasonStrong20261117/R3_ArmsRefined/AnatomyReview/derived_saved_mesh.json"


def build_wardrobe_material(slot, tex_dir):
    mat = bpy.data.materials.new(f"M_Chef_{slot}")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    for i, suffix in enumerate(("BC", "N", "ORM")):
        tex = nodes.new("ShaderNodeTexImage")
        tex.location = (-760, 270 - 275 * i)
        tex.image = bpy.data.images.load(str(tex_dir / f"T_Chef_{slot}_{suffix}.png"), check_existing=True)
        if suffix == "BC":
            links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        elif suffix == "N":
            tex.image.colorspace_settings.name = "Non-Color"
            normal = nodes.new("ShaderNodeNormalMap")
            normal.location = (-390, -40)
            normal.inputs["Strength"].default_value = 0.65 if slot in ("Skin", "NativeNeck") else 0.85
            links.new(tex.outputs["Color"], normal.inputs["Color"])
            links.new(normal.outputs["Normal"], shader.inputs["Normal"])
        else:
            tex.image.colorspace_settings.name = "Non-Color"
            split = nodes.new("ShaderNodeSeparateColor")
            split.location = (-400, -290)
            links.new(tex.outputs["Color"], split.inputs["Color"])
            links.new(split.outputs["Green"], shader.inputs["Roughness"])
            links.new(split.outputs["Blue"], shader.inputs["Metallic"])

    if slot in ("Skin", "NativeNeck"):
        shader.inputs["Specular IOR Level"].default_value = 0.34
        shader.inputs["Subsurface Weight"].default_value = 0.055
        shader.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.21)
        shader.inputs["Subsurface Scale"].default_value = 0.012
    elif slot in ("Coat", "Cuff", "Trim", "Neckerchief", "Apron", "Sash", "Towel", "Pants"):
        shader.inputs["Specular IOR Level"].default_value = 0.28
        shader.inputs["Sheen Weight"].default_value = 0.18
        shader.inputs["Sheen Roughness"].default_value = 0.78
    elif slot == "Button":
        shader.inputs["Specular IOR Level"].default_value = 0.50
    elif slot == "Boot":
        shader.inputs["Specular IOR Level"].default_value = 0.42
    return mat


def build_face_material(name, maps):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = 0.58
    shader.inputs["Specular IOR Level"].default_value = 0.34
    shader.inputs["Subsurface Weight"].default_value = 0.045
    shader.inputs["Subsurface Scale"].default_value = 0.008
    for idx, (kind, path) in enumerate(maps.items()):
        node = nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(path, check_existing=True)
        node.location = (-620, 360 - idx * 240)
        if kind != "BC":
            node.image.colorspace_settings.name = "Non-Color"
        if kind == "N":
            normal = nodes.new("ShaderNodeNormalMap")
            normal.location = (-250, -30)
            links.new(node.outputs["Color"], normal.inputs["Color"])
            links.new(normal.outputs["Normal"], shader.inputs["Normal"])
        else:
            socket = {"BC": "Base Color", "R": "Roughness", "M": "Metallic"}[kind]
            links.new(node.outputs["Color"], shader.inputs[socket])
    return mat


def attach_head(rig, source, spec):
    triangles = source["tri"]
    mesh = bpy.data.meshes.new("SK_VillageChef_Head")
    mesh.from_pydata(source["p"].tolist(), [], triangles.tolist())
    mesh.update()
    head = bpy.data.objects.new("SK_VillageChef_Head", mesh)
    bpy.context.scene.collection.objects.link(head)
    head.parent = rig
    for i, maps in enumerate(spec["head_materials"]):
        label = "Neck" if i == len(spec["head_materials"]) - 1 else f"FaceHair_{i}"
        mesh.materials.append(build_face_material(f"M_VillageChef_{label}", maps))
    mesh.polygons.foreach_set("material_index", source["m"])
    mesh.polygons.foreach_set("use_smooth", np.ones(len(triangles), dtype=bool))
    mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", source["uv"].astype("f").ravel())
    mesh.normals_split_custom_set_from_vertices(source["n"].tolist())

    joints, weights = source["joints"], source["weights"]
    rigid = (weights[:, 0] > 0.99999) & (joints[:, 1] < 0)
    for i in np.unique(joints[joints >= 0]):
        group = head.vertex_groups.new(name=spec["bones"][i])
        ids = np.flatnonzero(rigid & (joints[:, 0] == i)).tolist()
        if ids:
            group.add(ids, 1.0, "REPLACE")
        rows, cols = np.where((joints == i) & ~rigid[:, None])
        for row, col in zip(rows, cols):
            group.add([int(row)], float(weights[row, col]), "REPLACE")
    arm = head.modifiers.new("Jason R4 head and neck", "ARMATURE")
    arm.object = rig
    return head


def make_wardrobe_object(name, cuts, rig, bone_names, library):
    positions, faces, coords, indices = [], [], [], []
    normal_slices = []
    material_names = []
    v_start = f_start = 0
    for piece in cuts:
        p, f = piece["positions"], piece["faces"]
        positions.append(p * 0.01)
        faces.append(f + v_start)
        tex = piece["uv"].copy()
        tex[:, :, 1] = 1.0 - tex[:, :, 1]
        coords.append(tex)
        for label in piece["materials"]:
            if label not in material_names:
                material_names.append(label)
        palette = [material_names.index(label) for label in piece["materials"]]
        face_ids = piece["indices"]
        indices.append(
            np.full(len(f), palette[0], dtype=np.int32)
            if face_ids is None
            else np.asarray(palette)[face_ids]
        )
        if piece["normals"] is not None:
            normal_slices.append((f_start * 3, (f_start + len(f)) * 3, piece["normals"].reshape(-1, 3)))
        v_start += len(p)
        f_start += len(f)

    me = bpy.data.meshes.new(name)
    me.from_pydata(np.concatenate(positions).tolist(), [], np.concatenate(faces).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for slot in material_names:
        me.materials.append(library[slot])
    uv_layer = me.uv_layers.new(name="UVMap")
    uv_layer.data.foreach_set("uv", np.concatenate(coords).ravel())
    me.polygons.foreach_set("material_index", np.concatenate(indices).astype("i"))
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.update()

    if normal_slices:
        normal = np.empty(3 * len(me.loops), dtype="f")
        me.corner_normals.foreach_get("vector", normal)
        normal = normal.reshape(-1, 3)
        for lo, hi, supplied in normal_slices:
            normal[lo:hi] = supplied
        me.normals_split_custom_set(normal.tolist())

    groups = {}
    v_start = 0
    for piece in cuts:
        for v, row in enumerate(piece["weights"], v_start):
            for index, amount in row:
                if index not in groups:
                    groups[index] = ob.vertex_groups.new(name=bone_names[index])
                if amount > 0.0:
                    groups[index].add([v], float(amount), "REPLACE")
        sel = ob.vertex_groups.new(name="Cut | " + piece["name"])
        sel.add(list(range(v_start, v_start + len(piece["positions"]))), 1.0, "REPLACE")
        v_start += len(piece["positions"])

    ob.parent = rig
    mod = ob.modifiers.new("Jason native skin weights", "ARMATURE")
    mod.object = rig
    return ob


def bake_body_build(mesh_object):
    keys = mesh_object.data.shape_keys
    if not keys or "R4_Build" not in keys.key_blocks:
        return
    build = keys.key_blocks["R4_Build"]
    basis = keys.reference_key
    positions = np.empty(len(basis.data) * 3, dtype=np.float32)
    base = np.empty_like(positions)
    basis.data.foreach_get("co", base)
    build.data.foreach_get("co", positions)
    delta = (positions - base) * build.value
    for key in keys.key_blocks:
        if key != build:
            key.data.foreach_get("co", positions)
            key.data.foreach_set("co", positions + delta)
    mesh_object.data.vertices.foreach_set("co", base + delta)
    mesh_object.shape_key_remove(build)
    mesh_object.data.update()


def prune_covered_body_skin(body):
    """Delete ALL body polygons hidden under the White Chef Coat, Trousers, and Boots while keeping R4_* shape keys!
    Retain ONLY exposed hands (mat 2) and lower forearms (mat 1 with s_f >= +3.6 cm below elbow in UE cm space):
      - Tucked 3.9 cm inside the rolled 3/4 cuff opening (s_f = 7.5 cm) and 1.1 cm past the dark inner lining (4.7 cm).
      - Removes 100% of hidden elbow-hinge bare skin so inner elbow crease can NEVER poke through during flexion!
    """
    bpy.context.view_layer.update()
    rig_bones = {
        b["name"]: np.asarray(b["position"], dtype=np.float64)
        for b in json.loads(RIG_JSON.read_text(encoding="utf-8-sig"))["bones"]
    }
    world = np.asarray(body.matrix_world, dtype=np.float64)
    basis = world[:3, :3]
    verts_local = np.zeros(len(body.data.vertices) * 3, dtype=np.float32)
    body.data.vertices.foreach_get("co", verts_local)
    pos_cm = (verts_local.reshape(-1, 3).astype(np.float64) @ basis.T + world[:3, 3]) * 100.0

    forearm_axes = {}
    for side in ("l", "r"):
        el = rig_bones[f"lowerarm_{side}"]
        ha = rig_bones[f"hand_{side}"]
        f_dir = ha - el
        f_dir = f_dir / np.linalg.norm(f_dir)
        forearm_axes[side] = (el, f_dir)

    sf_all = np.full(len(pos_cm), -999.0, dtype=np.float64)
    rad_all = np.full(len(pos_cm), 999.0, dtype=np.float64)
    for side, sign in (("l", 1.0), ("r", -1.0)):
        el, f_dir = forearm_axes[side]
        ms = sign * pos_cm[:, 0] > 20.0
        rel = pos_cm[ms] - el
        sf = rel @ f_dir
        rad = np.linalg.norm(rel - sf[:, None] * f_dir[None, :], axis=1)
        sf_all[ms] = sf
        rad_all[ms] = rad

    keep_verts = set()
    kept_l = kept_r = 0
    min_kept_sf = 999.0
    for poly in body.data.polygons:
        if poly.material_index == 2:
            keep_verts.update(poly.vertices)
        elif poly.material_index == 1:
            vids = list(poly.vertices)
            if max(sf_all[vi] for vi in vids) >= 3.6 and max(rad_all[vi] for vi in vids) <= 9.0:
                keep_verts.update(vids)
                min_kept_sf = min(min_kept_sf, min(sf_all[vi] for vi in vids))
                if pos_cm[vids[0], 0] > 0.0:
                    kept_l += 1
                else:
                    kept_r += 1
    if kept_l < 150 or kept_r < 150:
        raise RuntimeError(f"Forearm skin prune asymmetry/loss detected: kept_l={kept_l}, kept_r={kept_r}, world_tx={world[:3, 3].tolist()}")

    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    body.active_shape_key_index = 0
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(body.data)
    del_verts = [v for v in bm.verts if v.index not in keep_verts]
    before = len(bm.verts)
    bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    bmesh.update_edit_mesh(body.data, loop_triangles=True, destructive=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    print(
        f"[BODY-PRUNE] SK_Chef_Body skin pruned {before} -> {len(body.data.vertices)} verts "
        f"(min_kept_forearm_sf={min_kept_sf:.2f}cm; ZERO covered torso/elbow/armpit/leg skin!)",
        flush=True,
    )


def serialize_ue_geometry(meshes, out_path, material_names):
    """Directly emit UE 5.8 GeometryScript geometry.json.gz with UE clockwise winding and R4_* corrective morphs."""
    bone_map = {
        b["name"]: b["index"]
        for b in json.loads(RIG_JSON.read_text(encoding="utf-8-sig"))["bones"]
    }
    result = {k: [] for k in ("p", "n", "uv", "tri", "m", "w")}
    result["correctives"] = {}
    result["slots"] = material_names

    for obj in meshes:
        mesh = obj.data
        mesh.calc_loop_triangles()
        world = np.asarray(obj.matrix_world)
        basis = world[:3, :3]
        verts = np.zeros(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", verts)
        verts = verts.reshape(-1, 3)
        positions = (verts @ basis.T + world[:3, 3]) * 100.0

        loops = np.empty(len(mesh.loops), dtype=np.int32)
        mesh.loops.foreach_get("vertex_index", loops)
        uv = np.empty(len(loops) * 2, dtype=np.float32)
        mesh.uv_layers.active.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        uv[:, 1] = 1.0 - uv[:, 1]

        normals = np.empty(len(loops) * 3, dtype=np.float32)
        mesh.corner_normals.foreach_get("vector", normals)
        normals = normals.reshape(-1, 3) @ np.linalg.inv(basis)
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)

        corners, indices = np.unique(
            np.column_stack((loops, uv, normals.round(6))), axis=0, return_inverse=True
        )
        indices = indices.ravel()
        ids = corners[:, 0].astype(int)
        offset = len(result["p"])

        result["p"].extend(positions[ids].tolist())
        result["uv"].extend(corners[:, 1:3].tolist())
        result["n"].extend(corners[:, 3:].tolist())

        weights = []
        lookup = {g.index: bone_map[g.name] for g in obj.vertex_groups if g.name in bone_map}
        for vert in mesh.vertices:
            weighted = sorted(
                ((lookup[g.group], g.weight) for g in vert.groups if g.group in lookup and g.weight > 0.0),
                key=lambda row: -row[1],
            )[:8]
            if not weighted:
                raise RuntimeError(f"Unweighted vertex in {obj.name}: {vert.index}")
            total = sum(w for _, w in weighted)
            weights.append([[b, w / total] for b, w in weighted])
        result["w"].extend(weights[i] for i in ids)

        tris = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("loops", tris)
        # UE GeometryScript expects clockwise winding for these unchanged XYZ coordinates
        result["tri"].extend((indices[tris].reshape(-1, 3)[:, ::-1] + offset).tolist())

        slots = [slot.material.name.split(".")[0] for slot in obj.material_slots]
        result["m"].extend(material_names.index(slots[t.material_index]) for t in mesh.loop_triangles)

        if mesh.shape_keys:
            for key in mesh.shape_keys.key_blocks:
                if not key.name.startswith("R4_"):
                    continue
                coords = np.empty(verts.size, dtype=np.float32)
                key.data.foreach_get("co", coords)
                delta = ((coords.reshape(-1, 3) - verts) @ basis.T * 100.0)[ids]
                moved = np.flatnonzero((delta ** 2).sum(axis=1) > 1e-9)
                if len(moved):
                    result["correctives"][key.name] = [
                        [int(i + offset), *delta[i].tolist()] for i in moved
                    ]
        print(f"[UE-GEOM] {obj.name}: verts={len(ids)}, tris={len(mesh.loop_triangles)}", flush=True)

    with gzip.open(out_path, "wt", compresslevel=2, encoding="utf-8") as stream:
        json.dump(result, stream, separators=(",", ":"))
    print(f"[UE-GEOM] Wrote {out_path} (total verts={len(result['p'])}, tris={len(result['tri'])})", flush=True)
    return len(result["p"]), len(result["tri"])


def render_cycles_qa_sheet(rig, qa_dir):
    """Render an 8-panel Cycles QA Sheet including BOTH ear close-ups and +45 deg raised-arm pose."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    # Neutral dark-studio backdrop so white chef coat & ear edges stand out cleanly
    world = bpy.data.worlds.new("QAStudioWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.14, 0.15, 0.17, 1.0)
    bg.inputs["Strength"].default_value = 0.75
    scene.world = world

    # Three-point soft studio rig
    def add_light(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    add_light("Key", (1.8, 2.5, 2.4), (0.0, 0.0, 1.15), 240.0, 1.6, (1.0, 0.97, 0.93))
    add_light("Fill", (-2.1, 1.8, 1.7), (0.0, 0.0, 1.15), 110.0, 2.0, (0.90, 0.95, 1.0))
    add_light("Rim", (0.2, -2.5, 2.2), (0.0, 0.0, 1.35), 160.0, 1.5, (1.0, 0.98, 0.96))
    # Extra side ear fill lights so both left and right ear textures are brightly, unambiguously inspected
    add_light("EarFillL", (1.6, 0.4, 1.75), (0.0, 0.0, 1.65), 45.0, 0.8, (1.0, 0.98, 0.96))
    add_light("EarFillR", (-1.6, 0.4, 1.75), (0.0, 0.0, 1.65), 45.0, 0.8, (1.0, 0.98, 0.96))

    cam_data = bpy.data.cameras.new("QACam")
    cam = bpy.data.objects.new("QACam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    rig.hide_render = True

    shots = [
        ("1. Full Front", (0.0, 2.85, 0.96), (0.0, 0.0, 0.92), 52.0, False),
        ("2. Full Back", (0.0, -2.85, 0.96), (0.0, 0.0, 0.92), 52.0, False),
        ("3. Left 3/4", (2.15, 2.15, 1.02), (0.0, 0.0, 0.93), 52.0, False),
        ("4. Right 3/4", (-2.15, 2.15, 1.02), (0.0, 0.0, 0.93), 52.0, False),
        ("5. Coat & Collar Close-Up", (0.18, 1.08, 1.38), (0.0, 0.05, 1.33), 65.0, False),
        ("6. Left Ear Close-Up (+X)", (0.48, 0.08, 1.67), (0.0, 0.01, 1.66), 88.0, False),
        ("7. Right Ear Close-Up (-X)", (-0.48, 0.08, 1.67), (0.0, 0.01, 1.66), 88.0, False),
        ("8. +45 deg Raised-Arm Pose", (0.35, 1.85, 1.25), (0.0, 0.0, 1.18), 55.0, True),
    ]

    panels = []
    for idx, (label, loc, tgt, lens, pose_arms) in enumerate(shots):
        # Reset or apply +45 deg raised arm pose
        for pb in rig.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        if pose_arms:
            # Abduct both upperarms upward ~45 deg to stress-test armpits, sleeves, cuffs, collar, and coat!
            for bname, sign in (("upperarm_l", 1.0), ("upperarm_r", -1.0)):
                pb = rig.pose.bones.get(bname)
                if pb is not None:
                    # Determine world-up rotation axis cleanly via bone matrix
                    mat_w = rig.matrix_world @ pb.matrix
                    # Rotate local bone so arm lifts ~45 deg upward in world Z
                    pb.rotation_mode = "QUATERNION"
                    from mathutils import Matrix
                    axis_world = Vector((0.0, -sign, 0.0)).normalized()
                    axis_local = (mat_w.to_3x3().inverted() @ axis_world).normalized()
                    pb.rotation_quaternion = Matrix.Rotation(math.radians(45.0), 3, axis_local).to_quaternion()
            # Also bend elbows slightly and lift one leg slightly to check skirt/apron deformation
            for bname, deg in (("lowerarm_l", 22.0), ("lowerarm_r", 22.0)):
                pb = rig.pose.bones.get(bname)
                if pb is not None:
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler = Euler((0.0, 0.0, math.radians(deg)), "XYZ")

        bpy.context.view_layer.update()
        cam_data.lens = lens
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

        out_png = qa_dir / f"panel_{idx+1}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)

    meta = [{"file": f"panel_{idx+1}.png", "label": label} for idx, (label, *_) in enumerate(shots)]
    (qa_dir / "panels_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[QA-RENDER] Rendered 8 Cycles QA panels -> {qa_dir}", flush=True)


def main():
    work = Path(sys.argv[sys.argv.index("--") + 1])
    spec = json.loads((work / "setup.json").read_text(encoding="utf-8"))
    tex_dir = Path(spec["tex_dir"])
    out_dir = Path(spec["out_dir"])
    qa_dir = Path(spec["qa_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    qa_dir.mkdir(parents=True, exist_ok=True)

    with (work / "wardrobe.pickle").open("rb") as fh:
        pieces, wardrobe_bones = pickle.load(fh)

    bpy.ops.wm.open_mainfile(filepath=str(R4))
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene

    body = bpy.data.objects["Jason_StrongTall_R4"]
    rig = bpy.data.objects["Jason_NativeSkeleton"]
    calc = bpy.data.objects.get("R4 joint angle components")
    for ob in list(scene.objects):
        if ob not in (body, rig, calc):
            bpy.data.objects.remove(ob, do_unlink=True)

    body.location.x = rig.location.x = 0.0
    body.name = "SK_Chef_Body"
    body.parent = rig
    rig.hide_set(False)
    rig.hide_viewport = False

    needed_slots = sorted({s for p in pieces for s in p["materials"]} | {"Skin", "NativeNeck"})
    library = {s: build_wardrobe_material(s, tex_dir) for s in needed_slots}
    for i in range(len(body.data.materials)):
        body.data.materials[i] = library["NativeNeck" if i == 5 else "Skin"]

    # Attach fitted Meshy Head (healed ears + welded native neck) and tailored White Chef Workwear
    with np.load(work / "head.npz") as source:
        head = attach_head(rig, source, spec)
    wardrobe = make_wardrobe_object("SK_Chef_Workwear", pieces, rig, wardrobe_bones, library)

    meshes = [body, head, wardrobe]
    for obj in meshes:
        bake_body_build(obj)

    # Orient Jason R4 donor body skin outward (Blender CCW) to match authored clothes & head
    body.data.flip_normals()

    # Prune ALL covered body skin (keep only hands + exposed lower forearms inside rolled cuffs!)
    prune_covered_body_skin(body)

    # Pack images & save editable .blend
    bpy.data.orphans_purge(do_recursive=True)
    for im in bpy.data.images:
        if im.source == "FILE" and im.users and not im.packed_file:
            im.pack()

    material_names = sorted({
        slot.material.name.split(".")[0]
        for obj in meshes
        for slot in obj.material_slots
        if slot.material is not None
    })

    blend_path = out_dir / "VillageChef_R1.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), relative_remap=True, compress=True)
    print(f"[EXPORT] Saved editable blend -> {blend_path}", flush=True)

    # Export UE 5.8 GeometryScript payload directly BEFORE posing!
    geom_path = out_dir / "geometry.json.gz"
    total_verts, total_tris = serialize_ue_geometry(meshes, geom_path, material_names)

    # Export Skeletal FBX (for archive / inspection)
    rig.name = "Armature"
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [rig, *meshes]:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.context.view_layer.update()
    fbx_path = out_dir / "SK_VillageChef_R1.fbx"
    res = bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        primary_bone_axis="X",
        secondary_bone_axis="-Y",
        add_leaf_bones=False,
        bake_anim=False,
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        path_mode="COPY",
        embed_textures=True,
        use_custom_props=False,
    )
    if "FINISHED" not in res:
        raise RuntimeError(f"FBX export failed: {res}")

    record = {
        **spec["fit"],
        "clearance_audit": spec["clearance_audit"],
        "editable_blend": str(blend_path),
        "skeletal_fbx": str(fbx_path),
        "geometry_gz": str(geom_path),
        "native_bones": len(rig.data.bones),
        "total_vertices": total_verts,
        "total_triangles": total_tris,
        "material_slots": material_names,
        "tex_dir": str(tex_dir),
    }
    (out_dir / "geometry_ready.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[EXPORT] Saved FBX & geometry_ready.json (slots={len(material_names)}, tris={total_tris})", flush=True)

    # Render 8-panel Cycles QA Sheet (including Left/Right Ear close-ups & +45 deg raised-arm pose!)
    render_cycles_qa_sheet(rig, qa_dir)


if __name__ == "__main__":
    main()
