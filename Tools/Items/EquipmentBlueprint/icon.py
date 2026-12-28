"""Inventory artwork from LOD0 using the existing 85mm / 16.5 degree book format."""
import bpy,sys
from pathlib import Path
from math import radians,cos,sin
from mathutils import Vector
root=Path(sys.argv[sys.argv.index('--')+1])
out=root/'Icons'
out.mkdir(exist_ok=True)
afternoon='--afternoon' in sys.argv
bpy.ops.wm.open_mainfile(filepath=str(root/('AfternoonNotebook.blend' if afternoon else 'EquipmentBlueprint.blend')))
sc=bpy.context.scene
for c in sc.collection.children:
    c.hide_render=c.hide_viewport=c.name!='LOD0'
bpy.context.view_layer.update()
ob=bpy.data.collections['LOD0'].objects[0]
sc.render.engine='CYCLES'
sc.cycles.samples=104
sc.cycles.max_bounces=6
sc.cycles.adaptive_threshold=.009
sc.cycles.use_denoising=True
sc.render.resolution_x=sc.render.resolution_y=512
sc.render.resolution_percentage=100
sc.render.film_transparent=True
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGBA'
sc.view_settings.view_transform='AgX'
try:
    sc.view_settings.look='AgX - Base Contrast'
except TypeError:
    sc.view_settings.look='None'
sc.view_settings.exposure=.06
sc.world=bpy.data.worlds.new('Neutral bounce')
sc.world.use_nodes=True
env=sc.world.node_tree.nodes['Background']
env.inputs[0].default_value=(.78,.8,.85,1)
env.inputs[1].default_value=.28
def aim(obj,target):
    obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()
def light(name,pt,energy,color,sx,sy):
    lamp=bpy.data.lights.new(name,'AREA')
    lamp.energy=energy
    lamp.color=color
    lamp.shape='RECTANGLE'
    lamp.size=sx
    lamp.size_y=sy
    o=bpy.data.objects.new(name,lamp)
    sc.collection.objects.link(o)
    o.location=pt
    aim(o,Vector((0,0,.01)))
light('Front upper right',(.46,-.35,.34),11.2,(1,.95,.88),.27,.31)
light('Spine relief',(-.42,-.35,.10),4.25,(.84,.90,.98),.28,.36)
light('Lower page edges',(.03,-.41,-.34),2.45,(.96,.89,.79),.35,.17)
light('Brass edge',(-.32,.18,.25),7,(1,.88,.72),.26,.35)
camdata=bpy.data.cameras.new('Book portrait')
camdata.lens=85
camdata.sensor_width=36
camdata.clip_start=.001
cam=bpy.data.objects.new('Inventory',camdata)
sc.collection.objects.link(cam)
sc.camera=cam
yaw=radians(16.5)
center=Vector((.015,0,-.009))
cam.location=center+Vector((-sin(yaw),-cos(yaw),.009))*.829
aim(cam,center)
# Shift the lens around the projected volume so side slips are fully framed.
frame=cam.rotation_euler.to_quaternion().inverted()
proj=[frame@(ob.matrix_world@v.co-cam.location) for v in ob.data.vertices]
for dim,key in [(0,'shift_x'),(1,'shift_y')]:
    p=[v[dim]/-v.z*85/36 for v in proj]
    setattr(camdata,key,(min(p)+max(p))/2)
sc.render.filepath=str(out/('afternoon_notebook.png' if afternoon else 'equipment_blueprint_book.png'))
bpy.ops.render.render(write_still=True)
print('BOOK_ICON',sc.render.filepath,flush=True)
