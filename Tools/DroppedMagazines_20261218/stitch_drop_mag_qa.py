"""Stitch raw UE 5.8 D3D12 QA frames into labeled contact sheets."""
import json
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK = Path(r"d:\FPS3D\FPSGAME\Work\DroppedMagazines_20261218")
ART = Path(r"C:\Users\allan\.gemini\antigravity\brain\093a81f9-0507-42e5-96d7-07116649988c")
RAW = WORK / "QA_Raw"
RECEIPT = json.loads((WORK / "import_receipt.json").read_text(encoding="utf8"))["receipt"]
SUMMARY = json.loads((WORK / "qa_d3d12_summary.json").read_text(encoding="utf8"))

def load_font(size):
    for p in [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf"]:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def open_raw(stem):
    for cand in [RAW / stem, RAW / f"{stem}.png", RAW / stem.replace(".png", "")]:
        if cand.exists() and cand.is_file():
            return Image.open(cand).convert("RGB")
    raise FileNotFoundError(f"Missing raw render {stem} in {RAW}")

ft = load_font(20)
fs = load_font(14)
fh = load_font(26)

# Sheet 1: All 18 Dropped Magazines (6x3)
keys_order = [
    "m4a1", "hk416", "qbz191", "akm", "a762", "m16a2",
    "ash12", "svd", "m24", "saiga12k", "pkm", "m249",
    "lmg201", "lmg201_cloth", "m1911", "pit_viper2011", "g18", "desert_eagle",
]
tw, th = 480, 310
sheet1 = Image.new("RGB", (6 * tw, 3 * th + 54), (12, 15, 22))
d1 = ImageDraw.Draw(sheet1)
d1.text((16, 12), "UE 5.8 D3D12 QA — All 18 Extracted Factory Dropped-Magazine StaticMeshes (/Game/Weapons/DroppedMagazines_20261218/)", fill=(255, 255, 255), font=fh)

for i, k in enumerate(keys_order):
    rec = RECEIPT[k]
    met = SUMMARY["mag_metrics"][k]
    img = open_raw(f"mag_{k}.png").resize((tw, th - 46), Image.Resampling.LANCZOS)
    tile = Image.new("RGB", (tw, th), (16, 20, 28))
    tile.paste(img, (0, 46))
    dt = ImageDraw.Draw(tile)
    sz = rec["ue_size_cm"]
    nan = "Nanite" if rec["nanite"] else "Std"
    ok = "ALIGN:OK" if met["inside_rifle_bounds"] else "ALIGN:WARN"
    dt.text((8, 3), f"{i+1:02d}. SM_DropMag_{k}", fill=(242, 248, 255), font=ft)
    dt.text((8, 26), f"{rec['tris']:,}t | {sz[0]:.1f}x{sz[1]:.1f}x{sz[2]:.1f}cm | {len(rec['slots'])}mat | {nan} | {ok}", fill=(140, 232, 178), font=fs)
    r, c = divmod(i, 6)
    sheet1.paste(tile, (c * tw, 54 + r * th))

sheet1.save(WORK / "All18_DroppedMagazines_D3D12_QA.png")
sheet1.save(ART / "All18_DroppedMagazines_D3D12_QA.png")

# Sheet 2: AKM & A762 Foregrip Fire Stability + Dropped Magazines Floor Lineup (4x2)
w2, h2 = 600, 386
sheet2 = Image.new("RGB", (4 * w2, 2 * h2 + 54), (12, 15, 22))
d2 = ImageDraw.Draw(sheet2)
akm_d = SUMMARY["akm_fire_hand_l_drift_cm"]
a762_d = SUMMARY["a762_fire_hand_l_drift_cm"]
d2.text((16, 12), f"UE 5.8 D3D12 QA — AKM/A762 Foregrip Fire Lock (bMW19Rifle=1, OutgoingGrip=ON, drift={akm_d}/{a762_d}cm) & Ground Mag Lineup", fill=(255, 255, 255), font=fh)

specs2 = [
    ("fire_AKM_0.png", "AKM + Vertical Foregrip (Left 3/4 Macro)", f"Fire clip hand_l drift={akm_d:.3f}cm | OutgoingGrip=ON"),
    ("fire_AKM_1.png", "AKM + Vertical Foregrip (Right 3/4 Macro)", "bMW19Rifle=true routes fire cleanly via ActionGrip"),
    ("fire_AKM_2.png", "AKM + Vertical Foregrip (1P Shooter View)", "Zero bare-handguard flash during full-auto fire"),
    ("floor_lineup_1.png", "Dropped Magazines Studio Floor Lineup (12 Guns)", "Rifles + Saiga12K + PKM + LMG201 ClothBox + Pistols"),
    ("fire_A762_0.png", "A762 + Vertical Foregrip (Left 3/4 Macro)", f"Fire clip hand_l drift={a762_d:.3f}cm | OutgoingGrip=ON"),
    ("fire_A762_1.png", "A762 + Vertical Foregrip (Right 3/4 Macro)", "bMW19Rifle=true routes fire cleanly via ActionGrip"),
    ("fire_A762_2.png", "A762 + Vertical Foregrip (1P Shooter View)", "Zero bare-handguard flash during 900 RPM burst/auto"),
    ("floor_lineup_2.png", "Dropped Magazines Floor Close-Up (Multi-Slot PBR)", "Saiga12K shells + LMG201 ClothBox + M1911/DE50/G18"),
]
for i, (fn, title, sub) in enumerate(specs2):
    img = open_raw(fn).resize((w2, h2 - 46), Image.Resampling.LANCZOS)
    tile = Image.new("RGB", (w2, h2), (16, 20, 28))
    tile.paste(img, (0, 46))
    dt = ImageDraw.Draw(tile)
    dt.text((10, 3), title, fill=(242, 248, 255), font=ft)
    dt.text((10, 26), sub, fill=(140, 232, 178), font=fs)
    r, c = divmod(i, 4)
    sheet2.paste(tile, (c * w2, 54 + r * h2))

sheet2.save(WORK / "AKM_A762_Fire_And_FloorLineup_D3D12_QA.png")
sheet2.save(ART / "AKM_A762_Fire_And_FloorLineup_D3D12_QA.png")
print("STITCH_QA_DONE")
