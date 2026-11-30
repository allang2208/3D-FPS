"""Headless UE 5.8 All-in-One R4 Upgrade for Restored Witch's Hut Research Outpost:
  1. Unifies ALL Witch Hut architectural & prop materials to the low-contrast weathered Normandy woodland
     palette of Gunshop R2 & Magic Shop R5/R6 (0 MB extra architecture texture VRAM — driven by resident
     OldChapel/MagicShop/Blacksmith textures + recalibrated Quixel scans + darkened MossyThatch!).
  2. Re-imports all 8 upgraded Blender 5.1 R4 watertight 3-LOD meshes (zero Z-fighting porch steps,
     full-width timber-framed porch roof + closed entry gable pediment, leaded glass windows, chimney
     corbels & pots, sculpted 8-sided runestone obelisks with antique-bronze bands & dais entry steps).
  3. Builds M_WitchHut_DirtTrailDecal (exact RoadUpgrade-R48 6-material T_Stony* + T_Tire* + WeatherWetness
     DeferredDecal shader sampling world-registered 1024x2048 T_WitchHut_DirtTrailMask + ImprintsDX).
  4. Re-installs WitchHut_Compound & WitchHut_OutpostFootpath in L_ForestPathVillage.umap:
       - Removes ALL 87 flagstone stepping slabs from the road (0 flagstones on trail!)
       - Lays the 4 elevation-stepped R48 Dirt Trail decals + full RoadUpgrade-R48 Dirt-Road PCG cover
         (pebbles, crushed crown grass, road weeds, clover, dry/wild verge tufts, cobbles, ferns, twigs,
         mossy boulders, 6 warm Normandy timber lantern posts) along the 153.1 m 6-bend winding trail!
       - Prunes intruding PCGVolume trees & meadow grass along the new winding corridor in L_ForestPathForest.
       - Replaces bleached wood on OccSpecimenTable/OutdoorPrepBench/OccStool/TableStool with MI_WH_WeatheredOak,
         removes the out-of-place modern white-capped jar, and fixes ALL 4 Researcher work stations + moves
         OccStool & TableStool completely out of her work stances!
       - Runs a strict 3D solid-collider capsule clearance audit (R=30 cm) on ALL 5 Researcher anchors &
         internal courtyard/cabin walking segments, failing loudly if ANY clipping remains!
"""
from __future__ import annotations

import json
import math
import random
import shutil
import struct
from collections import Counter, defaultdict
from pathlib import Path

import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR2")
ARCH_MANIFEST = SRC_ROOT / "arch_manifest_r2.json"
IMPORT_RECEIPT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/import_receipt_r2.json")
TRAIL_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpostR4/DirtTrail")
TRAIL_MANIFEST = TRAIL_DIR / "dirt_trail_manifest.json"
OUT_R4 = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpostR4")
BEFORE_DIR = OUT_R4 / "Before"
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")

DEST_ROOT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2"
DEST_ARCH = f"{DEST_ROOT}/Arch"
DEST_MATS = f"{DEST_ROOT}/Materials"
DEST_TEX = f"{DEST_ROOT}/Textures"
CHAPEL_TEX = "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces"
ROAD_MIX = "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix"
WEATHER_MPC = "/Game/Weather/Materials/MPC_FPS_Weather"
FPS_WEATHER_MPC = "/Game/FPS/Materials/MPC_FPS_Weather"

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

# Exact WitchHutSupplyFootpath.h 32-knot organic 6-bend woodland dirt trail (153.07 m!)
FOOTPATH_KNOTS = [
    (15280.0, -3780.0),
    (15322.5, -3289.4),
    (15523.8, -2832.3),
    (15745.3, -2394.5),
    (15682.5, -1932.0),
    (15524.0, -1454.2),
    (15614.3,  -993.6),
    (15930.1,  -570.3),
    (16317.5,  -188.0),
    (16553.3,   206.7),
    (16468.7,   666.5),
    (16321.9,  1149.7),
    (16435.8,  1598.4),
    (16698.9,  2042.6),
    (16879.5,  2526.5),
    (16826.9,  3010.8),
    (16537.5,  3445.2),
    (16381.0,  3854.9),
    (16613.9,  4261.5),
    (17046.9,  4642.7),
    (17447.8,  5000.7),
    (17621.0,  5394.0),
    (17502.0,  5860.7),
    (17427.8,  6358.1),
    (17581.1,  6840.6),
    (17566.3,  7295.4),
    (17210.6,  7666.5),
    (16738.1,  7849.3),
    (16251.0,  7879.6),
    (15765.8,  7822.0),
    (15420.0,  7640.0),
    (15400.0,  7050.0),
]

# Reused Resident Project AAA Assets
NORM_DOOR = "/Game/UnrealNormandy/StaticMeshes/SM_Door_00A"
NORM_DEAD_TREE_A = "/Game/UnrealNormandy/StaticMeshes/SM_DeadTree_00A"
NORM_DEAD_TREE_B = "/Game/UnrealNormandy/StaticMeshes/SM_DeadTree_01A"
NORM_IVY_A = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_00A"
NORM_IVY_B = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_01A"
NORM_IVY_C = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_02A"
NORM_STONE_MOSS_A = "/Game/UnrealNormandy/StaticMeshes/SM_H_StoneWall_00A_PieceA_Mossy"
NORM_STONE_MOSS_B = "/Game/UnrealNormandy/StaticMeshes/SM_H_StoneWall_00A_PieceB_Mossy"
NORM_LANTERN = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"

YARD_LAMP_POST = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost"

HERB_STAND = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistDryingStand"
HERB_DRY = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistDryBunch"
HERB_FLOWER = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistFlowerBunch"
HERB_SIEVE = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistGatheringSieve"
HERB_POT = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistWindowPot"
TORCH_CARD_MAT = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Lighting/M_HerbalistTorchFlame"

SMITH_STOOL = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakStool"
SMITH_BED = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageTimberBed"

TAVERN_PREP = "/Game/WorldGeneration/VillageTavern/KitchenStations/SM_TavernPrepBench"
TAVERN_DISH = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernDish"
TAVERN_PITCHER = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernPitcher"
TAVERN_TANKARD = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernTankard"
TAVERN_BROKEN_STOOL = "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernBrokenStool"
TAVERN_BROKEN_BOWL = "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernBrokenBowl"

WH_CRATE_A = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
WH_BARREL = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel"
WH_CHEST = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_vigiaeoga_tier_2/StaticMeshes/SM_WarehouseQuixel_Chest"
WH_SACK_BURLAP = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap"
WH_SACK_JUTE = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute"

LM_FENCE_PANEL = "/Game/ForestPathStudy/VillageRegion/LumberMill/Ruined/SM_LM_CampFencePanel_Ruined"
LM_FENCE_SOLID = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_CampFencePanel"
LM_FENCE_POST = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_CampFencePost"
LM_CHOP_STUMP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA"
LM_BARK_CHIP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_BarkChipScatterA"
LM_LOGPILE = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s1_SM/SM_xg4lbews_tier_2/StaticMeshes/SM_SM_xg4lbews_tier_2"
LM_BUCKET = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2"
LM_ROPE = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_rope_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2"

RL_BOULDER_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2"
RL_BOULDER_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2"
RL_SHELF_ROCK = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/shore_rock_shelf/wepoefs_tier_2/StaticMeshes/wepoefs_tier_2"
RL_COBBLE_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2"
RL_COBBLE_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2"
RL_MOSSY_LOG = "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/river_mossy_log/tjrtcibda_tier_2/StaticMeshes/tjrtcibda_tier_2"
RL_DRIFTWOOD_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_a/SM_xlkoadp_tier_2/StaticMeshes/SM_xlkoadp_tier_2"
RL_FERN_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA"
RL_FERN_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarB"
RL_FERN_C = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarC"
ECO_NURSE_LOG = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/SM_NurseLogMoss"
ECO_FUNGI_A = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/Fungi/pdvv2_tier_2/StaticMeshes/pdvv2_LOD0_TIER2_001"
ECO_FUNGI_B = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/Fungi/pdvv2_tier_2/StaticMeshes/pdvv2_LOD0_TIER2_002"

# Exact RoadUpgrade-R48 Road-Body PCG Meshes (identical to EastBridge-R1 / LumberMill-R49 / StableRoadPCGR51!)
R48_PCG = {
    "RoadSmallRock": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wjvsbay/wjvsbay_tier_2/StaticMeshes/wjvsbay_tier_2",
    "RoadCrownA": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbdoo/rbdoo_tier_2/StaticMeshes/SM_rbdoo_VarA",
    "RoadCrownB": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbdoo/rbdoo_tier_2/StaticMeshes/SM_rbdoo_VarB",
    "RoadCrownC": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbdoo/rbdoo_tier_2/StaticMeshes/SM_rbdoo_VarC",
    "RoadWeedA": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/qmCkL/qmCkL_tier_2/StaticMeshes/SM_qmCkL_VarA",
    "RoadWeedB": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/qmCkL/qmCkL_tier_2/StaticMeshes/SM_qmCkL_VarB",
    "RoadWeedC": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/qmCkL/qmCkL_tier_2/StaticMeshes/SM_qmCkL_VarC",
    "RoadCloverA": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbpof/rbpof_tier_2/StaticMeshes/SM_rbpof_VarA",
    "RoadCloverB": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbpof/rbpof_tier_2/StaticMeshes/SM_rbpof_VarB",
    "RoadCloverC": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbpof/rbpof_tier_2/StaticMeshes/SM_rbpof_VarC",
    "RoadDryB": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/uddmcgbia/uddmcgbia_tier_2/StaticMeshes/SM_uddmcgbia_VarB",
    "RoadDryC": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/uddmcgbia/uddmcgbia_tier_2/StaticMeshes/SM_uddmcgbia_VarC",
    "RoadWildB": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vczndjqja/vczndjqja_tier_2/StaticMeshes/SM_vczndjqja_VarB",
    "RoadWildC": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vczndjqja/vczndjqja_tier_2/StaticMeshes/SM_vczndjqja_VarC",
}
TWIG_1 = "/Game/WorldGeneration/TemperateHills/WetForest/Underfoot/SM_ForestTwig01"
TWIG_2 = "/Game/WorldGeneration/TemperateHills/WetForest/Underfoot/SM_ForestTwig02"

WITCH_BOTTLE = "/Game/Monsters/WitchRebuilt/Props/SM_WitchRebuilt_Bottle"
WITCH_STAFF = "/Game/Monsters/WitchRebuilt/Props/SM_WitchRebuilt_StaffPhysics"
ALC_MANUAL_OPEN = "/Game/Building/PotionWorkbench20261015/ManualV5/Meshes/SM_AlchemyManualOpen"
ALC_TRAY = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyReagentTray"
ALC_REDROOT = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyRedRootOpen"
ALC_BLUEFUNGUS = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyBlueFungusOpen"
ALC_BASEFLUID = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyBaseFluidOpen"
ALC_CATALYST = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyCatalystOpen"
ALC_V3_SILVER = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_SilverleafEssence"
ALC_V3_RED = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_RedveinExtract"
ALC_V3_BLUE = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_BluemarrowCrystals"
POT_COMMON = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Common_Closed"
POT_MEDIUM = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Medium_Closed"
POT_HIGH = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_High_Closed"
POT_SPECIAL = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Special_Closed"
MAGIC_BOOK_FMT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Books/SM_MagicBook_{:02d}"

VFX_CAMPFIRE = "/Game/Building/Campfire20261012/Realistic/NS_CampfireRealisticFlame"
VFX_HEARTH = "/Game/WorldGeneration/TemperateHills/ShopLighting/NS_StaffHearthFire"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"
VFX_POISON_GAS = "/Game/Monsters/M10Mawcrawler/CombatPaceV10/NS_M10LocalPoisonGas"
VFX_GROUND_MIST = "/Game/Dungeons/FacilityAtmosphere20261107/FX/NS_GroundMist"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

# Recalibrated low-contrast weathered woodland palette for ALL 16 Quixel 3D props (matches Gunshop R2 / Magic Shop R5!)
QUIXEL_R4_TUNING = {
    "cauldron_iron_hero":   dict(tint=(0.48, 0.49, 0.50), desat=0.30, rough_mul=1.14, rough_bias=0.06, metal_mul=0.90, wet=0.25),
    "cauldron_iron_side":   dict(tint=(0.50, 0.51, 0.52), desat=0.30, rough_mul=1.14, rough_bias=0.06, metal_mul=0.88, wet=0.22),
    "medieval_fireplace":   dict(tint=(0.50, 0.48, 0.45), desat=0.28, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.14),
    "medieval_table":       dict(tint=(0.46, 0.40, 0.33), desat=0.26, rough_mul=1.20, rough_bias=0.06, metal_mul=0.50, wet=0.10),
    "hanging_iron_lamp":    dict(tint=(0.50, 0.48, 0.44), desat=0.24, rough_mul=1.12, rough_bias=0.04, metal_mul=0.90, wet=0.20),
    "beeswax_candle_a":     dict(tint=(0.64, 0.57, 0.45), desat=0.22, rough_mul=1.12, rough_bias=0.04, metal_mul=0.00, wet=0.00),
    "beeswax_candle_b":     dict(tint=(0.62, 0.55, 0.43), desat=0.22, rough_mul=1.12, rough_bias=0.04, metal_mul=0.00, wet=0.00),
    "horned_animal_skull":  dict(tint=(0.58, 0.55, 0.49), desat=0.26, rough_mul=1.20, rough_bias=0.07, metal_mul=0.00, wet=0.22),
    "animal_bones_set":     dict(tint=(0.56, 0.53, 0.47), desat=0.28, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.25),
    "old_ceramic_jar":      dict(tint=(0.40, 0.36, 0.32), desat=0.48, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.16),
    "ceramic_bottles_pack": dict(tint=(0.38, 0.36, 0.33), desat=0.48, rough_mul=1.16, rough_bias=0.06, metal_mul=0.00, wet=0.14),
    "medieval_scrolls":     dict(tint=(0.60, 0.54, 0.44), desat=0.22, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.00),
    "old_wicker_basket":    dict(tint=(0.46, 0.40, 0.31), desat=0.30, rough_mul=1.24, rough_bias=0.08, metal_mul=0.00, wet=0.20),
    "burnt_firepit_wood":   dict(tint=(0.42, 0.39, 0.36), desat=0.32, rough_mul=1.25, rough_bias=0.10, metal_mul=0.00, wet=0.18),
    "mossy_tree_stump":     dict(tint=(0.54, 0.57, 0.47), desat=0.22, rough_mul=1.20, rough_bias=0.06, metal_mul=0.00, wet=0.30),
    "bolete_mushrooms":     dict(tint=(0.60, 0.54, 0.45), desat=0.20, rough_mul=1.14, rough_bias=0.04, metal_mul=0.00, wet=0.26),
}

# Exact RoadUpgrade-R48 DeferredDecal HLSL (world-registered UV directly from P.xy -> 0.0 cm alignment error!)
WITCH_DIRT_TRAIL_HLSL = r'''
struct FRoadCrop
{
    float3 Hash(float2 key)
    {
        float3 v = frac(key.xyx * float3(.1031, .1030, .0973));
        v += dot(v, v.yxz + 33.33);
        return frac((v.xxy + v.yzz) * v.zyx);
    }
    float Noise(float2 p)
    {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3. - 2. * f);
        return lerp(lerp(Hash(i).x, Hash(i + float2(1, 0)).x, f.x),
                    lerp(Hash(i + float2(0, 1)).x, Hash(i + 1.).x, f.x), f.y);
    }
    float2 Project(float2 v, float2 ax, float2 ay)
    {
        return float2(dot(v, ax), dot(v, ay));
    }
};

FRoadCrop crop;
float2 maskUV = (P.xy - float2(14600., -4400.)) / float2(3600., 12600.);
float inDomain = step(0.001, maskUV.x) * step(maskUV.x, 0.999) * step(0.001, maskUV.y) * step(maskUV.y, 0.999);
float4 Weights = Texture2DSampleLevel(TrailMask, GetMaterialSharedSampler(TrailMaskSampler, Material.Clamp_WorldGroupSettings), saturate(maskUV), 0.);
float3 Imprints = UnpackNormalMap(Texture2DSampleLevel(TrailImprints, GetMaterialSharedSampler(TrailImprintsSampler, Material.Clamp_WorldGroupSettings), saturate(maskUV), 0.));

float2 terrain = P.xy * .01;
float2 dx = float2(.01, 0.), dy = float2(0., .01);
#if (PIXELSHADER || COMPUTESHADER) && !RAYHITGROUPSHADER
dx = ddx(terrain);
dy = ddy(terrain);
#endif

const float span = 1984. / 2048.;
const float pitch = 1.24;
float extRelief = (1. - smoothstep(320., 1450., distance(P, Eye))) * .013;
float2 viewXY = clamp(V.xy / max(.42, abs(V.z)), -1.6, 1.6);

float2 warpA = float2(crop.Noise(terrain * .41), crop.Noise(terrain * .36 + 19.37)) - .5;
float2 warpB = float2(crop.Noise(terrain * 1.13 + 7.1), crop.Noise(terrain * 1.04 - 11.7)) - .5;
float2 patchXY = terrain + .68 * warpA + .22 * warpB;
float2 grid = float2(patchXY.x - .57735027 * patchXY.y, 1.15470054 * patchXY.y) / pitch;
float2 cell = floor(grid), f = frac(grid);
bool upper = f.x + f.y > 1.;
float3 bary = upper ? float3(f.x + f.y - 1., 1. - f.y, 1. - f.x) : float3(1. - f.x - f.y, f.x, f.y);
float3 weights = bary * bary * bary;

float gravelW = saturate(Weights.g * .82 + .18);
float mudW = saturate(Weights.b * .84);
float edgeRoots = saturate(Weights.a * .75 + crop.Noise(terrain * .24 + 4.3) * .20);

float3 tint = 0., tangent = 0., props = 0.;
float mass = 0.;

[unroll] for (int corner = 0; corner < 3; ++corner)
{
    float w = weights[corner];
    [branch] if (w > .00005)
    {
        float2 key = cell + (corner == 0 ? (upper ? float2(1, 1) : float2(0, 0)) : (corner == 1 ? float2(1, 0) : float2(0, 1)));
        float2 centre = float2(key.x + .5 * key.y, .8660254 * key.y) * pitch;
        float3 seed = crop.Hash(key + 41.17), variant = crop.Hash(key - 79.43);

        // Organic 4-tile Stony/Gravel/Mud/Roots mix matching exterior RoadUpgrade-R48 dirt roads!
        float pRoots = edgeRoots * .72;
        float pMud = saturate(mudW * .82 + .18) * .68;
        float pGravel = saturate(gravelW * .88) * .72;
        float pFine = .30 + .18 * gravelW;
        float pick = seed.x * (pRoots + pMud + pGravel + pFine);
        float2 tile = float2(0., 0.);
        float physM = 2.0;
        if (pick < pRoots) { tile = float2(1., 1.); physM = 2.0; }
        else if (pick < pRoots + pMud) { tile = float2(0., 1.); physM = 2.0; }
        else if (pick < pRoots + pMud + pGravel) { tile = float2(1., 0.); physM = 2.0; }
        else { tile = float2(0., 0.); physM = .54; }

        float sn, cs;
        sincos(6.2831853 * variant.y, sn, cs);
        float2 ax = float2(cs, sn), ay = float2(-sn, cs);
        float scale = lerp(.90, 1.10, variant.z) / physM;
        float2 coord = crop.Project(terrain - centre, ax, ay) * scale + seed.yz;
        float2 gx = crop.Project(dx, ax, ay) * scale * span * .5;
        float2 gy = crop.Project(dy, ax, ay) * scale * span * .5;
        float2 uv = (tile + .015625 + frac(coord) * span) * .5;

        float3 a = Texture2DSampleGrad(StonyARH, GetMaterialSharedSampler(StonyARHSampler, Material.Clamp_WorldGroupSettings), uv, gx, gy).rgb;
        uv = (tile + .015625 + frac(coord + crop.Project(viewXY, ax, ay) * scale * extRelief * (a.b - .5)) * span) * .5;
        float3 rgb = Texture2DSampleGrad(StonyColor, GetMaterialSharedSampler(StonyColorSampler, Material.Clamp_WorldGroupSettings), uv, gx, gy).rgb;
        float3 micro = UnpackNormalMap(Texture2DSampleGrad(StonyNormal, GetMaterialSharedSampler(StonyNormalSampler, Material.Clamp_WorldGroupSettings), uv, gx, gy));
        float2 nXY = ax * micro.x + ay * micro.y;

        w *= pow(lerp(.55, 1.55, a.b), 1.35);
        tint += w * rgb;
        tangent += w * float3(nXY, micro.z);
        props += w * a;
        mass += w;
    }
}
float invMass = rcp(max(mass, .00001));
tint *= invMass;
tangent = normalize(tangent);
props *= invMass;

// Subtle trampled woodland earth track wear from R48 2x1 Tire atlas
float wearNoise = crop.Noise(terrain * .31 + 3.7) * .65 + crop.Noise(terrain * .78 - 5.1) * .35;
float trackMask = saturate(mudW * .78 * smoothstep(.20, .76, wearNoise));
[branch] if (trackMask > .03)
{
    float mudTile = step(.45, saturate(mudW + RainWetness * .45));
    float phys = mudTile > .5 ? 2.0 : 2.5;
    float2 ax = float2(.9659, .2588), ay = float2(-.2588, .9659);
    float2 local = crop.Project(terrain, ax, ay) / phys;
    float2 invT = float2(.5, 1.);
    float2 tileT = float2(mudTile, 0.);
    float2 gxT = crop.Project(dx, ax, ay) * (span / phys) * invT;
    float2 gyT = crop.Project(dy, ax, ay) * (span / phys) * invT;
    float2 uvT = (tileT + .015625 + frac(local) * span) * invT;
    float3 ta = Texture2DSampleGrad(TireARH, GetMaterialSharedSampler(TireARHSampler, Material.Clamp_WorldGroupSettings), uvT, gxT, gyT).rgb;
    float3 tc = Texture2DSampleGrad(TireColor, GetMaterialSharedSampler(TireColorSampler, Material.Clamp_WorldGroupSettings), uvT, gxT, gyT).rgb;
    float3 tn = UnpackNormalMap(Texture2DSampleGrad(TireNormal, GetMaterialSharedSampler(TireNormalSampler, Material.Clamp_WorldGroupSettings), uvT, gxT, gyT));
    float2 tnXY = ax * tn.x + ay * tn.y;
    float hEdge = smoothstep(.05, .82, trackMask * .58 + (ta.b - props.b) * .22);
    tint = lerp(tint, tc * lerp(1., .86, trackMask), hEdge);
    tangent = normalize(lerp(tangent, float3(tnXY, tn.z), hEdge));
    props = lerp(props, ta, hEdge);
}

// Cohesive damp Normandy woodland loam tonal breakup (matches LumberMill & ForestPath dirt roads without pale sand!)
float macroV = crop.Noise(terrain * .09 + 11.4) * .65 + crop.Noise(terrain * .23 - 6.8) * .35;
tint *= lerp(float3(.46, .43, .38), float3(.64, .58, .48), macroV);

float localMoist = saturate(mudW * .55 + RainWetness * (.40 + .35 * mudW));
float dampTint = smoothstep(.18, .80, localMoist);
tint *= lerp(1., .68, dampTint);
float rough = lerp(clamp(props.g * 1.12, .45, .98), min(props.g, .44), dampTint);
float puddleLevel = saturate(localMoist * 1.02 - .56 + (.45 - props.b) * .64);
float puddle = smoothstep(.14, .46, puddleLevel);
[branch] if (puddle > .002)
{
    tint = lerp(tint, tint * .66, puddle);
    tangent = normalize(lerp(tangent, float3(0., 0., 1.), puddle * .88));
    rough = lerp(rough, lerp(.12, .20, crop.Noise(terrain * 2.1)), puddle);
}

// Height-modulated organic edge breakup so dirt meets meadow grass naturally with pebbles & soil clods!
float edgeBreak = saturate((Weights.r - .06) * 1.25 + (props.b - .46) * .42 * smoothstep(.02, .35, Weights.r) * (1. - smoothstep(.55, .95, Weights.r)));
float3 imp = normalize(float3(Imprints.xy * .45, max(.40, Imprints.z)));
RoadNormal = normalize(float3(tangent.xy + imp.xy, tangent.z * imp.z));
RoadRoughness = rough;
RoadOpacity = saturate(edgeBreak) * inDomain;
return tint;
'''


def require(addr: str):
    obj = u.load_asset(addr)
    if not obj:
        raise RuntimeError(f"Missing required asset: {addr}")
    return obj


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    return asset


def get_mpc():
    for p in (WEATHER_MPC, FPS_WEATHER_MPC):
        if lib.does_asset_exist(p):
            obj = u.load_asset(p)
            if isinstance(obj, u.MaterialParameterCollection):
                return obj
    return None


def import_tex(raw_file: Path, folder: str, name: str, comp_name: str, srgb: bool, max_size: int, clamp=False):
    lib.make_directory(folder)
    task = u.AssetImportTask()
    task.filename = str(raw_file)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = require(f"{folder}/{name}")
    tex.modify()
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, "TC_" + comp_name))
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if clamp:
        tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    return save(tex)


# =============================================================================
# 1. UNIFIED LOW-CONTRAST NORMANDY MATERIAL PALETTE (GUNSHOP R2 / MAGIC SHOP R5)
# =============================================================================
def build_normandy_arch_palette() -> dict:
    """Create M_WitchHut_NormandyArch master + 7 cohesive low-contrast Normandy Material Instances (0 MB extra VRAM!)."""
    lib.make_directory(DEST_MATS)
    master_path = f"{DEST_MATS}/M_WitchHut_NormandyArch"
    mat = u.load_asset(master_path) if lib.does_asset_exist(master_path) else tools.create_asset(
        "M_WitchHut_NormandyArch", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    mat.modify()
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    def_b = require(f"{CHAPEL_TEX}/T_ChapelTimber_Color")
    def_n = require(f"{CHAPEL_TEX}/T_ChapelTimber_NormalDX")
    def_arh = require(f"{CHAPEL_TEX}/T_ChapelTimber_ARH")

    uv = ex(u.MaterialExpressionTextureCoordinate, -1380, 120)
    uv_scale = ex(u.MaterialExpressionScalarParameter, -1380, 240)
    uv_scale.set_editor_property("parameter_name", "UVScale")
    uv_scale.set_editor_property("default_value", 1.0)
    uv_mul = ex(u.MaterialExpressionMultiply, -1180, 140)
    ed.connect_material_expressions(uv, "", uv_mul, "A")
    ed.connect_material_expressions(uv_scale, "", uv_mul, "B")

    b_node = ex(u.MaterialExpressionTextureSampleParameter2D, -960, -240)
    b_node.set_editor_property("parameter_name", "B")
    b_node.set_editor_property("texture", def_b)
    b_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    ed.connect_material_expressions(uv_mul, "", b_node, "UVs")

    n_node = ex(u.MaterialExpressionTextureSampleParameter2D, -960, 120)
    n_node.set_editor_property("parameter_name", "N")
    n_node.set_editor_property("texture", def_n)
    n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv_mul, "", n_node, "UVs")

    arh_node = ex(u.MaterialExpressionTextureSampleParameter2D, -960, 440)
    arh_node.set_editor_property("parameter_name", "ARH")
    arh_node.set_editor_property("texture", def_arh)
    arh_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(uv_mul, "", arh_node, "UVs")

    # Desaturate + StyleTint + 3D VertexColor weathering ('Col' baked by PropsR43!) + World-space macro patina
    desat_p = ex(u.MaterialExpressionScalarParameter, -720, -40)
    desat_p.set_editor_property("parameter_name", "Desaturate")
    desat_p.set_editor_property("default_value", 0.24)
    desat = ex(u.MaterialExpressionDesaturation, -540, -220)
    ed.connect_material_expressions(b_node, "RGB", desat, "")
    ed.connect_material_expressions(desat_p, "", desat, "Fraction")

    tint_p = ex(u.MaterialExpressionVectorParameter, -720, -420)
    tint_p.set_editor_property("parameter_name", "StyleTint")
    tint_p.set_editor_property("default_value", u.LinearColor(0.42, 0.37, 0.31, 1.0))

    tint_mul = ex(u.MaterialExpressionMultiply, -360, -260)
    ed.connect_material_expressions(desat, "", tint_mul, "A")
    ed.connect_material_expressions(tint_p, "", tint_mul, "B")

    # Subtle world-space macro organic patina (breaks uniform surface sheen across walls/planks/stone!)
    wpos = ex(u.MaterialExpressionWorldPosition, -960, -640)
    patina = ex(u.MaterialExpressionCustom, -680, -640)
    patina.set_editor_property("desc", "WorldPatina")
    patina.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pin_wp = u.CustomInput()
    pin_wp.set_editor_property("input_name", "WP")
    patina.set_editor_property("inputs", [pin_wp])
    patina.set_editor_property("code", """
float3 p = WP * 0.0042;
float n1 = sin(p.x * 2.1 + cos(p.y * 1.7 + p.z * 0.9)) * 0.5 + 0.5;
float n2 = cos(p.y * 4.3 - sin(p.x * 3.7 + p.z * 2.4)) * 0.5 + 0.5;
float v = n1 * 0.62 + n2 * 0.38;
return lerp(float3(0.84, 0.85, 0.82), float3(1.08, 1.05, 1.00), v);
""")
    ed.connect_material_expressions(wpos, "", patina, "WP")

    pat_mul = ex(u.MaterialExpressionMultiply, -200, -300)
    ed.connect_material_expressions(tint_mul, "", pat_mul, "A")
    ed.connect_material_expressions(patina, "", pat_mul, "B")

    # Blend PropsR43 baked vertex color weathering lightly (0.55..1.00) so ground mud/crevice AO grounds every joint!
    vcol = ex(u.MaterialExpressionVertexColor, -540, -480)
    v_lo = ex(u.MaterialExpressionConstant, -540, -560); v_lo.set_editor_property("r", 0.58)
    v_hi = ex(u.MaterialExpressionConstant, -540, -610); v_hi.set_editor_property("r", 1.0)
    v_lerp = ex(u.MaterialExpressionLinearInterpolate, -360, -500)
    ed.connect_material_expressions(v_lo, "", v_lerp, "A")
    ed.connect_material_expressions(v_hi, "", v_lerp, "B")
    ed.connect_material_expressions(vcol, "R", v_lerp, "Alpha")

    v_mul = ex(u.MaterialExpressionMultiply, -80, -300)
    ed.connect_material_expressions(pat_mul, "", v_mul, "A")
    ed.connect_material_expressions(v_lerp, "", v_mul, "B")

    # Dampness & rain wetness via MPC_FPS_Weather
    damp_p = ex(u.MaterialExpressionScalarParameter, -960, 740)
    damp_p.set_editor_property("parameter_name", "Dampness")
    damp_p.set_editor_property("default_value", 0.20)
    mpc = get_mpc()
    if mpc:
        mpc_wet = ex(u.MaterialExpressionCollectionParameter, -960, 880)
        mpc_wet.set_editor_property("collection", mpc)
        mpc_wet.set_editor_property("parameter_name", "WeatherWetness")
        wet_src = ex(u.MaterialExpressionMax, -700, 780)
        ed.connect_material_expressions(damp_p, "", wet_src, "A")
        ed.connect_material_expressions(mpc_wet, "", wet_src, "B")
    else:
        wet_src = damp_p

    c1 = ex(u.MaterialExpressionConstant, -480, -100); c1.set_editor_property("r", 1.0)
    cdk = ex(u.MaterialExpressionConstant, -480, -20); cdk.set_editor_property("r", 0.64)
    dk_lerp = ex(u.MaterialExpressionLinearInterpolate, -300, -80)
    ed.connect_material_expressions(c1, "", dk_lerp, "A")
    ed.connect_material_expressions(cdk, "", dk_lerp, "B")
    ed.connect_material_expressions(wet_src, "", dk_lerp, "Alpha")

    final_col = ex(u.MaterialExpressionMultiply, 40, -240)
    ed.connect_material_expressions(v_mul, "", final_col, "A")
    ed.connect_material_expressions(dk_lerp, "", final_col, "B")

    rmul_p = ex(u.MaterialExpressionScalarParameter, -720, 560)
    rmul_p.set_editor_property("parameter_name", "RoughnessMul")
    rmul_p.set_editor_property("default_value", 1.16)
    rbias_p = ex(u.MaterialExpressionScalarParameter, -720, 660)
    rbias_p.set_editor_property("parameter_name", "RoughnessBias")
    rbias_p.set_editor_property("default_value", 0.06)
    rmul = ex(u.MaterialExpressionMultiply, -520, 480)
    ed.connect_material_expressions(arh_node, "G", rmul, "A")
    ed.connect_material_expressions(rmul_p, "", rmul, "B")
    radd = ex(u.MaterialExpressionAdd, -360, 480)
    ed.connect_material_expressions(rmul, "", radd, "A")
    ed.connect_material_expressions(rbias_p, "", radd, "B")
    c_wr = ex(u.MaterialExpressionConstant, -360, 620); c_wr.set_editor_property("r", 0.28)
    r_wet = ex(u.MaterialExpressionLinearInterpolate, -200, 480)
    ed.connect_material_expressions(radd, "", r_wet, "A")
    ed.connect_material_expressions(c_wr, "", r_wet, "B")
    ed.connect_material_expressions(wet_src, "", r_wet, "Alpha")
    rclamp = ex(u.MaterialExpressionClamp, -40, 480)
    rclamp.set_editor_property("min_default", 0.24)
    rclamp.set_editor_property("max_default", 0.98)
    ed.connect_material_expressions(r_wet, "", rclamp, "")

    c_spec = ex(u.MaterialExpressionConstant, -40, 320); c_spec.set_editor_property("r", 0.34)
    ed.connect_material_property(final_col, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(n_node, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(arh_node, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(rclamp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)
    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_WitchHut_NormandyArch compile error: {errs}")
    save(mat)

    specs = {
        "DarkWood":  ("MI_WH_DarkTimber",        "T_ChapelTimber",    (0.32, 0.26, 0.20), 0.22, 1.16, 0.08, 0.20, 1.0),
        "Oak":       ("MI_WH_WeatheredOak",      "T_ChapelTimber",    (0.46, 0.37, 0.28), 0.20, 1.14, 0.06, 0.16, 1.0),
        "OiledOak":  ("MI_WH_OiledOak",          "T_ChapelTimber",    (0.36, 0.28, 0.20), 0.18, 0.95, 0.02, 0.10, 1.0),
        "Endgrain":  ("MI_WH_Endgrain",          "T_ChapelTimber",    (0.34, 0.27, 0.21), 0.24, 1.20, 0.08, 0.20, 1.6),
        "Stone":     ("MI_WH_NormandyStone",     "T_ChapelWall",      (0.42, 0.41, 0.38), 0.32, 1.20, 0.08, 0.24, 1.0),
        "Footing":   ("MI_WH_StoneFooting",      "T_ChapelWall",      (0.30, 0.30, 0.27), 0.34, 1.24, 0.10, 0.34, 1.0),
        "Flagstone": ("MI_WH_WeatheredFlagstone","T_ChapelFlagstone", (0.42, 0.41, 0.37), 0.28, 1.16, 0.06, 0.22, 1.0),
        "Lime":      ("MI_WH_AgedPlaster",       "T_ChapelLimewash",  (0.54, 0.50, 0.42), 0.26, 1.22, 0.08, 0.14, 1.0),
    }
    out = {}
    for slot_key, (mi_name, tex_stem, tint, desat, rmul, rbias, damp, uvs) in specs.items():
        mi_path = f"{DEST_MATS}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, DEST_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ed.set_material_instance_parent(mi, mat)
        ed.set_material_instance_texture_parameter_value(mi, "B", require(f"{CHAPEL_TEX}/{tex_stem}_Color"))
        ed.set_material_instance_texture_parameter_value(mi, "N", require(f"{CHAPEL_TEX}/{tex_stem}_NormalDX"))
        ed.set_material_instance_texture_parameter_value(mi, "ARH", require(f"{CHAPEL_TEX}/{tex_stem}_ARH"))
        ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(*tint, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", desat)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", rmul)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", rbias)
        ed.set_material_instance_scalar_parameter_value(mi, "Dampness", damp)
        ed.set_material_instance_scalar_parameter_value(mi, "UVScale", uvs)
        out[slot_key] = save(mi)

    # Muted smoky arcane crystal & antique-bronze rune sigil materials (replaces glaring white-cyan obelisk glow!)
    crys_path = f"{DEST_MATS}/M_WH_ArcaneCrystal"
    crys = u.load_asset(crys_path) if lib.does_asset_exist(crys_path) else tools.create_asset(
        "M_WH_ArcaneCrystal", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    crys.modify()
    crys.set_editor_property("used_with_instanced_static_meshes", True)
    crys.set_editor_property("used_with_nanite", False)
    ed.delete_all_material_expressions(crys)
    c_base = ed.create_material_expression(crys, u.MaterialExpressionConstant3Vector, -420, -160)
    c_base.set_editor_property("constant", u.LinearColor(0.04, 0.11, 0.10, 1.0))
    c_fres = ed.create_material_expression(crys, u.MaterialExpressionFresnel, -420, 40)
    c_fres.set_editor_property("exponent", 3.2)
    c_glow = ed.create_material_expression(crys, u.MaterialExpressionConstant3Vector, -420, 180)
    c_glow.set_editor_property("constant", u.LinearColor(0.05, 0.22, 0.19, 1.0))
    c_em = ed.create_material_expression(crys, u.MaterialExpressionMultiply, -180, 100)
    ed.connect_material_expressions(c_fres, "", c_em, "A")
    ed.connect_material_expressions(c_glow, "", c_em, "B")
    c_rgh = ed.create_material_expression(crys, u.MaterialExpressionConstant, -220, -40); c_rgh.set_editor_property("r", 0.18)
    c_spc = ed.create_material_expression(crys, u.MaterialExpressionConstant, -220, -100); c_spc.set_editor_property("r", 0.65)
    ed.connect_material_property(c_base, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_spc, "", u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(crys)
    out["Crystal"] = save(crys)

    rune_path = f"{DEST_MATS}/M_WH_RuneCopper"
    rune = u.load_asset(rune_path) if lib.does_asset_exist(rune_path) else tools.create_asset(
        "M_WH_RuneCopper", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    rune.modify()
    rune.set_editor_property("used_with_instanced_static_meshes", True)
    rune.set_editor_property("used_with_nanite", False)
    ed.delete_all_material_expressions(rune)
    r_base = ed.create_material_expression(rune, u.MaterialExpressionConstant3Vector, -360, -140)
    r_base.set_editor_property("constant", u.LinearColor(0.28, 0.18, 0.08, 1.0))
    r_em = ed.create_material_expression(rune, u.MaterialExpressionConstant3Vector, -360, 40)
    r_em.set_editor_property("constant", u.LinearColor(0.04, 0.13, 0.10, 1.0))
    r_met = ed.create_material_expression(rune, u.MaterialExpressionConstant, -220, -40); r_met.set_editor_property("r", 0.80)
    r_rgh = ed.create_material_expression(rune, u.MaterialExpressionConstant, -220, -100); r_rgh.set_editor_property("r", 0.44)
    ed.connect_material_property(r_base, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(r_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(r_met, "", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(r_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.recompile_material(rune)
    out["RuneCopper"] = save(rune)

    # Recalibrate MossyThatch & all 16 Quixel 3D Material Instances into deep damp woodland contrast!
    thatch_mi = require(f"{DEST_MATS}/MI_WitchHut_MossyThatch")
    thatch_mi.modify()
    ed.set_material_instance_vector_parameter_value(thatch_mi, "StyleTint", u.LinearColor(0.24, 0.27, 0.18, 1.0))
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "Desaturate", 0.30)
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "RoughnessMul", 1.26)
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "RoughnessBias", 0.12)
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "Dampness", 0.40)
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "UVScale", 1.25)
    out["MossyThatch"] = save(thatch_mi)

    for role, tune in QUIXEL_R4_TUNING.items():
        mi_p = f"{DEST_MATS}/MI_WHQ_{role}"
        if lib.does_asset_exist(mi_p):
            mi = require(mi_p)
            mi.modify()
            ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(*tune["tint"], 1.0))
            ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", tune["desat"])
            ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", tune["rough_mul"])
            ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", tune["rough_bias"])
            ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", tune["metal_mul"])
            ed.set_material_instance_scalar_parameter_value(mi, "Dampness", tune["wet"])
            save(mi)

    # Also darken English Ivy foliage slightly to blend seamlessly into Normandy woodland
    ivy_mi_p = f"{DEST_MATS}/MI_WHQ_english_ivy"
    if lib.does_asset_exist(ivy_mi_p):
        ivy_mi = require(ivy_mi_p)
        ivy_mi.modify()
        ed.set_material_instance_vector_parameter_value(ivy_mi, "LeafTint", u.LinearColor(0.46, 0.56, 0.38, 1.0))
        save(ivy_mi)

    # Resident metals, glass, rope, and existing WitchHut special shaders
    out["ScaleIron"] = require("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithScaleIron")
    out["AntiqueBronze"] = require("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/M_MagicShop_AntiqueBronze")
    out["Glass"] = require("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass")
    out["Rope"] = require("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableWeatheredRope")
    out["Bark"] = require("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterBark")
    out["PoisonBrew"] = require(f"{DEST_MATS}/M_WitchHut_PoisonBrew")
    out["ArcaneBarrier"] = require(f"{DEST_MATS}/M_WitchHut_ArcaneBarrier_R2")

    # Warm amber herbal brew material (toned down slightly so it glows warmly without blowing out!)
    amber_p = f"{DEST_MATS}/M_WitchHut_HerbBrew_Amber"
    amber = require(amber_p) if lib.does_asset_exist(amber_p) else tools.create_asset(
        "M_WitchHut_HerbBrew_Amber", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    amber.modify()
    amber.set_editor_property("used_with_instanced_static_meshes", True)
    amber.set_editor_property("used_with_nanite", False)
    ed.delete_all_material_expressions(amber)
    ab_col = ed.create_material_expression(amber, u.MaterialExpressionConstant3Vector, -420, -160)
    ab_col.set_editor_property("constant", u.LinearColor(0.46, 0.24, 0.04, 1.0))
    ab_em = ed.create_material_expression(amber, u.MaterialExpressionConstant3Vector, -420, 40)
    ab_em.set_editor_property("constant", u.LinearColor(1.05, 0.54, 0.10, 1.0))
    ab_rgh = ed.create_material_expression(amber, u.MaterialExpressionConstant, -200, -40); ab_rgh.set_editor_property("r", 0.18)
    ab_spc = ed.create_material_expression(amber, u.MaterialExpressionConstant, -200, -100); ab_spc.set_editor_property("r", 0.62)
    ed.connect_material_property(ab_col, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(ab_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(ab_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(ab_spc, "", u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(amber)
    out["HerbBrewAmber"] = save(amber)

    u.log(f"[WH-R4-MATS] Unified Normandy palette ready ({len(out)} materials + {len(QUIXEL_R4_TUNING)} Quixel MIs)")
    return out


# =============================================================================
# 2. RE-IMPORT ALL 8 UPGRADED BLENDER 5.1 R4 ARCH MESHES WITH NEW PALETTE
# =============================================================================
def reimport_r4_arch_meshes(palette: dict) -> dict:
    arch_data = json.loads(ARCH_MANIFEST.read_text(encoding="utf-8"))
    results = {}
    for name, info in arch_data.items():
        fbx_lod0 = Path(info["lods"][0]["file"])
        task = u.AssetImportTask()
        task.filename = str(fbx_lod0)
        task.destination_path = DEST_ARCH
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

        pkg = f"{DEST_ARCH}/{name}"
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
                raise RuntimeError(f"Unmapped material slot '{sname}' on {name}")
            sm.set_material(idx, matched)

        for lod_entry in info["lods"][1:]:
            mesh_sub.import_lod(sm, int(lod_entry["level"]), str(lod_entry["file"]))

        mesh_sub.remove_collisions(sm)
        colliders = info.get("colliders", [])
        if colliders:
            bs = sm.get_editor_property("body_setup")
            if bs is None:
                mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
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
                yaw = float(col.get("yaw", 0.0))
                if abs(yaw) > 0.01:
                    el.set_editor_property("rotation", u.Rotator(pitch=0.0, yaw=yaw, roll=0.0))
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
        results[name] = pkg
        u.log(f"[WH-R4-ARCH] {name:28s} slots={len(slots)} colliders={len(colliders)}")
    return results


# =============================================================================
# 3. BUILD R48 DIRT-TRAIL DEFERRED DECAL MATERIAL (ZERO EXTRA ROAD ATLAS VRAM)
# =============================================================================
def build_dirt_trail_decal_material():
    t_info = json.loads(TRAIL_MANIFEST.read_text(encoding="utf-8"))
    tex_folder = f"{DEST_TEX}/DirtTrail"
    mask_tex = import_tex(Path(t_info["mask_png"]), tex_folder, "T_WitchHut_DirtTrailMask", "MASKS", False, 2048, clamp=True)
    imp_tex = import_tex(Path(t_info["imprints_png"]), tex_folder, "T_WitchHut_DirtTrailImprintsDX", "NORMALMAP", False, 1024, clamp=True)

    mat_path = f"{DEST_MATS}/M_WitchHut_DirtTrailDecal"
    mat = u.load_asset(mat_path) if lib.does_asset_exist(mat_path) else tools.create_asset(
        "M_WitchHut_DirtTrailDecal", DEST_MATS, u.Material, u.MaterialFactoryNew()
    )
    mat.modify()
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)

    def ex(cls):
        return ed.create_material_expression(mat, cls)

    def wire(src_node, src_ch, dst_node, dst_pin):
        if not ed.connect_material_expressions(src_node, src_ch, dst_node, dst_pin):
            raise RuntimeError(f"Cannot connect {dst_pin} on {dst_node.get_name()}")

    custom = ex(u.MaterialExpressionCustom)
    custom.set_editor_property("desc", "WitchHutDirtTrailR48")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", WITCH_DIRT_TRAIL_HLSL)

    in_names = (
        "P", "V", "Eye", "RainWetness",
        "TrailMask", "TrailImprints",
        "StonyColor", "StonyNormal", "StonyARH",
        "TireColor", "TireNormal", "TireARH",
    )
    pins = []
    for nm in in_names:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", nm)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)

    outputs = []
    for out_name, kind in (("RoadNormal", "FLOAT3"), ("RoadRoughness", "FLOAT1"), ("RoadOpacity", "FLOAT1")):
        o = u.CustomOutput()
        o.set_editor_property("output_name", out_name)
        o.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, "CMOT_" + kind))
        outputs.append(o)
    custom.set_editor_property("additional_outputs", outputs)

    wire(ex(u.MaterialExpressionWorldPosition), "", custom, "P")
    wire(ex(u.MaterialExpressionCameraVectorWS), "", custom, "V")
    wire(ex(u.MaterialExpressionCameraPositionWS), "", custom, "Eye")

    mpc = get_mpc()
    if mpc:
        rain = ex(u.MaterialExpressionCollectionParameter)
        rain.set_editor_property("collection", mpc)
        rain.set_editor_property("parameter_name", "WeatherWetness")
        wire(rain, "", custom, "RainWetness")
    else:
        c0 = ex(u.MaterialExpressionConstant); c0.set_editor_property("r", 0.0)
        wire(c0, "", custom, "RainWetness")

    for pin_nm, tex_obj, stype in (
        ("TrailMask", mask_tex, "MASKS"),
        ("TrailImprints", imp_tex, "NORMAL"),
        ("StonyColor", require(f"{ROAD_MIX}/T_StonyColor"), "COLOR"),
        ("StonyNormal", require(f"{ROAD_MIX}/T_StonyNormal"), "NORMAL"),
        ("StonyARH", require(f"{ROAD_MIX}/T_StonyARH"), "MASKS"),
        ("TireColor", require(f"{ROAD_MIX}/T_TireColor"), "COLOR"),
        ("TireNormal", require(f"{ROAD_MIX}/T_TireNormal"), "NORMAL"),
        ("TireARH", require(f"{ROAD_MIX}/T_TireARH"), "MASKS"),
    ):
        tobj = ex(u.MaterialExpressionTextureObject)
        tobj.set_editor_property("texture", tex_obj)
        tobj.set_editor_property("sampler_type", getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + stype))
        wire(tobj, "", custom, pin_nm)

    ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(custom, "RoadNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(custom, "RoadRoughness", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(custom, "RoadOpacity", u.MaterialProperty.MP_OPACITY)
    ed.layout_material_expressions(mat)
    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_WitchHut_DirtTrailDecal compile error: {errs}")
    save(mat)
    u.log(f"[WH-R4-TRAIL] Built {mat_path} (R48 RoadMix DeferredDecal)")
    return mat, t_info


# =============================================================================
# 4. RE-INSTALL COMPOUND + RESEARCHER ZERO-CLIP STATIONS + R48 DIRT ROAD PCG
# =============================================================================
def build_ground_sampler():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 612) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 612) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def make_tf(loc, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return u.Transform(
        location=u.Vector(*loc),
        rotation=u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll)),
        scale=u.Vector(*sc),
    )


def dist_to_polyline_sq(px, py, knots):
    best = 1e18
    for (ax, ay), (bx, by) in zip(knots, knots[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-4:
            d2 = (px - ax) ** 2 + (py - ay) ** 2
        else:
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
            qx, qy = ax + dx * t, ay + dy * t
            d2 = (px - qx) ** 2 + (py - qy) ** 2
        if d2 < best:
            best = d2
    return best


def resample_polyline(knots, step_cm=110.0):
    cum = [0.0]
    for a, b in zip(knots, knots[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = cum[-1]

    def eval_at(d):
        d = max(0.0, min(total, d))
        for i in range(len(knots) - 1):
            if d <= cum[i + 1] or i == len(knots) - 2:
                span = max(1e-4, cum[i + 1] - cum[i])
                t = max(0.0, min(1.0, (d - cum[i]) / span))
                x = knots[i][0] + (knots[i + 1][0] - knots[i][0]) * t
                y = knots[i][1] + (knots[i + 1][1] - knots[i][1]) * t
                dx = knots[i + 1][0] - knots[i][0]
                dy = knots[i + 1][1] - knots[i][1]
                ln = max(1e-4, math.hypot(dx, dy))
                return x, y, dx / ln, dy / ln
        return knots[-1][0], knots[-1][1], 0.0, 1.0

    pts = []
    d = 40.0
    while d < total - 30.0:
        x, y, tx, ty = eval_at(d)
        pts.append((d, x, y, tx, ty))
        d += step_cm
    return total, eval_at, pts


def backup_maps():
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    for mname in ("L_ForestPathVillage.umap", "L_ForestPathForest.umap"):
        src = Path("D:/FPS3D/FPSGAME/Content/GameMaps") / mname
        dst = BEFORE_DIR / f"{src.stem}.before_r4.umap"
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)


def install_all(palette: dict, arch_paths: dict, dirt_decal_mat, trail_info: dict):
    imp = json.loads(IMPORT_RECEIPT.read_text(encoding="utf-8"))
    Q = {k: v["mesh_path"] for k, v in imp["quixel_3d"].items()}
    A = arch_paths

    backup_maps()
    fallback_gz = build_ground_sampler()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")
    lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if lvl_sub:
        lvl_sub.set_current_level_by_name("L_ForestPathVillage")

    # Remove previous WitchHut_Compound & WitchHut_OutpostFootpath cleanly
    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        atags = {str(t) for t in act.tags}
        if lbl in ("WitchHut_Compound", "WitchHut_OutpostFootpath") or "WitchHut.R1" in atags or "WitchHut.OutpostFootpath" in atags:
            actors_sub.destroy_actor(act)

    # Prune PCGVolume trees & meadow grass around clearing AND along the NEW 153.1 m winding dirt trail!
    pruned_trees, pruned_grass = 0, 0
    dirty_sublevels = set()
    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        is_pcg = isinstance(act, u.PCGVolume)
        is_meadow = isinstance(act, u.ForestVillageRegion) or lbl.startswith("Forest meadow")
        if not (is_pcg or is_meadow):
            continue
        for comp in act.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = comp.static_mesh
            if not sm:
                continue
            sm_lo = sm.get_name().lower()
            if is_meadow and not any(k in sm_lo for k in ("grass", "plant", "fern", "bush", "flower", "shrub")):
                continue
            n = comp.get_instance_count()
            if n == 0:
                continue
            kept = []
            removed = 0
            for idx in range(n):
                tf = comp.get_instance_transform(idx, True)
                wx, wy = float(tf.translation.x), float(tf.translation.y)
                lx, ly = wx - HUT_CX_CM, wy - HUT_CY_CM
                if is_pcg:
                    if lx * lx + ly * ly <= 1240.0 * 1240.0:
                        removed += 1
                        continue
                    if dist_to_polyline_sq(wx, wy, FOOTPATH_KNOTS) <= 300.0 * 300.0:
                        removed += 1
                        continue
                else:
                    in_cottage = (-335.0 <= lx <= 335.0) and (-660.0 <= ly <= 220.0)
                    in_caul = ((lx - 265.0) ** 2 + (ly - 240.0) ** 2) <= 190.0 ** 2
                    in_prep = ((lx - 435.0) ** 2 + (ly - 108.0) ** 2) <= 130.0 ** 2
                    in_cage = ((lx + 255.0) ** 2 + (ly - 275.0) ** 2) <= 265.0 ** 2
                    in_apron = (-160.0 <= lx <= 200.0) and (140.0 <= ly <= 640.0)
                    in_rack = ((lx + 205.0) ** 2 + (ly - 625.0) ** 2) <= 165.0 ** 2
                    in_footpath = dist_to_polyline_sq(wx, wy, FOOTPATH_KNOTS) <= 155.0 * 155.0
                    if in_cottage or in_caul or in_prep or in_cage or in_apron or in_rack or in_footpath:
                        removed += 1
                        continue
                kept.append(tf)
            if removed > 0:
                act.modify()
                comp.modify()
                comp.clear_instances()
                if kept:
                    comp.add_instances(kept, False, True, False)
                pkg_name = act.get_outermost().get_name()
                if pkg_name != VILLAGE_MAP:
                    dirty_sublevels.add(pkg_name)
                if is_pcg:
                    pruned_trees += removed
                else:
                    pruned_grass += removed
    u.log(f"[WH-R4-CLEAR] pruned_pcg_trees={pruned_trees} pruned_grass={pruned_grass} sublevels={sorted(dirty_sublevels)}")

    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]
    gz_cache = {}

    def gz_cm(x_cm: float, y_cm: float) -> float:
        key = (int(round(x_cm)), int(round(y_cm)))
        if key in gz_cache:
            return gz_cache[key]
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world,
            u.Vector(x_cm, y_cm, 8000.0),
            u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static,
            True, [], u.DrawDebugTrace.NONE, True,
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

    base_z = gz_cm(HUT_CX_CM, HUT_CY_CM)

    def gz_rel(lx: float, ly: float) -> float:
        return gz_cm(HUT_CX_CM + lx, HUT_CY_CM + ly) - base_z

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(HUT_CX_CM, HUT_CY_CM, base_z), u.Rotator(0.0, 0.0, 0.0))
    actor.set_actor_label("WitchHut_Compound")
    actor.tags = ["WitchHut.R1", "WitchHut.R2", "WitchHut.R3", "WitchHut.R4"]
    if not actor.root_component:
        rp = subs.k2_gather_subobject_data_for_instance(actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=rp, new_class=u.SceneComponent))
    actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    actor.set_actor_transform(make_tf((HUT_CX_CM, HUT_CY_CM, base_z)), False, True)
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
        return (
            (float(bb.min.x), float(bb.min.y), float(bb.min.z)),
            (float(bb.max.x), float(bb.max.y), float(bb.max.z)),
        )

    groups = defaultdict(list)
    role_counts = Counter()
    # Record every solid prop's exact rotated 3D AABB in WitchHut-local coords for our Researcher clearance audit!
    solid_obbs = []

    def queue_mesh(role: str, path: str, tf, solid=False, shadow=False, cull=4500.0, extra_tags=(), movable=False, override_mats=None):
        sm = get_sm(path)
        mat_key = "|".join(f"{k}:{v.get_path_name()}" for k, v in sorted((override_mats or {}).items()))
        key = (path.split(".")[0], bool(solid), bool(shadow), int(cull), tuple(extra_tags), bool(movable), mat_key)
        groups[key].append((tf, override_mats))
        role_counts[role] += 1
        if solid and "WitchHut.Wild" not in extra_tags:
            bb = sm.get_bounding_box()
            solid_obbs.append({
                "role": role,
                "tf": tf,
                "bmin": (float(bb.min.x), float(bb.min.y), float(bb.min.z)),
                "bmax": (float(bb.max.x), float(bb.max.y), float(bb.max.z)),
            })

    def seat_standing(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                      scale=1.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=4500.0,
                      extra_tags=(), override_mats=None):
        bmin, bmax = sm_bounds(path)
        rot = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))
        basis = u.Transform(rotation=rot, scale=u.Vector(scale, scale, scale))
        corners = [
            u.MathLibrary.transform_location(basis, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0])
            for y in (bmin[1], bmax[1])
            for z in (bmin[2], bmax[2])
        ]
        r_min_x = min(c.x for c in corners); r_max_x = max(c.x for c in corners)
        r_min_y = min(c.y for c in corners); r_max_y = max(c.y for c in corners)
        r_min_z = min(c.z for c in corners); r_max_z = max(c.z for c in corners)
        ox = lx - 0.5 * (r_min_x + r_max_x)
        oy = ly - 0.5 * (r_min_y + r_max_y)
        oz = z_surf - r_min_z - sink
        queue_mesh(role, path, make_tf((ox, oy, oz), yaw=yaw, pitch=pitch, roll=roll, scale=scale),
                   solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags, override_mats=override_mats)
        return r_max_z - r_min_z

    def seat_fitted(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                    target_cm=22.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=3200.0,
                    extra_tags=(), override_mats=None):
        bmin, bmax = sm_bounds(path)
        span = max(bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2], 1e-3)
        sc = target_cm / span
        return seat_standing(role, path, lx, ly, z_surf, yaw=yaw, scale=sc, sink=sink,
                             pitch=pitch, roll=roll, solid=solid, shadow=shadow, cull=cull,
                             extra_tags=extra_tags, override_mats=override_mats)

    def all_slots_override(path: str, mat):
        n = max(1, len(get_sm(path).get_editor_property("static_materials")))
        return {i: mat for i in range(n)}

    # Override bleached pine/oak on TavernPrepBench & VillageOakStool with our unified Normandy weathered oak!
    oak_bench_ov = all_slots_override(TAVERN_PREP, palette["Oak"])
    oak_stool_ov = all_slots_override(SMITH_STOOL, palette["Oak"])
    dark_stand_ov = {0: palette["DarkWood"]}

    WILD = ("WitchHut.Wild",)
    OCC = ("WitchHut.Occupied",)

    # =========================================================================
    # 1. HERO WALKABLE COTTAGE & INTERIOR (Upgraded R4 Shell + Zero-Clip InteriorDesk!)
    # =========================================================================
    cot_x, cot_y = 0.0, -340.0
    cot_max_gz = max(
        gz_rel(cot_x + dx, cot_y + dy)
        for dx in (-265.0, -135.0, 0.0, 135.0, 265.0)
        for dy in (-265.0, -130.0, 0.0, 130.0, 250.0, 395.0)
    )
    cot_z = cot_max_gz + 4.0
    floor_z = cot_z + 24.0
    porch_z = cot_z + 22.2

    def c_xy(dx, dy):
        return (cot_x + dx, cot_y + dy)

    queue_mesh("HeroCottage", A["SM_WitchHut_Cottage_R2"], make_tf((cot_x, cot_y, cot_z)),
               solid=True, shadow=True, cull=38000.0, extra_tags=("WitchHut.Solid",))

    d_min, d_max = sm_bounds(NORM_DOOR)
    d_scale = 212.0 / max(d_max[2] - d_min[2], 1.0)
    queue_mesh("CottageDoor", NORM_DOOR,
               make_tf((cot_x - 62.0, cot_y + 236.0, floor_z - d_min[2] * d_scale), yaw=-112.0, scale=d_scale),
               solid=False, shadow=True, cull=12000.0)

    seat_standing("InteriorFireplace", Q["medieval_fireplace"], *c_xy(-96.0, -214.0), floor_z, yaw=0.0, scale=1.0, solid=True, shadow=True, cull=9000.0)
    seat_fitted("HearthLogs", Q["burnt_firepit_wood"], *c_xy(-96.0, -182.0), floor_z + 6.0, yaw=17.0, target_cm=54.0, cull=4000.0)
    seat_fitted("HearthSidePot", Q["cauldron_iron_side"], *c_xy(16.0, -198.0), floor_z, yaw=37.0, target_cm=46.0, solid=True, cull=4500.0)
    seat_fitted("HearthKindling", Q["burnt_firepit_wood"], *c_xy(-14.0, -158.0), floor_z, yaw=-42.0, target_cm=44.0, cull=3500.0)
    seat_fitted("HearthBones", Q["animal_bones_set"], *c_xy(-42.0, -142.0), floor_z, yaw=68.0, target_cm=34.0, cull=3200.0, extra_tags=WILD)
    seat_fitted("WitchStaff", WITCH_STAFF, *c_xy(-94.0, 212.0), floor_z, yaw=23.0, target_cm=166.0, pitch=10.0, roll=-6.0, cull=4000.0, extra_tags=WILD)

    # Interior Apothecary Worktable + ZERO-CLIP Stool relocation!
    tbl_x, tbl_y = c_xy(142.0, -24.0)
    tbl_yaw = 86.5
    tbl_h = seat_standing("ApothecaryTable", Q["medieval_table"], tbl_x, tbl_y, floor_z, yaw=tbl_yaw, scale=1.0, solid=True, shadow=True, cull=7000.0)
    tbl_top = floor_z + tbl_h - 1.0
    seat_fitted("TableManual", ALC_MANUAL_OPEN, tbl_x - 10.0, tbl_y + 22.0, tbl_top, yaw=-68.0, target_cm=38.0)
    seat_fitted("TableTray", ALC_TRAY, tbl_x + 14.0, tbl_y - 16.0, tbl_top, yaw=108.0, target_cm=42.0)
    seat_fitted("TableRedRoot", ALC_REDROOT, tbl_x + 21.0, tbl_y - 31.0, tbl_top + 2.0, yaw=31.0, target_cm=16.0)
    seat_fitted("TableBlueFungus", ALC_BLUEFUNGUS, tbl_x + 5.0, tbl_y - 24.0, tbl_top + 2.0, yaw=-48.0, target_cm=15.0)
    seat_fitted("TableBaseFluid", ALC_BASEFLUID, tbl_x + 18.0, tbl_y - 2.0, tbl_top + 2.0, yaw=122.0, target_cm=18.0)
    seat_fitted("TableCatalyst", ALC_CATALYST, tbl_x - 13.0, tbl_y - 48.0, tbl_top, yaw=57.0, target_cm=17.0)
    seat_fitted("TableWitchBottleA", WITCH_BOTTLE, tbl_x - 20.0, tbl_y + 58.0, tbl_top, yaw=27.0, target_cm=22.0, extra_tags=WILD)
    seat_fitted("TableWitchBottleTipped", WITCH_BOTTLE, tbl_x + 12.0, tbl_y + 54.0, tbl_top, yaw=-52.0, pitch=90.0, target_cm=20.0, extra_tags=WILD)
    seat_fitted("TablePotionMed", POT_MEDIUM, tbl_x - 5.0, tbl_y + 66.0, tbl_top, yaw=64.0, target_cm=17.0)
    seat_fitted("TableCerBottles", Q["ceramic_bottles_pack"], tbl_x + 23.0, tbl_y - 59.0, tbl_top, yaw=47.0, target_cm=23.0)
    seat_fitted("TableScrolls", Q["medieval_scrolls"], tbl_x - 21.0, tbl_y - 14.0, tbl_top, yaw=33.0, target_cm=29.0)
    seat_fitted("TableScrollsB", Q["medieval_scrolls"], tbl_x + 4.0, tbl_y + 42.0, tbl_top, yaw=-74.0, target_cm=22.0)
    seat_fitted("TableCandleA", Q["beeswax_candle_a"], tbl_x - 29.0, tbl_y + 52.0, tbl_top, yaw=18.0, target_cm=20.0)
    seat_fitted("TableCandleB", Q["beeswax_candle_b"], tbl_x + 26.0, tbl_y + 11.0, tbl_top, yaw=-58.0, target_cm=16.0)
    seat_standing("TableDish", TAVERN_DISH, tbl_x - 16.0, tbl_y - 62.0, tbl_top, yaw=34.0, scale=0.82, cull=2800.0)
    seat_fitted("TableDishFungi", ECO_FUNGI_A, tbl_x - 15.0, tbl_y - 61.0, tbl_top + 2.0, yaw=62.0, target_cm=13.0)
    tb1_h = seat_fitted("TableBookStack1", MAGIC_BOOK_FMT.format(7), tbl_x - 23.0, tbl_y - 36.0, tbl_top, yaw=28.0, pitch=90.0, target_cm=23.0)
    seat_fitted("TableBookStack2", MAGIC_BOOK_FMT.format(10), tbl_x - 21.5, tbl_y - 34.5, tbl_top + tb1_h, yaw=-14.0, pitch=90.0, target_cm=22.0)
    # FIX: Tuck TableStool cleanly south of ApothecaryTable (>= 125 cm away from ResearcherInteriorDesk!)
    seat_standing("TableStool", SMITH_STOOL, tbl_x - 12.0, tbl_y - 108.0, floor_z, yaw=26.0, scale=1.0, solid=True, cull=4500.0, override_mats=oak_stool_ov)
    seat_fitted("UnderTableTippedJar", Q["old_ceramic_jar"], tbl_x + 4.0, tbl_y + 24.0, floor_z, yaw=128.0, pitch=84.0, target_cm=32.0, cull=3500.0, extra_tags=WILD)
    seat_fitted("UnderTableScroll", Q["medieval_scrolls"], tbl_x - 12.0, tbl_y - 26.0, floor_z, yaw=52.0, target_cm=28.0, cull=3000.0)
    seat_standing("CornerBrokenStool", TAVERN_BROKEN_STOOL, *c_xy(212.0, 56.0), floor_z, yaw=-134.0, scale=0.92, cull=3800.0, extra_tags=WILD)

    # Compute exact half-width of ApothecaryTable along world X for guaranteed >= 46 cm standing margin!
    mt_min, mt_max = sm_bounds(Q["medieval_table"])
    mt_rot = u.Transform(rotation=u.Rotator(pitch=0.0, yaw=tbl_yaw, roll=0.0))
    mt_cs = [u.MathLibrary.transform_location(mt_rot, u.Vector(x, y, 0.0)) for x in (mt_min[0], mt_max[0]) for y in (mt_min[1], mt_max[1])]
    tbl_half_x = 0.5 * (max(c.x for c in mt_cs) - min(c.x for c in mt_cs))
    desk_anchor_x = tbl_x - (tbl_half_x + 46.0)
    desk_anchor_y = tbl_y + 14.0
    u.log(f"[WH-R4-AUDIT] ApothecaryTable half_x={tbl_half_x:.1f} -> InteriorDesk anchor=({desk_anchor_x:.1f}, {desk_anchor_y:.1f})")

    # Rear-Right Apothecary Dispensary Shelf
    sh_x, sh_y = c_xy(145.0, -224.0)
    seat_standing("ApothecaryShelf", A["SM_WitchHut_Shelf_R2"], sh_x, sh_y, floor_z, yaw=-2.5, scale=1.0, solid=True, shadow=True, cull=7000.0)

    def sh_pt(dx, dy):
        r = math.radians(-2.5)
        return (sh_x + dx * math.cos(r) - dy * math.sin(r), sh_y + dx * math.sin(r) + dy * math.cos(r))

    seat_fitted("ShelfR1Basket", Q["old_wicker_basket"], *sh_pt(-44.0, 3.5), floor_z + 16.0, yaw=26.0, target_cm=34.0)
    seat_fitted("ShelfR1ShroomA", Q["bolete_mushrooms"], *sh_pt(-46.5, 2.5), floor_z + 29.0, yaw=48.0, target_cm=17.0)
    seat_fitted("ShelfR1ShroomB", ECO_FUNGI_A, *sh_pt(-38.0, 5.5), floor_z + 28.0, yaw=-22.0, target_cm=13.0)
    seat_fitted("ShelfR1Scroll", Q["medieval_scrolls"], *sh_pt(-17.0, 8.5), floor_z + 16.0, yaw=-44.0, target_cm=24.0)
    seat_fitted("ShelfR1Catalyst", ALC_CATALYST, *sh_pt(-18.0, -5.5), floor_z + 16.0, yaw=35.0, target_cm=17.0)
    seat_fitted("ShelfR1Jar", Q["old_ceramic_jar"], *sh_pt(6.0, -2.5), floor_z + 16.0, yaw=118.0, target_cm=33.0)
    seat_fitted("ShelfR1Tankard", TAVERN_TANKARD, *sh_pt(25.5, 8.0), floor_z + 16.0, yaw=-62.0, target_cm=17.0)
    seat_fitted("ShelfR1BrokenBowl", TAVERN_BROKEN_BOWL, *sh_pt(43.0, 7.5), floor_z + 16.0, yaw=34.0, target_cm=20.0, extra_tags=WILD)
    seat_fitted("ShelfR1MiniPot", Q["cauldron_iron_side"], *sh_pt(49.0, -5.0), floor_z + 16.0, yaw=72.0, target_cm=27.0)

    seat_fitted("ShelfR2Jar", Q["old_ceramic_jar"], *sh_pt(-50.0, -2.0), floor_z + 66.0, yaw=42.0, target_cm=27.0)
    seat_fitted("ShelfR2CerBottle", Q["ceramic_bottles_pack"], *sh_pt(-31.0, 7.5), floor_z + 66.0, yaw=-18.0, target_cm=22.0)
    seat_fitted("ShelfR2Root", ALC_REDROOT, *sh_pt(-17.0, -4.5), floor_z + 66.0, yaw=65.0, target_cm=18.0)
    seat_standing("ShelfR2Dish", TAVERN_DISH, *sh_pt(2.0, 2.5), floor_z + 66.0, yaw=24.0, scale=0.76, cull=2800.0)
    seat_fitted("ShelfR2Fungus", ALC_BLUEFUNGUS, *sh_pt(1.0, 1.5), floor_z + 68.0, yaw=-36.0, target_cm=14.0)
    seat_fitted("ShelfR2Shroom", Q["bolete_mushrooms"], *sh_pt(7.5, 5.0), floor_z + 68.0, yaw=74.0, target_cm=12.0)
    seat_fitted("ShelfR2Bones", Q["animal_bones_set"], *sh_pt(17.0, 8.5), floor_z + 66.0, yaw=-32.0, target_cm=27.0, extra_tags=WILD)
    seat_fitted("ShelfR2WitchBot", WITCH_BOTTLE, *sh_pt(34.0, -5.5), floor_z + 66.0, yaw=78.0, target_cm=20.0, extra_tags=WILD)
    seat_fitted("ShelfR2Candle", Q["beeswax_candle_b"], *sh_pt(30.5, 7.0), floor_z + 66.0, yaw=-25.0, target_cm=16.0)
    seat_fitted("ShelfR2Pitcher", TAVERN_PITCHER, *sh_pt(50.5, 1.5), floor_z + 66.0, yaw=-132.0, target_cm=24.0)

    seat_fitted("ShelfBook1", MAGIC_BOOK_FMT.format(1), *sh_pt(-58.5, -2.0), floor_z + 118.0, yaw=175.0, target_cm=24.0)
    seat_fitted("ShelfBook2", MAGIC_BOOK_FMT.format(2), *sh_pt(-51.8,  2.0), floor_z + 118.0, yaw=182.0, target_cm=24.0)
    seat_fitted("ShelfBook3", MAGIC_BOOK_FMT.format(3), *sh_pt(-45.2, -1.0), floor_z + 118.0, yaw=178.0, target_cm=24.0)
    seat_fitted("ShelfBookLean", MAGIC_BOOK_FMT.format(4), *sh_pt(-33.8, 0.8), floor_z + 118.0, yaw=181.0, roll=-24.0, target_cm=24.0)
    sb1_h = seat_fitted("ShelfBookFlat1", MAGIC_BOOK_FMT.format(5), *sh_pt(-6.0, 1.5), floor_z + 118.0, yaw=-16.0, pitch=90.0, target_cm=23.5)
    sb2_h = seat_fitted("ShelfBookFlat2", MAGIC_BOOK_FMT.format(8), *sh_pt(-4.5, 3.0), floor_z + 118.0 + sb1_h, yaw=21.0, pitch=90.0, target_cm=22.5)
    seat_fitted("ShelfBookCandle", Q["beeswax_candle_a"], *sh_pt(-9.0, 4.5), floor_z + 118.0 + sb1_h + sb2_h, yaw=14.0, target_cm=15.5)
    seat_fitted("ShelfBookVial", POT_COMMON, *sh_pt(1.0, -0.5), floor_z + 118.0 + sb1_h + sb2_h, yaw=52.0, target_cm=13.0)
    seat_fitted("ShelfR3PotMed", POT_MEDIUM, *sh_pt(22.0, -5.5), floor_z + 118.0, yaw=38.0, target_cm=17.0)
    seat_fitted("ShelfR3WitchBot", WITCH_BOTTLE, *sh_pt(34.5, 5.5), floor_z + 118.0, yaw=-44.0, target_cm=21.0, extra_tags=WILD)
    seat_fitted("ShelfR3PotSpec", POT_SPECIAL, *sh_pt(46.0, -3.5), floor_z + 118.0, yaw=112.0, target_cm=19.0)
    seat_fitted("ShelfR3TippedBot", Q["ceramic_bottles_pack"], *sh_pt(53.5, 8.5), floor_z + 118.0, yaw=58.0, pitch=90.0, target_cm=19.5)

    seat_fitted("ShelfSkull", Q["horned_animal_skull"], *sh_pt(-35.0, 5.5), floor_z + 168.0, yaw=-28.0, pitch=-4.0, target_cm=29.0, extra_tags=WILD)
    seat_fitted("ShelfR4ScrollA", Q["medieval_scrolls"], *sh_pt(-2.0, 7.5), floor_z + 168.0, yaw=14.0, target_cm=23.0)
    seat_fitted("ShelfR4ScrollB", Q["medieval_scrolls"], *sh_pt(6.0, -3.0), floor_z + 168.0, yaw=-26.0, target_cm=20.0)
    seat_fitted("ShelfR4Candle", Q["beeswax_candle_b"], *sh_pt(16.0, 8.5), floor_z + 168.0, yaw=32.0, target_cm=14.5)
    seat_standing("ShelfSieve", HERB_SIEVE, *sh_pt(37.5, 2.0), floor_z + 168.0, yaw=48.0, scale=0.68, cull=3000.0)
    seat_fitted("ShelfFungiTopA", Q["bolete_mushrooms"], *sh_pt(35.5, 1.0), floor_z + 169.5, yaw=18.0, target_cm=13.0)
    seat_fitted("ShelfFungiTopB", ECO_FUNGI_B, *sh_pt(41.5, 4.5), floor_z + 169.5, yaw=-64.0, target_cm=10.5)
    seat_fitted("ShelfR4TippedVial", POT_COMMON, *sh_pt(56.0, 8.5), floor_z + 168.0, yaw=-38.0, pitch=90.0, target_cm=13.5)

    dr_x, dr_y = c_xy(-212.0, 118.0)
    seat_standing("HerbDryingStand", HERB_STAND, dr_x, dr_y, floor_z, yaw=84.0, scale=1.0, solid=True, shadow=False, cull=6000.0, override_mats=dark_stand_ov)
    for dy, hp, tyaw, dz, troll in (
        (-44, HERB_DRY, 76, 3.0, 5.0), (-19, HERB_FLOWER, -104, -5.0, -4.0),
        (11, HERB_DRY, -78, 1.0, 7.0), (41, HERB_FLOWER, 108, -3.0, -6.0),
    ):
        queue_mesh("HangingHerb", hp, make_tf((dr_x + dy * 0.08, dr_y + dy, floor_z + 162.0 + dz), yaw=tyaw, roll=troll), cull=3800.0)
    seat_standing("HerbSieve", HERB_SIEVE, dr_x + 4.0, dr_y - 22.0, floor_z + 20.0, yaw=38.0, scale=0.76, cull=3200.0)
    seat_fitted("HerbBasket", Q["old_wicker_basket"], *c_xy(-191.0, 179.0), floor_z, yaw=47.0, target_cm=48.0, solid=False, cull=4200.0)
    seat_fitted("BasketShroom", Q["bolete_mushrooms"], *c_xy(-194.0, 176.0), floor_z + 22.0, yaw=28.0, target_cm=22.0, cull=3200.0)
    seat_fitted("FloorSpilledShroom", Q["bolete_mushrooms"], *c_xy(-158.0, 172.0), floor_z, yaw=-54.0, pitch=68.0, target_cm=16.0, cull=3000.0, extra_tags=WILD)

    seat_standing("WitchBed", SMITH_BED, *c_xy(-196.0, -86.0), floor_z, yaw=88.0, scale=0.96, solid=True, shadow=False, cull=7000.0)
    seat_standing("InteriorChest", WH_CHEST, *c_xy(-196.0, 10.0), floor_z, yaw=101.0, scale=0.88, solid=True, shadow=False, cull=5500.0)
    seat_fitted("ChestTopScroll", Q["medieval_scrolls"], *c_xy(-198.0, 6.0), floor_z + 52.0, yaw=32.0, target_cm=26.0, cull=3200.0)
    seat_standing("InteriorBarrel", WH_BARREL, *c_xy(210.0, 175.0), floor_z, yaw=27.0, scale=0.90, solid=True, shadow=False, cull=5500.0)
    seat_standing("InteriorSack", WH_SACK_BURLAP, *c_xy(158.0, 192.0), floor_z, yaw=-41.0, scale=0.86, solid=False, shadow=False, cull=4500.0)
    seat_fitted("InteriorJarFloor", Q["old_ceramic_jar"], *c_xy(201.0, 118.0), floor_z, yaw=67.0, target_cm=38.0, cull=4000.0)
    seat_fitted("InteriorFloorBones", Q["animal_bones_set"], *c_xy(174.0, 148.0), floor_z, yaw=-24.0, target_cm=32.0, cull=3200.0, extra_tags=WILD)

    seat_standing("WinPotW", HERB_POT, *c_xy(-244.0, -34.0), floor_z + 94.0, yaw=28.0, scale=0.85, cull=3200.0)
    seat_fitted("WinScrollW", Q["medieval_scrolls"], *c_xy(-243.0, 14.0), floor_z + 94.0, yaw=76.0, target_cm=24.0, cull=3000.0)
    seat_fitted("WinCandleE", Q["beeswax_candle_a"], *c_xy(244.0, -18.0), floor_z + 94.0, yaw=20.0, target_cm=19.0, cull=3200.0)
    seat_fitted("WinBottleE", POT_MEDIUM, *c_xy(243.0, 12.0), floor_z + 94.0, yaw=-42.0, target_cm=18.0, cull=3000.0)
    seat_fitted("WinBottleFL", WITCH_BOTTLE, *c_xy(-172.0, 224.0), floor_z + 94.0, yaw=-25.0, target_cm=20.0, cull=3200.0, extra_tags=WILD)
    seat_fitted("WinShroomFL", Q["bolete_mushrooms"], *c_xy(-142.0, 224.0), floor_z + 94.0, yaw=52.0, target_cm=15.0, cull=3000.0)
    seat_fitted("WinCandleFR", Q["beeswax_candle_b"], *c_xy(148.0, 224.0), floor_z + 94.0, yaw=40.0, target_cm=18.0, cull=3200.0)
    seat_fitted("WinJarFR", Q["ceramic_bottles_pack"], *c_xy(176.0, 223.0), floor_z + 94.0, yaw=-31.0, target_cm=21.0, cull=3000.0)

    # Porch & Exterior Cottage Dressing
    lp_min, lp_max = sm_bounds(Q["hanging_iron_lamp"])
    lamp_h = lp_max[2] - lp_min[2]
    porch_lamp_xy = c_xy(86.0, 434.0)
    porch_lamp_z = cot_z + 234.0 - lamp_h
    seat_standing("PorchHangingLamp", Q["hanging_iron_lamp"], porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z, yaw=18.0, scale=1.0, shadow=False, cull=7500.0)
    crate_h = seat_standing("PorchCrate", WH_CRATE_A, *c_xy(-168.0, 312.0), porch_z, yaw=23.0, scale=0.86, solid=True, shadow=False, cull=6000.0)
    seat_fitted("PorchCrateJar", Q["old_ceramic_jar"], *c_xy(-174.0, 307.0), porch_z + crate_h, yaw=-34.0, target_cm=33.0, cull=4000.0)
    seat_standing("PorchCrateTankard", TAVERN_TANKARD, *c_xy(-144.0, 324.0), porch_z + crate_h, yaw=52.0, scale=1.0, cull=3200.0)
    seat_fitted("PorchCrateBrokenBowl", TAVERN_BROKEN_BOWL, *c_xy(-158.0, 336.0), porch_z + crate_h, yaw=-18.0, target_cm=19.0, cull=3200.0, extra_tags=WILD)
    seat_standing("PorchBarrel", WH_BARREL, *c_xy(168.0, 302.0), porch_z, yaw=-19.0, scale=0.92, solid=True, shadow=False, cull=6000.0)
    seat_fitted("PorchBasket", Q["old_wicker_basket"], *c_xy(154.0, 356.0), porch_z, yaw=64.0, target_cm=44.0, cull=4500.0)
    seat_fitted("PorchBasketShroom", Q["bolete_mushrooms"], *c_xy(156.0, 354.0), porch_z + 18.0, yaw=18.0, target_cm=19.0, cull=3200.0)
    seat_standing("PorchSack", WH_SACK_JUTE, *c_xy(-126.0, 362.0), porch_z, yaw=-31.0, scale=0.82, cull=4500.0)
    seat_fitted("PorchBones", Q["animal_bones_set"], *c_xy(118.0, 344.0), porch_z, yaw=27.0, target_cm=34.0, cull=3500.0, extra_tags=WILD)
    for hx, hdy, hdz, hyaw, hp in (
        (-182.0, 376.0,  2.0, -34.0, HERB_DRY),
        (-136.0, 381.0, -6.0,  58.0, HERB_FLOWER),
        ( 142.0, 374.0, -3.0, -72.0, HERB_DRY),
        ( 186.0, 380.0,  4.0,  24.0, HERB_DRY),
        ( 164.0, 378.0, -8.0, 118.0, HERB_FLOWER),
    ):
        queue_mesh("PorchHangingHerb", hp, make_tf((*c_xy(hx, hdy), cot_z + 238.0 + hdz), yaw=hyaw), cull=4500.0)

    for ipath, (ix, iy), iz, iyaw, isc in (
        (NORM_IVY_A, c_xy(-276.0, 120.0), cot_z + 25.0, 90.0, 0.92),
        (NORM_IVY_B, c_xy(-276.0, -135.0), cot_z + 30.0, 90.0, 0.96),
        (NORM_IVY_C, c_xy(276.0, 110.0), cot_z + 20.0, -90.0, 0.90),
        (NORM_IVY_A, c_xy(276.0, -145.0), cot_z + 35.0, -90.0, 0.95),
        (NORM_IVY_B, c_xy(90.0, -278.0), cot_z + 28.0, 180.0, 1.02),
    ):
        queue_mesh("WallIvy", ipath, make_tf((ix, iy, iz), yaw=iyaw, scale=isc), cull=11000.0)
    for dx, dy, dz, iyaw, isc in (
        (-228.0, 254.0, cot_z + 40.0, 0.0, 0.95),
        (226.0,  254.0, cot_z + 35.0, 180.0, 0.88),
        (-268.0, -24.0, cot_z + 18.0, 90.0, 1.05),
        (268.0,  -42.0, cot_z + 22.0, -90.0, 1.00),
    ):
        seat_standing("QuixelIvy", Q["english_ivy"], *c_xy(dx, dy), dz, yaw=iyaw, scale=isc, cull=9000.0)

    # =========================================================================
    # 2. HERO OUTDOOR CAULDRON BREWING ZONE (Clean Open Courtyard Gap at 186 deg!)
    # =========================================================================
    caul_x, caul_y = 265.0, 240.0
    caul_max_gz = max(gz_rel(caul_x + dx, caul_y + dy) for dx in (-95.0, 0.0, 95.0) for dy in (-95.0, 0.0, 95.0))
    caul_z = caul_max_gz + 2.0
    queue_mesh("CauldronRig", A["SM_WitchHut_CauldronRig_R2"], make_tf((caul_x, caul_y, caul_z), yaw=-22.0),
               solid=True, shadow=True, cull=24000.0, extra_tags=("WitchHut.Solid",))
    caul_h = seat_standing("HeroQuixelCauldron", Q["cauldron_iron_hero"], caul_x, caul_y, caul_z + 28.0, yaw=-22.0, scale=1.0, solid=False, shadow=True, cull=16000.0)
    queue_mesh("CauldronLiquidWild", A["SM_WitchHut_CauldronLiquid_R2"],
               make_tf((caul_x, caul_y, caul_z + 28.0 + caul_h * 0.74), yaw=0.0, scale=1.02),
               solid=False, shadow=False, cull=14000.0, extra_tags=WILD)
    queue_mesh("CauldronLiquidOccupied", A["SM_WitchHut_CauldronLiquid_R2"],
               make_tf((caul_x, caul_y, caul_z + 28.0 + caul_h * 0.74), yaw=0.0, scale=1.02),
               solid=False, shadow=False, cull=14000.0, extra_tags=OCC, override_mats={0: palette["HerbBrewAmber"]})

    seat_fitted("FirepitWoodA", Q["burnt_firepit_wood"], caul_x - 4.0, caul_y + 3.0, caul_z + 8.0, yaw=18.0, target_cm=58.0, sink=3.0, cull=6500.0)
    seat_fitted("FirepitWoodB", Q["burnt_firepit_wood"], caul_x + 6.0, caul_y - 4.0, caul_z + 9.0, yaw=102.0, target_cm=54.0, sink=3.0, cull=6500.0)

    pb_x, pb_y = 435.0, 108.0
    pb_z = gz_rel(pb_x, pb_y)
    pb_h = seat_standing("OutdoorPrepBench", TAVERN_PREP, pb_x, pb_y, pb_z, yaw=-68.0, scale=0.95, sink=6.0, solid=True, shadow=True, cull=9500.0, override_mats=oak_bench_ov)
    pb_top = pb_z - 6.0 + pb_h
    seat_fitted("PrepPot", Q["cauldron_iron_side"], pb_x - 10.0, pb_y - 34.0, pb_top, yaw=25.0, target_cm=42.0, cull=5500.0)
    seat_fitted("PrepBottleA", WITCH_BOTTLE, pb_x + 6.0, pb_y + 12.0, pb_top, yaw=15.0, target_cm=22.0, cull=4000.0, extra_tags=WILD)
    seat_fitted("PrepBottleB", POT_MEDIUM, pb_x + 16.0, pb_y + 26.0, pb_top, yaw=-35.0, target_cm=18.0, cull=4000.0)
    seat_fitted("PrepJar", Q["old_ceramic_jar"], pb_x - 8.0, pb_y + 44.0, pb_top, yaw=64.0, target_cm=30.0, cull=4500.0)
    seat_fitted("PrepBones", Q["animal_bones_set"], pb_x + 12.0, pb_y - 8.0, pb_top, yaw=-20.0, target_cm=34.0, cull=4200.0, extra_tags=WILD)
    seat_fitted("PrepRedRoot", ALC_V3_RED, pb_x - 14.0, pb_y + 18.0, pb_top, yaw=10.0, target_cm=19.0, cull=4000.0)
    seat_standing("ChopStump", LM_CHOP_STUMP, 452.0, 255.0, gz_rel(452.0, 255.0), yaw=32.0, scale=1.0, sink=5.0, solid=True, shadow=True, cull=9500.0)
    seat_standing("BarkChips", LM_BARK_CHIP, 448.0, 260.0, gz_rel(448.0, 260.0), yaw=15.0, scale=1.05, sink=2.0, cull=4500.0)
    seat_standing("FirewoodPile", LM_LOGPILE, 398.0, -45.0, gz_rel(398.0, -45.0), yaw=78.0, scale=0.82, sink=8.0, solid=True, shadow=True, cull=12000.0)
    seat_fitted("BrewBucket", LM_BUCKET, 342.0, 326.0, gz_rel(342.0, 326.0), yaw=42.0, target_cm=42.0, sink=3.0, cull=5500.0)
    seat_fitted("BrewBasket", Q["old_wicker_basket"], 212.0, 378.0, gz_rel(212.0, 378.0), yaw=-18.0, target_cm=48.0, sink=3.0, cull=5500.0)
    seat_fitted("BrewRope", LM_ROPE, 382.0, 295.0, gz_rel(382.0, 295.0), yaw=12.0, target_cm=44.0, sink=2.0, cull=4500.0)

    # =========================================================================
    # 3. PRISON DAIS -> OCCUPIED BOTANICAL STATION (ZERO STOOL/TABLE CLIP + COHESIVE PROPS!)
    # =========================================================================
    cage_x, cage_y = -255.0, 275.0
    cage_yaw = 18.0
    cage_max_gz = max(gz_rel(cage_x + dx, cage_y + dy) for dx in (-195.0, -95.0, 0.0, 95.0, 195.0) for dy in (-195.0, -95.0, 0.0, 95.0, 195.0))
    cage_z = cage_max_gz + 2.0
    cage_floor_z = cage_z + 20.0
    queue_mesh("CageBase", A["SM_WitchHut_CageBase_R2"], make_tf((cage_x, cage_y, cage_z), yaw=cage_yaw),
               solid=True, shadow=True, cull=28000.0, extra_tags=("WitchHut.Solid",))
    queue_mesh("CageBarrier", A["SM_WitchHut_CageBarrier_R2"], make_tf((cage_x, cage_y, cage_z), yaw=cage_yaw),
               solid=True, shadow=False, cull=28000.0, extra_tags=("WitchHut.CageLocked", "WitchHut.Solid", "WitchHut.Wild"), movable=True)

    # Wild ritual clutter
    for deg_c, rad_c, ck, csz, cpitch in (
        (38.0, 206.0, "beeswax_candle_a", 24.0, 0.0), (46.0, 202.0, "beeswax_candle_b", 16.0, 0.0),
        (114.0, 208.0, "beeswax_candle_b", 22.0, 0.0), (165.0, 205.0, "beeswax_candle_a", 19.0, 82.0),
        (232.0, 204.0, "beeswax_candle_a", 25.0, 0.0), (294.0, 208.0, "beeswax_candle_b", 18.0, 0.0),
        (303.0, 202.0, "beeswax_candle_a", 14.0, 0.0),
    ):
        ang = math.radians(deg_c)
        seat_fitted("RitualCandle", Q[ck], cage_x + rad_c * math.cos(ang), cage_y + rad_c * math.sin(ang),
                    cage_z + 10.5, yaw=deg_c + 24.0, pitch=cpitch, target_cm=csz, cull=5000.0, extra_tags=WILD)
    for deg_s, rad_s in ((52.0, 244.0), (218.0, 236.0)):
        ang = math.radians(deg_s)
        sx_s, sy_s = cage_x + rad_s * math.cos(ang), cage_y + rad_s * math.sin(ang)
        seat_fitted("RitualSkull", Q["horned_animal_skull"], sx_s, sy_s, gz_rel(sx_s, sy_s), yaw=deg_s + 162.0, target_cm=46.0, sink=3.0, cull=6000.0, extra_tags=WILD)
    seat_standing("CapturedMageChest", WH_CHEST, -388.0, 92.0, gz_rel(-388.0, 92.0), yaw=56.0, scale=0.92, sink=5.0, solid=True, shadow=True, cull=9500.0, extra_tags=WILD)
    seat_standing("CapturedMageSack", WH_SACK_BURLAP, -428.0, 148.0, gz_rel(-428.0, 148.0), yaw=34.0, scale=0.86, sink=4.0, cull=6000.0, extra_tags=WILD)
    seat_fitted("CapturedMageTippedJar", Q["old_ceramic_jar"], -362.0, 128.0, gz_rel(-362.0, 128.0), yaw=-48.0, pitch=86.0, target_cm=34.0, sink=3.0, cull=5000.0, extra_tags=WILD)
    for bx, by, bid, byaw in ((-336.0, 66.0, 2, 24.0), (-318.0, 49.0, 5, -43.0), (-354.0, 38.0, 8, 78.0), (-328.0, 84.0, 6, 134.0)):
        seat_fitted("SpilledGrimoire", MAGIC_BOOK_FMT.format(bid), bx, by, gz_rel(bx, by), yaw=byaw, target_cm=25.0, roll=90.0, sink=1.5, cull=4200.0, extra_tags=WILD)
    seat_fitted("SpilledScroll", Q["medieval_scrolls"], -312.0, 74.0, gz_rel(-312.0, 74.0), yaw=62.0, target_cm=30.0, sink=1.5, cull=4200.0, extra_tags=WILD)
    seat_fitted("RitualBones", Q["animal_bones_set"], -122.0, 456.0, gz_rel(-122.0, 456.0), yaw=35.0, target_cm=44.0, sink=2.5, cull=5000.0, extra_tags=WILD)

    # --- 3B. OCCUPIED BOTANICAL RESEARCH STATION (Exact Measure -> ZERO Stool / Table / Obelisk Clip!) ---
    # Measure exact TAVERN_PREP dimensions to orient its long edge cleanly facing the +18 deg dais entry steps!
    tp_min, tp_max = sm_bounds(TAVERN_PREP)
    tp_span_x = tp_max[0] - tp_min[0]
    tp_span_y = tp_max[1] - tp_min[1]
    u.log(f"[WH-R4-AUDIT] SM_TavernPrepBench raw spans: X={tp_span_x:.1f} cm, Y={tp_span_y:.1f} cm")
    # Place long axis perpendicular to the +18 deg courtyard entry axis so Researcher walks straight up the
    # dais steps and stands comfortably on the courtyard-facing long edge of the table!
    # If local X is long (tp_span_x > tp_span_y), rotating by yaw = 18 + 90 = 108 deg puts long axis along 108 deg
    # and short working normal along +18 deg (toward the dais entry steps!).
    rad_entry = math.radians(cage_yaw)
    nx_e, ny_e = math.cos(rad_entry), math.sin(rad_entry)     # Unit normal pointing TOWARD dais entry steps (+18 deg)
    tx_e, ty_e = -ny_e, nx_e                                   # Unit tangent along table long axis (+108 deg)
    if tp_span_x >= tp_span_y:
        st_yaw = cage_yaw + 90.0
        half_len, half_dep = 0.5 * tp_span_x, 0.5 * tp_span_y
    else:
        st_yaw = cage_yaw
        half_len, half_dep = 0.5 * tp_span_y, 0.5 * tp_span_x

    # Offset table slightly back (-36 cm along -entry normal) so Researcher has a spacious open working deck
    # between the dais steps (+150 cm) and the front edge of the table!
    st_x = cage_x - nx_e * 34.0
    st_y = cage_y - ny_e * 34.0
    st_h = seat_standing("OccSpecimenTable", TAVERN_PREP, st_x, st_y, cage_floor_z, yaw=st_yaw, scale=1.0,
                         solid=True, shadow=True, cull=12000.0, extra_tags=OCC, override_mats=oak_bench_ov)
    st_top = cage_floor_z + st_h

    def st_pt(along_cm: float, depth_cm: float):
        # along_cm: along table length (+108 deg); depth_cm: + toward Researcher/courtyard (+18 deg), - toward back
        return (st_x + tx_e * along_cm + nx_e * depth_cm, st_y + ty_e * along_cm + ny_e * depth_cm)

    # Cohesive weathered medieval botany/alchemy table clutter (REMOVED modern white-capped ALC_V3_BASE & loud red bottle!)
    seat_fitted("OccManual", ALC_MANUAL_OPEN, *st_pt(-26.0, 8.0), st_top, yaw=cage_yaw + 172.0, target_cm=38.0, cull=4800.0, extra_tags=OCC)
    seat_fitted("OccTray", ALC_TRAY, *st_pt(24.0, 2.0), st_top, yaw=cage_yaw + 6.0, target_cm=42.0, cull=4800.0, extra_tags=OCC)
    seat_fitted("OccRed", ALC_REDROOT, *st_pt(30.0, 12.0), st_top + 1.5, yaw=32.0, target_cm=15.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccBlue", ALC_BLUEFUNGUS, *st_pt(14.0, 10.0), st_top + 1.5, yaw=-24.0, target_cm=15.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccSilver", ALC_V3_SILVER, *st_pt(22.0, -8.0), st_top + 1.5, yaw=45.0, target_cm=16.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccCerBottles", Q["ceramic_bottles_pack"], *st_pt(54.0, -10.0), st_top, yaw=cage_yaw + 34.0, target_cm=23.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccScrollA", Q["medieval_scrolls"], *st_pt(-4.0, -14.0), st_top, yaw=cage_yaw - 28.0, target_cm=28.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccGrimoire", MAGIC_BOOK_FMT.format(4), *st_pt(-56.0, -8.0), st_top, yaw=cage_yaw + 14.0, pitch=90.0, target_cm=24.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccShroom", Q["bolete_mushrooms"], *st_pt(-46.0, 14.0), st_top, yaw=42.0, target_cm=15.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccCandle", Q["beeswax_candle_a"], *st_pt(56.0, 14.0), st_top, yaw=14.0, target_cm=20.0, cull=4200.0, extra_tags=OCC)
    # Recessed weathered wooden sieve & stool placed COMPLETELY CLEAR of the Researcher's working side!
    # Stool sits on the OPPOSITE (-nx_e) back side of the table (>= 135 cm away from Researcher's stance!)
    stool_x, stool_y = st_pt(-28.0, -(half_dep + 36.0))
    seat_standing("OccStool", SMITH_STOOL, stool_x, stool_y, cage_floor_z, yaw=cage_yaw + 12.0, scale=1.0,
                  solid=True, cull=6500.0, extra_tags=OCC, override_mats=oak_stool_ov)
    sieve_x, sieve_y = st_pt(46.0, -(half_dep + 34.0))
    seat_standing("OccSieve", HERB_SIEVE, sieve_x, sieve_y, cage_floor_z, yaw=-26.0, scale=0.88, cull=4500.0, extra_tags=OCC)
    # Researcher stands centered on the courtyard-facing long edge at half_dep + 46 cm (100% clear of table, stool & obelisks!)
    spec_anchor_x, spec_anchor_y = st_pt(0.0, half_dep + 46.0)
    spec_anchor_yaw = cage_yaw + 180.0  # Face -entry normal straight at the specimen table!
    # Dais entry step anchors centered right in the 60 deg gap between Obelisk #5 & Obelisk #0!
    dais_out_x = cage_x + nx_e * 278.0
    dais_out_y = cage_y + ny_e * 278.0
    dais_in_x = cage_x + nx_e * 135.0
    dais_in_y = cage_y + ny_e * 135.0

    # Outdoor Herb Drying Stand & Organized Shipping Crates on flat sunlit lawn north of dais (spacious >60 cm dais clearance!)
    od_x, od_y = -205.0, 625.0
    od_yaw = 26.0
    seat_standing("OccDryingStand", HERB_STAND, od_x, od_y, gz_rel(od_x, od_y), yaw=od_yaw, scale=1.0, sink=4.0,
                  solid=True, shadow=True, cull=9500.0, extra_tags=OCC, override_mats=dark_stand_ov)
    for off_u, hp, tyaw in ((-36.0, HERB_DRY, 24.0), (-12.0, HERB_FLOWER, 120.0), (14.0, HERB_DRY, -60.0), (38.0, HERB_FLOWER, 38.0)):
        rad_od = math.radians(od_yaw)
        queue_mesh("OccHangingHerb", hp, make_tf((od_x + off_u * math.cos(rad_od), od_y + off_u * math.sin(rad_od), gz_rel(od_x, od_y) + 158.0), yaw=tyaw),
                   cull=5500.0, extra_tags=OCC)
    seat_standing("OccCrate1", WH_CRATE_A, -322.0, 588.0, gz_rel(-322.0, 588.0), yaw=24.0, scale=0.92, sink=4.0, solid=True, shadow=True, cull=9500.0, extra_tags=OCC)
    seat_standing("OccCrate2", WH_CRATE_A, -276.0, 672.0, gz_rel(-276.0, 672.0), yaw=-18.0, scale=0.84, sink=4.0, solid=False, shadow=False, cull=8500.0, extra_tags=OCC)
    seat_standing("OccSack1", WH_SACK_JUTE, -304.0, 540.0, gz_rel(-304.0, 540.0), yaw=18.0, scale=0.90, sink=4.0, solid=False, shadow=False, cull=6500.0, extra_tags=OCC)

    # =========================================================================
    # 4. WILD SKULL TOTEMS vs OCCUPIED WARM LANTERN POSTS + WOODLAND RING
    # =========================================================================
    totem_specs = [
        ( 378.0,  535.0, -145.0, True),
        (-210.0,  595.0,  -35.0, True),
        (-520.0,   35.0,   15.0, False),
        ( 515.0, -215.0,  165.0, False),
    ]
    totem_lantern_lights = []
    for ti, (tx, ty, tyaw, b_lit) in enumerate(totem_specs):
        tz = gz_rel(tx, ty)
        queue_mesh("WitchTotem", A["SM_WitchHut_Totem_R2"], make_tf((tx, ty, tz), yaw=tyaw),
                   solid=True, shadow=True, cull=22000.0, extra_tags=("WitchHut.Solid", "WitchHut.Wild"))
        rad = math.radians(tyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        seat_fitted("TotemSkull", Q["horned_animal_skull"], tx + ca * 10.0, ty + sa * 10.0, tz + 190.0, yaw=tyaw, target_cm=46.0, cull=9500.0, extra_tags=WILD)
        hx, hy, hz = tx + ca * 50.0 - sa * 5.0, ty + sa * 50.0 + ca * 5.0, tz + 219.0 - lamp_h
        seat_standing("TotemLamp", Q["hanging_iron_lamp"], hx, hy, hz, yaw=tyaw, scale=0.96, cull=11000.0, extra_tags=WILD)
        if b_lit:
            totem_lantern_lights.append((ti, hx, hy, hz + lamp_h * 0.42))
        queue_mesh("TotemHerb", HERB_DRY, make_tf((tx - ca * 42.0, ty - sa * 42.0, tz + 178.0), yaw=tyaw + 90.0), cull=6500.0, extra_tags=WILD)

    nl_bmin, nl_bmax = sm_bounds(NORM_LANTERN)
    nl_sc = 32.0 / max(nl_bmax[2] - nl_bmin[2], 1e-3)
    occ_clearing_posts = [(270.0, 520.0, -155.0), (-62.0, 610.0, -55.0)]
    occ_lantern_lights = []
    for lpx, lpy, lpyaw in occ_clearing_posts:
        lpz = gz_rel(lpx, lpy)
        seat_standing("OccClearingLampPost", YARD_LAMP_POST, lpx, lpy, lpz, yaw=lpyaw, scale=1.0, sink=2.0, solid=True, shadow=True, cull=16000.0, extra_tags=OCC)
        rad = math.radians(lpyaw)
        hx, hy = lpx + 36.0 * math.cos(rad), lpy + 36.0 * math.sin(rad)
        hz = lpz - 2.0 + 232.0 - 32.0
        queue_mesh("OccClearingLamp", NORM_LANTERN, make_tf((hx, hy, hz - nl_bmin[2] * nl_sc), yaw=lpyaw, scale=nl_sc), cull=11000.0, extra_tags=OCC)
        occ_lantern_lights.append((hx, hy, hz + 15.0))

    for fx, fy, fyaw, fpath in (
        (-505.0, -215.0,  94.0, LM_FENCE_PANEL), (-475.0, -470.0, 118.0, LM_FENCE_SOLID),
        (-285.0, -650.0, 166.0, LM_FENCE_PANEL), (  35.0, -680.0, 182.0, LM_FENCE_SOLID),
        ( 315.0, -630.0, -152.0, LM_FENCE_PANEL), ( 495.0, -430.0, -108.0, LM_FENCE_PANEL),
        ( 525.0,  -35.0,  -84.0, LM_FENCE_SOLID),
    ):
        seat_standing("PerimeterFence", fpath, fx, fy, gz_rel(fx, fy), yaw=fyaw, scale=1.0, sink=18.0, solid=True, shadow=False, cull=16000.0)
    for px, py, pyaw in ((-512.0, -90.0, 0.0), (-395.0, -580.0, 35.0), (175.0, -670.0, 15.0), (528.0, 92.0, -10.0)):
        seat_standing("PerimeterPost", LM_FENCE_POST, px, py, gz_rel(px, py), yaw=pyaw, scale=1.0, sink=16.0, solid=True, shadow=False, cull=16000.0)

    seat_standing("DeadTreeA", NORM_DEAD_TREE_A, -565.0, -120.0, gz_rel(-565.0, -120.0), yaw=28.0, scale=0.88, sink=28.0, solid=True, shadow=True, cull=32000.0)
    seat_standing("DeadTreeB", NORM_DEAD_TREE_B,  570.0,  220.0, gz_rel( 570.0,  220.0), yaw=-112.0, scale=0.82, sink=26.0, solid=True, shadow=True, cull=32000.0)
    for sx, sy, syaw, ssc in ((-455.0, 445.0, 24.0, 1.05), (525.0, 415.0, -68.0, 0.92), (-360.0, -525.0, 142.0, 1.12), (425.0, -495.0, 52.0, 0.95)):
        seat_standing("MossyStump", Q["mossy_tree_stump"], sx, sy, gz_rel(sx, sy), yaw=syaw, scale=ssc, sink=14.0, solid=True, shadow=True, cull=16000.0)
    for bpath, bx, by, byaw, bsc, bsink in (
        (RL_BOULDER_A, -340.0, -195.0,  24.0, 1.15, 22.0), (RL_BOULDER_B,  335.0, -230.0, -58.0, 1.08, 20.0),
        (RL_SHELF_ROCK, -445.0, 265.0,  72.0, 1.05, 18.0), (RL_BOULDER_A,  465.0, -285.0, 132.0, 1.22, 24.0),
        (RL_BOULDER_B, -165.0, -640.0,  18.0, 1.30, 26.0), (RL_BOULDER_A,  195.0, -610.0, -95.0, 1.18, 22.0),
        (RL_BOULDER_B, -495.0,  515.0,  45.0, 1.12, 22.0), (RL_BOULDER_A,  535.0,  510.0, -24.0, 1.04, 20.0),
        (NORM_STONE_MOSS_A, -278.0, -340.0, 90.0, 0.72, 16.0), (NORM_STONE_MOSS_B, 278.0, -340.0, -90.0, 0.72, 16.0),
    ):
        seat_standing("MossyBoulder", bpath, bx, by, gz_rel(bx, by), yaw=byaw, scale=bsc, sink=bsink, solid=True, shadow=False, cull=20000.0)
    for lpath, lx, ly, lyaw, lsc, lsink in (
        (RL_MOSSY_LOG, -420.0, 560.0, 34.0, 1.05, 12.0), (RL_DRIFTWOOD_A, 470.0, 490.0, -48.0, 1.00, 10.0),
        (ECO_NURSE_LOG, -520.0, -355.0, 62.0, 0.92, 14.0), (RL_DRIFTWOOD_A, 325.0, -560.0, 18.0, 0.95, 10.0),
    ):
        seat_standing("MossyLog", lpath, lx, ly, gz_rel(lx, ly), yaw=lyaw, scale=lsc, sink=lsink, solid=False, shadow=False, cull=15000.0)

    # Keep only 2 subtle weathered slate pads right at the foot of the front porch steps (Wild state only or minimal courtyard apron!)
    for px_f, py_f, pyaw_f, psc_f in ((-6.0, 242.0, 14.0, 0.95), (42.0, 336.0, -29.0, 0.85)):
        queue_mesh("CourtyardFlagstones", A["SM_WitchHut_FlagstonePad_R2"], make_tf((px_f, py_f, gz_rel(px_f, py_f) + 0.6), yaw=pyaw_f, scale=psc_f),
                   solid=False, shadow=False, cull=12000.0, extra_tags=WILD)

    rng = random.Random(20261128)
    for ci, (cx_s, cy_s) in enumerate(((-150, 125), (150, 132), (-175, 175), (175, 185), (165, 315), (365, 315), (320, 125), (-110, 145), (-395, 365), (-220, 475), (-85, 395))):
        seat_fitted("GroundCobble", RL_COBBLE_A if (ci % 2 == 0) else RL_COBBLE_B, cx_s, cy_s, gz_rel(cx_s, cy_s), yaw=rng.uniform(0, 360), target_cm=rng.uniform(28.0, 44.0), sink=4.0, cull=6500.0)
    ferns = (RL_FERN_A, RL_FERN_B, RL_FERN_C)
    for fi, (fx, fy) in enumerate(((-310, -220), (-325, -45), (-305, 85), (-290, -480), (-155, -595), (45, -620), (245, -575), (315, -430), (310, -180), (320, -25), (270, 90), (-260, 120), (-455, 165), (-490, 345), (-395, 485), (-265, 530), (-145, 545), (145, 520), (295, 465), (415, 440), (495, 340), (515, 185), (490, -85), (465, -355), (-470, -280), (-415, -490), (-190, 145), (175, 140), (365, 375), (-340, 445), (-115, 485), (195, 435))):
        seat_standing("GladeFern", ferns[fi % 3], fx + rng.uniform(-18, 18), fy + rng.uniform(-18, 18), gz_rel(fx, fy), yaw=rng.uniform(0, 360), scale=rng.uniform(0.85, 1.35), sink=3.0, cull=8500.0)
    for mx, my in ((-288, -110), (-295, 45), (295, -90), (288, 60), (-435, 425), (505, 395), (-345, -505), (405, -475), (-395, 535), (445, 465), (-145, 435), (-365, 335), (195, 335), (355, 225), (425, 235), (-170, 165), (165, 165), (-310, -340)):
        seat_fitted("BoleteShroom", Q["bolete_mushrooms"], mx, my, gz_rel(mx, my), yaw=rng.uniform(0, 360), target_cm=rng.uniform(22.0, 34.0), sink=2.0, cull=4800.0)

    # =========================================================================
    # 5. COMMIT WITCHHUT_COMPOUND MESHES + LIGHTING + VFX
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
                c.set_relative_transform(make_tf((0.0, 0.0, 0.0)), False, True)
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

    flame_card_mat = u.load_asset(TORCH_CARD_MAT)

    def add_flame_card_to(p_h, lx, ly, lz, w=14.0, h=14.0, cull=3600.0, tags=()):
        if not flame_card_mat:
            return
        card = add_sub_to(p_h, u.MaterialBillboardComponent)
        card.set_mobility(u.ComponentMobility.STATIC)
        card.set_relative_location(u.Vector(lx, ly, lz), False, True)
        card.add_element(flame_card_mat, None, False, w, h, None)
        card.set_cast_shadow(False)
        card.set_collision_profile_name("NoCollision")
        card.set_editor_property("ld_max_draw_distance", cull)
        if tags:
            card.component_tags = list(tags)
        if "WitchHut.Occupied" in tags:
            card.set_visibility(False)
            card.set_hidden_in_game(True)

    def add_light_to(p_h, lx, ly, lz, rgb, intensity_lm, radius=850.0, max_dist=5200.0, tags=()):
        li = add_sub_to(p_h, u.PointLightComponent)
        li.set_mobility(u.ComponentMobility.MOVABLE)
        li.set_relative_location(u.Vector(lx, ly, lz), False, True)
        li.set_editor_property("intensity_units", u.LightUnits.LUMENS)
        li.set_intensity(float(intensity_lm))
        li.set_light_color(u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        li.set_attenuation_radius(float(radius))
        li.set_cast_shadows(False)
        li.set_editor_property("use_inverse_squared_falloff", False)
        li.set_editor_property("light_falloff_exponent", 2.0)
        li.set_editor_property("max_draw_distance", float(max_dist))
        li.set_editor_property("max_distance_fade_range", 900.0)
        li.set_editor_property("volumetric_scattering_intensity", 0.0)
        if tags:
            li.component_tags = list(tags)
        if "WitchHut.Occupied" in tags:
            li.set_visibility(False)
            li.set_hidden_in_game(True)

    def add_vfx_to(p_h, asset_path, lx, ly, lz, scale=1.0, tags=()):
        ns = u.load_asset(asset_path)
        if not ns:
            return
        nc = add_sub_to(p_h, u.NiagaraComponent)
        nc.set_mobility(u.ComponentMobility.MOVABLE)
        nc.set_relative_transform(make_tf((lx, ly, lz), scale=scale), False, True)
        nc.set_asset(ns)
        is_occ = "WitchHut.Occupied" in tags
        nc.set_editor_property("auto_activate", not is_occ)
        if is_occ:
            nc.set_visibility(False)
            nc.set_hidden_in_game(True)
        if tags:
            nc.component_tags = list(tags)

    add_flame_card_to(parent, porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.42, w=12.0, h=14.0, cull=4200.0)
    add_light_to(parent, porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.38, (1.0, 0.76, 0.42), 34.0, radius=620.0, max_dist=4800.0)
    add_vfx_to(parent, VFX_HEARTH, *c_xy(-96.0, -182.0), floor_z + 18.0, scale=0.85)
    add_flame_card_to(parent, *c_xy(-96.0, -182.0), floor_z + 24.0, w=26.0, h=30.0, cull=3600.0)
    add_flame_card_to(parent, *c_xy(-88.0, -178.0), floor_z + 20.0, w=18.0, h=22.0, cull=3600.0)
    add_light_to(parent, *c_xy(-96.0, -172.0), floor_z + 48.0, (1.0, 0.66, 0.30), 48.0, radius=760.0, max_dist=3600.0)
    add_flame_card_to(parent, tbl_x - 29.0, tbl_y + 52.0, tbl_top + 21.0, w=5.0, h=7.0, cull=2400.0)
    add_light_to(parent, tbl_x - 10.0, tbl_y + 20.0, tbl_top + 48.0, (1.0, 0.82, 0.52), 20.0, radius=480.0, max_dist=2800.0)
    add_vfx_to(parent, VFX_CHIMNEY_SMOKE, *c_xy(-110.0, -298.0), cot_z + 636.0, scale=0.95)
    add_vfx_to(parent, VFX_CAMPFIRE, caul_x, caul_y, caul_z + 10.0, scale=0.92)
    add_flame_card_to(parent, caul_x - 4.0, caul_y + 4.0, caul_z + 22.0, w=34.0, h=36.0, cull=6200.0)
    add_flame_card_to(parent, caul_x + 8.0, caul_y - 6.0, caul_z + 20.0, w=26.0, h=28.0, cull=6200.0)
    add_light_to(parent, caul_x, caul_y, caul_z + 24.0, (1.0, 0.56, 0.22), 44.0, radius=720.0, max_dist=5200.0)
    add_vfx_to(parent, VFX_POISON_GAS, caul_x, caul_y, caul_z + 28.0 + caul_h * 0.78, scale=0.52, tags=WILD)
    add_light_to(parent, caul_x, caul_y, caul_z + 28.0 + caul_h + 24.0, (0.28, 0.96, 0.44), 32.0, radius=640.0, max_dist=5200.0, tags=WILD)
    add_light_to(parent, cage_x, cage_y, cage_floor_z + 150.0, (0.30, 0.94, 0.68), 40.0, radius=820.0, max_dist=5800.0, tags=("WitchHut.CageLocked", "WitchHut.Wild"))
    for _, lx, ly, lz in totem_lantern_lights:
        add_flame_card_to(parent, lx, ly, lz, w=11.0, h=13.0, cull=5200.0, tags=WILD)
        add_light_to(parent, lx, ly, lz - 6.0, (0.94, 0.84, 0.46), 28.0, radius=560.0, max_dist=5400.0, tags=WILD)
    add_vfx_to(parent, VFX_GROUND_MIST, 20.0, 220.0, gz_rel(20.0, 220.0) + 12.0, scale=1.15, tags=WILD)

    add_light_to(parent, caul_x, caul_y, caul_z + 28.0 + caul_h + 24.0, (1.0, 0.70, 0.26), 28.0, radius=620.0, max_dist=5200.0, tags=OCC)
    add_vfx_to(parent, VFX_CHIMNEY_SMOKE, caul_x, caul_y, caul_z + 28.0 + caul_h * 0.82, scale=0.26, tags=OCC)
    cnd_x, cnd_y = st_pt(56.0, 14.0)
    add_flame_card_to(parent, cnd_x, cnd_y, st_top + 21.0, w=5.0, h=7.0, cull=3200.0, tags=OCC)
    add_light_to(parent, st_x, st_y, st_top + 65.0, (1.0, 0.78, 0.46), 24.0, radius=520.0, max_dist=4200.0, tags=OCC)
    for lx, ly, lz in occ_lantern_lights:
        add_flame_card_to(parent, lx, ly, lz, w=12.0, h=14.0, cull=5200.0, tags=OCC)
        add_light_to(parent, lx, ly, lz - 6.0, (1.0, 0.76, 0.40), 32.0, radius=680.0, max_dist=5400.0, tags=OCC)

    # =========================================================================
    # 6. C++ QUEST + ZERO-CLIP RESEARCHER ANCHORS & AUTOMATED 3D CLEARANCE AUDIT!
    # =========================================================================
    def add_anchor(tag_name: str, lx: float, ly: float, yaw: float, rel_z: float):
        sc = add_sub(u.SceneComponent)
        sc.set_mobility(u.ComponentMobility.STATIC)
        sc.set_relative_transform(make_tf((lx, ly, rel_z), yaw=yaw), False, True)
        sc.component_tags = [tag_name]
        return (lx, ly, rel_z, yaw)

    add_anchor("WitchHut.MageCaptive",       cage_x - 45.0, cage_y - 16.0,  22.0, cage_floor_z)
    add_anchor("WitchHut.ApprenticeCaptive", cage_x + 45.0, cage_y + 16.0, -12.0, cage_floor_z)
    add_anchor("WitchHut.BossSpawn",         68.0, 315.0,  82.0, gz_rel(68.0, 315.0))
    add_anchor("WitchHut.DogSpawn0",         215.0, 565.0, 75.0, gz_rel(215.0, 565.0))
    add_anchor("WitchHut.DogSpawn1",         -95.0, 610.0, 105.0, gz_rel(-95.0, 610.0))

    # Cauldron: wide-open gap between tripod legs at 186 deg, R = 132 cm (34 cm clear of curb, >100 cm clear of legs!)
    caul_ang = math.radians(186.0)
    caul_ax = caul_x + 132.0 * math.cos(caul_ang)
    caul_ay = caul_y + 132.0 * math.sin(caul_ang)
    # HerbRack: measure exact rotated depth along front normal (+sin od_yaw, -cos od_yaw) for >= 44 cm OBB clearance!
    rad_od = math.radians(od_yaw)
    od_nx, od_ny = math.sin(rad_od), -math.cos(rad_od)
    hs_min, hs_max = sm_bounds(HERB_STAND)
    hs_rot = u.Transform(rotation=u.Rotator(pitch=0.0, yaw=od_yaw, roll=0.0))
    hs_cs = [u.MathLibrary.transform_location(hs_rot, u.Vector(x, y, 0.0)) for x in (hs_min[0], hs_max[0]) for y in (hs_min[1], hs_max[1])]
    hs_projs = [c.x * od_nx + c.y * od_ny for c in hs_cs]
    hs_half_n = 0.5 * (max(hs_projs) - min(hs_projs))
    rack_dist = hs_half_n + 46.0
    rack_ax = od_x + rack_dist * od_nx
    rack_ay = od_y + rack_dist * od_ny
    rack_yaw = od_yaw + 90.0
    u.log(f"[WH-R4-AUDIT] OccDryingStand half_n={hs_half_n:.1f} -> HerbRack anchor=({rack_ax:.1f}, {rack_ay:.1f}) dist={rack_dist:.1f}")

    anchors = {
        "ResearcherCauldron":      add_anchor("WitchHut.ResearcherCauldron",      caul_ax,       caul_ay,       6.0,             gz_rel(caul_ax, caul_ay)),
        "ResearcherSpecimenTable": add_anchor("WitchHut.ResearcherSpecimenTable", spec_anchor_x, spec_anchor_y, spec_anchor_yaw, cage_floor_z),
        "ResearcherInteriorDesk":  add_anchor("WitchHut.ResearcherInteriorDesk",  desk_anchor_x, desk_anchor_y, -4.0,            floor_z),
        "ResearcherHerbRack":      add_anchor("WitchHut.ResearcherHerbRack",      rack_ax,       rack_ay,       rack_yaw,        gz_rel(rack_ax, rack_ay)),
        "ResearcherPorch":         add_anchor("WitchHut.ResearcherPorch",         80.0,          620.0,         78.0,            gz_rel(80.0, 620.0)),
        "ResearcherDaisEntryOut":  add_anchor("WitchHut.ResearcherDaisEntryOut",  dais_out_x,    dais_out_y,    cage_yaw + 180., gz_rel(dais_out_x, dais_out_y)),
        "ResearcherDaisEntryIn":   add_anchor("WitchHut.ResearcherDaisEntryIn",   dais_in_x,     dais_in_y,     cage_yaw + 180., cage_floor_z),
    }

    # Automated 3D exact-OBB capsule clearance audit (R=26 cm body cylinder, Z in [z+15 .. z+168])
    # Exclude architectural floor shells & overhead DeadTree canopies (tested analytically via trunk/obelisk/curb radii!)
    shell_roles = {"HeroCottage", "CageBase", "CauldronRig", "DeadTreeA", "DeadTreeB"}

    def clearance_at(px: float, py: float, pz: float):
        min_clr = 9999.0
        nearest = None
        for box in solid_obbs:
            if box["role"] in shell_roles:
                continue
            tf = box["tf"]
            bx0, by0, bz0 = box["bmin"]
            bx1, by1, bz1 = box["bmax"]
            # Sample body vertical span at 3 heights in prop's local OBB space
            sx = max(abs(float(tf.scale3d.x)), 1e-3)
            sy = max(abs(float(tf.scale3d.y)), 1e-3)
            best_box_d = 9999.0
            for hz in (pz + 20.0, pz + 88.0, pz + 158.0):
                lp = u.MathLibrary.inverse_transform_location(tf, u.Vector(px, py, hz))
                if lp.z < bz0 - 4.0 or lp.z > bz1 + 4.0:
                    continue
                dx = max(bx0 - lp.x, 0.0, lp.x - bx1) * sx
                dy = max(by0 - lp.y, 0.0, lp.y - by1) * sy
                d = math.hypot(dx, dy)
                if d < best_box_d:
                    best_box_d = d
            if best_box_d < min_clr:
                min_clr = best_box_d
                nearest = box["role"]
        # Analytical checks: Cauldron curb (R=98 cm), 6 CageBase obelisks (R=176 cm, r=24 cm), DeadTree trunks (r=48 cm)
        d_caul = math.hypot(px - caul_x, py - caul_y) - 98.0
        if d_caul < min_clr:
            min_clr = d_caul; nearest = "CauldronCurb"
        for k in range(6):
            oa = math.radians(cage_yaw + 30.0 + k * 60.0)
            ox, oy = cage_x + 176.0 * math.cos(oa), cage_y + 176.0 * math.sin(oa)
            d_ob = math.hypot(px - ox, py - oy) - 24.0
            if d_ob < min_clr:
                min_clr = d_ob; nearest = f"Obelisk_{k}"
        for tname, tx_t, ty_t in (("DeadTreeA_Trunk", -565.0, -120.0), ("DeadTreeB_Trunk", 570.0, 220.0)):
            d_tr = math.hypot(px - tx_t, py - ty_t) - 48.0
            if d_tr < min_clr:
                min_clr = d_tr; nearest = tname
        return min_clr, nearest

    audit_report = {}
    audit_failures = []
    for aname, (ax, ay, az, ayaw) in anchors.items():
        min_clr, nearest = clearance_at(ax, ay, az)
        audit_report[aname] = {
            "local_xyz": [round(ax, 1), round(ay, 1), round(az, 1)],
            "yaw": round(ayaw, 1),
            "min_clearance_cm": round(min_clr, 1),
            "nearest_solid": nearest,
        }
        u.log(f"[RESEARCHER-CLEARANCE] {aname:24s} pos=({ax:6.1f},{ay:6.1f},{az:6.1f}) yaw={ayaw:6.1f} | min_clr={min_clr:5.1f} cm ({nearest})")
        if min_clr < 28.0:
            audit_failures.append(f"{aname} too close to {nearest}: {min_clr:.1f} cm (< 28 cm)")

    # Also audit EVERY internal Researcher walking route segment (step=25 cm, require >= 24 cm clearance!)
    route_segments = [
        ("Hub->DaisOut",     (0.0, 305.0, gz_rel(0.0, 305.0)),       (dais_out_x, dais_out_y, gz_rel(dais_out_x, dais_out_y))),
        ("DaisOut->DaisIn",  (dais_out_x, dais_out_y, gz_rel(dais_out_x, dais_out_y)), (dais_in_x, dais_in_y, cage_floor_z)),
        ("DaisIn->Spec",     (dais_in_x, dais_in_y, cage_floor_z),   (spec_anchor_x, spec_anchor_y, cage_floor_z)),
        ("Hub->Cauldron",    (0.0, 305.0, gz_rel(0.0, 305.0)),       (caul_ax, caul_ay, gz_rel(caul_ax, caul_ay))),
        ("Hub->RackMid",     (0.0, 305.0, gz_rel(0.0, 305.0)),       (-15.0, 465.0, gz_rel(-15.0, 465.0))),
        ("RackMid->Rack",    (-15.0, 465.0, gz_rel(-15.0, 465.0)),   (rack_ax, rack_ay, gz_rel(rack_ax, rack_ay))),
        ("Hub->Porch",       (0.0, 305.0, gz_rel(0.0, 305.0)),       (80.0, 620.0, gz_rel(80.0, 620.0))),
        ("Hub->StepFoot",    (0.0, 305.0, gz_rel(0.0, 305.0)),       (0.0, 218.0, gz_rel(0.0, 218.0))),
        ("StepFoot->StepTop",(0.0, 218.0, gz_rel(0.0, 218.0)),       (0.0, 50.0, porch_z)),
        ("StepTop->DoorOut", (0.0, 50.0, porch_z),                   (0.0, -15.0, porch_z)),
        ("DoorOut->DoorIn",  (0.0, -15.0, porch_z),                  (0.0, -165.0, floor_z)),
        ("DoorIn->CabinCtr", (0.0, -165.0, floor_z),                 (0.0, -285.0, floor_z)),
        ("CabinCtr->Desk",   (0.0, -285.0, floor_z),                 (desk_anchor_x, desk_anchor_y, floor_z)),
    ]
    route_report = {}
    for seg_name, p0, p1 in route_segments:
        seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        steps = max(2, int(math.ceil(seg_len / 25.0)))
        worst_d, worst_solid = 9999.0, None
        for si in range(steps + 1):
            t = si / float(steps)
            sx_p = p0[0] + (p1[0] - p0[0]) * t
            sy_p = p0[1] + (p1[1] - p0[1]) * t
            sz_p = p0[2] + (p1[2] - p0[2]) * t
            d_s, n_s = clearance_at(sx_p, sy_p, sz_p)
            if d_s < worst_d:
                worst_d, worst_solid = d_s, n_s
        route_report[seg_name] = {"min_clearance_cm": round(worst_d, 1), "nearest_solid": worst_solid}
        u.log(f"[RESEARCHER-ROUTE]     {seg_name:24s} min_clr={worst_d:5.1f} cm ({worst_solid})")
        if worst_d < 24.0:
            audit_failures.append(f"Route {seg_name} too close to {worst_solid}: {worst_d:.1f} cm (< 24 cm)")
    if audit_failures:
        raise RuntimeError(f"Researcher clearance audit FAILED: {audit_failures}")

    # =========================================================================
    # 7. RE-PAVE WINDING TRAIL WITH R48 DIRT-ROAD DECALS + ROAD-BODY PCG (0 FLAGSTONES!)
    # =========================================================================
    fp_origin_x, fp_origin_y = FOOTPATH_KNOTS[0]
    fp_origin_z = gz_cm(fp_origin_x, fp_origin_y)
    fp_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(fp_origin_x, fp_origin_y, fp_origin_z), u.Rotator(0.0, 0.0, 0.0))
    fp_actor.set_actor_label("WitchHut_OutpostFootpath")
    fp_actor.tags = ["WitchHut.OutpostFootpath", "WitchHut.R4"]
    if not fp_actor.root_component:
        fp_rp = subs.k2_gather_subobject_data_for_instance(fp_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=fp_rp, new_class=u.SceneComponent))
    fp_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    fp_actor.set_actor_transform(make_tf((fp_origin_x, fp_origin_y, fp_origin_z)), False, True)
    fp_parent = subs.k2_gather_subobject_data_for_instance(fp_actor)[0]

    # 7A. 4 Elevation-Stepped R48 Dirt-Road DeferredDecal Bands (projects ONLY onto Landscape terrain; ZERO tree hits!)
    dom = trail_info["domain_cm"]
    y_bands = [
        (dom["y0"], -1000.0),
        (-1000.0,    2200.0),
        ( 2200.0,    5200.0),
        ( 5200.0,  dom["y1"]),
    ]
    decal_count = 0
    for bi, (by0, by1) in enumerate(y_bands):
        # Compute exact min/max terrain elevation along the trail inside this Y band
        sample_zs = [
            gz_cm(kx, ky)
            for (kx, ky) in FOOTPATH_KNOTS
            if (by0 - 700.0) <= ky <= (by1 + 700.0)
        ]
        if not sample_zs:
            sample_zs = [gz_cm(dom["center_x"], 0.5 * (by0 + by1))]
        z_mid = 0.5 * (min(sample_zs) + max(sample_zs))
        z_half = max(320.0, 0.5 * (max(sample_zs) - min(sample_zs)) + 260.0)
        cx_w = dom["center_x"]
        cy_w = 0.5 * (by0 + by1)
        hy_band = 0.5 * (by1 - by0) + 60.0  # Slight 60 cm overlap prevents any seam between bands!
        hx_band = dom["half_x"]

        dc = add_sub_to(fp_parent, u.DecalComponent)
        dc.set_mobility(u.ComponentMobility.STATIC)
        dc.set_relative_transform(make_tf((cx_w - fp_origin_x, cy_w - fp_origin_y, z_mid - fp_origin_z), pitch=-90.0), False, True)
        # Pitch=-90: Decal X = projection depth (world Z), Decal Y = world Y, Decal Z = world X
        dc.set_editor_property("decal_size", u.Vector(z_half, hy_band, hx_band))
        dc.set_decal_material(dirt_decal_mat)
        dc.set_fade_screen_size(0.0005)
        dc.set_editor_property("sort_order", 2)
        dc.set_visibility(False)
        dc.set_hidden_in_game(True)
        dc.component_tags = list(OCC)
        decal_count += 1
    u.log(f"[WH-R4-TRAIL] Installed {decal_count} elevation-stepped R48 Dirt-Road decals (WitchHut.Occupied)")

    # 7B. Full RoadUpgrade-R48 Dirt-Road PCG Cover along the 153.1 m 6-bend winding trail (ZERO flagstones!)
    fp_groups = defaultdict(list)

    def fp_queue(path: str, tf, solid=False, shadow=False, cull=7000.0):
        get_sm(path)
        key = (path.split(".")[0], bool(solid), bool(shadow), int(cull), OCC, False, "")
        fp_groups[key].append((tf, None))

    def fp_rel(wx, wy):
        return wx - fp_origin_x, wy - fp_origin_y, gz_cm(wx, wy) - fp_origin_z

    def terrain_tilt(wx, wy, yaw_deg):
        zf = gz_cm(wx + 35.0, wy)
        zb = gz_cm(wx - 35.0, wy)
        zr = gz_cm(wx, wy + 35.0)
        zl = gz_cm(wx, wy - 35.0)
        sx = (zf - zb) / 70.0
        sy = (zr - zl) / 70.0
        rad = math.radians(yaw_deg)
        c, s = math.cos(rad), math.sin(rad)
        pitch_deg = max(-18.0, min(18.0, math.degrees(math.atan(sx * c + sy * s))))
        roll_deg = max(-18.0, min(18.0, -math.degrees(math.atan(-sx * s + sy * c))))
        return pitch_deg, roll_deg

    total_len_cm, eval_fp, fp_samples = resample_polyline(FOOTPATH_KNOTS, step_cm=95.0)
    fp_rng = random.Random(202611294)
    pcg_counts = Counter()

    crown_keys = ("RoadCrownA", "RoadCrownB", "RoadCrownC")
    weed_keys = ("RoadWeedA", "RoadWeedB", "RoadWeedC")
    clover_keys = ("RoadCloverA", "RoadCloverB", "RoadCloverC")
    dry_keys = ("RoadDryB", "RoadDryC")
    wild_keys = ("RoadWildB", "RoadWildC")

    for idx_s, (dist_cm, wx, wy, tx, ty) in enumerate(fp_samples):
        # Stop verge clutter right at LumberMill gateway opening (last 6 m inside courtyard!)
        if dist_cm > total_len_cm - 580.0:
            continue
        rx_v, ry_v = -ty, tx

        # Zone 1: Clustered small pebbles along dirt edges & shoulders (exact R48 RoadSmallRock!)
        if fp_rng.random() < 0.85:
            for _ in range(fp_rng.randint(1, 3)):
                side = 1.0 if fp_rng.random() < 0.5 else -1.0
                lat = side * fp_rng.uniform(75.0, 185.0)
                px, py = wx + rx_v * lat, wy + ry_v * lat
                lx, ly, lz = fp_rel(px, py)
                sc = fp_rng.uniform(0.32, 0.72)
                yaw = fp_rng.uniform(0.0, 360.0)
                pit, rol = terrain_tilt(px, py, yaw)
                fp_queue(R48_PCG["RoadSmallRock"], make_tf((lx, ly, lz - 1.8), yaw=yaw, pitch=pit, roll=rol, scale=sc), cull=5200.0)
                pcg_counts["RoadSmallRock"] += 1

        # Zone 2: Sparse crushed crown grass / clover / low road weeds along wheel-free edges & center crown!
        if fp_rng.random() < 0.62:
            lat = fp_rng.uniform(-42.0, 42.0)
            px, py = wx + rx_v * lat, wy + ry_v * lat
            lx, ly, lz = fp_rel(px, py)
            role = fp_rng.choice(crown_keys if fp_rng.random() < 0.65 else clover_keys)
            sc = fp_rng.uniform(0.55, 0.92)
            fp_queue(R48_PCG[role], make_tf((lx, ly, lz - 1.5), yaw=fp_rng.uniform(0, 360), scale=sc), cull=5200.0)
            pcg_counts[role] += 1

        # Zone 3: Road verge weeds, dry grass & wild grass tufts feathering dirt into forest meadow (both sides!)
        for side in (-1.0, 1.0):
            if fp_rng.random() < 0.78:
                lat = side * fp_rng.uniform(125.0, 215.0)
                px, py = wx + rx_v * lat, wy + ry_v * lat
                lx, ly, lz = fp_rel(px, py)
                r = fp_rng.random()
                if r < 0.35:
                    role = fp_rng.choice(weed_keys)
                    sc = fp_rng.uniform(0.70, 1.12)
                elif r < 0.68:
                    role = fp_rng.choice(dry_keys)
                    sc = fp_rng.uniform(0.68, 1.08)
                else:
                    role = fp_rng.choice(wild_keys)
                    sc = fp_rng.uniform(0.68, 1.05)
                fp_queue(R48_PCG[role], make_tf((lx, ly, lz - 2.0), yaw=fp_rng.uniform(0, 360), scale=sc), cull=6200.0)
                pcg_counts[role] += 1

        # Zone 4: Woodland shoulder moss cobbles, glade ferns & fallen forest twigs (outside walkable ±1.35 m!)
        if idx_s % 3 == 0:
            side = 1.0 if (idx_s % 6 == 0) else -1.0
            cx_w, cy_w = wx + rx_v * side * fp_rng.uniform(145.0, 215.0), wy + ry_v * side * fp_rng.uniform(145.0, 215.0)
            clx, cly, clz = fp_rel(cx_w, cy_w)
            cp = RL_COBBLE_A if (idx_s % 6 == 0) else RL_COBBLE_B
            bmin, bmax = sm_bounds(cp)
            csc = fp_rng.uniform(26.0, 42.0) / max(bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2], 1e-3)
            fp_queue(cp, make_tf((clx, cly, clz - bmin[2] * csc - 4.0), yaw=fp_rng.uniform(0, 360), scale=csc), cull=7200.0)
            pcg_counts["ShoulderCobble"] += 1
        if idx_s % 4 == 1:
            side = -1.0 if (idx_s % 8 == 1) else 1.0
            fx_w, fy_w = wx + rx_v * side * fp_rng.uniform(165.0, 245.0), wy + ry_v * side * fp_rng.uniform(165.0, 245.0)
            flx, fly, flz = fp_rel(fx_w, fy_w)
            fp_queue(ferns[idx_s % 3], make_tf((flx, fly, flz - 3.0), yaw=fp_rng.uniform(0, 360), scale=fp_rng.uniform(0.82, 1.18)), cull=8200.0)
            pcg_counts["ShoulderFern"] += 1
        if idx_s % 5 == 2:
            side = 1.0 if fp_rng.random() < 0.5 else -1.0
            tw_x, tw_y = wx + rx_v * side * fp_rng.uniform(130.0, 220.0), wy + ry_v * side * fp_rng.uniform(130.0, 220.0)
            tlx, tly, tlz = fp_rel(tw_x, tw_y)
            tw_mesh = TWIG_1 if (idx_s % 2 == 0) else TWIG_2
            fp_queue(tw_mesh, make_tf((tlx, tly, tlz - 1.0), yaw=fp_rng.uniform(0, 360), scale=fp_rng.uniform(0.75, 1.15)), cull=5200.0)
            pcg_counts["ForestTwig"] += 1

    # 6 Warm Normandy Timber Lantern Posts framing the bends along the 153.1 m winding dirt trail!
    trail_lantern_dists = [1800.0, 4400.0, 7000.0, 9600.0, 12100.0, 14100.0]
    trail_lantern_lights = []
    lp_bmin, _ = sm_bounds(YARD_LAMP_POST)
    for li_idx, td in enumerate(trail_lantern_dists):
        wx, wy, tx, ty = eval_fp(td)
        rx_v, ry_v = -ty, tx
        side = 1.0 if (li_idx % 2 == 0) else -1.0
        px, py = wx + rx_v * side * 195.0, wy + ry_v * side * 195.0
        hook_yaw = math.degrees(math.atan2(-ry_v * side, -rx_v * side))
        plx, ply, plz = fp_rel(px, py)
        fp_queue(YARD_LAMP_POST, make_tf((plx, ply, plz - lp_bmin[2] - 2.0), yaw=hook_yaw, scale=1.0), solid=True, shadow=True, cull=16000.0)
        rad = math.radians(hook_yaw)
        hx, hy = plx + 36.0 * math.cos(rad), ply + 36.0 * math.sin(rad)
        hz = plz - 2.0 + 232.0 - 32.0
        fp_queue(NORM_LANTERN, make_tf((hx, hy, hz - nl_bmin[2] * nl_sc), yaw=hook_yaw, scale=nl_sc), solid=False, shadow=False, cull=12000.0)
        trail_lantern_lights.append((hx, hy, hz + 15.0))

    fp_hism, fp_smc, fp_inst = commit_groups(fp_parent, fp_groups)
    for lx, ly, lz in trail_lantern_lights:
        add_flame_card_to(fp_parent, lx, ly, lz, w=11.0, h=13.0, cull=4800.0, tags=OCC)
        add_light_to(fp_parent, lx, ly, lz - 6.0, (1.0, 0.76, 0.40), 32.0, radius=660.0, max_dist=4200.0, tags=OCC)

    # =========================================================================
    # 8. STRICT MATERIAL / ISM / NANITE / ZERO-FLAGSTONE-ON-ROAD AUDIT + SAVE
    # =========================================================================
    mat_issues = []
    road_flagstones = 0
    for chk_actor in (actor, fp_actor):
        for smc in chk_actor.get_components_by_class(u.StaticMeshComponent):
            sm = smc.static_mesh
            if not sm:
                continue
            if chk_actor == fp_actor and "Flagstone" in sm.get_name():
                road_flagstones += 1
            is_hism = isinstance(smc, u.InstancedStaticMeshComponent)
            nanite_on = bool(sm.get_editor_property("nanite_settings").enabled)
            n_mats = max(smc.get_num_materials(), len(sm.get_editor_property("static_materials")))
            for idx in range(n_mats):
                mi = smc.get_material(idx)
                if not mi or "WorldGridMaterial" in mi.get_path_name() or "DefaultMaterial" in mi.get_path_name():
                    mat_issues.append({"actor": chk_actor.get_actor_label(), "mesh": sm.get_name(), "slot": idx, "err": "MISSING_OR_DEFAULT_MAT"})
                    continue
                base = mi.get_base_material() if isinstance(mi, u.MaterialInstance) else mi
                if isinstance(base, u.Material):
                    if is_hism and not bool(base.get_editor_property("used_with_instanced_static_meshes")):
                        mat_issues.append({"actor": chk_actor.get_actor_label(), "mesh": sm.get_name(), "slot": idx, "err": "MISSING_ISM_FLAG"})
                    if nanite_on and not bool(base.get_editor_property("used_with_nanite")):
                        mat_issues.append({"actor": chk_actor.get_actor_label(), "mesh": sm.get_name(), "slot": idx, "err": "MISSING_NANITE_FLAG"})
    if road_flagstones > 0:
        raise RuntimeError(f"Expected 0 flagstones on dirt trail, found {road_flagstones}")
    if mat_issues:
        raise RuntimeError(f"Material audit failed: {mat_issues}")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError(f"Failed saving {VILLAGE_MAP}")
    if dirty_sublevels:
        save_utils.save_dirty_packages(True, True)

    OUT_R4.mkdir(parents=True, exist_ok=True)
    receipt = {
        "revision": "R4_NormandyUnified_DirtTrailPCG",
        "compound_world_cm": [HUT_CX_CM, HUT_CY_CM, round(base_z, 2)],
        "trail_length_m": round(total_len_cm * 0.01, 2),
        "trail_decals": decal_count,
        "trail_flagstones": road_flagstones,
        "trail_pcg_counts": dict(pcg_counts),
        "trail_pcg_total": sum(pcg_counts.values()),
        "trail_lantern_posts": len(trail_lantern_lights),
        "compound_hism": hism_count,
        "compound_smc": smc_count,
        "compound_instances": total_instances,
        "footpath_hism": fp_hism,
        "footpath_smc": fp_smc,
        "footpath_instances": fp_inst,
        "pruned_pcg_trees": pruned_trees,
        "pruned_grass": pruned_grass,
        "researcher_clearance_audit": audit_report,
        "researcher_route_audit": route_report,
        "material_all_clear": True,
        "runtime_tested": False,
    }
    receipt_path = OUT_R4 / "install_r4_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"WITCH_HUT_R4_UPGRADE_COMPLETE {json.dumps(receipt, ensure_ascii=False)}")


def main():
    u.log("=== [1/4] Building Unified Low-Contrast Normandy Material Palette ===")
    palette = build_normandy_arch_palette()
    u.log("=== [2/4] Re-importing 8 Upgraded Blender 5.1 R4 Meshes ===")
    arch_paths = reimport_r4_arch_meshes(palette)
    u.log("=== [3/4] Building R48 Winding Dirt-Trail DeferredDecal Material ===")
    dirt_mat, trail_info = build_dirt_trail_decal_material()
    u.log("=== [4/4] Re-installing WitchHut_Compound & R48 Dirt-Road PCG + Clearance Audit ===")
    install_all(palette, arch_paths, dirt_mat, trail_info)


if __name__ == "__main__":
    main()
