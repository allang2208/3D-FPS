"""Read saved Viper arms + gun RenderData, separated by section. Never save packages."""
import json, os, sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
import unreal as u

base=Path(os.environ['VIPER_CLOSEOUT'])
prod=base.parents[2]
hosts=json.loads((prod/'PitViperVenomBite_20261228/Game_R5/Rigs/hosts.json').read_text(encoding='utf-8-sig'))
editor=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
vec='/Game/Weapons/PitViper2011/VectorCalibration_R4'
def prop(o,k):
    try:return o.get_editor_property(k)
    except Exception:return None

def measure(pkg):
    sk=u.load_asset(pkg)
    if not sk:raise RuntimeError(pkg)
    names=[str(slot.material_slot_name) for slot in sk.materials]
    lod_info=prop(sk,'lod_info') or []
    obj=dict(path=pkg,skeleton=sk.skeleton.get_path_name(),slots=names,
        morphs=sorted(str(n) for n in sk.get_all_morph_target_names()),lods=[],
        materials=[s.material_interface.get_path_name() if s.material_interface else None for s in sk.materials],
        nanite=prop(prop(sk,'nanite_settings'),'enabled'))
    for index in range(editor.get_lod_count(sk)):
        dm,result=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=index))
        ids=u.GeometryScript_List.convert_index_list_to_array(u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)[1])
        hist=Counter(int(k) for k in ids if k>=0)
        tris=dm.get_triangle_count()
        if not tris or sum(hist.values())!=tris:raise RuntimeError((pkg,index,result))
        arms=sum(v for k,v in hist.items() if 'manny_skin' in names[k].lower())
        size=prop(prop(lod_info[index],'screen_size'),'default') if index<len(lod_info) else None
        obj['lods'].append(dict(tris=tris,arms=arms,gun=tris-arms,verts=editor.get_num_verts(sk,index),
            screen_size=size,sections={str(k)+' '+names[k]:v for k,v in sorted(hist.items())}))
    return obj

report={'rigs':{},'audio':{},'errors':{}}
for rig,row in hosts.items():
    group=report['rigs'][rig]={}
    for key,pkg in [('factory',row['source']),('venom',row['target']),('vector',vec+'/SK_DEB01_'+rig)]:
        try:
            group[key]=measure(pkg)
        except Exception as e:
            report['errors'][pkg]=repr(e)
for i in range(1,4):
    for j in range(1,4):
        name=f'SW_VectorLock_{i}_{j}'
        wave=u.load_asset(vec+'/Audio/'+name)
        if wave:
            report['audio'][name]=dict(volume=prop(wave,'volume'),priority=prop(wave,'priority'),
                duration=prop(wave,'duration'),groups=[v.get_name() for v in (prop(wave,'concurrency_set') or [])],
                source=u.EditorAssetLibrary.get_metadata_tag(wave,'FPSGAME_AudioPipeline'))
        else:report['errors'][name]='missing'
(base/'viper_render_data.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str),encoding='utf-8')
u.log('VIPER_CLOSEOUT_RIGS '+str(len(report['rigs']))+' errors '+str(report['errors']))
