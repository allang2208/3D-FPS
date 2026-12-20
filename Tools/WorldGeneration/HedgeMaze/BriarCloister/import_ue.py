"""UE5.8 isolated authoring with individual UCX and HISM-ready Nanite solids."""
from pathlib import Path
import unreal as u, os,json
root=Path(os.environ['BC_SOURCE'])
stage=Path(os.environ['BC_STAGE'])
recipe=Path(os.environ['BC_RECIPE'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('Use private stage')
dest='/Game/Dungeons/HedgeMaze/BriarCloisterR1'
tools=u.AssetToolsHelpers.get_asset_tools()
lib=u.EditorAssetLibrary
lib.make_directory(dest)
ed=u.MaterialEditingLibrary
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
mode=u.MaterialSamplerType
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
  d=o.static_mesh_import_data
  d.combine_meshes=False;d.convert_scene_unit=False;d.import_uniform_scale=1.
  d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
  # Resolve the polar UV seams on the deeply fluted D shaft in engine.
  if file.stem=='SM_BC1_PierD':
   d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
   d.normal_generation_method=u.FBXNormalGenerationMethod.BUILT_IN
   d.remove_degenerates=True
  d.auto_generate_collision=False;d.one_convex_hull_per_ucx=True;d.generate_lightmap_u_vs=False
  d.vertex_color_import_option=u.VertexColorImportOption.REPLACE
  t.options=o
 tools.import_asset_tasks([t])
 return must(dest+'/'+file.stem)
ct=u.TextureCompressionSettings
for n,k in [('D',ct.TC_DEFAULT),('N',ct.TC_NORMALMAP),('ARM',ct.TC_MASKS)]:
 a=load(root/('T_BC1_Limestone_'+n+'.png'))
 a.set_editor_property('srgb',n=='D');a.set_editor_property('compression_settings',k)
 a.set_editor_property('never_stream',False);a.set_editor_property('virtual_texture_streaming',False)
 a.set_editor_property('max_texture_size',4096 if n!='ARM' else 2048)
 save(a)
def finish(m):
 m.set_editor_property('used_with_instanced_static_meshes',True)
 m.set_editor_property('used_with_nanite',True)
 ed.recompile_material(m);save(m)
def stone():
 name='M_BC1_Cloister'
 m=must(dest+'/'+name) if lib.does_asset_exist(dest+'/'+name) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
 ed.delete_all_material_expressions(m)
 def node(cls,x,y,**kw):
  a=ed.create_material_expression(m,cls,x,y)
  for k,v in kw.items():a.set_editor_property(k,v)
  return a
 def tex(path,j,kind):
  return node(u.MaterialExpressionTextureObject,-1100,j,texture=must(path),sampler_type=kind)
 uv=node(u.MaterialExpressionTextureCoordinate,-1150,-450)
 tag=node(u.MaterialExpressionTextureCoordinate,-1150,-280,coordinate_index=1)
 stem=dest+'/T_BC1_Limestone_'
 micro='/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_'
 ins=dict(UV=uv,Tag=tag,StoneD=tex(stem+'D',-100,mode.SAMPLERTYPE_COLOR),
           StoneN=tex(stem+'N',80,mode.SAMPLERTYPE_NORMAL),StoneARM=tex(stem+'ARM',260,mode.SAMPLERTYPE_MASKS),
           DetailD=tex(micro+'Albedo',440,mode.SAMPLERTYPE_COLOR),DetailN=tex(micro+'Normal',620,mode.SAMPLERTYPE_NORMAL),
           BlockD=tex('/Game/Dungeons/HedgeMaze/Textures/T_HM_stone_gate_pillar_BC',1300,mode.SAMPLERTYPE_COLOR),
           BlockN=tex('/Game/Dungeons/HedgeMaze/Textures/T_HM_stone_gate_pillar_N',1490,mode.SAMPLERTYPE_NORMAL),
           Pos=node(u.MaterialExpressionWorldPosition,-1100,790),Var=node(u.MaterialExpressionPerInstanceRandom,-1100,1010),
           Wet=node(u.MaterialExpressionCollectionParameter,-1100,1130,collection=must('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness'))
 c=node(u.MaterialExpressionCustom,-490,90,output_type=typ.CMOT_FLOAT3)
 props={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,'OutAO':mp.MP_AMBIENT_OCCLUSION,'OutSpec':mp.MP_SPECULAR}
 extra=[]
 for k in list(props)[1:]:
  q=u.CustomOutput();q.set_editor_property('output_name',k);q.set_editor_property('output_type',typ.CMOT_FLOAT3 if k=='OutNormal' else typ.CMOT_FLOAT1);extra.append(q)
 c.set_editor_property('additional_outputs',extra)
 arr=[]
 for k in ins:
  q=u.CustomInput();q.set_editor_property('input_name',k);arr.append(q)
 c.set_editor_property('inputs',arr)
 for k,v in ins.items():
  if not ed.connect_material_expressions(v,'',c,k):raise RuntimeError(k)
 c.set_editor_property('code',(recipe/'limestone.ush').read_text(encoding='utf8'))
 for pin,prop in props.items():
  if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
 finish(m)
 return m
def red():
 base='/Game/Dungeons/HedgeMaze/WhisperGardenR3/M_WG3_Flora'
 path=dest+'/M_BC1_Damask'
 if not lib.does_asset_exist(path):lib.duplicate_asset(base,path)
 m=must(path)
 c=ed.get_material_property_input_node(m,mp.MP_BASE_COLOR)
 orig=ed.get_material_property_input_node(must(base),mp.MP_BASE_COLOR).get_editor_property('code')
 if c.get_outer()!=m or 'float fold=' not in orig:raise RuntimeError('Flora template has changed')
 m.modify();c.modify()
 c.set_editor_property('code',orig.replace('float fold=', '''if (code==1.)color*=lerp(float3(.235,.007,.024),float3(.54,.027,.050),seed);
float fold=''' ))
 finish(m)
lime=stone()
red()
bark=must('/Game/Dungeons/HedgeMaze/Materials/M_HM_V11_NaturalVineBark')
metal=must('/Game/Dungeons/HedgeMaze/ThornBellCourtR2/M_TB_AgedBronze')
water=must('/Game/Dungeons/HedgeMaze/PlanA32/Materials/MI_HM_A32_ClearwaterFont')
saved={}
for file in sorted(root.glob('SM_BC1_*.fbx')):
 a=load(file)
 wet=file.stem=='SM_BC1_StillWater'
 mat=water if wet else metal if file.stem=='SM_BC1_FontBand' else bark if 'Thorns' in file.stem else lime
 a.set_material(0,mat)
 ns=a.get_editor_property('nanite_settings')
 ns.set_editor_property('enabled',not wet)
 a.set_editor_property('nanite_settings',ns)
 save(a)
 saved[file.stem]=dict(path=a.get_path_name(),material=mat.get_path_name(),bounds=str(a.get_bounding_box()))
(stage/'saved.json').write_text(json.dumps(saved,indent=2))
