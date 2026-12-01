// 100% pure 4K silky mirror-honed Statuario marble vein & calcite micro-normal (sleek smooth temple stone!)
float3 n1 = UnpackNormalMap(Texture2DSample(TMN, TMNSampler, UV * 1.40)).xyz;
float3 n2 = UnpackNormalMap(Texture2DSample(TMN, TMNSampler, UV * 4.10 + float2(0.31, 0.57))).xyz;
float2 marbleXY = n1.xy * 0.42 + n2.xy * 0.18;

// 4-tap finite-difference 3D V-groove chisel slope directly from 4K B-channel depth heightmap!
float3 ln = normalize(LN);
float2 xy = LP.xy;
float r2 = max(dot(xy, xy), 1.0);
float ang = atan2(xy.y, xy.x);
float uR = frac(ang / 2.09439510239);
float vR = 1.0 - saturate(LP.z / 385.0);
float2 dxy_dx = ddx(xy);
float2 dxy_dy = ddy(xy);
float2 gX = clamp(float2((xy.x * dxy_dx.y - xy.y * dxy_dx.x) / (r2 * 2.09439510239), -ddx(LP.z) / 385.0), -0.006, 0.006);
float2 gY = clamp(float2((xy.x * dxy_dy.y - xy.y * dxy_dy.x) / (r2 * 2.09439510239), -ddy(LP.z) / 385.0), -0.006, 0.006);

float f60 = frac(ang / 1.04719755120);
float mask = smoothstep(0.06, 0.13, f60) * smoothstep(0.06, 0.13, 1.0 - f60)
           * (1.0 - smoothstep(0.32, 0.50, abs(ln.z)))
           * smoothstep(18.0, 23.0, LP.z) * (1.0 - smoothstep(381.5, 385.5, LP.z))
           * smoothstep(22.0, 28.0, sqrt(r2))
           * saturate((Charge - 0.12) * 10.0 + Dissolve * 10.0);

float du = 0.0018;
float dv = 0.00042;
float hL = Texture2DSampleGrad(TRune, TRuneSampler, float2(uR - du, vR), gX, gY).b;
float hR = Texture2DSampleGrad(TRune, TRuneSampler, float2(uR + du, vR), gX, gY).b;
float hU = Texture2DSampleGrad(TRune, TRuneSampler, float2(uR, vR - dv), gX, gY).b;
float hD = Texture2DSampleGrad(TRune, TRuneSampler, float2(uR, vR + dv), gX, gY).b;
float2 chiselXY = float2((hR - hL) * 0.72, (hD - hU) * 0.72) * mask;

return normalize(float3(marbleXY + chiselXY, 1.0));
