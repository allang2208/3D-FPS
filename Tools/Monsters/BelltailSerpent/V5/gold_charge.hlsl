// R = global charge, G = individual pulse, B = final catch, A = visibility.
// The capsule's head is +Z. No world time: a proxy can seek directly to a beat.
float shell=step(1.5,Field.x);
float axial=saturate(Field.x-2.*shell);
float facing=saturate(abs(dot(normalize(EyeVector.xyz),normalize(SurfaceNormal.xyz))));
float detail=smoothstep(.03,.83,facing);
float shine=saturate(Pulse.r*.36+Pulse.g*.43+Pulse.b*.4);
float tip=smoothstep(.14,.91,axial);
float3 gold=lerp(float3(1.28,.22,.013),float3(3.4,1.37,.065),tip);
float3 core=lerp(gold,float3(4.45,2.94,.71),saturate(.17+.56*tip+.25*shine));
float3 radiance=lerp(core,gold*.67,shell)*(.57+.79*shine+.16*detail);
float alpha=lerp(.78+.21*detail,.053+.22*detail*detail,shell);
alpha*=Pulse.a*smoothstep(16.,84.,EyeDistance)*(.65+.35*tip);
return float4(radiance,saturate(alpha));
