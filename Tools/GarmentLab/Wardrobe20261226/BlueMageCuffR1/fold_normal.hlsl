// Difference of deformed vs. skinned face normals. Keep the smooth authored
// normals and only add the change due to the continuous displacement field.
float3 dx0=ddx(LocalPos), dy0=ddy(LocalPos);
float3 a=cross(dx0,dy0);
float3 b=cross(dx0+ddx(Shift),dy0+ddy(Shift));
float aa=dot(a,a), bb=dot(b,b);
float3 change=b*rsqrt(max(bb,1e-12))-a*rsqrt(max(aa,1e-12));
float keep=saturate(min(aa,bb)*1e10);
return change * (keep * min(0.8,0.32*rsqrt(max(dot(change,change),1e-5))));
