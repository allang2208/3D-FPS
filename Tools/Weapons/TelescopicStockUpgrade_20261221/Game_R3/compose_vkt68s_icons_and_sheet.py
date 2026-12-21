"""Compose:
1) All14_Junction_Preview_Grid.png (4x4 visual QA grid of all 14 fitted stocks + preserved adapters)
2) Final 1024x1024 unframed + 1254x1254 FramedFirearms icons for BOTH:
   - stock_tactical_telescopic
   - ue_svd_stock_tactical_telescopic
3) Icons_Before_After_QA.png side-by-side comparison sheet.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3")
PREV_DIR = WORK_DIR / "Preview"
ICON_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Game_R3\Icons")
(ICON_OUT / "FramedFirearms").mkdir(parents=True, exist_ok=True)

GAME_ICONS = Path(r"F:\FPSGAMEData\Content\ColdSteelData\AttachmentIcons20260913")
BACKUP_ICONS = Path(r"F:\FPSGAMEData\ArtProduction\TelescopicStockUpgrade_20261221\Backup_BeforeReplace\ColdSteelData\AttachmentIcons20260913")

MANIFEST = json.loads((WORK_DIR / "fit_manifest_14.json").read_text(encoding="utf-8"))
ORDER = [
    "M4", "AKM", "AKM_RedRidge", "QBZ191",
    "M16A2", "HK416", "A762", "PKM",
    "SVD", "M249", "LMG201", "Super90",
    "M870", "Saiga12K",
]

try:
    FONT_TITLE = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 26)
    FONT_SUB   = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 17)
    FONT_LBL   = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 19)
except Exception:
    FONT_TITLE = FONT_SUB = FONT_LBL = ImageFont.load_default()


def build_junction_grid():
    tw, th = 640, 380
    cols, rows = 4, 4
    pad = 14
    hdr = 74
    W = cols * tw + (cols + 1) * pad
    H = hdr + rows * (th + 34) + pad
    sheet = Image.new("RGB", (W, H), (14, 17, 22))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 14), "VKT-68S Game R3 — All 14 Live Tactical Telescopic Stocks Junction Inspection", fill=(238, 242, 248), font=FONT_TITLE)
    dr.text((pad, 46), "Amber / Steel-Blue = Preserved Weapon-Native Adapter/Interface Geometry (100% Untouched) | Dark = VKT-68S 4K PBR", fill=(175, 190, 210), font=FONT_SUB)

    for idx, key in enumerate(ORDER):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = hdr + r * (th + 34)
        im = Image.open(PREV_DIR / f"junc_{key}.png").convert("RGB")
        sheet.paste(im, (x, y))
        meta = MANIFEST[key]
        tr = meta["transform"]
        n_adp = sum(1 for s in meta["slots"] if s["role"] == "preserved_adapter")
        l0 = meta["lods"]["LOD0"]["tris"]
        lbl = f"{idx+1:02d}. {key} | adp={n_adp} | rms={tr['rms_mm']:.3f}mm | LOD0={l0:,}t"
        dr.rectangle([x, y + th, x + tw, y + th + 30], fill=(24, 29, 38))
        dr.text((x + 8, y + th + 5), lbl, fill=(225, 232, 242), font=FONT_LBL)

    # Legend in bottom-right empty cells
    lx = pad + 2 * (tw + pad)
    ly = hdr + 3 * (th + 34)
    dr.rectangle([lx, ly, lx + 2 * tw + pad, ly + th + 30], fill=(20, 24, 32), outline=(65, 78, 96), width=2)
    lines = [
        "FIT SUMMARY (14 / 14 LIVE STATIC MESHES):",
        "• 13 / 14 exact-topology weapons: RMS <= 0.0001 mm (exact rigid body)",
        "• A762 (decimated legacy mesh): RMS = 1.417 mm v2v, exact [0, 0, 90°]",
        "• HK416 (+5° cant), M249 (-5° cant), Super90 & M870 (+6° shotgun drop)",
        "• All 14 targets upgraded to 4 LODs (LOD0..LOD3) + 4K PBR + Wetness",
        "• Zero C++ rebuild required — exact live asset paths & adapter mats kept",
    ]
    for i, ln in enumerate(lines):
        dr.text((lx + 26, ly + 36 + i * 48), ln, fill=(220, 232, 246) if i == 0 else (182, 198, 218), font=FONT_TITLE if i == 0 else FONT_LBL)

    out_p = PREV_DIR / "All14_Junction_Preview_Grid.png"
    sheet.save(out_p)
    print("WROTE:", out_p)


def polish_stock_icon(raw_path: Path, is_svd: bool):
    """Crisp AAA gunsmith icon: rich tactical dark charcoal-graphite shadows + bright machined steel speculars!"""
    rgba = Image.open(raw_path).convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a = arr[..., 3]
    mask = a > 20

    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    if mask.any():
        p3, p98 = np.percentile(lum[mask], [3, 98])
        # Stretch luminance gently from dark charcoal floor (0.08) to bright steel rim (0.94), preserving hue/bronze!
        lum_norm = np.clip((lum - p3) / max(1e-4, p98 - p3), 0.0, 1.0)
        # S-curve tactical gunmetal contrast (keeps deep darks & recessed slots rich while rails/chamfers gleam!)
        lum_target = 0.07 + 0.87 * (lum_norm ** 1.15)
        gain = np.where(lum > 1e-4, lum_target / np.maximum(lum, 1e-4), 1.0)
        rgb_out = np.clip(rgb * gain[..., None] * 255.0, 0, 255).astype(np.uint8)
    else:
        rgb_out = arr[..., :3].astype(np.uint8)

    # Crisp edge definition for small inventory slots
    polished = Image.fromarray(np.dstack([rgb_out, a.astype(np.uint8)]), "RGBA")
    rgb_sharp = polished.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.4, percent=95, threshold=2))
    polished = Image.merge("RGBA", (*rgb_sharp.split(), polished.split()[3]))

    # Tight alpha bbox crop
    a_np = np.array(polished.split()[3])
    ys, xs = np.nonzero(a_np > 16)
    pad = 10
    crop = polished.crop((
        max(0, int(xs.min()) - pad),
        max(0, int(ys.min()) - pad),
        min(polished.width, int(xs.max()) + pad),
        min(polished.height, int(ys.max()) + pad),
    ))

    # 1) Unframed 1024x1024 RGBA (exact match to legacy 1024x1024 stock_tactical_telescopic.png!)
    unframed = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    fill_w = 890.0 if is_svd else 880.0
    sc = min(fill_w / crop.width, 760.0 / crop.height)
    rw, rh = max(1, int(round(crop.width * sc))), max(1, int(round(crop.height * sc)))
    fit = crop.resize((rw, rh), Image.Resampling.LANCZOS)
    unframed.paste(fit, ((1024 - rw) // 2, (1024 - rh) // 2), fit)

    # 2) Framed 1254x1254 RGBA using the exact outer brushed-steel riveted medallion from legacy FramedFirearms!
    tpl_path = BACKUP_ICONS / "FramedFirearms" / "stock_tactical_telescopic.png"
    if not tpl_path.exists():
        tpl_path = GAME_ICONS / "FramedFirearms" / "stock_tactical_telescopic.png"
    tpl = Image.open(tpl_path).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    # Neutral dark-charcoal brushed slate radial interior matching universal FramedFirearms medallion
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.30) * 1.8 + np.sin((xx - yy) * 0.11) * 1.1
    plate = np.zeros((H, W, 4), dtype=np.float32)
    base_lum = 20.0 + (1.0 - t_rad ** 1.40) * 28.0 + diag
    plate[..., 0] = np.clip(base_lum * 0.96, 12, 56)
    plate[..., 1] = np.clip(base_lum * 0.99, 13, 58)
    plate[..., 2] = np.clip(base_lum * 1.04, 14, 62)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")

    # Fill horizontally across the circular steel bezel (matching legacy stock_tactical_telescopic framed scale!)
    sc_m = min((inner_r * (1.90 if is_svd else 1.94)) / crop.width, (inner_r * 1.52) / crop.height)
    mw, mh = max(1, int(round(crop.width * sc_m))), max(1, int(round(crop.height * sc_m)))
    fit_m = crop.resize((mw, mh), Image.Resampling.LANCZOS)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - mw) // 2
    py = (H - mh) // 2 + 6

    alpha_m = fit_m.split()[3]
    glow = Image.new("RGBA", fit_m.size, (210, 224, 240, 105))
    glow.putalpha(alpha_m.point(lambda v: int(v * 0.30)))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=22))
    shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 240))
    shadow.putalpha(alpha_m.point(lambda v: int(v * 0.80)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))

    layer.paste(glow, (px, py), glow)
    layer.paste(shadow, (px, py + 14), shadow)
    layer.paste(fit_m, (px, py), fit_m)

    la = np.array(layer, dtype=np.float32)
    clip_mask = np.clip((inner_r * 1.02 - rr) / 3.5, 0.0, 1.0)
    la[..., 3] *= clip_mask
    layer_clipped = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")
    framed = Image.alpha_composite(med_im, layer_clipped)
    return unframed, framed


def build_icons():
    u_std, f_std = polish_stock_icon(PREV_DIR / "stock_tactical_telescopic_raw.png", is_svd=False)
    u_svd, f_svd = polish_stock_icon(PREV_DIR / "ue_svd_stock_tactical_telescopic_raw.png", is_svd=True)

    u_std.save(ICON_OUT / "stock_tactical_telescopic.png")
    f_std.save(ICON_OUT / "FramedFirearms" / "stock_tactical_telescopic.png")
    u_svd.save(ICON_OUT / "ue_svd_stock_tactical_telescopic.png")
    f_svd.save(ICON_OUT / "FramedFirearms" / "ue_svd_stock_tactical_telescopic.png")
    print("SAVED 4 UPGRADED ICONS TO:", ICON_OUT)

    # Comparison sheet (Legacy vs New for both Std & SVD)
    old_f_std = Image.open(BACKUP_ICONS / "FramedFirearms" / "stock_tactical_telescopic.png").convert("RGBA")
    old_f_svd = Image.open(BACKUP_ICONS / "FramedFirearms" / "ue_svd_stock_tactical_telescopic.png").convert("RGBA")
    cards = [
        (old_f_std, "LEGACY stock_tactical_telescopic"),
        (f_std,     "NEW VKT-68S Framed (1254)"),
        (u_std,     "NEW VKT-68S Unframed (1024)"),
        (old_f_svd, "LEGACY ue_svd_telescopic"),
        (f_svd,     "NEW SVD+VKT-68S Framed (1254)"),
        (u_svd,     "NEW SVD+VKT-68S Unframed (1024)"),
    ]
    S = 440
    pad = 20
    sheet = Image.new("RGB", (S * 3 + pad * 4, S * 2 + 140), (16, 20, 26))
    dr = ImageDraw.Draw(sheet)
    for idx, (im, lbl) in enumerate(cards):
        r, c = divmod(idx, 3)
        x = pad + c * (S + pad)
        y = 50 + r * (S + 64)
        bg = Image.new("RGBA", (S, S), (28, 33, 42, 255))
        fg = im.resize((S, S), Image.Resampling.LANCZOS)
        comp = Image.alpha_composite(bg, fg).convert("RGB")
        sheet.paste(comp, (x, y))
        dr.text((x + 6, y - 28), lbl, fill=(230, 236, 245), font=FONT_LBL)
    qa_p = PREV_DIR / "Icons_Before_After_QA.png"
    sheet.save(qa_p)
    print("WROTE:", qa_p)


if __name__ == "__main__":
    build_junction_grid()
    build_icons()
