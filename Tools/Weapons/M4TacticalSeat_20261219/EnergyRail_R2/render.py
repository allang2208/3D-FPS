"""Render the saved authoring copy and compare against the unmodified body on identical cameras."""
import sys,bpy
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import camera,shot
args=sys.argv[sys.argv.index('--')+1:]
dest,work,out,device=map(lambda a:Path(a).resolve(),args[:4])
bpy.ops.wm.open_mainfile(filepath=str(dest/'M4_Energy_RH_Rail.blend'),load_ui=False,use_scripts=False)
sc=bpy.context.scene
prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX'
devices=prefs.get_devices_for_type('OPTIX')
if any(d.type=='OPTIX' for d in devices):
    for d in devices:d.use=(d.type=='OPTIX')
    sc.cycles.device='GPU'
rail=next(c for c in sc.collection.children if c.name.startswith('01  |  M4 Energy'))
bl=next(c for c in sc.collection.children if c.name.startswith('02  |  BL-01'))
orig=next(c for c in sc.collection.children if c.name.startswith('03  |  Reference'))
receiver=bpy.data.objects['M4Energy_Body_root']
# Guard overview focuses the entire addition. No crop around the collar.
profile=((-11,-302,72),(-1,0,0),207,2880,1224)
macro=((-19,-297,71.8),(-1,-.495,.47),152,3200,1872,535)
mounted=((-26,-302,72),(-1,-.54,.60),202,3200,1872,590)
whole=((0,-139,13.7),(-1,-.102,.126),865,3840,1600)
scenes={'01_Rail':macro,'02_Side':profile,'03_Mounted':mounted,'04_Rifle':whole,'05_Seat':((-27,-305,72),(-.81,-1,.535),128,2800,1776,445),
        '06_Armed':whole,'07_BareMatch':mounted,'00_Original':profile}
for label in (args[4:] or scenes.keys()):
    new=label!='00_Original'
    orig.hide_render=new;receiver.hide_render=not new;rail.hide_render=not new
    bl.hide_render=label not in ('03_Mounted','06_Armed','05_Seat')
    camera(sc,*scenes[label]);shot(sc,out,label,1600 if label in ('04_Rifle','06_Armed') else 1460)
