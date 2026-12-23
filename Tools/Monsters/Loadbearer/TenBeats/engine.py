"""Isolated UE authoring project. Emit only the three gaits, two channels, two break reactions and the integrity effect."""
import os,json
from pathlib import Path
import unreal as u
root=Path(os.environ['LB_ART'])
dst='/Game/Monsters/Loadbearer/TenBeatsV41'
lib=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
def props(obj,**kwargs):
    for k,v in kwargs.items():obj.set_editor_property(k,v)
    return obj
def save(obj):
    if not obj or not lib.save_loaded_asset(obj,False):raise RuntimeError(str(obj))
    return obj.get_path_name()
def anim(name):
    if lib.does_asset_exist(dst+'/Animations/'+name):return u.load_asset(dst+'/Animations/'+name)
    options=u.FbxImportUI()
    options.automated_import_should_detect_type=False
    options.import_mesh=False;options.import_as_skeletal=False
    options.import_animations=True;options.create_physics_asset=False
    options.import_textures=False;options.import_materials=False
    options.skeleton=u.load_asset('/Game/Monsters/Loadbearer/SK_Loadbearer').skeleton
    options.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION
    props(options.anim_sequence_import_data,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        use_default_sample_rate=False,custom_sample_rate=60,import_bone_tracks=True,
        remove_redundant_keys=False,convert_scene=True,convert_scene_unit=False,import_uniform_scale=1.)
    job=u.AssetImportTask()
    job.filename=str(root/'Export'/(name+'.fbx'));job.destination_path=dst+'/Animations'
    job.destination_name=name;job.automated=True;job.save=False;job.replace_existing=False;job.options=options
    tools.import_asset_tasks([job])
    return u.load_asset(dst+'/Animations/'+name)

# Position is relative to the bounds centre to keep the waves attached to
# the emitting body even far from world origin. No scene-colour lookup.
radiance="""
float3 p = LocalDelta * 0.01;
float3 n = normalize(SurfaceWS);
float edge = pow(saturate(1.0 - abs(dot(n, EyeRay))), 2.5);
float veins = abs(sin(p.z * 18.0 + 2.4*sin(8.0*p.y + 5.0*p.x)
                + 0.8*sin(15.0*p.x - 7.0*p.z) - PulseT*5.0));
float seam = 1.0 - smoothstep(0.025, 0.15, veins);
float d = length(float3(p.xy*0.78,p.z-0.32));
float ignite = 1.0-smoothstep(0.12,0.42,d-PulseT*10.0);
float peak = exp2(-120.0*(PulseT-0.12)*(PulseT-0.12));
float3 jade = float3(0.015,0.82,0.68);
float3 core = float3(0.64,1.0,0.96);
// Six luminous horizontal marks read as the remaining stone charge.
float h=saturate((LocalDelta.z+72.)/146.);
float mark=abs(frac(h*6.)-.5);
float lit=1.-smoothstep(HealthRatio-.012,HealthRatio+.012,h);
float ribs=(1.-smoothstep(.045,.14,mark))*lit;
float warning=step(.001,HealthRatio)*(.04+.16*edge+.22*seam);
float3 remaining=jade*(1.6*ribs+warning);
float3 flash=float3(1.,.61,.20)*DamageFlash*(.61+2.*seam+edge);
return remaining+flash+Strength*ignite*(jade*(2.6+5.0*edge)+core*(5.0*peak+9.0*seam));
"""
def material(name):
    obj=u.load_asset(dst+'/'+name) if lib.does_asset_exist(dst+'/'+name) else tools.create_asset(name,dst,u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(obj)
    props(obj,blend_mode=u.BlendMode.BLEND_ADDITIVE,shading_model=u.MaterialShadingModel.MSM_UNLIT,two_sided=False)
    def node(cls,x,y,**args):
        return props(L.create_material_expression(obj,cls,x,y),**args)
    def wire(a,b,slot):
        if not L.connect_material_expressions(a,'',b,slot):raise RuntimeError(slot)
    wp=node(u.MaterialExpressionWorldPosition,-1100,-340)
    pivot=node(u.MaterialExpressionObjectPositionWS,-1100,-100)
    delta=node(u.MaterialExpressionSubtract,-815,-285)
    wire(wp,delta,'A');wire(pivot,delta,'B')
    links={'LocalDelta':delta,'EyeRay':node(u.MaterialExpressionCameraVectorWS,-800,-100),
           'PulseT':node(u.MaterialExpressionScalarParameter,-800,90,parameter_name='PulseAge',default_value=.15),
           'Strength':node(u.MaterialExpressionScalarParameter,-800,275,parameter_name='Energy',default_value=1.)}
    links['SurfaceWS']=node(u.MaterialExpressionPixelNormalWS,-800,470)
    links['HealthRatio']=node(u.MaterialExpressionScalarParameter,-800,650,parameter_name='Integrity',default_value=1.)
    links['DamageFlash']=node(u.MaterialExpressionScalarParameter,-800,820,parameter_name='Fracture',default_value=0.)
    expr=node(u.MaterialExpressionCustom,-405,-200,code=radiance,
        description='Jade resonance and visible integrity',
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    expr.set_editor_property('inputs',[props(u.CustomInput(),input_name=k) for k in links])
    for k,source in links.items():wire(source,expr,k)
    opacity=node(u.MaterialExpressionConstant,-380,270,r=.9)
    if not L.connect_material_property(expr,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('emissive')
    if not L.connect_material_property(opacity,'',u.MaterialProperty.MP_OPACITY):raise RuntimeError('opacity')
    L.recompile_material(obj)
    return obj
if not lib.does_directory_exist(dst):lib.make_directory(dst)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
manifest=json.loads((root/'Receipts/motion.json').read_text())
# Gaits and active channels are supplied by V46 and V45.
packages=[save(anim('A_LB_'+name)) for name in ('StoneBreak','LeftStoneBreak')]
packages.append(save(material('M_LB_StoneIntegrity')))
(root/'Receipts/tenbeats.json').write_text(json.dumps(packages,indent=2))
u.log_warning('LOADBEARER_TENBEATS_SAVED')
