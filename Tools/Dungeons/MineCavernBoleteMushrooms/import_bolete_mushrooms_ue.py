"""Headless UE 5.8 import for Quixel Megascans Bolete Mushrooms (8 variants, 2K PBR, SM6 master & MIs)."""

import os
import unreal

SRC_ROOT = "F:/FPSGAMEData/ArtProduction/SourceAssets/MineCavernBoleteMushrooms"
FBX_DIR = f"{SRC_ROOT}/Exports/Meshes"
PDVCB_TEX_DIR = f"{SRC_ROOT}/Fab/bolete_pdvcb/extracted/Textures"
QDZRT_TEX_DIR = f"{SRC_ROOT}/Fab/bolete_qdzrt/extracted/Textures"

PKG_ROOT = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms"
PKG_TEX = f"{PKG_ROOT}/Textures"
PKG_MAT = f"{PKG_ROOT}/Materials"
PKG_MESH = f"{PKG_ROOT}/Meshes"


def import_texture(src_file: str, dest_path: str, asset_name: str, mode: str) -> unreal.Texture2D:
    if not os.path.exists(src_file):
        raise RuntimeError(f"Missing texture source: {src_file}")

    task = unreal.AssetImportTask()
    task.filename = src_file
    task.destination_path = dest_path
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.load_asset(f"{dest_path}/{asset_name}")
    if not tex:
        raise RuntimeError(f"Failed to import texture: {dest_path}/{asset_name}")

    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN2)
    if mode == "BC":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    elif mode == "N":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", False)
    elif mode == "ORM":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    unreal.EditorAssetLibrary.save_loaded_asset(tex)
    unreal.log(f"[BoleteUE] Texture saved: {tex.get_path_name()} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()} {mode})")
    return tex


def build_master_material(default_bc, default_n, default_orm) -> unreal.Material:
    mat_path = f"{PKG_MAT}/M_BoleteMushroom_Master"
    if unreal.EditorAssetLibrary.does_asset_exist(mat_path):
        unreal.EditorAssetLibrary.delete_asset(mat_path)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset("M_BoleteMushroom_Master", PKG_MAT, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)

    mel = unreal.MaterialEditingLibrary

    # Texture Sample Parameters
    t_bc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -720, -260)
    t_bc.set_editor_property("parameter_name", "BaseColorTex")
    t_bc.set_editor_property("texture", default_bc)
    t_bc.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)

    t_orm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -720, 40)
    t_orm.set_editor_property("parameter_name", "ORMTex")
    t_orm.set_editor_property("texture", default_orm)
    t_orm.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)

    t_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -720, 340)
    t_n.set_editor_property("parameter_name", "NormalTex")
    t_n.set_editor_property("texture", default_n)
    t_n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # BaseColor * Tint (warm rich organic contrast for damp caves)
    p_tint = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -720, -480)
    p_tint.set_editor_property("parameter_name", "BaseColorTint")
    p_tint.set_editor_property("default_value", unreal.LinearColor(1.06, 1.03, 0.98, 1.0))

    mul_bc = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, -300)
    mel.connect_material_expressions(t_bc, "RGB", mul_bc, "A")
    mel.connect_material_expressions(p_tint, "", mul_bc, "B")

    # Subtle AO cavity tinting on albedo so gills/pores read crisply in cave light
    c_one = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -520, -110)
    c_one.set_editor_property("r", 1.0)
    p_ao_albedo = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -520, -40)
    p_ao_albedo.set_editor_property("parameter_name", "AlbedoAOWeight")
    p_ao_albedo.set_editor_property("default_value", 0.25)

    lerp_ao = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -320, -120)
    mel.connect_material_expressions(c_one, "", lerp_ao, "A")
    mel.connect_material_expressions(t_orm, "R", lerp_ao, "B")
    mel.connect_material_expressions(p_ao_albedo, "", lerp_ao, "Alpha")

    mul_bc_ao = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, -240)
    mel.connect_material_expressions(mul_bc, "", mul_bc_ao, "A")
    mel.connect_material_expressions(lerp_ao, "", mul_bc_ao, "B")
    mel.connect_material_property(mul_bc_ao, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Metallic = 0.0
    c_met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, -40)
    c_met.set_editor_property("r", 0.0)
    mel.connect_material_property(c_met, "", unreal.MaterialProperty.MP_METALLIC)

    # Specular = 0.44
    p_spec = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -180, 40)
    p_spec.set_editor_property("parameter_name", "SpecularLevel")
    p_spec.set_editor_property("default_value", 0.44)
    mel.connect_material_property(p_spec, "", unreal.MaterialProperty.MP_SPECULAR)

    # Roughness = Clamp(ORM.G * RoughnessScale, 0.24, 0.94)
    p_rscale = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -460, 140)
    p_rscale.set_editor_property("parameter_name", "RoughnessScale")
    p_rscale.set_editor_property("default_value", 0.78)

    mul_r = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, 120)
    mel.connect_material_expressions(t_orm, "G", mul_r, "A")
    mel.connect_material_expressions(p_rscale, "", mul_r, "B")

    clamp_r = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, -120, 120)
    clamp_r.set_editor_property("min_default", 0.24)
    clamp_r.set_editor_property("max_default", 0.94)
    mel.connect_material_expressions(mul_r, "", clamp_r, "")
    mel.connect_material_property(clamp_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Normal direct from 2K Quixel Normal Map
    mel.connect_material_property(t_n, "RGB", unreal.MaterialProperty.MP_NORMAL)

    # Ambient Occlusion = Lerp(1.0, ORM.R, 0.65)
    c_ao_w = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 260)
    c_ao_w.set_editor_property("r", 0.65)
    lerp_mat_ao = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -160, 230)
    mel.connect_material_expressions(c_one, "", lerp_mat_ao, "A")
    mel.connect_material_expressions(t_orm, "R", lerp_mat_ao, "B")
    mel.connect_material_expressions(c_ao_w, "", lerp_mat_ao, "Alpha")
    mel.connect_material_property(lerp_mat_ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log(f"[BoleteUE] Master material compiled & saved: {mat.get_path_name()}")
    return mat


def build_material_instance(name: str, parent_mat, bc_tex, n_tex, orm_tex, rough_scale: float) -> unreal.MaterialInstanceConstant:
    mi_path = f"{PKG_MAT}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(mi_path):
        unreal.EditorAssetLibrary.delete_asset(mi_path)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mi = asset_tools.create_asset(name, PKG_MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel = unreal.MaterialEditingLibrary
    mel.set_material_instance_parent(mi, parent_mat)
    mel.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc_tex)
    mel.set_material_instance_texture_parameter_value(mi, "NormalTex", n_tex)
    mel.set_material_instance_texture_parameter_value(mi, "ORMTex", orm_tex)
    mel.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", rough_scale)
    mel.set_material_instance_scalar_parameter_value(mi, "SpecularLevel", 0.44)
    mel.update_material_instance(mi)
    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    unreal.log(f"[BoleteUE] MaterialInstance saved: {mi.get_path_name()}")
    return mi


def import_bolete_mesh(asset_name: str, fbx_path: str, mi: unreal.MaterialInstanceConstant) -> unreal.StaticMesh:
    if not os.path.exists(fbx_path):
        raise RuntimeError(f"Missing FBX: {fbx_path}")

    sm_path = f"{PKG_MESH}/{asset_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(sm_path):
        unreal.EditorAssetLibrary.delete_asset(sm_path)

    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = True
    sm_data.one_convex_hull_per_ucx = True
    sm_data.generate_lightmap_u_vs = True
    sm_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    sm_data.build_nanite = False

    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = PKG_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    sm = unreal.load_asset(sm_path)
    if not sm or not isinstance(sm, unreal.StaticMesh):
        raise RuntimeError(f"Failed to import StaticMesh: {sm_path}")

    # Enforce Non-Nanite (346-990 tris each -> lightweight LODs + clean green focus outline overlay)
    nanite = sm.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.enabled = False
        sm.set_editor_property("nanite_settings", nanite)

    # Bind clean SM6 MaterialInstance on Slot 0 & assign SmallProp LOD group (auto-generates LOD0..LOD2 in commandlet!)
    sm.set_material(0, mi)
    try:
        sm.set_editor_property("lod_group", "SmallProp")
    except Exception as exc:
        unreal.log_warning(f"[BoleteUE] lod_group skipped: {exc}")

    # Ensure complex-as-simple is NOT forced so cheap simple hull handles visibility aim cleanly
    body_setup = sm.get_editor_property("body_setup")
    simple_count = 0
    if body_setup is not None:
        agg = body_setup.get_editor_property("agg_geom")
        if agg is not None:
            simple_count = (
                len(agg.get_editor_property("box_elems"))
                + len(agg.get_editor_property("convex_elems"))
                + len(agg.get_editor_property("sphere_elems"))
                + len(agg.get_editor_property("sphyl_elems"))
            )

    unreal.EditorAssetLibrary.save_loaded_asset(sm)

    bb = sm.get_bounding_box()
    size = bb.max - bb.min
    num_lods = sm.get_num_lods()
    unreal.log(
        f"[BoleteUE] Mesh saved: {sm.get_path_name()} | LODs={num_lods} simpleColl={simple_count} "
        f"size_cm=({size.x:.2f},{size.y:.2f},{size.z:.2f}) minZ={bb.min.z:.2f} maxZ={bb.max.z:.2f}"
    )
    return sm


def main() -> None:
    # 1. Import 6 2K PBR Textures
    pdvcb_bc = import_texture(f"{PDVCB_TEX_DIR}/T_pdvcB_2K_B.png", PKG_TEX, "T_Bolete_PdvcB_BC", "BC")
    pdvcb_n = import_texture(f"{PDVCB_TEX_DIR}/T_pdvcB_2K_N.png", PKG_TEX, "T_Bolete_PdvcB_N", "N")
    pdvcb_orm = import_texture(f"{PDVCB_TEX_DIR}/T_pdvcB_2K_ORM.png", PKG_TEX, "T_Bolete_PdvcB_ORM", "ORM")

    qdzrt_bc = import_texture(f"{QDZRT_TEX_DIR}/T_qdzrT_2K_B.png", PKG_TEX, "T_Bolete_QdzrT_BC", "BC")
    qdzrt_n = import_texture(f"{QDZRT_TEX_DIR}/T_qdzrT_2K_N.png", PKG_TEX, "T_Bolete_QdzrT_N", "N")
    qdzrt_orm = import_texture(f"{QDZRT_TEX_DIR}/T_qdzrT_2K_ORM.png", PKG_TEX, "T_Bolete_QdzrT_ORM", "ORM")

    # 2. Build SM6 Master Material + 2 Damp-Cavern Material Instances
    master = build_master_material(pdvcb_bc, pdvcb_n, pdvcb_orm)
    mi_pdvcb = build_material_instance("MI_BoleteMushroom_PdvcB", master, pdvcb_bc, pdvcb_n, pdvcb_orm, 0.78)
    mi_qdzrt = build_material_instance("MI_BoleteMushroom_QdzrT", master, qdzrt_bc, qdzrt_n, qdzrt_orm, 0.76)

    # 3. Import all 8 secondary-developed StaticMeshes
    specs = [
        ("SM_BoleteMushroom_V01", mi_pdvcb),
        ("SM_BoleteMushroom_V02", mi_pdvcb),
        ("SM_BoleteMushroom_V03", mi_pdvcb),
        ("SM_BoleteMushroom_V04", mi_pdvcb),
        ("SM_BoleteMushroom_V05", mi_pdvcb),
        ("SM_BoleteMushroom_V06", mi_qdzrt),
        ("SM_BoleteMushroom_V07", mi_qdzrt),
        ("SM_BoleteMushroom_V08", mi_qdzrt),
    ]
    for name, mi in specs:
        import_bolete_mesh(name, f"{FBX_DIR}/{name}.fbx", mi)

    unreal.log("[BoleteUE] ALL_BOLETE_ASSETS_IMPORTED_OK (6 textures + 1 master + 2 MIs + 8 StaticMeshes)")


if __name__ == "__main__":
    main()
