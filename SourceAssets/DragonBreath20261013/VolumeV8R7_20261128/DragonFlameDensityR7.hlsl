// Dragon Breath Volume V8 R7.3: Rotated feathery charcoal ash erosion for smoke density.
// Keeps soot wispy and organic along outer/upper billows while clearing the scorching inner core.

float3 ext = max(GridExtents.xyz, float3(400.0, 400.0, 300.0));
float3 pCm = LocalUVW * ext;

float3 f1 = pCm * float3(0.054, 0.125, 0.125) - float3(T * 10.5, 0.0, T * 2.8);
float g1 = dot(sin(f1), cos(f1.yzx));

float3 rCm = float3(
    pCm.x * 0.93 + pCm.y * 0.26 - pCm.z * 0.25,
    pCm.y * 0.78 - pCm.z * 0.62 + pCm.x * 0.15,
    pCm.y * 0.62 + pCm.z * 0.78 - pCm.x * 0.18
);
float3 f2 = rCm * float3(0.120, 0.255, 0.255) + float3(g1 * 1.00, -g1 * 0.85, g1 * 0.90) - float3(T * 15.0, 0.0, T * 3.2);
float g2 = dot(sin(f2), cos(f2.zxy));
float wisp = saturate(0.46 + g1 * 0.27 + g2 * 0.19);

float erodedD = max(Density - DensityOffset - (1.0 - wisp) * 0.34, 0.0);
float coreClear = 1.0 - 0.60 * smoothstep(18.0, 82.0, Temperature);
return erodedD * lerp(0.36, 1.12, smoothstep(0.15, 0.85, wisp)) * coreClear;
