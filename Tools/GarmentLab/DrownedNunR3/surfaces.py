"""Offscreen texture production from the project's original Fab scans and the R2 layout."""
from pathlib import Path
import json,hashlib
from PIL import Image
import numpy as np,moderngl as gl
from layout import *
ctx=gl.create_standalone_context(require=330)
mm=Path(os.environ['GARMENTLAB'])/'apps/MaterialMaker-1.8/material_maker_1_8_windows/nodes/weave_random.mmg'
yarn=json.loads(mm.read_text(encoding='utf8'))['shader_model']['global']
if isinstance(yarn,list):yarn='\n'.join(yarn)
fragment=Path(__file__).with_name('linen.frag').read_text('utf8').replace('// INSERT_NODE',yarn)
pg=ctx.program(vertex_shader="""#version 330
out vec2 uv;
void main(){vec2 c=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=c;gl_Position=vec4(c*2.-1.,0.,1.);}
""",fragment_shader=fragment)
quad=ctx.vertex_array(pg,[])
names=['BaseColor','Normal','AO','Roughness','Displacement','Cavity']
metadata={};inputs={}
for role in ['Midnight','Charcoal']:
    inputs[role]=[]
    for suffix in names:
        source=next((FAB/role).glob('*_4K_'+suffix+'.jpg'))
        mode='RGB' if suffix in ['Normal','BaseColor'] else 'L'
        pixels=Image.open(source).convert(mode)
        tex=ctx.texture(pixels.size,len(mode),pixels.tobytes('raw',mode,0,-1))
        tex.build_mipmaps()
        tex.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
        inputs[role].append(tex)
        metadata[role+'/'+source.name]=hashlib.sha256(source.read_bytes()).hexdigest()
for i,label in enumerate(['diffuseTex','normalTex','occlusionTex','roughTex','heightTex','cavityTex']):
    pg[label].value=i
targs=[ctx.texture((RES,RES),4) for _ in range(6)]+[ctx.texture((RES,RES),1,dtype='f4')]
fb=ctx.framebuffer(targs)
stats={}
hit=ctx.program(vertex_shader="""#version 330
in vec3 attr;out float occ;
void main(){gl_Position=vec4(attr.xy*2.-1.,0.,1.);occ=attr.z;}
""",fragment_shader="""#version 330
in float occ;out float a;
void main(){a=occ;}
""")
contact=ctx.texture((RES,RES),1)
contact_fb=ctx.framebuffer([contact])
fields=np.load(A/'ContactFields.npz') if (A/'ContactFields.npz').exists() else None
pg['contactField'].value=6
project=ctx.program(vertex_shader="""#version 330
in vec2 coord;in vec4 sculpt;out vec4 sampleHi;
void main(){gl_Position=vec4(coord*2.-1.,0.,1.);sampleHi=sculpt;}
""",fragment_shader="""#version 330
in vec4 sampleHi;out vec4 val;
void main(){val=sampleHi;}
""")
normalfield=ctx.texture((RES,RES),4,dtype='f2')
nfb=ctx.framebuffer([normalfield]);pg['sculptField'].value=7
for group in groups:
    folder=P/group;folder.mkdir(exist_ok=True)
    contact_fb.use();ctx.viewport=(0,0,RES,RES);contact_fb.clear(1.,1.,1.,1.)
    if fields:
        buf=ctx.buffer(fields[group].tobytes())
        triangles=ctx.vertex_array(hit,[(buf,'3f','attr')])
        triangles.render(mode=gl.TRIANGLES)
        triangles.release();buf.release()
    nfb.use();ctx.viewport=(0,0,RES,RES);nfb.clear(0.,0.,1.,0.)
    for piece,entry in tiles.items():
        file=A/('bake_'+piece+'.npz')
        if entry[0]!=group or not file.is_file():continue
        with np.load(file) as fields_hi:
            vbo=ctx.buffer(fields_hi['x'].tobytes());ibo=ctx.buffer(fields_hi['tri'].tobytes())
        mesh=ctx.vertex_array(project,[(vbo,'2f 4f','coord','sculpt')],ibo)
        mesh.render(mode=gl.TRIANGLES)
        mesh.release();vbo.release();ibo.release()
    normalfield.use(7)
    contact.use(6)
    fb.use();fb.clear()
    pixels=0
    for idx,(name,g,(x,y,w,h),kind,metric,pad) in enumerate(table):
        if g!=group:continue
        pixels+=(w-2*pad-1)*(h-2*pad-1)
        for i,t in enumerate(inputs['Charcoal' if kind in (0,2,3,8,10) else 'Midnight']):t.use(i)
        ctx.viewport=(x,RES-y-h,w,h)
        for key,val in dict(span=metric,texels=(float(w),float(h)),pad=float(pad),kind=kind,seed=idx*.732+3.61).items():
            pg[key].value=val
        quad.render(mode=gl.TRIANGLES,vertices=3)
    def save(tag,data):
        dest=folder/(tag+'.png')
        Image.fromarray(np.ascontiguousarray(data)).save(dest,compress_level=2)
    def get(i):
        return np.frombuffer(fb.read(components=4,attachment=i,alignment=1),dtype=np.uint8).reshape(RES,RES,4)[::-1]
    def rgb(i,tag):
        save(tag,get(i)[:,:,:3])
    rgb(0,'BaseColor');rgb(1,'NormalGL')
    dx=get(1)[:,:,:3].copy();dx[:,:,1]=255-dx[:,:,1];save('NormalDX',dx);del dx
    data=get(2)
    save('ORM',data[:,:,:3])
    for i,key in enumerate(['AO','Roughness','Metallic','Cavity']):save(key,data[:,:,i])
    save('Fabric',get(3))
    save('DryBaseColor',get(4)[:,:,:3]);save('DryRoughness',get(4)[:,:,3])
    rgb(5,'SpecularF0');save('Thickness',get(5)[:,:,3])
    height=np.frombuffer(fb.read(components=1,attachment=6,dtype='f4',alignment=1),dtype=np.float32).reshape(RES,RES)[::-1]
    save('Height16',np.rint(65535*height).astype('uint16'))
    # Hard fraying is built as geometry. Fabrics have no light source.
    for tag,code in [('Opacity',255),('Emissive',0)]:save(tag,np.full((RES,RES),code,dtype=np.uint8))
    stats[group]=dict(rectangular_islands_px=pixels,reserved_pct=round(100*pixels/RES**2,3))
    print('Saved',group,stats[group],flush=True)
(P/'sources.json').write_text(json.dumps(dict(resolution=RES,files=metadata,scan_root='ArtProduction/SourceAssets/Monsters/ObeliskCourtLords/ShadowWidow/RigRobe_V3_20261220/Fab',node=mm.name,node_sha=hashlib.sha256(mm.read_bytes()).hexdigest(),spacing='nominal 1m per 4K scan, ivory re-dye',atlas=table,areas=stats,
    description='Analytic panel rectangles with edge padding. Small trim sheets intentionally shared. Percentages refer to assigned rectangle interiors, not measured texel coverage.',
    seam_occlusion='24 rays per vertex, 36 mm' if fields else 'first pass',fabric='moisture/moss/fuzz/tide',linear='all except base color, dry color and emissive',normal='NormalGL +Y and NormalDX -Y',gpu=ctx.info['GL_RENDERER']),indent=2))
