float3 ln = normalize(LN);
float2 xy = LP.xy;
float r2 = max(dot(xy, xy), 1.0);
float rCm = max(sqrt(r2), 25.0);
float ang = atan2(xy.y, xy.x);

// Period 120 deg = 2 adjacent marble faces (Variant A at 30/150/270 deg, Variant B at 90/210/330 deg)
float uRune = frac(ang / 2.09439510239);
float vRune = 1.0 - saturate(LP.z / 385.0);

// Exact continuous analytical gradient of atan2(y,x) -> ZERO mip-drop at face boundaries or +/-PI!
float2 dxy_dx = ddx(xy);
float2 dxy_dy = ddy(xy);
float du_dx = (xy.x * dxy_dx.y - xy.y * dxy_dx.x) / (r2 * 2.09439510239);
float du_dy = (xy.x * dxy_dy.y - xy.y * dxy_dy.x) / (r2 * 2.09439510239);
float dv_dx = -ddx(LP.z) / 385.0;
float dv_dy = -ddy(LP.z) / 385.0;
float2 gX = clamp(float2(du_dx, dv_dx), -0.006, 0.006);
float2 gY = clamp(float2(du_dy, dv_dy), -0.006, 0.006);

float f60 = frac(ang / 1.04719755120);
float faceMask = smoothstep(0.06, 0.13, f60) * smoothstep(0.06, 0.13, 1.0 - f60);
float vertMask = 1.0 - smoothstep(0.32, 0.50, abs(ln.z));
float zValid   = smoothstep(18.0, 23.0, LP.z) * (1.0 - smoothstep(381.5, 385.5, LP.z));
float rValid   = smoothstep(22.0, 28.0, rCm);
float isPylon  = saturate((Charge - 0.12) * 10.0 + Dissolve * 10.0);
float mask     = faceMask * vertMask * zValid * rValid * isPylon;

// Subtle 4-step physical V-groove POM depth offset (~1.1 cm carved chisel depth into white marble!)
float3 vl = normalize(VL);
float3 radDir = float3(xy / rCm, 0.0);
float3 tanU   = float3(-radDir.y, radDir.x, 0.0);
float3 tanV   = float3(0.0, 0.0, -1.0);
float vDotN   = max(abs(dot(vl, radDir)), 0.28);
float pomFade = smoothstep(0.18, 0.48, abs(dot(vl, radDir))) * mask;
float2 maxShift = float2(
    (-dot(vl, tanU) / vDotN) * (1.10 / (rCm * 2.09439510239)),
    (-dot(vl, tanV) / vDotN) * (1.10 / 385.0)
) * pomFade;

float2 uvP = float2(uRune, vRune);
float curDepth = 0.0;
[unroll]
for (int i = 0; i < 4; ++i)
{
    float grooveD = Texture2DSampleGrad(TRune, TRuneSampler, uvP, gX, gY).b;
    curDepth = lerp(curDepth, grooveD, 0.65);
    uvP = float2(uRune, vRune) + maxShift * curDepth;
}

float4 s = Texture2DSampleGrad(TRune, TRuneSampler, uvP, gX, gY);

// True vector-sharp anti-aliased SDF edge via screen-space derivative fwidth()!
float wR = clamp(fwidth(s.r) * 0.72, 0.0014, 0.038);
float wG = clamp(fwidth(s.g) * 0.72, 0.0014, 0.038);
float runeFill   = smoothstep(0.50 - wR, 0.50 + wR, s.r) * mask;
float borderFill = smoothstep(0.50 - wG, 0.50 + wG, s.g) * mask;
// Crisp carved chisel-edge shadow right outside the V-groove lip (gives tactile engraved depth on bright white marble!)
float maxSdf     = max(s.r, s.g);
float bevelAO    = smoothstep(0.37, 0.495, maxSdf) * (1.0 - smoothstep(0.495, 0.530, maxSdf)) * mask;
// Deep V-groove chisel centerline core (from 4K B-channel depth heightmap) for dual-tone royal-sapphire rim + electric-azure heart!
float innerCore  = smoothstep(0.28, 0.84, s.b) * saturate(runeFill + borderFill * 0.48);
return float4(runeFill, borderFill, bevelAO, innerCore);
