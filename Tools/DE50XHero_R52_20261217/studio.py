from pathlib import Path
import bpy
from mathutils import Matrix,Vector
from math import radians
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).resolve().parent.name
dest=out/'Rig'
bpy.ops.wm.open_mainfile(filepath=str(dest/'DE50X_R52.blend'))
sc=bpy.context.scene;ctx=bpy.context
ctx.preferences.filepaths.save_version=0
cam=sc.camera;item=bpy.data.objects['AW52   /   Carry']
for obj in list(sc.objects):
    if obj!=cam and obj!=item:bpy.data.objects.remove(obj,do_unlink=True)
cam.animation_data_clear();item.animation_data_clear();sc.timeline_markers.clear()
bpy.data.orphans_purge(do_recursive=True)
sc.name='AX05  /  R5.2   •   game prop'
for k in list(sc.keys()):
    if k!='_RNA_UI':del sc[k]
sc['Asset']='Closed exterior / V9 viewmodel / R5.2'
sc.frame_start=1;sc.frame_end=1;sc.frame_set(1);sc.render.fps=60
item.name='AX05   /   V9 prop';item.matrix_world=Matrix.Rotation(radians(14.),4,'Z')@Matrix.Translation(Vector((0.,0.,-4.62)))
cam.data.lens=62.;cam.data.clip_start=.1;cam.data.dof.use_dof=False;cam.data.sensor_width=36
cam.location=Vector((-23,-14,6));cam.rotation_quaternion=(-cam.location).to_track_quat('-Z','Y')
def panel(n,xyz,bright,size,shape,col):
    light=bpy.data.lights.new(n,'AREA');light.shape='RECTANGLE'
    light.size=size;light.size_y=shape;light.energy=bright;light.color=col
    ob=bpy.data.objects.new(n,light);sc.collection.objects.link(ob);ob.location=xyz;ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
panel('Softbox',(-19,1,18),6450,14,19,(1.,.88,.77))
panel('Trim',(12,5,10),5300,9,20,(.67,.84,1.))
panel('Bounce',(7,-13,12),4800,4,24,(.8,.88,1.))
panel('Lower',(-9,20,-6),2480,4,14,(.94,.67,.48))
panel('Cool',(-11,-17,4),2500,3,15,(.8,.93,1.))
sc.render.resolution_x=1280;sc.render.resolution_y=1280
sc.render.film_transparent=True
sc.cycles.samples=42;sc.render.engine='CYCLES'
prefs=ctx.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
sc.cycles.device='GPU';sc.cycles.use_denoising=True;sc.cycles.denoiser='OPTIX'
ctx.view_layer.objects.active=item;item.select_set(True)
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
sc.render.filepath='//AX05.png'
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'AW52_Prop.blend'),relative_remap=False)
sc.render.filepath=str(out/'Review'/'AX05.png')
bpy.ops.render.render(write_still=True)
