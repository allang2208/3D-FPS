"""Only the apartment water material is overridden. Duplicate the existing native graph with waves, decals, ads and impacts."""
from kit import *
def rebake(w,lookup,key):
    included=set(read(base.parent/'ApartmentR22_20261226'/'reflection.json')['actors'])
    included.update(k for k in lookup if k.startswith(('A23_Harbor_','A24_Harbor_')))
    static=[lookup[n] for n in sorted(included) if n in lookup and n!='BAY_Water']
    sky=lookup['AP6_UDS_Sky'];clock=prop(sky,'Time Of Day')
    sky.set_editor_property('Time Of Day',2130.)
    try:
        name=out+'/Textures/T_A24_Inlet_'+key
        cube=u.ApartmentExteriorAuthoringTools.bake_city_reflection(w,static,name,u.Vector(1250,25000,-11125),2048)
        if not cube:raise RuntimeError(name)
        save(cube)
        write(base/('cube_'+key+'.json'),dict(actors=[a.get_actor_label() for a in static],size=2048,origin=[1250,25000,-11125],cube=name))
        return cube
    finally:sky.set_editor_property('Time Of Day',clock)
def fork(src,key):
    name=out+'/Materials/'+key
    m=load(name) if E.does_asset_exist(name) else A.duplicate_asset(key,out+'/Materials',src)
    if package(m)!=name:raise RuntimeError(name)
    return m
def slopes():
    target=out+'/Textures/T_A24_Chop'
    if E.does_asset_exist(target):return load(target)
    t=u.AssetImportTask();t.automated=True;t.replace_existing=False;t.save=False
    t.destination_name='T_A24_Chop';t.destination_path=out+'/Textures'
    t.filename=str(base/'Sea/T_A24_Chop.tga');t.factory=u.TextureFactory()
    A.import_asset_tasks([t])
    tx=load(target)
    setp(tx,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,never_stream=False)
    save(tx);return tx
def ocean(lookup,key,sky,glint,cube=None,source='FerryWake.hlsl'):
    c=lookup['BAY_Water'].static_mesh_component
    donor=load('/Game/Props/ApartmentR23/Materials/MI_A23_Sea_F')
    master=prop(donor,'parent')
    if cube is None:cube=L.get_material_instance_texture_parameter_value(donor,'BayReflection')
    m=fork(master,'M_A24_Sea_'+key)
    for n in L.get_material_expressions(m):
        if isinstance(n,u.MaterialExpressionTextureSampleParameterCube) and str(prop(n,'parameter_name'))=='BayReflection':setp(n,texture=cube)
    original=L.get_material_property_input_node(m,u.MaterialProperty.MP_EMISSIVE_COLOR)
    native=L.get_material_property_input_node(m,u.MaterialProperty.MP_NORMAL)
    if not native or not original:raise RuntimeError('Missing native water channels')
    inputs={'P':node(m,'WorldPosition'),'Cam':node(m,'CameraPositionWS'),
        'N':native,'T':node(m,'Time'),'Bay':node(m,'TextureObjectParameter',parameter_name='PortHDR',texture=cube,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),
        'SkyEnergy':param(m,'SkyEnergy',sky),'QuayEnergy':param(m,'QuayEnergy',glint)}
    if source in ('Wind.hlsl','Tide.hlsl'):
        inputs['Slope']=node(m,'TextureObjectParameter',parameter_name='SurfaceSlope',texture=slopes(),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        # Keep both the R23 mirror layer and the animated signs below the rough lobe.
    v=custom(m,(r/source).read_text('utf8'),inputs)
    extra=node(m,'Add');wire(original,extra,'A');wire(v,extra,'B')
    if not L.connect_material_property(extra,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('Emission')
    root=L.get_material_property_input_node(m,u.MaterialProperty.MP_FRONT_MATERIAL)
    if root:wire(extra,root,'EmissiveColor')
    finish(m)
    mi=fork(donor,'MI_A24_Sea_'+key)
    L.set_material_instance_parent(mi,m)
    for field in ('BayReflection','PortHDR'):L.set_material_instance_texture_parameter_value(mi,field,cube)
    for field,value in [('SkyEnergy',sky),('QuayEnergy',glint)]:L.set_material_instance_scalar_parameter_value(mi,field,float(value))
    L.update_material_instance(mi);save(mi);surface(c,0,mi)
    return dict(cube=package(cube),sky=sky,glint=glint,master=package(m))
