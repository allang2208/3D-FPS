from pathlib import Path
import bpy,sys,os,json,numpy as np
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'EnergyRail_R2'))
from studio import camera,shot
dest,work,out,emitter=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:4]]
old=dest.parent/'EnergyRail_R2'/'M4_Energy_RH_Rail.blend'
new=dest/'M4_Energy_Finish_R3.blend'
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
    sc=open_file(old if key=='R2' else new)
    if key=='R2':
        for name in ('M4Energy_Body_root','M4Energy_PlasmaCore_root','M4Energy_Accents_root','SM_M4_EnergyAccel_Stock','SM_M4_EnergyAccel_Magazine','SM_M4_EnergyAccel_RearGrip'):
            ob=bpy.data.objects[name];me=ob.data;me.calc_loop_triangles()
            p=np.array([tuple(ob.matrix_world@v.co*1000) for v in me.vertices])*[-1,-1,1]
            f=np.array([list(t.vertices) for t in me.loop_triangles])
            np.savez(work/(name+'.npz'),p=p,f=f)
        print('source extracted',flush=True)
    bl=next(c for c in sc.collection.children if c.name.startswith('02  |  BL-01'))
    for label in shots:
        bl.hide_render=label!='BL01'
        camera(sc,*cams[label]);shot(sc,out,key+'_'+label,1670 if label in ('Rifle','Hero','Left') else 1480)
