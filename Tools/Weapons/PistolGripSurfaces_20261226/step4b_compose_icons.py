r"""Step 4B — Compose 1024x1024 Transparent & 1254x1254 FramedFirearms Gunsmith Icons for ALL 13 Bespoke Pistol Grip Surfaces
(+ 3 shared fallback icons `reargrip_pistol_grip_{granular,diamond,quickdot}`) + Before vs After Icon Comparison Board!
"""
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\Model_R1")
BEFORE_R  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\Before")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PistolGripSurfaces_20261226")
RAW_DIR   = PROD_ROOT / "IconsRaw"
OUT_DIR   = PROD_ROOT / "IconsOut"
(OUT_DIR / "FramedFirearms").mkdir(parents=True, exist_ok=True)
REV_ROOT.mkdir(parents=True, exist_ok=True)

GAME_FRAMED_DIR = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms"

STEMS = [
    ("ue_m1911_reargrip_pistol_grip_granular",          "M1911 · Granular",          "dark_steel"),
    ("ue_m1911_reargrip_pistol_grip_diamond",           "M1911 · Diamond",           "dark_steel"),
    ("ue_m1911_reargrip_pistol_grip_quickdot",          "M1911 · QuickDot",          "dark_steel"),
    ("ue_g18_reargrip_pistol_grip_granular",            "G18 · Granular",            "dark_matte"),
    ("ue_g18_reargrip_pistol_grip_diamond",             "G18 · Diamond",             "dark_matte"),
    ("ue_g18_reargrip_pistol_grip_quickdot",            "G18 · QuickDot",            "dark_matte"),
    ("ue_pit_viper2011_reargrip_pistol_grip_granular",  "Pit Viper · Granular",      "dark_matte"),
    ("ue_pit_viper2011_reargrip_pistol_grip_diamond",   "Pit Viper · Diamond",       "dark_matte"),
    ("ue_pit_viper2011_reargrip_pistol_grip_quickdot",  "Pit Viper · QuickDot",      "dark_matte"),
    ("ue_pit_viper2011_reargrip_pit_viper_vip_scales",  "Pit Viper · VIP Scales",    "dark_bronze"),
    ("ue_rsh12_reargrip_pistol_grip_granular",          "RSH-12 · Granular",         "dark_matte"),
    ("ue_rsh12_reargrip_pistol_grip_diamond",           "RSH-12 · Diamond",          "dark_matte"),
    ("ue_rsh12_reargrip_pistol_grip_quickdot",          "RSH-12 · QuickDot",         "dark_matte"),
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
    base_lum = 22.0 + (1.0 - t_rad ** 1.45) * 30.0 + diag
    plate[..., 0] = np.clip(base_lum * 0.98, 12, 60)
    plate[..., 1] = np.clip(base_lum * 1.00, 13, 62)
    plate[..., 2] = np.clip(base_lum * 1.04, 14, 66)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")
    return med_im, W, H


def grade_grip_icon(rgba_im: Image.Image, style: str) -> Image.Image:
    """Photographic firearms grading: keeps dark charcoal stippling readable with crisp bevel rim & bronze pop!"""
    arr = np.array(rgba_im, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a = arr[..., 3]
    mask = a > 25
    if not mask.any():
        return rgba_im
    if style == "dark_bronze":
        warm = np.clip((rgb[..., 0] - rgb[..., 2] - 0.035) * 8.0, 0.0, 1.0)[..., None]
        dark = np.clip(np.power(np.maximum(rgb, 1e-5), 0.90) * 1.05, 0.0, 1.0)
        brz  = np.clip(np.power(np.maximum(rgb, 1e-5), 0.85) * 1.18, 0.0, 1.0)
        out_rgb = dark * (1.0 - warm) + brz * warm
        sat = 1.18
    else:
        # Lift dark charcoal stipple midtones gently so every 4K diamond/micro-dot/grain reads cleanly at 64px card size!
        out_rgb = np.clip(np.power(np.maximum(rgb, 1e-5), 0.84) * 1.12, 0.0, 1.0)
        sat = 1.08
    gray = (0.299 * out_rgb[..., 0] + 0.587 * out_rgb[..., 1] + 0.114 * out_rgb[..., 2])[..., None]
    out_rgb = np.clip(gray + (out_rgb - gray) * sat, 0.0, 1.0)
    out = np.zeros_like(arr)
    out[..., :3] = out_rgb * 255.0
    out[..., 3] = a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def crop_and_fit(im: Image.Image, target_px: int, fill_ratio: float) -> Image.Image:
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    w, h = im.size
    max_side = int(target_px * fill_ratio)
    sc = min(max_side / max(w, 1), max_side / max(h, 1))
    nw, nh = max(1, int(round(w * sc))), max(1, int(round(h * sc)))
    im_r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (target_px, target_px), (0, 0, 0, 0))
    canvas.paste(im_r, ((target_px - nw) // 2, (target_px - nh) // 2), im_r)
    return canvas


def main():
    med_base, W, H = load_medallion_base()
    composed = {}

    for stem, label, style in STEMS:
        raw_p = RAW_DIR / f"{stem}.png"
        assert raw_p.exists(), f"Missing raw icon: {raw_p}"
        raw = grade_grip_icon(Image.open(raw_p).convert("RGBA"), style)

        # 1) 1024x1024 Transparent Icon
        raw_1024 = crop_and_fit(raw, 1024, 0.80)
        raw_1024.save(OUT_DIR / f"{stem}.png")

        # 2) 1254x1254 FramedFirearms Medallion Icon (with soft contact drop shadow + subtle rim glow)
        fit_med = crop_and_fit(raw, W, 0.60)
        alpha = fit_med.split()[3]
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shadow.paste((0, 0, 0, 185), (10, 14), alpha)
        shadow = shadow.filter(ImageFilter.GaussianBlur(14))
        framed = Image.alpha_composite(med_base, shadow)
        framed = Image.alpha_composite(framed, fit_med)
        framed.save(OUT_DIR / "FramedFirearms" / f"{stem}.png")
        composed[stem] = (label, framed)
        print(f"ICON_COMPOSED -> {stem} (1024 & {W})")

    # Sync shared fallback `reargrip_pistol_grip_{granular,diamond,quickdot}` from Pit Viper 2011 clean panels!
    for pat in ("granular", "diamond", "quickdot"):
        src_stem = f"ue_pit_viper2011_reargrip_pistol_grip_{pat}"
        dst_stem = f"reargrip_pistol_grip_{pat}"
        shutil.copy2(OUT_DIR / f"{src_stem}.png", OUT_DIR / f"{dst_stem}.png")
        shutil.copy2(OUT_DIR / "FramedFirearms" / f"{src_stem}.png", OUT_DIR / "FramedFirearms" / f"{dst_stem}.png")

    # Build clean 4x4 Icon Showcase Sheet (13 bespoke new icons + 3 representative BEFORE icons!)
    cols, rows = 4, 4
    cw = 360
    pad, hdr, top = 16, 28, 56
    BW = cols * cw + (cols + 1) * pad
    BH = top + rows * (cw + hdr + pad) + pad
    board = Image.new("RGB", (BW, BH), (16, 19, 24))
    draw = ImageDraw.Draw(board)
    try:
        ft_t = ImageFont.truetype("arialbd.ttf", 22)
        ft_l = ImageFont.truetype("arialbd.ttf", 14)
    except Exception:
        ft_t = ft_l = ImageFont.load_default()
    draw.text((pad, 16), "PISTOL GRIP SURFACES // 13 BESPOKE 4K PBR GUNSMITH ICONS (AFTER vs BEFORE SAMPLE)", fill=(235, 242, 250), font=ft_t)

    tiles = [(lbl, im) for _, (lbl, im) in composed.items()]
    for b_rel, b_lbl in [
        ("Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m1911_reargrip_pistol_grip_diamond.png", "BEFORE: M1911 Diamond"),
        ("Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_g18_reargrip_pistol_grip_quickdot.png", "BEFORE: G18 QuickDot"),
        ("Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_pit_viper2011_reargrip_pit_viper_vip_scales.png", "BEFORE: PV2011 VIP Scales"),
    ]:
        bp = BEFORE_R / b_rel
        if bp.exists():
            tiles.append((b_lbl, Image.open(bp).convert("RGBA")))

    for idx, (lbl, im) in enumerate(tiles[:16]):
        r, c = divmod(idx, cols)
        x = pad + c * (cw + pad)
        y = top + r * (cw + hdr + pad)
        col_txt = (240, 145, 130) if lbl.startswith("BEFORE") else (180, 232, 200)
        draw.text((x + 4, y + 6), lbl, fill=col_txt, font=ft_l)
        bg = Image.new("RGB", (cw, cw), (20, 24, 30))
        im_r = im.resize((cw, cw), Image.Resampling.LANCZOS)
        bg.paste(im_r, (0, 0), im_r)
        board.paste(bg, (x, y + hdr))

    out_sheet = REV_ROOT / "Sheet_PistolGripSurfaces_Icons_Comparison.png"
    board.save(out_sheet)
    print(f"ICON_SHEET_DONE -> {out_sheet}")


if __name__ == "__main__":
    main()
