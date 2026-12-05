float h = saturate(UV.y);
float a = UV.x * 6.2831853;
float fd = saturate(Fade);
float nearCam = smoothstep(32.0, 120.0, Depth);

// Soft cylindrical cross-section falloff (incandescent golden solar core down center, zero hard edge!)
float2 n2 = NormalWS.xy / max(length(NormalWS.xy), 0.0001);
float2 v2 = ViewDir.xy  / max(length(ViewDir.xy),  0.0001);
float facing = saturate(abs(dot(n2, v2)));
float rSq = 1.0 - facing * facing;
float radial = (exp(-4.2 * rSq) - exp(-4.2)) / (1.0 - exp(-4.2));
float innerCore = pow(facing, 4.0);

// Sleek vertically stretched celestial solar light shafts (ZERO cloudy grey blobs!)
float n1 = Texture2DSample(NT, NTSampler, float2(UV.x * 7.0 + T * 0.18, h * 0.40 - T * 1.45)).r;
float n2s = Texture2DSample(NT, NTSampler, float2(UV.x * 13.0 - T * 0.24, h * 0.68 - T * 2.10)).r;
float rayHarm = 0.52 + 0.48 * pow(saturate(0.5 + 0.5 * sin(a * 14.0 - T * 2.2 + (n1 - 0.5) * 1.4)), 2.4);
float streaks = (0.58 + 0.52 * smoothstep(0.20, 0.85, n1 * 0.55 + n2s * 0.45)) * rayHarm;

float botFlare = 1.0 + exp(-h * 12.0) * 0.85;
float botFade  = smoothstep(0.0, 0.025, h);
float topFade  = pow(1.0 - smoothstep(0.52, 0.98, h), 1.85);

// Rich sovereign solar gold -> bright amber-gold -> warm golden-ivory heart (NEVER dull grey!)
float3 goldRim = float3(1.00, 0.44, 0.03);
float3 sunMid  = float3(1.00, 0.74, 0.14);
float3 sunCore = float3(1.00, 0.94, 0.56);

float3 col = lerp(goldRim, sunMid, saturate(radial * 0.80 + streaks * 0.20));
col = lerp(col, sunCore, saturate(innerCore * 0.82));

float op = saturate(radial * streaks * botFlare * botFade * topFade * nearCam) * fd * 0.72;
return float4(col * (2.65 + 2.25 * innerCore), op);
