r"""Step 3a — Cycles 4K PBR Hero Showcase Plate & Transparent Studio Icon Raw Render for `KRS-338H` (`SM_SniperHeavySuppressor`).

Uses the REAL baked LowPoly mesh (`low.npz` + `mikk.npz` + `uv.npy`) and 4K Embree PBR maps (`T_SHS338_*_4K.png`):
  1. Renders 1600x1600 transparent RGBA hero icon raw -> `Model_R1/IconsRaw/muzzle_sniper_heavy_suppressor_raw.png`
     (Muzzle outlet on LEFT +X, rear QD collar on RIGHT -X, front-3/4 elevated view showcasing crown, laser bays, heat core & QD latch!)
  2. Renders 4 studio Cycles 4K PBR QA views (Port Hero, Starboard Hero, Macro QD+Heat Blast Chamber, Macro Ballistic Crown+Laser Bays)
     for stitching into `SHS338_Cycles_4K_PBR_Showcase.png`.
"""
import time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

WORK_DIR  = Path(r"D:\FPS3D\FPSGAME\Work\SniperHeavySuppressor_20261227")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227\Model_R1")
TEX_DIR   = PROD_ROOT / "Textures"
ICON_RAW  = PROD_ROOT / "IconsRaw"
ICON_RAW.mkdir(parents=True, exist_ok=True)


def make_baked_mat():
    mat = bpy.data.materials.new("M_SHS338_4K_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tnode(ch, is_srgb=False):
        im = bpy.data.images.load(str(TEX_DIR / f"T_SHS338_{ch}_4K.png"), check_existing=True)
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
    mix_ao.inputs["Factor"].default_value = 0.62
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


def add_area_light(name, loc_m, tgt_m, energy, sx, sy, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx; ld.size_y = sy
    ld.energy = energy; ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = Vector(loc_m)
    lo.rotation_euler = (Vector(tgt_m) - lo.location).to_track_quat("-Z", "Y").to_euler()
    return lo


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    d  = np.load(WORK_DIR / "low.npz")
    mk = np.load(WORK_DIR / "mikk.npz")
    uv = np.load(WORK_DIR / "uv.npy")
    p_m = d["p"].astype(np.float64) * 0.001
    f   = d["f"].astype(np.int32)
    n_b = mk["n"].astype(np.float64)

    me = bpy.data.meshes.new("SHS338_IconHero")
    me.from_pydata(p_m.tolist(), [], f.tolist())
    me.materials.append(make_baked_mat())
    me.polygons.foreach_set("material_index", [0] * len(f))
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    uv0 = me.uv_layers.new(name="UVMap")
    uv0.data.foreach_set("uv", np.ascontiguousarray(uv, dtype=np.float32).ravel())
    n_flat = n_b.reshape(-1, 3)
    n_flat = (n_flat / np.maximum(np.linalg.norm(n_flat, axis=1, keepdims=True), 1e-8)).astype(np.float32)
    me.update()
    me.normals_split_custom_set(n_flat.tolist())
    ob = bpy.data.objects.new("SHS338_IconHero", me)
    bpy.context.scene.collection.objects.link(ob)

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 56
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.denoising_use_gpu = False
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.max_bounces = 6
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.08

    w = bpy.data.worlds.new("StudioW")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.42

    center = Vector((0.155, 0.0, 0.0))
    # Crisp 4-point firearms product studio rig (strong overhead softbox strip highlights metal flutes & ribs!)
    add_area_light("KeyTopStrip",   (0.16,  0.34,  0.42), center, 24.0, 0.52, 0.18, (1.00, 0.99, 0.97))
    add_area_light("Front34Fill",   (0.54,  0.32,  0.14), center, 11.0, 0.24, 0.24, (0.94, 0.97, 1.00))
    add_area_light("RearRimCool",   (-0.22, 0.28,  0.22), center, 10.0, 0.26, 0.18, (0.90, 0.95, 1.00))
    add_area_light("UnderBounce",   (0.16,  0.24, -0.34), center,  6.5, 0.46, 0.20, (0.95, 0.92, 0.88))
    add_area_light("BackRimStar",   (0.16, -0.38,  0.30), center, 12.0, 0.48, 0.18, (0.92, 0.96, 1.00))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 78.0
    cam_d.clip_start = 0.005
    cam_d.clip_end = 10.0
    cam = bpy.data.objects.new("Cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    def frame_and_render(out_path, dir_xyz, tgt_m, dist_m, res_x, res_y, transparent=True, lens_mm=78.0):
        sc.render.film_transparent = transparent
        sc.render.resolution_x = res_x
        sc.render.resolution_y = res_y
        cam_d.lens = lens_mm
        dvec = Vector(dir_xyz).normalized()
        tgt = Vector(tgt_m)
        cam.location = tgt + dvec * dist_m
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)

    # 1) HERO ICON RAW (1600x1600 transparent RGBA): Muzzle on LEFT (+X), QD Collar on RIGHT (-X)
    # Slight front-3/4 elevated view shows ballistic crown + 3 laser bays + bronze-violet blast vents + QD ratchet!
    icon_out = ICON_RAW / "muzzle_sniper_heavy_suppressor_raw.png"
    frame_and_render(icon_out, (+0.28, +0.93, +0.22), (0.155, 0.0, 0.0), 0.78, 1600, 1600, transparent=True, lens_mm=82.0)

    # 2) 4-Panel 4K PBR Cycles Showcase Views (solid dark studio backdrop)
    sc.cycles.samples = 40
    bg.inputs["Color"].default_value = (0.045, 0.052, 0.064, 1.0)
    bg.inputs["Strength"].default_value = 0.48
    frame_and_render(WORK_DIR / "_pbr_v1_port.png",     (+0.22, +0.95, +0.20), (0.155, 0.0, 0.0), 0.62, 1280, 620, transparent=False, lens_mm=76.0)
    frame_and_render(WORK_DIR / "_pbr_v2_star.png",     (-0.22, -0.95, +0.22), (0.155, 0.0, 0.0), 0.62, 1280, 620, transparent=False, lens_mm=76.0)
    frame_and_render(WORK_DIR / "_pbr_v3_qd_blast.png", (-0.18, +0.92, +0.28), (0.062, 0.0, 0.0), 0.25, 1280, 620, transparent=False, lens_mm=74.0)
    frame_and_render(WORK_DIR / "_pbr_v4_crown.png",    (+0.62, +0.72, +0.28), (0.250, 0.0, 0.0), 0.28, 1280, 620, transparent=False, lens_mm=72.0)

    print(f"STEP3A_CYCLES_DONE in {time.time()-t0:.1f}s -> {icon_out}", flush=True)


if __name__ == "__main__":
    main()
