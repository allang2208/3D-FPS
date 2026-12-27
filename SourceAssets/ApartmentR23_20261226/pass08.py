from finish23 import *
from finish_lighting import gain,cable_data
def glass(lookup):
    src=lookup['AP_WindowGlass'].static_mesh_component.get_material(0)
    name='M_A23_LowIron'
    p=out+'/Materials/'+name
    m=load(p) if E.does_asset_exist(p) else A.duplicate_asset(name,out+'/Materials',src)
    front=L.get_material_property_input_node(m,u.MaterialProperty.MP_FRONT_MATERIAL)
    # Low iron glass. Low-intensity blue scatter increases with the optical path.
    color=custom(m,'float g=1.-abs(dot(normalize(V),normalize(N)));float h=smoothstep(30.,433.,P.z);return float3(.027,.070,.135)*(.43+.60*h+g*.34);',{'V':node(m,'CameraVectorWS'),'N':node(m,'PixelNormalWS'),'P':node(m,'WorldPosition')})
    wire(color,front,'EmissiveColor')
    L.connect_material_property(color,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
    finish(m)
    for label in ['AP_WindowGlass','AP_BalconyPocketWall','Door_Balcony']:
        a=lookup[label]
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for i in range(c.get_num_materials()):
                if package(c.get_material(i))==package(src):surface(c,i,m)
    return package(m)
def nanite(lookup):
    saved={}
    for label in ['AP_WindowFrames','AP_WindowDrapes','AP_CurtainTracks','AP_WindowHardware','AP_Thresholds','AP_OpenPortalTrim','AP_Wall_EastPartition','AP_Wall_CorridorSouth','AP_Wall_CorridorNorth','AP_Wall_East','AP_Wall_West','AP_Facade','AP11_Tower_ApartmentInterface','AP_EntryLanding']:
        if label not in lookup:continue
        actor=lookup[label];c=actor.static_mesh_component
        src=c.static_mesh
        if not src or prop(c,'mobility')!=u.ComponentMobility.STATIC:continue
        mats=[c.get_material(i) for i in range(c.get_num_materials())]
        if any(not m or str(prop(m,'blend_mode')).find('TRANSLUCENT')>=0 or package(m).endswith('Glass') for m in mats):continue
        name='SM_A23_N_'+label
        p=out+'/Structure/'+name
        obj=load(p) if E.does_asset_exist(p) else A.duplicate_asset(name,out+'/Structure',src)
        if not obj:raise RuntimeError('Cannot stage fixed architecture')
        settings=prop(obj,'nanite_settings').copy()
        setp(settings,enabled=True,explicit_tangents=True,generate_fallback=u.NaniteGenerateFallback.ENABLED,fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES,fallback_percent_triangles=1.,fallback_relative_error=0.)
        setp(obj,nanite_settings=settings)
        if not u.PlazaInstanceTools.build_nanite_data(obj):raise RuntimeError('Nanite build '+name)
        save(obj)
        if read_hulls(obj)!=read_hulls(src):raise RuntimeError('Hulls '+label)
        prof=str(c.get_collision_profile_name());mode=c.get_collision_enabled();actor.modify();c.modify()
        c.set_static_mesh(obj)
        if str(c.get_collision_profile_name())!=prof:c.set_collision_profile_name(u.Name(prof))
        if c.get_collision_enabled()!=mode:c.set_collision_enabled(mode)
        for i,m in enumerate(mats):
            if c.get_material(i)!=m:c.set_material(i,m)
        saved[compid(actor,c)]={'original':package(src),'new':package(obj)}
    write(base/'nanite.json',saved)
    return len(saved)
def apply(w,lookup):
    SURF.update({
        'Feldspar':('Stone',(.081,.078,.079),1.16,.35,.22,.39,0),
        'Heather':('Fabric',(.057,.054,.056),.159,.9,.65,.95,0),
        'Waffle':('Linen',(.087,.084,.081),.156,.98,.66,.94,0),
        'Rope':('Carpet',(.081,.074,.066),.21,.88,.76,.98,0),
        'Canvas':('Fabric',(.074,.063,.056),.195,.88,.65,.92,0)})
    for k in ('Feldspar','Heather','Waffle','Rope','Canvas'):instance(produce(k),'MI_A23_'+k)
    for label,mapping in {
        'AP_LivingRug':{'AP_Carpet':'Rope','AP_Fabric':'Rope'},'A23_Bed3Textile':{'Weave':'Rope'},
        'BP_BedRug':{'Rug':'Rope','FogLinen':'Rope'},'AP_Floor_Living':{'AP_Oak':'Feldspar'},
        'A23_Throw':{'Plaid':'Waffle'},'AP_Living_Sofa':{'Tweed':'Heather'},
        'A23_WindowClub':{'Boucle':'Canvas','Tweed':'Heather'}
    }.items():materials_by_role(lookup[label],mapping)
    # Restore contact at the blanket's rolled lip. Keep both sofa arm and thigh clearance.
    move(lookup['A23_Throw'],(0,-.53,1.05))
    move(lookup['A23_LobbyTrim'],(0,-1.55,0))
    move(lookup['A23_TransitAccents'],(-.85,0,0))
    ls=lights(lookup)
    gain(lookup,ls,{'A23_Light_Worktop':1.21,'A23_Light_KitchenTop':1.1,'A23_Light_SofaBack':.83,'A23_Bounce_Return':.97,'A23_Light_Upper':.63,'AP_Light_Bed2':.92,'AP_Light_Master':1.07})
    commit_lights(lookup,ls)
    glass_path=glass(lookup)
    ns=nanite(lookup)
    return dict(fixed_architecture=ns,glass=glass_path)
def after_load(w):
    from readback import check
    check(w,base/'pass08')
