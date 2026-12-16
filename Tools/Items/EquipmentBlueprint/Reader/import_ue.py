"""Create only the new open folio case in the isolated, mount-compatible host."""
import json
import os
from pathlib import Path
import unreal as u

root = Path(os.environ['FPS_FOLIO_ART_ROOT'])
version = '20261212-OpenCase'
directory = '/Game/Items/EquipmentBlueprint/Reader'
src = root / 'SourceAssets/Items/EquipmentBlueprint' / version
receipt = root / 'EquipmentBlueprint' / version / 'host.json'
details = json.loads((src/'geometry.json').read_text(encoding='utf8'))
mesh_name = details['mesh']
target = directory + '/' + mesh_name
assets = u.EditorAssetLibrary
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).name != 'CaseHost':
    raise RuntimeError('Isolated CaseHost only')
paths = {
    'DraftBinding':'/Game/Items/EquipmentBlueprint/M_EquipmentDraft_Binding',
    'LeafEdges':'/Game/Building/CookingManual20261208/Materials/M_CookingManual_PageEdges'
}
materials = {k:assets.load_asset(path) for k,path in paths.items()}
if not all(materials.values()):
    raise RuntimeError('Material dependencies unavailable')
if not assets.does_directory_exist(directory):
    assets.make_directory(directory)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
opts = u.FbxImportUI()
opts.automated_import_should_detect_type = False
opts.import_mesh = True
opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
opts.import_as_skeletal = opts.import_animations = False
opts.import_textures = opts.import_materials = False
data = opts.static_mesh_import_data
data.combine_meshes = True
data.auto_generate_collision = data.generate_lightmap_u_vs = False
data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
task = u.AssetImportTask()
task.factory = u.FbxFactory()
task.options = opts
task.automated = task.replace_existing = task.replace_existing_settings = True
task.save = False
task.filename = str(src / (mesh_name + '.fbx'))
task.destination_path = directory
task.destination_name = mesh_name
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
mesh = assets.load_asset(target) if task.imported_object_paths else None
if not mesh:
    raise RuntimeError('Open case import failed')
settings = mesh.get_editor_property('nanite_settings').copy()
settings.enabled = False
mesh.set_editor_property('nanite_settings',settings)
assigned = {}
for index,slot in enumerate(mesh.static_materials):
    key = str(slot.get_editor_property('material_slot_name'))
    mesh.set_material(index, materials[key])
    assigned[key] = paths[key]
if assigned != paths:
    raise RuntimeError('Incomplete section binding')
assets.set_metadata_tag(mesh, 'FPSEquipmentBlueprintBatch', version)
if not assets.save_loaded_asset(mesh,False):
    raise RuntimeError('Could not save '+target)
receipt.write_text(json.dumps(dict(package=mesh.get_path_name(),source=details,
    slots=assigned,runtime_tested=False),indent=2),encoding='utf8')
u.log('OPEN_CASE_SAVED '+mesh.get_path_name())
