"""Headless UE 5.8 re-importer for fixed outward-normal VGR-90S 4K PBR textures + ALL 19 weapon SM_VGR90S_* StaticMeshes.
Leaves SM_SVF4K_* and M_VGR90S_VerticalGrip material graph 100% untouched.
"""
from pathlib import Path
import json
import unreal as u

R2_DIR = Path(r'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/VerticalGrips_20261220/Model_R2')
M870_FIX = Path(r'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M870_MW19_GMod_20261221/Game_R1/Attachments_Fix/SM_VGR90S_M870')
BASE = '/Game/Weapons/VerticalGrips_20261220'

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')


def import_tex(src_file: Path, dst_name: str, is_srgb: bool, comp: str, grp: str, is_norm: bool):
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = BASE + '/Textures'
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    AT.import_asset_tasks([task])
    tex = u.load_asset(f'{BASE}/Textures/{dst_name}')
    assert tex is not None, f'Texture load failed: {dst_name}'
    tex.set_editor_property('srgb', is_srgb)
    tex.set_editor_property('compression_settings', getattr(u.TextureCompressionSettings, comp))
    tex.set_editor_property('lod_group', getattr(u.TextureGroup, grp))
    tex.set_editor_property('never_stream', False)
    if is_norm:
        tex.set_editor_property('flip_green_channel', False)
    if hasattr(tex, 'update_resource'):
        tex.update_resource()
    tex.modify()
    assert EAL.save_loaded_asset(tex, False), f'Save failed: {dst_name}'
    print(f'TEX_UPDATED {BASE}/Textures/{dst_name}', flush=True)


def import_sm_3lod(asset_name: str, fbx_files: list, mat, screen_sizes):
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
    task.destination_path = BASE + '/Meshes'
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    AT.import_asset_tasks([task])
    ue_path = f'{BASE}/Meshes/{asset_name}'
    mesh = u.load_asset(ue_path)
    assert mesh is not None, f'StaticMesh load failed: {ue_path}'
    for j, fbx_j in enumerate(fbx_files[1:], 1):
        assert SM_SUB.import_lod(mesh, j, str(fbx_j)) == j, f'LOD {j} failed: {ue_path}'
    assert SM_SUB.set_lod_screen_sizes(mesh, list(screen_sizes)), f'Screen sizes failed: {ue_path}'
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
    for si in range(len(mesh.static_materials)):
        mesh.set_material(si, mat)
    mesh.modify()
    assert EAL.save_loaded_asset(mesh, False), f'Save failed: {ue_path}'
    tris0 = int(mesh.get_num_triangles(0))
    assert tris0 >= 5038, f'STALE OLD MESH DETECTED on {ue_path}: tris0={tris0} < 5038!'
    print(f'SM_UPDATED {ue_path:58s} | LODs={mesh.get_num_lods()} tris0={tris0}', flush=True)
    return {'ue_path': ue_path, 'lods': int(mesh.get_num_lods()), 'tris0': tris0}


def main():
    # 1. Re-import 3 re-baked 4K VGR-90S PBR textures
    tex_dir = R2_DIR / 'Textures'
    for suffix, is_srgb, comp, grp, is_n in (
        ('BaseColor', True,  'TC_DEFAULT',   'TEXTUREGROUP_WEAPON', False),
        ('NormalDX',  False, 'TC_NORMALMAP', 'TEXTUREGROUP_WEAPON_NORMAL_MAP', True),
        ('ORM',       False, 'TC_MASKS',     'TEXTUREGROUP_WEAPON', False),
    ):
        nm = f'T_VGR90S_VerticalGrip_{suffix}_4K'
        import_tex(tex_dir / f'{nm}.png', nm, is_srgb, comp, grp, is_n)

    mat = u.load_asset(BASE + '/Materials/M_VGR90S_VerticalGrip')
    assert mat is not None, 'Missing M_VGR90S_VerticalGrip'

    # 2. Re-import all 19 SM_VGR90S_* weapon variants (18 fitted + M870 curved-rail)
    man = json.loads((R2_DIR / 'VerticalGrips_manifest.json').read_text(encoding='utf-8'))
    receipt = {'textures': 3, 'meshes': []}
    for key, row in man['vgr90s'].items():
        if key == 'M870':
            fbxs = [M870_FIX / f'SM_VGR90S_M870_LOD{j}.fbx' for j in range(3)]
            ss = [1.0, 0.065, 0.022]
        else:
            fbxs = [R2_DIR / f['file'] for f in row['files']]
            ss = [1.0, 0.065, 0.020]
        receipt['meshes'].append(import_sm_3lod(row['asset_name'], fbxs, mat, ss))

    rc_path = R2_DIR / 'ue_vgr90s_normalfix_receipt.json'
    rc_path.write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print(f'VGR90S_ALL19_UE_REIMPORT_DONE count={len(receipt["meshes"])} receipt={rc_path}', flush=True)


if __name__ == '__main__':
    main()
