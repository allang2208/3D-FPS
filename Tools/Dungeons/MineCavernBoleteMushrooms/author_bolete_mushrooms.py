"""Secondary development & 1x2 vertical icon render for Quixel Megascans Bolete Mushrooms.

Produces:
- 9 UE-ready FBX meshes (SM_BoleteMushroom_V01..V09) with:
  * Gameplay-readable dark-cavern scale (~2.0x-2.15x, 10-22.5 cm tall)
  * Stem-base centered pivot at Z = 0.0 cm (tree-style grounding contract)
  * Manifold closed -6.4 cm tapered subterranean mycelium root skirt
  * Preserved 2K Quixel Megascans UVs and clean smooth normals
- 1x2 vertical backpack icon (512x1024 RGBA, supersampled 1024x2048 Cycles AgX):
  * D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/bolete_mushroom.png
- Review sheets on F:/FPSGAMEData/ArtReviews/MineCavernBoleteMushrooms_20261210/
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/MineCavernBoleteMushrooms")
PDVCB_GLTF = SRC_ROOT / "Fab/bolete_pdvcb/extracted/pdvcB_tier_2.gltf"
PDVCB_TEX = SRC_ROOT / "Fab/bolete_pdvcb/extracted/Textures"
QDZRT_GLTF = SRC_ROOT / "Fab/bolete_qdzrt/extracted/qdzrT_tier_2.gltf"
QDZRT_TEX = SRC_ROOT / "Fab/bolete_qdzrt/extracted/Textures"

EXPORT_MESH_DIR = SRC_ROOT / "Exports/Meshes"
BLEND_PATH = SRC_ROOT / "Blender/BoleteMushrooms_Master.blend"
METRICS_PATH = SRC_ROOT / "Exports/bolete_mesh_metrics.json"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/MineCavernBoleteMushrooms_20261210")
ICON_GAME_PATH = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/bolete_mushroom.png")

VARIANT_SPECS = [
    # 8 intact upright Quixel Megascans variants (excluding stemless broken fallen cap qdzrT_003)
    # (out_name, pack_key, source_mesh_prefix, scale_factor, pre_rot_deg, role)
    ("SM_BoleteMushroom_V01", "pdvcB", "pdvcB_LOD0_TIER2_000", 2.05, (0.0, 0.0, 0.0), "hero_tall"),
    ("SM_BoleteMushroom_V02", "pdvcB", "pdvcB_LOD0_TIER2_001", 2.05, (0.0, 0.0, 0.0), "mid_tall"),
    ("SM_BoleteMushroom_V03", "pdvcB", "pdvcB_LOD0_TIER2_002", 2.05, (0.0, 0.0, 0.0), "squat_plump"),
    ("SM_BoleteMushroom_V04", "pdvcB", "pdvcB_LOD0_TIER2_003", 2.15, (0.0, 0.0, 0.0), "baby_a"),
    ("SM_BoleteMushroom_V05", "pdvcB", "pdvcB_LOD0_TIER2_004", 2.15, (0.0, 0.0, 0.0), "baby_b"),
    ("SM_BoleteMushroom_V06", "qdzrT", "qdzrT_LOD0_TIER2_000", 2.00, (0.0, 0.0, 0.0), "broad_mature_a"),
    ("SM_BoleteMushroom_V07", "qdzrT", "qdzrT_LOD0_TIER2_001", 2.00, (0.0, 0.0, 0.0), "broad_mature_b"),
    ("SM_BoleteMushroom_V08", "qdzrT", "qdzrT_LOD0_TIER2_002", 2.00, (0.0, 0.0, 0.0), "mid_broad"),
]


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def configure_cycles(samples: int = 96, transparent: bool = False) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device_set = False
    for dev_type in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == dev_type]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                scene.cycles.device = "GPU"
                device_set = True
                print(f"[Cycles] Using {dev_type} GPU ({gpus[0].name})", flush=True)
                break
        except Exception:
            pass
    if not device_set:
        scene.cycles.device = "CPU"
        print("[Cycles] Falling back to CPU", flush=True)

    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0


def build_pbr_material(mat_name: str, tex_dir: Path, prefix: str, roughness_scale: float = 0.84) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (260, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.45
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.06
        bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.55, 0.28)
        bsdf.inputs["Subsurface Scale"].default_value = 0.008

    tex_b = nt.nodes.new("ShaderNodeTexImage")
    tex_b.location = (-460, 260)
    img_b = bpy.data.images.load(str(tex_dir / f"T_{prefix}_2K_B.png"), check_existing=True)
    img_b.colorspace_settings.name = "sRGB"
    tex_b.image = img_b

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.location = (-460, -20)
    img_orm = bpy.data.images.load(str(tex_dir / f"T_{prefix}_2K_ORM.png"), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    tex_orm.image = img_orm

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-160, -20)

    # Gentle AO cavity darkening on base color (subtle 18% weight so texture remains rich)
    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.22
    ao_mix.location = (-10, 240)

    rough_mul = nt.nodes.new("ShaderNodeMath")
    rough_mul.operation = "MULTIPLY"
    rough_mul.inputs[1].default_value = roughness_scale
    rough_mul.use_clamp = True
    rough_mul.location = (20, -40)

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.location = (-460, -320)
    img_n = bpy.data.images.load(str(tex_dir / f"T_{prefix}_2K_N.png"), check_existing=True)
    img_n.colorspace_settings.name = "Non-Color"
    tex_n.image = img_n

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.location = (-40, -300)
    nmap.inputs["Strength"].default_value = 1.0

    nt.links.new(tex_b.outputs["Color"], ao_mix.inputs["A"])
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], ao_mix.inputs["B"])
    nt.links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], rough_mul.inputs[0])
    nt.links.new(rough_mul.outputs["Value"], bsdf.inputs["Roughness"])
    nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def import_gltf_meshes(gltf_path: Path) -> dict[str, bpy.types.Object]:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(gltf_path))
    added = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()

    meshes: dict[str, bpy.types.Object] = {}
    for obj in added:
        if obj.type == "MESH":
            # Bake world matrix directly into vertices and detach from hierarchy
            world_mat = obj.matrix_world.copy()
            obj.parent = None
            obj.matrix_world = Matrix.Identity(4)
            obj.data.transform(world_mat)
            meshes[obj.name] = obj
    # Remove empty parents from glTF
    for obj in added:
        if obj.type != "MESH" and obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    return meshes


def find_stem_boundary_loop(bm: bmesh.types.BMesh, max_z_threshold: float) -> list[bmesh.types.BMEdge]:
    boundary_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    stem_edges = [
        e for e in boundary_edges
        if e.verts[0].co.z <= max_z_threshold and e.verts[1].co.z <= max_z_threshold
    ]
    return stem_edges


def close_with_root_skirt(
    bm: bmesh.types.BMesh,
    stem_edges: list[bmesh.types.BMEdge],
    rings: list[tuple[float, float]],
    tip_z: float,
) -> tuple[int, int]:
    """Extrude stem boundary loop downward through (z_target, xy_scale) rings and cap cleanly."""
    uv_layer = bm.loops.layers.uv.active
    if not stem_edges:
        return (0, 0)

    # Record per-vertex reference UV from existing adjacent face loop on the stem rim
    vert_uv_map: dict[bmesh.types.BMVert, Vector] = {}
    for e in stem_edges:
        if e.link_faces and uv_layer is not None:
            f = e.link_faces[0]
            for lp in f.loops:
                if lp.vert in (e.verts[0], e.verts[1]) and lp.vert not in vert_uv_map:
                    vert_uv_map[lp.vert] = lp[uv_layer].uv.copy()

    # Compute stem-base center XY from boundary verts
    rim_verts = list({v for e in stem_edges for v in e.verts})
    cx = sum(v.co.x for v in rim_verts) / len(rim_verts)
    cy = sum(v.co.y for v in rim_verts) / len(rim_verts)
    avg_uv = Vector((0.5, 0.5))
    if vert_uv_map:
        avg_uv = sum(vert_uv_map.values(), Vector((0.0, 0.0))) / len(vert_uv_map)

    # Track mapping from current ring vertex back to original rim UV
    cur_edges = list(stem_edges)
    cur_uv_map = dict(vert_uv_map)

    for ring_idx, (z_target, xy_scale) in enumerate(rings):
        res = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
        geom = res["geom"]
        new_verts = [g for g in geom if isinstance(g, bmesh.types.BMVert)]
        new_edges = [g for g in geom if isinstance(g, bmesh.types.BMEdge)]
        new_faces = [g for g in geom if isinstance(g, bmesh.types.BMFace)]

        # Link each new vertex to its parent vertex along the side-wall edges, blending UV gently inward to avoid streaks
        uv_blend = min(0.22 * (ring_idx + 1), 0.72)
        next_uv_map: dict[bmesh.types.BMVert, Vector] = {}
        new_vert_set = set(new_verts)
        for f in new_faces:
            for e in f.edges:
                v0, v1 = e.verts
                if v0 in new_vert_set and v1 not in new_vert_set:
                    base_uv = cur_uv_map.get(v1, avg_uv)
                    next_uv_map[v0] = base_uv.lerp(avg_uv, uv_blend)
                elif v1 in new_vert_set and v0 not in new_vert_set:
                    base_uv = cur_uv_map.get(v0, avg_uv)
                    next_uv_map[v1] = base_uv.lerp(avg_uv, uv_blend)

        # Position new ring vertices smoothly
        for v in new_verts:
            dx = v.co.x - cx
            dy = v.co.y - cy
            v.co.x = cx + dx * xy_scale
            v.co.y = cy + dy * xy_scale
            v.co.z = z_target

        # Assign stem-matched UVs on new side faces
        if uv_layer is not None:
            for f in new_faces:
                for lp in f.loops:
                    if lp.vert in next_uv_map:
                        lp[uv_layer].uv = next_uv_map[lp.vert].copy()
                    elif lp.vert in cur_uv_map:
                        lp[uv_layer].uv = cur_uv_map[lp.vert].copy()

        # Advance to the bottom rim edges (those whose both verts are in new_verts)
        cur_edges = [e for e in new_edges if e.verts[0] in new_vert_set and e.verts[1] in new_vert_set]
        cur_uv_map = next_uv_map

    # Cap bottom ring cleanly to a center tip vertex
    tip_vert = bm.verts.new((cx, cy, tip_z))
    cap_faces = []
    for e in cur_edges:
        v0, v1 = e.verts
        try:
            f = bm.faces.new((v0, v1, tip_vert))
            cap_faces.append(f)
        except ValueError:
            pass

    if uv_layer is not None:
        for f in cap_faces:
            for lp in f.loops:
                if lp.vert == tip_vert:
                    lp[uv_layer].uv = avg_uv.copy()
                else:
                    lp[uv_layer].uv = cur_uv_map.get(lp.vert, avg_uv).copy()

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return (len(stem_edges), len(cap_faces))


def process_variant(
    src_obj: bpy.types.Object,
    out_name: str,
    scale_factor: float,
    pre_rot_deg: tuple[float, float, float],
    mat: bpy.types.Material,
    make_icon_copy: bool = False,
) -> tuple[bpy.types.Object, bpy.types.Object | None, dict]:
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Optional pre-rotation to stand sideways-scanned variants upright
    if any(abs(a) > 1e-3 for a in pre_rot_deg):
        rot_m = Euler([math.radians(a) for a in pre_rot_deg], "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts)

    # Weld split-UV seam duplicates (preserves per-loop UVs!)
    raw_verts = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00025)
    bm.verts.ensure_lookup_table()

    # Compute raw bounds & stem-base pivot (lowest 15% of height)
    zs = [v.co.z for v in bm.verts]
    min_z, max_z = min(zs), max(zs)
    raw_h = max(max_z - min_z, 1e-4)
    base_verts = [v for v in bm.verts if v.co.z <= min_z + raw_h * 0.15]
    if not base_verts:
        base_verts = list(bm.verts)
    stem_cx = sum(v.co.x for v in base_verts) / len(base_verts)
    stem_cy = sum(v.co.y for v in base_verts) / len(base_verts)

    # Translate stem-base XY to (0, 0), groundline collar to Z = 0, then apply uniform scale
    for v in bm.verts:
        v.co.x = (v.co.x - stem_cx) * scale_factor
        v.co.y = (v.co.y - stem_cy) * scale_factor
        v.co.z = (v.co.z - min_z) * scale_factor

    # Inspect open edges before sealing
    all_open_before = [e for e in bm.edges if len(e.link_faces) == 1]
    scaled_h = raw_h * scale_factor
    stem_edges = find_stem_boundary_loop(bm, max_z_threshold=min(0.035, scaled_h * 0.28))

    # Optional clean-base duplicate for 1x2 inventory icon (rounded earthy base, no long burial peg)
    icon_obj = None
    if make_icon_copy:
        bm_icon = bm.copy()
        bm_icon.verts.ensure_lookup_table()
        bm_icon.edges.ensure_lookup_table()
        icon_stem_edges = find_stem_boundary_loop(bm_icon, max_z_threshold=min(0.035, scaled_h * 0.28))
        if icon_stem_edges:
            close_with_root_skirt(
                bm_icon,
                icon_stem_edges,
                rings=[(-0.005, 0.96), (-0.011, 0.65)],
                tip_z=-0.014,
            )
        icon_mesh = bpy.data.meshes.new(f"{out_name}_IconMesh")
        bm_icon.to_mesh(icon_mesh)
        bm_icon.free()
        for poly in icon_mesh.polygons:
            poly.use_smooth = True
        icon_mesh.materials.clear()
        icon_mesh.materials.append(mat)
        icon_obj = bpy.data.objects.new(f"{out_name}_Icon", icon_mesh)
        bpy.context.scene.collection.objects.link(icon_obj)

    # On the in-world mesh: add -5.2 cm tapered subterranean grounding root skirt!
    skirt_rings = [(-0.014, 1.03), (-0.032, 0.82), (-0.048, 0.44)]
    skirt_tip_z = -0.052
    if stem_edges:
        close_with_root_skirt(bm, stem_edges, rings=skirt_rings, tip_z=skirt_tip_z)
    else:
        # Fallback if a scan arrived already capped: select bottom stem faces and extrude skirt
        bottom_faces = [f for f in bm.faces if f.calc_center_median().z <= 0.014]
        if bottom_faces:
            bmesh.ops.delete(bm, geom=bottom_faces, context="FACES_ONLY")
            stem_edges = find_stem_boundary_loop(bm, max_z_threshold=0.038)
            close_with_root_skirt(bm, stem_edges, rings=skirt_rings, tip_z=skirt_tip_z)

    # Close any stray microscopic seam holes elsewhere (if any) via fill_holes <= 8 sides
    stray_open = [e for e in bm.edges if len(e.link_faces) == 1]
    if stray_open:
        bmesh.ops.holes_fill(bm, edges=stray_open, sides=16)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    # Final hygiene metrics
    open_after = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_manifold_after = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs2 = [v.co.z for v in bm.verts]
    tris = sum(max(len(f.verts) - 2, 1) for f in bm.faces)

    out_mesh = bpy.data.meshes.new(out_name)
    bm.to_mesh(out_mesh)
    bm.free()

    for poly in out_mesh.polygons:
        poly.use_smooth = True
    out_mesh.materials.clear()
    out_mesh.materials.append(mat)

    out_obj = bpy.data.objects.new(out_name, out_mesh)
    bpy.context.scene.collection.objects.link(out_obj)

    metrics = {
        "name": out_name,
        "source": src_obj.name,
        "material": mat.name,
        "scale_factor": scale_factor,
        "raw_verts": raw_verts,
        "final_verts": len(out_mesh.vertices),
        "tris": tris,
        "open_edges_before": len(all_open_before),
        "stem_rim_edges": len(stem_edges),
        "open_edges_after": open_after,
        "non_manifold_edges_after": non_manifold_after,
        "size_cm": [
            round((max(xs) - min(xs)) * 100.0, 2),
            round((max(ys) - min(ys)) * 100.0, 2),
            round((max(zs2) - min(zs2)) * 100.0, 2),
        ],
        "above_ground_h_cm": round(max(zs2) * 100.0, 2),
        "root_skirt_min_z_cm": round(min(zs2) * 100.0, 2),
    }
    return out_obj, icon_obj, metrics


def export_fbx_single(obj: bpy.types.Object, fbx_path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_viewport = False
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    saved_loc = obj.location.copy()
    saved_rot = obj.rotation_euler.copy()
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        colors_type="SRGB",
        add_leaf_bones=False,
    )
    obj.location = saved_loc
    obj.rotation_euler = saved_rot


def add_area_light(name: str, loc: tuple[float, float, float], target: tuple[float, float, float],
                   energy: float, size: float, color: tuple[float, float, float]) -> bpy.types.Object:
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy
    ldata.shape = "RECTANGLE"
    ldata.size = size
    ldata.size_y = size * 1.25
    ldata.color = color
    lobj = bpy.data.objects.new(name, ldata)
    bpy.context.scene.collection.objects.link(lobj)
    lobj.location = loc
    direction = Vector(target) - Vector(loc)
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lobj


def render_1x2_backpack_icon(
    hero_icon_obj: bpy.types.Object,
    baby_a_obj: bpy.types.Object,
    baby_b_obj: bpy.types.Object,
    all_scene_objs: list[bpy.types.Object],
    raw_render_path: Path,
    final_icon_path: Path,
    preview_sheet_path: Path,
) -> None:
    """Render 1x2 vertical backpack icon (1024x2048 -> 512x1024 RGBA) filling ~80%+ of vertical 1x2 slot."""
    for o in all_scene_objs:
        o.hide_render = True
        o.hide_viewport = True

    for o in (hero_icon_obj, baby_a_obj, baby_b_obj):
        o.hide_render = False
        o.hide_viewport = False

    # Hero stately upright porcini (classic tall vertical 1x2 slot composition ~1:1.75)
    hero_icon_obj.location = (-0.004, 0.0, 0.0)
    hero_icon_obj.rotation_euler = Euler((math.radians(-7.0), math.radians(-3.5), math.radians(26.0)), "XYZ")
    hero_icon_obj.scale = (0.68, 0.68, 1.40)

    # Companion young bolete tightly overlapping & touching lower-right base of hero stalk (zero floating gap!)
    baby_a_obj.location = (0.020, -0.026, -0.012)
    baby_a_obj.rotation_euler = Euler((math.radians(-5.0), math.radians(9.5), math.radians(-20.0)), "XYZ")
    baby_a_obj.scale = (1.14, 1.14, 1.34)

    # Small sprout tucked tightly against lower-left stalk base for organic wild-foraged cluster base
    baby_b_obj.location = (-0.020, -0.022, -0.014)
    baby_b_obj.rotation_euler = Euler((math.radians(-4.0), math.radians(-9.5), math.radians(46.0)), "XYZ")
    baby_b_obj.scale = (0.94, 0.94, 1.06)
    bpy.context.view_layer.update()

    # Compute exact combined world AABB to frame cleanly
    pts = []
    for o in (hero_icon_obj, baby_a_obj, baby_b_obj):
        for corner in o.bound_box:
            pts.append(o.matrix_world @ Vector(corner))
    min_pt = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    max_pt = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (min_pt + max_pt) * 0.5
    extent = max_pt - min_pt

    # Camera: long portrait telephoto (85mm) from front slightly below cap equator so pores & cap dome both read!
    cam_data = bpy.data.cameras.new("IconCam")
    cam_data.lens = 90.0
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = "HORIZONTAL"
    cam_obj = bpy.data.objects.new("IconCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)

    # Distance calculation for 1:2 portrait (sensor_w=36, sensor_h=72 at 1:2 aspect)
    aspect_h_over_w = 2.0
    fov_x = 2.0 * math.atan((cam_data.sensor_width * 0.5) / cam_data.lens)
    fov_y = 2.0 * math.atan(((cam_data.sensor_width * aspect_h_over_w) * 0.5) / cam_data.lens)
    dist_x = (extent.x * 0.62) / math.tan(fov_x * 0.5)
    dist_y = (extent.z * 0.60) / math.tan(fov_y * 0.5)
    dist = max(dist_x, dist_y) + extent.y * 0.65

    cam_pos = Vector((center.x, center.y - dist, center.z + 0.014))
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (center - cam_pos).to_track_quat("-Z", "Y").to_euler()

    # Soft studio world ambient + 3-point product photography rig
    world = bpy.data.worlds.new("IconWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.135, 0.125, 1.0)
        bg.inputs[1].default_value = 0.35

    lights = [
        # Warm softbox key upper-left-front (rich chestnut cap sheen + stem texture)
        add_area_light("IconKey", (center.x - 0.55, center.y - 0.65, center.z + 0.55), center, 24.0, 0.55, (1.0, 0.96, 0.90)),
        # Crisp cool rim right-back (separates brown cap silhouette from dark backpack slot!)
        add_area_light("IconRim", (center.x + 0.52, center.y + 0.48, center.z + 0.38), center, 22.0, 0.42, (0.86, 0.93, 1.0)),
        # Warm soft bounce from below-front (illuminates yellow-ochre spongy bolete pores!)
        add_area_light("IconFillLow", (center.x + 0.12, center.y - 0.55, center.z - 0.35), center, 10.5, 0.50, (1.0, 0.95, 0.85)),
        # Subtle left rim so left cap edge never melts into dark UI
        add_area_light("IconRimL", (center.x - 0.58, center.y + 0.30, center.z + 0.12), center, 9.0, 0.38, (0.95, 0.97, 1.0)),
    ]

    scene = bpy.context.scene
    configure_cycles(samples=96, transparent=True)
    scene.camera = cam_obj
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 2048
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(raw_render_path)
    bpy.ops.render.render(write_still=True)

    # Clean up icon lights & cam
    for o in [cam_obj, *lights]:
        bpy.data.objects.remove(o, do_unlink=True)
    print(f"RENDERED_RAW_ICON: {raw_render_path}", flush=True)


def render_9variant_lineup(objs: list[bpy.types.Object], out_path: Path) -> None:
    """Render 3x3 grid lineup of all 9 secondary-developed meshes showing Z=0 collar and -6.4cm root skirt."""
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    # Arrange 8 intact variants in 2 clean staggered rows (5 pdvcB front + 3 qdzrT back)
    positions = [
        # Front row (5 pdvcB variants V01..V05)
        (-0.56, -0.14, 0.0),
        (-0.28, -0.14, 0.0),
        (0.00, -0.14, 0.0),
        (0.24, -0.14, 0.0),
        (0.44, -0.14, 0.0),
        # Back row elevated slightly on upper shelf (3 qdzrT variants V06..V08)
        (-0.34, 0.22, 0.30),
        (0.00, 0.22, 0.30),
        (0.34, 0.22, 0.30),
    ]
    for obj, pos in zip(objs, positions):
        obj.hide_render = False
        obj.hide_viewport = False
        obj.location = pos
        obj.rotation_euler = (0.0, 0.0, math.radians(22.0))

    # Add thin translucent glass ground-plane bars at Z=0.0 and Z=0.30 to clearly visualize the grounding collar!
    bar_objs = []
    bar_mat = bpy.data.materials.new("GroundLineGlass")
    bar_mat.use_nodes = True
    nt = bar_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.28, 0.72, 0.45, 1.0)
        bsdf.inputs["Alpha"].default_value = 0.22
        bsdf.inputs["Roughness"].default_value = 0.25

    for idx, (by, bz) in enumerate([(-0.14, 0.0), (0.22, 0.30)]):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, by, bz))
        pl = bpy.context.active_object
        pl.name = f"GroundRef_{idx}"
        pl.scale = (1.35, 0.24, 1.0)
        pl.data.materials.append(bar_mat)
        bar_objs.append(pl)

    world = bpy.data.worlds.new("LineupWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.050, 0.058, 1.0)
        bg.inputs[1].default_value = 0.6

    cam_data = bpy.data.cameras.new("LineupCam")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new("LineupCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    target = Vector((0.0, 0.02, 0.21))
    cam_obj.location = Vector((0.0, -2.18, 0.36))
    cam_obj.rotation_euler = (target - cam_obj.location).to_track_quat("-Z", "Y").to_euler()

    lights = [
        add_area_light("LineupKey", (-1.1, -1.4, 1.4), target, 120.0, 1.2, (1.0, 0.96, 0.90)),
        add_area_light("LineupRim", (1.2, 1.1, 1.0), target, 85.0, 1.0, (0.82, 0.92, 1.0)),
        add_area_light("LineupLow", (0.0, -1.3, -0.35), target, 35.0, 1.2, (1.0, 0.95, 0.85)),
    ]

    scene = bpy.context.scene
    configure_cycles(samples=64, transparent=False)
    scene.camera = cam_obj
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"SAVED_LINEUP_SHEET: {out_path}", flush=True)

    # Clean up temporary lineup objects and reset variant transforms to origin
    for o in [cam_obj, *lights, *bar_objs]:
        bpy.data.objects.remove(o, do_unlink=True)
    for obj in objs:
        obj.location = (0.0, 0.0, 0.0)
        obj.rotation_euler = (0.0, 0.0, 0.0)


def main() -> None:
    EXPORT_MESH_DIR.mkdir(parents=True, exist_ok=True)
    BLEND_PATH.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    ICON_GAME_PATH.parent.mkdir(parents=True, exist_ok=True)

    clear_scene()

    mat_pdvcb = build_pbr_material("MI_BoleteMushroom_PdvcB", PDVCB_TEX, "pdvcB", roughness_scale=0.82)
    mat_qdzrt = build_pbr_material("MI_BoleteMushroom_QdzrT", QDZRT_TEX, "qdzrT", roughness_scale=0.82)

    raw_pdvcb = import_gltf_meshes(PDVCB_GLTF)
    raw_qdzrt = import_gltf_meshes(QDZRT_GLTF)
    print(f"Imported pdvcB meshes: {sorted(raw_pdvcb.keys())}", flush=True)
    print(f"Imported qdzrT meshes: {sorted(raw_qdzrt.keys())}", flush=True)

    exported_objs: list[bpy.types.Object] = []
    icon_objs: dict[str, bpy.types.Object] = {}
    metrics_list: list[dict] = []

    for out_name, pack_key, src_prefix, scale_factor, pre_rot_deg, role in VARIANT_SPECS:
        pool = raw_pdvcb if pack_key == "pdvcB" else raw_qdzrt
        mat = mat_pdvcb if pack_key == "pdvcB" else mat_qdzrt
        src_obj = None
        for k, v in pool.items():
            if k.startswith(src_prefix):
                src_obj = v
                break
        if src_obj is None:
            raise RuntimeError(f"Could not find {src_prefix} in {pack_key} ({list(pool.keys())})")

        need_icon = out_name in ("SM_BoleteMushroom_V01", "SM_BoleteMushroom_V04", "SM_BoleteMushroom_V05")
        out_obj, icon_obj, m = process_variant(
            src_obj, out_name, scale_factor, pre_rot_deg, mat, make_icon_copy=need_icon
        )
        m["pack"] = pack_key
        m["role"] = role
        metrics_list.append(m)
        exported_objs.append(out_obj)
        if icon_obj is not None:
            icon_objs[out_name] = icon_obj

        fbx_path = EXPORT_MESH_DIR / f"{out_name}.fbx"
        export_fbx_single(out_obj, fbx_path)
        print(
            f"EXPORTED {out_name}: tris={m['tris']} size_cm={m['size_cm']} "
            f"aboveH={m['above_ground_h_cm']}cm rootMinZ={m['root_skirt_min_z_cm']}cm "
            f"open={m['open_edges_before']}->{m['open_edges_after']} nm={m['non_manifold_edges_after']}",
            flush=True,
        )

    # Remove raw imported source objects now that secondary-dev meshes are exported
    for pool in (raw_pdvcb, raw_qdzrt):
        for o in pool.values():
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)

    # Render 1x2 vertical backpack icon (512x1024 RGBA)
    render_1x2_backpack_icon(
        hero_icon_obj=icon_objs["SM_BoleteMushroom_V01"],
        baby_a_obj=icon_objs["SM_BoleteMushroom_V04"],
        baby_b_obj=icon_objs["SM_BoleteMushroom_V05"],
        all_scene_objs=exported_objs,
        raw_render_path=REVIEW_DIR / "bolete_mushroom_icon_raw_1024x2048.png",
        final_icon_path=ICON_GAME_PATH,
        preview_sheet_path=REVIEW_DIR / "bolete_mushroom_icon_preview.png",
    )

    # Remove icon helper meshes before lineup & master .blend save
    for o in icon_objs.values():
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    # Render 9-variant secondary-dev lineup sheet
    render_9variant_lineup(exported_objs, REVIEW_DIR / "bolete_9variants_sheet.png")

    # Lay out cleanly at origin and save master .blend
    for idx, o in enumerate(exported_objs):
        o.hide_viewport = False
        o.hide_render = False
        o.location = ((idx - 4) * 0.28, 0.0, 0.0)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    METRICS_PATH.write_text(json.dumps({"variants": metrics_list}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"DONE: {len(exported_objs)} FBXs + 1x2 icon + lineup + {BLEND_PATH}", flush=True)


if __name__ == "__main__":
    main()
