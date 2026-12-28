// Additional vertex deformation in the shared component coordinate system.
vec3 fold(vec3 p,int m,float frame) {
 float grow=smoothstep(49.,76.,frame);
 if(m==3) {
   float w=smoothstep(95.,114.,p.z)*(1.-smoothstep(131.,145.,p.z));
   return vec3(.18*sign(p.x),p.y>0.?3.45:-1.3,.35)*w*grow;
 }
 if(m==13){
   float t=arrival(p,0.)-frame;
   return normalize(vec3(p.xy,1.))*(.96*smoothstep(-7.,2.,t));
 }
 if(m==16){
   float fall=smoothstep(110.,121.,frame)*(1.-smoothstep(121.,144.,frame));
   float w=(1.-smoothstep(143.,159.,p.z))*(1.-smoothstep(-5.,5.,p.y));
   return vec3(-1.8,-1.4,2.3)*w*fall;
 }
 return vec3(0.);
}
