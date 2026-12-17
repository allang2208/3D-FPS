from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))

spec=json.loads((src/"kit.json").read_text(encoding="utf8"))
folder=pkg+"/Meshes"
lib.make_directory(folder)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
slots={key:must(path_for(key)) for key in ("Yew","Ashlar","Tips","Litter","Branch","Vine")}
slots["Twigs"]=must(hm+"/Materials/M_HM_V7_DeadShrubTwigs")
slots["Ivy"]=must(hm+"/Materials/M_HM_V10_GothicHangingIvy")
# Compile after the new MPC, moss and hub inputs are connected to the graph.
for name in ("Paving","Ashlar","Yew","Tips","Litter","Branch","Vine"):
    ed.recompile_material(must(path_for(name)))
if hasattr(u,"AssetCompilingManager"):
    manager=u.AssetCompilingManager
    (manager.get() if hasattr(manager,"get") else manager.get_asset_compiling_manager()).finish_all_compilation()
print("HM19 finished compiling assembled materials")
def import_piece(name):
    opts=u.FbxImportUI()
    opts.import_mesh=True
    opts.import_textures=False
    opts.import_materials=False
    opts.import_as_skeletal=False
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.vertex_color_import_option=u.VertexColorImportOption.REPLACE
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task=u.AssetImportTask()
    task.filename=str(src/"Meshes"/(name+".fbx"))
    task.destination_path=folder
    task.destination_name=name
    task.replace_existing=True
    task.automated=True
    task.save=False
    task.options=opts
    tools.import_asset_tasks([task])
    return must(folder+"/"+name)
def lod(mesh,curb):
    opts=u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size=False
    levels=[]
    for percent,screen in ([(1,1),(.70,.32),(.42,.15),(.26,.075)] if curb else [(1,1),(.47,.36),(.17,.175),(.056,.08)]):
        setting=u.StaticMeshReductionSettings()
        setting.percent_triangles=float(percent)
        setting.screen_size=float(screen)
        levels.append(setting)
    opts.reduction_settings=levels
    sub.set_lods(mesh,opts)
targets={}
for key,part in spec.items():
    path=folder+"/"+part["name"]
    clean(path)
    mesh=import_piece(part['name'])
    mesh.modify()
    mat_slots=list(mesh.get_editor_property("static_materials"))
    if len(mat_slots)!=len(part['slots']):
        raise RuntimeError("FBX section count changed: "+path+str(len(mat_slots)))
    assigned=[]
    for index,slot in enumerate(mat_slots):
        slotname=str(slot.get_editor_property('material_slot_name')).split('.')[0]
        token=slotname if slotname in part["slots"] else part["slots"][index]
        material=slots[token.removeprefix("HM19_")]
        mesh.set_material(index,material)
        assigned.append(material.get_name())
    ns=mesh.get_editor_property('nanite_settings')
    ns.enabled=False
    mesh.set_editor_property("nanite_settings",ns)
    sub.remove_collisions(mesh)
    is_curb=key=="curb_320"
    lod(mesh,is_curb)
    if is_curb:
        # Leaf cards must not enlarge the old 24x320cm stone collision.
        original=must(hm+"/MeshesV13/SM_HM_V13_Curb_320")
        old=original.get_editor_property("body_setup")
        bs=mesh.get_editor_property("body_setup")
        bs.modify()
        bs.set_editor_property('agg_geom',old.get_editor_property('agg_geom'))
        bs.set_editor_property('collision_trace_flag',old.get_editor_property('collision_trace_flag'))
    save(mesh)
    targets[key]=dict(package=path,materials=assigned,collision="V13 stone only" if is_curb else "none",fbx=part["name"]+".fbx")
    receipt("mesh_import",targets)
    print("HM19 SAVED",key,assigned)
if hasattr(u,"AssetCompilingManager"):
    (manager.get() if hasattr(manager,"get") else manager.get_asset_compiling_manager()).finish_all_compilation()
