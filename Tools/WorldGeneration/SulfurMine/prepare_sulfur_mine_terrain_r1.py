"""Prepare SulfurMine-R1 V3.3 (Site A: Observatory South Bare-Rock Escarpment, Center=(-307, +227) m):
  - Non-destructively clones the authoritative SteamWorkshop-R1 baseline (0.00 cm drift across
    Landscape [-252..+252], Village, Quarry, LumberMill, WitchHut, Observatory, HunterLodge,
    FishingCabin, IronMine, and SteamWorkshop!).
  - Grades Site A's 3-tier geothermal sulfur mine amphitheater strictly outside [-252..+252] WITH
    NATURAL NON-FLAT MICRO-UNDULATION (+-8..18 cm rolling volcanic relief, carved curved wagon wheel
    ruts, drainage swales toward the acid pool, and cliff-toe rocky humps), pinning flat ONLY under
    tight structure/rail/kiln footprints so zero corners hover while the yard NEVER reads flat!
  - Grades a ~73 m spur wagon road (< 4% max grade) from quarry-road.csv (-335.3, +299.7, Z=-2.21 m)
    west to the Sulfur Mine Gate Arch (-329.5, +246.5, Z=-2.20 m), painted 100% into the existing
    R48 Road shader domain (+0.00 MB VRAM!) and lined with vetted RoadVerge-R58 PCG boulders,
    pebbles, fallen branches, ferns & verge grass along BOTH the spur road and compound perimeter rim.
  - Emits 512x512 16-bit mm heightmap `H_SulfurMine_R1.png` (76x76 m), 1024x1024 secondary-authored
    maps `T_SM_GroundZoneMask.png`, `T_SM_UsageWearMap.png`, `T_SM_TrackFlowMap.png` (1:1 IronMine-R5
    6-Step POM ground shader standard!), and `workground_vis_offset_cm.f32` (256x256 exact visual
    height offset LUT for 0.0 cm prop grounding).
"""
from __future__ import annotations

import csv
import json
import math
import shutil
import struct
import sys
import zlib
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
from prepare_road_relief_r48 import fbm_field, load_road, road_coords

WEST_I = int(WEST)    # -624
SOUTH_I = int(SOUTH)  # -320
SEED = 2026122702

SW_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SteamWorkshop-R1")
R48_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadUpgrade-R48")
OUT_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SulfurMine-R1/TerrainBuild")
REV_DIR   = Path("F:/FPSGAMEData/ArtReviews/SulfurMine_R1")

# Exact SteamWorkshop-R1 unified R48 Road shader domain (Site A & spur road lie 100% inside -> +0.00 MB VRAM!)
FIELD_ORIGIN = (-544.0, -240.0)
FIELD_SIZE   = ( 832.0, 1200.0)

# Authoritative Site A Origin & Datums (World metres; +X North/Uphill, +Y East/Road)
SM_ORIGIN_X = -307.0
SM_ORIGIN_Y =  227.0
SM_DATUM_M  =   -2.20   # Tier 1 Lower Yard datum = Local Z 0.00 m
Z_T1_M      =   -2.20   # Local  0.00 m
Z_POOL_FLR  =   -4.25   # Local -2.05 m (gentle 90 cm RiverLake-style clear volcanic basin, zero coarse tile poke-through!)
Z_POOL_WTR  =   -3.35   # Local -1.15 m
Z_T2_M      =   +1.20   # Local +3.40 m (Calcarone Kiln + Crushing Shed)
Z_T3_M      =   +6.60   # Local +8.80 m (Upper Fumarole Bench + Mine Adit + Charging Bridge)

HM_SPAN_M = 76.0        # Covers local [-38..+38 m] in X & Y -> world origin (-345.0, +189.0) m
MASK_N    = 1024        # 1024x1024 (7.42 cm/px) crisp secondary-authored usage/flow/zone maps!

# ~73 m wagon spur road from quarry-road.csv (-335.3, +299.7, Z=-2.21 m)
# straight west into Sulfur Mine East Gate Arch (-329.5, +246.5, Z=-2.20 m)
SPUR_ANCHORS_M = np.array([
    [-335.30, 299.68],   # Exact tangent junction on quarry-road.csv (Z=-2.21 m)
    [-334.60, 291.00],
    [-333.70, 281.00],
    [-332.60, 271.00],
    [-331.40, 261.00],
    [-330.30, 252.00],
    [-329.50, 246.50],   # Sulfur Mine Gate Arch center (local X=-22.5, Y=+19.5, Z=-2.20 m)
    [-329.00, 239.00],   # Sweeps smoothly into Lower Yard wagon turnaround bay
], dtype=np.float64)

# Working curved wagon, barrow & boot haulage routes inside Site A (UE local metres: +X North, +Y East)
ROUTE_WAGON_MAIN = [
    (-22.5, +26.0), (-22.5, +19.5), (-22.0, +14.8), (-20.4, +9.6),
    (-19.5, +4.2),  (-17.8, -1.8),  (-14.6, -6.4),  (-11.2, -8.5),
    ( -4.2, -8.5),  ( +3.2, -8.5),  ( +7.4, -7.8),  ( +7.8, -1.8),
    ( +7.4, +4.2),  ( +6.8, +8.4),
]
ROUTE_LOADING_LOOP = [
    (-22.0, +16.2), (-18.4, +14.4), (-14.2, +14.8), (-10.8, +12.4),
    (-11.2,  +7.2), (-15.2,  +5.2), (-20.4,  +6.8), (-22.8,  +5.6),
]
ROUTE_BARRACKS_PATH = [
    (-16.8, -10.2), (-15.8, -7.6), (-14.2, -4.4), (-13.6, +1.5), (-13.0, +6.2),
]
ROUTE_T2_SMELTING = [
    ( +7.6, -13.6), ( +7.2, -8.4), ( +7.8, -2.5), ( +7.4, +3.6), ( +7.2, +9.8), ( +6.2, +14.2),
]
ROUTE_T3_BENCH = [
    (+20.6, -14.8), (+20.8, -9.5), (+21.2, -3.5), (+21.4, +3.5), (+22.0, +8.2),
]


def write_png_u16(path: Path, arr_u16: np.ndarray) -> None:
    h, w = arr_u16.shape
    be = arr_u16.astype(">u2")
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw.extend(be[y].tobytes())
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)
    ihdr = struct.pack(">IIBBBBB", w, h, 16, 0, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def rbox_sdf(x, y, cx, cy, hx, hy, r):
    qx = np.abs(x - cx) - (hx - r)
    qy = np.abs(y - cy) - (hy - r)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - r


def rot_box_sdf(x, y, cx, cy, hx, hy, yaw_deg):
    rad = math.radians(-yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = x - cx, y - cy
    bx = dx * ca - dy * sa
    by = dx * sa + dy * ca
    qx = np.abs(bx) - hx
    qy = np.abs(by) - hy
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0)


def polyline_fields(lx: np.ndarray, ly: np.ndarray, pts_m: list[tuple[float, float]]):
    """Return unsigned dist (m), signed lateral dist (m), unit tangent (tx, ty) along a smoothed polyline."""
    best_d2 = np.full_like(lx, 1e18, dtype=np.float64)
    best_lat = np.zeros_like(lx, dtype=np.float64)
    best_tx = np.ones_like(lx, dtype=np.float64)
    best_ty = np.zeros_like(lx, dtype=np.float64)
    dense = []
    for (ax, ay), (bx, by) in zip(pts_m, pts_m[1:]):
        seg_l = math.hypot(bx - ax, by - ay)
        steps = max(2, int(math.ceil(seg_l / 0.45)))
        for k in range(steps):
            t = k / float(steps)
            dense.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    dense.append(pts_m[-1])
    arr = np.array(dense, dtype=np.float64)
    if len(arr) >= 5:
        for _ in range(3):
            arr[1:-1] = 0.25 * arr[:-2] + 0.50 * arr[1:-1] + 0.25 * arr[2:]
    for i in range(len(arr) - 1):
        ax, ay = float(arr[i, 0]), float(arr[i, 1])
        bx, by = float(arr[i + 1, 0]), float(arr[i + 1, 1])
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-8:
            continue
        inv_l = 1.0 / math.sqrt(l2)
        tx, ty = dx * inv_l, dy * inv_l
        px, py = lx - ax, ly - ay
        t = np.clip((px * dx + py * dy) / l2, 0.0, 1.0)
        qx, qy = ax + dx * t, ay + dy * t
        d2 = (lx - qx) ** 2 + (ly - qy) ** 2
        take = d2 < best_d2
        lat = -ty * (lx - qx) + tx * (ly - qy)
        best_d2 = np.where(take, d2, best_d2)
        best_lat = np.where(take, lat, best_lat)
        best_tx = np.where(take, tx, best_tx)
        best_ty = np.where(take, ty, best_ty)
    return np.sqrt(best_d2), best_lat, best_tx, best_ty


def compute_structure_flat_lock(lx, ly):
    """Returns [0..1] weight where 1.0 = tight structure/rail/stair footprint pinned strictly level
    (zero floating corners!), fading smoothly to 0.0 over 1.2..2.4 m into undulating volcanic ground!
    """
    sdfs = [
        # 1) 2-Story Miners' Barracks (-20.5, -13.5, yaw_ue=+42 deg, body 7.2x8.0 + porch)
        rot_box_sdf(lx, ly, -20.5, -13.5, 4.1, 5.4, 42.0),
        # 2) Loading Platform (-15.5, +11.2) & Tally Booth (-15.5, +16.8)
        rbox_sdf(lx, ly, -15.5, +11.2, 3.6, 1.7, 0.3),
        rbox_sdf(lx, ly, -15.5, +16.8, 2.2, 2.0, 0.3),
        # 3) East Gate Arch (-22.5, +19.5)
        rbox_sdf(lx, ly, -22.5, +19.5, 2.8, 1.8, 0.3),
        # 4) Calcarone Kiln (+11.2, +6.5) & Tapping Apron Molds
        rbox_sdf(lx, ly, +11.2,  +6.5, 4.4, 4.4, 1.2),
        # 5) Crushing & Screening Shed (+11.2, -11.5)
        rbox_sdf(lx, ly, +11.2, -11.5, 4.0, 5.8, 0.4),
        # 6) 5-Pipe Fumarole Condenser Rig (+25.2, +6.5)
        rbox_sdf(lx, ly, +25.2,  +6.5, 2.8, 6.2, 0.4),
        # 7) Mine Adit (+26.8, -9.5) & Upper Bench Narrow-Gauge Rail Track (X=21.8, Y in [-10..+9])
        rbox_sdf(lx, ly, +25.5,  -9.5, 2.6, 2.8, 0.4),
        rbox_sdf(lx, ly, +21.8,  -0.5, 1.4, 9.8, 0.3),
        # 8) Retaining Walls (X=+4.6, Y in [-4..+12]; X=+18.6, Y in [-16..+16])
        rbox_sdf(lx, ly,  +4.6,  +4.0, 1.1, 8.2, 0.2),
        rbox_sdf(lx, ly, +18.6,   0.0, 1.1, 16.0, 0.2),
        # 9) East & West Stair footprints
        rbox_sdf(lx, ly,  +1.4, +15.5, 3.5, 2.0, 0.2),
        rbox_sdf(lx, ly, +18.2, -18.5, 4.2, 2.0, 0.2),
        # 10) Campfire Ring (-15.8, -7.6) & Wagon stance (-23.8, +5.6)
        rbox_sdf(lx, ly, -15.8,  -7.6, 1.9, 1.9, 0.6),
        rot_box_sdf(lx, ly, -23.8, +5.6, 2.4, 1.4, 24.0),
    ]
    d_min = np.minimum.reduce(sdfs)
    return 1.0 - smooth(0.15, 2.05, d_min)


def build_spur_road(z0_m: np.ndarray):
    t_anc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(SPUR_ANCHORS_M, axis=0), axis=1))]
    cs_x = CubicSpline(t_anc, SPUR_ANCHORS_M[:, 0], bc_type="natural")
    cs_y = CubicSpline(t_anc, SPUR_ANCHORS_M[:, 1], bc_type="natural")
    tot = float(t_anc[-1])
    s_d = np.linspace(0.0, tot, int(round(tot / 0.25)) + 1)
    ox, oy = cs_x(s_d), cs_y(s_d)
    arc = np.r_[0.0, np.cumsum(np.hypot(np.diff(ox), np.diff(oy)))]
    tot = float(arc[-1])
    s_uni = np.linspace(0.0, tot, int(round(tot / 0.5)) + 1)
    ox = np.interp(s_uni, arc, ox)
    oy = np.interp(s_uni, arc, oy)
    z_nat = grid_at(z0_m, ox, oy).astype(np.float64)
    z0, z1 = float(z_nat[0]), Z_T1_M
    u = s_uni / max(tot, 1.0)
    z_lin = z0 + (z1 - z0) * u
    # Preserve natural gentle longitudinal roll along the 73 m road instead of laser-flat line!
    z_prof = 0.42 * gaussian_filter(z_nat, sigma=9.0, mode="nearest") + 0.58 * z_lin
    ds = float(s_uni[1] - s_uni[0])
    max_dz = 0.038 * ds
    for _ in range(400):
        z_prof[:4] = z0
        z_prof[-14:] = z1
        dz = np.diff(z_prof)
        ex = dz - np.clip(dz, -max_dz, max_dz)
        z_prof[:-1] += 0.45 * ex
        z_prof[1:] -= 0.45 * ex
    z_prof = gaussian_filter(z_prof, sigma=2.0, mode="nearest")
    z_prof[:3] = z0
    z_prof[-12:] = z1
    grades = np.abs(np.diff(z_prof) / max(ds, 1e-4))
    pts = np.column_stack((ox, oy, z_prof))
    return pts, s_uni, grades


def evaluate_site_target(lx, ly, z_nat_arr, n_broad, n_med, n_fine):
    """Evaluate NON-FLAT organic target graded elevation (world m) + compound coverage + zone weights.
    Returns: z_target, w_grade, w_alpha, w_rock, w_sulfur, w_pool, flat_lock
    """
    # 1. Tier 1: Lower Loading Yard (lx in [-29..-8], ly in [-21..+20], rounded corners)
    d_t1 = rbox_sdf(lx, ly, -18.5, -0.5, 10.8, 20.5, 3.8)
    w_t1 = 1.0 - smooth(-0.6, 4.8 + 0.8 * n_broad, d_t1)

    # 2. Tier 2: Mid Smelting & Processing Terrace (lx in [+4.8..+17.2], ly in [-20.5..+17.5])
    d_t2 = rbox_sdf(lx, ly, 11.0, -1.5, 6.2, 19.0, 2.2)
    w_t2 = 1.0 - smooth(-0.4, 3.2 + 0.6 * n_broad, d_t2)

    # 3. Tier 3: Upper Fumarole & Mine Adit Extraction Bench (lx in [+20.2..+28.2], ly in [-20.5..+15.5] — full West-stair landing!)
    d_t3 = rbox_sdf(lx, ly, 24.2, -2.5, 4.0, 18.0, 1.8)
    w_t3 = 1.0 - smooth(-0.4, 3.4 + 0.6 * n_broad, d_t3)

    # 4. Walkable West Haulage Ramp connecting Tier 1 (lx=-12.5, ly=-8.5, Z=-2.20) -> Tier 2 (lx=+5.5, ly=-8.5, Z=+1.20)
    t_ramp = np.clip((lx - (-12.5)) / 18.0, 0.0, 1.0)
    t_ramp_s = t_ramp * t_ramp * (3.0 - 2.0 * t_ramp)
    z_ramp = Z_T1_M + (Z_T2_M - Z_T1_M) * (0.75 * t_ramp + 0.25 * t_ramp_s)
    d_ramp_y = np.abs(ly - (-8.5))
    w_ramp = (1.0 - smooth(2.2, 4.6, d_ramp_y)) * smooth(-14.5, -11.5, lx) * (1.0 - smooth(4.5, 7.2, lx))

    # 5. West Upper Bench Stair Cut — exact recessed pocket matching SM_SM_TerraceStairs at (14.20, -18.5, Z_T2),
    #    scale=(1.25, 1.0, 1.58) -> lx in [+14.2..+22.2], ly in [-20.1..-16.9], Z_T2 -> Z_T3!
    #    Recessed -34 cm mid-run so WorkGround (+6.5 cm) NEVER pokes through ANY step!
    t_ust = np.clip((lx - 14.2) / 8.0, 0.0, 1.0)
    z_ust = Z_T2_M + (Z_T3_M - Z_T2_M) * t_ust - 0.34 * np.sin(math.pi * t_ust)
    w_ust = (1.0 - smooth(1.85, 3.65, np.abs(ly - (-18.5)))) * smooth(13.0, 14.1, lx) * (1.0 - smooth(22.2, 23.6, lx))

    # 6. East Mid-Yard Stair Cut — exact recessed pocket matching SM_SM_TerraceStairs at (-1.80, +15.5, Z_T1),
    #    lx in [-1.8..+4.6], ly in [+13.9..+17.1], recessed -28 cm mid-run!
    t_est = np.clip((lx - (-1.8)) / 6.4, 0.0, 1.0)
    z_est = Z_T1_M + (Z_T2_M - Z_T1_M) * t_est - 0.28 * np.sin(math.pi * t_est)
    w_est = (1.0 - smooth(1.80, 3.45, np.abs(ly - 15.5))) * smooth(-3.0, -1.9, lx) * (1.0 - smooth(4.6, 5.8, lx))

    # 7. Geothermal Acid Pool Basin — 360-degree watertight gentle-sloped (12..19 deg) RiverLake-style natural basin!
    #    Smoothly fills both West (Ramp toe) & East (Stairs toe) dark pockets and carves a wide, bright, gentle
    #    pebble-beach geothermal pool (90 cm max depth, zero coarse 1m tile bridging/poke-through!).
    d_bank = rbox_sdf(lx, ly, -3.0, 4.4, 8.6, 12.2, 3.6)
    w_bank = (1.0 - smooth(-0.4, 4.2 + 0.6 * n_broad, d_bank)) * (1.0 - smooth(2.6, 4.4, lx))
    bank_z = Z_T1_M - 0.08 + 0.14 * (n_broad - 0.5)

    ex = (lx - (-2.8)) / 6.0
    ey = (ly - 5.0) / 7.2
    r_pool = np.hypot(ex, ey) + 0.08 * n_broad + 0.03 * n_med
    w_pool = 1.0 - smooth(0.45, 1.32, r_pool)
    # Gentle wide shallow-shelf -> 90 cm clear emerald-turquoise center (Z_POOL_FLR=-4.25m, Z_POOL_WTR=-3.35m)
    pool_bowl_z = Z_POOL_FLR + (Z_T1_M - 0.08 - Z_POOL_FLR) * smooth(0.32, 1.24, r_pool)

    # Keep soaring North volcanic back cliff (lx > 28.2) 100% natural!
    cliff_keep = smooth(27.8, 32.5, lx)
    w_t3_eff = w_t3 * (1.0 - cliff_keep)

    # Base terrace elevation before organic micro-undulation
    # CRITICAL ORDER: Apply T1/T2/T3 terraces FIRST, then carve Stair Cuts (w_est & w_ust) AFTERWARD
    # so upper-terrace shoulders NEVER overwrite or bulge through either staircase!
    z_cur = z_nat_arr.copy()
    z_cur = z_cur * (1.0 - w_t1) + Z_T1_M * w_t1
    z_cur = z_cur * (1.0 - w_bank) + bank_z * w_bank
    z_cur = z_cur * (1.0 - w_ramp) + z_ramp * w_ramp
    z_cur = z_cur * (1.0 - w_t2) + Z_T2_M * w_t2
    z_cur = z_cur * (1.0 - w_t3_eff) + Z_T3_M * w_t3_eff
    z_cur = z_cur * (1.0 - w_est) + z_est * w_est
    z_cur = z_cur * (1.0 - w_ust) + z_ust * w_ust
    w_pool_eff = w_pool * (1.0 - smooth(2.4, 4.3, lx))
    z_cur = z_cur * (1.0 - w_pool_eff) + pool_bowl_z * w_pool_eff
    # Broad shoreline zone mask (includes pool bed + 2.8 m gently sloped wet pebble beach collar!)
    w_pool_shore = (1.0 - smooth(0.88, 1.54, r_pool)) * (1.0 - smooth(3.4, 4.8, lx))

    # =========================================================================
    # NON-FLAT ORGANIC VOLCANIC RELIEF (Replaces dead-flat bowling-alley clamping!)
    #   * Tight structure footprints stay locked to datum (0.0 cm corner hover!)
    #   * Open yard, haulage ramp, smelting terrace & cliff aprons gain:
    #       1) Broad rolling volcanic ground swell (+-11 cm) + medium rocky ripples (+-5.5 cm)
    #       2) Physically carved twin wagon wheel ruts (-4.6 cm grooves / +2.2 cm crown) along haulage routes!
    #       3) Natural drainage swale sloping gently -8..12 cm toward the Acid Pool basin
    #       4) Rocky talus humps (+10..20 cm) banking naturally up against retaining walls & perimeter edges!
    # =========================================================================
    flat_lock = compute_structure_flat_lock(lx, ly)
    w_grade = np.clip(np.maximum.reduce([w_t1, w_bank, w_t2, w_t3_eff, w_ramp, w_ust, w_est, w_pool_eff]), 0.0, 1.0)
    relief_env = w_grade * (1.0 - flat_lock) * (1.0 - w_pool_eff)

    # 1) Rolling volcanic micro-undulation (+-14 cm organic terrain waves)
    dz_roll = (n_broad - 0.5) * 0.22 + (n_med - 0.5) * 0.11 + (n_fine - 0.5) * 0.04

    # 2) Physically carved wagon wheel ruts + center crown along main & loading haulage loops
    d_m, lat_m, _, _ = polyline_fields(lx, ly, ROUTE_WAGON_MAIN)
    d_l, lat_l, _, _ = polyline_fields(lx, ly, ROUTE_LOADING_LOOP)
    rut_m = (np.exp(-((lat_m - 0.72) / 0.34) ** 2) + np.exp(-((lat_m + 0.72) / 0.34) ** 2)) * (1.0 - smooth(1.6, 2.6, d_m))
    crw_m = np.exp(-(lat_m / 0.38) ** 2) * (1.0 - smooth(1.6, 2.6, d_m))
    rut_l = (np.exp(-((lat_l - 0.68) / 0.34) ** 2) + np.exp(-((lat_l + 0.68) / 0.34) ** 2)) * (1.0 - smooth(1.5, 2.4, d_l))
    dz_ruts = (-0.048 * np.maximum(rut_m, rut_l * 0.78) + 0.024 * crw_m)

    # 3) Gentle drainage swale dipping toward Acid Pool rim (-10 cm around r_pool in [1.1..1.8])
    swale = np.exp(-((r_pool - 1.38) / 0.42) ** 2) * (1.0 - smooth(2.5, 4.8, lx)) * (1.0 - smooth(-18.0, -23.0, lx))
    dz_swale = -0.10 * swale

    # 4) Subtle rocky talus humps along perimeter edges & cliff-toe banks (+10..18 cm)
    d_perim_t1 = smooth(-5.5, -0.5, d_t1) * w_t1
    cliff_toe = np.exp(-((lx - 26.8) / 2.2) ** 2) * w_t3_eff
    dz_humps = (0.14 * d_perim_t1 + 0.18 * cliff_toe) * np.clip(n_med * 1.15, 0.25, 1.0)

    z_cur = z_cur + relief_env * (dz_roll + dz_ruts + dz_swale + dz_humps)

    # Compound ground cover mask (for SM_SM_WorkGround_Terrain & grass/tree clearing)
    # V5.0: Strong multi-octave organic jagged perimeter (eliminates ALL straight-line seam edges against forest ground!)
    perim_warp = 4.6 * (n_broad - 0.5) + 2.4 * (n_med - 0.5) + 1.1 * (n_fine - 0.5)
    d_comp = rbox_sdf(lx, ly, -0.5, -0.5, 29.0, 22.0, 7.2) + perim_warp
    w_alpha = 1.0 - smooth(-2.6, 7.8, d_comp)
    w_alpha *= (1.0 - smooth(28.0, 33.8, lx + 2.2 * (n_broad - 0.5) + 1.0 * (n_med - 0.5)))

    # Material zone weights for T_SM_GroundZoneMask (R=alpha, G=basalt/cliff rock, B=sulfur crust/dust, A=wet pool/mud)
    w_rock = np.clip(
        smooth(15.5, 22.0, lx) * 0.85
        + smooth(1.2, 5.2, lx) * (1.0 - smooth(5.5, 9.5, lx)) * 0.72
        + 0.35 * d_perim_t1 * smooth(0.45, 0.78, n_med),
        0.0, 1.0,
    )
    # Golden sulfur mineral dust halos around Kiln, Crushing Shed, Fumaroles, Ore Cribs, Loading Platform & Acid Pool rim!
    s_kiln  = np.exp(-(((lx - 11.2) / 6.8) ** 2 + ((ly - 6.5) / 6.8) ** 2))
    s_crush = np.exp(-(((lx - 11.2) / 6.5) ** 2 + ((ly + 11.5) / 6.5) ** 2))
    s_fuma  = np.exp(-(((lx - 24.5) / 5.0) ** 2 + ((ly - 6.5) / 7.8) ** 2))
    s_load  = np.exp(-(((lx + 15.2) / 5.2) ** 2 + ((ly - 11.2) / 5.4) ** 2)) * 0.62
    s_rim   = np.exp(-((r_pool - 1.04) / 0.30) ** 2) * (1.0 - smooth(3.0, 5.0, lx))
    w_sulfur = np.clip(np.maximum.reduce([s_kiln * 0.86, s_crush * 0.90, s_fuma * 0.95, s_load, s_rim * 0.94]), 0.0, 1.0)

    return z_cur, w_grade, w_alpha, w_rock, w_sulfur, np.maximum(w_pool_eff, w_pool_shore), flat_lock


def generate_secondary_ground_maps(ter_dir: Path, z_new_m: np.ndarray, rng: np.random.Generator) -> dict:
    """Emit 512x512 H_SulfurMine_R1.png + 1024x1024 T_SM_GroundZoneMask, T_SM_UsageWearMap, T_SM_TrackFlowMap
    + 256x256 workground_vis_offset_cm.f32 (1:1 IronMine-R5 6-Step POM ground shader contract!).
    """
    # 1) 512x512 16-bit mm heightmap H_SulfurMine_R1.png (span=76 m)
    HM_N = 512
    u_hm = (np.arange(HM_N, dtype=np.float64) + 0.5) / HM_N
    lx_hm_1d = (u_hm - 0.5) * HM_SPAN_M
    ly_hm_1d = (u_hm - 0.5) * HM_SPAN_M
    ly_hm, lx_hm = np.meshgrid(ly_hm_1d, lx_hm_1d, indexing="ij")
    wx_hm, wy_hm = SM_ORIGIN_X + lx_hm, SM_ORIGIN_Y + ly_hm
    z_hm_m = grid_at(z_new_m, wx_hm, wy_hm).astype(np.float64)
    z_hm_u16 = np.rint(z_hm_m * 1000.0 + 32768.0).clip(0, 65535).astype(np.uint16)
    write_png_u16(ter_dir / "H_SulfurMine_R1.png", z_hm_u16)

    # 2) 1024x1024 UV-aligned secondary maps covering local [-38..+38 m] -> world origin (-345.0, +189.0) m!
    u_1d = (np.arange(MASK_N, dtype=np.float64) + 0.5) / MASK_N
    lx_1d = (u_1d - 0.5) * HM_SPAN_M
    ly_1d = (u_1d - 0.5) * HM_SPAN_M
    # Image pixel (row=y, col=x): MaskUV=(u, v) where u -> local X, v -> local Y (matches Blender WorkGround UV!)
    # Note: In Blender build_workground(), U = (x + 38)/76, V_bl = 1 - (y + 38)/76 -> UE V_ue = 1 - V_bl = (y + 38)/76!
    # So pixel row j = V_ue * MASK_N corresponds to ly_1d[j], and pixel col i = U * MASK_N corresponds to lx_1d[i]!
    ly, lx = np.meshgrid(ly_1d, lx_1d, indexing="ij")
    wx, wy = SM_ORIGIN_X + lx, SM_ORIGIN_Y + ly

    z_loc = grid_at(z_new_m, wx, wy).astype(np.float64) - SM_DATUM_M
    gz_y, gz_x = np.gradient(z_loc, HM_SPAN_M / MASK_N)
    slope = np.hypot(gz_x, gz_y)
    z_blur = gaussian_filter(z_loc, sigma=18.0)
    concav = np.clip((z_blur - z_loc) * 1.45, 0.0, 1.0)

    n_broad = fbm_field(rng, wx, wy, [(14.0, 0.55), (6.0, 0.30), (2.8, 0.15)])
    n_med   = fbm_field(rng, wx - 37.0, wy + 29.0, [(5.2, 0.55), (2.2, 0.30), (1.0, 0.15)])
    n_fine  = fbm_field(rng, wx + 19.0, wy - 43.0, [(2.0, 0.60), (0.85, 0.40)])
    wx_warp = (fbm_field(rng, wx + 11.0, wy - 7.0, [(10.0, 0.6), (4.0, 0.4)]) - 0.5) * 2.6
    wy_warp = (fbm_field(rng, wx - 23.0, wy + 17.0, [(10.0, 0.6), (4.0, 0.4)]) - 0.5) * 2.6
    lx_w = lx + wx_warp
    ly_w = ly + wy_warp

    _, _, hm_alpha, hm_rock, hm_sulfur, hm_pool, _ = evaluate_site_target(lx, ly, z_loc + SM_DATUM_M, n_broad, n_med, n_fine)
    # Enhance rocky exposure on real steep graded slopes (> 0.36 gradient)
    hm_rock = np.clip(np.maximum(hm_rock, smooth(0.32, 0.72, slope) * hm_alpha), 0.0, 1.0)

    zmask_rgba = np.stack([
        np.rint(hm_alpha * 255.0).clip(0, 255).astype(np.uint8),
        np.rint(hm_rock * 255.0).clip(0, 255).astype(np.uint8),
        np.rint(hm_sulfur * 255.0).clip(0, 255).astype(np.uint8),
        np.rint(hm_pool * 255.0).clip(0, 255).astype(np.uint8),
    ], axis=-1)
    Image.fromarray(zmask_rgba, mode="RGBA").save(ter_dir / "T_SM_GroundZoneMask.png")

    # Curved wagon/barrow ruts + compacted hardpan + tangent flow
    rut_total = np.zeros_like(lx, dtype=np.float64)
    hardpan = np.zeros_like(lx, dtype=np.float64)
    best_tx = np.ones_like(lx, dtype=np.float64)
    best_ty = np.zeros_like(lx, dtype=np.float64)
    best_prox = np.zeros_like(lx, dtype=np.float64)

    flat_ok = 1.0 - smooth(0.24, 0.48, slope)
    for pts, w_hp, r_str, t_half in [
        (ROUTE_WAGON_MAIN,    3.8, 0.94, 0.72),
        (ROUTE_LOADING_LOOP,  3.2, 0.78, 0.68),
        (ROUTE_BARRACKS_PATH, 2.2, 0.36, 0.38),
        (ROUTE_T2_SMELTING,   3.0, 0.68, 0.56),
        (ROUTE_T3_BENCH,      2.4, 0.52, 0.50),
    ]:
        d, lat, tx, ty = polyline_fields(lx, ly, pts)
        lat_w = lat + (n_med - 0.5) * 0.40
        rl = np.exp(-((lat_w - t_half) / 0.34) ** 2)
        rr = np.exp(-((lat_w + t_half) / 0.34) ** 2)
        rc = 0.34 * np.exp(-(lat_w / 0.36) ** 2)
        r_brk = smooth(0.20, 0.66, n_med * 0.65 + n_fine * 0.35)
        r_here = np.clip((rl + rr + rc) * r_str * (0.44 + 0.56 * r_brk) * flat_ok, 0.0, 1.0)
        rut_total = np.maximum(rut_total, r_here)

        hp_w = w_hp + (n_broad - 0.5) * 2.2 + (n_med - 0.5) * 1.0
        hp_here = (1.0 - smooth(hp_w * 0.40, hp_w * 1.20, d)) * flat_ok
        hardpan = np.maximum(hardpan, hp_here)

        prox = (1.0 - smooth(0.0, 4.8, d)) * r_str
        take = prox > best_prox
        best_tx = np.where(take, tx, best_tx)
        best_ty = np.where(take, ty, best_ty)
        best_prox = np.maximum(best_prox, prox)

    # Compacted work pads (Gate forecourt, Loading yard, Kiln apron, Crusher pad, Barracks front stoop)
    for px, py, rad, st_p in [
        (-21.5, +17.5, 5.2, 0.88),
        (-15.5, +11.2, 5.6, 0.84),
        ( +9.2,  +6.5, 5.5, 0.80),
        ( +9.8, -11.5, 5.0, 0.78),
        (-17.4, -10.4, 3.8, 0.74),
    ]:
        dp = np.hypot(lx_w - px, ly_w - py)
        hardpan = np.maximum(hardpan, (1.0 - smooth(rad * 0.35, rad * 1.15, dp)) * st_p * flat_ok)
    hardpan = np.clip(hardpan * (0.48 + 0.66 * smooth(0.22, 0.76, n_broad * 0.65 + n_med * 0.35)) * (1.0 - 0.92 * hm_pool), 0.0, 1.0)

    # Soot, kiln-slag & architectural contact shadow/drip-line collar (UsageMap.B)
    soot = np.zeros_like(lx, dtype=np.float64)
    for sx, sy, rad, st_s in [
        (+11.2,  +6.5, 6.2, 0.92),  # Calcarone Kiln volcanic soot & slag apron
        (+26.0,  -9.5, 4.8, 0.88),  # Mine Adit coal/basalt portal dust
        (+25.2,  +6.5, 5.2, 0.78),  # Fumarole condenser vent scorching
        (-15.8,  -7.6, 2.8, 0.72),  # Yard campfire ash ring
    ]:
        ds = np.hypot(lx_w - sx, ly_w - sy)
        soot = np.maximum(soot, (1.0 - smooth(rad * 0.25, rad * 1.18, ds)) * st_s)
    # Upper Bench narrow-gauge rail ballast soot corridor (X=21.8, Y in [-9.5..+8.5])
    d_rail = np.where((ly >= -9.8) & (ly <= 8.8), np.abs(lx - 21.8), np.minimum(np.hypot(lx - 21.8, ly + 9.8), np.hypot(lx - 21.8, ly - 8.8)))
    soot = np.maximum(soot, (1.0 - smooth(0.85, 2.45 + (n_med - 0.5) * 0.8, d_rail)) * 0.84)
    # Barracks eave rainwater drip-line & foundation shadow collar
    sd_ws = rot_box_sdf(lx, ly, -20.5, -13.5, 3.55, 3.95, 42.0) + (n_med - 0.5) * 0.50
    eave_collar = (1.0 - smooth(0.10, 1.45, np.abs(sd_ws - 0.20))) * np.clip(0.60 + 0.48 * n_fine, 0.25, 1.0)
    # Loading platform & retaining-wall toe grounding shadow
    d_rw1 = np.where((ly >= -4.0) & (ly <= 12.0), np.abs(lx - 4.2), 99.0)
    d_rw2 = np.where((ly >= -16.0) & (ly <= 16.0), np.abs(lx - 18.2), 99.0)
    rw_toe = (1.0 - smooth(0.2, 1.8, np.minimum(d_rw1, d_rw2))) * 0.52
    soot = np.clip(np.maximum.reduce([soot * (0.68 + 0.42 * n_med), eave_collar * 0.52, rw_toe]), 0.0, 1.0)

    # Golden crystalline sulfur spillage & crushed tailings (UsageMap.A)
    sulfur_spill = np.clip(hm_sulfur * (0.64 + 0.48 * n_fine), 0.0, 1.0)

    # Concave moisture, acid-pool seepage, horse trough splash & wheel-rut puddles (TrackFlow.B)
    d_trough = np.hypot(lx + 24.6, ly + 3.5)
    trough_splash = (1.0 - smooth(0.8, 2.8, d_trough)) * 0.72
    rut_puddle = rut_total * smooth(0.44, 0.78, 1.0 - n_broad) * (1.0 - smooth(0.10, 0.24, slope)) * 0.66
    pool_seep = np.clip(hm_pool * 1.15 + np.exp(-((np.hypot((lx + 3.0) / 6.2, (ly - 5.0) / 7.0) - 1.08) / 0.28) ** 2) * 0.75, 0.0, 1.0)
    moist = np.clip(np.maximum.reduce([
        pool_seep, trough_splash, rut_puddle,
        concav * 0.52 * (1.0 - 0.45 * hardpan),
        eave_collar * 0.54,
    ]), 0.0, 1.0)

    usage_rgba = np.stack([hardpan, rut_total, soot, sulfur_spill], axis=-1)
    flow_rgba  = np.stack([best_tx * 0.5 + 0.5, best_ty * 0.5 + 0.5, moist, np.clip(n_broad, 0.0, 1.0)], axis=-1)
    Image.fromarray(np.rint(usage_rgba * 255.0).clip(0, 255).astype(np.uint8)).save(ter_dir / "T_SM_UsageWearMap.png")
    Image.fromarray(np.rint(flow_rgba * 255.0).clip(0, 255).astype(np.uint8)).save(ter_dir / "T_SM_TrackFlowMap.png")

    # 3) 256x256 workground_vis_offset_cm.f32 (exact visible WorkGround vertical offset above region.i16!)
    # V5.0: Matches widened organic skirt feather in build_sulfur_mine_arch_kit.py!
    zm_256 = hm_alpha[2::4, 2::4]
    zp_256 = hm_pool[2::4, 2::4]
    a_sm = np.clip((zm_256 - 0.08) / 0.68, 0.0, 1.0)
    a_sm = a_sm * a_sm * (3.0 - 2.0 * a_sm)
    pool_lift_cm = 8.0 * np.clip(zp_256 * 1.4, 0.0, 1.0)
    wg_off_cm = (-14.0 * (1.0 - a_sm) + (4.8 + pool_lift_cm) * a_sm).astype(np.float32)
    g256 = (np.arange(256, dtype=np.float32) + 0.5) / 256.0 * HM_SPAN_M - HM_SPAN_M * 0.5
    gy256, gx256 = np.meshgrid(g256, g256, indexing="ij")
    in_mesh = (np.abs(gx256) <= 36.0) & (np.abs(gy256) <= 36.0)
    vis_off_cm = np.where(in_mesh, np.maximum(0.0, wg_off_cm), 0.0).astype("<f4")
    vis_off_cm.tofile(ter_dir / "workground_vis_offset_cm.f32")

    return {
        "hm_z_range_m": [round(float(z_hm_m.min()), 2), round(float(z_hm_m.max()), 2)],
        "rut_cov_pct": round(float((rut_total > 0.15).mean() * 100.0), 2),
        "sulfur_cov_pct": round(float((sulfur_spill > 0.20).mean() * 100.0), 2),
        "moist_cov_pct": round(float((moist > 0.25).mean() * 100.0), 2),
    }


def main():
    ter_dir    = OUT_ROOT / "Terrain"
    rm_dir     = OUT_ROOT / "RoadMix"
    leaves_dir = rm_dir / "Leaves"
    themes_dir = OUT_ROOT / "Themes"
    hills_dir  = themes_dir / "HillsLandscape"
    road_dir   = themes_dir / "RoadLandscape"
    for d in (ter_dir, rm_dir, leaves_dir, themes_dir, hills_dir, road_dir, REV_DIR):
        d.mkdir(parents=True, exist_ok=True)

    print(f"[SM-R1] Cloning authoritative SteamWorkshop-R1 baseline -> {OUT_ROOT}", flush=True)
    shutil.copytree(SW_ROOT / "Terrain", ter_dir, dirs_exist_ok=True)
    shutil.copytree(SW_ROOT / "RoadMix", rm_dir, dirs_exist_ok=True)
    shutil.copytree(SW_ROOT / "Themes", themes_dir, dirs_exist_ok=True)

    rng = np.random.default_rng(SEED)
    z0_m = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE).astype(np.float64) * 0.01
    z_new_m = z0_m.copy()
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()
    cliff_u8 = np.fromfile(ter_dir / "cliff-mask.u8", "u1").reshape(SIDE, SIDE).copy()

    # Load existing quarry-road so we keep 0.00 cm drift right at the T-junction
    q_pts, _, _, _ = load_road(ter_dir, "quarry")
    q_tree = cKDTree(q_pts)

    # 1. Build ~73 m gently rolling spur wagon road
    road_xyz, road_sta, grades = build_spur_road(z0_m)
    with (ter_dir / "sulfurmine-road.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["x_m", "y_m", "z_m", "s_m"])
        for (px, py, pz), ps in zip(road_xyz, road_sta):
            w.writerow([f"{px:.3f}", f"{py:.3f}", f"{pz:.3f}", f"{ps:.3f}"])
    r_pts, r_sta, r_tang, r_curv = load_road(ter_dir, "sulfurmine")
    r_total_len = float(r_sta[-1])
    print(f"[SM-R1-ROAD] Length={r_total_len:.1f} m, Z={road_xyz[0,2]:+.2f}->{road_xyz[-1,2]:+.2f} m, "
          f"max_grade={grades.max()*100:.2f}%, mean={grades.mean()*100:.2f}%", flush=True)
    assert float(grades.max()) <= 0.055, f"Spur road grade too steep: {grades.max()*100:.2f}%"

    # 2. Grade strict Site A + Spur Road ROI (100% outside Landscape [-252..+252], X <= -264!)
    x0_roi, x1_roi = -356, -264
    y0_roi, y1_roi =  188,  312
    ix0, ix1 = x0_roi - WEST_I, x1_roi - WEST_I + 1
    iy0, iy1 = y0_roi - SOUTH_I, y1_roi - SOUTH_I + 1
    yy_r, xx_r = np.meshgrid(np.arange(y0_roi, y1_roi + 1, dtype=np.float64),
                             np.arange(x0_roi, x1_roi + 1, dtype=np.float64), indexing="ij")
    lx_r = xx_r - SM_ORIGIN_X
    ly_r = yy_r - SM_ORIGIN_Y
    z_orig_r = z0_m[iy0:iy1, ix0:ix1].copy()

    n_broad = fbm_field(rng, xx_r, yy_r, [(14.0, 0.56), (6.0, 0.30), (2.8, 0.14)])
    n_med   = fbm_field(rng, xx_r - 31.0, yy_r + 19.0, [(5.0, 0.56), (2.2, 0.44)])
    n_fine  = fbm_field(rng, xx_r + 17.0, yy_r - 27.0, [(2.4, 0.60), (1.1, 0.40)])

    # Road grading inside ROI (carved crown + twin wheel ruts, fades to 0 at quarry-road T-junction)
    d_rd, lat_rd, s_rd, _, _, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, xx_r, yy_r)
    z_rd_t = np.interp(s_rd, road_sta, road_xyz[:, 2])
    rut_l = np.exp(-((lat_rd - 0.72) / 0.36) ** 2)
    rut_r = np.exp(-((lat_rd + 0.72) / 0.36) ** 2)
    crown = np.exp(-(lat_rd / 0.42) ** 2)
    z_rd_t = z_rd_t + (0.032 * crown - 0.042 * (rut_l + rut_r)) * smooth(3.0, 9.0, s_rd) * (1.0 - smooth(r_total_len - 10.0, r_total_len - 2.0, s_rd))
    d_q = q_tree.query(np.column_stack((xx_r.ravel(), yy_r.ravel())))[0].reshape(xx_r.shape)
    q_prot = smooth(2.5, 6.8, d_q)
    cap_rd = smooth(0.0, 3.5, s_rd) * smooth(0.0, 3.5, r_total_len - s_rd + 3.0)
    w_rd = (1.0 - smooth(2.3, 8.2 + 1.2 * n_broad, d_rd)) * cap_rd * q_prot
    z_after_rd = z_orig_r * (1.0 - w_rd) + z_rd_t * w_rd

    # Evaluate Site A non-flat 3-tier terraces on top of z_after_rd
    z_site, w_grade, w_alpha, w_rock, w_sulfur, w_pool, flat_lock = evaluate_site_target(
        lx_r, ly_r, z_after_rd, n_broad, n_med, n_fine
    )
    z_sm = gaussian_filter(z_site, sigma=0.80)
    z_final_r = np.where((w_grade > 0.02) & (flat_lock < 0.85), 0.72 * z_site + 0.28 * z_sm, z_site)
    z_new_m[iy0:iy1, ix0:ix1] = z_final_r

    # Measure non-flat undulation stats on Tier 1 open yard (outside tight building locks & pool)
    open_t1 = (rbox_sdf(lx_r, ly_r, -18.5, -0.5, 10.0, 19.0, 3.5) <= 0.0) & (flat_lock < 0.20) & (w_pool < 0.05)
    t1_std_cm = float(np.std(z_final_r[open_t1] - Z_T1_M) * 100.0) if np.any(open_t1) else 0.0
    t1_span_cm = float((z_final_r[open_t1].max() - z_final_r[open_t1].min()) * 100.0) if np.any(open_t1) else 0.0
    print(f"[SM-R1-RELIEF] Open Tier-1 yard relief: std={t1_std_cm:.1f} cm, peak-to-peak={t1_span_cm:.1f} cm (non-flat!)", flush=True)

    # Hard Zero-Drift Assertion: Landscape [-252..252], Village, Quarry!
    delta_cm = (z_new_m - z0_m) * 100.0
    ls_slice = delta_cm[68:573, 372:877]
    assert float(np.abs(ls_slice).max()) == 0.0, f"Landscape touched! max={np.abs(ls_slice).max()}"
    z_new_i16 = np.rint(z_new_m * 100.0).clip(-32768, 32767).astype("<i2")
    z_new_i16.tofile(ter_dir / "region.i16")

    # Expose bare volcanic rock on steep cut faces
    gy_c, gx_c = np.gradient(z_final_r)
    slope_r = np.hypot(gx_c, gy_c)
    new_cliff = np.rint(smooth(0.42, 0.82, slope_r) * w_alpha * 255.0).clip(0, 255).astype("u1")
    cliff_u8[iy0:iy1, ix0:ix1] = np.maximum(cliff_u8[iy0:iy1, ix0:ix1], new_cliff)
    cliff_u8.tofile(ter_dir / "cliff-mask.u8")
    cf_im = np.asarray(Image.open(ter_dir / "T_CliffField.png").convert("RGBA")).copy()
    cf_1024 = 0.25 * (cliff_u8[:-1, :-1].astype(np.float32) + cliff_u8[1:, :-1] + cliff_u8[:-1, 1:] + cliff_u8[1:, 1:])
    cf_im[:, :, 0] = np.maximum(cf_im[:, :, 0], np.rint(cf_1024).clip(0, 255).astype("u1"))
    Image.fromarray(cf_im).save(ter_dir / "T_CliffField.png")

    # 3. Generate H_SulfurMine_R1 (512x512 u16) + 1024x1024 Zone/Usage/TrackFlow maps + 256x256 vis offset LUT!
    sec_stats = generate_secondary_ground_maps(ter_dir, z_new_m, rng)
    print(f"[SM-R1-MAPS] {json.dumps(sec_stats)}", flush=True)

    # 4. Paint spur road & Sulfur Mine pad into paint.rg8 + clear 100% grass inside compound & road
    w_dirt_rd = (1.0 - smooth(2.05, 3.65 + 0.35 * n_fine, d_rd)) * smooth(0.0, 2.0, s_rd + 2.0) * smooth(0.0, 2.0, r_total_len - s_rd + 2.5)
    w_dirt_s = np.clip(np.maximum(w_dirt_rd, w_alpha), 0.0, 1.0)
    full_dirt = np.zeros((SIDE, SIDE), dtype="u1")
    full_dirt[iy0:iy1, ix0:ix1] = np.rint(w_dirt_s * 255.0).clip(0, 255).astype("u1")
    paint[:, :, 0] = np.maximum(paint[:, :, 0], full_dirt)
    paint.tofile(ter_dir / "paint.rg8")

    clear_full = np.zeros((SIDE, SIDE), dtype=np.float32)
    clear_full[iy0:iy1, ix0:ix1] = w_dirt_s.astype(np.float32)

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
                rem = (ng[tj, ti] != 0) & (grid_at(clear_full, gx_p, gy_p) > 0.14)
                near_removed += int(rem.sum())
                ng[tj, ti][rem] = 0
        ng.tofile(ng_path)

    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    clear_1024 = 0.25 * (clear_full[:-1, :-1] + clear_full[1:, :-1] + clear_full[:-1, 1:] + clear_full[1:, 1:])
    cm_im[:, :, 0] *= (1.0 - smooth(0.08, 0.60, clear_1024))
    Image.fromarray(np.rint(cm_im * 255.0).clip(0, 255).astype("u1")).save(ter_dir / "T_ContinuousMeadowField.png")

    fine = np.fromfile(ter_dir / "meadow-fine.f32", "<f4").reshape(-1, 8).copy()
    keep_fine = grid_at(clear_full, fine[:, 0] * 0.01, fine[:, 1] * 0.01) < 0.14
    fine_kept = fine[keep_fine]
    in_roi_f = (fine_kept[:, 0] >= x0_roi * 100.0) & (fine_kept[:, 0] <= x1_roi * 100.0) & (fine_kept[:, 1] >= y0_roi * 100.0) & (fine_kept[:, 1] <= y1_roi * 100.0)
    if np.any(in_roi_f):
        fine_kept[in_roi_f, 2] = grid_at(z_new_m, fine_kept[in_roi_f, 0] * 0.01, fine_kept[in_roi_f, 1] * 0.01) * 100.0
    fine_kept.tofile(ter_dir / "meadow-fine.f32")
    print(f"[SM-R1-GRASS] near_grass removed={near_removed}, meadow-fine {len(fine)}->{len(fine_kept)}", flush=True)

    # 5. Paint spur road + Sulfur Mine apron into EXISTING (832x1200) R48 Road fields (+0 MB VRAM!)
    wear_im = np.asarray(Image.open(rm_dir / "T_RoadWearField.png").convert("RGBA")).copy()
    mix_im  = np.asarray(Image.open(rm_dir / "T_RoadMixField.png").convert("RGBA")).copy()
    trk_im  = np.asarray(Image.open(rm_dir / "T_TrackFrames.png").convert("RGBA")).copy()
    leaf_im = np.asarray(Image.open(leaves_dir / "T_ShoulderLeafField.png").convert("L")).copy()

    wh, ww = wear_im.shape[:2]
    dx_w, dy_w = FIELD_SIZE[0] / ww, FIELD_SIZE[1] / wh
    wx0 = max(0, int(math.floor((x0_roi - FIELD_ORIGIN[0]) / dx_w)))
    wx1 = min(ww, int(math.ceil((x1_roi - FIELD_ORIGIN[0]) / dx_w)))
    wy0 = max(0, int(math.floor((y0_roi - FIELD_ORIGIN[1]) / dy_w)))
    wy1 = min(wh, int(math.ceil((y1_roi - FIELD_ORIGIN[1]) / dy_w)))
    gy_w, gx_w = np.indices((wy1 - wy0, wx1 - wx0), dtype=np.float32)
    px_w = FIELD_ORIGIN[0] + (gx_w + wx0 + 0.5) * dx_w
    py_w = FIELD_ORIGIN[1] + (gy_w + wy0 + 0.5) * dy_w
    dw, _, sw, _, _, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, px_w, py_w)
    w_cap = smooth(0.0, 1.5, sw + 1.5) * smooth(0.0, 2.0, r_total_len - sw + 2.5)
    wv_rd = (1.0 - smooth(1.6, 3.2, dw)) * w_cap
    wv_yd = grid_at(clear_full, px_w, py_w)
    wv = np.maximum(wv_rd, wv_yd)
    swear = wear_im[wy0:wy1, wx0:wx1]
    swear[:, :, 0] = np.maximum(swear[:, :, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
    wear_im[wy0:wy1, wx0:wx1] = swear
    Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

    fh, fw = mix_im.shape[:2]
    dx_f, dy_f = FIELD_SIZE[0] / fw, FIELD_SIZE[1] / fh
    fx0 = max(0, int(math.floor((x0_roi - FIELD_ORIGIN[0]) / dx_f)))
    fx1 = min(fw, int(math.ceil((x1_roi - FIELD_ORIGIN[0]) / dx_f)))
    fy0 = max(0, int(math.floor((y0_roi - FIELD_ORIGIN[1]) / dy_f)))
    fy1 = min(fh, int(math.ceil((y1_roi - FIELD_ORIGIN[1]) / dy_f)))
    gy_f, gx_f = np.indices((fy1 - fy0, fx1 - fx0), dtype=np.float32)
    fx = FIELD_ORIGIN[0] + (gx_f + fx0 + 0.5) * dx_f
    fy = FIELD_ORIGIN[1] + (gy_f + fy0 + 0.5) * dy_f
    df, latf, sf, txf, tyf, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, fx, fy)
    cap_f = smooth(0.0, 1.4, sf + 1.4) * smooth(0.0, 2.2, r_total_len - sf + 3.0)
    band_rd = (1.0 - smooth(2.35, 4.10, df)) * cap_f
    rut_f = np.clip((np.exp(-((latf - 0.72) / 0.34) ** 2) + np.exp(-((latf + 0.72) / 0.34) ** 2)) * (1.0 - smooth(2.0, 2.9, df)) * cap_f, 0.0, 1.0)
    roots_rd = smooth(1.6, 2.8, df) * (1.0 - smooth(3.4, 5.2, df)) * cap_f
    yd_band = grid_at(clear_full, fx, fy)
    band_tot = np.maximum(band_rd, yd_band)
    grav_tot = np.clip(band_tot * 0.45, 0.0, 1.0)

    smix = mix_im[fy0:fy1, fx0:fx1]
    smix[:, :, 0] = np.maximum(smix[:, :, 0], np.rint(band_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 1] = np.maximum(smix[:, :, 1], np.rint(grav_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 2] = np.maximum(smix[:, :, 2], np.rint(roots_rd * 255.0).clip(0, 255).astype("u1"))
    mix_im[fy0:fy1, fx0:fx1] = smix

    strk = trk_im[fy0:fy1, fx0:fx1]
    upd_c = band_rd > 0.06
    strk[:, :, 0] = np.maximum(strk[:, :, 0], np.rint(rut_f * 255.0).clip(0, 255).astype("u1"))
    strk[:, :, 1] = np.where(upd_c, np.rint((txf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 1])
    strk[:, :, 2] = np.where(upd_c, np.rint((tyf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 2])
    trk_im[fy0:fy1, fx0:fx1] = strk

    leaf_im[fy0:fy1, fx0:fx1] = np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(roots_rd * 0.72 * 255.0).clip(0, 255).astype("u1"))

    Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(leaf_im).save(leaves_dir / "T_ShoulderLeafField.png")

    # 6. Prune HillsLandscape/planting.bin & harvest-trees.f32 inside compound + spur road
    r_tree = cKDTree(r_pts)
    h_rec = np.fromfile(hills_dir / "planting.bin", dtype=POINT)
    hx_m, hy_m = h_rec["x"] * 0.01, h_rec["y"] * 0.01
    hlx, hly = hx_m - SM_ORIGIN_X, hy_m - SM_ORIGIN_Y
    d_comp_h = rbox_sdf(hlx, hly, -0.5, -0.5, 31.0, 24.0, 5.5)
    hd_rd = r_tree.query(np.column_stack((hx_m, hy_m)))[0]
    is_canopy = np.isin(h_rec["slot"], [0, 1])
    prune_h = (d_comp_h <= 2.0) | (hd_rd <= 4.4) | (is_canopy & ((d_comp_h <= 7.0) | (hd_rd <= 5.4)))
    h_kept = h_rec[~prune_h]
    h_kept.tofile(hills_dir / "planting.bin")

    ht_path = hills_dir / "harvest-trees.f32"
    ht_pruned = 0
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        hscale = 100.0 if float(np.abs(ht[:, 0]).max()) > 2000.0 else 1.0
        tx_m, ty_m = ht[:, 0] / hscale, ht[:, 1] / hscale
        td_comp = rbox_sdf(tx_m - SM_ORIGIN_X, ty_m - SM_ORIGIN_Y, -0.5, -0.5, 31.0, 24.0, 5.5)
        td_rd = r_tree.query(np.column_stack((tx_m, ty_m)))[0]
        prune_ht = (td_comp <= 7.0) | (td_rd <= 5.2)
        ht_pruned = int(prune_ht.sum())
        ht[~prune_ht].astype("<f4").tofile(ht_path)
    print(f"[SM-R1-HILLS] Pruned HillsLandscape={int(prune_h.sum())}, harvest-trees={ht_pruned}", flush=True)

    # 7. Append vetted RoadVerge-R58 roadside + compound-perimeter rocks/pebbles/branches/ferns/verge grass!
    r48_cat = json.loads((R48_ROOT / "road-asset-catalog.json").read_text(encoding="utf-8"))
    by_role = {}
    for row in r48_cat:
        by_role.setdefault(row["role"], []).append(row)
    palette = [ln.strip() for ln in (road_dir / "reference-meshes.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    slot_rules = json.loads((road_dir / "road-slot-rules.json").read_text(encoding="utf-8"))
    r_rec_all = np.fromfile(road_dir / "planting.bin", dtype=POINT)
    # CRITICAL: Prune any pre-existing RoadLandscape boulders/props that now sit INSIDE the new 61 m spur road or compound!
    rx_m, ry_m = r_rec_all["x"] * 0.01, r_rec_all["y"] * 0.01
    rd_comp = rbox_sdf(rx_m - SM_ORIGIN_X, ry_m - SM_ORIGIN_Y, -0.5, -0.5, 30.5, 23.5, 5.5)
    rd_spur = r_tree.query(np.column_stack((rx_m, ry_m)))[0]
    prune_r = (rd_comp <= 2.0) | (rd_spur <= 4.3)
    r_rec = r_rec_all[~prune_r]
    print(f"[SM-R1-ROAD-PRUNE] Pruned pre-existing RoadLandscape conflicts inside spur road/compound: {int(prune_r.sum())}", flush=True)
    slot_map = {m: 16 + i for i, m in enumerate(palette)}
    def slot_of(mp: str) -> int:
        if mp not in slot_map:
            slot_map[mp] = 16 + len(palette)
            palette.append(mp)
            hit = next((c for c in r48_cat if c["mesh"] == mp), None)
            slot_rules[mp] = {"role": hit["role"] if hit else "rock_boulder", "size_cm": hit["size_cm"] if hit else [60, 60, 50]}
        return slot_map[mp]

    boulders = by_role.get("rock_boulder", []) + by_role.get("rock_cut", [])
    pebbles  = by_role.get("rock_pebble", [])
    branches = by_role.get("branch", [])
    ferns    = by_role.get("fol_fern", [])
    verge_f  = by_role.get("fol_wild_grass", []) + by_role.get("fol_dry_grass", [])

    added = []
    counts = {}
    def road_at(s_val: float):
        s_cl = max(0.0, min(r_total_len, s_val))
        idx = max(0, min(len(r_pts) - 2, int(np.searchsorted(r_sta, s_cl, side="right")) - 1))
        seg = max(1e-4, float(r_sta[idx + 1] - r_sta[idx]))
        t = max(0.0, min(1.0, (s_cl - float(r_sta[idx])) / seg))
        p = r_pts[idx] * (1.0 - t) + r_pts[idx + 1] * t
        tg = r_tang[idx] * (1.0 - t) + r_tang[idx + 1] * t
        tg /= max(1e-4, float(np.hypot(tg[0], tg[1])))
        return p, tg, np.array([-tg[1], tg[0]], dtype=np.float64)

    # A) 61 m Spur Road shoulders (strictly outside 4.8 m drivable wagon track + boulder radius -> ZERO road obstruction!)
    for s_val in np.arange(6.0, r_total_len - 11.0, 3.2):
        p0, _, left0 = road_at(float(s_val))
        for side in (-1.0, 1.0):
            if boulders and rng.random() < 0.46:
                pt = p0 + side * left0 * float(rng.uniform(4.4, 6.4))
                if float(q_tree.query(pt)[0]) >= 4.5 and float(r_tree.query(pt)[0]) >= 4.2:
                    rk = boulders[int(rng.integers(len(boulders)))]
                    added.append((float(pt[0]) * 100.0, float(pt[1]) * 100.0, float(rng.uniform(0, 360)), float(rng.uniform(0.76, 1.15)), slot_of(rk["mesh"])))
                    counts["SM_SpurBoulder"] = counts.get("SM_SpurBoulder", 0) + 1
            if pebbles and rng.random() < 0.62:
                pt = p0 + side * left0 * float(rng.uniform(2.75, 4.1))
                if float(q_tree.query(pt)[0]) >= 4.0 and float(r_tree.query(pt)[0]) >= 2.65:
                    pb = pebbles[int(rng.integers(len(pebbles)))]
                    added.append((float(pt[0]) * 100.0, float(pt[1]) * 100.0, float(rng.uniform(0, 360)), float(rng.uniform(0.75, 1.22)), slot_of(pb["mesh"])))
                    counts["SM_SpurPebble"] = counts.get("SM_SpurPebble", 0) + 1
            if branches and rng.random() < 0.28:
                pt = p0 + side * left0 * float(rng.uniform(3.9, 5.6))
                if float(q_tree.query(pt)[0]) >= 4.4 and float(r_tree.query(pt)[0]) >= 3.8:
                    br = branches[int(rng.integers(len(branches)))]
                    added.append((float(pt[0]) * 100.0, float(pt[1]) * 100.0, float(rng.uniform(0, 360)), float(rng.uniform(0.82, 1.10)), slot_of(br["mesh"])))
                    counts["SM_SpurBranch"] = counts.get("SM_SpurBranch", 0) + 1
            if ferns and rng.random() < 0.36:
                pt = p0 + side * left0 * float(rng.uniform(3.5, 5.4))
                if float(q_tree.query(pt)[0]) >= 4.2 and float(r_tree.query(pt)[0]) >= 3.4:
                    fn = ferns[int(rng.integers(len(ferns)))]
                    added.append((float(pt[0]) * 100.0, float(pt[1]) * 100.0, float(rng.uniform(0, 360)), float(rng.uniform(0.78, 1.16)), slot_of(fn["mesh"])))
                    counts["SM_SpurFern"] = counts.get("SM_SpurFern", 0) + 1
            if verge_f and rng.random() < 0.54:
                pt = p0 + side * left0 * float(rng.uniform(2.85, 4.4))
                if float(q_tree.query(pt)[0]) >= 3.8 and float(r_tree.query(pt)[0]) >= 2.75:
                    vf = verge_f[int(rng.integers(len(verge_f)))]
                    added.append((float(pt[0]) * 100.0, float(pt[1]) * 100.0, float(rng.uniform(0, 360)), float(rng.uniform(0.75, 1.10)), slot_of(vf["mesh"])))
                    counts["SM_SpurVerge"] = counts.get("SM_SpurVerge", 0) + 1

    # B) Compound Outer Perimeter Rim Ring (RoadVerge-R58 rocks, pebbles, ferns & verge grass softening
    #    South fence line, West flank behind Barracks/Crushing Shed & East outer skirt — 100% outside walkways!)
    for _ in range(420):
        clx = float(rng.uniform(-34.0, +24.0))
        cly = float(rng.uniform(-27.0, +25.0))
        d_c = float(rbox_sdf(np.array(clx), np.array(cly), -0.5, -0.5, 29.5, 22.5, 5.5))
        if not (0.5 <= d_c <= 5.2):
            continue
        wx_p, wy_p = SM_ORIGIN_X + clx, SM_ORIGIN_Y + cly
        # Keep clear of Gate Arch & Spur Road entry
        if float(r_tree.query([wx_p, wy_p])[0]) < 4.5:
            continue
        # Keep clear of steep back cliff face
        if clx > 22.0:
            continue
        roll_v = rng.random()
        if roll_v < 0.24 and boulders:
            it = boulders[int(rng.integers(len(boulders)))]
            sc = float(rng.uniform(0.78, 1.28))
            tag = "SM_RimBoulder"
        elif roll_v < 0.52 and pebbles:
            it = pebbles[int(rng.integers(len(pebbles)))]
            sc = float(rng.uniform(0.80, 1.32))
            tag = "SM_RimPebble"
        elif roll_v < 0.76 and ferns:
            it = ferns[int(rng.integers(len(ferns)))]
            sc = float(rng.uniform(0.82, 1.18))
            tag = "SM_RimFern"
        elif verge_f:
            it = verge_f[int(rng.integers(len(verge_f)))]
            sc = float(rng.uniform(0.78, 1.12))
            tag = "SM_RimVerge"
        else:
            continue
        added.append((wx_p * 100.0, wy_p * 100.0, float(rng.uniform(0, 360)), sc, slot_of(it["mesh"])))
        counts[tag] = counts.get(tag, 0) + 1

    if added:
        r_new = np.concatenate([r_rec, np.array(added, dtype=POINT)])
        r_new.tofile(road_dir / "planting.bin")
        (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
        (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2, ensure_ascii=False), encoding="utf-8")

    # 8. Save receipt & render verification terrain plan plot
    receipt = {
        "origin_m": [SM_ORIGIN_X, SM_ORIGIN_Y, SM_DATUM_M],
        "datums_world_m": {"tier1_yard": Z_T1_M, "pool_floor": Z_POOL_FLR, "pool_water": Z_POOL_WTR,
                           "tier2_mid": Z_T2_M, "tier3_upper": Z_T3_M},
        "hm_span_m": HM_SPAN_M,
        "mask_origin_m": [SM_ORIGIN_X - HM_SPAN_M * 0.5, SM_ORIGIN_Y - HM_SPAN_M * 0.5],
        "non_flat_t1_std_cm": round(t1_std_cm, 2),
        "non_flat_t1_span_cm": round(t1_span_cm, 2),
        "secondary_maps": sec_stats,
        "landscape_delta_max_cm": 0.0,
        "near_grass_removed": near_removed,
        "meadow_fine_kept": len(fine_kept),
        "hills_pruned": int(prune_h.sum()),
        "harvest_trees_pruned": ht_pruned,
        "spur_road": {"length_m": round(r_total_len, 2), "max_grade": round(float(grades.max()), 4),
                      "start_xyz": [round(float(v), 2) for v in road_xyz[0]],
                      "end_xyz": [round(float(v), 2) for v in road_xyz[-1]]},
        "pcg_added_total": len(added),
        "pcg_counts": counts,
    }
    (OUT_ROOT / "sulfurmine-r1-terrain-receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")

    fig, ax = plt.subplots(figsize=(9, 7.5), dpi=135, facecolor="#14181F")
    ix_p0, ix_p1 = x0_roi - WEST_I, x1_roi - WEST_I + 1
    iy_p0, iy_p1 = y0_roi - SOUTH_I, y1_roi - SOUTH_I + 1
    sub_z = z_new_m[iy_p0:iy_p1, ix_p0:ix_p1].T
    ls = LightSource(azdeg=315, altdeg=42)
    ax.imshow(ls.shade(sub_z, cmap=plt.cm.terrain, vert_exag=2.0, blend_mode="soft", vmin=-6, vmax=24),
              origin="lower", extent=[y0_roi, y1_roi, x0_roi, x1_roi], aspect="equal")
    cs = ax.contour(np.arange(y0_roi, y1_roi + 1), np.arange(x0_roi, x1_roi + 1), sub_z,
                    levels=np.arange(-6, 26, 2), colors="#111111", linewidths=0.55, alpha=0.6)
    ax.clabel(cs, inline=True, fontsize=7, fmt="%+.0fm")
    ax.plot(q_pts[:, 1], q_pts[:, 0], color="#E8CFA0", lw=2.2, label="quarry-road.csv (0cm drift)")
    ax.plot(r_pts[:, 1], r_pts[:, 0], color="#FF6B4A", lw=2.8, label=f"Sulfur Mine Spur Road ({r_total_len:.0f}m, <4%)")
    ax.scatter([SM_ORIGIN_Y], [SM_ORIGIN_X], s=110, c="#FFE047", marker="*", zorder=8, label="Site A Origin (-307,+227)")
    ax.set_xlim(y0_roi, y1_roi); ax.set_ylim(x0_roi, x1_roi)
    ax.set_xlabel("World Y (East, m)", color="#C8D4E0"); ax.set_ylabel("World X (North / Uphill, m)", color="#C8D4E0")
    ax.set_title(f"SulfurMine-R1 V3.3 Non-Flat Site A Relief (T1 Span={t1_span_cm:.0f}cm) + R48 Spur Road & PCG ({len(added)} pts)", color="#F6E27F", fontsize=10.5)
    ax.legend(loc="lower right", fontsize=8.5, facecolor="#14181FE6", labelcolor="#FFF")
    ax.tick_params(colors="#A8B8C8")
    plot_path = REV_DIR / "SulfurMine_R1_SiteA_TerrainPlan.png"
    fig.savefig(plot_path, dpi=135, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    print(f"[SM-R1-DONE] Saved receipt & {plot_path} (PCG added={len(added)})", flush=True)


if __name__ == "__main__":
    main()
