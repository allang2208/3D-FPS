float4 s = Texture2DSample(Sc, ScSampler, UV);
float n = Texture2DSample(NT, NTSampler, UV * 3.8 + float2(T * 0.22, -T * 0.17)).r;
float g = max(0.0, Glow);
float fd = saturate(Fade) * saturate(VA) * s.a;

float cracks = s.r;
float soot   = s.g;
float embers = s.b;

float flicker = 0.76 + 0.40 * smoothstep(0.34, 0.84, n) * (0.72 + 0.28 * sin(T * 17.0 + cracks * 11.0));
float heatMask = saturate((cracks * 0.90 + embers * 0.65) * g);

// Deep pitch-black charred volcanic crater floor + crisp searing indigo-cyan Lichtenberg lightning slag fissures!
float3 charBlack  = float3(0.005, 0.006, 0.010);
float3 coolIndigo = float3(0.20, 0.10, 0.72);
float3 hotCyan    = float3(0.18, 0.74, 1.0);
float3 whiteSlag  = float3(0.92, 0.97, 1.0);

float3 crackCol = lerp(coolIndigo, hotCyan, saturate(heatMask * 1.10));
crackCol = lerp(crackCol, whiteSlag, saturate((heatMask - 0.68) * 2.4));
float3 em = lerp(charBlack, crackCol * (1.15 + 2.45 * heatMask) * flicker, saturate(pow(heatMask, 1.25) * 1.15));
float op = saturate(soot * 0.96 + cracks * (0.55 + 0.42 * saturate(g)) + embers * 0.30 * saturate(g)) * fd;
return float4(em, op);
