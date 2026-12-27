from sampled import *
import math,time,cv2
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
    near,far=60.,1200.
    return np.array([[b/aspect,0,0,0],[0,b,0,0],[0,0,-(far+near)/(far-near),-2*far*near/(far-near)],[0,0,-1,0]])
def light(direction,size=202):
    m=cam(unit(direction)*330,V(0,0,0))
    return np.diag([1/size,1/size,-1./320.,1.])@m+np.array([[0.]*4,[0.]*4,[0.,0.,0.,-330./320],[0.]*4])
def pack(m):return np.asarray(m,dtype='f4').swapaxes(-2,-1).copy().tobytes()
W,H=1536,1056
aspect=W/H
shadow_size=1536
key=unit(V(.68,.75,1.34))
sun=light(key,285)
top=light(V(.00001,.0001,-1.),270)
GLSL='#version 430\n'
skinVS='''
layout(std430,binding=1) readonly buffer Skin {mat4 pose[];};
in vec3 position;
in vec4 weights;
in vec4 bones;
in vec4 weights2;
in vec4 bones2;
mat4 skin(){
 ivec4 b=ivec4(bones);ivec4 d=ivec4(bones2);
 return pose[b.x]*weights.x+pose[b.y]*weights.y+pose[b.z]*weights.z+pose[b.w]*weights.w+pose[d.x]*weights2.x+pose[d.y]*weights2.y+pose[d.z]*weights2.z+pose[d.w]*weights2.w;
}
'''
vert=GLSL+skinVS+'''
uniform mat4 vp;
in vec3 normal;
in float slot;
in vec2 tex;
out vec3 N,P;
flat out int id;
out vec2 uv;
void main(){
 mat4 m=skin();
 P=(m*vec4(position,1)).xyz;
 N=normalize(mat3(m)*normal);
 id=int(slot+.5);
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
model=ctx.program(vertex_shader=vert, fragment_shader=common+'''
in vec3 N;
in vec2 uv;
flat in int id;
uniform sampler2DArray albedo;
uniform sampler2DArray mr;
uniform sampler2DArray normaltex;
void main(){
 vec3 V=normalize(eye-P),g=normalize(N);
 vec2 a=dFdx(uv),b=dFdy(uv);
 float signT=sign(a.x*b.y-a.y*b.x);
 vec3 S=normalize(dFdx(P)*b.y-dFdy(P)*a.y)*signT;
 vec3 B=normalize(dFdy(P)*a.x-dFdx(P)*b.x)*signT;
 vec3 coord=vec3(uv,float(id));
 vec3 tex=texture(albedo,coord).rgb;
 vec3 bc=pow(tex,vec3(2.2));
 vec3 o=texture(mr,coord).rgb;
 vec3 tn=texture(normaltex,coord).xyz*2.-1.;
 vec3 n=normalize(g*tn.z+.80*(S*tn.x+B*tn.y));
 if(dot(g,V)<0.)n=-n;
 float rough=clamp(o.g,.21,.91);
 float metal=o.b;
 float ambient=o.r;
 if(id==1||id==2){bc=id==1?vec3(.006,.005,.005):vec3(.031,.037,.042);metal=.83;rough=.55;ambient=1.;}
 if(id==7||id==8){bc=vec3(.06,.53,.44);metal=.47;rough=.29;ambient=1.;}
 float nv=clamp(dot(n,V),0.,1.);
 vec3 reflection=reflect(-V,n);
 float occ=.72+.28*clamp(P.z/14.,0.,1.);
 float sheen=pow(1.-nv,4.);
 vec3 hemi=mix(vec3(.25,.19,.16),vec3(.65,.77,.92),n.z*.5+.5);
 vec3 f0=mix(vec3(.046),bc,metal);
 vec3 lightbox=vec3(.11,.16,.20)+vec3(.8,.92,1.)*smoothstep(.26,.98,reflection.z);
 lightbox+=vec3(.4,.55,.81)*pow(max(0.,1.-abs(reflection.z-.22)),7.);
 vec3 col=bc*hemi*(1.-metal*.87)+mix(f0,vec3(1.-rough),sheen)*lightbox*(1.-rough*.67);
 float ss=shadow(P,.40+1.1*(1.-abs(dot(n,key))));
 vec3 lights[4]=vec3[4](key,normalize(vec3(-.98,.47,.37)),normalize(vec3(-.64,-.81,.46)),normalize(vec3(.2,-.75,.83)));
 vec3 power[4]=vec3[4](vec3(2.7,2.27,1.77)*(.14+.86*ss),vec3(.6,.88,1.15),vec3(1.1,1.68,2.4),vec3(1.,.68,.47));
 for(int i=0;i<4;i++){
   vec3 L=lights[i],H=normalize(L+V);
   float nl=max(dot(n,L),0.),nh=max(dot(n,H),0.);
   float e=mix(114.,5.,rough);
   float gloss=(e+2.)*.115*pow(nh,e);
   vec3 F=f0+(1.-f0)*pow(1.-max(dot(H,V),0.),5.);
   col+=power[i]*(bc*(1.-.85*metal)*max(.0,(nl+.13)/1.13)+nl*F*gloss);
 }
 col*=mix(.4,1.,ambient)*occ;
 if(id==7||id==8)col+=vec3(.15,2.44,1.65);
 frag=vec4(film(col),1.);
}
''')
floorprog=ctx.program(vertex_shader=GLSL+'''
uniform mat4 vp;
out vec3 P;
void main(){
 vec2 corner=vec2((gl_VertexID==0||gl_VertexID==1)?-1.:1., (gl_VertexID==1||gl_VertexID==3)?1.:-1.);
 P=vec3(corner*2300.,0.);
 gl_Position=vp*vec4(P,1);
}
''',fragment_shader=common+'''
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
 float zone=exp(-dot(P.xy,P.xy)/97000.);
 vec3 color=mix(vec3(.005,.009,.016),vec3(.135,.176,.222),zone);
 vec2 q=P.xy;
 vec2 u=abs(fract((q+25.)/50.)-.5)*50.;
 float dash=float(min(u.x,u.y)<.24 && max(u.x,u.y)<1.56);
 float grid=.155*tick(q,50.,.053)+.47*dash;
 color*=1.+grid*zone;
 color*=.975+.048*hash(floor(q*.74));
 float ss=r<280.?shadow(P,.06):1.;
 vec3 proj=(base*vec4(P,1)).xyz*.5+.5;
 float ink=0.;
 if(r<257.){
   for(int i=0;i<32;i++){
     vec2 dt=spiral(i,32.)*.026;
     float z=texture(bottom,proj.xy+dt).r;
     float dist=max(0.,(z-proj.z)*640.);
     ink+=exp(-dist*.046)*.72+exp(-dist*.21)*.28;
   }
   ink=ink/32.;
   float local=max((texture(bottom,proj.xy).x-proj.z)*640.,0.);
   ink=.7*ink+.3*exp(-.26*local);
 }
 color*=mix(vec3(.4,.45,.55),vec3(1.),ss);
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

asset=loadmesh(0)
verts,bid,weights8=meshdata(asset)
# Material 13 is the Chaos simulation proxy, never a visible layer.
mask=np.asarray(asset['triangle_materials'])!=13
sids=np.asarray(asset['triangle_materials'],dtype='i4')[mask]
ids=np.asarray(asset['triangles'],dtype='i4')[mask].ravel()
uv=np.asarray(asset['uv'],dtype='f4')[mask].reshape(-1,2)
nor=np.asarray(asset['normals'],dtype='f4')[mask].reshape(-1,3)
# Rigid weapon vertices are the exact same rest geometry as the static prop.
start,count=asset['regions'][-1][1:]
bid[start:,0]=len(bind)
basevert=np.column_stack((verts,bid[:,:4],weights8[:,:4],bid[:,4:],weights8[:,4:])).astype('f4')
dbuf=ctx.buffer(basevert)
dind=ctx.buffer(ids.astype('u4'))
dvao=ctx.vertex_array(depth,[(dbuf,'3f 4f 4f 4f 4f','position','bones','weights','bones2','weights2')],dind)
buf=ctx.buffer(np.column_stack((basevert[ids],nor,uv,np.repeat(sids,3))).astype('f4'))
vao=ctx.vertex_array(model,[(buf,'3f 4f 4f 4f 4f 3f 2f 1f','position','bones','weights','bones2','weights2','normal','tex','slot')])
ground=ctx.vertex_array(floorprog,[])
xbuf=ctx.buffer(reserve=64*(len(bind)+1));xbuf.bind_to_storage_buffer(1)
def atlas(channel):
    size=1024
    array=ctx.texture_array((size,size,15),3,alignment=1)
    for i,key in enumerate(asset['keys']):
        if key=='Halberd':p=source/'Halberd'
        elif channel=='NormalGL' and key in ('Plate','HelmPlate','Mail','HelmMail'):p=source.parent/'Stage2R9/Maps'
        elif key.startswith('Helm'):p=source.parent/'Stage2R8/Maps'
        else:p=source.parent/'Stage2R7/Maps'
        f=p/(key+'_'+channel+'.png')
        if f.exists():
            a=cv2.imread(str(f))
            a=cv2.resize(a,(size,size),interpolation=cv2.INTER_AREA)[:,:,::-1].copy()
            if channel=='NormalGL':a[:,:,1]=255-a[:,:,1]
        else:
            if key not in ('Iron','Glass','Core','Interior','Proxy'):raise FileNotFoundError(f)
            a=np.full((size,size,3),(128,128,255) if channel=='NormalGL' else (255,152,0),np.uint8)
        array.write(a.tobytes(),viewport=(0,0,i,size,size,1),alignment=1)
    array.build_mipmaps()
    array.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
    array.anisotropy=4.
    return array
maps=[atlas(ch) for ch in ('BaseColor','NormalGL','ORM')]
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
camera(25.,32.,564.,29.,(6,6,67))
def render(m):
    xbuf.write(pack(m))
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

    vao.render()
    ground.render(gl.TRIANGLE_STRIP,vertices=4)
    ctx.copy_framebuffer(final,frame)
    im=np.frombuffer(final.read(components=3,alignment=1),np.uint8).reshape(H,W,3)
    return im[::-1,:,::-1].copy()

poses=live()
invweapon=np.linalg.inv(weaponRest)
def pose(key,i):
    W=poses[key][i]
    wp=halberd(W)
    release={'Death':20,'DeathDown':97}.get(key,999)
    if i>=release:wp=np.load(work/(key+'_weapon.npy'))[i]
    return np.concatenate([W@ibind,(wp@invweapon)[None]])
if __name__=='__main__':
    for i,(az,el,dst,zoom,center) in enumerate([(17,28,598,29,(30,15,83)),(7,55,620,31,(15,28,76)),(44,41,627,30,(28,14,65)),(-10,70,548,30,(4,20,47))]):
        camera(az,el,dst,zoom,center)
        items=[render(pose('Death',f)) for f in (0,20,51,142)]
        if i==0:
            cv2.imwrite(str(work/'hero.jpg'),items[0],[cv2.IMWRITE_JPEG_QUALITY,96])
            rows=[]
        rows.append(np.hstack([cv2.resize(im,(384,264),interpolation=cv2.INTER_AREA) for im in items]))
    cv2.imwrite(str(work/'study.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,95])
