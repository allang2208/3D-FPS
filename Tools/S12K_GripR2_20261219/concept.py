"""Standalone concept lookdev on a copy of the existing project mesh. No game exports."""
import bpy as b,math,os,sys
from mathutils import Vector, Matrix
from pathlib import Path
from math import sin,cos,pi
T=Path(__file__).resolve().parent;P=T.parents[1]
F=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
review=F.parent/'ArtReviews'/T.name/'Concept01'
out=F/'SourceAssets/Weapons'/T.name/'Concept01'
b.ops.wm.open_mainfile(filepath=str(P/'SourceAssets/Saiga12KClosure20261018/Authoring/Saiga12K_ClosedShell.blend'))
sc=b.context.scene;ob=b.data.objects['Saiga12K_SurfaceRebuilt']
sc.render.engine='CYCLES';sc.cycles.samples=18;sc.cycles.max_bounces=4;sc.cycles.use_denoising=True
sc.render.image_settings.file_format='PNG';sc.render.resolution_percentage=100
b.context.preferences.filepaths.save_version=0
gpu=b.context.preferences.addons['cycles'].preferences
gpu.compute_device_type='OPTIX';gpu.refresh_devices()
for d in gpu.devices:d.use=d.type=='OPTIX'
if any(d.use for d in gpu.devices):sc.cycles.device='GPU'
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=.12
sc.render.film_transparent=False
world=b.data.worlds.new('Softbox studio');sc.world=world;world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.52,.59,.69,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.58
coll=b.data.collections.new('S12K - design study 01');sc.collection.children.link(coll)
def move(o):
 for c in list(o.users_collection):c.objects.unlink(o)
 coll.objects.link(o)
def mat(name,col,metal=.0,rough=.42,grain=.0,freq=20):
 m=b.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;ns=nt.nodes;connect=nt.links.new
 bs=ns.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*col,1);bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
 if grain:
  no=ns.new('ShaderNodeTexNoise');no.inputs['Scale'].default_value=freq;no.inputs['Detail'].default_value=3.5;no.inputs['Roughness'].default_value=.66
  tc=ns.new('ShaderNodeTexCoord');connect(tc.outputs['Object'],no.inputs['Vector'])
  bump=ns.new('ShaderNodeBump');bump.inputs['Strength'].default_value=grain;bump.inputs['Distance'].default_value=.024
  connect(no.outputs['Fac'],bump.inputs['Height']);connect(bump.outputs['Normal'],bs.inputs['Normal'])
  ramp=ns.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.24;ramp.color_ramp.elements[1].position=.79
  for e,k in zip(ramp.color_ramp.elements,(.7,1.32)):e.color=(rough*k,)*3+(1,)
  connect(no.outputs['Fac'],ramp.inputs[0]);connect(ramp.outputs[0],bs.inputs['Roughness'])
 return m
steel=mat('Graphite | blued metal',(.078,.091,.106),.89,.33,.08,14)
dark=mat('Phosphate',(.024,.029,.035),.71,.42,.10,23)
grey=mat('Brushed steel',(.19,.21,.223),.91,.27,.075,36)
rubber=mat('Rubber',(.010,.013,.016),0,.6,.32,13)
poly=mat('Polymer',(.037,.042,.045),.04,.45,.29,20)
pad=mat('Grip stippling',(.021,.025,.026),.02,.56,.62,8)
amber=mat('Burnt orange enamel',(.83,.108,.018),.25,.29)
black=mat('Recess',(.003,.004,.005),0,.77)
ink=mat('Stamp',(.54,.55,.505),.6,.43)
shell=mat('Warm graphite',(.063,.064,.058),.08,.39,.23,20)
for i,m in enumerate(list(ob.data.materials)):
 slot=m.name[9:];ob.data.materials[i]={'Body':steel,'Stock':poly,'StockPad':rubber,'Fasteners':grey,'Barrel':dark,'GasTube':steel,'ReceiverCover':steel,'ReceiverInterior':dark,'Bolt':grey,'Handguard':poly,'MagRelease':grey,'Magazine':dark,'RearGrip':pad,'Safety':dark,'Trigger':grey,'LaserMark':ink}.get(slot,steel)
import bmesh
bm=bmesh.new();bm.from_mesh(ob.data)
bmesh.ops.delete(bm,geom=[f for f in bm.faces if ob.data.materials[f.material_index]==ink],context='FACES')
bm.to_mesh(ob.data);bm.free()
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
# Recessed, fluted grip insert with protected channels.
panel('Fore-end | surround',1.43,[(-39.56,2.61),(-38.53,1.82),(-22.54,1.82),(-20.67,3.02),(-20.67,5.12),(-22.01,5.97),(-38.52,5.97),(-39.56,5.09)],.23,dark,.105)
panel('Fore-end | rubber panel',1.56,[(-39.14,2.81),(-38.39,2.08),(-22.69,2.08),(-21.02,3.22),(-21.02,5.0),(-22.19,5.68),(-38.28,5.68),(-39.14,4.94)],.15,pad,.069)
for j in range(6):
 y=-36.52+2.1*j
 for x,d,wide,high,m in [(1.625,.139,1.18,2.45,shell),(1.699,.041,.90,2.19,dark),(1.723,.019,.64,1.93,black)]:
  box('Recessed diagonal flute',(x,y,3.84),(d,wide,high),m,.35*min(wide,d),.4)
 box('Inset return',(1.738,y+.35,3.04),(.015,.52,.076),grey,.005,.4)
pin(1.61,-38.22,4.84,.205);pin(1.61,-22.23,3.02,.205)
box('Fore-end accent',(1.678,-23.36,4.65),(.09,1.27,.14),amber,.036)
for j in (19.0,19.34):
 box('Fore-end endcap',(.08,-j,4.03),(2.986,.19,4.51),dark,.09)
# Cover ribs, retention details and stamped receiver surfaces.
for j in [-14.6,-11.85,-9.1,-6.35,-3.6,-.85,1.9,4.65]:
 path=b.data.curves.new('Receiver pressed bead','CURVE');path.dimensions='3D';path.bevel_depth=.096;path.bevel_resolution=4
 sp=path.splines.new('POLY');sp.points.add(42)
 for i,point in enumerate(sp.points):
  angle=pi*(i-1)/40
  point.co=(.08+1.228*cos(angle),j,(6.997+1.066*sin(angle)) if 1<=i<=41 else 6.08,1.)
 path.materials.append(steel)
 o=b.data.objects.new('Rounded bead',path);coll.objects.link(o)
box('Cover seam',(.08,-4.27,4.67),(2.76,23.45,.161),dark,.07)
box('Offset cover seam',(.08,-4.17,4.82),(2.72,23.22,.074),grey,.035)
for y,z,r in [(-12.66,4.05,.20),(5.07,3.96,.25),(5.29,1.64,.25)]:
 pin(1.307,y,z,r)
panel('Receiver inset',1.36,[(-16.65,2.09),(-12.94,2.09),(-12.48,2.51),(-12.48,3.34),(-12.92,3.68),(-16.65,3.68)],.21,dark,.093)
box('Stamp inset',(1.48,-14.70,2.88),(.065,3.07,.46),steel,.032)
label('S12K',(1.30,-11.73,3.48),.87,ink,'arialbd')
label('12 GA   //   08',(1.30,-11.72,2.69),.345,ink)
box('Witness',(1.30,-11.44,1.8),(.06,.6,.11),amber,.024)
cyl((1.326,3.73,3.45),.18,.06,amber);cyl((1.319,3.73,1.54),.159,.06,ink)
for j in range(10):box('Raised spine lugs',(.08,-21.2-j*1.82,8.72),(1.28,1.07,.30),steel,.065)
for j,r,length,m in [(41.38,1.27,1.28,steel),(42.15,1.20,.15,grey),(42.46,1.18,.36,dark),(56.69,1.165,.27,grey),(57.92,1.238,1.96,steel),(59.10,1.255,.445,dark)]:
 cyl((.08,-j,3.953),r,length,m,'y',64,.045)
for j in range(6):cyl((.08,-57.24-.23*j,3.953),1.259,.095,dark,'y',64,.027)
# Stock and butt pad. Consistent diagonal vocabulary with fore-end.
panel('Stock | chamfered frame',1.096,[(13.83,1.68),(16.61,2.75),(28.98,3.39),(29.3,2.94),(29.3,-3.55),(27.97,-3.72),(17.16,-1.33),(13.83,.23)],.22,shell,.104)
panel('Stock | overmould',1.216,[(15.01,1.63),(16.85,2.33),(28.51,2.99),(28.77,2.59),(28.77,-2.99),(27.96,-3.23),(17.71,-.9),(15.01,.44)],.14,pad,.065)
panel('Stock | inner channel',1.29,[(17.42,.83),(18.14,1.30),(26.75,1.54),(27.03,1.23),(27.03,-1.37),(26.43,-1.69),(18.03,.02)],.07,dark,.033)
panel('Stock | inner slope',1.327,[(18.06,.81),(18.42,1.04),(26.49,1.26),(26.65,1.01),(26.65,-1.03),(26.31,-1.27),(18.44,.32)],.049,poly,.022)
pin(1.29,27.93,-2.27,.30);pin(1.29,16.62,.91,.26)
box('Pad collar',(.08,29.96,-.075),(2.53,.40,9.57),dark,.17);box('Butt pad',(.08,30.58,-.12),(2.5,1.12,9.57),rubber,.40)
for j in range(14):box('Rubber kerf',(1.283,30.63,-4.12+.616*j),(.125,.706,.195),pad,.055,-.17)
for j in range(3):box('Stock badge',(1.38,24.75+.45*j,.12),(.085,.25,.92),amber if j==2 else grey,.04,.39)
panel('Magazine shield',1.158,[(-14.88,-.81),(-11.28,-1),(-10.54,-3.10),(-13.08,-10.20),(-18.64,-11.10),(-18.96,-10.18),(-15.72,-2.36)],.165,dark,.075)
for j in range(5):
 z=-3.25-1.38*j
 box('Magazine ribs',(1.25,-13.34-.49*j,z),(.258,4.40,.42),shell,.105,.084)
box('Magazine label',(1.26,-13.05,-1.63),(.18,2.61,.81),rubber,.081,-.14)
label('08',(1.38,-13.7,-1.55),.64,ink,'arialbd',-.14)
for j in range(3):box('Capacity dot',(1.28,-13.42-.48*j,-2.52),(.06,.26,.115),amber if not j else grey,.02)
cyl((.08,-59.415,3.953),.917,.08,black,'y',64,.025)
def light(name,pos,aim,power,color,size,h):
 lamp=b.data.lights.new(name,'AREA');lamp.energy=power;lamp.shape='RECTANGLE';lamp.size=size;lamp.size_y=h;lamp.color=color
 o=b.data.objects.new(name,lamp);sc.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector(aim)-o.location).to_track_quat('-Z','Y').to_euler()
light('Soft key',(36,-38,54),(0,-13,0),52000,(1.,.94,.84),74,19)
light('Cool rim',(-21,20,24),(0,-10,3),41000,(.65,.83,1),60,9)
light('Side card',(24,49,7),(0,-2,0),23590,(.83,.91,1),30,22)
light('Muzzle edge',(-2,-61,7),(0,-8,1),8300,(1,.77,.55),36,7)
light('Bounce',(19,1,-19),(0,0,0),6550,(.78,.86,1),35,14)
# Backdrop and camera-aligned 3D typography.
cam=b.data.cameras.new('Catalogue');camera=b.data.objects.new('Catalogue',cam);sc.collection.objects.link(camera);sc.camera=camera
cam.type='ORTHO';cam.clip_end=1000
def shot(center,angle,elevation,width):
 view=Vector((cos(angle)*cos(elevation),sin(angle)*cos(elevation),sin(elevation)))
 camera.location=Vector(center)+view*154;camera.rotation_mode='QUATERNION';camera.rotation_quaternion=view.to_track_quat('Z','Y')
 cam.ortho_scale=width
shot((0,-14.36,-1.42),-.304,.243,99.45)
def position(u,v,z=-51.):
 return Vector((0,-14.36,-1.42))+camera.rotation_quaternion@Vector((u,v,z))
back=mat('Paper',(.398,.420,.438),.0,.74)
backdrop=box('Backdrop',position(0,0,-24),(215,196,.2),back)
backdrop.rotation_mode='QUATERNION';backdrop.rotation_quaternion=camera.rotation_quaternion
graphics=[]
def flat(name,col):
 m=b.data.materials.new(name);m.use_nodes=True
 n=m.node_tree.nodes.new('ShaderNodeEmission');n.inputs[0].default_value=(*col,1)
 m.node_tree.links.new(n.outputs[0],m.node_tree.nodes['Material Output'].inputs[0])
 return m
letters=flat('Ink graphite',(.019,.024,.029));accent=flat('Ink vermilion',(.67,.086,.009))
def type_on(txt,x,y,size,material=letters,ft='consola'):
 o=label(txt,position(x,y,21),size,material,ft)
 o.rotation_quaternion=camera.rotation_quaternion;o.visible_shadow=False;graphics.append(o)
def rule(x,y,width,h,m):
 o=box('Line',position(x,y,21),(width,h,.01),m)
 o.rotation_mode='QUATERNION';o.rotation_quaternion=camera.rotation_quaternion;o.visible_shadow=False;graphics.append(o)
type_on('S12K',-45.32,17.03,4.52,letters,'arialbd')
rule(-31.62,16.99,.125,2.48,accent)
type_on('FACTORY   /   01',-30.44,17.14,1.12)
type_on('MATERIAL   +   FORM    STUDY',29.54,17.10,.915)
rule(0,-16.36,90,.037,letters)
type_on('01     GRAPHITE STEEL',-45.03,-17.95,.887)
type_on('02     TEXTURED POLYMER',-23.3,-17.95,.887)
type_on('03     RUBBER',.18,-17.95,.887)
type_on('12 GA    /    BASE MODEL',29.82,-17.95,.887)
for j,m in enumerate((dark,steel,poly,shell,amber)):rule(17.6+j*1.82,-17.96,1.78,1.03,m if j!=4 else accent)
def render(file,x,y):
 sc.render.resolution_x=x;sc.render.resolution_y=y;sc.render.filepath=str(review/(file+'.png'))
 b.ops.render.render(write_still=True)
sc.render.resolution_x=2440;sc.render.resolution_y=1072
b.ops.file.pack_all()
b.ops.wm.save_as_mainfile(filepath=str(out/'S12K_Concept01.blend'),compress=True)
render('S12K_01',2440,1072)
for o in graphics:o.hide_render=True
shot((0,-16.,3.12),-.62,.365,41.3)
render('S12K_01_Close',1760,915)
