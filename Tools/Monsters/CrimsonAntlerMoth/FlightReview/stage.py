"""Fixed-camera motion plate. The pose, geometry, normals and atlas are taken from disk."""
from motion import *
import math,time,cv2
sys.path.insert(0,str(work/'lib'))
import moderngl as gl
cv2.setNumThreads(2)
ctx=gl.create_standalone_context(require=330)
V=lambda *x:np.asarray(x,'f4')
unit=lambda a:a/np.linalg.norm(a)
def cam(eye,target):
    f=unit(target-eye)
    side=unit(np.cross(f,V(0,0,1)))
    u=np.cross(side,f)
    m=np.eye(4)
    m[:3,:3]=np.array([side,u,-f])
    m[:3,3]=-m[:3,:3]@eye
    return m
def proj(fov,aspect):
    b=1./math.tan(math.radians(fov)*.5)
    near,far=(12.,3400.) if 'Attack_Dive' in ue else (60.,1200.)
    return np.array([[b/aspect,0,0,0],[0,b,0,0],[0,0,-(far+near)/(far-near),-2*far*near/(far-near)],[0,0,-1,0]])
def light(direction,size=202):
    m=cam(unit(direction)*330,V(0,0,0))
    return np.diag([1/size,1/size,-1./320.,1.])@m+np.array([[0.]*4,[0.]*4,[0.,0.,0.,-330./320],[0.]*4])
def pack(m):return np.asarray(m,dtype='f4').swapaxes(-2,-1).copy().tobytes()
W,H=1600,960
aspect=W/H
shadow_size=1536
key=unit(V(.62,-.44,1.10))
sun=light(key)
top=light(V(.00001,.0001,-1.),165)
GLSL='#version 330\n'
skinVS='''
uniform mat4 pose[36];
in vec3 position;
in vec4 weights;
in vec4 bones;
mat4 skin(){
 ivec4 b=ivec4(bones);
 return pose[b.x]*weights.x+pose[b.y]*weights.y+pose[b.z]*weights.z+pose[b.w]*weights.w;
}
'''
vert=GLSL+skinVS+'''
uniform mat4 vp;
in vec3 normal;
in vec4 tangent;
in vec2 tex;
out vec3 N,T,B,P;
out vec2 uv;
void main(){
 mat4 m=skin();
 P=(m*vec4(position,1)).xyz;
 N=normalize(mat3(m)*normal);
 T=normalize(mat3(m)*tangent.xyz);
 B=cross(N,T)*tangent.w;
 uv=tex;
 gl_Position=vp*vec4(P,1);
}
'''
depth=ctx.program(vertex_shader=GLSL+skinVS+'''
uniform mat4 vp;
void main(){gl_Position=vp*skin()*vec4(position,1);}
''', fragment_shader=GLSL+'void main(){}')
common=GLSL+'''
uniform sampler2D lightmap;
uniform sampler2D bottom;
uniform vec3 key;
uniform mat4 sun;
uniform mat4 base;
uniform vec3 eye;
in vec3 P;
layout(location=0) out vec4 frag;
const float pi=3.14159265;
vec2 spiral(int i,float n){
  float a=float(i)*2.399963;
  return sqrt((float(i)+.5)/n)*vec2(cos(a),sin(a));
}
float shadow(vec3 p,float bias){
 vec3 q=(sun*vec4(p,1)).xyz*.5+.5;
 float t=q.z-bias/640.;
 float avg=0.,num=0.;
 for(int i=0;i<10;i++){
  float d=texture(lightmap,q.xy+spiral(i,10.)*.009).r;
  if(d<t){avg+=t-d;num+=1.;}
 }
 float radius=clamp(0.0017+avg/max(1.,num)*.26,.0017,.044);
 float value=0.;
 for(int j=0;j<24;j++){
  float z=texture(lightmap,q.xy+spiral(j,24.)*radius).r;
  value+=smoothstep(t-.0011,t+.0008,z);
 }
 return value/24.;
}
vec3 film(vec3 c){
 c=clamp(c,0.,12.);
 vec3 u=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
 return pow(clamp(u,0.,1.),vec3(1./2.2));
}
'''
model=ctx.program(vertex_shader=vert,fragment_shader=common+'''
in vec3 N,T,B;
in vec2 uv;
uniform sampler2D albedo;
uniform sampler2D normaltex;
uniform sampler2D mr;
void main(){
 vec3 V=normalize(eye-P);
 vec3 g=normalize(N);
 vec3 basec=pow(max(texture(albedo,uv).rgb,vec3(0.)),vec3(2.2));
 vec3 m=texture(mr,uv).rgb;
 vec3 t=texture(normaltex,uv).rgb*2.-1.;
 vec3 n=normalize(t.x*normalize(T)*.82+t.y*normalize(B)*.82+t.z*g);
 if(dot(n,V)<0. && dot(g,V)<0.) n=-n;
 float ss=shadow(P,.36+1.0*(1.-abs(dot(n,key))));
 float rough=clamp(m.g,.37,.94);
 float gloss=clamp(2./pow(rough,4.)-2.,5.,90.);
 float occlamp=.6+.4*clamp((P.z+58.2)/8.,0.,1.);
 vec3 sky=mix(vec3(.19,.155,.16),vec3(.51,.56,.66),n.z*.5+.5);
 vec3 col=sky*basec*occlamp;
 vec3 lights[4]=vec3[4](key,normalize(vec3(-.3,.9,.4)),normalize(vec3(-.8,-.36,.42)),normalize(vec3(1.,.55,.35)));
 vec3 power[4]=vec3[4](vec3(1.52,1.335,1.19)*(.12+.88*ss),vec3(.5,.7,1.)*.93,vec3(.95,.44,.31)*1.05,vec3(.47,.53,.65)*.58);
 for(int i=0;i<4;++i){
  vec3 l=lights[i];
  float nl=dot(n,l);
  vec3 halfv=normalize(V+l);
  float spec=pow(max(dot(n,halfv),0.),gloss)*(gloss+2.)/15.;
  float silk=pow(1.-max(0.,dot(n,V)),3.)*.16;
  col+=power[i]*(basec*max(0.,.18+nl)/1.18 + max(nl,0.)*(vec3(.058)*spec+silk*(.36+basec)));
 }
 float warm=smoothstep(.32,.56,basec.r-basec.b)*smoothstep(.08,.24,basec.g-basec.b)*smoothstep(.45,.72,basec.r);
 col+=vec3(1.,.44,.06)*1.8*warm;
 col*=.86+.14*m.r;
 frag=vec4(film(col),1.);
}
''')
floorprog=ctx.program(vertex_shader=GLSL+'''
uniform mat4 vp;
out vec3 P;
void main(){
 vec2 corner=vec2((gl_VertexID==0||gl_VertexID==1)?-1.:1., (gl_VertexID==1||gl_VertexID==3)?1.:-1.);
 P=vec3(corner*2300.,-58.3);
 gl_Position=vp*vec4(P,1);
}
''',fragment_shader=common+'''
uniform float worldShift;
uniform float arena;
float tick(vec2 v,float pitch,float w){
 vec2 r=abs(fract((v+0.5*pitch)/pitch)-0.5)*pitch;
 vec2 s=smoothstep(vec2(w),vec2(w)+fwidth(v),r);
 return 1.-min(s.x,s.y);
}
float hash(vec2 p){
 vec3 b=fract(vec3(p.xyx)*.1031);
 b+=dot(b,b.yzx+33.33);
 return fract((b.x+b.y)*b.z);
}
void main(){
 float r=length(P.xy);
 float zone=exp(-dot(P.xy,P.xy)/48000.);
 zone+=arena*.27*exp(-dot(P.xy,P.xy)/1800000.);
 vec3 color=mix(vec3(.005,.009,.016),vec3(.070,.095,.123),zone);
 vec2 q=P.xy+vec2(worldShift,0.);
 vec2 u=abs(fract((q+25.)/50.)-.5)*50.;
 float dash=float(min(u.x,u.y)<.24 && max(u.x,u.y)<1.56);
 float grid=.155*tick(q,50.,.053)+.47*dash;
 color*=1.+grid*zone;
 color*=.975+.048*hash(floor(q*.74));
 float ss=r<230.?shadow(P,.06):1.;
 vec3 proj=(base*vec4(P,1)).xyz*.5+.5;
 float ink=0.;
 if(r<180.){
   for(int i=0;i<32;i++){
     vec2 dt=spiral(i,32.)*.045;
     float z=texture(bottom,proj.xy+dt).r;
     float dist=max(0.,(z-proj.z)*640.);
     ink+=exp(-dist*.046)*.72+exp(-dist*.21)*.28;
   }
   ink=ink/32.;
   float local=max((texture(bottom,proj.xy).x-proj.z)*640.,0.);
   ink=.7*ink+.3*exp(-.26*local);
 }
 color*=mix(vec3(.35,.43,.57),vec3(1.),ss);
 color*=max(.18,1.-.91*ink);
 vec3 result=film(color);
 frag=vec4(result+vec3((hash(gl_FragCoord.xy)-.5)/215.),1.);
}
''')

def target():
    d=ctx.depth_texture((shadow_size,shadow_size))
    d.compare_func=''
    d.repeat_x=False;d.repeat_y=False
    d.filter=(gl.LINEAR,gl.LINEAR)
    return ctx.framebuffer(depth_attachment=d),d
shadow,tex1=target()
low,tex2=target()
frame=ctx.simple_framebuffer((W,H),components=3,samples=2)
final=ctx.simple_framebuffer((W,H),components=3)
ctx.enable(gl.DEPTH_TEST)
ids=geom['inds']
basevert=np.column_stack((geom['xyz'],geom['j'][:,:4],geom['w'][:,:4])).astype('f4')
dbuf=ctx.buffer(basevert)
dind=ctx.buffer(geom['inds'][geom['faces']].astype('u4'))
dvao=ctx.vertex_array(depth,[(dbuf,'3f 4f 4f','position','bones','weights')],dind)
buf=ctx.buffer(np.column_stack((basevert[ids],geom['norm'],geom['tangent'],geom['uv'])).astype('f4'))
ind=ctx.buffer(geom['faces'].astype('u4'))
vao=ctx.vertex_array(model,[(buf,'3f 4f 4f 3f 4f 2f','position','bones','weights','normal','tangent','tex')],ind)
ground=ctx.vertex_array(floorprog,[])
def create_tex(kind):
    img=cv2.imread(str(src/'Textures'/('T_Moth_'+kind+'.png')))
    if img.shape[1]>2048:img=cv2.resize(img,(2048,2048),interpolation=cv2.INTER_AREA)
    obj=ctx.texture((img.shape[1],img.shape[0]),3,img[::-1,:,::-1].copy().tobytes(),alignment=1)
    obj.build_mipmaps()
    obj.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
    obj.anisotropy=4.
    return obj
maps=[create_tex(n) for n in ('BaseColor','Normal_GL','MR')]
for k in (model,floorprog):
    for name,val in [('key',key)]:
        if name in k:k[name].value=tuple(val)
    for name,m in [('sun',sun),('base',top)]:
        if name in k:k[name].write(pack(m))
    for i,n in enumerate(['albedo','normaltex','mr','lightmap','bottom']):
        if n in k:k[n].value=i

def camera(yaw=-28.,elev=21.,dist=382.,fov=30.,center=(-11,-4,5)):
    global vp,eye
    angle=math.radians(yaw);alt=math.radians(elev)
    vec=V(math.cos(angle)*math.cos(alt),math.sin(angle)*math.cos(alt),math.sin(alt))
    eye=V(*center)+vec*dist
    vp=proj(fov,aspect)@cam(eye,V(*center))
    for prog in (model,floorprog):
        if 'eye' in prog:prog['eye'].value=tuple(eye)
        prog['vp'].write(pack(vp))
camera()
def render(m,overlay=None):
    depth['pose'].write(pack(m))
    for target,pr in [(shadow,sun),(low,top)]:
        target.use()
        ctx.viewport=(0,0,shadow_size,shadow_size)
        target.clear(depth=1.)
        depth['vp'].write(pack(pr))
        dvao.render()
    frame.use()
    ctx.viewport=(0,0,W,H)
    frame.clear(.046,.077,.119,depth=1.)
    for j,tex in enumerate(maps+[tex1,tex2]):tex.use(j)
    model['pose'].write(pack(m))
    vao.render()
    ground.render(gl.TRIANGLE_STRIP,vertices=4)
    if overlay is not None:overlay()
    ctx.copy_framebuffer(final,frame)
    im=np.frombuffer(final.read(components=3,alignment=1),np.uint8).reshape(H,W,3)
    return im[::-1,:,::-1].copy()
def plate():
    for i,(k,f) in enumerate([('Idle',0),('Knockdown',20),('Knockdown',32),('DownedLoop',12),('KnockdownRecover',26),('Death',20),('Death',36),('Death',116)]):
        a=render(ue[k][f])
        cv2.imwrite(str(work/f'key{i}.jpg'),a,[cv2.IMWRITE_JPEG_QUALITY,96])
    print('poses',ctx.info['GL_RENDERER'],flush=True)
if __name__=='__main__':plate()
