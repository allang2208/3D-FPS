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


def one(path):
    mi=ue.load_asset(path)
    ensure(mi and mi.get_path_name().split('.')[0]==path,path)
    mat=mi
    seen=set()
    while mat and not isinstance(mat,ue.Material):
        ensure(mat.get_path_name() not in seen,'cycle')
        seen.add(mat.get_path_name())
        mat=prop(mat,'parent')
    ensure(isinstance(mat,ue.Material),path)
    return dict(path=path,source=mat.get_path_name(),usage=prop(mat,'used_with_nanite'),
                auto=prop(mat,'automatically_set_usage_in_editor'),instanced=prop(mat,'used_with_instanced_static_meshes'),
                blend=str(prop(mat,'blend_mode')),twoSided=prop(mat,'two_sided'))
def main():
    ensure(Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()==PROJECT,'project')
    data=json.loads((HERE/'overrides.json').read_bytes())
    batch=os.environ['FPSGAME_QUEUE_BATCH']
    report=dict(batch=batch,engine=ue.SystemLibrary.get_engine_version(),fileSha=hashlib.sha256((HERE/'overrides.json').read_bytes()).hexdigest(),materials=[],referencers={})
    paths=data['materials']+['/Game/Props/WarehouseCrateTiers20260924/Materials/M_Crate_'+x for x in ('Gold','Silver','Gem')]
    for p in paths:report['materials'].append(one(p))
    for name in data['meshes']:
        if not name.startswith('Props/'):continue
        report['referencers'][name]=sorted(str(x)for x in ue.EditorAssetLibrary.find_package_referencers_for_asset('/Game/'+name,False))
    out=PROJECT/'Docs/Production/VaultMeshReview20270102'/(batch+'-mat.json')
    with out.open('x',encoding='utf8')as f:json.dump(report,f,indent=2,ensure_ascii=False)
    ue.log('VAULTMATERIAL '+str(out))
main()