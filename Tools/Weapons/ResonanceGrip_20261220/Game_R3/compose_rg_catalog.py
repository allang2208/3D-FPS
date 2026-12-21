"""Compose live UE 5.8 D3D12 SM6 catalog proofs for ALL 30 gun bodies (16 angled_foregrip weapons).
Outputs 4 sheets into F:\FPSGAMEData\ArtReviews\Weapons\ResonanceGrip_20261220\Game_R3_D3D12\:
  - RG_Game_R3_D3D12_Sheet1.png (15 Full-Size Rifle Bodies: M4A1 x3, QBZ191 x3, HK416 x3, M16A2 x3, ASH12 x3)
  - RG_Game_R3_D3D12_Sheet2.png (15 Compact/Shotgun/LMG/Sniper/Revolver Bodies: RSH12, Super90, M870, AKM x3, A762 x3, SVD, SVCh, M249, PKM, LMG201, Saiga12K)
  - RG_Game_R3_D3D12_Zoom1.png  (15 Close-Up Underbarrel Rail/Grip Zooms for Sheet 1)
  - RG_Game_R3_D3D12_Zoom2.png  (15 Close-Up Underbarrel Rail/Grip Zooms for Sheet 2)
"""
from pathlib import Path
import cv2, numpy as np

SRC = Path(r'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Game_R3\D3D12')
OUT = Path(r'F:\FPSGAMEData\ArtReviews\Weapons\ResonanceGrip_20261220\Game_R3_D3D12')
OUT.mkdir(parents=True, exist_ok=True)

ITEMS_1 = [
    ('01_M4A1_Factory.png',      'M4A1 Factory (Full HRX-8M)'),
    ('02_M4A1_FrostArcane.png',  'M4A1 Frost Arcane (Full)'),
    ('03_M4A1_EnergyAccel.png',  'M4A1 Energy Accel (Full)'),
    ('04_QBZ191_Factory.png',    'QBZ-191 Factory (Full)'),
    ('05_QBZ191_Obsidian.png',   'QBZ-191 Obsidian (Full)'),
    ('06_QBZ191_Argent.png',     'QBZ-191 Argent (Full)'),
    ('07_HK416_Factory.png',     'HK416 Factory (Full+Rail)'),
    ('08_HK416_SilentHunter.png','HK416 Silent Hunter (Full)'),
    ('09_HK416_HeavyHydr.png',   'HK416 Heavy Hydraulic (Full)'),
    ('10_M16A2_Factory.png',     'M16A2 Factory (Full+Rail)'),
    ('11_M16A2_DawnVerdict.png', 'M16A2 Dawn Verdict (Full+Rail)'),
    ('12_M16A2_AstralOrrery.png','M16A2 Astral Orrery (Full+Rail)'),
    ('13_ASH12_Factory.png',     'ASH-12 Factory (Full+Rail)'),
    ('14_ASH12_EclipseX.png',    'ASH-12 Eclipse X (Full+Rail)'),
    ('15_ASH12_RoseLine.png',    'ASH-12 RoseLine (Full+Rail)'),
]
ITEMS_2 = [
    ('16_RSH12.png',             'RSh-12 (Full+Rail)'),
    ('17_Super90.png',           'Super90 (Full+Rail)'),
    ('18_M870.png',              'M870 (Full+Rail)'),
    ('19_AKM_Factory.png',       'AKM Factory (Compact HRX-8M-C)'),
    ('20_AKM_RedRidge.png',      'AKM RedRidge (Compact Flush)'),
    ('21_AKM_BlackFalcon.png',   'AKM BlackFalcon (Compact Flush)'),
    ('22_A762_Factory.png',      'A762 Factory (Compact)'),
    ('23_A762_EMRail.png',       'A762 EM-Rail (Compact)'),
    ('24_A762_Amethyst.png',     'A762 Amethyst (Compact)'),
    ('25_SVD.png',               'SVD (Compact+Rail)'),
    ('26_SVCh.png',              'SVCh (Compact+Rail)'),
    ('27_M249.png',              'M249 (Compact+Rail)'),
    ('28_PKM.png',               'PKM (Compact+Rail)'),
    ('29_LMG201.png',            'LMG201 (Compact -12mm+Rail)'),
    ('30_Saiga12K.png',          'Saiga-12K (Compact+Rail)'),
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

def crop_underbarrel(rgb, mask, fn, tw=560, th=340):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return cv2.resize(rgb, (tw, th))
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    w, h = x1 - x0, y1 - y0
    # Guns face LEFT (muzzle on left, stock on right)! Center tightly on the foregrip & handguard rail junction.
    fx, fy, fw = 0.33, 0.62, 0.32
    if 'RSH12' in fn:
        fx, fy, fw = 0.30, 0.65, 0.60
    elif 'Super90' in fn or 'M870' in fn:
        fx, fy, fw = 0.34, 0.44, 0.28
    elif 'ASH12' in fn:
        fx, fy, fw = 0.28, 0.66, 0.32
    elif 'M16A2' in fn:
        fx, fy, fw = 0.44, 0.62, 0.28
    elif 'QBZ191' in fn:
        fx, fy, fw = 0.36, 0.64, 0.32
    elif 'HK416' in fn:
        fx, fy, fw = 0.32, 0.62, 0.32
    elif 'AKM' in fn:
        fx, fy, fw = 0.34, 0.62, 0.32
    elif 'A762' in fn:
        fx, fy, fw = 0.34, 0.64, 0.32
    elif 'SVD' in fn or 'SVCh' in fn:
        fx, fy, fw = 0.41, 0.66, 0.28
    elif 'M249' in fn:
        fx, fy, fw = 0.42, 0.68, 0.30
    elif 'PKM' in fn:
        fx, fy, fw = 0.38, 0.68, 0.28
    elif 'LMG201' in fn:
        fx, fy, fw = 0.38, 0.62, 0.30
    elif 'Saiga12K' in fn:
        fx, fy, fw = 0.36, 0.62, 0.32
    cx = int(x0 + w * fx)
    cy = int(y0 + h * fy)
    cw = max(140, int(w * fw))
    ch = int(cw * th / tw)
    H, W = rgb.shape[:2]
    ax0 = max(0, min(W - cw, cx - cw // 2))
    ay0 = max(0, min(H - ch, cy - ch // 2))
    crop = rgb[ay0:ay0 + ch, ax0:ax0 + cw]
    return cv2.resize(crop, (tw, th), interpolation=cv2.INTER_CUBIC)

def make_sheet(items, title, out_path, zoom=False):
    tw, th = (560, 340) if zoom else (640, 340)
    cols = 3
    rows = (len(items) + cols - 1) // cols
    tiles = []
    for fn, lab in items:
        rgb, mask = composite_rgba(SRC / fn)
        t = crop_underbarrel(rgb, mask, fn, tw, th) if zoom else cv2.resize(rgb, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(t, (0, 0), (tw, 34), (16, 20, 26), -1)
        cv2.putText(t, lab, (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (232, 240, 248), 1, cv2.LINE_AA)
        cv2.rectangle(t, (0, 0), (tw - 1, th - 1), (56, 64, 74), 1)
        tiles.append(t)
    while len(tiles) < rows * cols:
        tiles.append(np.full((th, tw, 3), (26, 30, 36), dtype=np.uint8))
    grid = np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(rows)])
    hdr = np.full((52, grid.shape[1], 3), (12, 16, 22), dtype=np.uint8)
    cv2.putText(hdr, title, (18, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.82, (240, 246, 252), 2, cv2.LINE_AA)
    out = np.vstack([hdr, grid])
    cv2.imwrite(str(out_path), out)
    print('SAVED', out_path)

make_sheet(ITEMS_1, 'HRX-8M Game R3 Live UE 5.8 D3D12 SM6 | Sheet 1/2: Full-Size Rifles (15 Bodies)', OUT / 'RG_Game_R3_D3D12_Sheet1.png', zoom=False)
make_sheet(ITEMS_2, 'HRX-8M / HRX-8M-C Game R3 Live UE 5.8 D3D12 SM6 | Sheet 2/2: Shotguns, Revolver, AK/SVD/LMGs (15 Bodies)', OUT / 'RG_Game_R3_D3D12_Sheet2.png', zoom=False)
make_sheet(ITEMS_1, 'HRX-8M Game R3 D3D12 SM6 Rail & Handguard Close-Up Zoom | Sheet 1/2 (15 Bodies)', OUT / 'RG_Game_R3_D3D12_Zoom1.png', zoom=True)
make_sheet(ITEMS_2, 'HRX-8M / HRX-8M-C Game R3 D3D12 SM6 Rail & Handguard Close-Up Zoom | Sheet 2/2 (15 Bodies)', OUT / 'RG_Game_R3_D3D12_Zoom2.png', zoom=True)
print('RG_CATALOG_COMPOSE_DONE')
