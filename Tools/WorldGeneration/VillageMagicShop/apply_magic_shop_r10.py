"""Unified Headless UE 5.8 R10 Pipeline for HillsVillageMagicShop (Plot 07, L_AbandonedVillage.umap).

1. Backs up L_AbandonedVillage.umap & modified MagicShop Content .uassets to R10_Polish20261130/Before/.
2. Imports all R10 upgraded textures:
   - T_MagicBooks16_{BaseColor,ORM,Normal,Mask} (4x4 16-archetype Arcane Circle runic book atlas + 3-ch mask)
   - T_MagicCarpet_{Runner,Sapphire}_{Color,ORM,Normal} (woven wool tapestry + rune frieze + foot wear)
   - T_MagicDeskBlotter_Green_{Color,ORM,Normal} (ink stains, elbow patina, corner runes)
   - T_MagicRuin_StarChart_{Color,ORM,Normal} (24-rune astrolabe chart with full 3-map PBR!)
   - T_MagicVelvet_Crimson_{Color,ORM,Normal} (antique oxblood brocade velvet)
   - T_MagicShopSign_Color (calmed weathered oak sign)
3. Upgrades Magic Shop shaders:
   - M_MagicBooks10: PerInstanceRandom + ObjectPos 8-color weathered antique rune pigments (Mask.R),
     auto-contrast dark ink on light vellum spines, independent 4-tone trims (Mask.G), per-instance aging (Mask.B).
   - M_MagicShop_AntiqueBronze: textured 3-channel VCol hammered weathered Normandy bronze (replaces flat constant!).
   - M_MagicShop_CabinetWood + MI_MagicShop_CabinetWalnut (DarkWood) + MI_MagicShop_AgedCabinetOak (OiledOak):
     3-channel VCol aged cabinetmaker wood sampling T_ChapelTimber (0 MB extra VRAM!).
   - M_MagicShop_AgedParchment: 3-channel VCol tea-stained parchment sampling T_WH_AgedLeather (0 MB extra VRAM!).
   - M_MagicShop_VelvetCrimson / CarpetRunner / CarpetSapphire / LeatherGreen / RuinStarChart / CrystalGlow.
4. Imports all 31 R10 meshes (SM_MagicBook_01..16 + 15 upgraded Architecture/Furniture meshes) with 3 LODs,
   rebinds interior DarkWood/OiledOak/Brass on remaining Repaired Architecture meshes (preserving StoneReference!),
   installs updated Village_07_MagicShop (16-book Shelves, WitchHut-R6 Candlesticks + Flames & Apothecary Props,
   4 calibrated IES_PendantCone chandelier soft lights), enforces audit_magic_shop PASS (0 errors), and saves!
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import unreal as ue

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "VillageMasonry"))

from stone_reference import StoneReference  # noqa: E402
import import_magic_shop_assets as imsa  # noqa: E402
from install_magic_shop import install_magic_shop  # noqa: E402
from audit_magic_shop import run_audit  # noqa: E402

RUN_DIR = Path(os.environ.get("MAGICSHOP_LEVEL_RUN", r"F:\FPSGAMEData\ArtProduction\HillsVillageMagicShop\R10_Polish20261130"))
BEFORE_DIR = RUN_DIR / "Before"
BEFORE_DIR.mkdir(parents=True, exist_ok=True)

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
SOURCE_VILLAGE = ROOT / "SourceAssets/TemperateHillsVillage"
TEX_SRC = ROOT / "SourceAssets/HillsVillageMagicShop/Textures"
MANIFEST_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\model-manifest.json")

CHAPEL_TEX = "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces"
WHR6_TEX = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Textures"

EDIT = ue.MaterialEditingLibrary
ASSETS = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MESH_SUB = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)


def _cinp(name: str):
    ci = ue.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def backup_content_files():
    hashes = {}
    targets = [
        (ROOT / "Content/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage.umap", "L_AbandonedVillage.umap"),
    ]
    mat_disk = ROOT / "Content/WorldGeneration/TemperateHills/VillageMagicShop/Materials"
    if mat_disk.exists():
        for f in mat_disk.glob("*.uasset"):
            targets.append((f, f"Materials/{f.name}"))
    for src, rel in targets:
        dst = BEFORE_DIR / rel
        if src.exists():
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            hashes[rel] = hashlib.sha256(dst.read_bytes()).hexdigest()
    (BEFORE_DIR / "backup_sha256.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    return hashes


# ==============================================================================
# 1. R10 SHADER BUILDERS (Runic PerInstanceRandom Books + 3-ch VCol Wood & Bronze)
# ==============================================================================

def build_runic_books16_material(mat_dir: str, tex_c, tex_o, tex_n, tex_m):
    """Build M_MagicBooks10 (in-place compatible!) with PerInstanceRandom 8-color weathered antique runes,
    independent 4-tone cords/borders, auto-contrast dark ink on light vellum spines, and per-instance leather aging!"""
    mat = imsa.get_or_create(mat_dir, "M_MagicBooks10", ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)

    n_c = imsa.make_sampler(mat, tex_c, ue.MaterialSamplerType.SAMPLERTYPE_COLOR, (-860, -300))
    n_o = imsa.make_sampler(mat, tex_o, ue.MaterialSamplerType.SAMPLERTYPE_MASKS, (-860, -40))
    n_n = imsa.make_sampler(mat, tex_n, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL, (-860, 220))
    n_m = imsa.make_sampler(mat, tex_m, ue.MaterialSamplerType.SAMPLERTYPE_MASKS, (-860, 480))
    pir = EDIT.create_material_expression(mat, ue.MaterialExpressionPerInstanceRandom, -860, -500)
    opos_cls = getattr(ue, "MaterialExpressionObjectPositionWS", None) or ue.MaterialExpressionActorPositionWS
    opos = EDIT.create_material_expression(mat, opos_cls, -860, -640)

    # Custom HLSL node computing BaseColor, Roughness & Metallic with 3 independent per-instance hash streams!
    cust = EDIT.create_material_expression(mat, ue.MaterialExpressionCustom, -260, -140)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)

    out_rgh = ue.CustomOutput()
    out_rgh.set_editor_property("output_name", "OutRough")
    out_rgh.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    out_met = ue.CustomOutput()
    out_met.set_editor_property("output_name", "OutMetal")
    out_met.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [out_rgh, out_met])
    cust.set_editor_property("inputs", [
        _cinp("BaseCol"), _cinp("ORM"), _cinp("Mask"), _cinp("PIR"), _cinp("ObjPos"),
    ])
    cust.set_editor_property("code", """
// Combine PerInstanceRandom (ISM) + ObjectPosition (SMC fallback) into 3 independent [0,1] hash streams
float s0 = frac(PIR * 19.371 + dot(ObjPos.xyz, float3(0.0137, 0.0293, 0.0419)));
float hRune = frac(sin(s0 * 127.1 + 1.37) * 43758.5453);
float hTrim = frac(sin(s0 * 269.5 + 4.91) * 28461.7131);
float hAge  = frac(sin(s0 * 419.2 + 9.13) * 19283.3471);

// 8 grounded, desaturated 17th-c. Normandy arcane rune pigment/foil colors (Linear RGB -> crisp & antique!)
int rIdx = (int)floor(clamp(hRune, 0.0, 0.9999) * 8.0);
float3 runeCol = float3(0.460, 0.310, 0.105); // 0: Tarnished Antique Gold
float runeIsMetal = 0.65;
if (rIdx == 1)      { runeCol = float3(0.480, 0.165, 0.062); runeIsMetal = 0.65; } // 1: Burnished Copper
else if (rIdx == 2) { runeCol = float3(0.105, 0.315, 0.240); runeIsMetal = 0.18; } // 2: Oxidized Verdigris Jade
else if (rIdx == 3) { runeCol = float3(0.375, 0.400, 0.435); runeIsMetal = 0.65; } // 3: Tarnished Frost Silver
else if (rIdx == 4) { runeCol = float3(0.420, 0.082, 0.056); runeIsMetal = 0.18; } // 4: Muted Cinnabar Vermilion
else if (rIdx == 5) { runeCol = float3(0.125, 0.220, 0.415); runeIsMetal = 0.18; } // 5: Faded Astral Indigo
else if (rIdx == 6) { runeCol = float3(0.285, 0.145, 0.340); runeIsMetal = 0.18; } // 6: Antique Dusk Amethyst
else if (rIdx == 7) { runeCol = float3(0.445, 0.385, 0.245); runeIsMetal = 0.22; } // 7: Aged Ivory Ochre

// 4 independent antique trim / border / clasp hues (Mask.G)
int tIdx = (int)floor(clamp(hTrim, 0.0, 0.9999) * 4.0);
float3 trimCol = float3(0.350, 0.235, 0.092); // 0: Tarnished Bronze
float trimIsMetal = 0.56;
if (tIdx == 1)      { trimCol = float3(0.285, 0.300, 0.315); trimIsMetal = 0.56; } // 1: Aged Pewter
else if (tIdx == 2) { trimCol = float3(0.360, 0.145, 0.068); trimIsMetal = 0.56; } // 2: Oxidized Copper
else if (tIdx == 3) { trimCol = float3(0.105, 0.082, 0.058); trimIsMetal = 0.05; } // 3: Blind-Tooled Dark Umber

// Auto-contrast for light vellum spines (cells 04 & 12 have neutral grey ~0.29 linear inside Mask.R vs ~0.66 on dark leather!)
float baseLuma = dot(BaseCol, float3(0.299, 0.587, 0.114));
float isVellumRune = smoothstep(0.46, 0.34, baseLuma);
float3 finalRune = lerp(runeCol * (0.90 + 0.28 * hAge), runeCol * 0.26 + float3(0.018, 0.014, 0.011), isVellumRune);

// Per-instance leather aging, warmth shift & shelf-dust wear (calibrated so dark bindings stay readable!)
float3 leather = BaseCol * lerp(1.02, 1.48, hAge);
float warmShift = (hTrim - 0.5) * 0.16;
leather *= float3(1.0 + warmShift, 1.0 + warmShift * 0.3, 1.0 - warmShift * 0.7);
float dust = saturate((Mask.b - 0.38) * (0.26 + 0.34 * (1.0 - hAge)));
leather = lerp(leather, float3(0.115, 0.102, 0.086), dust * 0.40);

// Realistic antique foil flaking driven by Mask.B + per-instance age
float flake = saturate((Mask.b - (0.36 + 0.30 * hAge)) * 2.8);
float mRune = saturate(Mask.r) * (1.0 - flake * 0.42);
float mTrim = saturate(Mask.g) * (1.0 - flake * 0.38) * (1.0 - mRune * 0.85);

float3 col = leather;
col = lerp(col, trimCol * (0.82 + 0.32 * hAge), mTrim);
col = lerp(col, finalRune, mRune);

float baseRgh = clamp(ORM.g + (hAge - 0.5) * 0.12 + dust * 0.08, 0.44, 0.96);
float foilRgh = lerp(0.46, 0.72, flake);
OutRough = lerp(lerp(baseRgh, foilRgh + 0.08, mTrim), lerp(foilRgh, 0.80, isVellumRune), mRune);
OutMetal = saturate(max(ORM.b * 0.45, max(mTrim * trimIsMetal, mRune * runeIsMetal * (1.0 - isVellumRune))) * (1.0 - flake * 0.65));
return saturate(col);
""".strip())

    EDIT.connect_material_expressions(n_c, "RGB", cust, "BaseCol")
    EDIT.connect_material_expressions(n_o, "RGB", cust, "ORM")
    EDIT.connect_material_expressions(n_m, "RGB", cust, "Mask")
    EDIT.connect_material_expressions(pir, "", cust, "PIR")
    EDIT.connect_material_expressions(opos, "", cust, "ObjPos")

    EDIT.connect_material_property(cust, "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(n_o, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    EDIT.connect_material_property(cust, "OutRough", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(cust, "OutMetal", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(imsa.make_const1(mat, 0.36, (-140, 220)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.connect_material_property(n_n, "RGB", ue.MaterialProperty.MP_NORMAL)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    imsa.save(mat)
    return mat


def build_weathered_bronze_material(mat_dir: str):
    """Upgrade M_MagicShop_AntiqueBronze from flat 3-constant plastic to hammered 3-channel VCol Normandy bronze!"""
    mat = imsa.get_or_create(mat_dir, "M_MagicShop_AntiqueBronze", ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)

    t_orm = imsa.require(f"{WHR6_TEX}/T_WH_Stoneware_ORM")
    t_nrm = imsa.require(f"{WHR6_TEX}/T_WH_Stoneware_Normal")

    tc = EDIT.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -920, 40)
    uv_s = imsa.make_const1(mat, 0.65, (-920, 160))
    uv_m = EDIT.create_material_expression(mat, ue.MaterialExpressionMultiply, -740, 80)
    EDIT.connect_material_expressions(tc, "", uv_m, "A")
    EDIT.connect_material_expressions(uv_s, "", uv_m, "B")

    n_o = imsa.make_sampler(mat, t_orm, ue.MaterialSamplerType.SAMPLERTYPE_MASKS, (-540, 0))
    n_n = imsa.make_sampler(mat, t_nrm, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL, (-540, 240))
    EDIT.connect_material_expressions(uv_m, "", n_o, "UVs")
    EDIT.connect_material_expressions(uv_m, "", n_n, "UVs")

    # Gentle normal blend (0.30 strength) so narrow trim strips never show stretched horizontal bands!
    flat_n = imsa.make_const3(mat, (0.0, 0.0, 1.0), (-360, 320))
    n_lerp = EDIT.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -180, 260)
    EDIT.connect_material_expressions(flat_n, "", n_lerp, "A")
    EDIT.connect_material_expressions(n_n, "RGB", n_lerp, "B")
    EDIT.connect_material_expressions(imsa.make_const1(mat, 0.30, (-360, 420)), "", n_lerp, "Alpha")

    vc = EDIT.create_material_expression(mat, ue.MaterialExpressionVertexColor, -540, -240)
    wp = EDIT.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -540, -380)

    cust = EDIT.create_material_expression(mat, ue.MaterialExpressionCustom, -180, -80)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    o_r = ue.CustomOutput(); o_r.set_editor_property("output_name", "OutRough"); o_r.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    o_m = ue.CustomOutput(); o_m.set_editor_property("output_name", "OutMetal"); o_m.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    o_a = ue.CustomOutput(); o_a.set_editor_property("output_name", "OutAO");    o_a.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [o_r, o_m, o_a])
    cust.set_editor_property("inputs", [_cinp("ORM"), _cinp("VCol"), _cinp("WPos")])
    cust.set_editor_property("code", """
float2 p = WPos.xy * 0.022 + WPos.z * 0.017;
float tarnish = saturate(0.5 + 0.35 * sin(p.x + cos(p.y * 1.2)) * cos(p.y * 0.9 - sin(p.x * 1.1)));
float crev = saturate(VCol.r);
float grime = saturate(VCol.g);
float edge = saturate(VCol.b);
float grain = ORM.g;

// Hammered tarnished Normandy bronze (warm readable antique tone, dark oxide crevices, satin rubbed edges)
float3 bronze = float3(0.245, 0.170, 0.078) * lerp(0.84, 1.12, tarnish) * lerp(0.90, 1.08, grain);
float3 oxide  = float3(0.052, 0.060, 0.044);
float3 edgeHi = float3(0.365, 0.260, 0.118);

float3 col = lerp(bronze, oxide, saturate(crev * 0.65 + grime * 0.38));
col = lerp(col, edgeHi, saturate(edge * 0.48 * (1.0 - crev * 0.5)));

OutRough = clamp(0.36 + grain * 0.20 + crev * 0.24 + grime * 0.14 - edge * 0.14 + (1.0 - tarnish) * 0.08, 0.28, 0.88);
OutMetal = clamp(lerp(0.82, 0.34, saturate(crev * 0.70 + grime * 0.42)), 0.18, 0.86);
OutAO    = clamp(ORM.r * lerp(1.0, 0.58, crev), 0.30, 1.0);
return saturate(col);
""".strip())
    EDIT.connect_material_expressions(n_o, "RGB", cust, "ORM")
    EDIT.connect_material_expressions(vc, "", cust, "VCol")
    EDIT.connect_material_expressions(wp, "", cust, "WPos")

    EDIT.connect_material_property(cust, "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(cust, "OutRough", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(cust, "OutMetal", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(cust, "OutAO", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    EDIT.connect_material_property(imsa.make_const1(mat, 0.48, (-60, 220)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.connect_material_property(n_lerp, "", ue.MaterialProperty.MP_NORMAL)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    imsa.save(mat)
    return mat


def build_cabinet_wood_family(mat_dir: str):
    """Build M_MagicShop_CabinetWood (3-ch VCol weathered Normandy cabinet wood, ISM + Nanite safe, 0 MB extra VRAM)
    and two calibrated instances: MI_MagicShop_CabinetWalnut (DarkWood) & MI_MagicShop_AgedCabinetOak (OiledOak)."""
    mat = imsa.get_or_create(mat_dir, "M_MagicShop_CabinetWood", ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)

    def mk(cls, x, y):
        return EDIT.create_material_expression(mat, cls, x, y)

    tc = mk(ue.MaterialExpressionTextureCoordinate, -980, -40)
    uv_s = mk(ue.MaterialExpressionScalarParameter, -980, 80)
    uv_s.set_editor_property("parameter_name", "UVScale")
    uv_s.set_editor_property("default_value", 1.15)
    uv_mul = mk(ue.MaterialExpressionMultiply, -780, 0)
    EDIT.connect_material_expressions(tc, "", uv_mul, "A")
    EDIT.connect_material_expressions(uv_s, "", uv_mul, "B")

    t_c = mk(ue.MaterialExpressionTextureSampleParameter2D, -560, -260)
    t_c.set_editor_property("parameter_name", "ColorTex")
    t_c.set_editor_property("texture", imsa.require(f"{CHAPEL_TEX}/T_ChapelTimber_Color"))
    EDIT.connect_material_expressions(uv_mul, "", t_c, "UVs")

    t_arh = mk(ue.MaterialExpressionTextureSampleParameter2D, -560, 0)
    t_arh.set_editor_property("parameter_name", "ARHTex")
    t_arh.set_editor_property("texture", imsa.require(f"{CHAPEL_TEX}/T_ChapelTimber_ARH"))
    t_arh.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    EDIT.connect_material_expressions(uv_mul, "", t_arh, "UVs")

    t_n = mk(ue.MaterialExpressionTextureSampleParameter2D, -560, 260)
    t_n.set_editor_property("parameter_name", "NormalTex")
    t_n.set_editor_property("texture", imsa.require(f"{CHAPEL_TEX}/T_ChapelTimber_NormalDX"))
    t_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    EDIT.connect_material_expressions(uv_mul, "", t_n, "UVs")

    vc = mk(ue.MaterialExpressionVertexColor, -560, -480)
    wp = mk(ue.MaterialExpressionWorldPosition, -560, -620)

    def vparam(name, rgb, x, y):
        p = mk(ue.MaterialExpressionVectorParameter, x, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", ue.LinearColor(*rgb, 1.0))
        return p

    def sparam(name, val, x, y):
        p = mk(ue.MaterialExpressionScalarParameter, x, y)
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", float(val))
        return p

    tint = vparam("StyleTint", (0.28, 0.20, 0.14), -340, -680)
    desat = sparam("Desaturate", 0.18, -340, -540)
    crev_p = sparam("CreviceDark", 0.40, -340, -440)
    scuff_p = sparam("FloorScuff", 0.24, -340, -340)
    wear_p = sparam("EdgeWear", 0.36, -340, -240)
    rmul = sparam("RoughMul", 0.88, -340, -140)
    rbias = sparam("RoughBias", 0.02, -340, -40)

    cust = mk(ue.MaterialExpressionCustom, -40, -240)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    o_r = ue.CustomOutput(); o_r.set_editor_property("output_name", "OutRough"); o_r.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    o_a = ue.CustomOutput(); o_a.set_editor_property("output_name", "OutAO");    o_a.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [o_r, o_a])
    pins = [
        ("BaseRGB", t_c, "RGB"), ("ARH", t_arh, "RGB"), ("VCol", vc, ""), ("WPos", wp, ""),
        ("TintRGB", tint, ""), ("Desat", desat, ""), ("Crev", crev_p, ""), ("Scuff", scuff_p, ""),
        ("EdgeW", wear_p, ""), ("RMul", rmul, ""), ("RBias", rbias, ""),
    ]
    cust.set_editor_property("inputs", [_cinp(pn) for pn, _, _ in pins])
    cust.set_editor_property("code", """
// Subtle non-repeating macro patina so large cabinetry & wainscoting never looks flat!
float2 mp = WPos.xy * 0.0085 + WPos.z * 0.0062;
float pat = saturate(0.5 + 0.35 * sin(mp.x + cos(mp.y * 1.1)) * cos(mp.y * 0.9 - sin(mp.x * 1.2)));

float3 col = BaseRGB * TintRGB * lerp(0.86, 1.14, pat);
float luma = dot(col, float3(0.299, 0.587, 0.114));
col = lerp(col, float3(luma, luma, luma), saturate(Desat));

// PropsR43 3-ch VertexColor weathering: R=joint/crevice grime, G=plinth scuff/dust, B=hand-rubbed convex arris
float rC = saturate(VCol.r);
float gS = saturate(VCol.g);
float bE = saturate(VCol.b);
col *= lerp(1.0, saturate(Crev), rC * 0.85);
col = lerp(col, float3(0.068, 0.058, 0.046), saturate(gS * Scuff));
col = lerp(col, col * 1.32 + float3(0.016, 0.011, 0.006), saturate(bE * EdgeW));

OutRough = clamp(ARH.g * RMul + RBias + rC * 0.12 + gS * 0.10 - bE * EdgeW * 0.18 + (0.5 - pat) * 0.06, 0.34, 0.95);
OutAO    = clamp(ARH.r * lerp(1.0, 0.48, rC) * lerp(1.0, 0.78, gS), 0.18, 1.0);
return saturate(col);
""".strip())
    for pn, src, spin in pins:
        EDIT.connect_material_expressions(src, spin, cust, pn)

    EDIT.connect_material_property(cust, "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(cust, "OutRough", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(cust, "OutAO", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    EDIT.connect_material_property(imsa.make_const1(mat, 0.0, (-80, 120)), "", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(imsa.make_const1(mat, 0.34, (-80, 180)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.connect_material_property(t_n, "RGB", ue.MaterialProperty.MP_NORMAL)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    imsa.save(mat)

    def make_inst(name, tint_rgb, desat_v, uvs_v, rmul_v, rbias_v, crev_v, scuff_v, wear_v,
                  col_tex=None, arh_tex=None, nrm_tex=None):
        mi = imsa.get_or_create(mat_dir, name, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
        mi.modify()
        EDIT.set_material_instance_parent(mi, mat)
        if col_tex:
            EDIT.set_material_instance_texture_parameter_value(mi, "ColorTex", col_tex)
        if arh_tex:
            EDIT.set_material_instance_texture_parameter_value(mi, "ARHTex", arh_tex)
        if nrm_tex:
            EDIT.set_material_instance_texture_parameter_value(mi, "NormalTex", nrm_tex)
        EDIT.set_material_instance_vector_parameter_value(mi, "StyleTint", ue.LinearColor(*tint_rgb, 1.0))
        EDIT.set_material_instance_scalar_parameter_value(mi, "Desaturate", desat_v)
        EDIT.set_material_instance_scalar_parameter_value(mi, "UVScale", uvs_v)
        EDIT.set_material_instance_scalar_parameter_value(mi, "RoughMul", rmul_v)
        EDIT.set_material_instance_scalar_parameter_value(mi, "RoughBias", rbias_v)
        EDIT.set_material_instance_scalar_parameter_value(mi, "CreviceDark", crev_v)
        EDIT.set_material_instance_scalar_parameter_value(mi, "FloorScuff", scuff_v)
        EDIT.set_material_instance_scalar_parameter_value(mi, "EdgeWear", wear_v)
        EDIT.update_material_instance(mi)
        imsa.save(mi)
        return mi

    # Calibrated R10b: Rich readable smoked antique walnut (DarkWood) + warm hand-waxed chestnut oak (OiledOak) + tea-stained parchment!
    # (T_ChapelTimber_Color is already dark timber -> 0.58/0.86 tint gives lush visible woodgrain with zero black shadow crush!)
    walnut = make_inst("MI_MagicShop_CabinetWalnut", (0.58, 0.42, 0.29), 0.16, 1.15, 0.94, 0.02, 0.56, 0.18, 0.34)
    oak    = make_inst("MI_MagicShop_AgedCabinetOak", (0.86, 0.65, 0.44), 0.14, 1.25, 0.88, 0.00, 0.58, 0.16, 0.36)
    parch  = make_inst(
        "MI_MagicShop_AgedParchment", (1.36, 1.26, 1.02), 0.22, 1.60, 1.12, 0.06, 0.56, 0.08, 0.08,
        col_tex=imsa.require(f"{WHR6_TEX}/T_WH_AgedLeather_Color"),
        arh_tex=imsa.require(f"{WHR6_TEX}/T_WH_AgedLeather_ORM"),
        nrm_tex=imsa.require(f"{WHR6_TEX}/T_WH_AgedLeather_Normal"),
    )
    return walnut, oak, parch


def build_crystal_glow_r10(mat_dir: str):
    """Calibrated warm smoky honey-amber crystal (zero ACES white clipping)."""
    mat = imsa.get_or_create(mat_dir, "M_MagicShop_CrystalGlow", ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    base_c = imsa.make_const3(mat, (0.34, 0.21, 0.075), (-380, -200))
    core_e = imsa.make_const3(mat, (0.14, 0.075, 0.020), (-420, 40))
    rim_e  = imsa.make_const3(mat, (0.48, 0.26, 0.065), (-420, 180))
    fres = EDIT.create_material_expression(mat, ue.MaterialExpressionFresnel, -420, 310)
    fres.set_editor_property("exponent", 2.8)
    fres.set_editor_property("base_reflect_fraction", 0.05)
    lerp = EDIT.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -180, 120)
    EDIT.connect_material_expressions(core_e, "", lerp, "A")
    EDIT.connect_material_expressions(rim_e, "", lerp, "B")
    EDIT.connect_material_expressions(fres, "", lerp, "Alpha")
    EDIT.connect_material_property(base_c, "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(lerp, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    EDIT.connect_material_property(imsa.make_const1(mat, 0.22, (-200, -40)), "", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(imsa.make_const1(mat, 0.04, (-200, -100)), "", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(imsa.make_const1(mat, 0.58, (-200, 20)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    imsa.save(mat)
    return mat


def build_velvet_r10(mat_dir: str, tex_c, tex_o, tex_n):
    """Deep antique oxblood brocade velvet with VCol cushion-fold darkening & gentle nap Fresnel."""
    mat = imsa.get_or_create(mat_dir, "M_MagicShop_VelvetCrimson", ue.Material, ue.MaterialFactoryNew())
    mat.modify()
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    n_c = imsa.make_sampler(mat, tex_c, ue.MaterialSamplerType.SAMPLERTYPE_COLOR, (-580, -220))
    n_o = imsa.make_sampler(mat, tex_o, ue.MaterialSamplerType.SAMPLERTYPE_MASKS, (-580, 40))
    n_n = imsa.make_sampler(mat, tex_n, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL, (-580, 280))
    vc  = EDIT.create_material_expression(mat, ue.MaterialExpressionVertexColor, -580, -420)
    fres = EDIT.create_material_expression(mat, ue.MaterialExpressionFresnel, -580, -80)
    fres.set_editor_property("exponent", 4.0)
    fres.set_editor_property("base_reflect_fraction", 0.012)

    cust = EDIT.create_material_expression(mat, ue.MaterialExpressionCustom, -180, -180)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("inputs", [_cinp("BaseCol"), _cinp("VCol"), _cinp("Fr")])
    cust.set_editor_property("code", """
float crev = saturate(VCol.r);
float edge = saturate(VCol.b);
float3 c = BaseCol * 1.65 * lerp(1.0, 0.58, crev * 0.80);
c += float3(0.068, 0.032, 0.034) * Fr * (1.0 - crev * 0.5);
c *= lerp(1.0, 1.18, edge * 0.45);
return saturate(c);
""".strip())
    EDIT.connect_material_expressions(n_c, "RGB", cust, "BaseCol")
    EDIT.connect_material_expressions(vc, "", cust, "VCol")
    EDIT.connect_material_expressions(fres, "", cust, "Fr")

    EDIT.connect_material_property(cust, "", ue.MaterialProperty.MP_BASE_COLOR)
    EDIT.connect_material_property(n_o, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    EDIT.connect_material_property(n_o, "G", ue.MaterialProperty.MP_ROUGHNESS)
    EDIT.connect_material_property(n_o, "B", ue.MaterialProperty.MP_METALLIC)
    EDIT.connect_material_property(imsa.make_const1(mat, 0.18, (-160, 180)), "", ue.MaterialProperty.MP_SPECULAR)
    EDIT.connect_material_property(n_n, "RGB", ue.MaterialProperty.MP_NORMAL)
    EDIT.layout_material_expressions(mat)
    EDIT.recompile_material(mat)
    imsa.save(mat)
    return mat


def build_all_r10_materials():
    tex_dir = f"{imsa.ROOT_PKG}/Textures"
    mat_dir = f"{imsa.ROOT_PKG}/Materials"
    sign_dir = f"{imsa.ROOT_PKG}/Sign"

    # 1) Import R10 textures
    t_bk_c = imsa.import_texture(TEX_SRC / "T_MagicBooks16_BaseColor.png", tex_dir, "T_MagicBooks16_BaseColor", "color", clamp=True)
    t_bk_o = imsa.import_texture(TEX_SRC / "T_MagicBooks16_ORM.png",       tex_dir, "T_MagicBooks16_ORM",       "masks", clamp=True)
    t_bk_n = imsa.import_texture(TEX_SRC / "T_MagicBooks16_Normal.png",    tex_dir, "T_MagicBooks16_Normal",    "normal", clamp=True)
    t_bk_m = imsa.import_texture(TEX_SRC / "T_MagicBooks16_Mask.png",      tex_dir, "T_MagicBooks16_Mask",      "masks", clamp=True)

    t_vl_c = imsa.import_texture(TEX_SRC / "T_MagicVelvet_Crimson_Color.png",  tex_dir, "T_MagicVelvet_Crimson_Color",  "color")
    t_vl_o = imsa.import_texture(TEX_SRC / "T_MagicVelvet_Crimson_ORM.png",    tex_dir, "T_MagicVelvet_Crimson_ORM",    "masks")
    t_vl_n = imsa.import_texture(TEX_SRC / "T_MagicVelvet_Crimson_Normal.png", tex_dir, "T_MagicVelvet_Crimson_Normal", "normal")

    t_rn_c = imsa.import_texture(TEX_SRC / "T_MagicCarpet_Runner_Color.png",  tex_dir, "T_MagicCarpet_Runner_Color",  "color", clamp=True)
    t_rn_o = imsa.import_texture(TEX_SRC / "T_MagicCarpet_Runner_ORM.png",    tex_dir, "T_MagicCarpet_Runner_ORM",    "masks", clamp=True)
    t_rn_n = imsa.import_texture(TEX_SRC / "T_MagicCarpet_Runner_Normal.png", tex_dir, "T_MagicCarpet_Runner_Normal", "normal", clamp=True)

    t_sp_c = imsa.import_texture(TEX_SRC / "T_MagicCarpet_Sapphire_Color.png",  tex_dir, "T_MagicCarpet_Sapphire_Color",  "color", clamp=True)
    t_sp_o = imsa.import_texture(TEX_SRC / "T_MagicCarpet_Sapphire_ORM.png",    tex_dir, "T_MagicCarpet_Sapphire_ORM",    "masks", clamp=True)
    t_sp_n = imsa.import_texture(TEX_SRC / "T_MagicCarpet_Sapphire_Normal.png", tex_dir, "T_MagicCarpet_Sapphire_Normal", "normal", clamp=True)

    t_bl_c = imsa.import_texture(TEX_SRC / "T_MagicDeskBlotter_Green_Color.png",  tex_dir, "T_MagicDeskBlotter_Green_Color",  "color", clamp=True)
    t_bl_o = imsa.import_texture(TEX_SRC / "T_MagicDeskBlotter_Green_ORM.png",    tex_dir, "T_MagicDeskBlotter_Green_ORM",    "masks", clamp=True)
    t_bl_n = imsa.import_texture(TEX_SRC / "T_MagicDeskBlotter_Green_Normal.png", tex_dir, "T_MagicDeskBlotter_Green_Normal", "normal", clamp=True)

    t_ch_c = imsa.import_texture(TEX_SRC / "T_MagicRuin_StarChart_Color.png",  tex_dir, "T_MagicRuin_StarChart_Color",  "color", clamp=True)
    t_ch_o = imsa.import_texture(TEX_SRC / "T_MagicRuin_StarChart_ORM.png",    tex_dir, "T_MagicRuin_StarChart_ORM",    "masks", clamp=True)
    t_ch_n = imsa.import_texture(TEX_SRC / "T_MagicRuin_StarChart_Normal.png", tex_dir, "T_MagicRuin_StarChart_Normal", "normal", clamp=True)

    # Calmed Trade Sign texture (keep VT streaming matched to parent M_TradeSignOak!)
    sign_parent = imsa.require(imsa.SIGN_PARENT)
    t_sign = imsa.import_texture(TEX_SRC / "T_MagicShopSign_Color.png", sign_dir, "T_MagicShopSign_Color", "color", clamp=True)
    parent_tex = EDIT.get_material_default_texture_parameter_value(sign_parent, "PaintedFace")
    if parent_tex and t_sign.virtual_texture_streaming != parent_tex.virtual_texture_streaming:
        t_sign.modify()
        t_sign.set_editor_property("virtual_texture_streaming", parent_tex.virtual_texture_streaming)
        imsa.save(t_sign)
    mi_sign = imsa.require(f"{sign_dir}/MI_MagicShopSign")
    mi_sign.modify()
    EDIT.set_material_instance_texture_parameter_value(mi_sign, "PaintedFace", t_sign)
    EDIT.update_material_instance(mi_sign)
    imsa.save(mi_sign)

    # 2) Build/Upgrade R10 Material Map
    mats = {k: imsa.require(v) for k, v in imsa.RESIDENT_MATS.items()}
    walnut_mi, oak_mi, parch_mi = build_cabinet_wood_family(mat_dir)
    mats["DarkWood"] = walnut_mi
    mats["Endgrain"] = walnut_mi
    mats["OiledOak"] = oak_mi
    mats["AgedParchment"] = parch_mi
    mats["Brass"] = build_weathered_bronze_material(mat_dir)
    mats["MagicBooks10"] = build_runic_books16_material(mat_dir, t_bk_c, t_bk_o, t_bk_n, t_bk_m)
    mats["VelvetCrimson"] = build_velvet_r10(mat_dir, t_vl_c, t_vl_o, t_vl_n)
    mats["CarpetRunner"] = imsa.build_pbr_3map_material(mat_dir, "M_MagicShop_CarpetRunner", t_rn_c, t_rn_o, t_rn_n, metallic_from_b=False, spec=0.16)
    mats["CarpetSapphire"] = imsa.build_pbr_3map_material(mat_dir, "M_MagicShop_CarpetSapphire", t_sp_c, t_sp_o, t_sp_n, metallic_from_b=False, spec=0.16)
    mats["LeatherGreen"] = imsa.build_pbr_3map_material(mat_dir, "M_MagicShop_LeatherGreen", t_bl_c, t_bl_o, t_bl_n, metallic_from_b=True, spec=0.30)
    mats["RuinStarChart"] = imsa.build_pbr_3map_material(mat_dir, "M_MagicShop_RuinStarChart", t_ch_c, t_ch_o, t_ch_n, metallic_from_b=False, spec=0.22)
    mats["CrystalGlow"] = build_crystal_glow_r10(mat_dir)
    mats["HerringboneWalnut"] = imsa.require(f"{mat_dir}/M_MagicShop_HerringboneWalnut")
    mats["StainedGlass"] = mats["ChapelGlass"]
    return mats


# ==============================================================================
# 2. MESH IMPORT & EXISTING ARCHITECTURE REBINDING
# ==============================================================================

R10_REIMPORT_NAMES = {
    *[f"SM_MagicBook_{i:02d}" for i in range(1, 17)],
    "SM_MagicShop_Floors",
    "SM_MagicShop_Balcony",
    "SM_MagicShop_WallDecor",
    "SM_MagicShop_Bookcase",
    "SM_MagicShop_StaffRack",
    "SM_MagicShop_OctagonStand",
    "SM_MagicShop_Counter",
    "SM_MagicShop_ExecDesk",
    "SM_MagicShop_ArchmageChair",
    "SM_MagicShop_GuestChair",
    "SM_MagicShop_Chaise",
    "SM_MagicShop_RoundTable",
    "SM_MagicShop_Lectern",
    "SM_MagicShop_Credenza",
    "SM_MagicShop_Chandelier",
}

R10_NANITE_ARCH = {"SM_MagicShop_Floors", "SM_MagicShop_Balcony"}

REBIND_EXISTING_ARCH = [
    f"{imsa.ROOT_PKG}/Architecture/SM_MagicShop_Shell",
    f"{imsa.ROOT_PKG}/Architecture/SM_MagicShop_Roof",
    f"{imsa.ROOT_PKG}/Architecture/SM_MagicShop_Stair",
    f"{imsa.ROOT_PKG}/Architecture/SM_MagicShop_Joinery",
    f"{imsa.ROOT_PKG}/Architecture/SM_MagicShop_DoorLeaf_L",
    f"{imsa.ROOT_PKG}/Architecture/SM_MagicShop_DoorLeaf_R",
    f"{imsa.ROOT_PKG}/Architecture/SM_MagicShop_BalconyDoorLeaf_L",
    f"{imsa.ROOT_PKG}/Architecture/SM_MagicShop_BalconyDoorLeaf_R",
]


def import_one_r10_mesh(row, mats, stone_ref):
    name = row["name"]
    dest_folder = f"{imsa.ROOT_PKG}/{row['dest_subdir']}"
    lod0_file = Path(row["lods"][0]["file"])
    mesh = imsa.fresh_import_fbx(lod0_file, dest_folder, name)

    slot_order = []
    slot_bindings = {}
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
            raise RuntimeError(f"Failed importing LOD{lvl} on {name}: got {res}")
    MESH_SUB.set_lod_screen_sizes(mesh, [1.0, 0.25, 0.08])

    painted = imsa.paint_normandy_masonry_vcol(mesh, stone_ref, slot_order)

    # Enable Nanite strictly on eligible opaque architecture meshes (skip glass-bearing WallDecor/Counter & 16 books!)
    use_nanite = (name in R10_NANITE_ARCH) and ("ChapelGlass" not in slot_order)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", use_nanite)
    mesh.set_editor_property("nanite_settings", ns)
    MESH_SUB.set_nanite_settings(mesh, ns, True)

    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    for k in ("box_elems", "convex_elems", "sphere_elems", "sphyl_elems"):
        agg.set_editor_property(k, [])

    if row.get("complex_collision", False):
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        box_cnt = 0
    else:
        boxes = []
        for col in row.get("colliders", []):
            box = ue.KBoxElem()
            c = col.get("center", col.get("center_cm"))
            s = col.get("size", col.get("size_cm"))
            box.set_editor_property("center", ue.Vector(float(c[0]), float(c[1]), float(c[2])))
            box.set_editor_property("rotation", ue.Rotator(yaw=float(col.get("yaw", 0.0))))
            box.set_editor_property("x", float(s[0]))
            box.set_editor_property("y", float(s[1]))
            box.set_editor_property("z", float(s[2]))
            boxes.append(box)
        agg.set_editor_property("box_elems", boxes)
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        if boxes:
            cooked = ue.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
            ue.GeometryScript_Collision.set_simple_collision_of_static_mesh(
                cooked, mesh, ue.GeometryScriptSetSimpleCollisionOptions()
            )
        box_cnt = len(boxes)

    src_sha = hashlib.sha256(lod0_file.read_bytes()).hexdigest()
    ASSETS.set_metadata_tag(mesh, "MagicShopR10Sha", src_sha)
    imsa.save(mesh)
    return {
        "name": name,
        "lods": int(MESH_SUB.get_lod_count(mesh)),
        "nanite": use_nanite,
        "masonry_vcol_verts": painted,
        "collision_boxes": box_cnt,
        "slots": list(slot_bindings.keys()),
    }


def rebind_existing_repaired_arch(mats):
    """Update DarkWood/OiledOak/Brass/VelvetCrimson slots on non-rebuilt Repaired Architecture meshes
    (Shell wainscoting, Roof trusses, Stair, Joinery, Doors) so the entire shop shares one cohesive R10 palette!"""
    rebound = {}
    rebind_keys = {"DarkWood", "OiledOak", "Brass", "VelvetCrimson"}
    for pkg in REBIND_EXISTING_ARCH:
        sm = imsa.require(pkg)
        changed = []
        sm.modify()
        for idx, slot in enumerate(sm.static_materials):
            sname = str(slot.get_editor_property("imported_material_slot_name"))
            if sname not in rebind_keys:
                sname = str(slot.material_slot_name)
            if sname in rebind_keys and sname in mats:
                sm.set_material(idx, mats[sname])
                changed.append(sname)
        if changed:
            imsa.save(sm)
            rebound[sm.get_name()] = changed
    return rebound


def main():
    fast_mode = os.environ.get("R10_FAST_CALIBRATE", "0") == "1"
    books_only = os.environ.get("R10_BOOKS_ONLY", "0") == "1"
    backup_hashes = backup_content_files()
    if books_only:
        mat_dir = f"{imsa.ROOT_PKG}/Materials"
        mats = {"MagicBooks10": imsa.require(f"{mat_dir}/M_MagicBooks10")}
        stone_ref = StoneReference()
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        book_names = {f"SM_MagicBook_{i:02d}" for i in range(1, 17)}
        imported = []
        for row in manifest["assets"]:
            if row["name"] in book_names:
                rec = import_one_r10_mesh(row, mats, stone_ref)
                imported.append(rec)
                print(f"[R10-BOOK-REIMPORT] {rec['name']} lods={rec['lods']}")
        print(f"MAGICSHOP_R10_BOOKS_REIMPORT_OK count={len(imported)}")
        return
    if fast_mode:
        # Rebuild ONLY calibrated shaders (skipping re-import of unchanged 31 FBXs & 20 PNGs!)
        tex_dir = f"{imsa.ROOT_PKG}/Textures"
        mat_dir = f"{imsa.ROOT_PKG}/Materials"
        t_bk_c = imsa.require(f"{tex_dir}/T_MagicBooks16_BaseColor")
        t_bk_o = imsa.require(f"{tex_dir}/T_MagicBooks16_ORM")
        t_bk_n = imsa.require(f"{tex_dir}/T_MagicBooks16_Normal")
        t_bk_m = imsa.require(f"{tex_dir}/T_MagicBooks16_Mask")
        t_vl_c = imsa.require(f"{tex_dir}/T_MagicVelvet_Crimson_Color")
        t_vl_o = imsa.require(f"{tex_dir}/T_MagicVelvet_Crimson_ORM")
        t_vl_n = imsa.require(f"{tex_dir}/T_MagicVelvet_Crimson_Normal")
        build_cabinet_wood_family(mat_dir)
        build_weathered_bronze_material(mat_dir)
        build_runic_books16_material(mat_dir, t_bk_c, t_bk_o, t_bk_n, t_bk_m)
        build_velvet_r10(mat_dir, t_vl_c, t_vl_o, t_vl_n)
        imported, rebound = [], {}
        print("[R10b-FAST] Rebuilt calibrated CabinetWood, AntiqueBronze, RunicBooks16 & VelvetCrimson shaders")
    else:
        mats = build_all_r10_materials()
        stone_ref = StoneReference()
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        imported = []
        for row in manifest["assets"]:
            if row["name"] in R10_REIMPORT_NAMES:
                rec = import_one_r10_mesh(row, mats, stone_ref)
                imported.append(rec)
                print(f"[R10-IMPORT] {rec['name']:32s} lods={rec['lods']} nanite={rec['nanite']} slots={rec['slots']}")
        rebound = rebind_existing_repaired_arch(mats)
        print(f"[R10-REBIND] Updated cohesive cabinet wood/bronze on {len(rebound)} existing arch meshes")

    # Install updated Village_07_MagicShop into L_AbandonedVillage.umap & enforce strict audit PASS!
    plan = json.loads((SOURCE_VILLAGE / "layout.json").read_text(encoding="utf-8"))
    kit = json.loads((SOURCE_VILLAGE / "house-pieces.json").read_text(encoding="utf-8"))
    world = ue.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError(f"Could not load {LEVEL}")

    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem) or ue.new_object(ue.EditorActorSubsystem)
    install_report = install_magic_shop(actors, plan, kit)
    site = next(a for a in actors.get_all_level_actors() if "VillageMagicShop.Site" in map(str, a.tags))
    audit = run_audit(actors, site)
    install_report["audit"] = audit

    if audit["status"] != "PASS":
        (RUN_DIR / "r10_audit_failed.json").write_text(json.dumps(install_report, indent=2, ensure_ascii=False), encoding="utf-8")
        raise RuntimeError(f"MagicShop R10 audit FAILED ({audit['error_count']} errors): {audit['errors'][:10]}")

    if not ue.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError(f"Failed saving {LEVEL}")

    receipt = {
        "revision": "R10",
        "level": LEVEL,
        "backup_dir": str(BEFORE_DIR),
        "backup_files_count": len(backup_hashes),
        "r10_meshes_imported": len(imported),
        "rebound_existing_arch": rebound,
        "imported_meshes": imported,
        "install_report": install_report,
    }
    (RUN_DIR / "r10_install_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"MAGICSHOP_R10_COMPLETE meshes={len(imported)} books={install_report['total_custom_books']} "
        f"ruin_books={install_report['ruined_scattered_books']} lights={install_report['interior_lights']} "
        f"audit={audit['status']} errors={audit['error_count']}"
    )


if __name__ == "__main__":
    main()
