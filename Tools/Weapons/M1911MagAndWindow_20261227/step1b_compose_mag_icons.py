"""Compose ColdSteel Dual-Format Gunsmith Icons (1024x1024 Transparent + 1254x1254 Riveted Medallion)
for M1911 Magazines:
  - ue_m1911_magazine_ext_mag                (Upgraded 19.2-deg brushed steel extended mag)
  - ue_m1911_magazine_m1911_polymer_mag      (7-rd translucent polymer mag)
  - ue_m1911_magazine_m1911_polymer_ext_mag  (10-rd extended translucent polymer mag)
"""
import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
import step4b_compose_icons as comp

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227")
RAW_DIR = PROD / "IconsRaw"
OUT_DIR = PROD / "IconsOut"
(OUT_DIR / "FramedFirearms").mkdir(parents=True, exist_ok=True)
CONTENT_ICONS = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")
BAK_ICONS = PROD / "Before" / "Content" / "ColdSteelData" / "AttachmentIcons20260913"
(BAK_ICONS / "FramedFirearms").mkdir(parents=True, exist_ok=True)
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911MagAndWindow_20261227")
REV_DIR.mkdir(parents=True, exist_ok=True)

# Back up existing ext_mag icons before refreshing
for rel in ("ue_m1911_magazine_ext_mag.png", "FramedFirearms/ue_m1911_magazine_ext_mag.png",
            "ue_m1911_magazine_ext_mag.uasset", "FramedFirearms/ue_m1911_magazine_ext_mag.uasset"):
    s = CONTENT_ICONS / rel
    d = BAK_ICONS / rel
    if s.is_file() and not d.is_file():
        shutil.copy2(s, d)

med_base, MW, MH = comp.load_medallion_base()
try:
    font_l = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 18)
except Exception:
    font_l = ImageFont.load_default()

SPECS = [
    ("ue_m1911_magazine_ext_mag",             0.86, 0.74, "M1911 EXTENDED STEEL MAG (19.2 DEG)"),
    ("ue_m1911_magazine_m1911_polymer_mag",   0.86, 0.74, "M1911 POLYMER TRANSLUCENT 7-RD"),
    ("ue_m1911_magazine_m1911_polymer_ext_mag", 0.88, 0.76, "M1911 POLYMER TRANSLUCENT 10-RD EXT"),
]

tiles = []
for stem, raw_fill, med_fill, label in SPECS:
    raw_path = RAW_DIR / f"{stem}.png"
    assert raw_path.is_file(), raw_path
    im = Image.open(raw_path).convert("RGBA")
    raw_1024 = comp.crop_and_fit(im, 1024, raw_fill)
    fit_med = comp.crop_and_fit(im, MW, med_fill)
    alpha = fit_med.split()[3]
    shadow = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 195), (12, 16), alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    framed = Image.alpha_composite(med_base, shadow)
    framed = Image.alpha_composite(framed, fit_med)

    raw_1024.save(OUT_DIR / f"{stem}.png")
    framed.save(OUT_DIR / "FramedFirearms" / f"{stem}.png")
    shutil.copy2(OUT_DIR / f"{stem}.png", CONTENT_ICONS / f"{stem}.png")
    shutil.copy2(OUT_DIR / "FramedFirearms" / f"{stem}.png", CONTENT_ICONS / "FramedFirearms" / f"{stem}.png")
    tiles.append((raw_1024, framed, label))
    print(f"ICON_OK {stem}")

qa = Image.new("RGB", (1080, 1620), (16, 20, 28))
dr = ImageDraw.Draw(qa)
for row, (r_im, f_im, label) in enumerate(tiles):
    y0 = 16 + row * 535
    dr.text((20, y0), f"{label} — 1024 TRANSPARENT", fill=(96, 216, 255), font=font_l)
    dr.text((560, y0), "1254 COLDSTEEL FRAMED", fill=(238, 192, 92), font=font_l)
    bg = Image.new("RGB", (485, 485), (26, 32, 42))
    r485 = r_im.resize((485, 485), Image.Resampling.LANCZOS)
    bg.paste(r485, (0, 0), r485)
    qa.paste(bg, (20, y0 + 32))
    qa.paste(f_im.convert("RGB").resize((485, 485), Image.Resampling.LANCZOS), (560, y0 + 32))

qa.save(REV_DIR / "Icon_M1911_Mags_QA.png")
shutil.copy2(REV_DIR / "Icon_M1911_Mags_QA.png", r"C:\Users\allan\.gemini\antigravity\brain\c76f6280-bac9-4cf6-b1a2-5d0492531fff\Icon_M1911_Mags_QA.png")
print("ICONS_ALL_DONE")
