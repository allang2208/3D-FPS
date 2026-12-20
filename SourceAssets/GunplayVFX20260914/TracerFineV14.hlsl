// V14. The same local cylinder is reused for the tight core and faint halo.
// Normal incidence defines the projected centreline even for a grazing view.
float u = saturate(LocalPosition.z * .01 + .5);
float r = saturate(length(LocalPosition.xy) * .02);
float facing = saturate(abs(dot(normalize(NormalWS), normalize(ViewVector))));
float cap = smoothstep(.47, .499, abs(LocalPosition.z) * .01);
float spine = facing * facing;
float along = smoothstep(.01, .82, u);
float tip = smoothstep(.58, .97, u);
// Narrow and fade the trailing end, with no constant-alpha cylinder rim.
float feather = lerp(spine * spine, facing, along);
float side = feather * along * lerp(.58, 1., tip);
float disc = exp2(-4.8 * r * r) * (1. - smoothstep(.66, 1., r));
// Preserve a small rear-facing glint when looking almost along the streak.
float axial = disc * lerp(.49, 1., u);
float mask = saturate(lerp(side, axial, cap));
float hot = saturate(lerp(spine * tip, disc * (.36 + .64 * u), cap));
float3 tint = Tint.rgb * lerp(float3(.86,.72,.62), float3(1.,1.,1.), along);
float3 radiance = lerp(tint, float3(1.,.82,.48), .52 * hot);
return float4(radiance * Emission * lerp(.72,1.,hot) / max(Exposure,.001), mask * Opacity);
