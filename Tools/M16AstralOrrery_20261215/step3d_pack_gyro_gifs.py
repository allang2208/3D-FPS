"""Step 3D (System Python + PIL): Pack rendered Cycles OptiX frames into smooth 24fps
looping GIFs + 6-Phase Keyframe Contact Sheet!
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
FRAMES_DIR = PROD / "AnimFrames"
REVIEWS = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215")
REVIEWS.mkdir(parents=True, exist_ok=True)


def pack_gif(frame_dir: Path, n_frames: int, out_gif: Path, duration_ms: int = 42):
    imgs = []
    for i in range(n_frames):
        p = frame_dir / f"frame_{i:03d}.png"
        im = Image.open(p).convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT)
        imgs.append(im)
    imgs[0].save(
        out_gif,
        save_all=True,
        append_images=imgs[1:],
        duration=duration_ms,
        loop=0,
        optimize=True,
    )
    print(f"SAVED_LOOP_GIF: {out_gif} ({n_frames}f, {out_gif.stat().st_size // 1024} KB)", flush=True)


pack_gif(FRAMES_DIR / "Macro", 48, REVIEWS / "M16_AstralOrrery_V4_GyroSpin_Macro.gif", duration_ms=42)
pack_gif(FRAMES_DIR / "1P",    36, REVIEWS / "M16_AstralOrrery_V4_GyroSpin_1P.gif",    duration_ms=42)

# Compose 2x3 6-Phase Keyframe Contact Sheet (0°, 60°, 120°, 180°, 240°, 300°)
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG  = r"C:\Windows\Fonts\msyh.ttc"
f_t = ImageFont.truetype(FONT_BOLD, 26)
f_s = ImageFont.truetype(FONT_REG, 15)
f_b = ImageFont.truetype(FONT_BOLD, 15)

cw, ch = 640, 360
pad, hdr = 16, 88
W = 3 * cw + 4 * pad
H = hdr + 2 * ch + 3 * pad
canvas = Image.new("RGBA", (W, H), (12, 16, 24, 255))
draw = ImageDraw.Draw(canvas, "RGBA")
draw.rectangle([0, 0, W, hdr], fill=(18, 24, 36, 255))
draw.rectangle([0, hdr - 3, W, hdr], fill=(100, 198, 255, 255))
draw.text((22, 12), "M16A2「星陨仪轨」V4 悬浮三环星核旋转特效 · 6 相位无缝循环核验", fill=(232, 245, 255), font=f_t)
draw.text((22, 50), "内香槟金环 720°/圈 × 中铂金钢环 -360°/圈 × 外稳态环 +360°/圈 + 星蓝全息流光弧（全角度零穿模，已导出 UE 5.8 原点枢轴 FBX）", fill=(162, 196, 224), font=f_s)

pick_indices = [0, 8, 16, 24, 32, 40]
for slot_i, fi in enumerate(pick_indices):
    r, c = slot_i // 3, slot_i % 3
    x = pad + c * (cw + pad)
    y = hdr + pad + r * (ch + pad)
    p = FRAMES_DIR / "Macro" / f"frame_{fi:03d}.png"
    im = ImageOps.fit(Image.open(p).convert("RGB"), (cw, ch), method=Image.Resampling.LANCZOS)
    canvas.paste(im, (x, y))
    draw.rectangle([x, y, x + cw, y + ch], outline=(108, 206, 255, 255), width=2)
    deg = int(360 * fi / 48)
    lbl = f"Phase {slot_i + 1}/6  |  Frame {fi + 1:02d}/48  ({deg}°)"
    bb = draw.textbbox((0, 0), lbl, font=f_b)
    draw.rounded_rectangle([x + 10, y + 10, x + 28 + (bb[2] - bb[0]), y + 20 + (bb[3] - bb[1])], radius=5, fill=(14, 18, 28, 232))
    draw.text((x + 19, y + 14), lbl, fill=(235, 246, 255), font=f_b)

sheet_out = REVIEWS / "Sheet4_GyroSpin_Keyframes_ContactSheet.png"
canvas.convert("RGB").save(sheet_out, quality=95)
print(f"SAVED_SPIN_SHEET: {sheet_out}", flush=True)
print("STEP3D_GIF_PACK_COMPLETE", flush=True)
