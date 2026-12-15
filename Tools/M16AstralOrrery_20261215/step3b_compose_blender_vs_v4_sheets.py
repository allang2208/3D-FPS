"""Compose side-by-side Concept V4 vs Blender 5.1 3D Model QA comparison sheets
to audit 100% visual parity across all 4 angles + ultra-macro crown & gyro core shots.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

CONCEPT_V4 = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16AstralOrrery_20261215/Concept_V4")
PREVIEW = Path(r"F:/FPSGAMEData/ArtReviews/M16AstralOrrery_20261215/BlenderPreview")
REVIEWS = Path(r"F:/FPSGAMEData/ArtReviews/M16AstralOrrery_20261215")
REVIEWS.mkdir(parents=True, exist_ok=True)

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"


def load_font(p, sz):
    try:
        return ImageFont.truetype(p, sz)
    except Exception:
        return ImageFont.load_default()


def fit_cover(im, w, h):
    return ImageOps.fit(im.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def draw_badge(draw, x, y, text, bg, fg=(235, 246, 255), font=None, px=12, py=6):
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.rounded_rectangle([x, y, x + tw + px * 2, y + th + py * 2], radius=6, fill=bg)
    draw.text((x + px, y + py - 1), text, fill=fg, font=font)


def compose_sheet(out_path, title, subtitle, panels, cols=2, cell_w=960, cell_h=540):
    rows = (len(panels) + cols - 1) // cols
    pad, hdr = 20, 96
    W = cols * cell_w + (cols + 1) * pad
    H = hdr + rows * cell_h + (rows + 1) * pad
    canvas = Image.new("RGBA", (W, H), (12, 16, 24, 255))
    draw = ImageDraw.Draw(canvas, "RGBA")
    f_t = load_font(FONT_BOLD, 28)
    f_s = load_font(FONT_REG, 16)
    f_b = load_font(FONT_BOLD, 16)

    draw.rectangle([0, 0, W, hdr], fill=(18, 24, 36, 255))
    draw.rectangle([0, hdr - 3, W, hdr], fill=(100, 198, 255, 255))
    draw.text((26, 14), title, fill=(232, 245, 255), font=f_t)
    draw.text((26, 56), subtitle, fill=(162, 196, 224), font=f_s)

    for idx, (img_path, label, accent) in enumerate(panels):
        r, c = idx // cols, idx % cols
        x = pad + c * (cell_w + pad)
        y = hdr + pad + r * (cell_h + pad)
        if Path(img_path).exists():
            canvas.paste(fit_cover(Image.open(img_path), cell_w, cell_h), (x, y))
        else:
            draw.rectangle([x, y, x + cell_w, y + cell_h], fill=(22, 26, 36, 255))
        draw.rectangle([x, y, x + cell_w, y + cell_h], outline=accent, width=3)
        draw_badge(draw, x + 14, y + 14, label, (14, 18, 28, 232), fg=(235, 246, 255), font=f_b)

    canvas.convert("RGB").save(out_path, quality=95)
    print(f"SAVED_SHEET: {out_path} ({W}x{H})")


def main():
    CYAN = (108, 206, 255, 255)
    PLAT = (198, 212, 228, 255)
    GOLD = (224, 198, 134, 255)

    # Sheet 1: Left 3/4 + Right 3/4 Concept V4 vs Blender 5.1 3D Model
    compose_sheet(
        REVIEWS / "Sheet1_Blender3D_vs_ConceptV4_Sides.png",
        "M16A2「星陨仪轨」V4 Blender 5.1 实模 vs V4 概念图 · 左右全景 1:1 对照",
        "4K PBR 实贴 Cycles 实拍 | 核验方形无补偿器枪管、4 组方形准直箍、上下裂刃装甲、镂空锻造碳陀螺核心与全配件硬点",
        [
            (CONCEPT_V4 / "Concept_V4_01_Left34_Hero.jpg", "V4 概念定稿 · 左侧 3/4", PLAT),
            (PREVIEW / "01_Left34_Hero.png", "Blender 5.1 3D 实模 · 左侧 3/4（4K PBR + 锻造碳 + 星核）", CYAN),
            (CONCEPT_V4 / "Concept_V4_02_Right34_Hero.jpg", "V4 概念定稿 · 右侧 3/4", PLAT),
            (PREVIEW / "02_Right34_Hero.png", "Blender 5.1 3D 实模 · 右侧 3/4（削面抛壳挡板 + 对称裂刃）", CYAN),
        ],
    )

    # Sheet 2: 1P Rear-Quarter + Square Barrel & Core Macro Concept V4 vs Blender 5.1 3D Model
    compose_sheet(
        REVIEWS / "Sheet2_Blender3D_vs_ConceptV4_1P_Macro.png",
        "M16A2「星陨仪轨」V4 Blender 5.1 实模 vs V4 概念图 · 1P 视角与微距 1:1 对照",
        "核验 1P 后肩瞄具桥视野/星蓝遥测灯条/拉机柄畅通，及方形枪口倒角/4 组六角螺栓箍/星蓝光导槽/锻造碳菱形舱",
        [
            (CONCEPT_V4 / "Concept_V4_03_1P_RearQuarter.jpg", "V4 概念定稿 · 1P 第一人称后肩视角", PLAT),
            (PREVIEW / "03_1P_RearQuarter.png", "Blender 5.1 3D 实模 · 1P 第一人称后肩视角", CYAN),
            (CONCEPT_V4 / "Concept_V4_04_Macro_SquareBarrelAndCore.jpg", "V4 概念定稿 · 方形枪管与核心微距", PLAT),
            (PREVIEW / "04_Macro_SquareBarrelAndCore.png", "Blender 5.1 3D 实模 · 方形枪管与核心微距", CYAN),
        ],
    )

    # Sheet 3: Ultra-Macro Detail Verification (Square Crown + Hex Bolts + Gyro Core + Top Overview)
    compose_sheet(
        REVIEWS / "Sheet3_Blender3D_UltraMacro_Audit.png",
        "M16A2「星陨仪轨」V4 专项超微距验收 · 方形齐平枪口 / 菱形锻造碳陀螺核心 / 顶视全枪",
        "300% 特写自检：零补偿器齐平方口内膛、每箍 8 颗真实 3D 内六角钛螺栓、悬浮双轴陀螺环、锻造碳纹理与顶/底皮轨",
        [
            (PREVIEW / "06_UltraMacro_SquareCrownAndClamps.png", "超微距① · 45° 倒角方形齐平枪口 + 3D 内六角螺栓箍 + 光导槽", CYAN),
            (PREVIEW / "07_UltraMacro_DiamondGyroCore.png", "超微距② · 镂空锻造碳菱形舱 + 铂金/香槟金双环 + 折射星蓝核", GOLD),
            (PREVIEW / "05_Top_Overview.png", "顶视 3/4 全枪检视 · 顶导轨(Z=17.65cm) + 前坡镂空风槽 + 对称度", PLAT),
            (CONCEPT_V4 / "Concept_V4_04_Macro_SquareBarrelAndCore.jpg", "V4 概念微距参考基准", PLAT),
        ],
    )


if __name__ == "__main__":
    main()
