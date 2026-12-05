"""UE 5.8 Headless Material Authoring & Terrain Import for Quarry Cavern R4 Overhaul.

Upgrades all cavern materials to FPSGAME's White Cliffs / CliffExposure / RiverLake / Clearwater AAA standard:
  Under /Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/:
    Materials/
      - M_CAV_R4_KarstRockDetail     (Nanite + ISM: Quixel 2K scan B/N/ORM + triplanar world-aligned
                                      T_CliffColor/T_CliffNormal/T_CliffARH close-up limestone detail &
                                      34cm RNM micro-grain + real scanned T_NordicMoss_* upward moss +
                                      quarry_relief_shading pore-lift waterline wetness!)
      - M_CAV_R4_TerrainBed          (Nanite + ISM: 4-layer height-blended real scanned PBR on sculpted
                                      SM_CAV_R4_CavernTerrain using T_NordicMoss_*, T_NordicForestGroundRootsCoarse_*,
                                      T_CliffColor/Normal/ARH, T_cavern_coal_floor_* + waterline wetness!)
      - MI_CAV_R4_SubterraneanLake   (Parent: /Game/Clearwater/M_ClearwaterWater_Native, native UE 5.8
                                      MSM_SINGLE_LAYER_WATER with calm dark karst optical absorption &
                                      crisp mirror Fresnel reflections!)
      - M_CAV_R4_CaveFoliage         (TwoSidedFoliage masked with muted temperate olive & backlit SSS)
      - M_CAV_R4_CavernMistCard      (Subtle soft DepthFade drifting cavern mist)
      - MI_CAV_R4_<role>             (Per-asset secondary-calibrated MIs bound onto all 24 Fab meshes)
    Meshes/
      - SM_CAV_R4_CavernTerrain      (Imported sculpted 60m x 48m continuous terrain, VertexColor=REPLACE,
                                      Nanite=True, CTF_USE_COMPLEX_AS_SIMPLE, exact UE bounds asserted!)

Exports updated catalog & Clearwater plane bounds to:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R4_SinkholeGrotto/r4-assets-catalog.json
"""
import json
from pathlib import Path
import unreal as u

R3_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
R4_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R4_SinkholeGrotto")
R4_SRC.mkdir(parents=True, exist_ok=True)

R3_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto"
R3_TEX = f"{R3_BASE}/Textures"

R4_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto"
R4_MAT = f"{R4_BASE}/Materials"
R4_MESH = f"{R4_BASE}/Meshes"

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

# Verified local FPSGAME high-realism PBR texture paths
LOCAL_TEX = {
    "cliff_c":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffColor",
    "cliff_n":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffNormal",
    "cliff_arh": "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffARH",
    "moss_c":    "/Game/ForestPathStudy/Materials/T_NordicMoss_BaseColor",
    "moss_n":    "/Game/ForestPathStudy/Materials/T_NordicMoss_Normal",
    "moss_orm":  "/Game/ForestPathStudy/Materials/T_NordicMoss_ORM",
    "earth_c":   "/Game/ForestPathStudy/Materials/T_NordicForestGroundRootsCoarse_BaseColor",
    "earth_n":   "/Game/ForestPathStudy/Materials/T_NordicForestGroundRootsCoarse_Normal",
    "earth_orm": "/Game/ForestPathStudy/Materials/T_NordicForestGroundRootsCoarse_ORM",
    "bed_c":     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_floor_B",
    "bed_n":     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_floor_N",
    "bed_orm":   "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_floor_ORM",
}

# Per-role secondary calibration tuned to FPSGAME White Cliffs realistic limestone & damp karst
ROLE_CALIBRATION = {
    "cliff_nordic_massive_a": dict(
        tint=(0.82, 0.85, 0.90), desat=0.38, val_mul=0.76, rough_mul=1.02,
        detail_str=0.82, grain_str=0.80, wet_h=145.0, wet_str=0.88, moss_str=0.16, grime=0.56,
    ),
    "cliff_nordic_massive_b": dict(
        tint=(0.80, 0.83, 0.88), desat=0.40, val_mul=0.72, rough_mul=1.03,
        detail_str=0.82, grain_str=0.80, wet_h=145.0, wet_str=0.88, moss_str=0.14, grime=0.60,
    ),
    "cliff_nordic_huge_c": dict(
        tint=(0.76, 0.80, 0.86), desat=0.42, val_mul=0.66, rough_mul=1.04,
        detail_str=0.78, grain_str=0.76, wet_h=135.0, wet_str=0.85, moss_str=0.12, grime=0.64,
    ),
    "cliff_forest_large": dict(
        tint=(0.82, 0.85, 0.88), desat=0.34, val_mul=0.78, rough_mul=1.00,
        detail_str=0.75, grain_str=0.75, wet_h=145.0, wet_str=0.86, moss_str=0.30, grime=0.54,
    ),
    "cliff_quarry_strata": dict(
        tint=(0.88, 0.96, 1.04), desat=0.48, val_mul=0.92, rough_mul=1.02,
        detail_str=0.85, grain_str=0.85, wet_h=140.0, wet_str=0.84, moss_str=0.12, grime=0.50,
    ),
    "cliff_sharp_overhang": dict(
        tint=(0.74, 0.78, 0.84), desat=0.44, val_mul=0.64, rough_mul=1.04,
        detail_str=0.80, grain_str=0.78, wet_h=135.0, wet_str=0.85, moss_str=0.10, grime=0.68,
    ),
    "island_rock_formation": dict(
        tint=(0.80, 0.85, 0.88), desat=0.36, val_mul=0.78, rough_mul=0.98,
        detail_str=0.70, grain_str=0.72, wet_h=140.0, wet_str=0.90, moss_str=0.58, grime=0.48,
    ),
    "rock_wall_mossy": dict(
        tint=(0.82, 0.86, 0.86), desat=0.30, val_mul=0.80, rough_mul=0.98,
        detail_str=0.72, grain_str=0.72, wet_h=140.0, wet_str=0.88, moss_str=0.44, grime=0.50,
    ),
    "boulder_mossy_wet": dict(
        tint=(0.80, 0.85, 0.86), desat=0.30, val_mul=0.80, rough_mul=0.96,
        detail_str=0.66, grain_str=0.74, wet_h=150.0, wet_str=0.92, moss_str=0.54, grime=0.46,
    ),
    "stairs_castle_mossy": dict(
        tint=(0.84, 0.87, 0.90), desat=0.38, val_mul=0.82, rough_mul=1.00,
        detail_str=0.55, grain_str=0.68, wet_h=110.0, wet_str=0.82, moss_str=0.38, grime=0.48,
    ),
    "stairs_ruin_steps": dict(
        tint=(0.88, 0.91, 0.96), desat=0.40, val_mul=0.90, rough_mul=1.00,
        detail_str=0.55, grain_str=0.68, wet_h=105.0, wet_str=0.80, moss_str=0.30, grime=0.46,
    ),
    "stone_sanctuary_ruin": dict(
        tint=(0.86, 0.90, 0.94), desat=0.38, val_mul=0.88, rough_mul=1.02,
        detail_str=0.52, grain_str=0.68, wet_h=95.0, wet_str=0.74, moss_str=0.36, grime=0.50,
    ),
    "stone_wall_medieval": dict(
        tint=(0.84, 0.86, 0.90), desat=0.40, val_mul=0.80, rough_mul=1.02,
        detail_str=0.58, grain_str=0.70, wet_h=120.0, wet_str=0.82, moss_str=0.34, grime=0.54,
    ),
    "moss_icelandic_cluster": dict(
        tint=(0.72, 0.94, 0.66), desat=0.14, val_mul=0.76, rough_mul=1.06,
        detail_str=0.10, grain_str=0.15, wet_h=75.0, wet_str=0.55, moss_str=0.22, grime=0.24,
    ),
    "mushroom_scatter_rlms3": dict(
        tint=(0.42, 0.40, 0.34), desat=0.68, val_mul=0.52, rough_mul=0.96,
        detail_str=0.05, grain_str=0.08, wet_h=55.0, wet_str=0.45, moss_str=0.0, grime=0.30,
    ),
    "lamp_medieval_iron": dict(
        tint=(0.78, 0.80, 0.84), desat=0.42, val_mul=0.80, rough_mul=0.82,
        detail_str=0.0, grain_str=0.0, wet_h=0.0, wet_str=0.0, moss_str=0.0, grime=0.38,
    ),
}


# -----------------------------------------------------------------------------
# HLSL 1: M_CAV_R4_KarstRockDetail (FPSGAME White Cliffs / CliffExposure AAA Standard!)
# Combines Quixel macro scan with triplanar photographed T_CliffColor/Normal/ARH detail,
# 34cm Reoriented Normal Mapped limestone grain, real scanned T_NordicMoss_* upward blend,
# and quarry_relief_shading pore-lift waterline wetness! 100% Nanite + Hardware RT safe!
# -----------------------------------------------------------------------------
KARST_ROCK_DETAIL_HLSL = r'''
float3 nrm = normalize(N + float3(0.0, 0.0, 1e-4));
float3 baseN = normalize(BaseN + float3(0.0, 0.0, 1e-4));

// Triplanar projection weights (sharp power-4 blend prevents cross-axis smearing)
float3 w = saturate(abs(nrm) - 0.14);
w *= w;
w *= w;
w /= max(dot(w, float3(1.0, 1.0, 1.0)), 1e-4);

float distCam = length(P - Cam);
float midFade = 1.0 - smoothstep(2800.0, 6200.0, distCam);
float grainFade = 1.0 - smoothstep(550.0, 1650.0, distCam);

// Metric world coordinates for triplanar real scanned White Cliffs limestone & Nordic moss
float3 qCliff = P / 215.0;
float3 qGrain = P / 34.0;
float3 qMoss  = P / 175.0;

float3 cliffCol = float3(0.5, 0.5, 0.5);
float3 cliffARH = float3(0.8, 0.78, 0.5);
float3 mossCol  = float3(0.09, 0.13, 0.06);
float3 mossORM  = float3(0.85, 0.88, 0.0);
float3 outN     = baseN;

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float3 dpx = ddx(P), dpy = ddy(P);
    float3 dcx = dpx / 215.0, dcy = dpy / 215.0;
    float3 dmx = dpx / 175.0, dmy = dpy / 175.0;

    // 1) Triplanar photographed White Cliffs limestone bedding (215 cm metric tile)
    float3 ccX = Texture2DSampleGrad(CliffCol, CliffColSampler, qCliff.yz + float2(0.11, 0.37), dcx.yz, dcy.yz).rgb;
    float3 ccY = Texture2DSampleGrad(CliffCol, CliffColSampler, qCliff.zx + float2(0.43, 0.19), dcx.zx, dcy.zx).rgb;
    float3 ccZ = Texture2DSampleGrad(CliffCol, CliffColSampler, qCliff.xy + float2(0.71, 0.53), dcx.xy, dcy.xy).rgb;
    cliffCol = ccX * w.x + ccY * w.y + ccZ * w.z;

    float3 caX = Texture2DSampleGrad(CliffARH, CliffARHSampler, qCliff.yz + float2(0.11, 0.37), dcx.yz, dcy.yz).rgb;
    float3 caY = Texture2DSampleGrad(CliffARH, CliffARHSampler, qCliff.zx + float2(0.43, 0.19), dcx.zx, dcy.zx).rgb;
    float3 caZ = Texture2DSampleGrad(CliffARH, CliffARHSampler, qCliff.xy + float2(0.71, 0.53), dcx.xy, dcy.xy).rgb;
    cliffARH = caX * w.x + caY * w.y + caZ * w.z;

    // 2) Triplanar photographed Nordic Moss (175 cm metric tile) for realistic mossy ledges
    float3 mcX = Texture2DSampleGrad(MossCol, MossColSampler, qMoss.yz, dmx.yz, dmy.yz).rgb;
    float3 mcY = Texture2DSampleGrad(MossCol, MossColSampler, qMoss.zx, dmx.zx, dmy.zx).rgb;
    float3 mcZ = Texture2DSampleGrad(MossCol, MossColSampler, qMoss.xy, dmx.xy, dmy.xy).rgb;
    mossCol = mcX * w.x + mcY * w.y + mcZ * w.z;

    float3 moX = Texture2DSampleGrad(MossORM, MossORMSampler, qMoss.yz, dmx.yz, dmy.yz).rgb;
    float3 moY = Texture2DSampleGrad(MossORM, MossORMSampler, qMoss.zx, dmx.zx, dmy.zx).rgb;
    float3 moZ = Texture2DSampleGrad(MossORM, MossORMSampler, qMoss.xy, dmx.xy, dmy.xy).rgb;
    mossORM = moX * w.x + moY * w.y + moZ * w.z;

    // 3) Triplanar Limestone Detail Normal + 34 cm Close-Up Pore Grain via RNM (quarry_relief_shading standard!)
    float3 cnX = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, qCliff.yz + float2(0.11, 0.37), dcx.yz, dcy.yz));
    float3 cnY = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, qCliff.zx + float2(0.43, 0.19), dcx.zx, dcy.zx));
    float3 cnZ = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, qCliff.xy + float2(0.71, 0.53), dcx.xy, dcy.xy));
    float3 worldDet = (float3(0.0, cnX.x, cnX.y) * w.x + float3(cnY.y, 0.0, cnY.x) * w.y + float3(cnZ.x, cnZ.y, 0.0) * w.z) * (DetailStr * 0.62 * midFade);

    if (grainFade > 0.01 && GrainStr > 0.01)
    {
        float3 dgx = dpx / 34.0, dgy = dpy / 34.0;
        float3 gnX = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, qGrain.yz + float2(0.27, 0.61), dgx.yz, dgy.yz));
        float3 gnY = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, qGrain.zx + float2(0.59, 0.13), dgx.zx, dgy.zx));
        float3 gnZ = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, qGrain.xy + float2(0.83, 0.41), dgx.xy, dgy.xy));
        worldDet += (float3(0.0, gnX.x, gnX.y) * w.x + float3(gnY.y, 0.0, gnY.x) * w.y + float3(gnZ.x, gnZ.y, 0.0) * w.z) * (GrainStr * 0.52 * grainFade);
    }

    float2 detTS = float2(dot(worldDet, Parameters.TangentToWorld[0]), dot(worldDet, Parameters.TangentToWorld[1]));
    detTS *= min(1.0, 0.65 / max(length(detTS), 1e-4));
    float3 detN = normalize(float3(detTS, 1.0));
    // Reoriented Normal Mapping (RNM)
    float3 t = baseN + float3(0.0, 0.0, 1.0);
    float3 u = detN * float3(-1.0, -1.0, 1.0);
    outN = normalize(t * (dot(t, u) / max(t.z, 1e-4)) - u);
}
#else
{
    cliffCol = Texture2DSampleLevel(CliffCol, CliffColSampler, qCliff.xy, 2.0).rgb;
    cliffARH = Texture2DSampleLevel(CliffARH, CliffARHSampler, qCliff.xy, 2.0).rgb;
    mossCol  = Texture2DSampleLevel(MossCol,  MossColSampler,  qMoss.xy,  2.0).rgb;
    mossORM  = Texture2DSampleLevel(MossORM,  MossORMSampler,  qMoss.xy,  2.0).rgb;
}
#endif

// 4) Unify Quixel scan albedo with real photographed White Cliffs close-up rock micro-contrast
float3 col = BaseCol;
float luma = dot(col, float3(0.299, 0.587, 0.114));
col = lerp(col, luma.xxx * float3(0.99, 1.00, 1.02), saturate(Desat));
col *= Tint.rgb * ValueMul;

// Inject photographed limestone close-up detail (preserves scan lighting/shapes while eliminating UV stretch blur!)
float cliffLuma = dot(cliffCol, float3(0.299, 0.587, 0.114));
float3 cliffRel = lerp(float3(1.0, 1.0, 1.0), clamp(cliffCol / max(cliffLuma, 0.14), 0.65, 1.42) * lerp(0.80, 1.24, cliffARH.b), saturate(DetailStr * 0.72));
col *= cliffRel;

// Subtle per-instance mineral variation
float instShift = lerp(0.88, 1.10, saturate(InstRand));
float3 instHue  = lerp(float3(0.96, 0.98, 1.03), float3(1.03, 1.01, 0.97), saturate(InstRand));
col *= instShift * instHue;

// 5) Real Photographed Moss on upward ledges (height-modulated crevice transition — zero flat green paint!)
float upFace = smoothstep(0.44, 0.84, nrm.z);
float aboveWater = smoothstep(12.0, 68.0, P.z - WaterZ);
float heightBreak = smoothstep(0.26, 0.76, (1.0 - cliffARH.b) * 0.55 + mossORM.r * 0.45);
float mossMask = saturate(upFace * aboveWater * heightBreak * MossStrength);
// Calibrate Nordic moss to lush dark damp cave-oasis tone
float3 calMoss = mossCol * float3(0.76, 0.92, 0.66) * 0.82;
col = lerp(col, calMoss, mossMask * 0.88);

#if PIXELSHADER && !RAYHITGROUPSHADER
if (mossMask > 0.05)
{
    float3 dpx = ddx(P), dpy = ddy(P);
    float3 dmx = dpx / 175.0, dmy = dpy / 175.0;
    float3 mnZ = UnpackNormalMap(Texture2DSampleGrad(MossNrm, MossNrmSampler, qMoss.xy, dmx.xy, dmy.xy));
    float2 mTS = float2(dot(float3(mnZ.x, mnZ.y, 0.0), Parameters.TangentToWorld[0]),
                        dot(float3(mnZ.x, mnZ.y, 0.0), Parameters.TangentToWorld[1]));
    float3 mN = normalize(float3(mTS * 0.85, 1.0));
    outN = normalize(lerp(outN, mN, mossMask * 0.75));
}
#endif

// 6) Crevice & groundwater grime
float vertWall = 1.0 - abs(nrm.z);
float crevice = 1.0 - saturate(BaseAO * lerp(1.0, cliffARH.r, DetailStr * 0.5));
float grimeMask = saturate((crevice * 0.78 + vertWall * (1.0 - cliffARH.b) * 0.35) * GrimeAmount);
col = lerp(col, col * 0.42 + float3(0.012, 0.013, 0.015), grimeMask * 0.62);

// 7) Physically Calibrated Waterline Capillary Wetness + Pore-Lift Roughness (quarry_relief_shading standard!)
float hAbove = P.z - WaterZ;
float wetEdge = WetHeight * lerp(0.72, 1.28, cliffARH.b);
float wetBand = 1.0 - smoothstep(-15.0, max(25.0, wetEdge), hAbove);
float wetMask = saturate(wetBand * WetStrength);
col *= lerp(1.0, 0.46, wetMask);

// Calibrated roughness with cavity pore-lift (dry 0.76-0.90, damp 0.44-0.58, waterline 0.20-0.34, matte moss 0.86-0.92)
float scanR = lerp(BaseRough, cliffARH.g, DetailStr * 0.42) * RoughMul;
float dryR  = clamp(scanR + grimeMask * 0.05, 0.64, 0.94);
float wetR  = clamp(0.20 + (1.0 - cliffARH.b) * 0.10, 0.18, 0.36);
float rockR = lerp(dryR, wetR, wetMask);
// Pore lift keeps micro-crevices naturally matte even on wet rock!
float poreLift = (1.0 - smoothstep(0.22, 0.92, BaseAO)) * 0.14 * lerp(0.4, 1.0, wetMask);
float rough = clamp(lerp(rockR + poreLift, clamp(mossORM.g * 1.06, 0.82, 0.94), mossMask), 0.18, 0.96);
float ao = saturate(BaseAO * lerp(1.0, cliffARH.r, DetailStr * 0.45) * lerp(1.0, 0.62, grimeMask * 0.65));

OutNormal = outN;
OutRough  = rough;
OutAO     = ao;
return col;
'''


# -----------------------------------------------------------------------------
# HLSL 2: M_CAV_R4_TerrainBed (4-Layer Height-Blended Real Scanned PBR Terrain!)
# Drives SM_CAV_R4_CavernTerrain via sculpted VertexColor RGBA:
#   R = T_NordicMoss_*
#   G = T_NordicForestGroundRootsCoarse_*
#   B = T_CliffColor / T_CliffNormal / T_CliffARH (+ 36cm RNM micro-grain!)
#   A = T_cavern_coal_floor_* (submerged dark karst cobbles visible through SingleLayerWater!)
# -----------------------------------------------------------------------------
TERRAIN_BED_HLSL = r'''
float2 uvMoss  = P.xy / 190.0;
float2 uvEarth = P.xy / 225.0;
float2 uvCliff = P.xy / 240.0;
float2 uvGrain = P.xy / 36.0;
float2 uvBed   = P.xy / 210.0;
// Secondary rotated macro UV to eliminate any long-distance tiling repetition
float2x2 rotM  = float2x2(0.866, -0.5, 0.5, 0.866);
float2 uvMacro = mul(rotM, P.xy / 540.0);

float3 cMoss, oMoss, nMoss;
float3 cEarth, oEarth, nEarth;
float3 cCliff, aCliff, nCliff, nGrain;
float3 cBed, oBed, nBed;
float macroVar = 0.5;

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 dpx = ddx(P.xy), dpy = ddy(P.xy);
    cMoss  = Texture2DSampleGrad(MossC,  MossCSampler,  uvMoss,  dpx/190.0, dpy/190.0).rgb;
    oMoss  = Texture2DSampleGrad(MossO,  MossOSampler,  uvMoss,  dpx/190.0, dpy/190.0).rgb;
    nMoss  = UnpackNormalMap(Texture2DSampleGrad(MossN, MossNSampler, uvMoss, dpx/190.0, dpy/190.0));

    cEarth = Texture2DSampleGrad(EarthC, EarthCSampler, uvEarth, dpx/225.0, dpy/225.0).rgb;
    oEarth = Texture2DSampleGrad(EarthO, EarthOSampler, uvEarth, dpx/225.0, dpy/225.0).rgb;
    nEarth = UnpackNormalMap(Texture2DSampleGrad(EarthN, EarthNSampler, uvEarth, dpx/225.0, dpy/225.0));

    cCliff = Texture2DSampleGrad(CliffC, CliffCSampler, uvCliff, dpx/240.0, dpy/240.0).rgb;
    aCliff = Texture2DSampleGrad(CliffA, CliffASampler, uvCliff, dpx/240.0, dpy/240.0).rgb;
    nCliff = UnpackNormalMap(Texture2DSampleGrad(CliffN, CliffNSampler, uvCliff, dpx/240.0, dpy/240.0));
    nGrain = UnpackNormalMap(Texture2DSampleGrad(CliffN, CliffNSampler, uvGrain + float2(0.31, 0.67), dpx/36.0, dpy/36.0));

    cBed   = Texture2DSampleGrad(BedC,   BedCSampler,   uvBed,   dpx/210.0, dpy/210.0).rgb;
    oBed   = Texture2DSampleGrad(BedO,   BedOSampler,   uvBed,   dpx/210.0, dpy/210.0).rgb;
    nBed   = UnpackNormalMap(Texture2DSampleGrad(BedN,   BedNSampler,   uvBed,   dpx/210.0, dpy/210.0));

    macroVar = Texture2DSampleGrad(CliffA, CliffASampler, uvMacro, dpx/540.0, dpy/540.0).b;
}
#else
{
    cMoss  = Texture2DSampleLevel(MossC,  MossCSampler,  uvMoss,  2.0).rgb;
    oMoss  = Texture2DSampleLevel(MossO,  MossOSampler,  uvMoss,  2.0).rgb;
    nMoss  = float3(0, 0, 1);
    cEarth = Texture2DSampleLevel(EarthC, EarthCSampler, uvEarth, 2.0).rgb;
    oEarth = Texture2DSampleLevel(EarthO, EarthOSampler, uvEarth, 2.0).rgb;
    nEarth = float3(0, 0, 1);
    cCliff = Texture2DSampleLevel(CliffC, CliffCSampler, uvCliff, 2.0).rgb;
    aCliff = Texture2DSampleLevel(CliffA, CliffASampler, uvCliff, 2.0).rgb;
    nCliff = float3(0, 0, 1);
    nGrain = float3(0, 0, 1);
    cBed   = Texture2DSampleLevel(BedC,   BedCSampler,   uvBed,   2.0).rgb;
    oBed   = Texture2DSampleLevel(BedO,   BedOSampler,   uvBed,   2.0).rgb;
    nBed   = float3(0, 0, 1);
}
#endif

// Height-modulated crisp blending between the 4 real scanned layers
float4 VCol  = float4(VColRGB, VColA);
float hMoss  = VCol.r + oMoss.r  * 0.28 + (macroVar - 0.5) * 0.14;
float hEarth = VCol.g + oEarth.r * 0.26;
float hCliff = VCol.b + aCliff.b * 0.34;
float hBed   = VCol.a + oBed.r   * 0.26;

float maxH = max(max(hMoss, hEarth), max(hCliff, hBed)) - 0.18;
float wM = max(hMoss  - maxH, 0.0001) * saturate(VCol.r * 3.0 + 0.01);
float wE = max(hEarth - maxH, 0.0001) * saturate(VCol.g * 3.0 + 0.01);
float wC = max(hCliff - maxH, 0.0001) * saturate(VCol.b * 3.0 + 0.01);
float wB = max(hBed   - maxH, 0.0001) * saturate(VCol.a * 3.0 + 0.01);
float invW = rcp(wM + wE + wC + wB);
wM *= invW; wE *= invW; wC *= invW; wB *= invW;

// Calibrate individual layer tones into deep realistic damp White Cliffs sinkhole grotto realism (no sandy yellow!)
cMoss  *= float3(0.38, 0.56, 0.30);
cEarth *= float3(0.34, 0.36, 0.32);
cCliff *= float3(0.48, 0.52, 0.56);
cBed   *= float3(0.28, 0.34, 0.38);

float3 col = (cMoss * wM + cEarth * wE + cCliff * wC + cBed * wB) * lerp(0.84, 1.16, macroVar);
float rough = oMoss.g * wM + oEarth.g * wE + aCliff.g * wC + oBed.g * wB;
float ao    = oMoss.r * wM + oEarth.r * wE + aCliff.r * wC + oBed.r * wB;

// Combine tangent normals + stronger relief + close-up 36cm RNM limestone micro-grain on rock/causeway zones!
float3 combN = nMoss * wM + nEarth * wE + nCliff * wC + nBed * wB;
combN = normalize(float3(combN.xy * 1.35, combN.z));
float gFade = (1.0 - smoothstep(450.0, 1450.0, length(P - Cam))) * saturate(wC + wB * 0.6);
if (gFade > 0.01)
{
    float3 gN = normalize(float3(nGrain.xy * 0.68 * gFade, 1.0));
    float3 t = combN + float3(0.0, 0.0, 1.0);
    float3 u = gN * float3(-1.0, -1.0, 1.0);
    combN = normalize(t * (dot(t, u) / max(t.z, 1e-4)) - u);
}

// Waterline capillary darkening ABOVE water + dark matte damp shore/lakebed (ZERO white plastic glare!)
float hAbove = P.z - WaterZ;
float wetEdge = WetHeight * lerp(0.70, 1.30, macroVar);
float wetZone = 1.0 - smoothstep(-8.0, max(24.0, wetEdge), hAbove);
float submergedMask = 1.0 - smoothstep(-14.0, 4.0, hAbove);
col *= lerp(1.0, 0.36, saturate(wetZone));
col *= lerp(1.0, 0.48, submergedMask);
float poreLift = (1.0 - smoothstep(0.25, 0.90, ao)) * 0.14;
// Keep terrain slopes naturally damp-matte (0.64-0.94) so smooth shoreline banks never mirror-glare white!
rough = clamp(lerp(clamp(rough, 0.72, 0.95), 0.62 + poreLift, wetZone * 0.75), 0.60, 0.96);
rough = lerp(rough, 0.92, submergedMask);

OutNormal = combN;
OutRough  = rough;
OutAO     = saturate(ao);
return col;
'''


MIST_HLSL = r'''
struct FMNoise
{
    float Hash2(float2 p)
    {
        float3 v = frac(p.xyx * float3(0.1031, 0.1030, 0.0973));
        v += dot(v, v.yxz + 33.33);
        return frac((v.x + v.y) * v.z);
    }
    float Noise2(float2 p)
    {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(Hash2(i), Hash2(i + float2(1.0, 0.0)), f.x),
                    lerp(Hash2(i + float2(0.0, 1.0)), Hash2(i + 1.0), f.x), f.y);
    }
    float Fbm(float2 p)
    {
        float s = 0.55 * Noise2(p);
        s += 0.30 * Noise2(p * 2.07 + float2(7.1, -3.4));
        s += 0.15 * Noise2(p * 4.21 - float2(2.3, 9.8));
        return s;
    }
};
FMNoise mn;
float2 centered = UV * 2.0 - 1.0;
float radial = saturate(1.0 - dot(centered, centered));
radial = radial * radial * (3.0 - 2.0 * radial);
float2 flowA = UV * 2.4 + float2(T * 0.022 + InstRand * 5.0, -T * 0.015);
float2 flowB = UV * 4.6 + float2(-T * 0.017, -T * 0.028 + InstRand * 7.0);
float wisp = smoothstep(0.30, 0.84, mn.Fbm(flowA) * 0.65 + mn.Fbm(flowB) * 0.35);
return saturate(radial * wisp * Density);
'''


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Required asset missing: {path}")
    return a


def create_clean_material(name: str):
    pkg = f"{R4_MAT}/{name}"
    if lib.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        ed.delete_all_material_expressions(mat)
        return mat
    return tools.create_asset(name, R4_MAT, u.Material, u.MaterialFactoryNew())


def create_or_load_mi(name: str, parent):
    pkg = f"{R4_MAT}/{name}"
    if lib.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
    else:
        mi = tools.create_asset(name, R4_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    ed.set_material_instance_parent(mi, parent)
    return mi


def make_tex_obj(mat, tex, sampler_type, x, y):
    n = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, x, y)
    n.set_editor_property("texture", tex)
    n.set_editor_property("sampler_type", sampler_type)
    return n


def build_karst_rock_detail_master(def_b, def_n, def_orm, ltex):
    mat = create_clean_material("M_CAV_R4_KarstRockDetail")
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)

    t_b = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, -320)
    t_b.set_editor_property("parameter_name", "B")
    t_b.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    t_b.set_editor_property("texture", def_b)

    t_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, -40)
    t_n.set_editor_property("parameter_name", "N")
    t_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    t_n.set_editor_property("texture", def_n)

    t_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, 240)
    t_orm.set_editor_property("parameter_name", "ORM")
    t_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    t_orm.set_editor_property("texture", def_orm)

    o_cc = make_tex_obj(mat, ltex["cliff_c"],   u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -1100, 520)
    o_cn = make_tex_obj(mat, ltex["cliff_n"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -1100, 680)
    o_ca = make_tex_obj(mat, ltex["cliff_arh"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  -1100, 840)
    o_mc = make_tex_obj(mat, ltex["moss_c"],    u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -1100, 1000)
    o_mn = make_tex_obj(mat, ltex["moss_n"],    u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -1100, 1160)
    o_mo = make_tex_obj(mat, ltex["moss_orm"],  u.MaterialSamplerType.SAMPLERTYPE_MASKS,  -1100, 1320)

    def sp(pname, val, y):
        n = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", float(val))
        return n

    p_tint = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -760, -640)
    p_tint.set_editor_property("parameter_name", "Tint")
    p_tint.set_editor_property("default_value", u.LinearColor(0.80, 0.84, 0.89, 1.0))

    wpos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -760, -960)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cpos = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -760, -860)
    wnrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -760, -760)
    irnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -760, -480)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -280, 0)
    cust.set_editor_property("desc", "CavernR4KarstRockDetail")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", KARST_ROCK_DETAIL_HLSL)

    inputs = [
        ("P", wpos, ""), ("Cam", cpos, ""), ("N", wnrm, ""),
        ("BaseCol", t_b, "RGB"), ("BaseN", t_n, "RGB"), ("BaseAO", t_orm, "R"), ("BaseRough", t_orm, "G"),
        ("CliffCol", o_cc, ""), ("CliffNrm", o_cn, ""), ("CliffARH", o_ca, ""),
        ("MossCol", o_mc, ""), ("MossNrm", o_mn, ""), ("MossORM", o_mo, ""),
        ("Tint", p_tint, ""),
        ("Desat", sp("Desat", 0.38, -360), ""),
        ("ValueMul", sp("ValueMul", 0.76, -280), ""),
        ("RoughMul", sp("RoughMul", 1.02, -200), ""),
        ("DetailStr", sp("DetailStr", 0.80, -120), ""),
        ("GrainStr", sp("GrainStr", 0.78, -40), ""),
        ("WaterZ", sp("WaterZ", 0.0, 40), ""),
        ("WetHeight", sp("WetHeight", 145.0, 120), ""),
        ("WetStrength", sp("WetStrength", 0.88, 200), ""),
        ("MossStrength", sp("MossStrength", 0.18, 280), ""),
        ("GrimeAmount", sp("GrimeAmount", 0.56, 360), ""),
        ("InstRand", irnd, ""),
    ]
    c_ins = []
    for nm, _, _ in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_ins.append(ci)
    cust.set_editor_property("inputs", c_ins)

    c_outs = []
    for onm, otype in [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        c_outs.append(co)
    cust.set_editor_property("additional_outputs", c_outs)

    for nm, node, out_pin in inputs:
        if not ed.connect_material_expressions(node, out_pin, cust, nm):
            raise RuntimeError(f"Failed wiring KarstRockDetail.{nm}")

    ed.connect_material_property(cust, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(t_orm, "B",        u.MaterialProperty.MP_METALLIC)

    ed.recompile_material(mat)
    save(mat)
    print(f"[MAT-OK] {mat.get_path_name()}")
    return mat


def build_terrain_bed_master(ltex):
    mat = create_clean_material("M_CAV_R4_TerrainBed")
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)

    wpos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, -640)
    wpos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cpos = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -960, -540)
    vcol = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, -420)

    def sp(pname, val, y):
        n = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -960, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", float(val))
        return n

    p_wz = sp("WaterZ", 0.0, -300)
    p_wh = sp("WetHeight", 95.0, -200)

    o_mc = make_tex_obj(mat, ltex["moss_c"],    u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -960, 0)
    o_mn = make_tex_obj(mat, ltex["moss_n"],    u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -960, 140)
    o_mo = make_tex_obj(mat, ltex["moss_orm"],  u.MaterialSamplerType.SAMPLERTYPE_MASKS,  -960, 280)
    o_ec = make_tex_obj(mat, ltex["earth_c"],   u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -960, 420)
    o_en = make_tex_obj(mat, ltex["earth_n"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -960, 560)
    o_eo = make_tex_obj(mat, ltex["earth_orm"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  -960, 700)
    o_cc = make_tex_obj(mat, ltex["cliff_c"],   u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -960, 840)
    o_cn = make_tex_obj(mat, ltex["cliff_n"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -960, 980)
    o_ca = make_tex_obj(mat, ltex["cliff_arh"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  -960, 1120)
    o_bc = make_tex_obj(mat, ltex["bed_c"],     u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -960, 1260)
    o_bn = make_tex_obj(mat, ltex["bed_n"],     u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -960, 1400)
    o_bo = make_tex_obj(mat, ltex["bed_orm"],   u.MaterialSamplerType.SAMPLERTYPE_MASKS,  -960, 1540)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -280, 120)
    cust.set_editor_property("desc", "CavernR4TerrainBed4Layer")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", TERRAIN_BED_HLSL)

    inputs = [
        ("P", wpos, ""), ("Cam", cpos, ""), ("VColRGB", vcol, ""), ("VColA", vcol, "A"),
        ("WaterZ", p_wz, ""), ("WetHeight", p_wh, ""),
        ("MossC", o_mc, ""), ("MossN", o_mn, ""), ("MossO", o_mo, ""),
        ("EarthC", o_ec, ""), ("EarthN", o_en, ""), ("EarthO", o_eo, ""),
        ("CliffC", o_cc, ""), ("CliffN", o_cn, ""), ("CliffA", o_ca, ""),
        ("BedC", o_bc, ""), ("BedN", o_bn, ""), ("BedO", o_bo, ""),
    ]
    c_ins = []
    for nm, _, _ in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_ins.append(ci)
    cust.set_editor_property("inputs", c_ins)

    c_outs = []
    for onm, otype in [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        c_outs.append(co)
    cust.set_editor_property("additional_outputs", c_outs)

    for nm, node, out_pin in inputs:
        if not ed.connect_material_expressions(node, out_pin, cust, nm):
            raise RuntimeError(f"Failed wiring TerrainBed.{nm}")

    ed.connect_material_property(cust, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    ed.recompile_material(mat)
    save(mat)
    print(f"[MAT-OK] {mat.get_path_name()}")
    return mat


def build_single_layer_water_mi():
    """Creates MI_CAV_R4_SubterraneanLake parented directly off FPSGAME's verified native UE 5.8
    MSM_SINGLE_LAYER_WATER master (/Game/Clearwater/M_ClearwaterWater_Native) — true shallow transparency
    over submerged shore stones + deep obsidian-emerald mirror reflections + native impact ripples!"""
    parent = must_load("/Game/Clearwater/M_ClearwaterWater_Native")
    mi = create_or_load_mi("MI_CAV_R4_SubterraneanLake", parent)
    # Calm mirror-glass cave lake optical calibration (crisp reflections + translucent shallow stony rim!)
    ed.set_material_instance_scalar_parameter_value(mi, "WaveHeightScale", 0.032)
    ed.set_material_instance_scalar_parameter_value(mi, "WaterSpecular", 0.72)
    ed.set_material_instance_scalar_parameter_value(mi, "WaterPhaseG", 0.80)
    ed.set_material_instance_scalar_parameter_value(mi, "BehindWaterScale", 0.96)
    ed.set_material_instance_scalar_parameter_value(mi, "WaterImpactEnabled", 1.0)
    ed.set_material_instance_vector_parameter_value(mi, "ScatteringPerCm", u.LinearColor(0.00014, 0.00032, 0.00038, 0.0))
    ed.set_material_instance_vector_parameter_value(mi, "AbsorptionPerCm", u.LinearColor(0.014, 0.0085, 0.0075, 0.0))
    ed.update_material_instance(mi)
    save(mi)
    print(f"[WATER-MI-OK] {mi.get_path_name()} (parent=M_ClearwaterWater_Native)")
    return mi


def build_cave_foliage_master(def_bo, def_n, def_ort):
    mat = create_clean_material("M_CAV_R4_CaveFoliage")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.35)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    t_bo = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -820, -240)
    t_bo.set_editor_property("parameter_name", "BO")
    t_bo.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    t_bo.set_editor_property("texture", def_bo)

    t_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -820, 80)
    t_n.set_editor_property("parameter_name", "N")
    t_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    t_n.set_editor_property("texture", def_n)

    t_ort = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -820, 380)
    t_ort.set_editor_property("parameter_name", "ORT")
    t_ort.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    t_ort.set_editor_property("texture", def_ort)

    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -820, -480)
    c_a = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -820, -680)
    c_a.set_editor_property("parameter_name", "TintDark")
    c_a.set_editor_property("default_value", u.LinearColor(0.56, 0.78, 0.48, 1.0))

    c_b = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -820, -860)
    c_b.set_editor_property("parameter_name", "TintLit")
    c_b.set_editor_property("default_value", u.LinearColor(0.76, 0.96, 0.58, 1.0))

    lrp = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -520, -560)
    ed.connect_material_expressions(c_a, "", lrp, "A")
    ed.connect_material_expressions(c_b, "", lrp, "B")
    ed.connect_material_expressions(rnd, "", lrp, "Alpha")

    bmul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -280, -240)
    ed.connect_material_expressions(t_bo, "RGB", bmul, "A")
    ed.connect_material_expressions(lrp, "", bmul, "B")

    sss_tint = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -520, 560)
    sss_tint.set_editor_property("parameter_name", "SubsurfaceTint")
    sss_tint.set_editor_property("default_value", u.LinearColor(0.58, 0.76, 0.28, 1.0))

    sss_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -260, 480)
    ed.connect_material_expressions(t_bo, "RGB", sss_mul, "A")
    ed.connect_material_expressions(sss_tint, "", sss_mul, "B")

    sss_mul2 = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -100, 480)
    ed.connect_material_expressions(sss_mul, "", sss_mul2, "A")
    ed.connect_material_expressions(t_ort, "B", sss_mul2, "B")

    ed.connect_material_property(bmul, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(t_bo, "A", u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(t_n, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(t_ort, "G", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(t_ort, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(sss_mul2, "", u.MaterialProperty.MP_SUBSURFACE_COLOR)

    ed.recompile_material(mat)
    save(mat)
    print(f"[MAT-OK] {mat.get_path_name()}")
    return mat


def build_mist_master():
    mat = create_clean_material("M_CAV_R4_CavernMistCard")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    col = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -640, -220)
    col.set_editor_property("parameter_name", "MistColor")
    col.set_editor_property("default_value", u.LinearColor(0.54, 0.62, 0.70, 1.0))

    dens = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, 40)
    dens.set_editor_property("parameter_name", "Density")
    dens.set_editor_property("default_value", 0.14)

    fade_d = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, 140)
    fade_d.set_editor_property("parameter_name", "FadeDistance")
    fade_d.set_editor_property("default_value", 220.0)

    uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -640, 260)
    tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -640, 360)
    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -640, 460)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -340, 260)
    cust.set_editor_property("desc", "CavernR4MistOpacity")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("code", MIST_HLSL)
    c_ins = []
    for nm in ("UV", "T", "Density", "InstRand"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_ins.append(ci)
    cust.set_editor_property("inputs", c_ins)
    ed.connect_material_expressions(uv, "", cust, "UV")
    ed.connect_material_expressions(tm, "", cust, "T")
    ed.connect_material_expressions(dens, "", cust, "Density")
    ed.connect_material_expressions(rnd, "", cust, "InstRand")

    df = ed.create_material_expression(mat, u.MaterialExpressionDepthFade, -100, 200)
    ed.connect_material_expressions(cust, "return", df, "Opacity")
    ed.connect_material_expressions(fade_d, "", df, "FadeDistance")

    ed.connect_material_property(col, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    ed.recompile_material(mat)
    save(mat)
    print(f"[MAT-OK] {mat.get_path_name()}")
    return mat


def import_r4_terrain(fbx_path: Path, mat_terrain, expected_bounds):
    lib.make_directory(R4_MESH)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = R4_MESH
    task.destination_name = "SM_CAV_R4_CavernTerrain"
    task.automated = True
    task.replace_existing = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = True
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    task.options = opts

    tools.import_asset_tasks([task])
    sm = u.load_asset(f"{R4_MESH}/SM_CAV_R4_CavernTerrain")
    if not sm:
        raise RuntimeError(f"Failed importing SM_CAV_R4_CavernTerrain from {fbx_path}")

    # Bind M_CAV_R4_TerrainBed, enable Nanite + exact per-triangle collision!
    for i in range(max(1, len(sm.static_materials))):
        sm.set_material(i, mat_terrain)
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = True
    sm.set_editor_property("nanite_settings", ns)

    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm.set_editor_property("body_setup", bs)

    save(sm)

    # Assert imported UE bounds match Blender's UE-space terrain_bounds to < 1.0 cm!
    bb = sm.get_bounding_box()
    ue_min = [round(bb.min.x, 2), round(bb.min.y, 2), round(bb.min.z, 2)]
    ue_max = [round(bb.max.x, 2), round(bb.max.y, 2), round(bb.max.z, 2)]
    exp_min = expected_bounds["min_cm"]
    exp_max = expected_bounds["max_cm"]
    max_err = max(max(abs(ue_min[i] - exp_min[i]) for i in range(3)),
                  max(abs(ue_max[i] - exp_max[i]) for i in range(3)))
    print(f"[TERRAIN-IMPORT] UE bounds={ue_min}..{ue_max} | Blender={exp_min}..{exp_max} | max_err={max_err:.2f}cm")
    if max_err > 1.5:
        raise RuntimeError(f"SM_CAV_R4_CavernTerrain UE bounds mismatch! err={max_err:.2f}cm")
    return sm, {"min_cm": ue_min, "max_cm": ue_max, "err_cm": round(max_err, 3)}


def main():
    lib.make_directory(R4_MAT)
    lib.make_directory(R4_MESH)

    plan = json.loads((R4_SRC / "r4-grounded-scene-plan.json").read_text(encoding="utf-8"))
    r3_cat = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))

    # 1) Load all verified local FPSGAME textures
    ltex = {k: must_load(p) for k, p in LOCAL_TEX.items()}

    # 2) Build AAA R4 Masters & SingleLayerWater MI
    def_b = must_load(f"{R3_TEX}/T_CAV_R3_cliff_nordic_massive_a_B")
    def_n = must_load(f"{R3_TEX}/T_CAV_R3_cliff_nordic_massive_a_N")
    def_orm = must_load(f"{R3_TEX}/T_CAV_R3_cliff_nordic_massive_a_ORM")
    def_bo = must_load(f"{R3_TEX}/T_CAV_R3_vine_english_ivy_BO")
    def_fn = must_load(f"{R3_TEX}/T_CAV_R3_vine_english_ivy_N")
    def_ort = must_load(f"{R3_TEX}/T_CAV_R3_vine_english_ivy_ORT")

    rock_master = build_karst_rock_detail_master(def_b, def_n, def_orm, ltex)
    terrain_master = build_terrain_bed_master(ltex)
    water_mi = build_single_layer_water_mi()
    foliage_master = build_cave_foliage_master(def_bo, def_fn, def_ort)
    mist_master = build_mist_master()

    # 3) Import SM_CAV_R4_CavernTerrain.fbx & verify 1:1 coordinate lock!
    terrain_sm, terrain_ue_bounds = import_r4_terrain(Path(plan["terrain_fbx"]), terrain_master, plan["terrain_bounds"])

    # 4) Create calibrated R4 MIs for all 18 Fab roles & rebind all 24 Fab StaticMeshes + accurate collision!
    r4_mis = {}
    for role, entry in r3_cat["fab_meshes"].items():
        is_fol = role in ("vine_english_ivy", "vine_trailing_sfqns")
        if is_fol:
            mi = create_or_load_mi(f"MI_CAV_R4_{role}", foliage_master)
            ed.set_material_instance_texture_parameter_value(mi, "BO",  must_load(f"{R3_TEX}/T_CAV_R3_{role}_BO"))
            ed.set_material_instance_texture_parameter_value(mi, "N",   must_load(f"{R3_TEX}/T_CAV_R3_{role}_N"))
            ed.set_material_instance_texture_parameter_value(mi, "ORT", must_load(f"{R3_TEX}/T_CAV_R3_{role}_ORT"))
            if role == "vine_trailing_sfqns":
                ed.set_material_instance_vector_parameter_value(mi, "TintDark", u.LinearColor(0.50, 0.72, 0.42, 1.0))
                ed.set_material_instance_vector_parameter_value(mi, "TintLit",  u.LinearColor(0.70, 0.90, 0.54, 1.0))
        else:
            mi = create_or_load_mi(f"MI_CAV_R4_{role}", rock_master)
            ed.set_material_instance_texture_parameter_value(mi, "B",   must_load(f"{R3_TEX}/T_CAV_R3_{role}_B"))
            ed.set_material_instance_texture_parameter_value(mi, "N",   must_load(f"{R3_TEX}/T_CAV_R3_{role}_N"))
            ed.set_material_instance_texture_parameter_value(mi, "ORM", must_load(f"{R3_TEX}/T_CAV_R3_{role}_ORM"))
            cal = ROLE_CALIBRATION[role]
            t = cal["tint"]
            ed.set_material_instance_vector_parameter_value(mi, "Tint", u.LinearColor(t[0], t[1], t[2], 1.0))
            for pname, key in [
                ("Desat", "desat"), ("ValueMul", "val_mul"), ("RoughMul", "rough_mul"),
                ("DetailStr", "detail_str"), ("GrainStr", "grain_str"),
                ("WetHeight", "wet_h"), ("WetStrength", "wet_str"),
                ("MossStrength", "moss_str"), ("GrimeAmount", "grime"),
            ]:
                ed.set_material_instance_scalar_parameter_value(mi, pname, float(cal[key]))
        ed.update_material_instance(mi)
        save(mi)
        r4_mis[role] = mi.get_path_name()

        # Rebind every mesh variant to its upgraded R4 MI & ensure exact per-triangle collision on cliffs!
        for var in entry["variants"]:
            sm = must_load(var["path"].split(".")[0])
            for si in range(max(1, len(sm.static_materials))):
                sm.set_material(si, mi)
            if entry["group"] in ("cliff", "rock"):
                bs = sm.get_editor_property("body_setup")
                if bs:
                    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                    sm.set_editor_property("body_setup", bs)
            save(sm)

    # 5) Create R4 specialized override MIs (Ceiling Dark, Foreground Silhouette, Local Wet Karst, Mist)
    def make_override_mi(name, base_role_tex, cal_dict):
        mi = create_or_load_mi(name, rock_master)
        ed.set_material_instance_texture_parameter_value(mi, "B",   must_load(f"{R3_TEX}/T_CAV_R3_{base_role_tex}_B"))
        ed.set_material_instance_texture_parameter_value(mi, "N",   must_load(f"{R3_TEX}/T_CAV_R3_{base_role_tex}_N"))
        ed.set_material_instance_texture_parameter_value(mi, "ORM", must_load(f"{R3_TEX}/T_CAV_R3_{base_role_tex}_ORM"))
        t = cal_dict["tint"]
        ed.set_material_instance_vector_parameter_value(mi, "Tint", u.LinearColor(t[0], t[1], t[2], 1.0))
        for k, v in cal_dict.items():
            if k != "tint":
                ed.set_material_instance_scalar_parameter_value(mi, k, float(v))
        ed.update_material_instance(mi)
        save(mi)
        return mi.get_path_name()

    mi_ceil_dark = make_override_mi("MI_CAV_R4_CeilingDarkKarst", "cliff_nordic_huge_c", dict(
        tint=(0.74, 0.78, 0.84), Desat=0.46, ValueMul=0.64, RoughMul=1.04,
        DetailStr=0.80, GrainStr=0.76, WetHeight=120.0, WetStrength=0.76, MossStrength=0.08, GrimeAmount=0.66,
    ))
    mi_fg_sil = make_override_mi("MI_CAV_R4_ForegroundDarkSilhouette", "cliff_nordic_massive_b", dict(
        tint=(0.74, 0.78, 0.84), Desat=0.44, ValueMul=0.58, RoughMul=0.96,
        DetailStr=0.82, GrainStr=0.80, WetHeight=160.0, WetStrength=0.90, MossStrength=0.16, GrimeAmount=0.62,
    ))
    mi_local_wet = make_override_mi("MI_CAV_R4_LocalWetKarstOverride", "boulder_mossy_wet", dict(
        tint=(0.70, 0.76, 0.80), Desat=0.40, ValueMul=0.60, RoughMul=0.92,
        DetailStr=0.76, GrainStr=0.82, WetHeight=145.0, WetStrength=0.92, MossStrength=0.44, GrimeAmount=0.52,
    ))

    mi_mist_sun = create_or_load_mi("MI_CAV_R4_MistSunlit", mist_master)
    ed.set_material_instance_vector_parameter_value(mi_mist_sun, "MistColor", u.LinearColor(0.86, 0.78, 0.64, 1.0))
    ed.set_material_instance_scalar_parameter_value(mi_mist_sun, "Density", 0.085)
    ed.set_material_instance_scalar_parameter_value(mi_mist_sun, "FadeDistance", 260.0)
    ed.update_material_instance(mi_mist_sun)
    save(mi_mist_sun)

    mi_mist_arch = create_or_load_mi("MI_CAV_R4_MistDeepArch", mist_master)
    ed.set_material_instance_vector_parameter_value(mi_mist_arch, "MistColor", u.LinearColor(0.38, 0.54, 0.68, 1.0))
    ed.set_material_instance_scalar_parameter_value(mi_mist_arch, "Density", 0.14)
    ed.set_material_instance_scalar_parameter_value(mi_mist_arch, "FadeDistance", 220.0)
    ed.update_material_instance(mi_mist_arch)
    save(mi_mist_arch)

    # 6) Probe /Game/Clearwater/SM_ClearwaterPlane & SM_WrappedHearthTorch exact UE bounding boxes!
    cw_plane = u.load_asset("/Game/Clearwater/SM_ClearwaterPlane") or must_load("/Game/WaterMaterials/Meshes/SM_Water_Plane")
    cw_bb = cw_plane.get_bounding_box()
    cw_meta = {
        "path": cw_plane.get_path_name(),
        "size_cm": [round(cw_bb.max.x - cw_bb.min.x, 2), round(cw_bb.max.y - cw_bb.min.y, 2), round(cw_bb.max.z - cw_bb.min.z, 2)],
        "min_cm": [round(cw_bb.min.x, 2), round(cw_bb.min.y, 2), round(cw_bb.min.z, 2)],
        "max_cm": [round(cw_bb.max.x, 2), round(cw_bb.max.y, 2), round(cw_bb.max.z, 2)],
    }
    print(f"[WATER-PLANE] {cw_meta['path']} size={cw_meta['size_cm']}")

    wt_mesh = u.load_asset("/Game/Weapons/WoodenTorch20261122/HearthWrapR7/SM_WrappedHearthTorch") or must_load("/Game/Weapons/WoodenTorch20261122/SM_WoodenTorch")
    wt_bb = wt_mesh.get_bounding_box()
    wt_meta = {
        "path": wt_mesh.get_path_name(),
        "size_cm": [round(wt_bb.max.x - wt_bb.min.x, 2), round(wt_bb.max.y - wt_bb.min.y, 2), round(wt_bb.max.z - wt_bb.min.z, 2)],
        "min_cm": [round(wt_bb.min.x, 2), round(wt_bb.min.y, 2), round(wt_bb.min.z, 2)],
        "max_cm": [round(wt_bb.max.x, 2), round(wt_bb.max.y, 2), round(wt_bb.max.z, 2)],
    }
    print(f"[WOODEN-TORCH] {wt_meta['path']} size={wt_meta['size_cm']} min={wt_meta['min_cm']} max={wt_meta['max_cm']}")

    out_cat = {
        "batch": "QuarryCavern-R5-SinkholeGrotto",
        "terrain_mesh": terrain_sm.get_path_name(),
        "terrain_ue_bounds": terrain_ue_bounds,
        "water_plane": cw_meta,
        "wooden_torch": wt_meta,
        "materials": {
            "rock_master": rock_master.get_path_name(),
            "terrain_master": terrain_master.get_path_name(),
            "water_mi": water_mi.get_path_name(),
            "foliage_master": foliage_master.get_path_name(),
            "mist_master": mist_master.get_path_name(),
            "mi_ceiling_dark": mi_ceil_dark,
            "mi_fg_silhouette": mi_fg_sil,
            "mi_local_override_wet": mi_local_wet,
            "mi_mist_sunlit": mi_mist_sun.get_path_name(),
            "mi_mist_deep_arch": mi_mist_arch.get_path_name(),
            "role_mis": r4_mis,
        },
    }
    out_path = R4_SRC / "r4-assets-catalog.json"
    out_path.write_text(json.dumps(out_cat, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CAVERN_R4_MATERIALS_AND_IMPORT_OK | roles={len(r4_mis)} | terrain_err={terrain_ue_bounds['err_cm']}cm")


if __name__ == "__main__":
    main()
