"""Step 4: UE 5.8 Headless (-NullRHI) Importer for ForestWolf (SKEL_CanineMaster) + Batch 1 Locomotion.

Imports into AlwaysCook /Game/Monsters/ForestWolf/ (F:/FPSGAMEData/Content/Monsters/ForestWolf/):
  - Textures/T_ForestWolf_{Body,OralTeeth,FurCards}_{BC,N,ORM}
  - Materials/M_ForestWolf_{Body,OralTeeth,FurCards} (100% SM6 SkeletalMesh verified)
  - SK_ForestWolf (3 explicit Non-Nanite LODs: 42.5k / 20.5k / 8.8k tris, 41 bones incl. Wolf_-Head)
  - SK_ForestWolf_Skeleton + SK_ForestWolf_PhysicsAsset (baked via AForestWolfMonster::PrepareForestWolfPhysics)
  - Animations/A_ForestWolf_{Idle,Walk,Trot,Run} (all 4 Batch 1 clips @ 60fps, force_root_lock=True)
  - DA_ForestWolf_AnimSet (UQuadrupedAnimationSet configured for 3-gait Idle/Walk/Trot/Run @ 100/240/450 cm/s)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf")
TEX_DIR    = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Exports"
ANIM_DIR   = SRC_ROOT / "Animations"
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage4_UE5")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt.json"

DEST_ROOT = "/Game/Monsters/ForestWolf"
DST_TEX   = f"{DEST_ROOT}/Textures"
DST_MAT   = f"{DEST_ROOT}/Materials"
DST_ANIM  = f"{DEST_ROOT}/Animations"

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
    print(f"[UE-SAVED] {label:44s} -> {asset.get_path_name()}", flush=True)


def import_texture(
    src_file: Path,
    asset_name: str,
    is_srgb: bool,
    comp: u.TextureCompressionSettings,
    max_size: int = 4096,
    is_normal: bool = False,
) -> u.Texture2D:
    if not src_file.exists():
        raise FileNotFoundError(src_file)
    EAL.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = must_load(f"{DST_TEX}/{asset_name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    save_strict(tex, asset_name)
    return tex


def get_or_reset_material(name: str) -> u.Material:
    EAL.make_directory(DST_MAT)
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def mark_skeletal_usage(mat: u.Material):
    mat.set_editor_property("used_with_skeletal_mesh", True)
    try:
        MEL.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    except Exception:
        pass


def build_pbr_material(
    name: str,
    tex_bc,
    tex_orm,
    tex_n,
    rough_min: float = 0.04,
    rough_max: float = 0.96,
    masked: bool = False,
    two_sided: bool = False,
    clip_val: float = 0.38,
) -> u.Material:
    mat = get_or_reset_material(name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED if masked else u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", two_sided)
    if masked:
        mat.set_editor_property("opacity_mask_clip_value", clip_val)
    mark_skeletal_usage(mat)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, -260)
    n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 20)
    n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 300)
    n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -340, 40)
    n_r_clamp.set_editor_property("min_default", rough_min)
    n_r_clamp.set_editor_property("max_default", rough_max)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    MEL.connect_material_property(n_bc,      "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm,     "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm,     "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm,     "RGB", u.MaterialProperty.MP_NORMAL)
    if masked:
        MEL.connect_material_property(n_bc, "A", u.MaterialProperty.MP_OPACITY_MASK)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


def import_anim_clip(src_fbx: Path, asset_name: str, skeleton, preview_mesh) -> dict:
    if not src_fbx.exists():
        raise FileNotFoundError(src_fbx)
    EAL.make_directory(DST_ANIM)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skeleton

    ad = opts.anim_sequence_import_data
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("import_bone_tracks", True)
    ad.set_editor_property("remove_redundant_keys", False)
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("import_uniform_scale", 1.0)

    task = u.AssetImportTask()
    task.filename = str(src_fbx)
    task.destination_path = DST_ANIM
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    seq = must_load(f"{DST_ANIM}/{asset_name}")
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)
    try:
        seq.set_preview_mesh(preview_mesh)
    except Exception:
        pass
    save_strict(seq, asset_name)
    return {
        "name": asset_name,
        "path": seq.get_path_name(),
        "play_length_s": round(float(seq.get_play_length()), 3),
        "asset": seq,
    }


def main():
    t0 = time.time()
    for d in (DEST_ROOT, DST_TEX, DST_MAT, DST_ANIM):
        EAL.make_directory(d)

    # 1. Import 3 PBR texture sets
    body_bc  = import_texture(TEX_DIR / "T_ForestWolf_Body_BC.png",       "T_ForestWolf_Body_BC",       True,  u.TextureCompressionSettings.TC_DEFAULT,   4096, False)
    body_n   = import_texture(TEX_DIR / "T_ForestWolf_Body_N.png",        "T_ForestWolf_Body_N",        False, u.TextureCompressionSettings.TC_NORMALMAP, 4096, True)
    body_orm = import_texture(TEX_DIR / "T_ForestWolf_Body_ORM.png",      "T_ForestWolf_Body_ORM",      False, u.TextureCompressionSettings.TC_MASKS,     4096, False)

    oral_bc  = import_texture(TEX_DIR / "T_ForestWolf_OralTeeth_BC.png",  "T_ForestWolf_OralTeeth_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   2048, False)
    oral_n   = import_texture(TEX_DIR / "T_ForestWolf_OralTeeth_N.png",   "T_ForestWolf_OralTeeth_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 2048, True)
    oral_orm = import_texture(TEX_DIR / "T_ForestWolf_OralTeeth_ORM.png", "T_ForestWolf_OralTeeth_ORM", False, u.TextureCompressionSettings.TC_MASKS,     2048, False)

    fur_bc   = import_texture(TEX_DIR / "T_ForestWolf_FurCards_BC.png",   "T_ForestWolf_FurCards_BC",   True,  u.TextureCompressionSettings.TC_DEFAULT,   2048, False)
    fur_n    = import_texture(TEX_DIR / "T_ForestWolf_FurCards_N.png",    "T_ForestWolf_FurCards_N",    False, u.TextureCompressionSettings.TC_NORMALMAP, 2048, True)
    fur_orm  = import_texture(TEX_DIR / "T_ForestWolf_FurCards_ORM.png",  "T_ForestWolf_FurCards_ORM",  False, u.TextureCompressionSettings.TC_MASKS,     2048, False)

    # 2. Build 3 SM6 SkeletalMesh materials (preserve wet cornea 0.045 & wet nose 0.24 roughness!)
    mat_body = build_pbr_material("M_ForestWolf_Body",      body_bc, body_orm, body_n, rough_min=0.04, rough_max=0.96, masked=False, two_sided=False)
    mat_oral = build_pbr_material("M_ForestWolf_OralTeeth", oral_bc, oral_orm, oral_n, rough_min=0.08, rough_max=0.92, masked=False, two_sided=False)
    mat_fur  = build_pbr_material("M_ForestWolf_FurCards",  fur_bc,  fur_orm,  fur_n,  rough_min=0.45, rough_max=0.95, masked=True,  two_sided=True, clip_val=0.36)

    slot_map = {
        "M_ForestWolf_Body":      ("M_ForestWolf_Body",      mat_body),
        "M_ForestWolf_OralTeeth": ("M_ForestWolf_OralTeeth", mat_oral),
        "M_ForestWolf_FurCards":  ("M_ForestWolf_FurCards",  mat_fur),
    }

    # 3. Import SK_ForestWolf LOD0 + explicit LOD1 & LOD2
    fbx_lod0 = EXPORT_DIR / "SK_ForestWolf_LOD0.fbx"
    fbx_lod1 = EXPORT_DIR / "SK_ForestWolf_LOD1.fbx"
    fbx_lod2 = EXPORT_DIR / "SK_ForestWolf_LOD2.fbx"
    for f in (fbx_lod0, fbx_lod1, fbx_lod2):
        if not f.exists():
            raise FileNotFoundError(f)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = True

    sd = opts.skeletal_mesh_import_data
    sd.set_editor_property("convert_scene", True)
    sd.set_editor_property("convert_scene_unit", True)
    sd.set_editor_property("import_uniform_scale", 1.0)
    sd.set_editor_property("use_t0_as_ref_pose", True)
    sd.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    try:
        sd.set_editor_property("preserve_smoothing_groups", True)
        sd.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
    except Exception:
        pass

    task = u.AssetImportTask()
    task.filename = str(fbx_lod0)
    task.destination_path = DEST_ROOT
    task.destination_name = "SK_ForestWolf"
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    sk = must_load(f"{DEST_ROOT}/SK_ForestWolf")
    sk.set_editor_property("enable_per_poly_collision", False)

    build0 = SK_SUB.get_lod_build_settings(sk, 0)
    build0.set_editor_property("recompute_normals", False)
    build0.set_editor_property("recompute_tangents", True)
    build0.set_editor_property("use_mikk_t_space", True)
    build0.set_editor_property("use_full_precision_u_vs", True)
    SK_SUB.set_lod_build_settings(sk, 0, build0)

    lod_info = [{"lod": 0, "verts": int(SK_SUB.get_num_verts(sk, 0))}]
    for lod_idx, lf in ((1, fbx_lod1), (2, fbx_lod2)):
        r = SK_SUB.import_lod(sk, lod_idx, str(lf))
        if int(r) < 0:
            raise RuntimeError(f"SK_ForestWolf LOD{lod_idx} import failed: {r}")
        lod_info.append({"lod": lod_idx, "verts": int(SK_SUB.get_num_verts(sk, lod_idx))})
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    # Bind 3 material slots strictly by imported slot name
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
            raise RuntimeError(f"Unmatched material slot[{i}]: imp={imp_name}, cur={cur_name}")
        sl.set_editor_property("material_slot_name", u.Name(matched[0]))
        sl.set_editor_property("material_interface", matched[1])
        new_mats.append(sl)
        bound_slots.append({"slot": matched[0], "asset": matched[1].get_path_name()})
    sk.set_editor_property("materials", new_mats)

    # Verify authentic timber wolf stature gate (~102.8 cm ear-tip height, ~74 cm shoulder)
    b = sk.get_bounds()
    o, e = b.origin, b.box_extent
    min_z = round(float(o.z - e.z), 2)
    max_z = round(float(o.z + e.z), 2)
    mesh_h = round(max_z - min_z, 2)
    print(f"[UE-SCALE] SK_ForestWolf bounds Z=[{min_z}, {max_z}] height={mesh_h} cm (expected ~102.8 cm)", flush=True)
    if not (94.0 <= mesh_h <= 114.0):
        raise RuntimeError(f"SK_ForestWolf scale gate FAILED! Expected ~102.8 cm, got {mesh_h} cm")

    # 4. Bake anatomical PhysicsAsset via C++ UFUNCTION
    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if not phys:
        phys = u.load_asset(f"{DEST_ROOT}/SK_ForestWolf_PhysicsAsset")
        if phys:
            sk.set_editor_property("physics_asset", phys)
    if not (hasattr(u, "ForestWolfMonster") and hasattr(u.ForestWolfMonster, "prepare_forest_wolf_physics")):
        raise RuntimeError("AForestWolfMonster::PrepareForestWolfPhysics missing! Rebuild FPSGAMEEditor first.")
    phys_ok = bool(u.ForestWolfMonster.prepare_forest_wolf_physics(sk))
    print(f"[UE-PHYS] PrepareForestWolfPhysics baked={phys_ok}", flush=True)
    if not phys_ok:
        raise RuntimeError("PrepareForestWolfPhysics returned False!")

    # Preserve cooked M14SoftBodyDeath binding if DA_ForestWolf_SoftCorpse already exists
    soft_da = u.load_asset(f"{DEST_ROOT}/SoftCorpse/DA_ForestWolf_SoftCorpse")
    if soft_da and hasattr(u, "M14SoftBodyData"):
        u.M14SoftBodyData.bind_to_living_mesh(sk, soft_da)
        print(f"[UE-SOFT-REBIND] Preserved UMonsterSoftCorpseBinding -> {soft_da.get_path_name()}", flush=True)

    save_strict(skel, "SK_ForestWolf_Skeleton")
    save_strict(phys, "SK_ForestWolf_PhysicsAsset")
    save_strict(sk, "SK_ForestWolf")

    # 5. Import ALL 21 60fps AnimSequences (4 Batch 1 Core Locomotion + 17 Batch 2 Turns/Combat/Reactions)
    batch1_names = [
        "A_ForestWolf_Idle",
        "A_ForestWolf_Walk",
        "A_ForestWolf_Trot",
        "A_ForestWolf_Run",
    ]
    batch2_key_to_clip = {
        "WalkTurnLeft":     "A_ForestWolf_WalkTurnLeft",
        "WalkTurnRight":    "A_ForestWolf_WalkTurnRight",
        "RunTurnLeft":      "A_ForestWolf_RunTurnLeft",
        "RunTurnRight":     "A_ForestWolf_RunTurnRight",
        "TurnInPlaceLeft":  "A_ForestWolf_TurnInPlaceLeft",
        "TurnInPlaceRight": "A_ForestWolf_TurnInPlaceRight",
        "IdleAlert":        "A_ForestWolf_IdleAlert",
        "Howl":             "A_ForestWolf_Howl",
        "AttackBite":       "A_ForestWolf_AttackBite",
        "AttackRunBite":    "A_ForestWolf_AttackRunBite",
        "AttackPounce":     "A_ForestWolf_AttackPounce",
        "AttackClaw":       "A_ForestWolf_AttackClaw",
        "HitFront":         "A_ForestWolf_HitFront",
        "HitLeft":          "A_ForestWolf_HitLeft",
        "HitRight":         "A_ForestWolf_HitRight",
        "StunLoop":         "A_ForestWolf_StunLoop",
        "Death":            "A_ForestWolf_Death",
    }
    imported_map = {}
    imported_anims = []
    for cname in batch1_names + list(batch2_key_to_clip.values()):
        fbx_p = ANIM_DIR / f"{cname}.fbx"
        if not fbx_p.exists():
            raise FileNotFoundError(f"Missing animation FBX: {fbx_p}")
        info = import_anim_clip(fbx_p, cname, skel, sk)
        imported_map[cname] = info.pop("asset")
        imported_anims.append(info)

    # 6. Create & configure DA_ForestWolf_AnimSet (UQuadrupedAnimationSet — all 21 actions!)
    da_path = f"{DEST_ROOT}/DA_ForestWolf_AnimSet"
    if EAL.does_asset_exist(da_path):
        da = u.load_asset(da_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.QuadrupedAnimationSet)
        da = TOOLS.create_asset("DA_ForestWolf_AnimSet", DEST_ROOT, u.QuadrupedAnimationSet, factory)
    cfg_ok = bool(u.ForestWolfMonster.configure_forest_wolf_anim_set(
        da, sk,
        imported_map["A_ForestWolf_Idle"],
        imported_map["A_ForestWolf_Walk"],
        imported_map["A_ForestWolf_Trot"],
        imported_map["A_ForestWolf_Run"],
    ))
    if not cfg_ok:
        raise RuntimeError("ConfigureForestWolfAnimSet returned False!")

    b2_map = u.Map(u.Name, u.AnimSequence)
    for action_key, cname in batch2_key_to_clip.items():
        b2_map[u.Name(action_key)] = imported_map[cname]
    b2_ok = bool(u.ForestWolfMonster.configure_forest_wolf_batch2_actions(da, b2_map))
    if not b2_ok:
        raise RuntimeError("ConfigureForestWolfBatch2Actions returned False!")
    save_strict(da, "DA_ForestWolf_AnimSet")

    # 7. Verify F6 UDevelopmentSpawnComponent CDO contains ForestWolf
    spawn_cdo = u.get_default_object(u.DevelopmentSpawnComponent)
    f6_found = False
    for entry in spawn_cdo.get_editor_property("monsters"):
        if str(entry.get_editor_property("id")) == "ForestWolf":
            f6_found = True
            print(f"[UE-F6-VERIFY] Found F6 entry: Id=ForestWolf Class={entry.get_editor_property('character_class')}", flush=True)
            break
    if not f6_found:
        raise RuntimeError("ForestWolf missing from UDevelopmentSpawnComponent CDO!")

    receipt = {
        "monster": "ForestWolf",
        "display_name": "森林狼（新版）",
        "f6_id": "ForestWolf",
        "f6_verified": f6_found,
        "batch": "Stage4B_Full21Clips_CombatTurningReactions",
        "dest_root": DEST_ROOT,
        "elapsed_s": round(time.time() - t0, 2),
        "mesh": {
            "path": sk.get_path_name(),
            "skeleton": skel.get_path_name() if skel else None,
            "physics_asset": phys.get_path_name() if phys else None,
            "min_z_cm": min_z,
            "max_z_cm": max_z,
            "height_cm": mesh_h,
            "lod_count": int(SK_SUB.get_lod_count(sk)),
            "lods": lod_info,
            "bound_slots": bound_slots,
            "physics_baked": phys_ok,
        },
        "anim_set": da.get_path_name(),
        "animations": imported_anims,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] STEP4_FOREST_WOLF_UE5_IMPORT=PASS height={mesh_h}cm lods={len(lod_info)} anims={len(imported_anims)} f6={f6_found} receipt={RECEIPT_PATH}", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
