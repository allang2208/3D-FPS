// Smooth the slope along the sleeve without erasing the authored tangent
// normal, or the circumferential shape of the returned lining.
float3 dx0=ddx(LocalPos), dy0=ddy(LocalPos);
float3 a=cross(dx0,dy0);
float3 b=cross(dx0+ddx(Shift),dy0+ddy(Shift));
float aa=dot(a,a), bb=dot(b,b);
float3 delta=b*rsqrt(max(bb,1e-12))-a*rsqrt(max(aa,1e-12));
float3 axial=SmoothSlope*rsqrt(max(dot(SmoothSlope,SmoothSlope),0.0001));
float3 filtered=delta+0.71*(SmoothSlope-axial*dot(delta,axial));
return filtered*(saturate(min(aa,bb)*1e10)*min(0.88,0.42*rsqrt(max(dot(filtered,filtered),1e-5))));
