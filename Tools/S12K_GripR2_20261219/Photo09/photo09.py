"""Photo09. Left receiver cosmetic re-sculpt in a copy of the approved Blender review scene.
Use the V8 V9-hand inspection pose and camera without recasting the presentation rig.
"""
import bpy as b,bmesh,os,numpy as np,math,sys,random,json
from pathlib import Path
from math import pi,tau,cos,sin,sqrt,atan2,exp
from mathutils import Vector,Matrix,Quaternion
Z=Path(__file__).resolve().parent.parent
P=Z.parents[1];O=P/'Work'/Z.name;G=O/'Game07';W=O/'Photo09'
base=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=base/'SourceAssets/Weapons'/Z.name;dest=A/'Photo09';rev=base.parent/'ArtReviews'/Z.name/'Photo09'
b.ops.wm.open_mainfile(filepath=str(A/'Photo08/S12K_Photo08.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;sc.frame_set(1)

args=sys.argv[sys.argv.index('--')+1:]
tiny='--proof' in args
for path in [W,rev,dest]:path.mkdir(exist_ok=True,parents=True)
def collection(label):
 c=b.data.collections.new('09 | '+label);sc.collection.children.link(c);return c
rail=collection('Side profile');heads=collection('Fastener heads');studio=collection('Local review')
old=b.data.collections['08 | 02   Left profile and proof marks']
# Remove the V8 four plates, the simulated ring and their displaced pin heads
# only in this file. The stamped receiver, trim and all other parts remain unchanged.
retired=['Low carriage','Rail | swept foot','Rail | bevel crown','Rail | return','Rail | runout',
 'Seat.005','Recessed bushing.003','Interior.003','Seat.006','Rounded rivet.001',
 'Seat.007','Rounded rivet.002','Seat.008','Pin.001','Press mark','Seat.009','Pin.002','Press mark.001']
for label in retired:
 ob=old.objects.get(label)
 if not ob:raise ValueError('Unexpected source model '+label)
 b.data.objects.remove(ob,do_unlink=True)
def mesh(name,v,faces,mat,c,soft=True,bevel=0,mi=None):
 me=b.data.meshes.new(name);me.from_pydata(v,[],faces)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 bm.to_mesh(me);bm.free();me.update()
 o=b.data.objects.new(name,me);c.objects.link(o)
 for m in mat if isinstance(mat,(tuple,list)) else [mat]:me.materials.append(m)
 if mi is not None:me.polygons.foreach_set('material_index',mi)
 if soft:me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
 if bevel>0:
  md=o.modifiers.new('Edge roll','BEVEL');md.width=bevel;md.segments=4;md.harden_normals=True;md.limit_method='ANGLE';md.angle_limit=.38;md.use_clamp_overlap=True
  md=o.modifiers.new('Broad faces','WEIGHTED_NORMAL');md.keep_sharp=True;md.weight=65
 return o
def loft(name,rows,m,c,smooth=True,bev=0,closed=True,wrap=False,faceset=None):
 n=len(rows[0]);f=[];idx=[]
 for j in range(len(rows) if wrap else len(rows)-1):
  s=j*n;r=((j+1)%len(rows))*n
  for k in range(n):
   i=(k+1)%n;f.append((s+k,s+i,r+i,r+k));idx.append(faceset(j,k)if faceset else 0)
 if closed and not wrap:
  f.extend([tuple(reversed(range(n))),tuple(range((len(rows)-1)*n,len(rows)*n))]);idx.extend([0,0])
 return mesh(name,[p for row in rows for p in row],f,m,c,smooth,bev,idx if faceset else None)
def panel(name,x1,x2,yz,m,c,bev=.026):
 return loft(name,[[(x,y,z)for y,z in yz]for x in (x1,x2)],m,c,True,bev)
def block(name,p,d,m,c,bv=.031):
 x,y,z=p;X,Y,H=[v*.5 for v in d]
 return panel(name,x-X,x+X,[(y-Y,z-H),(y+Y,z-H),(y+Y,z+H),(y-Y,z+H)],m,c,bv)
def lathe(name,center,axis,pr,m,c,n=72,bev=0,wrap=False,face=None):
 x,y,z=center
 def point(a,u,v):return (x+a,y+u,z+v) if axis==0 else (x+u,y+a,z+v) if axis==1 else (x+u,y+v,z+a)
 rows=[[point(a,r*cos(tau*j/n),r*sin(tau*j/n))for j in range(n)]for a,r in pr]
 return loft(name,rows,m,c,True,bev,True,wrap,face)
def pin(name,pt,axis,r,thick,m,c,bev=.015,n=48):
 return lathe(name,pt,axis,[(-thick/2,r),(thick/2,r)],m,c,n,bev)
def coat(name,shade,metal,rough,grain=.18,wear=.17,orient=(1.,1.,1.),floor=False):
 m=b.data.materials.new('09 | '+name);m.use_nodes=True
 nt=m.node_tree;n=nt.nodes;bs=n.get('Principled BSDF')
 def new(cls):return n.new('ShaderNode'+cls)
 def put(a,key,v):
  if isinstance(v,b.types.NodeSocket):nt.links.new(v,a.inputs[key])
  else:a.inputs[key].default_value=v
 def mathf(op,a,y,cl=False):
  d=new('Math');d.operation=op;put(d,0,a);put(d,1,y);d.use_clamp=cl;return d.outputs[0]
 def mul(a,y):return mathf('MULTIPLY',a,y)
 def plus(a,y):return mathf('ADD',a,y)
 def lim(a,scale,t):return mathf('ADD',mul(a,scale),-scale*t,True)
 def mix(x,y,z):
  d=new('MixRGB');put(d,0,z);put(d,1,x);put(d,2,y);return d.outputs[0]
 def color(f):return tuple(v*f for v in shade)+(1.,)
 tex=new('TexCoord').outputs['Object']
 def noise(scale,vec=(1.,1.,1.),detail=3,rough=.61):
  v=new('VectorMath');v.operation='MULTIPLY';put(v,0,tex);put(v,1,vec)
  a=new('TexNoise');put(a,'Vector',v.outputs[0]);put(a,'Scale',scale);put(a,'Detail',detail);put(a,'Roughness',rough);return a.outputs['Fac']
 soft=noise(.65,orient,4);pore=noise(12.,(1.,.88,.91),3.7,.68)
 mid=noise(3.3,orient,3.8);small=noise(57.,(1.,1.,1.),1.6,.62)
 streak=noise(19.5,(1.,.018,1.),2.8)
 fleck=mul(lim(streak,10.25,.638),lim(mid,6.,.458))
 point=new('NewGeometry').outputs['Pointiness']
 polish=mul(lim(point,12.0,.504),mul(wear,plus(.23,pore)))
 scratches=mul(mul(fleck,.69),wear)
 patina=noise(7.,(.69,.51,1.),4.3,.64)
 fineWear=mul(lim(plus(streak,patina),5.7,1.314),mul(lim(soft,6.,.331),wear))
 mask=plus(polish,plus(fineWear,scratches))
 tint=mix(color(.27),color(1.74),plus(mul(soft,.62),mul(mid,.38)))
 tint=mix(tint,color(.36),mul(lim(soft,6,.503),.22))
 tint=mix(tint,(.31,.296,.262,1)if metal>.24 else (.116,.098,.079,1),mask)
 put(bs,'Base Color',tint);put(bs,'Metallic',metal)
 rr=plus(rough,plus(mul(plus(pore,-.5),.485),mul(plus(soft,-.5),.221)))
 put(bs,'Roughness',plus(rr,plus(mul(mask,-.193),mul(plus(mid,-.5),.267))))
 ht=plus(mul(pore,.73),plus(mul(small,.27),mul(streak,.13 if metal>.24 else .018)))
 if floor:
  # Skewed cross weave in the two principal directions on the fabric.
  def weave(axis):
   q=new('TexWave');q.wave_type='BANDS';q.bands_direction=axis;put(q,'Vector',tex);put(q,'Scale',3.8 if axis=='Y' else 4.2);put(q,'Distortion',1.12);put(q,'Detail',2.);return q.outputs[0]
  ht=plus(mul(ht,.71),mul(weave('Y'),weave('Z')))
 bump=new('Bump');put(bump,'Height',plus(ht,mul(fleck,-.105)));put(bump,'Strength',grain if floor else (grain*1.83 if metal>.24 else grain*1.15));put(bump,'Distance',.051 if metal>.24 else .051);put(bs,'Normal',bump.outputs[0])
 if metal<.2:put(bs,'Specular IOR Level',.33)
 if floor:put(bs,'Sheen Weight',.15)
 for i,node in enumerate(n):
  if node not in (bs,n.get('Material Output')):node.location=(-1940+235*(i//8),510-253*(i%8))
 return m

black=coat('Oxidised machined steel',(.024,.026,.029),.684,.376,.141,.141,(1.,.27,.94))
satin=coat('Satin flats',(.033,.035,.037),.752,.392,.128,.15,(1.,.47,1.))
edge=coat('Edge burnish',(.072,.071,.070),.811,.318,.105,.13,(1.,.156,1.))
recess=coat('Shaded relief',(.0074,.0082,.009),.56,.567,.133,.037)
stud=coat('Domed carbon steel',(.019,.021,.023),.67,.333,.211,.19)
flush=coat('Satin witness',(.071,.068,.061),.78,.409,.137,.085)

# Work in viewmodel coordinates. Dimensions are visual approximations for this prop.
def blend_corner(vertices):
 curve=[]
 for i,(u,d,rad) in enumerate(vertices):
  a=np.array([u,d]);L=np.array(vertices[i-1][:2])-a;R=np.array(vertices[(i+1)%len(vertices)][:2])-a
  delta=min(rad,np.linalg.norm(L)*.46,np.linalg.norm(R)*.46)
  if delta<1.e-5:curve.append((u,d));continue
  p=a+delta*L/np.linalg.norm(L);q=a+delta*R/np.linalg.norm(R)
  for w in np.linspace(0,1,9):
   j=p*((1-w)**2)+q*w*w+a*(2*w*(1-w));curve.append(tuple(j))
 return curve
def high(y):return 2.342+.027*y
def section(name,rear,front,pairs):
 return panel(name,rear,front,[(u,high(u)+v)for u,v in pairs],black,rail,0)
def combine(o,tool,op='UNION'):
 b.context.view_layer.objects.active=o
 md=o.modifiers.new('Sculpt','BOOLEAN');md.operation=op;md.solver='EXACT';md.object=tool
 b.ops.object.modifier_apply(modifier=md.name)
 b.data.objects.remove(tool,do_unlink=True)
def arc(y,z,r,a,b,n=20):
 return [(y+r*cos(t),z+r*sin(t)) for t in np.linspace(a,b,n+1)]
# Lower outline. Smooth round tabs transition into a single stepped lower bridge.
tip=-6.66;heel=4.101
# Continuous tangent endpoints on the two ears. No hidden shortcut edges across the radii.
profile=arc(tip,-.068,.473,.5*pi,1.543*pi,40)
def cubic(a,b,c,d,n=16):
 return [tuple((1-t)**3*np.array(a)+3*(1-t)**2*t*np.array(b)+3*t*t*(1-t)*np.array(c)+t**3*np.array(d))for t in np.linspace(0.,1.,n+1)[1:]]
profile+=cubic(profile[-1],(-6.24,-.483),(-4.711,-.135),(-3.67,-.068))
profile+=cubic(profile[-1],(-3.258,-.043),(-3.006,-.087),(-2.74,-.382))
profile+=cubic(profile[-1],(-2.676,-.449),(-2.546,-.806),(-2.383,-.806))
profile+=[(-.562,-.806)]
profile+=cubic(profile[-1],(-.278,-.806),(-.097,-.326),(.171,-.222))
profile+=cubic(profile[-1],(.461,-.114),(3.51,-.49),(heel,-.49))
profile+=arc(heel,.042,.532,1.5*pi,2.5*pi,42)[1:]
profile+=[(3.101,.591),(-4.016,.536)]
main=section('09 | Integral side plate',1.253,1.524,profile)
# Blend one outer face into its silhouette; there are no coincident overlays.
# Model the main silhouette as an unbroken loop with a curved terminal and a long flat.
shape=[(-6.082,.124,.077),(-6.082,.846,.08),(3.465,.846,.087),
 (3.465,.098,.089),(3.145,.098,.081),(3.123,.333,.063),
 (.413,.333,.061),(-.012,-.397,.058),(-2.742,-.397,.05),
 (-2.742,-.086,.0),(-3.394,.345,0.),(-4.28,.124,.0)]
curve=blend_corner(shape[:-2]+[(-4.28,.124,0.)])[:-1]
curve+=cubic(curve[-1],(-2.742,.23),(-3.009,.389),(-3.311,.318),28)
curve+=cubic(curve[-1],(-3.585,.253),(-4.065,.124),(-4.334,.124),18)
face=section('Main face',1.406,1.889,curve)
combine(main,face)
# The central cut is a recessed field in the face. The circular depression has its
# own rounded mouth and a shadow floor, without an additional ring or bolt.
uc=-1.529
rect=block('Inset mask',(2.047,uc,high(uc)+.16),(.516,.852,1.87),black,rail,0)
combine(main,rect,'DIFFERENCE')
h=high(uc)+.054
hole=lathe('Shadow relief',(0,uc,h),0,[(1.54,.211),(1.551,.247),(1.576,.287),(1.597,.307),(1.745,.307),(1.771,.311),(1.798,.335),(2.361,.335)],black,rail,88)
combine(main,hole,'DIFFERENCE')
# Finish only exposed breaks. Keep the face continuous over the ends.
bm=bmesh.new();bm.from_mesh(main.data)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00002)
bmesh.ops.dissolve_limit(bm,angle_limit=.001,verts=list(bm.verts),edges=list(bm.edges))
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.normal_update()
for m in (satin,recess,edge):main.data.materials.append(m)
for f in bm.faces:
 x,y,z=f.calc_center_median()
 r=math.hypot(y-uc,z-h)
 if x>1.40 and x<1.769 and r<.312:f.material_index=2
 elif x>1.84 and f.normal.x>.76:f.material_index=1
 else:f.material_index=0
 f.smooth=True
for e in bm.edges:
 if e.is_manifold and e.calc_face_angle(0.)>.39:e.smooth=False
bm.to_mesh(main.data);bm.free();main.data.update()
bev=main.modifiers.new('Soft highlight on the profile','BEVEL')
bev.width=.022;bev.segments=5;bev.limit_method='ANGLE';bev.angle_limit=.389
bev.harden_normals=True;bev.use_clamp_overlap=False;bev.material=3;bev.miter_outer='MITER_ARC'
wn=main.modifiers.new('Continuous flats','WEIGHTED_NORMAL');wn.weight=75;wn.keep_sharp=True
# Two restrained heads on the tabs, two flush marks on the underlying receiver.
def fastener(name,depth,y,z,r,roundhead):
 if roundhead:
  pr=[(-.04,.94),(.012,.998),(.075,.984),(.103,.949),(.161,.914),(.247,.831),(.326,.689),(.385,.506),(.422,.331),(.437,.137),(.438,.03)]
  mt=[stud,black]
 else:
  pr=[(-.032,.96),(.022,.999),(.086,.993),(.141,.96),(.172,.897),(.181,.801),(.183,.062)]
  mt=[flush,stud]
 return lathe(name,(depth,y,z),0,[(a*r,r*t)for a,t in pr],mt,heads,84,0,False,lambda i,k:int(i<3))
fastener('09 | Nose',1.523,tip,high(tip)-.068,.29,True)
fastener('09 | Heel',1.523,heel,high(heel)+.042,.305,True)
fastener('09 | Inset front',1.28,-3.43,1.582,.299,False)
fastener('09 | Inset rear',1.28,.435,1.51,.312,False)
main['scope']='Decorative sculpt for S12K. No working attachment, no rig or gameplay edits.'

# Matched lighting for the two full sides, then an independent viewmodel environment.
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=.39
sc.render.engine='CYCLES';sc.render.film_transparent=False
prefs=b.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for device in prefs.devices:device.use=device.type=='OPTIX'
sc.cycles.device='GPU' if any(q.use for q in prefs.devices) else 'CPU'
sc.cycles.max_bounces=6;sc.cycles.diffuse_bounces=2;sc.cycles.glossy_bounces=3
sc.cycles.samples=14 if tiny else 48;sc.cycles.use_denoising=True
sc.cycles.adaptive_threshold=.032 if tiny else .012
sc.render.use_persistent_data=True;sc.render.use_border=False;sc.render.use_crop_to_border=False
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_depth='8';sc.render.filter_size=1.00
sc.render.use_simplify=False

indoor=b.data.worlds['08 | Product studio'];outdoor=b.data.worlds['08 | First person']
rotate=next(n for n in outdoor.node_tree.nodes if n.type=='VECT_ROTATE' or n.bl_idname=='ShaderNodeVectorRotate')
softbox=[b.data.objects[n]for n in ['North strip','Counter light','Long edge','Front book','Grazing fill','Broad edge behind muzzle','Raking strip']]
envlights=[b.data.objects[n]for n in ['Inspection fill','Sun through canopy','Skylight','Highlight near thumb','Return at grip']]
matte=[o for o in b.data.collections['08 | 07   Photographic stage'].objects if o.type=='MESH']
arms=[o for o in sc.objects if o.name.startswith('V9 | ')]
cams={k:b.data.objects[k]for k in ['Idle','Inspect','Detail','Left']}
def camera(name,pt,look,up,lens,focus,stop):
 obj=b.data.objects.new(name,b.data.cameras.new(name));studio.objects.link(obj)
 cd=obj.data;cd.lens=lens;cd.sensor_width=36.;cd.clip_start=.088;cd.clip_end=1500.
 cd.dof.use_dof=True;cd.dof.focus_distance=focus;cd.dof.aperture_fstop=stop;cd.dof.aperture_blades=9
 obj.location=pt;z=-(Vector(look)-Vector(pt)).normalized();x=Vector(up).cross(z).normalized();y=z.cross(x)
 obj.rotation_euler=Matrix((x,y,z)).transposed().to_euler()
 return obj

cams['Side']=camera('09 | Left profile',(50.,-1.172,2.324),(1.747,-1.172,2.324),(0,0,1),94.,48.255,.355)
cams['Side'].data.type='ORTHO';cams['Side'].data.ortho_scale=18.66;cams['Side'].data.dof.use_dof=False
cams['Close']=camera('09 | Low oblique',(34.85,-3.456,-9.24),(1.459,-1.22,2.45),(0.,.172,.985),68.,35.22,.216)
def show(ob,on):
 ob.hide_set(not on);ob.hide_render=not on
def choose(k):
 fps=k in ('Idle','Inspect')
 sc.camera=cams[k]
 for o in softbox+matte:show(o,not fps)
 for o in envlights:show(o,fps)
 for o in arms:show(o,o.name=={'Idle':'V9 | idle0','Inspect':'V9 | inspect126'}.get(k))
 sc.world=outdoor if fps else indoor
 if fps:
  correct=Matrix.Rotation(1.12,3,'Z')@cams['Idle'].rotation_euler.to_matrix()@cams[k].rotation_euler.to_matrix().transposed()
  rotate.inputs['Rotation'].default_value=correct.to_euler()
 sc.view_settings.exposure=.116 if fps else .18
 sc.render.resolution_x,sc.render.resolution_y={'Left':(3840,1512),'Side':(2592,1120),'Close':(2592,1256)}.get(k,(2880,1620))
 sc.render.resolution_percentage=47 if tiny else 100
 sc.render.filepath=str((W if tiny else rev)/('S12K_'+k+'09.png'));b.context.view_layer.update()
if not tiny:
 choose('Detail')
 sc['Review']='Photo09 | Local exterior revision. V8 inspection and tabletop camera references retained.'
 b.context.view_layer.objects.active=main
 b.ops.file.pack_all()
 b.ops.wm.save_as_mainfile(filepath=str(dest/'S12K_Photo09.blend'),compress=True)
for k in args:
 if k in cams:
  choose(k);print('PHOTO09',k,flush=True);b.ops.render.render(write_still=True)
