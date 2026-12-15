"""Compose studio-grade Concept Design Sheets (V2: Multi-Faceted Translucent Golden Crystal Core)
for M16A2 Legendary Body "Dawn Verdict · Sacred Covenant System" (晨曦裁决 · 圣契枪身系统).

Reads canonical V2 concept originals and base M16A2 Blender renders from:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16DawnVerdict_20261214/Concept/V2/
Outputs review contact sheets to:
  F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16DawnVerdict_20261214/Concept")
V2_SRC = BASE_SRC / "V2"
REVIEWS = Path(r"F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214")
REVIEWS.mkdir(parents=True, exist_ok=True)

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"


def load_font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def fit_cover(im: Image.Image, w: int, h: int) -> Image.Image:
    return ImageOps.fit(im.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def draw_badge(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, bg, fg=(252, 246, 232), font=None, pad_x=12, pad_y=6):
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.rounded_rectangle([x, y, x + tw + pad_x * 2, y + th + pad_y * 2], radius=6, fill=bg)
    draw.text((x + pad_x, y + pad_y - 1), text, fill=fg, font=font)


def compose_sheet(out_path: Path, title: str, subtitle: str, panels: list, cols=2, cell_w=960, cell_h=540):
    rows = (len(panels) + cols - 1) // cols
    pad = 20
    hdr = 96
    W = cols * cell_w + (cols + 1) * pad
    H = hdr + rows * cell_h + (rows + 1) * pad

    canvas = Image.new("RGBA", (W, H), (14, 15, 20, 255))
    draw = ImageDraw.Draw(canvas, "RGBA")
    f_t = load_font(FONT_BOLD, 28)
    f_s = load_font(FONT_REG, 16)
    f_b = load_font(FONT_BOLD, 16)

    draw.rectangle([0, 0, W, hdr], fill=(22, 20, 24, 255))
    draw.rectangle([0, hdr - 3, W, hdr], fill=(236, 194, 96, 255))
    draw.text((26, 14), title, fill=(252, 246, 234), font=f_t)
    draw.text((26, 56), subtitle, fill=(214, 198, 164), font=f_s)

    for idx, (img_path, label, accent) in enumerate(panels):
        r = idx // cols
        c = idx % cols
        x = pad + c * (cell_w + pad)
        y = hdr + pad + r * (cell_h + pad)
        if Path(img_path).exists():
            src_im = Image.open(img_path)
            canvas.paste(fit_cover(src_im, cell_w, cell_h), (x, y))
        else:
            draw.rectangle([x, y, x + cell_w, y + cell_h], fill=(24, 24, 30, 255))
        draw.rectangle([x, y, x + cell_w, y + cell_h], outline=accent, width=3)
        draw_badge(draw, x + 14, y + 14, label, (16, 15, 20, 232), fg=(252, 246, 234), font=f_b)

    canvas.convert("RGB").save(out_path, quality=95)
    print(f"SAVED: {out_path} ({W}x{H})")


def main():
    GOLD_BRIGHT = (238, 196, 98, 255)
    IVORY_GOLD = (224, 212, 184, 255)
    RADIANT_AMBER = (246, 210, 122, 255)
    SLATE_REF = (130, 145, 165, 255)

    compose_sheet(
        REVIEWS / "Sheet1_M16A2_DawnVerdict_Concept_V2_4Views.png",
        "M16A2 传说枪身改造概念设计图 V2 ·「晨曦裁决 · 圣契枪身系统」（金色晶石核心版）",
        "左侧上机匣换装四爪金座通透多面体「金色晶石核心」| 象牙瓷白折甲 × 暗枪灰下机匣 × 三格暖金圣窗长护木 × 圣拱提把桥 | 100% 锁定全 8 槽硬点",
        [
            (V2_SRC / "Concept_V2_01_Left34_Hero.jpg", "01 左侧 3/4 全枪主视图 · 四爪镶嵌多面体金色晶石核心 / 3格暖金圣窗 / 圣拱提把", GOLD_BRIGHT),
            (V2_SRC / "Concept_V2_02_Right34_Hero.jpg", "02 右侧 3/4 全枪对称视图 · 畅通抛壳窗 / 镀金刻槽枪机 / 推机柄与下机匣金线雕纹", GOLD_BRIGHT),
            (V2_SRC / "Concept_V2_03_1P_RearQuarter.jpg", "03 1P 第一人称后肩视角 · 圣拱觇孔视野通透 / 拱顶内缘金光缝 / 贴孔微金辉光效", RADIANT_AMBER),
            (V2_SRC / "Concept_V2_04_Handguard_Macro.jpg", "04 金色晶石核心与圣窗微距 · 通透琥珀切面内折射 + 四爪金框 + 三格圣窗刻槽长管", IVORY_GOLD),
        ],
        cols=2,
        cell_w=960,
        cell_h=540,
    )

    compose_sheet(
        REVIEWS / "Sheet2_M16A2_Base_vs_DawnVerdict_V2_Compare.png",
        "M16A2 现行实模原型 vs「晨曦裁决」V2 方案（金色晶石核心）· 1:1 硬点与轮廓对照",
        "严格对齐 20 英寸长枪管、提把鞍座(Z=18.15cm)、三角准星座、抛壳窗、弹匣井、后握把、固定枪托与消焰器，全 8 槽配件零穿模替换",
        [
            (BASE_SRC / "M16A2_BaseRef_Left34.png", "现行 M16A2 实模原型（左 3/4 · SK_M16_Manny）", SLATE_REF),
            (V2_SRC / "Concept_V2_01_Left34_Hero.jpg", "V2 定稿目标 · 左 3/4（多面体金色晶石核心 + 象牙瓷白/暗枪灰折甲）", GOLD_BRIGHT),
            (BASE_SRC / "M16A2_BaseRef_Right34.png", "现行 M16A2 实模原型（右 3/4 · 抛壳窗与提把基准）", SLATE_REF),
            (V2_SRC / "Concept_V2_02_Right34_Hero.jpg", "V2 定稿目标 · 右 3/4（抛壳窗/镀金枪机/推机柄 100% 畅通）", GOLD_BRIGHT),
        ],
        cols=2,
        cell_w=960,
        cell_h=540,
    )


if __name__ == "__main__":
    main()
