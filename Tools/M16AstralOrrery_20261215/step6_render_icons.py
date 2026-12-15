"""Step 6: Render left-facing transparent body module icon + FramedFirearms legendary medallion
(deep cosmic obsidian-indigo plate with star-sapphire radial aura!) + 800x320 full-rifle catalog icon
from M16_AstralOrrery_V4_Shaded.blend (Film Transparent, Cycles OptiX).

Outputs:
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_astral_orrery_system.png (512x512)
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_astral_orrery_system.png (1254x1254)
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/ue_m16a2_m16a2_astral_orrery_system.png (800x320)
  - F:/FPSGAMEData/ArtReviews/M16AstralOrrery_20261215/Icons_Preview.png
"""
import sys
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
REV = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215")
SHADED_BLEND = PROD / "Source" / "M16_AstralOrrery_V4_Shaded.blend"
RAW_DIR = PROD / "IconsRaw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
REV.mkdir(parents=True, exist_ok=True)

RAW_RECEIVER = RAW_DIR / "ue_m16a2_astral_receiver_raw.png"
RAW_FULL = RAW_DIR / "ue_m16a2_astral_full_raw.png"

ICON_BASE = ROOT / "Content/ColdSteelData/AttachmentIcons20260913"
ICON_FRAMED = ICON_BASE / "FramedFirearms"
ICON_CATALOG = ROOT / "Content/ColdSteelData/Icons"
RECV_NAME = "ue_m16a2_receiver_m16a2_astral_orrery_system.png"
CAT_NAME = "ue_m16a2_m16a2_astral_orrery_system.png"
TPL_LEGENDARY = ICON_FRAMED / "ue_akm_receiver_iron_sturgeon_red_ridge.png"


def render_blender():
    import bpy
    from mathutils import Vector

    bpy.ops.wm.open_mainfile(filepath=str(SHADED_BLEND))
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 96
    scene.view_settings.exposure = 0.05

    # Hide StudioFloor for pure alpha cutout!
    if "StudioFloor" in bpy.data.objects:
        bpy.data.objects["StudioFloor"].hide_render = True

    cam_d = bpy.data.cameras.new("IconCam")
    cam_d.type = "ORTHO"
    cam_o = bpy.data.objects.new("IconCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    removable = {"M16A2_Stock_Ref", "M16A2_PistolGrip_Ref", "M16A2_Magazine_Ref", "StudioFloor"}

    # Pass A: Pure Receiver + Square Barrel + Split Blades + Spinning Gyro Core (hide detachable stock/grip/mag)
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            hide = (ob.name in removable) or ("Manny" in ob.name) or ("Arm" in ob.name)
            ob.hide_render = hide
            ob.hide_viewport = hide

    cam_d.ortho_scale = 0.90
    cam_o.location = Vector((+1.65, -0.39, +0.165))
    cam_o.rotation_euler = (Vector((0.0, -0.37, +0.088)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 640
    scene.render.filepath = str(RAW_RECEIVER)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_RAW_RECEIVER:", RAW_RECEIVER, flush=True)

    # Pass B: Full Rifle Orthographic Profile (matching ue_m16a2.png 800x320 exact left-facing side profile)
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            hide = (ob.name == "StudioFloor") or ("Manny" in ob.name) or ("Arm" in ob.name)
            ob.hide_render = hide
            ob.hide_viewport = hide

    cam_d.ortho_scale = 1.24
    cam_o.location = Vector((+1.80, -0.235, +0.042))
    cam_o.rotation_euler = (Vector((0.0, -0.235, +0.042)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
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

    # 2) 1254x1254 FramedFirearms Legendary Medallion (deep star-obsidian with electric sapphire radial aura!)
    tpl = Image.open(TPL_LEGENDARY).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.35) * 2.0 + np.sin((xx - yy) * 0.12) * 1.4

    plate = np.zeros((H, W, 4), dtype=np.float32)
    plate[..., 0] = np.clip(10.0 + (1.0 - t_rad ** 1.45) * 22.0 + diag, 6, 48)
    plate[..., 1] = np.clip(16.0 + (1.0 - t_rad ** 1.35) * 48.0 + diag, 10, 82)
    plate[..., 2] = np.clip(28.0 + (1.0 - t_rad ** 1.25) * 84.0 + diag, 16, 134)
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
    aura = Image.new("RGBA", fit_m.size, (68, 188, 255, 190))
    aura.putalpha(alpha_ch.point(lambda v: int(v * 0.50)))
    aura = aura.filter(ImageFilter.GaussianBlur(radius=22))
    shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 235))
    shadow.putalpha(alpha_ch.point(lambda v: int(v * 0.80)))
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

    # 3) 800x320 Inventory Catalog Icon
    full_rgba = Image.open(RAW_FULL).convert("RGBA")
    crop_f = tight_crop(full_rgba, pad=8)
    cat_im = Image.new("RGBA", (800, 320), (0, 0, 0, 0))
    sc_f = min(728.0 / crop_f.width, 250.0 / crop_f.height)
    fw, fh = max(1, int(crop_f.width * sc_f)), max(1, int(crop_f.height * sc_f))
    fit_f = crop_f.resize((fw, fh), Image.Resampling.LANCZOS)
    cat_im.paste(fit_f, ((800 - fw) // 2, (320 - fh) // 2), fit_f)
    cat_im.save(ICON_CATALOG / CAT_NAME)
    cat_im.save(REV / CAT_NAME)
    print("SAVED_CATALOG_800x320:", ICON_CATALOG / CAT_NAME)

    # 4) Quick review sheet showing all 3 icons together
    sheet = Image.new("RGB", (1420, 620), (16, 20, 28))
    dr = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
    except Exception:
        font = ImageFont.load_default()
    dr.text((24, 16), "M16A2 星陨仪轨 V4 — Gunsmith Medallion (1254px), Receiver Part (512px) & Catalog Icon (800x320)", fill=(130, 212, 255), font=font)

    med_s = final_med.resize((460, 460), Image.Resampling.LANCZOS)
    sheet.paste(med_s, (24, 72), med_s)
    dr.text((24, 544), "FramedFirearms (1254x1254)", fill=(220, 232, 246), font=font)

    raw_s = raw512.resize((320, 320), Image.Resampling.LANCZOS)
    sheet.paste(raw_s, (510, 72), raw_s)
    dr.text((510, 408), "AttachmentIcon (512x512)", fill=(220, 232, 246), font=font)

    cat_s = cat_im.resize((540, 216), Image.Resampling.LANCZOS)
    sheet.paste(cat_s, (854, 124), cat_s)
    dr.text((854, 360), "Inventory Catalog (800x320)", fill=(220, 232, 246), font=font)

    prev_path = REV / "Icons_Preview.png"
    sheet.save(prev_path)
    print("SAVED_ICONS_PREVIEW:", prev_path)


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose_icons()
    else:
        render_blender()
