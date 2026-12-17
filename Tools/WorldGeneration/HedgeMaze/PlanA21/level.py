from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA21"
src=source/"PlanA21"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA21")
garden=hm+"/PlanA21"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA20"

import random,math
from collections import defaultdict
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower(): raise RuntimeError("Run as commandlet")
path="/Game/GameMaps/Design/L_HedgeMaze_Subject"
relative="Content/GameMaps/Design/L_HedgeMaze_Subject.umap"
live=root/relative
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
last=sha(live)
if last!=sha(batch/"Before"/relative):
    if not (batch/"map.json").exists() or json.loads((batch/"map.json").read_text())["sha256"]!=last: raise RuntimeError("Concurrent level update")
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
owner=veil=None
for a in sorted(actors.get_all_level_actors(),key=lambda actor:actor.get_actor_label()):
    name=a.get_actor_label()
    if name=="HM21_WildLayer": owner=a
    if name=="HM21_HighCloud": veil=a
    if not isinstance(a,u.StaticMeshActor): continue
    sm=a.static_mesh_component.static_mesh
    if not sm or sm.get_name() not in ("SM_HM_A19_YewPanelA","SM_HM_A19_YewPanelB"): continue
    p=a.get_actor_location()
    yaw=a.get_actor_rotation().yaw
    scale=a.get_actor_scale3d()
    radians=math.radians(yaw)
    r=random.Random("HM21"+name)
    def place(key,along,into,z,width,height):
        pt=[p.x+math.cos(radians)*into-math.sin(radians)*along,p.y+math.sin(radians)*into+math.cos(radians)*along,p.z+z]
        groups[key].append(u.Transform(location=pt,rotation=u.Rotator(yaw=yaw),scale=[1.,width*scale.y,height]))
    if p.z>540. and r.random()<.39:
        place("garden_crest"+str(r.randrange(2)),r.uniform(-38,38),7.,320.*scale.z-2,r.uniform(.73,1.0),r.uniform(.51,.98))
    elif -75.<p.z<42 and r.random()<.23:
        place("garden_climber"+str(r.randrange(2)),r.uniform(-32,32),0.,0.,r.uniform(.68,.85),r.uniform(.68,.90))
if not owner:
    owner=actors.spawn_actor_from_class(u.Actor,u.Vector())
    owner.set_actor_label("HM21_WildLayer")
    if not owner.root_component: add(owner,u.SceneComponent)
    owner.root_component.set_mobility(u.ComponentMobility.STATIC)
owner.modify()
def decoration(c):
    c.set_collision_profile_name('NoCollision')
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    for k in ('can_ever_affect_navigation','generate_overlap_events','visible_in_ray_tracing','affect_distance_field_lighting','receives_decals'):
        c.set_editor_property(k,False)
existing={c.static_mesh.get_path_name().split('.')[0]:c for c in owner.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent) if c.static_mesh}
for key,poses in groups.items():
    c=existing.get(layout[key])
    if c: c.clear_instances()
    else: c=add(owner,u.HierarchicalInstancedStaticMeshComponent)
    c.modify()
    c.set_mobility(u.ComponentMobility.STATIC)
    c.set_static_mesh(must(layout[key]))
    decoration(c)
    c.set_cast_shadow(True)
    c.set_cull_distances(3900,5400 if "crest" in key else 4600)
    c.add_instances(poses,False,True,False)
# The sheet shares the existing weather MPC and atmospheric sun/moon vectors.
# No tick, no physical interference, no reflection/capture lighting or local fog emitter.
if veil is None:
    veil=actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(21400,0,49000))
    veil.set_actor_label("HM21_HighCloud")
veil.modify()
veil.set_actor_scale3d(u.Vector(20000,20000,1))
comp=veil.static_mesh_component
comp.modify()
comp.set_editor_property("static_mesh",must("/Engine/BasicShapes/Plane"))
comp.set_material(0,must(garden+"/Materials/M_HM_A21_CloudVeil"))
comp.set_cast_shadow(False)
decoration(comp)
comp.set_editor_property("visible_in_reflection_captures",False)
comp.set_editor_property("visible_in_real_time_sky_captures",False)
comp.set_editor_property("affect_dynamic_indirect_lighting",False)
comp.set_editor_property("translucency_sort_priority",-40)
comp.set_editor_property("never_distance_cull",True)
# The generator only owns the procedural rooms. Match its high, shadow-free
# cornice bounce in the fixed entry without altering the warm lamps or exposure.
entry_lights={a.get_actor_label():a for a in actors.get_all_level_actors() if isinstance(a,u.PointLight)}
for key,loc,level,radius in [("HM21_WestRebound",(3240,-278,575),3.55,1140.),("HM21_EastRebound",(3650,324,681),2.72,1190.)]:
    a=entry_lights.get(key)
    if not a:
        a=actors.spawn_actor_from_class(u.PointLight,u.Vector(*loc),u.Rotator())
        a.set_actor_label(key)
    a.modify()
    c=a.point_light_component
    c.modify()
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_editor_property("use_inverse_squared_falloff",False)
    c.set_editor_property("intensity_units",u.LightUnits.UNITLESS)
    c.set_editor_property("light_falloff_exponent",6.8)
    c.set_editor_property("light_color",u.Color(r=168,g=198,b=225,a=255))
    c.set_editor_property("attenuation_radius",radius)
    c.set_editor_property("intensity",level)
    c.set_editor_property("max_draw_distance",4350.)
    c.set_editor_property("max_distance_fade_range",850.)
    c.set_editor_property("specular_scale",.18)
    c.set_editor_property("volumetric_scattering_intensity",0.)
    c.set_editor_property("cast_volumetric_shadow",False)
    c.set_cast_shadows(False)
if last!=sha(live):raise RuntimeError("Concurrent modification")
if not u.EditorLoadingAndSavingUtils.save_map(world,path): raise RuntimeError("Map save failed")
counts={k:len(v) for k,v in groups.items()}
receipt("map",dict(map=path,sha256=sha(live),instances=counts,sky=veil.get_actor_label()))
print("HM21 MAP SAVED",counts)
