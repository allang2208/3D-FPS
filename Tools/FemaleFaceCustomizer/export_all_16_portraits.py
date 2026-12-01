"""Export all 16 updated 256x304 Female UI portrait PNGs (T_FFC_Preset_01..16.png) from presets_16_v5."""

from __future__ import annotations

import json
import pathlib
import sys
from PIL import Image

TAG = sys.argv[1] if len(sys.argv) > 1 else "v5"
SPEC_PATH = pathlib.Path(f"F:/FPSGAMEData/ArtReviews/FemaleFaceCustomizer20261130/presets_16_{TAG}/presets_spec.json")
UI_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130/UI_Presets")
UI_DIR.mkdir(parents=True, exist_ok=True)


def main():
    specs = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    src_dir = SPEC_PATH.parent
    for p in specs:
        src = src_dir / f"{p['id']}_34.png"
        dst = UI_DIR / f"T_FFC_Preset_{p['num']:02d}.png"
        with Image.open(src) as im:
            im.convert("RGB").resize((256, 304), Image.Resampling.LANCZOS).save(dst, optimize=True)
        print(f"EXPORTED {dst.name} (256x304) <- {src.name}")


if __name__ == "__main__":
    main()
