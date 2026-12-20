"""Compose PickaxeFittings_QA_Sheet.png from Cycles fitting panels."""
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/PickaxeMods_20261220")
TMP_DIR = REVIEW_DIR / "fitting_panels"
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
    macros = [Image.open(TMP_DIR / f"panel_macro_{k}.png").convert("RGB") for k in ("wedge", "whet", "lucky")]
    dreams = [Image.open(TMP_DIR / f"panel_dream_{k}.png").convert("RGB") for k in ("power", "speed", "fortune")]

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
        "FPSGAME 矿镐模块化改件 QA 总览（3 款改件特写 + 全 3 槽位流派满配 1P 实机混搭验收）",
        fill=(238, 240, 244),
        font=f_title,
    )

    canvas.paste(p_lineup.resize((W - 2 * pad, row1_h), Image.Resampling.LANCZOS), (pad, hdr_h))
    lineup_labels = [
        ("原装改件 (factory)", "不加装改件 · 原装结构"),
        ("楔紧件 (wedge_kit)", "锻铁顶盖 + 古铜榫楔 + 夹颊螺栓配重"),
        ("磨石保养件 (whetstone_kit)", "双革带铜扣 · 细目青灰油石 + 铜油壶"),
        ("幸运挂饰 (lucky_charm)", "朱红福绳 + 铜丝金翠晶簇 + 招财钱流苏"),
    ]
    col4_w = (W - 2 * pad) / 4.0
    for i, (l0, l1) in enumerate(lineup_labels):
        cx = int(pad + col4_w * (i + 0.5))
        draw.rectangle([cx - 216, hdr_h + row1_h - 62, cx + 216, hdr_h + row1_h - 6], fill=(14, 16, 20))
        draw.text((cx - 204, hdr_h + row1_h - 58), l0, fill=(246, 214, 140) if i > 0 else (200, 208, 218), font=f_lbl)
        draw.text((cx - 204, hdr_h + row1_h - 32), l1, fill=(185, 192, 202), font=f_sub)

    y2_lbl = hdr_h + row1_h + pad
    draw.text((22, y2_lbl + 4), "特写检视（镐头/镐颈物理紧固结构与材质微距）", fill=(216, 224, 236), font=f_sec)
    y2 = y2_lbl + 34
    col3_w = (W - 4 * pad) // 3
    macro_titles = [
        ("楔紧件 · 古铜榫楔 + 螺栓铁夹颊", "伤害+15% / 挥速-5%"),
        ("磨石保养件 · 青灰油石 + 铜油壶", "挥击速度+10%"),
        ("幸运挂饰 · 铜笼金翠晶 + 古钱流苏", "额外产出+15% / 伤害-15%"),
    ]
    for i, img in enumerate(macros):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, row2_h), Image.Resampling.LANCZOS), (x, y2))
        draw.rectangle([x + 8, y2 + 8, x + col3_w - 8, y2 + 44], fill=(14, 16, 20))
        draw.text((x + 18, y2 + 14), f"{macro_titles[i][0]}  [{macro_titles[i][1]}]", fill=(244, 226, 175), font=f_lbl)

    y3_lbl = y2 + row2_h + pad
    draw.text((22, y3_lbl + 4), "全 3 槽满配流派 1P 实机握持总检（握把 × 握柄 × 改件全联动 · 加长柄改件自动上移 +12 cm）", fill=(216, 224, 236), font=f_sec)
    y3 = y3_lbl + 34
    dream_badges = [
        "重击破岩流：稳固握把 + 铁箍硬木柄 + 楔紧件",
        "极速轻快流：快手握位 + 白蜡轻柄 + 磨石保养件",
        "长距寻宝流：缓冲缠把 + 加长握柄 + 幸运挂饰（随镐头 +12cm）",
    ]
    for i, img in enumerate(dreams):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, row3_h), Image.Resampling.LANCZOS), (x, y3))
        draw.rectangle([x + 8, y3 + row3_h - 42, x + col3_w - 8, y3 + row3_h - 8], fill=(14, 16, 20))
        draw.text((x + 16, y3 + row3_h - 34), dream_badges[i], fill=(162, 236, 186), font=f_sub)

    out_path = REVIEW_DIR / "PickaxeFittings_QA_Sheet.png"
    canvas.save(out_path)
    shutil.copy2(out_path, ARTIFACT_DIR / "PickaxeFittings_QA_Sheet.png")
    print(f"FITTING_QA_SHEET_SAVED: {out_path}")


if __name__ == "__main__":
    main()
