group={a.get_actor_label():a for a in actors(w)}
sky=group['AP7_Atmosphere']
clock=package(prop(sky,'animation_clock'))
ref_clock='/Game/Props/CyberpunkApartmentRebuild20261022/RefinementV21/MPC_ApartmentClock'
sea=group['BAY_Water'].static_mesh_component.get_material(0)
def label(a):return a.get_actor_label() if a else None
details=dict(clock=clock,water=package(sea),cube=package(L.get_material_instance_texture_parameter_value(sea,'BayReflection')),devices=[],lights=len(prop(sky,'lights')),movers={},storage=[])
for device in prop(sky,'devices'):
    c=prop(device,'control')
    entries=[prop(device,'station'),c]+list(prop(device,'material_actors'))
    driven=[]
    for actor in entries:
        if actor:
            for sm in actor.get_components_by_class(u.StaticMeshComponent):
                for i in range(sm.get_num_materials()):
                    mi=sm.get_material(i)
                    if mi and 'DeviceActive' in map(str,L.get_scalar_parameter_names(mi)):
                        driven.append([label(actor),package(mi)])
    details['devices'].append(dict(control=label(c),parts=list(map(label,entries)),rotors=list(map(label,prop(device,'rotors'))),rep=prop(c,'replicates'),driven=driven))
for a in actors(w):
    if a.get_class().get_name()=='ColdSteelSceneContainer':
        details['storage'].append(dict(label=label(a),id=str(prop(a,'container_id')),rep=prop(a,'replicates'),tags=list(map(str,a.tags))))
for role in ('Walk','Drive'):
    m=load('/Game/Props/ApartmentR28/Materials/M_A28_'+role)
    n=L.get_material_property_input_node(m,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    graphs=[]
    for x in L.get_material_expressions(m):
        if isinstance(x,(u.MaterialExpressionTime,u.MaterialExpressionCollectionParameter,u.MaterialExpressionAdd)) or x==n:
            graphs.append([x.get_name(),package(prop(x,'collection')),str(prop(x,'parameter_name')),[z.get_name() if z else '' for z in L.get_inputs_for_material_expression(m,x)]])
    details['movers'][role]=graphs
profiles={x['mesh'].split('.')[0]:x for x in read(project/'Content/ColdSteelData/apartment_furniture_rest.json')['furniture']}
details['seats']=[]
details['donors']={}
for a in actors(w):
    for c in a.get_components_by_class(u.StaticMeshComponent):
        ref=package(c.static_mesh)
        if not ref:continue
        if ref not in meshes and ref not in details['donors']:
            details['donors'][ref]=flags(prop(c.static_mesh,'nanite_settings'),'enabled generate_fallback explicit_tangents')
        if ref in profiles:
            row=profiles[ref]
            scales=[tx(c)[-1]]
            if isinstance(c,u.InstancedStaticMeshComponent):
                scales=[list(c.get_instance_transform(k,True).scale3d.to_tuple()) for k in range(c.get_instance_count())]
            details['seats'].append(dict(label=label(a),mesh=ref,slots=len(row['slots']),scales=scales,expected=row.get('scale',[1,1,1]),visibility=str(c.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY)),collision=str(c.get_collision_enabled())))
write(dest/'links.json',details)
report(('clock',clock,len(details['devices'])))
