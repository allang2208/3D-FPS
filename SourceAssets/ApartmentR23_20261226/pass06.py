from harbor import *
from finish23 import *
from finish_lighting import cable_data,gain
def plate(a,role,value):
    L.set_material_instance_scalar_parameter_value(a,role,value)
def balance(tune):
    for k,g in tune.items():
        m=material(k)
        if not package(m).startswith(out+'/'):raise RuntimeError('Shared surface mutation')
        plate(m,'Gain',float(g));L.update_material_instance(m);save(m)
def pocket(lookup):
    a=lookup['AP_BalconyPocketWall'];c=a.static_mesh_component
    oldmesh=c.static_mesh
    oldbody=prop(oldmesh,'body_setup')
    glass=lookup['AP_WindowGlass'].static_mesh_component.get_material(0)
    m=import_part('Pockets','GlazedPocket',read(base/'Pockets/meshes.json')['GlazedPocket'],lambda k:glass if k=='Pane' else material(k))
    body=prop(m,'body_setup');setp(body,agg_geom=prop(oldbody,'agg_geom').copy(),collision_trace_flag=prop(oldbody,'collision_trace_flag'))
    save(m)
    a.modify();c.modify();profile=str(c.get_collision_profile_name())
    c.set_static_mesh(m);setp(c,override_materials=[],cast_shadow=False)
    if str(c.get_collision_profile_name())!=profile:c.set_collision_profile_name(u.Name(profile))
    atmos=lookup['AP7_Atmosphere'];atmos.modify();setp(atmos,windows=list(prop(atmos,'windows'))+[a])
    if read_hulls(oldmesh)!=read_hulls(m):raise RuntimeError('Door pocket simple collision')
    return read_hulls(m)
def finish_details(lookup):
    SURF['Plaid']=('Herring',(.122,.105,.072),.126,.94,.69,.93,0)
    instance(produce('Plaid'),'MI_A23_Plaid')
    for k,row in read(base/'Detail/meshes.json').items():
        attach(lookup,k,import_part('Detail',k,row,high=(k=='Throw')),casts=k=='Throw')
    # One shared authored shelf is reused on blank alcoves, retaining its original linked materials.
    source=lookup['BP_WallShelf'].static_mesh_component
    for i,(xyz,angle,size) in enumerate([((756,-307,141),-90,1.30),((608,-1000,141),0,.90),((2163,-175,144),-90,.93)]):
        sh=attach(lookup,'Archive'+str(i),source.static_mesh,xyz,(0,angle,0),casts=False)
        move(sh,scale=(size,size,size))
        for j in range(source.get_num_materials()):surface(sh.static_mesh_component,j,source.get_material(j))
    # All frame solids remain behind the clear sliding interval. Original cable and door actors remain live.
    dims=pocket(lookup)
    for label in ['A23_Cove_Living','A23_Cove_Kitchen','A23_Cove_Master','A23_Cove_Bed2','A23_Cove_Bed3']:
        a=lookup[label];materials_by_role(a,{'Black':'Slate'})
    ls=lights(lookup)
    gain(lookup,ls,{'A23_Light_Upper':.53,'A23_Light_Media':1.31,'A23_Light_Worktop':.86,'A23_Light_GymDetail':1.17,'A23_Light_SofaBack':.75,'AP_Light_Bed3':1.10})
    commit_lights(lookup,ls)
    return dims
def apply(w,lookup):
    dims=finish_details(lookup)
    m=load(out+'/Materials/M_A23_Waterfront')
    instance(m,'MI_A23_Haze',{'Gain':.41,'Role':1.,'Public':0.},{'Hue':(.72,.79,.92)})
    balance({'Glazing':.82,'Dusk':.92,'Gallery':2.05,'Honey':5.8,'Silver':1.64,'Azure':3.26,'Vermilion':3.75,'Steelwork':1.03})
    rows=read(base/'Midrise/meshes.json')
    for k,row in rows.items():attach(lookup,'Harbor_'+k,import_part('Midrise',k,row),coast=True)
    filled=0
    for label,a in lookup.items():
        if not label.startswith('EX25_BAY_'):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for i in range(c.get_num_materials()):
                if package(c.get_material(i))=='/Engine/EngineMaterials/WorldGridMaterial':
                    surface(c,i,material('Steelwork'));filled+=1
    return dict(shore_tris=sum(row['tris'] for row in rows.values()),world_grid_replaced=filled,pocket_hulls=dims,reflection=bake(w,lookup,'B'))
def after_load(w):
    write(base/'pass06/cables.json',cable_data({a.get_actor_label():a for a in actors(w)}))
