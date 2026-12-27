"""One low-frequency ground mask, evaluated only on the near-side civil surfaces."""
from tide import *
def shadow_mask():
    name='T_A28_Ground'
    dest=out+'/Textures/'+name
    if E.does_asset_exist(dest):return load(dest)
    t=u.AssetImportTask()
    setp(t,automated=True,replace_existing=False,save=False,destination_name=name,destination_path=out+'/Textures',filename=str(base/'Surface'/(name+'.tga')),factory=u.TextureFactory())
    A.import_asset_tasks([t])
    mask=load(dest);setp(mask,srgb=False,never_stream=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
    save(mask);return mask
def ground(original,kind):
    tag='MI_A28_Bank_'+kind
    if E.does_asset_exist(out+'/Materials/'+tag):return load(out+'/Materials/'+tag)
    key='M_A28_Bank_'+kind
    donor=original
    if isinstance(donor,u.MaterialInstanceConstant):donor=prop(donor,'parent')
    m=load(out+'/Materials/'+key)if E.does_asset_exist(out+'/Materials/'+key)else A.duplicate_asset(key,out+'/Materials',donor)
    setp(m,used_with_nanite=True)
    root=L.get_material_property_input_node(m,u.MaterialProperty.MP_FRONT_MATERIAL)
    initial=L.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR)
    if not initial:raise RuntimeError('No base '+kind)
    position=node(m,'WorldPosition')
    v=custom(m,'return (P.xy*.01+float2(320.,150.))/float2(640.,320.);',{'P':position},2)
    tx=node(m,'TextureSample',texture=shadow_mask(),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(v,tx,'UVs')
    light=node(m,'SkyAtmosphereLightDirection',light_index=0)
    gain=param(m,'Glow',.399)
    night=custom(m,'return 1.-smoothstep(.52,2.4,EV);',{'S':light,'EV':node(m,'EyeAdaptationInverse')},1)
    meadow=scalar(m,1. if kind=='Lawn' else 0.)
    color=custom(m,"""float2 p=P.xy*.01;
        float hue=sin(p.x*.11+p.y*.051+.61*sin(p.x*.27))*cos(p.y*.118+.45*sin(p.x*.173));
        float3 tint=lerp(float3(1.,1.,1.),float3(.75,.74,.8)+hue*float3(.152,.121,.038),Green);
        float mix0=(1.-.57*D.b)*(.963+.041*hue+.046*D.r);
        return saturate(C*mix0*tint);""",{'C':initial,'D':tx,'P':position,'Green':meadow})
    if kind=='Lawn':
        living=next(node0 for node0 in L.get_material_expressions(m) if prop(node0,'texture') and package(prop(node0,'texture')).endswith('/T_UL_Lawn_BC'))
        spread=node(m,'TextureSample',texture=prop(living,'texture'),sampler_type=prop(living,'sampler_type'))
        wire(custom(m,'return float2(.886*P.x-.46*P.y,.46*P.x+.886*P.y)*.000251;',{'P':position},2),spread,'UVs')
        color=custom(m,'return lerp(C,B.rgb*float3(.616,.718,.724)*(1.-.59*D.b),.582);',{'C':color,'B':spread,'D':tx})
    emission=custom(m,"""float3 amber=float3(.638,.352,.118)*D.r;
        float3 cold=float3(.074,.382,.456)*D.g;
        float shadow=1.-D.b*.75;
        return (amber+cold)*Night*Gain*shadow*pow(clamp(Inv,.004,.21),.86);""",{'D':tx,'Night':night,'Gain':gain,'Inv':node(m,'EyeAdaptationInverse')})
    for value,pin,propkey in [(color,'BaseColor','BASE_COLOR'),(emission,'EmissiveColor','EMISSIVE_COLOR')]:
        if root:wire(value,root,pin)
        L.connect_material_property(value,'',getattr(u.MaterialProperty,'MP_'+propkey))
    finish(m)
    return instance(m,tag,{'Glow':.31 if kind=='Lawn' else .427})
def apply_to(lookup):
    managed={};mats={}
    for name,a in lookup.items():
        if not (name.startswith(('SC09_Road_','SC09_Sidewalk_'))or name in ['NB28_Bank_11','NB28_Bank_12','NB28_Bank_13','NB28_Bank_14']):continue
        c=a.static_mesh_component
        for i in range(c.get_num_materials()):
            src=c.get_material(i)
            key={'M_UL_Lawn':'Lawn','M_NB_Asphalt':'Asphalt','M_AP18_Paving':'Pavers'}.get((package(src)or '').split('/')[-1])
            if not key:continue
            if key not in mats:mats[key]=ground(src,key)
            surface(c,i,mats[key]);managed.setdefault(name,[]).append([i,package(src),package(mats[key])])
    return managed
