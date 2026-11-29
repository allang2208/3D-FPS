"""Process and publish Cold Steel Outpost Upgrade hero plates (672x322) and 8 transparent track icons (256x256 RGBA).

Follows FPSGAME WORKFLOW §4.1:
  - Raw source backup : F:/FPSGAMEData/ArtProduction/SourceAssets/ColdSteelUI/OutpostUpgrades20261128/Raw/
  - Runtime UFS assets: D:/FPS3D/FPSGAME/Content/ColdSteelUI/OutpostUpgrades/
  - SHA-256 receipt   : F:/FPSGAMEData/ArtProduction/ColdSteelUI/OutpostUpgrades20261128/publish-receipt.json
  - Visual contact    : F:/FPSGAMEData/ArtReviews/ColdSteelUI/OutpostUpgrades20261128/outpost_assets_contact_sheet.png
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import shutil
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ARTIFACT_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\8c356716-8ffe-4c52-a700-5ee364f66bfb")
RAW_BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\ColdSteelUI\OutpostUpgrades20261128\Raw")
RUNTIME_OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelUI\OutpostUpgrades")
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\ColdSteelUI\OutpostUpgrades20261128\publish-receipt.json")
REVIEW_SHEET_PATH = Path(r"F:\FPSGAMEData\ArtReviews\ColdSteelUI\OutpostUpgrades20261128\outpost_assets_contact_sheet.png")

PLATES: Dict[str, str] = {
    "LumberMill.jpg": "raw_plate_lumber*",
    "QuarryCamp.jpg": "raw_plate_quarry*",
}

ICONS: Dict[str, Tuple[str, str]] = {
    "lumber_scale.png": ("raw_icon_lumber_scale*", "Lumber Scale"),
    "lumber_cores.png": ("raw_icon_lumber_cores*", "Lumber Cores"),
    "lumber_prefab.png": ("raw_icon_lumber_prefab*", "Lumber Prefab"),
    "lumber_convoy.png": ("raw_icon_lumber_convoy*", "Lumber Convoy"),
    "quarry_scale.png": ("raw_icon_quarry_scale*", "Quarry Scale"),
    "quarry_veins.png": ("raw_icon_quarry_veins*", "Quarry Veins"),
    "quarry_masonry.png": ("raw_icon_quarry_masonry*", "Quarry Masonry"),
    "quarry_convoy.png": ("raw_icon_quarry_convoy*", "Quarry Convoy"),
}


def find_latest_raw(pattern: str) -> Path:
    candidates = sorted(
        list(ARTIFACT_DIR.glob(pattern + ".jpg")) + list(ARTIFACT_DIR.glob(pattern + ".png")),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError(f"No raw image matching {pattern} in {ARTIFACT_DIR}")
    return candidates[0]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def process_plate(src: Path, dst: Path, target_size: Tuple[int, int] = (672, 322), pad_top_ratio: float = 0.0) -> None:
    im = Image.open(src).convert("RGB")
    if pad_top_ratio > 0.0:
        # Seamless edge-replicated studio sweep padding (0.0% visible seam!)
        arr = np.asarray(im, dtype=np.float32)
        h0, w0, _ = arr.shape
        pad_top = int(round(h0 * pad_top_ratio))
        pad_side = int(round(w0 * (pad_top_ratio * 0.65)))
        pad_bot = int(round(h0 * (pad_top_ratio * 0.25)))
        padded = np.pad(arr, ((pad_top, pad_bot), (pad_side, pad_side), (0, 0)), mode="edge")
        # Smooth the outer padded backdrop slightly so the studio gradient is buttery smooth
        padded_img = Image.fromarray(np.clip(padded, 0, 255).astype(np.uint8), mode="RGB")
        blurred = np.asarray(padded_img.filter(ImageFilter.GaussianBlur(radius=14)), dtype=np.float32)
        # Keep original crisp center untouched, feather blend 24px into padded studio sweep
        mask = np.zeros((padded.shape[0], padded.shape[1]), dtype=np.float32)
        mask[pad_top:pad_top + h0, pad_side:pad_side + w0] = 1.0
        mask_img = Image.fromarray((mask * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=12))
        m = (np.asarray(mask_img, dtype=np.float32) / 255.0)[:, :, None]
        # Force strict 1.0 inside core (inset 18px) so artwork never blurs
        m[pad_top + 18:pad_top + h0 - 18, pad_side + 18:pad_side + w0 - 18, :] = 1.0
        blended = padded * m + blurred * (1.0 - m)
        im = Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8), mode="RGB")
    tw, th = target_size
    target_aspect = tw / th
    w, h = im.size
    src_aspect = w / h

    if src_aspect > target_aspect:
        new_w = int(round(h * target_aspect))
        left = (w - new_w) // 2
        im = im.crop((left, 0, left + new_w, h))
    else:
        new_h = int(round(w / target_aspect))
        top = int(round((h - new_h) * 0.50))
        top = max(0, min(h - new_h, top))
        im = im.crop((0, top, w, top + new_h))

    im = im.resize((tw, th), Image.Resampling.LANCZOS)
    im.save(dst, format="JPEG", quality=93, subsampling=0)


def extract_clean_rgba_icon(src: Path, dst: Path, size: int = 256) -> dict:
    im = Image.open(src).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    h, w, _ = arr.shape

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    maxc = np.maximum(np.maximum(r, g), b)
    minc = np.minimum(np.minimum(r, g), b)
    chroma = maxc - minc
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # Background candidate mask: bright neutral near-white connected to outer border
    bg_cand = (minc >= 224.0) & (luma >= 232.0) & (chroma <= 26.0)
    visited = np.zeros((h, w), dtype=bool)
    q: deque[Tuple[int, int]] = deque()

    for x in range(w):
        if bg_cand[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if bg_cand[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if bg_cand[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if bg_cand[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    # Also catch tiny bright enclosed neutral holes near edges (e.g. between wagon wheel spokes)
    # ONLY if pure paper white (minc >= 244, chroma <= 10)
    pure_white_hole = (minc >= 244.0) & (chroma <= 10.0)
    bg_mask = visited | pure_white_hole

    # Soften boundary alpha over a 2-pixel transition zone adjacent to background
    fg_bin = (~bg_mask).astype(np.uint8) * 255
    fg_img = Image.fromarray(fg_bin, mode="L")
    # Dilate background by 2px to detect fringe band
    eroded = np.asarray(fg_img.filter(ImageFilter.MinFilter(5)), dtype=np.float32) / 255.0
    fringe_zone = (~bg_mask) & (eroded < 0.5)

    alpha = (~bg_mask).astype(np.float32)
    # In the narrow 2px silhouette fringe, ramp alpha smoothly where pixels blend toward white
    white_closeness = np.clip((luma - 205.0) / 48.0, 0.0, 1.0) * np.clip(1.0 - chroma / 32.0, 0.0, 1.0)
    alpha = np.where(fringe_zone, np.clip(1.0 - white_closeness * 0.92, 0.0, 1.0), alpha)

    # Anti-alias alpha lightly
    alpha_img = Image.fromarray(np.clip(alpha * 255.0, 0, 255).astype(np.uint8), mode="L")
    alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(radius=0.55))
    alpha = np.asarray(alpha_img, dtype=np.float32) / 255.0
    alpha = np.where(bg_mask & (alpha < 0.15), 0.0, alpha)

    # Decontaminate white background spill on semi-transparent boundary pixels
    out_rgb = arr.copy()
    semi = (alpha > 0.04) & (alpha < 0.96)
    safe_a = np.maximum(alpha, 0.22)
    for c in range(3):
        unmixed = (arr[:, :, c] - (1.0 - alpha) * 255.0) / safe_a
        out_rgb[:, :, c] = np.where(semi, np.clip(unmixed, 0.0, 255.0), arr[:, :, c])
        out_rgb[:, :, c] = np.where(alpha <= 0.02, 0.0, out_rgb[:, :, c])

    rgba = np.dstack([
        np.clip(out_rgb, 0, 255).astype(np.uint8),
        np.clip(alpha * 255.0, 0, 255).astype(np.uint8),
    ])
    full_img = Image.fromarray(rgba, mode="RGBA")

    # Crop to non-transparent content and fit cleanly inside 256x256 with crisp margin
    bbox = full_img.getchannel("A").point(lambda v: 255 if v > 18 else 0).getbbox()
    if not bbox:
        raise RuntimeError(f"Empty foreground after cutout for {src}")
    cropped = full_img.crop(bbox)
    cw, ch = cropped.size
    inner_max = int(round(size * 0.86))
    scale = min(inner_max / cw, inner_max / ch)
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ox = (size - nw) // 2
    oy = (size - nh) // 2
    canvas.alpha_composite(resized, (ox, oy))
    canvas.save(dst, format="PNG", optimize=True)

    a_final = np.asarray(canvas.getchannel("A"))
    coverage = float((a_final > 24).mean())
    return {"bbox": list(bbox), "fitted_size": [nw, nh], "coverage": round(coverage, 3)}


def build_contact_sheet() -> None:
    # Dark Cold Steel review board showing both 672x322 plates + all 8 icons at 128px and 52px
    W, H = 1480, 920
    bg = Image.new("RGB", (W, H), (19, 20, 24))
    draw = ImageDraw.Draw(bg)

    # Top row: 2 hero camp plates with gold frame (matching SiegeWorkshop card framing)
    plate_names = [("LumberMill.jpg", "Lumber Mill (672x322)"), ("QuarryCamp.jpg", "Quarry Camp (672x322)")]
    for idx, (fname, label) in enumerate(plate_names):
        px = 40 + idx * 720
        py = 36
        draw.rounded_rectangle([px - 2, py - 2, px + 674, py + 324], radius=7, outline=(196, 165, 102), width=2)
        pimg = Image.open(RUNTIME_OUT_DIR / fname).convert("RGB")
        bg.paste(pimg, (px, py))
        draw.text((px + 10, py + 332), label, fill=(224, 206, 166))

    # Bottom two rows: 8 track icons rendered on Cold Steel dark card swatches (128px + 52px preview)
    icon_keys = list(ICONS.keys())
    for idx, fname in enumerate(icon_keys):
        row = idx // 4
        col = idx % 4
        cx = 40 + col * 356
        cy = 400 + row * 246
        draw.rounded_rectangle([cx, cy, cx + 336, cy + 224], radius=8, fill=(27, 29, 34), outline=(72, 74, 82), width=1)
        # 128x128 large cutout check on dark slate
        draw.rounded_rectangle([cx + 16, cy + 16, cx + 156, cy + 156], radius=6, fill=(18, 19, 23), outline=(140, 118, 74), width=1)
        icon_im = Image.open(RUNTIME_OUT_DIR / fname).convert("RGBA")
        i128 = icon_im.resize((128, 128), Image.Resampling.LANCZOS)
        bg.paste(i128, (cx + 22, cy + 22), i128)
        # 52x52 actual UI card thumbnail check
        draw.rounded_rectangle([cx + 178, cy + 44, cx + 238, cy + 104], radius=5, fill=(22, 23, 27), outline=(196, 165, 102), width=1)
        i52 = icon_im.resize((52, 52), Image.Resampling.LANCZOS)
        bg.paste(i52, (cx + 182, cy + 48), i52)
        # Light swatch check (ensure zero stray dark fringe or cut-off)
        draw.rounded_rectangle([cx + 252, cy + 44, cx + 312, cy + 104], radius=5, fill=(68, 72, 80), outline=(95, 98, 106), width=1)
        bg.paste(i52, (cx + 256, cy + 48), i52)
        draw.text((cx + 18, cy + 172), f"{fname}  ({ICONS[fname][1]})", fill=(230, 232, 236))
        draw.text((cx + 18, cy + 194), "256x256 RGBA | 128px + 52px dark/mid check", fill=(145, 148, 156))

    REVIEW_SHEET_PATH.parent.mkdir(parents=True, exist_ok=True)
    bg.save(REVIEW_SHEET_PATH, format="PNG")


def main() -> None:
    RAW_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    RUNTIME_OUT_DIR.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

    receipt: dict = {
        "batch": "OutpostUpgrades20261128",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "runtime_dir": str(RUNTIME_OUT_DIR),
        "raw_backup_dir": str(RAW_BACKUP_DIR),
        "review_sheet": str(REVIEW_SHEET_PATH),
        "assets": {},
    }

    for out_name, pattern in PLATES.items():
        src = find_latest_raw(pattern)
        shutil.copy2(src, RAW_BACKUP_DIR / (Path(out_name).stem + "_raw" + src.suffix))
        dst = RUNTIME_OUT_DIR / out_name
        process_plate(src, dst, pad_top_ratio=0.14 if out_name == "QuarryCamp.jpg" else 0.0)
        receipt["assets"][out_name] = {
            "kind": "plate",
            "size": [672, 322],
            "source": src.name,
            "sha256": sha256_file(dst),
            "bytes": dst.stat().st_size,
        }
        print(f"PLATE OK: {out_name} <- {src.name} ({dst.stat().st_size} B)")

    for out_name, (pattern, _label) in ICONS.items():
        src = find_latest_raw(pattern)
        shutil.copy2(src, RAW_BACKUP_DIR / (Path(out_name).stem + "_raw" + src.suffix))
        dst = RUNTIME_OUT_DIR / out_name
        meta = extract_clean_rgba_icon(src, dst, size=256)
        receipt["assets"][out_name] = {
            "kind": "icon",
            "size": [256, 256],
            "source": src.name,
            "sha256": sha256_file(dst),
            "bytes": dst.stat().st_size,
            **meta,
        }
        print(f"ICON  OK: {out_name} <- {src.name} coverage={meta['coverage']} ({dst.stat().st_size} B)")

    build_contact_sheet()
    with open(RECEIPT_PATH, "w", encoding="utf-8") as f:
        json.dump(receipt, f, ensure_ascii=False, indent=2)
    print(f"CONTACT SHEET: {REVIEW_SHEET_PATH}")
    print(f"RECEIPT      : {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
