"""Isolated UE5 authoring of distance-filtered silk and absorption profiles."""
import unreal as u,os,json
from pathlib import Path
h=Path(os.environ['SW_HOST']);r=Path(os.environ['SW_DIR'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(h/'Host').resolve():raise RuntimeError('Isolated project required')
folder='/Game/Monsters/MineZombies/ShadowWidow/Dial'
tool=u.AssetToolsHelpers.get_asset_tools();edit=u.MaterialEditingLibrary;assets=u.EditorAssetLibrary
assets.make_directory(folder)
def save(a):
 if not assets.save_loaded_asset(a,only_if_is_dirty=False):raise RuntimeError(a.get_path_name())
 return a.get_path_name()
task=u.AssetImportTask();task.automated=True;task.filename=str(r/'Maps/T_SW_Optics02.png')
task.destination_path=folder;task.destination_name='T_SW_Optics02';task.replace_existing=True;task.save=False
tool.import_asset_tasks([task]);profile=u.load_asset(folder+'/T_SW_Optics02')
profile.set_editor_property('srgb',False)
profile.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
profile.set_editor_property('never_stream',False)
rec={'mask':save(profile)}
def create(name,smoke):
 key=folder+'/'+name
 m=u.load_asset(key) if assets.does_asset_exist(key) else tool.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
 edit.delete_all_material_expressions(m)
 m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT if smoke else u.BlendMode.BLEND_ADDITIVE)
 m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT);m.set_editor_property('two_sided',True)
 def node(c,x,y):return edit.create_material_expression(m,c,x,y)
 def connect(A,k,B,q):
  if not edit.connect_material_expressions(A,k,B,q):raise RuntimeError('Material pin '+q)
 def result(A,k,channel):
  if not edit.connect_material_property(A,k,channel):raise RuntimeError('Material output')
 pigment=node(u.MaterialExpressionVertexColor,-870,-100)
 texture=node(u.MaterialExpressionTextureSample,-870,160)
 texture.set_editor_property('texture',profile);texture.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
 radiance=node(u.MaterialExpressionMultiply,-430,-160)
 radiance.set_editor_property('const_b',1.0 if smoke else 9.)
 connect(pigment,'',radiance,'A')
 opacity=node(u.MaterialExpressionMultiply,-477,111)
 connect(pigment,'A',opacity,'A');connect(texture,'R',opacity,'B')
 # Soft particles at stone and costume intersections. Keep the thin floor arc readable.
 depth=node(u.MaterialExpressionDepthFade,-252,99);depth.set_editor_property('fade_distance_default',5.5 if smoke else 1.65)
 connect(opacity,'',depth,'Opacity')
 result(radiance,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
 result(depth,'',u.MaterialProperty.MP_OPACITY)
 edit.recompile_material(m);return save(m)
rec['gold']=create('M_SW_Filament02',False)
rec['ink']=create('M_SW_Penumbra02',True)
(h/'Saved.json').write_text(json.dumps(rec,indent=2))
u.log_warning('SUNDIAL_OPTICS_SAVED')
