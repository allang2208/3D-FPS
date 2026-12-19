"""Orthographic transparent inventory artwork from the delivered mesh, no hand sections."""
import bpy,math
from mathutils import Vector
from pathlib import Path
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
bpy.ops.wm.open_mainfile(filepath='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R5/Animation/N9_V9_ActionLibrary_R5.blend',load_ui=False)
s=bpy.context.scene;s.render.use_sequencer=False;s.render.film_transparent=True
s.camera.data.dof.use_dof=False
s.render.resolution_percentage=100
s.render.engine='CYCLES';s.cycles.samples=10;s.cycles.use_denoising=True
s.render.resolution_x=960;s.render.resolution_y=640;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
s.camera.data.dof.use_dof=False
allow=[]
for o in s.objects:
    if o.type=='MESH' and o.name!='V9_Hands_N9' and not o.name.startswith(('B /','C /')):
        o.parent=None;o.modifiers.clear();allow.append(o.name)
    elif o.type in ('MESH','LIGHT'):o.hide_render=True
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
pts=[]
for name in allow:
    o=bpy.data.objects[name].evaluated_get(dg)
    pts.extend([o.matrix_world@v.co for v in o.data.vertices])
lo=Vector([min(v[k] for v in pts) for k in range(3)]);hi=Vector([max(v[k] for v in pts) for k in range(3)])
center=(lo+hi)*.5
cam=bpy.data.objects.new('InventoryCamera',bpy.data.cameras.new('InventoryCamera'));s.collection.objects.link(cam);s.camera=cam
cam.data.type='ORTHO';cam.data.ortho_scale=max(hi[1]-lo[1],(hi[2]-lo[2])*1.5)*1.08
cam.location=center+Vector((-85,5,5));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
for v,pwr,sz in [((-24,12,33),52,28),((-30,-16,8),22,18),((17,0,25),65,16)]:
    a=bpy.data.lights.new('Product','AREA');a.energy=pwr;a.shape='DISK';a.size=sz
    t=bpy.data.objects.new('Product',a);s.collection.objects.link(t);t.location=center+Vector(v);t.rotation_euler=(center-t.location).to_track_quat('-Z','Y').to_euler()
s.world=bpy.data.worlds.new('Neutral');s.world.color=(.44,.44,.44)
s.render.filepath=str(job/'Export/ue_nightjar_n9.png')
bpy.ops.render.render(write_still=True)
