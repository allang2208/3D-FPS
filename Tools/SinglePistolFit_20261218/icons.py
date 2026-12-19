"""Orthographic transparent inventory artwork from the delivered mesh, no hand sections."""
import bpy,math
from mathutils import Vector
from pathlib import Path
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
import sys
from mathutils import Matrix
viper='--viper' in sys.argv
art=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')
out=job/'Export';out.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(art/('PitViperV2_20261218/Export/Rigs/PitViper_V2_single.blend' if viper else 'NightjarN9_20261217/R5/Animation/N9_V9_ActionLibrary_R5.blend')),load_ui=False)
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=True
s.render.use_sequencer=False;s.render.film_transparent=True;s.render.use_compositing=False
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=1.30 if viper else .88;s.view_settings.gamma=1
s.render.resolution_x=768;s.render.resolution_y=512;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
allow=[]
for o in s.objects:
    if o.type=='MESH' and (('slot' in o) if viper else (o.name!='V9_Hands_N9' and not o.name.startswith(('B /','C /')))):
        if viper:
            tr=Matrix.Diagonal((-100.,-100.,100.,1.))@o.parent.data.bones['WPN_root'].matrix_local.inverted()
            o.data.transform(tr);o.matrix_basis=Matrix.Identity(4)
        o.parent=None;o.modifiers.clear();allow.append(o.name);o.hide_render=False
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
cam.location=center+Vector((-85,3,3));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
for v,pwr,sz in [((-24,12,33),4800,28),((-30,-16,8),1650,22),((17,0,25),5800,14),((-34,6,4),4200 if viper else 2700,34),((-15,-33,-10),2400,18)]:
    a=bpy.data.lights.new('Product','AREA');a.energy=pwr;a.shape='DISK';a.size=sz
    t=bpy.data.objects.new('Product',a);s.collection.objects.link(t);t.location=center+Vector(v);t.rotation_euler=(center-t.location).to_track_quat('-Z','Y').to_euler()
s.world=bpy.data.worlds.new('Neutral');s.world.color=(.62,.66,.72)
s.render.filepath=str(out/('ue_pit_viper2011.png' if viper else 'ue_nightjar_n9.png'))
bpy.ops.render.render(write_still=True)
