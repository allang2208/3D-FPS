// Flow along the original near-bank cubic, in metres. Measured maximum centreline
// fit error below 0.04m for the two station ranges. Travel restarts inside the covered ends.
bool east=G.x>0.;
float signDir=(1.-G.y)>0.?1.:-1.;
float range=east?195.:193.;
float centre=east?365.:-343.;
float speed=signDir>0.?9.1:11.45;
float t=frac(abs(G.x)+T*speed*signDir/(2.*range));
float r=2.*t-1.;
float x=centre+r*range;
float a=east?-2.08763949:-.50046407,b=east?-.18285439:1.76325563;
float c=east?4.64329375:1.59586008,d=east?-.73197895:-1.22571315;
float e=east?-5.01615846:-3.63572257,f=east?-4.6630926:-18.55563832;
float y=((((((a*r+b)*r+c)*r+d)*r+e)*r+f)*r)+(east?39.1672858:74.140155);
float tangent=((((((6.*a*r+5.*b)*r+4.*c)*r+3.*d)*r+2.*e)*r+f))/range;
float2 dir=normalize(float2(1.,tangent));
float2 transverse=float2(-dir.y,dir.x);
float2 newpos=float2(x,y)+dir*(V.x*signDir)+transverse*((1.-V.y)*signDir-abs((1.-G.y)));
return float3(newpos*100.-P.xy,0.);
