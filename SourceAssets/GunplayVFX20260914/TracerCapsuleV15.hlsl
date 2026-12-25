// V15.6 Core Short Glowing Capsule Shader (BLEND_TRANSLUCENT, MSM_UNLIT).
// High-craft directional supersonic incandescent short capsule:
//   - Exact analytical capsule normal (true smooth hemispherical ends, zero scale distortion)
//   - Directional 3-stop thermal blackbody gradient calibrated for ACES:
//       blistering white-gold leading nose -> luminous molten gold mid-body -> deep crimson-orange rear dome
//     Immediately communicates forward flight velocity even in a single frame!
//   - Subtle high-frequency plasma shimmer along outer jacket
//   - Solid translucent alpha so the capsule pops crisply against BOTH bright daylight sky and dark interiors
float L = max(LengthCM, 1.0);
float D = max(DiameterCM, 0.1);
float R = 0.5 * D;
float stretch = max(CapStretch, 0.5);
float capLen = min(R * stretch, 0.48 * L);
float halfCyl = max(0.0, 0.5 * L - capLen);

// Post-WPO local coordinates converted to true metric centimetres in capsule orthonormal frame.
float3 pMetric = float3(
    LocalPosition.x * (D * 0.01),
    LocalPosition.y * (D * 0.01),
    LocalPosition.z * (L * 0.01)
);
float zSpine = clamp(pMetric.z, -halfCyl, halfCyl);
float dz = pMetric.z - zSpine;
float invStretch2 = 1.0 / (stretch * stretch);
float3 nMetric = float3(pMetric.x, pMetric.y, dz * invStretch2);
float nLen = length(nMetric);
nMetric = (nLen > 1e-4) ? (nMetric / nLen) : float3(0.0, 0.0, (LocalPosition.z >= 0.0) ? 1.0 : -1.0);

// Exact undistorted view vector in capsule orthonormal frame.
float3 vMetric = ViewLocalRaw * float3(D, D, L);
float vLen = length(vMetric);
vMetric = (vLen > 1e-4) ? (vMetric / vLen) : float3(0.0, 1.0, 0.0);

float facing = saturate(abs(dot(nMetric, vMetric)));
float along = saturate(LocalPosition.z * 0.01 + 0.5); // 0 = rear dome, 1 = leading nose dome

// Subtle procedural plasma shimmer on outer jacket.
float theta = atan2(pMetric.y, pMetric.x);
float shimmer = 0.90 + 0.10 * sin(along * 26.0 + sin(theta * 3.0) * 1.4) * cos(theta * 4.0 - along * 14.0);

// Distinct aerodynamic nose-to-tail thermal drop: compressed white-gold nose -> saturated molten crimson rear!
float noseHeat = smoothstep(0.24, 0.92, along);
float midHeat = smoothstep(0.06, 0.62, along);
float axialBody = lerp(0.80, 1.0, smoothstep(0.0, 0.30, along));

// Solid cohesive pill alpha with crisp anti-aliased outer edge (occludes bright daylight sky cleanly).
float edgeFeather = smoothstep(0.03, 0.25, facing);
float bodyAlpha = lerp(0.92, 0.995, pow(facing, 0.6)) * edgeFeather;
float alpha = saturate(bodyAlpha * lerp(0.88, 1.0, axialBody)) * Opacity;

// Directional ACES-safe 3-stop thermal blackbody palette:
// Rear stays saturated molten crimson-orange (never clips to white!), while leading nose blazes white-gold.
float corePower = lerp(6.8, 2.55, noseHeat);
float hotCore = pow(facing, corePower) * lerp(0.14, 1.0, noseHeat);
float midGoldMask = pow(facing, 1.55) * lerp(0.28, 1.0, midHeat);

float3 deepMolten = Tint.rgb * float3(1.0, 0.24, 0.025) * shimmer;
float3 midGold = lerp(Tint.rgb, float3(1.0, 0.60, 0.09), 0.56) * shimmer;
float3 hotWhite = float3(1.0, 0.96, 0.78);

float3 jacketCol = lerp(deepMolten, midGold, saturate(midGoldMask));
float3 baseCol = lerp(jacketCol, hotWhite, saturate(hotCore * 1.02));

// Strong nose-to-tail HDR contrast so ACES preserves fiery rear/outer shell while leading nose peaks cleanly!
float radGain = Emission * lerp(0.32, 1.52, saturate(hotCore)) * lerp(0.58, 1.22, noseHeat);
float3 emissive = baseCol * radGain / max(Exposure, 0.001);
return float4(emissive, alpha);
