// Dragon Breath Volume V8 R7.3: ACES-calibrated fiery blackbody + non-repeating rotated 3D flame ribbons.
// Delivers sweeping incandescent golden-white core (~15-20%) -> electric molten orange body (~55-60%) ->
// translucent ruby-crimson licking edges -> velvety charcoal soot, balanced for both daylight & twilight.

float3 ext = max(GridExtents.xyz, float3(400.0, 400.0, 300.0));
float3 pCm = LocalUVW * ext;

// Primary sweeping flame ribbons streaming along +X
float3 f1 = pCm * float3(0.048, 0.118, 0.118) - float3(T * 12.5, 0.0, T * 2.4);
float g1 = dot(sin(f1), cos(f1.yzx));

// Rotated non-orthogonal secondary octave to eliminate periodic tiling
float3 rCm = float3(
    pCm.x * 0.93 + pCm.y * 0.26 - pCm.z * 0.25,
    pCm.y * 0.78 - pCm.z * 0.62 + pCm.x * 0.15,
    pCm.y * 0.62 + pCm.z * 0.78 - pCm.x * 0.18
);
float3 f2 = rCm * float3(0.112, 0.245, 0.245) + float3(g1 * 1.15, -g1 * 0.90, g1 * 0.95) - float3(T * 17.5, 0.0, T * 3.6);
float g2 = dot(sin(f2), cos(f2.zxy));

// Fine turbulent micro-streaks
float3 f3 = f2 * 1.78 + float3(-g2 * 0.80, g2 * 0.85, -g2 * 0.65) - float3(T * 8.5, 0.0, T * 1.6);
float g3 = dot(sin(f3), cos(f3.yzx));

// Organic glowing flame veins separated by deep crimson-orange billows
float ridge = saturate(1.0 - abs(g1 * 0.56 + g2 * 0.34));
float filament = saturate(0.47 + g1 * 0.25 + g2 * 0.17 + g3 * 0.09);
float streak = saturate(lerp(filament, ridge * ridge, 0.32));

float rawTemp = max(Temperature - ColorMin, 0.0);
// Focused scorching nozzle core in first ~34% of jet; rich fiery vermilion-orange billows toward far fan
float nozzleBoost = 1.0 + 0.48 * (1.0 - smoothstep(0.05, 0.36, LocalUVW.x));
float filMod = lerp(0.50, 1.50, streak);
float effTemp = rawTemp * filMod * nozzleBoost;

// Calibrated thermal compression across real voxel range (T = 0.35 .. 146)
float normT = effTemp / max(ColorMax * 0.68, 1.0);
float t = 1.0 - exp2(-pow(normT, 0.90) * 1.72);

// ACES-calibrated physical flame ramp (followed by FireGain=0.4 and single EyeAdaptationInverse)
float3 c = lerp(float3(0.0, 0.0, 0.0), float3(0.45, 0.013, 0.001), smoothstep(0.00, 0.10, t));
c = lerp(c, float3(1.65, 0.115, 0.005), smoothstep(0.08, 0.33, t));
c = lerp(c, float3(3.45, 0.520, 0.020), smoothstep(0.29, 0.60, t));
c = lerp(c, float3(5.95, 1.780, 0.125), smoothstep(0.56, 0.84, t));
c = lerp(c, float3(9.20, 4.450, 1.020), smoothstep(0.81, 0.99, t));

// High-contrast sweeping folds carve incandescent ribbons inside blazing red-orange billows
float fold = lerp(0.48, 1.36, streak);
// Warm ember back-scatter into cool outer charcoal smoke so flame-to-ash boundary blends seamlessly
float smokeScatter = saturate(Density * 1.8) * smoothstep(0.05, 1.8, Temperature) * (1.0 - smoothstep(2.0, 8.5, Temperature));
float3 scatterCol = float3(0.35, 0.030, 0.002) * smokeScatter * (0.50 + 0.50 * filament);

return c * fold + scatterCol;
