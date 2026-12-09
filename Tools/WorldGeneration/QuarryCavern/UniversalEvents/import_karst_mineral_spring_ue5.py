"""UE 5.8 Headless (-NullRHI) Material Authoring & Asset Importer (V4 Detail Upgrade)
for Random Event #1: 「喀斯特滴水石泉 (karstMineralSpring)」

Authors under /Game/Dungeons/UniversalEvents/MineEvents/ (+0 MB new VRAM, 100% Always-Cook textures):
  - Materials/M_CAV_KarstMineralSpringRock  (4K triplanar karst + travertine + moss + deep wet bowl + 16-ray BVH AO, Nanite ON)
  - Materials/M_CAV_KarstSpringWood         (4K T_HL_HandHewnTimber weathered oak staves/post + damp patina + BVH AO, Nanite ON)
  - Materials/M_CAV_KarstSpringIron         (dark hammered medieval wrought iron + subtle crevice rust, zero pink copper, Nanite ON)
  - Materials/M_CAV_KarstSpringRope         (natural 3-strand braided dusty hemp lashing + BVH AO, Nanite ON)
  - Materials/M_CAV_KarstSpringWater        (MSM_SINGLE_LAYER_WATER deep jewel-emerald + concentric drip ripples at UV=(0.5,0.5))
  - Meshes/SM_DungeonEvent_KarstMineralSpring       (Nanite ON, VertexColor=REPLACE, 4-hull convex collision, 4 slots)
  - Meshes/SM_DungeonEvent_KarstMineralSpring_Water (Nanite OFF, NoCollision, SLW surface)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/KarstMineralSpring")
PROD_OUT = Path(r"F:/FPSGAMEData/ArtProduction/QuarryCavern/KarstMineralSpring_20261208")

DST_MAT  = "/Game/Dungeons/UniversalEvents/MineEvents/Materials"
DST_MESH = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes"

TEX = {
    "cliff_c":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffColor",
    "cliff_n":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffNormal",
    "cliff_arh": "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffARH",
    "raw_n":     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_rock_raw_N",
    "moss_c":    "/Game/ForestPathStudy/Materials/T_NordicMoss_BaseColor",
    "moss_n":    "/Game/ForestPathStudy/Materials/T_NordicMoss_Normal",
    "moss_orm":  "/Game/ForestPathStudy/Materials/T_NordicMoss_ORM",
    "wood_c":    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/Textures/T_HL_HandHewnTimber_BC",
    "wood_n":    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/Textures/T_HL_HandHewnTimber_N",
    "wood_orm":  "/Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/Textures/T_HL_HandHewnTimber_ORM",
}

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed       = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = lib.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def make_or_replace_material(pkg_dir: str, name: str, nanite: bool = True, force_recreate: bool = False):
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if force_recreate and lib.does_asset_exist(full):
        lib.delete_asset(full)
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    mat.set_editor_property("used_with_nanite", nanite)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    return mat


KARST_SPRING_ROCK_HLSL = r'''
struct FKarstRock
{
    float Hash31(float3 p)
    {
        p = frac(p * 0.1031);
        p += dot(p, p.yzx + 33.33);
        return frac((p.x + p.y) * p.z);
    }

    float Noise3(float3 p)
    {
        float3 i = floor(p);
        float3 f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        float n000 = Hash31(i + float3(0,0,0));
        float n100 = Hash31(i + float3(1,0,0));
        float n010 = Hash31(i + float3(0,1,0));
        float n110 = Hash31(i + float3(1,1,0));
        float n001 = Hash31(i + float3(0,0,1));
        float n101 = Hash31(i + float3(1,0,1));
        float n011 = Hash31(i + float3(0,1,1));
        float n111 = Hash31(i + float3(1,1,1));
        return lerp(
            lerp(lerp(n000, n100, f.x), lerp(n010, n110, f.x), f.y),
            lerp(lerp(n001, n101, f.x), lerp(n011, n111, f.x), f.y),
            f.z
        );
    }
};

FKarstRock K;
float3 N = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float3 wpM = P * 0.01;
float distCam = length(P - Cam);

float nMacro = K.Noise3(wpM * 1.15 + float3(2.7, 5.1, 1.8));
float nMid   = K.Noise3(wpM * 3.60 + float3(9.3, 4.2, 7.6));
float nFine  = K.Noise3(wpM * 9.20 + float3(17.1, 11.4, 3.9));

float3 triW = pow(abs(N), 4.5) + 1e-4;
triW /= (triW.x + triW.y + triW.z);

float2 uvX_a = float2(wpM.y, -wpM.z) / 0.90;
float2 uvY_a = float2(wpM.x, -wpM.z) / 0.90;
float2 uvZ_a = float2(wpM.x,  wpM.y) / 0.90;

float2 uvX_d = float2(wpM.y, -wpM.z) / 0.30;
float2 uvY_d = float2(wpM.x, -wpM.z) / 0.30;
float2 uvZ_d = float2(wpM.x,  wpM.y) / 0.30;

float2 uvM = wpM.xy / 0.68;

float3 cliffCol = float3(0.18, 0.19, 0.19);
float3 cliffARH = float3(0.84, 0.82, 0.50);
float3 mossCol  = float3(0.07, 0.11, 0.05);
float3 mossORM  = float3(0.84, 0.86, 0.0);
float3 pertWS   = float3(0.0, 0.0, 0.0);
float nearFade  = 1.0 - smoothstep(280.0, 1100.0, distCam);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float3 cXa = Texture2DSampleGrad(CliffCol, CliffColSampler, uvX_a, ddx(uvX_a), ddy(uvX_a)).rgb;
    float3 cYa = Texture2DSampleGrad(CliffCol, CliffColSampler, uvY_a, ddx(uvY_a), ddy(uvY_a)).rgb;
    float3 cZa = Texture2DSampleGrad(CliffCol, CliffColSampler, uvZ_a, ddx(uvZ_a), ddy(uvZ_a)).rgb;
    cliffCol = cXa * triW.x + cYa * triW.y + cZa * triW.z;

    float3 aXa = Texture2DSampleGrad(CliffARH, CliffARHSampler, uvX_a, ddx(uvX_a), ddy(uvX_a)).rgb;
    float3 aYa = Texture2DSampleGrad(CliffARH, CliffARHSampler, uvY_a, ddx(uvY_a), ddy(uvY_a)).rgb;
    float3 aZa = Texture2DSampleGrad(CliffARH, CliffARHSampler, uvZ_a, ddx(uvZ_a), ddy(uvZ_a)).rgb;
    cliffARH = aXa * triW.x + aYa * triW.y + aZa * triW.z;

    float3 nXa = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, uvX_a, ddx(uvX_a), ddy(uvX_a)));
    float3 nYa = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, uvY_a, ddx(uvY_a), ddy(uvY_a)));
    float3 nZa = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, uvZ_a, ddx(uvZ_a), ddy(uvZ_a)));

    float3 fnX = float3(0,0,1), fnY = float3(0,0,1), fnZ = float3(0,0,1);
    [branch] if (nearFade > 0.02)
    {
        fnX = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvX_d, ddx(uvX_d), ddy(uvX_d)));
        fnY = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvY_d, ddx(uvY_d), ddy(uvY_d)));
        fnZ = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvZ_d, ddx(uvZ_d), ddy(uvZ_d)));
    }
    mossCol = Texture2DSampleGrad(MossCol, MossColSampler, uvM, ddx(uvM), ddy(uvM)).rgb;
    mossORM = Texture2DSampleGrad(MossORM, MossORMSampler, uvM, ddx(uvM), ddy(uvM)).rgb;
    float3 mNrm = UnpackNormalMap(Texture2DSampleGrad(MossNrm, MossNrmSampler, uvM, ddx(uvM), ddy(uvM)));

    float mossN = saturate(VC.g * smoothstep(0.30, 0.76, N.z) * (0.65 + 0.55 * nMid));
    float2 xyX = nXa.xy * 1.02 + fnX.xy * (0.46 * nearFade);
    float2 xyY = nYa.xy * 1.02 + fnY.xy * (0.46 * nearFade);
    float2 xyZ = lerp(nZa.xy * 1.02 + fnZ.xy * (0.46 * nearFade), mNrm.xy * 0.90, mossN * 0.65);

    pertWS = triW.x * float3(0.0, xyX.x, -xyX.y)
           + triW.y * float3(xyY.x, 0.0, -xyY.y)
           + triW.z * float3(xyZ.x, xyZ.y, 0.0);
}
#else
{
    float3 cXa = Texture2DSampleLevel(CliffCol, CliffColSampler, uvX_a, 0.5).rgb;
    float3 cYa = Texture2DSampleLevel(CliffCol, CliffColSampler, uvY_a, 0.5).rgb;
    float3 cZa = Texture2DSampleLevel(CliffCol, CliffColSampler, uvZ_a, 0.5).rgb;
    cliffCol = cXa * triW.x + cYa * triW.y + cZa * triW.z;

    float3 aXa = Texture2DSampleLevel(CliffARH, CliffARHSampler, uvX_a, 0.5).rgb;
    float3 aYa = Texture2DSampleLevel(CliffARH, CliffARHSampler, uvY_a, 0.5).rgb;
    float3 aZa = Texture2DSampleLevel(CliffARH, CliffARHSampler, uvZ_a, 0.5).rgb;
    cliffARH = aXa * triW.x + aYa * triW.y + aZa * triW.z;

    float3 nXa = UnpackNormalMap(Texture2DSampleLevel(CliffNrm, CliffNrmSampler, uvX_a, 0.5));
    float3 nYa = UnpackNormalMap(Texture2DSampleLevel(CliffNrm, CliffNrmSampler, uvY_a, 0.5));
    float3 nZa = UnpackNormalMap(Texture2DSampleLevel(CliffNrm, CliffNrmSampler, uvZ_a, 0.5));

    mossCol = Texture2DSampleLevel(MossCol, MossColSampler, uvM, 0.5).rgb;
    mossORM = Texture2DSampleLevel(MossORM, MossORMSampler, uvM, 0.5).rgb;

    float2 xyX = nXa.xy * 1.02;
    float2 xyY = nYa.xy * 1.02;
    float2 xyZ = nZa.xy * 1.02;
    pertWS = triW.x * float3(0.0, xyX.x, -xyX.y)
           + triW.y * float3(xyY.x, 0.0, -xyY.y)
           + triW.z * float3(xyZ.x, xyZ.y, 0.0);
}
#endif

pertWS -= N * dot(pertWS, N);
float3 outNormalWS = normalize(N + pertWS * 1.05);

// 1) Base weathered cool-grey karst limestone (crisp readability even with beacon OFF)
float3 lumaW = float3(0.299, 0.587, 0.114);
float3 desatRock = lerp(cliffCol, dot(cliffCol, lumaW).xxx, 0.85);
float3 darkKarst = desatRock * float3(0.52, 0.55, 0.59) * lerp(0.86, 1.15, 0.55 * nMacro + 0.45 * nFine);

// 2) Pale travertine mineral calcite rim & glistening stalactite tips driven by VC.r
float travW = smoothstep(0.55, 0.94, VC.r);
float3 travRim = desatRock * float3(0.92, 0.91, 0.86) * lerp(0.90, 1.12, nMid);
float3 col = lerp(darkKarst, travRim, travW * 0.85);

// 3) Deep wet mineral slate below waterline (VC.r < 0.34 -> rich emerald refraction under SingleLayerWater!)
float wetW = 1.0 - smoothstep(0.08, 0.38, VC.r);
float deepW = 1.0 - smoothstep(0.03, 0.18, VC.r);
col = lerp(col, col * float3(0.32, 0.42, 0.42), wetW * 0.82);
col = lerp(col, float3(0.018, 0.036, 0.038), deepW * 0.65);

// 4) Damp subterranean olive-forest cave moss clinging to outer terraced shelves
float mossMask = saturate(VC.g * smoothstep(0.26, 0.72, outNormalWS.z) * (0.62 + 0.52 * nMid));
float3 mossSub = lerp(mossCol, dot(mossCol, lumaW).xxx, 0.32) * float3(0.22, 0.35, 0.16) * lerp(0.82, 1.16, nFine);
col = lerp(col, mossSub, mossMask * 0.88);

// 5) 16-Ray BVH Hemisphere AO (VC.b) x cliff micro-AO
float outAO = clamp(lerp(0.72, 1.0, cliffARH.r) * lerp(0.42, 1.02, saturate(VC.b)), 0.28, 1.0);
col *= lerp(0.62, 1.04, outAO);

// Wet mineral sheen on stalactites & waterline, matte limestone & velvet moss elsewhere
float rough = lerp(0.70, 0.86, saturate(cliffARH.g * 0.72 + 0.28 * (1.0 - nFine)));
rough = lerp(rough, 0.85, mossMask * 0.72);
rough = lerp(rough, 0.26, wetW * 0.80);
rough = lerp(rough, 0.42, travW * (1.0 - mossMask) * 0.32);

OutNormalWS = outNormalWS;
OutRough    = clamp(rough, 0.24, 0.94);
OutAO       = outAO;
return saturate(col);
'''


KARST_SPRING_WOOD_HLSL = r'''
// Photoreal Damp Cave-Weathered Dark Oak (4K T_HL_HandHewnTimber + micro wood fibers + BVH AO, matched to mine barrels!)
float3 bc  = float3(0.10, 0.075, 0.050);
float3 orm = float3(0.85, 0.74, 0.0);
float3 nrm = float3(0.0, 0.0, 1.0);
float2 uvW = UV * float2(1.45, 1.25);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    bc  = Texture2DSampleGrad(WoodBC,  WoodBCSampler,  uvW, ddx(uvW), ddy(uvW)).rgb;
    orm = Texture2DSampleGrad(WoodORM, WoodORMSampler, uvW, ddx(uvW), ddy(uvW)).rgb;
    nrm = UnpackNormalMap(Texture2DSampleGrad(WoodN, WoodNSampler, uvW, ddx(uvW), ddy(uvW)));
}
#else
{
    bc  = Texture2DSampleLevel(WoodBC,  WoodBCSampler,  uvW, 0.5).rgb;
    orm = Texture2DSampleLevel(WoodORM, WoodORMSampler, uvW, 0.5).rgb;
    nrm = UnpackNormalMap(Texture2DSampleLevel(WoodN, WoodNSampler, uvW, 0.5));
}
#endif

// Crisp high-frequency longitudinal oak wood-grain & weathered fiber crevices so staves read rich up close!
float grain1 = sin(UV.x * 46.0 + sin(UV.y * 5.2) * 1.4) * 0.5 + 0.5;
float grain2 = sin(UV.x * 112.0 - sin(UV.y * 9.5) * 2.0) * 0.5 + 0.5;
float weatherCrack = pow(1.0 - grain1, 4.0) * 0.45 + (1.0 - grain2) * 0.16;

// Desaturated damp mine-oak palette (LinLuma ~0.07..0.14 matching real background cavern oak barrels, zero cartoonish yellow!)
float3 lumaW = float3(0.299, 0.587, 0.114);
float3 desatWood = lerp(bc, dot(bc, lumaW).xxx, 0.48);
float3 agedOak = desatWood * float3(0.56, 0.47, 0.37) * (1.0 - weatherCrack * 0.55);
// Individual stave patina + wet darkened bucket interior driven by VC.r
float3 col = agedOak * lerp(0.50, 1.16, saturate(VC.r));
// Damp cave moss patina creeping up the stake base (VC.g)
float mossW = saturate(VC.g * 0.80);
col = lerp(col, float3(0.055, 0.088, 0.042), mossW * 0.68);
// 16-Ray BVH Hemisphere AO (VC.b) darkens stave V-grooves & iron hoop undercuts!
float ao = clamp(lerp(0.62, 1.0, orm.r) * lerp(0.32, 1.02, saturate(VC.b)), 0.22, 1.0);
col *= lerp(0.48, 1.04, ao);

// Subtle grain normal perturbation layered over 4K hand-hewn normal map
float gSlopeX = cos(UV.x * 46.0 + sin(UV.y * 5.2) * 1.4) * 0.22 + cos(UV.x * 112.0) * 0.10;
float3 outN = normalize(float3(nrm.x * 1.25 + gSlopeX, nrm.y * 1.25, nrm.z));

float wet = 1.0 - smoothstep(0.22, 0.46, VC.r);
float rough = lerp(clamp(orm.g * 0.88 + 0.12 + weatherCrack * 0.14, 0.56, 0.88), 0.38, wet * 0.60);

OutNormalTS = outN;
OutRough    = clamp(rough, 0.36, 0.92);
OutAO       = ao;
return saturate(col);
'''


KARST_SPRING_IRON_HLSL = r'''
// Authentic Dark Medieval Hammered Wrought Iron (ZERO salmon-pink copper! Subtle crevice dark oxide + rubbed gunmetal edges)
struct FIron
{
    float Hash31(float3 p)
    {
        p = frac(p * 0.1031);
        p += dot(p, p.yzx + 33.33);
        return frac((p.x + p.y) * p.z);
    }
    float Noise3(float3 p)
    {
        float3 i = floor(p);
        float3 f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(
            lerp(lerp(Hash31(i+float3(0,0,0)), Hash31(i+float3(1,0,0)), f.x),
                 lerp(Hash31(i+float3(0,1,0)), Hash31(i+float3(1,1,0)), f.x), f.y),
            lerp(lerp(Hash31(i+float3(0,0,1)), Hash31(i+float3(1,0,1)), f.x),
                 lerp(Hash31(i+float3(0,1,1)), Hash31(i+float3(1,1,1)), f.x), f.y),
            f.z
        );
    }
};
FIron I;
float3 N = normalize(N_ws + float3(0,0,1e-4));
float3 wp = P * 0.18;
float h0 = I.Noise3(wp);
float hx = I.Noise3(wp + float3(0.22, 0, 0));
float hy = I.Noise3(wp + float3(0, 0.22, 0));
float hz = I.Noise3(wp + float3(0, 0, 0.22));
float3 grad = float3(hx - h0, hy - h0, hz - h0) * 1.65;
grad -= N * dot(grad, N);
float3 outN = normalize(N + grad);

float fineN = I.Noise3(P * 0.65 + float3(3.1, 7.4, 2.2));
float ao = clamp(lerp(0.42, 1.0, saturate(VC.b)), 0.30, 1.0);
// Rubbed brighter gunmetal on domed rivets & raised hook ridge (VC.r > 0.55)
float wear = smoothstep(0.45, 0.72, VC.r) * (0.65 + 0.35 * fineN);
// Subtle dark burnt-umber rust tucked strictly in tight occluded crevices (1 - ao)
float rustMask = saturate((1.0 - ao) * 1.45 * (0.55 + 0.65 * h0));

float3 forgedSteel = lerp(float3(0.055, 0.060, 0.068), float3(0.16, 0.17, 0.185), wear);
float3 darkOxide   = float3(0.105, 0.058, 0.034) * lerp(0.80, 1.15, fineN);
float3 col = lerp(forgedSteel, darkOxide, rustMask * 0.62) * lerp(0.68, 1.05, ao);

OutNormalWS = outN;
OutMetallic = lerp(0.86, 0.28, rustMask * 0.72);
OutRough    = clamp(lerp(0.46, 0.32, wear) + rustMask * 0.34 + (h0 - 0.5) * 0.10, 0.28, 0.84);
OutAO       = ao;
return saturate(col);
'''


KARST_SPRING_ROPE_HLSL = r'''
// Damp Cave-Weathered 3-Strand Twisted Hemp Fiber Lashing (dark desaturated raw hemp, zero white rubber!)
float strandPhase = (UV.x * 3.0 + UV.y * 4.6) * 6.2831853;
float microFiber  = sin((UV.x * 30.0 - UV.y * 22.0) * 6.2831853) * 0.5 + 0.5;
float fineFuzzy   = sin((UV.x * 58.0 + UV.y * 37.0) * 6.2831853) * 0.5 + 0.5;
float ridge = 0.5 + 0.5 * sin(strandPhase);
float slopeX = cos(strandPhase) * 0.52 + (fineFuzzy - 0.5) * 0.14;
float slopeY = cos(strandPhase) * 0.34 + (microFiber - 0.5) * 0.18;

float ao = clamp(lerp(0.32, 1.0, saturate(VC.b)), 0.22, 1.0);
float3 fiberCol = lerp(float3(0.052, 0.041, 0.028), float3(0.135, 0.108, 0.074), ridge * 0.72 + microFiber * 0.20 + fineFuzzy * 0.08);
fiberCol *= lerp(0.75, 1.06, saturate(VC.r)) * lerp(0.48, 1.02, ao);

OutNormalTS = normalize(float3(slopeX, slopeY, 1.0));
OutRough    = clamp(0.88 + (1.0 - ridge) * 0.08, 0.84, 0.97);
OutAO       = ao;
return saturate(fiberCol);
'''


KARST_SPRING_WATER_HLSL = r'''
// Pure-Normal Concentric Expanding Stalactite Drip Ripples centered EXACTLY at UV=(0.5, 0.5)
float2 d = UV - float2(0.5, 0.5);
float r = length(d) + 1e-5;
float2 rDir = d / r;

float2 slope = float2(0.0, 0.0);

// Train 1: Primary rhythmic stalactite drip expanding outward every 1.65s
float p1 = frac(Clock / 1.65);
float rad1 = p1 * 0.56;
float env1 = exp(-pow((r - rad1) / 0.072, 2.0)) * (1.0 - smoothstep(0.32, 0.56, r)) * (1.0 - p1 * 0.52) * smoothstep(0.0, 0.04, p1);
float wave1 = cos((r - rad1) * 148.0) * env1 * 0.34;
slope += rDir * wave1;

// Train 2: Secondary staggered drip slightly offset (2.35s period)
float2 d2 = UV - float2(0.44, 0.54);
float r2 = length(d2) + 1e-5;
float2 rDir2 = d2 / r2;
float p2 = frac((Clock + 0.82) / 2.35);
float rad2 = p2 * 0.50;
float env2 = exp(-pow((r2 - rad2) / 0.066, 2.0)) * (1.0 - smoothstep(0.28, 0.50, r2)) * (1.0 - p2 * 0.55) * smoothstep(0.0, 0.04, p2);
float wave2 = cos((r2 - rad2) * 165.0) * env2 * 0.24;
slope += rDir2 * wave2;

// Gentle organic subterranean micro-capillaries
float m1 = cos(dot(P.xy, float2( 0.19,  0.08)) + Clock * 1.4) * 0.025;
float m2 = cos(dot(P.xy, float2(-0.11,  0.18)) - Clock * 1.1) * 0.022;
float m3 = cos(dot(P.xy, float2(-0.16, -0.14)) + Clock * 0.9) * 0.018;
slope += float2(m1 - m3, m2 + m3);

OutMicroRough = saturate(0.055 + length(slope) * 0.14);
return normalize(float3(slope.x, slope.y, 1.0));
'''


def build_spring_rock_material():
    mat = make_or_replace_material(DST_MAT, "M_CAV_KarstMineralSpringRock", nanite=True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", False)

    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, -400)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_cam = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -960, -300)
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -960, -200)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, -100)

    SC = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    SN = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    SM = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    tex_inputs = [
        ("CliffCol", TEX["cliff_c"],   SC),
        ("CliffNrm", TEX["cliff_n"],   SN),
        ("CliffARH", TEX["cliff_arh"], SM),
        ("RawNrm",   TEX["raw_n"],     SN),
        ("MossCol",  TEX["moss_c"],    SC),
        ("MossNrm",  TEX["moss_n"],    SN),
        ("MossORM",  TEX["moss_orm"],  SM),
    ]

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -360, -60)
    cust.set_editor_property("desc", "CAV_KarstMineralSpringRock_Triplanar")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", KARST_SPRING_ROCK_HLSL)

    inputs = []
    for nm in ("P", "Cam", "N_ws", "VC") + tuple(k for k, _, _ in tex_inputs):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in (
        ("OutNormalWS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_pos, "", cust, "P")
    ed.connect_material_expressions(e_cam, "", cust, "Cam")
    ed.connect_material_expressions(e_nrm, "", cust, "N_ws")
    ed.connect_material_expressions(e_vc,  "", cust, "VC")
    for idx, (nm, tpath, stype) in enumerate(tex_inputs):
        te = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -680, -300 + idx * 105)
        te.set_editor_property("texture", must_load(tpath))
        te.set_editor_property("sampler_type", stype)
        ed.connect_material_expressions(te, "", cust, nm)

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 140)
    e_spec.set_editor_property("r", 0.36)

    ed.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormalWS", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "",          u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-OK] {mat.get_path_name()}", flush=True)
    return mat


def build_spring_wood_material():
    mat = make_or_replace_material(DST_MAT, "M_CAV_KarstSpringWood", nanite=True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", True)

    e_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -860, -240)
    e_vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -860, -140)

    SC = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    SN = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    SM = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    tex_inputs = [
        ("WoodBC",  TEX["wood_c"],   SC),
        ("WoodN",   TEX["wood_n"],   SN),
        ("WoodORM", TEX["wood_orm"], SM),
    ]

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -360, -80)
    cust.set_editor_property("desc", "CAV_KarstSpring_CooperedOak")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", KARST_SPRING_WOOD_HLSL)

    inputs = []
    for nm in ("UV", "VC") + tuple(k for k, _, _ in tex_inputs):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in (
        ("OutNormalTS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_uv, "", cust, "UV")
    ed.connect_material_expressions(e_vc, "", cust, "VC")
    for idx, (nm, tpath, stype) in enumerate(tex_inputs):
        te = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -640, -140 + idx * 110)
        te.set_editor_property("texture", must_load(tpath))
        te.set_editor_property("sampler_type", stype)
        ed.connect_material_expressions(te, "", cust, nm)

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 120)
    e_spec.set_editor_property("r", 0.32)

    ed.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormalTS", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "",          u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-OK] {mat.get_path_name()}", flush=True)
    return mat


def build_spring_iron_material():
    mat = make_or_replace_material(DST_MAT, "M_CAV_KarstSpringIron", nanite=True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", False)

    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -780, -240)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -780, -140)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -780, -40)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -360, -80)
    cust.set_editor_property("desc", "CAV_KarstSpring_ForgedIron")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", KARST_SPRING_IRON_HLSL)

    inputs = []
    for nm in ("P", "N_ws", "VC"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in (
        ("OutNormalWS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutMetallic", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_pos, "", cust, "P")
    ed.connect_material_expressions(e_nrm, "", cust, "N_ws")
    ed.connect_material_expressions(e_vc,  "", cust, "VC")

    ed.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutMetallic", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(cust, "OutNormalWS", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-OK] {mat.get_path_name()}", flush=True)
    return mat


def build_spring_rope_material():
    mat = make_or_replace_material(DST_MAT, "M_CAV_KarstSpringRope", nanite=True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", True)

    e_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -740, -180)
    e_vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -740, -80)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -360, -80)
    cust.set_editor_property("desc", "CAV_KarstSpring_HempRope")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", KARST_SPRING_ROPE_HLSL)

    inputs = []
    for nm in ("UV", "VC"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in (
        ("OutNormalTS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_uv, "", cust, "UV")
    ed.connect_material_expressions(e_vc, "", cust, "VC")

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 120)
    e_spec.set_editor_property("r", 0.22)

    ed.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormalTS", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "",          u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-OK] {mat.get_path_name()}", flush=True)
    return mat


def build_spring_water_material():
    mat = make_or_replace_material(DST_MAT, "M_CAV_KarstSpringWater", nanite=False, force_recreate=True)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -820, -200)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -820, -100)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_clk = ed.create_material_expression(mat, u.MaterialExpressionTime, -820, 0)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, -120)
    cust.set_editor_property("desc", "CAV_KarstSpring_ConcentricRipples")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", KARST_SPRING_WATER_HLSL)

    inputs = []
    for nm in ("UV", "P", "Clock"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    co = u.CustomOutput()
    co.set_editor_property("output_name", "OutMicroRough")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [co])

    ed.connect_material_expressions(e_uv,  "", cust, "UV")
    ed.connect_material_expressions(e_pos, "", cust, "P")
    ed.connect_material_expressions(e_clk, "", cust, "Clock")

    e_bc = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -220, -280)
    e_bc.set_editor_property("constant", u.LinearColor(0.010, 0.042, 0.040, 1.0))
    e_op = ed.create_material_expression(mat, u.MaterialExpressionConstant, -220, -180)
    e_op.set_editor_property("r", 0.03)
    e_sp = ed.create_material_expression(mat, u.MaterialExpressionConstant, -220, 40)
    e_sp.set_editor_property("r", 0.52)

    ed.connect_material_property(e_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(e_op, "", u.MaterialProperty.MP_OPACITY)
    ed.connect_material_property(cust, "return", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutMicroRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(e_sp, "", u.MaterialProperty.MP_SPECULAR)

    slw = ed.create_material_expression(mat, u.MaterialExpressionSingleLayerWaterMaterialOutput, -40, 220)
    e_scat = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, 180)
    e_scat.set_editor_property("constant", u.LinearColor(0.00055, 0.00290, 0.00245, 1.0))
    e_abs  = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, 280)
    e_abs.set_editor_property("constant", u.LinearColor(0.0220, 0.0038, 0.0048, 1.0))
    e_phg  = ed.create_material_expression(mat, u.MaterialExpressionConstant, -360, 380)
    e_phg.set_editor_property("r", 0.80)
    e_bhd  = ed.create_material_expression(mat, u.MaterialExpressionConstant, -360, 440)
    e_bhd.set_editor_property("r", 1.0)

    ed.connect_material_expressions(e_scat, "", slw, "ScatteringCoefficients")
    ed.connect_material_expressions(e_abs,  "", slw, "AbsorptionCoefficients")
    ed.connect_material_expressions(e_phg,  "", slw, "PhaseG")
    ed.connect_material_expressions(e_bhd,  "", slw, "ColorScaleBehindWater")

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-OK] {mat.get_path_name()}", flush=True)
    return mat


def import_mesh(fbx_path: Path, asset_name: str, slot_map: dict, nanite: bool, convex_hulls: int, replace_vc: bool):
    lib.make_directory(DST_MESH)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False

    opt = u.FbxImportUI()
    opt.import_mesh = True
    opt.import_textures = False
    opt.import_materials = False
    opt.import_as_skeletal = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sopt = opt.static_mesh_import_data
    sopt.combine_meshes = True
    sopt.auto_generate_collision = False
    sopt.generate_lightmap_u_vs = False
    sopt.remove_degenerates = True
    sopt.build_nanite = nanite
    if replace_vc:
        sopt.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    task.options = opt

    tools.import_asset_tasks([task])
    pkg = f"{DST_MESH}/{asset_name}"
    sm = must_load(pkg)

    sm_mats = sm.get_editor_property("static_materials")
    bound = []
    for idx, sm_m in enumerate(sm_mats):
        sname = str(sm_m.material_slot_name)
        target = slot_map.get(sname) or slot_map.get("*")
        if target:
            sm.set_material(idx, target)
            bound.append(f"{sname}->{target.get_name()}")

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = nanite
    if nanite:
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if nanite and hasattr(u, "PlazaInstanceTools"):
        u.PlazaInstanceTools.build_nanite_data(sm)

    sm_sub = mesh_sub or u.new_object(u.StaticMeshEditorSubsystem)
    if convex_hulls > 0 and sm_sub is not None:
        sm_sub.remove_collisions(sm)
        sm_sub.set_convex_decomposition_collisions(sm, convex_hulls, 16, 50000)
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    elif sm_sub is not None:
        sm_sub.remove_collisions(sm)

    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    sz = [round(b.max.x - b.min.x, 2), round(b.max.y - b.min.y, 2), round(b.max.z - b.min.z, 2)]
    mn = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
    mx = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
    print(f"[MESH-OK] {asset_name} | nanite={nanite} hulls={convex_hulls} size={sz} min={mn} max={mx} | slots={bound}", flush=True)
    return pkg, sz, mn, mx


def main():
    t0 = time.time()
    PROD_OUT.mkdir(parents=True, exist_ok=True)
    bl_rec = json.loads((SRC_DIR / "karst_spring_blender_receipt.json").read_text(encoding="utf-8"))

    mat_rock  = build_spring_rock_material()
    mat_wood  = build_spring_wood_material()
    mat_iron  = build_spring_iron_material()
    mat_rope  = build_spring_rope_material()
    mat_water = build_spring_water_material()

    rock_pkg, r_sz, r_mn, r_mx = import_mesh(
        Path(bl_rec["rock_mesh"]["fbx"]),
        "SM_DungeonEvent_KarstMineralSpring",
        {
            "KarstSpringRock": mat_rock,
            "CooperedOak":     mat_wood,
            "ForgedIron":      mat_iron,
            "HempRope":        mat_rope,
        },
        nanite=True, convex_hulls=4, replace_vc=True,
    )
    bl_sz = bl_rec["rock_mesh"]["size_cm"]
    max_diff = max(abs(r_sz[i] - bl_sz[i]) for i in range(3))
    if max_diff > 1.5:
        raise RuntimeError(f"UE vs Blender bounds mismatch: UE={r_sz} vs BL={bl_sz} (diff={max_diff:.2f}cm)")

    water_pkg, w_sz, w_mn, w_mx = import_mesh(
        Path(bl_rec["water_mesh"]["fbx"]),
        "SM_DungeonEvent_KarstMineralSpring_Water",
        {"*": mat_water},
        nanite=False, convex_hulls=0, replace_vc=False,
    )

    rec = {
        "batch": "KarstMineralSpring_20261209_V4_DetailUpgrade",
        "elapsed_sec": round(time.time() - t0, 1),
        "rock_asset": rock_pkg,
        "rock_tris": bl_rec["rock_mesh"]["tris"],
        "rock_size_cm": r_sz,
        "rock_bounds_diff_cm": round(max_diff, 3),
        "water_asset": water_pkg,
        "water_tris": bl_rec["water_mesh"]["tris"],
        "water_size_cm": w_sz,
        "materials": [
            mat_rock.get_path_name(),
            mat_wood.get_path_name(),
            mat_iron.get_path_name(),
            mat_rope.get_path_name(),
            mat_water.get_path_name(),
        ],
        "anchors_cm": bl_rec["anchors_cm"],
    }
    (PROD_OUT / "ue5_import_karst_spring_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"IMPORT_KARST_SPRING_V4_OK | diff={max_diff:.3f}cm | sec={rec['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
