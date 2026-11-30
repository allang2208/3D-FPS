"""WitchHut-R6 Fine-Craft Polish, Realistic Hearth Fire & Unified Outpost Lighting Pass.

Addresses every PIE visual review finding cleanly without touching terrain, Landscape, or RoadLandscape PCG:
  1. Realistic Warm Orange Hearth & Cauldron Fire (eliminates white smoke/fire blowout):
     - Replaces white-smoke-bloated NS_StaffHearthFire + raw M_HerbalistTorchFlame billboard in fireplace
       with forged-iron SM_WH_HearthGrate_R6 + M_StaffHearthEmber glowing coal bed + NS_CampfireRealisticFlame
       (tagged VillageShop.HearthFire -> Smoke emitter disabled & distance-gated by VillageChimneySmoke!).
     - Removes raw M_HerbalistTorchFlame white billboard under outdoor cauldron; adds M_StaffHearthEmber
       coal bed + clean warm NS_CampfireRealisticFlame + gentle herbal brew steam (scale 0.24 -> 0.11).
     - Replaces pale yellow-green firewood stack beside fireplace with dark-oak SM_WH_FirewoodRack_R6.
  2. Unified Zero-Glare Outpost & Village Entrance Lighting (reuses OutpostAndRoadLightingUnify20261129):
     - Overrides Slot 0 of ALL GatePost & 6 Footpath SM_Props_Lantern_02A with calibrated MI_StaffLampWick
       as standalone StaticMeshComponents (so VillageDistantGlow binds WickMID night gold & daytime auto-off!).
     - Removes raw M_HerbalistTorchFlame white cards stuffed inside lantern glass (kills triple white bloom!).
     - Re-imports fixed SM_WitchHut_GatePost_R5 (ScaleIron riveted upper strap -> zero bright band beside lamp).
     - Configures every PointLight via UVillageInteriorLighting + explicit WitchHut.Light.* semantic tags
       (GatePost 3050K k=8.0 IES_LanternCage, Chandelier IES_PendantCone, Hearth/Cauldron Firebox, Porch Sconce).
     - Subdues M_WH_ArcaneCrystal / M_WH_RuneCopper to moody deep forest-jade mineral glow at night.
  3. Complete Replacement of High-Contrast / Cartoon Shelf, Desk, Sill & Specimen Props (14 Blender 5.1 R6 Props):
     - Imports 3 compact 1024px hand-aged Normandy PBR sets (HerbariumPage, AgedLeather, Stoneware) +
       M_WitchHut_R6Prop (3-channel VertexColor weathering) + all 14 watertight 3-LOD SM_WH_*_R6 meshes.
     - Eliminates 100% of neon PotionWorkbench pickups (ALC_BLUEFUNGUS/CATALYST/BASEFLUID/REDROOT/TRAY),
       blinding-white ALC_MANUAL_OPEN, bright-page books, candy-red PotionTiersV1 bottles, bright orange
       TAVERN_PITCHER / HERB_POT / ECO_FUNGI_A, and stark-white TAVERN_DISH / HERB_SIEVE.
     - Replaces bare wax sticks with forged-iron SM_WH_Candlestick_R6 + exposure-calibrated M_StaffTorchCard
       micro-flames (3.2x4.8 cm) seated cleanly on charred wicks.
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import unreal as u

TOOLS_WH = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/WitchHut")
sys.path.insert(0, str(TOOLS_WH))
import upgrade_witch_hut_r5 as r5  # noqa: E402

SRC_R6 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR6")
TEX_R6 = SRC_R6 / "Textures"
MANIFEST_R6 = SRC_R6 / "props_manifest_r6.json"
OUT_R6 = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpostR6")
OUT_R6.mkdir(parents=True, exist_ok=True)

DEST_R6_ROOT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6"
DEST_R6_TEX = f"{DEST_R6_ROOT}/Textures"
DEST_R6_MAT = f"{DEST_R6_ROOT}/Materials"
DEST_R6_PROPS = f"{DEST_R6_ROOT}/Props"

SHOP_WICK_MAT = "/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick"
SHOP_EMBER_MAT = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_StaffHearthEmber"
SHOP_TORCH_CARD = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_StaffTorchCard"

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


def require(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def save(obj):
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving {obj.get_path_name()}")
    return obj


def import_r6_textures() -> dict:
    lib.make_directory(DEST_R6_TEX)
    specs = [
        ("T_WH_HerbariumPage_Color",  True,  u.TextureCompressionSettings.TC_DEFAULT),
        ("T_WH_HerbariumPage_ORM",    False, u.TextureCompressionSettings.TC_MASKS),
        ("T_WH_HerbariumPage_Normal", False, u.TextureCompressionSettings.TC_NORMALMAP),
        ("T_WH_AgedLeather_Color",    True,  u.TextureCompressionSettings.TC_DEFAULT),
        ("T_WH_AgedLeather_ORM",      False, u.TextureCompressionSettings.TC_MASKS),
        ("T_WH_AgedLeather_Normal",   False, u.TextureCompressionSettings.TC_NORMALMAP),
        ("T_WH_Stoneware_Color",      True,  u.TextureCompressionSettings.TC_DEFAULT),
        ("T_WH_Stoneware_ORM",        False, u.TextureCompressionSettings.TC_MASKS),
        ("T_WH_Stoneware_Normal",     False, u.TextureCompressionSettings.TC_NORMALMAP),
    ]
    tasks = []
    for name, _, _ in specs:
        src = TEX_R6 / f"{name}.png"
        if not src.exists():
            raise RuntimeError(f"Missing texture PNG: {src}")
        t = u.AssetImportTask()
        t.filename = str(src)
        t.destination_path = DEST_R6_TEX
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        t.save = False
        tasks.append(t)
    tools.import_asset_tasks(tasks)

    out = {}
    for name, srgb, comp in specs:
        tex = require(f"{DEST_R6_TEX}/{name}")
        tex.modify()
        tex.set_editor_property("srgb", srgb)
        tex.set_editor_property("compression_settings", comp)
        tex.set_editor_property("max_texture_size", 1024)
        tex.set_editor_property("never_stream", False)
        out[name] = save(tex)
    u.log(f"[WH-R6-TEX] Imported {len(out)} 1024px R6 prop textures")
    return out


def build_r6_prop_master(texs: dict):
    """Build M_WitchHut_R6Prop: 3-channel VCol weathered ORM prop master (zero cartoon gloss, ISM-safe)."""
    lib.make_directory(DEST_R6_MAT)
    m_path = f"{DEST_R6_MAT}/M_WitchHut_R6Prop"
    mat = u.load_asset(m_path) if lib.does_asset_exist(m_path) else tools.create_asset("M_WitchHut_R6Prop", DEST_R6_MAT, u.Material, u.MaterialFactoryNew())
    mat.modify()
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("enable_tessellation", False)

    def mk(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    tc = mk(u.MaterialExpressionTextureCoordinate, -980, -80)
    uv_s = mk(u.MaterialExpressionScalarParameter, -980, 40)
    uv_s.set_editor_property("parameter_name", "UVScale")
    uv_s.set_editor_property("default_value", 1.0)
    uv_mul = mk(u.MaterialExpressionMultiply, -780, -40)
    ed.connect_material_expressions(tc, "", uv_mul, "A")
    ed.connect_material_expressions(uv_s, "", uv_mul, "B")

    t_c = mk(u.MaterialExpressionTextureSampleParameter2D, -560, -280)
    t_c.set_editor_property("parameter_name", "ColorTex")
    t_c.set_editor_property("texture", texs["T_WH_Stoneware_Color"])
    ed.connect_material_expressions(uv_mul, "", t_c, "UVs")

    t_orm = mk(u.MaterialExpressionTextureSampleParameter2D, -560, 0)
    t_orm.set_editor_property("parameter_name", "ORMTex")
    t_orm.set_editor_property("texture", texs["T_WH_Stoneware_ORM"])
    t_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(uv_mul, "", t_orm, "UVs")

    t_n = mk(u.MaterialExpressionTextureSampleParameter2D, -560, 280)
    t_n.set_editor_property("parameter_name", "NormalTex")
    t_n.set_editor_property("texture", texs["T_WH_Stoneware_Normal"])
    t_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv_mul, "", t_n, "UVs")

    vc = mk(u.MaterialExpressionVertexColor, -560, -500)

    def vparam(name, rgb, x, y):
        p = mk(u.MaterialExpressionVectorParameter, x, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", u.LinearColor(*rgb, 1.0))
        return p

    def sparam(name, val, x, y):
        p = mk(u.MaterialExpressionScalarParameter, x, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", float(val))
        return p

    tint = vparam("StyleTint", (0.85, 0.80, 0.72), -560, -720)
    desat = sparam("Desaturate", 0.20, -340, -680)
    crev = sparam("CreviceDark", 0.42, -340, -560)
    wear = sparam("EdgeWear", 0.10, -340, -440)
    moss = sparam("MossStrength", 0.14, -340, -320)
    moss_c = vparam("MossTint", (0.12, 0.16, 0.09), -340, -200)
    rmul = sparam("RoughnessMul", 1.0, -340, 20)
    rbias = sparam("RoughnessBias", 0.0, -340, 120)
    metal_p = sparam("MetallicVal", 0.0, -340, 220)
    spec_p = sparam("SpecularVal", 0.42, -340, 320)

    # Color custom node: Tint + Desaturate + 3-channel VCol weathering (R=crevice grime, G=moss/soot, B=edge rub)
    col_fn = mk(u.MaterialExpressionCustom, -40, -340)
    col_fn.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    col_fn.set_editor_property("code", (
        "float3 col = BaseRGB * TintRGB;\n"
        "float luma = dot(col, float3(0.299, 0.587, 0.114));\n"
        "col = lerp(col, float3(luma, luma, luma), saturate(Desat));\n"
        "float aoCrev = lerp(1.0, saturate(CrevDark), saturate(VCol.r));\n"
        "col *= aoCrev;\n"
        "col = lerp(col, MossRGB, saturate(VCol.g * MossStr));\n"
        "col = lerp(col, col * 1.18 + 0.015, saturate(VCol.b * WearStr));\n"
        "return saturate(col);\n"
    ))
    c_pins = [
        ("BaseRGB", t_c, ""), ("TintRGB", tint, ""), ("Desat", desat, ""),
        ("VCol", vc, ""), ("CrevDark", crev, ""), ("MossStr", moss, ""),
        ("MossRGB", moss_c, ""), ("WearStr", wear, ""),
    ]
    ci_arr = []
    for pn, _, _ in c_pins:
        inp = u.CustomInput()
        inp.set_editor_property("input_name", pn)
        ci_arr.append(inp)
    col_fn.set_editor_property("inputs", ci_arr)
    for pn, src, spin in c_pins:
        ed.connect_material_expressions(src, spin, col_fn, pn)

    # Roughness custom node: ORM.g * RoughMul + RoughBias - slight edge rub polish
    rgh_fn = mk(u.MaterialExpressionCustom, -40, 40)
    rgh_fn.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    rgh_fn.set_editor_property("code", "return clamp(ORM.g * RMul + RBias - VCol.b * WearStr * 0.14 + VCol.r * 0.08, 0.18, 0.98);")
    r_pins = [("ORM", t_orm, ""), ("RMul", rmul, ""), ("RBias", rbias, ""), ("VCol", vc, ""), ("WearStr", wear, "")]
    ri_arr = []
    for pn, _, _ in r_pins:
        inp = u.CustomInput()
        inp.set_editor_property("input_name", pn)
        ri_arr.append(inp)
    rgh_fn.set_editor_property("inputs", ri_arr)
    for pn, src, spin in r_pins:
        ed.connect_material_expressions(src, spin, rgh_fn, pn)

    ed.connect_material_property(col_fn, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(rgh_fn, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(metal_p, "", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(spec_p, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(t_n, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(t_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    ed.recompile_material(mat)
    return save(mat)


def build_r6_prop_palette(r5_palette: dict, texs: dict) -> dict:
    master = build_r6_prop_master(texs)
    out = dict(r5_palette)

    # (slot_name, tex_prefix, style_tint, desat, rmul, rbias, metal, spec, uv_s, crev, moss, moss_rgb, wear)
    mi_defs = [
        ("HerbariumPage",    "T_WH_HerbariumPage", (0.94, 0.90, 0.84), 0.10, 1.04, 0.04, 0.00, 0.25, 1.0, 0.56, 0.00, (0.14, 0.12, 0.08), 0.04),
        ("AgedParchment",    "T_WH_AgedLeather",   (1.55, 1.48, 1.24), 0.22, 1.15, 0.06, 0.00, 0.22, 1.6, 0.50, 0.04, (0.18, 0.14, 0.09), 0.05),
        ("LeatherUmber",     "T_WH_AgedLeather",   (0.76, 0.62, 0.48), 0.25, 1.00, 0.04, 0.00, 0.34, 1.8, 0.42, 0.06, (0.11, 0.14, 0.08), 0.14),
        ("LeatherOlive",     "T_WH_AgedLeather",   (0.54, 0.68, 0.50), 0.35, 1.02, 0.05, 0.00, 0.32, 1.8, 0.42, 0.08, (0.11, 0.14, 0.08), 0.14),
        ("LeatherOxblood",   "T_WH_AgedLeather",   (0.84, 0.44, 0.40), 0.34, 1.00, 0.04, 0.00, 0.34, 1.8, 0.42, 0.06, (0.11, 0.13, 0.08), 0.14),
        ("LeatherSlate",     "T_WH_AgedLeather",   (0.52, 0.62, 0.72), 0.36, 1.02, 0.05, 0.00, 0.32, 1.8, 0.42, 0.06, (0.11, 0.14, 0.09), 0.14),
        ("Stoneware",        "T_WH_Stoneware",     (0.86, 0.80, 0.72), 0.24, 0.96, 0.00, 0.00, 0.44, 1.4, 0.44, 0.18, (0.10, 0.13, 0.08), 0.10),
        ("DarkTerracotta",   "T_WH_Stoneware",     (0.92, 0.58, 0.40), 0.30, 1.12, 0.08, 0.00, 0.30, 1.5, 0.40, 0.36, (0.11, 0.16, 0.08), 0.12),
        ("Pewter",           "T_WH_Stoneware",     (0.76, 0.78, 0.82), 0.85, 0.64, 0.02, 0.74, 0.52, 1.6, 0.38, 0.08, (0.11, 0.13, 0.10), 0.18),
        ("SmokedOliveGlass", "T_WH_Stoneware",     (0.38, 0.54, 0.36), 0.28, 0.40, 0.04, 0.04, 0.64, 1.2, 0.52, 0.10, (0.10, 0.14, 0.08), 0.12),
        ("DarkAmberGlass",   "T_WH_Stoneware",     (0.72, 0.42, 0.18), 0.24, 0.38, 0.04, 0.04, 0.66, 1.2, 0.52, 0.08, (0.12, 0.10, 0.06), 0.12),
        ("SlateGlass",       "T_WH_Stoneware",     (0.36, 0.46, 0.56), 0.34, 0.40, 0.04, 0.04, 0.64, 1.2, 0.52, 0.08, (0.10, 0.12, 0.12), 0.12),
        ("MineralQuartz",    "T_WH_Stoneware",     (0.80, 0.84, 0.82), 0.45, 0.56, 0.02, 0.02, 0.56, 2.2, 0.44, 0.12, (0.10, 0.14, 0.09), 0.16),
        ("MineralJade",      "T_WH_Stoneware",     (0.42, 0.74, 0.58), 0.32, 0.54, 0.02, 0.02, 0.56, 2.2, 0.46, 0.14, (0.09, 0.14, 0.09), 0.14),
        ("MineralPyrite",    "T_WH_Stoneware",     (0.72, 0.62, 0.42), 0.30, 0.58, 0.00, 0.62, 0.52, 2.4, 0.40, 0.08, (0.11, 0.12, 0.08), 0.18),
        ("DriedHerb",        "T_WH_AgedLeather",   (0.56, 0.76, 0.44), 0.34, 1.18, 0.08, 0.00, 0.24, 2.6, 0.46, 0.12, (0.11, 0.15, 0.08), 0.06),
        ("Beeswax",          "T_WH_Stoneware",     (1.36, 1.14, 0.72), 0.24, 0.72, 0.04, 0.00, 0.38, 1.6, 0.56, 0.00, (0.18, 0.14, 0.08), 0.06),
        ("DarkWax",          "T_WH_Stoneware",     (0.76, 0.28, 0.22), 0.28, 0.58, 0.04, 0.00, 0.46, 1.8, 0.48, 0.00, (0.12, 0.06, 0.05), 0.08),
        ("Cork",             "T_WH_AgedLeather",   (1.06, 0.88, 0.62), 0.28, 1.24, 0.08, 0.00, 0.20, 3.0, 0.46, 0.05, (0.14, 0.12, 0.08), 0.06),
        ("DarkBark",         "T_WH_AgedLeather",   (0.46, 0.38, 0.30), 0.38, 1.24, 0.08, 0.00, 0.22, 1.8, 0.38, 0.26, (0.10, 0.15, 0.08), 0.08),
        ("SplitHeartwood",   "T_WH_AgedLeather",   (1.02, 0.82, 0.56), 0.26, 1.16, 0.06, 0.00, 0.24, 2.0, 0.48, 0.06, (0.12, 0.14, 0.08), 0.06),
        ("HumusSoil",        "T_WH_AgedLeather",   (0.30, 0.25, 0.20), 0.40, 1.28, 0.10, 0.00, 0.18, 2.4, 0.36, 0.24, (0.09, 0.13, 0.07), 0.04),
        ("Rope",             "T_WH_AgedLeather",   (0.48, 0.40, 0.30), 0.38, 1.22, 0.08, 0.00, 0.20, 3.0, 0.42, 0.10, (0.11, 0.14, 0.08), 0.06),
    ]
    for (slot_key, tstem, tint, desat, rmul, rbias, metal, spec, uvs, crev, moss, mrgb, wear) in mi_defs:
        mi_name = f"MI_WHR6_{slot_key}"
        mi_path = f"{DEST_R6_MAT}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(mi_name, DEST_R6_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.modify()
        ed.set_material_instance_parent(mi, master)
        ed.set_material_instance_texture_parameter_value(mi, "ColorTex", texs[f"{tstem}_Color"])
        ed.set_material_instance_texture_parameter_value(mi, "ORMTex", texs[f"{tstem}_ORM"])
        ed.set_material_instance_texture_parameter_value(mi, "NormalTex", texs[f"{tstem}_Normal"])
        ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(*tint, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", desat)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", rmul)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", rbias)
        ed.set_material_instance_scalar_parameter_value(mi, "MetallicVal", metal)
        ed.set_material_instance_scalar_parameter_value(mi, "SpecularVal", spec)
        ed.set_material_instance_scalar_parameter_value(mi, "UVScale", uvs)
        ed.set_material_instance_scalar_parameter_value(mi, "CreviceDark", crev)
        ed.set_material_instance_scalar_parameter_value(mi, "MossStrength", moss)
        ed.set_material_instance_vector_parameter_value(mi, "MossTint", u.LinearColor(*mrgb, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "EdgeWear", wear)
        ed.update_material_instance(mi)
        out[slot_key] = save(mi)

    # Gently subdue M_WH_ArcaneCrystal & M_WH_RuneCopper night emissive (moody forest-jade, zero cyan-white spike!)
    crys = require(f"{r5.DEST_R2_MATS}/M_WH_ArcaneCrystal")
    crys.modify()
    ed.delete_all_material_expressions(crys)
    c_base = ed.create_material_expression(crys, u.MaterialExpressionConstant3Vector, -420, -160)
    c_base.set_editor_property("constant", u.LinearColor(0.022, 0.055, 0.044, 1.0))
    c_fres = ed.create_material_expression(crys, u.MaterialExpressionFresnel, -420, 40)
    c_fres.set_editor_property("exponent", 3.8)
    c_glow = ed.create_material_expression(crys, u.MaterialExpressionConstant3Vector, -420, 180)
    c_glow.set_editor_property("constant", u.LinearColor(0.014, 0.072, 0.052, 1.0))
    c_em = ed.create_material_expression(crys, u.MaterialExpressionMultiply, -180, 100)
    ed.connect_material_expressions(c_fres, "", c_em, "A")
    ed.connect_material_expressions(c_glow, "", c_em, "B")
    c_rgh = ed.create_material_expression(crys, u.MaterialExpressionConstant, -220, -40)
    c_rgh.set_editor_property("r", 0.26)
    c_spc = ed.create_material_expression(crys, u.MaterialExpressionConstant, -220, -100)
    c_spc.set_editor_property("r", 0.50)
    ed.connect_material_property(c_base, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_spc, "", u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(crys)
    out["Crystal"] = save(crys)

    # Also darken M_WH_RuneCopper glow slightly if it has emissive nodes (keeps subtle antique verdigris rune glow!)
    rc_path = f"{r5.DEST_R2_MATS}/M_WH_RuneCopper"
    if lib.does_asset_exist(rc_path):
        rc = require(rc_path)
        em_node = ed.get_material_property_input_node(rc, u.MaterialProperty.MP_EMISSIVE_COLOR)
        if em_node is not None:
            rc.modify()
            ed.delete_all_material_expressions(rc)
            rb = ed.create_material_expression(rc, u.MaterialExpressionConstant3Vector, -360, -140)
            rb.set_editor_property("constant", u.LinearColor(0.11, 0.14, 0.10, 1.0))
            re = ed.create_material_expression(rc, u.MaterialExpressionConstant3Vector, -360, 40)
            re.set_editor_property("constant", u.LinearColor(0.022, 0.075, 0.058, 1.0))
            rm = ed.create_material_expression(rc, u.MaterialExpressionConstant, -220, -60)
            rm.set_editor_property("r", 0.65)
            rr = ed.create_material_expression(rc, u.MaterialExpressionConstant, -220, -10)
            rr.set_editor_property("r", 0.42)
            ed.connect_material_property(rb, "", u.MaterialProperty.MP_BASE_COLOR)
            ed.connect_material_property(re, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            ed.connect_material_property(rm, "", u.MaterialProperty.MP_METALLIC)
            ed.connect_material_property(rr, "", u.MaterialProperty.MP_ROUGHNESS)
            ed.recompile_material(rc)
            out["RuneCopper"] = save(rc)

    # Retune M_WitchHut_HerbBrew_Amber -> rich simmering dark-amber herbal decoction (ZERO white LED blowout!)
    hb_path = f"{r5.DEST_R2_MATS}/M_WitchHut_HerbBrew_Amber"
    if lib.does_asset_exist(hb_path):
        hb = require(hb_path)
        hb.modify()
        ed.delete_all_material_expressions(hb)
        hb.set_editor_property("used_with_instanced_static_meshes", True)
        hb_uv = ed.create_material_expression(hb, u.MaterialExpressionTextureCoordinate, -520, -80)
        hb_t = ed.create_material_expression(hb, u.MaterialExpressionTime, -520, 60)
        hb_bc = ed.create_material_expression(hb, u.MaterialExpressionCustom, -220, -140)
        hb_bc.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        hb_bc.set_editor_property("code", (
            "float2 p = (UV - 0.5) * 2.0;\n"
            "float r = length(p);\n"
            "float w = 0.5 + 0.5 * sin(r * 10.0 - T * 1.4 + sin(atan2(p.y, p.x) * 3.0 + T * 0.7));\n"
            "float3 deepTea = float3(0.055, 0.025, 0.008);\n"
            "float3 warmAmber = float3(0.18, 0.082, 0.018);\n"
            "return lerp(deepTea, warmAmber, saturate((1.0 - r * 0.75) * (0.45 + 0.55 * w)));\n"
        ))
        hb_em = ed.create_material_expression(hb, u.MaterialExpressionCustom, -220, 40)
        hb_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        hb_em.set_editor_property("code", (
            "float2 p = (UV - 0.5) * 2.0;\n"
            "float r = length(p);\n"
            "float w = 0.5 + 0.5 * sin(r * 9.0 - T * 1.6 + cos(p.x * 5.0 - p.y * 4.0 + T));\n"
            "float mask = saturate(1.0 - r * 0.85) * (0.55 + 0.45 * w);\n"
            "return float3(0.16, 0.052, 0.007) * mask;\n"
        ))
        for fn in (hb_bc, hb_em):
            i0 = u.CustomInput(); i0.set_editor_property("input_name", "UV")
            i1 = u.CustomInput(); i1.set_editor_property("input_name", "T")
            fn.set_editor_property("inputs", [i0, i1])
            ed.connect_material_expressions(hb_uv, "", fn, "UV")
            ed.connect_material_expressions(hb_t, "", fn, "T")
        hb_rgh = ed.create_material_expression(hb, u.MaterialExpressionConstant, -220, 210)
        hb_rgh.set_editor_property("r", 0.14)
        hb_spc = ed.create_material_expression(hb, u.MaterialExpressionConstant, -220, 270)
        hb_spc.set_editor_property("r", 0.58)
        ed.connect_material_property(hb_bc, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(hb_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        ed.connect_material_property(hb_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
        ed.connect_material_property(hb_spc, "", u.MaterialProperty.MP_SPECULAR)
        ed.recompile_material(hb)
        out["HerbBrewAmber"] = save(hb)

    # Dedicated realistic warm orange candle flame billboard (M_WH_CandleFlame_R6 -> ZERO ACES white blowout!)
    cf_path = f"{DEST_R6_MAT}/M_WH_CandleFlame_R6"
    cf = u.load_asset(cf_path) if lib.does_asset_exist(cf_path) else tools.create_asset("M_WH_CandleFlame_R6", DEST_R6_MAT, u.Material, u.MaterialFactoryNew())
    cf.modify()
    ed.delete_all_material_expressions(cf)
    cf.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    cf.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    cf.set_editor_property("two_sided", True)
    cf_uv = ed.create_material_expression(cf, u.MaterialExpressionTextureCoordinate, -520, -60)
    cf_t = ed.create_material_expression(cf, u.MaterialExpressionTime, -520, 80)
    cf_col = ed.create_material_expression(cf, u.MaterialExpressionCustom, -220, -100)
    cf_col.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cf_col.set_editor_property("code", (
        "float2 uv = UV;\n"
        "float sway = sin(T * 5.8 + uv.y * 4.0) * 0.055 * (1.0 - uv.y);\n"
        "float x = (uv.x - 0.5 + sway) * 2.0;\n"
        "float y = 1.0 - uv.y;\n"
        "float width = max(0.06, sin(saturate(y) * 3.14159) * (1.0 - 0.52 * y));\n"
        "float d = length(float2(x / width, (y - 0.36) * 1.45));\n"
        "float core = saturate(1.0 - d * 1.55);\n"
        "float mid  = saturate(1.0 - d * 1.02);\n"
        "float pulse = 0.90 + 0.10 * sin(T * 9.5);\n"
        "float3 outerOrange = float3(0.95, 0.22, 0.015);\n"
        "float3 warmGold    = float3(1.00, 0.58, 0.10);\n"
        "float3 blueBase    = float3(0.18, 0.28, 0.58);\n"
        "float baseMask = saturate(1.0 - y * 4.5) * mid;\n"
        "float3 col = lerp(outerOrange, warmGold, pow(core, 1.4));\n"
        "col = lerp(col, blueBase, baseMask * 0.45);\n"
        "return col * (1.45 + 0.75 * core) * pulse;\n"
    ))
    cf_op = ed.create_material_expression(cf, u.MaterialExpressionCustom, -220, 90)
    cf_op.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cf_op.set_editor_property("code", (
        "float2 uv = UV;\n"
        "float sway = sin(T * 5.8 + uv.y * 4.0) * 0.055 * (1.0 - uv.y);\n"
        "float x = (uv.x - 0.5 + sway) * 2.0;\n"
        "float y = 1.0 - uv.y;\n"
        "float width = max(0.06, sin(saturate(y) * 3.14159) * (1.0 - 0.52 * y));\n"
        "float d = length(float2(x / width, (y - 0.36) * 1.45));\n"
        "return saturate(1.0 - smoothstep(0.45, 0.98, d)) * smoothstep(0.02, 0.14, y) * smoothstep(0.99, 0.78, y);\n"
    ))
    for fn in (cf_col, cf_op):
        i0 = u.CustomInput(); i0.set_editor_property("input_name", "UV")
        i1 = u.CustomInput(); i1.set_editor_property("input_name", "T")
        fn.set_editor_property("inputs", [i0, i1])
        ed.connect_material_expressions(cf_uv, "", fn, "UV")
        ed.connect_material_expressions(cf_t, "", fn, "T")
    ed.connect_material_property(cf_col, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(cf_op, "", u.MaterialProperty.MP_OPACITY)
    ed.recompile_material(cf)
    out["CandleFlameR6"] = save(cf)

    # Dedicated zero-glare honey-amber lantern glass preserving Normandy wrought-iron frame mask!
    # Duplicates MI_Lantern_00A & M_Master_Base so ONLY glass panes emit warm honey-amber (metal stays dark forged iron!)
    # Name contains "StaffLampWick" + exposes "StaffLightAmount" -> VillageDistantGlow auto-binds WickMID (night amber / noon OFF!).
    donor_mi = require("/Game/UnrealNormandy/MaterialInstances/MI_Lantern_00A")
    donor_parent = donor_mi.get_editor_property("parent")
    lg_path = f"{DEST_R6_MAT}/M_WH_LanternWickMaster_R6"
    if lib.does_asset_exist(lg_path):
        lib.delete_asset(lg_path)
    lg = lib.duplicate_asset(donor_parent.get_path_name().split(".")[0], lg_path)
    if not lg:
        raise RuntimeError(f"Failed duplicating {donor_parent.get_path_name()} to {lg_path}")
    lg.modify()
    lg.set_editor_property("used_with_instanced_static_meshes", True)
    lg_nodes = list(ed.get_material_expressions(lg))
    mult_node = next(
        n for n in lg_nodes
        if isinstance(n, u.MaterialExpressionScalarParameter) and str(n.get_editor_property("parameter_name")) == "TS00_Emissive_Multiplier"
    )
    stage_node = next(
        n for n in lg_nodes
        if isinstance(n, u.MaterialExpressionMultiply) and mult_node in ed.get_inputs_for_material_expression(lg, n)
    )
    mask_src = next(n for n in ed.get_inputs_for_material_expression(lg, stage_node) if n and n != mult_node)
    lg_amt = ed.create_material_expression(lg, u.MaterialExpressionScalarParameter, 120, -260)
    lg_amt.set_editor_property("parameter_name", "StaffLightAmount")
    lg_amt.set_editor_property("default_value", 1.15)
    lg_fr = ed.create_material_expression(lg, u.MaterialExpressionFresnel, 120, -140)
    lg_fr.set_editor_property("exponent", 1.8)
    lg_em = ed.create_material_expression(lg, u.MaterialExpressionCustom, 360, -220)
    lg_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    lg_em.set_editor_property("code", (
        "float3 s = Source;\n"
        "float mask = saturate(max(s.r, max(s.g, s.b)));\n"
        "float a = max(0.0, Amt);\n"
        "float3 warmCore = float3(1.00, 0.36, 0.042);\n"
        "float3 deepRim  = float3(0.42, 0.10, 0.014);\n"
        "float3 amber = lerp(warmCore, deepRim, saturate(Fr * 0.78));\n"
        "return amber * mask * min(a, 1.85) * 0.90;\n"
    ))
    li0 = u.CustomInput(); li0.set_editor_property("input_name", "Source")
    li1 = u.CustomInput(); li1.set_editor_property("input_name", "Amt")
    li2 = u.CustomInput(); li2.set_editor_property("input_name", "Fr")
    lg_em.set_editor_property("inputs", [li0, li1, li2])
    ed.connect_material_expressions(mask_src, "", lg_em, "Source")
    ed.connect_material_expressions(lg_amt, "", lg_em, "Amt")
    ed.connect_material_expressions(lg_fr, "", lg_em, "Fr")
    ed.connect_material_property(lg_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.recompile_material(lg)
    save(lg)

    wk_path = f"{DEST_R6_MAT}/MI_WH_StaffLampWick_Amber"
    if lib.does_asset_exist(wk_path):
        lib.delete_asset(wk_path)
    wk = lib.duplicate_asset("/Game/UnrealNormandy/MaterialInstances/MI_Lantern_00A", wk_path)
    if not wk:
        raise RuntimeError(f"Failed duplicating MI_Lantern_00A to {wk_path}")
    wk.modify()
    ed.set_material_instance_parent(wk, lg)
    ed.set_material_instance_scalar_parameter_value(wk, "StaffLightAmount", 1.15)
    ed.update_material_instance(wk)
    out["LanternWickAmber"] = save(wk)

    # Dedicated exposure-safe glowing red-orange hearth/cauldron coal bed (M_WH_EmberBed_R6 -> ZERO EyeAdaptationInverse white sphere at night!)
    eb_path = f"{DEST_R6_MAT}/M_WH_EmberBed_R6"
    eb = u.load_asset(eb_path) if lib.does_asset_exist(eb_path) else tools.create_asset("M_WH_EmberBed_R6", DEST_R6_MAT, u.Material, u.MaterialFactoryNew())
    eb.modify()
    ed.delete_all_material_expressions(eb)
    eb.set_editor_property("used_with_instanced_static_meshes", True)
    eb_uv = ed.create_material_expression(eb, u.MaterialExpressionTextureCoordinate, -520, -60)
    eb_t = ed.create_material_expression(eb, u.MaterialExpressionTime, -520, 80)
    eb_bc = ed.create_material_expression(eb, u.MaterialExpressionConstant3Vector, -280, -220)
    eb_bc.set_editor_property("constant", u.LinearColor(0.022, 0.018, 0.016, 1.0))
    eb_rgh = ed.create_material_expression(eb, u.MaterialExpressionConstant, -280, -120)
    eb_rgh.set_editor_property("r", 0.94)
    eb_em = ed.create_material_expression(eb, u.MaterialExpressionCustom, -220, 40)
    eb_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    eb_em.set_editor_property("code", (
        "float2 p = UV * 14.0;\n"
        "float c1 = sin(p.x * 1.7 + sin(p.y * 2.1)) * cos(p.y * 1.9 + cos(p.x * 1.5));\n"
        "float c2 = sin(p.x * 4.3 - p.y * 3.7) * cos(p.y * 4.1 + p.x * 3.1);\n"
        "float crack = saturate((c1 * 0.55 + c2 * 0.45) * 1.45 - 0.10);\n"
        "float pulse = 0.82 + 0.18 * sin(T * 2.8 + c1 * 3.0);\n"
        "float3 deepCoal = float3(0.45, 0.045, 0.003);\n"
        "float3 hotEmber = float3(1.00, 0.32, 0.025);\n"
        "return lerp(deepCoal, hotEmber, crack) * pow(crack, 1.25) * 1.25 * pulse;\n"
    ))
    ei0 = u.CustomInput(); ei0.set_editor_property("input_name", "UV")
    ei1 = u.CustomInput(); ei1.set_editor_property("input_name", "T")
    eb_em.set_editor_property("inputs", [ei0, ei1])
    ed.connect_material_expressions(eb_uv, "", eb_em, "UV")
    ed.connect_material_expressions(eb_t, "", eb_em, "T")
    ed.connect_material_property(eb_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(eb_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(eb_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.recompile_material(eb)
    out["EmberBedR6"] = save(eb)

    u.log(f"[WH-R6-MATS] Built {len(mi_defs)} weathered Normandy R6 prop MIs + warm amber candle/lantern/ember/brew shaders")
    return out


def import_fbx_entry(info: dict, dest_dir: str, palette: dict) -> str:
    name = info["name"]
    fbx_lod0 = Path(info["lods"][0]["file"])
    task = u.AssetImportTask()
    task.filename = str(fbx_lod0)
    task.destination_path = dest_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.convert_scene_unit = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = True
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    tools.import_asset_tasks([task])

    pkg = f"{dest_dir}/{name}"
    sm = require(pkg)
    sm.modify()
    slots = list(sm.get_editor_property("static_materials"))
    for idx, slot in enumerate(slots):
        sname = str(slot.material_slot_name)
        matched = palette.get(sname)
        if not matched:
            for key, mobj in palette.items():
                if key.lower() in sname.lower():
                    matched = mobj
                    break
        if not matched:
            raise RuntimeError(f"Unmapped R6 material slot '{sname}' on {name}")
        sm.set_material(idx, matched)

    for lod_entry in info["lods"][1:]:
        mesh_sub.import_lod(sm, int(lod_entry["level"]), str(lod_entry["file"]))

    mesh_sub.remove_collisions(sm)
    colliders = info.get("colliders", [])
    if colliders:
        bs = sm.get_editor_property("body_setup")
        if bs is None:
            mesh_sub.add_simple_collisions(sm, r5.BOX_SHAPE)
            bs = sm.get_editor_property("body_setup")
            mesh_sub.remove_collisions(sm)
        agg = bs.get_editor_property("agg_geom")
        box_elems = []
        for col in colliders:
            el = u.KBoxElem()
            c, s = col["center"], col["size"]
            el.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
            el.set_editor_property("x", float(s[0]))
            el.set_editor_property("y", float(s[1]))
            el.set_editor_property("z", float(s[2]))
            box_elems.append(el)
        agg.set_editor_property("box_elems", box_elems)
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)
        cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
        u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
            cooked, sm, u.GeometryScriptSetSimpleCollisionOptions()
        )
        bs = sm.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)

    nanite = sm.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", nanite)
    save(sm)
    u.log(f"[WH-R6-MESH] {name:30s} slots={len(slots):2d} colliders={len(colliders):2d} lods={len(info['lods'])}")
    return pkg


def install_polished_compound_and_footpath_r6(palette: dict, arch_paths: dict, prop_paths: dict, ter_dir: Path) -> dict:
    imp = json.loads(r5.QUIXEL_IMPORT_RECEIPT.read_text(encoding="utf-8"))
    Q = {k: v["mesh_path"] for k, v in imp["quixel_3d"].items()}
    A = arch_paths
    P = prop_paths
    t_rec = json.loads(r5.TERRAIN_RECEIPT.read_text(encoding="utf-8"))

    world = save_utils.load_map(r5.VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Could not load {r5.VILLAGE_MAP}")

    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        atags = {str(t) for t in act.tags}
        if lbl in ("WitchHut_Compound", "WitchHut_OutpostFootpath") or "WitchHut.R1" in atags or "WitchHut.OutpostFootpath" in atags:
            actors_sub.destroy_actor(act)

    fallback_gz = r5.build_ground_sampler(ter_dir)
    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]
    gz_cache = {}

    def gz_cm(x_cm: float, y_cm: float) -> float:
        key = (int(round(x_cm)), int(round(y_cm)))
        if key in gz_cache:
            return gz_cache[key]
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world, u.Vector(x_cm, y_cm, 8000.0), u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static, True, [], u.DrawDebugTrace.NONE, True,
        )
        val = None
        for h in hits:
            ht = h.to_tuple()
            if isinstance(ht[9], (u.Landscape, u.LandscapeProxy)):
                val = float(ht[4].z)
                break
        if val is None:
            val = fallback_gz(x_cm, y_cm)
        gz_cache[key] = val
        return val

    base_z = gz_cm(r5.HUT_CX_CM, r5.HUT_CY_CM)
    u.log(f"[WH-R6-TERRACE] Live Landscape Z = {base_z:.2f} cm")

    def gz_rel(lx: float, ly: float) -> float:
        return gz_cm(r5.HUT_CX_CM + lx, r5.HUT_CY_CM + ly) - base_z

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(r5.HUT_CX_CM, r5.HUT_CY_CM, base_z), u.Rotator(0.0, 0.0, 0.0))
    actor.set_actor_label("WitchHut_Compound")
    actor.tags = ["WitchHut.R1", "WitchHut.R5", "WitchHut.R6"]
    if not actor.root_component:
        rp = subs.k2_gather_subobject_data_for_instance(actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=rp, new_class=u.SceneComponent))
    actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    actor.set_actor_transform(r5.make_tf((r5.HUT_CX_CM, r5.HUT_CY_CM, base_z)), False, True)
    parent = subs.k2_gather_subobject_data_for_instance(actor)[0]

    def add_sub_to(parent_handle, cls):
        h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent_handle, new_class=cls))
        c = handles.get_associated_object(handles.get_data(h))
        if not c:
            raise RuntimeError(f"Failed adding {cls}: {err}")
        c.modify()
        return c

    def add_sub(cls):
        return add_sub_to(parent, cls)

    mesh_cache = {}

    def get_sm(path: str):
        clean = path.split(".")[0]
        if clean not in mesh_cache:
            obj = u.load_asset(clean)
            if not obj:
                raise RuntimeError(f"Missing StaticMesh: {clean}")
            mesh_cache[clean] = obj
        return mesh_cache[clean]

    def sm_bounds(path: str):
        bb = get_sm(path).get_bounding_box()
        return ((float(bb.min.x), float(bb.min.y), float(bb.min.z)),
                (float(bb.max.x), float(bb.max.y), float(bb.max.z)))

    groups = defaultdict(list)
    role_counts = Counter()
    solid_obbs = []
    outdoor_ground_checks = []
    placed_bounds = {}

    def queue_mesh(role: str, path: str, tf, solid=False, shadow=False, cull=4500.0,
                   extra_tags=(), movable=False, override_mats=None, check_ground=False):
        sm = get_sm(path)
        mat_key = "|".join(f"{k}:{v.get_path_name()}" for k, v in sorted((override_mats or {}).items()))
        key = (path.split(".")[0], bool(solid), bool(shadow), int(cull), tuple(extra_tags), bool(movable), mat_key)
        groups[key].append((tf, override_mats))
        role_counts[role] += 1
        bb = sm.get_bounding_box()
        bmin = (float(bb.min.x), float(bb.min.y), float(bb.min.z))
        bmax = (float(bb.max.x), float(bb.max.y), float(bb.max.z))
        cs = [
            u.MathLibrary.transform_location(tf, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1]) for z in (bmin[2], bmax[2])
        ]
        placed_bounds[role] = {
            "tf": tf, "bmin": bmin, "bmax": bmax,
            "amin": (min(float(c.x) for c in cs), min(float(c.y) for c in cs), min(float(c.z) for c in cs)),
            "amax": (max(float(c.x) for c in cs), max(float(c.y) for c in cs), max(float(c.z) for c in cs)),
        }
        if solid and "WitchHut.Wild" not in extra_tags:
            solid_obbs.append({"role": role, "tf": tf, "bmin": bmin, "bmax": bmax})
        if check_ground:
            outdoor_ground_checks.append({"role": role, "tf": tf, "bmin": bmin, "bmax": bmax})

    def seat_standing_tf(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                         scale=1.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=4500.0,
                         extra_tags=(), override_mats=None, check_ground=False):
        bmin, bmax = sm_bounds(path)
        sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        rot_q = u.Transform(rotation=u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll)), scale=u.Vector(*sc))
        corners = [
            u.MathLibrary.transform_location(rot_q, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1]) for z in (bmin[2], bmax[2])
        ]
        min_z = min(c.z for c in corners)
        max_z = max(c.z for c in corners)
        cx = 0.5 * (min(c.x for c in corners) + max(c.x for c in corners))
        cy = 0.5 * (min(c.y for c in corners) + max(c.y for c in corners))
        tf = r5.make_tf((lx - cx, ly - cy, z_surf - sink - min_z), pitch=pitch, yaw=yaw, roll=roll, scale=sc)
        queue_mesh(role, path, tf, solid=solid, shadow=shadow, cull=cull,
                   extra_tags=extra_tags, override_mats=override_mats, check_ground=check_ground)
        return tf, (max_z - min_z)

    def seat_standing(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                      scale=1.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=4500.0,
                      extra_tags=(), override_mats=None, check_ground=False):
        _, h = seat_standing_tf(role, path, lx, ly, z_surf, yaw=yaw, scale=scale, sink=sink, pitch=pitch, roll=roll,
                                solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags,
                                override_mats=override_mats, check_ground=check_ground)
        return h

    def seat_candlestick(role: str, lx: float, ly: float, z_surf: float, yaw=0.0, scale=1.0, cull=3600.0, extra_tags=()):
        """Seat SM_WH_Candlestick_R6 and return exact actor-space (wx, wy, wz) of the charred wick tip."""
        path = P["SM_WH_Candlestick_R6"]
        bmin, bmax = sm_bounds(path)
        rot_q = u.Transform(rotation=u.Rotator(pitch=0.0, yaw=float(yaw), roll=0.0), scale=u.Vector(scale, scale, scale))
        corners = [
            u.MathLibrary.transform_location(rot_q, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1]) for z in (bmin[2], bmax[2])
        ]
        min_z = min(c.z for c in corners)
        cx = 0.5 * (min(c.x for c in corners) + max(c.x for c in corners))
        cy = 0.5 * (min(c.y for c in corners) + max(c.y for c in corners))
        tf = r5.make_tf((lx - cx, ly - cy, z_surf - min_z), yaw=yaw, scale=scale)
        queue_mesh(role, path, tf, solid=False, shadow=False, cull=cull, extra_tags=extra_tags)
        wick_w = u.MathLibrary.transform_location(tf, u.Vector(0.35, 0.20, 20.55))
        return (float(wick_w.x), float(wick_w.y), float(wick_w.z))

    def seat_fitted(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                    target_cm=30.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=3800.0,
                    extra_tags=(), override_mats=None, check_ground=False):
        bmin, bmax = sm_bounds(path)
        span = max(bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2], 1.0)
        sc = target_cm / span
        return seat_standing(role, path, lx, ly, z_surf, yaw=yaw, scale=sc, sink=sink, pitch=pitch, roll=roll,
                             solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags,
                             override_mats=override_mats, check_ground=check_ground)

    def seat_box(role: str, path: str, lx: float, ly: float, z_surf: float, target_xyz, yaw=0.0,
                 sink=0.0, solid=True, shadow=True, cull=8000.0, extra_tags=(), override_mats=None):
        bmin, bmax = sm_bounds(path)
        sx = target_xyz[0] / max(bmax[0] - bmin[0], 1.0)
        sy = target_xyz[1] / max(bmax[1] - bmin[1], 1.0)
        sz = target_xyz[2] / max(bmax[2] - bmin[2], 1.0)
        rot_q = u.Transform(rotation=u.Rotator(pitch=0.0, yaw=float(yaw), roll=0.0), scale=u.Vector(sx, sy, sz))
        corners = [
            u.MathLibrary.transform_location(rot_q, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1]) for z in (bmin[2], bmax[2])
        ]
        min_z = min(c.z for c in corners)
        cx = 0.5 * (min(c.x for c in corners) + max(c.x for c in corners))
        cy = 0.5 * (min(c.y for c in corners) + max(c.y for c in corners))
        tf = r5.make_tf((lx - cx, ly - cy, z_surf - sink - min_z), yaw=yaw, scale=(sx, sy, sz))
        queue_mesh(role, path, tf, solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags, override_mats=override_mats)
        return target_xyz[2]

    def add_standalone_wick_lantern(target_parent, lantern_path: str, wick_mat, hx: float, hy: float, bottom_z: float,
                                    height_cm: float, yaw_deg: float, cull: float, tags=()):
        """Place an individual StaticMeshComponent SM_Props_Lantern_02A with MI_StaffLampWick (bound by VillageDistantGlow!)."""
        sm = get_sm(lantern_path)
        bb = sm.get_bounding_box()
        cx = 0.5 * (float(bb.min.x) + float(bb.max.x))
        cy = 0.5 * (float(bb.min.y) + float(bb.max.y))
        sc = float(height_cm) / max(1.0, float(bb.max.z - bb.min.z))
        piv = u.Transform(location=u.Vector(-cx, -cy, -float(bb.min.z)))
        loc = u.Transform(location=u.Vector(hx, hy, bottom_z), rotation=u.Rotator(pitch=0.0, yaw=float(yaw_deg), roll=0.0), scale=u.Vector(sc, sc, sc))
        tf = u.MathLibrary.compose_transforms(piv, loc)
        smc = add_sub_to(target_parent, u.StaticMeshComponent)
        smc.set_mobility(u.ComponentMobility.STATIC)
        smc.set_static_mesh(sm)
        smc.set_relative_transform(tf, False, True)
        smc.set_material(0, wick_mat)
        smc.set_cast_shadow(False)
        smc.set_collision_profile_name("NoCollision")
        smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        smc.set_editor_property("receives_decals", False)
        smc.set_editor_property("ld_max_draw_distance", float(cull))
        if tags:
            smc.component_tags = list(tags)
        if "WitchHut.Occupied" in tags and "WitchHut.Wild" not in tags:
            smc.set_visibility(False)
            smc.set_hidden_in_game(True)
        return bottom_z + 0.46 * height_cm

    def add_ember_bed(target_parent, ember_mat, lx: float, ly: float, lz: float, scale_xyz, cull=3600.0, tags=()):
        smc = add_sub_to(target_parent, u.StaticMeshComponent)
        smc.set_mobility(u.ComponentMobility.STATIC)
        smc.set_static_mesh(get_sm("/Engine/BasicShapes/Sphere"))
        smc.set_material(0, ember_mat)
        smc.set_relative_transform(r5.make_tf((lx, ly, lz), scale=scale_xyz), False, True)
        smc.set_cast_shadow(False)
        smc.set_collision_profile_name("NoCollision")
        smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        smc.set_editor_property("receives_decals", False)
        smc.set_editor_property("ld_max_draw_distance", float(cull))
        if tags:
            smc.component_tags = list(tags)
        return smc

    WILD = ("WitchHut.Wild",)
    OCC = ("WitchHut.Occupied",)
    SMITH_TABLE = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakTable"
    oak_bench_ov = {i: palette["OiledOak"] for i in range(len(get_sm(r5.TAVERN_PREP).get_editor_property("static_materials")))}
    oak_table_ov = {i: palette["OiledOak"] for i in range(len(get_sm(SMITH_TABLE).get_editor_property("static_materials")))}
    oak_stool_ov = {i: palette["OiledOak"] for i in range(len(get_sm(r5.SMITH_STOOL).get_editor_property("static_materials")))}
    dark_door_ov = {0: palette["DarkWood"]}
    dark_stand_ov = {0: palette["DarkWood"]}
    wick_mat = palette["LanternWickAmber"]
    ember_mat = palette["EmberBedR6"]
    micro_flame_mat = palette["CandleFlameR6"]

    # =========================================================================
    # 1. EXPANDED 8.20m x 6.60m NORMANDY COTTAGE (Z_floor = +44 cm, Z_porch = +42 cm)
    # =========================================================================
    cot_x, cot_y, cot_yaw = 0.0, -435.0, 0.0
    cot_z = gz_rel(cot_x, cot_y)
    floor_z = cot_z + 44.0
    porch_z = cot_z + 42.0
    queue_mesh("CottageShell", A["SM_WitchHut_Cottage_R5"], r5.make_tf((cot_x, cot_y, cot_z), yaw=cot_yaw),
               solid=True, shadow=True, cull=42000.0, extra_tags=("WitchHut.Solid",), check_ground=True)

    def c_xy(lx, ly):
        return (cot_x + lx, cot_y + ly)

    d_min, d_max = sm_bounds(r5.NORM_DOOR)
    d_scale = 216.0 / max(d_max[2] - d_min[2], 1.0)
    queue_mesh("CottageDoor", r5.NORM_DOOR,
               r5.make_tf((*c_xy(-64.0, 322.0), floor_z - d_min[2] * d_scale), yaw=-112.0, scale=d_scale),
               solid=False, shadow=True, cull=12000.0, override_mats=dark_door_ov)

    # --- ZONE A: WEST SLEEPING ALCOVE (0-Float Bed, 0-Overlap Nightstand & Bench, Built-In Wick!) ---
    # Bed centered at (-278, +12), yaw=90 -> X in [-382..-174] (+12 cm from West wainscoting), Y in [-49..+73].
    seat_box("WitchBed", r5.SMITH_BED, *c_xy(-278.0, 12.0), floor_z, (122.0, 208.0, 82.0),
             yaw=90.0, solid=True, shadow=True, cull=8500.0, extra_tags=("WitchHut.Bed", "WitchHut.Solid"))
    # LoftNightstand_R4: wood top STRICTLY at local Z=62.0 cm; built-in brass candlestick at local (-15, -6, 62..75.9)!
    ns_tf, _ns_h = seat_standing_tf("BedNightstand", r5.GS_NIGHTSTAND, *c_xy(-356.0, 108.0), floor_z, yaw=90.0, scale=1.0,
                                    solid=True, shadow=False, cull=6500.0)
    ns_wick_w = u.MathLibrary.transform_location(ns_tf, u.Vector(-15.0, -6.0, 75.9))
    bed_wick_pt = (float(ns_wick_w.x), float(ns_wick_w.y), float(ns_wick_w.z))
    ns_mug_w = u.MathLibrary.transform_location(ns_tf, u.Vector(10.0, 4.0, 62.0))
    seat_standing("BedsideTankard", r5.TAVERN_TANKARD, float(ns_mug_w.x), float(ns_mug_w.y), float(ns_mug_w.z),
                  yaw=-24.0, scale=0.92, cull=3200.0)
    seat_standing("BedRug", r5.GS_RUG, *c_xy(-240.0, 28.0), floor_z + 0.3, yaw=90.0, scale=0.58, solid=False, cull=6500.0)
    seat_standing("HearthRug", r5.GS_RUG, *c_xy(-74.0, -172.0), floor_z + 0.3, yaw=0.0, scale=0.64, solid=False, cull=6500.0)
    # WaitingBench_R2 (162 cm wide): scale=0.82 -> 133 cm wide at Y=232 -> Y in [165.5..298.5] (+31.5 cm clear of Nightstand!)
    seat_standing("NWWindowBench", r5.GS_BENCH, *c_xy(-354.0, 232.0), floor_z, yaw=90.0, scale=0.82, solid=True, cull=6500.0)
    seat_standing("NEOfficeWardrobe", r5.GS_WARDROBE, *c_xy(352.0, 248.0), floor_z, yaw=-90.0, scale=0.96, solid=True, shadow=True, cull=7500.0)
    ch_min, ch_max = sm_bounds(r5.GS_CHANDELIER)
    ch_scale = 0.88
    ch_top_z = cot_z + 306.0
    queue_mesh("CenterChandelier", r5.GS_CHANDELIER,
               r5.make_tf((*c_xy(0.0, -10.0), ch_top_z - ch_max[2] * ch_scale), yaw=18.0, scale=ch_scale),
               solid=False, shadow=False, cull=9500.0)

    # --- ZONE B: REAR-WEST HEARTH & REALISTIC FIREWOOD LOUNGE (R6 HearthGrate + FirewoodRack + Ember Bed!) ---
    seat_standing("InteriorFireplace", Q["medieval_fireplace"], *c_xy(-155.0, -276.0), floor_z, yaw=0.0, scale=1.08,
                  solid=True, shadow=True, cull=10000.0)
    seat_standing("HearthGrateR6", P["SM_WH_HearthGrate_R6"], *c_xy(-155.0, -246.0), floor_z + 2.0, yaw=0.0, scale=0.96, cull=4500.0)
    seat_fitted("HearthSidePot", Q["cauldron_iron_side"], *c_xy(-42.0, -258.0), floor_z, yaw=37.0, target_cm=48.0, solid=True, cull=4500.0)
    # Replaces pale yellow-green CARP_LOG_STACK with dark-oak weathered firewood cradle!
    seat_standing("HearthFirewoodRackR6", P["SM_WH_FirewoodRack_R6"], *c_xy(-318.0, -262.0), floor_z, yaw=0.0, scale=0.94, solid=True, cull=5500.0)
    chest_h = seat_standing("InteriorChest", r5.WH_CHEST, *c_xy(-342.0, -152.0), floor_z, yaw=92.0, scale=0.92, solid=True, shadow=False, cull=6000.0)
    seat_fitted("ChestTopScroll", Q["medieval_scrolls"], *c_xy(-342.0, -154.0), floor_z + chest_h - 1.0, yaw=32.0, target_cm=26.0, cull=3200.0)
    seat_fitted("HearthBones", Q["animal_bones_set"], *c_xy(-92.0, -198.0), floor_z, yaw=68.0, target_cm=34.0, cull=3200.0, extra_tags=WILD)
    seat_fitted("WitchStaff", r5.WITCH_STAFF, *c_xy(-112.0, 290.0), floor_z, yaw=23.0, target_cm=166.0, pitch=10.0, roll=-6.0, cull=4000.0, extra_tags=WILD)

    # --- ZONE C: EAST APOTHECARY STUDY DESK & DISPENSARY CABINET (100% R6 Muted Weathered Props!) ---
    tbl_x, tbl_y = c_xy(256.0, 12.0)
    tbl_h = seat_standing("ApothecaryTable", Q["medieval_table"], tbl_x, tbl_y, floor_z, yaw=88.0, scale=1.0,
                          solid=True, shadow=True, cull=8000.0)
    tbl_top = floor_z + tbl_h - 1.0

    # Desk: ZERO neon crystals, ZERO pure-white manual, ZERO candy-red bottles, ZERO cartoon mushrooms!
    seat_standing("DeskOpenHerbarium", P["SM_WH_OpenHerbarium_R6"], tbl_x - 10.0, tbl_y + 18.0, tbl_top, yaw=-84.0, scale=0.94, cull=3800.0)
    seat_standing("DeskHerbTray",      P["SM_WH_HerbTray_R6"],      tbl_x + 12.0, tbl_y - 22.0, tbl_top, yaw=96.0,  scale=0.92, cull=3800.0)
    seat_standing("DeskMineralBox",    P["SM_WH_MineralBox_R6"],    tbl_x + 15.0, tbl_y + 52.0, tbl_top, yaw=-78.0, scale=0.90, cull=3800.0)
    seat_standing("DeskMortarScale",   P["SM_WH_MortarScale_R6"],   tbl_x + 16.0, tbl_y + 16.0, tbl_top, yaw=-92.0, scale=0.86, cull=3800.0)
    seat_standing("DeskGrimoireStack", P["SM_WH_GrimoireStack_R6"], tbl_x - 20.0, tbl_y - 34.0, tbl_top, yaw=18.0,  scale=0.88, cull=3800.0)
    seat_standing("DeskFlaskSetA",     P["SM_WH_ApothecaryFlaskSetA_R6"], tbl_x - 14.0, tbl_y + 62.0, tbl_top, yaw=24.0, scale=0.88, cull=3800.0)
    seat_standing("DeskPewterBowls",   P["SM_WH_PewterBowlSet_R6"], tbl_x - 15.0, tbl_y - 62.0, tbl_top, yaw=32.0,  scale=0.84, cull=3600.0)
    seat_fitted("DeskCerBottles", Q["ceramic_bottles_pack"], tbl_x + 22.0, tbl_y - 60.0, tbl_top, yaw=47.0, target_cm=22.0)
    seat_fitted("DeskScrolls",    Q["medieval_scrolls"],     tbl_x - 20.0, tbl_y - 10.0, tbl_top, yaw=33.0, target_cm=27.0)
    desk_wick_pt = seat_candlestick("DeskCandlestickA", tbl_x - 26.0, tbl_y + 46.0, tbl_top, yaw=22.0, scale=0.92, cull=3600.0)
    seat_standing("DeskCandlestickB", P["SM_WH_Candlestick_R6"], tbl_x + 24.0, tbl_y - 4.0,  tbl_top, yaw=-64.0, scale=0.78, cull=3600.0)
    seat_fitted("TableWitchBottleA", r5.WITCH_BOTTLE, tbl_x - 24.0, tbl_y + 68.0, tbl_top, yaw=27.0, target_cm=20.0, extra_tags=WILD)

    mt_min, mt_max = sm_bounds(Q["medieval_table"])
    mt_half_x = 0.5 * (mt_max[1] - mt_min[1])
    desk_anchor_x = tbl_x - (mt_half_x + 48.0)
    desk_anchor_y = tbl_y + 6.0
    seat_standing("TableStool", r5.SMITH_STOOL, *c_xy(342.0, -148.0), floor_z, yaw=38.0, scale=1.0,
                  solid=True, cull=4500.0, override_mats=oak_stool_ov)
    seat_standing("CornerBrokenStool", r5.TAVERN_BROKEN_STOOL, *c_xy(335.0, -252.0), floor_z, yaw=-134.0, scale=0.92, cull=3800.0, extra_tags=WILD)

    # Tall Carved Normandy Apothecary Dispensary Cabinet (100% R6 Muted Normandy Clutter!)
    sh_x, sh_y = c_xy(175.0, -286.0)
    seat_standing("ApothecaryShelf", A["SM_WitchHut_Shelf_R5"], sh_x, sh_y, floor_z, yaw=0.0, scale=1.0,
                  solid=True, shadow=True, cull=8000.0)

    def sh_pt(dx, dy):
        return (sh_x + dx, sh_y + dy)

    # Shelf Tier 1 (Z = 66) — Wicker basket, aged stoneware jar, smoked flasks & Normandy ash-umber jug!
    seat_fitted("ShelfR1Basket", Q["old_wicker_basket"], *sh_pt(-54.0, 2.0), floor_z + 66.0, yaw=24.0, target_cm=32.0)
    seat_fitted("ShelfR1Jar",    Q["old_ceramic_jar"],   *sh_pt(-14.0, -2.0), floor_z + 66.0, yaw=110.0, target_cm=31.0)
    seat_standing("ShelfR1Flasks", P["SM_WH_ApothecaryFlaskSetB_R6"], *sh_pt(18.0, 2.0), floor_z + 66.0, yaw=-18.0, scale=0.92, cull=3600.0)
    seat_standing("ShelfR1Jug",    P["SM_WH_StonewareJug_R6"],        *sh_pt(54.0, 1.0), floor_z + 66.0, yaw=-125.0, scale=0.96, cull=3800.0)
    # Shelf Tier 2 (Z = 108) — Mineral specimen tray, pewter/walnut bowls, smoked flask trio & chamberstick!
    seat_standing("ShelfR2Mineral", P["SM_WH_MineralBox_R6"],          *sh_pt(-50.0, 1.0), floor_z + 108.0, yaw=6.0,   scale=0.92, cull=3600.0)
    seat_standing("ShelfR2Bowls",   P["SM_WH_PewterBowlSet_R6"],       *sh_pt(-10.0, 2.0), floor_z + 108.0, yaw=14.0,  scale=0.88, cull=3600.0)
    seat_standing("ShelfR2Flasks",  P["SM_WH_ApothecaryFlaskSetA_R6"], *sh_pt(28.0, 1.0),  floor_z + 108.0, yaw=-12.0, scale=0.88, cull=3600.0)
    seat_standing("ShelfR2Candle",  P["SM_WH_Candlestick_R6"],         *sh_pt(60.0, 3.0),  floor_z + 108.0, yaw=-25.0, scale=0.82, cull=3600.0)
    # Shelf Tier 3 (Z = 148) — Worn antique leather grimoire row, stacked field-journals, scrolls & flasks!
    seat_standing("ShelfR3Books",   P["SM_WH_GrimoireRow_R6"],         *sh_pt(-44.0, 1.0), floor_z + 148.0, yaw=180.0, scale=0.94, cull=3800.0)
    seat_standing("ShelfR3Stack",   P["SM_WH_GrimoireStack_R6"],       *sh_pt(2.0, 1.0),   floor_z + 148.0, yaw=-8.0,  scale=0.92, cull=3800.0)
    seat_fitted("ShelfR3Scroll",    Q["medieval_scrolls"],             *sh_pt(34.0, 2.0),  floor_z + 148.0, yaw=14.0,  target_cm=24.0)
    seat_standing("ShelfR3Flasks",  P["SM_WH_ApothecaryFlaskSetB_R6"], *sh_pt(58.0, 0.0),  floor_z + 148.0, yaw=15.0,  scale=0.82, cull=3600.0)
    # Shelf Tier 4 (Z = 184) — Wild skull / Occupied mortar & brass scale, scrolls & small stoneware jug!
    seat_fitted("ShelfSkull",       Q["horned_animal_skull"],          *sh_pt(-44.0, 4.0), floor_z + 184.0, yaw=-24.0, target_cm=28.0, extra_tags=WILD)
    seat_standing("ShelfR4Mortar",  P["SM_WH_MortarScale_R6"],         *sh_pt(-42.0, 2.0), floor_z + 184.0, yaw=8.0,   scale=0.86, cull=3600.0, extra_tags=OCC)
    seat_fitted("ShelfR4Scroll",    Q["medieval_scrolls"],             *sh_pt(6.0, 2.0),   floor_z + 184.0, yaw=-22.0, target_cm=24.0)
    seat_standing("ShelfR4Jug",     P["SM_WH_StonewareJug_R6"],        *sh_pt(48.0, 2.0),  floor_z + 184.0, yaw=38.0,  scale=0.78, cull=3600.0)

    # --- ZONE D: ENTRY CORNERS, WINDOW SILLS & OVERHEAD LOFT ---
    seat_standing("InteriorBarrel", r5.WH_BARREL, *c_xy(132.0, 274.0), floor_z, yaw=27.0, scale=0.92, solid=True, cull=5500.0)
    seat_standing("InteriorSack",   r5.WH_SACK_BURLAP, *c_xy(186.0, 278.0), floor_z, yaw=-41.0, scale=0.86, solid=False, cull=4500.0)
    seat_fitted("InteriorBasket",   Q["old_wicker_basket"], *c_xy(-138.0, 276.0), floor_z, yaw=47.0, target_cm=48.0, solid=True, cull=4200.0)
    seat_fitted("BasketShroom",     Q["bolete_mushrooms"], *c_xy(-140.0, 274.0), floor_z + 22.0, yaw=28.0, target_cm=22.0, cull=3200.0)
    loft_z = cot_z + 295.0
    seat_standing("LoftCrateA", r5.WH_CRATE_A, *c_xy(120.0, -245.0), loft_z, yaw=12.0, scale=0.82, cull=6500.0)
    seat_standing("LoftCrateB", r5.WH_CRATE_A, *c_xy(215.0, -250.0), loft_z, yaw=-16.0, scale=0.76, cull=6500.0)
    seat_standing("LoftSack",   r5.WH_SACK_JUTE, *c_xy(295.0, -240.0), loft_z, yaw=34.0, scale=0.85, cull=6000.0)
    seat_fitted("LoftBasket",   Q["old_wicker_basket"], *c_xy(168.0, -205.0), loft_z, yaw=-24.0, target_cm=44.0, cull=5500.0)

    # Interior Window Sills (exact IntSill top Z = cot_z + 140.9 cm, centered cleanly inside the 15 cm oak sill!)
    seat_standing("WinPotW0",    P["SM_WH_WindowHerbPot_R6"],       *c_xy(-395.5, -172.0), cot_z + 140.9, yaw=28.0,  scale=0.84, cull=3400.0)
    seat_standing("WinCandleE0", P["SM_WH_Candlestick_R6"],         *c_xy(395.5, -152.0),  cot_z + 140.9, yaw=20.0,  scale=0.80, cull=3200.0)
    seat_standing("WinFlaskE1",  P["SM_WH_ApothecaryFlaskSetB_R6"], *c_xy(395.5, 128.0),   cot_z + 140.9, yaw=-90.0, scale=0.70, cull=3200.0)
    seat_standing("WinPotFL",    P["SM_WH_WindowHerbPot_R6"],       *c_xy(-238.0, 315.5),  cot_z + 140.9, yaw=52.0,  scale=0.76, cull=3200.0)
    seat_standing("WinCandleFR", P["SM_WH_Candlestick_R6"],         *c_xy(238.0, 315.5),   cot_z + 140.9, yaw=40.0,  scale=0.78, cull=3200.0)

    # --- PORCH & EXTERIOR COTTAGE DRESSING ---
    lp_min, lp_max = sm_bounds(Q["hanging_iron_lamp"])
    lamp_h = lp_max[2] - lp_min[2]
    porch_lamp_xy = c_xy(96.0, 562.0)
    porch_lamp_z = cot_z + 254.0 - lamp_h
    seat_standing("PorchHangingLamp", Q["hanging_iron_lamp"], porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z, yaw=18.0, scale=1.0, cull=7500.0)
    crate_h = seat_standing("PorchCrate", r5.WH_CRATE_A, *c_xy(-228.0, 412.0), porch_z, yaw=18.0, scale=0.88, solid=True, cull=6000.0)
    seat_fitted("PorchCrateJar", Q["old_ceramic_jar"], *c_xy(-232.0, 408.0), porch_z + crate_h, yaw=-34.0, target_cm=32.0, cull=4000.0)
    seat_standing("PorchCrateTankard", r5.TAVERN_TANKARD, *c_xy(-204.0, 424.0), porch_z + crate_h, yaw=52.0, scale=1.0, cull=3200.0)
    seat_standing("PorchBarrel", r5.WH_BARREL, *c_xy(234.0, 404.0), porch_z, yaw=-19.0, scale=0.92, solid=True, cull=6000.0)
    seat_fitted("PorchBasket", Q["old_wicker_basket"], *c_xy(222.0, 466.0), porch_z, yaw=64.0, target_cm=46.0, cull=4500.0)
    seat_standing("PorchSack", r5.WH_SACK_JUTE, *c_xy(-172.0, 462.0), porch_z, yaw=-31.0, scale=0.84, cull=4500.0)
    for hx, hdy, hdz, hyaw, hp in (
        (-218.0, 510.0, 250.0, 14.0, r5.HERB_DRY), (-150.0, 510.0, 246.0, -32.0, r5.HERB_FLOWER),
        ( 156.0, 510.0, 248.0, 22.0, r5.HERB_DRY), ( 228.0, 510.0, 244.0, -48.0, r5.HERB_FLOWER),
    ):
        queue_mesh("PorchHangingHerb", hp, r5.make_tf((*c_xy(hx, hdy), cot_z + hdz), yaw=hyaw), cull=5000.0)
    for dx, dy, dz, iyaw, isc in (
        (-360.0, 344.0, cot_z + 24.0, 0.0, 1.00), (360.0, 344.0, cot_z + 22.0, 180.0, 0.94),
        (-422.0, -24.0, cot_z + 18.0, 90.0, 1.08), (422.0, -40.0, cot_z + 20.0, -90.0, 1.04),
        (-155.0, -405.0, cot_z + 16.0, 180.0, 1.02),
    ):
        seat_standing("QuixelIvy", Q["english_ivy"], *c_xy(dx, dy), dz, yaw=iyaw, scale=isc, cull=9500.0)

    # =========================================================================
    # 2. OUTDOOR CAULDRON HEARTH COMPLEX
    # =========================================================================
    caul_x, caul_y = 350.0, 360.0
    caul_yaw = -20.0
    caul_z = gz_rel(caul_x, caul_y)
    queue_mesh("CauldronRig", A["SM_WitchHut_CauldronRig_R5"], r5.make_tf((caul_x, caul_y, caul_z), yaw=caul_yaw),
               solid=True, shadow=True, cull=24000.0, extra_tags=("WitchHut.Solid",), check_ground=True)
    caul_h = seat_standing("HeroQuixelCauldron", Q["cauldron_iron_hero"], caul_x, caul_y, caul_z + 18.0,
                           yaw=caul_yaw, scale=1.0, solid=False, shadow=True, cull=16000.0)
    queue_mesh("CauldronLiquidWild", A["SM_WitchHut_CauldronLiquid_R5"],
               r5.make_tf((caul_x, caul_y, caul_z + 18.0 + caul_h * 0.74), yaw=0.0, scale=(0.88, 0.88, 1.0)),
               solid=False, shadow=False, cull=14000.0, extra_tags=WILD)
    queue_mesh("CauldronLiquidOccupied", A["SM_WitchHut_CauldronLiquid_R5"],
               r5.make_tf((caul_x, caul_y, caul_z + 18.0 + caul_h * 0.74), yaw=0.0, scale=(0.88, 0.88, 1.0)),
               solid=False, shadow=False, cull=14000.0, extra_tags=OCC, override_mats={0: palette["HerbBrewAmber"]})

    # Outdoor prep bench (all tabletop props transformed strictly into rotated bench-local space -> 0 float, 0 overhang!)
    # SM_TavernPrepBench local geometry: X in [-32.5..+32.5], Y in [-79..+79], wood top Z=88.0, cutting board [-16..16]x[-29..29] Z=91.0,
    # rolling pin Y=-53, spoon X=-17 Y=31..49, bowl (0.8, 60, r=10.3), linen X=+18..+31 Y=-66..-48.
    pb_x, pb_y = 575.0, 160.0
    pb_z = gz_rel(pb_x, pb_y)
    pb_tf, _pb_h = seat_standing_tf("OutdoorPrepBench", r5.TAVERN_PREP, pb_x, pb_y, pb_z, yaw=-72.0, scale=0.96, sink=2.0,
                                    solid=True, shadow=True, cull=10000.0, override_mats=oak_bench_ov, check_ground=True)

    def pb_pt(loc_x: float, loc_y: float, loc_z: float):
        w = u.MathLibrary.transform_location(pb_tf, u.Vector(loc_x, loc_y, loc_z))
        return (float(w.x), float(w.y), float(w.z))

    seat_fitted("PrepPot",     Q["cauldron_iron_side"],            *pb_pt(-8.0, -68.0, 88.0), yaw=25.0,  target_cm=28.0, cull=5500.0)
    seat_standing("PrepPewter", P["SM_WH_PewterBowlSet_R6"],       *pb_pt(-3.0, -10.0, 91.0), yaw=18.0,  scale=0.82,     cull=4000.0)
    seat_standing("PrepFlasks", P["SM_WH_ApothecaryFlaskSetA_R6"], *pb_pt(3.0,  15.0,  91.0), yaw=-35.0, scale=0.84,     cull=4200.0)
    seat_fitted("PrepJar",     Q["old_ceramic_jar"],               *pb_pt(14.0, 42.0,  88.0), yaw=64.0,  target_cm=28.0, cull=4500.0)
    seat_fitted("PrepBottleA", r5.WITCH_BOTTLE,                    *pb_pt(-14.0, 68.0, 88.0), yaw=15.0,  target_cm=20.0, cull=4000.0, extra_tags=WILD)

    seat_standing("OutdoorWaterBarrel", r5.WH_BARREL, 575.0, 298.0, gz_rel(575.0, 298.0), yaw=24.0, scale=0.96, sink=2.0,
                  solid=True, shadow=True, cull=9500.0, check_ground=True)
    seat_standing("ChopStump", r5.LM_CHOP_STUMP, 555.0, 395.0, gz_rel(555.0, 395.0), yaw=32.0, scale=1.0, sink=3.0,
                  solid=True, shadow=True, cull=9500.0, check_ground=True)
    seat_standing("BarkChips", r5.LM_BARK_CHIP, 550.0, 400.0, gz_rel(550.0, 400.0), yaw=15.0, scale=1.05, sink=1.5, cull=4500.0)
    seat_standing("FirewoodStack", P["SM_WH_FirewoodRack_R6"], 545.0, -55.0, gz_rel(545.0, -55.0), yaw=88.0, scale=1.12, sink=2.0,
                  solid=True, shadow=True, cull=12000.0, check_ground=True)
    seat_fitted("BrewBucket", r5.LM_BUCKET, 452.0, 452.0, gz_rel(452.0, 452.0), yaw=42.0, target_cm=42.0, sink=2.0, cull=5500.0, check_ground=True)
    seat_fitted("BrewRope", r5.LM_ROPE, 488.0, 422.0, gz_rel(488.0, 422.0), yaw=12.0, target_cm=44.0, sink=1.5, cull=4500.0, check_ground=True)

    # =========================================================================
    # 3. GROUNDED 24cm ASHLAR RUNESTONE DAIS & FORGED GOTHIC CAGE + R6 SPECIMEN TABLE
    # =========================================================================
    cage_x, cage_y = -315.0, 365.0
    cage_yaw = 18.0
    cage_z = gz_rel(cage_x, cage_y)
    cage_floor_z = cage_z + 24.0
    queue_mesh("CageBase", A["SM_WitchHut_CageBase_R5"], r5.make_tf((cage_x, cage_y, cage_z), yaw=cage_yaw),
               solid=True, shadow=True, cull=28000.0, extra_tags=("WitchHut.Solid",), check_ground=True)
    queue_mesh("CageBarrier", A["SM_WitchHut_CageBarrier_R5"], r5.make_tf((cage_x, cage_y, cage_z), yaw=cage_yaw),
               solid=True, shadow=False, cull=28000.0,
               extra_tags=("WitchHut.CageLocked", "WitchHut.Solid", "WitchHut.Wild"), movable=True)

    for deg_c, rad_c, csc in ((40.0, 212.0, 0.98), (114.0, 212.0, 0.90), (232.0, 210.0, 1.02), (296.0, 212.0, 0.85)):
        ang = math.radians(deg_c)
        seat_standing("RitualCandle", P["SM_WH_Candlestick_R6"], cage_x + rad_c * math.cos(ang), cage_y + rad_c * math.sin(ang),
                      cage_z + 12.0, yaw=deg_c + 24.0, scale=csc, cull=5000.0, extra_tags=WILD)
    seat_standing("CapturedMageChest", r5.WH_CHEST, -545.0, 145.0, gz_rel(-545.0, 145.0), yaw=56.0, scale=0.92, sink=2.0,
                  solid=True, shadow=True, cull=9500.0, extra_tags=WILD, check_ground=True)
    seat_standing("CapturedMageSack", r5.WH_SACK_BURLAP, -585.0, 205.0, gz_rel(-585.0, 205.0), yaw=34.0, scale=0.86, sink=2.0,
                  cull=6000.0, extra_tags=WILD, check_ground=True)
    seat_standing("SpilledGrimoires", P["SM_WH_GrimoireStack_R6"], -488.0, 120.0, gz_rel(-488.0, 120.0), yaw=28.0, scale=0.94, sink=1.0,
                  cull=4200.0, extra_tags=WILD)

    # Clean flat-top Normandy Oak Specimen Table on dais (SM_VillageOakTable 156x70x86 cm -> exact flat tabletop Z=+86 cm,
    # ZERO baked kitchen rolling-pin/bowl clutter, 0.00 cm air gap under all 6 R6 botanical instruments!)
    rad_entry = math.radians(cage_yaw)
    nx_e, ny_e = math.cos(rad_entry), math.sin(rad_entry)
    tx_e, ty_e = -ny_e, nx_e
    st_yaw = cage_yaw + 90.0
    half_dep = 35.0

    st_x, st_y = cage_x - nx_e * 34.0, cage_y - ny_e * 34.0
    st_h = seat_box("OccSpecimenTable", SMITH_TABLE, st_x, st_y, cage_floor_z, (156.0, 70.0, 86.0), yaw=st_yaw,
                    solid=True, shadow=True, cull=12000.0, extra_tags=OCC, override_mats=oak_table_ov)
    st_top = cage_floor_z + st_h

    def st_pt(along_cm: float, depth_cm: float):
        return (st_x + tx_e * along_cm + nx_e * depth_cm, st_y + ty_e * along_cm + ny_e * depth_cm)

    # Occupied Outdoor Specimen Table: 100% R6 weathered Normandy scientific apparatus!
    seat_standing("OccHerbarium",   P["SM_WH_OpenHerbarium_R6"],      *st_pt(-28.0, 6.0),  st_top, yaw=cage_yaw + 90.0, scale=0.92, cull=4800.0, extra_tags=OCC)
    seat_standing("OccHerbTray",    P["SM_WH_HerbTray_R6"],           *st_pt(24.0, 2.0),   st_top, yaw=cage_yaw + 94.0, scale=0.90, cull=4800.0, extra_tags=OCC)
    seat_standing("OccMortarScale", P["SM_WH_MortarScale_R6"],        *st_pt(-6.0, -14.0), st_top, yaw=cage_yaw + 82.0, scale=0.84, cull=4500.0, extra_tags=OCC)
    seat_standing("OccMineralBox",  P["SM_WH_MineralBox_R6"],         *st_pt(56.0, -8.0),  st_top, yaw=cage_yaw + 100., scale=0.88, cull=4500.0, extra_tags=OCC)
    seat_standing("OccFlasks",      P["SM_WH_ApothecaryFlaskSetA_R6"], *st_pt(-58.0, -6.0), st_top, yaw=cage_yaw + 18.0, scale=0.86, cull=4500.0, extra_tags=OCC)
    occ_wick_pt = seat_candlestick("OccCandlestick", *st_pt(58.0, 14.0), st_top, yaw=14.0, scale=0.92, cull=4500.0, extra_tags=OCC)
    seat_standing("OccStool", r5.SMITH_STOOL, *st_pt(-28.0, -(half_dep + 36.0)), cage_floor_z, yaw=cage_yaw + 12.0, scale=1.0,
                  solid=True, cull=6500.0, extra_tags=OCC, override_mats=oak_stool_ov)
    seat_standing("OccStonewareJug", P["SM_WH_StonewareJug_R6"], *st_pt(46.0, -(half_dep + 32.0)), cage_floor_z, yaw=-26.0, scale=1.0,
                  cull=4500.0, extra_tags=OCC)

    spec_anchor_x, spec_anchor_y = st_pt(0.0, half_dep + 46.0)
    spec_anchor_yaw = cage_yaw + 180.0
    dais_out_x, dais_out_y = cage_x + nx_e * 282.0, cage_y + ny_e * 282.0
    dais_in_x, dais_in_y = cage_x + nx_e * 136.0, cage_y + ny_e * 136.0

    # --- NW HERB DRYING YARD ---
    od_x, od_y, od_yaw = -250.0, 735.0, 22.0
    od_z = gz_rel(od_x, od_y)
    seat_standing("OccDryingStand", r5.HERB_STAND, od_x, od_y, od_z, yaw=od_yaw, scale=1.0, sink=2.0,
                  solid=True, shadow=True, cull=9500.0, extra_tags=OCC, override_mats=dark_stand_ov, check_ground=True)
    for off_u, hp, tyaw in ((-36.0, r5.HERB_DRY, 24.0), (-12.0, r5.HERB_FLOWER, 120.0), (14.0, r5.HERB_DRY, -60.0), (38.0, r5.HERB_FLOWER, 38.0)):
        rad_od = math.radians(od_yaw)
        queue_mesh("OccHangingHerb", hp, r5.make_tf((od_x + off_u * math.cos(rad_od), od_y + off_u * math.sin(rad_od), od_z + 160.0), yaw=tyaw),
                   cull=5500.0, extra_tags=OCC)
    seat_standing("OccCrate1", r5.WH_CRATE_A, -378.0, 705.0, gz_rel(-378.0, 705.0), yaw=24.0, scale=0.92, sink=2.0,
                  solid=True, shadow=True, cull=9500.0, extra_tags=OCC, check_ground=True)
    seat_standing("OccCrate2", r5.WH_CRATE_A, -334.0, 782.0, gz_rel(-334.0, 782.0), yaw=-18.0, scale=0.84, sink=2.0,
                  solid=False, cull=8500.0, extra_tags=OCC, check_ground=True)
    seat_standing("OccSack1", r5.WH_SACK_JUTE, -365.0, 650.0, gz_rel(-365.0, 650.0), yaw=18.0, scale=0.90, sink=2.0,
                  cull=6500.0, extra_tags=OCC, check_ground=True)

    # =========================================================================
    # 4. PERIMETER FENCES, FIXED GATEPOSTS (SCALEIRON BAND + MI_StaffLampWick!) & TOTEMS
    # =========================================================================
    gate_lantern_lights = []
    for gname, gx, gy, gyaw in (("GatePostW", -135.0, 875.0, 0.0), ("GatePostE", 340.0, 875.0, 180.0)):
        gz = gz_rel(gx, gy)
        queue_mesh(gname, A["SM_WitchHut_GatePost_R5"], r5.make_tf((gx, gy, gz), yaw=gyaw),
                   solid=True, shadow=True, cull=22000.0, extra_tags=("WitchHut.Solid",), check_ground=True)
        rad = math.radians(gyaw)
        hx, hy = gx + 52.0 * math.cos(rad), gy + 52.0 * math.sin(rad)
        bot_z = gz + 206.0 - 32.0
        light_z = add_standalone_wick_lantern(parent, r5.NORM_LANTERN, wick_mat, hx, hy, bot_z, 32.0, gyaw, 12000.0)
        gate_lantern_lights.append((hx, hy, light_z))

    def add_fence_run(run_name: str, pts, broken_indices=()):
        for seg_i, ((ax, ay), (bx, by)) in enumerate(zip(pts, pts[1:])):
            dist = math.hypot(bx - ax, by - ay)
            n_pan = max(1, int(round(dist / 260.0)))
            yaw = math.degrees(math.atan2(by - ay, bx - ax))
            for k in range(n_pan):
                t0, t1 = k / n_pan, (k + 1) / n_pan
                mx = 0.5 * ((ax + (bx - ax) * t0) + (ax + (bx - ax) * t1))
                my = 0.5 * ((ay + (by - ay) * t0) + (ay + (by - ay) * t1))
                sc_x = (dist / n_pan) / 260.0
                mesh_k = A["SM_WitchHut_FenceBroken_R5"] if ((seg_i * 10 + k) in broken_indices) else A["SM_WitchHut_FencePanel_R5"]
                queue_mesh(f"{run_name}_P", mesh_k, r5.make_tf((mx, my, gz_rel(mx, my)), yaw=yaw, scale=(sc_x, 1.0, 1.0)),
                           solid=True, shadow=False, cull=18000.0, check_ground=True)
        ex_p, ey_p = pts[-1]
        queue_mesh(f"{run_name}_End", A["SM_WitchHut_FencePost_R5"], r5.make_tf((ex_p, ey_p, gz_rel(ex_p, ey_p)), yaw=0.0),
                   solid=True, shadow=False, cull=18000.0, check_ground=True)

    add_fence_run("FenceFrontW", [(-165.0, 875.0), (-585.0, 860.0), (-755.0, 660.0)], broken_indices=(1,))
    add_fence_run("FenceWest",   [(-755.0, 660.0), (-775.0, 140.0), (-760.0, -380.0), (-675.0, -860.0)], broken_indices=(2,))
    add_fence_run("FenceRear",   [(-675.0, -860.0), (-150.0, -905.0), (410.0, -890.0), (725.0, -790.0)], broken_indices=(1, 4))
    add_fence_run("FenceEast",   [(725.0, -790.0), (775.0, -260.0), (765.0, 280.0), (710.0, 745.0)], broken_indices=(3,))
    add_fence_run("FenceFrontE", [(710.0, 745.0), (370.0, 875.0)], broken_indices=())

    totem_lantern_lights = []
    for tx, ty, tyaw in ((435.0, 635.0, -145.0), (-455.0, 650.0, -35.0)):
        tz = gz_rel(tx, ty)
        queue_mesh("WitchTotem", A["SM_WitchHut_Totem_R5"], r5.make_tf((tx, ty, tz), yaw=tyaw),
                   solid=True, shadow=True, cull=22000.0, extra_tags=("WitchHut.Solid", "WitchHut.Wild"), check_ground=True)
        rad = math.radians(tyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        seat_fitted("TotemSkull", Q["horned_animal_skull"], tx + ca * 10.0, ty + sa * 10.0, tz + 190.0, yaw=tyaw, target_cm=44.0, cull=9500.0, extra_tags=WILD)
        hx, hy, hz = tx + ca * 52.0 - sa * 5.0, ty + sa * 52.0 + ca * 5.0, tz + 220.0 - lamp_h
        seat_standing("TotemLamp", Q["hanging_iron_lamp"], hx, hy, hz, yaw=tyaw, scale=0.95, cull=11000.0, extra_tags=WILD)
        totem_lantern_lights.append((hx, hy, hz + lamp_h * 0.42))
        queue_mesh("TotemHerb", r5.HERB_DRY, r5.make_tf((tx - ca * 42.0, ty - sa * 42.0, tz + 178.0), yaw=tyaw + 90.0), cull=6500.0, extra_tags=WILD)

    seat_standing("DeadTreeA", r5.NORM_DEAD_TREE_A, -660.0, -140.0, gz_rel(-660.0, -140.0), yaw=28.0, scale=0.86, sink=26.0, solid=True, shadow=True, cull=32000.0)
    seat_standing("DeadTreeB", r5.NORM_DEAD_TREE_B,  675.0,  220.0, gz_rel( 675.0,  220.0), yaw=-112.0, scale=0.82, sink=24.0, solid=True, shadow=True, cull=32000.0)
    for sx, sy, syaw, ssc in ((-610.0, 520.0, 24.0, 1.02), (630.0, 520.0, -68.0, 0.94), (-580.0, -680.0, 142.0, 1.08), (585.0, -640.0, 52.0, 0.95)):
        seat_standing("MossyStump", Q["mossy_tree_stump"], sx, sy, gz_rel(sx, sy), yaw=syaw, scale=ssc, sink=10.0, solid=True, shadow=True, cull=16000.0)
    for bpath, bx, by, byaw, bsc, bsink in (
        (r5.RL_BOULDER_A, -445.0, -120.0,  24.0, 0.95, 22.0), (r5.RL_BOULDER_B,  445.0, -125.0, -58.0, 0.92, 20.0),
        (r5.RL_BOULDER_A, -448.0, -640.0, 132.0, 1.05, 24.0), (r5.RL_BOULDER_B,  445.0, -660.0, -95.0, 1.02, 22.0),
        (r5.RL_SHELF_ROCK, -260.0, -795.0,  18.0, 1.00, 20.0), (r5.RL_BOULDER_A,  195.0, -790.0, -45.0, 0.96, 20.0),
        (r5.RL_BOULDER_B, -680.0,  495.0,  45.0, 1.05, 22.0), (r5.RL_BOULDER_A,  685.0,  580.0, -24.0, 1.02, 20.0),
        (r5.RL_BOULDER_B, -210.0,  850.0,  12.0, 0.82, 18.0), (r5.RL_BOULDER_A,  415.0,  845.0, -38.0, 0.85, 18.0),
    ):
        seat_standing("WallRootBoulder", bpath, bx, by, gz_rel(bx, by), yaw=byaw, scale=bsc, sink=bsink, solid=True, shadow=False, cull=20000.0)
    for lpath, lx, ly, lyaw, lsc, lsink in (
        (r5.RL_MOSSY_LOG, -595.0, 740.0, 34.0, 1.00, 10.0), (r5.RL_DRIFTWOOD_A, 610.0, 665.0, -48.0, 0.95, 8.0),
        (r5.ECO_NURSE_LOG, -645.0, -480.0, 62.0, 0.90, 12.0), (r5.RL_DRIFTWOOD_A, 595.0, -510.0, 18.0, 0.92, 8.0),
    ):
        seat_standing("MossyLog", lpath, lx, ly, gz_rel(lx, ly), yaw=lyaw, scale=lsc, sink=lsink, solid=False, cull=15000.0)

    rng = random.Random(20261130)
    for ci, (cx_s, cy_s) in enumerate((
        (-155, 160), (155, 165), (-265, 105), (265, 108), (-435, -365), (435, -385),
        (-438, -560), (438, -540), (-190, 865), (395, 862), (240, 445), (-490, 465),
    )):
        seat_fitted("WallRootCobble", r5.RL_COBBLE_A if (ci % 2 == 0) else r5.RL_COBBLE_B, cx_s, cy_s, gz_rel(cx_s, cy_s),
                    yaw=rng.uniform(0, 360), target_cm=rng.uniform(28.0, 42.0), sink=4.0, cull=6500.0)
    ferns = (r5.RL_FERN_A, r5.RL_FERN_B, r5.RL_FERN_C)
    for fi, (fx, fy) in enumerate((
        (-442, -260), (-446, -455), (-440, -690), (-340, -792), (-30, -796), (260, -790), (442, -610), (444, -290),
        (-345, 96), (345, 96), (-165, 195), (165, 195), (-690, 260), (-695, 520), (-545, 795), (-240, 845),
        (435, 835), (665, 675), (710, 390), (715, 60), (695, -240), (655, -620), (-625, -730), (-690, -240),
    )):
        seat_standing("WallRootFern", ferns[fi % 3], fx + rng.uniform(-14, 14), fy + rng.uniform(-14, 14), gz_rel(fx, fy),
                      yaw=rng.uniform(0, 360), scale=rng.uniform(0.85, 1.25), sink=3.0, cull=8500.0)
    for mx, my in (
        (-444, -195), (444, -210), (-442, -595), (442, -575), (-585, 490), (605, 485),
        (-185, 845), (385, 845), (-350, 110), (350, 110), (520, -10), (-560, -640),
    ):
        seat_fitted("BoleteShroom", Q["bolete_mushrooms"], mx, my, gz_rel(mx, my),
                    yaw=rng.uniform(0, 360), target_cm=rng.uniform(22.0, 32.0), sink=2.0, cull=4800.0)

    # =========================================================================
    # 5. COMMIT COMPONENTS, UNIFIED VILLAGE LIGHTING & REALISTIC ORANGE FIRE VFX
    # =========================================================================
    def commit_groups(target_parent, batch_groups):
        h_cnt, s_cnt, i_cnt = 0, 0, 0
        for (mpath, solid, shadow, cull, extra_tags, movable, _mat_key), entries in batch_groups.items():
            sm = get_sm(mpath)
            tfs = [e[0] for e in entries]
            ov_mats = entries[0][1] or {}
            slots = [s.material_interface for s in sm.get_editor_property("static_materials")]
            for k, v in ov_mats.items():
                if 0 <= k < len(slots):
                    slots[k] = v
            ism_ok = (not movable) and len(tfs) > 1 and bool(slots) and all(
                m is not None and bool(m.get_base_material().get_editor_property("used_with_instanced_static_meshes"))
                for m in slots
            )
            tags = list(extra_tags)
            if solid and "WitchHut.Solid" not in tags:
                tags.append("WitchHut.Solid")
            is_occ_only = ("WitchHut.Occupied" in tags) and ("WitchHut.Wild" not in tags)

            def apply_common(c):
                c.set_static_mesh(sm)
                for k, v in ov_mats.items():
                    c.set_material(k, v)
                c.set_cast_shadow(shadow)
                c.set_editor_property("receives_decals", False)
                c.set_editor_property("generate_overlap_events", False)
                c.set_editor_property("ld_max_draw_distance", float(cull))
                if solid and not is_occ_only:
                    c.set_collision_profile_name("BlockAll")
                    c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
                else:
                    c.set_collision_profile_name("NoCollision")
                    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
                if is_occ_only:
                    c.set_visibility(False)
                    c.set_hidden_in_game(True)
                c.component_tags = tags

            if ism_ok:
                c = add_sub_to(target_parent, u.HierarchicalInstancedStaticMeshComponent)
                c.set_mobility(u.ComponentMobility.STATIC)
                c.set_relative_transform(r5.make_tf((0.0, 0.0, 0.0)), False, True)
                c.set_editor_property("instance_end_cull_distance", int(cull))
                apply_common(c)
                c.clear_instances()
                c.add_instances(tfs, False, False, False)
                h_cnt += 1
                i_cnt += len(tfs)
            else:
                for tf in tfs:
                    c = add_sub_to(target_parent, u.StaticMeshComponent)
                    c.set_mobility(u.ComponentMobility.MOVABLE if movable else u.ComponentMobility.STATIC)
                    c.set_relative_transform(tf, False, True)
                    apply_common(c)
                    s_cnt += 1
                    i_cnt += 1
        return h_cnt, s_cnt, i_cnt

    hism_count, smc_count, total_instances = commit_groups(parent, groups)

    def add_micro_candle_flame(p_h, lx, ly, lz, w=3.2, h=4.8, cull=2400.0, tags=()):
        """Exposure-calibrated M_StaffTorchCard micro-flame strictly for open candlestick wicks (NEVER inside lantern glass!)."""
        card = add_sub_to(p_h, u.MaterialBillboardComponent)
        card.set_mobility(u.ComponentMobility.STATIC)
        card.set_relative_location(u.Vector(lx, ly, lz), False, True)
        card.add_element(micro_flame_mat, None, False, w, h, None)
        card.set_cast_shadow(False)
        card.set_collision_profile_name("NoCollision")
        card.set_editor_property("ld_max_draw_distance", cull)
        if tags:
            card.component_tags = list(tags)
        if "WitchHut.Occupied" in tags and "WitchHut.Wild" not in tags:
            card.set_visibility(False)
            card.set_hidden_in_game(True)

    def add_calibrated_light(p_h, lx, ly, lz, level: float, radius: float, max_dist: float,
                             rgb=None, tags=()):
        """Author PointLight using UVillageInteriorLighting::Configure + semantic WitchHut.Light.* tag."""
        li = add_sub_to(p_h, u.PointLightComponent)
        li.set_mobility(u.ComponentMobility.MOVABLE)
        li.set_relative_location(u.Vector(lx, ly, lz), False, True)
        u.VillageInteriorLighting.configure(li, float(level))
        if rgb is not None:
            li.set_use_temperature(False)
            li.set_light_color(u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        li.set_attenuation_radius(float(radius))
        li.set_cast_shadows(False)
        li.set_editor_property("max_draw_distance", float(max_dist))
        li.set_editor_property("max_distance_fade_range", 600.0)
        if tags:
            li.component_tags = list(tags)
        if "WitchHut.Occupied" in tags and "WitchHut.Wild" not in tags:
            li.set_visibility(False)
            li.set_hidden_in_game(True)
        return li

    def add_vfx_to(p_h, asset_path, lx, ly, lz, scale=1.0, tags=()):
        ns = u.load_asset(asset_path)
        if not ns:
            return
        nc = add_sub_to(p_h, u.NiagaraComponent)
        nc.set_mobility(u.ComponentMobility.MOVABLE)
        nc.set_relative_transform(r5.make_tf((lx, ly, lz), scale=scale), False, True)
        nc.set_asset(ns)
        is_occ = "WitchHut.Occupied" in tags and "WitchHut.Wild" not in tags
        nc.set_editor_property("auto_activate", not is_occ)
        if is_occ:
            nc.set_visibility(False)
            nc.set_hidden_in_game(True)
        if tags:
            nc.component_tags = list(tags)

    # --- A) INDOOR FIREPLACE: Real glowing M_StaffHearthEmber coal bed + vivid warm orange NS_CampfireRealisticFlame! ---
    # (ZERO white-smoke-bloated NS_StaffHearthFire, ZERO blinding M_HerbalistTorchFlame billboard!)
    add_ember_bed(parent, ember_mat, *c_xy(-155.0, -246.0), floor_z + 11.0, (0.48, 0.34, 0.13), cull=3600.0)
    add_vfx_to(parent, r5.VFX_CAMPFIRE, *c_xy(-155.0, -246.0), floor_z + 15.5, scale=0.72,
               tags=("VillageShop.HearthFire",))
    add_calibrated_light(parent, *c_xy(-155.0, -225.0), floor_z + 48.0, 0.84, 780.0, 2600.0,
                         rgb=(1.0, 0.54, 0.20), tags=("WitchHut.Light.Hearth",))
    add_vfx_to(parent, r5.VFX_CHIMNEY_SMOKE, *c_xy(-166.0, -374.0), cot_z + 725.0, scale=0.85)

    # --- B) INDOOR CHANDELIER & CANDLESTICK MICRO-FLAMES ---
    add_calibrated_light(parent, *c_xy(0.0, -10.0), cot_z + 245.0, 0.94, 1020.0, 2600.0,
                         rgb=None, tags=("WitchHut.Light.Chandelier",))
    add_micro_candle_flame(parent, desk_wick_pt[0], desk_wick_pt[1], desk_wick_pt[2] + 1.8, w=3.2, h=4.8)
    add_micro_candle_flame(parent, bed_wick_pt[0], bed_wick_pt[1], bed_wick_pt[2] + 1.6, w=2.8, h=4.4)

    # --- C) PORCH & ENTRANCE TWIN GATEPOST LANTERNS (Exact LumberMill-R49 Zero-Glare MI_StaffLampWick!) ---
    # Porch open iron cage lamp gets calibrated M_StaffTorchCard micro-flame + soft sconce light:
    add_micro_candle_flame(parent, porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.42, w=6.5, h=8.0, cull=4200.0)
    add_calibrated_light(parent, porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.36, 0.62, 1050.0, 4200.0,
                         rgb=None, tags=("WitchHut.Light.Porch",))
    # GatePost lanterns use MI_StaffLampWick glass -> ZERO white flame billboard inside glass!
    for lx, ly, lz in gate_lantern_lights:
        add_calibrated_light(parent, lx, ly, lz, 0.56, 1620.0, 6800.0, rgb=None, tags=("WitchHut.Light.GatePost",))

    # --- D) OUTDOOR CAULDRON FIRE (M_StaffHearthEmber + NS_CampfireRealisticFlame, ZERO white flame card!) ---
    add_ember_bed(parent, ember_mat, caul_x, caul_y, caul_z + 14.5, (0.52, 0.52, 0.16), cull=5200.0)
    add_vfx_to(parent, r5.VFX_CAMPFIRE, caul_x, caul_y, caul_z + 15.0, scale=0.72,
               tags=("VillageShop.HearthFire",))
    add_calibrated_light(parent, caul_x, caul_y, caul_z + 24.0, 0.84, 980.0, 4400.0,
                         rgb=(1.0, 0.52, 0.18), tags=("WitchHut.Light.CauldronFire",))
    add_vfx_to(parent, r5.VFX_POISON_GAS, caul_x, caul_y, caul_z + 18.0 + caul_h * 0.78, scale=0.44, tags=WILD)
    add_calibrated_light(parent, caul_x, caul_y, caul_z + 18.0 + caul_h + 22.0, 0.74, 940.0, 4400.0,
                         rgb=(0.24, 0.86, 0.42), tags=("WitchHut.Wild", "WitchHut.Light.CauldronBrew"))
    add_calibrated_light(parent, cage_x, cage_y, cage_floor_z + 145.0, 0.80, 1080.0, 5000.0,
                         rgb=(0.24, 0.82, 0.62), tags=("WitchHut.CageLocked", "WitchHut.Wild"))
    for lx, ly, lz in totem_lantern_lights:
        add_micro_candle_flame(parent, lx, ly, lz, w=6.0, h=7.5, cull=4800.0, tags=WILD)
        add_calibrated_light(parent, lx, ly, lz - 4.0, 0.55, 1450.0, 5000.0,
                             rgb=(0.94, 0.82, 0.44), tags=("WitchHut.Wild", "WitchHut.Light.Totem"))
    add_vfx_to(parent, r5.VFX_GROUND_MIST, 20.0, 320.0, gz_rel(20.0, 320.0) + 12.0, scale=1.05, tags=WILD)

    # Occupied brew warm glow + gentle simmering steam (scale 0.24 -> 0.11) + specimen candlestick micro-flame!
    add_calibrated_light(parent, caul_x, caul_y, caul_z + 18.0 + caul_h + 22.0, 0.64, 800.0, 4400.0,
                         rgb=(1.0, 0.66, 0.24), tags=("WitchHut.Occupied", "WitchHut.Light.CauldronBrew"))
    add_vfx_to(parent, r5.VFX_CHIMNEY_SMOKE, caul_x, caul_y, caul_z + 18.0 + caul_h * 0.90, scale=0.11, tags=OCC)
    add_micro_candle_flame(parent, occ_wick_pt[0], occ_wick_pt[1], occ_wick_pt[2] + 1.8, w=3.2, h=4.8, cull=3200.0, tags=OCC)
    add_calibrated_light(parent, st_x, st_y, st_top + 65.0, 0.56, 940.0, 4000.0,
                         rgb=None, tags=("WitchHut.Occupied", "WitchHut.Light.Specimen"))

    # =========================================================================
    # 6. C++ QUEST & RESEARCHER ANCHORS (100% Preserved!)
    # =========================================================================
    def add_anchor(tag_name: str, lx: float, ly: float, yaw: float, rel_z: float):
        sc = add_sub(u.SceneComponent)
        sc.set_mobility(u.ComponentMobility.STATIC)
        sc.set_relative_transform(r5.make_tf((lx, ly, rel_z), yaw=yaw), False, True)
        sc.component_tags = [tag_name]
        return (lx, ly, rel_z, yaw)

    add_anchor("WitchHut.MageCaptive",       cage_x - 45.0, cage_y - 16.0,  22.0, cage_floor_z)
    add_anchor("WitchHut.ApprenticeCaptive", cage_x + 45.0, cage_y + 16.0, -12.0, cage_floor_z)
    add_anchor("WitchHut.BossSpawn",          68.0, 345.0,  82.0, gz_rel(68.0, 345.0))
    add_anchor("WitchHut.DogSpawn0",         215.0, 585.0,  75.0, gz_rel(215.0, 585.0))
    add_anchor("WitchHut.DogSpawn1",         -95.0, 620.0, 105.0, gz_rel(-95.0, 620.0))

    caul_ang = math.radians(186.0)
    caul_ax, caul_ay = caul_x + 136.0 * math.cos(caul_ang), caul_y + 136.0 * math.sin(caul_ang)

    rad_od = math.radians(od_yaw)
    od_nx, od_ny = math.sin(rad_od), -math.cos(rad_od)
    hs_min, hs_max = sm_bounds(r5.HERB_STAND)
    hs_rot = u.Transform(rotation=u.Rotator(pitch=0.0, yaw=float(od_yaw), roll=0.0))
    hs_cs = [u.MathLibrary.transform_location(hs_rot, u.Vector(x, y, 0.0)) for x in (hs_min[0], hs_max[0]) for y in (hs_min[1], hs_max[1])]
    hs_half_n = 0.5 * (max(c.x * od_nx + c.y * od_ny for c in hs_cs) - min(c.x * od_nx + c.y * od_ny for c in hs_cs))
    rack_dist = hs_half_n + 46.0
    rack_ax, rack_ay = od_x + rack_dist * od_nx, od_y + rack_dist * od_ny
    rack_yaw = od_yaw + 90.0

    anchors = {
        "ResearcherCauldron":      add_anchor("WitchHut.ResearcherCauldron",      caul_ax,       caul_ay,       6.0,             gz_rel(caul_ax, caul_ay)),
        "ResearcherSpecimenTable": add_anchor("WitchHut.ResearcherSpecimenTable", spec_anchor_x, spec_anchor_y, spec_anchor_yaw, cage_floor_z),
        "ResearcherInteriorDesk":  add_anchor("WitchHut.ResearcherInteriorDesk",  desk_anchor_x, desk_anchor_y, -2.0,            floor_z),
        "ResearcherHerbRack":      add_anchor("WitchHut.ResearcherHerbRack",      rack_ax,       rack_ay,       rack_yaw,        gz_rel(rack_ax, rack_ay)),
        "ResearcherPorch":         add_anchor("WitchHut.ResearcherPorch",         80.0,          620.0,         78.0,            gz_rel(80.0, 620.0)),
        "ResearcherDaisEntryOut":  add_anchor("WitchHut.ResearcherDaisEntryOut",  dais_out_x,    dais_out_y,    cage_yaw + 180., gz_rel(dais_out_x, dais_out_y)),
        "ResearcherDaisEntryIn":   add_anchor("WitchHut.ResearcherDaisEntryIn",   dais_in_x,     dais_in_y,     cage_yaw + 180., cage_floor_z),
    }

    # =========================================================================
    # 7. CLEAN LANTERN-ONLY FOOTPATH ACTOR (ALL 6 LANTERNS = MI_StaffLampWick SMC!)
    # =========================================================================
    fp_origin_x, fp_origin_y = r5.FOOTPATH_KNOTS[0]
    fp_origin_z = gz_cm(fp_origin_x, fp_origin_y)
    fp_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(fp_origin_x, fp_origin_y, fp_origin_z), u.Rotator(0.0, 0.0, 0.0))
    fp_actor.set_actor_label("WitchHut_OutpostFootpath")
    fp_actor.tags = ["WitchHut.OutpostFootpath", "WitchHut.R5", "WitchHut.R6"]
    if not fp_actor.root_component:
        fp_rp = subs.k2_gather_subobject_data_for_instance(fp_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=fp_rp, new_class=u.SceneComponent))
    fp_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    fp_actor.set_actor_transform(r5.make_tf((fp_origin_x, fp_origin_y, fp_origin_z)), False, True)
    fp_parent = subs.k2_gather_subobject_data_for_instance(fp_actor)[0]

    fp_groups = defaultdict(list)
    lantern_count = 0
    for site in t_rec["lantern_sites"]:
        wx, wy = float(site["x_cm"]), float(site["y_cm"])
        wz = gz_cm(wx, wy)
        lx, ly, lz = wx - fp_origin_x, wy - fp_origin_y, wz - fp_origin_z
        yaw = float(site["yaw_deg"])
        p_bmin, _ = sm_bounds(r5.YARD_LAMP_POST)
        tf_post = r5.make_tf((lx, ly, lz - p_bmin[2] - 8.0), yaw=yaw, scale=1.0)
        fp_groups[(r5.YARD_LAMP_POST, True, True, 18000, OCC, False, "")].append((tf_post, None))
        rad = math.radians(yaw)
        hx, hy = lx + 36.0 * math.cos(rad), ly + 36.0 * math.sin(rad)
        bot_z = lz - 8.0 + 232.0 - 32.0
        # Standalone SMC with MI_StaffLampWick -> ZERO raw white MI_Lantern_00A, ZERO extra white flame card!
        light_z = add_standalone_wick_lantern(fp_parent, r5.NORM_LANTERN, wick_mat, hx, hy, bot_z, 32.0, yaw, 12000.0, tags=OCC)
        add_calibrated_light(fp_parent, hx, hy, light_z, 0.66, 1950.0, 7600.0, rgb=None, tags=OCC)
        lantern_count += 1
    commit_groups(fp_parent, fp_groups)

    # =========================================================================
    # 8. AUTOMATED AUDITS (ZERO CARTOON PROPS, ZERO FLOATING, ZERO CLIPPING!)
    # =========================================================================
    forbidden_substrings = (
        "PotionWorkbench", "PotionTiersV1", "SM_TavernPitcher", "SM_TavernDish",
        "SM_HerbalistWindowPot", "SM_HerbalistSieve", "SM_MagicBook_", "M_HerbalistTorchFlame",
        "NS_StaffHearthFire", "MI_Lantern_00A",
    )
    forbidden_hits = []
    wick_lantern_count = 0
    for tgt_act in (actor, fp_actor):
        for comp in tgt_act.get_components_by_class(u.ActorComponent):
            if isinstance(comp, u.StaticMeshComponent) and comp.static_mesh:
                mp = comp.static_mesh.get_path_name()
                for fb in forbidden_substrings:
                    if fb in mp:
                        forbidden_hits.append(f"{comp.get_name()}:{mp}")
                if "SM_Props_Lantern_02A" in mp:
                    m0 = comp.get_material(0)
                    if isinstance(comp, u.InstancedStaticMeshComponent) or not m0 or "StaffLampWick" not in m0.get_name():
                        forbidden_hits.append(f"BAD_LANTERN:{comp.get_name()}:ism={isinstance(comp, u.InstancedStaticMeshComponent)}:mat={m0.get_name() if m0 else None}")
                    else:
                        wick_lantern_count += 1
            elif isinstance(comp, u.NiagaraComponent) and comp.get_asset():
                ap = comp.get_asset().get_path_name()
                for fb in forbidden_substrings:
                    if fb in ap:
                        forbidden_hits.append(f"{comp.get_name()}:{ap}")
            elif isinstance(comp, u.MaterialBillboardComponent):
                for el in comp.get_editor_property("elements"):
                    bm = el.get_editor_property("material")
                    if bm and "HerbalistTorchFlame" in bm.get_path_name():
                        forbidden_hits.append(f"{comp.get_name()}:{bm.get_path_name()}")

    if forbidden_hits:
        raise RuntimeError(f"R6 forbidden legacy/cartoon assets still present: {forbidden_hits}")

    max_air_gap = 0.0
    for item in outdoor_ground_checks:
        bmin, bmax = item["bmin"], item["bmax"]
        tf = item["tf"]
        world_cs = [
            u.MathLibrary.transform_location(tf, u.Vector(x, y, bmin[2]))
            for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1])
        ]
        for wc in world_cs:
            gap = float(wc.z) - gz_rel(float(wc.x), float(wc.y))
            if gap > max_air_gap:
                max_air_gap = gap
    if max_air_gap > 1.5:
        raise RuntimeError(f"Outdoor air gap exceeded 1.5 cm: {max_air_gap:.2f} cm")

    # Strict indoor furniture & tabletop grounding / 0-overlap assertions!
    contact_errors = []

    def check_z_contact(role_name: str, expected_z: float, tol_cm: float = 0.8):
        rec = placed_bounds.get(role_name)
        if not rec:
            contact_errors.append(f"MISSING:{role_name}")
            return
        dz = rec["amin"][2] - expected_z
        if abs(dz) > tol_cm:
            contact_errors.append(f"FLOAT_Z:{role_name}:min_z={rec['amin'][2]:.2f} vs expected={expected_z:.2f} (dz={dz:+.2f}cm)")

    def check_no_overlap(role_a: str, role_b: str, min_gap_cm: float = 2.0):
        ra, rb = placed_bounds.get(role_a), placed_bounds.get(role_b)
        if not ra or not rb:
            return
        ox = min(ra["amax"][0], rb["amax"][0]) - max(ra["amin"][0], rb["amin"][0])
        oy = min(ra["amax"][1], rb["amax"][1]) - max(ra["amin"][1], rb["amin"][1])
        oz = min(ra["amax"][2], rb["amax"][2]) - max(ra["amin"][2], rb["amin"][2])
        if ox > -min_gap_cm and oy > -min_gap_cm and oz > 0.0:
            contact_errors.append(f"OVERLAP:{role_a} vs {role_b}: ox={ox:.1f}, oy={oy:.1f}, oz={oz:.1f}")

    check_z_contact("WitchBed", floor_z, 0.8)
    check_z_contact("BedNightstand", floor_z, 0.8)
    check_z_contact("NWWindowBench", floor_z, 0.8)
    check_z_contact("BedsideTankard", floor_z + 62.0, 0.8)
    check_no_overlap("WitchBed", "BedNightstand", 2.0)
    check_no_overlap("BedNightstand", "NWWindowBench", 10.0)
    check_no_overlap("WitchBed", "NWWindowBench", 10.0)

    # Verify all OutdoorPrepBench props sit strictly inside bench tabletop & flush on wood (88) or cutting board (91)
    for pr_name, exp_loc_z in (
        ("PrepPot", 88.0), ("PrepJar", 88.0), ("PrepBottleA", 88.0),
        ("PrepPewter", 91.0), ("PrepFlasks", 91.0),
    ):
        rec = placed_bounds.get(pr_name)
        if not rec:
            contact_errors.append(f"MISSING:{pr_name}")
            continue
        # Transform prop AABB bottom center into bench local frame
        bx = 0.5 * (rec["amin"][0] + rec["amax"][0])
        by = 0.5 * (rec["amin"][1] + rec["amax"][1])
        bz = rec["amin"][2]
        lp = u.MathLibrary.inverse_transform_location(pb_tf, u.Vector(bx, by, bz))
        if abs(float(lp.x)) > 29.0 or abs(float(lp.y)) > 75.0:
            contact_errors.append(f"PREP_OFF_TABLE:{pr_name}:local=({lp.x:.1f},{lp.y:.1f})")
        if abs(float(lp.z) - exp_loc_z) > 1.2:
            contact_errors.append(f"PREP_FLOAT:{pr_name}:local_z={lp.z:.2f} vs {exp_loc_z:.2f}")

    for occ_name in ("OccHerbarium", "OccHerbTray", "OccMortarScale", "OccMineralBox", "OccFlasks", "OccCandlestick"):
        check_z_contact(occ_name, st_top, 1.0)

    if contact_errors:
        raise RuntimeError(f"WitchHut contact/overlap audit FAILED: {contact_errors}")
    u.log("[WH-R6-CONTACT-AUDIT] PASS: 0 float (WitchBed/Nightstand/PrepBench/OccTable) & 0 overlap (Bed/Nightstand/Bench)!")

    # Apply runtime lighting calibration once cleanly on editor actor so serialized defaults match runtime!
    u.VillageInteriorLighting.apply_outpost_compound_lighting(actor, u.OutpostCompoundKind.WITCH_HUT) if hasattr(u, "OutpostCompoundKind") else None

    if not save_utils.save_map(world, r5.VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after R6 polish")

    rep = {
        "base_z_cm": round(base_z, 2),
        "r6_props_imported": len(prop_paths),
        "wick_lanterns_standalone_ok": wick_lantern_count,
        "forbidden_cartoon_or_white_hits": len(forbidden_hits),
        "ground_checked": len(outdoor_ground_checks),
        "max_air_gap_cm": round(max_air_gap, 2),
        "footpath_lanterns": lantern_count,
        "hism_count": hism_count,
        "smc_count": smc_count,
        "total_instances": total_instances,
    }
    u.log(f"[WH-R6-AUDIT] {json.dumps(rep)}")
    return rep


def main():
    u.log("=== WITCH HUT R6 FINE-CRAFT POLISH & UNIFIED LIGHTING ===")
    # Safe pre-R6 backup of L_ForestPathVillage.umap!
    bdir = OUT_R6 / "Before"
    bdir.mkdir(parents=True, exist_ok=True)
    src_map = Path("D:/FPS3D/FPSGAME/Content/GameMaps/L_ForestPathVillage.umap")
    dst_map = bdir / "L_ForestPathVillage.before_r6.umap"
    if src_map.exists() and not dst_map.exists():
        shutil.copy2(src_map, dst_map)
        u.log(f"[WH-R6-BACKUP] Backed up {dst_map}")

    texs = import_r6_textures()
    r5_palette = r5.build_normandy_r5_palette()
    palette = build_r6_prop_palette(r5_palette, texs)

    man = json.loads(MANIFEST_R6.read_text(encoding="utf-8"))
    # Re-import fixed SM_WitchHut_GatePost_R5 (ScaleIron upper band + forged corner rivets!)
    import_fbx_entry(man["gatepost_fix"], r5.DEST_R5_ARCH, palette)
    # Import all 14 R6 Normandy weathered props!
    lib.make_directory(DEST_R6_PROPS)
    prop_paths = {}
    for entry in man["props"]:
        prop_paths[entry["name"]] = import_fbx_entry(entry, DEST_R6_PROPS, palette)

    arch_data = json.loads(r5.ARCH_MANIFEST.read_text(encoding="utf-8"))
    arch_paths = {name: f"{r5.DEST_R5_ARCH}/{name}" for name in arch_data.keys()}

    rep = install_polished_compound_and_footpath_r6(palette, arch_paths, prop_paths, r5.WH_TER_SRC / "Terrain")
    (OUT_R6 / "upgrade_r6_receipt.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("WITCH_HUT_R6_POLISH_OK", json.dumps(rep))


if __name__ == "__main__":
    main()
