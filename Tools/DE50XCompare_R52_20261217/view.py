"""In-memory dual playback, local MDL study and the project's R5.2 take."""
from playback import *
from PIL import ImageDraw,ImageFont
import cv2
base=work.parents[1]
sys.path.append(str(base/'Tools/DE50XHero_R52_20261217'))
import preview as hero
ctx=hero.s.ctx
def norm(v):return v/np.maximum(1e-10,np.linalg.norm(v,axis=-1,keepdims=True))
def write(u,m):u.write(np.ascontiguousarray(m.T,dtype='f'))
def tex(im):
    t=ctx.texture(im.size,4,im.convert('RGBA').tobytes());t.build_mipmaps()
    t.filter=gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR;t.anisotropy=4
    return t
vs="""#version 430
layout(std430,binding=0) readonly buffer Bones { mat4 poses[]; };
uniform mat4 view;
uniform mat4 shadow;
in vec3 p;in vec3 normal;in vec2 uv;in vec3 weight;in vec3 id;
out vec3 P;out vec3 N;out vec3 S;out vec2 st;
void main(){
    mat4 skin=poses[int(id.x)]*weight.x+poses[int(id.y)]*weight.y+poses[int(id.z)]*weight.z;
    vec4 point=skin*vec4(p,1);
    P=point.xyz;N=mat3(skin)*normal;st=uv;S=(shadow*point).xyz*.5+.5;
    gl_Position=view*point;
}"""
fs="""#version 430
layout(binding=0)uniform sampler2D diffuse;
layout(binding=1)uniform sampler2D bump;
layout(binding=2)uniform sampler2DShadow lightmap;
in vec3 P;in vec3 N;in vec3 S;in vec2 st;uniform vec3 eye;uniform int mode;
out vec4 col;
float sat(float x){return clamp(x,0.,1.);}
vec3 lamp(vec3 n,vec3 l,vec3 v,vec3 base,vec3 f,vec3 color,float rough){
    float d=sat(dot(l,n)),nv=sat(dot(n,v));
    vec3 h=normalize(l+v);float nh=sat(dot(n,h));
    float a=rough*rough,a2=a*a,t=nh*nh*(a2-1.)+1.;
    float k=(rough+1.)*(rough+1.)*.125;
    vec3 fr=mix(f,vec3(.9),pow(1.-sat(dot(v,h)),5.));
    vec3 spec=fr*a2/(4.*t*t*mix(nv,1.,k)*mix(d,1.,k)+.00001);
    return d*color*(base+spec);
}
void main(){
 vec4 sampleA=texture(diffuse,st);
 vec3 base=pow(sampleA.rgb,vec3(2.2));
 vec3 view=normalize(eye-P),n=normalize(N);
 vec3 dx=dFdx(P),dy=dFdy(P);
 vec2 dt=dFdx(st),du=dFdy(st);
 vec3 tx=cross(dy,n),ty=cross(n,dx);
 vec3 T=tx*dt.x+ty*du.x,B=tx*dt.y+ty*du.y;
 float norm=inversesqrt(max(max(dot(T,T),dot(B,B)),1.e-12));
 vec3 normalmap=texture(bump,st).xyz*2.-1.;
 n=normalize(n*max(normalmap.z,.4)+(T*normalmap.x+B*normalmap.y)*norm*.75);
 float rough=mode==1?.56:mode==2?.50:.37;
 float metal=mode==1?.08:mode==2?.14:.7;
 vec3 key=normalize(vec3(-.64,.72,1.));
 float shade=0.;vec3 s=S;
 s.z-=.00044+.0008*(1.-sat(dot(n,key)));
 for(int i=0;i<16;i++){
    float a=2.3999632*i;float r=(.8+.31*i)/2048.;
    shade+=texture(lightmap,vec3(s.xy+r*vec2(cos(a),sin(a)),s.z));
 }
 shade/=16.;
 vec3 albedo=base*(1.-.88*metal);
 vec3 f=mix(vec3(.035),base*.82,metal);
 vec3 r=reflect(-view,n);
 float g=pow(1.-sat(dot(view,n)),4.);
 vec3 hemi=mix(vec3(.075,.077,.083),vec3(.53,.65,.84),smoothstep(-.54,.62,r.z));
 hemi+=vec3(.7,.8,1.)*pow(sat(dot(r,normalize(vec3(.63,-.51,.65)))),13.)*1.4;
 hemi+=vec3(1.,.77,.49)*pow(sat(dot(r,normalize(vec3(.66,.8,.16)))),16.)*.86;
 vec3 light=albedo*vec3(.35,.38,.42)*(.93+.28*n.z)+hemi*mix(f,vec3(.48),g*.62)*(.4+.5*shade);
 light+=lamp(n,key,view,albedo,f,vec3(1.32,1.17,1.02),max(rough,.39))*(.07+.93*shade);
 light+=lamp(n,normalize(vec3(.77,-.55,.76)),view,albedo,f,vec3(.39,.57,.83),.52)*(.55+.45*g);
 light+=lamp(n,normalize(vec3(.39,.96,.06)),view,albedo,f,vec3(.32,.185,.107),.59);
 col=vec4(light,1);
}"""
bg="""#version 430
layout(binding=0)uniform sampler2D color;
layout(binding=1)uniform sampler2D z;
layout(binding=2)uniform sampler2D sky;
uniform mat3 camera;
uniform vec2 stepUV;
in vec2 st;out vec4 result;
float dist(vec2 t){return 1.3/(1.-texture(z,t).r*(1.-1.3/160.));}
vec3 get(vec2 t,vec3 bg){
 float d=dist(t);if(d>158.)return bg;
 vec3 c=texture(color,t).rgb;
 float occ=0.;
 for(int i=0;i<12;i++){
  float a=2.39996*i;vec2 off=vec2(cos(a),sin(a))*stepUV*(2.+i*1.95)*(14./max(d,5.));
  float u=d-dist(t+off),v=d-dist(t-off);
  occ+=smoothstep(.015,.29,max(u,v))*(1.-smoothstep(1.1,2.56,max(u,v)))*smoothstep(-.21,.18,u+v);
 }
 c*=1.-occ*(.54/12.);c*=1.1;
 return pow(max(c*(1.+c*.19)/(c+.92),vec3(0)),vec3(.454545));
}
void main(){
 vec3 dir=camera*vec3(1.,(.5-st.x)*1.25217391,(st.y-.5)*.70434783);
 vec3 plate=texture(sky,.5+vec2(-dir.y,dir.z)/dir.x*vec2(.583333,1.037037)).rgb*.83;
 vec2 h=stepUV*.5;
 vec3 c=(get(st-h,plate)+get(st+h,plate)+get(st+vec2(-h.x,h.y),plate)+get(st+vec2(h.x,-h.y),plate))*.25;
 result=vec4(c*(1.015-.2*dot(st-.5,st-.5)),1.);
}
"""
def source_camera(world):
    # Camera attachment is inverse(bone) * model in the mounted base.
    inverse=np.linalg.inv(world)
    x,y,z=Rotation.from_matrix(inverse[:3,:3]).as_euler('xyz')
    frame=Rotation.from_euler('XZY',[x,-z,-y]).as_matrix()
    pos=-frame@inverse[:3,3]
    return frame,pos
class Viewer:
    def __init__(self,W,H,SS=2):
        self.W,self.H=W,H
        self.at,n,_=source()
        self.cam=n.index('tag_camera')
        self.uniform=ctx.program(vertex_shader=vs,fragment_shader=fs)
        self.depth=ctx.program(vertex_shader=vs,fragment_shader='#version 430\nvoid main(){}')
        self.final=ctx.program(vertex_shader=hero.s.quad,fragment_shader=bg)
        self.quad=ctx.vertex_array(self.final,[])
        self.parts=[];self.tex={}
        for path in ASSETS:
            verts,meshes,func=buffers(path,n)
            data=ctx.buffer(verts);items=[]
            buf=ctx.buffer(reserve=256*64)
            for k,indices in meshes:
                if k not in self.tex:
                    a,b=material(k)
                    self.tex[k]=[tex(a),tex(b or Image.new('RGB',(2,2),(128,128,255)))]
                ids=ctx.buffer(indices)
                obj=ctx.vertex_array(self.uniform,[(data,'3f 3f 2f 3f 3f','p','normal','uv','weight','id')],index_buffer=ids)
                depth=ctx.vertex_array(self.depth,[(data,'3f 20x 3f 3f','p','weight','id')],index_buffer=ids)
                items.append((obj,depth,k))
            self.parts.append((func,buf,items))
        self.sun=ctx.depth_texture((2048,2048))
        self.sun.repeat_x=self.sun.repeat_y=False
        self.light=ctx.framebuffer(depth_attachment=self.sun)
        hi=(int(W*SS),int(H*SS))
        self.z=ctx.depth_texture(hi);self.z.compare_func='';self.z.filter=gl.NEAREST,gl.NEAREST
        self.col=ctx.texture(hi,4,dtype='f2');self.col.filter=gl.NEAREST,gl.NEAREST
        self.scene=ctx.framebuffer([self.col],self.z)
        self.dest=ctx.simple_framebuffer((W,H),components=4)
        self.final['stepUV'].value=1./hi[0],1./hi[1]
        self.axis=np.array([[0.,-1,0],[0,0,1],[-1.,0,0]])
        self.lightmat=np.eye(4)
        light=norm(np.array([-.64,.72,1.]));hx=norm(np.cross([0.,0.,1.],light))
        self.lightmat[:3,:3]=np.stack([hx/21.,np.cross(light,hx)/21.,-light/31])
        self.lightmat[:3,3]=-self.lightmat[:3,:3]@np.array([11.,-1.,-5.])
        self.fov=64.
    def draw(self,t):
        world=self.at(t)
        for fn,b,items in self.parts:b.write(np.ascontiguousarray(fn(world).transpose(0,2,1),dtype='f'))
        c,pos=source_camera(world[self.cam])
        vm=np.eye(4);vm[:3,:3]=self.axis@c.T;vm[:3,3]=-vm[:3,:3]@pos
        near=1.3;far=160.
        Y=4/(3*math.tan(math.radians(self.fov*.5)))
        p=np.array([[Y*9/16,0,0,0],[0,Y,0,0],[0,0,-(far+near)/(far-near),-2*far*near/(far-near)],[0,0,-1,0]])
        self.light.use();self.light.clear()
        write(self.depth['view'],self.lightmat)
        for fn,b,items in self.parts:
            b.bind_to_storage_buffer(0)
            for vao,z,k in items:z.render()
        self.scene.use();self.scene.clear();self.sun.use(2)
        write(self.uniform['view'],p@vm);write(self.uniform['shadow'],self.lightmat)
        self.uniform['eye'].value=tuple(pos)
        for fn,b,items in self.parts:
            b.bind_to_storage_buffer(0)
            for vao,z,k in items:
                for j,im in enumerate(self.tex[k]):im.use(j)
                self.uniform['mode'].value=1 if 'v_hand' in k else 2 if 'grip' in k else 0
                vao.render()
        self.dest.use();self.dest.clear();self.col.use(0);self.z.use(1);hero.s.back.use(2)
        write(self.final['camera'],c)
        self.quad.render(vertices=3)
        return np.frombuffer(self.dest.read(components=3),np.uint8).reshape(self.H,self.W,3)[::-1]
if __name__=='__main__':
    W=640;H=360
    v=Viewer(W,H);r=hero.s.Stage(W,H,2)
    data=np.load(base/'Work/DE50XHero_R52_20261217/finished.npz');h,m=data['p'],data['m']
    result=Image.new('RGB',(W*2,H*4))
    for j,t in enumerate([0.,.40,.815,1.18333]):
        i=round(t*180)
        result.paste(Image.fromarray(v.draw(t)),(0,j*H))
        result.paste(Image.fromarray(r.render(i,h[i],m[i],near=12.)),(W,j*H))
    result.save(work/'alignment.jpg',quality=96)
