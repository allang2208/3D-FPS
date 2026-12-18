"""Step 3: UE 5.8 Headless (-NullRHI) Importer for Elite Monster 「锁链观者 (ChainWatcher V2.2)」.

Imports into AlwaysCook /Game/Monsters/ChainWatcher/:
  - Textures/T_ChainWatcher_Body_{BC,N,ORM} (4K streaming)
  - Textures/T_ChainWatcher_LanternIron_{BC,N,ORM} (1K hammered dark wrought iron)
  - Materials/M_ChainWatcher_Body (SM6 Opaque SkeletalMesh)
  - Materials/M_ChainWatcher_Eyeball (SM6 ClearCoat wet glossy eyeball + EyeAdaptationInverse-clamped iris glow)
  - Materials/M_ChainWatcher_ForgedIron (SM6 Opaque SkeletalMesh + EdgeWear vertex color R=edge wear, G=cavity AO)
  - Reuses SM6-verified LanternHusk Material Instances for CrackedGlass, ArcaneCore (EmissiveBoost), SeveredHand (+0 MB VRAM!)
  - SK_ChainWatcher (290.0 cm, 3 explicit non-Nanite LODs, 47+1 bones incl. 6x3 lantern chains & eyeball_core)
  - SK_ChainWatcher_Skeleton + SK_ChainWatcher_PhysicsAsset (baked via AChainWatcherMonster::PrepareChainWatcherPhysics)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher")
TEX_DIR    = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Exports"
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/ChainWatcher/V2_2_UE5Import")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt.json"

DEST_ROOT = "/Game/Monsters/ChainWatcher"
DST_TEX   = f"{DEST_ROOT}/Textures"
DST_MAT   = f"{DEST_ROOT}/Materials"
LH_MAT    = "/Game/Monsters/LanternHusk/Materials"
LH_TEX    = "/Game/Monsters/LanternHusk/Textures"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

EYEBALL_EMISSIVE_HLSL = r'''
// Subtle wine-crimson inner iris radiance on the giant eyeball head (clamped with EyeAdaptationInverse)
float lum = saturate(dot(BaseCol, float3(0.45, 0.35, 0.20)) * 2.2);
float redRatio = saturate((BaseCol.r - max(BaseCol.g, BaseCol.b)) * 3.8);
float irisMask = saturate(redRatio * 0.85 + (1.0 - lum) * 0.25);
float breath = 0.90 + 0.10 * sin(TimeVal * 2.4);
float3 col = lerp(float3(0.38, 0.02, 0.08), float3(0.88, 0.12, 0.20), irisMask);
float expGuard = clamp(EyeInv.x, 0.32, 2.15);
return col * (irisMask * max(0.0, EyeGlowIntensity) * 0.42 * breath * expGuard);
'''

FORGED_IRON_BC_HLSL = r'''
float edgeWear = saturate(EdgeR);
float cavAO    = lerp(0.50, 1.0, saturate(CavG));
float3 darkIron = BaseCol * cavAO;
float3 steelEdge = float3(0.42, 0.45, 0.50);
return lerp(darkIron, steelEdge, edgeWear * 0.55);
'''

FORGED_IRON_ORM_HLSL = r'''
// Returns float3(AO, Roughness, Metallic)
float edgeWear = saturate(EdgeR);
float cavAO    = lerp(0.45, 1.0, saturate(CavG));
float ao       = saturate(OrmR * cavAO);
float rough    = clamp(lerp(OrmG, 0.26, edgeWear * 0.65), 0.14, 0.90);
float metal    = clamp(lerp(OrmB, 0.94, edgeWear * 0.50), 0.65, 0.98);
return float3(ao, rough, metal);
'''


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    print(f"[UE-SAVED] {label:44s} -> {asset.get_path_name()}", flush=True)


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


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


def mark_skeletal_usage(mat: u.Material, with_clothing: bool = False):
    mat.set_editor_property("used_with_skeletal_mesh", True)
    try:
        MEL.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    except Exception:
        pass
    if with_clothing:
        try:
            mat.set_editor_property("used_with_clothing", True)
        except Exception:
            pass
        try:
            MEL.set_material_usage(mat, u.MaterialUsage.MATUSAGE_CLOTHING)
        except Exception:
            pass


def build_loincloth_material() -> u.Material:
    """Two-sided SM6 Chaos Cloth material reusing resident LanternHusk BlackRobe textures (+0.00 MB VRAM!)."""
    mat = get_or_reset_material("M_ChainWatcher_Loincloth")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", True)
    mark_skeletal_usage(mat, with_clothing=True)

    tex_bc  = must_load(f"{LH_TEX}/T_LanternHusk_BlackRobe_BC")
    tex_orm = must_load(f"{LH_TEX}/T_LanternHusk_BlackRobe_ORM")
    tex_n   = must_load(f"{LH_TEX}/T_LanternHusk_BlackRobe_N")

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, -260)
    n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 40)
    n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 320)
    n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    # Subtle grimdark charcoal darkening (* 0.56) so tattered flaps match ChainWatcher's cowl & shorts seamlessly
    n_tint = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -540, -140)
    n_tint.set_editor_property("constant", u.LinearColor(0.58, 0.56, 0.54, 1.0))
    n_mul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -320, -220)
    MEL.connect_material_expressions(n_bc, "RGB", n_mul, "A")
    MEL.connect_material_expressions(n_tint, "", n_mul, "B")

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -320, 40)
    n_r_clamp.set_editor_property("min_default", 0.68)
    n_r_clamp.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    n_met = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -320, -60)
    n_met.set_editor_property("r", 0.0)

    MEL.connect_material_property(n_mul,     "",    u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_met,     "",    u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm,     "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm,     "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    save_strict(mat, "M_ChainWatcher_Loincloth")
    return mat


def build_body_material(tex_bc, tex_orm, tex_n) -> u.Material:
    mat = get_or_reset_material("M_ChainWatcher_Body")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mark_skeletal_usage(mat)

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
    save_strict(mat, "M_ChainWatcher_Body")
    return mat


def build_eyeball_material(tex_bc, tex_orm, tex_n) -> u.Material:
    mat = get_or_reset_material("M_ChainWatcher_Eyeball")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mark_skeletal_usage(mat)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -800, -320)
    n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -800, -40)
    n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -800, 240)
    n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    # Wet glossy eyeball cornea: low roughness (0.06..0.22) + high wet specular (0.88)
    n_rmul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -480, 0)
    n_rmul.set_editor_property("const_b", 0.20)
    MEL.connect_material_expressions(n_orm, "G", n_rmul, "A")
    n_rclamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -280, 0)
    n_rclamp.set_editor_property("min_default", 0.06)
    n_rclamp.set_editor_property("max_default", 0.22)
    MEL.connect_material_expressions(n_rmul, "", n_rclamp, "")

    n_spec = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -280, 140)
    n_spec.set_editor_property("r", 0.88)

    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -800, 520)
    n_glow = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -800, 640)
    n_glow.set_editor_property("parameter_name", "EyeGlowIntensity")
    n_glow.set_editor_property("default_value", 0.70)
    n_einv = MEL.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -800, 760)

    n_em = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, 560)
    n_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em.set_editor_property("description", "ChainWatcherEyeballGlow")
    n_em.set_editor_property("code", EYEBALL_EMISSIVE_HLSL)
    n_em.set_editor_property("inputs", [make_ci(k) for k in ("BaseCol", "TimeVal", "EyeGlowIntensity", "EyeInv")])
    MEL.connect_material_expressions(n_bc,   "RGB", n_em, "BaseCol")
    MEL.connect_material_expressions(n_time, "",    n_em, "TimeVal")
    MEL.connect_material_expressions(n_glow, "",    n_em, "EyeGlowIntensity")
    MEL.connect_material_expressions(n_einv, "",    n_em, "EyeInv")

    MEL.connect_material_property(n_bc,     "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_spec,   "",    u.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(n_rclamp, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm,    "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm,    "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(n_em,     "",    u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, "M_ChainWatcher_Eyeball")
    return mat


def build_forged_iron_material(tex_bc, tex_orm, tex_n) -> u.Material:
    mat = get_or_reset_material("M_ChainWatcher_ForgedIron")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mark_skeletal_usage(mat)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, -280)
    n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, 0)
    n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, 280)
    n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    n_vc  = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor, -820, 540)

    c_bc = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -420, -240)
    c_bc.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_bc.set_editor_property("description", "ForgedIronBaseColorEdgeWear")
    c_bc.set_editor_property("code", FORGED_IRON_BC_HLSL)
    c_bc.set_editor_property("inputs", [make_ci("BaseCol"), make_ci("EdgeR"), make_ci("CavG")])
    MEL.connect_material_expressions(n_bc, "RGB", c_bc, "BaseCol")
    MEL.connect_material_expressions(n_vc, "R",   c_bc, "EdgeR")
    MEL.connect_material_expressions(n_vc, "G",   c_bc, "CavG")

    c_orm = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    c_orm.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_orm.set_editor_property("description", "ForgedIronORMEdgeWear")
    c_orm.set_editor_property("code", FORGED_IRON_ORM_HLSL)
    c_orm.set_editor_property("inputs", [make_ci("OrmR"), make_ci("OrmG"), make_ci("OrmB"), make_ci("EdgeR"), make_ci("CavG")])
    MEL.connect_material_expressions(n_orm, "R", c_orm, "OrmR")
    MEL.connect_material_expressions(n_orm, "G", c_orm, "OrmG")
    MEL.connect_material_expressions(n_orm, "B", c_orm, "OrmB")
    MEL.connect_material_expressions(n_vc,  "R", c_orm, "EdgeR")
    MEL.connect_material_expressions(n_vc,  "G", c_orm, "CavG")

    def mask_ch(y_off, r, g, b):
        m = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -160, y_off)
        m.set_editor_property("r", r); m.set_editor_property("g", g); m.set_editor_property("b", b); m.set_editor_property("a", False)
        MEL.connect_material_expressions(c_orm, "", m, str(MEL.get_material_expression_input_names(m)[0]))
        return m

    m_ao  = mask_ch(-40, True, False, False)
    m_rgh = mask_ch(60,  False, True, False)
    m_met = mask_ch(160, False, False, True)

    MEL.connect_material_property(c_bc,  "",    u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(m_met, "",    u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(m_rgh, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(m_ao,  "",    u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    save_strict(mat, "M_ChainWatcher_ForgedIron")
    return mat


def main():
    t0 = time.time()
    EAL.make_directory(DEST_ROOT)
    EAL.make_directory(DST_TEX)
    EAL.make_directory(DST_MAT)

    # 1. Import 4K Body + 1K Hammered Iron PBR Textures
    body_bc  = import_texture(TEX_DIR / "T_ChainWatcher_Body_BC.png",  "T_ChainWatcher_Body_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   4096, False)
    body_n   = import_texture(TEX_DIR / "T_ChainWatcher_Body_N.png",   "T_ChainWatcher_Body_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 4096, True)
    body_orm = import_texture(TEX_DIR / "T_ChainWatcher_Body_ORM.png", "T_ChainWatcher_Body_ORM", False, u.TextureCompressionSettings.TC_MASKS,     4096, False)

    iron_bc  = import_texture(TEX_DIR / "T_ChainWatcher_LanternIron_BC.png",  "T_ChainWatcher_LanternIron_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   1024, False)
    iron_n   = import_texture(TEX_DIR / "T_ChainWatcher_LanternIron_N.png",   "T_ChainWatcher_LanternIron_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 1024, True)
    iron_orm = import_texture(TEX_DIR / "T_ChainWatcher_LanternIron_ORM.png", "T_ChainWatcher_LanternIron_ORM", False, u.TextureCompressionSettings.TC_MASKS,     1024, False)

    # 2. Build 4 dedicated SM6 materials (incl. 2-sided Chaos Cloth M_ChainWatcher_Loincloth) & reuse 3 verified LanternHusk MIs!
    mat_body      = build_body_material(body_bc, body_orm, body_n)
    mat_eyeball   = build_eyeball_material(body_bc, body_orm, body_n)
    mat_iron      = build_forged_iron_material(iron_bc, iron_orm, iron_n)
    mat_loincloth = build_loincloth_material()

    mi_glass = must_load(f"{LH_MAT}/MI_LanternHusk_CrackedGlass")
    mi_core  = must_load(f"{LH_MAT}/MI_LanternHusk_ArcaneCore")
    mi_hand  = must_load(f"{LH_MAT}/MI_LanternHusk_SeveredHand")

    # NOTE: LoinclothSimProxy MUST precede Loincloth in substring match order!
    slot_map = {
        "M_ChainWatcher_Body":              ("M_ChainWatcher_Body",              mat_body),
        "M_ChainWatcher_Eyeball":           ("M_ChainWatcher_Eyeball",           mat_eyeball),
        "M_ChainWatcher_ForgedIron":        ("M_ChainWatcher_ForgedIron",        mat_iron),
        "M_ChainWatcher_LoinclothSimProxy": ("M_ChainWatcher_LoinclothSimProxy", mat_loincloth),
        "M_ChainWatcher_Loincloth":         ("M_ChainWatcher_Loincloth",         mat_loincloth),
        "M_ChainWatcher_CrackedGlass":      ("M_ChainWatcher_CrackedGlass",      mi_glass),
        "M_ChainWatcher_ArcaneCore":        ("M_ChainWatcher_ArcaneCore",        mi_core),
        "M_ChainWatcher_SeveredHand":       ("M_ChainWatcher_SeveredHand",       mi_hand),
    }

    # 3. Import SK_ChainWatcher_LOD0.fbx + explicit LOD1 & LOD2
    fbx_lod0 = EXPORT_DIR / "SK_ChainWatcher_LOD0.fbx"
    fbx_lod1 = EXPORT_DIR / "SK_ChainWatcher_LOD1.fbx"
    fbx_lod2 = EXPORT_DIR / "SK_ChainWatcher_LOD2.fbx"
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
    except Exception:
        pass

    task = u.AssetImportTask()
    task.filename = str(fbx_lod0)
    task.destination_path = DEST_ROOT
    task.destination_name = "SK_ChainWatcher"
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    sk = must_load(f"{DEST_ROOT}/SK_ChainWatcher")
    sk.set_editor_property("enable_per_poly_collision", False)

    # Configure LOD0 MikkTSpace tangents & Full Precision UVs
    build0 = SK_SUB.get_lod_build_settings(sk, 0)
    build0.set_editor_property("recompute_normals", False)
    build0.set_editor_property("recompute_tangents", True)
    build0.set_editor_property("use_mikk_t_space", True)
    build0.set_editor_property("use_full_precision_u_vs", True)
    SK_SUB.set_lod_build_settings(sk, 0, build0)

    # Import explicit Blender-decimated LOD1 & LOD2
    lod_info = [{"lod": 0, "verts": int(SK_SUB.get_num_verts(sk, 0))}]
    for lod_idx, lf in ((1, fbx_lod1), (2, fbx_lod2)):
        r = SK_SUB.import_lod(sk, lod_idx, str(lf))
        if int(r) < 0:
            raise RuntimeError(f"SK_ChainWatcher LOD{lod_idx} import failed: {r}")
        lod_info.append({"lod": lod_idx, "verts": int(SK_SUB.get_num_verts(sk, lod_idx))})
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    # Bind all 6 SM6 material slots strictly by imported slot name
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
        # Preserve imported_material_slot_name on the existing SkeletalMaterial entry (it is read-only in UE5.8 Python!)
        sl.set_editor_property("material_slot_name", u.Name(matched[0]))
        sl.set_editor_property("material_interface", matched[1])
        new_mats.append(sl)
        bound_slots.append({"slot": matched[0], "asset": matched[1].get_path_name()})
    sk.set_editor_property("materials", new_mats)

    # Verify exact 290 cm scale gate!
    b = sk.get_bounds()
    o, e = b.origin, b.box_extent
    min_z = round(float(o.z - e.z), 2)
    max_z = round(float(o.z + e.z), 2)
    mesh_h = round(max_z - min_z, 2)
    print(f"[UE-SCALE] SK_ChainWatcher bounds Z=[{min_z}, {max_z}] height={mesh_h} cm (expected ~290 cm)", flush=True)
    if not (275.0 <= mesh_h <= 305.0):
        raise RuntimeError(f"SK_ChainWatcher scale gate FAILED! Expected ~290 cm, got {mesh_h} cm")

    # 4. Bake Miner-Standard V4 / Scheme C V2 PhysicsAsset via C++ UFUNCTION
    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if not phys:
        phys = u.load_asset(f"{DEST_ROOT}/SK_ChainWatcher_PhysicsAsset")
        if phys:
            sk.set_editor_property("physics_asset", phys)
    if not (hasattr(u, "ChainWatcherMonster") and hasattr(u.ChainWatcherMonster, "prepare_chain_watcher_physics")):
        raise RuntimeError("AChainWatcherMonster::PrepareChainWatcherPhysics missing! Rebuild FPSGAMEEditor first.")
    phys_ok = bool(u.ChainWatcherMonster.prepare_chain_watcher_physics(sk))
    print(f"[UE-PHYS] PrepareChainWatcherPhysics baked={phys_ok}", flush=True)
    if not phys_ok:
        raise RuntimeError("PrepareChainWatcherPhysics returned False!")

    # 5. Bind 1:1 Coincident Chaos Cloth onto tattered loincloth flaps (WitchRebuilt / LanternHusk standard!)
    if not hasattr(u.ChainWatcherMonster, "prepare_chain_watcher_loincloth_cloth"):
        raise RuntimeError("AChainWatcherMonster::PrepareChainWatcherLoinclothCloth missing! Rebuild FPSGAMEEditor first.")
    cloth_ok = bool(u.ChainWatcherMonster.prepare_chain_watcher_loincloth_cloth(sk))
    print(f"[UE-CLOTH] PrepareChainWatcherLoinclothCloth baked={cloth_ok}", flush=True)
    if not cloth_ok:
        raise RuntimeError("PrepareChainWatcherLoinclothCloth returned False!")

    save_strict(skel, "SK_ChainWatcher_Skeleton")
    save_strict(phys, "SK_ChainWatcher_PhysicsAsset")
    save_strict(sk, "SK_ChainWatcher")

    receipt = {
        "monster": "ChainWatcher",
        "version": "V2_3_LoinclothChaosCloth",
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
            "loincloth_cloth_baked": cloth_ok,
        },
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] STEP3_CHAIN_WATCHER_UE5_IMPORT=PASS height={mesh_h}cm lods={len(lod_info)} receipt={RECEIPT_PATH}", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
