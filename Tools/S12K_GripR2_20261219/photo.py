"""Standalone concept lookdev on a copy of the existing project mesh. No game exports."""
import bpy as b,math,os,sys
from mathutils import Vector, Matrix
from pathlib import Path
from math import sin,cos,pi
T=Path(__file__).resolve().parent;P=T.parents[1]
F=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
review=F.parent/'ArtReviews'/T.name/'Photo02'
out=F/'SourceAssets/Weapons'/T.name/'Photo02'
b.ops.wm.open_mainfile(filepath=str(P/'SourceAssets/Saiga12KClosure20261018/Authoring/Saiga12K_ClosedShell.blend'))
sc=b.context.scene;ob=b.data.objects['Saiga12K_SurfaceRebuilt']
sc.render.engine='CYCLES';sc.cycles.samples=72;sc.cycles.max_bounces=4;sc.cycles.use_denoising=True
sc.render.image_settings.file_format='PNG';sc.render.resolution_percentage=100
b.context.preferences.filepaths.save_version=0
gpu=b.context.preferences.addons['cycles'].preferences
gpu.compute_device_type='OPTIX';gpu.refresh_devices()
for d in gpu.devices:d.use=d.type=='OPTIX'
if any(d.use for d in gpu.devices):sc.cycles.device='GPU'
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=.22
sc.render.film_transparent=False
world=b.data.worlds.new('Softbox studio');sc.world=world;world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.52,.59,.69,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.58
coll=b.data.collections.new('S12K - design study 01');sc.collection.children.link(coll)
def move(o):
 for c in list(o.users_collection):c.objects.unlink(o)
 coll.objects.link(o)

import random,sys
random.seed(49)
for d in [review,out]:d.mkdir(exist_ok=True,parents=True)
low='--proof' in sys.argv
if low:sc.cycles.samples=12
sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.0095
sc.cycles.max_bounces=5;sc.cycles.diffuse_bounces=3;sc.cycles.glossy_bounces=3;sc.cycles.sample_clamp_indirect=3.5
sc.render.image_settings.color_depth='8';sc.render.resolution_percentage=100
sc.render.use_compositing=False;sc.render.use_sequencer=False
sc.render.filter_size=.98
sc.view_settings.look='AgX - Medium High Contrast'
envdir=Path(b.utils.system_resource("DATAFILES"))/"studiolights/world"
world.node_tree.nodes['Background'].inputs[1].default_value=.17
n=world.node_tree.nodes.new('ShaderNodeTexEnvironment')
n.image=b.data.images.load(str(envdir/'interior.exr'))
world.node_tree.links.new(n.outputs[0],world.node_tree.nodes['Background'].inputs[0])
src=P/'SourceAssets/Saiga12KClosure20261018/Textures'
lib=P/'SourceAssets/ArcaneWorkbenchV6_20261107/Input/UE_Textures'
def inp(node,k,val):
 if isinstance(val,b.types.NodeSocket):nt.links.new(val,node.inputs[k])
 else:node.inputs[k].default_value=val
def N(tag,**inputs):
 x=nt.nodes.new('ShaderNode'+tag)
 for k,v in inputs.items():inp(x,k,v)
 return x
def mathop(op,a,c,clamp=False):
 n=N('Math');n.operation=op;n.use_clamp=clamp;inp(n,0,a);inp(n,1,c);return n.outputs[0]
def mul(a,c):return mathop('MULTIPLY',a,c)
def add(a,c):return mathop('ADD',a,c)
def lerp(a,c,w):
 n=N('MixRGB');inp(n,0,w);inp(n,1,a);inp(n,2,c);return n.outputs[0]
def vop(op,x,y):
 n=N('VectorMath');n.operation=op;inp(n,0,x);inp(n,1,y);return n.outputs[0]
def vecscale(x,s):return vop('MULTIPLY',x,s)
def clamp(x):return mathop('ADD',x,0.,True)
def remap(x,a,bv,low=0.,high=1.):return add(mul(clamp(mul(add(x,-a),1/(bv-a))),high-low),low)
def noise(co,size,detail=4.,rough=.62,distortion=0.):
 n=N('TexNoise',Vector=co,Scale=size,Detail=detail,Roughness=rough,Distortion=distortion);return n.outputs[0]
def tex(name,co=None,colour=False):
 n=N('TexImage');n.image=b.data.images.load(str(name),check_existing=True)
 if not colour:n.image.colorspace_settings.name='Non-Color'
 if co is not None:inp(n,'Vector',co)
 return n.outputs[0]
def begin(name):
 global nt,bs,tc
 m=b.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;bs=nt.nodes.get('Principled BSDF');tc=N('TexCoord')
 return m
def shade(name,base,metal,rough,grain,freq,gun=False,wear=.6):
 m=begin(name)
 co=tc.outputs['Object']
 cloud=noise(co,.57,5,.74,.4)
 freckles=noise(co,5.5,2.8,.72)
 grit=noise(co,freq*(.63 if metal>.4 else .45),2.3,.68)
 streak=noise(vecscale(co,(1.,.06,1.3)),7.,2.4,.61,.14)
 fine=noise(vecscale(co,(1.,.25,1.)),29.,2,.65)
 haze=noise(co,.14,5,.61,.8)
 # Broken intersecting hairline scuffs, independently masked across each part.
 def marks(axis,seed):
  v=vecscale(vop('ADD',co,(seed,-2*seed,0)),axis)
  vtx=N('TexVoronoi',Vector=v,Scale=2.)
  vtx.feature='DISTANCE_TO_EDGE'
  return mul(remap(vtx.outputs[0],.019,0.),remap(noise(co,1.12,3),.54,.655))
 scr=add(marks((1.,.096,.71),0.),mul(marks((1.,.39,.087),1.3),.52))
 scuff=mul(remap(streak,.63,.785),remap(cloud,.46,.65))
 normals=None;edge=0.;dirt=0.;ao=1.
 if gun:
  uv=N('UVMap');uv.uv_map='UV0'
  mask=N('SeparateColor',Color=tex(src/'T_Saiga12K_gun_Mask.png',uv.outputs[0]))
  edge=mask.outputs[0];dirt=mask.outputs[1];ao=mask.outputs[2]
  normals=N('NormalMap',Strength=.84,Color=tex(src/'T_Saiga12K_gun_N.png',uv.outputs[0])).outputs[0]
 else:
  edge=remap(N('NewGeometry').outputs['Pointiness'],.525,.626)
 exposed=mul(wear,clamp(add(mul(edge,remap(add(freckles,cloud),.66,1.2,.10,1.6)),add(mul(scr,.77),mul(scuff,.24)))))
 tone=mul(mul(remap(haze,.24,.72,.71,1.23),remap(cloud,.22,.78,.75,1.26)),mul(remap(ao,0.,1.,.52,1.),remap(dirt,.0,.9,1.,.32)))
 basecol=vecscale(base,(1.,1.,1.))
 col=vecscale(basecol,N('CombineXYZ',X=tone,Y=tone,Z=tone).outputs[0])
 worn=(.44,.427,.391,1) if metal>.5 else (.132,.115,.093,1.)
 col=lerp(col,worn,exposed)
 dust=mul(remap(add(mul(freckles,.75),mul(cloud,.45)),.71,.85),mul(dirt,.66))
 col=lerp(col,(.118,.084,.051,1),dust)
 inp(bs,'Base Color',col);inp(bs,'Metallic',metal)
 r=add(rough,add(mul(add(cloud,-.5),.26),mul(add(grit,-.5),.60)))
 r=add(r,add(mul(add(streak,-.5),.155 if metal>.5 else .052),add(mul(dirt,.24),mul(exposed,-.13))))
 inp(bs,'Roughness',clamp(r))
 b0=N('Bump',Height=add(add(mul(grit,.69),mul(fine,.16)),mul(scr,-.21)),Strength=grain,Distance=.083 if metal<.5 else .052)
 if normals is not None:inp(b0,'Normal',normals)
 if not gun:
  bv=N('Bevel',Radius=.026);bv.samples=3;inp(bv,'Normal',b0.outputs[0]);normals=bv.outputs[0]
 else:normals=b0.outputs[0]
 inp(bs,'Normal',normals)
 return m
def flat(name,col,mt,rr):
 m=begin(name);inp(bs,'Base Color',(*col,1));inp(bs,'Roughness',rr);inp(bs,'Metallic',mt);return m
# Local fits use the same materials, but no unrelated UV normal map.
sets={'steel':((.054,.058,.063),.76,.386,.096,34.,.72),'blued':((.025,.030,.036),.78,.361,.091,28.,.78),
      'iron':((.132,.131,.124),.84,.348,.082,43.,.74),'poly':((.016,.017,.017),.045,.433,.44,24.,.395),
      'pad':((.012,.013,.014),.012,.49,.52,14,.28),'rubber':((.009,.01,.009),.01,.64,.246,17.,.091),
      'mag':((.021,.023,.023),.045,.426,.428,26.,.53)}
def coating(key,gun=False):
 data=sets[key];return shade(('Body | ' if gun else 'Details | ')+key,*data[:5],gun=gun,wear=data[-1])
materials={k:coating(k,True) for k in sets}
steel=coating('steel');dark=coating('blued');grey=coating('iron');rubber=coating('rubber');pad=coating('pad');poly=coating('poly')
black=flat('Blackened recess',(.002,.002,.002),0,.68);black.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.03
ink=flat('Faded pale grey stamp',(.39,.373,.322),.6,.45)
amber=flat('Faded red enamel',(.34,.011,.004),.25,.38)
brass=shade('Oxidised brass',(.385,.207,.055),.93,.31,.046,36.,False,.27)
for i,m in enumerate(list(ob.data.materials)):
 key=m.name[9:]
 role={'Body':'steel','Stock':'poly','StockPad':'rubber','Fasteners':'iron','Barrel':'blued','GasTube':'steel','ReceiverCover':'blued','ReceiverInterior':'blued','Bolt':'iron','Handguard':'poly','MagRelease':'steel','Magazine':'mag','RearGrip':'pad','Safety':'blued','Trigger':'iron'}.get(key,'steel')
 ob.data.materials[i]=ink if key=='LaserMark' else materials[role]
ob.data.uv_layers.active_index=0
# Subdue remnants of the earlier game markings before dressing the receiver.
ob.data.materials[17]=materials['steel']

def finish(o,m,rad=0):
 move(o);o.data.materials.append(m)
 if rad:
  md=o.modifiers.new('Rolled edges','BEVEL');md.width=rad;md.segments=4;md.limit_method='ANGLE';md.harden_normals=True
  o.modifiers.new('Surface','WEIGHTED_NORMAL')
 return o
def box(name,pt,dims,m,r=0,tilt=0):
 b.ops.mesh.primitive_cube_add(size=1,location=pt);o=b.context.object;o.name=name
 o.data.transform(Matrix.Diagonal((*dims,1)));o.rotation_euler.x=tilt
 return finish(o,m,r)
def cyl(pt,r,height,m,axis='x',count=48,rad=.015):
 b.ops.mesh.primitive_cylinder_add(vertices=count,radius=r,depth=height,location=pt,rotation=(0,pi/2,0) if axis=='x' else (pi/2,0,0))
 o=b.context.object;o.name='Ferrule' if axis=='y' else 'Stud'
 for p in o.data.polygons:p.use_smooth=len(p.vertices)==4
 return finish(o,m,rad)
def panel(name,x,outline,depth,m,r=.04):
 verts=[(x+z,y,h) for z in [-depth/2,depth/2]for y,h in outline];n=len(outline)
 faces=[list(reversed(range(n))),list(range(n,2*n))]+[[i,(i+1)%n,(i+1)%n+n,i+n]for i in range(n)]
 mesh=b.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
 o=b.data.objects.new(name,mesh);coll.objects.link(o)
 import bmesh
 bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
 return finish(o,m,r)
def pin(x,y,z,r=.30):
 cyl((x,y,z),r,.105,dark);cyl((x+.068,y,z),r*.79,.06,grey,rad=.018);cyl((x+.104,y,z),r*.39,.015,black,count=6,rad=.005)
def label(text,pt,size,m,font='consola',angle=0):
 cu=b.data.curves.new('Graphic','FONT');cu.body=text;cu.size=size;cu.extrude=.002;cu.align_y='CENTER';cu.space_character=1.06
 cu.font=b.data.fonts.load('C:/Windows/Fonts/'+font+'.ttf',check_existing=True)
 o=b.data.objects.new(text,cu);coll.objects.link(o);o.location=pt;o.rotation_mode='QUATERNION'
 o.rotation_quaternion=(Matrix.Rotation(angle,3,'X')@Matrix(((0,0,1),(1,0,0),(0,1,0)))).to_quaternion()
 cu.materials.append(m);return o

def mark(text,x,y,z,size,m=ink,font='consola',angle=0):
 o=label(text,(x,y,z),size,m,font)
 o.rotation_quaternion=(Matrix.Rotation(angle,3,'X')@Matrix(((0,0,-1),(-1,0,0),(0,1,0)))).to_quaternion()
 return o
def pin2(y,z,rad=.26,shade=steel,slot=False,xx=None):
 if xx is None:
  hit,p,_,_=ob.ray_cast(Vector((-10,y,z)),Vector((1,0,0)))
  if not hit:return
  xx=p[0]
 x=xx
 cyl((x-.004,y,z),rad,.064,dark,rad=.013)
 cyl((x-.034,y,z),rad*.821,.088,shade,rad=.032)
 if slot:
  cyl((x-.08,y,z),rad*.394,.012,black,count=6,rad=.004)
def seam(coords,r,m,base="Seam",smooth=True):
 path=b.data.curves.new(base,'CURVE');path.dimensions='3D';path.bevel_depth=r;path.bevel_resolution=3
 sp=path.splines.new('POLY');sp.points.add(len(coords)-1)
 for p,pt in zip(sp.points,coords):p.co=(*pt,1)
 path.materials.append(m);oo=b.data.objects.new(base,path);coll.objects.link(oo);return oo
# Rounded and blued stamped receiver ribs, thin wear at the lip, small recessed maker's marks.
for j in [-6.07,-2.92,.18,3.27,6.4]:
 pts=[(.08+1.201*cos(pi*i/52),j,6.974+1.051*sin(pi*i/52)) for i in range(53)]
 pts=[(1.254,j,6.52)]+pts+[(-1.09,j,6.59)]
 seam(pts,.092,dark,'Pressed edge')
for j in [-16.06,-15.74]:
 seam([(.08+1.201*cos(pi*i/44),j,6.99+1.06*sin(pi*i/44))for i in range(45)],.059,dark)
seam([(-1.167,.41,4.642),(-1.173,6.54,4.642),(-1.17,7.34,4.779)],.031,dark)
for y,z in [(4.75,1.73)]:
 pin2(y,z,.181,dark,False)
pin2(-17.85,4.32,.342,dark,True,-1.29)
pin2(2.3,3.24,.32,steel,False,-1.56)
mark('S12K',-1.166,-8.30,3.852,.838,ink,'arialbd')
mark('12GA   18-06314',-1.178,-8.35,3.115,.343,ink)
mark('12/76',-1.152,-8.47,2.54,.332,ink)
mark('S',-1.149,-7.828,2.15,.335,ink)
mark('F',-1.15,-7.784,1.64,.36,ink)
cyl((-1.148,-8.443,1.61),.112,.04,amber,rad=.013)
# Steel-on-steel bright arc in the selector finish.
for jj in range(13):
 off=random.uniform(-.023,.023);rc=.004+.003*random.random()
 seam([(-1.131,-7.098+off+.12*t*t,2.05+.53*t) for t in [random.random()*.09+.078*i for i in range(10)]],rc,steel if jj%3 else grey)
for i in range(7):
 box('Fine grip serration',(-1.455,-6.21+i*.18,2.788+.063*i),(.094,.065,.521),steel,.026,.14)
# Restrained fins and end cap details; the fore-end remains the donor shape.
for j in range(6):
 y=-26.1-j*1.755
 box('Inset shadow',(-1.058,y,3.78),(.053,.30,1.68),black,.022,.375)
for i in range(17):
 y=-35.4+i*.88
 seam([(-1.291,y,2.47),(-1.225,y,1.98),(-1.04,y,1.54),(-.83,y,1.285),(-.49,y,1.14)],.034,poly)
for j in (19.13,19.42,39.55):
 seam([(-1.272,-j,5.79),(-1.317,-j,4.32),(-1.317,-j,2.93),(-1.241,-j,2.1),(-1.075,-j,1.623),(-.7,-j,1.246),(.09,-j,1.10),(1.02,-j,1.246)],.068,poly)
for y in [-38.5,-22.31]:pin2(y,3.87,.194,dark,True)
# Real depth on the polished muzzle rim, with a fully dark bore.
for j,r,l,m in [(41.43,1.254,1.62,dark),(42.43,1.182,.123,steel),(54.4,1.24,.25,dark),(54.64,1.206,.143,grey),(56.88,1.223,4.31,dark),(59.2,1.29,.45,steel)]:
 cyl((.08,-j,3.953),r,l,dark,'y',96,.035)
for j in range(16):cyl((.08,-55.03-j*.214,3.953),1.24,.128,dark,'y',96,.029)
cyl((.08,-59.465,3.953),1.024,.12,black,'y',96,.018)
b.ops.mesh.primitive_torus_add(major_segments=96,minor_segments=16,major_radius=1.151,minor_radius=.126,location=(.08,-59.491,3.953),rotation=(pi/2,0,0))
finish(b.context.object,steel)
# Slim rubber stock pad and textured, stitched slip-on cheek rest.
box('Stock cuff',(.08,30,-.14),(2.38,.29,9.34),dark,.126)
box('Butt rubber',(.08,30.65,-.144),(2.38,1.19,9.42),rubber,.40)
for j in range(17):box('Pad ridges',(-1.063,30.58,-4.05+j*.486),(.155,.802,.176),pad,.062,.12)
for j in range(2):
 pin2(28.9,(-2.84,2.94)[j],.255,dark,True)
# D-ring and stock loop in gunmetal.
pin2(26.37,-2.55,.62,dark,False)
cyl((-.989,26.37,-2.55),.399,.089,black,rad=.019)
cyl((-1.06,26.37,-2.55),.307,.142,steel,rad=.049)
for y in [26.08,26.68]:cyl((-1.21,y,-2.57),.195,.238,steel,rad=.034)
seam([(-1.32,26.15,-2.57),(-1.41,25.82,-2.66),(-1.42,25.53,-2.92),(-1.4,25.45,-3.67),(-1.35,25.68,-3.98),(-1.33,27.12,-3.98),(-1.34,27.43,-3.73),(-1.33,27.40,-3.11),(-1.32,27.,-2.84),(-1.32,26.67,-2.56)],.116,grey)
# Subtle composite magazine embossing. Small marking in worn white.
mark('12 / 76',-1.071,-12.61,-2.74,.376,ink,'consola',.033)

# Recessed shadow surfaces under the lip and a narrow actuator highlight.
box('Deep oxide',(-.97,-6.73,5.64),(.304,4.21,2.17),dark,.076)
box('Rail shadow',(-1.08,-6.37,5.64),(.187,4.92,1.124),steel,.055)
box('Lip highlight',(-1.02,-8.24,6.478),(.105,6.01,.087),steel,.035)
for i in range(11):
 box('Bolt grain',(-.832,-10.94-i*.33,5.53),(.024,.018,1.08),dark,.009,-.117)
for j in range(5):
 cyl((-1.18,5.04+.002*j,3.894),.24-.022*j,.034,dark,rad=.012)
# Fine broken silver scuffs around corners and the long contact track.
wear=flat('Burnished nick',(.192,.198,.184),.87,.318)
for j in range(178):
 y=random.uniform(-17.72,6.85)
 z=random.choice([1.38,4.592,1.47,4.51,3.8,2.01])+random.gauss(0,.132)
 if -11.95<y<-7.2 and z>1.61:continue
 x0=-1.126
 ok,v,normal,_=ob.ray_cast(Vector((-10,y,z)),Vector((1,0,0)))
 if not ok or v.x>-.96 or v.x<-1.26:continue
 pts=[];L=random.uniform(.029,.306);dz=random.uniform(-.34,.34)
 for a in range(4):
  u=y+L*a*.333;vz=z+(u-y)*dz+random.uniform(-.006,.006)
  ok,pt,nn,_=ob.ray_cast(Vector((-10,u,vz)),Vector((1,0,0)))
  if ok and abs(v.x-pt.x)<.06:pts.append((pt.x-.003,u,vz))
 if len(pts)>=2:seam(pts,random.uniform(.002,.009),wear if j%3 else dark,'Contact scuff')
# Cross-hatched overmould on the pistol grip, set into the original outline.
knurl=begin('Knurled inlay')
geo=tc.outputs['Object']
x=N('SeparateXYZ',Vector=geo)
def stripe(s):
 arg=add(mul(x.outputs['Y'],31.),mul(x.outputs['Z'],s))
 return mathop('SINE',arg,0)
height=mul(stripe(21.),stripe(-19.5))
inp(bs,'Base Color',(.011,.012,.013,1));inp(bs,'Roughness',.56)
bump=N('Bump',Strength=.56,Distance=.072,Height=add(height,mul(noise(geo,18.),.64)))
inp(bs,'Normal',bump.outputs[0])
panel('Grip inset rim',-.982,[(2.30,-2.17),(4.97,-1.94),(6.99,-7.58),(6.51,-8.17),(4.53,-8.47),(4.02,-7.97)],.239,poly,.112)
panel('Grip lattice',-1.105,[(2.57,-2.44),(4.72,-2.22),(6.69,-7.52),(6.39,-7.91),(4.69,-8.15),(4.29,-7.88)],.098,knurl,.047)
pin2(3.84,-3.18,.255,dark,True,-1.154)
pin2(5.58,-7.26,.238,dark,True,-1.154)
# Add a pair of discreet tactile ribs at the rear of the fore-end.
for i in range(4):
 y=-20.13-i*.285
 seam([(-1.13,y,6.38),(-1.247,y,5.94),(-1.308,y,5.04),(-1.32,y,3.14),(-1.238,y,2.27),(-1.135,y,1.69)],.045,poly)

# Refined hairlines and the rim of the stamped recess.
for j in range(22):
 y=-15.80+random.random()*12.7
 z=7.068+random.uniform(-.30,.55)
 pts=[]
 for i in range(7):
  yy=y+i*.054;zz=z+sin(i*.31)*.027
  ok,p,normal,_=ob.ray_cast(Vector((-10,yy,zz)),Vector((1,0,0)))
  if ok:pts.append((p.x-.002,yy,zz))
 if len(pts)>2:seam(pts,.0048,wear,'Brushed nick')

# Worn work surface. X points down onto the bench; Y and Z are the tabletop axes.
def wood(idx):
 m=begin('Walnut | '+str(idx));co=tc.outputs['Object']
 sep=N('SeparateXYZ',Vector=co)
 p=N('CombineXYZ',X=mul(sep.outputs['Y'],.0095),Y=mul(sep.outputs['Z'],.0155),Z=mul(sep.outputs['X'],.01))
 uv=vop('ADD',p.outputs[0],(.127*idx,.264*idx,.0))
 base=tex(lib/'wood_maintained_color.png',uv,True)
 rough=tex(lib/'wood_maintained_roughness.png',uv)
 nn=tex(lib/'wood_maintained_normal_opengl.png',uv)
 col=vecscale(base,(.75,.67,.55))
 scuff=noise(vecscale(co,(1.,.048,1.)),5,4.2,.59,.17)
 dust=noise(co,1.3,5,.72)
 col=lerp(col,(.251,.166,.088,1),mul(remap(scuff,.58,.762),remap(dust,.38,.65,.0,.42)))
 inp(bs,'Base Color',col);inp(bs,'Roughness',mul(.89,rough))
 bump=N('Bump',Strength=.38,Distance=.088,Height=add(mul(scuff,.66),mul(noise(co,8.2),.18)))
 inp(bump,'Normal',N('NormalMap',Strength=.82,Color=nn).outputs[0]);inp(bs,'Normal',bump.outputs[0]);return m
for i in range(-5,6):
 box('Plank',(4.68,-14.,i*14.1-1.2),(4.,185.,14.04),wood(i),.103)
def fabric(name,colour):
 m=begin(name);co=tc.outputs['Object']
 n=noise(co,1.6,5.3,.74);wear=noise(co,.18,4.1,.67,.21)
 x=N('SeparateXYZ',Vector=co)
 sine=lambda a: add(.5,mul(.5,N('Math',Value=a).outputs[0])) if False else mathop('SINE',a,0)
 vx=sine(add(mul(x.outputs[1],39.),mul(n,1.2)));vy=sine(add(mul(x.outputs[2],43.),mul(n,1.1)))
 weave=mul(vx,vy)
 darkness=add(mul(weave,.14),mul(remap(wear,.2,.7,.6,1.4),remap(n,.27,.70,.65,1.23)))
 inp(bs,'Base Color',vecscale(colour,N('CombineXYZ',X=darkness,Y=darkness,Z=darkness).outputs[0]))
 inp(bs,'Roughness',.76);inp(bs,'Sheen Weight',.056)
 dt=N('Bump',Strength=.51,Distance=.056,Height=add(mul(weave,.31),noise(co,24.)))
 inp(bs,'Normal',dt.outputs[0]);return m
olive=fabric('Olive drab | coarse weave',(.042,.043,.03))
edge=fabric('Olive | bias tape',(.055,.060,.04));thread=flat('Pale olive thread',(.128,.116,.069),0,.73)
# Slightly crumpled field canvas. Folded edge, rolled hem, sewn-in webbing.
def surface(y,z):
 d=y+z*.37+41.4
 return 1.434+.091*sin(.31*y+.24*z)+.047*cos(1.34*y+.351*z)+.085*cos(.34*y-.87*z)+.24*math.exp(-d*d*.16)*sin(d*1.01)+(.10+.57*min(1.,max(abs(z)-11,0)/10))*(.41*sin(.54*y+.41*z)+.096*sin(1.11*y+.36*z)+.063*sin(1.81*y-.12*z))
def hem(z):return -44.4-.469*z+.17*sin(z*.64)+.22*cos(z*.21)
def sheet(tag,func,ny,nz,m,rr):
 verts=[];fs=[]
 for i in range(nz+1):
  for j in range(ny+1):
   v=func(j/ny,i/nz)
   verts.append(v)
   if i<nz and j<ny:
    a=len(verts)-1;fs.append([a,a+ny+1,a+ny+2,a+1])
 me=b.data.meshes.new(tag);me.from_pydata(verts,[],fs);me.update()
 o=b.data.objects.new(tag,me);coll.objects.link(o)
 for p in me.polygons:p.use_smooth=True
 finish(o,m)
 md=o.modifiers.new('Layer','SOLIDIFY');md.thickness=rr;md.offset=-1
 md=o.modifiers.new('Fold','BEVEL');md.width=rr*.45;md.segments=3
 return o
def panelpoint(a,t,off=0.,w=115):
 z=-48+t*93;y=hem(z)+a*w
 return (surface(y,z)-off,y,z)
sheet('Canvas mat',panelpoint,332,306,olive,.61)
sheet('Folded selvage',lambda u,t:panelpoint(u,t,.068,1.48),8,420,edge,.135)
for j in [.27,1.217]:
 for i in range(201):
  z=-38+i*.352;y=hem(z)+j
  seam([(surface(hem(z+v)+j,z+v)-.109,hem(z+v)+j,z+v) for v in (-.119,0,.119)],.019,thread)
def strip(a,t,y0,slope):
 z=-48+97*t;y=y0+slope*z+3.32*a
 return surface(y,z)-.087-.09*sin(pi*a),y,z
for y0 in (-33.4,15.8):
 sheet('Edge tape',lambda u,t:strip(u,t,y0,-.469),18,361,edge,.135)
 for a in (.109,.889):
  for i in range(159):
   z=-29.+i*.371;y=y0-.469*z+3.32*a
   seam([(surface(y-.469*v,z+v)-.162,y-.37*v,z+v) for v in (-.125,.125)],.019,thread)
# Small shell casings as set dressing.
red=shade('Oxblood fibre case',(.173,.006,.003),.055,.405,.21,34.,False,.29)
primer=flat('Nickel contact',(.31,.307,.289),.87,.39)
def prop(y,z,roll):
 pieces=[]
 for u,r,d,m in [(0.,.953,6.13,red),(2.353,1.,1.745,brass),(3.237,1.102,.189,brass),(3.36,.362,.082,dark),(3.408,.295,.07,primer),(-3.092,.88,.097,red)]:
  pieces.append(cyl((0,u,0),r,d,m,'y',80,.028))
 for u in (-2.994,-2.911,-2.837,-2.751,-2.664,1.34,1.43):
  pieces.append(cyl((0,u,0),.968,.047,red,'y',72,.015))
 for j in range(6):
  a=pi*j/3
  seamobject=box('Star pleat',(.437*cos(a),-3.15,.437*sin(a)),(.81,.019,.035),dark,.008)
  seamobject.rotation_euler.y=-a;pieces.append(seamobject)
 pieces.append(mark('12',-1.017,.47,.36,.976,ink,'arialbd'))
 pieces.append(mark('FIELD',-1.016,-.57,.266,.375,ink))
 for i in range(62):
  a=2*pi*i/62.
  o=box('Husk rib',(.948*cos(a),-.704,.948*sin(a)),(.018,3.81,.046),red,.007);o.rotation_euler.y=-a;pieces.append(o)
 for u in [2.911,3.01]:
  pieces.append(cyl((0,u,0),1.008,.037,brass,'y',72,.013))
 rr=Matrix.Rotation(roll,4,'X')@Matrix.Rotation(.04,4,'Z')
 for o in pieces:o.matrix_world=Matrix.Translation((surface(y,z)-.983,y,z))@rr@Matrix.Translation(o.location)@(o.rotation_quaternion.to_matrix().to_4x4() if o.rotation_mode=='QUATERNION' else o.rotation_euler.to_matrix().to_4x4())
for y,z,a in [(-29.,-12.44,-1.286),(-32.72,-11.25,-1.394),(-36.26,-12.33,-1.76)]:prop(y,z,a)

def light(name,pos,aim,power,color,size,h):
 lamp=b.data.lights.new(name,'AREA');lamp.energy=power;lamp.shape='RECTANGLE';lamp.size=size;lamp.size_y=h;lamp.color=color
 o=b.data.objects.new(name,lamp);sc.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector(aim)-o.location).to_track_quat('-Z','Y').to_euler()
 return o
light('North skylight',(-19,17,45),(0,-12,1),40900,(.746,.865,1.),51,16)
light('Warm edge',(-15,-61,8),(0,-3,0),11300,(1,.84,.64),22,7)
light('Ceiling slash',(-41,8,-17),(0,-6,0),5240,(1.,.92,.86),29,5)
light('Back window',(-13,-21,-36),(0,-10,0),4800,(.65,.79,1.),32,8)
light('Receiver kicker',(-36,55,14),(-1,-6,3),8280,(.9,.93,1.),27,5)
# Large broken window light ratio, warm low sun.
sun=b.data.lights.new("Late sun",'SUN');sun.energy=3.115;sun.angle=.045;sun.color=(1.,.815,.615)
sunob=b.data.objects.new('Late sun',sun);sc.collection.objects.link(sunob)
direction=Vector((1.,-.59,-1.15)).normalized();sunob.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
for i in [-23.1,7.2,32.6]:
 o=box('Window mullion',Vector((0,-10.,i))-66*direction,(3.,190.,3.78),dark,0,.446)
 o.visible_camera=False;o.visible_diffuse=False;o.visible_glossy=False
light('Broad fill',(-39,6.,11.),(0.,-2.,1.),6130,(.88,.95,1.),31.,22.)
cam=b.data.cameras.new('Field camera');obj=b.data.objects.new('Field camera',cam);sc.collection.objects.link(obj);sc.camera=obj
cam.clip_start=.1;cam.clip_end=1500
cam.dof.use_dof=True;cam.dof.aperture_blades=9
def shot(center,ray,distance,twist,lens,fstop):
 target=Vector(center);d=Vector(ray).normalized()
 obj.location=target+d*distance;obj.rotation_mode='QUATERNION'
 obj.rotation_quaternion=d.to_track_quat('Z','Y')@Matrix.Rotation(twist,3,'Z').to_quaternion()
 cam.lens=lens;cam.dof.focus_distance=distance-.85;cam.dof.aperture_fstop=fstop
def render(file,x,y):
 sc.render.resolution_x=x;sc.render.resolution_y=y;sc.render.resolution_percentage=50 if low else 100
 sc.render.filepath=str(review/(file+('_proof' if low else '')+'.png'));b.ops.render.render(write_still=True)
shot((0,-18.39,-1.25),(-1.,-.283,.55),165,-.537,61,.12)
sc.render.resolution_x=3840;sc.render.resolution_y=2160
if not low:
 hero=obj.location.copy(),obj.rotation_quaternion.copy(),cam.lens,cam.dof.focus_distance,cam.dof.aperture_fstop
 for name,at,ray,d,tw,lens,fs in [('Receiver detail',(0,-8.61,2.46),(-1.,-.436,.541),74,-.045,64,.078),('Fore-end detail',(0,-24.9,1.82),(-1.,.978,.798),92,-.20,66,.085)]:
  shot(at,ray,d,tw,lens,fs)
  o=obj.copy();o.data=cam.copy();o.name=name;sc.collection.objects.link(o)
 obj.location,obj.rotation_quaternion,cam.lens,cam.dof.focus_distance,cam.dof.aperture_fstop=hero
 sc.render.filepath=str(review/'S12K_Factory02.png')
 b.ops.file.pack_all();b.ops.wm.save_as_mainfile(filepath=str(out/'S12K_Photo02.blend'),compress=True)
render('S12K_Factory02',3840,2160)
shot((0,-8.61,2.46),(-1.,-.436,.541),74,-.045,64,.078)
render('S12K_Receiver02',2880,1620)

shot((0,-24.9,1.82),(-1.,.978,.798),92,-.20,66,.085)
render('S12K_Foreend02',2880,1620)
