"""Run Material Maker 1.8's native weave_random shader through the GarmentLab offscreen adapter."""
import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Wardrobe20261226'))
from base import lab,prod,read,save,sha
here=Path(__file__).resolve().parent
import moderngl as gl, numpy as np
from PIL import Image
import shutil
node=lab/'apps/MaterialMaker-1.8/material_maker_1_8_windows/nodes/weave_random.mmg'
dest=Path(os.environ['DN_WORK'])/'Maps'
dest.mkdir(exist_ok=True,parents=True)
yarn=read(node)['shader_model']['global']
if isinstance(yarn,list):yarn='\n'.join(yarn)
version=(here.parent/'DrownedNunR3/linen.frag').read_text(encoding='utf-8-sig')
frag=version[:version.index('layout(location=3)')]+version[version.index('const float PI'):version.index('float noise(')]
frag=frag.replace('// INSERT_NODE',yarn)+"""
uniform sampler2D cotton;
uniform sampler2D rough;
uniform sampler2D height;
uniform sampler2D ao;
uniform vec2 count;
uniform vec3 dye;
uniform int rib;
float yarnheight(vec2 u){
    vec3 weave=random_weave(fract(u*4.),count,vec2(.904,.951),1.,.11,.85);
    float ridge=pow(.5+.5*cos(2.*PI*u.x*12.),16.);
    float crossline=pow(.5+.5*cos(2.*PI*u.y*12.),16.);
    float bands=rib==1?max(ridge,crossline):rib==2?ridge:0.;
    return .22*(weave.x-.5)+.42*(texture(height,u).r-.5)+.108*bands;
}
void main(){
    vec2 d=vec2(1./1024.,0.);
    vec2 q=vec2(uv.x,1.-uv.y);
    float a=yarnheight(q);
    float u=yarnheight(q-d.xy)-yarnheight(q+d.xy);
    float v=yarnheight(q-d.yx)-yarnheight(q+d.yx);
    vec3 n=normalize(vec3(1.54*u,1.54*v,1.));
    vec3 c=texture(cotton,q).rgb;
    paint=vec4(dye*(.54+1.14*c)*(1.+.39*a),1.);
    nr=vec4(.5+.5*n,1.);
    ormc=vec4(clamp(texture(ao,q).r+.20*a,.55,1.),clamp(.61+.27*texture(rough,q).r-.15*a,.59,.92),0.,1.);
}"""
ctx=gl.create_standalone_context(require=330)
pg=ctx.program(vertex_shader="""#version 330
out vec2 uv;
void main(){vec2 c=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=c;gl_Position=vec4(c*2.-1.,0.,1.);}""",fragment_shader=frag)
quad=ctx.vertex_array(pg,[])
targets=[ctx.texture((1024,1024),4) for _ in range(3)]
fb=ctx.framebuffer(targets);fb.use()
fab=prod/'SourceAssets/Monsters/ObeliskCourtLords/ShadowWidow/RigRobe_V3_20261220/Fab/Charcoal'
texture=[];inputs={}
for i,(k,n) in enumerate(zip(['cotton','rough','height','ao'],['BaseColor','Roughness','Displacement','AO'])):
    f=next(fab.glob('*_4K_'+n+'.jpg'))
    inputs[f.name]=sha(f)
    im=Image.open(f).convert('RGB' if not i else 'L')
    t=ctx.texture(im.size,len(im.mode),im.tobytes());t.build_mipmaps();t.use(i)
    texture.append(t);pg[k].value=i
palette=dict(
 Linen=([40.,47.],[.827,.714,.569],0),
 Wool=([35.,38.],[.138,.212,.357],1),
 Twill=([50.,42.],[.098,.155,.258],0),
 Breeches=([48.,44.],[.148,.141,.15],0),
 Scarf=([37.,40.],[.863,.794,.659],2))
if os.environ.get('AFTERNOON_SHELL')=='1':
    palette=dict(
        Linen=([28.,35.],[.701,.572,.431],0),
        Wool=([29.,32.],[.108,.140,.225],0),
        Twill=([39.,46.],[.124,.137,.183],0),
        Breeches=([38.,44.],[.147,.133,.128],0),
        Scarf=([25.,32.],[.743,.642,.516],2))
elif os.environ.get('AFTERNOON_HOOD')=='1':
    palette=dict(Wool=([47.,52.],[.15,.191,.30],0),Twill=([52.,46.],[.088,.107,.164],0))
elif os.environ.get('AFTERNOON_ATELIER')=='1':
    palette=dict(
        Linen=([27.,36.],[.731,.579,.435],0),
        Wool=([24.,29.],[.121,.149,.246],0),
        Twill=([42.,38.],[.113,.13,.199],0),
        Breeches=([32.,48.],[.177,.152,.149],0),
        Scarf=([26.,32.],[.789,.686,.546],2))
for name,(warp,tint,rib) in palette.items():
    pg['count'].value=warp;pg['dye'].value=tint;pg['rib'].value=rib
    quad.render(gl.TRIANGLES,vertices=3)
    for i,role in enumerate(['BaseColor','NormalDX','ORM']):
        im=Image.frombytes('RGB',(1024,1024),fb.read(components=3,attachment=i), 'raw','RGB',0,-1)
        im.save(dest/(name+'_'+role+'.png'))
    print(name)
shutil.copy2(node,dest/node.name)
(dest/'woven.frag').write_text(frag,encoding='utf8')
save(dest/'fabric.json',dict(node=node.as_posix(),version='1.8',sha=sha(node),inputs=inputs,recipes=palette,tile_cm=16.,normal='DirectX',metallic=0))
