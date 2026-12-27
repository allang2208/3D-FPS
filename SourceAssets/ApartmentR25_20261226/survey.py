"""Inspect actual connected material graph and geometry at the R23 map, including nearby interactables."""
from kit import *
def inventory(w):
    labels={a.get_actor_label():a for a in actors(w)}
    defs={};env={}
    for k,a in labels.items():
        data=[]
        for c in a.get_components_by_class(u.StaticMeshComponent):
            m=c.static_mesh
            if not m:continue
            p=package(m)
            if p not in defs:
                box=m.get_bounding_box()
                defs[p]=dict(bounds=[list(t.to_tuple()) for t in (box.min,box.max)],tris=m.get_num_triangles(0))
            data.append(dict(id=compid(a,c),mesh=p,tx=tx(c),materials=get_mats(c),profile=str(c.get_collision_profile_name()),hulls=read_hulls(m),visible=not prop(c,'hidden_in_game'),casts=prop(c,'cast_shadow')))
        o,e=a.get_actor_bounds(False)
        env[k]=dict(classname=a.get_class().get_name(),origin=list(o.to_tuple()),half=list(e.to_tuple()),components=data)
    write(base/'inventory.json',dict(actors=env,meshes=defs))
    c=labels['BAY_Water'].static_mesh_component
    mi=c.get_material(0)
    master=mi
    while isinstance(master,u.MaterialInstanceConstant):master=prop(master,'parent')
    ns=L.get_material_expressions(master)
    graph={}
    for n in ns:
        key=n.get_name();info={'class':n.get_class().get_name()}
        for field in ['code','description','parameter_name','texture','mip_value_mode','const_a','const_b','r','constant']:
            value=prop(n,field)
            if value is not None:info[field]=str(value)
        try:info['links']=[x.get_name() if x else None for x in L.get_inputs_for_material_expression(master,n)]
        except Exception as e:info['error']=str(e)
        graph[key]=info
    pins={k:str(L.get_material_property_input_node(master,getattr(u.MaterialProperty,'MP_'+k))) for k in ['EMISSIVE_COLOR','BASE_COLOR','FRONT_MATERIAL','NORMAL','ROUGHNESS','WORLD_POSITION_OFFSET']}
    write(base/'water.json',dict(master=package(master),instance=package(mi),pins=pins,graph=graph,
        scalars={str(k):L.get_material_instance_scalar_parameter_value(mi,k)for k in L.get_scalar_parameter_names(mi)},blend=str(prop(master,'blend_mode'))))
    from audit import catalog
    catalog(w,base/'r24_audit.json')
    print('AP25 SCENE',len(env),len(defs),len(graph),flush=True)
