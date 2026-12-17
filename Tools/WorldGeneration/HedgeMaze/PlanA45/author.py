"""T3 wall relief for V44 solids. Create new assets only. Leave the source meshes untouched."""
from pathlib import Path
import unreal as u
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
exec((recipe.parent/'PlanA20/lib.py').read_text(encoding='utf8'))
folder=out+'/Meshes'
materials=out+'/Materials'
for d in (folder,materials):lib.make_directory(d)
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
products={};entries={};settings={}
def save_part(obj):
    save(obj)
    path=obj.get_path_name().split('.')[0]
    products[obj.get_name()]=path
    print('HM45 SAVED',path,flush=True)
def world(m):
    wp=expression(m,u.MaterialExpressionWorldPosition,-1810,784)
    wp.set_editor_property('world_position_shader_offset',u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    return wp
def texref(m,path,y):
    im=must(path)
    cs=im.get_editor_property('compression_settings')
    s=u.MaterialSamplerType
    sampler=s.SAMPLERTYPE_COLOR if im.get_editor_property('srgb') else s.SAMPLERTYPE_LINEAR_COLOR
    if cs==u.TextureCompressionSettings.TC_NORMALMAP:sampler=s.SAMPLERTYPE_NORMAL
    if cs==u.TextureCompressionSettings.TC_MASKS:sampler=s.SAMPLERTYPE_MASKS
    return expression(m,u.MaterialExpressionTextureObject,-1040,y,texture=im,sampler_type=sampler)

def scalar(name,default,y):
    return expression(m,u.MaterialExpressionScalarParameter,-1180,y,parameter_name=name,default_value=default)
name='M_HM_A45_YewDepth'
path=materials+'/'+name
clean(path)
if lib.does_asset_exist(path):
    m=must(path);m.modify();ed.delete_all_material_expressions(m)
else:m=tools.create_asset(name,materials,u.Material,u.MaterialFactoryNew())
m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
m.set_editor_property('two_sided',True)
m.set_editor_property('tangent_space_normal',False)
m.set_editor_property('used_with_instanced_static_meshes',True)
m.set_editor_property('max_world_position_offset_displacement',2.)
wp=world(m)
ns=expression(m,u.MaterialExpressionVertexNormalWS,-1270,582)
tp=u.MaterialPositionTransformSource
local=expression(m,u.MaterialExpressionTransformPosition,-1350,831,
    transform_source_type=tp.TRANSFORMPOSSOURCE_WORLD,transform_type=tp.TRANSFORMPOSSOURCE_INSTANCE)
if not ed.connect_material_expressions(wp,'',local,''):raise RuntimeError('Missing pre-displacement coordinates')
prefix=hm+'/Textures/T_HMV3_hedge_fig_rich_'
shared={'World':wp,'UnitNormal':ns,'ScanARH':texref(m,prefix+'ARH',-275)}
pixel=dict(shared,Eye=expression(m,u.MaterialExpressionCameraPositionWS,-1050,164),
    ScanBC=texref(m,prefix+'BC',-771),ScanN=texref(m,prefix+'N',-601),
    BakedBC=texref(m,hm+'/PlanA44/Textures/T_HM_A44_Yew_BC',-442),
    Wet=wetness(m),DepthCm=scalar('LeafDepthCm',3.,55),FadeCm=scalar('LeafFadeEndCm',870.,-108))
surface=expression(m,u.MaterialExpressionCustom,-420,-283,code=(recipe/'relief.ush').read_text(encoding='utf8'),output_type=typ.CMOT_FLOAT3)
pins={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,
      'OutSpec':mp.MP_SPECULAR,'OutAO':mp.MP_AMBIENT_OCCLUSION}
outputs=[]
for k in list(pins)[1:]:
    p=u.CustomOutput()
    p.set_editor_property('output_name',k)
    p.set_editor_property('output_type',typ.CMOT_FLOAT3 if k=='OutNormal' else typ.CMOT_FLOAT1)
    outputs.append(p)
surface.set_editor_property('additional_outputs',outputs)
connect_inputs(surface,pixel)
for pin,prop in pins.items():
    if not ed.connect_material_property(surface,pin,prop):raise RuntimeError(pin)
offset=expression(m,u.MaterialExpressionCustom,-454,880,code=(recipe/'offset.ush').read_text(encoding='utf8'),output_type=typ.CMOT_FLOAT3)
connect_inputs(offset,dict(shared,LocalCm=local,ClusterCm=scalar('ClusterOffsetCm',1.65,1095),Shape=scalar('JointProfile',0.,1265)))
if not ed.connect_material_property(offset,'',mp.MP_WORLD_POSITION_OFFSET):raise RuntimeError('WPO')
errors=ed.recompile_material(m)
if errors:raise RuntimeError(str(errors))
save_part(m)
for key,part,profile,cluster_cm,depth_cm in [
    ('spring_run44','Run',0.,1.65,3.0),('spring_turn44','Elbow',1.,1.22,2.55),('spring_portal44','Portal',2.,.93,2.35)]:
    instname='MI_HM_A45_'+part
    dst=materials+'/'+instname
    clean(dst)
    mi=must(dst) if lib.does_asset_exist(dst) else tools.create_asset(instname,materials,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    mi.modify();ed.set_material_instance_parent(mi,m)
    knobs=dict(JointProfile=profile,ClusterOffsetCm=cluster_cm,LeafDepthCm=depth_cm,LeafFadeEndCm=870.)
    for param,value in knobs.items():
        ed.set_material_instance_scalar_parameter_value(mi,param,value)
    ed.update_material_instance(mi);save_part(mi)
    old=hm+'/PlanA44/Meshes/SM_HM_A44_'+part
    new=folder+'/SM_HM_A45_'+part
    clean(new)
    sm=must(new) if lib.does_asset_exist(new) else lib.duplicate_asset(old,new)
    if not sm:raise RuntimeError('Missing V44 solid '+old)
    sm.modify()
    sm.set_material(0,mi)
    save_part(sm)
    entries[key]=new
    settings[key]=dict(original=old,material=dst,params=knobs)
receipt('settings',settings)
receipt('meshes',entries)
receipt('packages',products)
print('HM45 COMPLETE',len(products),flush=True)
