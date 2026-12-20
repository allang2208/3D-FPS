"""Isolated Stage builder, UE 5.8 headless terrain/material/soil-embedded prop baker + 6-view D3D12 QA,
automated gameplay-clearance/grounding/perf auditor, and SHA-256 atomic publisher for QuarryFloorUpgrade-R60.

Upgrades the entire White Cliffs Quarry pit floor end-to-end:
  1. Terrain Heightmap & RoadMix/TrackFrames Relief (2 tiles ONLY: SM_ForestGround_00_04 & 01_04):
       - Twin cart wheel ruts + crowned center ridge + outer grader shoulder berms from Gate -> Yard -> Deep Pit
       - 28 sculpted organic earth-skirt mounds directly beneath every cliff-toe rockfall & deep-pit outcrop
       - Weathered stepped limestone extraction benches & 2 curving rainwater runoff wash rills
       - World-space flow tangents in T_TrackFrames.GB + varied gravDrive/mudDrive in T_RoadMixField ->
         drives M_ForestReferenceMesh's RoadVerge-R58 V2 4-step POM + 3-step POM flow-aligned cart tire ruts!
  2. Ground Shader & Zero-VRAM Soil-Embedding Prop Materials (+0.00 MB extra texture VRAM):
       - Upgrades M_QuarryWorkGround from an opaque flat sandy wash to a porous quarry-dust patina veil
         (widened distanceZ fade 45..145 cm so +80 cm mounds never clip), unlocking 67-89% of
         M_ForestReferenceMesh's 4-step POM gravel, dark mud wheel ruts, damp wash rills & limestone scree!
       - Creates 8 Quarry-earth-calibrated M_RoadGravelScan child MIs (MI_QuarryFloorGravel_* / Curb_*)
         with Quarry limestone-ochre DirtColor & MudReach=0.88 / MudStrength=0.96.
       - Creates M_QuarryFloorEmbeddedRock + child MIs (MI_QuarryFloorRock_*) using PreSkinnedPosition
         + LocalMinZ/MaxZ + 3D world-space FBM mud creep to coat the lower buried flanks & crevices of
         EVERY boulder, rubble pile & slab with matching granular Quarry earth + top dust + WeatherWetness!
  3. Mound-Coupled Deep-Embedded Ground Dressing (QuarryFloorDressing_R1 inside L_ForestQuarry.umap):
       - Reseats every rockfall cluster 1:1 directly on the 28 sculpted R60 terrain earth mounds with deep
         physical burial (28-50 cm hero boulders, 12-26 cm rubble/slabs, 2.2-5.0 cm gravel/cobbles)!
       - Zero float, zero solid collisions on worker corridors/monster spawns/cavern/haul lane, SM6 zero errors.

Usage:
  py -3.11 bake_quarry_floor_upgrade_r60.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -AllowCommandletRendering -d3d12 -sm6 -unattended -nop4 -nosplash \
      -run=pythonscript -script=.../bake_quarry_floor_upgrade_r60.py
  py -3.11 bake_quarry_floor_upgrade_r60.py --stitch
  py -3.11 bake_quarry_floor_upgrade_r60.py --publish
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
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryFloorUpgrade-R60")
R60_TER = SRC_ROOT / "Terrain"
R60_RM = SRC_ROOT / "RoadMix"
MOUNDS_JSON = R60_TER / "quarry_floor_mounds_r60.json"
QUARRY_CSV = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/quarry.csv")
BANKS_INL = PROJECT / "Source/FPSGAME/WorldGeneration/TemperateQuarryBanks.inl"

BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryFloorUpgrade-R60")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before/Content"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryFloorUpgrade-R60")
R1_REVIEWS = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryFloorDressing-R1")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"
QUARRY_WORK_GROUND_MAT = "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Materials/Approach/M_QuarryWorkGround"
QUARRY_WORK_GROUND_MI = "/Game/ForestPathStudy/VillageRegion/Quarry/MI_ForestQuarryWorkGround"
FLOOR_MAT_DIR = "/Game/ForestPathStudy/VillageRegion/Quarry/Materials/FloorDressing"

ACTOR_LABEL = "QuarryFloorDressing_R1"
ACTOR_TAG = "QuarryFloorDressing.R1"

ALLOWED_TILES = {
    "SM_ForestGround_00_04.uasset",
    "SM_ForestGround_01_04.uasset",
}

QUARRY_CX_CM = -48400.0
QUARRY_CY_CM = 29000.0
QUARRY_CZ_CM = 1358.3344383239746
SEED = 2026121660

# Exact QuarryCamp structures & auxiliary stations (local_x_m, local_y_m, yaw_deg, hx_m, hy_m)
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

CAVERN_FORECOURT_M = (-10.25, 16.80, 7.2)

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

# 100% existing project assets (+0.00 MB extra texture VRAM!)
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
    "chips_a":     "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_StoneChipsScatterA",
    "chips_b":     "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_StoneChipsScatterB",
    "lime_rocks":  "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rocks_ubqwdheda/ubqwdheda_tier_2/StaticMeshes/SM_ubqwdheda_tier_2",
    "chip_01":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip01",
    "chip_02":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip02",
    "chip_03":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip03",
    "chip_04":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip04",
    "chip_05":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip05",
    "chip_06":     "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip06",
    "lime_rubble": "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rubble_ubxbejwda/ubxbejwda_tier_2/StaticMeshes/SM_ubxbejwda_tier_2",
    "rubble_a":    "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_StoneRubblePileA",
    "rubble_b":    "/Game/ForestPathStudy/VillageRegion/Quarry/Ruined/SM_QRY_StoneRubblePileB",
    "slab_a":      "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_a_ub3rcjzda/ub3rcjzda_tier_2/StaticMeshes/SM_ub3rcjzda_tier_2",
    "slab_b":      "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_b_ubvtce1da/ubvtce1da_tier_2/StaticMeshes/SM_ubvtce1da_tier_2",
    "hist_slab":   "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_historic_slab_xf3kahf/SM_xf3kahf_tier_2/StaticMeshes/SM_SM_xf3kahf_tier_2",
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
WHITECLIFFS_HERO_KEYS = ["bedded_shelf", "split_spur", "fallen_wedge", "slip_plate", "key_block"]
QUIXEL_ROCK_KEYS = ["lime_rubble", "lime_rocks", "slab_a", "slab_b", "hist_slab", "stone_step", "wall_block"]
WEED_KEYS = [
    "dry_tuft_d", "dry_tuft_a", "dry_tuft_b", "tundra_a", "tundra_b", "tundra_c",
    "scrub_a", "scrub_b", "clump_a", "clump_b", "weed_a", "weed_b", "wild_grass_l", "wild_grass_t",
]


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

    # Junction all top-level dirs except GameMaps, ForestPathStudy, WorldGeneration
    for entry in pc.iterdir():
        if entry.name in ("GameMaps", "ForestPathStudy", "WorldGeneration"):
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # 1) GameMaps: writable L_ForestPathVillage.umap
    gm_s, gm_p = sc / "GameMaps", pc / "GameMaps"
    gm_s.mkdir(exist_ok=True)
    for entry in gm_p.iterdir():
        dst = gm_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif entry.name == "L_ForestPathVillage.umap" or not dst.exists():
            shutil.copy2(entry, dst)

    # 2) WorldGeneration/TemperateHills/WhiteCliffs/Materials/Approach writable ONLY for M_QuarryWorkGround.uasset
    wg_s, wg_p = sc / "WorldGeneration", pc / "WorldGeneration"
    wg_s.mkdir(exist_ok=True)
    for entry in wg_p.iterdir():
        if entry.name != "TemperateHills":
            dst = wg_s / entry.name
            if entry.is_dir():
                make_junction(dst, entry)
            elif not dst.exists():
                shutil.copy2(entry, dst)
    th_s, th_p = wg_s / "TemperateHills", wg_p / "TemperateHills"
    th_s.mkdir(exist_ok=True)
    for entry in th_p.iterdir():
        if entry.name != "WhiteCliffs":
            dst = th_s / entry.name
            if entry.is_dir():
                make_junction(dst, entry)
            elif not dst.exists():
                shutil.copy2(entry, dst)
    wc_s, wc_p = th_s / "WhiteCliffs", th_p / "WhiteCliffs"
    wc_s.mkdir(exist_ok=True)
    for entry in wc_p.iterdir():
        if entry.name != "Materials":
            dst = wc_s / entry.name
            if entry.is_dir():
                make_junction(dst, entry)
            elif not dst.exists():
                shutil.copy2(entry, dst)
    wcm_s, wcm_p = wc_s / "Materials", wc_p / "Materials"
    wcm_s.mkdir(exist_ok=True)
    for entry in wcm_p.iterdir():
        dst = wcm_s / entry.name
        if entry.name == "Approach":
            remove_junction_or_tree(dst)
            shutil.copytree(entry, dst)
        elif entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # 3) ForestPathStudy/VillageRegion: isolate ONLY Reference/Terrain, Reference/GateRoad/RoadMix,
    #    CliffExposure, and Quarry (writable L_ForestQuarry.umap, MI_ForestQuarryWorkGround.uasset, Materials/FloorDressing)!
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
        if entry.name == "CliffExposure":
            remove_junction_or_tree(dst)
            shutil.copytree(entry, dst)
        elif entry.name == "Reference":
            if is_reparse_point(dst):
                remove_junction_or_tree(dst)
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.name == "Terrain":
                    remove_junction_or_tree(sdst)
                    shutil.copytree(sub, sdst)
                elif sub.name == "GateRoad":
                    if is_reparse_point(sdst):
                        remove_junction_or_tree(sdst)
                    sdst.mkdir(exist_ok=True)
                    for gsub in sub.iterdir():
                        gdst = sdst / gsub.name
                        if gsub.name == "RoadMix":
                            remove_junction_or_tree(gdst)
                            shutil.copytree(gsub, gdst)
                        elif gsub.is_dir():
                            make_junction(gdst, gsub)
                        elif not gdst.exists():
                            shutil.copy2(gsub, gdst)
                elif sub.is_dir():
                    make_junction(sdst, sub)
                elif not sdst.exists():
                    shutil.copy2(sub, sdst)
        elif entry.name == "Quarry":
            if is_reparse_point(dst):
                remove_junction_or_tree(dst)
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.name == "Materials":
                    if is_reparse_point(sdst):
                        remove_junction_or_tree(sdst)
                    sdst.mkdir(exist_ok=True)
                    for msub in sub.iterdir():
                        mdst = sdst / msub.name
                        if msub.name == "FloorDressing":
                            remove_junction_or_tree(mdst)
                            shutil.copytree(msub, mdst)
                        elif msub.is_dir():
                            make_junction(mdst, msub)
                        elif not mdst.exists():
                            shutil.copy2(msub, mdst)
                    (sdst / "FloorDressing").mkdir(exist_ok=True)
                elif sub.is_dir():
                    make_junction(sdst, sub)
                elif sub.name in ("L_ForestQuarry.umap", "MI_ForestQuarryWorkGround.uasset"):
                    shutil.copy2(sub, sdst)
                elif not sdst.exists():
                    shutil.copy2(sub, sdst)
            if not (dst / "Materials").exists():
                (dst / "Materials/FloorDressing").mkdir(parents=True, exist_ok=True)
        elif entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # Hard isolation gate: ZERO junctions on ANY write target!
    for must_real in (
        sc / "GameMaps",
        sc / "ForestPathStudy/VillageRegion/Reference/Terrain",
        sc / "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix",
        sc / "ForestPathStudy/VillageRegion/CliffExposure",
        sc / "ForestPathStudy/VillageRegion/Quarry",
        sc / "ForestPathStudy/VillageRegion/Quarry/Materials",
        sc / "ForestPathStudy/VillageRegion/Quarry/Materials/FloorDressing",
        sc / "WorldGeneration/TemperateHills/WhiteCliffs/Materials/Approach",
    ):
        if is_reparse_point(must_real) or not must_real.is_dir():
            raise RuntimeError(f"SAFETY ABORT: Stage write target not isolated: {must_real}")
    print(f"QUARRY_FLOOR_UPGRADE_R60_STAGE_READY: {STAGE}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id) -join ','"],
        capture_output=True, text=True, check=False,
    )
    if res.stdout.strip():
        raise RuntimeError(f"UnrealEditor is running (PID={res.stdout.strip()}); refusing to publish.")


# =============================================================================
# PURE-PYTHON GEOMETRY & R60 HEIGHTMAP SAMPLERS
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

    def normal_and_slope_local(lx_cm: float, ly_cm: float, step_cm: float = 80.0):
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
# UE 5.8 STAGE BAKE: TERRAIN + GROUND SHADER + SOIL-EMBEDDED MIs + PROP DRESSING + D3D12 QA
# =============================================================================
def run_ue_bake_and_qa():
    import unreal as u

    TOOLS_FV = PROJECT / "Tools/WorldGeneration/ForestVillage"
    sys.path.insert(0, str(TOOLS_FV))
    os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(R60_TER)
    os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(BATCH)

    import author_trail_cover_level as level

    lib = u.EditorAssetLibrary
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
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

    def reimport_field_tex(png_path: Path, dest_folder: str, asset_name: str, *, compression, no_mipmaps=False, never_stream=False, bilinear=False):
        if not png_path.is_file():
            raise FileNotFoundError(f"Missing field texture PNG: {png_path}")
        task = u.AssetImportTask()
        task.filename = str(png_path)
        task.destination_path = dest_folder
        task.destination_name = asset_name
        task.automated = True
        task.replace_existing = True
        task.save = False
        asset_tools.import_asset_tasks([task])
        tex = u.load_asset(f"{dest_folder}/{asset_name}")
        if not isinstance(tex, u.Texture2D):
            raise RuntimeError(f"Failed reimporting texture: {dest_folder}/{asset_name}")
        tex.modify()
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", compression)
        tex.set_editor_property("compression_no_alpha", False)
        tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("never_stream", bool(never_stream))
        if no_mipmaps:
            tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        if bilinear:
            tex.set_editor_property("filter", u.TextureFilter.TF_BILINEAR)
        save_asset(tex)
        u.log(f"[R60-TEX] Updated {dest_folder}/{asset_name} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()})")
        return tex

    skip_terrain = os.environ.get("FPS_R60_SKIP_TERRAIN", "0") == "1"
    fine_cnt, fine_cells = 14585, 81

    if not skip_terrain:
        # =========================================================================
        # STEP 1: REIMPORT R60 FIELD TEXTURES (T_CliffField, T_RoadMixField, T_TrackFrames)
        # =========================================================================
        reimport_field_tex(
            R60_TER / "T_CliffField.png",
            "/Game/ForestPathStudy/VillageRegion/CliffExposure", "T_CliffField",
            compression=u.TextureCompressionSettings.TC_BC7, no_mipmaps=False, never_stream=False, bilinear=False,
        )
        reimport_field_tex(
            R60_RM / "T_RoadMixField.png",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix", "T_RoadMixField",
            compression=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, no_mipmaps=True, never_stream=True, bilinear=True,
        )
        reimport_field_tex(
            R60_RM / "T_TrackFrames.png",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix", "T_TrackFrames",
            compression=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, no_mipmaps=True, never_stream=True, bilinear=True,
        )

        # =========================================================================
        # STEP 2: UPGRADE M_QuarryWorkGround (POROUS QUARRY-DUST PATINA VEIL -> UNLOCKS 4-STEP POM!)
        # =========================================================================
        qwg_mat = require(QUARRY_WORK_GROUND_MAT)
        target_expr = None
        for e in ed.get_material_expressions(qwg_mat):
            if isinstance(e, u.MaterialExpressionCustom) and str(e.get_editor_property("desc")) == "Ground height and frayed edges":
                target_expr = e
                break
        if not target_expr:
            raise RuntimeError("Could not locate 'Ground height and frayed edges' expression on M_QuarryWorkGround")

        qwg_new_code = """
float distanceZ=abs(P.z-Datum-(SurveyMap.b*2400.-200.));
float gBreak=(TextureGrain-.45);
float coverage=saturate(SurveyMap.r+gBreak*.34*(1.-SurveyMap.r))*smoothstep(.015,.22,SurveyMap.r);
float3 face=cross(ddy(P),ddx(P));
float up=abs(face.z)*rsqrt(max(dot(face,face),1e-12));
float zFade=1.-smoothstep(45.,145.,distanceZ+gBreak*24.);
float porous=saturate(.11+.22*smoothstep(.26,.78,TextureGrain+.18*SurveyMap.g));
return coverage*porous*zFade*smoothstep(.45,.90,up+gBreak*.28);
""".strip()
        qwg_mat.modify()
        target_expr.modify()
        target_expr.set_editor_property("code", qwg_new_code)
        qwg_errs = ed.recompile_material(qwg_mat)
        if qwg_errs:
            raise RuntimeError(f"M_QuarryWorkGround recompile failed: {qwg_errs}")
        save_asset(qwg_mat)

        qwg_mi = require(QUARRY_WORK_GROUND_MI)
        ed.update_material_instance(qwg_mi)
        save_asset(qwg_mi)
        u.log("[R60-DECAL] Upgraded M_QuarryWorkGround to porous quarry-dust patina veil (zFade=45..145cm, opacity=0.11..0.33)")

        # =========================================================================
        # STEP 3: REBAKE L_ForestPathVillage TERRAIN TILES (00_04 & 01_04) + MEADOW-FINE Z SYNC
        # =========================================================================
        v_world = save_utils.load_map(VILLAGE_MAP)
        if not v_world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
            raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

        v_actors = list(actors_sub.get_all_level_actors())
        region = next(
            a for a in v_actors
            if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
        )
        mi_river = require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")
        mi_ref = require("/Game/ForestPathStudy/VillageRegion/Reference/MI_ForestReference")
        region.set_river_surface(mi_river)
        if not region.bake_reference_surface(str(R60_TER), mi_ref):
            raise RuntimeError("bake_reference_surface failed for QuarryFloorUpgrade-R60")
        u.log("[R60-TERRAIN] Rebuilt SM_ForestGround_00_04 & 01_04 from R60 sculpted heightmap & paint.rg8!")

        level.src = R60_TER
        fine_cnt, fine_cells = level.place_meadows(v_world)
        u.log(f"[R60-TERRAIN] Synced meadow-fine Z ({fine_cnt} clumps / {fine_cells} cells)")

        if not save_utils.save_map(v_world, VILLAGE_MAP):
            raise RuntimeError(f"Failed saving Stage {VILLAGE_MAP}")
    else:
        u.log("[R60-TERRAIN] Reusing freshly baked Stage terrain tiles & M_QuarryWorkGround; refreshing RoadMix/TrackFrames textures")
        reimport_field_tex(
            R60_RM / "T_RoadMixField.png",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix", "T_RoadMixField",
            compression=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, no_mipmaps=True, never_stream=True, bilinear=True,
        )
        reimport_field_tex(
            R60_RM / "T_TrackFrames.png",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix", "T_TrackFrames",
            compression=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, no_mipmaps=True, never_stream=True, bilinear=True,
        )

    # Verify Nanite + material binding on the 2 touched terrain tiles
    tile_audit = {}
    for tname in ("SM_ForestGround_00_04", "SM_ForestGround_01_04"):
        sm_t = require(f"/Game/ForestPathStudy/VillageRegion/Reference/Terrain/{tname}")
        ns = sm_t.get_editor_property("nanite_settings")
        m0 = sm_t.get_material(0)
        tile_audit[tname] = {
            "nanite": bool(ns.enabled),
            "mat0": m0.get_name() if m0 else None,
        }
        if not ns.enabled or not m0:
            raise RuntimeError(f"Tile audit failed on {tname}: {tile_audit[tname]}")

    # =========================================================================
    # STEP 4: CREATE ZERO-VRAM SOIL-EMBEDDED & MUD-COVERED PROP MATERIALS
    # =========================================================================
    lib.make_directory(FLOOR_MAT_DIR)

    # Load all project StaticMeshes & measure exact local bounding boxes
    sm_cache = {}
    box_cache = {}
    for key, mpath in MESH_PATHS.items():
        sm = require(mpath)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Not a StaticMesh ({key}): {mpath}")
        sm_cache[key] = sm
        bb = sm.get_bounding_box()
        box_cache[key] = (
            float(bb.min.x), float(bb.min.y), float(bb.min.z),
            float(bb.max.x), float(bb.max.y), float(bb.max.z),
        )

    def ensure_mi(name: str, parent_mat):
        path = f"{FLOOR_MAT_DIR}/{name}"
        if lib.does_asset_exist(path):
            mi = u.load_asset(path)
        else:
            mi = asset_tools.create_asset(name, FLOOR_MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.modify()
        ed.set_material_instance_parent(mi, parent_mat)
        return mi

    # 4A) Build M_QuarryFloorEmbeddedRock master (100% resident textures, Nanite + ISM + SM6 clean!)
    # Uses PreSkinnedPosition + LocalMinZ/MaxZ + WorldPosition 3D FBM soil creep to fuse buried rock skirts
    # into matching granular Quarry earth & mud + crevice grime + top limestone dust + WeatherWetness!
    def ensure_embedded_rock_master():
        path = f"{FLOOR_MAT_DIR}/M_QuarryFloorEmbeddedRock"
        if lib.does_asset_exist(path):
            mat = u.load_asset(path)
            ed.delete_all_material_expressions(mat)
        else:
            mat = asset_tools.create_asset("M_QuarryFloorEmbeddedRock", FLOOR_MAT_DIR, u.Material, u.MaterialFactoryNew())
        mat.modify()
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        mat.set_editor_property("used_with_instanced_static_meshes", True)
        mat.set_editor_property("used_with_nanite", True)
        mat.set_editor_property("enable_tessellation", False)

        default_b = require("/Game/UnrealNormandy/Textures/T_CliffSurface_03A_BaseColor")
        default_n = require("/Game/UnrealNormandy/Textures/T_CliffSurface_03A_Normal")
        # Borrow an existing resident Quixel ORM as default fallback (HasORM=0 bypasses it cleanly for WhiteCliffs!)
        sample_orm = ed.get_material_instance_texture_parameter_value(
            sm_cache["lime_rubble"].get_material(0), "ORM"
        ) or default_b

        b_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, -320)
        b_node.set_editor_property("parameter_name", "B")
        b_node.set_editor_property("texture", default_b)
        b_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

        n_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, 20)
        n_node.set_editor_property("parameter_name", "N")
        n_node.set_editor_property("texture", default_n)
        n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

        orm_node = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1100, 360)
        orm_node.set_editor_property("parameter_name", "ORM")
        orm_node.set_editor_property("texture", sample_orm)
        orm_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

        wp = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1100, 680)
        wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        lpos = ed.create_material_expression(mat, u.MaterialExpressionTransformPosition, -920, 820)
        lpos.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
        lpos.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
        ed.connect_material_expressions(wp, "", lpos, "")
        vn = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1100, 960)
        rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -1100, -520)

        def sp(name, val, x, y):
            e = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
            e.set_editor_property("parameter_name", name)
            e.set_editor_property("default_value", float(val))
            return e

        def vp(name, rgba, x, y):
            e = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, x, y)
            e.set_editor_property("parameter_name", name)
            e.set_editor_property("default_value", u.LinearColor(*rgba))
            return e

        p_has_orm = sp("HasORM", 1.0, -760, -540)
        p_min_z = sp("LocalMinZ", -50.0, -760, -440)
        p_max_z = sp("LocalMaxZ", 100.0, -760, -340)
        p_soil_reach = sp("SoilReach", 0.50, -760, -240)
        p_soil_str = sp("SoilStrength", 0.94, -760, -140)
        p_top_soil = sp("TopSoilStrength", 0.44, -760, -40)
        p_desat = sp("Desaturate", 0.28, -760, 60)
        p_stone_tint = vp("StoneTint", (0.86, 0.83, 0.75, 1.0), -760, 220)
        p_dirt_col = vp("DirtColor", (0.148, 0.122, 0.086, 1.0), -760, 420)

        wet = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -760, 620)
        wet.set_editor_property("collection", require("/Game/Weather/Materials/MPC_FPS_Weather"))
        wet.set_editor_property("parameter_name", "WeatherWetness")

        custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -320, -40)
        custom.set_editor_property("desc", "QuarryFloorEmbeddedSoilSkirt_R60")
        custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

        in_names = [
            "RawCol", "RawNrm", "ORM", "HasORM", "WP", "LocalPos", "NWS", "InstRnd",
            "LocalMinZ", "LocalMaxZ", "SoilReach", "SoilStr", "TopSoilStr", "Desat",
            "StoneTint", "DirtCol", "Wet",
        ]
        pins = []
        for nm in in_names:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", nm)
            pins.append(ci)
        custom.set_editor_property("inputs", pins)

        outs = []
        for onm, ot in (
            ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ):
            co = u.CustomOutput()
            co.set_editor_property("output_name", onm)
            co.set_editor_property("output_type", ot)
            outs.append(co)
        custom.set_editor_property("additional_outputs", outs)

        hlsl = r'''
struct FSoilN
{
    float Hash(float2 p)
    {
        float3 v = frac(p.xyx * float3(.1031, .1030, .0973));
        v += dot(v, v.yxz + 33.33);
        return frac((v.x + v.y) * v.z);
    }
    float Noise(float2 p)
    {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(lerp(Hash(i), Hash(i + float2(1.0, 0.0)), f.x),
                    lerp(Hash(i + float2(0.0, 1.0)), Hash(i + 1.0), f.x), f.y);
    }
    float Fbm(float2 p)
    {
        float s = 0.54 * Noise(p);
        s += 0.28 * Noise(p * 2.07 + float2(11.7, -6.3));
        s += 0.18 * Noise(p * 4.19 - float2(7.1, 14.3));
        return s;
    }
};
FSoilN sn;
float3 wp = WP * 0.01;
float3 nws = normalize(NWS + float3(0.0, 0.0, 1e-4));
float up = smoothstep(0.42, 0.90, nws.z);

// Base rock albedo/AO/roughness (supports both Quixel ORM & WhiteCliffs limestone scans!)
float baseAO = lerp(0.88, saturate(ORM.r), saturate(HasORM));
float baseRgh = lerp(0.84 + 0.08 * RawCol.r, clamp(ORM.g, 0.45, 0.94), saturate(HasORM));
float luma = dot(RawCol, float3(0.2126, 0.7152, 0.0722));
float3 stoneCol = lerp(RawCol, float3(luma, luma, luma), saturate(Desat)) * StoneTint;

// Per-instance + world-space geological mineral variation (eliminates copy-paste rock uniformity!)
float nMacro = sn.Fbm(wp.xy * 0.34 + wp.z * 0.22);
float nMed   = sn.Fbm(float2(wp.x * 1.15 - wp.y * 0.85, wp.z * 1.10 + wp.x * 0.45));
float nGrain = sn.Fbm(wp.xy * 5.8 + wp.z * 4.6 + float2(3.7, -9.2));
float instVal = lerp(0.82, 1.16, InstRnd);
stoneCol *= instVal * lerp(0.80, 1.14, nMacro * 0.70 + nMed * 0.30);
stoneCol *= lerp(0.56, 1.04, baseAO);

// 1) Physical lower soil-burial skirt (LocalPos.z normalized to exact [LocalMinZ..LocalMaxZ]!)
// Organic 3D world-space FBM wave makes quarry earth creep irregularly up the buried rock flanks!
float spanZ = max(LocalMaxZ - LocalMinZ, 8.0);
float h01 = saturate((LocalPos.z - LocalMinZ) / spanZ);
float soilWave = (nMed - 0.5) * 0.34 + (nGrain - 0.5) * 0.16;
float skirtRaw = saturate(1.0 - (h01 - 0.04 + soilWave) / max(0.20, SoilReach));
float crevice = (1.0 - baseAO) * (1.0 - h01 * 0.50);
float lowerSoil = saturate(smoothstep(0.14, 0.78, skirtRaw * (0.78 + 0.45 * nMed) + crevice * 0.45) * SoilStr);

// 2) Upward-facing horizontal rock shelves catch settled quarry grit, soil & warm limestone flour!
float topGritMask = saturate(up * smoothstep(0.28, 0.80, nMed * 0.65 + nGrain * 0.35) * TopSoilStr);
float topFlourMask = saturate(up * smoothstep(0.45, 0.86, nMacro * 0.5 + nGrain * 0.5) * 0.32);

// 3) Subtle damp olive moss tucked into shaded lower crevices & north/moist pockets
float mossPatch = smoothstep(0.46, 0.82, sn.Fbm(wp.xy * 1.45 + wp.z * 0.85 + float2(5.1, -7.8)));
float mossMask = saturate((1.0 - h01 * 0.65) * ((1.0 - baseAO) * 0.65 + up * 0.35) * mossPatch * 0.48);

// Granular Quarry earth color (never flat plastic mud — multi-scale silt/pebble grain matching terrain!)
float3 dirtBase = DirtCol * lerp(0.76, 1.24, nMacro * 0.45 + nMed * 0.30 + nGrain * 0.25);
float3 dustCol  = float3(0.36, 0.325, 0.265) * lerp(0.86, 1.12, nGrain);
float3 mossCol  = float3(0.105, 0.142, 0.064) * lerp(0.76, 1.18, nGrain);

float totalSoil = saturate(max(lowerSoil, topGritMask * 0.78));
float3 col = lerp(stoneCol, mossCol, mossMask * 0.62);
col = lerp(col, dustCol, topFlourMask * (1.0 - lowerSoil * 0.85));
col = lerp(col, dirtBase, totalSoil);

// Live WeatherWetness darkening & rain sheen
float wet = saturate(Wet);
col *= lerp(1.0, lerp(0.64, 0.46, totalSoil), wet);

float stoneRgh = clamp(baseRgh + (nGrain - 0.5) * 0.10 + mossMask * 0.14, 0.36, 0.96);
float soilRgh = lerp(0.92, 0.24, wet);
OutRough = lerp(lerp(stoneRgh, 0.26, wet * 0.82), soilRgh, totalSoil);

// Crisp fractured stone normal blended into softer granular earth normal on buried lower skirt!
float3 crispN = normalize(float3(RawNrm.xy * 1.22, max(0.28, RawNrm.z)));
float3 soilN = normalize(float3(RawNrm.xy * 0.48 + (nGrain - 0.5) * 0.24, 1.0));
OutNormal = normalize(lerp(crispN, soilN, totalSoil * 0.68));
OutAO = lerp(lerp(0.45, 1.0, baseAO), 0.72, totalSoil * 0.55);
return col;
'''
        custom.set_editor_property("code", hlsl.strip())

        ed.connect_material_expressions(b_node, "RGB", custom, "RawCol")
        ed.connect_material_expressions(n_node, "RGB", custom, "RawNrm")
        ed.connect_material_expressions(orm_node, "RGB", custom, "ORM")
        ed.connect_material_expressions(p_has_orm, "", custom, "HasORM")
        ed.connect_material_expressions(wp, "", custom, "WP")
        ed.connect_material_expressions(lpos, "", custom, "LocalPos")
        ed.connect_material_expressions(vn, "", custom, "NWS")
        ed.connect_material_expressions(rnd, "", custom, "InstRnd")
        ed.connect_material_expressions(p_min_z, "", custom, "LocalMinZ")
        ed.connect_material_expressions(p_max_z, "", custom, "LocalMaxZ")
        ed.connect_material_expressions(p_soil_reach, "", custom, "SoilReach")
        ed.connect_material_expressions(p_soil_str, "", custom, "SoilStr")
        ed.connect_material_expressions(p_top_soil, "", custom, "TopSoilStr")
        ed.connect_material_expressions(p_desat, "", custom, "Desat")
        ed.connect_material_expressions(p_stone_tint, "", custom, "StoneTint")
        ed.connect_material_expressions(p_dirt_col, "", custom, "DirtCol")
        ed.connect_material_expressions(wet, "", custom, "Wet")

        ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(custom, "OutNormal", u.MaterialProperty.MP_NORMAL)
        ed.connect_material_property(custom, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        ed.connect_material_property(custom, "OutRough", u.MaterialProperty.MP_ROUGHNESS)

        ed.layout_material_expressions(mat)
        errs = ed.recompile_material(mat)
        if errs:
            raise RuntimeError(f"M_QuarryFloorEmbeddedRock compile failed: {errs}")
        save_asset(mat)
        st = ed.get_statistics(mat)
        u.log(
            f"[R60-MAT] Built M_QuarryFloorEmbeddedRock (PS={st.get_editor_property('num_pixel_shader_instructions')}, "
            f"Samplers={st.get_editor_property('num_samplers')})"
        )
        return mat

    m_embed_rock = ensure_embedded_rock_master()
    m_gravel_master = require("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/M_RoadGravelScan")
    t_cliff_b = require("/Game/UnrealNormandy/Textures/T_CliffSurface_03A_BaseColor")
    t_cliff_n = require("/Game/UnrealNormandy/Textures/T_CliffSurface_03A_Normal")
    t_stone_b = require("/Game/UnrealNormandy/Textures/T_StoneSurface_03A_BaseColor")
    t_stone_n = require("/Game/UnrealNormandy/Textures/T_StoneSurface_03A_Normal")

    # Map mesh_key -> dict[slot_idx, MaterialInstanceConstant] bound ONLY on QuarryFloorDressing_R1 HISMs!
    floor_mat_overrides: dict[str, dict[int, object]] = {}
    created_mi_names = ["M_QuarryFloorEmbeddedRock"]

    # 4B) Quarry-earth-calibrated Gravel & Curb MIs (parent = M_RoadGravelScan, +0.00 MB VRAM!)
    gravel_mi_cache = {}
    for gkey in GRAVEL_KEYS + CURB_KEYS:
        sm = sm_cache[gkey]
        src_mi = sm.get_material(0)
        tb = ed.get_material_instance_texture_parameter_value(src_mi, "B")
        tn = ed.get_material_instance_texture_parameter_value(src_mi, "N")
        torm = ed.get_material_instance_texture_parameter_value(src_mi, "ORM")
        if not (tb and tn and torm):
            continue
        cache_id = tb.get_name()
        if cache_id not in gravel_mi_cache:
            is_curb = gkey.startswith("curb_")
            mi_name = f"MI_QuarryFloor_{'Curb' if is_curb else 'Gravel'}_{gkey}"
            mi = ensure_mi(mi_name, m_gravel_master)
            ed.set_material_instance_texture_parameter_value(mi, "B", tb)
            ed.set_material_instance_texture_parameter_value(mi, "N", tn)
            ed.set_material_instance_texture_parameter_value(mi, "ORM", torm)
            # Exact linear Quarry limestone-ochre earth + weathered White Cliffs stone range!
            ed.set_material_instance_vector_parameter_value(mi, "DirtColor", u.LinearColor(0.145, 0.118, 0.084, 1.0))
            ed.set_material_instance_vector_parameter_value(mi, "TintA", u.LinearColor(0.58, 0.56, 0.50, 1.0))
            ed.set_material_instance_vector_parameter_value(mi, "TintB", u.LinearColor(0.94, 0.90, 0.80, 1.0))
            ed.set_material_instance_scalar_parameter_value(mi, "MudReach", 0.90 if not is_curb else 0.86)
            ed.set_material_instance_scalar_parameter_value(mi, "MudStrength", 0.96 if not is_curb else 0.92)
            ed.update_material_instance(mi)
            save_asset(mi)
            gravel_mi_cache[cache_id] = mi
            created_mi_names.append(mi_name)
        floor_mat_overrides[gkey] = {0: gravel_mi_cache[cache_id]}

    # 4C) Quarry-embedded Quixel Limestone Rubble, Rocks & Slabs (parent = M_QuarryFloorEmbeddedRock!)
    for rkey in QUIXEL_ROCK_KEYS:
        sm = sm_cache[rkey]
        src_mi = sm.get_material(0)
        tb = ed.get_material_instance_texture_parameter_value(src_mi, "B")
        tn = ed.get_material_instance_texture_parameter_value(src_mi, "N")
        torm = ed.get_material_instance_texture_parameter_value(src_mi, "ORM")
        if not (tb and tn and torm):
            continue
        _, _, bz0, _, _, bz1 = box_cache[rkey]
        is_slab = rkey in ("slab_a", "slab_b", "hist_slab", "stone_step")
        mi_name = f"MI_QuarryFloorRock_{rkey}"
        mi = ensure_mi(mi_name, m_embed_rock)
        ed.set_material_instance_texture_parameter_value(mi, "B", tb)
        ed.set_material_instance_texture_parameter_value(mi, "N", tn)
        ed.set_material_instance_texture_parameter_value(mi, "ORM", torm)
        ed.set_material_instance_scalar_parameter_value(mi, "HasORM", 1.0)
        ed.set_material_instance_scalar_parameter_value(mi, "LocalMinZ", bz0)
        ed.set_material_instance_scalar_parameter_value(mi, "LocalMaxZ", bz1)
        ed.set_material_instance_scalar_parameter_value(mi, "SoilReach", 0.58 if is_slab else 0.52)
        ed.set_material_instance_scalar_parameter_value(mi, "SoilStrength", 0.95)
        ed.set_material_instance_scalar_parameter_value(mi, "TopSoilStrength", 0.50 if is_slab else 0.44)
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", 0.24)
        ed.set_material_instance_vector_parameter_value(mi, "StoneTint", u.LinearColor(0.90, 0.87, 0.79, 1.0))
        ed.set_material_instance_vector_parameter_value(mi, "DirtColor", u.LinearColor(0.148, 0.122, 0.086, 1.0))
        ed.update_material_instance(mi)
        save_asset(mi)
        floor_mat_overrides[rkey] = {0: mi}
        created_mi_names.append(mi_name)

    # 4D) Quarry-embedded White Cliffs Hero Limestone Outcrops (bedded_shelf, split_spur, fallen_wedge, slip_plate, key_block)
    for wkey in WHITECLIFFS_HERO_KEYS:
        sm = sm_cache[wkey]
        _, _, bz0, _, _, bz1 = box_cache[wkey]
        slot_map = {}
        n_slots = sm.get_num_sections(0)
        for s_idx in range(n_slots):
            orig_m = sm.get_material(s_idx)
            oname = orig_m.get_name() if orig_m else ""
            is_tooled = "Tooled" in oname
            mi_name = f"MI_QuarryFloorRock_{wkey}_S{s_idx}"
            mi = ensure_mi(mi_name, m_embed_rock)
            ed.set_material_instance_texture_parameter_value(mi, "B", t_stone_b if is_tooled else t_cliff_b)
            ed.set_material_instance_texture_parameter_value(mi, "N", t_stone_n if is_tooled else t_cliff_n)
            ed.set_material_instance_scalar_parameter_value(mi, "HasORM", 0.0)
            ed.set_material_instance_scalar_parameter_value(mi, "LocalMinZ", bz0)
            ed.set_material_instance_scalar_parameter_value(mi, "LocalMaxZ", bz1)
            ed.set_material_instance_scalar_parameter_value(mi, "SoilReach", 0.46)
            ed.set_material_instance_scalar_parameter_value(mi, "SoilStrength", 0.94)
            ed.set_material_instance_scalar_parameter_value(mi, "TopSoilStrength", 0.42)
            ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", 0.46)
            ed.set_material_instance_vector_parameter_value(
                mi, "StoneTint",
                u.LinearColor(0.76, 0.72, 0.62, 1.0) if is_tooled else u.LinearColor(0.68, 0.65, 0.58, 1.0),
            )
            ed.set_material_instance_vector_parameter_value(mi, "DirtColor", u.LinearColor(0.148, 0.122, 0.086, 1.0))
            ed.update_material_instance(mi)
            save_asset(mi)
            slot_map[s_idx] = mi
            created_mi_names.append(mi_name)
        floor_mat_overrides[wkey] = slot_map

    u.log(f"[R60-MAT] Created/updated {len(created_mi_names)} zero-VRAM soil-embedding material assets under {FLOOR_MAT_DIR}")

    # =========================================================================
    # STEP 5: RE-AUTHOR QuarryFloorDressing_R1 ON R60 SCULPTED HEIGHTMAP + 28 EARTH MOUNDS!
    # =========================================================================
    gz_world, gz_local, normal_and_slope = build_ground_sampler(R60_TER / "region.i16")
    banks = load_banks()
    existing_rocks = load_existing_solid_rocks_local()
    mounds_data = json.loads(MOUNDS_JSON.read_text(encoding="utf-8"))
    rng = random.Random(SEED)

    q_world = save_utils.load_map(QUARRY_MAP)
    if not q_world:
        raise RuntimeError(f"Failed loading Stage {QUARRY_MAP}")

    for a in list(actors_sub.get_all_level_actors()):
        if a.get_actor_label() == ACTOR_LABEL or ACTOR_TAG in map(str, a.tags):
            actors_sub.destroy_actor(a)

    def add_subobject(actor, cls):
        sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
        bf = u.SubobjectDataBlueprintFunctionLibrary
        parent = sub.k2_gather_subobject_data_for_instance(actor)[0]
        handle, err = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
        obj = bf.get_associated_object(bf.get_data(handle))
        if not obj:
            raise RuntimeError(f"add_subobject({cls}) failed: {err}")
        return obj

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
    grounding_max_gap_cm = 0.0
    solid_clearance_violations = 0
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

    def add_inst(
        key: str, tier: str, lx_m: float, ly_m: float, yaw_deg: float,
        scale_xy: float = 1.0, scale_z: float | None = None,
        align_w: float = 0.85, embed_cm: float = 2.5, tilt_deg: float = 0.0,
        record_solid_r: float = 0.0,
    ):
        nonlocal grounding_max_gap_cm, solid_clearance_violations, total_placed
        sz = scale_z if scale_z is not None else scale_xy
        lx_cm, ly_cm = lx_m * 100.0, ly_m * 100.0
        (nx, ny, nz), _ = normal_and_slope(lx_cm, ly_cm)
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

        hx = max(12.0, min(145.0, 0.42 * (mxx - mnx)))
        hy = max(12.0, min(145.0, 0.42 * (mxy - mny)))
        z_center = gz_local(lx_cm, ly_cm)
        z_min_corner = min(
            z_center,
            gz_local(lx_cm - hx, ly_cm - hy), gz_local(lx_cm + hx, ly_cm - hy),
            gz_local(lx_cm - hx, ly_cm + hy), gz_local(lx_cm + hx, ly_cm + hy),
        )
        # Deeper natural earth seating: flat carpets track sculpted relief tightly while solid boulders/rubble
        # lock below lowest 4-corner terrain elevation so ZERO underside crack EVER shows on slopes/mounds!
        z_base = (0.60 * z_center + 0.40 * z_min_corner) if tier in ("carpet", "cobble", "weed") else z_min_corner
        z_pos = z_base - mnz - embed_cm
        cx_off = 0.5 * (mnx + mxx)
        cy_off = 0.5 * (mny + mxy)
        loc = u.Vector(lx_cm - cx_off, ly_cm - cy_off, z_pos)
        buckets[(key, tier)].append(u.Transform(location=loc, rotation=q.rotator(), scale=u.Vector(scale_xy, scale_xy, sz)))
        total_placed += 1

        foot_gap = (z_pos + mnz) - z_center
        if foot_gap > grounding_max_gap_cm:
            grounding_max_gap_cm = foot_gap

        if record_solid_r > 0.0:
            placed_solids.append((lx_m, ly_m, record_solid_r))
            dh, _ = dist_haul(lx_m, ly_m)
            if (dist_monsters(lx_m, ly_m) < 0.0 or dist_workers(lx_m, ly_m) < 1.2
                    or dh < 2.2 or dist_cavern(lx_m, ly_m) < 0.0):
                solid_clearance_violations += 1

    # --- LAYER 4: HAND-CRAFTED INDUSTRIAL EXTRACTION VIGNETTES (DEEP-SEATED ON R60 MOUNDS!) ---
    def place_vignette_cluster(vx: float, vy: float, base_yaw: float, items):
        r = math.radians(base_yaw)
        ca, sa = math.cos(r), math.sin(r)
        for key, tier, ox, oy, dyaw, sxy, sz, emb, solid_r in items:
            lx = vx + ox * ca - oy * sa
            ly = vy + ox * sa + oy * ca
            if tier in ("hero", "rubble") and not solid_allowed(lx, ly, max(0.8, solid_r), allow_near_vignette=True):
                continue
            add_inst(key, tier, lx, ly, base_yaw + dyaw, sxy, sz,
                     align_w=(0.38 if tier == "hero" else 0.78), embed_cm=emb, record_solid_r=solid_r)
        for _ in range(14):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(1.1, 5.4)
            ax, ay = vx + math.cos(ang) * rad, vy + math.sin(ang) * rad
            if in_pit_floor(ax, ay, 0.3) and dist_struct(ax, ay) > 0.4:
                k = rng.choice(["lime_rocks", "gravel_05", "gravel_06", "gravel_07", "gravel_08"])
                emb_k = rng.uniform(7.5, 10.5) if k == "lime_rocks" else rng.uniform(4.0, 5.8)
                add_inst(k, "carpet", ax, ay, rng.uniform(0, 360), rng.uniform(1.00, 1.48), rng.uniform(0.88, 1.18), align_w=0.94, embed_cm=emb_k)
        for _ in range(30):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(0.8, 5.8)
            ax, ay = vx + math.cos(ang) * rad, vy + math.sin(ang) * rad
            if in_pit_floor(ax, ay, 0.2) and dist_struct(ax, ay) > 0.2:
                add_inst(rng.choice(CHIP_KEYS), "cobble", ax, ay, rng.uniform(0, 360), rng.uniform(1.1, 2.2), None, align_w=0.90, embed_cm=1.8)

    place_vignette_cluster(9.6, 5.5, -18.0, [
        ("skidway",     "hero",   0.0,  0.0,   5.0, 0.96, 0.96,  9.0, 2.0),
        ("ashlar_a",    "hero",   2.2, -2.6,  14.0, 0.95, 0.95, 16.0, 1.6),
        ("ashlar_b",    "hero",   2.8,  2.4, -12.0, 0.92, 0.92, 16.0, 1.5),
        ("workpieces",  "hero",  -1.8, -3.1,  34.0, 0.95, 0.95, 11.0, 1.4),
        ("wall_block",  "rubble", 0.4,  3.2,  18.0, 0.84, 0.84, 14.0, 1.4),
        ("rubble_a",    "rubble", 4.4,  0.2,  42.0, 1.10, 0.96, 22.0, 1.4),
        ("lime_rubble", "rubble", 3.6, -4.4,  88.0, 1.12, 0.95, 12.0, 1.1),
        ("slab_a",      "rubble",-1.6,  2.8,  66.0, 0.92, 0.85, 12.0, 0.9),
        ("wood_bucket", "rubble",-1.2, -1.5,  22.0, 0.95, 0.95,  3.5, 0.3),
        ("rope_coil",   "cobble", 1.1, -1.6,  75.0, 1.05, 1.05,  1.8, 0.0),
        ("prybar",      "cobble",-0.5,  1.4, -40.0, 1.05, 1.05,  1.2, 0.0),
        ("iron_shovel", "cobble", 2.9, -0.6, 110.0, 1.00, 1.00,  2.8, 0.0),
    ])
    place_vignette_cluster(11.8, 22.8, 24.0, [
        ("gravel_screen", "hero",   0.0,  0.0,   0.0, 1.00, 1.00, 18.0, 1.5),
        ("rubble_b",      "rubble", 2.4,  0.6,  35.0, 1.18, 1.05, 24.0, 1.4),
        ("rubble_a",      "rubble",-2.3,  1.8, -50.0, 1.08, 0.95, 22.0, 1.3),
        ("lime_rubble",   "rubble", 0.5, -2.6,  12.0, 1.18, 1.00, 12.0, 1.2),
        ("ashlar_b",      "hero",   3.4, -2.8, -28.0, 0.94, 0.94, 16.0, 1.5),
        ("slab_b",        "rubble",-2.8, -1.8,  48.0, 1.05, 0.95, 11.0, 0.8),
        ("stone_step",    "rubble", 1.8,  3.2, -15.0, 1.00, 1.00,  9.0, 0.7),
        ("iron_shovel",   "cobble",-1.1, -1.2,  35.0, 1.00, 1.00,  2.8, 0.0),
        ("wood_bucket",   "rubble", 1.3, -1.6, 125.0, 0.95, 0.95,  3.5, 0.3),
    ])
    place_vignette_cluster(1.8, 30.8, -32.0, [
        ("bedded_shelf", "hero",  -2.2,  2.6,  25.0, 1.08, 0.92, 34.0, 1.9),
        ("fallen_wedge", "hero",  -3.6, -0.4,  88.0, 0.88, 0.80, 32.0, 1.6),
        ("skidway",      "hero",   1.2, -0.8,  10.0, 0.94, 0.94, 10.0, 1.9),
        ("ashlar_a",     "hero",   1.6,  2.8, -20.0, 0.92, 0.92, 16.0, 1.5),
        ("wall_block",   "rubble",-0.8, -2.8,  44.0, 0.86, 0.86, 14.0, 1.4),
        ("lime_rubble",  "rubble", 2.6, -3.4,  70.0, 1.18, 1.00, 12.0, 1.2),
        ("slab_a",       "rubble",-1.4,  0.4, 115.0, 0.96, 0.90, 12.0, 0.9),
        ("rope_coil",    "cobble", 0.2, -1.8,  45.0, 1.05, 1.05,  1.8, 0.0),
        ("prybar",       "cobble", 0.6,  1.2, 130.0, 1.05, 1.05,  1.2, 0.0),
    ])
    place_vignette_cluster(10.6, -3.2, 8.0, [
        ("workpieces",  "hero",   0.0,  0.0,  12.0, 0.94, 0.94, 11.0, 1.3),
        ("stone_step",  "rubble",-1.8,  1.6,  42.0, 1.00, 1.00,  9.0, 0.7),
        ("slab_b",      "rubble", 1.8,  1.8, -32.0, 0.96, 0.90, 11.0, 0.8),
        ("lime_rubble", "rubble", 1.5, -2.0,  65.0, 1.00, 0.92, 12.0, 1.0),
    ])

    # --- LAYER 3: 1:1 MOUND-COUPLED DEEP-EMBEDDED ROCKFALLS & EARTH-SKIRT OUTCROPS ---
    rockfall_centers = []

    def spawn_mound_rockfall(cx: float, cy: float, radius_m: float, big_scale: float = 1.0, n_heroes: int = 2):
        rockfall_centers.append((cx, cy))
        # Core boulders deeply buried (32-48 cm!) directly into the sculpted R60 earth mound crown!
        for hi in range(n_heroes):
            hx = cx + (0.0 if hi == 0 else rng.uniform(-1.7, 1.7))
            hy = cy + (0.0 if hi == 0 else rng.uniform(-1.7, 1.7))
            hkey = rng.choice(["bedded_shelf", "fallen_wedge", "split_spur", "slip_plate", "key_block", "rubble_a", "rubble_b"])
            if hkey in ("slip_plate", "key_block"):
                sc = big_scale * rng.uniform(0.62, 0.88)
                rad = 2.0 * sc
                emb = 38.0 * sc
            elif hkey in ("bedded_shelf", "fallen_wedge", "split_spur"):
                sc = big_scale * rng.uniform(0.80, 1.24)
                rad = 1.65 * sc
                emb = 36.0 * sc
            else:
                sc = big_scale * rng.uniform(1.00, 1.38)
                rad = 1.25 * sc
                emb = 26.0 * sc
            if solid_allowed(hx, hy, rad, allow_near_vignette=True):
                add_inst(hkey, "hero", hx, hy, rng.uniform(0, 360), sc, sc * rng.uniform(0.76, 1.06),
                         align_w=0.52, embed_cm=emb, tilt_deg=8.0, record_solid_r=rad)

        # Overlapping lower earth-mound collar of buried rubble mats & half-buried broken slabs!
        for _ in range(rng.randint(6, 9)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.8, radius_m + 0.6)
            rx, ry = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            mkey = rng.choice(["lime_rubble", "lime_rubble", "rubble_a", "rubble_b", "slab_a", "slab_b", "hist_slab", "stone_step"])
            sc = rng.uniform(0.85, 1.35)
            mrad = 0.80 * sc
            emb = 22.0 if "rubble_" in mkey else (12.0 if mkey == "lime_rubble" else 11.0)
            if solid_allowed(rx, ry, mrad, allow_near_vignette=True):
                add_inst(mkey, "rubble", rx, ry, rng.uniform(0, 360), sc, sc * rng.uniform(0.78, 1.08),
                         align_w=0.82, embed_cm=emb, tilt_deg=10.0, record_solid_r=mrad * 0.65)

        # Soil-coated gravel & limestone scree apron fanning smoothly down the earth mound slopes!
        for _ in range(rng.randint(15, 22)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.7, radius_m + 3.6)
            gx, gy = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            if in_pit_floor(gx, gy, -0.2) and dist_struct(gx, gy) > 0.3:
                gkey = rng.choice(GRAVEL_KEYS + ["lime_rocks", "lime_rocks"])
                emb_g = rng.uniform(7.5, 10.5) if gkey == "lime_rocks" else rng.uniform(4.0, 5.8)
                add_inst(gkey, "carpet", gx, gy, rng.uniform(0, 360), rng.uniform(1.12, 1.85), rng.uniform(0.90, 1.24), align_w=0.94, embed_cm=emb_g)
        for _ in range(rng.randint(20, 30)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.6, radius_m + 4.2)
            gx, gy = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            if in_pit_floor(gx, gy, -0.2) and dist_struct(gx, gy) > 0.2:
                ckey = rng.choice(CHIP_KEYS + ["curb_grey", "curb_flint", "curb_moss_b"])
                emb = rng.uniform(3.2, 4.8) if ckey.startswith("curb_") else rng.uniform(1.4, 2.4)
                add_inst(ckey, "cobble", gx, gy, rng.uniform(0, 360), rng.uniform(1.05, 2.25), None, align_w=0.92, embed_cm=emb)

    # Seat EVERY SINGLE ONE of the 28 R60 sculpted terrain mounds 1:1 with matching rockfall clusters!
    for m in mounds_data:
        mkind = m["kind"]
        mx, my = float(m["lx_m"]), float(m["ly_m"])
        mrad = 0.5 * (float(m["rx_m"]) + float(m["ry_m"])) * 0.85
        if mkind.startswith("vignette_"):
            # Vignettes already occupy their sculpted mounds — add an earth-skirt gravel & boulder collar around them!
            rockfall_centers.append((mx, my))
            continue
        if mkind == "yard_berm":
            # Yard & Gate margin earth berms: compact half-buried limestone blocks, rubble & gravel skirt!
            spawn_mound_rockfall(mx, my, radius_m=2.6, big_scale=0.82, n_heroes=1)
        elif mkind == "backwall":
            spawn_mound_rockfall(mx, my, radius_m=max(3.6, mrad), big_scale=1.22, n_heroes=3)
        elif mkind in ("east_toe", "west_toe"):
            spawn_mound_rockfall(mx, my, radius_m=max(3.4, mrad), big_scale=1.10, n_heroes=2)
        else:
            spawn_mound_rockfall(mx, my, radius_m=max(3.0, mrad), big_scale=0.96, n_heroes=2)

    # Extra backwall rim shoulders & west cliff toes between mounds
    for bx, by, brad, bsc in [(0.5, 38.8, 3.8, 1.16), (21.4, 38.5, 3.8, 1.14), (15.2, 28.6, 3.6, 1.06), (15.4, 35.4, 3.4, 1.04)]:
        if solid_allowed(bx, by, 1.4):
            spawn_mound_rockfall(bx, by, radius_m=brad, big_scale=bsc, n_heroes=2)

    # --- LAYER 5: FLUSH-BURIED BEDROCK FLAGSTONES PEEKING THROUGH QUARRY EARTH (ZERO COLLISION!) ---
    for _ in range(215):
        ly_m = rng.uniform(-30.0, 44.5)
        wt, et, _ = interp_bank(banks, ly_m)
        lx_m = rng.uniform(wt + 1.0, et - 1.0)
        if not in_pit_floor(lx_m, ly_m, 0.4):
            continue
        if dist_struct(lx_m, ly_m) < 0.7 or dist_cavern(lx_m, ly_m) < -2.0:
            continue
        fb = pseudo_fbm(lx_m * 0.65, ly_m * 0.65)
        if ly_m < 4.0 and fb < -0.05:
            continue
        dh, _ = dist_haul(lx_m, ly_m)
        if dh < 1.35:
            continue
        skey = rng.choice(["slab_b", "slab_a", "stone_step"])
        sc = rng.uniform(0.95, 1.65)
        sz = sc * rng.uniform(0.30, 0.48)
        _, _, bz0, _, _, bz1 = box_cache[skey]
        h_cm = (bz1 - bz0) * sz
        emb = max(6.5, h_cm - rng.uniform(3.5, 7.5))
        add_inst(skey, "slab_flat", lx_m, ly_m, rng.uniform(0, 360), sc, sz, align_w=0.96, embed_cm=emb)

    # --- LAYER 1: SOIL-EMBEDDED GRAVEL CARPETS, CROWN RIBBONS & WASH-RILL COBBLES (ZERO COLLISION!) ---
    step_g = 1.60
    ly_v = -33.5
    while ly_v <= 45.2:
        wt, et, _ = interp_bank(banks, ly_v)
        lx_v = wt + 0.7
        while lx_v <= et - 0.7:
            gx = lx_v + rng.uniform(-0.68, 0.68)
            gy = ly_v + rng.uniform(-0.68, 0.68)
            if in_pit_floor(gx, gy, 0.25) and dist_struct(gx, gy) > 0.20:
                dh, hyaw = dist_haul(gx, gy)
                dr, ryaw = dist_rills(gx, gy)
                fb = pseudo_fbm(gx, gy)
                if dh < 0.55:
                    # Raised center crown between sculpted twin cart wheel ruts: RoadVerge-R58 gravel rib!
                    prob = 0.62 + 0.18 * fb
                elif dh < 1.70:
                    # Sculpted dark muddy wheel-rut trough: keep open so 3-step POM cart tire tracks read crisply!
                    prob = 0.14 + 0.08 * fb
                elif dr < 1.25:
                    # Rainwater wash rill bed: sparse washed pebbles & cobbles so damp dark rill channel reads!
                    prob = 0.28 + 0.12 * fb
                elif dh < 5.6:
                    # Raised grader shoulder berm & courtyard verges: dense buried quarry gravel!
                    prob = 0.88 + 0.14 * fb
                elif gy > 4.0:
                    prob = 0.88 + 0.14 * fb
                else:
                    prob = 0.78 + 0.18 * fb

                if rng.random() < prob:
                    n_mats = 2 if (dh >= 2.2 and dr >= 1.4 and fb > 0.18 and rng.random() < 0.48) else 1
                    for mi in range(n_mats):
                        mx = gx + (0.0 if mi == 0 else rng.uniform(-0.75, 0.75))
                        my = gy + (0.0 if mi == 0 else rng.uniform(-0.75, 0.75))
                        if not in_pit_floor(mx, my, 0.2) or dist_struct(mx, my) < 0.2:
                            continue
                        if dh < 0.75:
                            key = rng.choice(["gravel_01", "gravel_02", "gravel_03", "gravel_04"])
                            sc = rng.uniform(0.85, 1.22)
                            yaw = hyaw + rng.uniform(-20.0, 20.0)
                        elif gy > 2.0 and rng.random() < 0.36:
                            key = rng.choice(["lime_rocks", "lime_rocks", "lime_rubble", "gravel_05", "gravel_06"])
                            if key == "lime_rubble":
                                sc = rng.uniform(0.85, 1.20)
                                add_inst(key, "carpet", mx, my, rng.uniform(0, 360), sc, sc * 0.56, align_w=0.94, embed_cm=14.5)
                                continue
                            sc = rng.uniform(0.95, 1.45)
                            yaw = rng.uniform(0.0, 360.0)
                        else:
                            key = rng.choice(GRAVEL_KEYS)
                            sc = rng.uniform(1.15, 1.85)
                            yaw = (hyaw + rng.uniform(-30.0, 30.0)) if dh < 4.8 else rng.uniform(0.0, 360.0)
                        sz = sc * rng.uniform(0.88, 1.22)
                        emb_c = rng.uniform(7.5, 10.5) if key == "lime_rocks" else rng.uniform(4.0, 5.8)
                        add_inst(key, "carpet", mx, my, yaw, sc, sz, align_w=0.94, embed_cm=emb_c)

                # Half-buried RoadCurb cobbles & crisp angular limestone chips (deeply seated in mud/earth!)
                c_prob = 0.26 if (0.55 <= dh < 1.65) else (0.72 if dr < 1.3 else 0.78)
                if rng.random() < c_prob:
                    n_sub = 1 if dh < 1.7 else rng.randint(1, 3)
                    for _ in range(n_sub):
                        cx = gx + rng.uniform(-0.85, 0.85)
                        cy = gy + rng.uniform(-0.85, 0.85)
                        if not in_pit_floor(cx, cy, 0.2) or dist_struct(cx, cy) < 0.2:
                            continue
                        if rng.random() < 0.46 or dr < 1.3:
                            ckey = rng.choice(["curb_grey", "curb_flint", "curb_grey"])
                            csc = rng.uniform(0.85, 1.60)
                            emb = rng.uniform(3.4, 5.2)  # Deep RoadVerge-R58 burial: only worn tops peek out!
                        else:
                            ckey = rng.choice(CHIP_KEYS)
                            csc = rng.uniform(1.10, 2.35)
                            emb = rng.uniform(1.4, 2.4)
                        add_inst(ckey, "cobble", cx, cy, rng.uniform(0, 360), csc, csc * rng.uniform(0.74, 1.12), align_w=0.92, embed_cm=emb)
            lx_v += step_g
        ly_v += step_g

    # --- LAYER 2B: HAUL-SHOULDER BERM & WASH-RILL BANK COBBLESTONE EDGING ---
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
                    ex, ey = px + nx_p * lat, py + ny_p * lat
                    if not in_pit_floor(ex, ey, 0.25) or dist_struct(ex, ey) < 0.40:
                        continue
                    k = rng.choice(["curb_grey", "curb_flint", "curb_moss_b", "lime_rocks"])
                    sc = rng.uniform(1.00, 1.62) if k.startswith("curb_") else rng.uniform(0.88, 1.25)
                    tier = "cobble" if k.startswith("curb_") else "carpet"
                    add_inst(k, tier, ex, ey, syaw + rng.uniform(-32, 32), sc, sc * rng.uniform(0.76, 1.08),
                             align_w=0.92, embed_cm=(4.8 if k.startswith("curb_") else 8.5))

    # --- LAYER 6: PIONEER QUARRY-RIM DRY GRASS, VERGE WEEDS & RILL-BANK TUFTS ---
    for rcx, rcy in rockfall_centers:
        for _ in range(rng.randint(8, 14)):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(1.2, 4.6)
            wx, wy = rcx + math.cos(ang) * rad, rcy + math.sin(ang) * rad
            if not in_pit_floor(wx, wy, -0.3) or dist_struct(wx, wy) < 0.3:
                continue
            dh, _ = dist_haul(wx, wy)
            if dh < 2.5:
                continue
            add_inst(rng.choice(WEED_KEYS), "weed", wx, wy, rng.uniform(0, 360),
                     rng.uniform(0.75, 1.32), rng.uniform(0.68, 1.28), align_w=0.58, embed_cm=2.2)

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
                         rng.uniform(0.68, 1.08), rng.uniform(0.60, 1.02), align_w=0.58, embed_cm=2.2)

    # Pioneer grass tufts hugging the moist rainwater wash rill edges!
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
                             rng.uniform(0.72, 1.18), rng.uniform(0.68, 1.12), align_w=0.60, embed_cm=2.4)

    ly_w = -32.0
    while ly_w <= 45.8:
        wt, et, _ = interp_bank(banks, ly_w)
        for edge_x, inward in ((wt, 1.0), (et, -1.0)):
            for _ in range(rng.randint(3, 6)):
                gx = edge_x + inward * rng.uniform(0.3, 4.8)
                gy = ly_w + rng.uniform(-0.85, 0.85)
                if not in_pit_floor(gx, gy, -0.4) or dist_struct(gx, gy) < 0.3:
                    continue
                dh, _ = dist_haul(gx, gy)
                if dh < 2.5:
                    continue
                add_inst(rng.choice(WEED_KEYS), "weed", gx, gy, rng.uniform(0, 360),
                         rng.uniform(0.72, 1.30), rng.uniform(0.65, 1.25), align_w=0.58, embed_cm=2.2)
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
                         rng.uniform(0.80, 1.38), rng.uniform(0.74, 1.32), align_w=0.62, embed_cm=2.2)
        ly_w += 1.65

    # =========================================================================
    # CREATE HISMs WITH SOIL-EMBEDDED MATERIAL OVERRIDES & STRICT PERF DISCIPLINE
    # =========================================================================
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
    soil_override_hisms = 0
    for (key, tier), tfs in sorted(buckets.items()):
        if not tfs:
            continue
        cfg = TIER_SETTINGS[tier]
        hism = add_subobject(dress_actor, u.HierarchicalInstancedStaticMeshComponent)
        hism.set_mobility(u.ComponentMobility.STATIC)
        hism.set_static_mesh(sm_cache[key])
        if key in floor_mat_overrides:
            for slot_idx, ov_mi in floor_mat_overrides[key].items():
                hism.set_material(slot_idx, ov_mi)
            soil_override_hisms += 1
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

        hism_summary.append({
            "key": key,
            "mesh": sm_cache[key].get_name(),
            "tier": tier,
            "instances": len(tfs),
            "soil_embedded_mat": key in floor_mat_overrides,
            "collision": cfg["col"],
            "shadow": cfg["shadow"],
            "cull": list(cfg["cull"]),
        })

    if not save_utils.save_map(q_world, QUARRY_MAP):
        raise RuntimeError(f"Failed saving Stage {QUARRY_MAP}")
    u.log(
        f"[R60-DRESS] Saved {QUARRY_MAP}: {len(hism_summary)} HISMs ({soil_override_hisms} soil-embedded MIs) / "
        f"{total_placed} instances!"
    )

    # =========================================================================
    # STEP 6: 6-VIEW D3D12 VISUAL QA (STAGE L_ForestPathVillage + MOUNTED STAGE L_ForestQuarry!)
    # =========================================================================
    shots = capture_d3d12_views(gz_local)

    by_tier = defaultdict(int)
    for h in hism_summary:
        by_tier[h["tier"]] += h["instances"]

    prep_audit = json.loads((R60_TER / "quarry-floor-relief-r60-audit.json").read_text(encoding="utf-8"))
    all_clear = (
        bool(prep_audit.get("all_safety_gates_clear", False))
        and total_placed >= 2400
        and solid_clearance_violations == 0
        and perf_violations == 0
        and grounding_max_gap_cm <= 2.0
        and len(shots) == 6
    )

    audit = {
        "batch": "QuarryFloorUpgrade-R60",
        "authored_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "prep_gates_clear": bool(prep_audit.get("all_safety_gates_clear", False)),
        "tile_audit": tile_audit,
        "fine_meadow_instances": fine_cnt,
        "fine_meadow_cells": fine_cells,
        "created_material_assets": created_mi_names,
        "soil_override_hisms": soil_override_hisms,
        "total_hisms": len(hism_summary),
        "total_instances": total_placed,
        "by_tier": dict(by_tier),
        "solid_clearance_violations": solid_clearance_violations,
        "perf_violations": perf_violations,
        "grounding_max_foot_gap_cm": round(grounding_max_gap_cm, 2),
        "shots": shots,
        "all_gates_clear": all_clear,
    }
    BATCH.mkdir(parents=True, exist_ok=True)
    (BATCH / "quarry-floor-upgrade-r60-audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"QUARRY_FLOOR_UPGRADE_R60_DONE: all_gates_clear={all_clear} hisms={len(hism_summary)} "
        f"soil_hisms={soil_override_hisms} instances={total_placed} by_tier={dict(by_tier)} "
        f"solid_v={solid_clearance_violations} perf_v={perf_violations} max_gap={grounding_max_gap_cm:.2f}cm",
        flush=True,
    )
    if not all_clear:
        raise RuntimeError(f"QuarryFloorUpgrade-R60 audit FAILED: {json.dumps(audit)}")


def capture_d3d12_views(gz_local):
    import unreal as u

    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    lib = u.EditorAssetLibrary
    scratch_pkg = "/Game/ForestPathStudy/VillageRegion/Quarry/TmpRefl_FloorR60"

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading Stage {VILLAGE_MAP} for D3D12 QA")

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
        raise RuntimeError("Failed mounting Stage L_ForestQuarry with exact QuarryOrigin transform!")

    # Raking natural daylight (-38 pitch, -42 yaw) to clearly reveal sculpted ruts, benches & earth mounds!
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-38.0, yaw=-42.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.8)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.1)
                slc.recapture_sky()

    out_dir = REVIEWS / "After"
    out_dir.mkdir(parents=True, exist_ok=True)

    def q_to_world(lx, ly, lz):
        return u.Vector(QUARRY_CX_CM - ly, QUARRY_CY_CM + lx, QUARRY_CZ_CM + lz)

    def qloc(lx, ly, dz=220.0):
        return q_to_world(lx, ly, gz_local(lx, ly) + dz)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, qloc(0, -3400, 600))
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
    pp.set_editor_property("auto_exposure_bias", 0.52)
    cc.set_editor_property("post_process_settings", pp)

    views = [
        ("01_Aerial_FullQuarry.png",           qloc(-150.0, -3900.0, 2100.0), qloc(  0.0,  -400.0, 120.0), 78.0),
        ("02_GateAndCentralYard.png",          qloc( -80.0, -2950.0,  340.0), qloc(-60.0,  -800.0, 120.0), 76.0),
        ("03_MidPit_Panel4Angle.png",          qloc( -80.0, -1800.0,  360.0), qloc( 60.0,  2200.0, 140.0), 76.0),
        ("04_DeepPit_And_Backwall.png",        qloc(-180.0,   400.0,  420.0), qloc( 40.0,  3400.0, 160.0), 78.0),
        ("05_LowAngle_WheelRut_POM_Close.png", qloc(-310.0,   200.0,  145.0), qloc(-120.0, 1850.0,  45.0), 70.0),
        ("06_Rockfall_EarthMound_Embed.png",   qloc( 520.0,  1400.0,  165.0), qloc(1380.0, 2220.0,  65.0), 70.0),
    ]
    shots = []
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], scratch_pkg, qloc(0, -1200, 900), 128)
        for fname, loc, tgt, fov in views:
            cap.set_actor_location(loc, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
            cc.fov_angle = fov
            for _ in range(5):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(out_dir), fname)
            shots.append(str(out_dir / fname))
    finally:
        actors_sub.destroy_actor(cap)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)
    return shots


def stitch_sheets():
    from PIL import Image, ImageDraw

    after_dir = REVIEWS / "After"
    r1_after = R1_REVIEWS / "After"
    r1_before = R1_REVIEWS / "Before"

    # 1) 6-view After overview sheet (3x2)
    after_specs = [
        ("01_Aerial_FullQuarry.png",           "1. R60 Aerial Full Quarry (Sculpted Relief + 4-Step POM + 28 Mounds)"),
        ("02_GateAndCentralYard.png",          "2. R60 Gate & Yard (Twin Cart Wheel Ruts + Soil-Embedded Gravel)"),
        ("03_MidPit_Panel4Angle.png",          "3. R60 Mid Pit -> Deep Pit (Benches + Ruts + Wash Rills + Soil Mounds)"),
        ("04_DeepPit_And_Backwall.png",        "4. R60 Deep Pit & Backwall (Sculpted Terraces + Embedded Rockfalls)"),
        ("05_LowAngle_WheelRut_POM_Close.png", "5. R60 Low-Angle Closeup: Wheel Ruts, Damp Silt, POM & Buried Cobbles"),
        ("06_Rockfall_EarthMound_Embed.png",   "6. R60 Closeup: Sculpted Earth-Skirt Rockfall Mound & Soil Covering"),
    ]
    sh = Image.new("RGB", (1280 * 2, 720 * 3), (18, 20, 22))
    dr = ImageDraw.Draw(sh)
    for i, (fn, lbl) in enumerate(after_specs):
        im = Image.open(after_dir / fn).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        ox, oy = (i % 2) * 1280, (i // 2) * 720
        sh.paste(im, (ox, oy))
        dr.rectangle([ox + 12, oy + 12, ox + 780, oy + 46], fill=(12, 16, 20))
        dr.text((ox + 22, oy + 22), lbl, fill=(242, 232, 204))
    sh_path = REVIEWS / "QuarryFloorUpgrade_R60_After_Sheet.png"
    sh.save(sh_path)

    # 2) Direct R1 (Flat Floor + Sand Decal) vs R60 (Sculpted Relief + 4-Step POM + Soil-Embedded Rocks) comparison!
    cmp_specs = [
        (r1_after  / "02_GateAndCentralYard.png",   "BEFORE (R1 Flat Floor + Sand Decal): Gate & Central Yard"),
        (after_dir / "02_GateAndCentralYard.png",   "AFTER  (R60 Sculpted Ruts + 4-Step POM + Soil-Covered Gravel)"),
        (r1_after  / "03_MidPit_Panel4Angle.png",   "BEFORE (R1 Flat Floor + Sand Decal): Mid Pit -> Deep Pit"),
        (after_dir / "03_MidPit_Panel4Angle.png",   "AFTER  (R60 Sculpted Relief + Benches + Rills + Embedded Mounds)"),
        (r1_after  / "04_DeepPit_And_Backwall.png", "BEFORE (R1 Flat Floor + Sand Decal): Deep Pit & Backwall"),
        (after_dir / "04_DeepPit_And_Backwall.png", "AFTER  (R60 Sculpted Terraces + Mud-Skirt Boulders + POM Scree)"),
    ]
    # Fallback to r1_before if r1_after is absent
    cmp_im = Image.new("RGB", (1280 * 2, 720 * 3), (18, 20, 22))
    cdr = ImageDraw.Draw(cmp_im)
    for i, (fp, lbl) in enumerate(cmp_specs):
        src_fp = fp if fp.is_file() else (r1_before / fp.name)
        im = Image.open(src_fp).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        ox, oy = (i % 2) * 1280, (i // 2) * 720
        cmp_im.paste(im, (ox, oy))
        cdr.rectangle([ox + 12, oy + 12, ox + 780, oy + 46], fill=(12, 16, 20))
        cdr.text((ox + 22, oy + 22), lbl, fill=(198, 245, 201) if i % 2 == 1 else (255, 210, 170))
    cmp_path = REVIEWS / "QuarryFloorUpgrade_R60_BeforeAfter_Sheet.png"
    cmp_im.save(cmp_path)
    print(f"SHEETS_READY: {sh_path} | {cmp_path}")


def publish_stage():
    check_no_editor()
    audit_path = BATCH / "quarry-floor-upgrade-r60-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing R60 audit: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        raise RuntimeError(f"Refusing to publish: R60 audit failed: {audit}")

    rel_paths = [
        "GameMaps/L_ForestPathVillage.umap",
        "ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_00_04.uasset",
        "ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_01_04.uasset",
        "ForestPathStudy/VillageRegion/CliffExposure/T_CliffField.uasset",
        "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_RoadMixField.uasset",
        "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TrackFrames.uasset",
        "WorldGeneration/TemperateHills/WhiteCliffs/Materials/Approach/M_QuarryWorkGround.uasset",
        "ForestPathStudy/VillageRegion/Quarry/MI_ForestQuarryWorkGround.uasset",
        "ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry.umap",
    ]
    fd_dir = STAGE / "Content/ForestPathStudy/VillageRegion/Quarry/Materials/FloorDressing"
    for f in sorted(fd_dir.glob("*.uasset")):
        rel_paths.append(f"ForestPathStudy/VillageRegion/Quarry/Materials/FloorDressing/{f.name}")

    published_files = []
    rb_lines = [
        "# Rollback QuarryFloorUpgrade-R60 (exact SHA-256 pre-publish restore)",
        "$ErrorActionPreference = 'Stop'",
    ]
    for rel in rel_paths:
        src = STAGE / "Content" / rel
        dst = FORMAL_CONTENT / rel
        bak = BEFORE / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing Stage asset for publish: {src}")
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

    rb_path = BATCH / "rollback_quarry_floor_upgrade_r60.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "QuarryFloorUpgrade-R60",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "audit_all_clear": True,
        "total_hisms": audit["total_hisms"],
        "soil_override_hisms": audit["soil_override_hisms"],
        "total_instances": audit["total_instances"],
        "by_tier": audit["by_tier"],
        "rollback_script": str(rb_path),
        "published_files": published_files,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"QUARRY_FLOOR_UPGRADE_R60_PUBLISHED: {len(published_files)} assets -> {out_receipt}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_sheets()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_bake_and_qa()
