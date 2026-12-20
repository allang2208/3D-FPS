import unreal as u,os,json
from pathlib import Path
root=Path(os.environ['TB_SOURCE'])
dest='/Game/Dungeons/HedgeMaze/WhisperGardenR1'
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.EditorAssetLibrary
def load(file):
 t=u.AssetImportTask()
 t.filename=str(file);t.destination_path=dest;t.automated=True;t.replace_existing=True;t.save=True
 if file.suffix=='.fbx':
  o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.import_as_skeletal=False;o.import_materials=False;o.import_textures=False
  o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
  o.static_mesh_import_data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
  # All pivots and vertices in centimetres.
  o.static_mesh_import_data.convert_scene_unit=False
  o.static_mesh_import_data.import_uniform_scale=1.0
  o.static_mesh_import_data.combine_meshes=True
  o.static_mesh_import_data.auto_generate_collision=False
  o.static_mesh_import_data.generate_lightmap_u_vs=False
  t.options=o
 tools.import_asset_tasks([t])
 a=ed.load_asset(dest+'/'+file.stem)
 if not a: raise RuntimeError(file.name)
 return a
# Keep the saved render and LOD policy on future batch reimports.
import importlib.util as _hc_import
from pathlib import Path as _HCPath
_hc_spec = _hc_import.spec_from_file_location('court_asset_policy',_HCPath(__file__).resolve().parents[1]/'Closeout20261220/policy.py')
_hc_policy = _hc_import.module_from_spec(_hc_spec)
_hc_spec.loader.exec_module(_hc_policy)
def save(a):
 if isinstance(a,u.StaticMesh):_hc_policy.apply(a)
 if isinstance(a,u.Material):_hc_policy.set_material_flags(a)
 if not ed.save_loaded_asset(a,False):raise RuntimeError(a.get_name())
load(root/'SW_WG_StoneTurn.wav')
me=u.MaterialEditingLibrary
def make_material(family):
 name='M_WG_'+family
 mat=ed.load_asset(dest+'/'+name) if ed.does_asset_exist(dest+'/'+name) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
 me.delete_all_material_expressions(mat)
 mat.set_editor_property('used_with_instanced_static_meshes',True)
 for j,k in enumerate(['D','N','ORM']):
  a=load(root/('T_WG_'+family+'_'+k+'.png'))
  a.set_editor_property('srgb',j==0)
  a.set_editor_property('compression_settings',[u.TextureCompressionSettings.TC_DEFAULT,u.TextureCompressionSettings.TC_NORMALMAP,u.TextureCompressionSettings.TC_MASKS][j])
  save(a)
  n=me.create_material_expression(mat,u.MaterialExpressionTextureSample,-550,j*300)
  n.set_editor_property('texture',a)
  n.set_editor_property('sampler_type',[u.MaterialSamplerType.SAMPLERTYPE_COLOR,u.MaterialSamplerType.SAMPLERTYPE_NORMAL,u.MaterialSamplerType.SAMPLERTYPE_MASKS][j])
  for ch,prop in [[('RGB','BASE_COLOR')],[('RGB','NORMAL')],[('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')]][j]:
   me.connect_material_property(n,ch,getattr(u.MaterialProperty,'MP_'+prop))
 me.recompile_material(mat);save(mat)
 return mat
oracle=make_material('Oracle')
bed=make_material('Bed')
for file in sorted(root.glob('SM_WG_*.fbx')):
 a=load(file)
 a.set_material(0,oracle if file.stem=='SM_WG_Oracle' else bed)
 if file.stem=='SM_WG_Oracle':
  settings=a.get_editor_property('nanite_settings')
  settings.set_editor_property('enabled',True)
  a.set_editor_property('nanite_settings',settings)
 save(a)
 u.log('WG mesh '+a.get_name()+' '+str(a.get_bounding_box()))
Path(os.environ['TB_HOST'],'saved.json').write_text(json.dumps(list(ed.list_assets(dest)),indent=2))
