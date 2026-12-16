"""
Step 3 (V3.0): Import LanternHusk V3 Textures, Upgraded Substrate SM6 Robe Master & MIs,
Two-Stage Plan A Chaos Cloth SK_LanternHusk (with 3 Non-Nanite LODs & Zero-Fallback Anti-Spike Assert),
and Dedicated Leg-Following SK_LanternHusk_CorpseFollow into UE 5.8.

Outputs:
  - /Game/Monsters/LanternHusk/Textures/T_LanternHusk_{GothicWoolV3,RobeLeatherV3}_{BC,N,ORM}, T_LanternHusk_BodySkinV3_BC
  - /Game/Monsters/LanternHusk/Materials/M_LanternHusk_RobePBR (upgraded Substrate SM6 with TatterMask VCol AO & Fray)
  - /Game/Monsters/LanternHusk/Materials/MI_LanternHusk_{RobeSkirtV3,RobeUpperV3,RobeLeatherV3}
  - /Game/Monsters/LanternHusk/Materials/MI_LanternHusk_BodySkin (updated to BodySkinV3_BC)
  - /Game/Monsters/LanternHusk/SK_LanternHusk (Plan A LanternHusk_SkirtDrapeV3 + 3 Non-Nanite LODs)
  - /Game/Monsters/LanternHusk/CorpseFollow/SK_LanternHusk_CorpseFollow (3 Non-Nanite LODs)
  - Receipt: F:/FPSGAMEData/ArtProduction/LanternHusk/V3_ScratchRobe/ue5_import_receipt_v3.json
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import unreal as u

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V3_ScratchRobe")
TEX_DIR = SRC_DIR / "Textures"
CLOTH_SRC_FBX = str(SRC_DIR / "SK_LanternHusk_ClothBuildSource.fbx")
LIVE_RENDER_FBX = str(SRC_DIR / "SK_LanternHusk.fbx")
CORPSE_FBX = str(SRC_DIR / "SK_LanternHusk_CorpseFollow.fbx")

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\LanternHusk\V3_ScratchRobe")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt_v3.json"

DEST = "/Game/Monsters/LanternHusk"
CORPSE_DEST = DEST + "/CorpseFollow"
TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)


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


def import_texture(fname: str, asset_name: str, semantic: str, max_size: int = 2048, force_reimport: bool = False):
    existing = u.load_asset(f"{DEST}/Textures/{asset_name}")
    if existing and not force_reimport:
        return existing
    fpath = TEX_DIR / fname
    if not fpath.exists():
        raise RuntimeError(f"Missing V3 texture: {fpath}")
    tex = import_file(str(fpath), asset_name, DEST + "/Textures")
    is_srgb = semantic in ("BaseColor",)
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


def wire_robe_v3_substrate_master(mat, t_bc, t_nm, t_orm):
    """Upgrade M_LanternHusk_RobePBR to Substrate SM6 with TatterMask VertexColor AO & ash-fray wear."""
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_SURFACE)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_morph_targets", True)
    mat.set_editor_property("used_with_clothing", True)
    mat.set_editor_property("two_sided", True)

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

    n_bc = make_tex("BaseColor", t_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR, -980, -320)
    n_orm = make_tex("ORM", t_orm, u.MaterialSamplerType.SAMPLERTYPE_MASKS, -980, 60)
    n_nm = make_tex("Normal", t_nm, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -980, 340)

    # Seamless periodic micro-weave detail normal (UV * DetailTiling -> 100% zero mipmap seam, tactile coarse wool at 15cm zoom!)
    n_det_tile = make_scalar("DetailTiling", 10.0, -1180, 560)
    n_det_str = make_scalar("DetailNormalStrength", 0.72, -980, 740)
    n_uv = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1180, 440)
    n_uv_det = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -940, 480)
    MEL.connect_material_expressions(n_uv, "", n_uv_det, "A")
    MEL.connect_material_expressions(n_det_tile, "", n_uv_det, "B")

    n_det_nm = make_tex("DetailNormal", t_nm, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -680, 520)
    uv_pin = str(MEL.get_material_expression_input_names(n_det_nm)[0])
    MEL.connect_material_expressions(n_uv_det, "", n_det_nm, uv_pin)

    # Blend micro-weave detail normal cleanly via DetailNormalStrength (0.0 for leather/hemp, 0.65 for coarse wool!)
    n_flat_n = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -600, 740)
    n_flat_n.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 1.0))
    n_det_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -380, 580)
    MEL.connect_material_expressions(n_flat_n, "", n_det_lerp, "A")
    MEL.connect_material_expressions(n_det_nm, "RGB", n_det_lerp, "B")
    MEL.connect_material_expressions(n_det_str, "", n_det_lerp, "Alpha")

    n_nm_add = MEL.create_material_expression(mat, u.MaterialExpressionAdd, -180, 420)
    MEL.connect_material_expressions(n_nm, "RGB", n_nm_add, "A")
    # Add XY detail perturbation while preserving Z=1 direction via Normalize!
    n_xy_mask = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -380, 720)
    n_xy_mask.set_editor_property("constant", u.LinearColor(1.0, 1.0, 0.0, 1.0))
    n_det_xy = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -240, 580)
    MEL.connect_material_expressions(n_det_lerp, "", n_det_xy, "A")
    MEL.connect_material_expressions(n_xy_mask, "", n_det_xy, "B")
    MEL.connect_material_expressions(n_det_xy, "", n_nm_add, "B")
    n_nm_final = MEL.create_material_expression(mat, u.MaterialExpressionNormalize, -20, 420)
    MEL.connect_material_expressions(n_nm_add, "", n_nm_final, "")

    n_tint = make_vec("BaseColorTint", (1.0, 1.0, 1.0, 1.0), -980, -540)
    n_fray_col = make_vec("FrayColor", (0.16, 0.155, 0.135, 1.0), -720, -680)
    n_ao_str = make_scalar("VColAOStrength", 0.72, -980, -760)
    n_fray_str = make_scalar("VColFrayStrength", 0.34, -980, -860)

    n_vcol = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, -980)

    # Fold crevice AO multiplier = Lerp(1.0, VertexColor.G, VColAOStrength)
    n_one = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -780, -780)
    n_one.set_editor_property("r", 1.0)
    n_vcol_ao = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -560, -760)
    MEL.connect_material_expressions(n_one, "", n_vcol_ao, "A")
    MEL.connect_material_expressions(n_vcol, "G", n_vcol_ao, "B")
    MEL.connect_material_expressions(n_ao_str, "", n_vcol_ao, "Alpha")

    # BaseColor * Tint * VColAO
    n_bc_t = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -580, -380)
    MEL.connect_material_expressions(n_bc, "RGB", n_bc_t, "A")
    MEL.connect_material_expressions(n_tint, "RGB", n_bc_t, "B")

    n_bc_ao = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -340, -400)
    MEL.connect_material_expressions(n_bc_t, "", n_bc_ao, "A")
    MEL.connect_material_expressions(n_vcol_ao, "", n_bc_ao, "B")

    # Subtle ash-linen fray highlight along tattered borders: Lerp(bc_ao, FrayColor, VCol.R * VColFrayStrength)
    n_fray_w = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -560, -900)
    MEL.connect_material_expressions(n_vcol, "R", n_fray_w, "A")
    MEL.connect_material_expressions(n_fray_str, "", n_fray_w, "B")
    n_fray_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -380, -900)
    n_fray_clamp.set_editor_property("min_default", 0.0)
    n_fray_clamp.set_editor_property("max_default", 0.65)
    MEL.connect_material_expressions(n_fray_w, "", n_fray_clamp, "")

    n_bc_final = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -100, -460)
    MEL.connect_material_expressions(n_bc_ao, "", n_bc_final, "A")
    MEL.connect_material_expressions(n_fray_col, "RGB", n_bc_final, "B")
    MEL.connect_material_expressions(n_fray_clamp, "", n_bc_final, "Alpha")

    # Specular, Roughness, AO
    n_spec = make_scalar("Specular", 0.28, -360, -100)
    n_rbias = make_scalar("RoughnessBias", 0.0, -560, 120)
    n_radd = MEL.create_material_expression(mat, u.MaterialExpressionAdd, -360, 80)
    MEL.connect_material_expressions(n_orm, "G", n_radd, "A")
    MEL.connect_material_expressions(n_rbias, "", n_radd, "B")
    n_rclamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -180, 80)
    n_rclamp.set_editor_property("min_default", 0.08)
    n_rclamp.set_editor_property("max_default", 0.98)
    MEL.connect_material_expressions(n_radd, "", n_rclamp, "")

    n_ao_comb = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -200, -200)
    MEL.connect_material_expressions(n_orm, "R", n_ao_comb, "A")
    MEL.connect_material_expressions(n_vcol_ao, "", n_ao_comb, "B")

    substrate = MEL.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 300, 40)
    substrate.set_editor_property("shading_model_override", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for src, out_p, prop, skw in (
        (n_bc_final, "", u.MaterialProperty.MP_BASE_COLOR, "BaseColor"),
        (n_orm, "B", u.MaterialProperty.MP_METALLIC, "Metallic"),
        (n_spec, "", u.MaterialProperty.MP_SPECULAR, "Specular"),
        (n_rclamp, "", u.MaterialProperty.MP_ROUGHNESS, "Roughness"),
        (n_nm_final, "", u.MaterialProperty.MP_NORMAL, "Normal"),
    ):
        MEL.connect_material_property(src, out_p, prop)
        sp = find_substrate_pin(substrate, skw)
        if sp:
            MEL.connect_material_expressions(src, out_p, substrate, sp)

    MEL.connect_material_property(n_ao_comb, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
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


def main():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    # 1. Re-import updated crisp wool normal + aged soot-stained weathered leather/hemp textures!
    t_wool_bc = import_texture("T_LanternHusk_GothicWoolV3_BC.png", "T_LanternHusk_GothicWoolV3_BC", "BaseColor", 2048, force_reimport=True)
    t_wool_n  = import_texture("T_LanternHusk_GothicWoolV3_N.png",  "T_LanternHusk_GothicWoolV3_N",  "Normal",    2048, force_reimport=True)
    t_wool_orm = import_texture("T_LanternHusk_GothicWoolV3_ORM.png", "T_LanternHusk_GothicWoolV3_ORM", "ORM", 2048)
    t_wool_micro = import_texture("T_LanternHusk_WoolMicroWeave_N.png", "T_LanternHusk_WoolMicroWeave_N", "Normal", 512, force_reimport=True)

    t_lth_bc = import_texture("T_LanternHusk_RobeLeatherV3_BC.png", "T_LanternHusk_RobeLeatherV3_BC", "BaseColor", 1024, force_reimport=True)
    t_lth_n  = import_texture("T_LanternHusk_RobeLeatherV3_N.png",  "T_LanternHusk_RobeLeatherV3_N",  "Normal",    1024, force_reimport=True)
    t_lth_orm = import_texture("T_LanternHusk_RobeLeatherV3_ORM.png", "T_LanternHusk_RobeLeatherV3_ORM", "ORM", 1024, force_reimport=True)

    t_skin_v3_bc = import_texture("T_LanternHusk_BodySkinV3_BC.png", "T_LanternHusk_BodySkinV3_BC", "BaseColor", 2048)

    # 2. Upgrade M_LanternHusk_RobePBR with seamless Micro-Weave DetailNormal!
    m_robe_pbr = load_req(f"{DEST}/Materials/M_LanternHusk_RobePBR")
    wire_robe_v3_substrate_master(m_robe_pbr, t_wool_bc, t_wool_n, t_wool_orm)

    mi_skirt = make_mi(
        "MI_LanternHusk_RobeSkirtV3", m_robe_pbr,
        {"BaseColor": t_wool_bc, "Normal": t_wool_n, "DetailNormal": t_wool_micro, "ORM": t_wool_orm},
        {"Specular": 0.14, "RoughnessBias": 0.05, "VColAOStrength": 0.68, "VColFrayStrength": 0.24, "DetailTiling": 9.0, "DetailNormalStrength": 0.58},
        {"BaseColorTint": (1.20, 1.20, 1.24, 1.0), "FrayColor": (0.175, 0.166, 0.144, 1.0)},
    )
    mi_upper = make_mi(
        "MI_LanternHusk_RobeUpperV3", m_robe_pbr,
        {"BaseColor": t_wool_bc, "Normal": t_wool_n, "DetailNormal": t_wool_micro, "ORM": t_wool_orm},
        {"Specular": 0.14, "RoughnessBias": 0.05, "VColAOStrength": 0.72, "VColFrayStrength": 0.22, "DetailTiling": 9.0, "DetailNormalStrength": 0.58},
        {"BaseColorTint": (1.20, 1.20, 1.24, 1.0), "FrayColor": (0.175, 0.166, 0.144, 1.0)},
    )
    mi_leather = make_mi(
        "MI_LanternHusk_RobeLeatherV3", m_robe_pbr,
        {"BaseColor": t_lth_bc, "Normal": t_lth_n, "DetailNormal": t_wool_micro, "ORM": t_lth_orm},
        {"Specular": 0.34, "RoughnessBias": 0.0, "VColAOStrength": 0.0, "VColFrayStrength": 0.0, "DetailTiling": 1.0, "DetailNormalStrength": 0.0},
        {"BaseColorTint": (1.0, 1.0, 1.0, 1.0)},
    )
    # Also update legacy MI_LanternHusk_BlackRobe just in case anything references it
    mi_legacy_robe = u.load_asset(f"{DEST}/Materials/MI_LanternHusk_BlackRobe")
    if mi_legacy_robe:
        MEL.set_material_instance_texture_parameter_value(mi_legacy_robe, "BaseColor", t_wool_bc)
        MEL.set_material_instance_texture_parameter_value(mi_legacy_robe, "Normal", t_wool_n)
        MEL.set_material_instance_texture_parameter_value(mi_legacy_robe, "ORM", t_wool_orm)
        MEL.update_material_instance(mi_legacy_robe)
        LIB.save_loaded_asset(mi_legacy_robe, False)

    # Update MI_LanternHusk_BodySkin to use seamless BodySkinV3_BC (zero legacy black underwear straps!)
    mi_body_skin = load_req(f"{DEST}/Materials/MI_LanternHusk_BodySkin")
    MEL.set_material_instance_texture_parameter_value(mi_body_skin, "BaseColor", t_skin_v3_bc)
    MEL.update_material_instance(mi_body_skin)
    LIB.save_loaded_asset(mi_body_skin, False)

    sk_skel = load_req(f"{DEST}/SK_LanternHusk_Skeleton")
    pa = load_req(f"{DEST}/PA_LanternHusk")

    slot_map = {
        "M_LanternHusk_RobeSkirtV3":         ("RobeSkirtV3",                 mi_skirt),
        "M_LanternHusk_RobeUpperV3":         ("RobeUpperV3",                 mi_upper),
        "M_LanternHusk_RobeLeatherV3":       ("RobeLeatherV3",               mi_leather),
        "M_LanternHusk_RobeSimulationProxy": ("RobeSimulationProxy",         mi_skirt),
        "M_LanternHusk_BodySkin":            ("MI_LanternHusk_BodySkin",     mi_body_skin),
        "M_LanternHusk_SeveredHand":         ("MI_LanternHusk_SeveredHand",  load_req(f"{DEST}/Materials/MI_LanternHusk_SeveredHand")),
        "M_LanternHusk_ForgedIron":          ("MI_LanternHusk_ForgedIron",   load_req(f"{DEST}/Materials/MI_LanternHusk_ForgedIron")),
        "M_LanternHusk_NeckFlesh":           ("MI_LanternHusk_NeckFlesh",    load_req(f"{DEST}/Materials/MI_LanternHusk_NeckFlesh")),
        "M_LanternHusk_BlackSuture":         ("MI_LanternHusk_BlackSuture",  load_req(f"{DEST}/Materials/MI_LanternHusk_BlackSuture")),
        "M_LanternHusk_ArcaneCore":          ("MI_LanternHusk_ArcaneCore",   load_req(f"{DEST}/Materials/MI_LanternHusk_ArcaneCore")),
        "M_LanternHusk_CrackedGlass":        ("MI_LanternHusk_CrackedGlass", load_req(f"{DEST}/Materials/MI_LanternHusk_CrackedGlass")),
        "M_LanternHusk_Axe":                 ("MI_LanternHusk_Axe",          load_req(f"{DEST}/Materials/MI_LanternHusk_Axe")),
        "M_LanternHusk_PruningHook":         ("MI_LanternHusk_PruningHook",  load_req(f"{DEST}/Materials/MI_LanternHusk_PruningHook")),
        # Retained 0-triangle legacy slots from in-place FBX reimport over V2.6 (harmless unused slots):
        "M_LanternHusk_UpperRobe":           ("Legacy_UpperRobe",            mi_upper),
        "M_LanternHusk_LowerRobe":           ("Legacy_LowerRobe",            mi_skirt),
        "M_LanternHusk_RobeLining":          ("Legacy_RobeLining",           mi_upper),
        "M_LanternHusk_ForearmSkin":         ("Legacy_ForearmSkin",          mi_body_skin),
        "M_LanternHusk_LowerSimulationProxy":("Legacy_LowerSimProxy",        mi_skirt),
        "M_LanternHusk_UpperSimulationProxy":("Legacy_UpperSimProxy",        mi_upper),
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

    # 3. STAGE 1: Import ClothBuildSource.fbx (with RobeSimulationProxy) -> Extract Plan A LanternHusk_SkirtDrapeV3!
    mesh = import_file(CLOTH_SRC_FBX, "SK_LanternHusk", DEST, make_sk_opts(sk_skel))
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    bind_slots(mesh)
    mesh.set_editor_property("physics_asset", pa)
    mesh.set_editor_property("enable_per_poly_collision", False)
    assert u.LanternHuskMonster.prepare_lantern_husk_physics(mesh), "PrepareLanternHuskPhysics failed!"
    assert u.LanternHuskMonster.build_lantern_husk_drape(mesh), "Stage 1 V3 cloth extraction failed!"
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    LIB.save_loaded_asset(mesh, False)
    u.log("STAGE1_V3_CLOTH_EXTRACTED=PASS")

    # 4. STAGE 2: Re-import clean proxy-free SK_LanternHusk.fbx & bind LanternHusk_SkirtDrapeV3 cleanly!
    mesh = import_file(LIVE_RENDER_FBX, "SK_LanternHusk", DEST, make_sk_opts(sk_skel))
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

    assert u.LanternHuskMonster.build_lantern_husk_drape(mesh), "Stage 2 V3 drape bind failed!"
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    cfg_lods_fn = getattr(u.LanternHuskMonster, "configure_lantern_husk_distance_lods", None) or getattr(
        u.LanternHuskMonster, "configure_lantern_husk_distance_lo_ds"
    )
    assert cfg_lods_fn(mesh), "ConfigureLanternHuskDistanceLODs failed!"
    assert SK_SUB.regenerate_lod(mesh, 3, False, False), "regenerate_lod(3) failed!"
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    bound_slots = bind_slots(mesh)

    mapping_post = str(u.LanternHuskMonster.inspect_lantern_husk_drape_mapping(mesh))
    u.log("DRAPE_MAPPING_V3_POST_LOD:\n" + mapping_post)
    lines = [ln.strip() for ln in mapping_post.splitlines() if ln.strip()]
    assert len(lines) == 1, f"Expected exactly 1 bound Plan A skirt cloth section, got {lines}"
    ln = lines[0]
    assert "detached_dynamic_fallback=0 " in ln, f"Spike risk (detached fallback): {ln}"
    assert "over_2=0 " in ln, f"Spike risk (over_2): {ln}"
    assert "invalid=0 " in ln, f"Invalid index: {ln}"
    for tok in ln.split():
        if tok.startswith("max_abs_bary="):
            assert float(tok.split("=")[1]) <= 1.251, f"Bary > 1.25: {ln}"
        if tok.startswith("max_offset_cm="):
            assert float(tok.split("=")[1]) <= 3.5, f"Offset > 3.5 cm: {ln}"

    LIB.save_loaded_asset(pa, False)
    LIB.save_loaded_asset(mesh, False)

    # 5. STAGE 3: Import dedicated leg-following SK_LanternHusk_CorpseFollow + 3 Non-Nanite LODs
    corpse = import_file(CORPSE_FBX, "SK_LanternHusk_CorpseFollow", CORPSE_DEST, make_sk_opts(sk_skel))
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
    LIB.save_loaded_asset(corpse, False)
    LIB.save_loaded_asset(sk_skel, False)

    lod_count = int(SK_SUB.get_lod_count(mesh))
    receipt = {
        "version": "V3.7b_PlanA_SkillZeroClip_Backstop9_InnerTuck_TatteredLoincloth",
        "mesh": mesh.get_path_name(),
        "corpse_mesh": corpse.get_path_name(),
        "physics_asset": pa.get_path_name(),
        "cloth_assets": [c.get_name() for c in mesh.get_editor_property("mesh_clothing_assets")],
        "drape_mapping_post_lod": lines,
        "lod_count": lod_count,
        "lod_verts": [int(SK_SUB.get_num_verts(mesh, i)) for i in range(lod_count)],
        "corpse_lod_verts": [int(SK_SUB.get_num_verts(corpse, i)) for i in range(int(SK_SUB.get_lod_count(corpse)))],
        "bound_slots": bound_slots,
        "corpse_slots_count": len(corpse_slots),
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("STEP3_V3_IMPORT=PASS " + json.dumps(receipt, ensure_ascii=False))
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
