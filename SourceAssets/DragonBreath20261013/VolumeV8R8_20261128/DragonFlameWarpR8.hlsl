// Dragon Breath Volume V8 R8.2: Zero-extra-sample TRUE NON-PERIODIC 3D Hash FBM UVW domain warp.
// Multi-scale chaotic billowing + crisp curling non-repeating tongues (zero Gyroid crystal dots, zero pillowy bloat).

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
    float3 n3(float3 p)
    {
        return float3(
            n(p),
            n(p + float3(31.7, 17.3, 11.9)),
            n(p + float3(13.1, 47.9, 29.3))
        ) * 2.0 - 1.0;
    }
};
FN fn;

float3 ext = max(GridExtents.xyz, float3(400.0, 400.0, 300.0));
float3 pCm = LocalUVW * ext;

// Macro chaotic dragon-breath billows streaming along +X and curling upward along +Z
float3 p1 = pCm * float3(0.0155, 0.0295, 0.0295) - float3(T * 5.6, 0.0, T * 1.25);
float3 w1 = fn.n3(p1);

// Finer chaotic tearing tongues warped by macro curl (asymmetric lacunarity 2.17 = zero harmonic repetition)
float3 p2 = p1 * 2.17 + w1 * 0.95 + float3(7.3, 13.7, 5.1) - float3(T * 3.6, 0.0, T * 0.85);
float3 w2 = fn.n3(p2);

float3 dispCm = (w1 * 0.64 + w2 * 0.36) * float3(34.0, 21.0, 21.0);

// Keep nozzle throat anchored; ramp full organic chaos rapidly down the fan
float nozzleRamp = smoothstep(0.03, 0.15, LocalUVW.x);
// Fade to zero at [0,1]^3 domain walls to prevent boundary clipping
float3 edgeDist = min(LocalUVW, 1.0 - LocalUVW);
float edgeMask = saturate(min(edgeDist.x, min(edgeDist.y, edgeDist.z)) * 12.0);

float3 warped = LocalUVW + (dispCm / ext) * (nozzleRamp * edgeMask);
return clamp(warped, float3(0.002, 0.002, 0.002), float3(0.998, 0.998, 0.998));
