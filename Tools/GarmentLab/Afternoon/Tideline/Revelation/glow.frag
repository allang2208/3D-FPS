#version 330
in vec2 coord;
uniform sampler2D film;
uniform sampler2D glowNear,glowFar;
out vec4 final;
void main(){
 vec3 v=texture(film,coord).rgb;
 v+=texture(glowNear,coord).rgb*.78+texture(glowFar,coord).rgb*1.65;
 v*=vec3(.98,1.,1.035);
 v*=1.-.29*dot(coord-.5,coord-.5);
 v=pow(max(v,vec3(.0)),vec3(1.09));
 v=min(v,vec3(.87))+.13*(1.-exp(-max(v-.87,vec3(0.))*7.7));
 final=vec4(v,1.);
}
