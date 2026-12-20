"""Build a low-density ISM variant of the game's approved rolling smoke. No shared graph edits."""
from pathlib import Path
import unreal as u, json,os
root=Path(__file__).resolve().parents[3]
output=Path(os.environ['STONE_OUTPUT']).resolve()
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=output/'StoneHost':
    raise RuntimeError('Only the private material host may save this package')
L=u.MaterialEditingLibrary
E=u.EditorAssetLibrary
folder='/Game/Items/ProductionTools/StoneBreakDust'
path=folder+'/M_StonePowder'
tex=u.load_asset('/Game/Weapons/GunplayFX/T_MuzzleSmokeMantaflowV14')
src=root/'SourceAssets/ImpactSmokeCorrosion20260924/RollingSmoke.hlsl'
if not tex:raise RuntimeError('Missing approved atlas')
m=u.load_asset(path) if E.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset('M_StonePowder',folder,u.Material,u.MaterialFactoryNew())
if not m:raise RuntimeError('Cannot create material')
L.delete_all_material_expressions(m)
def node(cls,x,y,**settings):
    n=L.create_material_expression(m,cls,x,y)
    for k,v in settings.items():n.set_editor_property(k,v)
    return n
def wire(src,dst,pin=None):
    key=pin if pin is not None else str(L.get_material_expression_input_names(dst)[0])
    if not L.connect_material_expressions(src,'',dst,key):raise RuntimeError('Cannot wire '+key)
def per(i,y):
    v=node(u.MaterialExpressionPerInstanceCustomData,-1480,y,data_index=i,const_default_value=0.)
    p=node(u.MaterialExpressionVertexInterpolator,-1170,y)
    wire(v,p)
    return p
def custom(label,code,inputs,size,x,y):
    pins=[]
    for key in inputs:
        pin=u.CustomInput()
        pin.set_editor_property('input_name',key)
        pins.append(pin)
    n=node(u.MaterialExpressionCustom,x,y,code=code,description=label,inputs=pins,
           output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
    for k,v in inputs.items():wire(v,n,k)
    return n
for key,value in dict(blend_mode=u.BlendMode.BLEND_TRANSLUCENT,shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT,
    two_sided=True,disable_depth_test=False,output_translucent_velocity=False,
    is_translucency_velocity_from_depth=False,allow_front_layer_translucency=False,
    translucency_lighting_mode=u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL,
    translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF).items():m.set_editor_property(key,value)
L.set_base_material_usage(m,u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES,True)
alpha,seed,age=per(0,530),per(1,285),per(2,35)
uv=node(u.MaterialExpressionTextureCoordinate,-1120,-380)
atlas=node(u.MaterialExpressionTextureObjectParameter,-1210,-200,parameter_name='DensityAtlas',texture=tex,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
density=custom('Rolling impact smoke / two adjacent frames',src.read_text(encoding='utf-8-sig'),
               dict(UV=uv,Atlas=atlas,Age=age,Seed=seed,Alpha=alpha),1,-780,60)
fade=node(u.MaterialExpressionDepthFade,-510,60,fade_distance_default=9.)
wire(density,fade)
tint=custom('Mineral dust / warm grey','return lerp(float3(.35,.314,.268),float3(.61,.563,.492),Seed);',dict(Seed=seed),3,-750,-255)
rough=node(u.MaterialExpressionConstant,-515,320,r=1.)
spec=node(u.MaterialExpressionConstant,-510,455,r=0.)
slab=node(u.MaterialExpressionSubstrateShadingModels,-248,-140,shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
for a,b,c in [(tint,'BaseColor','MP_BASE_COLOR'),(fade,'Opacity','MP_OPACITY'),(rough,'Roughness','MP_ROUGHNESS'),(spec,'Specular','MP_SPECULAR')]:
    L.connect_material_property(a,'',getattr(u.MaterialProperty,c))
    wire(a,slab,b)
if not L.connect_material_property(slab,'',u.MaterialProperty.MP_FRONT_MATERIAL):raise RuntimeError('Missing root')
err=L.recompile_material(m)
if err:raise RuntimeError(str(err))
if not E.save_loaded_asset(m,False):raise RuntimeError('Save failed')
(output/'material.json').write_text(json.dumps(dict(asset=m.get_path_name(),atlas=tex.get_path_name(),shader=str(src)),indent=2),encoding='utf8')
u.log('STONEDUST saved '+m.get_path_name())
