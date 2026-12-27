"""Record the exact saved scene, compare original furniture and bindings, collect the reachable packages."""
from kit import *
from collections import Counter
import math
def cable_data(lookup):
    records={}
    for label,a in lookup.items():
        if not isinstance(a,u.CableActor):continue
        c=a.cable_component
        endpoint=c.get_attached_component()
        p=c.get_world_location()
        q=(endpoint or c).get_world_transform().transform_location(prop(c,'end_location'))
        pts=c.get_cable_particle_locations()
        records[label]=dict(source=list(p.to_tuple()),end=list(q.to_tuple()),anchor=endpoint.get_owner().get_actor_label() if endpoint else None,
            span=(q-p).length(),expected=prop(c,'cable_length'),actual=[list(pts[j].to_tuple()) for j in (0,-1)] if len(pts) else [])
    return records

def check(w,folder):
    reg=u.AssetRegistryHelpers.get_asset_registry()
    reg.scan_paths_synchronous([out,'/Game/GameMaps'],force_rescan=True)
    inv=read(base/'inventory.json')['actors']
    baseline=read(base.parent/old.name/'pass13/bindings.json')
    prev=baseline['components']
    table=project/'Content/ColdSteelData/apartment_furniture_rest.json'
    registered={row['mesh'].split('.')[0] for row in read(table)['furniture']}
    lookup={a.get_actor_label():a for a in actors(w)}
    issues=[];retained={};slots={};seats=[];dynamic=[];meshes={};pcs={};groups=Counter()
    def ensure(ok,item):
        if not ok:issues.append(item)
    for label,a in lookup.items():
        if isinstance(a,u.ColdSteelSceneContainer):
            slots[label]=str(prop(a,'container_id'))
            ensure(prop(a,'replicates') and a.actor_has_tag('ColdSteel.SceneContainer.Reclosable') and a.body.static_mesh and a.door.static_mesh,label)
        if isinstance(a,(u.ColdSteelSlidingDoor,u.ApartmentDeviceControl)):
            dynamic.append(label);ensure(prop(a,'replicates'),'Replication '+label)
        for c in a.get_components_by_class(u.StaticMeshComponent):
            m=c.static_mesh
            if not m:continue
            key=compid(a,c);path=package(m)
            if path in registered:seats.append(label)
            if key in prev:
                before=next(t for t in inv[label]['components'] if t['id']==key)
                stable=path==before['mesh'] and read_hulls(m)==before['hulls'] and str(c.get_collision_profile_name())==before['profile']
                changed=any(math.dist(old,now)>.005 for old,now in zip(before['tx'],tx(c)))
                ensure(stable and (not changed or label.startswith('A23_Harbor_Ridge')),label+': transform or collision')
                retained[key]=label
            if path.startswith(out+'/'):
                role='bay' if label.startswith('A24_Harbor_') else 'home'
                mats=get_mats(c)
                ensure(mats and all(mats) and '/Engine/EngineMaterials/WorldGridMaterial' not in mats,label+' surface')
                ensure(str(c.get_collision_profile_name())=='NoCollision' and not a.get_actor_enable_collision(),label+' collision')
                if role=='bay':ensure(not prop(c,'cast_shadow'),label+' shadow')
                if path not in meshes:
                    tri=[m.get_num_triangles(i) for i in range(S.get_lod_count(m))]
                    uv=S.get_num_uv_channels(m,0)
                    ensure(uv>0 and tri and min(tri)>0,'Geometry '+label)
                    meshes[path]=dict(triangles=tri,uv=uv,field=prop(S.get_lod_build_settings(m,0),'distance_field_resolution_scale'),slots=len(mats))
                groups[role]+=meshes[path]['triangles'][0]
                pcs[label]=dict(mesh=path,materials=mats,transform=tx(c),casts=prop(c,'cast_shadow'),distance=prop(c,'ld_max_draw_distance'),group=role)
    ensure(set(prev)==set(retained),'Retained R23 components '+str(set(prev)-set(retained)))
    ensure(slots==baseline['storage'],'Storage IDs')
    ensure(sorted(seats)==sorted(baseline['rest']),'Seats')
    ensure(len(dynamic)==13,'Doors and controls')
    control=lookup['AP7_Atmosphere']
    ensure(len(prop(control,'devices'))==6 and all(prop(d,'station') and prop(d,'control') for d in prop(control,'devices')),'Devices')
    ensure(prop(control,'animation_clock') is not None,'Clock')
    ensure(all(prop(row,'actor') and prop(row,'fixtures') and all(prop(row,'fixtures')) for row in lights(lookup)),'Light groups')
    cables=cable_data(lookup)
    ensure(len(cables)==44 and all(math.dist(r['end'],baseline['cables'][k]['end'])<.1 for k,r in cables.items()),'Cable endpoints')
    ensure(abs(prop(lookup['AP6_UDS_Sky'],'Time Of Day')-900.)<.1,'Startup time')
    spawn=next(a['position'] for a in read(project/'Work/ApartmentR22_20261226/inventory.json')['actors'] if a['label']=='PlayerStart_Apartment')
    ensure(math.dist(list(lookup['PlayerStart_Apartment'].get_actor_location().to_tuple()),spawn)<.1,'Player start')
    wm=lookup['BAY_Water'].static_mesh_component.get_material(0)
    refs=[package(L.get_material_instance_texture_parameter_value(wm,p)) for p in ['BayReflection','PortHDR']]
    ensure(refs[0]==refs[1] and refs[0].startswith(out+'/Textures/'),'Bay cube')
    extra_lights=[l for l in lookup if l.startswith('A24_') and lookup[l].get_component_by_class(u.LightComponent)]
    stats=dict(sha=sha(host/scene),seat_table=sha(table),original=len(retained),seats=len(seats),containers=len(slots),doors_and_controls=len(dynamic),
        cables=len(cables),lights=len(lights(lookup)),new_lights=extra_lights,mesh_count=len(meshes),triangles=dict(groups),
        sections=sum(len(v['materials'])for v in pcs.values()),lods=sum(len(row['triangles'])>1 for row in meshes.values()),water=package(wm),cube=refs[0],issues=issues,game_run=False)
    deps=resolve()
    write(folder/'dependencies.json',deps)
    write(folder/'components.json',dict(meshes=meshes,actors=pcs,existing=retained,dynamic=dynamic,seats=seats))
    stats.update(missing=deps['missing'],dependencies=deps['count'])
    write(folder/'checked.json',stats)
    print('AP24 READBACK',stats,flush=True)
