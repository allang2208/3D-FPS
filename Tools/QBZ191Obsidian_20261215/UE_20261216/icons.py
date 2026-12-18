from pathlib import Path
import bpy,sys,json,os
from mathutils import Vector
t=Path(__file__).resolve().parent;root=t.parents[2]
w=root/'Work/QBZ191ObsidianUE_20261216'
src=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name/'V5/Blend/QBZ191_Obsidian_V5.blend'
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
sys.path.insert(0,str(Path.home()/'.codex/skills/ue5-weapon-workflow/scripts'))
from apply_modification_icon_grayscale import apply_grayscale,neutral_output
sc=bpy.context.scene
sc.render.engine='CYCLES'
pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.get_devices()
for device in pref.devices:device.use=device.type=='OPTIX'
sc.cycles.device='GPU' if any(d.type=='OPTIX' for d in pref.devices) else 'CPU'
sc.cycles.samples=14;sc.cycles.use_denoising=True
cam=bpy.data.objects['01   /   L'];sc.camera=cam
kit=[o for o in sc.objects if o.get('SOURCE_SLOT')]
sc.render.resolution_x=1320;sc.render.resolution_y=1320;sc.render.resolution_percentage=100
sc.render.film_transparent=True;sc.render.image_settings.color_mode='RGBA';sc.render.image_settings.file_format='PNG'
raw=w/'Raw';raw.mkdir(exist_ok=True)
sets={
'ue_qbz191_receiver_qbz191_obsidian_system':('01','02','08'),
'ue_qbz191_stock_qbz191_obsidian_stock':('06','07'),
'ue_qbz191_muzzle_qbz191_obsidian_brake':('03',),
'ue_qbz191_reargrip_qbz191_obsidian_grip':('05',),
'ue_qbz191_magazine_qbz191_obsidian_magazine':('04',)}
def render(key,slots):
 corners=[]
 for obj in kit:
  obj.hide_render=not obj['SOURCE_SLOT'][:2] in slots
  if not obj.hide_render:corners.extend(cam.rotation_euler.to_matrix().inverted()@(obj.matrix_world@Vector(x)) for x in obj.bound_box)
 lo=Vector([min(pt[i] for pt in corners) for i in range(3)])
 hi=Vector([max(pt[i] for pt in corners) for i in range(3)])
 cam.location=cam.rotation_euler.to_matrix()@((lo+hi)*.5+Vector((0,0,1.48)))
 cam.data.ortho_scale=max(hi.x-lo.x,hi.y-lo.y)*1.12
 sc.render.filepath=str(raw/(key+'.png'))
 bpy.ops.render.render(write_still=True)
render('ue_qbz191_qbz191_obsidian_system',tuple(f'{i:02d}' for i in range(1,9)))
apply_grayscale(kit);neutral_output(sc)
for key,slots in sets.items():render(key,slots)
(w/'icons_source.json').write_text(json.dumps(list(sets)),encoding='utf-8')
