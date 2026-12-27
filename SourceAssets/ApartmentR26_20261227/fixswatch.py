"""Native SM6 surface. Texture coordinates and analytic derivatives share UV0. Constant per-face finish ordinal is taken from UV1."""
from kit import *
from palette import FIN
def import_texture(k):
    name='T_A26_'+('Palette' if k=='ID' else 'Contact' if k=='Contact' else 'Mill_'+k)
    path=out+'/Textures/'+name
    if E.does_asset_exist(path):return load(path)
    t=u.AssetImportTask()
    setp(t,automated=True,replace_existing=False,save=False,destination_name=name,destination_path=out+'/Textures',filename=str(base/'Swatches'/(name+'.tga')),factory=u.TextureFactory())
    A.import_asset_tasks([t])
    v=load(path)
    preset={'Contact':'TC_MASKS','BC':'TC_DEFAULT','N':'TC_NORMALMAP','ORM':'TC_MASKS','ID':'TC_VECTOR_DISPLACEMENTMAP'}[k]
    if not hasattr(u.TextureCompressionSettings,preset):
        preset=next(n for n in dir(u.TextureCompressionSettings) if n.replace('_','')==preset.replace('_',''))
    setp(v,compression_settings=getattr(u.TextureCompressionSettings,preset),srgb=k=='BC',never_stream=k=='ID')
    if k=='ID':setp(v,filter=u.TextureFilter.TF_NEAREST,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    save(v);return v
def surface_shader(textures,tag,use_id):
    name='M_A26_'+tag
    m=startmat(name)
    setp(m,tangent_space_normal=True,two_sided=tag=='Petals',used_with_nanite=True)
    uv=node(m,'TextureCoordinate',coordinate_index=0)
    idx=node(m,'TextureCoordinate',coordinate_index=1) if use_id else uv
    # Resolve finish and tile independently. Albedo is linear, all three colour channels retained.
    selector=idx if use_id else param(m,'Ordinal',0.)
    col=','.join('float3(%.7f,%.7f,%.7f)'%pair[1] for pair in FIN.values())
    idxs=','.join(str(p[0]) for p in FIN.values())
    n=len(FIN)
    info=custom(m,'static const float3 pigment[%d]={%s}; return pigment[min(%du,(uint)max(0.,floor(key.x)))];'%(n,col,n-1),{'key':selector})
    alpha=custom(m,'static const int pattern[%d]={%s}; return (pattern[min(%du,(uint)max(0.,floor(key.x)))]+.5)/16.;'%(n,idxs,n-1),{'key':selector},1)
    uval=uv if use_id else custom(m,'return UV.xy*D;',{'UV':uv,'D':param(m,'Density',4.4)},2)
    if tag=='Belt':
        uval=custom(m,'return float2(Tex.x*4.13,Tex.y*9.93+Phase*.5);',{'Tex':uv,'Phase':param(m,'DevicePhase',0.)},2)
    coords=custom(m,'float index=floor(A*16.);float2 offset=float2(fmod(index,4.),floor(index*.25));return (offset+(.03125+.9375*frac(U.xy)))*.25;',{'A':alpha,'U':uval},2)
    dx=custom(m,'return ddx(U.xy)*.234375;',{'U':uval},2)
    dy=custom(m,'return ddy(U.xy)*.234375;',{'U':uval},2)
    ch={}
    for k,st in [('BC','COLOR'),('N','NORMAL'),('ORM','MASKS')]:
        s=node(m,'TextureSampleParameter2D',parameter_name=k,texture=textures[k],sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+st),mip_value_mode=u.TextureMipValueMode.TMVM_DERIVATIVE,automatic_view_mip_bias=False)
        wire(coords,s,'UVs');wire(dx,s,'DDX(UVs)');wire(dy,s,'DDY(UVs)');ch[k]=s
    color=custom(m,'return saturate(C.rgb*Tint.rgb*Gain);',{'C':ch['BC'],'Tint':info,'Gain':param(m,'Gain',1.)})
    norm=custom(m,'return normalize(float3(N.xy*strength,N.z));',{'N':ch['N'],'strength':param(m,'Micro',1.)})
    masks=[custom(m,'return O.'+letter+';',{'O':ch['ORM']},1)for letter in 'rgb']
    if tag=='Belt':
        masks[1]=custom(m,'return clamp(R-.022*Active,.45,.94);',{'R':masks[1],'Active':param(m,'DeviceActive',0.)},1)
        color=custom(m,'float edge=abs(Tex.x-.5);float mark=smoothstep(.462,.467,edge)*(1.-smoothstep(.471,.478,edge));return lerp(C,float3(.242,.219,.145),mark);',{'Tex':uv,'C':color})
    # Material selector K comes from the same tile as BC, normal and ORM. Touch masks are baked on each object.
    field=node(m,'TextureCoordinate',coordinate_index=2) if use_id else rgb(m,(.19,.51,0.))
    density=1.13 if use_id else 1.43
    shifted=custom(m,'return float2(.893*U.x+.45*U.y,.893*U.y-.45*U.x)*F;',{'U':uval,'F':scalar(m,density)},2)
    wear=node(m,'TextureSampleParameter2D',parameter_name='Contact',texture=textures['Contact'],sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(shifted,wear,'UVs')
    if tag=='Belt':
        field=custom(m,'float x=abs(U.x-.5);return float2(.18,.89-.76*exp(-94.*(x-.207)*(x-.207)));',{'U':uv},2)
    response=custom(m,(r/'contact.hlsl').read_text('utf8'),{'K':alpha,'F':field,'W':wear,'Amount':param(m,'Polish',1.),'R':masks[1],'M':masks[2]})
    color=custom(m,'return saturate(C*FX.r+float3(.43,.433,.435)*max(0.,FX.b-O.b)*.68);',{'C':color,'FX':response,'O':ch['ORM']})
    norm=custom(m,'float w=saturate(F.x+.66-.66*F.y);float e=1.-smoothstep(.001,.031,fwidth(U.y));float n=W.r*.42*w*e;return normalize(float3(N.xy*(.81+.22*F.y)+float2(n,-n*.52),N.z));',{'N':norm,'W':wear,'F':field,'U':uval})
    masks[1]=custom(m,'return FX.g;',{'FX':response},1)
    masks[2]=custom(m,'return FX.b;',{'FX':response},1)
    slab=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for v,pin,key in [(color,'BaseColor','BASE_COLOR'),(norm,'Normal','NORMAL'),(masks[1],'Roughness','ROUGHNESS'),(masks[2],'Metallic','METALLIC'),(scalar(m,.395),'Specular','SPECULAR')]:
        wire(v,slab,pin)
        if not L.connect_material_property(v,'',getattr(u.MaterialProperty,'MP_'+key)):raise RuntimeError(key)
    L.connect_material_property(masks[0],'',u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(slab,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    finish(m)
    return m
def build():
    tex={k:import_texture(k) for k in ['BC','N','ORM','ID','Contact']}
    for mode in ['Surface','Petals','Legacy']:
        if E.does_asset_exist(out+'/Materials/MI_A26_'+mode):continue
        m=surface_shader(tex,mode,mode!='Legacy')
        instance(m,'MI_A26_'+mode)
    return {k:package(x) for k,x in tex.items()}
def specific(role):
    key='MI_A26_Wrap_'+role
    if E.does_asset_exist(out+'/Materials/'+key):return load(out+'/Materials/'+key)
    return instance(load(out+'/Materials/M_A26_Legacy'),key,{'Ordinal':float(list(FIN).index(role)),'Density':1./FIN[role][2]})
def belt(lookup):
    tex={k:import_texture(k) for k in ('ID','BC','N','ORM','Contact')}
    m=surface_shader(tex,'Belt',False)
    mi=instance(m,'MI_A26_Belt',{'Ordinal':float(list(FIN).index('Belt')),'Gain':.62})
    if not {'DeviceActive','DevicePhase'}.issubset({str(k)for k in L.get_scalar_parameter_names(mi)}):raise RuntimeError('Lost belt motion')
    surface(lookup['AP7_TrainingBelt'].static_mesh_component,0,mi)
