"""Blender 5.1 OptiX GPU Headless Periodic-Skirt 2.5D Relief Baker
for PlanarMarket V3.2 4-Surface Suite (Floor / Vault / Wall / Stair x 3 Variants = 12 Bakes).

Performs exact ue5-hard-surface-relief-v32 Stage 2 baking:
  - 384x384 core 2.0m x 2.0m high-poly 2.5D mesh + 48-cell periodic skirt (ZERO edge seam!)
  - Bakes 2048x2048 UE5 DirectX Tangent-Space Normal (+X, -Y, +Z) + 2048x2048 Cycles Raytraced AO
  - Renders raking-light 3/4 2.5D relief geometry preview for each surface's Base tile
  - Exports clean Relief_<Surface>_Base.obj + saves editable PM_V32_Relief_4Surfaces_Master.blend
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32")

SURFACES = [
    ("floor", "Floor", 0.026),
    ("vault", "Vault", 0.032),
    ("wall",  "Wall",  0.038),
    ("stair", "Stair", 0.024),
]
VARIANTS = ["v0_base", "v1_chipped", "v2_crevice"]

TILE_SIZE_M = 2.0
GRID_N      = 384
APRON_CELLS = 48
BAKE_RES    = 2048


def load_height_u16(png_path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(png_path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size[0], img.size[1]
    pix = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(pix)
    bpy.data.images.remove(img)
    return np.ascontiguousarray(pix.reshape((h, w, 4))[:, :, 0], dtype=np.float32)


def sample_periodic_bilinear(hmap: np.ndarray, u_arr: np.ndarray, v_arr: np.ndarray) -> np.ndarray:
    H, W = hmap.shape
    u = np.mod(u_arr, 1.0) * W
    v = np.mod(v_arr, 1.0) * H
    x0 = np.floor(u).astype(np.int32) % W
    y0 = np.floor(v).astype(np.int32) % H
    x1 = (x0 + 1) % W
    y1 = (y0 + 1) % H
    fx = (u - np.floor(u)).astype(np.float32)
    fy = (v - np.floor(v)).astype(np.float32)
    return (
        (hmap[y0, x0] * (1.0 - fx) + hmap[y0, x1] * fx) * (1.0 - fy)
        + (hmap[y1, x0] * (1.0 - fx) + hmap[y1, x1] * fx) * fy
    )


def create_relief_mesh(name: str, hmap: np.ndarray, disp_m: float, include_apron: bool) -> bpy.types.Object:
    pad = APRON_CELLS if include_apron else 0
    nx = GRID_N + 2 * pad
    ny = GRID_N + 2 * pad
    step = TILE_SIZE_M / GRID_N
    half = TILE_SIZE_M * 0.5

    ix = np.arange(-pad, GRID_N + pad + 1, dtype=np.float32)
    iy = np.arange(-pad, GRID_N + pad + 1, dtype=np.float32)
    gx, gy = np.meshgrid(ix, iy)
    u_grid = gx / float(GRID_N)
    v_grid = gy / float(GRID_N)
    z_grid = sample_periodic_bilinear(hmap, u_grid, v_grid) * disp_m

    verts = np.stack([-half + gx * step, -half + gy * step, z_grid], axis=-1).reshape(-1, 3)

    row_len = nx + 1
    r = np.arange(ny, dtype=np.int32)[:, None]
    c = np.arange(nx, dtype=np.int32)[None, :]
    v00 = r * row_len + c
    quads = np.stack([v00, v00 + 1, v00 + row_len + 1, v00 + row_len], axis=-1).reshape(-1, 4)

    me = bpy.data.meshes.new(name + "_Mesh")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel().astype(np.float32))

    n_faces = len(quads)
    me.loops.add(n_faces * 4)
    me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
    me.polygons.add(n_faces)
    me.polygons.foreach_set("loop_start", np.arange(0, n_faces * 4, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(n_faces, 4, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(n_faces, dtype=bool))

    uv_layer = me.uv_layers.new(name="UVMap")
    uv_per_vert = np.stack([u_grid, v_grid], axis=-1).reshape(-1, 2).astype(np.float32)
    uv_layer.data.foreach_set("uv", uv_per_vert[quads.ravel()].ravel())
    me.update(calc_edges=True)

    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def create_bake_plane(name: str) -> bpy.types.Object:
    half = TILE_SIZE_M * 0.5
    me = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    v0 = bm.verts.new((-half, -half, 0.0))
    v1 = bm.verts.new((+half, -half, 0.0))
    v2 = bm.verts.new((+half, +half, 0.0))
    v3 = bm.verts.new((-half, +half, 0.0))
    f = bm.faces.new((v0, v1, v2, v3))
    uv_lay = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_lay].uv = uv
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def setup_cycles_scene():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    use_gpu = False
    if prefs:
        cp = prefs.preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dev_type
                cp.get_devices()
                gpus = [d for d in cp.devices if d.type == dev_type]
                if gpus:
                    for d in cp.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    use_gpu = True
                    print(f"[PM-BAKE] Using Cycles {dev_type}: {[d.name for d in gpus]}", flush=True)
                    break
            except Exception:
                pass
    if not use_gpu:
        scene.cycles.device = "CPU"
        print("[PM-BAKE] Using Cycles CPU", flush=True)

    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.samples = 32
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs[1].default_value = 1.0
    if hasattr(scene.world, "light_settings") and hasattr(scene.world.light_settings, "distance"):
        scene.world.light_settings.distance = 0.16
    if hasattr(scene.cycles, "fast_gi_distance"):
        scene.cycles.fast_gi_distance = 0.16
    return scene


def attach_bake_material(plane_obj: bpy.types.Object, tex_img: bpy.types.Image) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=f"M_Bake_{tex_img.name}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = tex_img
    nt.nodes.active = tex_node
    plane_obj.data.materials.clear()
    plane_obj.data.materials.append(mat)
    return mat


def render_relief_preview(core_obj: bpy.types.Object, albedo_path: Path, out_png: Path, tag: str):
    scene = bpy.context.scene
    mat = bpy.data.materials.new(f"M_Prev_{tag}")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    im = bpy.data.images.load(str(albedo_path), check_existing=False)
    tex.image = im
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.52
    core_obj.data.materials.clear()
    core_obj.data.materials.append(mat)

    cam_data = bpy.data.cameras.new("PrevCam")
    cam_data.lens = 42.0
    cam_obj = bpy.data.objects.new("PrevCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector((0.0, -2.05, 1.50))
    cam_obj.rotation_euler = (Vector((0.0, 0.08, 0.02)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    sun_data = bpy.data.lights.new("RakeKey", type="SUN")
    sun_data.energy = 3.8
    sun_data.angle = math.radians(5.0)
    sun_obj = bpy.data.objects.new("RakeKey", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(64.0), math.radians(10.0), math.radians(-38.0))

    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.045, 0.055, 1.0)
        bg.inputs[1].default_value = 0.55

    scene.render.resolution_x = 800
    scene.render.resolution_y = 600
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.filepath = str(out_png)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    bpy.ops.render.render(write_still=True)

    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    bpy.data.objects.remove(sun_obj, do_unlink=True)
    bpy.data.lights.remove(sun_data)
    core_obj.data.materials.clear()
    bpy.data.materials.remove(mat)
    bpy.data.images.remove(im)
    scene.cycles.use_denoising = False
    if bg:
        bg.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs[1].default_value = 1.0


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = setup_cycles_scene()
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    receipt = {"surfaces": {}}
    saved_masters = []

    for s_idx, (s_key, s_cap, disp_m) in enumerate(SURFACES):
        s_dir   = SRC_ROOT / f"Surface_{s_cap}"
        img_dir = s_dir / "01_Images"
        rel_dir = s_dir / "02_Relief"
        pbr_dir = s_dir / "03_BakedPBR"
        pbr_dir.mkdir(parents=True, exist_ok=True)
        receipt["surfaces"][s_key] = {}

        for vkey in VARIANTS:
            h_path = rel_dir / f"{vkey}_depth_16bit.png"
            bc_path = img_dir / f"{vkey}_seamless_delit.png"
            if not h_path.exists():
                raise FileNotFoundError(f"Missing heightmap: {h_path}")

            print(f"\n[PM-BAKE] === {s_cap} / {vkey} (disp={disp_m*1000:.1f}mm) ===", flush=True)
            hmap = load_height_u16(h_path)

            if vkey == "v0_base":
                core_obj = create_relief_mesh(f"Relief_{s_cap}_Base", hmap, disp_m, include_apron=False)
                bpy.ops.object.select_all(action="DESELECT")
                core_obj.select_set(True)
                bpy.context.view_layer.objects.active = core_obj
                obj_out = rel_dir / f"Relief_{s_cap}_Base.obj"
                bpy.ops.wm.obj_export(
                    filepath=str(obj_out),
                    export_selected_objects=True,
                    export_uv=True,
                    export_normals=True,
                    export_materials=False,
                )
                prev_out = rel_dir / f"preview_relief_{vkey}.png"
                render_relief_preview(core_obj, bc_path, prev_out, f"{s_cap}_{vkey}")
                core_obj.hide_render = True
                core_obj.hide_viewport = True
                saved_masters.append((core_obj, s_idx))

            wrap_obj = create_relief_mesh(f"_Wrap_{s_cap}_{vkey}", hmap, disp_m, include_apron=True)
            low_obj  = create_bake_plane(f"_Plane_{s_cap}_{vkey}")

            bake = scene.render.bake
            bake.use_selected_to_active = True
            bake.cage_extrusion = disp_m + 0.08
            bake.max_ray_distance = disp_m + 0.16
            bake.margin = 0
            bake.use_clear = True

            # 1) DirectX Tangent-Space Normal (-Y green for UE5!)
            img_n = bpy.data.images.new(f"{s_cap}_{vkey}_N", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=True)
            img_n.colorspace_settings.name = "Non-Color"
            mat_n = attach_bake_material(low_obj, img_n)

            bpy.ops.object.select_all(action="DESELECT")
            wrap_obj.select_set(True)
            low_obj.select_set(True)
            bpy.context.view_layer.objects.active = low_obj

            scene.cycles.samples = 4
            bake.normal_space = "TANGENT"
            bake.normal_r = "POS_X"
            bake.normal_g = "NEG_Y"
            bake.normal_b = "POS_Z"
            bpy.ops.object.bake(type="NORMAL")
            out_n = pbr_dir / f"{vkey}_N_2k.png"
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGB"
            scene.render.image_settings.color_depth = "8"
            img_n.save_render(str(out_n), scene=scene)

            # 2) Seamless Cycles Raytraced AO
            img_ao = bpy.data.images.new(f"{s_cap}_{vkey}_AO", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=True)
            img_ao.colorspace_settings.name = "Non-Color"
            mat_ao = attach_bake_material(low_obj, img_ao)
            scene.cycles.samples = 32
            bpy.ops.object.bake(type="AO")
            out_ao = pbr_dir / f"{vkey}_AO_2k.png"
            img_ao.save_render(str(out_ao), scene=scene)

            bpy.data.objects.remove(wrap_obj, do_unlink=True)
            bpy.data.objects.remove(low_obj, do_unlink=True)
            bpy.data.materials.remove(mat_n)
            bpy.data.materials.remove(mat_ao)
            bpy.data.images.remove(img_n)
            bpy.data.images.remove(img_ao)

            receipt["surfaces"][s_key][vkey] = {"normal_2k": str(out_n), "ao_2k": str(out_ao)}
            print(f"[PM-BAKE] Done {s_cap}/{vkey}", flush=True)

    for core_obj, idx in saved_masters:
        core_obj.hide_render = False
        core_obj.hide_viewport = False
        core_obj.location = Vector((idx * (TILE_SIZE_M + 0.4), 0.0, 0.0))

    blend_out = SRC_ROOT / "PM_V32_Relief_4Surfaces_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    (SRC_ROOT / "blender_bake_4surfaces_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[PM-BAKE] ALL 12 BAKES COMPLETE -> {blend_out}", flush=True)


if __name__ == "__main__":
    main()
