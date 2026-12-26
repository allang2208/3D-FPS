r"""V2 Visual Polish UE 5.8 Headless Import:
1. SHA-256 backups SK_AKM_BlackFalcon_FactoryIrons.uasset.
2. Re-imports all 32 polished silky-anodized 2K PBR textures + refreshes 8 MI_LegIron_* instances.
3. Upgrades /Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons from SK_AKM_Aegis_CleanRail.fbx
   (strips protruding Soviet rear tangent leaf & front sight post while preserving exact SK_M4_HK416_Skeleton,
   exact 6 MaterialSlotNames, and live BareSkinV9 arm slots matching modular_outfits.json!).
4. Upgrades /Game/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny from polished pearl-ivory+gold
   SK_M16_DawnVerdict_Manny_V2.fbx (exact arm slots [8, 9], slot [10] MI_LegIron_M16Dawn, 4 Non-Nanite LODs).
"""
import hashlib, json, re, shutil
from pathlib import Path
import unreal as u

ROOT     = Path(r"D:\FPS3D\FPSGAME")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryIronSightAudit_20261225")
TEX_DIR  = PROD_DIR / "Textures"
FBX_DIR  = PROD_DIR / "FBX"
BKP_DIR  = PROD_DIR / "Backup_BeforeFix"
BKP_DIR.mkdir(parents=True, exist_ok=True)

GAME_ROOT = "/Game/Weapons/LegendaryIronSights_20261225"
GAME_TEX  = f"{GAME_ROOT}/Textures"
GAME_MAT  = f"{GAME_ROOT}/Materials"
THEMES_ALL = [
    "M4Frost", "M4Energy", "AKMFireLance", "AKMAegis",
    "ASH12Eclipse", "ASH12RoseLine", "M16Astral", "M16Dawn",
]

E    = u.EditorAssetLibrary
A    = u.AssetToolsHelpers.get_asset_tools()
L    = u.MaterialEditingLibrary
SKE  = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
G    = u.GeometryScript_AssetUtils
GM   = u.GeometryScript_Materials
GED  = u.GeometryScript_MeshEdits
GQ   = u.GeometryScript_MeshQueries
GUV  = u.GeometryScript_UVs
SAVE = u.EditorLoadingAndSavingUtils

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""): h.update(ch)
    return h.hexdigest()

def persist(obj):
    obj.modify()
    pkg = obj.get_outermost()
    if not (SAVE.save_packages([pkg], False) or E.save_loaded_asset(obj, False)):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj

def backup_aegis_sk():
    src = ROOT / "Content/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons.uasset"
    dst = BKP_DIR / src.name
    mpath = BKP_DIR / "backup_manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
    if not dst.exists():
        shutil.copy2(src, dst)
        manifest[src.name] = {
            "original_path": str(src), "backup_path": str(dst),
            "bytes": dst.stat().st_size, "sha256": sha256_file(dst),
        }
        mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        u.log(f"BACKUP_CREATED: {src.name} ({dst.stat().st_size:,} bytes)")
    else:
        u.log(f"BACKUP_EXISTS: {src.name}")

def reimport_all_v2_textures():
    for th in THEMES_ALL:
        for kind in ("BaseColor", "ORM", "NormalDX", "Emissive"):
            tname = f"T_LegIron_{th}_{kind}_2K"
            fp = TEX_DIR / f"{tname}.png"
            task = u.AssetImportTask()
            task.filename = str(fp)
            task.destination_path = GAME_TEX
            task.destination_name = tname
            task.automated = True
            task.replace_existing = True
            task.save = False
            A.import_asset_tasks([task])
            tx = u.load_asset(f"{GAME_TEX}/{tname}")
            tx.set_editor_property("never_stream", False)
            tx.set_editor_property("virtual_texture_streaming", False)
            if kind == "BaseColor":
                tx.set_editor_property("srgb", True)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
                tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
                tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
            elif kind == "ORM":
                tx.set_editor_property("srgb", False)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
                tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
            elif kind == "NormalDX":
                tx.set_editor_property("srgb", False)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
                tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
                try: tx.set_editor_property("flip_green_channel", False)
                except Exception: pass
            elif kind == "Emissive":
                tx.set_editor_property("srgb", True)
                tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
                tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
            persist(tx)
        mi = u.load_asset(f"{GAME_MAT}/MI_LegIron_{th}")
        L.update_material_instance(mi)
        persist(mi)
        u.log(f"REIMPORTED_V2_TEX_AND_MI: {th}")

def upgrade_akm_aegis_clean_rail_sk():
    fbx_path = FBX_DIR / "SK_AKM_Aegis_CleanRail.fbx"
    assert fbx_path.exists(), f"Missing {fbx_path}"
    ref_sk = u.load_asset("/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative")
    skel   = u.load_asset("/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton")
    dst_dir = "/Game/Weapons/AKMBlackFalcon/R2"
    dst_name = "SK_AKM_BlackFalcon_FactoryIrons"
    dst_pkg = f"{dst_dir}/{dst_name}"

    old_sk = u.load_asset(dst_pkg)
    old_arm_indices = [i for i, m in enumerate(old_sk.materials) if "Manny" in str(m.material_slot_name)]
    ref_mat_map = {str(m.material_slot_name): m.material_interface for m in ref_sk.materials}

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    opts.reset_to_fbx_on_material_conflict = True
    opts.skeleton = skel
    sdata = opts.skeletal_mesh_import_data
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sdata.set_editor_property("update_skeleton_reference_pose", False)
    sdata.set_editor_property("use_t0_as_ref_pose", False)
    sdata.set_editor_property("import_morph_targets", False)
    sdata.set_editor_property("preserve_smoothing_groups", True)
    sdata.set_editor_property("reorder_material_to_fbx_order", True)

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dst_dir
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])

    sk = u.load_asset(dst_pkg)
    assert sk and sk.get_editor_property("skeleton") == skel
    sk_mats = list(sk.get_editor_property("materials"))
    for i, slot in enumerate(sk_mats):
        sname = str(slot.material_slot_name)
        assert sname in ref_mat_map, f"Unexpected slot on AEGIS base: {sname}"
        slot.material_interface = ref_mat_map[sname]
        sk_mats[i] = slot
    sk.set_editor_property("materials", sk_mats)
    new_arm_indices = [i for i, m in enumerate(sk.materials) if "Manny" in str(m.material_slot_name)]
    u.log(f"AKM_AEGIS_CLEAN_SK: old_arms={old_arm_indices} new_arms={new_arm_indices} slots={[(i, str(m.material_slot_name)) for i, m in enumerate(sk.materials)]}")
    assert new_arm_indices == old_arm_indices, f"Arm slot index drift! {new_arm_indices} vs {old_arm_indices}"
    persist(sk)

def upgrade_m16_dawn_v2_polished():
    M16_SKEL_PATH   = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny_Skeleton"
    M16_SRC_SK_PATH = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny"
    DV_GAME         = "/Game/Weapons/M16A2/DawnVerdict_20261214"
    DST_SK_PATH     = f"{DV_GAME}/SK_M16_DawnVerdict_Manny"
    LOD_POLICY_PATH = f"{DV_GAME}/DA_M16_DawnVerdict_LODSettings"
    V2_FBX          = FBX_DIR / "SK_M16_DawnVerdict_Manny_V2.fbx"
    mi_dawn         = u.load_asset(f"{GAME_MAT}/MI_LegIron_M16Dawn")

    m16_skel = u.load_asset(M16_SKEL_PATH)
    src_sk   = u.load_asset(M16_SRC_SK_PATH)
    dst_sk   = u.load_asset(DST_SK_PATH)
    lod_pol  = u.load_asset(LOD_POLICY_PATH)
    live_mat_by_name = {str(m.material_slot_name): m.material_interface for m in dst_sk.materials}
    live_mat_by_name["MI_LegIron_M16Dawn"] = mi_dawn

    canon_names = [
        "M_M16_Magazine", "M_M16_Flash_Hider", "M_M16_PistolGrip", "M_M16_Stock",
        "MI_M16Dawn_Body", "MI_M16Dawn_Handguard", "M_M16Dawn_Crystal", "M_M16Dawn_Emissive",
        "MI_Manny_01", "MI_Manny_02", "MI_LegIron_M16Dawn",
    ]
    CUSTOM_SLOTS = ["MI_M16Dawn_Body", "MI_M16Dawn_Handguard", "M_M16Dawn_Crystal", "M_M16Dawn_Emissive", "MI_LegIron_M16Dawn"]
    KEEP_SRC_SLOTS = ["M_M16_Magazine", "M_M16_Flash_Hider", "M_M16_PistolGrip", "M_M16_Stock", "MI_Manny_01", "MI_Manny_02"]
    bound_mats = [live_mat_by_name[nm] for nm in canon_names]

    temp_name = "SK_M16_DawnVerdict_TempV2P"
    temp_path = f"{DV_GAME}/{temp_name}"
    if E.does_asset_exist(temp_path): E.delete_asset(temp_path)

    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opt.import_as_skeletal = True; opt.import_mesh = True; opt.import_animations = False
    opt.import_materials = False; opt.import_textures = False; opt.create_physics_asset = False
    opt.skeleton = m16_skel
    opt.skeletal_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    opt.skeletal_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    opt.skeletal_mesh_import_data.set_editor_property("use_t0_as_ref_pose", False)

    task = u.AssetImportTask()
    task.filename = str(V2_FBX); task.destination_path = DV_GAME; task.destination_name = temp_name
    task.automated = True; task.replace_existing = True; task.replace_existing_settings = True; task.save = False
    task.options = opt; task.factory = u.FbxFactory()
    A.import_asset_tasks([task])
    fbx_sk = u.load_asset(temp_path)

    dm_dst, _  = G.copy_mesh_from_skeletal_mesh(fbx_sk, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False), u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0))
    dm_base, _ = G.copy_mesh_from_skeletal_mesh(src_sk, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False), u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0))

    fbx_slot_names = [re.sub(r"[._]\d{3}$", "", str(s.material_slot_name)) for s in fbx_sk.materials]
    for idx, nm in enumerate(fbx_slot_names):
        if nm not in CUSTOM_SLOTS: GM.delete_triangles_by_material_id(dm_dst, idx, True)
    src_slot_names = [str(s.material_slot_name) for s in src_sk.materials]
    for idx, nm in enumerate(src_slot_names):
        if nm not in KEEP_SRC_SLOTS: GM.delete_triangles_by_material_id(dm_base, idx, True)

    target_uvs = max(int(GQ.get_num_uv_sets(dm_dst)), int(GQ.get_num_uv_sets(dm_base)))
    if int(GQ.get_num_uv_sets(dm_dst)) < target_uvs: GUV.set_num_uv_sets(dm_dst, target_uvs)
    if int(GQ.get_num_uv_sets(dm_base)) < target_uvs: GUV.set_num_uv_sets(dm_base, target_uvs)

    for idx, nm in enumerate(src_slot_names):
        if nm in KEEP_SRC_SLOTS: GM.remap_material_i_ds(dm_base, idx, 1000 + canon_names.index(nm))
    for i in range(len(canon_names)): GM.remap_material_i_ds(dm_base, 1000 + i, i)
    for idx, nm in enumerate(fbx_slot_names):
        if nm in CUSTOM_SLOTS: GM.remap_material_i_ds(dm_dst, idx, 1000 + canon_names.index(nm))
    for i in range(len(canon_names)): GM.remap_material_i_ds(dm_dst, 1000 + i, i)

    GED.append_mesh(dm_base, dm_dst, u.Transform(), True)
    write_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True, new_materials=bound_mats, new_material_slot_names=canon_names,
        enable_recompute_normals=False, enable_recompute_tangents=True, enable_remove_degenerates=False,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, out3 = G.copy_mesh_to_skeletal_mesh(dm_base, dst_sk, write_opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
    assert out3 == u.GeometryScriptOutcomePins.SUCCESS
    E.delete_asset(temp_path)
    dst_sk.set_editor_property("physics_asset", None)
    dst_sk.set_editor_property("lod_settings", lod_pol)
    b0 = SKE.get_lod_build_settings(dst_sk, 0)
    b0.set_editor_property("use_full_precision_u_vs", True)
    b0.set_editor_property("use_high_precision_tangent_basis", True)
    b0.set_editor_property("recompute_normals", False)
    b0.set_editor_property("recompute_tangents", True)
    SKE.set_lod_build_settings(dst_sk, 0, b0)
    assert SKE.regenerate_lod(dst_sk, 4, True, False)
    for li in range(int(SKE.get_lod_count(dst_sk))):
        bli = SKE.get_lod_build_settings(dst_sk, li)
        bli.set_editor_property("use_full_precision_u_vs", True)
        bli.set_editor_property("use_high_precision_tangent_basis", True)
        bli.set_editor_property("recompute_normals", False)
        bli.set_editor_property("recompute_tangents", True)
        SKE.set_lod_build_settings(dst_sk, li, bli)
    persist(dst_sk)
    slot_dump = [(i, str(m.material_slot_name)) for i, m in enumerate(dst_sk.materials)]
    assert slot_dump[8][1] == "MI_Manny_01" and slot_dump[9][1] == "MI_Manny_02" and slot_dump[10][1] == "MI_LegIron_M16Dawn"
    u.log(f"M16_DAWN_V2_POLISHED_OK: lods={int(SKE.get_lod_count(dst_sk))} slots={slot_dump}")

def main():
    p_fbx = u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.FBX")
    p_tex = u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.Texture")
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")
    try:
        backup_aegis_sk()
        reimport_all_v2_textures()
        upgrade_akm_aegis_clean_rail_sk()
        upgrade_m16_dawn_v2_polished()
        u.log("POLISH_V2_UE5_IMPORT_COMPLETE")
    finally:
        u.SystemLibrary.execute_console_command(None, f"Interchange.FeatureFlags.Import.FBX {p_fbx}")
        u.SystemLibrary.execute_console_command(None, f"Interchange.FeatureFlags.Import.Texture {p_tex}")

if __name__ == "__main__":
    main()
