import sys,os
from pathlib import Path
home=Path(os.environ['LOCK_TOOLS'])
exec(compile((home/'ue_base.py').read_text(),str(home/'ue_base.py'),'exec'))
jobs=json.loads((batch/'jobs.json').read_text())
indir=batch/'Input'
def mesh(name):
    obj=u.load_asset(jobs[name])
    if not obj:raise RuntimeError(name)
    return obj
def inp():
    rec={}
    for key in jobs:
        if key=='trim':continue
        obj=mesh(key)
        dm=read(obj)
        data=dict(slots=[str(s.material_slot_name)for s in obj.static_materials],lods=SM_SUB.get_lod_count(obj))
        data['scale']=str(SM_SUB.get_lod_build_settings(obj,0).get_editor_property('build_scale3d'))
        for name in ['Emitter','AimGuide']:
            if obj.find_socket(name):
                v=obj.find_socket(name).get_editor_property('relative_location')
                data[name]=[v.x,v.y,v.z]
        data.update(faces=write(dm,indir/(key+'.bin')))
        rec[key]=data
        (batch/'records.json').write_text(json.dumps(rec,indent=2))
        u.log('S12K_READ '+key+' '+str(data['faces']))
        del dm
        gc.collect()
if mode=='input':inp()
else:exec(compile((home/'save.py').read_text(),str(home/'save.py'),'exec'))
