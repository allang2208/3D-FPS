from motion import *
from numba import njit
sys.path.insert(0,str(prior/'py'))
w=prior;root=base
import moderngl as gl
from PIL import Image,ImageFilter,ImageDraw
import cv2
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
t=work/'Body_R2/Maps'
s=root/'SourceAssets/BareSkinV9M4_20261017/Work'
textures=[[color(t/('T_N9_'+a+'_'+b+'.png')) for b in ['BaseColor','NormalGL','ORM']]for a in ('Crown','Chassis','Walnut','Magazine')]
textures.append([color(s/a) for a in ('T_M4SkinV9_Colour.png','normal_gl16.png','T_M4SkinV9_Masks.png')])
back=color(w/'atrium.png',9)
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
class Draw:
    def __init__(self,key):
        me=np.load(w/(key+'.npz'));vi=me['vi']
        tri=me['tri'];mi=me['mid']
        if key=='V9':
            _,idx,remap=np.unique(np.column_stack((vi,me['uv'])),axis=0,return_index=True,return_inverse=True)
            tri=remap.ravel()[tri]
        else:idx=np.arange(len(vi))
        self.ids=vi[idx];self.kinds=[];self.buf=np.column_stack((me['co'][self.ids],me['norm'][idx],me['uv'][idx])).astype('f')
        self.norm=np.zeros((len(me['co']),3),'f')
        self.vbo=ctx.buffer(self.buf)
        self.zvao=ctx.vertex_array(zprog,[(self.vbo,'3f 20x','pos')],index_buffer=ctx.buffer(tri.astype('i')))
        for j,name in enumerate(me['ma']):
            k=0 if 'Gunmetal' in name else 1 if 'Graphite' in name else 2 if key=='V9' else 3 if 'graphite' in name else 4 if '/  satin' in name else 5
            ib=ctx.buffer(tri[mi==j].astype('i'))
            self.kinds.append((k,ctx.vertex_array(prog,[(self.vbo,'3f 3f 2f','pos','no','uv')],index_buffer=ib)))
    def update(self,p):
        normals(p,faces,self.norm,self.buf,self.ids);self.vbo.write(self.buf)
    def paint(self):
        for k,v in self.kinds:
            for i,tx in enumerate(textures[4]):tx.use(i)
            prog['kind'].value=k
            v.render()

hands=Draw('V9')
parts=json.loads((work/'mesh.json').read_text())
mesh=np.load(work/'body.npz')
from collections import defaultdict
group=defaultdict(list)
for j,(name,bone,atlas) in enumerate(parts):
    second=('StackB' in bone or bone in ('N9_RoundB','N9_FollowerB','N9_MagazineB'))
    ammo='Stack' in bone or bone in ('WPN_Bullet','N9_RoundB')
    follow='Follower' in bone
    idx=10 if second else 9 if ammo or follow else part_names.index(bone)
    variant=bone in ('WPN_SOCKET_Magazine','N9_MagazineB')
    for kind in (['','xmag','xmaglrg'] if variant else [None]):
        buf=mesh[str(j)].copy()
        if kind:
            from library import extension
            depth=-buf[:,2]
            blend=smooth(6.7,8.95,depth) if 'MagazineShell' in name else np.ones_like(depth)
            buf[:,:3]+=blend[:,None]*extension(kind)/model_scale
        group[(idx,atlas,ammo,follow,kind)].append(buf)
bundles=[]
for key,pieces in group.items():
    buf=np.vstack(pieces);buf[:,:3]*=model_scale
    v=ctx.buffer(buf)
    bundles.append((key,ctx.vertex_array(zprog,[(v,'3f 20x','pos')]),ctx.vertex_array(prog,[(v,'3f 3f 2f','pos','no','uv')])))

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
        l=unit(np.array([-.65,-.65,1.]))
        x=unit(np.cross([0.,0.,1.],l));y=np.cross(l,x)
        self.sun=np.eye(4);self.sun[:3,:3]=np.stack([x/36,y/36,-l/47])
    def frame(self,p,m,mask=(False,False),fov=81.,key=''):
        camera=m[12];near=2.4;far=180.
        fy=4./(3.*np.tan(np.radians(fov/2)))
        proj=np.array([[fy*9/16,0,0,0],[0,fy,0,0],[0,0,-(far+near)/(far-near),-2*far*near/(far-near)],[0,0,-1,0]])
        self.sun[:3,3]=-self.sun[:3,:3]@m[0,:3,3]
        write(zprog['sun'],self.sun);write(prog['sun'],self.sun)
        write(prog['vp'],proj@inv(camera));prog['eye'].value=tuple(camera[:3,3])
        hands.update(p)
        data=[]
        tier='xmaglrg' if 'xmaglrg' in key else 'xmag' if 'xmag'in key else ''
        for (idx,atlas,ammo,follow,kind),zv,v in bundles:
            if kind!=None and kind!=tier:continue
            if idx==10 and norm(m[idx,:3,3])>112:continue
            if idx in (9,10) and ammo and mask[idx-9]:continue
            if idx==11 and mask[0] and norm(m[11,:3,3]-m[0,:3,3])<7:continue
            r=m[idx]
            if follow and mask[idx-9]:r=r@mat(p=np.array([0.,1.825,8.34])*model_scale)
            data.append((r,zv,v,atlas))
        self.light.use();self.light.clear()
        for r,zv,_,_ in data:write(zprog['m'],r);zv.render()
        write(zprog['m'],np.eye(4));hands.zvao.render()
        self.scene.use();self.scene.clear();self.z.use(3)
        prog['kind'].value=0
        for r,_,v,atlas in data:
            write(prog['m'],r)
            for j,tx in enumerate(textures[atlas]):tx.use(j)
            v.render()
        write(prog['m'],np.eye(4));hands.paint()
        self.output.use();self.output.clear();self.col.use(0);self.depth.use(1);back.use(2)
        finish['sep'].value=(1./self.hi[0],1./self.hi[1]);finish['dz'].value=near
        write(finish['map'],self.map0@camera[:3,:3]);fsq.render(vertices=3)
        return np.frombuffer(self.output.read(components=3),np.uint8).reshape(self.H,self.W,3)[::-1].copy()
def stills(selection,file,width=400,fov=82):
    H=int(width*9/16);st=Stage(width,H,1.25)
    total=sum(len(v) for v in selection.values())
    im=Image.new('RGB',(width*3,H*((total+2)//3)))
    n=0
    for k,ids in selection.items():
        c=make_clip(k)
        d,m,_,g=get_clip(c,np.array(ids)/c.playback)
        pts=deform(d)
        for j,num in enumerate(ids):
            pic=Image.fromarray(st.frame(pts[j],m[j],('empty' in k,False),fov))
            ImageDraw.Draw(pic).text((8,6),k+'  /  '+str(num),fill='white')
            im.paste(pic,(n%3*width,n//3*H));n+=1
    im.save(work/file,quality=95)
if __name__=='__main__':
    stills({'idle':[0],'ads_in':[10],'fire':[4],'draw_first':[13,24,34],'reload':[12,32,39,44,52,62],'reload_empty':[24,38,56],'inspect':[43,100,123,144,170,209,238,254,273]},'motion1.jpg')
