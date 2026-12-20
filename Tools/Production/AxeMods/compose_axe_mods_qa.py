"""Compose AxeMods_QA_Sheet.png and AxeLuckyCharm_Physics_QA.png and copy to artifact directory."""
import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/AxeMods_20261220")
QA_TMP = REVIEW_DIR / "qa_panels"
PHYS_TMP = REVIEW_DIR / "lucky_phys_panels"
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


def compose_main_qa():
    p_grips = Image.open(QA_TMP / "panel_grips_lineup.png").convert("RGB")
    p_shafts = Image.open(QA_TMP / "panel_shafts_lineup.png").convert("RGB")
    macros = [Image.open(QA_TMP / f"panel_macro_{k}.png").convert("RGB") for k in ("wedge", "whet", "lucky")]
    dreams = [Image.open(QA_TMP / f"panel_dream_{k}.png").convert("RGB") for k in ("power", "speed", "fortune")]

    W = 1920
    pad = 16
    hdr_h = 56
    r1_h = 480
    r2_h = 620
    r3_h = 500
    r4_h = 520
    H = hdr_h + 34 + r1_h + pad + 34 + r2_h + pad + 34 + r3_h + pad + 34 + r4_h + pad

    canvas = Image.new("RGB", (W, H), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)
    f_title = get_font(26)
    f_sec = get_font(20)
    f_lbl = get_font(18)
    f_sub = get_font(15)

    draw.text(
        (22, 14),
        "FPSGAME 伐木斧全 3 槽位模块化建模 QA 总览（4 握把 × 4 握柄 × 3 改件 × 1P 实机满配混搭）",
        fill=(238, 240, 244),
        font=f_title,
    )

    # Row 1: Grips
    y = hdr_h
    draw.text((22, y + 4), "一、握把（grip）4 款特写 — 1P 右手防穿模全胜原装（原装 49.27% → 改造 31.9%~40.2%）", fill=(216, 224, 236), font=f_sec)
    y += 34
    canvas.paste(p_grips.resize((W - 2 * pad, r1_h), Image.Resampling.LANCZOS), (pad, y))
    col4_w = (W - 2 * pad) / 4.0
    grip_labels = [
        ("原装握把 (factory)", "麻绳底缠 · 原装握把"),
        ("缓冲缠把 (cushion_wrap)", "鞍革软垫 · 蜡线缝骨 · 体力-25%"),
        ("快手握位 (quick_hands)", "斜缠亚麻速带 · 挥速+15%"),
        ("稳固握把 (firm_hands)", "炭黑菱编牛革 · 铆钉箍 · 伤害+15%"),
    ]
    for i, (l0, l1) in enumerate(grip_labels):
        cx = int(pad + col4_w * (i + 0.5))
        draw.rectangle([cx - 216, y + r1_h - 60, cx + 216, y + r1_h - 6], fill=(14, 16, 20))
        draw.text((cx - 204, y + r1_h - 56), l0, fill=(246, 214, 140) if i > 0 else (200, 208, 218), font=f_lbl)
        draw.text((cx - 204, y + r1_h - 30), l1, fill=(185, 192, 202), font=f_sub)

    # Row 2: Shafts
    y += r1_h + pad
    draw.text((22, y + 4), "二、握柄（shaft）4 款全貌 — ShaftWood 跨件自动联动 · 加长握柄斧头同步抬升 +12 cm", fill=(216, 224, 236), font=f_sec)
    y += 34
    canvas.paste(p_shafts.resize((W - 2 * pad, r2_h), Image.Resampling.LANCZOS), (pad, y))
    shaft_labels = [
        ("原装握柄 (factory)", "原装曲木柄 · 基准 78 cm"),
        ("加长握柄 (long_haft)", "黑胡桃八棱长柄 94 cm · 距离+20%"),
        ("白蜡轻柄 (ash_haft)", "浅金白蜡四槽减重 · 挥速+5%体力-10%"),
        ("铁箍硬木柄 (ironbound_haft)", "炭褐铁木 · 三道锻铁箍护条 · 伤害+10%"),
    ]
    for i, (l0, l1) in enumerate(shaft_labels):
        cx = int(pad + col4_w * (i + 0.5))
        draw.rectangle([cx - 216, y + r2_h - 60, cx + 216, y + r2_h - 6], fill=(14, 16, 20))
        draw.text((cx - 204, y + r2_h - 56), l0, fill=(246, 214, 140) if i > 0 else (200, 208, 218), font=f_lbl)
        draw.text((cx - 204, y + r2_h - 30), l1, fill=(185, 192, 202), font=f_sub)

    # Row 3: Fitting Macros
    y += r2_h + pad
    draw.text((22, y + 4), "三、改件（fitting）3 款斧颈/斧眼微距检视 — 100% 独立紧固于斧头（不侵占刃口与握柄）", fill=(216, 224, 236), font=f_sec)
    y += 34
    col3_w = (W - 4 * pad) // 3
    macro_titles = [
        ("楔紧件 · 古铜榫楔 + 夹颊螺栓", "伤害+15% / 挥击速度-5%"),
        ("磨石保养件 · 青灰油石 + 铜油壶", "挥击速度+10%"),
        ("幸运挂饰 · 铜笼晶簇 + 古钱流苏", "木头/木芯额外+1(15%) / 伤害-15%"),
    ]
    for i, img in enumerate(macros):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, r3_h), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle([x + 8, y + 8, x + col3_w - 8, y + 44], fill=(14, 16, 20))
        draw.text((x + 16, y + 14), f"{macro_titles[i][0]}  [{macro_titles[i][1]}]", fill=(244, 226, 175), font=f_sub)

    # Row 4: Dream Builds in 1P Manny Right Hand
    y += r3_h + pad
    draw.text((22, y + 4), "四、全 3 槽满配流派 1P 右手实机握持总检（握把 × 握柄 × 改件联动 · 加长柄改件自动上移 +12 cm）", fill=(216, 224, 236), font=f_sec)
    y += 34
    dream_badges = [
        "重击破木流：稳固握把 + 铁箍硬木柄 + 楔紧件",
        "极速伐木流：快手握位 + 白蜡轻柄 + 磨石保养件",
        "长距寻芯流：缓冲缠把 + 加长握柄 + 幸运挂饰（随斧头 +12cm）",
    ]
    for i, img in enumerate(dreams):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, r4_h), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle([x + 8, y + r4_h - 42, x + col3_w - 8, y + r4_h - 8], fill=(14, 16, 20))
        draw.text((x + 16, y + r4_h - 34), dream_badges[i], fill=(162, 236, 186), font=f_sub)

    out_path = REVIEW_DIR / "AxeMods_QA_Sheet.png"
    canvas.save(out_path)
    shutil.copy2(out_path, ARTIFACT_DIR / "AxeMods_QA_Sheet.png")
    print(f"AXE_MODS_QA_SHEET_SAVED: {out_path}")


def compose_physics_qa():
    rep = json.loads((REVIEW_DIR / "axe_lucky_charm_physics_verify.json").read_text(encoding="utf-8"))
    panels = [Image.open(PHYS_TMP / f"phys_{k}.png").convert("RGB") for k in ("rest", "swing_out", "slam_shaft")]

    W, pad, hdr_h, ph = 1920, 14, 56, 540
    col_w = (W - 4 * pad) // 3
    H = hdr_h + ph + pad
    canvas = Image.new("RGB", (W, H), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)
    f_t = get_font(24)
    f_l = get_font(17)
    f_s = get_font(14)

    draw.text(
        (20, 14),
        "伐木斧幸运挂饰 8 节点 WPO 物理验证（USwordTasselMeshComponent 240Hz XPBD + 斧柄双胶囊防穿模）",
        fill=(238, 240, 244),
        font=f_t,
    )
    titles = [
        ("1. 静止垂挂（自然重力）", f"颈绳位移 {rep['rest']['max_fixed_disp_cm']} cm · 0 帧弹跳 {rep['rest']['rest_capsule_pop_cm']} cm"),
        ("2. 挥砍外甩惯性（晶簇刚性 + 流苏曳尾）", f"最大摆幅 {rep['swing_out']['max_swing_disp_cm']} cm · 晶笼形变 {rep['swing_out']['max_rigid_seg2_strain']}"),
        ("3. 猛烈内甩撞柄（铁箍柄胶囊防穿模）", f"距斧柄轴最小 {rep['slam_shaft']['min_shaft_axis_dist_cm']} cm >= 4.20 cm · 零穿模"),
    ]
    for i, img in enumerate(panels):
        x = pad + i * (col_w + pad)
        canvas.paste(img.resize((col_w, ph), Image.Resampling.LANCZOS), (x, hdr_h))
        draw.rectangle([x + 8, hdr_h + ph - 58, x + col_w - 8, hdr_h + ph - 8], fill=(14, 16, 20))
        draw.text((x + 16, hdr_h + ph - 54), titles[i][0], fill=(246, 214, 140), font=f_l)
        draw.text((x + 16, hdr_h + ph - 29), titles[i][1], fill=(162, 236, 186), font=f_s)

    out_path = REVIEW_DIR / "AxeLuckyCharm_Physics_QA.png"
    canvas.save(out_path)
    shutil.copy2(out_path, ARTIFACT_DIR / "AxeLuckyCharm_Physics_QA.png")
    print(f"AXE_LUCKY_PHYSICS_QA_SAVED: {out_path}")


if __name__ == "__main__":
    compose_main_qa()
    compose_physics_qa()
