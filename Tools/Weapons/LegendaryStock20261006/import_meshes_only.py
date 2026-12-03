"""Fast mesh-only import for LegendaryStock20261006: saves 6 master meshes + 9 fitted meshes
using existing saved materials/textures/icon, preserves HK416 bindings, updates receipts, and
records live UE5 StaticMesh bounding boxes."""
import json
import re
from pathlib import Path
from runpy import run_path
import unreal as u

P = Path(__file__).resolve().parents[3]
O = P / 'SourceAssets/LegendaryStock20261006'
I = O / 'Integration'
R = O / 'RefinementV5'
R.mkdir(parents=True, exist_ok=True)
D = '/Game/Weapons/LegendaryStock20261006'

apply_hk416_finish = run_path(str(P / 'SourceAssets/WeaponSurface20260930/HK416/current_bindings.py'))['apply_current_bindings']
auth = json.loads((O / 'authoring.json').read_text(encoding='utf-8'))
fit = json.loads((I / 'fitted-models.json').read_text(encoding='utf-8'))
rev = auth.get('visual_revision', 'V5_specops_skeleton_conceptB')

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary

targets = {D + '/Models/' + name for name in auth['models']} | {v['asset'] for v in fit['models'].values()}
dirty = {p.get_path_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
if targets.intersection(dirty):
    raise RuntimeError('Preserve unsaved tactical-stock edits')
if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('Finish current PIE before stock import')

materials = {}
for spec in auth['materials']:
    mat = u.load_asset(D + '/Materials/M_' + spec['name'])
    if mat is None:
        raise RuntimeError('Missing saved material M_' + spec['name'])
    materials[spec['name']] = mat


def apply_four_lods(mesh):
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in ((1.00, 1.00), (0.35, 0.30), (0.12, 0.12), (0.04, 0.04))
    ]
    if int(sm_sub.set_lods(mesh, red)) != 4:
        raise RuntimeError('Failed generating 4 LODs for ' + mesh.get_path_name())


def mesh_bounds(mesh):
    bb = mesh.get_bounding_box()
    return {
        'min_cm': [round(bb.min.x, 2), round(bb.min.y, 2), round(bb.min.z, 2)],
        'max_cm': [round(bb.max.x, 2), round(bb.max.y, 2), round(bb.max.z, 2)],
        'size_cm': [round(bb.max.x - bb.min.x, 2), round(bb.max.y - bb.min.y, 2), round(bb.max.z - bb.min.z, 2)],
        'tris': int(mesh.get_num_triangles(0)),
    }


def make_fbx_options():
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    data = opt.static_mesh_import_data
    data.combine_meshes = True
    data.auto_generate_collision = False
    data.generate_lightmap_u_vs = False
    data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    return opt


old_master = json.loads((O / 'import-receipt.json').read_text(encoding='utf-8')) if (O / 'import-receipt.json').exists() else {}
master_report = {
    'display_name': auth['display_name'],
    'stage': 'model_only',
    'saved': [],
    'models': {},
    'materials': old_master.get('materials', {k: v.get_path_name() for k, v in materials.items()}),
    'textures': old_master.get('textures', {}),
    'runtime_integrated': False,
    'host_fitted': False,
    'game_tested': False,
    'status': 'importing',
    'visual_revision': rev,
    'uniform_scale': auth.get('uniform_scale', 1.0),
}
fitted_report = {
    'saved': [],
    'models': {},
    'bounds': {},
    'game_tested': False,
    'status': 'importing',
    'visual_revision': rev,
    'uniform_scale': auth.get('uniform_scale', 1.0),
}

old_cvar = u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
try:
    # 1. Six master meshes
    for name, entry in auth['models'].items():
        task = u.AssetImportTask()
        task.filename = entry['fbx']
        task.destination_name = name
        task.destination_path = D + '/Models'
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.options = make_fbx_options()
        task.factory = u.FbxFactory()
        task.save = False
        A.import_asset_tasks([task])
        mesh = u.load_asset(D + '/Models/' + name)
        if mesh is None or not task.imported_object_paths:
            raise RuntimeError('Master import failed: ' + name)
        slots = list(mesh.static_materials)
        for idx, slot in enumerate(slots):
            key = re.sub(r'[._]\d{3}$', '', str(slot.material_slot_name))
            slot.material_interface = materials[key]
            slots[idx] = slot
        mesh.set_editor_property('static_materials', slots)
        for key, position in entry['sockets_ue_cm'].items():
            socket = mesh.find_socket(key)
            if socket is None:
                socket = u.StaticMeshSocket(outer=mesh)
                socket.set_editor_property('socket_name', key)
                mesh.add_socket(socket)
            socket.set_editor_property('relative_location', u.Vector(*position))
        E.set_metadata_tag(mesh, 'DisplayName', auth['display_name'])
        E.set_metadata_tag(mesh, 'Rarity', 'legendary')
        E.set_metadata_tag(mesh, 'ProductionStage', 'Master model; per-weapon runtime assets are in Fitted')
        E.set_metadata_tag(mesh, 'VisualRevision', rev)
        E.set_metadata_tag(mesh, 'Source', auth['source'])
        if not u.EditorLoadingAndSavingUtils.save_packages([mesh.get_outermost()], False):
            raise RuntimeError('Master save failed: ' + name)
        master_report['saved'].append(mesh.get_path_name())
        master_report['models'][name] = {
            'asset': mesh.get_path_name(),
            'triangles_authored': entry['triangles'],
            'sockets_ue_cm': entry['sockets_ue_cm'],
            'ue_bounds': mesh_bounds(mesh),
        }

    # 2. Nine fitted weapon meshes
    for family, entry in fit['models'].items():
        task = u.AssetImportTask()
        task.filename = entry['fbx']
        task.destination_name = entry['name']
        task.destination_path = D + '/Fitted'
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.options = make_fbx_options()
        task.factory = u.FbxFactory()
        task.save = False
        A.import_asset_tasks([task])
        mesh = u.load_asset(entry['asset'])
        if mesh is None or not task.imported_object_paths:
            raise RuntimeError('Fitting import failed: ' + family)
        slots = list(mesh.static_materials)
        for idx, slot in enumerate(slots):
            key = re.sub(r'[._]\d{3}$', '', str(slot.material_slot_name))
            slot.material_interface = materials[key]
            slots[idx] = slot
        mesh.set_editor_property('static_materials', slots)
        if family == 'HK416':
            apply_hk416_finish(mesh)
        apply_four_lods(mesh)
        E.set_metadata_tag(mesh, 'DisplayName', '可调式战术后托')
        E.set_metadata_tag(mesh, 'PartId', 'legendary_adjustable_tactical_stock')
        E.set_metadata_tag(mesh, 'WeaponFamily', family)
        E.set_metadata_tag(mesh, 'Frame', 'WPN_root physical centimetres; relative scale 0.01')
        E.set_metadata_tag(mesh, 'Source', str(I / 'Editable' / (family + '_TacticalStock.blend')))
        E.set_metadata_tag(mesh, 'VisualRevision', rev)
        if not u.EditorLoadingAndSavingUtils.save_packages([mesh.get_outermost()], False):
            raise RuntimeError('Fitting save failed: ' + family)
        fitted_report['saved'].append(mesh.get_path_name())
        fitted_report['models'][family] = mesh.get_path_name()
        fitted_report['bounds'][family] = mesh_bounds(mesh)
finally:
    u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX ' + str(old_cvar))

master_report['status'] = 'six_meshes_saved_existing_materials_preserved'
fitted_report['status'] = 'nine_fitted_stock_meshes_saved'
(O / 'import-receipt.json').write_text(json.dumps(master_report, ensure_ascii=False, indent=2), encoding='utf-8')
(I / 'fitted-import-receipt.json').write_text(json.dumps(fitted_report, ensure_ascii=False, indent=2), encoding='utf-8')

icon_receipt = json.loads((R / 'icon-import-receipt.json').read_text(encoding='utf-8')) if (R / 'icon-import-receipt.json').exists() else {}
receipt = {
    'visual_revision': rev,
    'uniform_scale': auth.get('uniform_scale', 1.0),
    'status': 'six_master_and_nine_fitted_meshes_saved',
    'master': master_report,
    'fitted': fitted_report,
    'icon': icon_receipt,
    'native_code_changed': False,
    'stats_changed': False,
    'game_tested': False,
}
(R / 'asset-install-receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
print('TACTICAL_STOCK_SCALE120_15_SAVED ' + json.dumps({
    'master_assembly': master_report['models']['SM_TacticalStock_Assembly']['ue_bounds'],
    'M4': fitted_report['bounds']['M4'],
    'AKM': fitted_report['bounds']['AKM'],
    'HK416': fitted_report['bounds']['HK416'],
    'fitted_count': len(fitted_report['saved']),
}))
