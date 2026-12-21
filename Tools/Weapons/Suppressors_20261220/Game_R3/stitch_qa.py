"""Suppressors Game R3 | Generate UE 5.8 D3D12 SM6 QA batch & stitch live renders + macro muzzle-junction zoom crops.
Covers ALL 14 target weapons + special bodies across NT4-S (`true`), KESTREL-9K (`tactical_suppressor`), and Legendary VEX-30M Heavy (`vex_30m_heavy`).
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SHEET1 = [
    ('01_M4A1_NT4S.png',               'ue_m4a1',          'muzzle=true',                                             '01 M4A1 | NT4-S'),
    ('02_M4A1_KESTREL9K.png',          'ue_m4a1',          'muzzle=tactical_suppressor',                              '02 M4A1 | KESTREL-9K'),
    ('03_M4A1_VEX30M.png',             'ue_m4a1',          'muzzle=vex_30m_heavy',                                    '03 M4A1 | VEX-30M Heavy [LEG]'),
    ('04_M4A1_Frost_VEX30M.png',       'ue_m4a1',          'body=m4a1_frost_arcane_system,muzzle=vex_30m_heavy',      '04 M4A1 FrostArcane | VEX-30M Heavy'),
    ('05_AKM_NT4S.png',                'ue_akm',           'muzzle=true',                                             '05 AKM | NT4-S'),
    ('06_AKM_KESTREL9K.png',           'ue_akm',           'muzzle=tactical_suppressor',                              '06 AKM | KESTREL-9K'),
    ('07_AKM_VEX30M.png',              'ue_akm',           'muzzle=vex_30m_heavy',                                    '07 AKM | VEX-30M Heavy [LEG]'),
    ('08_AKM_RedRidge_VEX30M.png',     'ue_akm',           'body=iron_sturgeon_red_ridge,muzzle=vex_30m_heavy',       '08 AKM RedRidge | VEX-30M Heavy'),
    ('09_AKM_BlackFalcon_KESTREL.png', 'ue_akm',           'body=black_falcon_chassis,muzzle=tactical_suppressor',    '09 AKM BlackFalcon | KESTREL-9K'),
    ('10_QBZ191_NT4S.png',             'ue_qbz191',        'muzzle=true',                                             '10 QBZ-191 | NT4-S'),
    ('11_QBZ191_KESTREL9K.png',        'ue_qbz191',        'muzzle=tactical_suppressor',                              '11 QBZ-191 | KESTREL-9K'),
    ('12_QBZ191_VEX30M.png',           'ue_qbz191',        'muzzle=vex_30m_heavy',                                    '12 QBZ-191 | VEX-30M Heavy [LEG]'),
]

SHEET2 = [
    ('13_QBZ191_Obsidian_VEX30M.png',  'ue_qbz191',        'body=qbz191_obsidian_system,muzzle=vex_30m_heavy',        '13 QBZ-191 Obsidian | VEX-30M Heavy'),
    ('14_QBZ191_Argent_KESTREL.png',   'ue_qbz191',        'body=qbz191_argent_system,muzzle=tactical_suppressor',    '14 QBZ-191 Argent | KESTREL-9K'),
    ('15_M16A2_NT4S.png',              'ue_m16a2',         'muzzle=true',                                             '15 M16A2 | NT4-S'),
    ('16_M16A2_KESTREL9K.png',         'ue_m16a2',         'muzzle=tactical_suppressor',                              '16 M16A2 | KESTREL-9K'),
    ('17_M16A2_VEX30M.png',            'ue_m16a2',         'muzzle=vex_30m_heavy',                                    '17 M16A2 | VEX-30M Heavy [LEG]'),
    ('18_M16A2_Astral_VEX30M.png',     'ue_m16a2',         'body=m16a2_astral_orrery_system,muzzle=vex_30m_heavy',    '18 M16A2 AstralOrrery | VEX-30M Heavy'),
    ('19_A762_NT4S.png',               'ue_a762',          'muzzle=true',                                             '19 A762 | NT4-S'),
    ('20_A762_KESTREL9K.png',          'ue_a762',          'muzzle=tactical_suppressor',                              '20 A762 | KESTREL-9K'),
    ('21_A762_VEX30M.png',             'ue_a762',          'muzzle=vex_30m_heavy',                                    '21 A762 | VEX-30M Heavy [LEG]'),
    ('22_A762_EMRail_VEX30M.png',      'ue_a762',          'body=a762_em_rail_system,muzzle=vex_30m_heavy',           '22 A762 EMRail | VEX-30M Heavy'),
    ('23_HK416_NT4S.png',              'ue_hk416',         'muzzle=true',                                             '23 HK416 | NT4-S'),
    ('24_HK416_KESTREL9K.png',         'ue_hk416',         'muzzle=tactical_suppressor',                              '24 HK416 | KESTREL-9K'),
]

SHEET3 = [
    ('25_HK416_VEX30M.png',            'ue_hk416',         'muzzle=vex_30m_heavy',                                    '25 HK416 | VEX-30M Heavy [LEG]'),
    ('26_HK416_Hydraulic_VEX30M.png',  'ue_hk416',         'body=hk416_heavy_hydraulic_system,muzzle=vex_30m_heavy',  '26 HK416 HeavyHydraulic | VEX-30M Heavy'),
    ('27_ASH12_NT4S.png',              'ue_ash12',         'muzzle=true',                                             '27 ASH-12 | NT4-S'),
    ('28_ASH12_KESTREL9K.png',         'ue_ash12',         'muzzle=tactical_suppressor',                              '28 ASH-12 | KESTREL-9K'),
    ('29_ASH12_VEX30M.png',            'ue_ash12',         'muzzle=vex_30m_heavy',                                    '29 ASH-12 | VEX-30M Heavy [LEG]'),
    ('30_ASH12_Eclipse_VEX30M.png',    'ue_ash12',         'body=ash12_eclipse_x_system,muzzle=vex_30m_heavy',        '30 ASH-12 EclipseX | VEX-30M Heavy'),
    ('31_S12K_NT4S.png',               'ue_saiga12k',      'muzzle=true',                                             '31 Saiga-12K | NT4-S'),
    ('32_S12K_KESTREL9K.png',          'ue_saiga12k',      'muzzle=tactical_suppressor',                              '32 Saiga-12K | KESTREL-9K'),
    ('33_S12K_VEX30M.png',             'ue_saiga12k',      'muzzle=vex_30m_heavy',                                    '33 Saiga-12K | VEX-30M Heavy [LEG]'),
    ('34_SVD_NT4S.png',                'ue_svd',           'muzzle=true',                                             '34 SVD | NT4-S'),
    ('35_SVD_KESTREL9K.png',           'ue_svd',           'muzzle=tactical_suppressor',                              '35 SVD | KESTREL-9K'),
    ('36_SVD_VEX30M.png',              'ue_svd',           'muzzle=vex_30m_heavy',                                    '36 SVD | VEX-30M Heavy [LEG]'),
]

SHEET4 = [
    ('37_SVCh_NT4S.png',               'ue_svch',          'muzzle=true',                                             '37 SVCh | NT4-S'),
    ('38_SVCh_KESTREL9K.png',          'ue_svch',          'muzzle=tactical_suppressor',                              '38 SVCh | KESTREL-9K'),
    ('39_SVCh_VEX30M.png',             'ue_svch',          'muzzle=vex_30m_heavy',                                    '39 SVCh | VEX-30M Heavy [LEG]'),
    ('40_M24_NT4S.png',                'ue_m24',           'muzzle=true',                                             '40 M24 | NT4-S'),
    ('41_M24_KESTREL9K.png',           'ue_m24',           'muzzle=tactical_suppressor',                              '41 M24 | KESTREL-9K'),
    ('42_M24_VEX30M.png',              'ue_m24',           'muzzle=vex_30m_heavy',                                    '42 M24 | VEX-30M Heavy [LEG]'),
    ('43_M24_Adv_VEX30M.png',          'ue_m24',           'body=m24_advanced_action,muzzle=vex_30m_heavy',           '43 M24 AdvancedAction | VEX-30M Heavy'),
    ('44_M1911_NT4S.png',              'ue_m1911',         'muzzle=true',                                             '44 M1911 | NT4-S'),
    ('45_M1911_KESTREL9K.png',         'ue_m1911',         'muzzle=tactical_suppressor',                              '45 M1911 | KESTREL-9K'),
    ('46_M1911_VEX30M.png',            'ue_m1911',         'muzzle=vex_30m_heavy',                                    '46 M1911 | VEX-30M Heavy [LEG]'),
    ('47_G18_NT4S.png',                'ue_g18',           'muzzle=true',                                             '47 G18 | NT4-S'),
    ('48_G18_KESTREL9K.png',           'ue_g18',           'muzzle=tactical_suppressor',                              '48 G18 | KESTREL-9K'),
    ('49_G18_VEX30M.png',              'ue_g18',           'muzzle=vex_30m_heavy',                                    '49 G18 | VEX-30M Heavy [LEG]'),
    ('50_PitViper_NT4S.png',           'ue_pit_viper2011', 'muzzle=true',                                             '50 PitViper 2011 | NT4-S'),
    ('51_PitViper_KESTREL9K.png',      'ue_pit_viper2011', 'muzzle=tactical_suppressor',                              '51 PitViper 2011 | KESTREL-9K'),
    ('52_PitViper_VEX30M.png',         'ue_pit_viper2011', 'muzzle=vex_30m_heavy',                                    '52 PitViper 2011 | VEX-30M Heavy [LEG]'),
]

ALL_SHOTS = SHEET1 + SHEET2 + SHEET3 + SHEET4

def load_font(size):
    for p in ('C:/Windows/Fonts/consolab.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/segoeui.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def label_color(label):
    if 'VEX-30M' in label:
        return (255, 206, 110)  # Legendary champagne gold
    if 'KESTREL-9K' in label:
        return (130, 220, 255)  # Tactical cyan
    return (195, 225, 205)      # Mil-spec sage

def write_batch(raw_dir: Path, batch_txt: Path):
    raw_dir.mkdir(parents=True, exist_ok=True)
    lines = [f'{wid}|{(raw_dir / fname).as_posix()}|{parts}' for fname, wid, parts, _ in ALL_SHOTS]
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
        draw.text((x0 + 12, y0 + 6), label, fill=label_color(label), font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

def compose_muzzle_zoom(title, items, raw_dir: Path, out_path: Path, cols=4):
    """Crop tight macro zoom around the suppressor-to-barrel seating junction (left muzzle end in gunsmith studio)."""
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
    for idx, (fname, label) in enumerate(items):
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
                is_pistol = any(k in fname for k in ('M1911', 'G18', 'PitViper'))
                if is_pistol:
                    y_cut = int(im.height * 0.34)
                    sub_a = alpha[y_cut:, :]
                    sys_, sxs = np.where(sub_a)
                    xmin, xmax = (int(sxs.min()), int(sxs.max())) if len(sxs) > 50 else (int(xs.min()), int(xs.max()))
                    span_x = max(80, xmax - xmin)
                    cx = xmin + int(span_x * 0.34)
                    band = alpha[y_cut:, xmin:min(im.width, xmin + int(span_x * 0.50))]
                    by = np.where(band.any(axis=1))[0] + y_cut
                    crop_w = max(260, int(span_x * 0.58))
                else:
                    xmin, xmax = int(xs.min()), int(xs.max())
                    span_x = max(80, xmax - xmin)
                    # Suppressors are ~20% of total rifle length; center crop on barrel-to-suppressor junction (~18% from left tip)
                    cx = xmin + int(span_x * 0.19)
                    band = alpha[:, xmin:min(im.width, xmin + int(span_x * 0.36))]
                    by = np.where(band.any(axis=1))[0]
                    crop_w = max(260, int(span_x * 0.40))
                cy = int(by.mean()) if len(by) else int(ys.mean())
                crop_h = int(crop_w * (ch - 38) / (cw - 12))
                lx0 = max(0, min(im.width - crop_w, cx - crop_w // 2))
                ly0 = max(0, min(im.height - crop_h, cy - crop_h // 2))
                rgb = rgb.crop((lx0, ly0, min(im.width, lx0 + crop_w), min(im.height, ly0 + crop_h)))
            rgb = rgb.resize((cw - 12, ch - 38), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + 6, y0 + 34))
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 32], fill=(20, 24, 30))
        draw.text((x0 + 10, y0 + 6), label, fill=label_color(label), font=f_label)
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
        compose_sheet('Suppressors Game R3 (UE 5.8 D3D12 SM6) | Sheet 1/4: M4A1, AKM, QBZ-191', SHEET1, raw_dir, out_dir / 'SUP_Game_R3_D3D12_Sheet1.png', cols=3)
        compose_sheet('Suppressors Game R3 (UE 5.8 D3D12 SM6) | Sheet 2/4: QBZ-191, M16A2, A762, HK416', SHEET2, raw_dir, out_dir / 'SUP_Game_R3_D3D12_Sheet2.png', cols=3)
        compose_sheet('Suppressors Game R3 (UE 5.8 D3D12 SM6) | Sheet 3/4: HK416, ASH-12, Saiga-12K, SVD', SHEET3, raw_dir, out_dir / 'SUP_Game_R3_D3D12_Sheet3.png', cols=3)
        compose_sheet('Suppressors Game R3 (UE 5.8 D3D12 SM6) | Sheet 4/4: SVCh, M24, M1911, G18, PitViper 2011', SHEET4, raw_dir, out_dir / 'SUP_Game_R3_D3D12_Sheet4.png', cols=4)

        zoom1 = [
            ('01_M4A1_NT4S.png',               'M4A1 | NT4-S'),
            ('02_M4A1_KESTREL9K.png',          'M4A1 | KESTREL-9K'),
            ('03_M4A1_VEX30M.png',             'M4A1 | VEX-30M Heavy'),
            ('04_M4A1_Frost_VEX30M.png',       'M4A1 FrostArcane | VEX-30M'),
            ('05_AKM_NT4S.png',                'AKM | NT4-S'),
            ('07_AKM_VEX30M.png',              'AKM | VEX-30M Heavy'),
            ('08_AKM_RedRidge_VEX30M.png',     'AKM RedRidge | VEX-30M'),
            ('09_AKM_BlackFalcon_KESTREL.png', 'AKM BlackFalcon | KESTREL-9K'),
            ('10_QBZ191_NT4S.png',             'QBZ-191 | NT4-S'),
            ('12_QBZ191_VEX30M.png',           'QBZ-191 | VEX-30M Heavy'),
            ('13_QBZ191_Obsidian_VEX30M.png',  'QBZ-191 Obsidian | VEX-30M'),
            ('14_QBZ191_Argent_KESTREL.png',   'QBZ-191 Argent | KESTREL-9K'),
            ('17_M16A2_VEX30M.png',            'M16A2 | VEX-30M Heavy'),
            ('18_M16A2_Astral_VEX30M.png',     'M16A2 Astral | VEX-30M'),
            ('21_A762_VEX30M.png',             'A762 | VEX-30M Heavy'),
            ('22_A762_EMRail_VEX30M.png',      'A762 EMRail | VEX-30M'),
        ]
        zoom2 = [
            ('23_HK416_NT4S.png',              'HK416 | NT4-S'),
            ('25_HK416_VEX30M.png',            'HK416 | VEX-30M Heavy'),
            ('26_HK416_Hydraulic_VEX30M.png',  'HK416 Hydraulic | VEX-30M'),
            ('27_ASH12_NT4S.png',              'ASH-12 | NT4-S'),
            ('29_ASH12_VEX30M.png',            'ASH-12 | VEX-30M Heavy'),
            ('30_ASH12_Eclipse_VEX30M.png',    'ASH-12 Eclipse | VEX-30M'),
            ('31_S12K_NT4S.png',               'Saiga-12K | NT4-S'),
            ('33_S12K_VEX30M.png',             'Saiga-12K | VEX-30M Heavy'),
            ('36_SVD_VEX30M.png',              'SVD | VEX-30M Heavy'),
            ('39_SVCh_VEX30M.png',             'SVCh | VEX-30M Heavy'),
            ('40_M24_NT4S.png',                'M24 | NT4-S'),
            ('42_M24_VEX30M.png',              'M24 | VEX-30M Heavy'),
            ('43_M24_Adv_VEX30M.png',          'M24 AdvAction | VEX-30M'),
            ('46_M1911_VEX30M.png',            'M1911 | VEX-30M Heavy'),
            ('49_G18_VEX30M.png',              'G18 | VEX-30M Heavy'),
            ('52_PitViper_VEX30M.png',         'PitViper 2011 | VEX-30M'),
        ]
        compose_muzzle_zoom('Suppressors Game R3 Macro Muzzle-Junction Audit 1/2 | Assault Rifles (M4A1..A762)', zoom1, raw_dir, out_dir / 'SUP_Game_R3_D3D12_Zoom1_Rifles.png', cols=4)
        compose_muzzle_zoom('Suppressors Game R3 Macro Muzzle-Junction Audit 2/2 | HK416, ASH-12, S12K, Snipers & Pistols', zoom2, raw_dir, out_dir / 'SUP_Game_R3_D3D12_Zoom2_Others.png', cols=4)
        print('SUP_QA_STITCH_DONE')
