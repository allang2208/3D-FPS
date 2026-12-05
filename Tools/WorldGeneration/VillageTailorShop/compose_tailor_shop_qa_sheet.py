"""Compose labeled 4x3 D3D12 Visual QA contact sheet + per-shot Luma telemetry for Tailor Shop R2 v3.1."""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\R3_CoutureAtelier")
SHOT_DIR = REV_DIR / "D3D12_Shots"
META_PATH = REV_DIR / "d3d12_qa_meta.json"
OUT_SHEET = REV_DIR / "tailor_shop_r3_couture_d3d12_qa_12views.png"
OUT_STATS = REV_DIR / "tailor_shop_r3_couture_luma_stats.json"


def load_font(sz: int):
    for p in (r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def main():
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    shots = sorted(meta["shots"], key=lambda s: s["file"])
    cols, rows = 3, 4
    tw, th, pad = 640, 360, 34
    sheet = Image.new("RGB", (cols * tw, rows * (th + pad)), (16, 18, 22))
    dr = ImageDraw.Draw(sheet)
    fnt = load_font(12)
    stats = []

    for idx, s in enumerate(shots[: cols * rows]):
        p = SHOT_DIR / s["file"]
        im = Image.open(p).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
        mean_l = float(luma.mean())
        p99_l = float(np.percentile(luma, 99))
        gt240 = float((luma > 240.0).mean() * 100.0)
        gt250 = float((luma > 250.0).mean() * 100.0)
        rec = {
            "file": s["file"],
            "title": s["title"],
            "mean_luma": round(mean_l, 2),
            "p99_luma": round(p99_l, 2),
            "pct_gt_240": round(gt240, 4),
            "pct_gt_250": round(gt250, 4),
        }
        stats.append(rec)
        r, c = divmod(idx, cols)
        x, y = c * tw, r * (th + pad)
        sheet.paste(im.resize((tw - 4, th - 4), Image.Resampling.LANCZOS), (x + 2, y + 2))
        lbl = f"{s['title']}  |  mean={mean_l:.1f} p99={p99_l:.0f} >240={gt240:.2f}% >250={gt250:.2f}%"
        dr.text((x + 8, y + th + 6), lbl, font=fnt, fill=(230, 222, 206))
        print(f"  [LUMA] {s['file']:40s} mean={mean_l:5.1f} p99={p99_l:5.1f} >240={gt240:6.3f}% >250={gt250:6.3f}%")

    sheet.save(OUT_SHEET, compress_level=4)
    OUT_STATS.write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"QA_SHEET_SAVED {OUT_SHEET} ({len(stats)} shots)")


if __name__ == "__main__":
    main()
