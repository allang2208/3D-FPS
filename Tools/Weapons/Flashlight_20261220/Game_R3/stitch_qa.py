"""Stitch D3D12 SM6 FL-01 Game R3 QA renders into two labeled 5x3 contact sheets."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

raw_dir = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
out_dir.mkdir(parents=True, exist_ok=True)

def load_font(size):
    for p in ('C:/Windows/Fonts/consolab.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/segoeui.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

f_title = load_font(30)
f_label = load_font(22)

def make_sheet(title, items, out_path):
    cols, rows = 3, 5
    cw, ch = 960, 440
    pad, header = 16, 68
    W = pad + cols * (cw + pad)
    H = header + pad + rows * (ch + pad)
    canvas = Image.new('RGB', (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header], fill=(24, 28, 34))
    draw.text((24, 18), title, fill=(235, 242, 248), font=f_title)
    for idx, (fname, label) in enumerate(items):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cw + pad)
        y0 = header + pad + r * (ch + pad)
        draw.rectangle([x0, y0, x0 + cw, y0 + ch], fill=(28, 32, 38), outline=(58, 66, 78), width=2)
        p = raw_dir / fname
        if p.exists():
            im = Image.open(p).convert('RGBA')
            bg = Image.new('RGBA', im.size, (32, 36, 44, 255))
            bg.alpha_composite(im)
            rgb = bg.convert('RGB')
            # Fit inside cell preserving aspect ratio
            tw, th = cw - 16, ch - 46
            scale = min(tw / rgb.width, th / rgb.height)
            nw, nh = max(1, int(rgb.width * scale)), max(1, int(rgb.height * scale))
            rgb = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
            ox = x0 + (cw - nw) // 2
            oy = y0 + 38 + (th - nh) // 2
            canvas.paste(rgb, (ox, oy))
        else:
            draw.text((x0 + 24, y0 + ch // 2), f'MISSING: {fname}', fill=(255, 90, 90), font=f_label)
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 36], fill=(20, 24, 30))
        draw.text((x0 + 12, y0 + 7), label, fill=(130, 220, 255), font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

sheet1 = [
    ('01_M4A1_Factory.png', '01  M4A1 Factory (Direct Std)'),
    ('02_M4A1_FrostArcane.png', '02  M4A1 FrostArcane (Direct Std)'),
    ('03_M4A1_EnergyAccel.png', '03  M4A1 EnergyAccelerator (Direct Std)'),
    ('04_HK416_Factory_Dual.png', '04  HK416 Factory Dual (Direct Std, 5deg)'),
    ('05_HK416_SilentHunter.png', '05  HK416 SilentHunter (Direct Std)'),
    ('06_HK416_HeavyHydraulic.png', '06  HK416 HeavyHydraulic (Direct Std)'),
    ('07_QBZ191_Factory_Dual.png', '07  QBZ-191 Factory Dual (Direct Std)'),
    ('08_QBZ191_Obsidian_Dual.png', '08  QBZ-191 Obsidian Dual (Direct Std)'),
    ('09_QBZ191_Argent.png', '09  QBZ-191 Argent (Direct Std)'),
    ('10_A762_Factory_Dual.png', '10  A762 Factory Dual (Direct Std)'),
    ('11_A762_EMRail_Dual.png', '11  A762 EMRail Dual (Direct A762EM_1/2)'),
    ('12_A762_Amethyst.png', '12  A762 Amethyst (Direct Std)'),
    ('13_ASH12_Factory_Dual.png', '13  ASH-12 Factory Dual (Direct Std)'),
    ('14_ASH12_EclipseX_Dual.png', '14  ASH-12 EclipseX Dual (Direct Std)'),
    ('15_ASH12_RoseLine_Dual.png', '15  ASH-12 RoseLine Dual (Std + ASH12Under)'),
]
sheet2 = [
    ('16_AKM_BlackFalcon_Dual.png', '16  AKM BlackFalcon Dual (Fitted)'),
    ('17_M16A2_Factory.png', '17  M16A2 Factory (Fitted)'),
    ('18_SVD_Dual.png', '18  SVD Dual (Fitted)'),
    ('19_SVCh_Dual.png', '19  SVCh Dual (Fitted + Slot2 Pivot Fix)'),
    ('20_M24_Advanced.png', '20  M24 Advanced Action (Fitted)'),
    ('21_Saiga12K_Dual.png', '21  Saiga-12K Dual (Fitted)'),
    ('22_Super90.png', '22  Super90 (Fitted)'),
    ('23_M870.png', '23  M870 (Fitted)'),
    ('24_PKM_Dual.png', '24  PKM Dual (Fitted)'),
    ('25_LMG201_Dual.png', '25  LMG201 Dual (Fitted)'),
    ('26_M1911.png', '26  M1911 (Fitted)'),
    ('27_G18.png', '27  G18 (Fitted)'),
    ('28_PitViper2011.png', '28  PitViper 2011 (Fitted)'),
    ('29_DanWesson715_Poly.png', '29  DanWesson 715 (Fitted + Polymer715)'),
    ('30_RSH12.png', '30  RSH-12 (Fitted)'),
]
make_sheet('FL-01 Game R3 — UE 5.8 D3D12 SM6 Live QA | Sheet 1/2: 5 Hero Rifles / 15 DirectFit Bodies', sheet1, out_dir / 'FL01_Game_R3_D3D12_Sheet1_DirectFit.png')
make_sheet('FL-01 Game R3 — UE 5.8 D3D12 SM6 Live QA | Sheet 2/2: 15 Fitted Weapons (Rifles / Shotguns / LMGs / Pistols)', sheet2, out_dir / 'FL01_Game_R3_D3D12_Sheet2_Fitted.png')
