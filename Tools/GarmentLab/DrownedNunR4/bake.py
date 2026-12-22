"""UV-coincident cage projector. Express R3's baked normals in R4 tangent space;
rasterise the physical goldwork at 4x per axis before compositing the individual PBR channels."""
from pathlib import Path
from PIL import Image
import os,json,shutil
import numpy as np,moderngl as gl
from layout import *
base=Path(os.environ['DN_R3'])/'Maps'
stage=OUT/'Temp'
ctx=gl.create_standalone_context(require=330)
vstage="""#version 330
in vec2 atlas;in vec3 n;in vec3 t;in float direction;
out vec3 N;out vec3 T;out float W;
void main(){N=n;T=t;W=direction;gl_Position=vec4(atlas*2.-1.,0,1);}
"""
frame="""#version 330
in vec3 N;in vec3 T;in float W;
out vec4 result;
mat3 basis(){vec3 n=normalize(N); vec3 t=normalize(T-n*dot(n,T));return mat3(t,cross(n,t)*sign(W),n);}
"""
high=ctx.program(vertex_shader=vstage,fragment_shader=frame+"""
uniform sampler2D src;
void main(){vec2 st=gl_FragCoord.xy/4096.;vec3 nm=texture(src,st).rgb*2.-1.;
result=vec4(normalize(basis()*nm),1.);}
""")
low=ctx.program(vertex_shader=vstage,fragment_shader=frame+"""
uniform sampler2D world;
void main(){vec2 st=gl_FragCoord.xy/4096.;vec4 d=texture(world,st);
if(d.w<.9)discard;
vec3 dv=transpose(basis())*d.xyz;
dv.z=max(dv.z,.30);
result=vec4(normalize(dv)*.5+.5,1.);}
""")
high['src'].value=0;low['world'].value=1
def read(where,tag):
    with Image.open(where/(tag+'.png')) as im:return np.array(im)
def store(where,tag,a):
    Image.fromarray(np.ascontiguousarray(a)).save(where/(tag+'.png'),compress_level=3)
def paint(mesh,program,fb):
    buf=ctx.buffer(mesh.astype('f',copy=False).tobytes())
    va=ctx.vertex_array(program,[(buf,'2f 3f 3f 1f','atlas','n','t','direction')])
    fb.use();fb.clear();ctx.viewport=(0,0,4096,4096);va.render(gl.TRIANGLES)
    va.release();buf.release()
def iris():
    data=np.load(stage/'iris_relief.npy')
    edges=data[:,:2].copy()*RES
    p0=np.floor(edges.min(axis=0)-5).astype(int);p1=np.ceil(edges.max(axis=0)+5).astype(int)
    size=tuple(int(q) for q in (p1-p0)*4)
    data[:,:2]=(edges-p0)/(p1-p0)
    pr=ctx.program(vertex_shader="""#version 330
    in vec2 atlas; in float h; in vec3 normal; in vec2 source;
    out vec3 n; out vec2 uv;out float z;
    void main(){gl_Position=vec4(atlas*2.-1.,clamp(h*64.,-.9,.9),1.);
    n=normal;uv=source;z=h;}""",fragment_shader="""#version 330
    in vec3 n;in vec2 uv;in float z;
    layout(location=0) out vec4 q;layout(location=1) out vec4 d;
    void main(){q=vec4(uv,z,1.);d=vec4(normalize(vec3(n.xy,max(.46,n.z)))*.5+.5,1.);}""")
    tex=[ctx.texture(size,4,dtype='f4') for _ in range(2)]
    depth=ctx.depth_renderbuffer(size);fbo=ctx.framebuffer(tex,depth)
    fbo.use();ctx.viewport=(0,0,*size);fbo.clear(depth=0.);ctx.enable(gl.DEPTH_TEST);ctx.depth_func='>'
    b=ctx.buffer(data.tobytes())
    dr=ctx.vertex_array(pr,[(b,'2f 1f 3f 2f','atlas','h','normal','source')]);dr.render(gl.TRIANGLES)
    def get(k):
        return np.frombuffer(fbo.read(components=4,dtype='f4',attachment=k,alignment=1),np.float32).reshape(size[1],size[0],4)[::-1].copy()
    q,n=get(0),get(1);ctx.disable(gl.DEPTH_TEST);dr.release();b.release();fbo.release();depth.release()
    for t in tex:t.release()
    coords=(slice(RES-p1[1],RES-p0[1]),slice(p0[0],p1[0]))
    return q,n,coords,len(data)//3
q,norm,box,count=iris()
def reduce(arr):
    return arr.reshape(arr.shape[0]//4,4,arr.shape[1]//4,4,-1).mean((1,3))
iy=np.clip(((1.-q[:,:,1])*RES).astype(int),0,RES-1);ix=np.clip((q[:,:,0]*RES).astype(int),0,RES-1)
mask=q[...,3:4];cover=reduce(mask)
def transfer(tag,pix):
    single=pix.ndim==2
    src=pix[...,None] if single else pix
    if tag=='NormalGL':mat=norm[...,:3]*255.
    elif tag=='Height16':mat=np.clip(28500.+q[...,2:3]*6190000.,31000,64000)
    else:
        mat=src[iy,ix].astype(np.float32)
        if tag in ('BaseColor','DryBaseColor'):mat*=.923+.078*norm[...,2:3]
        if tag=='AO' or tag=='Cavity':mat*=.88+.12*norm[...,2:3]
        if tag=='ORM':mat[...,0]*=.88+.12*norm[...,2]
    comb=src[box]*(1.-cover)+reduce(mask*mat)
    if tag=='NormalGL':
        z=comb/127.5-1.
        comb=(1.+z/np.maximum(np.linalg.norm(z,axis=2,keepdims=True),.01))*127.5
    src[box]=np.rint(np.clip(comb,0,np.iinfo(pix.dtype).max)).astype(pix.dtype)
    return src[:,:,0] if single else src
receipt={}
for group in groups:
    source=base/group;dest=P/group;dest.mkdir(exist_ok=True,parents=True)
    for file in source.glob('*.png'):
        tag=file.stem
        if tag in ('NormalGL','NormalDX'):continue
        if group==groups[2] and tag not in ('Opacity','Emissive'):
            store(dest,tag,transfer(tag,read(source,tag)))
        else:shutil.copyfile(file,dest/file.name)
    raw=read(source,'NormalGL')
    if group==groups[2]:raw=transfer('NormalGL',raw)
    tex=ctx.texture((RES,RES),3,raw[::-1].tobytes());tex.use(0)
    wm=ctx.texture((RES,RES),4,dtype='f2');out=ctx.texture((RES,RES),4)
    src=ctx.framebuffer([wm]);dst=ctx.framebuffer([out])
    paint(np.load(stage/('R3_'+group+'.npy')),high,src);wm.use(1)
    paint(np.load(stage/('R4_'+group+'.npy')),low,dst)
    frame=np.frombuffer(dst.read(components=4,alignment=1),dtype=np.uint8).reshape(RES,RES,4)[::-1]
    active=frame[:,:,3]>0
    raw[active]=frame[active,:3]
    store(dest,'NormalGL',raw)
    raw[:,:,1]=255-raw[:,:,1]
    store(dest,'NormalDX',raw)
    receipt[group]=dict(new_tangent_samples=int(active.sum()),embroidery_triangles=count if group==groups[2] else 0)
    dst.release();src.release();tex.release();wm.release();out.release()
    print(group,receipt[group],flush=True)
(P/'projection.json').write_text(json.dumps(dict(resolution=RES,channels=receipt,source='Garment_R3/Maps',method='R3 normal + iris high relief to object space, then inverse of R4 tangent basis; retained packed ORM and static dry endpoints. Skin has new lower-leg islands.'),indent=2))
