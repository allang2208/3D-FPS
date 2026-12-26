"""Build dedicated translucent effects. Source textures and hand are read-only."""
import unreal as u
import json,os
from pathlib import Path
lib=u.EditorAssetLibrary
edit=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
root='/Game/Monsters/HandBrain'
dest=root+'/SealR5'
batch=Path(os.environ['HB_R5_BATCH'])
batch.mkdir(exist_ok=True,parents=True)
report={'saved':[],'complete':False}
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError('Missing dependency '+path)
    return a
def save(a):
    if not lib.save_loaded_asset(a,False):raise RuntimeError('Save failed '+a.get_path_name())
    report['saved'].append(a.get_path_name())
    (batch/'install.json').write_text(json.dumps(report,indent=2))
    u.log('HB5_SAVE '+a.get_path_name())
def config(obj,**fields):
    for key,val in fields.items():obj.set_editor_property(key,val)
    return obj
def make(name,cls,factory):
    path=dest+'/'+name
    if lib.does_asset_exist(path):return load(path)
    return tools.create_asset(name,dest,cls,factory)
def make_mat(name,skin=False,air=False):
    m=make('M_HB5_'+name,u.Material,u.MaterialFactoryNew())
    edit.delete_all_material_expressions(m)
    config(m,blend_mode=u.BlendMode.BLEND_TRANSLUCENT,shading_model=u.MaterialShadingModel.MSM_UNLIT,
           two_sided=not skin,disable_depth_test=False,enable_responsive_aa=True,
           output_translucent_velocity=False,allow_front_layer_translucency=False,
           translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    if skin:edit.set_base_material_usage(m,u.MaterialUsage.MATUSAGE_SKELETAL_MESH,True)
    def node(t,x,y,**opts):
        return config(edit.create_material_expression(m,t,x,y),**opts)
    def param(s,y,default):
        return node(u.MaterialExpressionScalarParameter,-1140,y,parameter_name=s,default_value=default)
    def out(thing,prop):
        if not edit.connect_material_property(thing,'',getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError(prop)
    def custom(code,items,y,width):
        pins=[config(u.CustomInput(),input_name=k) for k in items]
        shader=node(u.MaterialExpressionCustom,-550,y,code=code,inputs=pins,description='HB5 '+name,
            output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(width)))
        for key,v in items.items():
            if not edit.connect_material_expressions(v,'',shader,key):raise RuntimeError(key)
        return shader
    uv=node(u.MaterialExpressionTextureCoordinate,-1140,-550)
    alpha=param('Alpha',0,1.)
    if skin:
        flash=param('Flash',190,0.)
        albedo=node(u.MaterialExpressionTextureSampleParameter2D,-1140,-380,parameter_name='Tissue',
             texture=load('/Game/Monsters/FleshHand/Textures/T_FleshHand_BaseColor'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        normal=node(u.MaterialExpressionPixelNormalWS,-1140,425)
        look=node(u.MaterialExpressionCameraVectorWS,-1140,570)
        stuff={'Skin':albedo,'Nrm':normal,'ToEye':look,'Uv0':uv,'Glow':flash}
        shade="""
float facing=saturate(abs(dot(normalize(Nrm),normalize(ToEye))));
float rim=pow(1-facing,2.35);
float light=saturate(dot(Nrm,float3(.35,-.39,.82))*.43+.57);
float tissue=saturate(dot(Skin.rgb,float3(.26,.62,.12))*5.8);
float veins=pow(saturate(.82-tissue),2.0);
float scroll=sin(113*Uv0.x+sin(Uv0.y*63)*4.7+Uv0.y*40);
float hot=pow(saturate(1.-abs(scroll)*9.),2.)*veins;
"""
        color=custom(shade+"""
float3 blood=lerp(float3(.031,.001,.007),float3(.72,.022,.018),pow(tissue,1.7)*(.20+.8*light));
float3 edges=lerp(float3(2.1,.089,.042),float3(4.1,.76,.19),Glow);
return blood*(.6+.4*facing)+edges*(rim*.95+.36*veins+hot)+Glow*float3(.38,.033,.012);
""",stuff,-300,3)
        opacity=custom(shade+"""
return saturate(Strength*(.38+.42*rim+.26*tissue+.12*Glow+.3*veins));
""",dict(stuff,Strength=alpha),110,1)
    else:
        phase=param('Phase',175,0.)
        args={'Uv0':uv,'Strength':alpha,'Clock':phase}
        if air:
            shape="""
float x=Uv0.x; float y=Uv0.y-.5;
float wave=.07*sin(x*6.+Clock*3.);
float streak=exp(-90.*pow(abs(y-wave),2.))+.36*exp(-460.*pow(abs(y+.22),2.));
return Strength*saturate(streak)*.43;
"""
            opacity=custom(shape,args,80,1)
            color=custom('return float3(.51,.71,.83)*(1.2-.52*Strength);',{'Strength':alpha},-320,3)
            mode=getattr(u.RefractionMode,'RM_INDEX_OF_REFRACTION',None)
            if mode is not None:m.set_editor_property('refraction_method',mode)
            ior=custom('return 1.0+Mask*.095;',{'Mask':opacity},360,1)
            out(ior,'REFRACTION')
        else:
            shape="""
float x=Uv0.x;float y=Uv0.y-.5;
float t=Clock*4.9;
float taper=smoothstep(0.,.095,x)*smoothstep(0.,.13,1.-x);
float a=y+.13*sin(x*9.+t)*sin(x*3.14159);
float b=y-.19*sin(x*12.-t)*sin(x*3.14159);
float c=y+.29*sin(x*5.5-t*.4)*sin(x*3.14159);
float core=exp(-190.*a*a)+.79*exp(-430.*b*b)+.54*exp(-840.*c*c);
return Strength*saturate(taper*(core+.28*exp(-13.*y*y)));
"""
            opacity=custom(shape,args,70,1)
            color=custom('return lerp(float3(1.9,.012,.04),float3(5.,.55,.13),pow(Mask,3.));',{'Mask':opacity},-240,3)
    out(opacity,'OPACITY')
    out(color,'EMISSIVE_COLOR')
    err=edit.recompile_material(m)
    if err:raise RuntimeError(str(err))
    save(m)
    return m

if not lib.does_directory_exist(dest):lib.make_directory(dest)
bp=load(root+'/BP_HandBrain')
cdo=u.get_default_object(bp.generated_class())
if '/CombatR3/' not in cdo.get_editor_property('grasp_crown_mesh').get_path_name():raise RuntimeError('Changed HandBrain base')
old=cdo.get_editor_property('spectral_assets')
if old and not old.get_path_name().startswith(dest+'/'):raise RuntimeError('Concurrent change')
# Only refresh world bindings. The R9 installer owns Fingers and ViewGrip.
factory=config(u.DataAssetFactory(),data_asset_class=u.HandBrainEffectSet)
style=make('DA_HB5_ThousandHands',u.HandBrainEffectSet,factory)
cfg=dict(hand=load('/Game/Monsters/FleshHand/SK_FleshHand_Green'),
         curl=load('/Game/Monsters/FleshHand/Animations/A_FleshHand_ChargeWindup'),
         apparition=make_mat('BloodPalm',True),
         pulse=make_mat('BloodThread'),wind=make_mat('ArmWake',air=True),
         dust=load('/Game/Monsters/FleshHand/ChargeVisual20260927/M_HandChargeDust'),
         chip=load('/Game/Monsters/FleshHand/ChargeVisual20260927/M_HandChargeChip'),
         plane=load('/Engine/BasicShapes/Plane'),
         pebble=load('/Game/Monsters/SupportBeamBrute/VFX/SM_SupportBeam_RockChunk'))
config(style,**cfg)
save(style)
cdo.set_editor_property('spectral_assets',style)
save(bp)
report.update(complete=True,bindings={k:a.get_path_name() for k,a in cfg.items()})
(batch/'install.json').write_text(json.dumps(report,indent=2))
u.log('HB5_ACTIVATED')
