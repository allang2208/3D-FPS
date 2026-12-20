"""S12K editorial model, fourth study. Exterior only for a virtual prop.
Work on an independent copy of the Photo03 scene without changing the shipped mesh or animation."""
import bpy as b,bmesh,os,math,sys,random
from pathlib import Path
from mathutils import Vector,Matrix
from math import pi,sin,cos,sqrt,exp
T=Path(__file__).resolve().parent
F=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=F/'SourceAssets/Weapons'/T.name;V=F.parent/'ArtReviews'/T.name
W=T.parents[1]/'Work'/T.name/'Photo04'
dest=A/'Photo04';review=V/'Photo04'
for p in (W,dest,review):p.mkdir(exist_ok=True,parents=True)
b.ops.wm.open_mainfile(filepath=str(A/'Photo03'/'S12K_Photo03.blend'))
b.context.preferences.filepaths.save_version=0
sc=b.context.scene;obj=b.data.objects['Saiga12K_SurfaceRebuilt']
sc.cycles.device='GPU';prefs=b.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
if not any(d.use for d in prefs.devices):sc.cycles.device='CPU'
random.seed(2518)
proof='--proof' in sys.argv
sc.cycles.samples=10 if proof else 68
sc.cycles.adaptive_threshold=.014 if proof else .008
sc.cycles.use_denoising=True
sc.render.resolution_percentage=100
sc.render.use_file_extension=True
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_depth='8'
sc.render.filter_size=1.03
sc.render.film_transparent=False
import numpy as np
# Remove only the earlier visible magazine study from this copy of the scene.
previous=b.data.collections['03  |  Magazine  |  moulded relief']
previous.hide_render=True
previous.hide_viewport=True
base=bmesh.new();base.from_mesh(obj.data)
faces=[f for f in base.faces if f.material_index==10]
bmesh.ops.delete(base,geom=faces,context='FACES');base.to_mesh(obj.data);base.free()
parts=b.data.collections.new('04 | Saiga magazine | Exterior only')
sc.collection.children.link(parts)
def material(label,colour,rough,grain,rate,wash=.0):
 m=b.data.materials.new('04 | '+label);m.use_nodes=True
 t=m.node_tree;nodes=t.nodes;bs=nodes['Principled BSDF'];link=t.links.new
 def node(name):return nodes.new('ShaderNode'+name)
 def put(n,k,v):
  if isinstance(v,b.types.NodeSocket):link(v,n.inputs[k])
  else:n.inputs[k].default_value=v
 def op(code,a,c,clip=False):
  n=node('Math');n.operation=code;put(n,0,a);put(n,1,c);n.use_clamp=clip;return n.outputs[0]
 def add(a,c):return op('ADD',a,c)
 def prod(a,c):return op('MULTIPLY',a,c)
 def mx(a,c,v):
  n=node('MixRGB');put(n,0,v);put(n,1,a);put(n,2,c);return n.outputs[0]
 def rgba(val):return tuple(colour[i]*val for i in range(3))+(1.,)
 tc=node('TexCoord').outputs['Object']
 def noise(f,k=3,r=.60):
  n=node('TexNoise');put(n,0,tc);n.inputs['Scale'].default_value=f;n.inputs['Detail'].default_value=k;n.inputs['Roughness'].default_value=r;return n.outputs[0]
 pores=noise(rate);small=noise(rate*2.86,2.8,.69);pebble=noise(5.5,3.1,.61);mottle=noise(.44,4.1,.7)
 sr=op('ADD',prod(mottle,3.7),-1.46,True)
 worn=prod(op('ADD',prod(add(pebble,pores),2.45),-2.37,True),wash)
 tone=mx(rgba(.81),rgba(1.25),sr)
 tone=mx(tone,rgba(1.42),prod(pebble,.22))
 finish=mx(tone,(.164,.147,.125,1),worn)
 # Use a continuous scalar baked on the sculpt for subtle handling wear.
 scar=node('Attribute');scar.attribute_name='ShoulderPolish'
 pol=scar.outputs['Fac']
 rubbed=prod(pol,op('ADD',prod(add(mottle,pores),2.06),-1.34,True))
 finish=mx(finish,(.101,.094,.080,1.),prod(rubbed,.23))
 rough=add(rough,prod(pol,-.072))
 # Faint longitudinal handling marks and asymmetric mould grain on the broad plain flank.
 axis=node('VectorMath');axis.operation='MULTIPLY';put(axis,0,tc);put(axis,1,(1.6,1.,.128))
 a=node('TexNoise');put(a,0,axis.outputs[0]);a.inputs['Scale'].default_value=8.2;a.inputs['Detail'].default_value=2.3
 scr=op('ADD',prod(a.outputs[0],7.65),-5.06,True)
 power=prod(scr,op('ADD',prod(mottle,3.8),-1.94,True))
 fine=prod(op('ADD',prod(pebble,8.4),-5.79,True),prod(sr,.16))
 finish=mx(finish,(.122,.108,.082,1.),add(prod(power,.23),fine))
 put(bs,'Base Color',finish);put(bs,'Metallic',.016);put(bs,'Specular IOR Level',.342)
 put(bs,'Roughness',add(rough,add(prod(add(small,-.5),.45),add(prod(add(mottle,-.5),.117),prod(worn,-.47)))))
 bump=node('Bump');put(bump,'Strength',grain);put(bump,'Distance',.097)
 put(bump,'Height',add(prod(pores,.51),add(prod(small,.29),prod(pebble,.23))))
 put(bs,'Normal',bump.outputs[0])
 for i,x in enumerate(nodes):
  if x not in (bs,nodes['Material Output']):x.location=(-1650+(i//7)*245,700-i%7*286)
 return m

# An artist's closed silhouette with a solid fill. Parameters are fitted to the
# existing blocking mesh and camera. There are no movable or internal parts.
case=material('Grained black polymer',(.0145,.0161,.0178),.44,.595,14,.035)
skirt=material('Darker moulded lip',(.012,.013,.0145),.411,.31,17,.048)
lip=material('Edge of foot',(.019,.020,.021),.398,.236,23,.047)
shadow=material('Break line',(.005,.0053,.0055),.62,.184,19,.01)
def cut(x):
 v=np.clip(x,0,1)
 return v*v*(3.-2.*v)
def fade(x,a,b):return cut((x-a)/(b-a))
def smoothrange(x,a,b,c,d):return fade(x,a,b)*(1.-fade(x,c,d))
def shell(name,rows,mt,side_steps=160,detail=False):
 # Perimeter sample weights describing the painted exterior from each side.
 c=[]
 for s in [-1,1]:
  # shoulder fillet at the back, broad flank, fillet at the front
  for angle in np.linspace(0,np.pi/2,14,endpoint=False):
   c.append((s,.036*(1-np.cos(angle)),1.-np.sin(angle),0.,1.))
  for u in np.linspace(.036,.962,side_steps,endpoint=False):
   c.append((s,u,0.,0.,1.))
  for angle in np.linspace(0,np.pi/2,14,endpoint=False):
   c.append((s,.962+.038*np.sin(angle),1-np.cos(angle),0.,1.))
  for v in np.linspace(1,-1,18,endpoint=False):
   c.append((s,1.,1.,1.,v))
 n=side_steps+28
 c=c[:n+18]+c[n+18:n+18+n][::-1]+[(1.,0.,1.,1.,x) for x in np.linspace(1,-1,18,endpoint=False)]
 # The rear face includes each corner exactly once.
 c.pop(n+18+n)
 s,u,curve,unused,sideval=[a[None,:] for a in np.array(c,dtype='d').T]
 d,grow,burn=[z[:,None] for z in np.array(rows,dtype='d').T]
 amount=d/19.42
 width=8.14-.70*amount**2
 # The high flat and the low flat meet along a gently cambered line, not a trim ribbon.
 spine=.547-.026*amount
 step=.108*fade(u,spine-.008,spine+.008)
 shoulder=.019*np.exp(-((u-spine+.014)/.011)**2)
 half=1.087-step+shoulder+.021*np.sin(np.pi*u)+.01*amount
 rear=7.965+.155*d+.00921*d*d+.000122*d*d*d
 fall=2.98*amount**2
 # Nose and heel widen just above the bottom plate.
 h=1.565-d+fall*u
 y=-(rear+width*u+grow*(2*u-1.))
 polish=burn+.045+.17*curve+.12*np.exp(-((u-spine)/.018)**2)
 relief=np.zeros_like(h)
 if detail:
  # The bright bands stop in the plain field on the rear half of the magazine.
  # Each low ridge feathers at the end and returns over the rounded rear edge.
  phase=d-(.835*fall+.038)*(u-.06)
  start=3.24
  stepcount=25
  gap=.521
  progress=(phase-start)/gap
  k=np.clip(np.rint(progress),0,stepcount-1)
  t=k/(stepcount-1)
  length=.424+.016*np.sin(t*np.pi)-.006*t
  center=length-.068
  sweep=(1-fade(u,center,length))
  line=abs(phase-start-k*gap)
  track=1.-fade(line,.046+.014*curve,.131+.041*curve)
  tip=1.-fade(line,.078,.188)
  neck=.91-.895*np.exp(-((u-.078)/.0135)**2)
  ribs=neck*sweep*track
  returning=tip*(1.-fade(u,.055,.077))
  relief+=.117*ribs+.038*returning
  polish+=.28*ribs+.17*returning+.32*np.exp(-((line-.073)/.037)**2)*sweep
  # Three longer mould lines below the receiver, with a small rounded interruption.
  for y0,depth in [(.61,.118),(1.177,.134),(1.75,.12)]:
   dist=abs(d-y0-.065*u)
   mask=1.-fade(dist,.074,.162)
   channel=1.-.78*np.exp(-((u-.083)/.017)**2)
   rise=mask*channel
   relief+=depth*rise
   polish+=.35*rise
  # Fine mould line across the heel.
  polish+=.21*fade(d,18.33,19.15)
 xsize=half+grow*.74
 # A single continuous raised profile around the back, without separate cylinder ends.
 y+=relief*curve*(1.-2.*u)*.91
 x=.08+s*(xsize-.276*curve+relief*(1.-curve))*sideval
 pts=np.stack((x,y,h),axis=-1)
 N,M=pts.shape[:2]
 # Consecutive sections share vertices and normals across each rib root.
 ids=np.arange(N*M,dtype=np.int32).reshape(N,M)
 I=ids[:-1].ravel();J=np.roll(ids[:-1],-1,axis=1).ravel()
 faces=np.column_stack((I,I+M,J+M,J))
 mesh=b.data.meshes.new(name);mesh.vertices.add(N*M)
 mesh.vertices.foreach_set('co',pts.ravel().astype('f'))
 count=len(faces);mesh.loops.add(count*4+2*M);mesh.polygons.add(count+2)
 mesh.loops.foreach_set('vertex_index',np.r_[faces.ravel(),ids[0],ids[-1,::-1]].astype(np.int32))
 mesh.polygons.foreach_set('loop_start',np.r_[np.arange(count,dtype=np.int32)*4,4*count,4*count+M].astype(np.int32))
 mesh.polygons.foreach_set('use_smooth',np.r_[np.ones(count,dtype=bool),[False,False]])
 mesh.update(calc_edges=True)
 att=mesh.attributes.new('ShoulderPolish','FLOAT','POINT')
 att.data.foreach_set('value',np.clip(polish,0.,1.).astype('f').ravel())
 mesh.materials.append(mt)
 out=b.data.objects.new(name,mesh);parts.objects.link(out);return out
shell('S12K | continuous polymer skin',[(x,0.,.06)for x in np.linspace(0.,19.15,1101)],case,238,True)
shell('S12K | plate join',[(18.95,.006,.0),(19.0,.045,.1),(19.21,.052,.0),(19.33,.007,.01)],shadow,48)
shell('S12K | subtly flared foot',[(19.08,.022,.0),(19.094,.066,.03),(19.13,.127,.14),(19.184,.157,.31),(19.29,.164,.22),(19.39,.158,.3),(19.435,.125,.28),(19.45,.06,.07)],skirt,62)
shell('S12K | plate edge',[(19.438,.098,.18),(19.48,.114,.41),(19.525,.09,.24),(19.54,.039,.01)],lip,54)

hero=sc.camera
def shot(name,center,ray,distance,twist,lens,fstop):
 o=hero.copy();o.data=hero.data.copy();o.name=name;sc.collection.objects.link(o)
 d=Vector(ray).normalized();o.location=Vector(center)+d*distance
 o.rotation_mode='QUATERNION'
 o.rotation_quaternion=d.to_track_quat('Z','Y')@Matrix.Rotation(twist,3,'Z').to_quaternion()
 o.data.lens=lens;o.data.dof.focus_distance=distance;o.data.dof.aperture_fstop=fstop
 return o
low=shot('04 | Rib highlight',(-1.01,-12.9,-6.15),(-1.,.674,.342),49.,-.32,80.,.19)
mag=shot('04 | Magazine macro',(-1.01,-14.2,-7.8),(-1.,.17,.12),57.1,-.14,70.,.152)
def light(name,pt,target,power,w,h,tint):
 l=b.data.lights.new(name,'AREA');l.energy=power;l.shape='RECTANGLE';l.size=w;l.size_y=h;l.color=tint
 o=b.data.objects.new(name,l);sc.collection.objects.link(o);o.location=pt;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
 return o
spec=light('04 | flank light',(-12,-22,20),(-1.,-14.,-7.),1720,24,4.3,(.872,.922,1.))
spec.hide_render=True
def render(o,name,x,y):
 sc.camera=o
 sc.render.resolution_x=x;sc.render.resolution_y=y
 sc.render.filepath=str((W if proof else review)/('S12K_'+name+'04.png'))
 b.ops.render.render(write_still=True)
if not proof:
 sc.camera=hero;sc.render.resolution_x=3840;sc.render.resolution_y=2160
 sc.render.filepath=str(review/'S12K_Factory04.png')
 b.ops.file.pack_all()
 b.ops.wm.save_as_mainfile(filepath=str(dest/'S12K_Photo04.blend'),compress=True)
render(hero,'Factory',1600 if proof else 3840,900 if proof else 2160)
spec.hide_render=False
render(low,'Ribs',1300 if proof else 2880,858 if proof else 1900)
render(mag,'Magazine',1112 if proof else 2560,1112 if proof else 2560)
