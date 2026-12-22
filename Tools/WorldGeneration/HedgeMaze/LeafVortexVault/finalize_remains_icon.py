"""Chroma-key & despill studio render of SM_HM_BGA_ExpeditionSkeleton -> 512x512 RGBA backpack icon."""
from __future__ import annotations

import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

RAW_PATH = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261221-LeafVortexVault/IconRaw/priestess_son_remains_chroma.png")
LIVE_OUT = Path("d:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/priestess_son_remains.png")
SRC_OUT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/LeafVortexVault/Icons/priestess_son_remains.png")
REV_OUT  = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261221-LeafVortexVault/priestess_son_remains_icon.png")


def main():
    img = Image.open(RAW_PATH).convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]

    # Green-screen keying (matte based on green excess over max(r, b))
    rb_max = np.maximum(r, b)
    g_excess = g - rb_max

    # Smooth matte ramp: pure green background (g_excess > 0.22) -> 0, bone/cloth (g_excess < 0.05) -> 1
    alpha = np.clip((0.20 - g_excess) / (0.20 - 0.045), 0.0, 1.0)
    # Remove any isolated low-alpha green fringe speckles
    alpha[alpha < 0.06] = 0.0

    # Despill: clamp green channel on semi-transparent fringe pixels so no green halo remains
    despilled_g = np.where(g > rb_max, rb_max + (g - rb_max) * np.clip(alpha * 0.25, 0.0, 1.0), g)
    out = np.zeros((arr.shape[0], arr.shape[1], 4), dtype=np.float32)
    out[..., 0] = r
    out[..., 1] = despilled_g
    out[..., 2] = b
    out[..., 3] = alpha

    # Tight auto-crop around non-transparent silhouette and re-center with 8% museum padding on 512x512 canvas
    ys, xs = np.where(alpha > 0.15)
    if len(xs) == 0:
        raise RuntimeError("Empty chroma cutout — check input image!")
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    crop_rgba = Image.fromarray(np.clip(out[y0:y1, x0:x1] * 255.0, 0, 255).astype(np.uint8), "RGBA")

    cw, ch = crop_rgba.size
    target_box = 436  # ~85% of 512 px canvas
    scale = min(target_box / max(cw, 1), target_box / max(ch, 1))
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
    resized = crop_rgba.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    px = (512 - nw) // 2
    py = (512 - nh) // 2
    canvas.paste(resized, (px, py), resized)

    for dst in (LIVE_OUT, SRC_OUT, REV_OUT):
        dst.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(dst, "PNG")
    print(f"ICON_CHROMA_OK size=512x512 crop=({cw}x{ch}) placed=({nw}x{nh}) out={LIVE_OUT}")


if __name__ == "__main__":
    main()
