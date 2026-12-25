// M_ImpactSparkV2 (V15.6): Hue-preserving incandescent teardrop velocity-aligned impact spark.
// UV.y = 0 (trailing tail) .. 1 (leading blazing head along +Y Velocity), UV.x = 0..1 across width.
// Preserves exact caller hue across ALL shared pools:
//   - Hard-surface Metal/Stone bullet sparks (blazing white-gold -> molten orange-red)
//   - A762 Amethyst crystalline sparks (vivid royal violet & champagne gold — zero blue channel loss!)
//   - Guard Parry & Shield Rim sparks (blazing platinum-gold & cold-steel white-amber)
//   - Torch embers & Grinding showers (warm deep amber)
float2 uv = UV;
float headCenter = 0.72;
float dy = (uv.y - headCenter) / ((uv.y > headCenter) ? (1.0 - headCenter) : headCenter);
float widthProfile = lerp(0.28, 1.0, smoothstep(0.0, headCenter, uv.y));
float dx = ((uv.x - 0.5) * 2.0) / max(widthProfile, 0.16);
float d2 = dx * dx + dy * dy;

// Blistering incandescent inner core + rich hue-faithful outer glow sheath
float core = exp2(-5.0 * d2) * smoothstep(1.0, 0.08, d2);
float halo = pow(saturate(1.0 - d2), 1.90) * 0.70;
float mask = saturate(core + halo);

// Pure hue-preserving chromatic lift in outer aura (never corrupts violet/blue/steel callers!)
float3 outerChroma = pow(max(Color, float3(1e-4, 1e-4, 1e-4)), 1.15);
float3 hotCore = lerp(Color, float3(1.0, 0.98, 0.92), 0.74);
float3 rgb = lerp(outerChroma, hotCore, saturate(core * 1.15)) * lerp(6.0, 14.5, saturate(core));
return float4(rgb, mask * Alpha);
