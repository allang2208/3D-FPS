"""UE 5.8 Headless Importer & SM6 Material/Nanite/Collision Publisher for FPSGAME PlanarMarket Grand Sanctum (V3.9b)
and Village Chapel Option A Underground Crypt Entrance.

Mandatory V4.2 Queue Guard:
  Must be invoked ONLY via `FPSGAME/Tools/Build/Invoke-UEPython.ps1 -ScriptPath ...`.
  Calls `ue_python_queue.require_ue_ticket(__file__, writes=True)` before touching any UE assets!

Publishes cleanly under `/Game/WorldGeneration/PlanarMarket/{Textures,Materials,Meshes}/`
(ZERO mutation to existing OldChapel or GodSpace assets!):
  - 67 streaming-compliant textures (40 v3.2 4-surface PBR + 21 Meshy 4K PBR + 6 GodSpace Astrolabe PBR)
  - Zero-error SM6 materials (`used_with_nanite=True`, `used_with_instanced_static_meshes=True`):
      * M_PM_V32_FloorMaster + MI_PM_V32_Floor_Marble (v3.2 Lock-Phase World-Space POM + 38cm Detail + Mirror Sheen)
      * M_PM_V32_UVReliefMaster + MI_PM_V32_{Wall_Carved,Vault_Ashlar,Stair_Marble} + MI_PM_TrimStone + MI_PM_V37_PlinthMarble
      * M_PM_CathedralBronzeMaster + MI_PM_{AntiqueBrass,DarkBronzeGrounding,ForgedChainBronze}
      * M_PM_MeshyPBRMaster + 7 Meshy Hero Kit MIs (w/ bottom capillary grounding on piers & archways)
      * Astrolabe Starfield / EngravedGold / Sapphire + 6 EyeAdaptation-safe Emissives
      * M_PM_ColumnContactAO_Decal (pure native-node MD_DEFERRED_DECAL, ZERO Custom HLSL!)
  - 29 StaticMeshes (10 Architecture + 15 Meshy Components + 1 Joined Astrolabe + 3 Chapel Option A Cutout/Crypt Meshes)
    with Nanite enabled on opaque architecture & high-poly Meshy meshes and clean physics collision:
      * Stairs & CryptEntry -> explicit UCX smooth ramp convex collision (`CTF_UseSimpleAsComplex`)
      * Floor & Walls & Chapel Cutouts -> exact `CTF_UseComplexAsSimple`
      * PortalStoneArch -> 3 fitted KBoxElem boxes (Left Jamb + Right Jamb + Lintel, hollow walkable arch!)
      * Piers, Balustrades, NorthGate, Astrolabe -> fitted simple KBoxElem (`CTF_UseSimpleAsComplex`, zero high-poly Chaos!)
      * Overhead Domes, Vaults, Chandeliers, DropChains, WallLanterns -> clean NoCollision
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

# Mandatory V4.2 admission guard BEFORE touching any UE package!
ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as ue  # noqa: E402

SRC_ROOT     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32")
FBX_ROOT     = SRC_ROOT / "04_Architecture" / "FBX_UE5"
MESHY_FBX    = FBX_ROOT / "MeshyComponents"
MESHY_TEX    = SRC_ROOT / "06_MeshyAssets" / "Textures"
GODSPACE_TEX = Path(r"D:/FPS3D/FPSGAME/SourceAssets/GodSpaceCoreStarfield20261005/DetailV4/Authored/Textures")
RECEIPT_PATH = SRC_ROOT / "04_Architecture" / "ue5_planar_market_import_receipt.json"

DST_ROOT = "/Game/WorldGeneration/PlanarMarket"
DST_TEX  = f"{DST_ROOT}/Textures"
DST_MAT  = f"{DST_ROOT}/Materials"
DST_MESH = f"{DST_ROOT}/Meshes"

EAL  = ue.EditorAssetLibrary
AT   = ue.AssetToolsHelpers.get_asset_tools()
MEL  = ue.MaterialEditingLibrary
SMES = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)

# Verified SM6=0 shared v3.1 textures (strictly no TC_Grayscale!)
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


def import_tex(src: Path, name: str, comp, srgb: bool, max_sz: int, lod_group, keep_alpha: bool = False):
    if not src.exists():
        raise FileNotFoundError(f"Missing PNG source: {src}")
    EAL.make_directory(DST_TEX)
    pkg = f"{DST_TEX}/{name}"
    if EAL.does_asset_exist(pkg):
        existing = ue.load_asset(pkg)
        if isinstance(existing, ue.Texture2D):
            return existing
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = DST_TEX
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    AT.import_asset_tasks([task])

    tex = ue.load_asset(pkg)
    if not isinstance(tex, ue.Texture2D):
        raise RuntimeError(f"Failed importing Texture2D {pkg}")
    tex.modify()
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("srgb", bool(srgb))
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("virtual_texture_streaming", False)
    tex.set_editor_property("max_texture_size", int(max_sz))
    tex.set_editor_property("lod_group", lod_group)
    tex.set_editor_property("address_x", ue.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", ue.TextureAddress.TA_WRAP)
    tex.set_editor_property("compression_no_alpha", not bool(keep_alpha))
    if keep_alpha:
        try:
            tex.set_editor_property("compression_quality", ue.TextureCompressionQuality.TCQ_HIGHEST)
        except Exception:
            pass
    if not EAL.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving texture {pkg}")
    return tex


def sampler_type_for(tex):
    comp = tex.get_editor_property("compression_settings")
    srgb = bool(tex.get_editor_property("srgb"))
    if comp == ue.TextureCompressionSettings.TC_NORMALMAP:
        return ue.MaterialSamplerType.SAMPLERTYPE_NORMAL
    if comp == ue.TextureCompressionSettings.TC_MASKS:
        return ue.MaterialSamplerType.SAMPLERTYPE_MASKS
    return ue.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR


def open_master(name: str, tangent_space: bool = True, blend=None, shading=None, two_sided: bool = False, domain=None):
    EAL.make_directory(DST_MAT)
    pkg = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(pkg):
        mat = ue.load_asset(pkg)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = AT.create_asset(name, DST_MAT, ue.Material, ue.MaterialFactoryNew())
    if domain is not None:
        mat.set_editor_property("material_domain", domain)
    else:
        mat.set_editor_property("material_domain", ue.MaterialDomain.MD_SURFACE)
    mat.set_editor_property("blend_mode", blend if blend is not None else ue.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", shading if shading is not None else ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("tangent_space_normal", bool(tangent_space))
    mat.set_editor_property("two_sided", bool(two_sided))
    return mat


def save_master(mat, allow_nanite: bool = True, allow_ism: bool = True):
    if allow_nanite or allow_ism:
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


def make_mi(name: str, parent, scalars: dict | None = None, vectors: dict | None = None, textures: dict | None = None):
    EAL.make_directory(DST_MAT)
    pkg = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(pkg):
        mi = ue.load_asset(pkg)
        if not isinstance(mi, ue.MaterialInstanceConstant):
            EAL.delete_asset(pkg)
            mi = AT.create_asset(name, DST_MAT, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    else:
        mi = AT.create_asset(name, DST_MAT, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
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
# 1. v3.2 LOCK-PHASE AI-RELIEF FLOOR MASTER (WORLD-SPACE LOCK-PHASE + POM + 38cm DETAIL + MIRROR SHEEN!)
# ==============================================================================
V32_FLOOR_HLSL = r"""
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

// 2) Per-Tile Deterministic Hash breaking repetition across discrete palace marble slabs!
float h1 = T.Hash21(tileCell);
float h2 = T.Hash21(tileCell + float2(19.7, 43.1));
float h3 = T.Hash21(tileCell + float2(71.3, 11.9));

float wDam = step(1.0 - saturate(DamageCoverage), h1);
float wGrv = step(1.0 - saturate(GravelCoverage), h2) * (1.0 - wDam * 0.65);
float wCln = max(0.05, 1.0 - saturate(wDam + wGrv));
float3 w3  = float3(wCln, wDam, wGrv);
w3 /= max(1e-4, w3.x + w3.y + w3.z);

// 3) Subtle palace polish/puddle sheen variation (T_Puddle_02_M @ 4.6m + 2.15m)
float pud1 = Texture2DSample(Pud_M, Height4Sampler, p / 460.0 + float2(0.13, 0.27)).r;
float pud2 = Texture2DSample(Pud_M, Height4Sampler, p / 215.0 + float2(0.61, 0.09)).r;
float wetMask    = smoothstep(0.42, 0.74, saturate(pud1 * 0.65 + pud2 * 0.45)) * saturate(PuddleIntensity);
float puddleCore = smoothstep(0.60, 0.86, wetMask);

float2 uvHit = uvBase;
float4 hHit  = float4(0.5, 0.5, 0.5, 0.5);
float  hitH  = 0.5;
float  pomShadow = 1.0;
float2 gradUV = float2(0.0, 0.0);

float3 bc = float3(0.14, 0.15, 0.16), nBl = float3(0,0,1), orm = float3(0.88, 0.28, 0.0);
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
    float waterCalm = lerp(1.0, 0.20, puddleCore);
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
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.16)) * 2.3);
        }
        pomShadow = clamp(1.0 - shOcc * 0.42 * distFade, 0.54, 1.0);
    }
    else
    {
        hHit = Texture2DSampleGrad(Height4, Height4Sampler, uvBase, gxH, gyH);
        hitH = T.EvalH(hHit, w3);
    }

    float eps = 0.0020;
    float hXp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(eps, 0.0), gxH, gyH), w3);
    float hYp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(0.0, eps), gxH, gyH), w3);
    gradUV = float2(hitH - hXp, hitH - hYp) * (0.72 * (0.45 + 0.55 * distFade));

    float3 b0 = 0, n0 = float3(0,0,1), o0 = float3(0.85,0.45,0);
    float3 b1 = 0, n1 = float3(0,0,1), o1 = float3(0.85,0.45,0);
    float3 b2 = 0, n2 = float3(0,0,1), o2 = float3(0.85,0.45,0);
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

// Mirror-flat palace marble slabs (beveled joints stay sharp, polished face flat for realistic reflection!)
float jointMask = 1.0 - smoothstep(0.18, 0.44, hitH);
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float slabTone = (0.88 + 0.22 * h1) * lerp(0.92, 1.08, saturate(detLum * 1.2));
float3 slabWarm = lerp(float3(0.96, 0.98, 1.02), float3(1.03, 1.00, 0.96), h3);
float3 col = bc * AlbedoTint.rgb * slabTone * slabWarm;
col *= lerp(0.74, 1.10, smoothstep(0.10, 0.85, hitH));
col *= lerp(1.0, 0.78, wetMask);

// Keep slab centers sleek and glossy, emphasize normal relief on joints & chipped bevels
float faceCalm = lerp(0.24, 1.0, saturate(jointMask + wDam * 0.55));
float2 pertXY = (nBl.xy * NormalStrength * faceCalm + gradUV * 0.58 + detN.xy * 0.16) * lerp(1.0, 0.22, puddleCore);
float3 pertWS = float3(pertXY.x, pertXY.y, 0.0);
pertWS -= nrm * dot(pertWS, nrm);
OutNormal = normalize(nrm + pertWS);

// High-contrast cathedral polished marble vs matte mortar joints (0.14..0.76 dynamic spread!)
float baseRgh = lerp(RoughMin, RoughMax, saturate(orm.g));
float rgh = lerp(baseRgh, max(baseRgh, 0.72), jointMask);
rgh = lerp(rgh, 0.14, wetMask * 0.68);
rgh = lerp(rgh, 0.11, puddleCore);

float finalAO = clamp(orm.r * pomShadow, 0.32, 1.0);
col *= lerp(0.72, 1.04, finalAO);

OutRough = clamp(rgh, 0.10, 0.94);
OutSpec  = lerp(lerp(0.56, 0.68, wetMask), 0.76, puddleCore);
OutAO    = finalAO;
return saturate(col);
"""


# ==============================================================================
# 2. v3.2 UV0-LOCKED RELIEF MASTER (WALLS, VAULTS, DOMES, STAIRS, TRIM, PLINTHS — TANGENT-SPACE!)
# ==============================================================================
V32_UV_RELIEF_HLSL = r"""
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

float3 bc = float3(0.22, 0.21, 0.19), nBl = float3(0,0,1), orm = float3(0.85, 0.72, 0.0);
float hitH = 0.5;
float3 detBC = float3(0.5, 0.5, 0.5), detN = float3(0,0,1);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx = ddx(uvBase);
    float2 gy = ddy(uvBase);
    float4 hm = Texture2DSampleGrad(Height4, Height4Sampler, uvBase, gx, gy);
    hitH = T.EvalH(hm, w3);

    float3 b0 = 0, n0 = float3(0,0,1), o0 = float3(0.85,0.75,0);
    float3 b1 = 0, n1 = float3(0,0,1), o1 = float3(0.85,0.75,0);
    float3 b2 = 0, n2 = float3(0,0,1), o2 = float3(0.85,0.75,0);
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
float tileTone = (0.87 + 0.24 * h1) * lerp(0.91, 1.09, saturate(detLum * 1.2));
float3 tileWarm = lerp(float3(0.96, 0.98, 1.01), float3(1.03, 1.00, 0.95), h3);

// Subtle vertical capillary damp near 1F/2F floor transitions (v3.1 grounding!)
float zMod = fmod(max(0.0, P.z + 60000.0), 600.0);
float dampBand = (1.0 - smoothstep(0.0, max(1.0, PlinthDampCm), zMod)) * saturate(PlinthDampStrength);

float3 col = bc * AlbedoTint.rgb * tileTone * tileWarm;
col *= lerp(0.76, 1.12, smoothstep(0.10, 0.85, hitH));
col *= lerp(1.0, 0.72, dampBand);

float3 nTS = normalize(float3(nBl.xy * NormalStrength + detN.xy * DetailNormalStrength, max(0.2, nBl.z)));
float rgh = lerp(RoughMin, RoughMax, saturate(orm.g));
rgh = lerp(rgh, max(0.16, rgh * 0.65), dampBand);

float finalAO = clamp(orm.r, 0.34, 1.0);
col *= lerp(0.74, 1.04, finalAO);

OutNormal = nTS;
OutRough  = clamp(rgh, 0.12, 0.96);
OutAO     = finalAO;
return saturate(col);
"""


# ==============================================================================
# 3. WEATHERED CATHEDRAL BRONZE MASTER (4K SUBSTRATE WEAR + PATINA MOTTLING)
# ==============================================================================
BRONZE_HLSL = r"""
float3 wp = P * 0.01;
float3 nrm = abs(normalize(N_ws + float3(0,0,1e-4)));
float2 uvT = (nrm.z > 0.6) ? wp.xy : ((nrm.x > 0.6) ? wp.yz : wp.xz);

float3 wN = UnpackNormalMap(Texture2DSample(Wear_N, Wear_NSampler, uvT * 1.8));
float  wR = Texture2DSample(Wear_R, Wear_NSampler, uvT * 1.8).r;
float3 bN = UnpackNormalMap(Texture2DSample(Brush_N, Wear_NSampler, uvT * 3.4));

// Macro patina oxidation mottling (rich aged cathedral bronze depth, never flat shiny plastic gold!)
float m1 = 0.5 + 0.5 * sin(wp.x * 2.1 + sin(wp.y * 1.7 + wp.z * 2.3) * 1.6);
float m2 = 0.5 + 0.5 * cos(wp.y * 3.4 - wp.x * 2.7 + wp.z * 1.9);
float patina = saturate(m1 * 0.55 + m2 * 0.45);
float wearMix = saturate(0.25 + 0.55 * wR + 0.28 * patina);

float3 col = lerp(TarnishTint.rgb, BaseTint.rgb, wearMix);
OutMetal  = lerp(0.62, 0.92, wearMix);
OutRough  = clamp(lerp(RoughMax, RoughMin, wearMix), 0.18, 0.72);
OutNormal = normalize(float3((wN.xy * 0.55 + bN.xy * 0.35), 1.0));
return saturate(col);
"""


# ==============================================================================
# 4. MESHY HERO KIT 4K PBR MASTER (w/ OPTIONAL BOTTOM CAPILLARY GROUNDING)
# ==============================================================================
def build_meshy_pbr_master(sample_bc, sample_n, sample_orm):
    mat = open_master("M_PM_MeshyPBRMaster", tangent_space=True)
    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1200, -100)
    t_bc = MEL.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -920, -260)
    t_bc.set_editor_property("parameter_name", "BaseColorTex")
    t_bc.set_editor_property("texture", sample_bc)
    t_bc.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, t_bc, "UVs")

    t_n = MEL.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -920, 20)
    t_n.set_editor_property("parameter_name", "NormalTex")
    t_n.set_editor_property("texture", sample_n)
    t_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv, t_n, "UVs")

    t_orm = MEL.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -920, 300)
    t_orm.set_editor_property("parameter_name", "ORMTex")
    t_orm.set_editor_property("texture", sample_orm)
    t_orm.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv, t_orm, "UVs")

    # Local Z capillary grounding (uses ObjectLocalPosition Z -> zero Z-offset dependency!)
    lp = MEL.create_material_expression(mat, ue.MaterialExpressionTransformPosition, -920, 560)
    lp.set_editor_property("transform_source_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    lp.set_editor_property("transform_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    wp = MEL.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -1180, 560)
    wire(wp, lp, "")

    c_tint   = vp(mat, "ColorTint", (0.94, 0.93, 0.91, 1.0), -920, -480)
    s_r_min  = sp(mat, "RoughnessMin", 0.22, -920, 760)
    s_r_max  = sp(mat, "RoughnessMax", 0.90, -920, 840)
    s_met    = sp(mat, "MetallicMult", 1.0,  -920, 920)
    s_cap_h  = sp(mat, "CapillaryHeightCm", 0.0, -920, 1000)
    s_cap_d  = sp(mat, "CapillaryDarken",   0.74, -920, 1080)

    hlsl = r"""
float damp = (CapH > 1.0) ? (1.0 - smoothstep(0.0, CapH, max(0.0, LocalPos.z))) : 0.0;
float3 col = BC * Tint.rgb * lerp(1.0, CapDark, damp);
OutRough = clamp(lerp(RMin, RMax, ORM.g) * lerp(1.0, 0.72, damp), 0.14, 0.96);
OutMetal = saturate(ORM.b * MetMult);
OutAO    = clamp(ORM.r, 0.28, 1.0);
return saturate(col);
"""
    cust = custom_multi(
        mat, "MeshyPBRGroundHLSL", hlsl,
        inputs={
            "BC": (t_bc, "RGB"), "ORM": (t_orm, "RGB"), "Tint": c_tint,
            "LocalPos": lp, "RMin": s_r_min, "RMax": s_r_max, "MetMult": s_met,
            "CapH": s_cap_h, "CapDark": s_cap_d,
        },
        extra_outputs=[
            ("OutRough", ue.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutMetal", ue.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutAO",    ue.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
        x=-420, y=40,
    )
    wire_out((cust, "return"), ue.MaterialProperty.MP_BASE_COLOR)
    wire_out((cust, "OutRough"), ue.MaterialProperty.MP_ROUGHNESS)
    wire_out((cust, "OutMetal"), ue.MaterialProperty.MP_METALLIC)
    wire_out((cust, "OutAO"),    ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    wire_out((t_n, "RGB"),       ue.MaterialProperty.MP_NORMAL)
    return save_master(mat, allow_nanite=True, allow_ism=True)


# ==============================================================================
# 5. REFINED GODSPACE ASTROLABE STARFIELD + SAPPHIRE + EYE-ADAPTATION-SAFE EMISSIVES + NATIVE AO DECAL!
# ==============================================================================
def connect_eye_adapt_inverse_emissive(mat, src_expr, x: int = -120, y: int = 120):
    try:
        eye_inv = MEL.create_material_expression(mat, ue.MaterialExpressionEyeAdaptationInverse, x, y)
        in_names = MEL.get_material_expression_input_names(eye_inv)
        if in_names:
            wire(src_expr, eye_inv, str(in_names[0]))
            wire_out(eye_inv, ue.MaterialProperty.MP_EMISSIVE_COLOR)
            return
    except Exception:
        pass
    wire_out(src_expr, ue.MaterialProperty.MP_EMISSIVE_COLOR)


def build_astrolabe_starfield_mat(tex_bc, tex_neb, tex_stars):
    mat = open_master("MI_PM_Astrolabe_Starfield_Refined", tangent_space=True)
    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1200, -100)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -1200, 40)
    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -1200, 160)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -1200, 280)

    t_bc = MEL.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, -240)
    t_bc.set_editor_property("texture", tex_bc)
    t_bc.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, t_bc, "UVs")

    t_st = MEL.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, 20)
    t_st.set_editor_property("texture", tex_stars)
    t_st.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, t_st, "UVs")

    t_nb = to(mat, tex_neb, -900, 280)

    hlsl = r"""
float2 uvNeb = UV * 2.4 + float2(Time * 0.008, -Time * 0.005);
float neb = Texture2DSample(NebTex, NebTexSampler, uvNeb).r;
float nebGain = lerp(0.55, 1.70, neb);
float ndotv = saturate(abs(dot(normalize(Nws), normalize(Vws))));
float rim = pow(1.0 - ndotv, 4.0);
float3 mw = BC * nebGain * 2.4;
float3 st = Stars * (4.6 + 1.2 * sin(Time * 1.8 + UV.x * 24.0));
float3 halo = float3(0.05, 0.28, 1.0) * (rim * 1.85);
return mw + st + halo;
"""
    cust = custom_multi(
        mat, "AstrolabeCosmosHLSL", hlsl,
        inputs={"UV": uv, "Time": tm, "Nws": nrm, "Vws": cam, "BC": (t_bc, "RGB"), "Stars": (t_st, "RGB"), "NebTex": t_nb},
        extra_outputs=[], x=-460, y=40,
    )
    c_base = MEL.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -460, -240)
    c_base.set_editor_property("constant", ue.LinearColor(0.004, 0.007, 0.018, 1.0))
    c_rgh = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -460, -140)
    c_rgh.set_editor_property("r", 0.05)
    c_spc = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -460, -80)
    c_spc.set_editor_property("r", 0.85)
    wire_out(c_base, ue.MaterialProperty.MP_BASE_COLOR)
    wire_out(c_rgh,  ue.MaterialProperty.MP_ROUGHNESS)
    wire_out(c_spc,  ue.MaterialProperty.MP_SPECULAR)
    connect_eye_adapt_inverse_emissive(mat, cust, -120, 60)
    return save_master(mat, allow_nanite=True, allow_ism=True)


def build_emissive_master():
    mat = open_master("M_PM_EmissiveGlowMaster", tangent_space=True)
    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -960, -100)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -960, 20)
    tm  = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -960, 140)
    c_base = vp(mat, "BaseColor", (0.12, 0.08, 0.04, 1.0), -960, -260)
    c_em   = vp(mat, "EmissiveColor", (1.0, 0.72, 0.34, 1.0), -960, 260)
    s_str  = sp(mat, "EmissiveStrength", 3.2, -960, 400)
    s_fres = sp(mat, "FresnelBoost", 0.35, -960, 480)
    s_puls = sp(mat, "PulseAmount", 0.08, -960, 560)
    s_rgh  = sp(mat, "Roughness", 0.14, -960, 640)

    hlsl = r"""
float ndotv = saturate(abs(dot(normalize(Nws), normalize(Vws))));
float fres = pow(1.0 - ndotv, 2.6);
float pulse = 1.0 + sin(Time * 2.4) * Pulse;
return EmCol.rgb * (Str * (1.0 + fres * FresBoost) * pulse);
"""
    cust = custom_multi(
        mat, "EmissiveGlowHLSL", hlsl,
        inputs={"Nws": nrm, "Vws": cam, "Time": tm, "EmCol": c_em, "Str": s_str, "FresBoost": s_fres, "Pulse": s_puls},
        extra_outputs=[], x=-460, y=140,
    )
    wire_out((c_base, "RGB"), ue.MaterialProperty.MP_BASE_COLOR)
    wire_out(s_rgh,           ue.MaterialProperty.MP_ROUGHNESS)
    connect_eye_adapt_inverse_emissive(mat, cust, -140, 140)
    return save_master(mat, allow_nanite=True, allow_ism=True)


def build_column_contact_ao_decal():
    """PURE NATIVE-NODE Deferred Decal (ZERO Custom HLSL — strictly obeys UE5 decal compilation rule!)."""
    mat = open_master(
        "M_PM_ColumnContactAO_Decal",
        tangent_space=True,
        blend=ue.BlendMode.BLEND_TRANSLUCENT,
        shading=ue.MaterialShadingModel.MSM_DEFAULT_LIT,
        two_sided=False,
        domain=ue.MaterialDomain.MD_DEFERRED_DECAL,
    )
    try:
        mat.set_editor_property("decal_blend_mode", ue.DecalBlendMode.DBM_TRANSLUCENT)
    except Exception:
        pass
    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -980, 0)
    c_half = MEL.create_material_expression(mat, ue.MaterialExpressionConstant2Vector, -980, 100)
    c_half.set_editor_property("r", 0.5)
    c_half.set_editor_property("g", 0.5)
    sub = MEL.create_material_expression(mat, ue.MaterialExpressionSubtract, -760, 20)
    wire(uv, sub, "A")
    wire(c_half, sub, "B")
    dot = MEL.create_material_expression(mat, ue.MaterialExpressionDotProduct, -620, 20)
    wire(sub, dot, "A")
    wire(sub, dot, "B")
    dist = MEL.create_material_expression(mat, ue.MaterialExpressionSquareRoot, -500, 20)
    wire(dot, dist, "")
    c_2 = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -580, 120)
    c_2.set_editor_property("r", 2.0)
    mul2 = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -420, 40)
    wire(dist, mul2, "A")
    wire(c_2, mul2, "B")
    sat = MEL.create_material_expression(mat, ue.MaterialExpressionSaturate, -280, 40)
    wire(mul2, sat, "")
    inv = MEL.create_material_expression(mat, ue.MaterialExpressionOneMinus, -160, 40)
    wire(sat, inv, "")
    pw = MEL.create_material_expression(mat, ue.MaterialExpressionPower, -40, 40)
    c_exp = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -160, 140)
    c_exp.set_editor_property("r", 2.4)
    wire(inv, pw, "Base")
    wire(c_exp, pw, "Exp")
    c_str = sp(mat, "AOStrength", 0.52, -40, 160)
    op = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, 100, 60)
    wire(pw, op, "A")
    wire(c_str, op, "B")

    c_dark = MEL.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -160, -160)
    c_dark.set_editor_property("constant", ue.LinearColor(0.015, 0.014, 0.013, 1.0))
    c_rgh = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, -160, -40)
    c_rgh.set_editor_property("r", 0.88)

    wire_out(c_dark, ue.MaterialProperty.MP_BASE_COLOR)
    wire_out(c_rgh,  ue.MaterialProperty.MP_ROUGHNESS)
    wire_out(op,     ue.MaterialProperty.MP_OPACITY)
    return save_master(mat, allow_nanite=False, allow_ism=False)


# ==============================================================================
# 6. STATIC MESH IMPORTER (NANITE + CLEAN COLLISION PROFILES + EXACT MATERIAL SLOT BINDING)
# ==============================================================================
def set_simple_boxes(sm, boxes: list[tuple[tuple[float, float, float], tuple[float, float, float]]]):
    body = sm.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    elems = []
    for (cx, cy, cz), (sx, sy, sz) in boxes:
        b = ue.KBoxElem()
        b.set_editor_property("center", ue.Vector(cx, cy, cz))
        b.set_editor_property("rotation", ue.Rotator(0.0, 0.0, 0.0))
        b.set_editor_property("x", max(4.0, float(sx)))
        b.set_editor_property("y", max(4.0, float(sy)))
        b.set_editor_property("z", max(4.0, float(sz)))
        elems.append(b)
    agg.set_editor_property("box_elems", elems)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)


def import_static_mesh(
    asset_name: str,
    fbx_path: Path,
    mat_lookup: dict[str, object],
    enable_nanite: bool,
    collision_mode: str,
    fallback_mats: list | None = None,
) -> dict:
    """collision_mode: 'ucx' | 'complex' | 'simple_bounds' | 'portal_arch' | 'none'"""
    if not fbx_path.exists():
        raise FileNotFoundError(f"Missing FBX: {fbx_path}")
    EAL.make_directory(DST_MESH)
    opts = ue.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_as_skeletal", False)
    opts.static_mesh_import_data.set_editor_property("combine_meshes", True)
    opts.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    opts.static_mesh_import_data.set_editor_property("one_convex_hull_per_ucx", True)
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

    pkg = f"{DST_MESH}/{asset_name}"
    sm = ue.load_asset(pkg)
    if not isinstance(sm, ue.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh: {pkg}")

    sm.modify()
    # Nanite enablement
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", bool(enable_nanite))
        sm.set_editor_property("nanite_settings", ns)
    except Exception as exc:
        ue.log_warning(f"Nanite setting warning on {asset_name}: {exc}")

    # Material slot binding by exact slot name (with clean fallback list for Chapel cutouts)
    slots = sm.get_editor_property("static_materials")
    bound = []
    for idx, slot in enumerate(slots):
        imp_nm = ""
        try:
            imp_nm = str(slot.get_editor_property("imported_material_slot_name"))
        except Exception:
            pass
        sl_nm = str(slot.get_editor_property("material_slot_name"))
        chosen = None
        for cand in (imp_nm, sl_nm, imp_nm.split(".")[0], sl_nm.split(".")[0]):
            if cand and cand in mat_lookup:
                chosen = mat_lookup[cand]
                break
        if chosen is None:
            for k, v in mat_lookup.items():
                if k and (k in imp_nm or k in sl_nm):
                    chosen = v
                    break
        if chosen is None and fallback_mats and idx < len(fallback_mats):
            chosen = fallback_mats[idx]
        if chosen is None:
            raise RuntimeError(f"Unmapped material slot #{idx} imp={imp_nm!r} slot={sl_nm!r} on {asset_name}")
        sm.set_material(idx, chosen)
        bound.append({"idx": idx, "slot": sl_nm, "mat": chosen.get_path_name()})

    # Collision configuration
    bb = sm.get_bounding_box()
    ctr = ((bb.min.x + bb.max.x) * 0.5, (bb.min.y + bb.max.y) * 0.5, (bb.min.z + bb.max.z) * 0.5)
    sz  = (bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z)

    body = sm.get_editor_property("body_setup")
    if collision_mode == "ucx":
        body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    elif collision_mode == "complex":
        body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    elif collision_mode == "simple_bounds":
        # Tight single fitted box (shrink slightly on XY for columns/railings so players don't snag on air)
        shrink = 0.84 if "Pier" in asset_name else 0.94
        set_simple_boxes(sm, [(ctr, (sz[0] * shrink, sz[1] * shrink, sz[2]))])
    elif collision_mode == "portal_arch":
        # Hollow walk-through Gothic archway: Left Jamb + Right Jamb + Top Lintel leaving center 276x410cm open!
        # Arch width ~580cm along X, depth ~115cm along Y, height ~528cm along Z
        jamb_w = 130.0
        half_x = sz[0] * 0.5
        set_simple_boxes(sm, [
            ((ctr[0] - half_x + jamb_w * 0.5, ctr[1], ctr[2]), (jamb_w, sz[1] * 0.92, sz[2])),
            ((ctr[0] + half_x - jamb_w * 0.5, ctr[1], ctr[2]), (jamb_w, sz[1] * 0.92, sz[2])),
            ((ctr[0], ctr[1], bb.max.z - 58.0),                (sz[0],  sz[1] * 0.92, 116.0)),
        ])
    elif collision_mode == "none":
        SMES.remove_collisions(sm)
        body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)

    if not EAL.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving StaticMesh {pkg}")

    tris = -1
    try:
        tris = int(SMES.get_number_triangles(sm, 0))
    except Exception:
        pass
    info = {
        "asset": sm.get_path_name(),
        "nanite": bool(enable_nanite),
        "collision_mode": collision_mode,
        "simple_shapes": int(SMES.get_simple_collision_count(sm)),
        "lod0_tris": tris,
        "bounds_min": [round(float(bb.min.x), 1), round(float(bb.min.y), 1), round(float(bb.min.z), 1)],
        "bounds_max": [round(float(bb.max.x), 1), round(float(bb.max.y), 1), round(float(bb.max.z), 1)],
        "materials": bound,
    }
    print(f"[MESH] {asset_name} | tris={tris} nanite={enable_nanite} col={collision_mode}({info['simple_shapes']}) min={info['bounds_min']} max={info['bounds_max']}", flush=True)
    return info


def main():
    EAL.make_directory(DST_TEX)
    EAL.make_directory(DST_MAT)
    EAL.make_directory(DST_MESH)

    # --------------------------------------------------------------------------
    # A. IMPORT ALL 67 TEXTURES (40 v3.2 + 21 Meshy 4K + 6 GodSpace Astrolabe)
    # --------------------------------------------------------------------------
    v32_tex: dict[str, dict[str, object]] = {}
    for surf in ("Floor", "Vault", "Wall", "Stair"):
        sdir = SRC_ROOT / f"Surface_{surf}" / "03_BakedPBR" / "UE5_Ready"
        pack = {}
        for var in ("Base", "Chipped", "Crevice"):
            pack[f"{var}_BC"]  = import_tex(sdir / f"T_PM_{surf}_{var}_BC.png",  f"T_PM_{surf}_{var}_BC",  ue.TextureCompressionSettings.TC_DEFAULT,   True,  1024, ue.TextureGroup.TEXTUREGROUP_WORLD)
            pack[f"{var}_N"]   = import_tex(sdir / f"T_PM_{surf}_{var}_N.png",   f"T_PM_{surf}_{var}_N",   ue.TextureCompressionSettings.TC_NORMALMAP, False, 1024, ue.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
            pack[f"{var}_ORM"] = import_tex(sdir / f"T_PM_{surf}_{var}_ORM.png", f"T_PM_{surf}_{var}_ORM", ue.TextureCompressionSettings.TC_MASKS,     False, 1024, ue.TextureGroup.TEXTUREGROUP_WORLD)
        pack["Height4"] = import_tex(sdir / f"T_PM_{surf}_Height4_RGBA.png", f"T_PM_{surf}_Height4_RGBA", ue.TextureCompressionSettings.TC_DEFAULT, False, 2048, ue.TextureGroup.TEXTUREGROUP_WORLD, keep_alpha=True)
        v32_tex[surf] = pack

    meshy_tex: dict[str, dict[str, object]] = {}
    for kit in ("MainPier", "AisleCol", "Balustrade", "HeroChandelier", "PortalStoneArch", "GothicWallLantern", "NorthRiftSealGate"):
        kit_max = 1024 if kit == "GothicWallLantern" else 2048
        meshy_tex[kit] = {
            "BC":  import_tex(MESHY_TEX / f"T_PM_{kit}_BaseColor.png", f"T_PM_{kit}_BaseColor", ue.TextureCompressionSettings.TC_DEFAULT,   True,  kit_max, ue.TextureGroup.TEXTUREGROUP_WORLD),
            "N":   import_tex(MESHY_TEX / f"T_PM_{kit}_Normal.png",    f"T_PM_{kit}_Normal",    ue.TextureCompressionSettings.TC_NORMALMAP, False, kit_max, ue.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP),
            "ORM": import_tex(MESHY_TEX / f"T_PM_{kit}_ORM.png",       f"T_PM_{kit}_ORM",       ue.TextureCompressionSettings.TC_MASKS,     False, kit_max, ue.TextureGroup.TEXTUREGROUP_WORLD),
        }

    t_astro_bc    = import_tex(GODSPACE_TEX / "T_CoreStarfield_BaseColor.png", "T_PM_Astrolabe_Starfield_BC",  ue.TextureCompressionSettings.TC_DEFAULT,   True,  2048, ue.TextureGroup.TEXTUREGROUP_WORLD)
    t_astro_neb   = import_tex(GODSPACE_TEX / "T_CoreNebula_Detail.png",       "T_PM_Astrolabe_Nebula_Detail", ue.TextureCompressionSettings.TC_MASKS,     False, 1024, ue.TextureGroup.TEXTUREGROUP_WORLD)
    t_astro_stars = import_tex(GODSPACE_TEX / "T_CoreStars_Emissive.png",      "T_PM_Astrolabe_Stars_Emissive",ue.TextureCompressionSettings.TC_DEFAULT,   True,  2048, ue.TextureGroup.TEXTUREGROUP_WORLD)
    t_gold_bc     = import_tex(GODSPACE_TEX / "T_CoreGold_BaseColor.png",      "T_PM_Astrolabe_Gold_BC",       ue.TextureCompressionSettings.TC_DEFAULT,   True,  1024, ue.TextureGroup.TEXTUREGROUP_WORLD)
    t_gold_n      = import_tex(GODSPACE_TEX / "T_CoreGold_Normal.png",         "T_PM_Astrolabe_Gold_N",        ue.TextureCompressionSettings.TC_NORMALMAP, False, 1024, ue.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    t_gold_orm    = import_tex(GODSPACE_TEX / "T_CoreGold_ORM.png",            "T_PM_Astrolabe_Gold_ORM",      ue.TextureCompressionSettings.TC_MASKS,     False, 1024, ue.TextureGroup.TEXTUREGROUP_WORLD)

    # Verified v3.1 shared detail & puddle textures
    t_det_bc   = must_load(SHARED_V31["det_bc"])
    t_det_n    = must_load(SHARED_V31["det_n"])
    t_puddle_m = must_load(SHARED_V31["puddle_m"])
    t_wear_n   = must_load(SHARED_V31["wear_n"])
    t_wear_r   = must_load(SHARED_V31["wear_r"])
    t_brush_n  = must_load(SHARED_V31["brush_n"])

    # --------------------------------------------------------------------------
    # B. BUILD SM6 MASTER MATERIALS & ALL MATERIAL INSTANCES
    # --------------------------------------------------------------------------
    # 1) M_PM_V32_FloorMaster (World-Space Lock-Phase POM) -> MI_PM_V32_Floor_Marble
    m_v32_floor = open_master("M_PM_V32_FloorMaster", tangent_space=False)
    fp = v32_tex["Floor"]
    c_fl = custom_multi(
        m_v32_floor, "V32LockPhaseFloorHLSL", V32_FLOOR_HLSL,
        inputs={
            "P": MEL.create_material_expression(m_v32_floor, ue.MaterialExpressionWorldPosition, -1100, -400),
            "Cam": MEL.create_material_expression(m_v32_floor, ue.MaterialExpressionCameraPositionWS, -1100, -320),
            "N_ws": MEL.create_material_expression(m_v32_floor, ue.MaterialExpressionVertexNormalWS, -1100, -240),
            "Height4": top(m_v32_floor, "Height4Tex", fp["Height4"], -1100, -140),
            "V0_BC": top(m_v32_floor, "V0_BC", fp["Base_BC"]), "V0_N": top(m_v32_floor, "V0_N", fp["Base_N"]), "V0_ORM": top(m_v32_floor, "V0_ORM", fp["Base_ORM"]),
            "V1_BC": top(m_v32_floor, "V1_BC", fp["Chipped_BC"]), "V1_N": top(m_v32_floor, "V1_N", fp["Chipped_N"]), "V1_ORM": top(m_v32_floor, "V1_ORM", fp["Chipped_ORM"]),
            "V2_BC": top(m_v32_floor, "V2_BC", fp["Crevice_BC"]), "V2_N": top(m_v32_floor, "V2_N", fp["Crevice_N"]), "V2_ORM": top(m_v32_floor, "V2_ORM", fp["Crevice_ORM"]),
            "Det_BC": to(m_v32_floor, t_det_bc), "Det_N": to(m_v32_floor, t_det_n), "Pud_M": to(m_v32_floor, t_puddle_m),
            "OriginX": sp(m_v32_floor, "OriginX", 0.0), "OriginY": sp(m_v32_floor, "OriginY", 0.0),
            "TilePitchX": sp(m_v32_floor, "TilePitchX", 100.0), "TilePitchY": sp(m_v32_floor, "TilePitchY", 100.0),
            "POM_DepthCm": sp(m_v32_floor, "POM_DepthCm", 2.6), "NormalStrength": sp(m_v32_floor, "NormalStrength", 1.25),
            "AlbedoTint": vp(m_v32_floor, "AlbedoTint", (0.58, 0.59, 0.61, 1.0)),
            "DamageCoverage": sp(m_v32_floor, "DamageCoverage", 0.24), "GravelCoverage": sp(m_v32_floor, "GravelCoverage", 0.16),
            "PuddleIntensity": sp(m_v32_floor, "PuddleIntensity", 0.36),
            "RoughMin": sp(m_v32_floor, "RoughMin", 0.15), "RoughMax": sp(m_v32_floor, "RoughMax", 0.56),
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
    save_master(m_v32_floor, allow_nanite=True, allow_ism=True)

    mi_floor = make_mi("MI_PM_V32_Floor_Marble", m_v32_floor, scalars={
        "TilePitchX": 100.0, "TilePitchY": 100.0, "POM_DepthCm": 2.6, "NormalStrength": 1.25,
        "DamageCoverage": 0.24, "GravelCoverage": 0.16, "PuddleIntensity": 0.36, "RoughMin": 0.15, "RoughMax": 0.54,
    }, vectors={"AlbedoTint": (0.58, 0.59, 0.62, 1.0)})

    # 2) M_PM_V32_UVReliefMaster (Tangent-Space UV0 4-Variant Relief) -> Wall, Vault, Stair, TrimStone, PlinthMarble
    m_v32_uv = open_master("M_PM_V32_UVReliefMaster", tangent_space=True)
    wp_pack = v32_tex["Wall"]
    c_uv = custom_multi(
        m_v32_uv, "V32UVReliefHLSL", V32_UV_RELIEF_HLSL,
        inputs={
            "UV0": MEL.create_material_expression(m_v32_uv, ue.MaterialExpressionTextureCoordinate, -1100, -400),
            "P": MEL.create_material_expression(m_v32_uv, ue.MaterialExpressionWorldPosition, -1100, -320),
            "Height4": top(m_v32_uv, "Height4Tex", wp_pack["Height4"]),
            "V0_BC": top(m_v32_uv, "V0_BC", wp_pack["Base_BC"]), "V0_N": top(m_v32_uv, "V0_N", wp_pack["Base_N"]), "V0_ORM": top(m_v32_uv, "V0_ORM", wp_pack["Base_ORM"]),
            "V1_BC": top(m_v32_uv, "V1_BC", wp_pack["Chipped_BC"]), "V1_N": top(m_v32_uv, "V1_N", wp_pack["Chipped_N"]), "V1_ORM": top(m_v32_uv, "V1_ORM", wp_pack["Chipped_ORM"]),
            "V2_BC": top(m_v32_uv, "V2_BC", wp_pack["Crevice_BC"]), "V2_N": top(m_v32_uv, "V2_N", wp_pack["Crevice_N"]), "V2_ORM": top(m_v32_uv, "V2_ORM", wp_pack["Crevice_ORM"]),
            "Det_BC": to(m_v32_uv, t_det_bc), "Det_N": to(m_v32_uv, t_det_n),
            "UVScale": sp(m_v32_uv, "UVScale", 1.0),
            "DamageCoverage": sp(m_v32_uv, "DamageCoverage", 0.28), "GravelCoverage": sp(m_v32_uv, "GravelCoverage", 0.22),
            "AlbedoTint": vp(m_v32_uv, "AlbedoTint", (0.72, 0.70, 0.66, 1.0)),
            "NormalStrength": sp(m_v32_uv, "NormalStrength", 1.45), "DetailNormalStrength": sp(m_v32_uv, "DetailNormalStrength", 0.35),
            "RoughMin": sp(m_v32_uv, "RoughMin", 0.42), "RoughMax": sp(m_v32_uv, "RoughMax", 0.88),
            "PlinthDampCm": sp(m_v32_uv, "PlinthDampCm", 85.0), "PlinthDampStrength": sp(m_v32_uv, "PlinthDampStrength", 0.45),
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
    save_master(m_v32_uv, allow_nanite=True, allow_ism=True)

    def surf_tex_dict(surf_name: str):
        pk = v32_tex[surf_name]
        return {
            "Height4Tex": pk["Height4"],
            "V0_BC": pk["Base_BC"], "V0_N": pk["Base_N"], "V0_ORM": pk["Base_ORM"],
            "V1_BC": pk["Chipped_BC"], "V1_N": pk["Chipped_N"], "V1_ORM": pk["Chipped_ORM"],
            "V2_BC": pk["Crevice_BC"], "V2_N": pk["Crevice_N"], "V2_ORM": pk["Crevice_ORM"],
        }

    mi_wall   = make_mi("MI_PM_V32_Wall_Carved",  m_v32_uv, {"UVScale": 1.0, "NormalStrength": 1.48, "RoughMin": 0.46, "RoughMax": 0.90, "PlinthDampCm": 90.0, "PlinthDampStrength": 0.48}, {"AlbedoTint": (0.72, 0.70, 0.66, 1.0)}, surf_tex_dict("Wall"))
    mi_vault  = make_mi("MI_PM_V32_Vault_Ashlar", m_v32_uv, {"UVScale": 1.0, "NormalStrength": 1.42, "RoughMin": 0.50, "RoughMax": 0.92, "PlinthDampCm": 0.0,  "PlinthDampStrength": 0.0},  {"AlbedoTint": (0.76, 0.74, 0.69, 1.0)}, surf_tex_dict("Vault"))
    mi_stair  = make_mi("MI_PM_V32_Stair_Marble", m_v32_uv, {"UVScale": 1.0, "NormalStrength": 1.30, "RoughMin": 0.24, "RoughMax": 0.62, "PlinthDampCm": 0.0,  "PlinthDampStrength": 0.0},  {"AlbedoTint": (0.64, 0.64, 0.66, 1.0)}, surf_tex_dict("Stair"))
    mi_trim   = make_mi("MI_PM_TrimStone",        m_v32_uv, {"UVScale": 1.35,"NormalStrength": 1.45, "RoughMin": 0.48, "RoughMax": 0.88, "PlinthDampCm": 60.0, "PlinthDampStrength": 0.35}, {"AlbedoTint": (0.52, 0.51, 0.48, 1.0)}, surf_tex_dict("Wall"))
    mi_plinth = make_mi("MI_PM_V37_PlinthMarble", m_v32_uv, {"UVScale": 1.4, "NormalStrength": 1.15, "RoughMin": 0.18, "RoughMax": 0.48, "PlinthDampCm": 0.0,  "PlinthDampStrength": 0.0},  {"AlbedoTint": (0.42, 0.43, 0.46, 1.0)}, surf_tex_dict("Floor"))

    # 3) M_PM_CathedralBronzeMaster -> AntiqueBrass, DarkBronzeGrounding, ForgedChainBronze
    m_bronze = open_master("M_PM_CathedralBronzeMaster", tangent_space=True)
    c_br = custom_multi(
        m_bronze, "WeatheredBronzeHLSL", BRONZE_HLSL,
        inputs={
            "P": MEL.create_material_expression(m_bronze, ue.MaterialExpressionWorldPosition, -1100, -240),
            "N_ws": MEL.create_material_expression(m_bronze, ue.MaterialExpressionVertexNormalWS, -1100, -160),
            "Wear_N": to(m_bronze, t_wear_n), "Wear_R": to(m_bronze, t_wear_r), "Brush_N": to(m_bronze, t_brush_n),
            "BaseTint": vp(m_bronze, "BaseTint", (0.48, 0.35, 0.16, 1.0)),
            "TarnishTint": vp(m_bronze, "TarnishTint", (0.12, 0.09, 0.06, 1.0)),
            "RoughMin": sp(m_bronze, "RoughMin", 0.24), "RoughMax": sp(m_bronze, "RoughMax", 0.56),
        },
        extra_outputs=[
            ("OutMetal",  ue.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutRough",  ue.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutNormal", ue.CustomMaterialOutputType.CMOT_FLOAT3),
        ],
    )
    wire_out((c_br, "return"),    ue.MaterialProperty.MP_BASE_COLOR)
    wire_out((c_br, "OutMetal"),  ue.MaterialProperty.MP_METALLIC)
    wire_out((c_br, "OutRough"),  ue.MaterialProperty.MP_ROUGHNESS)
    wire_out((c_br, "OutNormal"), ue.MaterialProperty.MP_NORMAL)
    save_master(m_bronze, allow_nanite=True, allow_ism=True)

    mi_brass   = make_mi("MI_PM_AntiqueBrass",        m_bronze, {"RoughMin": 0.24, "RoughMax": 0.54}, {"BaseTint": (0.52, 0.38, 0.17, 1.0), "TarnishTint": (0.13, 0.10, 0.06, 1.0)})
    mi_dkbrz   = make_mi("MI_PM_DarkBronzeGrounding", m_bronze, {"RoughMin": 0.30, "RoughMax": 0.62}, {"BaseTint": (0.19, 0.14, 0.09, 1.0), "TarnishTint": (0.06, 0.05, 0.04, 1.0)})
    mi_chain   = make_mi("MI_PM_ForgedChainBronze",   m_bronze, {"RoughMin": 0.28, "RoughMax": 0.58}, {"BaseTint": (0.28, 0.21, 0.12, 1.0), "TarnishTint": (0.07, 0.06, 0.05, 1.0)})

    # 4) M_PM_MeshyPBRMaster -> 7 Meshy Hero Kits + Astrolabe EngravedGold!
    m_meshy = build_meshy_pbr_master(meshy_tex["MainPier"]["BC"], meshy_tex["MainPier"]["N"], meshy_tex["MainPier"]["ORM"])
    mi_meshy = {}
    cap_kits = {"MainPier": 52.0, "AisleCol": 52.0, "PortalStoneArch": 52.0, "NorthRiftSealGate": 55.0}
    for kit in ("MainPier", "AisleCol", "Balustrade", "HeroChandelier", "PortalStoneArch", "GothicWallLantern", "NorthRiftSealGate"):
        t = meshy_tex[kit]
        is_metal_kit = kit in ("HeroChandelier", "GothicWallLantern")
        mi_meshy[kit] = make_mi(
            f"MI_PM_Meshy_{kit}", m_meshy,
            scalars={
                "RoughnessMin": 0.22 if is_metal_kit else 0.32,
                "RoughnessMax": 0.82 if is_metal_kit else 0.92,
                "MetallicMult": 1.0,
                "CapillaryHeightCm": cap_kits.get(kit, 0.0),
                "CapillaryDarken": 0.72,
            },
            vectors={"ColorTint": (0.92, 0.91, 0.89, 1.0)},
            textures={"BaseColorTex": t["BC"], "NormalTex": t["N"], "ORMTex": t["ORM"]},
        )
    mi_astro_gold = make_mi(
        "MI_PM_Astrolabe_EngravedGold", m_meshy,
        scalars={"RoughnessMin": 0.16, "RoughnessMax": 0.42, "MetallicMult": 1.0, "CapillaryHeightCm": 0.0},
        vectors={"ColorTint": (1.0, 0.95, 0.84, 1.0)},
        textures={"BaseColorTex": t_gold_bc, "NormalTex": t_gold_n, "ORMTex": t_gold_orm},
    )

    # 5) Astrolabe Starfield + Emissives + Native Grounding Decal
    mi_astro_star = build_astrolabe_starfield_mat(t_astro_bc, t_astro_neb, t_astro_stars)
    m_em = build_emissive_master()
    mi_astro_sapp = make_mi("MI_PM_Astrolabe_Sapphire", m_em, {"EmissiveStrength": 0.95, "FresnelBoost": 0.55, "PulseAmount": 0.05, "Roughness": 0.05}, {"BaseColor": (0.01, 0.08, 0.55, 1.0), "EmissiveColor": (0.05, 0.24, 0.96, 1.0)})
    mi_candle     = make_mi("MI_PM_CandleFlameGlow",    m_em, {"EmissiveStrength": 4.2,  "FresnelBoost": 0.25, "PulseAmount": 0.14, "Roughness": 0.10}, {"BaseColor": (1.0, 0.76, 0.28, 1.0),  "EmissiveColor": (1.0, 0.68, 0.22, 1.0)})
    mi_lant_glass = make_mi("MI_PM_LanternGlassGlow",   m_em, {"EmissiveStrength": 3.4,  "FresnelBoost": 0.30, "PulseAmount": 0.08, "Roughness": 0.12}, {"BaseColor": (1.0, 0.74, 0.32, 1.0),  "EmissiveColor": (1.0, 0.68, 0.26, 1.0)})
    mi_oculus     = make_mi("MI_PM_StarOculusGlow",     m_em, {"EmissiveStrength": 2.4,  "FresnelBoost": 0.20, "PulseAmount": 0.04, "Roughness": 0.15}, {"BaseColor": (0.95, 0.86, 0.68, 1.0), "EmissiveColor": (0.98, 0.85, 0.60, 1.0)})
    mi_port_warm  = make_mi("MI_PM_GuildPortalWarm",    m_em, {"EmissiveStrength": 1.8,  "FresnelBoost": 0.45, "PulseAmount": 0.07, "Roughness": 0.18}, {"BaseColor": (0.28, 0.14, 0.04, 1.0), "EmissiveColor": (0.92, 0.50, 0.16, 1.0)})
    mi_port_cool  = make_mi("MI_PM_GuildPortalCool",    m_em, {"EmissiveStrength": 1.8,  "FresnelBoost": 0.45, "PulseAmount": 0.07, "Roughness": 0.18}, {"BaseColor": (0.04, 0.20, 0.24, 1.0), "EmissiveColor": (0.16, 0.78, 0.74, 1.0)})
    mi_rift_glow  = make_mi("MI_PM_RiftPortalGlow",     m_em, {"EmissiveStrength": 2.8,  "FresnelBoost": 0.50, "PulseAmount": 0.10, "Roughness": 0.12}, {"BaseColor": (0.04, 0.16, 0.45, 1.0), "EmissiveColor": (0.14, 0.54, 1.00, 1.0)})
    m_ao_decal    = build_column_contact_ao_decal()

    # Load existing OldChapel materials so our Option A cutouts & crypt stairwell match the Chapel 100.00% seamlessly!
    orig_chapel_steps = must_load("/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelSanctuarySteps")
    orig_chapel_found = must_load("/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelFoundation")
    m_chapel_flag     = must_load("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFlagstone")
    m_chapel_wall     = must_load("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelWall")
    orig_steps_mats   = [orig_chapel_steps.get_material(i) for i in range(orig_chapel_steps.get_num_sections(0))]
    orig_found_mats   = [orig_chapel_found.get_material(i) for i in range(len(orig_chapel_found.get_editor_property("static_materials")))]

    MAT_LOOKUP = {
        "MI_PM_V32_Floor_Marble":          mi_floor,
        "MI_PM_V32_Wall_Carved":           mi_wall,
        "MI_PM_V32_Vault_Ashlar":          mi_vault,
        "MI_PM_V32_Stair_Marble":          mi_stair,
        "MI_PM_TrimStone":                 mi_trim,
        "MI_PM_V37_PlinthMarble":          mi_plinth,
        "MI_PM_AntiqueBrass":              mi_brass,
        "MI_PM_DarkBronzeGrounding":       mi_dkbrz,
        "MI_PM_ForgedChainBronze":         mi_chain,
        "MI_PM_Meshy_MainPier":            mi_meshy["MainPier"],
        "MI_PM_Meshy_AisleCol":            mi_meshy["AisleCol"],
        "MI_PM_Meshy_Balustrade":          mi_meshy["Balustrade"],
        "MI_PM_Meshy_HeroChandelier":      mi_meshy["HeroChandelier"],
        "MI_PM_Meshy_PortalStoneArch":     mi_meshy["PortalStoneArch"],
        "MI_PM_Meshy_GothicWallLantern":   mi_meshy["GothicWallLantern"],
        "MI_PM_Meshy_NorthRiftSealGate":   mi_meshy["NorthRiftSealGate"],
        "MI_PM_Astrolabe_Starfield_Refined": mi_astro_star,
        "MI_PM_Astrolabe_EngravedGold":    mi_astro_gold,
        "MI_PM_Astrolabe_Sapphire":        mi_astro_sapp,
        "MI_PM_CandleFlameGlow":           mi_candle,
        "MI_PM_LanternGlassGlow":          mi_lant_glass,
        "MI_PM_StarOculusGlow":            mi_oculus,
        "MI_PM_GuildPortalWarm":           mi_port_warm,
        "MI_PM_GuildPortalCool":           mi_port_cool,
        "MI_PM_RiftPortalGlow":            mi_rift_glow,
        "MI_PM_Crypt_Flagstone":           m_chapel_flag,
        "MI_PM_Crypt_WallStone":           m_chapel_wall,
    }

    # --------------------------------------------------------------------------
    # C. IMPORT ALL 29 STATIC MESHES WITH NANITE & CLEAN COLLISION!
    # --------------------------------------------------------------------------
    mesh_specs = [
        # 10 Architecture Shell & Vault/Dome Modules
        ("SM_PM_Floor_Main",                 FBX_ROOT / "SM_PM_Floor_Main.fbx",                 True, "complex", None),
        ("SM_PM_Stairs_All",                 FBX_ROOT / "SM_PM_Stairs_All.fbx",                 True, "complex", None),
        ("SM_PM_Walls_And_Galleries",        FBX_ROOT / "SM_PM_Walls_And_Galleries.fbx",        True, "complex", None),
        ("SM_PM_Dome_Std16x16",              FBX_ROOT / "SM_PM_Dome_Std16x16.fbx",              True, "none",    None),
        ("SM_PM_Dome_Star16x16",             FBX_ROOT / "SM_PM_Dome_Star16x16.fbx",             True, "none",    None),
        ("SM_PM_Vault_End16x8",              FBX_ROOT / "SM_PM_Vault_End16x8.fbx",              True, "none",    None),
        ("SM_PM_Vault_Side1F_8x8",           FBX_ROOT / "SM_PM_Vault_Side1F_8x8.fbx",           True, "none",    None),
        ("SM_PM_Vault_Side2FIn_8x8",         FBX_ROOT / "SM_PM_Vault_Side2FIn_8x8.fbx",         True, "none",    None),
        ("SM_PM_Vault_Side2FOut_8x8",        FBX_ROOT / "SM_PM_Vault_Side2FOut_8x8.fbx",        True, "none",    None),
        ("SM_PM_Vault_Transept2F_8x16",      FBX_ROOT / "SM_PM_Vault_Transept2F_8x16.fbx",      True, "none",    None),
        # 15 Secondary-Developed Meshy 80k Hero Components (Nanite + clean simple/hollow collision!)
        ("SM_PM_Pier_Clustered_A",           MESHY_FBX / "SM_PM_Pier_Clustered_A.fbx",          True, "simple_bounds", None),
        ("SM_PM_Pier_Clustered_B",           MESHY_FBX / "SM_PM_Pier_Clustered_B.fbx",          True, "simple_bounds", None),
        ("SM_PM_Pier_Octagonal_CD",          MESHY_FBX / "SM_PM_Pier_Octagonal_CD.fbx",         True, "simple_bounds", None),
        ("SM_PM_Balustrade_PanelOnly_128m",  MESHY_FBX / "SM_PM_Balustrade_PanelOnly_128m.fbx", True, "simple_bounds", None),
        ("SM_PM_Balustrade_Tile_167m",       MESHY_FBX / "SM_PM_Balustrade_Tile_167m.fbx",      True, "simple_bounds", None),
        ("SM_PM_Balustrade_EndPost",         MESHY_FBX / "SM_PM_Balustrade_EndPost.fbx",        True, "simple_bounds", None),
        ("SM_PM_Balustrade_StairSlope_6m",   MESHY_FBX / "SM_PM_Balustrade_StairSlope_6m.fbx",  True, "simple_bounds", None),
        ("SM_PM_Balustrade_StairU_525m",     MESHY_FBX / "SM_PM_Balustrade_StairU_525m.fbx",    True, "simple_bounds", None),
        ("SM_PM_Balustrade_StairSouth_588m", MESHY_FBX / "SM_PM_Balustrade_StairSouth_588m.fbx",True, "simple_bounds", None),
        ("SM_PM_Balustrade_PitArc_58deg",    MESHY_FBX / "SM_PM_Balustrade_PitArc_58deg.fbx",   True, "simple_bounds", None),
        ("SM_PM_HeroChandelier_4Chain",      MESHY_FBX / "SM_PM_HeroChandelier_4Chain.fbx",     True, "none",          None),
        ("SM_PM_Chandelier_DropChain_1m",    MESHY_FBX / "SM_PM_Chandelier_DropChain_1m.fbx",   True, "none",          None),
        ("SM_PM_PortalStoneArch",            MESHY_FBX / "SM_PM_PortalStoneArch.fbx",           True, "portal_arch",   None),
        ("SM_PM_GothicWallLantern",          MESHY_FBX / "SM_PM_GothicWallLantern.fbx",         True, "none",          None),
        ("SM_PM_NorthRiftSealGate",          MESHY_FBX / "SM_PM_NorthRiftSealGate.fbx",         True, "simple_bounds", None),
        # 1 Joined Central Astrolabe
        ("SM_PM_CentralAstrolabe_Refined",   FBX_ROOT / "SM_PM_CentralAstrolabe_Refined.fbx",   True, "simple_bounds", None),
        # 3 Chapel Option A Cutout & Underground Crypt Stairwell Meshes
        ("SM_PM_ChapelSanctuarySteps_OptA",  FBX_ROOT / "SM_PM_ChapelSanctuarySteps_OptA.fbx",  True, "complex",       orig_steps_mats),
        ("SM_PM_ChapelFoundation_OptA",      FBX_ROOT / "SM_PM_ChapelFoundation_OptA.fbx",      True, "complex",       orig_found_mats),
        ("SM_PM_ChapelCryptEntry_OptA",      FBX_ROOT / "SM_PM_ChapelCryptEntry_OptA.fbx",      True, "complex",       None),
    ]

    mesh_reports = []
    for nm, path, nanite, col_mode, fb_mats in mesh_specs:
        mesh_reports.append(import_static_mesh(nm, path, MAT_LOOKUP, nanite, col_mode, fb_mats))

    # Flush shader compilation so every SM6 shader compiles cleanly during this ticket!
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
        "imported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dst_root": DST_ROOT,
        "textures_imported": 67,
        "materials_published": len(MAT_LOOKUP) + 1,
        "decal_material": m_ao_decal.get_path_name(),
        "meshes_imported": len(mesh_reports),
        "meshes": mesh_reports,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"PLANAR_MARKET_UE5_IMPORT_ALL_OK meshes={len(mesh_reports)} receipt={RECEIPT_PATH}")


if __name__ == "__main__":
    main()
