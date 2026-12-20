"""Append only skeletal LODs on isolated copies. Stop publication on any changed LOD0 contract."""
import unreal as u
from pathlib import Path
import os,json,gc,traceback,hashlib
B=Path(os.environ['TACTICAL_AUDIT'])
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if project!=(B/'LodHost').resolve():raise RuntimeError('Isolation required')
T=json.loads((B/'lod_targets.json').read_text())
tags=json.loads((B/'saved_tags.json').read_text())
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
E=u.EditorAssetLibrary
path='/Game/Weapons/TacticalDevices20260913/LOD20261220'
label='DA_FactoryWeapon_LOD'
def getpol():
    if E.does_asset_exist(path+'/'+label):return u.load_asset(path+'/'+label)
    f=u.DataAssetFactory();f.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
    asset=u.AssetToolsHelpers.get_asset_tools().create_asset(label,path,u.SkeletalMeshLODSettings,f)
    groups=[]
    for i,(ratio,screen) in enumerate(((1.,1.),(.43,.195),(.175,.087),(.066,.038))):
        q=u.SkeletalMeshLODGroupSettings()
        red=q.get_editor_property('reduction_settings')
        for k,v in dict(base_lod=0,num_of_triangles_percentage=ratio,num_of_vert_percentage=1.,max_bones_per_vertex=8,
                lock_edges=True,enforce_bone_boundaries=True,merge_coincident_vert_bones=False,welding_threshold=0.,
                recalc_normals=False,remap_morph_targets=True).items():red.set_editor_property(k,v)
        q.set_editor_property('reduction_settings',red);q.set_editor_property('screen_size',u.PerPlatformFloat(default=screen));groups.append(q)
    asset.set_editor_property('lod_groups',groups)
    if not E.save_loaded_asset(asset,False):raise RuntimeError('Cannot save policy')
    return asset
def loc(obj):return obj.get_path_name() if obj else None
def identity(sk):
    return dict(skel=loc(sk.skeleton),morphs=sorted(q.get_name() for q in sk.get_editor_property('morph_targets')),materials=[[str(m.material_slot_name),loc(m.material_interface)] for m in sk.materials],physics=loc(sk.get_editor_property('physics_asset')),nanite=sk.get_editor_property('nanite_settings').get_editor_property('enabled'))
def geo(sk,i):
    m,code=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
    if code!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('LOD reading failed')
    return [m.get_triangle_count(),m.get_vertex_count()]
def process(r):
    key=Path(r).stem
    dest=B/'Release'/(key+'.json')
    sk=u.load_asset('/Game/'+r[:-7])
    if not sk:raise RuntimeError(r)
    u.log('LOD_START '+key)
    if dest.is_file() and sub.get_lod_count(sk)==4:return
    old=identity(sk)
    if not old['skel'] or not all(m[1] for m in old['materials']) or len(old['morphs'])!=int(tags[r]['MorphTargets']):raise RuntimeError('Missing dependencies '+r)
    count=sub.get_lod_count(sk)
    if count!=1:raise RuntimeError('Unexpected LOD count '+str(count))
    base=geo(sk,0)
    if base[0]!=int(tags[r]['Triangles']):raise RuntimeError('LOD0 on-disk mismatch '+str(base))
    sk.set_editor_property('lod_settings',policy)
    if not sub.regenerate_lod(sk,4,True,False):raise RuntimeError('Reduction failed')
    levels=[geo(sk,i) for i in range(sub.get_lod_count(sk))]
    if old!=identity(sk) or levels[0]!=base or len(levels)!=4 or not all(0<levels[i][0]<levels[i-1][0] for i in range(1,len(levels))):raise RuntimeError('Preserve identity and near LOD '+str(levels))
    E.set_metadata_tag(sk,'TacticalLOD','R1_20261220')
    if not E.save_loaded_asset(sk,False):raise RuntimeError('Save failed')
    receipt=dict(source=r,before=base,levels=levels,**old)
    dest.write_text(json.dumps(receipt,indent=2))
    u.log('LOD_SAVED '+key+' '+str(levels))
policy=getpol()
for r in T:
    try:process(r)
    except Exception as e:u.log_error('LOD_SKIP '+r+' '+traceback.format_exc()[-670:])
    gc.collect()
u.log('LOD_FINISHED')
