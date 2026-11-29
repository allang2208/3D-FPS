// Dragon Breath Volume V8 R7.3: Zero-extra-sample rotated multi-scale 3D curl-gyroid UVW domain warp.
// Uses non-axis-aligned rotated octaves to eliminate periodic grid repetition while carving sweeping,
// organic roaring dragon-fire billows and fluid curling flame tongues cleanly within raymarch Nyquist limits.

float3 ext = max(GridExtents.xyz, float3(400.0, 400.0, 300.0));
float3 pCm = LocalUVW * ext;

// Primary sweeping dragon-fire billow curl (elongated along +X jet stream, buoyant rise along +Z)
float3 p1 = pCm * float3(0.044, 0.092, 0.092) - float3(T * 11.5, 0.0, T * 2.2);
float3 w1 = float3(
    sin(p1.y + 0.4 * p1.x) * cos(p1.z - 0.3 * p1.y),
    sin(p1.z - 0.35 * p1.y) * cos(p1.x + 0.45 * p1.z),
    sin(p1.x + 0.3 * p1.z) * cos(p1.y - 0.4 * p1.x)
);

// Irrationally rotated secondary frame (~38 deg YZ + skew) to destroy all axis-aligned sawtooth repetition
float3 rCm = float3(
    pCm.x * 0.94 + pCm.y * 0.24 - pCm.z * 0.24,
    pCm.y * 0.79 - pCm.z * 0.61 + pCm.x * 0.14,
    pCm.y * 0.61 + pCm.z * 0.79 - pCm.x * 0.17
);
float3 p2 = rCm * float3(0.102, 0.198, 0.198) + w1 * 1.10 - float3(T * 16.5, 0.0, T * 3.4);
float3 w2 = float3(
    sin(p2.y + p2.z * 0.8),
    cos(p2.z - p2.x * 0.8),
    sin(p2.x + p2.y * 0.8)
);

float3 dispCm = (w1 * 0.74 + w2 * 0.26) * float3(22.0, 13.5, 13.5);

// Keep nozzle throat anchored & focused; ramp full organic billowing smoothly down the fan
float nozzleRamp = smoothstep(0.03, 0.16, LocalUVW.x);
// Fade smoothly to zero near [0,1]^3 domain walls to prevent boundary clipping
float3 edgeDist = min(LocalUVW, 1.0 - LocalUVW);
float edgeMask = saturate(min(edgeDist.x, min(edgeDist.y, edgeDist.z)) * 14.0);

float3 warped = LocalUVW + (dispCm / ext) * (nozzleRamp * edgeMask);
return clamp(warped, float3(0.002, 0.002, 0.002), float3(0.998, 0.998, 0.998));
