from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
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
chunks=sorted(k for k in kit if k.startswith("Plot"))
parts={k:must(saved[k]) for k in chunks}
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split(".")[0]!=path:raise RuntimeError("Missing map")
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
anchor,=[a for a in actors.get_all_level_actors() if isinstance(a,u.StaticMeshActor) and a.get_actor_label()=="HM_A19_EntryDrift"]
existing={a.get_actor_label():a for a in actors.get_all_level_actors() if a.get_actor_label().startswith("HM_A29_Plot")}
installed={}
for k in chunks:
    label="HM_A29_"+k
    obj=existing.get(label)
    if obj is None:
        obj=actors.spawn_actor_from_class(u.StaticMeshActor,anchor.get_actor_location(),anchor.get_actor_rotation())
        obj.set_actor_label(label)
        obj.set_actor_transform(anchor.get_actor_transform(),False,True)
        obj.set_folder_path(anchor.get_folder_path())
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
    c.set_editor_property("ld_max_draw_distance",3400.)
    installed[label]=saved[k]
if sha(live)!=last:raise RuntimeError("Concurrent level update")
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError("Unable to save "+path)
receipt("map",dict(map=path,sha256=sha(live),beds=installed))
print("HM29 SAVED",path,len(installed),"beds")
