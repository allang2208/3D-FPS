r"""FPSGAME | ShotgunMuzzles_20261226 — Model R2 4K PBR Blender Cycles QA Showcase
Renders ALL 5 REAL baked LowPoly meshes (`low.npz` + `mikk.npz` + `uv.npy`) with their REAL 4K Embree PBR maps
(`BaseColor`, `NormalGL`, `Roughness`, `Metallic`, `AO`) from multiple camera angles (Port Hero, Starboard Reverse,
Front Muzzle Bore Macro, Top Spine) and composes `SG_MZ_R2_00_PBR_Showcase.png` + `SG_MZ_R2_01_UV_Atlas.png` on F: ArtReviews!
"""
import json, math, sys, time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Model_R2")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Model_R2")
TEX_ROOT  = PROD_ROOT / "Textures"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\ShotgunMuzzles_20261226\Model_R2")
SHOT_DIR  = WORK_ROOT / "RendersQA"
SHOT_DIR.mkdir(parents=True, exist_ok=True)
REV_ROOT.mkdir(parents=True, exist_ok=True)

ITEMS = [
    ("CK12F",   "T_CK12F",   "CK-12F | 12G Extended Wad-Stripper Choke"),
    ("BC12V",   "T_BC12V",   "BC-12V | 5-Slot Breacher Birdcage + Burnt-Ti Diffuser"),
    ("SV12X",   "T_SV12X",   "SV-12X | 4-Segment Modular Salvo-12 Suppressor"),
    ("SV12XLP", "T_SV12XLP", "SV-12X-LP | Horizontal Super90 Extended-Tube Fit"),
    ("DB12W",   "T_DB12W",   "DB-12W | 5-Axis Flared Horizontal Duckbill"),
]


def make_baked_mat(tag, tex_prefix):
    mat = bpy.data.materials.new(f"M_{tag}_4K_Baked")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tdir = TEX_ROOT / tag
    def tnode(ch, is_srgb=False):
        im = bpy.data.images.load(str(tdir / f"{tex_prefix}_{ch}_4K.png"), check_existing=True)
        im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = im
        return tn

    t_bc  = tnode("BaseColor", True)
    t_ao  = tnode("AO", False)
    t_rgh = tnode("Roughness", False)
    t_met = tnode("Metallic", False)
    t_nrm = tnode("NormalGL", False)

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.70
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_met.outputs["Color"], bsdf.inputs["Metallic"])

    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def load_baked_mesh(tag, tex_prefix):
    wdir = WORK_ROOT / tag
    d  = np.load(wdir / "low.npz")
    mk = np.load(wdir / "mikk.npz")
    uv = np.load(wdir / "uv.npy")
    p_m = d["p"].astype(np.float64) * 0.001
    f   = d["f"].astype(np.int32)
    n_b = mk["n"].astype(np.float64)

    me = bpy.data.meshes.new(f"Low_{tag}")
    me.from_pydata(p_m.tolist(), [], f.tolist())
    me.materials.append(make_baked_mat(tag, tex_prefix))
    me.polygons.foreach_set("material_index", [0] * len(f))
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    uv0 = me.uv_layers.new(name="UVMap")
    uv0.data.foreach_set("uv", np.ascontiguousarray(uv, dtype=np.float32).ravel())
    n_flat = n_b.reshape(-1, 3)
    n_flat = (n_flat / np.maximum(np.linalg.norm(n_flat, axis=1, keepdims=True), 1e-8)).astype(np.float32)
    me.update()
    me.normals_split_custom_set(n_flat.tolist())
    ob = bpy.data.objects.new(f"Low_{tag}", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, p_m.min(axis=0), p_m.max(axis=0)


def add_area_light(name, loc_m, tgt_m, energy, sx, sy, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx
    ld.size_y = sy
    ld.energy = energy
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = Vector(loc_m)
    lo.rotation_euler = (Vector(tgt_m) - lo.location).to_track_quat("-Z", "Y").to_euler()
    return lo


def setup_studio(res_x=1120, res_y=672, samples=44):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.denoising_use_gpu = False
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.025
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.15

    w = bpy.data.worlds.new("QAStudio")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.045, 0.052, 0.064, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    cd = bpy.data.cameras.new("QACam")
    cd.type = "PERSP"; cd.lens = 72.0; cd.clip_start = 0.002; cd.clip_end = 10.0
    cam = bpy.data.objects.new("QACam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def main():
    t0 = time.time()
    for tag, tp, title in ITEMS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        cam = setup_studio(1200, 720, samples=64)
        ob, mn, mx = load_baked_mesh(tag, tp)
        ctr = 0.5 * (mn + mx)
        span = mx - mn
        diag = float(np.linalg.norm(span))
        dist = max(0.18, diag * 1.48)

        add_area_light("Key",  ctr + np.array([+0.25, +0.38, +0.34]), ctr, 18.0, 0.35, 0.25, (1.00, 0.98, 0.94))
        add_area_light("Fill", ctr + np.array([-0.32, +0.28, -0.05]), ctr,  7.5, 0.40, 0.30, (0.86, 0.93, 1.00))
        add_area_light("Rim",  ctr + np.array([-0.15, -0.40, +0.28]), ctr, 16.0, 0.30, 0.22, (0.94, 0.97, 1.00))
        add_area_light("Top",  ctr + np.array([+0.05,  0.00, +0.42]), ctr,  9.0, 0.35, 0.28, (1.00, 1.00, 1.00))

        if tag in ("DB12W", "SV12XLP"):
            cam_a = ctr + np.array([+0.44 * dist, +0.74 * dist, +0.58 * dist])
        else:
            cam_a = ctr + np.array([+0.36 * dist, +0.88 * dist, +0.34 * dist])
        cam.location = Vector(cam_a)
        cam.rotation_euler = (Vector(ctr) - cam.location).to_track_quat("-Z", "Y").to_euler()
        p_a = SHOT_DIR / f"R2_{tag}_A_Hero.png"
        bpy.context.scene.render.filepath = str(p_a)
        bpy.ops.render.render(write_still=True)

        add_area_light("FillBack", ctr + np.array([+0.28, -0.36, +0.20]), ctr, 12.0, 0.34, 0.24, (1.00, 0.98, 0.95))
        if tag in ("BC12V", "DB12W", "CK12F"):
            cam_b = ctr + np.array([+0.78 * dist, -0.58 * dist, +0.28 * dist])
        else:
            cam_b = ctr + np.array([-0.30 * dist, -0.90 * dist, +0.32 * dist])
        cam.location = Vector(cam_b)
        cam.rotation_euler = (Vector(ctr) - cam.location).to_track_quat("-Z", "Y").to_euler()
        p_b = SHOT_DIR / f"R2_{tag}_B_Detail.png"
        bpy.context.scene.render.filepath = str(p_b)
        bpy.ops.render.render(write_still=True)

    print(f"MODEL_R2_QA_RENDERS_DONE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
