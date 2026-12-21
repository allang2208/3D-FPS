"""Vertical Foregrips Duo (VGR-90S & SVF-4K) Game R3 | UE 5.8 D3D12 SM6 QA Batch Generator & Underbarrel Zoom Stitcher.
Covers ALL 16 weapons + ALL 8 special-mount legendary bodies across BOTH VGR-90S (vertical_foregrip) & SVF-4K (tactical_vertical_foregrip)
= 48 live D3D12 configurations (covering ALL 37 fitted StaticMeshes: 19 VGR-90S + 18 SVF-4K!).
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASES = [
    ('01_M4A1',            'ue_m4a1',        '',                                        'M4A1'),
    ('02_M4A1_Energy',     'ue_m4a1',        'body=m4a1_energy_accelerator_system',     'M4A1 Energy'),
    ('03_AKM',             'ue_akm',         '',                                        'AKM'),
    ('04_AKM_RedRidge',    'ue_akm',         'body=iron_sturgeon_red_ridge',            'AKM RedRidge'),
    ('05_AKM_BlackFalcon', 'ue_akm',         'body=black_falcon_chassis',               'AKM BlackFalcon'),
    ('06_QBZ191',          'ue_qbz191',      '',                                        'QBZ-191'),
    ('07_QBZ191_Argent',   'ue_qbz191',      'body=qbz191_argent_chassis',              'QBZ-191 Argent'),
    ('08_HK416',           'ue_hk416',       '',                                        'HK416'),
    ('09_HK416_Hydraulic', 'ue_hk416',       'body=hk416_heavy_hydraulic_system',       'HK416 Hydraulic'),
    ('10_A762',            'ue_a762',        '',                                        'A762'),
    ('11_ASH12',           'ue_ash12',       '',                                        'ASH-12'),
    ('12_ASH12_Eclipse',   'ue_ash12',       'body=ash12_eclipse_x_system',             'ASH-12 Eclipse'),
    ('13_ASH12_Roseline',  'ue_ash12',       'body=ash12_roseline_system',              'ASH-12 Roseline'),
    ('14_M16A2',           'ue_m16a2',       '',                                        'M16A2'),
    ('15_M16A2_Dawn',      'ue_m16a2',       'body=m16a2_dawn_verdict_system',          'M16A2 Dawn'),
    ('16_M16A2_Astral',    'ue_m16a2',       'body=m16a2_astral_orrery_system',         'M16A2 Astral'),
    ('17_SVD',             'ue_svd',         '',                                        'SVD'),
    ('18_SVCh',            'ue_svch',        '',                                        'SVCh'),
    ('19_M249',            'ue_m249',        '',                                        'M249'),
    ('20_PKM',             'ue_pkm_lowpoly', '',                                        'PKM'),
    ('21_LMG201',          'ue_lmg201',      '',                                        'LMG201'),
    ('22_Super90',         'ue_super90',     '',                                        'Super 90'),
    ('23_M870',            'ue_m870',        '',                                        'M870'),
    ('24_Saiga12K',        'ue_saiga12k',    '',                                        'Saiga-12K'),
    ('25_RSH12',           'ue_rsh12',       '',                                        'RSh-12'),
]

VGR_SHOTS = [
    (f'vgr_{k}.png', wid, f'{b},underbarrel=vertical_foregrip' if b else 'underbarrel=vertical_foregrip', f'{lab} | VGR-90S')
    for k, wid, b, lab in BASES
]
SVF_SHOTS = [
    (f'svf_{k}.png', wid, f'{b},underbarrel=tactical_vertical_foregrip' if b else 'underbarrel=tactical_vertical_foregrip', f'{lab} | SVF-4K')
    for k, wid, b, lab in BASES
]
ALL_SHOTS = VGR_SHOTS + SVF_SHOTS

def load_font(size):
    for p in ('C:/Windows/Fonts/consolab.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/segoeui.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def batch_lines(raw_dir: Path):
    raw_dir.mkdir(parents=True, exist_ok=True)
    return [f'{wid}|{(raw_dir / fname).as_posix()}|{parts}' for fname, wid, parts, _ in ALL_SHOTS]

def compose_sheet(title, items, raw_dir: Path, out_path: Path, cols=5):
    f_title = load_font(30)
    f_label = load_font(19)
    rows = (len(items) + cols - 1) // cols
    cw, ch = 640, 320
    pad, header = 12, 62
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
            tw, th = cw - 12, ch - 38
            scale = min(tw / rgb.width, th / rgb.height)
            nw, nh = max(1, int(rgb.width * scale)), max(1, int(rgb.height * scale))
            rgb = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + (cw - nw) // 2, y0 + 34 + (th - nh) // 2))
        else:
            draw.text((x0 + 20, y0 + ch // 2), f'MISSING: {fname}', fill=(255, 90, 90), font=f_label)
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 32], fill=(20, 24, 30))
        draw.text((x0 + 10, y0 + 6), label, fill=(145, 220, 255), font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

def compose_underbarrel_zoom(title, items, raw_dir: Path, out_path: Path, cols=5):
    f_title = load_font(30)
    f_label = load_font(18)
    rows = (len(items) + cols - 1) // cols
    cw, ch = 560, 340
    pad, header = 10, 60
    W = pad + cols * (cw + pad)
    H = header + pad + rows * (ch + pad)
    canvas = Image.new('RGB', (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header], fill=(24, 28, 34))
    draw.text((20, 15), title, fill=(235, 242, 248), font=f_title)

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
                bx0, bx1 = max(0, cx - int(span_x * 0.14)), min(im.width, cx + int(span_x * 0.14))
                band = alpha[:, bx0:bx1]
                by = np.where(band.any(axis=1))[0]
                cy = int(by.mean() + (by.max() - by.min()) * 0.06) if len(by) else int(ys.mean())
                crop_w = max(280, int(span_x * (0.64 if 'RSH12' in fname else 0.36)))
                crop_h = int(crop_w * (ch - 36) / (cw - 10))
                lx0 = max(0, min(im.width - crop_w, cx - crop_w // 2))
                ly0 = max(0, min(im.height - crop_h, cy - crop_h // 2))
                rgb = rgb.crop((lx0, ly0, min(im.width, lx0 + crop_w), min(im.height, ly0 + crop_h)))
            rgb = rgb.resize((cw - 10, ch - 36), Image.Resampling.LANCZOS)
            canvas.paste(rgb, (x0 + 5, y0 + 32))
        draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + 30], fill=(20, 24, 30))
        draw.text((x0 + 10, y0 + 5), label, fill=(255, 215, 130), font=f_label)
    canvas.save(out_path)
    print(f'SAVED {out_path} ({W}x{H})')

if __name__ == '__main__':
    mode = sys.argv[1]
    raw_dir = Path(sys.argv[2])
    if mode == 'batch':
        bt = Path(sys.argv[3])
        lines = batch_lines(raw_dir)
        bt.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        print(f'WROTE_VG_BATCH {bt} ({len(lines)} shots)')
    elif mode == 'stitch':
        out_dir = Path(sys.argv[3])
        out_dir.mkdir(parents=True, exist_ok=True)
        compose_sheet('VGR-90S Vertical Foregrip Game R3 (UE 5.8 D3D12) | All 16 Weapons + 9 Special Bodies (25 Configs)', VGR_SHOTS, raw_dir, out_dir / 'VG_Game_R3_D3D12_Sheet1_VGR90S.png', cols=5)
        compose_sheet('SVF-4K Tactical Vertical Grip Game R3 (UE 5.8 D3D12) | All 16 Weapons + 9 Special Bodies (25 Configs)', SVF_SHOTS, raw_dir, out_dir / 'VG_Game_R3_D3D12_Sheet2_SVF4K.png', cols=5)
        compose_underbarrel_zoom('VGR-90S Underbarrel Rail-Junction Macro Audit (All 25 Configs)', VGR_SHOTS, raw_dir, out_dir / 'VG_Game_R3_D3D12_Zoom1_VGR90S.png', cols=5)
        compose_underbarrel_zoom('SVF-4K Underbarrel Rail-Junction Macro Audit (All 25 Configs)', SVF_SHOTS, raw_dir, out_dir / 'VG_Game_R3_D3D12_Zoom2_SVF4K.png', cols=5)
        print('VG_QA_STITCH_DONE')
