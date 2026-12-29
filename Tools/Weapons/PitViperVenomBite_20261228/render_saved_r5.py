"""Render the saved artwork: this file does not construct a substitute scene."""
from pathlib import Path
import bpy,sys,json
src,job,out=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
args=sys.argv[sys.argv.index('--')+4:]
bpy.ops.wm.open_mainfile(filepath=str(job/'Model'/'PitViper2011_VenomBite_R5.blend'),load_ui=False)
scene=bpy.context.scene
art=job/'Artwork'/'R5'
art.mkdir(exist_ok=True,parents=True)
if 'GPU' in args:
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX';pref.refresh_devices()
    use=False
    for d in pref.devices:
        d.use=d.type=='OPTIX'
        if d.use:use=True;print('PV2ART GPU',d.name,flush=True)
    if use:scene.cycles.device='GPU'
scene.cycles.samples=32 if scene.cycles.device=='GPU' else 17
scene.cycles.adaptive_threshold=.047
scene.render.use_persistent_data=True
views=['06_Flutes','02_Port','01_Beauty','07_Shoulder','08_Length','03_Reverse','04_Crown','05_Fore','09_Glance']
for name in views:
    if 'all' not in args and name not in args:continue
    cam=bpy.data.objects[name];scene.camera=cam
    w,h=tuple(cam['art_size'])
    scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.render.filepath=str(art/(name.split('_',1)[1]+'.png'))
    bpy.ops.render.render(write_still=True)
    print('PV2ART',name,w,h,flush=True)
