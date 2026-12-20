"""S12K editorial model, sixth study. Exterior only for a virtual prop.
Work on an independent copy of the Photo05 scene without changing the shipped mesh or animation."""
import bpy as b,bmesh,os,math,sys,random
from pathlib import Path
from mathutils import Vector,Matrix
from math import pi,sin,cos,sqrt,exp
T=Path(__file__).resolve().parent
F=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=F/'SourceAssets/Weapons'/T.name;V=F.parent/'ArtReviews'/T.name
W=T.parents[1]/'Work'/T.name/'Photo06'
dest=A/'Photo06';review=V/'Photo06'
for p in (W,dest,review):p.mkdir(exist_ok=True,parents=True)
b.ops.wm.open_mainfile(filepath=str(A/'Photo05'/'S12K_Photo05.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;obj=b.data.objects['Saiga12K_SurfaceRebuilt']
sc.cycles.device='GPU';prefs=b.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
if not any(d.use for d in prefs.devices):sc.cycles.device='CPU'
random.seed(2518)
proof='--proof' in sys.argv
sc.cycles.samples=12 if proof else 58
sc.cycles.adaptive_threshold=.014 if proof else .008
sc.cycles.use_denoising=True
sc.render.resolution_percentage=100
sc.render.use_file_extension=True
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_depth='8'
sc.render.filter_size=1.03
sc.render.film_transparent=False
import numpy as np


import json
from collections import Counter
from mathutils.bvhtree import BVHTree
import numpy as np
hero=sc.camera
detail=b.data.objects['05 | Action close-up']
spec=b.data.objects['05 | narrow fill']
sc.render.use_persistent_data=True
def render(camera,name,frame,width=3024,height=1701,crop=False):
 sc.frame_set(frame);sc.camera=camera
 sc.render.resolution_x=width;sc.render.resolution_y=height
 sc.render.resolution_percentage=49 if proof else 100
 sc.render.use_border=crop;sc.render.use_crop_to_border=crop
 if crop:
  sc.render.border_min_x=0.;sc.render.border_max_x=2600/3024.
  sc.render.border_min_y=1.-1676/1701.;sc.render.border_max_y=1.-535/1701.
 spec.hide_render=camera==hero
 sc.render.filepath=str((W if proof else review)/(name+'.png'))
 b.ops.render.render(write_still=True)
if '--before' in sys.argv:render(detail,'S12K_Lever05',65,crop=True)
def collection(name):
 c=b.data.collections.new('06 | '+name);sc.collection.children.link(c);return c
plate=collection('Receiver lever exterior');mounts=collection('Flush heads and witness paint');fine=collection('Stamped finish')
remove=[]
# Preserve the imported side and opposite faces elsewhere. Hide the secondary
# decoration from the presentation pass in this V6 scene only.
for o in list(sc.objects):
 if o.type not in ('MESH','CURVE','FONT'):continue
 obsolete=o.name.startswith('Fine grip serration') or (o.type=='FONT' and o.data.body in ('S','F'))
 if o.name.startswith('Seam') or o.name.startswith('Contact scuff'):
  pts=np.array([tuple(o.matrix_world@Vector(v))for v in o.bound_box]);cx,y,z=pts.mean(0)
  if cx<-.98 and -8.16<y<2.72 and 1.6<z<4.52: obsolete=True
 if o.name.startswith('Stud') and o.location.x<0 and -8.9<o.location.y<7.7 and .44<o.location.z<4.29:
  obsolete=True
 if obsolete:
  remove.append(o.name);o.hide_render=True;o.hide_set(True)
bm=bmesh.new();bm.from_mesh(obj.data)
seen=set();cut=[];removed=[]
for start in bm.verts:
 if start in seen:continue
 seen.add(start);q=[start];bag=[start]
 while q:
  v=q.pop()
  for e in v.link_edges:
   t=e.other_vert(v)
   if t not in seen:seen.add(t);q.append(t);bag.append(t)
 xyz=np.array([v.co[:] for v in bag]);lo=xyz.min(0);hi=xyz.max(0)
 ids={f.material_index for v in bag for f in v.link_faces}
 if ids=={12}:
  if hi[0]>0:
   # Keep the far-side painted end of the original mesh island.
   for v in bag:
    if v.co.x<-1.1:v.co.x=-1.096+(v.co.x+1.1)*.012
  else:cut.extend(bag)
  removed.append(['old lever',len(bag)])
 elif lo[0]<-1.05 and lo[1]>-6.6 and hi[1]<7.9 and lo[2]>.82 and hi[2]<4.44:
  if ids=={0} and hi[0]<-1.15 and len(bag)==160:
   cut.extend(bag);removed.append(['Bright duplicate washers',len(bag)])
  elif ids=={2} and hi[0]>.4:
   for v in bag:
    if v.co.x<-1.1:v.co.x=-1.093+(v.co.x+1.1)*.026
  elif ids=={2} and hi[0]<-.5:cut.extend(bag)
 elif ids=={17} and hi[0]<-.8 and -9.<lo[1]<-7.1:
  cut.extend(bag)
bmesh.ops.delete(bm,geom=cut,context='VERTS');bm.to_mesh(obj.data);bm.free();obj.data.update()
(W/'retired.json').write_text(json.dumps(dict(overlay=remove,islands=removed),indent=1),'utf8')
print('PHOTO06_REPLACE',len(cut),len(remove),flush=True)

def finish(name,tint,metallic,roughness,wear):
 m=b.data.materials.new('06 | '+name);m.use_nodes=True
 tree=m.node_tree;N=tree.nodes;bs=N['Principled BSDF']
 def node(k):return N.new('ShaderNode'+k)
 def put(o,key,x):
  if isinstance(x,b.types.NodeSocket):tree.links.new(x,o.inputs[key])
  else:o.inputs[key].default_value=x
 def op(k,x,y,clamp=False):
  o=node('Math');o.operation=k;put(o,0,x);put(o,1,y);o.use_clamp=clamp
  return o.outputs[0]
 def times(a,b):return op('MULTIPLY',a,b)
 def plus(a,b):return op('ADD',a,b)
 def mix(a,b,x):
  o=node('MixRGB');put(o,0,x);put(o,1,a);put(o,2,b);return o.outputs[0]
 def color(f):return tuple(v*f for v in tint)+(1.,)
 def noise(scale,stretch,octaves):
  v=node('VectorMath');v.operation='MULTIPLY'
  put(v,0,texture);put(v,1,stretch)
  n=node('TexNoise');put(n,0,v.outputs[0]);put(n,'Scale',scale);put(n,'Detail',octaves);put(n,'Roughness',.63)
  return n.outputs[0]
 texture=node('TexCoord').outputs['Object']
 n0=noise(1.8,(1.,.71,1.),4)
 n1=noise(28.,(1.1,.013,1.),2.4)
 n2=noise(49.,(1.,.52,1.),2.7)
 stripe=noise(8.6,(1.,.035,1.),3.)
 edge=op('ADD',times(node('NewGeometry').outputs['Pointiness'],8.4),-4.165,True)
 scratches=op('ADD',times(n1,8.1),-5.28,True)
 brushed=times(scratches,op('ADD',times(n0,4.1),-1.74,True))
 highlights=times(plus(times(edge,plus(n2,.075)),times(brushed,.5)),wear)
 basecolor=mix(color(.47),color(1.48),plus(times(n0,.63),times(stripe,.36)))
 # Break up the flat highlights with irregular, shallow polish and short scuffs.
 fleck=noise(9.,(1.,.78,1.),3.4)
 haze=noise(2.3,(1.,.32,1.),3.6)
 rub=op('ADD',times(plus(stripe,fleck),2.9),-3.94,True)
 spot=times(op('ADD',times(fleck,9.7),-6.9,True),op('ADD',times(haze,5.8),-2.89,True))
 highlights=plus(highlights,plus(times(rub,.311),times(spot,.25)))
 basecolor=mix(basecolor,color(.21),times(op('ADD',times(haze,3.5),-1.65,True),.35))
 put(bs,'Base Color',mix(basecolor,(.304,.292,.259,1),highlights));put(bs,'Metallic',metallic)
 put(bs,'Roughness',plus(roughness,plus(times(plus(stripe,-.5),.095),plus(times(plus(fleck,-.5),.36),times(highlights,-.21)))))
 bump=node('Bump');put(bump,'Height',plus(times(n2,.52),times(n1,.48)));put(bump,'Strength',.29);put(bump,'Distance',.025)
 put(bs,'Normal',bump.outputs[0])
 for i,n in enumerate(N):
  if n not in (bs,N['Material Output']):n.location=(-2200+246*(i//7),650-265*(i%7))
 return m

phos=finish('Oxidised stamped steel',(.042,.048,.057),.73,.443,.49)
blue=finish('Blued flange',(.024,.029,.035),.78,.414,.39)
edge=finish('Burnished edge',(.101,.098,.096),.85,.372,.34)
pin=finish('Domed pin',(.041,.045,.046),.81,.369,.36)
rivet=finish('Dark satin pin',(.043,.046,.051),.79,.39,.26)
satin=finish('Pressed seat',(.054,.057,.057),.81,.411,.27)
ink=b.data.materials['Faded pale grey stamp']
ox=b.data.materials['Blackened recess']
red=b.data.materials['Faded red enamel']
def mesh(name,verts,fs,materials,mid=None,col=plate,smooth=True):
 me=b.data.meshes.new(name);me.from_pydata(verts,[],fs)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 bm.to_mesh(me);bm.free();me.update()
 ob=b.data.objects.new(name,me);col.objects.link(ob)
 for mat in materials:me.materials.append(mat)
 if mid is not None:me.polygons.foreach_set('material_index',mid)
 if smooth:me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
 return ob
def soften(o,bevel):
 md=o.modifiers.new('Soft highlights','BEVEL');md.width=bevel;md.segments=4;md.limit_method='ANGLE';md.angle_limit=.47;md.harden_normals=True
 md=o.modifiers.new('Weighted face normals','WEIGHTED_NORMAL');md.keep_sharp=True
def stroke(name,coords,width,mat,col=fine):
 cu=b.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.bevel_depth=width;cu.bevel_resolution=2
 s=cu.splines.new('POLY');s.points.add(len(coords)-1)
 for i,(q,v) in enumerate(zip(s.points,coords)):
  q.co=(*v,1.);q.radius=.17+.83*(sin(pi*i/(len(coords)-1))**.38)
 cu.materials.append(mat)
 ob=b.data.objects.new(name,cu);col.objects.link(ob)
 return ob
def dome(name,y,z,profile,mc,col=mounts,steps=72):
 P=[];F=[];M=[]
 for j,(depth,radius,mid) in enumerate(profile):
  P.extend([(-depth,y+radius*cos(k*2*pi/steps),z+radius*sin(k*2*pi/steps))for k in range(steps)])
  if j:
   a=(j-1)*steps
   for i in range(steps):
    ii=(i+1)%steps
    F.append((a+i,a+ii,a+ii+steps,a+i+steps));M.append(mid)
 F.extend([tuple(reversed(range(steps))),tuple(range(len(P)-steps,len(P)))]);M.extend([0,profile[-1][2]])
 return mesh(name,P,F,mc,M,col)

# A single, continuously shaded exterior panel. The crease is part of the
# surface, so no rectangular plate or separate grip teeth have to be stacked.
cy,cz=1.671,3.363
def step(x,a=0.,b=1.):
 t=min(1.,max(0.,(x-a)/(b-a)))
 return t*t*(3-2*t)
def outline(u):
 if u<0.:
  w=sqrt(max(.0004,.704**2-u*u))
  return -w,w
 up=.704+.041*step(u,.02,1.68)+.656*step(u,1.67,2.43)
 up-=.72*max(0.,min(1.,(u-2.43)/6.12))+.143*step(u,7.93,8.48)
 up+=.095*step(u,8.49,8.93)
 bot=-.704+.077*step(u,0.,1.48)+.247*step(u,1.5,7.10)-.164*step(u,7.72,8.52)
 # Smooth wrap toward the end of the small raised thumb pad.
 if u>9.21:
  theta=math.asin(min(.9999,(u-9.21)/.246))
  up-=.25*(1.-cos(theta));bot+=.25*(1.-cos(theta))
 return bot,up
def emboss(u,v):
 lo,hi=outline(u)
 # Pressed spine with a soft beginning, widening around the pivot and
 # smoothing out into the tip. The two angled highlights read as one stamping.
 edgegap=max(0.0,min(v-lo,hi-v,u+.705,9.457-u))
 rim=.028*step(edgegap,0,.06)
 fade=step(u,.38,1.14)*(1.-step(u,7.29,8.256))
 sl=-.076+.174*step(u,1.35,2.83)-.107*step(u,2.83,8.26)
 span=.354-.169*step(u,3.11,8.31)
 channel=(1.-step(abs(v-sl),span*.38,span))*fade
 track=step(v,sl+.144,sl+.282)*step(hi-v,.151,.256)*step(u,1.37,2.47)*(1.-step(u,7.07,8.04))
 flange=(1.-step(v-lo,.11,.31))*step(u,.08,.89)*(1-step(u,7.73,8.33))
 upper=(1.-step(hi-v,.085,.198))*step(u,.34,1.24)*(1-step(u,7.6,8.1))
 end=step(u,8.29,8.808)*(1.-step(u,9.1,9.4))
 pad=step(v-lo,.031,.216)*step(hi-v,.068,.245)
 dimple=.034*(1.-step(math.hypot((u-8.996)*.78,v-.10),.086,.161))
 return 1.297-dimple+rim+.051*flange+.041*upper+.078*channel-.031*track+.091*end*pad+.013*step(u,2.14,8.35)
def pt(u,v,x):
 return (-x,cy-u,cz-.112*u+v)
us=list(-.704*np.cos(np.linspace(.01,pi/2,42)))+list(np.linspace(.024,9.21,389))+list(9.21+.246*np.sin(np.linspace(.045,pi/2-.01,24)))
P=[];F=[];M=[];ns=83
for j,u in enumerate(us):
 lo,hi=outline(u)
 for i in range(ns):
  t=i/(ns-1)
  v=lo+(hi-lo)*t
  x=emboss(u,v)
  P.append(pt(u,v,x))
 P.extend([pt(u,hi,1.19),pt(u,lo,1.19)])
 if j:
  n=ns+2;start=(j-1)*n
  for k in range(n):
   r=(k+1)%n
   F.append((start+k,start+r,start+n+r,start+n+k));M.append(0 if k<ns-1 else 1)
F.append(tuple(reversed(range(ns+2))));F.append(tuple(range(len(P)-ns-2,len(P))));M.extend([1,1])
main=mesh('06 | formed safety silhouette',P,F,[phos,blue],M)
soften(main,.017)
# Curved outward lip, formed with a single bent strip. Knurling is confined to
# the exposed rim instead of being drawn as detached vertical silver bars.
# Outward rolled thumb shelf, with a softened scallop at each end.
P=[];F=[];M=[]
steps=141;nr=42
for j in range(steps):
 t=j/(steps-1);u=7.669+1.703*t
 r=.2*(1.-math.sin(math.pi*t)**.5)
 lo,_=outline(u);origin=1.242
 w=.216+.514*step(t,.0,.123)-.050*step(t,.874,1.)-r*.22
 for i in range(nr):
  a=i/(nr-1)
  ang=(a-.5)*pi
  x=origin+w*a
  dz=.236*(1-step(a,.014,.30))+.061*step(a,.28,.83)+.266*step(a,.86,.981)
  dz+=.016*cos(pi*a)*cos(pi*t)
  # A restrained texture on the bend, formed in the same continuous surface.
  ripple=sin(t*2*pi*19)**2
  dz-=.015*ripple*step(a,.63,.86)*step(t,.10,.22)*(1.-step(t,.85,.97))
  P.append(pt(u,lo-.024+dz,x))
 if j:
  for i in range(nr-1):
   k=(j-1)*nr+i;F.append((k,k+1,k+1+nr,k+nr));M.append(0 if i<nr-4 else 1)
rim=mesh('06 | folded thumb pad',P,F,[blue,phos],M)
md=rim.modifiers.new('Folded perimeter','SOLIDIFY');md.thickness=.088;md.offset=0
soften(rim,.021)
# Raised circular head with a shallow, dark pressed centre and softened rings.
dome('06 | single rounded pivot',cy,cz,[(1.096,.474,0),(1.32,.489,0),(1.366,.531,0),(1.386,.516,2),(1.403,.489,1),(1.405,.454,0),(1.415,.407,0),(1.447,.379,1),(1.472,.349,2),(1.493,.304,1),(1.498,.256,1),(1.502,.198,1),(1.495,.18,2),(1.48,.163,0),(1.482,.135,0),(1.489,.014,1)], [blue,pin,satin],plate,96)
def dot(name,y,z,rad,projection,light=False):
 profile=[(1.097,rad*.90,0),(1.119,rad*1.06,0),(1.131,rad*1.02,0),(1.133,rad*.98,0),(1.132,rad*.922,1)]
 for a in np.linspace(.08,pi/2-.012,11):profile.append((1.132+projection*.715*sin(a),rad*.92*cos(a),1))
 dome(name,y,z,profile,[ox,pin if light else rivet])
dot('06 | receiver stud',6.513,3.984,.27,.122)
dot('06 | rear stud',5.951,1.388,.236,.124)
dome('06 | rear flush pin',5.981,2.639,[(1.131,.281,0),(1.266,.301,0),(1.30,.288,1),(1.31,.254,2),(1.317,.214,1),(1.32,.107,1),(1.321,.026,1)],[blue,pin,satin])
dot('06 | pivot neighbour',3.704,2.82,.222,.108)
dot('06 | lower receiver stud',-.48,1.39,.22,.071,True)
dot('06 | front stud',-5.735,1.61,.217,.087)
# Flat receiver witness circles. The larger one is subdued, with a crisp edge.
for y,z,rad in [(4.68,1.64,.108),(-4.33,1.891,.185),(-6.71,1.84,.147)]:
 dome('06 | subdued flush head',y,z,[(1.094,rad,0),(1.123,rad,0),(1.131,rad*.963,0),(1.136,rad*.81,1),(1.137,rad*.55,1),(1.137,rad*.01,1)],[ox,satin])

# Low-contrast witness marks and the shallow, broken polish on the finish.
def lettering(ch,y,z):
 cu=b.data.curves.new('Recess marking','FONT');cu.body=ch;cu.size=.406
 cu.font=b.data.fonts.get('Consolas Regular') or b.data.fonts.load('C:/Windows/Fonts/consola.ttf',check_existing=True)
 cu.align_x='CENTER';cu.align_y='CENTER';cu.extrude=.002
 o=b.data.objects.new('06 | witness '+ch,cu);fine.objects.link(o)
 o.location=(-1.125,y,z);o.rotation_mode='QUATERNION'
 o.rotation_quaternion=Matrix(((0,0,-1),(-1,0,0),(0,1,0))).to_quaternion()
 cu.materials.append(edge)
for legend in list(sc.objects):
 if legend.type=='FONT' and legend.data.body in ('12GA   18-06314','12/76','S12K'):
  legend.location.y-=.78
lettering('S',-8.082,3.811);lettering('F',-7.978,1.563)
dome('06 | faded enamel dot',-8.286,1.563,[(1.114,.076,0),(1.125,.077,0),(1.129,.064,1),(1.13,.012,1)],[blue,red],fine,48)
rand=random.Random(611)
for i in range(25):
 a=rand.uniform(.02,.94);b0=rand.uniform(.041,.188)
 dr=rand.gauss(0,.014)
 def point(t):return (-1.125,-7.961+.067*t+.181*(1-t)**2+dr,1.60+t*2.502)
 stroke('06 | arc fragment',[point(a+j*b0/9) for j in range(10)],rand.uniform(.0023,.0087),edge if i%5 else b.data.materials['Burnished nick'])
for i in range(125):
 u=rand.uniform(.714,9.12);span=rand.uniform(.014,.344);v=rand.uniform(.012,.036)
 if i%4==0:v=.104
 l=[]
 for j in range(7):
  ux=u+span*j/6;lo,hi=outline(ux)
  t=(hi-v) if i%2 else (lo+v)
  t+=rand.uniform(-.003,.003)
  l.append(pt(ux,t,emboss(ux,t)+.0014))
 stroke('06 | rubbed rim',l,rand.uniform(.0025,.0078),b.data.materials['Burnished nick'] if i%3 else satin)
for i in range(23):
 u=rand.uniform(1.12,8.43);length=rand.uniform(.027,.231)
 v0=rand.uniform(.28,.75);angle=rand.uniform(-.39,.36)
 pts=[]
 for j in range(8):
  v=v0+angle*j/7;ux=u+j*length/7;lo,hi=outline(ux)
  z=lo+(hi-lo)*v
  if z<=lo+.025 or z>=hi-.025:continue
  pts.append(pt(ux,z,emboss(ux,z)+.001))
 if len(pts)>1:stroke('06 | minor scuff',pts,rand.uniform(.0019,.0049),satin)
# Visual-only marker. No new input or gameplay state.
main['purpose']='S12K game prop appearance study';main['reference']='Photo05 right-side camera'
sc.frame_set(65)
b.context.view_layer.update()

sideCam=detail.copy();sideCam.data=detail.data.copy();sideCam.name='06 | Low angle';fine.objects.link(sideCam)
direction=Vector((-1.,-.64,-.36)).normalized()
sideCam.location=Vector((-1.3,-3.57,3.27))+direction*44.5
sideCam.rotation_mode='QUATERNION';sideCam.rotation_quaternion=direction.to_track_quat('Z','Y')@Matrix.Rotation(-.07,3,'Z').to_quaternion()
sideCam.data.lens=87;sideCam.data.dof.focus_distance=44.36;sideCam.data.dof.aperture_fstop=.156
if '--render' in sys.argv:
 if not proof:
  sc.frame_set(1);sc.camera=hero;spec.hide_render=True
  sc.render.resolution_x=3840;sc.render.resolution_y=2160;sc.render.use_border=False
  sc.render.filepath=str(review/'S12K_Factory06.png')
  b.ops.file.pack_all();b.ops.wm.save_as_mainfile(filepath=str(dest/'S12K_Photo06.blend'),compress=True)
 render(detail,'S12K_Lever06',65,crop=True)
 render(detail,'S12K_Closed06',1)
 render(sideCam,'S12K_Fold06',1,2520,1260)
 if not proof:render(hero,'S12K_Factory06',1,3840,2160)
