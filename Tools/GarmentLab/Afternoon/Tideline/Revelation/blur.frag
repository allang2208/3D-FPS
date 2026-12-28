#version 330
in vec2 coord;
uniform sampler2D src;
uniform vec2 axis;
uniform bool threshold;
out vec4 final;
void main(){
 vec3 c=vec3(0.);
 float w=0.;
 for(int i=-12;i<=12;i++){
  vec3 v=texture(src,coord+axis*float(i)).rgb;
  if(threshold)v=max(vec3(0.),v-.77)*smoothstep(.84,1.1,max(v.r,max(v.g,v.b)));
  float a=exp(-.037*float(i*i));
  w+=a;c+=v*a;
 }
 final=vec4(c/w,1.);
}
