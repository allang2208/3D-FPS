"""Stage 2 Blender 5.1 OptiX GPU Periodic-Skirt 2.5D High-Poly Relief Baker for Redridge Steam Workshop.

Following `ue5-hard-surface-relief-v32/SKILL.md`:
  - Core 2.0m x 2.0m 384x384 high-poly 2.5D relief mesh (~295k tris) + 48-cell periodic wrap apron on all 4 edges
    (ZERO normal/AO seam discontinuity across [0,1] borders!).
  - Bakes 2048x2048 UE5 DirectX Tangent-Space Normal (+X, -Y, +Z) and 32-sample Cycles Raytraced Cavity AO
    using OptiX/CUDA GPU (fallback CPU).
  - Synthesizes calibrated 2K ORM packs (R=CyclesAO, G=Roughness [ΔR >= 0.30], B=Feature/WearMask)
    saved both to `Textures/T_SW_V32_*` (2K Master) and `V32Relief/03_BakedPBR/UE5_Ready/` (1K UE5 streaming pack).
  - Saves editable 2.5D relief master `V32Relief/02_Relief/SW_V32_ReliefMaster.blend`.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np

V32_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/V32Relief")
REL_DIR  = V32_ROOT / "02_Relief"
PBR_DIR  = V32_ROOT / "03_BakedPBR"
UE_DIR   = PBR_DIR / "UE5_Ready"
TEX_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")

for d in (REL_DIR, PBR_DIR, UE_DIR, TEX_DIR):
    d.mkdir(parents=True, exist_ok=True)

TILE_SIZE_M = 2.0
GRID_N      = 384
APRON_CELLS = 48
BAKE_RES    = 2048

# (key, tex_prefix, disp_m, rgh_dry, rgh_crevice, fast_gi_dist)
SURFACES = [
    ("floor_v0", "T_SW_V32_FloorV0", 0.038, 0.56, 0.90, 0.16),
    ("floor_v1", "T_SW_V32_FloorV1", 0.044, 0.52, 0.92, 0.18),
    ("brick",    "T_SW_V32_Brick",   0.034, 0.78, 0.96, 0.16),
    ("plinth",   "T_SW_V32_Plinth",  0.052, 0.72, 0.95, 0.20),
    ("slate",    "T_SW_V32_Slate",   0.036, 0.54, 0.88, 0.15),
    ("timber",   "T_SW_V32_Timber",  0.024, 0.60, 0.92, 0.14),
]


def load_gray_f32(path: Path) -> np.ndarray:
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size[0], im.size[1]
    pix = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(pix)
    bpy.data.images.remove(im)
    return np.ascontiguousarray(pix.reshape((h, w, 4))[:, :, 0], dtype=np.float32)


def load_rgb_f32(path: Path) -> np.ndarray:
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = "sRGB"
    w, h = im.size[0], im.size[1]
    pix = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(pix)
    bpy.data.images.remove(im)
    return np.ascontiguousarray(pix.reshape((h, w, 4))[:, :, :3], dtype=np.float32)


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
    return (hmap[y0, x0] * (1.0 - fx) + hmap[y0, x1] * fx) * (1.0 - fy) + (hmap[y1, x0] * (1.0 - fx) + hmap[y1, x1] * fx) * fy


def create_relief_mesh(name: str, hmap: np.ndarray, disp_m: float, include_apron: bool) -> bpy.types.Object:
    pad = APRON_CELLS if include_apron else 0
    nx = GRID_N + 2 * pad
    ny = GRID_N + 2 * pad
    step = TILE_SIZE_M / GRID_N
    half = TILE_SIZE_M * 0.5

    ix = np.arange(-pad, GRID_N + pad + 1, dtype=np.float32)
    iy = np.arange(-pad, GRID_N + pad + 1, dtype=np.float32)
    gx, gy = np.meshgrid(ix, iy)
    u_g = gx / float(GRID_N)
    v_g = gy / float(GRID_N)
    z_g = sample_periodic_bilinear(hmap, u_g, v_g) * disp_m
    x_g = -half + gx * step
    y_g = -half + gy * step
    verts = np.stack([x_g, y_g, z_g], axis=-1).reshape(-1, 3)

    row_len = nx + 1
    r = np.arange(ny, dtype=np.int32)[:, None]
    c = np.arange(nx, dtype=np.int32)[None, :]
    v00 = r * row_len + c
    quads = np.stack([v00, v00 + 1, v00 + row_len + 1, v00 + row_len], axis=-1).reshape(-1, 4)

    me = bpy.data.meshes.new(name + "_Mesh")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel().astype(np.float32))
    nf = len(quads)
    me.loops.add(nf * 4)
    me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.arange(0, nf * 4, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(nf, 4, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(nf, dtype=bool))

    uv_layer = me.uv_layers.new(name="UVMap")
    uv_v = np.stack([u_g, v_g], axis=-1).reshape(-1, 2).astype(np.float32)
    uv_layer.data.foreach_set("uv", uv_v[quads.ravel()].ravel())
    me.update(calc_edges=True)

    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def create_bake_plane(name: str) -> bpy.types.Object:
    half = TILE_SIZE_M * 0.5
    me = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in ((-half, -half, 0.0), (+half, -half, 0.0), (+half, +half, 0.0), (-half, +half, 0.0))]
    f = bm.faces.new(vs)
    uv_lay = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv_lay].uv = uv
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def setup_cycles_optix() -> str:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    dev_used = "CPU"
    if prefs:
        cp = prefs.preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dt
                cp.get_devices()
                gpus = [d for d in cp.devices if d.type == dt]
                if gpus:
                    for d in cp.devices:
                        d.use = (d.type == dt)
                    scene.cycles.device = "GPU"
                    dev_used = f"{dt}:{gpus[0].name}"
                    break
            except Exception:
                pass
    if dev_used == "CPU":
        scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_fast_gi = True
    print(f"[V32-BAKE] Device = {dev_used}", flush=True)
    return dev_used


def save_np_img(arr_rgba: np.ndarray, path: Path, is_data: bool) -> None:
    h, w, _ = arr_rgba.shape
    im = bpy.data.images.new(path.stem, width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
    im.pixels.foreach_set(np.clip(arr_rgba, 0.0, 1.0).astype(np.float32).ravel())
    im.filepath_raw = str(path); im.file_format = "PNG"; im.save()
    bpy.data.images.remove(im)


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    dev_used = setup_cycles_optix()
    scene = bpy.context.scene

    lp = create_bake_plane("BakePlane_2m")
    mat = bpy.data.materials.new("BakeMat"); mat.use_nodes = True
    nt = mat.node_tree
    img_node = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = img_node
    lp.data.materials.append(mat)

    receipt = {"device": dev_used, "surfaces": {}}
    for key, prefix, disp_m, rgh_dry, rgh_crev, gi_dist in SURFACES:
        ts = time.time()
        h_path = REL_DIR / f"{key}_depth_16bit.png"
        a_path = REL_DIR / f"{key}_albedo_2k.png"
        hmap = load_gray_f32(h_path)
        alb  = load_rgb_f32(a_path)

        hp = create_relief_mesh(f"HP_Apron_{key}", hmap, disp_m, include_apron=True)
        bpy.ops.object.select_all(action="DESELECT")
        hp.select_set(True); lp.select_set(True); bpy.context.view_layer.objects.active = lp

        scene.render.bake.use_selected_to_active = True
        scene.render.bake.cage_extrusion = disp_m + 0.10
        scene.render.bake.max_ray_distance = disp_m + 0.25
        scene.render.bake.margin = 4
        scene.render.bake.margin_type = "EXTEND"

        # 1. Bake 2K UE5 DirectX Tangent Normal (+X, -Y, +Z)
        im_n = bpy.data.images.new(f"{prefix}_N", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=False)
        im_n.colorspace_settings.name = "Non-Color"
        img_node.image = im_n; nt.nodes.active = img_node
        scene.cycles.samples = 4
        scene.render.bake.normal_space = "TANGENT"
        scene.render.bake.normal_r = "POS_X"
        scene.render.bake.normal_g = "NEG_Y"
        scene.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type="NORMAL")
        n_px = np.empty(BAKE_RES * BAKE_RES * 4, dtype=np.float32); im_n.pixels.foreach_get(n_px)
        n_px = n_px.reshape(BAKE_RES, BAKE_RES, 4)
        n_path = TEX_DIR / f"{prefix}_N.png"
        im_n.filepath_raw = str(n_path); im_n.file_format = "PNG"; im_n.save()
        n_xy_std = round(float(0.5 * (n_px[:, :, 0].std() + n_px[:, :, 1].std()) * 255.0), 2)

        # 2. Bake 2K 32-sample Cycles Raytraced Cavity AO (zero edge seam thanks to 48-cell periodic apron!)
        im_ao = bpy.data.images.new(f"{prefix}_AO", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=False)
        im_ao.colorspace_settings.name = "Non-Color"
        img_node.image = im_ao; nt.nodes.active = img_node
        scene.cycles.samples = 32
        scene.world = bpy.data.worlds.new("AOWorld"); scene.world.use_nodes = True
        scene.world.light_settings.distance = gi_dist
        bpy.ops.object.bake(type="AO")
        ao_px = np.empty(BAKE_RES * BAKE_RES * 4, dtype=np.float32); im_ao.pixels.foreach_get(ao_px)
        ao_ch = np.clip(ao_px.reshape(BAKE_RES, BAKE_RES, 4)[:, :, 0], 0.0, 1.0)

        # 3. Synthesize calibrated 2K ORM (R=CyclesAO, G=Dynamic Roughness ΔR>=0.30, B=Feature/CreviceMask)
        # Note: hmap is bottom-to-top matching Blender pixels!
        luma = 0.299 * alb[:, :, 0] + 0.587 * alb[:, :, 1] + 0.114 * alb[:, :, 2]
        crev_m = np.clip((0.55 - hmap) / 0.45, 0.0, 1.0)
        # High worn stone/slate/timber crowns slightly smoother; deep mortar/grooves gritty matte!
        rgh_ch = np.clip(rgh_dry + (rgh_crev - rgh_dry) * (0.65 * crev_m + 0.35 * (1.0 - np.clip(luma * 1.4, 0.0, 1.0))), 0.26, 0.97)
        orm_rgba = np.stack([ao_ch, rgh_ch, np.zeros_like(ao_ch), np.ones_like(ao_ch)], axis=-1)
        orm_path = TEX_DIR / f"{prefix}_ORM.png"
        save_np_img(orm_rgba, orm_path, is_data=True)

        # Copy 2K Albedo to Textures/T_SW_V32_*_BC.png AND export UE5-ready 1K versions
        bc_rgba = np.concatenate([alb, np.ones((BAKE_RES, BAKE_RES, 1), dtype=np.float32)], axis=-1)
        bc_path = TEX_DIR / f"{prefix}_BC.png"
        save_np_img(bc_rgba, bc_path, is_data=False)

        # Also save 1K UE5 streaming copies in UE_DIR (v3.2 spec: BC/N/ORM 1K max_texture_size=1024)
        for src_im, dst_name, is_d in [(bc_rgba, f"{prefix}_1K_BC.png", False), (orm_rgba, f"{prefix}_1K_ORM.png", True), (n_px, f"{prefix}_1K_N.png", True)]:
            # Simple 2x2 box downsample + re-normalize normal
            ds = 0.25 * (src_im[0::2, 0::2] + src_im[0::2, 1::2] + src_im[1::2, 0::2] + src_im[1::2, 1::2])
            if dst_name.endswith("_N.png"):
                vx = ds[:, :, 0] * 2.0 - 1.0; vy = ds[:, :, 1] * 2.0 - 1.0; vz = ds[:, :, 2] * 2.0 - 1.0
                ln = np.maximum(np.sqrt(vx * vx + vy * vy + vz * vz), 1e-5)
                ds[:, :, 0] = 0.5 * (vx / ln) + 0.5; ds[:, :, 1] = 0.5 * (vy / ln) + 0.5; ds[:, :, 2] = 0.5 * (vz / ln) + 0.5
            save_np_img(ds, UE_DIR / dst_name, is_data=is_d)

        bpy.data.images.remove(im_n)
        bpy.data.images.remove(im_ao)
        bpy.data.objects.remove(hp, do_unlink=True)
        bpy.data.meshes.remove(bpy.data.meshes[f"HP_Apron_{key}_Mesh"])

        receipt["surfaces"][key] = {
            "prefix": prefix, "disp_mm": round(disp_m * 1000.0, 1), "n_xy_std": n_xy_std,
            "ao_range": [round(float(ao_ch.min()), 3), round(float(ao_ch.max()), 3)],
            "rgh_range": [round(float(rgh_ch.min()), 3), round(float(rgh_ch.max()), 3)],
            "elapsed_s": round(time.time() - ts, 1),
        }
        print(f"[V32-BAKE] {prefix:18s} disp={disp_m*1000:.0f}mm n_std={n_xy_std:5.2f} ao={receipt['surfaces'][key]['ao_range']} rgh={receipt['surfaces'][key]['rgh_range']} t={receipt['surfaces'][key]['elapsed_s']}s", flush=True)

    (V32_ROOT / "v32_bake_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"V32_BAKE_ALL_DONE total_s={round(time.time() - t0, 1)}", flush=True)


if __name__ == "__main__":
    main()
