"""Off-screen skinning of both original rigs with a single z-buffer and a common shadow pass."""
import sys,os,json,subprocess
from pathlib import Path
import numpy as np
from PIL import Image
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import studio as s
import currents as fx
ctx=s.ctx;gl=s.gl
home=Path(os.environ['TIDE3']);out=Path(os.environ['TIDE_REVIEW'])
def file(name):return (here/name).read_text(encoding='utf8')
phase=file('phase.glsl')
clip="""
uniform int material;
in vec3 bindP;
bool isHead(){return material==16 || (material>=4 && material<=8);}
bool clipped(float f){
 if(material==3)return false;
 if(material==7)return f>=21.;
 float t=arrival(bindP,isHead()?1.:0.);
 if(material==5)t-=.7;
 if(material==8||material==6)t-=.1;
 float margin=isHead()?1.3:mix(2.25,1.,smoothstep(57.,98.,bindP.z));
 return material<10? f>=t+.22:f<t-margin;
}
"""
v=s.file('skin.vert').replace('void main(){',phase+file('fold.glsl')+'''
uniform float frame;
uniform int material;
out vec3 bindP;
void main(){
 bindP=restPos;
''').replace('position=vec4(restPos,','position=vec4(restPos+fold(restPos,material,frame),')
frag=s.file('studio.frag').replace('uniform int material;',phase+clip+file('appearance.glsl')).replace('void main(){','void main(){if(clipped(frame))discard;')
frag=frag.replace('  c*=1.14','''  float settle=smoothstep(1.,39.,frame);
  float collapse=smoothstep(94.,113.,frame);
  float shore=.66-.17*settle;
  float line=uv.y-shore+.009*sin(uv.x*13.+frame*.15)*(1.-settle);
  c=mix(c, mix(vec3(.008,.044,.16),vec3(.001,.47,.81),exp(-4.*abs(line))),.9*settle);
  c+=vec3(.38,.84,1.)*g2(line/(.009+.005*collapse))*(.82*settle+1.3*collapse);
  c*=1.-.74*collapse*smoothstep(.03,.22,abs(line));
  c*=1.14''').replace('}else N=shape_normal(N);','''}else if(material==16) {
    dye*=vec3(1.04,1.,1.01); N=normalize(mix(N,shape_normal(N),.37));
    steel=0.;r=.58;ao=1.;
 }else N=shape_normal(N);''').replace(' final=vec4(display(col),1.);',''' if(material==16)col+=dye*.25;
 col=accent(col,N,grazing);
 final=vec4(display(col),1.);''')
frag=frag.replace('in vec3 position;','').replace('uniform float frame;', 'in vec3 position;\nuniform float frame;')
depth=ctx.program(vertex_shader=v,fragment_shader='#version 330\nuniform float frame;\n'+phase+clip+'void main(){if(clipped(frame))discard;}')
main=ctx.program(vertex_shader=v,fragment_shader=frag)
s.depth=depth;s.main=main
s.matwrite(depth['vp'],s.lightVP);s.matwrite(main['lightvp'],s.lightVP)
for prog in [main,depth]:prog['rig']=0;prog['carrier']=len(s.bones)
main['shadow']=1
for name,slot in [('colour',2),('bumps',3),('orm',4)]:main[name]=slot
main['key']=tuple(s.sun)
s.meshes.clear()
for src,offset in [(s.clothes/'Game/Traveler.json',0),(s.day/'Game/Hood.json',4),(home/'Game/TideArmor.json',10),(Path(os.environ['AF_HEADS'])/'Game/WhiteDragonHead.json',16)]:
 if s.read(src,offset)!=s.bones:raise ValueError(str(src))
head=Path(os.environ['AF_HEADS'])/'Game';armor=Path(os.environ['DRAGON'])/'Game'
for j,m in enumerate(['Cloth','Findings','Trims','Keratin','Hide','Calfskin']):
 s.materials[j+10]=[s.texture(armor/(m+'_'+k+'.png'))for k in ['BaseColor','NormalDX','ORM']]
s.materials[16]=[s.texture(head/('WhiteDragon_'+k+'.png'))for k in ['BaseColor','NormalGL','MR']]
s.meshes.sort(key=lambda a:a[0]==8)
V=ctx.program(vertex_shader=file('current.vert'),fragment_shader=file('current.frag'))
buf=ctx.buffer(reserve=4000000,dynamic=True)
stream=ctx.vertex_array(V,[(buf,'3f 4f','p','rgba')])
fullscreen='''#version 330
out vec2 coord;
void main(){coord=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(coord*2.-1.,0.,1.);}'''
post=ctx.program(vertex_shader=fullscreen,fragment_shader=file('glow.frag'))
floor=s.file('ground.frag').replace('uniform vec3 camera','uniform float frame;\nuniform vec3 camera').replace(' c-=.046*q.x*q.x;',"""
 float halo=exp(-dot(q*vec2(1.78,1.31),q*vec2(1.78,1.31)));
 c=c*vec3(.58,.74,.87)+vec3(.006,.035,.044)*halo;
 c-=.041*q.x*q.x;
 float radius=length(p.xy-toeA.xy);
 float t=max(0.,frame-137.)/30.;
 float crest=radius-5.-48.*pow(t,.78);
 float wave=sin(crest*1.06+sin(atan(p.x,p.y)*7.)*.41);
 float damp=smoothstep(0.,.14,t)*(1.-smoothstep(.29,1.07,t));
 float fade=damp*exp(-.009*crest*crest);
 c+=vec3(.076,.39,.51)*fade*(.23+.31*wave+.69*pow(max(wave,0.),9.));
 c+=vec3(.0,.037,.061)*exp(-.00045*dot(p.xy,p.xy))*exp(-.0014*pow(abs(frame-102.),2.));
 """)
s.ground=ctx.program(vertex_shader=fullscreen.replace('coord','screenUV').replace('gl_Position=vec4(screenUV*2.-1.,0.,1.)','screenUV=screenUV*2.-1.;gl_Position=vec4(screenUV,.9999,1.)'),fragment_shader=floor)
s.quad=ctx.vertex_array(s.ground,[])
s.matwrite(s.ground['lightvp'],s.lightVP)
s.ground['shadow']=1
quad=ctx.vertex_array(post,[])
blur=ctx.program(vertex_shader=fullscreen,fragment_shader=file('blur.frag'))
filterquad=ctx.vertex_array(blur,[])
def canvas(w,h):
 global screen,scene,finish,wid,hei,kernels
 kernels=[ctx.framebuffer([ctx.texture((w//2,h//2),4,dtype='f2')])for _ in range(4)]
 for q in kernels:q.color_attachments[0].repeat_x=q.color_attachments[0].repeat_y=False
 wid=w;hei=h
 screen=ctx.framebuffer([ctx.renderbuffer((w,h),4,samples=4,dtype='f2')],ctx.depth_renderbuffer((w,h),samples=4))
 scene=ctx.framebuffer([ctx.texture((w,h),4,dtype='f2')])
 scene.color_attachments[0].repeat_x=scene.color_attachments[0].repeat_y=False
 finish=ctx.simple_framebuffer((w,h),components=4)
def render(f,angle=-6,up=5,span=227,center=(-4,3,99)):
 k=min(168,f)
 P=fx.P[k]
 s.lens(angle,up,span,wid/hei,center)
 cam=s.direction(angle,up)
 VP,r,t=s.matrix(cam,center,span*wid/hei,span)
 s.matwrite(V['vp'],VP)
 s.rig.write(np.concatenate([fx.T[k],fx.load[k,None]]).astype('f').tobytes());s.rig.use(0)
 for prog in (depth,main):prog['frame']=float(f)
 for key,point in [('tip',fx.tip[k]),('eye',fx.eye[k]),('pin',fx.pin[k]),('boat',fx.boat[k])]:
  if key in main:main[key]=tuple(point)
 parts=[entry for entry in s.meshes if fx.visible(entry[0],f)]
 s.caster.use();s.caster.clear(depth=1.);ctx.enable_only(gl.DEPTH_TEST)
 for m,a,b in parts:
  if m!=8 and m!=6:depth['material']=int(m);b.render()
 screen.use();screen.clear(.03,.06,.12,1.,depth=1.);s.shadow.use(1)
 for part,key in [('l','toeA'),('r','toeB')]:
  foot=P[s.bones.index('foot_'+part)];ball=P[s.bones.index('ball_'+part)]
  s.ground[key]=tuple(np.r_[.35*foot[:2]+.65*ball[:2],ball[2]])
 s.ground['frame']=float(f)
 s.quad.render(vertices=3)
 for m,a,b in parts:
  for i,img in enumerate(s.materials.get(m,s.materials[4])):img.use(i+2)
  main['material']=int(m)
  if m==8:
   ctx.enable(gl.BLEND);ctx.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
  a.render()
 geom=fx.geometry(f)
 if len(geom):
  screen.depth_mask=False
  ctx.enable(gl.BLEND);ctx.blend_func=gl.SRC_ALPHA,gl.ONE
  buf.write(geom.tobytes());stream.render(vertices=len(geom))
  screen.depth_mask=True
 ctx.copy_framebuffer(scene,screen)
 ctx.enable_only(0)
 prev=scene
 for j,target in enumerate(kernels):
  target.use();prev.color_attachments[0].use(0)
  step=(1.04 if j<2 else 4.2)/700.
  blur['threshold']=j==0;blur['axis']=(step*hei/wid,0.) if j%2==0 else (0.,step)
  filterquad.render(vertices=3);prev=target
 finish.use();scene.color_attachments[0].use(0)
 kernels[1].color_attachments[0].use(1);kernels[3].color_attachments[0].use(2)
 post['film']=0;post['glowNear']=1;post['glowFar']=2;quad.render(vertices=3)
 return finish.read(components=3,alignment=1)
def save(rgb,name):
 Image.frombytes('RGB',(wid,hei),rgb,'raw','RGB',0,-1).save(out/(name+'.png'),compress_level=3)
if __name__=='__main__':
 args=sys.argv[1:]
 if args[0]=='sample':
  canvas(504,700)
  for k in map(int,args[1:]):save(render(k),f'pose{k}')
 else:
  from produce import films
  films(sys.modules[__name__],args)
