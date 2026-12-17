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
info=json.loads((batch/"water.json").read_text())
font=must(info["font"])
old=must(info["source"])
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split(".")[0]!=path:raise RuntimeError("Missing map")
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
installed=[]
for actor in actors.get_all_level_actors():
    if not isinstance(actor,u.StaticMeshActor):continue
    c=actor.static_mesh_component
    if c.static_mesh not in [old,font]:continue
    actor.modify()
    c.modify()
    c.set_editor_property("static_mesh",font)
    overrides=list(c.get_editor_property("override_materials"))
    if len(overrides)>info["slot"]:
        overrides[info["slot"]]=None
        c.set_editor_property("override_materials",overrides)
    installed.append(actor.get_actor_label())
if not installed:raise RuntimeError("No entrance font in maze")
if sha(live)!=last:raise RuntimeError("Concurrent level update")
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError("Unable to save "+path)
receipt("map",dict(map=path,sha256=sha(live),fonts=installed))
print("HM32 SAVED",path,installed)
