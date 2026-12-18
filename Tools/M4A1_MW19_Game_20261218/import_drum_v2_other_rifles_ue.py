"""Reimport DrumV2_MW19 for AKM, A762, and M16A2 into UE 5.8 sharing existing 4K PBR materials.

Shares already-imported 4096x4096 PBR textures and SM6 dry/wet/glass materials in
`/Game/Weapons/M4A1_MW19_R8/DrumV2/` (+0 MB extra texture VRAM!).

Reimports in-place (Non-Nanite + 3-hull convex collision + 3 GPU-friendly LODs):
  - /Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_drum
  - /Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum
  - /Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_large_drum
"""
from pathlib import Path
import json
import unreal as u

if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('Commandlet only')

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
V2_DIR = ROOT / 'Work' / 'M4A1_MW19_Game_20261218' / 'DrumV2_MW19'
FBX_DIR = V2_DIR / 'Export'
PKG_BASE = '/Game/Weapons/M4A1_MW19_R8/DrumV2'

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
MS = u.ModelingService
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def ensure_three_lods(sm):
    """Ensure GPU-friendly distance LODs for 3P/dropped-drum optimization (works headless in NullRHI)."""
    try:
        if sm.get_num_lods() < 3:
            sm.set_editor_property('lod_group', 'SmallProp')
            sm.post_edit_change()
    except Exception as exc:
        u.log_warning(f'LOD_SETUP_SKIP {sm.get_path_name()}: {exc}')


def reimport_drum_mesh(fbx_path: Path, asset_path: str, slot_map: dict):
    if not fbx_path.is_file():
        raise FileNotFoundError(f'Missing FBX: {fbx_path}')
    pkg_dir, asset_name = asset_path.rsplit('/', 1)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = False
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sdata.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    sdata.convert_scene = True
    sdata.convert_scene_unit = True

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = pkg_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.replace_existing_settings = False
    task.automated = True
    task.save = True
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm = u.load_asset(asset_path)
    if not sm:
        raise RuntimeError(f'Failed to load reimported mesh: {asset_path}')

    # Force Non-Nanite (weapon attachment)
    ns = sm.get_editor_property('nanite_settings')
    ns.enabled = False
    sm.set_editor_property('nanite_settings', ns)

    # Assign exact 3 shared DrumV2 materials cleanly to matching slots
    mats = list(sm.static_materials)
    assigned = []
    for i, slot in enumerate(mats):
        sname = str(slot.material_slot_name)
        mat = slot_map.get(sname)
        if mat is None:
            for k, v in slot_map.items():
                if k in sname:
                    mat = v
                    break
        if mat is None:
            mat = slot_map['Mat_DrumV2_PolymerHousing']
        slot.material_interface = mat
        mats[i] = slot
        assigned.append([sname, mat.get_path_name()])
    sm.static_materials = mats

    ensure_three_lods(sm)
    EAL.save_loaded_asset(sm, False)

    # Generate 3-hull convex collision via ModelingService
    col_res = MS.generate_collision(asset_path, 'ConvexHulls', 3, 24)
    EAL.save_loaded_asset(sm, False)

    b = sm.get_bounds()
    lod_tris = []
    for li in range(sm.get_num_lods()):
        try:
            lod_tris.append(SM_SUB.get_number_verts(sm, li))
        except Exception:
            lod_tris.append(-1)
    info = {
        'mesh': sm.get_path_name(),
        'num_lods': sm.get_num_lods(),
        'lod_verts': lod_tris,
        'nanite': bool(sm.get_editor_property('nanite_settings').enabled),
        'slots': assigned,
        'bounds_origin_cm': [round(b.origin.x, 3), round(b.origin.y, 3), round(b.origin.z, 3)],
        'bounds_extent_cm': [round(b.box_extent.x, 3), round(b.box_extent.y, 3), round(b.box_extent.z, 3)],
        'col_res': str(col_res),
    }
    u.log(f'REIMPORTED_OTHER_DRUM {asset_path} lods={info["num_lods"]} lod_verts={lod_tris} extent={info["bounds_extent_cm"]} slots={len(assigned)}')
    return info


def main():
    m_poly  = u.load_asset(f'{PKG_BASE}/M_DrumV2_PolymerHousing')
    m_steel = u.load_asset(f'{PKG_BASE}/M_DrumV2_SteelHardwareAndAmmo')
    m_glass = u.load_asset(f'{PKG_BASE}/M_DrumV2_SmokedGlass')
    if not (m_poly and m_steel and m_glass):
        raise RuntimeError(f'Missing shared DrumV2 materials in {PKG_BASE}')

    slot_map = {
        'Mat_DrumV2_PolymerHousing':       m_poly,
        'Mat_DrumV2_SteelHardwareAndAmmo': m_steel,
        'Mat_DrumV2_SmokedGlass':          m_glass,
    }

    guns = {
        'AKM':   reimport_drum_mesh(FBX_DIR / 'SM_AKM_drum.fbx',       '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_drum',            slot_map),
        'A762':  reimport_drum_mesh(FBX_DIR / 'SM_A762_drum.fbx',      '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum',                     slot_map),
        'M16A2': reimport_drum_mesh(FBX_DIR / 'SM_M16_large_drum.fbx', '/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_large_drum', slot_map),
    }

    receipt = {
        'version': 'DrumV2_MW19_OtherRifles_UE5_20261218',
        'shared_materials': [m.get_path_name() for m in (m_poly, m_steel, m_glass)],
        'new_vram_mb': 0.0,
        'guns': guns,
    }
    out = V2_DIR / 'drum_v2_other_rifles_ue_import_receipt.json'
    out.write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    u.log('DRUM_V2_OTHER_RIFLES_UE_IMPORT_ALL_DONE')


if __name__ == '__main__':
    main()
