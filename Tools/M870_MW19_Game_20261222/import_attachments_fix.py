"""Headless UE 5.8 importer for the 6 updated M870 attachment StaticMeshes:
  - SM_HRX8M_M870  (/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_M870) — Compact HRX-8M-C + curved arc CNC rail
  - SM_KAG45M_M870 (/Game/Weapons/CantedGrip_20261220/Meshes/SM_KAG45M_M870)    — KAG-45M + curved arc CNC rail
  - SM_VGR90S_M870 (/Game/Weapons/VerticalGrips_20261220/Meshes/SM_VGR90S_M870) — VGR-90S + curved arc CNC rail
  - SM_SVF4K_M870  (/Game/Weapons/VerticalGrips_20261220/Meshes/SM_SVF4K_M870)  — SVF-4K + curved arc CNC rail
  - SM_PRX7H_M870  (/Game/Weapons/PrismHandstop_20261220/Meshes/SM_PRX7H_M870)  — PRX-7H + curved arc CNC rail
  - SM_FL01_M870_1 (/Game/Weapons/TacticalDevices20260913/FL01_R3/Meshes/SM_FL01_M870_1) — +3.40 cm forward pump clearance
Preserves exact materials, 3 explicit Non-Nanite LODs, screen sizes, MikkTSpace high-precision tangents, and FL01 sockets."""
from pathlib import Path
import json
import unreal as u

SRC_DIR = Path(r'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M870_MW19_GMod_20261221/Game_R1/Attachments_Fix')
MAN = json.loads((SRC_DIR / 'attachments_fix_manifest.json').read_text(encoding='utf8'))

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')


def import_lod0_and_lods(ue_path, fbx_files, screen_sizes):
    dst_folder, asset_name = ue_path.rsplit('/', 1)
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = False
    d.generate_lightmap_u_vs = False
    d.build_nanite = False
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_files[0])
    task.destination_path = dst_folder
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f'FBX import failed: {fbx_files[0]}')
    mesh = u.load_asset(ue_path)
    if not mesh:
        raise RuntimeError(f'Load failed: {ue_path}')

    for j, fbx_j in enumerate(fbx_files[1:], 1):
        if SM_SUB.import_lod(mesh, j, str(fbx_j)) != j:
            raise RuntimeError(f'LOD {j} import failed for {ue_path}: {fbx_j}')
    if not SM_SUB.set_lod_screen_sizes(mesh, screen_sizes):
        raise RuntimeError(f'set_lod_screen_sizes failed: {ue_path}')

    # Lock Non-Nanite + high-precision MikkTSpace tangent basis + full-precision UVs across all 3 LODs
    for j in range(len(fbx_files)):
        cfg = SM_SUB.get_lod_build_settings(mesh, j)
        cfg.set_editor_property('recompute_normals', False)
        cfg.set_editor_property('recompute_tangents', True)
        cfg.set_editor_property('use_mikk_t_space', True)
        cfg.set_editor_property('use_full_precision_u_vs', True)
        cfg.set_editor_property('use_high_precision_tangent_basis', True)
        cfg.set_editor_property('generate_lightmap_u_vs', False)
        SM_SUB.set_lod_build_settings(mesh, j, cfg)

    ns = mesh.get_editor_property('nanite_settings')
    ns.set_editor_property('enabled', False)
    mesh.set_editor_property('nanite_settings', ns)
    return mesh


results = {}
# 1) All 5 upgraded M870 foregrips with curved-arc CNC rail adapter
for key, row in MAN['foregrips'].items():
    fbxs = [f['file'] for f in row['files']]
    mesh = import_lod0_and_lods(row['ue_path'], fbxs, row['lod_screen_sizes'])
    mat = u.load_asset(row['mat_ue'])
    if not mat:
        raise RuntimeError(f'Missing material: {row["mat_ue"]}')
    for idx in range(len(mesh.static_materials)):
        mesh.set_material(idx, mat)
    mesh.modify()
    E.set_metadata_tag(mesh, 'M870_CurvedArcRail_20261222', 'CurvedArcCNC=1; SingleDrawCall=1')
    if not E.save_loaded_asset(mesh, False):
        raise RuntimeError(f'Save failed: {row["ue_path"]}')
    bb = mesh.get_bounding_box()
    results[key] = dict(
        ue_path=row['ue_path'],
        lods=int(mesh.get_num_lods()),
        tris0=int(mesh.get_num_triangles(0)),
        min=[round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
        max=[round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
    )
    print(f'M870_MESH_SAVED {key:16s} | LODs={results[key]["lods"]} tris0={results[key]["tris0"]} | Y=[{results[key]["min"][1]},{results[key]["max"][1]}] Z=[{results[key]["min"][2]},{results[key]["max"][2]}]', flush=True)

# 2) SM_FL01_M870_1 (+3.40 cm forward pump clearance + exact 3-slot materials & sockets)
fl = MAN['fl01']
fl_mesh = import_lod0_and_lods(fl['ue_path'], [f['file'] for f in fl['files']], fl['lod_screen_sizes'])
fl_base = '/Game/Weapons/TacticalDevices20260913/FL01_R3/Materials'
m_h = u.load_asset(fl_base + '/M_FL01_Housing')
m_o = u.load_asset(fl_base + '/M_FL01_Optics')
m_l = u.load_asset(fl_base + '/M_FL01_Lens_AR')
assert m_h and m_o and m_l, 'Missing FL01 materials'
for idx, slot in enumerate(fl_mesh.static_materials):
    sname = str(slot.material_slot_name)
    fl_mesh.set_material(idx, m_l if 'Lens' in sname else m_o if 'Optics' in sname else m_h)
for tag, loc in fl['sockets_ue_cm'].items():
    sock = fl_mesh.find_socket(tag)
    if not sock:
        sock = u.StaticMeshSocket(outer=fl_mesh)
        sock.set_editor_property('socket_name', tag)
        fl_mesh.add_socket(sock)
    sock.set_editor_property('relative_location', u.Vector(*loc))
fl_mesh.modify()
E.set_metadata_tag(fl_mesh, 'M870_FL01_PumpClear_20261222', f'ShiftX={fl["shift_x_cm"]}cm')
if not E.save_loaded_asset(fl_mesh, False):
    raise RuntimeError(f'Save failed: {fl["ue_path"]}')
bb = fl_mesh.get_bounding_box()
results['SM_FL01_M870_1'] = dict(
    ue_path=fl['ue_path'],
    lods=int(fl_mesh.get_num_lods()),
    tris0=int(fl_mesh.get_num_triangles(0)),
    min=[round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
    max=[round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
    sockets=fl['sockets_ue_cm'],
)
print(f'M870_MESH_SAVED SM_FL01_M870_1   | LODs={results["SM_FL01_M870_1"]["lods"]} tris0={results["SM_FL01_M870_1"]["tris0"]} | X=[{results["SM_FL01_M870_1"]["min"][0]},{results["SM_FL01_M870_1"]["max"][0]}]', flush=True)

(SRC_DIR / 'ue_attachments_receipt.json').write_text(json.dumps(results, indent=2), encoding='utf8')
print('M870_ATTACHMENTS_UE_IMPORT_DONE count=' + str(len(results)), flush=True)
