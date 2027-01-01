"""Publish the pre-cut Rootseer pieces with their authored compound Chaos bodies."""
from pathlib import Path
import json
import os
import sys
import unreal as u

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)

art=Path(os.environ.get("FPSGAME_ART_PRODUCTION","F:/FPSGAMEData/ArtProduction"))
source=Path(os.environ.get("FPSGAME_MONSTER_SOURCE",art/"SourceAssets/Monsters"))/"RootseerLord/TimberFall_20261230"
batch=art/"RootseerLord/TimberFall_20261230"
batch.mkdir(parents=True,exist_ok=True)
dest="/Game/Monsters/RootseerLord/DeathDebris/TimberFall"
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
# Headless commandlets may have no editor-owned static mesh subsystem.
editor=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
dead=lib.load_asset("/Game/Monsters/RootseerLord/Materials/MI_RootseerLord_Dead")
u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
lib.make_directory(dest)
result=dict(batch=os.environ["FPSGAME_QUEUE_BATCH"],saved=[],runtime_tested=False)


def publish(piece):
    name=piece["asset"]
    ui=u.FbxImportUI()
    ui.automated_import_should_detect_type=False
    ui.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    ui.import_mesh=True
    ui.import_as_skeletal=False
    ui.import_materials=ui.import_textures=ui.import_animations=False
    cfg=ui.static_mesh_import_data
    cfg.combine_meshes=True
    cfg.auto_generate_collision=False
    cfg.one_convex_hull_per_ucx=True
    cfg.convert_scene=True
    cfg.convert_scene_unit=False
    cfg.import_uniform_scale=1.
    cfg.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task=u.AssetImportTask()
    task.filename=str(source/(name+"_LOD0.fbx"))
    task.destination_path=dest
    task.destination_name=name
    task.automated=True
    task.replace_existing=True
    task.save=False
    task.options=ui
    tools.import_asset_tasks([task])
    mesh=lib.load_asset(dest+"/"+name)
    if not mesh: raise RuntimeError("Missing import: "+name)
    ns=mesh.get_editor_property("nanite_settings")
    ns.enabled=False
    mesh.set_editor_property("nanite_settings",ns)
    if editor.import_lod(mesh,1,str(source/(name+"_LOD1.fbx")))<0:
        raise RuntimeError("Cannot attach LOD1: "+name)
    editor.set_lod_screen_sizes(mesh,[1.,.12])
    mesh.set_material(0,dead)
    setup=mesh.get_editor_property("body_setup")
    hulls=setup.get_editor_property("agg_geom").get_editor_property("convex_elems")
    if len(hulls)!=piece["hulls"]:
        raise RuntimeError(f"{name}: imported {len(hulls)} of {piece['hulls']} UCX bodies")
    setup.set_editor_property("collision_trace_flag",u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    mesh.set_editor_property("body_setup",setup)
    if not lib.save_loaded_asset(mesh,False):
        raise RuntimeError("Cannot save: "+name)
    return dict(asset=mesh.get_path_name(),convex=len(hulls),kg=piece["kg"])


for item in json.loads((source/"pieces.json").read_text(encoding="utf8")):
    result["saved"].append(publish(item))
    (batch/"import.json").write_text(json.dumps(result,indent=2),encoding="utf8")
