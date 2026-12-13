"""Royal Amethyst Arcane Circle Generator (ArcaneCirclesV3 Standard) for Boss 「魔晶构造体」 Phase 2.

Generates a 4K-supersampled -> 2048x2048 4-channel linear BC7-ready RGBA vector texture:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalConstruct/Textures/T_Construct_PurpleSigil_2K.png
And writes the companion 3-layer counter-rotating UE 5.8 SM6 HLSL shader:
  D:/FPS3D/FPSGAME/Tools/Monsters/MagicCrystalConstruct/PurpleSigil.hlsl

Channel Packing (Linear, sRGB=False, TC_BC7, band_splits=(0.565, 0.785)):
  R: Outer 12-point faceted amethyst prism crown + twin bezels + 360/72/12 vernier + 12 launch-portal medallions
  G: Counter-rotating sacred band of 32 distinct calligraphic arcane runes (ArcaneCirclesV3 GLYPH_DEFS) + dividers
  B: Counter-rotating inner 12-star sacred astrolabe lattice + 24 constellation pearls + inner portal hexagon
  A: Band-isolated tight stroke-hugging multi-scale Gaussian glow + jewel glints (ZERO ghosting on rotation!)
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

OUT_TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalConstruct\Textures")
OUT_TEX_DIR.mkdir(parents=True, exist_ok=True)
OUT_PNG  = OUT_TEX_DIR / "T_Construct_PurpleSigil_2K.png"
OUT_HLSL = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\MagicCrystalConstruct\PurpleSigil.hlsl")

BAND_SPLITS = (0.565, 0.785)
R_CLEAR = 0.135


def build_purple_construct_sigil():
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
    # Channel R (r > 0.785): Master Outer Astrolabe + 12-Point Crystal Wing Crown + 12 Portal Medallions
    # ------------------------------------------------------------------
    draw_ring(dr, 0.968, 12.0, 255)
    draw_ring(dr, 0.950, 4.5, 225)
    draw_ring(dr, 0.892, 6.5, 240)
    draw_ring(dr, 0.806, 8.5, 250)
    draw_ring(dr, 0.793, 3.2, 200)

    # 360 / 72 / 24 / 12 precision vernier scale between r=0.892..0.950
    for deg in range(360):
        th = math.radians(deg)
        if deg % 30 == 0:
            draw_seg(dr, polar(0.892, th), polar(0.968, th), 5.5, 255)
        elif deg % 15 == 0:
            draw_seg(dr, polar(0.902, th), polar(0.949, th), 4.0, 235)
        elif deg % 5 == 0:
            draw_seg(dr, polar(0.916, th), polar(0.948, th), 2.8, 205)
        else:
            draw_seg(dr, polar(0.930, th), polar(0.948, th), 1.8, 165)

    # 12 Faceted Amethyst Crystal Spear Crowns + 12 Portal Medallions (mirroring Construct's 12 Wings!)
    for i in range(12):
        th = i * (math.tau / 12.0)
        # Main faceted crystal spear point protruding outward to r=0.986
        draw_diamond(dr, 0.852, th, 0.056, 0.017, width_px=4.8, outline_val=255)
        draw_diamond(dr, 0.852, th, 0.028, 0.008, fill_val=255)
        draw_medallion(dr, 0.848, th + math.pi / 12.0, 0.036, mode="frost")
        draw_dot(dj, polar(0.848, th + math.pi / 12.0), 16.0, 255)
        draw_dot(dj, polar(0.968, th), 14.0, 235)

        # Interlaced double-hexagram outer structural chords clipped cleanly inside [0.806, 0.948]
        p0 = polar(0.944, th)
        p1 = polar(0.944, th + math.tau * 2.0 / 12.0)
        draw_clipped_chord(dr, p0, p1, 0.808, 0.946, 5.2, 235)
        p2 = polar(0.944, th + math.tau * 3.0 / 12.0)
        draw_clipped_chord(dr, p0, p2, 0.808, 0.946, 3.6, 195)

    # ------------------------------------------------------------------
    # Channel G (0.565 < r < 0.785): 32 Distinct Calligraphic Arcane Runes + Ornate Dividers
    # ------------------------------------------------------------------
    draw_ring(dg, 0.768, 7.2, 250)
    draw_ring(dg, 0.755, 2.8, 195)
    draw_ring(dg, 0.594, 2.8, 195)
    draw_ring(dg, 0.581, 7.2, 250)

    n_runes = 32
    r_rune = 0.675
    for i in range(n_runes):
        th = i * (math.tau / n_runes)
        draw_glyph(dg, i, r_rune, th, half_r=0.058, half_t=0.036, heavy_w=7.2, fine_w=4.0, dot_r=4.6, val=255)
        div_th = th + math.pi / n_runes
        draw_divider(dg, i, r_rune, div_th, half_r=0.048)
        if i % 4 == 0:
            draw_dot(dj, polar(r_rune, div_th), 11.0, 210)

    # ------------------------------------------------------------------
    # Channel B (0.135 < r < 0.565): Inner 12-Star Sacred Geometry Lattice + Portal Aperture
    # ------------------------------------------------------------------
    draw_ring(db, 0.548, 8.5, 255)
    draw_ring(db, 0.532, 3.2, 205)
    draw_ring(db, 0.362, 6.2, 240)
    draw_ring(db, 0.348, 2.6, 190)
    draw_ring(db, 0.214, 7.0, 250)
    draw_ring(db, 0.160, 4.2, 215)

    # Interlaced 12-pointed star polygon (two rotated hexagrams + dodecagram chords)
    for off in (0.0, math.tau / 12.0):
        for k in range(6):
            a0 = off + k * (math.tau / 6.0)
            a1 = off + (k + 2) * (math.tau / 6.0)
            draw_clipped_chord(db, polar(0.544, a0), polar(0.544, a1), 0.216, 0.544, 5.2, 240)
            a2 = off + (k + 1) * (math.tau / 6.0)
            draw_clipped_chord(db, polar(0.544, a0), polar(0.544, a2), 0.362, 0.544, 3.4, 195)

    # 12 radial crystal-lance targeting spokes + 24 constellation pearls + inner hexagonal iris
    hex_pts = [polar(0.214, k * (math.tau / 6.0)) for k in range(6)]
    draw_polyline(db, hex_pts, 5.0, 250, closed=True)
    hex_pts2 = [polar(0.214, (k + 0.5) * (math.tau / 6.0)) for k in range(6)]
    draw_polyline(db, hex_pts2, 3.6, 210, closed=True)

    for i in range(12):
        th = i * (math.tau / 12.0)
        draw_seg(db, polar(0.214, th), polar(0.352, th), 4.2, 230)
        draw_diamond(db, 0.452, th, 0.036, 0.014, width_px=3.8, outline_val=245)
        draw_dot(dj, polar(0.548, th), 13.0, 235)
        draw_dot(dj, polar(0.362, th), 10.0, 215)

    for i in range(24):
        th = i * (math.tau / 24.0) + math.pi / 24.0
        draw_dot(db, polar(0.455, th), 5.2 if (i % 2 == 0) else 3.4, 240)
        draw_dot(db, polar(0.285, th), 4.0, 215)

    pack_and_save(im_r, im_g, im_b, im_j, r_grid, R_CLEAR, BAND_SPLITS, OUT_PNG)


PURPLE_SIGIL_HLSL = r'''// Royal Amethyst Boss Volley Magic Circle (ArcaneCirclesV3 Standard)
// 2K 4-Channel Linear BC7 Texture (T_Construct_PurpleSigil_2K) + 3-Layer Counter-Rotation + Firing Pulse!
float2 p = (UV - 0.5) * 2.0;
float ang = atan2(p.y, p.x);
float prog = saturate(Progress);
float pulse = saturate(PulseFlash);

// Smooth dramatic radial unfold on summon (0.32 -> 1.0)
float expand = lerp(0.32, 1.0, smoothstep(0.0, 0.55, prog));
float2 pExp = p / max(0.08, expand);
float rn = length(pExp);

float centerClear = smoothstep(0.130, 0.148, rn);
float outerClip   = step(rn, 0.994) * (1.0 - smoothstep(0.976, 0.994, rn));
float validMask   = centerClear * outerClip;

// Three independent counter-rotating arcane rings (constant angular speed -> zero progress whip!)
float aOut  =  Time * 0.24;
float aRune = -Time * 0.38;
float aIn   =  Time * 0.46;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = 0.5 + 0.5 * float2(pExp.x * cO - pExp.y * sO, pExp.x * sO + pExp.y * cO);
float2 uvRune = 0.5 + 0.5 * float2(pExp.x * cR - pExp.y * sR, pExp.x * sR + pExp.y * cR);
float2 uvIn   = 0.5 + 0.5 * float2(pExp.x * cI - pExp.y * sI, pExp.x * sI + pExp.y * cI);

float4 texOut  = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvOut);
float4 texRune = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvRune);
float4 texIn   = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvIn);

// Exact band splits matching generate_construct_purple_sigil.py (0.565, 0.785) -> ZERO ghosting!
float mIn   = 1.0 - smoothstep(0.557, 0.573, rn);
float mOut  = smoothstep(0.777, 0.793, rn);
float mRune = smoothstep(0.557, 0.573, rn) * (1.0 - smoothstep(0.777, 0.793, rn));

float ignOut = lerp(0.55, 1.0, smoothstep(0.0, 0.35, prog));
float ignIn  = lerp(0.45, 1.0, smoothstep(0.08, 0.48, prog));
float aNorm  = frac((ang + 3.14159265) / 6.2831853 - Time * 0.16);
float ignRune = lerp(0.35, 1.0, smoothstep(aNorm - 0.25, aNorm + 0.06, prog * 1.35 + 0.15));

float coreOut  = texOut.r  * ignOut;
float coreRune = texRune.g * ignRune;
float coreIn   = texIn.b   * ignIn;
float coreMask = saturate(max(max(coreOut, coreRune), coreIn));
float glowMask = saturate(texOut.a * mOut * ignOut + texRune.a * mRune * ignRune + texIn.a * mIn * ignIn);

// Travelling arcane amethyst plasma currents gliding around the 12 launch portals
float wave1 = pow(saturate(0.5 + 0.5 * cos(ang * 6.0 - Time * 3.4)), 3.6);
float wave2 = pow(saturate(0.5 + 0.5 * cos(ang * 12.0 + Time * 2.5)), 4.5);
float flow = 1.0 + (wave1 * 0.55 + wave2 * 0.38) * (0.45 + 0.55 * prog) + pulse * 0.85;

// Rich dark-fantasy Royal Purple / Imperial Violet / Electric Magenta-Lavender palette
float3 cDeepViolet = float3(0.34, 0.06, 0.92);
float3 cAmethyst   = float3(0.62, 0.16, 1.00);
float3 cMagenta    = float3(0.86, 0.24, 1.00);
float3 cHotCore    = float3(0.96, 0.82, 1.00);

float chromaWave = 0.5 + 0.5 * sin(ang * 3.0 - Time * 1.8 + rn * 4.0);
float3 colOuter = lerp(cDeepViolet, cAmethyst, chromaWave);
float3 colRunes = lerp(cAmethyst, cMagenta, 0.5 + 0.5 * cos(ang * 4.0 + Time * 2.1));
float3 colInner = lerp(cDeepViolet, cMagenta, 0.45 + 0.45 * pulse);

float wSum = max(0.001, coreOut + coreRune + coreIn);
float3 strokeCol = (colOuter * coreOut + colRunes * coreRune + colInner * coreIn) / wSum;
float3 auraCol   = lerp(colOuter, colRunes, mRune * 0.75 + mIn * 0.40);

float3 hotStroke = lerp(strokeCol, cHotCore, pow(coreMask, 1.05) * (0.46 + 0.32 * pulse));
float3 finalCol  = lerp(auraCol * 1.15, hotStroke * 1.48, saturate(coreMask * 1.35));

float expGuard = clamp(EyeInv.x, 0.36, 1.48);
float gain = (1.65 + 1.85 * prog + 1.45 * pulse) * flow * expGuard;
float combined = saturate(coreMask * 0.95 + glowMask * 0.46) * validMask;
float alpha = saturate((coreMask * 0.92 + glowMask * 0.38) * validMask * Fade);
float3 emissive = finalCol * gain * combined * Fade;

return float4(emissive, alpha);
'''


def main():
    build_purple_construct_sigil()
    OUT_HLSL.write_text(PURPLE_SIGIL_HLSL, encoding="utf-8")
    print(f"WROTE HLSL -> {OUT_HLSL}", flush=True)


if __name__ == "__main__":
    main()
