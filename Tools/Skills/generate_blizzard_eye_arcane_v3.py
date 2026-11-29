"""Blizzard Typhoon Eye Arcane Circle V3 (2026-11-29) — 4K Supersampled Vector Generator -> 2048x2048 4-Channel Linear RGBA PNG.

Matches the exact museum-grade ArcaneCirclesV3 standard of ThunderLance & AbsoluteZero:
  Output Texture : D:/FPS3D/FPSGAME/SourceAssets/ArcaneCirclesV3_20261127/T_BlizzardEyeArcaneV3.png
  Review Sheet   : F:/FPSGAMEData/ArtReviews/BlizzardSpec20261128/R3/preview_blizzard_eye_arcane.png

Channel Layout (Linear, sRGB=False, TC_BC7):
  R: Outer master bezels, 360/72/24 precision astrolabe vernier scale, 6-fold interlaced glacial
     hexagram, 6 sweeping logarithmic typhoon spiral vane wings & 6 frost-rosette medallions.
  G: Independent counter-rotating calligraphic runic script band (28 distinct handcrafted
     Elder Futhark & storm-frost vector glyphs with chiseled stems, serifs & ornate dividers).
  B: Inner typhoon-eye clean-aperture vortex lace (36 slanted cyclone crystal vanes, 72 pearls,
     twin aperture lips & 6 cardinal eye-focus crystal brackets).
  A: Band-isolated tight stroke-hugging multi-scale Gaussian aura + medallion glint cores
     (strictly 0.0 inside open typhoon eye r < 0.425, band_splits=(0.585, 0.855)).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

TOOLS_SKILLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_SKILLS))

import generate_arcane_circle_textures_v3 as v3

ROOT = Path(r"D:\FPS3D\FPSGAME")
SRC_OUT = ROOT / "SourceAssets" / "ArcaneCirclesV3_20261127"
REVIEW_OUT = Path(r"F:\FPSGAMEData\ArtReviews\BlizzardSpec20261128\R3")
SRC_OUT.mkdir(parents=True, exist_ok=True)
REVIEW_OUT.mkdir(parents=True, exist_ok=True)


def draw_cyclone_spiral_wing(draw: ImageDraw.ImageDraw, ang_start: float, r_start: float, r_end: float,
                             sweep_rad: float, width_px: float, val: int = 250, steps: int = 44):
    """Draw a graceful sweeping logarithmic typhoon vortex filament curving outward."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        # Ease outward while curving smoothly backward like a real typhoon arm
        r = r_start + (r_end - r_start) * (t ** 0.88)
        a = ang_start - sweep_rad * t
        pts.append(v3.polar(r, a))
    v3.draw_polyline(draw, pts, width_px, val, closed=False)


def build_blizzard_eye(r_grid: np.ndarray) -> np.ndarray:
    im_r = Image.new("L", (v3.SIZE_HI, v3.SIZE_HI), 0)
    im_g = Image.new("L", (v3.SIZE_HI, v3.SIZE_HI), 0)
    im_b = Image.new("L", (v3.SIZE_HI, v3.SIZE_HI), 0)
    im_j = Image.new("L", (v3.SIZE_HI, v3.SIZE_HI), 0)

    dr = ImageDraw.Draw(im_r)
    dg = ImageDraw.Draw(im_g)
    db = ImageDraw.Draw(im_b)
    dj = ImageDraw.Draw(im_j)

    # --- Channel R: Outer Typhoon Astrolabe + 6-Fold Glacial Hexagram + 6 Sweeping Cyclone Wings ---
    v3.draw_ring(dr, 0.962, 12.5, 255)
    v3.draw_ring(dr, 0.944, 4.5, 225)
    v3.draw_ring(dr, 0.892, 6.8, 244)
    v3.draw_ring(dr, 0.878, 3.0, 198)
    v3.draw_ring(dr, 0.594, 7.2, 242)
    v3.draw_ring(dr, 0.580, 3.0, 195)

    # 360 / 72 / 24 Precision Storm Astrolabe Vernier Ticks in [0.896, 0.940]
    for i in range(360):
        ang = 2.0 * math.pi * i / 360.0
        if i % 15 == 0:
            v3.draw_seg(dr, v3.polar(0.894, ang), v3.polar(0.942, ang), 6.0, 255)
            v3.draw_dot(dr, v3.polar(0.953, ang), 4.8, 240)
        elif i % 5 == 0:
            v3.draw_seg(dr, v3.polar(0.903, ang), v3.polar(0.939, ang), 3.8, 222)
        else:
            v3.draw_seg(dr, v3.polar(0.916, ang), v3.polar(0.938, ang), 2.1, 162)

    # 6-Point Interlaced Glacial Hexagram: bold crystal lattice in outer crown [0.855..0.958],
    # delicate gossamer filaments across rune corridor [0.594..0.855] so all 28 runes read crystal-clear.
    for phase in (0.0, math.pi / 3.0):
        v_out = [v3.polar(0.954, phase + k * 2.0 * math.pi / 3.0) for k in range(3)]
        v_in = [v3.polar(0.922, phase + k * 2.0 * math.pi / 3.0) for k in range(3)]
        for k in range(3):
            v3.draw_clipped_chord(dr, v_out[k], v_out[(k + 1) % 3], 0.855, 0.958, 8.6, 255)
            v3.draw_clipped_chord(dr, v_out[k], v_out[(k + 1) % 3], 0.594, 0.857, 4.0, 145)
            v3.draw_clipped_chord(dr, v_in[k], v_in[(k + 1) % 3], 0.855, 0.938, 3.8, 208)
            v3.draw_clipped_chord(dr, v_in[k], v_in[(k + 1) % 3], 0.594, 0.857, 2.2, 108)

    # 6 Secondary Storm-Spire Chevrons & Sweeping Cyclone Spiral Wings (iconic Typhoon silhouette!)
    for k in range(6):
        ang = k * math.pi / 3.0
        a_mid = (k + 0.5) * math.pi / 3.0

        # Primary cardinal rosette medallion + protruding crystalline frost dendrite
        v3.draw_medallion(dr, 0.914, ang, 0.032, "frost")
        v3.draw_snowflake_dendrite(dr, 0.860, 0.985, ang, branch_scale=1.02, val=255)
        v3.draw_dot(dj, v3.polar(0.914, ang), 26.0, 255)

        # Sweeping twin logarithmic typhoon vortex arcs trailing out from each primary medallion!
        draw_cyclone_spiral_wing(dr, ang - 0.045, 0.866, 0.978, sweep_rad=0.42, width_px=5.6, val=246)
        draw_cyclone_spiral_wing(dr, ang - 0.070, 0.880, 0.968, sweep_rad=0.34, width_px=3.4, val=212)
        draw_cyclone_spiral_wing(dr, ang - 0.025, 0.956, 0.984, sweep_rad=0.22, width_px=4.2, val=235)

        # Inner structural anchor crystal at r = 0.594
        v3.draw_diamond(dr, 0.594, ang, 0.022, 0.014, width_px=4.0, fill_val=175, outline_val=255)
        v3.draw_dot(dj, v3.polar(0.594, ang), 16.0, 225)

        # Secondary 30-deg offset frost lance chevron + crystal prism jewel
        a_l = a_mid - math.pi / 12.0
        a_r = a_mid + math.pi / 12.0
        v3.draw_clipped_chord(dr, v3.polar(0.594, a_l), v3.polar(0.934, a_mid), 0.855, 0.938, 5.4, 240)
        v3.draw_clipped_chord(dr, v3.polar(0.594, a_r), v3.polar(0.934, a_mid), 0.855, 0.938, 5.4, 240)
        v3.draw_clipped_chord(dr, v3.polar(0.594, a_l), v3.polar(0.934, a_mid), 0.594, 0.857, 2.8, 120)
        v3.draw_clipped_chord(dr, v3.polar(0.594, a_r), v3.polar(0.934, a_mid), 0.594, 0.857, 2.8, 120)
        v3.draw_snowflake_dendrite(dr, 0.864, 0.974, a_mid, branch_scale=0.72, val=236)
        v3.draw_diamond(dr, 0.914, a_mid, 0.020, 0.011, width_px=3.6, fill_val=200, outline_val=255)
        v3.draw_dot(dj, v3.polar(0.914, a_mid), 17.0, 215)

    # --- Channel G: 28 Distinct Calligraphic Storm-Frost Runes in [0.604, 0.846] ---
    v3.draw_ring(dg, 0.844, 4.4, 238)
    v3.draw_ring(dg, 0.834, 2.4, 185)
    v3.draw_ring(dg, 0.616, 2.4, 185)
    v3.draw_ring(dg, 0.606, 4.4, 238)

    num_runes = 28
    blizzard_glyph_order = [
        8, 10, 28, 20, 14, 25, 31, 11, 21, 16, 26, 12, 18, 24,
        29, 9, 6, 15, 27, 19, 30, 3, 22, 17, 13, 23, 4, 0,
    ]
    for i in range(num_runes):
        ang = 2.0 * math.pi * (i + 0.5) / num_runes
        v3.draw_glyph(dg, blizzard_glyph_order[i], r_center=0.725, theta=ang,
                      half_r=0.068, half_t=0.044, heavy_w=10.6, fine_w=5.8, dot_r=6.0, val=255)
        div_ang = 2.0 * math.pi * i / num_runes
        v3.draw_divider(dg, i, r_center=0.725, theta=div_ang, half_r=0.056)
        v3.draw_dot(dg, v3.polar(0.839, div_ang), 4.2, 225)
        v3.draw_dot(dg, v3.polar(0.611, div_ang), 4.2, 225)

    # --- Channel B: Inner Typhoon-Eye Vortex Lace & 6 Cyclone Focus Brackets (r in [0.436, 0.576]) ---
    v3.draw_ring(db, 0.570, 5.4, 246)
    v3.draw_ring(db, 0.556, 2.6, 195)
    v3.draw_ring(db, 0.456, 5.4, 252)
    v3.draw_ring(db, 0.440, 2.8, 208)

    # 36 Slanted Cyclonic Vortex Crystal Vanes spiraling around the open typhoon eye
    n_vanes = 36
    for i in range(n_vanes):
        a0 = 2.0 * math.pi * i / n_vanes
        am = 2.0 * math.pi * (i + 0.5) / n_vanes
        a1 = 2.0 * math.pi * (i + 1.0) / n_vanes
        # Swept cyclonic forward vane + crisp counter-facet for vortex swirl feel
        v3.draw_seg(db, v3.polar(0.458, a0), v3.polar(0.554, am + 0.045), 3.8, 238)
        v3.draw_seg(db, v3.polar(0.554, am + 0.045), v3.polar(0.458, a1), 2.8, 195)
        v3.draw_seg(db, v3.polar(0.554, a0), v3.polar(0.458, am), 2.4, 175)
        v3.draw_dot(db, v3.polar(0.506, am), 4.0, 245)

    # 72 Constellation frost pearls along inner typhoon-eye lip
    for i in range(72):
        ang = 2.0 * math.pi * i / 72.0
        v3.draw_dot(db, v3.polar(0.448, ang), 3.2 if i % 2 == 0 else 2.2, 224)

    # 6 Precision Typhoon-Eye Focus Brackets + Crystal Anchor Prisms at 0, 60, ..., 300 deg
    for k in range(6):
        ang = k * math.pi / 3.0
        span = 0.115
        v3.draw_arc(db, 0.436, ang - span, ang + span, 6.2, 255, steps=28)
        v3.draw_seg(db, v3.polar(0.436, ang), v3.polar(0.572, ang), 5.0, 255)
        for side in (-1.0, 1.0):
            v3.draw_seg(db, v3.polar(0.436, ang + side * span), v3.polar(0.474, ang + side * span), 4.2, 242)
        v3.draw_diamond(db, 0.506, ang, 0.032, 0.017, width_px=4.0, fill_val=215, outline_val=255)
        v3.draw_dot(dj, v3.polar(0.506, ang), 16.0, 232)

    return v3.pack_and_save(
        im_r, im_g, im_b, im_j, r_grid,
        r_clear=0.425,
        band_splits=(0.585, 0.855),
        out_path=SRC_OUT / "T_BlizzardEyeArcaneV3.png",
    )


def main():
    r_grid = v3.build_radial_grid()
    rgba = build_blizzard_eye(r_grid)
    v3.render_preview_sheet(
        rgba,
        "T_BlizzardEyeArcaneV3 (2048x2048 · Typhoon Eye Seal)",
        0.425,
        REVIEW_OUT / "preview_blizzard_eye_arcane.png",
    )
    print("BLIZZARD_EYE_ARCANE_V3_TEXTURE_OK", flush=True)


if __name__ == "__main__":
    main()
