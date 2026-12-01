float3 n = normalize(NWS);
float3 v = normalize(Cam);
float ndv = saturate(abs(dot(n, v)));
float fren = pow(1.0 - ndv, 2.3);
float core = pow(ndv, 1.8);
float et = saturate(Eternal);
float inh = saturate(Inhale);
float fd = saturate(Fade);
float inten = max(0.0, Intensity);

float2 uv1 = UV * float2(3.8, 2.4) + float2(T * 1.45, -T * 0.95);
float2 uv2 = UV * float2(6.5, 4.2) + float2(-T * 2.20, T * 1.35);
float n1 = Texture2DSample(NT, NTSampler, uv1).r;
float n2 = Texture2DSample(NT, NTSampler, uv2).r;
float filaments = pow(saturate(1.0 - abs(n1 - n2) * 3.0), 3.6);
float plasmaSwirl = saturate(n1 * 0.65 + n2 * 0.55);

// Mode 0: Supercritical ball-lightning singularity (deep dark-indigo vortex pockets + razor electric cyan/white lightning web + tight hot inner pinch!)
float3 deepPlasma = float3(0.012, 0.018, 0.095);
float3 midPlasma  = lerp(float3(0.18, 0.08, 0.82), float3(0.08, 0.58, 1.0), plasmaSwirl);
float3 whiteCore  = float3(0.95, 0.99, 1.0);
float pinchCore   = pow(ndv, 5.2) * (0.45 + 0.45 * inh);
float3 superCol   = lerp(deepPlasma, midPlasma * (0.72 + 0.45 * inh), saturate(pow(plasmaSwirl, 1.45) * 0.80 + fren * 0.45));
superCol += lerp(float3(0.18, 0.78, 1.0), whiteCore, 0.62) * filaments * (2.2 + 1.8 * inh);
superCol += lerp(float3(0.24, 0.80, 1.0), whiteCore, 0.72) * pinchCore * (1.5 + 1.4 * inh);
superCol += float3(0.32, 0.18, 1.0) * fren * (1.1 + 0.75 * inh);

// Mode 1: Eternal Core — pitch-black gravitational event horizon center + blistering violet-cyan accretion rim!
float3 gravVoid = float3(0.004, 0.002, 0.015);
float3 gravRim  = lerp(float3(0.55, 0.14, 1.0), float3(0.18, 0.82, 1.0), filaments);
float rimMask   = saturate(pow(fren, 1.15) * 1.45 + filaments * 0.65 * (1.0 - pow(ndv, 1.4)));
float3 etCol    = lerp(gravVoid, gravRim * (1.8 + filaments * 3.2), rimMask);

float3 col = lerp(superCol, etCol, et) * clamp(inten, 0.3, 1.65);
float op = saturate(lerp(0.86 + fren * 0.14 + filaments * 0.14, 0.97, et)) * fd;
return float4(col, op);
