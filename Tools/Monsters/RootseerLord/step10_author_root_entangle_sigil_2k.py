"""Step 10: Brand-New Royal Purple Briar-Eye Magic Circle Generator (ArcaneCirclesV3 Standard)
for RootseerLord Skill 5 「根系缠绕 (Root Entangle)」.

Generates a 4K-supersampled -> 2048x2048 4-channel linear BC7-ready RGBA vector texture:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Textures/T_RootseerLord_RootEntangleSigil_2K.png
And writes the companion 3-layer counter-rotating UE 5.8 SM6 HLSL shader:
  D:/FPS3D/FPSGAME/Tools/Monsters/RootseerLord/RootEntangleSigil.hlsl

Channel Packing (Linear, sRGB=False, TC_BC7, band_splits=(0.565, 0.785)):
  R (r > 0.785):       Outer 8-point thorny briar-root crown + barbed vine arcs + 360/72/16 vernier + 8 spore-eye medallions
  G (0.565 < r < 0.785): Counter-rotating band of 24 distinct calligraphic eldritch runes (ArcaneCirclesV3 GLYPH_DEFS) + thorn dividers
  B (0.135 < r < 0.565): Counter-rotating inner 8-star briar snare octagram + intertwined root web + central ocular vesica iris
  A:                   Band-isolated stroke-hugging multi-scale Gaussian glow + glowing violet spore-pearl glints (ZERO rotation ghosting!)
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

SKILLS_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Skills")
if str(SKILLS_DIR) not in sys.path:
    sys.path.insert(0, str(SKILLS_DIR))

from generate_arcane_circle_textures_v3 import (
    CX,
    CY,
    GLYPH_DEFS,
    RAD,
    SIZE_HI,
    build_radial_grid,
    draw_clipped_chord,
    draw_diamond,
    draw_divider,
    draw_dot,
    draw_glyph,
    draw_medallion,
    draw_polyline,
    draw_ring,
    draw_seg,
    pack_and_save,
    polar,
)

OUT_TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\RootseerLord\Textures")
OUT_TEX_DIR.mkdir(parents=True, exist_ok=True)
OUT_PNG  = OUT_TEX_DIR / "T_RootseerLord_RootEntangleSigil_2K.png"
OUT_HLSL = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\RootseerLord\RootEntangleSigil.hlsl")

BAND_SPLITS = (0.565, 0.785)
R_CLEAR = 0.125


def draw_briar_arc(draw: ImageDraw.ImageDraw, r0: float, r1: float, a0: float, a1: float, steps: int = 24, width_px: float = 4.6, val: int = 240):
    pts = []
    for k in range(steps + 1):
        t = k / steps
        ang = a0 + (a1 - a0) * t
        bulge = math.sin(t * math.pi)
        r = r0 + (r1 - r0) * bulge
        pts.append(polar(r, ang))
    draw_polyline(draw, pts, width_px, val, closed=False)


def draw_eye_vesica(draw: ImageDraw.ImageDraw, r_outer: float, width_px: float = 5.4, val: int = 250):
    """Draws a stylized All-Seeing Rootseer Eye vesica framed inside the inner circle."""
    pts_top = []
    pts_bot = []
    steps = 36
    for k in range(steps + 1):
        t = (k / steps) * 2.0 - 1.0  # -1..+1
        x = CX + t * r_outer * RAD
        y_arch = (1.0 - t * t) * (r_outer * 0.44 * RAD)
        pts_top.append((x, CY - y_arch))
        pts_bot.append((x, CY + y_arch))
    draw_polyline(draw, pts_top, width_px, val, closed=False)
    draw_polyline(draw, pts_bot, width_px, val, closed=False)


def build_root_entangle_sigil() -> None:
    r_grid = build_radial_grid()
    im_r = Image.new("L", (SIZE_HI, SIZE_HI), 0)
    im_g = Image.new("L", (SIZE_HI, SIZE_HI), 0)
    im_b = Image.new("L", (SIZE_HI, SIZE_HI), 0)
    im_j = Image.new("L", (SIZE_HI, SIZE_HI), 0)

    dr = ImageDraw.Draw(im_r)
    dg = ImageDraw.Draw(im_g)
    db = ImageDraw.Draw(im_b)
    dj = ImageDraw.Draw(im_j)

    # ------------------------------------------------------------------
    # Channel R (r > 0.785): Outer 8-Point Briar-Root Crown + Barbed Vine Arcs + 8 Eye-Spore Medallions
    # ------------------------------------------------------------------
    draw_ring(dr, 0.968, 12.5, 255)
    draw_ring(dr, 0.948, 4.5, 225)
    draw_ring(dr, 0.892, 6.2, 238)
    draw_ring(dr, 0.806, 8.8, 250)
    draw_ring(dr, 0.793, 3.2, 200)

    # 360 / 72 / 16 precision outer vernier notches
    for deg in range(360):
        th = math.radians(deg)
        if deg % 45 == 0:
            draw_seg(dr, polar(0.892, th), polar(0.968, th), 5.8, 255)
        elif deg % 15 == 0:
            draw_seg(dr, polar(0.902, th), polar(0.948, th), 3.8, 230)
        elif deg % 5 == 0:
            draw_seg(dr, polar(0.918, th), polar(0.948, th), 2.5, 195)

    # 8 Curved Briar-Vine Arches + Thorny Root Barbs + 8 Medallions (organic botanical silhouette!)
    for i in range(8):
        th = i * (math.tau / 8.0)
        th_next = (i + 1) * (math.tau / 8.0)
        th_mid = th + math.tau / 16.0

        # Interlocking arched briar vines sweeping smoothly between outer bezels
        draw_briar_arc(dr, 0.812, 0.942, th, th_next, steps=28, width_px=5.2, val=242)
        draw_briar_arc(dr, 0.942, 0.812, th, th_next, steps=28, width_px=3.6, val=205)

        # Sharp thorn diamond spear at each cardinal/ordinal crown point
        draw_diamond(dr, 0.858, th, 0.064, 0.018, width_px=5.0, outline_val=255)
        draw_diamond(dr, 0.858, th, 0.032, 0.009, fill_val=255)

        # Side thorns flanking each spear
        for side in (-1.0, 1.0):
            t_ang = th + side * 0.14
            draw_seg(dr, polar(0.822, t_ang), polar(0.888, t_ang + side * 0.05), 3.4, 225)

        # Spore-Eye Medallion at every half-sector
        draw_medallion(dr, 0.850, th_mid, 0.038, mode="frost")
        draw_dot(dj, polar(0.850, th_mid), 16.0, 255)
        draw_dot(dj, polar(0.968, th), 14.0, 240)
        draw_dot(dj, polar(0.806, th_mid), 10.0, 215)

    # ------------------------------------------------------------------
    # Channel G (0.565 < r < 0.785): 24 Distinct Calligraphic Eldritch Runes + Thorny Dividers
    # ------------------------------------------------------------------
    draw_ring(dg, 0.768, 7.6, 252)
    draw_ring(dg, 0.754, 2.8, 198)
    draw_ring(dg, 0.594, 2.8, 198)
    draw_ring(dg, 0.581, 7.6, 252)

    n_runes = 24
    r_rune = 0.675
    for i in range(n_runes):
        th = i * (math.tau / n_runes)
        glyph_idx = (i * 5 + 3) % len(GLYPH_DEFS)
        draw_glyph(dg, glyph_idx, r_rune, th, half_r=0.062, half_t=0.042, heavy_w=7.6, fine_w=4.2, dot_r=4.8, val=255)
        div_th = th + math.pi / n_runes
        draw_divider(dg, i, r_rune, div_th, half_r=0.052)
        if i % 3 == 0:
            draw_dot(dj, polar(r_rune, div_th), 11.5, 220)

    # ------------------------------------------------------------------
    # Channel B (0.125 < r < 0.565): Inner 8-Point Briar-Snare Octagram + Root Web + Central Ocular Iris
    # ------------------------------------------------------------------
    draw_ring(db, 0.548, 8.8, 255)
    draw_ring(db, 0.532, 3.2, 205)
    draw_ring(db, 0.378, 6.0, 238)
    draw_ring(db, 0.362, 2.6, 188)
    draw_ring(db, 0.224, 6.8, 248)
    draw_ring(db, 0.148, 4.4, 220)

    # Double rotated octagram snare chords (two 4-point squares + 8-point star web)
    for off in (0.0, math.tau / 16.0):
        sq_pts = [polar(0.542, off + k * (math.tau / 4.0)) for k in range(4)]
        draw_polyline(db, sq_pts, 5.6, 245, closed=True)
        for k in range(8):
            a0 = off + k * (math.tau / 8.0)
            a1 = off + (k + 3) * (math.tau / 8.0)
            draw_clipped_chord(db, polar(0.542, a0), polar(0.542, a1), 0.226, 0.542, 4.2, 228)

    # 8 Spiral-Barbed Root Tendril Spokes radiating from inner iris -> snare rim
    for i in range(8):
        th = i * (math.tau / 8.0)
        pts = []
        for s in range(16):
            t = s / 15.0
            r = 0.224 + t * (0.540 - 0.224)
            ang = th + 0.18 * math.sin(t * math.pi * 1.5)
            pts.append(polar(r, ang))
        draw_polyline(db, pts, 4.4, 240, closed=False)
        draw_diamond(db, 0.456, th, 0.040, 0.015, width_px=4.0, outline_val=248)
        draw_dot(dj, polar(0.548, th), 13.5, 240)
        draw_dot(dj, polar(0.378, th + math.tau / 16.0), 10.5, 220)

    # Stylized Rootseer All-Seeing Ocular Vesica framing the central eruption aperture!
    draw_eye_vesica(db, 0.365, width_px=5.8, val=252)
    draw_eye_vesica(db, 0.315, width_px=3.4, val=212)

    # 16 inner snare pearls
    for i in range(16):
        th = i * (math.tau / 16.0)
        draw_dot(db, polar(0.460, th + math.pi / 16.0), 4.6 if (i % 2 == 0) else 3.2, 232)

    pack_and_save(im_r, im_g, im_b, im_j, r_grid, R_CLEAR, BAND_SPLITS, OUT_PNG)


ROOT_ENTANGLE_SIGIL_HLSL = r'''// RootseerLord Skill 5 Royal Purple Briar-Eye Magic Circle (ArcaneCirclesV3 Standard)
// 2K 4-Channel Linear BC7 Texture (T_RootseerLord_RootEntangleSigil_2K) + 3-Layer Counter-Rotation + 1.5s Eruption Surge!
float2 p = (UV - 0.5) * 2.0;
float ang = atan2(p.y, p.x);
float prog = saturate(Progress);
float pulse = saturate(PulseFlash);

// Dramatic radial unfold on telegraph start (0.28 -> 1.0 over first 0.35s)
float expand = lerp(0.28, 1.0, smoothstep(0.0, 0.32, prog));
float2 pExp = p / max(0.08, expand);
float rn = length(pExp);

float centerClear = smoothstep(0.118, 0.136, rn);
float outerClip   = step(rn, 0.994) * (1.0 - smoothstep(0.974, 0.994, rn));
float validMask   = centerClear * outerClip;

// Three independent counter-rotating arcane bands (constant angular velocity -> zero progress whip!)
float aOut  =  Time * 0.28;
float aRune = -Time * 0.44;
float aIn   =  Time * 0.52;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = 0.5 + 0.5 * float2(pExp.x * cO - pExp.y * sO, pExp.x * sO + pExp.y * cO);
float2 uvRune = 0.5 + 0.5 * float2(pExp.x * cR - pExp.y * sR, pExp.x * sR + pExp.y * cR);
float2 uvIn   = 0.5 + 0.5 * float2(pExp.x * cI - pExp.y * sI, pExp.x * sI + pExp.y * cI);

float4 texOut  = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvOut);
float4 texRune = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvRune);
float4 texIn   = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvIn);

// Exact band splits matching step10_author_root_entangle_sigil_2k.py (0.565, 0.785) -> ZERO ghosting!
float mIn   = 1.0 - smoothstep(0.557, 0.573, rn);
float mOut  = smoothstep(0.777, 0.793, rn);
float mRune = smoothstep(0.557, 0.573, rn) * (1.0 - smoothstep(0.777, 0.793, rn));

// Progressive 1.5s charging sweep: runes ignite sequentially around the ring & converge inward before eruption!
float ignOut  = lerp(0.58, 1.0, smoothstep(0.0, 0.30, prog));
float ignIn   = lerp(0.42, 1.0, smoothstep(0.12, 0.65, prog));
float aNorm   = frac((ang + 3.14159265) / 6.2831853 - Time * 0.18);
float ignRune = lerp(0.32, 1.0, smoothstep(aNorm - 0.22, aNorm + 0.06, prog * 1.45 + 0.10));

// Inward contracting danger countdown ring tightening smoothly from r=0.96 -> r=0.14 as prog -> 1.0!
float rWarn = lerp(0.96, 0.14, smoothstep(0.08, 0.98, prog));
float warnBand = exp2(-pow((rn - rWarn) / 0.026, 2.0)) * smoothstep(0.05, 0.25, prog) * outerClip;

float coreOut  = texOut.r  * ignOut;
float coreRune = texRune.g * ignRune;
float coreIn   = texIn.b   * ignIn;
float coreMask = saturate(max(max(coreOut, coreRune), coreIn));
float glowMask = saturate(texOut.a * mOut * ignOut + texRune.a * mRune * ignRune + texIn.a * mIn * ignIn);

// Swirling dark-amethyst & electric-orchid energy currents
float wave1 = pow(saturate(0.5 + 0.5 * cos(ang * 8.0 - Time * 3.8)), 3.4);
float wave2 = pow(saturate(0.5 + 0.5 * cos(ang * 4.0 + Time * 2.4)), 4.0);
float flow = 1.0 + (wave1 * 0.55 + wave2 * 0.35) * (0.45 + 0.55 * prog) + pulse * 0.95;

// Distinct Rootseer Imperial Violet / Orchid-Magenta / Crimson-Amethyst Lock Palette
float3 cDeepPlum = float3(0.32, 0.04, 0.88);
float3 cViolet   = float3(0.68, 0.14, 1.00);
float3 cOrchid   = float3(0.96, 0.22, 0.92);
float3 cHotCore  = float3(1.00, 0.80, 1.00);

float chromaWave = 0.5 + 0.5 * sin(ang * 4.0 - Time * 2.0 + rn * 4.5);
float3 colOuter = lerp(cDeepPlum, cViolet, chromaWave);
float3 colRunes = lerp(cViolet, cOrchid, 0.5 + 0.5 * cos(ang * 4.0 + Time * 2.2));
float3 colInner = lerp(cDeepPlum, cOrchid, 0.45 + 0.50 * pulse);

float wSum = max(0.001, coreOut + coreRune + coreIn);
float3 strokeCol = (colOuter * coreOut + colRunes * coreRune + colInner * coreIn) / wSum;
float3 auraCol   = lerp(colOuter, colRunes, mRune * 0.72 + mIn * 0.42);

float3 hotStroke = lerp(strokeCol, cHotCore, pow(coreMask, 1.05) * (0.42 + 0.38 * pulse));
float3 finalCol  = lerp(auraCol * 1.12, hotStroke * 1.48, saturate(coreMask * 1.35));
finalCol += cHotCore * warnBand * (0.85 + 0.85 * pulse);

// Subtle dark smoky-violet floor tint inside the danger radius so player clearly reads the 2.6m snare footprint
float floorHaze = (0.12 + 0.14 * prog) * (1.0 - smoothstep(0.86, 0.99, rn)) * outerClip;
finalCol += cDeepPlum * floorHaze * 0.55;

float expGuard = clamp(EyeInv.x, 0.36, 1.45);
float gain = (1.60 + 1.90 * prog + 1.55 * pulse) * flow * expGuard;
float combined = saturate(coreMask * 0.95 + glowMask * 0.48 + warnBand * 0.72 + floorHaze * 0.35) * validMask + warnBand * 0.45;
float alpha = saturate((coreMask * 0.92 + glowMask * 0.40 + warnBand * 0.65 + floorHaze * 0.42) * outerClip * Fade);
float3 emissive = finalCol * gain * saturate(combined) * Fade;

return float4(emissive, alpha);
'''


def main() -> None:
    build_root_entangle_sigil()
    OUT_HLSL.write_text(ROOT_ENTANGLE_SIGIL_HLSL, encoding="utf-8")
    print(f"[ROOTSEER-SIGIL] WROTE 2K BC7-ready texture -> {OUT_PNG}", flush=True)
    print(f"[ROOTSEER-SIGIL] WROTE SM6 HLSL -> {OUT_HLSL}", flush=True)


if __name__ == "__main__":
    main()
