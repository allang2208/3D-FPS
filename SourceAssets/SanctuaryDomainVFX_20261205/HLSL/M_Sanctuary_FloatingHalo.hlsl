float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float fd = saturate(Fade);
float isCitadel = saturate(1.0 - abs(Mode - 1.0));
float isBlazing = saturate(Mode - 1.0);
float pStr = max(0.0, PulseStrength);

// Strict hollow interior (r < 0.580 is 0.0) -> crisp hovering outer golden rune crown ONLY!
float innerClear = smoothstep(0.580, 0.602, r);
float outerClip  = (1.0 - smoothstep(0.972, 0.995, r)) * step(r, 0.996);
float nearCam    = smoothstep(55.0, 150.0, Depth);
float gate       = innerClear * outerClip * nearCam * fd;

// Strictly constant smooth counter-rotation (never multiply Time by varying params -> zero phase-whip!)
float aOut  = -T * 0.16;
float aRune =  T * 0.24;
float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);

float2 uvOut  = saturate(0.5 + 0.5 * float2(p.x * cO - p.y * sO, p.x * sO + p.y * cO));
float2 uvRune = saturate(0.5 + 0.5 * float2(p.x * cR - p.y * sR, p.x * sR + p.y * cR));

float4 sOut  = Texture2DSample(Sig, SigSampler, uvOut);
float4 sRune = Texture2DSample(Sig, SigSampler, uvRune);

float mOut  = smoothstep(0.772, 0.788, r);
float mRune = 1.0 - mOut;

float coreMask = saturate(max(sOut.r * mOut, sRune.g * mRune));
float glowMask = saturate(sOut.a * mOut + sRune.a * mRune);

float wave = 0.85 + 0.30 * pow(saturate(0.5 + 0.5 * cos(ang * 6.0 - T * 2.8)), 3.0);

float3 colA = lerp(float3(1.00, 0.76, 0.22), float3(1.00, 0.90, 0.52), isCitadel);
colA = lerp(colA, float3(1.00, 0.62, 0.12), isBlazing);
float3 hot = lerp(colA, float3(1.00, 0.97, 0.84), pow(coreMask, 1.1) * 0.58);

float3 em = (colA * glowMask * 0.95 + hot * coreMask * 2.35) * wave * (1.0 + 0.22 * saturate(pStr));
float op = saturate(coreMask * 0.58 + glowMask * 0.20) * (0.58 + 0.12 * saturate(pStr)) * gate;
return float4(em, op);
