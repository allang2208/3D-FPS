"""Prepare QuarryLakeSlope-R59 organic lake-conforming terrain heightmap, slopes, cliff/meadow/shore
shader fields, updated cliff ledge sites, near-grass & fine-meadow Z re-projection for White Cliffs Quarry
& Emerald Lake west flank.

Built non-destructively on top of the authoritative RoadVerge-R58 Terrain baseline:
  - Eliminates the unnatural ruler-straight N-S East embankment (Y ~ 360..398 m), ruler-straight E-W
    South embankment (X ~ -555..-590 m), and sharp 90-degree SE box corner around (-564, 370).
  - Reshapes both flanks via boundary-pinned harmonic/biharmonic relaxation coupled to Emerald Lake's
    actual scalloped western shoreline (RiverLake-R1 `actual_shore_sdf`) + multi-scale geological
    hillside spurs, drainage swales, and gentle concave foothill easing (12-26 deg natural slopes).
  - Strictly preserves 0.00 cm terrain delta on:
      * ALL 3,691 L_ForestQuarry instances (solid & detail) + QuarryCamp-R2 + QuarryCavern + quarry-clear.u8
      * ALL quarry-road.csv & RoadVerge-R58 RoadLandscape points
      * Emerald Lake shoreline & water basin (actual_shore_sdf <= 3.0 m)
      * Native Landscape L_ForestPathForest ([-252..+252]) and all 60 tiles outside {00_04, 01_04, 00_05, 01_05}
      * Map south border (X <= -618 m)
  - Synchronizes cliff-mask.u8, T_CliffField.png, T_ContinuousMeadowField.png, T_RiverLakeShoreField.png
    (bank_rock_exp alpha channel), ledge-sites.bin, Grass/near_grass.u8, and meadow-fine.f32.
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
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter, map_coordinates, maximum_filter
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

FOREST_TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(FOREST_TOOLS))

from continuous_meadow import surface as ground_surface_cm
from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, warped_noise

WEST = int(WEST)    # -624
SOUTH = int(SOUTH)  # -320
SEED = 2026121659

# Upstream authoritative sources (never modified in place)
R58_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
R58_TER = R58_ROOT / "Terrain"
HL_HILLS_THEME = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild/Themes/HillsLandscape")
SS_RL_THEME = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/StreamStones-R1/Themes/RiverLakeLandscape")
RL_NPZ = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1/river_lake_fields.npz")
QUARRY_CSV = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/quarry.csv")
R33_NEAR_GRASS = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageLoessReview-R33/Grass/near_grass.u8")
TALUS_HILLS_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/CliffTalus-R36/HillsLandscape/Rocks")

# New R59 output roots
OUT_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryLakeSlope-R59")
OUT_REVIEWS = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryLakeSlope-R59")

# Strict 4-tile edit window inside SM_ForestGround_{00_04, 01_04, 00_05, 01_05}:
#   IX in {0, 1} => X in [-624..-368]; IY in {4, 5} => Y in [192..448]
WIN_X0, WIN_X1 = -622, -370   # 2 m+ buffer inside tile borders (X=-624 and X=-368)
WIN_Y0, WIN_Y1 = 196, 426     # 4 m+ buffer inside tile border Y=192; lake covers Y>420
LAKE_WATER_Z_M = -7.60


def solve_harmonic_surface(z_init: np.ndarray, pinned: np.ndarray, weight_orig: np.ndarray | None = None) -> np.ndarray:
    """Solve 2D discrete Laplace equation (with optional gentle fidelity weight) on a small 2D patch.
    Pinned pixels hold their exact z_init values; free pixels smoothly interpolate across the domain.
    """
    h, w = z_init.shape
    n = h * w
    idx = np.arange(n, dtype=np.int32).reshape(h, w)
    pin_flat = pinned.ravel()
    free_mask = ~pin_flat

    # Build sparse linear system A * z = b
    rows, cols, vals = [], [], []
    b = np.zeros(n, dtype=np.float64)

    # Pinned equations: z_i = z_init_i
    p_idx = np.where(pin_flat)[0]
    rows.append(p_idx)
    cols.append(p_idx)
    vals.append(np.ones(len(p_idx), dtype=np.float64))
    b[p_idx] = z_init.ravel()[p_idx]

    # Free equations: 4*z_i - (z_L + z_R + z_U + z_D) + lam*(z_i - z_init_i) = 0
    # Include 8-neighbor isotropic stencil (4*cardinal + 1*diagonal = 20*center) for circularly isotropic contours!
    f_y, f_x = np.where(~pinned)
    f_idx = idx[f_y, f_x]
    diag_w = np.zeros(len(f_idx), dtype=np.float64)

    neighbors = [
        (-1, 0, 4.0), (1, 0, 4.0), (0, -1, 4.0), (0, 1, 4.0),
        (-1, -1, 1.0), (-1, 1, 1.0), (1, -1, 1.0), (1, 1, 1.0),
    ]
    for dy, dx, wt in neighbors:
        ny = f_y + dy
        nx = f_x + dx
        ok = (ny >= 0) & (ny < h) & (nx >= 0) & (nx < w)
        src_i = f_idx[ok]
        dst_i = idx[ny[ok], nx[ok]]
        rows.append(src_i)
        cols.append(dst_i)
        vals.append(np.full(len(src_i), -wt, dtype=np.float64))
        diag_w[ok] += wt

    if weight_orig is not None:
        lam = weight_orig[f_y, f_x].astype(np.float64) * 20.0
        diag_w += lam
        b[f_idx] += lam * z_init[f_y, f_x]

    rows.append(f_idx)
    cols.append(f_idx)
    vals.append(diag_w)

    A = coo_matrix(
        (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
        shape=(n, n),
    ).tocsc()
    sol = spsolve(A, b)
    return sol.reshape(h, w).astype(np.float32)


def load_quarry_all_instances() -> tuple[np.ndarray, np.ndarray]:
    """Load ALL L_ForestQuarry solid (detail=0) and detail (detail=1) world XY coordinates (metres)."""
    solid_xy, detail_xy = [], []
    with QUARRY_CSV.open("r", newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            wx = -484.0 - float(r["y"]) * 0.01
            wy = 290.0 + float(r["x"]) * 0.01
            if int(r.get("detail", 0)) == 0:
                solid_xy.append((wx, wy))
            else:
                detail_xy.append((wx, wy))
    return np.array(solid_xy, dtype=np.float32), np.array(detail_xy, dtype=np.float32)


def build_quarry_lake_slope_r59():
    out_ter = OUT_SRC / "Terrain"
    out_grass = out_ter / "Grass"
    OUT_SRC.mkdir(parents=True, exist_ok=True)
    OUT_REVIEWS.mkdir(parents=True, exist_ok=True)

    # 1) Copy authoritative RoadVerge-R58 Terrain verbatim first (100% bit-identical outside our 4 tiles!)
    if out_ter.exists():
        shutil.rmtree(out_ter)
    shutil.copytree(R58_TER, out_ter)

    rng = np.random.default_rng(SEED)

    # Load full 1025x1025 grids
    z_orig_i16 = np.fromfile(out_ter / "region.i16", "<i2").reshape(SIDE, SIDE)
    z_orig_m = z_orig_i16.astype(np.float32) * 0.01
    qclear_u8 = np.fromfile(out_ter / "quarry-clear.u8", "u1").reshape(SIDE, SIDE)
    paint_rg8 = np.fromfile(out_ter / "paint.rg8", "u1").reshape(SIDE, SIDE, 2)
    cliff_orig_u8 = np.fromfile(out_ter / "cliff-mask.u8", "u1").reshape(SIDE, SIDE)
    cf_orig = np.asarray(Image.open(out_ter / "T_CliffField.png").convert("RGBA"))
    cm_orig = np.asarray(Image.open(out_ter / "T_ContinuousMeadowField.png").convert("RGBA"))
    rl_shore_tex_orig = np.asarray(Image.open(out_ter / "T_RiverLakeShoreField.png").convert("RGBA"))

    # Load Emerald Lake SDF & hydrology from RiverLake-R1 (rl_x0=-624, rl_y0=320, shape=(385, 1025))
    rl_npz = np.load(RL_NPZ)
    rl_y0 = int(rl_npz["rl_y0"])
    rl_sdf_sub = rl_npz["actual_shore_sdf"].astype(np.float32)
    # Expand shore SDF to full 1025x1025 grid (for Y < 320, extrapolate smoothly by distance to Y=320 + sdf at Y=320)
    full_shore_sdf = np.full((SIDE, SIDE), 999.0, dtype=np.float32)
    iy_rl0 = rl_y0 - SOUTH  # 320 - (-320) = 640
    full_shore_sdf[iy_rl0:, :] = rl_sdf_sub
    for j in range(iy_rl0 - 1, -1, -1):
        full_shore_sdf[j, :] = full_shore_sdf[j + 1, :] + 1.0

    # Local slice indices for [WIN_X0..WIN_X1], [WIN_Y0..WIN_Y1]
    ix0, ix1 = WIN_X0 - WEST, WIN_X1 - WEST + 1
    iy0, iy1 = WIN_Y0 - SOUTH, WIN_Y1 - SOUTH + 1
    h_w, w_w = iy1 - iy0, ix1 - ix0

    yy_full, xx_full = np.mgrid[SOUTH:SOUTH + SIDE, WEST:WEST + SIDE].astype(np.float32)
    wx = xx_full[iy0:iy1, ix0:ix1]
    wy = yy_full[iy0:iy1, ix0:ix1]
    z0 = z_orig_m[iy0:iy1, ix0:ix1].copy()
    sdf_w = full_shore_sdf[iy0:iy1, ix0:ix1]
    qclear_w = qclear_u8[iy0:iy1, ix0:ix1]

    # =========================================================================
    # 2) BUILD STRICT 0.00 CM PROTECTION (PINNED) MASK
    # =========================================================================
    solid_xy, detail_xy = load_quarry_all_instances()
    q_road_pts, _, _, _ = load_road(out_ter, "quarry")
    rd_pts = np.fromfile(R58_ROOT / "Themes/RoadLandscape/planting.bin", dtype=POINT)
    rd_xy_m = np.column_stack((rd_pts["x"] * 0.01, rd_pts["y"] * 0.01))
    rd_in = (rd_xy_m[:, 0] >= WIN_X0 - 20) & (rd_xy_m[:, 0] <= WIN_X1 + 20) & (rd_xy_m[:, 1] >= WIN_Y0 - 20) & (rd_xy_m[:, 1] <= WIN_Y1 + 20)
    rd_xy_loc = rd_xy_m[rd_in]

    flat_xy = np.column_stack((wx.ravel(), wy.ravel()))
    d_solid = cKDTree(solid_xy).query(flat_xy)[0].reshape(h_w, w_w).astype(np.float32)
    d_detail = cKDTree(detail_xy).query(flat_xy)[0].reshape(h_w, w_w).astype(np.float32)
    d_qroad = cKDTree(q_road_pts).query(flat_xy)[0].reshape(h_w, w_w).astype(np.float32)
    d_roadpcg = cKDTree(rd_xy_loc).query(flat_xy)[0].reshape(h_w, w_w).astype(np.float32) if len(rd_xy_loc) else np.full((h_w, w_w), 999.0, dtype=np.float32)

    # Quarry working core + props + road + cavern + camp
    qclear_dil = distance_transform_edt(qclear_w <= 5).astype(np.float32)
    quarry_core_lock = (
        (qclear_dil <= 5.0)
        | (d_solid <= 6.5)
        | (d_detail <= 3.5)
        | (d_qroad <= 12.0)
        | (d_roadpcg <= 7.0)
    )

    # Preserve the ENTIRE healthy NW/West outer flank of the West Quarry dome (already natural on map!):
    # Use a smooth organic curved dome boundary (NO sharp rectangular corner!) tightly hugging the
    # northwest crest of the West dome so the south flank (X < -518, Y < 280) has a full 80 m run to
    # slope gently into the southern lowland!
    d_west_crest = np.hypot((wx + 492.0) / 30.0, (wy - 246.0) / 34.0)
    west_dome_healthy = (
        ((wx >= -516.0) & (wy <= 316.0))
        | ((wx >= -532.0) & (wy <= 278.0) & (d_west_crest <= 1.0))
    )

    # Emerald Lake shoreline lock: exact 0.00 cm delta for actual_shore_sdf <= 3.0 m!
    lake_lock = sdf_w <= 3.0

    # Window border lock (ensures 0.00 cm delta on tile boundaries & map edge X <= -618!)
    border_lock = (
        (wx <= WIN_X0 + 4.0)   # X <= -618 (map south border)
        | (wx >= WIN_X1 - 4.0) # X >= -374 (strictly inside Tile IX=1, 6 m from -368 seam!)
        | (wy <= WIN_Y0 + 4.0) # Y <= 200 (strictly inside Tile IY=4, 8 m from 192 seam!)
        | (wy >= WIN_Y1 - 2.0)
    )

    # Smoothly protect the already-natural northern meadow/hill (X > -394, Y < 358) & far-west slope
    north_west_keep = (
        ((wx >= -394.0) & (wy <= 358.0))
        | ((wy <= 212.0) & (wx >= -540.0))
    )

    # Pinned mask for our harmonic solver
    pinned = quarry_core_lock | west_dome_healthy | lake_lock | border_lock | north_west_keep

    # Extra safety: verify NO Quarry solid/detail instance or QuarryRoad point is ever unpinned!
    assert np.all(pinned[d_solid <= 4.0]), "Solid quarry prop unpinned!"
    assert np.all(pinned[d_detail <= 2.5]), "Detail quarry prop unpinned!"
    assert np.all(pinned[d_qroad <= 10.0]), "Quarry road unpinned!"
    assert np.all(pinned[sdf_w <= 3.0]), "Lake shore unpinned!"

    # =========================================================================
    # 3) HARMONIC SHORELINE-COUPLED BASE + CONCAVE FOOTHILL + ORGANIC SCULPTING
    # =========================================================================
    # Soft-anchor ONLY the far-south rim (X < -604), far-west lowland (Y < 224 & z0 < -2), and
    # immediate lakeside bench (d_lake < 15 m & z0 < -3.0 m) so:
    #   - The East flank carves down cleanly from Y=320..358 to Emerald Lake (55-90 m run -> ~20-26 deg!)
    #   - The South flank spreads organically from X=-535 down to X=-606 (70 m run -> ~20-27 deg!)
    #     instead of cramming a 32 m drop into 40 m!
    d_lake = np.maximum(0.0, sdf_w - 3.0)
    is_south_edge_low = (1.0 - smooth(-614.0, -598.0, wx)) * (1.0 - smooth(-4.8, -1.8, z0))
    is_west_low = (1.0 - smooth(204.0, 226.0, wy)) * (1.0 - smooth(-4.5, -1.0, z0))
    is_shore_bench = (1.0 - smooth(3.0, 15.0, d_lake)) * (1.0 - smooth(-5.2, -1.8, z0))
    w_fidelity = (0.06 * is_south_edge_low + 0.08 * is_west_low + 0.035 * is_shore_bench).astype(np.float32)

    z_harm = solve_harmonic_surface(z0, pinned, weight_orig=w_fidelity)

    d_pin = distance_transform_edt(~pinned).astype(np.float32)
    env_free = smooth(0.0, 11.0, d_pin)
    env_soft = smooth(0.0, 17.0, d_pin)

    # Cap upward fill smoothly via softmin:
    #   - Near Emerald Lake shore (d_lake < 22 m) & far-west lowland (Y < 225): tight cap <= 1.5 m (zero fake shore cliffs!)
    #   - Along the broad southern foothill apron (X in [-598..-555], Y in [235..365]): allow up to 5.5 m gentle
    #     alluvial fan/spur apron so the 30 m Quarry backwall glides down gently over 65-75 m instead of a 38-deg wall!
    south_apron = smooth(225.0, 248.0, wy) * smooth(-608.0, -586.0, wx) * (1.0 - smooth(-560.0, -535.0, wx)) * smooth(12.0, 32.0, d_lake)
    max_fill = 1.2 + 1.4 * smooth(8.0, 26.0, d_lake) * smooth(-612.0, -592.0, wx) * smooth(212.0, 234.0, wy) + 4.2 * south_apron
    cap_hi = z0 + max_fill
    k_sm = 0.70
    diff_c = np.clip(k_sm * (cap_hi - z_harm), -30.0, 30.0)
    z_base = cap_hi - np.log1p(np.exp(diff_c)) / k_sm
    z_base = np.where(pinned, z0, z_base)

    # Concave-up foothill easing (Gilbert/Davis natural hillslope):
    # Gently pulls mid-lower flanks downward toward the lake & valley floor so slopes widen smoothly!
    h_lo, h_hi = -6.2, 30.0
    h_frac = np.clip((z_base - h_lo) / (h_hi - h_lo), 0.0, 1.0)
    lake_damp = smooth(0.0, 14.0, d_lake)
    south_damp = smooth(-616.0, -596.0, wx)
    west_damp = smooth(202.0, 224.0, wy)
    toe_damp = lake_damp * south_damp * west_damp
    # Stronger concave pull on East lakefront; gentler on South flank where we already spread the toe out!
    east_w = smooth(320.0, 355.0, wy)
    concave_amp = 1.4 + 1.5 * east_w
    concave_pull = -concave_amp * (h_frac ** 0.82) * ((1.0 - h_frac) ** 1.18) * 4.0 * env_free * toe_damp
    z_base = np.where(pinned, z0, z_base + concave_pull)

    # Broad biharmonic-like smoothing pass across unlocked interior to erase every pin-rim crease
    for sigma in (6.0, 4.5, 3.0, 2.0):
        sm = gaussian_filter(z_base, sigma=sigma)
        w_s = smooth(0.0, sigma * 1.7, d_pin) * (~pinned).astype(np.float32)
        z_base = z_base * (1.0 - w_s) + sm * w_s

    # Shoreline-coupled organic headland spurs & cove drainage swales:
    # Where Emerald Lake indents WEST (bay at X ~ -518, Y=403), draw a gentle concave valley inward;
    # Where Emerald Lake curves EAST (coves at X ~ -455 & X ~ -575), let a soft wooded shoulder nose out!
    sdf_broad = gaussian_filter(sdf_w, sigma=18.0)
    shore_curv = np.clip((sdf_w - sdf_broad) / 7.0, -1.0, 1.0)
    lake_band = smooth(3.0, 16.0, d_lake) * (1.0 - smooth(44.0, 82.0, d_lake))
    shore_coupled = 2.2 * shore_curv * lake_band * env_free

    # Multi-scale domain-warped geological hillside spurs & shallow radial swales:
    n_macro = warped_noise(rng, wx, wy, 26.0, 7.5, ((66.0, 0.50), (32.0, 0.34), (15.0, 0.16)))
    n_mid = warped_noise(rng, wx, wy, 12.0, 3.2, ((24.0, 0.55), (11.5, 0.30), (5.5, 0.15)))
    n_micro = fbm_field(rng, wx, wy, [(7.5, 0.58), (3.4, 0.42)])

    # Asymmetric mountain ridge fingers & curved valley draws along the South & SE flanks
    # (completely shatters the horizontal straight line south of Quarry pit!):
    #   - SW wooded ridge finger extending diagonally SSW to (-582, 246)
    #   - Curved central drainage hollow carving cleanly up toward (-562, 286)
    #   - SE rounded wooded headland ridge curving gently toward (-576, 336) above SW lake cove
    #   - East cove concave draw flowing toward Emerald Lake's X=-520 western bay
    sw_spur = 3.6 * np.exp(-(((wx + 576.0) / 24.0) ** 2 + ((wy - 246.0) / 22.0) ** 2))
    s_hollow = -3.4 * np.exp(-(((wx + 564.0) / 22.0) ** 2 + ((wy - 288.0) / 18.0) ** 2))
    se_spur = 3.2 * np.exp(-(((wx + 570.0) / 24.0) ** 2 + ((wy - 334.0) / 22.0) ** 2))
    se_cove_draw = -2.4 * np.exp(-(((wx + 526.0) / 24.0) ** 2 + ((wy - 368.0) / 20.0) ** 2))

    geomorph_relief = (
        (2.10 * n_macro + 0.85 * n_mid + 0.25 * n_micro) * env_free * (0.20 + 0.80 * toe_damp)
        + (sw_spur + s_hollow + se_spur + se_cove_draw) * env_soft * (0.25 + 0.75 * toe_damp)
        + shore_coupled
    )
    z_new = np.where(pinned, z0, z_base + geomorph_relief)

    # Enforce strict land floor (never lower any unlocked pixel below water+0.55m, and never lower
    # any lakeside shore pixel within sdf <= 6m or z0 <= -6.8m below its original height!)
    min_land_z = np.where((sdf_w <= 6.0) | (z0 <= -6.8), z0, LAKE_WATER_Z_M + 0.55)
    z_new = np.where(pinned, z0, np.maximum(z_new, min_land_z))

    # Iterative slope-aware diffusion ONLY on unlocked pixels > 21 deg so BOTH East & South flanks
    # settle into natural, walkable 14-27 deg woodland hills!
    free_f = (~pinned).astype(np.float32)
    near_pin_allow = smooth(0.0, 2.0, d_pin) * free_f
    for it in range(60):
        gy_t, gx_t = np.gradient(z_new)
        slp_t = np.degrees(np.arctan(np.hypot(gx_t, gy_t)))
        excess = smooth(20.0, 28.5, slp_t) * near_pin_allow
        if excess.max() < 0.02:
            break
        diff_w = np.clip(gaussian_filter(excess, sigma=2.5) * 1.25, 0.0, 0.82) * near_pin_allow
        z_sm = gaussian_filter(z_new, sigma=2.1)
        z_new = z_new * (1.0 - diff_w) + z_sm * diff_w
        z_new = np.where(pinned, z0, np.maximum(z_new, min_land_z))

    # Restore crisp micro-terrain organic texture (0.22 m natural forest floor undulation) after slope smoothing
    z_new = np.where(
        pinned,
        z0,
        np.maximum(z_new + 0.24 * n_micro * env_free * toe_damp, min_land_z),
    )

    # Final exact pin guarantee (0.00 cm drift on EVERY locked pixel!)
    z_new = np.where(pinned, z0, z_new)

    # Write back to full 1025x1025 region.i16
    z_full_new_m = z_orig_m.copy()
    z_full_new_m[iy0:iy1, ix0:ix1] = z_new
    z_full_new_i16 = np.rint(z_full_new_m * 100.0).astype("<i2")
    # Guarantee bit-identical int16 on every pinned pixel and outside window!
    pin_full = np.ones((SIDE, SIDE), dtype=bool)
    pin_full[iy0:iy1, ix0:ix1] = pinned
    z_full_new_i16 = np.where(pin_full, z_orig_i16, z_full_new_i16)
    z_full_new_i16.tofile(out_ter / "region.i16")

    delta_cm = (z_full_new_i16.astype(np.int32) - z_orig_i16.astype(np.int32))
    z_final_m = z_full_new_i16.astype(np.float32) * 0.01

    # =========================================================================
    # 4) SYNCHRONIZE ALL DERIVED TERRAIN FIELDS (STRICTLY INSIDE MODIFIED ZONE!)
    # =========================================================================
    gy_new, gx_new = np.gradient(z_final_m)
    grade_new = np.hypot(gx_new, gy_new)
    slope_new_deg = np.degrees(np.arctan(grade_new))
    gy_old, gx_old = np.gradient(z_orig_m)
    slope_old_deg = np.degrees(np.arctan(np.hypot(gx_old, gy_old)))

    # Smooth blend mask covering ONLY modified pixels + 4 m gradient halo (0 everywhere outside!)
    changed_mask = delta_cm != 0
    dist_changed = distance_transform_edt(~changed_mask).astype(np.float32)
    field_edit_w = (1.0 - smooth(0.5, 5.5, dist_changed)).astype(np.float32)
    # Keep Quarry core rock walls & Lake waterline 100% untouched in shader fields too!
    core_keep_full = np.zeros((SIDE, SIDE), dtype=bool)
    core_keep_full[iy0:iy1, ix0:ix1] = quarry_core_lock | lake_lock | border_lock
    field_edit_w *= smooth(0.0, 3.0, distance_transform_edt(~core_keep_full).astype(np.float32))

    # --- 4A) cliff-mask.u8 & T_CliffField.png (1024x1024 RGBA: R=exposure, G=nx, B=ny) ---
    # Recompute hillside rock exposure inside modified zone matching prepare_cliff_exposure.py (onset 36 deg, 11 deg band)
    z_sm_105 = gaussian_filter(z_final_m, sigma=1.05)
    sy_105, sx_105 = np.gradient(z_sm_105)
    slp_105_deg = np.degrees(np.arctan(np.hypot(sx_105, sy_105)))

    n_cl_broad = gaussian_filter(rng.standard_normal((SIDE, SIDE)).astype(np.float32), 9.0)
    n_cl_broad = np.clip((n_cl_broad - n_cl_broad.mean()) / max(n_cl_broad.std(), 1e-5), -2.0, 2.0)
    n_cl_grain = gaussian_filter(rng.standard_normal((SIDE, SIDE)).astype(np.float32), 2.3)
    n_cl_grain = np.clip((n_cl_grain - n_cl_grain.mean()) / max(n_cl_grain.std(), 1e-5), -2.0, 2.0)

    start_deg = 35.5 + 1.65 * n_cl_broad + 1.15 * n_cl_grain
    cl_recomp = smooth(start_deg, start_deg + 11.0, slp_105_deg)
    # Suppress rock exposure near lake shore (sdf <= 5m) and on gentle slopes (<29 deg)
    cl_recomp *= smooth(3.0, 8.0, full_shore_sdf)
    cl_old_f = cliff_orig_u8.astype(np.float32) / 255.0
    cl_new_f = cl_old_f * (1.0 - field_edit_w) + cl_recomp * field_edit_w
    cliff_new_u8 = np.rint(cl_new_f.clip(0.0, 1.0) * 255.0).astype("u1")
    cliff_new_u8.tofile(out_ter / "cliff-mask.u8")

    # T_CliffField.png (1024x1024) — update BOTH R (exposure) and G/B (encoded smooth world normal XY) on changed area!
    z_sm_13 = gaussian_filter(z_final_m, sigma=1.3)
    gy_13, gx_13 = np.gradient(z_sm_13)
    inv_n = 1.0 / np.sqrt(gx_13 * gx_13 + gy_13 * gy_13 + 1.0)
    nx_1025 = 0.5 - 0.5 * gx_13 * inv_n
    ny_1025 = 0.5 - 0.5 * gy_13 * inv_n
    cf_1024_r = 0.25 * (cl_new_f[:-1, :-1] + cl_new_f[1:, :-1] + cl_new_f[:-1, 1:] + cl_new_f[1:, 1:])
    cf_1024_g = 0.25 * (nx_1025[:-1, :-1] + nx_1025[1:, :-1] + nx_1025[:-1, 1:] + nx_1025[1:, 1:])
    cf_1024_b = 0.25 * (ny_1025[:-1, :-1] + ny_1025[1:, :-1] + ny_1025[:-1, 1:] + ny_1025[1:, 1:])
    # Smoothly update normals wherever height or gradient changed (dist_changed < 5m), bit-identical elsewhere!
    norm_w_1024 = (1.0 - smooth(1.0, 5.0, dist_changed[:-1, :-1])).astype(np.float32)
    cf_new = cf_orig.copy()
    cf_new[..., 0] = np.rint(
        (cf_orig[..., 0].astype(np.float32) / 255.0 * (1.0 - norm_w_1024) + cf_1024_r * norm_w_1024).clip(0.0, 1.0) * 255.0
    ).astype("u1")
    cf_new[..., 1] = np.rint(
        (cf_orig[..., 1].astype(np.float32) / 255.0 * (1.0 - norm_w_1024) + cf_1024_g * norm_w_1024).clip(0.0, 1.0) * 255.0
    ).astype("u1")
    cf_new[..., 2] = np.rint(
        (cf_orig[..., 2].astype(np.float32) / 255.0 * (1.0 - norm_w_1024) + cf_1024_b * norm_w_1024).clip(0.0, 1.0) * 255.0
    ).astype("u1")
    Image.fromarray(cf_new).save(out_ter / "T_CliffField.png")

    # --- 4B) T_ContinuousMeadowField.png (1024x1024 RGBA: R = grass habitat!) ---
    # Reclaim lush meadow grass on reshaped gentler slopes (matching prepare_quarry_perimeter_r3.py formula!)
    dirt_1025 = paint_rg8[:, :, 0].astype(np.float32) / 255.0
    pond_wet = np.fromfile(out_grass / "pond_wet.u8", "u1").reshape(4097, 4097)
    pond_1m = maximum_filter(pond_wet, size=5)[::4, ::4].astype(np.float32) / 255.0
    pond_shore = np.fromfile(out_grass / "pond_shore.u8", "u1").reshape(SIDE, SIDE).astype(np.float32) / 255.0
    qclear_f = qclear_u8.astype(np.float32) / 255.0
    hab_1025 = (
        (1.0 - smooth(0.10, 0.68, dirt_1025))
        * (1.0 - pond_1m)
        * (1.0 - qclear_f)
        * (1.0 - smooth(1.90, 2.85, grade_new))
        * (1.0 - 0.77 * pond_shore)
        * smooth(1.0, 5.5, full_shore_sdf)
    )
    hab_1024 = 0.25 * (hab_1025[:-1, :-1] + hab_1025[1:, :-1] + hab_1025[:-1, 1:] + hab_1025[1:, 1:])
    cm_w_1024 = field_edit_w[:-1, :-1]
    cm_new = cm_orig.copy()
    cm_r_old = cm_orig[..., 0].astype(np.float32) / 255.0
    cm_new[..., 0] = np.rint((cm_r_old * (1.0 - cm_w_1024) + hab_1024 * cm_w_1024).clip(0.0, 1.0) * 255.0).astype("u1")
    Image.fromarray(cm_new).save(out_ter / "T_ContinuousMeadowField.png")

    # --- 4C) T_RiverLakeShoreField.png (1024x1024 RGBA covering X in [-624..400], Y in [320..704]; A = bank_rock_exp!) ---
    # Clear any old straight-wall bank_rock_exp pixels in the reshaped hillside zone (where sdf > 4.0 m)
    # while keeping sdf <= 3.5 m 100% bit-identical!
    rl_tex_new = rl_shore_tex_orig.copy()
    h_t, w_t = rl_tex_new.shape[:2]
    ty_grid = rl_y0 + (np.arange(h_t, dtype=np.float32) + 0.5) * (384.0 / h_t)
    tx_grid = WEST + (np.arange(w_t, dtype=np.float32) + 0.5) * (1024.0 / w_t)
    txx, tyy = np.meshgrid(tx_grid, ty_grid)
    slp_t = grid_at(slope_new_deg, txx, tyy)
    sdf_t = grid_at(full_shore_sdf, txx, tyy)
    fw_t = grid_at(field_edit_w, txx, tyy) * smooth(3.5, 8.5, sdf_t)
    old_br = rl_shore_tex_orig[..., 3].astype(np.float32) / 255.0
    new_br_target = smooth(28.0, 39.0, slp_t) * (1.0 - smooth(12.0, 28.0, sdf_t)) * old_br
    rl_tex_new[..., 3] = np.rint((old_br * (1.0 - fw_t) + new_br_target * fw_t).clip(0.0, 1.0) * 255.0).astype("u1")
    Image.fromarray(rl_tex_new).save(out_ter / "T_RiverLakeShoreField.png")

    # --- 4D) ledge-sites.bin: prune obsolete straight-wall ledges whose new cliff exposure < 0.30 ---
    ledge_dt = np.dtype([("x", "<f4"), ("y", "<f4"), ("yaw", "<f4"), ("scale", "<f4"), ("road", "<i4")])
    ledges_orig = np.fromfile(out_ter / "ledge-sites.bin", dtype=ledge_dt)
    lx_m = ledges_orig["x"] * 0.01
    ly_m = ledges_orig["y"] * 0.01
    in_mod = grid_at(field_edit_w, lx_m, ly_m) > 0.15
    new_cl_at_l = grid_at(cl_new_f, lx_m, ly_m)
    keep_ledge = (~in_mod) | (new_cl_at_l >= 0.30)
    ledges_new = ledges_orig[keep_ledge]
    ledges_new.tofile(out_ter / "ledge-sites.bin")
    pruned_ledges = int((~keep_ledge).sum())

    # --- 4E) meadow-fine.f32: re-project Z onto z_full_new_i16 (exact ground surface!) ---
    fine = np.fromfile(out_ter / "meadow-fine.f32", "<f4").reshape(-1, 8)
    px_m, py_m = fine[:, 0] * 0.01, fine[:, 1] * 0.01
    dz_fine = ground_surface_cm(z_full_new_i16, px_m, py_m) - ground_surface_cm(z_orig_i16, px_m, py_m)
    fine[:, 2] += dz_fine
    # Thin fine meadow only where NEW cliff exposure rose > 0.30 (never touch untouched zones)
    cl_fine_new = grid_at(cl_new_f, px_m, py_m)
    in_mod_fine = grid_at(field_edit_w, px_m, py_m) > 0.15
    fine_keep = (~in_mod_fine) | (cl_fine_new < 0.35) | (rng.random(len(fine)) >= smooth(0.30, 0.88, cl_fine_new))
    fine_out = fine[fine_keep]
    fine_out.tofile(out_ter / "meadow-fine.f32")
    fine_moved = int((np.abs(dz_fine) > 0.5).sum())

    # --- 4F) Grass/near_grass.u8: restore pre-cliff lush meadow density on softened slopes, then thin by new cliff ---
    ng = np.fromfile(out_grass / "near_grass.u8", "u1").reshape(TILES, TILES, ROWS, COLS)
    ng_r33 = np.fromfile(R33_NEAR_GRASS, "u1").reshape(TILES, TILES, ROWS, COLS) if R33_NEAR_GRASS.is_file() else None
    jj, ii = np.indices((ROWS, COLS), dtype="u4")
    ng_restored = 0
    ng_thinned = 0
    for tj in range(TILES):
        for ti in range(TILES):
            if field_edit_w[tj * 16:(tj + 1) * 16 + 1, ti * 16:(ti + 1) * 16 + 1].max() < 0.05:
                continue
            ids = ((tj * TILES + ti) * ROWS + jj) * COLS + ii
            h = site_hash(ids)
            gx = WEST + CELL * (ti + (ii + 0.25 + 0.5 * (jj % 2) + ((h & 255) / 255.0 - 0.5) * 0.20) / COLS)
            gy = SOUTH + CELL * (tj + (jj + 0.5 + (((h >> 8) & 255) / 255.0 - 0.5) * 0.20) / ROWS)
            ew = grid_at(field_edit_w, gx, gy)
            cl_v = grid_at(cl_new_f, gx, gy)
            # First restore from R33 (pre-cliff-thinning) where old straight cliff became gentle green meadow!
            if ng_r33 is not None:
                sdf_g = grid_at(full_shore_sdf, gx, gy)
                qc_g = grid_at(qclear_f, gx, gy)
                restore = (ew > 0.15) & (ng[tj, ti] == 0) & (ng_r33[tj, ti] != 0) & (cl_v < 0.30) & (sdf_g > 4.5) & (qc_g < 0.05)
                ng_restored += int(restore.sum())
                ng[tj, ti][restore] = ng_r33[tj, ti][restore]
            # Then thin wherever new cliff > 0.30
            if cl_new_f[tj * 16:(tj + 1) * 16 + 1, ti * 16:(ti + 1) * 16 + 1].max() >= 0.30:
                rem = (ng[tj, ti] != 0) & ((site_hash(ids + np.uint32(541)) & 65535) / 65536.0 < smooth(0.30, 0.88, cl_v))
                ng_thinned += int(rem.sum())
                ng[tj, ti][rem] = 0
    ng.tofile(out_grass / "near_grass.u8")

    # --- 4G) Prune orphaned HillsLandscape talus fans where old straight-wall cliffs were smoothed away ---
    talus_out_dir = OUT_SRC / "Themes/HillsLandscape/Rocks"
    talus_out_dir.mkdir(parents=True, exist_ok=True)
    talus_dt = np.dtype([("x", "<f4"), ("y", "<f4"), ("yaw", "<f4"), ("scale", "<f4"), ("flags", "<u4")])
    talus_orig = np.fromfile(TALUS_HILLS_DIR / "talus-sites.bin", dtype=talus_dt)
    tx_m = talus_orig["x"] * 0.01
    ty_m = talus_orig["y"] * 0.01
    # Check max cliff exposure within 8 m radius (talus sits at downhill toe of cliffs)
    cl_dil8 = maximum_filter(cl_new_f, size=17)
    t_in_mod = grid_at(field_edit_w, tx_m, ty_m) > 0.12
    t_keep = (~t_in_mod) | (grid_at(cl_dil8, tx_m, ty_m) >= 0.35)
    talus_new = talus_orig[t_keep]
    talus_new.tofile(talus_out_dir / "talus-sites.bin")
    (talus_out_dir / "theme.id").write_text("HillsLandscape\n", encoding="utf-8")
    talus_pruned = int((~t_keep).sum())

    # =========================================================================
    # 5) STRICT SAFETY & ZERO-DRIFT AUDIT
    # =========================================================================
    def max_abs_delta_at_pts(pts_xy: np.ndarray) -> float:
        if len(pts_xy) == 0:
            return 0.0
        ix = np.clip(np.rint(pts_xy[:, 0] - WEST).astype(int), 0, SIDE - 1)
        iy = np.clip(np.rint(pts_xy[:, 1] - SOUTH).astype(int), 0, SIDE - 1)
        # Also check 4 bilinear corners around each point!
        x0 = np.clip(np.floor(pts_xy[:, 0] - WEST).astype(int), 0, SIDE - 2)
        y0 = np.clip(np.floor(pts_xy[:, 1] - SOUTH).astype(int), 0, SIDE - 2)
        d00 = np.abs(delta_cm[y0, x0])
        d10 = np.abs(delta_cm[y0, x0 + 1])
        d01 = np.abs(delta_cm[y0 + 1, x0])
        d11 = np.abs(delta_cm[y0 + 1, x0 + 1])
        return float(max(d00.max(), d10.max(), d01.max(), d11.max()))

    # Verify tile containment: ONLY IX in {0,1} and IY in {4,5} may have delta != 0
    chg_y, chg_x = np.where(changed_mask)
    chg_wx = chg_x + WEST
    chg_wy = chg_y + SOUTH
    touched_tiles = sorted({
        f"{int((x - WEST) // 128):02d}_{int((y - SOUTH) // 128):02d}"
        for x, y in zip(chg_wx, chg_wy)
    })
    allowed_tiles = {"00_04", "01_04", "00_05", "01_05"}
    tile_leak = sorted(set(touched_tiles) - allowed_tiles)

    # Check Landscape [-252..+252], map south edge X<=-618, lake shore sdf<=3m, quarry props & road
    ls_delta = int(np.abs(delta_cm[68:573, 372:877]).max())
    south_edge_delta = int(np.abs(delta_cm[:, :7]).max())  # X in [-624..-618]
    lake_shore_delta = int(np.abs(delta_cm[full_shore_sdf <= 3.0]).max())
    quarry_solid_delta = max_abs_delta_at_pts(solid_xy)
    quarry_detail_delta = max_abs_delta_at_pts(detail_xy)
    quarry_road_delta = max_abs_delta_at_pts(q_road_pts)
    road_pcg_delta = max_abs_delta_at_pts(rd_xy_loc)
    min_unlocked_z = float(z_final_m[changed_mask].min()) if changed_mask.any() else 0.0
    # Verify NO modified pixel ever sank below lake water + 0.50m (unless already lower on natural beach!)
    shore_sink_violations = int((changed_mask & (z_final_m < np.minimum(z_orig_m, LAKE_WATER_Z_M + 0.50) - 0.02)).sum())

    # Measure slope reduction on the two red-circled embankments!
    east_wall_mask = (xx_full >= -575) & (xx_full <= -395) & (yy_full >= 355) & (yy_full <= 402) & (~core_keep_full)
    south_wall_mask = (xx_full >= -595) & (xx_full <= -545) & (yy_full >= 215) & (yy_full <= 390) & (~core_keep_full)

    all_gates_clear = (
        len(tile_leak) == 0
        and ls_delta == 0
        and south_edge_delta == 0
        and lake_shore_delta == 0
        and quarry_solid_delta == 0.0
        and quarry_detail_delta == 0.0
        and quarry_road_delta == 0.0
        and road_pcg_delta == 0.0
        and shore_sink_violations == 0
    )

    audit = {
        "batch": "QuarryLakeSlope-R59",
        "base": str(R58_TER),
        "changed_knots": int(changed_mask.sum()),
        "delta_cm_min": int(delta_cm.min()),
        "delta_cm_max": int(delta_cm.max()),
        "touched_tiles": touched_tiles,
        "tile_leak": tile_leak,
        "landscape_max_delta_cm": ls_delta,
        "south_edge_max_delta_cm": south_edge_delta,
        "lake_shore_sdf_le3_max_delta_cm": lake_shore_delta,
        "quarry_solid_max_delta_cm": quarry_solid_delta,
        "quarry_detail_max_delta_cm": quarry_detail_delta,
        "quarry_road_max_delta_cm": quarry_road_delta,
        "road_pcg_max_delta_cm": road_pcg_delta,
        "min_modified_land_z_m": round(min_unlocked_z, 3),
        "east_flank_slope_deg_before": {
            "p90": round(float(np.percentile(slope_old_deg[east_wall_mask], 90)), 1),
            "p99": round(float(np.percentile(slope_old_deg[east_wall_mask], 99)), 1),
            "max": round(float(slope_old_deg[east_wall_mask].max()), 1),
        },
        "east_flank_slope_deg_after": {
            "p90": round(float(np.percentile(slope_new_deg[east_wall_mask], 90)), 1),
            "p99": round(float(np.percentile(slope_new_deg[east_wall_mask], 99)), 1),
            "max": round(float(slope_new_deg[east_wall_mask].max()), 1),
        },
        "south_flank_slope_deg_before": {
            "p90": round(float(np.percentile(slope_old_deg[south_wall_mask], 90)), 1),
            "p99": round(float(np.percentile(slope_old_deg[south_wall_mask], 99)), 1),
            "max": round(float(slope_old_deg[south_wall_mask].max()), 1),
        },
        "south_flank_slope_deg_after": {
            "p90": round(float(np.percentile(slope_new_deg[south_wall_mask], 90)), 1),
            "p99": round(float(np.percentile(slope_new_deg[south_wall_mask], 99)), 1),
            "max": round(float(slope_new_deg[south_wall_mask].max()), 1),
        },
        "cliff_pixels_gt64_in_win_before": int((cliff_orig_u8[iy0:iy1, ix0:ix1] > 64).sum()),
        "cliff_pixels_gt64_in_win_after": int((cliff_new_u8[iy0:iy1, ix0:ix1] > 64).sum()),
        "ledges_before": int(len(ledges_orig)),
        "ledges_after": int(len(ledges_new)),
        "ledges_pruned": pruned_ledges,
        "talus_hills_before": int(len(talus_orig)),
        "talus_hills_after": int(len(talus_new)),
        "talus_hills_pruned": talus_pruned,
        "meadow_fine_moved": fine_moved,
        "meadow_fine_kept": int(len(fine_out)),
        "near_grass_restored": ng_restored,
        "near_grass_thinned": ng_thinned,
        "all_safety_gates_clear": all_gates_clear,
    }
    (out_ter / "quarry-lake-slope-r59-audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # =========================================================================
    # 6) RENDER HIGH-CLARITY M-KEY ORIENTATION BEFORE/AFTER VISUAL DIAGNOSTIC!
    #    M-key map orientation: UP = +X (North), RIGHT = +Y (East)!
    # =========================================================================
    render_diagnostic_sheet(
        z_orig_m, z_final_m, slope_old_deg, slope_new_deg, full_shore_sdf, qclear_u8,
        solid_xy, q_road_pts, delta_cm, audit,
        OUT_REVIEWS / "QuarryLakeSlope_R59_BeforeAfter_HeightSlope.png",
    )

    print(json.dumps(audit, indent=2, ensure_ascii=False))
    if not all_gates_clear:
        raise RuntimeError("QuarryLakeSlope-R59 safety gate FAILED!")
    print("QUARRY_LAKE_SLOPE_R59_PREP_DONE")


def render_diagnostic_sheet(
    z_old, z_new, slp_old, slp_new, shore_sdf, qclear, solid_xy, q_road_pts, delta_cm, audit, out_path: Path
):
    """Render 2x2 Before/After topographic map (matching exact M-key orientation: UP=+X, RIGHT=+Y) + Slope + Delta."""
    # Crop matching the user's M-key screenshot region: X in [-624..-320] (304 m N-S), Y in [160..540] (380 m E-W)
    vx0, vx1 = -624 - WEST, -320 - WEST
    vy0, vy1 = 160 - SOUTH, 540 - SOUTH

    def to_mkey(arr2d):
        # arr2d is indexed [iy, ix]; M-key map has rows=+X upward (so row 0 is max X = north), cols=+Y rightward!
        sub = arr2d[vy0:vy1, vx0:vx1]  # shape (ny, nx)
        return sub.T[::-1, :]          # shape (nx, ny): row 0 = X=-320 (top), row -1 = X=-624 (bottom), col 0 = Y=160 (left)

    zo_v = to_mkey(z_old)
    zn_v = to_mkey(z_new)
    so_v = to_mkey(slp_old)
    sn_v = to_mkey(slp_new)
    sdf_v = to_mkey(shore_sdf)
    qc_v = to_mkey(qclear)
    dz_v = to_mkey(delta_cm * 0.01)  # metres

    extent = [160, 540, -624, -320]  # [left=Y0, right=Y1, bottom=X0, top=X1]
    ls = LightSource(azdeg=315, altdeg=42)

    def compose_mkey_rgb(z_view):
        # Match M-key sage-olive forest hills + blue lake + tan quarry floor!
        shade = ls.hillshade(z_view, vert_exag=1.6, dx=1.0, dy=1.0)
        h_n = np.clip((z_view + 8.0) / 42.0, 0.0, 1.0)
        r = (0.22 + 0.14 * h_n) * (0.55 + 0.60 * shade)
        g = (0.31 + 0.15 * h_n) * (0.55 + 0.60 * shade)
        b = (0.20 + 0.10 * h_n) * (0.55 + 0.60 * shade)
        rgb = np.stack([r, g, b], axis=-1).clip(0.0, 1.0)
        # Quarry working pit tan
        q_w = np.clip((qc_v.astype(np.float32) - 40.0) / 180.0, 0.0, 1.0)[..., None]
        rgb = rgb * (1.0 - 0.72 * q_w) + np.array([0.66, 0.56, 0.36]) * (0.72 * q_w)
        # Emerald Lake blue water
        wet = sdf_v <= 0.0
        rgb[wet] = np.array([0.23, 0.43, 0.55])
        return rgb

    fig, axes = plt.subplots(2, 2, figsize=(15.5, 11.8), dpi=135, facecolor="#14171a")
    levels_minor = np.arange(-8.0, 38.0, 2.0)
    levels_major = np.arange(-8.0, 38.0, 6.0)

    # Top-Left: BEFORE M-key topo
    ax = axes[0, 0]
    ax.imshow(compose_mkey_rgb(zo_v), extent=extent, origin="upper")
    ax.contour(zo_v, levels=levels_minor, colors="#1b2419", linewidths=0.45, alpha=0.45, extent=extent, origin="upper")
    ax.contour(zo_v, levels=levels_major, colors="#101810", linewidths=0.95, alpha=0.72, extent=extent, origin="upper")
    ax.plot(q_road_pts[:, 1], q_road_pts[:, 0], color="#f2cf7e", lw=2.0, alpha=0.9)
    ax.set_xlim(160, 540); ax.set_ylim(-624, -320)
    ax.set_title(
        f"BEFORE (RoadVerge-R58) — Straight East/South Box Walls\n"
        f"East p99={audit['east_flank_slope_deg_before']['p99']}° max={audit['east_flank_slope_deg_before']['max']}° | "
        f"South p99={audit['south_flank_slope_deg_before']['p99']}° max={audit['south_flank_slope_deg_before']['max']}°",
        color="#f0ece0", fontsize=10.5, pad=8,
    )

    # Top-Right: AFTER M-key topo
    ax = axes[0, 1]
    ax.imshow(compose_mkey_rgb(zn_v), extent=extent, origin="upper")
    ax.contour(zn_v, levels=levels_minor, colors="#1b2419", linewidths=0.45, alpha=0.45, extent=extent, origin="upper")
    ax.contour(zn_v, levels=levels_major, colors="#101810", linewidths=0.95, alpha=0.72, extent=extent, origin="upper")
    ax.plot(q_road_pts[:, 1], q_road_pts[:, 0], color="#f2cf7e", lw=2.0, alpha=0.9)
    ax.set_xlim(160, 540); ax.set_ylim(-624, -320)
    ax.set_title(
        f"AFTER (QuarryLakeSlope-R59) — Lake-Conforming Natural Slopes\n"
        f"East p99={audit['east_flank_slope_deg_after']['p99']}° max={audit['east_flank_slope_deg_after']['max']}° | "
        f"South p99={audit['south_flank_slope_deg_after']['p99']}° max={audit['south_flank_slope_deg_after']['max']}°",
        color="#c6f5c9", fontsize=10.5, pad=8,
    )

    # Bottom-Left: Slope Heatmap (Before vs After side-by-side? No, show AFTER Slope deg + contours!)
    ax = axes[1, 0]
    im_s = ax.imshow(np.where(sdf_v <= 0.0, np.nan, sn_v), cmap="turbo", vmin=0.0, vmax=45.0, extent=extent, origin="upper")
    ax.set_facecolor("#234358")
    ax.contour(zn_v, levels=levels_major, colors="#ffffff", linewidths=0.55, alpha=0.45, extent=extent, origin="upper")
    ax.scatter(solid_xy[:, 1], solid_xy[:, 0], s=8, c="#00ffdd", edgecolors="black", lw=0.4, label="Solid Quarry Props (0.00 cm)")
    cb1 = fig.colorbar(im_s, ax=ax, fraction=0.042, pad=0.02)
    cb1.set_label("Slope (deg)", color="#ddd")
    cb1.ax.yaxis.set_tick_params(color="#ddd", labelcolor="#ddd")
    ax.set_xlim(160, 540); ax.set_ylim(-624, -320)
    ax.legend(loc="lower left", fontsize=8.5, framealpha=0.75)
    ax.set_title("AFTER Slope (deg) — Smooth 12–26° Lakefront & South Hills", color="#f0ece0", fontsize=10.5, pad=8)

    # Bottom-Right: Elevation Delta (m) — verifies strict 0.00 cm outside sculpted flanks!
    ax = axes[1, 1]
    im_d = ax.imshow(dz_v, cmap="RdBu_r", vmin=-14.0, vmax=14.0, extent=extent, origin="upper")
    ax.contour(sdf_v, levels=[0.0, 3.0], colors=["#00e5ff", "#ffff00"], linewidths=[1.1, 0.9], extent=extent, origin="upper")
    ax.plot(q_road_pts[:, 1], q_road_pts[:, 0], color="#ffd26e", lw=1.6)
    ax.scatter(solid_xy[:, 1], solid_xy[:, 0], s=8, c="#00ff88", edgecolors="black", lw=0.4)
    cb2 = fig.colorbar(im_d, ax=ax, fraction=0.042, pad=0.02)
    cb2.set_label("Delta Z (m) [Blue=Cut, Red=Fill]", color="#ddd")
    cb2.ax.yaxis.set_tick_params(color="#ddd", labelcolor="#ddd")
    ax.set_xlim(160, 540); ax.set_ylim(-624, -320)
    ax.set_title(
        f"Elevation Delta (m) — Delta [{audit['delta_cm_min']/100:.1f}..{audit['delta_cm_max']/100:+.1f} m], "
        f"Tiles={audit['touched_tiles']} (Leak={len(audit['tile_leak'])})",
        color="#f0ece0", fontsize=10.5, pad=8,
    )

    for a in axes.ravel():
        a.set_xlabel("World Y (East, m)", color="#cccccc", fontsize=9)
        a.set_ylabel("World X (North, m)", color="#cccccc", fontsize=9)
        a.tick_params(colors="#bbbbbb", labelsize=8)
        for sp in a.spines.values():
            sp.set_edgecolor("#444a50")

    plt.tight_layout(pad=1.5)
    fig.savefig(out_path, dpi=135, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    build_quarry_lake_slope_r59()
