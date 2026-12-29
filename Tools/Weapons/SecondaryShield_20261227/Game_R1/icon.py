"""Gunsmith icon asset only. No gameplay/render review job."""
import bpy,sys
from mathutils import Vector
from pathlib import Path
source,work=map(Path,sys.argv[sys.argv.index('--')+1:][:2])
bpy.ops.wm.open_mainfile(filepath=str(source/'SD01_Master.blend'),load_ui=False,use_scripts=False)
s=bpy.context.scene
for c in s.collection.children:c.hide_render=('PBR' not in c.name)
def place(data,xyz):
    obj=bpy.data.objects.new(data.name,data);s.collection.objects.link(obj)
    obj.location=Vector(xyz)*.001
    obj.rotation_euler=(Vector((0,0,.016))-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj
s.world=bpy.data.worlds.new('Icon studio');s.world.use_nodes=True
s.world.node_tree.nodes['Background'].inputs[0].default_value=(.7,.7,.7,1.)
for p,w,e in [((-70,-90,110),.12,.26),((60,70,100),.075,.21),((70,-80,18),.064,.11),((-80,-35,25),.075,.07)]:
    d=bpy.data.lights.new('Key','AREA');d.shape='DISK';d.size=w;d.energy=e
    place(d,p)
cam=bpy.data.cameras.new('Icon');cam.type='ORTHO';cam.ortho_scale=.102;cam.clip_start=.0001
s.camera=place(cam,(-145,-284,88))
s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=True
s.render.resolution_x=s.render.resolution_y=1024;s.render.resolution_percentage=100
s.render.film_transparent=True;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
s.view_settings.exposure=.83
s.render.filepath=str(work/'SD01_cutout.png')
bpy.ops.render.render(write_still=True)
