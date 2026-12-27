r"""BPG-18M Model R1 — Render 2048x2048 Transparent Studio Hero Icon Raw (`IconsRaw/reargrip_balanced_reargrip_raw.png`)
using the REAL baked LowPoly mesh (`low.npz` + `mikk.npz` + `uv.npy`) and 4K Embree PBR maps!
Camera angle 1:1 matched with `reargrip_phantom_reargrip.png` (Port +X view, front serrations facing LEFT,
slight front-3/4 turn so front serrations, side chevron panel, BPG-18M nameplate & bronze index pin all shine!).
"""
import math, sys, time
from pathlib import Path
import bpy
import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from build_balanced_concept_r1 import u2b

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Model_R1")
TEX_DIR   = PROD_ROOT / "Textures"
ICON_RAW  = PROD_ROOT / "IconsRaw" / "reargrip_balanced_reargrip_raw.png"
ICON_RAW.parent.mkdir(parents=True, exist_ok=True)


def make_baked_material():
    mat = bpy.data.materials.new("M_BPG18M_4K_Baked")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tnode(ch, is_srgb=False):
        im = bpy.data.images.load(str(TEX_DIR / f"T_BPG18M_{ch}_4K.png"), check_existing=True)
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
    mix_ao.inputs["Factor"].default_value = 0.65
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


def add_area_light(name, loc_mm, tgt_mm, energy, size_x, size_y, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = size_x * 0.001
    ld.size_y = size_y * 0.001
    ld.energy = energy
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = u2b(*loc_mm)
    lo.rotation_euler = (u2b(*tgt_mm) - lo.location).to_track_quat("-Z", "Y").to_euler()
    return lo


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    d  = np.load(WORK_ROOT / "low.npz")
    mk = np.load(WORK_ROOT / "mikk.npz")
    uv = np.load(WORK_ROOT / "uv.npy")
    p_m = d["p"].astype(np.float64) * 0.001
    f   = d["f"].astype(np.int32)
    n_b = mk["n"].astype(np.float64)

    me = bpy.data.meshes.new("BPG18M_IconHero")
    me.from_pydata(p_m.tolist(), [], f.tolist())
    mat = make_baked_material()
    me.materials.append(mat)
    me.polygons.foreach_set("material_index", [0] * len(f))
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    uv0 = me.uv_layers.new(name="UVMap")
    uv0.data.foreach_set("uv", np.ascontiguousarray(uv, dtype=np.float32).ravel())
    n_flat = n_b.reshape(-1, 3)
    n_flat = (n_flat / np.maximum(np.linalg.norm(n_flat, axis=1, keepdims=True), 1e-8)).astype(np.float32)
    me.update()
    me.normals_split_custom_set(n_flat.tolist())
    ob = bpy.data.objects.new("BPG18M_IconHero", me)
    bpy.context.scene.collection.objects.link(ob)

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"; prefs.get_devices()
    for dev in prefs.devices:
        dev.use = (dev.type != "CPU")
    sc.cycles.samples = 96
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_x = 2048
    sc.render.resolution_y = 2048
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.25

    w = bpy.data.worlds.new("IconStudioWorld")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.19, 1.0)
    bg.inputs["Strength"].default_value = 0.28

    tgt = (0.0, -30.5, -51.0)
    # Calibrated studio lighting at 0.35 m distance -> authentic rich dark charcoal polymer + crisp metallic speculars!
    add_area_light("KeyLight",    (360,  190,  180), tgt, energy=9.5,  size_x=220, size_y=180, color=(1.00, 0.99, 0.97))
    add_area_light("FillFront",   (290,  250,  -40), tgt, energy=3.8,  size_x=260, size_y=220, color=(0.88, 0.93, 1.00))
    add_area_light("RimBack",     (110, -320,  150), tgt, energy=11.0, size_x=150, size_y=240, color=(0.94, 0.97, 1.00))
    add_area_light("TopKick",     ( 90,   50,  290), tgt, energy=4.5,  size_x=200, size_y=160, color=(1.00, 1.00, 1.00))
    add_area_light("UnderBounce", (220,  -20, -260), tgt, energy=2.0,  size_x=220, size_y=180, color=(0.88, 0.92, 0.98))

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "PERSP"
    cd.lens = 85.0
    cd.clip_start = 0.005
    cd.clip_end = 10.0
    cam = bpy.data.objects.new("IconCam", cd)
    sc.collection.objects.link(cam)
    # Port (+X) view with subtle 16 deg front-3/4 turn -> front 13 serrations, chevron panel, nameplate & bronze pin all pop!
    cam.location = u2b(310.0, 92.0, -26.0)
    cam.rotation_euler = (u2b(*tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.filepath = str(ICON_RAW)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_BPG18M_ICON_RAW: {ICON_RAW} ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
