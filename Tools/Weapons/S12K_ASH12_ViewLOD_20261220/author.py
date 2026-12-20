"""In-place on isolated, versioned copies. Preserve each existing LOD0 and its material bindings."""
from pathlib import Path
import unreal as u,os,json,gc,hashlib,traceback,array,math
from collections import Counter
W=Path(os.environ['VIEW_JOB']); stage=Path(os.environ['VIEW_STAGE']).resolve()
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage:raise RuntimeError('Use private host')
task=os.environ['VIEW_STEP']
T=Path(__file__).resolve().parent
paths=json.loads((W/'targets.json').read_text('utf8'))
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
st=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
E=u.EditorAssetLibrary
G=u.GeometryScript_AssetUtils
M=u.GeometryScript_Materials
Q=u.GeometryScript_MeshQueries
L=u.GeometryScript_List
def loc(x):return x.get_path_name() if x else None
def log(s):u.log('VIEW_LOD '+str(s))
def dump(p,data):
    p.write_text(json.dumps(data,indent=1,ensure_ascii=False),'utf8')
def persist(obj):
    if not E.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+loc(obj))
def counts(dm):
    ids=L.convert_index_list_to_array(M.get_all_triangle_material_i_ds(dm)[1])
    return {str(k):v for k,v in sorted(Counter(ids).items()) if k>=0}
def numbers(dm):
    # Use the source asset's installed positions, after build settings.
    v=L.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])
    p=array.array('f',(c for t in v for c in (t.x,t.y,t.z)))
    return hashlib.sha256(p.tobytes()).hexdigest()
def pose(sk):
    b=u.SkeletonModifier()
    if not b.set_skeletal_mesh(sk):raise RuntimeError('No reference skeleton')
    record=[]
    for key in b.get_all_bone_names():
        a=b.get_bone_transform(key,False);v=a.translation;r=a.rotation;s=a.scale3d
        record.append([str(key),str(b.get_parent_name(key)),v.x,v.y,v.z,r.x,r.y,r.z,r.w,s.x,s.y,s.z])
    return record
def rig_info(sk):
    policy=sk.get_editor_property('lod_settings')
    groups=policy.get_editor_property('lod_groups')
    rig=pose(sk)
    meta=dict(skeleton=loc(sk.skeleton),bones=len(rig),pose_sha=hashlib.sha256(json.dumps(rig).encode()).hexdigest(),
              morphs=sorted(q.get_name()for q in sk.get_editor_property('morph_targets')),
              slots=[[str(m.material_slot_name),loc(m.material_interface)] for m in sk.materials],
              physics=loc(sk.get_editor_property('physics_asset')),nanite=sk.get_editor_property('nanite_settings').get_editor_property('enabled'))
    levels=[]
    for i in range(sub.get_lod_count(sk)):
        dm,status=G.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(('No LOD',i))
        row=dict(tris=dm.get_triangle_count(),verts=sub.get_num_verts(sk,i),per_material=counts(dm))
        if not i:
            cfg=sub.get_lod_build_settings(sk,0)
            row['precision']={key:cfg.get_editor_property(key) for key in ('use_full_precision_u_vs','use_high_precision_tangent_basis','recompute_normals','recompute_tangents')}
            row['positions']=numbers(dm)
        levels.append(row)
        del dm
    return dict(meta=meta,levels=levels,policy=loc(policy),screens=[g.get_editor_property('screen_size').get_editor_property('default') for g in groups],
            ratios=[g.get_editor_property('reduction_settings').get_editor_property('num_of_triangles_percentage') for g in groups])
def build_rig(key):
    note=stage.parent/'Release'/(key+'.json')
    if note.exists():return
    log('LOAD '+key)
    sk=u.load_asset(paths[key])
    policy=sk.get_editor_property('lod_settings')
    if loc(policy).split('.')[0]!=paths[key+'_LOD']:raise RuntimeError('Unexpected private LOD policy')
    old=rig_info(sk)
    dump(W/(task+'_'+key+'_input.json'),old)
    log((key,'input',[r['tris'] for r in old['levels']],old['screens']))
    groups=list(policy.get_editor_property('lod_groups'))
    if len(groups)!=4 or len(old['levels'])!=4:raise RuntimeError('Expected four source levels')
    ratios=[1.,.30,.108,.036]
    policy.modify()
    for i in (1,2,3):
        if i==1 and key=='RL':
            # Fine front engraving and stock ink must survive the first reduction.
            groups[i].set_editor_property('sections_to_prioritize',[13,14,15])
            groups[i].set_editor_property('weight_of_prioritization',4.0)
        r=groups[i].get_editor_property('reduction_settings')
        r.set_editor_property('num_of_triangles_percentage',ratios[i])
        r.set_editor_property('remap_morph_targets',True)
        r.set_editor_property('enforce_bone_boundaries',True)
        r.set_editor_property('recalc_normals',False)
        groups[i].set_editor_property('reduction_settings',r)
    policy.set_editor_property('lod_groups',groups)
    persist(policy)
    sk.modify()
    sk.set_editor_property('lod_settings',policy)
    if not sub.regenerate_lod(sk,4,True,False):raise RuntimeError('Generate LOD failed '+key)
    result=rig_info(sk)
    dump(W/(task+'_'+key+'_generated.json'),result)
    if old['meta']!=result['meta'] or old['levels'][0]!=result['levels'][0] or old['screens']!=result['screens']:
        raise RuntimeError('Preserve LOD0, reference rig, materials and transition sizes: '+key)
    if len(result['levels'])!=4:raise RuntimeError('Level count')
    for i in (1,2,3):
        a=old['levels'][i];b=result['levels'][i]
        if not 0<b['tris']<a['tris'] or set(a['per_material'])-set(b['per_material']):
            raise RuntimeError('Retain original visible sections on '+key+' level '+str(i))
    persist(sk)
    dump(note,dict(mesh=paths[key],before=old,after=result,stage=stage.name,task=task))
    log(('SAVED',key,[q['tris'] for q in result['levels']]))
if task=='rose':
    build_rig('RL')
elif task=='rigs':
    for key in ('EX','RL'):
        build_rig(key)
        gc.collect();u.SystemLibrary.collect_garbage()
elif task=='optic':
    exec(compile((T/'optic.py').read_text('utf8'),str(T/'optic.py'),'exec'))
else:raise RuntimeError(task)
