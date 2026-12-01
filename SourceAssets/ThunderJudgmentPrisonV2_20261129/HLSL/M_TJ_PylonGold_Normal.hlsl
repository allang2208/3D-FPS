float3 n1 = UnpackNormalMap(Texture2DSample(TN, TNSampler, UV * 1.35)).xyz;
float3 n2 = UnpackNormalMap(Texture2DSample(TN, TNSampler, UV * 3.85 + float2(0.31, 0.53))).xyz;
float2 silkyXY = n1.xy * 0.30 + n2.xy * 0.14;
return normalize(float3(silkyXY, 1.0));
