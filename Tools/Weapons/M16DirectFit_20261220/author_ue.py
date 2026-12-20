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
def skeletal(obj):
    dm,status=AU.copy_mesh_from_skeletal_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_index=0))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(obj.get_name())
    return dm
def inp():
    rec={}
    for key in (['SK2','SK0','SK1']+[k for k in jobs if not k.startswith('SK') and k!='trim']):
        obj=mesh(key);data={}
        if key.startswith('SK'):
            dm=skeletal(obj)
            data.update(lods=S.get_lod_count(obj),slots=[str(s.material_slot_name) for s in obj.materials],skeleton=obj.skeleton.get_path_name())
            _,bones=BW.get_all_bones_info(dm)
            b=next(v for v in bones if str(v.name).lower()=='wpn_root')
            a=b.world_transform;t=a.translation;q=a.rotation;s=a.scale3d
            data.update(joint=b.index,wpn=[t.x,t.y,t.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z])
            try:data['morphs']=[x.get_name() for x in obj.get_editor_property('morph_targets')]
            except Exception:data['morphs']='unavailable'
        else:
            dm=read(obj)
            data.update(slots=[str(s.material_slot_name) for s in obj.static_materials])
            for name in ['Emitter','AimGuide']:
                if obj.find_socket(name):
                    v=obj.find_socket(name).get_editor_property('relative_location')
                    data[name]=[v.x,v.y,v.z]
        data.update(faces=write(dm,indir/(key+'.bin')))
        rec[key]=data
        (batch/'records.json').write_text(json.dumps(rec,indent=2))
        u.log('M16_READ '+key+' '+str(data['faces']))
        del dm
        gc.collect()
if mode=='input':inp()
else:exec(compile((home/'save.py').read_text(),str(home/'save.py'),'exec'))
