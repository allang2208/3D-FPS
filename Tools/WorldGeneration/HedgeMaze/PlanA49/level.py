"""Fit the V48 refinement to the solved V46 fixed walls in the private fixed garden."""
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

# Refuse to save an incomplete set, including the material and collision flags.
sm_editor=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
loaded={}
for key,path_data in kit.items():
    sm=must(path_data)
    kind='LivingLeaf' if '_leaf_' in key else 'ContinuousYew'
    if sm.get_material(0).get_name()!='M_HM_A49_'+kind:raise RuntimeError('Surface '+key)
    count=sm_editor.get_lod_count(sm)
    if count!=(4 if '_leaf_' in key else 1):raise RuntimeError('LOD '+key)
    loaded[key]=count
if len(loaded)!=16:raise RuntimeError('Incomplete plant set')
must(out+'/Textures/T_HM_A49_Cover')
owner=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='HM46_FixedHedges')
owner.modify()
groups=defaultdict(list);old=[];columns=[]
for c in owner.get_components_by_class(u.InstancedStaticMeshComponent):
    if not c.static_mesh:continue
    name=c.static_mesh.get_name()
    if name.startswith('SM_HM_A46_Spray'):
        old.append(c)
    elif name=='SM_HM_A46_Run':
        old.append(c)
        for i in range(c.get_instance_count()):
            t=c.get_instance_transform(i,True);p=t.translation
            angle=t.rotation.rotator().yaw
            u1,v1=math.cos(math.radians(angle)),math.sin(math.radians(angle))
            line=(round(angle,1),round(p.x*u1+p.y*v1,1),round(p.z))
            dist=round(-p.x*v1+p.y*u1,1)
            columns.append((line,dist,i,t))
if not columns:raise RuntimeError('No authored walls')
last_kind=-1
for line,dist,i,t in sorted(columns):
    width=320.*abs(t.scale3d.y)
    local=random.Random('HM49'+str((line,dist)))
    styles=[6,7] if width<185. else list(range(6))
    style=local.choice([s for s in styles if s!=last_kind])
    last_kind=style
    adj=width/(112. if style>5 else 320.)
    groups['wall49_body_'+str(style)].append(u.Transform(location=t.translation,rotation=t.rotation.rotator(),scale=(1.,adj,t.scale3d.z)))
    if width>42.:
        groups['wall49_leaf_'+str(style)].append(u.Transform(location=t.translation,rotation=t.rotation.rotator(),scale=(1.,adj,t.scale3d.z)))
for c in old:
    c.modify()
    c.clear_instances()
    c.set_editor_property("static_mesh",None)
for key,poses in groups.items():
    c=add(owner,u.HierarchicalInstancedStaticMeshComponent);c.modify()
    c.set_mobility(u.ComponentMobility.STATIC)
    c.set_static_mesh(must(kit[key]))
    c.set_collision_profile_name('NoCollision')
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(False)
    for k in ('can_ever_affect_navigation','generate_overlap_events','visible_in_ray_tracing','affect_distance_field_lighting','receives_decals'):
        c.set_editor_property(k,False)
    end=3100 if '_leaf_' in key else 20700
    c.set_cull_distances(0,end)
    c.add_instances(poses,False,True,False)
if sha(live)!=last:raise RuntimeError('Concurrent save')
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError('Save failed')

receipt('map',dict(path=path,sha256=sha(live),before=len(columns),reloaded=loaded,groups={k:len(v) for k,v in groups.items()}))
print('HM49 SAVED MAP',len(columns),{k:len(v) for k,v in groups.items()})
