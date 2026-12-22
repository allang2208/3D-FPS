"""Run inside surface.py. Write only DrownedNun packages."""
from pathlib import Path
import unreal as u,os
source='/Game/Dungeons/HedgeMaze/GargoyleFountain/Materials/M_HM_GF_BasinWater'
if not lib.does_asset_exist(source):source='/Game/Fluids/ClearwaterV2Rain/M_CWR_Cup'
dst=path+'/Materials'
cup=dst+'/M_DN_Clearwater'
parent=load(cup) if lib.does_asset_exist(cup) else lib.duplicate_asset(source,cup)
if not parent:raise RuntimeError('Cannot prepare local Clearwater parent')
parent.modify()
parent.set_editor_property('used_with_skeletal_mesh',True)
parent.set_editor_property('two_sided',True)
parent.set_editor_property('used_with_nanite',False)
# This small basin is moved and tipped by its own spring joint. No fixed pool WPO.
flat=next((ex for ex in mel.get_material_expressions(parent) if isinstance(ex,u.MaterialExpressionConstant3Vector) and ex.get_editor_property('material_expression_editor_x')==-262),None)
if flat is None:flat=node(parent,'Constant3Vector',-262,851,constant=u.LinearColor(0.,0.,0.,0.))
prop(flat,'WORLD_POSITION_OFFSET')
for ex in mel.get_material_expressions(parent):
    if not isinstance(ex,u.MaterialExpressionCustom):continue
    tag=str(ex.get_editor_property('desc'))
    # The character's 14.8 cm octagonal rim replaces the stationary 98.6 cm cup.
    if tag=='CW2.Impacts':
        native=(Path(os.environ['DN_SCRIPT']).parents[2]/'Fluids/ClearwaterV2/pool.ush').read_text(encoding='utf8')
        ex.set_editor_property('code',native.replace('float2 p=Pos.xy-Origin.xy;','float2 p=(Pos.xy-Origin.xy)*6.662; p+=3.4*sin(p.yx*.104+Clock*float2(2.,-1.6)+p*.041)+1.1*cos(p*.52-Clock*2.1);'))
    if tag.endswith('HM41_Reeds'):
        ex.set_editor_property('code',"""float3 n=normalize(WaveNormal);
float3 v=normalize(ViewDir);
float3 ray=reflect(-v,n);
float b=pow(1.-saturate(dot(v,n)),3.9);
float2 p=World.xy-SpringOrigin.xy;
float rim=max(max(abs(p.x),abs(p.y)),dot(abs(p),float2(.7071,.7071)));
float glint=pow(saturate(dot(ray,normalize(float3(-.69,.18,.61)))),98.);
float meniscus=smoothstep(13.35,14.71,rim);
float fragments=.66+.34*sin(p.x*1.9+Clock*2.65+sin(2.1*p.y-Clock*3.35));
float strip=pow(saturate(1.-abs(ray.z-.539)*5.7),3.);
return float3(.62,.83,.92)*(.008+.132*b+.089*strip+.154*glint+.123*meniscus*fragments)
    +float3(.002,.016,.017)*smoothstep(.06,.91,ray.z);""")
    if tag.endswith('Foam'):
        ex.set_editor_property('code',"""float2 p=Pos.xy-Origin.xy;
float r=length(p);
float ang=atan2(p.y,p.x);
float irregular=sin(3.*ang+r*.64-T*3.)*.5+.5;
float micro=sin(2.07*p.x+sin(T*3.2+p.y*.95))+cos(p.y*3.1-T*2.9+sin(ang*9.1));
return saturate(smoothstep(10.1,14.6,r)*smoothstep(.47,1.7,micro)*(.19+.48*irregular));""")
commit(parent)
mi_path=dst+'/MI_DN_Basin'
mi=load(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset('MI_DN_Basin',dst,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
mel.set_material_instance_parent(mi,parent)
scalars={'NativeWaveScale':.087,'NativeCausticStrength':.18,'NormalSlope':.83,'CWSmooth':.06,
    'CWUpper':1.,'CWActive':1.,'CWOpenSky':0.,'CWSpacing':12.}
vectors={'NativeAbsorptionPerCm':(.023,.0071,.0079,0.),'NativeScatteringPerCm':(.00123,.00381,.0042,0.),'SpringOrigin':(0,0,0,1)}
available={str(k) for k in mel.get_scalar_parameter_names(parent)}
for k,value in scalars.items():
    if k in available:mel.set_material_instance_scalar_parameter_value(mi,k,value)
available={str(k) for k in mel.get_vector_parameter_names(parent)}
for k,value in vectors.items():
    if k in available:mel.set_material_instance_vector_parameter_value(mi,k,u.LinearColor(*value))
mel.update_material_instance(mi);save(mi)
report['water_parent']=source
def shader(key,bolt,foam):
    m=load(dst+'/M_DN_'+key);m.modify()
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('used_with_nanite',False)
    m.set_editor_property('tangent_space_normal',False)
    m.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property('refraction_method',u.RefractionMode.RM_PIXEL_NORMAL_OFFSET)
    mel.delete_all_material_expressions(m)
    pos=node(m,'WorldPosition',-1690,20,world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    lp=node(m,'TransformPosition',-1320,-270,transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
             transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    link(pos,'',lp)
    args=dict(Profile=node(m,'TextureCoordinate',-1480,-540),LocalCm=lp,WorldCm=pos,
        CameraDir=node(m,'CameraVectorWS',-1220,32),Eye=node(m,'CameraPositionWS',-1220,212),
        NormalWS=node(m,'VertexNormalWS',-1220,332),Clock=node(m,'Time',-1220,489),
        Velocity=(node(m,'VertexColor',-1480,658),'R'),IsBolt=node(m,'Constant',-1400,912,r=float(bolt)),
        IsFoam=node(m,'Constant',-1400,1060,r=float(foam)))
    hlsl=(Path(os.environ['DN_SCRIPT'])/'water.ush').read_text(encoding='utf8')
    shader=node(m,'Custom',-760,0,code=hlsl,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,desc='DN12 | T3 spring optics')
    inputs=[]
    for k in args:
        pin=u.CustomInput();pin.set_editor_property('input_name',k);inputs.append(pin)
    shader.set_editor_property('inputs',inputs)
    outputs=[]
    for k in ('OpacityOut','RoughOut','NormalOut','RefractOut','GlowOut'):
        pin=u.CustomOutput();pin.set_editor_property('output_name',k)
        pin.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3 if k in ['NormalOut','GlowOut'] else u.CustomMaterialOutputType.CMOT_FLOAT1)
        outputs.append(pin)
    shader.set_editor_property('additional_outputs',outputs)
    for k,inp in args.items():
        if isinstance(inp,tuple):link(inp[0],k,shader,inp[1])
        else:link(inp,k,shader)
    for pin,channel in [('return','BASE_COLOR'),('RoughOut','ROUGHNESS'),('RefractOut','REFRACTION'),('GlowOut','EMISSIVE_COLOR'),('NormalOut','NORMAL')]:
        prop(shader,channel,pin)
    fade=node(m,'DepthFade',-375,420,fade_distance_default=2.75)
    link(shader,'Opacity',fade,'OpacityOut')
    prop(fade,'OPACITY')
    prop(node(m,'Constant',-385,134,r=.259),'SPECULAR')
    commit(m)
for name,bolt,foam in [('Flow',0,0),('Lance',1,0),('Foam',1,1)]:shader(name,bolt,foam)
if stage=='Surface':
    mesh=load(path+'/SK_DrownedNun');slots=u.Array(u.SkeletalMaterial);changed=False
    for sl in mesh.get_editor_property('materials'):
        if 'M_DN_Spring' in str(sl.get_editor_property('imported_material_slot_name')):
            sl.set_editor_property('material_interface',mi);changed=True
        slots.append(sl)
    if not changed:raise RuntimeError('No spring surface')
    mesh.set_editor_property('materials',slots)
    save(mesh)
    bolt=load(path+'/Water/SM_DN_Lance')
    cfg=bolt.get_editor_property('nanite_settings')
    if cfg.get_editor_property('enabled'):
        cfg.set_editor_property('enabled',False);bolt.set_editor_property('nanite_settings',cfg)
    for j,sl in enumerate(bolt.get_editor_property('static_materials')):
        key=str(sl.get_editor_property('imported_material_slot_name'))
        bolt.set_material(j,load(dst+'/M_DN_'+('Foam' if 'Foam' in key or 'Core' in key else 'Lance')))
    save(bolt)
    cache=u.DrownedNunLord.prepare_nun_water(str(art/'Water/DNW2.bin'))
    if not cache:raise RuntimeError('Water DNW2 preparation failed')
    save(cache)
