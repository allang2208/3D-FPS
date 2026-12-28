#version 330
uniform sampler2D rig;
uniform mat4 vp;
uniform mat4 lightvp;
uniform int carrier;
in vec3 restPos;
in vec3 restNorm;
in vec2 texcoord;
in vec4 ids1;
in vec4 ids2;
in vec4 weight1;
in vec4 weight2;
in float amount;
out vec3 normal;
out vec3 position;
out vec2 uv;
out vec3 caster;
mat3x4 joint(int i){
 return mat3x4(texelFetch(rig,ivec2(0,i),0),texelFetch(rig,ivec2(1,i),0),texelFetch(rig,ivec2(2,i),0));
}
void main(){
 mat3x4 bone=joint(int(ids1.x))*weight1.x;
 for(int k=1;k<4;k++){if(weight1[k]>.0)bone+=joint(int(ids1[k]))*weight1[k];}
 for(int k=0;k<4;k++){if(weight2[k]>.0)bone+=joint(int(ids2[k]))*weight2[k];}
 position=vec4(restPos,1.)*bone;
 normal=vec4(restNorm,0.)*bone;
 if(amount>.001){
   mat3x4 q=joint(carrier);
   position+=amount*(vec4(position,1.)*q);
   normal+=amount*(vec4(normal,0.)*q);
 }
 normal=normalize(normal);
 uv=texcoord;
 caster=(lightvp*vec4(position,1.)).xyz*.5+.5;
 gl_Position=vp*vec4(position,1.);
}
