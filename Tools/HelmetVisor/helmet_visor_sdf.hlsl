// Procedural closed-helmet first-person visor SDF & restrained dark-metal interior shader (v2.1).
// Zero texture samples; returns float4(LinearEmissiveRGB, FinalOpacity).
// Designed for MD_UI + BLEND_TRANSLUCENT (UE5 converts Linear Emissive -> sRGB on output).
// Features live S-curve scope ocular-arch junction + C2 quintic optical edge defocus blur.

float aspect = max(Aspect, 0.5);
float2 p = (UV - float2(0.5, CenterY) - Motion.xy) * float2(aspect, 1.0);
float c = cos(Motion.z);
float s = sin(Motion.z);
p = float2(c * p.x + s * p.y, -s * p.x + c * p.y);

// Aspect-safe horizontal span: preserves exact HalfWidth*aspect on 16:10..16:9,
// and gently frames side helmet cheeks on 21:9/32:9 ultrawide without stretching features.
float effAspect = aspect <= 1.95 ? aspect : (1.95 + (aspect - 1.95) * 0.56);
float halfW = max(0.25, HalfWidth * effAspect + OpeningExpand * 0.55);
float halfH = max(0.10, HalfHeight + OpeningExpand);

float sa = saturate(ScopeCenter.z);
float saCurve = sa * sa * sa * (sa * (sa * 6.0 - 15.0) + 10.0);

float ax = abs(p.x);
float featureSpan = max(0.72, min(halfW, 0.84));
float nx = saturate(ax / featureSpan);
float nxSmooth = sqrt(nx * nx + 0.0010);

// Gently relax central brow/chin dip while focusing deeply through scope glass.
float dipScale = 1.0 - 0.30 * saCurve;
float noseDip = exp(-pow(max(nxSmooth / 0.23, 1e-5), 1.60)) * BrowDip * dipScale;
float browLift = sin(saturate(nx * 1.12) * 3.14159265) * BrowArch;
float templeDrop = pow(max(nx, 1e-5), 2.5) * SidePinch;
float yTop = -halfH + noseDip - browLift + templeDrop;

float chinLift = exp(-pow(max(nxSmooth / 0.44, 1e-5), 2.0)) * ChinRise * dipScale;
float cheekLift = pow(max(nx, 1e-5), 2.3) * (SidePinch * 0.65);
float yBot = halfH - chinLift - cheekLift;

float midY = 0.5 * (yTop + yBot);
float localHalfH = max(0.05, 0.5 * (yBot - yTop));
float ly = p.y - midY;

// Exact rounded-box SDF against the contoured eye opening.
float cornerR = min(CornerRadius, min(halfW * 0.48, localHalfH * 0.72));
float2 q = float2(ax, abs(ly)) - float2(halfW, localHalfH) + cornerR;
float dVisor = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - cornerR;

// Live S-curve scope ocular relief + near-eye optical defocus softening.
float d = dVisor;
float activeFeather = EdgeFeather + 0.022 * saCurve;
float scopeRimCalm = 1.0 - 0.55 * saCurve;

if (sa > 0.001 && ScopeRadii.x > 0.01 && ScopeRadii.y > 0.01)
{
    float2 sp = (UV - ScopeCenter.xy) * float2(aspect, 1.0);
    float curScale = 0.55 + 0.45 * saCurve;
    // Slight 1.04x horizontal arch flare makes the shoulder transition into the horizontal slit organic.
    float2 sr = max(float2(ScopeRadii.x * 1.04, ScopeRadii.y) * curScale, float2(0.02, 0.02));
    float2 qNorm = sp / sr;
    float k0 = length(qNorm);
    float k1 = length(qNorm / sr);
    float dScope = k0 > 1e-4 ? (k0 * (k0 - 1.0) / max(k1, 1e-4)) : -min(sr.x, sr.y);

    // Silky C2 shoulder fillet (k = 0.062) flows helmet brow/chin smoothly around the scope bezel.
    float blendK = 0.062 * saCurve + 0.006;
    float ht = saturate(0.5 + 0.5 * (dScope - dVisor) / blendK);
    float dUnion = lerp(dScope, dVisor, ht) - blendK * ht * (1.0 - ht);
    d = lerp(dVisor, dUnion, saCurve);

    float tn = saturate(abs(dScope) / 0.065);
    float nearScope = 1.0 - tn * tn * tn * (tn * (tn * 6.0 - 15.0) + 10.0);
    activeFeather *= (1.0 - 0.30 * nearScope * saCurve);
    scopeRimCalm *= (1.0 - 0.55 * nearScope * saCurve);
}

float feather = max(activeFeather, 1.5 * fwidth(d));

// Dual-layer C2 quintic Gaussian-like optical edge blur (zero smoothstep banding):
// Core opaque steel (80%) + soft near-eye bokeh penumbra (20%).
float tc = saturate(d / max(feather * 0.92, 1e-5));
float coreMask = tc * tc * tc * (tc * (tc * 6.0 - 15.0) + 10.0);
float b0 = -feather * 0.14 * saCurve;
float b1 = feather * 1.48;
float tb = saturate((d - b0) / max(b1 - b0, 1e-5));
float bokehMask = tb * tb * tb * (tb * (tb * 6.0 - 15.0) + 10.0);
float baseMask = saturate(coreMask * 0.80 + bokehMask * 0.20);

// Restrained dark forged-steel inner chamfer (softens smoothly under optical defocus).
float rimWidth = max(0.008, RimWidth + 0.012 * saCurve);
float tr0 = saturate((d - feather * 0.25) / max(feather * 0.70, 1e-5));
float tr1 = saturate((d - feather * 0.90) / max(feather * 0.10 + rimWidth, 1e-5));
float innerRim = (tr0 * tr0 * tr0 * (tr0 * (tr0 * 6.0 - 15.0) + 10.0)) *
                 (1.0 - tr1 * tr1 * tr1 * (tr1 * (tr1 * 6.0 - 15.0) + 10.0));
float horizontalFocus = 0.55 + 0.45 * (1.0 - nx * 0.75);
float verticalLip = saturate(abs(ly) / max(localHalfH, 0.05));
float bevelProfile = pow(max(innerRim, 1e-5), 1.45) * horizontalFocus * (0.55 + 0.45 * verticalLip) * scopeRimCalm;
float grain = 0.93 + 0.07 * sin(p.x * 135.0 + sin(p.y * 58.0) * 1.3);

float3 interiorCol = RimTint * (bevelProfile * RimStrength * grain);

// Optional restrained antique-gold whisper along the upper eagle-eye brow lip (Arcane Templar).
float tTop = saturate((ly - 0.01) / -0.09);
float topEdgeMask = (tTop * tTop * tTop * (tTop * (tTop * 6.0 - 15.0) + 10.0)) * (1.0 - nx * 0.35);
float tg0 = saturate((d - feather * 0.30) / max(feather * 0.60, 1e-5));
float tg1 = saturate((d - feather * 0.85) / max(feather * 0.15 + rimWidth * 0.55, 1e-5));
float goldLine = (tg0 * tg0 * tg0 * (tg0 * (tg0 * 6.0 - 15.0) + 10.0)) *
                 (1.0 - tg1 * tg1 * tg1 * (tg1 * (tg1 * 6.0 - 15.0) + 10.0));
interiorCol += GoldRimTint * (goldLine * topEdgeMask * GoldRimStrength * grain * scopeRimCalm);

// Optional soft-defocused lower faceplate breathing vents (auto-soften with near-eye defocus).
float ventOpen = 0.0;
float ventSoftGlow = 0.0;
if (VentStrength > 0.001 && VentType > 0.5 && p.y > yBot + 0.030 && d > feather * 1.0)
{
    float vy = p.y - yBot;
    float vBlur = 0.005 * saCurve;
    if (VentType < 1.5)
    {
        float minDist = 10.0;
        [unroll]
        for (int row = 0; row < 2; ++row)
        {
            float cy = 0.092 + float(row) * 0.046;
            [unroll]
            for (int col = 0; col < 3; ++col)
            {
                float cx = 0.375 + float(col) * 0.058 + float(row) * 0.018;
                float hd = length(float2(ax - cx, vy - cy)) - 0.0085;
                minDist = min(minDist, hd);
            }
        }
        float tv = saturate((minDist - (-0.003 - vBlur)) / max(0.014 + 2.0 * vBlur, 1e-5));
        ventOpen = 1.0 - tv * tv * tv * (tv * (tv * 6.0 - 15.0) + 10.0);
        float tv2 = saturate(abs(minDist) / max(0.015 + vBlur, 1e-5));
        ventSoftGlow = 1.0 - tv2 * tv2 * tv2 * (tv2 * (tv2 * 6.0 - 15.0) + 10.0);
    }
    else
    {
        float minDist = 10.0;
        [unroll]
        for (int i = 0; i < 4; ++i)
        {
            float fi = float(i);
            float cx = 0.370 + fi * 0.068;
            float cy = 0.118 + fi * 0.006;
            float halfLen = 0.050 - fi * 0.0092;
            float dx = abs(ax - cx);
            float dy = abs(vy - cy);
            float taper = saturate(1.0 - (dy / max(halfLen, 0.01)) * 0.58);
            float halfThick = 0.0036 * (0.42 + 0.58 * taper);
            float2 vq = float2(dx - halfThick, dy - halfLen);
            float sd = length(max(vq, 0.0)) + min(max(vq.x, vq.y), 0.0);
            minDist = min(minDist, sd);
        }
        float tv = saturate((minDist - (-0.002 - vBlur)) / max(0.011 + 2.0 * vBlur, 1e-5));
        ventOpen = 1.0 - tv * tv * tv * (tv * (tv * 6.0 - 15.0) + 10.0);
        float tv2 = saturate(abs(minDist) / max(0.013 + vBlur, 1e-5));
        ventSoftGlow = 1.0 - tv2 * tv2 * tv2 * (tv2 * (tv2 * 6.0 - 15.0) + 10.0);
    }
    interiorCol += RimTint * (ventSoftGlow * VentStrength * 0.07 * (1.0 - 0.4 * saCurve));
}

float finalAlpha = saturate(baseMask * (1.0 - ventOpen * 0.14 * VentStrength)) * saturate(Opacity);
return float4(interiorCol, finalAlpha);
