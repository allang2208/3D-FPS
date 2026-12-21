"""Build Before/After + PKM side-by-side + zoomed receiver-junction D3D12 proof sheet for M249StockFix_20261221."""
import os
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont

WORK_RAW = r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\StockFix\D3D12"
BEFORE_RAW = r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\FullModAudit\Raw"
REVIEW_DIR = r"F:\FPSGAMEData\ArtReviews\Weapons\M249StockFix_20261221"
ARTIFACT_DIR = r"C:\Users\allan\.gemini\antigravity\brain\5ebb8c33-c274-4b27-b951-b7c260138b10\M249_Stocks_Fix"
os.makedirs(REVIEW_DIR, exist_ok=True)
os.makedirs(ARTIFACT_DIR, exist_ok=True)

FONT_PATH = r"C:\Windows\Fonts\msyhbd.ttc"
if not os.path.exists(FONT_PATH):
    FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"

font_title = ImageFont.truetype(FONT_PATH, 26)
font_lbl = ImageFont.truetype(FONT_PATH, 19)
font_sub = ImageFont.truetype(FONT_PATH, 15)

def load_on_bg(path, bg=(26, 30, 38)):
    im = Image.open(path).convert("RGBA")
    canvas = Image.new("RGBA", im.size, bg + (255,))
    canvas.alpha_composite(im)
    return canvas.convert("RGB")

def stock_crop(path, bg=(26, 30, 38), right_frac=0.42):
    im = Image.open(path).convert("RGBA")
    arr = np.array(im)
    ys, xs = np.where(arr[..., 3] > 20)
    if len(xs) == 0:
        return load_on_bg(path, bg)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    w = x1 - x0
    h = y1 - y0
    cx0 = max(0, int(x1 - w * right_frac))
    cx1 = min(im.width, x1 + 14)
    cy0 = max(0, int(y0 + h * 0.14))
    cy1 = min(im.height, int(y0 + h * 0.78))
    crop = im.crop((cx0, cy0, cx1, cy1))
    canvas = Image.new("RGBA", crop.size, bg + (255,))
    canvas.alpha_composite(crop)
    return canvas.convert("RGB")

def fit_box(img, bw, bh, bg=(26, 30, 38)):
    out = Image.new("RGB", (bw, bh), bg)
    s = min((bw - 16) / img.width, (bh - 16) / img.height)
    nw, nh = max(1, int(img.width * s)), max(1, int(img.height * s))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    out.paste(resized, ((bw - nw) // 2, (bh - nh) // 2))
    return out

def measure_stock_luma(path):
    im = Image.open(path).convert("RGBA")
    arr = np.array(im, dtype=np.float32)
    ys, xs = np.where(arr[..., 3] > 200)
    if len(xs) == 0:
        return 0.0
    x0, x1 = int(xs.min()), int(xs.max())
    # Stock occupies rightmost ~24% of weapon silhouette
    mask = (arr[..., 3] > 200)
    xx = np.arange(im.width)[None, :]
    smask = mask & (xx >= x1 - int((x1 - x0) * 0.22))
    if not np.any(smask):
        return 0.0
    rgb = arr[..., :3][smask]
    luma = 0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2]
    return float(np.mean(luma))

# Measure luminance stats for proof
luma_stats = {
    "M249_core_before": round(measure_stock_luma(os.path.join(BEFORE_RAW, "M249_stock_core.png")), 1),
    "M249_core_after": round(measure_stock_luma(os.path.join(WORK_RAW, "M249_Core_After.png")), 1),
    "PKM_core_ref": round(measure_stock_luma(os.path.join(BEFORE_RAW, "PKM_stock_core.png")), 1),
    "M249_leg_before": round(measure_stock_luma(os.path.join(BEFORE_RAW, "M249_stock_legendary.png")), 1),
    "M249_leg_after": round(measure_stock_luma(os.path.join(WORK_RAW, "M249_V5_Legendary_After.png")), 1),
    "PKM_leg_v5_ref": round(measure_stock_luma(os.path.join(BEFORE_RAW, "PKM_stock_legendary.png")), 1),
}

# Compose 3x3 high-res proof plate
CW, CH = 620, 290
PAD = 16
TOP = 64
W = PAD + 3 * (CW + PAD)
H = TOP + 3 * (CH + PAD) + PAD
sheet = Image.new("RGB", (W, H), (16, 19, 24))
draw = ImageDraw.Draw(sheet)
draw.text((24, 16), "M249 后托双项修复 UE 5.8 D3D12 实机验收（Before / After / PKM 参照 / 枪身接口特写）", fill=(238, 242, 248), font=font_title)

panels = [
    # Row 0: Legendary Stock
    (0, 0, "1. 修复前 · M249 旧版传说后托 (V1-V4 / 1 LOD)", (245, 160, 95), load_on_bg(os.path.join(BEFORE_RAW, "M249_stock_legendary.png"))),
    (0, 1, "2. 修复后 · M249 正式 V5 传说后托 (4 LODs · 1.20x)", (110, 235, 155), load_on_bg(os.path.join(WORK_RAW, "M249_V5_Legendary_After.png"))),
    (0, 2, "3. 参照 · PKM 正式 V5 传说后托 (同标准)", (155, 200, 245), load_on_bg(os.path.join(BEFORE_RAW, "PKM_stock_legendary.png"))),
    # Row 1: Core Stock
    (1, 0, f"4. 修复前 · M249 镂空轻型托死黑 (均亮 {luma_stats['M249_core_before']})", (245, 120, 120), load_on_bg(os.path.join(BEFORE_RAW, "M249_stock_core.png"))),
    (1, 1, f"5. 修复后 · M249 镂空轻型托哑光灰 (均亮 {luma_stats['M249_core_after']} · 4 LODs)", (110, 235, 155), load_on_bg(os.path.join(WORK_RAW, "M249_Core_After.png"))),
    (1, 2, f"6. 参照 · PKM 镂空轻型托哑光灰 (均亮 {luma_stats['PKM_core_ref']})", (155, 200, 245), load_on_bg(os.path.join(BEFORE_RAW, "PKM_stock_core.png"))),
    # Row 2: Zoomed Junctions + Full-Mod Showcase
    (2, 0, "7. 实机特写 · M249 × V5 传说后托 -5° 机匣接口", (255, 215, 115), stock_crop(os.path.join(WORK_RAW, "M249_V5_Legendary_After.png"), right_frac=0.42)),
    (2, 1, "8. 实机特写 · M249 × 镂空轻型托表面材质/接缝", (255, 215, 115), stock_crop(os.path.join(WORK_RAW, "M249_Core_After.png"), right_frac=0.38)),
    (2, 2, "9. 满改联装 · V5 传说托 + VEX重消 + 斜握 + 全景红点", (180, 240, 200), load_on_bg(os.path.join(WORK_RAW, "M249_V5_FullMod_Showcase.png"))),
]

for r, c, title, col, img in panels:
    x = PAD + c * (CW + PAD)
    y = TOP + r * (CH + PAD)
    draw.rectangle([x, y, x + CW, y + CH], fill=(26, 30, 38), outline=(58, 66, 82), width=1)
    draw.rectangle([x + 1, y + 1, x + CW - 1, y + 34], fill=(32, 37, 48))
    draw.text((x + 12, y + 6), title, fill=col, font=font_lbl)
    fitted = fit_box(img, CW - 4, CH - 38)
    sheet.paste(fitted, (x + 2, y + 36))

out_review = os.path.join(REVIEW_DIR, "M249_Stocks_Fix_D3D12_Proof.png")
out_art = os.path.join(ARTIFACT_DIR, "M249_Stocks_Fix_D3D12_Proof.png")
sheet.save(out_review)
shutil.copy2(out_review, out_art)
shutil.copy2(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\StockFix\m249_v5_stock_blender_qa.png", os.path.join(REVIEW_DIR, "M249_V5_Junction_Blender_QA.png"))
print("PROOF_SHEET_OK", out_review, "LUMA:", luma_stats)
