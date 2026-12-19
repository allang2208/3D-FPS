"""Orthographic transparent inventory artwork from the delivered mesh, no hand sections."""
import bpy,math
from mathutils import Vector
from pathlib import Path
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
bpy.ops.wm.open_mainfile(filepath='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Thumb_R12/DE50X_V9_Standard_R12.blend')
(job/'Export').mkdir(parents=True,exist_ok=True)
s=bpy.context.scene;s.render.use_compositing=False;s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=1.;s.view_settings.gamma=1;s.render.use_sequencer=False;s.frame_set(224);s.render.film_transparent=True
s.render.engine='CYCLES';s.cycles.samples=18;s.cycles.use_denoising=True
s.render.resolution_x=960;s.render.resolution_y=640;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
s.camera.data.dof.use_dof=False
allow=['DE50X_Display','DE50X_Crown','DE50X_Accent','DE50X_Magazine_A']
for o in s.objects:
    if o.type in ('MESH','CURVE','LIGHT','FONT') and o.name not in allow:
        if o.name=='DE50X_Magazine_B':o.animation_data_clear()
        o.hide_render=True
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
for v,pwr,sz in [((-24,12,33),4800,28),((-30,-16,8),1620,22),((17,0,25),5600,16),((-34,6,4),3300,34),((-15,-33,-10),2400,18)]:
    a=bpy.data.lights.new('Product','AREA');a.energy=pwr;a.shape='DISK';a.size=sz
    t=bpy.data.objects.new('Product',a);s.collection.objects.link(t);t.location=center+Vector(v);t.rotation_euler=(center-t.location).to_track_quat('-Z','Y').to_euler()
s.world=bpy.data.worlds.new('Neutral');s.world.color=(.62,.66,.72)
s.render.filepath=str(job/'Export/ue_desert_eagle.png')
bpy.ops.render.render(write_still=True)
