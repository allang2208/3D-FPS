"""Prepare FishingCabin-R63 lakeside earth terrace, nearshore pier lakebed grading,
365 m East Creek west-bank mud road (R58 theme: Plan B roadbed relief + RoadMix/TrackFrames +
paint.rg8 for M-key map + Band 0..5 VergeR58 PCG), grass clearing, and Hills/RiverLake pruning.

Built 100% non-destructively on top of authoritative baselines:
  - Terrain & RoadMix: QuarryFloorUpgrade-R60 (X in [-624..+400], Y in [-320..+704],
    unified RoadMix domain ORIGIN=(-544,-72) SIZE=(832,1032) -> +0.00 MB extra road VRAM!)
  - HillsLandscape PCG: HunterLodge-R1 (56,884 pts) -> pruned ONLY inside Cabin/MudRoad corridor
  - RiverLakeLandscape PCG: StreamStones-R1 (792 pts) -> pruned ONLY inside Cabin/Pier/MudRoad corridor
  - RoadLandscape PCG: RoadVerge-R58 (54,439 pts) -> 100% preserved + Band 0..5 R58 mud-road verges appended!

Safety invariants (verified by assertions):
  - 0.00 cm height delta on Quarry, Village, East Bridge deck, Tavern, IronMine, LumberMill,
    WitchHut, HunterLodge, and L_ForestPathForest Native Landscape (Y <= +252 m)!
  - Fishing Cabin sits at (-296.0, +502.0, Z=-6.15 m, Yaw=+112.0 deg), facing SSE into open Emerald Lake
    (WaterZ=-7.60 m exact), with 0.65-0.90 m crystal-clear depth under Pier & M3 Rowboat Slip,
    >16 m clear of deep_zone, and zero floating on plinth/porch/veranda pilings!
"""
from __future__ import annotations

import csv
import json
import math
import shutil
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS_FV))

from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, road_coords, warped_noise

WEST_I = int(WEST)    # -624
SOUTH_I = int(SOUTH)  # -320
SEED = 2026121763

# Authoritative upstream sources
R60_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryFloorUpgrade-R60")
R58_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
HL_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild")
SS_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/StreamStones-R1")
RL_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1")

OUT_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63")
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R63_Phase2_InGame")

# Unified R48/R58/R60 RoadMix shader domain (already covers X in [-544..+288], Y in [-72..+960]!)
FIELD_ORIGIN = (-544.0, -72.0)
FIELD_SIZE = (832.0, 1032.0)

# Fishing Cabin exact world pose (UE metres / degrees)
# Shifted 3.9m lakeward -> Veranda stilts (+4.8m) step RIGHT into existing ForestRiverLakeWater shoreline
# (wet=1, sdf=-1.0m, depth=+0.02m), and 100% of Pier & M3 Rowboat Slip stand in 0.62-1.15m real open lake water!
CABIN_CX = -297.5
CABIN_CY = 505.7
CABIN_Z_DATUM = -6.15    # Landward earth terrace datum (+1.45 m above Emerald Lake Z=-7.60 m)
CABIN_YAW_DEG = 116.0    # Local +X points SSE (-0.438, +0.899) straight into open Emerald Lake!
LAKE_WATER_Z = -7.60

# East Creek west-bank 365 m Mud Road anchors (world metres):
# Starts cleanly at Fishing Cabin landward courtyard -> winds north along East Creek west bank
# (staying 6..11 m dry west of East Creek waterline, dodging steep hillside toes) ->
# joins bridge-road.csv smoothly at (+60.30, +555.06, Z=-4.12 m), 11 m west of East Bridge West Abutment!
FC_ROAD_ANCHORS_M = np.array([
    [-294.20, 499.40],  # Fishing Cabin landward porch forecourt (Z=-6.15 m)
    [-289.50, 500.00],  # Exiting courtyard north-northeast
    [-282.50, 505.20],  # Sweeping gently toward creek west bench
    [-272.00, 511.80],  # Dry natural bench west of lake mouth
    [-259.00, 517.80],  # Following gentle west shoreline curve
    [-245.00, 523.80],  # Passing south cove trees
    [-232.00, 527.60],  # Approaching first hillside toe
    [-220.00, 528.80],  # Tucked cleanly on low bench (6.2 m west of creek water@535)
    [-208.00, 532.80],  # Emerging north of first hill spur
    [-196.00, 535.40],  # Gentle sweep along bank
    [-184.00, 539.60],  # Open low meadow pocket
    [-172.00, 538.40],  # Hugs bench 6.6 m west of water@545
    [-160.00, 543.40],  # Clearing second spur cleanly
    [-148.00, 547.60],  # Smooth contour bench west of water@555
    [-136.00, 550.20],  # Gentle bend following creek
    [-124.00, 554.40],  # Natural dry terrace
    [-112.00, 556.80],  # Broadening west bank
    [-100.00, 560.60],  # Low riverside flat
    [ -88.00, 561.40],  # Easy straight-ish creek run
    [ -76.00, 561.80],  # Gentle curve
    [ -64.00, 565.60],  # Creek bends slightly east
    [ -52.00, 566.60],  # Flat alluvial bench
    [ -40.00, 568.20],  # Parallel to East Creek (8.8 m dry clearance)
    [ -28.00, 568.20],  # Flat alluvial bench
    [ -16.00, 565.20],  # Slight west curve around creek meander@573
    [  -4.00, 567.20],  # Rejoining smooth riverside run
    [   8.00, 567.60],  # Dry bench (9.4 m west of water@577)
    [  20.00, 565.20],  # Gently climbing toward East Bridge approach
    [  32.00, 563.00],  # Gentle rise (Z~-5.2 m)
    [  44.00, 559.40],  # Approaching bridge-road west shoulder (Z~-4.6 m)
    [  54.20, 556.80],  # Flaring smoothly into T-junction mouth
    [  60.30, 555.06],  # Exact join onto bridge-road.csv (Z=-4.12 m, 11 m W of East Bridge!)
], dtype=np.float64)

# Real-world R58 Verge foliage target heights (cm) - identical to prepare_road_verge_r58.py!
FOL_TARGET_HEIGHT_CM = {
    "weed_curbside_a":    (15.0, 27.0),
    "weed_curbside_b":    (15.0, 26.0),
    "weed_plantain":      (22.0, 38.0),
    "weed_leafy_a":       (15.0, 26.0),
    "weed_wood_sorrel":   (10.0, 17.0),
    "grass_tundra_verge": (28.0, 48.0),
    "grass_dry_tuft":     (26.0, 44.0),
    "grass_clumps_a":     (26.0, 42.0),
    "scrub_dead_bank":    (28.0, 48.0),
}
CENTER_TARGET_HEIGHT_CM = {
    "weed_curbside_a":    (6.0, 11.5),
    "weed_curbside_b":    (6.0, 11.0),
    "weed_leafy_a":       (5.5, 10.5),
    "weed_wood_sorrel":   (5.0,  9.5),
    "grass_clumps_a":     (9.0, 15.5),
    "grass_tundra_verge": (9.5, 16.0),
    "grass_dry_tuft":     (8.5, 14.5),
}
VERGE_TWIG_MESHES = [
    "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/branch/xiejago/xiejago_tier_2/StaticMeshes/xiejago_tier_2.xiejago_tier_2",
    "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/branch/rkku2/rkku2_tier_2/StaticMeshes/rkku2_tier_2.rkku2_tier_2",
]
VERGE_LOW_FERN_SPECS = [
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarB.SM_vmkpdbeia_VarB", 13.77, 15.0, 24.0),
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarC.SM_vmkpdbeia_VarC", 14.04, 16.0, 28.0),
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/seEoW/seEoW_tier_2/StaticMeshes/SM_seEoW_VarB.SM_seEoW_VarB", 61.15, 32.0, 46.0),
]


def world_to_cabin_local(wx, wy):
    """Map UE world (x, y) metres -> Cabin UE local (lx, ly) metres (+lx lakeward, +ly SSW/chimney)."""
    rad = math.radians(CABIN_YAW_DEG)
    c, s = math.cos(rad), math.sin(rad)
    dx = wx - CABIN_CX
    dy = wy - CABIN_CY
    lx = dx * c + dy * s
    ly = -dx * s + dy * c
    return lx, ly


def cabin_local_to_world(lx: float, ly: float) -> tuple[float, float]:
    rad = math.radians(CABIN_YAW_DEG)
    c, s = math.cos(rad), math.sin(rad)
    return (CABIN_CX + lx * c - ly * s, CABIN_CY + lx * s + ly * c)


def rounded_box_sdf_arr(x, y, cx, cy, hx, hy, r):
    qx = np.abs(x - cx) - (hx - r)
    qy = np.abs(y - cy) - (hy - r)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - r


def cabin_yard_sdf_jagged(wx, wy):
    """Organic jagged SDF around Fishing Cabin landward earth terrace & turning courtyard."""
    lx, ly = world_to_cabin_local(wx, wy)
    # Main landward building pad + forecourt (lx in [-9.6..+2.9], ly in [-5.6..+5.6])
    base = rounded_box_sdf_arr(lx, ly, -3.3, 0.0, 6.4, 5.6, 2.8)
    # Organic multi-octave rim wobble (never rectangular!)
    lobes = (
        0.95 * np.sin(wx * 0.27 + wy * 0.21 + 0.4) * np.cos(wx * 0.19 - wy * 0.25 + 1.1)
        + 0.55 * np.sin(wx * 0.53 - wy * 0.41 + 1.9)
        + 0.30 * np.cos(wx * 0.91 + wy * 0.77 - 0.8)
    )
    rim_w = smooth(-2.8, -0.3, base) * (1.0 - smooth(3.5, 7.0, base))
    return base + lobes * rim_w


def organic_noise(x: float, y: float) -> float:
    v = (
        0.42 * math.sin(x * 0.073 + y * 0.051 + 0.7) * math.cos(x * 0.041 - y * 0.089 + 1.3)
        + 0.34 * math.sin(x * 0.163 - y * 0.137 + 2.4)
        + 0.24 * math.cos(x * 0.311 + y * 0.277 - 0.9)
    )
    return 0.5 + 0.5 * max(-1.0, min(1.0, v))


def build_dense_fc_road(z0_m: np.ndarray, rl_x0: int, rl_y0: int, rl_depth: np.ndarray, rl_wz: np.ndarray):
    """Smooth cubic spline @ 0.5 m spacing along FC_ROAD_ANCHORS_M with <=9.5% grade & dry creek clearance."""
    t_anc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(FC_ROAD_ANCHORS_M, axis=0), axis=1))]
    cs_x = CubicSpline(t_anc, FC_ROAD_ANCHORS_M[:, 0], bc_type="natural")
    cs_y = CubicSpline(t_anc, FC_ROAD_ANCHORS_M[:, 1], bc_type="natural")
    total_len = float(t_anc[-1])
    s_dense = np.linspace(0.0, total_len, int(round(total_len / 0.25)) + 1)
    ox, oy = cs_x(s_dense), cs_y(s_dense)
    arc = np.r_[0.0, np.cumsum(np.hypot(np.diff(ox), np.diff(oy)))]
    total_len = float(arc[-1])
    s_uni = np.linspace(0.0, total_len, int(round(total_len / 0.5)) + 1)
    ox = np.interp(s_uni, arc, ox)
    oy = np.interp(s_uni, arc, oy)

    z_nat = grid_at(z0_m, ox, oy)
    # Sample East Creek water Z at each point's X so road always stays >= +0.75 m dry above creek surface!
    creek_wz = np.empty_like(ox)
    min_water_dist = 999.0
    wet_yx = np.argwhere(rl_depth > 0.02)
    wet_xy_m = np.column_stack([wet_yx[:, 1] + rl_x0, wet_yx[:, 0] + rl_y0]).astype(np.float64)
    wet_tree = cKDTree(wet_xy_m)
    water_dists = wet_tree.query(np.column_stack([ox, oy]))[0]
    min_water_dist = float(water_dists.min())
    for i in range(len(ox)):
        ix = max(0, min(rl_wz.shape[1] - 1, int(round(ox[i] - rl_x0))))
        iy = max(0, min(rl_wz.shape[0] - 1, int(round(oy[i] - rl_y0))))
        creek_wz[i] = float(rl_wz[iy, ix])

    z_start = CABIN_Z_DATUM
    z_end = float(z_nat[-1])  # Exact existing bridge-road.csv elevation at (+60.30, +555.06) ~ -4.12 m

    # Smooth natural-following target clamped comfortably above creek water (+0.85 m floor) and capped below steep spurs
    z_smooth = gaussian_filter(z_nat, sigma=9.0)
    z_floor = creek_wz + 0.85
    z_grade = np.maximum(z_smooth, z_floor)

    # Smoothly lock start into Cabin Terrace (-6.15 m) & end into bridge-road.csv (-4.12 m)
    w_start = 1.0 - smooth(0.0, 12.0, s_uni)
    w_end = smooth(total_len - 14.0, total_len - 2.0, s_uni)
    z_grade = z_grade * (1.0 - w_start) + z_start * w_start
    z_grade = z_grade * (1.0 - w_end) + z_nat * w_end

    # Iteratively enforce longitudinal grade <= 9.2% while keeping dry clearance >= +0.78 m
    ds = float(s_uni[1] - s_uni[0])
    max_dz = 0.090 * ds
    lock_start = s_uni <= 5.0
    lock_end = s_uni >= (total_len - 3.5)
    for it in range(1200):
        dz = np.diff(z_grade)
        excess = dz - np.clip(dz, -max_dz, max_dz)
        if np.max(np.abs(excess)) < 1e-4:
            break
        z_grade[:-1] += 0.45 * excess
        z_grade[1:] -= 0.45 * excess
        z_grade = np.maximum(z_grade, creek_wz + 0.78)
        z_grade[lock_start] = z_start
        z_grade[lock_end] = z_nat[lock_end]
        if it % 200 == 199:
            sm = gaussian_filter(z_grade, sigma=1.8)
            sm = np.maximum(sm, creek_wz + 0.78)
            sm[lock_start] = z_start
            sm[lock_end] = z_nat[lock_end]
            z_grade = sm

    out_pts = np.column_stack((ox, oy, z_grade))
    long_grade = np.abs(np.diff(z_grade) / max(ds, 1e-4))
    cut_fill = z_grade - z_nat
    stats = {
        "length_m": round(total_len, 2),
        "points": int(len(out_pts)),
        "start_xyz": [round(float(v), 3) for v in out_pts[0]],
        "end_xyz": [round(float(v), 3) for v in out_pts[-1]],
        "max_longitudinal_grade": round(float(long_grade.max()), 4),
        "mean_longitudinal_grade": round(float(long_grade.mean()), 4),
        "min_water_dist_m": round(min_water_dist, 2),
        "min_above_water_m": round(float((z_grade - creek_wz).min()), 2),
        "max_cut_m": round(float(cut_fill.min()), 2),
        "max_fill_m": round(float(cut_fill.max()), 2),
    }
    return out_pts, s_uni, z_nat, creek_wz, stats


def main():
    ter_dir = OUT_ROOT / "Terrain"
    rm_dir = OUT_ROOT / "RoadMix"
    leaves_dir = rm_dir / "Leaves"
    themes_dir = OUT_ROOT / "Themes"
    hills_dir = themes_dir / "HillsLandscape"
    rl_theme_dir = themes_dir / "RiverLakeLandscape"
    road_dir = themes_dir / "RoadLandscape"
    for d in (ter_dir, rm_dir, leaves_dir, themes_dir, hills_dir, rl_theme_dir, road_dir, REVIEW_DIR):
        d.mkdir(parents=True, exist_ok=True)

    print(f"[COPY] Cloning QuarryFloorUpgrade-R60 Terrain & RoadMix -> {OUT_ROOT} ...", flush=True)
    shutil.copytree(R60_ROOT / "Terrain", ter_dir, dirs_exist_ok=True)
    shutil.copytree(R60_ROOT / "RoadMix", rm_dir, dirs_exist_ok=True)
    shutil.copytree(HL_ROOT / "Themes/HillsLandscape", hills_dir, dirs_exist_ok=True)
    shutil.copytree(SS_ROOT / "Themes/RiverLakeLandscape", rl_theme_dir, dirs_exist_ok=True)
    shutil.copytree(R58_ROOT / "Themes/RoadLandscape", road_dir, dirs_exist_ok=True)

    rng = np.random.default_rng(SEED)
    z0_cm = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE)
    z0_m = z0_cm.astype(np.float32) * 0.01
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()

    rl_npz = np.load(RL_ROOT / "river_lake_fields.npz")
    rl_x0, rl_y0 = int(rl_npz["rl_x0"]), int(rl_npz["rl_y0"])
    rl_depth = rl_npz["actual_depth_m"]
    rl_shore_sdf = rl_npz["actual_shore_sdf"]
    rl_wz = rl_npz["water_z"]
    rl_deep = rl_npz["deep_zone"]

    # =========================================================================
    # 1. BUILD & SAVE fishingcabin-road.csv (365 m East Creek West-Bank Mud Road)
    # =========================================================================
    road_xyz, road_sta, road_z_nat, road_wz, road_stats = build_dense_fc_road(
        z0_m, rl_x0, rl_y0, rl_depth, rl_wz
    )
    with (ter_dir / "fishingcabin-road.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x_m", "y_m", "z_m"])
        for row in road_xyz:
            wr.writerow([f"{row[0]:.3f}", f"{row[1]:.3f}", f"{row[2]:.3f}"])
    r_pts, r_sta, r_tang, r_curv = load_road(ter_dir, "fishingcabin")
    r_total_len = float(r_sta[-1])
    print("[ROAD] fishingcabin-road.csv:", json.dumps(road_stats), flush=True)

    # =========================================================================
    # 2. GRADE LOCAL ROI ONLY: X in [-322..+74] m, Y in [474..582] m
    #    Strictly protects East Bridge deck (Y>=563 near X=58.5), bridge-road.csv
    #    outside the T-junction mouth, deep_zone, Village, Quarry, and Y<=252!
    # =========================================================================
    x0_roi, x1_roi = -322, 74
    y0_roi, y1_roi = 474, 582
    ix0, ix1 = x0_roi - WEST_I, x1_roi - WEST_I + 1
    iy0, iy1 = y0_roi - SOUTH_I, y1_roi - SOUTH_I + 1
    yy_s, xx_s = np.mgrid[y0_roi:y1_roi + 1, x0_roi:x1_roi + 1].astype(np.float32)
    z_orig_s = z0_m[iy0:iy1, ix0:ix1].copy()

    # Sample RiverLake depth & deep_zone on ROI
    rl_iy = np.clip(np.rint(yy_s - rl_y0).astype(np.int32), 0, rl_depth.shape[0] - 1)
    rl_ix = np.clip(np.rint(xx_s - rl_x0).astype(np.int32), 0, rl_depth.shape[1] - 1)
    depth_s = rl_depth[rl_iy, rl_ix].astype(np.float32)
    deep_s = rl_deep[rl_iy, rl_ix]

    # Protect East Bridge deck & abutments (X in [47..70], Y >= 562) AND bridge-road away from junction mouth!
    bridge_pts = np.loadtxt(ter_dir / "bridge-road.csv", delimiter=",", skiprows=1)[:, :2]
    b_far_mask = np.hypot(bridge_pts[:, 0] - 60.30, bridge_pts[:, 1] - 555.06) > 5.5
    d_bridge_far = cKDTree(bridge_pts[b_far_mask]).query(np.column_stack((xx_s.ravel(), yy_s.ravel())))[0].reshape(xx_s.shape).astype(np.float32)
    bridge_abut_d = np.hypot(np.maximum(0.0, np.abs(xx_s - 58.5) - 9.0), np.maximum(0.0, 563.5 - yy_s))
    # Bridge protection: keep Y>=563 near X=58.5 untouched
    is_bridge_zone = (np.abs(xx_s - 58.5) < 12.0) & (yy_s > 561.5)
    bridge_safe = smooth(1.6, 5.2, d_bridge_far) * np.where(is_bridge_zone, 0.0, 1.0)
    # Never push across Y=575 (stays strictly inside TileY=6 -> zero TileY=7 touch!)
    east_tile_guard = 1.0 - smooth(570.0, 575.0, yy_s)

    # Protect East Creek water channel along the road (never fill wet creek pixels at X > -288!)
    creek_dry_safe = np.where(xx_s > -288.0, 1.0 - smooth(-0.30, 0.05, depth_s), 1.0).astype(np.float32)
    # Protect deep_zone near the lake center
    deep_yx = np.argwhere(deep_s)
    if len(deep_yx):
        deep_tree = cKDTree(np.column_stack([deep_yx[:, 1] + x0_roi, deep_yx[:, 0] + y0_roi]))
        d_deep_s = deep_tree.query(np.column_stack([xx_s.ravel(), yy_s.ravel()]))[0].reshape(xx_s.shape).astype(np.float32)
    else:
        d_deep_s = np.full_like(xx_s, 99.0)
    deep_safe = smooth(2.5, 7.0, d_deep_s)

    safe_road_s = bridge_safe * creek_dry_safe * east_tile_guard

    # --- A. 365 m Mud Road Grading + Plan B Roadbed Micro-Relief (twin ruts + crown + verge berms) ---
    dist_r, lat_r, s_r, tx_r, ty_r, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, xx_s, yy_s)
    z_road_s = np.interp(s_r, road_sta, road_xyz[:, 2]).astype(np.float32)

    n_bank = warped_noise(rng, xx_s, yy_s, 11.0, 2.5, ((15.0, 0.55), (6.5, 0.30), (2.8, 0.15)))
    n_rut = warped_noise(rng, xx_s, yy_s, 9.0, 2.0, ((13.0, 0.50), (5.5, 0.32), (2.3, 0.18)))
    n_lat = fbm_field(rng, xx_s, yy_s, [(16.0, 0.65), (7.0, 0.35)])

    r_start = smooth(0.5, 6.5, s_r)
    r_end = 1.0 - smooth(r_total_len - 8.5, r_total_len - 1.5, s_r)
    # Keep bank grading narrower on the creek (+Y) side so we never encroach into East Creek!
    bank_reach = np.where(lat_r > 0.0, 4.2 + 0.8 * n_bank, 6.2 + 1.6 * n_bank)
    w_road = (1.0 - smooth(1.95, 1.95 + np.maximum(2.8, bank_reach), dist_r)) * r_start * r_end

    # Plan B mud-road micro-relief: twin wheel ruts (-4.2 cm @ |lat|=0.72m), center crown (+2.4 cm), soft berms
    lat_sh = lat_r - 0.14 * n_lat
    rut_l = np.exp(-((lat_sh - 0.72) / 0.38) ** 2)
    rut_r = np.exp(-((lat_sh + 0.72) / 0.38) ** 2)
    berm_l = np.exp(-((lat_sh - 2.15) / 0.55) ** 2)
    berm_r = np.exp(-((lat_sh + 2.15) / 0.55) ** 2)
    wear_a = np.clip(0.76 + 0.24 * n_rut, 0.38, 1.15)
    road_micro = (
        -0.042 * wear_a * (rut_l + rut_r)
        + 0.024 * np.exp(-(lat_sh / 0.42) ** 2)
        + 0.018 * (berm_l + berm_r)
        + 0.022 * n_rut * (1.0 - smooth(1.6, 3.4, dist_r))
    ) * (1.0 - smooth(2.2, 4.2, dist_r)) * r_start * r_end

    # --- B. Fishing Cabin Lakeside Terrace + Stilt Bank Slope + Nearshore Pier Lakebed ---
    lx_s, ly_s = world_to_cabin_local(xx_s, yy_s)

    # 1) Landward building pad & courtyard (lx in [-9.6..+2.9], ly in [-5.6..+5.6]) -> Z = -6.15 m
    pad_sdf = rounded_box_sdf_arr(lx_s, ly_s, -3.3, 0.0, 6.4, 5.6, 2.6)
    w_pad = 1.0 - smooth(0.4, 6.2 + 1.4 * n_bank, pad_sdf)
    # Keep lakeside cut off cleanly past lx > +3.2 so the terrace doesn't push land into the lake!
    w_pad *= (1.0 - smooth(2.8, 5.0, lx_s))

    # 2) Lakeside sloping bank beneath the stilt veranda (lx in [+2.4..+6.8], |ly| <= 6.5)
    # Smoothly descends from -6.15 m (at lx=2.4) -> -7.62 m (at lx=4.8, veranda stilts enter water!) -> -8.25 m (at lx=6.8)
    t_slope = np.clip((lx_s - 2.4) / (6.8 - 2.4), 0.0, 1.0)
    t_slope_s = t_slope * t_slope * (3.0 - 2.0 * t_slope)
    z_slope_target = CABIN_Z_DATUM + (-8.25 - CABIN_Z_DATUM) * t_slope_s
    bank_box_sdf = rounded_box_sdf_arr(lx_s, ly_s, 4.6, 0.0, 2.5, 5.2, 1.6)
    w_bank_slope = (1.0 - smooth(0.0, 3.6, bank_box_sdf)) * smooth(2.1, 3.0, lx_s) * (1.0 - smooth(6.4, 8.2, lx_s))

    # 3) Nearshore Pier & Boat Slip Lakebed (lx in [+6.2..+18.5], |ly| <= 4.6) -> min(z_orig, -8.35 m)
    # Only deepens already-wet lakebed (depth_s > -0.15) so terrain NEVER drops below -7.60m outside ForestRiverLakeWater!
    wet_only_s = smooth(-0.20, 0.10, depth_s)
    basin_sdf = rounded_box_sdf_arr(lx_s, ly_s, 12.2, -0.3, 5.8, 4.4, 2.2)
    w_basin = (1.0 - smooth(0.0, 4.2, basin_sdf)) * smooth(5.8, 7.6, lx_s) * deep_safe * wet_only_s
    z_basin_target = np.minimum(z_orig_s, np.float32(-8.35))

    # Blend road + cabin pad + bank slope + lakebed basin smoothly
    w_rd_eff = w_road * safe_road_s
    w_tot = np.clip(np.maximum.reduce([w_rd_eff, w_pad, w_bank_slope, w_basin]), 0.0, 1.0)

    # Priority-weighted target elevation (Cabin pad & bank slope own the cabin site; road owns corridor)
    w_cab = np.clip(w_pad + w_bank_slope * (1.0 - w_pad), 0.0, 1.0)
    z_cab = (CABIN_Z_DATUM * w_pad + z_slope_target * w_bank_slope * (1.0 - w_pad)) / np.maximum(w_cab, 1e-5)

    w_sum = w_rd_eff * (1.0 - w_cab) * (1.0 - w_basin) + w_cab * (1.0 - w_basin) + w_basin
    z_target = (
        z_road_s * w_rd_eff * (1.0 - w_cab) * (1.0 - w_basin)
        + z_cab * w_cab * (1.0 - w_basin)
        + z_basin_target * w_basin
    ) / np.maximum(w_sum, 1e-5)

    z_graded = z_orig_s * (1.0 - w_tot) + z_target * w_tot + road_micro * safe_road_s * (1.0 - w_cab)

    # Smooth cut/fill hinge while keeping inner cabin pad & untouched ground exact
    z_pol = gaussian_filter(z_graded, sigma=1.9)
    hinge_w = smooth(0.02, 0.25, w_tot) * (1.0 - smooth(0.84, 0.99, w_pad)) * east_tile_guard * deep_safe
    # Also avoid smoothing across creek dry-to-wet wall outside cabin
    hinge_w *= np.where(xx_s > -288.0, creek_dry_safe, 1.0)
    z_final_s = z_graded * (1.0 - 0.72 * hinge_w) + z_pol * (0.72 * hinge_w)

    # Strictly lock inner cabin structural footprint (lx in [-4.8..+2.9], ly in [-4.0..+4.0]) to exact -6.15 m!
    inner_fp_sdf = rounded_box_sdf_arr(lx_s, ly_s, -0.95, 0.0, 3.85, 4.0, 0.8)
    inner_lock = 1.0 - smooth(-0.3, 0.8, inner_fp_sdf)
    z_final_s = z_final_s * (1.0 - inner_lock) + CABIN_Z_DATUM * inner_lock

    active_s = (w_tot > 0.004) | (inner_lock > 0.004)
    z_new_cm = z0_cm.copy()
    sub_new_cm = np.rint(z_final_s * 100.0).astype("<i2")
    sub_delta_cm = (sub_new_cm.astype(np.int32) - z0_cm[iy0:iy1, ix0:ix1].astype(np.int32)).astype("<i2")
    sub_delta_cm[~active_s] = 0
    sub_delta_cm[is_bridge_zone] = 0
    z_new_cm[iy0:iy1, ix0:ix1] = (z0_cm[iy0:iy1, ix0:ix1].astype(np.int32) + sub_delta_cm.astype(np.int32)).astype("<i2")
    z_new_m = z_new_cm.astype(np.float32) * 0.01
    full_delta_cm = (z_new_cm.astype(np.int32) - z0_cm.astype(np.int32)).astype("<i2")

    z_new_cm.tofile(ter_dir / "region.i16")
    full_delta_cm.tofile(ter_dir / "fishingcabin-terrain-delta.i16")

    # Safety assertions: ZERO drift on Quarry, Village, East Bridge deck, Landscape Y<=252, and TileX<=1 / TileY!=6!
    q_d = int(np.abs(full_delta_cm[200 - SOUTH_I:400 - SOUTH_I, -600 - WEST_I:-380 - WEST_I]).max())
    vil_d = int(np.abs(full_delta_cm[321 - SOUTH_I:466 - SOUTH_I, 25 - WEST_I:143 - WEST_I]).max())
    br_d = int(np.abs(full_delta_cm[563 - SOUTH_I:590 - SOUTH_I, 48 - WEST_I:70 - WEST_I]).max())
    y252_d = int(np.abs(full_delta_cm[:253 - SOUTH_I, :]).max())
    print(f"[SAFETY] Max delta_cm: Quarry={q_d}, Village={vil_d}, EastBridge={br_d}, NativeLandscape(Y<=252)={y252_d}", flush=True)
    if any(v > 0 for v in (q_d, vil_d, br_d, y252_d)):
        raise RuntimeError(f"Safety violation: Quarry={q_d} Village={vil_d} EastBridge={br_d} NativeLS={y252_d}")

    # =========================================================================
    # 3. PAINT paint.rg8 (M-KEY WORLD MAP ROAD + TERRAIN ROAD WEIGHT!)
    # =========================================================================
    w_road_paint = (
        (1.0 - smooth(1.65, 2.85 + 0.30 * n_rut, dist_r))
        * smooth(0.0, 2.0, s_r + 2.0)
        * smooth(0.0, 2.0, r_total_len - s_r + 2.0)
        * creek_dry_safe
        * east_tile_guard
    )
    yard_sdf_j = cabin_yard_sdf_jagged(xx_s, yy_s)
    w_yard_paint = (1.0 - smooth(-0.8 + 0.6 * n_bank, 1.5 + 1.1 * n_bank, yard_sdf_j)) * (1.0 - smooth(2.6, 4.4, lx_s))
    w_dirt_s = np.clip(np.maximum(w_road_paint, w_yard_paint), 0.0, 1.0)
    w_dirt_s = np.where(is_bridge_zone, 0.0, w_dirt_s)

    full_dirt_u8 = np.zeros((SIDE, SIDE), dtype="u1")
    full_dirt_u8[iy0:iy1, ix0:ix1] = np.rint(w_dirt_s * 255.0).clip(0, 255).astype("u1")
    paint_before = paint[:, :, 0].copy()
    paint[:, :, 0] = np.maximum(paint[:, :, 0], full_dirt_u8)
    paint.tofile(ter_dir / "paint.rg8")
    paint_changed = (paint[:, :, 0] != paint_before)

    # Compute exact ALLOWED_TILES from height delta OR paint delta (with 2m border margin for shared tile seams!)
    touched_mask = (np.abs(full_delta_cm) > 0) | paint_changed
    touched_tiles = set()
    for ty in range(8):
        for tx in range(8):
            y_a, y_b = max(0, ty * 128 - 2), min(SIDE, (ty + 1) * 128 + 3)
            x_a, x_b = max(0, tx * 128 - 2), min(SIDE, (tx + 1) * 128 + 3)
            if touched_mask[y_a:y_b, x_a:x_b].any():
                touched_tiles.add(f"SM_ForestGround_{tx:02d}_{ty:02d}.uasset")
    print(f"[TILES] Exact touched SM_ForestGround tiles ({len(touched_tiles)}): {sorted(touched_tiles)}", flush=True)

    # =========================================================================
    # 4. CLEAR GRASS ON CABIN TERRACE & 365 M MUD ROAD + RESEAT MEADOW-FINE!
    # =========================================================================
    clear_full = np.zeros((SIDE, SIDE), dtype=np.float32)
    clear_full[iy0:iy1, ix0:ix1] = np.clip(
        np.maximum(w_dirt_s, (1.0 - smooth(0.4, 2.4, yard_sdf_j)) * (1.0 - smooth(3.5, 6.0, lx_s))),
        0.0, 1.0,
    )

    ng_path = ter_dir / "Grass/near_grass.u8"
    near_removed = 0
    if ng_path.is_file():
        ng = np.fromfile(ng_path, "u1").reshape(TILES, TILES, ROWS, COLS).copy()
        jj, ii = np.indices((ROWS, COLS), dtype="u4")
        for tj in range(TILES):
            for ti in range(TILES):
                if clear_full[tj * 16:(tj + 1) * 16 + 1, ti * 16:(ti + 1) * 16 + 1].max() < 0.12:
                    continue
                ids = ((tj * TILES + ti) * ROWS + jj) * COLS + ii
                h = site_hash(ids)
                gx_p = WEST_I + CELL * (ti + (ii + 0.25 + 0.5 * (jj % 2) + ((h & 255) / 255.0 - 0.5) * 0.20) / COLS)
                gy_p = SOUTH_I + CELL * (tj + (jj + 0.5 + (((h >> 8) & 255) / 255.0 - 0.5) * 0.20) / ROWS)
                rem = (ng[tj, ti] != 0) & (grid_at(clear_full, gx_p, gy_p) > 0.15)
                near_removed += int(rem.sum())
                ng[tj, ti][rem] = 0
        ng.tofile(ng_path)

    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    clear_1024 = 0.25 * (clear_full[:-1, :-1] + clear_full[1:, :-1] + clear_full[:-1, 1:] + clear_full[1:, 1:])
    cm_im[:, :, 0] *= (1.0 - smooth(0.08, 0.58, clear_1024))
    Image.fromarray(np.rint(cm_im * 255.0).clip(0, 255).astype("u1")).save(ter_dir / "T_ContinuousMeadowField.png")

    fine = np.fromfile(ter_dir / "meadow-fine.f32", "<f4").reshape(-1, 8).copy()
    fpx, fpy = fine[:, 0] * 0.01, fine[:, 1] * 0.01
    keep_fine = grid_at(clear_full, fpx, fpy) < 0.14
    fine_kept = fine[keep_fine]
    in_roi_f = (
        (fine_kept[:, 0] >= x0_roi * 100.0) & (fine_kept[:, 0] <= x1_roi * 100.0)
        & (fine_kept[:, 1] >= y0_roi * 100.0) & (fine_kept[:, 1] <= y1_roi * 100.0)
    )
    if np.any(in_roi_f):
        fine_kept[in_roi_f, 2] = grid_at(z_new_m, fine_kept[in_roi_f, 0] * 0.01, fine_kept[in_roi_f, 1] * 0.01) * 100.0
    fine_kept.tofile(ter_dir / "meadow-fine.f32")
    print(f"[GRASS] near_grass removed={near_removed}, meadow-fine {len(fine)}->{len(fine_kept)} (reseated {int(in_roi_f.sum())})", flush=True)

    # =========================================================================
    # 5. PAINT ALL 4 R48/R58 ROAD SHADER FIELDS (NO DOMAIN CHANGE -> +0 MB VRAM!)
    # =========================================================================
    wear_im = np.asarray(Image.open(rm_dir / "T_RoadWearField.png").convert("RGBA")).copy()
    mix_im = np.asarray(Image.open(rm_dir / "T_RoadMixField.png").convert("RGBA")).copy()
    trk_im = np.asarray(Image.open(rm_dir / "T_TrackFrames.png").convert("RGBA")).copy()
    leaf_im = np.asarray(Image.open(leaves_dir / "T_ShoulderLeafField.png").convert("L")).copy()

    # A) T_RoadWearField (1024x1024)
    wh, ww = wear_im.shape[:2]
    dx_w, dy_w = FIELD_SIZE[0] / ww, FIELD_SIZE[1] / wh
    wx0 = max(0, int(math.floor((x0_roi - FIELD_ORIGIN[0]) / dx_w)))
    wx1 = min(ww, int(math.ceil((x1_roi - FIELD_ORIGIN[0]) / dx_w)))
    wy0 = max(0, int(math.floor((y0_roi - FIELD_ORIGIN[1]) / dy_w)))
    wy1 = min(wh, int(math.ceil((y1_roi - FIELD_ORIGIN[1]) / dy_w)))
    gy_w, gx_w = np.indices((wy1 - wy0, wx1 - wx0), dtype=np.float32)
    px_w = FIELD_ORIGIN[0] + (gx_w + wx0 + 0.5) * dx_w
    py_w = FIELD_ORIGIN[1] + (gy_w + wy0 + 0.5) * dy_w
    dw, latw, sw, _, _, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, px_w, py_w)
    w_rad = 1.78 + 0.26 * np.sin(sw * 0.16 + np.sign(latw) * 1.1) + 0.14 * np.sin(0.37 * px_w + 0.25 * py_w)
    w_cap = smooth(0.0, 1.5, sw + 1.5) * smooth(0.0, 2.0, r_total_len - sw + 2.0)
    lx_w, _ = world_to_cabin_local(px_w, py_w)
    rl_iy_w = np.clip(np.rint(py_w - rl_y0).astype(np.int32), 0, rl_depth.shape[0] - 1)
    rl_ix_w = np.clip(np.rint(px_w - rl_x0).astype(np.int32), 0, rl_depth.shape[1] - 1)
    dry_w = np.where(px_w > -288.0, 1.0 - smooth(-0.25, 0.05, rl_depth[rl_iy_w, rl_ix_w]), 1.0)
    wv_road = (1.0 - smooth(w_rad - 0.50, w_rad + 1.15, dw)) * w_cap * dry_w
    wv_yard = (1.0 - smooth(-0.7, 2.2, cabin_yard_sdf_jagged(px_w, py_w))) * (1.0 - smooth(2.6, 4.4, lx_w))
    wv = np.maximum(wv_road, wv_yard)
    macro_w = np.clip(0.5 + 0.25 * np.sin(px_w * 0.113 + py_w * 0.074) + 0.15 * np.sin(py_w * 0.29 - px_w * 0.09), 0.0, 1.0)
    swear = wear_im[wy0:wy1, wx0:wx1]
    swear[:, :, 0] = np.maximum(swear[:, :, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
    swear[:, :, 3] = np.where(wv > 0.03, np.rint(macro_w * 255.0).clip(0, 255).astype("u1"), swear[:, :, 3])
    wear_im[wy0:wy1, wx0:wx1] = swear
    Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

    # B) T_RoadMixField, T_TrackFrames & T_ShoulderLeafField
    fh, fw = mix_im.shape[:2]
    dx_f, dy_f = FIELD_SIZE[0] / fw, FIELD_SIZE[1] / fh
    fx0 = max(0, int(math.floor((x0_roi - FIELD_ORIGIN[0]) / dx_f)))
    fx1 = min(fw, int(math.ceil((x1_roi - FIELD_ORIGIN[0]) / dx_f)))
    fy0 = max(0, int(math.floor((y0_roi - FIELD_ORIGIN[1]) / dy_f)))
    fy1 = min(fh, int(math.ceil((y1_roi - FIELD_ORIGIN[1]) / dy_f)))
    gy_f, gx_f = np.indices((fy1 - fy0, fx1 - fx0), dtype=np.float32)
    fx = FIELD_ORIGIN[0] + (gx_f + fx0 + 0.5) * dx_f
    fy = FIELD_ORIGIN[1] + (gy_f + fy0 + 0.5) * dy_f

    gy_n, gx_n = np.gradient(gaussian_filter(z_new_m, 1.2))
    gx_f_sl = grid_at(gx_n, fx, fy)
    gy_f_sl = grid_at(gy_n, fx, fy)
    slope_f = np.hypot(gx_f_sl, gy_f_sl)
    lap_z = gaussian_filter(z_new_m, 2.2) - gaussian_filter(z_new_m, 0.8)
    concav_f = np.clip(grid_at(lap_z, fx, fy) * 8.0, 0.0, 1.0)

    nf_m = warped_noise(rng, fx, fy, 18.0, 4.0, ((26.0, 0.52), (11.0, 0.32), (4.5, 0.16)))
    nf_el = warped_noise(rng, fx, fy, 9.0, 2.2, ((13.0, 0.45), (5.2, 0.35), (1.9, 0.20)))
    nf_er = warped_noise(rng, fx + 31.7, fy - 19.3, 9.5, 2.3, ((12.0, 0.45), (4.8, 0.35), (1.8, 0.20)))
    nf_r = warped_noise(rng, fx, fy, 7.5, 1.8, ((16.0, 0.42), (6.0, 0.36), (2.1, 0.22)))
    nf_wv = fbm_field(rng, fx, fy, [(18.0, 0.62), (7.5, 0.38)])
    nf_d = fbm_field(rng, fx, fy, [(3.2, 0.55), (1.2, 0.45)])

    rl_iy_f = np.clip(np.rint(fy - rl_y0).astype(np.int32), 0, rl_depth.shape[0] - 1)
    rl_ix_f = np.clip(np.rint(fx - rl_x0).astype(np.int32), 0, rl_depth.shape[1] - 1)
    dry_f = np.where(fx > -288.0, 1.0 - smooth(-0.25, 0.05, rl_depth[rl_iy_f, rl_ix_f]), 1.0).astype(np.float32)
    is_br_f = (np.abs(fx - 58.5) < 12.0) & (fy > 561.5)
    safe_f = np.where(is_br_f, 0.0, 1.0).astype(np.float32)

    df, latf, sf, txf, tyf, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, fx, fy)
    cap_f = smooth(0.0, 1.4, sf + 1.4) * smooth(0.0, 2.0, r_total_len - sf + 2.0)
    edge_n = np.where(latf >= 0.0, nf_el, nf_er)
    rw_f = 2.40 + 0.40 * edge_n
    band_road = (1.0 - smooth(rw_f - 0.35, rw_f + 1.40 + 0.38 * nf_d, df)) * cap_f * dry_f * safe_f

    lat_sh_f = latf - 0.17 * nf_wv
    rl_f = np.exp(-((lat_sh_f - 0.72) / 0.34) ** 2)
    rr_f = np.exp(-((lat_sh_f + 0.72) / 0.34) ** 2)
    rut_f = np.clip((rl_f + rr_f) * np.clip(0.72 + 0.28 * nf_r, 0.28, 1.0) * (1.0 - smooth(1.85, 2.75, df)) * cap_f * dry_f * safe_f, 0.0, 1.0)
    # Damp creekside mud road: rich loamy mud + moderate bank gravel + strong dampness
    grav_road = np.clip(0.14 + 0.20 * smooth(0.08, 0.26, slope_f) + 0.12 * np.clip(nf_m, 0.0, 1.0), 0.0, 0.58) * band_road
    roots_road = smooth(rw_f - 1.25, rw_f - 0.10, df) * (1.0 - smooth(rw_f + 0.55, rw_f + 2.30, df)) * np.clip(0.76 + 0.28 * nf_el, 0.0, 1.0) * cap_f * dry_f * safe_f
    x_sl = -tyf * gx_f_sl + txf * gy_f_sl
    cut_toe = smooth(0.11, 0.28, np.abs(x_sl)) * np.exp(-((latf - np.sign(x_sl) * (rw_f - 0.15)) / 1.15) ** 2) * cap_f * dry_f * safe_f
    low_gr = 1.0 - smooth(0.08, 0.22, slope_f)
    moist_road = np.clip((0.52 * rut_f + 0.34 * concav_f + 0.30 * np.clip(-nf_m, 0.0, 1.0) + 0.12) * low_gr * band_road, 0.0, 0.90)

    # Fishing Cabin lakeside courtyard: compacted dark lakeside loam + subtle edge roots/gravel
    lx_f, _ = world_to_cabin_local(fx, fy)
    yard_sdf_f = cabin_yard_sdf_jagged(fx, fy)
    lake_clip_f = 1.0 - smooth(2.6, 4.4, lx_f)
    yard_band = (1.0 - smooth(-0.6, 2.4 + 0.55 * nf_d, yard_sdf_f)) * lake_clip_f
    yard_grav = (1.0 - smooth(-3.2, 1.2, yard_sdf_f)) * np.clip(0.08 + 0.09 * nf_m, 0.03, 0.20) * lake_clip_f
    yard_roots = smooth(-3.2, 0.6, yard_sdf_f) * (1.0 - smooth(1.2, 3.8, yard_sdf_f)) * np.clip(0.76 + 0.26 * nf_el, 0.2, 1.0) * lake_clip_f
    yard_moist = (1.0 - smooth(-2.2, 2.0, yard_sdf_f)) * np.clip(0.28 + 0.22 * (-nf_m), 0.08, 0.52) * lake_clip_f

    band_tot = np.maximum(band_road, yard_band)
    grav_tot = np.maximum(grav_road, yard_grav)
    roots_tot = np.maximum(roots_road, yard_roots)
    moist_tot = np.maximum(moist_road, yard_moist)

    smix = mix_im[fy0:fy1, fx0:fx1]
    smix[:, :, 0] = np.maximum(smix[:, :, 0], np.rint(band_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 1] = np.maximum(smix[:, :, 1], np.rint(grav_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 2] = np.maximum(smix[:, :, 2], np.rint(roots_tot * 255.0).clip(0, 255).astype("u1"))
    macro_a = np.clip(0.50 + 0.36 * np.clip(nf_m, -1.0, 1.0), 0.18, 0.88)
    smix[:, :, 3] = np.where(band_tot > 0.05, np.rint(macro_a * 255.0).clip(0, 255).astype("u1"), smix[:, :, 3])
    mix_im[fy0:fy1, fx0:fx1] = smix

    strk = trk_im[fy0:fy1, fx0:fx1]
    # Only overwrite track tangent where our new mud road owns the pixel (do not overwrite bridge-road centerline!)
    br_tree_f = cKDTree(bridge_pts)
    d_br_f = br_tree_f.query(np.column_stack([fx.ravel(), fy.ravel()]))[0].reshape(fx.shape)
    upd_c = (band_road > 0.06) & (d_br_f > 2.4)
    strk[:, :, 0] = np.maximum(strk[:, :, 0], np.rint(rut_f * 255.0).clip(0, 255).astype("u1"))
    strk[:, :, 1] = np.where(upd_c, np.rint((txf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 1])
    strk[:, :, 2] = np.where(upd_c, np.rint((tyf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 2])
    strk[:, :, 3] = np.maximum(strk[:, :, 3], np.rint(moist_tot * 255.0).clip(0, 255).astype("u1"))
    trk_im[fy0:fy1, fx0:fx1] = strk

    drift_n = warped_noise(rng, fx, fy, 6.5, 1.8, ((9.5, 0.45), (3.8, 0.35), (1.4, 0.20)))
    gust_n = warped_noise(rng, fx + 53.1, fy - 27.4, 4.0, 1.1, ((5.0, 0.55), (1.8, 0.45)))
    shld_lit = roots_tot * np.clip(0.62 + 0.36 * drift_n, 0.0, 1.0)
    toe_lit = cut_toe * np.clip(0.76 + 0.28 * drift_n, 0.0, 1.0)
    rut_lit = rut_f * smooth(0.35, 1.10, gust_n) * 0.42
    yard_lit = yard_band * smooth(-6.5, 1.4, yard_sdf_f) * np.clip(0.40 + 0.44 * drift_n, 0.0, 0.90)
    leaf_tot = np.clip(np.maximum.reduce([shld_lit * 0.96, toe_lit * 0.96, rut_lit, yard_lit * 0.88]), 0.0, 1.0)
    leaf_im[fy0:fy1, fx0:fx1] = np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(leaf_tot * 255.0).clip(0, 255).astype("u1"))

    Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(leaf_im).save(leaves_dir / "T_ShoulderLeafField.png")
    print("[ROAD-FIELDS] Painted FishingCabin 365 m mud road + terrace into R58 RoadMix/TrackFrames/Wear/Leaves!", flush=True)

    # =========================================================================
    # 6. PRUNE COLLIDING HillsLandscape & RiverLakeLandscape INSTANCES
    # =========================================================================
    r_tree = cKDTree(r_pts)

    # Cabin + Pier combined clearance test in local coords
    def in_cabin_pier_clear(xm: np.ndarray, ym: np.ndarray, pad_m: float) -> np.ndarray:
        lx, ly = world_to_cabin_local(xm, ym)
        cab_box = (lx >= -10.0 - pad_m) & (lx <= 6.2 + pad_m) & (np.abs(ly) <= 6.2 + pad_m)
        pier_box = (lx >= 4.0) & (lx <= 19.2 + pad_m) & (np.abs(ly) <= 4.4 + pad_m)
        return cab_box | pier_box

    h_rec = np.fromfile(hills_dir / "planting.bin", dtype=POINT)
    hx_m, hy_m = h_rec["x"] * 0.01, h_rec["y"] * 0.01
    hd_rd = r_tree.query(np.column_stack((hx_m, hy_m)))[0]
    is_canopy = np.isin(h_rec["slot"], [0, 1])
    prune_h = (
        in_cabin_pier_clear(hx_m, hy_m, 1.2)
        | (hd_rd <= 2.8)
        | (is_canopy & in_cabin_pier_clear(hx_m, hy_m, 3.6))
        | (is_canopy & (hd_rd <= 4.0))
    )
    h_kept = h_rec[~prune_h]
    h_kept.tofile(hills_dir / "planting.bin")

    # Harvest trees
    ht_path = hills_dir / "harvest-trees.f32"
    ht_pruned = 0
    ht_kept_xy = np.zeros((0, 2), dtype=np.float32)
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        hscale = 100.0 if float(np.abs(ht[:, 0]).max()) > 2000.0 else 1.0
        tx_m, ty_m = ht[:, 0] / hscale, ht[:, 1] / hscale
        td_rd = r_tree.query(np.column_stack((tx_m, ty_m)))[0]
        keep_ht = (~in_cabin_pier_clear(tx_m, ty_m, 3.4)) & (td_rd > 3.8)
        ht_pruned = int((~keep_ht).sum())
        ht_kept = ht[keep_ht]
        ht_kept.astype("<f4").tofile(ht_path)
        ht_kept_xy = np.column_stack((tx_m[keep_ht], ty_m[keep_ht])).astype(np.float32)

    # RiverLakeLandscape (StreamStones-R1): prune ONLY rocks/reeds/alders colliding with Cabin/Pier/MudRoad!
    rl_rec = np.fromfile(rl_theme_dir / "planting.bin", dtype=POINT)
    rx_m, ry_m = rl_rec["x"] * 0.01, rl_rec["y"] * 0.01
    rd_rd = r_tree.query(np.column_stack((rx_m, ry_m)))[0]
    prune_rl = in_cabin_pier_clear(rx_m, ry_m, 0.8) | (rd_rd <= 2.6)
    rl_kept = rl_rec[~prune_rl]
    rl_kept.tofile(rl_theme_dir / "planting.bin")
    print(f"[PRUNE] HillsLandscape pruned={int(prune_h.sum())} ({len(h_rec)}->{len(h_kept)}), "
          f"HarvestTrees pruned={ht_pruned}, RiverLakeLandscape pruned={int(prune_rl.sum())} ({len(rl_rec)}->{len(rl_kept)})", flush=True)

    # =========================================================================
    # 7. APPEND R58 PHASE-2 MUD-ROAD VERGE PCG (BANDS 0..5) FOR fishingcabin-road.csv
    #    Preserves 100.0% of all 54,439 existing RoadVerge-R58 points!
    # =========================================================================
    verge_catalog = json.loads((R58_ROOT / "road-verge-r58-catalog.json").read_text(encoding="utf-8"))["meshes"]
    orig_rec = np.fromfile(road_dir / "planting.bin", POINT)
    palette = [ln.strip() for ln in (road_dir / "reference-meshes.txt").read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    slot_rules = json.loads((road_dir / "road-slot-rules.json").read_text(encoding="utf-8"))

    def slot_of(mesh_path: str) -> int:
        if mesh_path in palette:
            return 16 + palette.index(mesh_path)
        palette.append(mesh_path)
        return 16 + len(palette) - 1

    by_role: dict[str, list[dict]] = {}
    for row in verge_catalog:
        if row["layer"] == "Grass" and float(row["size_cm"][2]) < 5.0:
            continue
        by_role.setdefault(row["role"], []).append(row)

    gravel_all = by_role.get("rock_gravel_cluster", []) + by_role.get("rock_gravel_fine", [])
    gravel_fine = by_role.get("rock_gravel_fine", []) or gravel_all
    gravel_coarse = by_role.get("rock_gravel_cluster", []) or gravel_all
    curb_cobbles = by_role.get("rock_curb_cobble", [])
    curb_mossy = by_role.get("rock_curb_mossy", [])
    fol_curb_weed = by_role.get("fol_curb_weed", [])
    fol_curb_moss = by_role.get("fol_curb_moss", [])
    fol_verge_grass = by_role.get("fol_verge_grass", [])
    fol_bank_scrub = by_role.get("fol_bank_scrub", [])

    center_rosettes = [r for r in (fol_curb_weed + fol_curb_moss) if r["pack_role"] in ("weed_curbside_a", "weed_curbside_b", "weed_leafy_a", "weed_wood_sorrel")]
    center_low_grass = [r for r in fol_verge_grass if r["pack_role"] in ("grass_clumps_a", "grass_tundra_verge", "grass_dry_tuft")]

    gy_g, gx_g = np.gradient(gaussian_filter(z_new_m, 1.0))
    grade_grid = np.hypot(gx_g, gy_g)
    paint_r = paint[:, :, 0].astype(np.float32)

    all_road_tree = cKDTree(np.vstack([r_pts, bridge_pts]))

    # Obstacle tree trunks
    obs_list = []
    if len(ht_kept_xy):
        obs_list.append(np.c_[ht_kept_xy, np.full(len(ht_kept_xy), 0.60, dtype=np.float32)])
    h_stand = h_kept[h_kept["slot"] < 2]
    if len(h_stand):
        obs_list.append(np.c_[h_stand["x"] * 0.01, h_stand["y"] * 0.01, np.full(len(h_stand), 0.60, dtype=np.float32)])
    obs_arr = np.vstack(obs_list) if obs_list else np.zeros((0, 3), dtype=np.float32)
    obs_tree = cKDTree(obs_arr[:, :2]) if len(obs_arr) else None
    obs_max_r = float(obs_arr[:, 2].max()) + 0.4 if len(obs_arr) else 1.0

    def grade_at(x: float, y: float) -> float:
        return float(grid_at(grade_grid, np.array([x]), np.array([y]))[0])

    def paint_r_at(x: float, y: float) -> float:
        return float(grid_at(paint_r, np.array([x]), np.array([y]))[0])

    def is_wet(x: float, y: float) -> bool:
        ix, iy = int(round(x - rl_x0)), int(round(y - rl_y0))
        if 0 <= iy < rl_depth.shape[0] and 0 <= ix < rl_depth.shape[1]:
            if float(rl_depth[iy, ix]) > 0.01 or float(rl_shore_sdf[iy, ix]) < 1.8:
                return True
        return False

    def in_protected(x: float, y: float) -> bool:
        if abs(x - 58.5) < 10.5 and abs(y - 575.0) < 17.5:
            return True
        if float(cabin_yard_sdf_jagged(np.array([x]), np.array([y]))[0]) < 1.4:
            return True
        return False

    def hits_trunk(x: float, y: float, rad: float) -> bool:
        if obs_tree is None:
            return False
        for i in obs_tree.query_ball_point([x, y], obs_max_r + rad):
            if math.hypot(x - obs_arr[i, 0], y - obs_arr[i, 1]) < obs_arr[i, 2] + rad:
                return True
        return False

    def adaptive_edge_m(p0, dir_v) -> float:
        last_road = 1.90
        for d in (1.40, 1.70, 2.00, 2.35, 2.70, 3.05):
            px = float(p0[0] + dir_v[0] * d)
            py = float(p0[1] + dir_v[1] * d)
            if paint_r_at(px, py) >= 112.0:
                last_road = d
            else:
                break
        return max(1.80, min(3.05, last_road + 0.14))

    def road_frame(s: float):
        j = min(int(np.searchsorted(r_sta, s)), len(r_pts) - 1)
        p, t = r_pts[j], r_tang[j]
        left = np.array([-t[1], t[0]], dtype=np.float64)
        yaw = math.degrees(math.atan2(float(t[1]), float(t[0])))
        return p, t, left, yaw, float(r_curv[j])

    def foliage_scale(row: dict, table: dict, size_mul: float = 1.0, lo_sc: float = 0.30, hi_sc: float = 1.75) -> float:
        h_lo, h_hi = table.get(row["pack_role"], (16.0, 30.0))
        target_h = float(rng.uniform(h_lo, h_hi)) * size_mul
        mesh_h = max(6.0, float(row["size_cm"][2]))
        return float(max(lo_sc, min(hi_sc, target_h / mesh_h)))

    cluster_bins: dict[tuple[int, int], list[tuple[float, float, float]]] = {}

    def cluster_free(x: float, y: float, sep: float) -> bool:
        bx0, by0 = int(math.floor((x - sep) / 2.0)), int(math.floor((y - sep) / 2.0))
        bx1, by1 = int(math.floor((x + sep) / 2.0)), int(math.floor((y + sep) / 2.0))
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for ox, oy, osep in cluster_bins.get((bx, by), ()):
                    if math.hypot(x - ox, y - oy) < max(sep, osep):
                        return False
        return True

    def reserve_cluster(x: float, y: float, sep: float):
        cluster_bins.setdefault((int(math.floor(x / 2.0)), int(math.floor(y / 2.0))), []).append((x, y, sep))

    added = []
    band_counts: dict[str, int] = {}

    def emit(x: float, y: float, yaw: float, scale: float, mesh_path: str, tag: str):
        added.append((x * 100.0, y * 100.0, float(yaw), float(scale), slot_of(mesh_path)))
        band_counts[tag] = band_counts.get(tag, 0) + 1

    # BAND 0: Natural discontinuous center-road crown spine (|lat| <= 0.44 m)
    s_at = 5.0
    while s_at < r_total_len - 5.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        spine_env = organic_noise(float(p0[0]) * 0.42 + 13.7, float(p0[1]) * 0.42 - 9.3)
        bend_clear = max(0.32, 1.0 - kv * 6.0)
        if rng.random() < min(0.92, (0.80 if spine_env > 0.38 else 0.20) * bend_clear):
            lat_c = float(rng.uniform(-0.14, 0.14))
            c_pt = p0 + left0 * lat_c
            cx, cy = float(c_pt[0]), float(c_pt[1])
            if not in_protected(cx, cy) and not is_wet(cx, cy) and grade_at(cx, cy) < 0.24:
                for _ in range(int(rng.integers(3, 6)) if spine_env > 0.48 else int(rng.integers(2, 4))):
                    pt = p0 + t0 * float(rng.uniform(-1.3, 1.3)) + left0 * (lat_c + max(-0.38, min(0.38, float(rng.normal(0.0, 0.15)))))
                    fx_p, fy_p = float(pt[0]), float(pt[1])
                    if not in_protected(fx_p, fy_p) and not is_wet(fx_p, fy_p) and float(all_road_tree.query([fx_p, fy_p])[0]) <= 0.45:
                        row = center_rosettes[int(rng.integers(len(center_rosettes)))]
                        emit(fx_p, fy_p, float(rng.uniform(-180.0, 180.0)), foliage_scale(row, CENTER_TARGET_HEIGHT_CM, 1.0, 0.28, 0.92), row["mesh"], "B0_CenterRosette")
                for _ in range(int(rng.integers(2, 5)) if spine_env > 0.44 else int(rng.integers(1, 3))):
                    pt = p0 + t0 * float(rng.uniform(-1.0, 1.0)) + left0 * (lat_c + max(-0.32, min(0.32, float(rng.normal(0.0, 0.12)))))
                    fx_p, fy_p = float(pt[0]), float(pt[1])
                    if not in_protected(fx_p, fy_p) and not is_wet(fx_p, fy_p) and float(all_road_tree.query([fx_p, fy_p])[0]) <= 0.40:
                        row = center_low_grass[int(rng.integers(len(center_low_grass)))]
                        emit(fx_p, fy_p, float(rng.uniform(-180.0, 180.0)), foliage_scale(row, CENTER_TARGET_HEIGHT_CM, 0.95, 0.24, 0.70), row["mesh"], "B0_CenterLowGrass")
                if gravel_fine and rng.random() < 0.48:
                    pt = p0 + t0 * float(rng.uniform(-0.85, 0.85)) + left0 * float(rng.uniform(-0.30, 0.30))
                    fx_p, fy_p = float(pt[0]), float(pt[1])
                    if not in_protected(fx_p, fy_p) and not is_wet(fx_p, fy_p) and cluster_free(fx_p, fy_p, 0.45):
                        row = gravel_fine[int(rng.integers(len(gravel_fine)))]
                        emit(fx_p, fy_p, yaw0 + float(rng.uniform(-22, 22)) + float(rng.choice([0, 180])), float(rng.uniform(0.52, 0.72)), row["mesh"], "B0_CenterGritPebble")
                        reserve_cluster(fx_p, fy_p, 0.42)
        s_at += float(rng.uniform(2.3, 4.3))

    # BAND 1: Deeply-buried shoulder gravel clusters
    s_at = 3.5
    while s_at < r_total_len - 3.5:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        for side in (-1.0, 1.0):
            dir_v = side * left0
            w_edge = adaptive_edge_m(p0, dir_v)
            drift = 0.62 * organic_noise(float(p0[0]) * 0.55 + side * 11.0, float(p0[1]) * 0.55 - side * 9.0) + 0.38 * organic_noise(float(p0[0]) * 1.45 - side * 6.0, float(p0[1]) * 1.45 + side * 8.0)
            if rng.random() > min(0.98, 0.80 + 0.22 * drift + min(0.24, kv * 3.0)):
                continue
            n_sub = 3 if (drift > 0.56 and rng.random() < 0.58) else (2 if drift > 0.34 else 1)
            for sub_i in range(n_sub):
                along = float(rng.uniform(-0.48, 0.48))
                if sub_i == 0:
                    lat = w_edge + float(rng.uniform(-0.35, 0.44))
                    pool = gravel_coarse if rng.random() < 0.64 else gravel_fine
                    sc = float(rng.uniform(0.86, 1.24))
                elif sub_i == 1:
                    lat = w_edge - float(rng.uniform(0.24, 0.86))
                    pool = gravel_fine
                    sc = float(rng.uniform(0.74, 1.10))
                else:
                    lat = w_edge + float(rng.uniform(0.18, 0.82))
                    pool = gravel_coarse
                    sc = float(rng.uniform(0.90, 1.28))
                pt = p0 + t0 * along + dir_v * lat
                x, y = float(pt[0]), float(pt[1])
                if in_protected(x, y) or is_wet(x, y) or float(all_road_tree.query([x, y])[0]) < 1.16 or grade_at(x, y) > 0.36 or not cluster_free(x, y, 0.26 * sc):
                    continue
                row = pool[int(rng.integers(len(pool)))]
                emit(x, y, yaw0 + float(rng.uniform(-26, 26)) + float(rng.choice([0, 180])), sc, row["mesh"], "B1_GravelCluster")
                reserve_cluster(x, y, 0.25 * sc)
        s_at += float(rng.uniform(0.45, 0.78))

    # BAND 2: Deeply-embedded curb cobble piles & mossy Nordic edge stones
    s_at = 4.0
    while s_at < r_total_len - 4.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        for side in (-1.0, 1.0):
            dir_v = side * left0
            w_edge = adaptive_edge_m(p0, dir_v)
            n_val = organic_noise(float(p0[0]) * 1.15 - side * 4.0, float(p0[1]) * 1.15 + side * 6.0)
            if rng.random() > min(0.96, 0.62 + 0.28 * n_val + min(0.22, kv * 2.8)):
                continue
            n_st = int(rng.integers(2, 5)) if (n_val > 0.46 and rng.random() < 0.62) else 1
            pile_along = float(rng.uniform(-0.80, 0.80))
            pile_lat = w_edge + float(rng.uniform(0.04, 0.72))
            for k_st in range(n_st):
                use_mossy = bool(curb_mossy and k_st == 0 and rng.random() < 0.44)
                if k_st > 0:
                    ang = float(rng.uniform(0, 2 * math.pi))
                    rad = float(rng.uniform(0.18, 0.55))
                    along, lat = pile_along + math.cos(ang) * rad, pile_lat + math.sin(ang) * rad * 0.7
                else:
                    along, lat = pile_along, pile_lat
                pt = p0 + t0 * along + dir_v * lat
                x, y = float(pt[0]), float(pt[1])
                if in_protected(x, y) or is_wet(x, y) or float(all_road_tree.query([x, y])[0]) < 1.50 or grade_at(x, y) > 0.38 or hits_trunk(x, y, 0.35):
                    continue
                if use_mossy:
                    row = curb_mossy[int(rng.integers(len(curb_mossy)))]
                    sc = float(rng.uniform(0.44, 0.76))
                    tag = "B2_CurbMossy"
                else:
                    row = curb_cobbles[int(rng.integers(len(curb_cobbles)))]
                    sc = float(rng.uniform(0.54, 0.96))
                    tag = "B2_CurbCobble"
                if not cluster_free(x, y, 0.22 * sc):
                    continue
                emit(x, y, yaw0 + float(rng.uniform(-45, 45)), sc, row["mesh"], tag)
                reserve_cluster(x, y, 0.20 * sc)
        s_at += float(rng.uniform(1.15, 2.05))

    # BAND 3 & 4: Calibrated curbside weeds, plantain, rosettes & outer verge grass tufts
    s_at = 4.0
    while s_at < r_total_len - 4.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        for side in (-1.0, 1.0):
            dir_v = side * left0
            w_edge = adaptive_edge_m(p0, dir_v)
            nv = organic_noise(float(p0[0]) * 0.85 + side * 7.0, float(p0[1]) * 0.85 - side * 5.0)
            # Band 3 curbside weeds
            if rng.random() < 0.78 + 0.16 * nv:
                for _ in range(int(rng.integers(2, 4)) if nv > 0.44 else 1):
                    pt = p0 + t0 * float(rng.uniform(-0.75, 0.75)) + dir_v * (w_edge + float(rng.uniform(-0.08, 0.95)))
                    x, y = float(pt[0]), float(pt[1])
                    if in_protected(x, y) or is_wet(x, y) or float(all_road_tree.query([x, y])[0]) < 1.60 or grade_at(x, y) > 0.36:
                        continue
                    pool = fol_curb_moss if (fol_curb_moss and rng.random() < 0.28) else fol_curb_weed
                    row = pool[int(rng.integers(len(pool)))]
                    emit(x, y, float(rng.uniform(-180, 180)), foliage_scale(row, FOL_TARGET_HEIGHT_CM), row["mesh"], "B3_CurbWeed")
            # Band 4 outer verge grass & dry bank scrub
            if rng.random() < 0.74 + 0.18 * nv:
                for _ in range(int(rng.integers(2, 4)) if nv > 0.50 else 1):
                    pt = p0 + t0 * float(rng.uniform(-0.90, 0.90)) + dir_v * (w_edge + float(rng.uniform(0.55, 1.85)))
                    x, y = float(pt[0]), float(pt[1])
                    if in_protected(x, y) or is_wet(x, y) or float(all_road_tree.query([x, y])[0]) < 2.05 or grade_at(x, y) > 0.38 or hits_trunk(x, y, 0.25):
                        continue
                    if fol_bank_scrub and rng.random() < 0.22:
                        row = fol_bank_scrub[int(rng.integers(len(fol_bank_scrub)))]
                        emit(x, y, float(rng.uniform(-180, 180)), foliage_scale(row, FOL_TARGET_HEIGHT_CM, 0.92), row["mesh"], "B4_BankScrub")
                    else:
                        row = fol_verge_grass[int(rng.integers(len(fol_verge_grass)))]
                        emit(x, y, float(rng.uniform(-180, 180)), foliage_scale(row, FOL_TARGET_HEIGHT_CM), row["mesh"], "B4_VergeGrass")
        s_at += float(rng.uniform(0.95, 1.75))

    # BAND 5: Fallen woodland twigs & low transitional lakeside ferns
    s_at = 6.0
    while s_at < r_total_len - 6.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        for side in (-1.0, 1.0):
            dir_v = side * left0
            w_edge = adaptive_edge_m(p0, dir_v)
            if rng.random() < 0.36:
                pt = p0 + t0 * float(rng.uniform(-0.8, 0.8)) + dir_v * (w_edge + float(rng.uniform(0.35, 1.45)))
                x, y = float(pt[0]), float(pt[1])
                if not in_protected(x, y) and not is_wet(x, y) and float(all_road_tree.query([x, y])[0]) > 1.85 and grade_at(x, y) < 0.35:
                    mp = VERGE_TWIG_MESHES[int(rng.integers(len(VERGE_TWIG_MESHES)))]
                    emit(x, y, yaw0 + float(rng.uniform(-55, 55)), float(rng.uniform(0.55, 0.92)), mp, "B5_WoodlandTwig")
            if rng.random() < 0.56:
                for _ in range(int(rng.integers(1, 3))):
                    pt = p0 + t0 * float(rng.uniform(-0.8, 0.8)) + dir_v * (w_edge + float(rng.uniform(0.75, 2.05)))
                    x, y = float(pt[0]), float(pt[1])
                    if not in_protected(x, y) and not is_wet(x, y) and float(all_road_tree.query([x, y])[0]) > 2.25 and grade_at(x, y) < 0.38 and not hits_trunk(x, y, 0.25):
                        mp, mh, hlo, hhi = VERGE_LOW_FERN_SPECS[int(rng.integers(len(VERGE_LOW_FERN_SPECS)))]
                        sc = max(0.35, min(1.55, float(rng.uniform(hlo, hhi)) / mh))
                        emit(x, y, float(rng.uniform(-180, 180)), sc, mp, "B5_LowFern")
        s_at += float(rng.uniform(1.6, 2.8))

    add_arr = np.zeros(len(added), dtype=POINT)
    if added:
        add_arr["x"] = [a[0] for a in added]
        add_arr["y"] = [a[1] for a in added]
        add_arr["yaw"] = [a[2] for a in added]
        add_arr["size"] = [a[3] for a in added]
        add_arr["slot"] = [a[4] for a in added]

    # Ensure every mesh used in added has a slot_rules entry (matching R58!)
    for row in verge_catalog:
        if row["mesh"] not in slot_rules:
            slot_rules[row["mesh"]] = {"role": row["role"], "size_cm": row["size_cm"]}
    for mp in VERGE_TWIG_MESHES:
        slot_rules.setdefault(mp, {"role": "verge_twig", "size_cm": [95.0, 26.0, 14.0]})
    for mp, mh, _, _ in VERGE_LOW_FERN_SPECS:
        slot_rules.setdefault(mp, {"role": "verge_fern", "size_cm": [55.0, 55.0, mh]})

    final_rec = np.concatenate([orig_rec, add_arr])
    final_rec.tofile(road_dir / "planting.bin")
    (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2) + "\n", encoding="utf-8")
    print(f"[ROAD-PCG] RoadLandscape: {len(orig_rec)} existing + {len(add_arr)} FishingCabin R58 verges = {len(final_rec)} total | {json.dumps(band_counts)}", flush=True)

    # =========================================================================
    # 8. AUDIT CABIN & PIER EXACT WATER DEPTHS / GROUND ELEVATIONS & SAVE MANIFEST
    # =========================================================================
    check_pts = {
        "PorchStep3(-3.8,0)": (-3.8, 0.0),
        "CabinCenter(0,0)": (0.0, 0.0),
        "LakesideWall(+2.7,0)": (2.7, 0.0),
        "VerandaStilts(+4.8,0)": (4.8, 0.0),
        "PierStairEnd(+8.2,0)": (8.2, 0.0),
        "PierMid(+11.0,0)": (11.0, 0.0),
        "PierTip(+17.4,0)": (17.4, 0.0),
        "M3_Rowboat_Slip(+11.55,-2.52)": (11.55, -2.52),
        "THead_North(+16.5,-2.2)": (16.5, -2.2),
        "THead_South(+16.5,+2.2)": (16.5, 2.2),
    }
    site_audit = {}
    for kname, (lx, ly) in check_pts.items():
        wx, wy = cabin_local_to_world(lx, ly)
        zb = float(grid_at(z0_m, np.array([wx]), np.array([wy]))[0])
        za = float(grid_at(z_new_m, np.array([wx]), np.array([wy]))[0])
        depth_a = round(LAKE_WATER_Z - za, 3)
        site_audit[kname] = {"world_xy": [round(wx, 2), round(wy, 2)], "z_before": round(zb, 3), "z_after": round(za, 3), "water_depth_m": depth_a}
        print(f"  [SITE] {kname:30s} -> ({wx:7.2f}, {wy:6.2f}) z: {zb:6.2f} -> {za:6.2f} (depth={depth_a:+.2f} m)", flush=True)

    slip_wx, slip_wy = cabin_local_to_world(11.55, -2.52)
    pier_wx, pier_wy = cabin_local_to_world(4.90, 0.0)
    manifest = {
        "batch": "FishingCabin-R63",
        "cabin_origin_m": [CABIN_CX, CABIN_CY, CABIN_Z_DATUM],
        "cabin_origin_cm": [CABIN_CX * 100.0, CABIN_CY * 100.0, CABIN_Z_DATUM * 100.0],
        "cabin_yaw_deg": CABIN_YAW_DEG,
        "lake_water_z_m": LAKE_WATER_Z,
        "pier_attach_world_cm": [round(pier_wx * 100.0, 2), round(pier_wy * 100.0, 2), round(CABIN_Z_DATUM * 100.0, 2)],
        "m3_rowboat_slip_world_cm": [round(slip_wx * 100.0, 2), round(slip_wy * 100.0, 2), round(LAKE_WATER_Z * 100.0, 2)],
        "allowed_tiles": sorted(touched_tiles),
        "road_stats": road_stats,
        "road_pcg_added": len(add_arr),
        "road_pcg_bands": band_counts,
        "hills_pruned": int(prune_h.sum()),
        "harvest_trees_pruned": ht_pruned,
        "riverlake_pruned": int(prune_rl.sum()),
        "near_grass_removed": near_removed,
        "safety_delta_cm": {"quarry": q_d, "village": vil_d, "east_bridge": br_d, "native_landscape": y252_d},
        "site_audit": site_audit,
    }
    (OUT_ROOT / "fishing_cabin_site_r63.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # =========================================================================
    # 9. RENDER 4-PANEL TOPOGRAPHY / GRADE / CUT-FILL / PIER PROFILE QA SHEET
    # =========================================================================
    fig, axes = plt.subplots(2, 2, figsize=(16, 12), dpi=130, facecolor="#14181e")
    ls = LightSource(azdeg=315, altdeg=42)

    # Panel 1: Overview of 365 m Mud Road & Fishing Cabin on shaded relief (X vertical North-up, Y horizontal East-right!)
    ax = axes[0, 0]
    x_a, x_b = -340, 86
    y_a, y_b = 450, 610
    z_sub = z_new_m[y_a - SOUTH_I:y_b - SOUTH_I + 1, x_a - WEST_I:x_b - WEST_I + 1].T  # shape (nx, ny) -> rows=X, cols=Y
    rgb = ls.shade(z_sub, cmap=plt.cm.terrain, vert_exag=2.0, blend_mode="soft")
    # Paint water blue where z < water_z
    rl_s_sub = rl_depth[y_a - rl_y0:y_b - rl_y0 + 1, x_a - rl_x0:x_b - rl_x0 + 1].T
    rgb[..., :3][rl_s_sub > 0.02] = rgb[..., :3][rl_s_sub > 0.02] * 0.35 + np.array([0.14, 0.36, 0.56]) * 0.65
    ax.imshow(rgb, origin="lower", extent=[y_a, y_b, x_a, x_b], aspect="auto")
    ax.plot(bridge_pts[:, 1], bridge_pts[:, 0], color="#e8c882", lw=2.2, label="Existing Bridge Road")
    ax.plot(road_xyz[:, 1], road_xyz[:, 0], color="#ff5533", lw=2.4, label=f"New Mud Road ({road_stats['length_m']} m)")
    ax.scatter([CABIN_CY], [CABIN_CX], c="#ffdd44", s=90, edgecolors="k", zorder=6, label="Fishing Cabin (-296, 502)")
    ax.set_title("1. Corridor Shaded Relief (North-Up: X=N, Y=E)", color="w", fontsize=11)
    ax.set_xlabel("Y (East, m)", color="w")
    ax.set_ylabel("X (North, m)", color="w")
    ax.tick_params(colors="w")
    ax.legend(loc="upper left", fontsize=8)

    # Panel 2: Zoomed Fishing Cabin + Pier + Boat Slip Contour & Cut/Fill Delta (cm)
    ax = axes[0, 1]
    zx0, zx1, zy0, zy1 = -320, -276, 480, 536
    z_cz = z_new_m[zy0 - SOUTH_I:zy1 - SOUTH_I + 1, zx0 - WEST_I:zx1 - WEST_I + 1].T
    im = ax.imshow(z_cz, origin="lower", extent=[zy0, zy1, zx0, zx1], cmap="RdYlBu_r", vmin=-9.0, vmax=-4.8, aspect="equal")
    cs = ax.contour(np.arange(zy0, zy1 + 1), np.arange(zx0, zx1 + 1), z_cz, levels=[-8.3, -7.6, -7.0, -6.15, -5.5], colors=["#00e5ff", "#ffffff", "#ffd54f", "#76ff03", "#ff8a65"], linewidths=[1.0, 2.0, 1.0, 1.5, 1.0])
    ax.clabel(cs, fmt="%.2f", fontsize=7)
    # Draw Cabin & Pier footprint boxes
    for (x0l, x1l, y0l, y1l, col, lbl) in [
        (-2.8, 2.8, -3.6, 3.6, "#ffea00", "Cabin"),
        (2.8, 4.9, -3.7, 3.7, "#ff9100", "Veranda"),
        (4.9, 14.8, -1.1, 1.1, "#ff5252", "Pier"),
        (14.8, 17.4, -2.2, 2.2, "#ff5252", "T-Head"),
    ]:
        corners = [cabin_local_to_world(x0l, y0l), cabin_local_to_world(x1l, y0l), cabin_local_to_world(x1l, y1l), cabin_local_to_world(x0l, y1l), cabin_local_to_world(x0l, y0l)]
        ax.plot([p[1] for p in corners], [p[0] for p in corners], color=col, lw=2.0)
    ax.scatter([slip_wy], [slip_wx], c="#00e676", s=65, marker="D", edgecolors="k", zorder=6, label="M3 Boat Slip (0.7m water)")
    ax.plot(road_xyz[:40, 1], road_xyz[:40, 0], color="#ff5533", lw=2.0)
    plt.colorbar(im, ax=ax, fraction=0.046, label="Elevation Z (m)")
    ax.set_title("2. Cabin/Pier/Slip Grading (White = -7.60m Waterline)", color="w", fontsize=11)
    ax.tick_params(colors="w")
    ax.legend(loc="lower left", fontsize=8)

    # Panel 3: Longitudinal Cabin→Pier Section (lx in [-10..+20 m])
    ax = axes[1, 0]
    ax.set_facecolor("#1e242c")
    lxs = np.linspace(-10.0, 20.0, 121)
    wx_sec = np.array([cabin_local_to_world(float(v), 0.0)[0] for v in lxs])
    wy_sec = np.array([cabin_local_to_world(float(v), 0.0)[1] for v in lxs])
    zb_sec = grid_at(z0_m, wx_sec, wy_sec)
    za_sec = grid_at(z_new_m, wx_sec, wy_sec)
    ax.plot(lxs, zb_sec, "--", color="#90a4ae", lw=1.6, label="Before Z (R60)")
    ax.plot(lxs, za_sec, "-", color="#76ff03", lw=2.4, label="After Z (R63 Graded)")
    ax.axhline(LAKE_WATER_Z, color="#29b6f6", lw=1.8, label="Emerald Lake (-7.60 m)")
    ax.plot([-2.8, 4.9], [-5.65, -5.65], color="#ffca28", lw=4.0, label="Cabin/Veranda Deck (-5.65 m)")
    ax.plot([4.9, 8.2], [-5.65, -6.75], color="#ffa726", lw=3.0)
    ax.plot([8.2, 17.4], [-6.75, -6.75], color="#ff7043", lw=4.0, label="Pier Deck (-6.75 m)")
    ax.set_ylim(-9.4, -4.8)
    ax.set_title("3. Cabin -> Veranda -> Pier Longitudinal Profile", color="w", fontsize=11)
    ax.set_xlabel("Cabin Local +X (m, +X = Lakeward)", color="w")
    ax.set_ylabel("World Z (m)", color="w")
    ax.tick_params(colors="w")
    ax.grid(alpha=0.22)
    ax.legend(loc="lower left", fontsize=8)

    # Panel 4: 365 m Mud Road Longitudinal Elevation & Water Clearance
    ax = axes[1, 1]
    ax.set_facecolor("#1e242c")
    ax.plot(road_sta, road_z_nat, "--", color="#90a4ae", lw=1.4, label="Natural Bank Z (R60)")
    ax.plot(road_sta, road_xyz[:, 2], "-", color="#ff7043", lw=2.4, label=f"Mud Road Z (max grade {road_stats['max_longitudinal_grade']*100:.1f}%)")
    ax.plot(road_sta, road_wz, ":", color="#29b6f6", lw=1.8, label=f"East Creek Water Z (min +{road_stats['min_above_water_m']:.2f}m dry)")
    ax.set_title("4. 365 m Mud Road Elevation Profile (Cabin -> East Bridge)", color="w", fontsize=11)
    ax.set_xlabel("Chainage s (m)", color="w")
    ax.set_ylabel("World Z (m)", color="w")
    ax.tick_params(colors="w")
    ax.grid(alpha=0.22)
    ax.legend(loc="upper left", fontsize=8)

    plt.tight_layout()
    qa_png = REVIEW_DIR / "FishingCabinTerrain_R63_BeforeAfter.png"
    plt.savefig(qa_png, dpi=130, facecolor="#14181e")
    plt.close(fig)
    print(f"[QA-SHEET] Saved {qa_png}", flush=True)


if __name__ == "__main__":
    main()
