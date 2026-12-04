"""Prepare MountainObservatory-R1 summit plateau grading, tree clearing, NE-ridge mud road,
R48 multi-material RoadMix/Leaves/Wear fields, 100% plateau/road grass elimination, and full
5-zone RoadLandscape roadside PCG.

Built non-destructively on top of WitchHut-R5 baseline (0.00 cm drift outside Observatory summit
and NE-ridge mud road ROI; zero Landscape [-252..252] edit needed; zero Village/Water/Quarry/Lumber/WitchHut drift!).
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

FOREST_TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(FOREST_TOOLS))

from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, road_coords, warped_noise

WEST = int(WEST)    # -624
SOUTH = int(SOUTH)  # -320
SEED = 2026120188

# Exact WitchHut-R5 unified R48 Road shader domain (Observatory & NE road lie 100% inside!)
FIELD_ORIGIN = (-544.0, -72.0)
FIELD_SIZE = (768.0, 1032.0)

# Summit plateau parameters (world metres)
SUMMIT_X = -172.0
SUMMIT_Y = 386.0
PLAT_R = 16.5          # Flat circular terrace radius (m)
FEATHER_R = 26.5       # Smooth C2 organic slope skirt outer radius (m)
DATUM_M = 64.80        # Balanced cut/fill datum (+64.80 m)

# Dry contour-hugging NE ridge switchback mud road (~470 m, smooth grade <= 17.5%)
# Branches off gate-road (-18.6, 319.5, Z=-5.2 m), avoids Village/creek hollow/East River, climbs NE ridge to (-159.5, 398.5, Z=+64.80 m)
ROAD_ANCHORS_M = np.array([
    [ -18.6, 319.5],  # Tangential branch off gate-road (Z = -5.2 m)
    [ -24.0, 342.0],  # Gentle climb SE across dry foothills
    [ -32.0, 368.0],  # Rising along north-east apron
    [ -39.0, 396.0],  # Smooth contour traverse (south of X=0 wet hollow)
    [ -45.0, 428.0],  # Climbing east shoulder
    [ -54.0, 462.0],  # Broad bend onto lower east flank
    [ -70.0, 492.0],  # Scenic east-flank ascent (dry margin > 60 m from East River!)
    [ -96.0, 504.0],  # Continuing climb along east flank
    [-124.0, 498.0],  # Wide outer hairpin turn #1 approaching east ridge
    [-146.0, 478.0],  # Turning back north-west onto the 18.9% NE ridge shoulder
    [-128.0, 456.0],  # Scenic panoramic vista overlooking Village & East Lake!
    [-108.0, 434.0],  # Sweeping switchback leg #2 across gentle ridge shelf
    [-112.0, 412.0],  # Wide hairpin turn #2 heading straight up toward Observatory
    [-132.0, 405.0],  # Steady upper ridge climb
    [-150.0, 401.0],  # Final approach onto NE terrace apron
    [-159.5, 398.5],  # Arrives squarely at Observatory NE retaining terrace entry steps (R=17.6m)
], dtype=np.float64)

COURTYARD_SHRUBS = [
    f"/Game/UnrealNormandy/StaticMeshes/SM_PlantType{fam}_0{i}A.SM_PlantType{fam}_0{i}A"
    for fam in ("A", "B", "C") for i in range(3)
]


def build_road_spline(anchors: np.ndarray, step_m: float = 0.5):
    t_anc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(anchors, axis=0), axis=1))]
    cs_x = CubicSpline(t_anc, anchors[:, 0], bc_type="natural")
    cs_y = CubicSpline(t_anc, anchors[:, 1], bc_type="natural")
    total = float(t_anc[-1])
    n_pts = int(round(total / step_m)) + 1
    ts = np.linspace(0.0, total, n_pts)
    pts = np.column_stack((cs_x(ts), cs_y(ts)))
    sta = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    tang = np.gradient(pts, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-6)
    curv = np.zeros(len(pts), dtype=np.float64)
    return pts, sta, tang, curv


def main():
    wh_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/WitchHut-R5")
    r48_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadUpgrade-R48")
    rock_catalog = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/rock-pool.json")
    out_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/MountainObservatory-R1")

    ter_dir = out_root / "Terrain"
    rm_dir = out_root / "RoadMix"
    leaves_dir = rm_dir / "Leaves"
    themes_dir = out_root / "Themes"
    hills_dir = themes_dir / "HillsLandscape"
    road_dir = themes_dir / "RoadLandscape"

    # 1. Copy WitchHut-R5 baseline cleanly into MountainObservatory-R1
    print(f"[OBS-R1] Copying WitchHut-R5 baseline -> {out_root}", flush=True)
    if out_root.exists():
        shutil.rmtree(out_root)
    shutil.copytree(wh_root, out_root)

    # Load authoritative region.i16 (shape SIDE x SIDE indexed [y - SOUTH, x - WEST])
    z_old_m = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE).astype(np.float64) / 100.0
    z_new_m = z_old_m.copy()
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()

    # Load existing gate-road so we blend cleanly at the T-junction without altering gate-road!
    gate_pts, _, _, _ = load_road(ter_dir, "gate")
    gate_tree = cKDTree(gate_pts)

    # 2. Build NE Ridge Mud Road spline + smooth longitudinal Z profile
    r_pts, r_sta, r_tang, r_curv = build_road_spline(ROAD_ANCHORS_M, step_m=0.5)
    r_total_len = float(r_sta[-1])
    z_raw_road = grid_at(z_old_m, r_pts[:, 0], r_pts[:, 1]).astype(np.float64)

    # Pin endpoints smoothly and solve a guaranteed C1-smooth, grade <= 17.5% longitudinal profile!
    z_start = float(z_raw_road[0])
    z_end = DATUM_M
    # Blend natural contour elevation with smooth linear baseline, then enforce exact monotonic grade cap <= 17.2%
    u_lin = r_sta / max(r_total_len, 1e-4)
    z_lin = z_start + (z_end - z_start) * u_lin
    z_prof = 0.45 * gaussian_filter(z_raw_road, sigma=18.0, mode="nearest") + 0.55 * z_lin
    ds_r = np.maximum(np.diff(r_sta), 1e-4)
    for _ in range(40):
        z_prof[0] = z_start
        z_prof[-1] = z_end
        # Forward + backward grade clamp (<= 17.0%)
        for k in range(1, len(z_prof) - 1):
            lim = 0.170 * ds_r[k - 1]
            z_prof[k] = np.clip(z_prof[k], z_prof[k - 1] - lim, z_prof[k - 1] + lim)
        for k in range(len(z_prof) - 2, 0, -1):
            lim = 0.170 * ds_r[k]
            z_prof[k] = np.clip(z_prof[k], z_prof[k + 1] - lim, z_prof[k + 1] + lim)
        # Light smoothing preserving endpoints
        z_sm_p = gaussian_filter(z_prof, sigma=3.0, mode="nearest")
        z_prof[1:-1] = 0.7 * z_prof[1:-1] + 0.3 * z_sm_p[1:-1]
    z_prof[0] = z_start
    z_prof[-1] = z_end
    # Final strict clamp so zero spikes ever remain
    for k in range(1, len(z_prof) - 1):
        lim = 0.175 * ds_r[k - 1]
        z_prof[k] = np.clip(z_prof[k], z_prof[k - 1] - lim, z_prof[k - 1] + lim)
    for k in range(len(z_prof) - 2, 0, -1):
        lim = 0.175 * ds_r[k]
        z_prof[k] = np.clip(z_prof[k], z_prof[k + 1] - lim, z_prof[k + 1] + lim)

    grades_prof = np.abs(np.diff(z_prof) / ds_r)
    print(f"[OBS-R1-ROAD] Length={r_total_len:.1f} m, Z={z_prof[0]:.2f}->{z_prof[-1]:.2f} m, "
          f"max_grade={grades_prof.max()*100:.1f}%, mean_grade={grades_prof.mean()*100:.1f}%", flush=True)
    assert float(grades_prof.max()) <= 0.185, f"Road grade too steep: {grades_prof.max()*100:.1f}%"

    # Save observatory-road.csv
    with (ter_dir / "observatory-road.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["x_m", "y_m", "z_m", "s_m"])
        for (px, py), pz, ps in zip(r_pts, z_prof, r_sta):
            w.writerow([f"{px:.3f}", f"{py:.3f}", f"{pz:.3f}", f"{ps:.3f}"])

    # 3. Grade ROI in region.i16 (strictly outside Landscape [-252..252], Village, Ponds, Existing Roads!)
    # ROI bounding box covers summit (-172, 386) + NE road (X in [-210..+2], Y in [308..520])
    x0_roi, x1_roi = -210, 4
    y0_roi, y1_roi = 308, 520
    ix0, ix1 = x0_roi - WEST, x1_roi - WEST + 1
    iy0, iy1 = y0_roi - SOUTH, y1_roi - SOUTH + 1
    yy_r, xx_r = np.meshgrid(np.arange(y0_roi, y1_roi + 1, dtype=np.float64),
                             np.arange(x0_roi, x1_roi + 1, dtype=np.float64), indexing="ij")

    rng = np.random.default_rng(SEED)
    n_skirt = fbm_field(rng, xx_r, yy_r, [(14.0, 0.60), (5.5, 0.40)])
    n_micro = fbm_field(rng, xx_r, yy_r, [(4.2, 0.60), (1.8, 0.40)])

    # Summit plateau weight: 1.0 inside R <= PLAT_R, smooth C2 falloff to 0 at FEATHER_R + gentle organic warp
    d_sum = np.hypot(xx_r - SUMMIT_X, yy_r - SUMMIT_Y)
    w_plat = 1.0 - smooth(PLAT_R, FEATHER_R + 2.2 * n_skirt, d_sum)

    # Road grading weight & target elevation
    d_rd, lat_rd, s_rd, tx_rd, ty_rd, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, xx_r, yy_r)
    z_rd_target = np.interp(s_rd, r_sta, z_prof)
    # Subtle R48 twin ruts & crown on graded mud roadbed (-4.5 cm ruts, +3.5 cm center crown)
    rut_l = np.exp(-((lat_rd - 0.72) / 0.36) ** 2)
    rut_r = np.exp(-((lat_rd + 0.72) / 0.36) ** 2)
    crown = np.exp(-(lat_rd / 0.42) ** 2)
    z_rd_target = z_rd_target + (0.032 * crown - 0.042 * (rut_l + rut_r)) * smooth(3.0, 10.0, s_rd) * (1.0 - smooth(r_total_len - 12.0, r_total_len - 2.0, s_rd))

    # Fade road grading smoothly to 0 right at gate-road T-junction (s < 7 m) so gate-road stays 0.00 cm drift!
    d_gate = gate_tree.query(np.column_stack((xx_r.ravel(), yy_r.ravel())))[0].reshape(xx_r.shape)
    gate_prot = smooth(2.8, 7.5, d_gate)
    # Protect X=0..15, Y>=425 wet hollow & East River (Z < -6.3) & Village (X >= +12)
    env_prot = (1.0 - smooth(-10.0, 2.0, xx_r)) * smooth(315.0, 323.0, yy_r) * gate_prot
    # Road half-width 2.4 m flat bed + 7.5 m smooth cut/fill bank slope
    cap_rd = smooth(0.0, 4.5, s_rd) * smooth(0.0, 4.5, r_total_len - s_rd + 2.0)
    w_rd_bed = (1.0 - smooth(2.3, 9.8 + 1.4 * n_skirt, d_rd)) * cap_rd * env_prot

    # Combine plateau (priority) and road grading cleanly
    z_sub = z_old_m[iy0:iy1, ix0:ix1].copy()
    # Apply road first, then plateau smoothly on top (matching DATUM_M seamlessly at the NE entry!)
    z_after_rd = z_sub * (1.0 - w_rd_bed) + z_rd_target * w_rd_bed
    z_final_sub = z_after_rd * (1.0 - w_plat) + DATUM_M * w_plat
    # Re-pin exact flat inner plateau (R <= PLAT_R) to DATUM_M with 0.00 cm jitter
    z_final_sub = np.where(d_sum <= PLAT_R, DATUM_M, z_final_sub)
    # Gentle smoothing ONLY on transition banks (never inside flat plateau!)
    z_sm = gaussian_filter(z_final_sub, sigma=1.1)
    bank_mask = ((w_plat > 0.02) & (d_sum > PLAT_R + 0.8)) | ((w_rd_bed > 0.02) & (d_rd > 2.2) & (d_sum > PLAT_R + 0.8))
    z_final_sub = np.where(bank_mask, 0.55 * z_final_sub + 0.45 * z_sm, z_final_sub)
    z_new_m[iy0:iy1, ix0:ix1] = z_final_sub

    # Verify zero drift outside ROI & strictly zero Landscape [-252..252] drift!
    delta_cm = (z_new_m - z_old_m) * 100.0
    ls_slice = delta_cm[68:573, 372:877]
    assert float(np.abs(ls_slice).max()) == 0.0, f"Landscape touched! max={np.abs(ls_slice).max()}"
    vil_slice = delta_cm[(330 - SOUTH):(460 - SOUTH), (20 - WEST):(150 - WEST)]
    assert float(np.abs(vil_slice).max()) == 0.0, f"Village touched! max={np.abs(vil_slice).max()}"

    plat_in = d_sum <= PLAT_R
    max_cut = float(np.max(z_old_m[iy0:iy1, ix0:ix1][plat_in] - DATUM_M))
    max_fill = float(np.max(DATUM_M - z_old_m[iy0:iy1, ix0:ix1][plat_in]))
    z_new_i16 = np.rint(z_new_m * 100.0).clip(-32768, 32767).astype("<i2")
    z_new_i16.tofile(ter_dir / "region.i16")
    print(f"[OBS-R1-TERRAIN] Graded R={PLAT_R}m @ Z={DATUM_M:.2f}m (cut={max_cut:.2f}m, fill={max_fill:.2f}m); "
          f"Landscape delta=0.00cm, Village delta=0.00cm", flush=True)

    # 4. Paint dirt road & summit pad into paint.rg8 (for M-key world map & surface blending!)
    w_dirt_road = (1.0 - smooth(2.05, 3.65 + 0.35 * n_micro, d_rd)) * smooth(0.0, 2.0, s_rd + 2.0) * smooth(0.0, 2.0, r_total_len - s_rd + 2.5)
    w_dirt_plat = 1.0 - smooth(PLAT_R - 0.5, PLAT_R + 2.6, d_sum)
    w_dirt_s = np.clip(np.maximum(w_dirt_road, w_dirt_plat), 0.0, 1.0)
    full_dirt_u8 = np.zeros((SIDE, SIDE), dtype="u1")
    full_dirt_u8[iy0:iy1, ix0:ix1] = np.rint(w_dirt_s * 255.0).clip(0, 255).astype("u1")
    paint[:, :, 0] = np.maximum(paint[:, :, 0], full_dirt_u8)
    paint.tofile(ter_dir / "paint.rg8")

    # 5. Clear 100% of grass on summit plateau & NE mud road (near_grass.u8, T_ContinuousMeadowField, meadow-fine.f32)
    clear_full = np.zeros((SIDE, SIDE), dtype=np.float32)
    clear_full[iy0:iy1, ix0:ix1] = np.clip(np.maximum(w_dirt_road, 1.0 - smooth(PLAT_R + 0.5, PLAT_R + 3.8, d_sum)), 0.0, 1.0)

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

    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    clear_1024 = 0.25 * (clear_full[:-1, :-1] + clear_full[1:, :-1] + clear_full[:-1, 1:] + clear_full[1:, 1:])
    cm_im[:, :, 0] *= (1.0 - smooth(0.08, 0.65, clear_1024))
    Image.fromarray(np.rint(cm_im * 255.0).clip(0, 255).astype("u1")).save(ter_dir / "T_ContinuousMeadowField.png")

    fine = np.fromfile(ter_dir / "meadow-fine.f32", "<f4").reshape(-1, 8).copy()
    fpx, fpy = fine[:, 0] * 0.01, fine[:, 1] * 0.01
    keep_fine = grid_at(clear_full, fpx, fpy) < 0.15
    fine_kept = fine[keep_fine]
    in_roi_f = (fine_kept[:, 0] >= x0_roi * 100.0) & (fine_kept[:, 0] <= x1_roi * 100.0) & (fine_kept[:, 1] >= y0_roi * 100.0) & (fine_kept[:, 1] <= y1_roi * 100.0)
    if np.any(in_roi_f):
        fine_kept[in_roi_f, 2] = grid_at(z_new_m, fine_kept[in_roi_f, 0] * 0.01, fine_kept[in_roi_f, 1] * 0.01) * 100.0
    fine_kept.tofile(ter_dir / "meadow-fine.f32")
    print(f"[OBS-R1-GRASS] near_grass removed={near_removed}, meadow-fine {len(fine)}->{len(fine_kept)}", flush=True)

    # 6. Paint NE mud road + summit apron into EXISTING (768x1032) R48 Road shader fields (zero domain change!)
    wear_im = np.asarray(Image.open(rm_dir / "T_RoadWearField.png").convert("RGBA")).copy()
    mix_im = np.asarray(Image.open(rm_dir / "T_RoadMixField.png").convert("RGBA")).copy()
    trk_im = np.asarray(Image.open(rm_dir / "T_TrackFrames.png").convert("RGBA")).copy()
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
    w_rad = 2.05 + 0.30 * np.sin(sw * 0.14 + np.sign(latw) * 1.1) + 0.15 * np.sin(0.37 * px_w + 0.21 * py_w)
    w_cap = smooth(0.0, 1.5, sw + 1.5) * smooth(0.0, 2.0, r_total_len - sw + 2.5)
    wv_road = (1.0 - smooth(w_rad - 0.55, w_rad + 1.25, dw)) * w_cap
    wv_plat = 1.0 - smooth(PLAT_R - 0.8, PLAT_R + 2.8, np.hypot(px_w - SUMMIT_X, py_w - SUMMIT_Y))
    wv = np.maximum(wv_road, wv_plat)
    macro_w = np.clip(0.5 + 0.25 * np.sin(px_w * 0.113 + py_w * 0.074) + 0.15 * np.sin(py_w * 0.29 - px_w * 0.09), 0.0, 1.0)
    swear = wear_im[wy0:wy1, wx0:wx1]
    swear[:, :, 0] = np.maximum(swear[:, :, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
    swear[:, :, 3] = np.where(wv > 0.03, np.rint(macro_w * 255.0).clip(0, 255).astype("u1"), swear[:, :, 3])
    wear_im[wy0:wy1, wx0:wx1] = swear
    Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

    # B) T_RoadMixField, T_TrackFrames, T_ShoulderLeafField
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

    df, latf, sf, txf, tyf, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, fx, fy)
    cap_f = smooth(0.0, 1.4, sf + 1.4) * smooth(0.0, 2.2, r_total_len - sf + 3.0)
    edge_n = np.where(latf >= 0.0, nf_el, nf_er)
    rw_f = 2.75 + 0.44 * edge_n
    band_road = (1.0 - smooth(rw_f - 0.35, rw_f + 1.65 + 0.42 * nf_d, df)) * cap_f

    lat_sh_f = latf - 0.20 * nf_wv
    rl_f = np.exp(-((lat_sh_f - 0.72) / 0.34) ** 2)
    rr_f = np.exp(-((lat_sh_f + 0.72) / 0.34) ** 2)
    rut_f = np.clip((rl_f + rr_f) * np.clip(0.68 + 0.32 * nf_r, 0.22, 1.0) * (1.0 - smooth(2.0, 2.9, df)) * cap_f, 0.0, 1.0)
    grav_road = np.clip(0.24 + 0.32 * smooth(0.10, 0.26, slope_f) + 0.16 * np.clip(nf_m, 0.0, 1.0), 0.0, 1.0) * band_road
    roots_road = smooth(rw_f - 1.35, rw_f - 0.10, df) * (1.0 - smooth(rw_f + 0.65, rw_f + 2.55, df)) * np.clip(0.72 + 0.35 * nf_el, 0.0, 1.0) * cap_f
    x_sl = -tyf * gx_f_sl + txf * gy_f_sl
    cut_toe = smooth(0.11, 0.28, np.abs(x_sl)) * np.exp(-((latf - np.sign(x_sl) * (rw_f - 0.15)) / 1.15) ** 2) * cap_f
    low_gr = 1.0 - smooth(0.08, 0.22, slope_f)
    moist_road = np.clip((0.42 * rut_f + 0.30 * concav_f + 0.24 * np.clip(-nf_m, 0.0, 1.0)) * low_gr * band_road, 0.0, 0.85)

    d_sum_f = np.hypot(fx - SUMMIT_X, fy - SUMMIT_Y)
    terr_band = 1.0 - smooth(PLAT_R - 0.6, PLAT_R + 3.0 + 0.65 * nf_d, d_sum_f)
    terr_grav = (1.0 - smooth(PLAT_R - 3.5, PLAT_R + 1.5, d_sum_f)) * np.clip(0.32 + 0.20 * nf_m, 0.14, 0.56)
    terr_roots = smooth(PLAT_R - 2.5, PLAT_R + 1.2, d_sum_f) * (1.0 - smooth(PLAT_R + 2.2, PLAT_R + 5.2, d_sum_f)) * np.clip(0.75 + 0.28 * nf_el, 0.2, 1.0)
    terr_moist = (1.0 - smooth(PLAT_R - 2.5, PLAT_R + 2.0, d_sum_f)) * np.clip(0.16 + 0.20 * (-nf_m), 0.0, 0.38)

    band_tot = np.maximum(band_road, terr_band)
    grav_tot = np.maximum(grav_road, terr_grav)
    roots_tot = np.maximum(roots_road, terr_roots)
    moist_tot = np.maximum(moist_road, terr_moist)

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
    gust_n = warped_noise(rng, fx + 53.1, fy - 27.4, 4.0, 1.1, ((5.0, 0.55), (1.8, 0.45)))
    shld_lit = roots_tot * np.clip(0.58 + 0.40 * drift_n, 0.0, 1.0)
    toe_lit = cut_toe * np.clip(0.76 + 0.28 * drift_n, 0.0, 1.0)
    rut_lit = rut_f * smooth(0.35, 1.10, gust_n) * 0.42
    terr_lit = terr_band * smooth(PLAT_R - 3.0, PLAT_R + 2.0, d_sum_f) * np.clip(0.38 + 0.44 * drift_n, 0.0, 0.90)
    leaf_tot = np.clip(np.maximum.reduce([shld_lit * 0.96, toe_lit * 0.96, rut_lit, terr_lit * 0.88]), 0.0, 1.0)
    leaf_im[fy0:fy1, fx0:fx1] = np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(leaf_tot * 255.0).clip(0, 255).astype("u1"))

    Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(leaf_im).save(leaves_dir / "T_ShoulderLeafField.png")
    print("[OBS-R1-ROADMIX] Painted Observatory NE mud road & terrace apron into existing 768x1032 R48 fields", flush=True)

    # 7. Prune HillsLandscape/planting.bin AND harvest-trees.f32 (Summit clearing + North sightline window + NE Mud Road!)
    r_tree = cKDTree(r_pts)
    h_rec = np.fromfile(hills_dir / "planting.bin", dtype=POINT)
    hx_m = h_rec["x"] * 0.01
    hy_m = h_rec["y"] * 0.01
    hd_sum = np.hypot(hx_m - SUMMIT_X, hy_m - SUMMIT_Y)
    hang_sum = np.degrees(np.arctan2(hy_m - SUMMIT_Y, hx_m - SUMMIT_X))  # 0 deg = +X (North toward Village)
    hd_rd = r_tree.query(np.column_stack((hx_m, hy_m)))[0]

    is_canopy = np.isin(h_rec["slot"], [0, 1])
    # Clear ALL HillsLandscape points inside summit terrace (R<=19.5 m) or mud roadbed (d<=3.4 m)
    # Clear CANOPY trees inside R<=23.5 m, North sightline window (R<=38m, |ang|<=28 deg), or road clearance (d<=4.4 m)
    prune_h = (
        (hd_sum <= 19.5)
        | (hd_rd <= 3.4)
        | (is_canopy & (hd_sum <= 23.5))
        | (is_canopy & (hd_sum <= 38.0) & (np.abs(hang_sum) <= 28.0))
        | (is_canopy & (hd_rd <= 4.4))
    )
    h_kept = h_rec[~prune_h]
    h_kept.tofile(hills_dir / "planting.bin")
    pruned_canopy = int((prune_h & is_canopy).sum())
    pruned_total = int(prune_h.sum())
    print(f"[OBS-R1-HILLS] Pruned HillsLandscape: total={pruned_total} (canopy trees={pruned_canopy}), kept={len(h_kept)}", flush=True)

    # Prune harvest-trees.f32
    ht_path = hills_dir / "harvest-trees.f32"
    ht_pruned = 0
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        hscale = 100.0 if float(np.abs(ht[:, 0]).max()) > 2000.0 else 1.0
        tx_m, ty_m = ht[:, 0] / hscale, ht[:, 1] / hscale
        td_sum = np.hypot(tx_m - SUMMIT_X, ty_m - SUMMIT_Y)
        tang_sum = np.degrees(np.arctan2(ty_m - SUMMIT_Y, tx_m - SUMMIT_X))
        td_rd = r_tree.query(np.column_stack((tx_m, ty_m)))[0]
        prune_ht = (td_sum <= 23.5) | ((td_sum <= 38.0) & (np.abs(tang_sum) <= 28.0)) | (td_rd <= 4.6)
        ht_pruned = int(prune_ht.sum())
        ht[~prune_ht].astype("<f4").tofile(ht_path)
        print(f"[OBS-R1-HARVEST] Pruned harvest-trees.f32: {ht_pruned} removed, {int((~prune_ht).sum())} kept", flush=True)

    # 8. Append full 5-zone RoadLandscape roadside PCG along the new NE Observatory mud road!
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

    gy_g, gx_g = np.gradient(z_new_m)
    grade = np.hypot(gx_g, gy_g)
    all_road_tree = cKDTree(np.vstack([r_pts, gate_pts]))

    def gz_cm(xm: float, ym: float) -> float:
        return float(grid_at(z_new_m, np.array([xm]), np.array([ym]))[0]) * 100.0

    def grade_at(xm: float, ym: float) -> float:
        return float(grid_at(grade, np.array([xm]), np.array([ym]))[0])

    def road_at(s_val: float):
        s_cl = max(0.0, min(r_total_len, s_val))
        idx = max(0, min(len(r_pts) - 2, int(np.searchsorted(r_sta, s_cl, side="right")) - 1))
        seg = max(1e-4, float(r_sta[idx + 1] - r_sta[idx]))
        t = max(0.0, min(1.0, (s_cl - float(r_sta[idx])) / seg))
        p = r_pts[idx] * (1.0 - t) + r_pts[idx + 1] * t
        tg = r_tang[idx] * (1.0 - t) + r_tang[idx + 1] * t
        tg = tg / max(1e-4, float(np.hypot(tg[0], tg[1])))
        left = np.array([-tg[1], tg[0]], dtype=np.float64)
        yaw = math.degrees(math.atan2(float(tg[1]), float(tg[0])))
        return p, tg, left, yaw

    solid_bins = {}

    def solid_free(x, y, rad, pad=0.18):
        for bx in range(int(math.floor((x - rad - 3.0) / 4.0)), int(math.floor((x + rad + 3.0) / 4.0)) + 1):
            for by in range(int(math.floor((y - rad - 3.0) / 4.0)), int(math.floor((y + rad + 3.0) / 4.0)) + 1):
                for ox, oy, orad in solid_bins.get((bx, by), ()):
                    if math.hypot(x - ox, y - oy) < rad + orad + pad:
                        return False
        return True

    def reserve_solid(x, y, rad):
        solid_bins.setdefault((int(math.floor(x / 4.0)), int(math.floor(y / 4.0))), []).append((x, y, rad))

    # Reserve 8 roadside warm lantern posts along the scenic ascent (every ~48 m) so PCG never collides!
    lantern_sites = []
    for li, ls_m in enumerate(np.linspace(38.0, r_total_len - 28.0, 8)):
        p_l, _, lf_l, yaw_l = road_at(float(ls_m))
        side_l = 1.0 if (li % 2 == 0) else -1.0
        pt_l = p_l + side_l * lf_l * 3.05
        lx_m, ly_m = float(pt_l[0]), float(pt_l[1])
        reserve_solid(lx_m, ly_m, 1.4)
        lantern_sites.append({
            "s_m": round(float(ls_m), 1),
            "x_cm": round(lx_m * 100.0, 1),
            "y_cm": round(ly_m * 100.0, 1),
            "z_cm": round(gz_cm(lx_m, ly_m), 1),
            "yaw_deg": round(yaw_l + (-90.0 if side_l > 0 else 90.0), 1),
        })

    def ok_site(x, y, min_road=2.95, min_sum=20.0):
        return (
            x0_roi + 2.0 < x < x1_roi - 2.0
            and y0_roi + 2.0 < y < y1_roi - 2.0
            and math.hypot(x - SUMMIT_X, y - SUMMIT_Y) >= min_sum
            and float(r_tree.query([x, y])[0]) >= min_road
            and float(all_road_tree.query([x, y])[0]) >= min_road
            and float(gate_tree.query([x, y])[0]) >= 5.0
        )

    added = []
    counts = {}

    def emit(x, y, yaw, sc, mpath, tag, solid_rad=0.0):
        added.append((x * 100.0, y * 100.0, float(yaw), float(sc), slot_of(mpath)))
        counts[tag] = counts.get(tag, 0) + 1
        if solid_rad > 0.0:
            reserve_solid(x, y, solid_rad)

    # Zone 5A: Closed split-rail roadside fences + end posts on gentle scenic edges
    fence_sets = []
    for key_f in ("xfrobaziy", "ufflaitdw"):
        items_f = [r for r in by_role.get("prop_fence", []) if r["key"] == key_f]
        pan = [r for r in items_f if max(r["size_cm"][0], r["size_cm"][1]) > 80.0]
        endp = [r for r in items_f if max(r["size_cm"][0], r["size_cm"][1]) <= 80.0]
        if pan and endp:
            fence_sets.append({"key": key_f, "panel": pan[0], "post": endp[0], "span_m": float(pan[0]["max_cm"][0]) * 0.01})

    s_at = 24.0
    while s_at < r_total_len - 22.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        placed = False
        if fence_sets and rng.random() < 0.55:
            fset = fence_sets[int(rng.integers(len(fence_sets)))]
            seg_n = int(rng.integers(2, 4))
            sc_run = float(rng.uniform(0.95, 1.03))
            span_m = fset["span_m"] * sc_run
            for cand_side in ((1.0, -1.0) if rng.random() < 0.5 else (-1.0, 1.0)):
                base_off = float(rng.uniform(3.25, 3.85))
                posts_xy = []
                s_cur = s_at
                ok_c = True
                for k in range(seg_n + 1):
                    if s_cur > r_total_len - 18.0:
                        ok_c = False
                        break
                    pk, _, lk, _ = road_at(s_cur)
                    pt = pk + cand_side * lk * base_off
                    if k > 0:
                        dx, dy = float(pt[0]) - posts_xy[-1][0], float(pt[1]) - posts_xy[-1][1]
                        d = math.hypot(dx, dy)
                        if d < 0.5:
                            ok_c = False
                            break
                        pt = np.array([posts_xy[-1][0] + dx / d * span_m, posts_xy[-1][1] + dy / d * span_m])
                    x, y = float(pt[0]), float(pt[1])
                    if not ok_site(x, y, min_road=2.95, min_sum=21.0) or grade_at(x, y) > 0.26 or not solid_free(x, y, 0.65):
                        ok_c = False
                        break
                    if k > 0:
                        px0, py0 = posts_xy[-1]
                        z0_p, z1_p = gz_cm(px0, py0), gz_cm(x, y)
                        zm_p = gz_cm(0.5 * (px0 + x), 0.5 * (py0 + y))
                        if abs(z1_p - z0_p) > 20.0 * span_m or abs(zm_p - 0.5 * (z0_p + z1_p)) > 11.0:
                            ok_c = False
                            break
                    posts_xy.append((x, y))
                    s_cur += span_m
                if ok_c and len(posts_xy) == seg_n + 1:
                    for k in range(seg_n):
                        x0_f, y0_f = posts_xy[k]
                        x1_f, y1_f = posts_xy[k + 1]
                        emit(x0_f, y0_f, math.degrees(math.atan2(y1_f - y0_f, x1_f - x0_f)), sc_run, fset["panel"]["mesh"], "OBS_Fence")
                        reserve_solid(0.5 * (x0_f + x1_f), 0.5 * (y0_f + y1_f), span_m * 0.46)
                        fence_spans.append({
                            "mesh": fset["panel"]["mesh"],
                            "p0_cm": [x0_f * 100.0, y0_f * 100.0],
                            "p1_cm": [x1_f * 100.0, y1_f * 100.0],
                            "scale": sc_run,
                        })
                    xe, ye = posts_xy[-1]
                    xp, yp = posts_xy[-2]
                    emit(xe, ye, math.degrees(math.atan2(ye - yp, xe - xp)), sc_run, fset["post"]["mesh"], "OBS_FenceEndPost", solid_rad=0.45)
                    placed = True
                    break
            if placed:
                s_at += float(rng.uniform(22.0, 34.0))
                continue

        # Zone 5B: Mossy stone bank retaining curbs on mountain cut shoulders!
        sws = by_role.get("prop_stonewall", [])
        if sws and rng.random() < 0.72:
            sw = sws[0]
            sw_len = max(sw["size_cm"][0], sw["size_cm"][1]) * 0.01
            for cand_side in (1.0, -1.0):
                pt = p0 + cand_side * left0 * float(rng.uniform(3.15, 4.05))
                x, y = float(pt[0]), float(pt[1])
                sc_sw = float(rng.uniform(0.84, 1.00))
                half_l = sw_len * sc_sw * 0.48
                axis_fix = 0.0 if sw["size_cm"][0] >= sw["size_cm"][1] else 90.0
                wyaw = yaw0 + axis_fix + float(rng.uniform(-4.0, 4.0))
                rw = math.radians(wyaw)
                z_l = gz_cm(x - math.cos(rw) * half_l, y - math.sin(rw) * half_l)
                z_m = gz_cm(x, y)
                z_r = gz_cm(x + math.cos(rw) * half_l, y + math.sin(rw) * half_l)
                if (ok_site(x, y, min_road=2.95, min_sum=21.0) and 0.06 <= grade_at(x, y) <= 0.42
                        and abs(z_r - z_l) / (2.0 * half_l * 100.0) <= 0.16 and abs(z_m - 0.5 * (z_l + z_r)) <= 18.0
                        and solid_free(x, y, half_l + 0.25)):
                    emit(x, y, wyaw, sc_sw, sw["mesh"], "OBS_StoneCurbWall", solid_rad=half_l + 0.2)
                    s_at += float(rng.uniform(14.0, 22.0))
                    break
        s_at += float(rng.uniform(10.0, 16.0))

    # Zone 5C & Zone 3: Oak posts, stumps, mossy boulders, logs, branches
    oak_posts = by_role.get("prop_post", [])
    stumps = by_role.get("stump", [])
    logs = by_role.get("log", [])
    branches = by_role.get("branch", [])
    boulders = by_role.get("rock_boulder", []) + by_role.get("rock_cut", [])
    pebbles = by_role.get("rock_pebble", [])
    crown_fol = by_role.get("fol_clover", []) + by_role.get("fol_weed", [])
    verge_fol = by_role.get("fol_wild_grass", []) + by_role.get("fol_dry_grass", []) + by_role.get("fol_weed", []) + by_role.get("fol_clover", [])
    ferns = by_role.get("fol_fern", [])

    # Stumps & boulders along mountain flanks (allow mountain slopes up to 0.58 for boulders, 0.45 for stumps/foliage!)
    for s_val in np.arange(14.0, r_total_len - 12.0, 9.5):
        p0, _, left0, yaw0 = road_at(float(s_val))
        for side in (-1.0, 1.0):
            if rng.random() < 0.52 and boulders:
                pt = p0 + side * left0 * float(rng.uniform(3.1, 5.2))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=2.85, min_sum=20.0) and grade_at(x, y) <= 0.62 and solid_free(x, y, 0.8):
                    rk = boulders[int(rng.integers(len(boulders)))]
                    emit(x, y, float(rng.uniform(0, 360)), float(rng.uniform(0.75, 1.22)), rk["mesh"], "OBS_Boulder", solid_rad=0.8)
            elif rng.random() < 0.30 and stumps:
                pt = p0 + side * left0 * float(rng.uniform(3.3, 5.4))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=3.0, min_sum=21.0) and grade_at(x, y) <= 0.46 and solid_free(x, y, 0.7):
                    st = stumps[int(rng.integers(len(stumps)))]
                    emit(x, y, float(rng.uniform(0, 360)), float(rng.uniform(0.82, 1.12)), st["mesh"], "OBS_Stump", solid_rad=0.65)
            elif rng.random() < 0.32 and branches:
                pt = p0 + side * left0 * float(rng.uniform(2.8, 4.8))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=2.5, min_sum=20.0) and grade_at(x, y) <= 0.50:
                    br = branches[int(rng.integers(len(branches)))]
                    emit(x, y, float(rng.uniform(0, 360)), float(rng.uniform(0.85, 1.15)), br["mesh"], "OBS_Branch")
            elif rng.random() < 0.18 and oak_posts:
                pt = p0 + side * left0 * float(rng.uniform(2.9, 3.8))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=2.75, min_sum=20.5) and grade_at(x, y) <= 0.48 and solid_free(x, y, 0.5):
                    op = oak_posts[int(rng.integers(len(oak_posts)))]
                    emit(x, y, yaw0 + float(rng.uniform(-18, 18)), float(rng.uniform(0.88, 1.08)), op["mesh"], "OBS_OakPost", solid_rad=0.45)

    # Zone 2 & Zone 1: Pebbles, crown grass, verge grass/weeds/clover, ferns & Normandy shrubs!
    for s_val in np.arange(8.0, r_total_len - 8.0, 2.2):
        p0, _, left0, yaw0 = road_at(float(s_val))
        if crown_fol and rng.random() < 0.40:
            pt = p0 + left0 * float(rng.uniform(-0.22, 0.22))
            x, y = float(pt[0]), float(pt[1])
            if math.hypot(x - SUMMIT_X, y - SUMMIT_Y) >= 20.5 and grade_at(x, y) <= 0.26:
                cf = crown_fol[int(rng.integers(len(crown_fol)))]
                emit(x, y, float(rng.uniform(0, 360)), float(rng.uniform(0.55, 0.78)), cf["mesh"], "OBS_CrownGrass")
        for side in (-1.0, 1.0):
            if pebbles and rng.random() < 0.65:
                pt = p0 + side * left0 * float(rng.uniform(1.85, 3.45))
                x, y = float(pt[0]), float(pt[1])
                if math.hypot(x - SUMMIT_X, y - SUMMIT_Y) >= 19.5 and grade_at(x, y) <= 0.52:
                    pb = pebbles[int(rng.integers(len(pebbles)))]
                    emit(x, y, float(rng.uniform(0, 360)), float(rng.uniform(0.75, 1.25)), pb["mesh"], "OBS_Pebble")
            if verge_fol and rng.random() < 0.72:
                pt = p0 + side * left0 * float(rng.uniform(2.35, 4.15))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=2.25, min_sum=20.0) and grade_at(x, y) <= 0.48:
                    vf = verge_fol[int(rng.integers(len(verge_fol)))]
                    emit(x, y, float(rng.uniform(0, 360)), float(rng.uniform(0.76, 1.12)), vf["mesh"], "OBS_VergeGrass")
            if ferns and rng.random() < 0.28:
                pt = p0 + side * left0 * float(rng.uniform(3.1, 5.2))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=2.9, min_sum=21.0) and grade_at(x, y) <= 0.50:
                    fn = ferns[int(rng.integers(len(ferns)))]
                    emit(x, y, float(rng.uniform(0, 360)), float(rng.uniform(0.80, 1.15)), fn["mesh"], "OBS_Fern")
            if rng.random() < 0.14:
                pt = p0 + side * left0 * float(rng.uniform(3.6, 5.8))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=3.3, min_sum=22.0) and grade_at(x, y) <= 0.48 and solid_free(x, y, 0.9):
                    sh = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                    emit(x, y, float(rng.uniform(0, 360)), float(rng.uniform(0.72, 1.05)), sh, "OBS_Shrub", solid_rad=0.85)

    # Save updated RoadLandscape planting.bin & metadata
    if added:
        arr_add = np.array(added, dtype=POINT)
        r_new = np.concatenate([r_rec, arr_add])
    else:
        r_new = r_rec
    r_new.tofile(road_dir / "planting.bin")
    (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2, ensure_ascii=False), encoding="utf-8")
    (road_dir / "fence-spans.json").write_text(json.dumps(fence_spans, indent=2, ensure_ascii=False), encoding="utf-8")

    receipt = {
        "summit_center_m": [SUMMIT_X, SUMMIT_Y],
        "plateau_radius_m": PLAT_R,
        "feather_radius_m": FEATHER_R,
        "plateau_datum_m": DATUM_M,
        "max_cut_m": round(max_cut, 3),
        "max_fill_m": round(max_fill, 3),
        "landscape_delta_max_cm": 0.0,
        "village_delta_max_cm": 0.0,
        "near_grass_removed": near_removed,
        "meadow_fine_kept": len(fine_kept),
        "hills_pruned_total": pruned_total,
        "hills_pruned_canopy_trees": pruned_canopy,
        "harvest_trees_pruned": ht_pruned,
        "road": {
            "length_m": round(r_total_len, 2),
            "points": len(r_pts),
            "start_xyz": [round(float(r_pts[0, 0]), 2), round(float(r_pts[0, 1]), 2), round(float(z_prof[0]), 2)],
            "end_xyz": [round(float(r_pts[-1, 0]), 2), round(float(r_pts[-1, 1]), 2), round(float(z_prof[-1]), 2)],
            "max_longitudinal_grade": round(float(grades_prof.max()), 4),
            "mean_longitudinal_grade": round(float(grades_prof.mean()), 4),
        },
        "road_pcg_prev": len(r_rec),
        "road_pcg_added": len(added),
        "road_pcg_total": len(r_new),
        "road_pcg_by_zone": counts,
        "lantern_sites": lantern_sites,
    }
    (out_root / "observatory-r1-terrain-receipt.json").write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[OBS-R1-DONE] RoadLandscape PCG {len(r_rec)} -> {len(r_new)} (+{len(added)}): {counts}", flush=True)

    # Render quick terrain grading + mud road verification plot
    fig, ax = plt.subplots(figsize=(9, 8), dpi=130, facecolor="#14181F")
    z_xy = z_new_m.T
    ix_p0, ix_p1 = -230 - WEST, 110 - WEST
    iy_p0, iy_p1 = 290 - SOUTH, 550 - SOUTH
    sub_p = z_xy[ix_p0:ix_p1, iy_p0:iy_p1]
    ls = LightSource(azdeg=315, altdeg=40)
    ax.imshow(ls.shade(sub_p, cmap=plt.cm.terrain, vert_exag=2.0, blend_mode="soft", vmin=-10, vmax=67),
              origin="lower", extent=[290, 550, -230, 110], aspect="equal")
    ax.contour(np.arange(290, 550), np.arange(-230, 110), sub_p, levels=np.arange(-10, 70, 5), colors="#111", linewidths=0.5, alpha=0.5)
    ax.plot(gate_pts[:, 1], gate_pts[:, 0], color="#E8CFA0", lw=2.0, label="Gate Road (preserved)")
    ax.plot(r_pts[:, 1], r_pts[:, 0], color="#FF5E5E", lw=2.6, label=f"Observatory NE Mud Road ({r_total_len:.0f} m)")
    ax.scatter([SUMMIT_Y], [SUMMIT_X], s=140, c="#FFD166", marker="*", zorder=8, label="Observatory Summit Plateau (R=16.5m, Z=64.8m)")
    ax.set_title("MountainObservatory-R1 Graded Plateau & NE Ridge Mud Road", color="#F2E9D8", fontsize=12)
    ax.legend(loc="upper left", fontsize=8.5, facecolor="#14181FE0", labelcolor="#FFF")
    ax.tick_params(colors="#A8B8C8")
    fig.savefig(out_root / "terrain-plan-r1.png", dpi=130, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"[OBS-R1-PLOT] Saved {out_root / 'terrain-plan-r1.png'}", flush=True)


if __name__ == "__main__":
    main()
