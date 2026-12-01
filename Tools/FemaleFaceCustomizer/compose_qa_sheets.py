"""Compose FemaleFaceCustomizer20261130 visual QA contact sheets and 256x304 UI preset portrait PNGs."""

from __future__ import annotations

import pathlib
from PIL import Image, ImageDraw, ImageFont

FRAMES_DIR = pathlib.Path("F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130/frames_v2")
REVIEW_DIR = pathlib.Path("F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130")
UI_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130/UI_Presets")
UI_DIR.mkdir(parents=True, exist_ok=True)

EYES = [
    ("e0_dark_brown.png",   "0 深黑棕 (Dark Brown)",   (48, 34, 26)),
    ("e1_warm_amber.png",   "1 暖琥珀 (Warm Amber)",   (156, 98, 42)),
    ("e2_light_hazel.png",  "2 浅榛棕 (Light Hazel)",  (122, 102, 68)),
    ("e3_cool_blue.png",    "3 冷灰蓝 (Cool Blue)",    (102, 134, 158)),
    ("e4_deep_blue.png",    "4 深海蓝 (Deep Blue)",    (48, 96, 168)),
    ("e5_forest_green.png", "5 森林绿 (Forest Green)", (68, 128, 92)),
    ("e6_ice_silver.png",   "6 冰银灰 (Ice Silver)",   (168, 180, 192)),
    ("e7_dark_gold.png",    "7 暗金瞳 (Dark Gold)",    (204, 158, 66)),
]

PRESETS = [
    ("p01_kaitlin_default.png", "T_FFC_Preset_01.png", "01 Kaitlin Default (long_straight)"),
    ("p02_sweet_firstlove.png", "T_FFC_Preset_02.png", "02 Sweet FirstLove (long_bangs / flat_thin)"),
    ("p03_cool_queen.png", "T_FFC_Preset_03.png", "03 Cool Queen (bob_straight / slight_arch)"),
    ("p04_silver_valkyrie.png", "T_FFC_Preset_04.png", "04 Silver Valkyrie (updo_braids / silver)"),
    ("p05_french_elegance.png", "T_FFC_Preset_05.png", "05 French Elegance (bob_curly / green eye)"),
    ("p06_tactical_agent.png", "T_FFC_Preset_06.png", "06 Tactical Agent (low_ponytail / wine red)"),
]

STRESS = [
    ("s01_legacy01_brow_lash_34.png", "S01 Base + Legacy01 bob_bangs/brow/lash (3/4)"),
    ("s02_legacy01_brow_lash_side.png", "S02 Base + Legacy01 bob_bangs/brow/lash (75deg)"),
    ("s03_extreme_vface_legacy02_34.png", "S03 Extreme V-Face + Legacy02 brow/lash (3/4)"),
    ("s04_extreme_vface_legacy02_side.png", "S04 Extreme V-Face + Legacy02 brow/lash (75deg)"),
    ("s05_extreme_wide_pixie_34.png", "S05 Extreme Wide + Legacy01 pixie/brow (3/4)"),
    ("s06_extreme_wide_pixie_side.png", "S06 Extreme Wide + Legacy01 pixie/brow (75deg)"),
]


def load_font(size: int = 20):
    for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeui.ttf"):
        if pathlib.Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def build_sheet(items, out_path: pathlib.Path, title: str):
    tw, th = 480, 570
    pad, hdr, cap = 16, 48, 34
    cols, rows = 3, 2
    W = pad + cols * (tw + pad)
    H = hdr + pad + rows * (th + cap + pad)
    canvas = Image.new("RGB", (W, H), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    f_hdr = load_font(22)
    f_cap = load_font(15)
    draw.text((pad, 12), title, fill=(228, 206, 152), font=f_hdr)

    for idx, (fname, label) in enumerate(items):
        p = FRAMES_DIR / fname
        if not p.exists():
            raise FileNotFoundError(f"Missing rendered frame: {p}")
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = idx // cols, idx % cols
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + cap + pad)
        canvas.paste(im, (x, y))
        draw.rectangle([x, y + th, x + tw, y + th + cap], fill=(24, 28, 38))
        draw.text((x + 8, y + th + 7), label, fill=(230, 234, 242), font=f_cap)

    canvas.save(out_path, optimize=True)
    print(f"Saved sheet: {out_path} ({W}x{H})")


def build_eye_sheet(out_path: pathlib.Path):
    tw, th = 460, 380
    pad, hdr, cap = 14, 48, 34
    cols, rows = 4, 2
    W = pad + cols * (tw + pad)
    H = hdr + pad + rows * (th + cap + pad)
    canvas = Image.new("RGB", (W, H), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    f_hdr = load_font(22)
    f_cap = load_font(15)
    draw.text((pad, 12), "FemaleFaceCustomizer20261130 — Final 8 Calibrated Female Eye Colors (vs UI Swatch)", fill=(228, 206, 152), font=f_hdr)
    for idx, (fname, label, sw) in enumerate(EYES):
        p = FRAMES_DIR / fname
        im = Image.open(p).convert("RGB")
        # Center-crop around eyes band (preserve aspect ratio)
        iw, ih = im.size
        crop_h = int(ih * 0.68)
        top = (ih - crop_h) // 2
        im = im.crop((0, top, iw, top + crop_h)).resize((tw, th), Image.Resampling.LANCZOS)
        r, c = idx // cols, idx % cols
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + cap + pad)
        canvas.paste(im, (x, y))
        draw.rectangle([x, y + th, x + tw, y + th + cap], fill=(24, 28, 38))
        draw.ellipse([x + 8, y + th + 6, x + 30, y + th + 28], fill=sw, outline=(230, 220, 190), width=2)
        draw.text((x + 38, y + th + 8), label, fill=(230, 234, 242), font=f_cap)
    canvas.save(out_path, optimize=True)
    print(f"Saved eye sheet: {out_path} ({W}x{H})")


def main():
    build_sheet([(a, c) for a, _, c in PRESETS], REVIEW_DIR / "qa_presets_v2.png", "FemaleFaceCustomizer20261130 — 6 Curated Presets v2 (Calibrated Eyes + Hair + Brows)")
    stress_v2 = list(STRESS)
    if (FRAMES_DIR / "s07_updobuns_brown_34.png").exists():
        stress_v2[0] = ("s07_updobuns_brown_34.png", "S07 updo_buns Root Density Boost + Dark Brown (3/4)")
    build_sheet(stress_v2, REVIEW_DIR / "qa_morph_tracking_v2.png", "FemaleFaceCustomizer20261130 — v2 Polish & Softened Sculpt Stress QA")
    if (FRAMES_DIR / "e0_dark_brown.png").exists():
        build_eye_sheet(REVIEW_DIR / "qa_eye_colors_v2.png")

    for src_name, dst_name, _ in PRESETS:
        im = Image.open(FRAMES_DIR / src_name).convert("RGBA").resize((256, 304), Image.Resampling.LANCZOS)
        out = UI_DIR / dst_name
        im.save(out, optimize=True)
        print(f"Exported UI portrait: {out} (256x304)")


if __name__ == "__main__":
    main()
