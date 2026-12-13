"""Blender 5.1 Meshy GLB Processor for Mine-Exclusive Gold Event #15:
「奇怪的洞穴蘑菇 (strangeCaveMushroom)」 + Epic Special Cooking Ingredient 「洞穴荧光紫蘑菇」

Outputs (Dual-Drive Standard):
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/StrangeCaveMushroom/:
      SM_DungeonEvent_StrangeCaveMushroom.fbx       (162 cm tall hero prop, +X front, -18 cm buried wet-rock skirt, Col.R fungal mask)
      SM_Item_CavernGlowingPurpleMushroom.fbx       (20 cm tall dropped Epic item world pickup, shares exact body material = +0 MB VRAM)
      Textures/T_CAV_StrangeCaveMushroom_{BC,ORM,N,Emissive}.png (2048x2048 calibrated PBR + surgical violet/teal bioluminescence)
      strange_cave_mushroom_metadata.json
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/cavern_glowing_purple_mushroom.png (512x512 RGBA Cycles studio inventory icon)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
import mathutils
from mathutils import Vector
import numpy as np

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/StrangeCaveMushroom")
GLB_PATH = SRC_DIR / "Raw" / "Meshy_AI_Whispering_Mushroom_Grove_20261209_texture_remesh_quad.glb"
TEX_DIR = SRC_DIR / "Textures"
FBX_PATH = SRC_DIR / "SM_DungeonEvent_StrangeCaveMushroom.fbx"
PICKUP_FBX_PATH = SRC_DIR / "SM_Item_CavernGlowingPurpleMushroom.fbx"
META_PATH = SRC_DIR / "strange_cave_mushroom_metadata.json"
ICON_OUT_PATH = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/cavern_glowing_purple_mushroom.png")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/StrangeCaveMushroom_20261210")

TARGET_HEIGHT_M = 1.62    # 162 cm tall eye-level eerie cavern landmark
GROUND_BURY_M   = 0.032   # Seat visible raw rock mound at -3.2 cm
SKIRT_DEPTH_M   = 0.180   # Extend watertight rocky foundation skirt down to -18.0 cm for sloped water banks
SKIRT_FLARE_M   = 0.095   # Organic +9.5 cm outward rocky taper below floor line
PICKUP_HEIGHT_M = 0.21    # 21 cm tall dropped Epic ingredient pickup mesh


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def save_resized_png(img: bpy.types.Image, dst: Path, size: int = 2048, is_normal: bool = False) -> tuple[int, int]:
    """Saves packed Blender image cleanly to 2048x2048 PNG using native bpy.data.images + numpy."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Save original packed pixels first, then load from disk to scale cleanly
    raw_tmp = dst.with_suffix(".raw4k.png")
    img.filepath_raw = str(raw_tmp)
    img.file_format = "PNG"
    img.save()
    cp = bpy.data.images.load(str(raw_tmp))
    cp.colorspace_settings.name = "Non-Color" if is_normal else "sRGB"
    if cp.size[0] != size or cp.size[1] != size:
        cp.scale(size, size)
    if is_normal:
        arr = np.empty(size * size * 4, dtype=np.float32)
        cp.pixels.foreach_get(arr)
        arr = arr.reshape((size, size, 4))
        n = arr[:, :, :3] * 2.0 - 1.0
        nlen = np.linalg.norm(n, axis=2, keepdims=True)
        n = n / np.maximum(nlen, 1e-4)
        arr[:, :, :3] = np.clip(n * 0.5 + 0.5, 0.0, 1.0)
        arr[:, :, 3] = 1.0
        cp.pixels.foreach_set(arr.ravel())
    cp.filepath_raw = str(dst)
    cp.file_format = "PNG"
    cp.save()
    sz = (int(cp.size[0]), int(cp.size[1]))
    bpy.data.images.remove(cp)
    raw_tmp.unlink(missing_ok=True)
    return sz


def build_bioluminescent_emissive_map(bc_path: Path, dst_path: Path) -> dict:
    """Synthesizes a crisp, moody 2K purple-cyan bioluminescent emissive map directly from BC via numpy."""
    bc_img = bpy.data.images.load(str(bc_path))
    bc_img.colorspace_settings.name = "Non-Color"
    w, h = int(bc_img.size[0]), int(bc_img.size[1])
    raw = np.empty(w * h * 4, dtype=np.float32)
    bc_img.pixels.foreach_get(raw)
    bpy.data.images.remove(bc_img)
    # Non-Color returns encoded sRGB [0..1] directly from PNG; measure perceptual chroma cleanly
    bc = raw.reshape((h, w, 4))[:, :, :3]
    r, g, b = bc[:, :, 0], bc[:, :, 1], bc[:, :, 2]

    # 1) Sea-teal / turquoise mineral veins & cyan gill recesses (G & B clearly dominate R)
    teal_score = np.clip(((g + b) * 0.5 - r - 0.015) * 6.5, 0.0, 1.0) * np.clip((b - 0.16) * 3.0, 0.0, 1.0)
    teal_mask = np.power(teal_score, 1.25)

    # 2) Bruised violet / purple fungal cap pigment & bud flecks (B > G + 0.025 and R > G + 0.01)
    violet_diff = np.minimum(b - g - 0.022, r - g - 0.008)
    violet_score = np.clip(violet_diff * 11.0, 0.0, 1.0) * np.clip((b - 0.14) * 3.2, 0.0, 1.0)
    violet_mask = np.power(violet_score, 1.25)

    # 3) Warm pale amber spore nodules on the stem
    amber_score = np.clip((r - b - 0.10) * 4.2, 0.0, 1.0) * np.clip((g - b - 0.04) * 5.0, 0.0, 1.0) * np.clip((r - 0.34) * 3.2, 0.0, 1.0)
    amber_mask = np.power(amber_score, 1.5) * 0.50

    em = np.zeros((h, w, 4), dtype=np.float32)
    em[:, :, 0] = np.clip(teal_mask * 0.18 + violet_mask * 0.68 + amber_mask * 0.92, 0.0, 1.0)
    em[:, :, 1] = np.clip(teal_mask * 0.94 + violet_mask * 0.22 + amber_mask * 0.56, 0.0, 1.0)
    em[:, :, 2] = np.clip(teal_mask * 1.00 + violet_mask * 1.00 + amber_mask * 0.14, 0.0, 1.0)
    em[:, :, 3] = 1.0

    em_img = bpy.data.images.new("_tmp_em", width=w, height=h, alpha=False)
    em_img.colorspace_settings.name = "sRGB"
    em_img.pixels.foreach_set(em.ravel())
    em_img.filepath_raw = str(dst_path)
    em_img.file_format = "PNG"
    em_img.save()
    bpy.data.images.remove(em_img)
    return {
        "teal_coverage_pct": round(float((teal_mask > 0.15).mean() * 100.0), 2),
        "violet_coverage_pct": round(float((violet_mask > 0.15).mean() * 100.0), 2),
        "amber_coverage_pct": round(float((amber_mask > 0.15).mean() * 100.0), 2),
    }


def add_wet_slate_ground_skirt(obj: bpy.types.Object) -> dict:
    """Adds a watertight, UV-matched outward-flared wet dark-slate foundation skirt below the base
    mound extending down to Z = -18.0 cm so uneven water-bank cavern floors NEVER show air gaps."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")

    n_sec = 96
    sector_best = [None] * n_sec

    vert_uv = {}
    for f in bm.faces:
        for lp in f.loops:
            v = lp.vert
            if v.co.z <= 0.14 and v.index not in vert_uv:
                vert_uv[v.index] = (float(lp[uv_layer].uv.x), float(lp[uv_layer].uv.y))

    for v in bm.verts:
        if -0.05 <= v.co.z <= 0.12:
            ang = math.atan2(v.co.y, v.co.x)
            sec = int(((ang + math.pi) / math.tau) * n_sec) % n_sec
            r = math.hypot(v.co.x, v.co.y)
            cur = sector_best[sec]
            if cur is None or r > cur[0]:
                uv = vert_uv.get(v.index, (0.5, 0.5))
                sector_best[sec] = (r, float(v.co.x), float(v.co.y), float(v.co.z), uv[0], uv[1])

    valid_secs = [i for i in range(n_sec) if sector_best[i] is not None]
    if len(valid_secs) < 16:
        raise RuntimeError(f"Insufficient base perimeter sectors found: {len(valid_secs)}")
    for i in range(n_sec):
        if sector_best[i] is None:
            best_j = min(valid_secs, key=lambda j: min(abs(i - j), n_sec - abs(i - j)))
            sector_best[i] = sector_best[best_j]

    ring0, ring1, ring2 = [], [], []
    uvs_ring = []
    for i in range(n_sec):
        r, x, y, z, u, w = sector_best[i]
        prev_r = sector_best[(i - 1) % n_sec][0]
        next_r = sector_best[(i + 1) % n_sec][0]
        r_sm = 0.25 * prev_r + 0.50 * r + 0.25 * next_r
        ang = math.atan2(y, x)
        ux, uy = math.cos(ang), math.sin(ang)
        rock_n = 0.015 * math.sin(ang * 7.0 + 0.4) + 0.010 * math.cos(ang * 11.0 - 1.2)

        # Ring 0 tucked cleanly inside solid boulder base (Z=+0.030 m); Ring 1 bevel shoulder; Ring 2 deep anchor at -18 cm
        p0 = Vector((ux * max(0.08, r_sm - 0.032), uy * max(0.08, r_sm - 0.032), 0.030))
        p1 = Vector((ux * (r_sm + 0.012 + rock_n), uy * (r_sm + 0.012 + rock_n), -0.022))
        p2 = Vector((ux * (r_sm + SKIRT_FLARE_M + rock_n * 1.4), uy * (r_sm + SKIRT_FLARE_M + rock_n * 1.4), -SKIRT_DEPTH_M))

        ring0.append(bm.verts.new(p0))
        ring1.append(bm.verts.new(p1))
        ring2.append(bm.verts.new(p2))
        uvs_ring.append((u, w))

    def stitch_ring(ra, rb):
        for i in range(n_sec):
            jn = (i + 1) % n_sec
            f = bm.faces.new((ra[i], rb[i], rb[jn], ra[jn]))
            f.smooth = True
            f.material_index = 0
            u0, w0 = uvs_ring[i]
            u1, w1 = uvs_ring[jn]
            for lp, uv_pt in zip(f.loops, ((u0, w0), (u0, w0), (u1, w1), (u1, w1))):
                lp[uv_layer].uv = uv_pt

    stitch_ring(ring0, ring1)
    stitch_ring(ring1, ring2)

    c_top = bm.verts.new(Vector((0.0, 0.0, 0.034)))
    c_bot = bm.verts.new(Vector((0.0, 0.0, -SKIRT_DEPTH_M)))
    for i in range(n_sec):
        jn = (i + 1) % n_sec
        u0, w0 = uvs_ring[i]
        ft = bm.faces.new((c_top, ring0[i], ring0[jn]))
        ft.material_index = 0
        for lp in ft.loops:
            lp[uv_layer].uv = (u0, w0)
        fb = bm.faces.new((c_bot, ring2[jn], ring2[i]))
        fb.material_index = 0
        for lp in fb.loops:
            lp[uv_layer].uv = (u0, w0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[-n_sec * 4:])
    bm.to_mesh(me)
    bm.free()
    me.update()
    return {
        "skirt_sectors": n_sec,
        "skirt_bottom_z_cm": round(-SKIRT_DEPTH_M * 100.0, 2),
        "skirt_flare_cm": round(SKIRT_FLARE_M * 100.0, 2),
    }


def paint_fungal_glow_mask_vertex_color(me: bpy.types.Mesh, z_rock_top_m: float, z_fungal_full_m: float):
    """Writes a clean linear vertex color attribute `Col`:
      - Col.R = 0.0 on mossy slate rock mound & wood base (Z <= z_rock_top_m), ramping smoothly to 1.0 on fungal caps/gills!
      - Col.G = 1.0 on the 3 small front juvenile purple buds (x > 0.08, z in [0.18..0.46]) so they also shimmer softly!
      - Col.B = 1.0, Col.A = 1.0
    """
    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    ca = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index]
            z = float(v.co.z)
            x = float(v.co.x)
            y = float(v.co.y)
            # Main tall mushrooms + right honeycomb cap + left small cap glow mask (excludes bottom rock mound!)
            main_mask = smoothstep(z_rock_top_m, z_fungal_full_m, z)
            # Also include the 3 front-center juvenile purple buds sitting right on the front rock lip (x > 0.10, |y| < 0.25, z > 0.24)
            d_buds = math.hypot(x - 0.26, y + 0.06)
            bud_mask = (1.0 - smoothstep(0.14, 0.26, d_buds)) * smoothstep(0.22, 0.32, z)
            # Exclude rotting dark timber log on the left-front edge (y < -0.22, z < 0.52)
            wood_suppress = 1.0 - (smoothstep(-0.22, -0.38, y) * (1.0 - smoothstep(0.42, 0.56, z)))
            glow_w = clamp(max(main_mask, bud_mask) * wood_suppress, 0.0, 1.0)
            ca.data[li].color = (glow_w, glow_w, 1.0, 1.0)
    me.update()


def render_epic_inventory_icon(obj: bpy.types.Object, bc_path: Path, orm_path: Path, nrm_path: Path, em_path: Path):
    """Renders a crisp 512x512 transparent RGBA studio inventory icon directly from the real 3D mushroom
    model with rich purple-cyan bioluminescent Epic mood lighting (zero background, tight framing)."""
    ICON_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    # Build rich Cycles PBR + selective bioluminescent shader for the icon render
    mat = obj.data.materials[0]
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = bpy.data.images.load(str(bc_path))
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = bpy.data.images.load(str(orm_path)); t_orm.image.colorspace_settings.name = "Non-Color"
    t_nrm = nt.nodes.new("ShaderNodeTexImage"); t_nrm.image = bpy.data.images.load(str(nrm_path)); t_nrm.image.colorspace_settings.name = "Non-Color"
    t_em = nt.nodes.new("ShaderNodeTexImage"); t_em.image = bpy.data.images.load(str(em_path))

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap"); nrm_map.inputs["Strength"].default_value = 1.0
    col_attr = nt.nodes.new("ShaderNodeAttribute"); col_attr.attribute_name = "Col"
    em_mul = nt.nodes.new("ShaderNodeVectorMath"); em_mul.operation = "MULTIPLY"

    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(t_nrm.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(t_em.outputs["Color"], em_mul.inputs[0])
    nt.links.new(col_attr.outputs["Color"], em_mul.inputs[1])
    nt.links.new(em_mul.outputs["Vector"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.65

    # Studio 3-point Epic lighting: soft cool-white key + violet-cyan cavern rim + warm under-fill for gills
    world = bpy.data.worlds.new("IconWorld")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.06, 0.055, 0.09, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.65

    def add_area(name, loc, tgt, energy, color, size):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = color; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    target = Vector((0.0, -0.02, 0.78))
    add_area("Key",  (2.4, -1.5, 2.1), target, 260.0, (0.95, 0.93, 1.00), 1.8)
    add_area("Rim",  (-1.8, 1.6, 2.0), target, 220.0, (0.58, 0.72, 1.00), 1.6)
    add_area("Fill", (2.1,  1.2, 0.45), target, 95.0, (0.85, 0.62, 1.00), 1.4)

    cam_d = bpy.data.cameras.new("IconCam")
    cam_d.lens = 58
    cam = bpy.data.objects.new("IconCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = Vector((2.65, -0.62, 1.05))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()

    scene.render.filepath = str(ICON_OUT_PATH)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    t0 = time.time()
    if not GLB_PATH.exists():
        raise FileNotFoundError(f"Missing archived Meshy GLB: {GLB_PATH}")
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh objects found in GLB")

    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SM_DungeonEvent_StrangeCaveMushroom"
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)

    bc_img  = bpy.data.images.get("texture_0")
    orm_img = bpy.data.images.get("texture_0_metallic_roughness")
    nrm_img = bpy.data.images.get("normal")
    if not (bc_img and orm_img and nrm_img):
        raise RuntimeError(f"Missing expected Meshy textures: {[i.name for i in bpy.data.images]}")

    bc_path  = TEX_DIR / "T_CAV_StrangeCaveMushroom_BC.png"
    orm_path = TEX_DIR / "T_CAV_StrangeCaveMushroom_ORM.png"
    nrm_path = TEX_DIR / "T_CAV_StrangeCaveMushroom_N.png"
    em_path  = TEX_DIR / "T_CAV_StrangeCaveMushroom_Emissive.png"

    bc_size  = save_resized_png(bc_img,  bc_path,  size=2048, is_normal=False)
    orm_size = save_resized_png(orm_img, orm_path, size=2048, is_normal=False)
    nrm_size = save_resized_png(nrm_img, nrm_path, size=2048, is_normal=True)
    em_stats = build_bioluminescent_emissive_map(bc_path, em_path)

    # Rotate +90 deg around Z so verified raw -Y FRONT (mother mushroom + 3 tiny front buds + left timber + right honeycomb)
    # faces Blender +X == UE +X (with axis_forward="-Y", axis_up="Z")!
    me = obj.data
    rot_z_pos90 = mathutils.Matrix.Rotation(math.pi * 0.5, 4, "Z")
    me.transform(rot_z_pos90)

    verts_co = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    min_v = verts_co.min(axis=0)
    max_v = verts_co.max(axis=0)
    raw_h = float(max_v[2] - min_v[2])
    scale = (TARGET_HEIGHT_M + GROUND_BURY_M) / raw_h
    cx = 0.5 * (min_v[0] + max_v[0])
    cy = 0.5 * (min_v[1] + max_v[1])
    min_z = float(min_v[2])

    mat_norm = (
        mathutils.Matrix.Translation(Vector((0.0, 0.0, -GROUND_BURY_M)))
        @ mathutils.Matrix.Scale(scale, 4)
        @ mathutils.Matrix.Translation(Vector((-cx, -cy, -min_z)))
    )
    me.transform(mat_norm)
    me.update()

    # Single clean named material slot
    mat_body = bpy.data.materials.new("M_CAV_StrangeCaveMushroom_Body")
    mat_body.use_nodes = True
    me.materials.clear()
    me.materials.append(mat_body)
    for p in me.polygons:
        p.material_index = 0
        p.use_smooth = True

    # Paint fungal bioluminescence vertex mask BEFORE exporting pickup & BEFORE adding skirt
    # (First export clean miniature 21 cm dropped Epic item pickup mesh seated cleanly at Z=0!)
    pickup_me = me.copy()
    pickup_me.name = "SM_Item_CavernGlowingPurpleMushroom"
    p_verts = np.array([[v.co.x, v.co.y, v.co.z] for v in pickup_me.vertices], dtype=np.float64)
    p_minz = float(p_verts[:, 2].min())
    p_h = float(p_verts[:, 2].max() - p_minz)
    p_scale = PICKUP_HEIGHT_M / max(1e-4, p_h)
    pickup_me.transform(
        mathutils.Matrix.Scale(p_scale, 4)
        @ mathutils.Matrix.Translation(Vector((0.0, 0.0, -p_minz)))
    )
    paint_fungal_glow_mask_vertex_color(pickup_me, z_rock_top_m=0.055, z_fungal_full_m=0.085)
    pickup_obj = bpy.data.objects.new("SM_Item_CavernGlowingPurpleMushroom", pickup_me)
    bpy.context.scene.collection.objects.link(pickup_obj)
    bpy.ops.object.select_all(action="DESELECT")
    pickup_obj.select_set(True)
    bpy.context.view_layer.objects.active = pickup_obj
    # Lightweight ~15k-tri decimation for the 21 cm dropped Epic world pickup
    dec = pickup_obj.modifiers.new("DecPickup", "DECIMATE")
    dec.ratio = 0.08
    bpy.ops.object.modifier_apply(modifier="DecPickup")
    paint_fungal_glow_mask_vertex_color(pickup_obj.data, z_rock_top_m=0.055, z_fungal_full_m=0.085)
    bpy.ops.export_scene.fbx(
        filepath=str(PICKUP_FBX_PATH), use_selection=True, object_types={"MESH"},
        global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )
    pickup_obj.data.calc_loop_triangles()
    pickup_tris = len(pickup_obj.data.loop_triangles)
    bpy.data.objects.remove(pickup_obj, do_unlink=True)
    bpy.data.meshes.remove(pickup_me)

    # Render crisp 512x512 RGBA Epic inventory icon BEFORE adding buried foundation skirt (clean silhouette!)
    paint_fungal_glow_mask_vertex_color(me, z_rock_top_m=0.38, z_fungal_full_m=0.58)
    render_epic_inventory_icon(obj, bc_path, orm_path, nrm_path, em_path)

    # Add seamless outward-flared wet dark-slate foundation skirt down to Z = -18.0 cm & re-paint Col mask
    skirt_info = add_wet_slate_ground_skirt(obj)
    paint_fungal_glow_mask_vertex_color(me, z_rock_top_m=0.38, z_fungal_full_m=0.58)

    me.calc_loop_triangles()
    total_tris = len(me.loop_triangles)
    f_verts = np.array([[v.co.x, -v.co.y, v.co.z] for v in me.vertices], dtype=np.float64) * 100.0
    fmin = [round(float(x), 2) for x in f_verts.min(axis=0)]
    fmax = [round(float(x), 2) for x in f_verts.max(axis=0)]
    fext = [round(fmax[i] - fmin[i], 2) for i in range(3)]

    # Export main hero static mesh FBX (exact UE5 axis_forward="-Y", axis_up="Z")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_PATH), use_selection=True, object_types={"MESH"},
        global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )

    meta = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "fbx": str(FBX_PATH),
        "pickup_fbx": str(PICKUP_FBX_PATH),
        "icon_png": str(ICON_OUT_PATH),
        "total_tris": total_tris,
        "pickup_tris": pickup_tris,
        "bounds_min_cm": fmin,
        "bounds_max_cm": fmax,
        "extent_cm": fext,
        "skirt": skirt_info,
        "emissive_stats": em_stats,
        "textures": {
            "bc": [str(bc_path), list(bc_size)],
            "orm": [str(orm_path), list(orm_size)],
            "n": [str(nrm_path), list(nrm_size)],
            "emissive": [str(em_path), [2048, 2048]],
        },
    }
    META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STRANGE_CAVE_MUSHROOM_PREP_OK:" + json.dumps(meta, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
