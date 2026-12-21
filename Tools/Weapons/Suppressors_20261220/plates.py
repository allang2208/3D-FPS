"""Compose the 4 studio review plates for Suppressors Concept R1 (NT4-S, KESTREL-9K, VEX-30M)."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

work_dir = Path(sys.argv[1]).resolve()
out_dir = Path(sys.argv[2]).resolve()
out_dir.mkdir(parents=True, exist_ok=True)

def load_font(size, bold=True):
    cands = (
        ['C:/Windows/Fonts/msyhbd.ttc', 'C:/Windows/Fonts/simhei.ttf', 'C:/Windows/Fonts/arialbd.ttf']
        if bold else
        ['C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/consola.ttf', 'C:/Windows/Fonts/segoeui.ttf']
    )
    for p in cands:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

F_H1 = load_font(34, True)
F_H2 = load_font(22, True)
F_SM = load_font(18, False)
F_TAG = load_font(20, True)

BG = (15, 18, 22)
PANEL = (23, 27, 33)
BORDER = (54, 62, 74)
TXT = (236, 242, 248)
SUB = (152, 166, 184)
ACC_BLUE = (118, 206, 255)
ACC_GOLD = (255, 202, 108)
ACC_RED = (240, 106, 106)

def header_bar(draw, W, title, subtitle):
    draw.rectangle([0, 0, W, 92], fill=(20, 24, 30))
    draw.line([(0, 92), (W, 92)], fill=(64, 74, 88), width=2)
    draw.text((28, 16), title, fill=TXT, font=F_H1)
    draw.text((28, 58), subtitle, fill=SUB, font=F_SM)

def paste_fit(canvas, draw, img_path, box, label=None, label_col=ACC_BLUE, sub_label=None):
    x0, y0, x1, y1 = box
    draw.rectangle([x0, y0, x1, y1], fill=PANEL, outline=BORDER, width=2)
    top_pad = 40 if label else 4
    im = Image.open(img_path).convert('RGB')
    tw, th = (x1 - x0) - 8, (y1 - y0) - top_pad - 6
    s = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(im.width * s)), max(1, int(im.height * s))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas.paste(im, (x0 + ((x1 - x0) - nw) // 2, y0 + top_pad + (th - nh) // 2))
    if label:
        draw.rectangle([x0 + 2, y0 + 2, x1 - 2, y0 + 38], fill=(18, 22, 27))
        draw.text((x0 + 14, y0 + 8), label, fill=label_col, font=F_TAG)
        if sub_label:
            w_sub = draw.textlength(sub_label, font=F_SM)
            draw.text((x1 - 14 - w_sub, y0 + 10), sub_label, fill=SUB, font=F_SM)

# 1) SUP_01_Hero_Trio.png (2400 x 1460)
W, H = 2400, 1460
c1 = Image.new('RGB', (W, H), BG)
d1 = ImageDraw.Draw(c1)
header_bar(
    d1, W,
    '通用消音器三阶外观升级 · Concept R1（NT4-S / KESTREL-9K / VEX-30M）',
    'FPSGAME 工业切角字库 + 阶梯机械结构 · 左起：NT4-S（消音器） · KESTREL-9K（战术消音器） · VEX-30M（多口径消音器 · Special）',
)
paste_fit(c1, d1, work_dir / 'hero_front_trio.png', (24, 112, 2376, 860),
          '前左 3/4 主视觉（Muzzle-End Hero Trio）', ACC_BLUE, 'NT4-S 6齿防闪冠 · KESTREL-9K 3D斜纹 · VEX-30M 12孔烤钛开放口')
paste_fit(c1, d1, work_dir / 'hero_rear_trio.png', (24, 880, 1620, 1436),
          '后左 3/4 尾部接口总览（Rear Mounts & QD Interfaces）', ACC_GOLD, '六角锁座 / 弹簧快拆拨片 / 香槟金 HUB 贴合接环')

# Right-bottom spec summary card
sx0, sy0, sx1, sy1 = 1640, 880, 2376, 1436
d1.rectangle([sx0, sy0, sx1, sy1], fill=PANEL, outline=BORDER, width=2)
d1.rectangle([sx0 + 2, sy0 + 2, sx1 - 2, sy0 + 42], fill=(18, 22, 27))
d1.text((sx0 + 16, sy0 + 10), '三阶定位与核心结构规格', fill=TXT, font=F_TAG)
specs = [
    ('1. NT4-S  [消音器 · suppressor]', ACC_BLUE, [
        '尺寸：191.0 × Ø41.0 mm（延伸 18.6 cm）',
        '特征：氮化钢全焊肋筒身 + 5道激光焊筋 + 6齿防闪冠',
        '尾座：24mm 六角扳手座 + 棘轮环 + 不锈钢锁定卡扣',
    ]),
    ('2. KESTREL-9K  [战术消音器 · tactical_suppressor]', (150, 235, 190), [
        '尺寸：190.2 × Ø37.6 mm（延伸 18.62 cm）',
        '特征：前后段 3D 精细双螺旋斜纹 + 三段枪灰稳固箍',
        '尾座：24齿波纹快拆领 + 亮钢弹簧锁舌 + 暗红解锁标',
    ]),
    ('3. VEX-30M  [多口径消音器 · Special 特殊件]', ACC_GOLD, [
        '尺寸：195.5 × Ø39.2 mm（延伸 19.35 cm）',
        '特征：Ti-6Al-4V 八切面钛骨 + DLC 镂空散热装甲 + TiN 嵌条',
        '管口/尾环：12孔 Flow-Through 烤钛开放口 + 金色 HUB 接环',
    ]),
]
yy = sy0 + 58
for head, col, bullets in specs:
    d1.text((sx0 + 18, yy), head, fill=col, font=F_H2)
    yy += 32
    for b in bullets:
        d1.text((sx0 + 26, yy), '• ' + b, fill=TXT, font=F_SM)
        yy += 27
    yy += 16
c1.save(out_dir / 'SUP_01_Hero_Trio.png')

# 2) SUP_02_Orthographic.png (2400 x 1540)
W2, H2 = 2400, 1540
c2 = Image.new('RGB', (W2, H2), BG)
d2 = ImageDraw.Draw(c2)
header_bar(
    d2, W2,
    '正交工程三视图（侧视轮廓 · 顶视结构 · 膛口正视）',
    '精确锁定旧版轴向延伸（186.0 / 186.2 / 193.5 mm），优化纤细战术外径避免遮挡机械/光学瞄准线',
)
rows_ortho = [
    ('nt', 'NT4-S  消音器（191.0 × Ø41.0 mm · 6齿防闪冠）', ACC_BLUE),
    ('ks', 'KESTREL-9K  战术消音器（190.2 × Ø37.6 mm · 3D斜纹 + 4瓣旋流口）', (150, 235, 190)),
    ('vx', 'VEX-30M  多口径消音器 Special（195.5 × Ø39.2 mm · 12孔烤钛开放口）', ACC_GOLD),
]
for idx, (tag, title, col) in enumerate(rows_ortho):
    y0 = 112 + idx * 468
    y1 = y0 + 450
    paste_fit(c2, d2, work_dir / f'ortho_{tag}_side.png',  (24,   y0, 1020, y1), f'{title} — 左侧正交', col)
    paste_fit(c2, d2, work_dir / f'ortho_{tag}_top.png',   (1036, y0, 1930, y1), '顶视（12点钟方向）', SUB)
    paste_fit(c2, d2, work_dir / f'ortho_{tag}_front.png', (1946, y0, 2376, y1), '管口正视', col)
c2.save(out_dir / 'SUP_02_Orthographic.png')

# 3) SUP_03_Legacy_Comparison.png (2400 x 1060)
W3, H3 = 2400, 1060
c3 = Image.new('RGB', (W3, H3), BG)
d3 = ImageDraw.Draw(c3)
header_bar(
    d3, W3,
    '新旧同机位 1:1 实寸对照（上：升级方案 Concept R1  vs  下：现役旧版 UE 资产）',
    '所有旧版模型直接从 UE 5.8 导出（SM_M4_suppressor / SM_TacticalSuppressor / SM_Common_multi_caliber_suppressor）同机位并排对比',
)
cmp_items = [
    ('nt', '消音器：NT4-S（上） vs 旧版（下）', 'Ø48→Ø41mm 精悍不挡视线，补齐焊筋/六角座/防闪冠', ACC_BLUE),
    ('ks', '战术消音器：KESTREL-9K（上） vs 旧版（下）', '真实 3D 双螺旋斜纹 + 弹簧快拆领 + 切角工业铭牌', (150, 235, 190)),
    ('vx', '多口径消音器：VEX-30M（上） vs 旧版（下）', '告别复用 HK416 素筒！钛/DLC双色装甲 + 开放式烤钛管口', ACC_GOLD),
]
for i, (tag, lab, sub, col) in enumerate(cmp_items):
    x0 = 24 + i * 790
    x1 = x0 + 772
    paste_fit(c3, d3, work_dir / f'cmp_{tag}.png', (x0, 112, x1, 960), lab, col)
    d3.rectangle([x0, 968, x1, 1036], fill=PANEL, outline=BORDER, width=1)
    d3.text((x0 + 14, 990), sub, fill=TXT, font=F_SM)
c3.save(out_dir / 'SUP_03_Legacy_Comparison.png')

# 4) SUP_04_Macro_Details.png (2400 x 1480)
W4, H4 = 2400, 1480
c4 = Image.new('RGB', (W4, H4), BG)
d4 = ImageDraw.Draw(c4)
header_bar(
    d4, W4,
    '核心工艺与工业字微距特写（Macro Craftsmanship Inspection）',
    '4 组近景特写核验焊缝凸筋、3D 精细斜纹、12 孔 Flow-Through 烤钛开放口、香槟金 HUB 尾环及切角工业字',
)
paste_fit(c4, d4, work_dir / 'macro_a_nt4s.png',       (24,   112, 1192, 782), 'A · NT4-S：6齿防闪端盖 + 焊筋 + 铭牌刻字', ACC_BLUE)
paste_fit(c4, d4, work_dir / 'macro_b_ks9k.png',       (1208, 112, 2376, 782), 'B · KESTREL-9K：3D 双螺旋斜纹 + 弹簧快拆拨片', (150, 235, 190))
paste_fit(c4, d4, work_dir / 'macro_c_vx30_front.png', (24,   798, 1192, 1456), 'C · VEX-30M：12孔 Flow-Through 开放管口 + 烤钛导流涡旋', ACC_GOLD)
paste_fit(c4, d4, work_dir / 'macro_d_vx30_rear.png',  (1208, 798, 2376, 1456), 'D · VEX-30M：香槟金 HUB 接环 + 45°钛面工业刻字', ACC_GOLD)
c4.save(out_dir / 'SUP_04_Macro_Details.png')

print('SUP_4_PLATES_DONE ->', out_dir, flush=True)
