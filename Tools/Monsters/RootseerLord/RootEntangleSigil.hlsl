// RootseerLord Skill 5 Royal Purple Briar-Eye Magic Circle (ArcaneCirclesV3 Standard)
// 2K 4-Channel Linear BC7 Texture (T_RootseerLord_RootEntangleSigil_2K) + 3-Layer Counter-Rotation + 1.5s Eruption Surge!
float2 p = (UV - 0.5) * 2.0;
float ang = atan2(p.y, p.x);
float prog = saturate(Progress);
float pulse = saturate(PulseFlash);

// Dramatic radial unfold on telegraph start (0.28 -> 1.0 over first 0.35s)
float expand = lerp(0.28, 1.0, smoothstep(0.0, 0.32, prog));
float2 pExp = p / max(0.08, expand);
float rn = length(pExp);

float centerClear = smoothstep(0.118, 0.136, rn);
float outerClip   = step(rn, 0.994) * (1.0 - smoothstep(0.974, 0.994, rn));
float validMask   = centerClear * outerClip;

// Three independent counter-rotating arcane bands (constant angular velocity -> zero progress whip!)
float aOut  =  Time * 0.28;
float aRune = -Time * 0.44;
float aIn   =  Time * 0.52;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = 0.5 + 0.5 * float2(pExp.x * cO - pExp.y * sO, pExp.x * sO + pExp.y * cO);
float2 uvRune = 0.5 + 0.5 * float2(pExp.x * cR - pExp.y * sR, pExp.x * sR + pExp.y * cR);
float2 uvIn   = 0.5 + 0.5 * float2(pExp.x * cI - pExp.y * sI, pExp.x * sI + pExp.y * cI);

float4 texOut  = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvOut);
float4 texRune = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvRune);
float4 texIn   = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvIn);

// Exact band splits matching step10_author_root_entangle_sigil_2k.py (0.565, 0.785) -> ZERO ghosting!
float mIn   = 1.0 - smoothstep(0.557, 0.573, rn);
float mOut  = smoothstep(0.777, 0.793, rn);
float mRune = smoothstep(0.557, 0.573, rn) * (1.0 - smoothstep(0.777, 0.793, rn));

// Progressive 1.5s charging sweep: runes ignite sequentially around the ring & converge inward before eruption!
float ignOut  = lerp(0.58, 1.0, smoothstep(0.0, 0.30, prog));
float ignIn   = lerp(0.42, 1.0, smoothstep(0.12, 0.65, prog));
float aNorm   = frac((ang + 3.14159265) / 6.2831853 - Time * 0.18);
float ignRune = lerp(0.32, 1.0, smoothstep(aNorm - 0.22, aNorm + 0.06, prog * 1.45 + 0.10));

// Inward contracting danger countdown ring tightening smoothly from r=0.96 -> r=0.14 as prog -> 1.0!
float rWarn = lerp(0.96, 0.14, smoothstep(0.08, 0.98, prog));
float warnBand = exp2(-pow((rn - rWarn) / 0.026, 2.0)) * smoothstep(0.05, 0.25, prog) * outerClip;

float coreOut  = texOut.r  * ignOut;
float coreRune = texRune.g * ignRune;
float coreIn   = texIn.b   * ignIn;
float coreMask = saturate(max(max(coreOut, coreRune), coreIn));
float glowMask = saturate(texOut.a * mOut * ignOut + texRune.a * mRune * ignRune + texIn.a * mIn * ignIn);

// Swirling dark-amethyst & electric-orchid energy currents
float wave1 = pow(saturate(0.5 + 0.5 * cos(ang * 8.0 - Time * 3.8)), 3.4);
float wave2 = pow(saturate(0.5 + 0.5 * cos(ang * 4.0 + Time * 2.4)), 4.0);
float flow = 1.0 + (wave1 * 0.55 + wave2 * 0.35) * (0.45 + 0.55 * prog) + pulse * 0.95;

// Distinct Rootseer Imperial Violet / Orchid-Magenta / Crimson-Amethyst Lock Palette
float3 cDeepPlum = float3(0.32, 0.04, 0.88);
float3 cViolet   = float3(0.68, 0.14, 1.00);
float3 cOrchid   = float3(0.96, 0.22, 0.92);
float3 cHotCore  = float3(1.00, 0.80, 1.00);

float chromaWave = 0.5 + 0.5 * sin(ang * 4.0 - Time * 2.0 + rn * 4.5);
float3 colOuter = lerp(cDeepPlum, cViolet, chromaWave);
float3 colRunes = lerp(cViolet, cOrchid, 0.5 + 0.5 * cos(ang * 4.0 + Time * 2.2));
float3 colInner = lerp(cDeepPlum, cOrchid, 0.45 + 0.50 * pulse);

float wSum = max(0.001, coreOut + coreRune + coreIn);
float3 strokeCol = (colOuter * coreOut + colRunes * coreRune + colInner * coreIn) / wSum;
float3 auraCol   = lerp(colOuter, colRunes, mRune * 0.72 + mIn * 0.42);

float3 hotStroke = lerp(strokeCol, cHotCore, pow(coreMask, 1.05) * (0.42 + 0.38 * pulse));
float3 finalCol  = lerp(auraCol * 1.12, hotStroke * 1.48, saturate(coreMask * 1.35));
finalCol += cHotCore * warnBand * (0.85 + 0.85 * pulse);

// Subtle dark smoky-violet floor tint inside the danger radius so player clearly reads the 2.6m snare footprint
float floorHaze = (0.12 + 0.14 * prog) * (1.0 - smoothstep(0.86, 0.99, rn)) * outerClip;
finalCol += cDeepPlum * floorHaze * 0.55;

float expGuard = clamp(EyeInv.x, 0.36, 1.45);
float gain = (1.60 + 1.90 * prog + 1.55 * pulse) * flow * expGuard;
float combined = saturate(coreMask * 0.95 + glowMask * 0.48 + warnBand * 0.72 + floorHaze * 0.35) * validMask + warnBand * 0.45;
float alpha = saturate((coreMask * 0.92 + glowMask * 0.40 + warnBand * 0.65 + floorHaze * 0.42) * outerClip * Fade);
float3 emissive = finalCol * gain * saturate(combined) * Fade;

return float4(emissive, alpha);
