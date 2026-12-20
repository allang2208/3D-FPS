"""Isolated material for the shared in-project torch atlas (unmodified)."""
from pathlib import Path
import os,unreal as u,json
h=Path(os.environ['SW_HOST'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(h/'Host').resolve():raise RuntimeError('Isolated project required')
dest='/Game/Monsters/MineZombies/ShadowWidow/Dial';name='M_SW_TwinFire03'
e=u.MaterialEditingLibrary;a=u.EditorAssetLibrary
a.make_directory(dest)
key=dest+'/'+name
m=u.load_asset(key) if a.does_asset_exist(key) else u.AssetToolsHelpers.get_asset_tools().create_asset(name,dest,u.Material,u.MaterialFactoryNew())
e.delete_all_material_expressions(m)
m.set_editor_property('blend_mode',u.BlendMode.BLEND_ADDITIVE)
m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property('two_sided',True)
def add(c,x,y):return e.create_material_expression(m,c,x,y)
def link(i,src,o,pin):
 if not e.connect_material_expressions(i,src,o,pin):raise RuntimeError(pin)
tex=add(u.MaterialExpressionTextureSample,-820,-50)
tex.texture=u.load_asset('/Game/TorchFire/Texture/T_TorchFire')
tex.sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR
color=add(u.MaterialExpressionVertexColor,-820,260)
tint=add(u.MaterialExpressionMultiply,-500,-130)
link(tex,'',tint,'A');link(color,'',tint,'B')
power=add(u.MaterialExpressionMultiply,-278,-130);power.set_editor_property('const_b',3.75)
link(tint,'',power,'A')
fade=add(u.MaterialExpressionDepthFade,-287,158);fade.set_editor_property('fade_distance_default',11.)
link(color,'A',fade,'Opacity')
if not e.connect_material_property(power,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('color')
if not e.connect_material_property(fade,'',u.MaterialProperty.MP_OPACITY):raise RuntimeError('opacity')
e.recompile_material(m)
if not a.save_loaded_asset(m,False):raise RuntimeError(key)
(h/'Flame.json').write_text(json.dumps({'asset':m.get_path_name(),'atlas':tex.texture.get_path_name()}))
u.log_warning('VEIL_FLAME_READY')
