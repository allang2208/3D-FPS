"""Publish wide seamless workbench backdrops for the full-stage Gunsmith/Artisan Refit UI.

Reads the 4 newly authored 16:9 wide-mat workbench masters, crops each vertically
with per-bench framing preservation to 2048x1080 (1.896:1 DCI-2K widescreen —
the mathematical sweet spot between 1.65:1 1080p/1440p Stages and 2.35:1
ultrawide/windowed Stages under SScaleBox::ScaleToFill), applies a subtle cold-steel
#15171B outer vignette for seamless glass-panel blending, archives raw sources,
publishes to Content/ColdSteelUI/ArtisanRefit/*-bench.png, writes a SHA-256
publish receipt, and renders a Before/After + dual-aspect Stage framing QA sheet.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROJECT_ROOT = Path(r"D:\FPS3D\FPSGAME")
CONTENT_DIR = PROJECT_ROOT / "Content" / "ColdSteelUI" / "ArtisanRefit"
ARTIFACTS_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\4b457f0a-c005-44ff-8f26-aa5b0c70f296")

BEFORE_DIR = Path(r"F:\FPSGAMEData\ArtProduction\ColdSteelUI\ArtisanRefit20261207\Before")
SOURCE_ARCHIVE_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\ColdSteelUI\ArtisanRefit20261207")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\ColdSteelUI\ArtisanRefit20261207")
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ColdSteelUI\ArtisanRefit20261207")

TARGET_W = 2048
TARGET_H = 1080  # 1.8963:1 — <6.5% H crop on 1.65:1 Stage, <9.5% V crop on 2.35:1 Stage

# (output_name, source_filename, y_top_frac, vignette_strength)
# For 16:9 source (1.7778) -> 2048x1080 (1.8963), crop_h = W / (2048/1080) ~= 0.9375 * H
BENCH_SPECS = [
    ("mage-bench.png", "mage_bench_wide_v3_1796627119921.jpg", 0.005, 0.24),
    ("gunsmith-bench.png", "gunsmith_bench_ultrawide_v2_1796627098752.jpg", 0.025, 0.24),
    ("blacksmith-bench.png", "blacksmith_bench_wide_coldsteel_1796627281274.jpg", 0.015, 0.22),
    ("bowyer-bench.png", "bowyer_bench_ultrawide_v3_1796627128612.jpg", 0.042, 0.24),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def apply_coldsteel_edge_blend(img: Image.Image, edge_alpha: float) -> Image.Image:
    """Blend outer 6% frame gently toward Cold-Steel #15171B without darkening center mat."""
    arr = np.asarray(img, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]

    # Smooth ramps strictly in outer border margins (keep center 86%x84% untouched)
    left = np.clip((0.075 - x) / 0.075, 0.0, 1.0) ** 1.8
    right = np.clip((x - 0.925) / 0.075, 0.0, 1.0) ** 1.8
    top = np.clip((0.085 - y) / 0.085, 0.0, 1.0) ** 1.8
    bottom = np.clip((y - 0.915) / 0.085, 0.0, 1.0) ** 1.8

    mask = 1.0 - (1.0 - left) * (1.0 - right) * (1.0 - top) * (1.0 - bottom)
    alpha = (mask * edge_alpha)[..., None]

    # Cold-Steel dark panel base RGB(21, 23, 27)
    frame_rgb = np.array([21.0 / 255.0, 23.0 / 255.0, 27.0 / 255.0], dtype=np.float32)
    out = arr * (1.0 - alpha) + frame_rgb * alpha
    return Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB")


def process_bench(src_path: Path, y_top_frac: float, edge_alpha: float) -> Image.Image:
    im = Image.open(src_path).convert("RGB")
    sw, sh = im.size
    target_aspect = TARGET_W / TARGET_H
    crop_h = int(round(sw / target_aspect))
    crop_h = min(crop_h, sh)
    max_top = max(0, sh - crop_h)
    y0 = min(max_top, max(0, int(round(sh * y_top_frac))))
    y1 = y0 + crop_h
    cropped = im.crop((0, y0, sw, y1))
    resized = cropped.resize((TARGET_W, TARGET_H), Image.Resampling.LANCZOS)
    # Subtle micro-crispness after mild Lanczos upsample (1408->2048)
    sharpened = resized.filter(ImageFilter.UnsharpMask(radius=1.1, percent=38, threshold=3))
    blended = apply_coldsteel_edge_blend(sharpened, edge_alpha)
    return blended


def simulate_scale_to_fill(img: Image.Image, box_w: int, box_h: int) -> Image.Image:
    """Replicate UE Slate SScaleBox(EStretch::ScaleToFill) + ClipToBounds."""
    iw, ih = img.size
    scale = max(box_w / iw, box_h / ih)
    nw = int(round(iw * scale))
    nh = int(round(ih * scale))
    scaled = img.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - box_w) // 2
    y0 = (nh - box_h) // 2
    return scaled.crop((x0, y0, x0 + box_w, y0 + box_h))


def draw_stage_overlay(tile: Image.Image, label: str, draw_guides: bool = False) -> Image.Image:
    out = tile.copy().convert("RGBA")
    w, h = out.size
    draw = ImageDraw.Draw(out)
    if draw_guides:
        # Simulate soft 4-sided Slate vignette from M4GunsmithLayout.cpp
        # and overlay default 84% weapon width + full 98% zoomed weapon span
        x_def0, x_def1 = int(w * 0.08), int(w * 0.92)
        y_mid0, y_mid1 = int(h * 0.44), int(h * 0.56)
        # Simulated zoomed staff/weapon bar spanning 96% width (past old 21%-71% clip!)
        draw.rectangle([int(w * 0.02), int(h * 0.485), int(w * 0.98), int(h * 0.515)],
                       outline=(240, 198, 116, 220), width=2)
        # Default 84% framing safe box
        draw.rectangle([x_def0, y_mid0, x_def1, y_mid1],
                       outline=(100, 220, 160, 180), width=2)
        # Old clipped 1.5:1 box for visual comparison (dashed red hint)
        old_w = int(h * 1.5 * 0.92)
        ox0 = (w - old_w) // 2
        ox1 = ox0 + old_w
        if ox0 > 6:
            draw.line([(ox0, 10), (ox0, h - 10)], fill=(235, 85, 85, 160), width=2)
            draw.line([(ox1, 10), (ox1, h - 10)], fill=(235, 85, 85, 160), width=2)
    # Tag chip top-left
    draw.rectangle([8, 8, min(w - 8, 8 + len(label) * 7 + 16), 30], fill=(16, 18, 22, 200))
    draw.text((16, 13), label, fill=(235, 220, 180, 255))
    draw.rectangle([0, 0, w - 1, h - 1], outline=(80, 88, 100, 220), width=1)
    return out.convert("RGB")


def main() -> None:
    SOURCE_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    receipt_items = []
    qa_rows = []

    for out_name, src_name, y_top_frac, edge_alpha in BENCH_SPECS:
        src_path = ARTIFACTS_DIR / src_name
        if not src_path.exists():
            raise FileNotFoundError(f"Missing generated source: {src_path}")

        archived_src = SOURCE_ARCHIVE_DIR / f"{Path(out_name).stem}_raw_16x9{src_path.suffix}"
        shutil.copy2(src_path, archived_src)

        before_path = BEFORE_DIR / out_name
        before_im = Image.open(before_path).convert("RGB")

        after_im = process_bench(src_path, y_top_frac, edge_alpha)
        dest_path = CONTENT_DIR / out_name
        after_im.save(dest_path, format="PNG", optimize=True)

        # Also save a production copy under PROD_DIR/Published
        pub_copy_dir = PROD_DIR / "Published"
        pub_copy_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dest_path, pub_copy_dir / out_name)

        receipt_items.append({
            "asset": out_name,
            "content_path": str(dest_path),
            "size": [after_im.width, after_im.height],
            "aspect": round(after_im.width / after_im.height, 4),
            "bytes": dest_path.stat().st_size,
            "sha256": sha256_file(dest_path),
            "raw_source": str(archived_src),
            "raw_source_sha256": sha256_file(archived_src),
            "before_backup": str(before_path),
            "y_top_frac": y_top_frac,
            "edge_blend_alpha": edge_alpha,
        })

        # Build 4-column QA row:
        # Col 1: Before in 2.30:1 Wide Stage (460x200)
        # Col 2: After  in 2.30:1 Wide Stage (460x200) + full-width zoom guide vs old red clip lines
        # Col 3: After  in 1.65:1 1080p Stage (330x200)
        # Col 4: Full After master 2048x1080 (380x200)
        stem = Path(out_name).stem
        t1 = draw_stage_overlay(simulate_scale_to_fill(before_im, 460, 200), f"{stem} | BEFORE 2.3:1", draw_guides=False)
        t2 = draw_stage_overlay(simulate_scale_to_fill(after_im, 460, 200), f"{stem} | AFTER 2.3:1 (gold=96% zoom, red=old clip)", draw_guides=True)
        t3 = draw_stage_overlay(simulate_scale_to_fill(after_im, 330, 200), f"{stem} | AFTER 1.65:1 (1080p)", draw_guides=False)
        t4 = draw_stage_overlay(after_im.resize((380, 200), Image.Resampling.LANCZOS), f"{stem} | MASTER 2048x1080", draw_guides=False)
        qa_rows.append((t1, t2, t3, t4))

    # Compose QA contact sheet
    pad = 14
    header_h = 44
    col_ws = [460, 460, 330, 380]
    row_h = 200
    sheet_w = sum(col_ws) + pad * (len(col_ws) + 1)
    sheet_h = header_h + len(qa_rows) * (row_h + pad) + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (18, 20, 25))
    draw = ImageDraw.Draw(sheet)
    draw.text(
        (pad, 14),
        "FPSGAME ArtisanRefit Wide Workbench Backdrops QA (2026-12-07) | Native 2048x1080 (1.896:1) | Gold=96% Zoomed Weapon Span, Green=84% Default, Red=Old 1.5:1 Clip",
        fill=(228, 208, 162),
    )

    y = header_h
    for row in qa_rows:
        x = pad
        for tile, cw in zip(row, col_ws):
            sheet.paste(tile, (x, y))
            x += cw + pad
        y += row_h + pad

    qa_path = QA_DIR / "QA_WideWorkbenchBackdrops_BeforeAfter.png"
    sheet.save(qa_path, format="PNG", optimize=True)

    receipt = {
        "task": "ArtisanRefit Wide Workbench Backdrops + Full-Stage Preview 20261207",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "target_resolution": [TARGET_W, TARGET_H],
        "target_aspect": round(TARGET_W / TARGET_H, 4),
        "qa_contact_sheet": str(qa_path),
        "assets": receipt_items,
    }
    receipt_path = PROD_DIR / "publish-receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"PUBLISHED_COUNT={len(receipt_items)}")
    for item in receipt_items:
        print(f"  {item['asset']}: {item['size'][0]}x{item['size'][1]} ({item['bytes']:,} B) sha256={item['sha256'][:12]}")
    print(f"RECEIPT={receipt_path}")
    print(f"QA_SHEET={qa_path}")


if __name__ == "__main__":
    main()
