from kit import *
def printstock():
    name='T_A26_Imprints'
    path=out+'/Textures/'+name
    if not E.does_asset_exist(path):
        t=u.AssetImportTask()
        setp(t,automated=True,replace_existing=False,save=False,destination_name=name,destination_path=out+'/Textures',filename=str(base/'Swatches'/(name+'.png')),factory=u.TextureFactory())
        A.import_asset_tasks([t])
        img=load(path)
        setp(img,compression_settings=u.TextureCompressionSettings.TC_DEFAULT,srgb=True,never_stream=False)
        save(img)
    m=startmat('M_A26_WashLabels')
    uv=node(m,'TextureCoordinate')
    label=node(m,'TextureSample',texture=load(path),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR);wire(uv,label,'UVs')
    dust=node(m,'TextureSample',texture=load(out+'/Textures/T_A26_Contact'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    coords=custom(m,'return U*5.37;',{'U':uv},2);wire(coords,dust,'UVs')
    n=node(m,'TextureSample',texture=load(out+'/Textures/T_A26_Mill_N'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(custom(m,'return float2(.26,.51)+frac(U*2.1)*.226;',{'U':uv},2),n,'UVs')
    color=custom(m,'float2 f=abs(frac(U*4.)-.5);float edge=smoothstep(.37,.48,max(f.x,f.y));float lift=edge*smoothstep(.53,.83,S.b)*.56+S.r*.1;return lerp(B*(.77+.24*S.g),float3(.754,.737,.635),lift);',{'U':uv,'S':dust,'B':label})
    rough=custom(m,'return .51+.19*D.g+.065*D.b;',{'D':dust},1)
    slab=node(m,'SubstrateShadingModels',shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for v,pin,key in [(color,'BaseColor','BASE_COLOR'),(n,'Normal','NORMAL'),(rough,'Roughness','ROUGHNESS'),(scalar(m,0.),'Metallic','METALLIC')]:
        wire(v,slab,pin);L.connect_material_property(v,'',getattr(u.MaterialProperty,'MP_'+key))
    L.connect_material_property(slab,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    finish(m)
    return instance(m,'MI_A26_Imprint')
