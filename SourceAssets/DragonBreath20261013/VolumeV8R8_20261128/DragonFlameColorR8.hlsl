// Dragon Breath Volume V8 R8.2: ACES-calibrated fiery blackbody + crisp 3-octave domain-warped 3D Hash FBM.
// Zero periodicity (no Gyroid dots) + sharp flowing incandescent fire veins (no soft pillowy clouds) +
// recalibrated for R8's higher peak turbulent voxel temperature (maxT ~208).

struct FN
{
    float h(float3 p)
    {
        p = frac(p * float3(0.1031, 0.1030, 0.0973));
        p += dot(p, p.yxz + 33.33);
        return frac((p.x + p.y) * p.z);
    }
    float n(float3 x)
    {
        float3 i = floor(x);
        float3 f = frac(x);
        f = f * f * (3.0 - 2.0 * f);
        float a = lerp(lerp(h(i + float3(0,0,0)), h(i + float3(1,0,0)), f.x),
                       lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), f.x), f.y);
        float b = lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), f.x),
                       lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), f.x), f.y);
        return lerp(a, b, f.z);
    }
    float fbm3(float3 p)
    {
        float v = 0.0;
        v += 0.50 * n(p);
        p = p * 2.13 + float3(19.3, 7.1, 13.7);
        v += 0.31 * n(p);
        p = p * 2.19 + float3(5.9, 23.1, 11.3);
        v += 0.19 * n(p);
        return v;
    }
};
FN fn;

float3 ext = max(GridExtents.xyz, float3(400.0, 400.0, 300.0));
float3 pCm = LocalUVW * ext;

// Crisp flow-stretched turbulent domain warp -> unique roaring flame veins with zero repeating dots
float3 baseP = pCm * float3(0.017, 0.036, 0.036) - float3(T * 6.2, 0.0, T * 1.35);
float wA = fn.n(baseP);
float wB = fn.n(baseP + float3(17.3, 29.1, 11.7));
float wC = fn.n(baseP + float3(37.7, 7.9, 41.3));
float3 warp = (float3(wA, wB, wC) - 0.5) * 1.65;

float turb = fn.fbm3(baseP * 1.42 + warp - float3(T * 2.4, 0.0, T * 0.55));
// Flowing incandescent flame ridges carved between blazing deep crimson-orange folds
float ridge = 1.0 - abs(turb * 2.0 - 1.0);
float flameDetail = saturate(lerp(turb, ridge * ridge, 0.36));

float rawTemp = max(Temperature - ColorMin, 0.0);
// Scorching incandescent nozzle heart in first ~32% of jet; rich fiery vermilion-orange billows distally
float nozzleBoost = 1.0 + 0.44 * (1.0 - smoothstep(0.05, 0.34, LocalUVW.x));
float tempMod = lerp(0.46, 1.54, flameDetail);
float effTemp = rawTemp * tempMod * nozzleBoost;

// Recalibrated for R8 chaotic voxel peaks (maxT ~208) so only ~15-20% hits golden-white, ~60% stays electric orange-red
float normT = effTemp / max(ColorMax * 0.84, 1.0);
float t = 1.0 - exp2(-pow(normT, 0.92) * 1.65);

// ACES-calibrated fiery blackbody ramp (followed by FireGain=0.4 and single EyeAdaptationInverse)
float3 c = lerp(float3(0.0, 0.0, 0.0), float3(0.44, 0.012, 0.001), smoothstep(0.00, 0.10, t));
c = lerp(c, float3(1.62, 0.108, 0.005), smoothstep(0.08, 0.34, t));
c = lerp(c, float3(3.38, 0.495, 0.018), smoothstep(0.30, 0.62, t));
c = lerp(c, float3(5.85, 1.720, 0.118), smoothstep(0.58, 0.85, t));
c = lerp(c, float3(9.10, 4.350, 0.960), smoothstep(0.82, 0.99, t));

// Crisp internal fold dynamic range (carves fiery ribbons without Swiss-cheese dot cutouts)
float fold = lerp(0.48, 1.38, flameDetail);
// Warm ember back-scatter into adjacent dark charcoal smoke
float smokeScatter = saturate(Density * 1.6) * smoothstep(0.05, 1.8, Temperature) * (1.0 - smoothstep(2.2, 9.0, Temperature));
float3 scatterCol = float3(0.34, 0.030, 0.003) * smokeScatter * (0.55 + 0.45 * turb);

return c * fold + scatterCol;
