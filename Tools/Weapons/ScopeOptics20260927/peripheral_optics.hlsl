// Post-process material, after tonemapping. The main scene is sampled directly;
// no SceneCapture, offscreen scene render or extra light is introduced.
// Dual mode:
//   PhysicalMode >= 0.5 : Physical PiP scope 3D bezel near-field optical defocus & edge softening
//                         (1.0 = circular optical eyepiece, 2.0 = rectangular Thermal LCD bezel;
//                          strict early-out inside glass r <= 0.965 -> 100% tack-sharp target & reticle!).
//   PhysicalMode <  0.5 : Legacy single-camera performance mode peripheral lens refraction.
float2 viewportUV = GetViewportUV(Parameters);
float2 viewSize = View.ViewSizeAndInvSize.xy;
float shortAxis = min(viewSize.x, viewSize.y);
float alpha = saturate(ScopeAlpha);
if (Strength <= 0.0 || alpha <= 0.0)
    return SceneColor.rgb;

if (PhysicalMode >= 0.5)
{
    float2 centerUV = BezelAperture.rg;
    float2 radUV = max(BezelAperture.ba, float2(0.01, 0.01));
    float2 d = (viewportUV - centerUV) / radUV;
    float r = (PhysicalMode >= 1.5) ? max(abs(d.x), abs(d.y)) : length(d);

    // Entire interior glass & reticle stays an exact zero-cost passthrough copy!
    if (r <= 0.965)
        return SceneColor.rgb;

    float softStrength = saturate(Strength);
    float recoilPulse = saturate(EyeOffset.b);
    float opticScale = max(0.35, EyeOffset.a);

    // Near-field bokeh defocus peaks across the close (7 cm) 3D scope bezel ring (r in [1.00, 1.52]),
    // then eases smoothly into natural peripheral out-of-focus background blur.
    float rimRamp = smoothstep(0.965, 1.065, r);
    float bezelFocus = rimRamp * lerp(1.0, 0.58, smoothstep(1.42, 2.30, r));
    float blurPx = (6.4 + 1.8 * recoilPulse) * bezelFocus * softStrength * alpha * opticScale * (shortAxis / 1080.0);

    float3 accum = SceneColor.rgb * 0.14;
    float wSum = 0.14;
    if (blurPx > 0.12)
    {
        // 12-tap dual-ring optical bokeh disc (4 inner diagonal + 8 outer octagonal) — zero ringing at 6-8 px radius
        const float2 kOffsets[12] = {
            float2( 0.44,  0.44), float2(-0.44,  0.44), float2( 0.44, -0.44), float2(-0.44, -0.44),
            float2( 1.00,  0.00), float2(-1.00,  0.00), float2( 0.00,  1.00), float2( 0.00, -1.00),
            float2( 0.72,  0.72), float2(-0.72,  0.72), float2( 0.72, -0.72), float2(-0.72, -0.72)
        };
        const float kWeights[12] = {
            0.095, 0.095, 0.095, 0.095,
            0.060, 0.060, 0.060, 0.060,
            0.060, 0.060, 0.060, 0.060
        };
        [unroll]
        for (int i = 0; i < 12; ++i)
        {
            float2 tapUV = saturate(viewportUV + (kOffsets[i] * blurPx) / viewSize);
            float2 tapSceneUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapUV, 14), 14);
            accum += SceneTextureLookup(tapSceneUV, 14, true).rgb * kWeights[i];
            wSum += kWeights[i];
        }
    }
    float3 blurred = accum / wSum;

    // Gentle optical dark-bezel feather right along the close metal rim (calms bright metallic specular glints
    // and visually merges the inner lens shadow with the out-of-focus 3D scope housing).
    float rimFeather = smoothstep(0.97, 1.08, r) * (1.0 - 0.56 * smoothstep(1.26, 1.85, r));
    float darkMul = 1.0 - (0.24 + 0.10 * recoilPulse) * rimFeather * softStrength * alpha;
    return blurred * darkMul;
}

// Legacy single-camera performance mode (fps.Scope.Mode = 1)
float radius = 0.425 * lerp(0.965, 1.0, smoothstep(0.0, 1.0, alpha));
float2 p = (viewportUV - 0.5) * viewSize / shortAxis;
float r = length(p) / radius;

// The entire central 76% of the aperture radius remains an exact scene copy.
// This is presentation, not a change to the selected zoom or ballistic aim.
if (r <= 0.76 || r >= 1.01)
    return SceneColor.rgb;

float edge = smoothstep(0.76, 0.98, r) * (1.0 - smoothstep(0.99, 1.01, r));
float2 radial = p / max(length(p), 0.00001);
float eye = dot(radial, EyeOffset.rg);
float zoom = saturate((ScopeZoom - 1.0) / 5.0);
float amount = (0.65 + 0.50 * saturate(ScopePSO) + 0.25 * zoom + eye * 6.0)
    * edge * saturate(Strength) * alpha;
float2 pixelOffset = radial * amount * shortAxis / 900.0;
float2 warpedUV = saturate(viewportUV + pixelOffset / viewSize);
float2 sceneUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(warpedUV, 14), 14);
float3 warped = SceneTextureLookup(sceneUV, 14, true).rgb;

// Subpixel grazing dispersion, limited to the perimeter and mixed down.
float2 fringeUV = saturate(viewportUV + pixelOffset * 1.22 / viewSize);
float3 fringe = SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(fringeUV, 14), 14), 14, true).rgb;
warped = lerp(warped, float3(fringe.r, warped.g, fringe.b), 0.16 * edge);
float3 coating = lerp(float3(0.997, 1.001, 1.003), float3(1.003, 1.000, 0.993), saturate(ScopePSO));
return warped * lerp(float3(1, 1, 1), coating, edge * alpha);
