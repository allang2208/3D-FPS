"""Build new R3 skeletal mesh from the live ASH-12 rig + R3 art and fit data."""
import unreal as u
import json,hashlib
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
run=root/'Work/ASH12RoseLine_UE_20261215'
dst='/Game/Weapons/ASH12/RoseLine_R3'
src='/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface'
name='SK_ASH12_RoseLine_Manny'
sk_path=dst+'/'+name
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def save(asset):
    asset.modify()
    if not E.save_loaded_asset(asset,False):raise RuntimeError('Unable to save '+asset.get_path_name())
def lods():
    n='DA_ASH12_RoseLine_LODSettings'
    if E.does_asset_exist(dst+'/'+n):data=u.load_asset(dst+'/'+n)
    else:
        factory=u.DataAssetFactory()
        factory.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
        data=A.create_asset(n,dst,u.SkeletalMeshLODSettings,factory)
    levels=[]
    for screen,ratio in ((1.,1.),(.18,.30),(.08,.108),(.03,.036)):
        group=u.SkeletalMeshLODGroupSettings()
        group.set_editor_property('screen_size',u.PerPlatformFloat(default=screen))
        if len(levels)==1:
            # Keep the thin nose and stock lettering on the first reduced mesh.
            group.set_editor_property('sections_to_prioritize',[13,14,15])
            group.set_editor_property('weight_of_prioritization',4.0)
        reduce=group.get_editor_property('reduction_settings')
        for k,v in {'base_lod':0,'num_of_triangles_percentage':ratio,'num_of_vert_percentage':1.,'max_bones_per_vertex':8,'enforce_bone_boundaries':True,'merge_coincident_vert_bones':False,'recalc_normals':False,'welding_threshold':0.,'remap_morph_targets':True}.items():
            reduce.set_editor_property(k,v)
        group.set_editor_property('reduction_settings',reduce)
        levels.append(group)
    data.set_editor_property('lod_groups',levels)
    save(data)
    return data
policy=lods()
sk=u.load_asset(sk_path) if E.does_asset_exist(sk_path) else E.duplicate_asset(src,sk_path)
if not sk:raise RuntimeError('No live ASH-12 host')
if not u.ASH12EclipseAssetTools.populate_eclipse_mesh(sk):raise RuntimeError('R3 mesh build could not be completed')
sk.set_editor_property('lod_settings',policy)
if not S.regenerate_lod(sk,4,True,False):raise RuntimeError('RoseLine LOD generation failed')
for i in range(S.get_lod_count(sk)):
    cfg=S.get_lod_build_settings(sk,i)
    for k,v in [('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True),('recompute_normals',False),('recompute_tangents',True)]:
        cfg.set_editor_property(k,v)
    S.set_lod_build_settings(sk,i,cfg)
sha=hashlib.sha256((run/'RoseLineR3.bin').read_bytes()).hexdigest()
E.set_metadata_tag(sk,'RoseLineR3',sha)
E.set_metadata_tag(sk,'RoseLineArmSource',src)
save(sk)
receipt={'path':sk.get_path_name(),'skeleton':sk.skeleton.get_path_name(),'lod_settings':policy.get_path_name(),
         'lods':S.get_lod_count(sk),'binary':sha,'materials':[str(s.material_slot_name) for s in sk.materials]}
(run/'mesh.json').write_text(json.dumps(receipt,indent=2))
u.log('ROSELINE_MESH_SAVED '+json.dumps(receipt))
