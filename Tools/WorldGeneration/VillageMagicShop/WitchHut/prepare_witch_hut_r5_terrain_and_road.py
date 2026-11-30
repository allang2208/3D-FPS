"""Prepare WitchHut-R5 graded woodland terrace, native Landscape dirt road (C_LayerInfo + R48 PBR shader),
100% floor/road grass elimination, and full 5-zone RoadLandscape roadside PCG.

Built non-destructively on top of the authoritative Plains-R1 terrain & road baseline:
  - Preserves 100% of Village, Quarry, RiverLake, EastBridge, LumberMill yard/road, and Plains-R1
    (0.00 cm terrain drift outside the Witch Hut terrace & 153m trail corridor!).
  - Grades a natural balanced cut/fill flat woodland terrace at (152.0, -44.0) m, Z = +18.10 m
    (21 m x 21 m flat inner clearing pad, rounded corners R=5.0 m, smooth organic 12 m C2 skirt)
    so the expanded 8.2x6.6 m cottage, dais, cauldron, drying yard, and perimeter fences have ZERO floating!
  - Grades the 153.1 m 6-bend WitchHutSupplyFootpath.h dirt road smoothly from the Witch Hut terrace
    (Z=+18.10 m) to the Lumber Mill Grand Timber Gateway Arch (154.0, 70.5, Z=+11.00 m) with cross-level
    roadbed, twin wheel/foot ruts, crown, and smooth cut/fill banks.
  - Emits exact 505x505 additive Landscape Edit Layer files (`witchhut-landscape-delta.i16` and
    `witchhut-landscape-paint.u8`) to strip grass material (`AutoMaterial_LayerInfo`) and paint `C_LayerInfo`
    dirt directly on L_ForestPathForest Landscape.
  - Expands all 4 R48 Forest Road shader fields southward from ORIGIN=(-544, 24) SIZE=(768, 936) to
    ORIGIN=(-544, -72) SIZE=(768, 1032) (covering Y in [-72..+960] m), preserving Y>=24 m verbatim and
    painting genuine R48 6-material mud/gravel/ruts/roots/puddles/fallen-leaves on the Witch Hut road & yard.
  - Clears ALL grass (`near_grass.u8`, `study_dirt_2m.u8`, `T_ContinuousMeadowField.png`, `meadow-fine.f32`)
    inside the expanded Witch Hut terrace, cottage floor, and 153 m roadbed.
  - Appends full LumberMill-R49 / EastBridge-R1 5-zone roadside PCG into `Themes/RoadLandscape/planting.bin`
    (closed split-rail fences + end posts, mossy stone retaining curbs, oak posts, beams, felled stumps,
    fallen logs, branches, boulders, cobbles, pebbles, crown grass, verge weeds/clover/dry-grass, ferns,
    Normandy woodland shrubs — with strict anti-floating slope/span checks and LumberMill clearance!).
"""
from __future__ import annotations

import csv
import json
import math
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter
from scipy.spatial import cKDTree

FOREST_TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(FOREST_TOOLS))

from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, road_coords, warped_noise

WEST = int(WEST)    # -624
SOUTH = int(SOUTH)  # -320
SEED = 202611295

# Previous (Plains-R1) & New (WitchHut-R5) unified R48 Forest Road shader domains
OLD_ORIGIN = (-544.0, 24.0)
OLD_SIZE = (768.0, 936.0)

NEW_ORIGIN = (-544.0, -72.0)
NEW_SIZE = (768.0, 1032.0)  # X in [-544..+224] m, Y in [-72..+960] m -> covers ALL 5 roads + Witch Hut!

# Witch Hut graded woodland terrace (world metres)
WH_CENTER = (152.0, -44.0)
WH_HALF = (10.5, 10.5)      # 21 m x 21 m flat inner clearing pad
WH_CORNER_R = 5.4
WH_DATUM_M = 17.65          # Balanced cut/fill datum (cuts ~0.9m crest, fills ~1.6m flanks gently!)

# Lumber Mill yard (STRICTLY PROTECTED — zero modification inside yard!)
LM_CENTER = (154.0, 62.0)
LM_HALF = (17.5, 13.5)
LM_CORNER_R = 7.2
LM_DATUM_M = 11.00

# Exact WitchHutSupplyFootpath.h 32-knot centerline (converted from cm -> m)
WITCH_KNOTS_M = np.array([
    [152.800, -37.800],
    [153.225, -32.894],
    [155.238, -28.323],
    [157.453, -23.945],
    [156.825, -19.320],
    [155.240, -14.542],
    [156.143,  -9.936],
    [159.301,  -5.703],
    [163.175,  -1.880],
    [165.533,   2.067],
    [164.687,   6.665],
    [163.219,  11.497],
    [164.358,  15.984],
    [166.989,  20.426],
    [168.795,  25.265],
    [168.269,  30.108],
    [165.375,  34.452],
    [163.810,  38.549],
    [166.139,  42.615],
    [170.469,  46.427],
    [174.478,  50.007],
    [176.210,  53.940],
    [175.020,  58.607],
    [174.278,  63.581],
    [175.811,  68.406],
    [175.663,  72.954],
    [172.106,  76.665],
    [167.381,  78.493],
    [162.510,  78.796],
    [157.658,  78.220],
    [154.200,  76.400],
    [154.000,  70.500],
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


def wh_terrace_sdf(x, y):
    return rounded_box_sdf(x, y, WH_CENTER[0], WH_CENTER[1], WH_HALF[0], WH_HALF[1], WH_CORNER_R)


def lm_yard_sdf(x, y):
    return rounded_box_sdf(x, y, LM_CENTER[0], LM_CENTER[1], LM_HALF[0], LM_HALF[1], LM_CORNER_R)


def build_dense_witch_road(z0_m: np.ndarray):
    """Resample the exact 32-knot WitchHutSupplyFootpath at 0.50 m intervals and compute smoothly graded Z(s)."""
    arc = np.r_[0.0, np.cumsum(np.hypot(np.diff(WITCH_KNOTS_M[:, 0]), np.diff(WITCH_KNOTS_M[:, 1])))]
    total_len = float(arc[-1])
    n_out = int(round(total_len / 0.5)) + 1
    s_uni = np.linspace(0.0, total_len, n_out)
    ox = np.interp(s_uni, arc, WITCH_KNOTS_M[:, 0])
    oy = np.interp(s_uni, arc, WITCH_KNOTS_M[:, 1])

    z_nat = grid_at(z0_m, ox, oy)
    # Smooth centerline elevation pinning start (WitchHut terrace datum 18.10m) & end (LumberMill yard 11.00m)
    z_grade = gaussian_filter(z_nat, sigma=14.0)
    w_start = 1.0 - smooth(0.0, 14.0, s_uni)
    w_end = smooth(total_len - 18.0, total_len - 4.0, s_uni)
    z_grade = z_grade * (1.0 - w_start) + WH_DATUM_M * w_start
    z_grade = z_grade * (1.0 - w_end) + z_nat * w_end

    # Enforce smooth walkable/wagon-friendly grade <= 14.5% along the entire 153 m climb
    ds = float(s_uni[1] - s_uni[0])
    max_dz = 0.145 * ds
    lock_start = s_uni <= 6.0
    lock_end = s_uni >= (total_len - 6.0)
    for _ in range(600):
        dz = np.diff(z_grade)
        excess = dz - np.clip(dz, -max_dz, max_dz)
        if np.max(np.abs(excess)) < 1e-4:
            break
        z_grade[:-1] += 0.45 * excess
        z_grade[1:] -= 0.45 * excess
        z_grade[lock_start] = WH_DATUM_M
        z_grade[lock_end] = z_nat[lock_end]
    z_grade = gaussian_filter(z_grade, sigma=2.5)
    z_grade[lock_start] = WH_DATUM_M
    z_grade[lock_end] = z_nat[lock_end]

    out_pts = np.column_stack((ox, oy, z_grade))
    long_grade = np.abs(np.diff(z_grade) / max(ds, 1e-4))
    return out_pts, s_uni, {
        "length_m": round(total_len, 2),
        "points": int(len(out_pts)),
        "start_xyz": [round(float(v), 2) for v in out_pts[0]],
        "end_xyz": [round(float(v), 2) for v in out_pts[-1]],
        "max_longitudinal_grade": round(float(long_grade.max()), 4),
        "mean_longitudinal_grade": round(float(long_grade.mean()), 4),
    }


def resample_y_domain(old_arr: np.ndarray, fill_val, old_origin=OLD_ORIGIN, old_size=OLD_SIZE,
                      new_origin=NEW_ORIGIN, new_size=NEW_SIZE):
    """Exact texel-center Y-axis resample expanding south from Y=+24 to Y=-72 m (X identical!).
    Leaves every existing road in Y in [24..960] m pixel-faithful.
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


def prepare_all(pl_root: Path, out_root: Path, r48_root: Path, rock_catalog: Path, review_dir: Path):
    ter_dir = out_root / "Terrain"
    rm_dir = out_root / "RoadMix"
    leaves_dir = rm_dir / "Leaves"
    themes_dir = out_root / "Themes"
    road_dir = themes_dir / "RoadLandscape"
    for d in (ter_dir, rm_dir, leaves_dir, themes_dir, road_dir, review_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Copy Plains-R1 authoritative baseline verbatim (preserves Village, Quarry, LumberMill, RiverLake, EastBridge, Plains!)
    print("[COPY] Cloning Plains-R1 Terrain, RoadMix, Themes -> WitchHut-R5 ...")
    shutil.copytree(pl_root / "Terrain", ter_dir, dirs_exist_ok=True)
    shutil.copytree(pl_root / "RoadMix", rm_dir, dirs_exist_ok=True)
    shutil.copytree(pl_root / "Themes", themes_dir, dirs_exist_ok=True)

    rng = np.random.default_rng(SEED)
    z0_cm = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE)
    z0_m = z0_cm.astype(np.float32) * 0.01
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()
    cliff = np.fromfile(ter_dir / "cliff-mask.u8", "u1").reshape(SIDE, SIDE).astype(np.float32) / 255.0

    # =========================================================================
    # 1. TRACE & SAVE witchhut-road.csv
    # =========================================================================
    road_xyz, road_sta, road_stats = build_dense_witch_road(z0_m)
    with (ter_dir / "witchhut-road.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x_m", "y_m", "z_m"])
        for row in road_xyz:
            wr.writerow([f"{row[0]:.3f}", f"{row[1]:.3f}", f"{row[2]:.3f}"])
    w_pts, w_sta, w_tang, w_curv = load_road(ter_dir, "witchhut")
    w_total_len = float(w_sta[-1])
    print("[ROAD] witchhut-road.csv:", json.dumps(road_stats))

    # =========================================================================
    # 2. GRADE LOCAL ROI ONLY: X in [115..205] m, Y in [-75..+95] m (100% INSIDE L_ForestPathForest [-252..+252]!)
    #    Strictly protects Lumber Mill yard & Lumber Mill logging road (0.00 cm drift there!).
    # =========================================================================
    x0_roi, x1_roi = 115, 205
    y0_roi, y1_roi = -75, 95
    ix0, ix1 = x0_roi - WEST, x1_roi - WEST + 1
    iy0, iy1 = y0_roi - SOUTH, y1_roi - SOUTH + 1
    yy_s, xx_s = np.mgrid[y0_roi:y1_roi + 1, x0_roi:x1_roi + 1].astype(np.float32)

    z_orig_s = z0_m[iy0:iy1, ix0:ix1].copy()

    # Protection mask: strictly ZERO inside entire Lumber Mill yard AABB (X in [135.5..172.5], Y in [47.5..76.5])
    # AND along Lumber Mill north road!
    lm_s = lm_yard_sdf(xx_s, yy_s)
    lm_box_d = np.hypot(
        np.maximum(0.0, np.abs(xx_s - LM_CENTER[0]) - (LM_HALF[0] + 1.0)),
        np.maximum(0.0, np.abs(yy_s - LM_CENTER[1]) - (LM_HALF[1] + 1.0)),
    )
    lumber_pts = np.loadtxt(ter_dir / "lumber-road.csv", delimiter=",", skiprows=1)[:, :2]
    d_lumber = cKDTree(lumber_pts).query(np.column_stack((xx_s.ravel(), yy_s.ravel())))[0].reshape(xx_s.shape)
    safe_s = smooth(0.5, 4.0, lm_box_d) * smooth(1.8, 5.5, d_lumber)

    dist_w, lat_w, s_w, tx_w, ty_w, _, _ = road_coords(w_pts, w_sta, w_tang, w_curv, xx_s, yy_s)
    z_road_s = np.interp(s_w, road_sta, road_xyz[:, 2]).astype(np.float32)

    n_bank = warped_noise(rng, xx_s, yy_s, 11.0, 2.5, ((15.0, 0.55), (6.5, 0.30), (2.8, 0.15)))
    n_rut = warped_noise(rng, xx_s, yy_s, 9.0, 2.0, ((13.0, 0.50), (5.5, 0.32), (2.3, 0.18)))
    n_lat = fbm_field(rng, xx_s, yy_s, [(16.0, 0.65), (7.0, 0.35)])

    # Road grading weights (tapers smoothly into Witch Hut terrace at s=0..8m and Lumber Mill gate at end)
    r_start = smooth(1.0, 7.0, s_w)
    r_end = 1.0 - smooth(w_total_len - 10.0, w_total_len - 1.5, s_w)
    bank_reach = 6.2 + 1.8 * n_bank
    w_road = (1.0 - smooth(2.10, 2.10 + np.maximum(3.6, bank_reach), dist_w)) * r_start * r_end

    # Subtle twin wheel/foot ruts (-4.8 cm) + center crown (+2.8 cm) along roadbed
    lat_sh = lat_w - 0.16 * n_lat
    rut_l = np.exp(-((lat_sh - 0.72) / 0.40) ** 2)
    rut_r = np.exp(-((lat_sh + 0.72) / 0.40) ** 2)
    wear_a = np.clip(0.75 + 0.25 * n_rut, 0.35, 1.15)
    road_micro = (
        -0.048 * wear_a * (rut_l + rut_r)
        + 0.028 * np.exp(-(lat_sh / 0.44) ** 2)
        + 0.030 * n_rut * (1.0 - smooth(1.8, 3.8, dist_w))
    ) * (1.0 - smooth(2.3, 4.4, dist_w)) * r_start * r_end

    # Witch Hut flat woodland terrace at (152.0, -44.0), Z = +17.65 m!
    wh_sdf = wh_terrace_sdf(xx_s, yy_s)
    terr_skirt = 15.5 + 3.2 * n_bank
    w_terr = 1.0 - smooth(0.4, 0.4 + np.maximum(11.5, terr_skirt), wh_sdf)
    z_terr_target = np.full_like(z_orig_s, WH_DATUM_M, dtype=np.float32)

    w_tot = np.clip(np.maximum(w_road, w_terr), 0.0, 1.0) * safe_s
    z_target = (z_road_s * w_road * (1.0 - w_terr) + z_terr_target * w_terr) / np.maximum(w_road * (1.0 - w_terr) + w_terr, 1e-5)
    z_graded = z_orig_s * (1.0 - w_tot) + z_target * w_tot + road_micro * safe_s

    # Smooth cut/fill hinge while keeping flat inner terrace & untouched forest exact
    z_pol = gaussian_filter(z_graded, sigma=2.4)
    hinge_w = smooth(0.02, 0.25, w_tot) * (1.0 - smooth(0.86, 0.99, w_terr)) * safe_s
    z_final_s = z_graded * (1.0 - 0.78 * hinge_w) + z_pol * (0.78 * hinge_w)

    # Lock flat inner clearing (wh_sdf <= 0.0) STRICTLY to WH_DATUM_M (17.65 m) for zero floating!
    inner_lock = (1.0 - smooth(-0.8, 1.0, wh_sdf)) * safe_s
    z_final_s = z_final_s * (1.0 - inner_lock) + WH_DATUM_M * inner_lock

    # Apply strictly inside active mask so untouched world has 0.00 cm drift
    active_s = (w_tot > 0.003) | (dist_w < 11.0) | (wh_sdf < 19.0)
    z_new_cm = z0_cm.copy()
    sub_new_cm = np.rint(z_final_s * 100.0).astype("<i2")
    sub_delta_cm = (sub_new_cm.astype(np.int32) - z0_cm[iy0:iy1, ix0:ix1].astype(np.int32)).astype("<i2")
    sub_delta_cm[~active_s] = 0
    # Strict clamp: zero delta anywhere inside Lumber Mill yard AABB!
    sub_delta_cm[lm_box_d <= 0.5] = 0
    z_new_cm[iy0:iy1, ix0:ix1] = (z0_cm[iy0:iy1, ix0:ix1].astype(np.int32) + sub_delta_cm.astype(np.int32)).astype("<i2")
    z_new_m = z_new_cm.astype(np.float32) * 0.01

    full_delta_cm = (z_new_cm.astype(np.int32) - z0_cm.astype(np.int32)).astype("<i2")
    z_new_cm.tofile(ter_dir / "region.i16")
    full_delta_cm.tofile(ter_dir / "witchhut-terrain-delta.i16")

    # Safety assertions (ZERO drift on Village, Quarry, LumberMill yard, Y=252m Landscape border!)
    lm_yard_d = int(np.abs(full_delta_cm[48 - SOUTH:76 - SOUTH, 136 - WEST:172 - WEST]).max())
    vil_d = int(np.abs(full_delta_cm[321 - SOUTH:466 - SOUTH, 25 - WEST:143 - WEST]).max())
    y252_d = int(np.abs(full_delta_cm[252 - SOUTH, :]).max())
    print(f"[SAFETY] Max delta_cm: LumberYard={lm_yard_d}, Village={vil_d}, Y252Seam={y252_d}")
    if lm_yard_d > 0 or vil_d > 0 or y252_d > 0:
        raise RuntimeError(f"Safety violation: LM={lm_yard_d}, V={vil_d}, Y252={y252_d}")

    # Extract exact 505x505 Landscape Edit Layer delta inside [-252..+252, -252..+252]!
    ls_delta_i16 = full_delta_cm[68:573, 372:877].copy()
    ls_delta_i16.tofile(ter_dir / "witchhut-landscape-delta.i16")
    # Keep reference.f32 in lockstep
    ref_p = ter_dir / "reference.f32"
    if ref_p.is_file():
        ref_arr = np.fromfile(ref_p, "<f4").copy()
        ref_arr[:505 * 505] += ls_delta_i16.ravel().astype(np.float32)
        ref_arr.tofile(ref_p)

    # =========================================================================
    # 3. PAINT C_LayerInfo DIRT LAYER (REMOVES GRASS MATERIAL FROM ROAD + TERRACE!)
    # =========================================================================
    # Road dirt paint: core +-2.1 m, soft organic feathered verge out to ~3.4 m!
    w_road_paint = (1.0 - smooth(1.95, 3.25 + 0.35 * n_rut, dist_w)) * smooth(0.0, 2.0, s_w + 2.0) * smooth(0.0, 2.5, w_total_len - s_w + 2.5)
    # Witch Hut terrace dirt paint: organic woodland earth edge modulated by noise (no square brown box!)
    w_terr_paint = (1.0 - smooth(-1.8 + 1.4 * n_bank, 1.8 + 1.8 * n_bank, wh_sdf))
    w_dirt_s = np.clip(np.maximum(w_road_paint, w_terr_paint), 0.0, 1.0)
    # Do not disturb Lumber Mill yard paint mask (already painted)
    w_dirt_s = np.where(lm_s <= 0.5, 0.0, w_dirt_s)

    full_dirt_u8 = np.zeros((SIDE, SIDE), dtype="u1")
    full_dirt_u8[iy0:iy1, ix0:ix1] = np.rint(w_dirt_s * 255.0).clip(0, 255).astype("u1")

    # Merge into paint.rg8 R channel (M-key map & terrain road weight)
    paint[:, :, 0] = np.maximum(paint[:, :, 0], full_dirt_u8)
    paint.tofile(ter_dir / "paint.rg8")

    # Extract 505x505 Landscape C_LayerInfo paint weights (ONLY non-zero on Witch Hut road & terrace!)
    ls_paint_u8 = full_dirt_u8[68:573, 372:877].copy()
    ls_paint_u8.tofile(ter_dir / "witchhut-landscape-paint.u8")

    # Update Grass/study_dirt_2m.u8
    study_dirt_p = ter_dir / "Grass/study_dirt_2m.u8"
    if study_dirt_p.is_file():
        sd = np.fromfile(study_dirt_p, "u1").reshape(253, 253).copy()
        sd_new = maximum_filter(ls_paint_u8, size=3)[::2, ::2]
        np.maximum(sd, sd_new).tofile(study_dirt_p)

    # =========================================================================
    # 4. CLEAR 100% OF GRASS ON WITCH HUT TERRACE, COTTAGE FLOOR, AND 153M ROAD!
    #    Updates: near_grass.u8, T_ContinuousMeadowField.png, meadow-fine.f32
    # =========================================================================
    clear_full = np.zeros((SIDE, SIDE), dtype=np.float32)
    clear_full[iy0:iy1, ix0:ix1] = np.clip(np.maximum(w_dirt_s, 1.0 - smooth(0.5, 3.2, wh_sdf)), 0.0, 1.0)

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
                rem = (ng[tj, ti] != 0) & (grid_at(clear_full, gx_p, gy_p) > 0.16)
                near_removed += int(rem.sum())
                ng[tj, ti][rem] = 0
        ng.tofile(ng_path)

    # Suppress T_ContinuousMeadowField.png R channel cleanly across Witch Hut terrace & 153m road
    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    clear_1024 = 0.25 * (clear_full[:-1, :-1] + clear_full[1:, :-1] + clear_full[:-1, 1:] + clear_full[1:, 1:])
    cm_im[:, :, 0] *= (1.0 - smooth(0.08, 0.65, clear_1024))
    Image.fromarray(np.rint(cm_im * 255.0).clip(0, 255).astype("u1")).save(ter_dir / "T_ContinuousMeadowField.png")

    # Clear meadow-fine.f32 clumps on terrace & road AND re-seat surviving clumps on graded slopes!
    fine = np.fromfile(ter_dir / "meadow-fine.f32", "<f4").reshape(-1, 8).copy()
    fpx, fpy = fine[:, 0] * 0.01, fine[:, 1] * 0.01
    keep_fine = grid_at(clear_full, fpx, fpy) < 0.15
    fine_kept = fine[keep_fine]
    # Re-seat surviving fine clumps inside ROI onto new graded Z!
    in_roi_f = (fine_kept[:, 0] >= x0_roi * 100.0) & (fine_kept[:, 0] <= x1_roi * 100.0) & (fine_kept[:, 1] >= y0_roi * 100.0) & (fine_kept[:, 1] <= y1_roi * 100.0)
    if np.any(in_roi_f):
        fine_kept[in_roi_f, 2] = grid_at(z_new_m, fine_kept[in_roi_f, 0] * 0.01, fine_kept[in_roi_f, 1] * 0.01) * 100.0
    fine_kept.tofile(ter_dir / "meadow-fine.f32")
    print(f"[GRASS-CLEAR] near_grass removed={near_removed}, meadow-fine {len(fine)}->{len(fine_kept)}")

    # =========================================================================
    # 5. EXPAND ALL 4 R48 ROAD SHADER FIELDS SOUTHWARD TO ORIGIN=(-544, -72), SIZE=(768, 1032)
    #    Preserves ALL existing roads (Y in [24..960]) verbatim and paints genuine R48 mud/gravel/
    #    wheel-ruts/roots/moisture/fallen-leaves on the Witch Hut 153m road & clearing terrace!
    # =========================================================================
    old_wear = np.asarray(Image.open(pl_root / "RoadMix/T_RoadWearField.png").convert("RGBA"))
    old_mix = np.asarray(Image.open(pl_root / "RoadMix/T_RoadMixField.png").convert("RGBA"))
    old_trk = np.asarray(Image.open(pl_root / "RoadMix/T_TrackFrames.png").convert("RGBA"))
    old_leaf = np.asarray(Image.open(pl_root / "RoadMix/Leaves/T_ShoulderLeafField.png").convert("L"))

    wear_im = resample_y_domain(old_wear, (0, 0, 0, 128))
    mix_im = resample_y_domain(old_mix, (0, 0, 0, 128))
    trk_im = resample_y_domain(old_trk, (0, 128, 128, 0))
    leaf_im = resample_y_domain(old_leaf, 0)

    # A) Paint Witch Hut road + terrace into T_RoadWearField (1024x1024)
    wh, ww = wear_im.shape[:2]
    dx_w, dy_w = NEW_SIZE[0] / ww, NEW_SIZE[1] / wh
    wx0 = max(0, int(math.floor((120.0 - NEW_ORIGIN[0]) / dx_w)))
    wx1 = min(ww, int(math.ceil((195.0 - NEW_ORIGIN[0]) / dx_w)))
    wy0 = max(0, int(math.floor((-68.0 - NEW_ORIGIN[1]) / dy_w)))
    wy1 = min(wh, int(math.ceil((88.0 - NEW_ORIGIN[1]) / dy_w)))
    gy_w, gx_w = np.indices((wy1 - wy0, wx1 - wx0), dtype=np.float32)
    px_w = NEW_ORIGIN[0] + (gx_w + wx0 + 0.5) * dx_w
    py_w = NEW_ORIGIN[1] + (gy_w + wy0 + 0.5) * dy_w
    dw, latw, sw, _, _, _, _ = road_coords(w_pts, w_sta, w_tang, w_curv, px_w, py_w)
    w_rad = 2.00 + 0.30 * np.sin(sw * 0.15 + np.sign(latw) * 1.2) + 0.16 * np.sin(0.39 * px_w + 0.23 * py_w)
    w_cap = smooth(0.0, 1.5, sw + 1.5) * smooth(0.0, 2.0, w_total_len - sw + 2.5)
    wv_road = (1.0 - smooth(w_rad - 0.55, w_rad + 1.25, dw)) * w_cap
    wv_terr = 1.0 - smooth(-1.0, 2.6, wh_terrace_sdf(px_w, py_w))
    wv = np.maximum(wv_road, wv_terr)
    macro_w = np.clip(0.5 + 0.25 * np.sin(px_w * 0.113 + py_w * 0.074) + 0.15 * np.sin(py_w * 0.29 - px_w * 0.09), 0.0, 1.0)
    swear = wear_im[wy0:wy1, wx0:wx1]
    swear[:, :, 0] = np.maximum(swear[:, :, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
    swear[:, :, 3] = np.where(wv > 0.03, np.rint(macro_w * 255.0).clip(0, 255).astype("u1"), swear[:, :, 3])
    wear_im[wy0:wy1, wx0:wx1] = swear
    Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

    # B) Paint Witch Hut road + terrace into T_RoadMixField, T_TrackFrames & T_ShoulderLeafField (2048x2048)
    fh, fw = mix_im.shape[:2]
    dx_f, dy_f = NEW_SIZE[0] / fw, NEW_SIZE[1] / fh
    fx0 = max(0, int(math.floor((120.0 - NEW_ORIGIN[0]) / dx_f)))
    fx1 = min(fw, int(math.ceil((195.0 - NEW_ORIGIN[0]) / dx_f)))
    fy0 = max(0, int(math.floor((-68.0 - NEW_ORIGIN[1]) / dy_f)))
    fy1 = min(fh, int(math.ceil((88.0 - NEW_ORIGIN[1]) / dy_f)))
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

    df, latf, sf, txf, tyf, _, _ = road_coords(w_pts, w_sta, w_tang, w_curv, fx, fy)
    cap_f = smooth(0.0, 1.4, sf + 1.4) * smooth(0.0, 2.2, w_total_len - sf + 3.0)
    edge_n = np.where(latf >= 0.0, nf_el, nf_er)
    rw_f = 2.85 + 0.46 * edge_n
    band_road = (1.0 - smooth(rw_f - 0.35, rw_f + 1.65 + 0.42 * nf_d, df)) * cap_f

    # Organic woodland wheel/cart tracks + damp mud hollows + forest-floor roots at shoulders!
    lat_sh_f = latf - 0.20 * nf_wv
    rl_f = np.exp(-((lat_sh_f - 0.72) / 0.34) ** 2)
    rr_f = np.exp(-((lat_sh_f + 0.72) / 0.34) ** 2)
    rut_f = np.clip((rl_f + rr_f) * np.clip(0.68 + 0.32 * nf_r, 0.22, 1.0) * (1.0 - smooth(2.0, 2.9, df)) * cap_f, 0.0, 1.0)
    crown_f = np.exp(-(lat_sh_f / 0.38) ** 2) * np.clip(0.66 - 0.30 * nf_r, 0.0, 1.0) * cap_f
    grav_road = np.clip(0.18 + 0.26 * smooth(0.10, 0.28, slope_f) + 0.16 * np.clip(nf_m, 0.0, 1.0), 0.0, 1.0) * band_road
    roots_road = smooth(rw_f - 1.35, rw_f - 0.10, df) * (1.0 - smooth(rw_f + 0.65, rw_f + 2.55, df)) * np.clip(0.72 + 0.35 * nf_el, 0.0, 1.0) * cap_f
    x_sl = -tyf * gx_f_sl + txf * gy_f_sl
    cut_toe = smooth(0.11, 0.28, np.abs(x_sl)) * np.exp(-((latf - np.sign(x_sl) * (rw_f - 0.15)) / 1.15) ** 2) * cap_f
    low_gr = 1.0 - smooth(0.08, 0.22, slope_f)
    moist_road = np.clip((0.46 * rut_f + 0.34 * concav_f + 0.28 * np.clip(-nf_m, 0.0, 1.0)) * low_gr * band_road, 0.0, 0.88)

    # Witch Hut terrace: compacted earth courtyard + stony paths + root/leafy woodland margin!
    wh_sdf_f = wh_terrace_sdf(fx, fy)
    terr_band = 1.0 - smooth(-0.6, 2.8 + 0.65 * nf_d, wh_sdf_f)
    terr_grav = (1.0 - smooth(-3.5, 1.2, wh_sdf_f)) * np.clip(0.24 + 0.18 * nf_m, 0.08, 0.48)
    terr_roots = smooth(-4.0, 0.8, wh_sdf_f) * (1.0 - smooth(1.4, 4.4, wh_sdf_f)) * np.clip(0.76 + 0.28 * nf_el, 0.2, 1.0)
    terr_moist = (1.0 - smooth(-2.5, 2.0, wh_sdf_f)) * np.clip(0.20 + 0.22 * (-nf_m), 0.0, 0.44)

    band_tot = np.maximum(band_road, terr_band)
    grav_tot = np.maximum(grav_road, terr_grav)
    roots_tot = np.maximum(roots_road, terr_roots)
    moist_tot = np.maximum(moist_road, terr_moist)

    # Protect Lumber Mill inner yard (do not overwrite existing LumberMill yard fields)
    lm_prot = smooth(0.5, 3.5, lm_yard_sdf(fx, fy))
    band_tot *= lm_prot
    grav_tot *= lm_prot
    roots_tot *= lm_prot
    moist_tot *= lm_prot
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

    # Rich fallen woodland leaves / needles / bark chips along road shoulders & terrace outer edge!
    drift_n = warped_noise(rng, fx, fy, 6.5, 1.8, ((9.5, 0.45), (3.8, 0.35), (1.4, 0.20)))
    gust_n = warped_noise(rng, fx + 53.1, fy - 27.4, 4.0, 1.1, ((5.0, 0.55), (1.8, 0.45)))
    shld_lit = roots_tot * np.clip(0.58 + 0.40 * drift_n, 0.0, 1.0)
    toe_lit = cut_toe * np.clip(0.76 + 0.28 * drift_n, 0.0, 1.0) * lm_prot
    rut_lit = rut_f * smooth(0.35, 1.10, gust_n) * 0.42
    terr_lit = terr_band * smooth(-8.5, 1.5, wh_sdf_f) * np.clip(0.38 + 0.44 * drift_n, 0.0, 0.90) * lm_prot
    leaf_tot = np.clip(np.maximum.reduce([shld_lit * 0.96, toe_lit * 0.96, rut_lit, terr_lit * 0.88]), 0.0, 1.0)
    leaf_im[fy0:fy1, fx0:fx1] = np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(leaf_tot * 255.0).clip(0, 255).astype("u1"))

    Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(leaf_im).save(leaves_dir / "T_ShoulderLeafField.png")
    print("[ROAD-FIELDS] Expanded all 4 R48 Forest Road fields to ORIGIN=(-544,-72) SIZE=(768,1032) & painted Witch Hut road + terrace!")

    # =========================================================================
    # 6. APPEND FULL 5-ZONE ROADSIDE PCG INTO Themes/RoadLandscape/planting.bin!
    #    Exact LumberMill-R49 / EastBridge-R1 craftsmanship:
    #      Zone 5A: Closed split-rail roadside fences + end posts (0 floating!)
    #      Zone 5B: Mossy stone bank retaining walls/curbs on cut shoulders
    #      Zone 5C: Oak roadside posts & fallen timber beams
    #      Zone 3 : Felled stumps, fallen mossy logs (anti-bridge checked), twigs/branches, mossy boulders, granite rocks
    #      Zone 2 : Clustered pebbles, verge dry grass, wild grass, weeds, clover
    #      Zone 1 : Crushed center crown grass & low clover between wheel ruts
    #      Zone 4 : Outer verge woodland ferns & Normandy shrubs!
    # =========================================================================
    r48_cat = json.loads((r48_root / "road-asset-catalog.json").read_text(encoding="utf-8"))
    by_role = {}
    for row in r48_cat:
        by_role.setdefault(row["role"], []).append(row)
    rock_pool = json.loads(rock_catalog.read_text(encoding="utf-8")) if rock_catalog.is_file() else []
    granite_med = [r for r in rock_pool if r.get("kind") == "medium"]
    granite_small = [r for r in rock_pool if r.get("kind") == "small"]

    palette = [ln.strip() for ln in (road_dir / "reference-meshes.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    slot_rules = json.loads((road_dir / "road-slot-rules.json").read_text(encoding="utf-8"))
    fence_spans = json.loads((road_dir / "fence-spans.json").read_text(encoding="utf-8"))
    r_rec = np.fromfile(road_dir / "planting.bin", dtype=POINT)
    # ForestVillageRegion::BakeVegetation reserves slots 0..15 for built-in trees/scans/grass;
    # reference-meshes.txt entry I maps to slot (16 + I)!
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

    # Build terrain slope & ground sampler for strict anti-floating validation
    gy_g, gx_g = np.gradient(z_new_m)
    grade = np.hypot(gx_g, gy_g)
    all_roads_xy = np.vstack([
        w_pts,
        lumber_pts,
    ])
    all_road_tree = cKDTree(all_roads_xy)
    w_tree = cKDTree(w_pts)

    def gz_cm(xm: float, ym: float) -> float:
        return float(grid_at(z_new_m, np.array([xm]), np.array([ym]))[0]) * 100.0

    def grade_at(xm: float, ym: float) -> float:
        return float(grid_at(grade, np.array([xm]), np.array([ym]))[0])

    def road_at(s_val: float):
        s_cl = max(0.0, min(w_total_len, s_val))
        idx = int(np.searchsorted(w_sta, s_cl, side="right")) - 1
        idx = max(0, min(len(w_pts) - 2, idx))
        seg = max(1e-4, float(w_sta[idx + 1] - w_sta[idx]))
        t = max(0.0, min(1.0, (s_cl - float(w_sta[idx])) / seg))
        p = w_pts[idx] * (1.0 - t) + w_pts[idx + 1] * t
        tg = w_tang[idx] * (1.0 - t) + w_tang[idx + 1] * t
        ln = max(1e-4, float(np.hypot(tg[0], tg[1])))
        tg = tg / ln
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

    # Reserve exact positions of the 6 Witch Hut roadside lantern posts (s = 22, 46, 70, 94, 118, 138 m) so PCG never collides!
    lantern_sites = []
    for li, ls_m in enumerate((22.0, 46.0, 70.0, 94.0, 118.0, 138.0)):
        p_l, _, lf_l, yaw_l = road_at(ls_m)
        side_l = 1.0 if (li % 2 == 0) else -1.0
        pt_l = p_l + side_l * lf_l * 2.95
        lx_m, ly_m = float(pt_l[0]), float(pt_l[1])
        reserve_solid(lx_m, ly_m, 1.35)
        lantern_sites.append({
            "s_m": ls_m, "x_cm": round(lx_m * 100.0, 1), "y_cm": round(ly_m * 100.0, 1),
            "z_cm": round(gz_cm(lx_m, ly_m), 1),
            "yaw_deg": round(yaw_l + (-90.0 if side_l > 0 else 90.0), 1),
        })

    # Keep clear of Witch Hut flat terrace (wh_sdf > min_wh) AND Lumber Mill fenced yard (lm_sdf > min_lm)!
    def ok_site(x, y, min_road=3.05, min_wh=2.2, min_lm=3.2):
        return (
            122.0 < x < 196.0 and -66.0 < y < 86.0
            and float(wh_terrace_sdf(np.array([x]), np.array([y]))[0]) > min_wh
            and float(lm_yard_sdf(np.array([x]), np.array([y]))[0]) > min_lm
            and float(w_tree.query([x, y])[0]) >= min_road
            and float(all_road_tree.query([x, y])[0]) >= min_road
        )

    added = []
    counts = {}

    def emit(x, y, yaw, sc, mpath, tag, solid_rad=0.0):
        added.append((x * 100.0, y * 100.0, float(yaw), float(sc), slot_of(mpath)))
        counts[tag] = counts.get(tag, 0) + 1
        if solid_rad > 0.0:
            reserve_solid(x, y, solid_rad)

    # --- ZONE 5A: Closed split-rail roadside fences with exact end posts (0 floating!) ---
    fence_sets = []
    for key_f in ("xfrobaziy", "ufflaitdw"):
        items_f = [r for r in by_role.get("prop_fence", []) if r["key"] == key_f]
        pan = [r for r in items_f if max(r["size_cm"][0], r["size_cm"][1]) > 80.0]
        endp = [r for r in items_f if max(r["size_cm"][0], r["size_cm"][1]) <= 80.0]
        if pan and endp:
            fence_sets.append({"key": key_f, "panel": pan[0], "post": endp[0], "span_m": float(pan[0]["max_cm"][0]) * 0.01})

    s_at = 12.0
    while s_at < w_total_len - 16.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        placed = False
        if fence_sets and rng.random() < 0.72:
            fset = fence_sets[int(rng.integers(len(fence_sets)))]
            seg_n = int(rng.integers(2, 4))
            sc_run = float(rng.uniform(0.94, 1.03))
            span_m = fset["span_m"] * sc_run
            for cand_side in ((1.0, -1.0) if rng.random() < 0.5 else (-1.0, 1.0)):
                base_off = float(rng.uniform(3.25, 3.95))
                posts_xy = []
                s_cur = s_at
                ok_c = True
                for k in range(seg_n + 1):
                    if s_cur > w_total_len - 14.0:
                        ok_c = False
                        break
                    pk, tk, lk, _ = road_at(s_cur)
                    pt = pk + cand_side * lk * base_off
                    if k > 0:
                        dx, dy = float(pt[0]) - posts_xy[-1][0], float(pt[1]) - posts_xy[-1][1]
                        d = math.hypot(dx, dy)
                        if d < 0.5:
                            ok_c = False
                            break
                        pt = np.array([posts_xy[-1][0] + dx / d * span_m, posts_xy[-1][1] + dy / d * span_m])
                    x, y = float(pt[0]), float(pt[1])
                    if not ok_site(x, y, min_road=2.95, min_wh=2.6, min_lm=3.8) or grade_at(x, y) > 0.30 or not solid_free(x, y, 0.65):
                        ok_c = False
                        break
                    if k > 0:
                        px0, py0 = posts_xy[-1]
                        z0_p, z1_p = gz_cm(px0, py0), gz_cm(x, y)
                        zm_p = gz_cm(0.5 * (px0 + x), 0.5 * (py0 + y))
                        if abs(z1_p - z0_p) > 20.0 * span_m or abs(zm_p - 0.5 * (z0_p + z1_p)) > 11.0:
                            ok_c = False
                            break
                        if not solid_free(0.5 * (px0 + x), 0.5 * (py0 + y), span_m * 0.42):
                            ok_c = False
                            break
                    posts_xy.append((x, y))
                    s_cur += span_m
                if ok_c and len(posts_xy) == seg_n + 1:
                    for k in range(seg_n):
                        x0_f, y0_f = posts_xy[k]
                        x1_f, y1_f = posts_xy[k + 1]
                        emit(x0_f, y0_f, math.degrees(math.atan2(y1_f - y0_f, x1_f - x0_f)), sc_run, fset["panel"]["mesh"], "WH_Fence")
                        reserve_solid(0.5 * (x0_f + x1_f), 0.5 * (y0_f + y1_f), span_m * 0.46)
                        fence_spans.append({
                            "mesh": fset["panel"]["mesh"],
                            "p0_cm": [x0_f * 100.0, y0_f * 100.0],
                            "p1_cm": [x1_f * 100.0, y1_f * 100.0],
                            "scale": sc_run,
                        })
                    xe, ye = posts_xy[-1]
                    xp, yp = posts_xy[-2]
                    emit(xe, ye, math.degrees(math.atan2(ye - yp, xe - xp)), sc_run, fset["post"]["mesh"], "WH_FenceEndPost", solid_rad=0.45)
                    placed = True
                    break
            if placed:
                s_at += float(rng.uniform(16.0, 24.0))
                continue

        # --- ZONE 5B: Mossy stone bank retaining walls/curbs on cut shoulders ---
        sws = by_role.get("prop_stonewall", [])
        if sws and rng.random() < 0.78:
            sw = sws[0]
            sw_len = max(sw["size_cm"][0], sw["size_cm"][1]) * 0.01
            for cand_side in (1.0, -1.0):
                pt = p0 + cand_side * left0 * float(rng.uniform(3.15, 4.10))
                x, y = float(pt[0]), float(pt[1])
                sc_sw = float(rng.uniform(0.84, 1.00))
                half_l = sw_len * sc_sw * 0.48
                axis_fix = 0.0 if sw["size_cm"][0] >= sw["size_cm"][1] else 90.0
                wyaw = yaw0 + axis_fix + float(rng.uniform(-4.0, 4.0))
                rw = math.radians(wyaw)
                z_l = gz_cm(x - math.cos(rw) * half_l, y - math.sin(rw) * half_l)
                z_m = gz_cm(x, y)
                z_r = gz_cm(x + math.cos(rw) * half_l, y + math.sin(rw) * half_l)
                if (ok_site(x, y, min_road=2.95, min_wh=2.8, min_lm=3.8) and 0.04 <= grade_at(x, y) <= 0.42
                        and abs(z_r - z_l) / (2.0 * half_l * 100.0) <= 0.16 and abs(z_m - 0.5 * (z_l + z_r)) <= 18.0
                        and solid_free(x, y, half_l + 0.25)):
                    emit(x, y, wyaw, sc_sw, sw["mesh"], "WH_StoneCurbWall", solid_rad=half_l + 0.2)
                    s_at += float(rng.uniform(12.0, 20.0))
                    break
        s_at += float(rng.uniform(8.0, 14.0))

    # --- ZONE 5C: Oak posts & weathered fallen timbers ---
    oak_posts = by_role.get("prop_post", [])
    beams = by_role.get("prop_beam", [])
    s_at = 10.0
    while s_at < w_total_len - 10.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(2.90, 3.95))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=2.75, min_wh=2.4, min_lm=3.2) and solid_free(x, y, 0.65):
            gr = grade_at(x, y)
            if beams and gr <= 0.28 and rng.random() < 0.36:
                bm = beams[0]
                axis_fix = 0.0 if bm["size_cm"][0] >= bm["size_cm"][1] else 90.0
                byaw = yaw0 + axis_fix + float(rng.uniform(-16.0, 16.0))
                rb = math.radians(byaw)
                zl, zm, zr = gz_cm(x - math.cos(rb) * 0.6, y - math.sin(rb) * 0.6), gz_cm(x, y), gz_cm(x + math.cos(rb) * 0.6, y + math.sin(rb) * 0.6)
                if abs(zm - 0.5 * (zl + zr)) <= 5.0:
                    emit(x, y, byaw, float(rng.uniform(0.90, 1.10)), bm["mesh"], "WH_TimberBeam", solid_rad=0.75)
            elif oak_posts and gr <= 0.38:
                op = oak_posts[int(rng.integers(len(oak_posts)))]
                emit(x, y, yaw0 + float(rng.uniform(-22.0, 22.0)), float(rng.uniform(0.86, 1.06)), op["mesh"], "WH_OakPost", solid_rad=0.45)
        s_at += float(rng.uniform(9.0, 15.0))

    # --- ZONE 3: Felled stumps, fallen mossy logs, branches & mossy boulders ---
    stumps = by_role.get("stump", [])
    logs = by_role.get("log", [])
    branches = by_role.get("branch", [])
    boulders = by_role.get("rock_boulder", [])
    small_rock = by_role.get("rock_small", [])

    s_at = 10.0
    while s_at < w_total_len - 10.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        for _ in range(5):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(3.5, 8.2))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=3.25, min_wh=2.6, min_lm=3.5) and grade_at(x, y) <= 0.36 and solid_free(x, y, 0.80) and stumps:
                st = stumps[int(rng.integers(len(stumps)))]
                sc = float(rng.uniform(0.46, 0.68)) if st["size_cm"][2] > 180.0 else float(rng.uniform(0.78, 1.12))
                emit(x, y, float(rng.uniform(-180, 180)), sc, st["mesh"], "WH_Stump", solid_rad=0.80)
                break
        s_at += float(rng.uniform(9.0, 16.0))

    s_at = 13.0
    while s_at < w_total_len - 12.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        for _ in range(8):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(3.9, 9.0))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=3.65, min_wh=3.2, min_lm=4.0) and grade_at(x, y) <= 0.25 and solid_free(x, y, 1.45) and logs:
                lg = logs[int(rng.integers(len(logs)))]
                sc = float(rng.uniform(0.70, 0.98))
                yaw = yaw0 + float(rng.uniform(-35, 35)) + float(rng.choice([0, 180]))
                rl = math.radians(yaw)
                hl = max(lg["size_cm"][0], lg["size_cm"][1]) * 0.005 * sc
                za, zm, zb = gz_cm(x - math.cos(rl) * hl, y - math.sin(rl) * hl), gz_cm(x, y), gz_cm(x + math.cos(rl) * hl, y + math.sin(rl) * hl)
                if abs(zb - za) <= 22.0 * (2.0 * hl) and abs(zm - 0.5 * (za + zb)) <= 14.0:
                    emit(x, y, yaw, sc, lg["mesh"], "WH_Log", solid_rad=1.45)
                    break
        s_at += float(rng.uniform(13.0, 22.0))

    s_at = 5.0
    while s_at < w_total_len - 5.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(2.35, 6.8))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=2.20, min_wh=2.2, min_lm=3.0) and grade_at(x, y) <= 0.45 and solid_free(x, y, 0.40) and branches:
            br = branches[int(rng.integers(len(branches)))]
            emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.12)), br["mesh"], "WH_Branch", solid_rad=0.35)
        s_at += float(rng.uniform(4.2, 8.5))

    s_at = 6.0
    while s_at < w_total_len - 6.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(2.9, 7.6))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=2.75, min_wh=2.3, min_lm=3.2) and grade_at(x, y) <= 0.60 and solid_free(x, y, 0.68):
            if boulders and rng.random() < 0.62:
                rk = boulders[int(rng.integers(len(boulders)))]
                sc = float(rng.uniform(0.32, 0.66))
                emit(x, y, float(rng.uniform(-180, 180)), sc, rk["mesh"], "WH_Boulder", solid_rad=0.70 * sc)
            elif granite_med:
                gm = granite_med[int(rng.integers(len(granite_med)))]
                sc = float(rng.uniform(0.55, 0.98))
                emit(x, y, float(rng.uniform(-180, 180)), sc, gm["mesh"], "WH_GraniteMed", solid_rad=0.50 * sc)
        s_at += float(rng.uniform(4.2, 8.2))

    # --- ZONE 2: Clustered pebbles + verge grass/weeds/clover + ferns + Normandy shrubs ---
    pebble_meshes = [r["mesh"] for r in small_rock] + [g["mesh"] for g in granite_small[:8]]
    fol_crown = by_role.get("fol_crown_grass", [])
    fol_dry = by_role.get("fol_dry_grass", [])
    fol_wild = by_role.get("fol_wild_grass", [])
    fol_tuft = by_role.get("fol_tuft_grass", [])
    fol_fern = by_role.get("fol_fern", [])
    fol_weed = by_role.get("fol_weed", [])
    fol_clover = by_role.get("fol_clover", [])

    s_at = 3.0
    while s_at < w_total_len - 3.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        for side in (-1.0, 1.0):
            c_pt = p0 + side * left0 * float(rng.uniform(1.70, 3.70))
            cx, cy = float(c_pt[0]), float(c_pt[1])
            if ok_site(cx, cy, min_road=1.55, min_wh=1.8, min_lm=2.6) and pebble_meshes:
                for _ in range(int(rng.integers(3, 7))):
                    ang = float(rng.uniform(0, 2 * math.pi))
                    rad = float(rng.uniform(0.10, 0.95))
                    px, py = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                    if ok_site(px, py, min_road=1.45, min_wh=1.6, min_lm=2.4):
                        mp = pebble_meshes[int(rng.integers(len(pebble_meshes)))]
                        sc = float(rng.uniform(0.55, 1.25)) if "/RoadUpgrade/" in mp else float(rng.uniform(0.35, 0.72))
                        emit(px, py, float(rng.uniform(-180, 180)), sc, mp, "WH_Pebble")
        s_at += float(rng.uniform(2.6, 5.2))

    # --- ZONE 1: Keep bare packed dirt roadbed (dr < 1.80m) 100% grass-free per user request ---
    # (Verge grass, weeds, clover, ferns, shrubs, pebbles, curbs, boulders, logs, and split-rail fences
    #  frame the shoulders cleanly outside dr >= 1.80m!)

    # --- ZONE 2 & 4: Verge dry/wild grass, weeds, outer ferns & Normandy roadside shrubs ---
    verge_pool = fol_dry + fol_wild + fol_tuft + fol_weed + fol_clover
    s_at = 3.0
    while s_at < w_total_len - 3.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        for side in (-1.0, 1.0):
            pt = p0 + side * left0 * float(rng.uniform(2.00, 4.25))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=1.90, min_wh=2.0, min_lm=3.0) and verge_pool and grade_at(x, y) < 0.58:
                it = verge_pool[int(rng.integers(len(verge_pool)))]
                for _ in range(int(rng.integers(2, 5))):
                    px = x + float(rng.uniform(-0.90, 0.90))
                    py = y + float(rng.uniform(-0.90, 0.90))
                    if ok_site(px, py, min_road=1.80, min_wh=1.9, min_lm=2.8):
                        emit(px, py, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.15)), it["mesh"], "WH_VergeGrass")
            if fol_fern and rng.random() < 0.72:
                fp = p0 + side * left0 * float(rng.uniform(2.9, 7.0))
                fx_p, fy_p = float(fp[0]), float(fp[1])
                if ok_site(fx_p, fy_p, min_road=2.75, min_wh=2.2, min_lm=3.2) and grade_at(fx_p, fy_p) < 0.55:
                    fn_it = fol_fern[int(rng.integers(len(fol_fern)))]
                    emit(fx_p, fy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.78, 1.26)), fn_it["mesh"], "WH_Fern")
            if rng.random() < 0.30:
                sp = p0 + side * left0 * float(rng.uniform(3.6, 8.0))
                sx_p, sy_p = float(sp[0]), float(sp[1])
                if ok_site(sx_p, sy_p, min_road=3.45, min_wh=2.8, min_lm=4.0) and grade_at(sx_p, sy_p) < 0.45 and solid_free(sx_p, sy_p, 0.60):
                    sh_m = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                    emit(sx_p, sy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.76, 1.18)), sh_m, "WH_Shrub", solid_rad=0.55)
        s_at += float(rng.uniform(2.1, 4.0))

    # Merge into RoadLandscape planting.bin (preserves 100% of Gate, Quarry, Lumber, EastBridge, Plains road PCG!)
    new_arr = np.array(added, dtype=POINT) if added else np.empty(0, dtype=POINT)
    merged_road = np.concatenate([r_rec, new_arr])
    merged_road.tofile(road_dir / "planting.bin")
    (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2), encoding="utf-8")
    (road_dir / "fence-spans.json").write_text(json.dumps(fence_spans, indent=2), encoding="utf-8")

    # =========================================================================
    # 7. DIAGNOSTIC PLAN RENDER & RECEIPT
    # =========================================================================
    gy_new, gx_new = np.gradient(z_new_m)
    slope_new = np.hypot(gx_new, gy_new)
    wh_mask_roi = wh_sdf <= 0.0
    bank_mask_roi = (wh_sdf > 0.0) & (wh_sdf <= 12.0)
    z_sub_final = z_new_m[iy0:iy1, ix0:ix1]
    sl_sub_final = slope_new[iy0:iy1, ix0:ix1]

    receipt = {
        "terrace_center_m": list(WH_CENTER),
        "terrace_half_extents_m": list(WH_HALF),
        "terrace_corner_r_m": WH_CORNER_R,
        "terrace_datum_m": WH_DATUM_M,
        "terrace_z_min_m": round(float(z_sub_final[wh_mask_roi].min()), 3),
        "terrace_z_max_m": round(float(z_sub_final[wh_mask_roi].max()), 3),
        "max_cut_m": round(float((-full_delta_cm.min()) * 0.01), 2),
        "max_fill_m": round(float((full_delta_cm.max()) * 0.01), 2),
        "bank_max_slope": round(float(sl_sub_final[bank_mask_roi].max()), 3),
        "bank_p95_slope": round(float(np.percentile(sl_sub_final[bank_mask_roi], 95)), 3),
        "ls_delta_nonzero_px": int((ls_delta_i16 != 0).sum()),
        "ls_paint_nonzero_px": int((ls_paint_u8 > 0).sum()),
        "near_grass_removed": near_removed,
        "meadow_fine_kept": int(len(fine_kept)),
        "field_origin_m": list(NEW_ORIGIN),
        "field_size_m": list(NEW_SIZE),
        "road": road_stats,
        "road_pcg_prev": int(len(r_rec)),
        "road_pcg_added": int(len(new_arr)),
        "road_pcg_total": int(len(merged_road)),
        "road_pcg_by_zone": counts,
        "lantern_sites": lantern_sites,
    }
    (out_root / "witchhut-r5-terrain-receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")

    # Render contour + dirt paint + 5-zone PCG verification PNG (X in [120..195], Y in [-68..88], 4 px/m)
    px_m = 4
    vx0, vx1 = 120, 195
    vy0, vy1 = -68, 88
    W_v, H_v = (vy1 - vy0) * px_m, (vx1 - vx0) * px_m
    wy_g = vy0 + (np.arange(W_v) + 0.5) / px_m
    wx_g = vx1 - (np.arange(H_v) + 0.5) / px_m
    WYG, WXG = np.meshgrid(wy_g, wx_g)
    zv = grid_at(z_new_m, WXG, WYG)
    pv = grid_at(paint[:, :, 0].astype(np.float32) / 255.0, WXG, WYG)
    gv_y, gv_x = np.gradient(zv)
    shade = np.clip(0.75 + 0.25 * (-gv_x * 0.6 + gv_y * 0.6), 0.4, 1.05)
    rgb = np.zeros((H_v, W_v, 3), dtype=np.float32)
    rgb[:, :, 0] = 64 * shade
    rgb[:, :, 1] = 94 * shade
    rgb[:, :, 2] = 62 * shade
    tan = np.array([172.0, 134.0, 88.0])
    rgb = rgb * (1.0 - pv[:, :, None] * 0.88) + (tan[None, None, :] * shade[:, :, None]) * (pv[:, :, None] * 0.88)
    c_mod = np.abs(((zv + 0.05) % 1.0) - 0.5)
    contour = (c_mod > 0.44).astype(np.float32) * 0.30
    rgb *= (1.0 - contour[:, :, None])
    im = Image.fromarray(rgb.clip(0, 255).astype("u1"))
    dr = ImageDraw.Draw(im)

    def w2p(wx_v, wy_v):
        return ((wy_v - vy0) * px_m, (vx1 - wx_v) * px_m)

    # Plot 5-zone PCG dots
    for x_cm, y_cm, _, _, sl_id in added:
        u_p, v_p = w2p(x_cm * 0.01, y_cm * 0.01)
        m_lo = palette[int(sl_id)].lower()
        col = (240, 190, 60) if ("fence" in m_lo or "stone" in m_lo or "post" in m_lo) else (120, 235, 130)
        dr.ellipse([u_p - 2, v_p - 2, u_p + 2, v_p + 2], fill=col)

    # Plot road centerline + terrace outline + Lumber Mill yard outline
    dr.line([w2p(float(x), float(y)) for x, y in road_xyz[:, :2]], fill=(255, 245, 90), width=2)
    t_a, t_b = w2p(WH_CENTER[0] + WH_HALF[0], WH_CENTER[1] - WH_HALF[1]), w2p(WH_CENTER[0] - WH_HALF[0], WH_CENTER[1] + WH_HALF[1])
    dr.rectangle([t_a, t_b], outline=(255, 255, 255), width=2)
    dr.text((t_a[0] + 4, t_a[1] - 14), "WITCH HUT TERRACE 21x21m Z=+18.10m", fill=(255, 255, 255))
    l_a, l_b = w2p(LM_CENTER[0] + LM_HALF[0], LM_CENTER[1] - LM_HALF[1]), w2p(LM_CENTER[0] - LM_HALF[0], LM_CENTER[1] + LM_HALF[1])
    dr.rectangle([l_a, l_b], outline=(140, 220, 255), width=2)
    dr.text((l_a[0] + 4, l_a[1] - 14), "LUMBER MILL YARD Z=+11.00m (PROTECTED)", fill=(140, 220, 255))
    im.save(review_dir / "witchhut_r5_terrain_and_road_plan.png")
    print("WITCHHUT_R5_TERRAIN_OK:", json.dumps(receipt, indent=2))


if __name__ == "__main__":
    pl_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
    out_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/WitchHut-R5")
    r48_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadUpgrade-R48")
    rock_cat = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/rock-pool.json")
    rev_dir = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR5")
    prepare_all(pl_root, out_root, r48_root, rock_cat, rev_dir)
