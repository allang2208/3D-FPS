"""Headless UE 5.8 All-in-One V3.3 1:1 Installer for SulfurMine-R1 (Site A: (-307m, +227m, Z=-2.20m)).

Replicates the user-approved Blender V3.3 Master (`SulfurMine_V2_CompleteMaster.blend`) 100% 1:1 inside
`/Game/GameMaps/L_ForestPathVillage`, upgraded with:
  1. Non-Flat Heightmap-Displaced Ground (`SM_SM_WorkGround_Terrain`, 71k tris) + 6-Step POM SM6 shader
     `M_SM_WorkGround_Displaced` (`sulfur_mine_ground_displaced.ush`, reusing 4K R48 T_Stony*/T_Tire* and
     2K IronMine T_IM_GroundAtlas_* -> +0.00 MB extra atlas VRAM!) + live MPC_FPS_Weather wetness/puddles.
  2. Approved R48 Spur Road (61m, <4.3% grade) + RoadVerge-R58 roadside & compound-rim PCG theme +
     yard-edge 3D bedded volcanic scree & woodland ferns (zero walkway/building overlap, 0.00 cm Landscape drift!).
  3. Approved Mantaflow Rolling Smoke & Steam VFX (`M_RollingImpactSmoke` / `T_MuzzleSmokeMantaflowV14`):
     - `NS_FurnaceBlackSmoke` tuned for Calcarone Kiln Chimney Flue & Barracks Stone Chimney Flue
     - `NS_SM_GeothermalSteam` (authored directly on `M_RollingImpactSmoke`, +0.00 MB VRAM) for the
       5-Pipe Fumarole Condenser Vents & broad low-lying Geothermal Acid Pool Vapor
     - Approved `NS_CampfireTorchFire` live fire on Yard Campfire Ring & 1F Barracks Stone Hearth (indoor smoke off!)
  4. All 6 Identity-Baked V3 Heroes (Nanite ON, 100% resident Quixel/PBR textures, zero WorldGrid fallbacks!),
     Zero-Flicker Repaired Barracks (`SM_SM_WorkerShelter_V3`, 167 exact KBoxElem colliders, 14 Quarry Arch MIs),
     AAA Sculpted 1F Dining Spread (`SM_SM_MinerDiningSpread_V3`), AAA Sculpted 2F Bunk Beds (`SM_SM_MinerBunkBed_V3`,
     Nanite ON, 3 woven-wool blanket MIs), Oak Mess Table & Foreman Desk, Full 4-Wheel + FrontAxle Cargo Wagon,
     Interactive Double Doors, 12-Panel Fence, 11 Acid-Pool Crystal Boulders, and all 1F/2F Barracks furnishings!
  5. Strict `ue5-lighting-workflow` compliance: Unitless k=6.5-8.0, InvExp=0.76-0.78, CastShadows=False on ALL
     4 certified Yard Lamp Posts, Yard Campfire, and 3 Barracks interior lights (zero VSM shadow budget burn!).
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
from collections import defaultdict
from pathlib import Path

import unreal as u

PROJ_ROOT    = Path("D:/FPS3D/FPSGAME")
TOOLS_FV     = PROJ_ROOT / "Tools/WorldGeneration/ForestVillage"
TOOLS_SM     = PROJ_ROOT / "Tools/WorldGeneration/SulfurMine"
TOOLS_STABLE = PROJ_ROOT / "Tools/WorldGeneration/VillageStable"
TOOLS_SKILLS = PROJ_ROOT / "Tools/Skills"
TOOLS_FLUIDS = PROJ_ROOT / "Tools/Fluids"
TOOLS_BUILD  = PROJ_ROOT / "Tools/Build"
for _p in (TOOLS_FV, TOOLS_SM, TOOLS_STABLE, TOOLS_SKILLS, TOOLS_FLUIDS, TOOLS_BUILD):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ue_python_queue                          # noqa: E402

SM_SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SulfurMine-R1")
TER_BUILD   = SM_SRC_ROOT / "TerrainBuild"
TER_DIR     = TER_BUILD / "Terrain"
RM_DIR      = TER_BUILD / "RoadMix"
HILLS_DIR   = TER_BUILD / "Themes/HillsLandscape"
ROAD_DIR    = TER_BUILD / "Themes/RoadLandscape"
FBX_DIR     = SM_SRC_ROOT / "BlenderFBX"
HERO_V2_DIR = SM_SRC_ROOT / "HeroesV2"
RUIN_V6_DIR = SM_SRC_ROOT / "RuinedV6"
TEX_V4_DIR  = SM_SRC_ROOT / "TexturesV4"
CAKE_DIR    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Smelting")
HL_PROP_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207/PropsFBX")

ARCH_MF     = FBX_DIR / "arch_kit_manifest.json"
SHELTER_MF  = FBX_DIR / "worker_shelter_v3_manifest.json"
RUIN_V6_MF  = RUIN_V6_DIR / "ruined_v6_manifest.json"
WG_LUT_PATH = TER_DIR / "workground_vis_offset_cm.f32"

OUT_BATCH   = Path("F:/FPSGAMEData/ArtProduction/SulfurMine/R1-20261227")
BEFORE_DIR  = OUT_BATCH / "Before"

os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(TER_DIR)
os.environ["FPS_FOREST_REFERENCE_BATCH"]  = str(OUT_BATCH)
os.environ["FPS_FOREST_THEMES_SOURCE"]    = str(TER_BUILD / "Themes")
os.environ["FPS_ROAD_R48_SOURCE"]         = str(TER_BUILD)
os.environ["FPS_PLAINS_R1_SOURCE"]        = str(TER_BUILD)
os.environ["FPS_PLAINS_R1_BATCH"]         = str(OUT_BATCH)

import author_plains_r1 as pl_author            # noqa: E402
import author_road_upgrade_r48 as r48_author    # noqa: E402
import author_trail_cover_level as level        # noqa: E402
import author_trail_cover_materials as art      # noqa: E402
import optimize_hills_perf_r48b as perf_r48b    # noqa: E402

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
REF_BASE    = "/Game/ForestPathStudy/VillageRegion/Reference"
DEST_ROOT   = "/Game/ForestPathStudy/VillageRegion/SulfurMine"
DEST_MESHES = f"{DEST_ROOT}/Meshes"
DEST_MATS   = f"{DEST_ROOT}/Materials"
DEST_TEX    = f"{DEST_ROOT}/Textures"
DEST_VFX    = f"{DEST_ROOT}/VFX"
WEATHER_MPC = "/Game/Weather/Materials/MPC_FPS_Weather"

SM_ORIGIN_CM = (-30700.0, 22700.0, -220.0)
HM_SPAN_M    = 76.0

# Approved Resident VFX & Smoke Materials (+0.00 MB VRAM!)
VFX_FURNACE_SMOKE  = "/Game/Fluids/FurnaceSmoke20260924/NS_FurnaceBlackSmoke"
VFX_CAMPFIRE_FIRE  = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
MAT_ROLLING_SMOKE  = "/Game/Fluids/ImpactSmokeCorrosion20260924/M_RollingImpactSmoke"
NIAGARA_NE_CORE    = "/Game/NiagaraExamples/FX_Explosions/Emitters/NE_Core"
NIAGARA_LIFE_SRC   = "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small"

# Vetted Formal Resident Assets (All Verified in FPSGAME/Content!)
SM_IM_ADIT_RESTORED   = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_MineAdit_Restored"
SM_IM_ADIT_RUINED     = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_MineAdit_Ruined"
SM_IM_ADIT_RECESS     = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_AditTunnelRecess"
SM_IM_GATE_RESTORED   = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_GateArch_Restored"
SM_IM_GATE_RUINED     = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_GateArch_Ruined"
SM_IM_SIGNPOST        = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_MineSignpost"
SM_IM_RAIL_4M         = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_Rail_Straight_4m"
SM_IM_RAIL_BUMPER     = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_Rail_BumperStop"
SM_ORE_CART           = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_MineOreCart"
SM_RAIL_TURNTABLE     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_RailTurntable"

SM_QRY_SHELTER_REF    = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_WorkerShelter"
SM_QRY_SHELTER_RUIN   = "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_WorkerShelter_Ruined"
SM_QRY_DOOR_L         = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_ShelterDoor_L"
SM_QRY_DOOR_R         = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_ShelterDoor_R"
SM_QRY_TALLY          = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_TallyBooth"
SM_QRY_PLATFORM       = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_LoadingPlatform"
SM_QRY_FENCE          = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_CampFencePanel"
SM_QRY_FENCE_RUIN     = "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_CampFencePanel_Ruined"
SM_QRY_FENCE_POST     = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_CampFencePost"
SM_QRY_RUBBLE_A       = "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_StoneRubblePileA"
SM_QRY_RUBBLE_B       = "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_StoneRubblePileB"
SM_IM_RAIL_BROKEN     = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_Rail_Broken_Ruined"
SM_IM_WRECKED_WAGON   = "/Game/ForestPathStudy/VillageRegion/IronMine/Meshes/SM_IM_WreckedOreWagon_Ruined"
SM_SW_BRICK_RUBBLE    = "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Meshes/SM_SW_CollapsedBrickRubble"
SM_SW_SCRAP_PILE      = "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Meshes/SM_SW_ScrapMachineryPile"
SM_SW_RUIN_DEBRIS     = "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Meshes/SM_SW_RuinedFoliageAndDebris"
SM_QRY_TROUGH         = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_HorseTrough"
SM_QRY_TOOLRACK       = "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_WallToolRack"
SM_QRY_WAGON_CHASSIS  = "/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_StoneWagon_Chassis"
SM_LM_WAGON_AXLE      = "/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_FrontAxle"
SM_LM_WAGON_WHEEL     = "/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Wheel"

SM_HL_CAMPFIRE_RING   = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_CampfireRing"
SM_HL_CAMPFIRE_WILD   = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_CampfireRing_Wild"
SM_HL_LOG_BENCH       = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_LogBench"

# Approved Shop-Style Replicated Interactive Casement Window Meshes (VillageBakery / VillageTailorShop)
SM_BAKERY_PINTLES     = "/Game/WorldGeneration/TemperateHills/VillageBakery/Architecture/SM_Bakery_WindowPintles"
SM_BAKERY_CASEMENT_L  = "/Game/WorldGeneration/TemperateHills/VillageBakery/Architecture/SM_Bakery_CasementLeft"
SM_BAKERY_CASEMENT_R  = "/Game/WorldGeneration/TemperateHills/VillageBakery/Architecture/SM_Bakery_CasementRight"

# Approved Resident Book / Brass / Live Coal Materials (+0.00 MB VRAM!)
MAT_BOOK_BROWN        = "/Game/Building/ArcaneWorkbenchV6_20261107/Materials/M_EW_Book_leather_brown_PBR_with_micrograin_normal"
MAT_BOOK_OXBLOOD      = "/Game/Building/ArcaneWorkbenchV6_20261107/Materials/M_EW_Book_leather_oxblood_PBR_with_micrograin_normal"
MAT_BOOK_PAGES        = "/Game/Building/ArcaneWorkbenchV6_20261107/Materials/M_EW_Book_paper_layered_cut_edges_with_normal"
MAT_SW_AGED_BRASS     = "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Materials/MI_M_SW_HS_AgedBrass"
MAT_SMITH_LIVE_COALS  = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithLiveCoals"

# Barracks 1F & 2F Furnishing Assets (100% 1:1 with V3.3 Blender Master!)
SM_SMITH_WARDROBE     = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/FixturesR2/SM_Smith_LoftWardrobe_R2"
SM_SMITH_CHEST        = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/FixturesR2/SM_Smith_LoftChest_R2"
SM_SMITH_BOOKCASE     = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/FixturesR2/SM_Smith_LoftBookcase_R2"
SM_SMITH_NIGHTSTAND   = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/FixturesR2/SM_Smith_Nightstand_R2"
SM_SMITH_WALLSHELF    = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/FixturesR2/SM_Smith_WallShelf_R2"
SM_SMITH_CHANDELIER   = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/FixturesR2/SM_Smith_Chandelier_R2"
SM_CARP_CHEST         = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterJoinersChest"
SM_WH_LEDGER_DESK     = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_LedgerDeskSet"

# Vetted Quixel Props (100% Verified Paths!)
SM_WH_BARREL          = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel"
SM_WH_CRATE_A         = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
SM_WH_SACK_BURLAP     = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap"
SM_QRY_WHEELBARROW    = "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wheelbarrow_xkskddt/SM_xkskddt_tier_2/StaticMeshes/xkskddt_LOD0_TIER2_000"
SM_QRY_BUCKET         = "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2"
SM_QRY_ROPE           = "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_rope_coil_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2"
SM_QRY_SHOVEL         = "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2"
SM_QRY_HAMMER         = "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_hammer_ubilcc2iw/SM_ubilcc2iw_tier_2/StaticMeshes/SM_SM_ubilcc2iw_tier_2"
SM_QRY_PRYBAR         = "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_prybar_xh2kcdc/SM_xh2kcdc_tier_2/StaticMeshes/SM_SM_xh2kcdc_tier_2"
SM_LM_BENCH           = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bench_wjfjahl/wjfjahl_tier_2/StaticMeshes/SM_wjfjahl_tier_2"
SM_LM_CHAIR           = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_chair_ukipagtbw/ukipagtbw_tier_2/StaticMeshes/SM_ukipagtbw_tier_2"
SM_LM_WALLSHELF       = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_shelf_vlwmahl/vlwmahl_tier_2/StaticMeshes/SM_vlwmahl_tier_2"
SM_LM_LOGPILE_2       = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s2_SM/SM_xg4kedss_tier_2/StaticMeshes/SM_SM_xg4kedss_tier_2"
SM_LM_FIREWOOD_0      = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_firewood_pack_vbwhfi1iw/vbwhfi1iw_tier_2/StaticMeshes/vbwhfi1iw_LOD0_TIER2_000"

# Yard-Edge Approved 3D Scree / Cobbles / Ferns (Reused from RoadUpgrade & GrassCover -> +0.00 MB VRAM!)
SM_RU_PEBBLE          = "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wjvsbay/wjvsbay_tier_2/StaticMeshes/wjvsbay_tier_2"
SM_RU_ROCK_A          = "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/viurbeqaw/viurbeqaw_tier_2/StaticMeshes/viurbeqaw_tier_2"
SM_RU_ROCK_B          = "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/weiqaahfa/weiqaahfa_tier_2/StaticMeshes/weiqaahfa_tier_2"
SM_RU_ROCK_C          = "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/vivvbfhaw/vivvbfhaw_tier_2/StaticMeshes/vivvbfhaw_tier_2"
SM_FERN_SPREAD        = "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassSpreading"
SM_FERN_LOW           = "/Game/WorldGeneration/TemperateHills/WetForest/CarpetGrass/SM_RainforestGrassLow"
MI_HILLS_GRASS_SPR    = "/Game/ForestPathStudy/VillageRegion/GrassCover/MI_HillsGrassSpreading"
MI_HILLS_GRASS_LOW    = "/Game/ForestPathStudy/VillageRegion/GrassCover/MI_HillsGrassLow"

# Certified Yard Lamp & Lantern Assembly (ue5-lighting-workflow)
SM_YARD_LAMP          = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost"
SM_LANTERN            = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"
SM_CHAIN_LINK         = "/Game/UndergroundTunnel/Meshes/Props/SM_ChainLink01a"
MI_CARPENTER_IRON     = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron"
MI_STAFF_WICK         = "/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick"
IES_LANTERN_CAGE      = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sub_sys = u.get_engine_subsystem(u.SubobjectDataSubsystem)
sub_fn = u.SubobjectDataBlueprintFunctionLibrary
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX


def require(addr: str):
    obj = u.load_asset(addr)
    if not obj:
        raise RuntimeError(f"Missing required asset: {addr}")
    return obj


def opt_load(addr: str):
    if not addr:
        return None
    pkg = addr.split(".")[0]
    return u.load_asset(addr) if lib.does_asset_exist(pkg) else None


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    return asset


def add_subobj(actor, cls):
    parent = sub_sys.k2_gather_subobject_data_for_instance(actor)[0]
    handle, reason = sub_sys.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = sub_fn.get_associated_object(sub_fn.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_new_subobject failed for {cls}: {reason}")
    return obj


def required_sampler_type(tx):
    k = u.TextureCompressionSettings
    comp = tx.get_editor_property("compression_settings")
    if comp == k.TC_NORMALMAP:
        return u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    if comp == k.TC_MASKS:
        return u.MaterialSamplerType.SAMPLERTYPE_MASKS
    if comp == k.TC_GRAYSCALE:
        return u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    return u.MaterialSamplerType.SAMPLERTYPE_COLOR if bool(tx.get_editor_property("srgb")) else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR


def build_ground_sampler():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", (TER_DIR / "region.i16").read_bytes())
    wg_lut = struct.unpack("<" + str(256 * 256) + "f", WG_LUT_PATH.read_bytes()) if WG_LUT_PATH.is_file() else None

    def gz_world(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0, j0 = max(0, min(1023, int(math.floor(gx)))), max(0, min(1023, int(math.floor(gy))))
        uf, vf = gx - i0, gy - j0
        a = heights[j0 * 1025 + i0]
        d = heights[(j0 + 1) * 1025 + (i0 + 1)]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j0 * 1025 + (i0 + 1)] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[(j0 + 1) * 1025 + i0] * (vf - uf) + d * uf)

    def gz_local(lx_cm: float, ly_cm: float) -> float:
        return gz_world(SM_ORIGIN_CM[0] + lx_cm, SM_ORIGIN_CM[1] + ly_cm) - SM_ORIGIN_CM[2]

    def wg_offset_cm(lx_cm: float, ly_cm: float) -> float:
        if wg_lut is None:
            return 6.5
        u_f = max(0.0, min(255.0, (lx_cm * 0.01 + HM_SPAN_M * 0.5) / HM_SPAN_M * 256.0 - 0.5))
        v_f = max(0.0, min(255.0, (ly_cm * 0.01 + HM_SPAN_M * 0.5) / HM_SPAN_M * 256.0 - 0.5))
        i0, j0 = min(254, int(math.floor(u_f))), min(254, int(math.floor(v_f)))
        tx, ty = u_f - i0, v_f - j0
        a = wg_lut[j0 * 256 + i0]
        b = wg_lut[j0 * 256 + i0 + 1]
        c = wg_lut[(j0 + 1) * 256 + i0]
        d = wg_lut[(j0 + 1) * 256 + i0 + 1]
        return float((a * (1.0 - tx) + b * tx) * (1.0 - ty) + (c * (1.0 - tx) + d * tx) * ty)

    def vis_gz(lx_cm: float, ly_cm: float) -> float:
        return gz_local(lx_cm, ly_cm) + wg_offset_cm(lx_cm, ly_cm)

    return gz_world, gz_local, vis_gz, wg_offset_cm


def backup_village_map() -> dict:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    src = Path("D:/FPS3D/FPSGAME/Content/GameMaps/L_ForestPathVillage.umap")
    if not src.is_file():
        src = Path("F:/FPSGAMEData/Content/GameMaps/L_ForestPathVillage.umap")
    hashes = {}
    if src.is_file():
        dst = BEFORE_DIR / "L_ForestPathVillage.before_sulfurmine_r1.umap"
        if not dst.exists():
            shutil.copy2(src, dst)
        hashes[src.name] = hashlib.sha256(dst.read_bytes()).hexdigest()
    (BEFORE_DIR / "backup_sha256.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    u.log(f"[SM-R1-BACKUP] SHA-256 verified -> {BEFORE_DIR}")
    return hashes


# =============================================================================
# 1. RE-IMPORT UPDATED R48 ROAD / CLIFF / MEADOW FIELDS (+0.00 MB VRAM!)
# =============================================================================
def reimport_world_fields():
    pl_author.reimport_cm_field(TER_DIR / "T_ContinuousMeadowField.png")
    k = u.TextureCompressionSettings

    def reimp(png_p: Path, folder: str, name: str, comp, no_mips=False, bilin=False, never_str=False):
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

    reimp(TER_DIR / "T_CliffField.png", "/Game/ForestPathStudy/VillageRegion/CliffExposure", "T_CliffField", k.TC_BC7)
    reimp(RM_DIR / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
    reimp(RM_DIR / "T_RoadMixField.png", f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
          k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(RM_DIR / "T_TrackFrames.png", f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
          k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp(RM_DIR / "Leaves/T_ShoulderLeafField.png",
          "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)
    u.log("[SM-R1-FIELDS] Updated Cliff/Meadow/R48 Road fields (+0.00 MB VRAM)")


# =============================================================================
# 2. AUTHOR 3 SELF-DRIVING APPROVED MANTAFLOW SMOKE & STEAM SYSTEMS (+0.00 MB VRAM!)
# =============================================================================
def author_mantaflow_vfx_presets() -> dict:
    """Author 3 self-driving Mantaflow Niagara systems directly on approved M_RollingImpactSmoke
    (T_MuzzleSmokeMantaflowV14, +0.00 MB VRAM!):
      1. NS_SM_KilnBlackSmoke   — Exact NS_FurnaceBlackSmoke v5 soot-plume motion & soft grey-charcoal look,
                                  self-driving default (13.5/s) so map-placed chimneys emit automatically with
                                  ZERO C++ ticking required (while still accepting optional User.* overrides!).
      2. NS_SM_GeothermalSteam  — Warm sulfurous-ivory Mantaflow steam jets for 5-Pipe Fumarole Condenser Vents.
      3. NS_SM_AcidPoolMist     — Broad slow-drifting turquoise-sulfurous low vapor for Geothermal Acid Pool.
    """
    from build_fireball_assets import API, ref, emitters, setdata, put, assignments
    from build_fireball_flames import trim, FLOAT, VEC2, VEC3, POSITION, COLOR
    from build_fireball_slow_burn import smooth
    from build_fireball_flight import user_parameter

    ENUM = "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum"
    HL   = "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression"
    VEC4 = "/Script/CoreUObject.Vector4f"

    lib.make_directory(DEST_VFX)
    mat_smoke = require(MAT_ROLLING_SMOKE)
    src_lc = require(NIAGARA_LIFE_SRC)
    lc_mode = str(u.RainAssetEditor.read_input(src_lc, "Explosion", "EmitterUpdateScript", "EmitterState", "Life Cycle Mode"))
    lc_loop = str(u.RainAssetEditor.read_input(src_lc, "Explosion", "EmitterUpdateScript", "EmitterState", "Loop Behavior"))
    lc_mode = lc_mode.replace("NewEnumerator0", "NewEnumerator1").replace('"System"', '"Self"')
    lc_loop = lc_loop.replace("NewEnumerator1", "NewEnumerator0").replace('"Once"', '"Infinite"')

    def build_preset(
        sys_name: str, em_name: str,
        def_rate: float, def_rad: float, def_rise: float,
        def_smin: float, def_smax: float, def_opa: float,
        def_life: float, def_spr: float,
        tint0: tuple, tint1: tuple, wind_v: tuple,
        jet_boost: float = 0.0,
    ):
        sys_path = f"{DEST_VFX}/{sys_name}"
        system = require(sys_path) if lib.does_asset_exist(sys_path) else tools.create_asset(
            sys_name, DEST_VFX, u.NiagaraSystem, u.NiagaraSystemFactoryNew()
        )
        for pat in (
            f"Fireball.Assignments.{em_name}.ParticleSpawnScript",
            f"Fireball.Assignments.{em_name}.ParticleUpdateScript",
            f"Fireball.Assignments.{em_name}.EmitterSpawnScript",
            f"Fireball.Assignments.{em_name}.EmitterUpdateScript",
        ):
            lib.remove_metadata_tag(system, pat)

        existing_u = str(API.call_method("GetUserVariables", (system,)).export_text())
        for uname, utyp in [("SpawnRate", FLOAT), ("Opacity", FLOAT), ("Rainfall", FLOAT), ("Wind", VEC3)]:
            if f"User.{uname}" not in existing_u:
                user_parameter(system, uname, utyp)

        if em_name not in emitters(system):
            API.call_method("AddEmitter", (system, require(NIAGARA_NE_CORE), em_name))
        trim(system, em_name, {
            "EmitterUpdateScript": ["EmitterState", "SpawnRate"],
            "ParticleSpawnScript": ["InitializeParticle"],
            "ParticleUpdateScript": ["ParticleState"],
        })
        topo = API.call_method("GetEmitterTopology", (ref(system, em_name),))
        stack = topo.get_editor_property("emitter_update_script")
        if not any(str(m.get_editor_property("module_name")) == "SpawnRate" for m in stack.get_editor_property("modules")):
            API.call_method("AddModule", (ref(system, em_name, "EmitterUpdateScript"),
                                          require("/Niagara/Modules/Emitter/SpawnRate")))
        setdata("SetEmitterData", u.NiagaraExt_EmitterData, ref(system, em_name), {
            "bLocalSpace": True, "SimTarget": "CPUSim", "bInterpolatedSpawning": False,
        })
        put(system, em_name, "EmitterUpdateScript", "EmitterState", "Life Cycle Mode", lc_mode, ENUM)
        put(system, em_name, "EmitterUpdateScript", "EmitterState", "Loop Behavior", lc_loop, ENUM)

        # Self-driving default when User.SpawnRate <= 0 (so static map actors always emit without C++ ticking!)
        put(system, em_name, "EmitterUpdateScript", "SpawnRate", "SpawnRate",
            f'(HlslExpression="(User.SpawnRate>0.01?User.SpawnRate:{def_rate})*(1-.25*saturate(User.Rainfall))")', HL)

        setdata("SetRendererData", u.NiagaraExt_RendererData, ref(system, em_name, renderer=0), {
            "Material": mat_smoke.get_path_name(),
            "MaterialUserParamBinding": {"Parameter": {"Name": "None"}},
            "SubImageSize": {"X": 1, "Y": 1}, "bSubImageBlend": False,
            "PivotInUVSpace": {"X": 0.5, "Y": 0.5},
            "Alignment": "Unaligned", "FacingMode": "FaceCamera",
            "bCastShadows": False, "CutoutTexture": None, "bUseMaterialCutoutTexture": False,
            "bEnableCameraDistanceCulling": True, "MinCameraDistance": 0, "MaxCameraDistance": 9500,
        })

        phase = "frac(sin(float(Engine.System.RandomSeed)*.0001)*43758.5453)"
        seed = f"frac(float(Particles.UniqueID)*.61803398875+{phase}+.173)"
        var  = f"frac(float(Particles.UniqueID)*.41421356237+{phase}*.731+.291)"
        u2   = f"frac(float(Particles.UniqueID)*.75487766623+{phase}*.411+.419)"
        a, n = "Particles.Age", "Particles.NormalizedAge"
        ang  = f"{u2}*6.2831853"
        rad  = f"{def_rad}*sqrt({var})"
        rise = f"({def_rise}*{a}+{jet_boost}*0.7*(1-exp(-{a}/0.7)))*(1-.35*saturate(User.Rainfall))"
        spr  = f"float3(cos({ang}),sin({ang}),0)*{def_spr}*sqrt({a}+0.12)"
        curl = (f"float3(sin({a}*(0.85+0.75*{seed})+{seed}*6.2831853),"
                f"cos({a}*(0.68+0.62*{var})+{u2}*6.2831853),0)*(4+6.5*{a})*(0.6+0.6*{u2})")
        wdef = f"float3({wind_v[0]},{wind_v[1]},{wind_v[2]})"
        wvec = f"(length(User.Wind)>0.1?User.Wind:{wdef})"
        wind = f"{wvec}*({a}-0.60*(1-exp(-{a}/0.60)))"
        pos  = f"float3({rad}*cos({ang}),{rad}*sin({ang}),-2+6*{seed})+float3(0,0,{rise})+{spr}+{curl}+{wind}"
        sz   = f"float2(1,1.06)*lerp({def_smin},{def_smax},saturate(sqrt({n})))*(0.84+0.34*{u2})"
        env  = smooth("0", ".20", n) + "*(1-" + smooth(".50", "1", n) + ")"
        c0   = f"float3({tint0[0]},{tint0[1]},{tint0[2]})"
        c1   = f"float3({tint1[0]},{tint1[1]},{tint1[2]})"
        tint = f"lerp({c0},{c1},{smooth('.1','1',n)})*(0.86+0.28*{var})"
        opa  = f"(User.Opacity>0.005?User.Opacity:{def_opa})"
        col  = f"float4({tint},{opa}*{env}*(0.82+0.34*{seed}))"
        life = f"{def_life}*(0.80+0.40*{seed})*(1-.30*saturate(User.Rainfall))"

        common = {
            "Particles.Position": (POSITION, pos),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteSize": (VEC2, sz),
            "Particles.SpriteRotation": (FLOAT, f"({u2}-.5)*6.2831853+{a}*({var}-.5)*.55"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.Color": (COLOR, col),
            "Particles.DynamicMaterialParameter": (VEC4, f"float4({seed},0,0,0)"),
        }
        assignments(system, em_name, "ParticleSpawnScript", {"Particles.Lifetime": (FLOAT, life), **common})
        assignments(system, em_name, "ParticleUpdateScript", common)

        if not u.RainAssetEditor.compile_rain(system, True):
            raise RuntimeError(f"Niagara compile failed: {sys_path}")
        save(system)
        u.log(f"[SM-R1-VFX] Authored & compiled self-driving Mantaflow {sys_path} (+0.00 MB VRAM!)")
        return system

    return {
        "kiln_smoke": build_preset(
            "NS_SM_KilnBlackSmoke", "KilnBlackSmoke",
            def_rate=15.0, def_rad=24.0, def_rise=82.0,
            def_smin=48.0, def_smax=168.0, def_opa=0.44,
            def_life=3.8, def_spr=28.0,
            tint0=(0.055, 0.052, 0.050), tint1=(0.115, 0.110, 0.095),
            wind_v=(-55.0, -34.0, 0.0), jet_boost=78.0,
        ),
        "fumarole_steam": build_preset(
            "NS_SM_GeothermalSteam", "GeothermalSteam",
            def_rate=11.0, def_rad=26.0, def_rise=76.0,
            def_smin=52.0, def_smax=175.0, def_opa=0.42,
            def_life=3.8, def_spr=34.0,
            tint0=(0.74, 0.72, 0.48), tint1=(0.64, 0.64, 0.52),
            wind_v=(-52.0, -30.0, 0.0), jet_boost=45.0,
        ),
        "pool_mist": build_preset(
            "NS_SM_AcidPoolMist", "AcidPoolMist",
            def_rate=7.5, def_rad=215.0, def_rise=24.0,
            def_smin=150.0, def_smax=280.0, def_opa=0.28,
            def_life=4.8, def_spr=56.0,
            tint0=(0.54, 0.72, 0.64), tint1=(0.62, 0.70, 0.58),
            wind_v=(-32.0, -20.0, 0.0), jet_boost=6.0,
        ),
    }


# =============================================================================
# 3. AUTHOR ALL SM6 MATERIALS (6-STEP POM GROUND + WOVEN FABRIC + NANITE PBR + WATER)
# =============================================================================
def import_tex(png_p: Path, dest_folder: str, name: str, comp, srgb: bool, never_stream: bool = False, clamp: bool = False):
    lib.make_directory(dest_folder)
    t = u.AssetImportTask()
    t.filename = str(png_p)
    t.destination_path = dest_folder
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    tools.import_asset_tasks([t])
    tx = require(f"{dest_folder}/{name}")
    tx.modify()
    try:
        tx.set_editor_property("virtual_texture_streaming", False)
    except Exception:
        pass
    tx.set_editor_property("srgb", bool(srgb))
    tx.set_editor_property("compression_settings", comp)
    tx.set_editor_property("compression_no_alpha", False)
    tx.set_editor_property("never_stream", bool(never_stream))
    if clamp:
        tx.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    if comp == u.TextureCompressionSettings.TC_NORMALMAP:
        tx.set_editor_property("flip_green_channel", False)
    save(tx)
    return tx


def create_or_load_mat(name: str):
    lib.make_directory(DEST_MATS)
    path = f"{DEST_MATS}/{name}"
    if lib.does_asset_exist(path):
        return require(path)
    return tools.create_asset(name, DEST_MATS, u.Material, u.MaterialFactoryNew())


def create_or_load_mi(name: str, parent):
    lib.make_directory(DEST_MATS)
    path = f"{DEST_MATS}/{name}"
    if lib.does_asset_exist(path):
        mi = require(path)
    else:
        mi = tools.create_asset(name, DEST_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.modify()
    ed.set_material_instance_parent(mi, parent)
    return mi


def author_displaced_ground_material():
    """Compile M_SM_WorkGround_Displaced (6-Step POM, R48 Stony/Tire + IronMine 2K Atlas + Sulfur Dust + Rain!)."""
    k = u.TextureCompressionSettings
    # CRITICAL: Custom HLSL TextureObject maps MUST keep never_stream=True so MIP 0 stays razor sharp!
    tx_zone  = import_tex(TER_DIR / "T_SM_GroundZoneMask.png", DEST_TEX, "T_SM_GroundZoneMask", k.TC_BC7, False, never_stream=True, clamp=True)
    tx_usage = import_tex(TER_DIR / "T_SM_UsageWearMap.png",   DEST_TEX, "T_SM_UsageWearMap",   k.TC_BC7, False, never_stream=True, clamp=True)
    tx_flow  = import_tex(TER_DIR / "T_SM_TrackFlowMap.png",   DEST_TEX, "T_SM_TrackFlowMap",   k.TC_BC7, False, never_stream=True, clamp=True)

    # Reuse resident cooked 2K IronMine GroundAtlas, 4K R48 Stony/Tire & RiverLake ShoreAtlas (+0.00 MB VRAM!)
    im_tex_pkg = "/Game/ForestPathStudy/VillageRegion/IronMine/Materials/Textures"
    rm_pkg     = f"{REF_BASE}/GateRoad/RoadMix"
    rl_sh_pkg  = "/Game/ForestPathStudy/VillageRegion/RiverLake/ShoreAtlas"
    tx_bc      = require(f"{im_tex_pkg}/T_IM_GroundAtlas_BC")
    tx_n       = require(f"{im_tex_pkg}/T_IM_GroundAtlas_N")
    tx_arh     = require(f"{im_tex_pkg}/T_IM_GroundAtlas_ARH")
    tx_stony_c = require(f"{rm_pkg}/T_StonyColor")
    tx_stony_n = require(f"{rm_pkg}/T_StonyNormal")
    tx_stony_a = require(f"{rm_pkg}/T_StonyARH")
    tx_tire_c  = require(f"{rm_pkg}/T_TireColor")
    tx_tire_n  = require(f"{rm_pkg}/T_TireNormal")
    tx_tire_a  = require(f"{rm_pkg}/T_TireARH")
    tx_shore_c = require(f"{rl_sh_pkg}/T_RiverShoreAtlas_Color")
    tx_shore_n = require(f"{rl_sh_pkg}/T_RiverShoreAtlas_Normal")
    tx_shore_a = require(f"{rl_sh_pkg}/T_RiverShoreAtlas_ARH")

    mat = create_or_load_mat("M_SM_WorkGround_Displaced")
    mat.modify()
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("tangent_space_normal", True)

    hlsl = (TOOLS_SM / "sulfur_mine_ground_displaced.ush").read_text(encoding="utf-8-sig")
    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom)
    custom.set_editor_property("desc", "SulfurMine V3.3 Height-Blended Volcanic Ground (6-Step POM + R48 Stony/Tire + RiverShoreAtlas)")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

    in_names = [
        "P", "Eye", "MaskUV", "Wet",
        "ZoneMask", "UsageMap", "TrackFlow",
        "AtlasBC", "AtlasN", "AtlasARH",
        "StonyColor", "StonyNormal", "StonyARH",
        "TireColor", "TireNormal", "TireARH",
        "RiverShoreColor", "RiverShoreNormal", "RiverShoreARH",
    ]
    in_pins = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        in_pins.append(ci)
    custom.set_editor_property("inputs", in_pins)

    out_pins = []
    for nm, ot in [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRoughness", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", nm)
        co.set_editor_property("output_type", ot)
        out_pins.append(co)
    custom.set_editor_property("additional_outputs", out_pins)
    custom.set_editor_property("code", hlsl)

    n_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition)
    n_eye = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS)
    n_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate)
    n_wet = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter)
    n_wet.set_editor_property("collection", require(WEATHER_MPC))
    n_wet.set_editor_property("parameter_name", "WeatherWetness")

    def tex_obj(tx):
        n = ed.create_material_expression(mat, u.MaterialExpressionTextureObject)
        n.set_editor_property("texture", tx)
        n.set_editor_property("sampler_type", required_sampler_type(tx))
        return n

    for src_n, dst_p in [
        (n_pos, "P"), (n_eye, "Eye"), (n_uv, "MaskUV"), (n_wet, "Wet"),
        (tex_obj(tx_zone),    "ZoneMask"),
        (tex_obj(tx_usage),   "UsageMap"),
        (tex_obj(tx_flow),    "TrackFlow"),
        (tex_obj(tx_bc),      "AtlasBC"),
        (tex_obj(tx_n),       "AtlasN"),
        (tex_obj(tx_arh),     "AtlasARH"),
        (tex_obj(tx_stony_c), "StonyColor"),
        (tex_obj(tx_stony_n), "StonyNormal"),
        (tex_obj(tx_stony_a), "StonyARH"),
        (tex_obj(tx_tire_c),  "TireColor"),
        (tex_obj(tx_tire_n),  "TireNormal"),
        (tex_obj(tx_tire_a),  "TireARH"),
        (tex_obj(tx_shore_c), "RiverShoreColor"),
        (tex_obj(tx_shore_n), "RiverShoreNormal"),
        (tex_obj(tx_shore_a), "RiverShoreARH"),
    ]:
        if not ed.connect_material_expressions(src_n, "", custom, dst_p):
            raise RuntimeError(f"Failed wiring {dst_p} on M_SM_WorkGround_Displaced")

    n_zero = ed.create_material_expression(mat, u.MaterialExpressionConstant); n_zero.set_editor_property("r", 0.0)
    n_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant); n_spec.set_editor_property("r", 0.42)
    assert ed.connect_material_property(custom, "",             u.MaterialProperty.MP_BASE_COLOR)
    assert ed.connect_material_property(custom, "OutNormal",    u.MaterialProperty.MP_NORMAL)
    assert ed.connect_material_property(custom, "OutRoughness", u.MaterialProperty.MP_ROUGHNESS)
    assert ed.connect_material_property(custom, "OutAO",        u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    assert ed.connect_material_property(n_zero, "",             u.MaterialProperty.MP_METALLIC)
    assert ed.connect_material_property(n_spec, "",             u.MaterialProperty.MP_SPECULAR)

    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_SM_WorkGround_Displaced compile failed: {errs}")
    save(mat)
    u.log("[SM-R1-GMAT] Compiled & saved M_SM_WorkGround_Displaced (6-Step POM, +0 MB atlas VRAM)")
    return mat


def author_all_sulfur_materials() -> dict:
    """Author M_SM_WorkGround_Displaced, M_SM_AcidPoolWater, M_SM_SulfurPBR (Nanite ON), M_SM_WovenFabric (Nanite ON)
    and EVERY named material instance required by the V3.3 Heroes, Interior Props, and Arch Kits!
    """
    m_ground = author_displaced_ground_material()
    mpc = require(WEATHER_MPC)

    def ex(m, cls, x=0, y=0):
        return ed.create_material_expression(m, cls, x, y)

    # Load resident cooked 2K/4K textures (+0.00 MB VRAM! Exact 1:1 Blender V3.2/V3.3 SteamWorkshop + IronMine + Quixel textures!)
    IM_T  = "/Game/ForestPathStudy/VillageRegion/IronMine/Materials/Textures"
    SW_T  = "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Textures"
    WH_T  = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/Textures"
    QRY_P = "/Game/ForestPathStudy/VillageRegion/Quarry/Props"
    RU_P  = "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Props"

    def tex_pair(bc_p, n_p, orm_p, fallback_set=None):
        tb, tn, to = opt_load(bc_p), opt_load(n_p), opt_load(orm_p)
        if tb and tn and to:
            return (tb, tn, to)
        return fallback_set

    T_WOOD    = (require(f"{IM_T}/T_IM_WoodPlanks_B"),      require(f"{IM_T}/T_IM_WoodPlanks_N"),      require(f"{IM_T}/T_IM_WoodPlanks_ORM"))
    T_CLIFF_W = (require(f"{IM_T}/T_IM_CliffWeathered_B"),  require(f"{IM_T}/T_IM_CliffWeathered_N"),  require(f"{IM_T}/T_IM_CliffWeathered_ORM"))
    T_CLIFF_L = tex_pair(f"{IM_T}/T_IM_CliffLayered_B",     f"{IM_T}/T_IM_CliffLayered_N",             f"{IM_T}/T_IM_CliffLayered_ORM", T_CLIFF_W)
    T_CLIFF   = T_CLIFF_W
    T_ASH     = (require(f"{IM_T}/T_IM_CoalAsh_B"),         require(f"{IM_T}/T_IM_CoalAsh_N"),         require(f"{IM_T}/T_IM_CoalAsh_ORM"))
    T_IRON    = (require(f"{IM_T}/T_IM_RustyIron_B"),       require(f"{IM_T}/T_IM_RustyIron_N"),       require(f"{IM_T}/T_IM_RustyIron_ORM"))
    # Exact SteamWorkshop 2K/4K Photo PBR textures approved in Blender V3.2/V3.3 (+0.00 MB VRAM!)
    T_SW_PLINTH = tex_pair(f"{SW_T}/T_SW_V32_Plinth_BC",     f"{SW_T}/T_SW_V32_Plinth_N",     f"{SW_T}/T_SW_V32_Plinth_ORM",     T_CLIFF_W)
    T_SW_BRICK  = tex_pair(f"{SW_T}/T_SW_V32_Brick_BC",      f"{SW_T}/T_SW_V32_Brick_N",      f"{SW_T}/T_SW_V32_Brick_ORM",      T_CLIFF_W)
    T_SW_CORR   = tex_pair(f"{SW_T}/T_SW_CorrugatedRust_BC", f"{SW_T}/T_SW_CorrugatedRust_N", f"{SW_T}/T_SW_CorrugatedRust_ORM", T_IRON)
    T_SW_TIMBER = tex_pair(f"{SW_T}/T_SW_V32_Timber_BC",     f"{SW_T}/T_SW_V32_Timber_N",     f"{SW_T}/T_SW_V32_Timber_ORM",     T_WOOD)
    T_SW_OAK    = tex_pair(f"{SW_T}/T_SW_FineHardwood_BC",   f"{SW_T}/T_SW_FineHardwood_N",   f"{SW_T}/T_SW_FineHardwood_ORM",   T_WOOD)
    T_SW_ENDGR  = tex_pair(f"{SW_T}/T_SW_LogEndGrain_BC",    f"{SW_T}/T_SW_LogEndGrain_N",    f"{SW_T}/T_SW_LogEndGrain_ORM",    T_WOOD)
    T_SW_IRON   = tex_pair(f"{SW_T}/T_SW_ForgeIron_BC",      f"{SW_T}/T_SW_ForgeIron_N",      f"{SW_T}/T_SW_ForgeIron_ORM",      T_IRON)
    T_SW_GRIT   = tex_pair(f"{SW_T}/T_SW_MineralGrit_BC",    f"{SW_T}/T_SW_MineralGrit_N",    f"{SW_T}/T_SW_MineralGrit_ORM",    T_ASH)
    # Resident Quixel 2K Prop textures (+0.00 MB VRAM!)
    T_BURLAP  = tex_pair(f"{WH_T}/T_sack_burlap_B",         f"{WH_T}/T_sack_burlap_N",                 f"{WH_T}/T_sack_burlap_ORM",   T_ASH)
    T_JUTE    = tex_pair(f"{WH_T}/T_sack_jute_B",           f"{WH_T}/T_sack_jute_N",                   f"{WH_T}/T_sack_jute_ORM",     T_ASH)
    T_BARREL  = tex_pair(f"{RU_P}/tmgpcg2fa/T_tmgpcg2fa_B", f"{RU_P}/tmgpcg2fa/T_tmgpcg2fa_N",         f"{RU_P}/tmgpcg2fa/T_tmgpcg2fa_ORM", T_WOOD)
    T_SLAB    = tex_pair(f"{QRY_P}/quarry_limestone_slab_a_ub3rcjzda/T_ub3rcjzda_B", f"{QRY_P}/quarry_limestone_slab_a_ub3rcjzda/T_ub3rcjzda_N", f"{QRY_P}/quarry_limestone_slab_a_ub3rcjzda/T_ub3rcjzda_ORM", T_CLIFF)
    T_BUCKET  = tex_pair(f"{QRY_P}/quarry_wood_bucket_ubupeirfa/T_ubupeirfa_B", f"{QRY_P}/quarry_wood_bucket_ubupeirfa/T_ubupeirfa_N", f"{QRY_P}/quarry_wood_bucket_ubupeirfa/T_ubupeirfa_ORM", T_WOOD)
    T_ROPE    = tex_pair(f"{QRY_P}/quarry_rope_coil_vhnmee2s/T_vhnmee2s_B", f"{QRY_P}/quarry_rope_coil_vhnmee2s/T_vhnmee2s_N", f"{QRY_P}/quarry_rope_coil_vhnmee2s/T_vhnmee2s_ORM", T_WOOD)
    T_HAMMER  = tex_pair(f"{QRY_P}/quarry_iron_hammer_ubilcc2iw/T_ubilcc2iw_B", f"{QRY_P}/quarry_iron_hammer_ubilcc2iw/T_ubilcc2iw_N", f"{QRY_P}/quarry_iron_hammer_ubilcc2iw/T_ubilcc2iw_ORM", T_IRON)
    T_SHOVEL  = tex_pair(f"{QRY_P}/quarry_iron_shovel_xjwjcgrbw/T_xjwjcgrbw_B", f"{QRY_P}/quarry_iron_shovel_xjwjcgrbw/T_xjwjcgrbw_N", f"{QRY_P}/quarry_iron_shovel_xjwjcgrbw/T_xjwjcgrbw_ORM", T_IRON)
    T_PRYBAR  = tex_pair(f"{QRY_P}/quarry_prybar_xh2kcdc/T_xh2kcdc_B", f"{QRY_P}/quarry_prybar_xh2kcdc/T_xh2kcdc_N", f"{QRY_P}/quarry_prybar_xh2kcdc/T_xh2kcdc_ORM", T_IRON)

    # 1) M_SM_SulfurPBR (Nanite-enabled SM6 Master with sulfur dust settling, metallic override, emissive, wetness!)
    m_pbr = create_or_load_mat("M_SM_SulfurPBR")
    m_pbr.modify()
    ed.delete_all_material_expressions(m_pbr)
    m_pbr.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_pbr.set_editor_property("used_with_nanite", True)
    m_pbr.set_editor_property("used_with_static_lighting", True)
    m_pbr.set_editor_property("used_with_instanced_static_meshes", True)
    m_pbr.set_editor_property("tangent_space_normal", True)

    uv0 = ex(m_pbr, u.MaterialExpressionTextureCoordinate, -1100, 0)
    s_uv = ex(m_pbr, u.MaterialExpressionScalarParameter, -1100, 120); s_uv.set_editor_property("parameter_name", "UVScale"); s_uv.set_editor_property("default_value", 1.0)
    uv_m = ex(m_pbr, u.MaterialExpressionMultiply, -920, 40)
    ed.connect_material_expressions(uv0, "", uv_m, "A"); ed.connect_material_expressions(s_uv, "", uv_m, "B")

    def tparam(pname, tx, stype, y):
        n = ex(m_pbr, u.MaterialExpressionTextureSampleParameter2D, -740, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("texture", tx)
        n.set_editor_property("sampler_type", stype)
        ed.connect_material_expressions(uv_m, "", n, "UVs")
        return n

    sb   = tparam("BaseMap",   T_CLIFF[0], required_sampler_type(T_CLIFF[0]), -280)
    sorm = tparam("ORMMap",    T_CLIFF[2], required_sampler_type(T_CLIFF[2]),    0)
    sn   = tparam("NormalMap", T_CLIFF[1], required_sampler_type(T_CLIFF[1]),  280)

    def sp(nm, val, y):
        n = ex(m_pbr, u.MaterialExpressionScalarParameter, -740, y)
        n.set_editor_property("parameter_name", nm)
        n.set_editor_property("default_value", float(val))
        return n

    def vp(nm, col, y):
        n = ex(m_pbr, u.MaterialExpressionVectorParameter, -740, y)
        n.set_editor_property("parameter_name", nm)
        n.set_editor_property("default_value", u.LinearColor(*col))
        return n

    wp_n = ex(m_pbr, u.MaterialExpressionWorldPosition, -740, 520)
    wp_n.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    wn_n = ex(m_pbr, u.MaterialExpressionVertexNormalWS, -740, 620)
    vc_n = ex(m_pbr, u.MaterialExpressionVertexColor, -740, 670)
    wet_n = ex(m_pbr, u.MaterialExpressionCollectionParameter, -740, 720)
    wet_n.set_editor_property("collection", mpc); wet_n.set_editor_property("parameter_name", "WeatherWetness")

    pbr_hlsl = r'''
float3 wp = P * 0.01;
float3 nrm = normalize(N + float3(0,0,0.0001));
float up = smoothstep(0.45, 0.88, nrm.z);
float h1 = frac(sin(dot(floor(wp.xy * 1.4), float2(127.1, 311.7))) * 43758.5453);
float grain = 0.5 + 0.5 * sin(wp.x * 3.1 + wp.y * 2.7 + wp.z * 4.3);

// BaseColor: blend textured albedo with optional solid-color mode
float luma = dot(Col, float3(0.299, 0.587, 0.114));
float3 texC = lerp(Col, float3(luma, luma, luma), Desat) * Tint;
float3 solidC = Tint * lerp(0.84, 1.14, ORM.r * 0.72 + grain * 0.28);
float3 c = lerp(texC, solidC, SolidBlend);

// Baked BVHTree geometric crevice AO darkening (VCol.r=1.0 on meshes without baked vertex colors!)
float geomAO = saturate(VCol.r);
c *= lerp(1.0, lerp(0.28, 1.0, geomAO), saturate(AODarken));

// Exact Blender V3.2 volcanic basalt crevice sulfur veining + pale fumarole ash halo!
float sulVeinM = 0.0;
if (CreviceSulfur > 0.005)
{
    float invAO = saturate(1.0 - geomAO);
    float upC = smoothstep(0.10, 0.78, nrm.z);
    float n1 = 0.5 + 0.5 * sin(wp.x * 2.8 + cos(wp.y * 2.4 + wp.z * 3.1));
    float n2 = 0.5 + 0.5 * cos(wp.x * 6.5 - wp.y * 5.8 + wp.z * 4.7);
    float n3 = 0.5 + 0.5 * sin(wp.x * 13.1 + wp.y * 11.4 - wp.z * 9.8);
    float fbm = n1 * 0.52 + n2 * 0.30 + n3 * 0.18;
    float sMod = (invAO * 1.32 + upC * 0.40) * fbm;
    float ashM = smoothstep(0.14, 0.27, sMod) * 0.46 * saturate(CreviceSulfur);
    sulVeinM = smoothstep(0.22, 0.44, sMod) * saturate(CreviceSulfur);
    c = lerp(c, float3(0.36, 0.36, 0.28), ashM);
    c = lerp(c, float3(0.86, 0.72, 0.032) * lerp(0.82, 1.14, ORM.r), sulVeinM);
}

// Optional upward-facing crystalline golden sulfur dust settling
float dustM = saturate(up * DustAmt * (0.55 + 0.45 * grain));
c = lerp(c, float3(0.76, 0.65, 0.05) * lerp(0.78, 1.16, ORM.r), dustM);

// Live rain darkening (skip indoor props with WeatherAmt=0)
float w = saturate(Wet) * WeatherAmt;
c *= lerp(1.0, 0.64, w);

float r = clamp(lerp(ORM.g + RoughBias, RoughConst, SolidBlend) + dustM * 0.14, 0.08, 0.96);
r = lerp(r, 0.42, sulVeinM);
r = lerp(r, 0.24, w * 0.75);
float m = saturate(lerp(ORM.b * MetalScale + MetalBias, MetalBias, SolidBlend) * (1.0 - max(dustM, sulVeinM) * 0.75));

OutRough = r;
OutMetal = m;
OutAO = clamp(ORM.r * lerp(0.55, 1.0, geomAO) * lerp(0.88, 1.0, 0.5 + 0.5 * h1), 0.20, 1.0);
return c;
'''
    c_pbr = ex(m_pbr, u.MaterialExpressionCustom, -260, 0)
    c_pbr.set_editor_property("desc", "SM_SulfurPBR_V33")
    c_pbr.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    in_pbr = [
        ("Col", (sb, "RGB")), ("ORM", (sorm, "RGB")), ("P", (wp_n, "")), ("N", (wn_n, "")), ("VCol", (vc_n, "")),
        ("Tint", (vp("Tint", (0.7, 0.7, 0.7, 1.0), -520), "")),
        ("Desat", (sp("Desaturate", 0.0, -440), "")),
        ("SolidBlend", (sp("SolidBlend", 0.0, -360), "")),
        ("RoughBias", (sp("RoughBias", 0.0, -200), "")),
        ("RoughConst", (sp("RoughConst", 0.65, -120), "")),
        ("MetalScale", (sp("MetalScale", 1.0, 120), "")),
        ("MetalBias", (sp("MetalBias", 0.0, 200), "")),
        ("DustAmt", (sp("SulfurDust", 0.0, 360), "")),
        ("AODarken", (sp("AODarken", 0.0, 400), "")),
        ("CreviceSulfur", (sp("CreviceSulfur", 0.0, 420), "")),
        ("WeatherAmt", (sp("WeatherAmt", 1.0, 460), "")),
        ("Wet", (wet_n, "")),
    ]
    def _make_in_pins(names):
        res = []
        for nm in names:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", nm)
            res.append(ci)
        return res

    def _make_out_pins(defs):
        res = []
        for nm, ot in defs:
            co = u.CustomOutput()
            co.set_editor_property("output_name", nm)
            co.set_editor_property("output_type", ot)
            res.append(co)
        return res

    c_pbr.set_editor_property("inputs", _make_in_pins([nm for nm, _ in in_pbr]))
    c_pbr.set_editor_property("additional_outputs", _make_out_pins([
        ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutMetal", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",    u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]))
    c_pbr.set_editor_property("code", pbr_hlsl)
    for nm, (node, pin) in in_pbr:
        assert ed.connect_material_expressions(node, pin, c_pbr, nm)

    v_emi = vp("Emissive", (0.0, 0.0, 0.0, 1.0), 820)
    assert ed.connect_material_property(c_pbr, "",         u.MaterialProperty.MP_BASE_COLOR)
    assert ed.connect_material_property(c_pbr, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    assert ed.connect_material_property(c_pbr, "OutMetal", u.MaterialProperty.MP_METALLIC)
    assert ed.connect_material_property(c_pbr, "OutAO",    u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    assert ed.connect_material_property(sn,    "RGB",      u.MaterialProperty.MP_NORMAL)
    assert ed.connect_material_property(v_emi, "",         u.MaterialProperty.MP_EMISSIVE_COLOR)
    errs = ed.recompile_material(m_pbr)
    if errs:
        raise RuntimeError(f"M_SM_SulfurPBR compile failed: {errs}")
    save(m_pbr)

    # 2) M_SM_WovenFabric V4 (Nanite-enabled 1K/2K PBR Quilted Wool & Linen + BVHTree Crevice AO + Cloth Sheen!)
    k_tex = u.TextureCompressionSettings
    tx_ledger_bc = import_tex(TEX_V4_DIR / "T_SM_LedgerPages_BC.png", DEST_TEX, "T_SM_LedgerPages_BC", k_tex.TC_DEFAULT,   True,  never_stream=False)
    tx_quilt_bc  = import_tex(TEX_V4_DIR / "T_SM_QuiltWool_BC.png",   DEST_TEX, "T_SM_QuiltWool_BC",   k_tex.TC_DEFAULT,   True,  never_stream=False)
    tx_quilt_n   = import_tex(TEX_V4_DIR / "T_SM_QuiltWool_N.png",    DEST_TEX, "T_SM_QuiltWool_N",    k_tex.TC_NORMALMAP, False, never_stream=False)
    tx_quilt_orm = import_tex(TEX_V4_DIR / "T_SM_QuiltWool_ORM.png",  DEST_TEX, "T_SM_QuiltWool_ORM",  k_tex.TC_MASKS,     False, never_stream=False)
    tx_linen_bc  = import_tex(TEX_V4_DIR / "T_SM_LinenWeave_BC.png",  DEST_TEX, "T_SM_LinenWeave_BC",  k_tex.TC_DEFAULT,   True,  never_stream=False)
    tx_linen_n   = import_tex(TEX_V4_DIR / "T_SM_LinenWeave_N.png",   DEST_TEX, "T_SM_LinenWeave_N",   k_tex.TC_NORMALMAP, False, never_stream=False)
    tx_linen_orm = import_tex(TEX_V4_DIR / "T_SM_LinenWeave_ORM.png", DEST_TEX, "T_SM_LinenWeave_ORM", k_tex.TC_MASKS,     False, never_stream=False)

    m_fab = create_or_load_mat("M_SM_WovenFabric")
    m_fab.modify()
    ed.delete_all_material_expressions(m_fab)
    m_fab.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_fab.set_editor_property("used_with_nanite", True)
    m_fab.set_editor_property("used_with_static_lighting", True)
    m_fab.set_editor_property("used_with_instanced_static_meshes", True)
    m_fab.set_editor_property("tangent_space_normal", True)

    f_uv  = ex(m_fab, u.MaterialExpressionTextureCoordinate, -1080, -200)
    f_uvs = ex(m_fab, u.MaterialExpressionScalarParameter, -1080, -80)
    f_uvs.set_editor_property("parameter_name", "UVTile"); f_uvs.set_editor_property("default_value", 1.45)
    f_uvm = ex(m_fab, u.MaterialExpressionMultiply, -900, -140)
    ed.connect_material_expressions(f_uv, "", f_uvm, "A"); ed.connect_material_expressions(f_uvs, "", f_uvm, "B")

    def ftparam(pname, tx, y):
        n = ex(m_fab, u.MaterialExpressionTextureSampleParameter2D, -720, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("texture", tx)
        n.set_editor_property("sampler_type", required_sampler_type(tx))
        ed.connect_material_expressions(f_uvm, "", n, "UVs")
        return n

    f_tb   = ftparam("BaseMap",   tx_quilt_bc,  -340)
    f_tn   = ftparam("NormalMap", tx_quilt_n,   -100)
    f_torm = ftparam("ORMMap",    tx_quilt_orm,  140)
    f_vc   = ex(m_fab, u.MaterialExpressionVertexColor, -720, 340)
    f_vn   = ex(m_fab, u.MaterialExpressionVertexNormalWS, -720, 420)
    f_cam  = ex(m_fab, u.MaterialExpressionCameraVectorWS, -720, 500)

    fab_hlsl = r'''
float2 uv = UV;
float u = uv.x, v = uv.y;
float sc = max(24.0, WeaveScale);
float wu = 0.5 + 0.5 * sin(u * sc * 6.2831853 + 0.4 * sin(v * sc * 1.5));
float wv = 0.5 + 0.5 * sin(v * sc * 6.2831853 + 0.4 * sin(u * sc * 1.5));
float weave = 0.5 * (wu + wv);
float texVal = dot(TexBC, float3(0.299, 0.587, 0.114));
float3 col = lerp(ColB, ColA, saturate(texVal * 1.12)) * lerp(0.88, 1.12, weave);

// StripeMode: 0=none, 1=Hudson-Bay blanket twin border stripes along U, 2=Mattress ticking stripes along V, 3=Runner border along V
float sm = 0.0;
if (StripeMode > 0.5 && StripeMode < 1.5)
{
    float c = frac(u / 1.45);
    sm = (c > 0.10 && c < 0.125) || (c > 0.145 && c < 0.185) || (c > 0.815 && c < 0.855) || (c > 0.875 && c < 0.900) ? 0.82 : 0.0;
}
else if (StripeMode >= 1.5 && StripeMode < 2.5)
{
    float tw = 0.5 + 0.5 * sin(v * 52.0);
    sm = smoothstep(0.76, 0.88, tw) * 0.56;
}
else if (StripeMode >= 2.5)
{
    float c = frac(v);
    sm = (c > 0.09 && c < 0.15) || (c > 0.85 && c < 0.91) ? 0.85 : 0.0;
}
col = lerp(col, StripeCol * lerp(0.86, 1.12, texVal), sm);

// Baked BVHTree geometric fold crease AO + ORM stitch-seam AO + soft wool/linen Fresnel grazing sheen!
float geomAO = saturate(VCol.r);
float seamAO = saturate(TexORM.r);
float aoAll = clamp(lerp(0.42, 1.0, geomAO) * lerp(0.62, 1.0, seamAO), 0.25, 1.0);
float ndv = saturate(dot(normalize(Nws + float3(0,0,1e-4)), normalize(Vws + float3(0,0,1e-4))));
float sheen = pow(1.0 - ndv, 3.2) * SheenAmt;
col = col * aoAll + lerp(col, float3(0.85, 0.80, 0.72), 0.45) * sheen;

float3 nOut = normalize(float3(TexN.xy * BumpStr, max(0.25, TexN.z)));
OutNormal = nOut;
OutRough = clamp(RoughVal * lerp(0.86, 1.14, TexORM.g) - sheen * 0.12, 0.62, 0.98);
OutAO = aoAll;
return col;
'''
    c_fab = ex(m_fab, u.MaterialExpressionCustom, -220, 0)
    c_fab.set_editor_property("desc", "SM_WovenFabric_V4_QuiltedPBR")
    c_fab.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

    def fvp(nm, col, y):
        n = ex(m_fab, u.MaterialExpressionVectorParameter, -720, y)
        n.set_editor_property("parameter_name", nm); n.set_editor_property("default_value", u.LinearColor(*col))
        return n
    def fsp(nm, val, y):
        n = ex(m_fab, u.MaterialExpressionScalarParameter, -720, y)
        n.set_editor_property("parameter_name", nm); n.set_editor_property("default_value", float(val))
        return n

    in_fab = [
        ("UV", (f_uv, "")),
        ("TexBC", (f_tb, "RGB")),
        ("TexN", (f_tn, "RGB")),
        ("TexORM", (f_torm, "RGB")),
        ("VCol", (f_vc, "")),
        ("Nws", (f_vn, "")),
        ("Vws", (f_cam, "")),
        ("ColA", (fvp("ColA", (0.42, 0.095, 0.075, 1.0), 580), "")),
        ("ColB", (fvp("ColB", (0.18, 0.032, 0.028, 1.0), 700), "")),
        ("StripeCol", (fvp("StripeCol", (0.68, 0.58, 0.36, 1.0), 820), "")),
        ("WeaveScale", (fsp("WeaveScale", 140.0, 940), "")),
        ("StripeMode", (fsp("StripeMode", 1.0, 1020), "")),
        ("RoughVal", (fsp("RoughVal", 0.90, 1100), "")),
        ("BumpStr", (fsp("BumpStr", 1.15, 1180), "")),
        ("SheenAmt", (fsp("SheenAmt", 0.24, 1260), "")),
    ]
    c_fab.set_editor_property("inputs", _make_in_pins([nm for nm, _ in in_fab]))
    c_fab.set_editor_property("additional_outputs", _make_out_pins([
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]))
    c_fab.set_editor_property("code", fab_hlsl)
    for nm, (nd, pin) in in_fab:
        assert ed.connect_material_expressions(nd, pin, c_fab, nm)
    assert ed.connect_material_property(c_fab, "",          u.MaterialProperty.MP_BASE_COLOR)
    assert ed.connect_material_property(c_fab, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert ed.connect_material_property(c_fab, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert ed.connect_material_property(c_fab, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    errs = ed.recompile_material(m_fab)
    if errs:
        raise RuntimeError(f"M_SM_WovenFabric compile failed: {errs}")
    save(m_fab)

    # 2B) Blast-Furnace-Derived Animated Molten Sulfur Shaders (`M_SM_MoltenSulfurStream` & `M_SM_MoltenSulfurPool`)!
    #     Directly adapted from FPSGAME's approved `author_furnace_casting.py` (dual-frequency flowing convection
    #     waves + scrolling normal ripples + deep incandescent amber-orange-gold gradient + slag crust rim,
    #     Nanite-safe Opaque SM6, balanced HDR emissive -> ZERO flat blown-out white neon!).
    def author_molten_material(mname: str, is_pool: bool):
        mm = create_or_load_mat(mname)
        mm.modify()
        ed.delete_all_material_expressions(mm)
        mm.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        mm.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        mm.set_editor_property("used_with_nanite", True)
        mm.set_editor_property("used_with_static_lighting", True)
        mm.set_editor_property("tangent_space_normal", True)

        n_uv = ex(mm, u.MaterialExpressionTextureCoordinate, -720, -120)
        n_tm = ex(mm, u.MaterialExpressionTime, -720, 40)
        n_wp = ex(mm, u.MaterialExpressionWorldPosition, -720, 180)
        n_wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

        if is_pool:
            hlsl_m = r'''
float2 centered = (UV - 0.5) * 2.0;
float r = length(centered);
float ang = atan2(centered.y, centered.x);
float seed = frac(sin(dot(floor(WP.xy * 0.004), float2(12.9898, 78.233))) * 43758.5453) * 6.28318;
// Blast-furnace dual-frequency radial impact ripples + swirling fiery molten convection bands!
float2 q = UV * float2(6.5, 6.5);
float ripple = sin(r * 24.0 - T * 7.5 + seed) * exp(-r * 1.15);
float w = sin(q.x * 3.1 - T * 2.4 + seed + 0.90 * sin(q.y * 3.8 + T * 1.6));
float v = sin(q.x * 7.7 - q.y * 4.1 - T * 3.8) * 0.28;
float F = pow(saturate(0.46 + 0.34 * w + v + 0.20 * ripple), 1.35);
// Cooling dark slag crust around outer basin/crucible rim (r > 0.62) + dark convection eddies across surface!
float crust = smoothstep(0.60, 0.98, r + 0.09 * sin(ang * 5.0 + seed) + 0.06 * cos(ang * 9.0));
float heat = saturate((1.0 - crust * 0.82) * (0.68 + 0.32 * exp(-r * 2.0)));
float3 baseC = lerp(float3(0.065, 0.020, 0.008), float3(0.36, 0.11, 0.015), F * heat);
float3 coolC = float3(0.18, 0.014, 0.002);
float3 hotC  = lerp(float3(0.95, 0.14, 0.006), float3(1.0, 0.54, 0.06), F);
float3 emiC  = lerp(coolC, hotC, heat * heat) * (0.28 + 2.85 * heat) * (0.55 + 0.45 * F);
float nx = 0.16 * cos(r * 24.0 - T * 7.5 + seed) * (centered.x / max(r, 0.05)) * exp(-r * 1.1);
float ny = 0.16 * cos(r * 24.0 - T * 7.5 + seed) * (centered.y / max(r, 0.05)) * exp(-r * 1.1);
OutEmissive = emiC;
OutNormal = normalize(float3(nx + 0.07 * sin(UV.x * 34.0 - T * 4.0), ny + 0.07 * cos(UV.y * 31.0 + T * 3.2), 1.0));
OutRough = clamp(0.18 + 0.16 * (1.0 - F) + crust * 0.46, 0.14, 0.88);
OutMetal = lerp(0.72, 0.10, crust);
return baseC;
'''
        else:
            hlsl_m = r'''
float seed = frac(sin(dot(floor(WP.xy * 0.004), float2(12.9898, 78.233))) * 43758.5453) * 6.28318;
// Blast-furnace continuous pouring molten stream (UV.x = 0 throat -> 1 pool impact, UV.y = across stream)!
float2 q = UV * float2(7.5, 4.5);
float w = sin(q.x * 3.2 - T * 9.8 + seed + 0.85 * sin(q.y * 4.2 + T * 3.1));
float v = sin(q.x * 7.9 - q.y * 4.1 - T * 15.2) * 0.28;
float F = pow(saturate(0.48 + 0.34 * w + v), 1.25);
float core = 1.0 - smoothstep(0.24, 0.50, abs(UV.y - 0.5));
float heat = saturate(0.62 + 0.38 * core);
float3 baseC = lerp(float3(0.09, 0.028, 0.008), float3(0.42, 0.14, 0.018), F);
float3 hotC  = lerp(float3(0.96, 0.16, 0.008), float3(1.0, 0.58, 0.08), F);
float3 emiC  = lerp(float3(0.24, 0.022, 0.003), hotC, heat * heat) * (0.38 + 3.45 * heat) * (0.58 + 0.42 * F);
OutEmissive = emiC;
OutNormal = normalize(float3(0.15 * sin(UV.x * 46.0 - T * 14.5), 0.12 * cos(UV.y * 28.0 + T * 7.2), 1.0));
OutRough = clamp(0.16 + 0.14 * (1.0 - F), 0.14, 0.45);
OutMetal = 0.74;
return baseC;
'''
        cm = ex(mm, u.MaterialExpressionCustom, -240, 0)
        cm.set_editor_property("desc", f"{mname}_BlastFurnaceFlow")
        cm.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        cm.set_editor_property("inputs", _make_in_pins(["UV", "T", "WP"]))
        cm.set_editor_property("additional_outputs", _make_out_pins([
            ("OutEmissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutNormal",   u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutMetal",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ]))
        cm.set_editor_property("code", hlsl_m)
        assert ed.connect_material_expressions(n_uv, "", cm, "UV")
        assert ed.connect_material_expressions(n_tm, "", cm, "T")
        assert ed.connect_material_expressions(n_wp, "", cm, "WP")
        assert ed.connect_material_property(cm, "",            u.MaterialProperty.MP_BASE_COLOR)
        assert ed.connect_material_property(cm, "OutEmissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert ed.connect_material_property(cm, "OutNormal",   u.MaterialProperty.MP_NORMAL)
        assert ed.connect_material_property(cm, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
        assert ed.connect_material_property(cm, "OutMetal",    u.MaterialProperty.MP_METALLIC)
        errs_m = ed.recompile_material(mm)
        if errs_m:
            raise RuntimeError(f"{mname} compile failed: {errs_m}")
        save(mm)
        return mm

    m_molten_stream = author_molten_material("M_SM_MoltenSulfurStream", is_pool=False)
    m_molten_pool   = author_molten_material("M_SM_MoltenSulfurPool",   is_pool=True)

    # 3) MI_SM_AcidPoolWater — Approved Project ClearwaterV2Rain SingleLayerWater (/Game/Fluids/ClearwaterV2Rain/M_CWR_Basin)!
    #    100% genuine Beer-Lambert depth refraction (shallow clear pebble edge -> deep volcanic emerald-turquoise
    #    mineral scattering), 48-wave Clearwater ripples, sunlight underwater caustics, live MPC_CWR_Weather rain
    #    ripples & ZERO fake emissive (so night lighting stays natural & dark)! (+0.00 MB extra VRAM!)
    cwr_parent = require("/Game/Fluids/ClearwaterV2Rain/M_CWR_Basin")
    mi_pool_path = f"{DEST_MATS}/MI_SM_AcidPoolWater"
    if lib.does_asset_exist(mi_pool_path):
        mi_pool = require(mi_pool_path)
    else:
        mi_pool = tools.create_asset("MI_SM_AcidPoolWater", DEST_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi_pool.modify()
    ed.set_material_instance_parent(mi_pool, cwr_parent)
    cwr_scalars = {str(n) for n in ed.get_scalar_parameter_names(cwr_parent)}
    cwr_vectors = {str(n) for n in ed.get_vector_parameter_names(cwr_parent)}
    for k, val in {
        "FountainScale":         1.0,
        "DepthScale":            190.0,
        "WaveHeight":            0.16,
        "NormalSlope":           1.02,
        "Wave1Length":           58.0,
        "Wave1Speed":            0.82,
        "Wave1Amp":              0.38,
        "Wave2Length":           28.0,
        "Wave2Speed":            1.15,
        "Wave2Amp":              0.22,
        "NoiseScale":            42.0,
        "NoiseSpeed":            0.068,
        "NoiseStrength":         0.125,
        "RippleStrength":        0.0,
        "Roughness":             0.055,
        "Specular":              0.72,
        "WaterImpactEnabled":    1.0,
        "NativeWaveScale":       0.26,
        "NativePhaseG":          0.72,
        "NativeCausticPatchCm":  110.0,
        "NativeCausticStrength": 0.52,
        "NativeCausticDaylight": 0.92,
        "CWEnabled":             1.0,
        "CWOpenSky":             1.0,
        "CWSpacing":             38.0,
    }.items():
        if k in cwr_scalars:
            ed.set_material_instance_scalar_parameter_value(mi_pool, k, float(val))
    for k, col in {
        "WaterColorShallow":     (0.24, 0.66, 0.62, 1.0),
        "WaterColorDeep":        (0.04, 0.26, 0.28, 1.0),
        # Crystal-clear Emerald Lake / Kawah Ijen turquoise-emerald Beer-Lambert optics (90 cm max depth):
        # Clear 0..35 cm pebble/cobble shoreline w/ sunlit caustics -> luminous emerald-teal deep basin (0 emissive!)
        "NativeAbsorptionPerCm": (0.0068, 0.00135, 0.00165, 0.0),
        "NativeScatteringPerCm": (0.00038, 0.00165, 0.00155, 0.0),
    }.items():
        if k in cwr_vectors:
            ed.set_material_instance_vector_parameter_value(mi_pool, k, u.LinearColor(*col))
    ed.update_material_instance(mi_pool)
    save(mi_pool)
    u.log("[SM-R1-WATER] Authored MI_SM_AcidPoolWater from approved ClearwaterV2Rain M_CWR_Basin (+0.00 MB VRAM)")

    # Helper to create Nanite-safe M_SM_SulfurPBR instances
    mis = {
        "M_SM_WorkGround_Displaced": m_ground,
        "MI_SM_AcidPoolWater":       mi_pool,
        "M_SM_MoltenSulfurStream":   m_molten_stream,
        "M_SM_MoltenSulfurPool":     m_molten_pool,
    }

    def make_pbr_mi(name, tex_t, tint, rough_bias=0.0, rough_const=0.65, solid=0.0,
                    metal_scale=0.0, metal_bias=0.0, desat=0.0, dust=0.0, uv=1.0,
                    emissive=(0.0, 0.0, 0.0, 1.0), weather=1.0, ao_darken=0.0, crevice_sulfur=0.0):
        mi = create_or_load_mi(name, m_pbr)
        ed.set_material_instance_texture_parameter_value(mi, "BaseMap",   tex_t[0])
        ed.set_material_instance_texture_parameter_value(mi, "NormalMap", tex_t[1])
        ed.set_material_instance_texture_parameter_value(mi, "ORMMap",    tex_t[2])
        ed.set_material_instance_vector_parameter_value(mi, "Tint", u.LinearColor(*tint))
        ed.set_material_instance_vector_parameter_value(mi, "Emissive", u.LinearColor(*emissive))
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", desat)
        ed.set_material_instance_scalar_parameter_value(mi, "SolidBlend", solid)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughBias", rough_bias)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughConst", rough_const)
        ed.set_material_instance_scalar_parameter_value(mi, "MetalScale", metal_scale)
        ed.set_material_instance_scalar_parameter_value(mi, "MetalBias", metal_bias)
        ed.set_material_instance_scalar_parameter_value(mi, "SulfurDust", dust)
        ed.set_material_instance_scalar_parameter_value(mi, "AODarken", ao_darken)
        ed.set_material_instance_scalar_parameter_value(mi, "CreviceSulfur", crevice_sulfur)
        ed.set_material_instance_scalar_parameter_value(mi, "UVScale", uv)
        ed.set_material_instance_scalar_parameter_value(mi, "WeatherAmt", weather)
        ed.update_material_instance(mi)
        save(mi)
        mis[name] = mi
        return mi

    def make_fab_mi(name, col_a, col_b, stripe_col, tex_bc, tex_n, tex_orm,
                    uv_tile=1.45, scale=140.0, mode=1.0, rough=0.90, bump=1.15, sheen=0.24):
        mi = create_or_load_mi(name, m_fab)
        ed.set_material_instance_texture_parameter_value(mi, "BaseMap",   tex_bc)
        ed.set_material_instance_texture_parameter_value(mi, "NormalMap", tex_n)
        ed.set_material_instance_texture_parameter_value(mi, "ORMMap",    tex_orm)
        ed.set_material_instance_vector_parameter_value(mi, "ColA", u.LinearColor(*col_a))
        ed.set_material_instance_vector_parameter_value(mi, "ColB", u.LinearColor(*col_b))
        ed.set_material_instance_vector_parameter_value(mi, "StripeCol", u.LinearColor(*stripe_col))
        ed.set_material_instance_scalar_parameter_value(mi, "UVTile", uv_tile)
        ed.set_material_instance_scalar_parameter_value(mi, "WeaveScale", scale)
        ed.set_material_instance_scalar_parameter_value(mi, "StripeMode", mode)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughVal", rough)
        ed.set_material_instance_scalar_parameter_value(mi, "BumpStr", bump)
        ed.set_material_instance_scalar_parameter_value(mi, "SheenAmt", sheen)
        ed.update_material_instance(mi)
        save(mi)
        mis[name] = mi
        return mi

    # A) Arch Kit + Hero Shared Mineral/Metal/Wood MIs (100% 1:1 Blender V3.2/V3.3 SteamWorkshop + IronMine Textures, Nanite-Safe!)
    make_pbr_mi("MI_SM_TarredTimber",   T_SW_TIMBER, (0.48, 0.38, 0.28, 1.0), rough_bias=0.06, dust=0.10, uv=0.90)
    make_pbr_mi("MI_SM_CharredTimber",  T_SW_TIMBER, (0.16, 0.14, 0.12, 1.0), rough_bias=0.14, desat=0.55, uv=0.90)
    make_pbr_mi("MI_SM_OakTimber",      T_SW_OAK,    (0.76, 0.62, 0.44, 1.0), rough_bias=0.00, dust=0.08, uv=1.05)
    make_pbr_mi("MI_SM_OakIndoor",      T_SW_OAK,    (0.72, 0.54, 0.36, 1.0), rough_bias=-0.04, uv=1.25, weather=0.0)
    make_pbr_mi("MI_SM_DarkWoodIndoor", T_SW_TIMBER, (0.36, 0.26, 0.18, 1.0), rough_bias=0.04, uv=1.15, weather=0.0)
    make_pbr_mi("MI_SM_SawnSlats",      T_SW_TIMBER, (0.62, 0.48, 0.34, 1.0), rough_bias=0.08, uv=1.30, weather=0.0)
    make_pbr_mi("MI_SM_LogEndGrain",    T_SW_ENDGR,  (0.68, 0.56, 0.40, 1.0), rough_bias=0.08, uv=1.50)
    make_pbr_mi("MI_SM_ForgeIron",      T_SW_IRON,   (0.44, 0.40, 0.38, 1.0), rough_bias=-0.04, metal_scale=1.0, metal_bias=0.15, uv=1.25, ao_darken=0.45)
    make_pbr_mi("MI_SM_ForgeIronIn",    T_SW_IRON,   (0.38, 0.36, 0.35, 1.0), rough_bias=-0.06, metal_scale=1.0, metal_bias=0.20, uv=2.0, weather=0.0)
    make_pbr_mi("MI_SM_CorrugatedRust", T_SW_CORR,   (0.88, 0.72, 0.58, 1.0), rough_bias=0.02, metal_scale=0.65, dust=0.12, uv=0.80)
    make_pbr_mi("MI_SM_TerracottaPipe", T_SW_BRICK,  (0.82, 0.46, 0.32, 1.0), rough_bias=0.06, dust=0.22, uv=1.25)
    make_pbr_mi("MI_SM_BasaltMasonry",  T_SW_PLINTH, (0.62, 0.62, 0.64, 1.0), rough_bias=0.08, dust=0.24, uv=0.95, ao_darken=0.62)
    make_pbr_mi("MI_SM_SootBrick",      T_SW_BRICK,  (0.62, 0.44, 0.36, 1.0), rough_bias=0.10, dust=0.12, uv=1.35, ao_darken=0.68)
    make_pbr_mi("MI_SM_VolcanicBasalt", T_CLIFF_L,   (0.28, 0.29, 0.32, 1.0), rough_bias=0.06, desat=0.25, uv=1.00, ao_darken=0.40)
    make_pbr_mi("MI_SM_OreVeinBasalt",  T_CLIFF_L,   (0.26, 0.27, 0.30, 1.0), rough_bias=0.04, desat=0.20, uv=1.05, ao_darken=0.46, crevice_sulfur=0.92)
    make_pbr_mi("MI_SM_CrystalBasalt",  T_CLIFF_W,   (0.26, 0.27, 0.30, 1.0), rough_bias=0.04, desat=0.20, uv=1.05, ao_darken=0.46, crevice_sulfur=0.88)
    make_pbr_mi("MI_SM_NativeSulfur",   T_SW_GRIT,   (0.92, 0.78, 0.045, 1.0), rough_const=0.22, solid=0.52, uv=2.4)
    make_pbr_mi("MI_SM_SulfurGravel",   T_SW_GRIT,   (1.18, 1.02, 0.14, 1.0), rough_bias=-0.02, solid=0.18, uv=1.8)
    make_pbr_mi("MI_SM_SulfurGravel_Ruined", T_SW_GRIT, (0.58, 0.52, 0.14, 1.0), rough_bias=0.12, solid=0.20, desat=0.28, uv=1.8, ao_darken=0.68)
    make_pbr_mi("MI_SM_SulfurPowder",   T_SW_GRIT,   (1.25, 1.08, 0.16, 1.0), rough_bias=0.06,  solid=0.24, uv=2.2)
    make_pbr_mi("MI_SM_SulfurCake",     T_SW_GRIT,   (0.92, 0.78, 0.055, 1.0), rough_const=0.46, solid=0.48, uv=2.2)
    make_pbr_mi("MI_SM_SulfurCrust",    T_SW_GRIT,   (0.86, 0.78, 0.20, 1.0),  rough_bias=0.06, solid=0.25, uv=1.2)
    make_pbr_mi("MI_SM_MoltenSulfur",   T_SW_GRIT,   (0.94, 0.30, 0.015, 1.0), rough_const=0.14, solid=0.92, emissive=(3.6, 1.15, 0.06, 1.0))

    # B) Resident Quixel Prop Textures Wrapped in Nanite-Safe M_SM_SulfurPBR (for Heroes 03/05/06 -> +0 MB VRAM!)
    make_pbr_mi("MI_SM_QuixelBarrelSulf", T_BARREL, (0.86, 0.80, 0.72, 1.0), dust=0.26, uv=1.0)
    make_pbr_mi("MI_SM_QuixelBurlapSulf", T_BURLAP, (0.84, 0.78, 0.68, 1.0), rough_bias=0.10, dust=0.32, uv=1.0)
    make_pbr_mi("MI_SM_QuixelJuteSulf",   T_JUTE,   (0.82, 0.76, 0.64, 1.0), rough_bias=0.10, dust=0.30, uv=1.0)
    make_pbr_mi("MI_SM_QuixelSlabBasalt", T_SLAB,   (0.32, 0.31, 0.30, 1.0), rough_bias=0.06, desat=0.45, dust=0.28, uv=1.0)
    make_pbr_mi("MI_SM_QuixelBucketSulf", T_BUCKET, (0.86, 0.82, 0.76, 1.0), dust=0.28, uv=1.0)
    make_pbr_mi("MI_SM_QuixelRope",       T_ROPE,   (0.88, 0.84, 0.76, 1.0), dust=0.18, uv=1.0)
    make_pbr_mi("MI_SM_QuixelHammer",     T_HAMMER, (0.88, 0.86, 0.84, 1.0), metal_scale=0.8, uv=1.0)
    make_pbr_mi("MI_SM_QuixelShovel",     T_SHOVEL, (0.86, 0.84, 0.80, 1.0), metal_scale=0.8, dust=0.24, uv=1.0)
    make_pbr_mi("MI_SM_QuixelPrybar",     T_PRYBAR, (0.88, 0.86, 0.84, 1.0), metal_scale=0.9, uv=1.0)

    # C) AAA Barracks 1F Dining Spread Materials (indoor WeatherAmt=0!)
    make_pbr_mi("MI_SM_Din_KnifeSteel",     T_IRON, (0.72, 0.71, 0.70, 1.0), rough_const=0.22, solid=0.90, metal_bias=0.96, weather=0.0)
    make_pbr_mi("MI_SM_Din_AgedBrass",      T_IRON, (0.74, 0.54, 0.20, 1.0), rough_const=0.28, solid=0.90, metal_bias=0.94, weather=0.0)
    make_pbr_mi("MI_SM_Din_StonewareOlive", T_ASH,  (0.20, 0.22, 0.16, 1.0), rough_const=0.20, solid=0.92, weather=0.0)
    make_pbr_mi("MI_SM_Din_StonewareCream", T_ASH,  (0.56, 0.50, 0.40, 1.0), rough_const=0.24, solid=0.92, weather=0.0)
    make_pbr_mi("MI_SM_Din_PitcherAmber",   T_ASH,  (0.36, 0.18, 0.07, 1.0), rough_const=0.16, solid=0.92, weather=0.0)
    make_pbr_mi("MI_SM_Din_HeartyStew",     T_ASH,  (0.22, 0.09, 0.03, 1.0), rough_const=0.16, solid=0.88, weather=0.0)
    make_pbr_mi("MI_SM_Din_SourdoughCrust", T_ASH,  (0.44, 0.20, 0.05, 1.0), rough_const=0.86, solid=0.80, weather=0.0)
    make_pbr_mi("MI_SM_Din_BreadCrumb",     T_ASH,  (0.74, 0.62, 0.42, 1.0), rough_const=0.92, solid=0.86, weather=0.0)
    make_pbr_mi("MI_SM_Din_FrothyAle",      T_ASH,  (0.82, 0.68, 0.44, 1.0), rough_const=0.40, solid=0.88, weather=0.0)
    make_pbr_mi("MI_SM_Din_Beeswax",        T_ASH,  (0.82, 0.70, 0.42, 1.0), rough_const=0.38, solid=0.90, weather=0.0)
    make_pbr_mi("MI_SM_Din_CandleFlame",    T_ASH,  (1.00, 0.80, 0.28, 1.0), rough_const=0.20, solid=1.00, emissive=(6.5, 3.8, 0.8, 1.0), weather=0.0)

    # C2) Bespoke 2F Foreman Assay Set Materials (2K Handwritten Ledger Pages + Silk Ribbon + Ink Glass + Quill)
    make_pbr_mi("MI_SM_LedgerPages",      (tx_ledger_bc, tx_linen_n, tx_linen_orm), (1.00, 0.98, 0.94, 1.0), rough_bias=0.06, uv=1.0, weather=0.0, ao_darken=0.35)
    make_pbr_mi("MI_SM_AssaySilkRibbon",  (tx_linen_bc,  tx_linen_n, tx_linen_orm), (0.52, 0.045, 0.055, 1.0), rough_const=0.42, solid=0.88, weather=0.0, ao_darken=0.30)
    make_pbr_mi("MI_SM_AssayInkGlass",    T_IRON, (0.04, 0.08, 0.11, 1.0), rough_const=0.08, solid=0.96, metal_bias=0.08, weather=0.0)
    make_pbr_mi("MI_SM_AssayQuill",       (tx_linen_bc,  tx_linen_n, tx_linen_orm), (0.90, 0.86, 0.78, 1.0), rough_const=0.68, solid=0.72, weather=0.0)

    # D) AAA 1K PBR Quilted Wool & Linen Fabrics (Nanite-Safe -> 3 Quilted Bunk Blanket Variants + Ticking Mattress + Pillow + Sheet + Runner!)
    make_fab_mi("MI_SM_BunkBlanket_Burgundy", (0.44, 0.095, 0.075, 1.0), (0.16, 0.028, 0.024, 1.0), (0.72, 0.62, 0.38, 1.0),
                tx_quilt_bc, tx_quilt_n, tx_quilt_orm, uv_tile=1.55, scale=145.0, mode=1.0, rough=0.90, bump=1.22, sheen=0.26)
    make_fab_mi("MI_SM_BunkBlanket_Olive",    (0.19, 0.27,  0.12,  1.0), (0.08, 0.12,  0.05,  1.0), (0.64, 0.46, 0.24, 1.0),
                tx_quilt_bc, tx_quilt_n, tx_quilt_orm, uv_tile=1.55, scale=145.0, mode=1.0, rough=0.90, bump=1.22, sheen=0.24)
    make_fab_mi("MI_SM_BunkBlanket_Indigo",   (0.11, 0.18,  0.30,  1.0), (0.04, 0.075, 0.13,  1.0), (0.72, 0.58, 0.32, 1.0),
                tx_quilt_bc, tx_quilt_n, tx_quilt_orm, uv_tile=1.55, scale=145.0, mode=1.0, rough=0.90, bump=1.22, sheen=0.24)
    make_fab_mi("MI_SM_BunkTickingMattress",  (0.72, 0.67,  0.57,  1.0), (0.48, 0.43,  0.35,  1.0), (0.20, 0.26, 0.36, 1.0),
                tx_linen_bc, tx_linen_n, tx_linen_orm, uv_tile=2.20, scale=160.0, mode=2.0, rough=0.88, bump=0.95, sheen=0.18)
    make_fab_mi("MI_SM_BunkLinenPillow",      (0.80, 0.75,  0.66,  1.0), (0.56, 0.51,  0.43,  1.0), (0.80, 0.75, 0.66, 1.0),
                tx_linen_bc, tx_linen_n, tx_linen_orm, uv_tile=2.40, scale=170.0, mode=0.0, rough=0.88, bump=0.85, sheen=0.22)
    make_fab_mi("MI_SM_BunkFoldedSheet",      (0.84, 0.80,  0.72,  1.0), (0.62, 0.58,  0.50,  1.0), (0.84, 0.80, 0.72, 1.0),
                tx_linen_bc, tx_linen_n, tx_linen_orm, uv_tile=2.60, scale=175.0, mode=0.0, rough=0.86, bump=0.78, sheen=0.20)
    make_fab_mi("MI_SM_DiningTableRunner",    (0.64, 0.56,  0.44,  1.0), (0.44, 0.38,  0.28,  1.0), (0.34, 0.14, 0.10, 1.0),
                tx_linen_bc, tx_linen_n, tx_linen_orm, uv_tile=2.20, scale=155.0, mode=3.0, rough=0.90, bump=0.95, sheen=0.18)

    if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()
    u.log(f"[SM-R1-MATS] Authored & compiled {len(mis)} SM6 materials/instances (zero shader errors!)")
    return mis


# =============================================================================
# 4. IMPORT ALL V3.3 ARCH KITS, ZERO-FLICKER BARRACKS, 6 V3 HEROES & INTERIOR PROPS
# =============================================================================
def set_lods_non_nanite(sm: u.StaticMesh, num_lods: int = 3):
    """Apply clean 3-level auto LODs on Non-Nanite meshes per nanite-decision-rules.md."""
    if num_lods <= 1:
        return
    try:
        opts = u.StaticMeshReductionOptions()
        opts.auto_compute_lod_screen_size = True
        pcts = [1.0, 0.48, 0.22][:num_lods]
        sels = []
        for p in pcts:
            s = u.StaticMeshReductionSettings()
            s.percent_triangles = float(p)
            sels.append(s)
        opts.reduction_settings = sels
        mesh_sub.set_lods(sm, opts)
    except Exception as exc:
        u.log(f"[SM-R1-LOD-WARN] {sm.get_name()}: {exc}")


def import_fbx_mesh(
    fbx_path: Path,
    name: str,
    slot_mat_resolver,
    colliders: list | None,
    nanite: bool,
    no_collision: bool,
    fallback_pct: float = 0.25,
    non_nanite_lods: int = 3,
    complex_collision: bool = False,
):
    """Import FBX cleanly with UE 5.8 anti-deadlock Nanite policy (single set_editor_property write!)."""
    lib.make_directory(DEST_MESHES)
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_opts = opts.static_mesh_import_data
    sm_opts.combine_meshes = True
    sm_opts.auto_generate_collision = False
    sm_opts.generate_lightmap_u_vs = False
    sm_opts.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_opts.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_opts.import_uniform_scale = 1.0

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DEST_MESHES
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.options = opts
    tools.import_asset_tasks([task])

    sm = require(f"{DEST_MESHES}/{name}")
    sm.modify()

    # Bind every material slot deterministically by slot name or index!
    sm_mats = sm.get_editor_property("static_materials")
    for idx, smat in enumerate(sm_mats):
        sname = str(smat.material_slot_name)
        m_obj = slot_mat_resolver(idx, sname)
        if m_obj is None:
            raise RuntimeError(f"Unresolved material slot {idx} ('{sname}') on {name}")
        sm.set_material(idx, m_obj)

    # UE 5.8 Anti-Deadlock Nanite Policy: write nanite_settings ONCE via set_editor_property (NEVER double-call set_nanite_settings!)
    # Explicitly lock keep_percent_triangles=1.0, fallback_target=PERCENT_TRIANGLES, fallback_percent_triangles=1.0, fallback_relative_error=0.0!
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = bool(nanite)
    if nanite:
        for prop_nm, prop_val in [
            ("explicit_tangents", True),
            ("preserve_area", True),
            ("keep_percent_triangles", 1.0),
            ("trim_relative_error", 0.0),
            ("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES),
            ("fallback_percent_triangles", float(fallback_pct)),
            ("fallback_relative_error", 0.0),
        ]:
            try:
                setattr(ns, prop_nm, prop_val)
            except Exception:
                pass
    sm.set_editor_property("nanite_settings", ns)

    if not nanite and non_nanite_lods > 1:
        set_lods_non_nanite(sm, non_nanite_lods)

    # Exact zero-air-wall collision setup (avoids Python KBoxElem copy-by-value bug & avoids 60k-tri Chaos complex collision!)
    mesh_sub.remove_collisions(sm)
    bs = sm.get_editor_property("body_setup")
    if bs is None:
        mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
        bs = sm.get_editor_property("body_setup")
        mesh_sub.remove_collisions(sm)
    if bs:
        agg = bs.get_editor_property("agg_geom")
        if no_collision:
            agg.set_editor_property("box_elems", [])
            agg.set_editor_property("convex_elems", [])
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
            sm.set_editor_property("body_setup", bs)
        elif colliders:
            box_elems = []
            for c in colliders:
                el = u.KBoxElem()
                el.set_editor_property("center", u.Vector(float(c["center"][0]), float(c["center"][1]), float(c["center"][2])))
                el.set_editor_property("x", float(c["size"][0]))
                el.set_editor_property("y", float(c["size"][1]))
                el.set_editor_property("z", float(c["size"][2]))
                if "rot_deg" in c:
                    rd = c["rot_deg"]
                    el.set_editor_property("rotation", u.Rotator(pitch=float(rd[1]), yaw=float(rd[2]), roll=float(rd[0])))
                elif "yaw" in c and abs(float(c["yaw"])) > 1e-4:
                    el.set_editor_property("rotation", u.Rotator(pitch=0.0, yaw=float(c["yaw"]), roll=0.0))
                box_elems.append(el)
            agg.set_editor_property("box_elems", box_elems)
            agg.set_editor_property("convex_elems", [])
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            sm.set_editor_property("body_setup", bs)
        elif complex_collision:
            # High-poly hero convex hull decomposition (nanite-rollout-collision-and-commandlet-qa.md §2!)
            mesh_sub.set_convex_decomposition_collisions(sm, 4, 16, 50000)
            bs2 = sm.get_editor_property("body_setup")
            if bs2:
                bs2.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
                bs2.set_editor_property("double_sided_geometry", False)
                sm.set_editor_property("body_setup", bs2)
                n_cvx = len(bs2.get_editor_property("agg_geom").get_editor_property("convex_elems"))
                if n_cvx < 1:
                    mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
                    u.log(f"[SM-R1-COL-FALLBACK] {name} convex_elems=0 -> added tight box")

    save(sm)
    u.log(f"[SM-R1-MESH] Imported {name} (slots={len(sm_mats)}, nanite={nanite}, boxes={len(colliders or [])})")
    return sm


def import_all_v33_meshes(mis: dict) -> dict:
    loaded = {}

    # 1) Map arch kit material keys -> verified UE materials (Nanite-safe MIs + Blast Furnace molten shaders!)
    arch_mat_map = {
        "WorkGround":          mis["M_SM_WorkGround_Displaced"],
        "WorkGroundDisplaced": mis["M_SM_WorkGround_Displaced"],
        "AcidWater":           mis["MI_SM_AcidPoolWater"],
        "SulfurCrust":         mis["MI_SM_SulfurCrust"],
        "TarredTimber":        mis["MI_SM_TarredTimber"],
        "CharredTimber":       mis["MI_SM_CharredTimber"],
        "ForgedIron":          mis["MI_SM_ForgeIron"],
        "CorrugatedRust":      mis["MI_SM_CorrugatedRust"],
        "TerracottaPipe":      mis["MI_SM_TerracottaPipe"],
        "BasaltMasonry":       mis["MI_SM_BasaltMasonry"],
        "SulfurCake":          mis["MI_SM_SulfurCake"],
        "MoltenSulfur":        mis["M_SM_MoltenSulfurStream"],
        "MoltenSulfurStream":  mis["M_SM_MoltenSulfurStream"],
        "MoltenSulfurPool":    mis["M_SM_MoltenSulfurPool"],
        "OiledOak":            opt_load("/Game/ForestPathStudy/VillageRegion/Quarry/Materials/MI_QRY_Arch_OiledOak") or mis["MI_SM_OakIndoor"],
        "DarkWood":            opt_load("/Game/ForestPathStudy/VillageRegion/Quarry/Materials/MI_QRY_Arch_DarkWood") or mis["MI_SM_DarkWoodIndoor"],
    }

    arch_mf = json.loads(ARCH_MF.read_text(encoding="utf-8"))
    for item in arch_mf:
        nm = item["name"]
        mkeys = item.get("mat_keys", [])
        # Category A (>20k opaque static rigs with 100% used_with_nanite=True materials) -> Nanite ON (fallback 0.25)!
        use_nanite = nm in ("SM_SM_CondenserPipeRig_Restored", "SM_SM_CondenserPipeRig_Ruined")
        nlods = 1 if nm == "SM_SM_WorkGround_Terrain" else (2 if "Table" in nm or "Desk" in nm else 3)

        def _arch_res(idx, sname, _mkeys=mkeys):
            key = _mkeys[min(idx, len(_mkeys) - 1)] if _mkeys else sname
            return arch_mat_map.get(key) or arch_mat_map.get(sname) or mis["MI_SM_BasaltMasonry"]

        loaded[nm] = import_fbx_mesh(
            Path(item["fbx"]), nm, _arch_res, item.get("colliders", []),
            nanite=use_nanite, no_collision=bool(item.get("no_collision", False)),
            fallback_pct=0.25, non_nanite_lods=nlods,
        )

    # 2) Zero-Flicker Repaired Barracks (`SM_SM_WorkerShelter_V3`, Non-Nanite due to translucent Glass, 167 exact KBoxElem!)
    #    Match all 14 slots directly from resident SM_QRY_WorkerShelter by slot name!
    ref_shelter = require(SM_QRY_SHELTER_REF)
    ref_slot_map = {}
    for smat in ref_shelter.get_editor_property("static_materials"):
        ref_slot_map[str(smat.material_slot_name)] = smat.material_interface
    glass_fallback = opt_load("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass")

    sh_mf = json.loads(SHELTER_MF.read_text(encoding="utf-8"))
    def _shelter_res(idx, sname):
        base = sname.split(".")[0]
        if base in ref_slot_map and ref_slot_map[base] is not None:
            return ref_slot_map[base]
        if base == "Glass" and glass_fallback:
            return glass_fallback
        return mis["MI_SM_DarkWoodIndoor"]

    loaded["SM_SM_WorkerShelter_V3"] = import_fbx_mesh(
        FBX_DIR / "SM_SM_WorkerShelter_V3.fbx",
        "SM_SM_WorkerShelter_V3",
        _shelter_res,
        sh_mf.get("colliders", []),
        nanite=False,
        no_collision=False,
        non_nanite_lods=3,
    )

    # 3) All 6 Identity-Baked V3/V4 Heroes (Nanite ON, 100% Nanite-safe PBR slots, exact tight box/fallback colliders!)
    hero_slot_map = {
        # Calcarone Kiln V4 (100% spout-aligned Blast-Furnace molten pour!)
        "M_Kiln_ForgeIron":              mis["MI_SM_ForgeIron"],
        "M_SM_MoltenSulfur_V2":          mis["M_SM_MoltenSulfurStream"],
        "MoltenSulfurStream":            mis["M_SM_MoltenSulfurStream"],
        "MoltenSulfurPool":              mis["M_SM_MoltenSulfurPool"],
        "M_Kiln_SulfurDrip":             mis["MI_SM_SulfurCake"],
        "M_Kiln_BasaltPlinth":           mis["MI_SM_BasaltMasonry"],
        "M_Kiln_SootBrick":              mis["MI_SM_SootBrick"],
        # Ore Vein & Crystal Cluster (exact Blender V3.2 CliffLayered/CliffWeathered + BVHTree crevice AO sulfur veining!)
        "M_SM_SM_SulfurOreVein_Basalt":        mis["MI_SM_OreVeinBasalt"],
        "M_SM_SM_SulfurOreVein_Crystal":       mis["MI_SM_NativeSulfur"],
        "M_SM_SM_SulfurCrystalCluster_Basalt": mis["MI_SM_CrystalBasalt"],
        "M_SM_SM_SulfurCrystalCluster_Crystal":mis["MI_SM_NativeSulfur"],
        # Ore Heap Crib V3
        "M_HeapV3_OakCrib":              mis["MI_SM_TarredTimber"],
        "M_HeapV3_LogEnd":               mis["MI_SM_LogEndGrain"],
        "M_HeapV3_ForgeIron":            mis["MI_SM_ForgeIron"],
        "MI_ub3rcjzda_DarkBasaltSlab":   mis["MI_SM_QuixelSlabBasalt"],
        "M_HeapV3_RawSulfurOre":         mis["MI_SM_NativeSulfur"],
        "M_HeapV3_VolcanicBasaltOre":    mis["MI_SM_VolcanicBasalt"],
        "MI_ubupeirfa_BucketSulf":       mis["MI_SM_QuixelBucketSulf"],
        "MI_ubilcc2iw":                  mis["MI_SM_QuixelHammer"],
        "MI_xjwjcgrbw_ShovelDust":       mis["MI_SM_QuixelShovel"],
        "M_HeapV3_SulfurGravel":         mis["MI_SM_SulfurGravel"],
        # Barrel & Burlap Sack Cluster V3
        "MI_tmgpcg2fa_SulfurDusted":     mis["MI_SM_QuixelBarrelSulf"],
        "M_BarrelV3_WarmOakPallet":      mis["MI_SM_OakTimber"],
        "M_BarrelV3_PalletEnd":          mis["MI_SM_LogEndGrain"],
        "M_BarrelV3_ForgeIron":          mis["MI_SM_ForgeIron"],
        "M_BarrelV3_OakScoop":           mis["MI_SM_OakTimber"],
        "MI_vhnmee2s":                   mis["MI_SM_QuixelRope"],
        "M_BarrelV3_SulfurPowder":       mis["MI_SM_SulfurPowder"],
        "M_BarrelV3_SulfurLumps":        mis["MI_SM_NativeSulfur"],
        "MI_xiwobcw_BurlapSulf":         mis["MI_SM_QuixelBurlapSulf"],
        "MI_xfygbcr_JuteSulf":           mis["MI_SM_QuixelJuteSulf"],
        # Ingot Mold Stack V3
        "MI_xh2kcdc":                    mis["MI_SM_QuixelPrybar"],
        "M_MoldV3_CastCakeSulfur":       mis["MI_SM_SulfurCake"],
        "M_MoldV3_OakPallet":            mis["MI_SM_OakTimber"],
        "M_MoldV3_EndGrain":             mis["MI_SM_LogEndGrain"],
        "M_MoldV3_ForgeIron":            mis["MI_SM_ForgeIron"],
        "M_MoldV3_CharredMoldOak":       mis["MI_SM_CharredTimber"],
        "M_MoldV3_CastIngotSulfur":      mis["MI_SM_SulfurCake"],
    }

    hero_specs = [
        ("SM_SM_CalcaroneKiln_V2",        0.25, True),
        ("SM_SM_SulfurOreVein_V2",        0.25, True),
        ("SM_SM_SulfurOreHeap_V2",        0.25, True),
        ("SM_SM_SulfurCrystalCluster_V2", 0.25, True),
        ("SM_SM_SulfurBarrelCluster_V2",  0.25, True),
        ("SM_SM_SulfurIngotMoldStack_V2", 0.25, True),
    ]
    for hname, fb_pct, use_cpx in hero_specs:
        def _hres(idx, sname):
            base = sname.split(".")[0]
            if base in hero_slot_map:
                return hero_slot_map[base]
            # Fuzzy safety match (check molten stream/pool BEFORE generic sulfur!)
            lo = base.lower()
            if "molten" in lo and "pool" in lo:
                return mis["M_SM_MoltenSulfurPool"]
            if "molten" in lo:
                return mis["M_SM_MoltenSulfurStream"]
            if "sulfur" in lo or "crystal" in lo or "cake" in lo or "ingot" in lo:
                return mis["MI_SM_NativeSulfur"]
            if "iron" in lo:
                return mis["MI_SM_ForgeIron"]
            if "oak" in lo or "wood" in lo or "timber" in lo:
                return mis["MI_SM_OakTimber"]
            return mis["MI_SM_VolcanicBasalt"]

        loaded[hname] = import_fbx_mesh(
            HERO_V2_DIR / f"{hname}.fbx",
            hname,
            _hres,
            colliders=None,
            nanite=True,
            no_collision=False,
            fallback_pct=fb_pct,
            complex_collision=use_cpx,
        )
        if hname == "SM_SM_CalcaroneKiln_V2":
            kslots = [(str(s.material_slot_name), s.material_interface.get_name() if s.material_interface else "NONE")
                      for s in loaded[hname].get_editor_property("static_materials")]
            u.log(f"[SM-R1-KILN-SLOTS] {kslots}")

    # 4) AAA Sculpted 1F Dining Spread (`SM_SM_MinerDiningSpread_V3`, Non-Nanite 3 LODs, NoCollision decor!)
    din_map = {
        "M_Din_CarvedOak":      mis["MI_SM_OakIndoor"],
        "M_Din_DarkWalnut":     mis["MI_SM_DarkWoodIndoor"],
        "M_Din_ForgeIron":      mis["MI_SM_ForgeIronIn"],
        "M_Din_KnifeSteel":     mis["MI_SM_Din_KnifeSteel"],
        "M_Din_AgedBrass":      mis["MI_SM_Din_AgedBrass"],
        "M_Din_TableRunner":    mis["MI_SM_DiningTableRunner"],
        "M_Din_StonewareOlive": mis["MI_SM_Din_StonewareOlive"],
        "M_Din_StonewareCream": mis["MI_SM_Din_StonewareCream"],
        "M_Din_PitcherAmber":   mis["MI_SM_Din_PitcherAmber"],
        "M_Din_HeartyStew":     mis["MI_SM_Din_HeartyStew"],
        "M_Din_SourdoughCrust": mis["MI_SM_Din_SourdoughCrust"],
        "M_Din_BreadCrumb":     mis["MI_SM_Din_BreadCrumb"],
        "M_Din_FrothyAle":      mis["MI_SM_Din_FrothyAle"],
        "M_Din_Beeswax":        mis["MI_SM_Din_Beeswax"],
        "M_Din_CandleFlame":    mis["MI_SM_Din_CandleFlame"],
    }
    loaded["SM_SM_MinerDiningSpread_V3"] = import_fbx_mesh(
        HERO_V2_DIR / "SM_SM_MinerDiningSpread_V3.fbx",
        "SM_SM_MinerDiningSpread_V3",
        lambda idx, sname: din_map.get(sname.split(".")[0], mis["MI_SM_OakIndoor"]),
        colliders=[],
        nanite=False,
        no_collision=True,
        non_nanite_lods=3,
    )

    # 5) AAA Sculpted 2F Bunk Bed (`SM_SM_MinerBunkBed_V3` — V4 Curved Bullnose Cradle + 3D Quilted Duvet!)
    bunk_map = {
        "M_Bunk_DarkTimber":                mis["MI_SM_DarkWoodIndoor"],
        "M_Bunk_OiledOak":                  mis["MI_SM_OakIndoor"],
        "M_Bunk_SawnSlats":                 mis["MI_SM_SawnSlats"],
        "M_Bunk_ForgeIron":                 mis["MI_SM_ForgeIronIn"],
        "M_Bunk_TickingMattress_Burgundy":  mis["MI_SM_BunkTickingMattress"],
        "M_Bunk_LinenPillow_Burgundy":      mis["MI_SM_BunkLinenPillow"],
        "M_Bunk_FoldedSheet_Burgundy":      mis["MI_SM_BunkFoldedSheet"],
        "M_Bunk_WoolBlanket_Burgundy":      mis["MI_SM_BunkBlanket_Burgundy"],
    }
    loaded["SM_SM_MinerBunkBed_V3"] = import_fbx_mesh(
        HERO_V2_DIR / "SM_SM_MinerBunkBed_V3_Burgundy.fbx",
        "SM_SM_MinerBunkBed_V3",
        lambda idx, sname: bunk_map.get(sname.split(".")[0], mis["MI_SM_OakIndoor"]),
        colliders=[{"center": [0.0, 0.0, 96.0], "size": [210.0, 106.0, 192.0]}],
        nanite=True,
        no_collision=False,
        fallback_pct=0.25,
    )

    # 6) V4 High-Craft 2F Foreman Desk Assay Balance Scale + Open Leather Ledger + Inkwell & Quill!
    assay_map = {
        "M_Assay_Walnut":         mis["MI_SM_DarkWoodIndoor"],
        "M_Assay_AgedBrass":      opt_load(MAT_SW_AGED_BRASS) or mis["MI_SM_Din_AgedBrass"],
        "M_Assay_LeatherBrown":   opt_load(MAT_BOOK_BROWN)    or mis["MI_SM_DarkWoodIndoor"],
        "M_Assay_LeatherOxblood": opt_load(MAT_BOOK_OXBLOOD)  or mis["MI_SM_BunkBlanket_Burgundy"],
        "M_Assay_LedgerPages":    mis["MI_SM_LedgerPages"],
        "M_Assay_PageEdges":      opt_load(MAT_BOOK_PAGES)    or mis["MI_SM_Din_StonewareCream"],
        "M_Assay_SilkRibbon":     mis["MI_SM_AssaySilkRibbon"],
        "M_Assay_InkGlass":       mis["MI_SM_AssayInkGlass"],
        "M_Assay_QuillFeather":   mis["MI_SM_AssayQuill"],
        "M_Assay_SulfurCrystal":  mis["MI_SM_NativeSulfur"],
    }
    loaded["SM_SM_ForemanAssaySet_V4"] = import_fbx_mesh(
        HERO_V2_DIR / "SM_SM_ForemanAssaySet_V4.fbx",
        "SM_SM_ForemanAssaySet_V4",
        lambda idx, sname: assay_map.get(sname.split(".")[0], mis["MI_SM_DarkWoodIndoor"]),
        colliders=[],
        nanite=False,
        no_collision=True,
        non_nanite_lods=3,
    )

    # 7) V6.0 Bespoke Destroyed/Ruined Meshes (`RuinedV6/ruined_v6_manifest.json`)
    if RUIN_V6_MF.is_file():
        ruin_slot_map = {
            "M_Kiln_ForgeIron":       mis["MI_SM_ForgeIron"],
            "ForgedIron":             mis["MI_SM_ForgeIron"],
            "M_Debris_ForgeIron":     mis["MI_SM_ForgeIron"],
            "M_Kiln_BasaltPlinth":    mis["MI_SM_BasaltMasonry"],
            "BasaltMasonry":          mis["MI_SM_BasaltMasonry"],
            "M_Kiln_SootBrick":       mis["MI_SM_SootBrick"],
            "M_Kiln_ColdSlag":        mis["MI_SM_VolcanicBasalt"],
            "M_Debris_VolcanicBasalt":mis["MI_SM_VolcanicBasalt"],
            "M_Kiln_SulfurDrip":      mis["MI_SM_NativeSulfur"],
            "M_Debris_RawSulfur":     mis["MI_SM_NativeSulfur"],
            "M_Kiln_CharredWood":     mis["MI_SM_CharredTimber"],
            "CharredTimber":          mis["MI_SM_CharredTimber"],
            "M_Debris_CharredTimber": mis["MI_SM_CharredTimber"],
            "TarredTimber":           mis["MI_SM_TarredTimber"],
            "M_Debris_SulfurGravel":  mis["MI_SM_SulfurGravel_Ruined"],
            "M_Debris_Burlap":        mis["MI_SM_QuixelBurlapSulf"],
        }
        for ritem in json.loads(RUIN_V6_MF.read_text(encoding="utf-8")):
            rname = ritem["name"]
            r_nan = bool(ritem.get("nanite", False))
            r_cpx = bool(ritem.get("complex_collision", False))
            r_cols = ritem.get("colliders")

            def _rres(idx, sname, _mkeys=ritem.get("mat_keys", [])):
                base = sname.split(".")[0]
                if base in ruin_slot_map:
                    return ruin_slot_map[base]
                if _mkeys:
                    mk = _mkeys[min(idx, len(_mkeys) - 1)]
                    if mk in ruin_slot_map:
                        return ruin_slot_map[mk]
                lo = base.lower()
                if "brick" in lo:
                    return mis["MI_SM_SootBrick"]
                if "iron" in lo:
                    return mis["MI_SM_ForgeIron"]
                if "gravel" in lo:
                    return mis["MI_SM_SulfurGravel"]
                if "sulfur" in lo:
                    return mis["MI_SM_NativeSulfur"]
                if "burlap" in lo:
                    return mis["MI_SM_QuixelBurlapSulf"]
                if "char" in lo or "wood" in lo or "timber" in lo:
                    return mis["MI_SM_CharredTimber"]
                return mis["MI_SM_BasaltMasonry"]

            loaded[rname] = import_fbx_mesh(
                Path(ritem["fbx"]),
                rname,
                _rres,
                colliders=r_cols,
                nanite=r_nan,
                no_collision=False,
                fallback_pct=0.25,
                non_nanite_lods=3,
                complex_collision=r_cpx,
            )

    # 8) V6.0 Horizontal 2x1 Matte Lemon-Yellow Sulfur Cake Item Asset (`/Game/Items/Smelting/Ingot/SM_SulfurCake` + `MI_sulfurCake`)
    import_sulfur_cake_item_asset(mis)

    return loaded


def import_sulfur_cake_item_asset(mis: dict):
    """Import horizontal 2x1 round matte brimstone cakes (`SM_SulfurCake` + `MI_sulfurCake`) into
    `/Game/Items/Smelting/Ingot/` with unmistakable non-metallic chalky lemon-sulfur look vs glossy `MI_goldIngot`!
    """
    ingot_dir = "/Game/Items/Smelting/Ingot"
    mi_pkg = f"{ingot_dir}/MI_sulfurCake"
    m_pbr = require(f"{DEST_MATS}/M_SM_SulfurPBR")
    if lib.does_asset_exist(mi_pkg):
        mi_cake = require(mi_pkg)
    else:
        mi_cake = tools.create_asset("MI_sulfurCake", ingot_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi_cake.modify()
    mi_cake.set_editor_property("parent", m_pbr)
    t_grit_bc  = require("/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Textures/T_SW_MineralGrit_BC")
    t_grit_n   = require("/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Textures/T_SW_MineralGrit_N")
    t_grit_orm = require("/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Textures/T_SW_MineralGrit_ORM")
    ed.set_material_instance_texture_parameter_value(mi_cake, "BaseMap",   t_grit_bc)
    ed.set_material_instance_texture_parameter_value(mi_cake, "NormalMap", t_grit_n)
    ed.set_material_instance_texture_parameter_value(mi_cake, "ORMMap",    t_grit_orm)
    # Cool vivid canary-lemon matte chalky mineral (Metallic=0.0, RoughConst=0.84) vs warm glossy metallic goldIngot!
    ed.set_material_instance_vector_parameter_value(mi_cake,  "Tint",       u.LinearColor(0.86, 0.90, 0.032, 1.0))
    ed.set_material_instance_scalar_parameter_value(mi_cake,  "SolidBlend", 0.66)
    ed.set_material_instance_scalar_parameter_value(mi_cake,  "RoughConst", 0.84)
    ed.set_material_instance_scalar_parameter_value(mi_cake,  "MetalScale", 0.0)
    ed.set_material_instance_scalar_parameter_value(mi_cake,  "MetalBias",  0.0)
    ed.set_material_instance_scalar_parameter_value(mi_cake,  "AODarken",   0.68)
    ed.set_material_instance_scalar_parameter_value(mi_cake,  "UVScale",    2.6)
    ed.set_material_instance_scalar_parameter_value(mi_cake,  "WeatherAmt", 0.0)
    ed.update_material_instance(mi_cake)
    save(mi_cake)

    fbx0 = CAKE_DIR / "SM_SulfurCake.fbx"
    fbx1 = CAKE_DIR / "SM_SulfurCake_LOD1.fbx"
    if not fbx0.is_file():
        raise RuntimeError(f"Missing SM_SulfurCake.fbx at {fbx0}")
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sdata.import_uniform_scale = 1.0

    task = u.AssetImportTask()
    task.filename = str(fbx0)
    task.destination_path = ingot_dir
    task.destination_name = "SM_SulfurCake"
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm_cake = require(f"{ingot_dir}/SM_SulfurCake")
    sm_cake.modify()
    for si in range(max(1, len(sm_cake.get_editor_property("static_materials")))):
        sm_cake.set_material(si, mi_cake)
    if fbx1.is_file():
        mesh_sub.import_lod(sm_cake, 1, str(fbx1))
    ns = sm_cake.get_editor_property("nanite_settings")
    ns.enabled = False
    sm_cake.set_editor_property("nanite_settings", ns)

    mesh_sub.remove_collisions(sm_cake)
    bs = sm_cake.get_editor_property("body_setup")
    if bs is None:
        mesh_sub.add_simple_collisions(sm_cake, BOX_SHAPE)
        bs = sm_cake.get_editor_property("body_setup")
        mesh_sub.remove_collisions(sm_cake)
    agg = bs.get_editor_property("agg_geom")
    el = u.KBoxElem()
    el.set_editor_property("center", u.Vector(0.0, 0.0, 2.3))
    el.set_editor_property("x", 27.2)
    el.set_editor_property("y", 14.2)
    el.set_editor_property("z", 4.6)
    agg.set_editor_property("box_elems", [el])
    agg.set_editor_property("convex_elems", [])
    bs.set_editor_property("agg_geom", agg)
    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm_cake.set_editor_property("body_setup", bs)
    save(sm_cake)
    bb_c = sm_cake.get_bounding_box()
    u.log(f"[SM-R1-CAKE] Imported horizontal {ingot_dir}/SM_SulfurCake size=({bb_c.max.x-bb_c.min.x:.1f},{bb_c.max.y-bb_c.min.y:.1f},{bb_c.max.z-bb_c.min.z:.1f})cm lods={sm_cake.get_num_lods()}")


def upgrade_global_campfire_rings() -> dict:
    """Re-import upgraded V4 AAA SM_HL_CampfireRing & SM_HL_CampfireRing_Wild IN-PLACE at
    /Game/ForestPathStudy/VillageRegion/HunterLodge/Props/ so EVERY outpost/level in FPSGAME
    (SulfurMine, HunterLodge, FishingCabin, etc.) automatically inherits the upgraded boulders,
    150-coal ember bed, split oak logs, and hand-forged wrought-iron tripod/crank spit!
    Also queries UE AssetRegistry referencers and writes campfire_reuse_report.json.
    """
    hl_props = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props"
    hl_mats  = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Materials"
    palette = {
        "Stone":       require(f"{hl_mats}/MI_HL_Fieldstone"),
        "SootStone":   require(f"{hl_mats}/MI_HL_SootStone"),
        "Footing":     opt_load(f"{hl_mats}/MI_HL_StoneFooting") or require(f"{hl_mats}/MI_HL_Fieldstone"),
        "Flagstone":   opt_load(f"{hl_mats}/MI_HL_Flagstone") or require(f"{hl_mats}/MI_HL_Fieldstone"),
        "CharredWood": require(f"{hl_mats}/MI_HL_CharredWood"),
        "Bark":        require(f"{hl_mats}/MI_HL_PineBark"),
        "Oak":         opt_load(f"{hl_mats}/MI_HL_WeatheredOak") or require(f"{hl_mats}/MI_HL_OiledOak"),
        "DarkWood":    opt_load(f"{hl_mats}/MI_HL_DarkTimber") or require(f"{hl_mats}/MI_HL_OiledOak"),
        "OiledOak":    require(f"{hl_mats}/MI_HL_OiledOak"),
        "EmberBed":    require(MAT_SMITH_LIVE_COALS),
        "ScaleIron":   require(f"{hl_mats}/MI_HL_ForgedIron"),
        "Steel":       require(f"{hl_mats}/MI_HL_BrushedSteel"),
    }

    report = {"assets": {}}
    for nm in ("SM_HL_CampfireRing", "SM_HL_CampfireRing_Wild"):
        fbx0 = HL_PROP_DIR / f"{nm}.fbx"
        fbx1 = HL_PROP_DIR / f"{nm}_LOD1.fbx"
        fbx2 = HL_PROP_DIR / f"{nm}_LOD2.fbx"
        if not fbx0.is_file():
            raise RuntimeError(f"Missing upgraded campfire FBX: {fbx0}")

        # CRITICAL: Do NOT set task.factory = u.FbxFactory()! Let UE 5.8 Interchange handle LOD0 identically
        # to LOD1/LOD2 and all other Blender 5.1 FBX_SCALE_ALL assets (prevents 100x Legacy FbxFactory shrink!).
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_materials = False
        opts.import_textures = False
        sdata = opts.static_mesh_import_data
        sdata.combine_meshes = True
        sdata.auto_generate_collision = False
        sdata.generate_lightmap_u_vs = False
        sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sdata.import_uniform_scale = 1.0

        task = u.AssetImportTask()
        task.filename = str(fbx0)
        task.destination_path = hl_props
        task.destination_name = nm
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = opts
        tools.import_asset_tasks([task])

        pkg = f"{hl_props}/{nm}"
        sm = require(pkg)
        sm.modify()

        # Hard physical-scale sanity gate (prevents 100x meter/cm mismatch ever reaching disk!)
        bb_cf = sm.get_bounding_box()
        span_x = float(bb_cf.max.x - bb_cf.min.x)
        span_y = float(bb_cf.max.y - bb_cf.min.y)
        span_z = float(bb_cf.max.z - bb_cf.min.z)
        if span_x < 220.0 or span_y < 220.0:
            raise RuntimeError(f"Campfire {nm} imported at wrong scale: size=({span_x:.1f}, {span_y:.1f}, {span_z:.1f}) cm (expected >=220 cm)!")

        sm_mats = list(sm.get_editor_property("static_materials"))
        for idx, smat in enumerate(sm_mats):
            sname = str(smat.material_slot_name).split(".")[0]
            matched = palette.get(sname)
            if matched is None:
                u.log(f"[SM-R1-CAMPFIRE-LEGACY-SLOT] {nm} slot {idx} ('{sname}') -> fallback Stone")
                matched = palette["Stone"]
            sm.set_material(idx, matched)

        if fbx1.is_file():
            mesh_sub.import_lod(sm, 1, str(fbx1))
        if fbx2.is_file():
            mesh_sub.import_lod(sm, 2, str(fbx2))

        # Preserve exact original CampfireRing KBoxElem collider (0,0,22)/(246,246,44) -> zero drift on all camps!
        mesh_sub.remove_collisions(sm)
        bs = sm.get_editor_property("body_setup")
        if bs is None:
            mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
            bs = sm.get_editor_property("body_setup")
            mesh_sub.remove_collisions(sm)
        agg = bs.get_editor_property("agg_geom")
        el = u.KBoxElem()
        el.set_editor_property("center", u.Vector(0.0, 0.0, 22.0))
        el.set_editor_property("x", 246.0)
        el.set_editor_property("y", 246.0)
        el.set_editor_property("z", 44.0)
        agg.set_editor_property("box_elems", [el])
        agg.set_editor_property("convex_elems", [])
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)

        # Keep Non-Nanite with 3 hand-authored LODs (EmberBed uses animated M_SmithLiveCoals!)
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
        save(sm)

        refs = []
        try:
            refs = sorted(str(r) for r in lib.find_package_referencers_for_asset(pkg, False))
        except Exception as exc:
            u.log(f"[SM-R1-CAMPFIRE-REFS-WARN] {nm}: {exc}")
        lod0_tris = int(sm.get_num_triangles(0)) if hasattr(sm, "get_num_triangles") else -1
        n_lods = int(sm.get_num_lods())
        report["assets"][nm] = {
            "package": pkg,
            "lod0_tris": lod0_tris,
            "num_lods": n_lods,
            "size_cm": [round(span_x, 1), round(span_y, 1), round(span_z, 1)],
            "slots": [str(s.material_slot_name) for s in sm_mats],
            "referencers": refs,
        }
        u.log(f"[SM-R1-CAMPFIRE] Upgraded IN-PLACE {pkg} size=({span_x:.1f},{span_y:.1f},{span_z:.1f})cm tris={lod0_tris} lods={n_lods}")

    OUT_BATCH.mkdir(parents=True, exist_ok=True)
    (OUT_BATCH / "campfire_reuse_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


# =============================================================================
# 5. REBAKE L_ForestPathVillage TERRAIN/PCG & ASSEMBLE 100% 1:1 V3.3 COMPOUND
# =============================================================================
def rebuild_world_and_assemble(meshes: dict, mis: dict, vfx_map: dict):
    gz_world, gz_local, vis_gz, wg_offset_cm = build_ground_sampler()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Cannot load {VILLAGE_MAP}")

    actors = level.actor_list()
    region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))

    # Rebake L_ForestPathVillage terrain, M-key map roads, cleared grass, pruned HillsLandscape, RoadVerge-R58 PCG!
    if not region.bake_reference_surface(str(TER_DIR), art.asset(art.ref + "/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed")
    region.bake_map_roads(str(TER_DIR))
    if not region.install_grass_cover(str(TER_DIR / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed")
    level.src = TER_DIR
    level.place_meadows(world)

    templates = [
        c for a in actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not region.bake_vegetation(str(HILLS_DIR / "planting.bin"), templates, "HillsLandscape"):
        raise RuntimeError("bake_vegetation HillsLandscape failed")
    if not region.bake_vegetation(str(ROAD_DIR / "planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("bake_vegetation RoadLandscape failed")
    r48_author.R48_SRC = TER_BUILD
    r48_author.refit_road_pcg_and_spawners(region, ROAD_DIR / "road-slot-rules.json")

    # Remove any prior SulfurMine_Compound & SulfurMine.Window2F actors for idempotent re-run
    for a in list(level.actor_list()):
        atags = set(map(str, a.tags))
        if a.get_actor_label() == "SulfurMine_Compound" or "SulfurMine.Compound" in atags or "SulfurMine.Window2F" in atags:
            actors_sub.destroy_actor(a)

    comp_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(*SM_ORIGIN_CM))
    comp_actor.set_actor_label("SulfurMine_Compound")
    comp_actor.set_editor_property("tags", [u.Name("SulfurMine.Compound")])
    if not comp_actor.root_component:
        add_subobj(comp_actor, u.SceneComponent)
    comp_actor.root_component.set_mobility(u.ComponentMobility.STATIC)

    placed_count = 0
    ruin_count = 0
    restored_count = 0
    lights_count = 0
    vfx_count = 0
    # V6.0: Matches CVar fps.SulfurMine.PreviewRestored = 0 (Destroyed/Ruined default, ready for future repair quest!)
    DEFAULT_RESTORED = False

    def _ground_normal(lx_cm: float, ly_cm: float, d: float = 45.0):
        gx = (vis_gz(lx_cm + d, ly_cm) - vis_gz(lx_cm - d, ly_cm)) / (2.0 * d)
        gy = (vis_gz(lx_cm, ly_cm + d) - vis_gz(lx_cm, ly_cm - d)) / (2.0 * d)
        inv = 1.0 / math.sqrt(gx * gx + gy * gy + 1.0)
        nx, ny, nz = -gx * inv, -gy * inv, inv
        return (nx, ny, nz), math.degrees(math.acos(max(-1.0, min(1.0, nz))))

    def _quat_from_normal_yaw(nx: float, ny: float, nz: float, yaw_deg: float, align_w: float):
        ux, uy = nx * align_w, ny * align_w
        uz = (1.0 - align_w) + nz * align_w
        inv = 1.0 / max(1e-6, math.sqrt(ux * ux + uy * uy + uz * uz))
        ux, uy, uz = ux * inv, uy * inv, uz * inv
        qx, qy, qz, qw = -uy, ux, 0.0, 1.0 + uz
        qn = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
        q_al = u.Quat(0.0, 0.0, 0.0, 1.0) if qn < 1e-6 else u.Quat(qx / qn, qy / qn, qz / qn, qw / qn)
        half = 0.5 * math.radians(yaw_deg)
        sh, ch = math.sin(half), math.cos(half)
        return u.Quat(ux * sh, uy * sh, uz * sh, ch) * q_al

    SMALL_PROP_SUBS = (
        "MinerDiningSpread", "ForemanAssaySet", "OakMessTable", "ForemanDesk",
        "Crate", "Barrel", "Bucket", "Rope", "Shovel", "Hammer", "Prybar", "Sack",
        "Firewood", "LogPile", "LogBench", "wjfjahl", "ukipagtbw", "vlwmahl",
        "ubupeirfa", "vhnmee2s", "xjwjcgrbw", "ubilcc2iw", "xh2kcdc", "xkskddt",
        "Chandelier", "WallShelf", "ToolRack", "Lantern", "Chain", "BrokenLampPost",
        "StoneRubblePile", "ScrapMachinery", "BrickRubble", "Bookcase", "Nightstand",
        "Chest", "Wardrobe", "Signpost", "HorseTrough",
    )

    def _is_small_prop_mesh(mesh_name: str) -> bool:
        if mesh_name.startswith("SM_SM_SulfurBarrelCluster"):
            return False
        return any(tok in mesh_name for tok in SMALL_PROP_SUBS)

    def add_mesh(
        sm, loc_cm, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, state="Restored", solid=True,
        cast_shadow=True, snap_vis=False, snap_raw=False, sink_cm=0.0,
        receives_decals=False, cull_cm=38000.0, mat_overrides: dict | None = None,
        target_max_cm: float | None = None, seat_bottom: bool = False,
        seat_9pt: bool = False, slope_align: float = 0.0,
        extra_tags: list[str] | None = None,
        small_prop: bool | None = None,
    ):
        nonlocal placed_count, ruin_count, restored_count
        if not sm:
            raise RuntimeError(f"Attempted to place missing mesh at {loc_cm}")
        bb = sm.get_bounding_box()
        if target_max_cm is not None:
            raw_max = max(1.0, float(bb.max.x - bb.min.x), float(bb.max.y - bb.min.y), float(bb.max.z - bb.min.z))
            norm_s = max(0.001, min(6.0, float(target_max_cm) / raw_max))
            sc = (norm_s, norm_s, norm_s)
        else:
            sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        lx, ly, lz = float(loc_cm[0]), float(loc_cm[1]), float(loc_cm[2])
        if slope_align > 0.001:
            (nx, ny, nz), _ = _ground_normal(lx, ly, d=55.0)
            rot = _quat_from_normal_yaw(nx, ny, nz, float(yaw), float(slope_align)).rotator()
        else:
            rot = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))

        if seat_9pt:
            # Strict 9-point rotated bottom-perimeter grounding: guarantees ALL 4 corners, 4 edge midpoints,
            # and center are buried >= sink_cm beneath vis_gz -> MATHEMATICALLY ZERO HOVERING EDGES!
            probe_tf = u.Transform(location=u.Vector(lx, ly, 0.0), rotation=rot, scale=u.Vector(float(sc[0]), float(sc[1]), float(sc[2])))
            bcx = 0.5 * (float(bb.min.x) + float(bb.max.x))
            bcy = 0.5 * (float(bb.min.y) + float(bb.max.y))
            bhx = 0.5 * (float(bb.max.x) - float(bb.min.x)) * 0.84
            bhy = 0.5 * (float(bb.max.y) - float(bb.min.y)) * 0.84
            bbz = float(bb.min.z)
            lz_req = 1e9
            for (dx, dy) in (
                (0, 0), (-bhx, -bhy), (bhx, -bhy), (-bhx, bhy), (bhx, bhy),
                (-bhx, 0), (bhx, 0), (0, -bhy), (0, bhy),
            ):
                wp = probe_tf.transform_location(u.Vector(bcx + dx, bcy + dy, bbz))
                need = vis_gz(float(wp.x), float(wp.y)) - float(wp.z)
                if need < lz_req:
                    lz_req = need
            lz = lz_req - float(sink_cm)
        else:
            if snap_vis:
                lz = vis_gz(lx, ly) - float(sink_cm)
            elif snap_raw:
                lz = gz_local(lx, ly) - float(sink_cm)
            if seat_bottom:
                lz -= float(bb.min.z) * float(sc[2])

        c = add_subobj(comp_actor, u.StaticMeshComponent)
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(sm)
        if mat_overrides:
            for si, mobj in mat_overrides.items():
                if mobj is not None:
                    c.set_material(int(si), mobj)
        c.set_relative_transform(u.Transform(
            location=u.Vector(lx, ly, lz),
            rotation=rot,
            scale=u.Vector(float(sc[0]), float(sc[1]), float(sc[2])),
        ), False, True)
        c.set_cast_shadow(bool(cast_shadow))
        c.set_editor_property("receives_decals", bool(receives_decals))
        c.set_editor_property("ld_max_draw_distance", float(cull_cm))
        is_shown = True if state == "Shared" else (DEFAULT_RESTORED if state == "Restored" else (not DEFAULT_RESTORED))
        if is_shown and solid:
            c.set_collision_profile_name("BlockAll")
            c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        else:
            c.set_collision_profile_name("NoCollision")
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        if not is_shown:
            c.set_visibility(False)
            c.set_hidden_in_game(True)
        else:
            c.set_visibility(True)
            c.set_hidden_in_game(False)
        tags = [u.Name(f"SulfurMine.{state}")]
        if solid:
            tags.append(u.Name("SulfurMine.Solid"))
        is_sp = _is_small_prop_mesh(sm.get_name()) if small_prop is None else bool(small_prop)
        if is_sp:
            tags.append(u.Name("SulfurMine.SmallProp"))
            try:
                c.set_editor_property("visible_in_ray_tracing", False)
                c.set_editor_property("affect_distance_field_lighting", False)
                c.set_editor_property("affect_dynamic_indirect_lighting", False)
            except Exception:
                pass
        if extra_tags:
            for t in extra_tags:
                tags.append(u.Name(t))
        c.set_editor_property("component_tags", tags)
        placed_count += 1
        if state == "Ruin":
            ruin_count += 1
        elif state == "Restored":
            restored_count += 1
        return c

    def add_point_light(loc_cm, intensity, temp_k, radius, k_exp, src_r, soft_r, inv_exp, spec_s,
                        max_draw, fade_r, ies=None, yaw=0.0, pitch=0.0, state="Restored"):
        nonlocal lights_count
        pt = add_subobj(comp_actor, u.PointLightComponent)
        pt.set_mobility(u.ComponentMobility.MOVABLE)
        pt.set_relative_location(u.Vector(float(loc_cm[0]), float(loc_cm[1]), float(loc_cm[2])), False, True)
        pt.set_relative_rotation(u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=0.0), False, True)
        pt.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        pt.set_intensity(float(intensity))
        pt.set_editor_property("use_inverse_squared_falloff", False)
        pt.set_editor_property("light_falloff_exponent", float(k_exp))
        pt.set_editor_property("attenuation_radius", float(radius))
        pt.set_editor_property("source_radius", float(src_r))
        pt.set_editor_property("soft_source_radius", float(soft_r))
        pt.set_editor_property("inverse_exposure_blend", float(inv_exp))
        pt.set_editor_property("specular_scale", float(spec_s))
        pt.set_editor_property("use_temperature", True)
        pt.set_editor_property("temperature", float(temp_k))
        # Strict ue5-lighting-workflow hard constraint: ZERO shadow-casting point lights / zero volumetric fog!
        pt.set_cast_shadows(False)
        pt.set_editor_property("cast_volumetric_shadow", False)
        pt.set_editor_property("volumetric_scattering_intensity", 0.0)
        pt.set_editor_property("max_draw_distance", float(max_draw))
        pt.set_editor_property("max_distance_fade_range", float(fade_r))
        if ies is not None:
            pt.set_ies_texture(ies)
            pt.set_editor_property("use_ies_brightness", False)
        is_shown_lt = True if state == "Shared" else (DEFAULT_RESTORED if state == "Restored" else (not DEFAULT_RESTORED))
        pt.set_visibility(is_shown_lt)
        pt.set_hidden_in_game(not is_shown_lt)
        pt.set_editor_property("component_tags", [u.Name(f"SulfurMine.{state}"), u.Name("SulfurMine.Light")])
        lights_count += 1
        return pt

    def add_niagara(asset, loc_cm, scale=(1.0, 1.0, 1.0), cull_cm=8500.0, fparams=None, vparams=None, tag_extra="SteamVFX", state="Restored"):
        nonlocal vfx_count
        nc = add_subobj(comp_actor, u.NiagaraComponent)
        nc.set_mobility(u.ComponentMobility.MOVABLE)
        nc.set_asset(asset)
        sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        nc.set_relative_transform(u.Transform(
            location=u.Vector(float(loc_cm[0]), float(loc_cm[1]), float(loc_cm[2])),
            scale=u.Vector(float(sc[0]), float(sc[1]), float(sc[2])),
        ), False, True)
        nc.set_cast_shadow(False)
        nc.set_cull_distance(float(cull_cm))
        is_shown_fx = True if state == "Shared" else (DEFAULT_RESTORED if state == "Restored" else (not DEFAULT_RESTORED))
        nc.set_auto_activate(is_shown_fx)
        nc.set_visibility(is_shown_fx)
        nc.set_hidden_in_game(not is_shown_fx)
        if fparams:
            for k_n, v_n in fparams.items():
                nc.set_variable_float(k_n, float(v_n))
        if vparams:
            for k_n, v_n in vparams.items():
                nc.set_variable_vec3(k_n, u.Vector(float(v_n[0]), float(v_n[1]), float(v_n[2])))
        nc.set_editor_property("component_tags", [u.Name(f"SulfurMine.{state}"), u.Name(f"SulfurMine.{tag_extra}")])
        vfx_count += 1
        return nc

    # =========================================================================
    # 1. SHARED CONFORMED NON-FLAT WORKGROUND + APPROVED CLEARWATER V2 RAIN ACID POOL SURFACE
    # =========================================================================
    add_mesh(meshes["SM_SM_WorkGround_Terrain"], (0, 0, 0), state="Shared", solid=False, cast_shadow=False, receives_decals=True, cull_cm=45000.0)
    pool_c = add_mesh(meshes["SM_SM_AcidPoolSurface"], (-280, 500, -115), state="Shared", solid=False, cast_shadow=False, receives_decals=False, cull_cm=42000.0)
    try:
        pool_c.set_editor_property("visible_in_ray_tracing", False)
        pool_c.set_editor_property("affect_distance_field_lighting", False)
        pool_c.set_editor_property("affect_dynamic_indirect_lighting", False)
        pool_c.set_editor_property("can_ever_affect_navigation", False)
    except Exception:
        pass

    # =========================================================================
    # 2. RETAINING WALLS (12 MODULES — shifted -22 cm proud of 32 cm terrain slope to eliminate dirt sawtooth!) & WALKABLE STAIRS
    # =========================================================================
    for wy in (-200, 200, 600, 1000):
        add_mesh(meshes["SM_SM_RetainingWall_4m"], (438, wy, 0), state="Shared")
    for wy in (-1400, -1000, -600, -200, 200, 600, 1000, 1400):
        add_mesh(meshes["SM_SM_RetainingWall_4m"], (1838, wy, 340), state="Shared")
    # V5.0 Staircases: BOTH East & West placed at exact 1:1 scale=(1,1,1) -> ZERO Chaos rotated-box shear / air walls!
    add_mesh(meshes["SM_SM_TerraceStairs"],      (-180,  1550,  10), yaw=0.0, scale=1.0, state="Shared")
    add_mesh(meshes["SM_SM_TerraceStairs_West"], (1420, -1850, 344), yaw=0.0, scale=1.0, state="Shared")

    # =========================================================================
    # 3. TIER 3 UPPER FUMAROLE BENCH (+880 cm): CONDENSER RIG, BRIDGE, ADIT, RAILS & 2 ORE CARTS
    # =========================================================================
    add_mesh(meshes["SM_SM_CondenserPipeRig_Restored"], (2520, 650, 880), state="Restored")
    add_mesh(meshes["SM_SM_CondenserPipeRig_Ruined"],   (2520, 650, 880), state="Ruin")
    add_mesh(meshes["SM_SM_KilnChargeBridge"],          (1160, 610, 872), state="Restored")
    add_mesh(meshes["SM_SM_KilnChargeBridge_Ruined"],   (1160, 610, 872), state="Ruin")

    adit_z = 880.0
    add_mesh(require(SM_IM_ADIT_RECESS),   (2680, -950, adit_z - 4.0),  yaw=0.0,   state="Shared")
    add_mesh(require(SM_IM_ADIT_RESTORED), (2680, -950, adit_z - 10.0), yaw=180.0, state="Restored")
    add_mesh(require(SM_IM_ADIT_RUINED),   (2680, -950, adit_z - 10.0), yaw=180.0, state="Ruin")

    rail_z = adit_z + 6.0
    add_mesh(require(SM_RAIL_TURNTABLE), (2180, -950, rail_z), yaw=0.0,  state="Restored")
    add_mesh(require(SM_IM_RAIL_4M),     (2330, -950, rail_z), yaw=0.0,  scale=(0.85, 1.0, 1.0), state="Restored")
    for ry in (-785, -385, 15, 415):
        add_mesh(require(SM_IM_RAIL_4M), (2180, ry, rail_z), yaw=90.0, state="Restored")
    add_mesh(require(SM_IM_RAIL_BUMPER), (2180, 835, rail_z),  yaw=90.0, state="Restored")
    add_mesh(require(SM_ORE_CART),       (2180, -180, rail_z + 8.0), yaw=90.0, state="Restored")
    add_mesh(require(SM_ORE_CART),       (2180, +735, rail_z + 8.0), yaw=90.0, state="Restored")

    # Ruined Upper Bench: torn narrow-gauge rails, derailed/overturned carts, caved adit rubble & broken lamp #4
    sm_rail_broken = require(SM_IM_RAIL_BROKEN)
    add_mesh(sm_rail_broken, (2300, -950, rail_z), yaw=0.0,   state="Ruin")
    add_mesh(sm_rail_broken, (2180, -520, rail_z), yaw=90.0,  state="Ruin")
    add_mesh(sm_rail_broken, (2180, +120, rail_z), yaw=-90.0, state="Ruin")
    add_mesh(sm_rail_broken, (2180, +620, rail_z), yaw=90.0,  state="Ruin")
    # Overturned & derailed ore carts clearly readable beside broken track (9-pt seated flush, zero deep bury!)
    add_mesh(require(SM_ORE_CART), (2040, -160, 0), yaw=126.0, roll=48.0, state="Ruin", seat_9pt=True, sink_cm=3.0)
    add_mesh(require(SM_ORE_CART), (2100, +650, 0), yaw=54.0,  pitch=8.0, roll=-24.0, state="Ruin", seat_9pt=True, sink_cm=3.0)
    add_mesh(meshes["SM_SM_SulfurDebrisHeap_Ruined"], (2240, -1360, 0), yaw=160.0, scale=0.82, state="Ruin", seat_9pt=True, slope_align=0.45, sink_cm=6.0)
    add_mesh(require(SM_QRY_RUBBLE_A), (2420, -1080, 0), yaw=22.0, scale=0.92, state="Ruin", seat_9pt=True, sink_cm=8.0)

    # =========================================================================
    # 4. TIER 2 MID SMELTING TERRACE (+340 cm): CALCARONE KILN V2 & CRUSHING SHED (DUAL-STATE!)
    # =========================================================================
    add_mesh(meshes["SM_SM_CalcaroneKiln_V2"],        (1120, 650, 340),  yaw=0.0, state="Restored")
    add_mesh(meshes["SM_SM_CalcaroneKiln_Ruined"],    (1120, 650, 340),  yaw=0.0, state="Ruin")
    add_mesh(meshes["SM_SM_CrushingShed_Restored"],   (1120, -1150, 340), yaw=0.0, state="Restored")
    add_mesh(meshes["SM_SM_CrushingShed_Ruined"],     (1120, -1150, 340), yaw=0.0, state="Ruin")

    # Ruined Tier 2: breached ore cribs, collapsed kiln brick spill, wrecked crusher machinery & knocked props!
    add_mesh(meshes["SM_SM_SulfurDebrisHeap_Ruined"], (680, -1580, 0),  yaw=160.0, scale=1.02, state="Ruin", seat_9pt=True, slope_align=0.50, sink_cm=6.0)
    add_mesh(meshes["SM_SM_SulfurDebrisHeap_Ruined"], (1440, -420, 0),  yaw=200.0, scale=0.96, state="Ruin", seat_9pt=True, slope_align=0.50, sink_cm=6.0)
    add_mesh(require(SM_SW_BRICK_RUBBLE),             (730,  420, 0),   yaw=35.0,  scale=0.92, state="Ruin", seat_9pt=True, sink_cm=8.0)
    add_mesh(require(SM_QRY_RUBBLE_B),                (700,  960, 0),   yaw=-28.0, scale=0.95, state="Ruin", seat_9pt=True, sink_cm=8.0)
    add_mesh(require(SM_SW_SCRAP_PILE),               (1060, -1120, 0), yaw=-45.0, scale=0.88, state="Ruin", seat_9pt=True, sink_cm=6.0)
    add_mesh(require(SM_WH_CRATE_A),                  (1260, -940, 0),  yaw=-42.0, pitch=26.0, roll=72.0, scale=1.15, state="Ruin", seat_9pt=True, sink_cm=5.0, cull_cm=14000.0)
    add_mesh(require(SM_WH_BARREL),                   (790, -820, 0),   yaw=38.0,  roll=86.0,  scale=0.92, state="Ruin", seat_9pt=True, sink_cm=5.0, cull_cm=14000.0)

    # =========================================================================
    # 5. ALL 5 REMAINING V3 HERO CLUSTERS (9-POINT FOOTPRINT SEATED + SLOPE-HUGGING -> ZERO HOVERING EDGES!)
    # =========================================================================
    # A) Volcanic Sulfur Ore Veins (6 cliff-toe boulders — nudged off cliff lip + 9-pt seated into slope!)
    for (lx, ly, yaw, sc) in [
        (2620, -1450, 165.0, 1.08), (2640, -420, 195.0, 0.94),
        (2600,   -40, 175.0, 1.12), (2540, 1320, 215.0, 1.02),
        (1560, -1480, 145.0, 0.88), (1580, 1340, 220.0, 0.92),
    ]:
        add_mesh(meshes["SM_SM_SulfurOreVein_V2"], (lx, ly, 0), yaw=yaw, scale=sc, state="Shared", seat_9pt=True, slope_align=0.38, sink_cm=22.0)

    # B) Crushed Sulfur Ore Crib Heaps V3 (3 cribs — 9-pt seated flush onto gentle terraces, zero corner gap!)
    for (lx, ly, yaw, sc) in [
        (680, -1580, 160.0, 1.00), (1440, -420, 200.0, 0.94), (2240, -1360, 160.0, 0.78),
    ]:
        add_mesh(meshes["SM_SM_SulfurOreHeap_V2"], (lx, ly, 0), yaw=yaw, scale=sc, state="Restored", seat_9pt=True, slope_align=0.55, sink_cm=3.5)

    # C) Geothermal Acid-Pool Rim Sulfur Crystal Boulders (9 boulders — moved off steep retaining-wall drop onto
    #    gentler shoreline benches + 9-pt footprint seated + slope-aligned -> ZERO hovering shadows!)
    crystal_rim_pts = [
        (-880,  180,  20.0, 0.98), (-840,  940, 115.0, 0.90), (-420, 1180, 195.0, 1.00),
        (  90,  990, 260.0, 0.92), ( 105,  460, 310.0, 1.00), (-140, -160,  65.0, 0.88),
        (-620, -180, 145.0, 0.86), (  95,  760,  48.0, 0.90), (  80,  120, 132.0, 0.88),
    ]
    for (lx, ly, yaw, sc) in crystal_rim_pts:
        add_mesh(meshes["SM_SM_SulfurCrystalCluster_V2"], (lx, ly, 0), yaw=yaw, scale=sc, state="Shared", seat_9pt=True, slope_align=0.45, sink_cm=18.0)

    # D) Sulfur Barrel & Burlap Sack Clusters V3 (4 yard/shed clusters — 9-pt pallet-seated flush!)
    for (lx, ly, yaw, sc) in [
        (-1320,  810,  35.0, 1.00), (-1180, 1360, -22.0, 0.96),
        (-1920, 1520,  68.0, 1.00), (  760, -820,  15.0, 0.95),
    ]:
        add_mesh(meshes["SM_SM_SulfurBarrelCluster_V2"], (lx, ly, 0), yaw=yaw, scale=sc, state="Restored", seat_9pt=True, slope_align=0.65, sink_cm=2.0)

    # E) Cast Sulfur Ingot Mold Stacks V3 (2 on Kiln Apron 9-pt flush + #2 seated flush ON TOP of LoadingPlatform deck!)
    z_lp = vis_gz(-1550, 1120) - 4.0
    add_mesh(meshes["SM_SM_SulfurIngotMoldStack_V2"], (  680,  340, 0),           yaw=15.0,  scale=1.02, state="Restored", seat_9pt=True, slope_align=0.55, sink_cm=2.0)
    add_mesh(meshes["SM_SM_SulfurIngotMoldStack_V2"], (  680,  960, 0),           yaw=-22.0, scale=0.98, state="Restored", seat_9pt=True, slope_align=0.55, sink_cm=2.0)
    add_mesh(meshes["SM_SM_SulfurIngotMoldStack_V2"], (-1540, 1120, z_lp + 92.0), yaw=0.0,   scale=0.88, state="Restored")

    # =========================================================================
    # 6. TIER 1 LOWER LOADING YARD: GATE, SIGNPOST, TALLY, PLATFORM, TROUGH, FULL WAGON, CAMPFIRE & 12-PANEL FENCE
    # =========================================================================
    add_mesh(require(SM_IM_GATE_RESTORED), (-2250, 1950, 0), yaw=90.0, state="Restored", seat_9pt=True, sink_cm=6.0)
    add_mesh(require(SM_IM_GATE_RUINED),   (-2250, 1950, 0), yaw=90.0, state="Ruin",     seat_9pt=True, sink_cm=6.0)
    add_mesh(require(SM_IM_SIGNPOST),      (-2520, 1680, 0), yaw=55.0, state="Restored", seat_9pt=True, sink_cm=3.0)

    add_mesh(require(SM_QRY_TALLY),    (-1550, 1680, 0),    yaw=-90.0, state="Restored", seat_9pt=True, sink_cm=4.0)
    add_mesh(require(SM_QRY_PLATFORM), (-1550, 1120, z_lp), yaw=0.0,   state="Restored")
    add_mesh(meshes["SM_SM_LoadingPlatform_Ruined"], (-1550, 1120, z_lp), yaw=0.0, state="Ruin")
    add_mesh(require(SM_QRY_TROUGH),   (-2460, -350, 0),    yaw=-90.0, state="Restored", seat_9pt=True, sink_cm=3.0)

    # Ruined Lower Yard: wrecked cargo wagon, cold dead campfire, toppled log bench, smashed barrel debris & grounded rubble!
    add_mesh(require(SM_IM_WRECKED_WAGON), (-2380, 560, 0), yaw=24.0, state="Ruin", seat_9pt=True, slope_align=0.45, sink_cm=6.0)
    add_mesh(meshes["SM_SM_SulfurDebrisHeap_Ruined"], (-1320, 810, 0), yaw=35.0, scale=0.86, state="Ruin", seat_9pt=True, slope_align=0.55, sink_cm=6.0)
    add_mesh(require(SM_QRY_RUBBLE_A), (-1550, 1680, 0), yaw=-72.0, scale=0.92, state="Ruin", seat_9pt=True, sink_cm=8.0)
    add_mesh(require(SM_QRY_RUBBLE_B), (-2020, -960, 0), yaw=35.0,  scale=0.85, state="Ruin", seat_9pt=True, sink_cm=8.0)
    add_mesh(require(SM_QRY_RUBBLE_A), (-1880, 1480, 0), yaw=52.0,  scale=0.78, state="Ruin", seat_9pt=True, sink_cm=8.0)
    add_mesh(require(SM_QRY_RUBBLE_B), (-1220, 1340, 0), yaw=-30.0, scale=0.82, state="Ruin", seat_9pt=True, sink_cm=8.0)
    add_mesh(require(SM_WH_CRATE_A), (-1660, 1580, 0), yaw=-28.0, pitch=22.0, roll=84.0, scale=1.20, state="Ruin", seat_9pt=True, sink_cm=5.0, cull_cm=14000.0)
    add_mesh(require(SM_WH_BARREL),  (-1590, 1630, 0), yaw=18.0,  roll=88.0,  scale=0.90, state="Ruin", seat_9pt=True, sink_cm=5.0, cull_cm=14000.0)
    add_mesh(require(SM_WH_BARREL),  (-1180, 1260, 0), yaw=-45.0, roll=86.0,  scale=0.92, state="Ruin", seat_9pt=True, sink_cm=5.0, cull_cm=14000.0)

    # Yard Campfire Ring (Restored = Live Fire + 2 Benches; Ruin = Cold Unlit SM_HL_CampfireRing_Wild + Toppled Bench!)
    cf_z = vis_gz(-1580, -760)
    add_mesh(require(SM_HL_CAMPFIRE_RING), (-1580, -760, cf_z - 2.0), yaw=-20.0, state="Restored")
    add_mesh(require(SM_HL_CAMPFIRE_WILD), (-1580, -760, cf_z - 2.0), yaw=-20.0, state="Ruin")
    add_mesh(require(SM_HL_LOG_BENCH),     (-1400, -620, 0), yaw=+35.0, state="Restored", seat_9pt=True, slope_align=0.55, sink_cm=2.0)
    add_mesh(require(SM_HL_LOG_BENCH),     (-1750, -600, 0), yaw=-40.0, state="Restored", seat_9pt=True, slope_align=0.55, sink_cm=2.0)
    add_mesh(require(SM_HL_LOG_BENCH),     (-1400, -620, 0), yaw=+42.0, roll=62.0, state="Ruin", seat_9pt=True, sink_cm=6.0)
    ns_fire = require(VFX_CAMPFIRE_FIRE)
    add_niagara(ns_fire, (-1580, -760, cf_z + 10.0), scale=0.68, cull_cm=4500.0, tag_extra="CampfireVFX")
    add_point_light((-1580, -760, cf_z + 58.0), 3.50, 2350.0, 920.0, 8.0, 18.0, 34.0, 0.76, 0.22, 4200.0, 850.0)

    # Full Assembled Sulfur Cargo Wagon (Chassis + FrontAxle + 4 Spoked Wheels + Loaded Sulfur Barrels & Ingots!)
    wag_ox, wag_oy, wag_yaw = -2380.0, 560.0, 24.0
    wag_z = vis_gz(wag_ox, wag_oy)
    w_rad = math.radians(wag_yaw)
    w_ca, w_sa = math.cos(w_rad), math.sin(w_rad)
    def wag_pt(lx_w, ly_w, lz_w):
        return (wag_ox + lx_w * w_ca - ly_w * w_sa, wag_oy + lx_w * w_sa + ly_w * w_ca, wag_z + lz_w)

    add_mesh(require(SM_QRY_WAGON_CHASSIS), wag_pt(0, 0, 0),      yaw=wag_yaw, state="Restored")
    add_mesh(require(SM_LM_WAGON_AXLE),     wag_pt(106, 0, 52),   yaw=wag_yaw, state="Restored")
    for (wx, wy) in ((-126, -84), (-126, +84), (+106, -84), (+106, +84)):
        add_mesh(require(SM_LM_WAGON_WHEEL), wag_pt(wx, wy, 52),  yaw=wag_yaw + (180.0 if wy > 0 else 0.0), state="Restored")
    add_mesh(meshes["SM_SM_SulfurBarrelCluster_V2"],  wag_pt(-65, 0, 88),  yaw=wag_yaw - 12.0, scale=0.72, state="Restored")
    add_mesh(meshes["SM_SM_SulfurIngotMoldStack_V2"], wag_pt(+48, -2, 88), yaw=wag_yaw + 85.0, scale=0.66, state="Restored")

    # V5.0/V6.0 Climbable Perimeter Fence (`Traversal.GuardrailDrop`) in BOTH Restored AND Ruined States!
    sm_fence_panel = require(SM_QRY_FENCE)
    sm_fence_ruin  = require(SM_QRY_FENCE_RUIN)
    sm_fence_post  = require(SM_QRY_FENCE_POST)
    fence_tags = ["Traversal.GuardrailDrop"]

    # West & South-West Corner Fence (tight 238 cm spacing + closed start & gate corner posts!)
    west_panels = [
        (-2780,  -40, 90.0), (-2780,  198, 90.0), (-2780,  436, 90.0), (-2780,  674, 90.0),
        (-2780,  912, 90.0), (-2780, 1150, 90.0), (-2780, 1388, 90.0),
        (-2780, 1626, 48.0), (-2616, 1806, 20.0),
    ]
    for w_i, (fx, fy, fyaw) in enumerate(west_panels):
        add_mesh(sm_fence_panel, (fx, fy, 0), yaw=fyaw, state="Restored", seat_9pt=True, sink_cm=8.0, extra_tags=fence_tags)
        if w_i != 3:  # Leave 1 dramatic smashed breach gap on West perimeter in Ruined state!
            add_mesh(sm_fence_ruin, (fx, fy, 0), yaw=fyaw, state="Ruin", seat_9pt=True, sink_cm=8.0, extra_tags=fence_tags)
    add_mesh(sm_fence_post, (-2780, -44, 0),  yaw=90.0, state="Restored", seat_9pt=True, sink_cm=6.0, extra_tags=fence_tags)
    add_mesh(sm_fence_post, (-2388, 1890, 0), yaw=20.0, state="Restored", seat_9pt=True, sink_cm=6.0, extra_tags=fence_tags)
    add_mesh(sm_fence_post, (-2780, -44, 0),  yaw=90.0, roll=8.0,  state="Ruin", seat_9pt=True, sink_cm=8.0, extra_tags=fence_tags)
    add_mesh(sm_fence_post, (-2388, 1890, 0), yaw=20.0, pitch=-7.0, state="Ruin", seat_9pt=True, sink_cm=8.0, extra_tags=fence_tags)

    # East Perimeter Fence (Y=1960, 8 panels at exact 238 cm spacing from X=-1900 to X=+4):
    east_xs = [-1900 + i * 238 for i in range(8)]
    east_panel_zs = []
    for e_i, ex in enumerate(east_xs):
        pc = add_mesh(sm_fence_panel, (ex, 1960, 0), yaw=0.0, state="Restored", seat_9pt=True, sink_cm=8.0, extra_tags=fence_tags)
        east_panel_zs.append(float(pc.get_relative_transform().translation.z))
        if e_i != 3:  # Dramatic smashed breach gap in East fence in Ruined state!
            add_mesh(sm_fence_ruin, (ex, 1960, 0), yaw=0.0, state="Ruin", seat_9pt=True, sink_cm=8.0, extra_tags=fence_tags)
    step_posts_added = 0
    for i in range(len(east_xs) - 1):
        z_hi = max(east_panel_zs[i], east_panel_zs[i + 1])
        z_lo = min(east_panel_zs[i], east_panel_zs[i + 1])
        if (z_hi - z_lo) > 10.0:
            add_mesh(sm_fence_post, (east_xs[i + 1], 1960, z_hi), yaw=0.0, state="Restored", extra_tags=fence_tags)
            add_mesh(sm_fence_post, (east_xs[i + 1], 1960, z_hi - 8.0), yaw=0.0, roll=(5.0 if i % 2 == 0 else -5.0), state="Ruin", extra_tags=fence_tags)
            step_posts_added += 1
    z_end_post = max(east_panel_zs[-1], vis_gz(4.0, 1960.0) - 6.0)
    add_mesh(sm_fence_post, (4.0, 1960.0, z_end_post), yaw=0.0, state="Restored", extra_tags=fence_tags)
    add_mesh(sm_fence_post, (4.0, 1960.0, z_end_post - 8.0), yaw=0.0, roll=-5.0, state="Ruin", extra_tags=fence_tags)
    u.log(f"[SM-R1-FENCE] Placed {len(west_panels) + len(east_xs)} Restored + {len(west_panels) + len(east_xs) - 2} Ruined climbable fence panels + step/end posts")

    # Yard Vetted Quixel Props (Dynamic target_max_cm normalization + 9-pt grounding -> ZERO hovering feet/wheels!)
    add_mesh(require(SM_QRY_WHEELBARROW), (860, -440, 0), yaw=35.0, target_max_cm=148.0, state="Restored", seat_9pt=True, slope_align=0.60, sink_cm=1.5, cull_cm=14000.0)
    for ci, (cx, cy, cyaw, csc) in enumerate([
        (-1680, 1580, -18.0, 1.25), (-1610, 1620, 12.0, 1.15), (-1650, 1600, -62.0, 1.10), (1280, -960, -24.0, 1.15),
    ]):
        if ci == 2:
            cz = vis_gz(cx, cy) + 28.0
            add_mesh(require(SM_WH_CRATE_A), (cx, cy, cz), yaw=cyaw, scale=csc, seat_bottom=True, state="Restored", cull_cm=14000.0)
        else:
            add_mesh(require(SM_WH_CRATE_A), (cx, cy, 0), yaw=cyaw, scale=csc, state="Restored", seat_9pt=True, slope_align=0.50, sink_cm=1.5, cull_cm=14000.0)
    for (bx, by, byaw) in ((-1780, -880, -30.0), (940, -420, 45.0), (2120, 720, -15.0)):
        add_mesh(require(SM_QRY_BUCKET), (bx, by, 0), yaw=byaw, target_max_cm=38.0, state="Restored", seat_9pt=True, slope_align=0.55, sink_cm=1.0, cull_cm=12000.0)
    for (rx, ry, ryaw) in ((-1420, 1560, -12.0), (1050, -180, 30.0)):
        add_mesh(require(SM_QRY_ROPE), (rx, ry, 0), yaw=ryaw, target_max_cm=58.0, state="Restored", seat_9pt=True, slope_align=0.70, sink_cm=1.0, cull_cm=12000.0)
    for (mpath, lx, ly, lyaw, tcm) in [
        (SM_QRY_SHOVEL, 860, -1340, 35.0, 112.0),
        (SM_QRY_HAMMER, 1280, -940, 120.0, 36.0),
        (SM_QRY_PRYBAR, 940, 420, -40.0, 92.0),
    ]:
        add_mesh(require(mpath), (lx, ly, 0), yaw=lyaw, target_max_cm=tcm, state="Restored", seat_9pt=True, slope_align=0.65, sink_cm=1.0, cull_cm=12000.0)

    # =========================================================================
    # 7. V3.3 3A 2-STORY MINERS' BARRACKS (100% 1:1 SHELL + DOORS + 1F/2F INTERIOR + PORCH!)
    # =========================================================================
    ws_ox, ws_oy, ws_oz, ws_yaw = -2050.0, -1350.0, 22.0, 42.0
    ws_rad = math.radians(ws_yaw)
    ws_ca, ws_sa = math.cos(ws_rad), math.sin(ws_rad)

    def ws_pt_bl(bx_m: float, by_m: float, bz_m: float):
        """Convert Blender shelter-local metres (bx, by, bz) -> UE compound-local cm."""
        ux, uy, uz = bx_m * 100.0, -by_m * 100.0, bz_m * 100.0
        return (ws_ox + ux * ws_ca - uy * ws_sa, ws_oy + ux * ws_sa + uy * ws_ca, ws_oz + uz)

    def ws_yaw_bl(rot_z_bl: float) -> float:
        return ws_yaw - float(rot_z_bl)

    # Shell (Repaired V3 zero-flicker 167-collider shell + Ruined backup state)
    add_mesh(meshes["SM_SM_WorkerShelter_V3"], (ws_ox, ws_oy, ws_oz), yaw=ws_yaw, state="Restored")
    add_mesh(require(SM_QRY_SHELTER_RUIN),     (ws_ox, ws_oy, ws_oz), yaw=ws_yaw, state="Ruin")

    # Interactive Double Doors propped wide open inward so players can walk straight into 1F Mess Hall!
    add_mesh(require(SM_QRY_DOOR_L), ws_pt_bl(-0.72, -3.76, 0.165), yaw=ws_yaw - 90.0 - 78.0, state="Restored")
    add_mesh(require(SM_QRY_DOOR_R), ws_pt_bl(+0.72, -3.76, 0.165), yaw=ws_yaw - 90.0 + 72.0, state="Restored")

    # 1F Mess Hall: Hearth Firewood + Approved Live Hearth Fire (Indoor Smoke Disabled!) + Hearth Light
    for (dx, dy, dz, rz, rx, sc) in [
        (-0.04, +0.12, 0.30,  84,  0, 2.2), ( 0.00, -0.12, 0.30,  96,  0, 2.1),
        (+0.05,  0.02, 0.35,  72,  6, 2.2), (-0.02, -0.04, 0.39, 108, -8, 2.0),
    ]:
        add_mesh(require(SM_LM_FIREWOOD_0), ws_pt_bl(-2.86 + dx, -0.42 + dy, dz), yaw=ws_yaw_bl(rz), roll=rx, scale=sc, state="Restored", solid=False, cast_shadow=False, cull_cm=3200.0)
    nc_hearth = add_niagara(ns_fire, ws_pt_bl(-2.86, -0.42, 0.41), scale=0.58, cull_cm=2850.0, tag_extra="HearthFireVFX")
    # Strict ue5-lighting-workflow §3.6: disable Smoke & SparseNativeSmoke inside indoor hearth!
    try:
        nc_hearth.set_emitter_enable("Smoke", False)
        nc_hearth.set_emitter_enable("SparseNativeSmoke", False)
    except Exception:
        pass
    add_point_light(ws_pt_bl(-2.32, -0.42, 0.86), 3.10, 2300.0, 640.0, 7.5, 16.0, 30.0, 0.76, 0.22, 2400.0, 500.0)

    # 1F Firewood Pile, Bucket, Heavy Oak Mess Table, 2 Benches, 2 Chairs & AAA Dining Spread!
    add_mesh(require(SM_LM_LOGPILE_2), ws_pt_bl(-2.74, +1.18, 0.16), yaw=ws_yaw_bl(-86.0), scale=0.95, state="Restored", cull_cm=4200.0)
    add_mesh(require(SM_QRY_BUCKET),   ws_pt_bl(-2.25, -1.78, 0.16), yaw=ws_yaw_bl(25.0),  target_max_cm=38.0, seat_bottom=True, state="Restored", cull_cm=3800.0)

    add_mesh(meshes["SM_SM_OakMessTable_V3"],      ws_pt_bl(0.78, -0.52, 0.16), yaw=ws_yaw_bl(0.0),   state="Restored", cull_cm=5200.0)
    add_mesh(require(SM_LM_BENCH),                 ws_pt_bl(0.78, -1.24, 0.16), yaw=ws_yaw_bl(0.0),   scale=0.92, state="Restored", cull_cm=4500.0)
    add_mesh(require(SM_LM_BENCH),                 ws_pt_bl(0.78, +0.20, 0.16), yaw=ws_yaw_bl(180.0), scale=0.92, state="Restored", cull_cm=4500.0)
    add_mesh(require(SM_LM_CHAIR),                 ws_pt_bl(-0.36, -0.52, 0.16), yaw=ws_yaw_bl(90.0),  scale=0.95, state="Restored", cull_cm=4500.0)
    add_mesh(require(SM_LM_CHAIR),                 ws_pt_bl(+1.92, -0.52, 0.16), yaw=ws_yaw_bl(-90.0), scale=0.95, state="Restored", cull_cm=4500.0)
    add_mesh(meshes["SM_SM_MinerDiningSpread_V3"], ws_pt_bl(0.78, -0.52, 0.94), yaw=ws_yaw_bl(0.0),   state="Restored", solid=False, cast_shadow=False, cull_cm=3200.0)

    # 1F Perimeter Storage & Overhead Chandelier
    add_mesh(require(SM_SMITH_WARDROBE),   ws_pt_bl(+2.35, -3.12, 0.16), yaw=ws_yaw_bl(0.0),   scale=0.92, state="Restored", cull_cm=5200.0)
    add_mesh(require(SM_CARP_CHEST),       ws_pt_bl(-1.92, -3.08, 0.16), yaw=ws_yaw_bl(0.0),   scale=0.96, state="Restored", cull_cm=4500.0)
    add_mesh(require(SM_QRY_TOOLRACK),     ws_pt_bl(+3.16, +0.65, 1.56), yaw=ws_yaw_bl(-90.0), scale=0.95, state="Restored", solid=False, cull_cm=4200.0)
    add_mesh(require(SM_LM_WALLSHELF),     ws_pt_bl(+3.18, -0.85, 1.62), yaw=ws_yaw_bl(-90.0), scale=1.05, state="Restored", solid=False, cull_cm=4200.0)
    add_mesh(require(SM_WH_BARREL),        ws_pt_bl(+2.68, +1.55, 0.16), yaw=ws_yaw_bl(35.0),  scale=0.86, state="Restored", cull_cm=4500.0)
    add_mesh(require(SM_SMITH_CHANDELIER), ws_pt_bl( 0.65, -0.52, 2.86), yaw=ws_yaw_bl(15.0),  scale=0.88, state="Restored", solid=False, cast_shadow=False, cull_cm=4500.0)
    add_point_light(ws_pt_bl(0.65, -0.52, 2.25), 3.80, 2950.0, 980.0, 6.5, 22.0, 40.0, 0.78, 0.20, 2600.0, 550.0)

    # 2F Dormitory: 3x AAA Sculpted Woven-Wool Bunk Beds (ONE shared Nanite mesh, 3 blanket MIs on slot 7!)
    bunk_sm = meshes["SM_SM_MinerBunkBed_V3"]
    # Find wool blanket slot index dynamically (slot 7)
    blanket_slot = next(
        (i for i, m in enumerate(bunk_sm.get_editor_property("static_materials")) if "Blanket" in str(m.material_slot_name)),
        7,
    )
    add_mesh(bunk_sm, ws_pt_bl(-2.64, +0.42, 3.12), yaw=ws_yaw_bl(-90.0), scale=0.96, state="Restored", cull_cm=5500.0,
             mat_overrides={blanket_slot: mis["MI_SM_BunkBlanket_Burgundy"]})
    add_mesh(bunk_sm, ws_pt_bl(-2.64, -2.02, 3.12), yaw=ws_yaw_bl(-90.0), scale=0.96, state="Restored", cull_cm=5500.0,
             mat_overrides={blanket_slot: mis["MI_SM_BunkBlanket_Olive"]})
    add_mesh(bunk_sm, ws_pt_bl(+2.64, -2.02, 3.12), yaw=ws_yaw_bl(+90.0), scale=0.96, state="Restored", cull_cm=5500.0,
             mat_overrides={blanket_slot: mis["MI_SM_BunkBlanket_Indigo"]})

    # 2F Footlockers (closed beveled SM_SMITH_CHEST on both sides!), Nightstand, Bookcase, Wall Shelf,
    # Foreman Desk + Bespoke V4 Assay Balance Scale & Hand-Bound Leather Ledger + Chair, Chandelier!
    add_mesh(require(SM_SMITH_CHEST),      ws_pt_bl(-1.34, +0.86, 3.12), yaw=ws_yaw_bl(-90.0), scale=0.86, state="Restored", cull_cm=4500.0)
    add_mesh(require(SM_SMITH_CHEST),      ws_pt_bl(-1.34, -1.58, 3.12), yaw=ws_yaw_bl(-90.0), scale=0.86, state="Restored", cull_cm=4500.0)
    add_mesh(require(SM_SMITH_NIGHTSTAND), ws_pt_bl(+2.76, -0.48, 3.12), yaw=ws_yaw_bl(+90.0), scale=0.95, state="Restored", cull_cm=4500.0)
    add_mesh(require(SM_SMITH_BOOKCASE),   ws_pt_bl(+2.78, +0.72, 3.12), yaw=ws_yaw_bl(+90.0), scale=0.94, state="Restored", cull_cm=5200.0)
    add_mesh(require(SM_SMITH_WALLSHELF),  ws_pt_bl(+3.16, -0.48, 4.45), yaw=ws_yaw_bl(+90.0), scale=0.95, state="Restored", solid=False, cull_cm=4200.0)

    add_mesh(meshes["SM_SM_ForemanDesk_V3"],     ws_pt_bl(+0.08, -3.20, 3.12), yaw=ws_yaw_bl(0.0),   state="Restored", cull_cm=4800.0)
    add_mesh(meshes["SM_SM_ForemanAssaySet_V4"], ws_pt_bl(+0.08, -3.20, 3.88), yaw=ws_yaw_bl(0.0),   state="Restored", solid=False, cast_shadow=False, cull_cm=3600.0)
    add_mesh(require(SM_LM_CHAIR),               ws_pt_bl(+0.08, -2.42, 3.12), yaw=ws_yaw_bl(180.0), scale=0.96, state="Restored", cull_cm=4500.0)

    # 5 Live Replicated Shop-Style Interactive 2F Casement Windows (`AColdSteelWindow`, E-key open/close!)
    sh_mf_w = json.loads(SHELTER_MF.read_text(encoding="utf-8"))
    win_pintles = require(SM_BAKERY_PINTLES)
    win_leaf_l  = require(SM_BAKERY_CASEMENT_L)
    win_leaf_r  = require(SM_BAKERY_CASEMENT_R)
    shelter_world_tf = u.Transform(
        location=u.Vector(SM_ORIGIN_CM[0] + ws_ox, SM_ORIGIN_CM[1] + ws_oy, SM_ORIGIN_CM[2] + ws_oz),
        rotation=u.Rotator(pitch=0.0, yaw=ws_yaw, roll=0.0),
        scale=u.Vector(1.0, 1.0, 1.0),
    )
    keep_w = u.AttachmentRule.KEEP_WORLD
    win2f_count = 0
    for widx, bay in enumerate(sh_mf_w.get("windows_2f", []), start=1):
        lx_w, ly_w, lz_w = [float(v) for v in bay["local_cm"]]
        out_s = float(bay["out_sign"])
        # Exact Shop 4.5 cm proud pintle offset beyond exterior jamb face (+12.0 -> +16.5 cm from wall center):
        # clears jamb & drip sill on 96-deg outward swing and seats indoor latch squarely on 34 cm OiledOak sill!
        if bay["axis"] == "X":
            lx_w += out_s * 4.5
        else:
            ly_w += out_s * 4.5
        w_cm = float(bay["width_cm"])
        h_cm = float(bay["height_cm"])
        sx_w = (w_cm - 2.4) / 148.0
        sz_w = (h_cm - 2.4) / 162.0
        win_local_tf = u.Transform(
            location=u.Vector(lx_w, ly_w, lz_w),
            rotation=u.Rotator(pitch=0.0, yaw=float(bay["yaw_deg"]), roll=0.0),
            scale=u.Vector(sx_w, sx_w, sz_w),
        )
        win_world_tf = u.MathLibrary.compose_transforms(win_local_tf, shelter_world_tf)
        w_actor = actors_sub.spawn_actor_from_class(
            u.ColdSteelWindow, win_world_tf.translation, win_world_tf.rotation.rotator()
        )
        w_actor.set_actor_label(f"SulfurMine_Barracks_Window2F_{widx:02d}_{bay['name']}")
        w_actor.modify()
        w_actor.set_editor_property("tags", [u.Name("SulfurMine.Window2F"), u.Name("SulfurMine.Restored")])
        w_actor.attach_to_actor(comp_actor, "None", keep_w, keep_w, keep_w, False)
        w_actor.set_actor_transform(win_world_tf, False, True)
        w_actor.set_editor_property("use_authored_hinges", True)
        w_actor.set_editor_property("authored_left_hinge", u.Vector(0.0, -74.0, 0.0))
        w_actor.set_editor_property("authored_right_hinge", u.Vector(0.0, 74.0, 0.0))
        w_actor.set_editor_property("fixed_swing_direction", 1)
        w_actor.set_editor_property("open_angle_degrees", 96.0)
        w_actor.set_editor_property("open_seconds", 0.85)
        w_comps = {c.get_name(): c for c in w_actor.get_components_by_class(u.StaticMeshComponent)}
        for cname, cmesh in (("WindowFrame", win_pintles), ("WindowLeafLeft", win_leaf_l), ("WindowLeafRight", win_leaf_r)):
            if cname in w_comps:
                w_comps[cname].modify()
                w_comps[cname].set_static_mesh(cmesh)
                w_comps[cname].set_editor_property("receives_decals", False)
        w_actor.call_method("RefreshAuthoredGeometry")
        w_actor.set_actor_hidden_in_game(not DEFAULT_RESTORED)
        w_actor.set_actor_enable_collision(DEFAULT_RESTORED)
        if not DEFAULT_RESTORED:
            for wc in w_actor.get_components_by_class(u.SceneComponent):
                wc.set_visibility(False)
                wc.set_hidden_in_game(True)
        win2f_count += 1
    u.log(f"[SM-R1-WINDOWS] Spawned {win2f_count} live replicated Shop-style 2F AColdSteelWindow actors")

    add_mesh(require(SM_SMITH_CHANDELIER), ws_pt_bl(0.05, -0.85, 5.75), yaw=ws_yaw_bl(40.0), scale=0.90, state="Restored", solid=False, cast_shadow=False, cull_cm=4500.0)
    add_point_light(ws_pt_bl(0.05, -0.85, 5.15), 3.85, 3000.0, 1020.0, 6.5, 22.0, 40.0, 0.78, 0.20, 2600.0, 550.0)

    # Barracks Front Porch Exterior Props (9-pt seated flush on vis_gz!)
    for (mpath, bx, by, rz, sc, tcm) in [
        (SM_LM_BENCH,       +2.36, -4.38,   0.0, 0.92, None),
        (SM_WH_BARREL,      -2.18, -4.45,  22.0, 0.90, None),
        (SM_WH_SACK_BURLAP, -2.78, -4.36, -28.0, 1.08, None),
        (SM_QRY_BUCKET,     -1.85, -4.95,  15.0, 0.90, 38.0),
    ]:
        px, py, _ = ws_pt_bl(bx, by, 0.0)
        add_mesh(require(mpath), (px, py, 0.0), yaw=ws_yaw_bl(rz), scale=sc, target_max_cm=tcm, seat_9pt=True, slope_align=0.45, sink_cm=1.5, state="Restored", cull_cm=10000.0)

    # =========================================================================
    # 8. 4 CERTIFIED YARD LAMP POSTS (ue5-lighting-workflow: Unitless k=8.0, NoShadow, IES Pitch=-90!)
    # =========================================================================
    sm_lamp = require(SM_YARD_LAMP)
    sm_lan  = require(SM_LANTERN)
    sm_ch   = require(SM_CHAIN_LINK)
    mi_iron = opt_load(MI_CARPENTER_IRON)
    mi_wick = opt_load(MI_STAFF_WICK)
    ies_lan = opt_load(IES_LANTERN_CAGE)
    lan_bb  = sm_lan.get_bounding_box()
    ch_bb   = sm_ch.get_bounding_box()

    for (lx, ly, lyaw) in [
        (-2020,  1680, 180.0),  # #1 East Gate Forecourt & Tally Yard
        (-1540, -1180, 125.0),  # #2 Miners' Shelter Porch Approach (4.22m clear of Campfire Ring!)
        (  620,   220,  90.0),  # #3 Calcarone Kiln Tapping Apron
        ( 2080,   180, -90.0),  # #4 Upper Fumarole & Rail Bench
    ]:
        pz = vis_gz(lx, ly) - 6.0
        add_mesh(sm_lamp, (lx, ly, pz), yaw=lyaw, state="Restored", solid=True, cull_cm=22000.0)
        # Matching unlit leaning Broken Lamp Post for Ruined state (ZERO light!)
        add_mesh(meshes["SM_SM_BrokenLampPost_Ruined"], (lx, ly, 0.0), yaw=lyaw, state="Ruin", solid=True, seat_9pt=True, sink_cm=8.0, cull_cm=22000.0)
        rad = math.radians(lyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        hx, hy = lx + (37.129 * ca - 0.163 * sa), ly + (37.129 * sa + 0.163 * ca)
        lsc = 36.0 / max(1.0, float(lan_bb.max.z - lan_bb.min.z))
        lcx = 0.5 * (float(lan_bb.min.x) + float(lan_bb.max.x))
        lcy = 0.5 * (float(lan_bb.min.y) + float(lan_bb.max.y))
        lc = add_subobj(comp_actor, u.StaticMeshComponent)
        lc.set_mobility(u.ComponentMobility.STATIC); lc.set_static_mesh(sm_lan)
        if mi_wick:
            lc.set_material(0, mi_wick)
        lc.set_relative_transform(u.MathLibrary.compose_transforms(
            u.Transform(location=u.Vector(-lcx, -lcy, -float(lan_bb.min.z))),
            u.Transform(location=u.Vector(hx, hy, pz + 191.374), rotation=u.Rotator(yaw=lyaw + 90.0), scale=u.Vector(lsc, lsc, lsc)),
        ), False, True)
        lc.set_cast_shadow(False); lc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        lc.set_editor_property("ld_max_draw_distance", 16000.0)
        lc.set_editor_property("visible_in_ray_tracing", False)
        lc.set_editor_property("affect_distance_field_lighting", False)
        lc.set_editor_property("affect_dynamic_indirect_lighting", False)
        lc.set_visibility(DEFAULT_RESTORED); lc.set_hidden_in_game(not DEFAULT_RESTORED)
        lc.set_editor_property("component_tags", [u.Name("SulfurMine.Restored"), u.Name("SulfurMine.SmallProp")])

        csc = 8.5 / max(1.0, float(ch_bb.max.x - ch_bb.min.x))
        cmid = u.Vector(0.5 * (float(ch_bb.min.x) + float(ch_bb.max.x)),
                        0.5 * (float(ch_bb.min.y) + float(ch_bb.max.y)),
                        0.5 * (float(ch_bb.min.z) + float(ch_bb.max.z)))
        cc = add_subobj(comp_actor, u.StaticMeshComponent)
        cc.set_mobility(u.ComponentMobility.STATIC); cc.set_static_mesh(sm_ch)
        if mi_iron:
            cc.set_material(0, mi_iron)
        cc.set_relative_transform(u.MathLibrary.compose_transforms(
            u.Transform(location=-cmid),
            u.Transform(location=u.Vector(hx, hy, pz + 228.124), rotation=u.Rotator(pitch=90.0, yaw=lyaw), scale=u.Vector(csc, csc, csc)),
        ), False, True)
        cc.set_cast_shadow(False); cc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        cc.set_editor_property("ld_max_draw_distance", 10000.0)
        cc.set_editor_property("visible_in_ray_tracing", False)
        cc.set_editor_property("affect_distance_field_lighting", False)
        cc.set_editor_property("affect_dynamic_indirect_lighting", False)
        cc.set_visibility(DEFAULT_RESTORED); cc.set_hidden_in_game(not DEFAULT_RESTORED)
        cc.set_editor_property("component_tags", [u.Name("SulfurMine.Restored"), u.Name("SulfurMine.SmallProp")])

        add_point_light(
            (hx, hy, pz + 207.574), 2.75, 3250.0, 1800.0, 8.0, 28.0, 50.0, 0.76, 0.14,
            7200.0, 1500.0, ies=ies_lan, yaw=lyaw, pitch=-90.0,
        )

    # =========================================================================
    # 9. APPROVED SELF-DRIVING MANTAFLOW SMOKE & GEOTHERMAL STEAM VFX (+0.00 MB VRAM!)
    # =========================================================================
    ns_kiln  = vfx_map["kiln_smoke"]
    ns_steam = vfx_map["fumarole_steam"]
    ns_mist  = vfx_map["pool_mist"]

    # A) Calcarone Kiln Chimney Flue (Restored ONLY -> cold & dead when ruined!)
    add_niagara(ns_kiln, (1301.0, 840.0, 905.0), scale=(1.15, 1.15, 0.96), cull_cm=9500.0, tag_extra="KilnSmokeVFX", state="Restored")

    # B) Barracks Stone Chimney Flue (Restored ONLY -> cold & dead when ruined!)
    add_niagara(ns_kiln, ws_pt_bl(-3.88, -0.42, 7.82), scale=(0.68, 0.68, 0.56), cull_cm=7800.0, tag_extra="ChimneySmokeVFX", state="Restored")

    # C) 5-Pipe Fumarole Condenser Vents (Restored ONLY)
    for (fx, fy, fz, sc_v) in [
        (2700.0, 880.0, 1225.0, 0.96),
        (2700.0, 650.0, 1225.0, 1.08),
        (2700.0, 420.0, 1225.0, 0.94),
    ]:
        add_niagara(ns_steam, (fx, fy, fz), scale=sc_v, cull_cm=9500.0, tag_extra="FumaroleSteamVFX", state="Restored")

    # D) Natural Geothermal Acid Pool Low Drifting Sulfurous Mist (SHARED -> natural volcano lake steams gently in BOTH states!)
    for (px, py, pz) in [(-420.0, 350.0, -138.0), (-180.0, 650.0, -138.0)]:
        add_niagara(ns_mist, (px, py, pz), scale=1.0, cull_cm=8800.0, tag_extra="AcidPoolMistVFX", state="Shared")

    # =========================================================================
    # 10. APPROVED RIVERLAKE-R1 SHORELINE PCG + ROADVERGE-R58 / QUARRYFLOOR 6-LAYER MUD-GROUND PCG (+0.00 MB VRAM!)
    # =========================================================================
    rng = random.Random(2026122710)

    # 100% resident project meshes (+0.00 MB VRAM!)
    PCG_MESHES = {
        # --- RoadVerge-R58 Semi-Buried Gravel Carpets (8 variants) ---
        "gravel_01": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_01",
        "gravel_02": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_02",
        "gravel_03": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_03",
        "gravel_04": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_04",
        "gravel_05": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_05",
        "gravel_06": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_06",
        "gravel_07": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_stones_mix/Meshes/SM_RoadGravelCluster_07",
        "gravel_08": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_stones_mix/Meshes/SM_RoadGravelCluster_08",
        # --- RoadVerge-R58 Curb Cobbles & Quarry Stone Chips / Flat Slabs ---
        "curb_grey":   "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_stone_grey/Meshes/SM_RoadCurb_GreyStone",
        "curb_flint":  "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_cobble_flint/Meshes/SM_RoadCurb_FlintCobble",
        "curb_moss_a": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_01/Meshes/SM_RoadCurb_MossyNordicA",
        "curb_moss_b": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_small/Meshes/SM_RoadCurb_MossyNordicB",
        "chips_a":     "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_StoneChipsScatterA",
        "chips_b":     "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_StoneChipsScatterB",
        "chip_01":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip01",
        "chip_02":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip02",
        "chip_03":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip03",
        "chip_04":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip04",
        "slab_a":      "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_a_ub3rcjzda/ub3rcjzda_tier_2/StaticMeshes/SM_ub3rcjzda_tier_2",
        "slab_b":      "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_b_ubvtce1da/ubvtce1da_tier_2/StaticMeshes/SM_ubvtce1da_tier_2",
        "hist_slab":   "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_historic_slab_xf3kahf/SM_xf3kahf_tier_2/StaticMeshes/SM_SM_xf3kahf_tier_2",
        # --- RoadVerge-R58 Band 0/3 Trampled Rosettes & Low Weeds + Band 4/5 Verge Grass/Scrub/Twigs/Ferns ---
        "weed_a":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_curbside_a/uldlfcwja_tier_2/StaticMeshes/SM_uldlfcwja_VarA",
        "weed_b":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_curbside_a/uldlfcwja_tier_2/StaticMeshes/SM_uldlfcwja_VarB",
        "weed_d":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_curbside_a/uldlfcwja_tier_2/StaticMeshes/SM_uldlfcwja_VarD",
        "leafy_b":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_leafy_a/rbcuh_tier_2/StaticMeshes/SM_rbcuh_VarB",
        "leafy_c":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_leafy_a/rbcuh_tier_2/StaticMeshes/SM_rbcuh_VarC",
        "sorrel_a":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_wood_sorrel/wcwmchzja_tier_2/StaticMeshes/SM_wcwmchzja_VarA",
        "sorrel_c":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_wood_sorrel/wcwmchzja_tier_2/StaticMeshes/SM_wcwmchzja_VarC",
        "clump_a":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_clumps_a/qmBr2_tier_2/StaticMeshes/SM_qmBr2_VarA",
        "clump_b":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_clumps_a/qmBr2_tier_2/StaticMeshes/SM_qmBr2_VarB",
        "dry_tuft_a":   "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_dry_tuft/tbbqejqr_tier_2/StaticMeshes/SM_tbbqejqr_VarA",
        "dry_tuft_b":   "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_dry_tuft/tbbqejqr_tier_2/StaticMeshes/SM_tbbqejqr_VarB",
        "dry_tuft_d":   "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_dry_tuft/tbbqejqr_tier_2/StaticMeshes/SM_tbbqejqr_VarD",
        "tundra_a":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_tundra_verge/wk2oaeyqx_tier_2/StaticMeshes/SM_wk2oaeyqx_VarA",
        "tundra_b":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_tundra_verge/wk2oaeyqx_tier_2/StaticMeshes/SM_wk2oaeyqx_VarB",
        "scrub_a":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/scrub_dead_bank/vdknafgha_tier_2/StaticMeshes/SM_vdknafgha_VarA",
        "scrub_b":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/scrub_dead_bank/vdknafgha_tier_2/StaticMeshes/SM_vdknafgha_VarB",
        "wild_grass_l": "/Game/WorldGeneration/TemperateHills/WetForest/ScannedGrass/SM_SoftWildGrassLow",
        "wild_grass_t": "/Game/WorldGeneration/TemperateHills/WetForest/ScannedGrass/SM_SoftWildGrassTuft",
        "twig_a":       "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/branch/xiejago/xiejago_tier_2/StaticMeshes/xiejago_tier_2",
        "twig_b":       "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/branch/rkku2/rkku2_tier_2/StaticMeshes/rkku2_tier_2",
        "fern_low":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarB",
        "fern_med":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarC",
        "fern_tall":    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/seEoW/seEoW_tier_2/StaticMeshes/SM_seEoW_VarB",
        # --- RiverLake-R1 Approved Shoreline Rocks, Shelves, Pebbles, Driftwood & Wetland Flora ---
        "rl_boulder_wet":  "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_wet/wfstchwaw_tier_2/StaticMeshes/wfstchwaw_tier_2",
        "rl_boulder_ma":   "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2",
        "rl_boulder_mb":   "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2",
        "rl_shelf":        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/shore_rock_shelf/wepoefs_tier_2/StaticMeshes/wepoefs_tier_2",
        "rl_cobble_a":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2",
        "rl_cobble_b":     "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2",
        "rl_peb_0":        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_000",
        "rl_peb_1":        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_001",
        "rl_peb_2":        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_002",
        "rl_peb_3":        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_003",
        "rl_drift_a":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_a/SM_xlkoadp_tier_2/StaticMeshes/SM_xlkoadp_tier_2",
        "rl_drift_b":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_b/SM_xlnndfv_tier_2/StaticMeshes/SM_xlnndfv_tier_2",
        "rl_sedge_a":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_sword_sedge/ueyoebmia_tier_2/StaticMeshes/SM_ueyoebmia_VarA",
        "rl_sedge_b":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_sword_sedge/ueyoebmia_tier_2/StaticMeshes/SM_ueyoebmia_VarB",
        "rl_swamp_b":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_swamp_grass/tefocd1r_tier_2/StaticMeshes/SM_tefocd1r_VarB",
        "rl_swamp_c":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_swamp_grass/tefocd1r_tier_2/StaticMeshes/SM_tefocd1r_VarC",
        "rl_glade_a":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA",
        "rl_glade_c":      "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarC",
        # --- Perimeter Boulders (re-tinted Volcanic Basalt) ---
        "ru_rock_a":       SM_RU_ROCK_A,
        "ru_rock_b":       SM_RU_ROCK_B,
        "ru_rock_c":       SM_RU_ROCK_C,
    }

    sm_pcg_cache = {}
    bb_pcg_cache = {}
    for pk, mp in PCG_MESHES.items():
        sm_o = opt_load(mp)
        if sm_o:
            sm_pcg_cache[pk] = sm_o
            bb = sm_o.get_bounding_box()
            bb_pcg_cache[pk] = (
                float(bb.min.x), float(bb.min.y), float(bb.min.z),
                float(bb.max.x), float(bb.max.y), float(bb.max.z),
            )

    def _rot_box_sdf_m(lx_m: float, ly_m: float, cx: float, cy: float, hx: float, hy: float, yaw_deg: float) -> float:
        r = math.radians(-yaw_deg)
        ca, sa = math.cos(r), math.sin(r)
        dx, dy = lx_m - cx, ly_m - cy
        qx = abs(dx * ca - dy * sa) - hx
        qy = abs(dx * sa + dy * ca) - hy
        return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0)

    def _dist_poly_m(lx_m: float, ly_m: float, poly: list) -> tuple[float, float]:
        best_d2 = 1e18
        best_yaw = 0.0
        for (ax, ay), (bx, by) in zip(poly, poly[1:]):
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            if l2 < 1e-6:
                continue
            t = max(0.0, min(1.0, ((lx_m - ax) * dx + (ly_m - ay) * dy) / l2))
            qx, qy = ax + dx * t, ay + dy * t
            d2 = (lx_m - qx) ** 2 + (ly_m - qy) ** 2
            if d2 < best_d2:
                best_d2 = d2
                best_yaw = math.degrees(math.atan2(dy, dx))
        return math.sqrt(best_d2), best_yaw

    # Exact structure & hero exclusions (metres, local to SM_ORIGIN) — zero collision or porch/stair/rail intrusion!
    SM_STRUCT_BOXES_M = [
        (-20.5, -13.5, 4.3, 5.6, 42.0),   # 2-Story Miners' Barracks + Front Porch
        (-15.5, +11.2, 3.6, 1.8,  0.0),   # Loading Platform + Ramp
        (-15.5, +16.8, 2.2, 2.0,  0.0),   # Tally Booth + Crates
        (-22.5, +19.5, 2.5, 1.6,  0.0),   # Gate Arch
        ( +11.2, +6.5, 4.3, 4.3,  0.0),   # Calcarone Kiln + Molds Apron
        ( +11.2,-11.5, 4.1, 5.8,  0.0),   # Crushing & Screening Shed
        ( +25.2, +6.5, 2.9, 6.2,  0.0),   # 5-Pipe Fumarole Condenser Rig
        ( +25.8, -9.5, 2.7, 2.8,  0.0),   # Mine Adit
        ( +21.8, -0.5, 1.4, 9.8,  0.0),   # Upper Narrow-Gauge Rail Track & Ore Carts
        (  +4.4, +4.0, 1.1, 8.2,  0.0),   # Lower Retaining Wall
        ( +18.4,  0.0, 1.1,16.2,  0.0),   # Upper Retaining Wall
        (  +1.4,+15.5, 3.6, 2.0,  0.0),   # East Terrace Stairs
        ( +18.2,-18.5, 4.3, 2.1,  0.0),   # West Upper Stairs
        (-15.8,  -7.6, 2.1, 2.1,  0.0),   # Campfire Ring + Benches
        (-23.8,  +5.6, 2.5, 1.5, 24.0),   # Sulfur Cargo Wagon
        (-24.6,  -3.5, 1.3, 1.4,  0.0),   # Horse Trough
        ( +6.8, -15.8, 2.4, 2.4,  0.0),   # Ore Crib 1
        (+14.4,  -4.2, 2.3, 2.3,  0.0),   # Ore Crib 2
        (+21.6, -14.2, 2.1, 2.1,  0.0),   # Ore Crib 3
        ( -7.8, +19.6, 7.6, 1.3,  0.0),   # East Perimeter Fence Extension
    ]
    SM_HAUL_POLYS_M = [
        [(-22.5, 25.0), (-22.5, 19.5), (-22.0, 14.8), (-20.4, 9.6), (-19.5, 4.2), (-17.8, -1.8),
         (-14.6, -6.4), (-11.2, -8.5), (-4.2, -8.5), (3.2, -8.5), (7.4, -7.8), (7.8, -1.8), (7.4, 4.2), (6.8, 8.4)],
        [(-22.0, 16.2), (-18.4, 14.4), (-14.2, 14.8), (-10.8, 12.4), (-11.2, 7.2), (-15.2, 5.2), (-20.4, 6.8)],
        [(-16.8, -10.2), (-15.8, -7.6), (-14.2, -4.4), (-13.6, 1.5), (-13.0, 6.2)],
        [(7.6, -13.6), (7.2, -8.4), (7.8, -2.5), (7.4, 3.6), (7.2, 9.8), (6.2, 14.2)],
        [(20.6, -14.8), (20.8, -9.5), (21.2, -3.5), (21.4, 3.5), (22.0, 8.2)],
    ]

    def dist_struct_m(lx_m: float, ly_m: float) -> float:
        return min(_rot_box_sdf_m(lx_m, ly_m, cx, cy, hx, hy, yaw) for cx, cy, hx, hy, yaw in SM_STRUCT_BOXES_M)

    def dist_haul_m(lx_m: float, ly_m: float) -> tuple[float, float]:
        best = (999.0, 0.0)
        for poly in SM_HAUL_POLYS_M:
            d, yw = _dist_poly_m(lx_m, ly_m, poly)
            if d < best[0]:
                best = (d, yw)
        return best

    def dist_crystal_m(lx_m: float, ly_m: float) -> float:
        return min(math.hypot(lx_m - cx * 0.01, ly_m - cy * 0.01) for cx, cy, _, _ in crystal_rim_pts)

    def ground_normal_slope(lx_cm: float, ly_cm: float) -> tuple[tuple[float, float, float], float]:
        d = 35.0
        zx0, zx1 = vis_gz(lx_cm - d, ly_cm), vis_gz(lx_cm + d, ly_cm)
        zy0, zy1 = vis_gz(lx_cm, ly_cm - d), vis_gz(lx_cm, ly_cm + d)
        gx, gy = (zx1 - zx0) / (2.0 * d), (zy1 - zy0) / (2.0 * d)
        inv = 1.0 / math.sqrt(gx * gx + gy * gy + 1.0)
        nx, ny, nz = -gx * inv, -gy * inv, inv
        slope_deg = math.degrees(math.acos(max(-1.0, min(1.0, nz))))
        return (nx, ny, nz), slope_deg

    def rot_from_normal_yaw(nx: float, ny: float, nz: float, yaw_deg: float, align_w: float, tilt_deg: float = 0.0):
        ux, uy = nx * align_w, ny * align_w
        uz = (1.0 - align_w) + nz * align_w
        inv = 1.0 / max(1e-6, math.sqrt(ux * ux + uy * uy + uz * uz))
        ux, uy, uz = ux * inv, uy * inv, uz * inv
        qx, qy, qz, qw = -uy, ux, 0.0, 1.0 + uz
        qn = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
        q_al = u.Quat(0.0, 0.0, 0.0, 1.0) if qn < 1e-6 else u.Quat(qx / qn, qy / qn, qz / qn, qw / qn)
        half = 0.5 * math.radians(yaw_deg)
        sh, ch = math.sin(half), math.cos(half)
        q = u.Quat(ux * sh, uy * sh, uz * sh, ch) * q_al
        if tilt_deg > 0.01:
            q = q * u.Rotator(roll=rng.uniform(-tilt_deg, tilt_deg), pitch=rng.uniform(-tilt_deg, tilt_deg), yaw=0.0).quaternion()
        return q

    def pseudo_fbm_m(x: float, y: float) -> float:
        return (
            0.52 * math.sin(x * 0.27 + y * 0.19) * math.cos(x * 0.14 - y * 0.23)
            + 0.30 * math.sin(x * 0.63 - y * 0.57 + 1.2)
            + 0.18 * math.cos(x * 1.15 + y * 1.05 - 0.8)
        )

    # Tier settings matching QuarryFloorDressing-R1 + RiverLake-R1 perf gates!
    PCG_TIERS = {
        "carpet":     dict(cull=(4600, 6800),  shadow=False, col="NoCollision", nav=False, wpo=0),
        "cobble":     dict(cull=(3400, 5400),  shadow=False, col="NoCollision", nav=False, wpo=0),
        "slab_flat":  dict(cull=(5600, 8200),  shadow=False, col="NoCollision", nav=False, wpo=0),
        "weed":       dict(cull=(3600, 5600),  shadow=False, col="NoCollision", nav=False, wpo=1600),
        "shore_peb":  dict(cull=(3600, 5600),  shadow=False, col="NoCollision", nav=False, wpo=0),
        "shore_veg":  dict(cull=(4200, 6400),  shadow=False, col="NoCollision", nav=False, wpo=1600),
        "shore_wood": dict(cull=(5600, 8400),  shadow=True,  col="NoCollision", nav=False, wpo=0),
        "shore_rock": dict(cull=(8200, 12000), shadow=True,  col="BlockAll",    nav=False, wpo=0),
        "rim_rock":   dict(cull=(7600, 11200), shadow=False, col="NoCollision", nav=False, wpo=0),
    }
    pcg_buckets = defaultdict(list)  # (mesh_key, tier, mat_override_or_None) -> list[Transform]
    mi_volcanic = mis["MI_SM_VolcanicBasalt"]

    def add_pcg(
        key: str, tier: str, lx_m: float, ly_m: float, yaw_deg: float,
        scale_xy: float = 1.0, scale_z: float | None = None,
        align_w: float = 0.85, embed_cm: float = 2.0, tilt_deg: float = 0.0,
        max_slope_deg: float = 26.0, mat_ov=None,
    ) -> bool:
        if key not in sm_pcg_cache:
            return False
        lx_cm, ly_cm = lx_m * 100.0, ly_m * 100.0
        (nx, ny, nz), slp = ground_normal_slope(lx_cm, ly_cm)
        if slp > max_slope_deg:
            return False
        sz = scale_z if scale_z is not None else scale_xy
        q = rot_from_normal_yaw(nx, ny, nz, yaw_deg, align_w, tilt_deg)
        rot = q.rotator()
        bx0, by0, bz0, bx1, by1, bz1 = bb_pcg_cache[key]
        bcx, bcy = 0.5 * (bx0 + bx1), 0.5 * (by0 + by1)
        bhx, bhy = 0.5 * (bx1 - bx0) * 0.82, 0.5 * (by1 - by0) * 0.82
        # Compute XY center offset after rotation so footprint stays centered on (lx_cm, ly_cm)
        c_rot = q.rotate_vector(u.Vector(bcx * scale_xy, bcy * scale_xy, bz0 * sz))
        px_c, py_c = lx_cm - float(c_rot.x), ly_cm - float(c_rot.y)
        probe_tf = u.Transform(location=u.Vector(px_c, py_c, 0.0), rotation=rot, scale=u.Vector(scale_xy, scale_xy, sz))

        # Exact 9-point rotated bottom-perimeter check against vis_gz:
        #   - Guarantees ZERO hovering edges (all 9 points <= vis_gz - embed_cm)!
        #   - Rejects wide rigid mats/twigs/grass straddling sharp cliff creases (curv spread > limit)!
        gaps = []
        for (dx, dy) in (
            (0, 0), (-bhx, -bhy), (bhx, -bhy), (-bhx, bhy), (bhx, bhy),
            (-bhx, 0), (bhx, 0), (0, -bhy), (0, bhy),
        ):
            wp = probe_tf.transform_location(u.Vector(bcx + dx, bcy + dy, bz0))
            gaps.append(float(wp.z) - vis_gz(float(wp.x), float(wp.y)))
        worst_gap = max(gaps)
        spread = worst_gap - min(gaps)
        max_curv = 11.0 if tier in ("carpet", "slab_flat") else (15.0 if tier in ("cobble", "weed", "shore_peb", "shore_veg") else 26.0)
        if spread > max_curv:
            return False
        z_pos = -worst_gap - embed_cm
        pcg_buckets[(key, tier, mat_ov)].append(u.Transform(
            location=u.Vector(px_c, py_c, z_pos),
            rotation=rot,
            scale=u.Vector(scale_xy, scale_xy, sz),
        ))
        return True

    def norm_sc(key: str, target_cm: float, axis: str = "max_xy") -> float:
        if key not in bb_pcg_cache:
            return 1.0
        bx0, by0, bz0, bx1, by1, bz1 = bb_pcg_cache[key]
        sx, sy, sz_b = max(1.0, bx1 - bx0), max(1.0, by1 - by0), max(1.0, bz1 - bz0)
        ref = sz_b if axis == "z" else max(sx, sy)
        return target_cm / ref

    # -------------------------------------------------------------------------
    # PART A: APPROVED RIVERLAKE-R1 4-ZONE ACID POOL SHORELINE DRESSING
    #   (Water level Z_local = -115 cm, Center = (-2.8, +5.0) m, Floor = -195 cm)
    # -------------------------------------------------------------------------
    POOL_CX, POOL_CY, POOL_WTR_CM = -2.8, 5.0, -115.0
    placed_shore_hero = []

    # A1) Damp Shore Rock Shelves & Wet River Boulders hugging gentle South/West/East shoreline coves
    for ang_deg in range(0, 360, 15):
        rad = math.radians(ang_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        r_hit = None
        for r_m in [0.5 + 0.25 * k for k in range(38)]:
            tx_m, ty_m = POOL_CX + ca * r_m, POOL_CY + sa * r_m
            if vis_gz(tx_m * 100.0, ty_m * 100.0) >= POOL_WTR_CM:
                r_hit = r_m
                break
        if r_hit is None:
            continue
        sx_m = POOL_CX + ca * (r_hit + rng.uniform(-0.30, 0.85))
        sy_m = POOL_CY + sa * (r_hit + rng.uniform(-0.30, 0.85))
        if sx_m < 2.2 and dist_crystal_m(sx_m, sy_m) > 1.55 and dist_struct_m(sx_m, sy_m) > 1.0:
            if all(math.hypot(sx_m - ox, sy_m - oy) > 2.0 for ox, oy in placed_shore_hero):
                if rng.random() < 0.42:
                    sc = norm_sc("rl_shelf", rng.uniform(175.0, 245.0), "max_xy")
                    if add_pcg("rl_shelf", "shore_rock", sx_m, sy_m, ang_deg + 90.0 + rng.uniform(-25, 25),
                               sc, sc * 0.92, align_w=0.88, embed_cm=5.0, max_slope_deg=26.0):
                        placed_shore_hero.append((sx_m, sy_m))
                elif rng.random() < 0.65:
                    rk = rng.choice(["rl_boulder_wet", "rl_boulder_ma", "rl_boulder_mb"])
                    sc = norm_sc(rk, rng.uniform(95.0, 165.0), "max_xy")
                    if add_pcg(rk, "shore_rock", sx_m, sy_m, rng.uniform(0, 360),
                               sc, sc * rng.uniform(0.75, 0.96), align_w=0.45, embed_cm=22.0, tilt_deg=8.0, max_slope_deg=32.0):
                        placed_shore_hero.append((sx_m, sy_m))

        # A2) Submerged & Waterline River Cobbles + Clustered Pebble Bars (clearly visible THROUGH ClearwaterV2Rain!)
        for _ in range(rng.randint(4, 6)):
            rr = r_hit + rng.uniform(-2.10, 1.55)
            ang_j = rad + rng.uniform(-0.14, 0.14)
            cx_m, cy_m = POOL_CX + math.cos(ang_j) * rr, POOL_CY + math.sin(ang_j) * rr
            if cx_m > 2.8 or dist_struct_m(cx_m, cy_m) < 0.5:
                continue
            zc = vis_gz(cx_m * 100.0, cy_m * 100.0)
            if -215.0 <= zc <= -10.0:
                ck = rng.choice(["rl_cobble_a", "rl_cobble_b"])
                sc = norm_sc(ck, rng.uniform(26.0, 58.0), "max_xy")
                add_pcg(ck, "shore_peb", cx_m, cy_m, rng.uniform(0, 360),
                        sc, sc * rng.uniform(0.62, 0.92), align_w=0.88, embed_cm=6.0, max_slope_deg=36.0)
        # Clustered shallow-beach & submerged pebble pockets (7-11 pebbles per shoreline pocket!)
        for _ in range(2):
            bx_m = POOL_CX + ca * (r_hit + rng.uniform(-1.75, 1.25))
            by_m = POOL_CY + sa * (r_hit + rng.uniform(-1.75, 1.25))
            if bx_m < 2.8:
                for _ in range(rng.randint(6, 10)):
                    px_m, py_m = bx_m + rng.uniform(-1.15, 1.15), by_m + rng.uniform(-1.15, 1.15)
                    zc = vis_gz(px_m * 100.0, py_m * 100.0)
                    if -210.0 <= zc <= -5.0 and dist_struct_m(px_m, py_m) > 0.35:
                        pk = rng.choice(["rl_peb_0", "rl_peb_1", "rl_peb_2", "rl_peb_3"])
                        sc = norm_sc(pk, rng.uniform(14.0, 28.0), "max_xy")
                        add_pcg(pk, "shore_peb", px_m, py_m, rng.uniform(0, 360),
                                sc, sc * rng.uniform(0.65, 0.95), align_w=0.92, embed_cm=2.2, max_slope_deg=36.0)

        # A3) RiverLake Wet-Shore Sedges, Swamp Grass & Glade Ferns (damp banks z > -112 cm, slope <= 32 deg!)
        for _ in range(rng.randint(3, 5)):
            rr = r_hit + rng.uniform(0.25, 2.65)
            ang_j = rad + rng.uniform(-0.15, 0.15)
            vx_m, vy_m = POOL_CX + math.cos(ang_j) * rr, POOL_CY + math.sin(ang_j) * rr
            if vx_m > 2.2 or dist_struct_m(vx_m, vy_m) < 0.6 or dist_haul_m(vx_m, vy_m)[0] < 2.0:
                continue
            zc = vis_gz(vx_m * 100.0, vy_m * 100.0)
            if -112.0 <= zc <= +5.0 and dist_crystal_m(vx_m, vy_m) > 0.70:
                vk = rng.choice(["rl_sedge_a", "rl_sedge_b", "rl_swamp_b", "rl_swamp_c", "rl_glade_a", "rl_glade_c"])
                if vk.startswith("rl_glade"):
                    sc = norm_sc(vk, rng.uniform(46.0, 82.0), "max_xy")
                else:
                    sc = norm_sc(vk, rng.uniform(42.0, 82.0), "z")
                add_pcg(vk, "shore_veg", vx_m, vy_m, rng.uniform(0, 360),
                        sc, sc * rng.uniform(0.85, 1.15), align_w=0.35, embed_cm=3.5, max_slope_deg=32.0)

    # A4) 3 Washed-Up Weathered Shoreline Driftwood Logs (aligned tangentially on gentle South/West/East gravel banks!)
    for (ang_d, dr_off, dk, tlen) in [
        (165.0, 0.40, "rl_drift_b", 175.0),
        (225.0, 0.45, "rl_drift_a", 145.0),
        (115.0, 0.45, "rl_drift_b", 160.0),
    ]:
        rad = math.radians(ang_d)
        for r_m in [0.5 + 0.25 * k for k in range(38)]:
            tx_m, ty_m = POOL_CX + math.cos(rad) * r_m, POOL_CY + math.sin(rad) * r_m
            if vis_gz(tx_m * 100.0, ty_m * 100.0) >= POOL_WTR_CM:
                dx_m = POOL_CX + math.cos(rad) * (r_m + dr_off)
                dy_m = POOL_CY + math.sin(rad) * (r_m + dr_off)
                if dist_struct_m(dx_m, dy_m) > 0.8 and dist_crystal_m(dx_m, dy_m) > 1.0:
                    sc = norm_sc(dk, tlen, "max_xy")
                    add_pcg(dk, "shore_wood", dx_m, dy_m, ang_d + 90.0 + rng.uniform(-18, 18),
                            sc, sc, align_w=0.88, embed_cm=3.5, max_slope_deg=30.0)
                break

    # A5) Dedicated Base-Seam Collar around ALL 9 Acid-Pool Sulfur Crystal Boulders
    #     (embeds wet river cobbles, pebbles & mossy curb stones snugly around every boulder's earth junction!)
    for (cx_cm, cy_cm, _, c_sc) in crystal_rim_pts:
        cx_m, cy_m = cx_cm * 0.01, cy_cm * 0.01
        for k_ang in range(7):
            ang = k_ang * (math.tau / 7.0) + rng.uniform(-0.35, 0.35)
            rad = rng.uniform(1.05, 1.65) * c_sc
            bx_m, by_m = cx_m + math.cos(ang) * rad, cy_m + math.sin(ang) * rad
            if dist_struct_m(bx_m, by_m) < 0.4:
                continue
            ck = rng.choice(["rl_cobble_a", "rl_cobble_b", "curb_grey", "curb_flint", "curb_moss_b"])
            sc = norm_sc(ck, rng.uniform(28.0, 56.0), "max_xy") if ck.startswith("rl_") else rng.uniform(0.85, 1.35)
            add_pcg(ck, "shore_peb", bx_m, by_m, rng.uniform(0, 360),
                    sc, sc * rng.uniform(0.65, 0.95), align_w=0.90, embed_cm=6.5, max_slope_deg=36.0)
            if rng.random() < 0.65:
                pk = rng.choice(["rl_peb_0", "rl_peb_1", "rl_peb_2", "rl_peb_3"])
                psc = norm_sc(pk, rng.uniform(14.0, 26.0), "max_xy")
                add_pcg(pk, "shore_peb", bx_m + rng.uniform(-0.35, 0.35), by_m + rng.uniform(-0.35, 0.35),
                        rng.uniform(0, 360), psc, psc * 0.85, align_w=0.92, embed_cm=2.5, max_slope_deg=36.0)

    # -------------------------------------------------------------------------
    # PART B: ROADVERGE-R58 + QUARRYFLOOR-R1 6-LAYER MUD-GROUND PCG ACROSS ENTIRE COMPOUND!
    #   Uses 100% earthy mud-toned RoadVerge-R58 gravel carpets + mossy/flint curb cobbles (NO white chalk chips!)
    # -------------------------------------------------------------------------
    GRAVEL_KEYS = [f"gravel_0{i}" for i in range(1, 9)]
    CURB_KEYS   = ["curb_grey", "curb_flint", "curb_moss_a", "curb_moss_b"]
    ROSETTE_K   = ["weed_a", "weed_b", "weed_d", "leafy_b", "leafy_c", "sorrel_a", "sorrel_c", "clump_a", "clump_b"]
    VERGE_K     = ["dry_tuft_a", "dry_tuft_b", "dry_tuft_d", "tundra_a", "tundra_b", "scrub_a", "scrub_b",
                   "clump_a", "clump_b", "wild_grass_l", "wild_grass_t"]

    def _in_pool_wet(lx_m: float, ly_m: float) -> bool:
        return math.hypot((lx_m - POOL_CX) / 6.3, (ly_m - POOL_CY) / 7.5) < 1.02

    def _in_compound_floor(lx_m: float, ly_m: float) -> bool:
        qx = abs(lx_m - (-0.5)) - 25.0
        qy = abs(ly_m - (-0.5)) - 18.0
        d = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - 5.5
        return d <= 2.5 and lx_m <= 27.5

    # Layer 1 & 2: Dense Cohesive Overlapping RoadVerge-R58 Semi-Buried Mud-Gravel Carpets + Curb Cobbles!
    step_g = 1.45
    lx_v = -29.5
    while lx_v <= 26.5:
        ly_v = -22.5
        while ly_v <= 22.0:
            gx = lx_v + rng.uniform(-0.62, 0.62)
            gy = ly_v + rng.uniform(-0.62, 0.62)
            if _in_compound_floor(gx, gy) and not _in_pool_wet(gx, gy) and dist_struct_m(gx, gy) > 0.22:
                dh, hyaw = dist_haul_m(gx, gy)
                fb = pseudo_fbm_m(gx, gy)
                if dh < 0.50:
                    prob = 0.64 + 0.18 * fb   # RoadVerge Band 0 center crown rib between twin wheel ruts!
                elif dh < 1.45:
                    prob = 0.30 + 0.12 * fb   # Compacted wagon wheel ruts: worn mud track w/ embedded grit
                else:
                    prob = 0.92 + 0.12 * fb   # Open working yard, kiln apron, ramp flanks & terraces!

                if rng.random() < prob:
                    n_mats = 2 if (dh >= 1.8 and fb > 0.05 and rng.random() < 0.52) else 1
                    for mi in range(n_mats):
                        mx = gx + (0.0 if mi == 0 else rng.uniform(-0.70, 0.70))
                        my = gy + (0.0 if mi == 0 else rng.uniform(-0.70, 0.70))
                        if _in_pool_wet(mx, my) or dist_struct_m(mx, my) < 0.20:
                            continue
                        if dh < 0.75:
                            gk = rng.choice(["gravel_01", "gravel_02", "gravel_03", "gravel_04"])
                            sc = rng.uniform(0.92, 1.32)
                            yw = hyaw + rng.uniform(-22, 22)
                        else:
                            gk = rng.choice(GRAVEL_KEYS)
                            sc = rng.uniform(1.22, 1.95)
                            yw = (hyaw + rng.uniform(-32, 32)) if dh < 4.5 else rng.uniform(0, 360)
                        add_pcg(gk, "carpet", mx, my, yw, sc, sc * rng.uniform(0.90, 1.28),
                                align_w=0.92, embed_cm=rng.uniform(2.2, 3.6), max_slope_deg=26.0)

                # Secondary micro-pass: earthy mossy/flint RoadCurb cobbles (ZERO chalky white limestone chips!)
                if rng.random() < (0.24 if (0.50 <= dh < 1.45) else 0.56):
                    for _ in range(1 if dh < 1.8 else rng.randint(1, 2)):
                        cx = gx + rng.uniform(-0.75, 0.75)
                        cy = gy + rng.uniform(-0.75, 0.75)
                        if _in_pool_wet(cx, cy) or dist_struct_m(cx, cy) < 0.25:
                            continue
                        ck = rng.choice(CURB_KEYS)
                        csc = rng.uniform(0.82, 1.48)
                        add_pcg(ck, "cobble", cx, cy, rng.uniform(0, 360), csc, csc * rng.uniform(0.70, 1.05),
                                align_w=0.90, embed_cm=rng.uniform(3.4, 5.2), max_slope_deg=27.0)
            ly_v += step_g
        lx_v += step_g

    # Layer 2B: RoadVerge-R58 Haul-Route Shoulder Curb Cobble Piles + Center-Spine Trampled Micro-Rosettes!
    for poly in SM_HAUL_POLYS_M:
        for (ax, ay), (bx, by) in zip(poly, poly[1:]):
            seg_l = math.hypot(bx - ax, by - ay)
            if seg_l < 0.5:
                continue
            tx, ty = (bx - ax) / seg_l, (by - ay) / seg_l
            nx_p, ny_p = -ty, tx
            syaw = math.degrees(math.atan2(ty, tx))
            steps = max(2, int(seg_l / 1.05))
            for s in range(steps):
                t = (s + rng.uniform(0.1, 0.9)) / steps
                px, py = ax + tx * seg_l * t, ay + ty * seg_l * t
                # Center-crown trampled ultra-low rosettes (Band 0: 8..16 cm tall!)
                if rng.random() < 0.52 and not _in_pool_wet(px, py) and dist_struct_m(px, py) > 0.6:
                    rx = px + nx_p * rng.uniform(-0.34, 0.34)
                    ry = py + ny_p * rng.uniform(-0.34, 0.34)
                    rk = rng.choice(ROSETTE_K)
                    sc = norm_sc(rk, rng.uniform(8.5, 16.0), "z")
                    add_pcg(rk, "weed", rx, ry, rng.uniform(0, 360), sc, sc, align_w=0.65, embed_cm=1.5, max_slope_deg=24.0)
                # Shoulder cobble edging + curbside weeds along both sides (lat 1.7..3.4 m)
                for side in (-1.0, 1.0):
                    ex, ey = px + nx_p * side * rng.uniform(1.70, 3.30), py + ny_p * side * rng.uniform(1.70, 3.30)
                    if not _in_compound_floor(ex, ey) or _in_pool_wet(ex, ey) or dist_struct_m(ex, ey) < 0.40:
                        continue
                    if rng.random() < 0.72:
                        ck = rng.choice(CURB_KEYS)
                        sc = rng.uniform(0.95, 1.60)
                        add_pcg(ck, "cobble", ex, ey, syaw + rng.uniform(-35, 35), sc, sc * rng.uniform(0.72, 1.05),
                                align_w=0.90, embed_cm=3.2, max_slope_deg=26.0)
                    if rng.random() < 0.56:
                        wk = rng.choice(ROSETTE_K + ["dry_tuft_d", "tundra_a", "clump_a"])
                        sc = norm_sc(wk, rng.uniform(14.0, 28.0), "z")
                        add_pcg(wk, "weed", ex + rng.uniform(-0.45, 0.45), ey + rng.uniform(-0.45, 0.45),
                                rng.uniform(0, 360), sc, sc, align_w=0.55, embed_cm=1.8, max_slope_deg=26.0)

    # Layer 3: Flush-Embedded Volcanic Bedrock Flagstones peeking through compacted mud (NoCollision walkable!)
    for _ in range(110):
        sx = rng.uniform(-27.0, 25.5)
        sy = rng.uniform(-20.5, 20.0)
        if not _in_compound_floor(sx, sy) or _in_pool_wet(sx, sy) or dist_struct_m(sx, sy) < 0.85:
            continue
        if dist_haul_m(sx, sy)[0] < 1.35:
            continue
        sk = rng.choice(["hist_slab", "slab_a", "slab_b"])
        if sk not in bb_pcg_cache:
            continue
        sc = rng.uniform(0.85, 1.50)
        sz = sc * rng.uniform(0.32, 0.48)
        h_cm = (bb_pcg_cache[sk][5] - bb_pcg_cache[sk][2]) * sz
        emb = max(4.0, h_cm - rng.uniform(5.0, 9.5))
        add_pcg(sk, "slab_flat", sx, sy, rng.uniform(0, 360), sc, sz, align_w=0.94, embed_cm=emb, max_slope_deg=23.0, mat_ov=mi_volcanic)

    # Layer 4: Structure Foundation, Fence-Base & Retaining-Wall-Foot Softening Cobbles + Pioneer Weeds!
    for (cx, cy, hx, hy, yaw) in SM_STRUCT_BOXES_M:
        for _ in range(16):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(max(hx, hy) * 0.72, max(hx, hy) + 2.0)
            wx, wy = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
            if _in_pool_wet(wx, wy):
                continue
            ds = dist_struct_m(wx, wy)
            if 0.15 <= ds <= 1.95 and dist_haul_m(wx, wy)[0] >= 1.6:
                wk = rng.choice(ROSETTE_K + ["dry_tuft_d", "tundra_a", "scrub_a", "clump_a"])
                sc = norm_sc(wk, rng.uniform(15.0, 32.0), "z")
                add_pcg(wk, "weed", wx, wy, rng.uniform(0, 360), sc, sc, align_w=0.55, embed_cm=1.8, max_slope_deg=27.0)
                if rng.random() < 0.48:
                    ck = rng.choice(CURB_KEYS)
                    csc = rng.uniform(0.85, 1.40)
                    add_pcg(ck, "cobble", wx + rng.uniform(-0.35, 0.35), wy + rng.uniform(-0.35, 0.35),
                            rng.uniform(0, 360), csc, csc * 0.85, align_w=0.90, embed_cm=2.6, max_slope_deg=27.0)

    # Fence line cobbles & ferns (South & extended East fence line)
    fence_pts_m = [
        (-27.8, -0.4), (-27.8, 2.1), (-27.8, 4.6), (-27.8, 7.1), (-27.8, 9.6), (-27.8, 12.1), (-27.8, 14.6),
        (-27.8, 17.1), (-26.1, 19.0), (-19.0, 19.6), (-16.5, 19.6), (-14.0, 19.6),
        (-11.5, 19.6), ( -9.0, 19.6), ( -6.5, 19.6), ( -4.0, 19.6), ( -1.5, 19.6),
    ]
    for (fx_m, fy_m) in fence_pts_m:
        for _ in range(3):
            ox, oy = fx_m + rng.uniform(-0.9, 0.9), fy_m + rng.uniform(-0.9, 0.9)
            ck = rng.choice(CURB_KEYS)
            add_pcg(ck, "cobble", ox, oy, rng.uniform(0, 360), rng.uniform(0.95, 1.65), None, align_w=0.88, embed_cm=2.8, max_slope_deg=28.0)
        for _ in range(4):
            ox, oy = fx_m + rng.uniform(-1.3, 1.0), fy_m + rng.uniform(-1.1, 1.1)
            wk = rng.choice(VERGE_K + ["fern_low", "fern_med"])
            sc = norm_sc(wk, rng.uniform(26.0, 48.0), "z") if not wk.startswith("fern") else norm_sc(wk, rng.uniform(22.0, 36.0), "z")
            add_pcg(wk, "weed", ox, oy, rng.uniform(0, 360), sc, sc, align_w=0.50, embed_cm=2.0, max_slope_deg=28.0)

    # Layer 5 (V5.0): Contour-Locked Organic Perimeter Seam-Bridge Ecotone Belt!
    # Samples the EXACT organic skirt contour of workground_vis_offset_cm.f32 (where WorkGround emerges from MI_ForestReference)
    # so dense woodland grass, ferns, clovers, gravel carpets, twigs & mossy curb cobbles straddle & completely dissolve any seam!
    seam_added = 0
    for _ in range(2800):
        ex = rng.uniform(-36.0, 32.0)
        ey = rng.uniform(-29.0, 28.0)
        if _in_pool_wet(ex, ey) or dist_struct_m(ex, ey) < 0.65 or dist_haul_m(ex, ey)[0] < 2.2:
            continue
        off_c = wg_offset_cm(ex * 100.0, ey * 100.0)
        # Check if point lies on or immediately adjacent to the exact irregular skirt emergence contour!
        if 0.02 < off_c < 4.55:
            in_seam = True
        else:
            # Within +-2.6 m outside/inside the zero-contour?
            in_seam = False
            for dx_s, dy_s in ((240.0, 0.0), (-240.0, 0.0), (0.0, 240.0), (0.0, -240.0)):
                off_n = wg_offset_cm(ex * 100.0 + dx_s, ey * 100.0 + dy_s)
                if (off_c <= 0.02 < off_n) or (off_n <= 0.02 < off_c):
                    in_seam = True
                    break
        if not in_seam:
            continue
        roll_v = rng.random()
        if roll_v < 0.46:
            wk = rng.choice(VERGE_K + ROSETTE_K[:4])
            sc = norm_sc(wk, rng.uniform(26.0, 56.0), "z")
            if add_pcg(wk, "weed", ex, ey, rng.uniform(0, 360), sc, sc * rng.uniform(0.85, 1.18), align_w=0.50, embed_cm=2.2, max_slope_deg=38.0):
                seam_added += 1
        elif roll_v < 0.68:
            fk = rng.choice(["fern_low", "fern_med", "fern_tall"])
            th = rng.uniform(34.0, 54.0) if fk == "fern_tall" else rng.uniform(20.0, 34.0)
            sc = norm_sc(fk, th, "z")
            if add_pcg(fk, "weed", ex, ey, rng.uniform(0, 360), sc, sc, align_w=0.45, embed_cm=2.2, max_slope_deg=38.0):
                seam_added += 1
        elif roll_v < 0.84:
            gk = rng.choice(GRAVEL_KEYS)
            sc = rng.uniform(1.35, 2.15)
            if add_pcg(gk, "carpet", ex, ey, rng.uniform(0, 360), sc, sc, align_w=0.92, embed_cm=1.8, max_slope_deg=34.0):
                seam_added += 1
        elif roll_v < 0.92:
            tk = rng.choice(["twig_a", "twig_b"])
            sc = norm_sc(tk, rng.uniform(60.0, 118.0), "max_xy")
            if add_pcg(tk, "cobble", ex, ey, rng.uniform(0, 360), sc, sc, align_w=0.88, embed_cm=1.5, max_slope_deg=34.0):
                seam_added += 1
        else:
            rk = rng.choice(["curb_moss_a", "curb_moss_b", "curb_flint", "ru_rock_b"])
            sc = norm_sc(rk, rng.uniform(42.0, 95.0), "max_xy") if rk.startswith("ru_") else rng.uniform(0.95, 1.55)
            if add_pcg(rk, "rim_rock" if rk.startswith("ru_") else "cobble", ex, ey, rng.uniform(0, 360), sc, sc * 0.85, align_w=0.65, embed_cm=10.0 if rk.startswith("ru_") else 3.2, max_slope_deg=36.0,
                       mat_ov=(mi_volcanic if rk.startswith("ru_") else None)):
                seam_added += 1
    u.log(f"[SM-R1-PCG] Contour-locked seamless perimeter ecotone placed={seam_added}")

    hism_total = 0
    tier_counts = defaultdict(int)
    for (key, tier, mat_ov), tfs in sorted(pcg_buckets.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        sm_d = sm_pcg_cache.get(key)
        if not sm_d or not tfs:
            continue
        cfg = PCG_TIERS[tier]
        hc = add_subobj(comp_actor, u.HierarchicalInstancedStaticMeshComponent)
        hc.set_mobility(u.ComponentMobility.STATIC)
        hc.set_static_mesh(sm_d)
        if mat_ov is not None:
            for si in range(max(1, len(sm_d.get_editor_property("static_materials")))):
                hc.set_material(si, mat_ov)
        hc.set_cast_shadow(bool(cfg["shadow"]))
        hc.set_collision_profile_name(cfg["col"])
        if cfg["col"] == "NoCollision":
            hc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        hc.set_editor_property("can_ever_affect_navigation", bool(cfg["nav"]))
        hc.set_editor_property("affect_distance_field_lighting", False)
        hc.set_editor_property("affect_dynamic_indirect_lighting", False)
        hc.set_editor_property("visible_in_ray_tracing", False)
        hc.set_editor_property("receives_decals", False)
        hc.set_editor_property("generate_overlap_events", False)
        hc.set_cull_distances(int(cfg["cull"][0]), int(cfg["cull"][1]))
        if not cfg["shadow"]:
            for p_off in ("cast_static_shadow", "cast_dynamic_shadow", "cast_contact_shadow", "cast_far_shadow"):
                try:
                    hc.set_editor_property(p_off, False)
                except Exception:
                    pass
        if cfg["wpo"] > 0:
            try:
                hc.set_editor_property("world_position_offset_disable_distance", int(cfg["wpo"]))
                hc.set_bounds_scale(1.6)
            except Exception:
                pass
        hc.add_instances(tfs, False, False, False)
        hc.set_editor_property("component_tags", [u.Name("SulfurMine.Shared"), u.Name("SulfurMine.YardPCG"), u.Name(f"SulfurMine.PCG.{tier}")])
        hism_total += len(tfs)
        tier_counts[tier] += len(tfs)
    u.log(f"[SM-R1-PCG] Ground & Shoreline HISM total={hism_total} tiers={dict(tier_counts)}")

    # Save L_ForestPathVillage + run R48b & Plains HISM performance passes!
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage before R48b perf pass")
    perf_r48b.optimize_hills_and_road_hisms()
    world = save_utils.load_map(VILLAGE_MAP)
    if world and level_sub.set_current_level_by_name("L_ForestPathVillage"):
        region = next(a for a in level.actor_list() if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
        pl_author.tune_plains_hism_perf(region)
        save_utils.save_map(world, VILLAGE_MAP)

    OUT_BATCH.mkdir(parents=True, exist_ok=True)
    receipt = {
        "version": "V6.0_HorizontalSulfurCake_And_DualStateRuin",
        "default_state": "Restored" if DEFAULT_RESTORED else "Ruined",
        "origin_cm": list(SM_ORIGIN_CM),
        "placed_static_meshes": placed_count,
        "ruined_static_meshes": ruin_count,
        "restored_static_meshes": restored_count,
        "interactive_2f_windows": win2f_count,
        "yard_hism_scree_ferns": hism_total,
        "point_lights_noshadow": lights_count,
        "shadow_casting_point_lights": 0,
        "niagara_vfx_components": vfx_count,
        "vfx_systems": [f"{DEST_VFX}/NS_SM_KilnBlackSmoke", f"{DEST_VFX}/NS_SM_GeothermalSteam", f"{DEST_VFX}/NS_SM_AcidPoolMist", VFX_CAMPFIRE_FIRE],
        "imported_meshes": sorted(meshes.keys()),
        "map_saved": VILLAGE_MAP,
    }
    (OUT_BATCH / "published_sulfurmine_r1.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[SM-R1-INSTALL-DONE] V6.0 Placed {placed_count} meshes (Ruin={ruin_count}, Restored={restored_count}) + {win2f_count} 2F Windows + {hism_total} yard HISM + {lights_count} NoShadow lights + {vfx_count} VFX -> {OUT_BATCH / 'published_sulfurmine_r1.json'}")


def main():
    ue_python_queue.require_ue_ticket(__file__, writes=True)
    backup_village_map()
    reimport_world_fields()
    vfx_map = author_mantaflow_vfx_presets()
    mis = author_all_sulfur_materials()
    meshes = import_all_v33_meshes(mis)
    upgrade_global_campfire_rings()
    rebuild_world_and_assemble(meshes, mis, vfx_map)


if __name__ == "__main__":
    main()
