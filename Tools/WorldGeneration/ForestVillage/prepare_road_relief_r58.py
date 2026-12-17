"""Plan B: Author organic macro roadbed heightmap relief across all Hills roads in region.i16
and native L_ForestPathForest Landscape edit layer (RoadVerge-R58 Phase 2).

Reads authoritative HunterLodge-R1/TerrainBuild/Terrain/ (read-only) and writes a clean,
self-contained RoadVerge-R58/Terrain/ build with:
  - Crisp, rideable twin wheel-rut troughs (-6..-8.5 cm) + raised center crown ridge (+3.5..+4.8 cm)
    -> 10..13 cm natural cross-sectional curvature that catches raking sunlight & grounds center weeds
  - Domain-warped 6-14 m longitudinal organic roadbed undulations (+/- 3.5 cm)
  - Subtle uphill shoulder drainage swale & outer verge gravel/earth lip
  - STRICT 0.00 cm ZERO-DRIFT masks across:
      * All 7 compounds (Village, Quarry, LumberMill, WitchHut, Observatory, IronMine, HunterLodge)
      * East Bridge deck & abutments
      * East Stream / Emerald Lake & woodland ponds
      * Y >= 694 m (0.00 cm at Y=704 m Plains seam!)
      * Landscape perimeter |X|=252 m / |Y|=252 m (0.00 cm seam jump between Landscape & SM_ForestGround tiles!)
      * Standing trees & harvest trees (strictly fades to 0 cm before tree trunks)
  - Emits `cliff-plus-road-r58-delta.i16` (505x505) for `AForestVillageRegion::WriteCliffLandscapeLayer`
    so native Landscape inside [-252..+252] m stays 100% synced with `region.i16` without overwriting
    LumberMill, WitchHut, IronMine, or HunterLodge edit layers or any paint weights!
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter
from scipy.spatial import cKDTree

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS_FV))

from continuous_meadow import surface as meadow_surface
from generate_slope_grass import SOUTH, WEST, grid_at
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, road_coords, warped_noise

HL_TER = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild/Terrain")
RL_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1")
OUT_TER = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58/Terrain")
SEED = 2026121699

# Road relief multipliers: gate & quarry already got partial R48 relief; others get full relief!
ROADS_RELIEF = [
    ("gate",        0.62),
    ("quarry",      0.65),
    ("lumber",      1.05),
    ("bridge",      1.00),
    ("witchhut",    0.95),
    ("observatory", 0.95),
    ("ironmine",    1.05),
    ("hunterlodge", 0.95),
]


def rounded_box_sdf_arr(x, y, cx, cy, hx, hy, r):
    qx = np.abs(x - cx) - (hx - r)
    qy = np.abs(y - cy) - (hy - r)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - r


def im_yard_sdf_arr(x, y):
    base = rounded_box_sdf_arr(x, y, 38.0, -39.0, 20.5, 20.0, 7.5)
    lobe = rounded_box_sdf_arr(x, y, 38.0 - 17.6, -39.0 + 12.4, 6.8, 7.6, 2.8)
    k = 2.0
    h = np.maximum(k - np.abs(base - lobe), 0.0) / k
    return np.minimum(base, lobe) - h * h * k * 0.25


def prepare_relief():
    OUT_TER.mkdir(parents=True, exist_ok=True)
    print(f"[PLAN-B] Cloning authoritative HunterLodge-R1 terrain -> {OUT_TER} ...", flush=True)
    shutil.copytree(HL_TER, OUT_TER, dirs_exist_ok=True)

    rng = np.random.default_rng(SEED)
    z0_cm = np.fromfile(HL_TER / "region.i16", "<i2").reshape(1025, 1025)
    z0_m = z0_cm.astype(np.float32) * 0.01
    paint = np.fromfile(HL_TER / "paint.rg8", "u1").reshape(1025, 1025, 2)
    cliff = np.fromfile(HL_TER / "cliff-mask.u8", "u1").reshape(1025, 1025).astype(np.float32) / 255.0
    quarry_u8 = np.fromfile(HL_TER / "quarry-clear.u8", "u1").reshape(1025, 1025).astype(np.float32) / 255.0
    pond_wet = np.fromfile(HL_TER / "Grass/pond_wet.u8", "u1").reshape(4097, 4097)
    pond_shore = np.fromfile(HL_TER / "Grass/pond_shore.u8", "u1").reshape(1025, 1025).astype(np.float32) / 255.0
    pond_1m = maximum_filter(pond_wet, size=5)[::4, ::4].astype(np.float32) / 255.0

    hill = json.loads((HL_TER / "hill.json").read_text(encoding="utf-8-sig"))
    vx, vy = float(hill["site_min_m"][0]), float(hill["site_min_m"][1])
    cx_v, cy_v = float(hill["village_center_m"][0]), float(hill["village_center_m"][1])
    layout_path = Path("D:/FPS3D/FPSGAME/SourceAssets/TemperateHillsVillage/layout.json")
    ex_v, ey_v = json.loads(layout_path.read_text(encoding="utf-8-sig"))["surface_extent_m"]

    yy, xx = np.mgrid[int(SOUTH):int(SOUTH) + 1025, int(WEST):int(WEST) + 1025].astype(np.float32)

    # =========================================================================
    # 1. STRICT 0.00 cm PROTECTION MASKS
    # =========================================================================
    # Village walls & settlement pad
    town_rect = np.hypot(
        np.maximum.reduce([vx - xx, xx - (vx + 118.0), np.zeros_like(xx)]),
        np.maximum.reduce([vy - yy, yy - (vy + 145.0), np.zeros_like(yy)]),
    )
    lx_v, ly_v = np.abs(cy_v - yy), np.abs(xx - cx_v)
    town_oct = np.maximum.reduce([lx_v - ex_v, ly_v - ey_v, (lx_v + ly_v - ex_v - ey_v + 6.0) * 0.70710678])
    m_village = smooth(1.5, 7.0, np.minimum(town_rect, np.maximum(0.0, town_oct)))

    # Quarry, LumberMill, WitchHut, Observatory, IronMine, HunterLodge
    m_quarry = 1.0 - smooth(0.08, 0.70, quarry_u8)
    m_lumber = smooth(2.0, 7.5, rounded_box_sdf_arr(xx, yy, 154.0, 62.0, 17.5, 13.5, 7.2))
    m_witch = smooth(2.0, 7.5, rounded_box_sdf_arr(xx, yy, 152.0, -44.0, 10.5, 10.5, 5.4))
    m_obs = smooth(19.0, 25.0, np.hypot(xx + 172.0, yy - 386.0))
    m_iron = smooth(2.5, 8.5, im_yard_sdf_arr(xx, yy))
    m_hunter = smooth(2.0, 7.5, rounded_box_sdf_arr(xx, yy, 236.5, 101.5, 9.6, 11.2, 4.4))

    # East Bridge deck & abutments (X=58.5, Y=575.0)
    bridge_d = np.hypot(
        np.maximum(0.0, np.abs(xx - 58.5) - 11.5),
        np.maximum(0.0, np.abs(yy - 575.0) - 21.0),
    )
    m_bridge = smooth(0.5, 6.5, bridge_d)

    # Woodland ponds + East Stream / Emerald Lake
    m_pond = (1.0 - smooth(0.02, 0.45, pond_shore)) * (1.0 - smooth(0.0, 0.15, pond_1m))
    m_river = np.ones_like(xx, dtype=np.float32)
    rl_npz_path = RL_ROOT / "river_lake_fields.npz"
    if rl_npz_path.is_file():
        rl_npz = np.load(rl_npz_path)
        rl_x0, rl_y0 = int(rl_npz["rl_x0"]), int(rl_npz["rl_y0"])
        rl_sdf = rl_npz["actual_shore_sdf"].astype(np.float32)
        rh, rw = rl_sdf.shape
        iy_rl = np.round(yy - rl_y0).astype(np.int32)
        ix_rl = np.round(xx - rl_x0).astype(np.int32)
        in_rl = (iy_rl >= 0) & (iy_rl < rh) & (ix_rl >= 0) & (ix_rl < rw)
        sdf_grid = np.full_like(xx, 99.0, dtype=np.float32)
        sdf_grid[in_rl] = rl_sdf[iy_rl[in_rl], ix_rl[in_rl]]
        m_river = smooth(3.0, 8.5, sdf_grid)

    # Plains seam protection (0.00 cm for Y >= 694 m -> 0.00 cm at Y=704 m!)
    m_plains = 1.0 - smooth(684.0, 694.0, yy)

    # Native Landscape [-252..+252] border protection (0.00 cm within 2.5 m of all 4 edges!)
    in_x_ls = (xx >= -260.0) & (xx <= 260.0)
    in_y_ls = (yy >= -260.0) & (yy <= 260.0)
    dx_b = np.where(in_y_ls, np.abs(np.abs(xx) - 252.0), 999.0)
    dy_b = np.where(in_x_ls, np.abs(np.abs(yy) - 252.0), 999.0)
    m_ls_border = smooth(2.5, 7.0, np.minimum(dx_b, dy_b))

    # Protect standing & harvest trees (never raise/sink ground under any tree trunk!)
    tree_xy = []
    for fn in ("study_trees.f32",):
        fp = HL_TER / "Grass" / fn
        if fp.is_file():
            arr = np.fromfile(fp, "<f4").reshape(-1, 3)
            tree_xy.append(arr[:, :2])
    ht_fp = HL_TER / "Grass/harvest-trees.f32"
    if ht_fp.is_file():
        ht = np.fromfile(ht_fp, "<f4").reshape(-1, 3)
        tree_xy.append(ht[:, :2] * 0.01)
    if tree_xy:
        all_trees = np.vstack(tree_xy)
        t_dist = cKDTree(all_trees).query(np.column_stack((xx.ravel(), yy.ravel())))[0].reshape(xx.shape).astype(np.float32)
        m_trees = smooth(1.2, 2.8, t_dist)
    else:
        all_trees = np.zeros((0, 2), dtype=np.float32)
        m_trees = np.ones_like(xx, dtype=np.float32)

    safe_mask = (
        m_village * m_quarry * m_lumber * m_witch * m_obs * m_iron * m_hunter
        * m_bridge * m_pond * m_river * m_plains * m_ls_border * m_trees
    )

    # =========================================================================
    # 2. MULTI-OCTAVE ORGANIC ROADBED RELIEF (TWIN RUTS + CROWN + ROLL + SWALE)
    # =========================================================================
    gy0, gx0 = np.gradient(gaussian_filter(z0_m, 1.3))
    slope_1m = np.hypot(gx0, gy0)

    n_undul = warped_noise(rng, xx, yy, 13.0, 2.8, ((18.0, 0.48), (8.2, 0.34), (3.8, 0.18)))
    n_wear = warped_noise(rng, xx, yy, 11.0, 2.2, ((15.0, 0.48), (6.4, 0.34), (2.6, 0.18)))
    n_lat = fbm_field(rng, xx, yy, [(16.0, 0.65), (7.0, 0.35)])
    n_edge = warped_noise(rng, xx + 41.3, yy - 17.9, 8.5, 1.9, ((10.0, 0.50), (4.5, 0.32), (2.2, 0.18)))

    delta_acc = np.zeros_like(z0_m, dtype=np.float32)
    weight_acc = np.zeros_like(z0_m, dtype=np.float32)
    road_stats = {}

    for rname, mul in ROADS_RELIEF:
        csv_p = HL_TER / f"{rname}-road.csv"
        if not csv_p.is_file():
            continue
        pts, sta, tang, curv = load_road(HL_TER, rname)
        dist, lat, s, tx, ty, kcurv, total_len = road_coords(pts, sta, tang, curv, xx, yy)
        end_fade = smooth(0.0, 6.5, s) * smooth(0.0, 6.5, total_len - s)

        # Strictly confined to roadbed + immediate verge shoulder (0.00 cm by dist >= 4.2 m!)
        corridor = (1.0 - smooth(2.6, 4.2, dist)) * end_fade

        # Twin wheel-rut troughs (at +/-0.92 m gauge, 1m Nyquist-clean!) + organic lateral weave
        lat_sh = lat - 0.18 * n_lat
        rut_l = np.exp(-((lat_sh - 0.92) / 0.54) ** 2)
        rut_r = np.exp(-((lat_sh + 0.92) / 0.54) ** 2)
        # Outer curve wheel cuts deeper than inner curve wheel!
        outer_l = 1.0 + 0.32 * np.clip(-kcurv * 15.0, -0.30, 0.85)
        outer_r = 1.0 + 0.32 * np.clip(kcurv * 15.0, -0.30, 0.85)
        wear_amp = np.clip(0.76 + 0.30 * n_wear, 0.38, 1.28)
        # Reduce rutting gently on very steep grades so climbing remains smooth
        grade_ease = 1.0 - 0.35 * smooth(0.14, 0.28, slope_1m)
        rut_carve = -0.072 * mul * wear_amp * grade_ease * (rut_l * outer_l + rut_r * outer_r)

        # Raised center crown dome (+3.8..+4.6 cm between twin ruts -> crisp 11-13 cm peak-to-trough profile!)
        crown_lift = 0.044 * mul * np.exp(-(lat_sh / 0.54) ** 2) * np.clip(0.88 - 0.26 * n_wear, 0.45, 1.15)

        # Longitudinal organic roadbed roll (breaks flat CAD ribbon feel over 6-14 m waves)
        bed_mask = 1.0 - smooth(1.9, 3.3, dist)
        bed_roll = 0.042 * mul * n_undul * bed_mask

        # Gentle uphill cut-bank drainage swale + subtle outer verge earth/gravel lip (2.2..3.6 m)
        cross_s = (-ty * gx0 + tx * gy0)
        uphill_s = np.sign(cross_s)
        is_cut = smooth(0.08, 0.26, np.abs(cross_s))
        swale = -0.048 * mul * is_cut * np.exp(-((lat - uphill_s * 2.55) / 0.72) ** 2)
        verge_lip = 0.028 * mul * np.exp(-((np.abs(lat) - 2.65) / 0.65) ** 2) * np.clip(0.65 + 0.45 * n_edge, 0.15, 1.25) * (1.0 - 0.7 * cliff)

        local_d = (rut_carve + crown_lift + bed_roll + swale + verge_lip) * corridor
        delta_acc += local_d * corridor
        weight_acc += corridor

        # Per-road diagnostic preview
        mask_r = (corridor * safe_mask) > 0.15
        if np.any(mask_r):
            d_cm = local_d[mask_r] * safe_mask[mask_r] * 100.0
            road_stats[rname] = {
                "mul": mul,
                "cells": int(mask_r.sum()),
                "min_cm": round(float(d_cm.min()), 2),
                "max_cm": round(float(d_cm.max()), 2),
                "p95_abs_cm": round(float(np.percentile(np.abs(d_cm), 95)), 2),
            }

    raw_delta_m = (delta_acc / np.maximum(1.0, weight_acc)) * safe_mask
    # Smooth soft-clamp in cm: rideable & walkable ([-11, +8] cm), exact 0 outside mask
    delta_cm_f = np.where(
        raw_delta_m >= 0.0,
        8.0 * np.tanh((raw_delta_m * 100.0) / 8.0),
        11.0 * np.tanh((raw_delta_m * 100.0) / 11.0),
    )
    delta_cm = np.rint(delta_cm_f).astype("<i2")
    delta_cm[safe_mask < 0.02] = 0

    # Hard-enforce exact 0 cm on ALL 4 Landscape borders (|X|=252 or |Y|=252) & Plains Y>=694
    ix_ls0, iy_ls0 = -252 - int(WEST), -252 - int(SOUTH)
    ls_slice = delta_cm[iy_ls0:iy_ls0 + 505, ix_ls0:ix_ls0 + 505]
    ls_slice[0, :] = 0
    ls_slice[-1, :] = 0
    ls_slice[:, 0] = 0
    ls_slice[:, -1] = 0
    delta_cm[yy >= 694.0] = 0

    z_new_cm = (z0_cm.astype(np.int32) + delta_cm.astype(np.int32)).astype("<i2")
    z_new_cm.tofile(OUT_TER / "region.i16")
    delta_cm.tofile(OUT_TER / "road-relief-r58-delta.i16")

    # Compose additive 505x505 Landscape edit layer delta: existing cliff-landscape-delta + new interior road delta!
    cliff_ls_old = np.fromfile(HL_TER / "cliff-landscape-delta.i16", "<i2").reshape(505, 505)
    road_ls_delta = delta_cm[iy_ls0:iy_ls0 + 505, ix_ls0:ix_ls0 + 505].copy()
    cliff_plus_road_ls = (cliff_ls_old.astype(np.int32) + road_ls_delta.astype(np.int32)).astype("<i2")
    cliff_plus_road_ls.tofile(OUT_TER / "cliff-plus-road-r58-delta.i16")
    road_ls_delta.tofile(OUT_TER / "road-relief-r58-landscape-delta.i16")

    # Re-seat existing HunterLodge meadow-fine.f32 onto updated z_new_cm (preserves 100% of outpost grass pruning!)
    fine = np.fromfile(HL_TER / "meadow-fine.f32", "<f4").reshape(-1, 8).copy()
    fpx, fpy = fine[:, 0] * 0.01, fine[:, 1] * 0.01
    dz_fine = grid_at(delta_cm.astype(np.float32), fpx, fpy)
    moved = np.abs(dz_fine) > 0.05
    if np.any(moved):
        z_new_f = z_new_cm.astype(np.float32)
        mpx, mpy = fpx[moved], fpy[moved]
        center = meadow_surface(z_new_f, mpx, mpy)
        fgx = (meadow_surface(z_new_f, mpx + 0.12, mpy) - meadow_surface(z_new_f, mpx - 0.12, mpy)) / 24.0
        fgy = (meadow_surface(z_new_f, mpx, mpy + 0.12) - meadow_surface(z_new_f, mpx, mpy - 0.12)) / 24.0
        fine[moved, 2] += dz_fine[moved]
        fine[moved, 4] = fgx
        fine[moved, 5] = fgy
    fine.astype("<f4").tofile(OUT_TER / "meadow-fine.f32")

    # =========================================================================
    # 3. RIGOROUS ZERO-DRIFT SAFETY AUDIT
    # =========================================================================
    border_max = int(max(
        np.abs(road_ls_delta[0, :]).max(),
        np.abs(road_ls_delta[-1, :]).max(),
        np.abs(road_ls_delta[:, 0]).max(),
        np.abs(road_ls_delta[:, -1]).max(),
    ))
    plains_max = int(np.abs(delta_cm[yy >= 694.0]).max())
    village_max = int(np.abs(delta_cm[m_village < 0.005]).max()) if np.any(m_village < 0.005) else 0
    quarry_max = int(np.abs(delta_cm[quarry_u8 > 0.70]).max()) if np.any(quarry_u8 > 0.70) else 0
    lumber_max = int(np.abs(delta_cm[rounded_box_sdf_arr(xx, yy, 154.0, 62.0, 17.5, 13.5, 7.2) < 1.5]).max())
    witch_max = int(np.abs(delta_cm[rounded_box_sdf_arr(xx, yy, 152.0, -44.0, 10.5, 10.5, 5.4) < 1.5]).max())
    obs_max = int(np.abs(delta_cm[np.hypot(xx + 172.0, yy - 386.0) < 18.5]).max())
    iron_max = int(np.abs(delta_cm[im_yard_sdf_arr(xx, yy) < 2.0]).max())
    hunter_max = int(np.abs(delta_cm[rounded_box_sdf_arr(xx, yy, 236.5, 101.5, 9.6, 11.2, 4.4) < 1.5]).max())
    bridge_max = int(np.abs(delta_cm[bridge_d < 0.5]).max())
    water_max = int(np.abs(delta_cm[(m_pond < 0.005) | (m_river < 0.005)]).max())

    tree_max = 0
    if len(all_trees):
        tix = np.clip(np.round(all_trees[:, 0] - int(WEST)).astype(np.int32), 0, 1024)
        tiy = np.clip(np.round(all_trees[:, 1] - int(SOUTH)).astype(np.int32), 0, 1024)
        tree_max = int(np.abs(delta_cm[tiy, tix]).max())

    audit = {
        "batch": "RoadVerge-R58-PlanB",
        "seed": SEED,
        "nonzero_cells_total": int((delta_cm != 0).sum()),
        "nonzero_cells_inside_ls": int((road_ls_delta != 0).sum()),
        "delta_min_cm": int(delta_cm.min()),
        "delta_max_cm": int(delta_cm.max()),
        "ls_border_max_delta_cm": border_max,
        "plains_seam_max_delta_cm": plains_max,
        "compounds_max_delta_cm": {
            "village": village_max,
            "quarry": quarry_max,
            "lumber_mill": lumber_max,
            "witch_hut": witch_max,
            "observatory": obs_max,
            "iron_mine": iron_max,
            "hunter_lodge": hunter_max,
        },
        "bridge_max_delta_cm": bridge_max,
        "water_max_delta_cm": water_max,
        "trees_max_delta_cm": tree_max,
        "per_road": road_stats,
        "all_safety_gates_clear": (
            border_max == 0 and plains_max == 0 and bridge_max == 0 and water_max == 0
            and max(village_max, quarry_max, lumber_max, witch_max, obs_max, iron_max, hunter_max) == 0
            and tree_max == 0
        ),
    }
    (OUT_TER / "road-relief-r58-audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print("PLAN_B_ROAD_RELIEF_OK:", json.dumps(audit, indent=2))
    if not audit["all_safety_gates_clear"]:
        raise RuntimeError(f"Safety gate violation in Plan B road relief: {audit}")
    return audit


if __name__ == "__main__":
    prepare_relief()
