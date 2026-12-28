r"""Step 3D — Compose 6 Dual-Format Gunsmith Icons (3x 1024 Transparent + 3x 1254 FramedFirearms) & QA Montage for Desert Eagle."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

GRIP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, str(GRIP_TOOLS))

import step4b_compose_icons as comp

MODEL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleGunsmith_20261227\Model_R1\GripSurface")
RAW_DIR   = MODEL_DIR / "IconsRaw"
OUT_DIR   = MODEL_DIR / "IconsOut"
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\DesertEagleGunsmith_20261227")
(OUT_DIR / "FramedFirearms").mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

med_base, W, H = comp.load_medallion_base()

ITEMS = [
    ("ue_desert_eagle_reargrip_pistol_grip_granular", "Desert Eagle · Granular (颗粒防滑纹)"),
    ("ue_desert_eagle_reargrip_pistol_grip_diamond",  "Desert Eagle · Diamond (菱形防滑纹)"),
    ("ue_desert_eagle_reargrip_pistol_grip_quickdot", "Desert Eagle · QuickDot (快点防滑纹)"),
]

tiles = []
for stem, label in ITEMS:
    raw_p = RAW_DIR / f"{stem}.png"
    assert raw_p.exists(), f"Missing raw icon: {raw_p}"
    raw = comp.grade_grip_icon(Image.open(raw_p).convert("RGBA"), "dark_matte")

    raw_1024 = comp.crop_and_fit(raw, 1024, 0.80)
    raw_1024.save(OUT_DIR / f"{stem}.png")

    fit_med = comp.crop_and_fit(raw, W, 0.60)
    alpha = fit_med.split()[3]
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 185), (10, 14), alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    framed = Image.alpha_composite(med_base, shadow)
    framed = Image.alpha_composite(framed, fit_med)
    framed.save(OUT_DIR / "FramedFirearms" / f"{stem}.png")
    tiles.append((label, raw_1024, framed))
    print(f"ICON_COMPOSED -> {stem} (1024 & {W})")

# Compose 2x4 QA Showcase Plate: UV0 Proof + 3x Framed Icons + 3x Raw Transparent Icons (on dark grid) + BC/Normal crop!
uv_p = REV_DIR / "UV0_Proof_DE50_Grip.png"
cw = 480
pad = 16
hdr = 34
board = Image.new("RGB", (4 * cw + 5 * pad, 2 * (cw + hdr) + 3 * pad), (18, 21, 26))
draw = ImageDraw.Draw(board)

def put_tile(col, row, title, im):
    x = pad + col * (cw + pad)
    y = pad + row * (cw + hdr + pad)
    draw.rectangle([x, y, x + cw, y + hdr], fill=(12, 15, 20))
    draw.text((x + 10, y + 10), title, fill=(238, 242, 248))
    if im.mode == "RGBA":
        bg = Image.new("RGB", (cw, cw), (28, 32, 38))
        bg.paste(im.resize((cw, cw), Image.Resampling.LANCZOS), (0, 0), im.resize((cw, cw), Image.Resampling.LANCZOS))
        board.paste(bg, (x, y + hdr))
    else:
        board.paste(im.convert("RGB").resize((cw, cw), Image.Resampling.LANCZOS), (x, y + hdr))

if uv_p.exists():
    put_tile(0, 0, "UV0 PROOF (4-ISLAND NON-OVERLAPPING)", Image.open(uv_p))
for i, (lbl, raw_im, frm_im) in enumerate(tiles):
    put_tile(i + 1, 0, f"FRAMED: {lbl.split('·')[1].strip()}", frm_im)
    put_tile(i + 1, 1, f"RAW 1024: {lbl.split('·')[1].strip()}", raw_im)

# Bottom-left: 4K NormalDX closeup of Diamond pattern!
n_p = MODEL_DIR / "Textures" / "Diamond" / "T_DE50_Grip_Diamond_V2_NormalDX_4K.png"
if n_p.exists():
    ni = Image.open(n_p).convert("RGB").crop((300, 1200, 1500, 2400))
    put_tile(0, 1, "4K NORMAL_DX CROP (DIAMOND 1200px)", ni)

out_qa = REV_DIR / "DE50_Grip_PBR_And_Icons_QA.png"
board.save(out_qa)
print("STEP3D_ICONS_QA_OK:", out_qa)
