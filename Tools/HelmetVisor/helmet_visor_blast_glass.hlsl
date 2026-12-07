// Delta Force-inspired Transparent Ballistic Blast-Visor First-Person Overlay (v1.0).
// Zero texture samples; returns float4(LinearEmissiveRGB, FinalOpacity).
// Designed for MD_UI + BLEND_TRANSLUCENT (compatible with UFPSHelmetVisorWidget live motion & scope cutout).
// Design goals:
//   1. Central 82%+ sightline stays 100% crystal-clear and unobstructed for crisp gunplay.
//   2. Subtle curved top brow rubber weather-seal & dark visor clamp rim hugging upper screen periphery.
//   3. Thick transparent polycarbonate optical edge refraction + cool-slate Fresnel glass rim sheen on outer sides.
//   4. Delicate peripheral optical micro-scratches & faint corner glass reflection specks (zero center clutter).
//   5. Live S-curve scope ocular relief clears glass reflection/tint inside high-magnification optics.

float aspect = max(Aspect, 0.5);
float2 uv = UV;
float2 p = (uv - float2(0.5, 0.50) - Motion.xy) * float2(aspect, 1.0);
float c = cos(Motion.z);
float s = sin(Motion.z);
p = float2(c * p.x + s * p.y, -s * p.x + c * p.y);

float effAspect = aspect <= 1.95 ? aspect : (1.95 + (aspect - 1.95) * 0.56);
float halfW = max(0.55, HalfWidth * effAspect + OpeningExpand * 0.40);
float halfH = max(0.32, HalfHeight + OpeningExpand * 0.50);

float sa = saturate(ScopeCenter.z);
float saCurve = sa * sa * sa * (sa * (sa * 6.0 - 15.0) + 10.0);

float ax = abs(p.x);
float nx = saturate(ax / max(halfW, 0.1));

// 1. Sleek curved upper brow rubber weather-seal & composite visor clamp (top periphery only!)
// Gently curves downward at outer temple corners to evoke a wrap-around ballistic face shield.
float browArch = -0.020 * (1.0 - nx * nx) + 0.052 * pow(max(nx, 1e-5), 2.4);
float yBrow = -halfH + browArch;
float dBrow = yBrow - p.y; // > 0 inside upper rubber brow frame
float browFeather = max(0.018 + 0.014 * saCurve, 1.5 * fwidth(dBrow));
float tb = saturate(dBrow / browFeather);
float browMask = tb * tb * tb * (tb * (tb * 6.0 - 15.0) + 10.0);

// Crisp satin inner edge bevel along the bottom lip of the upper rubber brow gasket
float bRim0 = saturate((dBrow + 0.008) / max(browFeather * 0.9, 1e-4));
float bRim1 = saturate((dBrow - 0.006) / max(browFeather * 1.4, 1e-4));
float browLip = (bRim0 * bRim0 * (3.0 - 2.0 * bRim0)) * (1.0 - bRim1 * bRim1 * (3.0 - 2.0 * bRim1));

// 2. Curved polycarbonate shield outer-side glass rim & lower-chin glass bevel (NO solid opaque walls!)
// Curved side glass boundary follows vertical shield sweep
float sideEdgeX = halfW - 0.025 * pow(max(abs(p.y) / max(halfH, 0.1), 1e-5), 1.8);
float dSide = ax - sideEdgeX; // > 0 in outer polycarbonate bevel zone
float sideFeather = max(0.035, 1.5 * fwidth(dSide));
float ts = saturate((dSide + 0.035) / max(sideFeather * 2.0, 1e-4));
float sideBevelZone = ts * ts * (3.0 - 2.0 * ts);

// Subtle curved lower glass lip at very bottom edge of viewport (like looking down past 6mm polycarbonate edge)
float yBotGlass = halfH + 0.015 - 0.032 * pow(max(nx, 1e-5), 2.1);
float dBot = p.y - yBotGlass;
float tbot = saturate((dBot + 0.030) / 0.060);
float botGlassLip = tbot * tbot * (3.0 - 2.0 * tbot);

// Radial periphery weight (0 in central 72% sightline, rises smoothly toward curved glass corners)
float2 rn = float2(p.x / max(halfW * 0.96, 0.1), (p.y - 0.02) / max(halfH * 0.98, 0.1));
float rDist = length(rn);
float tp = saturate((rDist - 0.66) / 0.42);
float periph = tp * tp * tp * (tp * (tp * 6.0 - 15.0) + 10.0);

// 3. Authentic ballistic polycarbonate optical cues (Delta Force style: subtle Fresnel sheen + micro scratches)
// Procedural smooth value noise & fine directional hairline micro-scratches (zero texture samples!)
float2 q1 = p * 9.5 + float2(1.7, -0.9);
float wave1 = sin(q1.x * 2.1 + sin(q1.y * 1.8)) * cos(q1.y * 2.3 - sin(q1.x * 1.4));
float smudge = saturate(0.5 + 0.5 * wave1);
smudge = smudge * smudge * periph;

// Fine angled hairline polycarbonate micro-scratches ONLY in upper/side periphery
float scA = sin((p.x * 46.0 + p.y * 29.0) + 2.4 * sin(p.x * 6.5 - p.y * 4.2));
float scB = sin((p.x * 68.0 - p.y * 54.0) + 1.9 * cos(p.y * 8.0 + p.x * 5.0));
float scratchMaskA = pow(saturate(1.0 - abs(scA) * 7.5), 3.0) * saturate(sin(p.x * 5.2 + p.y * 3.1));
float scratchMaskB = pow(saturate(1.0 - abs(scB) * 8.5), 3.0) * saturate(cos(p.x * 4.3 - p.y * 6.1));
float microScratches = saturate(scratchMaskA * 0.65 + scratchMaskB * 0.45) * periph;

// Subtle curved upper-corner optical glare band (evokes curved clear ballistic glass catching ambient sky light)
float cornerArc = exp(-pow((p.y + halfH * 0.72 - 0.09 * nx * nx) / 0.085, 2.0)) * saturate((nx - 0.35) / 0.55);
float sideOpticEdge = exp(-pow((dSide + 0.008) / 0.016, 2.0)) * (1.0 - browMask);

// 4. Live Scope Cutout: cleanly clear glass reflection & brow tint inside high-magnification optics
float scopeClear = 1.0;
if (sa > 0.001 && ScopeRadii.x > 0.01 && ScopeRadii.y > 0.01)
{
    float2 sp = (uv - ScopeCenter.xy) * float2(aspect, 1.0);
    float2 sr = max(float2(ScopeRadii.x * 1.04, ScopeRadii.y) * (0.55 + 0.45 * saCurve), float2(0.02, 0.02));
    float2 qNorm = sp / sr;
    float k0 = length(qNorm);
    float k1 = length(qNorm / sr);
    float dScope = k0 > 1e-4 ? (k0 * (k0 - 1.0) / max(k1, 1e-4)) : -min(sr.x, sr.y);
    float tsc = saturate((dScope + 0.012) / 0.048);
    float scopeOutside = tsc * tsc * tsc * (tsc * (tsc * 6.0 - 15.0) + 10.0);
    scopeClear = lerp(1.0, scopeOutside, saCurve);
}

// 5. Composite Linear Emissive RGB + Final Alpha (strictly ultra-clean center FOV!)
float3 rubberCol = float3(0.0032, 0.0036, 0.0044) + RimTint * (browLip * 0.95);
float3 glassTintCol = GlassTint * (0.42 * periph + 0.72 * sideBevelZone + 0.48 * botGlassLip);
float3 glassSpecCol = float3(0.125, 0.155, 0.195) * (0.72 * sideOpticEdge + 0.34 * cornerArc + 0.38 * microScratches + 0.10 * smudge);

// Glass layer alpha (center ~ 0.010 whisper, outer Fresnel/edge ~ 0.18..0.34, top brow gasket ~ 0.97)
float glassAlpha = GlassBaseAlpha * (1.0 - 0.70 * saCurve)
                 + GlassPeriphAlpha * (0.58 * periph + 0.78 * sideBevelZone + 0.46 * botGlassLip + 0.30 * sideOpticEdge + 0.20 * cornerArc + 0.18 * microScratches + 0.06 * smudge);
glassAlpha = saturate(glassAlpha) * scopeClear;

float browAlpha = browMask * 0.97 * lerp(1.0, scopeClear, 0.85);
float totalAlpha = saturate(max(browAlpha, glassAlpha)) * saturate(Opacity);

// Blend rubber brow over glass sheen cleanly
float3 finalRgb = lerp(glassTintCol + glassSpecCol, rubberCol, saturate(browMask * 1.18)) * scopeClear;
return float4(finalRgb, totalAlpha);
