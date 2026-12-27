"""Unified authored tower optics and stationary bay reflection. Original display/time and traffic paths stay intact."""
from kit import *
def bay_shader():
    m=startmat('M_A23_Waterfront')
    setp(m,used_with_instanced_static_meshes=True,used_with_nanite=True)
    pos=node(m,'WorldPosition');normal=node(m,'VertexNormalWS') if False else node(m,'PixelNormalWS')
    col=node(m,'VectorParameter',parameter_name='Hue',default_value=u.LinearColor(1.,.58,.23,1))
    exposure=node(m,'EyeAdaptationInverse')
    sun=node(m,'SkyAtmosphereLightDirection',light_index=0)
    # Floor-locked occupied office bays, blinds, mechanical levels and a separate lobby module.
    code="""
    float3 xyz=P*.01;
    float2 plan=xyz.xy;
    float h=xyz.z+106.25;
    float2 scale=lerp(float2(2.8,4.25),float2(3.4,5.35),Public);
    float2 cellUV=float2(abs(N.y)>abs(N.x)?plan.x:plan.y,h)/scale;
    float2 id=floor(cellUV), f=frac(cellUV);
    float2 fw=fwidth(cellUV);
    float trans=1.-smoothstep(.52,1.65,max(fw.x,fw.y));
    float2 d=min(f,1.-f),width=clamp(fw*.7,.012,.3);
    float2 edges=smoothstep(float2(.042,.106)-width,float2(.042,.106)+width,d);
    float panes=lerp(.68,edges.x*edges.y,trans);
    float suite=frac(52.982*frac(dot(floor(id/float2(4,1)),float2(.06711,.00584))));
    float seed=frac(52.982*frac(dot(id,float2(.11173,.02819))));
    float blind=lerp(.54,1.,smoothstep(.08,.32,f.y));
    float occ=(suite>.63-.3*Public?.8:.065)*(seed>.18?1.:.25);
    float ceiling=1.-smoothstep(.02,.12,abs(f.y-.76));
    float3 lit=lerp(float3(.45,.67,.93),Hue,saturate(suite*1.45))*occ*(.67+seed*.65+ceiling*.49)*blind;
    float glass=lerp(.42,.95,saturate(h/360.));
    float3 sky=float3(.021,.042,.077)*glass*(.7+.3*cos(plan.x*.023+plan.y*.028));
    float3 plate=Role<.5?Hue:Role<1.5?sky*panes+lit*panes:float3(.014,.026,.042)*glass;
    float night=lerp(.31,1.,1.-smoothstep(-.08,.12,Sun.z));
    float inv=clamp(Eye,.006,8.);
    return plate*Gain*night*pow(inv,.72);
    """
    val=custom(m,code,{'P':pos,'N':normal,'Hue':col,'Sun':sun,'Eye':exposure,'Gain':param(m,'Gain',.1),'Role':param(m,'Role',1.),'Public':param(m,'Public',0.)})
    b=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for v,pin,propname in [(rgb(m,(.041,.062,.088)),'BaseColor','BASE_COLOR'),(scalar(m,.32),'Roughness','ROUGHNESS'),(scalar(m,.55),'Metallic','METALLIC'),(val,'EmissiveColor','EMISSIVE_COLOR')]:
        wire(v,b,pin)
        L.connect_material_property(v,'',getattr(u.MaterialProperty,'MP_'+propname))
    L.connect_material_property(b,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    finish(m)
    for k,(role,tint,gain) in {
        'Glazing':(1,(1.,.62,.34),.098),'Gallery':(1,(1.,.53,.191),.235),'Dusk':(1,(1.,.61,.34),.126),
        'Steelwork':(2,(1.,1.,1.),.75),'Silver':(0,(.55,.77,1.),.176),'Honey':(0,(1.,.481,.136),.324),
        'Azure':(0,(.089,.71,1.),.371),'Vermilion':(0,(1.,.051,.018),.464)}.items():
        instance(m,'MI_A23_'+k,{'Role':float(role),'Gain':gain,'Public':1. if k=='Gallery' else 0.},{'Hue':tint})
def bake(w,lookup,rev):
    keep=set(read(base.parent/old.name/'reflection.json')['actors'])
    keep.update(n for n in lookup if n.startswith('A23_Harbor_'))
    static=[lookup[n] for n in sorted(keep) if n in lookup]
    sky=lookup['AP6_UDS_Sky'];clock=prop(sky,'Time Of Day')
    sky.set_editor_property('Time Of Day',2130.)
    path=out+'/Textures/T_A23_Bay_'+rev
    name='MI_A23_Sea_'+rev
    cube=u.ApartmentExteriorAuthoringTools.bake_city_reflection(w,static,path,u.Vector(1250,25000,-11125),2048)
    if not cube:raise RuntimeError(path)
    save(cube)
    sky.set_editor_property('Time Of Day',clock)
    c=lookup['BAY_Water'].static_mesh_component
    p=out+'/Materials/'+name
    mi=load(p) if E.does_asset_exist(p) else A.duplicate_asset(name,out+'/Materials',c.get_material(0))
    L.set_material_instance_texture_parameter_value(mi,'BayReflection',cube);L.update_material_instance(mi)
    if L.get_material_instance_texture_parameter_value(mi,'BayReflection')!=cube:raise RuntimeError('Bad reflection binding')
    save(mi);surface(c,0,mi)
    return dict(actors=len(static),time=2130,cube=package(cube),water=p,parameters=[str(x) for x in L.get_scalar_parameter_names(mi)])
