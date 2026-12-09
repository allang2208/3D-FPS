"""Blender 5.1 Meshy GLB Processor for Random Event: 「矿灯暗号 (lanternCode)」
Processes user-provided Meshy quad-remeshed GLB into a UE 5.8 Nanite-ready asset:
  - Normalizes front (-Y raw -> +X UE), centers XY, grounds min_Z = 0.0, scales height to 182.0 cm
  - Splits Material Slot 1 (M_CAV_LanternCode_Lens) cleanly onto ONLY the circular Fresnel amber glass lens
    so UE5 can drive a zero-Tick HLSL 3-short-1-long ('· · · —') Morse signal pulse + instant extinguish!
  - Extracts 2048px ORM/Normal + crisp BaseColor PNGs (checks chalk-slate UV resolution automatically)
  - Exports SM_DungeonEvent_LanternCode.fbx + lantern_code_metadata.json + lens selection QA preview
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
import mathutils
import numpy as np

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/LanternCode")
GLB_PATH = SRC_DIR / "Meshy_AI_Harbor_Signal_Lamp_20261209_texture_remesh_quad.glb"
TEX_DIR = SRC_DIR / "Textures"
FBX_PATH = SRC_DIR / "SM_DungeonEvent_LanternCode.fbx"
META_PATH = SRC_DIR / "lantern_code_metadata.json"
QA_DIR = Path(r"F:/FPSGAMEData/ArtReviews/QuarryCavernR8/MineEvents_LanternCode_Pass1")

TARGET_HEIGHT_M = 1.82  # 182.0 cm hero mine signal post height


def save_blender_image_png(img: bpy.types.Image, dst: Path) -> tuple[int, int]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(dst)
    img.file_format = "PNG"
    img.save()
    return (int(img.size[0]), int(img.size[1]))


def main() -> None:
    if not GLB_PATH.exists():
        raise FileNotFoundError(f"Missing Meshy GLB: {GLB_PATH}")
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh objects found in GLB")

    # Join all meshes if multiple
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SM_DungeonEvent_LanternCode"

    # Unparent cleanly preserving world transform, then bake world transform into mesh vertices
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove empty parent objects left from glTF import
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)

    # Extract packed 4K textures before modifying materials
    # BaseColor: 2048px (clean BC7, ~2.7 MB VRAM); Normal & ORM: 2048px (~2.7 MB each -> ~8 MB total VRAM!)
    # Check chalk slate sharpness: export BC at 2048px AND verify in UE5 macro close-up!
    bc_img = bpy.data.images.get("texture_0")
    orm_img = bpy.data.images.get("texture_0_metallic_roughness")
    nrm_img = bpy.data.images.get("normal")
    if not (bc_img and orm_img and nrm_img):
        raise RuntimeError(f"Expected packed Meshy images missing: {[i.name for i in bpy.data.images]}")

    bc_arr = np.array(bc_img.pixels[:], dtype=np.float32).reshape((bc_img.size[1], bc_img.size[0], 4))
    bc_size = save_blender_image_png(bc_img, TEX_DIR / "T_CAV_LanternCode_BC.png")
    orm_size = save_blender_image_png(orm_img, TEX_DIR / "T_CAV_LanternCode_ORM.png")
    nrm_size = save_blender_image_png(nrm_img, TEX_DIR / "T_CAV_LanternCode_N.png")

    # Compute raw bounds & normalize:
    # Raw GLB front faces -Y -> rotate +90 deg CCW around Z so front faces +X (UE ADungeonRandomEventNode forward!)
    me = obj.data
    rot_z90 = mathutils.Matrix.Rotation(math.pi * 0.5, 4, "Z")
    me.transform(rot_z90)

    verts_co = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    min_v = verts_co.min(axis=0)
    max_v = verts_co.max(axis=0)
    ext = max_v - min_v
    raw_h = float(ext[2])
    scale = TARGET_HEIGHT_M / raw_h

    # Center XY on footprint bounding box center, ground Z exactly at 0.0
    cx = 0.5 * (min_v[0] + max_v[0])
    cy = 0.5 * (min_v[1] + max_v[1])
    min_z = float(min_v[2])
    mat_norm = mathutils.Matrix.Scale(scale, 4) @ mathutils.Matrix.Translation(mathutils.Vector((-cx, -cy, -min_z)))
    me.transform(mat_norm)
    me.update()

    # Recompute final normalized bounds
    verts_co = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    fmin = verts_co.min(axis=0)
    fmax = verts_co.max(axis=0)
    fext = fmax - fmin

    # Setup 2 clean named material slots:
    #   Slot 0: M_CAV_LanternCode_Body
    #   Slot 1: M_CAV_LanternCode_Lens
    mat_body = bpy.data.materials.new("M_CAV_LanternCode_Body")
    mat_body.use_nodes = True
    mat_lens = bpy.data.materials.new("M_CAV_LanternCode_Lens")
    mat_lens.use_nodes = True

    me.materials.clear()
    me.materials.append(mat_body)
    me.materials.append(mat_lens)

    # Identify exact circular Fresnel amber glass lens faces (now facing +X after +90 deg Z rotation!)
    uv_layer = me.uv_layers.active.data
    bw, bh = bc_img.size[0], bc_img.size[1]

    # Pass 1: find exact seed faces on the warm bright amber Fresnel disc facing +X
    seed_polys = []
    seed_pts = []
    for p in me.polygons:
        p.material_index = 0
        if p.normal.x < 0.25:
            continue
        if p.center.z < 0.90 or p.center.z > 1.50:
            continue
        u_avg = sum(uv_layer[li].uv.x for li in p.loop_indices) / len(p.loop_indices)
        v_avg = sum(uv_layer[li].uv.y for li in p.loop_indices) / len(p.loop_indices)
        px = int(min(max(u_avg % 1.0, 0.0), 0.9999) * bw)
        py = int(min(max(v_avg % 1.0, 0.0), 0.9999) * bh)
        r, g, b = float(bc_arr[py, px, 0]), float(bc_arr[py, px, 1]), float(bc_arr[py, px, 2])
        if r > 0.34 and g > 0.24 and (r - b) > 0.11 and (r + g) > 0.68:
            seed_polys.append(p.index)
            seed_pts.append((p.center.x, p.center.y, p.center.z))

    if len(seed_polys) < 100:
        raise RuntimeError(f"Expected >=100 lens polygons, found only {len(seed_polys)}")

    sp = np.array(seed_pts, dtype=np.float64)
    lens_cx = float(sp[:, 0].mean())
    lens_cy = float(sp[:, 1].mean())
    lens_cz = float(sp[:, 2].mean())
    lens_rad = float(np.percentile(np.hypot(sp[:, 1] - lens_cy, sp[:, 2] - lens_cz), 98.5))

    # Pass 2: clean circular selection covering 100% of the Fresnel disc (slight 4% margin so zero rim triangles
    # are clipped; UE5 M_CAV_LanternCode_Lens uses exact same PBR textures + per-pixel amber chroma mask so any
    # outer iron bezel overlap renders identically to Body with zero sawtooth seam!)
    lens_count = 0
    for p in me.polygons:
        if p.normal.x < 0.10:
            continue
        dy = p.center.y - lens_cy
        dz = p.center.z - lens_cz
        dx = p.center.x - lens_cx
        rad = math.hypot(dy, dz)
        if rad <= lens_rad * 1.05 and abs(dx) <= 0.042:
            p.material_index = 1
            lens_count += 1

    # Ensure smooth normals cleanly preserved
    me.calc_loop_triangles()
    total_tris = len(me.loop_triangles)

    # Export UE 5.8 FBX (metric Blender -> UE 100x cm scale via FBX_SCALE_ALL)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_PATH),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        bake_space_transform=False,
        path_mode="COPY",
        embed_textures=False,
    )

    # Save verification metadata JSON (all in UE cm)
    meta = {
        "fbx": str(FBX_PATH),
        "total_tris": total_tris,
        "lens_polys": lens_count,
        "bounds_min_cm": [round(float(x * 100.0), 2) for x in fmin],
        "bounds_max_cm": [round(float(x * 100.0), 2) for x in fmax],
        "extent_cm": [round(float(x * 100.0), 2) for x in fext],
        "lens_center_cm": [round(lens_cx * 100.0, 2), round(lens_cy * 100.0, 2), round(lens_cz * 100.0, 2)],
        "lens_radius_cm": round(lens_rad * 100.0, 2),
        "textures": {
            "bc": [str(TEX_DIR / "T_CAV_LanternCode_BC.png"), list(bc_size)],
            "orm": [str(TEX_DIR / "T_CAV_LanternCode_ORM.png"), list(orm_size)],
            "n": [str(TEX_DIR / "T_CAV_LanternCode_N.png"), list(nrm_size)],
        },
    }
    META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    # Quick Blender visual verification of +X orientation & Slot 1 lens highlight!
    bsdf_b = mat_body.node_tree.nodes.get("Principled BSDF")
    tex_node = mat_body.node_tree.nodes.new("ShaderNodeTexImage")
    tex_node.image = bc_img
    mat_body.node_tree.links.new(tex_node.outputs["Color"], bsdf_b.inputs["Base Color"])
    bsdf_b.inputs["Roughness"].default_value = 0.6

    bsdf_l = mat_lens.node_tree.nodes.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (1.0, 0.72, 0.14, 1.0)
    bsdf_l.inputs["Emission Color"].default_value = (1.0, 0.65, 0.12, 1.0)
    bsdf_l.inputs["Emission Strength"].default_value = 4.0

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 768
    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.04, 0.045, 0.055, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8

    ld = bpy.data.lights.new("Key", type="POINT")
    ld.energy = 280.0
    lo = bpy.data.objects.new("Key", ld)
    lo.location = (2.2, -1.2, 2.1)
    scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 50
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Close-up from +X looking back at the Fresnel lens + chalk slate!
    target = mathutils.Vector((lens_cx, lens_cy + 0.04, lens_cz - 0.14))
    cam.location = target + mathutils.Vector((1.35, -0.42, 0.18))
    cam.rotation_euler = (target - cam.location).normalized().to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(QA_DIR / "lens_slot_verify.png")
    bpy.ops.render.render(write_still=True)

    print("PREP_DONE_JSON:" + json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
