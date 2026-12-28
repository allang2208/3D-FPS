r"""Step 3b — Compose 1024x1024 Transparent & 1254x1254 ColdSteel Riveted Medallion Icons
+ Before/After Comparison Sheet + 4K PBR Cycles Showcase Proof Sheet for `KRS-338H` (`muzzle_sniper_heavy_suppressor`).

Clones the exact ColdSteel riveted steel medallion frame from `FramedFirearms/muzzle_titanium_brake.png`,
preserves full obsidian-DLC / titanium-gray / burnt-bronze-violet Inconel heat core chroma & crisp laser lettering,
and uses a subtle +14 deg diagonal hero tilt inside the circular medallion so the full 323.5 mm sniper suppressor
reads bold, unmistakable, and razor-sharp even at 96px thumbnail scale!
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT       = Path(r"D:\FPS3D\FPSGAME")
WORK_DIR   = ROOT / r"Work\SniperHeavySuppressor_20261227"
PROD_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227")
MODEL_DIR  = PROD_ROOT / "Model_R1"
BEFORE_DIR = PROD_ROOT / "Before"
REV_ROOT   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SniperHeavySuppressor_20261227")
ICON_RAW   = MODEL_DIR / "IconsRaw"
ICON_OUT   = MODEL_DIR / "IconsOut"
(ICON_OUT / "FramedFirearms").mkdir(parents=True, exist_ok=True)
REV_ROOT.mkdir(parents=True, exist_ok=True)

GAME_FRAMED_DIR = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms"
STEM = "muzzle_sniper_heavy_suppressor"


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
    # Preserve deep matte obsidian-black DLC body + bright titanium QD collar + vivid burnt Inconel core (never wash out to silver!)
    if mask.any():
        warm = np.clip((rgb[..., 0] - rgb[..., 2] - 0.035) * 7.5, 0.0, 1.0)[..., None]
        cool_v = np.clip((rgb[..., 2] - rgb[..., 0] - 0.030) * 6.5, 0.0, 1.0)[..., None]
        chroma_hi = np.clip(warm + cool_v, 0.0, 1.0)
        dark_body = np.clip(np.power(np.maximum(rgb, 1e-5), 1.38) * 0.84, 0.0, 1.0)
        heat_hi   = np.clip(np.power(np.maximum(rgb, 1e-5), 1.05) * 1.04, 0.0, 1.0)
        out_rgb = dark_body * (1.0 - chroma_hi) + heat_hi * chroma_hi
        l_post = 0.299 * out_rgb[..., 0] + 0.587 * out_rgb[..., 1] + 0.114 * out_rgb[..., 2]
        out_rgb = np.clip(l_post[..., None] + (out_rgb - l_post[..., None]) * 1.14, 0.0, 1.0)
    else:
        out_rgb = rgb

    out_rgba = np.concatenate([np.clip(out_rgb * 255.0, 0, 255), a_arr[..., None]], axis=2).astype(np.uint8)
    styled = Image.fromarray(out_rgba, "RGBA")
    # Apply subtle +14 deg diagonal hero tilt (muzzle top-left -> QD collar bottom-right)
    # so the long 6:1 sniper suppressor maximizes silhouette fill inside the circular ColdSteel medallion!
    tilted = styled.rotate(-14.0, resample=Image.Resampling.BICUBIC, expand=True)
    ta = np.array(tilted)[..., 3]
    ys, xs = np.nonzero(ta > 20)
    pad = 8
    return tilted.crop((
        max(0, int(xs.min()) - pad),
        max(0, int(ys.min()) - pad),
        min(tilted.width,  int(xs.max()) + pad),
        min(tilted.height, int(ys.max()) + pad),
    ))


def main():
    med_im, inside_mask, inner_r, W, H = build_medallion_base()
    raw_p = ICON_RAW / f"{STEM}_raw.png"
    assert raw_p.exists(), f"Missing Cycles icon raw: {raw_p}"
    crop = style_hero_rgba(raw_p)

    # 1) Unframed 1024x1024 transparent RGBA icon
    raw_1024 = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    sc_r = min(890.0 / crop.width, 860.0 / crop.height)
    rw, rh = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
    fit_raw = crop.resize((rw, rh), Image.Resampling.LANCZOS)
    raw_1024.paste(fit_raw, ((1024 - rw) // 2, (1024 - rh) // 2), fit_raw)
    out_unframed = ICON_OUT / f"{STEM}.png"
    raw_1024.save(out_unframed)

    # 2) Framed 1254x1254 riveted steel medallion icon
    sc_m = min((inner_r * 1.84) / crop.width, (inner_r * 1.72) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    fit_m = crop.resize((mw, mh), Image.Resampling.LANCZOS)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - mw) // 2
    py = (H - mh) // 2
    alpha_m = fit_m.split()[3]
    glow = Image.new("RGBA", fit_m.size, (224, 232, 244, 108))
    glow.putalpha(alpha_m.point(lambda v: int(v * 0.28)))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=22))
    shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 230))
    shadow.putalpha(alpha_m.point(lambda v: int(v * 0.74)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))

    layer.paste(glow, (px, py), glow)
    layer.paste(shadow, (px, py + 14), shadow)
    layer.paste(fit_m, (px, py), fit_m)

    la = np.array(layer, dtype=np.float32)
    la[..., 3] *= inside_mask[..., 0]
    final_framed = Image.alpha_composite(med_im, Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA"))
    out_framed = ICON_OUT / "FramedFirearms" / f"{STEM}.png"
    final_framed.save(out_framed)
    print(f"WROTE_ICONS: unframed={out_unframed} framed={out_framed}", flush=True)

    # 3) Before / After + Family Reference Icon Comparison Sheet
    old_p = BEFORE_DIR / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms" / f"{STEM}.png"
    if not old_p.exists():
        old_p = GAME_FRAMED_DIR / f"{STEM}.png"
    old_im = Image.open(old_p).convert("RGBA")
    ref_sg = Image.open(GAME_FRAMED_DIR / "muzzle_shotgun_suppressor.png").convert("RGBA")
    ref_zm = Image.open(GAME_FRAMED_DIR / "muzzle_sniper_zhiming.png").convert("RGBA")

    S, pad, hdr = 420, 22, 82
    sheet = Image.new("RGB", (S * 4 + pad * 5, hdr + S + 46 + pad), (18, 22, 28))
    dr = ImageDraw.Draw(sheet)
    ft_h = load_font(28)
    ft_l = load_font(20)
    dr.text((pad, 20), "FPSGAME | 大口径狙击消音器 (KRS-338H) — Dual-Form ColdSteel Icon Before / After", fill=(238, 232, 218), font=ft_h)
    cols = [
        ("OLD (Replacing)", old_im),
        ("REF Sibling (SV-12X / ZM-762S)", ref_zm),
        ("NEW Transparent 1024", raw_1024),
        ("NEW ColdSteel Medallion 1254", final_framed),
    ]
    for ci, (ct, im) in enumerate(cols):
        x = pad + ci * (S + pad)
        dr.text((x + 4, hdr + 4), ct, fill=(214, 222, 232), font=ft_l)
        bg = Image.new("RGBA", (S, S), (28, 32, 40, 255))
        fg = im.resize((S, S), Image.Resampling.LANCZOS)
        sheet.paste(Image.alpha_composite(bg, fg).convert("RGB"), (x, hdr + 36))
    comp_out = REV_ROOT / "Sheet_SHS338_Icon_BeforeAfter.png"
    sheet.save(comp_out)
    print(f"WROTE_ICON_COMP -> {comp_out}", flush=True)

    # 4) Stitch 4-Panel Cycles 4K PBR Showcase Sheet
    pbr_imgs = [Image.open(WORK_DIR / n).convert("RGB") for n in (
        "_pbr_v1_port.png", "_pbr_v2_star.png", "_pbr_v3_qd_blast.png", "_pbr_v4_crown.png"
    )]
    pw, ph = pbr_imgs[0].size
    board = Image.new("RGB", (pw * 2 + 60, ph * 2 + 150), (16, 20, 26))
    dr2 = ImageDraw.Draw(board)
    dr2.text((22, 16), "FPSGAME | KRS-338H (大口径狙击消音器) — Cycles 4K Embree PBR Showcase (1 Material Slot / 17.9k Tris)", fill=(238, 232, 218), font=load_font(26))
    pbr_titles = [
        "1. Port Hero 3/4 (KRS-338H | 7.62·.338 | HOT Bay Laser Markings)",
        "2. Starboard Hero 3/4 (Bilateral Laser Pads + Full-Length Flutes)",
        "3. Macro: Titanium QD Ratchet + Latch + Heat-Tempered Inconel Blast Core",
        "4. Macro: Tapered Ballistic Crown + 6 Bleed Ports + Deep Baffled Bore",
    ]
    for idx, (im, t) in enumerate(zip(pbr_imgs, pbr_titles)):
        r, c = divmod(idx, 2)
        x = 20 + c * (pw + 20)
        y = 66 + r * (ph + 42)
        dr2.text((x + 4, y), t, fill=(214, 222, 232), font=load_font(19))
        board.paste(im, (x, y + 30))
    show_out = REV_ROOT / "SHS338_Cycles_4K_PBR_Showcase.png"
    board.save(show_out)
    print(f"WROTE_PBR_SHOWCASE -> {show_out}", flush=True)


if __name__ == "__main__":
    main()
