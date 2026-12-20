"""Only the Shadow Widow mesh and its own reduction policy are candidates for publication."""
import unreal as u,os,shutil
from pathlib import Path
folder='/Game/Monsters/MineZombies/ShadowWidow/Meshes'
policy_name='LOD_SW_Lord'
def apply(h,sk,sm,mode):
 if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(h/'Host').resolve():raise RuntimeError('Only the private host')
 e=u.EditorAssetLibrary;a=u.AssetToolsHelpers.get_asset_tools()
 mesh=u.load_asset(folder+'/SK_ShadowWidow')
 if not mesh or sk.get_lod_count(mesh)!=1:raise RuntimeError('Expected original V11 LOD0')
 factory=u.DataAssetFactory();factory.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
 policy=a.create_asset(policy_name,folder,u.SkeletalMeshLODSettings,factory)
 groups=[]
 for ratio,screen in [(1.,1.),(.50,.32),(.215,.155),(.083,.072)]:
  g=u.SkeletalMeshLODGroupSettings();red=g.get_editor_property('reduction_settings')
  for k,v in dict(base_lod=0,num_of_triangles_percentage=ratio,num_of_vert_percentage=ratio,max_bones_per_vertex=8,enforce_bone_boundaries=True,merge_coincident_vert_bones=False,welding_threshold=0.,recalc_normals=False,lock_edges=True).items():red.set_editor_property(k,v)
  g.set_editor_property('reduction_settings',red);g.set_editor_property('screen_size',u.PerPlatformFloat(default=screen));groups.append(g)
 policy.set_editor_property('lod_groups',groups)
 if not e.save_loaded_asset(policy,False):raise RuntimeError('policy')
 mesh.set_editor_property('lod_settings',policy)
 if sk.get_lod_count(mesh)<4 and not sk.regenerate_lod(mesh,4,False,False):raise RuntimeError('LOD allocation')
 models=list(mesh.get_editor_property('source_models'))
 for i,model in enumerate(models):
  if i:model.set_editor_property('reduction_settings',groups[i].get_editor_property('reduction_settings'))
 mesh.set_editor_property('source_models',models)
 if not sk.regenerate_lod(mesh,4,True,False):raise RuntimeError('reduction')
 if not e.save_loaded_asset(mesh,False):raise RuntimeError('mesh save')
 u.log_warning('WIDOW_SAVED_LODS '+str([sk.get_num_verts(mesh,i) for i in range(sk.get_lod_count(mesh))]))
