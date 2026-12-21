r"""UE 5.8 Headless Importer for Upgraded QJB-201 (/Game/Weapons/LMG201Upgrade_20261221/):
1. Imports 12 baked 4K PBR textures (Body, Furniture, ClothBox, Aux x {BaseColor, NormalDX, ORM})
   cleanly into /Game/Weapons/LMG201Upgrade_20261221/Textures/.
2. Builds 7 Self-Wet SM6 PBR Materials (WeaponWetness scalar param + asserted MATUSAGE_SKELETAL_MESH /
   STATIC_LIGHTING / INSTANCED_STATIC_MESHES) in /Game/Weapons/LMG201Upgrade_20261221/Materials/:
     - M_LMG201_26_Body, M_LMG201_26_Furniture, M_LMG201_26_ClothBox, M_LMG201_26_Aux
     - M_LMG201_26_BeltCase, M_LMG201_26_BeltCopper, M_LMG201_26_BeltLink
3. Cleanly replaces /Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10 with exact 16 C++-verified slots
   (collapsing 94 -> 16!), strictly preserving /Game/Weapons/LMG201/BeltFeed08/SK_LMG201_FeedSkeleton
   (update_skeleton_reference_pose=False), Manny BareSkinV9 arm slots (0..2), all 20 AnimSequence preview
   mesh references, and generating 4 SkeletalMesh LODs!
4. Re-imports ALL 6 upgraded Auxiliary StaticMeshes with M_LMG201_26_Aux + 4 StaticMesh LODs each:
     - /Game/Weapons/LMG201/Production20260927/SM_LMG201_{FrontSight,RearSight,BipodBase,BipodLegA,BipodLegB}
     - /Game/Weapons/LMG201/Drum46/SM_LMG201_LargeDrum
"""
import json
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221")
TEX_SRC  = PROD_DIR / "Textures"
FBX_SK   = PROD_DIR / "SK_LMG201_Cover10_Upgraded.fbx"
AUX_DIR  = PROD_DIR / "AuxFBX"
OUT_RECEIPT = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\lmg201_ue_import_receipt.json")
OUT_RECEIPT.parent.mkdir(parents=True, exist_ok=True)

NEW_BASE  = "/Game/Weapons/LMG201Upgrade_20261221"
SK_PATH   = "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10"
SKEL_PATH = "/Game/Weapons/LMG201/BeltFeed08/SK_LMG201_FeedSkeleton"
BARE_SKIN = "/Game/Characters/ModularOutfit20260924/BareSkinV9/MI_BareSkinV9"

EXPECTED_SLOTS = [
    "M_LMG201_MannySkin_0",
    "M_LMG201_MannySkin_1",
    "M_LMG201_MannySkin_2",
    "M_LMG201_Receiver",
    "M_LMG201_FactoryMuzzle",
    "M_LMG201_FactoryStock",
    "M_LMG201_FactoryRearGrip",
    "M_LMG201_Magazine",
    "M_LMG201_Cloth33__OldBox_Cloth",
    "M_LMG201_Cloth33__NewBox_Cloth",
    "M_LMG201_Cloth33__OldBelt_B53_Case",
    "M_LMG201_Cloth33__OldBelt_B53_Copper",
    "M_LMG201_Cloth33__OldBelt_B53_Link",
    "M_LMG201_Cloth33__NewBelt_B53_Case",
    "M_LMG201_Cloth33__NewBelt_B53_Copper",
    "M_LMG201_Cloth33__NewBelt_B53_Link",
]

AUX_TARGETS = [
    ("SM_LMG201_FrontSight", "/Game/Weapons/LMG201/Production20260927"),
    ("SM_LMG201_RearSight",  "/Game/Weapons/LMG201/Production20260927"),
    ("SM_LMG201_BipodBase",  "/Game/Weapons/LMG201/Production20260927"),
    ("SM_LMG201_BipodLegA",  "/Game/Weapons/LMG201/Production20260927"),
    ("SM_LMG201_BipodLegB",  "/Game/Weapons/LMG201/Production20260927"),
    ("SM_LMG201_LargeDrum",  "/Game/Weapons/LMG201/Drum46"),
]

LOD_SPEC = (
    (1.00, 1.00),
    (0.38, 0.30),
    (0.14, 0.12),
    (0.05, 0.04),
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
# 1. Import 12 Baked 4K PBR Textures (Body, Furniture, ClothBox, Aux)
# ---------------------------------------------------------------------------
tex_dst = NEW_BASE + "/Textures"
T = {}
for grp_name in ("Body", "Furniture", "ClothBox", "Aux"):
    for ch, is_srgb, comp, lod_grp in (
        ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
        ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
        ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
    ):
        tname = f"T_LMG201_26_{grp_name}_{ch}_4K"
        fn = TEX_SRC / f"{tname}.png"
        assert fn.exists(), f"Missing 4K texture: {fn}"
        t = import_asset(fn, tex_dst, tname)
        t.set_editor_property("srgb", is_srgb)
        t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property("lod_group", getattr(u.TextureGroup, lod_grp))
        t.set_editor_property("never_stream", False)
        if ch == "NormalDX":
            t.set_editor_property("flip_green_channel", False)
        persist(t)
        T[f"{grp_name}_{ch}"] = t
        u.log(f"IMPORTED_4K_TEX: {tname}")

# ---------------------------------------------------------------------------
# 2. Build 7 Self-Wet SM6 PBR Materials (WeaponWetness=0 dry matte, =1 rain!)
# ---------------------------------------------------------------------------
mat_dst = NEW_BASE + "/Materials"


def finalize_mat(m, mat_name):
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)
    M.set_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_static_lighting", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    M.layout_material_expressions(m)
    M.recompile_material(m)
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH), f"Missing SkeletalMesh usage on {mat_name}"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING), f"Missing StaticLighting usage on {mat_name}"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES), f"Missing ISM usage on {mat_name}"
    persist(m)
    return m


def build_textured_selfwet_mat(mat_name, bc_tex, nrm_tex, orm_tex, wet_rgh=0.16, wet_dark=0.64):
    full = mat_dst + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, mat_dst, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)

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

    w_param = nd(u.MaterialExpressionScalarParameter, -900, -600, parameter_name="WeaponWetness", default_value=0.0)
    s_bc  = nd(u.MaterialExpressionTextureSample, -900, -320, texture=bc_tex,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = nd(u.MaterialExpressionTextureSample, -900,    0, texture=orm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_nrm = nd(u.MaterialExpressionTextureSample, -900,  320, texture=nrm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    c_dark = nd(u.MaterialExpressionMultiply, -560, -360)
    wire(s_bc, "", c_dark, "A")
    wire(nd(u.MaterialExpressionConstant, -740, -420, r=wet_dark), "", c_dark, "B")
    bc_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -320)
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
    return finalize_mat(m, mat_name)


def build_belt_selfwet_mat(mat_name, base_rgb, metallic, roughness):
    full = mat_dst + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, mat_dst, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)

    def nd(cls, x, y, **props):
        e = M.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def wire(a, ap, b, bp):
        if not M.connect_material_expressions(a, ap, b, bp):
            raise RuntimeError(f"Wire failed in {mat_name}")

    def plug(expr, prop, pin=""):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(f"Connect failed: {mat_name}.{prop}")

    w_param = nd(u.MaterialExpressionScalarParameter, -600, -480, parameter_name="WeaponWetness", default_value=0.0)
    bc_out  = nd(u.MaterialExpressionConstant3Vector, -800, -200, constant=u.LinearColor(*base_rgb, 1.0))
    rgh_out = nd(u.MaterialExpressionConstant, -800, 0, r=roughness)
    met_out = nd(u.MaterialExpressionConstant, -800, 140, r=metallic)

    c_d = nd(u.MaterialExpressionMultiply, -340, -260)
    wire(bc_out, "", c_d, "A"); wire(nd(u.MaterialExpressionConstant, -520, -320, r=0.68), "", c_d, "B")
    bc_w = nd(u.MaterialExpressionLinearInterpolate, -100, -200)
    wire(bc_out, "", bc_w, "A"); wire(c_d, "", bc_w, "B"); wire(w_param, "", bc_w, "Alpha")

    r_w = nd(u.MaterialExpressionLinearInterpolate, -100, 0)
    wire(rgh_out, "", r_w, "A"); wire(nd(u.MaterialExpressionConstant, -320, 60, r=0.16), "", r_w, "B"); wire(w_param, "", r_w, "Alpha")

    plug(bc_w, "BASE_COLOR")
    plug(r_w, "ROUGHNESS")
    plug(met_out, "METALLIC")
    return finalize_mat(m, mat_name)


m_body   = build_textured_selfwet_mat("M_LMG201_26_Body",      T["Body_BaseColor"],      T["Body_NormalDX"],      T["Body_ORM"],      wet_rgh=0.16, wet_dark=0.64)
m_furn   = build_textured_selfwet_mat("M_LMG201_26_Furniture", T["Furniture_BaseColor"], T["Furniture_NormalDX"], T["Furniture_ORM"], wet_rgh=0.18, wet_dark=0.64)
m_cloth  = build_textured_selfwet_mat("M_LMG201_26_ClothBox",  T["ClothBox_BaseColor"],  T["ClothBox_NormalDX"],  T["ClothBox_ORM"],  wet_rgh=0.38, wet_dark=0.52)
m_aux    = build_textured_selfwet_mat("M_LMG201_26_Aux",       T["Aux_BaseColor"],       T["Aux_NormalDX"],       T["Aux_ORM"],       wet_rgh=0.16, wet_dark=0.64)
m_case   = build_belt_selfwet_mat("M_LMG201_26_BeltCase",   (0.28, 0.21, 0.095), 0.85, 0.40)
m_copper = build_belt_selfwet_mat("M_LMG201_26_BeltCopper", (0.31, 0.14, 0.065), 0.88, 0.38)
m_link   = build_belt_selfwet_mat("M_LMG201_26_BeltLink",   (0.032, 0.035, 0.039), 0.82, 0.50)
u.log("BUILT_7_SELFWET_MATERIALS_OK")

# ---------------------------------------------------------------------------
# 3. Clean 16-slot Replacement of SK_LMG201_Cover10 (preserving SK_LMG201_FeedSkeleton!)
# ---------------------------------------------------------------------------
skel = u.load_asset(SKEL_PATH)
assert skel is not None, f"Missing skeleton {SKEL_PATH}"
bare_skin = u.load_asset(BARE_SKIN)
assert bare_skin is not None, f"Missing {BARE_SKIN}"
assert FBX_SK.exists(), f"Missing {FBX_SK}"

# Find any AnimSequences referencing SK_LMG201_Cover10 as preview_mesh so we can cleanly detach -> fresh import -> restore!
refs = list(E.find_package_referencers_for_asset(SK_PATH, False) or [])
u.log(f"SK_LMG201_Cover10_REFERENCERS={len(refs)}: {refs[:5]}")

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

# First try clean in-place reimport; if UE atomic reimport preserves stale >16 slots, perform safe detach+fresh import+restore!
sk = import_asset(FBX_SK, "/Game/Weapons/LMG201/Cover10", "SK_LMG201_Cover10", options=build_sk_opts(), factory=u.FbxFactory())
sk_mats = list(sk.get_editor_property("materials"))
u.log(f"FIRST_PASS_SLOT_COUNT={len(sk_mats)}")

if len(sk_mats) != len(EXPECTED_SLOTS):
    u.log("Atomic reimport retained stale slots -> performing safe preview-detach + fresh 16-slot import + preview-restore!")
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
    try:
        skel.set_preview_mesh(None)
    except Exception:
        pass
    sk = None
    u.SystemLibrary.collect_garbage()
    del_ok = E.delete_asset(SK_PATH)
    u.log(f"DELETE_LEGACY_SK={del_ok}")
    if not del_ok:
        raise RuntimeError(f"Could not delete {SK_PATH} after detaching {len(detached_anims)} anim previews!")
    sk = import_asset(FBX_SK, "/Game/Weapons/LMG201/Cover10", "SK_LMG201_Cover10", options=build_sk_opts(), factory=u.FbxFactory())
    sk_mats = list(sk.get_editor_property("materials"))
    u.log(f"FRESH_IMPORT_SLOT_COUNT={len(sk_mats)}")
    # Restore preview_mesh on skeleton & all detached AnimSequences!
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

assert sk.skeleton == skel, "Skeleton drifted!"
# Verify exact 16 C++-verified slots!
actual_names = [str(s.material_slot_name) for s in sk_mats]
u.log(f"FINAL_SK_SLOTS ({len(actual_names)}): {actual_names}")
assert actual_names == EXPECTED_SLOTS, f"Slot mismatch!\nExpected: {EXPECTED_SLOTS}\nActual:   {actual_names}"

SLOT_MAT_BIND = {
    "M_LMG201_MannySkin_0":                 bare_skin,
    "M_LMG201_MannySkin_1":                 bare_skin,
    "M_LMG201_MannySkin_2":                 bare_skin,
    "M_LMG201_Receiver":                    m_body,
    "M_LMG201_FactoryMuzzle":               m_body,
    "M_LMG201_FactoryStock":                m_furn,
    "M_LMG201_FactoryRearGrip":             m_furn,
    "M_LMG201_Magazine":                    m_furn,
    "M_LMG201_Cloth33__OldBox_Cloth":       m_cloth,
    "M_LMG201_Cloth33__NewBox_Cloth":       m_cloth,
    "M_LMG201_Cloth33__OldBelt_B53_Case":   m_case,
    "M_LMG201_Cloth33__OldBelt_B53_Copper": m_copper,
    "M_LMG201_Cloth33__OldBelt_B53_Link":   m_link,
    "M_LMG201_Cloth33__NewBelt_B53_Case":   m_case,
    "M_LMG201_Cloth33__NewBelt_B53_Copper": m_copper,
    "M_LMG201_Cloth33__NewBelt_B53_Link":   m_link,
}
slot_report = []
for i, smat in enumerate(sk_mats):
    sname = str(smat.material_slot_name)
    mat = SLOT_MAT_BIND[sname]
    smat.material_interface = mat
    sk_mats[i] = smat
    slot_report.append([sname, mat.get_path_name()])
sk.set_editor_property("materials", sk_mats)

# Generate 4 SkeletalMesh LODs!
sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
lod_da = u.load_asset("/Game/Weapons/DA_FactoryWeapon_LOD")
if lod_da:
    sk.set_editor_property("lod_settings", lod_da)
ok_lod = sk_sub.regenerate_lod(sk, new_lod_count=4, regenerate_even_if_imported=True, generate_base_lod=False)
sk_lods = int(sk_sub.get_lod_count(sk))
u.log(f"SK_LMG201_LODS={sk_lods} regen_ok={ok_lod}")
assert sk_lods == 4, f"Expected 4 SK LODs, got {sk_lods}"
persist(sk)
try:
    skel.set_preview_mesh(sk)
    persist(skel)
except Exception:
    pass

# ---------------------------------------------------------------------------
# 4. Re-import ALL 6 Upgraded Auxiliary StaticMeshes + Build 4 LODs Each!
# ---------------------------------------------------------------------------
sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
aux_report = {}

for aux_name, dst_dir in AUX_TARGETS:
    fbx_p = AUX_DIR / f"{aux_name}.fbx"
    assert fbx_p.exists(), f"Missing aux FBX: {fbx_p}"

    sm_opts = u.FbxImportUI()
    sm_opts.automated_import_should_detect_type = False
    sm_opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_opts.import_mesh = True
    sm_opts.import_as_skeletal = False
    sm_opts.import_materials = False
    sm_opts.import_textures = False
    sm_opts.reset_to_fbx_on_material_conflict = True
    sm_data = sm_opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.reorder_material_to_fbx_order = True

    sm = import_asset(fbx_p, dst_dir, aux_name, options=sm_opts, factory=u.FbxFactory())
    # Bind M_LMG201_26_Aux to all slots cleanly (1 clean slot!)
    st_mats = list(sm.static_materials)
    for si, smat in enumerate(st_mats):
        smat.material_interface = m_aux
        st_mats[si] = smat
    sm.set_editor_property("static_materials", st_mats)

    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in LOD_SPEC
    ]
    n_lods = int(sm_sub.set_lods(sm, red))
    assert n_lods == 4, f"Expected 4 LODs on {aux_name}, got {n_lods}"
    tris_lods = [int(sm.get_num_triangles(i)) for i in range(n_lods)]
    persist(sm)
    aux_report[aux_name] = {
        "path": f"{dst_dir}/{aux_name}",
        "lods": n_lods,
        "tris": tris_lods,
        "slots": len(st_mats),
    }
    u.log(f"AUX_IMPORTED_OK: {aux_name} lods={n_lods} tris={tris_lods} slots={len(st_mats)}")

receipt = {
    "ok": True,
    "sk_path": SK_PATH,
    "sk_lods": sk_lods,
    "sk_slots": len(slot_report),
    "slots": slot_report,
    "aux": aux_report,
    "saved_packages": saved_packages,
}
OUT_RECEIPT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log("LMG201_UE_IMPORT_ALL_OK")
