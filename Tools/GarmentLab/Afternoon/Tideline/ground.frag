#version 330
uniform vec3 camera, horizontal, vertical, center;
uniform vec2 extent;
uniform mat4 lightvp;
uniform sampler2DShadow shadow;
uniform vec3 toeA,toeB;
in vec2 screenUV;
out vec4 final;
float trace(vec2 uv,float z,float r){
 float s=0.;
 for(int i=0;i<32;i++){
    float f=float(i),a=2.39996*f;
    vec2 q=uv+r*sqrt((f+.5)/32.)*vec2(cos(a),sin(a));
    s+=texture(shadow,vec3(q,z-.0009));
 }
 return s/32.;
}
float shoe(vec3 p,vec3 a){
 vec2 d=(p-a).xy/vec2(10.,18.);
 return exp(-dot(d,d))*exp(-max(a.z,0.)*.37);
}
void main(){
 vec2 q=screenUV;
 vec3 c=mix(vec3(.19,.28,.36),vec3(.42,.55,.65),smoothstep(.0,1.,.5-.5*q.y));
 c+=vec3(.041,.061,.065)*exp(-dot(q*vec2(1.25,1.75),q*vec2(1.25,1.75)));
 vec3 p=center+horizontal*q.x*extent.x+vertical*q.y*extent.y;
 p-=camera*((p.z+1.4)/camera.z);
 if(abs(p.y)<195.){
  vec3 l=(lightvp*vec4(p,1.)).xyz*.5+.5;
  float occl=1.-trace(l.xy,l.z,.012);
  float contact=shoe(p,toeA)+shoe(p,toeB);
  c*=1.-min(.82,(occl*.29+.50*contact)*(1.-smoothstep(40.,190.,abs(p.y))));
 }
 c-=.046*q.x*q.x;
 final=vec4(c,1.);
}
