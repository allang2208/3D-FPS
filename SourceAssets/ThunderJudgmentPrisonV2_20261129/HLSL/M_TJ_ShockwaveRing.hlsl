float v = UV.y;
float wp = saturate(WaveProg);
float fd = saturate(Fade) * saturate(VA);

float n1 = Texture2DSample(NT, NTSampler, float2(UV.x * 1.4 + T * 1.2, v * 2.2 - T * 2.8)).r;
float n2 = Texture2DSample(NT, NTSampler, float2(UV.x * 2.6 - T * 1.8, v * 3.4 - T * 4.2)).r;
float plasma = smoothstep(0.28, 0.86, n1 * 0.55 + n2 * 0.45);

float crest = exp(-pow((v - 0.74) / 0.12, 2.0));
float wake  = smoothstep(0.06, 0.72, v) * (1.0 - smoothstep(0.76, 0.98, v)) * (0.42 + 0.75 * plasma);

float3 violet = float3(0.45, 0.20, 1.0);
float3 cyan   = float3(0.26, 0.84, 1.0);
float3 whiteH = float3(0.96, 0.99, 1.0);

float3 col = lerp(violet, cyan, saturate(plasma * 0.75 + crest * 0.6));
col = lerp(col, whiteH, saturate(crest * 0.86));
float boost = Intensity * (1.25 - 0.45 * wp);
float op = saturate(crest * 0.92 + wake * 0.66) * fd;
return float4(col * (crest * 4.0 + wake * 2.0) * boost, op);
