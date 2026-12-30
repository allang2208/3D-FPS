r"""
FPSGAME // G18 50-Round Stamped Blued-Steel Drum Upgrade (Scheme B Final)
Step 2: Compose 1024x1024 Unframed + Riveted Cold-Steel Medallion Framed Gunsmith Icon
        matching FramedFirearms standard & backing up original icon before updating Content PNG.
"""
import os, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

PROJ      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtProduction\SourceAssets\Weapons\G18Drum50Upgrade_20261230\Production"
BK_DIR    = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtProduction\SourceAssets\Weapons\G18Drum50Upgrade_20261230\Backup_BeforeUpgrade"
REV_ROOT  = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtReviews\Weapons\G18Drum50Upgrade_20261230"
BK_DIR.mkdir(parents=True, exist_ok=True)
REV_ROOT.mkdir(parents=True, exist_ok=True)

ICON_RAW = PROD_ROOT / "IconsRaw" / "ue_g18_magazine_g18_drum_50_raw.png"
ICON_OUT = PROD_ROOT / "IconsOut"
ICON_OUT.mkdir(parents=True, exist_ok=True)

GAME_UNFRAMED_PNG = PROJ / r"Content\ColdSteelData\AttachmentIcons20260913\ue_g18_magazine_g18_drum_50.png"
GAME_FRAMED_PNG   = PROJ / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\ue_g18_magazine_g18_drum_50.png"
BK_OLD_PNG        = BK_DIR / "ue_g18_magazine_g18_drum_50_old.png"


def main():
    assert ICON_RAW.exists(), f"Missing raw Cycles icon: {ICON_RAW}"
    if GAME_FRAMED_PNG.exists() and not BK_OLD_PNG.exists():
        shutil.copy2(GAME_FRAMED_PNG, BK_OLD_PNG)
        print("BACKED_UP_OLD_ICON:", BK_OLD_PNG)

    rgba = Image.open(ICON_RAW).convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a_arr = arr[..., 3]
    mask = a_arr > 25

    # Crisp cold-steel gunsmith icon contrast grading (preserving blued-steel hue & warm brass/copper top round!)
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    if mask.any():
        p1, p995 = np.percentile(lum[mask], [1.0, 99.5])
        l_norm = np.clip((lum - p1) / max(1e-4, p995 - p1), 0.0, 1.0)
        l_out = np.clip(0.06 + (l_norm ** 1.15) * 0.88, 0.0, 1.0)
        scale = np.minimum(l_out / np.maximum(lum, 1e-4), 2.8)
        out_rgb = np.clip(rgb * scale[..., None], 0.0, 1.0)
    else:
        out_rgb = rgb

    styled = Image.fromarray(np.concatenate([np.clip(out_rgb * 255.0, 0, 255), a_arr[..., None]], axis=2).astype(np.uint8), "RGBA")
    ys, xs = np.nonzero(a_arr > 20)
    pad = 8
    crop = styled.crop((
        max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad),
        min(styled.width, int(xs.max()) + pad), min(styled.height, int(ys.max()) + pad),
    ))

    # 1) Clean 1024x1024 Unframed Transparent Icon
    raw_1024 = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    sc_r = min(840.0 / crop.width, 880.0 / crop.height)
    rw, rh = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
    fit_r = crop.resize((rw, rh), Image.Resampling.LANCZOS)
    raw_1024.paste(fit_r, ((1024 - rw) // 2, (1024 - rh) // 2), fit_r)
    raw_1024.save(ICON_OUT / "ue_g18_magazine_g18_drum_50_unframed.png")
    raw_1024.save(GAME_UNFRAMED_PNG)
    print(f"UPDATED_UNFRAMED_ICON (1024x1024): {GAME_UNFRAMED_PNG}")

    # 2) Framed Riveted Steel Medallion using 100% CLEAN outer bezel (reargrip_phantom_reargrip.png has ZERO bezel overlap!)
    clean_bezel_p = PROJ / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\reargrip_phantom_reargrip.png"
    tpl = Image.open(clean_bezel_p if clean_bezel_p.exists() else (BK_OLD_PNG if BK_OLD_PNG.exists() else GAME_FRAMED_PNG)).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    # Clean dark brushed gunmetal backing plate inside medallion ring
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.30) * 2.2 + np.sin((xx - yy) * 0.11) * 1.4
    plate = np.zeros((H, W, 4), dtype=np.float32)
    base_lum = 20.0 + (1.0 - t_rad ** 1.45) * 28.0 + diag
    plate[..., 0] = np.clip(base_lum * 0.96, 10, 56)
    plate[..., 1] = np.clip(base_lum * 1.00, 12, 60)
    plate[..., 2] = np.clip(base_lum * 1.06, 14, 66)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")

    # Fit COMPLETE new blued-steel drum (including full feed tower & exposed top 9mm round!) cleanly inside medallion
    sc_m = min((W * 0.64) / crop.width, (H * 0.72) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    fit_m = crop.resize((mw, mh), Image.Resampling.LANCZOS)
    px = (W - mw) // 2 + int(W * 0.008)
    py = (H - mh) // 2 + int(H * 0.006)

    alpha_m = fit_m.split()[3]
    glow = Image.new("RGBA", fit_m.size, (195, 215, 240, 100))
    glow.putalpha(alpha_m.point(lambda v: int(v * 0.30)))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=22))
    shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 235))
    shadow.putalpha(alpha_m.point(lambda v: int(v * 0.78)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=18))

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.paste(glow,   (px, py), glow)
    layer.paste(shadow, (px + 6, py + 16), shadow)
    layer.paste(fit_m,  (px, py), fit_m)

    final_framed = Image.alpha_composite(med_im, layer)
    out_prod = ICON_OUT / "ue_g18_magazine_g18_drum_50.png"
    final_framed.save(out_prod)
    final_framed.save(GAME_FRAMED_PNG)
    print(f"UPDATED_FRAMED_ICON ({W}x{H}): {GAME_FRAMED_PNG}")

    # 3) Before vs After Icon Comparison Proof Sheet
    old_im = Image.open(BK_OLD_PNG).convert("RGBA")
    S = 520; pad_c = 24
    sheet = Image.new("RGB", (S * 3 + pad_c * 4, S + 84), (16, 20, 28))
    dr = ImageDraw.Draw(sheet)
    try:
        ft = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 20)
    except Exception:
        ft = ImageFont.load_default()
    for i, (im_c, lbl) in enumerate([
        (old_im,       "OLD G18 Drum50 Icon (Replaced)"),
        (raw_1024,     "NEW Scheme B (Transparent 1024)"),
        (final_framed, f"NEW Scheme B (Framed {W}x{H})"),
    ]):
        x = pad_c + i * (S + pad_c); y = 52
        bg = Image.new("RGBA", (S, S), (22, 26, 34, 255))
        fg = im_c.resize((S, S), Image.Resampling.LANCZOS)
        sheet.paste(Image.alpha_composite(bg, fg).convert("RGB"), (x, y))
        dr.text((x + 6, 18), lbl, fill=(230, 240, 255), font=ft)
    comp_p = REV_ROOT / "QA_02_Icon_BeforeAfter.png"
    sheet.save(comp_p)
    print("SAVED_ICON_COMP:", comp_p)

    # 4) Compose 2x2 Baked-4K-PBR QA contact sheet for immediate visual audit!
    qa_dir = PROD_ROOT / "BakedQA"
    imgs = [
        (qa_dir / "qa_baked_rear34.png",   "BAKED 4K PBR - Rear 3/4 (1P Hero: Closed Blued Steel + Twist Latch)"),
        (qa_dir / "qa_baked_front34.png",  "BAKED 4K PBR - Front 3/4 (Pressed Ribs + Dual-Wing Steel Winding Key)"),
        (qa_dir / "qa_baked_top_ammo.png", "BAKED 4K PBR - Top Feed Lips Close-Up (Exposed 9x19mm FMJ, Zero Hollow)"),
        (qa_dir / "qa_baked_side.png",     "BAKED 4K PBR - Side Elevation (Slim 50mm Steel Shell + 4-Bolt Clamp)"),
    ]
    W_c, H_c = 840, 800
    qa_s = Image.new("RGB", (W_c * 2 + 36, H_c * 2 + 96), (12, 16, 24))
    dr2 = ImageDraw.Draw(qa_s)
    for idx, (pth, lbl) in enumerate(imgs):
        if not pth.exists():
            continue
        r, c = divmod(idx, 2)
        x0 = 12 + c * (W_c + 12); y0 = 12 + r * (H_c + 42)
        im_p = Image.open(pth).convert("RGB").resize((W_c, H_c), Image.Resampling.LANCZOS)
        qa_s.paste(im_p, (x0, y0 + 28))
        dr2.text((x0 + 8, y0 + 4), lbl, fill=(100, 210, 255), font=ft)
    qa_sheet_p = REV_ROOT / "QA_01_Baked4K_Blender_Preview.png"
    qa_s.save(qa_sheet_p)
    print("SAVED_BAKED_QA:", qa_sheet_p)


if __name__ == "__main__":
    main()
