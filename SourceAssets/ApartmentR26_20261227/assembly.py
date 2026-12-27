from finishes import *
def assign(k):return material({'Estuary':'Print'}.get(k,k))
def install(lookup,folder):
    rows=read(base/folder/'meshes.json')
    names={'Vestibule':'A24_EntryTray'}
    report={}
    for k,row in rows.items():
        m=import_part(folder,k,row,assign,True)
        label=names.get(k,'A24_'+k)
        if label in lookup:
            a=lookup[label];c=a.static_mesh_component
            a.modify();c.modify()
            c.set_static_mesh(m);setp(c,override_materials=[])
            c.set_collision_profile_name('NoCollision')
        else:
            a=attach(lookup,k,m,casts=k in ('Umbrellas','Refresh','Kettles','Weights'))
            c=a.static_mesh_component
        setp(c,ld_max_draw_distance=1950. if k in ['Reading','LoungeTree','Triptych','Vestibule','Umbrellas'] else 1450.)
        report[a.get_actor_label()]=package(m)
    return report
def wrap(a,indices):
    c=a.static_mesh_component
    for idx,role in indices.items():
        if idx>=c.get_num_materials():raise ValueError((a.get_actor_label(),idx))
        surface(c,idx,specific(role))
def overlay(lookup,key,source,m,casts=False):
    parent=lookup[source];transform=parent.static_mesh_component.get_world_transform()
    a=attach(lookup,key,m,casts=casts)
    a.modify()
    c=a.static_mesh_component;c.modify()
    c.set_mobility(u.ComponentMobility.MOVABLE)
    a.set_actor_transform(transform,False,True)
    c.set_mobility(u.ComponentMobility.STATIC)
    setp(a.static_mesh_component,ld_max_draw_distance=1720.)
    return a
def replace_keep(a,m):
    c=a.static_mesh_component
    src=c.static_mesh
    profile=str(c.get_collision_profile_name());mode=c.get_collision_enabled()
    before=prop(src,'body_setup');target=prop(m,'body_setup')
    if before and target:
        setp(target,agg_geom=prop(before,'agg_geom').copy(),collision_trace_flag=prop(before,'collision_trace_flag'))
        save(m)
    if read_hulls(src)!=read_hulls(m):raise RuntimeError('Hulls '+a.get_actor_label())
    a.modify();c.modify();c.set_static_mesh(m);setp(c,override_materials=[])
    if str(c.get_collision_profile_name())!=profile:c.set_collision_profile_name(u.Name(profile))
    if mode!=c.get_collision_enabled():c.set_collision_enabled(mode)
def exchange(lookup,folder,assignments,resolver=material):
    data=read(base/folder/'meshes.json');placed={}
    for k,labels in assignments.items():
        m=import_part(folder,k,data[k],resolver,True)
        if S.get_num_uv_channels(m,0)<3:raise RuntimeError('Contact field missing '+k)
        if isinstance(labels,str):labels=[labels]
        for label in labels:
            a=lookup[label]
            replace_keep(a,m)
            placed[label]=package(m)
    return placed
