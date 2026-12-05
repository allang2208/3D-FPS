float h = saturate(UV.y);
float wp = saturate(WaveProgress);
float fd = saturate(Fade);
float nearCam = smoothstep(35.0, 115.0, Depth);

float n1 = Texture2DSample(NT, NTSampler, float2(UV.x * 3.0 + T * 0.85, h * 2.2 - T * 1.9)).r;
float n2 = Texture2DSample(NT, NTSampler, float2(UV.x * 6.0 - T * 1.15, h * 3.6 - T * 2.8)).r;
float swirl = smoothstep(0.24, 0.86, n1 * 0.55 + n2 * 0.45);

float crest = exp(-pow((h - 0.14) / 0.085, 2.0));
float plume = smoothstep(0.02, 0.12, h) * pow(1.0 - smoothstep(0.14, 0.92, h), 1.85) * (0.28 + 0.72 * swirl);

float3 cCleanse = float3(1.00, 0.94, 0.72);
float3 cJudge   = float3(1.00, 0.80, 0.24);
float3 cFinale  = float3(1.00, 0.54, 0.08);
float3 col = (PulseKind > 2.5) ? cFinale : ((PulseKind > 1.5) ? cJudge : cCleanse);
float3 hot = lerp(col, float3(1.00, 0.98, 0.90), saturate(crest * 0.78));

float gain = (PulseKind > 2.5) ? 3.8 : ((PulseKind > 1.5) ? 2.9 : 2.1);
float op = saturate(crest * 0.78 + plume * 0.48) * (1.0 - wp * 0.35) * nearCam * fd;
return float4(hot * gain, op);
