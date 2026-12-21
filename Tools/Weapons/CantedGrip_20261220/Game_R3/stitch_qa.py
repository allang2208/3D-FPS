"""Canted Foregrip (KAG-45M) Game R3 | UE 5.8 D3D12 SM6 QA Batch Generator & Underbarrel Zoom Stitcher.
Covers ALL 16 supported weapons + ALL 8 special-mount legendary bodies (24 live D3D12 configurations, covering all 19 SM_KAG45M_* meshes!).
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SHEET1 = [
    ('01_M4A1.png',              'ue_m4a1',        'underbarrel=canted_foregrip',                                            '01 M4A1 | KAG-45M (M4)'),
    ('02_M4A1_Energy.png',       'ue_m4a1',        'body=m4a1_energy_accelerator_system,underbarrel=canted_foregrip',        '02 M4A1 Energy | KAG-45M'),
    ('03_AKM.png',               'ue_akm',         'underbarrel=canted_foregrip',                                            '03 AKM | KAG-45M (AKM)'),
    ('04_AKM_RedRidge.png',      'ue_akm',         'body=iron_sturgeon_red_ridge,underbarrel=canted_foregrip',               '04 AKM RedRidge | KAG-45M'),
    ('05_AKM_BlackFalcon.png',   'ue_akm',         'body=black_falcon_chassis,underbarrel=canted_foregrip',                  '05 AKM BlackFalcon | KAG-45M (BF)'),
    ('06_QBZ191.png',            'ue_qbz191',      'underbarrel=canted_foregrip',                                            '06 QBZ-191 | KAG-45M (M4)'),
    ('07_HK416.png',             'ue_hk416',       'underbarrel=canted_foregrip',                                            '07 HK416 | KAG-45M (HK416)'),
    ('08_HK416_Hydraulic.png',   'ue_hk416',       'body=hk416_heavy_hydraulic_system,underbarrel=canted_foregrip',          '08 HK416 Hydraulic | KAG-45M'),
    ('09_A762.png',              'ue_a762',        'underbarrel=canted_foregrip',                                            '09 A762 | KAG-45M (A762)'),
    ('10_ASH12.png',             'ue_ash12',       'underbarrel=canted_foregrip',                                            '10 ASH-12 | KAG-45M (ASH12)'),
    ('11_ASH12_Eclipse.png',     'ue_ash12',       'body=ash12_eclipse_x_system,underbarrel=canted_foregrip',                '11 ASH-12 Eclipse | KAG-45M (G1)'),
    ('12_ASH12_Roseline.png',    'ue_ash12',       'body=ash12_roseline_system,underbarrel=canted_foregrip',                 '12 ASH-12 Roseline | KAG-45M (G2)'),
]

SHEET2 = [
    ('13_M16A2.png',             'ue_m16a2',       'underbarrel=canted_foregrip',                                            '13 M16A2 | KAG-45M (R3_0)'),
    ('14_M16A2_Dawn.png',        'ue_m16a2',       'body=m16a2_dawn_verdict_system,underbarrel=canted_foregrip',             '14 M16A2 DawnVerdict | KAG-45M (R3_1)'),
    ('15_M16A2_Astral.png',      'ue_m16a2',       'body=m16a2_astral_orrery_system,underbarrel=canted_foregrip',            '15 M16A2 AstralOrrery | KAG-45M (R3_2)'),
    ('16_SVD.png',               'ue_svd',         'underbarrel=canted_foregrip',                                            '16 SVD | KAG-45M (SVD)'),
    ('17_SVCh.png',              'ue_svch',        'underbarrel=canted_foregrip',                                            '17 SVCh | KAG-45M (SVD)'),
    ('18_M249.png',              'ue_m249',        'underbarrel=canted_foregrip',                                            '18 M249 | KAG-45M (M249)'),
    ('19_PKM.png',               'ue_pkm_lowpoly', 'underbarrel=canted_foregrip',                                            '19 PKM | KAG-45M (PKM)'),
    ('20_LMG201.png',            'ue_lmg201',      'underbarrel=canted_foregrip',                                            '20 LMG201 | KAG-45M (LMG201)'),
    ('21_Super90.png',           'ue_super90',     'underbarrel=canted_foregrip',                                            '21 Super 90 | KAG-45M (Super90)'),
    ('22_M870.png',              'ue_m870',        'underbarrel=canted_foregrip',                                            '22 M870 | KAG-45M (M870)'),
    ('23_Saiga12K.png',          'ue_saiga12k',    'underbarrel=canted_foregrip',                                            '23 Saiga-12K | KAG-45M (Saiga12K)'),
    ('24_RSH12.png',             'ue_rsh12',       'underbarrel=canted_foregrip',                                            '24 RSh-12 | KAG-45M (RSH12)'),
]

ALL_SHOTS = SHEET1 + SHEET2

def load_font(size):
    for p in ('C:/Windows/Fonts/consolab.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/segoeui.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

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
        draw.text((x0 + 12, y0 + 6), label, fill=(145, 220, 255), font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

def compose_underbarrel_zoom(title, items, raw_dir: Path, out_path: Path, cols=4):
    """Tight macro zoom centered on the underbarrel handguard-to-KAG-45M rail junction for every weapon!"""
    f_title = load_font(28)
    f_label = load_font(19)
    rows = (len(items) + cols - 1) // cols
    cw, ch = 640, 380
    pad, header = 12, 60
    W = pad + cols * (cw + pad)
    H = header + pad + rows * (ch + pad)
    canvas = Image.new('RGB', (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header], fill=(24, 28, 34))
    draw.text((20, 15), title, fill=(235, 242, 248), font=f_title)

    # Approximate horizontal grip fraction from left tip of weapon silhouette (calibrated per gun length!)
    X_FRAC = {
        'RSH12': 0.34, 'ASH12': 0.34, 'QBZ191': 0.35, 'Saiga12K': 0.38,
        'Super90': 0.40, 'M870': 0.42, 'SVD': 0.46, 'SVCh': 0.39,
        'M249': 0.36, 'PKM': 0.42, 'LMG201': 0.38,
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
                xf = 0.36
                for k, v in X_FRAC.items():
                    if k in fname:
                        xf = v; break
                cx = xmin + int(span_x * xf)
                # Inspect vertical silhouette span around the foregrip column to frame rail + full 45deg grip!
                bx0, bx1 = max(0, cx - int(span_x * 0.14)), min(im.width, cx + int(span_x * 0.14))
                band = alpha[:, bx0:bx1]
                by = np.where(band.any(axis=1))[0]
                cy = int(by.mean() + (by.max() - by.min()) * 0.12) if len(by) else int(ys.mean())
                crop_w = max(280, int(span_x * (0.62 if 'RSH12' in fname else 0.36)))
                crop_h = int(crop_w * (ch - 38) / (cw - 12))
                lx0 = max(0, min(im.width - crop_w, cx - crop_w // 2))
                ly0 = max(0, min(im.height - crop_h, cy - crop_h // 2))
                rgb = rgb.crop((lx0, ly0, min(im.width, lx0 + crop_w), min(im.height, ly0 + crop_h)))
            rgb = rgb.resize((cw - 12, ch - 38), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + 6, y0 + 34))
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 32], fill=(20, 24, 30))
        draw.text((x0 + 10, y0 + 6), label, fill=(255, 215, 130), font=f_label)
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
        compose_sheet('KAG-45M Canted Foregrip Game R3 (UE 5.8 D3D12) | Sheet 1/2: Rifles & Special Bodies', SHEET1, raw_dir, out_dir / 'CG_Game_R3_D3D12_Sheet1.png', cols=3)
        compose_sheet('KAG-45M Canted Foregrip Game R3 (UE 5.8 D3D12) | Sheet 2/2: M16A2, Snipers, LMGs, Shotguns & RSh-12', SHEET2, raw_dir, out_dir / 'CG_Game_R3_D3D12_Sheet2.png', cols=3)
        compose_underbarrel_zoom('KAG-45M Underbarrel Rail-Junction Macro Audit 1/2 (M4A1..ASH-12)', SHEET1, raw_dir, out_dir / 'CG_Game_R3_D3D12_Zoom1_Rifles.png', cols=4)
        compose_underbarrel_zoom('KAG-45M Underbarrel Rail-Junction Macro Audit 2/2 (M16A2..RSh-12)', SHEET2, raw_dir, out_dir / 'CG_Game_R3_D3D12_Zoom2_Others.png', cols=4)
        print('CG_QA_STITCH_DONE')
