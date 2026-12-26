"""Install verified 768x384 fabric icons, compose Blender QA sheet, wire items.json world_mesh & DefaultGame.ini AlwaysCook."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SRC_ICONS = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Items\TailoringFabrics20261225\Icons")
DST_ICONS = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\TailoringFabrics20261225")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

FABRICS = [
    ("tailor_fabric_linen",     "SM_TailorFabric_Linen",     "粗亚麻布 (+0%)"),
    ("tailor_fabric_canvas",    "SM_TailorFabric_Canvas",    "加密帆布 (+2%)"),
    ("tailor_fabric_leather",   "SM_TailorFabric_Leather",   "熟制柔革 (+4%)"),
    ("tailor_fabric_wool",      "SM_TailorFabric_Wool",      "精纺呢绒 (+6%)"),
    ("tailor_fabric_runesilk",  "SM_TailorFabric_Runesilk",  "符纹秘丝 (+8%)"),
    ("tailor_fabric_starweave", "SM_TailorFabric_Starweave", "星银织锦 (+10%)"),
]


def main():
    # 1. Install 768x384 RGBA icons into Content/ColdSteelData/Icons/
    for fid, _, _ in FABRICS:
        shutil.copy2(SRC_ICONS / f"{fid}.png", DST_ICONS / f"{fid}.png")
    print("INSTALLED_ICONS", len(FABRICS))

    # 2. Compose 3x2 Cold-Steel QA Contact Sheet
    cw, ch = 560, 324
    pad = 24
    sheet = Image.new("RGB", (cw * 3 + pad * 4, ch * 2 + pad * 3 + 56), (17, 22, 31))
    draw = ImageDraw.Draw(sheet)
    try:
        f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 24)
        f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 18)
    except Exception:
        f_title = f_sub = ImageFont.load_default()
    draw.text((pad, 14), "FPSGAME 六档裁缝核心面料 3D 高模与 AgX 棚拍总览 (2:1 · 768×384)", fill=(235, 240, 248), font=f_title)
    for idx, (fid, sm, lbl) in enumerate(FABRICS):
        col, row = idx % 3, idx // 3
        x0 = pad + col * (cw + pad)
        y0 = 56 + pad + row * (ch + pad)
        draw.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=10, fill=(21, 28, 41), outline=(46, 58, 76), width=2)
        im = Image.open(SRC_ICONS / f"{fid}.png").convert("RGBA")
        im_rs = im.resize((500, 250), Image.Resampling.LANCZOS)
        sheet.paste(im_rs, (x0 + 30, y0 + 16), im_rs)
        draw.line([(x0 + 16, y0 + ch - 48), (x0 + cw - 16, y0 + ch - 48)], fill=(46, 58, 76), width=1)
        draw.text((x0 + 20, y0 + ch - 38), f"{lbl}  ·  {sm}", fill=(214, 224, 238), font=f_sub)
    out_sheet = REVIEW_DIR / "FabricBolts_Blender_QA.png"
    sheet.save(out_sheet)
    print("SAVED_SHEET", out_sheet)

    # 3. Surgical update of world_mesh in Content/ColdSteelData/items.json
    items_fp = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\items.json")
    data = json.loads(items_fp.read_text(encoding="utf-8"))
    updated = 0
    for fid, sm, _ in FABRICS:
        if fid in data:
            data[fid]["world_mesh"] = f"/Game/Items/TailoringFabrics20261225/Meshes/{sm}.{sm}"
            updated += 1
    items_fp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UPDATED_ITEMS_JSON", updated)

    # 4. Ensure /Game/Items/TailoringFabrics20261225 is in Config/DefaultGame.ini AlwaysCook
    ini_fp = Path(r"D:\FPS3D\FPSGAME\Config\DefaultGame.ini")
    ini_txt = ini_fp.read_text(encoding="utf-8")
    entry = '+DirectoriesToAlwaysCook=(Path="/Game/Items/TailoringFabrics20261225")'
    if entry not in ini_txt:
        anchor = '+DirectoriesToAlwaysCook=(Path="/Game/Items/WildlifeLoot20261207")'
        if anchor not in ini_txt:
            raise RuntimeError("Anchor not found in DefaultGame.ini")
        ini_txt = ini_txt.replace(anchor, anchor + "\n" + entry, 1)
        ini_fp.write_text(ini_txt, encoding="utf-8")
        print("ADDED_ALWAYS_COOK")
    else:
        print("ALWAYS_COOK_ALREADY_PRESENT")


if __name__ == "__main__":
    main()
