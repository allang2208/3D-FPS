"""Stage 2: Blender 5.1 Headless Cycles OptiX Periodic-Apron 2.5D High-Poly Relief Baker
for Village HighWall (Fortified Ashlar) & LowWall (Normandy Fieldstone) v3.2 Suites.

- Grid: 384x384 core (2.0m x 2.0m, 5.2mm vertex pitch) + 48-cell periodic apron (+0.25m all 4 sides)
- Output: 2048x2048 DirectX Tangent-Space Normal (+X, -Y, +Z) + Cycles Raytraced AO (32 samples)
- Zero wrap discontinuity at [0,1] borders!
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import bpy
import bmesh
import numpy as np

OUT_BASE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageWallV32")
TILE_M = 2.0
GRID_N = 384
APRON = 48
BAKE_RES = 2048

SUITES = {
    "HighWall": [
        ("v0_base",    0.034),
        ("v1_chipped", 0.040),
        ("v2_spalled", 0.046),
        ("v3_moss",    0.036),
    ],
    "LowWall": [
        ("v0_base",    0.036),
        ("v1_chipped", 0.044),
        ("v2_moss",    0.038),
        ("v3_grime",   0.036),
    ],
}


def load_height_u16(png_path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(png_path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size[0], img.size[1]
    pix = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(pix)
    bpy.data.images.remove(img)
    return np.ascontiguousarray(pix.reshape((h, w, 4))[:, :, 0], dtype=np.float32)


def sample_periodic(hmap: np.ndarray, u_arr: np.ndarray, v_arr: np.ndarray) -> np.ndarray:
    H, W = hmap.shape
    u = np.mod(u_arr, 1.0) * W
    v = np.mod(v_arr, 1.0) * H
    x0 = np.floor(u).astype(np.int32) % W
    y0 = np.floor(v).astype(np.int32) % H
    x1 = (x0 + 1) % W
    y1 = (y0 + 1) % H
    fx = (u - np.floor(u)).astype(np.float32)
    fy = (v - np.floor(v)).astype(np.float32)
    return (hmap[y0, x0] * (1.0 - fx) + hmap[y0, x1] * fx) * (1.0 - fy) + (hmap[y1, x0] * (1.0 - fx) + hmap[y1, x1] * fx) * fy


def create_relief_mesh(name: str, hmap: np.ndarray, disp_m: float) -> bpy.types.Object:
    pad = APRON
    nx = GRID_N + 2 * pad
    ny = GRID_N + 2 * pad
    step = TILE_M / GRID_N
    half = TILE_M * 0.5
    ix = np.arange(-pad, GRID_N + pad + 1, dtype=np.float32)
    iy = np.arange(-pad, GRID_N + pad + 1, dtype=np.float32)
    gx, gy = np.meshgrid(ix, iy)
    u_g = gx / float(GRID_N)
    v_g = gy / float(GRID_N)
    z_g = sample_periodic(hmap, u_g, v_g) * disp_m
    verts = np.stack([-half + gx * step, -half + gy * step, z_g], axis=-1).reshape(-1, 3)

    row_len = nx + 1
    r = np.arange(ny, dtype=np.int32)[:, None]
    c = np.arange(nx, dtype=np.int32)[None, :]
    v00 = r * row_len + c
    quads = np.stack([v00, v00 + 1, v00 + row_len + 1, v00 + row_len], axis=-1).reshape(-1, 4)

    me = bpy.data.meshes.new(name + "_Mesh")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel().astype(np.float32))
    n_f = len(quads)
    me.loops.add(n_f * 4)
    me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
    me.polygons.add(n_f)
    me.polygons.foreach_set("loop_start", np.arange(0, n_f * 4, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(n_f, 4, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(n_f, dtype=bool))
    me.update(calc_edges=True)

    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def create_bake_plane(name: str) -> bpy.types.Object:
    half = TILE_M * 0.5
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


def setup_cycles():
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
                    print(f"[WALL-BAKE] Using Cycles {dev_type}: {[d.name for d in gpus]}", flush=True)
                    break
            except Exception:
                pass
    if not use_gpu:
        scene.cycles.device = "CPU"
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
        scene.world.light_settings.distance = 0.14
    if hasattr(scene.cycles, "fast_gi_distance"):
        scene.cycles.fast_gi_distance = 0.14
    return scene


def attach_bake_target(plane: bpy.types.Object, img: bpy.types.Image):
    mat = bpy.data.materials.new(f"M_Bake_{img.name}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.nodes.active = tex
    plane.data.materials.clear()
    plane.data.materials.append(mat)
    return mat


def save_img(img: bpy.types.Image, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rs = bpy.context.scene.render.image_settings
    rs.file_format = "PNG"
    rs.color_mode = "RGB"
    rs.color_depth = "8"
    rs.compression = 15
    img.save_render(str(out_path), scene=bpy.context.scene)


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = setup_cycles()
    plane = create_bake_plane("LowPlane")

    bake = scene.render.bake
    bake.use_selected_to_active = True
    bake.cage_extrusion = 0.12
    bake.max_ray_distance = 0.18
    bake.margin = 4
    bake.normal_space = "TANGENT"
    bake.normal_r = "POS_X"
    bake.normal_g = "NEG_Y"  # DirectX / UE5 green-down
    bake.normal_b = "POS_Z"

    for suite, variants in SUITES.items():
        rel_dir = OUT_BASE / suite / "02_Relief"
        pbr_dir = OUT_BASE / suite / "03_BakedPBR"
        pbr_dir.mkdir(parents=True, exist_ok=True)
        for key, disp_m in variants:
            ts = time.time()
            hmap = load_height_u16(rel_dir / f"height16_{key}.png")
            hi = create_relief_mesh(f"Hi_{suite}_{key}", hmap, disp_m)

            # Bake Normal
            n_img = bpy.data.images.new(f"N_{suite}_{key}", BAKE_RES, BAKE_RES, alpha=False)
            n_img.colorspace_settings.name = "Non-Color"
            m_n = attach_bake_target(plane, n_img)
            bpy.ops.object.select_all(action="DESELECT")
            hi.select_set(True)
            plane.select_set(True)
            bpy.context.view_layer.objects.active = plane
            scene.cycles.samples = 16
            bpy.ops.object.bake(type="NORMAL")
            save_img(n_img, pbr_dir / f"raw_N_{key}.png")

            # Bake Cycles AO
            ao_img = bpy.data.images.new(f"AO_{suite}_{key}", BAKE_RES, BAKE_RES, alpha=False)
            ao_img.colorspace_settings.name = "Non-Color"
            m_ao = attach_bake_target(plane, ao_img)
            scene.cycles.samples = 32
            bpy.ops.object.bake(type="AO")
            save_img(ao_img, pbr_dir / f"raw_AO_{key}.png")

            print(f"[WALL-BAKE] {suite}/{key} disp={disp_m*100:.1f}cm baked in {time.time()-ts:.1f}s", flush=True)

            # Clean up memory
            bpy.data.objects.remove(hi, do_unlink=True)
            bpy.data.images.remove(n_img)
            bpy.data.images.remove(ao_img)
            bpy.data.materials.remove(m_n)
            bpy.data.materials.remove(m_ao)

    print(f"VILLAGE_WALL_V32_BAKE_DONE total={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
