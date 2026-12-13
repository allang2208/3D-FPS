"""Headless UE 5.8 import for Quixel Megascans White Button Mushroom (双孢菇: 6 variants, 3x 2K PBR, SM6 MI)."""

import json
import os
from pathlib import Path
import unreal

SRC_ROOT = "F:/FPSGAMEData/ArtProduction/SourceAssets/MineCavernWhiteButtonMushrooms"
FBX_DIR = f"{SRC_ROOT}/Exports/Meshes"
PDWW2_TEX_DIR = f"{SRC_ROOT}/Fab/white_button_pdww2/extracted/Textures"
RECEIPT_PATH = Path(SRC_ROOT) / "Exports/ue_import_receipt.json"

MASTER_MAT_PATH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Materials/M_BoleteMushroom_Master"
PKG_ROOT = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/WhiteButtonMushrooms"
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
    unreal.log(f"[WhiteButtonUE] Texture saved: {tex.get_path_name()} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()} {mode})")
    return tex


def build_material_instance(name: str, parent_mat, bc_tex, n_tex, orm_tex) -> unreal.MaterialInstanceConstant:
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
    # Calibrated creamy-ivory tint so white caps read naturally in torchlit damp caves without chalky highlight clipping
    mel.set_material_instance_vector_parameter_value(mi, "BaseColorTint", unreal.LinearColor(0.92, 0.91, 0.89, 1.0))
    mel.set_material_instance_scalar_parameter_value(mi, "AlbedoAOWeight", 0.28)
    mel.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", 0.80)
    mel.set_material_instance_scalar_parameter_value(mi, "SpecularLevel", 0.42)
    mel.update_material_instance(mi)
    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    unreal.log(f"[WhiteButtonUE] MaterialInstance saved: {mi.get_path_name()}")
    return mi


def import_mushroom_mesh(asset_name: str, fbx_path: str, mi: unreal.MaterialInstanceConstant) -> dict:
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

    # Enforce Non-Nanite (444-1172 tris -> lightweight SmallProp LODs + crisp green focus outline)
    nanite = sm.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.enabled = False
        sm.set_editor_property("nanite_settings", nanite)

    sm.set_material(0, mi)
    try:
        sm.set_editor_property("lod_group", "SmallProp")
    except Exception as exc:
        unreal.log_warning(f"[WhiteButtonUE] lod_group skipped: {exc}")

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
    num_lods = int(sm.get_num_lods())
    info = {
        "name": asset_name,
        "path": sm.get_path_name(),
        "lods": num_lods,
        "simple_coll": simple_count,
        "size_cm": [round(float(size.x), 2), round(float(size.y), 2), round(float(size.z), 2)],
        "min_z_cm": round(float(bb.min.z), 2),
        "max_z_cm": round(float(bb.max.z), 2),
    }
    unreal.log(
        f"[WhiteButtonUE] Mesh saved: {info['path']} | LODs={num_lods} simpleColl={simple_count} "
        f"size_cm={info['size_cm']} minZ={info['min_z_cm']} maxZ={info['max_z_cm']}"
    )
    return info


def main() -> None:
    master = unreal.load_asset(MASTER_MAT_PATH)
    if not master:
        raise RuntimeError(f"Shared SM6 master material missing: {MASTER_MAT_PATH}")

    bc = import_texture(f"{PDWW2_TEX_DIR}/T_pdww2_2K_B.png", PKG_TEX, "T_WhiteButton_Pdww2_BC", "BC")
    n = import_texture(f"{PDWW2_TEX_DIR}/T_pdww2_2K_N.png", PKG_TEX, "T_WhiteButton_Pdww2_N", "N")
    orm = import_texture(f"{PDWW2_TEX_DIR}/T_pdww2_2K_ORM.png", PKG_TEX, "T_WhiteButton_Pdww2_ORM", "ORM")

    mi = build_material_instance("MI_WhiteButtonMushroom_Pdww2", master, bc, n, orm)

    meshes = []
    for i in range(1, 7):
        name = f"SM_WhiteButtonMushroom_V0{i}"
        meshes.append(import_mushroom_mesh(name, f"{FBX_DIR}/{name}.fbx", mi))

    receipt = {
        "ok": True,
        "master_material": master.get_path_name(),
        "material_instance": mi.get_path_name(),
        "textures": [bc.get_path_name(), n.get_path_name(), orm.get_path_name()],
        "meshes": meshes,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    unreal.log("[WhiteButtonUE] ALL_WHITE_BUTTON_ASSETS_IMPORTED_OK (3x 2K textures + 1 MI + 6 StaticMeshes)")


if __name__ == "__main__":
    main()
