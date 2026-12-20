"""S12K editorial model, seventh study. Exterior only for a virtual prop.
Work on an independent copy of the Photo06 scene without changing the shipped mesh or animation."""
import bpy as b,bmesh,os,math,sys,random
from pathlib import Path
from mathutils import Vector,Matrix
from math import pi,sin,cos,sqrt,exp
T=Path(__file__).resolve().parent
F=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=F/'SourceAssets/Weapons'/T.name;V=F.parent/'ArtReviews'/T.name
W=T.parents[1]/'Work'/T.name/'Photo07'
dest=A/'Photo07';review=V/'Photo07'
for p in (W,dest,review):p.mkdir(exist_ok=True,parents=True)
b.ops.wm.open_mainfile(filepath=str(A/'Photo06'/'S12K_Photo06.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;obj=b.data.objects['Saiga12K_SurfaceRebuilt']
sc.cycles.device='GPU';prefs=b.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
if not any(d.use for d in prefs.devices):sc.cycles.device='CPU'
random.seed(2518)
proof='--proof' in sys.argv
sc.cycles.samples=10 if proof else 40
sc.cycles.adaptive_threshold=.014 if proof else .011
sc.cycles.max_bounces=5;sc.cycles.diffuse_bounces=2;sc.cycles.glossy_bounces=3
sc.cycles.use_auto_tile=False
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
# Cap very large secondary images when rendering the localized views.
sc.render.use_simplify=True
sc.cycles.texture_limit_render='2048'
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

def collection(name):
 c=b.data.collections.new('07 | '+name);sc.collection.children.link(c);return c
plate=collection('Receiver lever exterior');mounts=collection('Flush heads and witness paint');fine=collection('Stamped finish')

for c in b.data.collections:
 if c.name.startswith('06 | '):
  c.hide_render=True;c.hide_viewport=True
for o in list(sc.objects):
 if o.type not in ('MESH','CURVE','FONT'):continue
 retired=o.type=='FONT' and o.data.body.strip() in ('12GA   18-06314','12/76','S12K')
 if o.type=='FONT' and o.data.body.strip().startswith('12GA'):retired=True
 if o.name.startswith(('Contact scuff','Seam','Stud')):
  pts=np.array([tuple(o.matrix_world@Vector(v)) for v in o.bound_box])
  x,y,z=pts.mean(0)
  if x<-.98 and -18.65<y<7.54 and .55<z<4.66: retired=True
 if retired:o.hide_render=True;o.hide_set(True)

def finish(name,tint,metallic,roughness,wear):
 m=b.data.materials.new('07 | '+name);m.use_nodes=True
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
 n2=noise(29.,(1.,.85,1.),2.7)
 stripe=noise(8.6,(1.,.035,1.),3.)
 edge=op('ADD',times(node('NewGeometry').outputs['Pointiness'],8.4),-4.165,True)
 scratches=op('ADD',times(n1,8.1),-5.28,True)
 brushed=times(scratches,op('ADD',times(n0,4.1),-1.74,True))
 highlights=times(plus(times(edge,plus(n2,.075)),times(brushed,.5)),wear)
 basecolor=mix(color(.47),color(1.48),plus(times(n0,.49),times(n2,.57)))
 # Break up the flat highlights with irregular, shallow polish and short scuffs.
 fleck=noise(9.,(1.,.78,1.),3.4)
 haze=noise(2.3,(1.,.32,1.),3.6)
 rub=op('ADD',times(plus(stripe,fleck),2.9),-3.94,True)
 spot=times(op('ADD',times(fleck,9.7),-6.9,True),op('ADD',times(haze,5.8),-2.89,True))
 highlights=plus(highlights,plus(times(rub,.145),times(spot,.123)))
 basecolor=mix(basecolor,color(.21),times(op('ADD',times(haze,3.5),-1.65,True),.35))
 put(bs,'Base Color',mix(basecolor,(.304,.292,.259,1),highlights));put(bs,'Metallic',metallic)
 put(bs,'Roughness',plus(roughness,plus(times(plus(stripe,-.5),.095),plus(times(plus(fleck,-.5),.36),times(highlights,-.21)))))
 bump=node('Bump');put(bump,'Height',plus(times(n2,.79),times(n1,.21)));put(bump,'Strength',.41 if 'lacquer' in name else .265);put(bump,'Distance',.037 if 'lacquer' in name else .028)
 put(bs,'Normal',bump.outputs[0])
 if name=='Black receiver lacquer':
  # Polish the coating in place. There is no raised wire mesh or cast shadow.
  split=node('SeparateXYZ');put(split,0,texture)
  y=split.outputs[1];z=split.outputs[2]
  t=times(plus(z,-1.173),1./3.156)
  rev=plus(1.,times(t,-1.))
  delta=plus(plus(y,8.036),plus(times(t,.003),times(times(rev,rev),-.256)))
  delta=plus(delta,times(plus(n2,-.5),.011))
  dist=op('ABSOLUTE',delta,0.)
  def sat(x):return op('ADD',x,0.,True)
  length=times(sat(times(t,44.)),sat(times(rev,30.)))
  width=plus(.021,times(plus(fleck,-.5),.031))
  bright=times(length,sat(times(plus(width,times(dist,-1.)),167.)))
  patina=times(length,sat(times(plus(.072,times(dist,-1.)),17.)))
  patina=times(patina,plus(.106,times(n2,.23)))
  gleam=times(bright,plus(.18,times(haze,1.18)))
  base=bs.inputs['Base Color'].links[0].from_socket
  rough=bs.inputs['Roughness'].links[0].from_socket
  put(bs,'Base Color',mix(mix(base,(.071,.069,.065,1),patina),(.184,.173,.152,1),gleam))
  put(bs,'Metallic',plus(metallic,times(bright,.18)))
  put(bs,'Roughness',plus(rough,plus(times(patina,-.118),times(bright,-.1))))
  put(bump,'Strength',plus(.41,times(bright,-.3)))
 for i,n in enumerate(N):
  if n not in (bs,N['Material Output']):n.location=(-2200+246*(i//7),650-265*(i%7))
 return m

phos=finish('Oxidised stamped steel',(.031,.035,.039),.72,.402,.33)
blue=finish('Blued flange',(.024,.029,.035),.78,.414,.39)
edge=finish('Burnished edge',(.101,.098,.096),.85,.372,.34)
pin=finish('Domed pin',(.041,.045,.046),.81,.369,.36)
rivet=finish('Dark satin pin',(.016,.018,.020),.77,.32,.218)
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

lacquer=finish('Black receiver lacquer',(.023,.026,.03),.6,.425,.15)
letter_metal=finish('Stamp shadow',(.006,.007,.008),.75,.514,.015)
pressed=finish('Side cartouche lacquer',(.03,.033,.036),.57,.423,.145)
polish=finish('Worn through finish',(.177,.166,.15),.84,.35,.24)
silk=finish('Moving part satin graphite',(.033,.037,.041),.79,.34,.176)
# The original UVs, hierarchy and moving parts stay in place. Limit the new
# coating to the visible side of the housing and the raised panel.
idx=len(obj.data.materials)
for m in [lacquer,pressed,rivet,pin]:obj.data.materials.append(m)
bm=bmesh.new();bm.from_mesh(obj.data)
seen=set()
for start in bm.verts:
 if start in seen:continue
 seen.add(start);q=[start];bag=[start]
 while q:
  v=q.pop()
  for e in v.link_edges:
   t=e.other_vert(v)
   if t not in seen:seen.add(t);q.append(t);bag.append(t)
 if len(bag)>1100 or len(bag)<12:continue
 xyz=np.array([v.co[:] for v in bag]);lo=xyz.min(0);hi=xyz.max(0)
 if lo[0]>-1.06 or lo[1]<-19. or hi[1]>8.3:continue
 fs={f for v in bag for f in v.link_faces};ids={f.material_index for f in fs}
 if ids=={0} and lo[1]<-18 and hi[1]>7 and lo[2]>.43 and hi[2]<4.90:
  for f in fs:
   if f.calc_center_median().x<-.6:f.material_index=idx
 elif ids=={0} and hi[0]<-.55 and lo[1]<-18 and -12.1<hi[1]<-11.5 and lo[2]>3.:
  for f in fs:f.material_index=idx+1
 elif ids.issubset({0,2}) and lo[2]>.66 and hi[2]<3.1 and hi[1]<-10. and hi[1]-lo[1]<.9:
  for v in bag:
   if v.co.x<-1.1:v.co.x=-1.094+(v.co.x+1.1)*.013
bm.to_mesh(obj.data);bm.free();obj.data.update()
native=b.data.objects.get('05 | action exterior and original handle')
# For this display version, use a rounded dark end. Keep the same motion track.
for ob in list(sc.objects):
 if ob.name.startswith(('Bolt | bevelled satin face','Bolt | handle root','Dust shade | pressed outline','Dust shade | draw bead')):
  ob.data.materials[0]=silk if ob.name.startswith('Bolt |') else blue
 if ob.name=='Bolt | handle root glint':ob.hide_render=True;ob.hide_set(True)
if native:
 native.hide_set(True);native.hide_render=True
 V=[];G=[];H=[];n=64
 sections=[(1.24,-15.476,.55,.379),(1.39,-15.5,.553,.384),(1.6,-15.51,.523,.391),(2.23,-15.65,.424,.395),(2.68,-15.748,.381,.422),(2.89,-15.803,.365,.444),(3.09,-15.883,.345,.45),(3.195,-15.904,.329,.419),(3.269,-15.911,.264,.358),(3.30,-15.915,.195,.282),(3.313,-15.915,.09,.13),(3.318,-15.915,.016,.019)]
 for j,(x,y,dy,dz) in enumerate(sections):
  for k in range(n):
   a=2*pi*k/n
   V.append((-x,y+dy*math.copysign(abs(cos(a))**.73,cos(a)),5.485+dz*math.copysign(abs(sin(a))**.73,sin(a))))
   if j:
    i=(j-1)*n+k;r=(j-1)*n+(k+1)%n
    G.append((i,r,r+n,i+n));H.append(1 if 7<=j<=9 else 0)
 G.extend([tuple(reversed(range(n))),tuple(range(len(V)-n,len(V)))]);H.extend([0,0])
 h=mesh('07 | rounded blued exterior',V,G,[silk,rivet],H,plate);h.parent=native.parent


# Display-only, single-surface stamped profile for the right side of the prop.
cy,cz=1.671,3.363
def step(x,a=0.,b=1.):
 t=min(1.,max(0.,(x-a)/(b-a)))
 return t*t*(3-2*t)
def ramp(x,r=.075):
 return 0. if x < -r else (x if x>r else (x+r)**2/(4*r))
def outline(u):
 if u<0.:
  w=sqrt(max(.0004,.704**2-u*u))
  return -w,w
 up=.704+.024*u+.958*ramp(u-1.597,.106)-1.094*ramp(u-2.292,.134)
 bot=-.704+.024*(u-ramp(u-6.9,.55))
 if u>9.235:
  d=.221-sqrt(max(.000001,.221**2-(u-9.235)**2))
  up-=d;bot+=d
 return bot,up
def emboss(u,v):
 lo,hi=outline(u)
 edgegap=max(0.,min(v-lo,hi-v,u+.705,9.457-u))
 frame=.012*step(edgegap,0.,.037)
 # A long, pressed triangular field over a shallow rib with a flat crown.
 rise=step(u,.338,1.07)*(1.-step(u,7.37,7.828))
 axis=-.139+.025*u
 span=.282-.012*u
 ridge=(1.-step(abs(v-axis),span*.47,span))*rise
 field=step(v-axis,span*.90,span*1.28)*step(hi-v,.1,.254)*step(u,1.61,2.4)*(1.-step(u,7.13,7.892))
 bead=(1.-step(hi-v,.065,.147))*step(u,.32,1.14)*(1.-step(u,7.5,8.15))
 shoulder=step(v-lo,.01,.068)*(1.-step(v-lo,.09,.187))*rise
 # One softly recessed pad with straight sides. No applique or extra cap.
 du=abs(u-8.556-.055*v)-(.507-.137*v-.144)
 dv=abs(v-.085+.087*(u-8.62))-(.338-.063*(u-8.62)-.144)
 q=math.hypot(max(0.,du),max(0.,dv))+min(0.,max(du,dv))-.144
 pad=-.032*(1.-step(q,-.074,.021))+.008*(1.-step(abs(q-.015),.004,.046))
 dimple=-.018*(1-step(math.hypot(u-9.227,v-.046),.04,.077))
 return 1.318+(.067*ridge-.021*field+.015*shoulder+.024*bead+frame-.012+pad+dimple)*step(v-lo,.018,.127)
def pt(u,v,x):
 return (-x,cy-u,cz-.107*u+v)
def lip(u):
 # Straight visible edge, radius only on plan-view corners. The bend is
 # lofted in the same vertex rows as the face and the full underside.
 amp=step(u,7.85,7.938)*(1.-step(u,9.144,9.222))
 radius=.007+.112*amp
 run=.004+amp*(.423-.118*(1-step(u,7.885,8.012))-.133*step(u,9.056,9.203))
 return radius,run
us=list(-.704*np.cos(np.linspace(.014,pi/2,45)))+list(np.linspace(.022,7.81,350))+list(np.linspace(7.818,9.235,218))+list(9.235+.221*np.sin(np.linspace(.045,pi/2-.01,28)))
P=[];F=[];M=[];ns=87
for j,u in enumerate(us):
 lo,hi=outline(u)
 R,L=lip(u)
 th=min(.102,(hi-lo)*.31)
 # Outside, bend and flat lip. Both radii meet the respective flats tangentially.
 xb=1.318;zc=lo+R+th;end=xb+R+L;corner=min(.021,L*.41,th*.36)
 row=[]
 for v in np.linspace(hi-.011,zc,ns):row.append((v,emboss(u,v)))
 row[-1]=(zc,xb)
 for a in np.linspace(0,pi/2,15)[1:]:row.append((zc-R*sin(a),xb+R*(1.-cos(a))))
 for a in np.linspace(0,pi/2,6):row.append((lo+th-corner*(1.-cos(a)),end-corner+corner*sin(a)))
 for a in np.linspace(pi/2,0,6):row.append((lo+corner*(1.-cos(a)),end-corner+corner*sin(a)))
 for a in np.linspace(pi/2,0,15):row.append((zc-(R+th)*sin(a),xb+R-(R+th)*cos(a)))
 back=xb-th
 row.append((hi-min(.018,th*.26),back));row.append((hi,back+min(.018,th*.26)))
 # Preserve a narrow upper catchlight.
 outer=row[0][1]
 row.extend([(hi,outer-.018),(hi-.004,outer-.006)])
 row[0]=(hi-.011,outer)
 n=len(row)
 P.extend(pt(u,v,x)for v,x in row)
 if j:
  start=(j-1)*n
  for k in range(n):
   r=(k+1)%n
   F.append((start+k,start+r,start+n+r,start+n+k))
   M.append(2 if (ns+18<=k<=ns+20 and 7.94<u<9.14) else (1 if ns+25<=k<n-2 else 0))
F.append(tuple(reversed(range(n))));F.append(tuple(range(len(P)-n,len(P))));M.extend([1,1])
main=mesh('07 | safety with continuous turned edge',P,F,[phos,blue,edge],M)
# End caps are hard, no smoothing from cap faces onto the fold.
for e in main.data.edges:
 a,c=e.vertices
 if max(a,c)<n or min(a,c)>=len(P)-n or (a%n==c%n and a%n==n-4):e.use_edge_sharp=True
# Raised circular head with a shallow, dark pressed centre and softened rings.
dome('07 | single rounded pivot',cy,cz,[(1.096,.474,0),(1.32,.489,0),(1.366,.531,0),(1.386,.516,2),(1.403,.489,1),(1.405,.454,0),(1.415,.407,0),(1.447,.379,1),(1.472,.349,2),(1.493,.304,1),(1.498,.256,1),(1.502,.198,1),(1.495,.18,2),(1.48,.163,0),(1.482,.135,0),(1.489,.014,1)], [blue,pin,satin],plate,96)
def dot(name,y,z,rad,projection,light=False):
 profile=[(1.097,rad*.90,0),(1.119,rad*1.06,0),(1.131,rad*1.02,0),(1.133,rad*.98,0),(1.132,rad*.922,1)]
 for a in np.linspace(.08,pi/2-.012,11):profile.append((1.132+projection*.715*sin(a),rad*.92*cos(a),1))
 dome(name,y,z,profile,[ox,pin if light else rivet])
dot('07 | receiver stud',6.513,3.984,.27,.122)
dot('07 | rear stud',5.951,1.388,.236,.124)
dome('07 | rear flush pin',5.981,2.639,[(1.131,.281,0),(1.266,.301,0),(1.30,.288,1),(1.31,.254,2),(1.317,.214,1),(1.32,.107,1),(1.321,.026,1)],[blue,pin,satin])
dot('07 | pivot neighbour',3.704,2.82,.222,.108)
dot('07 | lower receiver stud',-.48,1.39,.22,.071,True)
dot('07 | front stud',-5.735,1.61,.217,.087)
# Flat receiver witness circles. The larger one is subdued, with a crisp edge.
for y,z,rad in [(4.68,1.64,.108),(-4.31,1.84,.184)]:
 dome('07 | subdued flush head',y,z,[(1.094,rad,0),(1.123,rad,0),(1.131,rad*.963,0),(1.136,rad*.81,1),(1.137,rad*.55,1),(1.137,rad*.01,1)],[ox,satin])

# Matte black domes and shallow press marks visible in the photo references.
for y,z in [(-12.162,2.637),(-16.557,2.513),(-17.684,2.513)]:
 dot('07 | black front head',y,z,.346,.265)
for y,z,r,inner in [(-8.613,3.409,.24,lacquer),(-10.856,3.51,.228,lacquer),(-5.157,1.672,.179,pressed),(-6.393,1.361,.208,pressed)]:
 dome('07 | faint circular pressing',y,z,[(1.109,r,0),(1.122,r*1.032,0),(1.133,r*.973,0),(1.136,r*.918,0),(1.129,r*.824,1),(1.122,r*.703,1),(1.121,r*.02,1)],[lacquer,inner])

# Dark stamping with an offset glint on the edge of the impression.
def stamp(text,y,z,size,depth=1.120,bold=False):
 for level,mat in enumerate((polish,letter_metal)):
  cu=b.data.curves.new('Metal impression','FONT');cu.body=text
  cu.font=b.data.fonts.load('C:/Windows/Fonts/'+('arialbd.ttf' if bold else ('arial.ttf' if text.startswith('SAIGA') else 'consola.ttf')),check_existing=True)
  cu.align_x='CENTER';cu.align_y='CENTER';cu.size=size;cu.space_character=1.08
  cu.extrude=.0008;cu.bevel_depth=.00125;cu.bevel_resolution=2
  o=b.data.objects.new('07 | stamp '+text,cu);fine.objects.link(o)
  o.location=(-depth-.0035-.004*level,y+.003*(1-level),z-.011*(1-level));o.rotation_mode='QUATERNION'
  o.rotation_quaternion=Matrix(((0,0,-1),(-1,0,0),(0,1,0))).to_quaternion()
  cu.materials.append(mat)
stamp('S',-8.545,4.018,.636)
stamp('F',-8.323,1.569,.611)
stamp('SAIGA-12K',-14.779,3.989,.724,1.288,False)
stamp('12/76  18,3',-14.302,2.551,.438)
rand=random.Random(701)
# The arc is part of the painted surface shader.
for i in range(93):
 u=rand.uniform(.22,9.023);span=rand.uniform(.014,.254);v=rand.uniform(.016,.037)
 l=[]
 for j in range(7):
  ux=u+span*j/6;lo,hi=outline(ux)
  t=(hi-v) if i%2 else (lo+.138+v)
  if i%2==0 and ux>7.67:break
  t+=rand.uniform(-.002,.002)
  l.append(pt(ux,t,emboss(ux,t)+.002))
 if len(l)>1:stroke('07 | rubbed rim',l,rand.uniform(.0025,.0066),polish if i%3 else satin)
for i in range(38):
 u=rand.uniform(7.985,8.988);s=rand.uniform(.011,.122);dt=rand.uniform(.014,.032)
 l=[]
 for j in range(7):
  ux=u+s*j/6;lo,_=outline(ux);R,L=lip(ux)
  l.append(pt(ux,lo+.102-dt,1.319+R+L))
 stroke('07 | shelf contact',l,rand.uniform(.0019,.005),polish)
for i in range(96):
 y=rand.uniform(-17.6,6.04);z=rand.uniform(.72,4.55)
 length=rand.uniform(.034,.421);slope=rand.uniform(-.14,.16)
 if i%4==0:slope=rand.uniform(-1.42,1.42);length*=.48
 pts=[(-1.122,y-length*j/7,z+length*slope*j/7+rand.uniform(-.003,.003))for j in range(8)]
 width=rand.uniform(.0018,.0066)
 # Only add surface wear within the stamped face, inset from the silhouette.
 def on_panel(pt):
  hit,p,n,idx=obj.ray_cast(Vector((-1.17,pt[1],pt[2])),Vector((1.,0,0)),distance=.09)
  return hit and abs(p.x+1.12)<.0008 and n.x<-.99
 if all(on_panel(t) for t in pts) and min(t[2] for t in pts)>1.26:
  stroke('07 | handling wear',pts,width,edge if i%5 else satin)

sideCam=detail.copy();sideCam.data=detail.data.copy();sideCam.name='07 | Low angle';fine.objects.link(sideCam)
direction=Vector((-1.,-.64,-.36)).normalized()
sideCam.location=Vector((-1.3,-6.825,2.947))+direction*31.65
sideCam.rotation_mode='QUATERNION';sideCam.rotation_quaternion=direction.to_track_quat('Z','Y')@Matrix.Rotation(-.07,3,'Z').to_quaternion()
sideCam.data.lens=87;sideCam.data.dof.focus_distance=31.57;sideCam.data.dof.aperture_fstop=.204
if '--render' in sys.argv:
 if not proof:
  sc.frame_set(1);sc.camera=hero;spec.hide_render=True
  sc.render.resolution_x=3840;sc.render.resolution_y=2160;sc.render.use_border=False
  sc.render.filepath=str(review/'S12K_Factory07.png')
  b.ops.file.pack_all();b.ops.wm.save_as_mainfile(filepath=str(dest/'S12K_Photo07.blend'),compress=True)
 render(detail,'S12K_Lever07',65,crop=True)
 render(sideCam,'S12K_Fold07',1,2304,1152)
 if not proof:render(detail,'S12K_Closed07',1,3024,1701)
 if not proof:render(hero,'S12K_Factory07',1,3840,2160)
