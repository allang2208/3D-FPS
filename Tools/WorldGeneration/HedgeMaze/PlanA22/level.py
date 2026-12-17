from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA22"
src=source/"PlanA22"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22")
garden=hm+"/PlanA22"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA21"
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower(): raise RuntimeError("Run as commandlet")
path="/Game/GameMaps/Design/L_HedgeMaze_Subject"
relative="Content/GameMaps/Design/L_HedgeMaze_Subject.umap"
live=root/relative
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
last=sha(live)
if last!=sha(batch/"Before"/relative):
    if not (batch/"map.json").exists() or json.loads((batch/"map.json").read_text())["sha256"]!=last: raise RuntimeError("Concurrent level update")
layout=json.loads((batch/"bindings.json").read_text())
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split('.')[0]!=path: raise RuntimeError("Missing map")
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
sub=u.get_engine_subsystem(u.SubobjectDataSubsystem)
handles=u.SubobjectDataBlueprintFunctionLibrary
def add(owner,cls):
    parent=sub.k2_gather_subobject_data_for_instance(owner)[0]
    h,err=sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent,new_class=cls))
    obj=handles.get_associated_object(handles.get_data(h))
    if not obj: raise RuntimeError(str(err))
    return obj

previous=json.loads((batch/"Before/Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8-sig"))['meshes']
replace={previous[k]:must(v) for k,v in layout.items() if k in previous and previous[k]!=v}
counts={}
fallOwner=None
fogCount=0
for a in actors.get_all_level_actors():
    if a.get_actor_label()=="HM22_Windfall":fallOwner=a
    if isinstance(a,u.ExponentialHeightFog):
        a.modify()
        fc=a.get_component_by_class(u.ExponentialHeightFogComponent)
        fc.modify()
        second=fc.get_editor_property("second_fog_data")
        second.set_editor_property("fog_density",.058)
        second.set_editor_property("fog_height_falloff",1.65)
        second.set_editor_property("fog_height_offset",-12.)
        fc.set_editor_property("second_fog_data",second)
        fogCount+=1
    for comp in a.get_components_by_class(u.StaticMeshComponent):
        if not comp.static_mesh:continue
        ap=comp.static_mesh.get_path_name().split('.')[0]
        if ap not in replace: continue
        a.modify()
        comp.modify()
        comp.set_editor_property("static_mesh",replace[ap])
        # Avoid stale extra slots from the retired three-section A19 branch overlay.
        comp.set_editor_property('override_materials',[])
        counts[ap]=counts.get(ap,0)+1
if not fallOwner:
    fallOwner=actors.spawn_actor_from_class(u.Actor,u.Vector())
    fallOwner.set_actor_label("HM22_Windfall")
    if not fallOwner.root_component:add(fallOwner,u.SceneComponent)
    fallOwner.root_component.set_mobility(u.ComponentMobility.STATIC)
fallOwner.modify()
parts=list(fallOwner.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent))
if parts:
    comp=parts[0]
    comp.clear_instances()
else:comp=add(fallOwner,u.HierarchicalInstancedStaticMeshComponent)
comp.modify()
comp.set_mobility(u.ComponentMobility.STATIC)
comp.set_static_mesh(must(layout["garden_windfall"]))
comp.set_collision_profile_name('NoCollision')
comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
comp.set_cast_shadow(False)
for k in ('can_ever_affect_navigation','generate_overlap_events','visible_in_ray_tracing','affect_distance_field_lighting','receives_decals'):
    comp.set_editor_property(k,False)
comp.set_cull_distances(1850,2550)
places=[(2545,-392,227),(2636,427,229),(3530,-443,228),(3651,411,226)]
comp.add_instances([u.Transform(location=p) for p in places],False,True,False)
if last!=sha(live):raise RuntimeError("Concurrent map edit")
if not u.EditorLoadingAndSavingUtils.save_map(world,path): raise RuntimeError("Save failed")
receipt("map",dict(path=path,sha256=sha(live),bindings=counts,fall_locations=places,fogCount=fogCount))
print('HM22 saved map',counts,fogCount,len(places))
