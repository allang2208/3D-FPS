"""Cinematic turntable stage for reviewing the skinned sonic attack, actual release frames and shared wave geometry."""
import bpy,os,json,sys,math
from pathlib import Path
from math import pi,sin,sqrt,exp
from mathutils import Vector as V
src=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
work=Path(os.environ['CHOIR_WORK'])
sys.path.insert(0,str(Path(__file__).parent))
from sonic_wave import shell,export
args=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.open_mainfile(filepath=str(src/'Blender'/'Choir_Sonic_V1.blend'))
timing=json.loads((batch/'sonic.json').read_text())
scene=bpy.context.scene
rig=bpy.data.objects['Armature']
rig.animation_data.action=bpy.data.actions[timing['asset']]
mesh=bpy.data.objects['SK_AbyssalChoirMatriarch']
for o in scene.objects:o.hide_render=(o!=mesh and o!=rig)
scene.frame_start=0;scene.frame_end=timing['total']
scene.render.engine='CYCLES'
scene.render.resolution_x=960
scene.render.resolution_y=576
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.use_persistent_data=True
scene.render.film_transparent=False
scene.cycles.samples=7
scene.cycles.use_denoising=True
scene.cycles.max_bounces=3
scene.cycles.transparent_max_bounces=30
scene.cycles.diffuse_bounces=1
scene.cycles.glossy_bounces=1
scene.cycles.device='GPU'
pref=bpy.context.preferences.addons['cycles'].preferences
pref.compute_device_type='OPTIX'
pref.get_devices()
for d in pref.devices:d.use=(d.type=='OPTIX')
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.world=bpy.data.worlds.new('Blue Cavern')
scene.world.use_nodes=True
bg=scene.world.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value=(.038,.063,.122,1)
bg.inputs['Strength'].default_value=.43
def place(ob,pos):
    scene.collection.objects.link(ob)
    ob.location=pos
    return ob
def aim(ob,point):
    ob.rotation_euler=(V(point)-ob.location).to_track_quat('-Z','Y').to_euler()
def light(name,pos,rgb,power,size,kind='AREA',look=(0,0,170)):
    d=bpy.data.lights.new(name,kind)
    d.energy=power;d.color=rgb
    ob=place(bpy.data.objects.new(name,d),pos)
    if kind=='AREA':
        d.shape='DISK';d.size=size;aim(ob,look)
    else:d.shadow_soft_size=size
    return ob
light('Softbox',(340,-530,720),(1.,.89,.83),10e6,520)
light('Moon rim',(-360,225,655),(.18,.54,1.),17e6,380)
light('Warm rim',(395,338,410),(.98,.55,.33),6e6,300)
light('Fill',(-380,-510,355),(.36,.63,1.),4.6e6,380)
light('Backdrop',(-445,515,280),(.16,.38,.75),3.0e6,550,look=(-460,540,0))
mouth=light('Throat',(0,-220,230),(.055,.6,1),0,48,'POINT')
heart=light('Sternum',(0,-125,220),(.04,.39,1),0,38,'POINT')
cam=place(bpy.data.objects.new('Attack camera',bpy.data.cameras.new('Attack camera')),(1430,-1220,480))
scene.camera=cam
cam.data.type='ORTHO'
cam.data.ortho_scale=1090
cam.data.clip_end=7000
aim(cam,(0,-190,249))
bpy.ops.mesh.primitive_plane_add(size=16000,location=(0,0,-.4))
floor=bpy.context.object
mat=bpy.data.materials.new('Basalt')
mat.use_nodes=True
floor.data.materials.append(mat)
nodes=mat.node_tree.nodes;link=mat.node_tree.links.new
bs=nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.026,.041,.064,1.)
bs.inputs['Roughness'].default_value=.49
noise=nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value=.019
noise.inputs['Detail'].default_value=5.
noise.inputs['Roughness'].default_value=.67
pos=nodes.new('ShaderNodeTexCoord')
link(pos.outputs['Object'],noise.inputs['Vector'])
bump=nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value=.52
bump.inputs['Distance'].default_value=2.6
link(noise.outputs['Fac'],bump.inputs['Height'])
link(bump.outputs[0],bs.inputs['Normal'])

def wave_shader(n):
    m=bpy.data.materials.new(n)
    m.use_nodes=True
    if hasattr(m,'cycles'):m.cycles.emission_sampling='NONE'
    no=m.node_tree.nodes;wire=m.node_tree.links.new
    no.clear()
    op=no.new('ShaderNodeOutputMaterial')
    tex=no.new('ShaderNodeTexCoord')
    uv=no.new('ShaderNodeSeparateXYZ')
    wire(tex.outputs['UV'],uv.inputs[0])
    emission=no.new('ShaderNodeEmission')
    col=no.new('ShaderNodeMixRGB')
    col.inputs[1].default_value=(.005,.29,1,1.)
    col.inputs[2].default_value=(.32,.90,1.,1.)
    wire(uv.outputs[1],col.inputs[0]);wire(col.outputs[0],emission.inputs['Color'])
    amp=no.new('ShaderNodeMath');amp.operation='MULTIPLY'
    wire(uv.outputs[0],amp.inputs[0]);wire(amp.outputs[0],emission.inputs['Strength'])
    transparent=no.new('ShaderNodeBsdfTransparent')
    add=no.new('ShaderNodeAddShader')
    wire(transparent.outputs[0],add.inputs[0]);wire(emission.outputs[0],add.inputs[1]);wire(add.outputs[0],op.inputs[0])
    return m,amp.inputs[1]
base=shell()
export(base,src/'FBX')
waves=[]
for n in range(3):
    obj=base if n==0 else place(bpy.data.objects.new('Pressure '+str(n),base.data.copy()),(0,0,0))
    obj.data.materials.clear()
    mat,amp=wave_shader('Acoustic '+str(n))
    obj.data.materials.append(mat)
    obj.visible_shadow=False
    obj.visible_diffuse=False
    obj.visible_glossy=False
    waves.append((obj,amp))
def lip(i):
    x,y,z=timing['lip'][i]
    return V((x,-y,z))
def pose(f):
    scene.frame_set(f)
    charge=max(0.,min(1.,(f-12)/49.))**2*min(1.,max(0.,(82-f)/18.))
    burst=sum(exp(-((f-e)/5.)**2) for e in timing['emit'])
    mouth.location=lip(f)+V((0,-14,3))
    mouth.data.energy=(.60*charge+1.9*burst)*1.e6
    heart.location=rig.pose.bones['Chest'].head+V((0,-110,-48))
    heart.data.energy=(1.5*charge+.6*burst)*1.e6
    for (obj,gain),e in zip(waves,timing['emit']):
        age=(f-e)/timing['travel']
        obj.hide_render=age<0 or age>=1
        if obj.hide_render:continue
        obj.rotation_euler=(.09*math.sin(e*.54),0,-pi*.5)
        obj.location=lip(e)
        obj.scale=(max(.14,15*age),)*3
        gain.default_value=5.4*(1.-age**1.25)
    return f
folder=work/('probe' if 'keys' in args else 'frames')
folder.mkdir(parents=True,exist_ok=True)
frames=[0,48,68,74,94,119] if 'keys' in args else range(0,181,2)
for f in frames:
    pose(f)
    scene.render.filepath=str(folder/('%03d.png'%(f if 'keys' in args else f//2)))
    bpy.ops.render.render(write_still=True)
    print('SONIC_FRAME',f,flush=True)
