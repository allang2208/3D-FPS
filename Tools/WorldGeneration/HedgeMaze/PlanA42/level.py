"""Apply the V42 kit to the fixed garden. Work only on a private map copy."""
from pathlib import Path
import unreal as u
import random,math
from collections import defaultdict
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
path='/Game/GameMaps/Design/L_HedgeMaze_Subject'
relative='Content/GameMaps/Design/L_HedgeMaze_Subject.umap'
live=root/relative
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if live.resolve().parent!=(root/'Content/GameMaps/Design').resolve() or not live.resolve().is_relative_to(root.resolve()):
    raise RuntimeError('Not a private level')
last=sha(live)
if last!=sha(batch/'Before'/relative):raise RuntimeError('Existing private edit')
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split('.')[0]!=path:raise RuntimeError(path)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
handles=u.SubobjectDataBlueprintFunctionLibrary
def add(owner,cls):
    parent=sub.k2_gather_subobject_data_for_instance(owner)[0]
    handle,message=sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent,new_class=cls))
    obj=handles.get_associated_object(handles.get_data(handle))
    if not obj:raise RuntimeError(str(message))
    return obj
kit=json.loads((batch/'meshes.json').read_text())
previous=json.loads((batch/'Before/Content/ColdSteelData/hedgemaze_catalog.json').read_bytes())['meshes']
aliases={previous[key].rsplit('/',1)[-1].split('.')[0]:key for key in ('wall_clad_a','wall_clad_b','wall_end_160')}
for letter in ('A','B'):
    aliases['SM_HM_A19_YewPanel'+letter]='wall_clad_'+letter.lower()
    aliases['SM_HM_V7_HedgePanel_320x320_'+letter]='wall_clad_'+letter.lower()
replacement={key:must(kit[key]) for key in set(aliases.values())}
tops={};counts=defaultdict(int);old=[]
for a in actors.get_all_level_actors():
    if isinstance(a,u.HedgeMazeDungeonGenerator):continue
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if not c.static_mesh:continue
        name=c.static_mesh.get_name()
        if a.get_actor_label()=='HM_V20_GardenLayers' and isinstance(c,u.InstancedStaticMeshComponent) and ('Cascade' in name or 'Shelf' in name):
            old.append(c)
        key=aliases.get(name)
        if not key:continue
        if key!='wall_end_160':
            if isinstance(c,u.InstancedStaticMeshComponent):
                poses=[c.get_instance_transform(i,True) for i in range(c.get_instance_count())]
            else:poses=[c.get_world_transform()]
            for t in poses:
                p=t.translation;scale=t.scale3d;yaw=t.rotation.rotator().yaw
                z=p.z+320.*abs(scale.z)
                cell=(round(p.x),round(p.y),round(yaw)%360)
                if z>tops.get(cell,(-10000.,))[0]:tops[cell]=(z,abs(scale.y),p.x,p.y,yaw)
        a.modify();c.modify()
        c.set_editor_property('static_mesh',replacement[key])
        c.set_editor_property('override_materials',[])
        counts[name]+=1
if not tops:raise RuntimeError('No authored hedge sections, preserving the original map')
groups=defaultdict(list)
for cell,(top,width,x,y,yaw) in sorted(tops.items()):
    if top<455. or width<.3:continue
    r=random.Random('HM42'+str(cell))
    if r.random()<.17:continue
    angle=math.radians(yaw)
    shape=2 if top<830. or width<.67 else r.choice([0,0,1,2,3])
    v=r.uniform(-25.,25.)
    anchor=[x-math.cos(angle)*21.-math.sin(angle)*v,y-math.sin(angle)*21.+math.cos(angle)*v,top-r.uniform(7.,20.)]
    groups[shape].append(u.Transform(location=anchor,rotation=u.Rotator(yaw=yaw),scale=[.92,width*r.uniform(.86,1.1),r.uniform(.81,1.03)]))
if groups:
    owner=actors.spawn_actor_from_class(u.Actor,u.Vector())
    owner.set_actor_label('HM42_Canopy')
    if not owner.root_component:add(owner,u.SceneComponent)
    owner.root_component.set_mobility(u.ComponentMobility.STATIC)
    owner.modify()
    for shape,poses in groups.items():
        c=add(owner,u.HierarchicalInstancedStaticMeshComponent);c.modify()
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(must(kit['wall_curtain_'+str(shape)]))
        c.set_collision_profile_name('NoCollision')
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_cast_shadow(True)
        for k in ('can_ever_affect_navigation','generate_overlap_events','visible_in_ray_tracing','affect_distance_field_lighting','receives_decals'):
            c.set_editor_property(k,False)
        c.set_cull_distances(7600,8600)
        c.add_instances(poses,False,True,False)
    for c in old:c.get_owner().modify();c.modify();c.clear_instances()
if sha(live)!=last:raise RuntimeError('Concurrent save')
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError('Save failed')
receipt('map',dict(path=path,sha256=sha(live),updated=dict(counts),curtains={k:len(g) for k,g in groups.items()}))
print('HM42 SAVED ENTRY',counts,len(tops),sum(map(len,groups.values())))
