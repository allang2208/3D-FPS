from data import *
import playback as pv
import moderngl as gl
from PIL import Image,ImageFilter,ImageDraw,ImageFont
import cv2
w=job.parent/'DE50XReview_R51_20261217'
def color(path,blur=0):
    img=Image.open(path).convert('RGB')
    if blur:img=img.filter(ImageFilter.GaussianBlur(blur))
    if img.width>2200:img=img.resize((2048,2048),Image.Resampling.LANCZOS)
    a=np.asarray(img)[::-1].copy()
    tex=ctx.texture(img.size,3,a)
    tex.build_mipmaps()
    tex.filter=gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR
    tex.anisotropy=4
    return tex
ctx=gl.create_standalone_context(require=430)
ctx.enable(gl.DEPTH_TEST)

def texture(im,flip=True):
    im=im.convert('RGB')
    if im.width>2048:im=im.resize((2048,2048),Image.Resampling.LANCZOS)
    buf=np.asarray(im)
    tx=ctx.texture(im.size,3,(buf[::-1] if flip else buf).copy())
    tx.build_mipmaps();tx.filter=gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR;tx.anisotropy=4
    return tx
t=root/'SourceAssets/G18Integration20260929/Textures'
def gun(n):return Image.open(t/('T_G18_'+n+'.png')).convert('RGB')
s=root/'SourceAssets/BareSkinV9M4_20261017/Work'
skin=[color(s/a) for a in ('T_M4SkinV9_Colour.png','normal_gl16.png','T_M4SkinV9_Masks.png')]
r=gun('Roughness').getchannel(0);met=gun('Metallic').getchannel(0)
normal=np.array(gun('Normal_DirectX'));normal[:,:,1]=255-normal[:,:,1]
pbr=[texture(gun('Base_color')),texture(Image.fromarray(normal)),texture(Image.merge('RGB',(Image.new('L',r.size,255),r,met)))]
back=color(w/'atrium.png',9)
vs="""#version 430
layout(std430,binding=0)readonly buffer Rig{ mat4 Poses[]; };
in vec3 pos;in vec3 no;in vec2 uv;
in vec4 wa;in vec4 wb;in vec4 ia;in vec4 ib;
uniform mat4 vp;uniform mat4 sun;
out vec3 P;out vec3 N;out vec3 Lpos;out vec2 st;
void main(){
 mat4 m=mat4(0.);
 for(int i=0;i<4;i++){
    if(wa[i]>0.)m+=wa[i]*Poses[int(ia[i])];
    if(wb[i]>0.)m+=wb[i]*Poses[int(ib[i])];
 }
 vec4 p=m*vec4(pos,1.);P=p.xyz;gl_Position=vp*p;
 N=mat3(m)*no;Lpos=(sun*p).xyz*.5+.5;st=uv;
}"""
fs="""#version 430
in vec3 P;in vec3 N;in vec3 Lpos;in vec2 st;
layout(binding=0)uniform sampler2D albedo;
layout(binding=1)uniform sampler2D nm;
layout(binding=2)uniform sampler2D masks;
layout(binding=3)uniform sampler2DShadow shadow;
uniform int kind;
uniform vec3 eye;
out vec4 rgb;
float sat(float a){return clamp(a,0.,1.);}
float lobe(vec3 a,vec3 b,float h){return pow(sat(dot(a,normalize(b))),h);}
vec3 skinLight(vec3 n,vec3 l,vec3 v,vec3 light,vec3 c,float r,vec3 f,float wrap){
 vec3 H=normalize(v+l);float nv=sat(dot(n,v));float nl=sat(dot(n,l));float nh=sat(dot(n,H));
 float a=max(.05,r*r); float den=nh*nh*(a*a-1.)+1.;
 float D=a*a/(den*den); float K=(r+1.)*(r+1.)*.125;
 float gg=D/(4.*mix(nv,1.,K)*mix(nl,1.,K));
 vec3 F=mix(f,vec3(1.),pow(1.-sat(dot(v,H)),5.));
 return light*(c*sat((dot(n,l)+wrap)/(1.+wrap))+F*gg*nl);
}
void main(){
 bool hand=kind==2;
 vec3 n=normalize(N);
 vec3 view=normalize(eye-P);
 vec3 base=pow(texture(albedo,st).rgb,vec3(2.2));
 vec3 arm=texture(masks,st).rgb;
 vec3 m=texture(nm,st).xyz*2.-1.;
 vec3 dx=dFdx(P),dy=dFdy(P);
 vec2 dt=dFdx(st),du=dFdy(st);
 vec3 tx=cross(dy,n),ty=cross(n,dx);
 vec3 T=tx*dt.x+ty*du.x,B=tx*dt.y+ty*du.y;
 float norm=inversesqrt(max(max(dot(T,T),dot(B,B)),1.e-12));
 float rough=clamp(arm.g,.27,.94);float metal=arm.b;float ao=mix(1.,arm.r,.84);
 if(hand){base=mix(vec3(dot(base,vec3(.299,.587,.114))),base,1.095)*vec3(.57,.525,.501);rough=clamp(rough,.46,.76);metal=0.;ao=1.;}
 if(kind==9){base=kind==3?vec3(.046,.051,.062):kind==4?vec3(.13,.132,.14):vec3(.064,.07,.075);
 m=vec3(0,0,1);rough=kind==3?.52:.36;metal=.76;ao=1.;}
 if(kind==0) {base=base*1.26+.009;}
 if(kind==4){metal=.08;ao=1.;rough=.61;}
 vec3 flatN=n;
 n=normalize(n*max(m.z,.3)+(T*m.x+B*m.y)*norm*(hand?1.26:1.));
 vec3 l=normalize(vec3(.65,.65,1.));
 vec3 sc=Lpos;sc.z-=.00045+.00118*(1.-sat(dot(flatN,l)));
 float sh=0.;
 for(int i=0;i<12;i++){
   float a=2.39996*i;float k=(.72+float(i)*.27)/2048.;
   sh+=texture(shadow,vec3(sc.xy+vec2(cos(a),sin(a))*k,sc.z));
 }
 sh=sh/12.;
 vec2 edge=min(sc.xy,vec2(1.)-sc.xy);
 sh=mix(1.,sh,smoothstep(.0,.058,min(edge.x,edge.y)));
 vec3 c=base*(1.-metal*.93);vec3 f=mix(hand?vec3(.026):vec3(.048),base,metal);
 vec3 R=reflect(-view,n);float nv=sat(dot(n,view));float grazing=pow(1.-nv,4.);
 vec3 env=mix(vec3(.086,.092,.12),vec3(.37,.48,.62),smoothstep(-.42,.54,R.z));
 env+=vec3(.96,.94,.93)*lobe(R,vec3(-.22,-.76,.78),mix(22.,3.,rough));
 env+=vec3(.69,.85,1.)*lobe(R,vec3(.72,.61,.75),mix(40.,5.,rough))*1.8;
 env+=vec3(.93,.57,.34)*lobe(R,vec3(-1.,.59,.13),mix(29.,5.,rough))*.75;
 env*=.60+.4*sh;
 vec3 lit=(c*(.285+.12*n.z)*vec3(.91,.98,1.1)+env*mix(f,vec3(.76),grazing*(1.-rough*.73)))*ao;
 float k=hand?.32:.03;
 lit+=skinLight(n,l,view,vec3(1.34,1.18,1.04),c,max(rough,.44),f,k)*(.06+.94*sh);
 lit+=skinLight(n,normalize(vec3(-.39,-.83,.74)),view,vec3(.52,.71,1.05),c,max(rough,.48),f,.06)*(.4+.6*grazing);
 lit+=skinLight(n,normalize(vec3(-.85,.34,.08)),view,vec3(.38,.21,.11),c,max(rough,.55),f,.08)*.56;
 if(hand)lit=lit*vec3(1.0,.959,.934)+vec3(1.,.32,.18)*.042*max(0.,-dot(n,l))*(1.-sh)+.026*grazing;
 rgb=vec4(lit*ao,1.);
}"""

zvs=vs.replace('gl_Position=vp','gl_Position=sun')
quad="""#version 430
out vec2 st;
void main(){st=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(st*2.-1.,0,1);}
"""
resolve="""#version 430
in vec2 st;
layout(binding=0)uniform sampler2D lit;
layout(binding=1)uniform sampler2D z;
layout(binding=2)uniform sampler2D sky;
uniform mat3 map;
uniform vec2 sep;
uniform float dz;
out vec4 color;
float dist(vec2 t){return dz/(1.-texture(z,t).r*(1.-dz/180.));}
vec3 process(vec2 uv,vec3 bg){
 float d=dist(uv);
 if(d>170.)return bg;
 vec3 lum=texture(lit,uv).rgb;
 float occ=0.;
 for(int i=0;i<12;i++){
  float a=2.39996*i;vec2 off=vec2(cos(a),sin(a))*sep*(2.+i*1.89)*(39./max(d,18.));
  float u=d-dist(uv+off);float v=d-dist(uv-off);
  occ+=smoothstep(.032,.58,max(u,v))*(1.-smoothstep(2.1,5.4,max(u,v)))*smoothstep(-.4,.42,u+v);
 }
 lum*=1.-occ*(.55/12.);
 lum*=1.12;
 vec3 t=lum*(1.+lum*.19)/(lum+.92);
 return pow(max(t,vec3(0.)),vec3(.4545));
}
void main(){
 vec3 q=map*vec3((st-.5)*vec2(1.91,1.075),-1.);
 vec3 bg=texture(sky,.5-q.xy/q.z*vec2(.5833333,1.037037)).rgb*.83;
 vec2 t=sep*.5;
 vec3 col=(process(st-t,bg)+process(st+t,bg)+process(st+vec2(-t.x,t.y),bg)+process(st+vec2(t.x,-t.y),bg))*.25;
 col*=1.015-.20*dot(st-.5,st-.5);
 color=vec4(col,1);
}"""
prog=ctx.program(vertex_shader=vs,fragment_shader=fs)
zprog=ctx.program(vertex_shader=zvs,fragment_shader='#version 430\nvoid main(){}')
finish=ctx.program(vertex_shader=quad,fragment_shader=resolve)
fsq=ctx.vertex_array(finish,[])
def write(u,m):
    u.write(np.ascontiguousarray(m.T,dtype='f').tobytes())

class Part:
    def __init__(self,verts,tris,paint,kind):
        self.kind=kind;self.paint=paint
        self.buf=ctx.buffer(np.ascontiguousarray(verts,'f'));self.idx=ctx.buffer(np.ascontiguousarray(tris,'i'))
        self.va=ctx.vertex_array(prog,[(self.buf,'3f 3f 2f 4f 4f 4f 4f','pos','no','uv','wa','wb','ia','ib')],index_buffer=self.idx)
        self.za=ctx.vertex_array(zprog,[(self.buf,'3f 20x 4f 4f 4f 4f','pos','wa','wb','ia','ib')],index_buffer=self.idx)
        self.skin=ctx.buffer(reserve=256*64)
    def apply(self,m):
        self.skin.write(np.ascontiguousarray(m.transpose(0,2,1),'f'))
    def draw(self,z):
        self.skin.bind_to_storage_buffer(0)
        if z:self.za.render()
        else:
            prog['kind'].value=self.kind
            for i,tx in enumerate(self.paint):tx.use(i)
            self.va.render()
class Models:
    def __init__(self):
        self.target=[];self.source=[]
        geo=np.load(job/'geometry.npz')
        for n in ['G18_G18','G18_G18_mag','G18_Reserve','G18_G18_bullet','G18_V9']:
            vi=geo[n+'_vi'];weights=geo[n+'_wt'];ids=np.argsort(-weights,axis=1)[:,:8]
            v=np.c_[geo[n+'_co'][vi],geo[n+'_no'],geo[n+'_uv'],np.take_along_axis(weights,ids,axis=1)[vi],ids[vi]]
            hand=n=='G18_V9'
            self.target.append(Part(v,geo[n+'_tri'],skin if hand else pbr,2 if hand else 0))
        self.invrest=inv(rest);self.pieces={}
        self.before=self.target.copy()
        key='G18_V9';geo=np.load(job/'geometry2.npz');weights=geo[key+'_wt'];ids=np.argsort(-weights,axis=1)[:,:8]
        v=np.c_[geo[key+'_co'][vi],geo[key+'_no'],geo[key+'_uv'],np.take_along_axis(weights,ids,axis=1)[vi],ids[vi]]
        self.target[-1]=Part(v,geo[key+'_tri'],skin,2)
    def reference(self,variant='mag'):
        if variant in self.pieces:self.source=self.pieces[variant];return
        self.source=[]
        for path in [sdata['source'],'models/kyo/att_vm_p24_pi_golf17_trigger_v0.mdl','models/kyo/att_vm_p24_pi_golf18_barrel.mdl','models/kyo/attachment_vm_pi_golf17_'+variant+'.mdl','models/weapons/c_arms_hev.mdl']:
            v,groups,fn=pv.buffers(path,names)
            inds,binds=pv.boneinfo(pv.get(path));hand='arms' in path
            zero=np.zeros((len(v),5))
            u=np.c_[v[:,:11],zero,v[:,11:],zero]
            for k,ii in groups:
                a,b=pv.material(k)
                tex=[texture(a,False),texture(b or Image.new('RGB',(2,2),(128,128,255)),False),texture(Image.new('RGB',(4,4),(255,132,128)))]
                self.source.append((Part(u,ii,tex,4 if hand else 1),fn,inds,hand))
        self.pieces[variant]=self.source
    def placed(self,p,sc,old=False):
        m=p.copy()
        m[:,:3,:3]*=sc[:,None,None]
        for i in (I('WPN_Bullet'),I('WPN_Follower')):
            if sc[mag]<.5:m[i,:3,:3]*=.0001
        m=m@self.invrest
        target=self.before if old else self.target
        for part in target:part.apply(m)
        return target
    def authored(self,x):
        view=inv(x[idsrc['tag_camera']]@inv(ref[0,idsrc['tag_camera']]))
        m=mat(C*S)@view
        for part,fn,ids,hand in self.source:
            a=fn(x)
            if hand:
                for h,name in enumerate(ids):
                    if name=='valvebiped.bip01_spine4':a[h]=mat(p=[0,0,-18])
            if 'j_mag2' in ids:
                i=idsrc['j_mag1'];j=idsrc['j_mag2']
                if norm(pos(x[i])-pos(x[j]))<.16:a[ids.index('j_mag2')]=mat(p=[0,0,-75])
            part.apply(m@a)
        return [p[0] for p in self.source]
class Stage:
    def __init__(self,W=1280,H=720,ss=1.4):
        self.W,self.H=W,H;self.hi=(int(W*ss),int(H*ss))
        self.z=ctx.depth_texture((2048,2048));self.z.repeat_x=self.z.repeat_y=False
        self.light=ctx.framebuffer(depth_attachment=self.z)
        self.depth=ctx.depth_texture(self.hi);self.depth.compare_func=''
        self.depth.filter=gl.NEAREST,gl.NEAREST
        self.col=ctx.texture(self.hi,4,dtype='f2');self.col.filter=gl.NEAREST,gl.NEAREST
        self.scene=ctx.framebuffer([self.col],self.depth)
        self.output=ctx.simple_framebuffer((W,H),components=4)
        self.map0=CAM.T
        l=unit(np.array([.65,.65,1.]))
        x=unit(np.cross([0.,0.,1.],l));y=np.cross(l,x)
        self.sun=np.eye(4);self.sun[:3,:3]=np.stack([x/36,y/36,-l/47])

    def frame(self,parts,focus=None,fov=82,at=None):
        near=2.4;far=180.
        fx=1./np.tan(np.radians(fov*.5));fy=fx*self.W/self.H
        view=np.eye(4)
        view[:3,:3]=np.array([[-1.,0.,0.],[0.,0.,1.],[0.,1.,0.]])
        proj=np.array([[fx,0,0,0],[0,fy,0,0],[0,0,-(far+near)/(far-near),-2*far*near/(far-near)],[0,0,-1,0.]])
        proj[1,2]=-.47
        if focus is not None:
            q=view[:3,:3]@focus
            proj[0,2]=-fx*q[0]/q[2];proj[1,2]=-fy*q[1]/q[2]
        self.sun[:3,3]=-self.sun[:3,:3]@np.array([0,-31.,-14.])
        write(zprog['sun'],self.sun);write(prog['sun'],self.sun)
        write(prog['vp'],proj@view);prog['eye'].value=(0,0,0)
        self.light.use();self.light.clear()
        for part in parts:part.draw(True)
        self.scene.use();self.scene.clear();self.z.use(3)
        for part in parts:part.draw(False)
        self.output.use();self.output.clear();self.col.use(0);self.depth.use(1);back.use(2)
        finish['sep'].value=(1./self.hi[0],1./self.hi[1]);finish['dz'].value=near
        write(finish['map'],np.eye(3));fsq.render(vertices=3)
        return np.frombuffer(self.output.read(components=3,alignment=1),dtype='u1').reshape(self.H,self.W,3)[::-1].copy()
def sheet(key,frames,kind='old',w=508,h=322,fov=82):
    m=Models();m.reference();v=Stage(w,h,1.32)
    p,sc=load_pose(work/'Single'/(key+'.npz'));x=native_track(key,len(p))
    if kind!='old':
        z=np.load(job/kind/(key+'.npz'));q=z['p']
    rows=[]
    for f in frames:
        seq=[v.frame(m.authored(x[f]),fov=fov),v.frame(m.placed(p[f],sc[f],True),fov=fov)]
        if kind!='old':seq.append(v.frame(m.placed(q[f],sc[f]),fov=fov))
        a=np.hstack(seq);cv2.putText(a,str(f),(8,23),0,.7,(230,224,191),1,cv2.LINE_AA);rows.append(a)
    Image.fromarray(np.vstack(rows)).save(job/(kind+'_'+key+'.jpg'),quality=94)
if __name__=='__main__':sheet(sys.argv[1],list(map(int,sys.argv[3:])),sys.argv[2])
