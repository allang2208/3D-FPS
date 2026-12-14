// Screen coordinates belong exclusively to the image. FixedEtch comes from the mesh.
// @include ReticleInk.hlsl
float2 lensCoord = (ScreenUV - 0.5) * ScreenToLens.xy * 2.0;
float rMesh = FixedEtch.w;
float pulse = saturate(EyeboxDynamics.z);
float softAmt = saturate(EyeboxDynamics.w);
float2 sceneUV = 0.5 + 0.5 * lensCoord;

bool bIsThermal = abs(ReticleStyle - 6.0) < 0.25;
bool bIsPeakwatch = abs(ReticleStyle - 7.0) < 0.25;

// Subtle multi-coated optical edge curvature during firing impulse (center 72% stays 100% locked).
if (!bIsThermal && !bIsPeakwatch && pulse > 0.001)
{
    float rimCurve = smoothstep(0.72, 1.0, rMesh);
    sceneUV = 0.5 + 0.5 * lensCoord * (1.0 + 0.012 * pulse * rimCurve);
}

float3 scene = Texture2DSample(Scene, SceneSampler, saturate(sceneUV)).rgb * float3(.985, .995, 1.);
// A thermal screen emits its own image. Compensate the outer camera's eye
// adaptation once, just as for its red emitter, when compositing the display.
if (bIsThermal)
    scene *= InkExposure;
if (bIsPeakwatch)
{
    // A faint green edge coating on the Peakwatch pane, with a clear central field.
    scene *= lerp(float3(.99, 1., .985), float3(.91, .99, .925), smoothstep(.47, .98, rMesh));
}
float3 ink = glassInk.Shade(FixedEtch, ReticleStyle, BowDrawState, BowRelease);
float3 composite = scene * (1. - FixedEtch.y) + ink * InkExposure;

// Plan-A Optical Eyebox Recoil Shadow + Soft Inner Rim Feather:
// - Keeps central sight picture (r <= 0.69) 100% bright and unobscured even in sustained full-auto.
// - Smoothly feathers the inner glass-to-bezel transition (r in [0.86, 1.00]).
// - Transfers firing punch into subtle Tarkov-style dynamic eyebox scope shadow + parallax shift.
// - Skips digital rectangular Thermal LCD (no optical eyebox vignette) and Bow Peakwatch.
if (!bIsPeakwatch && !bIsThermal)
{
    float2 eyeOff = clamp(EyeboxDynamics.xy, -0.09, 0.09);
    float rEye = max(rMesh, length(lensCoord - eyeOff * (1.25 + 1.15 * pulse)));
    float baseRim = 1.0 - smoothstep(0.86, 1.00, rMesh) * (0.46 * softAmt);
    float eyeInner = lerp(0.84, 0.69, pulse);
    float eyeOuter = lerp(1.04, 0.94, pulse);
    float recoilShadow = 1.0 - smoothstep(eyeInner, eyeOuter, rEye) * (0.68 * pulse);
    composite *= baseRim * recoilShadow;
}
return composite;
