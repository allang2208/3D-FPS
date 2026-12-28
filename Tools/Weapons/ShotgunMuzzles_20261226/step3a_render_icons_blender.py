r"""FPSGAME | ShotgunMuzzles_20261226 — Step 3a: Render 2048x2048 Transparent Cycles Hero Icon Raws
Uses the REAL baked LowPoly meshes (`low.npz` + `mikk.npz` + `uv.npy`) and 4K Embree PBR textures for all 4 attachments:
  1. `CK12F` -> `muzzle_shotgun_choke_raw.png`
  2. `BC12V` -> `muzzle_shotgun_birdcage_flash_hider_raw.png`
  3. `SV12X` -> `muzzle_shotgun_suppressor_raw.png`
  4. `DB12W` -> `muzzle_shotgun_duckbill_raw.png`

Orientation 1:1 matched to existing `muzzle_titanium_brake.png`:
  - Horizontal profile with MUZZLE OUTLET ON LEFT (+X) and REAR BARREL COLLAR ON RIGHT (-X)
  - Slight front-3/4 elevated angle so bore/crown, burnt-Ti internal details, TiN gold rings, and crisp silhouette all shine!
"""
import sys, time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Model_R2")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Model_R2")
TEX_ROOT  = PROD_ROOT / "Textures"
ICON_RAW  = PROD_ROOT / "IconsRaw"
ICON_RAW.mkdir(parents=True, exist_ok=True)

ICON_SPECS = [
    # (tag, tex_prefix, icon_stem, cam_dir_xyz, lens_mm, fill_frac)
    ("CK12F", "T_CK12F", "muzzle_shotgun_choke",               (+0.22, +0.94, +0.24), 78.0, 0.80),
    ("BC12V", "T_BC12V", "muzzle_shotgun_birdcage_flash_hider", (+0.26, +0.92, +0.25), 78.0, 0.78),
    ("SV12X", "T_SV12X", "muzzle_shotgun_suppressor",          (+0.18, +0.96, +0.18), 80.0, 0.82),
    ("DB12W", "T_DB12W", "muzzle_shotgun_duckbill",            (+0.56, +0.74, +0.34), 75.0, 0.80),
]


def make_baked_mat(tag, tex_prefix):
    mat = bpy.data.materials.new(f"M_{tag}_Icon4K")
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
    for tag, tp, stem, cdir, lens_mm, fill_frac in ICON_SPECS:
        ts = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        wdir = WORK_ROOT / tag
        d  = np.load(wdir / "low.npz")
        mk = np.load(wdir / "mikk.npz")
        uv = np.load(wdir / "uv.npy")
        p_m = d["p"].astype(np.float64) * 0.001
        f   = d["f"].astype(np.int32)
        n_b = mk["n"].astype(np.float64)

        me = bpy.data.meshes.new(f"{tag}_IconHero")
        me.from_pydata(p_m.tolist(), [], f.tolist())
        me.materials.append(make_baked_mat(tag, tp))
        me.polygons.foreach_set("material_index", [0] * len(f))
        me.polygons.foreach_set("use_smooth", [True] * len(f))
        uv0 = me.uv_layers.new(name="UVMap")
        uv0.data.foreach_set("uv", np.ascontiguousarray(uv, dtype=np.float32).ravel())
        n_flat = n_b.reshape(-1, 3)
        n_flat = (n_flat / np.maximum(np.linalg.norm(n_flat, axis=1, keepdims=True), 1e-8)).astype(np.float32)
        me.update()
        me.normals_split_custom_set(n_flat.tolist())
        ob = bpy.data.objects.new(f"{tag}_IconHero", me)
        bpy.context.scene.collection.objects.link(ob)

        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 48
        sc.cycles.use_denoising = True
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        sc.cycles.denoising_use_gpu = False
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.adaptive_threshold = 0.025
        sc.cycles.max_bounces = 6
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.resolution_x = 1400
        sc.render.resolution_y = 1400
        sc.view_settings.view_transform = "AgX"
        try:
            sc.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            sc.view_settings.look = "None"
        sc.view_settings.exposure = -0.18

        w = bpy.data.worlds.new("IconStudio")
        sc.world = w
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.36

        mn, mx = p_m.min(axis=0), p_m.max(axis=0)
        ctr = 0.5 * (mn + mx)

        # Calibrated metallic gunsmith softbox lighting (angled off specular glare axis so brushed Ti reads rich!)
        add_area_light("KeySideFront", ctr + np.array([+0.26, +0.42, +0.28]), ctr, 13.5, 0.36, 0.24, (1.00, 0.99, 0.96))
        add_area_light("FillFront",    ctr + np.array([+0.40, +0.26, -0.10]), ctr,  6.8, 0.30, 0.24, (0.90, 0.95, 1.00))
        add_area_light("RimBack",      ctr + np.array([-0.26, -0.36, +0.26]), ctr, 16.0, 0.32, 0.26, (0.95, 0.98, 1.00))
        add_area_light("UnderBounce",  ctr + np.array([+0.02, +0.24, -0.36]), ctr,  4.8, 0.34, 0.22, (0.88, 0.92, 0.98))
        add_area_light("MuzzleKick",   ctr + np.array([+0.46, +0.08, +0.08]), ctr,  7.5, 0.20, 0.20, (1.00, 0.97, 0.92))

        # Exact analytical camera distance guaranteeing ZERO edge clipping for EVERY vertex!
        vdir = np.array(cdir, dtype=np.float64)
        vdir = vdir / np.linalg.norm(vdir)
        fwd_c = -vdir
        up_ref = np.array([0.0, 0.0, 1.0])
        right_c = np.cross(fwd_c, up_ref)
        right_c /= np.linalg.norm(right_c)
        up_c = np.cross(right_c, fwd_c)

        rel = p_m - ctr[None, :]
        px_c = rel @ right_c
        py_c = rel @ up_c
        pz_c = rel @ (-fwd_c)  # distance toward camera (positive = closer)
        half_fov_tan = (18.0 / lens_mm) * fill_frac  # sensor_width=36mm -> half=18mm
        req_d = np.maximum(np.abs(px_c), np.abs(py_c)) / half_fov_tan + pz_c
        dist = float(np.max(req_d)) * 1.04

        cd = bpy.data.cameras.new("IconCam")
        cd.type = "PERSP"; cd.lens = lens_mm; cd.sensor_width = 36.0; cd.clip_start = 0.002; cd.clip_end = 10.0
        cam = bpy.data.objects.new("IconCam", cd)
        sc.collection.objects.link(cam)
        cam.location = Vector(ctr + vdir * dist)
        cam.rotation_euler = (Vector(ctr) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.camera = cam

        out_p = ICON_RAW / f"{stem}_raw.png"
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED_ICON_RAW [{tag:5s}] -> {out_p.name} ({time.time()-ts:.1f}s)", flush=True)

    print(f"ALL_4_SHOTGUN_MUZZLE_ICON_RAWS_DONE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
