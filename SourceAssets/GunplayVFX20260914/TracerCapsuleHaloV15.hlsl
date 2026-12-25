// V15.6 Outer Optical Corona Halo Shader (BLEND_ADDITIVE, MSM_UNLIT).
// Forward-biased pure exponential lens-bloom glow hugging the short glowing capsule with ZERO outer edge:
// strongest around the compressed supersonic nose and tapering softly over the molten crimson rear dome.
float L = max(LengthCM, 1.0);
float D = max(DiameterCM, 0.1);
float R = 0.5 * D;
float stretch = max(CapStretch, 0.5);
float capLen = min(R * stretch, 0.48 * L);
float halfCyl = max(0.0, 0.5 * L - capLen);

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

float3 vMetric = ViewLocalRaw * float3(D, D, L);
float vLen = length(vMetric);
vMetric = (vLen > 1e-4) ? (vMetric / vLen) : float3(0.0, 1.0, 0.0);

float facing = saturate(abs(dot(nMetric, vMetric)));
float along = saturate(LocalPosition.z * 0.01 + 0.5);

// Forward-biased aerodynamic corona matching nose-to-tail thermal gradient.
float noseGlow = lerp(0.50, 1.28, smoothstep(0.06, 0.90, along));

// Pure exponential optical falloff: zero donut/pill edge artifact!
float rimZero = smoothstep(0.04, 0.44, facing);
float expCorona = exp2(-4.5 * (1.0 - facing)) * pow(facing, 1.85) * rimZero;
float alpha = saturate(expCorona) * Opacity;

// Deep molten orange scatter at tail/edge transitioning to golden-amber near nose core.
float3 outerScatter = Tint.rgb * float3(1.0, 0.36, 0.07);
float3 innerGlow = lerp(Tint.rgb, float3(1.0, 0.78, 0.26), 0.46 * smoothstep(0.15, 0.85, along));
float3 haloTint = lerp(outerScatter, innerGlow, pow(facing, 2.6));

float3 emissive = haloTint * Emission * noseGlow / max(Exposure, 0.001);
return float4(emissive, alpha);
