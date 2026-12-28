"""Step 2b: Compose 2x2 Cycles 4K PBR Showcase Board + Official Dual-Format ColdSteel Gunsmith Icons
(1024x1024 Transparent + 1254x1254 Riveted ColdSteel Medallion) for Desert Eagle Sovereign Pyre!
"""
import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

GRIP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, str(GRIP_TOOLS))
import step4b_compose_icons as comp

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleSovereignPyre_20261227")
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\DesertEagleSovereignPyre_20261227")
ART_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\86b9e50a-9d76-49fc-ae14-3520e5e4b496")
ICONS_OUT = PROD_DIR / "Model_R1" / "IconsOut"
(ICONS_OUT / "FramedFirearms").mkdir(parents=True, exist_ok=True)
CONTENT_ICONS = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")

# 1. Compose 2x2 Cycles 4K PBR V3-Pro Showcase Board
W, H = 960, 600
board = Image.new("RGB", (W * 2 + 24, H * 2 + 64), (16, 19, 24))
draw = ImageDraw.Draw(board)
draw.text((16, 14), "DESERT EAGLE .50 AE // SOVEREIGN PYRE V3-PRO R2 — HIGH-CONTRAST 4K PBR (ROYAL OAK CLOUS DE PARIS + 3D HOROLOGICAL SCREWS)", fill=(246, 214, 134))

TILES = [
    ("pbr4k_v3pro_01_LeftProfile.png", "01 // LEFT PROFILE (HIGH-CONTRAST 4K PBR)"),
    ("pbr4k_v3pro_02_Hero34.png",      "02 // 3/4 HERO PERSPECTIVE (4K PBR)"),
    ("pbr4k_v3pro_03_MacroGrip.png",   "03 // 4X MACRO: ROYAL OAK CLOUS DE PARIS + 3D TORX SCREW"),
    ("pbr4k_v3pro_04_MacroSlide.png",  "04 // 4X MACRO: FINE GOLD DAMASCUS + X-WINDOW & SAFETY SCREWS"),
]
for idx, (fn, title) in enumerate(TILES):
    im = Image.open(REV_DIR / fn).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    x = 8 + (idx % 2) * (W + 8)
    y = 48 + (idx // 2) * (H + 8)
    board.paste(im, (x, y))
    draw.rectangle([x + 6, y + 6, x + 520, y + 32], fill=(12, 15, 22))
    draw.text((x + 12, y + 12), title, fill=(245, 216, 140))
showcase_out = REV_DIR / "Cycles_4K_PBR_V3Pro_Showcase.png"
board.save(showcase_out)
board.save(ART_DIR / "Cycles_4K_PBR_V3Pro_Showcase.png")

# 2. Compose Official ColdSteel Dual-Format Gunsmith Icons
#    Icon key matches M4GunsmithLayout.cpp convention: ue_desert_eagle_receiver_de50_sovereign_pyre
raw_im = Image.open(PROD_DIR / "Model_R1" / "icon_de50_sovereign_pyre_raw.png").convert("RGBA")
raw_1024 = comp.crop_and_fit(raw_im, 1024, 0.84)

med_base, MW, MH = comp.load_medallion_base()
fit_med = comp.crop_and_fit(raw_im, MW, 0.72)
alpha = fit_med.split()[3]
shadow = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
shadow.paste((0, 0, 0, 195), (12, 16), alpha)
shadow = shadow.filter(ImageFilter.GaussianBlur(14))
framed = Image.alpha_composite(med_base, shadow)
framed = Image.alpha_composite(framed, fit_med)

ICON_STEM = "ue_desert_eagle_receiver_de50_sovereign_pyre"
raw_1024.save(ICONS_OUT / f"{ICON_STEM}.png")
framed.save(ICONS_OUT / "FramedFirearms" / f"{ICON_STEM}.png")

# Deploy PNGs into Content/ColdSteelData/AttachmentIcons20260913/{,FramedFirearms/}
shutil.copy2(ICONS_OUT / f"{ICON_STEM}.png", CONTENT_ICONS / f"{ICON_STEM}.png")
shutil.copy2(ICONS_OUT / "FramedFirearms" / f"{ICON_STEM}.png", CONTENT_ICONS / "FramedFirearms" / f"{ICON_STEM}.png")

# Save icon comparison QA plate
ic_qa = Image.new("RGB", (1080, 560), (20, 24, 30))
d2 = ImageDraw.Draw(ic_qa)
bg_sq = Image.new("RGB", (500, 500), (28, 33, 42))
r500 = raw_1024.resize((500, 500), Image.Resampling.LANCZOS)
bg_sq.paste(r500, (0, 0), r500)
ic_qa.paste(bg_sq, (20, 44))
ic_qa.paste(framed.convert("RGB").resize((500, 500), Image.Resampling.LANCZOS), (560, 44))
d2.text((20, 16), "TRANSPARENT 1024px ICON (V3-PRO)", fill=(240, 215, 140))
d2.text((560, 16), "FRAMED COLDSTEEL MEDALLION 1254px (V3-PRO)", fill=(240, 215, 140))
ic_qa.save(REV_DIR / "Icon_DE50_SovereignPyre_QA.png")
ic_qa.save(ART_DIR / "Icon_DE50_SovereignPyre_QA.png")

print(f"STEP2B_OK showcase={showcase_out} icon={ICON_STEM}")
