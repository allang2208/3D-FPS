// Dragon Breath Volume V8 R8.2: Non-periodic 3D FBM wispy flame extinction (zero Swiss-cheese dot holes!).
// Adds fine non-repeating tendril shaping to outer cool flames while preserving dense self-absorbing core.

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
};
FN fn;

float3 ext = max(GridExtents.xyz, float3(400.0, 400.0, 300.0));
float3 pCm = LocalUVW * ext;

float3 p1 = pCm * float3(0.016, 0.032, 0.032) - float3(T * 6.0, 0.0, T * 1.30);
float n1 = fn.n(p1);
float n2 = fn.n(p1 * 2.15 + float3(13.7, 29.3, 7.1) - float3(T * 2.8, 0.0, T * 0.65));
float wispNoise = saturate(n1 * 0.60 + n2 * 0.40);

float raw = saturate((Temperature - TempOffset) / max(TempRange * 1.38, 0.001));
float softRamp = pow(raw, 1.52);
float hotCore = smoothstep(5.0, 36.0, Temperature);
float wisp = lerp(smoothstep(0.14, 0.84, wispNoise), 0.76 + 0.24 * wispNoise, hotCore);

return saturate(softRamp * lerp(0.36, 1.05, hotCore) * wisp);
