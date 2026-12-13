"""UE 5.8 AAA Core VFX Shader + 5 Core Mesh + 10-Clip Phase 2 Casting Animation Upgrader (V2).

Works both inside a live Editor (via Tools/AssetPipeline/mcp_call_codex.ps1 -PythonScript) and headlessly
via UnrealEditor-Cmd.exe -run=pythonscript.

Upgrades (+0 MB new texture VRAM, 100% SM6 procedural HLSL + EyeAdaptationInverse safe):
  1. Materials:
     - M_MagicCrystalConstruct_CoreAbyss   (deep obsidian-indigo void cavity backing)
     - M_MagicCrystalConstruct_CoreHeart   (faceted crystalline star-singularity + refractive Fresnel lensing halo)
     - M_MagicCrystalConstruct_VortexCore  (REWRITTEN: 4-octave domain-warped FBM + ridged plasma tendrils +
                                            3-layer parallax + inward sparkling caustics + ChargeAlpha + HitFlash!)
     - M_MagicCrystalConstruct_CoreCorona  (feathered plasma arc rings & volumetric radial corona rays)
  2. Core VFX StaticMeshes (/Game/Monsters/MineZombies/MagicCrystalConstruct/VFX/):
     - SM_Construct_CoreAbyssPit, SM_Construct_CoreSingularity, SM_Construct_CoreVortexSwirl,
       SM_Construct_CoreArcRings, SM_Construct_CoreCoronaRays
  3. 10x Upgraded 60fps Phase 2 AnimSequences (/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/):
     - Re-imports all 9 upgraded clips + imports brand-new dedicated `A_Construct_Eruption`!
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalConstruct")
VFX_DIR      = SRC_ROOT / "Exports" / "VFX"
ANIM_DIR     = SRC_ROOT / "Exports" / "Animations"
PROD_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\MagicCrystalConstruct\V1_20261209")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_upgrade_v2_receipt.json"

DEST_ROOT   = "/Game/Monsters/MineZombies/MagicCrystalConstruct"
CRYSTAL_MAT = "/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL   = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL   = u.MaterialEditingLibrary


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset:
        raise RuntimeError(f"Failed saving {label}: None")
    ok = False
    try:
        ok = bool(EAL.save_loaded_asset(asset, False))
    except Exception:
        ok = False
    if not ok:
        try:
            pkg = asset.get_outer()
            if pkg:
                ok = bool(u.EditorLoadingAndSavingUtils.save_packages([pkg], False))
        except Exception:
            ok = False
    if not ok:
        raise RuntimeError(f"Failed saving {label}: {asset.get_path_name()}")
    u.log_warning(f"[SAVED V2] {label} -> {asset.get_path_name()}")


def get_or_create_mat(name: str):
    mat_dir = f"{DEST_ROOT}/Materials"
    EAL.make_directory(mat_dir)
    mpath = f"{mat_dir}/{name}"
    if EAL.does_asset_exist(mpath):
        return EAL.load_asset(mpath)
    return TOOLS.create_asset(name, mat_dir, u.Material, u.MaterialFactoryNew())


def node(mat, cls, x: int, y: int, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def wire(src, dst, dst_pin: str = "", src_pin: str = ""):
    MEL.connect_material_expressions(src, src_pin, dst, dst_pin)


def make_scalar(mat, x: int, y: int, name: str, val: float):
    sp = node(mat, u.MaterialExpressionScalarParameter, x, y)
    sp.set_editor_property("parameter_name", name)
    sp.set_editor_property("default_value", float(val))
    return sp


# ---------------------------------------------------------------------------
# 1. M_MagicCrystalConstruct_CoreAbyss (Recessed Dark Void Pit Backing)
# ---------------------------------------------------------------------------
CORE_ABYSS_HLSL = r'''
float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float ndv = saturate(abs(dot(N, V)));
float rim = pow(1.0 - ndv, 3.2);
float expGuard = clamp(EyeInv.x, 0.35, 1.45);
float3 pitCenter = float3(0.002, 0.008, 0.032);
float3 pitRim    = float3(0.018, 0.095, 0.360);
float3 col = lerp(pitCenter, pitRim, rim * 0.65);
col += float3(0.18, 0.58, 1.00) * (HitFlash * 0.45 * (0.35 + 0.65 * rim));
return col * expGuard;
'''

# ---------------------------------------------------------------------------
# 2. M_MagicCrystalConstruct_CoreHeart (Faceted Star Singularity + Lensing Halo)
# ---------------------------------------------------------------------------
CORE_HEART_HLSL = r'''
// Multi-layer Star-Heart Singularity (VC.r ~ 1.0 = faceted diamond core & star-spires, VC.r ~ 0.15 = outer lensing halo)
float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float ndv = saturate(abs(dot(N, V)));
float fres = pow(1.0 - ndv, 2.4);
float sharpRim = pow(1.0 - ndv, 4.2);

float speed = 1.0 + ChargeAlpha * 1.85;
float t = TimeSec * speed;

// Crisp crystalline internal resonance shimmer using world coordinates
float3 wp = P * 0.11;
float w1 = sin(wp.x * 2.1 + t * 2.4) * cos(wp.y * 2.3 - t * 1.9) * sin(wp.z * 2.7 + t * 2.1);
float w2 = sin((wp.x - wp.z) * 4.2 - t * 3.8);
float facetPulse = 0.5 + 0.5 * (0.65 * w1 + 0.35 * w2);
float heartbeat = 0.84 + 0.16 * sin(TimeSec * (3.2 + ChargeAlpha * 4.5));
float expGuard = clamp(EyeInv.x, 0.36, 1.48);

float isCore = smoothstep(0.45, 0.85, VC.r);

// Inner faceted star-heart: hot glacial ice-white center grading into electric cobalt-sapphire facet slopes
float3 deepBlue = float3(0.03, 0.24, 0.92);
float3 elecCyan = float3(0.16, 0.72, 1.00);
float3 starIce  = float3(0.76, 0.96, 1.00);

float coreHot = saturate(pow(ndv, 1.35) * 0.82 + facetPulse * 0.28 + ChargeAlpha * 0.25);
float3 coreCol = lerp(deepBlue, elecCyan, saturate(fres * 0.75 + facetPulse * 0.45));
coreCol = lerp(coreCol, starIce, coreHot);
coreCol += float3(0.45, 0.88, 1.00) * (sharpRim * 0.85);
float coreAlpha = saturate(0.88 + 0.12 * ndv);

// Outer gravitational lensing shell: razor-clean optical Fresnel ring, transparent center so star-heart shines!
float lensRing = pow(1.0 - ndv, 2.65) * smoothstep(0.02, 0.24, ndv);
float3 haloCol = lerp(float3(0.04, 0.32, 1.00), float3(0.42, 0.88, 1.00), pow(1.0 - ndv, 3.6)) * (0.75 + 0.55 * facetPulse);
float haloAlpha = saturate(lensRing * (0.72 + ChargeAlpha * 0.28));

float3 outCol = lerp(haloCol * (1.35 + ChargeAlpha * 0.9), coreCol * (1.75 + ChargeAlpha * 1.1), isCore);
outCol += float3(0.85, 0.96, 1.00) * (HitFlash * 2.4 * (0.55 + 0.45 * isCore));
OutAlpha = lerp(haloAlpha, coreAlpha, isCore);
return outCol * heartbeat * max(0.0, CoreIntensity) * expGuard;
'''

# ---------------------------------------------------------------------------
# 3. M_MagicCrystalConstruct_VortexCore (AAA Domain-Warped FBM + 3-Layer Parallax!)
# ---------------------------------------------------------------------------
VORTEX_CORE_V2_HLSL = r'''
// AAA Photorealistic Gravitational Sapphire Mana Maelstrom (4-Octave Domain-Warped FBM + Ridged Plasma Filaments
// + Tangent-Space View Parallax + Sparkling Inward Caustics + Per-Layer Depth Offset VC.b!)
struct FNoiseLib
{
    static float Hash21(float2 p)
    {
        p = frac(p * float2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return frac(p.x * p.y);
    }
    static float ValueNoise(float2 p)
    {
        float2 i = floor(p);
        float2 f = frac(p);
        float2 u = f * f * (3.0 - 2.0 * f);
        float a = Hash21(i);
        float b = Hash21(i + float2(1.0, 0.0));
        float c = Hash21(i + float2(0.0, 1.0));
        float d = Hash21(i + float2(1.0, 1.0));
        return lerp(lerp(a, b, u.x), lerp(c, d, u.x), u.y);
    }
    static float FBM4(float2 p)
    {
        float v = 0.0;
        float amp = 0.52;
        float2x2 rot = float2x2(0.80, -0.60, 0.60, 0.80);
        for (int k = 0; k < 4; ++k)
        {
            v += amp * ValueNoise(p);
            p = mul(rot, p) * 2.04 + float2(17.3, 9.2);
            amp *= 0.50;
        }
        return v;
    }
};

float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float ndv = saturate(abs(dot(N, V)));

// Build tangent basis for genuine 3D view-parallax depth inside the swirling core!
float3 upRef = abs(N.z) < 0.92 ? float3(0, 0, 1) : float3(1, 0, 0);
float3 T_ws = normalize(cross(upRef, N));
float3 B_ws = normalize(cross(N, T_ws));
float2 viewPar = float2(dot(V, T_ws), dot(V, B_ws));

// Layer ID from VertexColor.b (0.0 = outer veil, 0.5 = mid tendrils, 1.0 = deep fast funnel)
float layerId = VC.b;
float parDepth = lerp(0.03, 0.14, layerId);
float2 centered = (UV0 - float2(0.5, 0.5)) * 2.0 - viewPar * parDepth;
float r = length(centered);
float ang = atan2(centered.y, centered.x);

float speed = 1.0 + ChargeAlpha * 1.95;
float layerDir = (layerId > 0.25 && layerId < 0.75) ? -1.18 : lerp(0.82, 1.55, layerId);
float t = TimeSec * speed * layerDir;

// Logarithmic gravitational inflow spiral coordinates (pulls tendrils smoothly INWARD toward singularity!)
float logR = log(max(r, 0.045));
float swirlAng = ang + (2.8 + 1.4 * layerId) * logR - t * 1.15;
float2 spCoord = float2(cos(swirlAng), sin(swirlAng)) * (2.2 + r * 2.4) + float2(t * 0.35, -t * 0.28);

// Domain-warped FBM for organic turbulent arcane nebula smoke + crisp electric plasma filaments!
float2 warp = float2(
    FNoiseLib::FBM4(spCoord + float2(1.7, 9.2)),
    FNoiseLib::FBM4(spCoord + float2(8.3, 2.8) - t * 0.22)
);
float nBase   = FNoiseLib::FBM4(spCoord + warp * 1.85);
float nDetail = FNoiseLib::FBM4(spCoord * 2.15 - warp * 1.40 + float2(0.0, t * 0.65));

// Ridged plasma lightning tendrils (sharp bright sapphire arcs curving into the center!)
float ridge1 = pow(saturate(1.0 - abs(nBase * 2.0 - 1.0)), 2.8);
float ridge2 = pow(saturate(1.0 - abs(nDetail * 2.0 - 1.0)), 3.4);
float filaments = saturate(ridge1 * 0.72 + ridge2 * 0.58);

// Secondary parallax slice (deeper refractive plasma echo)
float2 spDeep = float2(cos(swirlAng + 0.55), sin(swirlAng + 0.55)) * (3.1 + r * 2.8) - viewPar * 0.35 + float2(-t * 0.45, t * 0.32);
float nDeep = FNoiseLib::FBM4(spDeep + warp * 1.1);
float deepFil = pow(saturate(1.0 - abs(nDeep * 2.0 - 1.0)), 2.5);

// Inward-drifting sparkling sapphire energy motes / star-caustics inside the vortex
float2 sparkGrid = float2(ang * 3.82 + r * 4.5, logR * 5.2 + t * 1.85);
float spVal = FNoiseLib::ValueNoise(sparkGrid * 3.2);
float sparks = pow(saturate((spVal - 0.74) * 3.85), 3.0) * smoothstep(0.92, 0.18, r);

// Smooth radial envelope: blazing lensing ring near r=0.22..0.48, soft feathered extinction at rim (zero hard polygon edge!)
float edgeFade = pow(saturate(1.0 - smoothstep(0.42, 0.96, r)), 1.45);
float innerEye = exp(-r * r * 7.2);
float eventRing = exp(-pow((r - 0.30) * 4.2, 2.0));
float viewSoft = smoothstep(0.04, 0.42, ndv);

// Rich physical dark-fantasy sapphire palette (deep abyss -> electric cobalt -> glacial cyan -> white-hot filaments)
float3 colAbyss    = float3(0.012, 0.065, 0.34);
float3 colCobalt   = float3(0.045, 0.30,  0.96);
float3 colCerulean = float3(0.18,  0.70,  1.00);
float3 colIceHot   = float3(0.74,  0.95,  1.00);

float3 col = lerp(colAbyss, colCobalt, saturate(nBase * 1.15 + deepFil * 0.35));
col = lerp(col, colCerulean, saturate(filaments * 0.88 + eventRing * 0.45));
col = lerp(col, colIceHot, saturate(innerEye * 0.72 + pow(filaments, 2.2) * 0.65 + sparks * 0.95));

float energy = (0.28 * nBase + 0.95 * filaments + 0.45 * deepFil + 0.80 * innerEye + 0.55 * eventRing + 1.25 * sparks);
float pulse = 0.88 + 0.12 * sin(TimeSec * (2.6 + ChargeAlpha * 3.5) + layerId * 2.1);
float expGuard = clamp(EyeInv.x, 0.35, 1.48);

float3 finalCol = col * energy * edgeFade * viewSoft * pulse * (1.0 + ChargeAlpha * 0.95);
finalCol += float3(0.82, 0.96, 1.00) * (HitFlash * 2.2 * edgeFade * (0.45 + 0.55 * filaments));

OutAlpha = saturate((0.35 * nBase + 0.78 * filaments + 0.55 * innerEye + 0.40 * eventRing) * edgeFade * viewSoft);
return finalCol * max(0.0, CoreIntensity) * expGuard;
'''

# ---------------------------------------------------------------------------
# 4. M_MagicCrystalConstruct_CoreCorona (Additive Plasma Arcs & Volumetric Light Rays)
# ---------------------------------------------------------------------------
CORE_CORONA_HLSL = r'''
// Feathered Additive Sapphire Plasma Arcs & Radial Volumetric Core Corona Rays (zero hard edges!)
float u = UV0.x;
float v = UV0.y;
float seed = VC.b;

// Soft width feather across ribbon/ray + smooth longitudinal fade from inner root to soft outer tip
float edgeV = pow(saturate(sin(v * 3.14159265)), 2.4);
float edgeU = smoothstep(0.0, 0.14, u) * pow(saturate(1.0 - u), 1.65);

float spd = 1.0 + ChargeAlpha * 2.1;
float t = TimeSec * spd;

// Multi-harmonic travelling plasma surges flowing outward along corona rays & around containment arcs
float w1 = 0.5 + 0.5 * sin(u * 15.7 - t * 3.6 + seed * 12.56 + v * 3.2);
float w2 = 0.5 + 0.5 * sin(u * 29.3 - t * 5.2 - seed * 19.1 - v * 4.8);
float w3 = 0.5 + 0.5 * sin(t * 2.3 + seed * 25.1);
float plasma = pow(saturate(w1 * 0.52 + w2 * 0.33 + w3 * 0.15), 1.75);

float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float ndv = saturate(abs(dot(N, V)));
float viewSoft = smoothstep(0.06, 0.44, ndv);

float expGuard = clamp(EyeInv.x, 0.35, 1.48);
float3 colOuter = float3(0.04, 0.32, 0.98);
float3 colInner = float3(0.38, 0.84, 1.00);
float3 col = lerp(colOuter, colInner, saturate(plasma * 0.75 + (1.0 - u) * 0.35));
col += float3(0.85, 0.96, 1.00) * (HitFlash * 1.8);

float str = edgeV * edgeU * (0.26 + 0.74 * plasma) * viewSoft * (1.0 + ChargeAlpha * 1.15);
return col * str * max(0.0, CoreIntensity) * expGuard;
'''


def build_core_abyss_mat():
    mat = get_or_create_mat("M_MagicCrystalConstruct_CoreAbyss")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    MEL.delete_all_material_expressions(mat)

    e_pos = node(mat, u.MaterialExpressionWorldPosition, -740, -160)
    e_cam = node(mat, u.MaterialExpressionCameraPositionWS, -740, -60)
    e_nrm = node(mat, u.MaterialExpressionVertexNormalWS, -740, 40)
    e_eye = node(mat, u.MaterialExpressionEyeAdaptationInverse, -740, 140)
    e_hit = make_scalar(mat, -740, 240, "HitFlash", 0.0)

    cust = node(mat, u.MaterialExpressionCustom, -240, 20)
    cust.set_editor_property("desc", "Construct_CoreAbyssPit")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", CORE_ABYSS_HLSL)
    ins = []
    for nm in ("P", "Cam", "N_ws", "EyeInv", "HitFlash"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); ins.append(ci)
    cust.set_editor_property("inputs", ins)
    wire(e_pos, cust, "P"); wire(e_cam, cust, "Cam"); wire(e_nrm, cust, "N_ws")
    wire(e_eye, cust, "EyeInv"); wire(e_hit, cust, "HitFlash")

    MEL.connect_material_property(cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    save_strict(mat, "M_MagicCrystalConstruct_CoreAbyss")
    return mat


def build_core_heart_mat():
    mat = get_or_create_mat("M_MagicCrystalConstruct_CoreHeart")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    MEL.delete_all_material_expressions(mat)

    e_pos = node(mat, u.MaterialExpressionWorldPosition, -800, -240)
    e_cam = node(mat, u.MaterialExpressionCameraPositionWS, -800, -140)
    e_nrm = node(mat, u.MaterialExpressionVertexNormalWS, -800, -40)
    e_vc  = node(mat, u.MaterialExpressionVertexColor, -800, 60)
    e_t   = node(mat, u.MaterialExpressionTime, -800, 160)
    e_eye = node(mat, u.MaterialExpressionEyeAdaptationInverse, -800, 260)
    e_int = make_scalar(mat, -800, 360, "CoreIntensity", 1.55)
    e_chg = make_scalar(mat, -800, 440, "ChargeAlpha", 0.0)
    e_hit = make_scalar(mat, -800, 520, "HitFlash", 0.0)

    cust = node(mat, u.MaterialExpressionCustom, -240, 40)
    cust.set_editor_property("desc", "Construct_CoreSingularityHeart")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", CORE_HEART_HLSL)
    ins = []
    for nm in ("P", "Cam", "N_ws", "VC", "TimeSec", "EyeInv", "CoreIntensity", "ChargeAlpha", "HitFlash"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); ins.append(ci)
    cust.set_editor_property("inputs", ins)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "OutAlpha")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [co])

    wire(e_pos, cust, "P"); wire(e_cam, cust, "Cam"); wire(e_nrm, cust, "N_ws")
    wire(e_vc, cust, "VC"); wire(e_t, cust, "TimeSec"); wire(e_eye, cust, "EyeInv")
    wire(e_int, cust, "CoreIntensity"); wire(e_chg, cust, "ChargeAlpha"); wire(e_hit, cust, "HitFlash")

    MEL.connect_material_property(cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(cust, "OutAlpha", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_strict(mat, "M_MagicCrystalConstruct_CoreHeart")
    return mat


def upgrade_vortex_core_mat():
    mat = get_or_create_mat("M_MagicCrystalConstruct_VortexCore")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    MEL.delete_all_material_expressions(mat)

    e_uv  = node(mat, u.MaterialExpressionTextureCoordinate, -820, -300, coordinate_index=0)
    e_pos = node(mat, u.MaterialExpressionWorldPosition, -820, -200)
    e_cam = node(mat, u.MaterialExpressionCameraPositionWS, -820, -100)
    e_nrm = node(mat, u.MaterialExpressionVertexNormalWS, -820, 0)
    e_vc  = node(mat, u.MaterialExpressionVertexColor, -820, 100)
    e_t   = node(mat, u.MaterialExpressionTime, -820, 200)
    e_eye = node(mat, u.MaterialExpressionEyeAdaptationInverse, -820, 300)
    e_int = make_scalar(mat, -820, 400, "CoreIntensity", 1.45)
    e_chg = make_scalar(mat, -820, 480, "ChargeAlpha", 0.0)
    e_hit = make_scalar(mat, -820, 560, "HitFlash", 0.0)

    cust = node(mat, u.MaterialExpressionCustom, -240, 40)
    cust.set_editor_property("desc", "Construct_AAAManaMaelstromV2")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", VORTEX_CORE_V2_HLSL)
    ins = []
    for nm in ("UV0", "P", "Cam", "N_ws", "VC", "TimeSec", "EyeInv", "CoreIntensity", "ChargeAlpha", "HitFlash"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); ins.append(ci)
    cust.set_editor_property("inputs", ins)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "OutAlpha")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [co])

    wire(e_uv, cust, "UV0"); wire(e_pos, cust, "P"); wire(e_cam, cust, "Cam")
    wire(e_nrm, cust, "N_ws"); wire(e_vc, cust, "VC"); wire(e_t, cust, "TimeSec")
    wire(e_eye, cust, "EyeInv"); wire(e_int, cust, "CoreIntensity")
    wire(e_chg, cust, "ChargeAlpha"); wire(e_hit, cust, "HitFlash")

    MEL.connect_material_property(cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(cust, "OutAlpha", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_strict(mat, "M_MagicCrystalConstruct_VortexCore")
    return mat


def build_core_corona_mat():
    mat = get_or_create_mat("M_MagicCrystalConstruct_CoreCorona")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    MEL.delete_all_material_expressions(mat)

    e_uv  = node(mat, u.MaterialExpressionTextureCoordinate, -820, -300, coordinate_index=0)
    e_pos = node(mat, u.MaterialExpressionWorldPosition, -820, -200)
    e_cam = node(mat, u.MaterialExpressionCameraPositionWS, -820, -100)
    e_nrm = node(mat, u.MaterialExpressionVertexNormalWS, -820, 0)
    e_vc  = node(mat, u.MaterialExpressionVertexColor, -820, 100)
    e_t   = node(mat, u.MaterialExpressionTime, -820, 200)
    e_eye = node(mat, u.MaterialExpressionEyeAdaptationInverse, -820, 300)
    e_int = make_scalar(mat, -820, 400, "CoreIntensity", 1.15)
    e_chg = make_scalar(mat, -820, 480, "ChargeAlpha", 0.0)
    e_hit = make_scalar(mat, -820, 560, "HitFlash", 0.0)

    cust = node(mat, u.MaterialExpressionCustom, -240, 40)
    cust.set_editor_property("desc", "Construct_CoreCoronaRaysAndArcs")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", CORE_CORONA_HLSL)
    ins = []
    for nm in ("UV0", "P", "Cam", "N_ws", "VC", "TimeSec", "EyeInv", "CoreIntensity", "ChargeAlpha", "HitFlash"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); ins.append(ci)
    cust.set_editor_property("inputs", ins)

    wire(e_uv, cust, "UV0"); wire(e_pos, cust, "P"); wire(e_cam, cust, "Cam")
    wire(e_nrm, cust, "N_ws"); wire(e_vc, cust, "VC"); wire(e_t, cust, "TimeSec")
    wire(e_eye, cust, "EyeInv"); wire(e_int, cust, "CoreIntensity")
    wire(e_chg, cust, "ChargeAlpha"); wire(e_hit, cust, "HitFlash")

    c_op = node(mat, u.MaterialExpressionConstant, -240, 280, r=1.0)
    MEL.connect_material_property(cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(c_op, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_strict(mat, "M_MagicCrystalConstruct_CoreCorona")
    return mat


def import_vfx_static_mesh(asset_name: str, fbx_path: Path, slot_map: dict[str, object]) -> dict:
    dest_dir = f"{DEST_ROOT}/VFX"
    EAL.make_directory(dest_dir)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False

    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.auto_generate_collision = False
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE

    t = u.AssetImportTask()
    t.filename = str(fbx_path)
    t.destination_name = asset_name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = must_load(f"{dest_dir}/{asset_name}")
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    old_mats = list(sm.get_editor_property("static_materials"))
    new_mats = u.Array(u.StaticMaterial)
    bound = []
    for osm in old_mats:
        sn = str(osm.get_editor_property("material_slot_name"))
        target = slot_map.get(sn)
        if target is None:
            for k, v in slot_map.items():
                if k.lower() in sn.lower():
                    target = v
                    break
        if target is None:
            raise RuntimeError(f"Unmapped slot {sn} on {asset_name}")
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", target)
        nsm.set_editor_property("material_slot_name", u.Name(sn))
        new_mats.append(nsm)
        bound.append({"slot": sn, "material": target.get_path_name()})
    sm.set_editor_property("static_materials", new_mats)
    save_strict(sm, asset_name)
    b = sm.get_bounds()
    return {
        "path": sm.get_path_name(),
        "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
        "materials": bound,
    }


def reimport_all_10_animations() -> dict:
    skel = must_load(f"{DEST_ROOT}/Meshes/SK_MagicCrystalConstruct_Phase2_Skeleton")
    anim_dir = f"{DEST_ROOT}/Animations"
    EAL.make_directory(anim_dir)
    fbx_anims = sorted(ANIM_DIR.glob("A_Construct_*.fbx"))
    if len(fbx_anims) != 10:
        raise RuntimeError(f"Expected 10 animation FBX files, found {len(fbx_anims)}")

    out = {}
    for afbx in fbx_anims:
        aname = afbx.stem
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.import_as_skeletal = False
        aopts.import_mesh = False
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.import_animations = True
        aopts.skeleton = skel
        adata = aopts.anim_sequence_import_data
        for k, v in (
            ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
            ("import_meshes_in_bone_hierarchy", False),
            ("convert_scene", True),
            ("convert_scene_unit", False),
            ("import_uniform_scale", 1.0),
            ("use_default_sample_rate", False),
            ("custom_sample_rate", 60),
        ):
            try:
                adata.set_editor_property(k, v)
            except Exception:
                pass
        at = u.AssetImportTask()
        at.filename = str(afbx)
        at.destination_name = aname
        at.destination_path = anim_dir
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])

        aseq = must_load(f"{anim_dir}/{aname}")
        for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
            try:
                aseq.set_editor_property(k, v)
            except Exception:
                pass
        save_strict(aseq, aname)
        play_len = float(aseq.get_play_length())
        n_keys = int(aseq.get_number_of_sampled_keys()) if hasattr(aseq, "get_number_of_sampled_keys") else int(round(play_len * 60)) + 1
        out[aname] = {"path": aseq.get_path_name(), "seconds": round(play_len, 3), "keys": n_keys}
    return out


def main():
    m_crystal = must_load(CRYSTAL_MAT)
    m_abyss   = build_core_abyss_mat()
    m_heart   = build_core_heart_mat()
    m_vortex  = upgrade_vortex_core_mat()
    m_corona  = build_core_corona_mat()

    slot_map = {
        "Mat_CoreAbyss":   m_abyss,
        "Mat_CoreHeart":   m_heart,
        "Mat_VortexCore":  m_vortex,
        "Mat_BlueCrystal": m_crystal,
        "Mat_CoreCorona":  m_corona,
    }

    meshes_out = {}
    for mname in (
        "SM_Construct_CoreAbyssPit",
        "SM_Construct_CoreSingularity",
        "SM_Construct_CoreVortexSwirl",
        "SM_Construct_CoreArcRings",
        "SM_Construct_CoreCoronaRays",
    ):
        meshes_out[mname] = import_vfx_static_mesh(mname, VFX_DIR / f"{mname}.fbx", slot_map)

    anims_out = reimport_all_10_animations()

    # Re-bake carved PhysicsAsset if compiled C++ helper is loaded in this process!
    custom_phys_ok = None
    sk = u.load_asset(f"{DEST_ROOT}/Meshes/SK_MagicCrystalConstruct_Phase2")
    if sk and hasattr(u, "MagicCrystalConstructBoss") and hasattr(u.MagicCrystalConstructBoss, "prepare_construct_physics"):
        custom_phys_ok = bool(u.MagicCrystalConstructBoss.prepare_construct_physics(sk, True))
        phys = sk.get_editor_property("physics_asset")
        if custom_phys_ok and phys:
            save_strict(phys, "SK_MagicCrystalConstruct_Phase2_PhysicsAsset")
            save_strict(sk, "SK_MagicCrystalConstruct_Phase2")

    # Probe exact Phase 1 core anchor, AbyssPit Y-axis sign, and Phase 2 ChestVortex/Core_Chest transforms in UE5!
    probe = {}
    abyss_sm = u.load_asset(f"{DEST_ROOT}/VFX/SM_Construct_CoreAbyssPit")
    if abyss_sm:
        ba = abyss_sm.get_bounds()
        probe["abyss_pit_bounds_origin"] = [round(ba.origin.x, 2), round(ba.origin.y, 2), round(ba.origin.z, 2)]
        probe["abyss_pit_bounds_extent"] = [round(ba.box_extent.x, 2), round(ba.box_extent.y, 2), round(ba.box_extent.z, 2)]
    p1_sm = u.load_asset(f"{DEST_ROOT}/Meshes/SM_MagicCrystalConstruct_Phase1Mound")
    if p1_sm:
        b1 = p1_sm.get_bounds()
        probe["phase1_bounds_origin"] = [round(b1.origin.x, 2), round(b1.origin.y, 2), round(b1.origin.z, 2)]
    if sk:
        try:
            idle_seq = u.load_asset(f"{DEST_ROOT}/Animations/A_Construct_Idle")
            if idle_seq:
                for bname in ("Core_Chest", "ChestVortex"):
                    tf_cs = u.AnimationLibrary.get_bone_pose_for_time(idle_seq, bname, 0.0, True)
                    r = tf_cs.rotation.rotator()
                    probe[f"{bname}_cs_t0"] = {
                        "pos": [round(tf_cs.translation.x, 2), round(tf_cs.translation.y, 2), round(tf_cs.translation.z, 2)],
                        "rot_pyr": [round(r.pitch, 2), round(r.yaw, 2), round(r.roll, 2)],
                    }
        except Exception as exc:
            probe["bone_probe_err"] = str(exc)

    receipt = {
        "feature": "MagicCrystalConstruct_CoreVFX_Weakspot_Anims_V2_20261209",
        "vram_new_textures_mb": 0.0,
        "coord_probe": probe,
        "materials": {
            "CoreAbyss":  m_abyss.get_path_name(),
            "CoreHeart":  m_heart.get_path_name(),
            "VortexCore": m_vortex.get_path_name(),
            "CoreCorona": m_corona.get_path_name(),
        },
        "core_vfx_meshes": meshes_out,
        "animations": anims_out,
        "custom_physics_baked": custom_phys_ok,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[CONSTRUCT V2 UPGRADE PASS] receipt -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
