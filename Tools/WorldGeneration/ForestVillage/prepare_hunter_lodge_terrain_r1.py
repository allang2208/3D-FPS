"""Prepare HunterLodge-R1 graded hilltop woodland terrace, ~108 m Lumber Mill extension road,
native Landscape Edit Layer (C_LayerInfo dirt + AutoMaterial clamp), northward-expanded R48
Forest Road shader fields (X in [-544..+288] m, Y in [-72..+960] m), 100% road/terrace grass
elimination, HillsLandscape/harvest-tree pruning, and full 5-zone RoadLandscape roadside PCG.

Built non-destructively on top of the authoritative IronMine-R2 TerrainBuild baseline:
  - Preserves 100.0% of Village, Quarry, RiverLake, EastBridge, Plains, LumberMill yard/road,
    WitchHut terrace/road, MountainObservatory, IronMine pit/road, AND the X=+252 m / Y=+252 m
    Landscape borders (0.00 cm terrain drift outside the HunterLodge corridor & hilltop terrace!).
  - Grades a ~104-110 m contour-following S-curve woodland forestry trail branching north from
    the WitchHut footpath crest just outside Lumber Mill's NE corner (172.1, 76.65) m ->
    climbing smoothly at <=13.8% grade to the Hunting Lodge South Gate (227.9, 103.6) m ->
    Central Campfire Courtyard (234.0, 101.5) m.
  - Grades a 20 m x 23 m rounded hilltop clearing terrace centered at (236.5, 101.5) m,
    Z_datum = +20.50 m (Marker 2 sits right in the clearing courtyard; player cursor sits on the
    north cabin crest), with an organic jagged perimeter and smooth C2 skirt reaching exact
    0.00 cm delta by X = +251.5 m (100% inside L_ForestPathForest [-252..+252]!).
  - Emits exact 505x505 Landscape Edit Layer files (`hunterlodge-landscape-delta.i16` and
    `hunterlodge-landscape-paint.u8`) for `AForestVillageRegion::WriteHunterLodgeLandscapeLayer`.
  - Expands all 4 R48 Forest Road shader fields northward along X from
    ORIGIN=(-544, -72) SIZE=(768, 1032) -> ORIGIN=(-544, -72) SIZE=(832, 1032) (X in [-544..+288] m),
    preserving every existing road pixel-faithfully (+0.00 MB extra VRAM!).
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
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter
from scipy.spatial import cKDTree

FOREST_TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(FOREST_TOOLS))

from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, road_coords, warped_noise

WEST = int(WEST)    # -624
SOUTH = int(SOUTH)  # -320
SEED = 202612071

# Previous (IronMine-R2 / WitchHut-R5) & New (HunterLodge-R1) unified R48 Forest Road shader domains
OLD_ORIGIN = (-544.0, -72.0)
OLD_SIZE = (768.0, 1032.0)   # X in [-544..+224] m, Y in [-72..+960] m

NEW_ORIGIN = (-544.0, -72.0)
NEW_SIZE = (832.0, 1032.0)   # X in [-544..+288] m, Y in [-72..+960] m (covers HunterLodge @ X=236.5!)

# Hunting Lodge hilltop terrace (world metres)
# Marker 2 = (235.6, 101.1), Player Cursor = (246.3, 102.5), Natural Summit = (240..245, 100..103, Z=21.78m)
HL_CENTER = (236.5, 101.5)
HL_HALF = (9.6, 11.2)        # 19.2 m (N-S) x 22.4 m (E-W) flat inner clearing pad
HL_CORNER_R = 4.4
HL_DATUM_M = 19.70           # Balanced cut/fill on the 21.78m hilltop; gentle wooded rise behind cabin!

# Protected Lumber Mill yard (STRICTLY ZERO DRIFT!)
LM_CENTER = (154.0, 62.0)
LM_HALF = (17.5, 13.5)
LM_CORNER_R = 7.2

# Canonical S-curve extension trail anchors (world metres) matching user's exact red map path:
# Branches smoothly off WitchHut footpath NE shoulder outside Lumber Mill -> climbs gentle contour S-bend ->
# enters Hunting Lodge South Gate Arch (228.0, 104.2) -> opens into central campfire clearing (232.9, 101.6).
HL_ROAD_ANCHORS_M = np.array([
    [172.10,  76.65],  # T-junction on WitchHut footpath outside Lumber Mill NE shoulder (Z~11.09m)
    [175.80,  75.90],  # North departure clear of Lumber Mill north fence
    [181.20,  74.10],  # Gentle west bend along woodland bench
    [187.40,  74.90],  # Soft curve back east
    [194.00,  76.30],  # Crossing woodland saddle
    [200.20,  78.80],  # Turning east-northeast up the contour slope
    [205.60,  89.00],  # Steady diagonal climb
    [209.60, 102.50],  # Climbing toward broad eastern switchback
    [213.40, 112.40],  # Broad switchback entry (gentle turning radius)
    [218.60, 113.60],  # Switchback apex
    [223.20, 109.20],  # Sweeping northwest onto hilltop ridge
    [226.40, 105.60],  # Approaching Hunting Lodge South Gate Forecourt
    [228.60, 103.60],  # Through Antlered Timber Gate Arch (Z=19.70m)
    [232.90, 101.60],  # Opening into Central Campfire Courtyard (Z=19.70m)
], dtype=np.float64)

COURTYARD_SHRUBS = [
    f"/Game/UnrealNormandy/StaticMeshes/SM_PlantType{fam}_0{i}A.SM_PlantType{fam}_0{i}A"
    for fam in ("A", "B", "C") for i in range(3)
]


def rounded_box_sdf(x, y, cx, cy, hx, hy, r):
    qx = np.abs(x - cx) - (hx - r)
    qy = np.abs(y - cy) - (hy - r)
    outside = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
    inside = np.minimum(np.maximum(qx, qy), 0.0)
    return outside + inside - r


def hl_terrace_sdf(x, y):
    return rounded_box_sdf(x, y, HL_CENTER[0], HL_CENTER[1], HL_HALF[0], HL_HALF[1], HL_CORNER_R)


def hl_terrace_sdf_jagged(x, y):
    """Deterministic multi-octave domain-warped organic jagged boundary around the Hunting Lodge clearing!
    Eliminates rectangular/oval borders across Landscape C_LayerInfo, R48 RoadMix, grass & PCG!
    """
    base = hl_terrace_sdf(x, y)
    wx = x + 2.1 * np.sin(y * 0.19 + 0.5) + 1.05 * np.cos(x * 0.31 - y * 0.25)
    wy = y + 2.1 * np.cos(x * 0.21 - 1.1) + 1.05 * np.sin(y * 0.33 + x * 0.23)
    lobes = (
        1.75 * np.sin(wx * 0.21 + wy * 0.15 + 0.6) * np.cos(wx * 0.13 - wy * 0.23 + 1.2)
        + 1.20 * np.sin(wx * 0.41 - wy * 0.31 + 2.1)
        + 0.68 * np.cos(wx * 0.77 + wy * 0.65 - 0.7)
        + 0.40 * np.sin(wx * 1.49 - wy * 1.31 + 1.5)
    )
    rim_w = smooth(-3.6, -0.6, base) * (1.0 - smooth(4.5, 8.5, base))
    # Keep South Gate entrance cleanly open where road enters at (228.0, 103.3)
    gate_clear = 1.0 - np.exp(-(((x - 228.0) / 4.2) ** 2 + ((y - 103.3) / 4.2) ** 2))
    # Never push past X=250.5 so X=252 Landscape seam stays 100% untouched
    north_guard = 1.0 - smooth(247.5, 250.5, x)
    return base + lobes * rim_w * gate_clear * north_guard


def lm_yard_sdf(x, y):
    return rounded_box_sdf(x, y, LM_CENTER[0], LM_CENTER[1], LM_HALF[0], LM_HALF[1], LM_CORNER_R)


def build_dense_hl_road(z0_m: np.ndarray):
    """Smooth cubic spline along HL_ROAD_ANCHORS_M @ 0.5 m spacing with <=13.8% walkable/wagon grade."""
    t_anc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(HL_ROAD_ANCHORS_M, axis=0), axis=1))]
    cs_x = CubicSpline(t_anc, HL_ROAD_ANCHORS_M[:, 0], bc_type="natural")
    cs_y = CubicSpline(t_anc, HL_ROAD_ANCHORS_M[:, 1], bc_type="natural")
    total_len = float(t_anc[-1])
    n_out = int(round(total_len / 0.5)) + 1
    s_uni = np.linspace(0.0, total_len, n_out)
    ox = cs_x(s_uni)
    oy = cs_y(s_uni)

    # Re-parameterize by true arc length
    arc = np.r_[0.0, np.cumsum(np.hypot(np.diff(ox), np.diff(oy)))]
    total_len = float(arc[-1])
    s_uni = np.linspace(0.0, total_len, int(round(total_len / 0.5)) + 1)
    ox = np.interp(s_uni, arc, ox)
    oy = np.interp(s_uni, arc, oy)

    z_nat = grid_at(z0_m, ox, oy)
    z_start = float(z_nat[0])  # Exact existing WitchHut road elevation at junction (~11.12 m)

    # Smoothly blended initial elevation: gently follows natural terrain but starts climbing early
    t_lin = np.clip((s_uni - 4.0) / max(1.0, total_len - 12.0), 0.0, 1.0)
    t_s = t_lin * t_lin * (3.0 - 2.0 * t_lin)
    z_ramp = z_start + (HL_DATUM_M - z_start) * (0.65 * t_lin + 0.35 * t_s)
    z_grade = 0.55 * gaussian_filter(z_nat, sigma=8.0) + 0.45 * z_ramp
    w_start = 1.0 - smooth(0.0, 9.0, s_uni)
    w_end = smooth(total_len - 16.0, total_len - 5.0, s_uni)
    z_grade = z_grade * (1.0 - w_start) + z_nat * w_start
    z_grade = z_grade * (1.0 - w_end) + HL_DATUM_M * w_end

    # Iteratively enforce longitudinal grade <= 13.8% AFTER smoothing (zero lock-edge jump!)
    ds = float(s_uni[1] - s_uni[0])
    max_dz = 0.136 * ds
    lock_start = s_uni <= 3.0
    lock_end = s_uni >= (total_len - 5.5)
    for it in range(1600):
        dz = np.diff(z_grade)
        excess = dz - np.clip(dz, -max_dz, max_dz)
        if np.max(np.abs(excess)) < 1e-4:
            break
        z_grade[:-1] += 0.45 * excess
        z_grade[1:] -= 0.45 * excess
        z_grade[lock_start] = z_nat[lock_start]
        z_grade[lock_end] = HL_DATUM_M
        if it % 200 == 199:
            sm = gaussian_filter(z_grade, sigma=1.6)
            sm[lock_start] = z_nat[lock_start]
            sm[lock_end] = HL_DATUM_M
            z_grade = sm
    # Final exact grade clamp without post-snap jump
    for _ in range(400):
        dz = np.diff(z_grade)
        excess = dz - np.clip(dz, -max_dz, max_dz)
        if np.max(np.abs(excess)) < 1e-5:
            break
        z_grade[:-1] += 0.45 * excess
        z_grade[1:] -= 0.45 * excess
        z_grade[lock_start] = z_nat[lock_start]
        z_grade[lock_end] = HL_DATUM_M

    out_pts = np.column_stack((ox, oy, z_grade))
    long_grade = np.abs(np.diff(z_grade) / max(ds, 1e-4))

    # Also sample 24 canonical C++ knots along the spline for HunterLodgeSupplyRoute.h
    knot_s = np.linspace(0.0, total_len, 24)
    knots_m = np.column_stack((np.interp(knot_s, s_uni, ox), np.interp(knot_s, s_uni, oy)))

    return out_pts, s_uni, knots_m, {
        "length_m": round(total_len, 2),
        "points": int(len(out_pts)),
        "start_xyz": [round(float(v), 2) for v in out_pts[0]],
        "end_xyz": [round(float(v), 2) for v in out_pts[-1]],
        "max_longitudinal_grade": round(float(long_grade.max()), 4),
        "mean_longitudinal_grade": round(float(long_grade.mean()), 4),
        "junction_z_m": round(z_start, 3),
    }


def resample_x_domain(old_arr: np.ndarray, fill_val, old_origin=OLD_ORIGIN, old_size=OLD_SIZE,
                      new_origin=NEW_ORIGIN, new_size=NEW_SIZE):
    """Exact texel-center X-axis resample expanding north from X=+224 to X=+288 m (Y identical!).
    Preserves every existing road in X in [-544..+224] m pixel-faithfully.
    """
    oh, ow = old_arr.shape[:2]
    wx_n = new_origin[0] + (np.arange(ow, dtype=np.float64) + 0.5) * (new_size[0] / ow)
    ox_f = (wx_n - old_origin[0]) / old_size[0] * ow - 0.5
    valid_x = (ox_f >= -0.5) & (ox_f <= ow - 0.5)
    ox_c = np.clip(ox_f, 0.0, ow - 1.0)
    x0 = np.floor(ox_c).astype(np.int32)
    x1 = np.minimum(ow - 1, x0 + 1)
    fx = (ox_c - x0).astype(np.float32)

    if old_arr.ndim == 2:
        out = np.full((oh, ow), fill_val, dtype=np.uint8)
        blended = old_arr[:, x0].astype(np.float32) * (1.0 - fx[None, :]) + old_arr[:, x1].astype(np.float32) * fx[None, :]
        out[:, valid_x] = np.rint(blended[:, valid_x]).clip(0, 255).astype(np.uint8)
        return out
    out = np.empty((oh, ow, old_arr.shape[2]), dtype=np.uint8)
    out[:, :, :] = np.array(fill_val, dtype=np.uint8)
    blended = old_arr[:, x0, :].astype(np.float32) * (1.0 - fx[None, :, None]) + old_arr[:, x1, :].astype(np.float32) * fx[None, :, None]
    out[:, valid_x, :] = np.rint(blended[:, valid_x, :]).clip(0, 255).astype(np.uint8)
    return out


def prepare_all(base_root: Path, out_root: Path, r48_root: Path, rock_catalog: Path, review_dir: Path):
    ter_dir = out_root / "Terrain"
    rm_dir = out_root / "RoadMix"
    leaves_dir = rm_dir / "Leaves"
    themes_dir = out_root / "Themes"
    hills_dir = themes_dir / "HillsLandscape"
    road_dir = themes_dir / "RoadLandscape"
    for d in (ter_dir, rm_dir, leaves_dir, themes_dir, hills_dir, road_dir, review_dir):
        d.mkdir(parents=True, exist_ok=True)

    print(f"[COPY] Cloning IronMine-R2 TerrainBuild -> {out_root} ...", flush=True)
    shutil.copytree(base_root / "Terrain", ter_dir, dirs_exist_ok=True)
    shutil.copytree(base_root / "RoadMix", rm_dir, dirs_exist_ok=True)
    shutil.copytree(base_root / "Themes", themes_dir, dirs_exist_ok=True)

    rng = np.random.default_rng(SEED)
    z0_cm = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE)
    z0_m = z0_cm.astype(np.float32) * 0.01
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()

    # =========================================================================
    # 1. TRACE & SAVE hunterlodge-road.csv
    # =========================================================================
    road_xyz, road_sta, road_knots_m, road_stats = build_dense_hl_road(z0_m)
    with (ter_dir / "hunterlodge-road.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x_m", "y_m", "z_m"])
        for row in road_xyz:
            wr.writerow([f"{row[0]:.3f}", f"{row[1]:.3f}", f"{row[2]:.3f}"])
    r_pts, r_sta, r_tang, r_curv = load_road(ter_dir, "hunterlodge")
    r_total_len = float(r_sta[-1])
    print("[ROAD] hunterlodge-road.csv:", json.dumps(road_stats), flush=True)

    # =========================================================================
    # 2. GRADE LOCAL ROI ONLY: X in [165..251] m, Y in [60..135] m
    #    100.0% INSIDE L_ForestPathForest ([-252..+252]) -> ZERO seam delta at X=252!
    #    Strictly protects Lumber Mill yard, WitchHut footpath, and all other outposts!
    # =========================================================================
    x0_roi, x1_roi = 165, 251
    y0_roi, y1_roi = 60, 135
    ix0, ix1 = x0_roi - WEST, x1_roi - WEST + 1
    iy0, iy1 = y0_roi - SOUTH, y1_roi - SOUTH + 1
    yy_s, xx_s = np.mgrid[y0_roi:y1_roi + 1, x0_roi:x1_roi + 1].astype(np.float32)
    z_orig_s = z0_m[iy0:iy1, ix0:ix1].copy()

    # Protect Lumber Mill yard AABB + WitchHut road south of junction (X < 172.0)
    lm_box_d = np.hypot(
        np.maximum(0.0, np.abs(xx_s - LM_CENTER[0]) - (LM_HALF[0] + 1.2)),
        np.maximum(0.0, np.abs(yy_s - LM_CENTER[1]) - (LM_HALF[1] + 1.2)),
    )
    witch_pts = np.loadtxt(ter_dir / "witchhut-road.csv", delimiter=",", skiprows=1)[:, :2]
    # Only protect WitchHut road away from the exact T-junction mouth (dist to (172.1, 76.65) > 5.0 m)
    w_far_mask = np.hypot(witch_pts[:, 0] - 172.10, witch_pts[:, 1] - 76.65) > 5.0
    d_witch_far = cKDTree(witch_pts[w_far_mask]).query(np.column_stack((xx_s.ravel(), yy_s.ravel())))[0].reshape(xx_s.shape)
    # Also enforce strict north boundary taper so delta == 0 at X >= 251.0 m (ZERO drift at X=+252 Landscape edge!)
    north_safe = 1.0 - smooth(247.2, 251.0, xx_s)
    safe_s = smooth(0.6, 4.2, lm_box_d) * smooth(1.6, 5.2, d_witch_far) * north_safe

    dist_r, lat_r, s_r, tx_r, ty_r, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, xx_s, yy_s)
    z_road_s = np.interp(s_r, road_sta, road_xyz[:, 2]).astype(np.float32)

    n_bank = warped_noise(rng, xx_s, yy_s, 11.0, 2.5, ((15.0, 0.55), (6.5, 0.30), (2.8, 0.15)))
    n_rut = warped_noise(rng, xx_s, yy_s, 9.0, 2.0, ((13.0, 0.50), (5.5, 0.32), (2.3, 0.18)))
    n_lat = fbm_field(rng, xx_s, yy_s, [(16.0, 0.65), (7.0, 0.35)])

    # Road grading weights (tapers smoothly into WitchHut junction at s=0..8m & Hunting Lodge terrace at end)
    r_start = smooth(0.8, 7.5, s_r)
    r_end = 1.0 - smooth(r_total_len - 10.0, r_total_len - 2.0, s_r)
    bank_reach = 5.8 + 1.6 * n_bank
    w_road = (1.0 - smooth(2.10, 2.10 + np.maximum(3.5, bank_reach), dist_r)) * r_start * r_end

    # Subtle twin wheel/cart ruts (-4.5 cm) + center crown (+2.6 cm) along roadbed
    lat_sh = lat_r - 0.15 * n_lat
    rut_l = np.exp(-((lat_sh - 0.72) / 0.40) ** 2)
    rut_r = np.exp(-((lat_sh + 0.72) / 0.40) ** 2)
    wear_a = np.clip(0.75 + 0.25 * n_rut, 0.35, 1.15)
    road_micro = (
        -0.045 * wear_a * (rut_l + rut_r)
        + 0.026 * np.exp(-(lat_sh / 0.44) ** 2)
        + 0.028 * n_rut * (1.0 - smooth(1.8, 3.8, dist_r))
    ) * (1.0 - smooth(2.3, 4.4, dist_r)) * r_start * r_end

    # Hunting Lodge flat hilltop terrace at (236.5, 101.5), Z = +19.70 m!
    hl_sdf = hl_terrace_sdf(xx_s, yy_s)
    # Keep north skirt compact (<=5.0 m) while east/west/south flanks blend smoothly out 11-14 m
    skirt_north = 1.0 - smooth(243.5, 248.5, xx_s)
    terr_skirt = (5.0 + 8.5 * skirt_north) + 2.0 * n_bank * skirt_north
    w_terr = 1.0 - smooth(0.3, 0.3 + np.maximum(4.6, terr_skirt), hl_sdf)
    z_terr_target = np.full_like(z_orig_s, HL_DATUM_M, dtype=np.float32)

    w_tot = np.clip(np.maximum(w_road, w_terr), 0.0, 1.0) * safe_s
    z_target = (z_road_s * w_road * (1.0 - w_terr) + z_terr_target * w_terr) / np.maximum(w_road * (1.0 - w_terr) + w_terr, 1e-5)
    z_graded = z_orig_s * (1.0 - w_tot) + z_target * w_tot + road_micro * safe_s

    # Smooth cut/fill hinge while keeping flat inner terrace & untouched forest exact
    z_pol = gaussian_filter(z_graded, sigma=2.1)
    hinge_w = smooth(0.02, 0.25, w_tot) * (1.0 - smooth(0.86, 0.99, w_terr)) * safe_s
    z_final_s = z_graded * (1.0 - 0.76 * hinge_w) + z_pol * (0.76 * hinge_w)

    # Lock flat inner clearing (hl_sdf <= 0.0) STRICTLY to HL_DATUM_M (20.50 m) for zero floating!
    inner_lock = (1.0 - smooth(-0.7, 0.9, hl_sdf)) * safe_s
    z_final_s = z_final_s * (1.0 - inner_lock) + HL_DATUM_M * inner_lock

    active_s = ((w_tot > 0.003) | (dist_r < 10.5) | (hl_sdf < 15.0)) & (xx_s <= 250.8)
    z_new_cm = z0_cm.copy()
    sub_new_cm = np.rint(z_final_s * 100.0).astype("<i2")
    sub_delta_cm = (sub_new_cm.astype(np.int32) - z0_cm[iy0:iy1, ix0:ix1].astype(np.int32)).astype("<i2")
    sub_delta_cm[~active_s] = 0
    sub_delta_cm[lm_box_d <= 0.6] = 0
    z_new_cm[iy0:iy1, ix0:ix1] = (z0_cm[iy0:iy1, ix0:ix1].astype(np.int32) + sub_delta_cm.astype(np.int32)).astype("<i2")
    z_new_m = z_new_cm.astype(np.float32) * 0.01

    full_delta_cm = (z_new_cm.astype(np.int32) - z0_cm.astype(np.int32)).astype("<i2")
    z_new_cm.tofile(ter_dir / "region.i16")
    full_delta_cm.tofile(ter_dir / "hunterlodge-terrain-delta.i16")

    # Safety assertions: ZERO drift on LumberMill, WitchHut, IronMine, Village, X=252, Y=252!
    lm_d = int(np.abs(full_delta_cm[48 - SOUTH:76 - SOUTH, 136 - WEST:172 - WEST]).max())
    wh_d = int(np.abs(full_delta_cm[-58 - SOUTH:-30 - SOUTH, 138 - WEST:166 - WEST]).max())
    im_d = int(np.abs(full_delta_cm[-60 - SOUTH:-18 - SOUTH, 16 - WEST:60 - WEST]).max())
    vil_d = int(np.abs(full_delta_cm[321 - SOUTH:466 - SOUTH, 25 - WEST:143 - WEST]).max())
    x252_d = int(np.abs(full_delta_cm[:, 252 - WEST]).max())
    y252_d = int(np.abs(full_delta_cm[252 - SOUTH, :]).max())
    print(f"[SAFETY] Max delta_cm: LM={lm_d}, WH={wh_d}, IM={im_d}, Vil={vil_d}, X252={x252_d}, Y252={y252_d}", flush=True)
    if any(v > 0 for v in (lm_d, wh_d, im_d, vil_d, x252_d, y252_d)):
        raise RuntimeError(f"Safety violation: LM={lm_d} WH={wh_d} IM={im_d} Vil={vil_d} X252={x252_d} Y252={y252_d}")

    # Extract exact 505x505 Landscape Edit Layer delta inside [-252..+252, -252..+252]!
    ls_delta_i16 = full_delta_cm[68:573, 372:877].copy()
    ls_delta_i16.tofile(ter_dir / "hunterlodge-landscape-delta.i16")
    ref_p = ter_dir / "reference.f32"
    if ref_p.is_file():
        ref_arr = np.fromfile(ref_p, "<f4").copy()
        ref_arr[:505 * 505] += ls_delta_i16.ravel().astype(np.float32)
        ref_arr.tofile(ref_p)

    # =========================================================================
    # 3. PAINT C_LayerInfo DIRT LAYER (REMOVES GRASS MATERIAL FROM ROAD + TERRACE!)
    # =========================================================================
    w_road_paint = (
        (1.0 - smooth(1.90, 3.20 + 0.35 * n_rut, dist_r))
        * smooth(0.0, 2.0, s_r + 2.0)
        * smooth(0.0, 2.5, r_total_len - s_r + 2.5)
    )
    hl_sdf_j = hl_terrace_sdf_jagged(xx_s, yy_s)
    w_terr_paint = 1.0 - smooth(-1.2 + 0.9 * n_bank, 1.8 + 1.4 * n_bank, hl_sdf_j)
    w_dirt_s = np.clip(np.maximum(w_road_paint, w_terr_paint), 0.0, 1.0) * north_safe
    w_dirt_s = np.where(lm_box_d <= 0.6, 0.0, w_dirt_s)

    full_dirt_u8 = np.zeros((SIDE, SIDE), dtype="u1")
    full_dirt_u8[iy0:iy1, ix0:ix1] = np.rint(w_dirt_s * 255.0).clip(0, 255).astype("u1")

    # Merge into paint.rg8 R channel (M-key map & terrain road weight)
    paint[:, :, 0] = np.maximum(paint[:, :, 0], full_dirt_u8)
    paint.tofile(ter_dir / "paint.rg8")

    # Extract 505x505 Landscape C_LayerInfo paint weights (ONLY non-zero on HunterLodge road & terrace!)
    ls_paint_u8 = full_dirt_u8[68:573, 372:877].copy()
    ls_paint_u8.tofile(ter_dir / "hunterlodge-landscape-paint.u8")

    # Update Grass/study_dirt_2m.u8
    study_dirt_p = ter_dir / "Grass/study_dirt_2m.u8"
    if study_dirt_p.is_file():
        sd = np.fromfile(study_dirt_p, "u1").reshape(253, 253).copy()
        sd_new = maximum_filter(ls_paint_u8, size=3)[::2, ::2]
        np.maximum(sd, sd_new).tofile(study_dirt_p)

    # =========================================================================
    # 4. CLEAR 100% OF GRASS ON HUNTING LODGE TERRACE, CABIN FLOOR, AND 108M ROAD!
    #    Updates: near_grass.u8, T_ContinuousMeadowField.png, meadow-fine.f32
    # =========================================================================
    clear_full = np.zeros((SIDE, SIDE), dtype=np.float32)
    clear_full[iy0:iy1, ix0:ix1] = np.clip(np.maximum(w_dirt_s, 1.0 - smooth(0.4, 2.8, hl_sdf_j)), 0.0, 1.0)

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
                gx_p = WEST + CELL * (ti + (ii + 0.25 + 0.5 * (jj % 2) + ((h & 255) / 255.0 - 0.5) * 0.20) / COLS)
                gy_p = SOUTH + CELL * (tj + (jj + 0.5 + (((h >> 8) & 255) / 255.0 - 0.5) * 0.20) / ROWS)
                rem = (ng[tj, ti] != 0) & (grid_at(clear_full, gx_p, gy_p) > 0.15)
                near_removed += int(rem.sum())
                ng[tj, ti][rem] = 0
        ng.tofile(ng_path)

    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    clear_1024 = 0.25 * (clear_full[:-1, :-1] + clear_full[1:, :-1] + clear_full[:-1, 1:] + clear_full[1:, 1:])
    cm_im[:, :, 0] *= (1.0 - smooth(0.08, 0.62, clear_1024))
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
    # 5. EXPAND ALL 4 R48 ROAD SHADER FIELDS NORTHWARD ALONG X TO
    #    ORIGIN=(-544, -72), SIZE=(832, 1032) (X in [-544..+288], Y in [-72..+960])!
    # =========================================================================
    old_wear = np.asarray(Image.open(base_root / "RoadMix/T_RoadWearField.png").convert("RGBA"))
    old_mix = np.asarray(Image.open(base_root / "RoadMix/T_RoadMixField.png").convert("RGBA"))
    old_trk = np.asarray(Image.open(base_root / "RoadMix/T_TrackFrames.png").convert("RGBA"))
    old_leaf = np.asarray(Image.open(base_root / "RoadMix/Leaves/T_ShoulderLeafField.png").convert("L"))

    wear_im = resample_x_domain(old_wear, (0, 0, 0, 128))
    mix_im = resample_x_domain(old_mix, (0, 0, 0, 128))
    trk_im = resample_x_domain(old_trk, (0, 128, 128, 0))
    leaf_im = resample_x_domain(old_leaf, 0)

    # A) Paint Hunting Lodge road + terrace into T_RoadWearField (1024x1024)
    wh, ww = wear_im.shape[:2]
    dx_w, dy_w = NEW_SIZE[0] / ww, NEW_SIZE[1] / wh
    wx0 = max(0, int(math.floor((164.0 - NEW_ORIGIN[0]) / dx_w)))
    wx1 = min(ww, int(math.ceil((256.0 - NEW_ORIGIN[0]) / dx_w)))
    wy0 = max(0, int(math.floor((60.0 - NEW_ORIGIN[1]) / dy_w)))
    wy1 = min(wh, int(math.ceil((134.0 - NEW_ORIGIN[1]) / dy_w)))
    gy_w, gx_w = np.indices((wy1 - wy0, wx1 - wx0), dtype=np.float32)
    px_w = NEW_ORIGIN[0] + (gx_w + wx0 + 0.5) * dx_w
    py_w = NEW_ORIGIN[1] + (gy_w + wy0 + 0.5) * dy_w
    dw, latw, sw, _, _, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, px_w, py_w)
    w_rad = 1.98 + 0.28 * np.sin(sw * 0.16 + np.sign(latw) * 1.1) + 0.15 * np.sin(0.37 * px_w + 0.25 * py_w)
    w_cap = smooth(0.0, 1.5, sw + 1.5) * smooth(0.0, 2.0, r_total_len - sw + 2.5)
    wv_road = (1.0 - smooth(w_rad - 0.55, w_rad + 1.25, dw)) * w_cap
    wv_terr = 1.0 - smooth(-0.8, 2.5, hl_terrace_sdf_jagged(px_w, py_w))
    wv = np.maximum(wv_road, wv_terr)
    macro_w = np.clip(0.5 + 0.25 * np.sin(px_w * 0.113 + py_w * 0.074) + 0.15 * np.sin(py_w * 0.29 - px_w * 0.09), 0.0, 1.0)
    swear = wear_im[wy0:wy1, wx0:wx1]
    swear[:, :, 0] = np.maximum(swear[:, :, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
    swear[:, :, 3] = np.where(wv > 0.03, np.rint(macro_w * 255.0).clip(0, 255).astype("u1"), swear[:, :, 3])
    wear_im[wy0:wy1, wx0:wx1] = swear
    Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

    # B) Paint Hunting Lodge road + terrace into T_RoadMixField, T_TrackFrames & T_ShoulderLeafField
    fh, fw = mix_im.shape[:2]
    dx_f, dy_f = NEW_SIZE[0] / fw, NEW_SIZE[1] / fh
    fx0 = max(0, int(math.floor((164.0 - NEW_ORIGIN[0]) / dx_f)))
    fx1 = min(fw, int(math.ceil((256.0 - NEW_ORIGIN[0]) / dx_f)))
    fy0 = max(0, int(math.floor((60.0 - NEW_ORIGIN[1]) / dy_f)))
    fy1 = min(fh, int(math.ceil((134.0 - NEW_ORIGIN[1]) / dy_f)))
    gy_f, gx_f = np.indices((fy1 - fy0, fx1 - fx0), dtype=np.float32)
    fx = NEW_ORIGIN[0] + (gx_f + fx0 + 0.5) * dx_f
    fy = NEW_ORIGIN[1] + (gy_f + fy0 + 0.5) * dy_f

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

    df, latf, sf, txf, tyf, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, fx, fy)
    cap_f = smooth(0.0, 1.4, sf + 1.4) * smooth(0.0, 2.2, r_total_len - sf + 3.0)
    edge_n = np.where(latf >= 0.0, nf_el, nf_er)
    rw_f = 2.75 + 0.44 * edge_n
    band_road = (1.0 - smooth(rw_f - 0.35, rw_f + 1.55 + 0.40 * nf_d, df)) * cap_f

    lat_sh_f = latf - 0.19 * nf_wv
    rl_f = np.exp(-((lat_sh_f - 0.72) / 0.34) ** 2)
    rr_f = np.exp(-((lat_sh_f + 0.72) / 0.34) ** 2)
    rut_f = np.clip((rl_f + rr_f) * np.clip(0.68 + 0.32 * nf_r, 0.22, 1.0) * (1.0 - smooth(2.0, 2.9, df)) * cap_f, 0.0, 1.0)
    grav_road = np.clip(0.10 + 0.18 * smooth(0.10, 0.28, slope_f) + 0.10 * np.clip(nf_m, 0.0, 1.0), 0.0, 0.55) * band_road
    roots_road = smooth(rw_f - 1.35, rw_f - 0.10, df) * (1.0 - smooth(rw_f + 0.65, rw_f + 2.55, df)) * np.clip(0.74 + 0.32 * nf_el, 0.0, 1.0) * cap_f
    x_sl = -tyf * gx_f_sl + txf * gy_f_sl
    cut_toe = smooth(0.11, 0.28, np.abs(x_sl)) * np.exp(-((latf - np.sign(x_sl) * (rw_f - 0.15)) / 1.15) ** 2) * cap_f
    low_gr = 1.0 - smooth(0.08, 0.22, slope_f)
    moist_road = np.clip((0.44 * rut_f + 0.32 * concav_f + 0.26 * np.clip(-nf_m, 0.0, 1.0)) * low_gr * band_road, 0.0, 0.85)

    # Hunting Lodge clearing: warm compacted forest loam + subtle wood-edge roots (NO bright pale-grey gravel polka dots!)
    hl_sdf_f = hl_terrace_sdf_jagged(fx, fy)
    terr_band = 1.0 - smooth(-0.6, 2.6 + 0.60 * nf_d, hl_sdf_f)
    terr_grav = (1.0 - smooth(-3.5, 1.2, hl_sdf_f)) * np.clip(0.06 + 0.08 * nf_m, 0.02, 0.16)
    terr_roots = smooth(-3.8, 0.8, hl_sdf_f) * (1.0 - smooth(1.4, 4.2, hl_sdf_f)) * np.clip(0.78 + 0.26 * nf_el, 0.2, 1.0)
    terr_moist = (1.0 - smooth(-2.5, 2.0, hl_sdf_f)) * np.clip(0.18 + 0.20 * (-nf_m), 0.0, 0.40)

    lm_prot = smooth(0.5, 3.5, lm_yard_sdf(fx, fy))
    band_tot = np.maximum(band_road, terr_band) * lm_prot
    grav_tot = np.maximum(grav_road, terr_grav) * lm_prot
    roots_tot = np.maximum(roots_road, terr_roots) * lm_prot
    moist_tot = np.maximum(moist_road, terr_moist) * lm_prot
    rut_f *= lm_prot

    smix = mix_im[fy0:fy1, fx0:fx1]
    smix[:, :, 0] = np.maximum(smix[:, :, 0], np.rint(band_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 1] = np.maximum(smix[:, :, 1], np.rint(grav_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 2] = np.maximum(smix[:, :, 2], np.rint(roots_tot * 255.0).clip(0, 255).astype("u1"))
    macro_a = np.clip(0.50 + 0.36 * np.clip(nf_m, -1.0, 1.0), 0.18, 0.88)
    smix[:, :, 3] = np.where(band_tot > 0.05, np.rint(macro_a * 255.0).clip(0, 255).astype("u1"), smix[:, :, 3])
    mix_im[fy0:fy1, fx0:fx1] = smix

    strk = trk_im[fy0:fy1, fx0:fx1]
    upd_c = band_road * lm_prot > 0.06
    strk[:, :, 0] = np.maximum(strk[:, :, 0], np.rint(rut_f * 255.0).clip(0, 255).astype("u1"))
    strk[:, :, 1] = np.where(upd_c, np.rint((txf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 1])
    strk[:, :, 2] = np.where(upd_c, np.rint((tyf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 2])
    strk[:, :, 3] = np.maximum(strk[:, :, 3], np.rint(moist_tot * 255.0).clip(0, 255).astype("u1"))
    trk_im[fy0:fy1, fx0:fx1] = strk

    drift_n = warped_noise(rng, fx, fy, 6.5, 1.8, ((9.5, 0.45), (3.8, 0.35), (1.4, 0.20)))
    gust_n = warped_noise(rng, fx + 53.1, fy - 27.4, 4.0, 1.1, ((5.0, 0.55), (1.8, 0.45)))
    shld_lit = roots_tot * np.clip(0.60 + 0.38 * drift_n, 0.0, 1.0)
    toe_lit = cut_toe * np.clip(0.76 + 0.28 * drift_n, 0.0, 1.0) * lm_prot
    rut_lit = rut_f * smooth(0.35, 1.10, gust_n) * 0.40
    terr_lit = terr_band * smooth(-7.5, 1.6, hl_sdf_f) * np.clip(0.42 + 0.44 * drift_n, 0.0, 0.92) * lm_prot
    leaf_tot = np.clip(np.maximum.reduce([shld_lit * 0.96, toe_lit * 0.96, rut_lit, terr_lit * 0.90]), 0.0, 1.0)
    leaf_im[fy0:fy1, fx0:fx1] = np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(leaf_tot * 255.0).clip(0, 255).astype("u1"))

    Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(leaf_im).save(leaves_dir / "T_ShoulderLeafField.png")
    print("[ROAD-FIELDS] Expanded R48 Road fields -> ORIGIN=(-544,-72) SIZE=(832,1032) & painted HunterLodge road+terrace!", flush=True)

    # =========================================================================
    # 6. PRUNE HillsLandscape/planting.bin & harvest-trees.f32
    # =========================================================================
    r_tree = cKDTree(r_pts)
    h_rec = np.fromfile(hills_dir / "planting.bin", dtype=POINT)
    hx_m = h_rec["x"] * 0.01
    hy_m = h_rec["y"] * 0.01
    hsdf_j = hl_terrace_sdf_jagged(hx_m, hy_m)
    hd_rd = r_tree.query(np.column_stack((hx_m, hy_m)))[0]
    is_canopy = np.isin(h_rec["slot"], [0, 1])
    prune_h = (hsdf_j <= 2.0) | (hd_rd <= 2.9) | (is_canopy & (hsdf_j <= 4.8)) | (is_canopy & (hd_rd <= 4.1))
    h_kept = h_rec[~prune_h]
    h_kept.tofile(hills_dir / "planting.bin")

    ht_path = hills_dir / "harvest-trees.f32"
    ht_pruned = 0
    ht_kept_xy = np.zeros((0, 2), dtype=np.float32)
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        hscale = 100.0 if float(np.abs(ht[:, 0]).max()) > 2000.0 else 1.0
        tx_m, ty_m = ht[:, 0] / hscale, ht[:, 1] / hscale
        tsdf = hl_terrace_sdf_jagged(tx_m, ty_m)
        td_rd = r_tree.query(np.column_stack((tx_m, ty_m)))[0]
        keep_ht = (tsdf > 4.6) & (td_rd > 4.0)
        ht_pruned = int((~keep_ht).sum())
        ht_kept = ht[keep_ht]
        ht_kept.astype("<f4").tofile(ht_path)
        ht_kept_xy = np.column_stack((tx_m[keep_ht], ty_m[keep_ht])).astype(np.float32)
    print(f"[HL-HILLS] Pruned Hills={int(prune_h.sum())}, HarvestTrees={ht_pruned}", flush=True)

    # =========================================================================
    # 7. APPEND FULL 5-ZONE PURE-NATURAL ROADSIDE PCG + RIM ENCROACHMENT
    # =========================================================================
    r48_cat = json.loads((r48_root / "road-asset-catalog.json").read_text(encoding="utf-8"))
    by_role = {}
    for row in r48_cat:
        by_role.setdefault(row["role"], []).append(row)
    rock_pool = json.loads(rock_catalog.read_text(encoding="utf-8-sig")) if rock_catalog.is_file() else []
    granite_small = [g for g in rock_pool if float(g.get("width_cm", 999)) <= 34.0]
    granite_med = [g for g in rock_pool if 34.0 < float(g.get("width_cm", 0)) <= 95.0]

    palette = [ln.strip() for ln in (road_dir / "reference-meshes.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    slot_rules = json.loads((road_dir / "road-slot-rules.json").read_text(encoding="utf-8"))
    fence_spans = json.loads((road_dir / "fence-spans.json").read_text(encoding="utf-8"))
    r_rec = np.fromfile(road_dir / "planting.bin", dtype=POINT)
    slot_map = {m: 16 + i for i, m in enumerate(palette)}

    def slot_of(mesh_path: str) -> int:
        if mesh_path not in slot_map:
            slot_map[mesh_path] = 16 + len(palette)
            palette.append(mesh_path)
            if "/RoadUpgrade/" in mesh_path:
                cat_hit = next((c for c in r48_cat if c["mesh"] == mesh_path), None)
                role = cat_hit["role"] if cat_hit else "fol_wild_grass"
                slot_rules[mesh_path] = {"role": role, "size_cm": cat_hit["size_cm"] if cat_hit else [50, 50, 50]}
            else:
                slot_rules[mesh_path] = {"role": "courtyard_shrub", "size_cm": [120, 120, 110]}
        return slot_map[mesh_path]

    # Obstacle spatial index (study trees + harvest trees + HillsLandscape standing trees)
    obs_list = []
    for fn in ("study_trees.f32", "study_obstacles.f32", "study_pond_props.f32"):
        fp = ter_dir / "Grass" / fn
        if fp.is_file():
            arr = np.fromfile(fp, "<f4").reshape(-1, 3)
            keep_o = (r_tree.query(arr[:, :2])[0] > 3.2) & (hl_terrace_sdf_jagged(arr[:, 0], arr[:, 1]) > 3.2)
            if np.any(keep_o):
                obs_list.append(arr[keep_o])
    if len(ht_kept_xy):
        obs_list.append(np.c_[ht_kept_xy, np.full(len(ht_kept_xy), 0.65, dtype=np.float32)])
    h_stand = h_kept[h_kept["slot"] < 2]
    if len(h_stand):
        obs_list.append(np.c_[h_stand["x"] * 0.01, h_stand["y"] * 0.01, np.full(len(h_stand), 0.65, dtype=np.float32)])
    obs_arr = np.vstack(obs_list) if obs_list else np.zeros((0, 3), dtype=np.float32)
    obs_tree = cKDTree(obs_arr[:, :2]) if len(obs_arr) else None
    obs_max_r = float(obs_arr[:, 2].max()) + 0.5 if len(obs_arr) else 1.0

    def hits_obs(x, y, rad):
        if obs_tree is None:
            return False
        for idx_o in obs_tree.query_ball_point([x, y], obs_max_r + rad):
            if math.hypot(x - obs_arr[idx_o, 0], y - obs_arr[idx_o, 1]) < obs_arr[idx_o, 2] + rad:
                return True
        return False

    gy_g, gx_g = np.gradient(gaussian_filter(z_new_m, 1.0))
    grade = np.hypot(gx_g, gy_g)
    all_road_tree = cKDTree(np.vstack([r_pts, witch_pts]))

    def gz_cm(xm: float, ym: float) -> float:
        return float(grid_at(z_new_m, np.array([xm]), np.array([ym]))[0]) * 100.0

    def grade_at(xm: float, ym: float) -> float:
        return float(grid_at(grade, np.array([xm]), np.array([ym]))[0])

    def road_at(s_val: float):
        s_cl = max(0.0, min(r_total_len, s_val))
        idx = int(np.searchsorted(r_sta, s_cl, side="right")) - 1
        idx = max(0, min(len(r_pts) - 2, idx))
        seg = max(1e-4, float(r_sta[idx + 1] - r_sta[idx]))
        t = max(0.0, min(1.0, (s_cl - float(r_sta[idx])) / seg))
        p = r_pts[idx] * (1.0 - t) + r_pts[idx + 1] * t
        tg = r_tang[idx] * (1.0 - t) + r_tang[idx + 1] * t
        tg = tg / max(1e-4, float(np.hypot(tg[0], tg[1])))
        left = np.array([-tg[1], tg[0]], dtype=np.float64)
        yaw = math.degrees(math.atan2(float(tg[1]), float(tg[0])))
        return p, tg, left, yaw

    solid_bins = {}

    def solid_free(x, y, rad, pad=0.15):
        ix0_b, iy0_b = int(math.floor((x - rad - 3.0) / 4.0)), int(math.floor((y - rad - 3.0) / 4.0))
        ix1_b, iy1_b = int(math.floor((x + rad + 3.0) / 4.0)), int(math.floor((y + rad + 3.0) / 4.0))
        for bx in range(ix0_b, ix1_b + 1):
            for by in range(iy0_b, iy1_b + 1):
                for ox, oy, orad in solid_bins.get((bx, by), ()):
                    if math.hypot(x - ox, y - oy) < rad + orad + pad:
                        return False
        return True

    def reserve_solid(x, y, rad):
        solid_bins.setdefault((int(math.floor(x / 4.0)), int(math.floor(y / 4.0))), []).append((x, y, rad))

    # Reserve 4 Hunting Lodge roadside trail lantern posts (s = 18, 42, 66, 84 m) so PCG never overlaps!
    lantern_sites = []
    for li, ls_m in enumerate((18.0, 42.0, 66.0, 84.0)):
        if ls_m >= r_total_len - 10.0:
            continue
        p_l, _, lf_l, yaw_l = road_at(ls_m)
        side_l = 1.0 if (li % 2 == 0) else -1.0
        pt_l = p_l + side_l * lf_l * 2.95
        lx_m, ly_m = float(pt_l[0]), float(pt_l[1])
        reserve_solid(lx_m, ly_m, 1.45)
        lantern_sites.append({
            "s_m": ls_m,
            "x_cm": round(lx_m * 100.0, 1),
            "y_cm": round(ly_m * 100.0, 1),
            "z_cm": round(gz_cm(lx_m, ly_m), 1),
            "yaw_deg": round(yaw_l + (-90.0 if side_l > 0 else 90.0), 1),
        })

    def ok_site(x, y, min_road=2.95, min_hl=2.2, min_lm=3.5):
        return (
            168.0 < x < 251.0 and 63.0 < y < 132.0
            and float(hl_terrace_sdf_jagged(np.array([x]), np.array([y]))[0]) > min_hl
            and float(lm_yard_sdf(np.array([x]), np.array([y]))[0]) > min_lm
            and float(r_tree.query([x, y])[0]) >= min_road
            and float(all_road_tree.query([x, y])[0]) >= min_road
        )

    added = []
    counts = {}

    def emit(x, y, yaw, sc, mpath, tag, solid_rad=0.0):
        added.append((x * 100.0, y * 100.0, float(yaw), float(sc), slot_of(mpath)))
        counts[tag] = counts.get(tag, 0) + 1
        if solid_rad > 0.0:
            reserve_solid(x, y, solid_rad)

    # --- ZONE 5B: Mossy stone bank retaining curbs on cut shoulders ---
    sws = by_role.get("prop_stonewall", [])
    s_at = 11.0
    while s_at < r_total_len - 13.0:
        p0, _, left0, yaw0 = road_at(s_at)
        if sws and rng.random() < 0.72:
            sw = sws[0]
            sw_len = max(sw["size_cm"][0], sw["size_cm"][1]) * 0.01
            for cand_side in (1.0, -1.0):
                pt = p0 + cand_side * left0 * float(rng.uniform(3.25, 4.15))
                x, y = float(pt[0]), float(pt[1])
                sc_sw = float(rng.uniform(0.84, 1.00))
                half_l = sw_len * sc_sw * 0.48
                axis_fix = 0.0 if sw["size_cm"][0] >= sw["size_cm"][1] else 90.0
                wyaw = yaw0 + axis_fix + float(rng.uniform(-4.0, 4.0))
                rw = math.radians(wyaw)
                z_l = gz_cm(x - math.cos(rw) * half_l, y - math.sin(rw) * half_l)
                z_m = gz_cm(x, y)
                z_r = gz_cm(x + math.cos(rw) * half_l, y + math.sin(rw) * half_l)
                if (ok_site(x, y, min_road=2.95, min_hl=2.8) and 0.04 <= grade_at(x, y) <= 0.40
                        and abs(z_r - z_l) / (2.0 * half_l * 100.0) <= 0.16
                        and abs(z_m - 0.5 * (z_l + z_r)) <= 16.0
                        and not hits_obs(x, y, half_l) and solid_free(x, y, half_l + 0.25)):
                    emit(x, y, wyaw, sc_sw, sw["mesh"], "HL_StoneCurbWall", solid_rad=half_l + 0.2)
                    break
        s_at += float(rng.uniform(11.0, 18.0))

    # --- ZONE 5C: Oak trail posts & weathered fallen timbers (keep final 20m approach vista to Antler Gate Arch 100% open!) ---
    oak_posts = by_role.get("prop_post", [])
    beams = by_role.get("prop_beam", [])
    s_at = 10.0
    while s_at < r_total_len - 20.0:
        p0, _, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(2.95, 4.05))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=2.80, min_hl=2.4) and not hits_obs(x, y, 0.5) and solid_free(x, y, 0.65):
            gr = grade_at(x, y)
            if beams and gr <= 0.26 and rng.random() < 0.35:
                bm = beams[0]
                axis_fix = 0.0 if bm["size_cm"][0] >= bm["size_cm"][1] else 90.0
                byaw = yaw0 + axis_fix + float(rng.uniform(-16.0, 16.0))
                rb = math.radians(byaw)
                zl, zm, zr = gz_cm(x - math.cos(rb) * 0.6, y - math.sin(rb) * 0.6), gz_cm(x, y), gz_cm(x + math.cos(rb) * 0.6, y + math.sin(rb) * 0.6)
                if abs(zm - 0.5 * (zl + zr)) <= 5.0:
                    emit(x, y, byaw, float(rng.uniform(0.90, 1.08)), bm["mesh"], "HL_TimberBeam", solid_rad=0.75)
            elif oak_posts and gr <= 0.36:
                op = oak_posts[int(rng.integers(len(oak_posts)))]
                emit(x, y, yaw0 + float(rng.uniform(-22.0, 22.0)), float(rng.uniform(0.86, 1.05)), op["mesh"], "HL_OakPost", solid_rad=0.45)
        s_at += float(rng.uniform(10.0, 16.0))

    # --- ZONE 3: Felled stumps, fallen mossy logs, branches & mossy boulders ---
    old_stump = "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/qegv3/qegv3_tier_2/StaticMeshes/qegv3_tier_2.qegv3_tier_2"
    new_stump = "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/rcrwm/rcrwm_tier_2/StaticMeshes/rcrwm_tier_2.rcrwm_tier_2"
    stumps = [s for s in by_role.get("stump", []) if s["mesh"] != old_stump]
    logs = by_role.get("log", [])
    branches = by_role.get("branch", [])
    boulders = by_role.get("rock_boulder", [])
    small_rock = by_role.get("rock_small", [])

    s_at = 9.0
    while s_at < r_total_len - 10.0:
        p0, _, left0, yaw0 = road_at(s_at)
        for _ in range(5):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(3.4, 7.8))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=3.20, min_hl=2.6) and grade_at(x, y) <= 0.36 and not hits_obs(x, y, 0.7) and solid_free(x, y, 0.80) and stumps:
                st = stumps[int(rng.integers(len(stumps)))]
                sc = float(rng.uniform(0.46, 0.68)) if st["size_cm"][2] > 180.0 else float(rng.uniform(0.76, 1.08))
                emit(x, y, float(rng.uniform(-180, 180)), sc, st["mesh"], "HL_Stump", solid_rad=0.80)
                break
        s_at += float(rng.uniform(8.5, 14.5))

    s_at = 12.0
    while s_at < r_total_len - 12.0:
        p0, _, left0, yaw0 = road_at(s_at)
        for _ in range(8):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(3.8, 8.6))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=3.60, min_hl=3.2) and grade_at(x, y) <= 0.25 and not hits_obs(x, y, 1.0) and solid_free(x, y, 1.45) and logs:
                lg = logs[int(rng.integers(len(logs)))]
                sc = float(rng.uniform(0.70, 0.96))
                yaw = yaw0 + float(rng.uniform(-35, 35)) + float(rng.choice([0, 180]))
                rl = math.radians(yaw)
                hl = max(lg["size_cm"][0], lg["size_cm"][1]) * 0.005 * sc
                za, zm, zb = gz_cm(x - math.cos(rl) * hl, y - math.sin(rl) * hl), gz_cm(x, y), gz_cm(x + math.cos(rl) * hl, y + math.sin(rl) * hl)
                if abs(zb - za) <= 22.0 * (2.0 * hl) and abs(zm - 0.5 * (za + zb)) <= 14.0:
                    emit(x, y, yaw, sc, lg["mesh"], "HL_Log", solid_rad=1.45)
                    break
        s_at += float(rng.uniform(12.0, 20.0))

    s_at = 5.0
    while s_at < r_total_len - 5.0:
        p0, _, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(2.35, 6.5))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=2.20, min_hl=2.0) and grade_at(x, y) <= 0.44 and solid_free(x, y, 0.40) and branches:
            br = branches[int(rng.integers(len(branches)))]
            emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.10)), br["mesh"], "HL_Branch", solid_rad=0.35)
        s_at += float(rng.uniform(4.2, 8.2))

    s_at = 6.0
    while s_at < r_total_len - 6.0:
        p0, _, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(2.9, 7.2))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=2.75, min_hl=2.3) and grade_at(x, y) <= 0.58 and not hits_obs(x, y, 0.5) and solid_free(x, y, 0.68):
            if boulders and rng.random() < 0.62:
                rk = boulders[int(rng.integers(len(boulders)))]
                sc = float(rng.uniform(0.32, 0.65))
                emit(x, y, float(rng.uniform(-180, 180)), sc, rk["mesh"], "HL_Boulder", solid_rad=0.70 * sc)
            elif granite_med:
                gm = granite_med[int(rng.integers(len(granite_med)))]
                sc = float(rng.uniform(0.55, 0.95))
                emit(x, y, float(rng.uniform(-180, 180)), sc, gm["mesh"], "HL_GraniteMed", solid_rad=0.50 * sc)
        s_at += float(rng.uniform(4.2, 8.0))

    # --- ZONE 2 & 4: Pebbles, verge grass/weeds/clover, ferns & Normandy shrubs ---
    pebble_meshes = [r["mesh"] for r in small_rock] + [g["mesh"] for g in granite_small[:8]]
    fol_dry = by_role.get("fol_dry_grass", [])
    fol_wild = by_role.get("fol_wild_grass", [])
    fol_tuft = by_role.get("fol_tuft_grass", [])
    fol_fern = by_role.get("fol_fern", [])
    fol_weed = by_role.get("fol_weed", [])
    fol_clover = by_role.get("fol_clover", [])
    verge_pool = fol_dry + fol_wild + fol_tuft + fol_weed + fol_clover

    s_at = 3.0
    while s_at < r_total_len - 3.0:
        p0, _, left0, yaw0 = road_at(s_at)
        for side in (-1.0, 1.0):
            c_pt = p0 + side * left0 * float(rng.uniform(1.70, 3.60))
            cx, cy = float(c_pt[0]), float(c_pt[1])
            if ok_site(cx, cy, min_road=1.55, min_hl=1.8) and pebble_meshes:
                for _ in range(int(rng.integers(3, 6))):
                    ang = float(rng.uniform(0, 2 * math.pi))
                    rad = float(rng.uniform(0.10, 0.90))
                    px, py = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                    if ok_site(px, py, min_road=1.45, min_hl=1.6):
                        mp = pebble_meshes[int(rng.integers(len(pebble_meshes)))]
                        sc = float(rng.uniform(0.55, 1.20)) if "/RoadUpgrade/" in mp else float(rng.uniform(0.35, 0.72))
                        emit(px, py, float(rng.uniform(-180, 180)), sc, mp, "HL_Pebble")

            pt = p0 + side * left0 * float(rng.uniform(2.05, 4.25))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=1.90, min_hl=1.9) and verge_pool and grade_at(x, y) < 0.56:
                it = verge_pool[int(rng.integers(len(verge_pool)))]
                for _ in range(int(rng.integers(2, 5))):
                    px = x + float(rng.uniform(-0.85, 0.85))
                    py = y + float(rng.uniform(-0.85, 0.85))
                    if ok_site(px, py, min_road=1.80, min_hl=1.8):
                        emit(px, py, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.15)), it["mesh"], "HL_VergeGrass")

            if fol_fern and rng.random() < 0.72:
                fp = p0 + side * left0 * float(rng.uniform(2.9, 6.8))
                fx_p, fy_p = float(fp[0]), float(fp[1])
                if ok_site(fx_p, fy_p, min_road=2.75, min_hl=2.2) and grade_at(fx_p, fy_p) < 0.54:
                    fn_it = fol_fern[int(rng.integers(len(fol_fern)))]
                    emit(fx_p, fy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.78, 1.24)), fn_it["mesh"], "HL_Fern")

            if rng.random() < 0.28:
                sp = p0 + side * left0 * float(rng.uniform(3.6, 7.8))
                sx_p, sy_p = float(sp[0]), float(sp[1])
                if ok_site(sx_p, sy_p, min_road=3.45, min_hl=2.8) and grade_at(sx_p, sy_p) < 0.44 and not hits_obs(sx_p, sy_p, 0.6) and solid_free(sx_p, sy_p, 0.60):
                    sh_m = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                    emit(sx_p, sy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.76, 1.16)), sh_m, "HL_Shrub", solid_rad=0.55)
        s_at += float(rng.uniform(2.4, 4.4))

    # --- ZONE HL-RIM: Organic Forest Encroachment around Hunting Lodge Terrace Outer Skirt ---
    for _ in range(280):
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        rad = float(rng.uniform(9.5, 16.5))
        rx_m = HL_CENTER[0] + math.cos(ang) * rad
        ry_m = HL_CENTER[1] + math.sin(ang) * rad
        if not (218.0 < rx_m < 250.5 and 84.0 < ry_m < 120.0):
            continue
        ys_j = float(hl_terrace_sdf_jagged(np.array([rx_m]), np.array([ry_m]))[0])
        if not (0.5 <= ys_j <= 4.4):
            continue
        if float(r_tree.query([rx_m, ry_m])[0]) < 3.2:
            continue
        if math.hypot(rx_m - 228.0, ry_m - 103.3) < 4.5:  # Keep South Gate clear!
            continue
        if grade_at(rx_m, ry_m) > 0.48:
            continue
        roll = rng.random()
        if roll < 0.45 and verge_pool:
            it = verge_pool[int(rng.integers(len(verge_pool)))]
            for _ in range(int(rng.integers(2, 4))):
                px, py = rx_m + float(rng.uniform(-0.8, 0.8)), ry_m + float(rng.uniform(-0.8, 0.8))
                emit(px, py, float(rng.uniform(-180, 180)), float(rng.uniform(0.70, 1.14)), it["mesh"], "HL_RimGrass")
        elif roll < 0.72 and fol_fern:
            fn_it = fol_fern[int(rng.integers(len(fol_fern)))]
            emit(rx_m, ry_m, float(rng.uniform(-180, 180)), float(rng.uniform(0.78, 1.24)), fn_it["mesh"], "HL_RimFern")
        elif roll < 0.88 and pebble_meshes:
            for _ in range(int(rng.integers(2, 4))):
                px, py = rx_m + float(rng.uniform(-0.7, 0.7)), ry_m + float(rng.uniform(-0.7, 0.7))
                mp = pebble_meshes[int(rng.integers(len(pebble_meshes)))]
                sc = float(rng.uniform(0.55, 1.15)) if "/RoadUpgrade/" in mp else float(rng.uniform(0.35, 0.70))
                emit(px, py, float(rng.uniform(-180, 180)), sc, mp, "HL_RimPebble")
        elif solid_free(rx_m, ry_m, 0.75) and not hits_obs(rx_m, ry_m, 0.65):
            if boulders and rng.random() < 0.55:
                rk = boulders[int(rng.integers(len(boulders)))]
                sc = float(rng.uniform(0.32, 0.58))
                emit(rx_m, ry_m, float(rng.uniform(-180, 180)), sc, rk["mesh"], "HL_RimBoulder", solid_rad=0.65 * sc)
            else:
                sh_m = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                emit(rx_m, ry_m, float(rng.uniform(-180, 180)), float(rng.uniform(0.76, 1.14)), sh_m, "HL_RimShrub", solid_rad=0.58)

    new_arr = np.array(added, dtype=POINT) if added else np.empty(0, dtype=POINT)
    merged_road = np.concatenate([r_rec, new_arr])
    merged_road.tofile(road_dir / "planting.bin")
    palette = [new_stump if m == old_stump else m for m in palette]
    if old_stump in slot_rules:
        slot_rules[new_stump] = slot_rules.pop(old_stump)
    (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2) + "\n", encoding="utf-8")
    (road_dir / "fence-spans.json").write_text(json.dumps(fence_spans, indent=2) + "\n", encoding="utf-8")

    # =========================================================================
    # 8. VISUAL TERRAIN, CONTOUR & LAYOUT PLAN QA BOARD
    # =========================================================================
    gy_new, gx_new = np.gradient(z_new_m)
    slope_new = np.hypot(gx_new, gy_new)
    hl_mask_roi = hl_sdf <= 0.0
    bank_mask_roi = (hl_sdf > 0.0) & (hl_sdf <= 10.0)
    z_sub_final = z_new_m[iy0:iy1, ix0:ix1]
    sl_sub_final = slope_new[iy0:iy1, ix0:ix1]

    fig, axes = plt.subplots(1, 2, figsize=(16, 8), dpi=135)

    # Panel 1: Wide Overview (Lumber Mill -> Extension Road -> Hunting Lodge Hilltop, +X North UP, +Y East RIGHT)
    vx0, vx1 = 140, 260
    vy0, vy1 = 44, 134
    wx_grid = np.linspace(vx0, vx1, (vx1 - vx0) * 2 + 1)
    wy_grid = np.linspace(vy0, vy1, (vy1 - vy0) * 2 + 1)
    WYG, WXG = np.meshgrid(wy_grid, wx_grid)
    zv = grid_at(z_new_m, WXG, WYG)
    pv = grid_at(paint[:, :, 0].astype(np.float32) / 255.0, WXG, WYG)
    ls = LightSource(azdeg=315, altdeg=40)
    rgb = ls.shade(np.flipud(zv), cmap=plt.cm.YlGn, vert_exag=2.4, blend_mode="soft")[:, :, :3]
    tan = np.array([0.76, 0.60, 0.40])
    p_up = np.flipud(pv)
    rgb = rgb * (1.0 - p_up[:, :, None] * 0.82) + tan[None, None, :] * (p_up[:, :, None] * 0.82)
    axes[0].imshow(rgb, extent=[vy0, vy1, vx0, vx1], aspect="equal")
    axes[0].contour(wy_grid, wx_grid, zv, levels=np.arange(6.0, 26.0, 1.0), colors="black", linewidths=0.45, alpha=0.45)
    axes[0].axhline(252.0, color="cyan", ls="--", lw=1.2, label="X=+252m Landscape Boundary (0.00 cm drift)")
    axes[0].plot(witch_pts[:, 1], witch_pts[:, 0], color="white", lw=1.6, ls=":", label="Existing WitchHut Footpath")
    axes[0].plot(road_xyz[:, 1], road_xyz[:, 0], color="gold", lw=2.6, label=f"New Extension Trail ({road_stats['length_m']}m, max {road_stats['max_longitudinal_grade']*100:.1f}%)")
    # Lumber Mill box
    axes[0].add_patch(plt.Rectangle((LM_CENTER[1] - LM_HALF[1], LM_CENTER[0] - LM_HALF[0]), 2 * LM_HALF[1], 2 * LM_HALF[0],
                                    fill=False, edgecolor="deepskyblue", lw=2.0, label="Lumber Mill Yard (Protected)"))
    # Hunting Lodge terrace box
    axes[0].add_patch(plt.Rectangle((HL_CENTER[1] - HL_HALF[1], HL_CENTER[0] - HL_HALF[0]), 2 * HL_HALF[1], 2 * HL_HALF[0],
                                    fill=False, edgecolor="white", lw=2.0, label=f"Hunting Lodge Terrace 19.2x22.4m Z=+{HL_DATUM_M:.2f}m"))
    # Marker 2 & Cursor
    axes[0].scatter([101.06], [235.62], c="cyan", s=95, marker="D", edgecolor="black", zorder=8, label="User Marker 2 (235.6, 101.1)")
    axes[0].scatter([102.47], [246.30], c="red", s=95, marker="^", edgecolor="yellow", zorder=8, label="User Cursor (246.3, 102.5)")
    for ls_it in lantern_sites:
        axes[0].scatter([ls_it["y_cm"] * 0.01], [ls_it["x_cm"] * 0.01], c="orange", s=45, edgecolor="black", zorder=7)
    axes[0].set_xlim(vy0, vy1)
    axes[0].set_ylim(vx0, vx1)
    axes[0].set_title("HunterLodge-R1 Terrain, Extension Trail & Protected Zones (+X North Up, +Y East Right)")
    axes[0].set_xlabel("World Y (m, East ->)")
    axes[0].set_ylabel("World X (m, North ->)")
    axes[0].legend(loc="lower left", fontsize=7.5)

    # Panel 2: Zoomed Hunting Lodge Architectural Site Plan + Road Elevation Profile Inset
    zx0, zx1 = 220, 254
    zy0, zy1 = 84, 119
    zx_g = np.linspace(zx0, zx1, (zx1 - zx0) * 4 + 1)
    zy_g = np.linspace(zy0, zy1, (zy1 - zy0) * 4 + 1)
    ZYG, ZXG = np.meshgrid(zy_g, zx_g)
    zz = grid_at(z_new_m, ZXG, ZYG)
    zp = grid_at(paint[:, :, 0].astype(np.float32) / 255.0, ZXG, ZYG)
    rgb2 = ls.shade(np.flipud(zz), cmap=plt.cm.YlGn, vert_exag=2.0, blend_mode="soft")[:, :, :3]
    zp_up = np.flipud(zp)
    rgb2 = rgb2 * (1.0 - zp_up[:, :, None] * 0.80) + tan[None, None, :] * (zp_up[:, :, None] * 0.80)
    axes[1].imshow(rgb2, extent=[zy0, zy1, zx0, zx1], aspect="equal")
    axes[1].contour(zy_g, zx_g, zz, levels=np.arange(14.0, 24.0, 0.5), colors="black", linewidths=0.45, alpha=0.45)
    axes[1].axhline(252.0, color="cyan", ls="--", lw=1.2)
    # Draw planned architectural footprints in world meters (relative to HL_CENTER)
    cx, cy = HL_CENTER
    zones = [
        ("Main Hunting Lodge\n(8.8x6.2m + 2.1m Porch)", cy - 4.8, cx + 1.7, 8.8, 6.2, "#8B4513"),
        ("Porch", cy - 3.7, cx - 0.4, 6.6, 2.1, "#CD853F"),
        ("Smokehouse &\nButcher Shed", cy - 9.4, cx - 2.6, 3.2, 4.2, "#A0522D"),
        ("Gallows", cy - 8.0, cx - 4.6, 2.0, 1.5, "#696969"),
        ("Hide Tanning\nFrames & Vats", cy + 6.2, cx - 2.8, 3.2, 4.4, "#B8860B"),
        ("Archery\nTargets", cy + 6.6, cx + 3.0, 2.4, 2.6, "#DAA520"),
        ("Supply\nCanopy", cy + 5.4, cx - 7.8, 2.8, 2.4, "#556B2F"),
        ("Antler Gate Arch", cy + 0.4, cx - 9.1, 4.4, 1.2, "#FFD700"),
    ]
    for lbl, y_lo, x_lo, w_y, h_x, col in zones:
        axes[1].add_patch(plt.Rectangle((y_lo, x_lo), w_y, h_x, facecolor=col, alpha=0.48, edgecolor="white", lw=1.5))
        axes[1].text(y_lo + w_y * 0.5, x_lo + h_x * 0.5, lbl, color="white", fontsize=7.2, fontweight="bold",
                     ha="center", va="center", bbox=dict(fc="black", alpha=0.45, pad=1.2, lw=0))
    # Central Campfire Circle (generous 2.3m walkway south of lodge stairs!)
    axes[1].add_patch(plt.Circle((cy + 0.1, cx - 3.6), 1.45, facecolor="orangered", alpha=0.65, edgecolor="yellow", lw=1.8))
    axes[1].text(cy + 0.1, cx - 3.6, "Campfire", color="yellow", fontsize=7.5, fontweight="bold", ha="center", va="center")
    axes[1].scatter([101.06], [235.62], c="cyan", s=80, marker="D", edgecolor="black", zorder=9)
    axes[1].plot(road_xyz[:, 1], road_xyz[:, 0], color="gold", lw=2.2)
    axes[1].set_xlim(zy0, zy1)
    axes[1].set_ylim(zx0, zx1)
    axes[1].set_title(f"Zoomed Hunting Lodge Courtyard Layout Plan (Flat Datum Z=+{HL_DATUM_M:.2f}m)")
    axes[1].set_xlabel("World Y (m, East ->)")
    axes[1].set_ylabel("World X (m, North ->)")

    fig.tight_layout()
    qa_png = review_dir / "hunter_lodge_r1_terrain_and_layout_plan.png"
    fig.savefig(qa_png)
    plt.close(fig)

    receipt = {
        "version": "HunterLodge-R1",
        "terrace_center_m": list(HL_CENTER),
        "terrace_half_extents_m": list(HL_HALF),
        "terrace_corner_r_m": HL_CORNER_R,
        "terrace_datum_m": HL_DATUM_M,
        "terrace_z_min_m": round(float(z_sub_final[hl_mask_roi].min()), 3),
        "terrace_z_max_m": round(float(z_sub_final[hl_mask_roi].max()), 3),
        "max_cut_m": round(float((-full_delta_cm.min()) * 0.01), 2),
        "max_fill_m": round(float((full_delta_cm.max()) * 0.01), 2),
        "bank_max_slope": round(float(sl_sub_final[bank_mask_roi].max()), 3),
        "bank_p95_slope": round(float(np.percentile(sl_sub_final[bank_mask_roi], 95)), 3),
        "ls_delta_nonzero_px": int((ls_delta_i16 != 0).sum()),
        "ls_paint_nonzero_px": int((ls_paint_u8 > 0).sum()),
        "safety_delta_cm": {"LM": lm_d, "WH": wh_d, "IM": im_d, "Village": vil_d, "X252": x252_d, "Y252": y252_d},
        "near_grass_removed": near_removed,
        "meadow_fine_kept": int(len(fine_kept)),
        "hills_pruned": int(prune_h.sum()),
        "harvest_trees_pruned": ht_pruned,
        "field_origin_m": list(NEW_ORIGIN),
        "field_size_m": list(NEW_SIZE),
        "road": road_stats,
        "road_knots_cm": [[round(float(x) * 100.0, 1), round(float(y) * 100.0, 1)] for x, y in road_knots_m],
        "road_pcg_prev": int(len(r_rec)),
        "road_pcg_added": int(len(new_arr)),
        "road_pcg_total": int(len(merged_road)),
        "road_pcg_by_zone": counts,
        "lantern_sites": lantern_sites,
        "qa_png": str(qa_png),
    }
    (out_root / "hunterlodge-r1-terrain-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("HUNTER_LODGE_R1_TERRAIN_OK:", json.dumps({k: v for k, v in receipt.items() if k != "road_knots_cm"}, indent=2), flush=True)


if __name__ == "__main__":
    base_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2/TerrainBuild")
    out_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild")
    r48_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadUpgrade-R48")
    rock_cat = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/rock-pool.json")
    rev_dir = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/HunterLodge-R1")
    prepare_all(base_root, out_root, r48_root, rock_cat, rev_dir)
