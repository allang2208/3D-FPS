from pathlib import Path
import unreal as u
import math
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
folder=out+"/Meshes"
materials=out+"/Materials"
for d in [folder,materials]:lib.make_directory(d)
mesh_sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
kit=json.loads((src/"kit.json").read_text())
products={};record={}
def save_part(obj):
    save(obj)
    path=obj.get_path_name().split('.')[0]
    products[obj.get_name()]=path
    print('HM41 SAVED',path,flush=True)
def copy_asset(obj,name):
    path=(folder if name.startswith('SM_') else materials)+'/'+name
    clean(path)
    new=must(path) if lib.does_asset_exist(path) else lib.duplicate_asset(obj.get_path_name().split('.')[0],path)
    if not new:raise RuntimeError(path)
    new.modify();return new
import re
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
def shaderfile(name):
    q=(recipe/(name+'.ush')).read_text(encoding='utf8')
    if 'HM41_TEX' in q:
        # Expand texture macros here so both SM6 paths use the sampler the graph owns.
        body=(recipe/'field.ush').read_text(encoding='utf8').split('#define')[0]
        sam=re.compile(r'HM41_TEX\((\w+),([^)]+)\)')
        hi=sam.sub(r'Texture2DSample(\1,\1Sampler,\2)',q)
        lo=sam.sub(r'Texture2DSampleLevel(\1,\1Sampler,\2,1.)',q)
        q=body+'\n#if PIXELSHADER && !RAYHITGROUPSHADER\n'+hi+'\n#else\n'+lo+'\n#endif\n'
    if 'optics.' in q:q=(recipe/'highlights.ush').read_text(encoding='utf8')+'\n'+q
    return q
def socket(m,key,v,y):
    return expression(m,u.MaterialExpressionVectorParameter,-1360,y,parameter_name=key,default_value=u.LinearColor(*v))
def world(m):
    wp=expression(m,u.MaterialExpressionWorldPosition,-1810,784)
    wp.set_editor_property('world_position_shader_offset',u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    return wp
def optics(m):
    return dict(World=world(m),SpringOrigin=socket(m,'SpringOrigin',(0.,0.,0.,1.),850),
        GateA=socket(m,'SpringGateA',(0.,0.,0.,0.),1020),GateB=socket(m,'SpringGateB',(0.,0.,0.,0.),1190),
        ViewDir=expression(m,u.MaterialExpressionCameraVectorWS,-1310,1320),Clock=expression(m,u.MaterialExpressionTime,-1300,1480))
def local(m):
    tp=u.MaterialPositionTransformSource
    lp=expression(m,u.MaterialExpressionTransformPosition,-1350,625,transform_source_type=tp.TRANSFORMPOSSOURCE_WORLD,transform_type=tp.TRANSFORMPOSSOURCE_INSTANCE)
    if not ed.connect_material_expressions(world(m),'',lp,''):raise RuntimeError('Position transform')
    return lp
def texref(m,path,y):
    im=must(path)
    cs=im.get_editor_property('compression_settings')
    s=u.MaterialSamplerType
    sampler=s.SAMPLERTYPE_COLOR if im.get_editor_property('srgb') else s.SAMPLERTYPE_LINEAR_COLOR
    if cs==u.TextureCompressionSettings.TC_NORMALMAP:sampler=s.SAMPLERTYPE_NORMAL
    if cs==u.TextureCompressionSettings.TC_MASKS:sampler=s.SAMPLERTYPE_MASKS
    return expression(m,u.MaterialExpressionTextureObject,-1040,y,texture=im,sampler_type=sampler)
def uv(m,i):return expression(m,u.MaterialExpressionTextureCoordinate,-1370,-690+148*i,coordinate_index=i)
def shader(name,kind,images):
    path=materials+'/'+name
    clean(path)
    if lib.does_asset_exist(path):
        m=must(path);m.modify();ed.delete_all_material_expressions(m)
    else:m=tools.create_asset(name,materials,u.Material,u.MaterialFactoryNew())
    translucent=kind=='streams'
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT if translucent else u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('two_sided',kind not in ['paving','streams'])
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    if not translucent:m.set_editor_property('used_with_nanite',True)
    ins={k:texref(m,p,-351+i*157) for i,(k,p) in enumerate(images.items())}
    if kind=='paving':ins.update(optics(m))
    if kind in ['yew','ivy','autumn']:ins['World']=world(m)
    if kind in ['ivy','autumn','limestone','yew']:ins['UV']=uv(m,0)
    if kind in ['ivy','autumn','yew']:ins['Tag']=uv(m,1)
    if kind in ['streams','limestone']:ins.update(LocalCm=local(m),Profile=uv(m,2))
    if kind=='limestone':ins['Tint']=uv(m,1)
    pins={'return':mp.MP_BASE_COLOR,'Glow':mp.MP_EMISSIVE_COLOR}
    if translucent:
        ins.update(Clock=expression(m,u.MaterialExpressionTime,-1200,75),CameraDir=expression(m,u.MaterialExpressionCameraVectorWS,-1110,212),
                   NormalWS=expression(m,u.MaterialExpressionVertexNormalWS,-1110,380))
        pins.update(Opacity=mp.MP_OPACITY)
    else:
        ins['Wet']=wetness(m)
        pins.update(OutNormal=mp.MP_NORMAL,OutRough=mp.MP_ROUGHNESS,OutSpec=mp.MP_SPECULAR,OutMetal=mp.MP_METALLIC,OutAO=mp.MP_AMBIENT_OCCLUSION)
    c=expression(m,u.MaterialExpressionCustom,-405,-280,code=shaderfile(kind),output_type=typ.CMOT_FLOAT3)
    outputs=[]
    for key in list(pins)[1:]:
        item=u.CustomOutput()
        item.set_editor_property('output_name',key)
        item.set_editor_property('output_type',typ.CMOT_FLOAT3 if key in ('OutNormal','Glow') else typ.CMOT_FLOAT1)
        outputs.append(item)
    c.set_editor_property('additional_outputs',outputs)
    connect_inputs(c,ins)
    for pin,prop in pins.items():
        if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save_part(m);return m
def water(cup):
    original=must(hm+('/PlanA32/Materials/MI_HM_A32_ClearwaterFont' if cup else '/PlanA40/Materials/MI_HM_A40_ReceivingPool'))
    name='Cloister' if cup else 'Spring'
    base=original.get_base_material()
    if base.get_editor_property('shading_model')!=u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER:raise RuntimeError(base.get_name())
    parent=copy_asset(base,'M_HM_A41_'+name)
    normal=ed.get_material_property_input_node(parent,mp.MP_NORMAL)
    if not cup:
        if str(normal.get_editor_property('desc'))!='HM40_Impacts':raise RuntimeError('Missing impact field')
        normal.set_editor_property('code',shaderfile('normal'))
    em=ed.get_material_property_input_node(parent,mp.MP_EMISSIVE_COLOR)
    if not em or str(em.get_editor_property('desc'))!='HM41_Reeds':
        em=expression(parent,u.MaterialExpressionCustom,-415,3110,desc='HM41_Reeds',code=shaderfile('glints'),output_type=typ.CMOT_FLOAT3)
        ins=optics(parent);ins['WaveNormal']=normal
        connect_inputs(em,ins)
        if not ed.connect_material_property(em,'',mp.MP_EMISSIVE_COLOR):raise RuntimeError('Glints')
    else:em.set_editor_property('code',shaderfile('glints'))
    errors=ed.recompile_material(parent)
    if errors:raise RuntimeError(str(errors))
    save_part(parent)
    mi=copy_asset(original,'MI_HM_A41_'+name)
    ed.set_material_instance_parent(mi,parent)
    if not cup:
        for k,v in dict(NativeWaveScale=.165,NativeCausticStrength=.255,NormalSlope=1.13).items():
            ed.set_material_instance_scalar_parameter_value(mi,k,v)
        ed.set_material_instance_vector_parameter_value(mi,'NativeAbsorptionPerCm',u.LinearColor(.0055,.00148,.00205,0.))
    ed.update_material_instance(mi);save_part(mi);return mi
roottex=hm+'/Textures/'
pav=roottex+'V6_Flagstone/T_HM_Flagstone_'
plant=roottex+'V10_HangingIvy/T_HM_V10_HangingIvy_'
leaf=hm+'/PlanA23/Textures/T_HM_A23_Blade'
stone='/Game/UnrealNormandy/Textures/T_StoneSurface_00A_'
fig=roottex+'T_HMV3_hedge_fig_rich_'
moss=roottex+'T_HMV3_branch_mossy_3d_'
mapping={}
mapping['spring_paving']=shader('M_HM_A41_StoneCourt','paving',dict(Slate=pav+'Chipped_BC',Moss=pav+'Moss_BC',Height4=pav+'Height4_RGBA',SlateN=pav+'Chipped_N'))
mapping['spring_limestone']=shader('M_HM_A41_Tideline','limestone',dict(Scan=stone+'BaseColor',NMap=stone+'Normal',PackedMap=stone+'RHAOM',Mossy=moss+'BC',MossyN=moss+'N'))
mapping['spring_streams']=shader('M_HM_A41_Jets','streams',{})
mapping['spring_clearwater']=water(False)
mapping['spring_cup']=water(True)
yew=shader('M_HM_A41_Yew','yew',dict(Bush=fig+'BC',BushN=fig+'N',Ivy=plant+'BO',IvyN=plant+'N'))
ivy=shader('M_HM_A41_Ivy','ivy',dict(Ivy=plant+'BO',IvyN=plant+'N'))
autumn=shader('M_HM_A41_Leaves','autumn',dict(Blade=leaf+'Color',BladeN=leaf+'N'))
slots=dict(spring_yew=yew,spring_arch=yew,spring_ivy=ivy,spring_autumn=autumn)
for key,info in kit.items():
    name=info['name'];path=folder+'/'+name
    clean(path)
    sm=must(path) if lib.does_asset_exist(path) and os.getenv('HM41_REIMPORT') not in ('1',key) else import_piece(name)
    sm.modify()
    sm.set_material(0,slots[key])
    mesh_sub.remove_collisions(sm)
    ns=sm.get_editor_property('nanite_settings')
    ns.enabled=True
    ns.explicit_tangents=True
    ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles=.27
    sm.set_editor_property('nanite_settings',ns)
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parents[3]/'Fluids/HedgeWaterCloseout/mesh_policy.py'))['apply'](sm)
    save_part(sm)
    record[key]=dict(mesh=path,material=slots[key].get_name())
# The exposed tread returns lost triangles at default Nanite error in the oblique
# shot. Preserve this one unique stair set at source resolution, including all boxes.
steps=copy_asset(must(hm+'/PlanA40/Meshes/SM_HM_A40_Steps'),'SM_HM_A41_Steps')
ns=steps.get_editor_property('nanite_settings')
ns.enabled=False;ns.fallback_percent_triangles=1.
steps.set_editor_property('nanite_settings',ns)
steps.set_material(0,mapping['spring_limestone'])
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[3]/'Fluids/HedgeWaterCloseout/mesh_policy.py'))['apply'](steps)
save_part(steps)
if mesh_sub.get_simple_collision_count(steps)!=17:raise RuntimeError('Stair colliders lost during duplication')
record['spring_steps']=dict(mesh=steps.get_path_name().split('.')[0],boxes=17,nanite=False)
receipt('slots',record);receipt('packages',products)
receipt('materials',{k:v.get_path_name().split('.')[0] for k,v in mapping.items()})
print('HM41 COMPLETE',len(products),flush=True)
