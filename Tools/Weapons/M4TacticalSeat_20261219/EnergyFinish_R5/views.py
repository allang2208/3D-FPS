from pathlib import Path
import bpy,sys,os,json,numpy as np
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'EnergyRail_R2'))
from studio import camera,shot
dest,work,out,emitter=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:4]]
old=dest.parent/'EnergyFinish_R4'/'M4_Energy_Finish_R4.blend'
new=dest/'M4_Energy_Finish_R5.blend'
def open_file(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    bpy.context.preferences.filepaths.save_version=0
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX'
    devices=prefs.get_devices_for_type('OPTIX')
    if any(d.type=='OPTIX' for d in devices):
        for d in devices:d.use=(d.type=='OPTIX')
        sc.cycles.device='GPU'
    return sc
cams={
'Windows':((-17.8,-145.8,18.9),(-1,.49,.23),44,2880,1830,225),
'Front':((-18,-132.3,17.6),(-1,0,0),71,3150,1820),
'Crop':((-18,-123.8,37.4),(-1,-.286,.214),142,3520,2032,516),
'Checkering':((-15,-25,76),(-1,.445,.39),108,3400,1970,364),
'Status':((-17,-133,25),(-1,-.41,.38),101,3280,1840,350),
'Detail':((-13,-80,59),(-1,-.10,.123),217,3840,2136,925),
'Reactor':((-22,-129,74),(-1,-.3,.302),100,3100,1950,380),
'Receiver':((-14,-74,70),(-1,-.215,.312),246,3520,1900,705),
'Guard':((-18,-265,74),(-1,-.385,.456),218,3520,1900,610),
'Rifle':((0,-139,13.7),(-1,-.102,.126),865,3840,1600),
'BL01':((-18,-265,74),(-1,-.385,.456),218,3520,1900,610),
'Left':((0,-139,13.7),(1,.11,.17),861,3840,1600),
'Claws':((0,-424,70),(-1,-.56,.32),240,3200,1712,581),
'Hero':((0,-163,22),(-1,-.68,.40),807,4096,1960,1660),
'Macro':((-16,-223,86),(-1,.58,.41),119,3200,1950,446),
'Rail':((-10,-36,94),(-1,.52,.573),152,3200,1856,453),
}
if __name__=='__main__':
    key,*shots=sys.argv[sys.argv.index('--')+5:]
    sc=open_file(old if key=='R4' else new)
    if key=='R5':
        sc.cycles.samples=52
        sc.cycles.adaptive_threshold=.021
    bl=next(c for c in sc.collection.children if c.name.startswith('02  |  BL-01'))
    for label in shots:
        bl.hide_render=label!='BL01'
        camera(sc,*cams[label]);shot(sc,out,key+'_'+label,1680 if label in ('Rifle','Hero','Left','Detail') else 1460)
