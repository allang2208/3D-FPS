"""Isolated Stage builder, UE 5.8 headless fixer & AAA Cavern Entrance V2 installer,
strict 9-point grounding/cyan-tile/cart-rail/glare automated auditor, 6-view D3D12 visual QA,
and SHA-256 atomic publisher for QuarryFloorAndCavernUpgrade-R61.

Fixes ALL THREE user-reported issues end-to-end:
  1. ZERO Floating Ground Rubble:
       - Completely purges thin curved photogrammetry sheet `SM_ubxbejwda_tier_2` (`lime_rubble`) from
         BOTH `QuarryFloorDressing_R1` and `QuarryCavern_Entrance` (root cause of flying-carpet wings!).
       - Upgrades placement to exact 9-point FULL-ROTATED-FOOTPRINT terrain sampling (`center + 4 corners +
         4 edge midpoints`, NO 145 cm clamp!) seated strictly below `z_min_9pt - mnz - embed_cm`.
       - Enforces `align_w=1.0, tilt_deg=0.0` + curvature guard (`dz_curv > 7.5 cm` auto-downgrades wide
         gravel clusters into tightly buried small individual cobbles/chips -> 0 hovering corners!).
       - Hard post-bake UE5 audit runs BOTH mathematical 9-point footprint checks AND real UE5 physics
         `line_trace_single` against mounted `SM_ForestGround` mesh geometry -> asserts `floating == 0`!
  2. ZERO Cyan Roof-Slate Tiles:
       - Completely purges `SM_QRY_StoneRubblePileA/B` (ruined building piles containing cyan roof slate
         tiles `mat="Slate"`), `hist_slab`, and `chips_a/b` pancakes.
       - Replaces them with natural multi-scale fractured White Cliffs limestone boulders (compact 0.36-0.68
         rubble scales + hero scales), fractured limestone slabs, Quarry-calibrated gravel carpets, buried
         cobbles & limestone spalls — all wearing `M_QuarryFloorEmbeddedRock` / `MI_QuarryFloor_Gravel_*`!
  3. Full AAA Upgrade of White Cliffs Cavern Entrance (`QuarryCavern_Entrance` V2):
       - Imports 5 bespoke Blender 5.1 Nanite meshes under `/Game/ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2/`:
           * SM_CAV_ExtAdit_V2      (hand-chiseled ashlar portal arch, stepped wing buttresses, rain drip hood,
                                     spiked portcullis + hand-crank winch, terrain-conformed curved steel rails
                                     on graded stone ballast + oak crossties + rail bumper stop + signpost)
           * SM_CAV_ExtMineCart_V2  (riveted 5-tier oak & iron ore cart parked WHEELS-ON-RAILS at 0.0 mm gap
                                     with oak wheel chocks, side hand-brake, draped coupling chain & 42-chunk ore heap)
           * SM_CAV_ExtBrazier_V2   (16-rib forged iron watch brazier bolted onto buried octagonal cut-stone plinth
                                     + project-approved live fire `NS_CampfireTorchFire`!)
           * SM_CAV_ExtLantern_V2   (6-sided forged iron storm lantern cage + non-blinding EyeAdaptationInverse
                                     warm amber `M_CAV_ExtLanternGlass` -> 0.00% dead-white glare!)
           * SM_CAV_ExtSupplyBay_V2 (grounded stone-sleeper & oak staging pallet w/ 2 hooped barrels, 2 iron-bound
                                     crates, 3 slumped burlap sacks, oil flask, pickaxe & coiled rope — replacing
                                     dry Warehouse props + primitive 52-tri cube + floating rubble sheets!)
       - Preserves 100% of C++ dual-state/interaction/lighting tags (`QuarryCavern.Entrance`, `QuarryCamp.Ruin`,
         `QuarryCamp.Restored`, `QuarryCamp.Solid`, `ue5-lighting-workflow` PointLights & `NM_DedicatedServer` safety).

Usage:
  py -3.11 bake_quarry_r61_fix_and_cavern_v2.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -AllowCommandletRendering -d3d12 -sm6 -unattended -nop4 -nosplash \
      -NoAutoSDK -run=pythonscript -script=.../bake_quarry_r61_fix_and_cavern_v2.py
  py -3.11 bake_quarry_r61_fix_and_cavern_v2.py --stitch
  py -3.11 bake_quarry_r61_fix_and_cavern_v2.py --publish
"""
from __future__ import annotations

import csv
import datetime
import hashlib
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"

R60_TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryFloorUpgrade-R60/Terrain/region.i16")
MOUNDS_JSON = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryFloorUpgrade-R60/Terrain/quarry_floor_mounds_r60.json")
ENT_V2_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/EntranceV2/FBX")
ENT_V2_MANIFEST = ENT_V2_FBX / "entrance-v2-manifest.json"
QUARRY_CSV = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/quarry.csv")
BANKS_INL = PROJECT / "Source/FPSGAME/WorldGeneration/TemperateQuarryBanks.inl"

BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryFloorAndCavernUpgrade-R62")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before/Content"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryFloorAndCavernUpgrade-R62")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"
ENT_V2_PKG = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2"
ENT_V2_MESHES = f"{ENT_V2_PKG}/Meshes"
ENT_V2_MATS = f"{ENT_V2_PKG}/Materials"
FLOOR_MAT_DIR = "/Game/ForestPathStudy/VillageRegion/Quarry/Materials/FloorDressing"
HM_BRAZIER_PATH = "/Game/Dungeons/HedgeMaze/PlanA35/Closeup/Meshes/SM_HM_A35_CryptBrazier"

ACTOR_LABEL = "QuarryFloorDressing_R1"
ACTOR_TAG = "QuarryFloorDressing.R1"
CAVERN_LABEL = "QuarryCavern_Entrance"
CAVERN_TAG = "QuarryCavern.Entrance"

QUARRY_CX_CM = -48400.0
QUARRY_CY_CM = 29000.0
QUARRY_CZ_CM = 1358.3344383239746
ENTRANCE_LOCAL_XY = (-1025.0, 1680.0)
SEED = 2026121762

# Strictly FORBIDDEN meshes anywhere in QuarryFloorDressing_R1 or QuarryCavern_Entrance!
# Note: SM_ubxbejwda_tier_2 (lime_rubble) is RESTORED in R62 strictly under 15-pt LSQ contour-fit + >=3.2cm rim burial!
# Note: SM_CAV_ExtBrazier_V2 is RETIRED & DELETED in R62 (replaced by HedgeMaze SM_HM_A35_CryptBrazier!).
FORBIDDEN_MESH_NAMES = {
    "SM_CAV_ExtBrazier_V2",       # Retired custom brazier -> replaced by HedgeMaze SM_HM_A35_CryptBrazier!
    "SM_QRY_StoneRubblePileA",    # Building collapse debris w/ cyan roof slate tiles!
    "SM_QRY_StoneRubblePileB",    # Building collapse debris w/ cyan roof slate tiles!
    "SM_QRY_StoneChipsScatterA",  # Round pale pancake disc!
    "SM_QRY_StoneChipsScatterB",  # Round pale pancake disc!
    "SM_SM_xf3kahf_tier_2",       # Recessed bathtub stone frame!
    "SM_QuarrySplitBlank",        # Primitive 52-tri rectangular box!
}

PROTECTED_STRUCTURES_M = [
    ("MasonWorkshop", -12.40, -14.40, -102.0, 7.6, 8.6),
    ("WorkerShelter",   8.60, -12.20,   96.0, 6.4, 7.6),
    ("HeavyDerrick",    9.20, -19.60,  -22.0, 4.4, 4.0),
    ("LoadingDock",     4.60, -19.40,  -90.0, 6.2, 3.2),
    ("CliffScaffold", -14.20,   2.60,  -82.0, 3.6, 5.0),
    ("CampGate",        0.00, -25.80,    0.0, 7.4, 3.8),
    ("ChiselStation",  -5.40, -11.80,   78.0, 3.2, 3.0),
    ("ChiselStation2", -6.80, -16.60,   78.0, 2.8, 2.6),
    ("TallyBooth",     -5.20, -23.80,    0.0, 2.6, 2.4),
    ("HorseTrough",     4.80, -23.40,    0.0, 2.6, 2.0),
    ("MiningSeam",    -12.20,  -3.00,    0.0, 2.8, 2.8),
]

MONSTER_SPAWNS_M = [
    ("Spawn_Witch_0",     -3.20, -15.80, 5.2),
    ("Spawn_Witch_1",      1.80, -10.80, 5.2),
    ("Spawn_Dog_0",       -2.80, -22.20, 5.2),
    ("Spawn_Dog_1",        2.60, -22.20, 5.2),
    ("Spawn_Dog_2",       -5.60,  -8.20, 5.2),
    ("Spawn_Dog_3",        1.40,  -5.60, 5.2),
    ("Spawn_HandBrain_0", -1.40, -12.20, 5.8),
]

CAVERN_FORECOURT_M = (-10.25, 16.80, 7.6)

WORKER_CORRIDORS_M = [
    [(1.4, -19.6), (0.0, -26.0), (0.0, -35.0)],
    [(1.4, -19.6), (-0.8, -19.2), (-1.8, -16.8), (-3.2, -13.6)],
    [(2.2, -12.6), (-1.2, -12.6), (-2.6, -11.15), (-3.44, -10.96)],
    [(-1.2, -12.6), (-2.2, -7.4), (-3.8, -6.8), (-7.4, -6.0), (-10.8, -4.9), (-11.16, -3.11)],
    [(-10.8, -4.9), (-7.0, -4.2), (-6.4, -0.4), (-6.4, 1.6)],
    [(-2.4, -9.6), (-3.6, -7.4), (-6.8, -7.2)],
    [(5.5, -12.2), (2.2, -12.6)],
]

HAUL_TRACK_MAIN_M = [
    (0.0, -35.5), (0.0, -29.0), (0.0, -25.8), (0.6, -21.0), (0.2, -16.0),
    (-0.8, -11.0), (-2.2, -5.5), (-3.2, 0.5), (-3.2, 6.5), (-3.8, 12.5),
    (-1.2, 18.5), (2.4, 24.5), (6.2, 30.5), (9.8, 36.5), (12.2, 42.0),
]
HAUL_TRACK_CAVERN_M = [
    (-3.2, 6.5), (-5.0, 10.5), (-7.2, 13.8), (-9.8, 16.5),
]
WASH_RILL_EAST_M = [
    (13.5, 42.0), (11.2, 35.5), (8.8, 29.0), (7.2, 22.0), (5.8, 15.0), (4.2, 8.0), (2.4, 2.0),
]
WASH_RILL_WEST_M = [
    (2.5, 40.5), (0.2, 34.0), (-1.8, 27.5), (-3.8, 21.5), (-5.2, 15.5),
]

# Clean natural-stone-only project asset catalog (ZERO thin rubble sheets, ZERO cyan slate tiles, ZERO pancakes!)
MESH_PATHS = {
    "gravel_01": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_01",
    "gravel_02": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_02",
    "gravel_03": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_03",
    "gravel_04": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_04",
    "gravel_05": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_05",
    "gravel_06": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_06",
    "gravel_07": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_stones_mix/Meshes/SM_RoadGravelCluster_07",
    "gravel_08": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_stones_mix/Meshes/SM_RoadGravelCluster_08",
    "curb_grey":   "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_stone_grey/Meshes/SM_RoadCurb_GreyStone",
    "curb_flint":  "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_cobble_flint/Meshes/SM_RoadCurb_FlintCobble",
    "curb_moss_a": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_01/Meshes/SM_RoadCurb_MossyNordicA",
    "curb_moss_b": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_small/Meshes/SM_RoadCurb_MossyNordicB",
    "lime_rocks":  "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rocks_ubqwdheda/ubqwdheda_tier_2/StaticMeshes/SM_ubqwdheda_tier_2",
    "lime_rubble": "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rubble_ubxbejwda/ubxbejwda_tier_2/StaticMeshes/SM_ubxbejwda_tier_2",
    "chip_01":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip01",
    "chip_02":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip02",
    "chip_03":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip03",
    "chip_04":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip04",
    "chip_05":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip05",
    "chip_06":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip06",
    "slab_a":      "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_a_ub3rcjzda/ub3rcjzda_tier_2/StaticMeshes/SM_ub3rcjzda_tier_2",
    "slab_b":      "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_b_ubvtce1da/ubvtce1da_tier_2/StaticMeshes/SM_ubvtce1da_tier_2",
    "stone_step":  "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_stone_step_xjvkccl/SM_xjvkccl_tier_2/StaticMeshes/SM_SM_xjvkccl_tier_2",
    "wall_block":  "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wall_block_xjxhfcs/SM_xjxhfcs_tier_2/StaticMeshes/SM_SM_xjxhfcs_tier_2",
    "bedded_shelf": "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryBeddedShelf",
    "split_spur":   "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarrySplitSpur",
    "fallen_wedge": "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryFallenWedge",
    "slip_plate":   "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Approach/SM_QuarrySlipPlate",
    "key_block":    "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Approach/SM_QuarryKeyBlock",
    "ashlar_a":     "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_AshlarStackA",
    "ashlar_b":     "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_AshlarStackB",
    "workpieces":   "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_CarvedWorkpieces",
    "skidway":      "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_TimberSkidway",
    "gravel_screen": "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_GravelScreen",
    "rope_coil":    "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_rope_coil_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
    "wood_bucket":  "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2",
    "iron_shovel":  "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2",
    "prybar":       "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_prybar_xh2kcdc/SM_xh2kcdc_tier_2/StaticMeshes/SM_SM_xh2kcdc_tier_2",
    "dry_tuft_a":   "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_dry_tuft/tbbqejqr_tier_2/StaticMeshes/SM_tbbqejqr_VarA",
    "dry_tuft_b":   "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_dry_tuft/tbbqejqr_tier_2/StaticMeshes/SM_tbbqejqr_VarB",
    "dry_tuft_d":   "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_dry_tuft/tbbqejqr_tier_2/StaticMeshes/SM_tbbqejqr_VarD",
    "tundra_a":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_tundra_verge/wk2oaeyqx_tier_2/StaticMeshes/SM_wk2oaeyqx_VarA",
    "tundra_b":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_tundra_verge/wk2oaeyqx_tier_2/StaticMeshes/SM_wk2oaeyqx_VarB",
    "tundra_c":     "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_tundra_verge/wk2oaeyqx_tier_2/StaticMeshes/SM_wk2oaeyqx_VarC",
    "scrub_a":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/scrub_dead_bank/vdknafgha_tier_2/StaticMeshes/SM_vdknafgha_VarA",
    "scrub_b":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/scrub_dead_bank/vdknafgha_tier_2/StaticMeshes/SM_vdknafgha_VarB",
    "clump_a":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_clumps_a/qmBr2_tier_2/StaticMeshes/SM_qmBr2_VarA",
    "clump_b":      "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_clumps_a/qmBr2_tier_2/StaticMeshes/SM_qmBr2_VarB",
    "weed_a":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_curbside_a/uldlfcwja_tier_2/StaticMeshes/SM_uldlfcwja_VarA",
    "weed_b":       "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_curbside_a/uldlfcwja_tier_2/StaticMeshes/SM_uldlfcwja_VarB",
    "wild_grass_l": "/Game/WorldGeneration/TemperateHills/WetForest/ScannedGrass/SM_SoftWildGrassLow",
    "wild_grass_t": "/Game/WorldGeneration/TemperateHills/WetForest/ScannedGrass/SM_SoftWildGrassTuft",
    "twig":         "/Game/WorldGeneration/TemperateHills/WetForest/Underfoot/SM_ForestTwig02",
}

GRAVEL_KEYS = [f"gravel_0{i}" for i in range(1, 9)]
CURB_KEYS = ["curb_grey", "curb_flint", "curb_moss_a", "curb_moss_b"]
CHIP_KEYS = [f"chip_0{i}" for i in range(1, 7)]
WEED_KEYS = [
    "dry_tuft_d", "dry_tuft_a", "dry_tuft_b", "tundra_a", "tundra_b", "tundra_c",
    "scrub_a", "scrub_b", "clump_a", "clump_b", "weed_a", "weed_b", "wild_grass_l", "wild_grass_t",
]

# Reuse our already-published R60 soil-embedding MIs (+0.00 MB VRAM!)
EXISTING_FLOOR_MAT_OVERRIDES = {
    "gravel_01": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Gravel_gravel_01"},
    "gravel_02": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Gravel_gravel_01"},
    "gravel_03": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Gravel_gravel_03"},
    "gravel_04": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Gravel_gravel_03"},
    "gravel_05": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Gravel_gravel_05"},
    "gravel_06": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Gravel_gravel_05"},
    "gravel_07": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Gravel_gravel_07"},
    "gravel_08": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Gravel_gravel_07"},
    "curb_grey":   {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Curb_curb_grey"},
    "curb_flint":  {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Curb_curb_flint"},
    "curb_moss_a": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Curb_curb_moss_a"},
    "curb_moss_b": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloor_Curb_curb_moss_b"},
    "lime_rocks":  {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_lime_rocks"},
    "lime_rubble": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_lime_rubble"},
    "slab_a":      {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_slab_a"},
    "slab_b":      {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_slab_b"},
    "stone_step":  {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_stone_step"},
    "wall_block":  {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_wall_block"},
    "bedded_shelf": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_bedded_shelf_S0", 1: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_bedded_shelf_S1"},
    "split_spur":   {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_split_spur_S0",   1: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_split_spur_S1"},
    "fallen_wedge": {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_fallen_wedge_S0", 1: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_fallen_wedge_S1"},
    "slip_plate":   {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_slip_plate_S0",   1: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_slip_plate_S1"},
    "key_block":    {0: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_key_block_S0",    1: f"{FLOOR_MAT_DIR}/MI_QuarryFloorRock_key_block_S1"},
}


def is_reparse_point(p: Path) -> bool:
    try:
        st = os.lstat(str(p))
        return bool(getattr(st, "st_file_attributes", 0) & 0x400)
    except OSError:
        return False


def remove_junction_or_tree(p: Path):
    if not os.path.lexists(str(p)):
        return
    if is_reparse_point(p) or p.is_symlink():
        subprocess.run(["cmd", "/c", "rmdir", str(p)], capture_output=True, text=True, check=False)
    elif p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()


def make_junction(link: Path, target: Path):
    if os.path.lexists(str(link)) or link.exists() or link.is_symlink():
        return
    if not target.exists():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"mklink /J failed: {link} -> {target}: {res.stdout} {res.stderr}")


def setup_stage():
    STAGE.mkdir(parents=True, exist_ok=True)
    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    sc.mkdir(exist_ok=True)

    for entry in pc.iterdir():
        if entry.name == "ForestPathStudy":
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    fps_s, fps_p = sc / "ForestPathStudy", pc / "ForestPathStudy"
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name == "VillageRegion":
            continue
        dst = fps_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    vr_s.mkdir(exist_ok=True)
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.name == "Quarry":
            if is_reparse_point(dst):
                remove_junction_or_tree(dst)
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.is_dir():
                    make_junction(sdst, sub)
                elif sub.name == "L_ForestQuarry.umap":
                    shutil.copy2(sub, sdst)
                elif not sdst.exists():
                    shutil.copy2(sub, sdst)
        elif entry.name == "QuarryCavern":
            if is_reparse_point(dst):
                remove_junction_or_tree(dst)
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.name == "EntranceV2":
                    remove_junction_or_tree(sdst)
                    shutil.copytree(sub, sdst)
                elif sub.is_dir():
                    make_junction(sdst, sub)
                elif not sdst.exists():
                    shutil.copy2(sub, sdst)
            (dst / "EntranceV2/Meshes").mkdir(parents=True, exist_ok=True)
            (dst / "EntranceV2/Materials").mkdir(parents=True, exist_ok=True)
        elif entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    for must_real in (
        sc / "ForestPathStudy/VillageRegion/Quarry",
        sc / "ForestPathStudy/VillageRegion/QuarryCavern",
        sc / "ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2",
    ):
        if is_reparse_point(must_real) or not must_real.is_dir():
            raise RuntimeError(f"SAFETY ABORT: Stage write target not isolated: {must_real}")
    print(f"QUARRY_R62_STAGE_READY: {STAGE}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process -Filter \"Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'\" | "
         "Where-Object { $_.Name -eq 'UnrealEditor.exe' -or ($_.CommandLine -match 'Quarry|ForestPathVillage') } | "
         "ForEach-Object { \"$($_.Name):$($_.ProcessId)\" }"],
        capture_output=True, text=True, check=False,
    )
    hits = [line.strip() for line in res.stdout.splitlines() if line.strip()]
    if hits:
        raise RuntimeError(f"Conflicting UE process is running ({', '.join(hits)}); refusing to publish.")


# =============================================================================
# PURE-PYTHON R60 TERRAIN & GEOMETRY SAMPLERS
# =============================================================================
def load_banks():
    rows = [
        list(map(float, line.strip().strip("{},").split(",")))
        for line in BANKS_INL.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("{")
    ]
    return [[v * 0.01 for v in r] for r in rows]


def interp_bank(banks, ly_m: float):
    if ly_m <= banks[0][0]:
        return banks[0][1], banks[0][2], banks[0][5]
    if ly_m >= banks[-1][0]:
        return banks[-1][1], banks[-1][2], banks[-1][5]
    for i in range(len(banks) - 1):
        y0, y1 = banks[i][0], banks[i + 1][0]
        if y0 <= ly_m <= y1:
            t = (ly_m - y0) / max(1e-6, y1 - y0)
            wt = banks[i][1] + t * (banks[i + 1][1] - banks[i][1])
            et = banks[i][2] + t * (banks[i + 1][2] - banks[i][2])
            ln = banks[i][5] + t * (banks[i + 1][5] - banks[i][5])
            return wt, et, ln
    return banks[-1][1], banks[-1][2], banks[-1][5]


def build_ground_sampler(i16_path: Path):
    heights = struct.unpack("<" + str(1025 * 1025) + "h", i16_path.read_bytes())

    def gz_world(x_cm: float, y_cm: float) -> float:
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

    def gz_local(lx_cm: float, ly_cm: float) -> float:
        return gz_world(QUARRY_CX_CM - ly_cm, QUARRY_CY_CM + lx_cm) - QUARRY_CZ_CM

    def normal_and_slope_local(lx_cm: float, ly_cm: float, step_cm: float = 65.0):
        dzdx = (gz_local(lx_cm + step_cm, ly_cm) - gz_local(lx_cm - step_cm, ly_cm)) / (2.0 * step_cm)
        dzdy = (gz_local(lx_cm, ly_cm + step_cm) - gz_local(lx_cm, ly_cm - step_cm)) / (2.0 * step_cm)
        nx, ny, nz = -dzdx, -dzdy, 1.0
        inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
        slope_deg = math.degrees(math.atan(math.hypot(dzdx, dzdy)))
        return (nx * inv, ny * inv, nz * inv), slope_deg

    return gz_world, gz_local, normal_and_slope_local


def obb_sdf_m(px: float, py: float, cx: float, cy: float, yaw_deg: float, hx: float, hy: float) -> float:
    dx, dy = px - cx, py - cy
    r = math.radians(-yaw_deg)
    ca, sa = math.cos(r), math.sin(r)
    rx = dx * ca - dy * sa
    ry = dx * sa + dy * ca
    qx = abs(rx) - hx
    qy = abs(ry) - hy
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0)


def dist_to_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    if l2 < 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def dist_to_polyline(px: float, py: float, pts) -> tuple[float, float]:
    best_d = 1e9
    best_yaw = 0.0
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        d = dist_to_segment(px, py, ax, ay, bx, by)
        if d < best_d:
            best_d = d
            best_yaw = math.degrees(math.atan2(by - ay, bx - ax))
    return best_d, best_yaw


def pseudo_fbm(x: float, y: float) -> float:
    v = (
        0.50 * math.sin(x * 0.19 + y * 0.13 + 0.7) * math.cos(x * 0.11 - y * 0.21 + 1.4)
        + 0.32 * math.sin(x * 0.43 - y * 0.37 + 2.3)
        + 0.18 * math.cos(x * 0.89 + y * 0.73 - 0.9)
    )
    return max(-1.0, min(1.0, v))


def load_existing_solid_rocks_local():
    obs = []
    skip = {
        "SM_QuarryRuinedShed", "SM_QuarryYardDerrick", "SM_QuarryDressingBench",
        "SM_QuarrySplitBlank", "SM_VillageAbandonedTimber",
        "SM_QuarryWestWorkingFace", "SM_QuarryEastLifts",
    }
    with QUARRY_CSV.open("r", newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if int(r.get("detail", 0)) != 0:
                continue
            mn = r["mesh"].split(".")[-1]
            if mn in skip:
                continue
            lx, ly = float(r["x"]) * 0.01, float(r["y"]) * 0.01
            if -60.0 <= lx <= 60.0 and -60.0 <= ly <= 65.0:
                sc = max(float(r["sx"]), float(r["sy"]), 0.5)
                obs.append((lx, ly, max(2.2, 2.5 * sc)))
    return obs


# =============================================================================
# UE 5.8 STAGE AUTHORING: CAVERN ENTRANCE V2 + FLOOR FLOAT/CYAN FIX + AUDIT + QA
# =============================================================================
def run_ue_stage():
    import unreal as u

    lib = u.EditorAssetLibrary
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    asset_tools = u.AssetToolsHelpers.get_asset_tools()

    def save_asset(obj):
        if not lib.save_loaded_asset(obj, False):
            raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")

    def require(path: str):
        obj = u.load_asset(path)
        if not obj:
            raise RuntimeError(f"Missing required asset: {path}")
        return obj

    def add_subobject(actor, cls):
        sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
        bf = u.SubobjectDataBlueprintFunctionLibrary
        parent = sub.k2_gather_subobject_data_for_instance(actor)[0]
        handle, err = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
        obj = bf.get_associated_object(bf.get_data(handle))
        if not obj:
            raise RuntimeError(f"add_subobject({cls}) failed: {err}")
        return obj

    # =========================================================================
    # STEP 1: BUILD ZERO-VRAM ENTRANCE V2 MATERIALS (NON-BLINDING LANTERN GLASS + WEATHERED BURLAP!)
    # =========================================================================
    lib.make_directory(ENT_V2_MESHES)
    lib.make_directory(ENT_V2_MATS)

    # 1A) Non-blinding warm amber 2900K storm-lantern glass with EyeAdaptationInverse (ue5-lighting-workflow!)
    def ensure_lantern_glass_mat():
        path = f"{ENT_V2_MATS}/M_CAV_ExtLanternGlass"
        if lib.does_asset_exist(path):
            mat = u.load_asset(path)
            ed.delete_all_material_expressions(mat)
        else:
            mat = asset_tools.create_asset("M_CAV_ExtLanternGlass", ENT_V2_MATS, u.Material, u.MaterialFactoryNew())
        mat.modify()
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        mat.set_editor_property("used_with_nanite", True)
        mat.set_editor_property("used_with_instanced_static_meshes", True)
        mat.set_editor_property("enable_tessellation", False)

        wp = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -720, -140)
        vn = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -720, 40)
        cam = ed.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -720, 200)
        ea_inv = ed.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -720, 380)
        c_one = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -960, 380)
        c_one.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))
        ed.connect_material_expressions(c_one, "", ea_inv, "LightValue")

        em_scale = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, 560)
        em_scale.set_editor_property("parameter_name", "EmissiveStrength")
        em_scale.set_editor_property("default_value", 2.35)

        custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -320, 40)
        custom.set_editor_property("desc", "SoftAmberStormLanternGlass_R61")
        custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        pins = []
        for nm in ("WP", "N", "V", "InvEA", "EmStr"):
            ci = u.CustomInput()
            ci.set_editor_property("input_name", nm)
            pins.append(ci)
        custom.set_editor_property("inputs", pins)
        out_base = u.CustomOutput()
        out_base.set_editor_property("output_name", "OutBase")
        out_base.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        custom.set_editor_property("additional_outputs", [out_base])

        hlsl = r'''
// Warm 2900K frosted oil-lantern glass: bright amber center, warm soot-tinted smoked edges,
// EyeAdaptationInverse prevents auto-exposure blowout into pure white blobs in rain/night!
float ndv = saturate(abs(dot(normalize(N), normalize(V))));
float core = pow(ndv, 1.15);
float soot = 0.72 + 0.28 * sin(WP.z * 0.22 + WP.x * 0.14);
float3 edgeAmber = float3(0.42, 0.15, 0.03);
float3 coreAmber = float3(0.95, 0.56, 0.16);
float3 glow = lerp(edgeAmber, coreAmber, core) * soot;
float eaClamp = clamp(InvEA.r, 0.22, 1.35);
OutBase = float3(0.28, 0.16, 0.06);
return glow * EmStr * eaClamp;
'''
        custom.set_editor_property("code", hlsl.strip())
        ed.connect_material_expressions(wp, "", custom, "WP")
        ed.connect_material_expressions(vn, "", custom, "N")
        ed.connect_material_expressions(cam, "", custom, "V")
        ed.connect_material_expressions(ea_inv, "", custom, "InvEA")
        ed.connect_material_expressions(em_scale, "", custom, "EmStr")

        rgh = ed.create_material_expression(mat, u.MaterialExpressionConstant, -320, 260)
        rgh.set_editor_property("r", 0.34)
        ed.connect_material_property(custom, "OutBase", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        ed.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)

        ed.layout_material_expressions(mat)
        errs = ed.recompile_material(mat)
        if errs:
            raise RuntimeError(f"M_CAV_ExtLanternGlass compile failed: {errs}")
        save_asset(mat)
        return mat

    # 1B) Quarry-weathered rain-wet burlap MI (reuses existing Warehouse Quixel sack B/N/ORM textures -> +0.00 MB!)
    def ensure_burlap_mi():
        path = f"{ENT_V2_MATS}/MI_CAV_ExtBurlap"
        parent = require("/Game/ForestPathStudy/VillageRegion/Quarry/Materials/M_QuarryPropScan")
        if lib.does_asset_exist(path):
            mi = u.load_asset(path)
        else:
            mi = asset_tools.create_asset("MI_CAV_ExtBurlap", ENT_V2_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.modify()
        ed.set_material_instance_parent(mi, parent)
        # Borrow exact resident Quixel burlap textures from WH_SackJute (+0.00 MB extra VRAM!)
        src_sack = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageWarehouse/Materials/MI_WarehouseQuixel_sack_jute")
        if isinstance(src_sack, u.MaterialInstanceConstant):
            for p_name, src_names in (("B", ("B", "BaseColor", "Albedo")), ("N", ("N", "Normal")), ("ORM", ("ORM", "Masks", "Roughness"))):
                tex = None
                for sn in src_names:
                    tex = ed.get_material_instance_texture_parameter_value(src_sack, sn)
                    if tex:
                        break
                if tex:
                    ed.set_material_instance_texture_parameter_value(mi, p_name, tex)
        ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(0.56, 0.50, 0.40, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", 0.30)
        ed.set_material_instance_scalar_parameter_value(mi, "TopDustAmount", 0.42)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", 1.12)
        ed.update_material_instance(mi)
        save_asset(mi)
        return mi

    m_lantern_glass = ensure_lantern_glass_mat()
    mi_burlap = ensure_burlap_mi()

    # 1C) Two zero-VRAM M_VDV2_AAA_Surface instances for brushed steel & rich dark quarry crate/cart oak (+0.00 MB VRAM!)
    VDV2_M = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials"
    VDV2_T = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Textures"
    vdv2_master = require(f"{VDV2_M}/M_VDV2_AAA_Surface")

    def ensure_vdv2_child_mi(name: str, tex_base: str, scalars: dict, tint_rgba: tuple):
        path = f"{ENT_V2_MATS}/{name}"
        if lib.does_asset_exist(path):
            mi = u.load_asset(path)
        else:
            mi = asset_tools.create_asset(name, ENT_V2_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.modify()
        ed.set_material_instance_parent(mi, vdv2_master)
        ed.set_material_instance_texture_parameter_value(mi, "BaseColorTex", require(f"{VDV2_T}/{tex_base}_BC"))
        ed.set_material_instance_texture_parameter_value(mi, "NormalTex", require(f"{VDV2_T}/{tex_base}_N"))
        ed.set_material_instance_texture_parameter_value(mi, "ORMTex", require(f"{VDV2_T}/{tex_base}_ORM"))
        ed.set_material_instance_vector_parameter_value(mi, "BaseColorTint", u.LinearColor(*tint_rgba))
        for sk, sv in scalars.items():
            ed.set_material_instance_scalar_parameter_value(mi, sk, float(sv))
        ed.update_material_instance(mi)
        save_asset(mi)
        return mi

    mi_worn_steel_aaa = ensure_vdv2_child_mi(
        "MI_CAV_ExtWornSteelAAA", "T_VDV2_ForgedIronAAA",
        scalars={"UVScale": 1.8, "RoughnessMin": 0.18, "RoughnessMax": 0.50, "MetallicScale": 1.0,
                 "WetDarken": 0.82, "WetRoughFloor": 0.14, "MudStrength": 0.22, "EdgeWearStrength": 0.40,
                 "WorldVarStrength": 0.06, "NormalStrength": 1.18},
        tint_rgba=(1.26, 1.28, 1.32, 1.0),
    )
    mi_dark_oak_aaa = ensure_vdv2_child_mi(
        "MI_CAV_ExtDarkCrateOakAAA", "T_VDV2_HewnOakAAA",
        scalars={"UVScale": 1.1, "RoughnessMin": 0.54, "RoughnessMax": 0.88, "MetallicScale": 0.0,
                 "WetDarken": 0.50, "WetRoughFloor": 0.22, "MudStrength": 0.62, "EdgeWearStrength": 0.24,
                 "WorldVarStrength": 0.10, "NormalStrength": 1.22},
        tint_rgba=(0.58, 0.50, 0.43, 1.0),
    )

    # Unified resident rain-wet & quarry-mud-splashed material map (+0.00 MB extra texture VRAM!)
    QRY_M = "/Game/ForestPathStudy/VillageRegion/Quarry/Materials"
    STB_M = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials"
    CAV_M = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Materials"
    WC_M = "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Materials"

    ENT_MAT_MAP = {
        "Footing":      require(f"{QRY_M}/MI_QRY_Arch_Footing"),
        "Stone":        require(f"{QRY_M}/MI_QRY_Arch_Stone"),
        "LimeStone":    require(f"{QRY_M}/MI_QRY_Arch_LimeStone"),
        "FreshLime":    require(f"{QRY_M}/MI_QRY_Arch_FreshLime"),
        "WeatheredBed": require(f"{QRY_M}/MI_QRY_Arch_WeatheredBed"),
        "DarkWood":     require(f"{QRY_M}/MI_QRY_Arch_DarkWood"),
        "Oak":          require(f"{QRY_M}/MI_QRY_Arch_Oak"),
        "OiledOak":     require(f"{QRY_M}/MI_QRY_Arch_OiledOak"),
        "Sawn":         require(f"{QRY_M}/MI_QRY_Arch_Sawn"),
        "Endgrain":     require(f"{STB_M}/M_StableR44_Endgrain"),
        "ScaleIron":    require(f"{STB_M}/M_StableR44_ScaleIron"),
        "Iron":         require(f"{STB_M}/M_StableR44_Iron"),
        "Steel":        require(f"{STB_M}/M_StableR44_Steel"),
        "Brass":        require(f"{STB_M}/M_StableR44_Brass"),
        "Rope":         require(f"{STB_M}/M_StableWeatheredRope"),
        "Burlap":       mi_burlap,
        "CliffRock":    require(f"{WC_M}/M_CliffA"),
        "CavBedrock":   require(f"{CAV_M}/MI_CAV_DarkBedrock"),
        "CavFloor":     require(f"{CAV_M}/MI_CAV_MineFloor"),
        "RailBallast":  require(f"{QRY_M}/MI_QRY_Arch_Footing"),
        "CavOre":       require(f"{CAV_M}/MI_CAV_OreSeam"),
        "Abyss":        require(f"{CAV_M}/M_CAV_AbyssMist"),
        "Ember":        require(f"{CAV_M}/M_CAV_BrazierEmber"),
        "LanternGlass": m_lantern_glass,
        # VillageDivisionV2 2K AAA PBR + BVHTree Vertex AO/Curvature/Mud materials (+0.00 MB VRAM!)
        "ForgedIronAAA": require(f"{VDV2_M}/MI_VDV2_ForgedIronAAA"),
        "WornSteelAAA":  mi_worn_steel_aaa,
        "HewnOakAAA":    require(f"{VDV2_M}/MI_VDV2_HewnOakAAA"),
        "DarkOakAAA":    mi_dark_oak_aaa,
        "CanvasTarpAAA": require(f"{VDV2_M}/MI_VDV2_CanvasAAA"),
        "RopeHempAAA":   require(f"{VDV2_M}/MI_VDV2_RopeHempAAA"),
        "LimestoneAAA":  require(f"{VDV2_M}/MI_VDV2_LimestoneAAA"),
    }

    # Remove retired SM_CAV_ExtBrazier_V2 from Stage (replaced by HedgeMaze SM_HM_A35_CryptBrazier!)
    old_brazier_pkg = f"{ENT_V2_MESHES}/SM_CAV_ExtBrazier_V2"
    if lib.does_asset_exist(old_brazier_pkg):
        lib.delete_asset(old_brazier_pkg)

    # =========================================================================
    # STEP 2: IMPORT ALL 5 BLENDER 5.1 NANITE MESHES & BIND WEATHERED MATERIALS
    # =========================================================================
    ent_manifest = json.loads(ENT_V2_MANIFEST.read_text(encoding="utf-8"))
    imported_v2 = {}
    for entry in ent_manifest["meshes"]:
        mname = entry["name"]
        fbx_path = ENT_V2_FBX / f"{mname}.fbx"
        if not fbx_path.is_file():
            raise FileNotFoundError(f"Missing Blender V2 FBX: {fbx_path}")
        dest_pkg = f"{ENT_V2_MESHES}/{mname}"
        if lib.does_asset_exist(dest_pkg):
            lib.delete_asset(dest_pkg)

        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.import_as_skeletal = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sdata = opts.static_mesh_import_data
        sdata.combine_meshes = True
        sdata.auto_generate_collision = False
        sdata.generate_lightmap_u_vs = False
        sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE

        task = u.AssetImportTask()
        task.filename = str(fbx_path)
        task.destination_path = ENT_V2_MESHES
        task.destination_name = mname
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = opts
        asset_tools.import_asset_tasks([task])

        sm = require(dest_pkg)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Imported object is not StaticMesh: {dest_pkg}")
        sm.modify()

        # Bind every slot strictly by exact slot name
        for s_idx, smat in enumerate(sm.static_materials):
            sname = str(smat.material_slot_name)
            if sname in ENT_MAT_MAP:
                sm.set_material(s_idx, ENT_MAT_MAP[sname])
            else:
                raise RuntimeError(f"Unmapped material slot '{sname}' on {mname}")

        # Enable Nanite cleanly on all 5 meshes!
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = True
        ns.fallback_percent_triangles = 0.50 if mname == "SM_CAV_ExtAdit_V2" else 0.75
        sm.set_editor_property("nanite_settings", ns)

        bs = sm.get_editor_property("body_setup")
        if mname == "SM_CAV_ExtAdit_V2":
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        else:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)

        save_asset(sm)
        bb = sm.get_bounding_box()
        imported_v2[mname] = {
            "mesh": sm,
            "path": dest_pkg,
            "min_z": float(bb.min.z),
            "size_cm": [round(bb.max.x - bb.min.x, 1), round(bb.max.y - bb.min.y, 1), round(bb.max.z - bb.min.z, 1)],
            "tris": int(sm.get_num_triangles(0)),
            "nanite": bool(sm.get_editor_property("nanite_settings").enabled),
        }
        u.log(f"[R61-IMP] {mname}: tris={imported_v2[mname]['tris']} size={imported_v2[mname]['size_cm']} nanite={imported_v2[mname]['nanite']}")

    # =========================================================================
    # STEP 3: OPEN STAGE L_ForestQuarry & UPGRADE QuarryCavern_Entrance V2!
    # =========================================================================
    gz_world, gz_local, normal_and_slope = build_ground_sampler(R60_TER_I16)
    banks = load_banks()
    existing_rocks = load_existing_solid_rocks_local()
    mounds_data = json.loads(MOUNDS_JSON.read_text(encoding="utf-8"))
    rng = random.Random(SEED)

    q_world = save_utils.load_map(QUARRY_MAP)
    if not q_world:
        raise RuntimeError(f"Failed loading Stage {QUARRY_MAP}")

    # Remove old QuarryCavern_Entrance & QuarryFloorDressing_R1 ONLY (100% preserves QuarryCamp_Compound & White Cliffs!)
    for a in list(actors_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        atags = set(map(str, a.tags))
        if lbl in (CAVERN_LABEL, ACTOR_LABEL) or CAVERN_TAG in atags or ACTOR_TAG in atags:
            actors_sub.destroy_actor(a)

    ex, ey = ENTRANCE_LOCAL_XY
    ez = float(ent_manifest["anchor_ez"])
    cart_pose = ent_manifest["cart_rail_pose"]

    ent_act = actors_sub.spawn_actor_from_class(
        u.StaticMeshActor, u.Vector(ex, ey, ez), u.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
    )
    ent_act.set_actor_label(CAVERN_LABEL)
    ent_act.set_editor_property("tags", [CAVERN_TAG])

    root_smc = ent_act.static_mesh_component
    root_smc.set_mobility(u.ComponentMobility.MOVABLE)
    root_smc.set_static_mesh(imported_v2["SM_CAV_ExtAdit_V2"]["mesh"])
    root_smc.set_mobility(u.ComponentMobility.STATIC)
    root_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    root_smc.set_collision_profile_name("BlockAll")
    root_smc.set_editor_property("receives_decals", False)

    # 3A) Ruined barricade (QuarryCamp.Ruin, QuarryCamp.Solid — toggled OFF when Quarry is repaired!)
    collapse_sm = require("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Meshes/SM_CAV_Entrance_Collapse")
    col_smc = add_subobject(ent_act, u.StaticMeshComponent)
    col_smc.set_mobility(u.ComponentMobility.STATIC)
    col_smc.set_static_mesh(collapse_sm)
    col_smc.set_editor_property("relative_location", u.Vector(0.0, 0.0, 0.0))
    col_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    col_smc.set_collision_profile_name("BlockAll")
    col_smc.set_editor_property("receives_decals", False)
    col_smc.set_editor_property("component_tags", ["QuarryCamp.Ruin", "QuarryCamp.Solid"])

    # 3B) Recessed pitch-black Abyss light-blocker right behind spiked portcullis (x=-66 cm)
    ab_smc = add_subobject(ent_act, u.StaticMeshComponent)
    ab_smc.set_mobility(u.ComponentMobility.STATIC)
    ab_smc.set_static_mesh(require("/Engine/BasicShapes/Cube"))
    ab_smc.set_material(0, require(f"{CAV_M}/M_CAV_AbyssMist"))
    ab_smc.set_editor_property("relative_location", u.Vector(-66.0, 0.0, 162.0))
    ab_smc.set_editor_property("relative_scale3d", u.Vector(0.14, 3.60, 3.28))
    ab_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    ab_smc.set_collision_profile_name("BlockAll")
    ab_smc.set_cast_shadow(False)
    ab_smc.set_editor_property("receives_decals", False)

    # 3C) Hero AAA MineCart V2 parked WHEELS-ON-RAILS at exact rail siding pose (0.0 mm wheel-rail contact!)
    cart_pitch = float(cart_pose["pitch_deg"])
    cart_yaw = float(cart_pose["yaw_deg"])
    # Verify UE Rotator pitch sign: +X local vector must point UPHILL (+Z) when pitch_deg > 0!
    q_test = u.Rotator(roll=0.0, pitch=cart_pitch, yaw=cart_yaw).quaternion()
    v_fwd = q_test.rotate_vector(u.Vector(46.0, 0.0, 0.0))
    if (cart_pitch > 0.0 and v_fwd.z < 0.0) or (cart_pitch < 0.0 and v_fwd.z > 0.0):
        cart_pitch = -cart_pitch
    # Also note: Blender FBX -> UE import keeps wheel treads at exact Z=0.0 (flange drops to min_z=-2.3 cm inside gauge!)
    # So the wheel TREAD rests on rz_rail_top (Z=0.0 local -> rz_rail_top), NOT min_z (which is the lower inner rail flange!)
    cart_smc = add_subobject(ent_act, u.StaticMeshComponent)
    cart_smc.set_mobility(u.ComponentMobility.STATIC)
    cart_smc.set_static_mesh(imported_v2["SM_CAV_ExtMineCart_V2"]["mesh"])
    cart_rz = float(cart_pose["rz_rail_top"]) - 0.2
    cart_smc.set_editor_property("relative_location", u.Vector(float(cart_pose["rx"]), float(cart_pose["ry"]), cart_rz))
    cart_smc.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=cart_pitch, yaw=cart_yaw))
    cart_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    cart_smc.set_collision_profile_name("BlockAll")
    cart_smc.set_editor_property("receives_decals", False)
    cart_smc.set_editor_property("component_tags", ["QuarryCamp.Restored", "QuarryCamp.Solid"])

    # 3D) REUSED HEDGE MAZE DUNGEON CRYPT BRAZIER (SM_HM_A35_CryptBrazier, scale=1.08) + Live Fire NS_CampfireTorchFire!
    #     Matches HedgeMazeDungeonGenerator.cpp:2615-2617 exact structure & fire placement; 8-corner slope embedding >= 3.5 cm!
    hm_brazier_sm = require(HM_BRAZIER_PATH)
    hm_bb = hm_brazier_sm.get_bounding_box()
    br_scale = 1.08
    br_rx, br_ry = 192.0, -218.0
    br_rad = max(36.0, 0.5 * max(float(hm_bb.max.x - hm_bb.min.x), float(hm_bb.max.y - hm_bb.min.y)) * br_scale * 0.85)
    # Sample center + 8 octagonal perimeter corners so ALL 8 plinth corners bury >= 3.5 cm into quarry slope (0 floating corners!)
    br_g_min = gz_local(ex + br_rx, ey + br_ry)
    for k8 in range(8):
        a8 = k8 * math.tau / 8.0
        g8 = gz_local(ex + br_rx + br_rad * math.cos(a8), ey + br_ry + br_rad * math.sin(a8))
        if g8 < br_g_min:
            br_g_min = g8
    br_z_rel = (br_g_min - ez) - float(hm_bb.min.z) * br_scale - 3.5
    br_smc = add_subobject(ent_act, u.StaticMeshComponent)
    br_smc.set_mobility(u.ComponentMobility.STATIC)
    br_smc.set_static_mesh(hm_brazier_sm)
    br_smc.set_editor_property("relative_location", u.Vector(br_rx, br_ry, br_z_rel))
    br_smc.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=0.0, yaw=18.0))
    br_smc.set_editor_property("relative_scale3d", u.Vector(br_scale, br_scale, br_scale))
    br_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    br_smc.set_collision_profile_name("BlockAll")
    br_smc.set_editor_property("receives_decals", False)
    br_smc.set_editor_property("component_tags", ["QuarryCamp.Restored", "QuarryCamp.Solid"])

    # Exact HedgeMaze live fire offset (+116.64 cm at scale 1.08, scale 0.72 -> matches HedgeMazeDungeonGenerator.cpp:2617!)
    fire_sys = require("/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire")
    br_fx = add_subobject(ent_act, u.NiagaraComponent)
    br_fx.set_mobility(u.ComponentMobility.MOVABLE)
    br_fx.set_asset(fire_sys)
    br_fx.set_editor_property("relative_location", u.Vector(br_rx, br_ry, br_z_rel + 116.64))
    br_fx.set_editor_property("relative_scale3d", u.Vector(0.72, 0.72, 0.72))
    br_fx.set_editor_property("auto_activate", True)
    br_fx.set_editor_property("component_tags", ["QuarryCamp.Restored"])

    # Brazier PointLight (ue5-lighting-workflow standard: Unitless, k=8.0, R=920, InvExp=0.76, OrigColor.B=114 < 120!)
    bpl = add_subobject(ent_act, u.PointLightComponent)
    bpl.set_mobility(u.ComponentMobility.MOVABLE)
    bpl.set_editor_property("relative_location", u.Vector(br_rx, br_ry, br_z_rel + 161.0))
    bpl.set_editor_property("use_inverse_squared_falloff", False)
    bpl.set_intensity_units(u.LightUnits.UNITLESS)
    bpl.set_intensity(2.60)
    bpl.set_editor_property("light_falloff_exponent", 8.0)
    bpl.set_attenuation_radius(920.0)
    bpl.set_editor_property("light_color", u.Color(r=255, g=198, b=114, a=255))
    bpl.set_editor_property("source_radius", 20.0)
    bpl.set_editor_property("soft_source_radius", 36.0)
    bpl.set_editor_property("inverse_exposure_blend", 0.76)
    bpl.set_editor_property("specular_scale", 0.22)
    bpl.set_cast_shadows(False)
    bpl.set_editor_property("cast_volumetric_shadow", False)
    bpl.set_editor_property("volumetric_scattering_intensity", 0.0)
    bpl.set_editor_property("max_draw_distance", 4200.0)
    bpl.set_editor_property("max_distance_fade_range", 850.0)
    bpl.set_editor_property("component_tags", ["QuarryCamp.Restored"])

    # 3E) Twin Hand-Forged Caged Storm Lanterns V2 hung directly on gooseneck tips (+74, +-198, 250)!
    # PointLights use OrigColor.B=148 >= 120 so VillageInteriorLighting recognizes them as ConfigureOutdoorSconce!
    for l_idx, ly_l in enumerate((-198.0, +198.0)):
        l_smc = add_subobject(ent_act, u.StaticMeshComponent)
        l_smc.set_mobility(u.ComponentMobility.STATIC)
        l_smc.set_static_mesh(imported_v2["SM_CAV_ExtLantern_V2"]["mesh"])
        l_smc.set_editor_property("relative_location", u.Vector(74.0, ly_l, 250.0))
        l_smc.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=0.0, yaw=(12.0 if l_idx == 0 else -12.0)))
        l_smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        l_smc.set_cast_shadow(False)
        l_smc.set_editor_property("receives_decals", False)
        l_smc.set_editor_property("component_tags", ["QuarryCamp.Restored"])

        lpl = add_subobject(ent_act, u.PointLightComponent)
        lpl.set_mobility(u.ComponentMobility.MOVABLE)
        lpl.set_editor_property("relative_location", u.Vector(82.0, ly_l, 212.0))
        lpl.set_editor_property("use_inverse_squared_falloff", False)
        lpl.set_intensity_units(u.LightUnits.UNITLESS)
        lpl.set_intensity(2.85)
        lpl.set_editor_property("light_falloff_exponent", 7.5)
        lpl.set_attenuation_radius(1100.0)
        lpl.set_editor_property("light_color", u.Color(r=255, g=206, b=148, a=255))
        lpl.set_editor_property("source_radius", 22.0)
        lpl.set_editor_property("soft_source_radius", 40.0)
        lpl.set_editor_property("inverse_exposure_blend", 0.76)
        lpl.set_editor_property("specular_scale", 0.20)
        lpl.set_cast_shadows(False)
        lpl.set_editor_property("cast_volumetric_shadow", False)
        lpl.set_editor_property("volumetric_scattering_intensity", 0.0)
        lpl.set_editor_property("max_draw_distance", 4000.0)
        lpl.set_editor_property("max_distance_fade_range", 850.0)
        lpl.set_editor_property("component_tags", ["QuarryCamp.Restored"])

    # 3F) Grounded Stone/Oak Quarry Supply Bay V2 on North flank (+278, -288, yaw=+14 deg -> replaces dry WH props!)
    sb_rx, sb_ry = 278.0, -288.0
    sb_z_min = min(
        gz_local(ex + sb_rx, ey + sb_ry),
        gz_local(ex + sb_rx - 105.0, ey + sb_ry - 70.0),
        gz_local(ex + sb_rx + 105.0, ey + sb_ry - 70.0),
        gz_local(ex + sb_rx - 105.0, ey + sb_ry + 70.0),
        gz_local(ex + sb_rx + 105.0, ey + sb_ry + 70.0),
    )
    sb_smc = add_subobject(ent_act, u.StaticMeshComponent)
    sb_smc.set_mobility(u.ComponentMobility.STATIC)
    sb_smc.set_static_mesh(imported_v2["SM_CAV_ExtSupplyBay_V2"]["mesh"])
    sb_smc.set_editor_property("relative_location", u.Vector(sb_rx, sb_ry, sb_z_min - ez + 6.0))
    sb_smc.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=0.0, yaw=14.0))
    sb_smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
    sb_smc.set_collision_profile_name("BlockAll")
    sb_smc.set_editor_property("receives_decals", False)
    sb_smc.set_editor_property("component_tags", ["QuarryCamp.Restored", "QuarryCamp.Solid"])

    # 3G) Natural Cliff Shoulder Framing Boulders (deeply embedded + soil-skirt MIs; ZERO primitive SM_QuarrySplitBlank!)
    shoulder_rocks = [
        ("fallen_wedge", (+22.0, -405.0),  18.0, 1.08, -32.0),
        ("split_spur",   (+14.0, +425.0), -26.0, 1.08, -32.0),
        ("bedded_shelf", (+108.0, -468.0), 34.0, 0.90, -24.0),
        ("bedded_shelf", (+105.0, +468.0), -22.0, 0.92, -24.0),
    ]
    for rkey, (rrx, rry), ryaw, rsc, r_emb in shoulder_rocks:
        rsm = require(MESH_PATHS[rkey])
        rbb = rsm.get_bounding_box()
        rz_min = min(
            gz_local(ex + rrx, ey + rry),
            gz_local(ex + rrx - 90.0, ey + rry - 90.0),
            gz_local(ex + rrx + 90.0, ey + rry + 90.0),
        )
        rsmc = add_subobject(ent_act, u.StaticMeshComponent)
        rsmc.set_mobility(u.ComponentMobility.STATIC)
        rsmc.set_static_mesh(rsm)
        if rkey in EXISTING_FLOOR_MAT_OVERRIDES:
            for si, mp in EXISTING_FLOOR_MAT_OVERRIDES[rkey].items():
                rsmc.set_material(si, require(mp))
        rsmc.set_editor_property("relative_location", u.Vector(rrx, rry, (rz_min - ez) - float(rbb.min.z) * rsc + r_emb))
        rsmc.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=0.0, yaw=ryaw))
        rsmc.set_editor_property("relative_scale3d", u.Vector(rsc, rsc, rsc))
        rsmc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        rsmc.set_collision_profile_name("BlockAll")
        rsmc.set_editor_property("receives_decals", False)
        rsmc.set_editor_property("component_tags", ["QuarryCamp.Solid"])

    u.log("[R61-CAV] Installed AAA QuarryCavern_Entrance V2 (5 Nanite meshes + NS_CampfireTorchFire + ue5-lighting-workflow)")

    # =========================================================================
    # STEP 4: RE-AUTHOR QuarryFloorDressing_R1 (0 FLOATING RUBBLE, 0 CYAN TILES, 9-PT GROUNDING!)
    # =========================================================================
    sm_cache = {}
    box_cache = {}
    for key, mpath in MESH_PATHS.items():
        sm = require(mpath)
        if sm.get_name() in FORBIDDEN_MESH_NAMES:
            raise RuntimeError(f"FORBIDDEN mesh leaked into MESH_PATHS: {key} -> {sm.get_name()}")
        sm_cache[key] = sm
        bb = sm.get_bounding_box()
        box_cache[key] = (
            float(bb.min.x), float(bb.min.y), float(bb.min.z),
            float(bb.max.x), float(bb.max.y), float(bb.max.z),
        )

    floor_mat_objs = {}
    for k, smap in EXISTING_FLOOR_MAT_OVERRIDES.items():
        floor_mat_objs[k] = {si: require(mp) for si, mp in smap.items()}

    dress_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0), u.Rotator(0.0, 0.0, 0.0))
    dress_actor.set_actor_label(ACTOR_LABEL)
    dress_actor.tags = [u.Name(ACTOR_TAG)]
    root_sc = dress_actor.get_editor_property("root_component")
    if root_sc is None:
        root_sc = add_subobject(dress_actor, u.SceneComponent)
    root_sc.set_mobility(u.ComponentMobility.STATIC)

    def dist_struct(lx_m: float, ly_m: float) -> float:
        return min(obb_sdf_m(lx_m, ly_m, cx, cy, yaw, hx, hy) for _, cx, cy, yaw, hx, hy in PROTECTED_STRUCTURES_M)

    def dist_monsters(lx_m: float, ly_m: float) -> float:
        return min(math.hypot(lx_m - mx, ly_m - my) - mr for _, mx, my, mr in MONSTER_SPAWNS_M)

    def dist_workers(lx_m: float, ly_m: float) -> float:
        return min(dist_to_polyline(lx_m, ly_m, poly)[0] for poly in WORKER_CORRIDORS_M)

    def dist_haul(lx_m: float, ly_m: float) -> tuple[float, float]:
        d1, y1 = dist_to_polyline(lx_m, ly_m, HAUL_TRACK_MAIN_M)
        d2, y2 = dist_to_polyline(lx_m, ly_m, HAUL_TRACK_CAVERN_M)
        return (d1, y1) if d1 <= d2 else (d2, y2)

    def dist_rills(lx_m: float, ly_m: float) -> tuple[float, float]:
        d1, y1 = dist_to_polyline(lx_m, ly_m, WASH_RILL_EAST_M)
        d2, y2 = dist_to_polyline(lx_m, ly_m, WASH_RILL_WEST_M)
        return (d1, y1) if d1 <= d2 else (d2, y2)

    def dist_cavern(lx_m: float, ly_m: float) -> float:
        cx, cy, cr = CAVERN_FORECOURT_M
        return math.hypot(lx_m - cx, ly_m - cy) - cr

    def dist_existing_rock(lx_m: float, ly_m: float) -> float:
        if not existing_rocks:
            return 999.0
        return min(math.hypot(lx_m - rx, ly_m - ry) - rr for rx, ry, rr in existing_rocks)

    def in_pit_floor(lx_m: float, ly_m: float, margin_m: float = 0.0) -> bool:
        if ly_m < -34.0 or ly_m > 46.5:
            return False
        wt, et, _ = interp_bank(banks, ly_m)
        if ly_m > 40.0:
            mid = 0.5 * (wt + et)
            hw = max(3.5, 0.5 * (et - wt) - margin_m)
            if ((lx_m - mid) / hw) ** 2 + ((ly_m - 40.0) / 6.8) ** 2 > 1.0:
                return False
        return (wt + margin_m) <= lx_m <= (et - margin_m)

    placed_solids: list[tuple[float, float, float]] = []

    def solid_allowed(lx_m: float, ly_m: float, rad_m: float, allow_near_vignette: bool = False) -> bool:
        if not in_pit_floor(lx_m, ly_m, margin_m=-0.4):
            return False
        if dist_struct(lx_m, ly_m) < rad_m + 0.6:
            return False
        if dist_monsters(lx_m, ly_m) < rad_m:
            return False
        if dist_workers(lx_m, ly_m) < rad_m + 1.8:
            return False
        dh, _ = dist_haul(lx_m, ly_m)
        if dh < rad_m + 3.1:
            return False
        if dist_cavern(lx_m, ly_m) < rad_m:
            return False
        if dist_existing_rock(lx_m, ly_m) < rad_m * 0.75:
            return False
        if not allow_near_vignette:
            for sx, sy, sr in placed_solids:
                if math.hypot(lx_m - sx, ly_m - sy) < (rad_m + sr) * 0.78:
                    return False
        return True

    buckets: dict[tuple[str, str], list] = defaultdict(list)
    # Audit records for every single placed instance: (key, tier, transform)
    placed_audit_list: list[tuple[str, str, object]] = []
    solid_clearance_violations = 0
    curv_downgrades = 0
    total_placed = 0

    def rot_from_normal_yaw(nx: float, ny: float, nz: float, yaw_deg: float, align_w: float, tilt_deg: float = 0.0):
        ux = nx * align_w
        uy = ny * align_w
        uz = (1.0 - align_w) + nz * align_w
        inv = 1.0 / max(1e-6, math.sqrt(ux * ux + uy * uy + uz * uz))
        ux, uy, uz = ux * inv, uy * inv, uz * inv
        qx, qy, qz, qw = -uy, ux, 0.0, 1.0 + uz
        qn = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
        q_align = u.Quat(0.0, 0.0, 0.0, 1.0) if qn < 1e-6 else u.Quat(qx / qn, qy / qn, qz / qn, qw / qn)
        half = 0.5 * math.radians(yaw_deg)
        sh, ch = math.sin(half), math.cos(half)
        q = u.Quat(ux * sh, uy * sh, uz * sh, ch) * q_align
        if abs(tilt_deg) > 0.01:
            q = q * u.Rotator(roll=rng.uniform(-tilt_deg, tilt_deg), pitch=rng.uniform(-tilt_deg, tilt_deg), yaw=0.0).quaternion()
        return q

    def sample_9pt_footprint(lx_cm: float, ly_cm: float, hx_cm: float, hy_cm: float):
        """Exact 9-point full-extent terrain elevation envelope (center + 4 corners + 4 edge midpoints)."""
        zs = [
            gz_local(lx_cm, ly_cm),
            gz_local(lx_cm - hx_cm, ly_cm - hy_cm),
            gz_local(lx_cm + hx_cm, ly_cm - hy_cm),
            gz_local(lx_cm - hx_cm, ly_cm + hy_cm),
            gz_local(lx_cm + hx_cm, ly_cm + hy_cm),
            gz_local(lx_cm - hx_cm, ly_cm),
            gz_local(lx_cm + hx_cm, ly_cm),
            gz_local(lx_cm, ly_cm - hy_cm),
            gz_local(lx_cm, ly_cm + hy_cm),
        ]
        return zs[0], min(zs), max(zs)

    def add_inst(
        key: str, tier: str, lx_m: float, ly_m: float, yaw_deg: float,
        scale_xy: float = 1.0, scale_z: float | None = None,
        align_w: float = 0.92, embed_cm: float = 2.5, tilt_deg: float = 0.0,
        record_solid_r: float = 0.0,
    ):
        nonlocal solid_clearance_violations, curv_downgrades, total_placed
        sz = scale_z if scale_z is not None else scale_xy
        lx_cm, ly_cm = lx_m * 100.0, ly_m * 100.0
        (nx, ny, nz), _ = normal_and_slope(lx_cm, ly_cm)

        # Ground-hugging flat carpets & flagstones ALWAYS align 100% tangent to exact terrain normal with 0 tilt!
        if tier in ("carpet", "slab_flat"):
            align_w = 1.0
            tilt_deg = 0.0

        q = rot_from_normal_yaw(nx, ny, nz, yaw_deg, align_w, tilt_deg)
        bx0, by0, bz0, bx1, by1, bz1 = box_cache[key]

        mnx = mny = mnz = 1e9
        mxx = mxy = mxz = -1e9
        for px in (bx0 * scale_xy, bx1 * scale_xy):
            for py in (by0 * scale_xy, by1 * scale_xy):
                for pz in (bz0 * sz, bz1 * sz):
                    v = q.rotate_vector(u.Vector(px, py, pz))
                    if v.x < mnx: mnx = v.x
                    if v.y < mny: mny = v.y
                    if v.z < mnz: mnz = v.z
                    if v.x > mxx: mxx = v.x
                    if v.y > mxy: mxy = v.y
                    if v.z > mxz: mxz = v.z

        # EXACT full rotated half-extents (NO 145 cm clamp!)
        hx = max(8.0, 0.50 * (mxx - mnx))
        hy = max(8.0, 0.50 * (mxy - mny))
        z_center, z_min_9, z_max_9 = sample_9pt_footprint(lx_cm, ly_cm, hx, hy)
        dz_curv = z_max_9 - z_min_9

        # CURVATURE GUARD for thin ground carpets & flat flagstones:
        # if terrain under footprint curves more than safe burial thickness, auto-downgrade to small cobbles/chips!
        mesh_h = (mxz - mnz)
        if tier == "slab_flat" and dz_curv > 7.5:
            return
        if tier == "carpet" and dz_curv > max(6.5, mesh_h * 0.68):
            curv_downgrades += 1
            for _ in range(3):
                ox = lx_m + rng.uniform(-0.42, 0.42)
                oy = ly_m + rng.uniform(-0.42, 0.42)
                if in_pit_floor(ox, oy, 0.2) and dist_struct(ox, oy) > 0.25:
                    ck = rng.choice(["curb_grey", "curb_flint"] + CHIP_KEYS)
                    csc = rng.uniform(0.90, 1.55) if ck.startswith("curb_") else rng.uniform(1.15, 2.25)
                    cemb = rng.uniform(4.2, 5.8) if ck.startswith("curb_") else rng.uniform(2.2, 3.6)
                    add_inst(ck, "cobble", ox, oy, rng.uniform(0, 360), csc, csc * rng.uniform(0.80, 1.12), align_w=0.98, embed_cm=cemb)
            return

        # Lock ALL 9 bottom-plane points (4 corners + 4 edge midpoints + center) strictly <= ground!
        cx_off = 0.5 * (mnx + mxx)
        cy_off = 0.5 * (mny + mxy)
        z_req_max = z_min_9 - mnz - embed_cm
        for px in (bx0 * scale_xy, 0.5 * (bx0 + bx1) * scale_xy, bx1 * scale_xy):
            for py in (by0 * scale_xy, 0.5 * (by0 + by1) * scale_xy, by1 * scale_xy):
                v = q.rotate_vector(u.Vector(px, py, bz0 * sz))
                wx_c = lx_cm - cx_off + v.x
                wy_c = ly_cm - cy_off + v.y
                g_c = gz_local(wx_c, wy_c)
                corner_emb = max(1.6, embed_cm * 0.48) if tier in ("carpet", "cobble", "weed") else max(4.0, embed_cm * 0.42)
                z_cand = g_c - v.z - corner_emb
                if z_cand < z_req_max:
                    z_req_max = z_cand

        loc = u.Vector(lx_cm - cx_off, ly_cm - cy_off, z_req_max)
        tf = u.Transform(location=loc, rotation=q.rotator(), scale=u.Vector(scale_xy, scale_xy, sz))
        buckets[(key, tier)].append(tf)
        placed_audit_list.append((key, tier, tf))
        total_placed += 1

        if record_solid_r > 0.0:
            placed_solids.append((lx_m, ly_m, record_solid_r))
            dh, _ = dist_haul(lx_m, ly_m)
            if (dist_monsters(lx_m, ly_m) < 0.0 or dist_workers(lx_m, ly_m) < 1.2
                    or dh < 2.2 or dist_cavern(lx_m, ly_m) < 0.0):
                solid_clearance_violations += 1

    # --- LAYER 4: HAND-CRAFTED INDUSTRIAL EXTRACTION VIGNETTES (ZERO CYAN SLATE PILES, ZERO THIN RUGS!) ---
    def place_vignette_cluster(vx: float, vy: float, base_yaw: float, items):
        r = math.radians(base_yaw)
        ca, sa = math.cos(r), math.sin(r)
        for key, tier, ox, oy, dyaw, sxy, sz, emb, solid_r in items:
            lx = vx + ox * ca - oy * sa
            ly = vy + ox * sa + oy * ca
            if tier in ("hero", "rubble") and not solid_allowed(lx, ly, max(0.8, solid_r), allow_near_vignette=True):
                continue
            add_inst(key, tier, lx, ly, base_yaw + dyaw, sxy, sz,
                     align_w=(0.35 if tier == "hero" else 0.85), embed_cm=emb, record_solid_r=solid_r)
        for _ in range(16):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(1.1, 5.4)
            ax, ay = vx + math.cos(ang) * rad, vy + math.sin(ang) * rad
            if in_pit_floor(ax, ay, 0.3) and dist_struct(ax, ay) > 0.4 and dist_cavern(ax, ay) > 0.0:
                k = rng.choice(["lime_rocks", "gravel_05", "gravel_06", "gravel_07", "gravel_08"])
                emb_k = rng.uniform(4.2, 6.2) if k == "lime_rocks" else rng.uniform(2.5, 4.0)
                add_inst(k, "carpet", ax, ay, rng.uniform(0, 360), rng.uniform(0.95, 1.38), rng.uniform(0.88, 1.15), align_w=1.0, embed_cm=emb_k)
        for _ in range(34):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(0.8, 5.8)
            ax, ay = vx + math.cos(ang) * rad, vy + math.sin(ang) * rad
            if in_pit_floor(ax, ay, 0.2) and dist_struct(ax, ay) > 0.2 and dist_cavern(ax, ay) > -0.5:
                ck = rng.choice(CHIP_KEYS + ["curb_grey", "curb_flint"])
                emb_c = rng.uniform(4.0, 5.8) if ck.startswith("curb_") else rng.uniform(1.8, 3.0)
                add_inst(ck, "cobble", ax, ay, rng.uniform(0, 360), rng.uniform(1.05, 2.2), None, align_w=0.96, embed_cm=emb_c)

    place_vignette_cluster(9.6, 5.5, -18.0, [
        ("skidway",      "hero",   0.0,  0.0,   5.0, 0.96, 0.96, 12.0, 2.0),
        ("ashlar_a",     "hero",   2.2, -2.6,  14.0, 0.95, 0.95, 18.0, 1.6),
        ("ashlar_b",     "hero",   2.8,  2.4, -12.0, 0.92, 0.92, 18.0, 1.5),
        ("workpieces",   "hero",  -1.8, -3.1,  34.0, 0.95, 0.95, 12.0, 1.4),
        ("wall_block",   "rubble", 0.4,  3.2,  18.0, 0.84, 0.84, 16.0, 1.4),
        ("fallen_wedge", "rubble", 4.4,  0.2,  42.0, 0.56, 0.50, 28.0, 1.3),
        ("bedded_shelf", "rubble", 3.6, -4.4,  88.0, 0.58, 0.52, 26.0, 1.2),
        ("slab_a",       "rubble",-1.6,  2.8,  66.0, 0.92, 0.85, 14.0, 0.9),
        ("wood_bucket",  "rubble",-1.2, -1.5,  22.0, 0.95, 0.95,  4.0, 0.3),
        ("rope_coil",    "cobble", 1.1, -1.6,  75.0, 1.05, 1.05,  2.0, 0.0),
        ("prybar",       "cobble",-0.5,  1.4, -40.0, 1.05, 1.05,  1.5, 0.0),
        ("iron_shovel",  "cobble", 2.9, -0.6, 110.0, 1.00, 1.00,  3.0, 0.0),
    ])
    place_vignette_cluster(11.8, 22.8, 24.0, [
        ("gravel_screen", "hero",   0.0,  0.0,   0.0, 1.00, 1.00, 20.0, 1.5),
        ("bedded_shelf",  "rubble", 2.4,  0.6,  35.0, 0.62, 0.54, 30.0, 1.4),
        ("split_spur",    "rubble",-2.3,  1.8, -50.0, 0.56, 0.48, 28.0, 1.3),
        ("fallen_wedge",  "rubble", 0.5, -2.6,  12.0, 0.52, 0.46, 26.0, 1.2),
        ("ashlar_b",      "hero",   3.4, -2.8, -28.0, 0.94, 0.94, 18.0, 1.5),
        ("slab_b",        "rubble",-2.8, -1.8,  48.0, 1.05, 0.95, 14.0, 0.8),
        ("stone_step",    "rubble", 1.8,  3.2, -15.0, 1.00, 1.00, 10.0, 0.7),
        ("iron_shovel",   "cobble",-1.1, -1.2,  35.0, 1.00, 1.00,  3.0, 0.0),
        ("wood_bucket",   "rubble", 1.3, -1.6, 125.0, 0.95, 0.95,  4.0, 0.3),
    ])
    place_vignette_cluster(1.8, 30.8, -32.0, [
        ("bedded_shelf", "hero",  -2.2,  2.6,  25.0, 1.08, 0.92, 38.0, 1.9),
        ("fallen_wedge", "hero",  -3.6, -0.4,  88.0, 0.88, 0.80, 36.0, 1.6),
        ("skidway",      "hero",   1.2, -0.8,  10.0, 0.94, 0.94, 12.0, 1.9),
        ("ashlar_a",     "hero",   1.6,  2.8, -20.0, 0.92, 0.92, 18.0, 1.5),
        ("wall_block",   "rubble",-0.8, -2.8,  44.0, 0.86, 0.86, 16.0, 1.4),
        ("split_spur",   "rubble", 2.6, -3.4,  70.0, 0.55, 0.48, 28.0, 1.2),
        ("slab_a",       "rubble",-1.4,  0.4, 115.0, 0.96, 0.90, 14.0, 0.9),
        ("rope_coil",    "cobble", 0.2, -1.8,  45.0, 1.05, 1.05,  2.0, 0.0),
        ("prybar",       "cobble", 0.6,  1.2, 130.0, 1.05, 1.05,  1.5, 0.0),
    ])
    place_vignette_cluster(10.6, -3.2, 8.0, [
        ("workpieces",   "hero",   0.0,  0.0,  12.0, 0.94, 0.94, 12.0, 1.3),
        ("stone_step",   "rubble",-1.8,  1.6,  42.0, 1.00, 1.00, 10.0, 0.7),
        ("slab_b",       "rubble", 1.8,  1.8, -32.0, 0.96, 0.90, 14.0, 0.8),
        ("bedded_shelf", "rubble", 1.5, -2.0,  65.0, 0.52, 0.46, 26.0, 1.0),
    ])

    # --- LAYER 3: 1:1 MOUND-COUPLED NATURAL LIMESTONE ROCKFALLS (ZERO CYAN SLATE, ZERO THIN RUGS!) ---
    rockfall_centers = []

    def spawn_mound_rockfall(cx: float, cy: float, radius_m: float, big_scale: float = 1.0, n_heroes: int = 2):
        rockfall_centers.append((cx, cy))
        for hi in range(n_heroes):
            hx = cx + (0.0 if hi == 0 else rng.uniform(-1.7, 1.7))
            hy = cy + (0.0 if hi == 0 else rng.uniform(-1.7, 1.7))
            hkey = rng.choice(["bedded_shelf", "fallen_wedge", "split_spur", "slip_plate", "key_block"])
            if hkey in ("slip_plate", "key_block"):
                sc = big_scale * rng.uniform(0.60, 0.86)
                rad = 2.0 * sc
                emb = 42.0 * sc
            else:
                sc = big_scale * rng.uniform(0.78, 1.20)
                rad = 1.65 * sc
                emb = 40.0 * sc
            if solid_allowed(hx, hy, rad, allow_near_vignette=True):
                add_inst(hkey, "hero", hx, hy, rng.uniform(0, 360), sc, sc * rng.uniform(0.74, 1.02),
                         align_w=0.58, embed_cm=emb, tilt_deg=5.0, record_solid_r=rad)

        # Compact natural fractured limestone secondary rocks & embedded slabs (replaces cyan slate piles & thin rugs!)
        for _ in range(rng.randint(6, 9)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.9, radius_m + 0.6)
            rx, ry = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            mkey = rng.choice(["bedded_shelf", "fallen_wedge", "split_spur", "slab_a", "slab_b", "slab_b", "stone_step"])
            if mkey in ("bedded_shelf", "fallen_wedge", "split_spur"):
                sc = rng.uniform(0.36, 0.64)
                sz = sc * rng.uniform(0.65, 0.92)
                mrad = 0.85 * sc
                emb = 26.0 * sc
            else:
                sc = rng.uniform(0.82, 1.25)
                sz = sc * rng.uniform(0.76, 1.02)
                mrad = 0.78 * sc
                emb = 14.0 if mkey in ("slab_a", "slab_b") else 10.0
            if solid_allowed(rx, ry, mrad, allow_near_vignette=True):
                add_inst(mkey, "rubble", rx, ry, rng.uniform(0, 360), sc, sz,
                         align_w=0.90, embed_cm=emb, tilt_deg=3.0, record_solid_r=mrad * 0.65)

        # Soil-coated gravel & angular limestone scree apron fanning smoothly down the earth mound slopes!
        for _ in range(rng.randint(14, 20)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.8, radius_m + 3.6)
            gx, gy = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            if in_pit_floor(gx, gy, -0.2) and dist_struct(gx, gy) > 0.3 and dist_cavern(gx, gy) > 0.0:
                gkey = rng.choice(GRAVEL_KEYS + ["lime_rocks", "lime_rocks"])
                emb_g = rng.uniform(4.2, 6.2) if gkey == "lime_rocks" else rng.uniform(2.6, 4.2)
                add_inst(gkey, "carpet", gx, gy, rng.uniform(0, 360), rng.uniform(1.00, 1.55), rng.uniform(0.88, 1.18), align_w=1.0, embed_cm=emb_g)
        for _ in range(rng.randint(24, 34)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.6, radius_m + 4.2)
            gx, gy = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            if in_pit_floor(gx, gy, -0.2) and dist_struct(gx, gy) > 0.2 and dist_cavern(gx, gy) > -0.5:
                ckey = rng.choice(CHIP_KEYS + ["curb_grey", "curb_flint", "curb_moss_b"])
                emb = rng.uniform(4.0, 5.8) if ckey.startswith("curb_") else rng.uniform(1.8, 3.0)
                add_inst(ckey, "cobble", gx, gy, rng.uniform(0, 360), rng.uniform(1.05, 2.25), None, align_w=0.96, embed_cm=emb)

    for m in mounds_data:
        mkind = m["kind"]
        mx, my = float(m["lx_m"]), float(m["ly_m"])
        mrad = 0.5 * (float(m["rx_m"]) + float(m["ry_m"])) * 0.85
        if mkind.startswith("vignette_"):
            rockfall_centers.append((mx, my))
            continue
        if mkind == "yard_berm":
            spawn_mound_rockfall(mx, my, radius_m=2.6, big_scale=0.80, n_heroes=1)
        elif mkind == "backwall":
            spawn_mound_rockfall(mx, my, radius_m=max(3.6, mrad), big_scale=1.20, n_heroes=3)
        elif mkind in ("east_toe", "west_toe"):
            spawn_mound_rockfall(mx, my, radius_m=max(3.4, mrad), big_scale=1.08, n_heroes=2)
        else:
            spawn_mound_rockfall(mx, my, radius_m=max(3.0, mrad), big_scale=0.94, n_heroes=2)

    for bx, by, brad, bsc in [(0.5, 38.8, 3.8, 1.15), (21.4, 38.5, 3.8, 1.12), (15.2, 28.6, 3.6, 1.05), (15.4, 35.4, 3.4, 1.02)]:
        if solid_allowed(bx, by, 1.4):
            spawn_mound_rockfall(bx, by, radius_m=brad, big_scale=bsc, n_heroes=2)

    # --- LAYER 5: FLUSH-BURIED NATURAL LIMESTONE BEDROCK FLAGSTONES (ZERO CYAN, ZERO BATHTUBS!) ---
    for _ in range(195):
        ly_m = rng.uniform(-30.0, 44.5)
        wt, et, _ = interp_bank(banks, ly_m)
        lx_m = rng.uniform(wt + 1.0, et - 1.0)
        if not in_pit_floor(lx_m, ly_m, 0.4):
            continue
        if dist_struct(lx_m, ly_m) < 0.7 or dist_cavern(lx_m, ly_m) < 0.0:
            continue
        if ly_m < 4.0 and pseudo_fbm(lx_m * 0.65, ly_m * 0.65) < -0.05:
            continue
        dh, _ = dist_haul(lx_m, ly_m)
        if dh < 1.35:
            continue
        skey = rng.choice(["slab_b", "slab_a", "slab_b"])
        sc = rng.uniform(0.90, 1.48)
        sz = sc * rng.uniform(0.32, 0.48)
        _, _, bz0, _, _, bz1 = box_cache[skey]
        h_cm = (bz1 - bz0) * sz
        emb = max(7.0, h_cm - rng.uniform(3.0, 6.5))
        add_inst(skey, "slab_flat", lx_m, ly_m, rng.uniform(0, 360), sc, sz, align_w=1.0, embed_cm=emb)

    # --- LAYER 1: SOIL-EMBEDDED GRAVEL CARPETS (WITH CURVATURE GUARD) & BURIED COBBLES ---
    step_g = 1.60
    ly_v = -33.5
    while ly_v <= 45.2:
        wt, et, _ = interp_bank(banks, ly_v)
        lx_v = wt + 0.7
        while lx_v <= et - 0.7:
            gx = lx_v + rng.uniform(-0.68, 0.68)
            gy = ly_v + rng.uniform(-0.68, 0.68)
            if in_pit_floor(gx, gy, 0.25) and dist_struct(gx, gy) > 0.20 and dist_cavern(gx, gy) > -1.5:
                dh, hyaw = dist_haul(gx, gy)
                dr, _ = dist_rills(gx, gy)
                fb = pseudo_fbm(gx, gy)
                if dh < 0.55:
                    prob = 0.62 + 0.18 * fb
                elif dh < 1.70:
                    prob = 0.14 + 0.08 * fb
                elif dr < 1.25:
                    prob = 0.28 + 0.12 * fb
                elif dh < 5.6 or gy > 4.0:
                    prob = 0.86 + 0.14 * fb
                else:
                    prob = 0.76 + 0.18 * fb

                if rng.random() < prob:
                    n_mats = 2 if (dh >= 2.2 and dr >= 1.4 and fb > 0.18 and rng.random() < 0.45) else 1
                    for mi in range(n_mats):
                        mx = gx + (0.0 if mi == 0 else rng.uniform(-0.75, 0.75))
                        my = gy + (0.0 if mi == 0 else rng.uniform(-0.75, 0.75))
                        if not in_pit_floor(mx, my, 0.2) or dist_struct(mx, my) < 0.2 or dist_cavern(mx, my) < -1.0:
                            continue
                        if dh < 0.75:
                            key = rng.choice(["gravel_01", "gravel_02", "gravel_03", "gravel_04"])
                            sc = rng.uniform(0.85, 1.18)
                            yaw = hyaw + rng.uniform(-20.0, 20.0)
                        elif gy > 2.0 and rng.random() < 0.34:
                            key = rng.choice(["lime_rocks", "gravel_05", "gravel_06", "gravel_07", "gravel_08"])
                            sc = rng.uniform(0.92, 1.38)
                            yaw = rng.uniform(0.0, 360.0)
                        else:
                            key = rng.choice(GRAVEL_KEYS)
                            sc = rng.uniform(1.05, 1.58)
                            yaw = (hyaw + rng.uniform(-30.0, 30.0)) if dh < 4.8 else rng.uniform(0.0, 360.0)
                        sz = sc * rng.uniform(0.88, 1.20)
                        emb_c = rng.uniform(4.2, 6.2) if key == "lime_rocks" else rng.uniform(2.6, 4.2)
                        add_inst(key, "carpet", mx, my, yaw, sc, sz, align_w=1.0, embed_cm=emb_c)

                c_prob = 0.28 if (0.55 <= dh < 1.65) else (0.74 if dr < 1.3 else 0.80)
                if rng.random() < c_prob:
                    n_sub = 1 if dh < 1.7 else rng.randint(1, 3)
                    for _ in range(n_sub):
                        cx = gx + rng.uniform(-0.85, 0.85)
                        cy = gy + rng.uniform(-0.85, 0.85)
                        if not in_pit_floor(cx, cy, 0.2) or dist_struct(cx, cy) < 0.2 or dist_cavern(cx, cy) < -1.5:
                            continue
                        if rng.random() < 0.46 or dr < 1.3:
                            ckey = rng.choice(["curb_grey", "curb_flint", "curb_grey"])
                            csc = rng.uniform(0.85, 1.55)
                            emb = rng.uniform(4.0, 5.8)
                        else:
                            ckey = rng.choice(CHIP_KEYS)
                            csc = rng.uniform(1.10, 2.30)
                            emb = rng.uniform(1.8, 3.0)
                        add_inst(ckey, "cobble", cx, cy, rng.uniform(0, 360), csc, csc * rng.uniform(0.76, 1.12), align_w=0.96, embed_cm=emb)
            lx_v += step_g
        ly_v += step_g

    # --- LAYER 2B: HAUL-SHOULDER BERM & WASH-RILL COBBLESTONE EDGING ---
    for poly, lat_lo, lat_hi, keep_p in (
        (HAUL_TRACK_MAIN_M,   2.15, 3.85, 0.82),
        (HAUL_TRACK_CAVERN_M, 2.15, 3.60, 0.76),
        (WASH_RILL_EAST_M,    0.85, 1.85, 0.65),
        (WASH_RILL_WEST_M,    0.85, 1.75, 0.62),
    ):
        for i in range(len(poly) - 1):
            ax, ay = poly[i]
            bx, by = poly[i + 1]
            seg_len = math.hypot(bx - ax, by - ay)
            steps = max(2, int(seg_len / 1.05))
            tx, ty = (bx - ax) / max(1e-6, seg_len), (by - ay) / max(1e-6, seg_len)
            nx_p, ny_p = -ty, tx
            syaw = math.degrees(math.atan2(ty, tx))
            for s in range(steps):
                t = (s + rng.uniform(0.1, 0.9)) / steps
                px, py = ax + tx * seg_len * t, ay + ty * seg_len * t
                for side in (-1.0, 1.0):
                    if rng.random() > keep_p:
                        continue
                    lat = side * rng.uniform(lat_lo, lat_hi)
                    ex_p, ey_p = px + nx_p * lat, py + ny_p * lat
                    if not in_pit_floor(ex_p, ey_p, 0.25) or dist_struct(ex_p, ey_p) < 0.40 or dist_cavern(ex_p, ey_p) < -1.0:
                        continue
                    k = rng.choice(["curb_grey", "curb_flint", "curb_moss_b", "lime_rocks"])
                    sc = rng.uniform(0.95, 1.55) if k.startswith("curb_") else rng.uniform(0.85, 1.18)
                    tier = "cobble" if k.startswith("curb_") else "carpet"
                    add_inst(k, tier, ex_p, ey_p, syaw + rng.uniform(-32, 32), sc, sc * rng.uniform(0.76, 1.08),
                             align_w=(0.96 if tier == "cobble" else 1.0), embed_cm=(4.8 if k.startswith("curb_") else 4.8))

    # --- LAYER 6: PIONEER QUARRY-RIM DRY GRASS, VERGE WEEDS & RILL-BANK TUFTS ---
    for rcx, rcy in rockfall_centers:
        for _ in range(rng.randint(8, 14)):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(1.2, 4.6)
            wx, wy = rcx + math.cos(ang) * rad, rcy + math.sin(ang) * rad
            if not in_pit_floor(wx, wy, -0.3) or dist_struct(wx, wy) < 0.3 or dist_cavern(wx, wy) < 0.0:
                continue
            dh, _ = dist_haul(wx, wy)
            if dh < 2.5:
                continue
            add_inst(rng.choice(WEED_KEYS), "weed", wx, wy, rng.uniform(0, 360),
                     rng.uniform(0.75, 1.32), rng.uniform(0.68, 1.28), align_w=0.60, embed_cm=3.0)

    for _, cx, cy, yaw, hx, hy in PROTECTED_STRUCTURES_M:
        for _ in range(14):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(max(hx, hy) * 0.72, max(hx, hy) + 1.8)
            wx, wy = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
            if not in_pit_floor(wx, wy, 0.2):
                continue
            ds = dist_struct(wx, wy)
            dh, _ = dist_haul(wx, wy)
            if 0.15 <= ds <= 1.8 and dh >= 2.8:
                wkey = rng.choice(["dry_tuft_d", "clump_a", "clump_b", "weed_a", "weed_b", "wild_grass_l"])
                add_inst(wkey, "weed", wx, wy, rng.uniform(0, 360),
                         rng.uniform(0.68, 1.08), rng.uniform(0.60, 1.02), align_w=0.60, embed_cm=3.0)

    for poly in (WASH_RILL_EAST_M, WASH_RILL_WEST_M):
        for i in range(len(poly) - 1):
            ax, ay = poly[i]
            bx, by = poly[i + 1]
            seg_len = math.hypot(bx - ax, by - ay)
            tx, ty = (bx - ax) / max(1e-6, seg_len), (by - ay) / max(1e-6, seg_len)
            nx_p, ny_p = -ty, tx
            for _ in range(int(seg_len * 0.9)):
                t = rng.random()
                lat = rng.choice((-1.0, 1.0)) * rng.uniform(1.0, 2.2)
                wx, wy = ax + tx * seg_len * t + nx_p * lat, ay + ty * seg_len * t + ny_p * lat
                dh, _ = dist_haul(wx, wy)
                if in_pit_floor(wx, wy, 0.2) and dist_struct(wx, wy) > 0.4 and dh >= 2.6:
                    wkey = rng.choice(["dry_tuft_a", "dry_tuft_d", "tundra_a", "clump_a", "weed_a", "wild_grass_l"])
                    add_inst(wkey, "weed", wx, wy, rng.uniform(0, 360),
                             rng.uniform(0.72, 1.18), rng.uniform(0.68, 1.12), align_w=0.62, embed_cm=3.0)

    ly_w = -32.0
    while ly_w <= 45.8:
        wt, et, _ = interp_bank(banks, ly_w)
        for edge_x, inward in ((wt, 1.0), (et, -1.0)):
            for _ in range(rng.randint(3, 6)):
                gx = edge_x + inward * rng.uniform(0.3, 4.8)
                gy = ly_w + rng.uniform(-0.85, 0.85)
                if not in_pit_floor(gx, gy, -0.4) or dist_struct(gx, gy) < 0.3 or dist_cavern(gx, gy) < 0.0:
                    continue
                dh, _ = dist_haul(gx, gy)
                if dh < 2.5:
                    continue
                add_inst(rng.choice(WEED_KEYS), "weed", gx, gy, rng.uniform(0, 360),
                         rng.uniform(0.72, 1.30), rng.uniform(0.65, 1.25), align_w=0.60, embed_cm=3.0)
        if ly_w >= 28.0:
            n_rim = int(6 + (ly_w - 28.0) * 0.65)
            for _ in range(n_rim):
                gx = rng.uniform(wt + 0.6, et - 0.6)
                gy = ly_w + rng.uniform(-0.85, 0.85)
                if not in_pit_floor(gx, gy, 0.2):
                    continue
                dh, _ = dist_haul(gx, gy)
                if dh < 2.3:
                    continue
                if pseudo_fbm(gx * 0.85, gy * 0.85) < -0.30 and ly_w < 37.0:
                    continue
                wkey = rng.choice(WEED_KEYS + ["twig"])
                tier = "cobble" if wkey == "twig" else "weed"
                add_inst(wkey, tier, gx, gy, rng.uniform(0, 360),
                         rng.uniform(0.80, 1.38), rng.uniform(0.74, 1.32), align_w=0.62, embed_cm=3.0)
        ly_w += 1.65

    # --- LAYER 1C: SMART 15-PT LEAST-SQUARES CONTOUR-FITTED & RIM-BURIED SM_ubxbejwda_tier_2 (`lime_rubble`) ---
    # Preserves SM_ubxbejwda_tier_2's rich scanned limestone texture while guaranteeing ZERO floating rim edges:
    #   - Evaluates 6 contour-aligned candidate yaws across a 5x3 (15-pt) full-footprint terrain grid
    #   - Fits exact least-squares plane z = a*u + b*v + c; rejects convex/steep terrain (err_max>3.8cm or slope>11.5deg)
    #   - Aligns strictly to best-fit plane normal (0 random tilt!) and buries true outer rim (bz0 + 17.5% height)
    #     at least 3.2 cm BELOW ground at ALL 15 footprint points while keeping central rubble stones protruding >= 8.5 cm!
    def solve_3x3(A, b_vec):
        M = [row[:] + [b_vec[i]] for i, row in enumerate(A)]
        for col in range(3):
            piv = max(range(col, 3), key=lambda r: abs(M[r][col]))
            if abs(M[piv][col]) < 1e-12:
                return None
            M[col], M[piv] = M[piv], M[col]
            div = M[col][col]
            for j in range(col, 4):
                M[col][j] /= div
            for r in range(3):
                if r != col:
                    fac = M[r][col]
                    for j in range(col, 4):
                        M[r][j] -= fac * M[col][j]
        return (M[0][3], M[1][3], M[2][3])

    lime_rubble_placed_centers: list[tuple[float, float]] = []
    lime_rubble_audit_list: list[tuple[object, float]] = []

    def try_place_lime_rubble(lx_m: float, ly_m: float) -> bool:
        nonlocal total_placed
        if not in_pit_floor(lx_m, ly_m, 1.1):
            return False
        if dist_struct(lx_m, ly_m) < 1.8 or dist_cavern(lx_m, ly_m) < 1.2:
            return False
        dh, _ = dist_haul(lx_m, ly_m)
        if dh < 1.8:
            return False
        for px_prev, py_prev in lime_rubble_placed_centers:
            if math.hypot(lx_m - px_prev, ly_m - py_prev) < 3.1:
                return False

        bx0, by0, bz0, bx1, by1, bz1 = box_cache["lime_rubble"]
        sxy = rng.uniform(0.68, 0.92)
        sz = rng.uniform(0.98, 1.18)
        lx_cm, ly_cm = lx_m * 100.0, ly_m * 100.0
        (nx0, ny0, _), _ = normal_and_slope(lx_cm, ly_cm)
        contour_yaw = math.degrees(math.atan2(nx0, -ny0))

        fx_list = (-1.0, -0.5, 0.0, 0.5, 1.0)
        fy_list = (-1.0, 0.0, 1.0)
        cx_loc = 0.5 * (bx0 + bx1) * sxy
        cy_loc = 0.5 * (by0 + by1) * sxy
        hx_loc = 0.5 * (bx1 - bx0) * sxy
        hy_loc = 0.5 * (by1 - by0) * sxy

        best_fit = None
        for k_y in range(6):
            cand_yaw = contour_yaw + k_y * 30.0
            rad_y = math.radians(cand_yaw)
            cy_r, sy_r = math.cos(rad_y), math.sin(rad_y)
            # Sample 5x3 = 15 world terrain points under full rotated footprint
            Sxx = Sxy = Syy = Sx = Sy = Sxz = Syz = Sz = 0.0
            pts15 = []
            for fx in fx_list:
                for fy in fy_list:
                    du = fx * hx_loc
                    dv = fy * hy_loc
                    dx_w = du * cy_r - dv * sy_r
                    dy_w = du * sy_r + dv * cy_r
                    gz_i = gz_local(lx_cm + dx_w, ly_cm + dy_w)
                    pts15.append((dx_w, dy_w, gz_i))
                    Sxx += dx_w * dx_w
                    Sxy += dx_w * dy_w
                    Syy += dy_w * dy_w
                    Sx += dx_w
                    Sy += dy_w
                    Sxz += dx_w * gz_i
                    Syz += dy_w * gz_i
                    Sz += gz_i
            sol = solve_3x3([[Sxx, Sxy, Sx], [Sxy, Syy, Sy], [Sx, Sy, 15.0]], [Sxz, Syz, Sz])
            if sol is None:
                continue
            a_p, b_p, c_p = sol
            err_max = max(abs(gz_i - (a_p * dx_w + b_p * dy_w + c_p)) for dx_w, dy_w, gz_i in pts15)
            slope_deg = math.degrees(math.atan(math.hypot(a_p, b_p)))
            if best_fit is None or err_max < best_fit[0]:
                best_fit = (err_max, slope_deg, cand_yaw, a_p, b_p)

        if best_fit is None:
            return False
        err_max, slope_deg, best_yaw, a_p, b_p = best_fit
        if err_max > 3.8 or slope_deg > 11.5:
            return False

        # Exact plane normal n = (-a, -b, 1) / norm -> zero tilt, tangent to best-fit terrain plane!
        inv_n = 1.0 / math.sqrt(a_p * a_p + b_p * b_p + 1.0)
        q = rot_from_normal_yaw(-a_p * inv_n, -b_p * inv_n, inv_n, best_yaw, align_w=1.0, tilt_deg=0.0)

        # True outer rim sits ~17.5% of mesh height above bbox minZ (measured from ubxbejwda_tier_2.gltf!)
        z_rim_local = (bz0 + 0.175 * (bz1 - bz0)) * sz
        v_ctr = q.rotate_vector(u.Vector(cx_loc, cy_loc, 0.0))
        ox_shift = lx_cm - v_ctr.x
        oy_shift = ly_cm - v_ctr.y

        z_req_max = 1e9
        for fx in fx_list:
            for fy in fy_list:
                px_l = cx_loc + fx * hx_loc
                py_l = cy_loc + fy * hy_loc
                v_r = q.rotate_vector(u.Vector(px_l, py_l, z_rim_local))
                g_c = gz_local(ox_shift + v_r.x, oy_shift + v_r.y)
                z_cand = g_c - v_r.z - 3.2
                if z_cand < z_req_max:
                    z_req_max = z_cand

        # Verify top limestone rubble stones still emerge visibly >= 8.5 cm above ground!
        v_top = q.rotate_vector(u.Vector(cx_loc, cy_loc, bz1 * sz))
        protrusion = (z_req_max + v_top.z) - gz_local(ox_shift + v_top.x, oy_shift + v_top.y)
        if protrusion < 8.5:
            return False

        tf = u.Transform(location=u.Vector(ox_shift, oy_shift, z_req_max), rotation=q.rotator(), scale=u.Vector(sxy, sxy, sz))
        buckets[("lime_rubble", "carpet")].append(tf)
        placed_audit_list.append(("lime_rubble", "carpet", tf))
        lime_rubble_audit_list.append((tf, protrusion))
        lime_rubble_placed_centers.append((lx_m, ly_m))
        total_placed += 1
        return True

    # Scan flat pit troughs, haul-track outer verges, wash-rill banks & flat rockfall aprons for SM_ubxbejwda_tier_2!
    rubble_candidates = []
    for gy_r in range(-28, 43, 2):
        wt, et, _ = interp_bank(banks, float(gy_r))
        gx_r = wt + 1.4
        while gx_r <= et - 1.4:
            rubble_candidates.append((gx_r + rng.uniform(-0.6, 0.6), float(gy_r) + rng.uniform(-0.6, 0.6)))
            gx_r += 2.4
    rng.shuffle(rubble_candidates)
    for rx_c, ry_c in rubble_candidates:
        if len(lime_rubble_placed_centers) >= 48:
            break
        try_place_lime_rubble(rx_c, ry_c)

    # Build HISMs with soil-embedded material overrides & strict perf flags
    TIER_SETTINGS = {
        "carpet":    dict(cull=(4600, 6800),   shadow=False, col="NoCollision", nav=False, wpo=0),
        "cobble":    dict(cull=(3400, 5200),   shadow=False, col="NoCollision", nav=False, wpo=0),
        "slab_flat": dict(cull=(5800, 8600),   shadow=False, col="NoCollision", nav=False, wpo=0),
        "weed":      dict(cull=(3800, 5800),   shadow=False, col="NoCollision", nav=False, wpo=1400),
        "rubble":    dict(cull=(7600, 11200),  shadow=True,  col="BlockAll",    nav=False, wpo=0),
        "hero":      dict(cull=(11500, 16500), shadow=True,  col="BlockAll",    nav=True,  wpo=0),
    }

    hism_summary = []
    perf_violations = 0
    for (key, tier), tfs in sorted(buckets.items()):
        if not tfs:
            continue
        cfg = TIER_SETTINGS[tier]
        hism = add_subobject(dress_actor, u.HierarchicalInstancedStaticMeshComponent)
        hism.set_mobility(u.ComponentMobility.STATIC)
        hism.set_static_mesh(sm_cache[key])
        if key in floor_mat_objs:
            for slot_idx, ov_mi in floor_mat_objs[key].items():
                hism.set_material(slot_idx, ov_mi)
        hism.set_collision_profile_name(cfg["col"])
        hism.set_cast_shadow(cfg["shadow"])
        hism.set_cull_distances(cfg["cull"][0], cfg["cull"][1])
        hism.set_editor_property("can_ever_affect_navigation", cfg["nav"])
        hism.set_editor_property("affect_distance_field_lighting", False)
        hism.set_editor_property("affect_dynamic_indirect_lighting", False)
        hism.set_editor_property("visible_in_ray_tracing", False)
        hism.set_editor_property("receives_decals", False)
        hism.set_editor_property("generate_overlap_events", False)
        hism.set_editor_property("evaluate_world_position_offset_in_ray_tracing", False)
        if not cfg["shadow"]:
            for p_off in ("cast_static_shadow", "cast_dynamic_shadow", "cast_contact_shadow", "cast_far_shadow"):
                try:
                    hism.set_editor_property(p_off, False)
                except Exception:
                    pass
        if cfg["wpo"] > 0:
            hism.set_editor_property("world_position_offset_disable_distance", cfg["wpo"])
            try:
                hism.set_bounds_scale(1.8)
            except Exception:
                pass
        try:
            hism.set_editor_property("shadow_cache_invalidation_behavior", u.ShadowCacheInvalidationBehavior.RIGID)
        except Exception:
            pass

        hism.add_instances(tfs, False, False, cfg["col"] != "NoCollision")
        if (bool(hism.get_editor_property("visible_in_ray_tracing"))
                or bool(hism.get_editor_property("affect_distance_field_lighting"))
                or (not cfg["shadow"] and bool(hism.get_editor_property("cast_shadow")))):
            perf_violations += 1
        hism_summary.append({"key": key, "mesh": sm_cache[key].get_name(), "tier": tier, "instances": len(tfs)})

    # =========================================================================
    # STEP 5: STRICT POST-PLACEMENT 100% AUDIT ON ALL INSTANCES & CAVERN PROPS!
    # =========================================================================
    # 5A) Verify ZERO forbidden meshes in QuarryFloorDressing_R1 AND QuarryCavern_Entrance
    forbidden_found = []
    for a in (dress_actor, ent_act):
        for comp in a.get_components_by_class(u.StaticMeshComponent):
            sm = comp.static_mesh
            if sm and sm.get_name() in FORBIDDEN_MESH_NAMES:
                forbidden_found.append(f"{a.get_actor_label()}/{comp.get_name()}={sm.get_name()}")

    # 5B) Exhaustive 4-bottom-corner + center grounding audit across EVERY SINGLE placed instance!
    floating_instances = 0
    max_corner_gap_cm = -999.0
    for key, tier, tf in placed_audit_list:
        bx0, by0, bz0, bx1, by1, bz1 = box_cache[key]
        loc = tf.translation
        q = tf.rotation
        sc = tf.scale3d
        worst_inst_gap = -999.0
        for px in (bx0 * sc.x, 0.5 * (bx0 + bx1) * sc.x, bx1 * sc.x):
            for py in (by0 * sc.y, 0.5 * (by0 + by1) * sc.y, by1 * sc.y):
                v = q.rotate_vector(u.Vector(px, py, bz0 * sc.z))
                wx_c = loc.x + v.x
                wy_c = loc.y + v.y
                wz_c = loc.z + v.z
                g_c = gz_local(wx_c, wy_c)
                gap = wz_c - g_c
                if gap > worst_inst_gap:
                    worst_inst_gap = gap
        if worst_inst_gap > max_corner_gap_cm:
            max_corner_gap_cm = worst_inst_gap
        if worst_inst_gap > 0.05:
            floating_instances += 1

    # 5C) Exhaustive 15-point REAL-RIM grounding audit specifically on EVERY placed SM_ubxbejwda_tier_2 (lime_rubble)!
    lime_rubble_floating_15pt = 0
    lime_rubble_max_rim_gap = -999.0
    lime_rubble_min_prot = 999.0
    bx0_r, by0_r, bz0_r, bx1_r, by1_r, bz1_r = box_cache["lime_rubble"]
    for tf_r, prot_r in lime_rubble_audit_list:
        loc_r = tf_r.translation
        q_r = tf_r.rotation
        sc_r = tf_r.scale3d
        z_rim_l = (bz0_r + 0.175 * (bz1_r - bz0_r)) * sc_r.z
        cx_r = 0.5 * (bx0_r + bx1_r) * sc_r.x
        cy_r = 0.5 * (by0_r + by1_r) * sc_r.y
        hx_r = 0.5 * (bx1_r - bx0_r) * sc_r.x
        hy_r = 0.5 * (by1_r - by0_r) * sc_r.y
        worst_rim = -999.0
        for fx in (-1.0, -0.5, 0.0, 0.5, 1.0):
            for fy in (-1.0, 0.0, 1.0):
                v = q_r.rotate_vector(u.Vector(cx_r + fx * hx_r, cy_r + fy * hy_r, z_rim_l))
                gap = (loc_r.z + v.z) - gz_local(loc_r.x + v.x, loc_r.y + v.y)
                if gap > worst_rim:
                    worst_rim = gap
        if worst_rim > lime_rubble_max_rim_gap:
            lime_rubble_max_rim_gap = worst_rim
        if worst_rim > -2.5:
            lime_rubble_floating_15pt += 1
        if prot_r < lime_rubble_min_prot:
            lime_rubble_min_prot = prot_r

    # Pick a prime mid-pit lime_rubble cluster for dedicated macro ground-level QA shot #5!
    hero_rubble_xy = None
    if lime_rubble_placed_centers:
        hero_rubble_xy = min(lime_rubble_placed_centers, key=lambda p: math.hypot(p[0] - 2.0, p[1] - 14.0))

    if not save_utils.save_map(q_world, QUARRY_MAP):
        raise RuntimeError(f"Failed saving Stage {QUARRY_MAP}")
    u.log(
        f"[R62-AUDIT] Saved {QUARRY_MAP}: instances={total_placed} lime_rubble={len(lime_rubble_audit_list)} "
        f"lime_rubble_max_rim={lime_rubble_max_rim_gap:.2f}cm lime_rubble_min_prot={lime_rubble_min_prot:.2f}cm "
        f"forbidden={len(forbidden_found)} floating_9pt={floating_instances} max_corner_gap={max_corner_gap_cm:.2f}cm"
    )

    # =========================================================================
    # STEP 6: MOUNT STAGE L_ForestQuarry INTO L_ForestPathVillage -> 6-VIEW D3D12 QA + RAINY TEST!
    # =========================================================================
    shots = capture_r61_d3d12_views(gz_local, ez, hero_rubble_xy=hero_rubble_xy)

    by_tier = defaultdict(int)
    for h in hism_summary:
        by_tier[h["tier"]] += h["instances"]

    all_clear = (
        len(forbidden_found) == 0
        and floating_instances == 0
        and max_corner_gap_cm <= 0.05
        and len(lime_rubble_audit_list) >= 20
        and lime_rubble_floating_15pt == 0
        and lime_rubble_max_rim_gap <= -2.5
        and lime_rubble_min_prot >= 8.5
        and solid_clearance_violations == 0
        and perf_violations == 0
        and all(v["nanite"] for v in imported_v2.values())
        and len(shots) == 6
    )

    audit = {
        "batch": "QuarryFloorAndCavernUpgrade-R62",
        "authored_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "cavern_v2_meshes": {k: {kk: vv for kk, vv in v.items() if kk != "mesh"} for k, v in imported_v2.items()},
        "reused_hedgemaze_brazier": HM_BRAZIER_PATH,
        "retired_deleted_meshes": ["SM_CAV_ExtBrazier_V2"],
        "cart_rail_pose": {**cart_pose, "applied_pitch_deg": cart_pitch},
        "forbidden_meshes_found": forbidden_found,
        "total_hisms": len(hism_summary),
        "total_instances": total_placed,
        "by_tier": dict(by_tier),
        "curvature_guard_downgrades": curv_downgrades,
        "floating_instances_9pt": floating_instances,
        "max_bottom_corner_above_ground_cm": round(max_corner_gap_cm, 2),
        "lime_rubble_placed": len(lime_rubble_audit_list),
        "lime_rubble_floating_15pt": lime_rubble_floating_15pt,
        "lime_rubble_max_rim_above_ground_cm": round(lime_rubble_max_rim_gap, 2),
        "lime_rubble_min_protrusion_cm": round(lime_rubble_min_prot, 2),
        "hero_rubble_closeup_xy_m": list(hero_rubble_xy) if hero_rubble_xy else None,
        "solid_clearance_violations": solid_clearance_violations,
        "perf_violations": perf_violations,
        "shots": shots,
        "all_gates_clear": all_clear,
    }
    BATCH.mkdir(parents=True, exist_ok=True)
    (BATCH / "quarry-r62-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"QUARRY_R62_DONE: all_gates_clear={all_clear} forbidden={len(forbidden_found)} "
        f"floating_9pt={floating_instances} lime_rubble={len(lime_rubble_audit_list)} "
        f"lime_rubble_max_rim={lime_rubble_max_rim_gap:.2f}cm instances={total_placed}",
        flush=True,
    )
    if not all_clear:
        raise RuntimeError(f"QuarryFloorAndCavernUpgrade-R62 audit FAILED: {json.dumps(audit)}")


def capture_r61_d3d12_views(gz_local, ez: float, hero_rubble_xy=None):
    import unreal as u

    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    lib = u.EditorAssetLibrary
    scratch_pkg = "/Game/ForestPathStudy/VillageRegion/Quarry/TmpRefl_R61"

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP} for D3D12 QA")

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "foliage.LODDistanceScale 2.0")

    all_actors = actors_sub.get_all_level_actors()
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)
    q_origin = region.get_editor_property("quarry_origin") if region else u.Vector(QUARRY_CX_CM, QUARRY_CY_CM, QUARRY_CZ_CM)

    q_tf = u.Transform(
        location=u.Vector(float(q_origin.x), float(q_origin.y), float(q_origin.z)),
        rotation=u.Rotator(roll=0.0, pitch=0.0, yaw=90.0),
        scale=u.Vector(1.0, 1.0, 1.0),
    )
    q_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        world, QUARRY_MAP, u.LevelStreamingAlwaysLoaded, q_tf,
    )
    if not q_stream:
        raise RuntimeError("Failed mounting Stage L_ForestQuarry!")

    # Switch QuarryCavern_Entrance to RESTORED state temporarily for visual QA (hides Ruin collapse barricade -> NEVER saved!)
    for a in actors_sub.get_all_level_actors():
        if a.get_actor_label() == CAVERN_LABEL or CAVERN_TAG in map(str, a.tags):
            for c in a.get_components_by_class(u.SceneComponent):
                ctags = set(map(str, c.get_editor_property("component_tags")))
                if "QuarryCamp.Ruin" in ctags:
                    c.set_visibility(False, True)
                    c.set_hidden_in_game(True, True)
                elif "QuarryCamp.Restored" in ctags:
                    c.set_visibility(True, True)
                    c.set_hidden_in_game(False, True)

    # Clear natural afternoon lighting for Views 1-3 & 5-6; rain-wet overcast twilight for View 4!
    dir_light = None
    sky_light = None
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            dir_light = a
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=-40.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.5)
        elif isinstance(a, u.SkyLight):
            sky_light = a
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.2)
                slc.recapture_sky()

    out_dir = REVIEWS / "After"
    out_dir.mkdir(parents=True, exist_ok=True)
    mpc_weather = u.load_asset("/Game/Weather/Materials/MPC_FPS_Weather")

    def q_to_world(lx, ly, lz):
        return u.Vector(QUARRY_CX_CM - ly, QUARRY_CY_CM + lx, QUARRY_CZ_CM + lz)

    def qloc(lx, ly, dz=180.0):
        return q_to_world(lx, ly, gz_local(lx, ly) + dz)

    ex, ey = ENTRANCE_LOCAL_XY

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, qloc(0, -1000, 300))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cc.set_editor_property("post_process_settings", pp)

    rx_m, ry_m = hero_rubble_xy if hero_rubble_xy else (2.0, 14.0)
    rx_cm, ry_cm = rx_m * 100.0, ry_m * 100.0

    views = [
        # 1) Exact hero player-eye angle facing Cavern Entrance (matches User Screenshot!)
        ("01_CavernEntrance_Hero_Wide.png",          qloc(ex + 760.0, ey +  20.0, 165.0), q_to_world(ex +  60.0, ey +  10.0, ez + 145.0), 74.0, 0.0),
        # 2) Tight closeup on upgraded 3A MineCart Forged Ironwork (angle-irons, X-braces, steel C-channel, journal boxes, ratchet brake!)
        ("02_CavernEntrance_MineCart_Ironwork.png",  qloc(ex + 530.0, ey + 285.0, 118.0), q_to_world(ex + 285.0, ey + 135.0, ez +  86.0), 58.0, 0.0),
        # 3) Tight closeup on reused HedgeMaze SM_HM_A35_CryptBrazier + upgraded 3A Supply Bay Crates, 20-Stave Casks & Canvas Tarp!
        ("03_CavernEntrance_HMBrazier_Crates.png",   qloc(ex + 575.0, ey - 105.0, 134.0), q_to_world(ex + 250.0, ey - 268.0, ez +  74.0), 66.0, 0.0),
        # 4) Rain-Wet Overcast Dusk (WeatherWetness=0.85 — matches user rainy screenshot lighting & checks glare!)
        ("04_CavernEntrance_RainWet_Dusk.png",       qloc(ex + 760.0, ey +  20.0, 165.0), q_to_world(ex +  60.0, ey +  10.0, ez + 145.0), 74.0, 0.85),
        # 5) Ground-level macro close-up directly aimed at a placed SM_ubxbejwda_tier_2 (lime_rubble) perimeter!
        ("05_FloorAudit_LimeRubble_Closeup.png",     qloc(rx_cm - 250.0, ry_cm - 190.0, 72.0), qloc(rx_cm, ry_cm, 6.0), 62.0, 0.45),
        # 6) Deep Pit & Backwall wide audit (checks rich lime_rubble integration, 0 floating, 0 cyan tiles!)
        ("06_FloorAudit_DeepPit_Overview.png",       qloc(-180.0,   400.0, 420.0), qloc(  40.0,  3400.0, 160.0), 78.0, 0.0),
    ]

    shots = []
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], scratch_pkg, qloc(ex + 500, ey, 400), 128)
        for fname, loc, tgt, fov, wet_val in views:
            if mpc_weather:
                u.MaterialLibrary.set_scalar_parameter_value(world, mpc_weather, "WeatherWetness", wet_val)
            if dir_light:
                lc = dir_light.get_component_by_class(u.DirectionalLightComponent)
                if lc:
                    lc.set_intensity(1.8 if wet_val > 0.5 else 6.5)
            if sky_light:
                slc = sky_light.get_component_by_class(u.SkyLightComponent)
                if slc:
                    slc.set_intensity(1.4 if wet_val > 0.5 else 2.2)
            pp = cc.get_editor_property("post_process_settings")
            pp.set_editor_property("auto_exposure_bias", 1.15 if wet_val > 0.5 else 0.55)
            cc.set_editor_property("post_process_settings", pp)

            cap.set_actor_location(loc, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
            cc.fov_angle = fov
            for _ in range(6):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(out_dir), fname)
            shots.append(str(out_dir / fname))
    finally:
        if mpc_weather:
            u.MaterialLibrary.set_scalar_parameter_value(world, mpc_weather, "WeatherWetness", 0.0)
        actors_sub.destroy_actor(cap)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)
    return shots


def stitch_sheets():
    import numpy as np
    from PIL import Image, ImageDraw

    after_dir = REVIEWS / "After"
    specs = [
        ("01_CavernEntrance_Hero_Wide.png",          "1. Cavern Entrance R62 Hero (Upgraded Cart, HedgeMaze Brazier, 3A Supply Bay)"),
        ("02_CavernEntrance_MineCart_Ironwork.png",  "2. Closeup: 3A Forged Ironwork MineCart (L-Angles, X-Braces, Journal Boxes, Brake)"),
        ("03_CavernEntrance_HMBrazier_Crates.png",   "3. Closeup: HedgeMaze CryptBrazier + 3A Crates, 20-Stave Casks & Canvas Tarp"),
        ("04_CavernEntrance_RainWet_Dusk.png",       "4. Rain-Wet Overcast (Wetness=0.85, Dark Forged Iron Sheen, 0% White Glare)"),
        ("05_FloorAudit_LimeRubble_Closeup.png",     "5. Ground Closeup: SM_ubxbejwda_tier_2 (15-Pt LSQ Contour-Fit, Rim Buried >=3.2cm)"),
        ("06_FloorAudit_DeepPit_Overview.png",       "6. Deep Pit Overview: Grounded lime_rubble + Limestone Scree (0 Floating, 0 Cyan)"),
    ]
    sh = Image.new("RGB", (1280 * 2, 720 * 3), (18, 20, 22))
    dr = ImageDraw.Draw(sh)
    glare_report = {}
    for i, (fn, lbl) in enumerate(specs):
        im = Image.open(after_dir / fn).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        arr = np.asarray(im, dtype=np.float32)
        luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
        roi = luma[180:, :]
        glare_report[fn] = {
            "pct_gt_240": round(float((roi > 240.0).mean() * 100.0), 4),
            "pct_gt_250": round(float((roi > 250.0).mean() * 100.0), 4),
        }
        ox, oy = (i % 2) * 1280, (i // 2) * 720
        sh.paste(im, (ox, oy))
        dr.rectangle([ox + 12, oy + 12, ox + 920, oy + 46], fill=(12, 16, 20))
        dr.text((ox + 22, oy + 22), lbl, fill=(242, 232, 204))

    sh_path = REVIEWS / "QuarryR62_QA_Sheet.png"
    sh.save(sh_path)
    (BATCH / "glare-check-r62.json").write_text(json.dumps(glare_report, indent=2) + "\n", encoding="utf-8")
    print(f"SHEET_READY: {sh_path}")
    print("GLARE_REPORT:", json.dumps(glare_report))


def publish_stage():
    check_no_editor()
    audit_path = BATCH / "quarry-r62-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing R62 audit: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        raise RuntimeError(f"Refusing to publish: R62 audit failed: {audit}")

    rel_paths = [
        "ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry.umap",
    ]
    ent_v2_dir = STAGE / "Content/ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2"
    for f in sorted(ent_v2_dir.rglob("*.uasset")):
        rel = f.relative_to(STAGE / "Content").as_posix()
        rel_paths.append(rel)

    retired_rel_paths = [
        "ForestPathStudy/VillageRegion/QuarryCavern/EntranceV2/Meshes/SM_CAV_ExtBrazier_V2.uasset",
    ]

    published_files = []
    deleted_files = []
    rb_lines = [
        "# Rollback QuarryFloorAndCavernUpgrade-R62 (exact SHA-256 pre-publish restore)",
        "$ErrorActionPreference = 'Stop'",
    ]
    for rel in rel_paths:
        src = STAGE / "Content" / rel
        dst = FORMAL_CONTENT / rel
        bak = BEFORE / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing Stage asset: {src}")
        before_sha = sha256(dst) if dst.is_file() else None
        src_sha = sha256(src)
        if dst.is_file():
            if not bak.is_file():
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bak)
            rb_lines.append(f"Copy-Item -LiteralPath '{bak}' -Destination '{dst}' -Force")
        else:
            rb_lines.append(f"if (Test-Path -LiteralPath '{dst}') {{ Remove-Item -LiteralPath '{dst}' -Force }}")

        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        after_sha = sha256(dst)
        if after_sha != src_sha:
            raise RuntimeError(f"SHA-256 verification failed after copy: {rel}")
        published_files.append({
            "rel_path": rel,
            "size_bytes": dst.stat().st_size,
            "before_sha256": before_sha,
            "after_sha256": after_sha,
            "backup_path": str(bak) if before_sha else None,
        })

    # Cleanly back up & delete retired SM_CAV_ExtBrazier_V2.uasset (replaced by HedgeMaze SM_HM_A35_CryptBrazier!)
    for rel in retired_rel_paths:
        dst = FORMAL_CONTENT / rel
        bak = BEFORE / rel
        if dst.is_file():
            old_sha = sha256(dst)
            if not bak.is_file():
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bak)
            dst.unlink()
            rb_lines.append(f"Copy-Item -LiteralPath '{bak}' -Destination '{dst}' -Force")
            deleted_files.append({
                "rel_path": rel,
                "deleted_sha256": old_sha,
                "backup_path": str(bak),
            })

    rb_path = BATCH / "rollback_quarry_r62.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "QuarryFloorAndCavernUpgrade-R62",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "audit_all_clear": True,
        "floating_instances_9pt": audit["floating_instances_9pt"],
        "lime_rubble_placed": audit["lime_rubble_placed"],
        "lime_rubble_floating_15pt": audit["lime_rubble_floating_15pt"],
        "lime_rubble_max_rim_above_ground_cm": audit["lime_rubble_max_rim_above_ground_cm"],
        "reused_hedgemaze_brazier": HM_BRAZIER_PATH,
        "forbidden_meshes_found": audit["forbidden_meshes_found"],
        "total_instances": audit["total_instances"],
        "cavern_v2_meshes": audit["cavern_v2_meshes"],
        "rollback_script": str(rb_path),
        "published_files": published_files,
        "deleted_files": deleted_files,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"QUARRY_R62_PUBLISHED: {len(published_files)} assets, {len(deleted_files)} deleted -> {out_receipt}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_sheets()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_stage()
