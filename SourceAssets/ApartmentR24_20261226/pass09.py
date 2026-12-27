"""Consolidate trim and ceramic slots without merging indoor and outdoor visibility bounds."""
from decoration import *
def surface_master(m,name,basecolor,rough,metal,normal=None,emission=None):
    slab=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for v,pin,tag in [(basecolor,'BaseColor','BASE_COLOR'),(rough,'Roughness','ROUGHNESS'),(metal,'Metallic','METALLIC'),(normal,'Normal','NORMAL'),(emission,'EmissiveColor','EMISSIVE_COLOR')]:
        if not v:continue
        wire(v,slab,pin)
        L.connect_material_property(v,'',getattr(u.MaterialProperty,'MP_'+tag))
    L.connect_material_property(slab,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    finish(m);instance(m,'MI_A24_'+name)
def merge_materials():
    m=startmat('M_A24_WeatherTrim')
    index=node(m,'TextureCoordinate',coordinate_index=1)
    value=custom(m,"""
    float id=floor(UV.x);
    float h=saturate((P.z*.01+106.25)/360.);
    float3 c=float3(.014,.026,.042)*(.42+.53*h)*.97;
    if(id==1.) c=float3(.79,.654,.461)*.217;
    if(id==2.) c=float3(1.,.646,.32)*2.46;
    if(id==3.) c=float3(.22,.66,.86)*1.71;
    if(id==4.) c=float3(.193,.338,.116)*.084;
    if(id==5.) c=float3(.189,.623,.791)*1.37;
    if(id==6.) c=float3(1.,.051,.018)*3.91;
    return c*lerp(1.,.31,smoothstep(-.08,.12,Sun.z))*pow(clamp(E,.006,8.),.72);
    """,{'UV':index,'P':node(m,'WorldPosition'),'Sun':node(m,'SkyAtmosphereLightDirection',light_index=0),'E':node(m,'EyeAdaptationInverse')})
    surface_master(m,'WeatherTrim',rgb(m,(.041,.062,.088)),scalar(m,.32),scalar(m,.55),emission=value)
    m=startmat('M_A24_Glaze')
    idx=node(m,'TextureCoordinate',coordinate_index=1)
    uv=node(m,'TextureCoordinate')
    tile=custom(m,'return U.xy*(K.x<4.?3.6:2.3);',{'U':uv,'K':idx},2)
    detail=texture(m,spec['Wall']['normal'],tile,True)
    grain=texture(m,spec['Wall']['rough'] or spec['Grout']['rough'],tile)
    bc=custom(m,"""
    float i=floor(K.x);
    float3 c=float3(.513,.433,.338);
    if(i==1.)c=float3(.028,.057,.098);
    if(i==2.)c=float3(.278,.432,.374);
    if(i==3.)c=float3(.614,.556,.432);
    if(i==4.)c=float3(.21,.067,.022);
    if(i==5.)c=float3(.82,.276,.035);
    if(i==6.)c=float3(.046,.053,.064);
    if(i==7.)c=float3(.407,.239,.124);
    return c*clamp(.90+.32*(X.r-.5)+.14*(D.x-D.y),.6,1.4);
    """,{'K':idx,'X':grain,'D':detail})
    rough=custom(m,"""
    float i=floor(K.x);
    float r=i==0.?.46:i==1.?.34:i==2.?.24:i==3.?.79:i==4.?.54:i==5.?.48:i==6.?.34:.3;
    return clamp(r+(X.r-.5)*.15,.16,.93);
    """,{'K':idx,'X':grain},1)
    mt=custom(m,'return K.x<6.?0.:K.x<7.?.73:.88;',{'K':idx},1)
    n=custom(m,'float s=(K.x<1.?.31:K.x<4.?.11:.45);return normalize(float3(D.xy*s,D.z));',{'D':detail,'K':idx})
    surface_master(m,'Glaze',bc,rough,mt,n)
def apply(w,lookup):
    merge_materials()
    previous=read(base/'pass08/components.json')
    rows=read(base/'Unified/meshes.json')
    aliases={'Estuary':'Print','WinterGarden':'LitWinterGarden','Evening':'LitEvening','Observatory':'LitObservatory'}
    for key,row in rows.items():
        coast=row['palette']=='WeatherTrim'
        label='A24_'+('Harbor_' if coast else '')+key
        target=lookup[label];c=target.static_mesh_component
        prior=previous['actors'][label]
        m=import_part('Unified',key,row,lambda slot:material(aliases.get(slot,slot)),high=not coast)
        build=S.get_lod_build_settings(m,0)
        setp(build,distance_field_resolution_scale=0.)
        S.set_lod_build_settings(m,0,build);save(m)
        if S.get_num_uv_channels(m,0)!=2:raise RuntimeError('Lost UV1 '+label)
        target.modify();c.modify()
        c.set_static_mesh(m);c.set_collision_profile_name('NoCollision')
        setp(c,override_materials=[],cast_shadow=prior['casts'],ld_max_draw_distance=prior['distance'])
    return dict(count=len(rows),previous=sum(len(v['before']) for v in rows.values()),now=sum(len(v['roles']) for v in rows.values()))
def after_load(w):
    from readback import check
    check(w,base/'pass09')
