"""UE 5.8 headless importer + SM6 shader author for HedgeMaze Real Treasure Chest & Cyan Vortex Portal.

Imports under AlwaysCook directories (zero DefaultGame.ini changes required):
  1) /Game/Dungeons/HedgeMaze/RealChest20261230/
       Materials/M_HM_Gem_Gold    (SM6 faceted Imperial Amber-Topaz PBR + dispersion fire)
       Materials/M_HM_Gem_Purple  (SM6 faceted Royal Amethyst PBR + dispersion fire)
       Materials/M_HM_Gem_Green   (SM6 faceted Gothic Emerald PBR + dispersion fire)
       Meshes/SM_HM_RealChest_Base (3-LOD Non-Nanite, UCX collision, 7 slots bound)
       Meshes/SM_HM_RealChest_Lid  (3-LOD Non-Nanite, rear hinge origin, 2 slots bound)
  2) /Game/Dungeons/PurpleVortexPortal20261213/Materials/
       M_CyanVortex_Core   (1:1 HLSL parity with M_PurpleVortex_Core in Arcane Cyan palette)
       M_CyanVortex_Mist   (1:1 HLSL parity with M_PurpleVortex_Mist in Arcane Cyan palette)
       M_CyanVortex_Motes  (1:1 HLSL parity with M_PurpleVortex_Motes in Arcane Cyan palette)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BUILD_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/Build")
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue  # noqa: E402

# Mandatory V4.2 admission guard before touching any UE assets!
ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as ue  # noqa: E402

SRC_DIR = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/RealChestAndCyanPortal_20261230"
)
RECEIPT_PATH = SRC_DIR / "ue_import_receipt.json"

CHEST_ROOT = "/Game/Dungeons/HedgeMaze/RealChest20261230"
CHEST_MESH_DIR = f"{CHEST_ROOT}/Meshes"
CHEST_MAT_DIR = f"{CHEST_ROOT}/Materials"
VORTEX_MAT_DIR = "/Game/Dungeons/PurpleVortexPortal20261213/Materials"

MEL = ue.MaterialEditingLibrary
EAL = ue.EditorAssetLibrary
AT = ue.AssetToolsHelpers.get_asset_tools()
SMES = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)


def create_or_reset_material(pkg_dir: str, name: str, blend_mode, shading_model, two_sided: bool = False):
    EAL.make_directory(pkg_dir)
    pkg = f"{pkg_dir}/{name}"
    if EAL.does_asset_exist(pkg):
        mat = ue.load_asset(pkg)
    else:
        mat = AT.create_asset(name, pkg_dir, ue.Material, ue.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", shading_model)
    mat.set_editor_property("two_sided", two_sided)
    if blend_mode == ue.BlendMode.BLEND_OPAQUE:
        try:
            mat.set_editor_property("used_with_static_lighting", True)
        except Exception:
            pass
    try:
        mat.set_editor_property("enable_responsive_aa", False)
    except Exception:
        pass
    return mat


def make_custom_input(name: str):
    inp = ue.CustomInput()
    inp.set_editor_property("input_name", name)
    return inp


def connect_eye_adapt_inverse(mat, src_expr, x: int, y: int) -> None:
    try:
        eye_inv = MEL.create_material_expression(mat, ue.MaterialExpressionEyeAdaptationInverse, x, y)
        in_names = MEL.get_material_expression_input_names(eye_inv)
        if in_names:
            MEL.connect_material_expressions(src_expr, "", eye_inv, str(in_names[0]))
            MEL.connect_material_property(eye_inv, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
            return
    except Exception as exc:
        ue.log_warning(f"EyeAdaptationInverse fallback: {exc}")
    MEL.connect_material_property(src_expr, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)


def make_depth_fade(mat, fade_dist: float, x: int, y: int):
    df = MEL.create_material_expression(mat, ue.MaterialExpressionDepthFade, x, y)
    c_dist = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, x - 180, y + 60)
    c_dist.set_editor_property("r", fade_dist)
    MEL.connect_material_expressions(c_dist, "", df, "FadeDistance")
    return df


# =============================================================================
# 1. Finely Faceted Jeweler's Gemstone SM6 PBR Materials (Gold / Purple / Green)
# =============================================================================

def build_gem_material(
    name: str,
    deep_rgb: tuple[float, float, float],
    mid_rgb: tuple[float, float, float],
    fire_rgb: tuple[float, float, float],
    emissive_strength: float,
):
    """Photorealistic dark-fantasy cut gemstone shader (deep translucent-feeling core + razor-sharp facet dispersion fire!)."""
    mat = create_or_reset_material(
        CHEST_MAT_DIR,
        name,
        ue.BlendMode.BLEND_OPAQUE,
        ue.MaterialShadingModel.MSM_DEFAULT_LIT,
        two_sided=False,
    )

    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -900, -180)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -900, -60)
    wpos = MEL.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -900, 60)

    # Museum-grade dark-fantasy cut gemstone optics:
    # - True per-facet directional contrast: adjacent cut facets drop to rich velvet-dark core shadows
    #   while illuminated crown/bezel facets catch saturated translucent-feeling light + white-tinted diamond glints!
    # - ZERO flat ambient glow (emissive driven strictly by sharp internal reflection glints & grazing Fresnel)
    hlsl_base = f"""
float3 N = normalize(Nws);
float3 V = normalize(Vws);
float ndotv = saturate(abs(dot(N, V)));
float fres = pow(1.0 - ndotv, 3.8);

// Multi-directional sharp internal pavilion reflections & facet fire
float3 R = reflect(-V, N);
float facetHash = frac(sin(dot(floor(N * 24.0 + 0.5), float3(12.9898, 78.233, 37.719))) * 43758.5453);
float3 L1 = normalize(float3( 0.45, -0.42, 0.79));
float3 L2 = normalize(float3(-0.62,  0.50, 0.60));
float3 L3 = normalize(float3( 0.14,  0.76, 0.63));
float keyFacet = saturate(dot(N, L1) * 0.68 + dot(N, L2) * 0.32);
float glint1 = pow(saturate(dot(R, L1)), 28.0);
float glint2 = pow(saturate(dot(R, L2)), 32.0);
float glint3 = pow(saturate(dot(R, L3)), 22.0);
float sharpSparkle = saturate(glint1 * 1.35 + glint2 * 1.15 + glint3 * 0.75);

// High-contrast dark-velvet vs jewel-lit facet variation (eliminates flat matte candy/plastic look!)
float facetLit = saturate(pow(keyFacet, 1.35) * (0.45 + 0.75 * facetHash));
float internalRefract = smoothstep(0.32, 0.92, ndotv) * (0.25 + 0.75 * facetHash);

float3 cDeep = float3({deep_rgb[0]:.4f}, {deep_rgb[1]:.4f}, {deep_rgb[2]:.4f});
float3 cMid  = float3({mid_rgb[0]:.4f}, {mid_rgb[1]:.4f}, {mid_rgb[2]:.4f});
float3 cFire = float3({fire_rgb[0]:.4f}, {fire_rgb[1]:.4f}, {fire_rgb[2]:.4f});

// Velvet deep crystal core -> saturated refracted midtone on lit facets -> white-hot dispersion fire on sharp glints
float3 baseCol = lerp(cDeep, cMid, saturate(0.08 + 0.78 * facetLit + 0.20 * internalRefract));
baseCol = lerp(baseCol, cFire, saturate(fres * 0.42 + sharpSparkle * 0.95));

// Emissive STRICTLY in internal facet glints + subtle velvet internal caustics (ZERO uniform flat wash!)
float3 emCol = cMid * (0.045 * facetLit * internalRefract)
             + cFire * ((0.18 * fres + 1.85 * sharpSparkle) * {emissive_strength:.3f})
             + float3(1.0, 0.98, 0.96) * (pow(sharpSparkle, 2.2) * 0.55 * {emissive_strength:.3f});
return float4(baseCol, max(0.0, dot(emCol, float3(0.333, 0.333, 0.334))));
"""
    custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -560, -80)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", f"{name}_CrystalHLSL")
    custom.set_editor_property("code", hlsl_base.strip())
    custom.set_editor_property(
        "inputs",
        [make_custom_input("Nws"), make_custom_input("Vws"), make_custom_input("WPos")],
    )
    MEL.connect_material_expressions(nrm, "", custom, "Nws")
    MEL.connect_material_expressions(cam, "", custom, "Vws")
    MEL.connect_material_expressions(wpos, "", custom, "WPos")

    mask_rgb = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, -280, -140)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    MEL.connect_material_expressions(custom, "", mask_rgb, "")

    mask_a = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, -280, 60)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    MEL.connect_material_expressions(custom, "", mask_a, "")

    MEL.connect_material_property(mask_rgb, "", ue.MaterialProperty.MP_BASE_COLOR)

    em_mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -60, 20)
    MEL.connect_material_expressions(mask_rgb, "", em_mul, "A")
    MEL.connect_material_expressions(mask_a, "", em_mul, "B")
    MEL.connect_material_property(em_mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    # Mirror-sharp faceted jewel optics (high specular + crisp refractive glint + ultra-low roughness 0.018!)
    c_met = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -260, -280)
    c_met.set_editor_property("r", 0.24)
    MEL.connect_material_property(c_met, "", ue.MaterialProperty.MP_METALLIC)

    c_spec = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -260, -220)
    c_spec.set_editor_property("r", 1.0)
    MEL.connect_material_property(c_spec, "", ue.MaterialProperty.MP_SPECULAR)

    c_rough = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -260, 180)
    c_rough.set_editor_property("r", 0.018)
    MEL.connect_material_property(c_rough, "", ue.MaterialProperty.MP_ROUGHNESS)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def build_hero_gold_coin_material():
    """M_HM_GoldCoin_Hero: Rich burnished antique 24K hammered sovereign gold matching M_CAV_GoldCoinPile_POM
    + subtle EyeAdaptationInverse-stabilized golden treasure shimmer & twinkling coin-rim micro-glints!

    Zero texture dependencies; enclosed watertight when lid is closed (0 leak), gleams vividly when opened!
    """
    mat = create_or_reset_material(
        CHEST_MAT_DIR,
        "M_HM_GoldCoin_Hero",
        ue.BlendMode.BLEND_OPAQUE,
        ue.MaterialShadingModel.MSM_DEFAULT_LIT,
        two_sided=False,
    )

    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -880, -140)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -880, -20)
    wpos = MEL.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -880, 100)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -880, 240)

    hlsl_coin = r"""
float3 N = normalize(Nws);
float3 V = normalize(Vws);
float ndotv = saturate(abs(dot(N, V)));

// Smooth continuous antique minting patina (ZERO hard voxel/grid seams slicing across coins!)
float p1 = 0.5 + 0.5 * sin(WPos.x * 0.37 + WPos.y * 0.29 + sin(WPos.z * 0.53) * 1.4);
float p2 = 0.5 + 0.5 * cos(WPos.x * 0.23 - WPos.y * 0.41 + WPos.z * 0.31);
float patina = saturate(p1 * 0.62 + p2 * 0.38);
float microGrain = 0.5 + 0.5 * sin(dot(WPos * 2.1, float3(1.7, 2.3, 1.3)));
// Raised rim / stamped edge catch (sloped normals get brighter worn gold polish; flat recesses deeper antique bronze-gold)
float edgePolish = saturate(1.0 - abs(N.z) * 0.58 + (1.0 - ndotv) * 0.32);

float3 cAntiqueGold  = float3(0.54, 0.31, 0.032);
float3 cSovereign24K = float3(0.94, 0.64, 0.095);
float3 cBurnishedRim = float3(1.00, 0.80, 0.220);

float3 col = lerp(cAntiqueGold, cSovereign24K, saturate(0.32 + 0.50 * patina + 0.18 * microGrain));
col = lerp(col, cBurnishedRim, saturate(edgePolish * 0.48));

// Roughness: crisp hammered 24K gold metal (0.14 on polished rims -> 0.29 in antique stamped pockets)
float rough = lerp(0.29, 0.14, saturate(edgePolish * 0.72 + patina * 0.28));
return float4(col, rough);
"""
    custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, -60)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "BurnishedGoldCoinHLSL")
    custom.set_editor_property("code", hlsl_coin.strip())
    custom.set_editor_property(
        "inputs",
        [make_custom_input("Nws"), make_custom_input("Vws"), make_custom_input("WPos")],
    )
    MEL.connect_material_expressions(nrm, "", custom, "Nws")
    MEL.connect_material_expressions(cam, "", custom, "Vws")
    MEL.connect_material_expressions(wpos, "", custom, "WPos")

    # Rich 24K sovereign-gold treasure gleam & razor-sharp metallic rim glints (ZERO white/cream wash, ZERO grid cuts!)
    hlsl_gleam = r"""
float3 N = normalize(Nws);
float3 V = normalize(Vws);
float3 R = reflect(-V, N);
float ndotv = saturate(abs(dot(N, V)));
float fres = pow(1.0 - ndotv, 3.6);

// Smooth travelling golden shimmer wave (continuous across coin curves, zero blocky cells!)
float shimmerA = 0.5 + 0.5 * sin(T * 1.65 + WPos.x * 0.12 + WPos.y * 0.085 + sin(WPos.z * 0.22));
float shimmerB = 0.5 + 0.5 * cos(T * 2.25 - WPos.x * 0.19 + WPos.y * 0.145);
float aliveWave = 0.68 + 0.32 * (shimmerA * 0.6 + shimmerB * 0.4);

// Razor-sharp curved-rim metallic glints catching overhead golden radiance
float3 L1 = normalize(float3( 0.38, -0.34, 0.86));
float3 L2 = normalize(float3(-0.52,  0.46, 0.72));
float3 L3 = normalize(float3( 0.16,  0.62, 0.77));
float glint = pow(saturate(dot(R, L1)), 42.0) * 1.25
            + pow(saturate(dot(R, L2)), 48.0) * 0.95
            + pow(saturate(dot(R, L3)), 36.0) * 0.65;
float upSheen = saturate(N.z * 0.65 + 0.35);

// Deep saturated 24K amber-gold tint preserves lush metallic gold under ACES Filmic (never desaturates to cream-white!)
float3 cDeepGold  = float3(0.95, 0.46, 0.022);
float3 cGlintGold = float3(1.00, 0.68, 0.095);
return (cDeepGold * (0.042 * upSheen + 0.15 * fres) + cGlintGold * (glint * 0.58)) * aliveWave;
"""
    cust_em = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, 180)
    cust_em.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_em.set_editor_property("description", "GoldCoinTreasureGleamHLSL")
    cust_em.set_editor_property("code", hlsl_gleam.strip())
    cust_em.set_editor_property(
        "inputs",
        [make_custom_input("Nws"), make_custom_input("Vws"), make_custom_input("WPos"), make_custom_input("T")],
    )
    MEL.connect_material_expressions(nrm, "", cust_em, "Nws")
    MEL.connect_material_expressions(cam, "", cust_em, "Vws")
    MEL.connect_material_expressions(wpos, "", cust_em, "WPos")
    MEL.connect_material_expressions(tm, "", cust_em, "T")
    connect_eye_adapt_inverse(mat, cust_em, -200, 180)

    mask_rgb = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, -260, -120)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    MEL.connect_material_expressions(custom, "", mask_rgb, "")
    MEL.connect_material_property(mask_rgb, "", ue.MaterialProperty.MP_BASE_COLOR)

    mask_a = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, -260, 40)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    MEL.connect_material_expressions(custom, "", mask_a, "")
    MEL.connect_material_property(mask_a, "", ue.MaterialProperty.MP_ROUGHNESS)

    c_met = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -260, -240)
    c_met.set_editor_property("r", 0.96)
    MEL.connect_material_property(c_met, "", ue.MaterialProperty.MP_METALLIC)

    c_spec = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -260, -180)
    c_spec.set_editor_property("r", 0.85)
    MEL.connect_material_property(c_spec, "", ue.MaterialProperty.MP_SPECULAR)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 2. Cyan Vortex Portal Zero-Texture SM6 HLSL Materials (1:1 Purple Parity!)
# =============================================================================

def build_cyan_vortex_core():
    """M_CyanVortex_Core: 1:1 HLSL parity with M_PurpleVortex_Core in Arcane Cyan / Abyssal Teal palette."""
    mat = create_or_reset_material(
        VORTEX_MAT_DIR,
        "M_CyanVortex_Core",
        ue.BlendMode.BLEND_TRANSLUCENT,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -920, -140)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -920, -20)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -920, 100)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -920, 240)
    p_int.set_editor_property("parameter_name", "VortexIntensity")
    p_int.set_editor_property("default_value", 1.0)

    hlsl_code = r"""
float2 p = (UV - 0.5) * 2.0;
float r = length(p);
float ang = atan2(p.y, p.x);

float t1 = Time * 0.68;
float t2 = Time * 1.05;

float logR = log(r + 0.20);
float swirlA = ang + 4.2 * logR - t1 * 0.95;
float swirlB = ang + 2.3 * logR - t2 * 0.58;
float2 spUv1 = float2(cos(swirlA), sin(swirlA)) * (r * 2.2 + 0.35);
float2 spUv2 = float2(cos(swirlB), sin(swirlB)) * (r * 3.1 + 0.25);

float2 q1 = spUv1 * 1.45 + float2(t1 * 0.35, -t1 * 0.28);
float f1 = sin(q1.x * 1.7 + cos(q1.y * 1.9 + t1 * 0.6)) * cos(q1.y * 1.6 - sin(q1.x * 1.8 - t1 * 0.5)) * 0.5 + 0.5;
float2 q2 = float2(spUv2.x * 2.3 - spUv2.y * 1.5, spUv2.x * 1.5 + spUv2.y * 2.3) + float2(-t2 * 0.42, t1 * 0.31) + (f1 - 0.5) * 1.65;
float f2 = sin(q2.x * 1.9 + cos(q2.y * 2.1 - t2 * 0.7)) * cos(q2.y * 2.0 - sin(q2.x * 1.7 + t1 * 0.65)) * 0.5 + 0.5;
float2 q3 = float2(p.x * 3.4 + p.y * 2.1, -p.x * 2.1 + p.y * 3.4) + float2(cos(t1 * 0.4), sin(t1 * 0.4)) * 0.8 + (f2 - 0.5) * 1.85;
float f3 = sin(q3.x * 2.2 + cos(q3.y * 2.4 + t2 * 0.5)) * cos(q3.y * 2.1 - sin(q3.x * 2.3 - t1 * 0.4)) * 0.5 + 0.5;
float2 q4 = p * 5.8 + float2(f1 - f2, f2 - f3) * 2.2 - float2(t1 * 0.5, t2 * 0.4);
float f4 = sin(q4.x + cos(q4.y * 1.3)) * cos(q4.y - sin(q4.x * 1.2)) * 0.5 + 0.5;

float nebula = f1 * 0.42 + f2 * 0.32 + f3 * 0.18 + f4 * 0.08;
float armWave1 = 0.5 + 0.5 * sin(swirlA * 2.0 + (nebula - 0.5) * 3.4);
float armWave2 = 0.5 + 0.5 * sin(swirlA * 3.0 - (f2 - 0.5) * 2.8 + r * 2.2);
float armMain = pow(saturate(armWave1 * 0.62 + armWave2 * 0.38), 1.65) * (0.45 + 0.85 * nebula);

float ridge = pow(saturate(armWave1 * nebula * 1.28), 3.4);
float fineSilk = pow(saturate(armWave2 * f3 * 1.32), 4.2) * (1.0 - smoothstep(0.58, 0.90, r));

float edgeTurb = (nebula * 0.65 + f3 * 0.35 - 0.5) * 0.24;
float rw = r + edgeTurb;

float eyeVoid = smoothstep(0.19, 0.45, rw);
float eyeRing = exp(-pow((rw - 0.37) / 0.10, 2.0)) * (0.55 + 0.65 * nebula);
float outerCloudFade = 1.0 - smoothstep(0.54, 0.94, rw);

float2 starGrid = float2(ang * 10.0 + logR * 11.0 - t1 * 0.85, r * 28.0 - t2 * 0.65);
float2 sg = frac(starGrid) - 0.5;
float starHash = frac(sin(dot(floor(starGrid), float2(127.1, 311.7))) * 43758.5453);
float starDot = smoothstep(0.19, 0.03, length(sg)) * step(0.87, starHash) * eyeVoid * outerCloudFade;

// Photorealistic Arcane Cyan palette: obsidian-teal void -> abyssal teal -> deep cyan -> luminous turquoise -> ice aqua veins
float3 cVoid        = float3(0.002, 0.011, 0.015);
float3 cAbyssTeal   = float3(0.008, 0.135, 0.195);
float3 cDeepCyan    = float3(0.022, 0.385, 0.515);
float3 cArcaneCyan  = float3(0.085, 0.785, 0.915);
float3 cIceAqua     = float3(0.560, 0.965, 1.000);

float bodyMask = eyeVoid * outerCloudFade;
float3 col = cVoid;
col = lerp(col, cAbyssTeal, saturate(bodyMask * (0.65 + 0.55 * nebula)));
col = lerp(col, cDeepCyan, saturate(bodyMask * armMain * 1.15));
col += cArcaneCyan * (bodyMask * armMain * 0.82 + eyeRing * 0.58);
col += cIceAqua * (bodyMask * ridge * 1.15 + fineSilk * 0.85 + starDot * 1.45);

float outerSmoke = smoothstep(0.46, 0.72, rw) * (1.0 - smoothstep(0.72, 0.96, rw)) * pow(nebula, 1.35);
col += cDeepCyan * outerSmoke * 0.55;

float pulse = 0.94 + 0.06 * sin(Time * 1.8 + r * 2.6);
col *= pulse * max(0.0, Intensity);

float vcSoft = pow(saturate(VC.r), 1.45);
float voidCoreAlpha = (1.0 - smoothstep(0.48, 0.84, rw)) * 0.96;
float wispAlpha = saturate((armMain * 0.85 + nebula * 0.42 + outerSmoke * 0.65) * (1.0 - smoothstep(0.62, 0.94, rw)));
float alpha = saturate(max(voidCoreAlpha, wispAlpha) * vcSoft * saturate(Intensity));

return float4(col, alpha);
"""
    custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, -40)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "CyanVortexCoreHLSL")
    custom.set_editor_property("code", hlsl_code.strip())
    custom.set_editor_property(
        "inputs",
        [make_custom_input("UV"), make_custom_input("Time"), make_custom_input("VC"), make_custom_input("Intensity")],
    )
    MEL.connect_material_expressions(uv, "", custom, "UV")
    MEL.connect_material_expressions(tm, "", custom, "Time")
    MEL.connect_material_expressions(vc, "", custom, "VC")
    MEL.connect_material_expressions(p_int, "", custom, "Intensity")

    mask_rgb = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, -260, -100)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    MEL.connect_material_expressions(custom, "", mask_rgb, "")

    mask_a = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, -260, 80)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    MEL.connect_material_expressions(custom, "", mask_a, "")

    em_gain = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -80, -100)
    c_gain = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -240, -200)
    c_gain.set_editor_property("r", 1.48)
    MEL.connect_material_expressions(mask_rgb, "", em_gain, "A")
    MEL.connect_material_expressions(c_gain, "", em_gain, "B")
    connect_eye_adapt_inverse(mat, em_gain, 100, -100)

    df = make_depth_fade(mat, 28.0, -80, 120)
    op_mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, 100, 80)
    MEL.connect_material_expressions(mask_a, "", op_mul, "A")
    MEL.connect_material_expressions(df, "", op_mul, "B")
    MEL.connect_material_property(op_mul, "", ue.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def build_cyan_vortex_mist():
    """M_CyanVortex_Mist: Soft billowing deep-teal/aqua rim vapor & floor-hugging mist."""
    mat = create_or_reset_material(
        VORTEX_MAT_DIR,
        "M_CyanVortex_Mist",
        ue.BlendMode.BLEND_ADDITIVE,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -860, -160)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -860, -40)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -860, 80)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -860, 200)
    p_int.set_editor_property("parameter_name", "VortexIntensity")
    p_int.set_editor_property("default_value", 1.0)
    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -860, 310)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -860, 410)

    hlsl_code = r"""
float2 u = UV;
float t = Time * 0.36;
float2 q1 = lerp(float2(u.x * 6.28318 * 3.0 - t * 0.95, u.y * 4.5 - t * 0.55),
                 float2(u.x * 4.8 + sin(t * 0.45) * 0.55, u.y * 4.2 - t * 0.65), VC.g);
float2 q2 = lerp(float2(u.x * 6.28318 * 5.0 + t * 0.72, u.y * 7.8 + t * 0.42),
                 float2(u.x * 8.2 - t * 0.48, u.y * 6.8 - t * 0.95), VC.g);

float n1 = sin(q1.x + cos(q1.y * 1.4 + t)) * cos(q1.y - sin(q1.x * 0.85 - t * 0.65)) * 0.5 + 0.5;
float n2 = sin(q2.x - sin(q2.y * 1.2 - t * 0.85)) * cos(q2.y + cos(q2.x * 0.95 + t * 0.55)) * 0.5 + 0.5;
float mist = pow(saturate(n1 * 0.58 + n2 * 0.42), 2.15);

float ndotv = abs(dot(normalize(Nws), normalize(Vws)));
float angleSoft = lerp(pow(smoothstep(0.08, 0.72, ndotv), 1.15), 1.0, VC.g);
float vcMask = smoothstep(0.08, 0.82, VC.r + (n1 - 0.5) * 0.24) * pow(saturate(VC.r), 1.35);

float3 cDeep = float3(0.018, 0.265, 0.365);
float3 cSoft = float3(0.165, 0.785, 0.910);
float3 col = lerp(cDeep, cSoft, mist * 0.72);
float strength = mist * vcMask * angleSoft * lerp(0.35, 0.42, VC.g) * max(0.0, Intensity);
return col * strength;
"""
    custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -500, -40)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "CyanVortexMistHLSL")
    custom.set_editor_property("code", hlsl_code.strip())
    custom.set_editor_property(
        "inputs",
        [
            make_custom_input("UV"),
            make_custom_input("Time"),
            make_custom_input("VC"),
            make_custom_input("Intensity"),
            make_custom_input("Nws"),
            make_custom_input("Vws"),
        ],
    )
    MEL.connect_material_expressions(uv, "", custom, "UV")
    MEL.connect_material_expressions(tm, "", custom, "Time")
    MEL.connect_material_expressions(vc, "", custom, "VC")
    MEL.connect_material_expressions(p_int, "", custom, "Intensity")
    MEL.connect_material_expressions(nrm, "", custom, "Nws")
    MEL.connect_material_expressions(cam, "", custom, "Vws")

    df = make_depth_fade(mat, 36.0, -240, 120)
    mul_df = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -60, -20)
    MEL.connect_material_expressions(custom, "", mul_df, "A")
    MEL.connect_material_expressions(df, "", mul_df, "B")
    connect_eye_adapt_inverse(mat, mul_df, 120, -20)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def build_cyan_vortex_motes():
    """M_CyanVortex_Motes: GPU-animated spiraling turquoise/ice-aqua dust sparks (0 CPU tick!)."""
    mat = create_or_reset_material(
        VORTEX_MAT_DIR,
        "M_CyanVortex_Motes",
        ue.BlendMode.BLEND_ADDITIVE,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -860, -160)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -860, -40)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -860, 80)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -860, 200)
    p_int.set_editor_property("parameter_name", "VortexIntensity")
    p_int.set_editor_property("default_value", 1.0)

    em_code = r"""
float2 d = (UV - 0.5) * 2.0;
float r = length(d);
float glow = exp(-r * r * 9.0) * smoothstep(1.0, 0.15, r);
float twinkle = 0.38 + 0.62 * pow(0.5 + 0.5 * sin(Time * (2.6 + VC.g * 3.8) + VC.r * 37.0), 2.0);
float3 cTeal = float3(0.10, 0.78, 0.92);
float3 cAqua = float3(0.68, 0.98, 1.00);
float3 col = lerp(cTeal, cAqua, VC.b * 0.72);
return col * glow * twinkle * 1.58 * max(0.0, Intensity);
"""
    em_custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -500, -100)
    em_custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    em_custom.set_editor_property("description", "CyanMotesEmissiveHLSL")
    em_custom.set_editor_property("code", em_code.strip())
    em_custom.set_editor_property(
        "inputs",
        [make_custom_input("UV"), make_custom_input("Time"), make_custom_input("VC"), make_custom_input("Intensity")],
    )
    MEL.connect_material_expressions(uv, "", em_custom, "UV")
    MEL.connect_material_expressions(tm, "", em_custom, "Time")
    MEL.connect_material_expressions(vc, "", em_custom, "VC")
    MEL.connect_material_expressions(p_int, "", em_custom, "Intensity")
    connect_eye_adapt_inverse(mat, em_custom, -120, -100)

    wpo_code = r"""
float ph = VC.r * 6.28318;
float spd = 0.65 + VC.g * 0.95;
float dx = sin(Time * spd + ph) * 10.0;
float dy = cos(Time * spd * 1.15 + ph * 1.7) * 14.0;
float dz = sin(Time * spd * 0.85 + ph * 2.3) * 18.0;
return float3(dx, dy, dz);
"""
    wpo_custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -480, 140)
    wpo_custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    wpo_custom.set_editor_property("description", "CyanMotesWpoHLSL")
    wpo_custom.set_editor_property("code", wpo_code.strip())
    wpo_custom.set_editor_property("inputs", [make_custom_input("Time"), make_custom_input("VC")])
    MEL.connect_material_expressions(tm, "", wpo_custom, "Time")
    MEL.connect_material_expressions(vc, "", wpo_custom, "VC")
    MEL.connect_material_property(wpo_custom, "", ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 3. Articulated HedgeMaze Real Treasure Chest 3-LOD StaticMesh Importer
# =============================================================================

def import_chest_mesh_with_lods(
    asset_name: str,
    lod0_fbx: Path,
    lod1_fbx: Path,
    lod2_fbx: Path,
    mat_map: dict[str, object],
    has_ucx_collision: bool,
) -> dict:
    EAL.make_directory(CHEST_MESH_DIR)
    opts = ue.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_as_skeletal", False)
    opts.static_mesh_import_data.set_editor_property("combine_meshes", True)
    opts.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    opts.static_mesh_import_data.set_editor_property("one_convex_hull_per_ucx", True)
    opts.static_mesh_import_data.set_editor_property(
        "normal_import_method", ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    )

    task = ue.AssetImportTask()
    task.filename = str(lod0_fbx)
    task.destination_path = CHEST_MESH_DIR
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    AT.import_asset_tasks([task])

    pkg = f"{CHEST_MESH_DIR}/{asset_name}"
    sm = ue.load_asset(pkg)
    if not isinstance(sm, ue.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh: {pkg}")

    # Articulated interactive prop with focus outline stencil + smooth lid hinge -> Non-Nanite 3-LOD!
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    # Import LOD1 & LOD2 cleanly and set explicit LOD screen sizes (UE 5.8: NEVER set non-existent StaticMesh.auto_compute_lod_screen_size!)
    lod1_idx = SMES.import_lod(sm, 1, str(lod1_fbx))
    lod2_idx = SMES.import_lod(sm, 2, str(lod2_fbx))
    if not SMES.set_lod_screen_sizes(sm, [1.0, 0.34, 0.14]):
        ue.log_warning(f"set_lod_screen_sizes returned False on {asset_name}")

    # Bind every material slot strictly by imported_material_slot_name / material_slot_name (robust against FBX/Interchange order)
    bound_slots = []
    static_mats = sm.get_editor_property("static_materials")
    for idx, slot in enumerate(static_mats):
        imp_name = ""
        try:
            imp_name = str(slot.get_editor_property("imported_material_slot_name"))
        except Exception:
            pass
        slot_name = str(slot.get_editor_property("material_slot_name"))
        target_mat = None
        for cand in (imp_name, slot_name, imp_name.split(".")[0], slot_name.split(".")[0]):
            if cand and cand in mat_map:
                target_mat = mat_map[cand]
                break
        if target_mat is None:
            for k, v in mat_map.items():
                if k in imp_name or k in slot_name:
                    target_mat = v
                    break
        if target_mat is None:
            raise RuntimeError(f"Unmapped material slot imp={imp_name!r} slot={slot_name!r} on {asset_name}! Known: {list(mat_map.keys())}")
        sm.set_material(idx, target_mat)
        bound_slots.append({"index": idx, "slot_name": slot_name, "material": target_mat.get_path_name()})

    if has_ucx_collision:
        if int(SMES.get_simple_collision_count(sm)) == 0:
            box = ue.KBoxElem()
            box.set_editor_property("center", ue.Vector(2.6, 0.0, 35.9))
            box.set_editor_property("rotation", ue.Rotator(0.0, 0.0, 0.0))
            box.set_editor_property("x", 69.8)
            box.set_editor_property("y", 115.0)
            box.set_editor_property("z", 71.8)
            body = sm.get_editor_property("body_setup")
            agg = body.get_editor_property("agg_geom")
            agg.set_editor_property("box_elems", [box])
            body.set_editor_property("agg_geom", agg)
    else:
        # Tight vaulted lid box for QueryOnly raycasts (works cleanly for both simple & complex visibility traces)
        if int(SMES.get_simple_collision_count(sm)) == 0:
            box = ue.KBoxElem()
            box.set_editor_property("center", ue.Vector(29.4, 0.0, 12.0))
            box.set_editor_property("rotation", ue.Rotator(0.0, 0.0, 0.0))
            box.set_editor_property("x", 59.7)
            box.set_editor_property("y", 106.9)
            box.set_editor_property("z", 26.2)
            body = sm.get_editor_property("body_setup")
            agg = body.get_editor_property("agg_geom")
            agg.set_editor_property("box_elems", [box])
            body.set_editor_property("agg_geom", agg)

    EAL.save_loaded_asset(sm, only_if_is_dirty=False)
    b = sm.get_bounding_box()
    lod_cnt = int(SMES.get_lod_count(sm))
    def safe_tris(lvl: int) -> int:
        try:
            return int(SMES.get_number_triangles(sm, lvl)) if lod_cnt > lvl else 0
        except Exception:
            return -1
    return {
        "asset_path": sm.get_path_name(),
        "lod_count": lod_cnt,
        "lod_imports": [int(lod1_idx), int(lod2_idx)],
        "lod0_tris": safe_tris(0),
        "lod1_tris": safe_tris(1),
        "lod2_tris": safe_tris(2),
        "simple_collision_count": int(SMES.get_simple_collision_count(sm)),
        "bounds_min": [round(float(b.min.x), 2), round(float(b.min.y), 2), round(float(b.min.z), 2)],
        "bounds_max": [round(float(b.max.x), 2), round(float(b.max.y), 2), round(float(b.max.z), 2)],
        "materials": bound_slots,
    }


def load_required(path: str):
    obj = ue.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return obj


def main() -> None:
    # 1. Build 3 richly faceted photorealistic dark-fantasy jeweler's gem materials + dedicated 24K Hero Gold Coin material
    m_gem_gold = build_gem_material(
        "M_HM_Gem_Gold",
        deep_rgb=(0.14, 0.042, 0.002),
        mid_rgb=(0.68, 0.34, 0.015),
        fire_rgb=(1.00, 0.90, 0.44),
        emissive_strength=0.34,
    )
    m_gem_purple = build_gem_material(
        "M_HM_Gem_Purple",
        deep_rgb=(0.032, 0.002, 0.092),
        mid_rgb=(0.24, 0.018, 0.54),
        fire_rgb=(0.94, 0.58, 1.00),
        emissive_strength=0.36,
    )
    m_gem_green = build_gem_material(
        "M_HM_Gem_Green",
        deep_rgb=(0.002, 0.044, 0.016),
        mid_rgb=(0.010, 0.30, 0.105),
        fire_rgb=(0.52, 1.00, 0.70),
        emissive_strength=0.34,
    )
    m_coin_hero = build_hero_gold_coin_material()

    # 2. Load approved ChestSerpent & GoldCoinPile POM materials
    m_chest = load_required("/Game/Monsters/MineZombies/ChestSerpent/Materials/M_ChestSerpent_Chest")
    m_iron = load_required("/Game/Monsters/MineZombies/ChestSerpent/Materials/M_ChestSerpent_ParasiticRoot")
    m_coin_pom = load_required("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Materials/M_CAV_GoldCoinPile_POM")

    mat_map = {
        "M_ChestSerpent_Chest": m_chest,
        "M_ChestSerpent_ParasiticRoot": m_iron,
        "M_CAV_GoldCoinPile_POM": m_coin_pom,
        "M_CAV_GoldCoinHero": m_coin_hero,
        "M_HM_Gem_Gold": m_gem_gold,
        "M_HM_Gem_Purple": m_gem_purple,
        "M_HM_Gem_Green": m_gem_green,
    }

    # 3. Import articulated 3-LOD Real Chest Base & Lid
    base_info = import_chest_mesh_with_lods(
        "SM_HM_RealChest_Base",
        SRC_DIR / "SM_HM_RealChest_Base_LOD0.fbx",
        SRC_DIR / "SM_HM_RealChest_Base_LOD1.fbx",
        SRC_DIR / "SM_HM_RealChest_Base_LOD2.fbx",
        mat_map,
        has_ucx_collision=True,
    )
    lid_info = import_chest_mesh_with_lods(
        "SM_HM_RealChest_Lid",
        SRC_DIR / "SM_HM_RealChest_Lid_LOD0.fbx",
        SRC_DIR / "SM_HM_RealChest_Lid_LOD1.fbx",
        SRC_DIR / "SM_HM_RealChest_Lid_LOD2.fbx",
        mat_map,
        has_ucx_collision=False,
    )

    # 4. Build Cyan Vortex Portal zero-texture SM6 HLSL materials
    m_cyan_core = build_cyan_vortex_core()
    m_cyan_mist = build_cyan_vortex_mist()
    m_cyan_motes = build_cyan_vortex_motes()

    receipt = {
        "schema_version": 1,
        "imported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "chest_root": CHEST_ROOT,
        "gem_materials": [
            m_gem_gold.get_path_name(),
            m_gem_purple.get_path_name(),
            m_gem_green.get_path_name(),
        ],
        "chest_meshes": [base_info, lid_info],
        "cyan_vortex_materials": [
            m_cyan_core.get_path_name(),
            m_cyan_mist.get_path_name(),
            m_cyan_motes.get_path_name(),
        ],
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"HM_CHEST_AND_CYAN_PORTAL_IMPORT_OK receipt={RECEIPT_PATH}")


if __name__ == "__main__":
    main()
