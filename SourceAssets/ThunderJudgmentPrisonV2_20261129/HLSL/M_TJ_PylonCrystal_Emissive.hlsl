float3 n = normalize(NWS);
float3 v = normalize(Cam);
float ndv = saturate(abs(dot(n, v)));
float fren = pow(1.0 - ndv, 2.4);
float h = saturate(VA);
float ch = saturate(Charge);
float fl = max(0.0, Flash);
float gl = saturate(GuanLei);
float burn = Dis.y;

float c1 = Texture2DSample(TC, TCSampler, UV * 1.8 + float2(0.0, -T * 0.28)).r;
float c2 = Texture2DSample(TC, TCSampler, UV * 3.2 + float2(0.27, -T * 0.55)).g;
float nA = Texture2DSample(NT, NTSampler, UV * 2.4 + float2(T * 0.45, -T * 1.2)).r;
float crackWeb = pow(saturate(c1 * 0.65 + c2 * 0.55), 1.65);
float surge = exp(-pow((h - SurgeH) / 0.12, 2.0));
float heart = smoothstep(0.78, 0.96, h);

// Rich deep sapphire-violet crystal body -> crisp electric cyan internal fracture veins -> incandescent imperial sun-gold under GuanLei anchor!
float3 deepBody = lerp(float3(0.10, 0.16, 0.62), float3(0.56, 0.30, 0.04), gl * 0.94);
float3 veinCol  = lerp(float3(0.20, 0.80, 1.0),  float3(1.00, 0.82, 0.22) * 1.24,  gl * 0.94);
float3 whiteHot = float3(0.95, 0.99, 1.0);

float3 body = deepBody * (0.42 + 0.55 * ch + 0.35 * heart) * (0.55 + 0.55 * (1.0 - ndv));
float3 veins = veinCol * (crackWeb * (1.15 + 1.45 * ch + 1.15 * heart) + fren * 0.95 + surge * 1.35);
float3 flashBoost = lerp(veinCol, whiteHot, 0.65) * fl * (1.10 + 1.35 * crackWeb);
float3 col = body + veins + flashBoost + whiteHot * burn * 10.0;
return col;
