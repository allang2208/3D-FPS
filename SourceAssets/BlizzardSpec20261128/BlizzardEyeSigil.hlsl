// Blizzard Typhoon Eye Arcane Sigil V3 (2026-11-29) — 2K 4-Channel Vector Texture + 3-Layer Counter-Rotation.
// Matches ThunderLance (M_ThunderLanceCircle) and AbsoluteZero (M_AbsoluteZeroSigil) ArcaneV3 standard.
// Channel Packing (T_BlizzardEyeArcaneV3, Linear BC7, sRGB=False):
//   R: 6-fold interlaced glacial hexagram, 6 sweeping typhoon spiral wings, frost medallions & 360-deg vernier.
//   G: 28 distinct calligraphic storm-frost vector runes + ornate dividers.
//   B: Inner typhoon-eye vortex lace (36 slanted cyclone vanes), pearls & 6 focus brackets.
//   A: Band-isolated tight stroke-hugging glow + medallion jewel glints (ZERO counter-rotation ghosting!).
// Strictly open typhoon eye center: rn < 0.422 is 100% zero opacity.
// Organic non-repeating Glacier Blue / Arcane Violet / Cryo Cyan color walk driven by (Time + ColorSeed),
// plus SpirePulse energy flare whenever a Giant Glacier Spire plunges through the eye!

float2 p = (UV - 0.5) * 2.0;
float ang = atan2(p.y, p.x);
float prog = saturate(Progress);
float pulse = saturate(SpirePulse);

// Smooth radial bloom-in on storm deployment (0 -> 0.55s) + subtle expansion breath during spire strike.
float expand = lerp(0.54, 1.0, smoothstep(0.0, 0.55, prog)) * (1.0 + 0.035 * pulse);
float2 pExp = p / max(0.08, expand);
float rn = length(pExp);

// Strict clean central typhoon eye aperture (rn < 0.422 strictly zero) + crisp outer clip.
float centerClear = smoothstep(0.420, 0.432, rn);
float outerClip   = step(rn, 0.994) * (1.0 - smoothstep(0.976, 0.994, rn));
float validMask   = centerClear * outerClip;

// Three independent counter-rotating cyclone layers (accelerates dynamically during spire plunge!).
float spinRate = 1.0 + 0.55 * prog + 0.85 * pulse;
float aOut  = Time * 0.34 * spinRate;
float aRune = -Time * 0.42 * spinRate;
float aIn   = Time * 0.24 * spinRate;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = 0.5 + 0.5 * float2(pExp.x * cO - pExp.y * sO, pExp.x * sO + pExp.y * cO);
float2 uvRune = 0.5 + 0.5 * float2(pExp.x * cR - pExp.y * sR, pExp.x * sR + pExp.y * cR);
float2 uvIn   = 0.5 + 0.5 * float2(pExp.x * cI - pExp.y * sI, pExp.x * sI + pExp.y * cI);

float4 texOut  = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvOut);
float4 texRune = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvRune);
float4 texIn   = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvIn);

// Band masks matching generate_blizzard_eye_arcane_v3.py band_splits=(0.585, 0.855) for locked co-rotating glow.
float mIn   = 1.0 - smoothstep(0.577, 0.593, rn);
float mOut  = smoothstep(0.847, 0.863, rn);
float mRune = smoothstep(0.577, 0.593, rn) * (1.0 - smoothstep(0.847, 0.863, rn));

// Sequential storm ignition: outer cyclone crown & eye brackets ignite immediately; 28 runes sweep on rapidly.
float ignOut  = lerp(0.65, 1.0, smoothstep(0.0, 0.28, prog));
float ignIn   = lerp(0.58, 1.0, smoothstep(0.04, 0.35, prog)) * (1.0 + 0.42 * pulse);
float aNorm   = frac((ang + 3.14159265) / 6.2831853 - Time * 0.14);
float ignRune = lerp(0.35, 1.0, smoothstep(aNorm - 0.22, aNorm + 0.05, prog * 1.35 + 0.22));

float coreOut  = texOut.r  * ignOut;
float coreRune = texRune.g * ignRune;
float coreIn   = texIn.b   * ignIn;
float coreMask = saturate(max(max(coreOut, coreRune), coreIn));
float glowMask = saturate(texOut.a * mOut * ignOut + texRune.a * mRune * ignRune + texIn.a * mIn * ignIn);

// Travelling dual-helix cryo typhoon current gliding around the 6-fold arms & runes.
float wave1 = pow(saturate(0.5 + 0.5 * cos(ang * 3.0 - Time * (3.4 + 2.2 * pulse))), 4.0);
float wave2 = pow(saturate(0.5 + 0.5 * cos(ang * 6.0 + Time * (2.5 + 1.8 * pulse))), 5.0);
float energyFlow = 1.0 + (wave1 * 0.54 + wave2 * 0.38) * (0.45 + 0.55 * prog + 0.45 * pulse);

// Organic non-repeating random color walk across Glacier Blue / Arcane Violet / Cryo Cyan (ArcaneV3 family).
float3 cBlue   = float3(0.16, 0.56, 1.00);
float3 cViolet = float3(0.64, 0.26, 1.00);
float3 cCyan   = float3(0.08, 0.96, 1.00);

float tWalk = Time * 1.05 + ColorSeed * 1.73;
float seg = floor(tWalk);
float fracT = smoothstep(0.08, 0.92, frac(tWalk));
float h0 = frac(sin(seg * 127.1 + ColorSeed * 311.7) * 43758.5453);
float h1 = frac(sin((seg + 1.0) * 127.1 + ColorSeed * 311.7) * 43758.5453);
float i0 = floor(min(2.999, h0 * 3.0));
float i1 = floor(min(2.999, h1 * 3.0));
if (abs(i1 - i0) < 0.5) i1 = fmod(i0 + 1.0 + floor(frac(h1 * 7.3) * 2.0), 3.0);
float3 colA = (i0 < 0.5) ? cBlue : ((i0 < 1.5) ? cViolet : cCyan);
float3 colB = (i1 < 0.5) ? cBlue : ((i1 < 1.5) ? cViolet : cCyan);
float3 primaryCol = lerp(colA, colB, fracT);

float tWalk2 = tWalk + 0.44 + 0.18 * sin(ang * 3.0 - Time * 1.4);
float seg2 = floor(tWalk2);
float fracT2 = smoothstep(0.08, 0.92, frac(tWalk2));
float h2a = frac(sin(seg2 * 127.1 + ColorSeed * 311.7) * 43758.5453);
float h2b = frac(sin((seg2 + 1.0) * 127.1 + ColorSeed * 311.7) * 43758.5453);
float j0 = floor(min(2.999, h2a * 3.0));
float j1 = floor(min(2.999, h2b * 3.0));
if (abs(j1 - j0) < 0.5) j1 = fmod(j0 + 1.0, 3.0);
float3 accA = (j0 < 0.5) ? cBlue : ((j0 < 1.5) ? cViolet : cCyan);
float3 accB = (j1 < 0.5) ? cBlue : ((j1 < 1.5) ? cViolet : cCyan);
float3 accentCol = lerp(accA, accB, fracT2);

float3 innerTint = lerp(lerp(primaryCol, accentCol, 0.50), float3(0.65, 0.98, 1.0), 0.30 + 0.45 * pulse);
float wSum = max(0.001, coreOut + coreRune + coreIn);
float3 strokeChroma = (primaryCol * coreOut + accentCol * coreRune + innerTint * coreIn) / wSum;
float3 auraChroma = lerp(primaryCol, accentCol, mRune * 0.72 + mIn * 0.44);

// Razor-sharp white-hot engraved hairline core inside luminous Blue/Violet/Cyan frost aura.
float3 hotCore = lerp(strokeChroma, float3(0.95, 0.99, 1.0), pow(coreMask, 1.06) * (0.48 + 0.34 * pulse));
float3 finalCol = lerp(auraChroma * 1.15, hotCore * 1.42, saturate(coreMask * 1.38));

float gain = (2.65 + 1.65 * prog + 2.20 * pulse) * energyFlow;
float combined = saturate(coreMask * 0.95 + glowMask * 0.46) * validMask;
float alpha = saturate((coreMask * 0.92 + glowMask * 0.38) * validMask * Fade);
float3 emissive = finalCol * gain * combined * Fade;

return float4(emissive, alpha);
