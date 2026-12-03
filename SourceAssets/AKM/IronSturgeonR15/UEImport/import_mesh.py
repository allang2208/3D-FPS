"""Import the R15 cosmetic mesh and place its landmarks in mesh-local space."""
import json
import os
from pathlib import Path

import unreal as ue


batch = Path(os.environ["RED_RIDGE_BATCH"])
marker = Path(os.environ["RED_RIDGE_READY"])
art = json.loads(marker.read_text(encoding="utf8"))
transform = json.loads((batch / "root_transform.json").read_text(encoding="utf8"))
root, name = transform["asset"].rsplit("/", 1)
finish = ue.load_asset(root + "/ReferenceR14/M_RR_HexReliefFinish_R14")
if not finish:
    raise RuntimeError("R14 material missing from authoring host")

ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
opts = ue.FbxImportUI()
opts.automated_import_should_detect_type = False
opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
opts.import_as_skeletal = opts.import_materials = opts.import_textures = opts.import_animations = False
opts.import_mesh = True
fbx = opts.static_mesh_import_data
fbx.combine_meshes = fbx.remove_degenerates = True
fbx.auto_generate_collision = fbx.generate_lightmap_u_vs = False
fbx.convert_scene = fbx.convert_scene_unit = True
fbx.force_front_x_axis = False
fbx.import_uniform_scale = transform["ue_fbx_uniform_scale"]
fbx.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
task = ue.AssetImportTask()
task.filename = str(batch / transform["root_local_fbx"])
task.destination_path, task.destination_name = root, name
task.factory, task.options = ue.FbxFactory(), opts
task.automated = task.replace_existing = task.replace_existing_settings = True
ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
mesh = ue.load_asset(transform["asset"])
if not task.imported_object_paths or not mesh:
    raise RuntimeError("FBX did not produce a static mesh")
slot, = mesh.get_editor_property("static_materials")
if str(slot.material_slot_name) != art["material"]:
    raise RuntimeError("R15 finish slot differs from the authoring source")
slot.material_interface = finish
mesh.set_editor_property("static_materials", [slot])
sub = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)
settings = sub.get_lod_build_settings(mesh, 0)
settings.set_editor_property("build_scale3d", ue.Vector(1, 1, 1))
settings.set_editor_property("use_full_precision_u_vs", True)
settings.set_editor_property("use_high_precision_tangent_basis", True)
settings.set_editor_property("remove_degenerates", True)
settings.set_editor_property("recompute_normals", False)
settings.set_editor_property("recompute_tangents", False)
sub.set_lod_build_settings(mesh, 0, settings)
sub.remove_collisions(mesh)
mesh.set_editor_property("allow_cpu_access", False)


def mesh_local_cm(xyz):
    root_matrix = transform["donor_to_blender_root"]
    point = [*xyz, 1]
    local = [sum(a*b for a, b in zip(row, point)) for row in root_matrix[:3]]
    return [100*local[0], -100*local[1], 100*local[2]]


local = {}
for key, landmark in art["sockets"].items():
    local[key] = mesh_local_cm(art["donor_landmarks"][landmark])
    socket = mesh.find_socket(key)
    if not socket:
        socket = ue.StaticMeshSocket(outer=mesh)
        socket.set_editor_property("socket_name", key)
        mesh.add_socket(socket)
    socket.set_editor_property("relative_location", ue.Vector(*local[key]))
if not ue.EditorAssetLibrary.save_loaded_asset(mesh, False):
    raise RuntimeError("Could not save the isolated R15 mesh")

record = dict(transform, revision=art["revision"], source_art=marker.parent.as_posix(),
              art_receipt=marker.as_posix(), saved_mesh=mesh.get_path_name(),
              saved_material=finish.get_path_name(), slot=art["material"],
              sockets_mesh_local_cm=local, rendered_by_import=False)
(batch / "staged_import.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
art["sockets_mesh_local_cm"] = local
temp = marker.with_suffix(".tmp")
temp.write_text(json.dumps(art, indent=2) + "\n", encoding="utf8")
temp.replace(marker)
ue.log("RED_RIDGE_R15_MESH_SAVED")
