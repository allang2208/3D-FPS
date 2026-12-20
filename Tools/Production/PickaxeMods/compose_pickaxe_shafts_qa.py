"""Compose PickaxeShafts_QA_Sheet.png from Cycles shaft panels."""
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/PickaxeMods_20261220")
TMP_DIR = REVIEW_DIR / "shaft_panels"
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
    p_lineup = Image.open(TMP_DIR / "panel_lineup.png").convert("RGB")
    macros = [Image.open(TMP_DIR / f"panel_macro_{k}.png").convert("RGB") for k in ("long", "ash", "iron")]
    combos = [Image.open(TMP_DIR / f"panel_combo_{k}.png").convert("RGB") for k in ("long", "ash", "iron")]

    W = 1920
    pad = 16
    hdr_h = 56
    row1_h = 720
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
        "FPSGAME 矿镐模块化握柄改造件 QA 总览（原装 + 3 款自定义握柄 · 长度真值对比 & 1P 握把×握柄混搭实测）",
        fill=(238, 240, 244),
        font=f_title,
    )

    canvas.paste(p_lineup.resize((W - 2 * pad, row1_h), Image.Resampling.LANCZOS), (pad, hdr_h))
    lineup_labels = [
        ("原装握柄 (factory · 84 cm)", "标准山核桃木柄 · 基准长度"),
        ("加长握柄 (long_haft · 100 cm)", "八棱黑胡桃长杆 +12cm 镐头上移 · 锻铁配重尾"),
        ("白蜡轻柄 (ash_haft · 84 cm)", "浅金白蜡木收腰四槽减重 · 细古铜套环"),
        ("铁箍硬木柄 (ironbound_haft · 84.4 cm)", "炭褐铁木 · 3 道重铁箍 + 双侧铆钉护柄铁条"),
    ]
    col4_w = (W - 2 * pad) / 4.0
    for i, (l0, l1) in enumerate(lineup_labels):
        cx = int(pad + col4_w * (i + 0.5))
        draw.rectangle([cx - 216, hdr_h + row1_h - 62, cx + 216, hdr_h + row1_h - 6], fill=(14, 16, 20))
        draw.text((cx - 204, hdr_h + row1_h - 58), l0, fill=(246, 214, 140) if i > 0 else (200, 208, 218), font=f_lbl)
        draw.text((cx - 204, hdr_h + row1_h - 32), l1, fill=(185, 192, 202), font=f_sub)

    y2_lbl = hdr_h + row1_h + pad
    draw.text((22, y2_lbl + 4), "特写检视（上段柄杆工艺、金属联轴/护柄铁条与镐头/握把接缝）", fill=(216, 224, 236), font=f_sec)
    y2 = y2_lbl + 34
    col3_w = (W - 4 * pad) // 3
    macro_titles = [
        ("加长握柄 · 铜铆钢联轴 + 八棱胡桃长杆", "采集距+20% / 伤害+5%"),
        ("白蜡轻柄 · 四道开槽减重白蜡木", "挥速+5% / 体力-10%"),
        ("铁箍硬木柄 · 三铁箍 + 双侧护柄铁条", "采矿伤害+10%"),
    ]
    for i, img in enumerate(macros):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, row2_h), Image.Resampling.LANCZOS), (x, y2))
        draw.rectangle([x + 8, y2 + 8, x + col3_w - 8, y2 + 44], fill=(14, 16, 20))
        draw.text((x + 18, y2 + 14), f"{macro_titles[i][0]}  [{macro_titles[i][1]}]", fill=(244, 226, 175), font=f_lbl)

    y3_lbl = y2 + row2_h + pad
    draw.text((22, y3_lbl + 4), "实机 1P 双手 × 握把/握柄混搭验收（手位零偏移 · 跨件零穿插 · 加长触及直观看得见）", fill=(216, 224, 236), font=f_sec)
    y3 = y3_lbl + 34
    combo_badges = [
        "混搭实测 1：加长握柄 + 缓冲缠把（手位锁死 · 镐头前伸 +12 cm）",
        "混搭实测 2：白蜡轻柄 + 快手握位（轻快攻速流 · 无缝过渡）",
        "混搭实测 3：铁箍硬木柄 + 稳固握把（重击伤害流 · 铁箍零冲突）",
    ]
    for i, img in enumerate(combos):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, row3_h), Image.Resampling.LANCZOS), (x, y3))
        draw.rectangle([x + 8, y3 + row3_h - 42, x + col3_w - 8, y3 + row3_h - 8], fill=(14, 16, 20))
        draw.text((x + 16, y3 + row3_h - 34), combo_badges[i], fill=(162, 236, 186), font=f_sub)

    out_path = REVIEW_DIR / "PickaxeShafts_QA_Sheet.png"
    canvas.save(out_path)
    shutil.copy2(out_path, ARTIFACT_DIR / "PickaxeShafts_QA_Sheet.png")
    print(f"SHAFT_QA_SHEET_SAVED: {out_path}")


if __name__ == "__main__":
    main()
