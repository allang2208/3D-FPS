uniform float frame;
uniform vec3 pin,tip,eye,boat;
float g2(float t){return exp(-t*t);}
float pulse(float t,float w){return g2((frame-t)/w);}
vec3 accent(vec3 col,vec3 N,float rim){
 vec3 sky=vec3(.24,.80,1.),ice=vec3(.73,.96,1.),sunlight=vec3(1.,.55,.12);
 float edge=abs(frame-arrival(bindP,isHead()?1.:0.));
 float fold=smoothstep(0.,.8,abs(N.z))*1.3;
 float ray=g2(length(position-tip)*.065)*(smoothstep(47.,61.,frame)*(1.-smoothstep(122.,140.,frame)));
 float water=.65+.35*sin(position.x*.77+frame*.18+sin(position.z*.45));
 float glint=g2(length(position-pin)*.165);
 float spark=g2(length(position-boat)*.24)*pulse(38.,12.);
 float plane=sin(.46*position.z+frame*.26+sin(.31*position.y))+sin(.64*position.y-.22*frame+sin(.31*position.x));
 col+=sky*(.19+rim)*(.24*ray+spark);
 col+=sunlight*glint*(1.67*pulse(49.,5.5)+.47*pulse(65.,13.)+.55*pulse(149.,7.));
 if(material!=3){
   float k=(material==16?.42:.86)*(.5+.5*smoothstep(38.,94.,bindP.z));
   col+=k*(sky*g2(edge/5.)*(.17+.27*water+.22*fold)+ice*g2(edge/1.18)*(.67+.31*water));
   col+=k*sky*pow(max(.0,1.-abs(plane*.79)),6.)*.37*g2(edge/8.);
 }
 if(material==13){
   col+=vec3(.15,.29,.52)*rim+vec3(.24,.51,.64)*g2((frame-97.-.3*(120.-bindP.z))/8.)*water*(.08+rim);
 }
 if(material==16){
   vec3 b=bindP;
   float glisten=g2((abs(b.x)-3.16)/1.19)*g2((b.z-156.46)/.52)*smoothstep(8.7,10.,b.y);
   col+=vec3(.04,.53,.93)*glisten*(.11+.64*pulse(119.,3.2));
   col+=sky*.33*rim*pulse(119.,7.);
 }
 return col;
}
