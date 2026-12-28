r"""Step 3B — Compose 1024^2 Transparent + 1254^2 FramedFirearms Icons & QA Plate for M1911 Grip V3!"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
import step4b_compose_icons as comp

ROOT_PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911GripUpgradeV3_20261227")
MODEL_DIR = ROOT_PROD / "Model_V3"
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911GripUpgradeV3_20261227")
RAW_DIR   = MODEL_DIR / "IconsRaw"
OUT_DIR   = MODEL_DIR / "IconsOut"
(OUT_DIR / "FramedFirearms").mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

STEMS = [
    ("ue_m1911_reargrip_pistol_grip_granular", "M1911 V3 · Granular (细磨砂)"),
    ("ue_m1911_reargrip_pistol_grip_diamond",  "M1911 V3 · Diamond (VZ 双菱格)"),
    ("ue_m1911_reargrip_pistol_grip_quickdot", "M1911 V3 · QuickDot (竞赛微点)"),
]

med_base, W, H = comp.load_medallion_base()
cards = []
for stem, title in STEMS:
    raw_p = RAW_DIR / f"{stem}.png"
    assert raw_p.exists(), raw_p
    raw = comp.grade_grip_icon(Image.open(raw_p).convert("RGBA"), "dark_steel")
    raw_1024 = comp.crop_and_fit(raw, 1024, 0.82)
    raw_1024.save(OUT_DIR / f"{stem}.png")

    fit_med = comp.crop_and_fit(raw, W, 0.62)
    alpha = fit_med.split()[3]
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 190), (10, 14), alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    framed = Image.alpha_composite(med_base, shadow)
    framed = Image.alpha_composite(framed, fit_med)
    framed.save(OUT_DIR / "FramedFirearms" / f"{stem}.png")
    cards.append((title, raw_1024, framed))
    print(f"ICON_COMPOSED -> {stem}")

# Compose clean 3x2 QA plate (top raw 1024, bottom FramedFirearms 1254)
cw, ch = 520, 520
board = Image.new("RGB", (cw * 3 + 80, ch * 2 + 130), (18, 22, 28))
dr = ImageDraw.Draw(board)
try:
    ft_h = ImageFont.truetype("msyhbd.ttc", 26)
    ft_l = ImageFont.truetype("msyh.ttc", 20)
except Exception:
    ft_h = ft_l = ImageFont.load_default()
dr.text((24, 16), "M1911 防滑纹 V3（原厂轮廓 + 真 3D Torx T15 钛钢螺钉）双形态图标验收", fill=(120, 215, 255), font=ft_h)
for i, (title, r_im, f_im) in enumerate(cards):
    x = 20 + i * (cw + 20)
    dr.text((x + 12, 62), title, fill=(230, 238, 248), font=ft_l)
    # Dark checkerboard bg for raw
    bg = Image.new("RGBA", (cw, ch), (28, 34, 42, 255))
    r_res = r_im.resize((cw, ch), Image.Resampling.LANCZOS)
    bg = Image.alpha_composite(bg, r_res)
    board.paste(bg.convert("RGB"), (x, 96))
    f_res = f_im.resize((cw, ch), Image.Resampling.LANCZOS)
    board.paste(f_res.convert("RGB"), (x, 96 + ch + 18))

out_qa = REV_DIR / "Icon_M1911_GripV3_QA.png"
board.save(out_qa)
print(f"STEP3B_ICONS_OK -> {out_qa}")
