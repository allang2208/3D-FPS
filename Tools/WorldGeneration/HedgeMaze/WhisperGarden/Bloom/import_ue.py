import os,sys,unreal as u,json
from pathlib import Path
root=Path(os.environ['WG_SOURCE'])
stage=Path(os.environ['WG_STAGE'])
recipe=Path(os.environ['WG_RECIPE'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('Use the isolated garden asset host')
dest='/Game/Dungeons/HedgeMaze/WhisperGardenR3'
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
lib.make_directory(dest)
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
mode=u.MaterialSamplerType
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def must(path):
 a=lib.load_asset(str(path))
 if a is None:raise RuntimeError(path)
 return a
def save(a):
 if not lib.save_loaded_asset(a,False):raise RuntimeError(a.get_name())
def load(file):
 t=u.AssetImportTask()
 t.filename=str(file);t.destination_path=dest;t.automated=True;t.replace_existing=True;t.save=False
 if file.suffix=='.fbx':
  o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.import_as_skeletal=False;o.import_materials=False;o.import_textures=False
  o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
  d=o.static_mesh_import_data;d.combine_meshes=True;d.convert_scene_unit=False;d.import_uniform_scale=1.
  d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
  d.auto_generate_collision=False;d.generate_lightmap_u_vs=False
  t.options=o
 tools.import_asset_tasks([t])
 return must(dest+'/'+file.stem)
# The approved steles have visual breath only. Keep archived whisper takes out of new imports.
for file in root.glob('T_*.png'):
 a=load(file)
 n=file.stem
 ct=u.TextureCompressionSettings
 a.set_editor_property('compression_settings',ct.TC_NORMALMAP if n.endswith('_N') else ct.TC_DEFAULT if n.endswith('_D') else ct.TC_MASKS)
 a.set_editor_property('srgb',n.endswith('_D'))
 a.set_editor_property('never_stream',False)
 a.set_editor_property('virtual_texture_streaming',False)
 a.set_editor_property('max_texture_size',2048 if n.endswith(('_D','_N')) else 1024)
 save(a)
def mat(k,trans=False):
 name='M_WG3_'+k
 m=must(dest+'/'+name) if lib.does_asset_exist(dest+'/'+name) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
 ed.delete_all_material_expressions(m)
 m.set_editor_property('two_sided',k=='Flora')
 if trans:
  m.set_editor_property('blend_mode',u.BlendMode.BLEND_ADDITIVE)
  m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
 else:
  m.set_editor_property('used_with_instanced_static_meshes',True)
  m.set_editor_property('used_with_nanite',True)
 return m
def node(cls,x,y,**props):
 a=ed.create_material_expression(m,cls,x,y)
 for k,v in props.items():a.set_editor_property(k,v)
 return a
def connect(a,pin,prop):
 if not ed.connect_material_property(a,pin,prop):raise RuntimeError(str(prop))
def tex(name,y,k=mode.SAMPLERTYPE_MASKS):
 return node(u.MaterialExpressionTextureObject,-970,y,texture=must(dest+'/T_WG3_'+name),sampler_type=k)
def inputs():
 return dict(Clock=node(u.MaterialExpressionTime,-960,260),Phase=node(u.MaterialExpressionScalarParameter,-960,409,parameter_name='WGPhase',default_value=0.),UV=node(u.MaterialExpressionTextureCoordinate,-960,-100))
def shader(code,ins,props):
 c=node(u.MaterialExpressionCustom,-420,40,output_type=typ.CMOT_FLOAT3)
 extra=[]
 for pin in list(props)[1:]:
  q=u.CustomOutput();q.set_editor_property('output_name',pin)
  q.set_editor_property('output_type',typ.CMOT_FLOAT3 if pin in ('OutNormal','OutGlow') else typ.CMOT_FLOAT1);extra.append(q)
 c.set_editor_property('additional_outputs',extra)
 arr=[]
 for key in ins:
  q=u.CustomInput();q.set_editor_property('input_name',key);arr.append(q)
 c.set_editor_property('inputs',arr)
 for key,v in ins.items():
  if not ed.connect_material_expressions(v,'',c,key):raise RuntimeError(key)
 c.set_editor_property('code',code)
 for pin,prop in props.items():connect(c,"" if len(props)==1 else ("return" if pin=="returnPin" else pin),prop)
 ed.recompile_material(m);save(m)
m=plant=mat('Flora')
ins={'UV':node(u.MaterialExpressionTextureCoordinate,-910,-450),'Tag':node(u.MaterialExpressionTextureCoordinate,-910,-295,coordinate_index=1),
 'Albedo':tex('Flora_D',-116,mode.SAMPLERTYPE_COLOR),'Relief':tex('Flora_N',62,mode.SAMPLERTYPE_NORMAL),'Props':tex('Flora_ORM',260),
 'Wet':node(u.MaterialExpressionCollectionParameter,-975,470,collection=must('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness')}
shader((recipe/'flower.ush').read_text(),ins,dict(returnPin=mp.MP_BASE_COLOR,OutAO=mp.MP_AMBIENT_OCCLUSION,OutNormal=mp.MP_NORMAL,OutRough=mp.MP_ROUGHNESS,OutGlow=mp.MP_EMISSIVE_COLOR))
m=breath=mat('Breath',True)
ins=inputs()
del ins['UV']
ins['Flow']=tex('Flow',83)
for label,kind,loc in [('EyeLocal',u.MaterialExpressionCameraPositionWS,-470),('StartLocal',u.MaterialExpressionWorldPosition,-720)]:
 origin=node(kind,-1430,loc)
 space=node(u.MaterialExpressionTransformPosition,-1020,loc,transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
 if not ed.connect_material_expressions(origin,'',space,''):raise RuntimeError(label)
 ins[label]=space
shader((recipe/'breath.ush').read_text(),ins,{'return':mp.MP_EMISSIVE_COLOR,'OutAlpha':mp.MP_OPACITY})
m=mat('Oracle')
for i,k in enumerate(('D','N','ORM')):
 n=node(u.MaterialExpressionTextureSample,-480,-810+i*267,texture=must('/Game/Dungeons/HedgeMaze/WhisperGardenR1/T_WG_Oracle_'+k),sampler_type=[mode.SAMPLERTYPE_COLOR,mode.SAMPLERTYPE_NORMAL,mode.SAMPLERTYPE_MASKS][i])
 for pin,prop in [[('RGB',mp.MP_BASE_COLOR)],[('RGB',mp.MP_NORMAL)],[('R',mp.MP_AMBIENT_OCCLUSION),('G',mp.MP_ROUGHNESS),('B',mp.MP_METALLIC)]][i]:connect(n,pin,prop)
ins=inputs();ins['Lips']=tex('Whisper',34)
shader('float a=Texture2DSample(Lips,LipsSampler,UV).r; float pulse=.46+.54*pow(.5+.5*cos((Clock+Phase-.6)*.581776),2.); return smoothstep(.28,1.,a)*pulse*float3(.084,.89,.52);',ins,{'return':mp.MP_EMISSIVE_COLOR})
for file in sorted(root.glob('SM_*.fbx')):
 a=load(file)
 isFX=file.stem.endswith('Breath')
 a.set_material(0,breath if isFX else plant)
 if not isFX and not file.stem.endswith('Petals'):
  lods=u.StaticMeshReductionOptions();lods.auto_compute_lod_screen_size=False;levels=[]
  for rate,screen in [(1.,1.),(.51,.235),(.225,.107),(.09,.051)]:
   opt=u.StaticMeshReductionSettings();opt.percent_triangles=rate;opt.screen_size=screen;levels.append(opt)
  lods.reduction_settings=levels
  sm.set_lods(a,lods)
 save(a)
(stage/'saved.json').write_text(json.dumps(list(lib.list_assets(dest)),indent=2))
