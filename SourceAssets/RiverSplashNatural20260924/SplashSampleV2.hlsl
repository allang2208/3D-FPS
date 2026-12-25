// WaterImpactV2 Mantaflow FLIP sampler:
// Maps Age [0..1] smoothly across the full non-empty frame range of each variant (0 .. endFrame-1.05)
// so ballistic geysers & entry crowns play their complete natural rise -> crest -> breakup without
// disappearing early on empty trailing frames.
float variantIndex = min(floor(Variant * 4.0), 3.0);
float endFrame = max(EndFrames[(int)variantIndex], 2.0);
float maxFrame = max(endFrame - 1.05, 1.0);
// Slight fast-start ballistic impulse curve (pow(Age, 0.82)): explosive initial eruption, natural hang at apex!
float frame = pow(saturate(Age), 0.82) * maxFrame;
float first = floor(frame);
float sequence = variantIndex * 32.0;

float i0 = sequence + first;
float i1 = sequence + min(first + 1.0, endFrame - 1.0);
float mirror = frac(Variant * 17.31) > 0.5 ? -1.0 : 1.0;
float2 localUV = UV;
localUV.x = 0.5 + (localUV.x - 0.5) * mirror;
localUV = clamp(localUV, 0.5 / 128.0, 127.5 / 128.0);

float2 uv0 = (float2(fmod(i0, 8.0), floor(i0 / 8.0)) + localUV) / float2(8.0, 16.0);
float2 uv1 = (float2(fmod(i1, 8.0), floor(i1 / 8.0)) + localUV) / float2(8.0, 16.0);
float4 a = Texture2DSample(Atlas, AtlasSampler, uv0);
float4 b = (first + 1.0 < endFrame) ? Texture2DSample(Atlas, AtlasSampler, uv1) : float4(0.5, 0.5, 0.0, 0.0);

float weight = frac(frame);
float rawCoverage = lerp(a.a, b.a, weight);
float coverage = saturate((rawCoverage - 0.006) / 0.994);
float3 fields = lerp(a.rgb * a.a, b.rgb * b.a, weight) / max(rawCoverage, 0.001);
fields = lerp(float3(0.5, 0.5, 0.0), fields, smoothstep(0.0, 0.03, coverage));
fields.r = 0.5 + (fields.r - 0.5) * mirror;
#if PIXELSHADER
clip(coverage - 0.00001);
#endif
return float4(fields, coverage);
