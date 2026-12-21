"""Compose final live UE 5.8 D3D12 SM6 multi-weapon delivery plates:
1) VKT68S_Game_R3_01_All14_Weapons_D3D12.png — 17 live D3D12 SM6 weapon renders (all 14 stock assets + 3 legendary bodies!)
2) VKT68S_Game_R3_02_StockJunction_Closeups.png — tight zoomed-in crops of the stock + receiver junction on all 14 weapons + new Gunsmith Icons!
Copies both to F:\FPSGAMEData\ArtReviews\Weapons\TelescopicStockUpgrade_20261221\Game_R3\ and Conversation Artifact dir.
"""
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

D3D_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3\D3D12")
ICON_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Game_R3\Icons")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\TelescopicStockUpgrade_20261221\Game_R3")
ART_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\5ebb8c33-c274-4b27-b951-b7c260138b10\TelescopicStock_Game_R3")
REV_DIR.mkdir(parents=True, exist_ok=True)
ART_DIR.mkdir(parents=True, exist_ok=True)

SHOTS = [
    ("01_M4A1_Factory.png",       "01. M4A1 (Factory)"),
    ("02_M4A1_FrostArcane.png",   "02. M4A1 (Frost Arcane)"),
    ("03_AKM_Factory.png",        "03. AKM (Factory)"),
    ("04_AKM_RedRidge.png",       "04. AKM Red Ridge (R23)"),
    ("05_AKM_BlackFalcon.png",    "05. AKM Black Falcon"),
    ("06_QBZ191_Factory.png",     "06. QBZ-191"),
    ("07_M16A2_Factory.png",      "07. M16A2"),
    ("08_HK416_Factory.png",      "08. HK416 (Factory)"),
    ("09_HK416_SilentHunter.png", "09. HK416 Silent Hunter"),
    ("10_A762_Factory.png",       "10. A762"),
    ("11_PKM.png",                "11. PKM (Upgraded 4K)"),
    ("12_SVD.png",                "12. SVD (+Steel Adapter)"),
    ("13_M249.png",               "13. M249 SAW"),
    ("14_LMG201.png",             "14. LMG201"),
    ("15_Super90.png",            "15. Super90 (+6° Drop)"),
    ("16_M870.png",               "16. M870 (+6° Drop)"),
    ("17_Saiga12K.png",           "17. Saiga-12K"),
]

try:
    FT_T = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 28)
    FT_S = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 18)
    FT_L = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 19)
except Exception:
    FT_T = FT_S = FT_L = ImageFont.load_default()


def crop_weapon_tight(im: Image.Image, pad_frac=0.06):
    arr = np.array(im.convert("RGBA"))
    if arr[..., 3].min() < 250:
        mask = arr[..., 3] > 18
    else:
        bg = arr[0, 0, :3].astype(np.int16)
        diff = np.abs(arr[..., :3].astype(np.int16) - bg).sum(axis=2)
        mask = diff > 20
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return im.convert("RGBA"), (0, 0, im.width, im.height)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    return im.convert("RGBA"), (x0, y0, x1, y1)


def fit_on_card(im_rgba: Image.Image, bbox, cw, ch, bg_rgb=(20, 24, 31)):
    x0, y0, x1, y1 = bbox
    pw = max(12, int((x1 - x0) * 0.05))
    ph = max(12, int((y1 - y0) * 0.08))
    crop = im_rgba.crop((max(0, x0 - pw), max(0, y0 - ph), min(im_rgba.width, x1 + pw), min(im_rgba.height, y1 + ph)))
    sc = min((cw - 20) / crop.width, (ch - 18) / crop.height)
    nw, nh = max(1, int(crop.width * sc)), max(1, int(crop.height * sc))
    rs = crop.resize((nw, nh), Image.Resampling.LANCZOS)
    card = Image.new("RGBA", (cw, ch), (*bg_rgb, 255))
    card.paste(rs, ((cw - nw) // 2, (ch - nh) // 2), rs)
    return card.convert("RGB")


def stock_zoom_card(im_rgba: Image.Image, bbox, cw, ch, bg_rgb=(20, 24, 31)):
    """Zoom tightly into the rear 44% of the weapon (ColdSteelWeaponIconCatalog always orients muzzle-LEFT, stock-RIGHT!)."""
    x0, y0, x1, y1 = bbox
    w = max(1, x1 - x0)
    h = max(1, y1 - y0)
    arr = np.array(im_rgba)
    mask = arr[..., 3] > 18 if arr[..., 3].min() < 250 else (np.abs(arr[..., :3].astype(np.int16) - arr[0, 0, :3]).sum(2) > 20)
    sx0 = max(0, x1 - int(w * 0.44))
    sx1 = min(im_rgba.width, x1 + int(w * 0.02))
    sub_ys = np.nonzero(mask[:, sx0:sx1])[0]
    if len(sub_ys):
        sy0 = max(0, int(sub_ys.min()) - int(h * 0.06))
        sy1 = min(im_rgba.height, int(sub_ys.max()) + int(h * 0.06))
    else:
        sy0, sy1 = y0, y1
    return fit_on_card(im_rgba, (sx0, sy0, sx1, sy1), cw, ch, bg_rgb=bg_rgb)


def main():
    # Sheet 1: Full-weapon live UE 5.8 D3D12 SM6 grid (17 weapons in 3x6 = 18 cells; cell 18 = New Gunsmith Icons!)
    cols, rows = 3, 6
    cw, ch = 760, 290
    pad = 14
    hdr = 78
    W = cols * cw + (cols + 1) * pad
    H = hdr + rows * (ch + 32) + pad
    s1 = Image.new("RGB", (W, H), (13, 16, 22))
    dr1 = ImageDraw.Draw(s1)
    dr1.text((pad, 14), "VKT-68S Tactical Telescopic Stock — Live UE 5.8 D3D12 SM6 Verification (All 14 Stock Assets + 3 Legendary Bodies)", fill=(238, 244, 250), font=FT_T)
    dr1.text((pad, 48), "Cold-restarted UE 5.8 D3D12 offscreen renders | 4K PBR (BaseColor + NormalDX + ORM) | 4 LODs | WeaponWetness + 5 DA_*_WetMaterials | M249 icon-light aligned", fill=(170, 188, 210), font=FT_S)

    loaded = []
    for idx, (fn, lbl) in enumerate(SHOTS):
        p = D3D_DIR / fn
        assert p.exists(), f"Missing D3D12 render: {p}"
        im_rgba, bbox = crop_weapon_tight(Image.open(p))
        loaded.append((lbl, im_rgba, bbox))
        r, c = divmod(idx, cols)
        x = pad + c * (cw + pad)
        y = hdr + r * (ch + 32)
        card = fit_on_card(im_rgba, bbox, cw, ch)
        s1.paste(card, (x, y))
        dr1.rectangle([x, y + ch, x + cw, y + ch + 28], fill=(24, 30, 40))
        dr1.text((x + 10, y + ch + 4), lbl, fill=(228, 235, 245), font=FT_L)

    # Cell 18 (row 5, col 2): Upgraded Gunsmith Icons (Std Framed + SVD Framed)
    x18 = pad + 2 * (cw + pad)
    y18 = hdr + 5 * (ch + 32)
    dr1.rectangle([x18, y18, x18 + cw, y18 + ch], fill=(20, 24, 31))
    ic1 = Image.open(ICON_DIR / "FramedFirearms" / "stock_tactical_telescopic.png").convert("RGBA").resize((260, 260), Image.Resampling.LANCZOS)
    ic2 = Image.open(ICON_DIR / "FramedFirearms" / "ue_svd_stock_tactical_telescopic.png").convert("RGBA").resize((260, 260), Image.Resampling.LANCZOS)
    bg1 = Image.new("RGBA", (260, 260), (20, 24, 31, 255))
    s1.paste(Image.alpha_composite(bg1, ic1).convert("RGB"), (x18 + 70, y18 + 15))
    s1.paste(Image.alpha_composite(bg1, ic2).convert("RGB"), (x18 + 430, y18 + 15))
    dr1.rectangle([x18, y18 + ch, x18 + cw, y18 + ch + 28], fill=(24, 30, 40))
    dr1.text((x18 + 10, y18 + ch + 4), "18. Upgraded Gunsmith Icons (Universal VKT-68S & SVD Adapter)", fill=(245, 215, 140), font=FT_L)

    out1 = REV_DIR / "VKT68S_Game_R3_01_All14_Weapons_D3D12.png"
    s1.save(out1)
    shutil.copy2(out1, ART_DIR / out1.name)
    print("WROTE:", out1)

    # Sheet 2: Close-up Stock-to-Receiver Junction Crops (all 14 distinct stock assets in 4x4 grid!)
    distinct_14 = [0, 2, 3, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16]  # indices in loaded for the 14 unique stock meshes
    cols2, rows2 = 4, 4
    zw, zh = 560, 340
    W2 = cols2 * zw + (cols2 + 1) * pad
    H2 = hdr + rows2 * (zh + 32) + pad
    s2 = Image.new("RGB", (W2, H2), (13, 16, 22))
    dr2 = ImageDraw.Draw(s2)
    dr2.text((pad, 14), "VKT-68S Game R3 — Stock-to-Receiver Junction Close-Ups (Live UE 5.8 D3D12 SM6 — All 14 Live Stock Assets)", fill=(238, 244, 250), font=FT_T)
    dr2.text((pad, 48), "Rear 44% tight crop verifying seamless mating across AR buffer tubes, AKM/PKM/SVD/LMG trunnions, QBZ191/M16/HK416 interfaces & Super90/M870 +6° drop necks", fill=(170, 188, 210), font=FT_S)

    for slot_i, src_idx in enumerate(distinct_14):
        lbl, im_rgba, bbox = loaded[src_idx]
        r, c = divmod(slot_i, cols2)
        x = pad + c * (zw + pad)
        y = hdr + r * (zh + 32)
        zcard = stock_zoom_card(im_rgba, bbox, zw, zh)
        s2.paste(zcard, (x, y))
        dr2.rectangle([x, y + zh, x + zw, y + zh + 28], fill=(24, 30, 40))
        dr2.text((x + 10, y + zh + 4), lbl, fill=(228, 235, 245), font=FT_L)

    # Bottom-right 2 cells: Unframed & Framed Icons Showcase
    lx = pad + 2 * (zw + pad)
    ly = hdr + 3 * (zh + 32)
    dr2.rectangle([lx, ly, lx + 2 * zw + pad, ly + zh + 28], fill=(20, 24, 32), outline=(65, 80, 100), width=2)
    u1 = Image.open(ICON_DIR / "stock_tactical_telescopic.png").convert("RGBA").resize((250, 250), Image.Resampling.LANCZOS)
    f1 = Image.open(ICON_DIR / "FramedFirearms" / "stock_tactical_telescopic.png").convert("RGBA").resize((250, 250), Image.Resampling.LANCZOS)
    u2 = Image.open(ICON_DIR / "ue_svd_stock_tactical_telescopic.png").convert("RGBA").resize((250, 250), Image.Resampling.LANCZOS)
    f2 = Image.open(ICON_DIR / "FramedFirearms" / "ue_svd_stock_tactical_telescopic.png").convert("RGBA").resize((250, 250), Image.Resampling.LANCZOS)
    bg2 = Image.new("RGBA", (250, 250), (24, 29, 38, 255))
    for i, (im_ic, cap) in enumerate([(u1, "Std Unframed"), (f1, "Std Framed"), (u2, "SVD Unframed"), (f2, "SVD Framed")]):
        ix = lx + 28 + i * 270
        iy = ly + 42
        s2.paste(Image.alpha_composite(bg2, im_ic).convert("RGB"), (ix, iy))
        dr2.text((ix + 58, iy + 260), cap, fill=(215, 225, 240), font=FT_L)
    dr2.text((lx + 28, ly + 10), "UPGRADED GUNSMITH ATTACHMENT ICONS (1024x1024 RGBA + 1254x1254 FramedFirearms):", fill=(245, 215, 140), font=FT_L)

    out2 = REV_DIR / "VKT68S_Game_R3_02_StockJunction_Closeups.png"
    s2.save(out2)
    shutil.copy2(out2, ART_DIR / out2.name)
    print("WROTE:", out2)


if __name__ == "__main__":
    main()
