from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))

# This step must run in a commandlet. Do not replace an artist's current level.
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Use a headless commandlet for L_HedgeMaze_Subject")
map_path="/Game/GameMaps/Design/L_HedgeMaze_Subject"
relative="Content/GameMaps/Design/L_HedgeMaze_Subject.umap"
prior=batch/"Before"/relative
live=root/relative
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
if not prior.exists(): raise RuntimeError("Missing map backup")
at_start=digest(live)
if at_start!=digest(prior):
    saved=batch/"entry.json"
    if not saved.exists() or json.loads(saved.read_text())["saved_sha256"]!=at_start:
        raise RuntimeError("Map has concurrent changes, retain current scene")
catalog=json.loads((root/"Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8-sig"))
old=json.loads((batch/"Before/Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8-sig"))
redirections={old["meshes"][k]:must(catalog["meshes"][k]) for k in ["wall_top_320","wall_clad_a","wall_clad_b","vine_arch_ivy"]}
name="SM_HM_A19_EntryDrift"
folder=pkg+"/Meshes"
sm_path=folder+"/"+name
if not lib.does_asset_exist(sm_path):
    options=u.FbxImportUI()
    options.import_mesh=True
    options.import_textures=False
    options.import_materials=False
    options.import_as_skeletal=False
    options.automated_import_should_detect_type=False
    options.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    data=options.static_mesh_import_data
    data.combine_meshes=True
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task=u.AssetImportTask()
    task.filename=str(src/"Meshes"/(name+".fbx"))
    task.destination_path=folder
    task.destination_name=name
    task.automated=True
    task.save=False
    task.options=options
    tools.import_asset_tasks([task])
    sm=must(sm_path)
    sm.set_material(0,must(path_for("Litter")))
    ns=sm.get_editor_property('nanite_settings')
    ns.enabled=False
    sm.set_editor_property('nanite_settings',ns)
    sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    sub.remove_collisions(sm)
    opts=u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size=False
    settings=[]
    for pct,sz in [(1.,1.),(.65,.51),(.40,.30),(.22,.16)]:
        s=u.StaticMeshReductionSettings()
        s.percent_triangles=pct
        s.screen_size=sz
        settings.append(s)
    opts.reduction_settings=settings
    sub.set_lods(sm,opts)
    save(sm)
else:
    sm=must(sm_path)
world=u.EditorLoadingAndSavingUtils.load_map(map_path)
if not world or world.get_path_name().split(".")[0]!=map_path:
    raise RuntimeError("Could not open subject map in commandlet")
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
label="HM_A19_EntryDrift"
drift=None
paving=None
count={}
for a in actors.get_all_level_actors():
    if not isinstance(a,u.StaticMeshActor): continue
    if a.get_actor_label()==label: drift=a
    component=a.static_mesh_component
    if not component.static_mesh: continue
    path=component.static_mesh.get_path_name().split('.')[0]
    if path==hm+"/MeshesV6/SM_HM_V6_FlagstonePaving": paving=a
    if path in redirections:
        a.modify()
        component.modify()
        component.set_editor_property("static_mesh",redirections[path])
        count[path]=count.get(path,0)+1
if paving is None: raise RuntimeError("Cannot anchor the leaf layer")
if drift is None:
    drift=actors.spawn_actor_from_class(u.StaticMeshActor,paving.get_actor_location(),paving.get_actor_rotation())
    drift.set_actor_label(label)
drift.modify()
drift.set_actor_transform(paving.get_actor_transform(),False,True)
comp=drift.static_mesh_component
comp.modify()
comp.set_editor_property("static_mesh",sm)
comp.set_collision_profile_name("NoCollision")
comp.set_cast_shadow(False)
comp.set_editor_property("visible_in_ray_tracing",False)
comp.set_editor_property("affect_distance_field_lighting",False)
comp.set_editor_property("receives_decals",False)
comp.set_editor_property("ld_max_draw_distance",5700.)
if digest(live)!=at_start: raise RuntimeError("Map changed during import")
if not u.EditorLoadingAndSavingUtils.save_map(world,map_path):
    raise RuntimeError("Unable to save " + map_path)
receipt("entry",dict(map=map_path,rebound=count,drift=sm_path,saved_sha256=digest(live)))
print("HM19 SAVED",map_path,count,label)
