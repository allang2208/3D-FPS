from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA26"
src=source/"PlanA26"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26")
garden=hm+"/PlanA26"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA23"

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():raise RuntimeError("Background commandlet only")
path="/Game/GameMaps/Design/L_HedgeMaze_Subject"
relative="Content/GameMaps/Design/L_HedgeMaze_Subject.umap"
live=root/relative
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
last=sha(live)
if last!=sha(batch/"Before"/relative):
    if not (batch/"map.json").exists() or json.loads((batch/"map.json").read_text())["sha256"]!=last:raise RuntimeError("Concurrent level update")
saved=json.loads((batch/"meshes.json").read_text())
kit=json.loads((src/"kit.json").read_text())
chunks=sorted(k for k in kit if k.startswith("Entry"))
parts={k:must(saved[k]) for k in chunks}
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split(".")[0]!=path:raise RuntimeError("Missing map")
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
drift,=[a for a in actors.get_all_level_actors() if isinstance(a,u.StaticMeshActor) and a.get_actor_label()=="HM_A19_EntryDrift"]
existing={a.get_actor_label():a for a in actors.get_all_level_actors() if isinstance(a,u.StaticMeshActor) and a.get_actor_label().startswith("HM_A26_Entry")}
prior=drift.static_mesh_component.static_mesh.get_path_name()
if prior.split(".")[0] not in (hm+"/PlanA25/Meshes/SM_HM_A25_Entry",saved[chunks[0]]):raise RuntimeError(prior)
installed={}
# Each section has its own local bounds. The pieces still use the exact shared paving transform.
for i,k in enumerate(chunks):
    label="HM_A26_"+k
    obj=existing.get(label) if i else drift
    if obj is None:
        obj=actors.spawn_actor_from_class(u.StaticMeshActor,drift.get_actor_location(),drift.get_actor_rotation())
        obj.set_actor_label(label)
        obj.set_actor_transform(drift.get_actor_transform(),False,True)
        obj.set_folder_path(drift.get_folder_path())
    obj.modify()
    c=obj.static_mesh_component
    c.modify()
    c.set_editor_property("static_mesh",parts[k])
    c.set_editor_property("override_materials",[])
    c.set_collision_profile_name("NoCollision")
    c.set_cast_shadow(False)
    c.set_editor_property("visible_in_ray_tracing",False)
    c.set_editor_property("affect_distance_field_lighting",False)
    c.set_editor_property("receives_decals",False)
    c.set_editor_property("ld_max_draw_distance",3900.)
    installed[obj.get_actor_label()]=saved[k]
if sha(live)!=last:raise RuntimeError("Concurrent level update")
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError("Unable to save "+path)
receipt("map",dict(map=path,sha256=sha(live),old=prior,sections=installed,patches=sum(kit[k]["patches"] for k in chunks)))
print("HM26 SAVED",path,len(installed),"sections")
