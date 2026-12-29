// B16. The additive shell only supplies a soft amber falloff, no hard second rim.
float L = max(LengthCM,1.0);
float D = max(DiameterCM,0.1);
float cap = clamp(D * CapStretch / L,0.04,0.96);
float3 p = LocalPosition * 0.02;
float dz = p.z - clamp(p.z,cap - 1.0,1.0 - cap);
float3 n = float3(p.xy,dz * D / max(L * cap * cap,1e-5));
float3 v = ViewLocalRaw * float3(D,D,L);
float facing = saturate(abs(dot(n,v)) * rsqrt(max(dot(n,n)*dot(v,v),1e-8)));
float radial = facing * facing;
float3 tint = lerp(Tint.rgb,float3(1.0,0.70,0.22),0.48 * radial);
float energy = lerp(0.70,1.0,smoothstep(-1.0,1.0,p.z));
return float4(tint * Emission * energy / max(Exposure,0.001),radial*radial*Opacity);
