"""
Step 3: Import CandleHusk (持烛魔偶) 5-Candle Gothic Candelabra PBR Textures,
Substrate SM6 Materials, Standalone Prop SM_CandleHusk_Candelabra (3 LODs + 5 Wick Sockets),
Two-Stage Plan A Chaos Cloth SK_CandleHusk (3 Non-Nanite LODs + 5 exact RefSkeleton Wick Sockets),
and SK_CandleHusk_CorpseFollow (3 Non-Nanite LODs) into UE 5.8.

Outputs:
  - /Game/Monsters/CandleHusk/Textures/T_CandleHusk_{CandelabraIron,TallowWax,GripLeather}_{BC,N,ORM}
  - /Game/Monsters/CandleHusk/Materials/M_CandleHusk_{CandelabraPBR,WickEmber}, MI_CandleHusk_{CandelabraIron,TallowWax,GripLeather,WickEmber}
  - /Game/Monsters/CandleHusk/Props/SM_CandleHusk_Candelabra (3 Non-Nanite LODs + 5 sockets)
  - /Game/Monsters/CandleHusk/SK_CandleHusk (V3.7b Plan A Cloth + 3 LODs + 5 exact weapon_r sockets)
  - /Game/Monsters/CandleHusk/CorpseFollow/SK_CandleHusk_CorpseFollow (3 LODs)
  - Receipt: F:/FPSGAMEData/ArtProduction/CandleHusk/V1_CandelabraWeapon/ue5_import_receipt.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import unreal as u

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk")
TEX_DIR = SRC_DIR / "Textures"
PROP_FBX = str(SRC_DIR / "SM_CandleHusk_Candelabra.fbx")
CLOTH_SRC_FBX = str(SRC_DIR / "SK_CandleHusk_ClothBuildSource.fbx")
LIVE_RENDER_FBX = str(SRC_DIR / "SK_CandleHusk.fbx")
CORPSE_FBX = str(SRC_DIR / "SK_CandleHusk_CorpseFollow.fbx")
SOCKETS_JSON = SRC_DIR / "candle_sockets.json"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CandleHusk\V2_PolearmGrip")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt.json"

DEST = "/Game/Monsters/CandleHusk"
PROP_DEST = DEST + "/Props"
CORPSE_DEST = DEST + "/CorpseFollow"
LANTERN_DEST = "/Game/Monsters/LanternHusk"

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def load_req(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Required asset missing: {path}")
    return obj


def create_or_load(name: str, folder: str, cls, factory):
    return u.load_asset(folder + "/" + name) or TOOLS.create_asset(name, folder, cls, factory)


def import_file(file_path: str, name: str, folder: str, options=None):
    task = u.AssetImportTask()
    task.filename = str(file_path)
    task.destination_name = name
    task.destination_path = folder
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.replace_existing_settings = True
    if options is not None:
        task.options = options
        if isinstance(options, u.FbxImportUI):
            task.factory = u.FbxFactory()
    TOOLS.import_asset_tasks([task])
    return load_req(folder + "/" + name)


def import_texture(fname: str, asset_name: str, semantic: str, max_size: int = 2048, force: bool = False):
    existing = u.load_asset(f"{DEST}/Textures/{asset_name}")
    if existing and not force:
        return existing
    fpath = TEX_DIR / fname
    if not fpath.exists():
        raise RuntimeError(f"Missing texture: {fpath}")
    tex = import_file(str(fpath), asset_name, DEST + "/Textures")
    is_srgb = semantic == "BaseColor"
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("lod_bias", 0)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("global_force_mip_levels_to_be_resident", False)
    tex.set_editor_property("virtual_texture_streaming", False)
    if semantic == "Normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_CHARACTER_NORMAL_MAP)
        tex.set_editor_property("flip_green_channel", False)
    elif semantic == "ORM":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_CHARACTER)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_CHARACTER)
    tex.set_editor_property(
        "mip_gen_settings",
        u.TextureMipGenSettings.TMGS_SHARPEN1 if semantic == "BaseColor" else u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP,
    )
    LIB.save_loaded_asset(tex, False)
    return tex


def find_substrate_pin(substrate, kw: str):
    avail = [str(p) for p in MEL.get_material_expression_input_names(substrate)]
    k = kw.lower().replace(" ", "")
    for p in avail:
        if p.lower().replace(" ", "") == k:
            return p
    for p in avail:
        if k in p.lower().replace(" ", ""):
            return p
    return None


def make_eye_adaptation_inv_clamp(mat, x: int, y: int, lo: float = 0.35, hi: float = 2.20):
    """Day/night exposure-safe emissive compensation via EyeAdaptationInverse clamped to [lo, hi]."""
    eye_cls = getattr(u, "MaterialExpressionEyeAdaptationInverse", None)
    if eye_cls is None:
        c = MEL.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", 1.0)
        return c
    n_one = MEL.create_material_expression(mat, u.MaterialExpressionConstant, x - 200, y)
    n_one.set_editor_property("r", 1.0)
    n_eye = MEL.create_material_expression(mat, eye_cls, x, y)
    in_names = [str(p) for p in MEL.get_material_expression_input_names(n_eye)]
    if in_names:
        MEL.connect_material_expressions(n_one, "", n_eye, in_names[0])
    n_cl = MEL.create_material_expression(mat, u.MaterialExpressionClamp, x + 180, y)
    n_cl.set_editor_property("min_default", float(lo))
    n_cl.set_editor_property("max_default", float(hi))
    MEL.connect_material_expressions(n_eye, "", n_cl, "")
    return n_cl


def wire_candelabra_pbr_master(mat, t_bc, t_nm, t_orm):
    """
    Substrate SM6 PBR master for forged candelabra iron, grip leather, and tallow beeswax.
    Supports optional top-of-candle subsurface warm honey-amber wax glow (WarmWaxGlow > 0)
    driven smoothly along UV.V in [0.70..0.97] with EyeAdaptationInverse compensation!
    """
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_SURFACE)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_morph_targets", True)
    mat.set_editor_property("two_sided", False)

    def make_tex(pname, tex_obj, stype, x, y):
        n = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("texture", tex_obj)
        n.set_editor_property("sampler_type", stype)
        return n

    def make_scalar(pname, val, x, y):
        n = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", float(val))
        return n

    def make_vec(pname, rgba, x, y):
        n = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", u.LinearColor(*rgba))
        return n

    n_bc = make_tex("BaseColor", t_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR, -900, -260)
    n_orm = make_tex("ORM", t_orm, u.MaterialSamplerType.SAMPLERTYPE_MASKS, -900, 80)
    n_nm = make_tex("Normal", t_nm, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -900, 380)

    n_tint = make_vec("BaseColorTint", (1.0, 1.0, 1.0, 1.0), -900, -480)
    n_bc_final = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -520, -320)
    MEL.connect_material_expressions(n_bc, "RGB", n_bc_final, "A")
    MEL.connect_material_expressions(n_tint, "RGB", n_bc_final, "B")

    n_spec = make_scalar("Specular", 0.50, -520, -80)
    n_rbias = make_scalar("RoughnessBias", 0.0, -700, 180)
    n_radd = MEL.create_material_expression(mat, u.MaterialExpressionAdd, -480, 120)
    MEL.connect_material_expressions(n_orm, "G", n_radd, "A")
    MEL.connect_material_expressions(n_rbias, "", n_radd, "B")
    n_rclamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -280, 120)
    n_rclamp.set_editor_property("min_default", 0.14)
    n_rclamp.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(n_radd, "", n_rclamp, "")

    # Subtle flame-lit subsurface honey glow near candle top (V in [0.68..0.97], 0.0 on iron/leather!)
    n_uv = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1100, 680)
    n_cm_g = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -920, 680)
    n_cm_g.set_editor_property("r", False)
    n_cm_g.set_editor_property("g", True)
    MEL.connect_material_expressions(n_uv, "", n_cm_g, "")

    # Note: UE UV.y=0 at top of texture (v=1 in Blender -> UV.y = 1 - v in UE!)
    # Check both ends cleanly: in Blender candle UV.v=0.95 -> UE UV.y=0.05 (top of candle!).
    # So top_mask = Clamp((0.32 - UV.y) / 0.28, 0, 1)^1.6 * Clamp(UV.y / 0.035, 0.25, 1.0)
    n_c32 = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -920, 820)
    n_c32.set_editor_property("r", 0.34)
    n_sub = MEL.create_material_expression(mat, u.MaterialExpressionSubtract, -720, 720)
    MEL.connect_material_expressions(n_c32, "", n_sub, "A")
    MEL.connect_material_expressions(n_cm_g, "", n_sub, "B")
    n_div_c = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -720, 860)
    n_div_c.set_editor_property("r", 3.4)
    n_mul_m = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -540, 740)
    MEL.connect_material_expressions(n_sub, "", n_mul_m, "A")
    MEL.connect_material_expressions(n_div_c, "", n_mul_m, "B")
    n_cl_m = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -380, 740)
    n_cl_m.set_editor_property("min_default", 0.0)
    n_cl_m.set_editor_property("max_default", 1.0)
    MEL.connect_material_expressions(n_mul_m, "", n_cl_m, "")

    n_glow_str = make_scalar("WarmWaxGlow", 0.0, -540, 920)
    n_glow_col = make_vec("WarmWaxGlowColor", (1.0, 0.52, 0.14, 1.0), -540, 1060)
    n_eye = make_eye_adaptation_inv_clamp(mat, -540, 1220, 0.35, 2.0)

    n_gs1 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -200, 820)
    MEL.connect_material_expressions(n_cl_m, "", n_gs1, "A")
    MEL.connect_material_expressions(n_glow_str, "", n_gs1, "B")
    n_gs2 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -40, 880)
    MEL.connect_material_expressions(n_gs1, "", n_gs2, "A")
    MEL.connect_material_expressions(n_eye, "", n_gs2, "B")
    n_emiss = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, 120, 960)
    MEL.connect_material_expressions(n_glow_col, "RGB", n_emiss, "A")
    MEL.connect_material_expressions(n_gs2, "", n_emiss, "B")

    substrate = MEL.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 360, 40)
    substrate.set_editor_property("shading_model_override", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for src, out_p, prop, skw in (
        (n_bc_final, "", u.MaterialProperty.MP_BASE_COLOR, "BaseColor"),
        (n_orm, "B", u.MaterialProperty.MP_METALLIC, "Metallic"),
        (n_spec, "", u.MaterialProperty.MP_SPECULAR, "Specular"),
        (n_rclamp, "", u.MaterialProperty.MP_ROUGHNESS, "Roughness"),
        (n_nm, "RGB", u.MaterialProperty.MP_NORMAL, "Normal"),
        (n_emiss, "", u.MaterialProperty.MP_EMISSIVE_COLOR, "EmissiveColor"),
    ):
        MEL.connect_material_property(src, out_p, prop)
        sp = find_substrate_pin(substrate, skw)
        if sp:
            MEL.connect_material_expressions(src, out_p, substrate, sp)

    MEL.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    if not MEL.connect_material_property(substrate, "", u.MaterialProperty.MP_FRONT_MATERIAL):
        raise RuntimeError(f"Cannot connect Substrate -> MP_FRONT_MATERIAL on {mat.get_name()}")

    MEL.layout_material_expressions(mat)
    errs = MEL.recompile_material(mat)
    if errs:
        raise RuntimeError(f"{mat.get_name()} shader errors: {errs}")
    LIB.save_loaded_asset(mat, False)


def wire_wick_ember_master(mat):
    """Substrate SM6 glowing hot candle wick ember tip with EyeAdaptationInverse compensation."""
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_SURFACE)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("two_sided", False)

    n_bc = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, -220)
    n_bc.set_editor_property("constant", u.LinearColor(0.08, 0.03, 0.01, 1.0))
    n_rough = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -420, -60)
    n_rough.set_editor_property("r", 0.85)
    n_met = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -420, 40)
    n_met.set_editor_property("r", 0.0)

    n_col = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -600, 200)
    n_col.set_editor_property("parameter_name", "EmberColor")
    n_col.set_editor_property("default_value", u.LinearColor(1.0, 0.40, 0.06, 1.0))
    n_boost = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -600, 380)
    n_boost.set_editor_property("parameter_name", "EmberIntensity")
    n_boost.set_editor_property("default_value", 6.5)
    n_eye = make_eye_adaptation_inv_clamp(mat, -600, 520, 0.35, 2.2)

    n_m1 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -300, 360)
    MEL.connect_material_expressions(n_boost, "", n_m1, "A")
    MEL.connect_material_expressions(n_eye, "", n_m1, "B")
    n_em = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -120, 260)
    MEL.connect_material_expressions(n_col, "RGB", n_em, "A")
    MEL.connect_material_expressions(n_m1, "", n_em, "B")

    substrate = MEL.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 200, 40)
    substrate.set_editor_property("shading_model_override", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for src, out_p, prop, skw in (
        (n_bc, "", u.MaterialProperty.MP_BASE_COLOR, "BaseColor"),
        (n_met, "", u.MaterialProperty.MP_METALLIC, "Metallic"),
        (n_rough, "", u.MaterialProperty.MP_ROUGHNESS, "Roughness"),
        (n_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR, "EmissiveColor"),
    ):
        MEL.connect_material_property(src, out_p, prop)
        sp = find_substrate_pin(substrate, skw)
        if sp:
            MEL.connect_material_expressions(src, out_p, substrate, sp)

    if not MEL.connect_material_property(substrate, "", u.MaterialProperty.MP_FRONT_MATERIAL):
        raise RuntimeError(f"Cannot connect Substrate -> MP_FRONT_MATERIAL on {mat.get_name()}")
    MEL.layout_material_expressions(mat)
    errs = MEL.recompile_material(mat)
    if errs:
        raise RuntimeError(f"{mat.get_name()} shader errors: {errs}")
    LIB.save_loaded_asset(mat, False)


def make_mi(name: str, parent, tex_params: dict, scalar_params: dict, vec_params: dict = None):
    mi = create_or_load(name, DEST + "/Materials", u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    for k, v in tex_params.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in scalar_params.items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    if vec_params:
        for k, v in vec_params.items():
            MEL.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*v))
    MEL.update_material_instance(mi)
    LIB.save_loaded_asset(mi, False)
    return mi


def make_sk_opts(sk_skel):
    sk_opts = u.FbxImportUI()
    sk_opts.automated_import_should_detect_type = False
    sk_opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    sk_opts.import_as_skeletal = True
    sk_opts.import_mesh = True
    sk_opts.import_animations = False
    sk_opts.import_materials = False
    sk_opts.import_textures = False
    sk_opts.skeleton = sk_skel
    sk_opts.create_physics_asset = False
    sk_data = sk_opts.skeletal_mesh_import_data
    sk_data.set_editor_property("convert_scene", True)
    sk_data.set_editor_property("convert_scene_unit", True)
    sk_data.set_editor_property("import_uniform_scale", 1.0)
    sk_data.set_editor_property("import_morph_targets", True)
    sk_data.set_editor_property("use_t0_as_ref_pose", True)
    sk_data.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
    sk_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    return sk_opts


def make_sm_opts():
    sm_opts = u.FbxImportUI()
    sm_opts.automated_import_should_detect_type = False
    sm_opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_opts.import_as_skeletal = False
    sm_opts.import_mesh = True
    sm_opts.import_materials = False
    sm_opts.import_textures = False
    sm_data = sm_opts.static_mesh_import_data
    sm_data.set_editor_property("convert_scene", True)
    sm_data.set_editor_property("convert_scene_unit", True)
    sm_data.set_editor_property("import_uniform_scale", 1.0)
    sm_data.set_editor_property("combine_meshes", True)
    sm_data.set_editor_property("auto_generate_collision", False)
    sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    return sm_opts


def main():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    sock_data = json.loads(SOCKETS_JSON.read_text(encoding="utf-8"))
    sockets_meta = sock_data["sockets"]
    assert len(sockets_meta) == 5, f"Expected 5 candle wick sockets, got {len(sockets_meta)}"

    # 1. Import 9 new 2K/1K PBR textures
    t_iron_bc = import_texture("T_CandleHusk_CandelabraIron_BC.png", "T_CandleHusk_CandelabraIron_BC", "BaseColor", 2048)
    t_iron_n  = import_texture("T_CandleHusk_CandelabraIron_N.png",  "T_CandleHusk_CandelabraIron_N",  "Normal",    2048)
    t_iron_orm = import_texture("T_CandleHusk_CandelabraIron_ORM.png", "T_CandleHusk_CandelabraIron_ORM", "ORM", 2048)

    t_wax_bc = import_texture("T_CandleHusk_TallowWax_BC.png", "T_CandleHusk_TallowWax_BC", "BaseColor", 2048)
    t_wax_n  = import_texture("T_CandleHusk_TallowWax_N.png",  "T_CandleHusk_TallowWax_N",  "Normal",    2048)
    t_wax_orm = import_texture("T_CandleHusk_TallowWax_ORM.png", "T_CandleHusk_TallowWax_ORM", "ORM", 2048)

    t_lth_bc = import_texture("T_CandleHusk_GripLeather_BC.png", "T_CandleHusk_GripLeather_BC", "BaseColor", 1024)
    t_lth_n  = import_texture("T_CandleHusk_GripLeather_N.png",  "T_CandleHusk_GripLeather_N",  "Normal",    1024)
    t_lth_orm = import_texture("T_CandleHusk_GripLeather_ORM.png", "T_CandleHusk_GripLeather_ORM", "ORM", 1024)

    # 2. Build Substrate SM6 Materials & MIs
    m_pbr = create_or_load("M_CandleHusk_CandelabraPBR", DEST + "/Materials", u.Material, u.MaterialFactoryNew())
    wire_candelabra_pbr_master(m_pbr, t_iron_bc, t_iron_n, t_iron_orm)

    m_ember = create_or_load("M_CandleHusk_WickEmber", DEST + "/Materials", u.Material, u.MaterialFactoryNew())
    wire_wick_ember_master(m_ember)

    mi_cand_iron = make_mi(
        "MI_CandleHusk_CandelabraIron", m_pbr,
        {"BaseColor": t_iron_bc, "Normal": t_iron_n, "ORM": t_iron_orm},
        {"Specular": 0.56, "RoughnessBias": -0.04, "WarmWaxGlow": 0.0},
        {"BaseColorTint": (1.12, 1.08, 1.04, 1.0)},
    )
    mi_cand_leather = make_mi(
        "MI_CandleHusk_GripLeather", m_pbr,
        {"BaseColor": t_lth_bc, "Normal": t_lth_n, "ORM": t_lth_orm},
        {"Specular": 0.34, "RoughnessBias": 0.02, "WarmWaxGlow": 0.0},
        {"BaseColorTint": (1.05, 1.02, 1.00, 1.0)},
    )
    mi_cand_wax = make_mi(
        "MI_CandleHusk_TallowWax", m_pbr,
        {"BaseColor": t_wax_bc, "Normal": t_wax_n, "ORM": t_wax_orm},
        {"Specular": 0.42, "RoughnessBias": -0.04, "WarmWaxGlow": 0.42},
        {"BaseColorTint": (1.04, 1.01, 0.96, 1.0), "WarmWaxGlowColor": (1.0, 0.54, 0.14, 1.0)},
    )
    mi_cand_ember = make_mi(
        "MI_CandleHusk_WickEmber", m_ember,
        {},
        {"EmberIntensity": 7.5},
        {"EmberColor": (1.0, 0.42, 0.06, 1.0)},
    )

    # 3. Import Standalone Prop SM_CandleHusk_Candelabra (3 Non-Nanite LODs + simple collision + 5 sockets)
    sm_prop = import_file(PROP_FBX, "SM_CandleHusk_Candelabra", PROP_DEST, make_sm_opts())
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    prop_mat_map = {
        "M_CandleHusk_CandelabraIron": ("CandelabraIron", mi_cand_iron),
        "M_CandleHusk_GripLeather":    ("GripLeather",    mi_cand_leather),
        "M_CandleHusk_TallowWax":      ("TallowWax",      mi_cand_wax),
        "M_CandleHusk_WickEmber":      ("WickEmber",      mi_cand_ember),
    }
    sm_mats = list(sm_prop.get_editor_property("static_materials"))
    for i, sl in enumerate(sm_mats):
        try:
            imp_name = str(sl.get_editor_property("imported_material_slot_name"))
        except Exception:
            imp_name = ""
        cur_name = str(sl.get_editor_property("material_slot_name"))
        key = imp_name if (imp_name and imp_name != "None") else cur_name
        matched = None
        for k, pair in prop_mat_map.items():
            if k in key or pair[0] in key:
                matched = pair
                break
        if not matched:
            raise RuntimeError(f"Unmatched SM_CandleHusk_Candelabra slot[{i}]: imp={imp_name}, cur={cur_name}")
        sl.set_editor_property("material_slot_name", u.Name(matched[0]))
        sl.set_editor_property("material_interface", matched[1])
        sm_mats[i] = sl
    sm_prop.set_editor_property("static_materials", sm_mats)

    # Explicitly keep Non-Nanite with 3 clean LODs + simple capsule collision
    nanite_s = sm_prop.get_editor_property("nanite_settings")
    nanite_s.enabled = False
    sm_prop.set_editor_property("nanite_settings", nanite_s)

    red_opts = u.StaticMeshReductionOptions()
    red_opts.auto_compute_lod_screen_size = False
    lod_cfgs = []
    for pct, ss in ((1.0, 1.0), (0.50, 0.25), (0.22, 0.08)):
        rs = u.StaticMeshReductionSettings()
        rs.percent_triangles = pct
        rs.screen_size = ss
        lod_cfgs.append(rs)
    red_opts.reduction_settings = lod_cfgs
    SM_SUB.set_lods(sm_prop, red_opts)
    SM_SUB.remove_collisions(sm_prop)
    coll_enum = getattr(u, "ScriptCollisionShapeType", None) or u.ScriptingCollisionShapeType
    SM_SUB.add_simple_collisions(sm_prop, coll_enum.CAPSULE)

    # Add 5 candle_wick_1..5 sockets directly on standalone StaticMesh
    for s in sockets_meta:
        sname = u.Name(s["name"])
        existing = sm_prop.find_socket(sname)
        if existing:
            sm_prop.remove_socket(existing)
        sk = u.StaticMeshSocket(outer=sm_prop, name=s["name"])
        sk.set_editor_property("socket_name", sname)
        loc = s["prop_ue_cm"]
        sk.set_editor_property("relative_location", u.Vector(float(loc[0]), float(loc[1]), float(loc[2])))
        sk.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
        sk.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))
        sm_prop.add_socket(sk)

    LIB.save_loaded_asset(sm_prop, False)
    prop_lod_cnt = int(SM_SUB.get_lod_count(sm_prop))
    prop_lod_verts = [int(SM_SUB.get_number_verts(sm_prop, i)) for i in range(prop_lod_cnt)]
    prop_lod_tris = [int(sm_prop.get_num_triangles(i)) if hasattr(sm_prop, "get_num_triangles") else 0 for i in range(prop_lod_cnt)]
    u.log(f"PROP_SM_CANDELABRA=PASS lods={prop_lod_cnt} verts={prop_lod_verts} tris={prop_lod_tris}")

    # 4. Prepare shared Skeleton, PhysicsAsset & LanternHusk V3.7b Materials for SK_CandleHusk
    sk_skel = load_req(f"{LANTERN_DEST}/SK_LanternHusk_Skeleton")
    pa = load_req(f"{LANTERN_DEST}/PA_LanternHusk")

    mi_skirt = load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_RobeSkirtV3")
    mi_upper = load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_RobeUpperV3")
    mi_leather = load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_RobeLeatherV3")
    mi_body_skin = load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_BodySkin")

    slot_map = {
        "M_LanternHusk_RobeSkirtV3":         ("RobeSkirtV3",                 mi_skirt),
        "M_LanternHusk_RobeUpperV3":         ("RobeUpperV3",                 mi_upper),
        "M_LanternHusk_RobeLeatherV3":       ("RobeLeatherV3",               mi_leather),
        "M_LanternHusk_RobeSimulationProxy": ("RobeSimulationProxy",         mi_skirt),
        "M_LanternHusk_BodySkin":            ("MI_LanternHusk_BodySkin",     mi_body_skin),
        "M_LanternHusk_SeveredHand":         ("MI_LanternHusk_SeveredHand",  load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_SeveredHand")),
        "M_LanternHusk_ForgedIron":          ("MI_LanternHusk_ForgedIron",   load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_ForgedIron")),
        "M_LanternHusk_NeckFlesh":           ("MI_LanternHusk_NeckFlesh",    load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_NeckFlesh")),
        "M_LanternHusk_BlackSuture":         ("MI_LanternHusk_BlackSuture",  load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_BlackSuture")),
        "M_LanternHusk_ArcaneCore":          ("MI_LanternHusk_ArcaneCore",   load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_ArcaneCore")),
        "M_LanternHusk_CrackedGlass":        ("MI_LanternHusk_CrackedGlass", load_req(f"{LANTERN_DEST}/Materials/MI_LanternHusk_CrackedGlass")),
        "M_CandleHusk_CandelabraIron":       ("CandelabraIron",              mi_cand_iron),
        "M_CandleHusk_GripLeather":          ("GripLeather",                 mi_cand_leather),
        "M_CandleHusk_TallowWax":            ("TallowWax",                   mi_cand_wax),
        "M_CandleHusk_WickEmber":            ("WickEmber",                   mi_cand_ember),
    }

    def bind_slots(target_mesh):
        slots = list(target_mesh.get_editor_property("materials"))
        bound = []
        for i, sl in enumerate(slots):
            imp_name = str(sl.get_editor_property("imported_material_slot_name"))
            cur_name = str(sl.material_slot_name)
            key = imp_name if (imp_name and imp_name != "None") else cur_name
            matched = None
            for k, pair in slot_map.items():
                if k in key or pair[0] == key or (len(key) >= 4 and key in pair[0]):
                    matched = pair
                    break
            if not matched:
                raise RuntimeError(f"Unmatched slot[{i}] on {target_mesh.get_name()}: imp={imp_name}, cur={cur_name}")
            sl.material_slot_name = u.Name(matched[0])
            sl.material_interface = matched[1]
            slots[i] = sl
            bound.append({"index": i, "imported": imp_name, "slot": matched[0], "mi": matched[1].get_name()})
        target_mesh.set_editor_property("materials", slots)
        return bound

    # 5. STAGE 1: Import SK_CandleHusk_ClothBuildSource.fbx -> Extract V3.7b Plan A Cloth!
    mesh = import_file(CLOTH_SRC_FBX, "SK_CandleHusk", DEST, make_sk_opts(sk_skel))
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    bind_slots(mesh)
    mesh.set_editor_property("physics_asset", pa)
    mesh.set_editor_property("enable_per_poly_collision", False)
    assert u.LanternHuskMonster.build_lantern_husk_drape(mesh), "Stage 1 CandleHusk cloth extraction failed!"
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    LIB.save_loaded_asset(mesh, False)
    u.log("STAGE1_CANDLEHUSK_CLOTH_EXTRACTED=PASS")

    # 6. STAGE 2: Re-import clean proxy-free SK_CandleHusk.fbx -> Bind Plan A Cloth + 3 LODs + 5 exact Wick Sockets!
    mesh = import_file(LIVE_RENDER_FBX, "SK_CandleHusk", DEST, make_sk_opts(sk_skel))
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    bind_slots(mesh)
    mesh.set_editor_property("physics_asset", pa)
    mesh.set_editor_property("enable_per_poly_collision", False)

    build = SK_SUB.get_lod_build_settings(mesh, 0)
    build.set_editor_property("recompute_normals", False)
    build.set_editor_property("recompute_tangents", True)
    build.set_editor_property("use_mikk_t_space", True)
    build.set_editor_property("use_full_precision_u_vs", True)
    SK_SUB.set_lod_build_settings(mesh, 0, build)

    assert u.LanternHuskMonster.build_lantern_husk_drape(mesh), "Stage 2 CandleHusk drape bind failed!"
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    cfg_lods_fn = getattr(u.LanternHuskMonster, "configure_lantern_husk_distance_lods", None) or getattr(
        u.LanternHuskMonster, "configure_lantern_husk_distance_lo_ds"
    )
    assert cfg_lods_fn(mesh), "ConfigureLanternHuskDistanceLODs failed on SK_CandleHusk!"
    assert SK_SUB.regenerate_lod(mesh, 3, False, False), "SK_CandleHusk regenerate_lod(3) failed!"
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    bound_slots = bind_slots(mesh)

    # Assert strict zero-spike anti-fallback cloth mapping gates!
    mapping_post = str(u.LanternHuskMonster.inspect_lantern_husk_drape_mapping(mesh))
    u.log("CANDLEHUSK_DRAPE_MAPPING:\n" + mapping_post)
    lines = [ln.strip() for ln in mapping_post.splitlines() if ln.strip()]
    assert len(lines) == 1, f"Expected 1 bound skirt cloth section, got {lines}"
    ln = lines[0]
    assert "detached_dynamic_fallback=0 " in ln, f"Spike risk: {ln}"
    assert "over_2=0 " in ln, f"Spike risk: {ln}"
    assert "invalid=0 " in ln, f"Invalid index: {ln}"
    for tok in ln.split():
        if tok.startswith("max_abs_bary="):
            assert float(tok.split("=")[1]) <= 1.251, f"Bary > 1.25: {ln}"
        if tok.startswith("max_offset_cm="):
            assert float(tok.split("=")[1]) <= 3.5, f"Offset > 3.5 cm: {ln}"

    # Write exact RefSkeleton-converted mesh-level sockets candle_wick_1..5 on weapon_r!
    s_names = [u.Name(s["name"]) for s in sockets_meta]
    s_locs = [u.Vector(*[float(v) for v in s["skel_comp_ue_cm"]]) for s in sockets_meta]
    s_ups = [u.Vector(*[float(v) for v in s["skel_comp_up_ue"]]) for s in sockets_meta]
    assert u.LanternHuskMonster.set_candle_husk_wick_sockets(mesh, s_names, s_locs, s_ups), "SetCandleHuskWickSockets failed!"
    for s in sockets_meta:
        assert mesh.find_socket(u.Name(s["name"])) is not None, f"Missing socket {s['name']} on SK_CandleHusk!"

    LIB.save_loaded_asset(mesh, False)

    # 7. STAGE 3: Import SK_CandleHusk_CorpseFollow + 3 Non-Nanite LODs
    corpse = import_file(CORPSE_FBX, "SK_CandleHusk_CorpseFollow", CORPSE_DEST, make_sk_opts(sk_skel))
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    bind_slots(corpse)
    corpse.set_editor_property("physics_asset", pa)
    corpse.set_editor_property("enable_per_poly_collision", False)
    cbuild = SK_SUB.get_lod_build_settings(corpse, 0)
    cbuild.set_editor_property("recompute_normals", False)
    cbuild.set_editor_property("recompute_tangents", True)
    cbuild.set_editor_property("use_mikk_t_space", True)
    cbuild.set_editor_property("use_full_precision_u_vs", True)
    SK_SUB.set_lod_build_settings(corpse, 0, cbuild)
    assert SK_SUB.regenerate_lod(corpse, 3, False, False), "CorpseFollow regenerate_lod(3) failed!"
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    corpse_slots = bind_slots(corpse)
    u.LanternHuskMonster.set_candle_husk_wick_sockets(corpse, s_names, s_locs, s_ups)
    LIB.save_loaded_asset(corpse, False)

    lod_count = int(SK_SUB.get_lod_count(mesh))
    receipt = {
        "version": "CandleHusk_V2_2_Polearm180cm_RealFistLock_PlanAZeroClip",
        "polearm_length_cm": sock_data.get("total_length_cm"),
        "fist_grip_audit": sock_data.get("fist_grip_audit"),
        "prop_mesh": sm_prop.get_path_name(),
        "prop_lod_tris": prop_lod_tris,
        "skeletal_mesh": mesh.get_path_name(),
        "corpse_mesh": corpse.get_path_name(),
        "shared_skeleton": sk_skel.get_path_name(),
        "shared_physics_asset": pa.get_path_name(),
        "cloth_assets": [c.get_name() for c in mesh.get_editor_property("mesh_clothing_assets")],
        "wick_sockets": [s["name"] for s in sockets_meta],
        "drape_mapping_post_lod": lines,
        "lod_count": lod_count,
        "lod_verts": [int(SK_SUB.get_num_verts(mesh, i)) for i in range(lod_count)],
        "corpse_lod_verts": [int(SK_SUB.get_num_verts(corpse, i)) for i in range(int(SK_SUB.get_lod_count(corpse)))],
        "bound_slots": bound_slots,
        "corpse_slots_count": len(corpse_slots),
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("STEP3_CANDLEHUSK_IMPORT=PASS " + json.dumps(receipt, ensure_ascii=False))
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
