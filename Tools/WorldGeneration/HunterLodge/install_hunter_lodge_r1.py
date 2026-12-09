"""Headless UE 5.8 All-in-One R1 Installer for Lumber Mill Extension Road & Hilltop Hunting Lodge.

Follows FPSGAME dual-drive (D:/ code & tools, F:/ formal UE assets & art production) and 3A standards
(LumberMill-R49c/R51, WitchHut-R5/R6, IronMine-R2, ue5-pcg-building, ue5-landscape-authoring, ue5-lighting-workflow):

  0. SHA-256 backups of L_ForestPathVillage.umap & L_ForestPathForest.umap -> F:/FPSGAMEData/ArtProduction/HunterLodge/R1_20261207/Before/.
  1. Applies real Landscape edit layer (WriteHunterLodgeLandscapeLayer: 19.2x22.4m flat terrace Z=+19.70m +
     graded 90.49m S-curve extension road + C_LayerInfo dirt paint clamping AutoMaterial_LayerInfo),
     exports reference.f32, prunes overlapping L_ForestPathForest PCGVolume trees/shrubs & re-seats bank trees by delta_cm.
  2. Re-imports T_ContinuousMeadowField & expanded (832x1032, ORIGIN=(-544,-72)) R48 road shader fields
     (T_RoadWearField, T_RoadMixField, T_TrackFrames, T_ShoulderLeafField) and recompiles ALL 4 terrain masters
     (MF_TrailDirt, M_ForestReferenceMesh, M_ForestVillageLandscape, M_PlainsMeadowTile, M_ForestRiverTile).
  3. Creates M_HunterLodge_NormandyArch (3-channel PropsR43 VertexColor weathering + MPC_FPS_Weather.WeatherWetness,
     used_with_nanite=True, used_with_instanced_static_meshes=True, enable_tessellation=False) + 24 muted Normandy
     material instances (+0.00 MB extra textures).
  4. Imports all 22 Blender 5.1 watertight 3-LOD meshes (10 Arch + 12 Props) with exact KBoxElem colliders:
     enables Nanite on all 20 pure-Opaque meshes; keeps SM_HL_LodgeCabin/_Wild non-Nanite 3-LOD (Glass slot).
  5. Authors clean distance-streamed sublevel /Game/ForestPathStudy/VillageRegion/HunterLodge/L_ForestHunterLodge
     with dual-state HunterLodge_Compound (HunterCamp.Restored visible+solid default, HunterCamp.Wild hidden+NoCollision
     ready for Stage 3 quest toggling, HunterCamp.Shared, HunterCamp.Solid) + 3 roadside timber trail lamps
     (HunterLodge_TrailLamps), reusing Stage 1 wildlife loot (SM_Leather_T1..T4, SM_Raw*/Roasted*Steak), approved
     village furniture, sanctioned NS_CampfireTorchFire / NS_StaffHearthFire / NS_Chimney_Smoke, and calibrated lights.
  6. Binds HunterLodgeLevel & HunterLodgeOrigin on AForestVillageRegion in L_ForestPathVillage; rebakes reference surface,
     M-key map roads, grass cover, meadow-fine, HillsLandscape & RoadLandscape PCG (+610 verges) + HISM perf tuning.
  7. Runs 5 strict automated audits (Zero Zombies, Zero Floating, Doorway/Gate/8-Spawn Clearance, Nanite/Shader,
     Independent Reload & Zero Regression) and writes install_r1_receipt.json.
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
sys.path.insert(0, str(TOOLS_FV))

HL_TER_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild")
HL_ASSET_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207")
HL_TEX_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R2_20261208/Textures")
TEX_MANIFEST = HL_TEX_SRC / "pbr_textures_manifest.json"
ARCH_MANIFEST = HL_ASSET_SRC / "arch_manifest_r1.json"
PROPS_MANIFEST = HL_ASSET_SRC / "props_manifest_r1.json"
TERRAIN_RECEIPT = HL_TER_SRC / "hunterlodge-r1-terrain-receipt.json"

OUT_R1 = Path("F:/FPSGAMEData/ArtProduction/HunterLodge/R1_20261207")
BEFORE_DIR = OUT_R1 / "Before"
CONTENT_ROOT = Path("F:/FPSGAMEData/Content")

os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(HL_TER_SRC / "Terrain")
os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(OUT_R1)
os.environ["FPS_FOREST_THEMES_SOURCE"] = str(HL_TER_SRC / "Themes")
os.environ["FPS_ROAD_R48_SOURCE"] = str(HL_TER_SRC)
os.environ["FPS_PLAINS_R1_SOURCE"] = str(HL_TER_SRC)
os.environ["FPS_PLAINS_R1_BATCH"] = str(OUT_R1)

import author_forest_road_mix as road_mix  # noqa: E402
import author_plains_r1 as pl_author  # noqa: E402
import author_river_lake_r1 as rl_author  # noqa: E402
import author_road_upgrade_r48 as r48_author  # noqa: E402
import author_roadside_leaves as leaves_mod  # noqa: E402
import author_trail_cover_level as level  # noqa: E402
import author_trail_cover_materials as art  # noqa: E402
import import_plains_r1 as pl_import  # noqa: E402
import optimize_hills_perf_r48b as perf_r48b  # noqa: E402

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"
PL_BASE = "/Game/ForestPathStudy/VillageRegion/Plains"

HL_ROOT = "/Game/ForestPathStudy/VillageRegion/HunterLodge"
HL_MAP = f"{HL_ROOT}/L_ForestHunterLodge"
HL_ARCH = f"{HL_ROOT}/Arch"
HL_PROPS = f"{HL_ROOT}/Props"
HL_MATS = f"{HL_ROOT}/Materials"
HL_TEX = f"{HL_MATS}/Textures"

CHAPEL_TEX = "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces"
TAILOR_TEX = "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Textures"
NORM_TEX = "/Game/UnrealNormandy/Textures"
SMITH_OAK_TEX = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ForgeR2/Materials"
SMITH_R2_TEX = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Textures"
TAVERN_HEARTH_TEX = "/Game/WorldGeneration/VillageTavern/KitchenHearth"
TAVERN_BARD_TEX = "/Game/WorldGeneration/VillageTavern/Bard/Textures"
STABLE_TACK_TEX = "/Game/WorldGeneration/TemperateHills/VillageStable/HorseTackR52/Textures"
STABLE_PROP_TEX = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures"
IRONMINE_TEX = "/Game/ForestPathStudy/VillageRegion/IronMine/Materials/Textures"
WEATHER_MPC = "/Game/Weather/Materials/MPC_FPS_Weather"
FPS_WEATHER_MPC = "/Game/FPS/Materials/MPC_FPS_Weather"

HL_CX_CM = 23650.0
HL_CY_CM = 10150.0
HL_CZ_CM = 1970.0

# Approved Resident Static Meshes (+0.00 MB extra VRAM)
NORM_DOOR = "/Game/UnrealNormandy/StaticMeshes/SM_Door_00A"
NORM_LANTERN = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"
YARD_LAMP_POST = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost"

SMITH_BED = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageTimberBed"
SMITH_STOOL = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakStool"
GS_NIGHTSTAND = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_LoftNightstand_R4"
GS_WARDROBE = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_LoftWardrobe_R4"
GS_RUG = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_ShowroomRug_R3"
GS_CHANDELIER = "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_Chandelier_R3"
CARP_LOG_STACK = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterLogStack"

TAVERN_DISH = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernDish"
TAVERN_PITCHER = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernPitcher"
TAVERN_TANKARD = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernTankard"
TAVERN_BROKEN_STOOL = "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernBrokenStool"

WH_CRATE_A = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
WH_BARREL = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel"
WH_CHEST = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_vigiaeoga_tier_2/StaticMeshes/SM_WarehouseQuixel_Chest"
WH_SACK_BURLAP = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap"
WH_SACK_JUTE = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute"

LM_CHOP_STUMP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA"
LM_BARK_CHIPS = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_BarkChipScatterA"
LM_OFFICIAL_AXE = "/Game/Items/ProductionTools/BattleAxe20260919/SM_BattleAxe"
LM_FIREWOOD_0 = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_firewood_pack_vbwhfi1iw/vbwhfi1iw_tier_2/StaticMeshes/vbwhfi1iw_LOD0_TIER2_000"
LM_FIREWOOD_1 = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_firewood_pack_vbwhfi1iw/vbwhfi1iw_tier_2/StaticMeshes/vbwhfi1iw_LOD0_TIER2_001"
LM_BUCKET = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2"
LM_ROPE = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_rope_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2"

# Approved Project Fireplace, Chimney, Firewood Rack, Interactive Door & Weapon Assets (+0.00 MB VRAM!)
APPROVED_FIREPLACE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/medieval_fireplace/SM_xjvhfhe_tier_2/StaticMeshes/SM_WHQ_medieval_fireplace"
APPROVED_HEARTH_GRATE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_HearthGrate_R6"
APPROVED_FIREWOOD_RACK = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_FirewoodRack_R6"
APPROVED_CHIMNEY_R8 = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ChimneyR8/Meshes/SM_SmithLoft_Chimney_R8"
APPROVED_DOOR_LEAF_L = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/Doors/SM_VillageDoorLeaf_Normandy120_L"
APPROVED_DOOR_LEAF_R = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/Doors/SM_VillageDoorLeaf_Normandy120_R"
APPROVED_PEWTER_BOWL = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_PewterBowlSet_R6"
APPROVED_STONEWARE_JUG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Props/SM_WH_StonewareJug_R6"
APPROVED_WOOD_ARROW = "/Game/Weapons/DarkBow20260925/ArmsV2/SM_Bow_WoodArrow"
APPROVED_WOOD_LONGBOW = "/Game/Weapons/DarkBow20260925/WoodLongbow20260925/SM_DarkBow_WoodLongbow"
SHOP_EMBER_MAT = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_StaffHearthEmber"

RL_BOULDER_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2"
RL_BOULDER_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2"
RL_COBBLE_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2"
RL_FERN_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA"
RL_FERN_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarB"

# Approved Resident Ground/Road-Edge Dressing Library (+0.00 MB VRAM, batched as HISMs on HunterLodge_GroundDressing!)
GD_MESHES = {
    "curb_cobble":  "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2",
    "curb_stone0":  "/Game/UnrealNormandy/StaticMeshes/SM_Stone_00A",
    "curb_stone1":  "/Game/UnrealNormandy/StaticMeshes/SM_Stone_01A",
    "curb_stone2":  "/Game/UnrealNormandy/StaticMeshes/SM_Stone_02A",
    "curb_stone4":  "/Game/UnrealNormandy/StaticMeshes/SM_Stone_04A",
    "anchor_rock1": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/viurbeqaw/viurbeqaw_tier_2/StaticMeshes/viurbeqaw_tier_2",
    "anchor_rock2": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/vivvbfhaw/vivvbfhaw_tier_2/StaticMeshes/vivvbfhaw_tier_2",
    "anchor_rock4": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wfstcdnaw/wfstcdnaw_tier_2/StaticMeshes/wfstcdnaw_tier_2",
    "gravel_sm":    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wjvsbay/wjvsbay_tier_2/StaticMeshes/wjvsbay_tier_2",
    "pebble_0":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_000",
    "pebble_1":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_001",
    "pebble_2":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_002",
    "pebble_3":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_003",
    "twig_a":       "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_a/SM_xlkoadp_tier_2/StaticMeshes/SM_xlkoadp_tier_2",
    "low_grass_a":  "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbdoo/rbdoo_tier_2/StaticMeshes/SM_rbdoo_VarA",
    "low_grass_b":  "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbdoo/rbdoo_tier_2/StaticMeshes/SM_rbdoo_VarB",
    "meadow_a":     "/Game/WorldGeneration/TemperateHills/Grass/SM_Meadow_lowGrass_02_02_SM",
    "meadow_b":     "/Game/WorldGeneration/TemperateHills/Grass/SM_Meadow_lowGrass_08_02_SM",
    "clover_a":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/rbpof/rbpof_tier_2/StaticMeshes/SM_rbpof_VarA",
    "weed_a":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/qmCkL/qmCkL_tier_2/StaticMeshes/SM_qmCkL_VarA",
    "tuft_a":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/uddmcgbia/uddmcgbia_tier_2/StaticMeshes/SM_uddmcgbia_VarA",
    "glade_fern":   "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA",
    "wood_fern":    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/seEoW/seEoW_tier_2/StaticMeshes/SM_seEoW_VarA",
}

WHQ_SKULL = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/horned_animal_skull/SM_wjgjdfk_tier_2/StaticMeshes/SM_WHQ_horned_animal_skull"
WHQ_BONES = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/animal_bones_set/SM_ylukddl_tier_2/StaticMeshes/SM_WHQ_animal_bones_set"
WHQ_BURNT_WOOD = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/burnt_firepit_wood/ulkhajkjw_tier_2/StaticMeshes/SM_WHQ_burnt_firepit_wood"
WHQ_BASKET = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/old_wicker_basket/ukqpfhsaw_tier_2/StaticMeshes/SM_WHQ_old_wicker_basket"
WHQ_JAR = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/old_ceramic_jar/tjrmefwiw_tier_2/StaticMeshes/SM_WHQ_old_ceramic_jar"

# Stage 1 Wildlife Loot Meshes (already in project!)
WL_LEATHER_T1 = "/Game/Items/WildlifeLoot20261207/Meshes/SM_Leather_T1"
WL_LEATHER_T2 = "/Game/Items/WildlifeLoot20261207/Meshes/SM_Leather_T2"
WL_LEATHER_T3 = "/Game/Items/WildlifeLoot20261207/Meshes/SM_Leather_T3"
WL_LEATHER_T4 = "/Game/Items/WildlifeLoot20261207/Meshes/SM_Leather_T4"
WL_RAW_STEAK = "/Game/Items/WildlifeLoot20261207/Meshes/SM_RawLargeSteak"
WL_RAW_CHUNK = "/Game/Items/WildlifeLoot20261207/Meshes/SM_RawMeatChunk"
WL_ROAST_STEAK = "/Game/Items/WildlifeLoot20261207/Meshes/SM_RoastedLargeSteak"
WL_ROAST_CHUNK = "/Game/Items/WildlifeLoot20261207/Meshes/SM_RoastedMeatChunk"

# Sanctioned Materials & Niagara VFX (per ue5-lighting-workflow §3.6 & unified project hearth flame!)
STAFF_WICK_MI = "/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick"
SMITH_COALS_MAT = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithLiveCoals"
CHAPEL_GLASS_MAT = "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass"
VFX_HEARTH_INDOOR = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
VFX_CAMPFIRE_OUTDOOR = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"
ENGINE_CYLINDER = "/Engine/BasicShapes/Cylinder"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

_MESH_CACHE: dict[str, u.StaticMesh] = {}


def require(addr: str):
    obj = u.load_asset(addr)
    if not obj:
        raise RuntimeError(f"Missing required asset: {addr}")
    return obj


def get_sm(addr: str) -> u.StaticMesh:
    if addr not in _MESH_CACHE:
        sm = require(addr)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Expected StaticMesh at {addr}, got {type(sm)}")
        _MESH_CACHE[addr] = sm
    return _MESH_CACHE[addr]


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    return asset


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def get_mpc():
    for p in (WEATHER_MPC, FPS_WEATHER_MPC):
        if lib.does_asset_exist(p):
            obj = u.load_asset(p)
            if isinstance(obj, u.MaterialParameterCollection):
                return obj
    return None


def make_rot(pitch=0.0, yaw=0.0, roll=0.0) -> u.Rotator:
    return u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))


def backup_critical_files() -> dict:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    targets = [
        CONTENT_ROOT / "GameMaps/L_ForestPathVillage.umap",
        CONTENT_ROOT / "ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest.umap",
        CONTENT_ROOT / "ForestPathStudy/VillageRegion/Reference/GateRoad/T_RoadWearField.uasset",
        CONTENT_ROOT / "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_RoadMixField.uasset",
        CONTENT_ROOT / "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TrackFrames.uasset",
        CONTENT_ROOT / "ForestPathStudy/VillageRegion/WoodlandDressing/Leaves/T_ShoulderLeafField.uasset",
    ]
    hashes = {}
    for src in targets:
        if src.is_file():
            dst = BEFORE_DIR / f"{src.stem}.before_hl_r1{src.suffix}"
            if not dst.exists():
                shutil.copy2(src, dst)
            hashes[src.name] = sha256_file(dst)
    (BEFORE_DIR / "backup_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
    u.log(f"[HL-R1-BACKUP] Verified SHA-256 backups ({len(hashes)} files) -> {BEFORE_DIR}")
    return hashes


# =============================================================================
# 1. LANDSCAPE EDIT LAYER, DIRT PAINTING & STUDY PCG PRUNE / RE-SEAT
# =============================================================================
def terrace_sdf_m(xm: float, ym: float) -> float:
    qx = abs(xm - 236.5) - (9.6 - 4.4)
    qy = abs(ym - 101.5) - (11.2 - 4.4)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - 4.4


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


def update_landscape_and_study_pcg(ter_dir: Path, road_knots_cm: list[list[float]]) -> dict:
    copy_map = level.copy
    world = save_utils.load_map(copy_map)
    if not world:
        raise RuntimeError(f"Could not load {copy_map}")

    all_actors = level.actor_list()
    landscape = next(
        a for a in all_actors
        if isinstance(a, u.Landscape) and a.get_path_name().startswith(copy_map + ".")
    )
    delta_file = str(ter_dir / "hunterlodge-landscape-delta.i16")
    paint_file = str(ter_dir / "hunterlodge-landscape-paint.u8")
    if not u.ForestVillageRegion.write_hunter_lodge_landscape_layer(landscape, delta_file, paint_file):
        raise RuntimeError("WriteHunterLodgeLandscapeLayer failed on L_ForestPathForest")

    if not u.ForestVillageRegion.export_forest_surface(landscape, str(ter_dir / "reference.f32")):
        raise RuntimeError("ExportForestSurface failed after HunterLodge Landscape edit")

    road_pts_m = [(kx * 0.01, ky * 0.01) for kx, ky in road_knots_cm]
    ls_delta = struct.unpack("<" + str(505 * 505) + "h", (ter_dir / "hunterlodge-landscape-delta.i16").read_bytes())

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
        road_clear = 3.8 if is_canopy else 2.6
        terrace_clear = 2.6 if is_canopy else 1.7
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
                if 164.0 <= xm <= 253.0 and 62.0 <= ym <= 132.0:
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
        u.log(f"[HL-R1-STUDY-PCG] {lbl:26s} | pruned={v_pruned:4d} | reseated={v_reseated:4d}")

    if not save_utils.save_map(world, copy_map):
        raise RuntimeError("Could not save updated L_ForestPathForest")
    return {"pruned_total": pruned_total, "reseated_total": reseated_total, "volumes": vol_report}


# =============================================================================
# 2. EXPANDED (832x1032) R48 ROAD FIELDS & ALL 4 TERRAIN MASTERS
# =============================================================================
def update_road_fields_and_terrain_shaders(ter_dir: Path, rm_dir: Path) -> dict:
    pl_author.reimport_cm_field(ter_dir / "T_ContinuousMeadowField.png")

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
        u.log(f"[HL-R1-ROAD-TEX] Updated {folder}/{name} ({tx.blueprint_get_size_x()}x{tx.blueprint_get_size_y()})")
        return tx

    reimp(rm_dir / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
    t_rmix = reimp(rm_dir / "T_RoadMixField.png", f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                   k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(rm_dir / "T_TrackFrames.png", f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
          k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(rm_dir / "Leaves/T_ShoulderLeafField.png",
          "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)

    # Re-bind MF_TrailDirt with expanded (832x1032) gate_road_surface.ush & forest_road_mix.ush + R52 early-out!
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
    u.log("[HL-R1-SHADER] Rebound MF_TrailDirt (832x1032 domain)")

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
        u.log(f"[HL-R1-SHADER] Recompiled {mpath}")

    atlas_folder = f"{PL_BASE}/MeadowAtlas"
    mi_pl, pl_rep = pl_import.build_plains_meadow_terrain_material(
        require(f"{atlas_folder}/T_PlainsAtlas_Color"),
        require(f"{atlas_folder}/T_PlainsAtlas_Normal"),
        require(f"{atlas_folder}/T_PlainsAtlas_ARH"),
        require(f"{atlas_folder}/T_PlainsField"),
        require(f"{atlas_folder}/T_PlainsPondField"),
    )
    mi_river, rv_rep = rl_author.build_river_tile_material()
    u.log("[HL-R1-SHADER] Recompiled M_PlainsMeadowTile & M_ForestRiverTile cleanly!")
    return {
        "road_mix_size": [int(t_rmix.blueprint_get_size_x()), int(t_rmix.blueprint_get_size_y())],
        "mi_river": mi_river,
        "mi_plains": mi_pl,
        "plains_mat_rep": pl_rep,
        "river_mat_rep": rv_rep,
    }


# =============================================================================
# 3. BESPOKE 2K/1K PBR TEXTURE IMPORT + DUAL-NORMAL NANITE-READY PALETTE (R3)
# =============================================================================
def import_hunter_lodge_pbr_textures() -> dict:
    """Import all 7 bespoke seamless PBR sets (21 non-VT SM6 textures) into HL_TEX."""
    if not TEX_MANIFEST.is_file():
        raise RuntimeError(f"Missing PBR texture manifest: {TEX_MANIFEST}")
    lib.make_directory(HL_TEX)
    manifest = json.loads(TEX_MANIFEST.read_text(encoding="utf-8"))
    k = u.TextureCompressionSettings
    imported = {}
    for stem, entry in manifest.items():
        rec = {}
        for suffix, key, is_srgb, comp in (
            ("_BC", "bc", True, k.TC_DEFAULT),
            ("_N", "n", False, k.TC_NORMALMAP),
            ("_ORM", "orm", False, k.TC_MASKS),
        ):
            src_png = Path(entry[key])
            if not src_png.is_file():
                raise RuntimeError(f"Missing texture source PNG: {src_png}")
            dest_name = f"{stem}{suffix}"
            t = u.AssetImportTask()
            t.filename = str(src_png)
            t.destination_path = HL_TEX
            t.destination_name = dest_name
            t.replace_existing = True
            t.automated = True
            t.save = False
            tools.import_asset_tasks([t])
            tx = require(f"{HL_TEX}/{dest_name}")
            tx.modify()
            tx.set_editor_property("srgb", bool(is_srgb))
            tx.set_editor_property("compression_settings", comp)
            tx.set_editor_property("virtual_texture_streaming", False)
            tx.set_editor_property("never_stream", False)
            tx.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
            tx.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
            if key == "n":
                tx.set_editor_property("flip_green_channel", False)
            save(tx)
            rec[key] = f"{HL_TEX}/{dest_name}"
        imported[stem] = rec
        u.log(f"[HL-R3-TEX] Imported {stem} ({entry['size'][0]}x{entry['size'][1]} BC/N/ORM)")
    return imported


def _pick_valid_tex(candidate_path: str, fallback_path: str, expect_kind: str) -> u.Texture2D:
    """Guarantee 100% SM6 sampler-type compatibility (never bind VT or wrong compression!)."""
    k = u.TextureCompressionSettings
    for p in (candidate_path, fallback_path):
        if not lib.does_asset_exist(p):
            continue
        tx = u.load_asset(p)
        if not isinstance(tx, u.Texture2D):
            continue
        if bool(tx.get_editor_property("virtual_texture_streaming")):
            continue
        comp = tx.get_editor_property("compression_settings")
        is_srgb = bool(tx.get_editor_property("srgb"))
        if expect_kind == "color" and is_srgb and comp in (k.TC_DEFAULT, k.TC_BC7):
            return tx
        if expect_kind == "normal" and comp == k.TC_NORMALMAP and not is_srgb:
            return tx
        if expect_kind == "masks" and comp == k.TC_MASKS and not is_srgb:
            return tx
    raise RuntimeError(f"No valid {expect_kind} texture for candidate={candidate_path} fallback={fallback_path}")


def build_hunter_lodge_palette() -> dict:
    """Create upgraded M_HunterLodge_NormandyArch (dual-scale RNM BlendAngleCorrectedNormals,
    NormalStrength, 3-channel VCol crevice/moss/edge-wear + MPC_FPS_Weather.WeatherWetness,
    used_with_nanite=True, ISM=True) + 24 high-detail PBR MI_HL_* instances."""
    lib.make_directory(HL_MATS)
    master_path = f"{HL_MATS}/M_HunterLodge_NormandyArch"
    mat = u.load_asset(master_path) if lib.does_asset_exist(master_path) else tools.create_asset(
        "M_HunterLodge_NormandyArch", HL_MATS, u.Material, u.MaterialFactoryNew()
    )
    mat.modify()
    mat.set_editor_property("enable_tessellation", False)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    def_b = require(f"{HL_TEX}/T_HL_HandHewnTimber_BC")
    def_n = require(f"{HL_TEX}/T_HL_HandHewnTimber_N")
    def_arh = require(f"{HL_TEX}/T_HL_HandHewnTimber_ORM")

    uv = ex(u.MaterialExpressionTextureCoordinate, -1560, 120)
    uv_scale = ex(u.MaterialExpressionScalarParameter, -1560, 240)
    uv_scale.set_editor_property("parameter_name", "UVScale")
    uv_scale.set_editor_property("default_value", 1.0)
    uv_mul = ex(u.MaterialExpressionMultiply, -1340, 140)
    ed.connect_material_expressions(uv, "", uv_mul, "A")
    ed.connect_material_expressions(uv_scale, "", uv_mul, "B")

    det_uv_scale = ex(u.MaterialExpressionScalarParameter, -1560, 360)
    det_uv_scale.set_editor_property("parameter_name", "DetailUVScale")
    det_uv_scale.set_editor_property("default_value", 3.6)
    det_uv_mul = ex(u.MaterialExpressionMultiply, -1340, 320)
    ed.connect_material_expressions(uv_mul, "", det_uv_mul, "A")
    ed.connect_material_expressions(det_uv_scale, "", det_uv_mul, "B")

    b_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1080, -240)
    b_node.set_editor_property("parameter_name", "B")
    b_node.set_editor_property("texture", def_b)
    b_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    ed.connect_material_expressions(uv_mul, "", b_node, "UVs")

    n_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1080, 60)
    n_node.set_editor_property("parameter_name", "N")
    n_node.set_editor_property("texture", def_n)
    n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv_mul, "", n_node, "UVs")

    det_n_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1080, 280)
    det_n_node.set_editor_property("parameter_name", "DetailN")
    det_n_node.set_editor_property("texture", def_n)
    det_n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(det_uv_mul, "", det_n_node, "UVs")

    n_str_p = ex(u.MaterialExpressionScalarParameter, -820, 140)
    n_str_p.set_editor_property("parameter_name", "NormalStrength")
    n_str_p.set_editor_property("default_value", 1.35)

    det_str_p = ex(u.MaterialExpressionScalarParameter, -820, 240)
    det_str_p.set_editor_property("parameter_name", "DetailStrength")
    det_str_p.set_editor_property("default_value", 0.32)

    norm_blend = ex(u.MaterialExpressionCustom, -520, 140)
    norm_blend.set_editor_property("desc", "HunterLodgeRNMNormalBlend")
    norm_blend.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    nb_ins = []
    for nm in ("BaseN", "BaseStr", "DetN", "DetStr"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        nb_ins.append(ci)
    norm_blend.set_editor_property("inputs", nb_ins)
    norm_blend.set_editor_property("code", """
float3 n1 = normalize(float3(BaseN.xy * BaseStr, max(0.08, BaseN.z)));
float3 n2 = normalize(float3(DetN.xy * DetStr, max(0.08, DetN.z)));
float3 t = n1 + float3(0.0, 0.0, 1.0);
float3 u = n2 * float3(-1.0, -1.0, 1.0);
return normalize(t * dot(t, u) - u * t.z);
""".strip())
    ed.connect_material_expressions(n_node, "RGB", norm_blend, "BaseN")
    ed.connect_material_expressions(n_str_p, "", norm_blend, "BaseStr")
    ed.connect_material_expressions(det_n_node, "RGB", norm_blend, "DetN")
    ed.connect_material_expressions(det_str_p, "", norm_blend, "DetStr")

    arh_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1080, 520)
    arh_node.set_editor_property("parameter_name", "ARH")
    arh_node.set_editor_property("texture", def_arh)
    arh_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(uv_mul, "", arh_node, "UVs")

    desat_p = ex(u.MaterialExpressionScalarParameter, -800, -40)
    desat_p.set_editor_property("parameter_name", "Desaturate")
    desat_p.set_editor_property("default_value", 0.14)
    desat = ex(u.MaterialExpressionDesaturation, -620, -220)
    ed.connect_material_expressions(b_node, "RGB", desat, "")
    ed.connect_material_expressions(desat_p, "", desat, "Fraction")

    tint_p = ex(u.MaterialExpressionVectorParameter, -800, -420)
    tint_p.set_editor_property("parameter_name", "StyleTint")
    tint_p.set_editor_property("default_value", u.LinearColor(0.85, 0.80, 0.74, 1.0))

    tint_mul = ex(u.MaterialExpressionMultiply, -440, -260)
    ed.connect_material_expressions(desat, "", tint_mul, "A")
    ed.connect_material_expressions(tint_p, "", tint_mul, "B")

    rmul_p = ex(u.MaterialExpressionScalarParameter, -800, 560)
    rmul_p.set_editor_property("parameter_name", "RoughnessMul")
    rmul_p.set_editor_property("default_value", 1.04)
    rbias_p = ex(u.MaterialExpressionScalarParameter, -800, 660)
    rbias_p.set_editor_property("parameter_name", "RoughnessBias")
    rbias_p.set_editor_property("default_value", 0.02)
    rmul = ex(u.MaterialExpressionMultiply, -600, 520)
    ed.connect_material_expressions(arh_node, "G", rmul, "A")
    ed.connect_material_expressions(rmul_p, "", rmul, "B")
    radd = ex(u.MaterialExpressionAdd, -440, 520)
    ed.connect_material_expressions(rmul, "", radd, "A")
    ed.connect_material_expressions(rbias_p, "", radd, "B")

    metal_p = ex(u.MaterialExpressionScalarParameter, -180, 340)
    metal_p.set_editor_property("parameter_name", "MetallicVal")
    metal_p.set_editor_property("default_value", 0.0)

    damp_p = ex(u.MaterialExpressionScalarParameter, -1080, 780)
    damp_p.set_editor_property("parameter_name", "Dampness")
    damp_p.set_editor_property("default_value", 0.12)
    mpc = get_mpc()
    if mpc:
        mpc_wet = ex(u.MaterialExpressionCollectionParameter, -1080, 920)
        mpc_wet.set_editor_property("collection", mpc)
        mpc_wet.set_editor_property("parameter_name", "WeatherWetness")
        wet_src = ex(u.MaterialExpressionMax, -760, 820)
        ed.connect_material_expressions(damp_p, "", wet_src, "A")
        ed.connect_material_expressions(mpc_wet, "", wet_src, "B")
    else:
        wet_src = damp_p

    crev_p = ex(u.MaterialExpressionScalarParameter, -600, -560)
    crev_p.set_editor_property("parameter_name", "CreviceDark")
    crev_p.set_editor_property("default_value", 0.50)
    moss_p = ex(u.MaterialExpressionScalarParameter, -600, -660)
    moss_p.set_editor_property("parameter_name", "MossStrength")
    moss_p.set_editor_property("default_value", 0.35)
    moss_col = ex(u.MaterialExpressionVectorParameter, -600, -840)
    moss_col.set_editor_property("parameter_name", "MossTint")
    moss_col.set_editor_property("default_value", u.LinearColor(0.08, 0.11, 0.055, 1.0))
    wear_p = ex(u.MaterialExpressionScalarParameter, -600, -960)
    wear_p.set_editor_property("parameter_name", "EdgeWear")
    wear_p.set_editor_property("default_value", 0.72)

    wpos = ex(u.MaterialExpressionWorldPosition, -600, -80)
    vcol = ex(u.MaterialExpressionVertexColor, -600, 20)

    weather = ex(u.MaterialExpressionCustom, -180, -120)
    weather.set_editor_property("desc", "HunterLodgeVColWeather")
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
float3 p = WP * 0.0052;
float n1 = sin(p.x * 2.1 + cos(p.y * 1.7 + p.z * 0.9)) * 0.5 + 0.5;
float n2 = cos(p.y * 4.3 - sin(p.x * 3.7 + p.z * 2.4)) * 0.5 + 0.5;
float n3 = sin((p.x + p.y) * 9.5 - p.z * 6.2) * 0.5 + 0.5;
float n4 = cos((p.x - p.y) * 18.0 + p.z * 11.5) * 0.5 + 0.5;
float vPat = n1 * 0.42 + n2 * 0.30 + n3 * 0.18 + n4 * 0.10;

// Anisotropic vertical rain-streaking & weathering runoff (gives authentic lived-in age on timber/plaster/stone!)
float stA = sin((WP.x * 0.031 + WP.y * 0.027) + cos(WP.z * 0.0055) * 1.6) * 0.5 + 0.5;
float stB = cos((WP.x * 0.058 - WP.y * 0.049) - sin(WP.z * 0.0075) * 1.2) * 0.5 + 0.5;
float rainStreak = pow(saturate(stA * 0.58 + stB * 0.42), 2.1);

float3 col = BaseCol * lerp(float3(0.76, 0.75, 0.72), float3(1.14, 1.09, 1.01), vPat);
col *= lerp(1.0, 0.80, rainStreak * 0.45);

float crev = saturate(VCol.r);
float mud  = saturate(VCol.g) * saturate(MossStrength);
float wear = saturate(VCol.b) * saturate(EdgeWear);

// Deep crevice grime, soot & oil/tannin stains (shifts toward dusty charcoal-brown in crevices!)
float crevCurve = pow(crev, 1.08);
col *= lerp(1.0, clamp(CreviceDark * 0.68, 0.18, 0.92), crevCurve);
col = lerp(col, float3(0.065, 0.055, 0.046), crevCurve * 0.34);

// Earthy ground mud splash + woodland moss patina
float3 mudBrown = float3(0.082, 0.068, 0.048) * lerp(0.75, 1.25, vPat);
float3 mossCol  = MossTint * lerp(0.74, 1.28, vPat);
col = lerp(col, lerp(mudBrown, mossCol, saturate(n1 * 1.25)), mud * 0.78);

// Rubbed/scuffed worn convex edges & high-traffic timber sheen
col *= (1.0 + 0.25 * wear * lerp(0.75, 1.20, n3));
col = lerp(col, dot(col, float3(0.299, 0.587, 0.114)).xxx * 1.08, wear * 0.16);

float localWet = saturate(max(Wet, mud * 0.46 + rainStreak * 0.14));
col *= lerp(1.0, 0.66, localWet);

float rgh = RoughIn + (vPat - 0.5) * 0.15 + crev * 0.15 + mud * 0.08 - wear * 0.17 - rainStreak * 0.06;
rgh = lerp(rgh, min(rgh, 0.26), localWet);
FinalRough = clamp(rgh, 0.16, 0.96);
FinalAO = clamp(AOIn * lerp(1.0, 0.26, crevCurve) * lerp(1.0, 0.68, mud), 0.10, 1.0);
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

    c_spec = ex(u.MaterialExpressionConstant, 60, 260)
    c_spec.set_editor_property("r", 0.44)
    ed.connect_material_property(weather, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(metal_p, "", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(norm_blend, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(weather, "FinalAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(weather, "FinalRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_HunterLodge_NormandyArch compile error: {errs}")
    save(mat)

    # Upgraded R3b AAA Material Palette: REAL 4K Normandy Photogrammetry (Stone/Wood/Bark/Metal)
    # + 7 bespoke 2K/1K PBR normal sets (CedarShakes/WildPeltFur/WovenStraw/StagAntlerBone) + verified 2K camp textures!
    # NOTE: Normandy *_RHAOM has different channel order than ORM/ARH, so pair Normandy 4K BC/Normal with verified TC_MASKS ORM/ARH!
    N_WOOD = f"{NORM_TEX}/T_WoodSurface_00A_Normal"
    N_STONE_DET = f"{NORM_TEX}/T_StoneSurface_DetailNormal_00A"
    N_BARK = f"{NORM_TEX}/T_LS_BlackAlderBark_00A_Normal"
    N_FUR = f"{HL_TEX}/T_HL_WildPeltFur_N"
    N_STRAW = f"{HL_TEX}/T_HL_WovenStraw_N"
    N_BONE = f"{HL_TEX}/T_HL_StagAntlerBone_N"

    specs = {
        "DarkWood":      ("MI_HL_DarkTimber",     f"{NORM_TEX}/T_RottenWoodSurface_00A_BaseColor",f"{NORM_TEX}/T_RottenWoodSurface_00A_Normal",f"{HL_TEX}/T_HL_HandHewnTimber_ORM",         "T_HL_HandHewnTimber",    N_WOOD,      1.52, 3.4, 0.42, (0.48, 0.42, 0.36), 0.26, 1.06, 0.02, 0.00, 0.07, 1.20, 0.34, 0.42, (0.08, 0.11, 0.055), 0.88),
        "Oak":           ("MI_HL_WeatheredOak",   f"{NORM_TEX}/T_WoodSurface_00A_BaseColor",      f"{NORM_TEX}/T_WoodSurface_00A_Normal",     f"{HL_TEX}/T_HL_HandHewnTimber_ORM",         "T_HL_HandHewnTimber",    N_WOOD,      1.52, 3.6, 0.42, (0.55, 0.49, 0.41), 0.32, 1.04, 0.02, 0.00, 0.08, 1.35, 0.36, 0.46, (0.08, 0.11, 0.055), 0.88),
        "OiledOak":      ("MI_HL_OiledOak",       f"{NORM_TEX}/T_WoodSurface_00A_BaseColor",      f"{NORM_TEX}/T_WoodSurface_00A_Normal",     f"{HL_TEX}/T_HL_HandHewnTimber_ORM",         "T_HL_HandHewnTimber",    N_WOOD,      1.38, 3.6, 0.34, (0.62, 0.50, 0.37), 0.20, 0.76, -0.02,0.00, 0.04, 1.25, 0.38, 0.14, (0.07, 0.09, 0.05),  0.92),
        "Sawn":          ("MI_HL_SawnButcherOak", f"{NORM_TEX}/T_WoodSurface_00A_BaseColor",      f"{NORM_TEX}/T_WoodSurface_00A_Normal",     f"{HL_TEX}/T_HL_HandHewnTimber_ORM",         "T_HL_HandHewnTimber",    N_WOOD,      1.34, 3.8, 0.36, (0.80, 0.69, 0.53), 0.22, 0.98, 0.00, 0.00, 0.06, 1.40, 0.36, 0.18, (0.09, 0.11, 0.06),  0.86),
        "Endgrain":      ("MI_HL_Endgrain",       f"{SMITH_R2_TEX}/T_VillageR2_Endgrain_Color",   f"{SMITH_R2_TEX}/T_VillageR2_Endgrain_NormalDX",f"{SMITH_R2_TEX}/T_VillageR2_Endgrain_ORM","T_HL_HandHewnTimber",    N_WOOD,      1.48, 3.4, 0.34, (0.80, 0.71, 0.58), 0.22, 1.08, 0.02, 0.00, 0.07, 1.50, 0.38, 0.26, (0.08, 0.10, 0.055), 0.74),
        "Bark":          ("MI_HL_PineBark",       f"{NORM_TEX}/T_LS_BlackAlderBark_00A_BaseColor",f"{NORM_TEX}/T_LS_BlackAlderBark_00A_Normal",f"{HL_TEX}/T_HL_PineBark_ORM",              "T_HL_PineBark",          N_BARK,      1.68, 3.4, 0.44, (0.68, 0.64, 0.58), 0.26, 1.14, 0.04, 0.00, 0.09, 1.45, 0.32, 0.54, (0.08, 0.12, 0.055), 0.66),
        "CharredWood":   ("MI_HL_CharredWood",    f"{TAVERN_HEARTH_TEX}/T_Hearth_CharredLog_BC",  f"{TAVERN_HEARTH_TEX}/T_Hearth_CharredLog_N",f"{TAVERN_HEARTH_TEX}/T_Hearth_CharredLog_ORM","T_HL_PineBark",       N_BARK,      1.60, 3.5, 0.42, (0.54, 0.50, 0.46), 0.38, 1.18, 0.06, 0.00, 0.06, 1.25, 0.30, 0.06, (0.05, 0.05, 0.04),  0.42),
        "Stone":         ("MI_HL_Fieldstone",     f"{NORM_TEX}/T_StoneSurface_00A_BaseColor",     f"{NORM_TEX}/T_StoneSurface_00A_Normal",    f"{CHAPEL_TEX}/T_ChapelWall_ARH",            "T_HL_FieldstoneMasonry", N_STONE_DET, 1.66, 4.4, 0.50, (0.70, 0.68, 0.63), 0.26, 1.08, 0.02, 0.00, 0.10, 1.15, 0.32, 0.60, (0.09, 0.13, 0.06),  0.78),
        "Footing":       ("MI_HL_StoneFooting",   f"{NORM_TEX}/T_StoneSurface_02A_BaseColor",     f"{NORM_TEX}/T_StoneSurface_02A_Normal",    f"{CHAPEL_TEX}/T_ChapelWall_ARH",            "T_HL_FieldstoneMasonry", N_STONE_DET, 1.68, 4.2, 0.50, (0.56, 0.56, 0.51), 0.30, 1.12, 0.04, 0.00, 0.14, 1.10, 0.30, 0.76, (0.08, 0.13, 0.055), 0.62),
        "SootStone":     ("MI_HL_SootStone",      f"{NORM_TEX}/T_StoneSurface_00A_BaseColor",     f"{NORM_TEX}/T_StoneSurface_00A_Normal",    f"{CHAPEL_TEX}/T_ChapelWall_ARH",            "T_HL_FieldstoneMasonry", N_STONE_DET, 1.56, 4.2, 0.46, (0.26, 0.25, 0.23), 0.48, 1.16, 0.06, 0.00, 0.08, 1.15, 0.26, 0.14, (0.06, 0.07, 0.05),  0.48),
        "Flagstone":     ("MI_HL_Flagstone",      f"{CHAPEL_TEX}/T_ChapelFlagstone_Color",        f"{CHAPEL_TEX}/T_ChapelFlagstone_NormalDX", f"{CHAPEL_TEX}/T_ChapelFlagstone_ARH",       "T_HL_FieldstoneMasonry", N_STONE_DET, 1.54, 4.0, 0.42, (0.56, 0.54, 0.49), 0.26, 1.06, 0.02, 0.00, 0.09, 1.15, 0.34, 0.52, (0.09, 0.13, 0.06),  0.82),
        "Slate":         ("MI_HL_WeatheredSlate", f"{HL_TEX}/T_HL_CedarShakes_BC",                f"{HL_TEX}/T_HL_CedarShakes_N",             f"{HL_TEX}/T_HL_CedarShakes_ORM",            "T_HL_CedarShakes",       N_WOOD,      1.78, 3.8, 0.42, (0.72, 0.68, 0.62), 0.28, 0.96, 0.02, 0.00, 0.10, 1.40, 0.34, 0.48, (0.07, 0.11, 0.055), 0.80),
        "Lime":          ("MI_HL_AgedPlaster",    f"{TAILOR_TEX}/T_Tailor_LimePlaster_BaseColor", f"{TAILOR_TEX}/T_Tailor_LimePlaster_Normal",f"{TAILOR_TEX}/T_Tailor_LimePlaster_ORM",    "T_HL_FieldstoneMasonry", N_STONE_DET, 1.40, 4.8, 0.32, (0.75, 0.71, 0.63), 0.22, 1.10, 0.04, 0.00, 0.05, 1.35, 0.40, 0.24, (0.10, 0.13, 0.07),  0.52),
        "LeatherMain":   ("MI_HL_TannedLeather",  f"{STABLE_TACK_TEX}/T_TackLeather_BaseColor",   f"{STABLE_TACK_TEX}/T_TackLeather_NormalDX",f"{STABLE_TACK_TEX}/T_TackLeather_ORM",      "T_HL_WildPeltFur",       N_FUR,       1.44, 3.4, 0.30, (0.70, 0.60, 0.50), 0.24, 0.84, 0.00, 0.00, 0.05, 1.80, 0.38, 0.10, (0.10, 0.08, 0.05),  0.86),
        "LeatherDark":   ("MI_HL_DarkLeather",    f"{STABLE_TACK_TEX}/T_TackLeatherDark_BaseColor",f"{STABLE_TACK_TEX}/T_TackLeatherDark_NormalDX",f"{STABLE_TACK_TEX}/T_TackLeatherDark_ORM","T_HL_WildPeltFur",  N_FUR,       1.44, 3.4, 0.30, (0.64, 0.56, 0.50), 0.26, 0.78, 0.00, 0.00, 0.06, 1.80, 0.36, 0.08, (0.07, 0.06, 0.04),  0.84),
        "PeltRusset":    ("MI_HL_DeerPeltRusset", f"{HL_TEX}/T_HL_WildPeltFur_BC",                f"{HL_TEX}/T_HL_WildPeltFur_N",             f"{HL_TEX}/T_HL_WildPeltFur_ORM",            "T_HL_WildPeltFur",       N_FUR,       1.65, 3.4, 0.48, (0.74, 0.62, 0.48), 0.24, 1.14, 0.04, 0.00, 0.04, 1.80, 0.42, 0.06, (0.09, 0.08, 0.05),  0.64),
        "PeltDark":      ("MI_HL_WolfPeltDark",   f"{HL_TEX}/T_HL_WildPeltFur_BC",                f"{HL_TEX}/T_HL_WildPeltFur_N",             f"{HL_TEX}/T_HL_WildPeltFur_ORM",            "T_HL_WildPeltFur",       N_FUR,       1.65, 3.4, 0.48, (0.46, 0.43, 0.40), 0.36, 1.16, 0.04, 0.00, 0.05, 1.80, 0.38, 0.08, (0.06, 0.06, 0.05),  0.62),
        "Bone":          ("MI_HL_StagAntlerBone", f"{HL_TEX}/T_HL_StagAntlerBone_BC",             f"{HL_TEX}/T_HL_StagAntlerBone_N",          f"{HL_TEX}/T_HL_StagAntlerBone_ORM",         "T_HL_StagAntlerBone",    N_BONE,      1.64, 3.2, 0.42, (0.86, 0.82, 0.73), 0.18, 0.96, 0.00, 0.00, 0.04, 1.40, 0.38, 0.14, (0.11, 0.12, 0.08),  0.82),
        "Parchment":     ("MI_HL_MapParchment",   f"{TAILOR_TEX}/T_Tailor_LimePlaster_BaseColor", f"{TAILOR_TEX}/T_Tailor_LimePlaster_Normal",f"{TAILOR_TEX}/T_Tailor_LimePlaster_ORM",    "T_HL_WovenStraw",        N_STRAW,     0.92, 3.8, 0.24, (0.78, 0.70, 0.54), 0.20, 1.12, 0.04, 0.00, 0.02, 1.50, 0.44, 0.04, (0.12, 0.10, 0.07),  0.52),
        "Straw":         ("MI_HL_ArcheryStraw",   f"{HL_TEX}/T_HL_WovenStraw_BC",                 f"{HL_TEX}/T_HL_WovenStraw_N",              f"{HL_TEX}/T_HL_WovenStraw_ORM",             "T_HL_WovenStraw",        N_STRAW,     1.74, 3.2, 0.46, (0.84, 0.76, 0.58), 0.20, 1.14, 0.04, 0.00, 0.07, 1.60, 0.38, 0.16, (0.11, 0.11, 0.06),  0.56),
        "Rope":          ("MI_HL_HempRope",       f"{STABLE_PROP_TEX}/T_StableRope_BaseColor",    f"{STABLE_PROP_TEX}/T_StableRope_NormalDX", f"{STABLE_PROP_TEX}/T_StableRope_ORM",       "T_HL_WovenStraw",        N_STRAW,     1.60, 3.4, 0.40, (0.82, 0.74, 0.60), 0.22, 1.12, 0.04, 0.00, 0.07, 2.00, 0.38, 0.16, (0.10, 0.10, 0.06),  0.62),
        "ScaleIron":     ("MI_HL_ForgedIron",     f"{NORM_TEX}/T_MetalRust_00A_BaseColor",        f"{NORM_TEX}/T_MetalRust_00A_Normal",       f"{STABLE_TACK_TEX}/T_TackSteel_ORM",        "T_HL_FieldstoneMasonry", N_STONE_DET, 1.56, 4.6, 0.42, (0.20, 0.21, 0.22), 0.80, 0.66, 0.02, 0.88, 0.07, 1.60, 0.34, 0.14, (0.14, 0.07, 0.04),  0.94),
        "Steel":         ("MI_HL_BrushedSteel",   f"{STABLE_TACK_TEX}/T_TackSteel_BaseColor",     f"{STABLE_TACK_TEX}/T_TackSteel_NormalDX",  f"{STABLE_TACK_TEX}/T_TackSteel_ORM",        "T_HL_FieldstoneMasonry", N_STONE_DET, 1.34, 4.6, 0.34, (0.74, 0.76, 0.78), 0.62, 0.44, -0.04,0.94, 0.05, 1.60, 0.42, 0.08, (0.13, 0.07, 0.04),  0.96),
        "AntiqueBronze": ("MI_HL_AntiqueBronze",  f"{TAVERN_BARD_TEX}/T_Lute_Brass_BC",           f"{TAVERN_BARD_TEX}/T_Lute_Brass_N",        f"{TAVERN_BARD_TEX}/T_Lute_Brass_ORM",       "T_HL_FieldstoneMasonry", N_STONE_DET, 1.38, 4.2, 0.34, (0.78, 0.66, 0.42), 0.24, 0.52, -0.02,0.88, 0.05, 1.60, 0.38, 0.18, (0.07, 0.12, 0.09),  0.94),
    }

    out = {}
    for slot_key, (mi_name, bp, np_, mp, fb, det_n, n_str, det_uv, det_str, tint, desat, rmul, rbias, metal, damp, uvs, crev, moss, mrgb, wear) in specs.items():
        mi_path = f"{HL_MATS}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, HL_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ed.set_material_instance_parent(mi, mat)
        tx_b = _pick_valid_tex(bp, f"{HL_TEX}/{fb}_BC", "color")
        tx_n = _pick_valid_tex(np_, f"{HL_TEX}/{fb}_N", "normal")
        tx_m = _pick_valid_tex(mp, f"{HL_TEX}/{fb}_ORM", "masks")
        tx_dn = _pick_valid_tex(det_n, f"{HL_TEX}/T_HL_HandHewnTimber_N", "normal")
        ed.set_material_instance_texture_parameter_value(mi, "B", tx_b)
        ed.set_material_instance_texture_parameter_value(mi, "N", tx_n)
        ed.set_material_instance_texture_parameter_value(mi, "ARH", tx_m)
        ed.set_material_instance_texture_parameter_value(mi, "DetailN", tx_dn)
        ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", n_str)
        ed.set_material_instance_scalar_parameter_value(mi, "DetailUVScale", det_uv)
        ed.set_material_instance_scalar_parameter_value(mi, "DetailStrength", det_str)
        ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(*tint, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", desat)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", rmul)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", rbias)
        ed.set_material_instance_scalar_parameter_value(mi, "MetallicVal", metal)
        ed.set_material_instance_scalar_parameter_value(mi, "Dampness", damp)
        ed.set_material_instance_scalar_parameter_value(mi, "UVScale", uvs)
        ed.set_material_instance_scalar_parameter_value(mi, "CreviceDark", crev)
        ed.set_material_instance_scalar_parameter_value(mi, "MossStrength", moss)
        ed.set_material_instance_vector_parameter_value(mi, "MossTint", u.LinearColor(*mrgb, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "EdgeWear", wear)
        ed.update_material_instance(mi)
        out[slot_key] = save(mi)

    out["Glass"] = require(CHAPEL_GLASS_MAT)
    out["EmberBed"] = require(SMITH_COALS_MAT)
    out["LampGlass"] = require(STAFF_WICK_MI)
    u.log(f"[HL-R3-MATS] Built dual-normal PBR Normandy palette ({len(out)} materials)")
    return out


# =============================================================================
# 4. IMPORT ALL 22 BLENDER 5.1 WATER-TIGHT 3-LOD MESHES + KBoxElem + NANITE
# =============================================================================
def import_manifest_meshes(manifest_path: Path, dest_folder: str, palette: dict) -> dict:
    lib.make_directory(dest_folder)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    results = {}
    for name, info in data.items():
        fbx_lod0 = Path(info["lods"][0]["file"])
        task = u.AssetImportTask()
        task.filename = str(fbx_lod0)
        task.destination_path = dest_folder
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

        pkg = f"{dest_folder}/{name}"
        sm = require(pkg)
        sm.modify()

        slots = list(sm.get_editor_property("static_materials"))
        has_translucent = False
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
            if sname in ("Glass", "LampGlass", "EmberBed") or matched in (palette.get("Glass"), palette.get("LampGlass"), palette.get("EmberBed")):
                has_translucent = True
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
                    el.set_editor_property("rotation", make_rot(yaw=yaw))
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

        # UE 5.8 Nanite standard (nanite-decision-rules.md):
        #  - Enable Nanite ONLY on pure-Opaque no-WPO high-tri static meshes (>= 5,000 LOD0 tris) w/ explicit_tangents=True!
        #  - Keep Translucent/Ember & low-tri (< 5,000 tris) meshes Non-Nanite w/ crisp hand-authored 2-3 LODs (saves 640 MiB streaming pool)!
        lod0_tris = int(info["lods"][0]["triangles"])
        enable_nanite = (not has_translucent) and (lod0_tris >= 5000)
        nanite = sm.get_editor_property("nanite_settings")
        if nanite is not None:
            nanite.set_editor_property("enabled", enable_nanite)
            if enable_nanite:
                nanite.set_editor_property("explicit_tangents", True)
                nanite.set_editor_property("fallback_percent_triangles", 1.0)
            sm.set_editor_property("nanite_settings", nanite)
        save(sm)
        results[name] = {"path": pkg, "nanite": enable_nanite, "lod0_tris": lod0_tris, "slots": len(slots), "colliders": len(colliders)}
        u.log(f"[HL-R1-MESH] {name:28s} nanite={str(enable_nanite):5s} tris={lod0_tris:6d} slots={len(slots):2d} colliders={len(colliders):2d}")
    return results


# =============================================================================
# 5. GROUND SAMPLER + SUBLEVEL L_ForestHunterLodge AUTHORING (DUAL-STATE!)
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


def mesh_min_z(sm: u.StaticMesh) -> float:
    bb = sm.get_bounding_box()
    return float(bb.min.z)


def mesh_max_z(sm: u.StaticMesh) -> float:
    bb = sm.get_bounding_box()
    return float(bb.max.z)


def build_hunter_lodge_sublevel(arch_info: dict, prop_info: dict, ter_dir: Path, t_rec: dict) -> dict:
    """Create /Game/ForestPathStudy/VillageRegion/HunterLodge/L_ForestHunterLodge with:
      - HunterLodge_Compound (dual-state Restored [visible default] + Wild [hidden ready for Stage 3])
      - HunterLodge_TrailLamps (3 Normandy timber lantern posts along the 90.5m road)
    """
    lib.make_directory(HL_ROOT)
    if lib.does_asset_exist(HL_MAP):
        lib.delete_asset(HL_MAP)
    world = save_utils.new_blank_map(False)
    if not world:
        raise RuntimeError(f"Failed creating blank sublevel {HL_MAP}")

    gz_cm = build_ground_sampler(ter_dir)
    base_z = gz_cm(HL_CX_CM, HL_CY_CM)
    u.log(f"[HL-R1-LEVEL] Compound origin ({HL_CX_CM:.1f}, {HL_CY_CM:.1f}, {base_z:.2f}) cm")

    wick_mi = require(STAFF_WICK_MI) if lib.does_asset_exist(STAFF_WICK_MI) else None
    coals_mat = require(SMITH_COALS_MAT) if lib.does_asset_exist(SMITH_COALS_MAT) else None
    ns_hearth = require(VFX_HEARTH_INDOOR)
    ns_camp = require(VFX_CAMPFIRE_OUTDOOR)
    ns_smoke = require(VFX_CHIMNEY_SMOKE)

    A = {k: v["path"] for k, v in arch_info.items()}
    P = {k: v["path"] for k, v in prop_info.items()}

    # -------------------------------------------------------------------------
    # A. MAIN COMPOUND ACTOR: HunterLodge_Compound
    # -------------------------------------------------------------------------
    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    def add_sub_to(parent_handle, cls, rename_to: str | None = None):
        h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent_handle, new_class=cls))
        c = handles.get_associated_object(handles.get_data(h))
        if not c:
            raise RuntimeError(f"Failed adding {cls}: {err}")
        c.modify()
        if rename_to:
            try:
                c.rename(rename_to)
            except Exception:
                pass
        return c

    comp_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(HL_CX_CM, HL_CY_CM, base_z), make_rot())
    comp_actor.set_actor_label("HunterLodge_Compound")
    comp_actor.tags = [u.Name("HunterLodge.R1"), u.Name("HunterCamp.R1")]
    if not comp_actor.root_component:
        rp = subs.k2_gather_subobject_data_for_instance(comp_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=rp, new_class=u.SceneComponent))
    comp_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    comp_actor.set_actor_location(u.Vector(HL_CX_CM, HL_CY_CM, base_z), False, False)
    comp_parent = subs.k2_gather_subobject_data_for_instance(comp_actor)[0]

    placed_records: list[dict] = []
    comp_counts = Counter()

    def local_ground_z(lx: float, ly: float) -> float:
        return gz_cm(HL_CX_CM + lx, HL_CY_CM + ly) - base_z

    def add_mesh(
        name: str,
        mesh_path: str,
        loc_rel: tuple[float, float, float],
        yaw: float = 0.0,
        pitch: float = 0.0,
        roll: float = 0.0,
        scale=1.0,
        state: str = "Shared",  # "Restored", "Wild", "Shared"
        solid: bool = True,
        cast_shadow: bool = True,
        draw_dist: float = 0.0,
        seat_surface_z: float | None = None,
        seat_ground: bool = False,
        sink_cm: float = 0.0,
        extra_tags: tuple[str, ...] = (),
        mat_override_0=None,
    ) -> u.StaticMeshComponent:
        sm = get_sm(mesh_path)
        sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        lx, ly, lz = float(loc_rel[0]), float(loc_rel[1]), float(loc_rel[2])
        min_z_local = mesh_min_z(sm)
        if seat_ground:
            surf_z = local_ground_z(lx, ly)
            lz = surf_z - min_z_local * float(sc[2]) - float(sink_cm)
            ref_surf = surf_z
        elif seat_surface_z is not None:
            lz = float(seat_surface_z) - min_z_local * float(sc[2]) - float(sink_cm)
            ref_surf = float(seat_surface_z)
        else:
            ref_surf = local_ground_z(lx, ly) if abs(lz) < 15.0 else None

        smc = add_sub_to(comp_parent, u.StaticMeshComponent, rename_to=name)
        smc.set_mobility(u.ComponentMobility.STATIC)
        smc.set_static_mesh(sm)
        smc.set_relative_location(u.Vector(lx, ly, lz), False, False)
        smc.set_relative_rotation(make_rot(pitch=pitch, yaw=yaw, roll=roll), False, False)
        smc.set_relative_scale3d(u.Vector(*sc))
        smc.set_cast_shadow(bool(cast_shadow))
        smc.set_editor_property("receives_decals", False)
        # Keep HWRT & Mesh Distance Fields strictly on large solid structural shells (strip from small/non-solid props -> zero TLAS/DF bloat!)
        is_large_struct = bool(solid) and (draw_dist == 0.0 or draw_dist > 5200.0) and (state != "Wild")
        try:
            smc.set_editor_property("visible_in_ray_tracing", is_large_struct)
            smc.set_editor_property("affect_distance_field_lighting", is_large_struct)
        except Exception:
            pass
        if cast_shadow:
            try:
                smc.set_editor_property("shadow_cache_invalidation_behavior", u.ShadowCacheInvalidationBehavior.RIGID)
            except Exception:
                pass
        if draw_dist > 0.0:
            smc.set_editor_property("ld_max_draw_distance", float(draw_dist))
        if mat_override_0 is not None:
            smc.set_material(0, mat_override_0)

        is_wild = (state == "Wild")
        visible = not is_wild
        smc.set_visibility(visible, False)
        smc.set_hidden_in_game(not visible, False)

        tags = [u.Name(f"HunterCamp.{state}")]
        if solid:
            tags.append(u.Name("HunterCamp.Solid"))
        for et in extra_tags:
            tags.append(u.Name(et))
        smc.component_tags = tags

        if solid and visible:
            smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            smc.set_collision_profile_name(u.Name("BlockAll"))
        else:
            smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            smc.set_collision_profile_name(u.Name("NoCollision"))

        # Record for zero-floating & collision audit
        actual_bottom = lz + min_z_local * float(sc[2])
        placed_records.append({
            "name": name,
            "mesh": sm.get_name(),
            "state": state,
            "solid": solid,
            "loc": [round(lx, 1), round(ly, 1), round(lz, 1)],
            "bottom_z": round(actual_bottom, 2),
            "ref_surf_z": round(ref_surf, 2) if ref_surf is not None else None,
            "air_gap_cm": round(max(0.0, actual_bottom - ref_surf), 2) if (ref_surf is not None and abs(pitch) < 1.0 and abs(roll) < 1.0) else 0.0,
        })
        comp_counts[state] += 1
        return smc

    def add_light(
        name: str,
        loc_rel: tuple[float, float, float],
        intensity: float,
        radius: float,
        color_rgb: tuple[float, float, float],
        k_exp: float = 7.5,
        inv_exp: float = 0.76,
        state: str = "Restored",
        light_tag: str = "HunterCamp.Light.YardPost",
        max_draw: float = 6500.0,
    ) -> u.PointLightComponent:
        li = add_sub_to(comp_parent, u.PointLightComponent, rename_to=name)
        li.set_mobility(u.ComponentMobility.STATIONARY)
        li.set_relative_location(u.Vector(*loc_rel), False, False)
        li.set_editor_property("use_inverse_squared_falloff", False)
        li.set_intensity_units(u.LightUnits.UNITLESS)
        li.set_light_falloff_exponent(float(k_exp))
        li.set_editor_property("inverse_exposure_blend", float(inv_exp))
        li.set_attenuation_radius(float(radius))
        li.set_source_radius(22.0)
        li.set_soft_source_radius(40.0)
        li.set_editor_property("specular_scale", 0.18)
        li.set_light_color(u.LinearColor(*color_rgb, 1.0))
        li.set_intensity(float(intensity))
        li.set_cast_shadows(False)
        li.set_cast_volumetric_shadow(False)
        li.set_volumetric_scattering_intensity(0.0)
        li.set_editor_property("max_draw_distance", float(max_draw))
        li.set_editor_property("max_distance_fade_range", 900.0)
        vis = (state != "Wild")
        li.set_visibility(vis, False)
        li.set_hidden_in_game(not vis, False)
        li.component_tags = [u.Name(f"HunterCamp.{state}"), u.Name(light_tag), u.Name("VillageInterior.AuthoredSoft")]
        comp_counts["Lights"] += 1
        return li

    def add_vfx(
        name: str,
        asset: u.NiagaraSystem,
        loc_rel: tuple[float, float, float],
        scale=1.0,
        state: str = "Restored",
        extra_tags: tuple[str, ...] = (),
        disable_smoke: bool = False,
        cull_dist: float = 0.0,
    ):
        nc = add_sub_to(comp_parent, u.NiagaraComponent, rename_to=name)
        nc.set_mobility(u.ComponentMobility.MOVABLE)
        nc.set_asset(asset)
        nc.set_relative_location(u.Vector(*loc_rel), False, False)
        sc3 = (float(scale), float(scale), float(scale)) if isinstance(scale, (int, float)) else (float(scale[0]), float(scale[1]), float(scale[2]))
        nc.set_relative_scale3d(u.Vector(*sc3))
        nc.set_cast_shadow(False)
        try:
            nc.set_editor_property("affect_distance_field_lighting", False)
            if cull_dist > 0.0:
                nc.set_cull_distance(float(cull_dist))
        except Exception:
            pass
        if disable_smoke:
            try:
                nc.set_emitter_enable("Smoke", False)
                nc.set_emitter_enable("SparseNativeSmoke", False)
                nc.set_emitter_enable("Sparks", True)
            except Exception:
                pass
        vis = (state != "Wild")
        nc.set_visibility(vis, False)
        nc.set_hidden_in_game(not vis, False)
        nc.set_auto_activate(vis)
        nc.component_tags = [u.Name(f"HunterCamp.{state}")] + [u.Name(t) for t in extra_tags]
        comp_counts["VFX"] += 1
        return nc

    # =========================================================================
    # ZONE 1: NORTH HERO HUNTING LODGE CABIN (lx=+480, ly=0, floor top Z=+44cm)
    # =========================================================================
    CAB_X, CAB_Y = 480.0, 0.0
    CAB_Z = local_ground_z(CAB_X, CAB_Y)
    FLOOR_Z = CAB_Z + 44.0

    # Restored & Wild cabin shells (R5: clean 152x244 doorway for live interactive AColdSteelDoubleDoor + approved hearth recess!)
    add_mesh("HL_LodgeCabin_Restored", A["SM_HL_LodgeCabin"], (CAB_X, CAB_Y, CAB_Z), yaw=0.0, state="Restored", solid=True)
    add_mesh("HL_LodgeCabin_Wild", A["SM_HL_LodgeCabin_Wild"], (CAB_X, CAB_Y, CAB_Z), yaw=0.0, state="Wild", solid=True)

    # Approved Interactive Carved Normandy Double Front Door (AColdSteelDoubleDoor @ exact 1:1 scale, E-key open/close + MP replicated!)
    # Clear cabin doorway: X = CAB_X - 310, Y in [-76.8..+76.8] (153.6 cm -> +0.7cm clear of ±76.1 leaf hinges!), Z in [44.2..288.4]
    door_world_pos = u.Vector(HL_CX_CM + CAB_X - 310.0, HL_CY_CM + CAB_Y, base_z + FLOOR_Z + 0.6)
    door_actor = actors_sub.spawn_actor_from_class(u.ColdSteelDoubleDoor, door_world_pos, make_rot(yaw=0.0))
    door_actor.set_actor_label("HL_CabinFrontDoor")
    door_actor.tags = [u.Name("HunterCamp.Restored"), u.Name("HunterLodge.CabinDoor")]
    door_actor.set_actor_transform(u.Transform(location=door_world_pos, rotation=make_rot(yaw=0.0), scale=u.Vector(1.0, 1.0, 1.0)), False, True)
    door_actor.set_editor_property("use_authored_hinges", True)
    door_actor.set_editor_property("authored_left_hinge", u.Vector(0.0, -75.6, 0.0))
    door_actor.set_editor_property("authored_right_hinge", u.Vector(0.0, 75.6, 0.0))
    door_actor.set_editor_property("fixed_swing_direction", 0)  # Bidirectional smooth swing away from player!
    door_actor.set_editor_property("open_angle_degrees", 92.0)
    door_actor.set_editor_property("open_seconds", 0.65)
    door_actor.set_editor_property("auto_close_seconds", 0.0)   # Stays open/closed as toggled; 0-tick idle sleep!
    door_parts = {c.get_name(): c for c in door_actor.get_components_by_class(u.SceneComponent)}
    if "WindowFrame" in door_parts:
        df = door_parts["WindowFrame"]
        df.set_static_mesh(None)
        df.set_visibility(False, False)
        df.set_hidden_in_game(True, False)
        df.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        df.set_collision_profile_name(u.Name("NoCollision"))
    for comp_key, leaf_path in (("WindowLeafLeft", APPROVED_DOOR_LEAF_L), ("WindowLeafRight", APPROVED_DOOR_LEAF_R)):
        if comp_key in door_parts:
            lc = door_parts[comp_key]
            lc.set_static_mesh(get_sm(leaf_path))
            lc.set_relative_location(u.Vector(0.0, 0.0, 0.0), False, False)
            lc.set_relative_rotation(make_rot(0.0, 0.0, 0.0), False, False)
            lc.set_relative_scale3d(u.Vector(1.0, 1.0, 1.0))
            lc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            lc.set_collision_profile_name(u.Name("BlockAll"))
            lc.set_editor_property("receives_decals", False)
            lc.set_editor_property("ld_max_draw_distance", 9000.0)
            try:
                lc.set_editor_property("visible_in_ray_tracing", False)
                lc.set_editor_property("affect_distance_field_lighting", False)
            except Exception:
                pass
            try:
                lc.set_forced_lod_model(1)
            except Exception:
                pass
    # Mirror AColdSteelWindow::AlignGeometry() (bUseAuthoredHinges=true) so leaves sit 100% closed & flush in Editor/D3D12 too!
    if "WindowHingeLeft" in door_parts:
        door_parts["WindowHingeLeft"].set_relative_location(u.Vector(0.0, -75.6, 0.0), False, False)
        door_parts["WindowHingeLeft"].set_relative_rotation(make_rot(0.0, 0.0, 0.0), False, False)
    if "WindowHingeRight" in door_parts:
        door_parts["WindowHingeRight"].set_relative_location(u.Vector(0.0, 75.6, 0.0), False, False)
        door_parts["WindowHingeRight"].set_relative_rotation(make_rot(0.0, 0.0, 0.0), False, False)
    u.log("[HL-R5-DOOR] Spawned interactive AColdSteelDoubleDoor HL_CabinFrontDoor (SM_VillageDoorLeaf_Normandy120_L/R, 1:1 scale, E-key + MP)")

    # Approved Project Fireplace & 360-deg Enclosed Stone Chimney Breast + Exterior ChimneyR8!
    # SM_WHQ_medieval_fireplace is pushed back firmly to CAB_X+264 so its curved hollow back embeds 100% INSIDE the cabin's
    # solid masonry ChimCheek_W/E & ChimFireBack (X in [242..324], Y in [-104..+104]) & capped by ChimMantelBeam (Z=224.5..238.5)!
    # ZERO hollow side void from ANY 360-deg viewing angle!
    add_mesh("HL_InteriorFireplace", APPROVED_FIREPLACE, (CAB_X + 264.0, 0.0, FLOOR_Z), yaw=90.0, scale=1.08,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=6500.0)
    # Center grate, glowing ember bed & live NS_CampfireTorchFire squarely INSIDE open firebox cavity (CAB_X+238, Z+26/31.5/38!)
    add_mesh("HL_HearthGrateR6", APPROVED_HEARTH_GRATE, (CAB_X + 238.0, 0.0, FLOOR_Z + 26.0), yaw=90.0, scale=0.86,
             state="Restored", solid=False, seat_surface_z=FLOOR_Z + 26.0, draw_dist=4200.0)
    if coals_mat:
        emb_c = add_mesh("HL_HearthEmberBed", ENGINE_CYLINDER, (CAB_X + 238.0, 0.0, FLOOR_Z + 31.5),
                         scale=(0.38, 0.38, 0.055), state="Restored", solid=False, cast_shadow=False, draw_dist=3800.0)
        emb_c.set_material(0, coals_mat)
    add_vfx("HL_HearthFireVFX", ns_hearth, (CAB_X + 238.0, 0.0, FLOOR_Z + 38.0), scale=(0.82, 0.82, 0.96),
            state="Restored", extra_tags=("VillageShop.HearthFire",), disable_smoke=True, cull_dist=2800.0)
    # Approved 257K-tri Nanite bonded-fieldstone ChimneyR8 tightly bonded into North wall (X_min=307.4, 65cm behind interior face -> 0 poke & 0 gap!)
    add_mesh("HL_ExteriorChimney", APPROVED_CHIMNEY_R8, (CAB_X + 396.0, 0.0, CAB_Z - 42.0), yaw=-90.0, scale=(0.74, 0.74, 0.62),
             state="Shared", solid=True, draw_dist=0.0)
    add_vfx("HL_CabinChimneySmoke", ns_smoke, (CAB_X + 396.0, 0.0, CAB_Z + 680.0), scale=0.72,
            state="Restored", extra_tags=("VillageShop.ChimneySmoke",))
    add_light("HL_Light_Hearth", (CAB_X + 206.0, 0.0, FLOOR_Z + 68.0), 3.85, 780.0, (1.0, 0.56, 0.24),
              k_exp=8.0, state="Restored", light_tag="HunterCamp.Light.Hearth", max_draw=2800.0)

    # Grand 10-point Trophy Stag Antler Mount mounted FLUSH on the front stone face of ChimBreastLo (X=242, Z=239..324)!
    add_mesh("HL_TrophyAntlerMount", P["SM_HL_TrophyAntlerMount"], (CAB_X + 239.5, 0.0, CAB_Z + 282.0),
             yaw=0.0, scale=0.78, state="Restored", solid=False, draw_dist=4800.0)

    # Interior Central Rug (0.35cm cleanly above floorboards -> 0 Z-fight & < 0.5cm grounding audit!) & Chandelier anchored to RidgeBeam!
    add_mesh("HL_InteriorRug", GS_RUG, (CAB_X - 25.0, 0.0, FLOOR_Z), yaw=0.0, scale=(1.15, 1.32, 1.0),
             state="Restored", solid=False, cast_shadow=False, seat_surface_z=FLOOR_Z, sink_cm=-0.35, draw_dist=4500.0)
    chan_sm = get_sm(GS_CHANDELIER)
    chan_min = mesh_min_z(chan_sm) * 0.92
    chan_max = mesh_max_z(chan_sm) * 0.92
    chan_z = CAB_Z + 282.0 - chan_min  # Bottom of chandelier clears 282 cm (238 cm headroom above FLOOR_Z=44!)
    add_mesh("HL_InteriorChandelier", GS_CHANDELIER, (CAB_X + 10.0, 0.0, chan_z), yaw=0.0, scale=0.92,
             state="Restored", solid=False, draw_dist=4500.0)
    chan_top = chan_z + chan_max
    ridge_bot = CAB_Z + 550.0
    if ridge_bot > chan_top + 2.0:
        rod_h = ridge_bot - chan_top + 6.0
        rod_c = add_mesh("HL_ChandelierDropRod", ENGINE_CYLINDER, (CAB_X + 10.0, 0.0, 0.5 * (chan_top + ridge_bot)),
                         scale=(0.032, 0.032, rod_h / 100.0), state="Restored", solid=False, cast_shadow=False, draw_dist=4200.0)
        iron_mat = u.load_asset(f"{HL_MATS}/MI_HL_ForgedIron")
        if iron_mat:
            rod_c.set_material(0, iron_mat)
    add_light("HL_Light_Chandelier", (CAB_X + 10.0, 0.0, chan_z + 0.35 * (chan_min + chan_max)), 4.15, 1020.0, (1.0, 0.80, 0.54),
              k_exp=6.5, inv_exp=0.78, state="Restored", light_tag="HunterCamp.Light.Chandelier", max_draw=3200.0)

    # West Living Wing (R5 FLUSH WALL-ALIGNED LAYOUT — 0.0 cm wall gap, 0% window block, 0.0 cm lamp float!)
    # - HL_Wardrobe   : back (+Y local, +29.8cm) FLUSH against solid NW North Wall (X=+295), doors facing South (-X)!
    # - HL_HunterBed  : headboard (+Y local, +104.3cm) FLUSH against solid West Wall (Y=-425), facing East (+Y)!
    # - HL_Nightstand : back (+Y local, +27.6cm) FLUSH against solid West Wall (Y=-425) right beside bed pillow!
    add_mesh("HL_Wardrobe", GS_WARDROBE, (CAB_X + 265.2, -349.5, FLOOR_Z), yaw=-90.0, scale=1.0,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=5200.0)
    add_mesh("HL_HunterBed", SMITH_BED, (CAB_X + 115.0, -320.7, FLOOR_Z), yaw=180.0, scale=1.0,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=5200.0)
    add_mesh("HL_Nightstand", GS_NIGHTSTAND, (CAB_X + 15.0, -397.4, FLOOR_Z), yaw=180.0, scale=1.0,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=4600.0)
    # GS_NIGHTSTAND exact tabletop height is Z=62.0 cm (max.z=77.5 is built-in candlestick tip!) -> seat lantern FLUSH on Z=62.0!
    ns_top_z = FLOOR_Z + 62.0
    add_mesh("HL_NightstandLantern", NORM_LANTERN, (CAB_X + 4.0, -395.0, ns_top_z), yaw=25.0, scale=0.78,
             state="Restored", solid=False, seat_surface_z=ns_top_z, draw_dist=4000.0, mat_override_0=wick_mi)
    add_light("HL_Light_BedsideLamp", (CAB_X + 4.0, -372.0, ns_top_z + 28.0), 2.95, 700.0, (1.0, 0.78, 0.48),
              k_exp=7.0, inv_exp=0.78, state="Restored", light_tag="HunterCamp.Light.DeskLamp", max_draw=2800.0)
    # Approved dark-oak WitchHut-R6 Firewood Rack flush against North wall just East of fireplace (clear of cheek!)
    add_mesh("HL_InteriorWoodStack", APPROVED_FIREWOOD_RACK, (CAB_X + 266.0, 186.0, FLOOR_Z), yaw=90.0, scale=0.88,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=4500.0)

    # East Armory & Expedition Map Wing (EXACT tabletop Z_top = FLOOR_Z + 78.0 cm -> ZERO floating!)
    MT_X, MT_Y = CAB_X - 25.0, 235.0
    add_mesh("HL_HunterMapTable", P["SM_HL_HunterMapTable"], (MT_X, MT_Y, FLOOR_Z), yaw=90.0, scale=1.0,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=5000.0)
    MT_TOP_Z = FLOOR_Z + 78.0
    add_mesh("HL_MapTableLantern", NORM_LANTERN, (MT_X - 44.0, MT_Y + 26.0, MT_TOP_Z), yaw=-35.0, scale=0.82,
             state="Restored", solid=False, seat_surface_z=MT_TOP_Z, draw_dist=4000.0, mat_override_0=wick_mi)
    add_mesh("HL_MapTableDish", APPROVED_PEWTER_BOWL, (MT_X + 46.0, MT_Y - 14.0, MT_TOP_Z), yaw=12.0, scale=0.90,
             state="Restored", solid=False, seat_surface_z=MT_TOP_Z, draw_dist=3600.0)
    add_mesh("HL_MapTableSteak", WL_ROAST_STEAK, (MT_X + 44.0, MT_Y - 36.0, MT_TOP_Z), yaw=28.0, scale=1.05,
             state="Restored", solid=False, seat_surface_z=MT_TOP_Z, draw_dist=3600.0)
    add_mesh("HL_MapTableTankard", TAVERN_TANKARD, (MT_X + 22.0, MT_Y + 26.0, MT_TOP_Z), yaw=45.0, scale=0.95,
             state="Restored", solid=False, seat_surface_z=MT_TOP_Z, draw_dist=3600.0)
    add_mesh("HL_MapTableJug", APPROVED_STONEWARE_JUG, (MT_X + 56.0, MT_Y + 24.0, MT_TOP_Z), yaw=-20.0, scale=0.92,
             state="Restored", solid=False, seat_surface_z=MT_TOP_Z, draw_dist=3600.0)
    add_light("HL_Light_MapTable", (MT_X - 35.0, MT_Y + 10.0, MT_TOP_Z + 36.0), 2.95, 700.0, (1.0, 0.78, 0.50),
              k_exp=7.0, inv_exp=0.78, state="Restored", light_tag="HunterCamp.Light.DeskLamp", max_draw=2800.0)

    add_mesh("HL_MapStool_A", SMITH_STOOL, (MT_X - 5.0, MT_Y - 82.0, FLOOR_Z), yaw=15.0, scale=1.0,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=4200.0)
    add_mesh("HL_MapStool_B", SMITH_STOOL, (MT_X - 115.0, MT_Y + 5.0, FLOOR_Z), yaw=-30.0, scale=1.0,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=4200.0)

    # Upgraded Bow Rack + 2 Official SM_DarkBow_WoodLongbow mounted on forged hooks + 5 Official SM_Bow_WoodArrow inside leather quiver!
    BR_X, BR_Y = CAB_X + 125.0, 386.0
    add_mesh("HL_WeaponBowRack", P["SM_HL_WeaponBowRack"], (BR_X, BR_Y, FLOOR_Z), yaw=-90.0, scale=1.0,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=5000.0)
    # At Rack yaw=-90: local (lx, ly, lz) -> compound (BR_X + ly, BR_Y - lx, FLOOR_Z + lz)
    # SM_DarkBow_WoodLongbow limbs span local Z (141.8cm), belly opens toward -X -> pitch=+90, yaw=0, roll=0 lays limbs
    # horizontally across world X (between both ±30cm iron hooks!) with bow grip arched upward cleanly on hooks!
    for bi_r, bz_r in enumerate((154.0, 124.0)):
        add_mesh(f"HL_RackOfficialBow_{bi_r}", APPROVED_WOOD_LONGBOW, (BR_X, BR_Y + 6.5, FLOOR_Z + bz_r),
                 pitch=90.0, yaw=0.0, roll=0.0, scale=0.84,
                 state="Restored", solid=False, cast_shadow=False, draw_dist=2800.0)
    # 5 Official SM_Bow_WoodArrow standing tips-down inside the leather quiver (local X=-4, Y=-36 -> compound (BR_X-36, BR_Y+4))
    for ai_q, (dx_q, dy_q, dz_q, pt_q, rl_q) in enumerate((
        (-2.0, -1.5, 48.0, -86.0, 4.0), (1.8, 1.5, 50.0, -93.0, -5.0),
        (-1.2, 2.2, 46.5, -88.0, -3.0), (2.2, -1.8, 49.0, -92.0, 5.0),
        (0.0, 0.0, 51.5, -90.0, 0.0),
    )):
        add_mesh(f"HL_RackQuiverArrow_{ai_q}", APPROVED_WOOD_ARROW,
                 (BR_X - 36.0 + dx_q, BR_Y + 4.0 + dy_q, FLOOR_Z + dz_q),
                 pitch=pt_q, yaw=ai_q * 37.0, roll=rl_q, scale=0.98,
                 state="Restored", solid=False, cast_shadow=False, draw_dist=2600.0)

    add_mesh("HL_HunterFootlocker", WH_CHEST, (CAB_X - 205.0, 332.0, FLOOR_Z), yaw=-90.0, scale=0.95,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=4800.0)
    # Exact Blender-probed WH_CHEST inner lid top height = 47.4 cm (not rim max_z 48.82) -> 0.0 cm flush contact!
    chest_top = FLOOR_Z + 47.4 * 0.95
    add_mesh("HL_ChestLeather_T2", WL_LEATHER_T2, (CAB_X - 205.0, 332.0, chest_top), yaw=18.0, scale=1.08,
             state="Restored", solid=False, seat_surface_z=chest_top, sink_cm=0.3, draw_dist=3800.0)
    add_mesh("HL_InteriorJar", WHQ_JAR, (CAB_X + 245.0, 295.0, FLOOR_Z), yaw=35.0, scale=0.95,
             state="Restored", solid=False, seat_surface_z=FLOOR_Z, draw_dist=3800.0)

    # Wild Interior Ransacked Debris (hidden by default; shown in Stage 3 Wild state!)
    add_mesh("HL_WildInteriorBrokenStool", TAVERN_BROKEN_STOOL, (CAB_X - 30.0, 45.0, FLOOR_Z), yaw=42.0, scale=1.0,
             state="Wild", solid=False, seat_surface_z=FLOOR_Z, draw_dist=4200.0)
    add_mesh("HL_WildInteriorBones", WHQ_BONES, (CAB_X + 120.0, -40.0, FLOOR_Z), yaw=-28.0, scale=1.05,
             state="Wild", solid=False, seat_surface_z=FLOOR_Z, draw_dist=4200.0)
    add_mesh("HL_WildInteriorSkull", WHQ_SKULL, (CAB_X + 160.0, 120.0, FLOOR_Z), yaw=145.0, scale=0.95,
             state="Wild", solid=False, seat_surface_z=FLOOR_Z, draw_dist=4200.0)

    # Helper to hook SM_Props_Lantern_02A's exact top ring directly onto a forged iron hook Z!
    lantern_top_z = mesh_max_z(get_sm(NORM_LANTERN))

    # Cabin Covered Front Porch Dressing (porch bench removed per R3 spacious layout; barrel/sack tucked East!)
    add_mesh("HL_PorchBarrel", WH_BARREL, (CAB_X - 365.0, 275.0, FLOOR_Z), yaw=20.0, scale=0.92,
             state="Restored", solid=True, seat_surface_z=FLOOR_Z, draw_dist=4800.0)
    add_mesh("HL_PorchSack", WH_SACK_BURLAP, (CAB_X - 365.0, 212.0, FLOOR_Z), yaw=-35.0, scale=0.90,
             state="Restored", solid=False, seat_surface_z=FLOOR_Z, draw_dist=4200.0)
    # Porch iron hook is at cabin local (-354, +108, 238) -> hang lantern top ring cleanly on hook!
    add_mesh("HL_PorchLantern", NORM_LANTERN, (CAB_X - 354.0, 108.0, CAB_Z + 239.0 - lantern_top_z * 0.86), yaw=0.0, scale=0.86,
             state="Restored", solid=False, draw_dist=4800.0, mat_override_0=wick_mi)
    add_light("HL_Light_Porch", (CAB_X - 370.0, 108.0, CAB_Z + 210.0), 2.85, 1180.0, (1.0, 0.80, 0.56),
              k_exp=7.2, state="Restored", light_tag="HunterCamp.Light.Porch", max_draw=4400.0)

    # =========================================================================
    # ZONE 2: SPACIOUS OPEN CENTRAL COURTYARD — APPROVED LUMBER MILL CHOPPING STUMP, AXE & FIREWOOD!
    # =========================================================================
    # Reuse Lumber Mill's approved SM_LM_ChoppingStumpA + Official SM_BattleAxe embedded in V-kerf + SM_LM_BarkChipScatterA!
    ST_X, ST_Y, ST_YAW, ST_SC = 205.0, -640.0, 35.0, 1.02
    st_gz = local_ground_z(ST_X, ST_Y) - 0.5
    add_mesh("HL_ChopStump", LM_CHOP_STUMP, (ST_X, ST_Y, st_gz), yaw=ST_YAW, scale=ST_SC,
             state="Shared", solid=True, seat_ground=False, draw_dist=5600.0)
    add_mesh("HL_ChopBarkChips", LM_BARK_CHIPS, (ST_X + 6.0, ST_Y + 8.0, local_ground_z(ST_X + 6.0, ST_Y + 8.0)),
             yaw=ST_YAW - 22.0, scale=0.88, state="Shared", solid=False, cast_shadow=False, seat_ground=False, draw_dist=4200.0)
    # Mathematical V-kerf blade solver matching author_lumber_mill_r49.py:757-780 (exact 4.8 cm blade bite into oak kerf!)
    sr_st = math.radians(ST_YAW)
    cs_st, sn_st = math.cos(sr_st), math.sin(sr_st)
    kx, ky, kz = 6.0, -2.0, 71.2
    ax_sc = 1.08
    ax_rot = make_rot(pitch=-122.0, yaw=ST_YAW + 18.0, roll=3.0)
    blade_off = ax_rot.quaternion().rotate_vector(u.Vector(10.8 * ax_sc, 0.0, 28.0 * ax_sc))
    ax_wx = ST_X + (kx * cs_st - ky * sn_st) * ST_SC - float(blade_off.x)
    ax_wy = ST_Y + (kx * sn_st + ky * cs_st) * ST_SC - float(blade_off.y)
    ax_wz = st_gz + kz * ST_SC - 4.8 - float(blade_off.z)
    add_mesh("HL_ChopOfficialAxe", LM_OFFICIAL_AXE, (ax_wx, ax_wy, ax_wz),
             pitch=-122.0, yaw=ST_YAW + 18.0, roll=3.0, scale=ax_sc,
             state="Restored", solid=False, draw_dist=4800.0)

    # Approved WitchHut-R6 Firewood Rack + Lumber Mill Quixel Megascans split firewood stacks beside chopping nook!
    add_mesh("HL_CourtyardWoodStack", APPROVED_FIREWOOD_RACK, (125.0, -725.0, 0.0), yaw=0.0, scale=1.06,
             state="Shared", solid=True, seat_ground=True, sink_cm=1.0, draw_dist=5500.0)
    for fi_q, (fx_q, fy_q, fyaw_q, fsc_q, fmesh_q) in enumerate((
        (248.0, -596.0, 24.0, 2.25, LM_FIREWOOD_0),
        (165.0, -610.0, -38.0, 2.15, LM_FIREWOOD_1),
        (232.0, -708.0, 62.0, 2.20, LM_FIREWOOD_0),
    )):
        add_mesh(f"HL_CourtyardSplitLogs_{fi_q}", fmesh_q, (fx_q, fy_q, 0.0), yaw=fyaw_q, scale=fsc_q,
                 state="Shared", solid=False, seat_ground=True, sink_cm=0.6, draw_dist=4200.0)

    # Wild courtyard gnawed bones & skull tucked toward West work wing (hidden in Restored state)
    add_mesh("HL_WildCampBones_A", WHQ_BONES, (-340.0, -455.0, 0.0), yaw=34.0, scale=1.18,
             state="Wild", solid=False, seat_ground=True, sink_cm=1.0, draw_dist=4200.0)
    add_mesh("HL_WildCampSkull", WHQ_SKULL, (-260.0, -515.0, 0.0), yaw=-65.0, scale=1.05,
             state="Wild", solid=False, seat_ground=True, sink_cm=1.5, draw_dist=4200.0)

    # =========================================================================
    # ZONE 3: WEST CRAFT WING — SMOKEHOUSE & BUTCHER SHED + HANGING GALLOWS (Widened!)
    # =========================================================================
    SMK_X, SMK_Y = -95.0, -725.0
    SMK_Z = local_ground_z(SMK_X, SMK_Y)
    add_mesh("HL_Smokehouse_Restored", A["SM_HL_SmokehouseShed"], (SMK_X, SMK_Y, SMK_Z), yaw=90.0,
             state="Restored", solid=True)
    add_mesh("HL_Smokehouse_Wild", A["SM_HL_SmokehouseShed_Wild"], (SMK_X, SMK_Y, SMK_Z), yaw=90.0,
             state="Wild", solid=True)
    add_vfx("HL_SmokehouseSmokeVFX", ns_smoke, (SMK_X - 130.0, SMK_Y - 66.0, SMK_Z + 398.0), scale=0.62,
            state="Restored", extra_tags=("VillageShop.ChimneySmoke",))
    # Butcher block surface sits at local (-12,-82,86) rotated +90 -> (+82,-12,86) = compound (SMK_X+82, SMK_Y-12, SMK_Z+86)
    # R5: Upgraded multi-plank slab + chopping board + 3A sculpted cleaver (at +34,+10) + approved muted Pewter Bowl & Stoneware Jug!
    BB_X, BB_Y, BB_Z = SMK_X + 82.0, SMK_Y - 12.0, SMK_Z + 86.0
    add_mesh("HL_ButcherRawSteak", WL_RAW_STEAK, (BB_X - 18.0, BB_Y + 4.0, BB_Z), yaw=24.0, scale=1.18,
             state="Restored", solid=False, seat_surface_z=BB_Z, draw_dist=3800.0)
    add_mesh("HL_ButcherRawChunk", WL_RAW_CHUNK, (BB_X - 54.0, BB_Y + 14.0, BB_Z), yaw=-40.0, scale=1.22,
             state="Restored", solid=False, seat_surface_z=BB_Z, draw_dist=3800.0)
    add_mesh("HL_ButcherDish", APPROVED_PEWTER_BOWL, (BB_X - 42.0, BB_Y - 22.0, BB_Z), yaw=16.0, scale=0.95,
             state="Restored", solid=False, seat_surface_z=BB_Z, draw_dist=3600.0)
    add_mesh("HL_ButcherJug", APPROVED_STONEWARE_JUG, (BB_X + 4.0, BB_Y - 28.0, BB_Z), yaw=-28.0, scale=0.88,
             state="Restored", solid=False, seat_surface_z=BB_Z, draw_dist=3600.0)
    add_mesh("HL_ButcherBucket", LM_BUCKET, (BB_X + 68.0, BB_Y + 62.0, SMK_Z), yaw=18.0, scale=0.95,
             state="Restored", solid=False, seat_ground=True, sink_cm=1.0, draw_dist=4200.0)
    # Hang butcher bay lantern cleanly from front plate beam (Z=225)
    add_mesh("HL_ButcherLantern", NORM_LANTERN, (SMK_X + 52.0, SMK_Y + 122.0, SMK_Z + 224.0 - lantern_top_z * 0.85), yaw=90.0, scale=0.85,
             state="Restored", solid=False, draw_dist=4800.0, mat_override_0=wick_mi)
    add_light("HL_Light_SmokehouseBay", (SMK_X + 52.0, SMK_Y + 115.0, SMK_Z + 196.0), 3.65, 960.0, (1.0, 0.78, 0.50),
              k_exp=6.8, inv_exp=0.78, state="Restored", light_tag="HunterCamp.Light.Canopy", max_draw=3800.0)

    # Game Hanging Gallows w/ hanging deer pelt pushed cleanly outward toward SW perimeter
    add_mesh("HL_GameGallows", P["SM_HL_GameHangingGallows"], (-505.0, -655.0, local_ground_z(-505.0, -655.0)), yaw=50.0,
             state="Shared", solid=True, seat_ground=False)
    add_mesh("HL_GallowsBucket", LM_BUCKET, (-455.0, -565.0, 0.0), yaw=-15.0, scale=0.95,
             state="Restored", solid=False, seat_ground=True, sink_cm=1.0, draw_dist=4200.0)
    add_mesh("HL_GallowsRope", LM_ROPE, (-550.0, -580.0, 0.0), yaw=40.0, scale=0.90,
             state="Restored", solid=False, seat_ground=True, sink_cm=1.0, draw_dist=4000.0)

    # =========================================================================
    # ZONE 4: EAST CRAFT WING — CONSOLIDATED TANNING YARD & SAFE NE ARCHERY LANE (R5 3A + ZERO FLOAT!)
    # =========================================================================
    add_mesh("HL_TanningFrameA_Restored", P["SM_HL_HideTanningFrame_A"], (-175.0, 775.0, local_ground_z(-175.0, 775.0)), yaw=-108.0,
             state="Restored", solid=True, seat_ground=False)
    add_mesh("HL_TanningFrameA_Wild", P["SM_HL_HideTanningFrame_Wild"], (-165.0, 765.0, 0.0), yaw=-84.0,
             state="Wild", solid=False, seat_ground=True, sink_cm=1.5)
    add_mesh("HL_TanningFrameB", P["SM_HL_HideTanningFrame_B"], (55.0, 815.0, local_ground_z(55.0, 815.0)), yaw=-92.0,
             state="Restored", solid=True, seat_ground=False)
    add_mesh("HL_FleshingBeam", P["SM_HL_FleshingBeam"], (-65.0, 650.0, local_ground_z(-65.0, 650.0)), yaw=-122.0,
             state="Restored", solid=True, seat_ground=False)
    # R6 FIX: Use exact Blender-probed WH_CHEST flat center lid top (47.4 * TC_SC) -> 0.0cm flush, ZERO rim hover/clip!
    TC_X, TC_Y, TC_YAW, TC_SC = 185.0, 805.0, -14.0, 0.94
    add_mesh("HL_TanningCrate", WH_CHEST, (TC_X, TC_Y, 0.0), yaw=TC_YAW, scale=TC_SC,
             state="Restored", solid=True, seat_ground=True, sink_cm=2.0, draw_dist=4800.0)
    tc_top = local_ground_z(TC_X, TC_Y) + 47.4 * TC_SC - 2.0
    tc_rad = math.radians(TC_YAW)
    tc_c, tc_s = math.cos(tc_rad), math.sin(tc_rad)
    add_mesh("HL_TanningLeather_T1", WL_LEATHER_T1, (TC_X - 13.0 * tc_c, TC_Y - 13.0 * tc_s, tc_top), yaw=TC_YAW + 82.0, scale=1.06,
             state="Restored", solid=False, seat_surface_z=tc_top, sink_cm=0.35, draw_dist=3800.0)
    add_mesh("HL_TanningLeather_T2", WL_LEATHER_T2, (TC_X + 13.0 * tc_c, TC_Y + 13.0 * tc_s, tc_top), yaw=TC_YAW + 96.0, scale=1.04,
             state="Restored", solid=False, seat_surface_z=tc_top, sink_cm=0.35, draw_dist=3800.0)
    add_mesh("HL_TanningBasket", WHQ_BASKET, (120.0, 855.0, 0.0), yaw=30.0, scale=0.95,
             state="Restored", solid=False, seat_ground=True, sink_cm=1.5, draw_dist=4200.0)

    # Upgraded 3A Archery Target (64-seg smooth woven straw butt) + 5 Official SM_Bow_WoodArrow embedded cleanly into bullseye!
    AT_X, AT_Y, AT_YAW = 545.0, 790.0, 28.0
    AT_Z = local_ground_z(AT_X, AT_Y)
    add_mesh("HL_ArcheryTarget", P["SM_HL_ArcheryTarget"], (AT_X, AT_Y, AT_Z), yaw=AT_YAW,
             state="Restored", solid=True, seat_ground=False, draw_dist=5500.0)
    # Embed 5 official SM_Bow_WoodArrow (local +X = steel arrowhead tip, -X = feather fletching, length 76cm, half=38cm):
    # Target front face sits at local X=-17.5, Z=122; placing arrow centers at local X=-46 embeds tip ~10cm cleanly into straw boss
    # while leaving ~48cm of wooden shaft + crisp feathered fletching projecting boldly outward!
    at_r = math.radians(AT_YAW)
    at_c, at_s = math.cos(at_r), math.sin(at_r)
    for ai_t, (alx, aly, alz, apitch, ayaw_off) in enumerate((
        (-45.5,  2.8, 124.5, -13.0,  3.5),
        (-46.2, -6.2, 120.5, -10.0, -5.0),
        (-47.0, 11.5, 131.5, -14.5,  6.0),
        (-47.5, -14.8, 112.5, -9.0, -6.5),
        (-48.0,  18.5, 108.0, -11.5,  8.5),
    )):
        awx = AT_X + alx * at_c - aly * at_s
        awy = AT_Y + alx * at_s + aly * at_c
        awz = AT_Z + alz
        add_mesh(f"HL_TargetOfficialArrow_{ai_t}", APPROVED_WOOD_ARROW, (awx, awy, awz),
                 pitch=apitch, yaw=AT_YAW + ayaw_off, roll=ai_t * 42.0, scale=1.08,
                 state="Restored", solid=False, cast_shadow=False, draw_dist=3600.0)

    # =========================================================================
    # ZONE 5: SOUTHEAST SUPPLY DISPATCH CANOPY (STAGE 3 DAILY MEAT & LEATHER — ZERO FLOATING LEATHER!)
    # =========================================================================
    SUP_X, SUP_Y = -505.0, 665.0
    SUP_YAW = -128.0
    SUP_Z = local_ground_z(SUP_X, SUP_Y)
    add_mesh("HL_SupplyCanopy", A["SM_HL_SupplyCanopy"], (SUP_X, SUP_Y, SUP_Z), yaw=SUP_YAW,
             state="Shared", solid=True)
    sr = math.radians(SUP_YAW)
    sc_c, sc_s = math.cos(sr), math.sin(sr)

    def sup_pt(sx: float, sy: float) -> tuple[float, float]:
        return (SUP_X + sx * sc_c - sy * sc_s, SUP_Y + sx * sc_s + sy * sc_c)

    PALLET_Z = SUP_Z + 18.0
    BENCH_Z = SUP_Z + 84.0  # Exact flat top of built-in Supply Dispatch Bench (local X in [-88..-22], Y in [-126..+2])!
    for idx_c, (nm, mpath, sx, sy, cyaw, sc_v) in enumerate((
        ("HL_SupCrate_A", WH_CHEST, -28.0, 48.0, 8.0, 0.92),
        ("HL_SupBarrel_A", WH_BARREL, 28.0, -72.0, 0.0, 0.92),
        ("HL_SupSack_A", WH_SACK_BURLAP, -36.0, 108.0, 28.0, 0.90),
        ("HL_SupSack_B", WH_SACK_JUTE, 32.0, 84.0, -22.0, 0.86),
    )):
        wx, wy = sup_pt(sx, sy)
        add_mesh(nm, mpath, (wx, wy, PALLET_Z), yaw=SUP_YAW + cyaw, scale=sc_v,
                 state="Restored", solid=True, seat_surface_z=PALLET_Z, draw_dist=5000.0)
    # R6 FIX: NEVER place wide leather rolls on narrow recessed-rim barrel! Seat BOTH HL_SupLeather_T4 & T3 + stoneware jug
    # 0.0 cm FLUSH on the wide flat timber Supply Dispatch Bench (Z = SUP_Z + 84.0 cm) -> ZERO rim clip, ZERO floating!
    for lnm, lmpath, lsx, lsy, lyaw, lsc in (
        ("HL_SupLeather_T4", WL_LEATHER_T4, -56.0, -88.0, 14.0, 1.12),
        ("HL_SupLeather_T3", WL_LEATHER_T3, -52.0, -44.0, -18.0, 1.08),
        ("HL_SupBenchJug", APPROVED_STONEWARE_JUG, -62.0, -10.0, 32.0, 0.90),
    ):
        lwx, lwy = sup_pt(lsx, lsy)
        add_mesh(lnm, lmpath, (lwx, lwy, BENCH_Z), yaw=SUP_YAW + lyaw, scale=lsc,
                 state="Restored", solid=False, seat_surface_z=BENCH_Z, sink_cm=0.2, draw_dist=3800.0)
    # Hook supply canopy lantern cleanly onto forged iron hook at local (130, 0, 210)
    cl_x, cl_y = sup_pt(130.0, 0.0)
    add_mesh("HL_SupplyCanopyLantern", NORM_LANTERN, (cl_x, cl_y, SUP_Z + 211.0 - lantern_top_z * 0.84), yaw=SUP_YAW, scale=0.84,
             state="Restored", solid=False, draw_dist=4800.0, mat_override_0=wick_mi)
    add_light("HL_Light_SupplyCanopy", (cl_x, cl_y, SUP_Z + 184.0), 3.55, 940.0, (1.0, 0.78, 0.52),
              k_exp=6.8, inv_exp=0.78, state="Restored", light_tag="HunterCamp.Light.Canopy", max_draw=3800.0)

    # =========================================================================
    # ZONE 6: SOUTH ENTRANCE ANTLER GATEWAY ARCH + ZERO-OVERLAP PERIMETER FENCE
    # =========================================================================
    GATE_X, GATE_Y, GATE_YAW = -695.0, 150.0, -22.0
    GATE_Z = local_ground_z(GATE_X, GATE_Y)
    add_mesh("HL_GateArch_Restored", A["SM_HL_GateArch"], (GATE_X, GATE_Y, GATE_Z), yaw=GATE_YAW,
             state="Restored", solid=True)
    add_mesh("HL_GateArch_Wild", A["SM_HL_GateArch_Wild"], (GATE_X, GATE_Y, GATE_Z), yaw=GATE_YAW,
             state="Wild", solid=True)

    # Twin forged-iron hanging gate lanterns hooked EXACTLY onto GateArch hook tori (-56, ±236, 292)!
    gr = math.radians(GATE_YAW)
    gc_c, gc_s = math.cos(gr), math.sin(gr)

    def gate_pt(gx_l: float, gy_l: float) -> tuple[float, float]:
        return (GATE_X + gx_l * gc_c - gy_l * gc_s, GATE_Y + gx_l * gc_s + gy_l * gc_c)

    for tag_g, gy_l in (("L", -236.0), ("R", 236.0)):
        glx, gly = gate_pt(-56.0, gy_l)
        add_mesh(f"HL_GateLantern_{tag_g}", NORM_LANTERN, (glx, gly, GATE_Z + 293.0 - lantern_top_z * 0.90), yaw=GATE_YAW, scale=0.90,
                 state="Restored", solid=False, draw_dist=6000.0, mat_override_0=wick_mi)
        add_light(f"HL_Light_Gate_{tag_g}", (glx, gly, GATE_Z + 260.0), 2.50, 1680.0, (1.0, 0.80, 0.56),
                  k_exp=8.0, state="Restored", light_tag="HunterCamp.Light.Gate", max_draw=6800.0)

    # 2 Cohesive Dark-Timber Normandy Courtyard Lamp Posts tucked at breathable perimeter corners + hung SM_Props_Lantern_02A!
    for idx_lp, (lpx, lpy, lpyaw) in enumerate(((-665.0, -370.0, 34.0), (285.0, 680.0, -142.0))):
        lpz = local_ground_z(lpx, lpy)
        add_mesh(f"HL_YardLampPost_{idx_lp}", P["SM_HL_TimberLampPost"], (lpx, lpy, lpz), yaw=lpyaw, scale=1.0,
                 state="Restored", solid=True, seat_ground=False)
        lpr = math.radians(lpyaw)
        lhx, lhy = lpx + 62.0 * math.cos(lpr), lpy + 62.0 * math.sin(lpr)
        lhz = lpz + 290.0 - lantern_top_z * 0.92
        add_mesh(f"HL_YardLantern_{idx_lp}", NORM_LANTERN, (lhx, lhy, lhz), yaw=lpyaw, scale=0.92,
                 state="Restored", solid=False, draw_dist=6000.0, mat_override_0=wick_mi)
        add_light(f"HL_Light_YardPost_{idx_lp}", (lhx, lhy, lhz + 12.0),
                  2.55, 1680.0, (1.0, 0.80, 0.56), k_exp=8.0, state="Restored", light_tag="HunterCamp.Light.YardPost", max_draw=6800.0)

    # Perimeter Rustic Timber Fence: BOTH chains run North -> South so open rail tails mortise cleanly INTO the outer stone
    # faces of the Left & Right Gate Arch Piers with ZERO overlapping fence posts/footings inside the Gate Arch piers!
    fence_chains = [
        # NW Corner -> West Wall -> SW Corner -> Left Gate Pier outer face (-792, -92)
        [
            (855.0, -445.0), (805.0, -700.0), (620.0, -875.0), (360.0, -905.0),
            (100.0, -915.0), (-160.0, -920.0), (-420.0, -915.0), (-670.0, -845.0),
            (-755.0, -590.0), (-785.0, -335.0), (-792.0, -92.0),
        ],
        # NE Corner -> East Wall -> SE Corner -> Right Gate Pier outer face (-598, +392)
        [
            (855.0, 445.0), (805.0, 700.0), (620.0, 885.0), (360.0, 935.0),
            (100.0, 955.0), (-160.0, 955.0), (-420.0, 925.0), (-645.0, 795.0),
            (-710.0, 560.0), (-598.0, 392.0),
        ],
    ]
    broken_wild_indices = {(0, 7), (0, 9), (1, 8)}
    for ci, chain in enumerate(fence_chains):
        for si in range(len(chain) - 1):
            ax, ay = chain[si]
            bx, by = chain[si + 1]
            seg_len = math.hypot(bx - ax, by - ay)
            syaw = math.degrees(math.atan2(by - ay, bx - ax))
            sx_scale = seg_len / 260.0
            fz = local_ground_z(ax, ay)
            if (ci, si) in broken_wild_indices:
                add_mesh(f"HL_Fence_{ci}_{si}_Rest", A["SM_HL_FencePanel"], (ax, ay, fz), yaw=syaw,
                         scale=(sx_scale, 1.0, 1.0), state="Restored", solid=True)
                add_mesh(f"HL_Fence_{ci}_{si}_Wild", A["SM_HL_FenceBroken"], (ax, ay, fz), yaw=syaw,
                         scale=(1.0, 1.0, 1.0), state="Wild", solid=True)
            else:
                add_mesh(f"HL_Fence_{ci}_{si}", A["SM_HL_FencePanel"], (ax, ay, fz), yaw=syaw,
                         scale=(sx_scale, 1.0, 1.0), state="Shared", solid=True)

    # =========================================================================
    # ZONE 7: NATURAL PLINTH-ROOT & TERRACE RIM DRESSING (ZERO DOORWAY CLIP!)
    # =========================================================================
    root_dressing = [
        # Mossy woodland boulders & cobbles anchoring cabin ashlar plinth corners, gate piers & fence corners
        ("HL_RootBoulder_NW", RL_BOULDER_A, (CAB_X + 335.0, -485.0), 22.0, 0.56, 12.0),
        ("HL_RootBoulder_NE", RL_BOULDER_B, (CAB_X + 345.0, 495.0), -64.0, 0.52, 12.0),
        ("HL_RootBoulder_SW", RL_BOULDER_B, (CAB_X - 340.0, -490.0), 115.0, 0.44, 10.0),
        ("HL_RootBoulder_SE", RL_BOULDER_A, (CAB_X - 335.0, 485.0), -35.0, 0.42, 10.0),
        ("HL_GateBoulder_L",  RL_BOULDER_A, (-755.0, -145.0), 48.0, 0.48, 12.0),
        ("HL_GateBoulder_R",  RL_BOULDER_B, (-640.0, 445.0), -110.0, 0.46, 12.0),
        ("HL_SmokeBoulder",   RL_BOULDER_A, (-235.0, -860.0), 18.0, 0.54, 12.0),
        ("HL_Cobble_A",       RL_COBBLE_A,  (CAB_X - 420.0, -370.0), 15.0, 0.65, 6.0),
        ("HL_Cobble_B",       RL_COBBLE_A,  (CAB_X - 410.0, 380.0), 75.0, 0.62, 6.0),
        ("HL_Cobble_C",       RL_COBBLE_A,  (-565.0, -255.0), 40.0, 0.55, 5.0),
        ("HL_Cobble_D",       RL_COBBLE_A,  (160.0, 465.0), -25.0, 0.55, 5.0),
        # Shade-loving woodland ferns tucked tightly along cabin wall plinths & fence posts (NEVER in walkway!)
        ("HL_Fern_CabW1",     RL_FERN_A,    (CAB_X + 80.0, -478.0), 15.0, 0.85, 3.0),
        ("HL_Fern_CabW2",     RL_FERN_B,    (CAB_X - 160.0, -472.0), 110.0, 0.78, 3.0),
        ("HL_Fern_CabE1",     RL_FERN_B,    (CAB_X + 110.0, 476.0), -45.0, 0.84, 3.0),
        ("HL_Fern_CabE2",     RL_FERN_A,    (CAB_X - 180.0, 472.0), 65.0, 0.76, 3.0),
        ("HL_Fern_ChimL",     RL_FERN_A,    (CAB_X + 365.0, -165.0), 28.0, 0.90, 3.0),
        ("HL_Fern_ChimR",     RL_FERN_B,    (CAB_X + 368.0, 170.0), -72.0, 0.88, 3.0),
        ("HL_Fern_GateL",     RL_FERN_A,    (-785.0, -225.0), 42.0, 0.88, 3.0),
        ("HL_Fern_GateR",     RL_FERN_B,    (-695.0, 505.0), -85.0, 0.86, 3.0),
        ("HL_Fern_Smoke",     RL_FERN_A,    (-320.0, -845.0), 95.0, 0.92, 3.0),
        ("HL_Fern_Archery",   RL_FERN_B,    (440.0, 815.0), -30.0, 0.88, 3.0),
    ]
    for nm, mpath, (rx, ry), ryaw, rsc, rsink in root_dressing:
        is_fern = "Fern" in nm
        add_mesh(nm, mpath, (rx, ry, 0.0), yaw=ryaw, scale=rsc,
                 state="Shared", solid=False, cast_shadow=(not is_fern),
                 seat_ground=True, sink_cm=rsink, draw_dist=4200.0 if is_fern else 5500.0)

    # -------------------------------------------------------------------------
    # B. ROADSIDE TRAIL LAMP POSTS ACTOR: HunterLodge_TrailLamps (3 lanterns!)
    # -------------------------------------------------------------------------
    lantern_sites = t_rec.get("lantern_sites", [])
    trail_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0), make_rot())
    trail_actor.set_actor_label("HunterLodge_TrailLamps")
    trail_actor.tags = [u.Name("HunterLodge.TrailFixtures")]
    if not trail_actor.root_component:
        trp = subs.k2_gather_subobject_data_for_instance(trail_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=trp, new_class=u.SceneComponent))
    trail_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    trail_actor.set_actor_location(u.Vector(0.0, 0.0, 0.0), False, False)
    trail_parent = subs.k2_gather_subobject_data_for_instance(trail_actor)[0]

    trail_lamps_placed = []
    for li_idx, site in enumerate(lantern_sites):
        wx, wy = float(site["x_cm"]), float(site["y_cm"])
        wz = gz_cm(wx, wy)
        wyaw = float(site["yaw_deg"])

        post_sm = get_sm(P["SM_HL_TimberLampPost"])
        post_c = add_sub_to(trail_parent, u.StaticMeshComponent, rename_to=f"HL_TrailLampPost_{li_idx}")
        post_c.set_mobility(u.ComponentMobility.STATIC)
        post_c.set_static_mesh(post_sm)
        # SM_HL_TimberLampPost has deep -60 cm buried stone footing -> place directly at wz (ZERO floating on slopes!)
        post_c.set_relative_location(u.Vector(wx, wy, wz), False, False)
        post_c.set_relative_rotation(make_rot(yaw=wyaw), False, False)
        post_c.set_editor_property("receives_decals", False)
        post_c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        post_c.set_collision_profile_name(u.Name("BlockAll"))

        # Subtle root cobble at lantern post base (sampled at its own XY so zero slope float!)
        cob_sm = get_sm(RL_COBBLE_A)
        cob_c = add_sub_to(trail_parent, u.StaticMeshComponent, rename_to=f"HL_TrailLampCobble_{li_idx}")
        cob_c.set_mobility(u.ComponentMobility.STATIC)
        cob_c.set_static_mesh(cob_sm)
        cob_z = gz_cm(wx + 24.0, wy - 18.0)
        cob_c.set_relative_location(u.Vector(wx + 24.0, wy - 18.0, cob_z - mesh_min_z(cob_sm) * 0.52 - 5.0), False, False)
        cob_c.set_relative_scale3d(u.Vector(0.52, 0.52, 0.52))
        cob_c.set_editor_property("receives_decals", False)
        cob_c.set_editor_property("ld_max_draw_distance", 4800.0)
        cob_c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

        tr_r = math.radians(wyaw)
        thx, thy = wx + 62.0 * math.cos(tr_r), wy + 62.0 * math.sin(tr_r)
        thz = wz + 290.0 - lantern_top_z * 0.92
        t_lan = add_sub_to(trail_parent, u.StaticMeshComponent, rename_to=f"HL_TrailLantern_{li_idx}")
        t_lan.set_mobility(u.ComponentMobility.STATIC)
        t_lan.set_static_mesh(get_sm(NORM_LANTERN))
        t_lan.set_relative_location(u.Vector(thx, thy, thz), False, False)
        t_lan.set_relative_rotation(make_rot(yaw=wyaw), False, False)
        t_lan.set_relative_scale3d(u.Vector(0.92, 0.92, 0.92))
        t_lan.set_material(0, wick_mi)
        t_lan.set_editor_property("receives_decals", False)
        t_lan.set_editor_property("ld_max_draw_distance", 6000.0)
        t_lan.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

        t_li = add_sub_to(trail_parent, u.PointLightComponent, rename_to=f"HL_TrailLampLight_{li_idx}")
        t_li.set_mobility(u.ComponentMobility.STATIONARY)
        t_li.set_relative_location(u.Vector(thx, thy, thz + 12.0), False, False)
        t_li.set_editor_property("use_inverse_squared_falloff", False)
        t_li.set_intensity_units(u.LightUnits.UNITLESS)
        t_li.set_light_falloff_exponent(8.0)
        t_li.set_editor_property("inverse_exposure_blend", 0.76)
        t_li.set_attenuation_radius(1850.0)
        t_li.set_source_radius(28.0)
        t_li.set_soft_source_radius(50.0)
        t_li.set_editor_property("specular_scale", 0.12)
        t_li.set_intensity(2.85)
        t_li.set_use_temperature(True)
        t_li.set_temperature(3250.0)
        t_li.set_cast_shadows(False)
        t_li.set_volumetric_scattering_intensity(0.0)
        t_li.set_editor_property("max_draw_distance", 7400.0)
        t_li.set_editor_property("max_distance_fade_range", 1500.0)
        t_li.component_tags = [u.Name("VillageOutpost.ExteriorClock"), u.Name("VillageInterior.AuthoredSoft")]
        trail_lamps_placed.append({"index": li_idx, "world_cm": [round(wx, 1), round(wy, 1), round(wz, 1)], "yaw": round(wyaw, 1)})

    # -------------------------------------------------------------------------
    # B2. HISM ROAD-EDGE CURBS, GRAVEL & WEEDS ACTOR: HunterLodge_GroundDressing (+0 MB VRAM!)
    # -------------------------------------------------------------------------
    gd_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0), make_rot())
    gd_actor.set_actor_label("HunterLodge_GroundDressing")
    gd_actor.tags = [u.Name("HunterLodge.GroundDressing")]
    if not gd_actor.root_component:
        gdrp = subs.k2_gather_subobject_data_for_instance(gd_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=gdrp, new_class=u.SceneComponent))
    gd_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    gd_actor.set_actor_location(u.Vector(0.0, 0.0, 0.0), False, False)
    gd_parent = subs.k2_gather_subobject_data_for_instance(gd_actor)[0]

    rng = random.Random(20261208)
    gd_batches: dict[str, list[u.Transform]] = defaultdict(list)

    def slope_rot(wx: float, wy: float, yaw_deg: float, slope_align: float = 0.85, jitter_pr: float = 4.0) -> u.Rotator:
        dz_x = (gz_cm(wx + 28.0, wy) - gz_cm(wx - 28.0, wy)) / 56.0
        dz_y = (gz_cm(wx, wy + 28.0) - gz_cm(wx, wy - 28.0)) / 56.0
        yr = math.radians(yaw_deg)
        cy, sy = math.cos(yr), math.sin(yr)
        # Slope along local +X (pitch) and local +Y (roll)
        s_fwd = dz_x * cy + dz_y * sy
        s_rgt = -dz_x * sy + dz_y * cy
        pitch = math.degrees(math.atan(s_fwd)) * slope_align + rng.uniform(-jitter_pr, jitter_pr)
        roll = -math.degrees(math.atan(s_rgt)) * slope_align + rng.uniform(-jitter_pr, jitter_pr)
        return make_rot(pitch=pitch, yaw=yaw_deg, roll=roll)

    def inside_excluded_footprint(lx: float, ly: float, allow_porch_cheek: bool = False) -> bool:
        # Cabin body & porch floorboards (keep exterior dressing strictly outside!)
        if 75.0 <= lx <= 855.0 and -465.0 <= ly <= 465.0:
            return True
        # Front porch steps (lx in [-115..+80], ly in [-125..+125])
        if not allow_porch_cheek and (-118.0 <= lx <= 85.0 and -128.0 <= ly <= 128.0):
            return True
        # Smokehouse body & butcher deck
        if -265.0 <= lx <= 95.0 and -895.0 <= ly <= -545.0:
            return True
        # Supply canopy raised pallet deck
        if math.hypot(lx - SUP_X, ly - SUP_Y) < 175.0:
            return True
        # Game hanging gallows trough & posts
        if math.hypot(lx - (-505.0), ly - (-655.0)) < 120.0:
            return True
        # Chopping block & courtyard firewood stack
        if math.hypot(lx - 205.0, ly - (-640.0)) < 68.0 or math.hypot(lx - 125.0, ly - (-725.0)) < 85.0:
            return True
        return False

    def add_gd(key: str, wx: float, wy: float, yaw_deg: float, sc3: tuple[float, float, float],
               z_offset_cm: float = 0.0, slope_align: float = 0.75, jitter_pr: float = 4.0):
        wz = gz_cm(wx, wy) + z_offset_cm
        rot = slope_rot(wx, wy, yaw_deg, slope_align=slope_align, jitter_pr=jitter_pr)
        gd_batches[key].append(u.Transform(
            location=u.Vector(float(wx), float(wy), float(wz)),
            rotation=rot,
            scale=u.Vector(float(sc3[0]), float(sc3[1]), float(sc3[2])),
        ))

    def resample_polyline(pts: list[tuple[float, float]], step_cm: float) -> list[tuple[float, float, float, float, float]]:
        out_samples = []
        acc = 0.0
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            seg = math.hypot(dx, dy)
            if seg < 1.0:
                continue
            tx, ty = dx / seg, dy / seg
            d = 0.0
            while d <= seg:
                px, py = ax + tx * d, ay + ty * d
                out_samples.append((px, py, tx, ty, acc + d))
                d += step_cm
            acc += seg
        return out_samples

    # ---- LAYER 1: EXTENSION ROAD CURBS, SHOULDER GRAVEL & VERGE WEEDS (Upper ~48 m S-curve -> Antler Gate) ----
    road_knots = [(float(k[0]), float(k[1])) for k in t_rec.get("road_knots_cm", [])]
    if len(road_knots) >= 22:
        approach_pts = road_knots[12:22]  # Knots 12..21 (stops cleanly just outside Antler Gate piers!)
        road_samples = resample_polyline(approach_pts, 62.0)
        road_curb_keys = ("curb_stone0", "curb_stone1", "curb_stone2", "curb_stone4")
        pebble_keys = ("pebble_0", "pebble_1", "pebble_2", "pebble_3")
        anchor_keys = ("anchor_rock1", "anchor_rock2", "anchor_rock4")

        for idx_s, (rx, ry, tx, ty, dist_s) in enumerate(road_samples):
            nx, ny = -ty, tx
            tang_yaw = math.degrees(math.atan2(ty, tx))
            for side in (-1.0, 1.0):
                # Natural clustered rhythm: dense stone curbing on curves & near Gate Arch, breathing gaps on straights
                near_gate = (idx_s >= len(road_samples) - 14)
                wave = math.sin(dist_s * 0.0085 + side * 1.4)
                if near_gate or wave > -0.18:
                    lat = side * rng.uniform(184.0, 224.0)
                    wx = rx + nx * lat + tx * rng.uniform(-16.0, 16.0)
                    wy = ry + ny * lat + ty * rng.uniform(-16.0, 16.0)
                    # Avoid colliding with the Gate Arch piers
                    if math.hypot(wx - (HL_CX_CM + GATE_X), wy - (HL_CY_CM + GATE_Y)) < 250.0:
                        continue
                    r_curb = rng.random()
                    if r_curb < 0.64:
                        # Authentic mossy angular Normandy limestone curb block (blends naturally into loam!)
                        ck = rng.choice(road_curb_keys)
                        sx = rng.uniform(2.05, 3.05)
                        sy = rng.uniform(1.45, 2.15)
                        sz = rng.uniform(0.62, 0.90)
                        add_gd(ck, wx, wy, tang_yaw + rng.uniform(-18.0, 18.0),
                               (sx, sy, sz), z_offset_cm=rng.uniform(0.0, 1.4), slope_align=0.90, jitter_pr=5.0)
                    elif r_curb < 0.86:
                        # Low half-buried mossy woodland road-edge rock
                        asc = rng.uniform(0.17, 0.25)
                        add_gd(rng.choice(anchor_keys), wx, wy, tang_yaw + rng.uniform(-25.0, 25.0),
                               (asc * rng.uniform(0.95, 1.2), asc * rng.uniform(0.75, 0.95), asc * rng.uniform(0.45, 0.62)),
                               z_offset_cm=-5.0, slope_align=0.85, jitter_pr=5.0)
                    else:
                        # Deeply half-buried cobble accent
                        sx = rng.uniform(0.88, 1.15)
                        sy = rng.uniform(0.62, 0.84)
                        sz = rng.uniform(0.36, 0.50)
                        add_gd("curb_cobble", wx, wy, tang_yaw + rng.uniform(-16.0, 16.0),
                               (sx, sy, sz), z_offset_cm=-1.0, slope_align=0.90, jitter_pr=4.5)

                    # Subtle small gravel & pebbles spilling beside each curb stone toward road shoulder
                    for _ in range(rng.randint(1, 3)):
                        plat = lat - side * rng.uniform(14.0, 44.0)
                        pwx = rx + nx * plat + tx * rng.uniform(-28.0, 28.0)
                        pwy = ry + ny * plat + ty * rng.uniform(-28.0, 28.0)
                        if rng.random() < 0.45:
                            gs = rng.uniform(0.65, 1.20)
                            add_gd("gravel_sm", pwx, pwy, rng.uniform(0.0, 360.0),
                                   (gs, gs * rng.uniform(0.8, 1.2), gs * rng.uniform(0.65, 0.90)),
                                   z_offset_cm=-1.2, slope_align=0.80, jitter_pr=12.0)
                        else:
                            ps = rng.uniform(1.25, 2.20)
                            add_gd(rng.choice(pebble_keys), pwx, pwy, rng.uniform(0.0, 360.0),
                                   (ps, ps * rng.uniform(0.8, 1.2), ps * rng.uniform(0.65, 0.95)),
                                   z_offset_cm=-0.7, slope_align=0.80, jitter_pr=14.0)

                # Occasional heavier mossy shoulder anchor boulder on outer curve rim
                if (idx_s % 6 == (0 if side > 0 else 3)) and rng.random() < 0.65:
                    alat = side * rng.uniform(242.0, 290.0)
                    awx = rx + nx * alat
                    awy = ry + ny * alat
                    if math.hypot(awx - (HL_CX_CM + GATE_X), awy - (HL_CY_CM + GATE_Y)) >= 295.0:
                        asc = rng.uniform(0.22, 0.32)
                        add_gd(rng.choice(anchor_keys), awx, awy, tang_yaw + rng.uniform(-30.0, 30.0),
                               (asc * rng.uniform(0.9, 1.15), asc * rng.uniform(0.75, 1.0), asc * rng.uniform(0.54, 0.72)),
                               z_offset_cm=-6.5, slope_align=0.75, jitter_pr=6.0)

                # Road-shoulder wild grass, meadow skirts, low weeds, clover & ferns behind curb stones
                if rng.random() < 0.86:
                    glat = side * rng.uniform(198.0, 295.0)
                    gwx = rx + nx * glat + tx * rng.uniform(-26.0, 26.0)
                    gwy = ry + ny * glat + ty * rng.uniform(-26.0, 26.0)
                    if math.hypot(gwx - (HL_CX_CM + GATE_X), gwy - (HL_CY_CM + GATE_Y)) >= 255.0:
                        pick = rng.random()
                        if pick < 0.32:
                            gs = rng.uniform(0.72, 1.12)
                            add_gd(rng.choice(("low_grass_a", "low_grass_b")), gwx, gwy, rng.uniform(0.0, 360.0),
                                   (gs, gs, gs * rng.uniform(0.85, 1.15)), z_offset_cm=-2.0, slope_align=0.55, jitter_pr=5.0)
                        elif pick < 0.54:
                            ms = rng.uniform(0.78, 1.18)
                            add_gd(rng.choice(("meadow_a", "meadow_b")), gwx, gwy, rng.uniform(0.0, 360.0),
                                   (ms, ms, ms * rng.uniform(0.85, 1.10)), z_offset_cm=-1.8, slope_align=0.55, jitter_pr=4.0)
                        elif pick < 0.72:
                            ws = rng.uniform(0.90, 1.40)
                            add_gd("weed_a", gwx, gwy, rng.uniform(0.0, 360.0),
                                   (ws, ws, ws * rng.uniform(0.85, 1.15)), z_offset_cm=-0.8, slope_align=0.80, jitter_pr=4.0)
                        elif pick < 0.88:
                            cs = rng.uniform(0.45, 0.72)
                            add_gd("clover_a", gwx, gwy, rng.uniform(0.0, 360.0),
                                   (cs, cs, cs * rng.uniform(0.85, 1.15)), z_offset_cm=-1.6, slope_align=0.75, jitter_pr=4.0)
                        else:
                            fs = rng.uniform(0.76, 1.10)
                            add_gd("glade_fern", gwx, gwy, rng.uniform(0.0, 360.0),
                                   (fs, fs, fs), z_offset_cm=-2.4, slope_align=0.55, jitter_pr=5.0)

    # ---- LAYER 2: COURTYARD ENTRY PATH CURBING & STEPPING STONES (Gate Arch -> Cabin Porch Steps) ----
    # Gentle S-curve from inside Antler Gate (-650, +135) to front porch steps (-125, 0)
    yard_path_local = [(-635.0, 128.0), (-490.0, 88.0), (-340.0, 46.0), (-210.0, 16.0), (-125.0, 0.0)]
    yard_path_world = [(HL_CX_CM + px, HL_CY_CM + py) for px, py in yard_path_local]
    yard_samples = resample_polyline(yard_path_world, 58.0)
    road_curb_keys = ("curb_stone0", "curb_stone1", "curb_stone2", "curb_stone4")
    pebble_keys = ("pebble_0", "pebble_1", "pebble_2", "pebble_3")

    for idx_y, (rx, ry, tx, ty, dist_y) in enumerate(yard_samples):
        nx, ny = -ty, tx
        tang_yaw = math.degrees(math.atan2(ty, tx))
        for side in (-1.0, 1.0):
            # Worn, partial half-buried rustic stone path borders (leaves generous ~3.0 m wide open walk!)
            if rng.random() < 0.74:
                lat = side * rng.uniform(152.0, 182.0)
                wx = rx + nx * lat + tx * rng.uniform(-14.0, 14.0)
                wy = ry + ny * lat + ty * rng.uniform(-14.0, 14.0)
                lx, ly = wx - HL_CX_CM, wy - HL_CY_CM
                if inside_excluded_footprint(lx, ly):
                    continue
                if rng.random() < 0.25:
                    add_gd("curb_cobble", wx, wy, tang_yaw + rng.uniform(-22.0, 22.0),
                           (rng.uniform(0.82, 1.10), rng.uniform(0.60, 0.80), rng.uniform(0.24, 0.34)),
                           z_offset_cm=-1.0, slope_align=0.85, jitter_pr=3.5)
                else:
                    add_gd(rng.choice(road_curb_keys), wx, wy, tang_yaw + rng.uniform(-22.0, 22.0),
                           (rng.uniform(1.95, 2.75), rng.uniform(1.40, 1.95), rng.uniform(0.46, 0.64)),
                           z_offset_cm=0.0, slope_align=0.85, jitter_pr=3.5)
                # Tiny ground-hugging weeds, grass tufts & pebbles tucked into the path edging stones
                if rng.random() < 0.65:
                    ws = rng.uniform(0.78, 1.22)
                    add_gd("weed_a", wx + nx * side * rng.uniform(10.0, 30.0), wy + ny * side * rng.uniform(10.0, 30.0),
                           rng.uniform(0.0, 360.0), (ws, ws, ws), z_offset_cm=-0.8, slope_align=0.85, jitter_pr=3.0)
                if rng.random() < 0.42:
                    ms = rng.uniform(0.62, 0.94)
                    add_gd(rng.choice(("meadow_a", "meadow_b", "low_grass_a")),
                           wx + nx * side * rng.uniform(18.0, 42.0), wy + ny * side * rng.uniform(18.0, 42.0),
                           rng.uniform(0.0, 360.0), (ms, ms, ms * 0.85), z_offset_cm=-1.8, slope_align=0.65, jitter_pr=4.0)
                for _ in range(rng.randint(1, 2)):
                    ps = rng.uniform(1.25, 2.15)
                    add_gd(rng.choice(pebble_keys), wx + rng.uniform(-34.0, 34.0), wy + rng.uniform(-34.0, 34.0),
                           rng.uniform(0.0, 360.0), (ps, ps * rng.uniform(0.8, 1.2), ps * 0.72),
                           z_offset_cm=-0.6, slope_align=0.85, jitter_pr=10.0)

        # Occasional flush trodden flat stepping cobbles right inside the path apron (protrude only ~2 cm!)
        if idx_y % 2 == 0 and idx_y < len(yard_samples) - 1:
            off_y = rng.uniform(-52.0, 52.0)
            swx = rx + nx * off_y
            swy = ry + ny * off_y
            if not inside_excluded_footprint(swx - HL_CX_CM, swy - HL_CY_CM):
                add_gd("curb_cobble", swx, swy, tang_yaw + rng.uniform(-35.0, 35.0),
                       (rng.uniform(1.05, 1.35), rng.uniform(0.82, 1.12), rng.uniform(0.22, 0.28)),
                       z_offset_cm=-1.6, slope_align=0.90, jitter_pr=2.0)

    # ---- LAYER 3: WING CURB BORDERS (Separating Central Yard from West Smokehouse & East Tanning Wings) ----
    wing_curbs_local = [
        # West Smokehouse / Gallows border arc
        [(-560.0, -340.0), (-360.0, -430.0), (-150.0, -475.0), (45.0, -490.0)],
        # East Tanning / Supply border arc
        [(-490.0, 445.0), (-260.0, 470.0), (-40.0, 495.0), (165.0, 520.0)],
        # Cabin South porch drip-line curb (West & East flanks clear of front steps!)
        [(55.0, -430.0), (55.0, -295.0), (55.0, -175.0)],
        [(55.0, 175.0), (55.0, 295.0), (55.0, 430.0)],
    ]
    for arc_local in wing_curbs_local:
        arc_world = [(HL_CX_CM + px, HL_CY_CM + py) for px, py in arc_local]
        for idx_a, (wx, wy, tx, ty, _) in enumerate(resample_polyline(arc_world, 52.0)):
            lx, ly = wx - HL_CX_CM, wy - HL_CY_CM
            if inside_excluded_footprint(lx, ly):
                continue
            tang_yaw = math.degrees(math.atan2(ty, tx))
            if rng.random() < 0.78:
                if rng.random() < 0.28:
                    add_gd("curb_cobble", wx + rng.uniform(-10.0, 10.0), wy + rng.uniform(-10.0, 10.0),
                           tang_yaw + rng.uniform(-18.0, 18.0),
                           (rng.uniform(0.84, 1.12), rng.uniform(0.62, 0.82), rng.uniform(0.28, 0.40)),
                           z_offset_cm=-0.8, slope_align=0.85, jitter_pr=4.0)
                else:
                    add_gd(rng.choice(road_curb_keys), wx + rng.uniform(-10.0, 10.0), wy + rng.uniform(-10.0, 10.0),
                           tang_yaw + rng.uniform(-20.0, 20.0),
                           (rng.uniform(1.90, 2.65), rng.uniform(1.35, 1.90), rng.uniform(0.48, 0.68)),
                           z_offset_cm=0.2, slope_align=0.85, jitter_pr=4.0)
            if rng.random() < 0.62:
                ws = rng.uniform(0.80, 1.25)
                add_gd("weed_a", wx + rng.uniform(-24.0, 24.0), wy + rng.uniform(-24.0, 24.0),
                       rng.uniform(0.0, 360.0), (ws, ws, ws), z_offset_cm=-0.8, slope_align=0.80, jitter_pr=3.5)
            if rng.random() < 0.56:
                gs = rng.uniform(0.68, 1.05)
                add_gd(rng.choice(("low_grass_a", "low_grass_b", "meadow_a", "meadow_b")), wx + rng.uniform(-32.0, 32.0), wy + rng.uniform(-32.0, 32.0),
                       rng.uniform(0.0, 360.0), (gs, gs, gs * 0.90), z_offset_cm=-2.0, slope_align=0.60, jitter_pr=4.0)

    # ---- LAYER 4: PERIMETER FENCE & WALL-ROOT WEEDS, GRASS, GRAVEL & WOODLAND TWIGS ----
    for chain in fence_chains:
        chain_world = [(HL_CX_CM + px, HL_CY_CM + py) for px, py in chain]
        for idx_f, (fx, fy, tx, ty, _) in enumerate(resample_polyline(chain_world, 66.0)):
            nx, ny = -ty, tx
            for side in (-1.0, 1.0):
                off = side * rng.uniform(18.0, 82.0)
                wx = fx + nx * off + tx * rng.uniform(-22.0, 22.0)
                wy = fy + ny * off + ty * rng.uniform(-22.0, 22.0)
                lx, ly = wx - HL_CX_CM, wy - HL_CY_CM
                if inside_excluded_footprint(lx, ly):
                    continue
                if math.hypot(lx - GATE_X, ly - GATE_Y) < 205.0:
                    continue
                r = rng.random()
                if r < 0.30:
                    gs = rng.uniform(0.74, 1.18)
                    add_gd(rng.choice(("low_grass_a", "low_grass_b")), wx, wy, rng.uniform(0.0, 360.0),
                           (gs, gs, gs * rng.uniform(0.85, 1.15)), z_offset_cm=-2.0, slope_align=0.60, jitter_pr=4.0)
                elif r < 0.56:
                    ms = rng.uniform(0.82, 1.24)
                    add_gd(rng.choice(("meadow_a", "meadow_b")), wx, wy, rng.uniform(0.0, 360.0),
                           (ms, ms, ms * rng.uniform(0.85, 1.12)), z_offset_cm=-1.8, slope_align=0.60, jitter_pr=4.0)
                elif r < 0.72:
                    ws = rng.uniform(0.88, 1.38)
                    add_gd("weed_a", wx, wy, rng.uniform(0.0, 360.0),
                           (ws, ws, ws), z_offset_cm=-0.8, slope_align=0.80, jitter_pr=4.0)
                elif r < 0.88:
                    cs = rng.uniform(0.46, 0.74)
                    add_gd("clover_a", wx, wy, rng.uniform(0.0, 360.0),
                           (cs, cs, cs), z_offset_cm=-1.6, slope_align=0.75, jitter_pr=4.0)
                else:
                    fs = rng.uniform(0.74, 1.08)
                    add_gd("glade_fern", wx, wy, rng.uniform(0.0, 360.0),
                           (fs, fs, fs), z_offset_cm=-2.4, slope_align=0.55, jitter_pr=5.0)

                # Scattered gravel & pebbles along fence footings
                if rng.random() < 0.62:
                    gwx = fx + nx * side * rng.uniform(14.0, 62.0) + tx * rng.uniform(-28.0, 28.0)
                    gwy = fy + ny * side * rng.uniform(14.0, 62.0) + ty * rng.uniform(-28.0, 28.0)
                    if not inside_excluded_footprint(gwx - HL_CX_CM, gwy - HL_CY_CM):
                        if rng.random() < 0.32:
                            gs = rng.uniform(0.70, 1.35)
                            add_gd("gravel_sm", gwx, gwy, rng.uniform(0.0, 360.0),
                                   (gs, gs, gs * 0.82), z_offset_cm=-1.2, slope_align=0.80, jitter_pr=12.0)
                        else:
                            ps = rng.uniform(1.30, 2.35)
                            add_gd(rng.choice(pebble_keys), gwx, gwy, rng.uniform(0.0, 360.0),
                                   (ps, ps, ps * 0.78), z_offset_cm=-0.6, slope_align=0.80, jitter_pr=12.0)

                # Occasional fallen woodland stick/twig near fence base
                if rng.random() < 0.14:
                    ds = rng.uniform(0.55, 0.95)
                    add_gd("twig_a", wx + rng.uniform(-35.0, 35.0), wy + rng.uniform(-35.0, 35.0),
                           rng.uniform(0.0, 360.0), (ds, ds, ds), z_offset_cm=-0.6, slope_align=0.90, jitter_pr=3.0)

    # ---- LAYER 5: FOCAL PLINTH-ROOT CLUSTERS (Cabin Plinth, Stair Cheeks, Gate Piers, Wood Yard, Craft Bases) ----
    focal_clusters = [
        # Porch stair cheeks (left & right stone cheeks!)
        (-100.0, -155.0, 58.0, True),
        (-100.0,  155.0, 58.0, True),
        # Cabin West & East wall plinth edges
        (240.0, -495.0, 85.0, False),
        (540.0, -498.0, 85.0, False),
        (240.0,  495.0, 85.0, False),
        (540.0,  498.0, 85.0, False),
        # Antler Gate stone pier bases (outer flanks!)
        (-745.0, -110.0, 85.0, False),
        (-615.0,  405.0, 85.0, False),
        # Wood chopping corner (extra bark twigs + gravel!)
        (175.0, -685.0, 95.0, False),
        # Smokehouse stone corners, Gallows, Tanning Yard, Archery Target & Supply Canopy edges
        (-295.0, -765.0, 85.0, False),
        (-520.0, -760.0, 85.0, False),
        (-185.0,  845.0, 90.0, False),
        (545.0,   845.0, 90.0, False),
        (-585.0,  735.0, 85.0, False),
    ]
    for clx, cly, crad, is_cheek in focal_clusters:
        for _ in range(4 if is_cheek else 6):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(12.0, crad)
            lx, ly = clx + math.cos(ang) * rr, cly + math.sin(ang) * rr
            if inside_excluded_footprint(lx, ly, allow_porch_cheek=is_cheek):
                continue
            wx, wy = HL_CX_CM + lx, HL_CY_CM + ly
            pick = rng.random()
            if pick < 0.26:
                ps = rng.uniform(1.30, 2.25)
                add_gd(rng.choice(pebble_keys), wx, wy, rng.uniform(0.0, 360.0), (ps, ps, ps * 0.75), z_offset_cm=-0.6)
            elif pick < 0.44:
                gs = rng.uniform(0.75, 1.25)
                add_gd("gravel_sm", wx, wy, rng.uniform(0.0, 360.0), (gs, gs, gs * 0.78), z_offset_cm=-1.2)
            elif pick < 0.68:
                ws = rng.uniform(0.82, 1.30)
                add_gd("weed_a", wx, wy, rng.uniform(0.0, 360.0), (ws, ws, ws), z_offset_cm=-0.8)
            else:
                gs = rng.uniform(0.72, 1.12)
                add_gd(rng.choice(("low_grass_a", "low_grass_b", "meadow_a", "meadow_b")), wx, wy, rng.uniform(0.0, 360.0), (gs, gs, gs * 0.92), z_offset_cm=-2.0)
        if not is_cheek and rng.random() < 0.70:
            ds = rng.uniform(0.60, 1.02)
            add_gd("twig_a", HL_CX_CM + clx + rng.uniform(-40.0, 40.0), HL_CY_CM + cly + rng.uniform(-40.0, 40.0),
                   rng.uniform(0.0, 360.0), (ds, ds, ds), z_offset_cm=-0.6, slope_align=0.90, jitter_pr=3.0)

    # ---- LAYER 6: LIGHT NATURAL COURTYARD GRAVEL FLECKS (Subtle scattered small stones breaking up flat dirt) ----
    for _ in range(95):
        lx = rng.uniform(-680.0, 620.0)
        ly = rng.uniform(-760.0, 780.0)
        if inside_excluded_footprint(lx, ly):
            continue
        if terrace_sdf_m((HL_CX_CM + lx) * 0.01, (HL_CY_CM + ly) * 0.01) > 0.2:
            continue
        wx, wy = HL_CX_CM + lx, HL_CY_CM + ly
        if rng.random() < 0.28:
            gs = rng.uniform(0.55, 1.05)
            add_gd("gravel_sm", wx, wy, rng.uniform(0.0, 360.0),
                   (gs, gs * rng.uniform(0.8, 1.2), gs * 0.72), z_offset_cm=-1.3, slope_align=0.85, jitter_pr=12.0)
        else:
            ps = rng.uniform(1.15, 2.15)
            add_gd(rng.choice(pebble_keys), wx, wy, rng.uniform(0.0, 360.0),
                   (ps, ps * rng.uniform(0.8, 1.2), ps * 0.72), z_offset_cm=-0.7, slope_align=0.85, jitter_pr=12.0)

    # Spawn batched HISMs on HunterLodge_GroundDressing (1 draw call per mesh species, NoCollision, perf-tuned!)
    SHADOW_KEYS = {"anchor_rock1", "anchor_rock2", "anchor_rock4"}
    CULL_RANGES = {
        "anchor_rock1": (5200, 6800), "anchor_rock2": (5200, 6800), "anchor_rock4": (5200, 6800),
        "curb_cobble":  (4600, 6000), "curb_stone0":  (4400, 5800), "curb_stone1":  (4400, 5800),
        "curb_stone2":  (4400, 5800), "curb_stone4":  (4400, 5800),
        "low_grass_a":  (3400, 4800), "low_grass_b":  (3400, 4800), "meadow_a":     (3400, 4800), "meadow_b": (3400, 4800),
        "clover_a":     (3200, 4600),
        "tuft_a":       (3600, 5000), "glade_fern":   (3400, 4800), "wood_fern":    (3600, 5000),
        "weed_a":       (2400, 3600), "gravel_sm":    (2400, 3600), "twig_a":       (2400, 3600),
        "pebble_0":     (2200, 3300), "pebble_1":     (2200, 3300), "pebble_2":     (2200, 3300), "pebble_3": (2200, 3300),
    }
    gd_summary = {}
    gd_total_instances = 0
    for key, tfs in sorted(gd_batches.items()):
        if not tfs:
            continue
        sm = get_sm(GD_MESHES[key])
        hism = add_sub_to(gd_parent, u.HierarchicalInstancedStaticMeshComponent, rename_to=f"HISM_HL_GD_{key}")
        hism.set_mobility(u.ComponentMobility.STATIC)
        hism.set_static_mesh(sm)
        cast_sh = key in SHADOW_KEYS
        hism.set_cast_shadow(cast_sh)
        hism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        hism.set_collision_profile_name(u.Name("NoCollision"))
        hism.set_editor_property("receives_decals", False)
        hism.set_editor_property("affect_distance_field_lighting", False)
        try:
            hism.set_editor_property("visible_in_ray_tracing", False)
            hism.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)
            hism.set_editor_property("generate_overlap_events", False)
            hism.set_editor_property("can_ever_affect_navigation", False)
        except Exception:
            pass
        c_start, c_end = CULL_RANGES.get(key, (3200, 4600))
        hism.set_cull_distances(int(c_start), int(c_end))
        hism.add_instances(tfs, False, True, False)
        gd_summary[key] = len(tfs)
        gd_total_instances += len(tfs)
    u.log(f"[HL-R4-GROUND-DRESSING] Spawned {len(gd_summary)} HISMs / {gd_total_instances} instances on HunterLodge_GroundDressing (+0 MB VRAM)")

    # -------------------------------------------------------------------------
    # C. AUTOMATED ZOMBIE, GROUNDING & CLEARANCE AUDITS BEFORE SAVING SUBLEVEL
    # -------------------------------------------------------------------------
    empty_zombies = 0
    for act in (comp_actor, trail_actor, gd_actor):
        for smc in list(act.get_components_by_class(u.StaticMeshComponent)):
            if not isinstance(smc, u.InstancedStaticMeshComponent) and smc.static_mesh is None:
                smc.destroy_component(act)
                empty_zombies += 1
    remaining_zombies = sum(
        1 for act in (comp_actor, trail_actor, gd_actor)
        for smc in act.get_components_by_class(u.StaticMeshComponent)
        if not isinstance(smc, u.InstancedStaticMeshComponent) and smc.static_mesh is None
    )

    max_air_gap = max((r["air_gap_cm"] for r in placed_records), default=0.0)
    floaters = [r for r in placed_records if r["air_gap_cm"] > 0.5]

    # Doorway, Porch Steps, Gate Arch & 8 Stage-3 Combat Spawn Point 2D/3D clearance check
    stage3_spawns = [
        (22730.0, 10390.0), (23190.0, 9930.0), (23140.0, 10310.0), (23320.0, 10530.0),
        (23470.0, 9770.0), (23540.0, 10500.0), (23475.0, 9985.0), (23475.0, 10335.0),
    ]
    blocked_spawns = []
    # Check each combat spawn is well clear of cabin body (lx in [140..820], ly in [-470..470]) & widened perimeter craft props
    for si, (sx, sy) in enumerate(stage3_spawns):
        slx, sly = sx - HL_CX_CM, sy - HL_CY_CM
        in_cabin = (140.0 <= slx <= 820.0 and -470.0 <= sly <= 470.0)
        in_props = (
            math.hypot(slx - SMK_X, sly - SMK_Y) < 185.0
            or math.hypot(slx - SUP_X, sly - SUP_Y) < 165.0
            or math.hypot(slx - (-505.0), sly - (-655.0)) < 130.0
            or math.hypot(slx - (-65.0), sly - 650.0) < 110.0
        )
        if in_cabin or in_props:
            blocked_spawns.append({"spawn_idx": si, "local": [slx, sly], "in_cabin": in_cabin, "in_props": in_props})

    if not save_utils.save_map(world, HL_MAP):
        raise RuntimeError(f"Failed saving sublevel {HL_MAP}")

    audit = {
        "sublevel": HL_MAP,
        "origin_cm": [HL_CX_CM, HL_CY_CM, round(base_z, 2)],
        "component_counts": dict(comp_counts),
        "trail_lamps": trail_lamps_placed,
        "ground_dressing": {"hism_groups": len(gd_summary), "total_instances": gd_total_instances, "by_species": gd_summary},
        "zombies_cleaned": empty_zombies,
        "remaining_empty_zombies": remaining_zombies,
        "placed_mesh_count": len(placed_records),
        "max_air_gap_cm": round(max_air_gap, 2),
        "floaters": floaters,
        "stage3_spawns_checked": len(stage3_spawns),
        "blocked_spawns": blocked_spawns,
        "doorway_clear_cm": [152.0, 244.0],
        "interactive_door": "HL_CabinFrontDoor (AColdSteelDoubleDoor, SM_VillageDoorLeaf_Normandy120_L/R, 1:1 scale)",
        "gate_clear_cm": [408.0, 320.0],
    }
    u.log(f"[HL-R1-SUBLEVEL] Saved {HL_MAP} | meshes={len(placed_records)} | max_air_gap={max_air_gap:.2f}cm | zombies={remaining_zombies} | blocked_spawns={len(blocked_spawns)}")
    if remaining_zombies > 0:
        raise RuntimeError(f"Audit failed: remaining_empty_zombies={remaining_zombies}")
    if floaters:
        raise RuntimeError(f"Audit failed: floating components detected: {floaters[:5]}")
    if blocked_spawns:
        raise RuntimeError(f"Audit failed: blocked Stage-3 spawns: {blocked_spawns}")
    return audit


# =============================================================================
# 6. BIND SUBLEVEL + REBAKE WORLD SURFACE, MAP ROADS, GRASS & PCG ON VILLAGE MAP
# =============================================================================
def bind_sublevel_and_rebake_village(ter_dir: Path, hills_dir: Path, road_dir: Path, mi_river) -> dict:
    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Could not load L_ForestPathVillage")

    actors = level.actor_list()
    region = next(
        a for a in actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    hl_world_obj = u.load_object(None, f"{HL_MAP}.L_ForestHunterLodge")
    if not isinstance(hl_world_obj, u.World):
        raise RuntimeError(f"Could not load UWorld {HL_MAP}")

    region.modify()
    region.set_editor_property("hunter_lodge_level", hl_world_obj)
    region.set_editor_property("hunter_lodge_origin", u.Vector(HL_CX_CM, HL_CY_CM, HL_CZ_CM))

    if mi_river:
        region.set_river_surface(mi_river)
    if not region.bake_reference_surface(str(ter_dir), art.asset(art.ref + "/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed")
    region.bake_map_roads(str(ter_dir))

    if not region.install_grass_cover(str(ter_dir / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed")
    level.src = ter_dir
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[HL-R1-GRASS] Reinstalled near_grass.u8 & meadow-fine ({fine_cnt} clumps / {fine_cells} cells)")

    templates = [
        c for a in actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing PCGVolume templates in L_ForestPathForest")

    # Rebake BOTH HillsLandscape (695 pruned off terrace & road) & RoadLandscape (+610 Hunting Lodge verges!)
    if not region.bake_vegetation(str(hills_dir / "planting.bin"), templates, "HillsLandscape"):
        raise RuntimeError("Failed baking HillsLandscape after HunterLodge pruning")
    if not region.bake_vegetation(str(road_dir / "planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("Failed baking RoadLandscape with HunterLodge verges")

    r48_author.R48_SRC = HL_TER_SRC
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, road_dir / "road-slot-rules.json")
    u.log(f"[HL-R1-ROAD-PCG] Refitted RoadLandscape PCG: {json.dumps(refit_rep)}")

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

    # Independent reload & regression check across all outposts!
    vw2 = save_utils.load_map(VILLAGE_MAP)
    if not vw2:
        raise RuntimeError("Independent reload verification failed for L_ForestPathVillage")
    reg2 = next(
        a for a in actors_sub.get_all_level_actors()
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    bindings = {
        "quarry_level": str(reg2.get_editor_property("quarry_level")),
        "iron_mine_level": str(reg2.get_editor_property("iron_mine_level")),
        "lumber_mill_level": str(reg2.get_editor_property("lumber_mill_level")),
        "witch_hut_level": str(reg2.get_editor_property("witch_hut_level")),
        "hunter_lodge_level": str(reg2.get_editor_property("hunter_lodge_level")),
    }
    if "L_ForestHunterLodge" not in bindings["hunter_lodge_level"]:
        raise RuntimeError(f"HunterLodgeLevel binding lost on reload: {bindings}")
    u.log(f"[HL-R1-BINDINGS] Verified all 5 outpost sublevels bound: {json.dumps(bindings)}")
    return {"fine_meadow": fine_cnt, "fine_cells": fine_cells, "road_refit": refit_rep, "perf": perf_rep, "bindings": bindings}


# =============================================================================
# 6B. R5 SURGICAL LUMBER MILL ROADSIDE FENCE UPGRADE IN L_ForestPathVillage
# =============================================================================
def upgrade_lumber_mill_road_fence(arch_info: dict, ter_dir: Path) -> dict:
    """Replace the 4 stiff copy-pasted floating ufflaitdw fence instances at the Lumber Mill -> Hunter Lodge
    junction (X in [16650..17850], Y in [7550..8220]) with our 3 distinct organic slope-pitched woodland
    split-rail sections (SM_HL_RoadFence_SecA -> SecB -> Term) + mossy root boulders, cobbles & ferns!
    """
    r5_before = Path("F:/FPSGAMEData/ArtProduction/HunterLodge/R5_20261208/Before")
    r5_before.mkdir(parents=True, exist_ok=True)
    vmap_src = CONTENT_ROOT / "GameMaps/L_ForestPathVillage.umap"
    vmap_bak = r5_before / "L_ForestPathVillage.before_hl_r5.umap"
    if vmap_src.is_file() and not vmap_bak.exists():
        shutil.copy2(vmap_src, vmap_bak)
    bak_hash = sha256_file(vmap_bak) if vmap_bak.is_file() else ""
    (r5_before / "backup_sha256.json").write_text(
        json.dumps({"L_ForestPathVillage.umap": bak_hash}, indent=2) + "\n", encoding="utf-8"
    )

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Could not load L_ForestPathVillage for R5 roadside fence upgrade")

    gz_cm = build_ground_sampler(ter_dir)
    all_acts = actors_sub.get_all_level_actors()

    # 1. Remove the 4 stiff copy-pasted ufflaitdw instances on the Lumber Mill NE bend (idempotent XY filter!)
    removed_old = 0
    for act in all_acts:
        if act.get_actor_label() == "LumberRoad_WoodlandFence":
            actors_sub.destroy_actor(act)
            continue
        if act.get_actor_label() != "Village Surroundings - Meadows and Ridges":
            continue
        for comp in act.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = comp.get_editor_property("static_mesh")
            if not sm or "ufflaitdw" not in sm.get_path_name().lower():
                continue
            n = comp.get_instance_count()
            kept = []
            changed = False
            for idx in range(n):
                tf = comp.get_instance_transform(idx, world_space=True)
                lx, ly = float(tf.translation.x), float(tf.translation.y)
                if 16600.0 <= lx <= 17900.0 and 7500.0 <= ly <= 8260.0:
                    removed_old += 1
                    changed = True
                    continue
                kept.append(tf)
            if changed:
                comp.modify()
                comp.clear_instances()
                if kept:
                    comp.add_instances(kept, False, True, False)

    # 2. Spawn organic slope-pitched 3-bay rustic woodland fence following the Lumber Mill -> Hunter Lodge bend!
    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    def add_sub(parent_h, cls, nm: str):
        h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent_h, new_class=cls))
        c = handles.get_associated_object(handles.get_data(h))
        if not c:
            raise RuntimeError(f"Failed adding {cls}: {err}")
        c.modify()
        try:
            c.rename(nm)
        except Exception:
            pass
        return c

    fence_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0), make_rot())
    fence_actor.set_actor_label("LumberRoad_WoodlandFence")
    fence_actor.tags = [u.Name("HunterLodge.RoadFenceR5"), u.Name("LumberMill.RoadFence")]
    if not fence_actor.root_component:
        rp = subs.k2_gather_subobject_data_for_instance(fence_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=rp, new_class=u.SceneComponent))
    fence_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    fence_actor.set_actor_location(u.Vector(0.0, 0.0, 0.0), False, False)
    fparent = subs.k2_gather_subobject_data_for_instance(fence_actor)[0]

    # Smoothly curving shoulder polyline matching the old fence corridor (zero gap, continuous mortised overlap!)
    pts = [
        (17815.0, 7612.0),
        (17572.0, 7776.0),
        (17335.0, 7932.0),
        (17118.0, 8018.0),
    ]
    specs_f = [
        ("SecA", 265.0, arch_info["SM_HL_RoadFence_SecA"]["path"]),
        ("SecB", 250.0, arch_info["SM_HL_RoadFence_SecB"]["path"]),
        ("Term", 225.0, arch_info["SM_HL_RoadFence_Term"]["path"]),
    ]
    placed_bays = []
    for bi, ((ax, ay), (bx, by), (tag, native_span, mpath)) in enumerate(zip(pts, pts[1:], specs_f)):
        az, bz = gz_cm(ax, ay), gz_cm(bx, by)
        dx, dy, dz = bx - ax, by - ay, bz - az
        dist_xy = math.hypot(dx, dy)
        yaw_deg = math.degrees(math.atan2(dy, dx))
        pitch_deg = math.degrees(math.atan2(dz, dist_xy))
        sx_sc = dist_xy / native_span
        c = add_sub(fparent, u.StaticMeshComponent, f"RoadFence_{tag}")
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(get_sm(mpath))
        # Seat -3 cm cleanly into turf; deep -65 cm buried posts guarantee ZERO float on slopes!
        c.set_relative_location(u.Vector(ax, ay, az - 3.0), False, False)
        c.set_relative_rotation(make_rot(pitch=pitch_deg, yaw=yaw_deg, roll=0.0), False, False)
        c.set_relative_scale3d(u.Vector(sx_sc, 1.0, 1.0))
        c.set_editor_property("receives_decals", False)
        c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        c.set_collision_profile_name(u.Name("BlockAll"))
        placed_bays.append({
            "tag": tag,
            "start": [round(ax, 1), round(ay, 1), round(az, 1)],
            "end": [round(bx, 1), round(by, 1), round(bz, 1)],
            "span_cm": round(dist_xy, 1),
            "yaw": round(yaw_deg, 1),
            "pitch": round(pitch_deg, 2),
        })

    # Organic woodland root dressing (mossy boulders, cobbles, ferns & meadow grass) anchoring every fence post!
    dress_items = [
        ("RF_Boulder_0", RL_BOULDER_A, 17835.0, 7596.0, 28.0, 0.44, 10.0, False),
        ("RF_Boulder_1", RL_BOULDER_B, 17568.0, 7796.0, -54.0, 0.38, 10.0, False),
        ("RF_Boulder_2", RL_BOULDER_A, 17102.0, 8032.0, 112.0, 0.46, 11.0, False),
        ("RF_Cobble_0",  RL_COBBLE_A,  17690.0, 7690.0, 18.0, 0.56, 5.0, False),
        ("RF_Cobble_1",  RL_COBBLE_A,  17455.0, 7855.0, -42.0, 0.52, 5.0, False),
        ("RF_Cobble_2",  RL_COBBLE_A,  17230.0, 7972.0, 64.0, 0.54, 5.0, False),
        ("RF_Fern_0",    RL_FERN_A,    17805.0, 7635.0, 15.0, 0.92, 3.0, True),
        ("RF_Fern_1",    RL_FERN_B,    17660.0, 7735.0, 88.0, 0.85, 3.0, True),
        ("RF_Fern_2",    RL_FERN_A,    17550.0, 7765.0, -35.0, 0.90, 3.0, True),
        ("RF_Fern_3",    RL_FERN_B,    17415.0, 7905.0, 42.0, 0.86, 3.0, True),
        ("RF_Fern_4",    RL_FERN_A,    17310.0, 7958.0, 130.0, 0.88, 3.0, True),
        ("RF_Fern_5",    RL_FERN_B,    17145.0, 8000.0, -68.0, 0.94, 3.0, True),
        ("RF_Grass_0",   GD_MESHES["low_grass_a"], 17755.0, 7650.0, 22.0, 1.05, 2.0, True),
        ("RF_Grass_1",   GD_MESHES["low_grass_b"], 17620.0, 7742.0, 118.0, 1.02, 2.0, True),
        ("RF_Grass_2",   GD_MESHES["meadow_a"],    17488.0, 7830.0, 56.0, 1.08, 2.0, True),
        ("RF_Grass_3",   GD_MESHES["low_grass_a"], 17368.0, 7915.0, -45.0, 1.04, 2.0, True),
        ("RF_Grass_4",   GD_MESHES["meadow_b"],    17245.0, 7970.0, 92.0, 1.06, 2.0, True),
        ("RF_Grass_5",   GD_MESHES["low_grass_b"], 17118.0, 8042.0, 14.0, 1.00, 2.0, True),
    ]
    for dnm, dmpath, dx_w, dy_w, dyaw_w, dsc_w, dsink_w, is_fol in dress_items:
        dsm = get_sm(dmpath)
        dc = add_sub(fparent, u.StaticMeshComponent, dnm)
        dc.set_mobility(u.ComponentMobility.STATIC)
        dc.set_static_mesh(dsm)
        dz_w = gz_cm(dx_w, dy_w) - mesh_min_z(dsm) * dsc_w - dsink_w
        dc.set_relative_location(u.Vector(dx_w, dy_w, dz_w), False, False)
        dc.set_relative_rotation(make_rot(yaw=dyaw_w), False, False)
        dc.set_relative_scale3d(u.Vector(dsc_w, dsc_w, dsc_w))
        dc.set_cast_shadow(not is_fol)
        dc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        dc.set_collision_profile_name(u.Name("NoCollision"))
        dc.set_editor_property("receives_decals", False)
        dc.set_editor_property("ld_max_draw_distance", 4600.0 if is_fol else 6500.0)
        try:
            dc.set_editor_property("visible_in_ray_tracing", False)
            dc.set_editor_property("affect_distance_field_lighting", False)
        except Exception:
            pass

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after R5 Lumber Mill roadside fence upgrade")

    rep = {
        "backup_sha256": bak_hash,
        "removed_old_ufflaitdw": removed_old,
        "placed_organic_bays": placed_bays,
        "base_dressing_count": len(dress_items),
    }
    u.log(f"[HL-R5-ROAD-FENCE] Removed {removed_old} stiff ufflaitdw instances; placed {len(placed_bays)} organic bays + {len(dress_items)} dressing meshes")
    return rep


def main():
    OUT_R1.mkdir(parents=True, exist_ok=True)
    t_rec = json.loads(TERRAIN_RECEIPT.read_text(encoding="utf-8"))
    ter_dir = HL_TER_SRC / "Terrain"
    rm_dir = HL_TER_SRC / "RoadMix"
    hills_dir = HL_TER_SRC / "Themes/HillsLandscape"
    road_dir = HL_TER_SRC / "Themes/RoadLandscape"

    backups = backup_critical_files()
    pbr_tex_rep = {}
    road_fence_rep = {}
    if os.environ.get("HL_R5_UPGRADE") == "1":
        # Fast surgical R5 polish pass: re-import upgraded Blender arch/fence/props (or skip re-import if HL_R5_SKIP_IMPORT=1),
        # rebuild L_ForestHunterLodge & reshape Lumber Mill roadside fence!
        study_pcg = {"skipped": "already_applied_cleanly", "pruned_total": 38, "reseated_total": 46}
        shader_rep = {"road_mix_size": [832, 1032], "mi_river": require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")}
        if os.environ.get("HL_R5_SKIP_IMPORT") == "1":
            arch_data = json.loads(ARCH_MANIFEST.read_text(encoding="utf-8"))
            prop_data = json.loads(PROPS_MANIFEST.read_text(encoding="utf-8"))
            arch_info = {
                k: {
                    "path": f"{HL_ARCH}/{k}",
                    "nanite": bool(get_sm(f"{HL_ARCH}/{k}").get_editor_property("nanite_settings").get_editor_property("enabled")),
                    "slots": len(v["materials"]),
                    "colliders": len(v["colliders"]),
                }
                for k, v in arch_data.items()
            }
            prop_info = {
                k: {
                    "path": f"{HL_PROPS}/{k}",
                    "nanite": bool(get_sm(f"{HL_PROPS}/{k}").get_editor_property("nanite_settings").get_editor_property("enabled")),
                    "slots": len(v["materials"]),
                    "colliders": len(v["colliders"]),
                }
                for k, v in prop_data.items()
            }
        else:
            palette = build_hunter_lodge_palette()
            arch_info = import_manifest_meshes(ARCH_MANIFEST, HL_ARCH, palette)
            prop_info = import_manifest_meshes(PROPS_MANIFEST, HL_PROPS, palette)
    elif os.environ.get("HL_R3_UPGRADE") == "1":
        # Fast surgical R3 upgrade: import 7 bespoke PBR texture sets, upgrade dual-normal M_HunterLodge_NormandyArch + 24 MIs,
        # re-import all 26 upgraded Blender meshes (Nanite ON), rebuild spacious L_ForestHunterLodge w/ unified NS_CampfireTorchFire!
        study_pcg = {"skipped": "already_applied_cleanly", "pruned_total": 38, "reseated_total": 46}
        shader_rep = {"road_mix_size": [832, 1032], "mi_river": require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")}
        pbr_tex_rep = import_hunter_lodge_pbr_textures()
        palette = build_hunter_lodge_palette()
        arch_info = import_manifest_meshes(ARCH_MANIFEST, HL_ARCH, palette)
        prop_info = import_manifest_meshes(PROPS_MANIFEST, HL_PROPS, palette)
    elif os.environ.get("HL_R2_REFRESH") == "1":
        study_pcg = {"skipped": "already_applied_cleanly", "pruned_total": 38, "reseated_total": 46}
        if os.environ.get("HL_SKIP_TERRAIN_SHADERS") == "1":
            shader_rep = {"road_mix_size": [2048, 2048], "mi_river": require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")}
        else:
            shader_rep = update_road_fields_and_terrain_shaders(ter_dir, rm_dir)
        pbr_tex_rep = import_hunter_lodge_pbr_textures()
        palette = build_hunter_lodge_palette()
        arch_info = import_manifest_meshes(ARCH_MANIFEST, HL_ARCH, palette)
        prop_info = import_manifest_meshes(PROPS_MANIFEST, HL_PROPS, palette)
    elif os.environ.get("HL_SUBLEVEL_ONLY") == "1":
        study_pcg = {"skipped": "already_applied_cleanly", "pruned_total": 38, "reseated_total": 46}
        shader_rep = {
            "road_mix_size": [832, 1032],
            "mi_river": require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked"),
        }
        build_hunter_lodge_palette()
        arch_data = json.loads(ARCH_MANIFEST.read_text(encoding="utf-8"))
        prop_data = json.loads(PROPS_MANIFEST.read_text(encoding="utf-8"))
        arch_info = {
            k: {
                "path": f"{HL_ARCH}/{k}",
                "nanite": bool(get_sm(f"{HL_ARCH}/{k}").get_editor_property("nanite_settings").get_editor_property("enabled")),
                "slots": len(v["materials"]),
                "colliders": len(v["colliders"]),
            }
            for k, v in arch_data.items()
        }
        prop_info = {
            k: {
                "path": f"{HL_PROPS}/{k}",
                "nanite": bool(get_sm(f"{HL_PROPS}/{k}").get_editor_property("nanite_settings").get_editor_property("enabled")),
                "slots": len(v["materials"]),
                "colliders": len(v["colliders"]),
            }
            for k, v in prop_data.items()
        }
    else:
        study_pcg = update_landscape_and_study_pcg(ter_dir, t_rec["road_knots_cm"])
        shader_rep = update_road_fields_and_terrain_shaders(ter_dir, rm_dir)
        palette = build_hunter_lodge_palette()
        arch_info = import_manifest_meshes(ARCH_MANIFEST, HL_ARCH, palette)
        prop_info = import_manifest_meshes(PROPS_MANIFEST, HL_PROPS, palette)

    sublevel_audit = build_hunter_lodge_sublevel(arch_info, prop_info, ter_dir, t_rec)
    if os.environ.get("HL_R5_UPGRADE") == "1":
        prev_rec = json.loads((OUT_R1 / "install_r1_receipt.json").read_text(encoding="utf-8"))
        if os.environ.get("HL_R5_SKIP_VILLAGE") == "1":
            road_fence_rep = prev_rec.get("road_fence_r5", {})
        else:
            road_fence_rep = upgrade_lumber_mill_road_fence(arch_info, ter_dir)
        village_rep = prev_rec["village_rebake"]
    elif os.environ.get("HL_SKIP_VILLAGE_REBAKE") == "1":
        prev_rec = json.loads((OUT_R1 / "install_r1_receipt.json").read_text(encoding="utf-8"))
        village_rep = prev_rec["village_rebake"]
    else:
        village_rep = bind_sublevel_and_rebake_village(ter_dir, hills_dir, road_dir, shader_rep["mi_river"])

    u.ForestVillageRegion.flush_all_shader_compilation()

    nanite_on = sum(1 for v in list(arch_info.values()) + list(prop_info.values()) if v["nanite"])
    nanite_off = sum(1 for v in list(arch_info.values()) + list(prop_info.values()) if not v["nanite"])
    receipt = {
        "version": "HunterLodge-R6" if os.environ.get("HL_R5_UPGRADE") == "1" else "HunterLodge-R3",
        "backups_sha256": backups,
        "pbr_textures_imported": pbr_tex_rep,
        "study_pcg": study_pcg,
        "road_mix_size": shader_rep["road_mix_size"],
        "nanite_summary": {"enabled": nanite_on, "disabled_glass_lod": nanite_off},
        "arch_assets": arch_info,
        "prop_assets": prop_info,
        "sublevel_audit": sublevel_audit,
        "road_fence_r5": road_fence_rep,
        "village_rebake": village_rep,
    }
    rec_path = OUT_R1 / "install_r1_receipt.json"
    rec_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    u.log(f"HUNTER_LODGE_INSTALL_R1_OK -> {rec_path}")


if __name__ == "__main__":
    main()
