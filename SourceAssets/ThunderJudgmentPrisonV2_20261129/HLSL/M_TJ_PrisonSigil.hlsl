float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float heat = clamp(StageHeat, 0.0, 2.0);
float prog = saturate(Progress);
float gl = saturate(GuanLei);
float fd = saturate(Fade) * saturate(VA);

float reveal = 1.0 - smoothstep(prog * 1.12 - 0.14, prog * 1.12 + 0.02, r);
float waveFront = exp(-pow((r - prog * 1.04) / 0.055, 2.0)) * step(prog, 0.99);
float outerClip = 1.0 - smoothstep(0.965, 1.0, r);

float aMid = -T * (0.24 + 0.42 * heat);
float aIn  =  T * (0.36 + 0.65 * heat);
float cM = cos(aMid), sM = sin(aMid);
float cI = cos(aIn),  sI = sin(aIn);
float2 uvMid = 0.5 + 0.5 * float2(p.x * cM - p.y * sM, p.x * sM + p.y * cM);
float2 uvIn  = 0.5 + 0.5 * float2(p.x * cI - p.y * sI, p.x * sI + p.y * cI);

float4 sOut = Texture2DSample(Sig, SigSampler, UV);
float4 sMid = Texture2DSample(Sig, SigSampler, uvMid);
float4 sIn  = Texture2DSample(Sig, SigSampler, uvIn);

float mOut = smoothstep(0.76, 0.80, r);
float mMid = smoothstep(0.54, 0.58, r) * (1.0 - mOut);
float mIn  = 1.0 - smoothstep(0.54, 0.58, r);

float lineOut = sOut.r;
float lineMid = sMid.g * mMid;
float lineIn  = sIn.b * mIn;
float glow = sOut.a * mOut + sMid.a * mMid + sIn.a * mIn;

float hexPulse = 0.65 + 0.35 * sin(ang * 6.0 - T * (4.0 + 3.5 * heat));
float hubPulse = exp(-r * r * 15.0) * (0.18 + 0.72 * saturate(heat - 0.35)) * (0.78 + 0.22 * sin(T * 12.0));
float lines = saturate(lineOut * (0.95 + 0.32 * hexPulse) + lineMid * 1.02 + lineIn * (0.85 + 0.42 * heat));

float3 darkBacking = lerp(float3(0.012, 0.020, 0.065), float3(0.055, 0.030, 0.006), gl);
float3 deepViolet  = float3(0.28, 0.10, 0.98);
float3 elecCyan    = float3(0.10, 0.62, 1.0);
float3 whiteHot    = float3(0.86, 0.95, 1.0);
float3 goldCore    = float3(1.0, 0.54, 0.04);

float3 haloCol = lerp(deepViolet, elecCyan, saturate(0.28 + 0.36 * heat));
haloCol = lerp(haloCol, goldCore, gl * 0.85);
float3 lineCol = lerp(elecCyan, whiteHot, saturate(0.14 + 0.28 * heat + lineOut * 0.14));
lineCol = lerp(lineCol, lerp(goldCore, float3(1.0, 0.86, 0.38), 0.32), gl * 0.88);

// Dark arcane backing under the 2K seal rings guarantees razor-sharp readability even on pale daylight stone!
float backMask = saturate(glow * 1.15 + lines * 0.75);
float3 glowEm = haloCol * (glow * (0.75 + heat * 0.65) + hubPulse * 1.30 + waveFront * 1.65)
              + lineCol * (lines * (1.65 + heat * 1.25));
float3 em = lerp(darkBacking, glowEm, saturate(lines * 1.10 + hubPulse * 0.72 + waveFront * 0.80 + glow * 0.38));
float op = saturate((backMask * 0.74 + lines * 0.96 + hubPulse * 0.44 + waveFront * 0.54)) * reveal * outerClip * fd;
return float4(em * fd * reveal * outerClip, op);
