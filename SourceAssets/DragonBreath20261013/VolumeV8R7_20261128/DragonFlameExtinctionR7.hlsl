// Dragon Breath Volume V8 R7.3: Fluid organic flame-tongue extinction + balanced self-absorbing core.
// Uses rotated multi-scale wisps matching R7.3 Color/Warp so edges look like smooth curling fire licks,
// never uniform spikes or opaque clay balloons.

float3 ext = max(GridExtents.xyz, float3(400.0, 400.0, 300.0));
float3 pCm = LocalUVW * ext;

float3 f1 = pCm * float3(0.048, 0.118, 0.118) - float3(T * 12.5, 0.0, T * 2.4);
float g1 = dot(sin(f1), cos(f1.yzx));

float3 rCm = float3(
    pCm.x * 0.93 + pCm.y * 0.26 - pCm.z * 0.25,
    pCm.y * 0.78 - pCm.z * 0.62 + pCm.x * 0.15,
    pCm.y * 0.62 + pCm.z * 0.78 - pCm.x * 0.18
);
float3 f2 = rCm * float3(0.112, 0.245, 0.245) + float3(g1 * 1.15, -g1 * 0.90, g1 * 0.95) - float3(T * 17.5, 0.0, T * 3.6);
float g2 = dot(sin(f2), cos(f2.zxy));
float fil = saturate(0.48 + g1 * 0.27 + g2 * 0.19);

// Smooth organic edge erosion fragments outer cool shell into translucent licking wisps
float erode = (1.0 - fil) * 2.1;
float raw = saturate((Temperature - TempOffset - erode) / max(TempRange * 1.38, 0.001));

float softRamp = pow(raw, 1.55);
float hotCore = smoothstep(5.0, 36.0, Temperature);
float wisp = lerp(smoothstep(0.16, 0.84, fil), 0.76 + 0.24 * fil, hotCore);

// Translucent crimson outer flame veil (0.36) -> dense self-absorbing roaring core (1.05)
return saturate(softRamp * lerp(0.36, 1.05, hotCore) * wisp);
