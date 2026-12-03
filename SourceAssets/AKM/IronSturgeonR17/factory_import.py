"""Import only the two-section factory wood into the isolated game-art host."""
import json
import os
from pathlib import Path

import unreal as ue


def import_factory(art, batch):
    ready = json.loads((art/"factory_ready.json").read_text(encoding="utf8"))
    source = art/ready["fbx"]
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    options = ue.FbxImportUI()
    options.automated_import_should_detect_type = options.import_as_skeletal = False
    options.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    options.import_materials = options.import_textures = options.import_animations = False
    options.import_mesh = True
    data = options.static_mesh_import_data
    data.combine_meshes = data.convert_scene = data.convert_scene_unit = True
    data.generate_lightmap_u_vs = data.auto_generate_collision = False
    data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task = ue.AssetImportTask()
    task.filename = str(source)
    task.destination_name = source.stem
    task.destination_path = "/Game/Weapons/AKMIronSturgeon/R15"
    task.factory = ue.FbxFactory()
    task.automated = task.replace_existing = task.replace_existing_settings = True
    task.save = False
    task.options = options
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("The factory FBX was not imported")
    mesh = ue.load_asset(task.imported_object_paths[0])
    slots = list(mesh.get_editor_property("static_materials"))
    required = ready["factory_materials"]
    if {str(slot.material_slot_name) for slot in slots} != set(required):
        raise RuntimeError("The factory FBX lacks one of its two authored sections")
    for slot in slots:
        material_path = required[str(slot.material_slot_name)]
        slot.material_interface = ue.load_asset(material_path)
        if not slot.material_interface:
            raise RuntimeError("Cannot bind " + material_path)
    mesh.set_editor_property("static_materials", slots)
    if not ue.EditorAssetLibrary.save_loaded_asset(mesh, False):
        raise RuntimeError("Could not save " + mesh.get_path_name())
    ready.update(saved_mesh=mesh.get_path_name(), source_fbx=source.as_posix(),
                 mode="isolated background import", stage_id=os.environ["RR_FACTORY_STAGE"])
    (batch/"staged_import.json").write_text(json.dumps(ready, indent=2)+"\n", encoding="utf8")


import_factory(Path(os.environ["RR_FACTORY_ART"]), Path(os.environ["RR_FACTORY_BATCH"]))
