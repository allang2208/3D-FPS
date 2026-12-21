"""Generate UE 5.8 D3D12 SM6 QA batch file & stitch live renders + zoomed muzzle junction macro crops."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Complete 38-shot live D3D12 SM6 QA matrix covering ALL 14 target weapons + special bodies (both M7-3B & KRS-42!)
SHEET1 = [
    ('01_M4A1_M73B.png',              'ue_m4a1',          'muzzle=brake',                                            '01 M4A1 Factory | M7-3B'),
    ('02_M4A1_KRS42.png',             'ue_m4a1',          'muzzle=titanium_brake',                                   '02 M4A1 Factory | KRS-42'),
    ('03_M4A1_Frost_KRS42.png',       'ue_m4a1',          'body=m4a1_frost_arcane_system,muzzle=titanium_brake',     '03 M4A1 FrostArcane | KRS-42'),
    ('04_AKM_M73B.png',               'ue_akm',           'muzzle=brake',                                            '04 AKM Factory | M7-3B'),
    ('05_AKM_KRS42.png',              'ue_akm',           'muzzle=titanium_brake',                                   '05 AKM Factory | KRS-42'),
    ('06_AKM_RedRidge_M73B.png',      'ue_akm',           'body=iron_sturgeon_red_ridge,muzzle=brake',               '06 AKM RedRidge | M7-3B'),
    ('07_AKM_BlackFalcon_KRS42.png',  'ue_akm',           'body=black_falcon_chassis,muzzle=titanium_brake',         '07 AKM BlackFalcon | KRS-42'),
    ('08_QBZ191_M73B.png',            'ue_qbz191',        'muzzle=brake',                                            '08 QBZ-191 Factory | M7-3B'),
    ('09_QBZ191_KRS42.png',           'ue_qbz191',        'muzzle=titanium_brake',                                   '09 QBZ-191 Factory | KRS-42'),
    ('10_QBZ191_Obsidian_M73B.png',   'ue_qbz191',        'body=qbz191_obsidian_system,muzzle=brake',                '10 QBZ-191 Obsidian | M7-3B'),
    ('11_QBZ191_Argent_KRS42.png',    'ue_qbz191',        'body=qbz191_argent_system,muzzle=titanium_brake',         '11 QBZ-191 Argent | KRS-42'),
    ('12_M16A2_M73B.png',             'ue_m16a2',         'muzzle=brake',                                            '12 M16A2 Factory | M7-3B'),
]

SHEET2 = [
    ('13_M16A2_KRS42.png',            'ue_m16a2',         'muzzle=titanium_brake',                                   '13 M16A2 Factory | KRS-42'),
    ('14_M16A2_Astral_KRS42.png',     'ue_m16a2',         'body=m16a2_astral_orrery_system,muzzle=titanium_brake',   '14 M16A2 AstralOrrery | KRS-42'),
    ('15_A762_M73B.png',              'ue_a762',          'muzzle=brake',                                            '15 A762 Factory | M7-3B'),
    ('16_A762_KRS42.png',             'ue_a762',          'muzzle=titanium_brake',                                   '16 A762 Factory | KRS-42'),
    ('17_A762_EMRail_M73B.png',       'ue_a762',          'body=a762_em_rail_system,muzzle=brake',                   '17 A762 EMRail | M7-3B'),
    ('18_HK416_M73B.png',             'ue_hk416',         'muzzle=brake',                                            '18 HK416 Factory | M7-3B'),
    ('19_HK416_KRS42.png',            'ue_hk416',         'muzzle=titanium_brake',                                   '19 HK416 Factory | KRS-42 (NEW)'),
    ('20_HK416_Hydraulic_KRS42.png',  'ue_hk416',         'body=hk416_heavy_hydraulic_system,muzzle=titanium_brake', '20 HK416 HeavyHydraulic | KRS-42'),
    ('21_ASH12_M73B.png',             'ue_ash12',         'muzzle=brake',                                            '21 ASH-12 Factory | M7-3B (NEW)'),
    ('22_ASH12_KRS42.png',            'ue_ash12',         'muzzle=titanium_brake',                                   '22 ASH-12 Factory | KRS-42 (NEW)'),
    ('23_ASH12_Eclipse_M73B.png',     'ue_ash12',         'body=ash12_eclipse_x_system,muzzle=brake',                '23 ASH-12 EclipseX | M7-3B'),
    ('24_S12K_M73B.png',              'ue_saiga12k',      'muzzle=brake',                                            '24 Saiga-12K | M7-3B (NEW)'),
]

SHEET3 = [
    ('25_S12K_KRS42.png',             'ue_saiga12k',      'muzzle=titanium_brake',                                   '25 Saiga-12K | KRS-42 (NEW)'),
    ('26_SVD_M73B.png',               'ue_svd',           'muzzle=brake',                                            '26 SVD | M7-3B'),
    ('27_SVD_KRS42.png',              'ue_svd',           'muzzle=titanium_brake',                                   '27 SVD | KRS-42'),
    ('28_SVCh_M73B.png',              'ue_svch',          'muzzle=brake',                                            '28 SVCh | M7-3B'),
    ('29_SVCh_KRS42.png',             'ue_svch',          'muzzle=titanium_brake',                                   '29 SVCh | KRS-42'),
    ('30_M24_M73B.png',               'ue_m24',           'muzzle=brake',                                            '30 M24 Factory | M7-3B (NEW)'),
    ('31_M24_KRS42.png',              'ue_m24',           'muzzle=titanium_brake',                                   '31 M24 Factory | KRS-42 (NEW)'),
    ('32_M24_Adv_KRS42.png',          'ue_m24',           'body=m24_advanced_action,muzzle=titanium_brake',          '32 M24 AdvancedAction | KRS-42'),
    ('33_M1911_M73B.png',             'ue_m1911',         'muzzle=brake',                                            '33 M1911 | M7-3B'),
    ('34_M1911_KRS42.png',            'ue_m1911',         'muzzle=titanium_brake',                                   '34 M1911 | KRS-42 (NEW)'),
    ('35_G18_M73B.png',               'ue_g18',           'muzzle=brake',                                            '35 G18 | M7-3B'),
    ('36_G18_KRS42.png',              'ue_g18',           'muzzle=titanium_brake',                                   '36 G18 | KRS-42 (NEW)'),
    ('37_PitViper_M73B.png',          'ue_pit_viper2011', 'muzzle=brake',                                            '37 PitViper 2011 | M7-3B'),
    ('38_PitViper_KRS42.png',         'ue_pit_viper2011', 'muzzle=titanium_brake',                                   '38 PitViper 2011 | KRS-42 (NEW)'),
]

ALL_SHOTS = SHEET1 + SHEET2 + SHEET3

def load_font(size):
    for p in ('C:/Windows/Fonts/consolab.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/segoeui.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def write_batch(raw_dir: Path, batch_txt: Path):
    raw_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    for fname, wid, parts, _ in ALL_SHOTS:
        out_p = (raw_dir / fname).as_posix()
        lines.append(f'{wid}|{out_p}|{parts}')
    batch_txt.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'WROTE_BATCH {batch_txt} ({len(lines)} shots)')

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
        col = (255, 206, 110) if 'KRS-42' in label else (130, 220, 255)
        draw.text((x0 + 12, y0 + 6), label, fill=col, font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

def compose_muzzle_zoom(title, items, raw_dir: Path, out_path: Path, cols=4):
    """Auto-locate the muzzle tip side (rightmost non-transparent alpha pixels in gunsmith icon capture)
    and crop a tight macro zoom showing the barrel-to-brake seating junction cleanly!"""
    f_title = load_font(28)
    f_label = load_font(19)
    rows = (len(items) + cols - 1) // cols
    cw, ch = 640, 360
    pad, header = 12, 60
    W = pad + cols * (cw + pad)
    H = header + pad + rows * (ch + pad)
    canvas = Image.new('RGB', (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header], fill=(24, 28, 34))
    draw.text((20, 15), title, fill=(235, 242, 248), font=f_title)
    for idx, (fname, label, muzzle_side) in enumerate(items):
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
                span_x = max(80, xmax - xmin)
                # Muzzle occupies the rightmost ~28% (or leftmost if muzzle_side=='left')
                if muzzle_side == 'right':
                    cx = xmax - int(span_x * 0.11)
                    band = alpha[:, max(0, xmax - int(span_x * 0.22)):xmax + 1]
                else:
                    cx = xmin + int(span_x * 0.11)
                    band = alpha[:, xmin:min(im.width, xmin + int(span_x * 0.22))]
                # Ignore isolated floating pistol rail indicator near top of pistol icon renders
                if any(k in fname for k in ('M1911', 'G18', 'PitViper')):
                    # Re-find xmin/xmax in lower 65% of image where the actual pistol body & muzzle sit
                    y_cut = int(im.height * 0.36)
                    sub_a = alpha[y_cut:, :]
                    sys_, sxs = np.where(sub_a)
                    if len(sxs) > 50:
                        xmin, xmax = int(sxs.min()), int(sxs.max())
                        span_x = max(80, xmax - xmin)
                        cx = xmin + int(span_x * 0.16)
                        band = alpha[y_cut:, xmin:min(im.width, xmin + int(span_x * 0.28))]
                        by = np.where(band.any(axis=1))[0] + y_cut
                    else:
                        by = np.where(band.any(axis=1))[0]
                else:
                    by = np.where(band.any(axis=1))[0]
                cy = int(by.mean()) if len(by) else int(ys.mean())
                crop_w = max(220, int(span_x * 0.30))
                crop_h = int(crop_w * (ch - 38) / (cw - 12))
                lx0 = max(0, min(im.width - crop_w, cx - crop_w // 2))
                ly0 = max(0, min(im.height - crop_h, cy - crop_h // 2))
                rgb = rgb.crop((lx0, ly0, min(im.width, lx0 + crop_w), min(im.height, ly0 + crop_h)))
            rgb = rgb.resize((cw - 12, ch - 38), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + 6, y0 + 34))
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 32], fill=(20, 24, 30))
        col = (255, 206, 110) if 'KRS-42' in label else (130, 220, 255)
        draw.text((x0 + 10, y0 + 6), label, fill=col, font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

if __name__ == '__main__':
    mode = sys.argv[1]
    raw_dir = Path(sys.argv[2])
    if mode == 'batch':
        write_batch(raw_dir, Path(sys.argv[3]))
    elif mode == 'stitch':
        out_dir = Path(sys.argv[3])
        out_dir.mkdir(parents=True, exist_ok=True)
        compose_sheet('MuzzleBrakes Game R3 (UE 5.8 D3D12 SM6) | Sheet 1/3: M4A1, AKM, QBZ-191, M16A2', SHEET1, raw_dir, out_dir / 'MB_Game_R3_D3D12_Sheet1.png', cols=3)
        compose_sheet('MuzzleBrakes Game R3 (UE 5.8 D3D12 SM6) | Sheet 2/3: M16A2, A762, HK416, ASH-12, Saiga-12K', SHEET2, raw_dir, out_dir / 'MB_Game_R3_D3D12_Sheet2.png', cols=3)
        compose_sheet('MuzzleBrakes Game R3 (UE 5.8 D3D12 SM6) | Sheet 3/3: Saiga-12K, SVD, SVCh, M24, M1911, G18, PitViper 2011', SHEET3, raw_dir, out_dir / 'MB_Game_R3_D3D12_Sheet3.png', cols=3)
        zoom_items_1 = [
            ('01_M4A1_M73B.png',             'M4A1 | M7-3B',              'left'),
            ('02_M4A1_KRS42.png',            'M4A1 | KRS-42',             'left'),
            ('03_M4A1_Frost_KRS42.png',      'M4A1 FrostArcane | KRS-42', 'left'),
            ('04_AKM_M73B.png',              'AKM | M7-3B',               'left'),
            ('06_AKM_RedRidge_M73B.png',     'AKM RedRidge | M7-3B',      'left'),
            ('07_AKM_BlackFalcon_KRS42.png', 'AKM BlackFalcon | KRS-42',  'left'),
            ('08_QBZ191_M73B.png',           'QBZ-191 | M7-3B',           'left'),
            ('10_QBZ191_Obsidian_M73B.png',  'QBZ-191 Obsidian | M7-3B',  'left'),
            ('11_QBZ191_Argent_KRS42.png',   'QBZ-191 Argent | KRS-42',   'left'),
            ('12_M16A2_M73B.png',            'M16A2 | M7-3B',             'left'),
            ('14_M16A2_Astral_KRS42.png',    'M16A2 Astral | KRS-42',     'left'),
            ('15_A762_M73B.png',             'A762 | M7-3B',              'left'),
            ('17_A762_EMRail_M73B.png',      'A762 EMRail | M7-3B',       'left'),
            ('18_HK416_M73B.png',            'HK416 | M7-3B',             'left'),
            ('19_HK416_KRS42.png',           'HK416 | KRS-42',            'left'),
            ('20_HK416_Hydraulic_KRS42.png', 'HK416 Hydraulic | KRS-42',  'left'),
        ]
        zoom_items_2 = [
            ('21_ASH12_M73B.png',            'ASH-12 | M7-3B',            'left'),
            ('22_ASH12_KRS42.png',           'ASH-12 | KRS-42',           'left'),
            ('23_ASH12_Eclipse_M73B.png',    'ASH-12 EclipseX | M7-3B',   'left'),
            ('24_S12K_M73B.png',             'Saiga-12K | M7-3B',         'left'),
            ('25_S12K_KRS42.png',            'Saiga-12K | KRS-42',        'left'),
            ('26_SVD_M73B.png',              'SVD | M7-3B',               'left'),
            ('27_SVD_KRS42.png',             'SVD | KRS-42',              'left'),
            ('28_SVCh_M73B.png',             'SVCh | M7-3B',              'left'),
            ('29_SVCh_KRS42.png',            'SVCh | KRS-42',             'left'),
            ('30_M24_M73B.png',              'M24 | M7-3B',               'left'),
            ('31_M24_KRS42.png',             'M24 | KRS-42',              'left'),
            ('32_M24_Adv_KRS42.png',         'M24 Advanced | KRS-42',     'left'),
            ('33_M1911_M73B.png',            'M1911 | M7-3B',             'left'),
            ('34_M1911_KRS42.png',           'M1911 | KRS-42',            'left'),
            ('35_G18_M73B.png',              'G18 | M7-3B',               'left'),
            ('36_G18_KRS42.png',             'G18 | KRS-42',              'left'),
            ('37_PitViper_M73B.png',         'PitViper 2011 | M7-3B',     'left'),
            ('38_PitViper_KRS42.png',        'PitViper 2011 | KRS-42',    'left'),
        ]
        compose_muzzle_zoom('MuzzleBrakes Game R3 (UE 5.8 D3D12 SM6) | Macro Zoom 1/2: Assault Rifles', zoom_items_1, raw_dir, out_dir / 'MB_Game_R3_D3D12_Zoom1_Rifles.png', cols=4)
        compose_muzzle_zoom('MuzzleBrakes Game R3 (UE 5.8 D3D12 SM6) | Macro Zoom 2/2: ASH-12, S12K, Snipers & Pistols', zoom_items_2, raw_dir, out_dir / 'MB_Game_R3_D3D12_Zoom2_SnipersPistolsS12K.png', cols=4)
