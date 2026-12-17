"""Build the two original RoseLine materials and the cupped, asymmetric petal in an isolated UE host."""
from pathlib import Path
import json, math, os
import unreal as u

if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('This job runs only in a background commandlet')
host = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if host != Path(os.environ['ROSE_FX_HOST']).resolve():
    raise RuntimeError('Unexpected project')
root = Path(__file__).resolve().parents[3]
src = root / 'SourceAssets/ASH12RoseLine_20261215/RoseFX02'
work = root / 'Work/ASH12RoseLine_RoseFX02_20261216'
dest = '/Game/Weapons/ASH12/RoseLineFX_20261216/Glow02'
A=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
T=u.AssetToolsHelpers.get_asset_tools()
tag='FPSGAME.RoseLineFX'
version='Glow02'
written=[]

def get(name):
    if not A.does_asset_exist(dest+'/'+name):return None
    asset=u.load_asset(dest+'/'+name)
    if not asset or A.get_metadata_tag(asset,tag)!=version: raise RuntimeError('Foreign asset '+name)
    return asset

def save(asset):
    A.set_metadata_tag(asset,tag,version)
    if not A.save_loaded_asset(asset,False): raise RuntimeError('Cannot save '+asset.get_path_name())
    written.append(asset.get_path_name())
    u.log('ROSE_FX_SAVED '+written[-1])

def node(mat,cls,**values):
    n=L.create_material_expression(mat,cls)
    for key,val in values.items():n.set_editor_property(key,val)
    return n

def wire(src,dst,pin=0):
    if isinstance(pin,int):pin=str(L.get_material_expression_input_names(dst)[pin])
    if not L.connect_material_expressions(src,'',dst,pin):raise RuntimeError('Connection '+pin)

def material(name,shader):
    m=get(name) or T.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    if not m:raise RuntimeError('Material creation '+name)
    for n in list(L.get_material_expressions(m)):L.delete_material_expression(m,n)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    L.set_base_material_usage(m,u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES,True)
    def interp(source):
        n=node(m,u.MaterialExpressionVertexInterpolator)
        wire(source,n)
        return n
    inputs={'Eye':node(m,u.MaterialExpressionEyeAdaptation),'Viewport':node(m,u.MaterialExpressionScreenPosition)}
    for i,(param,default) in enumerate([('Strength',.8),('Phase',.27),('Variety',.46)]):
        inputs[param]=interp(node(m,u.MaterialExpressionPerInstanceCustomData,data_index=i,const_default_value=default))
    inputs['LocalPos']=interp(node(m,u.MaterialExpressionPreSkinnedPosition))
    shape=node(m,u.MaterialExpressionCustom,description='RoseLine / '+shader,code=(src/shader).read_text(encoding='utf-8'),
               output_type=u.CustomMaterialOutputType.CMOT_FLOAT4)
    pins=[]
    for k in inputs:
        p=u.CustomInput()
        p.set_editor_property('input_name',k)
        pins.append(p)
    shape.set_editor_property('inputs',pins)
    for k,value in inputs.items():wire(value,shape,k)
    rgb=node(m,u.MaterialExpressionComponentMask,r=True,g=True,b=True,a=False)
    alpha=node(m,u.MaterialExpressionComponentMask,r=False,g=False,b=False,a=True)
    wire(shape,rgb);wire(shape,alpha)
    depth=node(m,u.MaterialExpressionDepthFade,fade_distance_default=1.1)
    wire(alpha,depth)
    if not L.connect_material_property(rgb,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('Emissive')
    if not L.connect_material_property(depth,'',u.MaterialProperty.MP_OPACITY):raise RuntimeError('Opacity')
    responsive=node(m,u.MaterialExpressionTemporalResponsivenessOutput)
    wire(node(m,u.MaterialExpressionConstant,r=.92),responsive)
    L.layout_material_expressions(m)
    errors=L.recompile_material(m)
    if errors:raise RuntimeError('Material compile '+name+' '+str(errors))
    L.get_statistics(m)
    save(m)
    return m


material('M_RoseLineFilament02','Filament.hlsl')
material('M_RoseLineDust02','Dust.hlsl')
(work/'assets.json').write_text(json.dumps(dict(packs=written),indent=2))
u.log('ROSE_FX_AUTHOR_COMPLETE')
