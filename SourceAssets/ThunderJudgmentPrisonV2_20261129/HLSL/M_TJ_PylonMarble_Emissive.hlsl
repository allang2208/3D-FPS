float3 n = normalize(NWS);
float3 v = normalize(Cam);
float fren = pow(1.0 - saturate(abs(dot(n, v))), 4.0);
float h = saturate(VA);
float ch = saturate(Charge);
float fl = max(0.0, Flash);
float gl = saturate(GuanLei);
float burn = Dis.y;

float runeFill   = Rune.x;
float borderFill = Rune.y;
float bevelAO    = Rune.z;
float innerCore  = Rune.w;

float nA = Texture2DSample(NT, NTSampler, float2(UV.x * 2.2, h * 3.8 - T * 1.7)).r;
float nB = Texture2DSample(NT, NTSampler, float2(UV.x * 4.6 + 0.3, h * 6.2 + T * 0.9)).r;
float flow = 0.78 + 0.38 * smoothstep(0.28, 0.84, nA * 0.65 + nB * 0.35);
float surgeBand = exp(-pow((h - SurgeH) / 0.11, 2.0));

// Anti-whiteout ACES-tuned Royal Sapphire outer stroke + razor-sharp Electric Azure V-groove centerline!
// Zero red washout so runes stay VIVID JEWEL BLUE even under blazing direct sunlight, and NEVER muddy shaded marble!
float3 deepCobalt = float3(0.001, 0.065, 0.96);
float3 royalBlue  = float3(0.004, 0.18, 1.00);
float3 azureCore  = float3(0.020, 0.44, 1.00);
float3 goldTrim   = float3(1.00, 0.70, 0.14);
float3 whiteHot   = float3(0.92, 0.97, 1.00);

float3 wallCol   = lerp(deepCobalt, royalBlue, saturate(0.25 + 0.45 * flow + 0.35 * surgeBand));
float3 coreCol   = lerp(royalBlue, azureCore, saturate(0.55 + 0.45 * surgeBand + fl * 0.45));
coreCol          = lerp(coreCol, float3(0.96, 0.88, 0.56), gl * 0.34);
float3 borderCol = lerp(lerp(deepCobalt, royalBlue, 0.45), goldTrim, gl * 0.96);

float energyMul  = (0.72 + 0.60 * ch + 0.85 * surgeBand + 1.45 * fl) * flow;
float3 runeEm    = wallCol * (runeFill * (1.0 - innerCore * 0.62) * 1.35 * energyMul)
                 + coreCol * (innerCore * 2.25 * energyMul)
                 + borderCol * (borderFill * (1.15 + gl * 0.48) * energyMul)
                 + deepCobalt * (pow(bevelAO, 1.7) * (0.12 + 0.14 * ch + 0.32 * fl));

float3 ambientEdge = royalBlue * (fren * (0.010 + fl * 0.16));
float3 col = runeEm + ambientEdge + lerp(azureCore, whiteHot, 0.55) * burn * 8.5;
return col;
