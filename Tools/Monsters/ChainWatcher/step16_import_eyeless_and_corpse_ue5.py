"""Step 16: UE 5.8 Headless (-NullRHI) Importer for:
  1. Upgraded SK_ChainWatcher (LanternHusk V3.7b zero-spike clamped Chaos Cloth)
  2. 100% Cloth-Free /Game/Monsters/ChainWatcher/CorpseFollow/SK_ChainWatcher_CorpseFollow (3 LODs, 0 ClothingAssets!)
  3. /Game/Monsters/ChainWatcher/Eyeless/SK_EyelessWatcher (3 LODs, shared SK_ChainWatcher_Skeleton & PA, unified SM6 material + zero-spike Chaos Cloth)
  4. 100% Cloth-Free /Game/Monsters/ChainWatcher/Eyeless/CorpseFollow/SK_EyelessWatcher_CorpseFollow (3 LODs, 0 ClothingAssets!)

ALL assets sit under AlwaysCook /Game/Monsters/ChainWatcher/ and reuse shared SK_ChainWatcher_Skeleton,
SK_ChainWatcher_PhysicsAsset, all 8 60fps animations, and all iron/cloth/lantern materials (+0 MB anim/prop VRAM!).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

CW_EXP_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/Exports")
EY_ROOT    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/EyelessWatcher")
EY_TEX_DIR = EY_ROOT / "Textures"
EY_EXP_DIR = EY_ROOT / "Exports"
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/EyelessWatcher/V1_UE5Import")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt.json"

CW_ROOT  = "/Game/Monsters/ChainWatcher"
CW_MAT   = f"{CW_ROOT}/Materials"
EY_UE    = f"{CW_ROOT}/Eyeless"
EY_TEX   = f"{EY_UE}/Textures"
EY_MAT   = f"{EY_UE}/Materials"
LH_MAT   = "/Game/Monsters/LanternHusk/Materials"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    print(f"[UE-SAVED] {label:48s} -> {asset.get_path_name()}", flush=True)


def import_texture(src_file: Path, dest_dir: str, asset_name: str, is_srgb: bool, comp, max_size=4096, is_normal=False):
    if not src_file.exists():
        raise FileNotFoundError(src_file)
    EAL.make_directory(dest_dir)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = must_load(f"{dest_dir}/{asset_name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    save_strict(tex, asset_name)
    return tex


def build_eyeless_body_material(tex_bc, tex_orm, tex_n) -> u.Material:
    EAL.make_directory(EY_MAT)
    full = f"{EY_MAT}/M_EyelessWatcher_Body"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_EyelessWatcher_Body", EY_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    try:
        MEL.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    except Exception:
        pass

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, -260)
    n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, 20)
    n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, 300)
    n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -340, 40)
    n_r_clamp.set_editor_property("min_default", 0.20)
    n_r_clamp.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    MEL.connect_material_property(n_bc,      "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm,     "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm,     "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm,     "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    save_strict(mat, "M_EyelessWatcher_Body")
    return mat


def import_shared_skel_mesh(
    fbx_lod0: Path,
    fbx_lod1: Path,
    fbx_lod2: Path,
    dest_dir: str,
    asset_name: str,
    shared_skel,
    shared_pa,
    slot_map: dict,
    bind_cloth: bool,
):
    for f in (fbx_lod0, fbx_lod1, fbx_lod2):
        if not f.exists():
            raise FileNotFoundError(f)
    EAL.make_directory(dest_dir)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    opts.skeleton = shared_skel

    sd = opts.skeletal_mesh_import_data
    sd.set_editor_property("convert_scene", True)
    sd.set_editor_property("convert_scene_unit", True)
    sd.set_editor_property("import_uniform_scale", 1.0)
    sd.set_editor_property("use_t0_as_ref_pose", True)
    sd.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    try:
        sd.set_editor_property("preserve_smoothing_groups", True)
    except Exception:
        pass

    task = u.AssetImportTask()
    task.filename = str(fbx_lod0)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    sk = must_load(f"{dest_dir}/{asset_name}")
    sk.set_editor_property("enable_per_poly_collision", False)
    sk.set_editor_property("physics_asset", shared_pa)

    build0 = SK_SUB.get_lod_build_settings(sk, 0)
    build0.set_editor_property("recompute_normals", False)
    build0.set_editor_property("recompute_tangents", True)
    build0.set_editor_property("use_mikk_t_space", True)
    build0.set_editor_property("use_full_precision_u_vs", True)
    SK_SUB.set_lod_build_settings(sk, 0, build0)

    lods = [{"lod": 0, "verts": int(SK_SUB.get_num_verts(sk, 0))}]
    for lod_idx, lf in ((1, fbx_lod1), (2, fbx_lod2)):
        r = SK_SUB.import_lod(sk, lod_idx, str(lf))
        if int(r) < 0:
            raise RuntimeError(f"{asset_name} LOD{lod_idx} import failed: {r}")
        lods.append({"lod": lod_idx, "verts": int(SK_SUB.get_num_verts(sk, lod_idx))})
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    slots = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    bound_slots = []
    for i, sl in enumerate(slots):
        imp_name = str(sl.get_editor_property("imported_material_slot_name"))
        cur_name = str(sl.material_slot_name)
        key = imp_name if (imp_name and imp_name != "None") else cur_name
        matched = None
        for k, pair in slot_map.items():
            if k in key:
                matched = pair
                break
        if not matched:
            raise RuntimeError(f"{asset_name} unmatched material slot[{i}]: imp={imp_name}, cur={cur_name}")
        sl.set_editor_property("material_slot_name", u.Name(matched[0]))
        sl.set_editor_property("material_interface", matched[1])
        new_mats.append(sl)
        bound_slots.append({"slot": matched[0], "asset": matched[1].get_path_name()})
    sk.set_editor_property("materials", new_mats)

    cloth_ok = False
    if bind_cloth:
        cloth_ok = bool(u.ChainWatcherMonster.prepare_chain_watcher_loincloth_cloth(sk))
        if not cloth_ok:
            raise RuntimeError(f"{asset_name} PrepareChainWatcherLoinclothCloth FAILED!")

    cloth_count = len(list(sk.get_editor_property("mesh_clothing_assets")))
    b = sk.get_bounds()
    o, e = b.origin, b.box_extent
    h_cm = round(float(2.0 * e.z), 2)
    print(f"[UE-IMPORT] {asset_name}: height={h_cm}cm lods={lods} cloths={cloth_count} cloth_baked={cloth_ok}", flush=True)
    if not bind_cloth and cloth_count != 0:
        raise RuntimeError(f"{asset_name} CorpseFollow MUST have 0 clothing assets, got {cloth_count}!")

    save_strict(sk, asset_name)
    return {
        "path": sk.get_path_name(),
        "height_cm": h_cm,
        "lods": lods,
        "cloth_count": cloth_count,
        "bound_slots": bound_slots,
    }


def main():
    t0 = time.time()

    shared_sk   = must_load(f"{CW_ROOT}/SK_ChainWatcher")
    shared_skel = shared_sk.get_editor_property("skeleton")
    shared_pa   = shared_sk.get_editor_property("physics_asset")

    # 1. Re-bake live SK_ChainWatcher with upgraded V3.7b zero-spike clamped Chaos Cloth!
    cw_cloth_ok = bool(u.ChainWatcherMonster.prepare_chain_watcher_loincloth_cloth(shared_sk))
    if not cw_cloth_ok:
        raise RuntimeError("SK_ChainWatcher upgraded cloth bake FAILED!")
    save_strict(shared_sk, "SK_ChainWatcher (Upgraded Clamped Cloth)")

    mat_cw_body  = must_load(f"{CW_MAT}/M_ChainWatcher_Body")
    mat_cw_eye   = must_load(f"{CW_MAT}/M_ChainWatcher_Eyeball")
    mat_iron     = must_load(f"{CW_MAT}/M_ChainWatcher_ForgedIron")
    mat_loin     = must_load(f"{CW_MAT}/M_ChainWatcher_Loincloth")
    mi_glass     = must_load(f"{LH_MAT}/MI_LanternHusk_CrackedGlass")
    mi_core      = must_load(f"{LH_MAT}/MI_LanternHusk_ArcaneCore")
    mi_hand      = must_load(f"{LH_MAT}/MI_LanternHusk_SeveredHand")

    # 2. Import 100% Cloth-Free SK_ChainWatcher_CorpseFollow
    cw_corpse_slots = {
        "M_ChainWatcher_Body":         ("M_ChainWatcher_Body",         mat_cw_body),
        "M_ChainWatcher_Eyeball":      ("M_ChainWatcher_Eyeball",      mat_cw_eye),
        "M_ChainWatcher_ForgedIron":   ("M_ChainWatcher_ForgedIron",   mat_iron),
        "M_ChainWatcher_Loincloth":    ("M_ChainWatcher_Loincloth",    mat_loin),
        "M_ChainWatcher_CrackedGlass": ("M_ChainWatcher_CrackedGlass", mi_glass),
        "M_ChainWatcher_ArcaneCore":   ("M_ChainWatcher_ArcaneCore",   mi_core),
        "M_ChainWatcher_SeveredHand":  ("M_ChainWatcher_SeveredHand",  mi_hand),
    }
    cw_corpse_info = import_shared_skel_mesh(
        CW_EXP_DIR / "SK_ChainWatcher_CorpseFollow_LOD0.fbx",
        CW_EXP_DIR / "SK_ChainWatcher_CorpseFollow_LOD1.fbx",
        CW_EXP_DIR / "SK_ChainWatcher_CorpseFollow_LOD2.fbx",
        f"{CW_ROOT}/CorpseFollow",
        "SK_ChainWatcher_CorpseFollow",
        shared_skel,
        shared_pa,
        cw_corpse_slots,
        bind_cloth=False,
    )

    # 3. Import EyelessWatcher unified 4K PBR textures + SM6 material
    ey_bc  = import_texture(EY_TEX_DIR / "T_EyelessWatcher_Body_BC.png",  EY_TEX, "T_EyelessWatcher_Body_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   4096, False)
    ey_n   = import_texture(EY_TEX_DIR / "T_EyelessWatcher_Body_N.png",   EY_TEX, "T_EyelessWatcher_Body_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 4096, True)
    ey_orm = import_texture(EY_TEX_DIR / "T_EyelessWatcher_Body_ORM.png", EY_TEX, "T_EyelessWatcher_Body_ORM", False, u.TextureCompressionSettings.TC_MASKS,     4096, False)
    mat_ey_body = build_eyeless_body_material(ey_bc, ey_orm, ey_n)

    ey_slots = {
        "M_EyelessWatcher_Body":            ("M_EyelessWatcher_Body",            mat_ey_body),
        "M_ChainWatcher_ForgedIron":        ("M_ChainWatcher_ForgedIron",        mat_iron),
        "M_ChainWatcher_LoinclothSimProxy": ("M_ChainWatcher_LoinclothSimProxy", mat_loin),
        "M_ChainWatcher_Loincloth":         ("M_ChainWatcher_Loincloth",         mat_loin),
        "M_ChainWatcher_CrackedGlass":      ("M_ChainWatcher_CrackedGlass",      mi_glass),
        "M_ChainWatcher_ArcaneCore":        ("M_ChainWatcher_ArcaneCore",        mi_core),
        "M_ChainWatcher_SeveredHand":       ("M_ChainWatcher_SeveredHand",       mi_hand),
    }

    # 4. Import live SK_EyelessWatcher + 100% cloth-free SK_EyelessWatcher_CorpseFollow
    ey_live_info = import_shared_skel_mesh(
        EY_EXP_DIR / "SK_EyelessWatcher_LOD0.fbx",
        EY_EXP_DIR / "SK_EyelessWatcher_LOD1.fbx",
        EY_EXP_DIR / "SK_EyelessWatcher_LOD2.fbx",
        EY_UE,
        "SK_EyelessWatcher",
        shared_skel,
        shared_pa,
        ey_slots,
        bind_cloth=True,
    )
    ey_corpse_info = import_shared_skel_mesh(
        EY_EXP_DIR / "SK_EyelessWatcher_CorpseFollow_LOD0.fbx",
        EY_EXP_DIR / "SK_EyelessWatcher_CorpseFollow_LOD1.fbx",
        EY_EXP_DIR / "SK_EyelessWatcher_CorpseFollow_LOD2.fbx",
        f"{EY_UE}/CorpseFollow",
        "SK_EyelessWatcher_CorpseFollow",
        shared_skel,
        shared_pa,
        ey_slots,
        bind_cloth=False,
    )

    receipt = {
        "elapsed_s": round(time.time() - t0, 2),
        "cw_cloth_rebuilt": cw_cloth_ok,
        "cw_corpse": cw_corpse_info,
        "eyeless_live": ey_live_info,
        "eyeless_corpse": ey_corpse_info,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] STEP16_EYELESS_AND_CORPSEFOLLOW_UE5_IMPORT=PASS elapsed={receipt['elapsed_s']}s", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
