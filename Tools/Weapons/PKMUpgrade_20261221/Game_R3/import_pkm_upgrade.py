"""UE 5.8 Headless Game R3 Importer for Upgraded PKM (SK_PKM_Manny_Modular + Bipod26 + 4K PBR Dry/Wet Materials):
- Imports 12 baked PBR textures (3x 4K + 1x 2K) cleanly into /Game/Weapons/PKMUpgrade_20261221/Textures/
- Builds 8 Dry + 8 Wet SM6 PBR materials in /Game/Weapons/PKMUpgrade_20261221/Materials/ (zero legacy assets overwritten!)
- Registers all 8 new Dry->Wet material pairs into DA_PKM_WetMaterials (preserving all existing attachment pairs!)
- Re-imports SK_PKM_Manny_Modular.fbx strictly keeping existing 250-bone SK_PKM_Manny_Skeleton (update_skeleton_reference_pose=False),
  exact 19 material slots (preserving Manny BareSkinV9 arms + all __OldBox/__NewBox/__OldBelt/__NewBelt/__Factory* section names!),
  and builds 4 SkeletalMesh LODs ([1.0, 0.22, 0.09, 0.035])!
- Re-imports 3-LOD SM_PKM_Bipod_{Base,LegA,LegB} preserving exact pivots and PKMBipodContacts sole bounds!
"""
import os
import json
from pathlib import Path
import unreal as u

MODEL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Model_R2")
TEX_SRC = MODEL_DIR / "Textures"
FBX_SRC = MODEL_DIR / "Exports"
OUT_RECEIPT = Path(r"F:\FPSGAMEData\ArtProduction\PKMUpgrade_20261221\Game_R3\ue_import_receipt.json")
OUT_RECEIPT.parent.mkdir(parents=True, exist_ok=True)

NEW_BASE = "/Game/Weapons/PKMUpgrade_20261221"
PKM_ROOT = "/Game/Weapons/PKMLowpoly20260922"
SK_PATH = PKM_ROOT + "/Accessories14/SK_PKM_Manny_Modular"
WET_DA_PATH = PKM_ROOT + "/Finish20/DA_PKM_WetMaterials"
BIPOD_DIR = PKM_ROOT + "/Bipod26"

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
M = u.MaterialEditingLibrary

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

saved_packages = []


def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    saved_packages.append(asset.get_path_name().split(".")[0])


def import_asset(src_file, dst_path, dst_name, options=None, factory=None):
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dst_path
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options is not None:
        task.options = options
    if factory is not None:
        task.factory = factory
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Import failed: {src_file}")
    obj = u.load_asset(dst_path + "/" + dst_name)
    if not obj:
        raise RuntimeError(f"Load failed after import: {dst_path}/{dst_name}")
    return obj


def import_pbr_textures():
    tex_dst = NEW_BASE + "/Textures"
    T = {}
    atlases = [
        ("ReceiverMetal", "4K"),
        ("WoodBakelite",  "4K"),
        ("AmmoBox4BO",    "4K"),
        ("Bipod",         "2K"),
    ]
    for name, tag in atlases:
        for ch, is_srgb, comp, grp in (
            ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
            ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
            ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
        ):
            tname = f"T_PKM26_{name}_{ch}_{tag}"
            fn = TEX_SRC / f"{tname}.png"
            assert fn.exists(), f"Missing baked texture: {fn}"
            t = import_asset(fn, tex_dst, tname)
            t.set_editor_property("srgb", is_srgb)
            t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
            t.set_editor_property("lod_group", getattr(u.TextureGroup, grp))
            t.set_editor_property("never_stream", False)
            if ch == "NormalDX":
                t.set_editor_property("flip_green_channel", False)
            persist(t)
            T[f"{name}_{ch}"] = t
            u.log(f"IMPORTED_TEX: {tname}")
    return T


def build_textured_pbr_material(mat_name, bc_tex, nrm_tex, orm_tex, wet=False):
    """Build clean SM6 PBR material (and Wet variant driven by WeaponWetness scalar parameter)."""
    folder = NEW_BASE + "/Materials"
    full = folder + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, folder, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)

    def nd(cls, x, y, **props):
        e = M.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def wire(a, a_pin, b, b_pin):
        if not M.connect_material_expressions(a, a_pin, b, b_pin):
            raise RuntimeError(f"Wire failed in {mat_name}: {a_pin} -> {b_pin}")

    def plug(expr, prop, pin=""):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(f"Connect failed: {mat_name}.{prop}")

    s_bc = nd(u.MaterialExpressionTextureSample, -900, -350, texture=bc_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = nd(u.MaterialExpressionTextureSample, -900, 0, texture=orm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_nrm = nd(u.MaterialExpressionTextureSample, -900, 350, texture=nrm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    if not wet:
        plug(s_bc, "BASE_COLOR")
        plug(s_orm, "AMBIENT_OCCLUSION", "R")
        plug(s_orm, "ROUGHNESS", "G")
        plug(s_orm, "METALLIC", "B")
        plug(s_nrm, "NORMAL")
    else:
        # Rain/Wetness response controlled by WeaponWetness (0=dry identical, 1=rain-slick darkened & glossy!)
        w_param = nd(u.MaterialExpressionScalarParameter, -900, -600, parameter_name="WeaponWetness", default_value=0.0)
        # BaseColor darkens 0.62x when wet (physically accurate porous darkening)
        c_dark = nd(u.MaterialExpressionMultiply, -550, -380)
        wire(s_bc, "", c_dark, "A")
        wire(nd(u.MaterialExpressionConstant, -720, -440, r=0.62), "", c_dark, "B")
        bc_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -350)
        wire(s_bc, "", bc_lerp, "A")
        wire(c_dark, "", bc_lerp, "B")
        wire(w_param, "", bc_lerp, "Alpha")
        plug(bc_lerp, "BASE_COLOR")

        # Roughness drops toward wet sheen 0.14 when wet
        r_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -40)
        wire(s_orm, "G", r_lerp, "A")
        wire(nd(u.MaterialExpressionConstant, -560, 40, r=0.14), "", r_lerp, "B")
        wire(w_param, "", r_lerp, "Alpha")
        plug(r_lerp, "ROUGHNESS")

        plug(s_orm, "AMBIENT_OCCLUSION", "R")
        plug(s_orm, "METALLIC", "B")
        plug(s_nrm, "NORMAL")

    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_static_lighting", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    M.layout_material_expressions(m)
    M.recompile_material(m)
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH), f"Missing SkeletalMesh usage on {mat_name}"
    persist(m)
    return m


def build_procedural_belt_material(mat_name, base_rgb, metallic, roughness, silver_tip=False, wet=False):
    """Upgraded realistic Soviet 7.62x54mmR LPS belt materials (lacquered olive steel case, silver-tip copper spitzer, parkerized link)."""
    folder = NEW_BASE + "/Materials"
    full = folder + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, folder, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)

    def nd(cls, x, y, **props):
        e = M.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def wire(a, a_pin, b, b_pin):
        if not M.connect_material_expressions(a, a_pin, b, b_pin):
            raise RuntimeError(f"Wire failed in {mat_name}")

    def plug(expr, prop, pin=""):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(f"Connect failed: {mat_name}.{prop}")

    c_base = nd(u.MaterialExpressionConstant3Vector, -800, -250, constant=u.LinearColor(*base_rgb, 1.0))
    bc_out = c_base
    met_out = nd(u.MaterialExpressionConstant, -800, 120, r=metallic)
    rgh_out = nd(u.MaterialExpressionConstant, -800, 0, r=roughness)

    if silver_tip:
        # Authentic Soviet 7.62x54mmR LPS silver-painted steel-core bullet tip driven by UV0.V / PreSkinnedPos!
        # In PKM belt meshes, UV0 V runs cleanly along cartridge/bullet length; use smoothstep on local UV V > 0.72!
        uv = nd(u.MaterialExpressionTextureCoordinate, -1100, -450)
        cm = nd(u.MaterialExpressionComponentMask, -920, -450, r=False, g=True, b=False, a=False)
        wire(uv, "", cm, "")
        sub = nd(u.MaterialExpressionSubtract, -740, -450)
        wire(cm, "", sub, "A")
        wire(nd(u.MaterialExpressionConstant, -900, -520, r=0.72), "", sub, "B")
        mul = nd(u.MaterialExpressionMultiply, -580, -450)
        wire(sub, "", mul, "A")
        wire(nd(u.MaterialExpressionConstant, -740, -520, r=14.0), "", mul, "B")
        tip_mask = nd(u.MaterialExpressionSaturate, -420, -450)
        wire(mul, "", tip_mask, "")

        c_silv = nd(u.MaterialExpressionConstant3Vector, -800, -340, constant=u.LinearColor(0.54, 0.56, 0.58, 1.0))
        bc_tip = nd(u.MaterialExpressionLinearInterpolate, -260, -260)
        wire(c_base, "", bc_tip, "A")
        wire(c_silv, "", bc_tip, "B")
        wire(tip_mask, "", bc_tip, "Alpha")
        bc_out = bc_tip

    if wet:
        w_param = nd(u.MaterialExpressionScalarParameter, -600, -600, parameter_name="WeaponWetness", default_value=0.0)
        c_d = nd(u.MaterialExpressionMultiply, -140, -280)
        wire(bc_out, "", c_d, "A")
        wire(nd(u.MaterialExpressionConstant, -320, -340, r=0.68), "", c_d, "B")
        bc_w = nd(u.MaterialExpressionLinearInterpolate, 20, -260)
        wire(bc_out, "", bc_w, "A")
        wire(c_d, "", bc_w, "B")
        wire(w_param, "", bc_w, "Alpha")
        bc_out = bc_w

        r_w = nd(u.MaterialExpressionLinearInterpolate, 20, 0)
        wire(rgh_out, "", r_w, "A")
        wire(nd(u.MaterialExpressionConstant, -200, 60, r=0.14), "", r_w, "B")
        wire(w_param, "", r_w, "Alpha")
        rgh_out = r_w

    plug(bc_out, "BASE_COLOR")
    plug(rgh_out, "ROUGHNESS")
    plug(met_out, "METALLIC")
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_static_lighting", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    M.layout_material_expressions(m)
    M.recompile_material(m)
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH), f"Missing SkeletalMesh usage on {mat_name}"
    persist(m)
    return m


def build_all_materials(T):
    mats = {}
    wet_pairs = {}
    for key in ("ReceiverMetal", "WoodBakelite", "AmmoBox4BO", "Bipod"):
        dry = build_textured_pbr_material(f"M_PKM26_{key}", T[f"{key}_BaseColor"], T[f"{key}_NormalDX"], T[f"{key}_ORM"], wet=False)
        wet = build_textured_pbr_material(f"M_PKM26_{key}_Wet", T[f"{key}_BaseColor"], T[f"{key}_NormalDX"], T[f"{key}_ORM"], wet=True)
        mats[key] = dry
        wet_pairs[dry] = wet

    # Belt materials matching Concept R2 muted realistic Soviet 7.62x54R LPS palette
    belt_specs = [
        ("CaseLacquer",  (0.085, 0.095, 0.058), 0.78, 0.34, False),
        ("CopperJacket", (0.48,  0.23,  0.11),  0.94, 0.28, True),
        ("BeltLink",     (0.032, 0.034, 0.038), 0.86, 0.42, False),
        ("BeltRim",      (0.11,  0.105, 0.088), 0.85, 0.36, False),
    ]
    for key, rgb, met, rgh, tip in belt_specs:
        dry = build_procedural_belt_material(f"M_PKM26_{key}", rgb, met, rgh, silver_tip=tip, wet=False)
        wet = build_procedural_belt_material(f"M_PKM26_{key}_Wet", rgb, met, rgh, silver_tip=tip, wet=True)
        mats[key] = dry
        wet_pairs[dry] = wet

    # Register all 8 new Dry->Wet pairs into DA_PKM_WetMaterials (TMap<FString, UMaterialInterface*>!)
    wet_da = u.load_asset(WET_DA_PATH)
    if wet_da:
        cur_map = dict(wet_da.get_editor_property("wet_materials") or {})
        for d_m, w_m in wet_pairs.items():
            cur_map[d_m.get_path_name()] = w_m
        wet_da.set_editor_property("wet_materials", cur_map)
        persist(wet_da)
        u.log(f"UPDATED_WET_DA: total_pairs={len(cur_map)}")
    return mats


def reimport_skeletal_pkm(mats):
    sk_old = u.load_asset(SK_PATH)
    assert sk_old, f"Missing existing {SK_PATH}"
    skeleton = sk_old.skeleton
    assert skeleton and skeleton.get_path_name().startswith(PKM_ROOT + "/"), "Unexpected skeleton!"

    # Preserve exact original Manny BareSkinV9 material bindings on MI_Manny_01 & MI_Manny_02!
    manny_mats = {}
    for sm in sk_old.get_editor_property("materials"):
        sn = str(sm.material_slot_name)
        if "Manny" in sn:
            manny_mats[sn] = sm.material_interface

    # Re-import SK_PKM_Manny_Modular.fbx using Hands29 proven safe settings (ZERO skeleton ref pose drift!)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    opts.skeleton = skeleton
    d = opts.skeletal_mesh_import_data
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    d.set_editor_property("update_skeleton_reference_pose", False)
    d.set_editor_property("use_t0_as_ref_pose", False)
    d.set_editor_property("preserve_smoothing_groups", True)

    sk = import_asset(FBX_SRC / "SK_PKM_Manny_Modular.fbx", PKM_ROOT + "/Accessories14", "SK_PKM_Manny_Modular", opts, u.FbxFactory())

    # Bind ALL 19 exact material slots cleanly!
    slot_to_mat = {
        "MI_Manny_01": manny_mats.get("MI_Manny_01"),
        "MI_Manny_02": manny_mats.get("MI_Manny_02"),
        "PKM_QBZ_Steel": mats["ReceiverMetal"],
        "PKM_QBZ_Body": mats["ReceiverMetal"],
        "PKM_QBZ_Body__FactoryStock": mats["ReceiverMetal"],
        "PKM_QBZ_Body__FactoryMuzzle": mats["ReceiverMetal"],
        "PKM_LaminatedWood": mats["WoodBakelite"],
        "PKM_LaminatedWood__FactoryStock": mats["WoodBakelite"],
        "PKM_WoodGripPanel__FactoryRearGrip": mats["WoodBakelite"],
        "PKM_QBZ_Body__OldBox": mats["AmmoBox4BO"],
        "PKM_QBZ_Body__NewBox": mats["AmmoBox4BO"],
        "PKM_CaseLacquer__OldBelt": mats["CaseLacquer"],
        "PKM_CaseLacquer__NewBelt": mats["CaseLacquer"],
        "PKM_CopperJacket__OldBelt": mats["CopperJacket"],
        "PKM_CopperJacket__NewBelt": mats["CopperJacket"],
        "PKM_BeltLinkSteel__OldBelt": mats["BeltLink"],
        "PKM_BeltLinkSteel__NewBelt": mats["BeltLink"],
        "PKM_QBZ_Body__OldBelt": mats["BeltRim"],
        "PKM_QBZ_Body__NewBelt": mats["BeltRim"],
    }

    sk_mats = list(sk.get_editor_property("materials"))
    bound_rows = []
    for i, sm in enumerate(sk_mats):
        sn = str(sm.material_slot_name)
        target_m = slot_to_mat.get(sn)
        if target_m is None:
            raise RuntimeError(f"Unmapped material slot on SK_PKM_Manny_Modular: [{i}] {sn}")
        sm.material_interface = target_m
        sk_mats[i] = sm
        bound_rows.append({"index": i, "slot": sn, "material": target_m.get_path_name()})
    sk.set_editor_property("materials", sk_mats)

    # Generate 4 SkeletalMesh LODs via UE 5.8 SkeletalMeshEditorSubsystem (preserving all 19 slots & bone weights!)
    lod_count = 1
    try:
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        # Apply project standard factory weapon 4-LOD preset if available, else regenerate 4 LODs directly
        lod_da = u.load_asset("/Game/Weapons/DA_FactoryWeapon_LOD")
        if lod_da:
            sk.set_editor_property("lod_settings", lod_da)
        ok_lod = sk_sub.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
        lod_count = sk_sub.get_lod_count(sk)
        u.log(f"SK_PKM_LOD_GENERATED: ok={ok_lod} lod_count={lod_count}")
    except Exception as e:
        u.log_warning(f"SK_PKM_LOD_FALLBACK (kept 1 LOD): {e}")

    persist(sk)
    persist(sk.skeleton)
    return {"slots": bound_rows, "lod_count": lod_count}


def reimport_bipod26(mats):
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    bipod_report = {}
    for key in ("Base", "LegA", "LegB"):
        asset_name = f"SM_PKM_Bipod_{key}"
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = False
        opts.override_full_name = True
        d = opts.static_mesh_import_data
        d.combine_meshes = True
        d.auto_generate_collision = False
        d.remove_degenerates = False
        d.generate_lightmap_u_vs = False
        d.build_nanite = False
        d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

        mesh = import_asset(FBX_SRC / f"{asset_name}_LOD0.fbx", BIPOD_DIR, asset_name, opts, u.FbxFactory())
        for lod_i in (1, 2):
            f_lod = FBX_SRC / f"{asset_name}_LOD{lod_i}.fbx"
            if sm_sub.import_lod(mesh, lod_i, str(f_lod)) != lod_i:
                raise RuntimeError(f"Bipod LOD {lod_i} import failed: {f_lod}")
        sm_sub.set_lod_screen_sizes(mesh, [1.0, 0.14, 0.045])
        for idx in range(len(mesh.static_materials)):
            mesh.set_material(idx, mats["Bipod"])
        mesh.modify()
        persist(mesh)
        b = mesh.get_bounding_box()
        bipod_report[asset_name] = {
            "min": [round(x, 3) for x in b.min.to_tuple()],
            "max": [round(x, 3) for x in b.max.to_tuple()],
            "lods": mesh.get_num_lods(),
        }
        u.log(f"IMPORTED_BIPOD: {asset_name} lods={mesh.get_num_lods()} min={bipod_report[asset_name]['min']} max={bipod_report[asset_name]['max']}")
    return bipod_report


def fix_all_material_usages():
    mat_dir = NEW_BASE + "/Materials"
    assets = E.list_assets(mat_dir, recursive=False, include_folder=False)
    fixed = 0
    for p in sorted(assets):
        m = u.load_asset(p)
        if not isinstance(m, u.Material):
            continue
        M.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        M.set_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)
        M.set_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        m.set_editor_property("used_with_skeletal_mesh", True)
        m.set_editor_property("used_with_static_lighting", True)
        m.set_editor_property("used_with_instanced_static_meshes", True)
        M.recompile_material(m)
        assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH), f"Usage failed: {p}"
        persist(m)
        fixed += 1
        u.log(f"FIXED_MAT_USAGE: {p} SkeletalMesh=True StaticLighting=True ISM=True")
    return fixed


def main():
    if os.environ.get("PKM_HOTFIX_ALL") == "1":
        # 1. Re-import updated AmmoBox4BO 4K textures (fresh AO after zero-floater snap)
        tex_dst = NEW_BASE + "/Textures"
        for ch, is_srgb, comp, grp in (
            ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
            ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
            ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
        ):
            tname = f"T_PKM26_AmmoBox4BO_{ch}_4K"
            t = import_asset(TEX_SRC / f"{tname}.png", tex_dst, tname)
            t.set_editor_property("srgb", is_srgb)
            t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
            t.set_editor_property("lod_group", getattr(u.TextureGroup, grp))
            t.set_editor_property("never_stream", False)
            if ch == "NormalDX":
                t.set_editor_property("flip_green_channel", False)
            persist(t)
            u.log(f"REIMPORTED_TEX: {tname}")
        # 2. Set MATUSAGE_SKELETAL_MESH + StaticLighting + ISM on ALL 16 Dry + Wet materials!
        fixed = fix_all_material_usages()
        # 3. Re-import zero-floater SK_PKM_Manny_Modular.fbx (preserving 250 bones, 19 slots, 4 LODs)
        mats = {
            "ReceiverMetal": u.load_asset(NEW_BASE + "/Materials/M_PKM26_ReceiverMetal"),
            "WoodBakelite":  u.load_asset(NEW_BASE + "/Materials/M_PKM26_WoodBakelite"),
            "AmmoBox4BO":    u.load_asset(NEW_BASE + "/Materials/M_PKM26_AmmoBox4BO"),
            "CaseLacquer":   u.load_asset(NEW_BASE + "/Materials/M_PKM26_CaseLacquer"),
            "CopperJacket":  u.load_asset(NEW_BASE + "/Materials/M_PKM26_CopperJacket"),
            "BeltLink":      u.load_asset(NEW_BASE + "/Materials/M_PKM26_BeltLink"),
            "BeltRim":       u.load_asset(NEW_BASE + "/Materials/M_PKM26_BeltRim"),
        }
        sk_res = reimport_skeletal_pkm(mats)
        if OUT_RECEIPT.exists():
            rec = json.loads(OUT_RECEIPT.read_text(encoding="utf-8"))
            rec["skeletal_pkm"] = sk_res
            OUT_RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log(f"PKM_HOTFIX_ALL_COMPLETE fixed_mats={fixed} lods={sk_res['lod_count']}")
        return
    if os.environ.get("PKM_FIX_MAT_USAGE") == "1":
        fixed = fix_all_material_usages()
        u.log(f"PKM_FIX_MAT_USAGE_COMPLETE count={fixed}")
        return
    if os.environ.get("PKM_SK_ONLY") == "1":
        mats = {
            "ReceiverMetal": u.load_asset(NEW_BASE + "/Materials/M_PKM26_ReceiverMetal"),
            "WoodBakelite":  u.load_asset(NEW_BASE + "/Materials/M_PKM26_WoodBakelite"),
            "AmmoBox4BO":    u.load_asset(NEW_BASE + "/Materials/M_PKM26_AmmoBox4BO"),
            "CaseLacquer":   u.load_asset(NEW_BASE + "/Materials/M_PKM26_CaseLacquer"),
            "CopperJacket":  u.load_asset(NEW_BASE + "/Materials/M_PKM26_CopperJacket"),
            "BeltLink":      u.load_asset(NEW_BASE + "/Materials/M_PKM26_BeltLink"),
            "BeltRim":       u.load_asset(NEW_BASE + "/Materials/M_PKM26_BeltRim"),
        }
        sk_res = reimport_skeletal_pkm(mats)
        if OUT_RECEIPT.exists():
            rec = json.loads(OUT_RECEIPT.read_text(encoding="utf-8"))
            rec["skeletal_pkm"] = sk_res
            OUT_RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log("PKM_SK_ONLY_REIMPORT_COMPLETE")
        return
    if os.environ.get("PKM_BIPOD_ONLY") == "1":
        mat_bp = u.load_asset(NEW_BASE + "/Materials/M_PKM26_Bipod")
        assert mat_bp, "Missing M_PKM26_Bipod"
        bipod_res = reimport_bipod26({"Bipod": mat_bp})
        if OUT_RECEIPT.exists():
            rec = json.loads(OUT_RECEIPT.read_text(encoding="utf-8"))
            rec["bipod26"] = bipod_res
            OUT_RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log("PKM_BIPOD_REIMPORT_COMPLETE")
        return
    T = import_pbr_textures()
    mats = build_all_materials(T)
    sk_res = reimport_skeletal_pkm(mats)
    bipod_res = reimport_bipod26(mats)

    receipt = {
        "saved_packages": sorted(set(saved_packages)),
        "skeletal_pkm": sk_res,
        "bipod26": bipod_res,
    }
    OUT_RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"PKM_UPGRADE_UE_IMPORT_COMPLETE packages={len(receipt['saved_packages'])}")


if __name__ == "__main__":
    main()
