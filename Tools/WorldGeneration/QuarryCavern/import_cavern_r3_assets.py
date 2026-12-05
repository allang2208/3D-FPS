"""UE 5.8 Headless Import, Secondary Material Authoring & Real Bounds Probe for Quarry Cavern R3
(Magnet VFX Cave Design Language Replication - Scene 1: White Cliffs Sinkhole Grotto).

Creates under /Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/:
  Materials/
    - M_CAV_R3_UnifiedCaveRock     (Nanite + ISM, world-space waterline wetness, upward moss, karst strata, tone balance)
    - M_CAV_R3_SubterraneanWater   (Dark mirror cavern pool with dual-layer scrolling capillary ripples)
    - M_CAV_R3_CaveFoliage         (TwoSidedFoliage masked, backlit golden-green SSS, muted temperate realism)
    - M_CAV_R3_CavernMistCard      (Procedural zero-texture soft DepthFade drifting cavern mist)
    - MI_CAV_R3_<role>             (Per-asset secondary-calibrated Material Instances + dark/mossy variants)
  Textures/                        (Bounded 2K/1K BC/N/ORM/BO/ORT)
  Meshes/                          (24 clean Quixel 3D static meshes with Nanite / LODs & accurate collision)

Exports exact UE bounding boxes for ALL imported Fab meshes + ALL reused local FPSGAME library meshes to:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy/r3-mesh-bounds-catalog.json
"""
import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
BASE_PKG = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto"
TEX_PKG = f"{BASE_PKG}/Textures"
MAT_PKG = f"{BASE_PKG}/Materials"
MESH_PKG = f"{BASE_PKG}/Meshes"

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

# Secondary-development per-role tone & weathering calibration (unifies all Quixel scans into
# FPSGAME's desaturated White Cliffs limestone & damp dark subterranean karst aesthetic!)
ROLE_CALIBRATION = {
    "cliff_nordic_massive_a": dict(
        tint=(0.76, 0.80, 0.88), desat=0.42, val_mul=0.72, rough_mul=1.04,
        wet_h=150.0, wet_str=0.88, moss_str=0.14, dust_str=0.14, grime=0.62,
    ),
    "cliff_nordic_massive_b": dict(
        tint=(0.74, 0.78, 0.86), desat=0.44, val_mul=0.68, rough_mul=1.05,
        wet_h=150.0, wet_str=0.88, moss_str=0.12, dust_str=0.12, grime=0.66,
    ),
    "cliff_nordic_huge_c": dict(
        tint=(0.70, 0.74, 0.82), desat=0.46, val_mul=0.62, rough_mul=1.06,
        wet_h=140.0, wet_str=0.85, moss_str=0.10, dust_str=0.10, grime=0.70,
    ),
    "cliff_forest_large": dict(
        tint=(0.78, 0.82, 0.86), desat=0.38, val_mul=0.74, rough_mul=1.02,
        wet_h=155.0, wet_str=0.86, moss_str=0.28, dust_str=0.10, grime=0.58,
    ),
    "cliff_quarry_strata": dict(
        # Neutralize raw reddish-warm quarry scan into cool-neutral White Cliffs limestone
        tint=(0.86, 0.96, 1.06), desat=0.52, val_mul=0.92, rough_mul=1.02,
        wet_h=145.0, wet_str=0.84, moss_str=0.10, dust_str=0.20, grime=0.56,
    ),
    "cliff_sharp_overhang": dict(
        tint=(0.68, 0.72, 0.80), desat=0.48, val_mul=0.58, rough_mul=1.06,
        wet_h=140.0, wet_str=0.85, moss_str=0.08, dust_str=0.08, grime=0.74,
    ),
    "island_rock_formation": dict(
        # Hero central island terrace: rich damp mossy upper crust + glossy wet dark base
        tint=(0.74, 0.80, 0.86), desat=0.40, val_mul=0.72, rough_mul=0.98,
        wet_h=145.0, wet_str=0.92, moss_str=0.62, dust_str=0.08, grime=0.52,
    ),
    "rock_wall_mossy": dict(
        tint=(0.78, 0.84, 0.84), desat=0.32, val_mul=0.78, rough_mul=0.98,
        wet_h=145.0, wet_str=0.90, moss_str=0.46, dust_str=0.08, grime=0.54,
    ),
    "boulder_mossy_wet": dict(
        tint=(0.76, 0.82, 0.84), desat=0.34, val_mul=0.76, rough_mul=0.94,
        wet_h=155.0, wet_str=0.94, moss_str=0.54, dust_str=0.06, grime=0.50,
    ),
    "stairs_castle_mossy": dict(
        # Weathered ancient medieval limestone steps ascending central island
        tint=(0.80, 0.84, 0.88), desat=0.42, val_mul=0.76, rough_mul=1.02,
        wet_h=115.0, wet_str=0.86, moss_str=0.44, dust_str=0.12, grime=0.56,
    ),
    "stairs_ruin_steps": dict(
        tint=(0.86, 0.90, 0.96), desat=0.44, val_mul=0.88, rough_mul=1.02,
        wet_h=110.0, wet_str=0.84, moss_str=0.34, dust_str=0.14, grime=0.54,
    ),
    "stone_sanctuary_ruin": dict(
        tint=(0.84, 0.88, 0.94), desat=0.42, val_mul=0.86, rough_mul=1.04,
        wet_h=105.0, wet_str=0.78, moss_str=0.42, dust_str=0.10, grime=0.58,
    ),
    "stone_wall_medieval": dict(
        tint=(0.80, 0.83, 0.88), desat=0.44, val_mul=0.76, rough_mul=1.04,
        wet_h=130.0, wet_str=0.86, moss_str=0.36, dust_str=0.12, grime=0.60,
    ),
    "moss_icelandic_cluster": dict(
        # Shift dry yellow-olive raw moss to damp temperate cave-oasis moss
        tint=(0.68, 0.92, 0.62), desat=0.18, val_mul=0.72, rough_mul=1.08,
        wet_h=95.0, wet_str=0.65, moss_str=0.35, dust_str=0.02, grime=0.30,
    ),
    "mushroom_scatter_rlms3": dict(
        # Tone down bright orange-brown bolete caps to natural damp forest-cave tones
        tint=(0.64, 0.68, 0.66), desat=0.38, val_mul=0.62, rough_mul=0.92,
        wet_h=60.0, wet_str=0.55, moss_str=0.05, dust_str=0.02, grime=0.35,
    ),
    "lamp_medieval_iron": dict(
        tint=(0.76, 0.78, 0.82), desat=0.45, val_mul=0.78, rough_mul=0.85,
        wet_h=0.0, wet_str=0.0, moss_str=0.0, dust_str=0.04, grime=0.45,
    ),
}

# Reused local FPSGAME assets to measure for mathematically grounded placement in Scene 1
LOCAL_LIBRARY_ASSETS = {
    # Hero tree & shrubs (exact Magnet VFX species!)
    "local_tree_hornbeam_04":  "/Game/EuropeanHornbeam/Geometry/SimpleWind/SM_EuropeanHornbeam_Forest_04",
    "local_tree_hornbeam_05":  "/Game/EuropeanHornbeam/Geometry/SimpleWind/SM_EuropeanHornbeam_Forest_05",
    "local_shrub_hazel_01":    "/Game/CommonHazel/Geometry/SimpleWind/SM_CommonHazel_Forest_01",
    "local_shrub_hazel_02":    "/Game/CommonHazel/Geometry/SimpleWind/SM_CommonHazel_Forest_02",
    # Local scanned rocks, boulders, pebbles & quarry limestone fractures
    "local_river_boulder_a":   "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2",
    "local_river_boulder_b":   "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2",
    "local_river_cobble_a":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2",
    "local_river_cobble_b":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2",
    "local_river_pebble_0":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_000",
    "local_river_pebble_1":    "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_001",
    "local_shore_nordic":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/shore_boulder_nordic/venjcjyqx_tier_2/StaticMeshes/venjcjyqx_tier_2",
    "local_shore_shelf":       "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/shore_rock_shelf/wepoefs_tier_2/StaticMeshes/wepoefs_tier_2",
    "local_quarry_rocks":      "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rocks_ubqwdheda/ubqwdheda_tier_2/StaticMeshes/SM_ubqwdheda_tier_2",
    "local_quarry_rubble":     "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rubble_ubxbejwda/ubxbejwda_tier_2/StaticMeshes/SM_ubxbejwda_tier_2",
    "local_quarry_slab_a":     "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_a_ub3rcjzda/ub3rcjzda_tier_2/StaticMeshes/SM_ub3rcjzda_tier_2",
    "local_quarry_slab_b":     "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_b_ubvtce1da/ubvtce1da_tier_2/StaticMeshes/SM_ubvtce1da_tier_2",
    "local_quarry_step":       "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_stone_step_xjvkccl/SM_xjvkccl_tier_2/StaticMeshes/SM_SM_xjvkccl_tier_2",
    "local_wc_shelf":          "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryBeddedShelf",
    "local_wc_wedge":          "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryFallenWedge",
    "local_wc_spur":           "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarrySplitSpur",
    "local_aus_cliff_l_a":     "/Game/RuralAustralia/StaticMeshes/Rocks/Cliff_L_01/SM_Cliff_L_01_A",
    "local_aus_cliff_m_a":     "/Game/RuralAustralia/StaticMeshes/Rocks/Cliff_M_01/SM_Cliff_M_01_A",
    # Local understory ferns, reeds, grass & deadwood
    "local_fern_a":            "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA",
    "local_fern_b":            "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarB",
    "local_fern_c":            "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarC",
    "local_swamp_grass_a":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_swamp_grass/tefocd1r_tier_2/StaticMeshes/SM_tefocd1r_VarA",
    "local_swamp_grass_b":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_swamp_grass/tefocd1r_tier_2/StaticMeshes/SM_tefocd1r_VarB",
    "local_sedge_a":           "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_sword_sedge/ueyoebmia_tier_2/StaticMeshes/SM_ueyoebmia_VarA",
    "local_tall_grass_a":      "/Game/ForestPathStudy/VillageRegion/Plains/Grass/plains_tall_grass_a/rbEkI_tier_2/StaticMeshes/SM_rbEkI_VarA",
    "local_driftwood_a":       "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_a/SM_xlkoadp_tier_2/StaticMeshes/SM_xlkoadp_tier_2",
    "local_driftwood_b":       "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_b/SM_xlnndfv_tier_2/StaticMeshes/SM_xlnndfv_tier_2",
    "local_mossy_log":         "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/log/ti2fbajfa/ti2fbajfa_tier_2/StaticMeshes/ti2fbajfa_tier_2",
    # Local torches, braziers, quarry props, water plane & entrance adit
    "local_bronze_torch":      "/Game/Props/RomanColumn20260915/SM_BronzeTorch",
    "local_brazier_stand":     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Meshes/SM_CAV_BrazierStand",
    "local_mine_cart":         "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Meshes/SM_CAV_MineCart",
    "local_barrel":            "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel",
    "local_crate_a":           "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA",
    "local_crate_b":           "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/ukqoeiwbw_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateB",
    "local_sack":              "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute",
    "local_rope":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_rope_coil_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
    "local_bucket":            "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2",
    "local_shovel":            "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2",
    "local_pulley":            "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_double_pulley_vcejeaq/vcejeaq_tier_2/StaticMeshes/SM_vcejeaq_tier_2",
    "local_plank_00":          "/Game/UnrealNormandy/StaticMeshes/SM_HW_Plank_00A",
    "local_plank_01":          "/Game/UnrealNormandy/StaticMeshes/SM_HW_Plank_01A",
    "local_timber_skidway":    "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_TimberSkidway",
    "local_ashlar_a":          "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_AshlarStackA",
    "local_water_plane":       "/Game/WaterMaterials/Meshes/SM_Water_Plane",
    "local_engine_plane":      "/Engine/BasicShapes/Plane",
    "local_engine_cube":       "/Engine/BasicShapes/Cube",
}


UNIFIED_ROCK_HLSL = r'''
struct FKarstNoise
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
    float Fbm2(float2 p)
    {
        float a = 0.54 * Noise2(p);
        a += 0.28 * Noise2(p * 2.11 + float2(13.7, -5.3));
        a += 0.18 * Noise2(p * 4.37 - float2(6.9, 17.1));
        return a;
    }
};

FKarstNoise kn;
float3 wp = P * 0.01;
float3 nrm = normalize(N + float3(0.0, 0.0, 1e-4));

// World-space macro karst strata, vertical water seepage streaks & micro grain
float strata = kn.Fbm2(float2(wp.x * 0.13 + wp.y * 0.11, wp.z * 0.42));
float macro = kn.Fbm2(wp.xy * 0.19 + float2(wp.z * 0.12, -wp.z * 0.09));
float streak = kn.Fbm2(float2(wp.x * 0.95 - wp.y * 0.88, wp.z * 0.13));
float micro = kn.Fbm2(wp.xy * 2.3 + wp.z * 1.9 + float2(3.1, -4.7));

// 1) Unified White Cliffs Limestone & Subterranean Karst Tone Calibration
float3 col = BaseCol;
float luma = dot(col, float3(0.299, 0.587, 0.114));
col = lerp(col, luma.xxx * float3(0.99, 1.00, 1.02), saturate(Desat));
col *= Tint.rgb * ValueMul;

// Per-instance subtle natural stone variation (prevents copy-paste look across overlapping cliffs)
float instShift = lerp(0.86, 1.12, saturate(InstRand));
float3 instHue = lerp(float3(0.95, 0.98, 1.03), float3(1.04, 1.01, 0.96), saturate(InstRand));
col *= instShift * instHue;
col *= lerp(0.82, 1.18, strata * 0.58 + macro * 0.42);

float upFace = smoothstep(0.46, 0.86, nrm.z);
float vertWall = 1.0 - abs(nrm.z);

// 2) Damp Karst Moss on upward sunlit/humid ledges (realistic muted dark forest olive)
float mossNoise = smoothstep(0.32, 0.72, macro * 0.65 + micro * 0.35);
float aboveWater = smoothstep(10.0, 65.0, P.z - WaterZ);
float mossMask = saturate(upFace * mossNoise * aboveWater * MossStrength);
float3 mossCol = float3(0.055, 0.088, 0.036) * lerp(0.75, 1.28, micro);
col = lerp(col, mossCol, mossMask * 0.84);

// 3) Settled pale White Cliffs limestone dust on dry high ledges
float dryHigh = smoothstep(160.0, 420.0, P.z - WaterZ);
float dustMask = saturate(upFace * dryHigh * (0.4 + 0.6 * micro) * DustStrength * (1.0 - mossMask));
col = lerp(col, float3(0.26, 0.25, 0.23) * lerp(0.88, 1.12, macro), dustMask * 0.45);

// 4) Deep crevice soot & vertical groundwater drip streaks
float drip = smoothstep(0.45, 0.82, streak) * vertWall;
float grimeMask = saturate((drip * 0.58 + (1.0 - BaseAO) * 0.75) * GrimeAmount);
col = lerp(col, col * 0.34 + float3(0.015, 0.016, 0.018), grimeMask * 0.72);

// 5) World-space Waterline Capillary Wetness Band (Magnet VFX wet dark reflective cave shore!)
float hAbove = P.z - WaterZ;
float wetEdge = WetHeight * lerp(0.68, 1.32, macro * 0.6 + streak * 0.4);
float wetBand = 1.0 - smoothstep(-18.0, max(25.0, wetEdge), hAbove);
float wetMask = saturate((wetBand + drip * 0.35 * (1.0 - smoothstep(120.0, 520.0, hAbove))) * WetStrength);
col *= lerp(1.0, 0.44, wetMask);

// Roughness & AO calibration (glossy dark wet shore catching orange torches & skylight!)
float rough = clamp(BaseRough * RoughMul + grimeMask * 0.06 + dustMask * 0.10 + mossMask * 0.14 + (micro - 0.5) * 0.08, 0.24, 0.96);
rough = lerp(rough, lerp(0.12, 0.28, micro), wetMask * 0.90);
float ao = saturate(BaseAO * lerp(1.0, 0.48, saturate(grimeMask * 0.70 + wetMask * 0.25)));

OutRough = rough;
OutAO = ao;
return col;
'''


WATER_HLSL = r'''
struct FWNoise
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
};

FWNoise wn;
float2 uv1 = P.xy * 0.0085 + float2(T * 0.035, T * 0.022);
float2 uv2 = P.xy * 0.0195 + float2(-T * 0.028, T * 0.041);
float2 uv3 = P.xy * 0.0480 + float2(T * 0.055, -T * 0.048);

float eps = 0.04;
float h0 = wn.Noise2(uv1) * 0.52 + wn.Noise2(uv2) * 0.32 + wn.Noise2(uv3) * 0.16;
float hx = wn.Noise2(uv1 + float2(eps, 0)) * 0.52 + wn.Noise2(uv2 + float2(eps, 0)) * 0.32 + wn.Noise2(uv3 + float2(eps, 0)) * 0.16;
float hy = wn.Noise2(uv1 + float2(0, eps)) * 0.52 + wn.Noise2(uv2 + float2(0, eps)) * 0.32 + wn.Noise2(uv3 + float2(0, eps)) * 0.16;

float2 grad = float2(hx - h0, hy - h0) * (RippleStrength / eps);
return normalize(float3(-grad.x, -grad.y, 1.0));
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

float2 flowA = UV * 2.4 + float2(T * 0.025 + InstRand * 5.0, -T * 0.018);
float2 flowB = UV * 4.6 + float2(-T * 0.019, -T * 0.032 + InstRand * 7.0);
float n = mn.Fbm(flowA) * 0.65 + mn.Fbm(flowB) * 0.35;
float wisp = smoothstep(0.28, 0.82, n);
return saturate(radial * wisp * Density);
'''


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")


def import_tex(src_file: Path, name: str, comp: str, srgb: bool, max_size: int):
    pkg = f"{TEX_PKG}/{name}"
    if lib.does_asset_exist(pkg):
        tex = u.load_asset(pkg)
    else:
        task = u.AssetImportTask()
        task.filename = str(src_file)
        task.destination_path = TEX_PKG
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = True
        tools.import_asset_tasks([task])
        if not task.imported_object_paths:
            raise RuntimeError(f"Texture import failed: {src_file}")
        tex = u.load_asset(str(task.imported_object_paths[0]))
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, "TC_" + comp))
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if comp == "DEFAULT" and "_BO" in name:
        tex.set_editor_property("compression_no_alpha", False)
    save(tex)
    return tex


def create_fresh_material(name: str):
    pkg = f"{MAT_PKG}/{name}"
    if lib.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        ed.delete_all_material_expressions(mat)
        return mat
    return tools.create_asset(name, MAT_PKG, u.Material, u.MaterialFactoryNew())


def build_unified_rock_master(def_b, def_n, def_orm):
    mat = create_fresh_material("M_CAV_R3_UnifiedCaveRock")
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)

    t_b = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -960, -320)
    t_b.set_editor_property("parameter_name", "B")
    t_b.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    if def_b:
        t_b.set_editor_property("texture", def_b)

    t_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -960, 0)
    t_n.set_editor_property("parameter_name", "N")
    t_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    if def_n:
        t_n.set_editor_property("texture", def_n)

    t_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -960, 320)
    t_orm.set_editor_property("parameter_name", "ORM")
    t_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    if def_orm:
        t_orm.set_editor_property("texture", def_orm)

    def sp(pname, val, y):
        node = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -960, y)
        node.set_editor_property("parameter_name", pname)
        node.set_editor_property("default_value", float(val))
        return node

    p_tint = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -960, 620)
    p_tint.set_editor_property("parameter_name", "Tint")
    p_tint.set_editor_property("default_value", u.LinearColor(0.76, 0.80, 0.88, 1.0))

    p_desat = sp("Desat", 0.42, 820)
    p_val = sp("ValueMul", 0.72, 920)
    p_rgh = sp("RoughMul", 1.04, 1020)
    p_wz = sp("WaterZ", 0.0, 1120)
    p_wh = sp("WetHeight", 145.0, 1220)
    p_ws = sp("WetStrength", 0.88, 1320)
    p_moss = sp("MossStrength", 0.16, 1420)
    p_dust = sp("DustStrength", 0.12, 1520)
    p_grime = sp("GrimeAmount", 0.62, 1620)

    wpos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, -560)
    wnrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -960, -440)
    irnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -960, -680)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -320, -100)
    cust.set_editor_property("desc", "CavernRockSecondaryDev")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", UNIFIED_ROCK_HLSL)

    inputs = [
        ("P", wpos, ""),
        ("N", wnrm, ""),
        ("BaseCol", t_b, "RGB"),
        ("BaseAO", t_orm, "R"),
        ("BaseRough", t_orm, "G"),
        ("Tint", p_tint, ""),
        ("Desat", p_desat, ""),
        ("ValueMul", p_val, ""),
        ("RoughMul", p_rgh, ""),
        ("WaterZ", p_wz, ""),
        ("WetHeight", p_wh, ""),
        ("WetStrength", p_ws, ""),
        ("MossStrength", p_moss, ""),
        ("DustStrength", p_dust, ""),
        ("GrimeAmount", p_grime, ""),
        ("InstRand", irnd, ""),
    ]
    c_ins = []
    for nm, _, _ in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_ins.append(ci)
    cust.set_editor_property("inputs", c_ins)

    c_outs = []
    for onm in ("OutRough", "OutAO"):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        c_outs.append(co)
    cust.set_editor_property("additional_outputs", c_outs)

    for nm, node, out_pin in inputs:
        ed.connect_material_expressions(node, out_pin, cust, nm)

    ed.connect_material_property(cust, "return", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(t_n, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(t_orm, "B", u.MaterialProperty.MP_METALLIC)

    ed.recompile_material(mat)
    save(mat)
    return mat


def build_subterranean_water_master():
    """Dark mirror subterranean cave pond material (Opaque DefaultLit -> crisp Lumen/RT mirror reflections
    of the sunlit Hornbeam tree, golden volumetric god rays & fiery shoreline torches, ZERO sorting bugs!)."""
    mat = create_fresh_material("M_CAV_R3_SubterraneanWater")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    c_base = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -640, -260)
    c_base.set_editor_property("parameter_name", "DeepWaterColor")
    c_base.set_editor_property("default_value", u.LinearColor(0.007, 0.012, 0.014, 1.0))

    c_rgh = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, -80)
    c_rgh.set_editor_property("parameter_name", "WaterRoughness")
    c_rgh.set_editor_property("default_value", 0.045)

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, 40)
    c_spec.set_editor_property("parameter_name", "WaterSpecular")
    c_spec.set_editor_property("default_value", 0.90)

    c_rip = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, 160)
    c_rip.set_editor_property("parameter_name", "RippleStrength")
    c_rip.set_editor_property("default_value", 0.065)

    wpos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -640, 280)
    tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -640, 400)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -300, 220)
    cust.set_editor_property("desc", "CavernWaterRipples")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", WATER_HLSL)

    c_ins = []
    for nm in ("P", "T", "RippleStrength"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_ins.append(ci)
    cust.set_editor_property("inputs", c_ins)
    ed.connect_material_expressions(wpos, "", cust, "P")
    ed.connect_material_expressions(tm, "", cust, "T")
    ed.connect_material_expressions(c_rip, "", cust, "RippleStrength")

    ed.connect_material_property(c_base, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(cust, "return", u.MaterialProperty.MP_NORMAL)

    ed.recompile_material(mat)
    save(mat)
    return mat


def build_cave_foliage_master(def_bo, def_n, def_ort):
    """TwoSidedFoliage Masked master for hanging skylight English Ivy & trailing vines with warm backlit SSS."""
    mat = create_fresh_material("M_CAV_R3_CaveFoliage")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.35)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    t_bo = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -820, -240)
    t_bo.set_editor_property("parameter_name", "BO")
    t_bo.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    if def_bo:
        t_bo.set_editor_property("texture", def_bo)

    t_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -820, 80)
    t_n.set_editor_property("parameter_name", "N")
    t_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    if def_n:
        t_n.set_editor_property("texture", def_n)

    t_ort = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -820, 380)
    t_ort.set_editor_property("parameter_name", "ORT")
    t_ort.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    if def_ort:
        t_ort.set_editor_property("texture", def_ort)

    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -820, -480)
    c_a = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -820, -680)
    c_a.set_editor_property("parameter_name", "TintDark")
    c_a.set_editor_property("default_value", u.LinearColor(0.56, 0.78, 0.48, 1.0))

    c_b = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -820, -860)
    c_b.set_editor_property("parameter_name", "TintLit")
    c_b.set_editor_property("default_value", u.LinearColor(0.76, 0.96, 0.58, 1.0))

    lerp = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -520, -560)
    ed.connect_material_expressions(c_a, "", lerp, "A")
    ed.connect_material_expressions(c_b, "", lerp, "B")
    ed.connect_material_expressions(rnd, "", lerp, "Alpha")

    bmul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -280, -240)
    ed.connect_material_expressions(t_bo, "RGB", bmul, "A")
    ed.connect_material_expressions(lerp, "", bmul, "B")

    # Warm sunlit backlit subsurface glow for vines hanging around skylight aperture
    sss_tint = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -520, 560)
    sss_tint.set_editor_property("parameter_name", "SubsurfaceTint")
    sss_tint.set_editor_property("default_value", u.LinearColor(0.62, 0.78, 0.30, 1.0))

    sss_m1 = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -280, 480)
    ed.connect_material_expressions(t_ort, "B", sss_m1, "A")
    ed.connect_material_expressions(sss_tint, "", sss_m1, "B")

    sss_m2 = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -120, 320)
    ed.connect_material_expressions(bmul, "", sss_m2, "A")
    ed.connect_material_expressions(sss_m1, "", sss_m2, "B")

    ed.connect_material_property(bmul, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(t_bo, "A", u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(t_n, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(t_ort, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(t_ort, "G", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(sss_m2, "", u.MaterialProperty.MP_SUBSURFACE_COLOR)

    ed.recompile_material(mat)
    save(mat)
    return mat


def build_mist_card_master():
    """Zero-texture soft DepthFade drifting cavern mist card (low-cost ground haze & shaft dust wisps)."""
    mat = create_fresh_material("M_CAV_R3_CavernMistCard")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    c_col = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -640, -220)
    c_col.set_editor_property("parameter_name", "MistColor")
    c_col.set_editor_property("default_value", u.LinearColor(0.36, 0.34, 0.30, 1.0))

    c_den = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, 20)
    c_den.set_editor_property("parameter_name", "Density")
    c_den.set_editor_property("default_value", 0.14)

    uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -640, 140)
    tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -640, 260)
    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -640, 380)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -360, 140)
    cust.set_editor_property("desc", "CavernMistNoise")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("code", MIST_HLSL)

    c_ins = []
    for nm in ("UV", "T", "InstRand", "Density"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_ins.append(ci)
    cust.set_editor_property("inputs", c_ins)
    ed.connect_material_expressions(uv, "", cust, "UV")
    ed.connect_material_expressions(tm, "", cust, "T")
    ed.connect_material_expressions(rnd, "", cust, "InstRand")
    ed.connect_material_expressions(c_den, "", cust, "Density")

    df = ed.create_material_expression(mat, u.MaterialExpressionDepthFade, -160, 220)
    df.set_editor_property("fade_distance_default", 190.0)
    ed.connect_material_expressions(cust, "", df, "Opacity")

    ed.connect_material_property(c_col, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)

    ed.recompile_material(mat)
    save(mat)
    return mat


def import_fbx_mesh(fbx_path: Path, dest_name: str):
    pkg = f"{MESH_PKG}/{dest_name}"
    if lib.does_asset_exist(pkg):
        lib.delete_asset(pkg)

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("automated_import_should_detect_type", False)
    opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    sm_data = opts.static_mesh_import_data
    sm_data.set_editor_property("combine_meshes", True)
    sm_data.set_editor_property("auto_generate_collision", False)
    sm_data.set_editor_property("generate_lightmap_u_vs", False)
    sm_data.set_editor_property("build_nanite", False)
    sm_data.set_editor_property("remove_degenerates", True)

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = MESH_PKG
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = opts

    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"FBX import failed: {fbx_path}")
    for p in task.imported_object_paths:
        obj = u.load_asset(str(p))
        if isinstance(obj, u.StaticMesh):
            return obj
    raise RuntimeError(f"No StaticMesh produced from: {fbx_path}")


def create_or_update_rock_mi(mi_name: str, parent_mat, t_b, t_n, t_orm, cal: dict):
    pkg = f"{MAT_PKG}/{mi_name}"
    mi = u.load_asset(pkg) if lib.does_asset_exist(pkg) else tools.create_asset(
        mi_name, MAT_PKG, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    ed.set_material_instance_parent(mi, parent_mat)
    ed.set_material_instance_texture_parameter_value(mi, "B", t_b)
    ed.set_material_instance_texture_parameter_value(mi, "N", t_n)
    ed.set_material_instance_texture_parameter_value(mi, "ORM", t_orm)
    ed.set_material_instance_vector_parameter_value(
        mi, "Tint", u.LinearColor(cal["tint"][0], cal["tint"][1], cal["tint"][2], 1.0)
    )
    for k, param in [
        ("desat", "Desat"),
        ("val_mul", "ValueMul"),
        ("rough_mul", "RoughMul"),
        ("wet_h", "WetHeight"),
        ("wet_str", "WetStrength"),
        ("moss_str", "MossStrength"),
        ("dust_str", "DustStrength"),
        ("grime", "GrimeAmount"),
    ]:
        ed.set_material_instance_scalar_parameter_value(mi, param, float(cal[k]))
    ed.set_material_instance_scalar_parameter_value(mi, "WaterZ", 0.0)
    ed.update_material_instance(mi)
    save(mi)
    return mi


def probe_mesh(sm: u.StaticMesh) -> dict:
    box = sm.get_bounding_box()
    ext = box.max - box.min
    try:
        tris = int(mesh_sub.get_number_verts(sm, 0))
    except Exception:
        tris = -1
    return {
        "path": sm.get_path_name(),
        "size_cm": [round(float(ext.x), 2), round(float(ext.y), 2), round(float(ext.z), 2)],
        "min_cm": [round(float(box.min.x), 2), round(float(box.min.y), 2), round(float(box.min.z), 2)],
        "max_cm": [round(float(box.max.x), 2), round(float(box.max.y), 2), round(float(box.max.z), 2)],
        "verts_lod0": tris,
    }


def main():
    for d in (BASE_PKG, TEX_PKG, MAT_PKG, MESH_PKG):
        lib.make_directory(d)

    packed = json.loads((SRC_ROOT / "packed-textures-manifest.json").read_text(encoding="utf-8"))["assets"]

    # Step 1: Import textures first so master materials bind real valid default textures immediately
    tex_map = {}
    first_opaque = None
    first_foliage = None
    for entry in packed:
        role = entry["role"]
        is_masked = entry["is_masked_foliage"]
        t_n = import_tex(Path(entry["normal"]), f"T_CAV_R3_{role}_N", "NORMALMAP", False, 2048 if entry["group"] == "cliff" else 1024)
        if is_masked:
            t_bo = import_tex(Path(entry["bo"]), f"T_CAV_R3_{role}_BO", "DEFAULT", True, 2048)
            t_ort = import_tex(Path(entry["ort"]), f"T_CAV_R3_{role}_ORT", "MASKS", False, 1024)
            tex_map[role] = {"bo": t_bo, "n": t_n, "ort": t_ort}
            if first_foliage is None:
                first_foliage = (t_bo, t_n, t_ort)
        else:
            bc_cap = 2048 if entry["group"] in ("cliff", "rock", "stone_arch") else 1024
            t_b = import_tex(Path(entry["basecolor"]), f"T_CAV_R3_{role}_B", "DEFAULT", True, bc_cap)
            t_orm = import_tex(Path(entry["orm"]), f"T_CAV_R3_{role}_ORM", "MASKS", False, 1024)
            tex_map[role] = {"b": t_b, "n": t_n, "orm": t_orm}
            if first_opaque is None:
                first_opaque = (t_b, t_n, t_orm)
        print(f"[TEX] {role:24s} imported OK")

    # Step 2: Build 4 Secondary-Developed Master Materials
    rock_master = build_unified_rock_master(*first_opaque)
    water_master = build_subterranean_water_master()
    fol_master = build_cave_foliage_master(*first_foliage)
    mist_master = build_mist_card_master()

    # Secondary specialized dark/mossy override MIs (for ceiling vault silhouettes, foreground cliffs & local rock harmonization)
    cliff_a_tex = tex_map["cliff_nordic_massive_a"]
    mi_ceiling_dark = create_or_update_rock_mi(
        "MI_CAV_R3_CeilingDarkKarst", rock_master,
        cliff_a_tex["b"], cliff_a_tex["n"], cliff_a_tex["orm"],
        dict(tint=(0.58, 0.62, 0.70), desat=0.52, val_mul=0.44, rough_mul=1.08,
             wet_h=120.0, wet_str=0.80, moss_str=0.05, dust_str=0.04, grime=0.82),
    )
    mi_fg_silhouette = create_or_update_rock_mi(
        "MI_CAV_R3_ForegroundDarkSilhouette", rock_master,
        tex_map["cliff_sharp_overhang"]["b"], tex_map["cliff_sharp_overhang"]["n"], tex_map["cliff_sharp_overhang"]["orm"],
        dict(tint=(0.56, 0.60, 0.68), desat=0.50, val_mul=0.46, rough_mul=1.06,
             wet_h=145.0, wet_str=0.90, moss_str=0.08, dust_str=0.04, grime=0.80),
    )
    mi_local_override_wet = create_or_update_rock_mi(
        "MI_CAV_R3_LocalWetKarstOverride", rock_master,
        tex_map["boulder_mossy_wet"]["b"], tex_map["boulder_mossy_wet"]["n"], tex_map["boulder_mossy_wet"]["orm"],
        dict(tint=(0.74, 0.80, 0.86), desat=0.42, val_mul=0.68, rough_mul=0.96,
             wet_h=160.0, wet_str=0.94, moss_str=0.38, dust_str=0.08, grime=0.58),
    )

    # Mist card variants (warm sunlit dust mist vs cool deep-tunnel mist)
    mi_mist_warm = u.load_asset(f"{MAT_PKG}/MI_CAV_R3_MistSunlit") if lib.does_asset_exist(f"{MAT_PKG}/MI_CAV_R3_MistSunlit") else tools.create_asset(
        "MI_CAV_R3_MistSunlit", MAT_PKG, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    ed.set_material_instance_parent(mi_mist_warm, mist_master)
    ed.set_material_instance_vector_parameter_value(mi_mist_warm, "MistColor", u.LinearColor(0.55, 0.46, 0.34, 1.0))
    ed.set_material_instance_scalar_parameter_value(mi_mist_warm, "Density", 0.14)
    ed.update_material_instance(mi_mist_warm)
    save(mi_mist_warm)

    mi_mist_cool = u.load_asset(f"{MAT_PKG}/MI_CAV_R3_MistDeepArch") if lib.does_asset_exist(f"{MAT_PKG}/MI_CAV_R3_MistDeepArch") else tools.create_asset(
        "MI_CAV_R3_MistDeepArch", MAT_PKG, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    ed.set_material_instance_parent(mi_mist_cool, mist_master)
    ed.set_material_instance_vector_parameter_value(mi_mist_cool, "MistColor", u.LinearColor(0.24, 0.34, 0.42, 1.0))
    ed.set_material_instance_scalar_parameter_value(mi_mist_cool, "Density", 0.16)
    ed.update_material_instance(mi_mist_cool)
    save(mi_mist_cool)

    # Step 3: Import all 24 FBX meshes, bind calibrated MIs, enable Nanite / LODs, configure exact collision
    fab_catalog = {}
    for entry in packed:
        role = entry["role"]
        group = entry["group"]
        is_masked = entry["is_masked_foliage"]
        tm = tex_map[role]

        if is_masked:
            mi_name = f"MI_CAV_R3_{role}"
            pkg = f"{MAT_PKG}/{mi_name}"
            mi = u.load_asset(pkg) if lib.does_asset_exist(pkg) else tools.create_asset(
                mi_name, MAT_PKG, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
            )
            ed.set_material_instance_parent(mi, fol_master)
            ed.set_material_instance_texture_parameter_value(mi, "BO", tm["bo"])
            ed.set_material_instance_texture_parameter_value(mi, "N", tm["n"])
            ed.set_material_instance_texture_parameter_value(mi, "ORT", tm["ort"])
            if role == "vine_english_ivy":
                ed.set_material_instance_vector_parameter_value(mi, "TintDark", u.LinearColor(0.50, 0.76, 0.44, 1.0))
                ed.set_material_instance_vector_parameter_value(mi, "TintLit", u.LinearColor(0.72, 0.94, 0.56, 1.0))
            else:
                ed.set_material_instance_vector_parameter_value(mi, "TintDark", u.LinearColor(0.54, 0.72, 0.46, 1.0))
                ed.set_material_instance_vector_parameter_value(mi, "TintLit", u.LinearColor(0.76, 0.90, 0.58, 1.0))
            ed.update_material_instance(mi)
            save(mi)
        else:
            cal = ROLE_CALIBRATION[role]
            mi = create_or_update_rock_mi(f"MI_CAV_R3_{role}", rock_master, tm["b"], tm["n"], tm["orm"], cal)

        fbx_files = [Path(p) for p in entry["fbx_files"]]
        variants = []
        for vi, fbx_p in enumerate(fbx_files):
            suffix = "" if len(fbx_files) == 1 else f"_V{vi}"
            sm_name = f"SM_CAV_R3_{role}{suffix}"
            sm = import_fbx_mesh(fbx_p, sm_name)

            if not sm.static_materials:
                sm.set_editor_property("static_materials", [u.StaticMaterial()])
            for si in range(len(sm.static_materials)):
                sm.set_material(si, mi)

            mesh_sub.remove_collisions_with_notification(sm, False)
            if is_masked:
                # Foliage: LODs + NO collision
                ns = mesh_sub.get_nanite_settings(sm)
                ns.enabled = False
                mesh_sub.set_nanite_settings(sm, ns, False)
                opts = u.StaticMeshReductionOptions()
                opts.set_editor_property("auto_compute_lod_screen_size", False)
                opts.set_editor_property("reduction_settings", [
                    u.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0),
                    u.StaticMeshReductionSettings(percent_triangles=0.45, screen_size=0.25),
                    u.StaticMeshReductionSettings(percent_triangles=0.18, screen_size=0.08),
                ])
                mesh_sub.set_lods(sm, opts)
            else:
                # Solid photogrammetry rock/cliff/stairs/relic: Enable Nanite + exact collision for walkable/wall meshes
                if group in ("cliff", "rock", "stone_arch"):
                    body = sm.get_editor_property("body_setup")
                    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                    sm.set_editor_property("body_setup", body)
                if hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "build_scenery_nanite_mesh"):
                    u.ForestVillageRegion.build_scenery_nanite_mesh(sm, None)
                else:
                    ns = mesh_sub.get_nanite_settings(sm)
                    ns.enabled = True
                    mesh_sub.set_nanite_settings(sm, ns, True)
            save(sm)
            info = probe_mesh(sm)
            info["mi"] = mi.get_path_name()
            variants.append(info)
            print(f"[MESH] {sm_name:34s} | size={info['size_cm']} | minZ={info['min_cm'][2]:7.1f} | maxZ={info['max_cm'][2]:7.1f}")

        fab_catalog[role] = {
            "group": group,
            "title": entry["title"],
            "uid": entry["uid"],
            "mi": mi.get_path_name(),
            "variants": variants,
        }

    # Step 4: Probe ALL reused local FPSGAME library assets so Scene 1 placement is 100% mathematically grounded
    local_catalog = {}
    for key, asset_path in LOCAL_LIBRARY_ASSETS.items():
        if lib.does_asset_exist(asset_path):
            obj = u.load_asset(asset_path)
            if isinstance(obj, u.StaticMesh):
                local_catalog[key] = probe_mesh(obj)
                print(f"[LOCAL] {key:24s} | size={local_catalog[key]['size_cm']} | minZ={local_catalog[key]['min_cm'][2]:7.1f}")
            else:
                print(f"[LOCAL-SKIP] {key}: not StaticMesh ({type(obj)})")
        else:
            print(f"[LOCAL-MISS] {key}: {asset_path}")

    out = {
        "batch": "QuarryCavern-R3-SinkholeGrotto",
        "materials": {
            "rock_master": rock_master.get_path_name(),
            "water_master": water_master.get_path_name(),
            "foliage_master": fol_master.get_path_name(),
            "mist_master": mist_master.get_path_name(),
            "mi_ceiling_dark": mi_ceiling_dark.get_path_name(),
            "mi_fg_silhouette": mi_fg_silhouette.get_path_name(),
            "mi_local_override_wet": mi_local_override_wet.get_path_name(),
            "mi_mist_sunlit": mi_mist_warm.get_path_name(),
            "mi_mist_deep_arch": mi_mist_cool.get_path_name(),
        },
        "fab_meshes": fab_catalog,
        "local_meshes": local_catalog,
    }
    out_path = SRC_ROOT / "r3-mesh-bounds-catalog.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CAVERN_R3_IMPORT_OK | fab_roles={len(fab_catalog)} | local_meshes={len(local_catalog)} -> {out_path}")


if __name__ == "__main__":
    main()
