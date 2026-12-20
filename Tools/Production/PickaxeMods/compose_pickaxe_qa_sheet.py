"""Compose PickaxeGrips_QA_Sheet.png from Cycles rendered panels + hand clearance report."""
import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/PickaxeMods_20261220")
TMP_DIR = REVIEW_DIR / "panels"
ARTIFACT_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/0ccd5dc9-d68d-4827-ab91-eab32fab6401")


def get_font(size: int):
    for fp in (
        r"C:/Windows/Fonts/msyhbd.ttc",
        r"C:/Windows/Fonts/msyh.ttc",
        r"C:/Windows/Fonts/simhei.ttf",
        r"C:/Windows/Fonts/arialbd.ttf",
    ):
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def main():
    clearance = json.loads((REVIEW_DIR / "hand_clearance_report.json").read_text(encoding="utf-8"))
    p_lineup = Image.open(TMP_DIR / "panel_lineup.png").convert("RGB")
    macros = [Image.open(TMP_DIR / f"panel_macro_{k}.png").convert("RGB") for k in ("cushion", "quick", "firm")]
    hands = [Image.open(TMP_DIR / f"panel_hands_{k}.png").convert("RGB") for k in ("cushion", "quick", "firm")]

    W = 1920
    pad = 16
    hdr_h = 56
    row1_h = 680
    row2_h = 520
    row3_h = 520
    H = hdr_h + row1_h + pad + 34 + row2_h + pad + 34 + row3_h + pad

    canvas = Image.new("RGB", (W, H), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)
    f_title = get_font(26)
    f_sec = get_font(20)
    f_lbl = get_font(18)
    f_sub = get_font(15)

    draw.text(
        (22, 14),
        "FPSGAME 矿镐模块化握把改造件 QA 总览（原装 + 3 款自定义握把 · 实机 1P 双手位置匹配验证）",
        fill=(238, 240, 244),
        font=f_title,
    )

    # Row 1: 4-way full lineup
    lineup_res = p_lineup.resize((W - 2 * pad, row1_h), Image.Resampling.LANCZOS)
    canvas.paste(lineup_res, (pad, hdr_h))
    lineup_labels = [
        ("原装握把 (factory)", "麻绳底缠 · 原版基准"),
        ("缓冲缠把 (cushion_wrap)", "鞍革软垫 · 蜡线缝骨 · 古铜套箍"),
        ("快手握位 (quick_hands)", "斜缠亚麻速带 · 双定位环 · 瘦身"),
        ("稳固握把 (firm_hands)", "炭黑菱编牛革 · 锻铁铆钉止滑箍"),
    ]
    col4_w = (W - 2 * pad) / 4.0
    for i, (l0, l1) in enumerate(lineup_labels):
        cx = int(pad + col4_w * (i + 0.5))
        draw.rectangle([cx - 210, hdr_h + row1_h - 62, cx + 210, hdr_h + row1_h - 6], fill=(14, 16, 20))
        draw.text((cx - 196, hdr_h + row1_h - 58), l0, fill=(246, 214, 140) if i > 0 else (200, 208, 218), font=f_lbl)
        draw.text((cx - 196, hdr_h + row1_h - 32), l1, fill=(185, 192, 202), font=f_sub)

    # Row 2: 3 Macro Close-ups
    y2_lbl = hdr_h + row1_h + pad
    draw.text((22, y2_lbl + 4), "特写检视（握把材质、3D 细节与木柄接缝）", fill=(216, 224, 236), font=f_sec)
    y2 = y2_lbl + 34
    col3_w = (W - 4 * pad) // 3
    macro_titles = [
        ("缓冲缠把 · 软垫/缝线/古铜箍", "体力消耗 -25%"),
        ("快手握位 · 斜缠亚麻/赭红定位环", "挥击速度 +15%"),
        ("稳固握把 · 菱编牛革/锻铁铆钉箍", "采矿伤害 +15%"),
    ]
    for i, img in enumerate(macros):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, row2_h), Image.Resampling.LANCZOS), (x, y2))
        draw.rectangle([x + 8, y2 + 8, x + col3_w - 8, y2 + 44], fill=(14, 16, 20))
        draw.text((x + 18, y2 + 14), f"{macro_titles[i][0]}  [{macro_titles[i][1]}]", fill=(244, 226, 175), font=f_lbl)

    # Row 3: 3 Actual 1P Manny Hand Fit Views
    y3_lbl = y2 + row2_h + pad
    draw.text((22, y3_lbl + 4), "实机 1P 双手握持对齐验收（SK_RusticPickaxe Idle 第 0 帧真实手部网格 + 掌区半径统计）", fill=(216, 224, 236), font=f_sec)
    y3 = y3_lbl + 34
    keys = ["cushion_wrap", "quick_hands", "firm_hands"]
    cn_names = ["缓冲缠把", "快手握位", "稳固握把"]
    f_st = clearance["factory"]
    for i, img in enumerate(hands):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, row3_h), Image.Resampling.LANCZOS), (x, y3))
        st = clearance[keys[i]]
        badge = (
            f"{cn_names[i]} | 掌区半径 L:{st['left_palm_max_radius_mm']}mm R:{st['right_palm_max_radius_mm']}mm "
            f"(原装 L:{f_st['left_palm_max_radius_mm']} R:{f_st['right_palm_max_radius_mm']})"
        )
        draw.rectangle([x + 8, y3 + row3_h - 42, x + col3_w - 8, y3 + row3_h - 8], fill=(14, 16, 20))
        draw.text((x + 16, y3 + row3_h - 34), badge, fill=(162, 236, 186), font=f_sub)

    out_path = REVIEW_DIR / "PickaxeGrips_QA_Sheet.png"
    canvas.save(out_path)
    shutil.copy2(out_path, ARTIFACT_DIR / "PickaxeGrips_QA_Sheet.png")
    print(f"QA_SHEET_SAVED: {out_path}")


if __name__ == "__main__":
    main()
