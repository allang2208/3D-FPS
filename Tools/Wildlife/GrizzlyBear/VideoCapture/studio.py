"""Offscreen GPU LBS of the R3 mesh with the original textures; no editor or display window."""
from pathlib import Path
import sys,json,struct
import numpy as np
import cv2
from take_io import *

def geometry(bear,model):
    buf=memoryview(model.read_bytes())
    size=struct.unpack_from('<I',buf,12)[0]
    info=json.loads(bytes(buf[20:20+size]))
    bb=buf[size+28:]
    def view(i):
        v=info['bufferViews'][i];o=v['byteOffset']
        return bb[o:o+v['byteLength']]
    def acc(i):
        a=info['accessors'][i]
        t={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        return np.frombuffer(view(a['bufferView']),t).reshape(a['count'],-1)
    p=info['meshes'][0]['primitives'][0]
    names=list(bear.names);names[40]='Body'
    lut=[names.index(info['nodes'][k]['name']) if info['nodes'][k]['name']!='root' else 41 for k in info['skins'][0]['joints']]
    arr={name:acc(i) for name,i in p['attributes'].items()}
    arr['JOINTS_0']=np.asarray(lut)[arr['JOINTS_0']]
    arr['index']=acc(p['indices']).astype('u4')
    arr['textures']=[view(i['bufferView']) for i in info['images']]
    return arr

VS="""#version 330
uniform mat4 bone[42];
uniform mat3 view;
uniform vec3 center;
uniform vec2 scale;
uniform int shadow;
in vec3 pos;
in vec3 normal;
in vec2 tex;
in vec4 weights;
in vec4 index;
out vec2 uv;
out vec3 nrm;
out vec3 point;
void main(){
  mat4 M=weights.x*bone[int(index.x)]+weights.y*bone[int(index.y)]+weights.z*bone[int(index.z)]+weights.w*bone[int(index.w)];
  point=(M*vec4(pos,1)).xyz;
  nrm=mat3(M)*normal;
  uv=tex;
  vec3 p=point;
  if(shadow==1){p=vec3(p.x+p.y*.24,0.,p.z-p.y*.23);}
  vec3 screen=view*(p-center);
  gl_Position=vec4(screen.xy*scale,-screen.z/4.,1.);
}"""
FS="""#version 330
uniform sampler2D albedo;
uniform sampler2D normalMap;
uniform int shadow;
uniform vec3 eye;
in vec3 point;
in vec3 nrm;
in vec2 uv;
out vec4 color;
void main(){
 if(shadow==1){color=vec4(exp(-max(0.,point.y)*3.4),exp(-max(0.,point.y)*.77),0.,1.);return;}
 vec3 n=normalize(nrm);
 vec3 a=dFdx(point), b=dFdy(point);
 vec2 c=dFdx(uv), d=dFdy(uv);
 vec3 s=cross(b,n), t=cross(n,a);
 vec3 T=s*c.x+t*d.x,B=s*c.y+t*d.y;
 vec3 nm=texture(normalMap,uv).rgb*2.-1.;
 n=normalize(n+(.75*inversesqrt(max(1e-14,max(dot(T,T),dot(B,B)))))*(T*nm.x-B*nm.y));
 vec3 pigment=pow(texture(albedo,uv).rgb,vec3(2.2));
 vec3 key=normalize(vec3(-.62,1.0,.77));
 vec3 fill=normalize(vec3(-.65,.48,-.72));
 vec3 rim=normalize(vec3(.8,.82,-.25));
 float edge=pow(1.-abs(dot(n,eye)),2.);
 vec3 amb=mix(vec3(.23,.20,.185),vec3(.54,.59,.69),n.y*.5+.5);
 vec3 light=amb+vec3(1.37,1.18,1.01)*max(dot(n,key),0.)+
            vec3(.38,.46,.59)*max(dot(n,fill),0.)+
            vec3(1.,.88,.68)*max(dot(n,rim),0.)*(1.01+.95*edge);
 vec3 rgb=pigment*light*1.38;
 rgb+=vec3(1.,.86,.68)*(.025*pow(max(dot(n,normalize(eye+key)),0.),13.)+.075*edge*max(dot(n,rim),0.));
 rgb*=.72+.28*smoothstep(.0,.24,point.y);
 if(point.y<-.002)discard;
 color=vec4(pow(rgb/(1.+rgb*.42),vec3(1./2.2)),1.);
}"""
FLOOR="""#version 330
uniform sampler2D shade;
in vec2 st;
out vec4 frag;
void main(){
 float d=clamp(st.y+pow(st.x-.5,2.)*.16,0.,1.);
 vec3 rgb=mix(vec3(.86,.883,.898),vec3(.313,.397,.463),smoothstep(.02,.92,d));
 float a=textureLod(shade,st,2.3).r,b=textureLod(shade,st,4.7).r,c=textureLod(shade,st,6.1).g;
 float v=0.;
 for(int k=0;k<10;k++){
  float ang=float(k)*.6283185;
  v+=textureLod(shade,st+vec2(sin(ang)*.065,cos(ang)*.029),5.1).g*.1;
 }
 rgb*=1.-.30*a-.215*b-.12*c-.35*v;
 frag=vec4(rgb,1.);
}"""
QUAD="""#version 330
out vec2 st;
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);st=p;gl_Position=vec4(2.*p-1.,.999,1.);}"""

class Studio:
    def __init__(self,bear,model,wh=(640,400),width=3.68,center=(0,.65,0),angle=.47):
        import moderngl as gl
        self.ctx=ctx=gl.create_standalone_context(require=330)
        print('Renderer',ctx.info['GL_RENDERER'],flush=True)
        self.gl=gl
        self.bear=bear
        geo=geometry(bear,model)
        self.wh=wh
        sh,sv=wh[0]*2,wh[1]*2
        self.shadow=ctx.texture((sh,sv),2)
        self.floor=ctx.framebuffer(self.shadow)
        self.fb=ctx.simple_framebuffer((sh,sv),components=4)
        self.p=pr=ctx.program(vertex_shader=VS,fragment_shader=FS)
        interleaved=np.concatenate([geo[k] for k in ('POSITION','NORMAL','TEXCOORD_0','WEIGHTS_0','JOINTS_0')],1).astype('f')
        self.mesh=ctx.vertex_array(pr,[(ctx.buffer(interleaved),'3f 3f 2f 4f 4f','pos','normal','tex','weights','index')],ctx.buffer(geo['index']))
        self.textures=[]
        for i,(img,key) in enumerate(zip(geo['textures'],('normalMap','albedo'))):
            rgb=cv2.imdecode(np.frombuffer(img,np.uint8),1)[:,:,::-1].copy()
            tex=ctx.texture((rgb.shape[1],rgb.shape[0]),3,rgb.tobytes())
            tex.build_mipmaps();tex.use(i);pr[key]=i;self.textures.append(tex)
        bg=ctx.program(vertex_shader=QUAD,fragment_shader=FLOOR)
        self.board=ctx.vertex_array(bg,[]);bg['shade']=2
        eye=vec(np.array([-1.,.20,angle]))
        right=vec(np.cross([0,1,0],eye))
        up=np.cross(eye,right)
        pr['view'].write(np.stack([right,up,eye]).T.astype('f').tobytes())
        pr['scale'].value=2./width,2./width*sh/sv
        pr['center'].value=center
        pr['eye'].value=tuple(eye)
        self.m=np.tile(np.eye(4,dtype='f'),(42,1,1))

    def draw(self,world):
        gl=self.gl;ctx=self.ctx
        self.m[:41]=world@self.bear.ib
        self.p['bone'].write(self.m.transpose(0,2,1).tobytes())
        self.floor.use()
        ctx.disable(gl.DEPTH_TEST)
        ctx.enable(gl.BLEND);ctx.blend_equation=gl.MAX
        self.floor.clear()
        self.p['shadow'].value=1
        self.mesh.render()
        ctx.disable(gl.BLEND)
        self.shadow.build_mipmaps()
        self.fb.use();self.fb.clear()
        self.shadow.use(2)
        self.board.render(vertices=3)
        ctx.enable(gl.DEPTH_TEST)
        self.p['shadow'].value=0
        self.mesh.render()
        im=np.frombuffer(self.fb.read(components=3,alignment=1),np.uint8).reshape((self.wh[1]*2,self.wh[0]*2,3))
        return cv2.resize(im[::-1,:,::-1],self.wh,interpolation=cv2.INTER_AREA)

if __name__=='__main__':
    source,r3,batch=map(Path,sys.argv[1:4])
    sys.path.insert(0,str(batch/'preview_lib'))
    b=load_bear(source)
    viewer=Studio(b,r3/'Exports/GrizzlyBear_R3.glb',(480,300),3.65,(0,.76,0))
    for stem in TAKES:
        if not (batch/'raw'/(stem+'.json')).exists():continue
        local,yaw=correct_heading(b,read(batch/'raw',stem,b))
        world=b.global_pose(local)
        path=batch/'raw_frames'/stem
        path.mkdir(parents=True,exist_ok=True)
        for i,w in enumerate(world):
            cv2.imwrite(str(path/f'{i:03d}.jpg'),viewer.draw(w),[cv2.IMWRITE_JPEG_QUALITY,96])
        print(stem,yaw,len(world),flush=True)
