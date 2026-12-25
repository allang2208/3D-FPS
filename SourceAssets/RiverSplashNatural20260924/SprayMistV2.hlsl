// WaterImpactV2 Torn Sunlit Atomized Spray Mist (reuses resident T_Ocean_Foam, +0 MB VRAM).
// Delayed bloom (smoothstep 0.05..0.24) keeps the sharp initial Mantaflow crown un-obscured,
// then breaks into an airy, wispy backlit fine-mist veil — NEVER a milky circular fog ball!
float2 p = (UV - 0.5) * 2.0;
float2 ps = p * float2(1.08, 0.88);
float r = length(ps);
float theta = atan2(ps.y, ps.x);
float edgeJitter = 0.14 * sin(theta * 3.0 + Variant * 6.283) + 0.09 * cos(theta * 5.0 - Variant * 9.4);
float radial = pow(saturate(1.0 - saturate((r + edgeJitter) * 1.02)), 1.9);

float2 uv1 = UV * 2.1 + float2(Variant * 0.61, Variant * 0.37 - Age * 0.26);
float2 uv2 = UV * 4.2 + float2(-Variant * 0.43 + Age * 0.11, Variant * 0.79 - Age * 0.18);
float n1 = Texture2DSample(FoamTex, FoamTexSampler, uv1).r;
float n2 = Texture2DSample(FoamTex, FoamTexSampler, uv2).r;
float wisp = pow(saturate(n1 * 0.62 + n2 * 0.58), 1.15);
float torn = smoothstep(0.08, 0.72, wisp);

float life = smoothstep(0.05, 0.22, Age) * (1.0 - smoothstep(0.36, 1.0, Age));
return saturate(radial * torn * life * Alpha * 0.82);
