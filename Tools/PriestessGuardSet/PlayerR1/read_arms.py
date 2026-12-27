"""Read player assets for wrist and base visibility measurements. No package writes."""
from pathlib import Path
from array import array
import sys,os,gc,math
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
root=Path(os.environ['PG_REVIEW'])
work=PROJECT/'Work'/KEY/'PlayerR1_Review'
work.mkdir(exist_ok=True,parents=True)
mo=read(DATA/'modular_outfits.json')
items=mo['items']
def vector(v):return [v.x,v.y,v.z]
def pack(tf):
    return vector(tf.translation)+[tf.rotation.x,tf.rotation.y,tf.rotation.z,tf.rotation.w]+vector(tf.scale3d)
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
B=u.GeometryScript_BoneWeights
Q=u.GeometryScript_MeshQueries
L=u.GeometryScript_List
G=u.GeometryScript_AssetUtils
p1='/Game/Weapons/'
motions={'AKM':[p1+'AKM_MW19_R1/AKM/Animations/A_AKM_MW19_'+k for k in ['idle','aim_idle','reload_empty']],
         'M4':[p1+'M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_'+k for k in ['idle','inspect','reload_empty']],
         'Super90':[p1+'Super90_MW22_20261222/Animations/A_Super90_MW22_'+k for k in ['idle','reload_empty']],
         'ASH12':[p1+'ASH12/Oden_R1/OT/A_ASH12_OT_'+k for k in ['idle','reload_empty']],
         'RuneSword':[p1+'AzureRunesword20260913/A_RuneSword_'+k for k in ['Idle','Guard','Slash1']]}
def info(rig,part):
    ref=items[PREFIX+part]['rig_meshes'][rig]
    obj=u.load_asset(ref)
    if not obj:raise RuntimeError(ref)
    sub=work/(rig+'_'+part)
    mesh,status=G.copy_mesh_from_skeletal_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(ref)
    _,bones=B.get_all_bones_info(mesh)
    _,v,_=Q.get_all_vertex_positions(mesh,False)
    xyz=L.convert_vector_list_to_array(v)
    _,f,_=Q.get_all_triangle_indices(mesh,False)
    tri=L.convert_triangle_list_to_array(f)
    array('f',(val for pt in xyz for val in (pt.x,pt.y,pt.z))).tofile(sub.with_suffix('.v').open('wb'))
    array('i',(val for q in tri for val in (q.x,q.y,q.z))).tofile(sub.with_suffix('.t').open('wb'))
    if rig in motions:
        data=array('f')
        for i in range(len(xyz)):
            _,w,ok=B.get_vertex_bone_weights(mesh,i)
            if ok:
                for b in w:
                    if b.weight>.00001:data.extend((i,b.bone_index,b.weight))
        data.tofile(sub.with_suffix('.w').open('wb'))
    rec=dict(ref=ref,slots=[m.material_interface.get_path_name() if m.material_interface else None for m in obj.materials],
        skeleton=obj.skeleton.get_path_name(),lods=S.get_lod_count(obj),vertices=len(xyz),triangles=len(tri),
        bones=[dict(name=str(b.name),parent=b.parent_index,tf=pack(b.world_transform)) for b in bones])
    write(sub.with_suffix('.json'),rec)
    return {k:v for k,v in rec.items() if k!='bones'}
def poses(rig):
    src=next(ref for ref,p in mo['profiles'].items() if p['rig_profile']==rig)
    if rig=='Super90':src=next(ref for ref in mo['profiles'] if '/Super90_MW22_' in ref)
    if rig=='ASH12':src=next(ref for ref in mo['profiles'] if 'SK_ASH12_Surface.' in ref)
    opts=u.AnimPoseEvaluationOptions()
    opts.optional_skeletal_mesh=u.load_asset(src)
    opts.evaluation_type=u.AnimDataEvalType.COMPRESSED
    names=sorted(set(b['name'] for part in ['cuirass','gauntlets'] for b in read(work/(rig+'_'+part+'.json'))['bones'] if b['name'].endswith(('_l','_r')) or b['name'] in ('root','pelvis','spine_01','spine_02','spine_03','spine_04','spine_05')))
    actual=mo['profiles'][src]['rig_profile']
    names=[b['name'] for b in read(work/(actual+'_gauntlets.json'))['bones']]
    output={}
    for ref in motions[rig]:
        if not u.EditorAssetLibrary.does_asset_exist(ref):continue
        clip=u.load_asset(ref)
        frames=[]
        for i in range(15):
            t=clip.get_play_length()*i/14.
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,t,opts)
            if not frames:
                allowed={str(n) for n in u.AnimPoseExtensions.get_bone_names(pose)}
                selected=[n for n in names if n in allowed]
            frames.append([t,[pack(u.AnimPoseExtensions.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)) for n in selected]])
        output[ref]=dict(names=selected,frames=frames,source=src,profile=actual)
    write(work/(rig+'_anim.json'),output)
    return {ref:len(q['frames']) for ref,q in output.items()}
def audit():
    profiles={}
    for label,m in [('Jason',mo),('Kaitlin',mo['body_variants']['kaitlin'])]:
        rows={}
        for src,pp in m['profiles'].items():
            rig=pp['rig_profile']
            if rig in ('Jason','Kaitlin'):continue
            sp=m['items'][PIECES[1]]
            gp=m['items'][PIECES[3]]
            hidden=set(pp.get('base_hide_materials',[])+sp['covers']+gp['covers'])
            skin=pp.get('native_bare_skin') or pp['base']
            if skin not in rows:
                obj=u.load_asset(skin)
                slots=[str(m.material_slot_name) for m in obj.materials] if obj else []
                rows[skin]=dict(rig=rig,profile_count=0,slots=slots,visible=[s for i,s in enumerate(slots) if i not in hidden],same_mesh=all(v['rig_meshes'].get(rig)==items[k]['rig_meshes'].get(rig) for k,v in ((PIECES[1],sp),(PIECES[3],gp))))
            rows[skin]['profile_count']+=1
        profiles[label]=rows
    write(root/'profile_sections.json',profiles)
    report=read(root/'arms_assets.json') if (root/'arms_assets.json').exists() else {}
    for rig in sorted(set(items[PIECES[1]]['rig_meshes'])-{'Jason'},key=lambda k:(k in motions,k)):
        if rig in report and (rig not in motions or (rig=='Super90' and 'M4' not in report)):continue
        summary={k:info(rig,k) for k in ['cuirass','gauntlets']}
        if rig in motions:
            summary['samples']=poses(rig)
            summary['sampled_arm_profile']='M4' if rig=='Super90' else rig
        report[rig]=summary
        write(root/'arms_assets.json',report)
        u.log('PG_VIEW '+rig+' '+str(summary.get('samples',{})))
        gc.collect()
        u.SystemLibrary.collect_garbage()
audit()
