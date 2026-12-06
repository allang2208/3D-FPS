"""Prepare IronMine-R2 Heightmap-First Open-Cut Iron Mine Terrain, Stepped Excavation Pits,
Exposed Cut-Bank Cliff Masks (T_CliffField), 16-bit Metric Heightmap (H_IronMine_R2.png),
High-Res 1024x1024 Ground Zone Mask (T_IM_GroundZoneMask.png), Clean Polka-Dot-Free RoadMix,
and 221 m Valley Haul Road.

Follows FPSGAME ue5-landscape-authoring standard workflow:
  1. Author authoritative 16-bit metric heightmap FIRST (upper industrial terrace with natural
     wagon ruts & subtle relief + 2-tier recessed Main Open-Cut Iron Pit down to -1.65 m with
     <=14% walkable haulage ramp & drainage sump + recessed NW Prospecting Trench -1.05 m +
     recessed NE Cliff-Toe Ore Cut -0.95 m + continuous sculpted North Ironstone Escarpment).
  2. Derive pixel-sharp cut-bank rock exposure (T_CliffField.png & cliff-mask.u8) directly from
     the final R2 heightmap slope & excavation rim.
  3. Bake high-resolution T_IM_GroundZoneMask.png (64x64 m @ 6.25 cm/px) to drive the R2
     heightmap-displaced ground mesh & 6-step POM shader (M_IM_WorkGround_Displaced).
  4. Eliminate yard polka-dots on underlying Landscape (cPlan.g=0.96, moist=0 -> quarryPure
     gravel path) while painting crisp gravel/ruts on the 221 m valley haul road.

Built non-destructively on top of MountainObservatory-R1 (0.00 cm drift on Witch Hut,
Lumber Mill, Village, Quarry, Observatory, RiverLake, EastBridge, and Y=+252 m seam!).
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
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, maximum_filter
from scipy.spatial import cKDTree

FOREST_TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(FOREST_TOOLS))

from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, road_coords, warped_noise

WEST = int(WEST)    # -624
SOUTH = int(SOUTH)  # -320
SEED = 202612052

# Unified R48 Road shader domain (X in [-544..+224], Y in [-72..+960])
FIELD_ORIGIN = (-544.0, -72.0)
FIELD_SIZE = (768.0, 1032.0)

# Redridge Iron Mine compound center & local 64x64 m authoritative heightmap domain
IM_CENTER = (38.0, -39.0)
IM_HALF = (20.5, 20.0)
IM_CORNER_R = 7.5
IM_DATUM_M = -1.80
HM_SPAN_M = 64.0          # covers X in [+6..+70], Y in [-71..-7]
HM_RES = 512              # 0.125 m (12.5 cm) per texel for H_IronMine_R2.png
MASK_RES = 1024           # 0.0625 m (6.25 cm) per texel for T_IM_GroundZoneMask.png

# Organic meandering valley haul road spline (~238.4 m, R_min=19.1 m, natural S-bends + contour ripples)
# from existing west forest branch (-71.2, +170.7) -> Iron Mine East Gate (+35.5, -21.0)
ROAD_ANCHORS_M = np.array([
    [-71.20, 170.70],
    [-69.00, 158.11],
    [-68.66, 142.49],
    [-64.39, 128.04],
    [-52.35, 117.92],
    [-37.41, 109.16],
    [-24.52,  98.76],
    [-18.63,  85.71],
    [-18.16,  69.65],
    [-18.77,  52.24],
    [-13.54,  37.08],
    [ -1.39,  26.77],
    [ 12.75,  17.81],
    [ 25.63,   8.66],
    [ 32.73,  -2.45],
    [ 34.91, -12.54],
    [ 35.50, -21.00],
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


def im_yard_sdf(x, y):
    base = rounded_box_sdf(x, y, IM_CENTER[0], IM_CENTER[1], IM_HALF[0], IM_HALF[1], IM_CORNER_R)
    # R7 SE Worker Shelter barracks wing (lx in [-24.4..-10.8], ly in [+4.8..+20.0], smooth fillet k=2.0)
    lobe = rounded_box_sdf(x, y, IM_CENTER[0] - 17.6, IM_CENTER[1] + 12.4, 6.8, 7.6, 2.8)
    k = 2.0
    h = np.maximum(k - np.abs(base - lobe), 0.0) / k
    return np.minimum(base, lobe) - h * h * k * 0.25


def im_yard_sdf_jagged(x, y):
    """Deterministic multi-octave domain-warped organic jagged boundary around the Iron Mine yard!
    Eliminates straight/oval borders across Landscape C_LayerInfo, T_IM_GroundZoneMask, T_RoadMixField,
    T_ContinuousMeadowField, near_grass, meadow-fine, and encroaching forest PCG!
    """
    base = im_yard_sdf(x, y)
    wx = x + 2.4 * np.sin(y * 0.17 + 0.7) + 1.15 * np.cos(x * 0.29 - y * 0.23)
    wy = y + 2.4 * np.cos(x * 0.19 - 1.3) + 1.15 * np.sin(y * 0.31 + x * 0.21)
    lobes = (
        2.15 * np.sin(wx * 0.18 + wy * 0.13 + 0.4) * np.cos(wx * 0.11 - wy * 0.21 + 1.1)
        + 1.55 * np.sin(wx * 0.37 - wy * 0.29 + 2.3)
        + 0.90 * np.cos(wx * 0.73 + wy * 0.61 - 0.8)
        + 0.52 * np.sin(wx * 1.43 - wy * 1.29 + 1.7)
    )
    # Strong jagged encroachment along the outer perimeter without biting into inner pits/buildings
    rim_w = smooth(-5.0, -1.0, base) * (1.0 - smooth(6.5, 11.5, base))
    # Keep East Gate road opening cleanly clear so the road joins seamlessly
    lx, ly = x - IM_CENTER[0], y - IM_CENTER[1]
    gate_clear = 1.0 - np.exp(-(((lx + 2.5) / 5.5) ** 2 + ((ly - 18.0) / 5.5) ** 2))
    return base + lobes * rim_w * gate_clear


def seg_dist_and_t(px, py, ax, ay, bx, by):
    """Vectorized distance & parameter t in [0..1] to 2D segment A->B."""
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    t = np.clip(((px - ax) * vx + (py - ay) * vy) / max(l2, 1e-8), 0.0, 1.0)
    dx = px - (ax + vx * t)
    dy = py - (ay + vy * t)
    return np.hypot(dx, dy), t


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


def eval_open_pit_relief(wx, wy, n_macro, n_micro):
    """Evaluate exact real-world open-cut iron mine elevation delta (m relative to IM_DATUM_M)
    AND diagnostic semantic masks on ANY world-meter grid (1 m Landscape OR 0.125 m H_IronMine_R2!).

    Coordinate system: local lx = wx - 38.0 (+X North toward Mine Adit), ly = wy + 39.0 (+Y East toward Gate).
    """
    lx = wx - IM_CENTER[0]
    ly = wy - IM_CENTER[1]

    # Subtle organic warp so pit contours read as hand-cut rock strata, never geometric ellipses
    lw_x = lx + 0.65 * n_macro + 0.22 * n_micro
    lw_y = ly + 0.65 * n_micro - 0.22 * n_macro

    # -------------------------------------------------------------------------
    # 1. RAIL CORRIDOR & HERO STRUCTURE FLAT PROTECTION PADS (zero tilt under buildings/rails!)
    # -------------------------------------------------------------------------
    # Narrow-gauge rails: Adit (+15.6,-4.5) -> Turntable (+1.8,-4.5) -> East (+1.8,+5.5) & West (+1.8,-10.5)
    d_rail_n, _ = seg_dist_and_t(lx, ly, 1.8, -4.5, 16.0, -4.5)
    d_rail_ew, _ = seg_dist_and_t(lx, ly, 1.8, -10.8, 1.8, 6.2)
    rail_dist = np.minimum(d_rail_n, d_rail_ew)
    pad_prot = 1.0 - smooth(1.6, 2.8, rail_dist)

    # Protect exact structure footprints at upper terrace datum (-1.80 m)
    struct_pads = [
        # (cx, cy, hx, hy, margin)
        (12.4,   5.2, 4.0, 4.0, 2.2),  # A1 Headframe (shifted cleanly clear of M04 & North cliff!)
        (14.6,   2.2, 2.6, 2.6, 1.8),  # DoubleDrumWinch pad between Headframe & Adit
        (14.2,  -4.5, 2.4, 2.4, 1.4),  # A2 Mine Adit front rail threshold only (releases rear & wings for steep mountain embedding!)
        (-2.5,  18.0, 4.6, 3.8, 2.4),  # A3 Gate Arch + Forecourt
        (-11.8, -9.8, 4.4, 4.4, 2.4),  # A4 Blast Furnace + Ingots
        ( 1.8, -13.8, 4.6, 4.4, 2.2),  # A5 Ore Crusher Shed
        (-17.0, 12.4, 5.4, 5.6, 2.4),  # R7 2-Story Worker Shelter Barracks + Porch + Chimney flat pad
        ( -9.0, 16.8, 3.0, 2.6, 1.6),  # R7 Relocated Tally Booth (-9.6,17.4) & Ruined Wrecked Ore Wagon (-8.2,16.4)
        (-15.8, -4.2, 2.8, 2.8, 1.6),  # R7 Relocated Ruined Collapsed Miner Tent & Restored SW Ore Heap pad
    ]
    for cx, cy, hx, hy, mg in struct_pads:
        sd = rounded_box_sdf(lx, ly, cx, cy, hx, hy, 1.4)
        pad_prot = np.maximum(pad_prot, 1.0 - smooth(0.0, mg, sd))

    # -------------------------------------------------------------------------
    # 2. PIT A: MAIN CENTRAL-SOUTH 2-TIER STEPPED OPEN-CUT IRON PIT (M01 + M03)
    #    Spans roughly lx in [-14.0 .. -1.2], ly in [-7.5 .. +9.2] (~13 m N-S x 16.5 m E-W)
    #    - Tier 1 Stepped Bench: -0.85 m (Z = -2.65 m)
    #    - Tier 2 Deep Pit Floor: -1.62 m (Z = -3.42 m), with drainage sump hollow (-1.80 m)
    #    - Wide East Walkable Haulage Ramp (4.4 m wide, <=13.5% slope) entering from (+Y East)!
    # -------------------------------------------------------------------------
    # Outer Pit Tier-1 Bench bowl (steep cut-banks around N, W, S rims; open to East ramp!)
    sdf_pita_t1 = rounded_box_sdf(lw_x, lw_y, -6.4, -0.4, 6.4, 8.0, 3.8)
    # Inner Pit Tier-2 Deep Floor (centered around M01 @ (-7.2, +3.2) & M03 toe @ (-4.5, -3.5))
    sdf_pita_t2 = rounded_box_sdf(lw_x, lw_y, -6.9, 1.2, 4.0, 5.2, 2.6)
    # West stepped ore pocket for M03 @ (-4.2, -4.8) at intermediate -1.32 m depth!
    sdf_pita_m03 = rounded_box_sdf(lw_x, lw_y, -4.4, -4.6, 3.4, 3.4, 2.0)

    # Tier depths (steep 1.8 m horizontal cut walls -> ~32-40 deg natural rock bench face!)
    w_t1 = 1.0 - smooth(-0.9, 1.35, sdf_pita_t1)
    w_t2 = 1.0 - smooth(-0.7, 1.25, sdf_pita_t2)
    w_m03 = 1.0 - smooth(-0.6, 1.20, sdf_pita_m03)

    # Combine terraced pit floor (Tier 1 -> Tier 2 -> M03 west bench)
    pit_a_depth = -0.84 * w_t1
    pit_a_depth = np.minimum(pit_a_depth, -1.60 * w_t2)
    pit_a_depth = np.minimum(pit_a_depth, -1.30 * w_m03)

    # Drainage sump micro-hollow in lowest central pit pocket (-1.78 m total, collects oxide mud/glint)
    d_sump = np.hypot((lx + 8.6) / 2.2, (ly - 0.6) / 2.6)
    w_sump = 1.0 - smooth(0.45, 1.15, d_sump)
    pit_a_depth -= 0.18 * w_sump * w_t2

    # WIDE WALKABLE HAULAGE RAMP descending smoothly from East Yard (-5.8, +12.2, dz=0.0)
    # straight into Tier 2 Pit Floor (-6.8, +3.6, dz=-1.60) -> Length = 8.7 m? Wait: 1.60/11.5 = 13.9%!
    # Let's make ramp 11.8 m long: (-5.5, +13.6, dz=0.0) -> (-7.0, +2.0, dz=-1.60) => grade = 13.5% (7.7 deg!)
    # Smooth S-curve ramp elevation from 0.0 -> -1.60 m across full 12.6 m ramp length (<=13.5% grade!)
    d_ramp_a, t_ramp_a = seg_dist_and_t(lx, ly, -5.0, 14.6, -7.0, 2.2)
    t_sm = t_ramp_a * t_ramp_a * (3.0 - 2.0 * t_ramp_a)
    z_ramp_a = -1.60 * (0.45 * t_ramp_a + 0.55 * t_sm)
    # Ramp corridor width: 2.4 m half-width (4.8 m full walkable roadway!) + smooth organic side batters
    w_ramp_a = (1.0 - smooth(2.15, 3.85, d_ramp_a)) * smooth(-0.04, 0.08, t_ramp_a) * (1.0 - smooth(0.90, 1.04, t_ramp_a))
    pit_a_with_ramp = pit_a_depth * (1.0 - w_ramp_a) + z_ramp_a * w_ramp_a
    # Also ensure smooth entry from pit floor onto M03 west bench (dz=-1.60 -> -1.30 over 5.5 m = 5.4% grade!)
    d_bench_walk, t_bw = seg_dist_and_t(lx, ly, -6.4, -0.5, -4.4, -4.6)
    w_bw = (1.0 - smooth(1.6, 2.8, d_bench_walk))
    z_bw = -1.60 * (1.0 - t_bw) + -1.30 * t_bw
    pit_a_with_ramp = pit_a_with_ramp * (1.0 - 0.65 * w_bw) + z_bw * (0.65 * w_bw)

    # -------------------------------------------------------------------------
    # 3. PIT B: RECESSED NORTH-WEST PROSPECTING TRENCH (M02 @ local (+9.8, -13.8))
    #    - Floor depth: -1.05 m (Z = -2.85 m), ~8.5 x 8.5 m carved into NW cliff-toe
    #    - Walkable ramp entering cleanly from South-East (+7.8, -7.8 -> +9.6, -13.5, len=6.0 m?
    #      make len=8.0 m: (+5.8, -7.8, dz=0.0) -> (+9.8, -13.5, dz=-1.05) => 13.1%!)
    # -------------------------------------------------------------------------
    sdf_pitb = rounded_box_sdf(lw_x, lw_y, 10.2, -14.2, 4.2, 4.2, 2.2)
    w_pitb = 1.0 - smooth(-0.7, 1.35, sdf_pitb)
    pit_b_depth = -1.05 * w_pitb

    d_ramp_b, t_ramp_b = seg_dist_and_t(lx, ly, 5.4, -7.6, 9.8, -13.6)
    z_ramp_b = -1.05 * (t_ramp_b * t_ramp_b * (3.0 - 2.0 * t_ramp_b))
    w_ramp_b = (1.0 - smooth(1.85, 3.20, d_ramp_b)) * smooth(-0.02, 0.08, t_ramp_b) * (1.0 - smooth(0.90, 1.02, t_ramp_b))
    pit_b_with_ramp = pit_b_depth * (1.0 - w_ramp_b) + z_ramp_b * w_ramp_b

    # -------------------------------------------------------------------------
    # 4. PIT C: RECESSED NORTH-EAST CLIFF-TOE ORE CUT (M04 @ local (+8.8, +13.2))
    #    - Floor depth: -0.95 m (Z = -2.75 m), carved beside East ironstone outcrop
    #    - Walkable entry ramp from South Gate Forecourt (+2.5, +13.2 -> +8.8, +13.2, len=6.3 m -> 15%;
    #      make len=7.8 m: (+1.2, +13.6, dz=0.0) -> (+8.8, +13.2, dz=-0.95) => 12.2%!)
    # -------------------------------------------------------------------------
    sdf_pitc = rounded_box_sdf(lw_x, lw_y, 9.0, 13.4, 3.8, 3.8, 2.1)
    w_pitc = 1.0 - smooth(-0.65, 1.30, sdf_pitc)
    pit_c_depth = -0.95 * w_pitc

    d_ramp_c, t_ramp_c = seg_dist_and_t(lx, ly, 1.2, 13.8, 8.6, 13.4)
    z_ramp_c = -0.95 * (t_ramp_c * t_ramp_c * (3.0 - 2.0 * t_ramp_c))
    w_ramp_c = (1.0 - smooth(1.80, 3.10, d_ramp_c)) * smooth(-0.02, 0.08, t_ramp_c) * (1.0 - smooth(0.90, 1.02, t_ramp_c))
    pit_c_with_ramp = pit_c_depth * (1.0 - w_ramp_c) + z_ramp_c * w_ramp_c

    # -------------------------------------------------------------------------
    # 5. NATURAL UPPER TERRACE MICRO-RELIEF (wagon ruts, subtle drainage, rock floor ripples!)
    #    Zeroed strictly under hero structure pads & rails so zero floating/clipping!
    # -------------------------------------------------------------------------
    # Gate-to-Loading-Bay wagon ruts across East yard
    d_yard_trk, _ = seg_dist_and_t(lx, ly, -2.5, 18.0, -3.2, 8.5)
    rut_y1 = np.exp(-((d_yard_trk - 0.72) / 0.34) ** 2)
    rut_y2 = np.exp(-((d_yard_trk + 0.72) / 0.34) ** 2)
    yard_ruts = -0.048 * (rut_y1 + rut_y2) * (1.0 - smooth(1.8, 3.2, d_yard_trk))

    # Subtle realistic industrial yard undulation (+/- 5 cm on open ground, 0 on rails/pads)
    open_micro = (0.052 * n_macro + 0.026 * n_micro) * (1.0 - pad_prot)

    # Combine all recessed pits + ramps + natural yard relief (protecting buildings & rails strictly!)
    pit_dz = np.minimum(np.minimum(pit_a_with_ramp, pit_b_with_ramp), pit_c_with_ramp)
    pit_dz = pit_dz * (1.0 - pad_prot)
    # Add rocky strata floor roughness inside pits (+/- 3.5 cm)
    in_any_pit = np.clip(np.maximum.reduce([w_t1, w_pitb, w_pitc]), 0.0, 1.0)
    pit_rock_micro = (0.038 * n_micro + 0.024 * n_macro) * in_any_pit * (1.0 - np.maximum.reduce([w_ramp_a, w_ramp_b, w_ramp_c]))

    # Natural raised earthen spoil berm hugging the South-West outer pit lip (+0.32 m organic rim!)
    d_berm_sw = np.abs(sdf_pita_t1 - 2.4)
    w_berm = (1.0 - smooth(0.4, 2.4, d_berm_sw)) * smooth(-12.5, -8.5, -lx) * (1.0 - pad_prot) * (1.0 - w_ramp_a)
    spoil_berm = 0.28 * w_berm * np.clip(0.65 + 0.45 * n_macro, 0.2, 1.1)

    total_dz = pit_dz + yard_ruts * (1.0 - pad_prot) + open_micro * (1.0 - in_any_pit) + pit_rock_micro + spoil_berm

    # -------------------------------------------------------------------------
    # 6. CONTINUOUS NORTH IRONSTONE ESCARPMENT (+5.6 m sculpted hillside swallowing Mine Adit!)
    #    R8: Brings mountain hillside forward right over & flanking SM_IM_MineAdit_* while carving
    #    a tight 2.5 m walkable tunnel throat notch for the rails & SM_IM_AditTunnelRecess!
    # -------------------------------------------------------------------------
    adit_flank_bulge = np.exp(-((ly + 4.5) / 5.2) ** 2)
    esc_edge = 17.6 + 1.4 * np.sin((ly + 4.5) * 0.14) + 1.0 * n_macro - 2.1 * adit_flank_bulge
    esc_x = lx - esc_edge
    w_esc_lat = 1.0 - smooth(17.5, 24.5, np.abs(ly + 1.5))
    esc_peak = 4.6 + 1.35 * adit_flank_bulge
    esc_rise = esc_peak * smooth(0.0, 4.6, esc_x) * (1.0 - smooth(9.5, 17.0, esc_x)) * w_esc_lat
    esc_rise *= np.clip(0.86 + 0.26 * n_macro, 0.58, 1.22)
    # Tight walkable tunnel-mouth throat pocket so rails & 1.5 m portal threshold stay dead-flat at Z=0
    # while both stone masonry wings (|ly+4.5|>=2.1 m) and rear mountain mass (lx>=18.5 m) bury the Adit!
    adit_throat = (1.0 - smooth(1.20, 2.35, np.abs(ly + 4.5))) * (1.0 - smooth(17.0, 19.0, lx))
    esc_rise = esc_rise * (1.0 - adit_throat)
    total_dz = total_dz + esc_rise

    masks = {
        "in_pit": in_any_pit,
        "pit_a": w_t1,
        "pit_a_deep": w_t2,
        "pit_b": w_pitb,
        "pit_c": w_pitc,
        "ramps": np.clip(np.maximum.reduce([w_ramp_a, w_ramp_b, w_ramp_c]), 0.0, 1.0),
        "sump": np.clip(w_sump * w_t2, 0.0, 1.0),
        "pad_prot": pad_prot,
        "esc_rise": esc_rise,
        "rail_dist": rail_dist,
        "yard_ruts": np.clip((rut_y1 + rut_y2) * (1.0 - smooth(1.6, 2.8, d_yard_trk)), 0.0, 1.0),
    }
    return total_dz, masks


def main():
    obs_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/MountainObservatory-R1")
    r48_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadUpgrade-R48")
    rock_catalog = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/rock-pool.json")
    out_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2/TerrainBuild")
    review_dir = Path("F:/FPSGAMEData/ArtReviews/IronMineR2_20261205")
    review_dir.mkdir(parents=True, exist_ok=True)

    ter_dir = out_root / "Terrain"
    rm_dir = out_root / "RoadMix"
    leaves_dir = rm_dir / "Leaves"
    themes_dir = out_root / "Themes"
    hills_dir = themes_dir / "HillsLandscape"
    road_dir = themes_dir / "RoadLandscape"

    # 1. Clone MountainObservatory-R1 baseline cleanly (0.00 cm drift everywhere else!)
    print(f"[IM-R2] Cloning MountainObservatory-R1 -> {out_root}", flush=True)
    if out_root.exists():
        shutil.rmtree(out_root)
    shutil.copytree(obs_root, out_root)

    rng = np.random.default_rng(SEED)
    z0_cm = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE)
    z0_m = z0_cm.astype(np.float64) * 0.01
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()
    cliff_orig = np.fromfile(ter_dir / "cliff-mask.u8", "u1").reshape(SIDE, SIDE)
    cf_orig = np.asarray(Image.open(ter_dir / "T_CliffField.png").convert("RGBA")).copy()

    # 2. Build 221 m Valley Haul Road Spline + Longitudinal Z Profile (<= 9%)
    r_pts, r_sta, r_tang, r_curv = build_road_spline(ROAD_ANCHORS_M, step_m=0.5)
    r_total_len = float(r_sta[-1])
    z_raw_road = grid_at(z0_m, r_pts[:, 0], r_pts[:, 1]).astype(np.float64)
    z_start = float(z_raw_road[0])
    z_end = IM_DATUM_M

    z_prof = gaussian_filter(z_raw_road, sigma=14.0, mode="nearest")
    w_s0 = 1.0 - smooth(0.0, 10.0, r_sta)
    w_s1 = smooth(r_total_len - 18.0, r_total_len - 3.0, r_sta)
    z_prof = z_prof * (1.0 - w_s0) + z_start * w_s0
    z_prof = z_prof * (1.0 - w_s1) + z_end * w_s1

    ds_r = np.maximum(np.diff(r_sta), 1e-4)
    for _ in range(50):
        z_prof[0] = z_start
        z_prof[-1] = z_end
        for k in range(1, len(z_prof) - 1):
            lim = 0.085 * ds_r[k - 1]
            z_prof[k] = np.clip(z_prof[k], z_prof[k - 1] - lim, z_prof[k - 1] + lim)
        for k in range(len(z_prof) - 2, 0, -1):
            lim = 0.085 * ds_r[k]
            z_prof[k] = np.clip(z_prof[k], z_prof[k + 1] - lim, z_prof[k + 1] + lim)
        z_sm = gaussian_filter(z_prof, sigma=2.5, mode="nearest")
        z_prof[1:-1] = 0.72 * z_prof[1:-1] + 0.28 * z_sm[1:-1]
    z_prof[0] = z_start
    z_prof[-1] = z_end
    grades = np.abs(np.diff(z_prof) / ds_r)
    print(f"[IM-R2-ROAD] Length={r_total_len:.1f} m, Z={z_prof[0]:.2f}->{z_prof[-1]:.2f} m, max_grade={grades.max()*100:.1f}%", flush=True)

    with (ter_dir / "ironmine-road.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x_m", "y_m", "z_m", "s_m"])
        for (px, py), pz, ps in zip(r_pts, z_prof, r_sta):
            wr.writerow([f"{px:.3f}", f"{py:.3f}", f"{pz:.3f}", f"{ps:.3f}"])

    # 3. Grade ROI (X in [-86..+86], Y in [-72..+186]) with STEPPED OPEN-CUT PITS & NORTH ESCARPMENT!
    x0_roi, x1_roi = -86, 86
    y0_roi, y1_roi = -72, 186
    ix0, ix1 = x0_roi - WEST, x1_roi - WEST + 1
    iy0, iy1 = y0_roi - SOUTH, y1_roi - SOUTH + 1
    yy_s, xx_s = np.mgrid[y0_roi:y1_roi + 1, x0_roi:x1_roi + 1].astype(np.float64)
    z_orig_s = z0_m[iy0:iy1, ix0:ix1].copy()

    n_bank = warped_noise(rng, xx_s, yy_s, 11.0, 2.5, ((15.0, 0.55), (6.5, 0.30), (2.8, 0.15)))
    n_rut = warped_noise(rng, xx_s, yy_s, 9.0, 2.0, ((13.0, 0.50), (5.5, 0.32), (2.3, 0.18)))
    n_lat = fbm_field(rng, xx_s, yy_s, [(16.0, 0.65), (7.0, 0.35)])
    n_pit_mac = fbm_field(rng, xx_s, yy_s, [(8.5, 0.58), (3.8, 0.42)])
    n_pit_mic = fbm_field(rng, xx_s, yy_s, [(2.6, 0.60), (1.1, 0.40)])

    dist_r, lat_r, s_r, tx_r, ty_r, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, xx_s, yy_s)
    z_road_s = np.interp(s_r, r_sta, z_prof)

    r_start = smooth(1.0, 7.5, s_r)
    r_end = 1.0 - smooth(r_total_len - 10.0, r_total_len - 1.5, s_r)
    bank_reach = 6.2 + 1.8 * n_bank
    w_road = (1.0 - smooth(2.25, 2.25 + np.maximum(3.8, bank_reach), dist_r)) * r_start * r_end

    lat_sh = lat_r - 0.16 * n_lat
    rut_l = np.exp(-((lat_sh - 0.72) / 0.38) ** 2)
    rut_r = np.exp(-((lat_sh + 0.72) / 0.38) ** 2)
    wear_a = np.clip(0.78 + 0.24 * n_rut, 0.35, 1.15)
    road_micro = (
        -0.056 * wear_a * (rut_l + rut_r)
        + 0.032 * np.exp(-(lat_sh / 0.44) ** 2)
        + 0.028 * n_rut * (1.0 - smooth(1.8, 3.8, dist_r))
    ) * (1.0 - smooth(2.35, 4.5, dist_r)) * r_start * r_end

    # Base yard envelope & sculpted open-cut pit relief
    ysdf = im_yard_sdf(xx_s, yy_s)
    ysdf_jag = im_yard_sdf_jagged(xx_s, yy_s)
    north_steep = smooth(54.0, 62.0, xx_s)
    south_edge = smooth(-56.0, -64.0, yy_s)
    skirt_w = (14.0 - 6.0 * north_steep - 3.5 * south_edge) + 2.4 * n_bank
    w_yard = 1.0 - smooth(0.4, 0.4 + np.maximum(6.5, skirt_w), ysdf)

    # Carve 6-8 natural shallow mud-road puddle hollows along gentle stretches of the 221 m haul road (R48 mud-road standard!)
    gy0_s, gx0_s = np.gradient(gaussian_filter(z_orig_s, 1.4))
    slope0_s = np.hypot(gx0_s, gy0_s)
    puddle_sites = []
    puddle_carve_s = np.zeros_like(z_orig_s, dtype=np.float64)
    at_sp = 22.0
    while at_sp < r_total_len - 28.0:
        jp = min(int(np.searchsorted(r_sta, at_sp)), len(r_pts) - 1)
        px_p, py_p = float(r_pts[jp, 0]), float(r_pts[jp, 1])
        side_p = float(rng.choice([-0.78, 0.78, 0.0]) + rng.uniform(-0.28, 0.28))
        hx_p = px_p - float(r_tang[jp, 1]) * side_p
        hy_p = py_p + float(r_tang[jp, 0]) * side_p
        ix_p, iy_p = int(round(hx_p)) - x0_roi, int(round(hy_p)) - y0_roi
        if 4 <= ix_p < z_orig_s.shape[1] - 4 and 4 <= iy_p < z_orig_s.shape[0] - 4:
            if slope0_s[iy_p, ix_p] < 0.14:
                rx_p = float(rng.uniform(1.45, 2.55))
                ry_p = float(rng.uniform(0.85, 1.45))
                dp_p = float(rng.uniform(0.045, 0.075))
                ang_p = math.atan2(float(r_tang[jp, 1]), float(r_tang[jp, 0])) + float(rng.uniform(-0.16, 0.16))
                puddle_sites.append({"s_m": round(at_sp, 1), "x": hx_p, "y": hy_p, "rx": rx_p, "ry": ry_p, "angle": ang_p, "depth_m": dp_p})
                cs_p, sn_p = math.cos(ang_p), math.sin(ang_p)
                dx_p, dy_p = xx_s - hx_p, yy_s - hy_p
                u_p = (dx_p * cs_p + dy_p * sn_p) / rx_p
                v_p = (-dx_p * sn_p + dy_p * cs_p) / ry_p
                basin_p = np.maximum(0.0, 1.0 - (u_p * u_p + v_p * v_p)) ** 2
                puddle_carve_s = np.minimum(puddle_carve_s, -dp_p * basin_p)
                at_sp += float(rng.uniform(24.0, 38.0))
                continue
        at_sp += float(rng.uniform(10.0, 16.0))
    print(f"[IM-R3-PUDDLES] Carved {len(puddle_sites)} shallow mud-road puddle hollows along 221 m haul road", flush=True)

    roi_prot = (
        smooth(x0_roi + 1.0, x0_roi + 7.0, xx_s) * smooth(x1_roi - 1.0, x1_roi - 7.0, xx_s)
        * smooth(y0_roi + 1.0, y0_roi + 7.0, yy_s) * smooth(y1_roi - 1.0, y1_roi - 7.0, yy_s)
    )
    w_tot = np.clip(np.maximum(w_road, w_yard), 0.0, 1.0) * roi_prot

    # Compute exact open-pit relief (terraced pits, ramps, ruts, north escarpment!)
    pit_dz_s, pit_masks_s = eval_open_pit_relief(xx_s, yy_s, n_pit_mac, n_pit_mic)
    yard_target_z = IM_DATUM_M + pit_dz_s

    z_target = (z_road_s * w_road * (1.0 - w_yard) + yard_target_z * w_yard) / np.maximum(w_road * (1.0 - w_yard) + w_yard, 1e-5)
    z_graded = z_orig_s * (1.0 - w_tot) + z_target * w_tot + (road_micro + puddle_carve_s) * (1.0 - w_yard) * roi_prot

    # Gently polish outer skirt transitions WITHOUT smoothing away sharp stepped pit walls!
    z_pol = gaussian_filter(z_graded, sigma=2.0)
    hinge_w = smooth(0.02, 0.25, w_tot) * (1.0 - smooth(0.84, 0.98, w_yard)) * roi_prot
    z_final_s = z_graded * (1.0 - 0.72 * hinge_w) + z_pol * (0.72 * hinge_w)

    # Pin inner compound (ysdf <= 0.4) cleanly to exact sculpted open-pit heightfield!
    inner_lock = (1.0 - smooth(-0.6, 1.2, ysdf)) * roi_prot
    z_final_s = z_final_s * (1.0 - inner_lock) + yard_target_z * inner_lock
    # Also let North Escarpment rise cleanly across the north rim (ysdf > 0 on +X side)
    esc_outer = pit_masks_s["esc_rise"] * smooth(0.0, 2.0, ysdf) * (1.0 - smooth(12.0, 18.0, ysdf)) * roi_prot
    z_final_s = z_final_s + esc_outer

    active_s = (w_tot > 0.003) | (dist_r < 11.0) | (ysdf < 18.0) | (esc_outer > 0.02)
    z_new_cm = z0_cm.copy()
    sub_new_cm = np.rint(z_final_s * 100.0).astype("<i2")
    sub_delta_cm = (sub_new_cm.astype(np.int32) - z0_cm[iy0:iy1, ix0:ix1].astype(np.int32)).astype("<i2")
    sub_delta_cm[~active_s] = 0
    z_new_cm[iy0:iy1, ix0:ix1] = (z0_cm[iy0:iy1, ix0:ix1].astype(np.int32) + sub_delta_cm.astype(np.int32)).astype("<i2")
    z_new_m = z_new_cm.astype(np.float64) * 0.01

    full_delta_cm = (z_new_cm.astype(np.int32) - z0_cm.astype(np.int32)).astype("<i2")
    z_new_cm.tofile(ter_dir / "region.i16")
    full_delta_cm.tofile(ter_dir / "ironmine-terrain-delta.i16")

    # Safety assertions: ZERO drift on all other landmarks & Y=252 seam!
    wh_d = int(np.abs(full_delta_cm[-62 - SOUTH:-26 - SOUTH, 134 - WEST:170 - WEST]).max())
    lm_d = int(np.abs(full_delta_cm[48 - SOUTH:76 - SOUTH, 136 - WEST:172 - WEST]).max())
    vil_d = int(np.abs(full_delta_cm[321 - SOUTH:466 - SOUTH, 25 - WEST:143 - WEST]).max())
    qry_d = int(np.abs(full_delta_cm[230 - SOUTH:350 - SOUTH, -530 - WEST:-440 - WEST]).max())
    obs_d = int(np.abs(full_delta_cm[355 - SOUTH:415 - SOUTH, -205 - WEST:-140 - WEST]).max())
    y252_d = int(np.abs(full_delta_cm[252 - SOUTH, :]).max())
    print(f"[IM-R2-SAFETY] Max delta_cm: WH={wh_d} LM={lm_d} Vil={vil_d} Qry={qry_d} Obs={obs_d} Y252={y252_d}", flush=True)
    if any(v > 0 for v in (wh_d, lm_d, vil_d, qry_d, obs_d, y252_d)):
        raise RuntimeError(f"Regression detected! WH={wh_d} LM={lm_d} V={vil_d} Q={qry_d} O={obs_d} Y252={y252_d}")

    # Extract 505x505 additive Landscape Edit Layer delta for [-252..+252, -252..+252]
    ls_delta_i16 = full_delta_cm[68:573, 372:877].copy()
    ls_delta_i16.tofile(ter_dir / "ironmine-landscape-delta.i16")
    ref_p = ter_dir / "reference.f32"
    if ref_p.is_file():
        ref_arr = np.fromfile(ref_p, "<f4").copy()
        ref_arr[:505 * 505] += ls_delta_i16.ravel().astype(np.float32)
        ref_arr.tofile(ref_p)

    # -------------------------------------------------------------------------
    # 3B. EXPORT AUTHORITATIVE 16-BIT METRIC HEIGHTMAP (H_IronMine_R2.png, 512x512, 0.125 m/px)
    #     & HIGH-RES 1024x1024 GROUND ZONE MASK (T_IM_GroundZoneMask.png, 0.0625 m/px)!
    # -------------------------------------------------------------------------
    hm_x0 = IM_CENTER[0] - HM_SPAN_M * 0.5   # +6.0 m
    hm_y0 = IM_CENTER[1] - HM_SPAN_M * 0.5   # -71.0 m

    # Sample the authoritative 1 m Landscape surface smoothly onto 512x512 so WorkGround mesh matches
    # Landscape collision to <= 1.5 cm everywhere while preserving crisp 12.5 cm pit wall definition!
    hy_idx, hx_idx = np.indices((HM_RES, HM_RES), dtype=np.float64)
    hm_wx = hm_x0 + (hx_idx + 0.5) * (HM_SPAN_M / HM_RES)
    hm_wy = hm_y0 + (hy_idx + 0.5) * (HM_SPAN_M / HM_RES)
    hm_z_m = map_coordinates(z_new_m, [hm_wy - SOUTH, hm_wx - WEST], order=1, mode="nearest")
    # Save 16-bit PNG in millimetres with 32768 = 0.000 m (standard ue5-landscape-authoring R21/R32 convention!)
    hm_mm_u16 = np.rint(hm_z_m * 1000.0 + 32768.0).clip(0, 65535).astype(np.uint16)
    Image.fromarray(hm_mm_u16, mode="I;16").save(ter_dir / "H_IronMine_R2.png")

    hm_meta = {
        "origin_m": [hm_x0, hm_y0],
        "span_m": HM_SPAN_M,
        "resolution": HM_RES,
        "texel_m": HM_SPAN_M / HM_RES,
        "z_unit": "mm",
        "z_zero_u16": 32768,
        "z_min_m": round(float(hm_z_m.min()), 3),
        "z_max_m": round(float(hm_z_m.max()), 3),
        "datum_m": IM_DATUM_M,
        "pit_centers_local_m": {
            "M01_MainPitFloor": [-7.2, 3.2, -1.60],
            "M03_MainPitWestBench": [-4.2, -4.8, -1.30],
            "M02_NWProspectTrench": [9.8, -13.8, -1.05],
            "M04_NECliffToeCut": [8.8, 13.2, -0.95],
        },
    }
    (ter_dir / "ironmine-r2-heightmap.json").write_text(json.dumps(hm_meta, indent=2) + "\n", encoding="utf-8")
    print(f"[IM-R2-HM] Exported 16-bit H_IronMine_R2.png ({HM_RES}x{HM_RES}, Z=[{hm_z_m.min():.2f}..{hm_z_m.max():.2f}] m)", flush=True)

    # High-res 1024x1024 T_IM_GroundZoneMask.png (6.25 cm/px over 64x64 m)
    my_idx, mx_idx = np.indices((MASK_RES, MASK_RES), dtype=np.float64)
    m_wx = hm_x0 + (mx_idx + 0.5) * (HM_SPAN_M / MASK_RES)
    m_wy = hm_y0 + (my_idx + 0.5) * (HM_SPAN_M / MASK_RES)
    m_lx = m_wx - IM_CENTER[0]
    m_ly = m_wy - IM_CENTER[1]
    m_n_mac = fbm_field(rng, m_wx, m_wy, [(8.5, 0.58), (3.8, 0.42)])
    m_n_mic = fbm_field(rng, m_wx, m_wy, [(2.6, 0.60), (1.1, 0.40)])
    _, m_masks = eval_open_pit_relief(m_wx, m_wy, m_n_mac, m_n_mic)

    # Compute exact slope & concavity on the 1024x1024 grid from z_new_m!
    m_z = map_coordinates(z_new_m, [m_wy - SOUTH, m_wx - WEST], order=1, mode="nearest")
    m_z_sm = gaussian_filter(m_z, sigma=3.0)
    m_gy, m_gx = np.gradient(m_z_sm, HM_SPAN_M / MASK_RES)
    m_slope_deg = np.degrees(np.arctan(np.hypot(m_gx, m_gy)))

    # R = Compound Ground Alpha / Coverage with multi-octave jagged encroachment (ZERO straight boundary lines!)
    m_ysdf_jag = im_yard_sdf_jagged(m_wx, m_wy)
    d_gate_apron, _ = seg_dist_and_t(m_lx, m_ly, -2.5, 16.0, -7.5, 25.0)
    w_gate_apron = 1.0 - smooth(2.6, 5.2 + 1.1 * m_n_mac + 0.55 * m_n_mic, d_gate_apron)
    ch_R = np.maximum(1.0 - smooth(-1.2 + 0.85 * m_n_mic, 2.8 + 1.55 * m_n_mac + 0.75 * m_n_mic, m_ysdf_jag), w_gate_apron * 0.92)
    ch_R *= smooth(-70.0, -65.0, m_wy) * smooth(7.5, 12.0, m_wx) * smooth(68.5, 63.0, m_wx)

    # G = Exposed Fractured Ironstone Bedrock (steep pit cut-banks > 16 deg + pit floors + cliff toes!)
    cutbank_rock = smooth(14.0, 26.0, m_slope_deg + 2.5 * m_n_mic) * (1.0 - 0.72 * m_masks["ramps"])
    pit_floor_rock = m_masks["in_pit"] * np.clip(0.62 + 0.34 * m_n_mic, 0.25, 0.96) * (1.0 - 0.78 * m_masks["ramps"])
    north_cliff_toe = smooth(13.5, 19.0, m_lx + 1.5 * m_n_mac) * (1.0 - smooth(18.0, 23.0, np.abs(m_ly + 1.0)))
    ch_G = np.clip(np.maximum.reduce([cutbank_rock, pit_floor_rock, north_cliff_toe * 0.85]), 0.0, 1.0)

    # B = Coal-Slag / Smelter Ash / Rail Ballast / Crusher Apron / Wheel Ruts!
    d_furn = np.hypot(m_lx + 11.8, m_ly + 9.8)
    d_crush = np.hypot(m_lx - 1.8, m_ly + 13.8)
    w_furn_slag = (1.0 - smooth(2.8, 8.8 + 1.8 * m_n_mac, d_furn)) * np.clip(0.85 + 0.25 * m_n_mic, 0.4, 1.0)
    w_crush_slag = (1.0 - smooth(2.2, 6.2 + 1.4 * m_n_mac, d_crush)) * 0.65
    w_rail_bal = (1.0 - smooth(0.85, 2.05 + 0.4 * m_n_mic, m_masks["rail_dist"])) * 0.78
    w_ramps_soil = m_masks["ramps"] * np.clip(0.32 + 0.20 * m_n_mic, 0.10, 0.52)
    ch_B = np.clip(np.maximum.reduce([w_furn_slag, w_crush_slag, w_rail_bal, m_masks["yard_ruts"] * 0.62, w_ramps_soil]), 0.0, 1.0)

    # A = Sump Moisture / Deep Pit Dampness & Rut Puddle Factor (concentrated inside recessed pit sump & floor!)
    ch_A = np.clip(
        m_masks["sump"] * 0.92
        + m_masks["pit_a_deep"] * np.clip(0.32 + 0.25 * (-m_n_mac), 0.0, 0.52)
        + m_masks["pit_b"] * 0.28
        + m_masks["yard_ruts"] * 0.24,
        0.0, 1.0,
    )

    zone_rgba = np.stack([ch_R, ch_G, ch_B, ch_A], axis=2)
    Image.fromarray(np.rint(zone_rgba * 255.0).clip(0, 255).astype("u1"), mode="RGBA").save(ter_dir / "T_IM_GroundZoneMask.png")
    print(f"[IM-R2-MASK] Saved 1024x1024 T_IM_GroundZoneMask.png (R>0.5={(ch_R>0.5).mean():.3f}, G>0.4={(ch_G>0.4).mean():.3f}, B>0.3={(ch_B>0.3).mean():.3f})", flush=True)

    # -------------------------------------------------------------------------
    # 4. UPDATE T_CliffField.png & cliff-mask.u8 FOR STEEP PIT WALLS & NORTH ESCARPMENT!
    #    Matches prepare_quarry_perimeter_r3.py standard so exposed cut-banks render crisp rock!
    # -------------------------------------------------------------------------
    z_sm_all = gaussian_filter(z_new_m, sigma=0.95)
    gy_c, gx_c = np.gradient(z_sm_all)
    slope_all_deg = np.degrees(np.arctan(np.hypot(gx_c, gy_c)))
    slp_roi = slope_all_deg[iy0:iy1, ix0:ix1]

    # Expose rock on steep cut-banks inside Iron Mine pit walls (>16 deg) & North escarpment (>22 deg)!
    in_im_cliff_roi = (ysdf < 14.0) & (yy_s > -68.0) & (dist_r > 3.2)
    pit_wall_rock = (
        smooth(15.5, 25.0, slp_roi + 1.8 * n_pit_mac)
        * (1.0 - 0.88 * pit_masks_s["ramps"])
        * np.where(ysdf < 2.0, 1.0, 0.0)
    )
    esc_wall_rock = (
        smooth(21.0, 33.0, slp_roi + 2.2 * n_pit_mac)
        * np.where(in_im_cliff_roi, 1.0, 0.0)
    )
    bank_rock_roi = np.maximum(pit_wall_rock, esc_wall_rock) * roi_prot
    bank_rock_roi = gaussian_filter(bank_rock_roi, sigma=0.65).clip(0.0, 1.0)

    cliff_new = cliff_orig.copy()
    old_cl_roi = cliff_orig[iy0:iy1, ix0:ix1].astype(np.float64) / 255.0
    merged_cl = np.maximum(old_cl_roi, bank_rock_roi)
    cliff_new[iy0:iy1, ix0:ix1] = np.rint(merged_cl * 255.0).clip(0, 255).astype("u1")
    cliff_new.tofile(ter_dir / "cliff-mask.u8")

    cf_new = cf_orig.copy()
    cl_1024 = 0.25 * (
        cliff_new[:-1, :-1].astype(np.float32) + cliff_new[1:, :-1].astype(np.float32)
        + cliff_new[:-1, 1:].astype(np.float32) + cliff_new[1:, 1:].astype(np.float32)
    )
    inv_len = 1.0 / np.sqrt(gx_c * gx_c + gy_c * gy_c + 1.0)
    nx_c = (-gx_c * inv_len)[:-1, :-1]
    ny_c = (-gy_c * inv_len)[:-1, :-1]
    cf_y0, cf_y1 = iy0, min(1024, iy1)
    cf_x0, cf_x1 = ix0, min(1024, ix1)
    cf_new[cf_y0:cf_y1, cf_x0:cf_x1, 0] = np.rint(cl_1024[cf_y0:cf_y1, cf_x0:cf_x1]).clip(0, 255).astype("u1")
    cf_new[cf_y0:cf_y1, cf_x0:cf_x1, 1] = np.rint((nx_c[cf_y0:cf_y1, cf_x0:cf_x1] * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1")
    cf_new[cf_y0:cf_y1, cf_x0:cf_x1, 2] = np.rint((ny_c[cf_y0:cf_y1, cf_x0:cf_x1] * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1")
    Image.fromarray(cf_new).save(ter_dir / "T_CliffField.png")
    print(f"[IM-R2-CLIFF] Exposed Iron Mine cut-bank cliff pixels (>64): {int((cliff_orig[iy0:iy1,ix0:ix1]>64).sum())} -> {int((cliff_new[iy0:iy1,ix0:ix1]>64).sum())}", flush=True)

    # -------------------------------------------------------------------------
    # 5. PAINT C_LayerInfo WITH JAGGED ASYMMETRIC ROAD & YARD ENCROACHMENT (ZERO STRAIGHT LINES!)
    # -------------------------------------------------------------------------
    n_edge_l_s = warped_noise(rng, xx_s, yy_s, 9.0, 2.2, ((13.0, 0.45), (5.2, 0.35), (1.9, 0.20)))
    n_edge_r_s = warped_noise(rng, xx_s + 31.7, yy_s - 19.3, 9.5, 2.3, ((12.0, 0.45), (4.8, 0.35), (1.8, 0.20)))
    edge_n_s = np.where(lat_r >= 0.0, n_edge_l_s, n_edge_r_s)
    road_w_s = 2.65 + 0.62 * edge_n_s
    w_road_paint = (
        (1.0 - smooth(road_w_s - 0.55, road_w_s + 1.45 + 0.45 * n_pit_mic, dist_r))
        * smooth(0.0, 1.5, s_r + 2.5) * smooth(0.0, 2.5, r_total_len - s_r + 2.5)
    )
    w_yard_paint = (1.0 - smooth(-1.1 + 0.8 * n_pit_mic, 2.9 + 1.5 * n_bank, ysdf_jag)) * smooth(-70.0, -64.5, yy_s)
    w_dirt_s = np.clip(np.maximum(w_road_paint, w_yard_paint), 0.0, 1.0)

    full_dirt_u8 = np.zeros((SIDE, SIDE), dtype="u1")
    full_dirt_u8[iy0:iy1, ix0:ix1] = np.rint(w_dirt_s * 255.0).clip(0, 255).astype("u1")
    paint[:, :, 0] = np.maximum(paint[:, :, 0], full_dirt_u8)
    paint.tofile(ter_dir / "paint.rg8")

    ls_paint_u8 = full_dirt_u8[68:573, 372:877].copy()
    ls_paint_u8.tofile(ter_dir / "ironmine-landscape-paint.u8")

    study_dirt_p = ter_dir / "Grass/study_dirt_2m.u8"
    if study_dirt_p.is_file():
        sd = np.fromfile(study_dirt_p, "u1").reshape(253, 253).copy()
        sd_new = maximum_filter(ls_paint_u8, size=3)[::2, ::2]
        np.maximum(sd, sd_new).tofile(study_dirt_p)

    # 6. Organic probabilistic grass encroachment along jagged yard rim & undulating mud-road shoulders!
    #    Strictly clear active pits, ramps, structures, rails & wheel tracks, while letting grass blades
    #    and tufts finger naturally across the outer transition zone (ZERO straight grass cutoff!).
    clear_full = np.zeros((SIDE, SIDE), dtype=np.float32)
    yard_core_clear = 1.0 - smooth(-1.2 + 0.85 * n_pit_mic, 3.2 + 1.35 * n_bank, ysdf_jag)
    road_core_clear = (1.0 - smooth(road_w_s - 0.75, road_w_s + 1.15 + 0.40 * n_pit_mic, dist_r)) * smooth(0.0, 1.5, s_r + 2.5) * smooth(0.0, 2.5, r_total_len - s_r + 2.5)
    clear_full[iy0:iy1, ix0:ix1] = np.clip(np.maximum.reduce([road_core_clear, yard_core_clear, bank_rock_roi]), 0.0, 1.0)

    ng_path = ter_dir / "Grass/near_grass.u8"
    near_removed = 0
    if ng_path.is_file():
        ng = np.fromfile(ng_path, "u1").reshape(TILES, TILES, ROWS, COLS).copy()
        jj, ii = np.indices((ROWS, COLS), dtype="u4")
        for tj in range(TILES):
            for ti in range(TILES):
                if clear_full[tj * 16:(tj + 1) * 16 + 1, ti * 16:(ti + 1) * 16 + 1].max() < 0.08:
                    continue
                ids = ((tj * TILES + ti) * ROWS + jj) * COLS + ii
                h = site_hash(ids)
                gx_p = WEST + CELL * (ti + (ii + 0.25 + 0.5 * (jj % 2) + ((h & 255) / 255.0 - 0.5) * 0.20) / COLS)
                gy_p = SOUTH + CELL * (tj + (jj + 0.5 + (((h >> 8) & 255) / 255.0 - 0.5) * 0.20) / ROWS)
                clr_v = grid_at(clear_full, gx_p, gy_p)
                # Deterministic stochastic threshold so grass feathers naturally across the jagged rim!
                u_rand = ((h >> 16) & 255).astype(np.float32) / 255.0
                rem = (ng[tj, ti] != 0) & ((clr_v > 0.82) | ((clr_v > 0.14) & (u_rand < smooth(0.14, 0.82, clr_v))))
                near_removed += int(rem.sum())
                ng[tj, ti][rem] = 0
        ng.tofile(ng_path)

    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    clear_1024 = 0.25 * (clear_full[:-1, :-1] + clear_full[1:, :-1] + clear_full[:-1, 1:] + clear_full[1:, 1:])
    cm_im[:, :, 0] *= (1.0 - smooth(0.10, 0.72, clear_1024))
    Image.fromarray(np.rint(cm_im * 255.0).clip(0, 255).astype("u1")).save(ter_dir / "T_ContinuousMeadowField.png")

    fine = np.fromfile(ter_dir / "meadow-fine.f32", "<f4").reshape(-1, 8).copy()
    fpx, fpy = fine[:, 0] * 0.01, fine[:, 1] * 0.01
    fine_clr = grid_at(clear_full, fpx, fpy)
    rng_mf = np.random.default_rng(SEED + 31)
    keep_fine = (fine_clr < 0.12) | ((fine_clr < 0.78) & (rng_mf.random(len(fpx)) > smooth(0.12, 0.78, fine_clr)))
    fine_kept = fine[keep_fine]
    in_roi_f = (
        (fine_kept[:, 0] >= x0_roi * 100.0) & (fine_kept[:, 0] <= x1_roi * 100.0)
        & (fine_kept[:, 1] >= y0_roi * 100.0) & (fine_kept[:, 1] <= y1_roi * 100.0)
    )
    if np.any(in_roi_f):
        fine_kept[in_roi_f, 2] = grid_at(z_new_m, fine_kept[in_roi_f, 0] * 0.01, fine_kept[in_roi_f, 1] * 0.01) * 100.0
    fine_kept.tofile(ter_dir / "meadow-fine.f32")
    print(f"[IM-R3-GRASS] Jagged probabilistic encroachment: near_grass removed={near_removed}, meadow-fine {len(fine)}->{len(fine_kept)}", flush=True)

    # -------------------------------------------------------------------------
    # 7. APPROVED R48/R49 MUD-ROAD SURFACE ON 221 m VALLEY ROAD + JAGGED GRAVEL YARD!
    #    Matches prepare_road_relief_r48.py & prepare_road_mix_r48.py 1:1:
    #      - 221 m valley road: rich dark organic forest mud, twin wheel ruts + secondary wagon weave,
    #        raised center grassy crown, 6-8 shallow puddles (moist=0.96), wooded root shoulders,
    #        asymmetric undulating non-linear edges & 8-tile topology-driven leaf/bark/needle drifts!
    #      - Iron Mine yard fallback: polka-dot-free crushed stone gravel with jagged organic perimeter.
    # -------------------------------------------------------------------------
    wear_im = np.asarray(Image.open(rm_dir / "T_RoadWearField.png").convert("RGBA")).copy()
    mix_im = np.asarray(Image.open(rm_dir / "T_RoadMixField.png").convert("RGBA")).copy()
    trk_im = np.asarray(Image.open(rm_dir / "T_TrackFrames.png").convert("RGBA")).copy()
    leaf_im = np.asarray(Image.open(leaves_dir / "T_ShoulderLeafField.png").convert("L")).copy()

    # A) T_RoadWearField
    wh, ww = wear_im.shape[:2]
    dx_w, dy_w = FIELD_SIZE[0] / ww, FIELD_SIZE[1] / wh
    wx0 = max(0, int(math.floor((x0_roi - FIELD_ORIGIN[0]) / dx_w)))
    wx1 = min(ww, int(math.ceil((x1_roi - FIELD_ORIGIN[0]) / dx_w)))
    wy0 = max(0, int(math.floor((max(FIELD_ORIGIN[1], y0_roi) - FIELD_ORIGIN[1]) / dy_w)))
    wy1 = min(wh, int(math.ceil((y1_roi - FIELD_ORIGIN[1]) / dy_w)))
    gy_w, gx_w = np.indices((wy1 - wy0, wx1 - wx0), dtype=np.float32)
    px_w = FIELD_ORIGIN[0] + (gx_w + wx0 + 0.5) * dx_w
    py_w = FIELD_ORIGIN[1] + (gy_w + wy0 + 0.5) * dy_w
    dw, latw, sw, _, _, _, _ = road_coords(r_pts, r_sta, r_tang, r_curv, px_w, py_w)
    w_rad = 2.55 + 0.52 * np.sin(sw * 0.14 + np.sign(latw) * 1.1) + 0.25 * np.sin(0.37 * px_w + 0.21 * py_w)
    w_cap = smooth(0.0, 1.5, sw + 2.0) * smooth(0.0, 2.0, r_total_len - sw + 2.5)
    wv_road = (1.0 - smooth(w_rad - 0.55, w_rad + 1.55, dw)) * w_cap
    wv_yard = (1.0 - smooth(-1.1, 3.2, im_yard_sdf_jagged(px_w, py_w))) * smooth(-70.0, -64.0, py_w)
    wv = np.maximum(wv_road, wv_yard)
    im_app_w = smooth(r_total_len - 45.0, r_total_len - 5.0, sw)
    wg = np.maximum(wv_road * (0.36 + 0.42 * im_app_w), wv_yard * 0.94)
    macro_w = np.clip(0.48 + 0.16 * np.sin(px_w * 0.113 + py_w * 0.074), 0.26, 0.72)
    swear = wear_im[wy0:wy1, wx0:wx1]
    swear[:, :, 0] = np.maximum(swear[:, :, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
    swear[:, :, 1] = np.maximum(swear[:, :, 1], np.rint(wg * 255.0).clip(0, 255).astype("u1"))
    swear[:, :, 3] = np.where(wv > 0.03, np.rint(macro_w * 255.0).clip(0, 255).astype("u1"), swear[:, :, 3])
    wear_im[wy0:wy1, wx0:wx1] = swear
    Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

    # B) T_RoadMixField, T_TrackFrames, T_ShoulderLeafField (EXACT R48 MUD-ROAD FORMULA!)
    fh, fw = mix_im.shape[:2]
    dx_f, dy_f = FIELD_SIZE[0] / fw, FIELD_SIZE[1] / fh
    fx0 = max(0, int(math.floor((x0_roi - FIELD_ORIGIN[0]) / dx_f)))
    fx1 = min(fw, int(math.ceil((x1_roi - FIELD_ORIGIN[0]) / dx_f)))
    fy0 = max(0, int(math.floor((max(FIELD_ORIGIN[1], y0_roi) - FIELD_ORIGIN[1]) / dy_f)))
    fy1 = min(fh, int(math.ceil((y1_roi - FIELD_ORIGIN[1]) / dy_f)))
    gy_f, gx_f = np.indices((fy1 - fy0, fx1 - fx0), dtype=np.float32)
    fx = FIELD_ORIGIN[0] + (gx_f + fx0 + 0.5) * dx_f
    fy = FIELD_ORIGIN[1] + (gy_f + fy0 + 0.5) * dy_f

    gy_n, gx_n = np.gradient(gaussian_filter(z_new_m, 1.2))
    gx_f_sl = grid_at(gx_n, fx, fy)
    gy_f_sl = grid_at(gy_n, fx, fy)
    slope_f = np.hypot(gx_f_sl, gy_f_sl)
    cliff_f = grid_at(cliff_new.astype(np.float32) / 255.0, fx, fy)
    lap_z = gaussian_filter(z_new_m, 2.2) - gaussian_filter(z_new_m, 0.8)
    concav_f = np.clip(grid_at(lap_z, fx, fy) * 8.0, 0.0, 1.0)

    nf_m = warped_noise(rng, fx, fy, 18.0, 4.0, ((26.0, 0.52), (11.0, 0.32), (4.5, 0.16)))
    nf_el = warped_noise(rng, fx, fy, 9.0, 2.2, ((13.0, 0.45), (5.2, 0.35), (1.9, 0.20)))
    nf_er = warped_noise(rng, fx + 31.7, fy - 19.3, 9.5, 2.3, ((12.0, 0.45), (4.8, 0.35), (1.8, 0.20)))
    nf_r = warped_noise(rng, fx, fy, 7.5, 1.8, ((16.0, 0.42), (6.0, 0.36), (2.1, 0.22)))
    nf_wv = fbm_field(rng, fx, fy, [(20.0, 0.62), (8.0, 0.38)])
    nf_d = fbm_field(rng, fx, fy, [(3.2, 0.55), (1.2, 0.45)])

    df, latf, sf, txf, tyf, kcurv_f, _ = road_coords(r_pts, r_sta, r_tang, r_curv, fx, fy)
    cap_f = smooth(0.0, 1.8, sf + 2.5) * smooth(0.0, 2.2, r_total_len - sf + 3.0)
    im_app_f = smooth(r_total_len - 42.0, r_total_len - 6.0, sf)
    edge_n = np.where(latf >= 0.0, nf_el, nf_er)
    # Asymmetric undulating non-linear mud-road width matching R48
    rw_f = 2.95 + 0.62 * edge_n + 0.30 * im_app_f
    band_road = (1.0 - smooth(rw_f - 0.35, rw_f + 1.85 + 0.52 * nf_d, df)) * cap_f

    # Twin continuous mud wheel ruts + secondary wagon track + organic wear breaks (exact R48 formula!)
    lat_sh_f = latf - 0.24 * nf_wv
    g_half_f = 0.76 + 0.04 * im_app_f + 0.04 * nf_m
    rut_w_f = 0.34 + 0.05 * im_app_f + 0.04 * np.abs(nf_d)
    rl_f = np.exp(-((lat_sh_f - g_half_f) / rut_w_f) ** 2)
    rr_f = np.exp(-((lat_sh_f + g_half_f) / rut_w_f) ** 2)
    r_sec_f = 0.45 * np.exp(-((lat_sh_f - 0.32 - 0.18 * nf_el) / 0.30) ** 2) * smooth(0.25, 0.95, nf_r)
    trk_pres = np.clip(0.76 + 0.30 * nf_r + 0.14 * im_app_f - 0.22 * smooth(0.14, 0.28, slope_f), 0.20, 1.0)
    rut_f = np.clip(np.maximum.reduce([rl_f, rr_f, r_sec_f]) * trk_pres * cap_f, 0.0, 1.0)

    # Raised center grassy crown between twin mud wheel ruts (drives Zone 1 mud-road PCG!)
    crown_f = np.exp(-(lat_sh_f / 0.42) ** 2) * np.clip(0.86 - 0.62 * r_sec_f - 0.48 * im_app_f + 0.34 * nf_el, 0.0, 1.0) * cap_f

    # Approved R48 mud-vs-gravel mix: rich dark forest mud along valley, shifting to heavier gravel near Iron Mine gate!
    edge_grav = smooth(0.95, 2.85, np.abs(lat_sh_f)) * (1.0 - smooth(3.4, 5.2, df))
    slope_wash = smooth(0.07, 0.22, slope_f) * (1.0 - smooth(2.5, 4.5, df))
    grav_road = band_road * np.clip(
        0.22 + 0.22 * edge_grav + 0.24 * slope_wash + 0.44 * im_app_f
        + 0.16 * nf_m + 0.14 * nf_d - 0.18 * rut_f * (1.0 - im_app_f),
        0.06, 0.90,
    )
    # Wooded root-laced humus shoulders (exact R48 band!)
    shld_ring = smooth(1.35, 2.65, df + 0.38 * edge_n) * (1.0 - smooth(4.0, 6.2, df - 0.38 * edge_n))
    roots_road = shld_ring * cap_f * (1.0 - 0.72 * im_app_f) * (1.0 - 0.65 * cliff_f) * np.clip(0.68 + 0.30 * nf_er, 0.18, 1.0)

    # Uphill cut-bank toe + moisture/muddy ruts + shallow standing puddles (specular glint!)
    x_sl = -tyf * gx_f_sl + txf * gy_f_sl
    uphill_m = smooth(0.08, 0.26, np.abs(x_sl)) * smooth(0.0, 0.6, latf * np.sign(x_sl))
    cut_toe = uphill_m * smooth(1.6, 3.0, df) * (1.0 - smooth(4.8, 8.2, df)) * cap_f
    cut_toe = np.maximum(cut_toe, cliff_f * smooth(1.8, 3.2, df) * (1.0 - smooth(5.5, 9.5, df)) * cap_f)

    rill_f = smooth(0.09, 0.24, slope_f) * smooth(0.25, 0.85, nf_d) * (1.0 - smooth(1.8, 3.6, df)) * 0.42
    rut_damp = rut_f * np.clip(0.36 + 0.34 * concav_f + 0.26 * nf_m - 0.28 * im_app_f, 0.0, 0.85)
    puddle_f = np.zeros_like(fx)
    for p in puddle_sites:
        cs_p, sn_p = math.cos(p["angle"]), math.sin(p["angle"])
        dx_p, dy_p = fx - p["x"], fy - p["y"]
        u_p = (dx_p * cs_p + dy_p * sn_p) / (p["rx"] * 0.88)
        v_p = (-dx_p * sn_p + dy_p * cs_p) / (p["ry"] * 0.88)
        r_p = np.sqrt(u_p * u_p + v_p * v_p) + 0.18 * nf_d
        puddle_f = np.maximum(puddle_f, 1.0 - smooth(0.45, 1.05, r_p))
    moist_road = np.clip(np.maximum.reduce([rut_damp, rill_f, 0.96 * puddle_f]) * cap_f, 0.0, 1.0)

    # Pure uniform crushed-stone gravel on Iron Mine yard fallback with JAGGED organic boundary!
    ysdf_f = im_yard_sdf_jagged(fx, fy)
    sy_prot = smooth(-70.0, -64.0, fy)
    yard_band = (1.0 - smooth(-1.1 + 0.6 * nf_d, 3.2 + 1.2 * nf_el, ysdf_f)) * sy_prot
    yard_grav = (1.0 - smooth(-2.2, 3.0, ysdf_f)) * 0.98 * sy_prot
    yard_roots = np.zeros_like(yard_band)
    yard_moist = np.zeros_like(yard_band)

    band_tot = np.maximum(band_road, yard_band)
    grav_tot = np.maximum(grav_road, yard_grav)
    roots_tot = np.maximum(roots_road * (1.0 - yard_band), yard_roots)
    moist_tot = np.maximum(moist_road * (1.0 - yard_band), yard_moist)

    smix = mix_im[fy0:fy1, fx0:fx1]
    smix[:, :, 0] = np.maximum(smix[:, :, 0], np.rint(band_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 1] = np.maximum(smix[:, :, 1], np.rint(grav_tot * 255.0).clip(0, 255).astype("u1"))
    smix[:, :, 2] = np.where(yard_band > 0.3, 0, np.maximum(smix[:, :, 2], np.rint(roots_tot * 255.0).clip(0, 255).astype("u1")))
    macro_a = np.clip(0.50 + 0.28 * nf_m, 0.12, 0.88)
    smix[:, :, 3] = np.where(band_tot > 0.05, np.rint(macro_a * 255.0).clip(0, 255).astype("u1"), smix[:, :, 3])
    mix_im[fy0:fy1, fx0:fx1] = smix

    strk = trk_im[fy0:fy1, fx0:fx1]
    upd_c = band_road > 0.05
    strk[:, :, 0] = np.maximum(strk[:, :, 0], np.rint(rut_f * 255.0).clip(0, 255).astype("u1"))
    strk[:, :, 1] = np.where(upd_c, np.rint((txf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 1])
    strk[:, :, 2] = np.where(upd_c, np.rint((tyf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 2])
    strk[:, :, 3] = np.where(yard_band > 0.3, 0, np.maximum(strk[:, :, 3], np.rint(moist_tot * 255.0).clip(0, 255).astype("u1")))
    trk_im[fy0:fy1, fx0:fx1] = strk

    # Topology-driven 8-tile debris/leaf drifts matching prepare_road_mix_r48.py 1:1!
    drift_n = warped_noise(rng, fx, fy, 6.5, 1.8, ((9.5, 0.45), (3.8, 0.35), (1.4, 0.20)))
    gust_n = warped_noise(rng, fx + 53.1, fy - 27.4, 4.0, 1.1, ((5.0, 0.55), (1.8, 0.45)))
    shld_lit = roots_tot * np.clip(0.55 + 0.42 * drift_n, 0.0, 1.0)
    toe_lit = cut_toe * np.clip(0.75 + 0.30 * drift_n, 0.0, 1.0) * (1.0 - yard_band)
    rut_trap = rut_f * smooth(0.35, 1.15, gust_n) * (1.0 - smooth(0.55, 0.85, grav_road)) * 0.45 * (1.0 - yard_band)
    wet_rim = smooth(0.22, 0.58, moist_road) * (1.0 - smooth(0.72, 0.92, moist_road)) * 0.55 * (1.0 - yard_band)
    leaf_tot = np.clip(np.maximum.reduce([shld_lit * 0.95, toe_lit * 0.98, rut_trap, wet_rim]) * (1.0 - 0.52 * smooth(0.58, 0.88, grav_road)), 0.0, 1.0)
    leaf_im[fy0:fy1, fx0:fx1] = np.where(yard_band > 0.3, 0, np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(leaf_tot * 255.0).clip(0, 255).astype("u1")))

    Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(leaf_im).save(leaves_dir / "T_ShoulderLeafField.png")
    print("[IM-R3-ROADMIX] Painted approved R48 mud-road (ruts/puddles/roots/8-tile leaves) + jagged gravel yard", flush=True)

    # Helper to sample exact 0.3125 m mud-road topology fields (crown / rut / moisture) for 5-zone PCG!
    def sample_field_f(arr_2d, xm, ym):
        fi = (xm - FIELD_ORIGIN[0]) / dx_f - fx0 - 0.5
        fj = (ym - FIELD_ORIGIN[1]) / dy_f - fy0 - 0.5
        if not (0.0 <= fi < arr_2d.shape[1] - 1 and 0.0 <= fj < arr_2d.shape[0] - 1):
            return 0.0
        return float(map_coordinates(arr_2d, [[fj], [fi]], order=1, mode="nearest")[0])

    # 8. Prune HillsLandscape/planting.bin & harvest-trees.f32 using JAGGED organic boundary!
    r_tree = cKDTree(r_pts)
    h_rec = np.fromfile(hills_dir / "planting.bin", dtype=POINT)
    hx_m = h_rec["x"] * 0.01
    hy_m = h_rec["y"] * 0.01
    hsdf_j = im_yard_sdf_jagged(hx_m, hy_m)
    hd_rd = r_tree.query(np.column_stack((hx_m, hy_m)))[0]
    is_canopy = np.isin(h_rec["slot"], [0, 1])
    prune_h = (hsdf_j <= 2.2) | (hd_rd <= 3.1) | (is_canopy & (hsdf_j <= 6.2)) | (is_canopy & (hd_rd <= 4.3))
    h_kept = h_rec[~prune_h]
    h_kept.tofile(hills_dir / "planting.bin")

    ht_path = hills_dir / "harvest-trees.f32"
    ht_pruned = 0
    ht_kept_xy = np.zeros((0, 2), dtype=np.float32)
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        hscale = 100.0 if float(np.abs(ht[:, 0]).max()) > 2000.0 else 1.0
        tx_m, ty_m = ht[:, 0] / hscale, ht[:, 1] / hscale
        tsdf = im_yard_sdf_jagged(tx_m, ty_m)
        td_rd = r_tree.query(np.column_stack((tx_m, ty_m)))[0]
        keep_ht = (tsdf > 5.5) & (td_rd > 4.2)
        ht_pruned = int((~keep_ht).sum())
        ht_kept = ht[keep_ht]
        ht_kept.astype("<f4").tofile(ht_path)
        ht_kept_xy = np.column_stack((tx_m[keep_ht], ty_m[keep_ht])).astype(np.float32)
    print(f"[IM-R3-HILLS] Pruned Hills={int(prune_h.sum())}, HarvestTrees={ht_pruned}", flush=True)

    # 9. FULL APPROVED R48/R49 5-ZONE MUD-ROAD PCG + IRON MINE RIM ORGANIC ENCROACHMENT PCG!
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

    # Build full obstacle spatial index (study trees + harvest trees + HillsLandscape standing trees -> ZERO trunk clips!)
    obs_list = []
    for fn in ("study_trees.f32", "study_obstacles.f32", "study_pond_props.f32"):
        fp = ter_dir / "Grass" / fn
        if fp.is_file():
            arr = np.fromfile(fp, "<f4").reshape(-1, 3)
            keep_o = (r_tree.query(arr[:, :2])[0] > 3.2) & (im_yard_sdf_jagged(arr[:, 0], arr[:, 1]) > 3.5)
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

    def gz_cm(xm: float, ym: float) -> float:
        return float(grid_at(z_new_m, np.array([xm]), np.array([ym]))[0]) * 100.0

    def grade_at(xm: float, ym: float) -> float:
        return float(grid_at(grade, np.array([xm]), np.array([ym]))[0])

    def corner_spread_cm(xm: float, ym: float, yaw_deg: float, hx_m: float, hy_m: float) -> float:
        rad = math.radians(yaw_deg)
        c, s = math.cos(rad), math.sin(rad)
        zs = [gz_cm(xm, ym)]
        for lx_c, ly_c in ((-hx_m, -hy_m), (hx_m, -hy_m), (hx_m, hy_m), (-hx_m, hy_m)):
            zs.append(gz_cm(xm + c * lx_c - s * ly_c, ym + s * lx_c + c * ly_c))
        return max(zs) - min(zs)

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

    lantern_sites = []
    for li, ls_m in enumerate((16.0, 48.0, 82.0, 116.0, 150.0, 184.0, 210.0)):
        if ls_m >= r_total_len - 10.0:
            continue
        p_l, _, lf_l, yaw_l = road_at(ls_m)
        side_l = 1.0 if (li % 2 == 0) else -1.0
        for off_try in (3.25, 3.65, 3.05):
            pt_l = p_l + side_l * lf_l * off_try
            lx_m, ly_m = float(pt_l[0]), float(pt_l[1])
            if not hits_obs(lx_m, ly_m, 0.85):
                break
        reserve_solid(lx_m, ly_m, 1.45)
        lantern_sites.append({
            "s_m": ls_m, "x_cm": round(lx_m * 100.0, 1), "y_cm": round(ly_m * 100.0, 1),
            "z_cm": round(gz_cm(lx_m, ly_m), 1),
            "yaw_deg": round(yaw_l + (-90.0 if side_l > 0 else 90.0), 1),
        })

    def ok_site(x, y, min_road=3.15, min_yard=3.5):
        return (
            float(im_yard_sdf_jagged(np.array([x]), np.array([y]))[0]) > min_yard
            and float(r_tree.query([x, y])[0]) >= min_road
        )

    added = []
    counts = {}

    def emit(x, y, yaw, sc, mpath, tag, solid_rad=0.0):
        added.append((x * 100.0, y * 100.0, float(yaw), float(sc), slot_of(mpath)))
        counts[tag] = counts.get(tag, 0) + 1
        if solid_rad > 0.0:
            reserve_solid(x, y, solid_rad)

    # --- ZONE 5A: Closed modular split-rail fences w/ exact end posts (zero floating rails, zero tree clips!) ---
    fence_sets = []
    for key_f in ("xfrobaziy", "ufflaitdw"):
        items_f = [r for r in by_role.get("prop_fence", []) if r["key"] == key_f]
        pan = [r for r in items_f if max(r["size_cm"][0], r["size_cm"][1]) > 80.0]
        endp = [r for r in items_f if max(r["size_cm"][0], r["size_cm"][1]) <= 80.0]
        if pan and endp:
            fence_sets.append({"key": key_f, "panel": pan[0], "post": endp[0], "span_m": float(pan[0]["max_cm"][0]) * 0.01})

    s_at = 16.0
    while s_at < r_total_len - 22.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        placed = False
        if fence_sets and rng.random() < 0.62:
            fset = fence_sets[int(rng.integers(len(fence_sets)))]
            seg_n = int(rng.integers(2, 4))
            sc_run = float(rng.uniform(0.95, 1.03))
            span_m = fset["span_m"] * sc_run
            for cand_side in ((1.0, -1.0) if rng.random() < 0.5 else (-1.0, 1.0)):
                base_off = float(rng.uniform(3.75, 4.45))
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
                    if (not ok_site(x, y, min_road=3.35, min_yard=4.8) or grade_at(x, y) > 0.21
                            or hits_obs(x, y, 0.75) or not solid_free(x, y, 0.70)):
                        ok_c = False
                        break
                    if k > 0:
                        px0, py0 = posts_xy[-1]
                        z0_p, z1_p = gz_cm(px0, py0), gz_cm(x, y)
                        zm_p = gz_cm(0.5 * (px0 + x), 0.5 * (py0 + y))
                        if abs(z1_p - z0_p) > 15.0 * span_m or (zm_p - 0.5 * (z0_p + z1_p)) > 9.0:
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
                        emit(x0_f, y0_f, math.degrees(math.atan2(y1_f - y0_f, x1_f - x0_f)), sc_run, fset["panel"]["mesh"], "IM_Fence")
                        reserve_solid(0.5 * (x0_f + x1_f), 0.5 * (y0_f + y1_f), span_m * 0.46)
                        fence_spans.append({
                            "mesh": fset["panel"]["mesh"],
                            "p0_cm": [x0_f * 100.0, y0_f * 100.0],
                            "p1_cm": [x1_f * 100.0, y1_f * 100.0],
                            "scale": sc_run,
                        })
                    xe, ye = posts_xy[-1]
                    xp, yp = posts_xy[-2]
                    emit(xe, ye, math.degrees(math.atan2(ye - yp, xe - xp)), sc_run, fset["post"]["mesh"], "IM_FenceEndPost", solid_rad=0.45)
                    placed = True
                    break
            if placed:
                s_at += float(rng.uniform(30.0, 46.0))
                continue

        # --- ZONE 5B: Mossy stone bank retaining walls on gentle cut shoulders ---
        sws = by_role.get("prop_stonewall", [])
        if sws and rng.random() < 0.65:
            sw = sws[0]
            sw_len = max(sw["size_cm"][0], sw["size_cm"][1]) * 0.01
            for cand_side in (1.0, -1.0):
                pt = p0 + cand_side * left0 * float(rng.uniform(3.9, 5.1))
                x, y = float(pt[0]), float(pt[1])
                sc_sw = float(rng.uniform(0.84, 1.02))
                half_l = sw_len * sc_sw * 0.48
                axis_fix = 0.0 if sw["size_cm"][0] >= sw["size_cm"][1] else 90.0
                wyaw = yaw0 + axis_fix + float(rng.uniform(-4.0, 4.0))
                rw = math.radians(wyaw)
                z_l = gz_cm(x - math.cos(rw) * half_l, y - math.sin(rw) * half_l)
                z_m = gz_cm(x, y)
                z_r = gz_cm(x + math.cos(rw) * half_l, y + math.sin(rw) * half_l)
                if (ok_site(x, y, min_road=3.55, min_yard=5.2) and 0.06 <= grade_at(x, y) <= 0.34
                        and abs(z_r - z_l) / (2.0 * half_l * 100.0) <= 0.13 and (z_m - min(z_l, z_r)) <= 18.0
                        and not hits_obs(x, y, 0.95) and solid_free(x, y, half_l + 0.25)):
                    emit(x, y, wyaw, sc_sw, sw["mesh"], "IM_StoneWall", solid_rad=half_l + 0.2)
                    s_at += float(rng.uniform(26.0, 44.0))
                    break
        s_at += float(rng.uniform(16.0, 28.0))

    # --- ZONE 5C: Oak posts, fallen timber beams, & 4 haulage staging vignettes (strict anti-float!) ---
    oak_posts = by_role.get("prop_post", [])
    beams = by_role.get("prop_beam", [])
    logpiles = by_role.get("prop_logpile", [])
    barrels = by_role.get("prop_barrel", [])
    crates = by_role.get("prop_crate", [])
    wheels = by_role.get("prop_wheel", [])

    s_at = 14.0
    while s_at < r_total_len - 16.0:
        p0, _, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(3.40, 4.65))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=3.20, min_yard=4.8) and not hits_obs(x, y, 0.55) and solid_free(x, y, 0.75):
            gr = grade_at(x, y)
            if beams and gr <= 0.22 and rng.random() < 0.42:
                bm = beams[0]
                axis_fix = 0.0 if bm["size_cm"][0] >= bm["size_cm"][1] else 90.0
                byaw = yaw0 + axis_fix + float(rng.uniform(-14.0, 14.0))
                rb = math.radians(byaw)
                zl, zm, zr = gz_cm(x - math.cos(rb) * 0.6, y - math.sin(rb) * 0.6), gz_cm(x, y), gz_cm(x + math.cos(rb) * 0.6, y + math.sin(rb) * 0.6)
                if abs(zm - 0.5 * (zl + zr)) <= 4.5:
                    emit(x, y, byaw, float(rng.uniform(0.92, 1.12)), bm["mesh"], "IM_TimberBeam", solid_rad=0.85)
            elif oak_posts and gr <= 0.28:
                op = oak_posts[int(rng.integers(len(oak_posts)))]
                emit(x, y, yaw0 + float(rng.uniform(-18.0, 18.0)), float(rng.uniform(0.88, 1.08)), op["mesh"], "IM_OakPost", solid_rad=0.55)
        s_at += float(rng.uniform(18.0, 30.0))

    for v_idx, target_s in enumerate((34.0, 88.0, 142.0, 188.0)):
        p0, _, left0, yaw0 = road_at(target_s)
        for _ in range(24):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(3.8, 5.6))
            x, y = float(pt[0]), float(pt[1])
            if (ok_site(x, y, min_road=3.55, min_yard=6.0) and grade_at(x, y) <= 0.17
                    and corner_spread_cm(x, y, yaw0, 0.45, 0.30) <= 8.5 and not hits_obs(x, y, 1.0)
                    and solid_free(x, y, 1.15) and logpiles):
                emit(x, y, yaw0 + float(rng.uniform(-22.0, 22.0)), float(rng.uniform(1.02, 1.24)), logpiles[0]["mesh"], "IM_LogPile", solid_rad=1.0)
                for kind in (("barrel", "crate") if v_idx % 2 == 0 else ("crate", "wheel")):
                    for _ in range(12):
                        ang = float(rng.uniform(0, 2 * math.pi))
                        cx, cy = x + math.cos(ang) * float(rng.uniform(1.0, 1.85)), y + math.sin(ang) * float(rng.uniform(1.0, 1.85))
                        if ok_site(cx, cy, min_road=3.35, min_yard=5.5) and grade_at(cx, cy) <= 0.16 and solid_free(cx, cy, 0.45, 0.05):
                            if kind == "barrel" and barrels and corner_spread_cm(cx, cy, yaw0, 0.38, 0.38) <= 7.0:
                                emit(cx, cy, float(rng.uniform(-180, 180)), float(rng.uniform(0.90, 1.04)), barrels[0]["mesh"], "IM_Barrel", solid_rad=0.45)
                                break
                            if kind == "crate" and crates and corner_spread_cm(cx, cy, yaw0, 0.38, 0.38) <= 6.5:
                                emit(cx, cy, yaw0 + float(rng.uniform(-35, 35)), float(rng.uniform(1.12, 1.35)), crates[0]["mesh"], "IM_Crate", solid_rad=0.45)
                                break
                            if kind == "wheel" and wheels and corner_spread_cm(cx, cy, yaw0, 0.42, 0.42) <= 12.0:
                                emit(cx, cy, float(rng.uniform(-180, 180)), float(rng.uniform(0.86, 1.04)), wheels[0]["mesh"], "IM_Wheel", solid_rad=0.48)
                                break
                break

    # --- ZONE 3: Felled stumps, anti-bridge fallen logs, branches, mossy boulders & granite rocks ---
    stumps = by_role.get("stump", [])
    logs = by_role.get("log", [])
    branches = by_role.get("branch", [])
    boulders = by_role.get("rock_boulder", [])
    small_rock = by_role.get("rock_small", [])

    s_at = 10.0
    while s_at < r_total_len - 10.0:
        p0, _, left0, yaw0 = road_at(s_at)
        for _ in range(5):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(3.9, 9.8))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=3.6, min_yard=4.2) and grade_at(x, y) <= 0.35 and not hits_obs(x, y, 0.7) and solid_free(x, y, 0.85) and stumps:
                st = stumps[int(rng.integers(len(stumps)))]
                sc = float(rng.uniform(0.46, 0.70)) if st["size_cm"][2] > 180.0 else float(rng.uniform(0.78, 1.15))
                emit(x, y, float(rng.uniform(-180, 180)), sc, st["mesh"], "IM_Stump", solid_rad=0.85)
                break
        s_at += float(rng.uniform(9.0, 17.0))

    s_at = 14.0
    while s_at < r_total_len - 14.0:
        p0, _, left0, yaw0 = road_at(s_at)
        for _ in range(8):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(4.4, 10.5))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=4.1, min_yard=4.8) and grade_at(x, y) <= 0.25 and not hits_obs(x, y, 1.0) and solid_free(x, y, 1.55) and logs:
                lg = logs[int(rng.integers(len(logs)))]
                sc = float(rng.uniform(0.72, 1.02))
                yaw = yaw0 + float(rng.uniform(-35, 35)) + float(rng.choice([0, 180]))
                rl = math.radians(yaw)
                hl = max(lg["size_cm"][0], lg["size_cm"][1]) * 0.005 * sc
                za, zm, zb = gz_cm(x - math.cos(rl) * hl, y - math.sin(rl) * hl), gz_cm(x, y), gz_cm(x + math.cos(rl) * hl, y + math.sin(rl) * hl)
                if abs(zb - za) <= 22.0 * (2.0 * hl) and abs(zm - 0.5 * (za + zb)) <= 15.0:
                    emit(x, y, yaw, sc, lg["mesh"], "IM_Log", solid_rad=1.55)
                    break
        s_at += float(rng.uniform(14.0, 25.0))

    s_at = 5.0
    while s_at < r_total_len - 6.0:
        p0, _, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(2.55, 8.0))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=2.40, min_yard=4.0) and grade_at(x, y) <= 0.45 and solid_free(x, y, 0.45) and branches:
            br = branches[int(rng.integers(len(branches)))]
            emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.15)), br["mesh"], "IM_Branch", solid_rad=0.40)
        s_at += float(rng.uniform(4.8, 10.2))

    s_at = 9.0
    while s_at < r_total_len - 8.0:
        p0, _, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(3.6, 9.6))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=3.45, min_yard=4.2) and grade_at(x, y) <= 0.58 and not hits_obs(x, y, 0.6) and solid_free(x, y, 0.80):
            if boulders and rng.random() < 0.55:
                rk = boulders[int(rng.integers(len(boulders)))]
                sc = float(rng.uniform(0.32, 0.68))
                emit(x, y, float(rng.uniform(-180, 180)), sc, rk["mesh"], "IM_Boulder", solid_rad=0.75 * sc)
            elif granite_med:
                gm = granite_med[int(rng.integers(len(granite_med)))]
                sc = float(rng.uniform(0.55, 1.02))
                emit(x, y, float(rng.uniform(-180, 180)), sc, gm["mesh"], "IM_GraniteMed", solid_rad=0.55 * sc)
        s_at += float(rng.uniform(7.5, 14.5))

    # --- ZONE 2: Clustered pebbles + verge grass, clover & weeds ---
    pebble_meshes = [r["mesh"] for r in small_rock] + [g["mesh"] for g in granite_small[:8]]
    fol_crown = by_role.get("fol_crown_grass", [])
    fol_dry = by_role.get("fol_dry_grass", [])
    fol_wild = by_role.get("fol_wild_grass", [])
    fol_tuft = by_role.get("fol_tuft_grass", [])
    fol_fern = by_role.get("fol_fern", [])
    fol_weed = by_role.get("fol_weed", [])
    fol_clover = by_role.get("fol_clover", [])

    s_at = 3.0
    while s_at < r_total_len - 4.0:
        p0, _, left0, yaw0 = road_at(s_at)
        for side in (-1.0, 1.0):
            c_pt = p0 + side * left0 * float(rng.uniform(1.85, 4.1))
            cx, cy = float(c_pt[0]), float(c_pt[1])
            if ok_site(cx, cy, min_road=1.60, min_yard=3.2) and pebble_meshes:
                for _ in range(int(rng.integers(2, 6))):
                    ang = float(rng.uniform(0, 2 * math.pi))
                    rad = float(rng.uniform(0.10, 0.95))
                    px, py = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                    if ok_site(px, py, min_road=1.50, min_yard=2.8):
                        mp = pebble_meshes[int(rng.integers(len(pebble_meshes)))]
                        sc = float(rng.uniform(0.55, 1.25)) if "/RoadUpgrade/" in mp else float(rng.uniform(0.35, 0.72))
                        emit(px, py, float(rng.uniform(-180, 180)), sc, mp, "IM_Pebble")
        s_at += float(rng.uniform(4.0, 7.8))

    # --- ZONE 1: Center mud-road CROWN GRASS & WEEDS between twin wheel ruts (approved R48 mud-road signature!) ---
    crown_pool = fol_crown + fol_tuft + fol_clover + fol_weed
    s_at = 5.0
    while s_at < r_total_len - 18.0:
        p0, _, left0, yaw0 = road_at(s_at)
        cr_w = sample_field_f(crown_f, float(p0[0]), float(p0[1]))
        if cr_w > 0.22 and crown_pool and rng.random() < 0.68:
            for _ in range(int(rng.integers(2, 5))):
                s_j = min(r_total_len - 12.0, max(2.0, s_at + float(rng.uniform(-1.3, 1.3))))
                pj, _, lj, _ = road_at(s_j)
                pt = pj + lj * float(rng.uniform(-0.34, 0.34))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=0.0, min_yard=4.2) and sample_field_f(rut_f, x, y) < 0.36:
                    it = crown_pool[int(rng.integers(len(crown_pool)))]
                    emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.62, 0.96)), it["mesh"], "IM_CrownGrass")
        s_at += float(rng.uniform(3.4, 6.8))

    # --- ZONE 2 & 3: Verge dry grass, wild grass, weeds, clover, ferns & Normandy roadside shrubs ---
    verge_pool = fol_dry + fol_wild + fol_tuft + fol_weed + fol_clover
    s_at = 3.0
    while s_at < r_total_len - 4.0:
        p0, _, left0, yaw0 = road_at(s_at)
        for side in (-1.0, 1.0):
            pt = p0 + side * left0 * float(rng.uniform(2.0, 4.5))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=1.85, min_yard=3.2) and verge_pool and grade_at(x, y) < 0.55:
                it = verge_pool[int(rng.integers(len(verge_pool)))]
                for _ in range(int(rng.integers(2, 4))):
                    px = x + float(rng.uniform(-0.9, 0.9))
                    py = y + float(rng.uniform(-0.9, 0.9))
                    if ok_site(px, py, min_road=1.75, min_yard=2.8):
                        emit(px, py, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.15)), it["mesh"], "IM_VergeGrass")
            if fol_fern and rng.random() < 0.58:
                fp = p0 + side * left0 * float(rng.uniform(3.2, 8.0))
                fx_p, fy_p = float(fp[0]), float(fp[1])
                if ok_site(fx_p, fy_p, min_road=3.0, min_yard=3.8) and grade_at(fx_p, fy_p) < 0.50:
                    fn_it = fol_fern[int(rng.integers(len(fol_fern)))]
                    emit(fx_p, fy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.75, 1.25)), fn_it["mesh"], "IM_Fern")
            if rng.random() < 0.18:
                sp = p0 + side * left0 * float(rng.uniform(4.1, 9.2))
                sx_p, sy_p = float(sp[0]), float(sp[1])
                if ok_site(sx_p, sy_p, min_road=3.8, min_yard=4.8) and grade_at(sx_p, sy_p) < 0.40 and not hits_obs(sx_p, sy_p, 0.6) and solid_free(sx_p, sy_p, 0.65):
                    sh_m = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                    emit(sx_p, sy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.78, 1.18)), sh_m, "IM_Shrub", solid_rad=0.60)
        s_at += float(rng.uniform(3.0, 5.8))

    # --- ZONE IM-RIM: Organic Forest Encroachment around the Jagged Iron Mine Perimeter (ZERO straight borders!) ---
    # Scatters invading grass tufts, ferns, shrubs, scree pebbles & mossy boulders across ysdf_jagged in [-0.6..+4.8 m]
    # strictly clear of pits, gate road, buildings, and steep cliffs!
    rim_attempts = 0
    while rim_attempts < 420:
        rim_attempts += 1
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        rad = float(rng.uniform(17.0, 27.5))
        rx_m = IM_CENTER[0] + math.cos(ang) * rad
        ry_m = IM_CENTER[1] + math.sin(ang) * rad
        if ry_m < -66.5 or rx_m > 62.0:  # stay inside safe ROI & south of steep cliff backslope
            continue
        ys_j = float(im_yard_sdf_jagged(np.array([rx_m]), np.array([ry_m]))[0])
        if not (-0.6 <= ys_j <= 4.8):
            continue
        if float(r_tree.query([rx_m, ry_m])[0]) < 3.4:
            continue
        # Keep clear of Gate Forecourt, Blast Furnace, Crusher Shed, Headframe, Mine Adit
        lx_r, ly_r = rx_m - IM_CENTER[0], ry_m - IM_CENTER[1]
        if math.hypot(lx_r + 2.5, ly_r - 18.0) < 6.5:
            continue
        if any(math.hypot(lx_r - px, ly_r - py) < pr for px, py, pr in (
            (-11.8, -9.8, 5.8), (1.8, -13.8, 5.8), (12.4, 5.2, 5.5), (15.6, -4.5, 6.0), (-14.6, 7.6, 4.5), (-13.5, 11.8, 4.5)
        )):
            continue
        if grade_at(rx_m, ry_m) > 0.45:
            continue
        roll = rng.random()
        if roll < 0.46 and verge_pool:
            it = verge_pool[int(rng.integers(len(verge_pool)))]
            for _ in range(int(rng.integers(2, 5))):
                px = rx_m + float(rng.uniform(-1.1, 1.1))
                py = ry_m + float(rng.uniform(-1.1, 1.1))
                emit(px, py, float(rng.uniform(-180, 180)), float(rng.uniform(0.72, 1.18)), it["mesh"], "IM_RimGrass")
        elif roll < 0.68 and pebble_meshes:
            for _ in range(int(rng.integers(2, 5))):
                px = rx_m + float(rng.uniform(-0.9, 0.9))
                py = ry_m + float(rng.uniform(-0.9, 0.9))
                mp = pebble_meshes[int(rng.integers(len(pebble_meshes)))]
                sc = float(rng.uniform(0.55, 1.25)) if "/RoadUpgrade/" in mp else float(rng.uniform(0.35, 0.72))
                emit(px, py, float(rng.uniform(-180, 180)), sc, mp, "IM_RimPebble")
        elif roll < 0.84 and fol_fern and ys_j > 0.4:
            fn_it = fol_fern[int(rng.integers(len(fol_fern)))]
            emit(rx_m, ry_m, float(rng.uniform(-180, 180)), float(rng.uniform(0.75, 1.22)), fn_it["mesh"], "IM_RimFern")
        elif roll < 0.93 and ys_j > 0.8 and not hits_obs(rx_m, ry_m, 0.6) and solid_free(rx_m, ry_m, 0.75):
            if boulders and rng.random() < 0.6:
                rk = boulders[int(rng.integers(len(boulders)))]
                sc = float(rng.uniform(0.32, 0.62))
                emit(rx_m, ry_m, float(rng.uniform(-180, 180)), sc, rk["mesh"], "IM_RimBoulder", solid_rad=0.65 * sc)
            else:
                sh_m = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                emit(rx_m, ry_m, float(rng.uniform(-180, 180)), float(rng.uniform(0.78, 1.15)), sh_m, "IM_RimShrub", solid_rad=0.60)
        elif stumps and ys_j > 1.4 and not hits_obs(rx_m, ry_m, 0.7) and solid_free(rx_m, ry_m, 0.85):
            st = stumps[int(rng.integers(len(stumps)))]
            sc = float(rng.uniform(0.46, 0.68)) if st["size_cm"][2] > 180.0 else float(rng.uniform(0.75, 1.05))
            emit(rx_m, ry_m, float(rng.uniform(-180, 180)), sc, st["mesh"], "IM_RimStump", solid_rad=0.80)

    r_merged = np.concatenate([r_rec, np.array(added, dtype=POINT)]) if added else r_rec
    r_merged.tofile(road_dir / "planting.bin")
    # Replace retired stump slot 88 (qegv3_tier_2) with resident rcrwm_tier_2 so BakeVegetation succeeds cleanly
    old_stump = "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/qegv3/qegv3_tier_2/StaticMeshes/qegv3_tier_2.qegv3_tier_2"
    new_stump = "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/stump/rcrwm/rcrwm_tier_2/StaticMeshes/rcrwm_tier_2.rcrwm_tier_2"
    palette = [new_stump if m == old_stump else m for m in palette]
    if old_stump in slot_rules:
        slot_rules[new_stump] = slot_rules.pop(old_stump)
    (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2) + "\n", encoding="utf-8")
    (road_dir / "fence-spans.json").write_text(json.dumps(fence_spans, indent=2) + "\n", encoding="utf-8")
    print(f"[IM-R3-ROADPCG] Appended {len(added)} approved 5-zone mud-road + rim encroachment instances (total={len(r_merged)}): {json.dumps(counts)}", flush=True)

    # -------------------------------------------------------------------------
    # 10. VISUAL HEIGHTMAP & PIT CROSS-SECTION VERIFICATION BOARD!
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(14, 11), dpi=130)

    # Panel 1: 3D Hillshade of 64x64 m R2 Heightmap with contours, pits, ramp & ore anchors (+X North UP, +Y East RIGHT)
    ls = LightSource(azdeg=315, altdeg=40)
    # hm_z_m has shape (Y, X) where axis 0 = Y [-71..-7], axis 1 = X [+6..+70].
    # Transpose to (X, Y) and flip X up so +X North is UP and +Y East is RIGHT!
    z_north_up = np.flipud(hm_z_m.T)
    rgb_hm = ls.shade(z_north_up, cmap=plt.cm.terrain, vert_exag=3.5, blend_mode="soft")
    axes[0, 0].imshow(rgb_hm, extent=[-32, 32, -32, 32], aspect="equal")
    cs = axes[0, 0].contour(
        np.linspace(-32, 32, HM_RES),
        np.linspace(-32, 32, HM_RES),
        hm_z_m.T,
        levels=np.arange(-4.0, 5.0, 0.4),
        colors="black", linewidths=0.45, alpha=0.55,
    )
    # Mark hero structures (squares) and M01..M04 ore clusters (stars)
    for lbl, lx_p, ly_p, col in [
        ("Adit", 15.6, -4.5, "white"), ("Headframe", 11.8, 6.8, "white"),
        ("Gate", -2.5, 18.0, "yellow"), ("Furnace", -11.8, -9.8, "orange"),
        ("Crusher", 1.8, -13.8, "white"), ("Turntable", 1.8, -4.5, "cyan"),
    ]:
        axes[0, 0].scatter([ly_p], [lx_p], c=col, s=45, marker="s", edgecolor="black", zorder=6)
        axes[0, 0].text(ly_p, lx_p + 1.5, lbl, color="white", fontsize=7.5, ha="center", bbox=dict(fc="black", alpha=0.55, pad=1))
    for lbl, lx_p, ly_p in [("M01(4)", -7.2, 3.2), ("M02(3)", 9.8, -13.8), ("M03(4)", -4.2, -4.8), ("M04(3)", 8.8, 13.2)]:
        axes[0, 0].scatter([ly_p], [lx_p], c="red", s=95, marker="*", edgecolor="yellow", zorder=7)
        axes[0, 0].text(ly_p, lx_p - 2.3, lbl, color="yellow", fontsize=8, fontweight="bold", ha="center", bbox=dict(fc="darkred", alpha=0.7, pad=1))
    axes[0, 0].plot([13.8, 2.2], [-5.2, -7.0], color="lime", lw=2.2, ls="--", label="Main Pit Ramp (<=13.5%)")
    axes[0, 0].set_title("R2 16-bit Open-Pit Heightmap (+X North Up, +Y East Right, 0.4 m contours)")
    axes[0, 0].set_xlabel("Local Y (m, East ->)")
    axes[0, 0].set_ylabel("Local X (m, North ->)")
    axes[0, 0].legend(loc="lower left", fontsize=8)

    # Panel 2: E-W Cross Section through Main Pit & Haulage Ramp (local lx = -6.5 m) + N-S section (ly = +2.5 m)
    ew_ly = np.linspace(-26, 26, 400)
    ew_z = map_coordinates(z_new_m, [(IM_CENTER[1] + ew_ly) - SOUTH, np.full_like(ew_ly, IM_CENTER[0] - 6.5) - WEST], order=1)
    ns_lx = np.linspace(-26, 28, 400)
    ns_z = map_coordinates(z_new_m, [np.full_like(ns_lx, IM_CENTER[1] + 2.5) - SOUTH, (IM_CENTER[0] + ns_lx) - WEST], order=1)
    axes[0, 1].plot(ew_ly, ew_z, color="firebrick", lw=2.2, label="E-W Cut through Main Pit + East Ramp (lx=-6.5 m)")
    axes[0, 1].plot(ns_lx, ns_z, color="royalblue", lw=2.0, label="N-S Cut through Main Pit + North Escarpment (ly=+2.5 m)")
    axes[0, 1].axhline(IM_DATUM_M, color="gray", ls=":", lw=1.2, label="Upper Terrace Datum (-1.80 m)")
    axes[0, 1].axhline(IM_DATUM_M - 1.60, color="darkred", ls="--", lw=1.0, label="Deep Pit Floor (-3.40 m)")
    axes[0, 1].set_title("Open-Pit & North Escarpment Cross-Section Profiles")
    axes[0, 1].set_xlabel("Local Axis Coordinate (m)")
    axes[0, 1].set_ylabel("Elevation Z (m)")
    axes[0, 1].grid(alpha=0.35)
    axes[0, 1].legend(fontsize=8)

    # Panel 3: High-Res Ground Zone Mask (RGB = YardAlpha / PitBedrock / CoalSlag)
    zmask_disp = np.flipud(zone_rgba[:, :, :3].transpose(1, 0, 2))
    axes[1, 0].imshow(zmask_disp, extent=[-32, 32, -32, 32], aspect="equal")
    axes[1, 0].set_title("T_IM_GroundZoneMask (R=YardAlpha, G=PitBedrock, B=Slag/Ruts)")
    axes[1, 0].set_xlabel("Local Y (m, East ->)")
    axes[1, 0].set_ylabel("Local X (m, North ->)")

    # Panel 4: Exposed Steep Cut-Bank Rock (T_CliffField.R + Sump Moisture)
    cf_sub = cf_new[int(hm_y0 - SOUTH):int(hm_y0 + HM_SPAN_M - SOUTH), int(hm_x0 - WEST):int(hm_x0 + HM_SPAN_M - WEST), 0]
    axes[1, 1].imshow(np.flipud(cf_sub.T), extent=[-32, 32, -32, 32], cmap="inferno", aspect="equal")
    axes[1, 1].set_title("Exposed Cut-Bank Cliff Rock (T_CliffField.R inside 64x64 m ROI)")
    axes[1, 1].set_xlabel("Local Y (m, East ->)")
    axes[1, 1].set_ylabel("Local X (m, North ->)")

    fig.tight_layout()
    qa_png = review_dir / "iron_mine_r2_heightmap_pit_profile.png"
    fig.savefig(qa_png)
    plt.close(fig)

    receipt = {
        "version": "IronMine-R2",
        "yard_center_m": list(IM_CENTER),
        "yard_datum_m": IM_DATUM_M,
        "heightmap_png": str(ter_dir / "H_IronMine_R2.png"),
        "zone_mask_png": str(ter_dir / "T_IM_GroundZoneMask.png"),
        "pit_depths_m": {"main_pit_floor": -3.42, "main_pit_bench": -2.64, "m03_west_bench": -3.10, "nw_trench": -2.85, "ne_cut": -2.75},
        "road_length_m": round(r_total_len, 2),
        "max_road_grade_pct": round(float(grades.max() * 100.0), 2),
        "lantern_sites": lantern_sites,
        "near_grass_removed": near_removed,
        "hills_pruned": int(prune_h.sum()),
        "harvest_trees_pruned": ht_pruned,
        "road_pcg_added": len(added),
        "qa_png": str(qa_png),
    }
    (out_root / "ironmine-r2-terrain-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"IRON_MINE_TERRAIN_R2_OK -> {out_root}", flush=True)


if __name__ == "__main__":
    main()
