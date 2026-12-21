"""Compose crisp UE 5.8 D3D12 Before-vs-After & Mod Compatibility Delivery Plates for Upgraded QJB-201."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

INSP = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\Inspect")
VER  = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\Verify")
QA   = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\PBR_QA")
REV  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\LMG201Upgrade_20261221")
ART  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5ebb8c33-c274-4b27-b951-b7c260138b10\LMG201_Upgrade_R1")
REV.mkdir(parents=True, exist_ok=True)
ART.mkdir(parents=True, exist_ok=True)

def load_font(sz):
    for p in (r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if Path(p).exists():
            try: return ImageFont.truetype(p, sz)
            except Exception: pass
    return ImageFont.load_default()

F_TITLE = load_font(26)
F_LBL   = load_font(18)

def composite_on_dark(path, target_w=880, target_h=340, bg=(24, 27, 32)):
    im = Image.open(path).convert("RGBA")
    # Crop transparent border tightly with small padding so silhouette fills cell cleanly
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    scale = min((target_w - 32) / max(1, im.width), (target_h - 46) / max(1, im.height))
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    im_r = im.resize((nw, nh), Image.LANCZOS)
    cell = Image.new("RGBA", (target_w, target_h), (*bg, 255))
    cell.alpha_composite(im_r, ((target_w - nw) // 2, 38 + (target_h - 44 - nh) // 2))
    return cell.convert("RGB")

# Plate 1: Live UE 5.8 D3D12 Before vs After (3 configurations!)
rows = [
    ("FACTORY 40-RD MAG",       INSP / "D3D12_Current_FactoryMag.png", VER / "D3D12_After_FactoryMag.png"),
    ("150-RD CORDURA + BELT",   INSP / "D3D12_Current_ClothBox.png",   VER / "D3D12_After_ClothBox.png"),
    ("75-RD LARGE DRUM",        INSP / "D3D12_Current_LargeDrum.png",  VER / "D3D12_After_LargeDrum.png"),
]
W, H = 1820, 1120
p1 = Image.new("RGB", (W, H), (16, 18, 22))
dr1 = ImageDraw.Draw(p1)
dr1.text((24, 16), "QJB-201 (ue_lmg201) — LIVE UE 5.8 D3D12 BEFORE vs AFTER UPGRADE (94->16 SLOTS, 4K PBR, 4 LODs)", fill=(235, 240, 246), font=F_TITLE)

for ri, (tag, b_path, a_path) in enumerate(rows):
    y = 62 + ri * 350
    c_b = composite_on_dark(b_path, 880, 336)
    c_a = composite_on_dark(a_path, 880, 336)
    ImageDraw.Draw(c_b).text((16, 10), f"BEFORE (LEGACY 94 SLOTS) — {tag}", fill=(215, 130, 120), font=F_LBL)
    ImageDraw.Draw(c_a).text((16, 10), f"AFTER (4K PBR / 16 SLOTS / 4 LODs) — {tag}", fill=(135, 225, 165), font=F_LBL)
    p1.paste(c_b, (20, y))
    p1.paste(c_a, (920, y))

p1_out = VER / "QJB201_UE5_D3D12_BeforeVsAfter.png"
p1.save(p1_out)
p1.save(REV / p1_out.name)
p1.save(ART / p1_out.name)

# Plate 2: Live UE 5.8 D3D12 Aftermarket Mod Compatibility + Refreshed Official Icon
p2 = Image.new("RGB", (1820, 760), (16, 18, 22))
dr2 = ImageDraw.Draw(p2)
dr2.text((24, 16), "QJB-201 — LIVE UE 5.8 D3D12 MOD COMPATIBILITY & REFRESHED OFFICIAL ICON", fill=(235, 240, 246), font=F_TITLE)

c_m1 = composite_on_dark(VER / "D3D12_After_Mod_V5Stock_VEX_RedDot.png", 880, 330)
c_m2 = composite_on_dark(VER / "D3D12_After_Mod_VKT68S_Brake_ResGrip.png", 880, 330)
c_ib = composite_on_dark(INSP / "Before_ue_lmg201_icon.png", 880, 330)
c_ia = composite_on_dark(Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_lmg201.png"), 880, 330)

ImageDraw.Draw(c_m1).text((16, 10), "MOD BUILD 1: MULTI-CAL SUPPRESSOR + RED DOT + CANTED + V5 STOCK + CORDURA", fill=(165, 215, 245), font=F_LBL)
ImageDraw.Draw(c_m2).text((16, 10), "MOD BUILD 2: COMP BRAKE + PRISM 2X + RESONANCE + VKT-68S + PHANTOM GRIP + DRUM", fill=(165, 215, 245), font=F_LBL)
ImageDraw.Draw(c_ib).text((16, 10), "OFFICIAL ICON BEFORE (ue_lmg201.png)", fill=(215, 130, 120), font=F_LBL)
ImageDraw.Draw(c_ia).text((16, 10), "OFFICIAL ICON AFTER (ue_lmg201.png)", fill=(135, 225, 165), font=F_LBL)

p2.paste(c_m1, (20, 62));  p2.paste(c_m2, (920, 62))
p2.paste(c_ib, (20, 412)); p2.paste(c_ia, (920, 412))

p2_out = VER / "QJB201_UE5_D3D12_ModCompatibility.png"
p2.save(p2_out)
p2.save(REV / p2_out.name)
p2.save(ART / p2_out.name)

# Also copy Cycles 6-Panel PBR QA sheet into artifact folder so delivery doc embeds it cleanly!
import shutil
shutil.copy2(QA / "QJB201_Cycles_PBR_QA_6Panel.png", ART / "QJB201_Cycles_PBR_QA_6Panel.png")
print("DELIVERY_PLATES_SAVED_OK:", p1_out, p2_out)
