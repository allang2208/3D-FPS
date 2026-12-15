"""Step 6: Render left-facing transparent body module icon + FramedFirearms legendary medallion
from F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Source/M16_DawnVerdict_Master.blend
using Blender 5.1 Cycles OptiX (Film Transparent), plus a full-rifle 800x320 backup icon.

Outputs:
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_dawn_verdict_system.png (512x512)
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_dawn_verdict_system.png (1254x1254)
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/ue_m16a2_m16a2_dawn_verdict_system.png (800x320, later optionally refreshed by UE IconCatalogCommandlet)
  - F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/Icons_Preview.png
"""
import sys
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")
REV = Path(r"F:\FPSGAMEData\ArtReviews\M16DawnVerdict_20261214")
MASTER_BLEND = PROD / "Source" / "M16_DawnVerdict_Master.blend"
TEX_DIR = PROD / "Textures"
RAW_DIR = PROD / "IconsRaw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
REV.mkdir(parents=True, exist_ok=True)

RAW_RECEIVER = RAW_DIR / "ue_m16a2_receiver_raw.png"
RAW_FULL = RAW_DIR / "ue_m16a2_full_raw.png"

ICON_BASE = ROOT / "Content/ColdSteelData/AttachmentIcons20260913"
ICON_FRAMED = ICON_BASE / "FramedFirearms"
ICON_CATALOG = ROOT / "Content/ColdSteelData/Icons"
RECV_NAME = "ue_m16a2_receiver_m16a2_dawn_verdict_system.png"
CAT_NAME = "ue_m16a2_m16a2_dawn_verdict_system.png"
TPL_LEGENDARY = ICON_FRAMED / "ue_akm_receiver_iron_sturgeon_red_ridge.png"


def render_blender():
    import bpy
    from mathutils import Vector

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene

    def load_tex(path: Path, colorspace="sRGB"):
        im = bpy.data.images.load(str(path), check_existing=True)
        im.colorspace_settings.name = colorspace
        return im

    def build_pbr_mat(mat, prefix):
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = load_tex(TEX_DIR / f"T_M16Dawn_{prefix}_BC.png", "sRGB")
        nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = load_tex(TEX_DIR / f"T_M16Dawn_{prefix}_ORM.png", "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.16
            bsdf.inputs["Coat Roughness"].default_value = 0.20

        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = load_tex(TEX_DIR / f"T_M16Dawn_{prefix}_N.png", "Non-Color")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.95
        nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    def build_golden_crystal_mat(mat):
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.98, 0.48, 0.03, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.015
        bsdf.inputs["IOR"].default_value = 1.77
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.94
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
            bsdf.inputs["Coat Roughness"].default_value = 0.012
        t_fr = nt.nodes.new("ShaderNodeTexImage")
        t_fr.image = load_tex(TEX_DIR / "T_M16Dawn_Crystal_Fracture.png", "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_fr.outputs["Color"], sep.inputs["Color"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.16
        ramp.color_ramp.elements[0].color = (0.42, 0.12, 0.004, 1.0)
        e_mid = ramp.color_ramp.elements.new(0.58)
        e_mid.color = (0.98, 0.54, 0.03, 1.0)
        ramp.color_ramp.elements[2].position = 0.90
        ramp.color_ramp.elements[2].color = (1.0, 0.90, 0.36, 1.0)
        nt.links.new(sep.outputs["Red"], ramp.inputs["Fac"])
        if "Emission Color" in bsdf.inputs:
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.35
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.08
        nt.links.new(sep.outputs["Blue"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def build_dawn_emissive_mat(mat):
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.82, 0.42, 0.03, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.95
        bsdf.inputs["Roughness"].default_value = 0.14
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.54
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (1.0, 0.85, 0.32, 1.0)
        e_m = ramp.color_ramp.elements.new(0.35)
        e_m.color = (0.92, 0.48, 0.04, 1.0)
        ramp.color_ramp.elements[2].position = 0.74
        ramp.color_ramp.elements[2].color = (0.20, 0.07, 0.004, 1.0)
        nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
        if "Emission Color" in bsdf.inputs:
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 2.40
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if "MI_M16Dawn_Body" in bpy.data.materials:
        build_pbr_mat(bpy.data.materials["MI_M16Dawn_Body"], "Body")
    if "MI_M16Dawn_Handguard" in bpy.data.materials:
        build_pbr_mat(bpy.data.materials["MI_M16Dawn_Handguard"], "Handguard")
    if "M_M16Dawn_Crystal" in bpy.data.materials:
        build_golden_crystal_mat(bpy.data.materials["M_M16Dawn_Crystal"])
    if "M_M16Dawn_Emissive" in bpy.data.materials:
        build_dawn_emissive_mat(bpy.data.materials["M_M16Dawn_Emissive"])

    factory_specs = {
        "M16A2_Stock_Ref":      ((0.024, 0.026, 0.030, 1.0), 0.12, 0.50, 0.34),
        "M16A2_PistolGrip_Ref": ((0.020, 0.022, 0.025, 1.0), 0.08, 0.58, 0.28),
        "M16A2_Magazine_Ref":   ((0.036, 0.040, 0.046, 1.0), 0.78, 0.38, 0.48),
        "M16A2_Muzzle_Ref":     ((0.042, 0.046, 0.052, 1.0), 0.88, 0.32, 0.52),
    }
    for ob_name, (col, met, rgh, spec) in factory_specs.items():
        if ob_name in bpy.data.objects:
            ob = bpy.data.objects[ob_name]
            m = bpy.data.materials.new("IconMat_" + ob_name)
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Base Color"].default_value = col
            bsdf.inputs["Metallic"].default_value = met
            bsdf.inputs["Roughness"].default_value = rgh
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = spec
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            ob.data.materials.clear()
            ob.data.materials.append(m)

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
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = -0.35

    world = bpy.data.worlds.new("IconStudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.17, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.42

    def add_area(name, loc, target, energy, sz_x, sz_y, col):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = sz_x
        ld.size_y = sz_y
        ld.energy = energy
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    tgt_body = Vector((0.0, -0.30, 0.075))
    add_area("KeyLeftHigh", Vector((+1.55, -0.55, +1.25)), tgt_body, 145, 1.8, 0.65, (1.0, 0.98, 0.94))
    add_area("FillLeftLow", Vector((+1.45, +0.10, -0.85)), tgt_body, 42, 1.6, 0.70, (0.88, 0.93, 1.0))
    add_area("RimTop",      Vector((-0.35, -0.30, +1.50)), tgt_body, 120, 2.2, 0.36, (1.0, 0.94, 0.82))
    add_area("GemCatch",    Vector((+0.42, -0.18, +0.28)), Vector((0.018, -0.1465, 0.0955)), 16, 0.16, 0.16, (1.0, 0.90, 0.68))

    cam_d = bpy.data.cameras.new("IconCam")
    cam_d.type = "ORTHO"
    cam_d.clip_start = 0.01
    cam_d.clip_end = 50.0
    cam_o = bpy.data.objects.new("IconCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    removable = {"M16A2_Stock_Ref", "M16A2_PistolGrip_Ref", "M16A2_Magazine_Ref", "M16A2_Muzzle_Ref"}

    # Pass A: Pure Receiver + Handguard + Front Sight + Carry Handle (hide detachable stock/grip/mag/flash-hider)
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            hide = (ob.name in removable) or ("Manny" in ob.name) or ("Arm" in ob.name)
            ob.hide_render = hide
            ob.hide_viewport = hide

    # Slight elevated left-profile orthographic angle to show fluted carry handle, crystal core & glowing conduit
    cam_d.ortho_scale = 0.86
    cam_o.location = Vector((+1.60, -0.37, +0.165))
    cam_o.rotation_euler = (Vector((0.0, -0.34, +0.072)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 640
    scene.render.filepath = str(RAW_RECEIVER)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_RAW_RECEIVER:", RAW_RECEIVER, flush=True)

    # Pass B: Full Rifle Orthographic Profile (matching ue_m16a2.png 800x320 exact left-facing side profile)
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            hide = ("Manny" in ob.name) or ("Arm" in ob.name)
            ob.hide_render = hide
            ob.hide_viewport = hide

    cam_d.ortho_scale = 1.24
    cam_o.location = Vector((+1.80, -0.231, +0.040))
    cam_o.rotation_euler = (Vector((0.0, -0.231, +0.040)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 640
    scene.render.filepath = str(RAW_FULL)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_RAW_FULL:", RAW_FULL, flush=True)


def compose_icons():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    def tight_crop(img: Image.Image, pad=12):
        arr = np.array(img)
        ys, xs = np.nonzero(arr[..., 3] > 18)
        return img.crop((
            max(0, int(xs.min()) - pad),
            max(0, int(ys.min()) - pad),
            min(img.width, int(xs.max()) + pad),
            min(img.height, int(ys.max()) + pad),
        ))

    # 1) 512x512 Transparent Receiver Icon
    recv_rgba = Image.open(RAW_RECEIVER).convert("RGBA")
    crop_r = tight_crop(recv_rgba, pad=12)
    raw512 = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    sc_r = min(476.0 / crop_r.width, 476.0 / crop_r.height)
    cw, ch = max(1, int(crop_r.width * sc_r)), max(1, int(crop_r.height * sc_r))
    fit_r = crop_r.resize((cw, ch), Image.Resampling.LANCZOS)
    raw512.paste(fit_r, ((512 - cw) // 2, (512 - ch) // 2), fit_r)
    raw512.save(ICON_BASE / RECV_NAME)
    print("SAVED_RAW_512:", ICON_BASE / RECV_NAME)

    # 2) 1254x1254 FramedFirearms Legendary Medallion (deep obsidian-bronze with sacred dawn-gold radial aura!)
    tpl = Image.open(TPL_LEGENDARY).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.35) * 2.2 + np.sin((xx - yy) * 0.12) * 1.4

    # Deep cathedral obsidian with warm golden-amber dawn radial glow so ivory ceramic + gold pop vividly!
    plate = np.zeros((H, W, 4), dtype=np.float32)
    plate[..., 0] = np.clip(18.0 + (1.0 - t_rad ** 1.30) * 68.0 + diag, 10, 102)
    plate[..., 1] = np.clip(15.0 + (1.0 - t_rad ** 1.40) * 46.0 + diag, 9, 76)
    plate[..., 2] = np.clip(16.0 + (1.0 - t_rad ** 1.60) * 16.0 + diag, 9, 40)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")

    target_w = int(inner_r * 1.88)
    sc_m = min(target_w / crop_r.width, (inner_r * 1.36) / crop_r.height)
    mw, mh = max(1, int(crop_r.width * sc_m)), max(1, int(crop_r.height * sc_m))
    fit_m = crop_r.resize((mw, mh), Image.Resampling.LANCZOS).rotate(-5.0, resample=Image.Resampling.BICUBIC, expand=True)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - fit_m.width) // 2
    py = (H - fit_m.height) // 2

    alpha_ch = fit_m.split()[3]
    aura = Image.new("RGBA", fit_m.size, (255, 194, 72, 175))
    aura.putalpha(alpha_ch.point(lambda v: int(v * 0.45)))
    aura = aura.filter(ImageFilter.GaussianBlur(radius=22))
    shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 235))
    shadow.putalpha(alpha_ch.point(lambda v: int(v * 0.78)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))

    layer.paste(aura, (px, py), aura)
    layer.paste(shadow, (px, py + 12), shadow)
    layer.paste(fit_m, (px, py), fit_m)

    la = np.array(layer, dtype=np.float32)
    la[..., 3] *= inside_mask[..., 0]
    layer_clipped = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")

    final_med = Image.alpha_composite(med_im, layer_clipped)
    final_med.save(ICON_FRAMED / RECV_NAME)
    final_med.save(REV / RECV_NAME)
    print("SAVED_FRAMED_1254:", ICON_FRAMED / RECV_NAME)

    # 3) 800x320 Inventory Catalog Icon (matching ue_m16a2.png exact horizontal span & padding!)
    full_rgba = Image.open(RAW_FULL).convert("RGBA")
    crop_f = tight_crop(full_rgba, pad=8)
    cat_im = Image.new("RGBA", (800, 320), (0, 0, 0, 0))
    # Match ue_m16a2.png visual margins: ~730x240 inner box centered
    sc_f = min(728.0 / crop_f.width, 250.0 / crop_f.height)
    fw, fh = max(1, int(crop_f.width * sc_f)), max(1, int(crop_f.height * sc_f))
    fit_f = crop_f.resize((fw, fh), Image.Resampling.LANCZOS)
    cat_im.paste(fit_f, ((800 - fw) // 2, (320 - fh) // 2), fit_f)
    cat_im.save(ICON_CATALOG / CAT_NAME)
    cat_im.save(REV / CAT_NAME)
    print("SAVED_CATALOG_800x320:", ICON_CATALOG / CAT_NAME)

    # 4) Quick review sheet showing all 3 generated icons together on dark slate
    sheet = Image.new("RGB", (1420, 620), (24, 27, 32))
    dr = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
    except Exception:
        font = ImageFont.load_default()
    dr.text((24, 16), "M16A2 Dawn Verdict — Generated Gunsmith Medallion (1254px), Receiver Part (512px) & Catalog Icon (800x320)", fill=(248, 208, 128), font=font)

    med_s = final_med.resize((460, 460), Image.Resampling.LANCZOS)
    sheet.paste(med_s, (24, 72), med_s)
    dr.text((24, 544), "FramedFirearms (1254x1254)", fill=(225, 230, 238), font=font)

    raw_s = raw512.resize((320, 320), Image.Resampling.LANCZOS)
    sheet.paste(raw_s, (510, 72), raw_s)
    dr.text((510, 408), "AttachmentIcon (512x512)", fill=(225, 230, 238), font=font)

    cat_s = cat_im.resize((540, 216), Image.Resampling.LANCZOS)
    sheet.paste(cat_s, (854, 124), cat_s)
    dr.text((854, 360), "Inventory Catalog (800x320)", fill=(225, 230, 238), font=font)

    prev_path = REV / "Icons_Preview.png"
    sheet.save(prev_path)
    print("SAVED_ICONS_PREVIEW:", prev_path)


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_icons()
    else:
        render_blender()
