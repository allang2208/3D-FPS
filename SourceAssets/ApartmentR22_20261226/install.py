"""Only mutate instances in the staged apartment. Do not touch shared meshes, classes or donor surfaces."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from level import *
from scope import key
guard(u)
source=read(base/'extract.json')
records=read(base/'Rooms/index.json')
kit=read(base/'imported.json')
bay=read(base/'Bay/bay.json')
baseline=read(base/'baseline.json')
if sha(host/scene)!=baseline['sha256']:raise RuntimeError('Expected recovered baseline map')
world=get_world()
aa=u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
all_actors=actors(world)
by_label={a.get_actor_label():a for a in all_actors}
matched={};used=set();strays=[];layers=[];new_bay={};func_cache={}
finishes=read(base/'finishes.json');textures={};wires={}
def calibrated(role,scale,name=None):
    parent=load(finishes[role]['path'])
    if not name and abs(scale-1)<.001:return parent
    label=name or ('MI_AP22_'+role+'_Scale'+str(round(100*scale)))
    if label not in textures:
        path=out+'/Density/'+label
        mi=load(path) if E.does_asset_exist(path) else A.create_asset(label,out+'/Density',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
        L.set_material_instance_parent(mi,parent)
        rate=1. if name else scale/finishes[role]['params'][2]
        L.set_material_instance_scalar_parameter_value(mi,'MetresToTile',rate)
        L.update_material_instance(mi)
        actual=L.get_material_instance_scalar_parameter_value(mi,'MetresToTile')
        if abs(actual-rate)>.0001:raise RuntimeError(('Density parameter',role,rate,actual,list(L.get_scalar_parameter_names(mi))))
        save(mi);textures[label]=mi
    return textures[label]
def cable(a):
    c=a.cable_component
    prop=c.get_editor_property
    length=float(prop('cable_length'));width=float(prop('cable_width'))
    sides=int(prop('num_sides'));segments=int(prop('num_segments'))
    repeat=max(1.,length/max(1.2,3.14159*width))
    a.modify();c.modify()
    # Circumference controls texel density. No solver or attachment changes.
    c.set_editor_property('num_sides',10 if width<=.65 else 12)
    c.set_editor_property('tile_material',repeat)
    c.set_material(0,calibrated('Rubber',1.,'MI_AP22_SheathedCable'))
    wires[compid(a,c)]=dict(actor=a.get_actor_label(),length=length,width=width,segments=segments,original_sides=sides,sides=int(prop('num_sides')),repeat=repeat,material=package(c.get_material(0)))
def mapped_dynamic(m):
    if not m:return False
    p=package(m)
    if p not in func_cache:
        names={str(x) for x in L.get_scalar_parameter_names(m)}
        func_cache[p]=bool(names & {'DeviceActive','FixtureLevel','ServerTimeOffset','ClockOffset','NetworkTimeOffset'} or '/RefinementV21/' in p)
    return func_cache[p]
def refit(a,c,p,name):
    row=records[name];new=load(kit[name]['path'])
    old=c.static_mesh;old_slots=len(old.get_editor_property('static_materials'))
    if len(new.get_editor_property('static_materials'))!=old_slots or old_slots!=len(row['roles']):raise RuntimeError('Inconsistent slots: '+name)
    materials=[c.get_material(i) for i in range(old_slots)]
    profile=str(c.get_collision_profile_name())
    mode=c.get_collision_enabled()
    objtype=c.get_collision_object_type()
    channels=[getattr(u.CollisionChannel,k) for k in dir(u.CollisionChannel) if k.startswith("ECC_") and k not in ('ECC_MAX','ECC_OVERLAP_ALL_DEPRECATED')]
    response={ch:c.get_collision_response_to_channel(ch) for ch in channels}
    h=read_hulls(old)
    if h!=read_hulls(new):raise RuntimeError(('Collision mismatch',name,h,read_hulls(new)))
    flags=[str(m.get_editor_property('body_setup').get_editor_property('collision_trace_flag')) for m in (old,new)]
    if flags[0]!=flags[1]:raise RuntimeError(('Trace mismatch',name))
    before=tx(c)
    a.modify();c.modify()
    try:c.set_editor_property('use_default_collision',False)
    except Exception:pass
    c.set_static_mesh(new)
    if c.static_mesh!=new:raise RuntimeError('Mesh assignment failed '+name)
    # Clear historical overrides for re-authored slots. Preserve animated screens, glass,
    # display masks, fixture dimmers, door control and simulation-specific surfaces.
    c.set_editor_property('override_materials',[])
    preserved=[]
    for i,(m,role) in enumerate(zip(materials,row['roles'])):
        if m and (row['proxy'] or role in ('Original','Collision') or mapped_dynamic(m)):
            if c.get_material(i)!=m:c.set_material(i,m)
            preserved.append(i)
        elif role in finishes:
            # Median physical span avoids over-scaling thin leaves or a flattened bed.
            factor=sorted(abs(v) for v in before[2])[1]
            if abs(factor-1.)>.001:c.set_material(i,calibrated(role,factor))
    if profile!='Custom' and str(c.get_collision_profile_name())!=profile:c.set_collision_profile_name(u.Name(profile))
    if c.get_collision_enabled()!=mode:c.set_collision_enabled(mode)
    if c.get_collision_object_type()!=objtype:c.set_collision_object_type(objtype)
    for ch,value in response.items():
        if c.get_collision_response_to_channel(ch)!=value:c.set_collision_response_to_channel(ch,value)
    if str(c.get_collision_profile_name())!=profile:raise RuntimeError(('Collision profile drift',name,profile,str(c.get_collision_profile_name())))
    current=get_mats(c)
    if not all(current):raise RuntimeError(('unresolved slot',name,current))
    matched[compid(a,c)]=dict(actor=a.get_actor_label(),component=c.get_name(),original=p,path=package(new),materials=current,prior=[package(m) for m in materials],preserved=preserved,profile=profile,hulls=h,transform=before,hidden=c.get_editor_property('hidden_in_game'))
    used.add(name)
    matched[compid(a,c)].update(mode=str(mode),object_type=str(objtype),responses={str(ch):str(val) for ch,val in response.items()})
# Preserve the far fade. Retune existing window masks only on this map.
instances={}
def tint(a,c):
    label=a.get_actor_label()
    for i in range(c.get_num_materials()):
        m=c.get_material(i)
        if m is None:continue
        n=package(m).split('/')[-1]
        if 'WindowGain' not in {str(v) for v in L.get_scalar_parameter_names(m)} and not re.search('AP19_(?:WarmBands|PearlVertical|AmberTerrace|BlueFrame|CopperArcade|QuietGlass|FarQuietGlass)',n):continue
        gain=.27 if label.startswith('BAY_Far') else .78
        if label.endswith('Landmark_0'):gain=.81
        if label.endswith('Landmark_3'):gain=.95
        if label.endswith('Landmark_1'):gain=.58
        if 'Harbor' in label:gain=.89
        name='MI_AP22_'+n+'_'+str(int(gain*100))
        dest=out+'/District/'+name
        if dest not in instances:
            mi=load(dest) if E.does_asset_exist(dest) else A.create_asset(name,out+'/District',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
            L.set_material_instance_parent(mi,m)
            L.set_material_instance_scalar_parameter_value(mi,'WindowGain',gain)
            L.update_material_instance(mi)
            if abs(L.get_material_instance_scalar_parameter_value(mi,'WindowGain')-gain)>.0001:raise RuntimeError(name)
            save(mi)
            instances[dest]=mi
        a.modify();c.modify();c.set_material(i,instances[dest])
        layers.append(dict(id=compid(a,c),actor=label,slot=i,source=package(m),target=dest,gain=gain))
for a in all_actors:
    label=a.get_actor_label()
    if isinstance(a,u.CableActor) and label.startswith(('AC_Cable_','KR_Cable_')):cable(a)
    for c in a.get_components_by_class(u.StaticMeshComponent):
        p=package(c.static_mesh)
        if not p:continue
        k=key(p)
        if k in records:refit(a,c,p,k)
        elif label.startswith(('BAY_Far','BAY_Harbor','BAY_City_','AP7_BayLandmark_')):tint(a,c)
        elif room(p):strays.append([label,p])
if strays or used!=set(records):
    write(base/'registration_issues.json',dict(strays=strays,unused=sorted(set(records)-used)))
    raise RuntimeError('Not all room sources are accounted for')
for title,row in bay.items():
    label='AP22_Bay_'+title
    if label in by_label:raise RuntimeError('Existing bay actor '+label)
    a=aa.spawn_actor_from_class(u.StaticMeshActor,u.Vector(0,0,0))
    a.set_actor_label(label);a.set_folder_path('Apartment20261022/WaterfrontR22')
    a.set_editor_property('tags',[u.Name('Apartment.R22.Waterfront')])
    a.set_actor_enable_collision(False)
    c=a.static_mesh_component
    c.set_static_mesh(load(kit[row['name']]['path']))
    c.set_collision_profile_name('NoCollision')
    for prop in ['cast_shadow','visible_in_ray_tracing','affect_distance_field_lighting','receives_decals','affect_dynamic_indirect_lighting']:c.set_editor_property(prop,False)
    new_bay[label]=dict(path=package(c.static_mesh),materials=get_mats(c),transform=tx(c),triangles=c.static_mesh.get_num_triangles(0))
if len(new_bay)!=5:raise RuntimeError('Bay geometry')
if not layers:raise RuntimeError('No day/night facade instances found')
if len(wires)!=44:raise RuntimeError(('Missing cable',len(wires)))
save_level(world)
write(base/'installed.json',dict(rooms=matched,cables=wires,layers=layers,bay=new_bay,used=sorted(used),sha256=sha(host/scene)))
print('AP22 installed',len(matched),len(used),len(layers),len(new_bay),flush=True)
