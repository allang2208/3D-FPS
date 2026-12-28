r"""FPSGAME | ShotgunMuzzles_20261226 — Step 3b: Compose 1024x1024 Transparent & 1254x1254 Riveted Medallion Icons
Clones the exact ColdSteel riveted steel medallion frame from `FramedFirearms/muzzle_titanium_brake.png`,
preserves full TiN-gold, burnt-Ti heat-blue/bronze & crimson TDC chroma, and builds a 4-row Before/After QA sheet!
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Model_R2")
BK_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Backup_BeforeUpgrade_20261226\IconsFramed")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\ShotgunMuzzles_20261226\Model_R2")
REV_ROOT.mkdir(parents=True, exist_ok=True)

ICON_RAW  = PROD_ROOT / "IconsRaw"
ICON_OUT  = PROD_ROOT / "IconsOut"
(ICON_OUT / "FramedFirearms").mkdir(parents=True, exist_ok=True)
GAME_FRAMED_DIR = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms"

SPECS = [
    ("muzzle_shotgun_choke",               "CK-12F | 收束器",     1.68, 1.56),
    ("muzzle_shotgun_birdcage_flash_hider", "BC-12V | 鸟笼消焰器", 1.60, 1.56),
    ("muzzle_shotgun_suppressor",          "SV-12X | 散弹枪消音器", 1.72, 1.54),
    ("muzzle_shotgun_duckbill",            "DB-12W | 鸭舌收束器", 1.66, 1.58),
]


def load_font(sz):
    for p in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/arialbd.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_medallion_base():
    tpl = Image.open(GAME_FRAMED_DIR / "muzzle_titanium_brake.png").convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.32) * 2.0 + np.sin((xx - yy) * 0.10) * 1.2
    plate = np.zeros((H, W, 4), dtype=np.float32)
    base_lum = 22.0 + (1.0 - t_rad ** 1.45) * 26.0 + diag
    plate[..., 0] = np.clip(base_lum * 0.98, 12, 56)
    plate[..., 1] = np.clip(base_lum * 1.00, 13, 58)
    plate[..., 2] = np.clip(base_lum * 1.03, 14, 62)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    return Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA"), inside_mask, inner_r, W, H


def style_hero_rgba(raw_path: Path):
    rgba = Image.open(raw_path).convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a_arr = arr[..., 3]
    mask = a_arr > 25

    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    if mask.any():
        p1, p995 = np.percentile(lum[mask], [1.0, 99.5])
        l_norm = np.clip((lum - p1) / max(1e-4, p995 - p1), 0.0, 1.0)
        # Punchy metallic steel contrast while preserving TiN gold, burnt-Ti heat blue/bronze & crimson TDC chroma!
        l_out = np.clip(0.06 + (l_norm ** 1.16) * 0.88, 0.0, 1.0)
        scale = np.minimum(l_out / np.maximum(lum, 1e-4), 2.35)
        chroma = np.max(rgb, axis=2) - np.min(rgb, axis=2)
        color_mask = np.clip((chroma - 0.035) * 7.0, 0.0, 1.0)[..., None]
        neutral_rgb = np.stack([l_out * 0.98, l_out * 1.00, l_out * 1.03], axis=2)
        color_rgb   = np.clip(rgb * (scale * 1.12)[..., None], 0.0, 1.0)
        out_rgb = neutral_rgb * (1.0 - color_mask) + color_rgb * color_mask
    else:
        out_rgb = rgb

    out_rgba = np.concatenate([np.clip(out_rgb * 255.0, 0, 255), a_arr[..., None]], axis=2).astype(np.uint8)
    styled = Image.fromarray(out_rgba, "RGBA")
    ys, xs = np.nonzero(a_arr > 20)
    pad = 8
    return styled.crop((
        max(0, int(xs.min()) - pad),
        max(0, int(ys.min()) - pad),
        min(styled.width,  int(xs.max()) + pad),
        min(styled.height, int(ys.max()) + pad),
    ))


def main():
    med_im, inside_mask, inner_r, W, H = build_medallion_base()
    ref_brake = Image.open(GAME_FRAMED_DIR / "muzzle_titanium_brake.png").convert("RGBA")

    rows = []
    for stem, label, fit_w_mul, fit_h_mul in SPECS:
        raw_p = ICON_RAW / f"{stem}_raw.png"
        assert raw_p.exists(), f"Missing Cycles icon raw: {raw_p}"
        crop = style_hero_rgba(raw_p)

        # 1) Unframed 1024x1024 transparent RGBA archive icon
        raw_1024 = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        sc_r = min(870.0 / crop.width, 840.0 / crop.height)
        rw, rh = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
        fit_raw = crop.resize((rw, rh), Image.Resampling.LANCZOS)
        raw_1024.paste(fit_raw, ((1024 - rw) // 2, (1024 - rh) // 2), fit_raw)
        out_unframed = ICON_OUT / f"{stem}.png"
        raw_1024.save(out_unframed)

        # 2) Framed 1254x1254 riveted steel medallion icon (matching muzzle_titanium_brake.png 1:1!)
        sc_m = min((inner_r * fit_w_mul) / crop.width, (inner_r * fit_h_mul) / crop.height)
        mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
        fit_m = crop.resize((mw, mh), Image.Resampling.LANCZOS)

        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        px = (W - mw) // 2
        py = (H - mh) // 2
        alpha_m = fit_m.split()[3]
        glow = Image.new("RGBA", fit_m.size, (224, 230, 240, 100))
        glow.putalpha(alpha_m.point(lambda v: int(v * 0.26)))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=22))
        shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 228))
        shadow.putalpha(alpha_m.point(lambda v: int(v * 0.72)))
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))

        layer.paste(glow, (px, py), glow)
        layer.paste(shadow, (px, py + 14), shadow)
        layer.paste(fit_m, (px, py), fit_m)

        la = np.array(layer, dtype=np.float32)
        la[..., 3] *= inside_mask[..., 0]
        final_framed = Image.alpha_composite(med_im, Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA"))
        out_framed = ICON_OUT / "FramedFirearms" / f"{stem}.png"
        final_framed.save(out_framed)
        print(f"WROTE_ICON [{stem}]: unframed={out_unframed.name} framed={out_framed.name}", flush=True)

        old_p = BK_ROOT / f"{stem}.png"
        if not old_p.exists():
            old_p = GAME_FRAMED_DIR / f"{stem}.png"
        old_im = Image.open(old_p).convert("RGBA")
        rows.append((label, old_im, ref_brake, raw_1024, final_framed))

    # Compose 4-row x 4-col Before/After Comparison Proof Sheet on F: ArtReviews
    S, pad, hdr = 420, 22, 84
    sheet = Image.new("RGB", (S * 4 + pad * 5, hdr + (S + 44 + pad) * len(rows) + pad), (18, 22, 28))
    dr = ImageDraw.Draw(sheet)
    ft_h = load_font(30)
    ft_l = load_font(20)
    dr.text((pad, 22), "FPSGAME | ShotgunMuzzles_20261226 — Dual-Form ColdSteel Icons Before / After Comparison", fill=(238, 232, 218), font=ft_h)

    col_titles = ["OLD (Replacing)", "REF Titanium Brake", "NEW Transparent 1024", "NEW Medallion 1254"]
    y = hdr
    for label, im_old, im_ref, im_raw, im_frm in rows:
        for ci, (im, ct) in enumerate(zip((im_old, im_ref, im_raw, im_frm), col_titles)):
            x = pad + ci * (S + pad)
            dr.text((x + 4, y + 4), f"{label} — {ct}" if ci == 0 else ct, fill=(214, 222, 232), font=ft_l)
            bg = Image.new("RGBA", (S, S), (28, 32, 40, 255))
            fg = im.resize((S, S), Image.Resampling.LANCZOS)
            sheet.paste(Image.alpha_composite(bg, fg).convert("RGB"), (x, y + 34))
        y += S + 44 + pad

    comp_out = REV_ROOT / "Sheet_ShotgunMuzzles_Icons_BeforeAfter.png"
    sheet.save(comp_out)
    print(f"WROTE_ICON_COMP_SHEET: {comp_out}", flush=True)


if __name__ == "__main__":
    main()
