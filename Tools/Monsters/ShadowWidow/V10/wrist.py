"""Preview stage for V7 reactions. Camera follows the original V6 rig."""
import bpy,os,sys,math,random
from pathlib import Path
from mathutils import Vector
from math import pi,tau,sin,cos
r=Path(os.environ['SW_DIR']);d=Path(os.environ['SW_REVIEW'])
bpy.ops.wm.open_mainfile(filepath=str((Path(os.environ['SW_V9']) if 'old' in sys.argv else r)/'Master/SW_Vested.blend'))
s=bpy.context.scene;a=bpy.data.objects['Armature'];s.render.fps=60
s.render.engine='CYCLES';s.render.resolution_percentage=100;s.render.use_persistent_data=True
s.cycles.samples=int(os.environ.get('SAMPLES',6));s.cycles.use_denoising=True
s.cycles.max_bounces=5;s.cycles.diffuse_bounces=2;s.cycles.glossy_bounces=3;s.cycles.sample_clamp_indirect=4.
s.cycles.use_adaptive_sampling=True;s.cycles.seed=37
try:
 c=bpy.context.preferences.addons['cycles'].preferences;c.compute_device_type='OPTIX';c.get_devices()
 for gpu in c.devices:gpu.use=gpu.type=='OPTIX'
 if any(gpu.use for gpu in c.devices):s.cycles.device='GPU'
except Exception as err: print(err)
if 'cpu' in sys.argv:
 s.cycles.device='CPU';s.render.threads_mode='FIXED';s.render.threads=int(os.getenv('SW_THREADS','11'))
if 'light' in sys.argv:
 s.render.use_simplify=True;s.cycles.texture_limit_render='1024';s.cycles.max_bounces=3
 s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=2
 s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.denoising_use_gpu=False
if 'light' in sys.argv and 'cpu' not in sys.argv:
 s.render.threads_mode='FIXED';s.render.threads=5
 s.render.image_settings.compression=9
 s.cycles.denoising_use_gpu=True
s.world=bpy.data.worlds.new('Blue hour');s.world.color=(.205,.245,.305)
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
# Material scans remain packed in the model. These procedural surfaces are restricted to the stage.
mats=[]
def mat(title,color,rough=.54,metal=0,emit=None,stone=False):
 m=bpy.data.materials.new(title);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
 p.inputs['Base Color'].default_value=(*color,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 if emit:
  p.inputs['Emission Color'].default_value=(*emit,1);p.inputs['Emission Strength'].default_value=1.
 if stone:
  tree=m.node_tree
  tx=tree.nodes.new('ShaderNodeTexCoord');noise=tree.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=5.7;noise.inputs['Detail'].default_value=4.1;noise.inputs['Roughness'].default_value=.69
  tree.links.new(tx.outputs['Object'],noise.inputs['Vector']);mix=tree.nodes.new('ShaderNodeValToRGB')
  for i,mul in enumerate((.44,1.52)):
   el=mix.color_ramp.elements[i];el.position=(.24,.75)[i];el.color=(*[c*mul for c in color],1)
  tree.links.new(noise.outputs['Fac'],mix.inputs['Fac']);tree.links.new(mix.outputs[0],p.inputs['Base Color'])
  bump=tree.nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.014;bump.inputs['Strength'].default_value=.28
  tree.links.new(noise.outputs[0],bump.inputs['Height']);tree.links.new(bump.outputs[0],p.inputs['Normal'])
 mats.append(m);return len(mats)-1
stone=[mat('Blue ashlar %s'%i,(.13*i,.158*i,.179*i),.51,.08,stone=True) for i in [.80,.90,1.,1.08]]
grout=mat('Joints',(.036,.041,.046))
gold=mat('Old brass',(.54,.292,.088),.34,.69)
bronze=mat('Gunmetal',(.041,.051,.062),.38,.74)
fog=mat('Cool distance',(.087,.11,.16),.84,0,(.021,.054,.088))
edge=mat('Haze',(.132,.159,.201),.78,0,(.041,.055,.08))
dark=mat('Cinder',(.041,.063,.079),.77,.18,(.014,.023,.038))
fire=mat('Candlelight',(.81,.42,.141),.32,.1,(6.1,2.32,.49))
V=[];F=[];K=[]
def face(x,m):F.append(tuple(x));K.append(m)
def box(x,y,z,dx,dy,dz,m):
 st=len(V)
 for h in (z-dz*.5,z+dz*.5):
  for p,q in [(-1,-1),(1,-1),(1,1),(-1,1)]:V.append((x+p*dx*.5,y+q*dy*.5,h))
 for ii in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:face([st+j for j in ii],m)
def spindle(x,y,pr,m,l=12):
 base=len(V)
 for k,(z,w) in enumerate(pr):
  for i in range(l):
   t=i*tau/l+pi/l
   V.append((x+w*cos(t),y+w*sin(t),z))
   if k:
    n=base+l*k+i;j=base+l*k+(i+1)%l
    face((n-l,j-l,j,n),m)
 face(range(base+l*(len(pr)-1),base+l*len(pr)),m)
def band(y,c,w,m,lo=0,hi=tau,n=150,z=.0015):
 for i in range(n+1):
  t=lo+(hi-lo)*i/n;b=len(V)
  for f in (-1,1):V.append(((c+w*f*.5)*cos(t),y+(c+w*f*.5)*sin(t),z))
  if i:face((b-2,b-1,b+1,b),m)
def finish(name,b=.0):
 me=bpy.data.meshes.new(name);me.from_pydata(V,[],F);me.update()
 ob=bpy.data.objects.new(name,me);s.collection.objects.link(ob)
 for m in mats:me.materials.append(m)
 for p,k in zip(me.polygons,K):p.material_index=k
 if b:
  bevel=ob.modifiers.new('Worn arris','BEVEL');bevel.width=b;bevel.segments=2;bevel.limit_method='ANGLE'
 V.clear();F.clear();K.clear()
box(0,-3.2,-.145,20,92,.252,grout)
for i in range(-9,10):
 for j in range(-22,45):
  box(i*.8,(j+.5)*.8,-.035,.798,.798,.07,stone[(17*i+5*(j%8)+i*j)%4])
finish('Flagstones',.004)
for y in (0,-6.4,6.4,-12.8):
 for rad,w,k in [(1.45,.013,gold),(1.488,.004,gold),(1.306,.006,bronze),(1.36,.004,gold)]:
  band(y,rad,w,k)
 for j in range(96):
  t=j*pi/48
  band(y,1.405,.067 if j%6==0 else .036,gold,t-.0025,t+.0025,2)
 for j in range(8):
  t=j*pi/4;b=len(V)
  for rr,th in [(1.34,t),(1.283,t-.022),(1.117 if j%2==0 else 1.207,t),(1.283,t+.022)]:V.append((rr*cos(th),y+rr*sin(th),.0019))
  face(range(b,b+4),gold)
# Inlaid guide lines emphasize translation, even with a tracking camera.
for side in (-1,1):
 for off in (1.95,1.99):
  box(side*off,-3.2,.001,.009,30,.001,gold)
finish('Surveyor inlay')
# Repeated bays with a subdued cool background and warm practicals.
travelling='hover' in sys.argv
for x in (-4.45,4.45):
 box(x,-3.2,7.96 if travelling else 3.16,.18,116 if travelling else 32,16.2 if travelling else 6.6,fog)
 for i in (range(-7,18) if travelling else range(-5,5)):
  y=3.2*i+.75
  for z,w,h in ((.133,.65,.266),(.3,.74,.066),(.39,.54,.2),(1.573,.415,2.22),(2.71,.565,.12),(2.885,.64,.213)):
   box(x*.948,y,z,w,w,h,edge)
  box(x*.948-.24*(1 if x>0 else -1),y,1.53,.012,.11,1.926,dark)
  for k in range(2):
   box(x*.951,y+.42+k*2.35,1.19,.06,.045,2.38,dark)
  for k in range(1,10):
   box(x*.951,y+.412+k*.235,1.18,.012,.019,2.36,dark)
  for k in (0,1):
   box(x*.951,y+1.6,.205+2.05*k,.045,2.8,.053,dark)
  x0=x*.84
  spindle(x0,y,[(.001,.24),(.125,.24),(.17,.179),(.76,.142),(.80,.167),(.84,.157),(.88,.235),(.925,.25)],dark,8)
  spindle(x0,y,[(.93,.108),(1.06,.188),(1.092,.198)],bronze)
  for k in (-1,0,1):spindle(x0,y+k*.085,[(1.09,.016),(1.14,.036),(1.239+.049*cos(2.1*k),.003)],fire,8)
finish('Long gallery',.013)
box(0,6,3.08,10,.3,6.4,fog)
for ix in range(-7,8):
 x=ix*.575
 box(x,5.79,1.215,.504,.1,2.43,dark)
 for sg in (-1,1):box(x+sg*.186,5.707,1.151,.015,.014,2.302,edge)
 box(x,5.719,1.233,.34,.07,2.226,fog)
 for j in range(3):
  box(x-.17+j*.17,5.67,.942,.018,.011,1.91,dark)
 for z in (.245,1.642):box(x,5.657,z,.45,.019,.052,dark)
for x in (-3.83,-2.04,1.96,3.48):
 spindle(x,5.08,[(0,.21),(.21,.21),(.255,.18),(.97,.12),(1,.24),(1.11,.28)],dark,8)
 for j in range(3):
  spindle(x-.118+.118*j,5.067,[(1.109,.023),(1.185,.035),(1.28+.094*(j==1),.004)],fire,8)
for x in [-3.4,-2.53,-1.51,1.51,2.53,3.4]:
 box(x,5.68,1.85,.34,.47,3.7,edge)
 box(x,5.5,.22,.59,.78,.44,dark)
 box(x,5.48,.56,.48,.67,.22,dark)
 box(x,5.43,1.66,.086,.09,1.8,dark)
finish('Far cloister',.013)
if travelling:bpy.data.objects['Far cloister'].hide_render=True
# The four lights travel with the actor as a studio dolly. The floor and colonnade stay put.
rig=bpy.data.objects.new('Preview dolly',None);s.collection.objects.link(rig)
def lamp(p,t,power,sz,color):
 bpy.ops.object.light_add(type='AREA',location=p)
 o=bpy.context.object;o.parent=rig;o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
 o.data.shape='DISK';o.data.size=sz;o.data.energy=power;o.data.color=color
lamp((-2.12,-3.5,3.75),(0,0,1.35),240,2.25,(1,.84,.707))
lamp((2.4,-1.4,3.2),(0,0,1.34),124,2.3,(.66,.8,1))
lamp((1.36,1.39,3.5),(0,0,1.36),362,1.47,(.74,.86,1.))
lamp((-2.18,.82,1.5),(0,0,1.15),104,1.29,(1,.675,.38))
lamp((.02,-1.39,1.47),(0,0,1.68),14,1.01,(1,.87,.72))
bpy.ops.object.camera_add();cam=s.camera=bpy.context.object
cam.data.type='PERSP';cam.data.lens=45;cam.data.dof.use_dof=True;cam.data.dof.aperture_fstop=1.05
ac=bpy.data.actions['SW_Cast01']
a.animation_data.action=ac;a.animation_data.action_slot=ac.slots[0]
cam.data.dof.aperture_fstop=2.45
cam.data.type='ORTHO';cam.data.dof.use_dof=False
def wrist(f,side):
 s.frame_set(f)
 sg=1 if side=='Left' else -1
 wrist=a.pose.bones['mixamorig:'+side+'Hand'].head
 finger=a.pose.bones['mixamorig:'+side+'HandMiddle2'].head
 c=wrist.lerp(finger,.2)
 view=Vector((sg*3.6,-3.4,1.1))
 if 'inner' in sys.argv:view=Vector((-sg*1.75,-4.9,.84))
 cam.data.ortho_scale=.716
 cam.location=c+view.normalized()*2.7;cam.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler()
 s.render.resolution_x,s.render.resolution_y=(696,588)
 out=d/('Old' if 'old' in sys.argv else 'Fix')/('Inner' if 'inner' in sys.argv else 'Wrist')/side/('%03d.png'%f)
 s.render.filepath=str(out)
 bpy.ops.render.render(write_still=True)
for side in ['Left','Right']:
 for f in ([0,35,52,68,78,84,94,113] if side=='Left' else [35,66,84,100]):wrist(f,side)
