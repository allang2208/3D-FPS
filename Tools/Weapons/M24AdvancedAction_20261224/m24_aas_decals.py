r"""Generate crisp 2K transparent military laser-etched ordnance marking PNGs for ESR-24M Concept R3."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK_DIR = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(r'D:\FPS3D\FPSGAME\Work\M24AdvancedAction_20261224\Concept_R3')
WORK_DIR.mkdir(parents=True, exist_ok=True)

def load_font(sz):
    for p in ('C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/consolab.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()

# 1) Receiver Ordnance Nomenclature Plate (M24A3 / ESR-24M · 7.62×51 NATO)
p_recv = WORK_DIR / 'decal_esr24m_receiver.png'
W, H = 1024, 320
im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
dr = ImageDraw.Draw(im)
col_hi = (206, 208, 210, 205)
col_lo = (172, 175, 178, 165)
dr.rectangle([42, 58, 56, 158], fill=col_hi)
dr.text((78, 48), 'ESR-24M', fill=col_hi, font=load_font(78))
dr.text((80, 134), 'M24A3 MODULAR CHASSIS  ·  7.62×51 NATO', fill=col_lo, font=load_font(31))
dr.line([(78, 182), (910, 182)], fill=(172, 175, 178, 115), width=2)
dr.text((80, 198), 'SN 0419-24M   ·   7075-T6 BILLET   ·   ACTION TORQUE 65 IN-LBS', fill=col_lo, font=load_font(25))
im.save(p_recv)

# 2) Trunnion Torque Spec Micro-Mark (T25 · 45 IN-LBS)
p_trun = WORK_DIR / 'decal_esr24m_torque.png'
im2 = Image.new('RGBA', (512, 160), (0, 0, 0, 0))
dr2 = ImageDraw.Draw(im2)
dr2.text((34, 28), 'T25 · 45 IN-LBS', fill=(205, 206, 208, 185), font=load_font(44))
dr2.text((36, 86), 'LOCK-COLLAR SPEC', fill=(168, 172, 175, 145), font=load_font(26))
im2.save(p_trun)
print(f'GENERATED_DECALS: {p_recv.name}, {p_trun.name}')
