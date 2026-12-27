"""Run Material Maker 1.8's native weave_random shader through the GarmentLab offscreen adapter."""
from base import *
import moderngl as gl, numpy as np
from PIL import Image
import shutil
node=lab/'apps/MaterialMaker-1.8/material_maker_1_8_windows/nodes/weave_random.mmg'
dest=source/'SurfaceR2/Maps'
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
vec3 tailor(vec2 u){
    // Four-centimetre diamond quilting in the arming jacket, tighter plain-seam panels for the other fabrics.
    vec2 q=vec2(u.x+u.y,u.x-u.y)*4.;
    if(rib==1)q=u*vec2(8.,4.);
    if(rib==2)q=vec2(u.x*6.,u.y*3.);
    vec2 p=fract(q+.5)-.5;
    vec2 w=abs(p);
    float d=min(w.x,w.y);
    float stitch=(w.x<=w.y?p.y:p.x);
    float loop=1.-smoothstep(.21,.45,abs(fract(stitch*12.+.5)-.5));
    float thread=(1.-smoothstep(.001,.013,abs(d-.027)))*loop;
    float fill=smoothstep(.0,.32,d);
    return vec3(exp(-d*d*390.),thread,fill);
}
float yarnheight(vec2 u){
    vec3 weave=random_weave(fract(u*4.),count,vec2(.904,.951),1.,.11,.85);
    float ridge=pow(.5+.5*cos(2.*PI*u.x*12.),16.);
    float crossline=pow(.5+.5*cos(2.*PI*u.y*12.),16.);
    float bands=rib==1?max(ridge,crossline):rib==2?ridge:0.;
    vec3 l=tailor(u);return .31*(weave.x-.5)+.52*(texture(height,u).r-.5)+.108*bands-.32*l.x+.39*l.y+.30*l.z;
}
void main(){
    vec2 d=vec2(1./1024.,0.);
    vec2 q=vec2(uv.x,1.-uv.y);
    float a=yarnheight(q);
    float u=yarnheight(q-d.xy)-yarnheight(q+d.xy);
    float v=yarnheight(q-d.yx)-yarnheight(q+d.yx);
    vec3 n=normalize(vec3(2.40*u,2.40*v,1.));
    vec3 c=texture(cotton,q).rgb;
    vec3 seams=tailor(q);
    vec3 shade=dye*(.49+1.18*c)*(1.+.49*a)*(.82+.20*seams.z-.26*seams.x)+vec3(.115,.107,.09)*seams.y;
    paint=vec4(shade,1.);
    nr=vec4(.5+.5*n,1.);
    ormc=vec4(clamp(texture(ao,q).r+.20*a,.55,1.),clamp(.69+.23*texture(rough,q).r-.10*a,.59,.92),0.,1.);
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
palette=dict(Gambeson=([48.,40.],[.121,.114,.113],0),Ripstop=([44.,48.],[.127,.132,.118],1),Twill=([54.,48.],[.12,.125,.17],0),Jersey=([40.,56.],[.158,.131,.112],2))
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
