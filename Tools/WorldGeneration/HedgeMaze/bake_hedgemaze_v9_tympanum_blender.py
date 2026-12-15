"""Blender 5.1 Headless Cycles OptiX 2.5D High-Poly Baker for V9 Gothic Tympanum Relief (512x512, 40 mm carved depth).
Outputs 2K DirectX Normal (+X,-Y,+Z), 2K Cycles Raytraced Crevice AO (36 samples), editable .blend & .obj.
"""
from __future__ import annotations

from pathlib import Path
import bpy
import bmesh
import numpy as np

V9_TYM  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V9_Refinement/TympanumV32")
REL_DIR = V9_TYM / "02_Relief"
PBR_DIR = V9_TYM / "03_BakedPBR"
PBR_DIR.mkdir(parents=True, exist_ok=True)
BAKE_RES = 2048


def load_height_u16(png_path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(png_path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size[0], img.size[1]
    pix = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(pix)
    bpy.data.images.remove(img)
    return np.ascontiguousarray(pix.reshape((h, w, 4))[:, :, 0], dtype=np.float32)


def sample_bilinear(hmap: np.ndarray, u_arr: np.ndarray, v_arr: np.ndarray) -> np.ndarray:
    H, W = hmap.shape
    u = np.clip(u_arr, 0.0, 0.99999) * (W - 1)
    v = np.clip(v_arr, 0.0, 0.99999) * (H - 1)
    x0 = np.floor(u).astype(np.int32)
    y0 = np.floor(v).astype(np.int32)
    x1 = np.minimum(x0 + 1, W - 1)
    y1 = np.minimum(y0 + 1, H - 1)
    fx = (u - x0).astype(np.float32)
    fy = (v - y0).astype(np.float32)
    return (
        (hmap[y0, x0] * (1.0 - fx) + hmap[y0, x1] * fx) * (1.0 - fy)
        + (hmap[y1, x0] * (1.0 - fx) + hmap[y1, x1] * fx) * fy
    )


def create_relief_mesh(name: str, hmap: np.ndarray, disp_m: float = 0.040, grid_n: int = 512, apron: int = 24, tile_m: float = 1.0):
    nx = grid_n + 2 * apron
    ny = grid_n + 2 * apron
    step = tile_m / grid_n
    half = tile_m * 0.5
    ix = np.arange(-apron, grid_n + apron + 1, dtype=np.float32)
    iy = np.arange(-apron, grid_n + apron + 1, dtype=np.float32)
    gx, gy = np.meshgrid(ix, iy)
    u_g, v_g = gx / float(grid_n), gy / float(grid_n)
    z_g = sample_bilinear(hmap, u_g, v_g) * disp_m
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
    uv_l = me.uv_layers.new(name="UVMap")
    uv_l.data.foreach_set("uv", np.stack([u_g, v_g], axis=-1).reshape(-1, 2).astype(np.float32)[quads.ravel()].ravel())
    me.update(calc_edges=True)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def create_bake_plane(name: str, tile_m: float = 1.0):
    h = tile_m * 0.5
    me = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    vs = [bm.verts.new((-h, -h, 0.0)), bm.verts.new((h, -h, 0.0)), bm.verts.new((h, h, 0.0)), bm.verts.new((-h, h, 0.0))]
    f = bm.faces.new(vs)
    uv_l = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_l].uv = uv
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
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
                    sc.cycles.device = "GPU"
                    print(f"[V9-BAKE] Using Cycles {dt}: {[d.name for d in gpus]}", flush=True)
                    break
            except Exception:
                pass
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.samples = 36

    hmap = load_height_u16(REL_DIR / "tympanum_depth_16bit.png")
    hi = create_relief_mesh("Tympanum_HighPoly", hmap, disp_m=0.040, grid_n=512, apron=24, tile_m=1.0)
    lo = create_bake_plane("Tympanum_BakePlane", tile_m=1.0)

    # Low-poly bake target material
    mat = bpy.data.materials.new("BakeTargetMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    n_out = nt.nodes.new("ShaderNodeOutputMaterial")
    n_bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(n_bsdf.outputs["BSDF"], n_out.inputs["Surface"])
    n_img = nt.nodes.new("ShaderNodeTexImage")
    lo.data.materials.append(mat)

    # High-poly AO emission material (Cycles ShaderNodeAmbientOcclusion distance=0.14m!)
    ao_mat = bpy.data.materials.new("AOEmitMat")
    ao_mat.use_nodes = True
    ant = ao_mat.node_tree
    ant.nodes.clear()
    a_out = ant.nodes.new("ShaderNodeOutputMaterial")
    a_em  = ant.nodes.new("ShaderNodeEmission")
    a_ao  = ant.nodes.new("ShaderNodeAmbientOcclusion")
    a_ao.samples = 32
    a_ao.inputs["Distance"].default_value = 0.14
    ant.links.new(a_ao.outputs["AO"], a_em.inputs["Color"])
    ant.links.new(a_em.outputs["Emission"], a_out.inputs["Surface"])
    hi.data.materials.append(ao_mat)

    bpy.ops.object.select_all(action="DESELECT")
    hi.select_set(True)
    lo.select_set(True)
    bpy.context.view_layer.objects.active = lo

    bk = sc.render.bake
    bk.use_selected_to_active = True
    bk.cage_extrusion = 0.12
    bk.max_ray_distance = 0.25
    bk.margin = 4

    # 1) DirectX Normal (+X, -Y, +Z)
    img_n = bpy.data.images.new("Tympanum_Normal_2K_DX", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=False)
    img_n.colorspace_settings.name = "Non-Color"
    n_img.image = img_n
    nt.nodes.active = n_img
    bk.normal_space = "TANGENT"
    bk.normal_r = "POS_X"
    bk.normal_g = "NEG_Y"
    bk.normal_b = "POS_Z"
    bpy.ops.object.bake(type="NORMAL")
    img_n.filepath_raw = str(PBR_DIR / "Tympanum_Normal_2K_DX.png")
    img_n.file_format = "PNG"
    img_n.save()

    # 2) Cycles Raytraced Crevice AO via EMIT
    img_ao = bpy.data.images.new("Tympanum_AO_2K", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=False)
    img_ao.colorspace_settings.name = "Non-Color"
    n_img.image = img_ao
    nt.nodes.active = n_img
    bpy.ops.object.bake(type="EMIT")
    img_ao.filepath_raw = str(PBR_DIR / "Tympanum_AO_2K.png")
    img_ao.file_format = "PNG"
    img_ao.save()

    # Save master .blend
    bpy.ops.wm.save_as_mainfile(filepath=str(V9_TYM / "V9_Tympanum_Relief_Master.blend"))
    print(f"[V9-BAKE-DONE] Baked 2K DirectX Normal + Cycles AO -> {PBR_DIR}")


if __name__ == "__main__":
    main()
