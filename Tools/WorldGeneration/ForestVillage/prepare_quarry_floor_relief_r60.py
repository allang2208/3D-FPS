"""Prepare QuarryFloorUpgrade-R60: RoadVerge-R58 Plan B style macro/micro heightmap relief,
sculpted rockfall earth-skirt mounds, stepped limestone extraction terraces, rainwater wash rills,
and topography-coupled RoadMix/TrackFrames material fields inside the White Cliffs Quarry pit.

Built non-destructively on top of QuarryLakeSlope-R59/Terrain/ + HunterLodge-R1/TerrainBuild/RoadMix/:
  - Modifies ONLY the interior Quarry pit floor (world X in [-535..-448], Y in [264..318]) ->
    STRICTLY 2 Nanite terrain tiles (`SM_ForestGround_00_04`, `SM_ForestGround_01_04`)!
  - Strictly 0.00 cm terrain delta on:
      * ALL QuarryCamp structures (Workshop, Shelter, Derrick, LoadingDock, CliffScaffold, CampGate posts,
        ChiselStation, TallyBooth, HorseTrough, MiningSeam)
      * White Cliffs Cavern entrance & forecourt threshold (local (-10.25, +16.80), r <= 5.2 m)
      * Existing White Cliffs solid cliff meshes & boulders (detail=0 in quarry.csv)
      * Emerald Lake & QuarryLakeSlope-R59 reshaped outer slopes (0.00 cm on Y >= 318 and outer hills)
      * Native Landscape L_ForestPathForest ([-252..+252]) and all 62 untouched terrain tiles!
  - Emits `quarry_floor_mounds_r60.json` so QuarryFloorDressing-R2 seats every hero rockfall,
    limestone bench, rubble apron, and gravel carpet deep into its own matching terrain earth berm!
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
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree

FOREST_TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(FOREST_TOOLS))

from continuous_meadow import surface as ground_surface_cm
from generate_slope_grass import SIDE, SOUTH, WEST, grid_at
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, warped_noise

WEST = int(WEST)    # -624
SOUTH = int(SOUTH)  # -320
SEED = 2026121660

QUARRY_CX_M = -484.0
QUARRY_CY_M = 290.0

# Authoritative upstream bases (read-only)
R59_TER = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryLakeSlope-R59/Terrain")
HL_ROADMIX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild/RoadMix")
QUARRY_CSV = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/quarry.csv")
BANKS_INL = Path("D:/FPS3D/FPSGAME/Source/FPSGAME/WorldGeneration/TemperateQuarryBanks.inl")

# New R60 output roots
OUT_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryFloorUpgrade-R60")
OUT_REVIEWS = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryFloorUpgrade-R60")

# Exact unified R48/HunterLodge/RoadVerge-R58 RoadMix shader field domain (forest_road_mix.ush line 45!)
FIELD_ORIGIN = (-544.0, -72.0)
FIELD_SIZE = (832.0, 1032.0)

# Protected structures in quarry-local metres (cx, cy, yaw_deg, hx, hy)
# CampGate posts locked on left/right wings so center haul road wheel ruts glide through cleanly!
LOCKED_STRUCTURES_M = [
    ("MasonWorkshop",  -12.40, -14.40, -102.0, 6.8, 7.6),
    ("WorkerShelter",    8.60, -12.20,   96.0, 5.6, 6.8),
    ("HeavyDerrick",     9.20, -19.60,  -22.0, 3.8, 3.4),
    ("LoadingDock",      4.60, -19.40,  -90.0, 5.6, 2.6),
    ("CliffScaffold",  -14.20,   2.60,  -82.0, 3.2, 4.5),
    ("CampGate_L",      -4.60, -25.80,    0.0, 2.4, 2.8),
    ("CampGate_R",       4.60, -25.80,    0.0, 2.4, 2.8),
    ("ChiselStation1",  -4.20, -10.80,   78.0, 2.6, 2.4),
    ("ChiselStation2",  -6.80, -16.60,   78.0, 2.4, 2.2),
    ("TallyBooth",      -5.20, -23.80,    0.0, 2.4, 2.2),
    ("HorseTrough",      4.80, -23.40,    0.0, 2.4, 1.9),
    ("MiningSeam",     -12.20,  -3.00,    0.0, 2.6, 2.6),
]

# Main curving quarry haul track & cavern spur (identical to author_quarry_floor_dressing_r1.py!)
HAUL_TRACK_MAIN_M = np.array([
    [ 0.0, -35.5], [ 0.0, -29.0], [ 0.0, -25.8], [ 0.6, -21.0], [ 0.2, -16.0],
    [-0.8, -11.0], [-2.2,  -5.5], [-3.2,   0.5], [-3.2,   6.5], [-3.8,  12.5],
    [-1.2,  18.5], [ 2.4,  24.5], [ 6.2,  30.5], [ 9.8,  36.5], [12.2,  42.0],
], dtype=np.float64)

HAUL_TRACK_CAVERN_M = np.array([
    [-3.2, 6.5], [-5.0, 10.5], [-7.2, 13.8], [-9.2, 16.0],
], dtype=np.float64)

# Rainwater erosion runoff rills winding downhill across the deep pit ramp (local XY metres)
WASH_RILL_EAST_M = np.array([
    [13.5, 42.0], [11.2, 35.5], [8.8, 29.0], [7.2, 22.0], [5.8, 15.0], [4.2, 8.0], [2.4, 2.0],
], dtype=np.float64)

WASH_RILL_WEST_M = np.array([
    [2.5, 40.5], [0.2, 34.0], [-1.8, 27.5], [-3.8, 21.5], [-5.2, 15.5],
], dtype=np.float64)

# Shared deterministic earth-berm / scree-mound specs beneath every cliff-toe rockfall & deep-pit outcrop!
# Format: (lx_m, ly_m, radius_x_m, radius_y_m, yaw_deg, height_m, kind)
ROCKFALL_MOUNDS_M = [
    # Visible East Cliff-Toe Banked Talus Cones (lx ~ +11..+17, ly ~ -4..+38)
    (12.2, -3.2, 3.6, 4.4,  10.0, 0.34, "east_toe"),
    (12.8,  3.5, 4.2, 5.0,  -8.0, 0.48, "east_toe"),
    (13.4,  9.5, 4.4, 5.2,  15.0, 0.56, "east_toe"),
    (14.2, 15.8, 4.8, 5.5,  -6.0, 0.62, "east_toe"),
    (15.6, 22.5, 5.0, 5.8,  12.0, 0.66, "east_toe"),
    (17.2, 29.5, 5.2, 6.0,  -4.0, 0.68, "east_toe"),
    (18.5, 36.2, 5.0, 5.6,  14.0, 0.64, "east_toe"),
    # West Cliff-Toe Talus Fans (past Cavern mouth ly=+23..+40)
    (-4.2, 23.8, 3.8, 4.5, -18.0, 0.48, "west_toe"),
    (-2.8, 29.2, 4.0, 4.8,  10.0, 0.55, "west_toe"),
    (-1.4, 34.8, 4.4, 5.0, -12.0, 0.60, "west_toe"),
    ( 0.8, 39.5, 4.6, 5.2,   8.0, 0.62, "west_toe"),
    # South Backwall Crest Limestone Benches (horizon silhouette in Panel 3 & 4!)
    ( 5.4, 41.6, 5.2, 4.6,  18.0, 0.72, "backwall"),
    (11.0, 43.2, 5.4, 4.8, -14.0, 0.70, "backwall"),
    (16.8, 41.8, 5.0, 4.6,  22.0, 0.68, "backwall"),
    ( 6.8, 35.8, 4.4, 4.0, -10.0, 0.52, "backwall"),
    # Mid-Pit Rocky Outcrop Islands & Extraction Work-Bench Berms
    ( 9.6,  5.5, 4.4, 4.8, -18.0, 0.34, "vignette_east"),
    (11.8, 22.8, 4.6, 4.6,  24.0, 0.44, "vignette_screen"),
    ( 1.8, 30.8, 4.8, 4.4, -32.0, 0.54, "vignette_backwall"),
    ( 4.6, 12.2, 3.8, 3.4,  28.0, 0.46, "mid_island"),
    ( 7.6, 17.8, 3.6, 3.2, -24.0, 0.44, "mid_island"),
    ( 9.4, 28.2, 3.8, 3.5,  16.0, 0.50, "mid_island"),
    ( 3.6, 20.6, 3.4, 3.0, -12.0, 0.38, "mid_island"),
    ( 6.2,  1.8, 3.4, 3.0,  20.0, 0.34, "mid_island"),
    (-6.0,  7.6, 3.2, 2.8, -15.0, 0.32, "mid_island"),
    # Central Yard & Gate Margin Earth/Scree Berms (breaks courtyard flatness while keeping 0.00 cm on all buildings!)
    ( 8.8, -3.5, 3.4, 3.8,  14.0, 0.30, "yard_berm"),
    (-8.8, -6.5, 3.0, 3.2, -22.0, 0.28, "yard_berm"),
    ( 8.6,-26.5, 3.4, 3.6,  18.0, 0.32, "yard_berm"),
    (-8.2,-27.2, 3.2, 3.5, -16.0, 0.30, "yard_berm"),
]


def load_banks():
    rows = [
        list(map(float, line.strip().strip("{},").split(",")))
        for line in BANKS_INL.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("{")
    ]
    return np.array(rows, dtype=np.float64) * 0.01


def obb_sdf_arr(lx, ly, cx, cy, yaw_deg, hx, hy):
    dx = lx - cx
    dy = ly - cy
    r = math.radians(-yaw_deg)
    ca, sa = math.cos(r), math.sin(r)
    rx = dx * ca - dy * sa
    ry = dx * sa + dy * ca
    qx = np.abs(rx) - hx
    qy = np.abs(ry) - hy
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0)


def resample_polyline(pts: np.ndarray, step: float = 0.4):
    seg = np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1]))
    s_in = np.r_[0.0, np.cumsum(seg)]
    s_out = np.linspace(0.0, float(s_in[-1]), max(20, int(round(s_in[-1] / step)) + 1))
    ox = np.interp(s_out, s_in, pts[:, 0])
    oy = np.interp(s_out, s_in, pts[:, 1])
    dense = np.column_stack((ox, oy))
    tang = np.gradient(dense, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-6)
    return dense, s_out, tang


def polyline_coords_2d(pts: np.ndarray, gx: np.ndarray, gy: np.ndarray):
    """Returns (dist_m, signed_lat_m, s_m, total_len_m, tx, ty) on 2D local grid (gx, gy)."""
    dense, s_arr, tang = resample_polyline(pts, step=0.35)
    tree = cKDTree(dense)
    q = np.column_stack((gx.ravel(), gy.ravel()))
    d, idx = tree.query(q)
    d = d.reshape(gx.shape).astype(np.float32)
    idx = idx.reshape(gx.shape)
    p0 = dense[idx]
    t0 = tang[idx]
    dx = gx - p0[..., 0]
    dy = gy - p0[..., 1]
    # Signed lateral offset perpendicular to tangent (-ty, tx)
    lat = (-t0[..., 1] * dx + t0[..., 0] * dy).astype(np.float32)
    s_m = s_arr[idx].astype(np.float32)
    return d, lat, s_m, float(s_arr[-1]), t0[..., 0].astype(np.float32), t0[..., 1].astype(np.float32)


def load_solid_quarry_rocks_local():
    skip = {
        "SM_QuarryRuinedShed", "SM_QuarryYardDerrick", "SM_QuarryDressingBench",
        "SM_QuarrySplitBlank", "SM_VillageAbandonedTimber",
        "SM_QuarryWestWorkingFace", "SM_QuarryEastLifts",
    }
    pts = []
    with QUARRY_CSV.open("r", newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if int(r.get("detail", 0)) != 0:
                continue
            mn = r["mesh"].split(".")[-1]
            if mn in skip:
                continue
            lx, ly = float(r["x"]) * 0.01, float(r["y"]) * 0.01
            if -60 <= lx <= 60 and -60 <= ly <= 65:
                pts.append((lx, ly))
    return np.array(pts, dtype=np.float32) if pts else np.zeros((0, 2), dtype=np.float32)


def build_quarry_floor_relief_r60():
    out_ter = OUT_SRC / "Terrain"
    out_rm = OUT_SRC / "RoadMix"
    OUT_SRC.mkdir(parents=True, exist_ok=True)
    OUT_REVIEWS.mkdir(parents=True, exist_ok=True)

    # 1) Copy authoritative QuarryLakeSlope-R59 Terrain + HunterLodge-R1 RoadMix verbatim first!
    if out_ter.exists():
        shutil.rmtree(out_ter)
    if out_rm.exists():
        shutil.rmtree(out_rm)
    shutil.copytree(R59_TER, out_ter)
    shutil.copytree(HL_ROADMIX, out_rm)

    rng = np.random.default_rng(SEED)

    z_orig_i16 = np.fromfile(out_ter / "region.i16", "<i2").reshape(SIDE, SIDE)
    z_orig_m = z_orig_i16.astype(np.float32) * 0.01
    cf_orig = np.asarray(Image.open(out_ter / "T_CliffField.png").convert("RGBA"))
    qclear_u8 = np.fromfile(out_ter / "quarry-clear.u8", "u1").reshape(SIDE, SIDE)

    yy_full, xx_full = np.mgrid[SOUTH:SOUTH + SIDE, WEST:WEST + SIDE].astype(np.float32)
    # Local quarry window strictly inside SM_ForestGround_00_04 & 01_04:
    #   world X in [-538..-446] (IX in {0, 1}), world Y in [260..319] (IY = 4 strictly < 320!)
    WX0, WX1 = -538, -446
    WY0, WY1 = 260, 319
    ix0, ix1 = WX0 - WEST, WX1 - WEST + 1
    iy0, iy1 = WY0 - SOUTH, WY1 - SOUTH + 1

    wx = xx_full[iy0:iy1, ix0:ix1]
    wy = yy_full[iy0:iy1, ix0:ix1]
    z0 = z_orig_m[iy0:iy1, ix0:ix1].copy()

    # World -> Quarry-Local (metres): lx = wy - 290, ly = -484 - wx
    lx = wy - QUARRY_CY_M
    ly = QUARRY_CX_M - wx

    # =========================================================================
    # 2) STRICT 0.00 CM PROTECTION & PIT-FLOOR ENVELOPE MASKS
    # =========================================================================
    banks = load_banks()
    ly_cl = np.clip(ly, banks[0, 0], banks[-1, 0])
    wt = np.interp(ly_cl, banks[:, 0], banks[:, 1]).astype(np.float32)
    et = np.interp(ly_cl, banks[:, 0], banks[:, 2]).astype(np.float32)

    # Pit floor mask (smoothly fades to 0.00 cm before cliff walls, backwall crest & tile border Y>=318!)
    in_w = smooth(-0.5, 3.0, lx - wt)
    in_e = smooth(-0.5, 3.0, et - lx)
    in_n = smooth(-35.5, -31.0, ly)
    in_s = 1.0 - smooth(41.5, 46.8, ly)
    tile_guard_y = 1.0 - smooth(315.5, 318.2, wy)  # 0.00 cm by Y=318.2 (< 320 river tile border!)
    tile_guard_x = smooth(-536.0, -532.0, wx) * (1.0 - smooth(-450.5, -447.0, wx))
    pit_env = (in_w * in_e * in_n * in_s * tile_guard_y * tile_guard_x).astype(np.float32)

    # Protect ALL QuarryCamp hero structures & stations (0.00 cm inside foundation + 25cm skirt, crisp 0.25->1.85 m ramp
    # so twin cart wheel ruts glide cleanly right through the Gate Throat and Central Yard corridor!)
    struct_sdf = np.full_like(lx, 999.0)
    for _, cx, cy, yaw, hx, hy in LOCKED_STRUCTURES_M:
        struct_sdf = np.minimum(struct_sdf, obb_sdf_arr(lx, ly, cx, cy, yaw, hx, hy))
    m_struct = smooth(0.25, 1.85, struct_sdf)

    # Protect White Cliffs Cavern entrance & stone portal threshold (-10.25, +16.80)
    d_cav = np.hypot(lx - (-10.25), ly - 16.80)
    m_cavern = smooth(5.2, 8.8, d_cav)

    # Protect existing solid White Cliffs boulders (detail=0 in quarry.csv)
    solid_pts = load_solid_quarry_rocks_local()
    if len(solid_pts):
        d_srock = cKDTree(solid_pts).query(np.column_stack((lx.ravel(), ly.ravel())))[0].reshape(lx.shape).astype(np.float32)
        m_srock = smooth(1.6, 3.6, d_srock)
    else:
        m_srock = np.ones_like(lx, dtype=np.float32)

    # Combined safety mask for floor sculpting (exact 0.0 on all buildings, cavern & borders!)
    safe_floor = (pit_env * m_struct * m_cavern * m_srock).astype(np.float32)

    # =========================================================================
    # 3) 4-LAYER GEOLOGICAL QUARRY FLOOR HEIGHTMAP RELIEF (2m NANITE-CRISP!)
    # =========================================================================
    n_broad = warped_noise(rng, wx, wy, 10.0, 2.6, ((16.0, 0.50), (7.8, 0.34), (3.8, 0.16)))
    n_med = warped_noise(rng, wx + 29.1, wy - 14.7, 6.5, 1.8, ((8.5, 0.55), (4.2, 0.45)))
    n_fine = fbm_field(rng, wx - 11.4, wy + 22.8, [(4.8, 0.58), (2.4, 0.42)])
    n_lat = fbm_field(rng, wx + 5.2, wy - 8.9, [(13.0, 0.65), (5.5, 0.35)])

    # --- Layer A: RoadVerge-R58 Plan B Quarry Haul Track (Twin Wheel Ruts + Crown + Outer Grader Lip) ---
    d_m, lat_m, s_m, len_m, tx_m, ty_m = polyline_coords_2d(HAUL_TRACK_MAIN_M, lx, ly)
    d_c, lat_c, s_c, len_c, tx_c, ty_c = polyline_coords_2d(HAUL_TRACK_CAVERN_M, lx, ly)
    use_m = d_m <= d_c
    d_haul = np.where(use_m, d_m, d_c)
    lat_haul = np.where(use_m, lat_m, lat_c)
    tx_haul = np.where(use_m, tx_m, tx_c)
    ty_haul = np.where(use_m, ty_m, ty_c)
    end_fade = np.where(
        use_m,
        smooth(0.0, 3.0, s_m) * smooth(0.0, 4.0, len_m - s_m),
        smooth(0.0, 3.0, s_c) * smooth(0.0, 3.5, len_c - s_c),
    )

    corridor = (1.0 - smooth(3.2, 5.2, d_haul)) * end_fade
    lat_sh = lat_haul - 0.24 * n_lat
    # Twin cart wheel ruts at +/-1.25 m (clean on 2m Nanite triangles!)
    rut_l = np.exp(-((lat_sh - 1.25) / 0.72) ** 2)
    rut_r = np.exp(-((lat_sh + 1.25) / 0.72) ** 2)
    wear_mod = np.clip(0.84 + 0.28 * n_med, 0.50, 1.28)
    rut_carve = -0.165 * wear_mod * (rut_l + rut_r)
    crown_lift = 0.095 * np.exp(-(lat_sh / 0.75) ** 2) * np.clip(0.90 - 0.20 * n_med, 0.55, 1.15)
    # Grader-pushed earth/gravel shoulder lip along |lat| ~ 2.9..4.2 m
    shoulder_lip = 0.145 * np.exp(-((np.abs(lat_sh) - 3.15) / 0.95) ** 2) * np.clip(0.72 + 0.42 * n_broad, 0.25, 1.25)
    long_roll = 0.065 * n_broad * (1.0 - smooth(2.2, 4.2, d_haul))
    delta_haul = (rut_carve + crown_lift + shoulder_lip + long_roll) * corridor

    # --- Layer B: Sculpted Earth/Scree Mounds Directly Under Every Rockfall & Deep-Pit Outcrop ---
    # Strictly fade mounds down before the haul lane (d_haul > 2.6 m) so carts never hit a mound!
    off_haul = smooth(2.2, 4.4, d_haul)
    delta_mounds = np.zeros_like(lx, dtype=np.float32)
    for mx, my, rx_m, ry_m, myaw, mh, mkind in ROCKFALL_MOUNDS_M:
        dx = lx - mx
        dy = ly - my
        rad = math.radians(-myaw)
        ca, sa = math.cos(rad), math.sin(rad)
        u_loc = (dx * ca - dy * sa) / rx_m
        v_loc = (dx * sa + dy * ca) / ry_m
        # Organic domain-warped pillow footprint (never a perfect circle!)
        r2 = (u_loc + 0.22 * n_med) ** 2 + (v_loc + 0.22 * n_fine) ** 2
        bell = np.exp(-1.55 * r2) * (1.0 - smooth(0.85, 1.85, np.sqrt(np.maximum(0.0, r2))))
        # Smooth union (max-blend with subtle stacking) so adjacent cliff-toe cones merge into continuous talus aprons!
        contrib = (mh * bell * (0.88 + 0.22 * n_fine)).astype(np.float32)
        delta_mounds = np.maximum(delta_mounds, contrib) + 0.18 * np.minimum(delta_mounds, contrib)
    delta_mounds *= off_haul

    # --- Layer C: Stepped Limestone Extraction Benches & Organic Floor Undulation (Deep Pit + Courtyard Margins!) ---
    # Deep pit zone (ly > +3 m): transform flat sand ramp into weathered undulating quarry lifts & hummocks!
    deep_w = smooth(1.0, 9.0, ly) * off_haul
    yard_w = (1.0 - deep_w) * smooth(2.4, 4.8, d_haul)

    # 3 weathered terraced limestone extraction benches across ly ~ 12, 23, 34 m (domain-warped -> organic natural rock benches!)
    ly_warped = ly + 2.6 * n_broad + 1.1 * n_med
    bench_wave = (
        0.30 * np.sin((ly_warped - 10.5) * (2.0 * math.pi / 11.2))
        + 0.14 * np.sin((ly_warped - 10.5) * (4.0 * math.pi / 11.2) + 0.6)
    ) * smooth(5.0, 13.0, ly) * (1.0 - smooth(38.0, 44.5, ly))

    # Multi-scale natural uneven quarry earth relief (catches crisp low-angle sunlight shadows!)
    deep_undul = (0.30 * n_broad + 0.18 * n_med + 0.10 * n_fine + bench_wave) * deep_w
    yard_undul = (0.14 * n_broad + 0.09 * n_med + 0.05 * n_fine) * yard_w

    # --- Layer D: 2 Organic Rainwater Erosion Wash Rills / Drainage Swales (-18..-30 cm) ---
    d_re, _, s_re, len_re, tx_re, ty_re = polyline_coords_2d(WASH_RILL_EAST_M, lx, ly)
    d_rw, _, s_rw, len_rw, tx_rw, ty_rw = polyline_coords_2d(WASH_RILL_WEST_M, lx, ly)
    fade_re = smooth(0.0, 3.5, s_re) * smooth(0.0, 4.0, len_re - s_re)
    fade_rw = smooth(0.0, 3.0, s_rw) * smooth(0.0, 3.5, len_rw - s_rw)
    rill_e = -0.29 * np.exp(-((d_re / (1.45 + 0.35 * n_med)) ** 2)) * fade_re
    rill_w = -0.24 * np.exp(-((d_rw / (1.35 + 0.30 * n_med)) ** 2)) * fade_rw
    delta_rills = (rill_e + rill_w) * smooth(1.6, 3.2, d_haul)

    # Combine all 4 sculpted layers & apply strict zero-drift protection!
    raw_delta_m = (delta_haul + delta_mounds + deep_undul + yard_undul + delta_rills) * safe_floor
    # Gentle 0.75 m Gaussian anti-aliasing so 2m Nanite mesh triangles stay silky smooth with zero spikes
    smooth_delta_m = gaussian_filter(raw_delta_m, sigma=0.75) * np.where(safe_floor > 0.01, 1.0, 0.0)
    # Soft-clamp range: [-42 cm, +85 cm] (keeps everything realistic, dramatic & easily walkable!)
    delta_m = np.where(
        smooth_delta_m >= 0.0,
        0.85 * np.tanh(smooth_delta_m / 0.85),
        0.42 * np.tanh(smooth_delta_m / 0.42),
    ).astype(np.float32)
    # Exact zero wherever safe_floor < 0.02
    delta_m[safe_floor < 0.02] = 0.0

    # Write back into full 1025x1025 region.i16
    delta_cm_w = np.rint(delta_m * 100.0).astype("<i2")
    delta_cm_full = np.zeros((SIDE, SIDE), dtype="<i2")
    delta_cm_full[iy0:iy1, ix0:ix1] = delta_cm_w
    z_new_i16 = (z_orig_i16.astype(np.int32) + delta_cm_full.astype(np.int32)).astype("<i2")
    z_new_i16.tofile(out_ter / "region.i16")
    z_new_m = z_new_i16.astype(np.float32) * 0.01

    # =========================================================================
    # 4) SYNCHRONIZE T_CliffField NORMALS, meadow-fine.f32 Z, AND ROADMIX / TRACKFRAMES FIELDS!
    # =========================================================================
    changed_mask = delta_cm_full != 0
    dist_chg = distance_transform_edt(~changed_mask).astype(np.float32)
    norm_w_1024 = (1.0 - smooth(0.5, 4.0, dist_chg[:-1, :-1])).astype(np.float32)

    z_sm_13 = gaussian_filter(z_new_m, sigma=1.15)
    gy_13, gx_13 = np.gradient(z_sm_13)
    inv_n = 1.0 / np.sqrt(gx_13 * gx_13 + gy_13 * gy_13 + 1.0)
    nx_1025 = 0.5 - 0.5 * gx_13 * inv_n
    ny_1025 = 0.5 - 0.5 * gy_13 * inv_n
    cf_new = cf_orig.copy()
    cf_g = 0.25 * (nx_1025[:-1, :-1] + nx_1025[1:, :-1] + nx_1025[:-1, 1:] + nx_1025[1:, 1:])
    cf_b = 0.25 * (ny_1025[:-1, :-1] + ny_1025[1:, :-1] + ny_1025[:-1, 1:] + ny_1025[1:, 1:])
    cf_new[..., 1] = np.rint((cf_orig[..., 1] / 255.0 * (1.0 - norm_w_1024) + cf_g * norm_w_1024).clip(0, 1) * 255.0).astype("u1")
    cf_new[..., 2] = np.rint((cf_orig[..., 2] / 255.0 * (1.0 - norm_w_1024) + cf_b * norm_w_1024).clip(0, 1) * 255.0).astype("u1")
    Image.fromarray(cf_new).save(out_ter / "T_CliffField.png")

    # Re-project meadow-fine.f32 Z (for any grass clumps near quarry rim)
    fine = np.fromfile(out_ter / "meadow-fine.f32", "<f4").reshape(-1, 8).copy()
    fpx, fpy = fine[:, 0] * 0.01, fine[:, 1] * 0.01
    dz_fine = ground_surface_cm(z_new_i16, fpx, fpy) - ground_surface_cm(z_orig_i16, fpx, fpy)
    fine[:, 2] += dz_fine
    fine.tofile(out_ter / "meadow-fine.f32")

    # Ensure paint.rg8 RoadWeight (R) is cleanly >= 244 across the interior pit floor so M_ForestReferenceMesh's
    # RoadVerge-R58 4-step POM stony/gravel/mud/limestone shader drives 100% of the pit floor (zero green grass bleed!)
    paint_full = np.fromfile(out_ter / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()
    p_r = paint_full[iy0:iy1, ix0:ix1, 0].astype(np.float32)
    pit_floor_core = smooth(0.25, 0.72, pit_env)
    target_pr = np.maximum(p_r, 248.0 * pit_floor_core)
    paint_full[iy0:iy1, ix0:ix1, 0] = np.rint(np.clip(target_pr, 0, 255)).astype("u1")
    paint_full.tofile(out_ter / "paint.rg8")

    # Update T_RoadMixField.png & T_TrackFrames.png ONLY inside the Quarry pit (2048x2048 RGBA)!
    # Injects topography-coupled pale limestone scree on mounds, warm quarry clay-earth on open benches,
    # damp dark silt/mud pooling inside wheel ruts & rainwater erosion rills, AND exact world-space track
    # tangents in T_TrackFrames.GB so forest_road_mix.ush renders 3-step POM flow-aligned cart ruts!
    rmf = np.asarray(Image.open(out_rm / "T_RoadMixField.png").convert("RGBA")).copy()
    tf = np.asarray(Image.open(out_rm / "T_TrackFrames.png").convert("RGBA")).copy()
    fh, fw = rmf.shape[:2]
    fx_step = FIELD_SIZE[0] / fw
    fy_step = FIELD_SIZE[1] / fh

    # Sub-box covering Quarry pit ONLY: wx in [-538..-446], wy in [260..320]
    fi_x0 = max(0, int(math.floor((WX0 - FIELD_ORIGIN[0]) / fx_step)))
    fi_x1 = min(fw, int(math.ceil((WX1 - FIELD_ORIGIN[0]) / fx_step)) + 1)
    fi_y0 = max(0, int(math.floor((WY0 - FIELD_ORIGIN[1]) / fy_step)))
    fi_y1 = min(fh, int(math.ceil((WY1 - FIELD_ORIGIN[1]) / fy_step)) + 1)

    fyy, fxx = np.indices((fi_y1 - fi_y0, fi_x1 - fi_x0), dtype=np.float32)
    fwx = FIELD_ORIGIN[0] + (fi_x0 + fxx + 0.5) * fx_step
    fwy = FIELD_ORIGIN[1] + (fi_y0 + fyy + 0.5) * fy_step

    # Convert local track & rill tangents (tlx, tly) -> world-space (twx = -tly, twy = +tlx)
    ruts_grid = np.clip(-rut_carve / 0.16, 0.0, 1.0) * corridor
    rills_grid = np.clip(-delta_rills / 0.26, 0.0, 1.0)
    use_rill_e = d_re <= d_rw
    tx_rill = np.where(use_rill_e, tx_re, tx_rw)
    ty_rill = np.where(use_rill_e, ty_re, ty_rw)
    # Blend tangent smoothly: haul corridor drives haul tangent, wash rills drive rill tangent off-road
    use_haul_t = ruts_grid >= rills_grid * 0.65
    tlx_flow = np.where(use_haul_t, tx_haul, tx_rill)
    tly_flow = np.where(use_haul_t, ty_haul, ty_rill)
    twx_grid = -tly_flow
    twy_grid = tlx_flow

    # Sample our sculpted terrain fields at exact texel centers!
    f_pit = grid_at(pit_env, fwx, fwy, west=WX0, south=WY0, step=1.0)
    f_delta = grid_at(delta_m, fwx, fwy, west=WX0, south=WY0, step=1.0)
    f_mound = grid_at(delta_mounds, fwx, fwy, west=WX0, south=WY0, step=1.0)
    f_ruts = grid_at(ruts_grid, fwx, fwy, west=WX0, south=WY0, step=1.0)
    f_rills = grid_at(rills_grid, fwx, fwy, west=WX0, south=WY0, step=1.0)
    f_corr = grid_at(corridor, fwx, fwy, west=WX0, south=WY0, step=1.0)
    f_twx = grid_at(twx_grid, fwx, fwy, west=WX0, south=WY0, step=1.0)
    f_twy = grid_at(twy_grid, fwx, fwy, west=WX0, south=WY0, step=1.0)
    t_len = np.hypot(f_twx, f_twy)
    f_twx = np.where(t_len > 0.05, f_twx / np.maximum(t_len, 1e-5), -1.0)
    f_twy = np.where(t_len > 0.05, f_twy / np.maximum(t_len, 1e-5), 0.0)

    f_n1 = warped_noise(rng, fwx, fwy, 6.0, 1.6, ((12.0, 0.50), (5.0, 0.32), (2.2, 0.18)))
    f_n2 = fbm_field(rng, fwx + 19.0, fwy - 7.0, [(3.5, 0.60), (1.4, 0.40)])

    # Quarry floor material mix mask (strictly 0 outside pit_env!)
    q_blend = smooth(0.08, 0.55, f_pit)
    # G channel (gravDrive):
    #   - Keep 0.40..0.72 in muddy ruts, wash rills & warm clay pockets so DarkMud + FineStony + Dry/MudTire POM shine!
    #   - Push 0.90..0.98 on sculpted limestone scree mounds & rocky shoulders so pale crushed limestone pops!
    grav_target = np.clip(
        0.72 + 0.18 * f_n1 + 0.09 * f_n2
        + 0.26 * smooth(0.08, 0.32, f_mound)
        - 0.32 * np.maximum(f_ruts, f_rills),
        0.36, 0.98,
    )
    # A channel (macro tint: lower=cooler pale limestone scree, higher=warmer ochre quarry earth)
    macro_target = np.clip(
        0.38 + 0.18 * f_n1 + 0.08 * f_n2
        - 0.16 * smooth(0.08, 0.32, f_mound)
        + 0.18 * np.maximum(f_ruts, f_rills),
        0.14, 0.72,
    )
    # TrackFrames.R (rut/track wear — drives forest_road_mix.ush 3-step POM DryTire/MudTire!),
    # TrackFrames.G/B (world-space flow tangent!), TrackFrames.A (mudDrive — rich dark damp silt in ruts/rills,
    # calibrated <= 0.55 so dry midday sun shows matte damp earth with ZERO fake mirror puddles, while RainWetness blooms puddles!)
    hollow_w = smooth(-0.04, -0.22, f_delta)  # concave depressions!
    mud_target = np.clip(
        0.10 + 0.12 * np.clip(-f_n1, 0.0, 1.0)
        + 0.36 * f_ruts
        + 0.38 * f_rills
        + 0.18 * hollow_w
        - 0.22 * smooth(0.08, 0.32, f_mound),
        0.02, 0.55,
    )
    wear_target = np.clip(0.08 + 0.68 * f_ruts + 0.16 * f_corr + 0.32 * f_rills + 0.08 * f_n2, 0.04, 0.78)
    flow_g_target = np.clip(f_twx * 0.5 + 0.5, 0.0, 1.0)
    flow_b_target = np.clip(f_twy * 0.5 + 0.5, 0.0, 1.0)

    old_r = rmf[fi_y0:fi_y1, fi_x0:fi_x1, 0].astype(np.float32) / 255.0
    old_g = rmf[fi_y0:fi_y1, fi_x0:fi_x1, 1].astype(np.float32) / 255.0
    old_a = rmf[fi_y0:fi_y1, fi_x0:fi_x1, 3].astype(np.float32) / 255.0
    rmf[fi_y0:fi_y1, fi_x0:fi_x1, 0] = np.rint(np.maximum(old_r, q_blend * 0.99).clip(0, 1) * 255.0).astype("u1")
    rmf[fi_y0:fi_y1, fi_x0:fi_x1, 1] = np.rint((old_g * (1.0 - q_blend) + grav_target * q_blend).clip(0, 1) * 255.0).astype("u1")
    rmf[fi_y0:fi_y1, fi_x0:fi_x1, 3] = np.rint((old_a * (1.0 - q_blend) + macro_target * q_blend).clip(0, 1) * 255.0).astype("u1")

    old_tfr = tf[fi_y0:fi_y1, fi_x0:fi_x1, 0].astype(np.float32) / 255.0
    old_tfg = tf[fi_y0:fi_y1, fi_x0:fi_x1, 1].astype(np.float32) / 255.0
    old_tfb = tf[fi_y0:fi_y1, fi_x0:fi_x1, 2].astype(np.float32) / 255.0
    old_tfa = tf[fi_y0:fi_y1, fi_x0:fi_x1, 3].astype(np.float32) / 255.0
    tf[fi_y0:fi_y1, fi_x0:fi_x1, 0] = np.rint((old_tfr * (1.0 - q_blend) + wear_target * q_blend).clip(0, 1) * 255.0).astype("u1")
    tf[fi_y0:fi_y1, fi_x0:fi_x1, 1] = np.rint((old_tfg * (1.0 - q_blend) + flow_g_target * q_blend).clip(0, 1) * 255.0).astype("u1")
    tf[fi_y0:fi_y1, fi_x0:fi_x1, 2] = np.rint((old_tfb * (1.0 - q_blend) + flow_b_target * q_blend).clip(0, 1) * 255.0).astype("u1")
    tf[fi_y0:fi_y1, fi_x0:fi_x1, 3] = np.rint((old_tfa * (1.0 - q_blend) + mud_target * q_blend).clip(0, 1) * 255.0).astype("u1")

    Image.fromarray(rmf).save(out_rm / "T_RoadMixField.png")
    Image.fromarray(tf).save(out_rm / "T_TrackFrames.png")

    # Export mound specs JSON so QuarryFloorDressing-R2 aligns hero rockfalls 1:1 onto sculpted earth mounds!
    mounds_json = [
        {"lx_m": m[0], "ly_m": m[1], "rx_m": m[2], "ry_m": m[3], "yaw_deg": m[4], "height_m": m[5], "kind": m[6]}
        for m in ROCKFALL_MOUNDS_M
    ]
    (out_ter / "quarry_floor_mounds_r60.json").write_text(json.dumps(mounds_json, indent=2) + "\n", encoding="utf-8")

    # =========================================================================
    # 5) STRICT ZERO-DRIFT SAFETY AUDIT & DIAGNOSTIC SHEET
    # =========================================================================
    chg_y, chg_x = np.where(changed_mask)
    touched_tiles = sorted({
        f"{int((x) // 128):02d}_{int((y) // 128):02d}"
        for x, y in zip(chg_x, chg_y)
    })
    allowed_tiles = {"00_04", "01_04"}
    tile_leak = sorted(set(touched_tiles) - allowed_tiles)

    ls_delta = int(np.abs(delta_cm_full[68:573, 372:877]).max())
    river_tile_delta = int(np.abs(delta_cm_full[(320 - SOUTH):, :]).max())
    struct_max_delta = int(np.abs(delta_cm_w[struct_sdf <= 0.2]).max()) if np.any(struct_sdf <= 0.2) else 0
    cavern_max_delta = int(np.abs(delta_cm_w[d_cav <= 5.0]).max()) if np.any(d_cav <= 5.0) else 0

    # Measure deep-pit high-pass micro-relief increase (before vs after!)
    deep_sl = (ly >= 6.0) & (ly <= 40.0) & (pit_env > 0.5)
    z0_hp = z0 - gaussian_filter(z0, sigma=2.5)
    z1_w = z_new_m[iy0:iy1, ix0:ix1]
    z1_hp = z1_w - gaussian_filter(z1_w, sigma=2.5)
    gy_new, gx_new = np.gradient(z1_w)
    slp_new = np.degrees(np.arctan(np.hypot(gx_new, gy_new)))
    haul_max_slp = float(slp_new[(d_haul <= 2.2) & (pit_env > 0.6)].max())

    all_clear = (
        len(tile_leak) == 0
        and ls_delta == 0
        and river_tile_delta == 0
        and struct_max_delta == 0
        and cavern_max_delta == 0
    )

    audit = {
        "batch": "QuarryFloorUpgrade-R60",
        "base": str(R59_TER),
        "changed_knots": int(changed_mask.sum()),
        "delta_cm_min": int(delta_cm_full.min()),
        "delta_cm_max": int(delta_cm_full.max()),
        "touched_tiles": touched_tiles,
        "tile_leak": tile_leak,
        "landscape_max_delta_cm": ls_delta,
        "river_tile_y320_max_delta_cm": river_tile_delta,
        "structures_max_delta_cm": struct_max_delta,
        "cavern_threshold_max_delta_cm": cavern_max_delta,
        "deep_pit_hp25_rms_cm_before": round(float(z0_hp[deep_sl].std() * 100.0), 1),
        "deep_pit_hp25_rms_cm_after": round(float(z1_hp[deep_sl].std() * 100.0), 1),
        "haul_track_max_slope_deg": round(haul_max_slp, 1),
        "mounds_count": len(ROCKFALL_MOUNDS_M),
        "all_safety_gates_clear": all_clear,
    }
    (out_ter / "quarry-floor-relief-r60-audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    render_floor_relief_sheet(
        z0, z1_w, delta_m, lx, ly, struct_sdf, d_cav, audit,
        OUT_REVIEWS / "QuarryFloorRelief_R60_BeforeAfter.png",
    )
    print(json.dumps(audit, indent=2, ensure_ascii=False))
    if not all_clear:
        raise RuntimeError("QuarryFloorUpgrade-R60 safety gate FAILED!")
    print("QUARRY_FLOOR_RELIEF_R60_PREP_DONE")


def render_floor_relief_sheet(z0, z1, delta_m, lx, ly, struct_sdf, d_cav, audit, out_path: Path):
    """Render 2x2 low-angle raking hillshade Before vs After + Relief Delta + Topographic Curvature."""
    ls = LightSource(azdeg=295, altdeg=24)  # Crisp raking sunlight exposes every wheel rut, berm & mound!
    sh0 = ls.hillshade(z0, vert_exag=2.4, dx=1.0, dy=1.0)
    sh1 = ls.hillshade(z1, vert_exag=2.4, dx=1.0, dy=1.0)
    extent = [-538, -446, 260, 319]  # [wx0, wx1, wy0, wy1]

    fig, axes = plt.subplots(2, 2, figsize=(15.0, 10.5), dpi=135, facecolor="#14171a")

    ax = axes[0, 0]
    ax.imshow(sh0, cmap="gray", vmin=0.1, vmax=1.0, extent=extent, origin="lower")
    ax.contour(z0, levels=np.arange(12, 34, 1.0), colors="#ffd87a", linewidths=0.45, alpha=0.55, extent=extent, origin="lower")
    ax.set_title(f"BEFORE (Flat Quarry Floor) — Deep Pit Micro-Relief RMS={audit['deep_pit_hp25_rms_cm_before']} cm", color="#f0e8d8", fontsize=10.5)

    ax = axes[0, 1]
    ax.imshow(sh1, cmap="gray", vmin=0.1, vmax=1.0, extent=extent, origin="lower")
    ax.contour(z1, levels=np.arange(12, 34, 1.0), colors="#7affb2", linewidths=0.45, alpha=0.55, extent=extent, origin="lower")
    ax.set_title(f"AFTER (R60 Sculpted Relief) — RMS={audit['deep_pit_hp25_rms_cm_after']} cm (Ruts + Benches + Rockfall Mounds + Rills)", color="#c6f5c9", fontsize=10.5)

    ax = axes[1, 0]
    im = ax.imshow(delta_m * 100.0, cmap="RdBu_r", vmin=-38.0, vmax=65.0, extent=extent, origin="lower")
    ax.contour(struct_sdf, levels=[0.0], colors=["#00ff88"], linewidths=1.3, extent=extent, origin="lower")
    ax.contour(d_cav, levels=[5.2], colors=["#00e5ff"], linewidths=1.3, extent=extent, origin="lower")
    # Plot haul track in world coords (wx=-484-ly, wy=290+lx)
    ax.plot(-484.0 - HAUL_TRACK_MAIN_M[:, 1], 290.0 + HAUL_TRACK_MAIN_M[:, 0], color="#ffe066", lw=1.4, ls="--", label="Haul Track")
    cb = fig.colorbar(im, ax=ax, fraction=0.042, pad=0.02)
    cb.set_label("Delta Z (cm) [Blue=Rut/Rill, Red=Rockfall Earth Mound]", color="#ddd")
    cb.ax.yaxis.set_tick_params(color="#ddd", labelcolor="#ddd")
    ax.set_title(f"Sculpted Height Delta [{audit['delta_cm_min']}..{audit['delta_cm_max']:+d} cm] — Buildings/Cavern=0.00 cm", color="#f0e8d8", fontsize=10.5)

    ax = axes[1, 1]
    gy, gx = np.gradient(z1)
    slp = np.degrees(np.arctan(np.hypot(gx, gy)))
    im2 = ax.imshow(slp, cmap="turbo", vmin=0.0, vmax=35.0, extent=extent, origin="lower")
    ax.plot(-484.0 - HAUL_TRACK_MAIN_M[:, 1], 290.0 + HAUL_TRACK_MAIN_M[:, 0], color="#ffffff", lw=1.4, ls="--")
    for mx, my, _, _, _, _, _ in ROCKFALL_MOUNDS_M:
        ax.scatter(-484.0 - my, 290.0 + mx, s=26, c="#00ffcc", edgecolors="black", lw=0.6)
    cb2 = fig.colorbar(im2, ax=ax, fraction=0.042, pad=0.02)
    cb2.set_label("Slope (deg)", color="#ddd")
    cb2.ax.yaxis.set_tick_params(color="#ddd", labelcolor="#ddd")
    ax.set_title(f"AFTER Slope (deg) — Haul Max={audit['haul_track_max_slope_deg']}°, {audit['mounds_count']} Earth-Skirt Rockfall Mounds", color="#f0e8d8", fontsize=10.5)

    for a in axes.ravel():
        a.set_xlabel("World X (m) [Left=Deep Pit South, Right=Gate North]", color="#ccc", fontsize=9)
        a.set_ylabel("World Y (m) [Bottom=West Cliff/Cavern, Top=East Cliff]", color="#ccc", fontsize=9)
        a.tick_params(colors="#bbb", labelsize=8)
    plt.tight_layout(pad=1.4)
    fig.savefig(out_path, dpi=135, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    build_quarry_floor_relief_r60()
