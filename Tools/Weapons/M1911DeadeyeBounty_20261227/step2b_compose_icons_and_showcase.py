"""Step 2b (R2): Compose Cycles 4K PBR 2x3 Showcase Board + Official ColdSteel Dual-Format Gunsmith Icons
(1024x1024 Transparent + 1254x1254 Riveted ColdSteel Medallion) for M1911 Deadeye Bounty.
"""
import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

GRIP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, str(GRIP_TOOLS))
import step4b_compose_icons as comp

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
REV = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeBounty_20261227\Model_R3")
ICONS_OUT = PROD / "Model_R3" / "IconsOut"
(ICONS_OUT / "FramedFirearms").mkdir(parents=True, exist_ok=True)
CONTENT_ICONS = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")
CONCEPT = PROD / "Ornament" / "concept_final_ivory.jpg"

try:
    font_h = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 28)
    font_l = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
except Exception:
    font_h = ImageFont.load_default()
    font_l = ImageFont.load_default()

# 1. Compose 2x3 Cycles 4K PBR Showcase Board
W, H = 960, 540
HDR = 56
board = Image.new("RGB", (W * 2 + 24, H * 3 + HDR + 24), (16, 19, 24))
draw = ImageDraw.Draw(board)
draw.text((16, 14), "M1911 DEADEYE BOUNTY (R3) — 4K CYCLES PBR SHOWCASE (CURVED DOME + SCALLOPED WITNESS + PILLOWED IVORY)", fill=(246, 214, 134), font=font_h)

TILES = [
    ("pbr_r3_01_left.png", "01 // LEFT PROFILE — Curved Dome + Scalloped 7-Round Witness + Eagle Channel"),
    ("pbr_r3_02_hero.png", "02 // 3/4 HERO — Curved Muzzle Nose + Fluted Nickel Barrel + Toroidal Peep Sight"),
    ("pbr_r3_03_right.png", "03 // RIGHT PROFILE — Stadium Window + Rounded Ejection Port + Tail Rosette"),
    ("pbr_r3_04_macro_slide.png", "04 // 4X MACRO: CURVED ARCH + BEADED .45 ACP COLLARS + JEWEL-CUPPED PIPS"),
    ("pbr_r3_05_macro_comp.png", "05 // 4X MACRO: CURVED 3-PORT COMPENSATOR + BOLD EAGLE + NICKEL BUSHING"),
    ("pbr_r3_06_macro_grip.png", "06 // 4X MACRO: PILLOWED IVORY + 3D SHERIFF STAR + 25-LPI STRAP CHECKERING"),
]
for idx, (fn, title) in enumerate(TILES):
    im = Image.open(REV / fn).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    x = 8 + (idx % 2) * (W + 8)
    y = HDR + (idx // 2) * (H + 8)
    board.paste(im, (x, y))
    draw.rectangle([x + 6, y + 6, x + W - 6, y + 36], fill=(12, 15, 22))
    draw.text((x + 12, y + 10), title, fill=(245, 216, 140), font=font_l)

showcase_out = REV / "Cycles_4K_PBR_R3_Showcase.png"
board.save(showcase_out)

# 2. Compose Official ColdSteel Dual-Format Gunsmith Icons
raw_im = Image.open(ICONS_OUT / "icon_m1911_deadeye_raw.png").convert("RGBA")
raw_1024 = comp.crop_and_fit(raw_im, 1024, 0.86)

med_base, MW, MH = comp.load_medallion_base()
fit_med = comp.crop_and_fit(raw_im, MW, 0.74)
alpha = fit_med.split()[3]
shadow = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
shadow.paste((0, 0, 0, 195), (12, 16), alpha)
shadow = shadow.filter(ImageFilter.GaussianBlur(14))
framed = Image.alpha_composite(med_base, shadow)
framed = Image.alpha_composite(framed, fit_med)

ICON_STEM = "ue_m1911_receiver_m1911_deadeye_bounty"
raw_1024.save(ICONS_OUT / f"{ICON_STEM}.png")
framed.save(ICONS_OUT / "FramedFirearms" / f"{ICON_STEM}.png")

shutil.copy2(ICONS_OUT / f"{ICON_STEM}.png", CONTENT_ICONS / f"{ICON_STEM}.png")
shutil.copy2(ICONS_OUT / "FramedFirearms" / f"{ICON_STEM}.png", CONTENT_ICONS / "FramedFirearms" / f"{ICON_STEM}.png")

# Icon QA preview plate
ic_qa = Image.new("RGB", (1080, 560), (20, 24, 30))
d2 = ImageDraw.Draw(ic_qa)
bg_sq = Image.new("RGB", (500, 500), (28, 33, 42))
r500 = raw_1024.resize((500, 500), Image.Resampling.LANCZOS)
bg_sq.paste(r500, (0, 0), r500)
ic_qa.paste(bg_sq, (20, 44))
ic_qa.paste(framed.convert("RGB").resize((500, 500), Image.Resampling.LANCZOS), (560, 44))
d2.text((20, 14), "TRANSPARENT 1024px ICON (R3)", fill=(240, 215, 140), font=font_l)
d2.text((560, 14), "FRAMED COLDSTEEL MEDALLION 1254px (R3)", fill=(240, 215, 140), font=font_l)
ic_qa.save(REV / "Icon_M1911_DeadeyeBounty_QA.png")

print(f"STEP2B_OK showcase={showcase_out} icon={ICON_STEM}")
