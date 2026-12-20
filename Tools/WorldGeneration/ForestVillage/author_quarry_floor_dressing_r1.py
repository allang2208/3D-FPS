"""Isolated Stage builder, UE 5.8 headless 6-layer Quarry Floor Ground-Dressing author + D3D12 visual QA,
automated gameplay-clearance/grounding/perf auditor, and SHA-256 atomic publisher for QuarryFloorDressing-R1.

Reuses 100% existing project assets (+0.00 MB extra VRAM):
  - RoadVerge-R58 semi-buried gravel clusters (SM_RoadGravelCluster_01..08), cobbles (SM_RoadCurb_*) & dry verge weeds
  - White Cliffs Quarry fractured limestone outcrops, rockfalls, ledges & chips (SM_QuarryBeddedShelf/FallenWedge/SplitSpur/Chip01..06)
  - QuarryCamp limestone rubble mats, split slabs, ashlar stacks, workpieces, gravel screen, timber skidway & hand tools

Authors ONE dedicated, cleanly tagged static actor `QuarryFloorDressing_R1` inside
`/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry` (100% non-destructive to `QuarryCamp_Compound`
dual-state switching, `White Cliffs working quarry`, and `QuarryCavern_Entrance`).

Usage:
  py -3.11 author_quarry_floor_dressing_r1.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -AllowCommandletRendering -d3d12 -sm6 -unattended -nop4 -nosplash \
      -run=pythonscript -script=.../author_quarry_floor_dressing_r1.py
  py -3.11 author_quarry_floor_dressing_r1.py --stitch
  py -3.11 author_quarry_floor_dressing_r1.py --publish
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
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryFloorDressing-R1")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before/Content"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryFloorDressing-R1")
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryLakeSlope-R59/Terrain/region.i16")
QUARRY_CSV = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/quarry.csv")
BANKS_INL = PROJECT / "Source/FPSGAME/WorldGeneration/TemperateQuarryBanks.inl"

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"
ACTOR_LABEL = "QuarryFloorDressing_R1"
ACTOR_TAG = "QuarryFloorDressing.R1"

QUARRY_CX_CM = -48400.0
QUARRY_CY_CM = 29000.0
QUARRY_CZ_CM = 1358.3344383239746
SEED = 2026121691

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

# Exact 7 Ruined Quarry Monster Spawns (local_x_m, local_y_m, solid_clear_r_m)
MONSTER_SPAWNS_M = [
    ("Spawn_Witch_0",     -3.20, -15.80, 5.2),
    ("Spawn_Witch_1",      1.80, -10.80, 5.2),
    ("Spawn_Dog_0",       -2.80, -22.20, 5.2),
    ("Spawn_Dog_1",        2.60, -22.20, 5.2),
    ("Spawn_Dog_2",       -5.60,  -8.20, 5.2),
    ("Spawn_Dog_3",        1.40,  -5.60, 5.2),
    ("Spawn_HandBrain_0", -1.40, -12.20, 5.8),
]

# Cavern Entrance Forecourt (world (-500.8, 279.75) -> local (-10.25, +16.80))
CAVERN_FORECOURT_M = (-10.25, 16.80, 7.2)

# Wagon staging bay & worker walk corridors (local XY polylines in metres)
WORKER_CORRIDORS_M = [
    [(1.4, -19.6), (0.0, -26.0), (0.0, -35.0)],                      # Wagon exit through gate
    [(1.4, -19.6), (-0.8, -19.2), (-1.8, -16.8), (-3.2, -13.6)],     # Carrier dock <-> workshop
    [(2.2, -12.6), (-1.2, -12.6), (-2.6, -11.15), (-3.44, -10.96)],  # Shelter <-> chisel station
    [(-1.2, -12.6), (-2.2, -7.4), (-3.8, -6.8), (-7.4, -6.0), (-10.8, -4.9), (-11.16, -3.11)],  # Miner -> seam
    [(-10.8, -4.9), (-7.0, -4.2), (-6.4, -0.4), (-6.4, 1.6)],        # Miner -> pit drop
    [(-2.4, -9.6), (-3.6, -7.4), (-6.8, -7.2)],                      # Stonemason haul
    [(5.5, -12.2), (2.2, -12.6)],                                    # Shelter doorway apron
]

# Main curving quarry haul track (entrance -> central yard -> cavern fork + upper deep pit ramp)
HAUL_TRACK_MAIN_M = [
    (0.0, -35.5), (0.0, -29.0), (0.0, -25.8), (0.6, -21.0), (0.2, -16.0),
    (-0.8, -11.0), (-2.2, -5.5), (-3.2, 0.5), (-3.2, 6.5), (-3.8, 12.5),
    (-1.2, 18.5), (2.4, 24.5), (6.2, 30.5), (9.8, 36.5), (12.2, 42.0),
]
HAUL_TRACK_CAVERN_M = [
    (-3.2, 6.5), (-5.0, 10.5), (-7.2, 13.8), (-9.8, 16.5),
]

# Project asset catalog (100% existing assets, +0.00 MB VRAM)
MESH_PATHS = {
    # Layer 1: RoadVerge-R58 semi-buried gravel carpets (8 variants)
    "gravel_01": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_01",
    "gravel_02": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_02",
    "gravel_03": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_03",
    "gravel_04": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_04",
    "gravel_05": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_05",
    "gravel_06": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_06",
    "gravel_07": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_stones_mix/Meshes/SM_RoadGravelCluster_07",
    "gravel_08": "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_stones_mix/Meshes/SM_RoadGravelCluster_08",
    # Layer 1b/2: Curb cobbles & limestone pebble/chip mats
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
    # Layer 3/5: Limestone rubble aprons, slabs, cut blocks & cliff-toe rockfalls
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
    # Layer 4: Industrial extraction vignettes
    "ashlar_a":     "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_AshlarStackA",
    "ashlar_b":     "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_AshlarStackB",
    "workpieces":   "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_CarvedWorkpieces",
    "skidway":      "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_TimberSkidway",
    "gravel_screen": "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_GravelScreen",
    "rope_coil":    "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_rope_coil_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
    "wood_bucket":  "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2",
    "iron_shovel":  "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2",
    "prybar":       "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_prybar_xh2kcdc/SM_xh2kcdc_tier_2/StaticMeshes/SM_SM_xh2kcdc_tier_2",
    # Layer 6: Pioneer dry grasses, verge weeds & rocky-bank scrub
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
CHIP_KEYS = [f"chip_0{i}" for i in range(1, 7)]
WEED_KEYS = ["dry_tuft_d", "dry_tuft_a", "dry_tuft_b", "tundra_a", "tundra_b", "tundra_c", "scrub_a", "scrub_b", "clump_a", "clump_b", "weed_a", "weed_b", "wild_grass_l", "wild_grass_t"]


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
        elif entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    q_dir = sc / "ForestPathStudy/VillageRegion/Quarry"
    if is_reparse_point(q_dir) or not (q_dir / "L_ForestQuarry.umap").is_file():
        raise RuntimeError(f"SAFETY ABORT: Stage Quarry dir not properly isolated: {q_dir}")
    print(f"QUARRY_FLOOR_DRESSING_R1_STAGE_READY: {STAGE}")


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
# GEOMETRY & TERRAIN HELPERS (Pure Python — works inside UE embedded Python!)
# =============================================================================
def load_banks():
    rows = [
        list(map(float, line.strip().strip("{},").split(",")))
        for line in BANKS_INL.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("{")
    ]
    return [[v * 0.01 for v in r] for r in rows]  # metres: [ly, wtoe, etoe, wlift, elift, lane, flz]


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


def build_ground_sampler():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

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
    """Returns (min_distance_m, tangent_yaw_deg)."""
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
    """Fast deterministic smooth 2D organic noise in [-1, 1] for geological clustering."""
    v = (
        0.50 * math.sin(x * 0.19 + y * 0.13 + 0.7) * math.cos(x * 0.11 - y * 0.21 + 1.4)
        + 0.32 * math.sin(x * 0.43 - y * 0.37 + 2.3)
        + 0.18 * math.cos(x * 0.89 + y * 0.73 - 0.9)
    )
    return max(-1.0, min(1.0, v))


def load_existing_solid_rocks_local():
    """Load existing White Cliffs solid boulders/ledges in quarry-local metres."""
    obs = []
    skip = {"SM_QuarryRuinedShed", "SM_QuarryYardDerrick", "SM_QuarryDressingBench",
            "SM_QuarrySplitBlank", "SM_VillageAbandonedTimber", "SM_QuarryWestWorkingFace", "SM_QuarryEastLifts"}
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
# UE 5.8 STAGE AUTHORING + AUTOMATED AUDIT + 6-VIEW D3D12 VISUAL QA
# =============================================================================
def run_ue_author_and_qa():
    import unreal as u

    lib = u.EditorAssetLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

    gz_world, gz_local, normal_and_slope = build_ground_sampler()
    banks = load_banks()
    existing_rocks = load_existing_solid_rocks_local()
    rng = random.Random(SEED)

    # Load all project StaticMeshes & measure exact bounding boxes
    sm_cache = {}
    box_cache = {}
    for key, mpath in MESH_PATHS.items():
        sm = u.load_asset(mpath)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Missing required project mesh ({key}): {mpath}")
        sm_cache[key] = sm
        bb = sm.get_bounding_box()
        box_cache[key] = (
            float(bb.min.x), float(bb.min.y), float(bb.min.z),
            float(bb.max.x), float(bb.max.y), float(bb.max.z),
        )

    # Open isolated Stage L_ForestQuarry.umap directly
    q_world = save_utils.load_map(QUARRY_MAP)
    if not q_world:
        raise RuntimeError(f"Failed loading {QUARRY_MAP}")

    # Idempotently remove any prior QuarryFloorDressing_R1 actor ONLY (100% preserves QuarryCamp_Compound & all others!)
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

    # Spawn clean static dressing actor at quarry-local origin (0, 0, 0)
    dress_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(0.0, 0.0, 0.0), u.Rotator(0.0, 0.0, 0.0))
    dress_actor.set_actor_label(ACTOR_LABEL)
    dress_actor.tags = [u.Name(ACTOR_TAG)]

    root_sc = dress_actor.get_editor_property("root_component")
    if root_sc is None:
        root_sc = add_subobject(dress_actor, u.SceneComponent)
    root_sc.set_mobility(u.ComponentMobility.STATIC)

    # =========================================================================
    # SPATIAL QUERY & SAFETY HELPERS
    # =========================================================================
    def dist_struct(lx_m: float, ly_m: float) -> float:
        best = 999.0
        for _, cx, cy, yaw, hx, hy in PROTECTED_STRUCTURES_M:
            d = obb_sdf_m(lx_m, ly_m, cx, cy, yaw, hx, hy)
            if d < best:
                best = d
        return best

    def dist_monsters(lx_m: float, ly_m: float) -> float:
        return min(math.hypot(lx_m - mx, ly_m - my) - mr for _, mx, my, mr in MONSTER_SPAWNS_M)

    def dist_workers(lx_m: float, ly_m: float) -> float:
        return min(dist_to_polyline(lx_m, ly_m, poly)[0] for poly in WORKER_CORRIDORS_M)

    def dist_haul(lx_m: float, ly_m: float) -> tuple[float, float]:
        d1, y1 = dist_to_polyline(lx_m, ly_m, HAUL_TRACK_MAIN_M)
        d2, y2 = dist_to_polyline(lx_m, ly_m, HAUL_TRACK_CAVERN_M)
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
        # Smooth organic backwall closure around ly=41..47
        if ly_m > 40.0:
            mid = 0.5 * (wt + et)
            hw = max(3.5, 0.5 * (et - wt) - margin_m)
            if ((lx_m - mid) / hw) ** 2 + ((ly_m - 40.0) / 6.8) ** 2 > 1.0:
                return False
        return (wt + margin_m) <= lx_m <= (et - margin_m)

    placed_solids: list[tuple[float, float, float]] = []  # (lx_m, ly_m, rad_m)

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

    # Buckets: (mesh_key, tier) -> list[u.Transform]
    # Tiers:
    #   "carpet" : flat gravel clusters / stone chips / flat limestone pebble mats (NoCollision, CastShadow=False, cull 4600-6600)
    #   "cobble" : fine chips / half-buried curb cobbles / twigs (NoCollision, CastShadow=False, cull 3400-5200)
    #   "slab_flat": flush-sunk bedrock flagstones walkable right over (NoCollision, CastShadow=False, cull 5800-8200)
    #   "weed"   : dry verge grass / rocky scrub (NoCollision, CastShadow=False, WPO disable=1400, cull 3800-5600)
    #   "rubble" : medium rubble aprons / tilted slabs / small work props (BlockAll, CastShadow=True, nav=False, cull 7200-10500)
    #   "hero"   : cliff-toe rockfalls / boulders / ashlar stacks / gravel screen / skidway (BlockAll, CastShadow=True, nav=True, cull 11000-15500)
    buckets: dict[tuple[str, str], list] = defaultdict(list)
    grounding_max_gap_cm = 0.0
    solid_clearance_violations = 0
    total_placed = 0

    def rot_from_normal_yaw(nx: float, ny: float, nz: float, yaw_deg: float, align_w: float, tilt_deg: float = 0.0):
        # Analytical unit quaternion aligning +Z -> blended terrain normal, then rotating by yaw around it
        ux = nx * align_w
        uy = ny * align_w
        uz = (1.0 - align_w) + nz * align_w
        inv = 1.0 / max(1e-6, math.sqrt(ux * ux + uy * uy + uz * uz))
        ux, uy, uz = ux * inv, uy * inv, uz * inv
        # Quat from (0,0,1) -> (ux,uy,uz): cross=(-uy, ux, 0), w=1+uz
        qx, qy, qz, qw = -uy, ux, 0.0, 1.0 + uz
        qn = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
        if qn < 1e-6:
            q_align = u.Quat(0.0, 0.0, 0.0, 1.0)
        else:
            q_align = u.Quat(qx / qn, qy / qn, qz / qn, qw / qn)
        half = 0.5 * math.radians(yaw_deg)
        sh, ch = math.sin(half), math.cos(half)
        q_yaw = u.Quat(ux * sh, uy * sh, uz * sh, ch)
        q = q_yaw * q_align
        if abs(tilt_deg) > 0.01:
            q = q * u.Rotator(roll=rng.uniform(-tilt_deg, tilt_deg), pitch=rng.uniform(-tilt_deg, tilt_deg), yaw=0.0).quaternion()
        return q

    def add_inst(
        key: str, tier: str, lx_m: float, ly_m: float, yaw_deg: float,
        scale_xy: float = 1.0, scale_z: float | None = None,
        align_w: float = 0.85, embed_cm: float = 2.0, tilt_deg: float = 0.0,
        record_solid_r: float = 0.0,
    ):
        nonlocal grounding_max_gap_cm, solid_clearance_violations, total_placed
        sz = scale_z if scale_z is not None else scale_xy
        lx_cm, ly_cm = lx_m * 100.0, ly_m * 100.0
        (nx, ny, nz), _ = normal_and_slope(lx_cm, ly_cm)
        q = rot_from_normal_yaw(nx, ny, nz, yaw_deg, align_w, tilt_deg)

        bx0, by0, bz0, bx1, by1, bz1 = box_cache[key]
        # Compute rotated AABB for exact 4-corner seating!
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
        # For flat ground carpets/chips, use center-biased seating so they never bury completely on convex bumps
        if tier in ("carpet", "cobble", "weed"):
            z_base = 0.65 * z_center + 0.35 * z_min_corner
        else:
            z_base = z_min_corner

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
            # Audit solid clearance against gameplay zones
            dh, _ = dist_haul(lx_m, ly_m)
            if (dist_monsters(lx_m, ly_m) < 0.0 or dist_workers(lx_m, ly_m) < 1.2
                    or dh < 2.2 or dist_cavern(lx_m, ly_m) < 0.0):
                solid_clearance_violations += 1

    # =========================================================================
    # LAYER 4 FIRST: HAND-CRAFTED INDUSTRIAL EXTRACTION VIGNETTES (DEEP PIT & FLANKS)
    # =========================================================================
    vignette_centers = []

    def place_vignette_cluster(name: str, vx: float, vy: float, base_yaw: float, items):
        vignette_centers.append((vx, vy))
        r = math.radians(base_yaw)
        ca, sa = math.cos(r), math.sin(r)
        for key, tier, ox, oy, dyaw, sxy, sz, emb, solid_r in items:
            lx = vx + ox * ca - oy * sa
            ly = vy + ox * sa + oy * ca
            if tier in ("hero", "rubble") and not solid_allowed(lx, ly, max(0.8, solid_r), allow_near_vignette=True):
                continue
            add_inst(key, tier, lx, ly, base_yaw + dyaw, sxy, sz,
                     align_w=(0.35 if tier == "hero" else 0.72), embed_cm=emb, record_solid_r=solid_r)
        # Surround each vignette with dense limestone chip & gravel working apron!
        for _ in range(12):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(1.2, 5.2)
            ax, ay = vx + math.cos(ang) * rad, vy + math.sin(ang) * rad
            if in_pit_floor(ax, ay, 0.3) and dist_struct(ax, ay) > 0.4:
                k = rng.choice(["chips_a", "chips_b", "lime_rocks", "gravel_05", "gravel_06", "gravel_07"])
                add_inst(k, "carpet", ax, ay, rng.uniform(0, 360), rng.uniform(0.95, 1.40), rng.uniform(0.85, 1.15), align_w=0.92, embed_cm=1.5)
        for _ in range(28):
            ang = rng.uniform(0.0, math.tau)
            rad = rng.uniform(0.8, 5.8)
            ax, ay = vx + math.cos(ang) * rad, vy + math.sin(ang) * rad
            if in_pit_floor(ax, ay, 0.2) and dist_struct(ax, ay) > 0.2:
                add_inst(rng.choice(CHIP_KEYS), "cobble", ax, ay, rng.uniform(0, 360), rng.uniform(1.1, 2.2), None, align_w=0.88, embed_cm=1.0)

    # Vignette A: East Cliff Extraction Bench (mid-pit east side, across from CliffScaffold & Cavern!)
    place_vignette_cluster("EastExtractionBench", 9.6, 5.5, -18.0, [
        ("skidway",     "hero",   0.0,  0.0,   5.0, 0.96, 0.96,  6.0, 2.0),
        ("ashlar_a",    "hero",   2.2, -2.6,  14.0, 0.95, 0.95, 12.0, 1.6),
        ("ashlar_b",    "hero",   2.8,  2.4, -12.0, 0.92, 0.92, 12.0, 1.5),
        ("workpieces",  "hero",  -1.8, -3.1,  34.0, 0.95, 0.95,  8.0, 1.4),
        ("wall_block",  "rubble", 0.4,  3.2,  18.0, 0.82, 0.82,  8.0, 1.4),
        ("rubble_a",    "rubble", 4.4,  0.2,  42.0, 1.05, 0.95, 16.0, 1.4),
        ("lime_rubble", "rubble", 3.6, -4.4,  88.0, 1.05, 0.95,  5.0, 1.1),
        ("slab_a",      "rubble",-1.6,  2.8,  66.0, 0.90, 0.85,  8.0, 0.9),
        ("wood_bucket", "rubble",-1.2, -1.5,  22.0, 0.95, 0.95,  2.5, 0.3),
        ("rope_coil",   "cobble", 1.1, -1.6,  75.0, 1.05, 1.05,  1.2, 0.0),
        ("prybar",      "cobble",-0.5,  1.4, -40.0, 1.05, 1.05,  0.8, 0.0),
        ("iron_shovel", "cobble", 2.9, -0.6, 110.0, 1.00, 1.00,  2.0, 0.0),
    ])

    # Vignette B: Deep Pit Gravel-Screening & Sorting Terrace (fills right side of Panel 3 & 4!)
    place_vignette_cluster("DeepPitScreeningTerrace", 11.8, 22.8, 24.0, [
        ("gravel_screen", "hero",   0.0,  0.0,   0.0, 1.00, 1.00, 14.0, 1.5),
        ("rubble_b",      "rubble", 2.4,  0.6,  35.0, 1.15, 1.05, 18.0, 1.4),
        ("rubble_a",      "rubble",-2.3,  1.8, -50.0, 1.05, 0.95, 16.0, 1.3),
        ("lime_rubble",   "rubble", 0.5, -2.6,  12.0, 1.15, 1.00,  5.0, 1.2),
        ("ashlar_b",      "hero",   3.4, -2.8, -28.0, 0.94, 0.94, 12.0, 1.5),
        ("slab_b",        "rubble",-2.8, -1.8,  48.0, 1.05, 0.95,  6.0, 0.8),
        ("stone_step",    "rubble", 1.8,  3.2, -15.0, 1.00, 1.00,  5.0, 0.7),
        ("iron_shovel",   "cobble",-1.1, -1.2,  35.0, 1.00, 1.00,  2.0, 0.0),
        ("wood_bucket",   "rubble", 1.3, -1.6, 125.0, 0.95, 0.95,  2.5, 0.3),
    ])

    # Vignette C: Upper Backwall Quarrying Shelf (focal anchor on upper slope of Panel 3 & 4!)
    place_vignette_cluster("UpperBackwallShelf", 1.8, 30.8, -32.0, [
        ("bedded_shelf", "hero",  -2.2,  2.6,  25.0, 1.05, 0.90, 22.0, 1.9),
        ("fallen_wedge", "hero",  -3.6, -0.4,  88.0, 0.85, 0.78, 22.0, 1.6),
        ("skidway",      "hero",   1.2, -0.8,  10.0, 0.94, 0.94,  8.0, 1.9),
        ("ashlar_a",     "hero",   1.6,  2.8, -20.0, 0.92, 0.92, 12.0, 1.5),
        ("wall_block",   "rubble",-0.8, -2.8,  44.0, 0.85, 0.85,  8.0, 1.4),
        ("lime_rubble",  "rubble", 2.6, -3.4,  70.0, 1.15, 1.00,  5.0, 1.2),
        ("slab_a",       "rubble",-1.4,  0.4, 115.0, 0.95, 0.90,  8.0, 0.9),
        ("rope_coil",    "cobble", 0.2, -1.8,  45.0, 1.05, 1.05,  1.2, 0.0),
        ("prybar",       "cobble", 0.6,  1.2, 130.0, 1.05, 1.05,  0.8, 0.0),
    ])

    # Vignette D: South-of-Shelter Cut-Stone Yard Pocket (softens empty east wall south of Shelter!)
    place_vignette_cluster("ShelterSouthPocket", 10.6, -3.2, 8.0, [
        ("workpieces",  "hero",   0.0,  0.0,  12.0, 0.94, 0.94,  8.0, 1.3),
        ("stone_step",  "rubble",-1.8,  1.6,  42.0, 1.00, 1.00,  5.0, 0.7),
        ("slab_b",      "rubble", 1.8,  1.8, -32.0, 0.95, 0.90,  6.0, 0.8),
        ("lime_rubble", "rubble", 1.5, -2.0,  65.0, 0.95, 0.90,  5.0, 1.0),
    ])

    # =========================================================================
    # LAYER 3: STEPPED CLIFF-TOE ROCKFALL APRONS & DEEP-PIT HERO LIMESTONE OUTCROPS (V2 MASSING!)
    # =========================================================================
    rockfall_centers = []

    def spawn_rockfall_cluster(cx: float, cy: float, radius_m: float, big_scale: float = 1.0, force_hero: bool = False):
        rockfall_centers.append((cx, cy))
        # 1-3 hero limestone boulders/benches at core (sculptural silhouette!)
        n_hero = rng.randint(2, 3) if force_hero else rng.randint(1, 2)
        for hi in range(n_hero):
            hx = cx + (0.0 if hi == 0 else rng.uniform(-1.9, 1.9))
            hy = cy + (0.0 if hi == 0 else rng.uniform(-1.9, 1.9))
            hkey = rng.choice(["bedded_shelf", "fallen_wedge", "split_spur", "slip_plate", "key_block", "rubble_a", "rubble_b"])
            if hkey in ("slip_plate", "key_block"):
                sc = big_scale * rng.uniform(0.58, 0.85)
                rad = 2.1 * sc
            elif hkey in ("bedded_shelf", "fallen_wedge", "split_spur"):
                sc = big_scale * rng.uniform(0.75, 1.22)
                rad = 1.65 * sc
            else:
                sc = big_scale * rng.uniform(0.95, 1.35)
                rad = 1.25 * sc
            if solid_allowed(hx, hy, rad, allow_near_vignette=(hi > 0 or force_hero)):
                add_inst(hkey, "hero", hx, hy, rng.uniform(0, 360), sc, sc * rng.uniform(0.72, 1.05),
                         align_w=0.45, embed_cm=24.0 * sc, tilt_deg=7.0, record_solid_r=rad)

        # Overlapping skirt of 5-8 medium limestone rubble mats & tilted broken slabs!
        for _ in range(rng.randint(5, 8)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.8, radius_m + 0.8)
            rx, ry = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            mkey = rng.choice(["lime_rubble", "lime_rubble", "rubble_a", "rubble_b", "slab_a", "slab_b", "hist_slab", "stone_step"])
            sc = rng.uniform(0.82, 1.32)
            mrad = 0.80 * sc
            if solid_allowed(rx, ry, mrad, allow_near_vignette=True):
                add_inst(mkey, "rubble", rx, ry, rng.uniform(0, 360), sc, sc * rng.uniform(0.78, 1.08),
                         align_w=0.76, embed_cm=(14.0 if "rubble_" in mkey else 5.0), tilt_deg=9.0, record_solid_r=mrad * 0.65)

        # Continuous downhill scree fan of overlapping gravel carpets + limestone chip mats!
        for _ in range(rng.randint(14, 22)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.8, radius_m + 3.8)
            gx, gy = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            if in_pit_floor(gx, gy, -0.2) and dist_struct(gx, gy) > 0.3:
                gkey = rng.choice(GRAVEL_KEYS + ["lime_rocks", "lime_rocks", "chips_a", "chips_b"])
                add_inst(gkey, "carpet", gx, gy, rng.uniform(0, 360), rng.uniform(1.10, 1.85), rng.uniform(0.88, 1.25), align_w=0.92, embed_cm=1.6)
        for _ in range(rng.randint(20, 32)):
            ang = rng.uniform(0.0, math.tau)
            rr = rng.uniform(0.7, radius_m + 4.4)
            gx, gy = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            if in_pit_floor(gx, gy, -0.2) and dist_struct(gx, gy) > 0.2:
                ckey = rng.choice(CHIP_KEYS + ["curb_grey", "curb_flint", "curb_moss_b"])
                add_inst(ckey, "cobble", gx, gy, rng.uniform(0, 360), rng.uniform(1.05, 2.25), None, align_w=0.90, embed_cm=1.3)

    # 3A) Visible East Cliff Toe Rockfall Apron (tracks REAL visible east cliff line lx ~ +12..+18 m!)
    ly_cursor = -14.0
    while ly_cursor <= 42.5:
        wt, et, _ = interp_bank(banks, ly_cursor)
        vis_east = min(et - 1.4, 14.5 + max(0.0, (ly_cursor - 10.0) * 0.28))
        rx = vis_east - rng.uniform(0.6, 2.8)
        ry = ly_cursor + rng.uniform(-0.8, 0.8)
        if dist_struct(rx, ry) > 2.0:
            spawn_rockfall_cluster(rx, ry, radius_m=rng.uniform(3.2, 4.8), big_scale=rng.uniform(0.92, 1.25), force_hero=True)
        ly_cursor += rng.uniform(4.2, 5.8)

    # 3B) West Cliff Toe Rockfall Apron (north of CliffScaffold & framing south of Cavern mouth ly=22..42!)
    for ly_cursor in (-6.5, -1.5, 6.8, 22.8, 27.2, 32.2, 36.8, 41.2):
        wt, et, _ = interp_bank(banks, ly_cursor)
        rx = wt + rng.uniform(1.2, 3.4)
        ry = ly_cursor + rng.uniform(-0.8, 0.8)
        if dist_struct(rx, ry) > 2.0 and dist_cavern(rx, ry) > 1.0:
            spawn_rockfall_cluster(rx, ry, radius_m=rng.uniform(3.0, 4.5), big_scale=rng.uniform(0.90, 1.22), force_hero=True)

    # 3C) Sculptural South Backwall Crest Limestone Benches (breaks flat dirt skyline in Panels 3 & 4!)
    backwall_formations = [
        ( 0.5, 38.8, 4.2, 1.22),
        ( 5.4, 41.6, 4.4, 1.28),
        (11.0, 43.2, 4.4, 1.25),
        (16.8, 41.8, 4.2, 1.22),
        (21.4, 38.5, 4.0, 1.18),
        (-1.4, 34.4, 3.6, 1.08),
        ( 6.8, 35.8, 3.8, 1.12),
    ]
    for bx, by, brad, bsc in backwall_formations:
        if solid_allowed(bx, by, 1.4):
            spawn_rockfall_cluster(bx, by, radius_m=brad, big_scale=bsc, force_hero=True)

    # 3D) Natural Mid-Floor Limestone Outcrop Islands inside the vast empty deep pit (ly in [8..38])!
    mid_islands = [
        ( 4.6, 12.2, 3.5, 0.98),
        (11.8, 13.8, 3.8, 1.05),
        (-3.2, 24.0, 3.5, 0.96),
        ( 7.6, 17.8, 3.2, 0.90),
        (15.2, 28.6, 4.0, 1.12),
        ( 3.6, 20.6, 2.8, 0.82),
        ( 9.4, 28.2, 3.2, 0.92),
        (15.4, 35.4, 3.6, 1.06),
        ( 7.2,  8.6, 2.8, 0.85),
        (-6.0,  7.6, 2.6, 0.80),
        ( 6.2,  1.8, 2.8, 0.82),
    ]
    for ix, iy, irad, isc in mid_islands:
        if solid_allowed(ix, iy, 1.4):
            spawn_rockfall_cluster(ix, iy, radius_m=irad, big_scale=isc, force_hero=True)

    # =========================================================================
    # LAYER 5: FLUSH-EMBEDDED BEDROCK FLAGSTONES & CRACKED LIMESTONE VEINS (ZERO COLLISION!)
    # =========================================================================
    # Richer veins of pale cracked limestone bedrock peeking through compacted quarry dust (walk right over!)
    for _ in range(210):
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
        if dh < 1.25:
            continue
        skey = rng.choice(["hist_slab", "slab_b", "slab_a", "stone_step"])
        sc = rng.uniform(0.95, 1.65)
        sz = sc * rng.uniform(0.32, 0.50)
        _, _, bz0, _, _, bz1 = box_cache[skey]
        h_cm = (bz1 - bz0) * sz
        emb = max(4.0, h_cm - rng.uniform(5.0, 10.5))
        add_inst(skey, "slab_flat", lx_m, ly_m, rng.uniform(0, 360), sc, sz, align_w=0.95, embed_cm=emb)

    # =========================================================================
    # LAYER 1: COHESIVE OVERLAPPING ROAD-PCG GRAVEL CARPETS & SCREE RIBBONS (ZERO COLLISION!)
    # =========================================================================
    # Tighter 1.55 m organic grid with paired overlapping cluster mats -> eliminates bare sandy polka-dots
    # while preserving a clean readable haul lane!
    step_g = 1.55
    ly_v = -33.5
    while ly_v <= 45.2:
        wt, et, _ = interp_bank(banks, ly_v)
        lx_v = wt + 0.7
        while lx_v <= et - 0.7:
            gx = lx_v + rng.uniform(-0.68, 0.68)
            gy = ly_v + rng.uniform(-0.68, 0.68)
            if in_pit_floor(gx, gy, 0.25) and dist_struct(gx, gy) > 0.20:
                dh, hyaw = dist_haul(gx, gy)
                fb = pseudo_fbm(gx, gy)
                if dh < 0.55:
                    # Center crown between twin cart wheel ruts: continuous RoadVerge-R58 gravel rib!
                    prob = 0.55 + 0.20 * fb
                elif dh < 1.55:
                    # Compacted wheel ruts: worn track with light embedded pebbles
                    prob = 0.22 + 0.10 * fb
                elif dh < 5.6:
                    # Haul lane verges & central courtyard working yard: dense cohesive gravel carpets!
                    prob = 0.90 + 0.15 * fb
                elif gy > 4.0:
                    # Deep pit & upper backwall ramp: continuous layered limestone scree carpets!
                    prob = 0.92 + 0.15 * fb
                else:
                    prob = 0.82 + 0.18 * fb

                if rng.random() < prob:
                    # Place 1-2 slightly offset overlapping gravel mats per cell in dense scree zones!
                    n_mats = 2 if (dh >= 2.0 and fb > 0.15 and rng.random() < 0.55) else 1
                    for mi in range(n_mats):
                        mx = gx + (0.0 if mi == 0 else rng.uniform(-0.75, 0.75))
                        my = gy + (0.0 if mi == 0 else rng.uniform(-0.75, 0.75))
                        if not in_pit_floor(mx, my, 0.2) or dist_struct(mx, my) < 0.2:
                            continue
                        if dh < 0.75:
                            key = rng.choice(["gravel_01", "gravel_02", "gravel_03", "gravel_04"])
                            sc = rng.uniform(0.85, 1.25)
                            yaw = hyaw + rng.uniform(-20.0, 20.0)
                        elif gy > 2.0 and rng.random() < 0.38:
                            key = rng.choice(["chips_a", "chips_b", "lime_rocks", "lime_rocks", "lime_rubble"])
                            if key == "lime_rubble":
                                # Use flat semi-buried limestone rubble mat as wide scree carpet!
                                sc = rng.uniform(0.85, 1.20)
                                add_inst(key, "carpet", mx, my, rng.uniform(0, 360), sc, sc * 0.55, align_w=0.92, embed_cm=6.5)
                                continue
                            sc = rng.uniform(0.95, 1.48)
                            yaw = rng.uniform(0.0, 360.0)
                        else:
                            key = rng.choice(GRAVEL_KEYS)
                            sc = rng.uniform(1.18, 1.92)
                            yaw = (hyaw + rng.uniform(-32.0, 32.0)) if dh < 4.8 else rng.uniform(0.0, 360.0)
                        sz = sc * rng.uniform(0.88, 1.28)
                        add_inst(key, "carpet", mx, my, yaw, sc, sz, align_w=0.92, embed_cm=rng.uniform(0.8, 2.0))

                # Secondary micro-pass: crisp angular White Cliffs chips & semi-buried RoadCurb cobbles!
                c_prob = 0.30 if (0.55 <= dh < 1.55) else 0.82
                if rng.random() < c_prob:
                    n_sub = 1 if dh < 1.6 else rng.randint(1, 3)
                    for _ in range(n_sub):
                        cx = gx + rng.uniform(-0.85, 0.85)
                        cy = gy + rng.uniform(-0.85, 0.85)
                        if not in_pit_floor(cx, cy, 0.2) or dist_struct(cx, cy) < 0.2:
                            continue
                        if rng.random() < 0.44:
                            ckey = rng.choice(["curb_grey", "curb_flint", "curb_grey"])
                            csc = rng.uniform(0.85, 1.65)
                            emb = rng.uniform(1.8, 3.4)
                        else:
                            ckey = rng.choice(CHIP_KEYS)
                            csc = rng.uniform(1.10, 2.45)
                            emb = rng.uniform(0.8, 1.6)
                        add_inst(ckey, "cobble", cx, cy, rng.uniform(0, 360), csc, csc * rng.uniform(0.75, 1.15), align_w=0.90, embed_cm=emb)
            lx_v += step_g
        ly_v += step_g

    # =========================================================================
    # LAYER 2B: CURB-STONE & COBBLESTONE HAUL-SHOULDER EDGING (RoadVerge-R58 Language!)
    # =========================================================================
    for poly in (HAUL_TRACK_MAIN_M, HAUL_TRACK_CAVERN_M):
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
                    if rng.random() > 0.78:
                        continue
                    lat = side * rng.uniform(2.05, 3.85)
                    ex, ey = px + nx_p * lat, py + ny_p * lat
                    if not in_pit_floor(ex, ey, 0.25) or dist_struct(ex, ey) < 0.40:
                        continue
                    k = rng.choice(["curb_grey", "curb_flint", "curb_moss_b", "lime_rocks"])
                    sc = rng.uniform(1.00, 1.65) if k.startswith("curb_") else rng.uniform(0.85, 1.25)
                    tier = "cobble" if k.startswith("curb_") else "carpet"
                    add_inst(k, tier, ex, ey, syaw + rng.uniform(-32, 32), sc, sc * rng.uniform(0.74, 1.08),
                             align_w=0.90, embed_cm=(3.0 if k.startswith("curb_") else 1.5))

    # =========================================================================
    # LAYER 6: PIONEER QUARRY-RIM DRY GRASS, VERGE WEEDS & ROCKY SCRUB (ZERO SHADOW, WPO=1400)
    # =========================================================================
    # 6A) Rockfall & boulder crevice pioneer tufts (rich natural clusters hugging stone bases!)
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
            wkey = rng.choice(WEED_KEYS)
            sc = rng.uniform(0.75, 1.32)
            add_inst(wkey, "weed", wx, wy, rng.uniform(0, 360), sc, sc * rng.uniform(0.82, 1.15), align_w=0.55, embed_cm=1.5)

    # 6B) Building-corner & fence-base softening tufts inside central courtyard!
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
                sc = rng.uniform(0.68, 1.08)
                add_inst(wkey, "weed", wx, wy, rng.uniform(0, 360), sc, sc * rng.uniform(0.75, 1.05), align_w=0.55, embed_cm=1.5)

    # 6C) Cliff-toe skirt & lush upper backwall rim transition weeds (ly in [-32..+46])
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
                wkey = rng.choice(WEED_KEYS)
                sc = rng.uniform(0.72, 1.30)
                add_inst(wkey, "weed", gx, gy, rng.uniform(0, 360), sc, sc * rng.uniform(0.80, 1.15), align_w=0.55, embed_cm=1.6)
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
                fb = pseudo_fbm(gx * 0.85, gy * 0.85)
                if fb < -0.30 and ly_w < 37.0:
                    continue
                wkey = rng.choice(WEED_KEYS + ["twig"])
                sc = rng.uniform(0.80, 1.38)
                tier = "cobble" if wkey == "twig" else "weed"
                add_inst(wkey, tier, gx, gy, rng.uniform(0, 360), sc, sc * rng.uniform(0.82, 1.18), align_w=0.60, embed_cm=1.5)
        ly_w += 1.65

    # =========================================================================
    # CREATE HISM COMPONENTS WITH STRICT PERFORMANCE & CULL DISCIPLINE
    # =========================================================================
    TIER_SETTINGS = {
        "carpet":    dict(cull=(4600, 6800),  shadow=False, col="NoCollision", nav=False, wpo=0),
        "cobble":    dict(cull=(3400, 5200),  shadow=False, col="NoCollision", nav=False, wpo=0),
        "slab_flat": dict(cull=(5800, 8600),  shadow=False, col="NoCollision", nav=False, wpo=0),
        "weed":      dict(cull=(3800, 5800),  shadow=False, col="NoCollision", nav=False, wpo=1400),
        "rubble":    dict(cull=(7600, 11200), shadow=True,  col="BlockAll",    nav=False, wpo=0),
        "hero":      dict(cull=(11500, 16500), shadow=True, col="BlockAll",    nav=True,  wpo=0),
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
            "collision": cfg["col"],
            "shadow": cfg["shadow"],
            "cull": list(cfg["cull"]),
        })

    if not save_utils.save_map(q_world, QUARRY_MAP):
        raise RuntimeError(f"Failed saving Stage {QUARRY_MAP}")
    u.log(f"[QFD-R1] Saved {QUARRY_MAP} with {len(hism_summary)} HISMs / {total_placed} instances!")

    # =========================================================================
    # D3D12 VISUAL QA: MOUNT UPDATED STAGE L_ForestQuarry INTO L_ForestPathVillage & CAPTURE 6 VIEWS!
    # =========================================================================
    shots = capture_d3d12_after_views(gz_local)

    by_tier = defaultdict(int)
    for h in hism_summary:
        by_tier[h["tier"]] += h["instances"]

    all_clear = (
        total_placed >= 2000
        and solid_clearance_violations == 0
        and perf_violations == 0
        and grounding_max_gap_cm <= 2.0
        and len(shots) == 6
    )
    audit = {
        "batch": "QuarryFloorDressing-R1",
        "authored_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "actor_label": ACTOR_LABEL,
        "total_hisms": len(hism_summary),
        "total_instances": total_placed,
        "by_tier": dict(by_tier),
        "solid_clearance_violations": solid_clearance_violations,
        "perf_violations": perf_violations,
        "grounding_max_foot_gap_cm": round(grounding_max_gap_cm, 2),
        "shots": shots,
        "all_gates_clear": all_clear,
        "components": hism_summary,
    }
    BATCH.mkdir(parents=True, exist_ok=True)
    (BATCH / "quarry-floor-dressing-r1-audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"QUARRY_FLOOR_DRESSING_R1_DONE: all_gates_clear={all_clear} hisms={len(hism_summary)} "
        f"instances={total_placed} by_tier={dict(by_tier)} solid_v={solid_clearance_violations} "
        f"perf_v={perf_violations} max_gap={grounding_max_gap_cm:.2f}cm",
        flush=True,
    )
    if not all_clear:
        raise RuntimeError(f"QuarryFloorDressing-R1 audit FAILED: {json.dumps(audit)}")


def capture_d3d12_after_views(gz_local):
    import unreal as u

    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    lib = u.EditorAssetLibrary
    scratch_pkg = "/Game/ForestPathStudy/VillageRegion/Quarry/TmpRefl_FloorAfter"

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
        raise RuntimeError("Failed mounting Stage L_ForestQuarry with transform!")

    # Crisp daylight angled cleanly into quarry pit (never saved!)
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-46.0, yaw=-35.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.5)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.2)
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
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cc.set_editor_property("post_process_settings", pp)

    views = [
        ("01_Aerial_FullQuarry.png",       qloc(-150.0, -3900.0, 2100.0), qloc(  0.0,  -400.0, 120.0), 78.0),
        ("02_GateAndCentralYard.png",      qloc( -80.0, -2950.0,  340.0), qloc(-60.0,  -800.0, 120.0), 76.0),
        ("03_MidPit_Panel4Angle.png",      qloc( -80.0, -1800.0,  360.0), qloc( 60.0,  2200.0, 140.0), 76.0),
        ("04_DeepPit_And_Backwall.png",    qloc(-180.0,   400.0,  420.0), qloc( 40.0,  3400.0, 160.0), 78.0),
        ("05_EastExtractionBench_Close.png", qloc(220.0,  -300.0,  260.0), qloc(980.0,   600.0, 100.0), 72.0),
        ("06_DeepPitScreening_Closeup.png",  qloc(240.0,  1650.0,  250.0), qloc(1150.0, 2320.0, 110.0), 72.0),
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
    before_dir = REVIEWS / "Before"

    # 1) 6-view After overview sheet (3x2)
    after_specs = [
        ("01_Aerial_FullQuarry.png",         "1. Aerial Full Quarry (6-Layer Ground Dressing)"),
        ("02_GateAndCentralYard.png",        "2. Gate & Central Yard (Gravel Verges + Chips)"),
        ("03_MidPit_Panel4Angle.png",        "3. Mid Pit -> Deep Pit (Scree + Extraction Benches)"),
        ("04_DeepPit_And_Backwall.png",      "4. Deep Pit & Backwall (Rockfalls + Bedrock + Weeds)"),
        ("05_EastExtractionBench_Close.png", "5. East Cliff Extraction Bench & Cut Ashlar Blocks"),
        ("06_DeepPitScreening_Closeup.png",  "6. Deep Pit Gravel Screening & Limestone Rubble"),
    ]
    sh = Image.new("RGB", (1280 * 2, 720 * 3), (18, 20, 22))
    dr = ImageDraw.Draw(sh)
    for i, (fn, lbl) in enumerate(after_specs):
        im = Image.open(after_dir / fn).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        ox, oy = (i % 2) * 1280, (i // 2) * 720
        sh.paste(im, (ox, oy))
        dr.rectangle([ox + 12, oy + 12, ox + 660, oy + 46], fill=(12, 16, 20))
        dr.text((ox + 22, oy + 22), lbl, fill=(242, 232, 204))
    sh_path = REVIEWS / "QuarryFloorDressing_R1_After_Sheet.png"
    sh.save(sh_path)

    # 2) Direct Before vs After comparison for the 2 main bare views (Mid Pit & Deep Pit)!
    cmp_specs = [
        (before_dir / "01_Aerial_FullQuarry.png",    "BEFORE: Aerial Full Quarry (Bare Central & Deep Pit)"),
        (after_dir  / "01_Aerial_FullQuarry.png",    "AFTER: Aerial Full Quarry (Rich Gravel/Rockfall/Workzones)"),
        (before_dir / "03_MidPit_Panel4Angle.png",   "BEFORE: Mid Pit -> Deep Pit (Barren Dirt Floor)"),
        (after_dir  / "03_MidPit_Panel4Angle.png",   "AFTER: Mid Pit -> Deep Pit (Layered Limestone Scree & Benches)"),
        (before_dir / "04_DeepPit_And_Backwall.png", "BEFORE: Deep Pit & Backwall (Empty Sandy Ramp)"),
        (after_dir  / "04_DeepPit_And_Backwall.png", "AFTER: Deep Pit & Backwall (Rockfalls, Bedrock, Screening & Flora)"),
    ]
    cmp_im = Image.new("RGB", (1280 * 2, 720 * 3), (18, 20, 22))
    cdr = ImageDraw.Draw(cmp_im)
    for i, (fp, lbl) in enumerate(cmp_specs):
        im = Image.open(fp).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
        ox, oy = (i % 2) * 1280, (i // 2) * 720
        cmp_im.paste(im, (ox, oy))
        cdr.rectangle([ox + 12, oy + 12, ox + 740, oy + 46], fill=(12, 16, 20))
        cdr.text((ox + 22, oy + 22), lbl, fill=(198, 245, 201) if i % 2 == 1 else (255, 210, 170))
    cmp_path = REVIEWS / "QuarryFloorDressing_R1_BeforeAfter_Sheet.png"
    cmp_im.save(cmp_path)
    print(f"SHEETS_READY: {sh_path} | {cmp_path}")


def publish_stage():
    check_no_editor()
    audit_path = BATCH / "quarry-floor-dressing-r1-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing audit: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        raise RuntimeError(f"Refusing to publish: audit failed: {audit}")

    rel = "ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry.umap"
    src = STAGE / "Content" / rel
    dst = FORMAL_CONTENT / rel
    bak = BEFORE / rel
    if not src.is_file():
        raise FileNotFoundError(f"Missing Stage asset: {src}")

    before_sha = sha256(dst) if dst.is_file() else None
    src_sha = sha256(src)
    if dst.is_file() and not bak.is_file():
        bak.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dst, bak)
    shutil.copy2(src, dst)
    after_sha = sha256(dst)
    if after_sha != src_sha:
        raise RuntimeError("SHA-256 verification failed after copy!")

    rb_path = BATCH / "rollback_quarry_floor_dressing_r1.ps1"
    rb_path.write_text(
        "# Rollback QuarryFloorDressing-R1 L_ForestQuarry.umap\n"
        "$ErrorActionPreference = 'Stop'\n"
        f"Copy-Item -LiteralPath '{bak}' -Destination '{dst}' -Force\n",
        encoding="utf-8",
    )

    receipt = {
        "batch": "QuarryFloorDressing-R1",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "audit_all_clear": True,
        "total_hisms": audit["total_hisms"],
        "total_instances": audit["total_instances"],
        "by_tier": audit["by_tier"],
        "rollback_script": str(rb_path),
        "published_files": [{
            "rel_path": rel,
            "package": QUARRY_MAP,
            "size_bytes": dst.stat().st_size,
            "before_sha256": before_sha,
            "after_sha256": after_sha,
            "backup_path": str(bak),
        }],
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"QUARRY_FLOOR_DRESSING_R1_PUBLISHED: 1 asset ({dst.stat().st_size} B) -> {out_receipt}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_sheets()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_author_and_qa()
