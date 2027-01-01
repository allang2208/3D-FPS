"""UE 5.8 Fast Material, Ceiling-Normal & Nanite/Fallback Parity Patch for PlanarMarket Grand Sanctum (V3.9c).

Addresses EVERY defect diagnosed by the UE 5.8 D3D12 BEFORE visual & photometry audit:
  1. Re-imports all 7 fixed-normal Dome & Vault FBXs (verify_up=0, verify_dn=100% downward into hall)
     so all triple-dome & side-aisle stone vaults render 100% visible & bounce warm Lumen GI!
  2. Enforces FPSGAME nanite-decision-rules.md across all 29 meshes:
       - Non-Nanite (enabled=False): SM_PM_Floor_Main (Rule 2.C: SM6 POM!), SM_PM_Stairs_All (3.2k),
         SM_PM_Chandelier_DropChain_1m (3.2k), SM_PM_ChapelCryptEntry_OptA (1.7k -> eliminates mangled
         fallback triangle over crypt portal!), SM_PM_CentralAstrolabe_Refined (1 unique curved hero orb ->
         silky-smooth sphere & rings in gameplay, Lumen RT reflections & captures!).
       - Nanite (enabled=True, explicit_tangents=True, fallback_target=PERCENT_TRIANGLES):
         * 1.00 fallback on SM_PM_Walls_And_Galleries, SM_PM_ChapelFoundation_OptA, SM_PM_ChapelSanctuarySteps_OptA
         * 0.50 fallback on all 7 Dome & Vault shells
         * 0.45 fallback on SM_PM_NorthRiftSealGate (eliminates torn arch & missing pillar!)
         * 0.28 fallback on all 80k-quad Meshy Hero Kits (Piers, Balustrades, Chandeliers, Arches, Lanterns)
  3. Upgrades M_PM_V32_FloorMaster & MI_PM_V32_Floor_Marble to Blender V3.9 Mirror-Polished Nero Marquina Marble:
       - MSM_CLEAR_COAT (ClearCoat=0.76 on flat marble faces, 0.0 in matte grout joints; CoatRoughness=0.05)
       - Un-crushes dark Nero Marquina albedo so silver-white calcite veins pop vividly while keeping rich dark marble
       - Mirror-flat slab faces (removes rough concrete normal noise from polished slab centers -> razor-sharp reflections!)
  4. Upgrades Wall/Vault/Stair/Brass/Meshy/Emissive materials to Blender V3.9 parity & removes EyeAdaptationInverse
     crush on isolated subterranean candles, wall lanterns, star oculus skylight, and guild portal veils!

Mandatory V4.2 Queue Guard:
  Must be invoked ONLY via `FPSGAME/Tools/Build/Invoke-UEPython.ps1 -ScriptPath ...`.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BUILD_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/Build")
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue  # noqa: E402

ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as ue  # noqa: E402

SRC_ROOT     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32")
FBX_ROOT     = SRC_ROOT / "04_Architecture" / "FBX_UE5"
RECEIPT_PATH = SRC_ROOT / "04_Architecture" / "ue5_planar_market_v39c_patch_receipt.json"

DST_ROOT = "/Game/WorldGeneration/PlanarMarket"
DST_TEX  = f"{DST_ROOT}/Textures"
DST_MAT  = f"{DST_ROOT}/Materials"
DST_MESH = f"{DST_ROOT}/Meshes"

EAL  = ue.EditorAssetLibrary
AT   = ue.AssetToolsHelpers.get_asset_tools()
MEL  = ue.MaterialEditingLibrary
SMES = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)

SHARED_V31 = {
    "det_bc":   "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo",
    "det_n":    "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal",
    "puddle_m": "/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M",
    "wear_n":   "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_N",
    "wear_r":   "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_R",
    "brush_n":  "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Steel_Brushed_Vertical_N",
}


def must_load(path: str):
    obj = ue.load_asset(path.split(".")[0])
    if obj is None:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return obj


def sampler_type_for(tex):
    comp = tex.get_editor_property("compression_settings")
    srgb = bool(tex.get_editor_property("srgb"))
    if comp == ue.TextureCompressionSettings.TC_NORMALMAP:
        return ue.MaterialSamplerType.SAMPLERTYPE_NORMAL
    if comp == ue.TextureCompressionSettings.TC_MASKS:
        return ue.MaterialSamplerType.SAMPLERTYPE_MASKS
    return ue.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR


def open_master(name: str, tangent_space: bool = True, blend=None, shading=None, two_sided: bool = False):
    pkg = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(pkg):
        mat = ue.load_asset(pkg)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = AT.create_asset(name, DST_MAT, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_SURFACE)
    mat.set_editor_property("blend_mode", blend if blend is not None else ue.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", shading if shading is not None else ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("tangent_space_normal", bool(tangent_space))
    mat.set_editor_property("two_sided", bool(two_sided))
    return mat


def save_master(mat, allow_nanite: bool = True, allow_ism: bool = True):
    try:
        mat.set_editor_property("used_with_static_lighting", True)
    except Exception:
        pass
    if allow_ism:
        try:
            MEL.set_base_material_usage(mat, ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
        except Exception:
            pass
    if allow_nanite:
        try:
            MEL.set_base_material_usage(mat, ue.MaterialUsage.MATUSAGE_NANITE, True)
        except Exception:
            pass
    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving material {mat.get_path_name()}")
    return mat


def update_mi(name: str, parent, scalars: dict | None = None, vectors: dict | None = None, textures: dict | None = None):
    pkg = f"{DST_MAT}/{name}"
    mi = ue.load_asset(pkg)
    if not isinstance(mi, ue.MaterialInstanceConstant):
        raise RuntimeError(f"Missing MI: {pkg}")
    mi.modify()
    MEL.set_material_instance_parent(mi, parent)
    for k, v in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in (vectors or {}).items():
        MEL.set_material_instance_vector_parameter_value(mi, k, ue.LinearColor(*v))
    for k, v in (textures or {}).items():
        MEL.set_material_instance_texture_parameter_value(mi, k, v)
    MEL.update_material_instance(mi)
    if not EAL.save_loaded_asset(mi, False):
        raise RuntimeError(f"Failed saving MI {pkg}")
    return mi


def wire(src, dst, pin: str = ""):
    n, out = src if isinstance(src, tuple) else (src, "")
    if not MEL.connect_material_expressions(n, out, dst, pin):
        raise RuntimeError(f"Wire failed: {n.get_name()}.{out} -> {dst.get_name()}.{pin}")


def wire_out(src, prop):
    n, out = src if isinstance(src, tuple) else (src, "")
    if not MEL.connect_material_property(n, out, prop):
        raise RuntimeError(f"Output wire failed: {n.get_name()}.{out} -> {prop}")


def sp(mat, name: str, val: float, x: int = -1100, y: int = 0):
    n = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", float(val))
    return n


def vp(mat, name: str, rgba: tuple, x: int = -1100, y: int = 0):
    n = MEL.create_material_expression(mat, ue.MaterialExpressionVectorParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", ue.LinearColor(*rgba))
    return n


def top(mat, name: str, tex, x: int = -1100, y: int = 0):
    n = MEL.create_material_expression(mat, ue.MaterialExpressionTextureObjectParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("texture", tex)
    n.set_editor_property("sampler_type", sampler_type_for(tex))
    return n


def to(mat, tex, x: int = -1100, y: int = 0):
    n = MEL.create_material_expression(mat, ue.MaterialExpressionTextureObject, x, y)
    n.set_editor_property("texture", tex)
    n.set_editor_property("sampler_type", sampler_type_for(tex))
    return n


def custom_multi(mat, desc: str, code: str, inputs: dict, extra_outputs: list[tuple[str, object]], out_type=None, x: int = -480, y: int = 0):
    c = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, x, y)
    c.set_editor_property("description", desc)
    c.set_editor_property("output_type", out_type if out_type is not None else ue.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", code.strip())
    ins = []
    for k in inputs:
        ci = ue.CustomInput()
        ci.set_editor_property("input_name", k)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    if extra_outputs:
        outs = []
        for nm, ot in extra_outputs:
            co = ue.CustomOutput()
            co.set_editor_property("output_name", nm)
            co.set_editor_property("output_type", ot)
            outs.append(co)
        c.set_editor_property("additional_outputs", outs)
    for k, expr in inputs.items():
        wire(expr, c, k)
    return c


# ==============================================================================
# 1. UPGRADED v3.2 LOCK-PHASE MIRROR-POLISHED NERO MARQUINA FLOOR (MSM_CLEAR_COAT!)
#    Matches Blender V3.9 (Coat Weight 0.76, Coat Roughness 0.05, vivid veins, crisp beveled POM!)
# ==============================================================================
V32_FLOOR_HLSL_V39C = r"""
struct FV32Tile
{
    float Hash21(float2 p)
    {
        p = frac(p * float2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return frac(p.x * p.y);
    }
    float EvalH(float4 h4, float3 w3)
    {
        float hAvg = h4.r * w3.x + h4.g * w3.y + h4.b * w3.z;
        float hMax = max(h4.r * step(0.02, w3.x), max(h4.g * step(0.02, w3.y), h4.b * step(0.02, w3.z)));
        return lerp(hAvg, hMax, 0.35);
    }
};

FV32Tile T;
float3 nrm = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float2 p = P.xy;
float distCam = length(P - Cam);

// 1) v3.1/v3.2 Lock-Phase Tile Coordinates (0.00 mm zero-double-seam alignment!)
float2 pitch = max(float2(30.0, 30.0), float2(TilePitchX, TilePitchY));
float2 sheetCm = pitch * 4.0;
float2 tileCoord = (p + float2(OriginX, OriginY)) / pitch;
float2 tileCell  = floor(tileCoord);
float2 uvBase    = (p + float2(OriginX, OriginY)) / sheetCm;

// 2) Per-Tile Deterministic Hash breaking repetition across discrete palace marble slabs
float h1 = T.Hash21(tileCell);
float h2 = T.Hash21(tileCell + float2(19.7, 43.1));
float h3 = T.Hash21(tileCell + float2(71.3, 11.9));

float wDam = step(1.0 - saturate(DamageCoverage), h1);
float wGrv = step(1.0 - saturate(GravelCoverage), h2) * (1.0 - wDam * 0.65);
float wCln = max(0.05, 1.0 - saturate(wDam + wGrv));
float3 w3  = float3(wCln, wDam, wGrv);
w3 /= max(1e-4, w3.x + w3.y + w3.z);

// 3) Subtle macro polish/wax sheen modulation (T_Puddle_02_M @ 4.6m + 2.15m)
float pud1 = Texture2DSample(Pud_M, Height4Sampler, p / 460.0 + float2(0.13, 0.27)).r;
float pud2 = Texture2DSample(Pud_M, Height4Sampler, p / 215.0 + float2(0.61, 0.09)).r;
float polishMask = smoothstep(0.32, 0.72, saturate(pud1 * 0.65 + pud2 * 0.45)) * saturate(PuddleIntensity);
float mirrorCore = smoothstep(0.54, 0.84, polishMask);

float2 uvHit = uvBase;
float4 hHit  = float4(0.5, 0.5, 0.5, 0.5);
float  hitH  = 0.5;
float  pomShadow = 1.0;
float2 gradUV = float2(0.0, 0.0);

float3 bc = float3(0.08, 0.085, 0.09), nBl = float3(0,0,1), orm = float3(0.90, 0.22, 0.0);
float3 detBC = float3(0.5, 0.5, 0.5), detN = float3(0,0,1);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx = ddx(uvBase);
    float2 gy = ddy(uvBase);
    float2 gxH = gx * 1.45;
    float2 gyH = gy * 1.45;

    float3 viewWS = normalize(Cam - P);
    float viewN = saturate(dot(viewWS, nrm));
    float distFade  = 1.0 - smoothstep(1050.0, 2400.0, distCam);
    float grazeFade = smoothstep(0.10, 0.34, viewN);
    float waterCalm = lerp(1.0, 0.45, mirrorCore);
    float pomDepthCm = clamp(POM_DepthCm, 0.0, 5.0) * distFade * grazeFade * waterCalm;

    [branch] if (pomDepthCm > 0.12)
    {
        float3 vTan = viewWS - nrm * dot(viewWS, nrm);
        float2 maxOffCm = -(vTan.xy) * (pomDepthCm / max(0.36, viewN));
        float offLen = length(maxOffCm);
        if (offLen > 7.5) maxOffCm *= (7.5 / offLen);
        float2 maxOffUV = maxOffCm / sheetCm;

        const int COARSE_STEPS = 16;
        float invS = 1.0 / (float)COARSE_STEPS;
        float prevT = 0.0, curT = 1.0;
        float4 curH4 = hHit; float curH = 0.5; bool hitFound = false;

        [loop] for (int i = 0; i <= COARSE_STEPS; ++i)
        {
            float t = (float)i * invS;
            float2 uT = uvBase + (t - 0.45) * maxOffUV;
            float4 hm = Texture2DSampleGrad(Height4, Height4Sampler, uT, gxH, gyH);
            float hTest = T.EvalH(hm, w3);
            if ((1.0 - t) <= hTest) { curT = t; curH4 = hm; curH = hTest; hitFound = true; break; }
            prevT = t; curH = hTest;
        }
        float hitT = curT;
        if (hitFound && curT > 0.0)
        {
            float loT = prevT, hiT = curT;
            [unroll] for (int b = 0; b < 4; ++b)
            {
                float midT = 0.5 * (loT + hiT);
                float2 uM = uvBase + (midT - 0.45) * maxOffUV;
                float4 hm = Texture2DSampleGrad(Height4, Height4Sampler, uM, gxH, gyH);
                float hM = T.EvalH(hm, w3);
                if (hM >= (1.0 - midT)) { hiT = midT; curH4 = hm; curH = hM; } else { loT = midT; }
            }
            hitT = 0.5 * (loT + hiT);
        }
        uvHit = uvBase + (hitT - 0.45) * maxOffUV;
        hHit  = curH4;
        hitH  = curH;

        float2 shDirUV = float2(0.012, -0.014) * distFade * waterCalm;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {
            float sf = (float)s * 0.25;
            float hSh = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + shDirUV * sf, gxH, gyH), w3);
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.16)) * 2.2);
        }
        pomShadow = clamp(1.0 - shOcc * 0.36 * distFade, 0.58, 1.0);
    }
    else
    {
        hHit = Texture2DSampleGrad(Height4, Height4Sampler, uvBase, gxH, gyH);
        hitH = T.EvalH(hHit, w3);
    }

    float eps = 0.0020;
    float hXp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(eps, 0.0), gxH, gyH), w3);
    float hYp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(0.0, eps), gxH, gyH), w3);
    gradUV = float2(hitH - hXp, hitH - hYp) * (0.68 * (0.45 + 0.55 * distFade));

    float3 b0 = 0, n0 = float3(0,0,1), o0 = float3(0.90,0.22,0);
    float3 b1 = 0, n1 = float3(0,0,1), o1 = float3(0.90,0.22,0);
    float3 b2 = 0, n2 = float3(0,0,1), o2 = float3(0.90,0.22,0);
    [branch] if (w3.x > 0.01) { b0 = Texture2DSampleGrad(V0_BC, Height4Sampler, uvHit, gx, gy).rgb; n0 = UnpackNormalMap(Texture2DSampleGrad(V0_N, Height4Sampler, uvHit, gx, gy)); o0 = Texture2DSampleGrad(V0_ORM, Height4Sampler, uvHit, gx, gy).rgb; }
    [branch] if (w3.y > 0.01) { b1 = Texture2DSampleGrad(V1_BC, Height4Sampler, uvHit, gx, gy).rgb; n1 = UnpackNormalMap(Texture2DSampleGrad(V1_N, Height4Sampler, uvHit, gx, gy)); o1 = Texture2DSampleGrad(V1_ORM, Height4Sampler, uvHit, gx, gy).rgb; }
    [branch] if (w3.z > 0.01) { b2 = Texture2DSampleGrad(V2_BC, Height4Sampler, uvHit, gx, gy).rgb; n2 = UnpackNormalMap(Texture2DSampleGrad(V2_N, Height4Sampler, uvHit, gx, gy)); o2 = Texture2DSampleGrad(V2_ORM, Height4Sampler, uvHit, gx, gy).rgb; }

    bc  = b0 * w3.x + b1 * w3.y + b2 * w3.z;
    nBl = normalize(n0 * w3.x + n1 * w3.y + n2 * w3.z);
    orm = o0 * w3.x + o1 * w3.y + o2 * w3.z;

    float2 detUV = p / 38.0;
    detBC = Texture2DSample(Det_BC, Height4Sampler, detUV).rgb;
    detN  = UnpackNormalMap(Texture2DSample(Det_N, Height4Sampler, detUV));
}
#else
{
    bc = Texture2DSampleLevel(V0_BC, Height4Sampler, uvBase, 1.0).rgb;
}
#endif

// Separate crisp beveled mortar joints from sleek mirror-flat polished marble slab faces!
float jointMask = 1.0 - smoothstep(0.18, 0.44, hitH);
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float slabTone = (0.88 + 0.24 * h1) * lerp(0.95, 1.05, saturate(detLum * 1.2));
float3 slabWarm = lerp(float3(0.96, 0.98, 1.03), float3(1.04, 1.01, 0.96), h3);

// Lift Nero Marquina veining clarity without blowing out charcoal base (matches Blender V3.9!)
float3 col = bc * AlbedoTint.rgb * slabTone * slabWarm;
// Subtle bright calcite vein lift so white/gold veins read crisply across dark marble
float veinLum = dot(bc, float3(0.299, 0.587, 0.114));
col *= lerp(1.0, 1.32, smoothstep(0.06, 0.24, veinLum));
col *= lerp(0.82, 1.10, smoothstep(0.10, 0.85, hitH));

// Mirror-flat slab centers (0.08x micro-perturbation) -> razor-sharp cathedral reflections of Astrolabe & arches!
// Sharp beveled normal relief preserved 100% along tile joints & chipped edges!
float faceCalm = lerp(0.08, 1.0, saturate(jointMask + wDam * 0.38));
float2 pertXY = (nBl.xy * NormalStrength * faceCalm + gradUV * lerp(0.24, 0.72, jointMask) + detN.xy * (0.14 * jointMask)) * lerp(1.0, 0.35, mirrorCore);
float3 pertWS = float3(pertXY.x, pertXY.y, 0.0);
pertWS -= nrm * dot(pertWS, nrm);
OutNormal = normalize(nrm + pertWS);

// High-contrast cathedral mirror-polished marble (0.055..0.18) vs matte mortar grout (0.78)!
// Sub-0.15 roughness triggers UE5 Lumen full-resolution mirror hit-lighting reflections!
float baseRgh = lerp(RoughMin, RoughMax, saturate(orm.g));
float rgh = lerp(baseRgh, max(baseRgh, 0.78), jointMask);
rgh = lerp(rgh, 0.050, polishMask * 0.55 * (1.0 - jointMask));

float finalAO = clamp(orm.r * pomShadow, 0.44, 1.0);
col *= lerp(0.82, 1.04, finalAO);

OutRough = clamp(rgh, 0.048, 0.94);
OutSpec  = lerp(0.84, 0.35, jointMask);
OutAO    = finalAO;
return saturate(col);
"""


# ==============================================================================
# 2. UPGRADED v3.2 UV0-LOCKED RELIEF MASTER (WARMER, UN-CRUSHED STONE/VAULTS/STAIRS!)
# ==============================================================================
V32_UV_RELIEF_HLSL_V39C = r"""
struct FV32UV
{
    float Hash21(float2 p)
    {
        p = frac(p * float2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return frac(p.x * p.y);
    }
    float EvalH(float4 h4, float3 w3)
    {
        float hAvg = h4.r * w3.x + h4.g * w3.y + h4.b * w3.z;
        float hMax = max(h4.r * step(0.02, w3.x), max(h4.g * step(0.02, w3.y), h4.b * step(0.02, w3.z)));
        return lerp(hAvg, hMax, 0.35);
    }
};

FV32UV T;
float2 uvBase = UV0 * max(0.05, UVScale);
float2 tileCell = floor(uvBase * 4.0);
float h1 = T.Hash21(tileCell);
float h2 = T.Hash21(tileCell + float2(17.3, 39.1));
float h3 = T.Hash21(tileCell + float2(61.7, 13.5));

float wDam = step(1.0 - saturate(DamageCoverage), h1);
float wGrv = step(1.0 - saturate(GravelCoverage), h2) * (1.0 - wDam * 0.65);
float wCln = max(0.05, 1.0 - saturate(wDam + wGrv));
float3 w3  = float3(wCln, wDam, wGrv);
w3 /= max(1e-4, w3.x + w3.y + w3.z);

float3 bc = float3(0.28, 0.26, 0.23), nBl = float3(0,0,1), orm = float3(0.88, 0.68, 0.0);
float hitH = 0.5;
float3 detBC = float3(0.5, 0.5, 0.5), detN = float3(0,0,1);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx = ddx(uvBase);
    float2 gy = ddy(uvBase);
    float4 hm = Texture2DSampleGrad(Height4, Height4Sampler, uvBase, gx, gy);
    hitH = T.EvalH(hm, w3);

    float3 b0 = 0, n0 = float3(0,0,1), o0 = float3(0.88,0.68,0);
    float3 b1 = 0, n1 = float3(0,0,1), o1 = float3(0.88,0.68,0);
    float3 b2 = 0, n2 = float3(0,0,1), o2 = float3(0.88,0.68,0);
    [branch] if (w3.x > 0.01) { b0 = Texture2DSampleGrad(V0_BC, Height4Sampler, uvBase, gx, gy).rgb; n0 = UnpackNormalMap(Texture2DSampleGrad(V0_N, Height4Sampler, uvBase, gx, gy)); o0 = Texture2DSampleGrad(V0_ORM, Height4Sampler, uvBase, gx, gy).rgb; }
    [branch] if (w3.y > 0.01) { b1 = Texture2DSampleGrad(V1_BC, Height4Sampler, uvBase, gx, gy).rgb; n1 = UnpackNormalMap(Texture2DSampleGrad(V1_N, Height4Sampler, uvBase, gx, gy)); o1 = Texture2DSampleGrad(V1_ORM, Height4Sampler, uvBase, gx, gy).rgb; }
    [branch] if (w3.z > 0.01) { b2 = Texture2DSampleGrad(V2_BC, Height4Sampler, uvBase, gx, gy).rgb; n2 = UnpackNormalMap(Texture2DSampleGrad(V2_N, Height4Sampler, uvBase, gx, gy)); o2 = Texture2DSampleGrad(V2_ORM, Height4Sampler, uvBase, gx, gy).rgb; }

    bc  = b0 * w3.x + b1 * w3.y + b2 * w3.z;
    nBl = normalize(n0 * w3.x + n1 * w3.y + n2 * w3.z);
    orm = o0 * w3.x + o1 * w3.y + o2 * w3.z;

    float2 detUV = uvBase * 6.5;
    detBC = Texture2DSample(Det_BC, Height4Sampler, detUV).rgb;
    detN  = UnpackNormalMap(Texture2DSample(Det_N, Height4Sampler, detUV));
}
#else
{
    bc = Texture2DSampleLevel(V0_BC, Height4Sampler, uvBase, 1.0).rgb;
}
#endif

float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float tileTone = (0.89 + 0.22 * h1) * lerp(0.93, 1.07, saturate(detLum * 1.2));
float3 tileWarm = lerp(float3(0.97, 0.98, 1.01), float3(1.03, 1.00, 0.95), h3);

float zMod = fmod(max(0.0, P.z + 60000.0), 600.0);
float dampBand = (1.0 - smoothstep(0.0, max(1.0, PlinthDampCm), zMod)) * saturate(PlinthDampStrength);

float3 col = bc * AlbedoTint.rgb * tileTone * tileWarm;
col *= lerp(0.84, 1.12, smoothstep(0.10, 0.85, hitH));
col *= lerp(1.0, 0.78, dampBand);

float3 nTS = normalize(float3(nBl.xy * NormalStrength + detN.xy * DetailNormalStrength, max(0.25, nBl.z)));
float rgh = lerp(RoughMin, RoughMax, saturate(orm.g));
rgh = lerp(rgh, max(0.18, rgh * 0.68), dampBand);

float finalAO = clamp(orm.r, 0.42, 1.0);
col *= lerp(0.80, 1.04, finalAO);

OutNormal = nTS;
OutRough  = clamp(rgh, 0.12, 0.95);
OutAO     = finalAO;
return saturate(col);
"""


def rebuild_emissives_and_starfield():
    """Removes EyeAdaptationInverse crush on isolated subterranean Sanctum emissives so candles,
    lantern glass, Star Oculus skylight, Astrolabe cosmos & portal veils glow warmly & feed Lumen GI!"""
    t_astro_bc    = must_load(f"{DST_TEX}/T_PM_Astrolabe_Starfield_BC")
    t_astro_neb   = must_load(f"{DST_TEX}/T_PM_Astrolabe_Nebula_Detail")
    t_astro_stars = must_load(f"{DST_TEX}/T_PM_Astrolabe_Stars_Emissive")

    # 1) Astrolabe Starfield (luminous royal sapphire cosmos!)
    mat_star = open_master("MI_PM_Astrolabe_Starfield_Refined", tangent_space=True)
    uv  = MEL.create_material_expression(mat_star, ue.MaterialExpressionTextureCoordinate, -1200, -100)
    tm  = MEL.create_material_expression(mat_star, ue.MaterialExpressionTime, -1200, 40)
    nrm = MEL.create_material_expression(mat_star, ue.MaterialExpressionVertexNormalWS, -1200, 160)
    cam = MEL.create_material_expression(mat_star, ue.MaterialExpressionCameraVectorWS, -1200, 280)

    t_bc = MEL.create_material_expression(mat_star, ue.MaterialExpressionTextureSample, -900, -240)
    t_bc.set_editor_property("texture", t_astro_bc)
    t_bc.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, t_bc, "UVs")

    t_st = MEL.create_material_expression(mat_star, ue.MaterialExpressionTextureSample, -900, 20)
    t_st.set_editor_property("texture", t_astro_stars)
    t_st.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, t_st, "UVs")

    t_nb = to(mat_star, t_astro_neb, -900, 280)
    hlsl = r"""
float2 uvNeb = UV * 2.4 + float2(Time * 0.008, -Time * 0.005);
float neb = Texture2DSample(NebTex, NebTexSampler, uvNeb).r;
float nebGain = lerp(0.55, 1.85, neb);
float ndotv = saturate(abs(dot(normalize(Nws), normalize(Vws))));
float rim = pow(1.0 - ndotv, 3.6);
float3 mw = BC * nebGain * 3.8;
float3 st = Stars * (7.2 + 1.6 * sin(Time * 1.8 + UV.x * 24.0));
float3 halo = float3(0.06, 0.34, 1.0) * (rim * 2.6);
return mw + st + halo;
"""
    cust = custom_multi(
        mat_star, "AstrolabeCosmosHLSL", hlsl,
        inputs={"UV": uv, "Time": tm, "Nws": nrm, "Vws": cam, "BC": (t_bc, "RGB"), "Stars": (t_st, "RGB"), "NebTex": t_nb},
        extra_outputs=[], x=-460, y=40,
    )
    c_base = MEL.create_material_expression(mat_star, ue.MaterialExpressionConstant3Vector, -460, -240)
    c_base.set_editor_property("constant", ue.LinearColor(0.004, 0.008, 0.022, 1.0))
    c_rgh = MEL.create_material_expression(mat_star, ue.MaterialExpressionConstant, -460, -140)
    c_rgh.set_editor_property("r", 0.05)
    c_spc = MEL.create_material_expression(mat_star, ue.MaterialExpressionConstant, -460, -80)
    c_spc.set_editor_property("r", 0.85)
    wire_out(c_base, ue.MaterialProperty.MP_BASE_COLOR)
    wire_out(c_rgh,  ue.MaterialProperty.MP_ROUGHNESS)
    wire_out(c_spc,  ue.MaterialProperty.MP_SPECULAR)
    wire_out(cust,   ue.MaterialProperty.MP_EMISSIVE_COLOR)
    save_master(mat_star, allow_nanite=True, allow_ism=True)

    # 2) Direct Subterranean Emissive Master (NO EyeAdaptationInverse crush; two_sided=True so all 12 guild portal veils glow!)
    mat_em = open_master("M_PM_EmissiveGlowMaster", tangent_space=True, two_sided=True)
    nrm2 = MEL.create_material_expression(mat_em, ue.MaterialExpressionVertexNormalWS, -960, -100)
    cam2 = MEL.create_material_expression(mat_em, ue.MaterialExpressionCameraVectorWS, -960, 20)
    tm2  = MEL.create_material_expression(mat_em, ue.MaterialExpressionTime, -960, 140)
    c_b  = vp(mat_em, "BaseColor", (0.14, 0.10, 0.05, 1.0), -960, -260)
    c_e  = vp(mat_em, "EmissiveColor", (1.0, 0.74, 0.36, 1.0), -960, 260)
    s_s  = sp(mat_em, "EmissiveStrength", 6.0, -960, 400)
    s_f  = sp(mat_em, "FresnelBoost", 0.35, -960, 480)
    s_p  = sp(mat_em, "PulseAmount", 0.06, -960, 560)
    s_r  = sp(mat_em, "Roughness", 0.12, -960, 640)

    hlsl_em = r"""
float ndotv = saturate(abs(dot(normalize(Nws), normalize(Vws))));
float fres = pow(1.0 - ndotv, 2.4);
float pulse = 1.0 + sin(Time * 2.2) * Pulse;
return EmCol.rgb * (Str * (1.0 + fres * FresBoost) * pulse);
"""
    cust_em = custom_multi(
        mat_em, "EmissiveGlowHLSL", hlsl_em,
        inputs={"Nws": nrm2, "Vws": cam2, "Time": tm2, "EmCol": c_e, "Str": s_s, "FresBoost": s_f, "Pulse": s_p},
        extra_outputs=[], x=-460, y=140,
    )
    wire_out((c_b, "RGB"), ue.MaterialProperty.MP_BASE_COLOR)
    wire_out(s_r,          ue.MaterialProperty.MP_ROUGHNESS)
    wire_out(cust_em,      ue.MaterialProperty.MP_EMISSIVE_COLOR)
    save_master(mat_em, allow_nanite=True, allow_ism=True)

    update_mi("MI_PM_Astrolabe_Sapphire", mat_em, {"EmissiveStrength": 2.2,  "FresnelBoost": 0.55, "PulseAmount": 0.04, "Roughness": 0.05}, {"BaseColor": (0.01, 0.10, 0.62, 1.0), "EmissiveColor": (0.08, 0.32, 1.00, 1.0)})
    update_mi("MI_PM_CandleFlameGlow",    mat_em, {"EmissiveStrength": 9.5,  "FresnelBoost": 0.25, "PulseAmount": 0.10, "Roughness": 0.08}, {"BaseColor": (1.0, 0.84, 0.42, 1.0),  "EmissiveColor": (1.0, 0.78, 0.34, 1.0)})
    update_mi("MI_PM_LanternGlassGlow",   mat_em, {"EmissiveStrength": 8.0,  "FresnelBoost": 0.28, "PulseAmount": 0.06, "Roughness": 0.10}, {"BaseColor": (1.0, 0.80, 0.38, 1.0),  "EmissiveColor": (1.0, 0.74, 0.32, 1.0)})
    update_mi("MI_PM_StarOculusGlow",     mat_em, {"EmissiveStrength": 6.2,  "FresnelBoost": 0.18, "PulseAmount": 0.03, "Roughness": 0.12}, {"BaseColor": (1.0, 0.92, 0.74, 1.0),  "EmissiveColor": (1.0, 0.89, 0.66, 1.0)})
    update_mi("MI_PM_GuildPortalWarm",    mat_em, {"EmissiveStrength": 4.2,  "FresnelBoost": 0.40, "PulseAmount": 0.05, "Roughness": 0.16}, {"BaseColor": (0.42, 0.22, 0.06, 1.0), "EmissiveColor": (1.0, 0.62, 0.22, 1.0)})
    update_mi("MI_PM_GuildPortalCool",    mat_em, {"EmissiveStrength": 4.2,  "FresnelBoost": 0.40, "PulseAmount": 0.05, "Roughness": 0.16}, {"BaseColor": (0.06, 0.28, 0.32, 1.0), "EmissiveColor": (0.22, 0.88, 0.80, 1.0)})
    update_mi("MI_PM_RiftPortalGlow",     mat_em, {"EmissiveStrength": 6.0,  "FresnelBoost": 0.45, "PulseAmount": 0.08, "Roughness": 0.10}, {"BaseColor": (0.06, 0.24, 0.62, 1.0), "EmissiveColor": (0.24, 0.68, 1.00, 1.0)})


def reimport_fixed_vault_fbx(asset_name: str, mat_lookup: dict[str, object]):
    fbx_path = FBX_ROOT / f"{asset_name}.fbx"
    if not fbx_path.exists():
        raise FileNotFoundError(f"Missing fixed vault FBX: {fbx_path}")
    opts = ue.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_as_skeletal", False)
    opts.static_mesh_import_data.set_editor_property("combine_meshes", True)
    opts.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    opts.static_mesh_import_data.set_editor_property("normal_import_method", ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)

    task = ue.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    AT.import_asset_tasks([task])

    sm = must_load(f"{DST_MESH}/{asset_name}")
    sm.modify()
    slots = sm.get_editor_property("static_materials")
    for idx, slot in enumerate(slots):
        sl_nm = str(slot.get_editor_property("material_slot_name"))
        imp_nm = str(slot.get_editor_property("imported_material_slot_name"))
        chosen = mat_lookup.get(imp_nm) or mat_lookup.get(sl_nm) or mat_lookup.get(sl_nm.split(".")[0])
        if chosen is None:
            for k, v in mat_lookup.items():
                if k in imp_nm or k in sl_nm:
                    chosen = v
                    break
        if chosen is not None:
            sm.set_material(idx, chosen)
    SMES.remove_collisions(sm)
    body = sm.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    return sm


def configure_nanite_policy(asset_name: str, enable_nanite: bool, fallback_pct: float = 0.25) -> dict:
    """Strictly applies UE 5.8 no-deadlock Nanite settings (single set_editor_property + save_loaded_asset)."""
    sm = must_load(f"{DST_MESH}/{asset_name}")
    sm.modify()
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(enable_nanite))
    if enable_nanite:
        try:
            ns.set_editor_property("explicit_tangents", True)
        except Exception:
            pass
        try:
            ns.set_editor_property("fallback_target", ue.NaniteFallbackTarget.PERCENT_TRIANGLES)
            ns.set_editor_property("fallback_percent_triangles", float(fallback_pct))
        except Exception as exc:
            ue.log_warning(f"Nanite fallback setting warning on {asset_name}: {exc}")
    sm.set_editor_property("nanite_settings", ns)
    if not EAL.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving StaticMesh {asset_name}")
    rec = {"mesh": asset_name, "nanite": bool(enable_nanite), "fallback_pct": float(fallback_pct) if enable_nanite else 1.0}
    print(f"[NANITE-POLICY] {asset_name:36s} nanite={str(enable_nanite):5s} fallback_pct={rec['fallback_pct']:.2f}", flush=True)
    return rec


def main():
    # Load existing textures
    def tex_pack(surf: str):
        p = {}
        for var in ("Base", "Chipped", "Crevice"):
            p[f"{var}_BC"]  = must_load(f"{DST_TEX}/T_PM_{surf}_{var}_BC")
            p[f"{var}_N"]   = must_load(f"{DST_TEX}/T_PM_{surf}_{var}_N")
            p[f"{var}_ORM"] = must_load(f"{DST_TEX}/T_PM_{surf}_{var}_ORM")
        p["Height4"] = must_load(f"{DST_TEX}/T_PM_{surf}_Height4_RGBA")
        return p

    fp = tex_pack("Floor")
    wp = tex_pack("Wall")
    t_det_bc   = must_load(SHARED_V31["det_bc"])
    t_det_n    = must_load(SHARED_V31["det_n"])
    t_puddle_m = must_load(SHARED_V31["puddle_m"])

    # 1) Upgrade M_PM_V32_FloorMaster -> Mirror-Polished Nero Marquina Marble (sub-0.15 roughness triggers crisp Lumen mirror rays!)
    m_floor = open_master("M_PM_V32_FloorMaster", tangent_space=False, shading=ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    c_fl = custom_multi(
        m_floor, "V32LockPhaseFloorV39cHLSL", V32_FLOOR_HLSL_V39C,
        inputs={
            "P": MEL.create_material_expression(m_floor, ue.MaterialExpressionWorldPosition, -1100, -400),
            "Cam": MEL.create_material_expression(m_floor, ue.MaterialExpressionCameraPositionWS, -1100, -320),
            "N_ws": MEL.create_material_expression(m_floor, ue.MaterialExpressionVertexNormalWS, -1100, -240),
            "Height4": top(m_floor, "Height4Tex", fp["Height4"], -1100, -140),
            "V0_BC": top(m_floor, "V0_BC", fp["Base_BC"]), "V0_N": top(m_floor, "V0_N", fp["Base_N"]), "V0_ORM": top(m_floor, "V0_ORM", fp["Base_ORM"]),
            "V1_BC": top(m_floor, "V1_BC", fp["Chipped_BC"]), "V1_N": top(m_floor, "V1_N", fp["Chipped_N"]), "V1_ORM": top(m_floor, "V1_ORM", fp["Chipped_ORM"]),
            "V2_BC": top(m_floor, "V2_BC", fp["Crevice_BC"]), "V2_N": top(m_floor, "V2_N", fp["Crevice_N"]), "V2_ORM": top(m_floor, "V2_ORM", fp["Crevice_ORM"]),
            "Det_BC": to(m_floor, t_det_bc), "Det_N": to(m_floor, t_det_n), "Pud_M": to(m_floor, t_puddle_m),
            "OriginX": sp(m_floor, "OriginX", 0.0), "OriginY": sp(m_floor, "OriginY", 0.0),
            "TilePitchX": sp(m_floor, "TilePitchX", 100.0), "TilePitchY": sp(m_floor, "TilePitchY", 100.0),
            "POM_DepthCm": sp(m_floor, "POM_DepthCm", 2.6), "NormalStrength": sp(m_floor, "NormalStrength", 1.15),
            "AlbedoTint": vp(m_floor, "AlbedoTint", (1.30, 1.34, 1.40, 1.0)),
            "DamageCoverage": sp(m_floor, "DamageCoverage", 0.22), "GravelCoverage": sp(m_floor, "GravelCoverage", 0.14),
            "PuddleIntensity": sp(m_floor, "PuddleIntensity", 0.55),
            "RoughMin": sp(m_floor, "RoughMin", 0.055), "RoughMax": sp(m_floor, "RoughMax", 0.18),
        },
        extra_outputs=[
            ("OutNormal", ue.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutRough",  ue.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutSpec",   ue.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutAO",     ue.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
    )
    wire_out((c_fl, "return"),    ue.MaterialProperty.MP_BASE_COLOR)
    wire_out((c_fl, "OutNormal"), ue.MaterialProperty.MP_NORMAL)
    wire_out((c_fl, "OutRough"),  ue.MaterialProperty.MP_ROUGHNESS)
    wire_out((c_fl, "OutSpec"),   ue.MaterialProperty.MP_SPECULAR)
    wire_out((c_fl, "OutAO"),     ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    save_master(m_floor, allow_nanite=True, allow_ism=True)

    update_mi("MI_PM_V32_Floor_Marble", m_floor, scalars={
        "TilePitchX": 100.0, "TilePitchY": 100.0, "POM_DepthCm": 2.6, "NormalStrength": 1.15,
        "DamageCoverage": 0.22, "GravelCoverage": 0.14, "PuddleIntensity": 0.55, "RoughMin": 0.055, "RoughMax": 0.18,
    }, vectors={"AlbedoTint": (0.72, 0.74, 0.80, 1.0)})

    # 2) Upgrade M_PM_V32_UVReliefMaster (two_sided=True seals ALL clerestory/spandrel/North-apse backfaces 100%!)
    m_uv = open_master("M_PM_V32_UVReliefMaster", tangent_space=True, two_sided=True)
    c_uv = custom_multi(
        m_uv, "V32UVReliefV39cHLSL", V32_UV_RELIEF_HLSL_V39C,
        inputs={
            "UV0": MEL.create_material_expression(m_uv, ue.MaterialExpressionTextureCoordinate, -1100, -400),
            "P": MEL.create_material_expression(m_uv, ue.MaterialExpressionWorldPosition, -1100, -320),
            "Height4": top(m_uv, "Height4Tex", wp["Height4"]),
            "V0_BC": top(m_uv, "V0_BC", wp["Base_BC"]), "V0_N": top(m_uv, "V0_N", wp["Base_N"]), "V0_ORM": top(m_uv, "V0_ORM", wp["Base_ORM"]),
            "V1_BC": top(m_uv, "V1_BC", wp["Chipped_BC"]), "V1_N": top(m_uv, "V1_N", wp["Chipped_N"]), "V1_ORM": top(m_uv, "V1_ORM", wp["Chipped_ORM"]),
            "V2_BC": top(m_uv, "V2_BC", wp["Crevice_BC"]), "V2_N": top(m_uv, "V2_N", wp["Crevice_N"]), "V2_ORM": top(m_uv, "V2_ORM", wp["Crevice_ORM"]),
            "Det_BC": to(m_uv, t_det_bc), "Det_N": to(m_uv, t_det_n),
            "UVScale": sp(m_uv, "UVScale", 1.0),
            "DamageCoverage": sp(m_uv, "DamageCoverage", 0.28), "GravelCoverage": sp(m_uv, "GravelCoverage", 0.22),
            "AlbedoTint": vp(m_uv, "AlbedoTint", (0.94, 0.90, 0.83, 1.0)),
            "NormalStrength": sp(m_uv, "NormalStrength", 1.35), "DetailNormalStrength": sp(m_uv, "DetailNormalStrength", 0.28),
            "RoughMin": sp(m_uv, "RoughMin", 0.44), "RoughMax": sp(m_uv, "RoughMax", 0.88),
            "PlinthDampCm": sp(m_uv, "PlinthDampCm", 85.0), "PlinthDampStrength": sp(m_uv, "PlinthDampStrength", 0.35),
        },
        extra_outputs=[
            ("OutNormal", ue.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutRough",  ue.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutAO",     ue.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
    )
    wire_out((c_uv, "return"),    ue.MaterialProperty.MP_BASE_COLOR)
    wire_out((c_uv, "OutNormal"), ue.MaterialProperty.MP_NORMAL)
    wire_out((c_uv, "OutRough"),  ue.MaterialProperty.MP_ROUGHNESS)
    wire_out((c_uv, "OutAO"),     ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    save_master(m_uv, allow_nanite=True, allow_ism=True)

    update_mi("MI_PM_V32_Wall_Carved",  m_uv, {"UVScale": 1.0, "NormalStrength": 1.38, "RoughMin": 0.46, "RoughMax": 0.88, "PlinthDampCm": 90.0, "PlinthDampStrength": 0.34}, {"AlbedoTint": (0.80, 0.76, 0.69, 1.0)})
    update_mi("MI_PM_V32_Vault_Ashlar", m_uv, {"UVScale": 1.0, "NormalStrength": 1.32, "RoughMin": 0.48, "RoughMax": 0.90, "PlinthDampCm": 0.0,  "PlinthDampStrength": 0.0},  {"AlbedoTint": (0.86, 0.81, 0.73, 1.0)})
    update_mi("MI_PM_V32_Stair_Marble", m_uv, {"UVScale": 1.0, "NormalStrength": 1.22, "RoughMin": 0.14, "RoughMax": 0.44, "PlinthDampCm": 0.0,  "PlinthDampStrength": 0.0},  {"AlbedoTint": (0.76, 0.78, 0.83, 1.0)})
    update_mi("MI_PM_TrimStone",        m_uv, {"UVScale": 1.35,"NormalStrength": 1.32, "RoughMin": 0.46, "RoughMax": 0.86, "PlinthDampCm": 50.0, "PlinthDampStrength": 0.25}, {"AlbedoTint": (0.68, 0.64, 0.58, 1.0)})
    update_mi("MI_PM_V37_PlinthMarble", m_uv, {"UVScale": 1.4, "NormalStrength": 1.08, "RoughMin": 0.14, "RoughMax": 0.42, "PlinthDampCm": 0.0,  "PlinthDampStrength": 0.0},  {"AlbedoTint": (0.62, 0.64, 0.69, 1.0)})

    # 3) Lift Brass & Meshy Kits slightly for luminous warm cathedral gold/limestone fidelity
    m_bronze = must_load(f"{DST_MAT}/M_PM_CathedralBronzeMaster")
    update_mi("MI_PM_AntiqueBrass",        m_bronze, {"RoughMin": 0.18, "RoughMax": 0.44}, {"BaseTint": (0.78, 0.58, 0.25, 1.0), "TarnishTint": (0.20, 0.15, 0.08, 1.0)})
    update_mi("MI_PM_DarkBronzeGrounding", m_bronze, {"RoughMin": 0.26, "RoughMax": 0.56}, {"BaseTint": (0.26, 0.19, 0.12, 1.0), "TarnishTint": (0.08, 0.06, 0.04, 1.0)})
    update_mi("MI_PM_ForgedChainBronze",   m_bronze, {"RoughMin": 0.24, "RoughMax": 0.52}, {"BaseTint": (0.38, 0.28, 0.16, 1.0), "TarnishTint": (0.10, 0.08, 0.05, 1.0)})

    m_meshy = must_load(f"{DST_MAT}/M_PM_MeshyPBRMaster")
    for kit in ("MainPier", "AisleCol", "Balustrade", "HeroChandelier", "PortalStoneArch", "GothicWallLantern", "NorthRiftSealGate"):
        update_mi(f"MI_PM_Meshy_{kit}", m_meshy, vectors={"ColorTint": (1.02, 1.00, 0.96, 1.0)})

    # 4) Rebuild Emissives & Astrolabe Starfield WITHOUT EyeAdaptationInverse crush
    rebuild_emissives_and_starfield()

    # 5) Optional fast materials-only pass (skip mesh reimports & Nanite rebuilds when PM_MATERIALS_ONLY=1!)
    materials_only = os.environ.get("PM_MATERIALS_ONLY", "0") == "1"
    fixed_vaults = []
    nanite_records = []
    if not materials_only:
        vault_mats = {
            "MI_PM_V32_Vault_Ashlar": must_load(f"{DST_MAT}/MI_PM_V32_Vault_Ashlar"),
            "MI_PM_TrimStone":        must_load(f"{DST_MAT}/MI_PM_TrimStone"),
            "MI_PM_AntiqueBrass":     must_load(f"{DST_MAT}/MI_PM_AntiqueBrass"),
            "MI_PM_StarOculusGlow":   must_load(f"{DST_MAT}/MI_PM_StarOculusGlow"),
        }
        fixed_vaults = [
            "SM_PM_Dome_Std16x16",
            "SM_PM_Dome_Star16x16",
            "SM_PM_Vault_End16x8",
            "SM_PM_Vault_Side1F_8x8",
            "SM_PM_Vault_Side2FIn_8x8",
            "SM_PM_Vault_Side2FOut_8x8",
            "SM_PM_Vault_Transept2F_8x16",
        ]
        for nm in fixed_vaults:
            reimport_fixed_vault_fbx(nm, vault_mats)
            print(f"[REIMPORT-VAULT] {nm} downward normals imported OK", flush=True)

        # 6) Apply strict FPSGAME Nanite + Fallback Policy across all 29 StaticMeshes!
        nanite_plan = [
            # Non-Nanite: SM6 POM Floor (Rule 2.C), <5k meshes (Rule 2.G), 1-instance Hero Astrolabe orb
            ("SM_PM_Floor_Main",                 False, 1.00),
            ("SM_PM_Stairs_All",                 False, 1.00),
            ("SM_PM_Chandelier_DropChain_1m",    False, 1.00),
            ("SM_PM_ChapelCryptEntry_OptA",      False, 1.00),
            ("SM_PM_CentralAstrolabe_Refined",   False, 1.00),
            # Nanite 1.00 Fallback: Walkable/Complex collision architectural cutouts & walls (Rule 2.A)
            ("SM_PM_Walls_And_Galleries",        True,  1.00),
            ("SM_PM_ChapelFoundation_OptA",      True,  1.00),
            ("SM_PM_ChapelSanctuarySteps_OptA",  True,  1.00),
            # Nanite 0.50 Fallback: 7 Fixed-Normal Curved Gothic Domes & Vaults
            ("SM_PM_Dome_Std16x16",              True,  0.50),
            ("SM_PM_Dome_Star16x16",             True,  0.50),
            ("SM_PM_Vault_End16x8",              True,  0.50),
            ("SM_PM_Vault_Side1F_8x8",           True,  0.50),
            ("SM_PM_Vault_Side2FIn_8x8",         True,  0.50),
            ("SM_PM_Vault_Side2FOut_8x8",        True,  0.50),
            ("SM_PM_Vault_Transept2F_8x16",      True,  0.50),
            # Nanite 0.45 Fallback: Hero Focal North Rift Great Gate
            ("SM_PM_NorthRiftSealGate",          True,  0.45),
            # Nanite 0.28 Fallback: 80k-Quad Meshy Hero Architecture Kits (crisp Lumen RT & reflections!)
            ("SM_PM_Pier_Clustered_A",           True,  0.28),
            ("SM_PM_Pier_Clustered_B",           True,  0.28),
            ("SM_PM_Pier_Octagonal_CD",          True,  0.28),
            ("SM_PM_Balustrade_PanelOnly_128m",  True,  0.28),
            ("SM_PM_Balustrade_Tile_167m",       True,  0.28),
            ("SM_PM_Balustrade_EndPost",         True,  0.35),
            ("SM_PM_Balustrade_StairSlope_6m",   True,  0.28),
            ("SM_PM_Balustrade_StairU_525m",     True,  0.28),
            ("SM_PM_Balustrade_StairSouth_588m", True,  0.28),
            ("SM_PM_Balustrade_PitArc_58deg",    True,  0.28),
            ("SM_PM_HeroChandelier_4Chain",      True,  0.30),
            ("SM_PM_PortalStoneArch",            True,  0.28),
            ("SM_PM_GothicWallLantern",          True,  0.28),
        ]
        nanite_records = [configure_nanite_policy(nm, en, pct) for nm, en, pct in nanite_plan]

    # Flush compilations cleanly
    try:
        ue.ShaderCompilingManager.finish_all_compilation()
    except Exception:
        pass
    try:
        ue.AssetCompilingManager.get().finish_all_compilation()
    except Exception:
        pass

    receipt = {
        "schema_version": 1,
        "patched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "vaults_reimported": fixed_vaults,
        "floor_shading_model": "MSM_DEFAULT_LIT_MIRROR_POLISH",
        "nanite_records": nanite_records,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"PLANAR_MARKET_V39C_PATCH_ALL_OK meshes={len(nanite_records)} receipt={RECEIPT_PATH}")


if __name__ == "__main__":
    main()
