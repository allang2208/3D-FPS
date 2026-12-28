"""Catalogue imagery only. Neutral material never replaces in-game shaders."""
import sys,bpy,math
from pathlib import Path
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from comp import *
helper=ROOT/'skills/_shared/ue5-weapon-workflow/scripts'
if not (helper/'apply_modification_icon_grayscale.py').is_file():helper=Path.home()/'.codex/skills/ue5-weapon-workflow/scripts'
sys.path.insert(0,str(helper))
from apply_modification_icon_grayscale import apply_grayscale,neutral_output
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
with bpy.data.libraries.load(str(R/'725_Xuanyu_R1.blend'),link=False) as (_,target):
    target.objects=['SM_725_Stock_Xuanyu']
ob=target.objects[0];ob.parent=None
sc.collection.objects.link(ob)
v=ob.data.vertices
mn=Vector(min(p.co[j] for p in v) for j in range(3));mx=Vector(max(p.co[j] for p in v) for j in range(3))
ob.matrix_world=Matrix.Scale(.884/(mx.y-mn.y),4)@Matrix.Rotation(math.pi/2,4,'Z')@Matrix.Translation(-(mx+mn)/2)
apply_grayscale([ob])
sc.world=bpy.data.worlds.new('Catalogue neutral');sc.world.color=(.22,.22,.22)
sc.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for device in prefs.devices:device.use=device.type=='OPTIX'
sc.cycles.device='GPU' if any(t.use for t in prefs.devices) else 'CPU'
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
sc.render.resolution_percentage=100;sc.render.film_transparent=True
sc.render.resolution_x=sc.render.resolution_y=1024
sc.cycles.samples=64;sc.cycles.use_denoising=True;sc.cycles.max_bounces=6
sc.render.dither_intensity=0;sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=-.32
neutral_output(sc)
def box(label,pos,power,x,y):
    l=bpy.data.lights.new(label,'AREA');l.shape='RECTANGLE';l.size=x;l.size_y=y;l.energy=power
    o=bpy.data.objects.new(label,l);sc.collection.objects.link(o);o.location=pos;o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
box('Key',(-.26,-.36,.68),19.,1.38,.35)
box('Diffuser',(-.61,-.67,.12),4.2,.43,.88)
box('Rim',(.04,.26,.44),18.,1.05,.215)
box('Lower seam',(.1,-.17,-.45),6.2,.9,.064)
box('End',(.63,-.3,.12),7.4,.21,.57)
cam=bpy.data.objects.new('Profile',bpy.data.cameras.new('Competition 725'))
sc.collection.objects.link(cam);sc.camera=cam
cam.data.clip_start=.001;cam.data.clip_end=10;cam.data.type='ORTHO';cam.data.ortho_scale=1.
cam.location=(0,-2,0);cam.rotation_euler=(math.pi/2,0,0)
sc.render.filepath=str(OUT/'Raw'/(icon+'.png'))
bpy.ops.render.render(write_still=True)
sc.render.filepath='//Raw/'+icon+'.png'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'CompetitionIcon.blend'),compress=True)
