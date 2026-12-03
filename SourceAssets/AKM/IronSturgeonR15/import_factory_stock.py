"""Import the extracted stock with the existing SovietFab finish."""
from pathlib import Path
import os

import unreal as ue


def main():
    source = Path(os.environ["RED_RIDGE_FACTORY_STOCK_FBX"])
    library = ue.EditorAssetLibrary
    material = library.load_asset("/Game/Weapons/AKMIntegration/SovietFab/M_AKM_Soviet_PBR")
    if not material:
        raise RuntimeError("Missing original AKM wood material")
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    opt = ue.FbxImportUI()
    opt.automated_import_should_detect_type = opt.import_as_skeletal = False
    opt.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opt.import_materials = opt.import_textures = opt.import_animations = False
    opt.import_mesh = True
    data = opt.static_mesh_import_data
    data.combine_meshes = data.convert_scene = data.convert_scene_unit = True
    data.generate_lightmap_u_vs = data.auto_generate_collision = False
    data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task = ue.AssetImportTask()
    task.filename = str(source)
    task.destination_name = source.stem
    task.destination_path = "/Game/Weapons/AKMIronSturgeon/R15"
    task.automated = task.replace_existing = True
    task.factory = ue.FbxFactory()
    task.options = opt
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("Factory wood stock import failed")
    mesh = library.load_asset(task.imported_object_paths[0])
    mesh.set_material(0, material)
    if not library.save_loaded_asset(mesh, False):
        raise RuntimeError("Factory wood stock was not saved")


if __name__ == "__main__":
    main()
