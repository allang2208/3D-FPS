"""UE5.8. Read the original 160 mesh packages. No editing, rebuilding or saving assets."""
import os,sys,json,hashlib,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[2]
sys.path.insert(0,str(PROJECT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
import unreal as ue

def ensure(ok,info):
    if not ok:raise RuntimeError(info)

def prop(obj,key,default=None):
    try:return obj.get_editor_property(key)
    except Exception:return default

def material_info(slot):
    mat=slot.material_interface
    data={'slot':str(slot.material_slot_name),'material':mat.get_path_name() if mat else None}
    if not mat:return data
    seen=set()
    while mat and not isinstance(mat,ue.Material):
        if mat.get_path_name() in seen:break
        seen.add(mat.get_path_name())
        mat=prop(mat,'parent')
    if mat and isinstance(mat,ue.Material):
        data.update(parent=mat.get_path_name(),blend=str(prop(mat,'blend_mode')),naniteUsage=prop(mat,'used_with_nanite'),twoSided=prop(mat,'two_sided'))
    return data

def load_one(row):
    path='/Game/'+row['name']
    mesh=ue.load_asset(path)
    ensure(isinstance(mesh,ue.StaticMesh),path+' failed to load as StaticMesh')
    ensure(mesh.get_path_name().split('.')[0]==path,path+' redirect')
    ns=mesh.get_editor_property('nanite_settings')
    count=int(mesh.get_num_lods())
    classic=[int(mesh.get_num_triangles(i)) for i in range(count)]
    ntri=int(mesh.get_num_nanite_triangles()); nv=int(mesh.get_num_nanite_vertices())
    flags={'enabled':bool(ns.enabled),'triangles':ntri,'vertices':nv,
           'fallbackTriangles':classic,'fallbackSetting':str(prop(ns,'generate_fallback')),
           'fallbackPct':prop(ns,'fallback_percent_triangles'),'lodCount':count,
           'explicitTangents':prop(ns,'explicit_tangents'),'materials':[material_info(m)for m in mesh.static_materials]}
    if hasattr(mesh,'has_valid_nanite_data'):
        flags['validNaniteData']=bool(mesh.has_valid_nanite_data())
    return flags

def main():
    ensure(Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()==PROJECT,'Wrong project')
    batch=os.environ['FPSGAME_QUEUE_BATCH']
    root=PROJECT/'Docs/Production/VaultMeshReview20270102'
    file=root/(batch+'.json')
    ensure(not file.exists(),'Never overwrite an engine readback')
    jobs=json.loads((HERE/'input.json').read_bytes())['items']
    ensure(len(jobs)==160 and len({x['name']for x in jobs})==160,'Unstable scope')
    report=dict(batch=batch,engine=ue.SystemLibrary.get_engine_version(),time=time.time(),scopeSHA256=hashlib.sha256((HERE/'input.json').read_bytes()).hexdigest(),rows=[],errors={})
    for index,row in enumerate(jobs):
        try:report['rows'].append(dict(name=row['name'],**load_one(row)))
        except Exception:report['errors'][row['name']]=traceback.format_exc()[-800:]
        if (index+1)%16==0:
            ue.log('VAULTNANITE read %d, errors %d'%(index+1,len(report['errors'])))
            ue.SystemLibrary.collect_garbage()
    with file.open('x',encoding='utf8')as f:json.dump(report,f,ensure_ascii=False,indent=2)
    ue.log('VAULTNANITE complete '+str(file))
    ensure(not report['errors'],str(list(report['errors'].items())[:1]))
main()