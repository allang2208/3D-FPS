"""Blender 5.1 Headless Cycles OptiX 2.5D High-Poly Baker for HedgeMaze V8 Gothic Stone & Carved Reliefs:
  - ashlar_clean  (periodic apron 384x384+48, 34 mm relief depth -> zero seam dressed Gothic ashlar!)
  - ashlar_weath  (periodic apron 384x384+48, 40 mm relief depth -> chipped corners + crevice moss!)
  - rune_tablet   (512x512 clamped-border hero relief, 42 mm carved depth -> Gothic rose tracery & runes!)
  - pillar_lancet (512x512 clamped-border hero relief, 36 mm carved depth -> twin Gothic lancet niches!)

Outputs 2K UE5 DirectX Normals (+X, -Y, +Z), 2K Cycles Raytraced Crevice AO (36 samples, dist=0.14m),
editable master .blend and core .obj files in F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V8_GothicStone_V32/.
"""
from __future__ import annotations

import json
from pathlib import Path

import bpy
import bmesh
import numpy as np

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V8_GothicStone_V32")
REL_DIR  = SRC_ROOT / "02_Relief"
PBR_DIR  = SRC_ROOT / "03_BakedPBR"
REL_DIR.mkdir(parents=True, exist_ok=True)
PBR_DIR.mkdir(parents=True, exist_ok=True)

ITEMS = [
    ("ashlar_clean",  "AshlarClean",  0.034, True,  384, 48, 1.6),
    ("ashlar_weath",  "AshlarWeath",  0.040, True,  384, 48, 1.6),
    ("rune_tablet",   "RuneTablet",   0.042, False, 512, 24, 1.2),
    ("pillar_lancet", "PillarLancet", 0.036, False, 512, 24, 1.4),
]
BAKE_RES = 2048


def load_height_u16(png_path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(png_path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size[0], img.size[1]
    pix = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(pix)
    bpy.data.images.remove(img)
    return np.ascontiguousarray(pix.reshape((h, w, 4))[:, :, 0], dtype=np.float32)


def sample_bilinear(hmap: np.ndarray, u_arr: np.ndarray, v_arr: np.ndarray, periodic: bool) -> np.ndarray:
    H, W = hmap.shape
    if periodic:
        u = np.mod(u_arr, 1.0) * W
        v = np.mod(v_arr, 1.0) * H
        x0 = np.floor(u).astype(np.int32) % W
        y0 = np.floor(v).astype(np.int32) % H
        x1 = (x0 + 1) % W
        y1 = (y0 + 1) % H
    else:
        u = np.clip(u_arr, 0.0, 0.99999) * (W - 1)
        v = np.clip(v_arr, 0.0, 0.99999) * (H - 1)
        x0 = np.floor(u).astype(np.int32)
        y0 = np.floor(v).astype(np.int32)
        x1 = np.minimum(x0 + 1, W - 1)
        y1 = np.minimum(y0 + 1, H - 1)
    fx = (u - np.floor(u)).astype(np.float32)
    fy = (v - np.floor(v)).astype(np.float32)
    return (
        (hmap[y0, x0] * (1.0 - fx) + hmap[y0, x1] * fx) * (1.0 - fy)
        + (hmap[y1, x0] * (1.0 - fx) + hmap[y1, x1] * fx) * fy
    )


def create_relief_mesh(name: str, hmap: np.ndarray, disp_m: float, grid_n: int, apron: int, tile_m: float, periodic: bool) -> bpy.types.Object:
    pad = apron
    nx = grid_n + 2 * pad
    ny = grid_n + 2 * pad
    step = tile_m / grid_n
    half = tile_m * 0.5

    ix = np.arange(-pad, grid_n + pad + 1, dtype=np.float32)
    iy = np.arange(-pad, grid_n + pad + 1, dtype=np.float32)
    gx, gy = np.meshgrid(ix, iy)
    u_grid = gx / float(grid_n)
    v_grid = gy / float(grid_n)
    z_grid = sample_bilinear(hmap, u_grid, v_grid, periodic) * disp_m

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


def create_bake_plane(name: str, tile_m: float) -> bpy.types.Object:
    half = tile_m * 0.5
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
                    print(f"[HM-V8-BAKE] Using Cycles {dev_type}: {[d.name for d in gpus]}", flush=True)
                    break
            except Exception:
                pass
    if not use_gpu:
        scene.cycles.device = "CPU"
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
        scene.cycles.fast_gi_distance = 0.14
    return scene


def attach_bake_material(plane_obj: bpy.types.Object, tex_img: bpy.types.Image):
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

    receipt = {"bake_res": BAKE_RES, "items": {}}
    saved_core_objs = []

    for idx, (key, cap, disp_m, periodic, grid_n, apron, tile_m) in enumerate(ITEMS):
        h_path = REL_DIR / f"{key}_depth_16bit.png"
        print(f"[HM-V8-BAKE] Baking {cap} ({key}, grid={grid_n}, disp={disp_m*1000:.1f} mm)...", flush=True)
        hmap = load_height_u16(h_path)

        core_obj = create_relief_mesh(f"Relief_{cap}", hmap, disp_m, grid_n, 0, tile_m, periodic)
        bpy.ops.object.select_all(action="DESELECT")
        core_obj.select_set(True)
        bpy.context.view_layer.objects.active = core_obj
        bpy.ops.wm.obj_export(filepath=str(REL_DIR / f"Relief_{cap}.obj"), export_selected_objects=True, export_materials=False)
        core_obj.hide_render = True
        core_obj.hide_viewport = True
        core_obj.location.x = idx * 2.2
        saved_core_objs.append(core_obj)

        apron_obj = create_relief_mesh(f"Apron_{cap}", hmap, disp_m, grid_n, apron, tile_m, periodic)
        plane_obj = create_bake_plane(f"BakePlane_{cap}", tile_m)

        # 1) DirectX Tangent Normal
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

        pix_n = np.empty(BAKE_RES * BAKE_RES * 4, dtype=np.float32)
        n_img.pixels.foreach_get(pix_n)
        n_arr = pix_n.reshape((BAKE_RES, BAKE_RES, 4))[:, :, :3]
        xy_std = float(0.5 * (n_arr[:, :, 0].std() + n_arr[:, :, 1].std()) * 255.0)
        z_mean = float((n_arr[:, :, 2] * 2.0 - 1.0).mean())

        # 2) Cycles Raytraced Crevice AO
        ao_img = bpy.data.images.new(f"AO_{cap}", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=False)
        ao_img.colorspace_settings.name = "Non-Color"
        ao_mat = attach_bake_material(plane_obj, ao_img)
        bpy.ops.object.select_all(action="DESELECT")
        apron_obj.select_set(True)
        plane_obj.select_set(True)
        bpy.context.view_layer.objects.active = plane_obj
        bpy.ops.object.bake(type="AO")
        ao_out = PBR_DIR / f"{key}_ao_2k.png"
        save_image_png(ao_img, ao_out)

        pix_ao = np.empty(BAKE_RES * BAKE_RES * 4, dtype=np.float32)
        ao_img.pixels.foreach_get(pix_ao)
        ao_arr = pix_ao.reshape((BAKE_RES, BAKE_RES, 4))[:, :, 0]
        ao_min, ao_mean = float(ao_arr.min()), float(ao_arr.mean())

        receipt["items"][key] = {
            "normal_2k": str(n_out), "ao_2k": str(ao_out),
            "normal_xy_std_255": round(xy_std, 2), "normal_z_mean": round(z_mean, 4),
            "ao_min": round(ao_min, 3), "ao_mean": round(ao_mean, 3),
        }
        print(f"[HM-V8-BAKE-OK] {cap:14s} | N_XY_std={xy_std:.1f} N_Z={z_mean:.4f} | AO min={ao_min:.3f} mean={ao_mean:.3f}", flush=True)

        for o in (apron_obj, plane_obj):
            m = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.meshes.remove(m)
        for im in (n_img, ao_img):
            bpy.data.images.remove(im)
        for mt in (n_mat, ao_mat):
            bpy.data.materials.remove(mt)

    for co in saved_core_objs:
        co.hide_viewport = False
    blend_out = REL_DIR / "V8_GothicStone_Relief_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    (PBR_DIR / "optix_bake_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[HM-V8-BAKE-DONE] Saved {blend_out} + {PBR_DIR / 'optix_bake_receipt.json'}")


if __name__ == "__main__":
    main()
