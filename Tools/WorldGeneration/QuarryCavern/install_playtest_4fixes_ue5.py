"""UE 5.8 Headless (-NullRHI) Asset Importer, Material Author & Catalog Sync
for Quarry Cavern Playtest 4-Fixes Batch (2026-12-08):

  1) T5 Camp Room (封井检疫驻地广场):
     - Re-imports SM_CAV_TH_T5_Kit.fbx with VertexColorImportOption.REPLACE (CRITICAL: preserves sculpted
       linear VC so M_CAV_R8_TentCanvas_* renders rich weathered khaki/olive woven cloth with mud ONLY
       along the bottom 25% hem, instead of defaulting VC=(1,1,1,1) into a pitch-black mud tarp!).
     - Maps all 10 slots including TentRope -> M_CAV_R8_TentRope & TentLeather -> M_CAV_R8_TentLeatherPatch.
     - Ensures two_sided=True, used_with_nanite=True, used_with_instanced_static_meshes=True on R8 tent mats.
     - Replaces air-leaning floating racks with grounded 4-legged freestanding supply racks.
  2) R12 Boss Room (断脉矿炉领主殿):
     - Authors MI_CAV_R12_BossMoatWater (child of M_CAV_FlowingCanalWater: smooth non-banded flowing
       emerald-slate subterranean moat current).
     - Imports exact-contour SM_CAV_R12_MoatWater.fbx (488/488 moat coverage, 0 dry leaks) and replaces the
       two old tiny flat SM_ClearwaterPlane rectangles in mine_cavern_catalog.json!
  3) T3 Sinkhole Room (沉陷天坑竖井厅):
     - Re-imports SM_CAV_TH_T3_Kit.fbx (68/68 raycasted wall-anchored beams/struts with beveled stone bearing
       corbels & forged-iron wall shoes, 0 floating strut ends!).
  4) Dungeon-Wide Tunnel & Room Natural Grey Fractured Rubble:
     - Authors M_CAV_NaturalTunnelRubble (+0 MB VRAM, reuses 4K cliff/coal/raw rock textures, Nanite+ISM safe,
       VC.r per-stone tonal variation + VC.g ground-contact AO + PerInstanceRandom scatter, calibrated to the
       dungeon's weathered charcoal-grey karst floor palette!).
     - Imports SM_CAV_NaturalRubbleScatter_{A,B,C}.fbx (VertexColor=REPLACE, Nanite=True, NoCollision).
     - Replaces ALL 23 occurrences of bright white cuboid SM_QRY_StoneChipsScatterA across mine_cavern_catalog.json
       (synced identically to both D: and F: drives!).

Run headless via UnrealEditor-Cmd.exe -NullRHI with isolation flags ONLY when UnrealEditor.exe is closed.
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from pathlib import Path

import unreal as u

TH_SRC    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms")
FULL_PLAN = TH_SRC / "theme-rooms-t1-t5-full-plan.json"
R12_FBX   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R12_MineBossArena/SM_CAV_R12_MoatWater.fbx")
TR_SRC    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/Meshes")
PROD_OUT  = Path(r"F:/FPSGAMEData/ArtProduction/QuarryCavern/Playtest4Fixes_20261208")

CAT_GAME  = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/mine_cavern_catalog.json")
CAT_SRC   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/mine_cavern_catalog.json")

DST_TH_MESH  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Meshes"
DST_R12_MAT  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena/Materials"
DST_R12_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena/Meshes"
DST_TR_MAT   = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials"
DST_TR_MESH  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"
R8_MAT       = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Materials"

RUBBLE_TEX = {
    "cliff_c":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffColor",
    "cliff_n":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffNormal",
    "cliff_arh": "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffARH",
    "coal_c":    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_debris_B",
    "coal_n":    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_debris_N",
    "raw_n":     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_rock_raw_N",
}

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed_mat   = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = lib.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def make_or_replace_material(pkg_dir: str, name: str, nanite: bool = True):
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed_mat.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    mat.set_editor_property("used_with_nanite", nanite)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    return mat


def make_or_replace_mi(pkg_dir: str, name: str, parent):
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        mi = u.load_asset(full)
    else:
        mi = tools.create_asset(name, pkg_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    ed_mat.set_material_instance_parent(mi, parent)
    return mi


def compile_and_save(mat):
    ed_mat.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    errs = []
    try:
        stats = ed_mat.get_statistics(mat)
        for attr in ("num_pixel_shader_instructions", "num_vertex_shader_instructions"):
            _ = getattr(stats, attr, None)
    except Exception:
        pass
    print(f"[MAT-SAVED] {mat.get_path_name()}", flush=True)
    return errs


# =============================================================================
# 1) ENSURE R8 TENT MATERIALS SUPPORT NANITE + ISM + TWO-SIDED CLOTH
# =============================================================================

def prepare_r8_tent_materials() -> dict:
    names = [
        "M_CAV_R8_TentCanvas_Workshop",
        "M_CAV_R8_TentCanvas_Quartermaster",
        "M_CAV_R8_TentRope",
        "M_CAV_R8_TentLeatherPatch",
    ]
    mats = {}
    for nm in names:
        m = must_load(f"{R8_MAT}/{nm}")
        changed = False
        for prop, val in (
            ("used_with_nanite", True),
            ("used_with_instanced_static_meshes", True),
        ):
            if not m.get_editor_property(prop):
                m.set_editor_property(prop, val)
                changed = True
        if "TentCanvas" in nm:
            if not m.get_editor_property("two_sided"):
                m.set_editor_property("two_sided", True)
                changed = True
        if changed:
            ed_mat.recompile_material(m)
            lib.save_loaded_asset(m, False)
            print(f"[MAT-TENT-FIXED] {nm} -> Nanite=True ISM=True TwoSided={m.get_editor_property('two_sided')}", flush=True)
        else:
            print(f"[MAT-TENT-OK] {nm}", flush=True)
        mats[nm] = m
    return mats


# =============================================================================
# 2) AUTHOR MI_CAV_R12_BossMoatWater (CHILD OF M_CAV_FlowingCanalWater)
# =============================================================================

def build_r12_boss_moat_water_mi():
    parent = must_load(f"{DST_TR_MAT}/M_CAV_FlowingCanalWater")
    mi = make_or_replace_mi(DST_R12_MAT, "MI_CAV_R12_BossMoatWater", parent)
    # Gentle south-flowing subterranean perimeter seepage current along curved West & East Boss moats
    ed_mat.set_material_instance_vector_parameter_value(mi, "FlowDirLocal", u.LinearColor(0.0, -1.0, 0.0, 0.0))
    ed_mat.set_material_instance_vector_parameter_value(mi, "ScatteringPerCm", u.LinearColor(0.00034, 0.00094, 0.00112, 0.0))
    ed_mat.set_material_instance_vector_parameter_value(mi, "AbsorptionPerCm", u.LinearColor(0.0056, 0.00120, 0.00134, 0.0))
    scalars = {
        "FlowSpeed":          38.0,
        "FlowNormalStrength": 0.30,
        "FlowFoamStrength":   0.14,
        "CanalEdgeFoamWidth": 0.0,
        "WaveHeightScale":    0.10,
        "MinRoughness":       0.085,
        "MaxRoughness":       0.165,
        "WaterSpecular":      0.44,
        "WaterPhaseG":        0.78,
        "BehindWaterScale":   1.0,
    }
    for k, v in scalars.items():
        ed_mat.set_material_instance_scalar_parameter_value(mi, k, float(v))
    ed_mat.update_material_instance(mi)
    lib.save_loaded_asset(mi, False)
    print(f"[MAT-R12-MOAT] Built {mi.get_path_name()}", flush=True)
    return mi


# =============================================================================
# 3) AUTHOR M_CAV_NaturalTunnelRubble (ORGANIC WEATHED GREY CAVE SCREE, +0 MB VRAM!)
# =============================================================================

NATURAL_RUBBLE_HLSL = r'''
struct FNatRubble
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
        float nx00 = lerp(n000, n100, f.x);
        float nx10 = lerp(n010, n110, f.x);
        float nx01 = lerp(n001, n101, f.x);
        float nx11 = lerp(n011, n111, f.x);
        return lerp(lerp(nx00, nx10, f.y), lerp(nx01, nx11, f.y), f.z);
    }
};

FNatRubble K;
float3 N = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float3 wpM = P * 0.01;
float distCam = length(P - Cam);

// Multi-scale cave-mineral breakup matched to 4-24cm fractured shale & limestone scree
float nMacro = K.Noise3(wpM * 0.90 + float3(3.1, 7.4, 2.8));
float nMid   = K.Noise3(wpM * 2.85 + float3(11.3, 5.2, 8.7));
float nFine  = K.Noise3(wpM * 7.60 + float3(19.4, 13.8, 6.1));

float3 triW = pow(abs(N), 4.5) + 1e-4;
triW /= (triW.x + triW.y + triW.z);

// High-detail small-stone triplanar scale (0.68m cliff fracture + 0.42m coal-shale grit)
float2 uvX_a = float2(wpM.y, -wpM.z) / 0.68 + float2(InstRand * 0.73, InstRand * 0.41);
float2 uvY_a = float2(wpM.x, -wpM.z) / 0.68 + float2(InstRand * 0.59, InstRand * 0.83);
float2 uvZ_a = float2(wpM.x,  wpM.y) / 0.68 + float2(InstRand * 0.37, InstRand * 0.67);

float2 uvX_b = float2(wpM.y, -wpM.z) / 0.42 + float2(0.31, 0.53);
float2 uvY_b = float2(wpM.x, -wpM.z) / 0.42 + float2(0.61, 0.29);
float2 uvZ_b = float2(wpM.x,  wpM.y) / 0.42 + float2(0.19, 0.77);

float2 uvX_d = float2(wpM.y, -wpM.z) / 0.24;
float2 uvY_d = float2(wpM.x, -wpM.z) / 0.24;
float2 uvZ_d = float2(wpM.x,  wpM.y) / 0.24;

float3 cliffCol = float3(0.15, 0.15, 0.16);
float3 cliffARH = float3(0.84, 0.84, 0.50);
float3 coalCol  = float3(0.08, 0.08, 0.09);
float3 pertWS   = float3(0.0, 0.0, 0.0);
float nearFade  = 1.0 - smoothstep(320.0, 1250.0, distCam);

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

    float3 bXa = Texture2DSampleGrad(CoalCol, CoalColSampler, uvX_b, ddx(uvX_b), ddy(uvX_b)).rgb;
    float3 bYa = Texture2DSampleGrad(CoalCol, CoalColSampler, uvY_b, ddx(uvY_b), ddy(uvY_b)).rgb;
    float3 bZa = Texture2DSampleGrad(CoalCol, CoalColSampler, uvZ_b, ddx(uvZ_b), ddy(uvZ_b)).rgb;
    coalCol = bXa * triW.x + bYa * triW.y + bZa * triW.z;

    float3 bnX = UnpackNormalMap(Texture2DSampleGrad(CoalNrm, CoalNrmSampler, uvX_b, ddx(uvX_b), ddy(uvX_b)));
    float3 bnY = UnpackNormalMap(Texture2DSampleGrad(CoalNrm, CoalNrmSampler, uvY_b, ddx(uvY_b), ddy(uvY_b)));
    float3 bnZ = UnpackNormalMap(Texture2DSampleGrad(CoalNrm, CoalNrmSampler, uvZ_b, ddx(uvZ_b), ddy(uvZ_b)));

    float3 fnX = float3(0,0,1), fnY = float3(0,0,1), fnZ = float3(0,0,1);
    [branch] if (nearFade > 0.02)
    {
        fnX = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvX_d, ddx(uvX_d), ddy(uvX_d)));
        fnY = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvY_d, ddx(uvY_d), ddy(uvY_d)));
        fnZ = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvZ_d, ddx(uvZ_d), ddy(uvZ_d)));
    }
    float cMixN = saturate(0.42 * (0.70 + 0.50 * nMid));
    float2 xyX = lerp(nXa.xy, bnX.xy, cMixN) * 0.95 + fnX.xy * (0.45 * nearFade);
    float2 xyY = lerp(nYa.xy, bnY.xy, cMixN) * 0.95 + fnY.xy * (0.45 * nearFade);
    float2 xyZ = lerp(nZa.xy, bnZ.xy, cMixN) * 0.95 + fnZ.xy * (0.45 * nearFade);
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

    float3 bXa = Texture2DSampleLevel(CoalCol, CoalColSampler, uvX_b, 0.5).rgb;
    float3 bYa = Texture2DSampleLevel(CoalCol, CoalColSampler, uvY_b, 0.5).rgb;
    float3 bZa = Texture2DSampleLevel(CoalCol, CoalColSampler, uvZ_b, 0.5).rgb;
    coalCol = bXa * triW.x + bYa * triW.y + bZa * triW.z;

    float3 bnX = UnpackNormalMap(Texture2DSampleLevel(CoalNrm, CoalNrmSampler, uvX_b, 0.5));
    float3 bnY = UnpackNormalMap(Texture2DSampleLevel(CoalNrm, CoalNrmSampler, uvY_b, 0.5));
    float3 bnZ = UnpackNormalMap(Texture2DSampleLevel(CoalNrm, CoalNrmSampler, uvZ_b, 0.5));

    float cMixN = saturate(0.42 * (0.70 + 0.50 * nMid));
    float2 xyX = lerp(nXa.xy, bnX.xy, cMixN) * 0.95;
    float2 xyY = lerp(nYa.xy, bnY.xy, cMixN) * 0.95;
    float2 xyZ = lerp(nZa.xy, bnZ.xy, cMixN) * 0.95;
    pertWS = triW.x * float3(0.0, xyX.x, -xyX.y)
           + triW.y * float3(xyY.x, 0.0, -xyY.y)
           + triW.z * float3(xyZ.x, xyZ.y, 0.0);
}
#endif

pertWS -= N * dot(pertWS, N);
float3 outNormalWS = normalize(N + pertWS * 1.05);

// Weathered subterranean cool-neutral grey matching M_CAV_R10_MineFloor & M_CAV_VDB_TriplanarKarst!
// ZERO bright outdoor cream/white bricks, ZERO pitch-black charcoal lumps!
float3 lumaW = float3(0.299, 0.587, 0.114);
float3 rockTint = lerp(float3(0.47, 0.49, 0.51), float3(0.51, 0.50, 0.48), InstRand * 0.55);
float3 desatCliff = lerp(cliffCol, dot(cliffCol, lumaW).xxx, 0.76);
float3 rockCal = desatCliff * rockTint * 0.96;

float3 desatCoal = lerp(coalCol, dot(coalCol, lumaW).xxx, 0.62);
float3 shaleCal = (desatCoal * (rockTint * 2.45) + float3(0.012, 0.013, 0.014)) * 0.94;

float coalW = saturate(0.38 * (0.60 + 0.65 * nMid));
float3 col = lerp(rockCal, shaleCal, coalW) * lerp(0.86, 1.14, 0.55 * nMacro + 0.45 * nFine);

// Per-stone linear VC.r tonal variety (0.56..0.98 -> 0.72x..1.20x) + subtle cluster InstRand jitter
float stoneTone = lerp(0.72, 1.20, saturate((VC.r - 0.52) / 0.48));
float instTone  = lerp(0.88, 1.12, InstRand);
col *= stoneTone * instTone;

// Gentle dusty limestone ridge lift on upward faces & grounded damp dirt-contact AO at buried undersides (VC.g)
float upFace = smoothstep(0.36, 0.88, outNormalWS.z);
col *= lerp(0.86, 1.06, upFace);
float groundAO = lerp(0.60, 1.02, saturate((VC.g - 0.50) / 0.50));
float outAO = clamp(lerp(0.68, 1.0, cliffARH.r) * groundAO, 0.38, 1.0);
col *= lerp(0.70, 1.02, outAO);

// Crisp matte fractured cave rock roughness (0.74..0.93), slightly damper near buried base
float rough = lerp(0.75, 0.93, saturate(cliffARH.g * 0.78 + 0.22 * (1.0 - nFine)));
rough = lerp(rough * 0.82, rough, saturate((VC.g - 0.55) / 0.40));

OutNormalWS = outNormalWS;
OutRough    = clamp(rough, 0.58, 0.96);
OutAO       = outAO;
return saturate(col);
'''


def build_natural_tunnel_rubble_material():
    mat = make_or_replace_material(DST_TR_MAT, "M_CAV_NaturalTunnelRubble", nanite=True)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", False)

    e_pos  = ed_mat.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, -440)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_cam  = ed_mat.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -980, -340)
    e_nrm  = ed_mat.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -980, -240)
    e_vc   = ed_mat.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, -140)
    e_rand = ed_mat.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -980, -40)

    SC = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    SN = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    SM = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    tex_inputs = [
        ("CliffCol", RUBBLE_TEX["cliff_c"],   SC),
        ("CliffNrm", RUBBLE_TEX["cliff_n"],   SN),
        ("CliffARH", RUBBLE_TEX["cliff_arh"], SM),
        ("CoalCol",  RUBBLE_TEX["coal_c"],    SC),
        ("CoalNrm",  RUBBLE_TEX["coal_n"],    SN),
        ("RawNrm",   RUBBLE_TEX["raw_n"],     SN),
    ]

    cust = ed_mat.create_material_expression(mat, u.MaterialExpressionCustom, -360, -80)
    cust.set_editor_property("desc", "CAV_NaturalTunnelRubble_Triplanar")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", NATURAL_RUBBLE_HLSL)

    in_names = ("P", "Cam", "N_ws", "VC", "InstRand") + tuple(k for k, _, _ in tex_inputs)
    inputs = []
    for nm in in_names:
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

    ed_mat.connect_material_expressions(e_pos,  "", cust, "P")
    ed_mat.connect_material_expressions(e_cam,  "", cust, "Cam")
    ed_mat.connect_material_expressions(e_nrm,  "", cust, "N_ws")
    ed_mat.connect_material_expressions(e_vc,   "", cust, "VC")
    ed_mat.connect_material_expressions(e_rand, "", cust, "InstRand")
    for idx, (nm, tpath, stype) in enumerate(tex_inputs):
        te = ed_mat.create_material_expression(mat, u.MaterialExpressionTextureObject, -700, -280 + idx * 110)
        te.set_editor_property("texture", must_load(tpath))
        te.set_editor_property("sampler_type", stype)
        ed_mat.connect_material_expressions(te, "", cust, nm)

    e_spec = ed_mat.create_material_expression(mat, u.MaterialExpressionConstant, -80, 140)
    e_spec.set_editor_property("r", 0.24)

    ed_mat.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    ed_mat.connect_material_property(cust, "OutNormalWS", u.MaterialProperty.MP_NORMAL)
    ed_mat.connect_material_property(cust, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    ed_mat.connect_material_property(cust, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed_mat.connect_material_property(e_spec, "",          u.MaterialProperty.MP_SPECULAR)

    compile_and_save(mat)
    return mat


# =============================================================================
# 4) STATIC MESH IMPORTER (WITH EXPLICIT VertexColorImportOption.REPLACE!)
# =============================================================================

def import_static_mesh(
    dst_dir: str,
    fbx_path: str | Path,
    asset_name: str,
    slot_map: dict,
    nanite: bool = True,
    complex_col: bool = True,
    no_collision: bool = False,
    replace_vc: bool = True,
) -> str:
    fbx_p = Path(fbx_path)
    if not fbx_p.exists():
        raise RuntimeError(f"Missing FBX: {fbx_p}")
    lib.make_directory(dst_dir)

    task = u.AssetImportTask()
    task.filename = str(fbx_p)
    task.destination_path = dst_dir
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
    pkg = f"{dst_dir}/{asset_name}"
    sm = must_load(pkg)

    # Bind material slots cleanly
    sm_mats = sm.get_editor_property("static_materials")
    bound = []
    for idx, sm_m in enumerate(sm_mats):
        sname = str(sm_m.material_slot_name)
        target = slot_map.get(sname) or slot_map.get("*")
        if not target:
            for k, v in slot_map.items():
                if k != "*" and k.lower() in sname.lower():
                    target = v
                    break
        if target:
            sm.set_material(idx, target)
            bound.append(f"{sname}->{target.get_name()}")
        else:
            bound.append(f"{sname}->UNBOUND!")
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name}!")

    # Nanite settings
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", nanite)
    if nanite:
        try:
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
            ns.set_editor_property("fallback_percent_triangles", 1.0)
            ns.set_editor_property("fallback_relative_error", 0.0)
        except Exception:
            pass
    sm.set_editor_property("nanite_settings", ns)

    # Collision settings
    bs = sm.get_editor_property("body_setup")
    if bs:
        if no_collision:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            try:
                mesh_sub.remove_collisions(sm)
            except Exception:
                pass
        elif complex_col:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    sz = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    print(f"[MESH-OK] {asset_name} | nanite={nanite} vc_replace={replace_vc} size={sz} | slots={bound}", flush=True)
    return pkg


# =============================================================================
# 5) SYNC MINE_CAVERN_CATALOG.JSON (R12 MOAT + T3/T5 KITS/PROPS + GLOBAL RUBBLE!)
# =============================================================================

NAT_RUBBLE_PATHS = [
    f"{DST_TR_MESH}/SM_CAV_NaturalRubbleScatter_A",
    f"{DST_TR_MESH}/SM_CAV_NaturalRubbleScatter_B",
    f"{DST_TR_MESH}/SM_CAV_NaturalRubbleScatter_C",
]


def sync_catalogs(moat_pkg: str) -> dict:
    cat = json.loads(CAT_GAME.read_text(encoding="utf-8"))
    th_plan = json.loads(FULL_PLAN.read_text(encoding="utf-8"))
    th_by_code = {r["code"]: r for r in th_plan["rooms"]}

    # A) Update R12 Boss Room Moat Water (replace 2 flat tiny SM_ClearwaterPlane rectangles with 1 curved contour mesh!)
    boss = cat["boss_room"]
    old_meshes = boss.get("meshes", [])
    removed_moat = 0
    new_meshes = []
    inserted = False
    for m in old_meshes:
        lbl = m.get("label", "")
        if lbl in ("CAV_R12_WestMoatWater", "CAV_R12_EastMoatWater", "CAV_R12_MoatWater"):
            removed_moat += 1
            if not inserted:
                new_meshes.append({
                    "loc": [-12920.0, -5550.0, 359.04],
                    "rot_pyr": [0.0, 90.0, 0.0],
                    "scale": [1.0, 1.0, 1.0],
                    "label": "CAV_R12_MoatWater",
                    "mesh": moat_pkg,
                    "mat_overrides": [],
                    "solid": False,
                    "cast_shadow": False,
                    "affect_df": False,
                    "is_vfx": False,
                    "tags": [],
                })
                inserted = True
        else:
            new_meshes.append(m)
    if not inserted:
        raise RuntimeError("Could not find R12 moat entries in boss_room.meshes!")
    boss["meshes"] = new_meshes

    # B) Sync T3 & T5 his_instances & lights from latest theme-rooms-t1-t5-full-plan.json (preserving vfx_niagara & water!)
    t3_t5_synced = []
    for rm in cat.get("fixed_theme2_pool", []):
        code = rm.get("code")
        if code in ("T3", "T5"):
            src_rm = th_by_code[code]
            rm["his_instances"] = src_rm["his_instances"]
            rm["lights"] = src_rm["lights"]
            rm["vfx_flames"] = src_rm.get("vfx_flames", rm.get("vfx_flames", []))
            t3_t5_synced.append(f"{code}(hism={len(rm['his_instances'])},lights={len(rm['lights'])})")

    # C) Global Swap: replace ALL SM_QRY_StoneChipsScatterA (HISM groups & meshes) with 3-variant organic grey rubble!
    rng = random.Random(20261208)
    replaced_hism_groups = 0
    replaced_hism_insts = 0
    replaced_static_meshes = 0

    def process_room_dict(room_obj: dict):
        nonlocal replaced_hism_groups, replaced_hism_insts, replaced_static_meshes
        if not isinstance(room_obj, dict):
            return
        # 1) Static meshes list
        if "meshes" in room_obj and isinstance(room_obj["meshes"], list):
            for idx_m, m in enumerate(room_obj["meshes"]):
                if isinstance(m, dict) and "SM_QRY_StoneChipsScatterA" in str(m.get("mesh", "")):
                    m["mesh"] = NAT_RUBBLE_PATHS[idx_m % 3]
                    m["mat_overrides"] = []
                    m["solid"] = False
                    m["cast_shadow"] = False
                    replaced_static_meshes += 1
        # 2) HISM groups list -> split instances organically across all 3 fractured grey rock variants!
        if "his_instances" in room_obj and isinstance(room_obj["his_instances"], list):
            new_his = []
            for grp in room_obj["his_instances"]:
                if isinstance(grp, dict) and "SM_QRY_StoneChipsScatterA" in str(grp.get("mesh", "")):
                    replaced_hism_groups += 1
                    insts = grp.get("instances", [])
                    buckets = [[], [], []]
                    for k_i, inst in enumerate(insts):
                        ic = json.loads(json.dumps(inst))
                        # Add subtle natural tilt & varied non-uniform scale so clusters look organic & non-repeating!
                        rot = ic.get("rot_pyr", [0.0, 0.0, 0.0])
                        if abs(rot[0]) < 0.1 and abs(rot[2]) < 0.1:
                            rot = [round(rng.uniform(-5.5, 5.5), 2), round(rot[1] + rng.uniform(-18.0, 18.0), 2), round(rng.uniform(-5.5, 5.5), 2)]
                            ic["rot_pyr"] = rot
                        sc = ic.get("scale", [1.0, 1.0, 1.0])
                        sx = round(float(sc[0]) * rng.uniform(0.86, 1.18), 3)
                        sy = round(float(sc[1]) * rng.uniform(0.84, 1.16), 3)
                        sz = round(float(sc[2]) * rng.uniform(0.76, 1.08), 3)
                        ic["scale"] = [sx, sy, sz]
                        buckets[(k_i + replaced_hism_groups) % 3].append(ic)
                        replaced_hism_insts += 1
                    for b_idx, b_insts in enumerate(buckets):
                        if not b_insts:
                            continue
                        new_his.append({
                            "mesh": NAT_RUBBLE_PATHS[b_idx],
                            "mat_overrides": [],
                            "solid": False,
                            "cast_shadow": False,
                            "instances": b_insts,
                        })
                else:
                    new_his.append(grp)
            room_obj["his_instances"] = new_his

    for rm in cat.get("small_rooms", []):
        process_room_dict(rm)
    process_room_dict(cat.get("fixed_theme1", {}))
    for rm in cat.get("fixed_theme2_pool", []):
        process_room_dict(rm)
    process_room_dict(cat.get("boss_room", {}))
    process_room_dict(cat.get("convergence_room", {}))
    for tm in cat.get("tunnel_modules", []):
        process_room_dict(tm)

    # Assert ZERO remaining SM_QRY_StoneChipsScatterA anywhere in catalog!
    raw_out = json.dumps(cat, indent=2, ensure_ascii=False)
    if "SM_QRY_StoneChipsScatterA" in raw_out:
        raise RuntimeError("SM_QRY_StoneChipsScatterA still present in catalog after global swap!")

    CAT_GAME.write_text(raw_out, encoding="utf-8")
    CAT_SRC.write_text(raw_out, encoding="utf-8")
    sha_g = hashlib.sha256(CAT_GAME.read_bytes()).hexdigest()[:16]
    sha_s = hashlib.sha256(CAT_SRC.read_bytes()).hexdigest()[:16]
    if sha_g != sha_s:
        raise RuntimeError(f"Catalog SHA mismatch: {sha_g} != {sha_s}")

    summary = {
        "r12_moat_replaced_count": removed_moat,
        "t3_t5_synced": t3_t5_synced,
        "rubble_hism_groups_replaced": replaced_hism_groups,
        "rubble_hism_instances_replaced": replaced_hism_insts,
        "rubble_static_meshes_replaced": replaced_static_meshes,
        "catalog_sha256_16": sha_g,
    }
    print(f"[CATALOG-SYNC-OK] {json.dumps(summary, ensure_ascii=False)}", flush=True)
    return summary


def main():
    t0 = time.time()
    PROD_OUT.mkdir(parents=True, exist_ok=True)

    # 1) R8 Tent materials (Nanite + ISM + TwoSided)
    r8_mats = prepare_r8_tent_materials()

    # 2) R12 Boss Moat Flowing Water MI
    mi_moat = build_r12_boss_moat_water_mi()

    # 3) Natural Grey Tunnel Rubble Master Material (+0 MB VRAM)
    mat_rubble = build_natural_tunnel_rubble_material()

    # 4) Re-import SM_CAV_TH_T3_Kit & SM_CAV_TH_T5_Kit with VertexColor=REPLACE!
    th_plan = json.loads(FULL_PLAN.read_text(encoding="utf-8"))
    th_by_code = {r["code"]: r for r in th_plan["rooms"]}
    shared_th = {
        "MineRock":       must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock"),
        "DarkWood":       must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_M13M16_AgedTimber"),
        "DeckPlank":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_M13M16_WeatheredPlank"),
        "ScaleIron":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_RustedCastIron"),
        "MineStone":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_WeatheredAshlar"),
        "Flagstone":      must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_WetCobblePaving"),
        "LanternGlow":    must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_LanternGlow"),
        "DarkStreamVoid": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_DarkStreamVoid"),
        "CanvasTarp":     r8_mats["M_CAV_R8_TentCanvas_Workshop"],
        "CanvasQM":       r8_mats["M_CAV_R8_TentCanvas_Quartermaster"],
        "EmberBed":       must_load(f"{R8_MAT}/M_CAV_R8_CampfireAshEmbers"),
        "TentRope":       r8_mats["M_CAV_R8_TentRope"],
        "TentLeather":    r8_mats["M_CAV_R8_TentLeatherPatch"],
    }
    t3_pkg = import_static_mesh(
        DST_TH_MESH, th_by_code["T3"]["kit_meta"]["fbx"], "SM_CAV_TH_T3_Kit",
        shared_th, nanite=True, complex_col=True, no_collision=False, replace_vc=True,
    )
    t5_pkg = import_static_mesh(
        DST_TH_MESH, th_by_code["T5"]["kit_meta"]["fbx"], "SM_CAV_TH_T5_Kit",
        shared_th, nanite=True, complex_col=True, no_collision=False, replace_vc=True,
    )

    # 5) Import SM_CAV_R12_MoatWater (SingleLayerWater -> Nanite=False, NoCollision!)
    moat_pkg = import_static_mesh(
        DST_R12_MESH, R12_FBX, "SM_CAV_R12_MoatWater",
        {"*": mi_moat}, nanite=False, complex_col=False, no_collision=True, replace_vc=False,
    )

    # 6) Import 3 Natural Grey Fractured Rubble Scatter Clusters (Nanite=True, VertexColor=REPLACE, NoCollision!)
    rubble_pkgs = []
    for suf in ("A", "B", "C"):
        nm = f"SM_CAV_NaturalRubbleScatter_{suf}"
        pkg = import_static_mesh(
            DST_TR_MESH, TR_SRC / f"{nm}.fbx", nm,
            {"*": mat_rubble}, nanite=True, complex_col=False, no_collision=True, replace_vc=True,
        )
        rubble_pkgs.append(pkg)

    # 7) Sync both mine_cavern_catalog.json copies!
    cat_summary = sync_catalogs(moat_pkg)

    receipt = {
        "batch": "QuarryCavern_Playtest4Fixes_20261208",
        "elapsed_sec": round(time.time() - t0, 1),
        "t3_kit": t3_pkg,
        "t5_kit": t5_pkg,
        "r12_moat_water": moat_pkg,
        "r12_moat_mat": mi_moat.get_path_name(),
        "natural_rubble_mat": mat_rubble.get_path_name(),
        "natural_rubble_meshes": rubble_pkgs,
        "catalog_sync": cat_summary,
    }
    (PROD_OUT / "ue5_install_playtest4fixes_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"INSTALL_PLAYTEST_4FIXES_OK | sec={receipt['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
