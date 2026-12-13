"""Secondary development & 1x1 backpack icon render for Quixel Megascans White Button Mushroom (双孢菇).

Produces:
- 6 UE-ready watertight FBX meshes (SM_WhiteButtonMushroom_V01..V06) with:
  * Gameplay-readable dark-cavern scale (~2.50x-2.95x, 8.2-16.8 cm above-ground height)
  * Clean horizontal bisect at stem base -> exact Z=0.0 cm groundline collar pivot
  * Watertight closed -5.2 cm tapered subterranean mycelium root skirt (0% floating on cave rock)
  * Preserved 2K Quixel Megascans UVs and clean smooth normals
- 1x1 backpack icon (1024x1024 Cycles AgX -> postprocessed to 512x512 RGBA):
  * D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/white_button_mushroom.png
- Review sheets on F:/FPSGAMEData/ArtReviews/MineCavernWhiteButtonMushrooms_20261213/
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/MineCavernWhiteButtonMushrooms")
PDWW2_GLTF = SRC_ROOT / "Fab/white_button_pdww2/extracted/pdww2_tier_2.gltf"
PDWW2_TEX = SRC_ROOT / "Fab/white_button_pdww2/extracted/Textures"

EXPORT_MESH_DIR = SRC_ROOT / "Exports/Meshes"
BLEND_PATH = SRC_ROOT / "Blender/WhiteButtonMushrooms_Master.blend"
METRICS_PATH = SRC_ROOT / "Exports/white_button_mesh_metrics.json"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/MineCavernWhiteButtonMushrooms_20261213")

# All 6 intact upright Quixel Megascans White Button Mushroom variants (pdww2)
# (out_name, source_mesh_prefix, scale_factor, trim_bottom_cm, role)
VARIANT_SPECS = [
    ("SM_WhiteButtonMushroom_V01", "pdww2_LOD0_TIER2_003", 2.72, 3.1, "hero_broad"),
    ("SM_WhiteButtonMushroom_V02", "pdww2_LOD0_TIER2_002", 2.50, 0.9, "hero_tall"),
    ("SM_WhiteButtonMushroom_V03", "pdww2_LOD0_TIER2_001", 2.60, 0.6, "mid_stout"),
    ("SM_WhiteButtonMushroom_V04", "pdww2_LOD0_TIER2_005", 2.75, 0.5, "mid_dome"),
    ("SM_WhiteButtonMushroom_V05", "pdww2_LOD0_TIER2_000", 2.60, 0.6, "baby_closed_tall"),
    ("SM_WhiteButtonMushroom_V06", "pdww2_LOD0_TIER2_004", 2.95, 0.4, "baby_plump"),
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
    scene.view_settings.exposure = -0.15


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
        bsdf.inputs["Specular IOR Level"].default_value = 0.42
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.08
        bsdf.inputs["Subsurface Radius"].default_value = (0.95, 0.82, 0.65)
        bsdf.inputs["Subsurface Scale"].default_value = 0.007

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

    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.24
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
            world_mat = obj.matrix_world.copy()
            obj.parent = None
            obj.matrix_world = Matrix.Identity(4)
            obj.data.transform(world_mat)
            meshes[obj.name] = obj
    for obj in added:
        if obj.type != "MESH" and obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    return meshes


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

    vert_uv_map: dict[bmesh.types.BMVert, Vector] = {}
    for e in stem_edges:
        if e.link_faces and uv_layer is not None:
            f = e.link_faces[0]
            for lp in f.loops:
                if lp.vert in (e.verts[0], e.verts[1]) and lp.vert not in vert_uv_map:
                    vert_uv_map[lp.vert] = lp[uv_layer].uv.copy()

    rim_verts = list({v for e in stem_edges for v in e.verts})
    cx = sum(v.co.x for v in rim_verts) / len(rim_verts)
    cy = sum(v.co.y for v in rim_verts) / len(rim_verts)
    avg_uv = Vector((0.5, 0.5))
    if vert_uv_map:
        avg_uv = sum(vert_uv_map.values(), Vector((0.0, 0.0))) / len(vert_uv_map)

    cur_edges = list(stem_edges)
    cur_uv_map = dict(vert_uv_map)

    for ring_idx, (z_target, xy_scale) in enumerate(rings):
        res = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
        geom = res["geom"]
        new_verts = [g for g in geom if isinstance(g, bmesh.types.BMVert)]
        new_edges = [g for g in geom if isinstance(g, bmesh.types.BMEdge)]
        new_faces = [g for g in geom if isinstance(g, bmesh.types.BMFace)]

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

        for v in new_verts:
            dx = v.co.x - cx
            dy = v.co.y - cy
            v.co.x = cx + dx * xy_scale
            v.co.y = cy + dy * xy_scale
            v.co.z = z_target

        if uv_layer is not None:
            for f in new_faces:
                for lp in f.loops:
                    if lp.vert in next_uv_map:
                        lp[uv_layer].uv = next_uv_map[lp.vert].copy()
                    elif lp.vert in cur_uv_map:
                        lp[uv_layer].uv = cur_uv_map[lp.vert].copy()

        cur_edges = [e for e in new_edges if e.verts[0] in new_vert_set and e.verts[1] in new_vert_set]
        cur_uv_map = next_uv_map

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
    trim_bottom_cm: float,
    mat: bpy.types.Material,
    make_icon_copy: bool = False,
) -> tuple[bpy.types.Object, bpy.types.Object | None, dict]:
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Weld UV-split vertices (preserves loop UVs cleanly)
    raw_verts = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00025)
    bm.verts.ensure_lookup_table()

    # Scale uniformly after shifting raw min_z to 0
    min_z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.x *= scale_factor
        v.co.y *= scale_factor
        v.co.z = (v.co.z - min_z) * scale_factor

    # Clean horizontal plane bisect across the closed stem bottom to open a tidy ring for root skirt extrusion
    trim_m = trim_bottom_cm * 0.01
    all_geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(
        bm,
        geom=all_geom,
        dist=0.0001,
        plane_co=Vector((0.0, 0.0, trim_m)),
        plane_no=Vector((0.0, 0.0, 1.0)),
        use_snap_center=False,
        clear_outer=False,
        clear_inner=True,
    )
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Center stem collar XY at (0, 0) and put cut plane strictly at Z = 0.000 m
    stem_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    rim_verts = list({v for e in stem_edges for v in e.verts})
    if not rim_verts:
        raise RuntimeError(f"{out_name}: bisect_plane produced no stem rim edges at trim={trim_bottom_cm}cm")
    stem_cx = sum(v.co.x for v in rim_verts) / len(rim_verts)
    stem_cy = sum(v.co.y for v in rim_verts) / len(rim_verts)
    for v in bm.verts:
        v.co.x -= stem_cx
        v.co.y -= stem_cy
        v.co.z -= trim_m

    # Optional clean rounded-base duplicate for 1x1 backpack icon (no deep burial skirt)
    icon_obj = None
    if make_icon_copy:
        bm_icon = bm.copy()
        bm_icon.verts.ensure_lookup_table()
        bm_icon.edges.ensure_lookup_table()
        icon_rim = [e for e in bm_icon.edges if len(e.link_faces) == 1]
        close_with_root_skirt(
            bm_icon,
            icon_rim,
            rings=[(-0.004, 0.94), (-0.009, 0.60)],
            tip_z=-0.011,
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

    # In-world mesh: closed -5.2 cm tapered subterranean mycelium root skirt (identical grounding contract as Bolete!)
    skirt_rings = [(-0.014, 1.03), (-0.032, 0.82), (-0.048, 0.44)]
    skirt_tip_z = -0.052
    close_with_root_skirt(bm, stem_edges, rings=skirt_rings, tip_z=skirt_tip_z)

    stray_open = [e for e in bm.edges if len(e.link_faces) == 1]
    if stray_open:
        bmesh.ops.holes_fill(bm, edges=stray_open, sides=16)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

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
        "trim_bottom_cm": trim_bottom_cm,
        "raw_verts": raw_verts,
        "final_verts": len(out_mesh.vertices),
        "tris": tris,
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
        "cap_radius_cm": round(max(max(xs) - min(xs), max(ys) - min(ys)) * 50.0, 2),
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
    ldata.size_y = size * 1.15
    ldata.color = color
    lobj = bpy.data.objects.new(name, ldata)
    bpy.context.scene.collection.objects.link(lobj)
    lobj.location = loc
    direction = Vector(target) - Vector(loc)
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lobj


def render_1x1_backpack_icon(
    dome_obj: bpy.types.Object,
    closed_obj: bpy.types.Object,
    baby_obj: bpy.types.Object,
    all_scene_objs: list[bpy.types.Object],
    raw_render_path: Path,
) -> None:
    """Render crisp 1x1 square backpack icon (1024x1024 RGBA) showing a unified 3-piece white button bouquet."""
    for o in all_scene_objs:
        o.hide_render = True
        o.hide_viewport = True

    active_icons = [dome_obj, closed_obj, baby_obj]
    for o in active_icons:
        o.hide_render = False
        o.hide_viewport = False

    # 1) Hero stately classic domed white button mushroom center-back (anchors a tall cohesive ~1:1 pyramid!)
    dome_obj.location = (0.002, 0.012, 0.006)
    dome_obj.rotation_euler = Euler((math.radians(-10.0), math.radians(-5.0), math.radians(22.0)), "XYZ")
    dome_obj.scale = (1.16, 1.16, 1.34)

    # 2) Iconic snowy-white smooth closed button nestled tightly overlapping lower-left stalk base
    closed_obj.location = (-0.038, -0.026, -0.010)
    closed_obj.rotation_euler = Euler((math.radians(-6.0), math.radians(-11.0), math.radians(38.0)), "XYZ")
    closed_obj.scale = (1.12, 1.12, 1.06)

    # 3) Plump baby button tucked tightly overlapping lower-right stalk base (zero gap!)
    baby_obj.location = (0.036, -0.030, -0.012)
    baby_obj.rotation_euler = Euler((math.radians(-8.0), math.radians(11.0), math.radians(-28.0)), "XYZ")
    baby_obj.scale = (1.12, 1.12, 1.12)
    bpy.context.view_layer.update()

    pts = []
    for o in active_icons:
        for corner in o.bound_box:
            pts.append(o.matrix_world @ Vector(corner))
    min_pt = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    max_pt = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (min_pt + max_pt) * 0.5
    extent = max_pt - min_pt

    cam_data = bpy.data.cameras.new("IconCam")
    cam_data.lens = 88.0
    cam_data.sensor_width = 36.0
    cam_obj = bpy.data.objects.new("IconCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)

    fov = 2.0 * math.atan((cam_data.sensor_width * 0.5) / cam_data.lens)
    dist = max(extent.x, extent.z) * 0.62 / math.tan(fov * 0.5) + extent.y * 0.72
    cam_pos = Vector((center.x, center.y - dist * 0.96, center.z + dist * 0.24))
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (center - cam_pos).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("IconWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.11, 0.115, 0.125, 1.0)
        bg.inputs[1].default_value = 0.28

    # Sculpted studio lighting specifically balanced for creamy-white caps (zero highlight clipping!)
    lights = [
        add_area_light("IconKey", (center.x - 0.56, center.y - 0.58, center.z + 0.54), center, 16.0, 0.55, (1.0, 0.97, 0.92)),
        add_area_light("IconRimR", (center.x + 0.56, center.y + 0.45, center.z + 0.35), center, 15.0, 0.45, (0.85, 0.92, 1.0)),
        add_area_light("IconFillLow", (center.x + 0.10, center.y - 0.55, center.z - 0.32), center, 6.2, 0.50, (1.0, 0.94, 0.86)),
        add_area_light("IconRimL", (center.x - 0.58, center.y + 0.32, center.z + 0.12), center, 6.5, 0.40, (0.92, 0.96, 1.0)),
    ]

    scene = bpy.context.scene
    configure_cycles(samples=96, transparent=True)
    scene.camera = cam_obj
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(raw_render_path)
    bpy.ops.render.render(write_still=True)

    for o in [cam_obj, *lights]:
        bpy.data.objects.remove(o, do_unlink=True)
    print(f"RENDERED_RAW_ICON: {raw_render_path}", flush=True)


def render_6variant_lineup(objs: list[bpy.types.Object], out_path: Path) -> None:
    """Render 6-variant lineup showing Z=0 collar and -5.2cm closed subterranean root skirt."""
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    positions = [
        (-0.46, 0.0, 0.0),
        (-0.27, 0.0, 0.0),
        (-0.08, 0.0, 0.0),
        ( 0.11, 0.0, 0.0),
        ( 0.28, 0.0, 0.0),
        ( 0.43, 0.0, 0.0),
    ]
    for obj, pos in zip(objs, positions):
        obj.hide_render = False
        obj.hide_viewport = False
        obj.location = pos
        obj.rotation_euler = (0.0, 0.0, math.radians(18.0))

    bar_mat = bpy.data.materials.new("GroundLineGlass")
    bar_mat.use_nodes = True
    bsdf = bar_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.28, 0.72, 0.45, 1.0)
        bsdf.inputs["Alpha"].default_value = 0.24
        bsdf.inputs["Roughness"].default_value = 0.25

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0))
    pl = bpy.context.active_object
    pl.name = "GroundRef"
    pl.scale = (1.18, 0.22, 1.0)
    pl.data.materials.append(bar_mat)

    world = bpy.data.worlds.new("LineupWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.052, 0.062, 1.0)
        bg.inputs[1].default_value = 0.55

    cam_data = bpy.data.cameras.new("LineupCam")
    cam_data.lens = 55.0
    cam_obj = bpy.data.objects.new("LineupCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    target = Vector((-0.01, 0.0, 0.06))
    cam_obj.location = Vector((-0.01, -1.62, 0.22))
    cam_obj.rotation_euler = (target - cam_obj.location).to_track_quat("-Z", "Y").to_euler()

    lights = [
        add_area_light("LineupKey", (-0.9, -1.2, 1.1), target, 72.0, 1.1, (1.0, 0.97, 0.92)),
        add_area_light("LineupRim", (1.0, 0.9, 0.8), target, 58.0, 0.9, (0.84, 0.92, 1.0)),
        add_area_light("LineupLow", (0.0, -1.1, -0.25), target, 22.0, 1.0, (1.0, 0.95, 0.88)),
    ]

    scene = bpy.context.scene
    configure_cycles(samples=64, transparent=False)
    scene.camera = cam_obj
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 720
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"SAVED_LINEUP_SHEET: {out_path}", flush=True)

    for o in [cam_obj, *lights, pl]:
        bpy.data.objects.remove(o, do_unlink=True)
    for obj in objs:
        obj.location = (0.0, 0.0, 0.0)
        obj.rotation_euler = (0.0, 0.0, 0.0)


def main() -> None:
    EXPORT_MESH_DIR.mkdir(parents=True, exist_ok=True)
    BLEND_PATH.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    clear_scene()
    mat_pdww2 = build_pbr_material("MI_WhiteButtonMushroom_Pdww2", PDWW2_TEX, "pdww2", roughness_scale=0.84)
    raw_pdww2 = import_gltf_meshes(PDWW2_GLTF)
    print(f"Imported pdww2 meshes: {sorted(raw_pdww2.keys())}", flush=True)

    exported_objs: list[bpy.types.Object] = []
    icon_objs: dict[str, bpy.types.Object] = {}
    metrics_list: list[dict] = []

    for out_name, src_prefix, scale_factor, trim_cm, role in VARIANT_SPECS:
        src_obj = next((v for k, v in raw_pdww2.items() if k.startswith(src_prefix)), None)
        if src_obj is None:
            raise RuntimeError(f"Could not find {src_prefix} in {list(raw_pdww2.keys())}")

        need_icon = out_name in (
            "SM_WhiteButtonMushroom_V04",
            "SM_WhiteButtonMushroom_V05",
            "SM_WhiteButtonMushroom_V06",
        )
        out_obj, icon_obj, m = process_variant(
            src_obj, out_name, scale_factor, trim_cm, mat_pdww2, make_icon_copy=need_icon
        )
        m["pack"] = "pdww2"
        m["role"] = role
        metrics_list.append(m)
        exported_objs.append(out_obj)
        if icon_obj is not None:
            icon_objs[out_name] = icon_obj

        fbx_path = EXPORT_MESH_DIR / f"{out_name}.fbx"
        export_fbx_single(out_obj, fbx_path)
        print(
            f"EXPORTED {out_name}: tris={m['tris']} size_cm={m['size_cm']} capR={m['cap_radius_cm']}cm "
            f"aboveH={m['above_ground_h_cm']}cm rootMinZ={m['root_skirt_min_z_cm']}cm "
            f"open={m['open_edges_after']} nm={m['non_manifold_edges_after']}",
            flush=True,
        )

    for o in raw_pdww2.values():
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    render_1x1_backpack_icon(
        dome_obj=icon_objs["SM_WhiteButtonMushroom_V04"],
        closed_obj=icon_objs["SM_WhiteButtonMushroom_V05"],
        baby_obj=icon_objs["SM_WhiteButtonMushroom_V06"],
        all_scene_objs=exported_objs,
        raw_render_path=REVIEW_DIR / "white_button_mushroom_icon_raw_1024x1024.png",
    )

    for o in icon_objs.values():
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    render_6variant_lineup(exported_objs, REVIEW_DIR / "white_button_6variants_sheet.png")

    for idx, o in enumerate(exported_objs):
        o.hide_viewport = False
        o.hide_render = False
        o.location = ((idx - 2.5) * 0.22, 0.0, 0.0)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    METRICS_PATH.write_text(json.dumps({"variants": metrics_list}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"DONE: {len(exported_objs)} FBXs + 1x1 icon + lineup + {BLEND_PATH}", flush=True)


if __name__ == "__main__":
    main()
