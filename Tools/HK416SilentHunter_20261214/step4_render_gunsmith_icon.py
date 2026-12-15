"""
Step 4: Render horizontal left-facing transparent body icon directly from
        HK416_SilentHunter_V4_Editable.blend (Cycles OPTIX, Film Transparent)
        and compose both:
          - Content/ColdSteelData/AttachmentIcons20260913/ue_hk416_receiver_hk416_silent_hunter_system.png (512x512)
          - Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_hk416_receiver_hk416_silent_hunter_system.png (1254x1254)
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
HK_REWORK = ROOT / r"SourceAssets\HK416Reworked20260930"
PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416SilentHunter_20261214")
REV = Path(r"F:\FPSGAMEData\ArtReviews\HK416SilentHunter_20261214")
BLEND = PROD / "Blend" / "HK416_SilentHunter_V7_Editable.blend"
RAW_OUT = PROD / "IconsRaw" / "ue_hk416_receiver_hk416_silent_hunter_system.png"
RAW_OUT.parent.mkdir(parents=True, exist_ok=True)

ICON_BASE = ROOT / "Content/ColdSteelData/AttachmentIcons20260913"
ICON_FRAMED = ICON_BASE / "FramedFirearms"
ICON_NAME = "ue_hk416_receiver_hk416_silent_hunter_system.png"
TPL_LEGENDARY = ICON_FRAMED / "ue_akm_receiver_iron_sturgeon_red_ridge.png"


def render_transparent_receiver():
    import bpy
    from mathutils import Matrix, Vector
    AUTH = json.loads((HK_REWORK / "authoring.json").read_text(encoding="utf-8"))
    R_MAT = Matrix(AUTH["root_matrix"])
    A_MAT = Matrix(AUTH["source_to_weapon_root"])
    T_ORTHO_M = R_MAT @ Matrix.Translation((A_MAT[0][3], A_MAT[1][3], A_MAT[2][3])) @ Matrix.Rotation(math.pi, 4, "Z")
    T_MM_TO_WORLD = T_ORTHO_M @ Matrix.Scale(0.001, 4)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = (dev.type in ("OPTIX", "CUDA"))
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"

    # Keep ONLY the Silent Hunter receiver + handguard + integrated stealth suppressor + lower/rails
    # (hide detachable stock, rear grip, magazine, iron sights, and arms -> pure receiver body module!)
    hide_sources = {
        "Hand_grip_low", "Magazine_low", "ironsight_low",
        "Stock_Stick_low", "Stock_body_low", "Handle_1_low",
        "Handle_2_low", "Stock_cover", "Stock_ring_low", "Shock_Res_low",
    }
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        is_sh = bool(ob.get("HK416_SilentHunterPart"))
        src = ob.get("HK416_SourceObject")
        keep = is_sh or (src and src not in hide_sources)
        ob.hide_render = not keep
        ob.hide_viewport = not keep

    # Apply stealth charcoal tint on preserved HK416 lower/rail parts (matches UE5.8 SurfaceStandard)
    for mat in bpy.data.materials:
        if mat.name.startswith("M_HK416_") and "SilentHunter" not in mat.name and "Manny" not in mat.name and mat.use_nodes:
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf and bsdf.inputs["Base Color"].is_linked:
                orig_sock = bsdf.inputs["Base Color"].links[0].from_socket
                hue = nt.nodes.new("ShaderNodeHueSaturation")
                hue.inputs["Saturation"].default_value = 0.08
                hue.inputs["Value"].default_value = 0.30
                nt.links.new(orig_sock, hue.inputs["Color"])
                nt.links.new(hue.outputs["Color"], bsdf.inputs["Base Color"])

    world = bpy.data.worlds.new("SH_IconWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.20, 0.24, 1.0)
        bg.inputs["Strength"].default_value = 0.35

    for lname, pos_mm, tgt_mm, energy, sz, col in [
        ("Key",  Vector((-700, +240, +680)), Vector((0, +190, +65)), 65.0, 0.75, (1.0, 0.97, 0.94)),
        ("Fill", Vector((-650, +380, -320)), Vector((0, +190, +65)), 18.0, 0.95, (0.85, 0.92, 1.0)),
        ("Rim",  Vector((-220, -480, +520)), Vector((0, +190, +65)), 38.0, 0.60, (1.0, 0.85, 0.72)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy; ld.size = sz; ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        pw = T_MM_TO_WORLD @ pos_mm
        tw = T_MM_TO_WORLD @ tgt_mm
        lo.location = pw
        lo.rotation_euler = (tw - pw).to_track_quat("-Z", "Y").to_euler()

    # Slight 3/4-left horizontal hero angle (left-facing muzzle!) showing diamond facets + forged carbon + orange vents
    cam_d = bpy.data.cameras.new("IconCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 0.72
    cam_d.clip_start = 0.01
    cam_d.clip_end = 50.0
    cam_o = bpy.data.objects.new("IconCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    pw = T_MM_TO_WORLD @ Vector((-1100, +240, +135))
    tw = T_MM_TO_WORLD @ Vector((0, +195, +60))
    upw = (T_MM_TO_WORLD.to_3x3() @ Vector((0, 0, 1))).normalized()
    z_ax = (pw - tw).normalized()
    x_ax = upw.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    cam_o.matrix_world = Matrix((
        (x_ax.x, y_ax.x, z_ax.x, pw.x),
        (x_ax.y, y_ax.y, z_ax.y, pw.y),
        (x_ax.z, y_ax.z, z_ax.z, pw.z),
        (0, 0, 0, 1),
    ))

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 640
    scene.render.filepath = str(RAW_OUT)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_RAW_ICON:", RAW_OUT, flush=True)


def compose_medallion():
    import numpy as np
    from PIL import Image, ImageFilter
    rgba = Image.open(RAW_OUT).convert("RGBA")
    arr = np.array(rgba)
    ys, xs = np.nonzero(arr[..., 3] > 20)
    pad = 12
    crop = rgba.crop((max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad),
                      min(rgba.width, int(xs.max()) + pad), min(rgba.height, int(ys.max()) + pad)))

    # 1) 512x512 transparent icon
    raw512 = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    sc_r = min(472.0 / crop.width, 472.0 / crop.height)
    cw, ch = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
    raw_fit = crop.resize((cw, ch), Image.Resampling.LANCZOS)
    raw512.paste(raw_fit, ((512 - cw) // 2, (512 - ch) // 2), raw_fit)
    raw512.save(ICON_BASE / ICON_NAME)

    # 2) 1254x1254 FramedFirearms Legendary Gunsmith Medallion (stealth obsidian + warm molten amber aura!)
    tpl = Image.open(TPL_LEGENDARY).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.35) * 2.2 + np.sin((xx - yy) * 0.12) * 1.4

    # Stealth charcoal-obsidian with subtle fiery ember glow radial backdrop
    plate = np.zeros((H, W, 4), dtype=np.float32)
    plate[..., 0] = np.clip(22.0 + (1.0 - t_rad ** 1.35) * 58.0 + diag, 12, 92)
    plate[..., 1] = np.clip(16.0 + (1.0 - t_rad ** 1.45) * 28.0 + diag, 10, 56)
    plate[..., 2] = np.clip(18.0 + (1.0 - t_rad ** 1.55) * 16.0 + diag, 10, 42)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")

    target_w = int(inner_r * 1.88)
    sc_m = min(target_w / crop.width, (inner_r * 1.38) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    fit_im = crop.resize((mw, mh), Image.Resampling.LANCZOS).rotate(-5.0, resample=Image.Resampling.BICUBIC, expand=True)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - fit_im.width) // 2
    py = (H - fit_im.height) // 2

    alpha_ch = fit_im.split()[3]
    aura = Image.new("RGBA", fit_im.size, (255, 118, 28, 165))
    aura.putalpha(alpha_ch.point(lambda v: int(v * 0.48)))
    aura = aura.filter(ImageFilter.GaussianBlur(radius=20))
    shadow = Image.new("RGBA", fit_im.size, (0, 0, 0, 225))
    shadow.putalpha(alpha_ch.point(lambda v: int(v * 0.75)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))

    layer.paste(aura, (px, py), aura)
    layer.paste(shadow, (px, py + 12), shadow)
    layer.paste(fit_im, (px, py), fit_im)

    la = np.array(layer, dtype=np.float32)
    la[..., 3] *= inside_mask[..., 0]
    layer_clipped = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")

    final_med = Image.alpha_composite(med_im, layer_clipped)
    final_med.save(ICON_FRAMED / ICON_NAME)
    final_med.save(REV / ICON_NAME)
    print("SAVED_MEDALLION_1254:", ICON_FRAMED / ICON_NAME, flush=True)


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_medallion()
    else:
        render_transparent_receiver()
