// Rest-space front. This function is also compiled as a UE material expression.
float arrival(vec3 p,float part){
 float side=length(vec2(p.x+4.,(p.y-16.)*.84));
 float wave=1.8*sin(.31*p.x+.13*p.z)+.95*sin(.51*p.z-.24*p.y);
 if(part==1.){
   // The horn silhouette comes through first. Push the hair line behind the ear.
   float eye=exp(-.075*abs(p.z-156.)-.073*abs(p.x));
   float curtain=111.65+1.2*sin(.33*p.x+.21*p.z)+.56*(156.-p.z)+2.95*eye-.085*p.y;
   // Keep the tips attached to the crown as they break the surface.
   return mix(curtain,104.45+.155*(p.z-165.),smoothstep(161.,165.,p.z));
 }
 float hem=max(0.,130.-p.z);
 float fall=56.+.565*min(68.,hem)+.35*max(0.,hem-68.);
 float nearPin=exp(-.0025*(side*side+hem*hem));
 float t=fall+.49*side+.45*max(p.z-130.,0.)+wave-4.*nearPin;
 float under=98.+(61.-p.z)*.42+2.*sin(.137*p.x+.10*p.z)+.072*side+.33*wave;
 // Lift the bottom edge first so the lining and loose threads go with it.
 float hemEdge=94.7+.137*(p.z-39.)+.22*sin(p.x*.16);
 under=mix(under,hemEdge,smoothstep(30.,37.,p.z)*(1.-smoothstep(58.,72.,p.z)));
 return mix(under,t,smoothstep(59.,93.,p.z));
}
