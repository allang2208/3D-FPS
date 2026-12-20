import os,json,unreal as u
from pathlib import Path
stage=Path(os.environ['BC_STAGE'])
root=Path(os.environ['BC_SOURCE'])
recipe=Path(os.environ['BC_RECIPE'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('private stage only')
dest='/Game/Dungeons/HedgeMaze/BrokenWingCourtR1'
lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
mode=u.MaterialSamplerType
if not lib.does_directory_exist(dest):lib.make_directory(dest)
def must(path):
 a=lib.load_asset(path)
 if not a:raise RuntimeError(path)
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
 if not lib.save_loaded_asset(a,False):raise RuntimeError(a.get_name())
def load(file):
 t=u.AssetImportTask()
 t.filename=str(file);t.destination_path=dest;t.automated=True;t.replace_existing=True;t.save=False
 if file.suffix=='.fbx':
  o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.import_as_skeletal=False;o.import_materials=False;o.import_textures=False
  o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
  d=o.static_mesh_import_data;d.combine_meshes=False;d.convert_scene_unit=False;d.import_uniform_scale=1.
  d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
  d.auto_generate_collision=False;d.one_convex_hull_per_ucx=True;d.generate_lightmap_u_vs=False
  t.options=o
 tools.import_asset_tasks([t])
 return must(dest+'/'+file.stem)
def material(key):
 name='M_BW_'+key
 m=must(dest+'/'+name) if lib.does_asset_exist(dest+'/'+name) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
 ed.delete_all_material_expressions(m)
 for p in ['used_with_instanced_static_meshes','used_with_nanite']:m.set_editor_property(p,True)
 def node(cls,y,**kw):
  n=ed.create_material_expression(m,cls,-980,y)
  for k,v in kw.items():n.set_editor_property(k,v)
  return n
 if key=='Bronze':
  for i,s in enumerate(('D','N','ORM')):
   tx=load(root/('T_BW_'+s+'.png'))
   tx.set_editor_property('srgb',i==0)
   tx.set_editor_property('compression_settings',[u.TextureCompressionSettings.TC_DEFAULT,u.TextureCompressionSettings.TC_NORMALMAP,u.TextureCompressionSettings.TC_MASKS][i]);save(tx)
   n=node(u.MaterialExpressionTextureSample,i*320,texture=tx,sampler_type=[mode.SAMPLERTYPE_COLOR,mode.SAMPLERTYPE_NORMAL,mode.SAMPLERTYPE_MASKS][i])
   for pin,prop in [[('RGB','BASE_COLOR')],[('RGB','NORMAL')],[('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')]][i]:
    ed.connect_material_property(n,pin,getattr(mp,'MP_'+prop))
 else:
  inputs={'UV':node(u.MaterialExpressionTextureCoordinate,-300)}
  outputs=dict(OutRough=mp.MP_ROUGHNESS,OutMetal=mp.MP_METALLIC,OutAO=mp.MP_AMBIENT_OCCLUSION)
  if key=='Amber':outputs.update(Glow=mp.MP_EMISSIVE_COLOR)
  else:
   prefix='/Game/Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim'
   inputs.update(Tag=node(u.MaterialExpressionTextureCoordinate,-145,coordinate_index=1),
     Trim=node(u.MaterialExpressionTextureObject,100,texture=must(prefix),sampler_type=mode.SAMPLERTYPE_COLOR),
     TrimN=node(u.MaterialExpressionTextureObject,340,texture=must(prefix+'_N'),sampler_type=mode.SAMPLERTYPE_NORMAL))
   outputs.update(OutNormal=mp.MP_NORMAL)
  c=ed.create_material_expression(m,u.MaterialExpressionCustom,-430,10)
  c.set_editor_property('output_type',typ.CMOT_FLOAT3)
  arr=[]
  for nm in outputs:
   o=u.CustomOutput();o.set_editor_property('output_name',nm)
   o.set_editor_property('output_type',typ.CMOT_FLOAT3 if nm in ('Glow','OutNormal') else typ.CMOT_FLOAT1);arr.append(o)
  c.set_editor_property('additional_outputs',arr)
  arr=[]
  for k in inputs:
   q=u.CustomInput();q.set_editor_property('input_name',k);arr.append(q)
  c.set_editor_property('inputs',arr)
  for k,n in inputs.items():
   if not ed.connect_material_expressions(n,'',c,k):raise RuntimeError(k)
  c.set_editor_property('code',(recipe/(key.lower()+'.ush')).read_text(encoding='utf-8-sig'))
  for k,prop in dict({'return':mp.MP_BASE_COLOR},**outputs).items():
   if not ed.connect_material_property(c,k,prop):raise RuntimeError(k)
 ed.recompile_material(m);save(m)
 return m
mats={'M_BW_'+k:material(k) for k in ['Bronze','Amber','Break']}
stone=must('/Game/Dungeons/HedgeMaze/BriarFontR3/M_BC3_Font')
saved={}
for k in ('Whole','Body','Wing','Plinth','Scree'):
 m=load(root/('SM_BW_'+k+'.fbx'))
 names=[str(x.get_editor_property('imported_material_slot_name')) for x in m.get_editor_property('static_materials')]
 u.log('RAVEN '+k+' '+str(names))
 for i,name in enumerate(names):
  m.set_material(i,stone if k in ('Plinth','Scree') else mats[name])
 ns=m.get_editor_property('nanite_settings')
 ns.set_editor_property('enabled',True);m.set_editor_property('nanite_settings',ns)
 save(m)
 saved[k]=dict(path=m.get_path_name(),slots=names,materials=[m.get_material(i).get_path_name() for i in range(len(names))],bounds=str(m.get_bounding_box()))
 u.log('RAVEN '+str(saved[k]))
(stage/'saved.json').write_text(json.dumps(saved,indent=2))
