// B16. Preserve a bright axial core from the shooter's end as well as the nose.
// The cap fraction matches TracerCapsuleWPO_V15 even for very slender pulses.
float L = max(LengthCM, 1.0);
float D = max(DiameterCM, 0.1);
float cap = clamp(D * CapStretch / L, 0.04, 0.96);
float3 p = LocalPosition * 0.02;
float dz = p.z - clamp(p.z, cap - 1.0, 1.0 - cap);
float3 n = float3(p.xy, dz * D / max(L * cap * cap, 1e-5));
float3 v = ViewLocalRaw * float3(D,D,L);
float facing = saturate(abs(dot(n,v)) * rsqrt(max(dot(n,n)*dot(v,v),1e-8)));
float along = saturate(0.5 + 0.5 * p.z);
float heat = smoothstep(0.0, 1.0, along);
float core = smoothstep(0.62, 0.98, facing);
float3 jacket = lerp(Tint.rgb * float3(1.0,0.65,0.38), float3(1.0,0.63,0.115), facing*facing);
float3 light = lerp(jacket, float3(1.0,0.945,0.74),core);
float gain = lerp(0.46,1.42,core) * lerp(0.70,1.0,heat);
float alpha = smoothstep(0.025,0.27,facing) * Opacity;
return float4(light * gain * Emission / max(Exposure,0.001),alpha);
