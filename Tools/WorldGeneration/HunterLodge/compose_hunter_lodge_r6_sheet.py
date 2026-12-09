"""Compose 4x4 annotated 16-view D3D12 Forensic QA sheet for Hunter Lodge R6."""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/R6_Forensic_20261208")
METRICS = BASE / "hunter_lodge_r6_qa_metrics.json"
OUT_SHEET = BASE / "hunter_lodge_r6_forensic_16view_sheet.png"


def main():
    meta = json.loads(METRICS.read_text(encoding="utf-8"))
    views = meta["views"]
    cols, rows = 4, 4
    tw, th = 640, 360
    bar_h = 34
    pad = 8
    W = cols * tw + (cols + 1) * pad
    H = rows * (th + bar_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 15)
    except Exception:
        font = ImageFont.load_default()

    for idx, entry in enumerate(views[:16]):
        r, c = divmod(idx, cols)
        x0 = pad + c * (tw + pad)
        y0 = pad + r * (th + bar_h + pad)
        p = Path(entry["path"])
        if p.exists():
            im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0, y0 + bar_h))
        draw.rectangle([x0, y0, x0 + tw, y0 + bar_h], fill=(28, 32, 38))
        title = entry["title"]
        if len(title) > 68:
            title = title[:65] + "..."
        draw.text((x0 + 8, y0 + 9), title, fill=(235, 240, 248), font=font)

    OUT_SHEET.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT_SHEET, optimize=True)
    print(f"R6_SHEET_OK -> {OUT_SHEET} ({W}x{H})")


if __name__ == "__main__":
    main()
