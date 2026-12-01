"""Compose 5x2 labeled D3D12 review contact sheets (3/4 portrait + 65deg profile) for the 10 new Male presets (07..16)."""

from __future__ import annotations

import json
import pathlib
import sys
from PIL import Image, ImageDraw, ImageFont

TAG = sys.argv[1] if len(sys.argv) > 1 else "v1"
SRC = pathlib.Path(f"F:/FPSGAMEData/ArtReviews/MaleFaceCustomizer20261129/presets_10_{TAG}")
REV = pathlib.Path("F:/FPSGAMEData/ArtReviews/MaleFaceCustomizer20261129")
UI_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/UI_Presets")
UI_DIR.mkdir(parents=True, exist_ok=True)


def load_font(sz: int):
    for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
        if pathlib.Path(fp).exists():
            return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def compose(specs, suffix: str, out_name: str, title: str):
    tw, th = 420, 498
    pad, hdr, cap = 14, 52, 56
    cols, rows = 5, 2
    W = pad + cols * (tw + pad)
    H = hdr + pad + rows * (th + cap + pad)
    canvas = Image.new("RGB", (W, H), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    f_hdr = load_font(24)
    f_name = load_font(18)
    f_tag = load_font(13)
    draw.text((pad, 12), title, fill=(228, 206, 152), font=f_hdr)
    for idx, p in enumerate(specs):
        im = Image.open(SRC / f"{p['id']}_{suffix}.png").convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + cap + pad)
        canvas.paste(im, (x, y))
        draw.rectangle([x, y + th, x + tw, y + th + cap], fill=(22, 27, 36))
        draw.text((x + 10, y + th + 6), f"{p['num']:02d} {p['name']}", fill=(238, 218, 168), font=f_name)
        draw.text((x + 10, y + th + 32), p["tagline"], fill=(195, 204, 218), font=f_tag)
    out = REV / out_name
    canvas.save(out, optimize=True)
    print(f"SAVED {out} ({W}x{H})")


def main():
    specs = json.loads((SRC / "presets_spec.json").read_text(encoding="utf-8"))
    compose(specs, "34", f"male_10_presets_{TAG}.png", f"MaleFaceCustomizer — 10 New Male Presets (07-16) · 3/4 Portrait Review ({TAG})")
    compose(specs, "side", f"male_10_presets_side_{TAG}.png", f"MaleFaceCustomizer — 10 New Male Presets (07-16) · 65deg Profile & Hair Fit Check ({TAG})")


if __name__ == "__main__":
    main()
