float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float fd = saturate(Fade);
float sp = max(0.2, SpinSpeed);
float fl = max(0.0, FlashPulse);
float vg = saturate(VerdictEyeGlow);

float a1 = T * 0.22 * sp;
float a2 = -T * 0.13 * sp;
float c1 = cos(a1), s1 = sin(a1);
float c2 = cos(a2), s2 = sin(a2);
float2 uv1 = 0.5 + 0.5 * float2(p.x * c1 - p.y * s1, p.x * s1 + p.y * c1);
float2 uv2 = 0.5 + 0.5 * float2(p.x * c2 - p.y * s2, p.x * s2 + p.y * c2);

float4 v1 = Texture2DSample(Vtx, VtxSampler, uv1);
float4 v2 = Texture2DSample(Vtx, VtxSampler, uv2);

// 100% preserve classic swirling supercell clouds & dramatic deep dark-indigo storm eye ring!
float cloud = saturate(v1.r * 0.68 + v2.r * 0.42);
float veins = saturate(v1.g * 0.85 + v2.g * 0.45);
float wisps = saturate(v1.b * 0.72 + v2.b * 0.35);
float outerEdge = 1.0 - smoothstep(0.42, 0.96, r);
float origEdge  = outerEdge * saturate(v1.a * 0.78 + v2.a * 0.42);

// Seal ONLY the tiny bare blue-sky hole (r < 0.19) with deep brooding storm-abyss cloud fill (NEVER milky whiteout!)
float n1 = Texture2DSample(NT, NTSampler, uv1 * 2.8 + float2(T * 0.16, -T * 0.12)).r;
float n2 = Texture2DSample(NT, NTSampler, uv2 * 4.2 + float2(-T * 0.22, T * 0.17)).r;
float eyeSwirl = saturate(n1 * 0.55 + n2 * 0.45);
float eyeAbyss = exp(-pow(r / 0.195, 2.4));

float3 cloudDark = float3(0.014, 0.018, 0.042);
float3 cloudRim  = float3(0.095, 0.12, 0.24);
float3 arcCol    = lerp(float3(0.38, 0.48, 1.0), float3(0.92, 0.96, 1.0), saturate(veins * 0.85 + fl * 0.4));
float eyeRing    = exp(-pow((r - 0.24) / 0.12, 2.0)) * (0.38 + 0.85 * fl);

float3 col = lerp(cloudDark, cloudRim, cloud * 0.62 + wisps * 0.32);
// Keep sealed center deep brooding storm-indigo so the white-blue Verdict bolt pops crisply!
col = lerp(col, float3(0.015, 0.024, 0.060) * (0.72 + 0.56 * eyeSwirl), eyeAbyss * (1.0 - cloud) * 0.94);
col += arcCol * (veins * (0.45 + 3.4 * fl) + wisps * (0.28 + 1.05 * fl) + eyeRing * 1.35);

// Tight localized white-cyan plasma entry point right where the Verdict bolt drops out (r < 0.15),
// preserving the full dark navy-blue storm eye wall (r ~ 0.16..0.28) around it!
float entryCore  = exp(-r * r * 115.0);
float entryHalo  = exp(-r * r * 28.0) * (0.74 + 0.34 * eyeSwirl);
float entryVeins = pow(saturate(1.0 - abs(n1 - n2) * 3.0), 3.2) * exp(-r * r * 22.0);
float3 entryCol  = lerp(float3(0.18, 0.58, 1.0), float3(0.92, 0.98, 1.0), saturate(entryCore * 0.92 + entryVeins * 0.45));
col += entryCol * (entryCore * 3.1 + entryHalo * 1.20 + entryVeins * 1.55) * vg / clamp(Exposure, 0.40, 2.0);

float origOp = saturate(cloud * 0.86 + veins * (0.25 + 0.52 * saturate(fl)) + eyeRing * 0.32) * origEdge;
float op = saturate(max(origOp, eyeAbyss * 0.94 * outerEdge) + (entryCore * 0.96 + entryHalo * 0.65) * vg * outerEdge) * fd;
return float4(col, op);
