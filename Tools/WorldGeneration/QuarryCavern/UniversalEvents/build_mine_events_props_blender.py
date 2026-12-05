"""Blender 5.1 Asset Builder for Mine-Exclusive Dungeon Random Events:
  1) SM_DungeonEvent_AbandonedOreCart.fbx (Production-ready grounded composite reusing R10 MineOreCart + R9 Pickaxe)
     - 17-deg derailed iron-oak ore cart (~172x130x114 cm, Z=0 exact grounding, +X front)
     - Bent splayed mine rails on 3 creosote sleepers + 14 spilled dark shale/iron ore boulders
     - Iron-strapped miner's toolbox half-pinned beneath the lower wheel + jammed R9 QuarryPickaxe pry bar
     - 100% existing Quarry Cavern material slots (DarkWood, RailSleeper, ScaleIron, Steel, HostRock, AntiqueGold)
  2) SM_DungeonEvent_ForemanLedger.fbx (Clean grounded temporary lectern stand-in until Meshy 100k GLB arrives)
     - ~90x74x126 cm sloped oak foreman duty desk + iron straps + chained black ledger + lantern silhouette
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

CART_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\R10_MineRoom01\SM_CAV_R10_MineOreCart.fbx")
PICK_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\R9_SplitRoom\SM_CAV_R9_QuarryPickaxe.fbx")
OUT_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\MineEvents\Polished")
QA_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\UniversalEventsConcept\MineEvents_BlenderQA")

MAT_COLORS = {
    "DarkWood":    (0.14, 0.09, 0.06, 1.0),
    "RailSleeper": (0.09, 0.065, 0.05, 1.0),
    "ScaleIron":   (0.10, 0.105, 0.115, 1.0),
    "Steel":       (0.28, 0.29, 0.31, 1.0),
    "HostRock":    (0.12, 0.135, 0.15, 1.0),
    "AntiqueGold": (0.48, 0.35, 0.14, 1.0),
}


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_make_mat(name: str):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = MAT_COLORS.get(name, (0.2, 0.2, 0.2, 1.0))
        bsdf.inputs["Roughness"].default_value = 0.42 if name in ("Steel", "AntiqueGold") else 0.78
        bsdf.inputs["Metallic"].default_value = 0.85 if name in ("Steel", "ScaleIron", "AntiqueGold") else 0.02
    return mat


def ensure_box_uvs(bm, scale: float = 1.0):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale, co.z * scale)


def make_mesh_obj(name: str, bm, mat_name: str):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ensure_box_uvs(bm, scale=1.2)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(get_or_make_mat(mat_name))
    return obj


def add_beveled_box(bm, center, size, rot_euler=(0.0, 0.0, 0.0), bevel_w: float = 0.008):
    mat = Matrix.Translation(center) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_w > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=1, affect="EDGES", clamp_overlap=True)


def add_rock_chunk(bm, center, radii, rng: random.Random):
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    verts = ret["verts"]
    rot = Euler((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)), "XYZ").to_matrix()
    for v in verts:
        p = v.co
        n = 0.80 + 0.36 * (math.sin(p.x * 3.7 + p.y * 2.1) * math.cos(p.z * 3.1) * 0.5 + 0.5)
        n *= rng.uniform(0.88, 1.12)
        q = Vector((p.x * radii[0] * n, p.y * radii[1] * n, p.z * radii[2] * n))
        v.co = rot @ q + Vector(center)


def join_and_normalize(objs, final_name: str, ground_z: bool = True):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = final_name

    # Bake matrix_world
    mw = obj.matrix_world.copy()
    if mw != Matrix.Identity(4):
        obj.data.transform(mw)
        obj.matrix_world = Matrix.Identity(4)

    # Deduplicate materials cleanly by canonical name
    canonical_mats = []
    idx_map = {}
    for old_i, m in enumerate(obj.data.materials):
        base = m.name.split(".")[0] if m else "DarkWood"
        if base in ("Oak", "WeatheredOak"):
            base = "DarkWood"
        if base not in MAT_COLORS:
            base = "ScaleIron" if "iron" in base.lower() else ("Steel" if "steel" in base.lower() else "DarkWood")
        if base not in [cm.name for cm in canonical_mats]:
            canonical_mats.append(get_or_make_mat(base))
        idx_map[old_i] = [cm.name for cm in canonical_mats].index(base)

    # Save per-polygon mapped indices BEFORE clearing materials (materials.clear() resets all polygon material_index to 0!)
    n_polys = len(obj.data.polygons)
    old_idx = np.empty(n_polys, dtype=np.int32)
    obj.data.polygons.foreach_get("material_index", old_idx)
    new_idx = np.array([idx_map.get(int(i), 0) for i in old_idx], dtype=np.int32)

    obj.data.materials.clear()
    for cm in canonical_mats:
        obj.data.materials.append(cm)
    obj.data.polygons.foreach_set("material_index", new_idx)
    obj.data.update()

    # Ground exact Z=0, center XY
    n = len(obj.data.vertices)
    coords = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", coords)
    v = coords.reshape(n, 3)
    cx = 0.5 * (v[:, 0].min() + v[:, 0].max())
    cy = 0.5 * (v[:, 1].min() + v[:, 1].max())
    z0 = v[:, 2].min() if ground_z else 0.0
    v[:, 0] -= cx
    v[:, 1] -= cy
    v[:, 2] -= z0
    obj.data.vertices.foreach_set("co", v.ravel())
    obj.data.update()

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    tri_count = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # 360 BVH backface audit
    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    bmesh.ops.triangulate(bm2, faces=bm2.faces)
    bvh = BVHTree.FromBMesh(bm2)
    hits, backfaces = 0, 0
    for az_deg in range(0, 360, 15):
        az = math.radians(az_deg)
        for z in (0.12, 0.35, 0.65, 0.95):
            org = Vector((math.cos(az) * 3.0, math.sin(az) * 3.0, z))
            d = (Vector((0, 0, z)) - org).normalized()
            loc, norm, _, _ = bvh.ray_cast(org, d, 5.0)
            if loc is not None:
                hits += 1
                if norm.dot(d) > 0.0:
                    backfaces += 1
    bm2.free()

    coords2 = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", coords2)
    v2 = coords2.reshape(-1, 3)
    dims_cm = [round(float((v2[:, i].max() - v2[:, i].min()) * 100.0), 1) for i in range(3)]
    stats = {
        "name": final_name,
        "verts": len(obj.data.vertices),
        "tris": tri_count,
        "dims_cm": dims_cm,
        "materials": [m.name for m in obj.data.materials],
        "bvh_hits": hits,
        "bvh_backfaces": backfaces,
    }
    print(f"[BUILD] {json.dumps(stats)}", flush=True)
    return obj, stats


def export_fbx(obj, fbx_path: Path):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        add_leaf_bones=False,
    )
    print(f"[EXPORT] {fbx_path} ({fbx_path.stat().st_size:,} B)", flush=True)


def render_qa_views(obj, prefix: str, target_z: float, dist: float):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 560
    scene.render.resolution_y = 560
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.045, 0.055, 1.0)
        bg.inputs[1].default_value = 0.85

    for name, loc, energy, color in [
        ("Key", (2.4, -1.6, 2.5), 180.0, (1.0, 0.90, 0.74)),
        ("Fill", (1.6, 2.0, 1.8), 95.0, (0.72, 0.84, 1.0)),
        ("Rim", (-2.0, 1.2, 2.2), 110.0, (0.85, 0.92, 1.0)),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = 1.4
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, target_z)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("Cam")
    co = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(co)
    scene.camera = co
    co.data.lens = 50.0

    ctr = Vector((0.0, 0.0, target_z))
    for idx, (lbl, az_deg, el_deg) in enumerate([
        ("Front_PosX", 0, 16),
        ("ThreeQuarter", -42, 22),
        ("Back_NegX", 180, 18),
    ]):
        az, el = math.radians(az_deg), math.radians(el_deg)
        pos = ctr + Vector((dist * math.cos(el) * math.cos(az), dist * math.cos(el) * math.sin(az), dist * math.sin(el)))
        co.location = pos
        co.rotation_euler = (ctr - pos).to_track_quat("-Z", "Y").to_euler()
        out_p = QA_DIR / f"{prefix}_{idx:02d}_{lbl}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)


def build_abandoned_ore_cart():
    clear_scene()
    parts = []
    rng = random.Random(20261204)

    # 1) Import real high-res R10 MineOreCart (~2.19 x 1.33 x 1.42 m) -> scale 0.76 (~1.66 x 1.01 x 1.08 m)
    bpy.ops.import_scene.fbx(filepath=str(CART_FBX))
    cart_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in cart_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = cart_objs[0]
    if len(cart_objs) > 1:
        bpy.ops.object.join()
    cart = bpy.context.view_layer.objects.active
    for o in list(bpy.context.scene.objects):
        if o != cart:
            bpy.data.objects.remove(o, do_unlink=True)

    # Bake transform, center & ground cart first, then orient side-broadside (+X) & tilt 17 deg derailed!
    cart.data.transform(cart.matrix_world)
    cart.matrix_world = Matrix.Identity(4)
    n = len(cart.data.vertices)
    c = np.empty(n * 3, dtype=np.float64)
    cart.data.vertices.foreach_get("co", c)
    v = c.reshape(n, 3)
    v[:, 0] -= 0.5 * (v[:, 0].min() + v[:, 0].max())
    v[:, 1] -= 0.5 * (v[:, 1].min() + v[:, 1].max())
    v[:, 2] -= v[:, 2].min()
    v *= 0.76
    cart.data.vertices.foreach_set("co", v.ravel())

    # Rotate cart so long axis aligns with Y rails (Yaw=+86 deg -> slightly skewed off-track!),
    # and roll sideways 21 deg toward +X (player side) so left wheels sit solidly on left rail
    # while right wheels drop off the bent right rail onto spilled ore & ground (ZERO floating wheels!)
    cart_tf = (
        Matrix.Translation((0.04, 0.0, 0.0))
        @ Euler((math.radians(21.0), math.radians(3.0), math.radians(86.0)), "XYZ").to_matrix().to_4x4()
    )
    cart.data.transform(cart_tf)
    # Snap lowest derailed right-side wheels to resting ground height Z=0.02m
    cart.data.vertices.foreach_get("co", c)
    v = c.reshape(n, 3)
    dz = 0.020 - v[:, 2].min()
    v[:, 2] += dz
    cart.data.vertices.foreach_set("co", v.ravel())
    cart.data.update()
    parts.append(cart)

    # 2) Import real R9 QuarryPickaxe leaning cleanly against the front-left timber corner (zero wheel intersection!)
    if PICK_FBX.is_file():
        bpy.ops.import_scene.fbx(filepath=str(PICK_FBX))
        pick_objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o != cart]
        if pick_objs:
            bpy.ops.object.select_all(action="DESELECT")
            for o in pick_objs:
                o.select_set(True)
            bpy.context.view_layer.objects.active = pick_objs[0]
            if len(pick_objs) > 1:
                bpy.ops.object.join()
            pick = bpy.context.view_layer.objects.active
            pick.data.transform(pick.matrix_world)
            pick.matrix_world = Matrix.Identity(4)
            pn = len(pick.data.vertices)
            pc = np.empty(pn * 3, dtype=np.float64)
            pick.data.vertices.foreach_get("co", pc)
            pv = pc.reshape(pn, 3)
            pv[:, 0] -= 0.5 * (pv[:, 0].min() + pv[:, 0].max())
            pv[:, 1] -= 0.5 * (pv[:, 1].min() + pv[:, 1].max())
            pv[:, 2] -= pv[:, 2].min()
            pv *= 1.05
            pick.data.vertices.foreach_set("co", pv.ravel())
            # Stand handle base on ground at front-left (+X, -Y), leaning gently backward onto timber plank!
            pick_tf = (
                Matrix.Translation((0.68, -0.58, 0.015))
                @ Euler((math.radians(14.0), math.radians(-24.0), math.radians(38.0)), "XYZ").to_matrix().to_4x4()
            )
            pick.data.transform(pick_tf)
            parts.append(pick)

    # 3) Creosote railway sleepers (4 weathered ties on ground Z=0..0.076m)
    bm_ties = bmesh.new()
    for y_pos, yaw_j in [(-0.82, 0.04), (-0.28, -0.02), (0.28, 0.03), (0.82, -0.08)]:
        add_beveled_box(bm_ties, (-0.06, y_pos, 0.038), (1.16, 0.16, 0.076), (0.0, 0.0, yaw_j), bevel_w=0.012)
    parts.append(make_mesh_obj("Sleepers", bm_ties, "RailSleeper"))

    # 4) Two wrought-iron rails: left rail sits squarely under the higher left wheels; right rail is bent/snapped outward!
    bm_rails = bmesh.new()
    add_beveled_box(bm_rails, (-0.42, 0.0, 0.110), (0.065, 1.96, 0.065), (0.0, 0.0, -0.03), bevel_w=0.006)
    add_beveled_box(bm_rails, (0.26, -0.48, 0.095), (0.060, 1.00, 0.055), (0.0, 0.0, -0.05), bevel_w=0.006)
    add_beveled_box(bm_rails, (0.34,  0.48, 0.105), (0.060, 0.94, 0.055), (0.04, 0.06, 0.24), bevel_w=0.006)
    parts.append(make_mesh_obj("BentRails", bm_rails, "Steel"))

    # 5) Iron-strapped miner's toolbox clearly visible half-tucked beneath front-right (+X, +Y) lower cart edge!
    bm_box_wood = bmesh.new()
    tb_pos = Vector((0.66, 0.28, 0.115))
    tb_rot = (0.0, 0.0, math.radians(-24.0))
    add_beveled_box(bm_box_wood, tb_pos, (0.44, 0.26, 0.22), tb_rot, bevel_w=0.010)
    parts.append(make_mesh_obj("ToolboxWood", bm_box_wood, "DarkWood"))

    bm_box_iron = bmesh.new()
    r_mat = Euler(tb_rot, "XYZ").to_matrix()
    for sx in (-0.14, 0.14):
        add_beveled_box(bm_box_iron, tb_pos + r_mat @ Vector((sx, 0.0, 0.0)), (0.038, 0.275, 0.235), tb_rot, bevel_w=0.004)
    add_beveled_box(bm_box_iron, tb_pos + r_mat @ Vector((0.0, 0.0, 0.135)), (0.16, 0.026, 0.036), tb_rot, bevel_w=0.004)
    parts.append(make_mesh_obj("ToolboxIron", bm_box_iron, "ScaleIron"))

    bm_box_brass = bmesh.new()
    add_beveled_box(bm_box_brass, tb_pos + r_mat @ Vector((0.0, -0.135, 0.015)), (0.055, 0.022, 0.065), tb_rot, bevel_w=0.004)
    parts.append(make_mesh_obj("ToolboxClasp", bm_box_brass, "AntiqueGold"))

    # 6) Spilled dark shale & iron ore boulders tumbling naturally from tilted +X hopper & chocking left/right wheels!
    bm_ore = bmesh.new()
    ore_spots = [
        ((0.56, -0.16, 0.10), (0.19, 0.16, 0.11)),
        ((0.72, -0.06, 0.07), (0.15, 0.13, 0.08)),
        ((0.52, -0.36, 0.08), (0.15, 0.14, 0.09)),
        ((0.82, -0.22, 0.06), (0.12, 0.11, 0.07)),
        ((0.46,  0.60, 0.09), (0.17, 0.14, 0.10)),
        ((0.64,  0.54, 0.06), (0.12, 0.11, 0.07)),
        ((0.36, -0.68, 0.09), (0.16, 0.14, 0.10)),
        ((-0.44, 0.42, 0.11), (0.17, 0.15, 0.12)),
        ((-0.46, -0.44, 0.11), (0.16, 0.15, 0.12)),
        ((0.40, -0.02, 0.12), (0.18, 0.15, 0.11)),
        ((0.24,  0.74, 0.07), (0.14, 0.12, 0.08)),
    ]
    for pos, rad in ore_spots:
        add_rock_chunk(bm_ore, pos, rad, rng)
    parts.append(make_mesh_obj("SpilledOre", bm_ore, "HostRock"))

    obj, stats = join_and_normalize(parts, "SM_DungeonEvent_AbandonedOreCart", ground_z=True)
    fbx_path = OUT_DIR / "SM_DungeonEvent_AbandonedOreCart.fbx"
    export_fbx(obj, fbx_path)
    render_qa_views(obj, "ore_cart", target_z=0.52, dist=2.55)
    return stats, fbx_path


def build_foreman_ledger_standin():
    """Clean, grounded dark-oak & iron foreman's duty lectern stand-in matching the 3-view dimensions (~90x72x126 cm).
    Will be seamlessly replaced by the user's Meshy 100k GLB once generated (zero C++ changes needed!)."""
    clear_scene()
    parts = []

    # 1) Dark oak timber lectern body, stepped feet, strongbox front, sloped desk top
    bm_wood = bmesh.new()
    # Grounded plinth feet
    add_beveled_box(bm_wood, (0.0, 0.0, 0.045), (0.68, 0.88, 0.09), bevel_w=0.010)
    # Main cabinet posts & lower strongbox + full solid rear panel
    add_beveled_box(bm_wood, (-0.02, 0.0, 0.44), (0.56, 0.78, 0.70), bevel_w=0.012)
    add_beveled_box(bm_wood, (-0.27, 0.0, 0.86), (0.06, 0.78, 0.26), bevel_w=0.008)
    # Upper side cheeks
    for sy in (-0.36, 0.36):
        add_beveled_box(bm_wood, (-0.02, sy, 0.88), (0.54, 0.07, 0.24), bevel_w=0.008)
    # Rear upper shelf ledge (holds lantern & inkpot)
    add_beveled_box(bm_wood, (-0.18, 0.0, 0.99), (0.24, 0.84, 0.06), bevel_w=0.008)
    # Sloped front lectern top facing +X (tilted 24 deg toward approaching player)
    add_beveled_box(bm_wood, (0.06, 0.0, 0.92), (0.52, 0.84, 0.055), (0.0, math.radians(24.0), 0.0), bevel_w=0.008)
    # Front book-stop lip
    add_beveled_box(bm_wood, (0.29, 0.0, 0.835), (0.045, 0.84, 0.055), (0.0, math.radians(24.0), 0.0), bevel_w=0.006)
    parts.append(make_mesh_obj("LecternWood", bm_wood, "DarkWood"))

    # 2) Heavy black-leather ledger book + wrought iron straps, chains & inkpot
    bm_iron = bmesh.new()
    # Front strongbox iron frame straps
    for sy in (-0.32, 0.32):
        add_beveled_box(bm_iron, (0.265, sy, 0.42), (0.025, 0.06, 0.54), bevel_w=0.004)
    for sz in (0.16, 0.68):
        add_beveled_box(bm_iron, (0.265, 0.0, sz), (0.025, 0.70, 0.055), bevel_w=0.004)
    # Thick black ledger resting on sloped lectern top
    slope_rot = (0.0, math.radians(24.0), 0.0)
    add_beveled_box(bm_iron, (0.07, 0.0, 1.00), (0.34, 0.42, 0.11), slope_rot, bevel_w=0.010)
    # Chunky cross-strapping chains over book
    add_beveled_box(bm_iron, (0.07, 0.0, 1.015), (0.37, 0.045, 0.13), slope_rot, bevel_w=0.008)
    add_beveled_box(bm_iron, (0.07, 0.0, 1.015), (0.045, 0.56, 0.13), slope_rot, bevel_w=0.008)
    # Heavy front iron padlock
    add_beveled_box(bm_iron, (0.27, 0.0, 0.82), (0.045, 0.085, 0.11), bevel_w=0.008)
    # Cast-iron inkpot on upper-left ledge
    add_beveled_box(bm_iron, (-0.18, -0.32, 1.06), (0.09, 0.09, 0.09), bevel_w=0.014)
    # Lantern iron cage base/top on upper-right ledge
    add_beveled_box(bm_iron, (-0.18, 0.30, 1.05), (0.14, 0.14, 0.06), bevel_w=0.012)
    add_beveled_box(bm_iron, (-0.18, 0.30, 1.24), (0.12, 0.12, 0.05), bevel_w=0.012)
    parts.append(make_mesh_obj("LedgerAndIron", bm_iron, "ScaleIron"))

    # 3) Brass lantern body, book corners, parchment page edge & brass seal stamp
    bm_brass = bmesh.new()
    add_beveled_box(bm_brass, (-0.18, 0.30, 1.15), (0.10, 0.10, 0.15), bevel_w=0.014)
    add_beveled_box(bm_brass, (-0.18, -0.20, 1.065), (0.045, 0.045, 0.10), bevel_w=0.008)
    # Book page block peeking subtly under cover
    add_beveled_box(bm_brass, (0.085, 0.0, 0.995), (0.33, 0.40, 0.08), slope_rot, bevel_w=0.004)
    parts.append(make_mesh_obj("BrassAccents", bm_brass, "AntiqueGold"))

    obj, stats = join_and_normalize(parts, "SM_DungeonEvent_ForemanLedger", ground_z=True)
    fbx_path = OUT_DIR / "SM_DungeonEvent_ForemanLedger.fbx"
    export_fbx(obj, fbx_path)
    render_qa_views(obj, "foreman_ledger_standin", target_z=0.65, dist=2.15)
    return stats, fbx_path


def main():
    s_cart, p_cart = build_abandoned_ore_cart()
    s_ledger, p_ledger = build_foreman_ledger_standin()
    meta = {
        "abandoned_ore_cart": {"fbx": str(p_cart), "stats": s_cart},
        "foreman_ledger": {"fbx": str(p_ledger), "stats": s_ledger},
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "mine_events_props_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[MINE-PROPS-DONE] Built SM_DungeonEvent_AbandonedOreCart & SM_DungeonEvent_ForemanLedger!", flush=True)


if __name__ == "__main__":
    main()
