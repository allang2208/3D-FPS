// Royal Amethyst Boss Volley Magic Circle (ArcaneCirclesV3 Standard)
// 2K 4-Channel Linear BC7 Texture (T_Construct_PurpleSigil_2K) + 3-Layer Counter-Rotation + Firing Pulse!
float2 p = (UV - 0.5) * 2.0;
float ang = atan2(p.y, p.x);
float prog = saturate(Progress);
float pulse = saturate(PulseFlash);

// Smooth dramatic radial unfold on summon (0.32 -> 1.0)
float expand = lerp(0.32, 1.0, smoothstep(0.0, 0.55, prog));
float2 pExp = p / max(0.08, expand);
float rn = length(pExp);

float centerClear = smoothstep(0.130, 0.148, rn);
float outerClip   = step(rn, 0.994) * (1.0 - smoothstep(0.976, 0.994, rn));
float validMask   = centerClear * outerClip;

// Three independent counter-rotating arcane rings (constant angular speed -> zero progress whip!)
float aOut  =  Time * 0.24;
float aRune = -Time * 0.38;
float aIn   =  Time * 0.46;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = 0.5 + 0.5 * float2(pExp.x * cO - pExp.y * sO, pExp.x * sO + pExp.y * cO);
float2 uvRune = 0.5 + 0.5 * float2(pExp.x * cR - pExp.y * sR, pExp.x * sR + pExp.y * cR);
float2 uvIn   = 0.5 + 0.5 * float2(pExp.x * cI - pExp.y * sI, pExp.x * sI + pExp.y * cI);

float4 texOut  = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvOut);
float4 texRune = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvRune);
float4 texIn   = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvIn);

// Exact band splits matching generate_construct_purple_sigil.py (0.565, 0.785) -> ZERO ghosting!
float mIn   = 1.0 - smoothstep(0.557, 0.573, rn);
float mOut  = smoothstep(0.777, 0.793, rn);
float mRune = smoothstep(0.557, 0.573, rn) * (1.0 - smoothstep(0.777, 0.793, rn));

float ignOut = lerp(0.55, 1.0, smoothstep(0.0, 0.35, prog));
float ignIn  = lerp(0.45, 1.0, smoothstep(0.08, 0.48, prog));
float aNorm  = frac((ang + 3.14159265) / 6.2831853 - Time * 0.16);
float ignRune = lerp(0.35, 1.0, smoothstep(aNorm - 0.25, aNorm + 0.06, prog * 1.35 + 0.15));

float coreOut  = texOut.r  * ignOut;
float coreRune = texRune.g * ignRune;
float coreIn   = texIn.b   * ignIn;
float coreMask = saturate(max(max(coreOut, coreRune), coreIn));
float glowMask = saturate(texOut.a * mOut * ignOut + texRune.a * mRune * ignRune + texIn.a * mIn * ignIn);

// Travelling arcane amethyst plasma currents gliding around the 12 launch portals
float wave1 = pow(saturate(0.5 + 0.5 * cos(ang * 6.0 - Time * 3.4)), 3.6);
float wave2 = pow(saturate(0.5 + 0.5 * cos(ang * 12.0 + Time * 2.5)), 4.5);
float flow = 1.0 + (wave1 * 0.55 + wave2 * 0.38) * (0.45 + 0.55 * prog) + pulse * 0.85;

// Rich dark-fantasy Royal Purple / Imperial Violet / Electric Magenta-Lavender palette
float3 cDeepViolet = float3(0.34, 0.06, 0.92);
float3 cAmethyst   = float3(0.62, 0.16, 1.00);
float3 cMagenta    = float3(0.86, 0.24, 1.00);
float3 cHotCore    = float3(0.96, 0.82, 1.00);

float chromaWave = 0.5 + 0.5 * sin(ang * 3.0 - Time * 1.8 + rn * 4.0);
float3 colOuter = lerp(cDeepViolet, cAmethyst, chromaWave);
float3 colRunes = lerp(cAmethyst, cMagenta, 0.5 + 0.5 * cos(ang * 4.0 + Time * 2.1));
float3 colInner = lerp(cDeepViolet, cMagenta, 0.45 + 0.45 * pulse);

float wSum = max(0.001, coreOut + coreRune + coreIn);
float3 strokeCol = (colOuter * coreOut + colRunes * coreRune + colInner * coreIn) / wSum;
float3 auraCol   = lerp(colOuter, colRunes, mRune * 0.75 + mIn * 0.40);

float3 hotStroke = lerp(strokeCol, cHotCore, pow(coreMask, 1.05) * (0.46 + 0.32 * pulse));
float3 finalCol  = lerp(auraCol * 1.15, hotStroke * 1.48, saturate(coreMask * 1.35));

float expGuard = clamp(EyeInv.x, 0.36, 1.48);
float gain = (1.65 + 1.85 * prog + 1.45 * pulse) * flow * expGuard;
float combined = saturate(coreMask * 0.95 + glowMask * 0.46) * validMask;
float alpha = saturate((coreMask * 0.92 + glowMask * 0.38) * validMask * Fade);
float3 emissive = finalCol * gain * combined * Fade;

return float4(emissive, alpha);
