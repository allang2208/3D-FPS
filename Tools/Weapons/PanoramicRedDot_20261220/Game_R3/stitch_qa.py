"""Panoramic Red Dot (RD-01) Full 21-Weapon Game R3 | UE 5.8 D3D12 SM6 QA Batch Generator & Optic Zoom Stitcher.
Covers ALL 21 panoramic_red_dot weapons (including S12K regression + 7 legendary bodies = 28 live D3D12 configurations!).
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SHEET1 = [
    ('01_M4A1.png',              'ue_m4a1',          'optic=panoramic_red_dot',                                       '01 M4A1 | RD-01 (Picatinny)'),
    ('02_M4A1_Energy.png',       'ue_m4a1',          'body=m4a1_energy_accelerator_system,optic=panoramic_red_dot',   '02 M4A1 Energy | RD-01'),
    ('03_AKM.png',               'ue_akm',           'optic=panoramic_red_dot',                                       '03 AKM | RD-01 (Bridge+Pic)'),
    ('04_AKM_RedRidge.png',      'ue_akm',           'body=iron_sturgeon_red_ridge,optic=panoramic_red_dot',          '04 AKM RedRidge | RD-01'),
    ('05_AKM_BlackFalcon.png',   'ue_akm',           'body=black_falcon_chassis,optic=panoramic_red_dot',             '05 AKM BlackFalcon | RD-01'),
    ('06_QBZ191.png',            'ue_qbz191',        'optic=panoramic_red_dot',                                       '06 QBZ-191 | RD-01'),
    ('07_QBZ191_Argent.png',     'ue_qbz191',        'body=qbz191_argent_chassis,optic=panoramic_red_dot',            '07 QBZ-191 Argent | RD-01'),
    ('08_HK416.png',             'ue_hk416',         'optic=panoramic_red_dot',                                       '08 HK416 | RD-01 (-5deg HK416)'),
    ('09_HK416_Hydraulic.png',   'ue_hk416',         'body=hk416_heavy_hydraulic_system,optic=panoramic_red_dot',     '09 HK416 Hydraulic | RD-01'),
    ('10_A762.png',              'ue_a762',          'optic=panoramic_red_dot',                                       '10 A762 | RD-01'),
    ('11_ASH12.png',             'ue_ash12',         'optic=panoramic_red_dot',                                       '11 ASH-12 | RD-01 (Shoe)'),
    ('12_ASH12_Eclipse.png',     'ue_ash12',         'body=ash12_eclipse_x_system,optic=panoramic_red_dot',           '12 ASH-12 Eclipse | RD-01'),
    ('13_M16A2.png',             'ue_m16a2',         'optic=panoramic_red_dot',                                       '13 M16A2 | RD-01 (CarryHandle)'),
    ('14_M16A2_Dawn.png',        'ue_m16a2',         'body=m16a2_dawn_verdict_system,optic=panoramic_red_dot',        '14 M16A2 Dawn | RD-01'),
]

SHEET2 = [
    ('15_SVD.png',               'ue_svd',           'optic=panoramic_red_dot',                                       '15 SVD | RD-01 (Bridge)'),
    ('16_SVCh.png',              'ue_svch',          'optic=panoramic_red_dot',                                       '16 SVCh | RD-01'),
    ('17_M24.png',               'ue_m24',           'optic=panoramic_red_dot',                                       '17 M24 | RD-01'),
    ('18_M24_Adv.png',           'ue_m24',           'body=m24_advanced_action_chassis,optic=panoramic_red_dot',      '18 M24 Advanced | RD-01'),
    ('19_M249.png',              'ue_m249',          'optic=panoramic_red_dot',                                       '19 M249 | RD-01'),
    ('20_PKM.png',               'ue_pkm_lowpoly',   'optic=panoramic_red_dot',                                       '20 PKM | RD-01 (CoverRail)'),
    ('21_LMG201.png',            'ue_lmg201',        'optic=panoramic_red_dot',                                       '21 LMG201 | RD-01'),
    ('22_Super90.png',           'ue_super90',       'optic=panoramic_red_dot',                                       '22 Super 90 | RD-01'),
    ('23_M870.png',              'ue_m870',          'optic=panoramic_red_dot',                                       '23 M870 | RD-01'),
    ('24_Saiga12K.png',          'ue_saiga12k',      'optic=panoramic_red_dot',                                       '24 Saiga-12K | RD-01 (S12K R3)'),
    ('25_M1911.png',             'ue_m1911',         'optic=panoramic_red_dot',                                       '25 M1911 | RD-01 (0.62x Slide)'),
    ('26_G18.png',               'ue_g18',           'optic=panoramic_red_dot',                                       '26 G18 | RD-01 (0.62x Slide)'),
    ('27_PitViper2011.png',      'ue_pit_viper2011', 'optic=panoramic_red_dot',                                       '27 PitViper | RD-01 (0.62x -3.4mm)'),
    ('28_DanWesson715.png',      'ue_dan_wesson715', 'optic=panoramic_red_dot',                                       '28 DW715 | RD-01 (0.62x Rib)'),
    ('29_RSH12.png',             'ue_rsh12',         'optic=panoramic_red_dot',                                       '29 RSh-12 | RD-01 (0.78x AimFix)'),
]

ALL_SHOTS = SHEET1 + SHEET2

def load_font(size):
    for p in ('C:/Windows/Fonts/consolab.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/segoeui.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def batch_lines(raw_dir: Path):
    raw_dir.mkdir(parents=True, exist_ok=True)
    return [f'{wid}|{(raw_dir / fname).as_posix()}|{parts}' for fname, wid, parts, _ in ALL_SHOTS]

def compose_sheet(title, items, raw_dir: Path, out_path: Path, cols=3):
    f_title = load_font(28)
    f_label = load_font(20)
    rows = (len(items) + cols - 1) // cols
    cw, ch = 880, 400
    pad, header = 14, 62
    W = pad + cols * (cw + pad)
    H = header + pad + rows * (ch + pad)
    canvas = Image.new('RGB', (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header], fill=(24, 28, 34))
    draw.text((22, 16), title, fill=(235, 242, 248), font=f_title)
    for idx, (fname, _, _, label) in enumerate(items):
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
            tw, th = cw - 14, ch - 42
            scale = min(tw / rgb.width, th / rgb.height)
            nw, nh = max(1, int(rgb.width * scale)), max(1, int(rgb.height * scale))
            rgb = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + (cw - nw) // 2, y0 + 36 + (th - nh) // 2))
        else:
            draw.text((x0 + 24, y0 + ch // 2), f'MISSING: {fname}', fill=(255, 90, 90), font=f_label)
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 34], fill=(20, 24, 30))
        draw.text((x0 + 12, y0 + 6), label, fill=(145, 220, 255), font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

def compose_optic_zoom(title, items, raw_dir: Path, out_path: Path, cols=4):
    """Tight macro zoom centered on the upper receiver rail-to-RD-01 optic mount & lens for every weapon."""
    f_title = load_font(28)
    f_label = load_font(18)
    rows = (len(items) + cols - 1) // cols
    cw, ch = 640, 380
    pad, header = 12, 60
    W = pad + cols * (cw + pad)
    H = header + pad + rows * (ch + pad)
    canvas = Image.new('RGB', (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header], fill=(24, 28, 34))
    draw.text((20, 15), title, fill=(235, 242, 248), font=f_title)

    X_FRAC = {
        'M1911': 0.66, 'G18': 0.72, 'PitViper': 0.72, 'DanWesson': 0.50, 'RSH12': 0.54,
        'ASH12': 0.56, 'QBZ191': 0.56, 'M16A2': 0.56, 'M24': 0.55, 'SVD': 0.62,
        'SVCh': 0.58, 'M249': 0.58, 'PKM': 0.62, 'LMG201': 0.58, 'Super90': 0.58,
        'M870': 0.56, 'Saiga12K': 0.56,
    }

    for idx, (fname, _, _, label) in enumerate(items):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cw + pad)
        y0 = header + pad + r * (ch + pad)
        draw.rectangle([x0, y0, x0 + cw, y0 + ch], fill=(28, 32, 38), outline=(58, 66, 78), width=2)
        p = raw_dir / fname
        if p.exists():
            im = Image.open(p).convert('RGBA')
            arr = np.array(im)
            alpha = arr[:, :, 3] > 20
            ys, xs = np.where(alpha)
            bg = Image.new('RGBA', im.size, (34, 38, 46, 255))
            bg.alpha_composite(im)
            rgb = bg.convert('RGB')
            if len(xs) > 50:
                xmin, xmax = int(xs.min()), int(xs.max())
                span_x = max(120, xmax - xmin)
                xf = 0.56
                for k, v in X_FRAC.items():
                    if k in fname:
                        xf = v; break
                cx = xmin + int(span_x * xf)
                bx0, bx1 = max(0, cx - int(span_x * 0.14)), min(im.width, cx + int(span_x * 0.14))
                band = alpha[:, bx0:bx1]
                by = np.where(band.any(axis=1))[0]
                # Focus near the TOP edge of the receiver silhouette where the optic sits!
                cy = int(by.min() + (by.max() - by.min()) * 0.24) if len(by) else int(ys.min() + (ys.max() - ys.min()) * 0.25)
                is_pistol = any(k in fname for k in ('M1911', 'G18', 'PitViper', 'DanWesson', 'RSH12'))
                crop_w = max(240, int(span_x * (0.64 if is_pistol else 0.34)))
                crop_h = int(crop_w * (ch - 38) / (cw - 12))
                lx0 = max(0, min(im.width - crop_w, cx - crop_w // 2))
                ly0 = max(0, min(im.height - crop_h, cy - crop_h // 2))
                rgb = rgb.crop((lx0, ly0, min(im.width, lx0 + crop_w), min(im.height, ly0 + crop_h)))
            rgb = rgb.resize((cw - 12, ch - 38), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + 6, y0 + 34))
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 32], fill=(20, 24, 30))
        draw.text((x0 + 10, y0 + 6), label, fill=(255, 165, 140), font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

if __name__ == '__main__':
    mode = sys.argv[1]
    raw_dir = Path(sys.argv[2])
    if mode == 'batch':
        bt = Path(sys.argv[3])
        lines = batch_lines(raw_dir)
        bt.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        print(f'WROTE_RD01_BATCH {bt} ({len(lines)} shots)')
    elif mode == 'stitch':
        out_dir = Path(sys.argv[3])
        out_dir.mkdir(parents=True, exist_ok=True)
        compose_sheet('RD-01 Panoramic Red Dot Game R3 (UE 5.8 D3D12) | Sheet 1/2: Assault Rifles & Legendary Bodies', SHEET1, raw_dir, out_dir / 'RD01_Game_R3_D3D12_Sheet1.png', cols=3)
        compose_sheet('RD-01 Panoramic Red Dot Game R3 (UE 5.8 D3D12) | Sheet 2/2: Snipers, LMGs, Shotguns & All 5 Pistols', SHEET2, raw_dir, out_dir / 'RD01_Game_R3_D3D12_Sheet2.png', cols=3)
        compose_optic_zoom('RD-01 Upper-Rail & Lens Macro Audit 1/2 (M4A1..M16A2)', SHEET1, raw_dir, out_dir / 'RD01_Game_R3_D3D12_Zoom1_Rifles.png', cols=4)
        compose_optic_zoom('RD-01 Upper-Rail & Lens Macro Audit 2/2 (SVD..RSh-12)', SHEET2, raw_dir, out_dir / 'RD01_Game_R3_D3D12_Zoom2_Others.png', cols=4)
        print('RD01_QA_STITCH_DONE')
