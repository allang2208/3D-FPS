"""Read-only check of reopened production candidate. No gameplay or world mutation."""
from level import *
from finish_lighting import cable_data
import math,collections
def check(w,folder):
    reg=u.AssetRegistryHelpers.get_asset_registry()
    reg.scan_paths_synchronous([out,'/Game/GameMaps'],force_rescan=True)
    original=read(base.parent/old.name/'installed.json')['rooms']
    original_ids=read(base.parent/old.name/'storage_registry.json')
    nanite=read(base/'nanite.json') if (base/'nanite.json').exists() else {}
    seats=read(base/'RestR23.json')
    tailored=read(folder/'tailored.json') if (folder/'tailored.json').is_file() else {}
    lookup={a.get_actor_label():a for a in actors(w)}
    issues=[];stats={};found=set();storage={};dynamic=[];lods={};chairs=[];static_count=0;shadow=0;deck=[];rooms={}
    def ensure(ok,detail):
        if not ok:issues.append(detail)
    profiles={row['mesh'].split('.')[0]:row for row in seats['furniture']}
    def same(x,y,tol=.001):return len(x)==len(y) and all(abs(a-b)<tol for a,b in zip(x,y))
    for a in actors(w):
        label=a.get_actor_label()
        if isinstance(a,u.ColdSteelSceneContainer):
            storage[label]=str(a.get_editor_property('container_id'))
            ensure(a.get_editor_property('replicates') and a.actor_has_tag('ColdSteel.SceneContainer.Reclosable') and a.body.static_mesh and a.door.static_mesh,'Storage '+label)
        if isinstance(a,(u.ColdSteelSlidingDoor,u.ApartmentDeviceControl)):
            dynamic.append(label)
            ensure(a.get_editor_property('replicates'),'Replication '+label)
        for c in a.get_components_by_class(u.StaticMeshComponent):
            m=c.static_mesh
            if not m:continue
            uid=compid(a,c);p=package(m)
            if uid in original:
                found.add(uid);orig=original[uid]
                moved=label in ('AP_Living_TV','AP13_TVDisplay','AP_LivingRug','AP_Living_Magazines','AP_Living_Tray','AP_Living_CoffeeTable') or label.startswith('AP12_Fixture')
                if not moved:
                    xyz,q,s=tx(c);x0,q0,s0=orig['transform']
                    ensure(same(xyz,x0) and same(s,s0) and (same(q,q0) or same(q,[-x for x in q0])),'Moved '+uid)
                ensure(str(c.get_collision_profile_name())==orig['profile'],'Collision '+uid)
                ensure(str(c.get_collision_enabled())==orig['mode'],'Trace '+uid)
                ensure(bool(c.get_editor_property('hidden_in_game'))==orig['hidden'],'Visibility '+uid)
                if label not in ('AP_Living_Sofa','AP_Living_CoffeeTable'):ensure(read_hulls(m)==orig['hulls'],'Hulls '+uid)
                if uid in nanite:
                    pair=nanite[uid]
                    ensure(pair['original']==orig['path'] and p==pair['new'] and m.get_editor_property('nanite_settings').get_editor_property('enabled'),'Fixed shell '+uid)
                elif label in tailored:ensure(p==tailored[label],'Tailoring '+uid)
                elif label not in ('AP_Living_Sofa','AP_Living_CoffeeTable','AP_BalconyPocketWall'):ensure(p==orig['path'],'Mesh '+uid)
            if uid in original or p.startswith(out+'/'):
                mats=get_mats(c)
                ensure(mats and all(mats) and '/Engine/EngineMaterials/WorldGridMaterial' not in mats,'Surface '+uid)
                static_count+=1
                shadow+=int(c.get_editor_property('cast_shadow'))
                rooms[uid]=dict(label=label,mesh=p,transform=tx(c),mats=mats,profile=str(c.get_collision_profile_name()))
                if p.startswith(out+'/') and p not in lods:
                    size=[m.get_num_triangles(i) for i in range(S.get_lod_count(m))]
                    uv=S.get_num_uv_channels(m,0)
                    lods[p]=dict(triangles=size,uv=uv)
                    ensure(uv>=1 and all(size) and bool(size),'Topology '+p)
            if p in profiles:
                chairs.append(label)
                ensure(same(tx(c)[2],profiles[p].get('scale',[1.,1.,1.]),.02),'Rest scale '+uid)
            if label.startswith('A23_Harbor_'):
                deck.append(label)
                ensure(not c.get_editor_property('cast_shadow') and str(c.get_collision_profile_name())=='NoCollision','Decorative coast flags '+label)
    ensure(found==set(original),'R22 component inventory '+str(sorted(set(original)-found)))
    ensure(storage==original_ids,'Container identity')
    ensure(len(dynamic)==13,'Door and device endpoints')
    ensure({'AP_Bed2_Bed','AP_Bed3_Bed','AP_Living_Sofa','A23_WindowClub','AP_Gym_Bench'}.issubset(chairs),'Rest registrations')
    if tailored:
        ensure({k for k in tailored if 'Chair' in k}.issubset(chairs) and len(chairs)==14,'Shell chair rest registration')
        ensure(all(package(lookup[k].static_mesh_component.static_mesh)==path for k,path in tailored.items()),'Installed furniture')
    expected=read(project/'Work'/old.name/'inventory.json')
    ensure(same(list(lookup['PlayerStart_Apartment'].get_actor_location().to_tuple()),next(x['position'] for x in expected['actors'] if x['label']=='PlayerStart_Apartment')),'PlayerStart')
    ambience=lookup['AP7_Atmosphere']
    devices=ambience.get_editor_property('devices')
    ensure(len(devices)==6 and all(b.get_editor_property('control') and b.get_editor_property('station') for b in devices),'Device bindings')
    ensure(ambience.get_editor_property('animation_clock') is not None,'Clock')
    bindings=ambience.get_editor_property('lights')
    for b in bindings:
        owner=b.get_editor_property('actor');fixtures=b.get_editor_property('fixtures')
        ensure(bool(owner and fixtures and all(fixtures)),'Light '+(owner.get_actor_label() if owner else 'missing'))
        ensure(int(b.get_editor_property('room_index'))<len(ambience.get_editor_property('rooms')),'Room index')
    cables=cable_data(lookup)
    ensure(len(cables)==44,'Cable count')
    for label,row in cables.items():
        ensure(row['span']<=row['expected']+1.,'Cable excess '+label)
        if row['actual']:ensure(math.dist(row['actual'][1],row['end'])<2.,'Cable endpoint '+label)
    wm=lookup['BAY_Water'].static_mesh_component.get_material(0)
    cube=package(L.get_material_instance_texture_parameter_value(wm,'BayReflection'))
    ensure(cube and cube.startswith(out+'/Textures/T_A23_Bay_'),'Water cube')
    ensure(abs(lookup['AP6_UDS_Sky'].get_editor_property('Time Of Day')-900.)<.1,'Unrequested time change')
    deps=resolve();ensure(not deps['missing'],'Unresolved dependencies')
    write(folder/'dependencies.json',deps)
    write(folder/'bindings.json',dict(components=rooms,cables=cables,storage=storage,rest=chairs,coast=deck,lods=lods))
    stats.update(sha=sha(host/scene),reused_components=len(found),static=static_count,casters=shadow,new_meshes=len(lods),coast=len(deck),
        storage=len(storage),seats=len(chairs),doors_and_controls=len(dynamic),lights=len(bindings),cables=len(cables),reflection=cube,
        dependencies=deps['count'],missing=deps['missing'],issues=issues,game_run=False)
    write(folder/'checked.json',stats)
    print('AP23 READBACK',stats,flush=True)
    return stats
