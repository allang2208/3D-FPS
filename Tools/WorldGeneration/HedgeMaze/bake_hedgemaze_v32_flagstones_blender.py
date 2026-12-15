"""Blender 5.1 Headless 2.5D AI-Relief High-Poly Generator & Seamless Cycles PBR Baker
for HedgeMaze V6 Lock-Phase Gothic Flagstones (4 Same-Base Variants: Clean / Chipped / Moss / Gravel).

Follows ue5-hard-surface-relief-v32:
  - 384x384 core mesh (2.0 m x 2.0 m = 4x4 slabs @ 50 cm pitch) + 48-cell periodic apron -> ZERO normal/AO seam!
  - 38-46 mm calibrated physical slab relief depth -> crisp bevel drop-offs & deep cracked joints!
  - Bakes 2K UE5 DirectX Tangent-Space Normal (+X, -Y, +Z) + 2K Cycles Raytraced Crevice AO (32 samples, dist=0.16 m)!
  - Exports editable master .blend + core .obj masters into F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V6_AIRelief/.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V6_AIRelief")
IMG_DIR  = SRC_ROOT / "01_Images"
REL_DIR  = SRC_ROOT / "02_Relief"
PBR_DIR  = SRC_ROOT / "03_BakedPBR"
REL_DIR.mkdir(parents=True, exist_ok=True)
PBR_DIR.mkdir(parents=True, exist_ok=True)

VARIANTS = [
    ("v0_clean",   "Clean",   0.040),
    ("v1_chipped", "Chipped", 0.046),
    ("v2_moss",    "Moss",    0.042),
    ("v3_gravel",  "Gravel",  0.044),
]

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
    arr = pix.reshape((h, w, 4))[:, :, 0]
    return np.ascontiguousarray(arr, dtype=np.float32)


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

    x_grid = -half + gx * step
    y_grid = -half + gy * step
    verts = np.stack([x_grid, y_grid, z_grid], axis=-1).reshape(-1, 3)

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
                    print(f"[HM-V32-BAKE] Using Cycles {dev_type}: {[d.name for d in gpus]}", flush=True)
                    break
            except Exception:
                pass
    if not use_gpu:
        scene.cycles.device = "CPU"
        print("[HM-V32-BAKE] Using Cycles CPU", flush=True)

    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.samples = 36
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs[1].default_value = 1.0
    if hasattr(scene.cycles, "fast_gi_distance"):
        scene.cycles.fast_gi_distance = 0.16
    return scene


def attach_bake_material(plane_obj: bpy.types.Object, tex_img: bpy.types.Image) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=f"M_BakeTarget_{tex_img.name}")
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


def save_image_png(img: bpy.types.Image, out_path: Path):
    scene = bpy.context.scene
    rs = scene.render.image_settings
    rs.file_format = "PNG"
    rs.color_mode = "RGB"
    rs.color_depth = "8"
    rs.compression = 15
    img.save_render(str(out_path), scene=scene)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = setup_cycles_scene()
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    receipt = {"tile_size_m": TILE_SIZE_M, "grid_n": GRID_N, "apron_cells": APRON_CELLS, "bake_res": BAKE_RES, "variants": {}}
    saved_core_objs = []

    for idx, (key, cap, disp_m) in enumerate(VARIANTS):
        h_path = REL_DIR / f"{key}_depth_16bit.png"
        if not h_path.exists():
            raise FileNotFoundError(f"Missing 16-bit depth map: {h_path}")
        print(f"[HM-V32-BAKE] Baking {cap} ({key}, disp={disp_m*1000:.1f} mm)...", flush=True)
        hmap = load_height_u16(h_path)

        core_obj = create_relief_mesh(f"Relief_{cap}", hmap, disp_m, include_apron=False)
        bpy.ops.object.select_all(action="DESELECT")
        core_obj.select_set(True)
        bpy.context.view_layer.objects.active = core_obj
        obj_out = REL_DIR / f"Relief_{cap}.obj"
        bpy.ops.wm.obj_export(filepath=str(obj_out), export_selected_objects=True, export_materials=False)
        core_obj.hide_render = True
        core_obj.hide_viewport = True
        core_obj.location.x = idx * 2.4
        saved_core_objs.append(core_obj)

        apron_obj = create_relief_mesh(f"Apron_{cap}", hmap, disp_m, include_apron=True)
        plane_obj = create_bake_plane(f"BakePlane_{cap}")

        # 1) Bake DirectX Tangent Normal (+X, -Y, +Z)
        n_img = bpy.data.images.new(f"N_{cap}", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=False)
        n_img.colorspace_settings.name = "Non-Color"
        n_mat = attach_bake_material(plane_obj, n_img)
        bpy.ops.object.select_all(action="DESELECT")
        apron_obj.select_set(True)
        plane_obj.select_set(True)
        bpy.context.view_layer.objects.active = plane_obj
        scene.render.bake.use_selected_to_active = True
        scene.render.bake.cage_extrusion = disp_m + 0.10
        scene.render.bake.max_ray_distance = disp_m + 0.22
        scene.render.bake.margin = 4
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "NEG_Y"
        scene.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL")
        n_out = PBR_DIR / f"{key}_normal_2k_dx.png"
        save_image_png(n_img, n_out)

        # Compute Normal XY std verification
        npix = np.empty(BAKE_RES * BAKE_RES * 4, dtype=np.float32)
        n_img.pixels.foreach_get(npix)
        narr = npix.reshape((BAKE_RES, BAKE_RES, 4))[:, :, :3] * 255.0
        n_xy_std = [round(float(narr[:, :, 0].std()), 2), round(float(narr[:, :, 1].std()), 2)]
        n_z_mean = round(float(narr[:, :, 2].mean() / 255.0), 4)

        # 2) Bake Cycles Raytraced Crevice AO
        ao_img = bpy.data.images.new(f"AO_{cap}", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=False)
        ao_img.colorspace_settings.name = "Non-Color"
        ao_mat = attach_bake_material(plane_obj, ao_img)
        bpy.ops.object.bake(type="AO")
        ao_out = PBR_DIR / f"{key}_ao_2k.png"
        save_image_png(ao_img, ao_out)

        apix = np.empty(BAKE_RES * BAKE_RES * 4, dtype=np.float32)
        ao_img.pixels.foreach_get(apix)
        aarr = apix.reshape((BAKE_RES, BAKE_RES, 4))[:, :, 0]
        ao_stats = [round(float(aarr.min()), 3), round(float(aarr.mean()), 3), round(float(np.percentile(aarr, 5)), 3)]

        receipt["variants"][key] = {
            "disp_mm": round(disp_m * 1000.0, 1),
            "normal_2k": str(n_out),
            "normal_xy_std": n_xy_std,
            "normal_z_mean": n_z_mean,
            "ao_2k": str(ao_out),
            "ao_min_mean_p5": ao_stats,
            "obj_master": str(obj_out),
        }
        print(f"[HM-V32-BAKE] {cap} OK | N_XY_std={n_xy_std} N_Z_mean={n_z_mean} | AO(min/mean/p5)={ao_stats}", flush=True)

        # Cleanup temporary bake objects/images
        bpy.data.objects.remove(apron_obj, do_unlink=True)
        bpy.data.objects.remove(plane_obj, do_unlink=True)
        bpy.data.materials.remove(n_mat)
        bpy.data.materials.remove(ao_mat)
        bpy.data.images.remove(n_img)
        bpy.data.images.remove(ao_img)

    for obj in saved_core_objs:
        obj.hide_viewport = False
        obj.hide_render = False
    blend_out = REL_DIR / "HedgeMaze_V6_Flagstone_4Variants_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    receipt["master_blend"] = str(blend_out)
    (PBR_DIR / "blender_bake_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[HM-V32-BAKE-DONE] Saved {blend_out}")


if __name__ == "__main__":
    main()
