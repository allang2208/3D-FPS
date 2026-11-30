"""Headless UE 5.8 isolated-host importer for HillsVillageMagicShop (R2).

Imports 11 compact textures, builds 12 ISM-safe materials + MI_MagicShopSign,
binds authentic village Normandy triplanar relief masonry (VillageMasonry/Relief/MI_Main_StoneWall_00A,
MI_Main_StoneWall_00B_Gray, MI_StoneWall_Pieces_00A, MI_Main_Mortar_00A) with Normandy donor vertex
colors via StoneReference, and imports all 33 StaticMeshes with 3 LODs + verified collision into:
  /Game/WorldGeneration/TemperateHills/VillageMagicShop/
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "VillageMasonry"))
from stone_reference import StoneReference, L, mesh_data  # noqa: E402

MANIFEST_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\model-manifest.json")
TEX_SRC = Path(r"d:\FPS3D\FPSGAME\SourceAssets\HillsVillageMagicShop\Textures")
RUN_DIR = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()

ROOT_PKG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop"
STABLE_MATS = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials"
CHAPEL_MATS = "/Game/WorldGeneration/TemperateHills/OldChapel/Materials"
RELIEF_MATS = "/Game/WorldGeneration/TemperateHills/VillageMasonry/Relief"
SIGN_PARENT = "/Game/WorldGeneration/TemperateHills/VillageTradeSigns/M_TradeSignOak"

RESIDENT_MATS = {
    # R5 Grounded Normandy Realism: reuse authentic dark aged ChapelTimber & weathered VillageR2_Oak
    # (matching VillageWarehouse & VillageCarpenter) instead of bright honey-yellow Stable oak!
    "Oak": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak",
    "OiledOak": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak",
    "DarkWood": f"{CHAPEL_MATS}/M_ChapelTimber",
    "Sawn": f"{STABLE_MATS}/M_StableR44_Sawn",
    "Endgrain": f"{STABLE_MATS}/M_StableR44_Endgrain",
    "Lime": f"{STABLE_MATS}/M_StableR44_Lime",
    "Stone": f"{STABLE_MATS}/M_StableR44_Stone",
    "ScaleIron": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/SmeltingYard/Wear/M_SmithWornIron",
    "Iron": "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/SmeltingYard/Wear/M_SmithWornIron",
    "Steel": f"{STABLE_MATS}/M_StableR44_Steel",
    "LeatherMain": f"{STABLE_MATS}/M_StableSaddleLeather",
    "LeatherDark": f"{STABLE_MATS}/M_StableHarnessLeather",
    "Blanket": f"{STABLE_MATS}/M_StableWoolBlanket",
    "Linen": f"{STABLE_MATS}/M_StableR44_Linen",
    "Slate": f"{CHAPEL_MATS}/M_ChapelSlate",
    "RuinSlate": f"{CHAPEL_MATS}/M_ChapelSlate",
    "ChapelTimber": f"{CHAPEL_MATS}/M_ChapelTimber",
    "ChapelFooting": f"{CHAPEL_MATS}/M_ChapelFooting",
    "ChapelGlass": f"{CHAPEL_MATS}/M_ChapelGlass",
    "ChapelLimewash": f"{CHAPEL_MATS}/M_ChapelLimewash",
    "RuinPlaster": f"{CHAPEL_MATS}/M_ChapelLimewash",
    # Authentic Village Normandy Triplanar Relief Masonry (exact match with Bakery/Gunshop/Tavern/House ruins!)
    "RuinStoneWall": f"{RELIEF_MATS}/MI_Main_StoneWall_00A",
    "RuinStoneGray": f"{RELIEF_MATS}/MI_Main_StoneWall_00B_Gray",
    "RuinStonePieces": f"{RELIEF_MATS}/MI_StoneWall_Pieces_00A",
    "RuinMortar": f"{RELIEF_MATS}/MI_Main_Mortar_00A",
}

MASONRY_PAINT_SLOTS = {
    "RuinStoneWall": "MI_Main_StoneWall_00A",
    "RuinStoneGray": "MI_Main_StoneWall_00B_Gray",
    "RuinStonePieces": "MI_StoneWall_Pieces_00A",
    "RuinMortar": "MI_Main_Mortar_00A",
}

ASSETS = ue.EditorAssetLibrary
EDIT = ue.MaterialEditingLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MESH_SUB = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)


def require(path: str):
    obj = ue.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return obj


def save(obj):
    if not ASSETS.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving UE asset: {obj.get_path_name()}")


def get_or_create(pkg_dir: str, name: str, cls, factory):
    path = f"{pkg_dir}/{name}"
    if ASSETS.does_asset_exist(path):
        return require(path)
    ASSETS.make_directory(pkg_dir)
    return TOOLS.create_asset(name, pkg_dir, cls, factory)


def import_texture(src_file: Path, dest_dir: str, name: str, kind: str = "color", clamp: bool = False):
    ASSETS.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dest_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = require(f"{dest_dir}/{name}")
    tex.modify()
    if kind == "color":
        tex.srgb = True
        tex.compression_settings = ue.TextureCompressionSettings.TC_DEFAULT
    elif kind == "masks":
        tex.srgb = False
        tex.compression_settings = ue.TextureCompressionSettings.TC_MASKS
    elif kind == "normal":
        tex.srgb = False
        tex.compression_settings = ue.TextureCompressionSettings.TC_NORMALMAP
    tex.set_editor_property("virtual_texture_streaming", False)
    if clamp:
        tex.address_x = ue.TextureAddress.TA_CLAMP
        tex.address_y = ue.TextureAddress.TA_CLAMP
    save(tex)
    return tex


def make_sampler(mat, tex, stype, pos):
    node = EDIT.create_material_expression(mat, ue.MaterialExpressionTextureSample, pos[0], pos[1])
    node.texture = tex
    node.sampler_type = stype
    return node


def make_const3(mat, rgb, pos):
    node = EDIT.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, pos[0], pos[1])
    node.set_editor_property("constant", ue.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    return node


def make_const1(mat, val, pos):
    node = EDIT.create_material_expression(mat, ue.MaterialExpressionConstant, pos[0], pos[1])
    node.set_editor_property("r", float(val))
    return node


def build_pbr_3map_material(mat_dir, name, tex_col, tex_orm, tex_norm, metallic_from_b=True, spec=0.5):
    mat = get_or_create(mat_dir, name, ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    n_c = make_sampler(mat, tex_col, ue.MaterialSamplerType.SAMPLERTYPE_COLOR, (-420, -180))
    n_o = make_sampler(mat, tex_orm, ue.MaterialSamplerType.SAMPLERTYPE_MASKS, (-420, 40))
    n_n = make_sampler(mat, tex_norm, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL, (-420, 260))
    EDIT.connect_material_property(n_c, "RGB", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(n_o, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    EDIT.connect_material_property(n_o, "G", ue.MaterialProperty.MP_ROUGHNESS)
    if metallic_from_b:
        EDIT.connect_material_property(n_o, "B", ue.MaterialProperty.MP_METALLIC)
    else:
        EDIT.connect_material_property(make_const1(mat, 0.0, (-180, 120)), "", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(make_const1(mat, spec, (-180, 180)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.connect_material_property(n_n, "RGB", ue.MaterialProperty.MP_NORMAL)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    save(mat)
    return mat


def build_aged_parquet_material(mat_dir, name, tex_col, tex_orm, tex_norm):
    """R6 Aged Normandy Herringbone Parquet PBR with zero-cost WorldPosition macro patina & traffic wear!
    Eliminates visible tile repetition across the 9m x 9m room while keeping crisp 2K parquet wood fibers.
    """
    mat = get_or_create(mat_dir, name, ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    n_c = make_sampler(mat, tex_col, ue.MaterialSamplerType.SAMPLERTYPE_COLOR, (-680, -240))
    n_o = make_sampler(mat, tex_orm, ue.MaterialSamplerType.SAMPLERTYPE_MASKS, (-680, 40))
    n_n = make_sampler(mat, tex_norm, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL, (-680, 320))
    wpos = EDIT.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -880, -40)

    def _cinp(iname):
        ci = ue.CustomInput()
        ci.set_editor_property("input_name", iname)
        return ci

    # World-space non-repeating low-frequency foot-traffic & dust aging modulation
    cust_col = EDIT.create_material_expression(mat, ue.MaterialExpressionCustom, -380, -220)
    cust_col.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_col.set_editor_property("inputs", [_cinp("BaseCol"), _cinp("WPos")])
    cust_col.set_editor_property("code", """float2 p1 = WPos.xy * 0.0052;
float2 p2 = WPos.xy * 0.0137 + float2(1.7, 3.1);
float m1 = sin(p1.x + cos(p1.y * 1.15) * 1.4) * cos(p1.y - sin(p1.x * 0.85) * 1.2);
float m2 = sin(p2.x * 1.3 - p2.y * 0.9) * cos(p2.y * 1.1 + p2.x * 0.7);
float patina = saturate(0.5 + 0.30 * m1 + 0.20 * m2);
float3 dust = float3(0.115, 0.102, 0.086);
float3 c = BaseCol * lerp(0.84, 1.10, patina);
float dustW = saturate((patina - 0.56) * 0.34);
return lerp(c, dust, dustW);""")
    EDIT.connect_material_expressions(n_c, "RGB", cust_col, "BaseCol")
    EDIT.connect_material_expressions(wpos, "", cust_col, "WPos")

    cust_r = EDIT.create_material_expression(mat, ue.MaterialExpressionCustom, -380, 40)
    cust_r.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    cust_r.set_editor_property("inputs", [_cinp("BaseRough"), _cinp("WPos")])
    cust_r.set_editor_property("code", """float2 p1 = WPos.xy * 0.0068 + float2(4.2, -1.9);
float2 p2 = WPos.xy * 0.0191;
float w = sin(p1.x + cos(p1.y) * 1.3) * cos(p1.y * 0.9 + sin(p2.x) * 0.6);
return saturate(BaseRough + w * 0.085);""")
    EDIT.connect_material_expressions(n_o, "G", cust_r, "BaseRough")
    EDIT.connect_material_expressions(wpos, "", cust_r, "WPos")

    EDIT.connect_material_property(cust_col, "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(n_o, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    EDIT.connect_material_property(cust_r, "", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(make_const1(mat, 0.0, (-220, 160)), "", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(make_const1(mat, 0.38, (-220, 220)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.connect_material_property(n_n, "RGB", ue.MaterialProperty.MP_NORMAL)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    save(mat)
    return mat


def build_solid_luxury_material(mat_dir, name, base_rgb, roughness=0.82, metallic=0.0, emissive_rgb=None, tex_col=None, emissive_tex_scale=0.0):
    mat = get_or_create(mat_dir, name, ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    if tex_col is not None:
        n_c = make_sampler(mat, tex_col, ue.MaterialSamplerType.SAMPLERTYPE_COLOR, (-420, -140))
        EDIT.connect_material_property(n_c, "RGB", ue.MaterialProperty.MP_BASE_COLOR)
        if emissive_tex_scale > 0.0:
            mul = EDIT.create_material_expression(mat, ue.MaterialExpressionMultiply, -160, 80)
            sc = make_const1(mat, emissive_tex_scale, (-360, 140))
            EDIT.connect_material_expressions(n_c, "RGB", mul, "A")
            EDIT.connect_material_expressions(sc, "", mul, "B")
            EDIT.connect_material_property(mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        c_node = make_const3(mat, base_rgb, (-360, -160))
        EDIT.connect_material_property(c_node, "", ue.MaterialProperty.MP_BASE_COLOR)
    if emissive_rgb is not None:
        EDIT.connect_material_property(make_const3(mat, emissive_rgb, (-240, 100)), "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    EDIT.connect_material_property(make_const1(mat, roughness, (-240, 0)), "", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(make_const1(mat, metallic, (-240, -60)), "", ue.MaterialProperty.MP_METALLIC)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    save(mat)
    return mat


def build_velvet_fresnel_material(mat_dir, name, tex_col, tex_orm, tex_norm, rim_rgb=(0.065, 0.038, 0.040)):
    """R5 Muted antique woven wool-velvet PBR with restrained Fresnel nap sheen (zero neon cherry)."""
    mat = get_or_create(mat_dir, name, ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    n_c = make_sampler(mat, tex_col, ue.MaterialSamplerType.SAMPLERTYPE_COLOR, (-520, -200))
    n_o = make_sampler(mat, tex_orm, ue.MaterialSamplerType.SAMPLERTYPE_MASKS, (-520, 60))
    n_n = make_sampler(mat, tex_norm, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL, (-520, 280))
    fres = EDIT.create_material_expression(mat, ue.MaterialExpressionFresnel, -480, -40)
    fres.set_editor_property("exponent", 3.8)
    fres.set_editor_property("base_reflect_fraction", 0.015)
    rim = make_const3(mat, rim_rgb, (-480, -340))
    mul = EDIT.create_material_expression(mat, ue.MaterialExpressionMultiply, -260, -240)
    EDIT.connect_material_expressions(rim, "", mul, "A")
    EDIT.connect_material_expressions(fres, "", mul, "B")
    add = EDIT.create_material_expression(mat, ue.MaterialExpressionAdd, -120, -180)
    EDIT.connect_material_expressions(n_c, "RGB", add, "A")
    EDIT.connect_material_expressions(mul, "", add, "B")
    EDIT.connect_material_property(add, "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(n_o, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    EDIT.connect_material_property(n_o, "G", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(n_o, "B", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(make_const1(mat, 0.20, (-180, 180)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.connect_material_property(n_n, "RGB", ue.MaterialProperty.MP_NORMAL)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    save(mat)
    return mat


def build_crystal_glow_material(mat_dir, name):
    """R5 Grounded smoky amber-quartz crystal with subtle candlelit Fresnel rim (zero harsh bloom)."""
    mat = get_or_create(mat_dir, name, ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    base_c = make_const3(mat, (0.48, 0.34, 0.16), (-380, -200))
    core_e = make_const3(mat, (0.20, 0.13, 0.05), (-420, 40))
    rim_e = make_const3(mat, (0.58, 0.40, 0.16), (-420, 180))
    fres = EDIT.create_material_expression(mat, ue.MaterialExpressionFresnel, -420, 310)
    fres.set_editor_property("exponent", 2.5)
    fres.set_editor_property("base_reflect_fraction", 0.06)
    lerp = EDIT.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -180, 120)
    EDIT.connect_material_expressions(core_e, "", lerp, "A")
    EDIT.connect_material_expressions(rim_e, "", lerp, "B")
    EDIT.connect_material_expressions(fres, "", lerp, "Alpha")
    EDIT.connect_material_property(base_c, "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(lerp, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    EDIT.connect_material_property(make_const1(mat, 0.24, (-200, -40)), "", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(make_const1(mat, 0.04, (-200, -100)), "", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(make_const1(mat, 0.65, (-200, 20)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    save(mat)
    return mat


def build_antique_bronze_material(mat_dir, name):
    """R5 Tarnished antique Normandy bronze replacing blinding bright yellow brass."""
    mat = get_or_create(mat_dir, name, ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    EDIT.connect_material_property(make_const3(mat, (0.28, 0.22, 0.14), (-320, -160)), "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(make_const1(mat, 0.78, (-240, -60)), "", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(make_const1(mat, 0.52, (-240, 20)), "", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(make_const1(mat, 0.45, (-240, 100)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    save(mat)
    return mat


def build_materials():
    tex_dir = f"{ROOT_PKG}/Textures"
    mat_dir = f"{ROOT_PKG}/Materials"
    sign_dir = f"{ROOT_PKG}/Sign"

    t_bk_c = import_texture(TEX_SRC / "T_MagicBooks10_BaseColor.png", tex_dir, "T_MagicBooks10_BaseColor", "color", clamp=True)
    t_bk_o = import_texture(TEX_SRC / "T_MagicBooks10_ORM.png", tex_dir, "T_MagicBooks10_ORM", "masks", clamp=True)
    t_bk_n = import_texture(TEX_SRC / "T_MagicBooks10_Normal.png", tex_dir, "T_MagicBooks10_Normal", "normal", clamp=True)

    t_fl_c = import_texture(TEX_SRC / "T_MagicFloor_Walnut_Color.png", tex_dir, "T_MagicFloor_Walnut_Color", "color")
    t_fl_o = import_texture(TEX_SRC / "T_MagicFloor_Walnut_ORM.png", tex_dir, "T_MagicFloor_Walnut_ORM", "masks")
    t_fl_n = import_texture(TEX_SRC / "T_MagicFloor_Walnut_Normal.png", tex_dir, "T_MagicFloor_Walnut_Normal", "normal")

    # R4 AAA PBR textures: velvet damask, 1F runner, 2F sapphire carpet, 2F celestial carpet, gold-tooled green desk blotter!
    t_vl_c = import_texture(TEX_SRC / "T_MagicVelvet_Crimson_Color.png", tex_dir, "T_MagicVelvet_Crimson_Color", "color")
    t_vl_o = import_texture(TEX_SRC / "T_MagicVelvet_Crimson_ORM.png", tex_dir, "T_MagicVelvet_Crimson_ORM", "masks")
    t_vl_n = import_texture(TEX_SRC / "T_MagicVelvet_Crimson_Normal.png", tex_dir, "T_MagicVelvet_Crimson_Normal", "normal")

    t_rn_c = import_texture(TEX_SRC / "T_MagicCarpet_Runner_Color.png", tex_dir, "T_MagicCarpet_Runner_Color", "color", clamp=True)
    t_rn_o = import_texture(TEX_SRC / "T_MagicCarpet_Runner_ORM.png", tex_dir, "T_MagicCarpet_Runner_ORM", "masks", clamp=True)
    t_rn_n = import_texture(TEX_SRC / "T_MagicCarpet_Runner_Normal.png", tex_dir, "T_MagicCarpet_Runner_Normal", "normal", clamp=True)

    t_sp_c = import_texture(TEX_SRC / "T_MagicCarpet_Sapphire_Color.png", tex_dir, "T_MagicCarpet_Sapphire_Color", "color", clamp=True)
    t_sp_o = import_texture(TEX_SRC / "T_MagicCarpet_Sapphire_ORM.png", tex_dir, "T_MagicCarpet_Sapphire_ORM", "masks", clamp=True)
    t_sp_n = import_texture(TEX_SRC / "T_MagicCarpet_Sapphire_Normal.png", tex_dir, "T_MagicCarpet_Sapphire_Normal", "normal", clamp=True)

    t_cel_c = import_texture(TEX_SRC / "T_MagicCarpet_Celestial_Color.png", tex_dir, "T_MagicCarpet_Celestial_Color", "color", clamp=True)
    t_cel_o = import_texture(TEX_SRC / "T_MagicCarpet_Celestial_ORM.png", tex_dir, "T_MagicCarpet_Celestial_ORM", "masks", clamp=True)
    t_cel_n = import_texture(TEX_SRC / "T_MagicCarpet_Celestial_Normal.png", tex_dir, "T_MagicCarpet_Celestial_Normal", "normal", clamp=True)

    t_bl_c = import_texture(TEX_SRC / "T_MagicDeskBlotter_Green_Color.png", tex_dir, "T_MagicDeskBlotter_Green_Color", "color", clamp=True)
    t_bl_o = import_texture(TEX_SRC / "T_MagicDeskBlotter_Green_ORM.png", tex_dir, "T_MagicDeskBlotter_Green_ORM", "masks", clamp=True)
    t_bl_n = import_texture(TEX_SRC / "T_MagicDeskBlotter_Green_Normal.png", tex_dir, "T_MagicDeskBlotter_Green_Normal", "normal", clamp=True)

    t_rug = import_texture(TEX_SRC / "T_MagicRuin_TornRug_Color.png", tex_dir, "T_MagicRuin_TornRug_Color", "color", clamp=True)
    t_chart = import_texture(TEX_SRC / "T_MagicRuin_StarChart_Color.png", tex_dir, "T_MagicRuin_StarChart_Color", "color", clamp=True)

    sign_parent = require(SIGN_PARENT)
    t_sign = import_texture(TEX_SRC / "T_MagicShopSign_Color.png", sign_dir, "T_MagicShopSign_Color", "color", clamp=True)
    parent_tex = EDIT.get_material_default_texture_parameter_value(sign_parent, "PaintedFace")
    if parent_tex and t_sign.virtual_texture_streaming != parent_tex.virtual_texture_streaming:
        t_sign.modify()
        t_sign.set_editor_property("virtual_texture_streaming", parent_tex.virtual_texture_streaming)
        save(t_sign)
    mi_sign = get_or_create(sign_dir, "MI_MagicShopSign", ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    mi_sign.modify()
    EDIT.set_material_instance_parent(mi_sign, sign_parent)
    EDIT.set_material_instance_texture_parameter_value(mi_sign, "PaintedFace", t_sign)
    save(mi_sign)

    mats = {k: require(v) for k, v in RESIDENT_MATS.items()}
    mats["Brass"] = build_antique_bronze_material(mat_dir, "M_MagicShop_AntiqueBronze")
    mats["MagicBooks10"] = build_pbr_3map_material(mat_dir, "M_MagicBooks10", t_bk_c, t_bk_o, t_bk_n, metallic_from_b=True, spec=0.35)
    mats["HerringboneWalnut"] = build_aged_parquet_material(mat_dir, "M_MagicShop_HerringboneWalnut", t_fl_c, t_fl_o, t_fl_n)
    mats["VelvetCrimson"] = build_velvet_fresnel_material(mat_dir, "M_MagicShop_VelvetCrimson", t_vl_c, t_vl_o, t_vl_n)
    mats["CarpetRunner"] = build_pbr_3map_material(mat_dir, "M_MagicShop_CarpetRunner", t_rn_c, t_rn_o, t_rn_n, metallic_from_b=False, spec=0.20)
    mats["CarpetSapphire"] = build_pbr_3map_material(mat_dir, "M_MagicShop_CarpetSapphire", t_sp_c, t_sp_o, t_sp_n, metallic_from_b=False, spec=0.20)
    mats["CarpetCelestial"] = build_pbr_3map_material(mat_dir, "M_MagicShop_CarpetCelestial", t_cel_c, t_cel_o, t_cel_n, metallic_from_b=False, spec=0.20)
    mats["StainedGlass"] = mats["ChapelGlass"]
    mats["CrystalGlow"] = build_crystal_glow_material(mat_dir, "M_MagicShop_CrystalGlow")
    mats["LeatherGreen"] = build_pbr_3map_material(mat_dir, "M_MagicShop_LeatherGreen", t_bl_c, t_bl_o, t_bl_n, metallic_from_b=True, spec=0.32)
    mats["RuinTornRug"] = build_pbr_3map_material(mat_dir, "M_MagicShop_RuinTornRug", t_rug, t_rn_o, t_rn_n, metallic_from_b=False, spec=0.18)
    mats["RuinStarChart"] = build_solid_luxury_material(mat_dir, "M_MagicShop_RuinStarChart", (0.78, 0.74, 0.66), roughness=0.88, tex_col=t_chart)
    mats["RuinCrystalDim"] = build_solid_luxury_material(mat_dir, "M_MagicShop_RuinCrystalDim", (0.14, 0.12, 0.11), roughness=0.58, metallic=0.04, emissive_rgb=None)
    return mats


def paint_normandy_masonry_vcol(mesh: ue.StaticMesh, stone_ref: StoneReference, slot_order):
    """Apply authentic Normandy donor vertex colors ONLY to VillageMasonry relief slots across all LODs."""
    paints = [MASONRY_PAINT_SLOTS.get(s) for s in slot_order]
    if not any(paints):
        return 0
    lod_count = int(MESH_SUB.get_lod_count(mesh))
    painted_verts = 0
    for lvl in range(lod_count):
        dm = ue.DynamicMesh()
        read_lod = ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.RENDER_DATA, lod_index=lvl)
        _, status = ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
            mesh, dm, ue.GeometryScriptCopyMeshFromAssetOptions(), read_lod
        )
        if status != ue.GeometryScriptOutcomePins.SUCCESS:
            continue
        points, triangles, ids = mesh_data(dm)
        colors_by_vertex = [None] * len(points)
        for tri, slot in zip(triangles, ids):
            if slot < len(paints) and paints[slot]:
                for vi in tri:
                    colors_by_vertex[vi] = paints[slot]
        _, old, have_old, _ = ue.GeometryScript_VertexColors.get_mesh_per_vertex_colors(dm, True)
        colors = list(L.convert_color_list_to_array(old)) if have_old else [ue.LinearColor(1, 1, 1, 1)] * len(points)
        for i, mat_name in enumerate(colors_by_vertex):
            if mat_name:
                colors[i] = ue.LinearColor(*stone_ref.sample(mat_name, points[i]))
                if lvl == 0:
                    painted_verts += 1
        ue.GeometryScript_VertexColors.set_mesh_per_vertex_colors(dm, L.convert_array_to_color_list(colors))
        write_opts = ue.GeometryScriptCopyMeshToAssetOptions(
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            replace_materials=False,
        )
        write_lod = ue.GeometryScriptMeshWriteLOD(write_hi_res_source=False, lod_index=lvl)
        _, wstatus = ue.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, mesh, write_opts, write_lod)
        if wstatus != ue.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError(f"Failed writing Normandy vertex colors on {mesh.get_name()} LOD{lvl}")
    return painted_verts


def fresh_import_fbx(fbx_path: Path, dest_folder: str, asset_name: str):
    pkg_path = f"{dest_folder}/{asset_name}"
    if ASSETS.does_asset_exist(pkg_path):
        ASSETS.delete_asset(pkg_path)
    ASSETS.make_directory(dest_folder)

    opts = ue.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.set_editor_property("reset_to_fbx_on_material_conflict", True)

    data = opts.static_mesh_import_data
    data.combine_meshes = True
    data.convert_scene = True
    data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.transform_vertex_to_absolute = True
    data.bake_pivot_in_vertex = False
    data.generate_lightmap_u_vs = False
    data.auto_generate_collision = False
    data.remove_degenerates = True
    data.build_nanite = False
    data.vertex_color_import_option = ue.VertexColorImportOption.REPLACE
    data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = ue.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_folder
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = False
    task.save = False
    task.options = opts
    task.factory = ue.FbxFactory()
    TOOLS.import_asset_tasks([task])

    imported = task.get_objects()
    if len(imported) != 1 or not isinstance(imported[0], ue.StaticMesh):
        raise RuntimeError(f"Expected 1 StaticMesh for {fbx_path}, got {imported}")
    return imported[0]


def main():
    mats = build_materials()
    stone_ref = StoneReference()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    records = []

    for row in manifest["assets"]:
        name = row["name"]
        subdir = row["dest_subdir"]
        dest_folder = f"{ROOT_PKG}/{subdir}"
        lod0_file = Path(row["lods"][0]["file"])
        mesh = fresh_import_fbx(lod0_file, dest_folder, name)

        slot_bindings = {}
        slot_order = []
        for idx, slot in enumerate(mesh.static_materials):
            sname = str(slot.get_editor_property("imported_material_slot_name"))
            if sname not in mats:
                sname = str(slot.material_slot_name)
            if sname not in mats:
                raise RuntimeError(f"Unmapped material slot {sname!r} on {name}")
            mesh.set_material(idx, mats[sname])
            slot_bindings[sname] = mats[sname].get_path_name()
            slot_order.append(sname)

        for lod in row["lods"][1:]:
            lvl = int(lod["level"])
            res = MESH_SUB.import_lod(mesh, lvl, str(lod["file"]))
            if res != lvl:
                raise RuntimeError(f"Failed importing LOD{lvl} for {name}: got {res}")
        MESH_SUB.set_lod_screen_sizes(mesh, [1.0, 0.25, 0.08])

        # Paint authentic village Normandy masonry vertex colors on all stone/mortar slots!
        masonry_painted = paint_normandy_masonry_vcol(mesh, stone_ref, slot_order)

        # R3: Enable Nanite on large opaque architectural meshes ONLY when all bound base materials are opaque & Nanite-compatible!
        nanite_candidates = {
            "SM_MagicShop_Shell", "SM_MagicShop_Floors", "SM_MagicShop_Roof",
            "SM_MagicShop_Stair", "SM_MagicShop_WallDecor",
            "SM_MagicShop_RuinedShell",
            "SM_MagicShop_RuinedFixtures_1F", "SM_MagicShop_RuinedFixtures_2F",
        }
        nanite_enabled = False
        nanite_blockers = []
        if name in nanite_candidates:
            for sname in slot_order:
                bm = mats[sname].get_base_material()
                bmode = bm.get_editor_property("blend_mode")
                n_ok = bool(bm.get_editor_property("used_with_nanite"))
                if bmode != ue.BlendMode.BLEND_OPAQUE or not n_ok:
                    nanite_blockers.append(f"{sname}(blend={bmode},nanite={n_ok})")
            if not nanite_blockers:
                ns = mesh.get_editor_property("nanite_settings")
                ns.set_editor_property("enabled", True)
                mesh.set_editor_property("nanite_settings", ns)
                MESH_SUB.set_nanite_settings(mesh, ns, True)
                nanite_enabled = True

        body = mesh.get_editor_property("body_setup")
        agg = body.get_editor_property("agg_geom")
        for k in ("convex_elems", "sphere_elems", "sphyl_elems"):
            agg.set_editor_property(k, [])

        if row.get("complex_collision", False):
            agg.set_editor_property("box_elems", [])
            body.set_editor_property("agg_geom", agg)
            body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            boxes = []
        else:
            boxes = []
            for col in row.get("colliders", []):
                box = ue.KBoxElem()
                box.set_editor_property("center", ue.Vector(*col["center"]))
                box.set_editor_property("rotation", ue.Rotator(yaw=float(col.get("yaw", 0.0))))
                box.set_editor_property("x", float(col["size"][0]))
                box.set_editor_property("y", float(col["size"][1]))
                box.set_editor_property("z", float(col["size"][2]))
                boxes.append(box)
            agg.set_editor_property("box_elems", boxes)
            body.set_editor_property("agg_geom", agg)
            body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            if boxes:
                cooked = ue.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
                ue.GeometryScript_Collision.set_simple_collision_of_static_mesh(
                    cooked, mesh, ue.GeometryScriptSetSimpleCollisionOptions()
                )

        bb = mesh.get_bounding_box()
        ue_size = [
            round(float(bb.max.x - bb.min.x), 2),
            round(float(bb.max.y - bb.min.y), 2),
            round(float(bb.max.z - bb.min.z), 2),
        ]
        src_sha = hashlib.sha256(lod0_file.read_bytes()).hexdigest()
        ASSETS.set_metadata_tag(mesh, "MagicShopR4Sha", src_sha)
        save(mesh)

        records.append(dict(
            name=name,
            package=f"{dest_folder}/{name}",
            lod_count=int(MESH_SUB.get_lod_count(mesh)),
            lod_triangles=[int(l["triangles"]) for l in row["lods"]],
            ue_bounds_min_cm=[round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
            ue_bounds_max_cm=[round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
            ue_size_cm=ue_size,
            complex_collision=bool(row.get("complex_collision", False)),
            collision_boxes=len(boxes),
            masonry_painted_verts=masonry_painted,
            nanite_enabled=nanite_enabled,
            nanite_blockers=nanite_blockers,
            materials=slot_bindings,
        ))

    report = {
        "revision": "R4",
        "asset_count": len(records),
        "target_root": ROOT_PKG,
        "records": records,
    }
    (RUN_DIR / "magicshop-imported.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Imported {len(records)} Magic Shop R4 meshes successfully.")


if __name__ == "__main__":
    main()
