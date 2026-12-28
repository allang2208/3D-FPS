r"""Step 3A — Render 2048x2048 Transparent Studio Hero Gunsmith Icons for ALL 6 Pistol-Exclusive Muzzles
using their REAL baked LowPoly meshes (`low.npz` + `mikk.npz` + `uv.npy`) and 4K Embree PBR maps!

Camera orientation matches FPSGAME gunsmith muzzle icons (`muzzle_brake.png`, `ue_rsh12_muzzle_*.png`):
  - Muzzle nose points LEFT-FRONT (+X_bl toward left/camera-left) at crisp hero 3/4 view so muzzle crown,
    ports, serrations, bolts, QD collar, AND crisp 4K world-space laser markings all shine cleanly!
"""
import json, math, sys, time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\PistolExclusiveMuzzles_20261226")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolExclusiveMuzzles_20261226\Model_R1")
RAW_OUT   = PROD_ROOT / "IconsRaw"
RAW_OUT.mkdir(parents=True, exist_ok=True)


def make_baked_mat(tex_dir: Path, prefix: str, ao_strength=0.68):
    mat = bpy.data.materials.new(f"M_{prefix}_4K_Baked")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tnode(ch, is_srgb=False):
        im = bpy.data.images.load(str(tex_dir / f"T_{prefix}_{ch}_4K.png"), check_existing=True)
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
    mix_ao.inputs["Factor"].default_value = ao_strength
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


def add_area_light(name, loc_mm, tgt_mm, energy, sx_mm, sy_mm, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx_mm * 0.001
    ld.size_y = sy_mm * 0.001
    ld.energy = energy
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = Vector(loc_mm) * 0.001
    lo.rotation_euler = (Vector(tgt_mm) * 0.001 - lo.location).to_track_quat("-Z", "Y").to_euler()
    return lo


def render_icon(set_key, tex_prefix, obj_prefix, out_stem, cam_offset_mm, exposure=0.05, world_str=0.42, lens=88.0):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    w_dir = WORK_ROOT / set_key
    tex_dir = PROD_ROOT / set_key / "Textures"
    d  = np.load(w_dir / "low.npz")
    mk = np.load(w_dir / "mikk.npz")
    uv = np.load(w_dir / "uv.npy")
    meta = json.loads((w_dir / "low.json").read_text(encoding="utf-8"))

    if obj_prefix is None:
        keep_tri = np.ones(len(d["f"]), dtype=bool)
    else:
        keep_oids = [idx for idx, r in enumerate(meta) if r["name"].startswith(obj_prefix)]
        keep_tri = np.isin(d["i"], keep_oids)

    f_sub = d["f"][keep_tri].astype(np.int32)
    uv_sub = uv[keep_tri].astype(np.float32)
    n_sub = mk["n"][keep_tri].astype(np.float64)

    used_v, inv_v = np.unique(f_sub.ravel(), return_inverse=True)
    p_mm = d["p"][used_v].astype(np.float64)
    f_c = inv_v.reshape(-1, 3).astype(np.int32)

    ctr_mm = 0.5 * (p_mm.min(axis=0) + p_mm.max(axis=0))
    span_mm = float(np.linalg.norm(p_mm.max(axis=0) - p_mm.min(axis=0)))
    p_m = (p_mm - ctr_mm[None, :]) * 0.001

    me = bpy.data.meshes.new(f"Icon_{out_stem}")
    me.from_pydata(p_m.tolist(), [], f_c.tolist())
    mat = make_baked_mat(tex_dir, tex_prefix)
    me.materials.append(mat)
    me.polygons.foreach_set("material_index", [0] * len(f_c))
    me.polygons.foreach_set("use_smooth", [True] * len(f_c))
    uv0 = me.uv_layers.new(name="UVMap")
    uv0.data.foreach_set("uv", np.ascontiguousarray(uv_sub, dtype=np.float32).ravel())
    n_flat = n_sub.reshape(-1, 3)
    n_flat = (n_flat / np.maximum(np.linalg.norm(n_flat, axis=1, keepdims=True), 1e-8)).astype(np.float32)
    me.update()
    me.normals_split_custom_set(n_flat.tolist())
    ob = bpy.data.objects.new(f"Icon_{out_stem}", me)
    bpy.context.scene.collection.objects.link(ob)

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 12
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.max_bounces = 4
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 1280
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.look = "None"
    sc.view_settings.exposure = exposure

    w = bpy.data.worlds.new("StudioWorld")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.24, 0.27, 0.31, 1.0)
    bg.inputs["Strength"].default_value = world_str

    # Scale light distances proportionally to object size so small 20mm comps and 200mm suppressors have identical key/rim crispness!
    sc_l = max(1.0, span_mm / 65.0)
    e_sc = sc_l * sc_l
    add_area_light("Key",    ( 155*sc_l,  240*sc_l,  195*sc_l), (0, 0, 0), 12.5*e_sc, 210*sc_l, 160*sc_l, (1.00, 0.99, 0.96))
    add_area_light("Fill",   (-160*sc_l,  210*sc_l,  -45*sc_l), (0, 0, 0),  5.8*e_sc, 240*sc_l, 190*sc_l, (0.86, 0.93, 1.00))
    add_area_light("RimTop", ( -40*sc_l, -220*sc_l,  210*sc_l), (0, 0, 0), 14.0*e_sc, 180*sc_l, 220*sc_l, (0.94, 0.97, 1.00))
    add_area_light("FrontK", ( 260*sc_l,   50*sc_l,   40*sc_l), (0, 0, 0),  5.2*e_sc, 160*sc_l, 140*sc_l, (1.00, 0.98, 0.94))
    add_area_light("Under",  (  40*sc_l,  130*sc_l, -230*sc_l), (0, 0, 0),  3.2*e_sc, 220*sc_l, 180*sc_l, (0.88, 0.92, 0.98))

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "PERSP"
    cd.lens = lens
    cd.clip_start = 0.002
    cd.clip_end = 10.0
    cam = bpy.data.objects.new("IconCam", cd)
    sc.collection.objects.link(cam)
    cam.location = Vector(cam_offset_mm) * 0.001
    cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam

    out_png = RAW_OUT / f"{out_stem}_raw.png"
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"ICON_RAW_OK {out_stem} ({time.time()-t0:.1f}s) -> {out_png}", flush=True)


def main():
    # Camera looks from (+Y_bl Port flank, shifted slightly +X_bl front & +Z_bl elevated) so:
    #   - Muzzle nose points LEFT-FRONT, showing copper-bronze crown / PVD crown / 8-vane turbine crown clearly!
    #   - Side ports, serrations, bolts, AND crisp 4K world-space laser markings face the viewer cleanly!
    JOBS = [
        ("si2011c",      "SI2011C",       None,       "ue_pit_viper2011_muzzle_pit_viper_si_compensator",  ( 72.0, 142.0,  52.0),  0.18, 0.45, 86.0),
        ("dw715_family", "DW715_Muzzles", "DW357B_",  "ue_dan_wesson715_muzzle_dw715_muzzle_brake",        ( 48.0,  94.0,  34.0), -0.10, 0.35, 86.0),
        ("dw715_family", "DW715_Muzzles", "DW357C_",  "ue_dan_wesson715_muzzle_dw715_compact_compensator", ( 38.0,  68.0,  26.0), -0.10, 0.35, 86.0),
        ("dw715_family", "DW715_Muzzles", "DW357W_",  "ue_dan_wesson715_muzzle_dw715_target_muzzle_weight",( 66.0, 134.0,  46.0), -0.05, 0.38, 86.0),
        ("rshb12",       "RSHB12",        None,       "ue_rsh12_muzzle_rsh12_large_caliber_brake",         (125.0, 235.0,  72.0),  0.22, 0.48, 86.0),
        ("rshs12",       "RSHS12",        None,       "ue_rsh12_muzzle_rsh12_heavy_suppressor",            (215.0, 420.0, 118.0),  0.24, 0.48, 86.0),
    ]
    for args in JOBS:
        render_icon(*args)
    print("ALL_6_RAW_ICONS_DONE", flush=True)


if __name__ == "__main__":
    main()
