from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA25"
src=source/"PlanA25"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA25")
garden=hm+"/PlanA25"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA21"
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():raise RuntimeError("Separate commandlet only")
folder=garden+"/Meshes"
lib.make_directory(folder)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
mat=must(hm+"/PlanA24/Materials/M_HM_A24_Litter")
kit=json.loads((src/"kit.json").read_text())
saved={}
for key,part in kit.items():
    clean(folder+"/"+part["name"])
    sm=import_piece(part["name"])
    sm.modify()
    ns=sm.get_editor_property('nanite_settings')
    ns.enabled=False
    sm.set_editor_property("nanite_settings",ns)
    sub.remove_collisions(sm)
    for i,fn in enumerate(part["lods"][1:],1):
        if sub.import_lod(sm,i,str(src/"Meshes"/fn))!=i:raise RuntimeError(fn)
    for j in range(len(sm.get_editor_property("static_materials"))):sm.set_material(j,mat)
    # Slightly larger bounds should not keep the expanded ribbon in its top LOD for longer.
    sizes=[1.,.86,.56] if key=="entry" else [1.,.39,.154] if key.startswith("leaf_edge") else [1.,.224,.084]
    sub.set_lod_screen_sizes(sm,sizes)
    save(sm)
    saved[key]=sm.get_path_name().split('.')[0]
    receipt('meshes',saved)
    print("HM25 saved",key,saved[key],flush=True)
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
drift,=[a for a in actors.get_all_level_actors() if isinstance(a,u.StaticMeshActor) and a.get_actor_label()=="HM_A19_EntryDrift"]
comp=drift.static_mesh_component
prior=comp.static_mesh.get_path_name()
if prior.split(".")[0] not in (hm+"/PlanA24/Meshes/SM_HM_A24_Entry",saved["entry"]):raise RuntimeError(prior)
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
receipt("map",dict(map=path,sha256=sha(live),old=prior,entry=sm.get_path_name(),patches=len(json.loads((src/"approach.json").read_text()))))
print("HM25 SAVED",path,prior,"=>",sm.get_path_name())
