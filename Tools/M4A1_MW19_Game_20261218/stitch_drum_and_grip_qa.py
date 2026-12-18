"""Stitch headless UE 5.8 D3D12 visual QA boards for:
  1. DrumReload_Repaced_UE5_QA_Sheet.png  (M4A1 Tactical 3.667s, M4A1 Empty 4.717s, HK416 & QBZ-191 DrumV2)
  2. Foregrip_SprintExit_UE5_QA_Sheet.png (M4A1/HK416/QBZ-191 Resonance Gen-2 + M4A1 Vertical/Tactical/Canted/Prism)
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PRJ = Path(__file__).resolve().parents[2]
QA_DIR = PRJ / 'Work' / 'M4A1_MW19_Game_20261218' / 'DrumAndGripQA'
ART_DIR = Path(r'C:\Users\allan\.gemini\antigravity\brain\093a81f9-0507-42e5-96d7-07116649988c')

def get_font(sz):
    for p in (r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\segoeui.ttf', r'C:\Windows\Fonts\arial.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()

def build_sheet(title, rows, out_name):
    """rows = list of (row_title, list of (img_path, caption))"""
    TW, TH = 440, 248
    PAD = 10
    HDR = 56
    RHDR = 30
    max_cols = max(len(r[1]) for r in rows)
    W = PAD + max_cols * (TW + PAD)
    H = HDR + len(rows) * (RHDR + TH + PAD) + PAD

    canvas = Image.new('RGB', (W, H), (14, 18, 24))
    draw = ImageDraw.Draw(canvas)
    f_title = get_font(22)
    f_row = get_font(16)
    f_cap = get_font(13)

    draw.rectangle([0, 0, W, HDR - 4], fill=(22, 30, 42))
    draw.text((16, 14), title, fill=(235, 245, 255), font=f_title)

    y = HDR
    for r_title, items in rows:
        draw.text((14, y + 4), r_title, fill=(130, 215, 255), font=f_row)
        y += RHDR
        x = PAD
        for p, cap in items:
            if p.exists():
                im = Image.open(p).convert('RGB').resize((TW, TH), Image.Resampling.LANCZOS)
                canvas.paste(im, (x, y))
            else:
                draw.rectangle([x, y, x + TW, y + TH], fill=(55, 20, 20))
                draw.text((x + 12, y + 100), f'MISSING: {p.name}', fill=(255, 160, 160), font=f_cap)
            draw.rectangle([x, y + TH - 26, x + TW, y + TH], fill=(10, 14, 20))
            draw.text((x + 8, y + TH - 22), cap, fill=(225, 235, 245), font=f_cap)
            draw.rectangle([x, y, x + TW - 1, y + TH - 1], outline=(52, 68, 88), width=1)
            x += TW + PAD
        y += TH + PAD

    out_work = QA_DIR / out_name
    canvas.save(out_work, 'PNG')
    if ART_DIR.exists():
        canvas.save(ART_DIR / out_name, 'PNG')
    print(f'SAVED_SHEET {out_work} ({W}x{H})')

# Sheet 1: Drum Reload Re-Paced QA
rows_drum = [
    ('Row 1 — M4A1 Tactical Drum Reload (3.667s = 1.00x of +75%): Crisp Whip-Toss -> +0.57s Interval -> Slow Heavy Insert -> Bottom-Slap', [
        (QA_DIR / 'Drum_M4_Tac' / '00_f00_idle.png', 'f00 (0.00s) Idle + DrumV2'),
        (QA_DIR / 'Drum_M4_Tac' / '01_f18_drop.png', 'f18 (0.30s) Whip-Toss Drop'),
        (QA_DIR / 'Drum_M4_Tac' / '02_f56_interval.png', 'f56 (0.93s) Extended Interval'),
        (QA_DIR / 'Drum_M4_Tac' / '03_f84_hoist.png', 'f84 (1.40s) Heavy Pickup/Hoist'),
        (QA_DIR / 'Drum_M4_Tac' / '04_f118_slow_ins.png', 'f118 (1.97s) Slow Guided Insert'),
        (QA_DIR / 'Drum_M4_Tac' / '05_f152_slap_lock.png', 'f152 (2.53s) Bottom-Slap Lock'),
        (QA_DIR / 'Drum_M4_Tac' / '06_f178_catch.png', 'f178 (2.97s) Handguard Catch'),
    ]),
    ('Row 2 — M4A1 Empty Drum Reload (4.717s = 1.00x of +75%): Urgent Drop -> +0.73s Interval -> Heavy Insert -> Crisp Bolt-Catch Slap', [
        (QA_DIR / 'Drum_M4_Empty' / '00_f14_drop.png', 'f14 (0.23s) Urgent Drop'),
        (QA_DIR / 'Drum_M4_Empty' / '01_f58_interval.png', 'f58 (0.97s) Extended Interval'),
        (QA_DIR / 'Drum_M4_Empty' / '02_f90_hoist.png', 'f90 (1.50s) Heavy Hoist'),
        (QA_DIR / 'Drum_M4_Empty' / '03_f135_slow_ins.png', 'f135 (2.25s) Slow Guided Insert'),
        (QA_DIR / 'Drum_M4_Empty' / '04_f176_slap_lock.png', 'f176 (2.93s) Bottom-Slap Lock'),
        (QA_DIR / 'Drum_M4_Empty' / '05_f211_bolt_slap.png', 'f211 (3.52s) Crisp Bolt-Slap'),
        (QA_DIR / 'Drum_M4_Empty' / '06_f235_catch.png', 'f235 (3.92s) Handguard Catch'),
    ]),
    ('Row 3 — HK416 & QBZ-191 Re-Paced Drum Reload Cross-Check (1P + 3/4 Contact Verification)', [
        (QA_DIR / 'Drum_HK_QBZ' / '00_hk_f118_ins.png', 'HK416 f118 Slow Insert'),
        (QA_DIR / 'Drum_HK_QBZ' / '01_hk_f152_lock.png', 'HK416 f152 Bottom-Slap'),
        (QA_DIR / 'Drum_HK_QBZ' / '02_hk_f152_3q.png', 'HK416 f152 3/4 Contact'),
        (QA_DIR / 'Drum_QBZ' / '00_qbz_f135_ins.png', 'QBZ-191 f135 Slow Insert'),
        (QA_DIR / 'Drum_QBZ' / '01_qbz_f176_lock.png', 'QBZ-191 f176 Bottom-Slap'),
        (QA_DIR / 'Drum_QBZ' / '02_qbz_f211_bolt.png', 'QBZ-191 f211 Bolt-Slap'),
        (QA_DIR / 'Drum_QBZ' / '03_qbz_f176_3q.png', 'QBZ-191 f176 3/4 Contact'),
    ]),
]
build_sheet('UE 5.8 D3D12 QA — Re-Paced Large Drum Reload (M4A1 / HK416 / QBZ-191, +75% Native 1.00x)', rows_drum, 'DrumReload_Repaced_UE5_QA_Sheet.png')

# Sheet 2: Resonance Gen-2 & All Foregrips Sprint-Exit Left-Hand Recovery QA
rows_grip = [
    ('Row 1 — M4A1 + Resonance Gen-2 (angled_foregrip): super_sprint_out -> Idle Guided Recovery (Zero Pop, Weight=1.00 @ f41)', [
        (QA_DIR / 'Grip_M4A1_Resonance' / '00_f12_swing.png', 'f12 (0.20s) Swing Up'),
        (QA_DIR / 'Grip_M4A1_Resonance' / '01_f24_guide.png', 'f24 (0.40s) Guided Arc'),
        (QA_DIR / 'Grip_M4A1_Resonance' / '02_f34_align.png', 'f34 (0.57s) Direct Align'),
        (QA_DIR / 'Grip_M4A1_Resonance' / '03_f41_catch.png', 'f41 (0.68s) Locked w=1.00'),
        (QA_DIR / 'Grip_M4A1_Resonance' / '04_f48_idle_fp.png', 'f48 (0.80s) Exact Idle 1P'),
        (QA_DIR / 'Grip_M4A1_Resonance' / '05_f48_idle_3q.png', 'f48 3/4 Grip Contact'),
    ]),
    ('Row 2 — HK416 + Resonance Gen-2 (angled_foregrip): super_sprint_out -> Idle Guided Recovery', [
        (QA_DIR / 'Grip_HK416_Resonance' / '00_f12_swing.png', 'HK416 f12 Swing Up'),
        (QA_DIR / 'Grip_HK416_Resonance' / '01_f24_guide.png', 'HK416 f24 Guided Arc'),
        (QA_DIR / 'Grip_HK416_Resonance' / '02_f34_align.png', 'HK416 f34 Direct Align'),
        (QA_DIR / 'Grip_HK416_Resonance' / '03_f41_catch.png', 'HK416 f41 Locked w=1.00'),
        (QA_DIR / 'Grip_HK416_Resonance' / '04_f48_idle_fp.png', 'HK416 f48 Exact Idle 1P'),
        (QA_DIR / 'Grip_HK416_Resonance' / '05_f48_idle_3q.png', 'HK416 f48 3/4 Contact'),
    ]),
    ('Row 3 — QBZ-191 + Resonance Gen-2 (angled_foregrip): super_sprint_out -> Idle Guided Recovery', [
        (QA_DIR / 'Grip_QBZ191_Resonance' / '00_f12_swing.png', 'QBZ f12 Swing Up'),
        (QA_DIR / 'Grip_QBZ191_Resonance' / '01_f24_guide.png', 'QBZ f24 Guided Arc'),
        (QA_DIR / 'Grip_QBZ191_Resonance' / '02_f34_align.png', 'QBZ f34 Direct Align'),
        (QA_DIR / 'Grip_QBZ191_Resonance' / '03_f41_catch.png', 'QBZ f41 Locked w=1.00'),
        (QA_DIR / 'Grip_QBZ191_Resonance' / '04_f48_idle_fp.png', 'QBZ f48 Exact Idle 1P'),
        (QA_DIR / 'Grip_QBZ191_Resonance' / '05_f48_idle_3q.png', 'QBZ f48 3/4 Contact'),
    ]),
    ('Row 4 — M4A1 All Other Foregrips (Vertical, Tactical Vertical, Canted, Prism): Guided Catch & 3/4 Lock Verification', [
        (QA_DIR / 'Grip_M4A1_vertical' / '00_f30_guide.png', 'Vertical f30 Guided'),
        (QA_DIR / 'Grip_M4A1_vertical' / '02_f48_3q.png', 'Vertical f48 3/4 Lock'),
        (QA_DIR / 'Grip_M4A1_tactical_vertical' / '01_f41_catch.png', 'TacVert f41 Catch'),
        (QA_DIR / 'Grip_M4A1_tactical_vertical' / '02_f48_3q.png', 'TacVert f48 3/4 Lock'),
        (QA_DIR / 'Grip_M4A1_canted' / '02_f48_3q.png', 'Canted f48 3/4 Lock'),
        (QA_DIR / 'Grip_M4A1_prism' / '02_f48_3q.png', 'Prism f48 3/4 Lock'),
    ]),
]
build_sheet('UE 5.8 D3D12 QA — Foregrip Sprint-Exit Left-Hand Recovery (Resonance Gen-2 & All Underbarrels)', rows_grip, 'Foregrip_SprintExit_UE5_QA_Sheet.png')
