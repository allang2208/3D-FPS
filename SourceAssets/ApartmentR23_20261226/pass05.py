from harbor import *
from finish_lighting import cable_data
def apply(w,lookup):
    # The counter bend is static. Its initial world transform wasn't available when the
    # old cable registered. Keep the same physical socket but express it from the live
    # cable root, eliminating cross-actor initialization order.
    cable=lookup['KR_Cable_Coffee']
    c=cable.cable_component
    edge=lookup['KR_CoffeeEdgeBend'].static_mesh_component
    endpoint=edge.get_world_transform().transform_location(prop(c,'end_location'))
    cable.modify();c.modify()
    c.set_attach_end_to(None,'None')
    c.set_editor_property('end_location',c.get_world_transform().inverse_transform_location(endpoint))
    bay_shader()
    coast=read(base/'Skyline/meshes.json')
    for k,row in coast.items():
        m=import_part('Skyline',k,row)
        attach(lookup,'Harbor_'+k,m,coast=True)
    # Existing terminals and guard channels keep the original pier meshes.
    for label,a in lookup.items():
        if not (label.startswith('AP22_Bay_Arcade') or label.startswith('AP18_Terminal_') or label in ('AP18_MooredFerries','AP16_StreetFurniture')):continue
        materials_by_role(a,{'AP18_Warm':'Honey','AP18_Teal':'Azure','LightGold':'Honey','Warm':'Honey','Cyan':'Azure','AP18_Glass':'Gallery'})
    # Preserve high-quality furniture shadows, remove invisible proxy shadow submissions.
    changed=0
    for a in actors(w):
        for comp in a.get_components_by_class(u.StaticMeshComponent):
            path=package(comp.static_mesh) or ''
            if not path.startswith('/Game/Props/ApartmentR22/'):continue
            if prop(comp,'cast_shadow') and any(s in path for s in ['Ceiling','Floor_','WallBands','TVBackdrop','Lighting_','ShowerGlass','BP_WallShelf','ClearGlass','PowerHardware','Seams','BedRug','LivingRug','_AP_AC_','DeskLife','BedsideBooks']):
                comp.get_owner().modify();comp.modify();comp.set_cast_shadow(False);changed+=1
    return dict(shore_tris=sum(x['tris'] for x in coast.values()),anchor=list(endpoint.to_tuple()),shadow_trim=changed,reflection=bake(w,lookup,'A'))
def after_load(w):
    lookup={a.get_actor_label():a for a in actors(w)}
    write(base/'pass05/cables.json',cable_data(lookup))
