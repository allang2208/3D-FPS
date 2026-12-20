"""S12K editorial model, fifth study. Exterior only for a virtual prop.
Work on an independent copy of the Photo04 scene without changing the shipped mesh or animation."""
import bpy as b,bmesh,os,math,sys,random
from pathlib import Path
from mathutils import Vector,Matrix
from math import pi,sin,cos,sqrt,exp
T=Path(__file__).resolve().parent
F=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=F/'SourceAssets/Weapons'/T.name;V=F.parent/'ArtReviews'/T.name
W=T.parents[1]/'Work'/T.name/'Photo05'
dest=A/'Photo05';review=V/'Photo05'
for p in (W,dest,review):p.mkdir(exist_ok=True,parents=True)
b.ops.wm.open_mainfile(filepath=str(A/'Photo04'/'S12K_Photo04.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;obj=b.data.objects['Saiga12K_SurfaceRebuilt']
sc.cycles.device='GPU';prefs=b.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
if not any(d.use for d in prefs.devices):sc.cycles.device='CPU'
random.seed(2518)
proof='--proof' in sys.argv
sc.cycles.samples=10 if proof else 54
sc.cycles.adaptive_threshold=.014 if proof else .008
sc.cycles.use_denoising=True
sc.render.resolution_percentage=100
sc.render.use_file_extension=True
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_depth='8'
sc.render.filter_size=1.03
sc.render.film_transparent=False
import numpy as np

import json,hashlib
from mathutils.bvhtree import BVHTree
from mathutils import Matrix,Vector
from collections import Counter
src=json.loads((W/'compressed_tracks.json').read_text())
rate=src['fps']
source=src['data'];profile='base'
modes=('draw_first','fire','fire_ads','reload_empty','reload_empty_ext','reload_empty_drum')
q={}
for f,bank in source.items():
 q[f]={}
 for k in modes:
  samples=np.array(bank[k]['values'])
  q[f][k]=-(samples[:,1]-bank['idle']['values'][0][1])*100.
ds=np.hstack([v for fam in q.values()for v in fam.values()])
stroke=round(float(ds.max()),3)
def layer(name):
 c=b.data.collections.new('05 | '+name);sc.collection.children.link(c);return c
still=layer("Window recess")
slide=layer("Sliding shade")
carrier=layer("Animated bolt skin")
helpers=layer("Motion reference and cameras")
def move(o,layer):
 for c in list(o.users_collection):c.objects.unlink(o)
 layer.objects.link(o)
def empty(name,lay):
 a=b.data.objects.new(name,None);lay.objects.link(a);a.empty_display_size=.37
 return a
motor=empty('WPN_bolt | R2 compressed',carrier);shade=empty('05 | shade motion',slide)
def mats(name):
 m=b.data.materials.get(name)
 if not m:raise RuntimeError(name)
 return m
print('metal',[(m.name,m.users) for m in b.data.materials if 'Details' in m.name])
# Hide the old photographic stand-ins and retain the native surface UVs.
for a in list(sc.objects):
 if a.name.startswith(('Deep oxide','Rail shadow','Lip highlight','Bolt grain')):
  a.hide_render=True;a.hide_set(True)
# Work on the isolated Photo04 mesh data. Separate the visible donor moving shell
# with its material assignments. Capped silhouettes replace buried guide proxies.
def islands(bm):
 seen=set()
 for point in bm.verts:
  if point in seen:continue
  seen.add(point);ls=[point];stack=[point]
  while stack:
   p=stack.pop()
   for ed in p.link_edges:
    v=ed.other_vert(p)
    if v not in seen:ls.append(v);stack.append(v);seen.add(v)
  yield ls
def reshape(m,extract):
 bm=bmesh.new();bm.from_mesh(m)
 drop=[]
 for group in islands(bm):
  v=np.array([a.co[:] for a in group]);lo=v.min(0);hi=v.max(0)
  mi={f.material_index for a in group for f in a.link_faces}
  iscar=mi=={7} and lo[0]<-2.95
  patch=mi=={0} and lo[2]>5.49 and hi[2]>7.70 and hi[1]<-2.6 and lo[1]>-8.55 and hi[0]<.29
  if extract:
   if not iscar:drop+=group;continue
   for a in group:
    x,y,z=a.co
    # Camera-side silhouette only. Retain the donor hand contact and the
    # small edge ribs, isolate the inner skin from the static backplate.
    # Match the original grip silhouette and trim only at the rim.
    t0=float(np.clip((-x-1.28)/.61,0.,1.))
    y0=-15.438+(y+16.576)*.29
    y=y0+(y+.305-y0)*t0
    z=5.041+(z-4.816)*.761
    a.co=(x,y,z)
  elif mi=={7} or patch:
   drop+=group
   if patch:print('retire proxy',len(group))
 if drop:bmesh.ops.delete(bm,geom=drop,context='VERTS')
 if extract:
  cut=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-6,plane_co=(-1.292,0,0),plane_no=(1,0,0),clear_outer=True)
  holes=[e for e in cut['geom_cut'] if isinstance(e,bmesh.types.BMEdge) and e.is_boundary]
  if holes:
   for face in bmesh.ops.holes_fill(bm,edges=holes,sides=0)['faces']:face.material_index=7
 bm.normal_update();bm.to_mesh(m);bm.free();m.update()
native=obj.copy();native.data=obj.data.copy();native.name='05 | action exterior and original handle';carrier.objects.link(native)
reshape(native.data,True);reshape(obj.data,False);native.parent=motor
print('native',len(native.data.vertices),len(native.data.polygons))
if len(native.data.vertices)<200:raise RuntimeError('carrier skin')

# Game prop finishes share the hero shot's colour management. Directional
# polish is bound to the object, so it travels with the moving face.
def finish(name,tint,metallic,roughness,wear):
 m=b.data.materials.new('05 | '+name);m.use_nodes=True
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
 scratches=op('ADD',times(n1,8.1),-5.73,True)
 brushed=times(scratches,op('ADD',times(n0,4.1),-1.74,True))
 highlights=times(plus(times(edge,plus(n2,.075)),times(brushed,.5)),wear)
 basecolor=mix(color(.47),color(1.48),plus(times(n0,.63),times(stripe,.36)))
 # Break up the flat highlights with irregular, shallow polish and short scuffs.
 fleck=noise(9.,(1.,.78,1.),3.4)
 haze=noise(2.3,(1.,.32,1.),3.6)
 rub=op('ADD',times(plus(stripe,fleck),2.9),-3.94,True)
 spot=times(op('ADD',times(fleck,9.7),-6.9,True),op('ADD',times(haze,5.8),-2.89,True))
 highlights=plus(highlights,plus(times(rub,.32),times(spot,.242)))
 basecolor=mix(basecolor,color(.21),times(op('ADD',times(haze,3.5),-1.65,True),.35))
 put(bs,'Base Color',mix(basecolor,(.364,.347,.322,1),highlights));put(bs,'Metallic',metallic)
 put(bs,'Roughness',plus(roughness,plus(times(plus(stripe,-.5),.157),plus(times(plus(fleck,-.5),.36),times(highlights,-.21)))))
 bump=node('Bump');put(bump,'Height',plus(times(n2,.52),times(n1,.48)));put(bump,'Strength',.17);put(bump,'Distance',.025)
 put(bs,'Normal',bump.outputs[0])
 for i,n in enumerate(N):
  if n not in (bs,N['Material Output']):n.location=(-2200+246*(i//7),650-265*(i%7))
 return m
film=finish('Oil blue steel | shield',(.044,.055,.069),.697,.442,.5)
edge=finish('Handled edges',(.155,.164,.168),.85,.328,.61)
ox=finish('Recessed oxide',(.041,.052,.059),.71,.465,.22)
blued=finish('Matte steel',(.053,.062,.070),.72,.399,.3)
steel=finish('Worn longitudinal satin',(.128,.139,.146),.812,.371,.45)
lightwear=finish('Glint',(.266,.269,.267),.91,.31,.33)
native.data.materials[7]=steel
def bevel(o,r):
 if r<=0:return
 md=o.modifiers.new('Rolled glints','BEVEL');md.width=r;md.segments=4;md.limit_method='ANGLE';md.angle_limit=.39;md.harden_normals=True
 md=o.modifiers.new('Face weighted normals','WEIGHTED_NORMAL');md.keep_sharp=True
def polygon(name,x0,x1,contour,m,r=.02,l=still):
 vs=[(x,y,z)for x in (x0,x1)for y,z in contour];n=len(contour)
 fs=[list(range(n))[::-1],list(range(n,n*2))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
 me=b.data.meshes.new(name);me.from_pydata(vs,[],fs)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free();me.update()
 o=b.data.objects.new(name,me);l.objects.link(o);o.data.materials.append(m)
 if l==slide:o.parent=shade
 if l==carrier:o.parent=motor
 bevel(o,r)
 return o
def strip(name,x,y,z,dx,dy,dz,m,r=.018,l=still):
 a,b1,c,d=y-dy*.5,y+dy*.5,z-dz*.5,z+dz*.5
 return polygon(name,x-.5*dx,x+.5*dx,[(a,c),(b1,c),(b1,d),(a,d)],m,r,l)
# Interior reveal. Staggered matte planes give the open position genuine
# parallax. This is deliberately a visual insert, with no internal mechanism.
polygon('Deep liner',.545,.74,[(-16.38,4.30),(.75,4.30),(.75,6.87),(-16.38,6.87)],ox,.055)
polygon('Back wall facets',.416,.544,[(-15.52,4.71),(-5.06,4.71),(-4.75,5.05),(-4.75,6.48),(-14.95,6.48),(-15.52,6.21)],blued,.055)
strip('Shadow ledge',.223,-8.0,6.55,.45,15.78,.221,blued,.038)
strip('Recess upper return',.171,-8.12,6.402,.306,15.13,.104,edge,.026)
strip('Sill',.197,-7.85,4.746,.42,15.7,.316,blued,.04)
strip('Sill glint',.117,-7.81,4.958,.259,15.0,.088,edge,.016)
polygon('Inner upper shadow',.137,.41,[(-15.68,5.64),(-15.39,5.86),(-5.81,5.86),(-5.32,6.19),(-15.68,6.19)],ox,.028)
polygon('Front window return',-.405,.36,[(-16.395,4.9),(-15.91,4.9),(-15.82,5.19),(-15.82,6.23),(-16.395,6.38)],blued,.037)
# Recessed following flap: a separate visible skin in front of the rear of the bolt.
polygon('Dust shade | pressed outline',-1.048,-.984,[(-7.202,4.909),(-7.083,4.86),(.058,4.86),(.173,5.064),(.173,6.07),(-.20,6.311),(-1.254,6.545),(-6.744,6.545),(-7.135,6.39),(-7.202,6.249)],film,.026,slide)
polygon('Dust shade | upper turned edge',-1.077,-1.047,[(-7.152,6.323),(-6.695,6.449),(-1.222,6.449),(-.652,6.289),(-.655,6.255),(-1.282,6.34),(-6.680,6.34)],blued,.012,slide)
polygon('Dust shade | draw bead',-1.073,-1.045,[(-6.77,5.282),(-6.625,5.452),(-1.56,5.452),(-1.296,5.329),(-1.40,5.303),(-6.57,5.265)],film,.012,slide)
polygon('Dust shade | lap',-1.073,-1.047,[(-7.192,4.98),(-7.064,4.98),(-7.064,6.287),(-7.192,6.254)],edge,.009,slide)
strip('Pressed lower hem',-1.056,-3.585,4.981,.033,6.84,.073,blued,.012,slide)
# The moving face is held in a second optical layer. All new trims share its transform.
polygon('Bolt | bevelled satin face',-.957,-.834,[(-15.96,5.00),(-6.066,5.00),(-5.868,5.215),(-5.868,5.627),(-6.078,5.862),(-14.899,5.862),(-15.151,5.714),(-15.96,5.714)],steel,.035,carrier)
polygon('Bolt | reflected top plane',-.860,-.643,[(-15.92,5.72),(-6.134,5.72),(-5.975,5.894),(-5.975,6.426),(-6.070,6.505),(-15.815,6.505),(-15.92,6.38)],blued,.04,carrier)
strip('Bolt | polished edge',-.916,-10.182,5.907,.072,7.951,.073,edge,.026,carrier)
strip('Bolt | upper return',-.864,-10.612,6.176,.053,8.052,.189,film,.022,carrier)

polygon('Bolt | handle root',-1.386,-.823,[(-15.434,5.144),(-15.363,5.045),(-14.282,5.045),(-14.119,5.151),(-14.119,5.593),(-14.287,5.661),(-15.434,5.661)],film,.041,carrier)
strip('Bolt | handle root glint',-1.389,-14.736,5.424,.062,.959,.072,steel,.023,carrier)

# Small tonal breaks in the rear wall and broken highlights on the shade.
polygon('Interior | half tone reveal',.227,.406,[(-13.95,5.055),(-6.22,5.055),(-5.87,5.255),(-6.24,5.591),(-13.49,5.591),(-13.95,5.42)],film,.056)
polygon('Interior | stepped return',.179,.251,[(-14.91,5.058),(-14.013,5.058),(-13.54,5.348),(-13.96,5.737),(-14.91,5.737)],blued,.036)
strip('Interior | wear line',.223,-9.98,5.145,.03,6.826,.056,steel,.013)
strip('Interior | undercut',.137,-10.12,5.755,.039,6.612,.048,blued,.012)
strip('Interior | break',.231,-5.46,5.339,.131,.187,.632,film,.042)
for n in range(26):
 y=random.uniform(-6.96,-2.0)
 z=random.choice([5.088,5.57,6.164,6.283])+random.uniform(-.034,.034)
 span=random.uniform(.061,.68)
 gap=random.uniform(.0017,.0063)
 polygon('Shade | worn finish',-1.049,-1.046,[(y,z),(y+span*.29,z+gap),(y+span,z+gap*.25),(y+span*.42,z-gap*.6)],edge if n%3 else blued,0,slide)
for n in range(21):
 y=random.uniform(-13.97,-7.59)
 z=random.choice([5.104,5.246,5.74])+random.uniform(-.052,.052)
 span=random.uniform(.04,.45)
 polygon('Bolt | worn finish',-.958,-.955,[(y,z),(y+span*.36,z+.004),(y+span,z+.003),(y+span*.42,z-.003)],lightwear if n%4 else film,0,carrier)

# Drive all clips with the one local visual axis extracted from the installed project.
factor=.528
def motion(value):
 motor.location.y=float(value)
 shade.location.y=float(value)*factor
def geometry(o,dg):
 ob=o.evaluated_get(dg);me=ob.to_mesh();me.calc_loop_triangles()
 mat=ob.matrix_world.copy()
 verts=[tuple(mat@v.co)for v in me.vertices]
 faces=[];labels=[]
 names=['Body','StockPad','Fasteners','Barrel','GasTube','ReceiverCover','ReceiverInterior','Bolt','Handguard','MagRelease','Magazine','RearGrip','Safety','ShellBrass','ShellPlastic','Stock','Trigger','LaserMark']
 for tri in me.loop_triangles:
  vids=tuple(tri.vertices)
  if o==obj:
   pts=[verts[i] for i in vids]
   if min(p[2] for p in pts)>7.78 or max(p[2] for p in pts)<4.58 or min(p[1] for p in pts)>8.1 or max(p[1] for p in pts)<-17.3:continue
  faces.append(vids);labels.append(names[tri.material_index] if o==obj else o.name)
 ob.to_mesh_clear()
 return verts,faces,labels
def gather(group,dg):
 verts=[];tris=[];labels=[]
 for o in group:
  if o.type not in ('MESH','CURVE','FONT') or o.hide_render:continue
  ps,fs,ls=geometry(o,dg)
  if not fs:continue
  s=len(verts);verts.extend(ps);tris.extend([tuple(s+i for i in f) for f in fs]);labels.extend(ls)
 return np.array(verts),tris,labels
def collision():
 motion(0);b.context.view_layer.update();dg=b.context.evaluated_depsgraph_get()
 area=[]
 for o in sc.objects:
  if o.type not in ('MESH','CURVE','FONT') or o.hide_render or o in list(carrier.objects)+list(slide.objects):continue
  if o==obj:area.append(o);continue
  box=np.array([tuple(o.matrix_world@Vector(p))for p in o.bound_box])
  a,bx=box.min(0),box.max(0)
  if a[0]>.12 or bx[0]<-3.72 or a[1]>8. or bx[1]<-17.2 or a[2]>7.78 or bx[2]<4.58:continue
  area.append(o)
 fixed=gather(area,dg);moving=gather(carrier.objects,dg);flap=gather(slide.objects,dg)
 def bvh(block,t):return BVHTree.FromPolygons((block[0]+[0.,t,0.]).tolist(),block[1],all_triangles=True,epsilon=.00001)
 F0=bvh(fixed,0)
 counts={};ranges={};sample=0
 grid=np.unique(np.r_[ds.round(7),np.linspace(ds.min(),ds.max(),933)])
 for d in grid:
  sample+=1
  B0=bvh(moving,float(d));D0=bvh(flap,float(d)*factor)
  for group,pair,A,B in [('carrier vs housing',B0.overlap(F0),moving,fixed),('shade vs housing',D0.overlap(F0),flap,fixed),('carrier vs shade',B0.overlap(D0),moving,flap)]:
   if not pair:continue
   for key in {group+' | '+A[2][i]+' / '+B[2][j] for i,j in pair}:
    counts[key]=counts.get(key,0)+1
    if key not in ranges:ranges[key]=[float(d),float(d)]
    ranges[key][1]=float(d)
 print('SWEEP',sample,[(k,v,tuple(round(k1,3) for k1 in ranges[k])) for k,v in counts.items()],flush=True)
 report=dict(method='Triangle BVH on evaluated mesh groups in local animation space, including sampled poses and uniform in-betweens',poses=sample,fps=rate,configs=list(q),clocks=modes,raw_samples=len(ds),crossing_samples=counts,ranges=ranges,fixed_objects=[o.name for o in area],tracks={k:len(v) for k,v in q['base'].items()})
 (W/'sweep.json').write_text(json.dumps(report,indent=2),'utf8')
 return not counts
if '--sweep' in sys.argv:
 good=collision()
 if not good:print('NEEDS_CLEARANCE')

hero=sc.camera
def shot(name,center,ray,distance,twist,lens,fstop):
 o=hero.copy();o.data=hero.data.copy();o.name=name;helpers.objects.link(o)
 d=Vector(ray).normalized();o.location=Vector(center)+d*distance
 o.rotation_mode='QUATERNION'
 o.rotation_quaternion=d.to_track_quat('Z','Y')@Matrix.Rotation(twist,3,'Z').to_quaternion()
 o.data.lens=lens;o.data.dof.focus_distance=distance;o.data.dof.aperture_fstop=fstop
 return o
detail=shot('05 | Action close-up',(-1.,-8.18,4.68),(-1.,-.193,.329),55.,-.176,75.,.173)
edgecam=shot('05 | Close-up looking forward',(-1.02,-4.28,5.251),(-1.,.53,.203),35.,-.174,73.,.143)
def light(name,pt,target,power,w,h,tint):
 l=b.data.lights.new(name,'AREA');l.energy=power;l.shape='RECTANGLE';l.size=w;l.size_y=h;l.color=tint
 o=b.data.objects.new(name,l);helpers.objects.link(o);o.location=pt;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
 return o
spec=light('05 | narrow fill',(-17,-1,10),(-1.,-5.,5.1),366,14,4.3,(.859,.937,1.))
spec.hide_render=True
def animate():
 sc.render.fps=60;sc.render.fps_base=1
 sc.frame_start=1;sc.frame_set(1)
 at=25;timeline={};ctrl=[motor,shade]
 for ob in ctrl:ob.animation_data_clear()
 def push(frame,val):
  motion(val)
  for item in ctrl:item.keyframe_insert(data_path='location',index=1,frame=frame,group='Receiver')
 push(1,0.)
 for k in modes:
  ar=q[profile][k];dur=(len(ar)-1)*60/rate
  timeline[k]=dict(first=at,last=at+dur,peak=at+np.argmax(ar)*60./rate)
  sc.timeline_markers.new(k,frame=at)
  for i,v in enumerate(ar):push(at+i*60./rate,float(v))
  at+=math.ceil(dur)+22
  push(at-2,0)
 sc.frame_end=at
 for item in ctrl:
  action=item.animation_data.action
  action.name='Photo05 | '+item.name
  for ll in action.layers:
   for st in ll.strips:
    for bag in st.channelbags:
     for fc in bag.fcurves:
      for point in fc.keyframe_points:point.interpolation='LINEAR'
      fc.update()
 (W/'timeline.json').write_text(json.dumps(timeline,indent=2),'utf8')
 # Compare the authored animation channels directly against the exact
 # compressed game samples. Report the small spread between grip variants.
 errors={}
 for k in modes:
  tx=timeline[k]['first']+np.arange(len(q[profile][k]))*60./rate
  report={}
  for item,gain in [(motor,1.),(shade,factor)]:
   curves=[fc for layer in item.animation_data.action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves if fc.data_path=='location' and fc.array_index==1]
   sample=np.array([curves[0].evaluate(float(v)) for v in tx])
   report[item.name]=float(max(abs(sample-q[f][k]*gain).max() for f in q))
  errors[k]=report
 (W/'curves.json').write_text(json.dumps(errors,indent=2),'utf8')
 print('FITTED_CURVE_ERROR',max(v for info in errors.values()for v in info.values()),flush=True)
 sc.frame_set(1)
 return timeline
def render(o,name,x,y):
 sc.camera=o
 sc.render.resolution_x=x;sc.render.resolution_y=y
 sc.render.filepath=str((W if proof else review)/('S12K_'+name+'05.png'))
 b.ops.render.render(write_still=True)
if '--shots' in sys.argv:
 timeline=animate()
 sc.render.use_persistent_data=True
 def pose(k,t):
  f=timeline[k]['first']+t*60./rate
  sc.frame_set(int(f),subframe=f-int(f))
 if not proof:
  sc.camera=hero;sc.render.resolution_x=3840;sc.render.resolution_y=2160
  sc.render.filepath=str(review/'S12K_Factory05.png')
  b.ops.file.pack_all();b.ops.wm.save_as_mainfile(filepath=str(dest/'S12K_Photo05.blend'),compress=True)
  render(hero,'Factory',3840,2160)
 spec.hide_render=False
 render(detail,'Closed',1428 if proof else 3024,804 if proof else 1701)
 render(edgecam,'Shade',1152 if proof else 2560,648 if proof else 1440)
 pose('draw_first',int(np.argmax(q[profile]['draw_first'])))
 render(detail,'Open',1428 if proof else 3024,804 if proof else 1701)
 pose('fire',13)
 render(detail,'Returning',1428 if proof else 3024,804 if proof else 1701)
