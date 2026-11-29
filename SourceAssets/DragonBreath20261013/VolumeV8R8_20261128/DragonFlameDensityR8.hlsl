// Dragon Breath Volume V8 R8: Silky continuous charcoal ash wisps (zero polka-dot sponge holes!).
// Uses broad non-periodic 3D FBM multiplicative shaping instead of hard subtraction.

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

float3 p1 = pCm * float3(0.010, 0.018, 0.018) - float3(T * 3.6, 0.0, T * 1.15);
float n1 = fn.n(p1);
float n2 = fn.n(p1 * 2.07 + float3(21.1, 11.7, 31.3) - float3(T * 1.6, 0.0, T * 0.6));
float wisp = saturate(n1 * 0.68 + n2 * 0.32);

float baseD = max(Density - DensityOffset, 0.0);
// Clear dark soot out of the scorching inner core so smoke naturally frames the outer/upper plume
float coreClear = 1.0 - 0.62 * smoothstep(16.0, 80.0, Temperature);
return baseD * lerp(0.32, 1.12, smoothstep(0.16, 0.80, wisp)) * coreClear;
