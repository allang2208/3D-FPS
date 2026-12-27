from level import *
import runpy,sys
aa=u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
def prop(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def setp(o,**values):
    for k,v in values.items():o.set_editor_property(k,v)
def move(a,xyz=None,scale=None,rot=None):
    c=a.root_component;prev=prop(c,'mobility')
    a.modify();c.modify()
    if prev!=u.ComponentMobility.MOVABLE:c.set_mobility(u.ComponentMobility.MOVABLE)
    if xyz is not None:a.set_actor_location(u.Vector(*xyz),False,False)
    if scale is not None:a.set_actor_scale3d(u.Vector(*scale))
    if rot is not None:a.set_actor_rotation(u.Rotator(pitch=rot[0],yaw=rot[1],roll=rot[2]),False)
    if prev!=u.ComponentMobility.MOVABLE:c.set_mobility(prev)
def surface(c,i,m):
    c.get_owner().modify();c.modify();c.set_material(i,m)
def instance(parent,name,params={},vectors={}):
    path=out+'/Materials/'+name
    m=load(path) if E.does_asset_exist(path) else A.create_asset(name,out+'/Materials',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(m,parent)
    for k,v in params.items():L.set_material_instance_scalar_parameter_value(m,k,v)
    for k,v in vectors.items():L.set_material_instance_vector_parameter_value(m,k,u.LinearColor(*v,1))
    L.update_material_instance(m);save(m);return m
def startmat(name):
    path=out+'/Materials/'+name
    m=load(path) if E.does_asset_exist(path) else A.create_asset(name,out+'/Materials',u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    return m
def finish(m):
    err=list(L.recompile_material(m))
    if err:raise RuntimeError((package(m),err))
    save(m);return m
def node(m,t,**kw):
    n=L.create_material_expression(m,getattr(u,'MaterialExpression'+t))
    setp(n,**kw);return n
def wire(a,b,pin,source=''):
    key=lambda t:str(t).replace(' ','').replace('_','').lower()
    actual=next((str(k) for k in L.get_material_expression_input_names(b) if key(k)==key(pin)),pin)
    if not L.connect_material_expressions(a,source,b,actual):raise RuntimeError((pin,[str(k) for k in L.get_material_expression_input_names(b)]))
def scalar(m,x):return node(m,'Constant',r=x)
def param(m,k,x):return node(m,'ScalarParameter',parameter_name=k,default_value=x)
def rgb(m,col):return node(m,'Constant3Vector',constant=u.LinearColor(*col,1))
def custom(m,code,parts,n=3):
    shader=node(m,'Custom',code=code,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(n)))
    pins=[]
    for k in parts:
        p=u.CustomInput();setp(p,input_name=k);pins.append(p)
    setp(shader,inputs=pins)
    for k,v in parts.items():wire(v,shader,k)
    return shader
def unlit(m,em):
    b=node(m,'SubstrateUnlitBSDF');wire(em,b,'EmissiveColor');wire(rgb(m,(1,1,1)),b,'TransmittanceColor')
    L.connect_material_property(b,'',u.MaterialProperty.MP_FRONT_MATERIAL)
    L.connect_material_property(em,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)
def diffuser():
    m=startmat('M_A23_Recess')
    color=node(m,'VectorParameter',parameter_name='Hue',default_value=u.LinearColor(1,.53,.18,1))
    source=custom(m,'return C.rgb*Gain*max(0.0,Dim);',{'C':color,'Gain':param(m,'Gain',6.),'Dim':param(m,'FixtureLevel',1.)})
    unlit(m,source)
    for k,col,gain in [('Amber',(1,.52,.19),9.2),('Ice',(.19,.75,1),4.8)]:
        instance(m,'MI_A25_'+k,{'Gain':gain},{'Hue':col})
def material(role):
    p=out+'/Materials/MI_A25_'+role
    if E.does_asset_exist(p):return load(p)
    if role in ['Print','RiceShade','Arbor','Beacon','Frame','Signal','Glaze','WeatherTrim','Champagne','Jade','Forest']:
        prior_path='/Game/Props/ApartmentR24/Materials/MI_A24_'+role
        if E.does_asset_exist(prior_path):return load(prior_path)
    for stem in ('MI_A23_','M_A23_'):
        prior_path='/Game/Props/ApartmentR23/Materials/'+stem+role
        if E.does_asset_exist(prior_path):return load(prior_path)
    alias={'Black':'Graphite','Oak':'Walnut','Bronze':'Brass','Lava':'Basalt','Flax':'Linen','Chalk':'Plaster'}
    return load('/Game/Props/ApartmentR22/Materials/M_AP22_'+alias.get(role,role))
def import_part(folder,key,row,assign=material,high=False):
    name='SM_A25_'+key
    p=out+'/'+folder+'/'+name
    if E.does_asset_exist(p):return load(p)
    t=u.AssetImportTask();t.automated=True;t.replace_existing=False;t.save=False;t.destination_name=name
    t.destination_path=out+'/'+folder;t.filename=str(base/folder/row['file']);t.factory=u.FbxFactory()
    o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    o.import_mesh=True;o.import_textures=False;o.import_materials=False;o.import_animations=False
    d=o.static_mesh_import_data
    setp(d,combine_meshes=True,convert_scene=True,convert_scene_unit=True,transform_vertex_to_absolute=True,auto_generate_collision=False,generate_lightmap_u_vs=False,import_uniform_scale=1.,remove_degenerates=True,build_nanite=False)
    d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    t.options=o;A.import_asset_tasks([t]);m=load(p)
    slots=list(m.get_editor_property('static_materials'))
    for i,s in enumerate(slots):
        role=str(s.material_slot_name).split('.')[0]
        if role not in row['roles']:raise ValueError((name,role))
        s.material_interface=assign(role);slots[i]=s
    setp(m,static_materials=slots)
    build=S.get_lod_build_settings(m,0)
    setp(build,distance_field_resolution_scale=0.,use_full_precision_u_vs=True,use_high_precision_tangent_basis=True,recompute_normals=False,recompute_tangents=False)
    S.set_lod_build_settings(m,0,build)
    if high and m.get_num_triangles(0)>1600:
        ro=u.StaticMeshReductionOptions();ro.auto_compute_lod_screen_size=False
        ro.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=z) for f,z in [(1.,1.),(.55,.19),(.235,.074),(.105,.029)]]
        S.set_lods(m,ro)
    save(m);return m
def attach(lookup,k,m,loc=(0.,0.,0.),rot=None,coast=False,casts=False):
    lbl='A25_'+k
    a=lookup.get(lbl)
    if not a:
        a=aa.spawn_actor_from_class(u.StaticMeshActor,u.Vector(*loc));a.set_actor_label(lbl)
        lookup[lbl]=a;a.set_folder_path('Apartment/R25/'+('Harbor' if coast else 'Interior'))
    a.modify();a.set_actor_enable_collision(False)
    c=a.static_mesh_component;c.modify();c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(m);c.set_collision_profile_name('NoCollision')
    setp(c,override_materials=[],cast_shadow=casts,affect_distance_field_lighting=False,visible_in_ray_tracing=not coast,affect_dynamic_indirect_lighting=False,receives_decals=False)
    move(a,loc,rot=rot);c.set_mobility(u.ComponentMobility.STATIC)
    return a
def materials_by_role(a,role_map):
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if not c.static_mesh:continue
        for i,s in enumerate(c.static_mesh.get_editor_property('static_materials')):
            role=str(s.material_slot_name)
            if role in role_map:surface(c,i,material(role_map[role]))
def lights(lookup):
    return list(lookup['AP7_Atmosphere'].get_editor_property('lights'))
def commit_lights(lookup,ls):
    a=lookup['AP7_Atmosphere'];a.modify();setp(a,lights=ls)
def rect(lookup,ls,name,bind,pos,ang,wh,power,radius,kelvin,fixtures=(),shadows=False,spec=.12):
    ref=next(b for b in ls if b.get_editor_property('actor').get_actor_label()==bind)
    a=lookup.get(name)
    if not a:
        a=aa.spawn_actor_from_class(u.RectLight,u.Vector(*pos));a.set_actor_label(name);lookup[name]=a
        a.set_folder_path('Apartment/R25/Lights')
        b=u.ApartmentLightBinding();setp(b,actor=a,room_index=ref.get_editor_property('room_index'),day_factor=.21,night_factor=1.,fixtures=list(fixtures))
        ls.append(b)
    b=next(b for b in ls if b.get_editor_property('actor')==a)
    if fixtures:setp(b,fixtures=list(dict.fromkeys(list(b.get_editor_property('fixtures'))+list(fixtures))))
    c=a.get_component_by_class(u.RectLightComponent)
    a.modify();c.modify();c.set_mobility(u.ComponentMobility.MOVABLE)
    move(a,pos,rot=ang)
    setp(c,source_width=float(wh[0]),source_height=float(wh[1]),intensity_units=u.LightUnits.LUMENS,
         cast_shadows=shadows,attenuation_radius=float(radius),temperature=float(kelvin),use_temperature=True,
         specular_scale=float(spec),max_draw_distance=1950.,max_distance_fade_range=360.,
         indirect_lighting_intensity=1.,volumetric_scattering_intensity=.05)
    c.set_intensity(float(power));setp(b,base_intensity=float(power))
    c.set_visibility(True);c.set_hidden_in_game(False)
    return a
