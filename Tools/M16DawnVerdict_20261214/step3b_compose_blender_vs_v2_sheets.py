"""Compose side-by-side Concept V2 vs Blender 5.1 3D Model QA comparison sheets
to audit 100% visual parity across all 4 angles + top/crystal ultra-macro.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

CONCEPT_V2 = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16DawnVerdict_20261214/Concept/V2")
PREVIEW = Path(r"F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/BlenderPreview")
REVIEWS = Path(r"F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214")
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


def draw_badge(draw, x, y, text, bg, fg=(252, 246, 232), font=None, px=12, py=6):
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.rounded_rectangle([x, y, x + tw + px * 2, y + th + py * 2], radius=6, fill=bg)
    draw.text((x + px, y + py - 1), text, fill=fg, font=font)


def compose_sheet(out_path, title, subtitle, panels, cols=2, cell_w=960, cell_h=540):
    rows = (len(panels) + cols - 1) // cols
    pad, hdr = 20, 96
    W = cols * cell_w + (cols + 1) * pad
    H = hdr + rows * cell_h + (rows + 1) * pad
    canvas = Image.new("RGBA", (W, H), (14, 15, 20, 255))
    draw = ImageDraw.Draw(canvas, "RGBA")
    f_t = load_font(FONT_BOLD, 28)
    f_s = load_font(FONT_REG, 16)
    f_b = load_font(FONT_BOLD, 16)

    draw.rectangle([0, 0, W, hdr], fill=(22, 20, 24, 255))
    draw.rectangle([0, hdr - 3, W, hdr], fill=(238, 196, 98, 255))
    draw.text((26, 14), title, fill=(252, 246, 234), font=f_t)
    draw.text((26, 56), subtitle, fill=(214, 198, 164), font=f_s)

    for idx, (img_path, label, accent) in enumerate(panels):
        r, c = idx // cols, idx % cols
        x = pad + c * (cell_w + pad)
        y = hdr + pad + r * (cell_h + pad)
        if Path(img_path).exists():
            canvas.paste(fit_cover(Image.open(img_path), cell_w, cell_h), (x, y))
        else:
            draw.rectangle([x, y, x + cell_w, y + cell_h], fill=(24, 24, 30, 255))
        draw.rectangle([x, y, x + cell_w, y + cell_h], outline=accent, width=3)
        draw_badge(draw, x + 14, y + 14, label, (16, 15, 20, 232), fg=(252, 246, 234), font=f_b)

    canvas.convert("RGB").save(out_path, quality=95)
    print(f"SAVED_SHEET: {out_path} ({W}x{H})")


def main():
    GOLD = (238, 196, 98, 255)
    CYAN = (120, 210, 240, 255)
    IVORY = (224, 212, 184, 255)

    # Sheet 3: 4-Panel V2 Concept vs Blender 5.1 3D Model (Left 3/4 + Right 3/4)
    compose_sheet(
        REVIEWS / "Sheet3_Blender3D_vs_ConceptV2_Sides.png",
        "M16A2「晨曦裁决」Blender 5.1 实模 vs V2 定稿概念图 · 左右全景 1:1 对照",
        "4K PBR 实贴 Cycles 实拍 | 核验双色分层、三格圣窗长护木、四爪金色晶石核心、镀金前准星、圣拱提把与全配件硬点",
        [
            (CONCEPT_V2 / "Concept_V2_01_Left34_Hero.jpg", "V2 定稿概念图 · 左侧 3/4", IVORY),
            (PREVIEW / "01_Left34_Hero.png", "Blender 5.1 3D 实模 · 左侧 3/4（4K PBR + 晶石核心）", GOLD),
            (CONCEPT_V2 / "Concept_V2_02_Right34_Hero.jpg", "V2 定稿概念图 · 右侧 3/4", IVORY),
            (PREVIEW / "02_Right34_Hero.png", "Blender 5.1 3D 实模 · 右侧 3/4（镀金刻槽枪机 + 畅通抛壳窗）", GOLD),
        ],
    )

    # Sheet 4: 4-Panel V2 Concept vs Blender 5.1 3D Model (1P Rear + Handguard/Crystal Macro)
    compose_sheet(
        REVIEWS / "Sheet4_Blender3D_vs_ConceptV2_1P_Macro.png",
        "M16A2「晨曦裁决」Blender 5.1 实模 vs V2 定稿概念图 · 1P 视角与微距 1:1 对照",
        "核验 1P 后肩圣拱视野/金光缝/推机柄金圈/枪机细节，及护木圣窗倒角/刻槽重管/导能芯/四爪多面晶石核心",
        [
            (CONCEPT_V2 / "Concept_V2_03_1P_RearQuarter.jpg", "V2 定稿概念图 · 1P 第一人称后肩视角", IVORY),
            (PREVIEW / "03_1P_RearQuarter.png", "Blender 5.1 3D 实模 · 1P 第一人称后肩视角", GOLD),
            (CONCEPT_V2 / "Concept_V2_04_Handguard_Macro.jpg", "V2 定稿概念图 · 护木圣窗与晶石核心微距", IVORY),
            (PREVIEW / "04_Handguard_Crystal_Macro.png", "Blender 5.1 3D 实模 · 护木圣窗与晶石核心微距", GOLD),
        ],
    )

    # Sheet 5: Targeted Ultra-Macro Verification of User-Circled Details + Top Overview!
    compose_sheet(
        REVIEWS / "Sheet5_Blender3D_Top_And_CrystalUltraMacro.png",
        "M16A2「晨曦裁决」专项超微距验收 · 提把圣拱 / 抛壳窗枪机与弹匣井鳃 / 晶石核心 / 顶视",
        "针对用户圈选两处细节 400% 特写核验：彻底清除提把内浮空双金框与顶面杂块、枪机改真内凹刻槽与泄气孔、弹匣井 3 鳃贴面收拢零外凸、防尘盖下零白边溢出",
        [
            (PREVIEW / "06_CrystalCore_UltraMacro.png", "圈选① 修复特写 · 提把齐平真金拱 + 24 切面金色晶石核心 + 零杂块", GOLD),
            (PREVIEW / "07_EjectionPort_Gills_UltraMacro.png", "圈选② 修复特写 · 内凹刻槽金枪机 + 贴面弹匣井 3 鳃 + 防尘盖下零溢白", GOLD),
            (PREVIEW / "05_Top_Overview.png", "顶视 3/4 全枪检视 · 顶面三格圣窗与提把瞄具鞍座(Z=18.15cm)", CYAN),
            (CONCEPT_V2 / "Concept_V2_03_1P_RearQuarter.jpg", "V2 定稿参考对照 · 1P 后肩圣拱/抛壳窗/弹匣井细节基准", IVORY),
        ],
        cols=2,
        cell_w=960,
        cell_h=540,
    )


if __name__ == "__main__":
    main()
