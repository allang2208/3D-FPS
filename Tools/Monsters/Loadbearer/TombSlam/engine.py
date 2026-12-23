"""V45 isolated UE import. All wave layers share one two-sided pressure front."""
import os,json
from pathlib import Path
import unreal as u
root=Path(os.environ['LB_ART'])
dst='/Game/Monsters/Loadbearer/TombSlamV45'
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


# Camera-incidence glints break into streaks over travelling capillary ripples.
# Depth and actual geometry provide the contact ring even on uneven ground.
film="""
float3 p = LocalDelta * 0.01;
float3 n = normalize(p + float3(.00001,0,0));
float viewCos = dot(n, normalize(EyeRay));
float t = PulseT;
float crest = saturate(1.0 - abs(viewCos));
float3 a = n * 10.2 + p * .84;
float3 b = sin(a.yzx * 1.8 + a.zxy + float3(Seed, -t*4.8, t*6.1));
float3 d = a + .51*b + .19*sin(3.7*a.zxy-b*2.3+t*3.6);
float streak = sin(dot(d,float3(.97,1.4,2.3)) - t*6.0);
float ridge = abs(streak + .34*sin(dot(d,float3(2.2,-1.8,.74)) + t*8.));
float caustic = 1.0 - smoothstep(.008, .105+min(.24,fwidth(ridge)), ridge);
float edge = crest*crest;
float skirt = edge*edge;
float lip = exp2(-165.0 * pow(abs(crest-.89+.028*b.z),2.0));
float wake = exp2(-245.0 * pow(abs(crest-.60+.055*streak),2.0));
float contact = saturate(FineDepth-WideDepth);
float lace = contact*contact*(.69+.31*b.x);
float front = smoothstep(-.10,.20,viewCos);
float pass = smoothstep(14.0,86.0,ViewDepth);
float punch = exp2(-7.0*t);
float strength = Strength * pass * (.56+.44*front);
float3 jade = lerp(float3(.018,.55,.72),float3(.016,.92,.64),.50+.35*b.y);
float3 silver = float3(.73,1.0,.96);
float glint = .65*lip + .20*wake + 1.3*skirt*skirt + caustic*(.05+.65*edge);
float3 e = jade*(.36+1.98*edge+caustic*.68+.45*wake+2.4*lace)
         + silver*(glint*1.64+2.8*lace+lip*.52*b.y);
float alpha = strength*(.024+.14*edge+.18*skirt+.085*glint+.51*lace+.058*caustic);
return float4(e*(1.0+.68*punch),min(.74,alpha)*smoothstep(0.,.26,FineDepth));
"""
def pressure():
    name='M_LB_PressureFilm'
    ob=u.load_asset(dst+'/'+name) if lib.does_asset_exist(dst+'/'+name) else tools.create_asset(name,dst,u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(ob)
    props(ob,blend_mode=u.BlendMode.BLEND_TRANSLUCENT,shading_model=u.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,refraction_method=u.RefractionMode.RM_INDEX_OF_REFRACTION,refraction_depth_bias=2.,
        output_translucent_velocity=False,translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    def node(cls,x,y,**args):
        return props(L.create_material_expression(ob,cls,x,y),**args)
    def wire(a,b,slot=''):
        if not L.connect_material_expressions(a,'',b,slot):raise RuntimeError(slot)
    def code(label,body,links,dtype,x,y):
        c=node(u.MaterialExpressionCustom,x,y,code=body,description=label,output_type=dtype)
        c.set_editor_property('inputs',[props(u.CustomInput(),input_name=k) for k in links])
        for k,v in links.items():wire(v,c,k)
        return c
    delta=node(u.MaterialExpressionSubtract,-950,-500)
    wire(node(u.MaterialExpressionWorldPosition,-1280,-560),delta,'A')
    wire(node(u.MaterialExpressionObjectPositionWS,-1280,-385),delta,'B')
    links=dict(LocalDelta=delta, EyeRay=node(u.MaterialExpressionCameraVectorWS,-950,-285),
        PulseT=node(u.MaterialExpressionScalarParameter,-950,-105,parameter_name='PulseAge',default_value=.3),
        Strength=node(u.MaterialExpressionScalarParameter,-950,85,parameter_name='Energy',default_value=1.),
        Seed=node(u.MaterialExpressionScalarParameter,-950,270,parameter_name='Variation',default_value=1.),
        FineDepth=node(u.MaterialExpressionDepthFade,-950,440,fade_distance_default=7.),
        WideDepth=node(u.MaterialExpressionDepthFade,-950,620,fade_distance_default=72.),
        ViewDepth=node(u.MaterialExpressionPixelDepth,-950,810))
    membrane=code('Jade pressure film',film,links,u.CustomMaterialOutputType.CMOT_FLOAT4,-585,-110)
    rgb=node(u.MaterialExpressionComponentMask,-290,-260,r=True,g=True,b=True,a=False)
    alpha=node(u.MaterialExpressionComponentMask,-290,35,r=False,g=False,b=False,a=True)
    wire(membrane,rgb);wire(membrane,alpha)
    # A bounded index change at the crest. No full-screen scene-colour material.
    bend=code('Compression at front','return 1.0+min(.015,Mask*.039);',
        dict(Mask=alpha),u.CustomMaterialOutputType.CMOT_FLOAT1,-20,207)
    for expr,slot in [(rgb,u.MaterialProperty.MP_EMISSIVE_COLOR),
                      (alpha,u.MaterialProperty.MP_OPACITY),(bend,u.MaterialProperty.MP_REFRACTION)]:
        if not L.connect_material_property(expr,'',slot):raise RuntimeError(str(slot))
    L.recompile_material(ob)
    return ob

if not lib.does_directory_exist(dst):lib.make_directory(dst)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
packages=[save(anim('A_LB_'+name)) for name in ('Resonance','LeftResonance')]
packages.append(save(pressure()))
(root/'Receipts/tombslam.json').write_text(json.dumps(packages,indent=2))
u.log_warning('LOADBEARER_TOMBSLAM_SAVED')
