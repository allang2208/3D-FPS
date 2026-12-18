from pathlib import Path
import bpy,sys,json,os
from mathutils import Vector
t=Path(__file__).resolve().parent;root=t.parents[2]
w=root/'Work'/t.parent.name/t.name
src=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name/t.name/'QBZ191_Skeleton_R2.blend'
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
sys.path.insert(0,str(Path.home()/'.codex/skills/ue5-weapon-workflow/scripts'))
from apply_modification_icon_grayscale import apply_grayscale,neutral_output
sc=bpy.context.scene
sc.render.engine='CYCLES'
pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.get_devices()
for device in pref.devices:device.use=device.type=='OPTIX'
sc.cycles.device='GPU' if any(d.type=='OPTIX' for d in pref.devices) else 'CPU'
sc.cycles.samples=14;sc.cycles.use_denoising=True
cam=bpy.data.objects['Side'];sc.camera=cam
kit=[o for o in sc.objects if o.get('Slot')]
sc.render.resolution_x=1320;sc.render.resolution_y=1320;sc.render.resolution_percentage=100
sc.render.film_transparent=True;sc.render.image_settings.color_mode='RGBA';sc.render.image_settings.file_format='PNG'
raw=w/'Raw';raw.mkdir(exist_ok=True)

name='ue_qbz191_stock_skeleton'
apply_grayscale(kit);neutral_output(sc)
cam.data.ortho_scale=.279
sc.render.filepath=str(raw/(name+'.png'))
bpy.ops.render.render(write_still=True)
(w/'icons_source.json').write_text(json.dumps([name]))
