"""Independent load of the staged .umap. Check actual component assignments and runtime lookups without starting play."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from level import *
from scope import key
guard(u)
w=get_world()
expected=read(base/'installed.json')
reflection=read(base/'reflection.json')
source=read(work/'inventory.json')
stock=read(base/'extract.json')
original={a['obj']+'.'+c['id']:(a,c) for a in source['actors'] for c in a['comps']}
rooms=expected['rooms'];cables=expected['cables']
kit=read(base/'imported.json')
meshpaths={item['path'] for item in stock.values()}
required={k for k,(a,c) in original.items() if c['mesh'] in meshpaths}
required_cables={a['obj']+'.'+name for a in source['actors'] for name,t in a['other_geometry'] if t=='CableComponent'}
errors=[]
def ensure(ok,*msg):
    if not ok:errors.append(list(msg))
def same(a,b):
    return len(a)==len(b) and all(abs(n-m)<.001 for n,m in zip(a,b))
def match(t,r):
    return same(t[0],r[0]) and (same(t[1],r[1]) or same(t[1],[-x for x in r[1]])) and same(t[2],r[2])
seen=set();seenw=set();seenbay=set();visited=set();verified_mats=set();present={};lods={};seats={};ids=set();lights=[]
profile=read(base/'seats.json')['new']
registered={p.split('.')[0]:v for p,v in profile.items()}
aa=actors(w)
by_label={a.get_actor_label():a for a in aa}
bya={a.get_name():a for a in aa}
storage_names={a['label'] for a in source['actors'] if a['class']=='ColdSteelSceneContainer'}
registry={x['actor']:x['id'] for x in read(r.parent/'CyberpunkApartmentRebuild20261022/RefinementV21/map-audit.json')['containers']}
ensure(set(registry)==storage_names,'pre-upgrade container roster mismatch')
storage={}
for actor in source['actors']:
    obj=bya.get(actor['obj'])
    ensure(bool(obj),'missing_original_actor',actor['label'])
    if obj and actor['class']=='PlayerStart':ensure(same(list(obj.get_actor_location().to_tuple()),actor['position']),'spawn changed')
for a in aa:
    label=a.get_actor_label()
    if isinstance(a,u.ColdSteelSceneContainer):
        ident=str(a.get_editor_property('container_id'))
        ensure(bool(ident) and ident not in ids and a.get_editor_property('replicates') and a.body.static_mesh and a.door.static_mesh,'container',label)
        ids.add(ident)
        storage[label]=ident
        ensure(a.actor_has_tag('ColdSteel.SceneContainer.Reclosable'),'container closure tag',label)
    if isinstance(a,(u.ColdSteelSlidingDoor,u.ApartmentDeviceControl)):ensure(a.get_editor_property('replicates'),'replicates',label)
    if isinstance(a,u.ApartmentAtmosphere):
        ensure(a.get_editor_property('animation_clock') is not None,'clock')
        for b in a.get_editor_property('devices'):ensure(b.get_editor_property('station') and b.get_editor_property('control'),'device_binding')
        for binding in a.get_editor_property('lights'):
            ll=binding.get_editor_property('actor')
            ff=binding.get_editor_property('fixtures')
            ensure(bool(ll and ff and all(ff)),'fixture')
            if ll:lights.append(ll.get_actor_label())
    if isinstance(a,u.CableActor):
        c=a.cable_component;uid=compid(a,c);seenw.add(uid)
        item=cables.get(uid)
        if item:
            prop=c.get_editor_property
            ensure(package(c.get_material(0))==item['material'] and prop('num_sides')==item['sides'] and prop('num_segments')==item['segments'] and abs(prop('tile_material')-item['repeat'])<.0001 and prop('attach_start') and prop('attach_end'),'cable',uid)
    for c in a.get_components_by_class(u.StaticMeshComponent):
        m=c.static_mesh
        if not m:continue
        p=package(m);uid=compid(a,c)
        present[uid]=c
        if uid in required:
            seen.add(uid)
            row=rooms[uid];old=original[uid][1];k=key(old['mesh'])
            ensure(p==kit[k]['path']==row['path'],'binding',uid,p)
            ensure(match(tx(c),old['t']),'placement',uid)
            ensure(str(c.get_collision_profile_name())==old['profile'] and read_hulls(m)==row['hulls'],'collision',uid)
            ensure(str(c.get_collision_enabled())==row['mode'] and str(c.get_collision_object_type())==row['object_type'],'collision mode',uid)
            responses={str(getattr(u.CollisionChannel,k)):str(c.get_collision_response_to_channel(getattr(u.CollisionChannel,k))) for k in dir(u.CollisionChannel) if k.startswith('ECC_') and k not in ('ECC_MAX','ECC_OVERLAP_ALL_DEPRECATED')}
            ensure(bool(responses) and responses==row['responses'],'channel responses',uid)
            ensure(bool(c.get_editor_property('hidden_in_game'))==old['hidden'],'visibility',uid)
            mats=get_mats(c)
            ensure(mats==row['materials'] and all(mats),'material array',uid,mats)
            ensure(all(mats[i]==old['mats'][i] for i in row['preserved']),'functional slot',uid)
            if p in registered:seats[label]=p
            verified_mats.update(mats)
            if p not in visited:
                visited.add(p)
                uv=S.get_num_uv_channels(m,0)
                lods[p]=[m.get_num_triangles(i) for i in range(S.get_lod_count(m))]
                ensure(uv>0 and lods[p]==kit[k]['lods'] and all(lods[p]),'UV or LOD',p)
        elif label in expected['bay']:
            seenbay.add(label)
            row=expected['bay'][label]
            ensure(p==row['path'] and get_mats(c)==row['materials'] and match(tx(c),row['transform']) and not c.get_editor_property('cast_shadow') and str(c.get_collision_profile_name())=='NoCollision','bay',label)
        elif uid in original:
            ensure(p==original[uid][1]['mesh'],'other mesh changed',uid)
        elif p.startswith(out):ensure(False,'unexpected mesh',uid)
for row in expected['layers']:
    c=present.get(row['id'])
    ensure(c and package(c.get_material(row['slot']))==row['target'],'windows',row['id'])
ensure(required==seen==set(rooms),'static coverage',len(required),len(seen))
ensure(set(kit)==set(expected['used'])|{v['path'].split('/')[-1] for v in expected['bay'].values()},'kit coverage')
ensure(required_cables==seenw==set(cables),'cable coverage',len(required_cables),len(seenw))
ensure(set(expected['bay'])==seenbay,'waterfront coverage')
ensure(set(seats.values())==set(registered),'seat coverage',sorted(set(registered)-set(seats.values())))
ensure(len(ids)==len(storage_names) and storage==registry,'container identity',sorted(set(storage.items())^set(registry.items())))
water=by_label['BAY_Water'].static_mesh_component.get_material(0)
ensure(package(water)==reflection['material'] and package(L.get_material_instance_texture_parameter_value(water,'BayReflection'))==reflection['texture'],'water')
clips=read(project/'Content/ColdSteelData/player_body.json')['clips']
rest={k:v for k,v in clips.items() if k.startswith('Rest.Apartment')}
for k,v in rest.items():ensure(E.does_asset_exist(v),'clip',k,v)
ensure(len(rest)>=6,'rest clips',len(rest))
for name in ('S_Door_Open','S_Door_Close'):ensure(E.does_asset_exist('/Game/Audio/Interactions/DoorAudio20261004/'+name),'door audio',name)
checks={}
for k,item in read(base/'finishes.json').items():
    m=load(item['path'])
    fields={p:bool(L.get_material_property_input_node(m,getattr(u.MaterialProperty,'MP_'+p))) for p in ['BASE_COLOR','NORMAL','ROUGHNESS','METALLIC','FRONT_MATERIAL']}
    checks[k]=fields
    ensure(all(fields.values()),'surface',k)
deps=resolve()
write(base/'dependency_final.json',deps)
write(base/'verified_lods.json',lods)
doc=dict(map_sha256=sha(host/scene),components=len(seen),cables=len(seenw),meshes=len(visited),bay=len(seenbay),facade_slots=len(expected['layers']),containers=len(ids),lights=len(lights),seats=seats,materials=checks,clips=len(rest),packages=deps['count'],missing=deps['missing'],errors=errors,game_run=False,complete=not errors and not deps['missing'])
write(base/'verified.json',doc)
write(base/'storage_registry.json',storage)
print('AP22 readback',len(seen),len(seenw),len(visited),len(errors),len(deps['missing']))
if not doc['complete']:raise RuntimeError(str(errors[:4])+str(deps['missing'][:4]))
