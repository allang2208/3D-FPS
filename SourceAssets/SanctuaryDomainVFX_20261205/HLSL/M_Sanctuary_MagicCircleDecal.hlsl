float3 delta = World - Center;
float rad = max(60.0, Radius);
float2 p = delta.xy / rad;
float r = length(p);
float ang = atan2(p.y, p.x);

// True per-pixel world surface normal from depth derivatives: reject walls & stair risers!
float3 cN = cross(ddx(World), ddy(World));
float cLen = length(cN);
float3 geoN = (cLen > 1e-6) ? (cN / cLen) : float3(0.0, 0.0, 1.0);
float slopeMask = smoothstep(0.45, 0.72, abs(geoN.z));

// Vertical projection height band (+/-260 cm default) prevents bleed across multi-story floors
float maxH = max(80.0, MaxHeightZ);
float heightMask = 1.0 - smoothstep(maxH * 0.78, maxH, abs(delta.z));

float prog = saturate(Progress);
float fd = saturate(Fade);
float isCitadel = saturate(1.0 - abs(Mode - 1.0));
float isBlazing = saturate(Mode - 1.0);
float pStr = max(0.0, PulseStrength);
float pWav = saturate(PulseWave);

// Smooth radial cast bloom-in + leading golden inscription wave-front (silky fadeout, zero hard step pop!)
float reveal = 1.0 - smoothstep(prog * 1.14 - 0.16, prog * 1.14 + 0.02, r);
float castWave = exp(-pow((r - prog * 1.02) / 0.050, 2.0)) * smoothstep(1.0, 0.84, prog);
float outerClip = (1.0 - smoothstep(0.972, 0.996, r)) * step(r, 1.015);
float geoGate = reveal * outerClip * slopeMask * heightMask * fd;

// Strictly constant serene counter-rotating angular velocities (NEVER multiply Time by a varying scalar -> zero phase-whip!)
float aOut  =  T * 0.14;
float aRune = -T * 0.20;
float aIn   =  T * 0.09;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = saturate(0.5 + 0.5 * float2(p.x * cO - p.y * sO, p.x * sO + p.y * cO));
float2 uvRune = saturate(0.5 + 0.5 * float2(p.x * cR - p.y * sR, p.x * sR + p.y * cR));
float2 uvIn   = saturate(0.5 + 0.5 * float2(p.x * cI - p.y * sI, p.x * sI + p.y * cI));

float4 sOut  = Texture2DSample(Sig, SigSampler, uvOut);
float4 sRune = Texture2DSample(Sig, SigSampler, uvRune);
float4 sIn   = Texture2DSample(Sig, SigSampler, uvIn);

// Band masks strictly matching generate_sanctuary_domain_textures.py band_splits=(0.580, 0.780)
float mIn   = 1.0 - smoothstep(0.572, 0.588, r);
float mOut  = smoothstep(0.772, 0.788, r);
float mRune = smoothstep(0.572, 0.588, r) * (1.0 - mOut);

// Sequential layer ignition on cast
float ignIn   = lerp(0.68, 1.0, smoothstep(0.00, 0.30, prog));
float ignRune = lerp(0.50, 1.0, smoothstep(0.10, 0.55, prog));
float ignOut  = lerp(0.45, 1.0, smoothstep(0.22, 0.72, prog));

float coreOut  = sOut.r  * ignOut;
float coreRune = sRune.g * ignRune * mRune;
float coreIn   = sIn.b   * ignIn   * mIn;
float coreMask = saturate(max(max(coreOut, coreRune), coreIn));
float glowMask = saturate(sOut.a * mOut * ignOut + sRune.a * mRune * ignRune + sIn.a * mIn * ignIn);

// Travelling dual-helix sacred light current gliding along engraved strokes
float wave1 = pow(saturate(0.5 + 0.5 * cos(ang * 4.0 - T * 2.5)), 3.6);
float wave2 = pow(saturate(0.5 + 0.5 * cos(ang * 8.0 + T * 1.9)), 4.6);
float breath = 0.90 + 0.10 * sin(T * 2.8);
float energyFlow = breath * (1.0 + wave1 * 0.44 + wave2 * 0.30);

// Expanding pulse wave ring across the sigil on Cleanse (1) / JudgmentPulse (2) / BlazingFinale (3)
float pulseRing = exp(-pow((r - pWav * 1.08) / 0.068, 2.0)) * pStr * (1.0 - pWav * 0.50);
float pulseGlow = exp(-pow((r - pWav * 1.04) / 0.160, 2.0)) * pStr * 0.36 * (1.0 - pWav * 0.65);

// Gentle consecrated golden ground pool radiance (keeps open ground textures crisp and natural!)
float perimeterBed = exp(-pow((r - 0.925) / 0.078, 2.0)) * 0.24;
float centerHalo   = exp(-pow((r - 0.165) / 0.055, 2.0)) * 0.18;
float softWash     = (1.0 - smoothstep(0.15, 0.98, r)) * 0.075;
float ambientBed   = (perimeterBed + centerHalo + softWash) * breath;

// Anti-whiteout ACES Sacred Gold Palettes for Base / Core A (Citadel) / Core B (Blazing)
float3 baseAura  = float3(1.00, 0.58, 0.06);
float3 baseLine  = float3(1.00, 0.76, 0.16);
float3 baseCore  = float3(1.00, 0.94, 0.66);

float3 citAura   = float3(1.00, 0.76, 0.24);
float3 citLine   = float3(1.00, 0.90, 0.50);
float3 citCore   = float3(1.00, 0.98, 0.88);

float3 blzAura   = float3(1.00, 0.38, 0.03);
float3 blzLine   = float3(1.00, 0.66, 0.10);
float3 blzCore   = float3(1.00, 0.90, 0.44);

float3 auraCol = lerp(baseAura, citAura, isCitadel);
auraCol = lerp(auraCol, blzAura, isBlazing);

float3 strokeCol = lerp(baseLine, citLine, isCitadel);
strokeCol = lerp(strokeCol, blzLine, isBlazing);

float3 hotCol = lerp(baseCore, citCore, isCitadel);
hotCol = lerp(hotCol, blzCore, isBlazing);

// Pulse tint shift (ivory-gold for Cleanse, bright solar-gold for Judgment, fiery amber-gold for Finale)
float3 pulseCol = (PulseKind > 2.5) ? float3(1.00, 0.54, 0.08)
                : (PulseKind > 1.5) ? float3(1.00, 0.78, 0.20)
                : float3(1.00, 0.94, 0.72);

// Incandescent engraved centerline core inside vibrant cathedral gold stroke halo (soft shoulder prevents white clip!)
float3 finalStroke = lerp(strokeCol, hotCol, pow(coreMask, 1.18) * 0.56);
float3 emRaw = (
    auraCol * (glowMask * 1.32 + ambientBed * 1.05) * energyFlow
  + finalStroke * (coreMask * 2.45) * energyFlow
  + pulseCol * (pulseRing * 1.75 + pulseGlow * 0.85 + castWave * 1.95)
) * (1.0 + 0.14 * isBlazing + 0.10 * saturate(pStr));
float3 em = (emRaw / (1.0 + emRaw * 0.14)) * geoGate;

// Tight 16% warm-bronze stroke-hugging contrast backing for razor readability even under midday sun;
// open floor stays 100% transparent!
float rimDark = smoothstep(0.10, 0.86, glowMask) * 0.16;
float cov = saturate(rimDark + coreMask * 0.92 + glowMask * 0.28 + ambientBed * 0.45 + pulseRing * 0.68 + castWave * 0.58) * geoGate;

return float4(em, cov);
