"""Offline product photography, original Model_R1 material and normal channels, unsaved light stage."""
from pathlib import Path
import os,sys,math,bpy,numpy as np
from mathutils import Vector,Quaternion
tool=Path(__file__).resolve().parent
work=tool.parents[1]/'Work'/tool.name/'Exterior_R1'
source=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/tool.name/'Model_R1'/'D9_1911_Master_R1.blend'
argv=sys.argv[sys.argv.index('--')+1:]
if '--rebake' in argv:
    argv.remove('--rebake')
    source=work.parent/'Model_R1_1'/'D9_1911_Master_R1_1.blend'
mode=argv[0];draft=mode.startswith('draft')
folder=work/mode;folder.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.device='CPU'
s.render.threads_mode='FIXED';s.render.threads=12
s.cycles.samples=5 if draft else 20
s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.042
s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE'
s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2;s.cycles.glossy_bounces=3
s.cycles.sample_clamp_indirect=5
s.render.film_transparent=False;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='8'
s.render.image_settings.compression=18;s.render.use_persistent_data=True
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=-1.48
s.world=bpy.data.worlds.new('Cool room');s.world.use_nodes=True
bg=s.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.72,.83,1.,1);bg.inputs[1].default_value=.33
def add(name,data):
    obj=bpy.data.objects.new(name,data);s.collection.objects.link(obj);return obj
cam=add('Product lens',bpy.data.cameras.new('Product lens'));s.camera=cam
cam.data.clip_start=.001;cam.data.clip_end=18;cam.data.sensor_width=36;cam.data.sensor_fit='HORIZONTAL';cam.rotation_mode='QUATERNION'
def stage():
    me=bpy.data.meshes.new('Stone')
    me.from_pydata([(0,-2,-2),(0,2,-2),(0,2,2),(0,-2,2)],[],[(0,1,2,3)])
    o=add('Stone',me)
    m=bpy.data.materials.new('Honed slate');m.use_nodes=True
    n=m.node_tree.nodes;l=m.node_tree.links.new
    surf=n.get('Principled BSDF');surf.inputs['Roughness'].default_value=.79
    coord=n.new('ShaderNodeTexCoord')
    def noise(scale,rough,detail):
        t=n.new('ShaderNodeTexNoise');t.inputs['Scale'].default_value=scale;t.inputs['Roughness'].default_value=rough;t.inputs['Detail'].default_value=detail
        l(coord.outputs['Object'],t.inputs['Vector']);return t.outputs[0]
    large=noise(10,.63,7);fine=noise(1330,.61,3)
    ramp=n.new('ShaderNodeValToRGB');c=ramp.color_ramp
    c.elements[0].position=.18;c.elements[0].color=(.006,.008,.012,1)
    c.elements[1].position=.84;c.elements[1].color=(.04,.047,.057,1)
    l(large,ramp.inputs[0]);l(ramp.outputs[0],surf.inputs['Base Color'])
    bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.36;bump.inputs['Distance'].default_value=.000103
    l(fine,bump.inputs['Height']);l(bump.outputs[0],surf.inputs['Normal'])
    o.data.materials.append(m);return o
bed=stage()
lights=[]
def light(name,position,at,width,height,watts,tint,roll=0):
    lamp=bpy.data.lights.new(name,'AREA');lamp.energy=watts;lamp.color=tint;lamp.shape='RECTANGLE';lamp.size=width;lamp.size_y=height
    obj=add(name,lamp);obj.location=position
    obj.rotation_mode='QUATERNION';obj.rotation_quaternion=(Vector(at)-Vector(position)).to_track_quat('-Z','Y')@Quaternion((0,0,1),math.radians(roll));lights.append(obj)
def lighting(side,ang):
    for obj in lights:bpy.data.objects.remove(obj,do_unlink=True)
    lights.clear()
    center=(0,-.036,-.012)
    light('Key',(side*.23,-.255,.32),center,.36,.17,6.5,(.90,.944,1.),15)
    light('Crown strip',(.036*side,.045,.29),center,.54,.045,4.7,(.83,.91,1.),77)
    light('Low warm card',(.222*side,.214,-.212),(0,.025,-.042),.29,.165,1.26,(1.,.84,.665),23)
    light('Raking warm strip',(.041*side,.255,.061),(0,.027,-.048),.19,.035,2.3,(1.,.81,.596),89)
    light('Front kicker',(.055*side,-.29,-.052),(0,-.15,.02),.18,.085,1.85,(.74,.88,1.),72)
    light('Soft pool',(.39*side,.0,.14),center,.49,.41,1.78,(.94,.969,1.),28)
    light('Toe strip',(.031*side,-.078,-.241),(0,-.01,-.045),.29,.046,1.47,(.75,.85,1.),107)
    light('Satin reflection',(.33*side,-ang*.32+.035,-.131 if abs(ang)>.27 else -.083),center,.29,.135,1.29,(.97,.982,1),-12)
def shot(key):
    # Side, yaw tangent, elevation tangent, lens, camera roll, focal target, framing width, output size.
    side,y,z,lens,roll,target,wide,w,h={
        'Hero':(1,-.425,.34,78,13,(0,-.034,-.020),.283,2800,1920),
        'Reverse':(-1,.32,.355,79,-6,(0,-.037,-.029),.296,2800,1920),
        'Grip':(1,.16,.18,85,-9,(.009,.028,-.043),.179,2400,1900),
        'Rear':(1,1.37,.56,82,4,(.005,.024,.016),.119,2200,1500),
        'Profile':(1,0.,0.,120,0,(0,-.04,-.028),.277,2800,1820)
    }[key]
    bed.location.x=-.01575 if side==1 else .0169
    bed.rotation_euler[2]=0 if side==1 else math.pi
    lighting(side,y)
    eye=Vector((side,y,z)).normalized()
    cam.data.lens=lens;cam.data.type='ORTHO' if key=='Profile' else 'PERSP';cam.data.ortho_scale=wide
    cam.location=Vector(target)+eye*(lens*wide/36.)
    cam.rotation_quaternion=(-eye).to_track_quat('-Z','Y')@Quaternion((0,0,1),math.radians(roll))
    if key=='Rear':
        lights[0].data.energy=1.28
        lights[4].data.energy=.62
    scale=1000./w if draft else min(1.,(2560 if key=='Hero' else 2160 if key=='Reverse' else 1920)/w)
    s.render.resolution_x=int(w*scale);s.render.resolution_y=int(h*scale)
    s.render.filepath=str(folder/('D9_'+key+'.png'))
    print('Photograph',key,flush=True)
    bpy.ops.render.render(write_still=True)
for name in argv[1:]:shot(name)
