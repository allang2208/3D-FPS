from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA20"
src=source/"PlanA20"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20")
garden=hm+"/PlanA20"

import math,random
from collections import defaultdict
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower(): raise RuntimeError("Commandlet only")
path="/Game/GameMaps/Design/L_HedgeMaze_Subject"
relative="Content/GameMaps/Design/L_HedgeMaze_Subject.umap"
live=root/relative
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
last=sha(live)
if last!=sha(batch/"Before"/relative):
    if not (batch/"map.json").exists() or json.loads((batch/"map.json").read_text())["sha256"]!=last: raise RuntimeError("Map has a newer revision")
layout=json.loads((batch/"botanicals.json").read_text())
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
groups=defaultdict(list)
settings={
 'color_contrast':u.Vector4(.962,.978,.988,1.),
 'color_saturation':u.Vector4(.86,.90,.91,1.),
 'color_saturation_midtones':u.Vector4(.89,.95,.97,1.),
 'color_gain_shadows':u.Vector4(1.00,1.06,1.095,1.),
 'color_gamma_shadows':u.Vector4(1.065,1.078,1.095,1.),
 'color_offset_shadows':u.Vector4(.0037,.0056,.0080,0.),
 'color_gain_midtones':u.Vector4(.998,1.032,1.06,1.),
 'color_gain_highlights':u.Vector4(1.005,.995,.971,1.),
 'vignette_intensity':.16, 'film_toe':.32,'film_shoulder':.32,'film_slope':.84,
 'local_exposure_shadow_contrast_scale':.48,'indirect_lighting_intensity':1.94,
 'auto_exposure_bias':-.22
}
owner=None
ppv=None
for a in sorted(actors.get_all_level_actors(),key=lambda actor:actor.get_actor_label()):
    name=a.get_actor_label()
    if name=="HM_V20_GardenLayers": owner=a
    if name=="HM_Camp_FilmicPPV": ppv=a
    if not isinstance(a,u.StaticMeshActor): continue
    sm=a.static_mesh_component.static_mesh
    if not sm or sm.get_name() not in ("SM_HM_A19_YewPanelA","SM_HM_A19_YewPanelB"): continue
    p=a.get_actor_location()
    yaw=a.get_actor_rotation().yaw
    scale=a.get_actor_scale3d()
    radians=math.radians(yaw)
    r=random.Random("HM20"+name)
    def place(key,offset,z,width,height):
        pt=[p.x-math.sin(radians)*offset,p.y+math.cos(radians)*offset,p.z+z]
        groups[key].append(u.Transform(location=pt,rotation=u.Rotator(yaw=yaw),scale=[1.,width*scale.y,height]))
    if p.z>544. and r.random()<.62:
        place("garden_cascade"+str(r.randrange(2)),r.uniform(-31,31),320.*scale.z,r.uniform(.68,1.02),r.uniform(.7,1.0))
    if p.z<600. and r.random()<.78:
        place("garden_shelf"+str(r.randrange(2)),r.uniform(-61,61),r.uniform(144,254)*scale.z,r.uniform(.70,1.18),r.uniform(.74,1.12))
if ppv is None: raise RuntimeError("Missing garden grade")
ppv.modify()
pp=ppv.get_editor_property("settings")
for k,v in settings.items():
    pp.set_editor_property("override_"+k,True)
    pp.set_editor_property(k,v)
ppv.set_editor_property("settings",pp)
if not owner:
    owner=actors.spawn_actor_from_class(u.Actor,u.Vector())
    owner.set_actor_label("HM_V20_GardenLayers")
    if not owner.root_component: add(owner,u.SceneComponent)
    owner.root_component.set_mobility(u.ComponentMobility.STATIC)
owner.modify()
existing={c.static_mesh.get_path_name().split('.')[0]:c for c in owner.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent) if c.static_mesh}
for key,poses in groups.items():
    c=existing.get(layout[key])
    if c: c.clear_instances()
    else: c=add(owner,u.HierarchicalInstancedStaticMeshComponent)
    c.modify()
    c.set_mobility(u.ComponentMobility.STATIC)
    c.set_static_mesh(must(layout[key]))
    c.set_collision_profile_name('NoCollision')
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(False)
    for k in ('can_ever_affect_navigation','generate_overlap_events','visible_in_ray_tracing','affect_distance_field_lighting','receives_decals'):
        c.set_editor_property(k,False)
    c.set_cull_distances(4200,7800 if "cascade" in key else 5400)
    c.add_instances(poses,False,True,False)
if last!=sha(live): raise RuntimeError("Concurrent map save")
if not u.EditorLoadingAndSavingUtils.save_map(world,path): raise RuntimeError("Failed to save garden")
receipt("map",dict(map=path,sha256=sha(live),groups={k:len(v) for k,v in groups.items()},grade={k:str(v) for k,v in settings.items()}))
print("HM20 SAVED ENTRY",path,{k:len(v) for k,v in groups.items()})
