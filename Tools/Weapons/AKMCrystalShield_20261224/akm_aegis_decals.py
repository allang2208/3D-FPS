"""Generate crisp white/neutral-silver military laser-etched ordnance markings for AEGIS-74MC R3 (ESR-24M standard)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK_DIR = Path(r'D:\FPS3D\FPSGAME\Work\AKM_CrystalShield_20261224\Concept_R3')
WORK_DIR.mkdir(parents=True, exist_ok=True)


def load_font(size, bold=True):
    for c in (
        r'C:\Windows\Fonts\bahnschrift.ttf',
        r'C:\Windows\Fonts\arialbd.ttf' if bold else r'C:\Windows\Fonts\arial.ttf',
    ):
        if Path(c).is_file():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


# 1. Receiver ordnance engraving (1024 x 320 transparent, ESR-24M crisp neutral white/silver laser etch)
im = Image.new('RGBA', (1024, 320), (0, 0, 0, 0))
dr = ImageDraw.Draw(im)
col = (224, 226, 228, 228)
col_sub = (188, 192, 196, 195)
dr.rectangle([28, 36, 38, 268], fill=(215, 218, 222, 220))
dr.text((64, 34), 'AEGIS-74MC', font=load_font(88, True), fill=col)
dr.text((66, 134), 'MODULAR CRYSTAL-SHIELD CHASSIS  //  7.62x39', font=load_font(34, False), fill=col_sub)
dr.line([66, 186, 945, 186], fill=(175, 179, 184, 155), width=3)
dr.text((66, 206), 'SN A74-MC07   7075-T6 BILLET   ACTION TORQUE 45 IN-LBS', font=load_font(30, False), fill=col_sub)
im.save(WORK_DIR / 'decal_aegis74mc_receiver.png')

# 2. Trunnion clamp block torque engraving (512 x 200 transparent, ESR-24M Panel B style!)
im2 = Image.new('RGBA', (512, 200), (0, 0, 0, 0))
dr2 = ImageDraw.Draw(im2)
dr2.text((22, 26), 'T25 · 45 IN-LBS', font=load_font(58, True), fill=col)
dr2.line([22, 102, 476, 102], fill=(195, 200, 206, 180), width=4)
dr2.text((22, 122), 'LOCK COLLAR SPEC · TI-6AL-4V', font=load_font(28, False), fill=col_sub)
im2.save(WORK_DIR / 'decal_aegis74mc_bridge.png')

# 3. Starboard AKM S / A / F fire-selector laser engraving (320 x 260 transparent)
im3 = Image.new('RGBA', (320, 260), (0, 0, 0, 0))
dr3 = ImageDraw.Draw(im3)
dr3.text((24, 16), 'SAFE', font=load_font(34, True), fill=col_sub)
dr3.text((24, 96), 'AUTO', font=load_font(40, True), fill=col)
dr3.text((24, 178), 'SEMI', font=load_font(40, True), fill=col)
dr3.line([156, 36, 198, 36], fill=col_sub, width=4)
dr3.line([156, 118, 198, 118], fill=col, width=4)
dr3.line([156, 200, 198, 200], fill=col, width=4)
im3.save(WORK_DIR / 'decal_aegis74mc_selector.png')
print('DECALS_R3_OK', WORK_DIR / 'decal_aegis74mc_receiver.png')
