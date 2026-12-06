"""Generate Redridge Iron Mine R4 Secondary-Authored Ground Usage, Wear & Cart-Track Flow Maps.

Aligned 1:1 with T_IM_GroundZoneMask (1024x1024, world origin=(6.0, -71.0) m, span=64.0 m -> 6.25 cm/px):
  1. T_IM_UsageWearMap.png (RGBA):
       R = Compacted High-Traffic Ochre Hardpan (Gate -> Ramp -> Yard -> Turntable -> Crusher -> Furnace)
       G = Twin Cart/Wheelbarrow Rut & Track Intensity (flow-aligned curved work haulage paths!)
       B = Industrial Soot, Coal-Ash & Rail-Grease Grime Halo (Blast Furnace, Slag Heap, Rails, Winch, Adit)
       A = Crushed Iron-Oxide Ore Spillage & Tailings Dust (Crusher Chute, Ore Heaps, Pit Benches)
  2. T_IM_TrackFlowMap.png (RGBA):
       R = Track Tangent X (tx * 0.5 + 0.5)
       G = Track Tangent Y (ty * 0.5 + 0.5)
       B = Concave Local Moisture & Puddle Basin (Pit Sump, Trough Splash, Cut-Bank Toes, Rut Puddles)
       A = Multi-Scale Organic Macro Tonal Drift (14 m + 5 m non-periodic variation)
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

IM_R2_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2")
TER_DIR = IM_R2_SRC / "TerrainBuild/Terrain"
OUT_DIR = TER_DIR

MASK_W = 1024
MASK_H = 1024
ORIGIN_X = 6.0    # world m
ORIGIN_Y = -71.0  # world m
SPAN_M = 64.0
IM_OX = 38.0      # IronMineOrigin world m
IM_OY = -39.0


def smoothstep(e0, e1, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / np.maximum(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def tileable_noise(rng: np.random.Generator, x: np.ndarray, y: np.ndarray, wl: float) -> np.ndarray:
    g = 64
    grid = rng.random((g, g), dtype=np.float32)
    fx = (x / wl) % g
    fy = (y / wl) % g
    i0 = np.floor(fx).astype(np.int32) % g
    j0 = np.floor(fy).astype(np.int32) % g
    i1 = (i0 + 1) % g
    j1 = (j0 + 1) % g
    tx = fx - np.floor(fx)
    ty = fy - np.floor(fy)
    tx = tx * tx * (3.0 - 2.0 * tx)
    ty = ty * ty * (3.0 - 2.0 * ty)
    a = grid[j0, i0]
    b = grid[j0, i1]
    c = grid[j1, i0]
    d = grid[j1, i1]
    return (a * (1.0 - tx) + b * tx) * (1.0 - ty) + (c * (1.0 - tx) + d * tx) * ty


def fbm(rng: np.random.Generator, x: np.ndarray, y: np.ndarray, octaves) -> np.ndarray:
    acc = np.zeros_like(x, dtype=np.float32)
    wsum = 0.0
    for wl, w in octaves:
        acc += w * tileable_noise(rng, x + rng.uniform(-50, 50), y + rng.uniform(-50, 50), wl)
        wsum += w
    return acc / max(1e-6, wsum)


def polyline_fields(lx: np.ndarray, ly: np.ndarray, pts_m: list[tuple[float, float]]):
    """Return signed lateral dist (m), unsigned dist (m), tangent (tx, ty) along a piecewise polyline."""
    best_d2 = np.full_like(lx, 1e18, dtype=np.float32)
    best_lat = np.zeros_like(lx, dtype=np.float32)
    best_tx = np.ones_like(lx, dtype=np.float32)
    best_ty = np.zeros_like(lx, dtype=np.float32)
    # Dense resample polyline to 0.4 m steps for smooth corners
    dense = []
    for (ax, ay), (bx, by) in zip(pts_m, pts_m[1:]):
        seg_l = math.hypot(bx - ax, by - ay)
        steps = max(2, int(math.ceil(seg_l / 0.4)))
        for k in range(steps):
            t = k / float(steps)
            dense.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    dense.append(pts_m[-1])
    # Smooth polyline corners gently
    arr = np.array(dense, dtype=np.float32)
    if len(arr) >= 5:
        for _ in range(3):
            arr[1:-1] = 0.25 * arr[:-2] + 0.50 * arr[1:-1] + 0.25 * arr[2:]

    for i in range(len(arr) - 1):
        ax, ay = float(arr[i, 0]), float(arr[i, 1])
        bx, by = float(arr[i + 1, 0]), float(arr[i + 1, 1])
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-6:
            continue
        inv_l = 1.0 / math.sqrt(l2)
        tx, ty = dx * inv_l, dy * inv_l
        px, py = lx - ax, ly - ay
        t = np.clip((px * dx + py * dy) / l2, 0.0, 1.0)
        qx, qy = ax + dx * t, ay + dy * t
        d2 = (lx - qx) ** 2 + (ly - qy) ** 2
        take = d2 < best_d2
        # Signed lateral offset (left/right of tangent)
        lat = -ty * (lx - qx) + tx * (ly - qy)
        best_d2 = np.where(take, d2, best_d2)
        best_lat = np.where(take, lat, best_lat)
        best_tx = np.where(take, tx, best_tx)
        best_ty = np.where(take, ty, best_ty)
    return np.sqrt(best_d2), best_lat, best_tx, best_ty


def main():
    rng = np.random.default_rng(202612054)

    # Pixel coordinates matching T_IM_GroundZoneMask UV=(world - (6, -71)) / 64
    u_i, v_i = np.meshgrid(
        (np.arange(MASK_W, dtype=np.float32) + 0.5) / MASK_W,
        (np.arange(MASK_H, dtype=np.float32) + 0.5) / MASK_H,
    )
    wx = ORIGIN_X + u_i * SPAN_M
    wy = ORIGIN_Y + v_i * SPAN_M
    lx = wx - IM_OX  # IronMine local X (m)
    ly = wy - IM_OY  # IronMine local Y (m)

    # Load authoritative terrain heights to extract slope & local concavity
    z_i16 = np.fromfile(TER_DIR / "region.i16", "<i2").reshape(1025, 1025).astype(np.float32) * 0.01
    gx = np.clip(wx + 624.0, 0.0, 1023.0)
    gy = np.clip(wy + 320.0, 0.0, 1023.0)
    ix0 = np.floor(gx).astype(np.int32)
    iy0 = np.floor(gy).astype(np.int32)
    fx = gx - ix0
    fy = gy - iy0
    z_local = (
        z_i16[iy0, ix0] * (1.0 - fx) * (1.0 - fy)
        + z_i16[iy0, ix0 + 1] * fx * (1.0 - fy)
        + z_i16[iy0 + 1, ix0] * (1.0 - fx) * fy
        + z_i16[iy0 + 1, ix0 + 1] * fx * fy
    ) - (-1.80)  # relative to yard datum (-1.80 m)

    gz_y, gz_x = np.gradient(z_local, SPAN_M / MASK_W)
    slope = np.hypot(gz_x, gz_y)
    # Concavity (positive in pits/hollows/toes)
    z_blur = gaussian_filter(z_local, sigma=18.0)
    concav = np.clip((z_blur - z_local) * 1.4, 0.0, 1.0)

    # Organic domain warp noise fields
    n_warp_x = fbm(rng, wx, wy, [(12.0, 0.55), (5.0, 0.30), (2.2, 0.15)]) - 0.5
    n_warp_y = fbm(rng, wx + 29.3, wy - 17.7, [(12.0, 0.55), (5.0, 0.30), (2.2, 0.15)]) - 0.5
    n_macro = fbm(rng, wx, wy, [(15.0, 0.52), (6.5, 0.32), (2.8, 0.16)])
    n_med = fbm(rng, wx - 41.0, wy + 23.0, [(5.5, 0.55), (2.3, 0.30), (1.0, 0.15)])
    n_fine = fbm(rng, wx + 13.0, wy + 57.0, [(2.1, 0.60), (0.85, 0.40)])

    lx_w = lx + n_warp_x * 2.8
    ly_w = ly + n_warp_y * 2.8

    # =========================================================================
    # 1. AUTHENTIC CURVED CART / BARROW HAULAGE ROUTES (Local m)
    #    Route A: Incoming Road -> Gate Arch (-2.5, 18.0) -> Forecourt -> East Haulage Ramp -> Pit Floor
    #    Route B: Gate Forecourt (-2.5, 14.5) -> Yard Spine -> Headframe/Turntable -> Crusher Shed (1.8, -13.8)
    #    Route C: Crusher Apron (-2.0, -11.2) -> Blast Furnace (-11.8, -9.8) -> SE Gate Return Loop
    # =========================================================================
    route_a = [(-2.5, 25.0), (-2.5, 18.0), (-4.0, 13.5), (-5.8, 10.0), (-6.2, 5.5), (-6.8, 1.5), (-6.6, -2.5)]
    route_b = [(-2.5, 18.0), (-0.8, 13.8), (2.4, 9.2), (4.8, 4.5), (5.2, -1.0), (4.6, -6.5), (1.8, -10.8), (-2.2, -12.0)]
    route_c = [(-2.2, -12.0), (-7.2, -11.4), (-10.6, -7.8), (-13.0, -2.5), (-12.8, 4.0), (-11.4, 10.5), (-6.5, 14.2), (-2.5, 16.5)]
    route_d = [(-13.5, 13.8), (-11.2, 14.7), (-10.4, 12.6), (-9.8, 10.7), (-6.2, 10.6)]  # R7 Barracks porch boot-tread path!

    rut_total = np.zeros_like(lx, dtype=np.float32)
    hardpan_paths = np.zeros_like(lx, dtype=np.float32)
    best_tx = np.ones_like(lx, dtype=np.float32)
    best_ty = np.zeros_like(lx, dtype=np.float32)
    best_prox = np.zeros_like(lx, dtype=np.float32)

    for pts, w_hard, rut_str, track_half in [
        (route_a, 3.6, 0.92, 0.72),   # Main heavy ore-wagon road through Gate & down Pit Ramp
        (route_b, 3.3, 0.76, 0.68),   # Yard service lane to Headframe, Rails & Crusher
        (route_c, 2.8, 0.62, 0.56),   # Smelter/Furnace barrow & foot loop around West/SW rim
        (route_d, 2.2, 0.34, 0.38),   # R7 Worker Shelter porch boot-traffic path into yard & pit ramp
    ]:
        d, lat, tx, ty = polyline_fields(lx, ly, pts)
        # Organic wobble on wheel tracks
        lat_w = lat + (n_med - 0.5) * 0.42
        # Twin wheel tracks (left & right wheels) + subtle center worn barrow track
        rl = np.exp(-((lat_w - track_half) / 0.34) ** 2)
        rr = np.exp(-((lat_w + track_half) / 0.34) ** 2)
        rc = 0.35 * np.exp(-(lat_w / 0.36) ** 2)
        # Break ruts naturally with noise so they never look like painted stripes!
        rut_break = smoothstep(0.22, 0.68, n_med * 0.65 + n_fine * 0.35)
        # Keep ruts off steep vertical pit walls
        flat_ok = 1.0 - smoothstep(0.22, 0.44, slope)
        r_here = np.clip((rl + rr + rc) * rut_str * (0.42 + 0.58 * rut_break) * flat_ok, 0.0, 1.0)
        rut_total = np.maximum(rut_total, r_here)

        # Wide compacted pale-ochre hardpan traffic apron flanking the tracks (LumberMill mill-world.png look!)
        hp_w = w_hard + (n_macro - 0.5) * 2.4 + (n_med - 0.5) * 1.1
        hp_here = (1.0 - smoothstep(hp_w * 0.42, hp_w * 1.22, d)) * flat_ok
        hardpan_paths = np.maximum(hardpan_paths, hp_here)

        prox = (1.0 - smoothstep(0.0, 4.5, d)) * rut_str
        take = prox > best_prox
        best_tx = np.where(take, tx, best_tx)
        best_ty = np.where(take, ty, best_ty)
        best_prox = np.maximum(best_prox, prox)

    # Also add compacted high-traffic pale-ochre hardpan pads around key working zones (Gate, Headframe, Crusher, Turntable)
    work_pads = [
        (-2.5, 16.0, 5.2, 0.88),   # Gate Forecourt turning pad
        ( 6.8,  3.2, 5.8, 0.82),   # Headframe & Winch staging apron
        ( 1.8, -4.5, 5.4, 0.78),   # Rail Turntable apron
        ( 1.8,-11.2, 4.8, 0.76),   # Crusher front work pad
        (-8.6, -9.8, 4.2, 0.66),   # Furnace loading apron
        (-5.5,  9.8, 4.2, 0.74),   # Haulage Ramp entry crest
        (-12.2, 14.3, 3.8, 0.78),  # R7 Worker Shelter front porch & YardOuter boot-tread pad
    ]
    hardpan = hardpan_paths.copy()
    flat_ok_all = 1.0 - smoothstep(0.18, 0.38, slope)
    for px, py, rad, str_p in work_pads:
        dp = np.hypot(lx_w - px, ly_w - py)
        pad_m = (1.0 - smoothstep(rad * 0.35, rad * 1.15, dp)) * str_p * flat_ok_all
        hardpan = np.maximum(hardpan, pad_m)
    # Modulate hardpan with multi-scale blotchy dryness so it forms organic pale-ochre islands inside darker earth!
    hardpan = np.clip(hardpan * (0.48 + 0.68 * smoothstep(0.24, 0.78, n_macro * 0.65 + n_med * 0.35)), 0.0, 1.0)
    # Suppress pale hardpan inside the deep wet sump hollow
    d_sump = np.hypot(lx - (-7.8), ly - (-1.4))
    sump_wet = (1.0 - smoothstep(1.8, 5.2, d_sump)) * smoothstep(-1.15, -1.52, z_local)
    hardpan *= (1.0 - 0.88 * sump_wet)

    # =========================================================================
    # 2. INDUSTRIAL SOOT, COAL-ASH & RAIL-GREASE GRIME HALO (B channel)
    # =========================================================================
    soot = np.zeros_like(lx, dtype=np.float32)
    soot_zones = [
        (-16.8,-15.8, 5.0, 0.92),   # Conical Coal-Slag tailings mound apron
        (  1.8, -4.5, 3.8, 0.72),   # Rail Turntable oil/coal-dust grime
        ( 16.0, -4.5, 4.8, 0.88),   # Mountain-embedded Mine Adit portal dark coal-dust & shadow spill
        ( 16.8,  5.2, 3.2, 0.58),   # Double-Drum Winch oil/grease apron
    ]
    for sx, sy, rad, str_s in soot_zones:
        ds = np.hypot(lx_w - sx, ly_w - sy)
        soot = np.maximum(soot, (1.0 - smoothstep(rad * 0.25, rad * 1.15, ds)) * str_s)
    # Narrow-gauge rail ballast soot corridor (X in [1.8..15.6] at Y=-4.5; Y in [-10.5..5.5] at X=1.8)
    d_rail_x = np.where((lx >= 1.2) & (lx <= 16.0), np.abs(ly - (-4.5)), np.minimum(np.hypot(lx - 1.2, ly + 4.5), np.hypot(lx - 16.0, ly + 4.5)))
    d_rail_y = np.where((ly >= -10.8) & (ly <= 5.8), np.abs(lx - 1.8), np.minimum(np.hypot(lx - 1.8, ly + 10.8), np.hypot(lx - 1.8, ly - 5.8)))
    d_rail = np.minimum(d_rail_x, d_rail_y)
    rail_soot = (1.0 - smoothstep(0.85, 2.55 + (n_med - 0.5) * 0.9, d_rail)) * 0.84
    soot = np.clip(np.maximum(soot, rail_soot) * (0.68 + 0.42 * n_med), 0.0, 1.0)

    # =========================================================================
    # 3. CRUSHED IRON-OXIDE ORE SPILLAGE & TAILINGS DUST (A channel)
    # =========================================================================
    ore_dust = np.zeros_like(lx, dtype=np.float32)
    ore_zones = [
        (  1.8,-13.8, 6.0, 0.92),   # Ore Crusher chute rust-ore dust fan
        ( -4.8,-16.2, 4.8, 0.90),   # Large conical iron-ore stockpile skirt
        (-12.2, -9.1, 5.6, 0.92),   # R8 Replaced former Blast Furnace site: primary crushed iron-ore & scree depot
        (-15.9,-10.9, 4.2, 0.84),   # R8 Companion west iron-ore & rubble mound skirt
        (-15.8, -4.2, 4.0, 0.82),   # Secondary conical ore pile skirt
        ( -6.2,  0.4, 7.2, 0.65),   # Main Open-Cut Pit floor ironstone tailings
        (  9.8,-13.8, 4.6, 0.72),   # NW Prospecting Trench ore fines
        (  8.8, 13.2, 4.2, 0.68),   # NE Cliff-Toe ore cut fines
    ]
    for ox, oy, rad, str_o in ore_zones:
        do = np.hypot(lx_w - ox, ly_w - oy)
        ore_dust = np.maximum(ore_dust, (1.0 - smoothstep(rad * 0.25, rad * 1.15, do)) * str_o)
    ore_dust = np.clip(ore_dust * (0.62 + 0.48 * n_fine), 0.0, 1.0)

    # =========================================================================
    # 4. CONCAVE MOISTURE & PUDDLE BASINS + R7.1 ARCHITECTURAL GROUND-SEAM DRIP-LINE (TrackFlow.B & UsageMap)
    # =========================================================================
    d_trough = np.hypot(lx - 3.2, ly - 15.2)
    trough_splash = (1.0 - smoothstep(0.8, 2.9, d_trough)) * 0.68
    rut_puddle = rut_total * smoothstep(0.46, 0.78, 1.0 - n_macro) * (1.0 - smoothstep(0.10, 0.24, slope)) * 0.62

    # Worker Shelter exact rotated OBB distance (WS_XY=(-17.0, 12.4), yaw=-68 deg, body hx=3.50, hy=3.90 m)
    r_ws = math.radians(68.0)
    ca_ws, sa_ws = math.cos(r_ws), math.sin(r_ws)
    dx_ws, dy_ws = lx + 17.0, ly - 12.4
    bx_ws = dx_ws * ca_ws - dy_ws * sa_ws
    by_ws = dx_ws * sa_ws + dy_ws * ca_ws
    qx_ws = np.abs(bx_ws) - 3.50
    qy_ws = np.abs(by_ws) - 3.90
    sd_ws = np.hypot(np.maximum(qx_ws, 0.0), np.maximum(qy_ws, 0.0)) + np.minimum(np.maximum(qx_ws, qy_ws), 0.0)
    # Stone chimney plinth box (-3.95, +0.42, hx=0.55, hy=0.95) & front stoop box (0, +4.90, hx=1.35, hy=0.90)
    qx_ch = np.abs(bx_ws + 3.95) - 0.55
    qy_ch = np.abs(by_ws - 0.42) - 0.95
    sd_ch = np.hypot(np.maximum(qx_ch, 0.0), np.maximum(qy_ch, 0.0)) + np.minimum(np.maximum(qx_ch, qy_ch), 0.0)
    qx_st = np.abs(bx_ws) - 1.38
    qy_st = np.abs(by_ws - 4.90) - 0.92
    sd_st = np.hypot(np.maximum(qx_st, 0.0), np.maximum(qy_st, 0.0)) + np.minimum(np.maximum(qx_st, qy_st), 0.0)
    sd_bldg = np.minimum(np.minimum(sd_ws, sd_ch), sd_st)

    # Organic roof-eave rainwater drip-line & foundation damp-earth shadow collar (0..1.35 m outside plinth!)
    sd_j = sd_bldg + (n_med - 0.5) * 0.52 + (n_fine - 0.5) * 0.24
    eave_collar = (1.0 - smoothstep(0.10, 1.35, np.abs(sd_j - 0.18))) * np.clip(0.62 + 0.48 * n_fine, 0.25, 1.0)
    # Exclude bright front stoop approach so front steps keep warm compacted boot-earth contrast
    stoop_front = np.exp(-((bx_ws / 1.45) ** 2 + ((by_ws - 6.05) / 1.05) ** 2))
    eave_damp = np.clip(eave_collar * (1.0 - 0.55 * stoop_front), 0.0, 1.0)
    chim_ash = (1.0 - smoothstep(0.15, 2.15 + (n_med - 0.5) * 0.65, sd_ch)) * np.clip(0.55 + 0.55 * n_fine, 0.2, 1.0)

    # Subtle damp-earth grounding under Tally Booth (-9.6, 17.4), SW Tent (-15.4, -3.4) & new SE/Back fence lines
    d_tb = np.hypot(lx_w + 9.6, ly_w - 17.4)
    tb_collar = (1.0 - smoothstep(0.5, 2.2, d_tb)) * 0.42
    d_tent = np.hypot(lx_w + 15.4, ly_w + 3.4)
    tent_collar = (1.0 - smoothstep(0.8, 2.8, d_tent)) * 0.46
    d_f1, _, _, _ = polyline_fields(lx, ly, [(-18.6, 4.2), (-23.6, 5.6), (-23.4, 18.4), (-9.2, 19.8)])
    fence_collar = (1.0 - smoothstep(0.15, 0.95 + (n_fine - 0.5) * 0.4, d_f1)) * 0.36

    # Fuse architectural contact staining into soot (dark loam/grime), hardpan & moist!
    soot = np.clip(np.maximum.reduce([soot, eave_damp * 0.48, chim_ash * 0.66, tb_collar * 0.40, tent_collar * 0.45, fence_collar * 0.42]), 0.0, 1.0)
    hardpan = np.clip(np.maximum(hardpan * (1.0 - 0.52 * eave_damp), stoop_front * 0.72), 0.0, 1.0)
    moist = np.clip(np.maximum.reduce([
        sump_wet * 0.96, trough_splash, rut_puddle,
        concav * 0.46 * (1.0 - 0.5 * hardpan),
        eave_damp * 0.56, chim_ash * 0.34, tb_collar * 0.32, fence_collar * 0.34,
    ]), 0.0, 1.0)

    # Save 1024x1024 RGBA maps
    usage_rgba = np.stack([hardpan, rut_total, soot, ore_dust], axis=-1)
    flow_rgba = np.stack([best_tx * 0.5 + 0.5, best_ty * 0.5 + 0.5, moist, np.clip(n_macro, 0.0, 1.0)], axis=-1)

    p_usage = OUT_DIR / "T_IM_UsageWearMap.png"
    p_flow = OUT_DIR / "T_IM_TrackFlowMap.png"
    Image.fromarray(np.rint(usage_rgba * 255.0).clip(0, 255).astype(np.uint8)).save(p_usage)
    Image.fromarray(np.rint(flow_rgba * 255.0).clip(0, 255).astype(np.uint8)).save(p_flow)

    # Also export 256x256 exact visible WorkGround height offset (cm above Landscape, >=0) so UE Python dressing
    # seats perimeter fences, stumps, ferns & foundation cobbles to 0.1 cm accuracy (ZERO floating outside yard!)
    zm_png = np.array(Image.open(TER_DIR / "T_IM_GroundZoneMask.png").convert("RGBA"), dtype=np.float32) / 255.0
    zm_256 = zm_png[2::4, 2::4, 0]  # 256x256 cell centers over [-32..+32 m]
    a_sm = np.clip((zm_256 - 0.14) / 0.52, 0.0, 1.0)
    a_sm = a_sm * a_sm * (3.0 - 2.0 * a_sm)
    wg_off_cm = (-10.5 * (1.0 - a_sm) + 7.5 * a_sm).astype(np.float32)
    # Zero outside the 56x56 m WorkGround mesh [-28..+28 m]
    g256 = (np.arange(256, dtype=np.float32) + 0.5) / 256.0 * 64.0 - 32.0
    gy256, gx256 = np.meshgrid(g256, g256, indexing="ij")
    in_mesh = (np.abs(gx256) <= 28.0) & (np.abs(gy256) <= 28.0)
    vis_off_cm = np.where(in_mesh, np.maximum(0.0, wg_off_cm), 0.0).astype("<f4")
    vis_off_cm.tofile(OUT_DIR / "workground_vis_offset_cm.f32")

    stats = {
        "usage_map": str(p_usage),
        "flow_map": str(p_flow),
        "hardpan_mean": round(float(hardpan.mean()), 4),
        "rut_cov_pct": round(float((rut_total > 0.15).mean() * 100.0), 2),
        "soot_cov_pct": round(float((soot > 0.20).mean() * 100.0), 2),
        "ore_dust_cov_pct": round(float((ore_dust > 0.20).mean() * 100.0), 2),
        "moist_cov_pct": round(float((moist > 0.25).mean() * 100.0), 2),
    }
    print("IRON_MINE_USAGE_MAPS_R4_OK:", json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
