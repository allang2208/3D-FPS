float2 uMacro = UV * 1.35;
float2 uMicro = UV * 3.85 + float2(0.31, 0.53);
float3 g1 = Texture2DSample(TBC, TBCSampler, uMacro).rgb;
float3 g2 = Texture2DSample(TBC, TBCSampler, uMicro).rgb;
float3 r1 = Texture2DSample(TRHM, TRHMSampler, uMacro).rgb;
float3 r2 = Texture2DSample(TRHM, TRHMSampler, uMicro).rgb;

// Pure, luminous, sleek 22k champagne-royal gold (clean high-luxury palace gold paired with snow-white Statuario marble!)
float3 col = g1 * lerp(0.95, 1.05, g2);
// Gentle bright champagne-gold sheen along beveled catch-lights & elevated trim
col = lerp(col, float3(1.00, 0.87, 0.50), saturate(VC.r) * 0.16);
// Celestial radiant-gold enrichment on GuanLeiBoost
col = lerp(col, float3(1.00, 0.84, 0.34), saturate(GuanLei) * 0.30);
// Subtle, clean joint grounding (NEVER dark muddy brown or dirty blotches!)
col *= lerp(1.0, 0.84, saturate(VC.b));

// Mirror-satin luxury gold roughness (0.09..0.19): uninterrupted liquid-smooth reflections with whisper-fine silk luster!
float rough = clamp(lerp(r1.r, r2.r, 0.30) + saturate(VC.b) * 0.035, 0.09, 0.21);
return float4(col, rough);
