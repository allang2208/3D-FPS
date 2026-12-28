"""Step 4b (Game R3): Compose Official ColdSteel Dual-Format Gunsmith Icons
(1024x1024 Transparent + 1254x1254 Riveted ColdSteel Medallion) for BOTH:
  1. Body:  ue_m1911_receiver_m1911_split_bolt
  2. Optic: ue_m1911_optic_m1911_sb2_micro_reflex
Copies PNGs into Content/ColdSteelData/AttachmentIcons20260913/{,FramedFirearms/} and writes QA plate!
"""
import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

GRIP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, str(GRIP_TOOLS))
import step4b_compose_icons as comp

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Game_R3")
RAW_DIR = PROD / "IconsRaw"
OUT_DIR = PROD / "IconsOut"
(OUT_DIR / "FramedFirearms").mkdir(parents=True, exist_ok=True)
CONTENT_ICONS = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\Game_R3")
REV_DIR.mkdir(parents=True, exist_ok=True)

try:
    font_l = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 18)
except Exception:
    font_l = ImageFont.load_default()

med_base, MW, MH = comp.load_medallion_base()

SPECS = [
    ("raw_icon_body.png",  "ue_m1911_receiver_m1911_split_bolt",     0.86, 0.74, "M1911 SPLIT-BOLT BODY"),
    ("raw_icon_optic.png", "ue_m1911_optic_m1911_sb2_micro_reflex",  0.80, 0.68, "SB2 MICRO-REFLEX OPTIC"),
]

qa_tiles = []
for raw_name, stem, raw_fill, med_fill, label in SPECS:
    raw_path = RAW_DIR / raw_name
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
    qa_tiles.append((raw_1024, framed, label, stem))
    print(f"ICON_COMPOSED_OK {stem}")

# Compose 2x2 Icon QA sheet (Transparent vs Framed for Body & Standalone Optic!)
qa = Image.new("RGB", (1080, 1100), (16, 20, 28))
dr = ImageDraw.Draw(qa)
for row, (r_im, f_im, label, stem) in enumerate(qa_tiles):
    y0 = 16 + row * 540
    dr.text((20, y0), f"{label} — 1024px TRANSPARENT", fill=(96, 216, 255), font=font_l)
    dr.text((560, y0), "1254px COLDSTEEL FRAMED", fill=(238, 192, 92), font=font_l)
    bg_sq = Image.new("RGB", (490, 490), (26, 32, 42))
    r490 = r_im.resize((490, 490), Image.Resampling.LANCZOS)
    bg_sq.paste(r490, (0, 0), r490)
    qa.paste(bg_sq, (20, y0 + 34))
    qa.paste(f_im.convert("RGB").resize((490, 490), Image.Resampling.LANCZOS), (560, y0 + 34))

qa.save(REV_DIR / "Icon_M1911_SplitBolt_QA.png")
print("STEP4B_ALL_DUAL_ICONS_OK")
