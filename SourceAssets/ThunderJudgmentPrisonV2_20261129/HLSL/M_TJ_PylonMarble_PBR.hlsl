// Dual-scale 4K Statuario marble: sweeping monumental Italian veins + sub-millimeter calcite micro-grain!
float2 uMacro = UV * 1.40;
float2 uMicro = UV * 4.10 + float2(0.37, 0.61);
float3 m1 = Texture2DSample(TMBC, TMBCSampler, uMacro).rgb;
float3 m2 = Texture2DSample(TMBC, TMBCSampler, uMicro).rgb;
float3 rn1 = Texture2DSample(TMRN, TMRNSampler, uMacro).rgb;
float3 rn2 = Texture2DSample(TMRN, TMRNSampler, uMicro).rgb;

float3 marble = pow(saturate(m1 * lerp(0.88, 1.08, m2)), 0.90);
// Clean luminous Italian alabaster shading at plinth & cornice (NEVER muddy gray or black voids!)
marble = lerp(marble, marble * float3(0.84, 0.86, 0.90), saturate(VC.g * 0.26));
marble *= lerp(1.0, 0.72, saturate(VC.b));

float runeFill   = Rune.x;
float borderFill = Rune.y;
float bevelAO    = Rune.z;
float inlay      = saturate(runeFill + borderFill * 0.94);

// Crisp laser-carved V-groove stone lip shadow on white marble + deep royal-lapis inlay inside the cut!
marble = lerp(marble, marble * float3(0.36, 0.46, 0.70), saturate(bevelAO * 0.80) * (1.0 - inlay));
float3 lapisInlay = lerp(float3(0.002, 0.022, 0.24), float3(0.24, 0.16, 0.03), saturate(GuanLei) * borderFill * 0.62);
float3 col = lerp(marble, lapisInlay, inlay * 0.97);

// Mirror-honed temple marble roughness (0.14..0.28 smooth polished white marble, 0.36..0.52 along mineral fissures!)
// Satin-carved lapis-lazuli inside the V-groove (0.36 roughness prevents harsh white sun-glare washout on sunlit blue runes!)
float rough = clamp(lerp(rn1.r, rn2.r, 0.35) + VC.g * 0.10 + VC.b * 0.06, 0.14, 0.56);
rough = lerp(rough, 0.36, inlay * 0.92);
return float4(col, rough);
