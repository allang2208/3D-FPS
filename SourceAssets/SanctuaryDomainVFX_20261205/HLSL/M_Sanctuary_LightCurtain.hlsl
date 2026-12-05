float h = saturate(UV.y);
float a = UV.x * 6.2831853;
float fd = saturate(Fade);
float isCitadel = saturate(1.0 - abs(Mode - 1.0));
float isBlazing = saturate(Mode - 1.0);
float pStr = max(0.0, PulseStrength);

// Grazing rim weighting: airy transparent center window so magic circle & particles inside read crystal clear!
float2 n2 = NormalWS.xy / max(length(NormalWS.xy), 0.0001);
float2 v2 = ViewDir.xy  / max(length(ViewDir.xy),  0.0001);
float facing = saturate(abs(dot(n2, v2)));
float rim = pow(1.0 - facing, 1.65);
float body = 0.22 + 0.78 * rim;

// Sleek vertically-stretched ascending cathedral golden sun-shafts (16 radiant light beams, zero puffy blobs!)
float n1 = Texture2DSample(NT, NTSampler, float2(UV.x * 7.0 + T * 0.02, h * 0.55 - T * 0.30)).r;
float n2s = Texture2DSample(NT, NTSampler, float2(UV.x * 13.0 - T * 0.03, h * 0.85 - T * 0.45)).r;
float shafts = 0.22 + 0.78 * pow(saturate(0.5 + 0.5 * sin(a * 16.0 + T * 0.35 + (n1 - 0.5) * 1.1)), 2.8);
float rays = smoothstep(0.22, 0.82, n1 * 0.55 + n2s * 0.45);

// Luminous golden base seam welding veil cleanly to outer magic circle + ultra-silky exponential top dissolve (ZERO top rim!)
float baseAnchor = exp(-h * 18.0) * smoothstep(0.0, 0.014, h) * 1.35;
float midVeil    = smoothstep(0.0, 0.035, h) * pow(1.0 - smoothstep(0.02, 0.88, h), 2.35) * shafts * (0.38 + 0.62 * rays);
float topFeather = 1.0 - smoothstep(0.68, 0.94, h);

// Keep 1P view inside domain 100% clear
float nearCam = smoothstep(65.0, 200.0, Depth);
float mask = saturate(baseAnchor * 0.72 + midVeil * 1.15) * body * topFeather * nearCam * OpacityScale * fd;

float3 baseCol = lerp(float3(1.00, 0.66, 0.12), float3(1.00, 0.92, 0.54), saturate(baseAnchor * 0.55 + rim * 0.28));
float3 citCol  = lerp(float3(1.00, 0.82, 0.34), float3(1.00, 0.98, 0.86), saturate(baseAnchor * 0.55 + rim * 0.34));
float3 blzCol  = lerp(float3(1.00, 0.46, 0.05), float3(1.00, 0.84, 0.30), saturate(baseAnchor * 0.55 + rim * 0.30));

float3 col = lerp(baseCol, citCol, isCitadel);
col = lerp(col, blzCol, isBlazing);

float3 em = col * (2.35 + 1.05 * baseAnchor + 1.25 * pStr);
return float4(em, saturate(mask * (1.0 + 0.50 * pStr)));
