"""Program the stone surface from bind positions and bake the physically based material atlas."""
import os,numpy as np,moderngl as gl
from pathlib import Path
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
p=Path(os.environ['DN_WORK']);out=p/'Maps'
d=np.load(p/'Author/Carving.npz');s=np.load(p/'Author/Contact.npz')
ctx=gl.create_standalone_context(require=330);size=(4096,4096)
idx=d['q'][:,[0,1,2,2,3,0]].ravel()
st=d['uv'][:,[0,1,2,2,3,0]].reshape(-1,2)
data=np.c_[st,d['v'][idx],s['n'][idx],s['ao'][idx],d['material'][idx]].astype('f')
prog=ctx.program(vertex_shader="""#version 330
in vec2 st;in vec3 co;in vec3 nor;in float oc;in float style;
out vec3 P;out vec3 N;out float A;out float K;
void main(){gl_Position=vec4(st*2.-1.,0.,1.);P=co;N=nor;A=oc;K=style;}""",fragment_shader="""#version 330
in vec3 P;in vec3 N;in float A;in float K;
layout(location=0)out vec4 paint;
layout(location=1)out vec4 data;
layout(location=2)out vec4 geom;
layout(location=3)out vec4 patina;
float hash(vec3 p){
p=fract(p*vec3(.1031,.11369,.13787));p+=dot(p,p.yzx+19.19);return fract((p.x+p.y)*p.z);}
float ns(vec3 v){
vec3 i=floor(v),f=fract(v);f=f*f*(3.-2.*f);
return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1.,1.,1.)),f.x),f.y),f.z);}
float fb(vec3 p){return ns(p)*.50+.28*ns(p*2.06+86.)+.15*ns(p*4.08+43.)+.07*ns(p*8.1);}
float sat(float x){return clamp(x,0.,1.);}
void main(){
vec3 p=P+37.;
float var=fb(p*.024),dust=fb(p*.136+var*1.35),chips=fb(p*.43),grain=ns(p*1.6),sand=hash(vec3(gl_FragCoord.xy,15.));
float streak=fb(p*vec3(.152,.152,.009)+.67*dust);
float mica=smoothstep(.68,.91,.34*grain+.38*chips+.28*sand);
float vein=1.-smoothstep(.001,.056,abs(fb(p*vec3(.018,.018,.076)+dust*.25)-.49));
float pits=smoothstep(.62,.82,.4*chips+.32*grain+.28*dust);
float low=1.-smoothstep(0.,65.,P.z);float high=smoothstep(300.,330.,P.z);
float recess=1.-A;
float alg=smoothstep(.508,.753,.43*var+.21*dust+.24*streak+.12*chips+.24*recess+.085*low+.046*high);
float wet=sat(.22*streak+.24*low+.45*high+.32*alg+.35*recess+.52*smoothstep(.57,.76,streak));
float t=atan(P.x,-P.y);
wet=max(wet,.82*smoothstep(275.,319.,P.z)*(1.-smoothstep(.05,.132,min(abs(t-.20944),min(abs(t+.62832),abs(t-1.06465))))));
float val=.528+.31*(var-.5)+.321*(dust-.5)+.261*(chips-.5)+.213*(grain-.5)+ .112*(sand-.5)-.164*pits+.124*mica+.068*vein;
vec3 col=vec3(1.025,.982,.888)*val;
col+=vec3(.045,.034,.018)*step(.5,K)+vec3(.102,.086,.054)*step(1.5,K);
col*=1.-.28*recess-.18*wet;
col=mix(col,vec3(.217,.239,.102)*(.42+grain+.16*chips),.83*alg);
float rm=.704+.14*(dust-.5)-.30*wet+.112*pits;
float h=.38*chips+.19*dust+.20*grain+.112*sand+.10*vein-.24*pits+.07*mica;
float metal=0.;
if(K>2.5){
 float green=smoothstep(.472,.682,.53*dust+.18*grain+.29*var+recess*.34);
 col=mix(vec3(.78,.56,.262)*(.68+.54*chips+.14*grain),vec3(.138,.266,.193),green*.90);
 rm=.302+.18*dust+.17*green;metal=.87-.57*green;h=.48+(h-.5)*.32;alg=green;
}
vec2 grad=vec2(dFdx(h),dFdy(h));vec3 n=normalize(vec3(-grad*1.9,1.));
paint=vec4(col,1.);data=vec4(A*(1.-.21*pits),rm,metal,1.);
geom=vec4(n*.5+.5,h);patina=vec4(wet,alg,pits,1.);
}""")
buf=ctx.buffer(data.tobytes());vao=ctx.vertex_array(prog,[(buf,'2f 3f 3f 1f 1f','st','co','nor','oc','style')]) if 'nor' in prog else ctx.vertex_array(prog,[(buf,'2f 3f 12x 1f 1f','st','co','oc','style')])
def layer():return [ctx.texture(size,4,dtype=d) for d in ('f1','f1','f2','f1')]
sets=[layer(),layer()];frames=[ctx.framebuffer(x) for x in sets]
frames[0].use();frames[0].clear();vao.render()
pr=ctx.program(vertex_shader="""#version 330
void main(){gl_Position=vec4(vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.,0.,1.);}""",fragment_shader="""#version 330
uniform sampler2D b,r,n,f;
layout(location=0)out vec4 B;layout(location=1)out vec4 R;layout(location=2)out vec4 N;layout(location=3)out vec4 F;
void main(){ivec2 q=ivec2(gl_FragCoord.xy);
if(texelFetch(b,q,0).a<.5){
for(int j=0;j<8;++j){ivec2 k=q+ivec2[8](ivec2(1,0),ivec2(0,1),ivec2(-1,0),ivec2(0,-1),ivec2(-1,-1),ivec2(-1,1),ivec2(1,-1),ivec2(1,1))[j];
if(texelFetch(b,k,0).a>.5){q=k;break;}}}
B=texelFetch(b,q,0);R=texelFetch(r,q,0);N=texelFetch(n,q,0);F=texelFetch(f,q,0);}""")
for i,key in enumerate('brnf'):pr[key].value=i
draw=ctx.vertex_array(pr,[])
for i in range(8):
    for j,t in enumerate(sets[i%2]):t.use(j)
    frames[1-i%2].use();draw.render(gl.TRIANGLES,vertices=3)
def read(i,dt='f1'):
    return np.frombuffer(frames[0].read(components=4,attachment=i,dtype=dt),np.uint8 if dt=='f1' else np.float32).reshape(4096,4096,4)[::-1]
norm=read(2,'f4');orm=read(1);ng=np.rint(norm[:,:,:3]*255.).astype('uint8');dx=ng.copy();dx[:,:,1]=255-dx[:,:,1]
maps=dict(BaseColor=read(0)[:,:,:3],ORM=orm[:,:,:3],NormalGL=ng,NormalDX=dx,AO=orm[:,:,0],Roughness=orm[:,:,1],Metallic=orm[:,:,2],
 Height16=np.rint(np.clip(norm[:,:,3],0,1)*65535).astype('uint16'),Weather=read(3)[:,:,:3])
def save(key):
    Image.fromarray(np.ascontiguousarray(maps[key])).save(out/(key+'.png'),compress_level=2)
with ThreadPoolExecutor(5) as pool:list(pool.map(save,maps))
print('4K limestone',list(maps))
