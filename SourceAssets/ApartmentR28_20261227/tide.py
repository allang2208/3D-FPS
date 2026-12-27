"""Shading shared by the low-rise precinct. One opaque section per spatial batch."""
from street import *
def palette():
    path=out+'/Textures/T_A28_Finishes'
    if E.does_asset_exist(path):return load(path)
    item=u.AssetImportTask()
    setp(item,automated=True,replace_existing=False,save=False,destination_name='T_A28_Finishes',destination_path=out+'/Textures',filename=str(base/'Surface/T_A28_Finishes.tga'),factory=u.TextureFactory())
    A.import_asset_tasks([item]);tex=load(path)
    setting=next(v for v in dir(u.TextureCompressionSettings) if v.replace('_','')=='TCVECTORDISPLACEMENTMAP')
    setp(tex,srgb=False,compression_settings=getattr(u.TextureCompressionSettings,setting),filter=u.TextureFilter.TF_NEAREST,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,never_stream=True)
    save(tex);return tex
def base_surface(m,values):
    slab=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for expr,label,propid in values:
        wire(expr,slab,label)
        if not L.connect_material_property(expr,'',getattr(u.MaterialProperty,'MP_'+propid)):raise ValueError(label)
    L.connect_material_property(slab,'',u.MaterialProperty.MP_FRONT_MATERIAL)
def street_shader(role,gain=1.):
    key='MI_A28_'+role
    if E.does_asset_exist(out+'/Materials/'+key):return load(out+'/Materials/'+key)
    m=startmat('M_A28_'+role)
    uv=node(m,'TextureCoordinate')
    K=node(m,'TextureCoordinate',coordinate_index=1)
    P=node(m,'TextureSample',texture=palette(),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    wire(custom(m,'return float2((floor(H.x)+.5)/64.,.5);',{'H':K},2),P,'UVs')
    lum=node(m,'ComponentMask',r=True,g=False,b=False,a=False)
    wire(P,lum,'','A')
    night=custom(m,'return 1.-smoothstep(-.035,.16,S.z);',{'S':node(m,'SkyAtmosphereLightDirection',light_index=0)},1)
    if role in ('Walk','Drive'):
        color=custom(m,'return T.rgb*T.rgb;',{'T':P})
        rough=scalar(m,.72);metal=scalar(m,0.);normal=rgb(m,(0,0,1))
        clock=load('/Game/Props/CyberpunkApartmentRebuild20261022/RefinementV21/MPC_ApartmentClock')
        shared=node(m,'Add')
        wire(node(m,'Time'),shared,'A')
        wire(node(m,'CollectionParameter',collection=clock,parameter_name='ServerTimeOffset'),shared,'B')
        pins={'V':node(m,'TextureCoordinate',coordinate_index=2),'T':shared,('K'if role=='Walk'else 'G'):node(m,'TextureCoordinate',coordinate_index=3)}
        if role=='Drive':
            pins['P']=node(m,'WorldPosition')
            rough=scalar(m,.39);metal=scalar(m,.29)
        wpo=custom(m,(r/('stroll.hlsl'if role=='Walk'else 'drive.hlsl')).read_text('utf8'),pins)
        if not L.connect_material_property(wpo,'',u.MaterialProperty.MP_WORLD_POSITION_OFFSET):raise RuntimeError('Pedestrian motion input')
    else:
        maps='/Game/Props/CyberpunkApartmentRebuild20261022/RefinementV18/Textures/T_AP18_Paving_'
        tex={}
        for suffix,fmt in [('BC','COLOR'),('N','NORMAL'),('ORM','MASKS')]:
            v=node(m,'TextureSample',texture=load(maps+suffix),sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+fmt))
            wire(uv,v,'UVs');tex[suffix]=v
        wet=node(m,'CollectionParameter',collection=load('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness')
        color=custom(m,"""float k=floor(H.y);
            float3 tint=T*T;float lum=dot(D,float3(.21,.715,.075));
            float board=smoothstep(.421,.497,abs(frac(U.y*8.)-.5));
            float timber=.91+.075*sin(U.x*3.51+U.y*171.)-.31*board;
            float v=k==0.?.71+lum*1.16:k==2.?timber:k==5.?.69+1.43*lum:.911+.33*lum;
            return saturate(tint*v*lerp(1.,.84,Wet));""",{'T':P,'D':tex['BC'],'U':uv,'H':K,'Wet':wet})
        normal=custom(m,'float k=floor(H.y);return normalize(float3(N.xy*(k==0.?.64:k==2.?.31:k==5.?.82:.092),N.z));',{'N':tex['N'],'H':K})
        rough=custom(m,'float k=floor(H.y);return clamp((k==0.?.63:k==1.?.37:k==3.?.219:k==6.?.26:.78)+.19*(X.g-.52)-.171*Wet,.16,.95);',{'X':tex['ORM'],'H':K,'Wet':wet},1)
        metal=custom(m,'return floor(H.y)==1.?.56:floor(H.y)==3.?.19:.013;',{'H':K},1)
    radiance=custom(m,"""float k=floor(H.y);float3 c=T.rgb*T.rgb;
        float window=step(.012,A);float x=(k==3.?1.1:1.);
        float fill=k==5.?.006:k==0.?.018:.027;
        return c*Night*Gain*clamp(Inv,.004,.14)*(fill+(2.*A)*window*x);""",{'T':P,'H':K,'A':lum,'Gain':param(m,'Glow',gain),'Night':night,'Inv':node(m,'EyeAdaptationInverse')})
    if role=='District':
        windows=custom(m,(r/'facade.hlsl').read_text('utf8'),{'H':K,'U':uv,'N':node(m,'PixelNormalWS'),'World':node(m,'WorldPosition'),'Tint':P},4)
        color=custom(m,"float f=floor(H.y);return f==9.?C+float3(.42,.412,.351)*V.a:f==11.?C*(1.-V.a):f==7.||f==8.?lerp(C,float3(.047,.128,.184),.84*V.a):C;",{'C':color,'H':K,'V':windows})
        rough=custom(m,"float f=floor(H.y);return (f==7.||f==8.)?lerp(.62,.276,V.a):f==9.?.57-.2*saturate(Wet):R;",{'H':K,'V':windows,'R':rough,'Wet':wet},1)
        radiance=custom(m,'return E+V.rgb*Night*Mix*pow(clamp(Inv,.004,.216),.86);',{'E':radiance,'V':windows,'Night':night,'Inv':node(m,'EyeAdaptationInverse'),'Mix':param(m,'WindowGain',.41)})
    base_surface(m,[(color,'BaseColor','BASE_COLOR'),(normal,'Normal','NORMAL'),(rough,'Roughness','ROUGHNESS'),(metal,'Metallic','METALLIC'),(radiance,'EmissiveColor','EMISSIVE_COLOR')])
    finish(m)
    return instance(m,key,{'Glow':gain})
def install(folder,lookup,gain=1.):
    rows=read(base/folder/'meshes.json');records={}
    for key,row in rows.items():
        name='A28_'+key
        role=row['role'];mat=street_shader(role,gain)
        lods=[(1.,1.),(.66,.116),(.36,.056)]if row['lods'] else []
        p=ingest(folder,base/folder/row['file'],row['name'],{role:mat},False,lods)
        if role in ('Walk','Drive'):
            setp(p,positive_bounds_extension=u.Vector(9200,1400,160),negative_bounds_extension=u.Vector(9200,1400,160))
            bs=S.get_lod_build_settings(p,0);setp(bs,use_full_precision_u_vs=True)
            S.set_lod_build_settings(p,0,bs);save(p)
        if name in lookup:
            a=lookup[name];swap(a,p)
        else:
            a=decoration(key,p,row['location'],row['limit']);lookup[name]=a
        records[name]=package(p)
    return records
