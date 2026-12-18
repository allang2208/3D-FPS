"""Stitch D3D12 QA frames for AKM & A762 MW19 R1 into two labeled contact sheets."""
from pathlib import Path
import shutil
from PIL import Image, ImageDraw, ImageFont

PRJ = Path(__file__).resolve().parents[2]
QA_DIR = PRJ / 'Work' / 'AKM_MW19_Game_20261218' / 'QA_D3D12'
ART_DIR = Path(r'C:\Users\allan\.gemini\antigravity\brain\093a81f9-0507-42e5-96d7-07116649988c')

def load_font(sz):
    for p in (r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\segoeuib.ttf', r'C:\Windows\Fonts\arialbd.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()

F_HDR = load_font(22)
F_LBL = load_font(15)

def make_sheet(title, rows, out_path, cell_w=480, cell_h=270):
    pad = 10
    hdr_h = 46
    lbl_h = 26
    cols = max(len(r) for r in rows)
    W = cols * (cell_w + pad) + pad
    H = hdr_h + len(rows) * (cell_h + lbl_h + pad) + pad
    canvas = Image.new('RGB', (W, H), (16, 20, 26))
    dr = ImageDraw.Draw(canvas)
    dr.rectangle([0, 0, W, hdr_h], fill=(24, 32, 44))
    dr.text((16, 10), title, fill=(235, 242, 250), font=F_HDR)

    for ri, row in enumerate(rows):
        y0 = hdr_h + pad + ri * (cell_h + lbl_h + pad)
        for ci, (label, img_path) in enumerate(row):
            x0 = pad + ci * (cell_w + pad)
            if Path(img_path).exists():
                im = Image.open(img_path).convert('RGB').resize((cell_w, cell_h), Image.Resampling.LANCZOS)
                canvas.paste(im, (x0, y0))
            else:
                dr.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], fill=(60, 20, 20))
                dr.text((x0 + 12, y0 + 12), f'MISSING: {Path(img_path).name}', fill=(255, 160, 160), font=F_LBL)
            dr.rectangle([x0, y0 + cell_h, x0 + cell_w, y0 + cell_h + lbl_h], fill=(28, 36, 48))
            dr.text((x0 + 8, y0 + cell_h + 4), label, fill=(220, 232, 246), font=F_LBL)
    canvas.save(out_path)
    print(f'STITCHED {out_path} ({W}x{H})')

def main():
    rg = QA_DIR / 'RearGrip'
    sheet1_rows = [
        [
            ('AKM Factory (R3Q)', rg / 'AKM_Factory_R3Q.png'),
            ('AKM Factory (L3Q)', rg / 'AKM_Factory_L3Q.png'),
            ('AKM Stable (R3Q)', rg / 'AKM_Stable_R3Q.png'),
            ('AKM Balanced (R3Q)', rg / 'AKM_Balanced_R3Q.png'),
            ('AKM Phantom (R3Q)', rg / 'AKM_Phantom_R3Q.png'),
            ('AKM BlackFalcon (R3Q)', rg / 'AKM_BlackFalcon_R3Q.png'),
        ],
        [
            ('A762 Factory (R3Q)', rg / 'A762_Factory_R3Q.png'),
            ('A762 Factory (L3Q)', rg / 'A762_Factory_L3Q.png'),
            ('A762 Stable (R3Q)', rg / 'A762_Stable_R3Q.png'),
            ('A762 Balanced (R3Q)', rg / 'A762_Balanced_R3Q.png'),
            ('A762 Phantom (R3Q)', rg / 'A762_Phantom_R3Q.png'),
            ('A762 Amethyst (R3Q)', rg / 'A762_Amethyst_R3Q.png'),
        ],
        [
            ('AKM Stable (L3Q)', rg / 'AKM_Stable_L3Q.png'),
            ('AKM Balanced (L3Q)', rg / 'AKM_Balanced_L3Q.png'),
            ('AKM Phantom (L3Q)', rg / 'AKM_Phantom_L3Q.png'),
            ('A762 Stable (L3Q)', rg / 'A762_Stable_L3Q.png'),
            ('A762 Balanced (L3Q)', rg / 'A762_Balanced_L3Q.png'),
            ('A762 EMRail (R3Q)', rg / 'A762_EMRail_R3Q.png'),
        ],
    ]
    s1 = QA_DIR / 'AKM_A762_RearGrip_RightHand_D3D12_QA.png'
    make_sheet('UE 5.8 D3D12 Rear-Grip & Right-Hand Match Audit (AKM & A762 + Aftermarket Grips + Legendary Bodies)', sheet1_rows, s1, 420, 236)

    act = QA_DIR / 'Actions'
    fg = QA_DIR / 'Foregrips'
    sheet2_rows = [
        [
            ('AKM Idle', act / 'AKM_01_idle.png'),
            ('AKM ADS', act / 'AKM_02_ads.png'),
            ('AKM Inspect', act / 'AKM_03_inspect.png'),
            ('AKM Reload', act / 'AKM_04_reload.png'),
            ('AKM Empty Bolt', act / 'AKM_05_empty_bolt.png'),
            ('AKM Drum Tac', act / 'AKM_06_drum_tac.png'),
            ('AKM Drum Empty', act / 'AKM_07_drum_empty.png'),
        ],
        [
            ('A762 Idle', act / 'A762_01_idle.png'),
            ('A762 ADS', act / 'A762_02_ads.png'),
            ('A762 Inspect', act / 'A762_03_inspect.png'),
            ('A762 Reload', act / 'A762_04_reload.png'),
            ('A762 Empty Bolt', act / 'A762_05_empty_bolt.png'),
            ('A762 Drum Tac', act / 'A762_06_drum_tac.png'),
            ('A762 Drum Empty', act / 'A762_07_drum_empty.png'),
        ],
        [
            ('AKM Angled', fg / 'AKM_G1_angled.png'),
            ('AKM Vertical', fg / 'AKM_G2_vertical.png'),
            ('AKM Canted', fg / 'AKM_G3_canted.png'),
            ('AKM Prism', fg / 'AKM_G4_prism.png'),
            ('A762 Angled', fg / 'A762_G1_angled.png'),
            ('A762 Vertical', fg / 'A762_G2_vertical.png'),
            ('A762 Canted', fg / 'A762_G3_canted.png'),
            ('A762 Prism', fg / 'A762_G4_prism.png'),
        ],
    ]
    s2 = QA_DIR / 'AKM_A762_Actions_Grips_Drum_D3D12_QA.png'
    make_sheet('UE 5.8 D3D12 Actions, ADS, Drum Reload & Foregrips Audit (AKM & A762 MW19 R1)', sheet2_rows, s2, 380, 214)

    ma = QA_DIR / 'MagAudit'
    sheet3_rows = [
        [
            ('Workbench: AKM Factory Mag', ma / 'WB_AKM_Factory.png'),
            ('Workbench: AKM ExtMag (40rd)', ma / 'WB_AKM_ExtMag.png'),
            ('Workbench: AKM Large Drum', ma / 'WB_AKM_Drum.png'),
            ('Workbench: A762 Factory Mag', ma / 'WB_A762_Factory.png'),
            ('Workbench: A762 ExtMag (40rd)', ma / 'WB_A762_ExtMag.png'),
            ('Workbench: A762 Large Drum', ma / 'WB_A762_Drum.png'),
        ],
        [
            ('AKM TacDrum f32 (Pull)', ma / 'AKM_D1_tac_f32.png'),
            ('AKM TacDrum f84 (Rock-In)', ma / 'AKM_D2_tac_f84.png'),
            ('AKM TacDrum f108 (Lock)', ma / 'AKM_D3_tac_f108.png'),
            ('AKM EmptyDrum f40 (Dual Knock)', ma / 'AKM_D4_emp_f40.png'),
            ('AKM EmptyDrum f88 (Rock-In)', ma / 'AKM_D5_emp_f88.png'),
            ('AKM EmptyDrum f176 (Bolt Rack)', ma / 'AKM_D6_emp_f176.png'),
        ],
        [
            ('A762 TacDrum f32 (Pull)', ma / 'A762_D1_tac_f32.png'),
            ('A762 TacDrum f84 (Rock-In)', ma / 'A762_D2_tac_f84.png'),
            ('A762 TacDrum f108 (Lock)', ma / 'A762_D3_tac_f108.png'),
            ('A762 EmptyDrum f40 (Dual Knock)', ma / 'A762_D4_emp_f40.png'),
            ('A762 EmptyDrum f88 (Rock-In)', ma / 'A762_D5_emp_f88.png'),
            ('A762 EmptyDrum f176 (Bolt Rack)', ma / 'A762_D6_emp_f176.png'),
        ],
        [
            ('AKM Factory Reload f76', ma / 'AKM_M1_fac_rel_f76.png'),
            ('AKM ExtMag Reload f76', ma / 'AKM_M2_ext_rel_f76.png'),
            ('AKM Empty Bolt f132', ma / 'AKM_M3_emp_bolt_f132.png'),
            ('A762 Factory Reload f76', ma / 'A762_M1_fac_rel_f76.png'),
            ('A762 ExtMag Reload f76', ma / 'A762_M2_ext_rel_f76.png'),
            ('A762 Empty Bolt f132', ma / 'A762_M3_emp_bolt_f132.png'),
        ],
    ]
    s3 = QA_DIR / 'AKM_A762_MagAlignment_And_DrumMatch_D3D12_QA.png'
    make_sheet('UE 5.8 D3D12 6-Magazine Alignment & 1:1 Drum Reload Preview Parity (AKM & A762 MW19 R1)', sheet3_rows, s3, 420, 236)

    for src in (s1, s2, s3):
        shutil.copy2(src, ART_DIR / src.name)

if __name__ == '__main__':
    main()
