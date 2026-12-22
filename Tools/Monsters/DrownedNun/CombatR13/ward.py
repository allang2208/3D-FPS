"""Author the character-local ward. No level or shared water material edits."""
import os,json
from pathlib import Path
import unreal as u

folder='/Game/Monsters/DrownedNun/Materials'
name='M_DN_Ward'
path=folder+'/'+name
lib=u.EditorAssetLibrary
mel=u.MaterialEditingLibrary
material=u.load_asset(path) if lib.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.Material,u.MaterialFactoryNew())
if not material or not material.get_path_name().startswith(path+'.'):raise RuntimeError(path)
material.modify()
mel.delete_all_material_expressions(material)
for k,v in dict(blend_mode=u.BlendMode.BLEND_TRANSLUCENT,shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT,
                two_sided=False,used_with_nanite=False,tangent_space_normal=False,
                translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
                refraction_method=u.RefractionMode.RM_PIXEL_NORMAL_OFFSET).items():
    material.set_editor_property(k,v)
def node(kind,x,y,**kw):
    n=mel.create_material_expression(material,getattr(u,'MaterialExpression'+kind),x,y)
    for k,v in kw.items():n.set_editor_property(k,v)
    return n
def wire(a,b,socket,output=''):
    if not mel.connect_material_expressions(a,output,b,socket):raise RuntimeError(str((a,output,b,socket)))
def assign(n,p,output=''):
    if not mel.connect_material_property(n,output,getattr(u.MaterialProperty,'MP_'+p)):raise RuntimeError(p)
world=node('WorldPosition',-1750,-600,world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
local=node('TransformPosition',-1310,-600,transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
           transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
wire(world,local,'')
pins=dict(LocalPoint=local,NormalWS=node('VertexNormalWS',-1230,-360),Camera=node('CameraVectorWS',-1230,-163),
          Age=node('ScalarParameter',-1300,19,parameter_name='WardAge',default_value=1.))
for i in range(4):
    # RGB alone discards the impact time. Send the signed fourth channel too.
    v=node('VectorParameter',-1650,254+i*275,parameter_name='Ripple'+str(i),default_value=u.LinearColor(0.,0.,0.,-10.))
    rgba=node('AppendVector',-1190,264+i*275)
    wire(v,rgba,'A')
    wire(v,rgba,'B','A')
    pins['Hit'+str(i)]=rgba
code=(Path(os.environ['DN_SCRIPT'])/'ward.ush').read_text(encoding='utf8')
sh=node('Custom',-771,0,code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,desc='DN13 | Water ward')
inputs=[]
for k in pins:
    p=u.CustomInput();p.set_editor_property('input_name',k);inputs.append(p)
sh.set_editor_property('inputs',inputs)
outputs=[]
for k in ['OpacityOut','RoughOut','NormalOut','RefractOut','GlowOut']:
    p=u.CustomOutput();p.set_editor_property('output_name',k)
    p.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT3' if k in ('NormalOut','GlowOut') else 'CMOT_FLOAT1'))
    outputs.append(p)
sh.set_editor_property('additional_outputs',outputs)
for k,v in pins.items():wire(v,sh,k)
for channel,pin in [('BASE_COLOR','return'),('ROUGHNESS','RoughOut'),('NORMAL','NormalOut'),('REFRACTION','RefractOut'),('EMISSIVE_COLOR','GlowOut')]:
    assign(sh,channel,pin)
fade=node('DepthFade',-335,155,fade_distance_default=4.6)
wire(sh,fade,'Opacity','OpacityOut')
assign(fade,'OPACITY')
assign(node('Constant',-363,-187,r=.255),'SPECULAR')
err=mel.recompile_material(material)
if err:raise RuntimeError(str(err))
if not lib.save_loaded_asset(material,False):raise RuntimeError('Ward save failed')
(Path(os.environ['DN_BATCH'])/'Ward.json').write_text(json.dumps(dict(revision='Combat_R13',saved=material.get_path_name(),
    shader='ward.ush',game_tested=False),indent=2),encoding='utf8')
print('DNR13_COMPLETE Ward',flush=True)
