"""Generate 4K supersampled -> 2048x2048 4-channel linear BC7 golden magic circle texture
for Sanctuary Domain (圣辉领域), strictly following the approved ArcaneCirclesV3 standard
(ThunderLance / AbsoluteZero / BlizzardEye) + ThunderJudgment R11 ground sigil layout.

Output:
  - D:/FPS3D/FPSGAME/SourceAssets/SanctuaryDomainVFX_20261205/T_SanctuaryDomainArcaneV3_2K.png
  - D:/FPS3D/FPSGAME/Work/SanctuaryDomainVFX_20261205/preview_sanctuary_circle.png

4-Channel Linear Packing (sRGB=False, TC_BC7, TA_CLAMP, TF_TRILINEAR, TMGS_SHARPEN2):
  R: Outer Cathedral Sun-Astrolabe Crown (r in [0.785, 0.990], clockwise spin)
       - Double outer master bezels + 360/72/24 precision astronomical vernier scale
       - 8-point interlaced Solar Cathedral Octagram + 8 cardinal Solar Rose Medallions
         + 8 alternate Sunburst Crest Spires + outer solar spear-finial crowns
       - Gossamer cathedral rib chords across rune corridor so runes remain 100% razor crisp
  G: Independent Counter-Rotating Sacred Liturgical Rune Band (r in [0.585, 0.775], CCW spin)
       - 32 genuinely distinct calligraphic vector runes (handcrafted chiseled stems/serifs/dots)
       - Ornate triple-pearl / cathedral diamond / sunburst dividers + twin scriptorium rails
  B: Inner Sanctuary Rose-Window & Sacred Solar Compass (r in [0.160, 0.575], slow CW spin)
       - Delicate open center halo (r < 0.145 strictly clean for caster feet readability)
       - 12-ray Radiant Sunburst Compass + interlaced 6-point sacred cathedral hexagram
       - 32 pointed Gothic stained-glass lancet arches + 64 constellation pearls + 8 compass clasps
  A: Band-isolated tight stroke-hugging multi-scale glow + medallion jewel glints
       - band_splits = (0.580, 0.780): each counter-rotating layer pulls its OWN co-rotating glow
         with ZERO cross-band ghosting and ZERO milky haze!
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

ROOT = Path(r"D:\FPS3D\FPSGAME")
SRC_OUT = ROOT / "SourceAssets" / "SanctuaryDomainVFX_20261205"
WORK_OUT = ROOT / "Work" / "SanctuaryDomainVFX_20261205"
SRC_OUT.mkdir(parents=True, exist_ok=True)
WORK_OUT.mkdir(parents=True, exist_ok=True)

SIZE_HI = 4096
SIZE_OUT = 2048
CX = (SIZE_HI - 1) * 0.5
CY = (SIZE_HI - 1) * 0.5
RAD = SIZE_HI * 0.5

# Reuse the proven 32 handcrafted calligraphic vector glyph definitions from ArcaneCirclesV3
import sys
sys.path.insert(0, str(ROOT / "Tools" / "Skills"))
from generate_arcane_circle_textures_v3 import (
    GLYPH_DEFS,
    polar,
    draw_ring,
    draw_arc,
    draw_seg,
    draw_polyline,
    draw_dot,
    draw_diamond,
    draw_clipped_chord,
    draw_glyph,
    draw_divider,
    build_radial_grid,
)


def draw_solar_medallion(draw: ImageDraw.ImageDraw, r_c: float, theta: float, med_r: float):
    """Draw a cathedral rose-window / 8-ray sunburst medallion at polar (r_c, theta)."""
    cx, cy = polar(r_c, theta)
    mr = med_r * RAD
    # Twin precision bezel rings
    for mult, w, v in ((1.00, 5.6, 255), (0.76, 3.2, 225), (0.44, 2.8, 235)):
        rr = mr * mult
        pts = [(cx + rr * math.cos(2.0 * math.pi * i / 48), cy + rr * math.sin(2.0 * math.pi * i / 48)) for i in range(49)]
        draw.line(pts, fill=v, width=max(1, int(round(w))), joint="curve")
    # 8-point alternating solar cross & diagonal rays
    for k in range(8):
        a = theta + k * math.pi * 0.25
        is_card = (k % 2 == 0)
        r_len = mr * (1.30 if is_card else 0.94)
        draw_seg(
            draw,
            (cx - math.cos(a) * r_len, cy - math.sin(a) * r_len),
            (cx + math.cos(a) * r_len, cy + math.sin(a) * r_len),
            4.2 if is_card else 3.0,
            255 if is_card else 225,
        )
    # Central luminous jewel diamond
    draw_diamond(draw, r_c, theta, med_r * 0.44, med_r * 0.34, fill_val=255)


def draw_sunburst_finial(draw: ImageDraw.ImageDraw, r_base: float, r_tip: float, theta: float, scale: float = 1.0):
    """Draw a sharp cathedral solar spear-finial with flanking radiant wing-rays."""
    c, s = math.cos(theta), math.sin(theta)
    tx, ty = -s, c
    p0 = polar(r_base, theta)
    p1 = polar(r_tip, theta)
    draw_seg(draw, p0, p1, 6.2 * scale, 255)
    # Flanking radiant needle rays at +/- 16 deg
    span = (r_tip - r_base) * RAD
    for side in (-1.0, 1.0):
        # Outer radiant lancet spear
        b_pt = polar(r_base + 0.008 * scale, theta + side * 0.036 * scale)
        t_pt = polar(r_tip - 0.012 * scale, theta + side * 0.022 * scale)
        draw_seg(draw, b_pt, t_pt, 3.8 * scale, 235)
        # Crown wing chevron hugging outer rim
        w0 = polar(r_base + 0.014 * scale, theta + side * 0.018 * scale)
        w1 = polar(r_base + 0.032 * scale, theta + side * 0.056 * scale)
        w2 = polar(r_base + 0.006 * scale, theta + side * 0.095 * scale)
        draw_seg(draw, w0, w1, 3.8 * scale, 235)
        draw_seg(draw, w1, w2, 3.0 * scale, 205)
    draw_diamond(draw, (r_base + r_tip) * 0.50, theta, 0.018 * scale, 0.010 * scale, width_px=3.2, fill_val=215, outline_val=255)
    draw_dot(draw, p1, 5.2 * scale, 255)


def synthesize_sanctuary_glow(
    r_f: np.ndarray,
    g_f: np.ndarray,
    b_f: np.ndarray,
    jewel_img: Image.Image,
    r_grid: np.ndarray,
    band_splits: Tuple[float, float],
) -> np.ndarray:
    """Band-isolated tight stroke-hugging glow so each counter-rotating layer carries its OWN glow!"""
    s_in, s_out = band_splits
    jewels = np.asarray(jewel_img, dtype=np.float32) / 255.0

    def glow_of(ch: np.ndarray, jw: np.ndarray, sig1: float = 8.5, sig2: float = 24.0) -> np.ndarray:
        return (
            gaussian_filter(ch, sigma=sig1) * 1.18
            + gaussian_filter(ch, sigma=sig2) * 0.56
            + gaussian_filter(jw, sigma=20.0) * 1.02
            + jw * 0.68
        )

    m_in = np.clip((s_in - r_grid) / 0.007, 0.0, 1.0)
    m_out = np.clip((r_grid - s_out) / 0.007, 0.0, 1.0)
    m_rune = np.clip((r_grid - s_in) / 0.007, 0.0, 1.0) * np.clip((s_out - r_grid) / 0.007, 0.0, 1.0)

    outer_clip = np.clip((0.994 - r_grid) / 0.010, 0.0, 1.0)
    outer_clip = outer_clip * outer_clip * (3.0 - 2.0 * outer_clip)

    g_in = glow_of(b_f, jewels * m_in, sig1=7.5, sig2=20.0) * m_in
    g_rune = glow_of(g_f, jewels * m_rune, sig1=8.2, sig2=21.0) * m_rune
    g_out = glow_of(r_f, jewels * m_out, sig1=9.2, sig2=26.0) * m_out

    return np.clip(g_in + g_rune + g_out, 0.0, 1.0) * outer_clip


def build_sanctuary_circle(r_grid: np.ndarray) -> np.ndarray:
    im_r = Image.new("L", (SIZE_HI, SIZE_HI), 0)
    im_g = Image.new("L", (SIZE_HI, SIZE_HI), 0)
    im_b = Image.new("L", (SIZE_HI, SIZE_HI), 0)
    im_j = Image.new("L", (SIZE_HI, SIZE_HI), 0)

    dr = ImageDraw.Draw(im_r)
    dg = ImageDraw.Draw(im_g)
    db = ImageDraw.Draw(im_b)
    dj = ImageDraw.Draw(im_j)

    # =========================================================================
    # CHANNEL R: Outer Cathedral Sun-Astrolabe Crown (r in [0.785, 0.990])
    # =========================================================================
    draw_ring(dr, 0.962, 13.5, 255)
    draw_ring(dr, 0.944, 5.0, 232)
    draw_ring(dr, 0.888, 7.5, 248)
    draw_ring(dr, 0.874, 3.4, 200)
    draw_ring(dr, 0.798, 8.0, 248)
    draw_ring(dr, 0.785, 3.4, 200)

    # 360 / 72 / 24 Precision Astronomical Compass Vernier Ticks in [0.892, 0.940]
    for i in range(360):
        ang = 2.0 * math.pi * i / 360.0
        if i % 15 == 0:
            draw_seg(dr, polar(0.890, ang), polar(0.942, ang), 6.2, 255)
            draw_dot(dr, polar(0.953, ang), 5.2, 245)
        elif i % 5 == 0:
            draw_seg(dr, polar(0.900, ang), polar(0.940, ang), 4.0, 225)
        else:
            draw_seg(dr, polar(0.916, ang), polar(0.938, ang), 2.2, 165)

    # 8-Point Interlaced Solar Cathedral Octagram:
    # Bold royal strokes in outer crown (r >= 0.785), ultra-delicate gossamer rib-lines across rune band [0.59..0.785]
    for phase in (0.0, math.pi / 4.0):
        v_out = [polar(0.954, phase + k * math.pi / 2.0) for k in range(4)]
        v_in = [polar(0.922, phase + k * math.pi / 2.0) for k in range(4)]
        for k in range(4):
            draw_clipped_chord(dr, v_out[k], v_out[(k + 1) % 4], 0.785, 0.958, 9.2, 255)
            draw_clipped_chord(dr, v_out[k], v_out[(k + 1) % 4], 0.590, 0.786, 3.6, 128)
            draw_clipped_chord(dr, v_in[k], v_in[(k + 1) % 4], 0.785, 0.938, 4.2, 215)
            draw_clipped_chord(dr, v_in[k], v_in[(k + 1) % 4], 0.590, 0.786, 2.0, 96)

    # 8 Alternate Half-Angle Radiant Sun-Crown Chevrons (at 22.5 + k*45 deg)
    for k in range(8):
        a_mid = (k + 0.5) * math.pi / 4.0
        a_l = a_mid - math.pi / 16.0
        a_r = a_mid + math.pi / 16.0
        p_tip = polar(0.934, a_mid)
        p_l = polar(0.785, a_l)
        p_r = polar(0.785, a_r)
        draw_clipped_chord(dr, p_l, p_tip, 0.785, 0.940, 5.4, 242)
        draw_clipped_chord(dr, p_r, p_tip, 0.785, 0.940, 5.4, 242)
        # Radiant mini sun-spear finial extending cleanly to r = 0.976
        draw_seg(dr, polar(0.936, a_mid), polar(0.976, a_mid), 4.8, 245)
        draw_diamond(dr, 0.914, a_mid, 0.020, 0.011, width_px=3.5, fill_val=200, outline_val=255)
        draw_dot(dj, polar(0.914, a_mid), 18.0, 225)

    # 8 Primary Cardinal & Ordinal Cathedral Solar Rose Medallions + Crown Finials
    for k in range(8):
        ang = k * math.pi / 4.0
        is_card = (k % 2 == 0)
        draw_solar_medallion(dr, 0.908, ang, 0.036 if is_card else 0.030)
        draw_dot(dj, polar(0.908, ang), 30.0 if is_card else 24.0, 255)
        # Cathedral outer crown arc + solar spear finial
        draw_arc(dr, 0.974, ang - (0.115 if is_card else 0.080), ang + (0.115 if is_card else 0.080),
                 5.4 if is_card else 4.2, 248, steps=28)
        draw_sunburst_finial(dr, 0.942, 0.988 if is_card else 0.980, ang, scale=1.0 if is_card else 0.78)
        # Structural diamond jewel anchor on inner rim of outer crown (r = 0.798)
        draw_diamond(dr, 0.798, ang, 0.022 if is_card else 0.017, 0.013 if is_card else 0.010,
                     width_px=4.0, fill_val=185, outline_val=255)
        draw_dot(dj, polar(0.798, ang), 18.0, 235)

    # =========================================================================
    # CHANNEL G: 32 Distinct Calligraphic Sacred Liturgical Runes [0.590, 0.774]
    # =========================================================================
    draw_ring(dg, 0.774, 4.8, 242)
    draw_ring(dg, 0.764, 2.5, 190)
    draw_ring(dg, 0.600, 2.5, 190)
    draw_ring(dg, 0.590, 4.8, 242)

    num_runes = 32
    # Curated sacred-solar liturgical sequence of 32 distinct glyphs (Sun/Dawn/Ward/Chalice/Crown/Star)
    sacred_glyph_order = [
        22, 14, 28, 31, 7, 21, 16, 23,
        19, 3, 24, 11, 26, 5, 29, 12,
        6, 17, 30, 0, 18, 25, 4, 27,
        10, 13, 20, 8, 9, 1, 2, 15,
    ]
    for i in range(num_runes):
        ang = 2.0 * math.pi * (i + 0.5) / num_runes
        draw_glyph(
            dg,
            sacred_glyph_order[i],
            r_center=0.682,
            theta=ang,
            half_r=0.062,
            half_t=0.039,
            heavy_w=10.8,
            fine_w=5.8,
            dot_r=6.0,
            val=255,
        )
        div_ang = 2.0 * math.pi * i / num_runes
        draw_divider(dg, i, r_center=0.682, theta=div_ang, half_r=0.054)
        draw_dot(dg, polar(0.769, div_ang), 4.2, 225)
        draw_dot(dg, polar(0.595, div_ang), 4.2, 225)

    # =========================================================================
    # CHANNEL B: Inner Sanctuary Cathedral Rose-Window & Solar Compass [0.155, 0.574]
    # =========================================================================
    # Outer Gothic Rose-Window Lace Ring [0.470, 0.574]
    draw_ring(db, 0.572, 6.2, 252)
    draw_ring(db, 0.558, 2.8, 200)
    draw_ring(db, 0.484, 5.6, 252)
    draw_ring(db, 0.470, 2.8, 200)

    # 32 Pointed Gothic Cathedral Lancet Arches + Counter-Braid between 0.486 and 0.556
    n_arches = 32
    for i in range(n_arches):
        a0 = 2.0 * math.pi * i / n_arches
        am = 2.0 * math.pi * (i + 0.5) / n_arches
        a1 = 2.0 * math.pi * (i + 1.0) / n_arches
        draw_seg(db, polar(0.486, a0), polar(0.556, am), 4.2, 240)
        draw_seg(db, polar(0.556, am), polar(0.486, a1), 4.2, 240)
        # Delicate Gothic trefoil inner rib
        draw_seg(db, polar(0.556, a0), polar(0.486, am), 2.6, 185)
        draw_seg(db, polar(0.486, am), polar(0.556, a1), 2.6, 185)
        draw_dot(db, polar(0.521, am), 4.2, 250)

    # 64 Constellation Pearls hugging the rose-window rim
    for i in range(64):
        ang = 2.0 * math.pi * i / 64.0
        draw_dot(db, polar(0.477, ang), 3.4 if i % 2 == 0 else 2.2, 225)

    # 8 Inner Cardinal/Ordinal Cathedral Clasps on [0.470..0.572]
    for k in range(8):
        ang = k * math.pi / 4.0
        is_card = (k % 2 == 0)
        span = 0.088 if is_card else 0.052
        draw_arc(db, 0.468, ang - span, ang + span, 5.6 if is_card else 4.0, 255, steps=22)
        draw_diamond(
            db,
            0.521,
            ang,
            0.032 if is_card else 0.022,
            0.016 if is_card else 0.011,
            width_px=3.8,
            fill_val=215,
            outline_val=255,
        )
        draw_dot(dj, polar(0.521, ang), 16.0 if is_card else 12.0, 235)

    # Sacred Inner Hexagram & 12-Ray Radiant Solar Compass [0.160, 0.468]
    draw_ring(db, 0.342, 6.0, 242)
    draw_ring(db, 0.328, 2.6, 188)
    draw_ring(db, 0.172, 6.4, 250)
    draw_ring(db, 0.158, 3.0, 200)

    # Interlaced 6-point Sacred Cathedral Star inside [0.175, 0.468]
    for phase in (0.0, math.pi / 3.0):
        tri_out = [polar(0.466, phase + k * 2.0 * math.pi / 3.0) for k in range(3)]
        tri_in = [polar(0.436, phase + k * 2.0 * math.pi / 3.0) for k in range(3)]
        for k in range(3):
            draw_clipped_chord(db, tri_out[k], tri_out[(k + 1) % 3], 0.176, 0.468, 6.2, 242)
            draw_clipped_chord(db, tri_in[k], tri_in[(k + 1) % 3], 0.176, 0.440, 2.8, 182)

    # 12-Ray Radiant Sunburst Compass Spokes (alternating long sacred lances & mid sunbeams)
    for k in range(12):
        ang = k * math.pi / 6.0
        is_major = (k % 2 == 0)
        r0 = 0.174
        r1 = 0.466 if is_major else 0.336
        draw_seg(db, polar(r0, ang), polar(r1, ang), 5.4 if is_major else 3.4, 248 if is_major else 205)
        if is_major:
            draw_diamond(db, 0.335, ang, 0.026, 0.014, width_px=3.4, fill_val=210, outline_val=255)
            draw_dot(dj, polar(0.335, ang), 14.0, 230)
            draw_dot(db, polar(0.172, ang), 5.6, 255)
        else:
            draw_diamond(db, 0.252, ang, 0.016, 0.009, fill_val=230)

    # Delicate 24-dot celestial halo inside the inner ring (keeps r < 0.140 completely clean!)
    for i in range(24):
        ang = 2.0 * math.pi * i / 24.0
        draw_dot(db, polar(0.165, ang), 2.8 if i % 2 == 0 else 1.8, 220)

    # =========================================================================
    # Pack 4-Channel Linear RGBA (4096 -> Lanczos 2048) with band-isolated glow
    # =========================================================================
    outer_clip = np.clip((0.994 - r_grid) / 0.008, 0.0, 1.0)
    outer_clip = outer_clip * outer_clip * (3.0 - 2.0 * outer_clip)
    center_clear = np.clip((r_grid - 0.142) / 0.006, 0.0, 1.0)
    center_clear = center_clear * center_clear * (3.0 - 2.0 * center_clear)

    r_f = (np.asarray(im_r, dtype=np.float32) / 255.0) * outer_clip
    g_f = (np.asarray(im_g, dtype=np.float32) / 255.0) * outer_clip
    b_f = (np.asarray(im_b, dtype=np.float32) / 255.0) * outer_clip * center_clear
    a_f = synthesize_sanctuary_glow(r_f, g_f, b_f, im_j, r_grid, band_splits=(0.580, 0.780)) * center_clear

    hard_zero_center = r_grid < 0.138
    r_f[hard_zero_center] = 0.0
    g_f[hard_zero_center] = 0.0
    b_f[hard_zero_center] = 0.0
    a_f[hard_zero_center] = 0.0

    def down(arr: np.ndarray) -> np.ndarray:
        im = Image.fromarray(np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8), mode="L")
        im = im.resize((SIZE_OUT, SIZE_OUT), Image.Resampling.LANCZOS)
        return np.asarray(im, dtype=np.uint8)

    rgba = np.stack([down(r_f), down(g_f), down(b_f), down(a_f)], axis=-1)
    y2, x2 = np.ogrid[:SIZE_OUT, :SIZE_OUT]
    r2 = np.hypot(x2 - (SIZE_OUT - 1) * 0.5, y2 - (SIZE_OUT - 1) * 0.5) / (SIZE_OUT * 0.5)
    rgba[r2 < 0.138] = 0
    rgba[r2 > 0.996] = 0

    out_path = SRC_OUT / "T_SanctuaryDomainArcaneV3_2K.png"
    Image.fromarray(rgba, mode="RGBA").save(out_path, optimize=True)
    print(f"GENERATED {out_path} ({out_path.stat().st_size:,} bytes)", flush=True)
    return rgba


def render_gold_preview(rgba: np.ndarray, out_path: Path):
    """Render a 2048x1200 visual inspection sheet: full Sacred Gold render + 1:1 2K crop + R/G/B/A channels."""
    h, w, _ = rgba.shape
    arr = rgba.astype(np.float32) / 255.0
    R, G, B, A = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]

    c_outer = np.array([1.00, 0.72, 0.16], dtype=np.float32)   # Royal Sanctuary Gold
    c_rune  = np.array([1.00, 0.84, 0.34], dtype=np.float32)   # Radiant Liturgical Gold
    c_inner = np.array([1.00, 0.90, 0.52], dtype=np.float32)   # Champagne Solar Core
    c_white = np.array([1.00, 0.97, 0.86], dtype=np.float32)   # Incandescent Ivory-Gold Core

    core = np.maximum(np.maximum(R, G), B)[..., None]
    w_sum = np.maximum(1e-4, R + G + B)[..., None]
    chroma = (c_outer * R[..., None] + c_rune * G[..., None] + c_inner * B[..., None]) / w_sum

    glow_rgb = (c_outer * 0.65 + c_rune * 0.35) * (A[..., None] * 0.92)
    core_rgb = (chroma * 0.54 + c_white * 0.46) * (core ** 0.88) * 1.42

    # Dark stone twilight ground background so both fine hairlines and glow halo are crystal clear
    bg = np.zeros((h, w, 3), dtype=np.float32)
    bg[..., 0] = 0.055
    bg[..., 1] = 0.052
    bg[..., 2] = 0.048
    comp = bg + glow_rgb + core_rgb
    comp = comp / (1.0 + comp * 0.38)
    comp = np.power(np.clip(comp, 0.0, 1.0), 1.0 / 1.15)
    sim_img = Image.fromarray(np.clip(comp * 255.0, 0, 255).astype(np.uint8), mode="RGB")

    sheet = Image.new("RGB", (2048, 1200), (14, 13, 12))
    draw = ImageDraw.Draw(sheet)

    full_vis = sim_img.resize((1120, 1120), Image.Resampling.LANCZOS)
    sheet.paste(full_vis, (24, 56))
    draw.text((28, 18), "T_SanctuaryDomainArcaneV3_2K (2048x2048) — Full Sacred Gold Shader Preview", fill=(255, 232, 175))

    # 1:1 native 2K pixel crop of top-right quadrant
    crop_box = (1140, 140, 1700, 700)
    crop_1to1 = sim_img.crop(crop_box)
    sheet.paste(crop_1to1, (1180, 56))
    draw.rectangle([1179, 55, 1741, 617], outline=(215, 170, 75), width=2)
    draw.text((1182, 24), "1:1 Native 2K Detail Crop (Outer Sun-Crown + 32 Runes + Gothic Rose Lace)", fill=(255, 232, 175))

    ch_names = [
        ("R: Outer Sun-Astrolabe Crown", 0),
        ("G: 32 Sacred Calligraphic Runes", 1),
        ("B: Inner Rose-Window & Compass", 2),
        ("A: Band-Isolated Tight Glow", 3),
    ]
    for idx, (label, ci) in enumerate(ch_names):
        gx = 1180 + (idx % 2) * 284
        gy = 648 + (idx // 2) * 276
        ch_im = Image.fromarray(rgba[..., ci], mode="L").resize((250, 250), Image.Resampling.LANCZOS).convert("RGB")
        sheet.paste(ch_im, (gx, gy + 18))
        draw.rectangle([gx - 1, gy + 17, gx + 251, gy + 269], outline=(140, 110, 55), width=1)
        draw.text((gx, gy), label, fill=(235, 205, 145))

    sheet.save(out_path, optimize=True)
    print(f"PREVIEW   {out_path} ({out_path.stat().st_size:,} bytes)", flush=True)


def main():
    r_grid = build_radial_grid()
    rgba = build_sanctuary_circle(r_grid)
    render_gold_preview(rgba, WORK_OUT / "preview_sanctuary_circle.png")
    print("SANCTUARY_ARCANE_V3_TEXTURE_OK", flush=True)


if __name__ == "__main__":
    main()
