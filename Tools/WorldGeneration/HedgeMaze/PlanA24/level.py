from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA24"
src=source/"PlanA24"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24")
garden=hm+"/PlanA24"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA22"

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():raise RuntimeError("Separate commandlet only")
path="/Game/GameMaps/Design/L_HedgeMaze_Subject"
relative="Content/GameMaps/Design/L_HedgeMaze_Subject.umap"
live=root/relative
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
last=sha(live)
if last!=sha(batch/"Before"/relative):
    if not (batch/"map.json").exists() or json.loads((batch/"map.json").read_text())["sha256"]!=last:raise RuntimeError("Concurrent level update")
saved=json.loads((batch/"meshes.json").read_text())
sm=must(saved["entry"])
world=u.EditorLoadingAndSavingUtils.load_map(path)
if not world or world.get_path_name().split(".")[0]!=path:raise RuntimeError("Missing map")
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
import math
rows=json.loads((src/"roots.json").read_text())
lookup={k:must(v) for k,v in saved.items() if k.startswith("shrub_")}
replaced={}
removed=[]
for actor in actors.get_all_level_actors():
    if not isinstance(actor,u.StaticMeshActor):continue
    label=actor.get_actor_label()
    c=actor.static_mesh_component
    original=c.static_mesh
    if not original:continue
    name=original.get_name()
    if name in ("SM_HM_A22_Pilaster","SM_HM_PilasterChainPendant") and label.startswith(("HM_T1_","HM_Camp_")):
        # V7 hedge faces already overlap behind these stand-alone stone trims.
        # Keep the donor actors recoverable. No visible trims or phantom blocking volumes.
        actor.modify()
        c.modify()
        actor.set_actor_hidden_in_game(True)
        actor.set_actor_enable_collision(False)
        c.set_visibility(False,True)
        c.set_cast_shadow(False)
        c.set_editor_property("visible_in_ray_tracing",False)
        c.set_editor_property("affect_distance_field_lighting",False)
        c.set_collision_profile_name("NoCollision")
        removed.append(label)
    elif label in rows:
        p=rows[label]
        donor=lookup[p["variant"]]
        box=donor.get_bounding_box()
        size=box.max-box.min
        w=p["width"]/max(size.x,size.y)
        actor.modify()
        c.modify()
        c.set_editor_property("static_mesh",donor)
        c.set_editor_property("override_materials",[])
        c.set_collision_profile_name("NoCollision")
        c.set_cast_shadow(False)
        c.set_editor_property("affect_distance_field_lighting",False)
        c.set_editor_property("visible_in_ray_tracing",False)
        c.set_editor_property("ld_max_draw_distance",7600.)
        actor.set_actor_location_and_rotation(u.Vector(p["x"],p["y"],p["z"]),u.Rotator(pitch=0,yaw=p["angle"],roll=0),False,True)
        actor.set_actor_scale3d(u.Vector(w,w*p["depth"],p["height"]/size.z))
        replaced[label]=donor.get_name()
drift,=[a for a in actors.get_all_level_actors() if isinstance(a,u.StaticMeshActor) and a.get_actor_label()=="HM_A19_EntryDrift"]
comp=drift.static_mesh_component
prior=comp.static_mesh.get_path_name()
if not prior.startswith(hm+"/"):raise RuntimeError(prior)
drift.modify()
comp.modify()
comp.set_editor_property("static_mesh",sm)
comp.set_editor_property("override_materials",[])
comp.set_collision_profile_name("NoCollision")
comp.set_cast_shadow(False)
comp.set_editor_property("visible_in_ray_tracing",False)
comp.set_editor_property("affect_distance_field_lighting",False)
comp.set_editor_property("receives_decals",False)
comp.set_editor_property("ld_max_draw_distance",5700.)
if sha(live)!=last:raise RuntimeError("Concurrent level update")
if not u.EditorLoadingAndSavingUtils.save_map(world,path):raise RuntimeError("Unable to save "+path)
receipt("map",dict(map=path,sha256=sha(live),old=prior,entry=sm.get_path_name(),retired=removed,shrubs=replaced,patches=len(json.loads((src/"approach.json").read_text()))))
print("HM24 SAVED",len(removed),"wall trims",len(replaced),"hazels",path,prior,"=>",sm.get_path_name())
