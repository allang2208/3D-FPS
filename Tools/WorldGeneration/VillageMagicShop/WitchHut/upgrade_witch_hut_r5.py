"""Headless UE 5.8 All-in-One R5 Upgrade for Witch's Hut Outpost (City-Shop / LumberMill-R49 / OldChapel Standard).

Executes cleanly in one headless UnrealEditor-Cmd pass:
  0. Re-imports finalized back-collar-fixed SK_FemaleResearcher.fbx (FR_MESH_ONLY=1, preserving skeleton & 6 clips).
  1. Backs up L_ForestPathForest.umap & L_ForestPathVillage.umap with SHA-256 to WitchHutOutpostR5/Before/.
  2. Applies real Landscape edit layer (WriteWitchHutLandscapeLayer: flat 21x21m terrace Z=+17.65m + graded 153.07m
     6-bend road + C_LayerInfo dirt paint clamping AutoMaterial_LayerInfo), exports reference.f32, prunes overlapping
     L_ForestPathForest PCGVolume trees/shrubs & re-seats bank trees by delta_cm.
  3. Re-imports expanded (768x1032, ORIGIN=(-544,-72)) R48 road shader fields (T_RoadWearField, T_RoadMixField,
     T_TrackFrames, T_ShoulderLeafField, T_ContinuousMeadowField) and recompiles ALL 4 terrain masters
     (MF_TrailDirt, M_ForestReferenceMesh, M_ForestVillageLandscape, M_PlainsMeadowTile, M_ForestRiverTile).
  4. Rebakes ForestVillageRegion surface, map roads, near_grass.u8 + meadow-fine (0 grass on terrace/floor/road!),
     and full 5-zone RoadLandscape PCG (with 592 Witch Hut road verges + R48 grounding refit + RIGID VSM perf pass +
     NavMesh rebuild).
  5. Upgrades M_WitchHut_NormandyArch with true PropsR43 3-channel VertexColor weathering (R=crevice grime,
     G=ground-up mossy dampness, B=convex edge wear) and muted Gunshop-R4 / MagicShop-R6 / OldChapel tones;
     imports all 11 Blender 5.1 R5 3-LOD watertight meshes + KBoxElem simple colliders.
  6. Installs expanded 8.2x6.6m WitchHut_Compound (approved Gunshop-R4 SM_VillageTimberBed tagged WitchHut.Bed +
     Nightstand + Wardrobe + WaitingBench + ShowroomRugs + Chandelier + Zero-Air-Gap Cauldron Hearth + Grounded 24cm
     Ashlar Dais & Gothic Cage + Timber-Stone Perimeter Fences & Twin Masonry GatePosts + OldChapel plinth root
     dressing) and clean lantern-only WitchHut_OutpostFootpath (0 decals, 0 flagstones!).
  7. Runs 4 strict automated audits (Zero Floating, Bed/Interior Clearance, Researcher 7-Anchor + 13-Segment 3D OBB
     Clearance, and Plains/Road/EastBridge Regression) and writes upgrade_r5_receipt.json.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import shutil
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import unreal as u

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
TOOLS_CH = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters")
sys.path.insert(0, str(TOOLS_FV))
sys.path.insert(0, str(TOOLS_CH))

WH_TER_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/WitchHut-R5")
WH_ARCH_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR5")
ARCH_MANIFEST = WH_ARCH_SRC / "arch_manifest_r5.json"
TERRAIN_RECEIPT = WH_TER_SRC / "witchhut-r5-terrain-receipt.json"
QUIXEL_IMPORT_RECEIPT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/import_receipt_r2.json")

OUT_R5 = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpostR5")
BEFORE_DIR = OUT_R5 / "Before"

# Configure ForestVillage authoring modules to read our WitchHut-R5 terrain/themes!
os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(WH_TER_SRC / "Terrain")
os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(OUT_R5)
os.environ["FPS_FOREST_THEMES_SOURCE"] = str(WH_TER_SRC / "Themes")
os.environ["FPS_ROAD_R48_SOURCE"] = str(WH_TER_SRC)
os.environ["FPS_PLAINS_R1_SOURCE"] = str(WH_TER_SRC)
os.environ["FPS_PLAINS_R1_BATCH"] = str(OUT_R5)

import author_forest_road_mix as road_mix  # noqa: E402
import author_plains_r1 as pl_author  # noqa: E402
import author_river_lake_r1 as rl_author  # noqa: E402
import author_road_upgrade_r48 as r48_author  # noqa: E402
import author_roadside_leaves as leaves_mod  # noqa: E402
import author_trail_cover_level as level  # noqa: E402
import author_trail_cover_materials as art  # noqa: E402
import import_female_researcher as fr_import  # noqa: E402
import import_plains_r1 as pl_import  # noqa: E402
import optimize_hills_perf_r48b as perf_r48b  # noqa: E402

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"
PL_BASE = "/Game/ForestPathStudy/VillageRegion/Plains"

DEST_R5_ROOT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR5"
DEST_R5_ARCH = f"{DEST_R5_ROOT}/Arch"
DEST_R2_MATS = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Materials"
CHAPEL_TEX = "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces"
WEATHER_MPC = "/Game/Weather/Materials/MPC_FPS_Weather"
FPS_WEATHER_MPC = "/Game/FPS/Materials/MPC_FPS_Weather"

HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

# Exact WitchHutSupplyFootpath.h 32-knot organic 6-bend woodland dirt road (153.07 m!)
FOOTPATH_KNOTS = [
    (15280.0, -3780.0), (15322.5, -3289.4), (15523.8, -2832.3), (15745.3, -2394.5),
    (15682.5, -1932.0), (15524.0, -1454.2), (15614.3,  -993.6), (15930.1,  -570.3),
    (16317.5,  -188.0), (16553.3,   206.7), (16468.7,   666.5), (16321.9,  1149.7),
    (16435.8,  1598.4), (16698.9,  2042.6), (16879.5,  2526.5), (16826.9,  3010.8),
    (16537.5,  3445.2), (16381.0,  3854.9), (16613.9,  4261.5), (17046.9,  4642.7),
    (17447.8,  5000.7), (17621.0,  5394.0), (17502.0,  5860.7), (17427.8,  6358.1),
    (17581.1,  6840.6), (17566.3,  7295.4), (17210.6,  7666.5), (16738.1,  7849.3),
    (16251.0,  7879.6), (15765.8,  7822.0), (15420.0,  7640.0), (15400.0,  7050.0),
]

# Resident Approved Village Shop / Normandy / Woodland Assets
NORM_DOOR = "/Game/UnrealNormandy/StaticMeshes/SM_Door_00A"
NORM_DEAD_TREE_A = "/Game/UnrealNormandy/StaticMeshes/SM_DeadTree_00A"
NORM_DEAD_TREE_B = "/Game/UnrealNormandy/StaticMeshes/SM_DeadTree_01A"
NORM_LANTERN = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"
YARD_LAMP_POST = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost"

# Approved Gunshop R4 / Blacksmith R2 Residential Furniture Suite
SMITH_BED = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageTimberBed"
SMITH_STOOL = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakStool"
GS_NIGHTSTAND = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_LoftNightstand_R4"
GS_WARDROBE = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_LoftWardrobe_R4"
GS_BENCH = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_WaitingBench_R2"
GS_RUG = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_ShowroomRug_R3"
GS_CHANDELIER = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_Chandelier_R3"
CARP_LOG_STACK = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterLogStack"

HERB_STAND = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistDryingStand"
HERB_DRY = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistDryBunch"
HERB_FLOWER = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistFlowerBunch"
HERB_SIEVE = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistGatheringSieve"
HERB_POT = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistWindowPot"
TORCH_CARD_MAT = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Lighting/M_HerbalistTorchFlame"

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

LM_CHOP_STUMP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA"
LM_BARK_CHIP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_BarkChipScatterA"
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
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

# Recalibrated muted Normandy woodland tones for all 16 Quixel 3D props (consistent with Gunshop R4 / MagicShop R6!)
QUIXEL_R5_TUNING = {
    "cauldron_iron_hero":   dict(tint=(0.36, 0.37, 0.38), desat=0.34, rough_mul=1.18, rough_bias=0.08, metal_mul=0.88, wet=0.28),
    "cauldron_iron_side":   dict(tint=(0.38, 0.39, 0.40), desat=0.34, rough_mul=1.18, rough_bias=0.08, metal_mul=0.86, wet=0.24),
    "medieval_fireplace":   dict(tint=(0.36, 0.34, 0.31), desat=0.32, rough_mul=1.24, rough_bias=0.10, metal_mul=0.00, wet=0.16),
    "medieval_table":       dict(tint=(0.34, 0.28, 0.22), desat=0.28, rough_mul=1.20, rough_bias=0.06, metal_mul=0.45, wet=0.10),
    "hanging_iron_lamp":    dict(tint=(0.38, 0.36, 0.33), desat=0.26, rough_mul=1.14, rough_bias=0.05, metal_mul=0.90, wet=0.22),
    "beeswax_candle_a":     dict(tint=(0.56, 0.49, 0.38), desat=0.22, rough_mul=1.14, rough_bias=0.04, metal_mul=0.00, wet=0.00),
    "beeswax_candle_b":     dict(tint=(0.54, 0.47, 0.36), desat=0.22, rough_mul=1.14, rough_bias=0.04, metal_mul=0.00, wet=0.00),
    "horned_animal_skull":  dict(tint=(0.48, 0.45, 0.39), desat=0.30, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.24),
    "animal_bones_set":     dict(tint=(0.46, 0.43, 0.38), desat=0.30, rough_mul=1.24, rough_bias=0.08, metal_mul=0.00, wet=0.26),
    "old_ceramic_jar":      dict(tint=(0.32, 0.28, 0.24), desat=0.48, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.18),
    "ceramic_bottles_pack": dict(tint=(0.30, 0.28, 0.25), desat=0.48, rough_mul=1.18, rough_bias=0.06, metal_mul=0.00, wet=0.16),
    "medieval_scrolls":     dict(tint=(0.52, 0.46, 0.37), desat=0.24, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.00),
    "old_wicker_basket":    dict(tint=(0.36, 0.30, 0.22), desat=0.32, rough_mul=1.26, rough_bias=0.08, metal_mul=0.00, wet=0.22),
    "burnt_firepit_wood":   dict(tint=(0.24, 0.22, 0.20), desat=0.40, rough_mul=1.30, rough_bias=0.12, metal_mul=0.00, wet=0.20),
    "mossy_tree_stump":     dict(tint=(0.42, 0.45, 0.35), desat=0.26, rough_mul=1.22, rough_bias=0.08, metal_mul=0.00, wet=0.32),
    "bolete_mushrooms":     dict(tint=(0.48, 0.42, 0.34), desat=0.24, rough_mul=1.16, rough_bias=0.06, metal_mul=0.00, wet=0.28),
}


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


def make_tf(loc, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return u.Transform(
        location=u.Vector(*loc),
        rotation=u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll)),
        scale=u.Vector(*sc),
    )


def backup_critical_files() -> dict:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    targets = [
        Path("D:/FPS3D/FPSGAME/Content/GameMaps/L_ForestPathVillage.umap"),
        Path("D:/FPS3D/FPSGAME/Content/ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest.umap"),
    ]
    hashes = {}
    for src in targets:
        if src.is_file():
            dst = BEFORE_DIR / f"{src.stem}.before_r5{src.suffix}"
            if not dst.exists():
                shutil.copy2(src, dst)
            hashes[src.name] = hashlib.sha256(dst.read_bytes()).hexdigest()
    (BEFORE_DIR / "backup_sha256.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    u.log(f"[WH-R5-BACKUP] Saved verified backups -> {BEFORE_DIR}")
    return hashes


# =============================================================================
# 1. LANDSCAPE EDIT LAYER, DIRT PAINTING & STUDY PCG PRUNE / RE-SEAT
# =============================================================================
def terrace_sdf_m(xm: float, ym: float) -> float:
    qx = abs(xm - 152.0) - (10.5 - 5.4)
    qy = abs(ym + 44.0) - (10.5 - 5.4)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - 5.4


def min_dist_to_polyline_m(xm: float, ym: float, pts_m) -> float:
    best = 1e18
    for (ax, ay), (bx, by) in zip(pts_m, pts_m[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-8:
            d2 = (xm - ax) ** 2 + (ym - ay) ** 2
        else:
            t = max(0.0, min(1.0, ((xm - ax) * dx + (ym - ay) * dy) / l2))
            qx, qy = ax + dx * t, ay + dy * t
            d2 = (xm - qx) ** 2 + (ym - qy) ** 2
        if d2 < best:
            best = d2
    return math.sqrt(best)


def update_landscape_and_study_pcg(ter_dir: Path) -> dict:
    copy_map = level.copy
    world = save_utils.load_map(copy_map)
    if not world:
        raise RuntimeError(f"Could not load {copy_map}")

    all_actors = level.actor_list()
    landscape = next(
        a for a in all_actors
        if isinstance(a, u.Landscape) and a.get_path_name().startswith(copy_map + ".")
    )
    delta_file = str(ter_dir / "witchhut-landscape-delta.i16")
    paint_file = str(ter_dir / "witchhut-landscape-paint.u8")
    if not u.ForestVillageRegion.write_witch_hut_landscape_layer(landscape, delta_file, paint_file):
        raise RuntimeError("WriteWitchHutLandscapeLayer failed on L_ForestPathForest")

    if not u.ForestVillageRegion.export_forest_surface(landscape, str(ter_dir / "reference.f32")):
        raise RuntimeError("ExportForestSurface failed after WitchHut Landscape edit")

    road_pts_m = [(kx * 0.01, ky * 0.01) for kx, ky in FOOTPATH_KNOTS]
    ls_delta = struct.unpack("<" + str(505 * 505) + "h", (ter_dir / "witchhut-landscape-delta.i16").read_bytes())

    def delta_at_cm(x_cm: float, y_cm: float) -> float:
        fx = max(0.0, min(504.0, x_cm * 0.01 + 252.0))
        fy = max(0.0, min(504.0, y_cm * 0.01 + 252.0))
        i0, j0 = min(503, int(math.floor(fx))), min(503, int(math.floor(fy)))
        ux, uy = fx - i0, fy - j0
        d00 = ls_delta[j0 * 505 + i0]
        d10 = ls_delta[j0 * 505 + i0 + 1]
        d01 = ls_delta[(j0 + 1) * 505 + i0]
        d11 = ls_delta[(j0 + 1) * 505 + i0 + 1]
        return float((d00 * (1.0 - ux) + d10 * ux) * (1.0 - uy) + (d01 * (1.0 - ux) + d11 * ux) * uy)

    pruned_total, reseated_total = 0, 0
    vol_report = {}
    for a in all_actors:
        if not isinstance(a, u.PCGVolume) or not a.get_path_name().startswith(copy_map + "."):
            continue
        lbl = a.get_actor_label()
        is_canopy = ("Canopy" in lbl or "Hazel" in lbl or "Tree" in lbl)
        road_clear = 3.8 if is_canopy else 2.7
        terrace_clear = 2.8 if is_canopy else 1.8
        v_pruned, v_reseated = 0, 0
        for comp in a.get_components_by_class(u.InstancedStaticMeshComponent):
            n = comp.get_instance_count()
            if n == 0:
                continue
            kept = []
            changed = False
            for idx in range(n):
                tf = comp.get_instance_transform(idx, world_space=True)
                xm, ym = float(tf.translation.x) * 0.01, float(tf.translation.y) * 0.01
                if 125.0 <= xm <= 198.0 and -70.0 <= ym <= 92.0:
                    tsdf = terrace_sdf_m(xm, ym)
                    rd = min_dist_to_polyline_m(xm, ym, road_pts_m)
                    if tsdf <= terrace_clear or rd <= road_clear:
                        v_pruned += 1
                        changed = True
                        continue
                    dz = delta_at_cm(float(tf.translation.x), float(tf.translation.y))
                    if abs(dz) > 0.5:
                        loc = tf.translation
                        rot_r = tf.rotation.rotator() if isinstance(tf.rotation, u.Quat) else tf.rotation
                        tf = u.Transform(location=u.Vector(loc.x, loc.y, loc.z + dz), rotation=rot_r, scale=tf.scale3d)
                        v_reseated += 1
                        changed = True
                kept.append(tf)
            if changed:
                comp.modify()
                comp.clear_instances()
                if kept:
                    comp.add_instances(kept, False, True, False)
        vol_report[lbl] = {"pruned": v_pruned, "reseated": v_reseated}
        pruned_total += v_pruned
        reseated_total += v_reseated
        u.log(f"[WH-R5-STUDY-PCG] {lbl:26s} | pruned={v_pruned:4d} | reseated={v_reseated:4d}")

    if not save_utils.save_map(world, copy_map):
        raise RuntimeError("Could not save updated L_ForestPathForest")
    return {"pruned_total": pruned_total, "reseated_total": reseated_total, "volumes": vol_report}


# =============================================================================
# 2. EXPANDED (768x1032) R48 ROAD FIELDS & ALL 4 TERRAIN MASTERS
# =============================================================================
def update_road_fields_and_terrain_shaders(ter_dir: Path, rm_dir: Path) -> dict:
    # 2A) ContinuousMeadowField
    pl_author.reimport_cm_field(ter_dir / "T_ContinuousMeadowField.png")

    # 2B) All 4 R48 RoadMix / Leaf textures expanded to ORIGIN=(-544,-72), SIZE=(768,1032)
    k = u.TextureCompressionSettings

    def reimp(png_p: Path, folder: str, name: str, comp, no_mips=False, bilin=False, never_str=False):
        if not png_p.is_file():
            raise RuntimeError(f"Missing road field png: {png_p}")
        t = u.AssetImportTask()
        t.filename = str(png_p)
        t.destination_path = folder
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        tools.import_asset_tasks([t])
        tx = require(f"{folder}/{name}")
        tx.modify()
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", comp)
        tx.set_editor_property("compression_no_alpha", False)
        tx.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("never_stream", bool(never_str))
        if no_mips:
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        if bilin:
            tx.set_editor_property("filter", u.TextureFilter.TF_BILINEAR)
        save(tx)
        u.log(f"[WH-R5-ROAD-TEX] Updated {folder}/{name} ({tx.blueprint_get_size_x()}x{tx.blueprint_get_size_y()})")
        return tx

    reimp(rm_dir / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
    t_rmix = reimp(rm_dir / "T_RoadMixField.png", f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                   k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(rm_dir / "T_TrackFrames.png", f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
          k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(rm_dir / "Leaves/T_ShoulderLeafField.png",
          "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)

    # 2C) Re-bind MF_TrailDirt with expanded (768x1032) gate_road_surface.ush & forest_road_mix.ush!
    fn_road = require(f"{REF_BASE}/MF_TrailDirt")
    custom_road = next(
        n for n in ed.get_material_function_expressions(fn_road)
        if str(n.get_editor_property("desc")) == "R21 independent soil and moss"
    )
    orig_soil = (TOOLS_FV / "trail_soil.ush").read_text(encoding="utf-8-sig")
    blend_soil = """RoadNormal=normalize(lerp(RoadNormal,compactNormal,roadMix));
RoadRoughness=lerp(RoadRoughness,compactData.g,roadMix);
RoadAO=lerp(RoadAO,compactData.r,roadMix);
RoadHeight=lerp(RoadHeight,compactData.b,roadMix);
return lerp(color,compactColor,roadMix);"""
    road_guard = """[branch] if(RoadWeight<=0.0005)
{
    RoadNormal=float3(0.,0.,1.);RoadRoughness=.85;RoadAO=1.;RoadHeight=.5;
    return float3(0.,0.,0.);
}
"""
    road_code = (
        road_guard
        + (TOOLS_FV / "gate_road_surface.ush").read_text(encoding="utf-8-sig")
        + "\n"
        + orig_soil.replace("return color;", blend_soil)
    )
    road_code = road_mix.bind(fn_road, custom_road, road_code)
    custom_road.modify()
    custom_road.set_editor_property("code", road_code)
    ed.update_material_function(fn_road)
    save(fn_road)
    u.log("[WH-R5-SHADER] Rebound MF_TrailDirt (768x1032 domain)")

    # 2D) Recompile M_ForestReferenceMesh & M_ForestVillageLandscape with (768x1032) roadside_leaves.ush!
    for mpath in (f"{REF_BASE}/M_ForestReferenceMesh", f"{REF_BASE}/TrailCover/M_ForestVillageLandscape"):
        m_ref = require(mpath)
        nodes_r = ed.get_material_expressions(m_ref)
        shade_r = next(n for n in nodes_r if str(n.get_editor_property("desc")) == "R26 continuous ground cover")
        root_r = next(
            n for n in nodes_r
            if isinstance(n, u.MaterialExpressionMakeMaterialAttributes) and art.inputs(m_ref, n).get("BaseColor") == shade_r
        )
        leaves_mod.configure(m_ref, shade_r, root_r)
        m_ref.set_editor_property("enable_tessellation", False)
        m_ref.set_editor_property("used_with_nanite", True)
        errs_r = ed.recompile_material(m_ref)
        if errs_r:
            raise RuntimeError(f"{mpath} compile failed: {errs_r}")
        save(m_ref)
        u.log(f"[WH-R5-SHADER] Recompiled {mpath}")

    # 2E) Recompile M_PlainsMeadowTile & M_ForestRiverTile so Plains/River roads sample updated (768x1032) _plRuv with 0.00cm drift!
    atlas_folder = f"{PL_BASE}/MeadowAtlas"
    mi_pl, pl_rep = pl_import.build_plains_meadow_terrain_material(
        require(f"{atlas_folder}/T_PlainsAtlas_Color"),
        require(f"{atlas_folder}/T_PlainsAtlas_Normal"),
        require(f"{atlas_folder}/T_PlainsAtlas_ARH"),
        require(f"{atlas_folder}/T_PlainsField"),
        require(f"{atlas_folder}/T_PlainsPondField"),
    )
    mi_river, rv_rep = rl_author.build_river_tile_material()
    u.log(f"[WH-R5-SHADER] Recompiled M_PlainsMeadowTile & M_ForestRiverTile cleanly!")
    return {
        "road_mix_size": [int(t_rmix.blueprint_get_size_x()), int(t_rmix.blueprint_get_size_y())],
        "mi_river": mi_river,
        "mi_plains": mi_pl,
        "plains_mat_rep": pl_rep,
        "river_mat_rep": rv_rep,
    }


# =============================================================================
# 3. REBAKE WORLD SURFACE, GRASS COVER & 5-ZONE ROADLANDSCAPE PCG
# =============================================================================
def rebuild_world_surface_grass_and_road_pcg(ter_dir: Path, road_dir: Path, mi_river) -> dict:
    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Could not load L_ForestPathVillage")

    actors = level.actor_list()
    region = next(
        a for a in actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    if mi_river:
        region.set_river_surface(mi_river)
    if not region.bake_reference_surface(str(ter_dir), art.asset(art.ref + "/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed")
    region.bake_map_roads(str(ter_dir))

    # Install WitchHut-cleared near_grass.u8 & meadow-fine.f32 (combined with ForestVillageGrassCover.cpp!)
    if not region.install_grass_cover(str(ter_dir / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed")
    level.src = ter_dir
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[WH-R5-GRASS] Reinstalled near_grass.u8 & meadow-fine ({fine_cnt} clumps / {fine_cells} cells)")

    # Rebake RoadLandscape PCG (original 17,029 + 592 Witch Hut 5-zone roadside verges = 17,621!)
    templates = [
        c for a in actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing PCGVolume templates in L_ForestPathForest")
    if not region.bake_vegetation(str(road_dir / "planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("Failed baking RoadLandscape with WitchHut-R5 verges")
    r48_author.R48_SRC = WH_TER_SRC
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, road_dir / "road-slot-rules.json")
    u.log(f"[WH-R5-ROAD-PCG] Refitted RoadLandscape PCG: {json.dumps(refit_rep)}")

    # Save -> optimize Hills/Road HISMs -> reload -> tune Plains HISMs + rebuild NavMesh
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage before R48b pass")
    perf_r48b.optimize_hills_and_road_hisms()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot reload L_ForestPathVillage after R48b pass")
    actors = level.actor_list()
    region = next(
        a for a in actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    perf_rep = pl_author.tune_plains_hism_perf(region)
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after HISM perf tuning")
    u.log(f"[WH-R5-PERF] Tuned HISM perf & saved map: {json.dumps(perf_rep)}")
    return {"fine_meadow": fine_cnt, "fine_cells": fine_cells, "road_refit": refit_rep, "perf": perf_rep}


# =============================================================================
# 4. UPGRADED 3-CHANNEL VERTEX-COLOR NORMANDY MATERIAL PALETTE (GUNSHOP R4 GRADE!)
# =============================================================================
def build_normandy_r5_palette() -> dict:
    """Build upgraded M_WitchHut_NormandyArch with true PropsR43 3-channel weathering:
      - VertexColor.R: cavity/crevice grime darkening (0=clean -> 1=dark crevice) + AO darkening
      - VertexColor.G: bottom-up earthy mud & Normandy moss patina (0=dry -> 1=mossy roots)
      - VertexColor.B: convex bevel edge wear & subtle hand-rubbed sheen (0=unrubbed -> 1=worn edge)
      - Muted low-contrast Normandy palette matching Gunshop R4 / MagicShop R6 / OldChapel (ZERO overexposure!)
    """
    lib.make_directory(DEST_R2_MATS)
    master_path = f"{DEST_R2_MATS}/M_WitchHut_NormandyArch"
    mat = u.load_asset(master_path) if lib.does_asset_exist(master_path) else tools.create_asset(
        "M_WitchHut_NormandyArch", DEST_R2_MATS, u.Material, u.MaterialFactoryNew()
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

    uv = ex(u.MaterialExpressionTextureCoordinate, -1480, 120)
    uv_scale = ex(u.MaterialExpressionScalarParameter, -1480, 240)
    uv_scale.set_editor_property("parameter_name", "UVScale")
    uv_scale.set_editor_property("default_value", 1.0)
    uv_mul = ex(u.MaterialExpressionMultiply, -1260, 140)
    ed.connect_material_expressions(uv, "", uv_mul, "A")
    ed.connect_material_expressions(uv_scale, "", uv_mul, "B")

    b_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1040, -240)
    b_node.set_editor_property("parameter_name", "B")
    b_node.set_editor_property("texture", def_b)
    b_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    ed.connect_material_expressions(uv_mul, "", b_node, "UVs")

    n_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1040, 120)
    n_node.set_editor_property("parameter_name", "N")
    n_node.set_editor_property("texture", def_n)
    n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv_mul, "", n_node, "UVs")

    arh_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1040, 440)
    arh_node.set_editor_property("parameter_name", "ARH")
    arh_node.set_editor_property("texture", def_arh)
    arh_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(uv_mul, "", arh_node, "UVs")

    desat_p = ex(u.MaterialExpressionScalarParameter, -800, -40)
    desat_p.set_editor_property("parameter_name", "Desaturate")
    desat_p.set_editor_property("default_value", 0.26)
    desat = ex(u.MaterialExpressionDesaturation, -620, -220)
    ed.connect_material_expressions(b_node, "RGB", desat, "")
    ed.connect_material_expressions(desat_p, "", desat, "Fraction")

    tint_p = ex(u.MaterialExpressionVectorParameter, -800, -420)
    tint_p.set_editor_property("parameter_name", "StyleTint")
    tint_p.set_editor_property("default_value", u.LinearColor(0.30, 0.25, 0.20, 1.0))

    tint_mul = ex(u.MaterialExpressionMultiply, -440, -260)
    ed.connect_material_expressions(desat, "", tint_mul, "A")
    ed.connect_material_expressions(tint_p, "", tint_mul, "B")

    rmul_p = ex(u.MaterialExpressionScalarParameter, -800, 520)
    rmul_p.set_editor_property("parameter_name", "RoughnessMul")
    rmul_p.set_editor_property("default_value", 1.18)
    rbias_p = ex(u.MaterialExpressionScalarParameter, -800, 620)
    rbias_p.set_editor_property("parameter_name", "RoughnessBias")
    rbias_p.set_editor_property("default_value", 0.06)
    rmul = ex(u.MaterialExpressionMultiply, -600, 480)
    ed.connect_material_expressions(arh_node, "G", rmul, "A")
    ed.connect_material_expressions(rmul_p, "", rmul, "B")
    radd = ex(u.MaterialExpressionAdd, -440, 480)
    ed.connect_material_expressions(rmul, "", radd, "A")
    ed.connect_material_expressions(rbias_p, "", radd, "B")

    damp_p = ex(u.MaterialExpressionScalarParameter, -1040, 740)
    damp_p.set_editor_property("parameter_name", "Dampness")
    damp_p.set_editor_property("default_value", 0.22)
    mpc = get_mpc()
    if mpc:
        mpc_wet = ex(u.MaterialExpressionCollectionParameter, -1040, 880)
        mpc_wet.set_editor_property("collection", mpc)
        mpc_wet.set_editor_property("parameter_name", "WeatherWetness")
        wet_src = ex(u.MaterialExpressionMax, -760, 780)
        ed.connect_material_expressions(damp_p, "", wet_src, "A")
        ed.connect_material_expressions(mpc_wet, "", wet_src, "B")
    else:
        wet_src = damp_p

    crev_p = ex(u.MaterialExpressionScalarParameter, -600, -560)
    crev_p.set_editor_property("parameter_name", "CreviceDark")
    crev_p.set_editor_property("default_value", 0.44)
    moss_p = ex(u.MaterialExpressionScalarParameter, -600, -660)
    moss_p.set_editor_property("parameter_name", "MossStrength")
    moss_p.set_editor_property("default_value", 0.45)
    moss_col = ex(u.MaterialExpressionVectorParameter, -600, -840)
    moss_col.set_editor_property("parameter_name", "MossTint")
    moss_col.set_editor_property("default_value", u.LinearColor(0.08, 0.10, 0.055, 1.0))
    wear_p = ex(u.MaterialExpressionScalarParameter, -600, -960)
    wear_p.set_editor_property("parameter_name", "EdgeWear")
    wear_p.set_editor_property("default_value", 0.65)

    wpos = ex(u.MaterialExpressionWorldPosition, -600, 120)
    vcol = ex(u.MaterialExpressionVertexColor, -600, 240)

    weather = ex(u.MaterialExpressionCustom, -180, -120)
    weather.set_editor_property("desc", "NormandyVColWeather")
    weather.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    in_names = ("BaseCol", "RoughIn", "AOIn", "VCol", "WP", "CreviceDark", "MossStrength", "MossTint", "EdgeWear", "Wet")
    c_ins = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_ins.append(ci)
    weather.set_editor_property("inputs", c_ins)
    c_outs = []
    for onm in ("FinalRough", "FinalAO"):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        c_outs.append(co)
    weather.set_editor_property("additional_outputs", c_outs)
    weather.set_editor_property("code", """
float3 p = WP * 0.0042;
float n1 = sin(p.x * 2.1 + cos(p.y * 1.7 + p.z * 0.9)) * 0.5 + 0.5;
float n2 = cos(p.y * 4.3 - sin(p.x * 3.7 + p.z * 2.4)) * 0.5 + 0.5;
float vPat = n1 * 0.62 + n2 * 0.38;
float3 col = BaseCol * lerp(float3(0.84, 0.85, 0.82), float3(1.08, 1.05, 1.00), vPat);

// PropsR43 3D VertexColor channels:
//   R = cavity/crevice grime (0 clean .. 1 dark joint)
//   G = bottom-up ground mud & Normandy moss (0 dry .. 1 damp roots)
//   B = convex edge wear & rubbed bevel sheen (0 unrubbed .. 1 worn edge)
float crev = saturate(VCol.r);
float mud  = saturate(VCol.g) * saturate(MossStrength);
float wear = saturate(VCol.b) * saturate(EdgeWear);

col *= lerp(1.0, clamp(CreviceDark, 0.28, 1.0), crev);
col = lerp(col, MossTint * lerp(0.78, 1.18, vPat), mud * 0.72);
col *= (1.0 + 0.16 * wear);

float localWet = saturate(max(Wet, mud * 0.52));
col *= lerp(1.0, 0.64, localWet);

float rgh = RoughIn + crev * 0.08 + mud * 0.07 - wear * 0.07;
rgh = lerp(rgh, min(rgh, 0.30), localWet);
FinalRough = clamp(rgh, 0.22, 0.98);
FinalAO = clamp(AOIn * lerp(1.0, 0.50, crev) * lerp(1.0, 0.76, mud), 0.14, 1.0);
return col;
""".strip())

    ed.connect_material_expressions(tint_mul, "", weather, "BaseCol")
    ed.connect_material_expressions(radd, "", weather, "RoughIn")
    ed.connect_material_expressions(arh_node, "R", weather, "AOIn")
    ed.connect_material_expressions(vcol, "", weather, "VCol")
    ed.connect_material_expressions(wpos, "", weather, "WP")
    ed.connect_material_expressions(crev_p, "", weather, "CreviceDark")
    ed.connect_material_expressions(moss_p, "", weather, "MossStrength")
    ed.connect_material_expressions(moss_col, "", weather, "MossTint")
    ed.connect_material_expressions(wear_p, "", weather, "EdgeWear")
    ed.connect_material_expressions(wet_src, "", weather, "Wet")

    c_spec = ex(u.MaterialExpressionConstant, 60, 260); c_spec.set_editor_property("r", 0.30)
    ed.connect_material_property(weather, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(n_node, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(weather, "FinalAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(weather, "FinalRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_WitchHut_NormandyArch compile error: {errs}")
    save(mat)

    # Calibrated muted Normandy palette (Gunshop R4 / MagicShop R6 / OldChapel contrast harmony!)
    # (mi_name, tex_stem, tint, desat, rmul, rbias, damp, uvs, crev, moss, moss_rgb, wear)
    specs = {
        "DarkWood":    ("MI_WH_DarkTimber",         "T_ChapelTimber",    (0.20, 0.15, 0.11), 0.24, 1.18, 0.08, 0.22, 1.0, 0.42, 0.30, (0.06, 0.08, 0.045), 0.75),
        "Oak":         ("MI_WH_WeatheredOak",       "T_ChapelTimber",    (0.30, 0.23, 0.16), 0.24, 1.16, 0.06, 0.18, 1.0, 0.44, 0.28, (0.07, 0.085, 0.05), 0.72),
        "OiledOak":    ("MI_WH_OiledOak",           "T_ChapelTimber",    (0.25, 0.18, 0.12), 0.20, 0.92, 0.00, 0.10, 1.0, 0.48, 0.10, (0.06, 0.07, 0.045), 0.80),
        "Endgrain":    ("MI_WH_Endgrain",           "T_ChapelTimber",    (0.22, 0.16, 0.12), 0.26, 1.22, 0.08, 0.20, 1.6, 0.42, 0.24, (0.06, 0.075, 0.04), 0.55),
        "CharredWood": ("MI_WH_CharredWood",        "T_ChapelTimber",    (0.05, 0.045, 0.04),0.65, 1.32, 0.14, 0.16, 1.2, 0.36, 0.05, (0.04, 0.04, 0.035), 0.30),
        "Stone":       ("MI_WH_NormandyStone",      "T_ChapelWall",      (0.28, 0.27, 0.24), 0.36, 1.22, 0.08, 0.26, 1.0, 0.40, 0.62, (0.08, 0.11, 0.055), 0.60),
        "Footing":     ("MI_WH_StoneFooting",       "T_ChapelWall",      (0.19, 0.19, 0.16), 0.38, 1.26, 0.10, 0.36, 1.0, 0.38, 0.76, (0.07, 0.105, 0.05), 0.45),
        "SootStone":   ("MI_WH_SootStone",          "T_ChapelWall",      (0.09, 0.085, 0.08),0.56, 1.30, 0.12, 0.20, 1.1, 0.36, 0.20, (0.05, 0.06, 0.04),  0.35),
        "Flagstone":   ("MI_WH_WeatheredFlagstone", "T_ChapelFlagstone", (0.27, 0.26, 0.23), 0.32, 1.16, 0.06, 0.24, 1.0, 0.42, 0.48, (0.08, 0.105, 0.05), 0.68),
        "Slate":       ("MI_WH_CarvedSlate",        "T_ChapelFlagstone", (0.10, 0.11, 0.12), 0.42, 0.90, 0.02, 0.18, 1.2, 0.44, 0.18, (0.06, 0.08, 0.06),  0.65),
        "Lime":        ("MI_WH_AgedPlaster",        "T_ChapelLimewash",  (0.38, 0.34, 0.28), 0.28, 1.24, 0.08, 0.16, 1.0, 0.46, 0.34, (0.10, 0.11, 0.07),  0.35),
    }
    out = {}
    for slot_key, (mi_name, tex_stem, tint, desat, rmul, rbias, damp, uvs, crev, moss, mrgb, wear) in specs.items():
        mi_path = f"{DEST_R2_MATS}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, DEST_R2_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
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
        ed.set_material_instance_scalar_parameter_value(mi, "CreviceDark", crev)
        ed.set_material_instance_scalar_parameter_value(mi, "MossStrength", moss)
        ed.set_material_instance_vector_parameter_value(mi, "MossTint", u.LinearColor(*mrgb, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "EdgeWear", wear)
        ed.update_material_instance(mi)
        out[slot_key] = save(mi)

    # Dark mossy damp woodland thatch (NO bright pale straw!)
    thatch_mi = require(f"{DEST_R2_MATS}/MI_WitchHut_MossyThatch")
    thatch_mi.modify()
    ed.set_material_instance_vector_parameter_value(thatch_mi, "StyleTint", u.LinearColor(0.17, 0.20, 0.12, 1.0))
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "Desaturate", 0.30)
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "RoughnessMul", 1.28)
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "RoughnessBias", 0.14)
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "Dampness", 0.42)
    ed.set_material_instance_scalar_parameter_value(thatch_mi, "UVScale", 1.30)
    ed.update_material_instance(thatch_mi)
    out["MossyThatch"] = save(thatch_mi)

    # Deepen all 16 Quixel 3D props to match the muted woodland architecture
    for role, tune in QUIXEL_R5_TUNING.items():
        mi_p = f"{DEST_R2_MATS}/MI_WHQ_{role}"
        if lib.does_asset_exist(mi_p):
            mi = require(mi_p)
            mi.modify()
            ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(*tune["tint"], 1.0))
            ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", tune["desat"])
            ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", tune["rough_mul"])
            ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", tune["rough_bias"])
            ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", tune["metal_mul"])
            ed.set_material_instance_scalar_parameter_value(mi, "Dampness", tune["wet"])
            ed.update_material_instance(mi)
            save(mi)

    ivy_mi_p = f"{DEST_R2_MATS}/MI_WHQ_english_ivy"
    if lib.does_asset_exist(ivy_mi_p):
        ivy_mi = require(ivy_mi_p)
        ivy_mi.modify()
        ed.set_material_instance_vector_parameter_value(ivy_mi, "LeafTint", u.LinearColor(0.38, 0.48, 0.30, 1.0))
        ed.update_material_instance(ivy_mi)
        save(ivy_mi)

    # Reuse resident metals, glass, rope & WitchHut arcane/brew shaders
    out["ScaleIron"] = require("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithScaleIron")
    out["AntiqueBronze"] = require("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/M_MagicShop_AntiqueBronze")
    out["Glass"] = require("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass")
    out["Rope"] = require("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableWeatheredRope")
    # Moody smoky forest-jade crystal material (replaces bright teal glare with grounded mineral quartz!)
    crys = require(f"{DEST_R2_MATS}/M_WH_ArcaneCrystal")
    crys.modify()
    ed.delete_all_material_expressions(crys)
    c_base = ed.create_material_expression(crys, u.MaterialExpressionConstant3Vector, -420, -160)
    c_base.set_editor_property("constant", u.LinearColor(0.025, 0.065, 0.055, 1.0))
    c_fres = ed.create_material_expression(crys, u.MaterialExpressionFresnel, -420, 40)
    c_fres.set_editor_property("exponent", 3.6)
    c_glow = ed.create_material_expression(crys, u.MaterialExpressionConstant3Vector, -420, 180)
    c_glow.set_editor_property("constant", u.LinearColor(0.02, 0.11, 0.09, 1.0))
    c_em = ed.create_material_expression(crys, u.MaterialExpressionMultiply, -180, 100)
    ed.connect_material_expressions(c_fres, "", c_em, "A")
    ed.connect_material_expressions(c_glow, "", c_em, "B")
    c_rgh = ed.create_material_expression(crys, u.MaterialExpressionConstant, -220, -40); c_rgh.set_editor_property("r", 0.24)
    c_spc = ed.create_material_expression(crys, u.MaterialExpressionConstant, -220, -100); c_spc.set_editor_property("r", 0.55)
    ed.connect_material_property(c_base, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_spc, "", u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(crys)
    out["Crystal"] = save(crys)
    out["RuneCopper"] = require(f"{DEST_R2_MATS}/M_WH_RuneCopper")
    out["PoisonBrew"] = require(f"{DEST_R2_MATS}/M_WitchHut_PoisonBrew")
    out["HerbBrewAmber"] = require(f"{DEST_R2_MATS}/M_WitchHut_HerbBrew_Amber")
    out["ArcaneBarrier"] = require(f"{DEST_R2_MATS}/M_WitchHut_ArcaneBarrier_R2")

    u.log(f"[WH-R5-MATS] Upgraded 3-channel VCol Normandy palette ready ({len(out)} materials)")
    return out


# =============================================================================
# 5. IMPORT ALL 11 R5 BLENDER 5.1 3-LOD WATER-TIGHT MESHES + KBoxElem COLLIDERS
# =============================================================================
def import_r5_arch_meshes(palette: dict) -> dict:
    lib.make_directory(DEST_R5_ARCH)
    arch_data = json.loads(ARCH_MANIFEST.read_text(encoding="utf-8"))
    results = {}
    for name, info in arch_data.items():
        fbx_lod0 = Path(info["lods"][0]["file"])
        task = u.AssetImportTask()
        task.filename = str(fbx_lod0)
        task.destination_path = DEST_R5_ARCH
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

        pkg = f"{DEST_R5_ARCH}/{name}"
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
        u.log(f"[WH-R5-ARCH] {name:30s} slots={len(slots):2d} colliders={len(colliders):2d} lods={len(info['lods'])}")
    return results


# =============================================================================
# 6. INSTALL EXPANDED WITCHHUT_COMPOUND + CLEAN LANTERN-ONLY FOOTPATH + AUDITS
# =============================================================================
def build_ground_sampler(ter_dir: Path):
    heights = struct.unpack("<" + str(1025 * 1025) + "h", (ter_dir / "region.i16").read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0, j0 = max(0, min(1023, int(math.floor(gx)))), max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 704) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 704) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def install_compound_and_footpath_r5(palette: dict, arch_paths: dict, ter_dir: Path) -> dict:
    imp = json.loads(QUIXEL_IMPORT_RECEIPT.read_text(encoding="utf-8"))
    Q = {k: v["mesh_path"] for k, v in imp["quixel_3d"].items()}
    A = arch_paths
    t_rec = json.loads(TERRAIN_RECEIPT.read_text(encoding="utf-8"))

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")

    # Destroy prior WitchHut_Compound & WitchHut_OutpostFootpath cleanly (idempotent!)
    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        atags = {str(t) for t in act.tags}
        if lbl in ("WitchHut_Compound", "WitchHut_OutpostFootpath") or "WitchHut.R1" in atags or "WitchHut.OutpostFootpath" in atags:
            actors_sub.destroy_actor(act)

    fallback_gz = build_ground_sampler(ter_dir)
    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]
    gz_cache = {}

    def gz_cm(x_cm: float, y_cm: float) -> float:
        key = (int(round(x_cm)), int(round(y_cm)))
        if key in gz_cache:
            return gz_cache[key]
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world, u.Vector(x_cm, y_cm, 8000.0), u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static, True, [], u.DrawDebugTrace.NONE, True,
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
    u.log(f"[WH-R5-TERRACE] Live Landscape Z at ({HUT_CX_CM}, {HUT_CY_CM}) = {base_z:.2f} cm (expected 1765.0 cm)")

    def gz_rel(lx: float, ly: float) -> float:
        return gz_cm(HUT_CX_CM + lx, HUT_CY_CM + ly) - base_z

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(HUT_CX_CM, HUT_CY_CM, base_z), u.Rotator(0.0, 0.0, 0.0))
    actor.set_actor_label("WitchHut_Compound")
    actor.tags = ["WitchHut.R1", "WitchHut.R5"]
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
        return ((float(bb.min.x), float(bb.min.y), float(bb.min.z)),
                (float(bb.max.x), float(bb.max.y), float(bb.max.z)))

    groups = defaultdict(list)
    role_counts = Counter()
    solid_obbs = []
    outdoor_ground_checks = []

    def queue_mesh(role: str, path: str, tf, solid=False, shadow=False, cull=4500.0,
                   extra_tags=(), movable=False, override_mats=None, check_ground=False):
        sm = get_sm(path)
        mat_key = "|".join(f"{k}:{v.get_path_name()}" for k, v in sorted((override_mats or {}).items()))
        key = (path.split(".")[0], bool(solid), bool(shadow), int(cull), tuple(extra_tags), bool(movable), mat_key)
        groups[key].append((tf, override_mats))
        role_counts[role] += 1
        bb = sm.get_bounding_box()
        if solid and "WitchHut.Wild" not in extra_tags:
            solid_obbs.append({
                "role": role, "tf": tf,
                "bmin": (float(bb.min.x), float(bb.min.y), float(bb.min.z)),
                "bmax": (float(bb.max.x), float(bb.max.y), float(bb.max.z)),
            })
        if check_ground:
            outdoor_ground_checks.append({
                "role": role, "tf": tf,
                "bmin": (float(bb.min.x), float(bb.min.y), float(bb.min.z)),
                "bmax": (float(bb.max.x), float(bb.max.y), float(bb.max.z)),
            })

    def seat_standing(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                      scale=1.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=4500.0,
                      extra_tags=(), override_mats=None, check_ground=False):
        bmin, bmax = sm_bounds(path)
        sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        rot = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))
        basis = u.Transform(rotation=rot, scale=u.Vector(*sc))
        corners = [
            u.MathLibrary.transform_location(basis, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1]) for z in (bmin[2], bmax[2])
        ]
        r_min_x = min(c.x for c in corners); r_max_x = max(c.x for c in corners)
        r_min_y = min(c.y for c in corners); r_max_y = max(c.y for c in corners)
        r_min_z = min(c.z for c in corners); r_max_z = max(c.z for c in corners)
        ox = lx - 0.5 * (r_min_x + r_max_x)
        oy = ly - 0.5 * (r_min_y + r_max_y)
        oz = z_surf - r_min_z - sink
        queue_mesh(role, path, make_tf((ox, oy, oz), yaw=yaw, pitch=pitch, roll=roll, scale=sc),
                   solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags,
                   override_mats=override_mats, check_ground=check_ground)
        return r_max_z - r_min_z

    def seat_box(role: str, path: str, lx: float, ly: float, z_surf: float, target_xyz, yaw=0.0,
                 sink=0.0, solid=True, shadow=False, cull=7000.0, extra_tags=(), override_mats=None):
        """Exact VillageGunshop-R4 proportional box fitting (preserves exact bed/furniture dimensions!)."""
        bmin, bmax = sm_bounds(path)
        sx = target_xyz[0] / max(bmax[0] - bmin[0], 1e-3)
        sy = target_xyz[1] / max(bmax[1] - bmin[1], 1e-3)
        sz = target_xyz[2] / max(bmax[2] - bmin[2], 1e-3)
        return seat_standing(role, path, lx, ly, z_surf, yaw=yaw, scale=(sx, sy, sz), sink=sink,
                             solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags, override_mats=override_mats)

    def seat_fitted(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                    target_cm=22.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=3200.0,
                    extra_tags=(), override_mats=None, check_ground=False):
        bmin, bmax = sm_bounds(path)
        span = max(bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2], 1e-3)
        sc = target_cm / span
        return seat_standing(role, path, lx, ly, z_surf, yaw=yaw, scale=sc, sink=sink,
                             pitch=pitch, roll=roll, solid=solid, shadow=shadow, cull=cull,
                             extra_tags=extra_tags, override_mats=override_mats, check_ground=check_ground)

    def full_mat_override(path: str, mat_obj) -> dict:
        n_slots = len(get_sm(path).get_editor_property("static_materials"))
        return {i: mat_obj for i in range(max(1, n_slots))}

    oak_bench_ov = full_mat_override(TAVERN_PREP, palette["Oak"])
    oak_stool_ov = full_mat_override(SMITH_STOOL, palette["Oak"])
    dark_stand_ov = full_mat_override(HERB_STAND, palette["DarkWood"])
    dark_door_ov = full_mat_override(NORM_DOOR, palette["DarkWood"])

    WILD = ("WitchHut.Wild",)
    OCC = ("WitchHut.Occupied",)

    # =========================================================================
    # 6A. EXPANDED 8.20m x 6.60m NORMANDY COTTAGE (Aligned 1:1 with C++ Doorway/Steps!)
    #     cot_y = -435.0 -> Front wall doorway at Y=-105 (C++ bCurrentlyIndoors: Y<-90!),
    #     Porch deck Y in [-93..+91] (C++ DoorOut=-15, StepTop=+50!),
    #     Steps end at Y=+201 (C++ StepFoot=+218, ClearingHub=+305!),
    #     Rear chimney at Y=-856 (1.94m inside our flat [-1050..+1050] terrace!).
    # =========================================================================
    cot_x, cot_y = 0.0, -435.0
    cot_z = 0.0        # Flat graded terrace datum (plinth extends down to -95 cm!)
    floor_z = 44.0     # Elevated +44 cm above flat dirt terrace -> ZERO floor grass ever!
    porch_z = 42.0

    def c_xy(dx, dy):
        return (cot_x + dx, cot_y + dy)

    queue_mesh("HeroCottage", A["SM_WitchHut_Cottage_R5"], make_tf((cot_x, cot_y, cot_z)),
               solid=True, shadow=True, cull=40000.0, extra_tags=("WitchHut.Solid",))

    # Front Door (dark weathered oak override, open inward cleanly clear of doorway aisle!)
    d_min, d_max = sm_bounds(NORM_DOOR)
    d_scale = 216.0 / max(d_max[2] - d_min[2], 1.0)
    queue_mesh("CottageDoor", NORM_DOOR,
               make_tf((*c_xy(-64.0, 322.0), floor_z - d_min[2] * d_scale), yaw=-112.0, scale=d_scale),
               solid=False, shadow=True, cull=12000.0, override_mats=dark_door_ov)

    # --- ZONE A: WEST SLEEPING ALCOVE (Approved VillageGunshop R4 Residential Suite!) ---
    # West wainscoting face is at X = -394; solid wall bay between West windows (-170 & +195) is Y in [-116..+141]!
    # Bed centered at (-278, +12), yaw=90 -> X in [-382..-174] (12 cm clear of wall!), Y in [-49..+73] (zero window overlap!)
    bed_h = seat_box("WitchBed", SMITH_BED, *c_xy(-278.0, 12.0), floor_z, (122.0, 208.0, 82.0),
                     yaw=90.0, solid=True, shadow=True, cull=8500.0, extra_tags=("WitchHut.Bed", "WitchHut.Solid"))
    ns_h = seat_standing("BedNightstand", GS_NIGHTSTAND, *c_xy(-356.0, 108.0), floor_z, yaw=90.0, scale=1.0,
                         solid=True, shadow=False, cull=6500.0)
    seat_fitted("BedsideCandle", Q["beeswax_candle_b"], *c_xy(-356.0, 102.0), floor_z + ns_h, yaw=18.0, target_cm=16.0, cull=3200.0)
    seat_standing("BedsideTankard", TAVERN_TANKARD, *c_xy(-348.0, 118.0), floor_z + ns_h, yaw=-24.0, scale=0.95, cull=3200.0)
    # Cozy woven showroom rugs (bedside + central hearth — separated cleanly with >45 cm gap, ZERO corner overlap!)
    seat_standing("BedRug", GS_RUG, *c_xy(-240.0, 28.0), floor_z + 0.3, yaw=90.0, scale=0.58, solid=False, cull=6500.0)
    seat_standing("HearthRug", GS_RUG, *c_xy(-74.0, -172.0), floor_z + 0.3, yaw=0.0, scale=0.64, solid=False, cull=6500.0)
    # Reading bench under NW window (height 86 < 96 cm sill -> zero window block!)
    seat_standing("NWWindowBench", GS_BENCH, *c_xy(-352.0, 198.0), floor_z, yaw=90.0, scale=0.92, solid=True, cull=6500.0)
    # Tall Normandy oak wardrobe in NE solid corner (clear of East window +130 & Front-R window +240!)
    seat_standing("NEOfficeWardrobe", GS_WARDROBE, *c_xy(352.0, 248.0), floor_z, yaw=-90.0, scale=0.96, solid=True, shadow=True, cull=7500.0)
    # Wrought-iron Wagon-Wheel Chandelier hanging cleanly from central king-post tie beam (Z_tie = 315 cm!)
    ch_min, ch_max = sm_bounds(GS_CHANDELIER)
    ch_scale = 0.88
    ch_top_z = cot_z + 306.0
    queue_mesh("CenterChandelier", GS_CHANDELIER,
               make_tf((*c_xy(0.0, -10.0), ch_top_z - ch_max[2] * ch_scale), yaw=18.0, scale=ch_scale),
               solid=False, shadow=False, cull=9500.0)

    # --- ZONE B: REAR-WEST HEARTH & FIREWOOD LOUNGE (Aligned 1:1 with Exterior Chimney X=-155!) ---
    seat_standing("InteriorFireplace", Q["medieval_fireplace"], *c_xy(-155.0, -276.0), floor_z, yaw=0.0, scale=1.08,
                  solid=True, shadow=True, cull=10000.0)
    seat_fitted("HearthLogs", Q["burnt_firepit_wood"], *c_xy(-155.0, -242.0), floor_z + 6.0, yaw=17.0, target_cm=58.0, cull=4200.0)
    seat_fitted("HearthSidePot", Q["cauldron_iron_side"], *c_xy(-42.0, -258.0), floor_z, yaw=37.0, target_cm=48.0, solid=True, cull=4500.0)
    seat_standing("HearthLogStack", CARP_LOG_STACK, *c_xy(-318.0, -262.0), floor_z, yaw=0.0, scale=0.82, solid=True, cull=5500.0)
    seat_standing("InteriorChest", WH_CHEST, *c_xy(-342.0, -152.0), floor_z, yaw=92.0, scale=0.92, solid=True, shadow=False, cull=6000.0)
    seat_fitted("ChestTopScroll", Q["medieval_scrolls"], *c_xy(-342.0, -156.0), floor_z + 56.0, yaw=32.0, target_cm=26.0, cull=3200.0)
    seat_fitted("HearthBones", Q["animal_bones_set"], *c_xy(-92.0, -198.0), floor_z, yaw=68.0, target_cm=34.0, cull=3200.0, extra_tags=WILD)
    seat_fitted("WitchStaff", WITCH_STAFF, *c_xy(-112.0, 290.0), floor_z, yaw=23.0, target_cm=166.0, pitch=10.0, roll=-6.0, cull=4000.0, extra_tags=WILD)

    # --- ZONE C: EAST APOTHECARY STUDY & DISPENSARY CABINET ---
    tbl_x, tbl_y = c_xy(256.0, 12.0)
    tbl_h = seat_standing("ApothecaryTable", Q["medieval_table"], tbl_x, tbl_y, floor_z, yaw=88.0, scale=1.0,
                          solid=True, shadow=True, cull=8000.0)
    tbl_top = floor_z + tbl_h - 1.0
    seat_fitted("TableManual", ALC_MANUAL_OPEN, tbl_x - 10.0, tbl_y + 20.0, tbl_top, yaw=-68.0, target_cm=38.0)
    seat_fitted("TableTray", ALC_TRAY, tbl_x + 14.0, tbl_y - 16.0, tbl_top, yaw=108.0, target_cm=42.0)
    seat_fitted("TableRedRoot", ALC_REDROOT, tbl_x + 21.0, tbl_y - 31.0, tbl_top + 2.0, yaw=31.0, target_cm=16.0)
    seat_fitted("TableBlueFungus", ALC_BLUEFUNGUS, tbl_x + 5.0, tbl_y - 24.0, tbl_top + 2.0, yaw=-48.0, target_cm=15.0)
    seat_fitted("TableBaseFluid", ALC_BASEFLUID, tbl_x + 18.0, tbl_y - 2.0, tbl_top + 2.0, yaw=122.0, target_cm=18.0)
    seat_fitted("TableCatalyst", ALC_CATALYST, tbl_x - 13.0, tbl_y - 48.0, tbl_top, yaw=57.0, target_cm=17.0)
    seat_fitted("TableWitchBottleA", WITCH_BOTTLE, tbl_x - 20.0, tbl_y + 58.0, tbl_top, yaw=27.0, target_cm=22.0, extra_tags=WILD)
    seat_fitted("TablePotionMed", POT_MEDIUM, tbl_x - 5.0, tbl_y + 66.0, tbl_top, yaw=64.0, target_cm=17.0)
    seat_fitted("TablePotionHigh", POT_HIGH, tbl_x + 24.0, tbl_y + 31.0, tbl_top, yaw=-19.0, target_cm=19.0)
    seat_fitted("TableCerBottles", Q["ceramic_bottles_pack"], tbl_x + 23.0, tbl_y - 59.0, tbl_top, yaw=47.0, target_cm=23.0)
    seat_fitted("TableScrolls", Q["medieval_scrolls"], tbl_x - 21.0, tbl_y - 14.0, tbl_top, yaw=33.0, target_cm=29.0)
    seat_fitted("TableCandleA", Q["beeswax_candle_a"], tbl_x - 29.0, tbl_y + 52.0, tbl_top, yaw=18.0, target_cm=20.0)
    seat_fitted("TableCandleB", Q["beeswax_candle_b"], tbl_x + 26.0, tbl_y + 11.0, tbl_top, yaw=-58.0, target_cm=16.0)
    seat_standing("TableDish", TAVERN_DISH, tbl_x - 16.0, tbl_y - 62.0, tbl_top, yaw=34.0, scale=0.82, cull=2800.0)
    seat_fitted("TableDishFungi", ECO_FUNGI_A, tbl_x - 15.0, tbl_y - 61.0, tbl_top + 2.0, yaw=62.0, target_cm=13.0)
    tb1_h = seat_fitted("TableBookStack1", MAGIC_BOOK_FMT.format(7), tbl_x - 23.0, tbl_y - 36.0, tbl_top, yaw=28.0, pitch=90.0, target_cm=23.0)
    seat_fitted("TableBookStack2", MAGIC_BOOK_FMT.format(10), tbl_x - 21.5, tbl_y - 34.5, tbl_top + tb1_h, yaw=-14.0, pitch=90.0, target_cm=22.0)

    # Researcher interior work anchor (exact OBB clearance on WEST side of table; stool tucked well clear under SE window!)
    mt_min, mt_max = sm_bounds(Q["medieval_table"])
    mt_half_x = 0.5 * (mt_max[1] - mt_min[1])  # rotated ~88 deg -> local Y is world X depth
    desk_anchor_x = tbl_x - (mt_half_x + 48.0)
    desk_anchor_y = tbl_y + 6.0
    seat_standing("TableStool", SMITH_STOOL, *c_xy(342.0, -148.0), floor_z, yaw=38.0, scale=1.0,
                  solid=True, cull=4500.0, override_mats=oak_stool_ov)
    seat_standing("CornerBrokenStool", TAVERN_BROKEN_STOOL, *c_xy(335.0, -252.0), floor_z, yaw=-134.0, scale=0.92, cull=3800.0, extra_tags=WILD)

    # Tall Carved Normandy Apothecary Dispensary Cabinet (SM_WitchHut_Shelf_R5: shelves at Z = 66, 108, 148, 184!)
    sh_x, sh_y = c_xy(175.0, -286.0)
    seat_standing("ApothecaryShelf", A["SM_WitchHut_Shelf_R5"], sh_x, sh_y, floor_z, yaw=0.0, scale=1.0,
                  solid=True, shadow=True, cull=8000.0)

    def sh_pt(dx, dy):
        return (sh_x + dx, sh_y + dy)

    # Shelf Tier 1 (Z = 66)
    seat_fitted("ShelfR1Basket", Q["old_wicker_basket"], *sh_pt(-54.0, 2.0), floor_z + 66.0, yaw=24.0, target_cm=32.0)
    seat_fitted("ShelfR1Jar", Q["old_ceramic_jar"], *sh_pt(-14.0, -2.0), floor_z + 66.0, yaw=110.0, target_cm=31.0)
    seat_fitted("ShelfR1CerBot", Q["ceramic_bottles_pack"], *sh_pt(18.0, 4.0), floor_z + 66.0, yaw=-22.0, target_cm=22.0)
    seat_fitted("ShelfR1Pitcher", TAVERN_PITCHER, *sh_pt(52.0, 1.0), floor_z + 66.0, yaw=-130.0, target_cm=26.0)
    # Shelf Tier 2 (Z = 108)
    seat_fitted("ShelfR2Root", ALC_REDROOT, *sh_pt(-54.0, 2.0), floor_z + 108.0, yaw=45.0, target_cm=18.0)
    seat_standing("ShelfR2Dish", TAVERN_DISH, *sh_pt(-22.0, 2.0), floor_z + 108.0, yaw=22.0, scale=0.76, cull=2800.0)
    seat_fitted("ShelfR2Fungus", ALC_BLUEFUNGUS, *sh_pt(-22.0, 2.0), floor_z + 110.0, yaw=-35.0, target_cm=14.0)
    seat_fitted("ShelfR2PotMed", POT_MEDIUM, *sh_pt(14.0, -2.0), floor_z + 108.0, yaw=36.0, target_cm=18.0)
    seat_fitted("ShelfR2PotSpec", POT_SPECIAL, *sh_pt(38.0, 3.0), floor_z + 108.0, yaw=115.0, target_cm=20.0)
    seat_fitted("ShelfR2Candle", Q["beeswax_candle_b"], *sh_pt(62.0, 4.0), floor_z + 108.0, yaw=-25.0, target_cm=16.0)
    # Shelf Tier 3 (Z = 148 — Grimoires & Scrolls!)
    for bi, bx_o in enumerate((-62.0, -54.0, -46.0, -38.0)):
        seat_fitted(f"ShelfBook_{bi}", MAGIC_BOOK_FMT.format(bi + 1), *sh_pt(bx_o, 0.0), floor_z + 148.0, yaw=180.0 + bi * 2.0, target_cm=25.0)
    sb1_h = seat_fitted("ShelfBookFlat1", MAGIC_BOOK_FMT.format(5), *sh_pt(-4.0, 1.0), floor_z + 148.0, yaw=-16.0, pitch=90.0, target_cm=24.0)
    seat_fitted("ShelfBookFlat2", MAGIC_BOOK_FMT.format(8), *sh_pt(-2.5, 2.5), floor_z + 148.0 + sb1_h, yaw=18.0, pitch=90.0, target_cm=23.0)
    seat_fitted("ShelfScrollA", Q["medieval_scrolls"], *sh_pt(34.0, 2.0), floor_z + 148.0, yaw=14.0, target_cm=24.0)
    seat_fitted("ShelfPotHigh", POT_HIGH, *sh_pt(60.0, -2.0), floor_z + 148.0, yaw=-40.0, target_cm=20.0)
    # Shelf Tier 4 (Z = 184)
    seat_fitted("ShelfSkull", Q["horned_animal_skull"], *sh_pt(-44.0, 4.0), floor_z + 184.0, yaw=-24.0, target_cm=28.0, extra_tags=WILD)
    seat_fitted("ShelfR4Scroll", Q["medieval_scrolls"], *sh_pt(4.0, 2.0), floor_z + 184.0, yaw=-22.0, target_cm=24.0)
    seat_standing("ShelfSieve", HERB_SIEVE, *sh_pt(46.0, 2.0), floor_z + 184.0, yaw=44.0, scale=0.68, cull=3000.0)

    # --- ZONE D: FRONT ENTRY CORNERS, WINDOW SILLS & OVERHEAD ATTIC LOFT DECK ---
    seat_standing("InteriorBarrel", WH_BARREL, *c_xy(132.0, 274.0), floor_z, yaw=27.0, scale=0.92, solid=True, cull=5500.0)
    seat_standing("InteriorSack", WH_SACK_BURLAP, *c_xy(186.0, 278.0), floor_z, yaw=-41.0, scale=0.86, solid=False, cull=4500.0)
    seat_fitted("InteriorBasket", Q["old_wicker_basket"], *c_xy(-138.0, 276.0), floor_z, yaw=47.0, target_cm=48.0, solid=True, cull=4200.0)
    seat_fitted("BasketShroom", Q["bolete_mushrooms"], *c_xy(-140.0, 274.0), floor_z + 22.0, yaw=28.0, target_cm=22.0, cull=3200.0)
    # Overhead Rear Storage Loft Deck (Z = cot_z + 295 cm, X in [+75..+345], Y in [-290..-185])
    loft_z = cot_z + 295.0
    seat_standing("LoftCrateA", WH_CRATE_A, *c_xy(120.0, -245.0), loft_z, yaw=12.0, scale=0.82, cull=6500.0)
    seat_standing("LoftCrateB", WH_CRATE_A, *c_xy(215.0, -250.0), loft_z, yaw=-16.0, scale=0.76, cull=6500.0)
    seat_standing("LoftSack", WH_SACK_JUTE, *c_xy(295.0, -240.0), loft_z, yaw=34.0, scale=0.85, cull=6000.0)
    seat_fitted("LoftBasket", Q["old_wicker_basket"], *c_xy(168.0, -205.0), loft_z, yaw=-24.0, target_cm=44.0, cull=5500.0)

    # Interior Window Sills (Z = 140 cm exact sill height!)
    seat_standing("WinPotW0", HERB_POT, *c_xy(-388.0, -172.0), 140.0, yaw=28.0, scale=0.82, cull=3200.0)
    seat_fitted("WinCandleE0", Q["beeswax_candle_a"], *c_xy(388.0, -152.0), 140.0, yaw=20.0, target_cm=19.0, cull=3200.0)
    seat_fitted("WinBottleE1", POT_HIGH, *c_xy(388.0, 128.0), 140.0, yaw=-42.0, target_cm=18.0, cull=3000.0)
    seat_fitted("WinShroomFL", Q["bolete_mushrooms"], *c_xy(-238.0, 310.0), 140.0, yaw=52.0, target_cm=15.0, cull=3000.0)
    seat_fitted("WinCandleFR", Q["beeswax_candle_b"], *c_xy(238.0, 310.0), 140.0, yaw=40.0, target_cm=18.0, cull=3200.0)

    # --- PORCH & EXTERIOR COTTAGE DRESSING ---
    lp_min, lp_max = sm_bounds(Q["hanging_iron_lamp"])
    lamp_h = lp_max[2] - lp_min[2]
    # PorchLanternHook sits on cottage at (96.0, 562.0, 256.0)!
    porch_lamp_xy = c_xy(96.0, 562.0)
    porch_lamp_z = cot_z + 254.0 - lamp_h
    seat_standing("PorchHangingLamp", Q["hanging_iron_lamp"], porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z, yaw=18.0, scale=1.0, cull=7500.0)
    crate_h = seat_standing("PorchCrate", WH_CRATE_A, *c_xy(-228.0, 412.0), porch_z, yaw=18.0, scale=0.88, solid=True, cull=6000.0)
    seat_fitted("PorchCrateJar", Q["old_ceramic_jar"], *c_xy(-232.0, 408.0), porch_z + crate_h, yaw=-34.0, target_cm=32.0, cull=4000.0)
    seat_standing("PorchCrateTankard", TAVERN_TANKARD, *c_xy(-204.0, 424.0), porch_z + crate_h, yaw=52.0, scale=1.0, cull=3200.0)
    seat_standing("PorchBarrel", WH_BARREL, *c_xy(234.0, 404.0), porch_z, yaw=-19.0, scale=0.92, solid=True, cull=6000.0)
    seat_fitted("PorchBasket", Q["old_wicker_basket"], *c_xy(222.0, 466.0), porch_z, yaw=64.0, target_cm=46.0, cull=4500.0)
    seat_standing("PorchSack", WH_SACK_JUTE, *c_xy(-172.0, 462.0), porch_z, yaw=-31.0, scale=0.84, cull=4500.0)
    for hx, hdy, hdz, hyaw, hp in (
        (-218.0, 510.0, 250.0, 14.0, HERB_DRY), (-150.0, 510.0, 246.0, -32.0, HERB_FLOWER),
        ( 156.0, 510.0, 248.0, 22.0, HERB_DRY), ( 228.0, 510.0, 244.0, -48.0, HERB_FLOWER),
    ):
        queue_mesh("PorchHangingHerb", hp, make_tf((*c_xy(hx, hdy), cot_z + hdz), yaw=hyaw), cull=5000.0)

    # Quixel climbing English Ivy hugging cottage plinth & corners
    for dx, dy, dz, iyaw, isc in (
        (-360.0, 344.0, cot_z + 24.0, 0.0, 1.00), (360.0, 344.0, cot_z + 22.0, 180.0, 0.94),
        (-422.0, -24.0, cot_z + 18.0, 90.0, 1.08), (422.0, -40.0, cot_z + 20.0, -90.0, 1.04),
        (-155.0, -405.0, cot_z + 16.0, 180.0, 1.02),
    ):
        seat_standing("QuixelIvy", Q["english_ivy"], *c_xy(dx, dy), dz, yaw=iyaw, scale=isc, cull=9500.0)

    # =========================================================================
    # 6B. OUTDOOR CAULDRON HEARTH COMPLEX (0.0 cm AIR GAP ON FLAT Z=0 TERRACE!)
    # =========================================================================
    caul_x, caul_y = 350.0, 360.0
    caul_yaw = -20.0
    caul_z = gz_rel(caul_x, caul_y)
    queue_mesh("CauldronRig", A["SM_WitchHut_CauldronRig_R5"], make_tf((caul_x, caul_y, caul_z), yaw=caul_yaw),
               solid=True, shadow=True, cull=24000.0, extra_tags=("WitchHut.Solid",), check_ground=True)
    # CRITICAL ZERO-GAP FIT: Trivet top is Z=+19.0 cm -> cauldron legs at Z=+18.0 cm embed 1.0 cm solidly,
    # AND cauldron lug ears meet the forged bail arch loops at Z=+69.0 cm with 0.0 cm air gap!
    caul_h = seat_standing("HeroQuixelCauldron", Q["cauldron_iron_hero"], caul_x, caul_y, caul_z + 18.0,
                           yaw=caul_yaw, scale=1.0, solid=False, shadow=True, cull=16000.0)
    queue_mesh("CauldronLiquidWild", A["SM_WitchHut_CauldronLiquid_R5"],
               make_tf((caul_x, caul_y, caul_z + 18.0 + caul_h * 0.76), yaw=0.0, scale=1.0),
               solid=False, shadow=False, cull=14000.0, extra_tags=WILD)
    queue_mesh("CauldronLiquidOccupied", A["SM_WitchHut_CauldronLiquid_R5"],
               make_tf((caul_x, caul_y, caul_z + 18.0 + caul_h * 0.76), yaw=0.0, scale=1.0),
               solid=False, shadow=False, cull=14000.0, extra_tags=OCC, override_mats={0: palette["HerbBrewAmber"]})

    # Outdoor prep bench, water barrel, chopping stump & neat firewood stack (all on flat Z=0 terrace!)
    pb_x, pb_y = 575.0, 160.0
    pb_z = gz_rel(pb_x, pb_y)
    pb_h = seat_standing("OutdoorPrepBench", TAVERN_PREP, pb_x, pb_y, pb_z, yaw=-72.0, scale=0.96, sink=2.0,
                         solid=True, shadow=True, cull=10000.0, override_mats=oak_bench_ov, check_ground=True)
    pb_top = pb_z - 2.0 + pb_h
    seat_fitted("PrepPot", Q["cauldron_iron_side"], pb_x - 10.0, pb_y - 34.0, pb_top, yaw=25.0, target_cm=42.0, cull=5500.0)
    seat_fitted("PrepBottleA", WITCH_BOTTLE, pb_x + 6.0, pb_y + 12.0, pb_top, yaw=15.0, target_cm=22.0, cull=4000.0, extra_tags=WILD)
    seat_fitted("PrepBottleB", POT_MEDIUM, pb_x + 16.0, pb_y + 26.0, pb_top, yaw=-35.0, target_cm=18.0, cull=4000.0)
    seat_fitted("PrepJar", Q["old_ceramic_jar"], pb_x - 8.0, pb_y + 44.0, pb_top, yaw=64.0, target_cm=30.0, cull=4500.0)
    seat_fitted("PrepRedRoot", ALC_V3_RED, pb_x - 14.0, pb_y + 18.0, pb_top, yaw=10.0, target_cm=19.0, cull=4000.0)

    seat_standing("OutdoorWaterBarrel", WH_BARREL, 575.0, 298.0, gz_rel(575.0, 298.0), yaw=24.0, scale=0.96, sink=2.0,
                  solid=True, shadow=True, cull=9500.0, check_ground=True)
    seat_standing("ChopStump", LM_CHOP_STUMP, 555.0, 395.0, gz_rel(555.0, 395.0), yaw=32.0, scale=1.0, sink=3.0,
                  solid=True, shadow=True, cull=9500.0, check_ground=True)
    seat_standing("BarkChips", LM_BARK_CHIP, 550.0, 400.0, gz_rel(550.0, 400.0), yaw=15.0, scale=1.05, sink=1.5, cull=4500.0)
    seat_standing("FirewoodStack", CARP_LOG_STACK, 545.0, -55.0, gz_rel(545.0, -55.0), yaw=88.0, scale=1.05, sink=2.0,
                  solid=True, shadow=True, cull=12000.0, check_ground=True)
    seat_fitted("BrewBucket", LM_BUCKET, 452.0, 452.0, gz_rel(452.0, 452.0), yaw=42.0, target_cm=42.0, sink=2.0, cull=5500.0, check_ground=True)
    seat_fitted("BrewRope", LM_ROPE, 488.0, 422.0, gz_rel(488.0, 422.0), yaw=12.0, target_cm=44.0, sink=1.5, cull=4500.0, check_ground=True)

    # =========================================================================
    # 6C. GROUNDED 24cm ASHLAR RUNESTONE DAIS & FORGED GOTHIC CAGE
    #     Centered at (-315, +365) -> 100% inside C++ bOnDais radius & wide open walkways!
    # =========================================================================
    cage_x, cage_y = -315.0, 365.0
    cage_yaw = 18.0
    cage_z = gz_rel(cage_x, cage_y)
    cage_floor_z = cage_z + 24.0  # Exact R5 beveled flagstone dais top!
    queue_mesh("CageBase", A["SM_WitchHut_CageBase_R5"], make_tf((cage_x, cage_y, cage_z), yaw=cage_yaw),
               solid=True, shadow=True, cull=28000.0, extra_tags=("WitchHut.Solid",), check_ground=True)
    queue_mesh("CageBarrier", A["SM_WitchHut_CageBarrier_R5"], make_tf((cage_x, cage_y, cage_z), yaw=cage_yaw),
               solid=True, shadow=False, cull=28000.0,
               extra_tags=("WitchHut.CageLocked", "WitchHut.Solid", "WitchHut.Wild"), movable=True)

    # Wild ritual props around dais perimeter
    for deg_c, rad_c, ck, csz, cpitch in (
        (40.0, 212.0, "beeswax_candle_a", 24.0, 0.0), (114.0, 212.0, "beeswax_candle_b", 22.0, 0.0),
        (168.0, 210.0, "beeswax_candle_a", 19.0, 82.0), (232.0, 210.0, "beeswax_candle_a", 25.0, 0.0),
        (296.0, 212.0, "beeswax_candle_b", 18.0, 0.0),
    ):
        ang = math.radians(deg_c)
        seat_fitted("RitualCandle", Q[ck], cage_x + rad_c * math.cos(ang), cage_y + rad_c * math.sin(ang),
                    cage_z + 12.0, yaw=deg_c + 24.0, pitch=cpitch, target_cm=csz, cull=5000.0, extra_tags=WILD)
    seat_standing("CapturedMageChest", WH_CHEST, -545.0, 145.0, gz_rel(-545.0, 145.0), yaw=56.0, scale=0.92, sink=2.0,
                  solid=True, shadow=True, cull=9500.0, extra_tags=WILD, check_ground=True)
    seat_standing("CapturedMageSack", WH_SACK_BURLAP, -585.0, 205.0, gz_rel(-585.0, 205.0), yaw=34.0, scale=0.86, sink=2.0,
                  cull=6000.0, extra_tags=WILD, check_ground=True)
    for bx, by, bid, byaw in ((-488.0, 128.0, 2, 24.0), (-468.0, 112.0, 5, -43.0), (-502.0, 102.0, 8, 78.0)):
        seat_fitted("SpilledGrimoire", MAGIC_BOOK_FMT.format(bid), bx, by, gz_rel(bx, by), yaw=byaw, target_cm=25.0, roll=90.0, sink=1.0, cull=4200.0, extra_tags=WILD)

    # Occupied Botanical Specimen Table on dais (exact measure -> ZERO stool/table/obelisk clip!)
    tp_min, tp_max = sm_bounds(TAVERN_PREP)
    tp_span_x, tp_span_y = tp_max[0] - tp_min[0], tp_max[1] - tp_min[1]
    rad_entry = math.radians(cage_yaw)
    nx_e, ny_e = math.cos(rad_entry), math.sin(rad_entry)
    tx_e, ty_e = -ny_e, nx_e
    if tp_span_x >= tp_span_y:
        st_yaw, half_dep = cage_yaw + 90.0, 0.5 * tp_span_y
    else:
        st_yaw, half_dep = cage_yaw, 0.5 * tp_span_x

    st_x, st_y = cage_x - nx_e * 34.0, cage_y - ny_e * 34.0
    st_h = seat_standing("OccSpecimenTable", TAVERN_PREP, st_x, st_y, cage_floor_z, yaw=st_yaw, scale=1.0,
                         solid=True, shadow=True, cull=12000.0, extra_tags=OCC, override_mats=oak_bench_ov)
    st_top = cage_floor_z + st_h

    def st_pt(along_cm: float, depth_cm: float):
        return (st_x + tx_e * along_cm + nx_e * depth_cm, st_y + ty_e * along_cm + ny_e * depth_cm)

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
    seat_standing("OccStool", SMITH_STOOL, *st_pt(-28.0, -(half_dep + 36.0)), cage_floor_z, yaw=cage_yaw + 12.0, scale=1.0,
                  solid=True, cull=6500.0, extra_tags=OCC, override_mats=oak_stool_ov)
    seat_standing("OccSieve", HERB_SIEVE, *st_pt(46.0, -(half_dep + 34.0)), cage_floor_z, yaw=-26.0, scale=0.88, cull=4500.0, extra_tags=OCC)

    spec_anchor_x, spec_anchor_y = st_pt(0.0, half_dep + 46.0)
    spec_anchor_yaw = cage_yaw + 180.0
    dais_out_x, dais_out_y = cage_x + nx_e * 282.0, cage_y + ny_e * 282.0
    dais_in_x, dais_in_y = cage_x + nx_e * 136.0, cage_y + ny_e * 136.0

    # --- NW SUNLIT HERB DRYING & CRATE YARD (Matched to C++ bAtHerbRack: Y>470, X<-80!) ---
    od_x, od_y, od_yaw = -250.0, 735.0, 22.0
    od_z = gz_rel(od_x, od_y)
    seat_standing("OccDryingStand", HERB_STAND, od_x, od_y, od_z, yaw=od_yaw, scale=1.0, sink=2.0,
                  solid=True, shadow=True, cull=9500.0, extra_tags=OCC, override_mats=dark_stand_ov, check_ground=True)
    for off_u, hp, tyaw in ((-36.0, HERB_DRY, 24.0), (-12.0, HERB_FLOWER, 120.0), (14.0, HERB_DRY, -60.0), (38.0, HERB_FLOWER, 38.0)):
        rad_od = math.radians(od_yaw)
        queue_mesh("OccHangingHerb", hp, make_tf((od_x + off_u * math.cos(rad_od), od_y + off_u * math.sin(rad_od), od_z + 160.0), yaw=tyaw),
                   cull=5500.0, extra_tags=OCC)
    seat_standing("OccCrate1", WH_CRATE_A, -378.0, 705.0, gz_rel(-378.0, 705.0), yaw=24.0, scale=0.92, sink=2.0,
                  solid=True, shadow=True, cull=9500.0, extra_tags=OCC, check_ground=True)
    seat_standing("OccCrate2", WH_CRATE_A, -334.0, 782.0, gz_rel(-334.0, 782.0), yaw=-18.0, scale=0.84, sink=2.0,
                  solid=False, cull=8500.0, extra_tags=OCC, check_ground=True)
    seat_standing("OccSack1", WH_SACK_JUTE, -365.0, 650.0, gz_rel(-365.0, 650.0), yaw=18.0, scale=0.90, sink=2.0,
                  cull=6500.0, extra_tags=OCC, check_ground=True)

    # =========================================================================
    # 6D. WEATHERED NORMANDY TIMBER-STONE COMPOUND PERIMETER + TWIN GATEPOSTS + TOTEMS
    #     All seated on flat Z=0 terrace (-42 cm footings -> ZERO floating anywhere!)
    #     Road enters dead-center at X_local ≈ +102, Y_local = +875 -> 4.75m wide gateway!
    # =========================================================================
    nl_bmin, nl_bmax = sm_bounds(NORM_LANTERN)
    nl_sc = 32.0 / max(nl_bmax[2] - nl_bmin[2], 1e-3)
    gate_lantern_lights = []

    for gname, gx, gy, gyaw in (("GatePostW", -135.0, 875.0, 0.0), ("GatePostE", 340.0, 875.0, 180.0)):
        gz = gz_rel(gx, gy)
        queue_mesh(gname, A["SM_WitchHut_GatePost_R5"], make_tf((gx, gy, gz), yaw=gyaw),
                   solid=True, shadow=True, cull=22000.0, extra_tags=("WitchHut.Solid",), check_ground=True)
        # GateLanternHook sits at local (+52, 0, +208) -> hang iron lantern cleanly from forged hook!
        rad = math.radians(gyaw)
        hx, hy = gx + 52.0 * math.cos(rad), gy + 52.0 * math.sin(rad)
        hz = gz + 206.0 - 32.0
        queue_mesh("GateLantern", NORM_LANTERN, make_tf((hx, hy, hz - nl_bmin[2] * nl_sc), yaw=gyaw, scale=nl_sc), cull=12000.0)
        gate_lantern_lights.append((hx, hy, hz + 14.0))

    # Closed perimeter fence runs along terrace edge (panel span = 260 cm, pivot centered, left post at -130!)
    # Place exact end-to-end segments along West, Rear, East, and Front Wings + closing FencePosts!
    def add_fence_run(run_name: str, pts, broken_indices=()):
        for seg_i, ((ax, ay), (bx, by)) in enumerate(zip(pts, pts[1:])):
            dist = math.hypot(bx - ax, by - ay)
            n_pan = max(1, int(round(dist / 260.0)))
            yaw = math.degrees(math.atan2(by - ay, bx - ax))
            for k in range(n_pan):
                t0, t1 = k / n_pan, (k + 1) / n_pan
                mx = 0.5 * ((ax + (bx - ax) * t0) + (ax + (bx - ax) * t1))
                my = 0.5 * ((ay + (by - ay) * t0) + (ay + (by - ay) * t1))
                sc_x = (dist / n_pan) / 260.0
                mesh_k = A["SM_WitchHut_FenceBroken_R5"] if ((seg_i * 10 + k) in broken_indices) else A["SM_WitchHut_FencePanel_R5"]
                queue_mesh(f"{run_name}_P", mesh_k, make_tf((mx, my, gz_rel(mx, my)), yaw=yaw, scale=(sc_x, 1.0, 1.0)),
                           solid=True, shadow=False, cull=18000.0, check_ground=True)
        ex_p, ey_p = pts[-1]
        queue_mesh(f"{run_name}_End", A["SM_WitchHut_FencePost_R5"], make_tf((ex_p, ey_p, gz_rel(ex_p, ey_p)), yaw=0.0),
                   solid=True, shadow=False, cull=18000.0, check_ground=True)

    # West-to-Rear-to-East continuous compound wall & front wings joining the twin GatePosts!
    add_fence_run("FenceFrontW", [(-165.0, 875.0), (-585.0, 860.0), (-755.0, 660.0)], broken_indices=(1,))
    add_fence_run("FenceWest",   [(-755.0, 660.0), (-775.0, 140.0), (-760.0, -380.0), (-675.0, -860.0)], broken_indices=(2,))
    add_fence_run("FenceRear",   [(-675.0, -860.0), (-150.0, -905.0), (410.0, -890.0), (725.0, -790.0)], broken_indices=(1, 4))
    add_fence_run("FenceEast",   [(725.0, -790.0), (775.0, -260.0), (765.0, 280.0), (710.0, 745.0)], broken_indices=(3,))
    add_fence_run("FenceFrontE", [(710.0, 745.0), (370.0, 875.0)], broken_indices=())

    # Wild Braided-Rope Totems (2 hero totems flanking inner clearing; tagged WitchHut.Wild!)
    totem_lantern_lights = []
    for ti, (tx, ty, tyaw) in enumerate(((435.0, 635.0, -145.0), (-455.0, 650.0, -35.0))):
        tz = gz_rel(tx, ty)
        queue_mesh("WitchTotem", A["SM_WitchHut_Totem_R5"], make_tf((tx, ty, tz), yaw=tyaw),
                   solid=True, shadow=True, cull=22000.0, extra_tags=("WitchHut.Solid", "WitchHut.Wild"), check_ground=True)
        rad = math.radians(tyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        seat_fitted("TotemSkull", Q["horned_animal_skull"], tx + ca * 10.0, ty + sa * 10.0, tz + 190.0, yaw=tyaw, target_cm=44.0, cull=9500.0, extra_tags=WILD)
        hx, hy, hz = tx + ca * 52.0 - sa * 5.0, ty + sa * 52.0 + ca * 5.0, tz + 220.0 - lamp_h
        seat_standing("TotemLamp", Q["hanging_iron_lamp"], hx, hy, hz, yaw=tyaw, scale=0.95, cull=11000.0, extra_tags=WILD)
        totem_lantern_lights.append((hx, hy, hz + lamp_h * 0.42))
        queue_mesh("TotemHerb", HERB_DRY, make_tf((tx - ca * 42.0, ty - sa * 42.0, tz + 178.0), yaw=tyaw + 90.0), cull=6500.0, extra_tags=WILD)

    # Woodland Perimeter Silhouette & OldChapel / VillageWallRoots Foundation Grounding
    seat_standing("DeadTreeA", NORM_DEAD_TREE_A, -660.0, -140.0, gz_rel(-660.0, -140.0), yaw=28.0, scale=0.86, sink=26.0, solid=True, shadow=True, cull=32000.0)
    seat_standing("DeadTreeB", NORM_DEAD_TREE_B,  675.0,  220.0, gz_rel( 675.0,  220.0), yaw=-112.0, scale=0.82, sink=24.0, solid=True, shadow=True, cull=32000.0)
    for sx, sy, syaw, ssc in ((-610.0, 520.0, 24.0, 1.02), (630.0, 520.0, -68.0, 0.94), (-580.0, -680.0, 142.0, 1.08), (585.0, -640.0, 52.0, 0.95)):
        seat_standing("MossyStump", Q["mossy_tree_stump"], sx, sy, gz_rel(sx, sy), yaw=syaw, scale=ssc, sink=10.0, solid=True, shadow=True, cull=16000.0)

    # OldChapel / VillageWallRoots-style mossy boulders & cobbles tucked along cottage ashlar plinth & fence roots!
    for bpath, bx, by, byaw, bsc, bsink in (
        (RL_BOULDER_A, -445.0, -120.0,  24.0, 0.95, 22.0), (RL_BOULDER_B,  445.0, -125.0, -58.0, 0.92, 20.0),
        (RL_BOULDER_A, -448.0, -640.0, 132.0, 1.05, 24.0), (RL_BOULDER_B,  445.0, -660.0, -95.0, 1.02, 22.0),
        (RL_SHELF_ROCK, -260.0, -795.0,  18.0, 1.00, 20.0), (RL_BOULDER_A,  195.0, -790.0, -45.0, 0.96, 20.0),
        (RL_BOULDER_B, -680.0,  495.0,  45.0, 1.05, 22.0), (RL_BOULDER_A,  685.0,  580.0, -24.0, 1.02, 20.0),
        (RL_BOULDER_B, -210.0,  850.0,  12.0, 0.82, 18.0), (RL_BOULDER_A,  415.0,  845.0, -38.0, 0.85, 18.0),
    ):
        seat_standing("WallRootBoulder", bpath, bx, by, gz_rel(bx, by), yaw=byaw, scale=bsc, sink=bsink, solid=True, shadow=False, cull=20000.0)

    for lpath, lx, ly, lyaw, lsc, lsink in (
        (RL_MOSSY_LOG, -595.0, 740.0, 34.0, 1.00, 10.0), (RL_DRIFTWOOD_A, 610.0, 665.0, -48.0, 0.95, 8.0),
        (ECO_NURSE_LOG, -645.0, -480.0, 62.0, 0.90, 12.0), (RL_DRIFTWOOD_A, 595.0, -510.0, 18.0, 0.92, 8.0),
    ):
        seat_standing("MossyLog", lpath, lx, ly, gz_rel(lx, ly), yaw=lyaw, scale=lsc, sink=lsink, solid=False, cull=15000.0)

    rng = random.Random(20261130)
    # Wall-root cobbles flanking porch stair cheeks, cottage plinth corners & gatepost piers
    for ci, (cx_s, cy_s) in enumerate((
        (-155, 160), (155, 165), (-265, 105), (265, 108), (-435, -365), (435, -385),
        (-438, -560), (438, -540), (-190, 865), (395, 862), (240, 445), (-490, 465),
    )):
        seat_fitted("WallRootCobble", RL_COBBLE_A if (ci % 2 == 0) else RL_COBBLE_B, cx_s, cy_s, gz_rel(cx_s, cy_s),
                    yaw=rng.uniform(0, 360), target_cm=rng.uniform(28.0, 42.0), sink=4.0, cull=6500.0)

    # Glade ferns & bolete mushrooms tucked strictly along plinth roots & perimeter fences (ZERO on open courtyard/floor!)
    ferns = (RL_FERN_A, RL_FERN_B, RL_FERN_C)
    for fi, (fx, fy) in enumerate((
        (-442, -260), (-446, -455), (-440, -690), (-340, -792), (-30, -796), (260, -790), (442, -610), (444, -290),
        (-345, 96), (345, 96), (-165, 195), (165, 195), (-690, 260), (-695, 520), (-545, 795), (-240, 845),
        (435, 835), (665, 675), (710, 390), (715, 60), (695, -240), (655, -620), (-625, -730), (-690, -240),
    )):
        seat_standing("WallRootFern", ferns[fi % 3], fx + rng.uniform(-14, 14), fy + rng.uniform(-14, 14), gz_rel(fx, fy),
                      yaw=rng.uniform(0, 360), scale=rng.uniform(0.85, 1.25), sink=3.0, cull=8500.0)
    for mx, my in (
        (-444, -195), (444, -210), (-442, -595), (442, -575), (-585, 490), (605, 485),
        (-185, 845), (385, 845), (-350, 110), (350, 110), (520, -10), (-560, -640),
    ):
        seat_fitted("BoleteShroom", Q["bolete_mushrooms"], mx, my, gz_rel(mx, my),
                    yaw=rng.uniform(0, 360), target_cm=rng.uniform(22.0, 32.0), sink=2.0, cull=4800.0)

    # =========================================================================
    # 6E. COMMIT COMPOUND COMPONENTS, WARM BALANCED LIGHTING & VFX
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

    def add_flame_card_to(p_h, lx, ly, lz, w=12.0, h=14.0, cull=3600.0, tags=()):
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

    def add_light_to(p_h, lx, ly, lz, rgb, intensity_lm, radius=680.0, max_dist=4800.0, tags=()):
        li = add_sub_to(p_h, u.PointLightComponent)
        li.set_mobility(u.ComponentMobility.MOVABLE)
        li.set_relative_location(u.Vector(lx, ly, lz), False, True)
        li.set_editor_property("intensity_units", u.LightUnits.LUMENS)
        li.set_intensity(float(intensity_lm))
        li.set_light_color(u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        li.set_attenuation_radius(float(radius))
        li.set_cast_shadows(False)
        li.set_editor_property("use_inverse_squared_falloff", False)
        li.set_editor_property("light_falloff_exponent", 2.2)
        li.set_editor_property("max_draw_distance", float(max_dist))
        li.set_editor_property("max_distance_fade_range", 800.0)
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

    # Interior warm city-shop lighting (hearth + chandelier + study candle + bedside candle; ZERO exterior green bleed!)
    add_vfx_to(parent, VFX_HEARTH, *c_xy(-155.0, -242.0), floor_z + 18.0, scale=0.88)
    add_flame_card_to(parent, *c_xy(-155.0, -242.0), floor_z + 24.0, w=26.0, h=30.0, cull=3600.0)
    add_light_to(parent, *c_xy(-155.0, -225.0), floor_z + 52.0, (1.0, 0.68, 0.32), 42.0, radius=620.0, max_dist=3600.0)
    add_light_to(parent, *c_xy(0.0, -10.0), cot_z + 245.0, (1.0, 0.78, 0.48), 36.0, radius=640.0, max_dist=3600.0)
    add_flame_card_to(parent, tbl_x - 29.0, tbl_y + 52.0, tbl_top + 21.0, w=5.0, h=7.0, cull=2400.0)
    add_flame_card_to(parent, *c_xy(-356.0, 102.0), floor_z + ns_h + 16.5, w=4.5, h=6.5, cull=2400.0)
    add_vfx_to(parent, VFX_CHIMNEY_SMOKE, *c_xy(-166.0, -374.0), cot_z + 725.0, scale=0.95)

    # Porch & GatePost warm lanterns
    add_flame_card_to(parent, porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.42, w=11.0, h=13.0, cull=4200.0)
    add_light_to(parent, porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.36, (1.0, 0.76, 0.42), 28.0, radius=540.0, max_dist=4800.0)
    for lx, ly, lz in gate_lantern_lights:
        add_flame_card_to(parent, lx, ly, lz, w=11.0, h=13.0, cull=5200.0)
        add_light_to(parent, lx, ly, lz - 6.0, (1.0, 0.76, 0.42), 26.0, radius=560.0, max_dist=5200.0)

    # Cauldron fire & Wild vs Occupied brew glow (tight radii so ZERO bleed through cottage stone walls!)
    add_vfx_to(parent, VFX_CAMPFIRE, caul_x, caul_y, caul_z + 10.0, scale=0.88)
    add_flame_card_to(parent, caul_x - 3.0, caul_y + 3.0, caul_z + 17.0, w=30.0, h=30.0, cull=6200.0)
    add_light_to(parent, caul_x, caul_y, caul_z + 24.0, (1.0, 0.56, 0.22), 36.0, radius=540.0, max_dist=5200.0)
    add_vfx_to(parent, VFX_POISON_GAS, caul_x, caul_y, caul_z + 18.0 + caul_h * 0.78, scale=0.46, tags=WILD)
    add_light_to(parent, caul_x, caul_y, caul_z + 18.0 + caul_h + 22.0, (0.28, 0.92, 0.44), 24.0, radius=420.0, max_dist=4800.0, tags=WILD)
    add_light_to(parent, cage_x, cage_y, cage_floor_z + 145.0, (0.30, 0.88, 0.68), 28.0, radius=460.0, max_dist=5200.0, tags=("WitchHut.CageLocked", "WitchHut.Wild"))
    for lx, ly, lz in totem_lantern_lights:
        add_flame_card_to(parent, lx, ly, lz, w=10.0, h=12.0, cull=5200.0, tags=WILD)
        add_light_to(parent, lx, ly, lz - 6.0, (0.94, 0.84, 0.46), 22.0, radius=460.0, max_dist=5000.0, tags=WILD)
    add_vfx_to(parent, VFX_GROUND_MIST, 20.0, 320.0, gz_rel(20.0, 320.0) + 12.0, scale=1.10, tags=WILD)

    add_light_to(parent, caul_x, caul_y, caul_z + 18.0 + caul_h + 22.0, (1.0, 0.70, 0.26), 24.0, radius=480.0, max_dist=5200.0, tags=OCC)
    add_vfx_to(parent, VFX_CHIMNEY_SMOKE, caul_x, caul_y, caul_z + 18.0 + caul_h * 0.82, scale=0.24, tags=OCC)
    cnd_x, cnd_y = st_pt(56.0, 14.0)
    add_flame_card_to(parent, cnd_x, cnd_y, st_top + 21.0, w=5.0, h=7.0, cull=3200.0, tags=OCC)
    add_light_to(parent, st_x, st_y, st_top + 65.0, (1.0, 0.78, 0.46), 22.0, radius=460.0, max_dist=4200.0, tags=OCC)

    # =========================================================================
    # 6F. C++ QUEST + ZERO-CLIP RESEARCHER ANCHORS
    # =========================================================================
    def add_anchor(tag_name: str, lx: float, ly: float, yaw: float, rel_z: float):
        sc = add_sub(u.SceneComponent)
        sc.set_mobility(u.ComponentMobility.STATIC)
        sc.set_relative_transform(make_tf((lx, ly, rel_z), yaw=yaw), False, True)
        sc.component_tags = [tag_name]
        return (lx, ly, rel_z, yaw)

    add_anchor("WitchHut.MageCaptive",       cage_x - 45.0, cage_y - 16.0,  22.0, cage_floor_z)
    add_anchor("WitchHut.ApprenticeCaptive", cage_x + 45.0, cage_y + 16.0, -12.0, cage_floor_z)
    add_anchor("WitchHut.BossSpawn",          68.0, 345.0,  82.0, gz_rel(68.0, 345.0))
    add_anchor("WitchHut.DogSpawn0",         215.0, 585.0,  75.0, gz_rel(215.0, 585.0))
    add_anchor("WitchHut.DogSpawn1",         -95.0, 620.0, 105.0, gz_rel(-95.0, 620.0))

    caul_ang = math.radians(186.0)
    caul_ax, caul_ay = caul_x + 136.0 * math.cos(caul_ang), caul_y + 136.0 * math.sin(caul_ang)

    rad_od = math.radians(od_yaw)
    od_nx, od_ny = math.sin(rad_od), -math.cos(rad_od)
    hs_min, hs_max = sm_bounds(HERB_STAND)
    hs_rot = u.Transform(rotation=u.Rotator(0.0, od_yaw, 0.0))
    hs_cs = [u.MathLibrary.transform_location(hs_rot, u.Vector(x, y, 0.0)) for x in (hs_min[0], hs_max[0]) for y in (hs_min[1], hs_max[1])]
    hs_half_n = 0.5 * (max(c.x * od_nx + c.y * od_ny for c in hs_cs) - min(c.x * od_nx + c.y * od_ny for c in hs_cs))
    rack_dist = hs_half_n + 46.0
    rack_ax, rack_ay = od_x + rack_dist * od_nx, od_y + rack_dist * od_ny
    rack_yaw = od_yaw + 90.0

    anchors = {
        "ResearcherCauldron":      add_anchor("WitchHut.ResearcherCauldron",      caul_ax,       caul_ay,       6.0,             gz_rel(caul_ax, caul_ay)),
        "ResearcherSpecimenTable": add_anchor("WitchHut.ResearcherSpecimenTable", spec_anchor_x, spec_anchor_y, spec_anchor_yaw, cage_floor_z),
        "ResearcherInteriorDesk":  add_anchor("WitchHut.ResearcherInteriorDesk",  desk_anchor_x, desk_anchor_y, -2.0,            floor_z),
        "ResearcherHerbRack":      add_anchor("WitchHut.ResearcherHerbRack",      rack_ax,       rack_ay,       rack_yaw,        gz_rel(rack_ax, rack_ay)),
        "ResearcherPorch":         add_anchor("WitchHut.ResearcherPorch",         80.0,          620.0,         78.0,            gz_rel(80.0, 620.0)),
        "ResearcherDaisEntryOut":  add_anchor("WitchHut.ResearcherDaisEntryOut",  dais_out_x,    dais_out_y,    cage_yaw + 180., gz_rel(dais_out_x, dais_out_y)),
        "ResearcherDaisEntryIn":   add_anchor("WitchHut.ResearcherDaisEntryIn",   dais_in_x,     dais_in_y,     cage_yaw + 180., cage_floor_z),
    }

    # =========================================================================
    # 6G. CLEAN LANTERN-ONLY FOOTPATH ACTOR (0 DECALS, 0 FLAGSTONES!)
    #     Road surface = real Landscape C_LayerInfo + R48 MF_TrailDirt;
    #     Road edges/curbs/fences/logs/pebbles/grass/ferns/shrubs = RoadLandscape PCG!
    # =========================================================================
    fp_origin_x, fp_origin_y = FOOTPATH_KNOTS[0]
    fp_origin_z = gz_cm(fp_origin_x, fp_origin_y)
    fp_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(fp_origin_x, fp_origin_y, fp_origin_z), u.Rotator(0.0, 0.0, 0.0))
    fp_actor.set_actor_label("WitchHut_OutpostFootpath")
    fp_actor.tags = ["WitchHut.OutpostFootpath", "WitchHut.R5"]
    if not fp_actor.root_component:
        fp_rp = subs.k2_gather_subobject_data_for_instance(fp_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=fp_rp, new_class=u.SceneComponent))
    fp_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    fp_actor.set_actor_transform(make_tf((fp_origin_x, fp_origin_y, fp_origin_z)), False, True)
    fp_parent = subs.k2_gather_subobject_data_for_instance(fp_actor)[0]

    fp_groups = defaultdict(list)
    lantern_count = 0
    for site in t_rec["lantern_sites"]:
        wx, wy = float(site["x_cm"]), float(site["y_cm"])
        wz = gz_cm(wx, wy)
        lx, ly, lz = wx - fp_origin_x, wy - fp_origin_y, wz - fp_origin_z
        yaw = float(site["yaw_deg"])
        p_bmin, _ = sm_bounds(YARD_LAMP_POST)
        tf_post = make_tf((lx, ly, lz - p_bmin[2] - 8.0), yaw=yaw, scale=1.0)
        fp_groups[(YARD_LAMP_POST, True, True, 18000, OCC, False, "")].append((tf_post, None))
        rad = math.radians(yaw)
        hx, hy = lx + 36.0 * math.cos(rad), ly + 36.0 * math.sin(rad)
        hz = lz - 8.0 + 232.0 - 32.0
        tf_lamp = make_tf((hx, hy, hz - nl_bmin[2] * nl_sc), yaw=yaw, scale=nl_sc)
        fp_groups[(NORM_LANTERN, False, False, 12000, OCC, False, "")].append((tf_lamp, None))
        add_flame_card_to(fp_parent, hx, hy, hz + 15.0, w=11.0, h=13.0, cull=6000.0, tags=OCC)
        add_light_to(fp_parent, hx, hy, hz + 8.0, (1.0, 0.76, 0.42), 26.0, radius=560.0, max_dist=5800.0, tags=OCC)
        lantern_count += 1

    fp_h, fp_s, fp_i = commit_groups(fp_parent, fp_groups)
    u.log(f"[WH-R5-FOOTPATH] Clean lantern-only footpath installed: lanterns={lantern_count}, decals=0, flagstones=0, comps={fp_h + fp_s}")

    # =========================================================================
    # 7. FOUR STRICT AUTOMATED QA AUDITS (FAIL LOUDLY ON ANY DEFECT!)
    # =========================================================================
    audit_failures = []

    # AUDIT 1: ZERO FLOATING ON ALL OUTDOOR PROPS, FENCES, GATEPOSTS, CAULDRON, DAIS
    max_air_cm = 0.0
    worst_air_role = None
    for item in outdoor_ground_checks:
        tf = item["tf"]
        bmin, bmax = item["bmin"], item["bmax"]
        # Sample all 4 bottom corners of the prop's bounding box against live Landscape Z!
        for cx in (bmin[0], bmax[0]):
            for cy in (bmin[1], bmax[1]):
                p_loc = u.MathLibrary.transform_location(tf, u.Vector(cx, cy, bmin[2]))
                ground_loc_z = gz_rel(float(p_loc.x), float(p_loc.y))
                air = float(p_loc.z) - ground_loc_z
                if air > max_air_cm:
                    max_air_cm = air
                    worst_air_role = item["role"]
    u.log(f"[WH-R5-GROUND-AUDIT] checked={len(outdoor_ground_checks)} outdoor meshes | max_air_gap={max_air_cm:.2f} cm ({worst_air_role})")
    if max_air_cm > 1.5:
        audit_failures.append(f"Outdoor floating detected on {worst_air_role}: {max_air_cm:.2f} cm (> 1.5 cm)")

    # AUDIT 2: APPROVED SHOP BED WALL-CLIP & ELEVATION INTEGRITY
    bed_obb = next(b for b in solid_obbs if b["role"] == "WitchBed")
    bed_corners = [
        u.MathLibrary.transform_location(bed_obb["tf"], u.Vector(x, y, z))
        for x in (bed_obb["bmin"][0], bed_obb["bmax"][0])
        for y in (bed_obb["bmin"][1], bed_obb["bmax"][1])
        for z in (bed_obb["bmin"][2], bed_obb["bmax"][2])
    ]
    bed_x0 = min(float(c.x) for c in bed_corners) - cot_x
    bed_x1 = max(float(c.x) for c in bed_corners) - cot_x
    bed_y0 = min(float(c.y) for c in bed_corners) - cot_y
    bed_y1 = max(float(c.y) for c in bed_corners) - cot_y
    bed_z0 = min(float(c.z) for c in bed_corners)
    west_wall_clearance = bed_x0 - (-394.0)
    u.log(f"[WH-R5-BED-AUDIT] SM_VillageTimberBed cottage-local X=[{bed_x0:.1f}..{bed_x1:.1f}] Y=[{bed_y0:.1f}..{bed_y1:.1f}] Z0={bed_z0:.1f} | WestWallClearance={west_wall_clearance:.1f} cm")
    if west_wall_clearance < 4.0:
        audit_failures.append(f"WitchBed clips West wall: clearance={west_wall_clearance:.1f} cm (< 4.0 cm)")
    if bed_y0 < -116.0 or bed_y1 > 141.0:
        audit_failures.append(f"WitchBed overlaps West window bay: Y=[{bed_y0:.1f}..{bed_y1:.1f}]")

    # AUDIT 3: RESEARCHER 7-ANCHOR & 13-ROUTE-SEGMENT 3D OBB CAPSULE CLEARANCE
    shell_roles = {"HeroCottage", "CageBase", "CauldronRig", "DeadTreeA", "DeadTreeB"}

    def clearance_at(px: float, py: float, pz: float):
        min_clr, nearest = 9999.0, None
        for box in solid_obbs:
            if box["role"] in shell_roles:
                continue
            tf = box["tf"]
            bx0, by0, bz0 = box["bmin"]
            bx1, by1, bz1 = box["bmax"]
            sx = max(abs(float(tf.scale3d.x)), 1e-3)
            sy = max(abs(float(tf.scale3d.y)), 1e-3)
            best_d = 9999.0
            for hz in (pz + 20.0, pz + 88.0, pz + 158.0):
                lp = u.MathLibrary.inverse_transform_location(tf, u.Vector(px, py, hz))
                if lp.z < bz0 - 4.0 or lp.z > bz1 + 4.0:
                    continue
                d = math.hypot(max(bx0 - lp.x, 0.0, lp.x - bx1) * sx, max(by0 - lp.y, 0.0, lp.y - by1) * sy)
                if d < best_d:
                    best_d = d
            if best_d < min_clr:
                min_clr, nearest = best_d, box["role"]
        d_caul = math.hypot(px - caul_x, py - caul_y) - 98.0
        if d_caul < min_clr:
            min_clr, nearest = d_caul, "CauldronCurb"
        for k in range(6):
            oa = math.radians(cage_yaw + 30.0 + k * 60.0)
            ox, oy = cage_x + 178.0 * math.cos(oa), cage_y + 178.0 * math.sin(oa)
            d_ob = math.hypot(px - ox, py - oy) - 25.0
            if d_ob < min_clr:
                min_clr, nearest = d_ob, f"Obelisk_{k}"
        return min_clr, nearest

    anchor_audit = {}
    for aname, (ax, ay, az, ayaw) in anchors.items():
        mc, ns = clearance_at(ax, ay, az)
        anchor_audit[aname] = {"local_xyz": [round(ax, 1), round(ay, 1), round(az, 1)], "yaw": round(ayaw, 1), "min_clearance_cm": round(mc, 1), "nearest": ns}
        u.log(f"[WH-R5-ANCHOR] {aname:24s} pos=({ax:6.1f},{ay:6.1f},{az:5.1f}) min_clr={mc:5.1f} cm ({ns})")
        if mc < 28.0:
            audit_failures.append(f"Anchor {aname} too close to {ns}: {mc:.1f} cm (< 28 cm)")

    route_segments = [
        ("Hub->DaisOut",     (0.0, 305.0, gz_rel(0.0, 305.0)), (dais_out_x, dais_out_y, gz_rel(dais_out_x, dais_out_y))),
        ("DaisOut->DaisIn",  (dais_out_x, dais_out_y, gz_rel(dais_out_x, dais_out_y)), (dais_in_x, dais_in_y, cage_floor_z)),
        ("DaisIn->Spec",     (dais_in_x, dais_in_y, cage_floor_z), (spec_anchor_x, spec_anchor_y, cage_floor_z)),
        ("Hub->Cauldron",    (0.0, 305.0, gz_rel(0.0, 305.0)), (caul_ax, caul_ay, gz_rel(caul_ax, caul_ay))),
        ("Hub->RackMid",     (0.0, 305.0, gz_rel(0.0, 305.0)), (-15.0, 465.0, gz_rel(-15.0, 465.0))),
        ("RackMid->Rack",    (-15.0, 465.0, gz_rel(-15.0, 465.0)), (rack_ax, rack_ay, gz_rel(rack_ax, rack_ay))),
        ("Hub->Porch",       (0.0, 305.0, gz_rel(0.0, 305.0)), (80.0, 620.0, gz_rel(80.0, 620.0))),
        ("Hub->StepFoot",    (0.0, 305.0, gz_rel(0.0, 305.0)), (0.0, 218.0, gz_rel(0.0, 218.0))),
        ("StepFoot->StepTop",(0.0, 218.0, gz_rel(0.0, 218.0)), (0.0, 50.0, porch_z)),
        ("StepTop->DoorOut", (0.0, 50.0, porch_z), (0.0, -15.0, porch_z)),
        ("DoorOut->DoorIn",  (0.0, -15.0, porch_z), (0.0, -165.0, floor_z)),
        ("DoorIn->CabinCtr", (0.0, -165.0, floor_z), (0.0, -285.0, floor_z)),
        ("CabinCtr->Desk",   (0.0, -285.0, floor_z), (desk_anchor_x, desk_anchor_y, floor_z)),
    ]
    route_audit = {}
    for seg_name, p0, p1 in route_segments:
        steps = max(2, int(math.ceil(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 25.0)))
        wd, ws = 9999.0, None
        for si in range(steps + 1):
            t = si / float(steps)
            d_s, n_s = clearance_at(p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, p0[2] + (p1[2] - p0[2]) * t)
            if d_s < wd:
                wd, ws = d_s, n_s
        route_audit[seg_name] = {"min_clearance_cm": round(wd, 1), "nearest": ws}
        u.log(f"[WH-R5-ROUTE]  {seg_name:24s} min_clr={wd:5.1f} cm ({ws})")
        if wd < 24.0:
            audit_failures.append(f"Route {seg_name} too close to {ws}: {wd:.1f} cm (< 24 cm)")

    # AUDIT 4: ROADLANDSCAPE PCG & PLAINS / EASTBRIDGE ZERO REGRESSION
    region = next(a for a in actors_sub.get_all_level_actors() if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
    wh_road_pcg, pl_road_pcg = 0, 0
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        if "RoadLandscape" not in ic.get_name() and "Road" not in (ic.static_mesh.get_path_name() if ic.static_mesh else ""):
            continue
        for idx in range(ic.get_instance_count()):
            loc = ic.get_instance_transform(idx, True).translation
            if float(loc.x) > 14200.0 and -4200.0 <= float(loc.y) <= 8400.0:
                wh_road_pcg += 1
            if float(loc.y) > 70400.0:
                pl_road_pcg += 1
    u.log(f"[WH-R5-PCG-AUDIT] WitchHut RoadLandscape PCG={wh_road_pcg} | Plains RoadLandscape PCG={pl_road_pcg}")
    if wh_road_pcg < 350:
        audit_failures.append(f"Too few WitchHut RoadLandscape PCG instances: {wh_road_pcg}")
    if pl_road_pcg < 60:
        audit_failures.append(f"Plains RoadLandscape PCG regression: {pl_road_pcg}")

    if audit_failures:
        raise RuntimeError(f"WitchHut R5 audits FAILED: {audit_failures}")

    if not u.HillsNavigationSystem.install_on_map(world):
        raise RuntimeError("HillsNavigationSystem.install_on_map failed after R5 compound install")
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after WitchHut R5 install")

    return {
        "base_z_cm": round(base_z, 2),
        "cottage_floor_z_rel": floor_z,
        "compound_hisms": hism_count,
        "compound_smcs": smc_count,
        "compound_instances": total_instances,
        "footpath_lanterns": lantern_count,
        "trail_decals": 0,
        "trail_flagstones": 0,
        "ground_audit": {"checked": len(outdoor_ground_checks), "max_air_gap_cm": round(max_air_cm, 2), "worst_role": worst_air_role},
        "bed_audit": {"cottage_x": [round(bed_x0, 1), round(bed_x1, 1)], "cottage_y": [round(bed_y0, 1), round(bed_y1, 1)], "west_wall_clearance_cm": round(west_wall_clearance, 1)},
        "anchors": anchor_audit,
        "routes": route_audit,
        "road_pcg_audit": {"witchhut_road": wh_road_pcg, "plains_road": pl_road_pcg},
    }


def main():
    OUT_R5.mkdir(parents=True, exist_ok=True)
    ter_dir = WH_TER_SRC / "Terrain"
    rm_dir = WH_TER_SRC / "RoadMix"
    road_dir = WH_TER_SRC / "Themes/RoadLandscape"

    # 0) Re-import finalized back-collar-fixed SK_FemaleResearcher.fbx (preserving skeleton & 6 AnimSequences!)
    if os.environ.get("WH_SKIP_RESEARCHER") != "1":
        os.environ["FR_MESH_ONLY"] = "1"
        fr_import.main()
        u.log("[WH-R5-STEP0] Re-imported SK_FemaleResearcher (back-collar R2 fix)")

    # 1) SHA-256 backups
    backups = backup_critical_files()

    hills_dir = WH_TER_SRC / "Themes/HillsLandscape"
    if os.environ.get("WH_FIX_PASS") == "1":
        # Surgical R5 polish pass:
        #   A) ForceRebuild L_ForestPathForest LandscapeNaniteComponent so Nanite visual ground matches 1765cm collision 1:1!
        #   B) Rebake pruned HillsLandscape PCG (0 floor grass, 0 courtyard grass, 0 road trees!) + HISM perf pass!
        copy_map = level.copy
        w_ls = save_utils.load_map(copy_map)
        if not w_ls:
            raise RuntimeError(f"Could not load {copy_map}")
        ls_act = next(a for a in level.actor_list() if isinstance(a, u.Landscape) and a.get_path_name().startswith(copy_map + "."))
        if not u.ForestVillageRegion.build_reference_landscape_nanite(ls_act):
            raise RuntimeError("ForceRebuild BuildReferenceLandscapeNanite failed")
        if not save_utils.save_map(w_ls, copy_map):
            raise RuntimeError("Failed saving L_ForestPathForest after ForceRebuild Nanite")
        u.log("[WH-R5-FIX] ForceRebuilt & saved L_ForestPathForest LandscapeNaniteComponent!")

        w_vil = save_utils.load_map(VILLAGE_MAP)
        if not w_vil or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError("Could not load L_ForestPathVillage")
        all_a = level.actor_list()
        region = next(a for a in all_a if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        templates = [
            c for a in all_a
            if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
        ]
        if not region.bake_vegetation(str(hills_dir / "planting.bin"), templates, "HillsLandscape"):
            raise RuntimeError("Failed rebaking pruned HillsLandscape")
        if not save_utils.save_map(w_vil, VILLAGE_MAP):
            raise RuntimeError("Failed saving L_ForestPathVillage after HillsLandscape rebake")
        perf_r48b.optimize_hills_and_road_hisms()
        w_vil = save_utils.load_map(VILLAGE_MAP)
        level_sub.set_current_level_by_name("L_ForestPathVillage")
        region = next(a for a in level.actor_list() if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        perf_rep = pl_author.tune_plains_hism_perf(region)
        save_utils.save_map(w_vil, VILLAGE_MAP)
        u.log(f"[WH-R5-FIX] Rebaked pruned HillsLandscape & tuned HISMs: {json.dumps(perf_rep)}")
        ls_rep = {"nanite_force_rebuilt": True}
        shader_rep = {"road_mix_size": [2048, 2048]}
        world_rep = {"hills_landscape_pruned_rebaked": True, "perf": perf_rep}
    elif os.environ.get("WH_SKIP_WORLD") == "1":
        ls_rep = {"skipped": "already_applied_in_d3d12_pass"}
        shader_rep = {"road_mix_size": [2048, 2048], "skipped": "already_applied_in_d3d12_pass"}
        world_rep = {"skipped": "already_applied_in_d3d12_pass"}
    else:
        # 2) Real Landscape Edit Layer + C_LayerInfo dirt paint + Study PCG prune/re-seat on L_ForestPathForest
        ls_rep = update_landscape_and_study_pcg(ter_dir)

        # 3) Expanded (768x1032) R48 road fields & ALL 4 terrain masters (Forest + River + Plains!)
        shader_rep = update_road_fields_and_terrain_shaders(ter_dir, rm_dir)

        # 4) World surface, map roads, cleared near_grass/meadow-fine & 5-zone RoadLandscape PCG on L_ForestPathVillage
        world_rep = rebuild_world_surface_grass_and_road_pcg(ter_dir, road_dir, shader_rep["mi_river"])

    # 5) Upgraded 3-channel VCol Normandy material palette & import all 11 R5 Blender 3-LOD meshes
    palette = build_normandy_r5_palette()
    arch_paths = import_r5_arch_meshes(palette)

    # 6) Install expanded WitchHut_Compound + clean lantern-only WitchHut_OutpostFootpath + 4 strict audits!
    inst_rep = install_compound_and_footpath_r5(palette, arch_paths, ter_dir)

    receipt = {
        "version": "WitchHut-R5",
        "backups_sha256": backups,
        "landscape_and_study_pcg": ls_rep,
        "road_mix_size": shader_rep["road_mix_size"],
        "world_surface_and_road_pcg": world_rep,
        "arch_meshes": arch_paths,
        "install_and_audits": inst_rep,
    }
    rec_path = OUT_R5 / "upgrade_r5_receipt.json"
    rec_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"WITCH_HUT_R5_UPGRADE_COMPLETE -> {rec_path}")


if __name__ == "__main__":
    main()
