"""Save the R9 static mesh with the existing production finish."""
import json
import os
from pathlib import Path
import unreal as ue

batch = Path(os.environ["RED_RIDGE_R9_BATCH"])
transform = json.loads((batch/"root_transform.json").read_text(encoding="utf8"))
root, name = transform["asset"].rsplit("/", 1)
finish = ue.load_asset(root + "/ReferenceR8/M_RR_HexReliefFinish_R8")
if not finish:
    raise RuntimeError("Existing Red Ridge finish is unavailable in the isolated host")

ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
opts = ue.FbxImportUI()
opts.automated_import_should_detect_type = False
opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
opts.import_mesh = True
opts.import_as_skeletal = opts.import_materials = opts.import_textures = opts.import_animations = False
data = opts.static_mesh_import_data
data.combine_meshes = True
data.auto_generate_collision = data.generate_lightmap_u_vs = data.remove_degenerates = False
data.convert_scene = data.convert_scene_unit = True
data.force_front_x_axis = False
data.import_uniform_scale = transform["ue_fbx_uniform_scale"]
data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
task = ue.AssetImportTask()
task.automated = task.replace_existing = task.replace_existing_settings = True
task.filename = str(batch / transform["root_local_fbx"])
task.destination_path, task.destination_name = root, name
task.factory, task.options = ue.FbxFactory(), opts
ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
mesh = ue.load_asset(transform["asset"])
if not task.imported_object_paths or not mesh:
    raise RuntimeError("No static mesh returned by FBX import")
slots = mesh.get_editor_property("static_materials")
if len(slots) != 1 or str(slots[0].material_slot_name) != "RR_HexReliefFinish":
    raise RuntimeError("The R9 mesh does not use the R8 atlas slot")
slot = slots[0]
slot.material_interface = finish
mesh.set_editor_property("static_materials", [slot])
sub = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)
settings = sub.get_lod_build_settings(mesh, 0)
settings.set_editor_property("build_scale3d", ue.Vector(1,1,1))
settings.set_editor_property("use_full_precision_u_vs", True)
settings.set_editor_property("use_high_precision_tangent_basis", True)
settings.set_editor_property("remove_degenerates", False)
settings.set_editor_property("recompute_normals", False)
settings.set_editor_property("recompute_tangents", False)
sub.set_lod_build_settings(mesh, 0, settings)
sub.remove_collisions(mesh)
mesh.set_editor_property("allow_cpu_access", False)
if not ue.EditorAssetLibrary.save_loaded_asset(mesh, False):
    raise RuntimeError("Could not save the isolated mesh package")
bound = mesh.get_material(0)
if not bound or bound.get_path_name() != finish.get_path_name():
    raise RuntimeError("The imported exterior does not reference the production finish")
box = mesh.get_bounding_box()
bounds = [[v.x,v.y,v.z] for v in (box.min,box.max)]
record = dict(transform, revision="R9_Game04", saved_mesh=mesh.get_path_name(),
              material=bound.get_path_name(), slot=str(slot.material_slot_name),
              local_bounds_cm=bounds, collision="no simple hulls; cosmetic component uses NoCollision")
(batch/"staged_import.json").write_text(json.dumps(record,indent=2),encoding="utf8")
ue.log("RED_RIDGE_R9_MESH_SAVED")
