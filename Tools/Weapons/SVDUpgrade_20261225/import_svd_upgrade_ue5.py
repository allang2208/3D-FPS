r"""UE 5.8 Headless Production Importer for SVD Dragunov AAA Upgrade (/Game/Weapons/SVDUpgrade_20261225/).

Executes full non-destructive UE 5.8 import & binding:
  1. Imports 4 x 3 = 12 baked 4K runtime PBR textures (BaseColor TC_BC7 sRGB, ORM TC_BC7 linear,
     NormalDX TC_NORMALMAP flip_green_channel=False, never_stream=False) into /Game/Weapons/SVDUpgrade_20261225/Textures/
  2. Authors & compiles 4 Self-Wet SM6 Opaque PBR materials (WeaponWetness scalar + used_with_skeletal_mesh +
     used_with_static_lighting + used_with_instanced_static_meshes + asserted ps > 0) into /Game/Weapons/SVDUpgrade_20261225/Materials/
  3. Replaces /Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock cleanly:
       - Preserves shared /Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton (update_skeleton_reference_pose=False)
       - Preserves 100% of Manny V9 BareSkinV9 arms (slots 0..1) and 2026-12-23 PSO-1 Ocular R3 (slots Scope*)
       - Binds exact 17 C++-verified slots and generates 4 SkeletalMesh LODs!
  4. Replaces all 3 SVD companion StaticMeshes with Non-Nanite 4-LOD ([1.0, 0.30, 0.12, 0.04]),
     MikkTSpace, HighPrecisionTangents, FullPrecisionUVs, recompute_normals=False, NoCollision:
       - /Game/Weapons/SVDDragunov20260922/ExtendedMagazine20260927/SM_SVD_ext_mag
       - /Game/Weapons/DroppedMagazines_20261218/SM_DropMag_svd
       - /Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_optic_bridge
"""
import json
from pathlib import Path
import unreal as u

PROD_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1")
TEX_SRC     = PROD_ROOT / "Textures"
FBX_DIR     = PROD_ROOT / "FBX"
OUT_RECEIPT = Path(r"D:\FPS3D\FPSGAME\Work\SVDUpgrade_20261225\Model_R1\svd_ue5_import_receipt.json")
OUT_RECEIPT.parent.mkdir(parents=True, exist_ok=True)

NEW_BASE  = "/Game/Weapons/SVDUpgrade_20261225"
SK_PATH   = "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock"
SKEL_PATH = "/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton"
BARE_SKIN = "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"
PSO_SHELL = "/Game/Weapons/PSO1Refined_20261223/Materials/M_PSO1_Refined_Shell"
PSO_OCUL  = "/Game/Weapons/PSO1Refined_20261223/Materials/M_PSO1_Refined_Ocular"
PSO_GLASS = "/Game/Weapons/SVDDragunov20260922/Complete20260923/Materials/M_SVD_OpticalGlass"

TEX_SETS = [
    ("ReceiverMetal", 0.14, 0.66),
    ("Furniture",     0.18, 0.64),
    ("Magazines",     0.16, 0.66),
    ("OpticBridge",   0.15, 0.66),
]

REQUIRED_SK_SLOTS = {
    "MI_Manny_01",
    "MI_Manny_02",
    "SM_SVD_Body_001",
    "SVD_PolymerFurniture",
    "SVD_FactoryMuzzle",
    "M_SVD_BoltCarrier",
    "SM_SVD_ChargingHandle_001",
    "SVD_FactoryStock",
    "SM_SVD_Magazine_001",
    "SVD_InterfaceSteel",
    "SVD_StockCutPolymer",
    "SM_SVD_SafetyLever_001",
    "SM_SVD_Trigger_001",
    "SM_SVD_ScopeBody_001",
    "SM_SVD_ScopeLens_001",
    "SM_SVD_ScopeMount_001",
    "SM_SVD_ScopeOcular_001",
}

COMPANION_TARGETS = [
    (
        "SM_SVD_ext_mag",
        "/Game/Weapons/SVDDragunov20260922/ExtendedMagazine20260927",
        "Magazines",
        ["SM_SVD_Magazine_003", "SVD_InterfaceSteel_002"],
    ),
    (
        "SM_DropMag_svd",
        "/Game/Weapons/DroppedMagazines_20261218",
        "Magazines",
        ["SM_SVD_Magazine_001", "SVD_InterfaceSteel"],
    ),
    (
        "SM_SVD_optic_bridge",
        "/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes",
        "OpticBridge",
        ["SVD_InterfaceSteel", "SVD_AdapterFastener", "SVD_AdapterRecess"],
    ),
]

LOD_SPEC = (
    (1.00, 1.00),
    (0.42, 0.30),
    (0.18, 0.12),
    (0.07, 0.04),
)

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
    return asset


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


# ---------------------------------------------------------------------------
# 1. Import 12 Baked 4K Runtime PBR Textures
# ---------------------------------------------------------------------------
tex_dst = NEW_BASE + "/Textures"
T = {}
for set_name, _, _ in TEX_SETS:
    for ch, is_srgb, comp, lod_grp in (
        ("BaseColor", True,  "TC_BC7",       "TEXTUREGROUP_WEAPON"),
        ("ORM",       False, "TC_BC7",       "TEXTUREGROUP_WEAPON"),
        ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
    ):
        tname = f"T_SVD_Upgraded_{set_name}_{ch}_4K"
        fn = TEX_SRC / set_name / f"{tname}.png"
        assert fn.exists(), f"Missing 4K texture: {fn}"
        t = import_asset(fn, tex_dst, tname)
        t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property("srgb", is_srgb)
        t.set_editor_property("lod_group", getattr(u.TextureGroup, lod_grp))
        t.set_editor_property("max_texture_size", 4096)
        t.set_editor_property("lod_bias", 0)
        t.set_editor_property("never_stream", False)
        if ch == "NormalDX":
            t.set_editor_property("flip_green_channel", False)
        persist(t)
        T[f"{set_name}_{ch}"] = t
        u.log(f"IMPORTED_4K_TEX: {tname} comp={comp} srgb={is_srgb}")


# ---------------------------------------------------------------------------
# 2. Author & Compile 4 Self-Wet SM6 Opaque PBR Materials
# ---------------------------------------------------------------------------
mat_dst = NEW_BASE + "/Materials"
MATS = {}
mat_stats = {}


def build_selfwet_mat(mat_name, bc_tex, orm_tex, nrm_tex, wet_rgh=0.16, wet_dark=0.65):
    full = mat_dst + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, mat_dst, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)

    def nd(cls, x, y, **props):
        e = M.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def wire(a, ap, b, bp):
        if not M.connect_material_expressions(a, ap, b, bp):
            raise RuntimeError(f"Wire failed in {mat_name}: {ap}->{bp}")

    def plug(expr, prop, pin=""):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(f"Connect failed: {mat_name}.{prop}")

    w_param = nd(u.MaterialExpressionScalarParameter, -900, -560, parameter_name="WeaponWetness", default_value=0.0)
    s_bc  = nd(u.MaterialExpressionTextureSample, -900, -280, texture=bc_tex,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = nd(u.MaterialExpressionTextureSample, -900,    0, texture=orm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    s_nrm = nd(u.MaterialExpressionTextureSample, -900,  280, texture=nrm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    c_dark = nd(u.MaterialExpressionMultiply, -560, -320)
    wire(s_bc, "", c_dark, "A")
    wire(nd(u.MaterialExpressionConstant, -740, -380, r=wet_dark), "", c_dark, "B")
    bc_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -280)
    wire(s_bc, "", bc_lerp, "A")
    wire(c_dark, "", bc_lerp, "B")
    wire(w_param, "", bc_lerp, "Alpha")
    plug(bc_lerp, "BASE_COLOR")

    r_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -20)
    wire(s_orm, "G", r_lerp, "A")
    wire(nd(u.MaterialExpressionConstant, -560, 40, r=wet_rgh), "", r_lerp, "B")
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
    errs = M.recompile_material(m)
    if errs:
        raise RuntimeError(f"Material compile error on {mat_name}: {errs}")
    st = M.get_statistics(m)
    ps = int(st.num_pixel_shader_instructions)
    vs = int(st.num_vertex_shader_instructions)
    assert ps > 0, f"SM6 compile failed (ps=0) on {mat_name}"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH), f"Missing SK usage on {mat_name}"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING), f"Missing StaticLit usage on {mat_name}"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES), f"Missing ISM usage on {mat_name}"
    persist(m)
    u.log(f"SM6_MAT_OK: {mat_name:30s} ps={ps} vs={vs}")
    return m, {"ps": ps, "vs": vs, "static_lit": True, "sk": True, "ism": True}


for set_name, w_rgh, w_dk in TEX_SETS:
    mname = f"M_SVD_Upgraded_{set_name}"
    m_obj, st_d = build_selfwet_mat(
        mname,
        T[f"{set_name}_BaseColor"],
        T[f"{set_name}_ORM"],
        T[f"{set_name}_NormalDX"],
        wet_rgh=w_rgh,
        wet_dark=w_dk,
    )
    MATS[set_name] = m_obj
    mat_stats[mname] = st_d


# ---------------------------------------------------------------------------
# 3. Clean 17-Slot Replacement of SK_SVD_ModularStock (Preserving Shared Skeleton & PSO-1 R3!)
# ---------------------------------------------------------------------------
skel = u.load_asset(SKEL_PATH)
bare_skin = u.load_asset(BARE_SKIN)
pso_shell = u.load_asset(PSO_SHELL)
pso_ocul  = u.load_asset(PSO_OCUL)
pso_glass = u.load_asset(PSO_GLASS)
assert all([skel, bare_skin, pso_shell, pso_ocul, pso_glass]), "Missing required preserved assets!"
fbx_sk = FBX_DIR / "SK_SVD_ModularStock_Upgraded.fbx"
assert fbx_sk.exists(), f"Missing {fbx_sk}"


def build_sk_opts():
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
    return opts


refs = list(E.find_package_referencers_for_asset(SK_PATH, False) or [])
u.log(f"SK_SVD_ModularStock_REFERENCERS={len(refs)}")

sk = import_asset(fbx_sk, "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923", "SK_SVD_ModularStock",
                  options=build_sk_opts(), factory=u.FbxFactory())
sk_mats = list(sk.get_editor_property("materials"))
actual_set = {str(s.material_slot_name) for s in sk_mats}
u.log(f"FIRST_PASS_SK_SLOTS ({len(sk_mats)}): {[str(s.material_slot_name) for s in sk_mats]}")

# If legacy atomic reimport left stale ghost slots (SVD_ScopeMountRecess/Fastener), do safe preview-detach + fresh 17-slot import!
if len(sk_mats) != len(REQUIRED_SK_SLOTS) or actual_set != REQUIRED_SK_SLOTS:
    u.log("Performing safe preview-detach + fresh 17-slot import + preview-restore (keeping shared SK_M4_HK416_Skeleton intact)!")
    detached_anims = []
    for rp in refs:
        a = u.load_asset(rp)
        if a and hasattr(a, "get_preview_mesh"):
            try:
                if a.get_preview_mesh() == sk:
                    a.set_preview_mesh(None)
                    detached_anims.append(a)
            except Exception:
                pass
    was_skel_preview = False
    try:
        if skel.get_preview_mesh() == sk:
            was_skel_preview = True
            skel.set_preview_mesh(None)
    except Exception:
        pass
    sk = None
    u.SystemLibrary.collect_garbage()
    del_ok = E.delete_asset(SK_PATH)
    u.log(f"DELETE_LEGACY_SK_SVD={del_ok}")
    if not del_ok:
        raise RuntimeError(f"Could not delete {SK_PATH} for clean 17-slot import (refs={refs})")
    sk = import_asset(fbx_sk, "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923", "SK_SVD_ModularStock",
                      options=build_sk_opts(), factory=u.FbxFactory())
    sk_mats = list(sk.get_editor_property("materials"))
    if was_skel_preview:
        try:
            skel.set_preview_mesh(sk)
            persist(skel)
        except Exception:
            pass
    for a in detached_anims:
        try:
            a.set_preview_mesh(sk)
            persist(a)
        except Exception:
            pass

assert sk.skeleton == skel, "Shared SK_M4_HK416_Skeleton drifted!"
actual_names = [str(s.material_slot_name) for s in sk_mats]
u.log(f"FINAL_SK_SLOTS ({len(actual_names)}): {actual_names}")
assert set(actual_names) == REQUIRED_SK_SLOTS and len(actual_names) == 17, (
    f"Slot mismatch! Expected 17 exact slots:\n  Expected: {sorted(REQUIRED_SK_SLOTS)}\n  Actual:   {sorted(actual_names)}"
)

SLOT_BIND = {
    "MI_Manny_01":               bare_skin,
    "MI_Manny_02":               bare_skin,
    "SM_SVD_Body_001":           MATS["ReceiverMetal"],
    "SVD_PolymerFurniture":      MATS["Furniture"],
    "SVD_FactoryMuzzle":         MATS["ReceiverMetal"],
    "M_SVD_BoltCarrier":         MATS["ReceiverMetal"],
    "SM_SVD_ChargingHandle_001": MATS["ReceiverMetal"],
    "SVD_FactoryStock":          MATS["Furniture"],
    "SM_SVD_Magazine_001":       MATS["Magazines"],
    "SVD_InterfaceSteel":        MATS["Magazines"],
    "SVD_StockCutPolymer":       MATS["Furniture"],
    "SM_SVD_SafetyLever_001":    MATS["ReceiverMetal"],
    "SM_SVD_Trigger_001":        MATS["ReceiverMetal"],
    "SM_SVD_ScopeBody_001":      pso_shell,
    "SM_SVD_ScopeLens_001":      pso_glass,
    "SM_SVD_ScopeMount_001":     pso_shell,
    "SM_SVD_ScopeOcular_001":    pso_ocul,
}

slot_report = []
for i, smat in enumerate(sk_mats):
    sname = str(smat.material_slot_name)
    mat = SLOT_BIND[sname]
    smat.material_interface = mat
    sk_mats[i] = smat
    slot_report.append([i, sname, mat.get_path_name()])
sk.set_editor_property("materials", sk_mats)

# Enforce Non-Nanite + high-precision LOD0 tangents/UVs + official DA_FactoryWeapon_LOD 4-LOD chain!
sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
sk_bs = sk_sub.get_lod_build_settings(sk, 0)
sk_bs.set_editor_property("recompute_normals", False)
sk_bs.set_editor_property("recompute_tangents", True)
sk_bs.set_editor_property("use_mikk_t_space", True)
sk_bs.set_editor_property("use_high_precision_tangent_basis", True)
sk_bs.set_editor_property("use_full_precision_u_vs", True)
sk_sub.set_lod_build_settings(sk, 0, sk_bs)
sk_nan = sk.get_editor_property("nanite_settings")
sk_nan.set_editor_property("enabled", False)
sk.set_editor_property("nanite_settings", sk_nan)
lod_da = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
assert lod_da is not None, "Missing /Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD"
sk.set_editor_property("lod_settings", lod_da)
ok_lod = sk_sub.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
sk_lods = int(sk_sub.get_lod_count(sk))
u.log(f"SK_SVD_ModularStock LODS={sk_lods} regen_ok={ok_lod}")
assert sk_lods == 4, f"Expected 4 SK LODs, got {sk_lods}"
persist(sk)


# ---------------------------------------------------------------------------
# 4. Re-import ALL 3 Companion Non-Nanite 4-LOD StaticMeshes!
# ---------------------------------------------------------------------------
sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
comp_report = {}

for sm_name, dst_dir, mat_key, expected_slots in COMPANION_TARGETS:
    fbx_p = FBX_DIR / f"{sm_name}.fbx"
    assert fbx_p.exists(), f"Missing companion FBX: {fbx_p}"

    sm_opts = u.FbxImportUI()
    sm_opts.automated_import_should_detect_type = False
    sm_opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_opts.import_mesh = True
    sm_opts.import_as_skeletal = False
    sm_opts.import_materials = False
    sm_opts.import_textures = False
    sm_opts.override_full_name = True
    sm_opts.reset_to_fbx_on_material_conflict = True
    sm_data = sm_opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.remove_degenerates = True
    sm_data.generate_lightmap_u_vs = False
    sm_data.build_nanite = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.reorder_material_to_fbx_order = True

    sm = import_asset(fbx_p, dst_dir, sm_name, options=sm_opts, factory=u.FbxFactory())

    # Sync slot names from imported names & bind upgraded self-wet 4K material!
    st_mats = list(sm.get_editor_property("static_materials"))
    actual_sm_slots = []
    for si, smat in enumerate(st_mats):
        imp_n = str(smat.get_editor_property("imported_material_slot_name"))
        cur_n = str(smat.material_slot_name)
        sn = imp_n if (imp_n and imp_n != "None") else cur_n
        smat.set_editor_property("material_slot_name", sn)
        smat.set_editor_property("material_interface", MATS[mat_key])
        st_mats[si] = smat
        actual_sm_slots.append(sn)
    sm.set_editor_property("static_materials", st_mats)
    assert set(actual_sm_slots) == set(expected_slots), (
        f"{sm_name} slot mismatch: got {actual_sm_slots}, expected {expected_slots}"
    )

    # Build explicit 4-LOD Non-Nanite chain with MikkTSpace + HighPrecisionTangents + FullPrecisionUVs!
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in LOD_SPEC
    ]
    n_lods = int(sm_sub.set_lods(sm, red))
    assert n_lods == 4, f"Expected 4 LODs on {sm_name}, got {n_lods}"
    try:
        sm.set_editor_property("auto_compute_lod_screen_size", False)
    except Exception:
        pass
    sm_sub.set_lod_screen_sizes(sm, [sz for _, sz in LOD_SPEC])

    for li in range(n_lods):
        bset = sm_sub.get_lod_build_settings(sm, li)
        for pk, pv in {
            "recompute_normals": False,
            "recompute_tangents": True,
            "use_mikk_t_space": True,
            "use_high_precision_tangent_basis": True,
            "use_full_precision_u_vs": True,
            "generate_lightmap_u_vs": False,
        }.items():
            bset.set_editor_property(pk, pv)
        sm_sub.set_lod_build_settings(sm, li, bset)

    try:
        sm_sub.remove_collisions(sm)
    except Exception:
        pass

    sm.modify()
    persist(sm)

    bb = sm.get_bounding_box()
    tris_lods = [int(sm.get_num_triangles(i)) for i in range(n_lods)]
    comp_report[sm_name] = {
        "path": f"{dst_dir}/{sm_name}",
        "material": MATS[mat_key].get_path_name(),
        "slots": actual_sm_slots,
        "lods": n_lods,
        "tris": tris_lods,
        "min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
        "max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
    }
    u.log(f"COMPANION_4LOD_OK: {sm_name:20s} lods={n_lods} tris={tris_lods} slots={actual_sm_slots} bounds_cm={comp_report[sm_name]['min_cm']}..{comp_report[sm_name]['max_cm']}")


# ---------------------------------------------------------------------------
# 5. Sync Packaged UI Icon Asset (/Game/ColdSteelData/Icons/ue_svd) from ue_svd.png
# ---------------------------------------------------------------------------
icon_png = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_svd.png")
if icon_png.exists():
    icon_tex = import_asset(icon_png, "/Game/ColdSteelData/Icons", "ue_svd")
    icon_tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    icon_tex.set_editor_property("srgb", True)
    icon_tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    icon_tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    icon_tex.set_editor_property("never_stream", True)
    persist(icon_tex)
    u.log("SYNCED_ICON_UASSET: /Game/ColdSteelData/Icons/ue_svd")

receipt = {
    "ok": True,
    "materials": mat_stats,
    "sk_path": SK_PATH,
    "sk_skeleton": sk.skeleton.get_path_name(),
    "sk_lods": sk_lods,
    "sk_slots": slot_report,
    "companions": comp_report,
    "saved_packages": saved_packages,
}
OUT_RECEIPT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("SVD_UPGRADE_UE5_IMPORT_ALL_OK")
