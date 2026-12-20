import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import *
# Render from the persisted self-contained native asset.
bpy.ops.wm.open_mainfile(filepath=str(src/'CanopyRest_R1.blend'),load_ui=False)
s=bpy.context.scene
pref=bpy.context.preferences.addons['cycles'].preferences
try:
    pref.compute_device_type='OPTIX';pref.refresh_devices()
    for d in pref.devices:d.use=d.type=='OPTIX'
    s.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
except Exception:s.cycles.device='CPU'
if 'cpu' in sys.argv:s.cycles.device='CPU'
s.render.use_persistent_data=True
for view in ['01_Front','02_Right_Foot','03_Back']:
    s.camera=bpy.data.objects[view]
    w,h=s.camera['pixels']
    print('CYCLES',s.cycles.device,view,w,h,flush=True)
    render(s,out/('T8_'+view+'.png'),w,h,48)
