"""T2-only flower master and dedicated four-level meshes in an isolated FBX host."""
from pathlib import Path
import os,json,unreal as u
stage=Path(os.environ['BC_STAGE'])
src=Path(os.environ['BC_SOURCE'])
t=Path(os.environ['BC_RECIPE'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():
 raise RuntimeError('Use the isolated floral host')
tools=u.AssetToolsHelpers.get_asset_tools()
lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
dest='/Game/Dungeons/HedgeMaze/BriarDamaskR2'
lib.make_directory(dest)
def must(path):
 a=lib.load_asset(path)
 if not a:raise RuntimeError(path)
 return a
def save(a):
 if not lib.save_loaded_asset(a,False):raise RuntimeError(a.get_name())
def load(path):
 task=u.AssetImportTask()
 task.filename=str(path);task.destination_path=dest;task.automated=True;task.replace_existing=True;task.save=False
 if path.suffix=='.fbx':
  o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.import_as_skeletal=False;o.import_materials=False;o.import_textures=False
  o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
  d=o.static_mesh_import_data;d.combine_meshes=True;d.convert_scene_unit=False;d.import_uniform_scale=1.
  d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
  d.auto_generate_collision=False;d.generate_lightmap_u_vs=False
  task.options=o
 tools.import_asset_tasks([task])
 return must(dest+'/'+path.stem)
mask=load(src/'T_BC2_Velvet.png')
mask.set_editor_property('srgb',False)
mask.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
mask.set_editor_property('never_stream',False)
mask.set_editor_property('virtual_texture_streaming',False)
save(mask)
name='M_BC2_Damask'
path=dest+'/'+name
m=must(path) if lib.does_asset_exist(path) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
ed.delete_all_material_expressions(m)
m.set_editor_property('used_with_instanced_static_meshes',True)
m.set_editor_property('two_sided',True)
def node(cls,y,**kw):
 v=ed.create_material_expression(m,cls,-1020,y)
 for key,value in kw.items():v.set_editor_property(key,value)
 return v
def texture(k,y,mode):
 return node(u.MaterialExpressionTextureObject,y,texture=must('/Game/Dungeons/HedgeMaze/WhisperGardenR3/T_WG3_Flora_'+k),sampler_type=mode)
sm=u.MaterialSamplerType
ins=dict(UV=node(u.MaterialExpressionTextureCoordinate,-580),Tag=node(u.MaterialExpressionTextureCoordinate,-445,coordinate_index=1),
 Albedo=texture('D',-305,sm.SAMPLERTYPE_COLOR),Props=texture('ORM',-150,sm.SAMPLERTYPE_MASKS),
 Relief=texture('N',35,sm.SAMPLERTYPE_NORMAL),Velvet=node(u.MaterialExpressionTextureObject,210,texture=mask,sampler_type=sm.SAMPLERTYPE_MASKS),
 Wet=node(u.MaterialExpressionCollectionParameter,425,collection=must('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness'))
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
c=ed.create_material_expression(m,u.MaterialExpressionCustom,-415,-90)
c.set_editor_property('output_type',typ.CMOT_FLOAT3)
pins={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutAO':mp.MP_AMBIENT_OCCLUSION,'OutSpec':mp.MP_SPECULAR,'OutRough':mp.MP_ROUGHNESS}
extras=[]
for pin in list(pins)[1:]:
 q=u.CustomOutput();q.set_editor_property('output_name',pin);q.set_editor_property('output_type',typ.CMOT_FLOAT3 if pin=='OutNormal' else typ.CMOT_FLOAT1);extras.append(q)
c.set_editor_property('additional_outputs',extras)
arr=[]
for key in ins:
 q=u.CustomInput();q.set_editor_property('input_name',key);arr.append(q)
c.set_editor_property('inputs',arr)
for key,value in ins.items():
 if not ed.connect_material_expressions(value,'',c,key):raise RuntimeError(key)
c.set_editor_property('code',(t/'damask.ush').read_text(encoding='utf-8-sig'))
for pin,prop in pins.items():
 if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
ed.recompile_material(m);save(m)
meshsub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
result={}
for file in sorted(src.glob('SM_BC2_*.fbx')):
 a=load(file);a.set_material(0,m)
 lods=u.StaticMeshReductionOptions();lods.auto_compute_lod_screen_size=False
 levels=[]
 b=a.get_bounding_box();radius=sum((getattr(b.max,ax)-getattr(b.min,ax))**2 for ax in "xyz")**.5*.5
 distances=(730.,1390.,2310.) if 'Crown' in file.stem else (540.,1050.,1900.)
 for j,rate in enumerate([1.,.55,.238,.095]):
  opt=u.StaticMeshReductionSettings();opt.percent_triangles=rate
  opt.screen_size=1. if j==0 else min(.85,radius/(distances[j-1]*.767))
  levels.append(opt)
 lods.reduction_settings=levels
 meshsub.set_lods(a,lods)
 save(a);result[file.stem]=a.get_path_name()
(stage/'saved.json').write_text(json.dumps(result,indent=2))
