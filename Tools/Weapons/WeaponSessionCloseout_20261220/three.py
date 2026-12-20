"""Isolated four-LOD build. Fail closed on changes to the reference pose or near geometry."""
import unreal as u,hashlib,json,os,gc,traceback
from pathlib import Path
W=Path(os.environ['PISTOL_JOB'])
step=os.environ['PISTOL_STEP']
stage=Path('F:/FPSGAMEData/ArtProduction/WeaponSessionCloseout_20261220/RigStage')
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('Isolation required')
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def loc(x):return x.get_path_name() if x else None
def dump(p,data):p.write_text(json.dumps(data,indent=1),'utf8')
def info(sk):
    bones=u.SkeletonModifier()
    if not bones.set_skeletal_mesh(sk):raise RuntimeError('No skeleton')
    pose=[]
    for n in bones.get_all_bone_names():
        a=bones.get_bone_transform(n,False)
        v=a.translation;r=a.rotation;s=a.scale3d
        pose.append([str(n),str(bones.get_parent_name(n)),v.x,v.y,v.z,r.x,r.y,r.z,r.w,s.x,s.y,s.z])
    policy=sk.get_editor_property('lod_settings')
    groups=policy.get_editor_property('lod_groups') if policy else []
    levels=[]
    for i in range(sub.get_lod_count(sk)):
        dm,stat=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
        if stat!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('LOD read failed')
        _,ids,_=u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)
        ids=sorted(set(u.GeometryScript_List.convert_index_list_to_array(ids)))
        levels.append(dict(tri=dm.get_triangle_count(),vertices=sub.get_num_verts(sk,i),slots=ids))
        del dm
    meta=dict(skel=loc(sk.skeleton),morphs=sorted(q.get_name()for q in sk.get_editor_property('morph_targets')),
        materials=[[str(m.material_slot_name),loc(m.material_interface)] for m in sk.materials],physics=loc(sk.get_editor_property('physics_asset')),
        nanite=sk.get_editor_property('nanite_settings').get_editor_property('enabled'),bones=len(pose),
        pose_sha=hashlib.sha256(json.dumps(pose).encode()).hexdigest())
    return dict(meta=meta,levels=levels,policy=loc(policy),screen=[g.get_editor_property('screen_size').get_editor_property('default') for g in groups])
pol=u.load_asset('/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD')
if not pol:raise RuntimeError('Missing existing weapon LOD policy')
three='/Game/Weapons/RSH12/Native71520261003/DA_RSH12_WeaponLOD3'
if step=='three_build' and not u.EditorAssetLibrary.does_asset_exist(three):
    factory=u.DataAssetFactory()
    factory.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
    reduced=u.AssetToolsHelpers.get_asset_tools().create_asset(three.split('/')[-1],three.rsplit('/',1)[0],u.SkeletalMeshLODSettings,factory)
    reduced.set_editor_property('lod_groups',list(pol.get_editor_property('lod_groups'))[:3])
    if not u.EditorAssetLibrary.save_loaded_asset(reduced,False):raise RuntimeError('3 level policy')
pol=u.load_asset(three)
if not pol:raise RuntimeError('3 level policy missing')
report={'results':{},'errors':{}}
for key,j in json.loads((W/'rig_jobs.json').read_text('utf8')).items():
    if '/RSH12/' not in key:continue
    try:
        mesh=u.load_asset(key)
        if step=='three_build':
            pre=json.loads((W/'rig_build.json').read_text())['results'][key]['before']
            if pre['levels'][0]['tri']!=j['tri'] or len(pre['levels'])!=1:raise ValueError('Unexpected source')
            mesh.set_editor_property('lod_settings',pol)
            if not sub.regenerate_lod(mesh,3,True,False):raise ValueError('LOD generation failed')
            post=info(mesh)
            if len(post['levels'])!=3 or pre['meta']!=post['meta'] or pre['levels'][0]!=post['levels'][0]:raise ValueError('LOD0 or rig identity change')
            if not u.EditorAssetLibrary.save_loaded_asset(mesh,False):raise RuntimeError('Save failed')
            row=dict(before=pre,after=post)
        else:
            row=info(mesh)
            if json.loads((W/'three_build.json').read_text())['results'][key]['after']!=row:raise ValueError('Cold read mismatch')
        report['results'][key]=row
        u.log('SESSION_AUDIT '+step+' '+key)
    except Exception:
        report['errors'][key]=traceback.format_exc()
        u.log_warning('RIG_SKIP '+report['errors'][key][-296:])
    dump(W/(step+'.json'),report)
    gc.collect()
u.log('SESSION_AUDIT rigs '+str(len(report['results'])))
