"""GPU dailies. Rig points from the production meshes, camera and shot clocks from Timeline.json."""
from rig import *
sys.path.insert(0,str(project/'Work/DE50XReview_R51_20261217/py'))
import moderngl as gl
from numba import njit
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import cv2,time
from collections import defaultdict
def color(path,blur=0,dx=False):
    img=Image.open(path).convert('RGB')
    if blur:img=img.filter(ImageFilter.GaussianBlur(blur))
    if img.width>2200:img=img.resize((2048,2048),Image.Resampling.LANCZOS)
    a=np.asarray(img)[::-1].copy()
    if dx:a[:,:,1]=255-a[:,:,1]
    tex=ctx.texture(img.size,3,a)
    tex.build_mipmaps()
    tex.filter=gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR
    tex.anisotropy=4
    return tex
ctx=gl.create_standalone_context(require=430)
ctx.enable(gl.DEPTH_TEST)
back=color(project/'Work/DE50XReview_R51_20261217/atrium.png',8)
back.repeat_x=False;back.repeat_y=False
vs="""#version 430
in vec3 pos;in vec3 no;in vec2 uv;
uniform mat4 vp;uniform mat4 m;uniform mat4 sun;
out vec3 P;out vec3 N;out vec3 Lpos;out vec2 st;
void main(){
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
uniform vec4 flareR,flareL;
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
 vec3 flatN=n;
 n=normalize(n*max(m.z,.3)+(T*m.x+B*m.y)*norm*(hand?1.26:1.));
 vec3 l=normalize(vec3(-.65,-.65,1.));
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
 lit+=skinLight(n,normalize(vec3(.39,.83,.74)),view,vec3(.52,.71,1.05),c,max(rough,.48),f,.06)*(.4+.6*grazing);
 lit+=skinLight(n,normalize(vec3(-.85,.34,.08)),view,vec3(.38,.21,.11),c,max(rough,.55),f,.08)*.56;
 if(hand)lit=lit*vec3(1.0,.959,.934)+vec3(1.,.32,.18)*.042*max(0.,-dot(n,l))*(1.-sh)+.026*grazing;
 for(int side=0;side<2;side++){
    vec4 flash=side==0?flareR:flareL;vec3 dir=flash.xyz-P;
    float p=flash.w/(1.+.009*dot(dir,dir));
    lit+=skinLight(n,normalize(dir),view,vec3(4.,1.93,.49)*p,base,rough,f,.11);
    lit+=.28*p*vec3(1.,.43,.12)*grazing;
 }
 if(kind==4)lit=vec3(.34,.161,.044)*(.41+.55*n.z+.22*sh)+3.*vec3(1.,.68,.27)*pow(sat(dot(R,vec3(-.36,-.69,.62))),16.)+.13*vec3(1.,.64,.14);
 rgb=vec4(lit*ao,1.);
}"""
zvs="""#version 430
in vec3 pos;uniform mat4 m;uniform mat4 sun;
void main(){gl_Position=sun*m*vec4(pos,1);}
"""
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
 vec4 lay=texture(lit,uv);
 if(d>170.){
   vec3 scene=pow(max(bg,vec3(0.)),vec3(2.2))*(1.-lay.a);
   vec3 rgb=scene+vec3(1.)-exp(-lay.rgb);
   return pow(max(rgb,vec3(0.)),vec3(.454545));
 }
 vec3 lum=lay.rgb;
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
 vec3 bg=texture(sky,.5-q.xy/q.z*vec2(.396,.704)).rgb*.83;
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
@njit(cache=True)
def normals(p,tri,out,verts,ids):
    out[:]=0.
    for a,b,c in tri:
        ax,ay,az=p[b,0]-p[a,0],p[b,1]-p[a,1],p[b,2]-p[a,2]
        bx,by,bz=p[c,0]-p[a,0],p[c,1]-p[a,1],p[c,2]-p[a,2]
        x=ay*bz-az*by;y=az*bx-ax*bz;z=ax*by-ay*bx
        for i in (a,b,c):
            out[i,0]+=x;out[i,1]+=y;out[i,2]+=z
    for k,i in enumerate(ids):
        for j in range(3):
            verts[k,j]=p[i,j];verts[k,j+3]=out[i,j]
@lru_cache(None)
def textures(key,slot):
    if slot<3:
        f=project/'SourceAssets/BareSkinV9M4_20261017/Work'
        return [color(f/q) for q in ('T_M4SkinV9_Colour.png','normal_gl16.png','T_M4SkinV9_Masks.png')]
    f=media[key]/'Maps'
    if key=='N':stem='T_N9_'+['Crown','Chassis','Walnut','Magazine'][slot-3]
    else:stem=['T_DE50X_A','T_DE50X_B','T_AW52'][slot-3]
    return [color(f/(stem+'_'+kind+'.png'),dx=kind=='NormalDX') for kind in ('BaseColor','NormalGL' if stem=='T_AW52' else 'NormalDX','ORM')]
class Piece:
    def __init__(self,buf,t,tex,kind):
        self.tex=tex;self.kind=kind
        self.vbo=ctx.buffer(np.ascontiguousarray(buf,'f'))
        ib=ctx.buffer(np.ascontiguousarray(t,'i'))
        self.zvao=ctx.vertex_array(zprog,[(self.vbo,'3f 20x','pos')],index_buffer=ib)
        self.vao=ctx.vertex_array(prog,[(self.vbo,'3f 3f 2f','pos','no','uv')],index_buffer=ib)
    def paint(self):
        for i,tex in enumerate(self.tex):tex.use(i)
        prog['kind'].value=self.kind;self.vao.render()
def geo(q):
    v=q[:,1]-q[:,0];u=q[:,2]-q[:,0]
    return unit(np.cross(v,u))
@lru_cache(None)
def parts(key):
    w=weapon(key);a=w.t;sel=w.gunfaces
    pieces=[]
    groups=np.stack([w.owner[a[:,0]],w.slot],1)
    for j,slot in np.unique(groups[sel],axis=0):
        mask=(groups[:,0]==j)&(groups[:,1]==slot)&sel
        tris=a[mask];p=w.v[tris];uv=w.uv[mask]
        vn=geo(p)
        # Split normal discontinuities at machined edges, keep tangent continuity across the cylindrical bevels.
        ns=np.repeat(vn[:,None,:],3,axis=1)
        si,order=np.unique(tris.ravel(),return_inverse=True)
        order=order.ravel()
        groups1=np.argsort(order,kind='stable')
        start=np.searchsorted(order,order,sorter=groups1)
        ends=np.searchsorted(order,order,side='right',sorter=groups1)
        flat=ns.reshape(-1,3);n=np.zeros_like(flat)
        for z in range(min(int((ends-start).max()),35)):
            selids=np.nonzero(start+z<ends)[0]
            neigh=flat[groups1[start[selids]+z]]
            n[selids]+=neigh*((flat[selids]*neigh).sum(1)>.74)[:,None]
        buf=np.column_stack([p.reshape(-1,3),unit(n),uv.reshape(-1,2)]).astype('f')
        buf,indices=np.unique(buf,axis=0,return_inverse=True)
        pieces.append((j,Piece(buf,indices,textures(key,int(slot)),0)))
    return pieces
class Arm(Piece):
    def __init__(self,w,side):
        mask=(w.slot<3)&(w.right[w.t[:,0].clip(0,w.n-1)]==(side=='r'))
        self.tri=w.t[mask];uv=w.uv[mask].reshape(-1,2)
        data,ix=np.unique(np.column_stack([self.tri.ravel(),uv]),axis=0,return_inverse=True)
        self.ids=data[:,0].astype('i')
        self.buf=np.zeros((len(data),8),'f');self.buf[:,6:8]=data[:,1:]
        self.out=np.zeros_like(w.bind,'f');self.w=w
        self.bones=np.array(w.sides[side])
        self.weights=np.ascontiguousarray(w.w[:,self.bones],'f')
        super().__init__(self.buf,ix,textures('N',0),2)
    def update(self,matrices):
        d=matrices[self.bones,:3,:].astype('f')
        b=(self.weights@d.reshape(len(d),12)).reshape(-1,3,4)
        p=(mv(b[:,:,:3],self.w.bind)+b[:,:,3]).astype('f')
        normals(p,self.tri,self.out,self.buf,self.ids)
        self.vbo.write(self.buf)
from effects import shell_mesh,Smoke,cases
@lru_cache(None)
def brass(key):return Piece(*shell_mesh(key=='D'),textures('N',3),4)
class Playback:
    def __init__(self,scene):
        self.c=scene;src=studio/scene['name'];self.cam=np.load(src/'Camera.npy')
        self.w=[weapon(k) for k in scene['guns']]
        self.arms=[Arm(w,h) for w,h in zip(self.w,'rl')]
        self.b=[np.load(src/(h+'.npy'),'r') for h in 'rl']
        self.props=[dict(np.load(src/(h+'_props.npz'))) for h in 'rl']
        self.cases=[cases(w,self.b[i],scene['tracks'][i]) for i,w in enumerate(self.w)]
    def prepare(self,i):
        data=[];lights=[];fx=[]
        for side,arm in enumerate(self.arms):
            w=arm.w;b=self.b[side][i].astype('d')
            m=b@inv(w.rest);arm.update(m);data.append((I,arm))
            prop=self.props[side];dry=prop['empty'][i]
            for j,piece in parts(w.key):
                k=w.names[j]
                if k in ('WPN_SOCKET_Magazine','WPN_Bullet','WPN_Follower'):
                    for r in range(len(self.c['tracks'][side]['tags'])):
                        if prop['active'+str(r)][i] and not (k=='WPN_Bullet' and prop['dry'+str(r)]):
                            data.append((prop['drop'+str(r)][i]@inv(w.rest[w.id('WPN_SOCKET_Magazine')]),piece))
                    if k=='WPN_Bullet' and dry:continue
                data.append((m[j],piece))
            for transform in self.cases[side].get(i,[]):data.append((transform,brass(w.key)))
            thrust=0.
            for f in self.c['tracks'][side]['fire']:
                d=i-f
                if 0<=d<3:thrust=[1.,.42,.08][d]*(1.32 if w.key=='D' else .94)
                if 0<=d<27:fx.append((side,i,f))
            lights.append((*b[w.id('WPN_SOCKET_Muzzle'),:3,3],thrust))
        return data,lights,fx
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
        self.map0=cam0.T
        self.smoke=Smoke(ctx,gl,write)
        l=unit(np.array([-.65,-.65,1.]))
        x=unit(np.cross([0.,0.,1.],l));y=np.cross(l,x)
        self.sun=np.eye(4);self.sun[:3,:3]=np.stack([x/46,y/46,-l/74])
    def draw(self,play,i,fov=76.0):
        camera=play.cam[i];near=2.4;far=180.
        fy=4./(3.*np.tan(np.radians(fov/2)))
        proj=np.array([[fy*9/16,0,0,0],[0,fy,0,0],[0,0,-(far+near)/(far-near),-2*far*near/(far-near)],[0,0,-1,0]])
        self.sun[:3,3]=-self.sun[:3,:3]@np.array([0.,32.,-14.])
        vp=proj@inv(camera)
        write(zprog['sun'],self.sun);write(prog['sun'],self.sun)
        write(prog['vp'],vp);prog['eye'].value=tuple(camera[:3,3])
        data,lights,fx=play.prepare(i)
        for j,light in enumerate(lights):prog[['flareR','flareL'][j]].value=tuple(light)
        self.light.use();self.light.clear()
        for r,part in data:write(zprog['m'],r);part.zvao.render()
        self.scene.use();self.scene.clear(0.,0.,0.,0.);self.z.use(3)
        for r,part in data:write(prog['m'],r);part.paint()
        self.smoke.draw(play,vp,camera,fx,self.scene)
        self.output.use();self.output.clear();self.col.use(0);self.depth.use(1);back.use(2)
        finish['sep'].value=(1./self.hi[0],1./self.hi[1]);finish['dz'].value=near
        write(finish['map'],self.map0@camera[:3,:3]);fsq.render(vertices=3)
        image=np.frombuffer(self.output.read(components=3),np.uint8).reshape(self.H,self.W,3)[::-1].copy()
        return image
def dailies():
    st=Stage(1152,648,1.22)
    sets=[[66,100,101,102,104,107,177,178,180,181,184,189,470,473,612,786,787,790],[58,124,163,215,312,478],[107,202,352,357,365,456],[53,117,245,397,432,593]]
    for s,c in enumerate(json.load(open(studio/'Timeline.json',encoding='utf8'))):
        play=Playback(c);rows=[]
        for f in sets[s]:
            a=st.draw(play,f)
            if f in [66,100,177,180,470,124,117,357,786]:Image.fromarray(a).save(job/('image_%d.jpg'%f),quality=96)
            a=cv2.resize(a,(448,252),interpolation=cv2.INTER_AREA)
            cv2.putText(a,str(f),(8,22),0,.49,(255,238,215),1,cv2.LINE_AA);rows.append(a)
        Image.fromarray(np.vstack([np.hstack(rows[j:j+3]) for j in range(0,len(rows),3)])).save(job/('progress%d.jpg'%s),quality=94)
        print(s,flush=True)
if __name__=='__main__':dailies()
