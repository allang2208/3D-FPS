r"""Step 3B — Compose 1024x1024 Transparent & 1254x1254 Riveted Medallion Gunsmith Icons for ALL 6 Pistol Muzzles,
preserving authentic bronze TiN, brushed stainless, dark PVD, titanium-gray, and matte parkerized steel tones,
plus a side-by-side Before vs After Comparison Proof Board (`Sheet_PistolMuzzles_Icon_Comparison.png`)!
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolExclusiveMuzzles_20261226\Model_R1")
BEFORE_R  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolExclusiveMuzzles_20261226\Before")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PistolExclusiveMuzzles_20261226")
RAW_DIR   = PROD_ROOT / "IconsRaw"
OUT_DIR   = PROD_ROOT / "IconsOut"
(OUT_DIR / "FramedFirearms").mkdir(parents=True, exist_ok=True)
REV_ROOT.mkdir(parents=True, exist_ok=True)

GAME_FRAMED_DIR = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms"

STEMS = [
    ("ue_pit_viper2011_muzzle_pit_viper_si_compensator",  "SI-2011C (Pit Viper)",   "dark_bronze"),
    ("ue_dan_wesson715_muzzle_dw715_muzzle_brake",        "DW-357B (DW715 Brake)",  "stainless"),
    ("ue_dan_wesson715_muzzle_dw715_compact_compensator", "DW-357C (DW715 Comp)",   "stainless"),
    ("ue_dan_wesson715_muzzle_dw715_target_muzzle_weight","DW-357W (DW715 Weight)", "stainless"),
    ("ue_rsh12_muzzle_rsh12_large_caliber_brake",         "RSH-B12 (RSH-12 Brake)", "dark_ti"),
    ("ue_rsh12_muzzle_rsh12_heavy_suppressor",            "RSH-S12 (RSH-12 Supp)",  "dark_ti"),
]


def load_medallion_base():
    tpl = Image.open(GAME_FRAMED_DIR / "muzzle_brake.png").convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.32) * 2.0 + np.sin((xx - yy) * 0.10) * 1.2
    plate = np.zeros((H, W, 4), dtype=np.float32)
    base_lum = 22.0 + (1.0 - t_rad ** 1.45) * 28.0 + diag
    plate[..., 0] = np.clip(base_lum * 0.98, 12, 58)
    plate[..., 1] = np.clip(base_lum * 1.00, 13, 60)
    plate[..., 2] = np.clip(base_lum * 1.03, 14, 64)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")
    return med_im, inside_mask, inner_r, W, H


def grade_icon(rgba_im: Image.Image, style: str) -> Image.Image:
    """Photographic firearms grading WITHOUT blowing out dark DLC / parkerized steel to silver!"""
    arr = np.array(rgba_im, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a = arr[..., 3]
    mask = a > 25
    if not mask.any():
        return rgba_im
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    if style == "stainless":
        # Keep brushed stainless crisp (not blown white!) while preserving dark blued-PVD & tungsten contrast!
        out_rgb = np.clip(np.power(np.maximum(rgb, 1e-5), 1.32) * 0.86, 0.0, 1.0)
        # Slightly deepen cool blue-gray tungsten belly / PVD shadows
        cool_dark = np.clip((0.55 - lum) / 0.35, 0.0, 1.0)[..., None]
        out_rgb = out_rgb * (1.0 - cool_dark * 0.24)
        sat_boost = 1.15
    elif style == "dark_bronze":
        # Rich deep matte charcoal DLC body + bright glowing satin copper-bronze crown + crisp laser text!
        warm = np.clip((rgb[..., 0] - rgb[..., 2] - 0.04) * 7.5, 0.0, 1.0)[..., None]
        dark_body = np.clip(np.power(np.maximum(rgb, 1e-5), 1.68) * 0.62, 0.0, 1.0)
        bronze_hi = np.clip(np.power(np.maximum(rgb, 1e-5), 1.05) * 1.02, 0.0, 1.0)
        out_rgb = dark_body * (1.0 - warm) + bronze_hi * warm
        sat_boost = 1.16
    else:
        # Brutalist dark matte Russian parkerized steel body + readable medium-gray titanium QD collar + crisp stencil!
        out_rgb = np.clip(np.power(np.maximum(rgb, 1e-5), 1.62) * 0.64, 0.0, 1.0)
        sat_boost = 1.08

    l_post = 0.299 * out_rgb[..., 0] + 0.587 * out_rgb[..., 1] + 0.114 * out_rgb[..., 2]
    out_rgb = np.clip(l_post[..., None] + (out_rgb - l_post[..., None]) * sat_boost, 0.0, 1.0)
    out_rgba = np.concatenate([out_rgb * 255.0, a[..., None]], axis=2).astype(np.uint8)
    return Image.fromarray(out_rgba, "RGBA")


def main():
    med_im, inside_mask, inner_r, W, H = load_medallion_base()
    rows = []

    for stem, title, style in STEMS:
        raw_p = RAW_DIR / f"{stem}_raw.png"
        assert raw_p.exists(), f"Missing raw Cycles icon: {raw_p}"
        styled = grade_icon(Image.open(raw_p).convert("RGBA"), style)
        a_arr = np.array(styled)[..., 3]
        ys, xs = np.nonzero(a_arr > 20)
        pad = 10
        crop = styled.crop((
            max(0, int(xs.min()) - pad),
            max(0, int(ys.min()) - pad),
            min(styled.width,  int(xs.max()) + pad),
            min(styled.height, int(ys.max()) + pad),
        ))

        # 1) Unframed 1024x1024 transparent RGBA icon
        raw_1024 = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        sc_r = min(870.0 / crop.width, 840.0 / crop.height)
        rw, rh = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
        fit_raw = crop.resize((rw, rh), Image.Resampling.LANCZOS)
        raw_1024.paste(fit_raw, ((1024 - rw) // 2, (1024 - rh) // 2), fit_raw)
        out_unframed = OUT_DIR / f"{stem}.png"
        raw_1024.save(out_unframed)

        # 2) Framed 1254x1254 riveted steel medallion
        sc_m = min((inner_r * 1.72) / crop.width, (inner_r * 1.62) / crop.height)
        mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
        fit_m = crop.resize((mw, mh), Image.Resampling.LANCZOS)

        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        px = (W - mw) // 2
        py = (H - mh) // 2

        alpha_m = fit_m.split()[3]
        glow = Image.new("RGBA", fit_m.size, (220, 228, 240, 100))
        glow.putalpha(alpha_m.point(lambda v: int(v * 0.26)))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=22))
        shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 230))
        shadow.putalpha(alpha_m.point(lambda v: int(v * 0.75)))
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))

        layer.paste(glow, (px, py), glow)
        layer.paste(shadow, (px, py + 14), shadow)
        layer.paste(fit_m, (px, py), fit_m)

        la = np.array(layer, dtype=np.float32)
        la[..., 3] *= inside_mask[..., 0]
        layer_clipped = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")
        final_framed = Image.alpha_composite(med_im, layer_clipped)
        out_framed = OUT_DIR / "FramedFirearms" / f"{stem}.png"
        final_framed.save(out_framed)
        print(f"ICON_COMPOSED {stem}")

        old_f = BEFORE_R / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms" / f"{stem}.png"
        if not old_f.exists():
            old_f = GAME_FRAMED_DIR / f"{stem}.png"
        rows.append((title, Image.open(old_f).convert("RGBA"), raw_1024, final_framed))

    # Compose 6x3 Before vs New Unframed vs New Framed Comparison Proof Sheet
    S = 360; pad_c = 16; hdr = 34
    sheet = Image.new("RGB", (S * 3 + pad_c * 4, (S + hdr) * 6 + pad_c * 7), (20, 24, 30))
    dr = ImageDraw.Draw(sheet)
    try:
        ft = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 19)
    except Exception:
        ft = ImageFont.load_default()
    sub_lbl = ["OLD FRAMED ICON", "NEW 1024 TRANSPARENT", "NEW 1254 FRAMED"]
    for ri, (title, im_old, im_raw, im_new) in enumerate(rows):
        y0 = pad_c + ri * (S + hdr + pad_c)
        dr.text((pad_c, y0 + 5), title, fill=(235, 240, 248), font=ft)
        for ci, im in enumerate((im_old, im_raw, im_new)):
            x0 = pad_c + ci * (S + pad_c)
            bg = Image.new("RGBA", (S, S), (28, 32, 40, 255))
            fg = im.resize((S, S), Image.Resampling.LANCZOS)
            sheet.paste(Image.alpha_composite(bg, fg).convert("RGB"), (x0, y0 + hdr))
            if ri == 0:
                dr.text((x0 + 165, y0 + 5), sub_lbl[ci], fill=(165, 198, 232), font=ft)
    comp_out = REV_ROOT / "Sheet_PistolMuzzles_Icon_Comparison.png"
    sheet.save(comp_out)
    print(f"ICON_COMPARISON_DONE -> {comp_out}", flush=True)


if __name__ == "__main__":
    main()
