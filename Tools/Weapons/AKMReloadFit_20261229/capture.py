from pathlib import Path
import sys, json
project=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=project: raise RuntimeError('FPSGAME host required')
work=project/'Work'/Path(__file__).resolve().parent.name
work.mkdir(exist_ok=True,parents=True)
AU,Q,LU,ED=u.GeometryScript_AssetUtils,u.GeometryScript_MeshQueries,u.GeometryScript_List,u.GeometryScript_MeshEdits
original='/Game/Weapons/ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous'
def read_static(obj,source=True,lod=0):
    kind=u.GeometryScriptLODType.SOURCE_MODEL if source else u.GeometryScriptLODType.RENDER_DATA
    dm,status=AU.copy_mesh_from_static_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=kind,lod_index=lod))
    if status!=u.GeometryScriptOutcomePins.SUCCESS: raise RuntimeError('Mesh read failed '+obj.get_path_name())
    points=LU.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])
    return dm,points
def dump_mesh(obj,name,source=True,lod=0):
    dm,p=read_static(obj,source,lod)
    f=LU.convert_triangle_list_to_array(Q.get_all_triangle_indices(dm,False)[1])
    (work/(name+'.json')).write_text(json.dumps(dict(path=obj.get_path_name(),lods=obj.get_num_lods(),slots=[str(m.material_slot_name) for m in obj.static_materials],p=[[v.x,v.y,v.z] for v in p],f=[[t.x,t.y,t.z] for t in f]),separators=(',',':')))

dump_mesh(u.load_asset(original),'AKM40')
dump_mesh(u.load_asset('/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_AKM'),'grip',False)
def trs(t):
    p,q,s=t.translation,t.rotation,t.scale3d
    return [p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z]
bones=['WPN_root','WPN_SOCKET_Magazine','hand_l','lowerarm_l','upperarm_l','index_01_l','thumb_01_l','pinky_01_l']
P=u.AnimPoseExtensions
for fam,path in [('AKM','AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative'),('A762','A762/Integrated20260920/SK_A762_Manny')]:
    dump_mesh(u.load_asset('/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_'+fam.lower()),fam+'30',False)
    if fam=='A762': dump_mesh(u.load_asset('/Game/Weapons/A762/Accessories05/Meshes/SM_A762_ext_mag'),'A76240',False)
    opt=u.AnimPoseEvaluationOptions()
    opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
    opt.optional_skeletal_mesh=u.load_asset('/Game/Weapons/'+path)
    data={}
    for role in ['idle','reload','reload_empty','reload_drum','reload_empty_drum']:
        seq=u.load_asset(f'/Game/Weapons/AKM_MW19_R1/{fam}/Animations/A_{fam}_MW19_{role}')
        data[role]=[]
        for k in range(1 if role=='idle' else round(seq.get_play_length()*60)+1):
            pose=P.get_anim_pose_at_time(seq,min(k/60.,seq.get_play_length()),opt)
            data[role].append([trs(P.get_bone_pose(pose,b,u.AnimPoseSpaces.WORLD)) for b in bones])
            if role=='idle': data['bind']=[[trs(P.get_ref_bone_pose(pose,b,u.AnimPoseSpaces.WORLD)) for b in bones]]
    (work/(fam+'.json')).write_text(json.dumps(dict(bones=bones,data=data),separators=(',',':')))
    u.log('AK reload capture '+fam)
