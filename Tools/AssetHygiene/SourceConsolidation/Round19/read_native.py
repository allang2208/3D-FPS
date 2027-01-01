"""Snapshot native LOD counts and reduction settings. Read only, no gameplay or rendering."""
from pathlib import Path
import sys,json,hashlib
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path[:0]=[str(project/'Tools/Build'),str(Path(__file__).resolve().parent)]
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
from assets19 import *
def prop(v,k):
    try:return v.get_editor_property(k)
    except Exception:return None
root=project/'Content/Weapons'
dest=project/'Work'/BATCH/'Harvest/Native'
dest.mkdir(parents=True,exist_ok=False)
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)or u.new_object(u.SkeletalMeshEditorSubsystem)
for g in GUN:
    entries={}
    for n in allpaths(g,root)['rig']:
        asset='/Game/Weapons/'+n
        obj=u.load_asset(asset)
        if obj is None:raise ValueError(n)
        lods=sub.get_lod_count(obj);info=prop(obj,'lod_info')or []
        row=dict(package=asset,sha=hashlib.sha256((root/(n+'.uasset')).read_bytes()).hexdigest(),
            skeleton=obj.skeleton.get_path_name(),morphs=[str(x)for x in obj.get_all_morph_target_names()],
            materials=[x.material_interface.get_path_name()if x.material_interface else None for x in obj.materials],levels=[])
        for i in range(lods):
            q=sub.get_lod_reduction_settings(obj,i)if hasattr(sub,'get_lod_reduction_settings')else None
            cfg={k:prop(q,k)for k in ('base_lod','remap_morph_targets','num_of_triangles_percentage','num_of_vert_percentage')}
            row['levels'].append(dict(vertices=int(sub.get_num_verts(obj,i)),screen=str(prop(info[i],'screen_size'))if i<len(info)else None,reduction=cfg))
        entries[key(n)]=row
    with (dest/(g+'.json')).open('x',encoding='utf8')as f:json.dump(entries,f,default=str,sort_keys=True)
u.log('PISTOL NATIVE INPUTS COMPLETE')
