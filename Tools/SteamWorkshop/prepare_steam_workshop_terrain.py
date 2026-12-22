"""Prepare SteamWorkshop-R1 Flat Industrial Terrace Pad, ~135 m Iron Mine Connecting Haul Road,
Native Landscape Edit Layer (C_LayerInfo dirt + AutoMaterial clamp), Westward-Expanded R48
Forest Road Shader Fields (X in [-544..+288] m, Y in [-240..+960] m, +0.00 MB VRAM),
100% Pad/Road Grass Clearing, HillsLandscape/HarvestTree Pruning, and Full RoadVerge-R58
Bands 0..6 Roadside PCG.

Built non-destructively on top of the latest authoritative FishingCabin-R71 baseline:
  - Preserves 100.0% of Village, Quarry, RiverLake, EastBridge, Plains, LumberMill, WitchHut,
    Observatory, HunterLodge, FishingCabin, IronMine buildings/pits/rails, AND all 4 Landscape
    borders (|X|=252 m, |Y|=252 m -> exact 0.00 cm seam drift!).
  - Grades a 28.0 m x 19.0 m dead-flat rotated workshop pad centered at (83.0, -174.0) m,
    Yaw = +82.0 deg, Z_datum = -0.20 m (matching natural glade -0.51..+0.35 m -> minimal cut/fill),
    facing SSE straight down the incoming ~135 m contour haul road from Redridge Iron Mine's
    clear western entry mouth (28.0, -56.5) m.
  - Emits exact 505x505 Landscape Edit Layer files (`steamworkshop-landscape-delta.i16` and
    `steamworkshop-landscape-paint.u8`) for `AForestVillageRegion::WriteSteamWorkshopLandscapeLayer`.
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
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.spatial import cKDTree

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS_FV))

from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, road_coords, warped_noise

WEST_I = int(WEST)    # -624
SOUTH_I = int(SOUTH)  # -320
SEED = 2026122201

# Authoritative baselines
FC71_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R71")
R58_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
R48_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadUpgrade-R48")
ROCK_CAT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/rock-pool.json")

OUT_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SteamWorkshop-R1")
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/SteamWorkshop")

# Previous (HunterLodge-R1 / FishingCabin-R71) & New (SteamWorkshop-R1) unified R48 Road shader domains
OLD_ORIGIN = (-544.0,  -72.0)
OLD_SIZE   = ( 832.0, 1032.0)   # X in [-544..+288] m, Y in [-72..+960] m

NEW_ORIGIN = (-544.0, -240.0)
NEW_SIZE   = ( 832.0, 1200.0)   # X in [-544..+288] m, Y in [-240..+960] m (+0.00 MB extra VRAM!)

# Steam Workshop world pose (UE5 meters: +X North, +Y East; Yaw=+82 deg aligns front yard +Y_local toward SSE road!)
SW_CENTER = (83.0, -174.0)
SW_YAW_DEG = 82.0
SW_DATUM_M = -0.20

# Flat pad extents in UE5 compound-local meters:
# Covers ALL Blender V5/Ruined structures & props:
#   X_local in [-13.42..+12.59] -> flat inner X in [-14.2..+13.8] (center -0.2, half 14.0)
#   Y_local in [-7.79..+8.96]  -> flat inner Y in [-8.8..+10.2]  (center +0.7, half  9.5)
SW_PAD_CX_L = -0.20
SW_PAD_CY_L = +0.70
SW_PAD_HX_L = 14.20
SW_PAD_HY_L =  9.60
SW_PAD_CORNER_R = 4.20

# Iron Mine protected datum & center (world meters)
IM_CENTER = (38.0, -39.0)
IM_DATUM_M = -1.80

# Exact user red-curve contour haul road anchors (~135 m, natural valley trough, max grade <= 5.5%!)
# Starts at Steam Workshop 5.5 m open driveway mouth (lx=+8.0, ly=+9.5 -> world (74.71, -164.76)),
# passes cleanly beside Stone Milestone (76.38, -161.10), follows the user's red curve SE along the
# natural valley floor, and joins Redridge Iron Mine's clear West-Southwest opening (28.0, -56.5)
# (between OreHeap #1 @ (33.2,-55.2) & SlagHeap #2 @ (21.2,-54.8), 100% clear of all Iron Mine assets!).
SW_ROAD_ANCHORS_M = np.array([
    [74.75, -164.80],  # Steam Workshop open driveway mouth (between Fence end & Loading Porch/Cart, Z=-0.20 m)
    [72.20, -162.40],  # Exiting driveway passing cleanly past Stone Milestone (76.38, -161.10)
    [68.40, -158.00],  # Entering natural valley corridor SE
    [63.50, -152.00],  # Matching user red curve
    [57.50, -142.50],  # Gentle contour sweep
    [51.20, -131.20],  # Mid-valley straight
    [45.40, -119.50],  # Natural contour trough
    [41.00, -107.50],  # Soft curve east-southeast
    [38.20,  -95.00],  # Valley floor bend
    [34.20,  -84.00],  # Gentle approach toward Iron Mine
    [29.80,  -72.50],  # Steady gentle climb toward Iron Mine datum (-1.80 m)
    [26.50,  -62.80],  # Wide open corridor: 4.5 m south of StumpA (30.4,-60.4), 5.0 m north of SlagHeap2
    [25.90,  -56.20],  # Flush entry into Redridge Iron Mine West-SW bay (Z=-1.80 m, zero overlap!)
], dtype=np.float64)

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
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarB.SM_vmkpdbeia_VarB", 13.77, 15.0, 25.0),
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarC.SM_vmkpdbeia_VarC", 14.04, 17.0, 29.0),
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/seEoW/seEoW_tier_2/StaticMeshes/SM_seEoW_VarB.SM_seEoW_VarB", 61.15, 34.0, 52.0),
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/seEoW/seEoW_tier_2/StaticMeshes/SM_seEoW_VarA.SM_seEoW_VarA", 58.00, 36.0, 56.0),
]
CUTBANK_ROCK_MESHES = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/vivvbfhaw/vivvbfhaw_tier_2/StaticMeshes/vivvbfhaw_tier_2.vivvbfhaw_tier_2",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wfstcdnaw/wfstcdnaw_tier_2/StaticMeshes/wfstcdnaw_tier_2.wfstcdnaw_tier_2",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/viurbeqaw/viurbeqaw_tier_2/StaticMeshes/viurbeqaw_tier_2.viurbeqaw_tier_2",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/weiqaahfa/weiqaahfa_tier_2/StaticMeshes/weiqaahfa_tier_2.weiqaahfa_tier_2",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Rocks/wjvsbay/wjvsbay_tier_2/StaticMeshes/wjvsbay_tier_2.wjvsbay_tier_2",
]
CUTBANK_LOG_STUMP_MESHES = [
    "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/log/pcwa5/pcwa5_tier_2/StaticMeshes/pcwa5_tier_2.pcwa5_tier_2",
    "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/log/rdkeg/rdkeg_tier_2/StaticMeshes/rdkeg_tier_2.rdkeg_tier_2",
    "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/rcrwm/rcrwm_tier_2/StaticMeshes/rcrwm_tier_2.rcrwm_tier_2",
    "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/rlsxM/rlsxM_tier_2/StaticMeshes/rlsxM_tier_2.rlsxM_tier_2",
]
COURTYARD_SHRUBS = [
    f"/Game/UnrealNormandy/StaticMeshes/SM_PlantType{fam}_0{i}A.SM_PlantType{fam}_0{i}A"
    for fam in ("A", "B", "C") for i in range(3)
]


def world_to_sw_local(wx, wy):
    rad = math.radians(SW_YAW_DEG)
    c, s = math.cos(rad), math.sin(rad)
    dx = wx - SW_CENTER[0]
    dy = wy - SW_CENTER[1]
    return dx * c + dy * s, -dx * s + dy * c


def sw_local_to_world(lx: float, ly: float) -> tuple[float, float]:
    rad = math.radians(SW_YAW_DEG)
    c, s = math.cos(rad), math.sin(rad)
    return (SW_CENTER[0] + lx * c - ly * s, SW_CENTER[1] + lx * s + ly * c)


def rounded_box_sdf_arr(x, y, cx, cy, hx, hy, r):
    qx = np.abs(x - cx) - (hx - r)
    qy = np.abs(y - cy) - (hy - r)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - r


def sw_pad_sdf(wx, wy):
    lx, ly = world_to_sw_local(wx, wy)
    return rounded_box_sdf_arr(lx, ly, SW_PAD_CX_L, SW_PAD_CY_L, SW_PAD_HX_L, SW_PAD_HY_L, SW_PAD_CORNER_R)


def sw_pad_sdf_jagged(wx, wy):
    """Organic domain-warped perimeter around the Steam Workshop yard (zero rectangular dirt seams!)."""
    base = sw_pad_sdf(wx, wy)
    wx_w = wx + 2.2 * np.sin(wy * 0.18 + 0.6) + 1.05 * np.cos(wx * 0.30 - wy * 0.24)
    wy_w = wy + 2.2 * np.cos(wx * 0.20 - 1.2) + 1.05 * np.sin(wy * 0.32 + wx * 0.22)
    lobes = (
        1.75 * np.sin(wx_w * 0.20 + wy_w * 0.14 + 0.5) * np.cos(wx_w * 0.12 - wy_w * 0.22 + 1.1)
        + 1.15 * np.sin(wx_w * 0.39 - wy_w * 0.29 + 2.0)
        + 0.65 * np.cos(wx_w * 0.75 + wy_w * 0.63 - 0.6)
        + 0.38 * np.sin(wx_w * 1.45 - wy_w * 1.28 + 1.4)
    )
    rim_w = smooth(-2.8, -0.3, base) * (1.0 - smooth(4.5, 8.5, base))
    # Keep driveway mouth (74.75, -164.80) wide open so road blends seamlessly into yard
    gate_clear = 1.0 - np.exp(-(((wx - 74.75) / 5.2) ** 2 + ((wy + 164.80) / 5.2) ** 2))
    return base + lobes * rim_w * gate_clear


def im_yard_sdf_arr(x, y):
    base = rounded_box_sdf_arr(x, y, 38.0, -39.0, 20.5, 20.0, 7.5)
    lobe = rounded_box_sdf_arr(x, y, 38.0 - 17.6, -39.0 + 12.4, 6.8, 7.6, 2.8)
    k = 2.0
    h = np.maximum(k - np.abs(base - lobe), 0.0) / k
    return np.minimum(base, lobe) - h * h * k * 0.25


def organic_noise(x: float, y: float) -> float:
    v = (
        0.42 * math.sin(x * 0.073 + y * 0.051 + 0.7) * math.cos(x * 0.041 - y * 0.089 + 1.3)
        + 0.34 * math.sin(x * 0.163 - y * 0.137 + 2.4)
        + 0.24 * math.cos(x * 0.311 + y * 0.277 - 0.9)
    )
    return 0.5 + 0.5 * max(-1.0, min(1.0, v))


def resample_y_domain(old_arr: np.ndarray, fill_val, old_origin=OLD_ORIGIN, old_size=OLD_SIZE,
                      new_origin=NEW_ORIGIN, new_size=NEW_SIZE):
    """Exact texel-center Y-axis resample expanding west from Y=-72 m to Y=-240 m (X identical!).
    Preserves every existing road in Y in [-72..+960] m pixel-faithfully with +0.00 MB extra VRAM.
    """
    oh, ow = old_arr.shape[:2]
    wy_n = new_origin[1] + (np.arange(oh, dtype=np.float64) + 0.5) * (new_size[1] / oh)
    oy_f = (wy_n - old_origin[1]) / old_size[1] * oh - 0.5
    valid_y = (oy_f >= -0.5) & (oy_f <= oh - 0.5)
    oy_c = np.clip(oy_f, 0.0, oh - 1.0)
    y0 = np.floor(oy_c).astype(np.int32)
    y1 = np.minimum(oh - 1, y0 + 1)
    fy = (oy_c - y0).astype(np.float32)

    if old_arr.ndim == 2:
        out = np.full((oh, ow), fill_val, dtype=np.uint8)
        blended = old_arr[y0, :].astype(np.float32) * (1.0 - fy[:, None]) + old_arr[y1, :].astype(np.float32) * fy[:, None]
        out[valid_y, :] = np.rint(blended[valid_y, :]).clip(0, 255).astype(np.uint8)
        return out
    out = np.empty((oh, ow, old_arr.shape[2]), dtype=np.uint8)
    out[:, :, :] = np.array(fill_val, dtype=np.uint8)
    blended = old_arr[y0, :, :].astype(np.float32) * (1.0 - fy[:, None, None]) + old_arr[y1, :, :].astype(np.float32) * fy[:, None, None]
    out[valid_y, :, :] = np.rint(blended[valid_y, :, :]).clip(0, 255).astype(np.uint8)
    return out


def build_qualified_sw_road(z0_m: np.ndarray):
    """Civil-graded contour spline @ 0.5 m spacing with smooth <= 5.2% longitudinal grade."""
    t_anc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(SW_ROAD_ANCHORS_M, axis=0), axis=1))]
    cs_x = CubicSpline(t_anc, SW_ROAD_ANCHORS_M[:, 0], bc_type="natural")
    cs_y = CubicSpline(t_anc, SW_ROAD_ANCHORS_M[:, 1], bc_type="natural")
    total_len = float(t_anc[-1])
    s_dense = np.linspace(0.0, total_len, int(round(total_len / 0.25)) + 1)
    ox, oy = cs_x(s_dense), cs_y(s_dense)
    arc = np.r_[0.0, np.cumsum(np.hypot(np.diff(ox), np.diff(oy)))]
    total_len = float(arc[-1])
    s_uni = np.linspace(0.0, total_len, int(round(total_len / 0.5)) + 1)
    ox = np.interp(s_uni, arc, ox)
    oy = np.interp(s_uni, arc, oy)

    z_nat = grid_at(z0_m, ox, oy)
    z_start = SW_DATUM_M
    z_end = float(z_nat[-1])  # Matches Iron Mine exact upper terrace (-1.80 m)

    u_frac = s_uni / max(total_len, 1.0)
    z_trend = z_start + (z_end - z_start) * (0.45 * u_frac + 0.55 * (u_frac * u_frac * (3.0 - 2.0 * u_frac)))
    z_macro = gaussian_filter(z_nat, sigma=24.0)
    z_grade = 0.62 * z_macro + 0.38 * z_trend

    w_start = 1.0 - smooth(0.0, 14.0, s_uni)
    w_end = smooth(total_len - 16.0, total_len - 1.5, s_uni)
    z_grade = z_grade * (1.0 - w_start) + z_start * w_start
    z_grade = z_grade * (1.0 - w_end) + z_end * w_end

    ds = float(s_uni[1] - s_uni[0])
    max_dz = 0.052 * ds
    lock_start = s_uni <= 4.0
    lock_end = s_uni >= (total_len - 3.5)
    for it in range(1600):
        dz = np.diff(z_grade)
        excess = dz - np.clip(dz, -max_dz, max_dz)
        if np.max(np.abs(excess)) < 1e-4 and it > 250:
            break
        z_grade[:-1] += 0.45 * excess
        z_grade[1:] -= 0.45 * excess
        z_grade[lock_start] = z_start
        z_grade[lock_end] = z_end
        if it % 200 == 199:
            sm = gaussian_filter(z_grade, sigma=3.0)
            sm[lock_start] = z_start
            sm[lock_end] = z_end
            z_grade = sm

    out_pts = np.column_stack((ox, oy, z_grade))
    long_grade = np.abs(np.diff(z_grade) / max(ds, 1e-4))
    cut_fill = z_grade - z_nat
    knot_s = np.linspace(0.0, total_len, 24)
    knots_m = np.column_stack((np.interp(knot_s, s_uni, ox), np.interp(knot_s, s_uni, oy)))
    stats = {
        "length_m": round(total_len, 2),
        "points": int(len(out_pts)),
        "start_xyz": [round(float(v), 3) for v in out_pts[0]],
        "end_xyz": [round(float(v), 3) for v in out_pts[-1]],
        "max_longitudinal_grade": round(float(long_grade.max()), 4),
        "p95_longitudinal_grade": round(float(np.percentile(long_grade, 95)), 4),
        "mean_longitudinal_grade": round(float(long_grade.mean()), 4),
        "max_cut_m": round(float(cut_fill.min()), 2),
        "max_fill_m": round(float(cut_fill.max()), 2),
    }
    return out_pts, s_uni, z_nat, knots_m, stats


def main():
    ter_dir      = OUT_ROOT / "Terrain"
    rm_dir       = OUT_ROOT / "RoadMix"
    leaves_dir   = rm_dir / "Leaves"
    themes_dir   = OUT_ROOT / "Themes"
    hills_dir    = themes_dir / "HillsLandscape"
    road_dir     = themes_dir / "RoadLandscape"
    for d in (ter_dir, rm_dir, leaves_dir, themes_dir, hills_dir, road_dir, REVIEW_DIR):
        d.mkdir(parents=True, exist_ok=True)

    print(f"[SW-R1] Cloning authoritative FishingCabin-R71 baseline -> {OUT_ROOT}", flush=True)
    shutil.copytree(FC71_ROOT / "Terrain", ter_dir, dirs_exist_ok=True)
    shutil.copytree(FC71_ROOT / "RoadMix", rm_dir, dirs_exist_ok=True)
    shutil.copytree(FC71_ROOT / "Themes", themes_dir, dirs_exist_ok=True)

    rng = np.random.default_rng(SEED)
    z0_cm = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE)
    z0_m = z0_cm.astype(np.float32) * 0.01
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()

    # =========================================================================
    # STAGE 1: QUALIFIED HEIGHTMAP (WORKSHOP FLAT PAD + ~135 m HAUL ROAD)
    # =========================================================================
    road_xyz, road_sta, road_z_nat, road_knots_m, road_stats = build_qualified_sw_road(z0_m)
    with (ter_dir / "steamworkshop-road.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x_m", "y_m", "z_m"])
        for row in road_xyz:
            wr.writerow([f"{row[0]:.3f}", f"{row[1]:.3f}", f"{row[2]:.3f}"])
    r_pts, r_sta, r_tang, r_curv = load_road(ter_dir, "steamworkshop")
    r_total_len = float(r_sta[-1])
    print("[STAGE-1-ROAD]", json.dumps(road_stats), flush=True)
    if road_stats["max_longitudinal_grade"] > 0.065:
        raise RuntimeError(f"Road grade too steep: {road_stats}")

    # Strict ROI 100% inside L_ForestPathForest ([-252..+252]) & clear of IronMine inner yard!
    x0_roi, x1_roi = 10, 120
    y0_roi, y1_roi = -216, -52
    ix0, ix1 = x0_roi - WEST_I, x1_roi - WEST_I + 1
    iy0, iy1 = y0_roi - SOUTH_I, y1_roi - SOUTH_I + 1
    yy_s, xx_s = np.mgrid[y0_roi:y1_roi + 1, x0_roi:x1_roi + 1].astype(np.float32)
    z_orig_s = z0_m[iy0:iy1, ix0:ix1].copy()

    # Protect Iron Mine inner yard & structures strictly (0.00 cm drift inside im_yard_sdf <= -1.0!)
    # Smoothly release ONLY the western outer lip (Y <= -56.5 m) so road merges seamlessly onto Z=-1.80 m!
    im_sdf_s = im_yard_sdf_arr(xx_s, yy_s)
    # Exact safe mask: 0.0 inside Iron Mine yard (Y > -57.0 & im_sdf < 0.8), 1.0 outside!
    im_core_prot = smooth(-1.0, 2.8, im_sdf_s)
    im_west_mouth = (1.0 - smooth(-60.5, -56.5, yy_s)) * (1.0 - smooth(3.5, 8.0, np.abs(xx_s - 26.2)))
    im_safe_s = np.clip(np.maximum(im_core_prot, im_west_mouth), 0.0, 1.0)
    # Absolute wall at Y >= -55.5 m so Iron Mine's interior heightmap & OreHeap/SlagHeap have ZERO delta!
    im_safe_s *= (1.0 - smooth(-56.8, -54.8, yy_s))

    dist_r, lat_r, s_r, tx_r, ty_r, kcurv_r, _ = road_coords(r_pts, r_sta, r_tang, r_curv, xx_s, yy_s)
    z_road_s = np.interp(s_r, road_sta, road_xyz[:, 2]).astype(np.float32)
    gy0_s, gx0_s = np.gradient(gaussian_filter(z_orig_s, 1.4))
    cross_slope0 = (-ty_r * gx0_s + tx_r * gy0_s)

    n_bank  = warped_noise(rng, xx_s, yy_s, 12.0, 2.5, ((15.0, 0.55), (6.5, 0.30), (2.8, 0.15)))
    n_rut   = warped_noise(rng, xx_s, yy_s, 10.0, 2.1, ((14.0, 0.50), (5.8, 0.32), (2.4, 0.18)))
    n_shld  = warped_noise(rng, xx_s, yy_s,  8.5, 2.0, (( 9.0, 0.45), (4.2, 0.35), (2.1, 0.20)))
    n_undul = warped_noise(rng, xx_s, yy_s, 13.0, 2.8, ((18.0, 0.50), (8.5, 0.32), (3.8, 0.18)))
    n_lat   = fbm_field(rng, xx_s, yy_s, [(16.0, 0.65), (7.0, 0.35)])

    # Road grading weights (level +/-2.35 m carriageway + generous 7.5..10.5 m natural hill skirts!)
    r_start = smooth(0.5, 7.5, s_r)
    r_end   = 1.0 - smooth(r_total_len - 10.0, r_total_len - 1.5, s_r)
    bank_reach = 8.2 + 2.2 * n_bank
    w_road = (1.0 - smooth(2.35, 2.35 + np.maximum(4.5, bank_reach), dist_r)) * r_start * r_end * im_safe_s
    w_carriageway = (1.0 - smooth(2.10, 2.85, dist_r)) * r_start * r_end * im_safe_s

    # R48/R58 roadbed micro-relief (twin wheel ruts -6.2 cm, crown +3.8 cm, uphill drainage swale, shoulder roll)
    lat_sh = lat_r - 0.17 * n_lat
    rut_l = np.exp(-((lat_sh - 0.78) / 0.46) ** 2)
    rut_r = np.exp(-((lat_sh + 0.78) / 0.46) ** 2)
    outer_l = 1.0 + 0.34 * np.clip(-kcurv_r * 14.0, -0.30, 0.85)
    outer_r = 1.0 + 0.34 * np.clip( kcurv_r * 14.0, -0.30, 0.85)
    wear_a = np.clip(0.72 + 0.28 * n_rut, 0.34, 1.20)
    rut_carve  = -0.062 * wear_a * (rut_l * outer_l + rut_r * outer_r)
    crown_lift =  0.038 * np.exp(-(lat_sh / 0.50) ** 2) * (1.0 - 0.28 * np.clip(n_rut, 0.0, 1.0))
    bed_roll   =  0.030 * n_undul * (1.0 - smooth(2.2, 4.2, dist_r))

    uphill_side = np.sign(cross_slope0)
    is_cut = smooth(0.08, 0.25, np.abs(cross_slope0))
    drain_swale = -0.062 * is_cut * np.exp(-((lat_r - uphill_side * 2.75) / 0.80) ** 2)
    slump_berm  =  0.085 * is_cut * np.exp(-((lat_r - uphill_side * 4.45) / 1.35) ** 2)
    shld_band   = smooth(2.6, 4.8, dist_r) * (1.0 - smooth(8.2, 12.5, dist_r))
    shld_relief =  0.095 * n_shld * shld_band

    corridor_f = (1.0 - smooth(8.2, 12.5, dist_r)) * r_start * r_end * im_safe_s
    road_micro = (rut_carve + crown_lift + bed_roll + drain_swale + slump_berm + shld_relief) * corridor_f

    # 3 shallow traversable rain puddles along the 135 m valley road
    puddle_sites = []
    puddle_carve = np.zeros_like(z_orig_s, dtype=np.float32)
    for at_s in (34.0, 72.0, 106.0):
        if at_s >= r_total_len - 18.0:
            continue
        j = min(int(np.searchsorted(r_sta, at_s)), len(r_pts) - 1)
        px, py = float(r_pts[j, 0]), float(r_pts[j, 1])
        tx_j, ty_j = float(r_tang[j, 0]), float(r_tang[j, 1])
        side_off = float(rng.choice([-0.76, 0.76]))
        hx = px - ty_j * side_off
        hy = py + tx_j * side_off
        rx = float(rng.uniform(1.6, 2.5))
        ry = float(rng.uniform(0.95, 1.45))
        depth_p = float(rng.uniform(0.048, 0.068))
        ang = math.atan2(ty_j, tx_j)
        cs_a, sn_a = math.cos(ang), math.sin(ang)
        du = ((xx_s - hx) * cs_a + (yy_s - hy) * sn_a) / rx
        dv = (-(xx_s - hx) * sn_a + (yy_s - hy) * cs_a) / ry
        basin = np.maximum(0.0, 1.0 - (du * du + dv * dv)) ** 2
        puddle_carve = np.minimum(puddle_carve, -depth_p * basin)
        puddle_sites.append({"s": round(at_s, 1), "x": round(hx, 2), "y": round(hy, 2), "rx": round(rx, 2), "ry": round(ry, 2), "ang": round(ang, 3), "depth": round(depth_p, 3)})

    # Steam Workshop dead-flat rotated pad (Z = -0.20 m) + wide 11-15 m smooth organic skirt!
    pad_sdf_s = sw_pad_sdf(xx_s, yy_s)
    pad_skirt = 11.5 + 2.6 * n_bank
    w_pad = 1.0 - smooth(0.4, 0.4 + np.maximum(8.0, pad_skirt), pad_sdf_s)
    z_pad_target = np.full_like(z_orig_s, SW_DATUM_M, dtype=np.float32)

    w_tot = np.clip(np.maximum(w_road, w_pad), 0.0, 1.0)
    z_target = (z_road_s * w_road * (1.0 - w_pad) + z_pad_target * w_pad) / np.maximum(w_road * (1.0 - w_pad) + w_pad, 1e-5)
    z_graded = z_orig_s * (1.0 - w_tot) + z_target * w_tot

    # Smooth cut/fill hinge while keeping inner pad & road carriageway crisp!
    z_pol = gaussian_filter(z_graded, sigma=2.2)
    inner_pad_lock = 1.0 - smooth(-0.6, 0.9, pad_sdf_s)
    hinge_w = smooth(0.02, 0.25, w_tot) * (1.0 - np.maximum(inner_pad_lock, w_carriageway))
    z_base_s = z_graded * (1.0 - 0.78 * hinge_w) + z_pol * (0.78 * hinge_w)

    # Lock flat workshop pad strictly to SW_DATUM_M (-0.200 m -> 0.00 cm floating on ALL buildings/props!)
    z_final_s = z_base_s * (1.0 - inner_pad_lock) + SW_DATUM_M * inner_pad_lock
    # Add road micro-relief & puddles ONLY outside the flat workshop pad (pad_sdf > +0.5 m)!
    micro_mask = smooth(0.5, 3.0, pad_sdf_s) * im_safe_s
    z_final_s = z_final_s + (road_micro + puddle_carve * (1.0 - smooth(2.2, 3.2, dist_r))) * micro_mask

    # Soft fade at ROI edges so zero border jump
    roi_fade = (
        smooth(x0_roi, x0_roi + 6.0, xx_s) * (1.0 - smooth(x1_roi - 6.0, x1_roi, xx_s))
        * smooth(y0_roi, y0_roi + 6.0, yy_s)
    )
    z_final_s = z_orig_s * (1.0 - roi_fade) + z_final_s * roi_fade

    active_s = (w_tot > 0.002) | (dist_r < 11.0) | (pad_sdf_s < 16.0)
    z_new_cm = z0_cm.copy()
    sub_new_cm = np.rint(z_final_s * 100.0).astype("<i2")
    sub_delta_cm = (sub_new_cm.astype(np.int32) - z0_cm[iy0:iy1, ix0:ix1].astype(np.int32)).astype("<i2")
    sub_delta_cm[~active_s] = 0
    sub_delta_cm[im_safe_s < 0.005] = 0
    z_new_cm[iy0:iy1, ix0:ix1] = (z0_cm[iy0:iy1, ix0:ix1].astype(np.int32) + sub_delta_cm.astype(np.int32)).astype("<i2")
    z_new_m = z_new_cm.astype(np.float32) * 0.01

    full_delta_cm = (z_new_cm.astype(np.int32) - z0_cm.astype(np.int32)).astype("<i2")
    z_new_cm.tofile(ter_dir / "region.i16")
    full_delta_cm.tofile(ter_dir / "steamworkshop-terrain-delta.i16")

    # Safety assertions: ZERO drift on ALL other outposts & all 4 Landscape borders!
    im_inner_d = int(np.abs(full_delta_cm[-54 - SOUTH_I:-18 - SOUTH_I, 16 - WEST_I:60 - WEST_I]).max())
    wh_d = int(np.abs(full_delta_cm[-58 - SOUTH_I:-30 - SOUTH_I, 138 - WEST_I:166 - WEST_I]).max())
    lm_d = int(np.abs(full_delta_cm[48 - SOUTH_I:76 - SOUTH_I, 136 - WEST_I:172 - WEST_I]).max())
    hl_d = int(np.abs(full_delta_cm[88 - SOUTH_I:116 - SOUTH_I, 224 - WEST_I:249 - WEST_I]).max())
    vil_d = int(np.abs(full_delta_cm[321 - SOUTH_I:466 - SOUTH_I, 25 - WEST_I:143 - WEST_I]).max())
    fc_d = int(np.abs(full_delta_cm[490 - SOUTH_I:520 - SOUTH_I, -312 - WEST_I:-282 - WEST_I]).max())
    ix_ls0, iy_ls0 = -252 - WEST_I, -252 - SOUTH_I
    ls_delta_i16 = full_delta_cm[iy_ls0:iy_ls0 + 505, ix_ls0:ix_ls0 + 505].copy()
    ls_border_d = int(max(
        np.abs(ls_delta_i16[0, :]).max(), np.abs(ls_delta_i16[-1, :]).max(),
        np.abs(ls_delta_i16[:, 0]).max(), np.abs(ls_delta_i16[:, -1]).max(),
    ))
    outer_d = int(max(
        np.abs(full_delta_cm[:iy_ls0, :]).max(), np.abs(full_delta_cm[iy_ls0 + 505:, :]).max(),
        np.abs(full_delta_cm[:, :ix_ls0]).max(), np.abs(full_delta_cm[:, ix_ls0 + 505:]).max(),
    ))
    safety = {
        "IM_inner": im_inner_d, "WitchHut": wh_d, "LumberMill": lm_d, "HunterLodge": hl_d,
        "Village": vil_d, "FishingCabin": fc_d, "LS_Border": ls_border_d, "OuterTiles": outer_d,
    }
    print(f"[SAFETY] Max delta_cm: {safety}", flush=True)
    if any(v > 0 for v in safety.values()):
        raise RuntimeError(f"Safety gate violation: {safety}")

    # Verify flat workshop pad height deviation
    pad_inner_mask = pad_sdf_s <= -0.5
    z_sub_final = z_new_m[iy0:iy1, ix0:ix1]
    pad_z_min = float(z_sub_final[pad_inner_mask].min())
    pad_z_max = float(z_sub_final[pad_inner_mask].max())
    print(f"[PAD-FLATNESS] inner pad Z=[{pad_z_min:.3f}..{pad_z_max:.3f}] m (target={SW_DATUM_M:.3f} m)", flush=True)

    # Save 505x505 Landscape Edit Layer delta & update reference.f32
    ls_delta_i16.tofile(ter_dir / "steamworkshop-landscape-delta.i16")
    ref_p = ter_dir / "reference.f32"
    if ref_p.is_file():
        ref_arr = np.fromfile(ref_p, "<f4").copy()
        ref_arr[:505 * 505] += ls_delta_i16.ravel().astype(np.float32)
        ref_arr.tofile(ref_p)

    # =========================================================================
    # STAGE 2: PAINT C_LayerInfo DIRT LAYER + CLEAR 100% GRASS ON PAD & ROAD
    # =========================================================================
    w_road_paint = (
        (1.0 - smooth(2.00, 3.35 + 0.35 * n_rut, dist_r))
        * smooth(0.0, 2.0, s_r + 2.0)
        * smooth(0.0, 2.5, r_total_len - s_r + 3.0)
    )
    pad_sdf_j = sw_pad_sdf_jagged(xx_s, yy_s)
    w_pad_paint = 1.0 - smooth(-0.8 + 0.8 * n_bank, 2.2 + 1.4 * n_bank, pad_sdf_j)
    w_dirt_s = np.clip(np.maximum(w_road_paint, w_pad_paint), 0.0, 1.0) * roi_fade

    full_dirt_u8 = np.zeros((SIDE, SIDE), dtype="u1")
    full_dirt_u8[iy0:iy1, ix0:ix1] = np.rint(w_dirt_s * 255.0).clip(0, 255).astype("u1")
    paint[:, :, 0] = np.maximum(paint[:, :, 0], full_dirt_u8)
    paint.tofile(ter_dir / "paint.rg8")

    ls_paint_u8 = full_dirt_u8[iy_ls0:iy_ls0 + 505, ix_ls0:ix_ls0 + 505].copy()
    ls_paint_u8.tofile(ter_dir / "steamworkshop-landscape-paint.u8")

    study_dirt_p = ter_dir / "Grass/study_dirt_2m.u8"
    if study_dirt_p.is_file():
        sd = np.fromfile(study_dirt_p, "u1").reshape(253, 253).copy()
        sd_new = maximum_filter(ls_paint_u8, size=3)[::2, ::2]
        np.maximum(sd, sd_new).tofile(study_dirt_p)

    # Clear 100% of near_grass.u8, T_ContinuousMeadowField, and meadow-fine.f32 on pad & road!
    clear_full = np.zeros((SIDE, SIDE), dtype=np.float32)
    clear_full[iy0:iy1, ix0:ix1] = np.clip(np.maximum(w_dirt_s, 1.0 - smooth(0.5, 2.8, pad_sdf_j)), 0.0, 1.0)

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
                rem = (ng[tj, ti] != 0) & (grid_at(clear_full, gx_p, gy_p) > 0.14)
                near_removed += int(rem.sum())
                ng[tj, ti][rem] = 0
        ng.tofile(ng_path)

    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    clear_1024 = 0.25 * (clear_full[:-1, :-1] + clear_full[1:, :-1] + clear_full[:-1, 1:] + clear_full[1:, 1:])
    cm_im[:, :, 0] *= (1.0 - smooth(0.08, 0.60, clear_1024))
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
    print(f"[GRASS-CLEAR] near_grass removed={near_removed}, meadow-fine {len(fine)}->{len(fine_kept)}", flush=True)

    # =========================================================================
    # STAGE 3: EXPAND ALL 4 R48 ROAD SHADER FIELDS WESTWARD ALONG Y TO
    #          ORIGIN=(-544, -240), SIZE=(832, 1200) (+0.00 MB VRAM!)
    # =========================================================================
    old_wear = np.asarray(Image.open(FC71_ROOT / "RoadMix/T_RoadWearField.png").convert("RGBA"))
    old_mix  = np.asarray(Image.open(FC71_ROOT / "RoadMix/T_RoadMixField.png").convert("RGBA"))
    old_trk  = np.asarray(Image.open(FC71_ROOT / "RoadMix/T_TrackFrames.png").convert("RGBA"))
    old_leaf = np.asarray(Image.open(FC71_ROOT / "RoadMix/Leaves/T_ShoulderLeafField.png").convert("L"))

    wear_im = resample_y_domain(old_wear, (0, 0, 0, 128))
    mix_im  = resample_y_domain(old_mix,  (0, 0, 0, 128))
    trk_im  = resample_y_domain(old_trk,  (0, 128, 128, 0))
    leaf_im = resample_y_domain(old_leaf, 0)

    # A) Paint Steam Workshop road + yard into T_RoadWearField (1024x1024)
    wh, ww = wear_im.shape[:2]
    dx_w, dy_w = NEW_SIZE[0] / ww, NEW_SIZE[1] / wh
    wx0 = max(0, int(math.floor((12.0 - NEW_ORIGIN[0]) / dx_w)))
    wx1 = min(ww, int(math.ceil((118.0 - NEW_ORIGIN[0]) / dx_w)))
    wy0 = max(0, int(math.floor((-214.0 - NEW_ORIGIN[1]) / dy_w)))
    wy1 = min(wh, int(math.ceil((-52.0 - NEW_ORIGIN[1]) / dy_w)))
    gy_w, gx_w = np.indices((wy1 - wy0, wx1 - wx0), dtype=np.float32)
    px_w = NEW_ORIGIN[0] + (gx_w + wx0 + 0.5) * dx_w
    py_w = NEW_ORIGIN[1] + (gy_w + wy0 + 0.5) * dy_w
    dw, latw, sw, _, _, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, px_w, py_w)
    w_rad = 2.15 + 0.28 * np.sin(sw * 0.16 + np.sign(latw) * 1.1) + 0.14 * np.sin(0.37 * px_w + 0.25 * py_w)
    w_cap = smooth(0.0, 1.8, sw + 1.8) * smooth(0.0, 2.5, r_total_len - sw + 3.0)
    wv_road = (1.0 - smooth(w_rad - 0.55, w_rad + 1.30, dw)) * w_cap
    wv_pad  = 1.0 - smooth(-0.6, 2.6, sw_pad_sdf_jagged(px_w, py_w))
    wv = np.maximum(wv_road, wv_pad)
    macro_w = np.clip(0.5 + 0.25 * np.sin(px_w * 0.113 + py_w * 0.074) + 0.15 * np.sin(py_w * 0.29 - px_w * 0.09), 0.0, 1.0)
    swear = wear_im[wy0:wy1, wx0:wx1]
    swear[:, :, 0] = np.maximum(swear[:, :, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
    swear[:, :, 3] = np.where(wv > 0.03, np.rint(macro_w * 255.0).clip(0, 255).astype("u1"), swear[:, :, 3])
    wear_im[wy0:wy1, wx0:wx1] = swear
    Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

    # B) Paint Steam Workshop road + yard into T_RoadMixField, T_TrackFrames & T_ShoulderLeafField (2048x2048)
    fh, fw = mix_im.shape[:2]
    dx_f, dy_f = NEW_SIZE[0] / fw, NEW_SIZE[1] / fh
    fx0 = max(0, int(math.floor((12.0 - NEW_ORIGIN[0]) / dx_f)))
    fx1 = min(fw, int(math.ceil((118.0 - NEW_ORIGIN[0]) / dx_f)))
    fy0 = max(0, int(math.floor((-214.0 - NEW_ORIGIN[1]) / dy_f)))
    fy1 = min(fh, int(math.ceil((-52.0 - NEW_ORIGIN[1]) / dy_f)))
    gy_f, gx_f = np.indices((fy1 - fy0, fx1 - fx0), dtype=np.float32)
    fx = NEW_ORIGIN[0] + (gx_f + fx0 + 0.5) * dx_f
    fy = NEW_ORIGIN[1] + (gy_f + fy0 + 0.5) * dy_f

    gy_n, gx_n = np.gradient(gaussian_filter(z_new_m, 1.2))
    gx_f_sl = grid_at(gx_n, fx, fy)
    gy_f_sl = grid_at(gy_n, fx, fy)
    slope_f = np.hypot(gx_f_sl, gy_f_sl)
    lap_z = gaussian_filter(z_new_m, 2.2) - gaussian_filter(z_new_m, 0.8)
    concav_f = np.clip(grid_at(lap_z, fx, fy) * 8.0, 0.0, 1.0)

    nf_m  = warped_noise(rng, fx, fy, 18.0, 4.0, ((26.0, 0.52), (11.0, 0.32), (4.5, 0.16)))
    nf_el = warped_noise(rng, fx, fy, 9.0, 2.2, ((13.0, 0.45), (5.2, 0.35), (1.9, 0.20)))
    nf_er = warped_noise(rng, fx + 31.7, fy - 19.3, 9.5, 2.3, ((12.0, 0.45), (4.8, 0.35), (1.8, 0.20)))
    nf_r  = warped_noise(rng, fx, fy, 7.5, 1.8, ((16.0, 0.42), (6.0, 0.36), (2.1, 0.22)))
    nf_wv = fbm_field(rng, fx, fy, [(18.0, 0.62), (7.5, 0.38)])
    nf_d  = fbm_field(rng, fx, fy, [(3.2, 0.55), (1.2, 0.45)])

    df, latf, sf, txf, tyf, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, fx, fy)
    cap_f = smooth(0.0, 1.5, sf + 1.5) * smooth(0.0, 2.5, r_total_len - sf + 3.5)
    edge_n = np.where(latf >= 0.0, nf_el, nf_er)
    rw_f = 2.85 + 0.42 * edge_n
    band_road = (1.0 - smooth(rw_f - 0.35, rw_f + 1.55 + 0.40 * nf_d, df)) * cap_f

    lat_sh_f = latf - 0.18 * nf_wv
    rl_f = np.exp(-((lat_sh_f - 0.78) / 0.36) ** 2)
    rr_f = np.exp(-((lat_sh_f + 0.78) / 0.36) ** 2)
    rut_f = np.clip((rl_f + rr_f) * np.clip(0.68 + 0.32 * nf_r, 0.22, 1.0) * (1.0 - smooth(2.1, 3.0, df)) * cap_f, 0.0, 1.0)
    grav_road = np.clip(0.18 + 0.24 * smooth(0.08, 0.26, slope_f) + 0.12 * np.clip(nf_m, 0.0, 1.0), 0.0, 0.65) * band_road
    roots_road = smooth(rw_f - 1.35, rw_f - 0.10, df) * (1.0 - smooth(rw_f + 0.65, rw_f + 2.55, df)) * np.clip(0.74 + 0.32 * nf_el, 0.0, 1.0) * cap_f
    x_sl = -tyf * gx_f_sl + txf * gy_f_sl
    cut_toe = smooth(0.11, 0.28, np.abs(x_sl)) * np.exp(-((latf - np.sign(x_sl) * (rw_f - 0.15)) / 1.15) ** 2) * cap_f
    low_gr = 1.0 - smooth(0.08, 0.22, slope_f)
    moist_road = np.clip((0.46 * rut_f + 0.32 * concav_f + 0.24 * np.clip(-nf_m, 0.0, 1.0)) * low_gr * band_road, 0.0, 0.86)
    for ps in puddle_sites:
        cs_a, sn_a = math.cos(ps["ang"]), math.sin(ps["ang"])
        du = ((fx - ps["x"]) * cs_a + (fy - ps["y"]) * sn_a) / (ps["rx"] * 1.15)
        dv = (-(fx - ps["x"]) * sn_a + (fy - ps["y"]) * cs_a) / (ps["ry"] * 1.15)
        pm = np.maximum(0.0, 1.0 - (du * du + dv * dv))
        moist_road = np.maximum(moist_road, np.clip(pm * 0.92, 0.0, 0.92))

    # Industrial Steam Workshop Yard: compacted dark gravelly cinder-earth + organic wooded verge rim (no polka dots!)
    pad_sdf_f = sw_pad_sdf_jagged(fx, fy)
    pad_band  = 1.0 - smooth(-0.6, 2.8 + 0.60 * nf_d, pad_sdf_f)
    pad_grav  = (1.0 - smooth(-3.5, 1.4, pad_sdf_f)) * np.clip(0.26 + 0.14 * nf_m, 0.12, 0.45)
    pad_roots = smooth(-2.8, 1.0, pad_sdf_f) * (1.0 - smooth(1.6, 4.4, pad_sdf_f)) * np.clip(0.75 + 0.28 * nf_el, 0.2, 1.0)
    pad_moist = (1.0 - smooth(-2.2, 2.2, pad_sdf_f)) * np.clip(0.24 + 0.22 * (-nf_m), 0.0, 0.48)

    band_tot  = np.maximum(band_road, pad_band)
    grav_tot  = np.maximum(grav_road, pad_grav)
    roots_tot = np.maximum(roots_road, pad_roots)
    moist_tot = np.maximum(moist_road, pad_moist)

    smix = mix_im[fy0:fy1, fx0:fx1]
    smix[:, :, 0] = np.maximum(smix[:, :, 0], np.rint(band_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 1] = np.maximum(smix[:, :, 1], np.rint(grav_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 2] = np.maximum(smix[:, :, 2], np.rint(roots_tot * 255.0).clip(0, 255).astype("u1"))
    macro_a = np.clip(0.50 + 0.36 * np.clip(nf_m, -1.0, 1.0), 0.18, 0.88)
    smix[:, :, 3] = np.where(band_tot > 0.05, np.rint(macro_a * 255.0).clip(0, 255).astype("u1"), smix[:, :, 3])
    mix_im[fy0:fy1, fx0:fx1] = smix

    strk = trk_im[fy0:fy1, fx0:fx1]
    upd_c = band_road > 0.06
    strk[:, :, 0] = np.maximum(strk[:, :, 0], np.rint(rut_f * 255.0).clip(0, 255).astype("u1"))
    strk[:, :, 1] = np.where(upd_c, np.rint((txf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 1])
    strk[:, :, 2] = np.where(upd_c, np.rint((tyf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 2])
    strk[:, :, 3] = np.maximum(strk[:, :, 3], np.rint(moist_tot * 255.0).clip(0, 255).astype("u1"))
    trk_im[fy0:fy1, fx0:fx1] = strk

    drift_n = warped_noise(rng, fx, fy, 6.5, 1.8, ((9.5, 0.45), (3.8, 0.35), (1.4, 0.20)))
    gust_n  = warped_noise(rng, fx + 53.1, fy - 27.4, 4.0, 1.1, ((5.0, 0.55), (1.8, 0.45)))
    shld_lit = roots_tot * np.clip(0.60 + 0.38 * drift_n, 0.0, 1.0)
    toe_lit  = cut_toe * np.clip(0.76 + 0.28 * drift_n, 0.0, 1.0)
    rut_lit  = rut_f * smooth(0.35, 1.10, gust_n) * 0.38
    pad_lit  = pad_band * smooth(-2.0, 2.2, pad_sdf_f) * np.clip(0.42 + 0.44 * drift_n, 0.0, 0.90)
    leaf_tot = np.clip(np.maximum.reduce([shld_lit * 0.96, toe_lit * 0.96, rut_lit, pad_lit * 0.88]), 0.0, 1.0)
    leaf_im[fy0:fy1, fx0:fx1] = np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(leaf_tot * 255.0).clip(0, 255).astype("u1"))

    Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(leaf_im).save(leaves_dir / "T_ShoulderLeafField.png")
    print("[ROAD-FIELDS] Expanded R48 Road fields -> ORIGIN=(-544,-240) SIZE=(832,1200) & painted SteamWorkshop road+yard!", flush=True)

    # =========================================================================
    # STAGE 4: PRUNE HillsLandscape/planting.bin & harvest-trees.f32
    # =========================================================================
    r_tree = cKDTree(r_pts)
    h_rec = np.fromfile(hills_dir / "planting.bin", dtype=POINT)
    hx_m, hy_m = h_rec["x"] * 0.01, h_rec["y"] * 0.01
    hsdf_j = sw_pad_sdf_jagged(hx_m, hy_m)
    hd_rd = r_tree.query(np.column_stack((hx_m, hy_m)))[0]
    is_canopy = np.isin(h_rec["slot"], [0, 1])
    prune_h = (hsdf_j <= 2.4) | (hd_rd <= 3.1) | (is_canopy & (hsdf_j <= 5.4)) | (is_canopy & (hd_rd <= 4.3))
    h_kept = h_rec[~prune_h]
    h_kept.tofile(hills_dir / "planting.bin")

    ht_path = hills_dir / "harvest-trees.f32"
    ht_pruned = 0
    ht_kept_xy = np.zeros((0, 2), dtype=np.float32)
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        hscale = 100.0 if float(np.abs(ht[:, 0]).max()) > 2000.0 else 1.0
        tx_m, ty_m = ht[:, 0] / hscale, ht[:, 1] / hscale
        tsdf = sw_pad_sdf_jagged(tx_m, ty_m)
        td_rd = r_tree.query(np.column_stack((tx_m, ty_m)))[0]
        keep_ht = (tsdf > 5.0) & (td_rd > 4.2)
        ht_pruned = int((~keep_ht).sum())
        ht_kept = ht[keep_ht]
        ht_kept.astype("<f4").tofile(ht_path)
        ht_kept_xy = np.column_stack((tx_m[keep_ht], ty_m[keep_ht])).astype(np.float32)
    print(f"[SW-HILLS] Pruned Hills={int(prune_h.sum())}, HarvestTrees={ht_pruned}", flush=True)

    # =========================================================================
    # STAGE 5: APPEND FULL R58/R71 6-BAND ROADSIDE PCG (BANDS 0..6) + YARD RIM
    # =========================================================================
    verge_cat = json.loads((R58_ROOT / "road-verge-r58-catalog.json").read_text(encoding="utf-8"))["meshes"]
    by_role: dict[str, list[dict]] = {}
    for row in verge_cat:
        if row["layer"] == "Grass" and float(row["size_cm"][2]) < 5.0:
            continue
        by_role.setdefault(row["role"], []).append(row)

    gravel_fine    = by_role.get("rock_gravel_fine", []) or by_role.get("rock_gravel_cluster", [])
    gravel_coarse  = by_role.get("rock_gravel_cluster", []) or gravel_fine
    curb_cobbles   = by_role.get("rock_curb_cobble", [])
    curb_mossy     = by_role.get("rock_curb_mossy", [])
    fol_curb_weed  = by_role.get("fol_curb_weed", [])
    fol_curb_moss  = by_role.get("fol_curb_moss", [])
    fol_verge_grs  = by_role.get("fol_verge_grass", [])
    fol_bank_scrub = by_role.get("fol_bank_scrub", [])
    center_rosettes  = [r for r in (fol_curb_weed + fol_curb_moss) if r["pack_role"] in ("weed_curbside_a", "weed_curbside_b", "weed_leafy_a", "weed_wood_sorrel")]
    center_low_grass = [r for r in fol_verge_grs if r["pack_role"] in ("grass_clumps_a", "grass_tundra_verge", "grass_dry_tuft")]

    palette    = [ln.strip() for ln in (road_dir / "reference-meshes.txt").read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    slot_rules = json.loads((road_dir / "road-slot-rules.json").read_text(encoding="utf-8"))
    fence_spans = json.loads((road_dir / "fence-spans.json").read_text(encoding="utf-8"))
    r_rec = np.fromfile(road_dir / "planting.bin", dtype=POINT)
    slot_map = {m: 16 + i for i, m in enumerate(palette)}

    def slot_of(mesh_path: str) -> int:
        if mesh_path not in slot_map:
            slot_map[mesh_path] = 16 + len(palette)
            palette.append(mesh_path)
            if mesh_path not in slot_rules:
                if "/VergeR58/" in mesh_path:
                    hit = next((c for c in verge_cat if c["mesh"] == mesh_path), None)
                    slot_rules[mesh_path] = {"role": hit["role"] if hit else "fol_curb_weed", "size_cm": hit["size_cm"] if hit else [40, 40, 25]}
                elif "Rocks" in mesh_path:
                    slot_rules[mesh_path] = {"role": "rock_boulder", "size_cm": [80, 80, 50]}
                elif "Wood" in mesh_path:
                    slot_rules[mesh_path] = {"role": "branch", "size_cm": [90, 30, 25]}
                else:
                    slot_rules[mesh_path] = {"role": "fol_fern", "size_cm": [60, 60, 40]}
        return slot_map[mesh_path]

    # Obstacle spatial index (remaining study trees + harvest trees + Hills trees)
    obs_list = []
    for fn in ("study_trees.f32", "study_obstacles.f32"):
        fp = ter_dir / "Grass" / fn
        if fp.is_file():
            arr = np.fromfile(fp, "<f4").reshape(-1, 3)
            keep_o = (r_tree.query(arr[:, :2])[0] > 3.2) & (sw_pad_sdf_jagged(arr[:, 0], arr[:, 1]) > 3.2)
            if np.any(keep_o):
                obs_list.append(arr[keep_o])
    if len(ht_kept_xy):
        obs_list.append(np.c_[ht_kept_xy, np.full(len(ht_kept_xy), 0.60, dtype=np.float32)])
    h_stand = h_kept[h_kept["slot"] < 2]
    if len(h_stand):
        obs_list.append(np.c_[h_stand["x"] * 0.01, h_stand["y"] * 0.01, np.full(len(h_stand), 0.60, dtype=np.float32)])
    obs_arr = np.vstack(obs_list) if obs_list else np.zeros((0, 3), dtype=np.float32)
    obs_tree = cKDTree(obs_arr[:, :2]) if len(obs_arr) else None
    obs_max_r = float(obs_arr[:, 2].max()) + 0.45 if len(obs_arr) else 1.0

    gy_g, gx_g = np.gradient(gaussian_filter(z_new_m, 1.0))
    grade_g = np.hypot(gx_g, gy_g)

    def grade_at(xm: float, ym: float) -> float:
        return float(grid_at(grade_g, np.array([xm]), np.array([ym]))[0])

    def hits_obs(x: float, y: float, rad: float) -> bool:
        if obs_tree is None:
            return False
        for i_o in obs_tree.query_ball_point([x, y], obs_max_r + rad):
            if math.hypot(x - obs_arr[i_o, 0], y - obs_arr[i_o, 1]) < obs_arr[i_o, 2] + rad:
                return True
        return False

    def ok_road_verge(x: float, y: float, min_pad: float = 2.0, min_im: float = 2.4) -> bool:
        if not (14.0 < x < 114.0 and -212.0 < y < -55.0):
            return False
        if float(sw_pad_sdf_jagged(np.array([x]), np.array([y]))[0]) < min_pad:
            return False
        if float(im_yard_sdf_arr(np.array([x]), np.array([y]))[0]) < min_im:
            return False
        return True

    def fol_scale(row: dict, table: dict, mul: float = 1.0) -> float:
        lo, hi = table.get(row["pack_role"], (16.0, 28.0))
        th = float(rng.uniform(lo, hi)) * mul
        mh = max(6.0, float(row["size_cm"][2]))
        return float(max(0.32, min(1.80, th / mh)))

    def road_frame(s_val: float):
        j = min(int(np.searchsorted(r_sta, s_val)), len(r_pts) - 1)
        p = r_pts[j]; tg = r_tang[j]
        left = np.array([-tg[1], tg[0]], dtype=np.float64)
        yaw = math.degrees(math.atan2(float(tg[1]), float(tg[0])))
        return p, tg, left, yaw

    added = []
    bands: dict[str, int] = {}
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

    def emit(x: float, y: float, yaw: float, sc: float, mpath: str, tag: str, sep: float = 0.0):
        added.append((x * 100.0, y * 100.0, float(yaw), float(sc), slot_of(mpath)))
        bands[tag] = bands.get(tag, 0) + 1
        if sep > 0.0:
            cluster_bins.setdefault((int(math.floor(x / 2.0)), int(math.floor(y / 2.0))), []).append((x, y, sep))

    # Band 0: Discontinuous low center crown rosettes, short grass sprigs & grit pebbles (|lat| <= 0.38 m)
    s_at = 7.0
    while s_at < r_total_len - 8.0:
        p, _, left, yaw = road_frame(s_at)
        n_v = organic_noise(float(p[0]), float(p[1]))
        if n_v > 0.42:
            for _ in range(int(rng.integers(1, 3))):
                lat_c = float(rng.uniform(-0.34, 0.34))
                pt = p + left * lat_c
                x, y = float(pt[0]), float(pt[1])
                if not ok_road_verge(x, y, min_pad=2.4, min_im=3.0):
                    continue
                roll = rng.random()
                if roll < 0.52 and center_rosettes:
                    row = center_rosettes[int(rng.integers(len(center_rosettes)))]
                    emit(x, y, float(rng.uniform(-180, 180)), fol_scale(row, CENTER_TARGET_HEIGHT_CM), row["mesh"], "B0_CenterRosette")
                elif roll < 0.85 and center_low_grass:
                    row = center_low_grass[int(rng.integers(len(center_low_grass)))]
                    emit(x, y, float(rng.uniform(-180, 180)), fol_scale(row, CENTER_TARGET_HEIGHT_CM), row["mesh"], "B0_CenterLowGrass")
                elif gravel_fine:
                    row = gravel_fine[int(rng.integers(len(gravel_fine)))]
                    emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.32, 0.56)), row["mesh"], "B0_CenterGritPebble")
        s_at += float(rng.uniform(2.6, 4.8))

    # Bands 1..5 along BOTH sides of the 135 m haul road
    s_at = 4.5
    while s_at < r_total_len - 5.0:
        p, _, left, yaw = road_frame(s_at)
        for side in (-1.0, 1.0):
            # Band 1: Buried shoulder gravel clusters (1.65..3.10 m)
            if gravel_fine and rng.random() < 0.86:
                for _ in range(int(rng.integers(2, 5))):
                    lat_g = side * float(rng.uniform(1.65, 3.15))
                    pt = p + left * lat_g + np.array([rng.uniform(-0.65, 0.65), rng.uniform(-0.65, 0.65)])
                    x, y = float(pt[0]), float(pt[1])
                    if ok_road_verge(x, y, min_pad=1.6, min_im=2.0):
                        pool = gravel_coarse if abs(lat_g) > 2.35 else gravel_fine
                        row = pool[int(rng.integers(len(pool)))]
                        emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.42, 0.88)), row["mesh"], "B1_GravelCluster")

            # Band 2: Curb cobbles & mossy edge stones (2.15..3.55 m)
            if (curb_cobbles or curb_mossy) and rng.random() < 0.52:
                lat_c = side * float(rng.uniform(2.15, 3.55))
                pt = p + left * lat_c
                x, y = float(pt[0]), float(pt[1])
                if ok_road_verge(x, y, min_pad=1.8, min_im=2.2) and cluster_free(x, y, 0.95) and not hits_obs(x, y, 0.45):
                    if curb_mossy and rng.random() < 0.34:
                        row = curb_mossy[int(rng.integers(len(curb_mossy)))]
                        emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.45, 0.84)), row["mesh"], "B2_CurbMossy", sep=0.90)
                    elif curb_cobbles:
                        row = curb_cobbles[int(rng.integers(len(curb_cobbles)))]
                        emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.55, 1.02)), row["mesh"], "B2_CurbCobble", sep=0.75)

            # Band 3: Curbside weeds & plantain (2.05..3.85 m)
            weed_pool = fol_curb_weed + fol_curb_moss
            if weed_pool and rng.random() < 0.78:
                pt = p + left * (side * float(rng.uniform(2.05, 3.85)))
                cx, cy = float(pt[0]), float(pt[1])
                if ok_road_verge(cx, cy, min_pad=1.8, min_im=2.2) and grade_at(cx, cy) < 0.54:
                    row = weed_pool[int(rng.integers(len(weed_pool)))]
                    for _ in range(int(rng.integers(2, 4))):
                        x, y = cx + float(rng.uniform(-0.75, 0.75)), cy + float(rng.uniform(-0.75, 0.75))
                        if ok_road_verge(x, y, min_pad=1.6, min_im=2.0) and float(r_tree.query([x, y])[0]) >= 1.95:
                            emit(x, y, float(rng.uniform(-180, 180)), fol_scale(row, FOL_TARGET_HEIGHT_CM), row["mesh"], "B3_CurbWeed")

            # Band 4: Outer verge grass tufts & dead bank scrub (2.85..5.60 m)
            if fol_verge_grs and rng.random() < 0.68:
                pt = p + left * (side * float(rng.uniform(2.85, 5.45)))
                cx, cy = float(pt[0]), float(pt[1])
                if ok_road_verge(cx, cy, min_pad=2.0, min_im=2.4) and grade_at(cx, cy) < 0.54:
                    row = fol_verge_grs[int(rng.integers(len(fol_verge_grs)))]
                    for _ in range(int(rng.integers(1, 3))):
                        x, y = cx + float(rng.uniform(-0.85, 0.85)), cy + float(rng.uniform(-0.85, 0.85))
                        if ok_road_verge(x, y, min_pad=1.8, min_im=2.2) and float(r_tree.query([x, y])[0]) >= 2.60:
                            emit(x, y, float(rng.uniform(-180, 180)), fol_scale(row, FOL_TARGET_HEIGHT_CM), row["mesh"], "B4_VergeGrass")
            if fol_bank_scrub and rng.random() < 0.24:
                pt = p + left * (side * float(rng.uniform(3.40, 6.20)))
                x, y = float(pt[0]), float(pt[1])
                if ok_road_verge(x, y, min_pad=2.2, min_im=2.5) and grade_at(x, y) < 0.50:
                    row = fol_bank_scrub[int(rng.integers(len(fol_bank_scrub)))]
                    emit(x, y, float(rng.uniform(-180, 180)), fol_scale(row, FOL_TARGET_HEIGHT_CM), row["mesh"], "B4_BankScrub")

            # Band 5: Fallen woodland twigs + low transitional ferns (2.75..6.80 m)
            if rng.random() < 0.30:
                pt = p + left * (side * float(rng.uniform(2.80, 6.20)))
                x, y = float(pt[0]), float(pt[1])
                if ok_road_verge(x, y, min_pad=2.0, min_im=2.4) and grade_at(x, y) < 0.45:
                    tw = VERGE_TWIG_MESHES[int(rng.integers(len(VERGE_TWIG_MESHES)))]
                    emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.05)), tw, "B5_WoodlandTwig")
            if rng.random() < 0.52:
                pt = p + left * (side * float(rng.uniform(3.10, 6.90)))
                x, y = float(pt[0]), float(pt[1])
                if ok_road_verge(x, y, min_pad=2.2, min_im=2.5) and grade_at(x, y) < 0.52:
                    fm, fh_cm, h0, h1 = VERGE_LOW_FERN_SPECS[int(rng.integers(len(VERGE_LOW_FERN_SPECS)))]
                    emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(h0, h1) / fh_cm), fm, "B5_LowFern")

            # Band 6: Cut-bank stabilization rocks, logs & hillside ferns (3.8..7.8 m)
            if rng.random() < 0.22:
                pt = p + left * (side * float(rng.uniform(3.9, 7.6)))
                x, y = float(pt[0]), float(pt[1])
                if ok_road_verge(x, y, min_pad=2.6, min_im=3.0) and grade_at(x, y) >= 0.08 and cluster_free(x, y, 1.45) and not hits_obs(x, y, 0.70):
                    rk = CUTBANK_ROCK_MESHES[int(rng.integers(len(CUTBANK_ROCK_MESHES)))]
                    emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.42, 0.78)), rk, "B6_CutBankRock", sep=1.40)
            if rng.random() < 0.08:
                pt = p + left * (side * float(rng.uniform(4.4, 8.0)))
                x, y = float(pt[0]), float(pt[1])
                if ok_road_verge(x, y, min_pad=3.0, min_im=3.2) and grade_at(x, y) <= 0.30 and cluster_free(x, y, 1.8) and not hits_obs(x, y, 0.90):
                    wd = CUTBANK_LOG_STUMP_MESHES[int(rng.integers(len(CUTBANK_LOG_STUMP_MESHES)))]
                    emit(x, y, yaw + float(rng.uniform(-35, 35)), float(rng.uniform(0.68, 0.96)), wd, "B6_CutBankWood", sep=1.75)
        s_at += float(rng.uniform(2.3, 3.8))

    # Workshop Yard Outer Skirt Organic Forest Rim Blending (100% outside flat pad & driveway mouth!)
    for _ in range(260):
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        rad = float(rng.uniform(11.0, 19.5))
        rx_m = SW_CENTER[0] + math.cos(ang) * rad
        ry_m = SW_CENTER[1] + math.sin(ang) * rad
        ys_j = float(sw_pad_sdf_jagged(np.array([rx_m]), np.array([ry_m]))[0])
        if not (0.8 <= ys_j <= 5.2):
            continue
        if float(r_tree.query([rx_m, ry_m])[0]) < 3.4:
            continue
        if math.hypot(rx_m - 74.75, ry_m + 164.80) < 5.5:
            continue
        if grade_at(rx_m, ry_m) > 0.48:
            continue
        roll = rng.random()
        if roll < 0.42 and (fol_curb_weed + fol_verge_grs):
            pool = fol_curb_weed + fol_verge_grs
            row = pool[int(rng.integers(len(pool)))]
            emit(rx_m, ry_m, float(rng.uniform(-180, 180)), fol_scale(row, FOL_TARGET_HEIGHT_CM), row["mesh"], "SW_RimGrass")
        elif roll < 0.68:
            fm, fh_cm, h0, h1 = VERGE_LOW_FERN_SPECS[int(rng.integers(len(VERGE_LOW_FERN_SPECS)))]
            emit(rx_m, ry_m, float(rng.uniform(-180, 180)), float(rng.uniform(h0, h1) / fh_cm), fm, "SW_RimFern")
        elif roll < 0.84 and gravel_fine:
            row = gravel_fine[int(rng.integers(len(gravel_fine)))]
            emit(rx_m, ry_m, float(rng.uniform(-180, 180)), float(rng.uniform(0.48, 0.90)), row["mesh"], "SW_RimGravel")
        elif cluster_free(rx_m, ry_m, 1.3) and not hits_obs(rx_m, ry_m, 0.7):
            if rng.random() < 0.55:
                rk = CUTBANK_ROCK_MESHES[int(rng.integers(len(CUTBANK_ROCK_MESHES)))]
                emit(rx_m, ry_m, float(rng.uniform(-180, 180)), float(rng.uniform(0.38, 0.72)), rk, "SW_RimRock", sep=1.25)
            else:
                sh = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                emit(rx_m, ry_m, float(rng.uniform(-180, 180)), float(rng.uniform(0.76, 1.12)), sh, "SW_RimShrub", sep=1.10)

    new_arr = np.array(added, dtype=POINT) if added else np.empty(0, dtype=POINT)
    merged_road = np.concatenate([r_rec, new_arr])
    merged_road.tofile(road_dir / "planting.bin")
    (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2) + "\n", encoding="utf-8")
    (road_dir / "fence-spans.json").write_text(json.dumps(fence_spans, indent=2) + "\n", encoding="utf-8")
    print(f"[SW-ROAD-PCG] Base={len(r_rec)} + Added={len(new_arr)} -> Total={len(merged_road)} | {bands}", flush=True)

    # =========================================================================
    # STAGE 6: 4-PANEL ENGINEERING QA BOARD (CONTOURS, SITE PLAN, GRADE PROFILE)
    # =========================================================================
    fig, axes = plt.subplots(2, 2, figsize=(16, 12), dpi=130)
    ls = LightSource(azdeg=315, altdeg=40)
    tan = np.array([0.74, 0.58, 0.39])

    # Panel 1: Wide Overview (Steam Workshop -> Red Road -> Iron Mine -> Witch Hut)
    vx0, vx1 = 10, 165
    vy0, vy1 = -215, -15
    wx_g = np.linspace(vx0, vx1, (vx1 - vx0) * 2 + 1)
    wy_g = np.linspace(vy0, vy1, (vy1 - vy0) * 2 + 1)
    WYG, WXG = np.meshgrid(wy_g, wx_g)
    zv = grid_at(z_new_m, WXG, WYG)
    pv = grid_at(paint[:, :, 0].astype(np.float32) / 255.0, WXG, WYG)
    rgb = ls.shade(np.flipud(zv), cmap=plt.cm.YlGn, vert_exag=2.4, blend_mode="soft")[:, :, :3]
    p_up = np.flipud(pv)
    rgb = rgb * (1.0 - p_up[:, :, None] * 0.82) + tan[None, None, :] * (p_up[:, :, None] * 0.82)
    axes[0, 0].imshow(rgb, extent=[vy0, vy1, vx0, vx1], aspect="equal")
    axes[0, 0].contour(wy_g, wx_g, zv, levels=np.arange(-6.0, 22.0, 1.0), colors="black", linewidths=0.4, alpha=0.45)
    axes[0, 0].plot(road_xyz[:, 1], road_xyz[:, 0], color="gold", lw=2.6, label=f"Steam Workshop Haul Road ({road_stats['length_m']}m, max {road_stats['max_longitudinal_grade']*100:.1f}%)")
    im_pts = np.loadtxt(ter_dir / "ironmine-road.csv", delimiter=",", skiprows=1)[:, :2]
    axes[0, 0].plot(im_pts[:, 1], im_pts[:, 0], color="white", lw=1.6, ls=":", label="Existing Iron Mine Haul Road")
    axes[0, 0].scatter([-39.0], [38.0], c="orangered", s=90, marker="s", edgecolor="white", zorder=9, label="Redridge Iron Mine (38,-39)")
    axes[0, 0].scatter([-44.0], [152.0], c="violet", s=80, marker="o", edgecolor="white", zorder=9, label="Witch Hut (152,-44)")
    axes[0, 0].scatter([-174.0], [83.0], c="cyan", s=100, marker="*", edgecolor="black", zorder=9, label="Steam Workshop (83,-174)")
    axes[0, 0].set_xlim(vy0, vy1); axes[0, 0].set_ylim(vx0, vx1)
    axes[0, 0].set_title("SteamWorkshop-R1 Overview (+X North UP, +Y East RIGHT)")
    axes[0, 0].set_xlabel("World Y (m)"); axes[0, 0].set_ylabel("World X (m)")
    axes[0, 0].legend(loc="upper left", fontsize=7.5)

    # Panel 2: Zoomed Steam Workshop Compound Footprint (Rotated Yaw=+82 deg)
    zx0, zx1 = 58, 108
    zy0, zy1 = -202, -146
    zx_g = np.linspace(zx0, zx1, (zx1 - zx0) * 4 + 1)
    zy_g = np.linspace(zy0, zy1, (zy1 - zy0) * 4 + 1)
    ZYG, ZXG = np.meshgrid(zy_g, zx_g)
    zz = grid_at(z_new_m, ZXG, ZYG)
    zp = grid_at(paint[:, :, 0].astype(np.float32) / 255.0, ZXG, ZYG)
    rgb2 = ls.shade(np.flipud(zz), cmap=plt.cm.YlGn, vert_exag=2.0, blend_mode="soft")[:, :, :3]
    zp_up = np.flipud(zp)
    rgb2 = rgb2 * (1.0 - zp_up[:, :, None] * 0.80) + tan[None, None, :] * (zp_up[:, :, None] * 0.80)
    axes[0, 1].imshow(rgb2, extent=[zy0, zy1, zx0, zx1], aspect="equal")
    axes[0, 1].contour(zy_g, zx_g, zz, levels=np.arange(-3.0, 6.0, 0.5), colors="black", linewidths=0.45, alpha=0.45)

    def plot_local_box(ax, lx0, lx1, ly0, ly1, label, col, alpha=0.55):
        corners = [sw_local_to_world(x, y) for x, y in [(lx0, ly0), (lx1, ly0), (lx1, ly1), (lx0, ly1), (lx0, ly0)]]
        ys = [c[1] for c in corners]; xs = [c[0] for c in corners]
        ax.fill(ys, xs, facecolor=col, alpha=alpha, edgecolor="white", lw=1.4)
        cx, cy = sw_local_to_world(0.5 * (lx0 + lx1), 0.5 * (ly0 + ly1))
        ax.text(cy, cx, label, color="white", fontsize=7.0, fontweight="bold", ha="center", va="center",
                bbox=dict(fc="black", alpha=0.5, pad=1.0, lw=0))

    # Note: UE5 local Y = -Blender Y!
    plot_local_box(axes[0, 1], -10.0, -5.4, -4.8,  0.0, "Boiler\nHouse", "#8B3A2B")
    plot_local_box(axes[0, 1],  -9.7, -5.7,  0.0,  3.1, "Boiler\nShelter", "#A0522D")
    plot_local_box(axes[0, 1],  -3.2,  6.6, -5.4,  2.6, "Main Workshop\nHall", "#B22222")
    plot_local_box(axes[0, 1],   6.6, 10.2, -4.9,  2.5, "Loading\nPorch", "#CD853F")
    plot_local_box(axes[0, 1],  -2.4,  0.8,  5.7,  8.2, "Coal\nBunker", "#4F4F4F")
    plot_local_box(axes[0, 1],   8.4, 10.6,  5.8,  8.0, "Cart", "#8B7355")
    ms_w = sw_local_to_world(11.85, 8.35)
    axes[0, 1].scatter([ms_w[1]], [ms_w[0]], c="yellow", s=70, marker="^", edgecolor="black", zorder=10, label="Stone Milestone")
    axes[0, 1].plot(road_xyz[:, 1], road_xyz[:, 0], color="gold", lw=2.4)
    axes[0, 1].set_xlim(zy0, zy1); axes[0, 1].set_ylim(zx0, zx1)
    axes[0, 1].set_title(f"Zoomed Steam Workshop Pad (Yaw={SW_YAW_DEG:.0f} deg, Flat Z={SW_DATUM_M:.2f} m)")
    axes[0, 1].set_xlabel("World Y (m)"); axes[0, 1].set_ylabel("World X (m)")
    axes[0, 1].legend(loc="lower left", fontsize=7.5)

    # Panel 3: Iron Mine West-SW Junction Clearance Verification
    jx0, jx1 = 14, 58
    jy0, jy1 = -78, -28
    jx_g = np.linspace(jx0, jx1, (jx1 - jx0) * 3 + 1)
    jy_g = np.linspace(jy0, jy1, (jy1 - jy0) * 3 + 1)
    JYG, JXG = np.meshgrid(jy_g, jx_g)
    jz = grid_at(z_new_m, JXG, JYG)
    jp = grid_at(paint[:, :, 0].astype(np.float32) / 255.0, JXG, JYG)
    rgb3 = ls.shade(np.flipud(jz), cmap=plt.cm.YlGn, vert_exag=2.0, blend_mode="soft")[:, :, :3]
    jp_up = np.flipud(jp)
    rgb3 = rgb3 * (1.0 - jp_up[:, :, None] * 0.80) + tan[None, None, :] * (jp_up[:, :, None] * 0.80)
    axes[1, 0].imshow(rgb3, extent=[jy0, jy1, jx0, jx1], aspect="equal")
    axes[1, 0].contour(jy_g, jx_g, jz, levels=np.arange(-4.0, 5.0, 0.5), colors="black", linewidths=0.45, alpha=0.45)
    axes[1, 0].plot(road_xyz[:, 1], road_xyz[:, 0], color="gold", lw=2.6, label="Incoming Workshop Road")
    for nm, wx_o, wy_o, col in [
        ("OreCrusher", 39.8, -52.8, "red"),
        ("OreHeap1",   33.2, -55.2, "orange"),
        ("SlagHeap2",  21.2, -54.8, "brown"),
        ("Ingots",     28.5, -51.6, "silver"),
        ("StumpA",     30.4, -60.4, "cyan"),
    ]:
        axes[1, 0].scatter([wy_o], [wx_o], c=col, s=90, edgecolor="black", zorder=10)
        axes[1, 0].text(wy_o + 0.8, wx_o + 0.8, nm, color="white", fontsize=7.5, fontweight="bold",
                        bbox=dict(fc="black", alpha=0.55, pad=1.0, lw=0))
    axes[1, 0].set_xlim(jy0, jy1); axes[1, 0].set_ylim(jx0, jx1)
    axes[1, 0].set_title("Iron Mine West-SW Entry Clearance Check (Zero Structure/Heap Overlap)")
    axes[1, 0].set_xlabel("World Y (m)"); axes[1, 0].set_ylabel("World X (m)")
    axes[1, 0].legend(loc="lower left", fontsize=7.5)

    # Panel 4: Longitudinal Elevation & Cut/Fill Profile
    axes[1, 1].plot(road_sta, road_z_nat, color="gray", ls="--", lw=1.6, label="Original Terrain Z (m)")
    axes[1, 1].plot(road_sta, road_xyz[:, 2], color="darkorange", lw=2.4, label=f"Graded Road Z (max grade {road_stats['max_longitudinal_grade']*100:.1f}%)")
    axes[1, 1].fill_between(road_sta, road_z_nat, road_xyz[:, 2], alpha=0.20, color="orange")
    axes[1, 1].grid(True, alpha=0.35)
    axes[1, 1].set_title("Haul Road Longitudinal Profile (Workshop -> Iron Mine)")
    axes[1, 1].set_xlabel("Station s (m)"); axes[1, 1].set_ylabel("Elevation Z (m)")
    axes[1, 1].legend(loc="upper right", fontsize=8.0)

    fig.tight_layout()
    qa_png = REVIEW_DIR / "steam_workshop_r1_terrain_and_road_plan.png"
    fig.savefig(qa_png)
    plt.close(fig)

    receipt = {
        "version": "SteamWorkshop-R1",
        "baseline": str(FC71_ROOT),
        "sw_center_m": list(SW_CENTER),
        "sw_yaw_deg": SW_YAW_DEG,
        "sw_datum_m": SW_DATUM_M,
        "pad_z_min_m": round(pad_z_min, 3),
        "pad_z_max_m": round(pad_z_max, 3),
        "max_cut_m": round(float((-full_delta_cm.min()) * 0.01), 2),
        "max_fill_m": round(float((full_delta_cm.max()) * 0.01), 2),
        "ls_delta_nonzero_px": int((ls_delta_i16 != 0).sum()),
        "ls_paint_nonzero_px": int((ls_paint_u8 > 0).sum()),
        "safety_delta_cm": safety,
        "near_grass_removed": near_removed,
        "meadow_fine_kept": int(len(fine_kept)),
        "hills_pruned": int(prune_h.sum()),
        "harvest_trees_pruned": ht_pruned,
        "field_origin_m": list(NEW_ORIGIN),
        "field_size_m": list(NEW_SIZE),
        "road": road_stats,
        "road_knots_cm": [[round(float(x) * 100.0, 1), round(float(y) * 100.0, 1)] for x, y in road_knots_m],
        "puddle_sites": puddle_sites,
        "road_pcg_prev": int(len(r_rec)),
        "road_pcg_added": int(len(new_arr)),
        "road_pcg_total": int(len(merged_road)),
        "road_pcg_bands": bands,
        "qa_png": str(qa_png),
    }
    (OUT_ROOT / "steamworkshop-r1-terrain-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("STEAM_WORKSHOP_R1_TERRAIN_OK:", json.dumps({k: v for k, v in receipt.items() if k != "road_knots_cm"}, indent=2), flush=True)


if __name__ == "__main__":
    main()
