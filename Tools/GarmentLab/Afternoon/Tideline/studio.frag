#version 330
uniform sampler2D colour;
uniform sampler2D bumps;
uniform sampler2D orm;
uniform sampler2DShadow shadow;
uniform vec3 camera,key;
uniform int material;
in vec3 normal;
in vec3 position;
in vec2 uv;
in vec3 caster;
out vec4 final;
float sq(float x){return x*x;}
vec3 display(vec3 v){
 v=max(v,vec3(0.));
 v=(v*(2.51*v+.03))/(v*(2.43*v+.59)+.14);
 return pow(clamp(v,0.,1.),vec3(.4545));
}
float visibility(vec3 p,float bias,float radius){
 float sum=0.;
 for(int i=0;i<16;++i){
  float a=float(i)*2.39996;
  vec2 uv=p.xy+sqrt((float(i)+.5)/16.)*radius*vec2(cos(a),sin(a));
  sum+=texture(shadow,vec3(uv,p.z-bias));
 }
 return sum/16.;
}
vec3 shape_normal(vec3 N){
 vec3 a=dFdx(position),b=dFdy(position);
 vec2 r=dFdx(uv),s=dFdy(uv);
 float det=(r.x*s.y-r.y*s.x);
 vec3 tx=(a*s.y-b*r.y)*sign(det);
 vec3 ty=(b*r.x-a*s.x)*sign(det);
 vec3 bump=texture(bumps,uv).rgb*2.-1.;
 if(abs(det)<1e-13 || dot(tx,tx)<1.e-14 || dot(ty,ty)<1.e-14)return N;
 return normalize(N*max(.17,bump.z)+.67*(normalize(tx)*bump.x+normalize(ty)*bump.y));
}
void main(){
 vec3 N=normalize(normal),V=normalize(camera);
 if(material==6){
  if(dot(N,V)<0.)discard;
  vec3 c=pow(texture(colour,uv).rgb,vec3(2.2));
  c*=1.14-.52*smoothstep(.73,1.,length(uv*2.-1.));
  final=vec4(display(c),1.);return;
 }
 if(material==7){
  vec3 c=mix(vec3(.12,.23,.43),vec3(.99,.956,.88),uv.y);
  final=vec4(display(c),1.);return;
 }
 if(material==8){
  vec3 R=reflect(-V,N);
  float edge=pow(1.-clamp(dot(N,V),.0,1.),2.8);
  float pane=exp(-pow(18.*abs(R.x+.55),3.)-pow(5.1*abs(R.z-.59),3.))*smoothstep(.22,.5,R.y);
  float glint=exp(-sq(23.*(R.x-.81))-sq(4.*(R.z-.31)));
  final=vec4(vec3(.79,.91,1.),clamp(.031+.41*edge+.77*pane+.37*glint,0.,.93));return;
 }
 if(dot(N,V)<0.)N=-N;
 vec3 dye=pow(texture(colour,uv).rgb,vec3(2.16));
 vec3 aux=texture(orm,uv).rgb;
 float r=clamp(aux.g,.25,.93);
 float steel=aux.b;
 float ao=aux.r*.75+.25;
 if(material==5){
    dye=vec3(.60,.315,.068);
    r=.28;steel=.88;ao=1.;
 }else N=shape_normal(N);
 vec3 L=key;
 vec3 H=normalize(L+V);
 float nl=clamp(dot(N,L),0.,1.);
 float view=max(.02,dot(N,V));
 float nh=max(0.,dot(N,H));
 float lobe=.7*pow(nh,mix(145.,5.,r*r))+.19*pow(nh,5.);
 float sun=visibility(caster,.00037+.00075*(1.-nl),.00105);
 vec3 D=vec3(1.,.88,.76)*nl*sun*1.67;
 D+=vec3(.32,.43,.62)*(.83+.52*N.z)+vec3(.19,.16,.14)*(.5-.48*N.z);
 vec3 rim=normalize(vec3(.64,-.73,.54));
 float kick=pow(clamp(dot(N,rim),.0,1.),2.);
 D+=vec3(.89,1.25,1.87)*kick;
 float grazing=pow(1.-view,3.);
 vec3 spec=mix(vec3(.028),dye,steel);
 vec3 refl=reflect(-V,N);
 float sky=.19+.36*smoothstep(-.04,.29,refl.z)+1.4*exp(-sq((refl.x+.32)*7.3));
 vec3 col=ao*(dye*D*(1.-steel*.82)+spec*(lobe*sun*nl*1.56+sky*steel+.052*(1.-steel)));
 col+=vec3(.42,.61,.83)*kick*(.052+.18*grazing);
 if(material==0 || material==2 || material==4)col+=vec3(.017,.022,.037)*grazing*(.4+nl);
 col*=.95+.13*smoothstep(0.,150.,position.z);
 final=vec4(display(col),1.);
}
