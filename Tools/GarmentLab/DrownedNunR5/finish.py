"""4K linear material bake. GPU rasterizes real 3D positions onto the original UVs.
No camera, lighting or screen-space input. CPU handles PNG I/O and channel packing."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os,json,shutil,sys
import numpy as np
import moderngl as gl
from PIL import Image
w=Path(os.environ['DN_WORK']);r4=Path(os.getenv('DN_LOW',str(Path(os.environ['DN_BASE'])/'Garment_R4')))
dst=w/'Maps';loc=Path(__file__).parent
context=gl.create_standalone_context(require=330)
res=(4096,4096)
pieces=json.loads((w/'patterns.json').read_text())
geo=np.load(w/'patterns.npz')
cat=dict(Gown=1,Surcoat=2,Bodice=3,SleeveL=4,SleeveR=4,CuffL=5,CuffR=5,Veil=6,Neck=7,
 Brow=8,Sash=9,Yoke=10,Cape=11,Cap=12)
raster=context.program(vertex_shader="""#version 330
in vec2 st;in vec4 data;out vec4 pt;
void main(){pt=data;gl_Position=vec4(st*2.-1.,0.,1.);}""",fragment_shader="""#version 330
in vec4 pt;out vec4 surface;void main(){surface=pt;}""")
vs="""#version 330
out vec2 uv;void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0.,1.);}"""
pad=context.program(vertex_shader=vs,fragment_shader="""#version 330
uniform sampler2D field;in vec2 uv;out vec4 q;
void main(){ivec2 p=ivec2(gl_FragCoord.xy);
q=texelFetch(field,p,0);if(q.a>.5)return;
for(int i=0;i<8;++i){ivec2 d=ivec2[8](ivec2(0,1),ivec2(1,0),ivec2(0,-1),ivec2(-1,0),
ivec2(1,1),ivec2(1,-1),ivec2(-1,1),ivec2(-1,-1))[i];
vec4 s=texelFetch(field,clamp(p+d,ivec2(0),ivec2(4095)),0);if(s.a>.5){q=s;return;}}}""")
pquad=context.vertex_array(pad,[])
program=context.program(vertex_shader=vs,fragment_shader=(loc/'mineral.frag').read_text())
quad=context.vertex_array(program,[])
def surface(group):
    tex=[context.texture(res,4,dtype='f4') for _ in range(2)]
    planes=[context.framebuffer([t]) for t in tex]
    planes[0].use();planes[0].clear()
    for o in pieces:
        if o['group'] not in (1,2) or o['material']!=group:continue
        name=o['name'];uv=geo[name+'|uv'].reshape(-1,2);tri=geo[name+'|tri'].reshape(-1)
        dat=np.c_[uv,geo[name][tri]/1.e3,np.full(len(tri),cat.get(name,20))].astype('f')
        b=context.buffer(dat.tobytes());draw=context.vertex_array(raster,[(b,'2f 4f','st','data')])
        draw.render(gl.TRIANGLES);draw.release();b.release()
    # Bleed past UV borders, also into the saved seam allowance on the garment grids.
    for i in range(16):
        tex[i%2].use(0);planes[1-i%2].use();pquad.render(gl.TRIANGLES,vertices=3)
    for p in planes:p.release()
    tex[1].release()
    return tex[0]
def sample(root,key):
    with Image.open(root/(key+'.png')) as im:
        n=len(im.getbands());a=np.array(im)
        t=context.texture(res,n,np.ascontiguousarray(a[::-1]).tobytes())
    return t
def encode(path,data):
    Image.fromarray(np.ascontiguousarray(data)).save(path,compress_level=2)
states={'Reference':(0,0),'Soaked':(1,0),'Dry':(0,1),'':(1,1)}
def atlas(k):
    print('Baking',k,flush=True)
    out=dst/k;out.mkdir(parents=True,exist_ok=True)
    old=r4/'Maps'/k
    skin=(k=='00_Body')
    fields=[surface(k)]
    keys=['BaseColor' if skin else 'DryBaseColor','BaseColor','ORM' if skin else 'DryRoughness',
        'ORM','NormalGL','ORM' if skin else 'Fabric','ORM' if skin else 'Cavity']
    fields.extend(sample(old,f) for f in keys)
    for i,n in enumerate(['posField','dryTex','oldTex','dryRM','ormTex','normalTex','fiberTex','cavityTex']):
        fields[i].use(i);program[n].value=i
    program['skin'].value=skin
    targets=[context.texture(res,4) for _ in range(6)]
    fb=context.framebuffer(targets);fb.use()
    def read(i):
        return np.frombuffer(fb.read(components=4,attachment=i,alignment=1),np.uint8).reshape(4096,4096,4)[::-1]
    for prefix,(wet,aged) in states.items():
        program['age'].value=float(aged);program['water'].value=float(wet)
        quad.render(gl.TRIANGLES,vertices=3)
        color=read(0);orm=read(1);n=read(2)
        todo={prefix+'BaseColor':color[:,:,:3],prefix+'ORM':orm[:,:,:3],prefix+'NormalGL':n[:,:,:3]}
        if not prefix:
            dx=n[:,:,:3].copy();dx[:,:,1]=255-dx[:,:,1]
            todo.update(NormalDX=dx,Weather=read(3),Fabric=read(4),SpecularF0=read(5)[:,:,:3],WaterFilm=read(5)[:,:,3])
            for i,key in enumerate(['AO','Roughness','Metallic','Cavity']):todo[key]=orm[:,:,i]
        if prefix=='Dry':todo['DryRoughness']=orm[:,:,1]
        with ThreadPoolExecutor(max_workers=5) as pool:
            pending=[pool.submit(encode,out/(tag+'.png'),data) for tag,data in todo.items()]
            for task in pending:task.result()
        print(k,prefix or 'Drowned',flush=True)
    for f in ['Height16','Emissive','Opacity','Thickness']:
        path=old/(f+'.png')
        if path.exists():shutil.copyfile(path,out/path.name)
    fb.release()
    for t in fields+targets:t.release()
groups=['00_Body','01_Fall','02_Habit','03_Mantle']
for k in groups:atlas(k)
(dst/'Material.json').write_text(json.dumps(dict(source='Garment_R4/Maps',groups=groups,resolution=res,
    controls=['Wetness','Weathering'],corners=states,standard='unprefixed = both 1, root texture set for UE or glTF',
    shader='Bilinear in linear light for BaseColor, ORM and tangent vectors, normalize final normals',
    srgb='BaseColor only',normal='NormalDX for UE, NormalGL for glTF and Blender',
    orm='AO, perceptual roughness, metallic',Weather='silt / salt / verdigris / abrasion',
    Fabric='wetness / moss / saturated fuzz / tide',WaterFilm='specular film coverage',
    height='R4 cloth 16-bit relief retained. Skin uses the supplied normal field.',
    coordinates='R4 actual bind-space position per loop. Trim uses local shared coordinates.',gpu=context.info['GL_RENDERER']),indent=2))
