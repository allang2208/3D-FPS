"""Step 9a2 (M1911DeadeyeGrip_20261228 — System Python + Pillow):
Compose official ColdSteel dual-format Gunsmith/Inventory icons
(1024x1024 Transparent + 1254x1254 Riveted ColdSteel FramedFirearms Medallion) for:
  ue_m1911_reargrip_m1911_deadeye_grip ("死眼防滑纹")
"""
import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

GRIP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, str(GRIP_TOOLS))
import step4b_compose_icons as comp

OUT_PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeGrip_20261228")
RAW_DIR = OUT_PROD / "IconsRaw"
OUT_DIR = OUT_PROD / "IconsOut"
(OUT_DIR / "FramedFirearms").mkdir(parents=True, exist_ok=True)
CONTENT_ICONS = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeGrip_20261228")
ART_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\c76f6280-bac9-4cf6-b1a2-5d0492531fff")
REV_DIR.mkdir(parents=True, exist_ok=True)

stem = "ue_m1911_reargrip_m1911_deadeye_grip"
raw_path = RAW_DIR / f"{stem}.png"
assert raw_path.is_file(), f"Missing raw icon: {raw_path}"

med_base, MW, MH = comp.load_medallion_base()
im = Image.open(raw_path).convert("RGBA")
raw_1024 = comp.crop_and_fit(im, 1024, 0.84)

fit_med = comp.crop_and_fit(im, MW, 0.72)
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

# Side-by-side Icon QA sheet
try:
    font_l = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
except Exception:
    font_l = ImageFont.load_default()

qa = Image.new("RGB", (1080, 560), (16, 20, 28))
dr = ImageDraw.Draw(qa)
dr.text((20, 16), "死眼防滑纹 (m1911_deadeye_grip) — 1024px 透明图", fill=(246, 214, 130), font=font_l)
dr.text((560, 16), "1254px 枪匠铆钉徽章图 (FramedFirearms)", fill=(246, 214, 130), font=font_l)
bg_sq = Image.new("RGB", (490, 490), (26, 32, 42))
r490 = raw_1024.resize((490, 490), Image.Resampling.LANCZOS)
bg_sq.paste(r490, (0, 0), r490)
qa.paste(bg_sq, (20, 52))
qa.paste(framed.convert("RGB").resize((490, 490), Image.Resampling.LANCZOS), (560, 52))
qa.save(REV_DIR / "Icon_M1911_DeadeyeGrip_QA.png")
qa.save(ART_DIR / "Icon_M1911_DeadeyeGrip_QA.png")
print("STEP9A2_ICON_COMPOSED_OK", flush=True)
