"""Prism Handstop (PRX-7H) Game R3 | All 30 Gun Bodies Live UE 5.8 D3D12 SM6 Batch Generator & QA Stitcher.
Outputs 4 sheets into F:\FPSGAMEData\ArtReviews\Weapons\PrismHandstop_20261220\Game_R3_D3D12\:
  - PRX_Game_R3_D3D12_Sheet1.png (15 Rifle Bodies: M4A1 x3, QBZ191 x3, HK416 x3, M16A2 x3, ASH12 x3)
  - PRX_Game_R3_D3D12_Sheet2.png (15 Bodies: RSh-12, Super90, M870, AKM x3, A762 x3, SVD, SVCh, M249, PKM, LMG201, Saiga12K)
  - PRX_Game_R3_D3D12_Zoom1.png  (15 Close-Up Underbarrel Rail/Handstop Zooms for Sheet 1)
  - PRX_Game_R3_D3D12_Zoom2.png  (15 Close-Up Underbarrel Rail/Handstop Zooms for Sheet 2)
"""
from pathlib import Path
import sys
import cv2, numpy as np

RAW = Path(r'D:\FPS3D\FPSGAME\Work\PrismHandstop_20261220\Game_R3\D3D12')
OUT = Path(r'F:\FPSGAMEData\ArtReviews\Weapons\PrismHandstop_20261220\Game_R3_D3D12')

ITEMS_1 = [
    ('01_M4A1_Factory.png',      'ue_m4a1',        'underbarrel=prism_handstop',                                      '01 M4A1 Factory (PRX-7H)'),
    ('02_M4A1_FrostArcane.png',  'ue_m4a1',        'body=m4a1_frost_arcane_system,underbarrel=prism_handstop',        '02 M4A1 Frost Arcane'),
    ('03_M4A1_EnergyAccel.png',  'ue_m4a1',        'body=m4a1_energy_accelerator_system,underbarrel=prism_handstop',  '03 M4A1 Energy Accel'),
    ('04_QBZ191_Factory.png',    'ue_qbz191',      'underbarrel=prism_handstop',                                      '04 QBZ-191 Factory'),
    ('05_QBZ191_Obsidian.png',   'ue_qbz191',      'body=qbz191_obsidian_system,underbarrel=prism_handstop',          '05 QBZ-191 Obsidian'),
    ('06_QBZ191_Argent.png',     'ue_qbz191',      'body=qbz191_argent_system,underbarrel=prism_handstop',            '06 QBZ-191 Argent'),
    ('07_HK416_Factory.png',     'ue_hk416',       'underbarrel=prism_handstop',                                      '07 HK416 Factory (+5d)'),
    ('08_HK416_SilentHunter.png','ue_hk416',       'body=hk416_silent_hunter_system,underbarrel=prism_handstop',      '08 HK416 Silent Hunter'),
    ('09_HK416_HeavyHydr.png',   'ue_hk416',       'body=hk416_heavy_hydraulic_system,underbarrel=prism_handstop',    '09 HK416 Heavy Hydraulic'),
    ('10_M16A2_Factory.png',     'ue_m16a2',       'underbarrel=prism_handstop',                                      '10 M16A2 Factory (R3_0)'),
    ('11_M16A2_DawnVerdict.png', 'ue_m16a2',       'body=m16a2_dawn_verdict_system,underbarrel=prism_handstop',       '11 M16A2 Dawn Verdict (R3_1)'),
    ('12_M16A2_AstralOrrery.png','ue_m16a2',       'body=m16a2_astral_orrery_system,underbarrel=prism_handstop',      '12 M16A2 Astral Orrery (R3_2)'),
    ('13_ASH12_Factory.png',     'ue_ash12',       'underbarrel=prism_handstop',                                      '13 ASH-12 Factory'),
    ('14_ASH12_EclipseX.png',    'ue_ash12',       'body=ash12_eclipse_x_system,underbarrel=prism_handstop',          '14 ASH-12 Eclipse X (G1)'),
    ('15_ASH12_RoseLine.png',    'ue_ash12',       'body=ash12_roseline_system,underbarrel=prism_handstop',           '15 ASH-12 RoseLine (G2)'),
]
ITEMS_2 = [
    ('16_RSH12.png',             'ue_rsh12',       'underbarrel=prism_handstop',                                      '16 RSh-12 (PRX-7H+Rail)'),
    ('17_Super90.png',           'ue_super90',     'underbarrel=prism_handstop',                                      '17 Super 90 (+Rail)'),
    ('18_M870.png',              'ue_m870',        'underbarrel=prism_handstop',                                      '18 M870 Pump (+Rail)'),
    ('19_AKM_Factory.png',       'ue_akm',         'underbarrel=prism_handstop',                                      '19 AKM Factory (+Rail)'),
    ('20_AKM_RedRidge.png',      'ue_akm',         'body=iron_sturgeon_red_ridge,underbarrel=prism_handstop',         '20 AKM RedRidge'),
    ('21_AKM_BlackFalcon.png',   'ue_akm',         'body=black_falcon_chassis,underbarrel=prism_handstop',            '21 AKM BlackFalcon (BF)'),
    ('22_A762_Factory.png',      'ue_a762',        'underbarrel=prism_handstop',                                      '22 A762 Factory (+Rail)'),
    ('23_A762_EMRail.png',       'ue_a762',        'body=a762_em_rail_system,underbarrel=prism_handstop',             '23 A762 EM-Rail'),
    ('24_A762_Amethyst.png',     'ue_a762',        'body=a762_amethyst_energy_system,underbarrel=prism_handstop',     '24 A762 Amethyst'),
    ('25_SVD.png',               'ue_svd',         'underbarrel=prism_handstop',                                      '25 SVD (+Rail)'),
    ('26_SVCh.png',              'ue_svch',        'underbarrel=prism_handstop',                                      '26 SVCh (+Rail)'),
    ('27_M249.png',              'ue_m249',        'underbarrel=prism_handstop',                                      '27 M249 (-5d +Rail)'),
    ('28_PKM.png',               'ue_pkm_lowpoly', 'underbarrel=prism_handstop',                                      '28 PKM (+Rail)'),
    ('29_LMG201.png',            'ue_lmg201',      'underbarrel=prism_handstop',                                      '29 LMG201 (+Rail)'),
    ('30_Saiga12K.png',          'ue_saiga12k',    'underbarrel=prism_handstop',                                      '30 Saiga-12K (Direct Rail)'),
]

def composite_rgba(path):
    raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise FileNotFoundError(path)
    if raw.shape[2] == 4:
        a = raw[:, :, 3:4].astype(np.float32) / 255.0
        bg = np.full_like(raw[:, :, :3], (36, 40, 46), dtype=np.uint8)
        rgb = (raw[:, :, :3].astype(np.float32) * a + bg.astype(np.float32) * (1.0 - a)).astype(np.uint8)
        mask = raw[:, :, 3] > 20
    else:
        rgb = raw
        mask = (raw.max(axis=2) > 30)
    return rgb, mask

def fit_letterbox(rgb, tw, th):
    h, w = rgb.shape[:2]
    sc = min(tw / w, th / h)
    nw, nh = max(1, int(w * sc)), max(1, int(h * sc))
    rs = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA if sc < 1.0 else cv2.INTER_CUBIC)
    out = np.full((th, tw, 3), (36, 40, 46), dtype=np.uint8)
    ox, oy = (tw - nw) // 2, (th - nh) // 2
    out[oy:oy + nh, ox:ox + nw] = rs
    return out

def crop_underbarrel(rgb, mask, fn, tw=560, th=340):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return cv2.resize(rgb, (tw, th))
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    w, h = x1 - x0, y1 - y0
    fx, fy, fw = 0.34, 0.62, 0.30
    if 'RSH12' in fn:
        fx, fy, fw = 0.32, 0.66, 0.56
    elif 'Super90' in fn or 'M870' in fn:
        fx, fy, fw = 0.35, 0.48, 0.28
    elif 'ASH12_RoseLine' in fn:
        fx, fy, fw = 0.46, 0.64, 0.26
    elif 'ASH12' in fn:
        fx, fy, fw = 0.29, 0.66, 0.30
    elif 'M16A2' in fn:
        fx, fy, fw = 0.44, 0.62, 0.26
    elif 'QBZ191' in fn:
        fx, fy, fw = 0.36, 0.64, 0.30
    elif 'HK416' in fn:
        fx, fy, fw = 0.33, 0.62, 0.30
    elif 'AKM' in fn:
        fx, fy, fw = 0.35, 0.62, 0.30
    elif 'A762' in fn:
        fx, fy, fw = 0.35, 0.64, 0.30
    elif 'SVD' in fn or 'SVCh' in fn:
        fx, fy, fw = 0.42, 0.66, 0.28
    elif 'M249' in fn:
        fx, fy, fw = 0.35, 0.68, 0.30
    elif 'PKM' in fn:
        fx, fy, fw = 0.42, 0.64, 0.28
    elif 'LMG201' in fn:
        fx, fy, fw = 0.37, 0.66, 0.30
    elif 'Saiga12K' in fn:
        fx, fy, fw = 0.37, 0.64, 0.30

    cx = x0 + int(w * fx)
    cy = y0 + int(h * fy)
    cw = max(240, int(w * fw))
    ch = int(cw * th / tw)
    H_im, W_im = rgb.shape[:2]
    lx0 = max(0, min(W_im - cw, cx - cw // 2))
    ly0 = max(0, min(H_im - ch, cy - ch // 2))
    crop = rgb[ly0:min(H_im, ly0 + ch), lx0:min(W_im, lx0 + cw)]
    return cv2.resize(crop, (tw, th), interpolation=cv2.INTER_CUBIC)

def build_grid(items, title, out_path, zoom=False):
    cols = 3 if not zoom else 5
    rows = (len(items) + cols - 1) // cols
    tw, th = (620, 320) if not zoom else (500, 320)
    bar, pad, hdr = 34, 10, 56
    W = pad + cols * (tw + pad)
    H = hdr + pad + rows * (th + bar + pad)
    canvas = np.full((H, W, 3), (18, 21, 26), dtype=np.uint8)
    cv2.rectangle(canvas, (0, 0), (W, hdr), (26, 30, 38), -1)
    cv2.putText(canvas, title, (18, 37), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (238, 244, 250), 2, cv2.LINE_AA)
    for idx, (fn, _, _, label) in enumerate(items):
        r, c = divmod(idx, cols)
        x0 = pad + c * (tw + pad)
        y0 = hdr + pad + r * (th + bar + pad)
        rgb, mask = composite_rgba(RAW / fn)
        tile = crop_underbarrel(rgb, mask, fn, tw, th) if zoom else fit_letterbox(rgb, tw, th)
        cv2.rectangle(canvas, (x0, y0), (x0 + tw, y0 + bar), (22, 26, 32), -1)
        col_txt = (255, 215, 130) if zoom else (150, 222, 255)
        cv2.putText(canvas, label, (x0 + 10, y0 + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, col_txt, 2, cv2.LINE_AA)
        canvas[y0 + bar:y0 + bar + th, x0:x0 + tw] = tile
        cv2.rectangle(canvas, (x0, y0), (x0 + tw, y0 + bar + th), (58, 66, 78), 1)
    cv2.imwrite(str(out_path), canvas)
    print(f'SAVED {out_path} ({W}x{H})', flush=True)

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'batch':
        RAW.mkdir(parents=True, exist_ok=True)
        bf = Path(sys.argv[2])
        bf.parent.mkdir(parents=True, exist_ok=True)
        lines = ['# All 30 gun bodies across all 16 prism_handstop weapons - Live UE 5.8 D3D12 SM6']
        for fn, wid, parts, _ in ITEMS_1 + ITEMS_2:
            lines.append(f'{wid}|{(RAW / fn).as_posix()}|{parts}')
        bf.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        print(f'WROTE_BATCH {bf} ({len(lines) - 1} shots)', flush=True)
    elif mode == 'stitch':
        OUT.mkdir(parents=True, exist_ok=True)
        build_grid(ITEMS_1, 'PRX-7H Prism Handstop Game R3 (UE 5.8 D3D12 SM6) | Sheet 1/2: 15 Rifle Bodies (M4A1..ASH-12)', OUT / 'PRX_Game_R3_D3D12_Sheet1.png', zoom=False)
        build_grid(ITEMS_2, 'PRX-7H Prism Handstop Game R3 (UE 5.8 D3D12 SM6) | Sheet 2/2: 15 Bodies (RSh-12..Saiga-12K)', OUT / 'PRX_Game_R3_D3D12_Sheet2.png', zoom=False)
        build_grid(ITEMS_1, 'PRX-7H Rail-Junction Macro Audit 1/2 (15 Rifle Bodies: M4A1..ASH-12)', OUT / 'PRX_Game_R3_D3D12_Zoom1.png', zoom=True)
        build_grid(ITEMS_2, 'PRX-7H Rail-Junction Macro Audit 2/2 (15 Bodies: RSh-12..Saiga-12K)', OUT / 'PRX_Game_R3_D3D12_Zoom2.png', zoom=True)
        print('PRX_QA_STITCH_DONE', flush=True)
