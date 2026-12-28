#version 330
uniform mat4 vp;
in vec3 p;
in vec4 rgba;
out vec4 color;
void main(){gl_Position=vp*vec4(p,1.);color=rgba;}
