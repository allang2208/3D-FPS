"""Compose 4x4 labeled D3D12 review contact sheets (3/4 portrait + 65deg profile) for ALL 16 Female presets (01..16)."""

from __future__ import annotations

import json
import pathlib
import sys
from PIL import Image, ImageDraw, ImageFont

TAG = sys.argv[1] if len(sys.argv) > 1 else "v4"
SRC = pathlib.Path(f"F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130/presets_16_{TAG}")
REV = pathlib.Path("F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130")


def load_font(sz: int):
    for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
        if pathlib.Path(fp).exists():
            return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def compose(specs, suffix: str, out_name: str, title: str):
    tw, th = 380, 450
    pad, hdr, cap = 12, 48, 52
    cols, rows = 4, 4
    W = pad + cols * (tw + pad)
    H = hdr + pad + rows * (th + cap + pad)
    canvas = Image.new("RGB", (W, H), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    f_hdr = load_font(22)
    f_name = load_font(17)
    f_tag = load_font(12)
    draw.text((pad, 11), title, fill=(228, 206, 152), font=f_hdr)
    for idx, p in enumerate(specs):
        im = Image.open(SRC / f"{p['id']}_{suffix}.png").convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + cap + pad)
        canvas.paste(im, (x, y))
        draw.rectangle([x, y + th, x + tw, y + th + cap], fill=(22, 27, 36))
        draw.text((x + 10, y + th + 5), f"{p['num']:02d} {p['name']}", fill=(238, 218, 168), font=f_name)
        draw.text((x + 10, y + th + 29), p["tagline"], fill=(195, 204, 218), font=f_tag)
    out = REV / out_name
    canvas.save(out, optimize=True)
    print(f"SAVED {out} ({W}x{H})")


def main():
    specs = json.loads((SRC / "presets_spec.json").read_text(encoding="utf-8"))
    compose(specs, "34", f"female_16_presets_{TAG}.png", f"FemaleFaceCustomizer — All 16 Female Presets (01-16) · Refined Contour & Eye Ratio ({TAG})")
    compose(specs, "side", f"female_16_presets_side_{TAG}.png", f"FemaleFaceCustomizer — All 16 Female Presets (01-16) · 65deg Profile & Hair Fit Check ({TAG})")


if __name__ == "__main__":
    main()
