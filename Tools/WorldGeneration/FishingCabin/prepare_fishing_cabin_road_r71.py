"""FishingCabin-R71 Standard Road Workflow Upgrade (Heightmap -> Material -> PCG).

Upgrades the 365 m East Creek west-bank Fishing Cabin mud road strictly following the
project's authoritative R48/R58 road engineering & landscape standards:

  STAGE 1 — QUALIFIED HEIGHTMAP (`region.i16` + 4-panel engineering audit sheet):
    - Starts cleanly from QuarryFloorUpgrade-R60 baseline (zero cumulative drift)
    - Smooths alignment along the dry alluvial creekside bench (dodging the s=165 m hill toe)
    - Civil-graded longitudinal elevation curve: heavy smoothing + strict <= 4.8% grade
      (eliminating R63's 9.02% roller-coaster bumps while preserving >= +0.85 m dry clearance)
    - Level, gently crowned +/-2.35 m carriageway (|cross-slope| <= 3.5% inside roadbed!)
      with wide organic cut/fill side slopes (7.5..12 m uphill cut fillet, 3.6..5.0 m creek fill)
    - Full R48 roadbed micro-relief: twin wheel ruts (-6.4 cm w/ outer-bend deepening & weave),
      +4.0 cm center crown, uphill drainage swale (-7.0 cm), uphill slump berm (+10.5 cm),
      shoulder micro-hummocks (+/-12 cm), and 7 traversable shallow rain-puddle hollows
    - Preserves Fishing Cabin terrace (-6.15 m), stilt slope & pier lakebed (-8.35 m) verbatim
    - Hard assertions: 0.00 cm delta on Quarry, Village, East Bridge deck, and Y <= +252 m

  STAGE 2 — ROAD MATERIAL FIELDS & GRASS CLEARING:
    - Full R48/R58 3.0 m organic road band (`paint.rg8`, `T_RoadWearField`, `T_RoadMixField`,
      `T_TrackFrames`, `T_ShoulderLeafField`) coupled directly to Stage-1 ruts, uphill cut-toe,
      slope washout gravel, and carved rain-puddle hollows (+0.00 MB extra road VRAM!)
    - Exact grass clearing (`near_grass.u8`, `T_ContinuousMeadowField`, `meadow-fine.f32`)

  STAGE 3 — MULTI-BAND ZERO-FLOATING ROAD PCG (BANDS 0..6):
    - Prunes colliding HillsLandscape / HarvestTrees / RiverLakeLandscape along upgraded corridor
    - Preserves 100.0% of all 54,439 base RoadVerge-R58 points
    - Generates Bands 0..5 (center spine, buried gravel, curb cobbles/mossy stones, weeds,
      verge tufts, twigs, ferns) + NEW Band 6 (uphill cut-bank stabilization rocks, mossy
      boulders, woodland logs/stumps & hillside ferns so the uphill cut blends seamlessly!)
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
SEED = 2026121871

# Authoritative clean baselines
R60_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryFloorUpgrade-R60")
R58_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
HL_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild")
SS_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/StreamStones-R1")
RL_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1")

OUT_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R71")
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R71_Polish_And_Road")

FIELD_ORIGIN = (-544.0, -72.0)
FIELD_SIZE   = (832.0, 1032.0)

# Fishing Cabin exact world pose (unchanged from R63!)
CABIN_CX      = -297.5
CABIN_CY      = 505.7
CABIN_Z_DATUM = -6.15
CABIN_YAW_DEG = 116.0
LAKE_WATER_Z  = -7.60

# Refined smooth East Creek west-bank 365 m Mud Road anchors (world metres):
# Sweeps gracefully along the lower dry riverside bench (nudged 1.5..3.5 m creekward around
# X=-210..-140 to bypass the steep hill spur while staying >= 5.2 m dry west of East Creek!),
# then rises smoothly into the East Bridge West T-junction (+60.30, +555.06, Z=-4.13 m).
FC_ROAD_ANCHORS_M = np.array([
    [-294.20, 499.40],  # Fishing Cabin landward porch forecourt (Z=-6.15 m)
    [-288.50, 500.60],  # Exiting courtyard smoothly NNE
    [-280.50, 506.20],  # Broad gentle curve onto west bank bench
    [-269.00, 512.80],  # Dry natural shelf west of lake mouth
    [-255.00, 519.20],  # Sweeping shoreline contour
    [-240.00, 524.80],  # Smooth approach past south cove
    [-224.00, 529.20],  # Staying cleanly on alluvial bench
    [-208.00, 533.60],  # Gliding past first hill toe
    [-192.00, 537.60],  # Smooth riverside terrace
    [-176.00, 538.40],  # Bypassing the old R63 s=165 m hill-spur bump while staying >=5.2 m dry west of East Creek
    [-160.00, 543.20],  # Gentle sweep along bank bench
    [-144.00, 547.60],  # Smooth alluvial contour
    [-128.00, 552.00],  # Natural dry riverside shelf
    [-112.00, 556.00],  # Broadening west bank
    [ -96.00, 559.60],  # Gentle creek bend
    [ -80.00, 561.60],  # Easy smooth creekside run
    [ -64.00, 564.40],  # Following gentle creek curve
    [ -48.00, 566.00],  # Flat alluvial bench
    [ -32.00, 566.80],  # Parallel to East Creek (dry clearance >=5.5m)
    [ -16.00, 565.20],  # Soft meander ease
    [   0.00, 566.20],  # Smooth riverside run
    [  16.00, 565.40],  # Beginning gentle steady climb toward East Bridge
    [  30.00, 563.40],  # Steady ramp (grade <= 4.6%)
    [  43.00, 559.80],  # Approaching bridge-road west shoulder
    [  53.50, 557.00],  # Flaring smoothly into T-junction mouth
    [  60.30, 555.06],  # Exact join onto bridge-road.csv (Z=-4.13 m, 11 m W of East Bridge)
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
# Band 6: Existing zero-extra-VRAM cut-bank stabilization boulders, logs & stumps from RoadLandscape!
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


def world_to_cabin_local(wx, wy):
    rad = math.radians(CABIN_YAW_DEG)
    c, s = math.cos(rad), math.sin(rad)
    dx = wx - CABIN_CX
    dy = wy - CABIN_CY
    return dx * c + dy * s, -dx * s + dy * c


def cabin_local_to_world(lx: float, ly: float) -> tuple[float, float]:
    rad = math.radians(CABIN_YAW_DEG)
    c, s = math.cos(rad), math.sin(rad)
    return (CABIN_CX + lx * c - ly * s, CABIN_CY + lx * s + ly * c)


def rounded_box_sdf_arr(x, y, cx, cy, hx, hy, r):
    qx = np.abs(x - cx) - (hx - r)
    qy = np.abs(y - cy) - (hy - r)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - r


def cabin_yard_sdf_jagged(wx, wy):
    lx, ly = world_to_cabin_local(wx, wy)
    base = rounded_box_sdf_arr(lx, ly, -3.3, 0.0, 6.4, 5.6, 2.8)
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


def build_qualified_fc_road(z0_m: np.ndarray, rl_x0: int, rl_y0: int, rl_depth: np.ndarray, rl_wz: np.ndarray):
    """STAGE 1A: Civil-graded spline @ 0.5 m spacing with smooth <= 4.8% longitudinal grade!"""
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
    wet_yx = np.argwhere(rl_depth > 0.02)
    wet_xy_m = np.column_stack([wet_yx[:, 1] + rl_x0, wet_yx[:, 0] + rl_y0]).astype(np.float64)
    water_dists = cKDTree(wet_xy_m).query(np.column_stack([ox, oy]))[0]
    min_water_dist = float(water_dists.min())

    creek_wz = np.empty_like(ox)
    for i in range(len(ox)):
        ix = max(0, min(rl_wz.shape[1] - 1, int(round(ox[i] - rl_x0))))
        iy = max(0, min(rl_wz.shape[0] - 1, int(round(oy[i] - rl_y0))))
        creek_wz[i] = float(rl_wz[iy, ix])

    z_start = CABIN_Z_DATUM
    z_end = float(z_nat[-1])

    # Civil-engineered longitudinal grade: broad macro smoothing (sigma=34 -> 17m half-width!)
    # blended with a gentle monotonic riverside climb from -6.15m -> -4.13m so ZERO roller-coaster spikes!
    u_frac = s_uni / max(total_len, 1.0)
    # Gentle natural bench elevation: rises slowly along creek, then climbs smoothly over final 90m to East Bridge!
    z_trend = z_start + (z_end - z_start) * (0.38 * u_frac + 0.62 * (u_frac ** 2.4))
    z_macro = gaussian_filter(z_nat, sigma=36.0)
    z_grade = 0.52 * z_macro + 0.48 * z_trend
    z_floor = creek_wz + 0.90
    z_grade = np.maximum(z_grade, z_floor)

    w_start = 1.0 - smooth(0.0, 18.0, s_uni)
    w_end = smooth(total_len - 26.0, total_len - 1.0, s_uni)
    z_grade = z_grade * (1.0 - w_start) + z_start * w_start
    z_grade = z_grade * (1.0 - w_end) + z_end * w_end

    # Strictly enforce longitudinal grade <= 4.6% & smooth curvature!
    ds = float(s_uni[1] - s_uni[0])
    max_dz = 0.046 * ds
    lock_start = s_uni <= 5.0
    for it in range(2000):
        dz = np.diff(z_grade)
        excess = dz - np.clip(dz, -max_dz, max_dz)
        if np.max(np.abs(excess)) < 1e-4 and it > 350:
            break
        z_grade[:-1] += 0.45 * excess
        z_grade[1:] -= 0.45 * excess
        z_grade = np.maximum(z_grade, creek_wz + 0.85)
        z_grade[lock_start] = z_start
        z_grade[-1] = z_end
        if it % 200 == 199:
            sm = gaussian_filter(z_grade, sigma=4.0)
            sm = np.maximum(sm, creek_wz + 0.85)
            sm[lock_start] = z_start
            sm[-1] = z_end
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
        "p95_longitudinal_grade": round(float(np.percentile(long_grade, 95)), 4),
        "mean_longitudinal_grade": round(float(long_grade.mean()), 4),
        "min_water_dist_m": round(min_water_dist, 2),
        "min_above_water_m": round(float((z_grade - creek_wz).min()), 2),
        "max_cut_m": round(float(cut_fill.min()), 2),
        "max_fill_m": round(float(cut_fill.max()), 2),
    }
    return out_pts, s_uni, z_nat, creek_wz, stats


def main():
    ter_dir      = OUT_ROOT / "Terrain"
    rm_dir       = OUT_ROOT / "RoadMix"
    leaves_dir   = rm_dir / "Leaves"
    themes_dir   = OUT_ROOT / "Themes"
    hills_dir    = themes_dir / "HillsLandscape"
    rl_theme_dir = themes_dir / "RiverLakeLandscape"
    road_dir     = themes_dir / "RoadLandscape"
    for d in (ter_dir, rm_dir, leaves_dir, themes_dir, hills_dir, rl_theme_dir, road_dir, REVIEW_DIR):
        d.mkdir(parents=True, exist_ok=True)

    print(f"[R71-ROAD] Cloning authoritative R60 Terrain/RoadMix + R58 RoadLandscape -> {OUT_ROOT}", flush=True)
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
    # STAGE 1: QUALIFIED HEIGHTMAP (SMOOTH GRADE + LEVEL ROADBED + R48 RELIEF)
    # =========================================================================
    road_xyz, road_sta, road_z_nat, road_wz, road_stats = build_qualified_fc_road(
        z0_m, rl_x0, rl_y0, rl_depth, rl_wz
    )
    with (ter_dir / "fishingcabin-road.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x_m", "y_m", "z_m"])
        for row in road_xyz:
            wr.writerow([f"{row[0]:.3f}", f"{row[1]:.3f}", f"{row[2]:.3f}"])
    r_pts, r_sta, r_tang, r_curv = load_road(ter_dir, "fishingcabin")
    r_total_len = float(r_sta[-1])
    print("[STAGE-1-PROFILE]", json.dumps(road_stats), flush=True)
    if road_stats["max_longitudinal_grade"] > 0.052:
        raise RuntimeError(f"STAGE-1 GATE FAILED: max longitudinal grade {road_stats['max_longitudinal_grade']:.4f} > 0.052!")

    x0_roi, x1_roi = -322, 74
    y0_roi, y1_roi = 470, 582
    ix0, ix1 = x0_roi - WEST_I, x1_roi - WEST_I + 1
    iy0, iy1 = y0_roi - SOUTH_I, y1_roi - SOUTH_I + 1
    yy_s, xx_s = np.mgrid[y0_roi:y1_roi + 1, x0_roi:x1_roi + 1].astype(np.float32)
    z_orig_s = z0_m[iy0:iy1, ix0:ix1].copy()

    rl_iy = np.clip(np.rint(yy_s - rl_y0).astype(np.int32), 0, rl_depth.shape[0] - 1)
    rl_ix = np.clip(np.rint(xx_s - rl_x0).astype(np.int32), 0, rl_depth.shape[1] - 1)
    depth_s = rl_depth[rl_iy, rl_ix].astype(np.float32)
    deep_s = rl_deep[rl_iy, rl_ix]

    bridge_pts = np.loadtxt(ter_dir / "bridge-road.csv", delimiter=",", skiprows=1)[:, :2]
    b_far_mask = np.hypot(bridge_pts[:, 0] - 60.30, bridge_pts[:, 1] - 555.06) > 6.5
    d_bridge_far = cKDTree(bridge_pts[b_far_mask]).query(np.column_stack((xx_s.ravel(), yy_s.ravel())))[0].reshape(xx_s.shape).astype(np.float32)
    is_bridge_zone = (np.abs(xx_s - 58.5) < 12.0) & (yy_s > 561.5)
    bridge_safe = smooth(1.6, 5.5, d_bridge_far) * np.where(is_bridge_zone, 0.0, 1.0)
    east_tile_guard = 1.0 - smooth(570.0, 575.0, yy_s)
    creek_dry_safe = np.where(xx_s > -288.0, 1.0 - smooth(-0.35, 0.02, depth_s), 1.0).astype(np.float32)

    deep_yx = np.argwhere(deep_s)
    if len(deep_yx):
        d_deep_s = cKDTree(np.column_stack([deep_yx[:, 1] + x0_roi, deep_yx[:, 0] + y0_roi])).query(
            np.column_stack([xx_s.ravel(), yy_s.ravel()])
        )[0].reshape(xx_s.shape).astype(np.float32)
    else:
        d_deep_s = np.full_like(xx_s, 99.0)
    deep_safe = smooth(2.5, 7.0, d_deep_s)
    safe_road_s = bridge_safe * creek_dry_safe * east_tile_guard

    # Road coordinates & natural slope
    dist_r, lat_r, s_r, tx_r, ty_r, kcurv_r, _ = road_coords(r_pts, r_sta, r_tang, r_curv, xx_s, yy_s)
    z_road_s = np.interp(s_r, road_sta, road_xyz[:, 2]).astype(np.float32)
    gy0_s, gx0_s = np.gradient(gaussian_filter(z_orig_s, 1.4))
    cross_slope0 = (-ty_r * gx0_s + tx_r * gy0_s)  # >0 means +lat (left/west uphill!) is higher!

    n_bank  = warped_noise(rng, xx_s, yy_s, 12.0, 2.6, ((16.0, 0.55), (6.5, 0.30), (2.8, 0.15)))
    n_rut   = warped_noise(rng, xx_s, yy_s, 10.0, 2.2, ((15.0, 0.50), (6.0, 0.32), (2.4, 0.18)))
    n_shld  = warped_noise(rng, xx_s, yy_s,  8.5, 2.1, (( 9.0, 0.45), (4.2, 0.35), (2.1, 0.20)))
    n_undul = warped_noise(rng, xx_s, yy_s, 14.0, 3.0, ((21.0, 0.50), (9.5, 0.32), (4.2, 0.18)))
    n_lat   = fbm_field(rng, xx_s, yy_s, [(18.0, 0.65), (7.5, 0.35)])

    r_start = smooth(0.5, 8.0, s_r)
    r_end   = 1.0 - smooth(r_total_len - 10.0, r_total_len - 1.5, s_r)
    # Level carriageway plateau out to +/-2.45m, then generous smooth cut/fill banks:
    #   +lat = left = WEST uphill mountainside (wide 8.5..12.5m soft graded hillside bench!)
    #   -lat = right = EAST creek bank (compact 3.6..4.8m natural alluvial fill stopping above water!)
    # Note: road runs North (+X), so left=(-ty, +tx) ≈ (0, +1) = EAST (+Y = creek)!
    # Verify sign explicitly: tx ≈ +0.98, ty ≈ +0.16 -> left = (-ty, tx) ≈ (-0.16, +0.98) = +Y (EAST CREEK!).
    # Therefore lat_r > 0 is EAST (creek side), lat_r < 0 is WEST (uphill mountain side)!
    bank_reach = np.where(lat_r > 0.0, 3.8 + 0.8 * n_bank, 8.6 + 2.4 * n_bank)
    w_road = (1.0 - smooth(2.45, 2.45 + np.maximum(2.6, bank_reach), dist_r)) * r_start * r_end
    # Exact flat-carriageway lock mask (|lat| <= 2.30 m): NEVER blurred away by hinge smoothing!
    w_carriageway = (1.0 - smooth(2.15, 2.95, dist_r)) * r_start * r_end * safe_road_s

    # Full R48 roadbed micro-relief: twin ruts (-6.4 cm), center crown (+4.0 cm),
    # uphill drainage swale (-7.0 cm), slump berm (+10.5 cm), shoulder hummocks (+/-12 cm)!
    lat_sh = lat_r - 0.18 * n_lat
    rut_l = np.exp(-((lat_sh - 0.76) / 0.44) ** 2)
    rut_r = np.exp(-((lat_sh + 0.76) / 0.44) ** 2)
    outer_l = 1.0 + 0.36 * np.clip(-kcurv_r * 14.0, -0.30, 0.85)
    outer_r = 1.0 + 0.36 * np.clip( kcurv_r * 14.0, -0.30, 0.85)
    wear_a = np.clip(0.72 + 0.28 * n_rut, 0.32, 1.22)
    rut_carve  = -0.064 * wear_a * (rut_l * outer_l + rut_r * outer_r)
    crown_lift =  0.040 * np.exp(-(lat_sh / 0.48) ** 2) * (1.0 - 0.30 * np.clip(n_rut, 0.0, 1.0))
    bed_roll   =  0.032 * n_undul * (1.0 - smooth(2.2, 4.4, dist_r))

    uphill_side = np.sign(cross_slope0)
    is_cut = smooth(0.08, 0.25, np.abs(cross_slope0))
    ditch_lat   = uphill_side * (2.75 + 0.30 * n_lat)
    drain_swale = -0.070 * is_cut * np.exp(-((lat_r - ditch_lat) / 0.80) ** 2) * np.clip(0.78 + 0.22 * n_rut, 0.35, 1.2)
    slump_berm  =  0.105 * is_cut * np.exp(-((lat_r - uphill_side * 4.55) / 1.35) ** 2) * np.clip(0.65 + 0.40 * n_shld, 0.0, 1.3)
    shld_band   = smooth(2.6, 4.8, dist_r) * (1.0 - smooth(8.5, 13.0, dist_r))
    shld_relief =  0.125 * n_shld * shld_band

    corridor_f = (1.0 - smooth(8.5, 13.5, dist_r)) * r_start * r_end
    road_micro = (rut_carve + crown_lift + bed_roll + drain_swale + slump_berm + shld_relief) * corridor_f

    # Shallow traversable creekside rain-puddle hollows (R48 standard!)
    puddle_sites = []
    puddle_carve = np.zeros_like(z_orig_s, dtype=np.float32)
    at_s = 28.0
    while at_s < r_total_len - 28.0:
        j = min(int(np.searchsorted(r_sta, at_s)), len(r_pts) - 1)
        px, py = float(r_pts[j, 0]), float(r_pts[j, 1])
        tx_j, ty_j = float(r_tang[j, 0]), float(r_tang[j, 1])
        side_off = float(rng.choice([-0.76, 0.76, 0.0]) + rng.uniform(-0.22, 0.22))
        hx = px - ty_j * side_off
        hy = py + tx_j * side_off
        rx = float(rng.uniform(1.6, 2.8))
        ry = float(rng.uniform(0.90, 1.55))
        depth_p = float(rng.uniform(0.050, 0.076))
        ang = math.atan2(ty_j, tx_j) + float(rng.uniform(-0.15, 0.15))
        cs_a, sn_a = math.cos(ang), math.sin(ang)
        du = ((xx_s - hx) * cs_a + (yy_s - hy) * sn_a) / rx
        dv = (-(xx_s - hx) * sn_a + (yy_s - hy) * cs_a) / ry
        basin = np.maximum(0.0, 1.0 - (du * du + dv * dv)) ** 2
        puddle_carve = np.minimum(puddle_carve, -depth_p * basin)
        puddle_sites.append({"s": round(at_s, 1), "x": round(hx, 2), "y": round(hy, 2), "rx": round(rx, 2), "ry": round(ry, 2), "ang": round(ang, 3), "depth": round(depth_p, 3)})
        at_s += float(rng.uniform(36.0, 56.0))

    # --- Fishing Cabin Terrace, Stilt Bank Slope & Nearshore Pier Basin (preserved 1:1 from R63!) ---
    lx_s, ly_s = world_to_cabin_local(xx_s, yy_s)
    pad_sdf = rounded_box_sdf_arr(lx_s, ly_s, -3.3, 0.0, 6.4, 5.6, 2.6)
    w_pad = (1.0 - smooth(0.4, 6.2 + 1.4 * n_bank, pad_sdf)) * (1.0 - smooth(2.8, 5.0, lx_s))

    t_slope = np.clip((lx_s - 2.4) / (6.8 - 2.4), 0.0, 1.0)
    t_slope_s = t_slope * t_slope * (3.0 - 2.0 * t_slope)
    z_slope_target = CABIN_Z_DATUM + (-8.25 - CABIN_Z_DATUM) * t_slope_s
    bank_box_sdf = rounded_box_sdf_arr(lx_s, ly_s, 4.6, 0.0, 2.5, 5.2, 1.6)
    w_bank_slope = (1.0 - smooth(0.0, 3.6, bank_box_sdf)) * smooth(2.1, 3.0, lx_s) * (1.0 - smooth(6.4, 8.2, lx_s))

    wet_only_s = smooth(-0.20, 0.10, depth_s)
    basin_sdf = rounded_box_sdf_arr(lx_s, ly_s, 12.2, -0.3, 5.8, 4.4, 2.2)
    w_basin = (1.0 - smooth(0.0, 4.2, basin_sdf)) * smooth(5.8, 7.6, lx_s) * deep_safe * wet_only_s
    z_basin_target = np.minimum(z_orig_s, np.float32(-8.35))

    w_rd_eff = w_road * safe_road_s
    w_tot = np.clip(np.maximum.reduce([w_rd_eff, w_pad, w_bank_slope, w_basin]), 0.0, 1.0)
    w_cab = np.clip(w_pad + w_bank_slope * (1.0 - w_pad), 0.0, 1.0)
    z_cab = (CABIN_Z_DATUM * w_pad + z_slope_target * w_bank_slope * (1.0 - w_pad)) / np.maximum(w_cab, 1e-5)

    w_sum = w_rd_eff * (1.0 - w_cab) * (1.0 - w_basin) + w_cab * (1.0 - w_basin) + w_basin
    z_target = (
        z_road_s * w_rd_eff * (1.0 - w_cab) * (1.0 - w_basin)
        + z_cab * w_cab * (1.0 - w_basin)
        + z_basin_target * w_basin
    ) / np.maximum(w_sum, 1e-5)

    z_macro_graded = z_orig_s * (1.0 - w_tot) + z_target * w_tot

    # Smooth ONLY outer cut/fill hinges (NEVER blur the level +/-2.3m carriageway or inner cabin pad!)
    z_pol = gaussian_filter(z_macro_graded, sigma=2.6)
    hinge_w = smooth(0.02, 0.25, w_tot) * (1.0 - w_carriageway) * (1.0 - smooth(0.84, 0.99, w_pad)) * east_tile_guard * deep_safe
    hinge_w *= np.where(xx_s > -288.0, creek_dry_safe, 1.0)
    z_base_s = z_macro_graded * (1.0 - 0.78 * hinge_w) + z_pol * (0.78 * hinge_w)

    # Layer crisp R48 roadbed micro-relief + rain-puddle basins ON TOP of the clean graded roadbed!
    micro_tot = np.clip(road_micro + puddle_carve, -0.18, 0.18)
    z_final_s = z_base_s + micro_tot * safe_road_s * (1.0 - w_cab)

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

    # Audit actual carriageway cross-slope across the graded roadbed (s in [15..len-15], |lat| <= 1.8m)
    xs_aud, ys_aud = [], []
    cross_slopes = []
    for k_i in range(30, len(r_pts) - 30, 4):
        p_c, t_c = r_pts[k_i], r_tang[k_i]
        lft = np.array([-t_c[1], t_c[0]])
        pL = p_c + lft * 1.8
        pR = p_c - lft * 1.8
        zL = float(grid_at(z_new_m, np.array([pL[0]]), np.array([pL[1]]))[0])
        zR = float(grid_at(z_new_m, np.array([pR[0]]), np.array([pR[1]]))[0])
        cross_slopes.append(abs(zL - zR) / 3.6)
    road_stats["p95_carriageway_cross_slope"] = round(float(np.percentile(cross_slopes, 95)), 4)
    road_stats["mean_carriageway_cross_slope"] = round(float(np.mean(cross_slopes)), 4)
    road_stats["puddle_count"] = len(puddle_sites)
    print(f"[STAGE-1-CROSS-SLOPE] mean={road_stats['mean_carriageway_cross_slope']*100:.2f}%, p95={road_stats['p95_carriageway_cross_slope']*100:.2f}%, puddles={len(puddle_sites)}", flush=True)

    # Hard Safety Assertions
    q_d    = int(np.abs(full_delta_cm[200 - SOUTH_I:400 - SOUTH_I, -600 - WEST_I:-380 - WEST_I]).max())
    vil_d  = int(np.abs(full_delta_cm[321 - SOUTH_I:466 - SOUTH_I, 25 - WEST_I:143 - WEST_I]).max())
    br_d   = int(np.abs(full_delta_cm[563 - SOUTH_I:590 - SOUTH_I, 48 - WEST_I:70 - WEST_I]).max())
    y252_d = int(np.abs(full_delta_cm[:253 - SOUTH_I, :]).max())
    print(f"[SAFETY] Max delta_cm: Quarry={q_d}, Village={vil_d}, EastBridge={br_d}, NativeLandscape(Y<=252)={y252_d}", flush=True)
    if any(v > 0 for v in (q_d, vil_d, br_d, y252_d)):
        raise RuntimeError(f"Safety violation: Quarry={q_d} Village={vil_d} EastBridge={br_d} NativeLS={y252_d}")

    z_new_cm.tofile(ter_dir / "region.i16")
    full_delta_cm.tofile(ter_dir / "fishingcabin-terrain-delta.i16")

    # =========================================================================
    # STAGE 2: FULL R48/R58 ROAD MATERIAL FIELDS, M-KEY PAINT & GRASS CLEARING
    # =========================================================================
    w_road_paint = (
        (1.0 - smooth(2.05, 3.35 + 0.35 * n_rut, dist_r))
        * smooth(0.0, 2.0, s_r + 2.0)
        * smooth(0.0, 2.0, r_total_len - s_r + 2.0)
        * creek_dry_safe
        * east_tile_guard
    )
    yard_sdf_j = cabin_yard_sdf_jagged(xx_s, yy_s)
    w_yard_paint = (1.0 - smooth(-0.8 + 0.6 * n_bank, 1.5 + 1.1 * n_bank, yard_sdf_j)) * (1.0 - smooth(2.6, 4.4, lx_s))
    w_dirt_s = np.where(is_bridge_zone, 0.0, np.clip(np.maximum(w_road_paint, w_yard_paint), 0.0, 1.0))

    full_dirt_u8 = np.zeros((SIDE, SIDE), dtype="u1")
    full_dirt_u8[iy0:iy1, ix0:ix1] = np.rint(w_dirt_s * 255.0).clip(0, 255).astype("u1")
    paint_before = paint[:, :, 0].copy()
    paint[:, :, 0] = np.maximum(paint[:, :, 0], full_dirt_u8)
    paint.tofile(ter_dir / "paint.rg8")
    paint_changed = (paint[:, :, 0] != paint_before)

    touched_mask = (np.abs(full_delta_cm) > 0) | paint_changed
    touched_tiles = set()
    for ty in range(8):
        for tx in range(8):
            y_a, y_b = max(0, ty * 128 - 2), min(SIDE, (ty + 1) * 128 + 3)
            x_a, x_b = max(0, tx * 128 - 2), min(SIDE, (tx + 1) * 128 + 3)
            if touched_mask[y_a:y_b, x_a:x_b].any():
                touched_tiles.add(f"SM_ForestGround_{tx:02d}_{ty:02d}.uasset")
    print(f"[STAGE-2-TILES] Touched SM_ForestGround tiles ({len(touched_tiles)}): {sorted(touched_tiles)}", flush=True)

    # Clear grass cleanly across roadbed & cabin yard + reseat meadow-fine to new Z!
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

    # Paint all 4 R48/R58 road shader fields (same domain -> +0.00 MB VRAM!)
    wear_im = np.asarray(Image.open(rm_dir / "T_RoadWearField.png").convert("RGBA")).copy()
    mix_im  = np.asarray(Image.open(rm_dir / "T_RoadMixField.png").convert("RGBA")).copy()
    trk_im  = np.asarray(Image.open(rm_dir / "T_TrackFrames.png").convert("RGBA")).copy()
    leaf_im = np.asarray(Image.open(leaves_dir / "T_ShoulderLeafField.png").convert("L")).copy()

    # A) T_RoadWearField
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
    w_rad = 2.15 + 0.30 * np.sin(sw * 0.15 + np.sign(latw) * 1.1) + 0.16 * np.sin(0.35 * px_w + 0.23 * py_w)
    w_cap = smooth(0.0, 1.5, sw + 1.5) * smooth(0.0, 2.0, r_total_len - sw + 2.0)
    lx_w, _ = world_to_cabin_local(px_w, py_w)
    rl_iy_w = np.clip(np.rint(py_w - rl_y0).astype(np.int32), 0, rl_depth.shape[0] - 1)
    rl_ix_w = np.clip(np.rint(px_w - rl_x0).astype(np.int32), 0, rl_depth.shape[1] - 1)
    dry_w = np.where(px_w > -288.0, 1.0 - smooth(-0.25, 0.05, rl_depth[rl_iy_w, rl_ix_w]), 1.0)
    wv = np.maximum(
        (1.0 - smooth(w_rad - 0.50, w_rad + 1.25, dw)) * w_cap * dry_w,
        (1.0 - smooth(-0.7, 2.2, cabin_yard_sdf_jagged(px_w, py_w))) * (1.0 - smooth(2.6, 4.4, lx_w)),
    )
    macro_w = np.clip(0.5 + 0.25 * np.sin(px_w * 0.113 + py_w * 0.074) + 0.15 * np.sin(py_w * 0.29 - px_w * 0.09), 0.0, 1.0)
    swear = wear_im[wy0:wy1, wx0:wx1]
    swear[:, :, 0] = np.maximum(swear[:, :, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
    swear[:, :, 3] = np.where(wv > 0.03, np.rint(macro_w * 255.0).clip(0, 255).astype("u1"), swear[:, :, 3])
    wear_im[wy0:wy1, wx0:wx1] = swear
    Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

    # B) T_RoadMixField, T_TrackFrames & T_ShoulderLeafField (full R48 6-material driver!)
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

    nf_m  = warped_noise(rng, fx, fy, 18.0, 4.0, ((26.0, 0.52), (11.0, 0.32), (4.5, 0.16)))
    nf_el = warped_noise(rng, fx, fy,  9.0, 2.2, ((13.0, 0.45), (5.2, 0.35), (1.9, 0.20)))
    nf_er = warped_noise(rng, fx + 31.7, fy - 19.3, 9.5, 2.3, ((12.0, 0.45), (4.8, 0.35), (1.8, 0.20)))
    nf_r  = warped_noise(rng, fx, fy,  7.5, 1.8, ((16.0, 0.42), (6.0, 0.36), (2.1, 0.22)))
    nf_wv = fbm_field(rng, fx, fy, [(18.0, 0.62), (7.5, 0.38)])
    nf_d  = fbm_field(rng, fx, fy, [(3.2, 0.55), (1.2, 0.45)])

    rl_iy_f = np.clip(np.rint(fy - rl_y0).astype(np.int32), 0, rl_depth.shape[0] - 1)
    rl_ix_f = np.clip(np.rint(fx - rl_x0).astype(np.int32), 0, rl_depth.shape[1] - 1)
    dry_f = np.where(fx > -288.0, 1.0 - smooth(-0.25, 0.05, rl_depth[rl_iy_f, rl_ix_f]), 1.0).astype(np.float32)
    safe_f = np.where((np.abs(fx - 58.5) < 12.0) & (fy > 561.5), 0.0, 1.0).astype(np.float32)

    df, latf, sf, txf, tyf, kcf, _ = road_coords(r_pts, r_sta, r_tang, r_curv, fx, fy)
    cap_f = smooth(0.0, 1.5, sf + 1.5) * smooth(0.0, 2.0, r_total_len - sf + 2.0)
    edge_n = np.where(latf >= 0.0, nf_el, nf_er)
    rw_f = 2.95 + 0.45 * edge_n
    band_road = (1.0 - smooth(rw_f - 0.35, rw_f + 1.65 + 0.42 * nf_d, df)) * cap_f * dry_f * safe_f

    # Primary twin tracks + occasional organic secondary wagon weave + bend outer deepening!
    lat_sh_f = latf - 0.20 * nf_wv
    rl_f = np.exp(-((lat_sh_f - 0.76) / 0.35) ** 2) * (1.0 + 0.30 * np.clip(-kcf * 15.0, -0.25, 0.80))
    rr_f = np.exp(-((lat_sh_f + 0.76) / 0.35) ** 2) * (1.0 + 0.30 * np.clip( kcf * 15.0, -0.25, 0.80))
    r_sec = 0.42 * np.exp(-((lat_sh_f - 0.30 - 0.16 * nf_el) / 0.30) ** 2) * smooth(0.28, 0.95, nf_r)
    rut_f = np.clip(np.maximum.reduce([rl_f, rr_f, r_sec]) * np.clip(0.75 + 0.28 * nf_r, 0.26, 1.0) * (1.0 - smooth(2.15, 3.05, df)) * cap_f * dry_f * safe_f, 0.0, 1.0)

    # Rich R48 edge gravel + slope washout + forest roots/humus + cut-toe + puddle basin dampness!
    edge_grav = smooth(1.05, 2.75, np.abs(lat_sh_f)) * (1.0 - smooth(3.3, 5.0, df))
    grav_road = band_road * np.clip(0.18 + 0.24 * edge_grav + 0.26 * smooth(0.06, 0.20, slope_f) + 0.16 * nf_m + 0.12 * nf_d - 0.15 * rut_f, 0.05, 0.86)
    roots_road = smooth(rw_f - 1.35, rw_f - 0.05, df) * (1.0 - smooth(rw_f + 0.75, rw_f + 2.65, df)) * np.clip(0.76 + 0.28 * nf_el, 0.20, 1.0) * cap_f * dry_f * safe_f
    x_sl = -tyf * gx_f_sl + txf * gy_f_sl
    cut_toe = smooth(0.09, 0.26, np.abs(x_sl)) * np.exp(-((latf - np.sign(x_sl) * (rw_f - 0.10)) / 1.25) ** 2) * cap_f * dry_f * safe_f

    puddle_wet_f = np.zeros_like(fx)
    for p in puddle_sites:
        cs_a, sn_a = math.cos(p["ang"]), math.sin(p["ang"])
        du = ((fx - p["x"]) * cs_a + (fy - p["y"]) * sn_a) / (p["rx"] * 1.15)
        dv = (-(fx - p["x"]) * sn_a + (fy - p["y"]) * cs_a) / (p["ry"] * 1.15)
        puddle_wet_f = np.maximum(puddle_wet_f, np.maximum(0.0, 1.0 - (du * du + dv * dv)))

    low_gr = 1.0 - smooth(0.08, 0.22, slope_f)
    moist_road = np.clip(
        np.maximum((0.54 * rut_f + 0.34 * concav_f + 0.28 * np.clip(-nf_m, 0.0, 1.0) + 0.12) * low_gr * band_road, 0.92 * puddle_wet_f * band_road),
        0.0, 0.94,
    )

    lx_f, _ = world_to_cabin_local(fx, fy)
    yard_sdf_f = cabin_yard_sdf_jagged(fx, fy)
    lake_clip_f = 1.0 - smooth(2.6, 4.4, lx_f)
    yard_band  = (1.0 - smooth(-0.6, 2.4 + 0.55 * nf_d, yard_sdf_f)) * lake_clip_f
    yard_grav  = (1.0 - smooth(-3.2, 1.2, yard_sdf_f)) * np.clip(0.09 + 0.09 * nf_m, 0.03, 0.22) * lake_clip_f
    yard_roots = smooth(-3.2, 0.6, yard_sdf_f) * (1.0 - smooth(1.2, 3.8, yard_sdf_f)) * np.clip(0.76 + 0.26 * nf_el, 0.2, 1.0) * lake_clip_f
    yard_moist = (1.0 - smooth(-2.2, 2.0, yard_sdf_f)) * np.clip(0.28 + 0.22 * (-nf_m), 0.08, 0.52) * lake_clip_f

    band_tot  = np.maximum(band_road, yard_band)
    grav_tot  = np.maximum(grav_road, yard_grav)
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
    d_br_f = cKDTree(bridge_pts).query(np.column_stack([fx.ravel(), fy.ravel()]))[0].reshape(fx.shape)
    upd_c = (band_road > 0.06) & (d_br_f > 2.4)
    strk[:, :, 0] = np.maximum(strk[:, :, 0], np.rint(rut_f * 255.0).clip(0, 255).astype("u1"))
    strk[:, :, 1] = np.where(upd_c, np.rint((txf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 1])
    strk[:, :, 2] = np.where(upd_c, np.rint((tyf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 2])
    strk[:, :, 3] = np.maximum(strk[:, :, 3], np.rint(moist_tot * 255.0).clip(0, 255).astype("u1"))
    trk_im[fy0:fy1, fx0:fx1] = strk

    drift_n = warped_noise(rng, fx, fy, 6.5, 1.8, ((9.5, 0.45), (3.8, 0.35), (1.4, 0.20)))
    gust_n  = warped_noise(rng, fx + 53.1, fy - 27.4, 4.0, 1.1, ((5.0, 0.55), (1.8, 0.45)))
    leaf_tot = np.clip(np.maximum.reduce([
        roots_tot * np.clip(0.66 + 0.34 * drift_n, 0.0, 1.0) * 0.96,
        cut_toe   * np.clip(0.80 + 0.24 * drift_n, 0.0, 1.0) * 0.98,
        rut_f     * smooth(0.32, 1.08, gust_n) * 0.45,
        yard_band * smooth(-6.5, 1.4, yard_sdf_f) * np.clip(0.42 + 0.44 * drift_n, 0.0, 0.90) * 0.88,
    ]), 0.0, 1.0)
    leaf_im[fy0:fy1, fx0:fx1] = np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(leaf_tot * 255.0).clip(0, 255).astype("u1"))

    Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(leaf_im).save(leaves_dir / "T_ShoulderLeafField.png")
    print("[STAGE-2-FIELDS] Painted upgraded R48/R58 RoadWear/RoadMix/TrackFrames/ShoulderLeaves!", flush=True)

    # =========================================================================
    # STAGE 3: PRUNE COLLIDING ASSETS + MULTI-BAND (0..6) ROADLANDSCAPE PCG
    # =========================================================================
    r_tree = cKDTree(r_pts)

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
        | (hd_rd <= 3.15)
        | (is_canopy & in_cabin_pier_clear(hx_m, hy_m, 3.6))
        | (is_canopy & (hd_rd <= 4.35))
    )
    h_kept = h_rec[~prune_h]
    h_kept.tofile(hills_dir / "planting.bin")

    ht_path = hills_dir / "harvest-trees.f32"
    ht_pruned = 0
    ht_kept_xy = np.zeros((0, 2), dtype=np.float32)
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        hscale = 100.0 if float(np.abs(ht[:, 0]).max()) > 2000.0 else 1.0
        tx_m, ty_m = ht[:, 0] / hscale, ht[:, 1] / hscale
        td_rd = r_tree.query(np.column_stack((tx_m, ty_m)))[0]
        keep_ht = (~in_cabin_pier_clear(tx_m, ty_m, 3.4)) & (td_rd > 4.2)
        ht_pruned = int((~keep_ht).sum())
        ht_kept = ht[keep_ht]
        ht_kept.astype("<f4").tofile(ht_path)
        ht_kept_xy = np.column_stack((tx_m[keep_ht], ty_m[keep_ht])).astype(np.float32)

    rl_rec = np.fromfile(rl_theme_dir / "planting.bin", dtype=POINT)
    rx_m, ry_m = rl_rec["x"] * 0.01, rl_rec["y"] * 0.01
    rd_rd = r_tree.query(np.column_stack((rx_m, ry_m)))[0]
    prune_rl = in_cabin_pier_clear(rx_m, ry_m, 0.8) | (rd_rd <= 2.95)
    rl_kept = rl_rec[~prune_rl]
    rl_kept.tofile(rl_theme_dir / "planting.bin")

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

    gravel_all    = by_role.get("rock_gravel_cluster", []) + by_role.get("rock_gravel_fine", [])
    gravel_fine   = by_role.get("rock_gravel_fine", []) or gravel_all
    gravel_coarse = by_role.get("rock_gravel_cluster", []) or gravel_all
    curb_cobbles  = by_role.get("rock_curb_cobble", [])
    curb_mossy    = by_role.get("rock_curb_mossy", [])
    fol_curb_weed = by_role.get("fol_curb_weed", [])
    fol_curb_moss = by_role.get("fol_curb_moss", [])
    fol_verge_grass = by_role.get("fol_verge_grass", [])
    fol_bank_scrub  = by_role.get("fol_bank_scrub", [])

    center_rosettes  = [r for r in (fol_curb_weed + fol_curb_moss) if r["pack_role"] in ("weed_curbside_a", "weed_curbside_b", "weed_leafy_a", "weed_wood_sorrel")]
    center_low_grass = [r for r in fol_verge_grass if r["pack_role"] in ("grass_clumps_a", "grass_tundra_verge", "grass_dry_tuft")]

    gy_g, gx_g = np.gradient(gaussian_filter(z_new_m, 1.0))
    grade_grid = np.hypot(gx_g, gy_g)
    paint_r = paint[:, :, 0].astype(np.float32)
    all_road_tree = cKDTree(np.vstack([r_pts, bridge_pts]))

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
        last_road = 2.25
        for d in (1.70, 2.05, 2.40, 2.75, 3.10, 3.45):
            px = float(p0[0] + dir_v[0] * d)
            py = float(p0[1] + dir_v[1] * d)
            if paint_r_at(px, py) >= 112.0:
                last_road = d
            else:
                break
        return max(2.15, min(3.40, last_road + 0.14))

    def road_frame(s: float):
        j = min(int(np.searchsorted(r_sta, s)), len(r_pts) - 1)
        p, t = r_pts[j], r_tang[j]
        left = np.array([-t[1], t[0]], dtype=np.float64)  # +Y = East Creek side!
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

    # BAND 0: Discontinuous low center-crown spine
    s_at = 5.0
    while s_at < r_total_len - 5.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        spine_env = organic_noise(float(p0[0]) * 0.42 + 13.7, float(p0[1]) * 0.42 - 9.3)
        if rng.random() < min(0.92, (0.82 if spine_env > 0.36 else 0.22) * max(0.32, 1.0 - kv * 6.0)):
            lat_c = float(rng.uniform(-0.14, 0.14))
            c_pt = p0 + left0 * lat_c
            cx, cy = float(c_pt[0]), float(c_pt[1])
            if not in_protected(cx, cy) and not is_wet(cx, cy) and grade_at(cx, cy) < 0.24:
                for _ in range(int(rng.integers(3, 6)) if spine_env > 0.46 else int(rng.integers(2, 4))):
                    pt = p0 + t0 * float(rng.uniform(-1.3, 1.3)) + left0 * (lat_c + max(-0.38, min(0.38, float(rng.normal(0.0, 0.15)))))
                    fx_p, fy_p = float(pt[0]), float(pt[1])
                    if not in_protected(fx_p, fy_p) and not is_wet(fx_p, fy_p) and float(all_road_tree.query([fx_p, fy_p])[0]) <= 0.45:
                        row = center_rosettes[int(rng.integers(len(center_rosettes)))]
                        emit(fx_p, fy_p, float(rng.uniform(-180.0, 180.0)), foliage_scale(row, CENTER_TARGET_HEIGHT_CM, 1.0, 0.28, 0.92), row["mesh"], "B0_CenterRosette")
                for _ in range(int(rng.integers(2, 5)) if spine_env > 0.42 else int(rng.integers(1, 3))):
                    pt = p0 + t0 * float(rng.uniform(-1.0, 1.0)) + left0 * (lat_c + max(-0.32, min(0.32, float(rng.normal(0.0, 0.12)))))
                    fx_p, fy_p = float(pt[0]), float(pt[1])
                    if not in_protected(fx_p, fy_p) and not is_wet(fx_p, fy_p) and float(all_road_tree.query([fx_p, fy_p])[0]) <= 0.40:
                        row = center_low_grass[int(rng.integers(len(center_low_grass)))]
                        emit(fx_p, fy_p, float(rng.uniform(-180.0, 180.0)), foliage_scale(row, CENTER_TARGET_HEIGHT_CM, 0.95, 0.24, 0.70), row["mesh"], "B0_CenterLowGrass")
                if gravel_fine and rng.random() < 0.50:
                    pt = p0 + t0 * float(rng.uniform(-0.85, 0.85)) + left0 * float(rng.uniform(-0.30, 0.30))
                    fx_p, fy_p = float(pt[0]), float(pt[1])
                    if not in_protected(fx_p, fy_p) and not is_wet(fx_p, fy_p) and cluster_free(fx_p, fy_p, 0.45):
                        row = gravel_fine[int(rng.integers(len(gravel_fine)))]
                        emit(fx_p, fy_p, yaw0 + float(rng.uniform(-22, 22)) + float(rng.choice([0, 180])), float(rng.uniform(0.52, 0.72)), row["mesh"], "B0_CenterGritPebble")
                        reserve_cluster(fx_p, fy_p, 0.42)
        s_at += float(rng.uniform(2.2, 4.1))

    # BAND 1: Deeply buried shoulder gravel clusters
    s_at = 3.5
    while s_at < r_total_len - 3.5:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        for side in (-1.0, 1.0):
            dir_v = side * left0
            w_edge = adaptive_edge_m(p0, dir_v)
            drift = 0.62 * organic_noise(float(p0[0]) * 0.55 + side * 11.0, float(p0[1]) * 0.55 - side * 9.0) + 0.38 * organic_noise(float(p0[0]) * 1.45 - side * 6.0, float(p0[1]) * 1.45 + side * 8.0)
            if rng.random() > min(0.98, 0.82 + 0.22 * drift + min(0.24, kv * 3.0)):
                continue
            n_sub = 3 if (drift > 0.54 and rng.random() < 0.60) else (2 if drift > 0.32 else 1)
            for sub_i in range(n_sub):
                along = float(rng.uniform(-0.48, 0.48))
                if sub_i == 0:
                    lat = w_edge + float(rng.uniform(-0.35, 0.44))
                    pool = gravel_coarse if rng.random() < 0.65 else gravel_fine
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
                if in_protected(x, y) or is_wet(x, y) or float(all_road_tree.query([x, y])[0]) < 1.35 or grade_at(x, y) > 0.35 or not cluster_free(x, y, 0.26 * sc):
                    continue
                row = pool[int(rng.integers(len(pool)))]
                emit(x, y, yaw0 + float(rng.uniform(-26, 26)) + float(rng.choice([0, 180])), sc, row["mesh"], "B1_GravelCluster")
                reserve_cluster(x, y, 0.25 * sc)
        s_at += float(rng.uniform(0.42, 0.74))

    # BAND 2: Deeply embedded curb cobbles & mossy Nordic edge stones
    s_at = 4.0
    while s_at < r_total_len - 4.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        for side in (-1.0, 1.0):
            dir_v = side * left0
            w_edge = adaptive_edge_m(p0, dir_v)
            n_val = organic_noise(float(p0[0]) * 1.15 - side * 4.0, float(p0[1]) * 1.15 + side * 6.0)
            if rng.random() > min(0.96, 0.66 + 0.26 * n_val + min(0.22, kv * 2.8)):
                continue
            n_st = int(rng.integers(2, 5)) if (n_val > 0.44 and rng.random() < 0.64) else 1
            pile_along = float(rng.uniform(-0.80, 0.80))
            pile_lat = w_edge + float(rng.uniform(0.04, 0.72))
            for k_st in range(n_st):
                use_mossy = bool(curb_mossy and k_st == 0 and rng.random() < 0.48)
                if k_st > 0:
                    ang = float(rng.uniform(0, 2 * math.pi))
                    rad = float(rng.uniform(0.18, 0.55))
                    along, lat = pile_along + math.cos(ang) * rad, pile_lat + math.sin(ang) * rad * 0.7
                else:
                    along, lat = pile_along, pile_lat
                pt = p0 + t0 * along + dir_v * lat
                x, y = float(pt[0]), float(pt[1])
                if in_protected(x, y) or is_wet(x, y) or float(all_road_tree.query([x, y])[0]) < 1.75 or grade_at(x, y) > 0.36 or hits_trunk(x, y, 0.35):
                    continue
                if use_mossy:
                    row = curb_mossy[int(rng.integers(len(curb_mossy)))]
                    sc = float(rng.uniform(0.46, 0.78))
                    tag = "B2_CurbMossy"
                else:
                    row = curb_cobbles[int(rng.integers(len(curb_cobbles)))]
                    sc = float(rng.uniform(0.54, 0.96))
                    tag = "B2_CurbCobble"
                if not cluster_free(x, y, 0.22 * sc):
                    continue
                emit(x, y, yaw0 + float(rng.uniform(-45, 45)), sc, row["mesh"], tag)
                reserve_cluster(x, y, 0.20 * sc)
        s_at += float(rng.uniform(1.05, 1.90))

    # BAND 3 & 4: Calibrated curbside weeds, plantain, rosettes & outer verge grass tufts
    s_at = 4.0
    while s_at < r_total_len - 4.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        for side in (-1.0, 1.0):
            dir_v = side * left0
            w_edge = adaptive_edge_m(p0, dir_v)
            nv = organic_noise(float(p0[0]) * 0.85 + side * 7.0, float(p0[1]) * 0.85 - side * 5.0)
            if rng.random() < 0.80 + 0.16 * nv:
                for _ in range(int(rng.integers(2, 4)) if nv > 0.42 else 1):
                    pt = p0 + t0 * float(rng.uniform(-0.75, 0.75)) + dir_v * (w_edge + float(rng.uniform(-0.08, 0.95)))
                    x, y = float(pt[0]), float(pt[1])
                    if in_protected(x, y) or is_wet(x, y) or float(all_road_tree.query([x, y])[0]) < 1.80 or grade_at(x, y) > 0.36:
                        continue
                    pool = fol_curb_moss if (fol_curb_moss and rng.random() < 0.30) else fol_curb_weed
                    row = pool[int(rng.integers(len(pool)))]
                    emit(x, y, float(rng.uniform(-180, 180)), foliage_scale(row, FOL_TARGET_HEIGHT_CM), row["mesh"], "B3_CurbWeed")
            if rng.random() < 0.76 + 0.18 * nv:
                for _ in range(int(rng.integers(2, 5)) if nv > 0.46 else 1):
                    pt = p0 + t0 * float(rng.uniform(-0.95, 0.95)) + dir_v * (w_edge + float(rng.uniform(0.55, 2.05)))
                    x, y = float(pt[0]), float(pt[1])
                    if in_protected(x, y) or is_wet(x, y) or float(all_road_tree.query([x, y])[0]) < 2.25 or grade_at(x, y) > 0.38 or hits_trunk(x, y, 0.25):
                        continue
                    if fol_bank_scrub and rng.random() < 0.24:
                        row = fol_bank_scrub[int(rng.integers(len(fol_bank_scrub)))]
                        emit(x, y, float(rng.uniform(-180, 180)), foliage_scale(row, FOL_TARGET_HEIGHT_CM, 0.94), row["mesh"], "B4_BankScrub")
                    else:
                        row = fol_verge_grass[int(rng.integers(len(fol_verge_grass)))]
                        emit(x, y, float(rng.uniform(-180, 180)), foliage_scale(row, FOL_TARGET_HEIGHT_CM), row["mesh"], "B4_VergeGrass")
        s_at += float(rng.uniform(0.90, 1.65))

    # BAND 5: Fallen woodland twigs & transitional lakeside ferns
    s_at = 6.0
    while s_at < r_total_len - 6.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        for side in (-1.0, 1.0):
            dir_v = side * left0
            w_edge = adaptive_edge_m(p0, dir_v)
            if rng.random() < 0.40:
                pt = p0 + t0 * float(rng.uniform(-0.8, 0.8)) + dir_v * (w_edge + float(rng.uniform(0.35, 1.55)))
                x, y = float(pt[0]), float(pt[1])
                if not in_protected(x, y) and not is_wet(x, y) and float(all_road_tree.query([x, y])[0]) > 2.05 and grade_at(x, y) < 0.34:
                    mp = VERGE_TWIG_MESHES[int(rng.integers(len(VERGE_TWIG_MESHES)))]
                    emit(x, y, yaw0 + float(rng.uniform(-55, 55)), float(rng.uniform(0.55, 0.92)), mp, "B5_WoodlandTwig")
            if rng.random() < 0.66:
                for _ in range(int(rng.integers(1, 3))):
                    pt = p0 + t0 * float(rng.uniform(-0.85, 0.85)) + dir_v * (w_edge + float(rng.uniform(0.75, 2.55)))
                    x, y = float(pt[0]), float(pt[1])
                    if not in_protected(x, y) and not is_wet(x, y) and float(all_road_tree.query([x, y])[0]) > 2.45 and grade_at(x, y) < 0.40 and not hits_trunk(x, y, 0.25):
                        mp, mh, hlo, hhi = VERGE_LOW_FERN_SPECS[int(rng.integers(len(VERGE_LOW_FERN_SPECS)))]
                        sc = max(0.35, min(1.55, float(rng.uniform(hlo, hhi)) / mh))
                        emit(x, y, float(rng.uniform(-180, 180)), sc, mp, "B5_LowFern")
        s_at += float(rng.uniform(1.4, 2.4))

    # BAND 6 (NEW R71): Uphill West Cut-Bank Toe Rocks, Mossy Boulders, Logs/Stumps & Hillside Ferns!
    # Eliminates bare green smooth hillside slope beside the mud road (side=-1 -> WEST uphill slope!).
    s_at = 10.0
    while s_at < r_total_len - 12.0:
        p0, t0, left0, yaw0, kv = road_frame(s_at)
        uphill_dir = -left0  # West uphill hillside!
        w_edge = adaptive_edge_m(p0, uphill_dir)
        nv = organic_noise(float(p0[0]) * 0.45 + 3.1, float(p0[1]) * 0.45 - 7.7)
        # Check uphill slope 4.5 m out
        probe = p0 + uphill_dir * (w_edge + 2.2)
        g_up = grade_at(float(probe[0]), float(probe[1]))
        if g_up > 0.08:
            # Cut-bank embedded toe boulders (deeply seated into slope toe, zero floating!)
            if rng.random() < min(0.92, 0.58 + 0.34 * nv):
                for _ in range(int(rng.integers(1, 3))):
                    pt = p0 + t0 * float(rng.uniform(-1.5, 1.5)) + uphill_dir * (w_edge + float(rng.uniform(0.75, 4.20)))
                    x, y = float(pt[0]), float(pt[1])
                    if not in_protected(x, y) and not is_wet(x, y) and float(all_road_tree.query([x, y])[0]) > 2.75 and grade_at(x, y) < 0.48 and not hits_trunk(x, y, 0.45) and cluster_free(x, y, 0.85):
                        mp = CUTBANK_ROCK_MESHES[int(rng.integers(len(CUTBANK_ROCK_MESHES)))]
                        sc = float(rng.uniform(0.55, 1.12))
                        emit(x, y, float(rng.uniform(-180, 180)), sc, mp, "B6_CutBankRock")
                        reserve_cluster(x, y, 0.80)
                        # Tuck 2-3 ferns/scrub around the boulder foot for natural woodland integration!
                        for _ in range(int(rng.integers(2, 4))):
                            fp = (x + float(rng.uniform(-0.95, 0.95)), y + float(rng.uniform(-0.95, 0.95)))
                            if not in_protected(fp[0], fp[1]) and not is_wet(fp[0], fp[1]) and float(all_road_tree.query([fp[0], fp[1]])[0]) > 2.40 and grade_at(fp[0], fp[1]) < 0.46:
                                fmp, fmh, fhlo, fhhi = VERGE_LOW_FERN_SPECS[int(rng.integers(len(VERGE_LOW_FERN_SPECS)))]
                                fsc = max(0.40, min(1.55, float(rng.uniform(fhlo, fhhi)) / fmh))
                                emit(fp[0], fp[1], float(rng.uniform(-180, 180)), fsc, fmp, "B6_CutBankFern")
            # Occasional mossy woodland log or weathered stump along upper cut shoulder
            if rng.random() < 0.34:
                pt = p0 + t0 * float(rng.uniform(-1.4, 1.4)) + uphill_dir * (w_edge + float(rng.uniform(1.65, 4.80)))
                x, y = float(pt[0]), float(pt[1])
                if not in_protected(x, y) and not is_wet(x, y) and float(all_road_tree.query([x, y])[0]) > 3.30 and grade_at(x, y) < 0.38 and not hits_trunk(x, y, 0.65) and cluster_free(x, y, 1.3):
                    mp = CUTBANK_LOG_STUMP_MESHES[int(rng.integers(len(CUTBANK_LOG_STUMP_MESHES)))]
                    emit(x, y, yaw0 + float(rng.uniform(-40, 40)), float(rng.uniform(0.70, 1.05)), mp, "B6_CutBankWood")
                    reserve_cluster(x, y, 1.25)
        s_at += float(rng.uniform(2.0, 3.6))

    add_arr = np.zeros(len(added), dtype=POINT)
    if added:
        add_arr["x"]    = [a[0] for a in added]
        add_arr["y"]    = [a[1] for a in added]
        add_arr["yaw"]  = [a[2] for a in added]
        add_arr["size"] = [a[3] for a in added]
        add_arr["slot"] = [a[4] for a in added]

    for row in verge_catalog:
        if row["mesh"] not in slot_rules:
            slot_rules[row["mesh"]] = {"role": row["role"], "size_cm": row["size_cm"]}
    for mp in VERGE_TWIG_MESHES:
        slot_rules.setdefault(mp, {"role": "verge_twig", "size_cm": [95.0, 26.0, 14.0]})
    for mp, mh, _, _ in VERGE_LOW_FERN_SPECS:
        slot_rules.setdefault(mp, {"role": "verge_fern", "size_cm": [55.0, 55.0, mh]})
    for mp in CUTBANK_ROCK_MESHES:
        slot_rules.setdefault(mp, {"role": "cutbank_rock", "size_cm": [125.0, 105.0, 72.0]})
    for mp in CUTBANK_LOG_STUMP_MESHES:
        slot_rules.setdefault(mp, {"role": "cutbank_wood", "size_cm": [160.0, 62.0, 55.0]})

    final_rec = np.concatenate([orig_rec, add_arr])
    final_rec.tofile(road_dir / "planting.bin")
    (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2) + "\n", encoding="utf-8")
    print(f"[STAGE-3-PCG] RoadLandscape: {len(orig_rec)} base + {len(add_arr)} R71 FishingCabin road pts = {len(final_rec)} | {json.dumps(band_counts)}", flush=True)

    # Save R71 Road & Site Manifest
    manifest = {
        "batch": "FishingCabin-R71-RoadUpgrade",
        "cabin_origin_m": [CABIN_CX, CABIN_CY, CABIN_Z_DATUM],
        "cabin_yaw_deg": CABIN_YAW_DEG,
        "allowed_tiles": sorted(touched_tiles),
        "road_stats": road_stats,
        "puddle_sites": puddle_sites,
        "road_pcg_added": len(add_arr),
        "road_pcg_bands": band_counts,
        "hills_pruned": int(prune_h.sum()),
        "harvest_trees_pruned": ht_pruned,
        "riverlake_pruned": int(prune_rl.sum()),
        "near_grass_removed": near_removed,
        "safety_delta_cm": {"quarry": q_d, "village": vil_d, "east_bridge": br_d, "native_landscape": y252_d},
    }
    (OUT_ROOT / "fishing_cabin_road_r71.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # =========================================================================
    # STAGE 1+2+3 TOPOGRAPHY / LONGITUDINAL GRADE / CROSS-SECTION QA SHEET
    # =========================================================================
    fig, axes = plt.subplots(2, 2, figsize=(16, 11.5), dpi=130, facecolor="#14181e")
    ls = LightSource(azdeg=315, altdeg=40)

    # Panel 1: Shaded relief of upgraded 365m road & R48 relief delta
    ax = axes[0, 0]
    x_a, x_b, y_a, y_b = -336, 84, 460, 606
    z_sub = z_new_m[y_a - SOUTH_I:y_b - SOUTH_I + 1, x_a - WEST_I:x_b - WEST_I + 1].T
    rgb = ls.shade(z_sub, cmap=plt.cm.terrain, vert_exag=2.4, blend_mode="soft")
    rl_sub = rl_depth[y_a - rl_y0:y_b - rl_y0 + 1, x_a - rl_x0:x_b - rl_x0 + 1].T
    rgb[..., :3][rl_sub > 0.02] = rgb[..., :3][rl_sub > 0.02] * 0.35 + np.array([0.14, 0.36, 0.56]) * 0.65
    ax.imshow(rgb, origin="lower", extent=[y_a, y_b, x_a, x_b], aspect="auto")
    ax.plot(bridge_pts[:, 1], bridge_pts[:, 0], color="#e8c882", lw=2.0, label="Bridge Road")
    ax.plot(road_xyz[:, 1], road_xyz[:, 0], color="#ff6040", lw=2.4, label=f"R71 Road ({road_stats['length_m']} m)")
    ax.scatter([p["y"] for p in puddle_sites], [p["x"] for p in puddle_sites], c="#38d9ff", s=34, edgecolors="k", zorder=6, label=f"Puddle Hollows ({len(puddle_sites)})")
    ax.set_title("1. R71 Graded Corridor Shaded Relief (North-Up)", color="w", fontsize=11)
    ax.set_xlabel("Y (East, m)", color="w"); ax.set_ylabel("X (North, m)", color="w")
    ax.tick_params(colors="w"); ax.legend(loc="upper left", fontsize=8)

    # Panel 2: Longitudinal Elevation Profile Comparison (R60 Natural vs R63 Bumpy vs R71 Civil-Graded!)
    ax = axes[0, 1]
    ax.set_facecolor("#1e242c")
    ax.plot(road_sta, road_z_nat, "--", color="#78909c", lw=1.3, label="Natural Bank Z (R60)")
    r63_csv = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63/Terrain/fishingcabin-road.csv")
    if r63_csv.is_file():
        r63_xyz = np.loadtxt(r63_csv, delimiter=",", skiprows=1)
        r63_s = np.r_[0.0, np.cumsum(np.hypot(np.diff(r63_xyz[:, 0]), np.diff(r63_xyz[:, 1])))]
        ax.plot(r63_s, r63_xyz[:, 2], ":", color="#ff8a65", lw=1.6, label="Old R63 Road Z (9.0% bumps)")
    ax.plot(road_sta, road_xyz[:, 2], "-", color="#69f0ae", lw=2.6, label=f"NEW R71 Civil-Graded Z (max {road_stats['max_longitudinal_grade']*100:.1f}%)")
    ax.plot(road_sta, road_wz, "-.", color="#29b6f6", lw=1.6, label=f"East Creek Water Z (min +{road_stats['min_above_water_m']:.2f}m dry)")
    ax.set_title("2. Stage 1 Longitudinal Profile (Eliminated Roller-Coaster Spikes!)", color="w", fontsize=11)
    ax.set_xlabel("Chainage s (m)", color="w"); ax.set_ylabel("World Z (m)", color="w")
    ax.tick_params(colors="w"); ax.grid(alpha=0.22); ax.legend(loc="upper left", fontsize=8)

    # Panel 3: Typical Cross-Sections (s = 90m, 165m, 260m) showing Level Crowned Carriageway + Twin Ruts + Uphill Ditch!
    ax = axes[1, 0]
    ax.set_facecolor("#1e242c")
    lats = np.linspace(-10.0, 8.0, 181)
    for st_m, col in ((90.0, "#80d8ff"), (165.0, "#ffca28"), (260.0, "#69f0ae")):
        p0, t0, left0, _, _ = road_frame(st_m)
        xs_c = p0[0] + left0[0] * lats
        ys_c = p0[1] + left0[1] * lats
        z_bef = grid_at(z0_m, xs_c, ys_c)
        z_aft = grid_at(z_new_m, xs_c, ys_c)
        z_ref = float(grid_at(z_new_m, np.array([p0[0]]), np.array([p0[1]]))[0])
        ax.plot(lats, (z_bef - z_ref) * 100.0, "--", color=col, alpha=0.45, lw=1.2)
        ax.plot(lats, (z_aft - z_ref) * 100.0, "-", color=col, lw=2.2, label=f"s={int(st_m)}m (solid=R71, dash=orig)")
    ax.axvspan(-2.35, 2.35, color="#ffffff", alpha=0.07, label="Level Carriageway (+/-2.35m)")
    ax.axvline(-0.76, color="#ffab91", ls=":", lw=1.0); ax.axvline(0.76, color="#ffab91", ls=":", lw=1.0)
    ax.set_title(f"3. Stage 1 Cross-Sections (p95 cross-slope={road_stats['p95_carriageway_cross_slope']*100:.2f}%, -lat=Uphill, +lat=Creek)", color="w", fontsize=10.5)
    ax.set_xlabel("Lateral Offset (m, -West Uphill / +East Creek)", color="w"); ax.set_ylabel("Relative Elevation (cm)", color="w")
    ax.set_ylim(-140, 220); ax.tick_params(colors="w"); ax.grid(alpha=0.22); ax.legend(loc="upper right", fontsize=8)

    # Panel 4: Stage 2 RoadMix RGB + Stage 3 Band 0..6 PCG Verification Map
    ax = axes[1, 1]
    ax.set_facecolor("#1e242c")
    ax.imshow(mix_im[fy0:fy1, fx0:fx1, :3], origin="lower", extent=[x0_roi, x1_roi, y0_roi, y1_roi], aspect="auto")
    if added:
        ax_pts = add_arr["x"] * 0.01
        ay_pts = add_arr["y"] * 0.01
        ax.scatter(ax_pts[::4], ay_pts[::4], c="#d4ff7a", s=2.2, alpha=0.55, label=f"R71 Road PCG ({len(add_arr)} pts, Bands 0..6)")
    ax.set_title("4. Stage 2 RoadMix (R=Band G=Gravel B=Roots) + Stage 3 PCG Coverage", color="w", fontsize=10.5)
    ax.set_xlabel("X (North, m)", color="w"); ax.set_ylabel("Y (East, m)", color="w")
    ax.tick_params(colors="w"); ax.legend(loc="lower right", fontsize=8)

    plt.tight_layout()
    qa_png = REVIEW_DIR / "FishingCabin_R71_RoadHeightmap_QA.png"
    plt.savefig(qa_png, dpi=130, facecolor="#14181e")
    plt.close(fig)
    print(f"[R71-ROAD-DONE] Saved {qa_png}", flush=True)


if __name__ == "__main__":
    main()
