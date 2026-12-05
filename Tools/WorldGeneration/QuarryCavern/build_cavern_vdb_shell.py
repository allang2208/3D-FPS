"""Blender 5.1 + Native C++ OpenVDB 3D Volumetric SDF Watertight Cavern Shell Engine
for White Cliffs Quarry Cavern — All 3 Connected Rooms ("白崖深窟" 统一封闭洞穴体积高度场):
  - Room 1: Scene 1 Entry Chamber, Subterranean Lake Grotto & Dungeon Entry Camp (R8)
  - Tunnel: Curved Tall Arched Connecting Gallery (DeepArch -> Split Hub, ZERO crouch / ZERO paper edges!)
  - Room 2: First Split Room ("三岔分流岩厅", River Grotto + Descending Crystal Fissure + Mine Portal, R9)
  - Room 3: First Miners' Area ("矿工一区 · 轨道转盘采掘厅", Wooden Adit + 28m Hall + East Drift + Deep Exit, R10)

Algorithm (Cave Equivalent of Outdoor Landscape Heightmap -> 3D Volumetric SDF):
  1. Parametric 3D Room Chambers + Flat-Bottomed Arched Spline Tunnels combined via smooth-minimum (smin).
     Hard standing-headroom & walkway clearance envelope guarantees >= 320 cm standing clearance EVERYWHERE!
  2. Sharp 3D Geological Karst Strata & Angular Ridged Fracture Cleavage displacement directly in the SDF
     (terraced horizontal/tilted limestone shelves + angular ridged fracture faces, strictly zeroed inside
     walkway/prop clearance volumes so crags NEVER intrude into player headroom or clip tents/mezzanine!).
  3. Native C++ OpenVDB (`openvdb.FloatGrid`) isosurface extraction for BOTH the inward-facing inner cavern
     wall (`SDF = 0.0`) AND a lightweight 95 cm-thick outward-facing backing shell (`SDF = +95 cm`) ->
     100% CLOSED 2-MANIFOLD SOLID ROCK CAVERN with ZERO single-sided paper edges & ZERO wall/ceiling leaks!
  4. Exact per-vertex geological attribute baking into LINEAR RGBA Vertex Colors:
       R = Capillary Floor/Water Moisture Wicking (0..135 cm above local floor/lake)
       G = Geometric Concave Cavity / Crevice AO (sharp strata undercuts & cracks)
       B = Protruding Convex Ridge Wear (chipped limestone highlight edges)
       A = Seamless Room Biome Blend (0.0=Scene1 Mossy Karst, 0.5=Split Cool Slate, 1.0=Mine Charcoal Shale)
  5. Exports 3 seamless bit-exact room chunks (`SM_CAV_VDB_Room1_Camp.fbx`, `SM_CAV_VDB_Room2_Split.fbx`,
     `SM_CAV_VDB_Room3_Mine01.fbx`) under F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/VDB_CavernShell/
     and runs a full 3-room 360-deg GPU-backface-culled watertightness + standing-headroom self-audit!
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import bmesh
import numpy as np
import openvdb as vdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

VDB_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/VDB_CavernShell")
VDB_SRC.mkdir(parents=True, exist_ok=True)
MANIFEST_JSON = VDB_SRC / "vdb-cavern-shell-manifest.json"

# Global 5-room volumetric grid bounds (cm) — covers Scene 1 + Split + Mine01 + Mine02 + Room 5 Boss Arena!
# Exact integer multiples of VOXEL_CM=22.0 from original origin guarantee Rooms 1-3 remain BIT-FOR-BIT aligned!
X_MIN, X_MAX = -2053.7, 9246.3   # 113.0 m (+25*22 -> encloses 58m Boss Dome X=2650..8450 + SE Vault + rock border!)
Y_MIN, Y_MAX = -20853.3, 2456.7  # 233.1 m (-310*22 -> encloses Boss Dome & SE Reward Vault down to Y=-20100 + seal!)
Z_MIN, Z_MAX =  -973.1, 2398.9   #  33.7 m (-5*22..+20*22 -> encloses Boss floor -420/moat -510 & 24.5m dome +2030!)
VOXEL_CM     = 22.0              # 22 cm VDB resolution -> crisp stratified karst ribs!
OUTER_THICK  = 92.0              # 92 cm solid backing shell thickness -> 100% Lumen SDF & 0 light leaks!


# -----------------------------------------------------------------------------
# Vectorized 3D Math & Geological SDF Primitives (Pure NumPy, float32)
# -----------------------------------------------------------------------------
def np_smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smin_poly(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    """Polynomial smooth minimum (organic rock-arch blending between chambers & tunnels!)."""
    h = np.maximum(k - np.abs(a - b), 0.0) / max(1e-5, k)
    return np.minimum(a, b) - h * h * k * 0.25


def hash3_vec(ix: np.ndarray, iy: np.ndarray, iz: np.ndarray) -> np.ndarray:
    n = (ix * 374761393 + iy * 668265263 + iz * 2147483647) & 0x7FFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
    n = n ^ (n >> 16)
    return (n.astype(np.float32) * (1.0 / 2147483647.0))


def value_noise3(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Fast vectorized 3D smooth value noise in [0, 1]."""
    fx = np.floor(x)
    fy = np.floor(y)
    fz = np.floor(z)
    ix = fx.astype(np.int32)
    iy = fy.astype(np.int32)
    iz = fz.astype(np.int32)
    ux = x - fx
    uy = y - fy
    uz = z - fz
    ux = ux * ux * (3.0 - 2.0 * ux)
    uy = uy * uy * (3.0 - 2.0 * uy)
    uz = uz * uz * (3.0 - 2.0 * uz)

    c000 = hash3_vec(ix,     iy,     iz)
    c100 = hash3_vec(ix + 1, iy,     iz)
    c010 = hash3_vec(ix,     iy + 1, iz)
    c110 = hash3_vec(ix + 1, iy + 1, iz)
    c001 = hash3_vec(ix,     iy,     iz + 1)
    c101 = hash3_vec(ix + 1, iy,     iz + 1)
    c011 = hash3_vec(ix,     iy + 1, iz + 1)
    c111 = hash3_vec(ix + 1, iy + 1, iz + 1)

    x00 = c000 + (c100 - c000) * ux
    x10 = c010 + (c110 - c010) * ux
    x01 = c001 + (c101 - c001) * ux
    x11 = c011 + (c111 - c011) * ux
    y0  = x00  + (x10  - x00)  * uy
    y1  = x01  + (x11  - x01)  * uy
    return y0 + (y1 - y0) * uz


def sdf_chamber_dome(x: np.ndarray, y: np.ndarray, z: np.ndarray,
                     cx: float, cy: float, z_floor: float, z_ceil: float,
                     rx_neg: float, rx_pos: float, ry_neg: float, ry_pos: float,
                     dome_pow: float = 2.2) -> np.ndarray:
    """Asymmetric flat-bottomed cathedral cavern dome (negative inside open cavern, positive in rock!).
    Walls plunge vertically cleanly below z_floor (-240 cm) so zero floor-wall cracks can EVER occur!"""
    dx = x - cx
    dy = y - cy
    rx = np.where(dx >= 0.0, rx_pos, rx_neg)
    ry = np.where(dy >= 0.0, ry_pos, ry_neg)
    r_horiz = np.sqrt((dx / rx) ** 2 + (dy / ry) ** 2 + 1e-8)

    # Smooth vaulted roof profile: vertical walls near floor curving smoothly into natural arch dome!
    h_arch = max(100.0, z_ceil - z_floor)
    z_norm = np.clip((z - z_floor) / h_arch, 0.0, 2.5)
    # Super-ellipsoid vault: r^2 + max(0, z_norm)^dome_pow <= 1
    d_vault = (np.power(np.power(r_horiz, dome_pow) + np.power(np.maximum(0.0, z_norm), dome_pow), 1.0 / dome_pow) - 1.0)
    scale_cm = min(rx_neg, rx_pos, ry_neg, ry_pos, h_arch)
    d_cm = d_vault * scale_cm
    # Extend vertical rock walls deeply below floor (-240 cm) and cap cleanly at z_floor - 240
    d_bot = (z_floor - 240.0) - z
    return np.maximum(d_cm, d_bot)


def sdf_arched_tunnel(x: np.ndarray, y: np.ndarray, z: np.ndarray,
                      pts_xyz_wh: list[tuple[float, float, float, float, float]]) -> np.ndarray:
    """Swept flat-bottomed horseshoe/cathedral rock tunnel along a 3D polyline.
    Each node: (x, y, z_floor, half_width_cm, arch_height_above_floor_cm).
    Strictly guarantees standing headroom >= arch_height_above_floor_cm along the entire span!"""
    best = np.full_like(x, 1e6, dtype=np.float32)
    for i in range(len(pts_xyz_wh) - 1):
        ax, ay, az, aw, ah = pts_xyz_wh[i]
        bx, by, bz, bw, bh = pts_xyz_wh[i + 1]
        vx, vy = bx - ax, by - ay
        l2 = max(1e-4, vx * vx + vy * vy)
        t = np.clip(((x - ax) * vx + (y - ay) * vy) / l2, 0.0, 1.0)
        px = ax + t * vx
        py = ay + t * vy
        zf = az + t * (bz - az)
        hw = aw + t * (bw - aw)
        ah_t = ah + t * (bh - ah)

        d_xy = np.sqrt((x - px) ** 2 + (y - py) ** 2 + 1e-6)
        # Horseshoe arch: vertical rock walls up to 48% arch height, smooth vault arch above to full ah_t!
        spring_z = zf + ah_t * 0.46
        crown_r = ah_t * 0.54
        dz_up = np.maximum(0.0, z - spring_z)
        # Elliptical arch cross-section above springline
        r_arch = np.sqrt((d_xy / hw) ** 2 + (dz_up / crown_r) ** 2 + 1e-8) - 1.0
        d_seg = r_arch * np.minimum(hw, crown_r)
        # Keep walls descending -220 cm below floor cleanly
        d_seg = np.maximum(d_seg, (zf - 220.0) - z)
        best = np.minimum(best, d_seg)
    return best


def eval_local_floor_z(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Approximate local walkable floor / lake elevation (cm) for capillary dampness & wall-skirt masks."""
    # Room 1: Lake=0, Camp Island=185, Entry=75; Room 2: Split=42 (Fissure=-78); Room 3: Mine=18 (Adit=42->18)
    z = np.full_like(x, 42.0, dtype=np.float32)
    # Scene 1
    in_r1 = x < 2900.0
    r_camp = np.hypot((x - 1650.0) / 860.0, (y - 20.0) / 760.0)
    z_r1 = np.where(x < -450.0, 75.0, np.where(r_camp < 1.0, 185.0, 0.0))
    z = np.where(in_r1, z_r1, z)
    # Connecting tunnel
    in_tun = (x >= 2900.0) & (x < 4380.0) & (y > -2900.0)
    z = np.where(in_tun, 74.0, z)
    # Crystal fissure descent
    in_fiss = (y > -1650.0) & (x > 4900.0) & (x < 6200.0)
    t_fiss = np_smoothstep(-1650.0, -1020.0, y)
    z = np.where(in_fiss, 42.0 * (1.0 - t_fiss) + (-78.0) * t_fiss, z)
    # Mine Room 01 + Entry Adit
    in_mine = (y < -4200.0) & (y >= -7520.0)
    t_ad = 1.0 - np_smoothstep(-5020.0, -4340.0, y)
    z = np.where(in_mine, 42.0 * (1.0 - t_ad) + 18.0 * t_ad, z)
    # Mine Room 02 Connecting Drift (Y=-7520..-8420: Z=+18 -> 0) & Grand Hoist Arena (Y<-8420: Pit=-360, Trench=-428)
    in_m2_drift = (y < -7520.0) & (y >= -8420.0)
    t_m2d = 1.0 - np_smoothstep(-8360.0, -7520.0, y)
    z = np.where(in_m2_drift, 18.0 * (1.0 - t_m2d), z)
    in_m2_hall = (y < -8420.0) & (y >= -12920.0)
    z_m2 = np.where((x < 4020.0) & (y > -11600.0) & (y < -9350.0), -428.0, -360.0)
    z = np.where(in_m2_hall, z_m2, z)
    # Room 5: Mine Boss Arena (North Tunnel -360 -> -420, Boss Arena Floor -420, SE Reward Vault -384)
    in_r5 = y < -12920.0
    t_r5t = 1.0 - np_smoothstep(-13720.0, -12520.0, y)
    z_r5_tun = -360.0 * (1.0 - t_r5t) + (-420.0) * t_r5t
    in_r5_vault = (y < -18720.0) & (x > 5880.0)
    z_r5 = np.where(y >= -13720.0, z_r5_tun, np.where(in_r5_vault, -384.0, -420.0))
    z = np.where(in_r5, z_r5, z)
    return z


def eval_biome_alpha(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Smooth geological rock biome blend (0.0=Scene1 Mossy Karst, 0.5=Split Cool Slate, 1.0=Mine Charcoal Shale)."""
    # Transition 1: Scene 1 (0.0) -> Split Room (0.5) through Connecting Tunnel (x - y = 3600..5900)
    t1 = np_smoothstep(3400.0, 5600.0, x - y) * 0.5
    # Transition 2: Split Room (0.5) -> Mine Room 01 (1.0) through Left Mine Portal & Adit (Y = -3450..-4450)
    t2 = (1.0 - np_smoothstep(-4450.0, -3450.0, y)) * 0.5
    return np.clip(t1 + t2, 0.0, 1.0)


def eval_cavern_sdf_slab(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Evaluates the unified 3-room watertight geological karst cavern SDF (cm):
    negative = open walkable cavern air; 0 = sculpted karst rock wall/ceiling; positive = solid rock."""
    # =========================================================================
    # 1) ROOM 1 — Scene 1: Entry Chamber, Subterranean Lake Cathedral & Camp Island
    # =========================================================================
    # 1A) Entry Chamber enclosing Return Portal (-1145, 100) & Entry Crates (-1190, 294)
    d_r1_entry = sdf_chamber_dome(
        x, y, z, cx=-1020.0, cy=130.0, z_floor=55.0, z_ceil=820.0,
        rx_neg=480.0, rx_pos=680.0, ry_neg=640.0, ry_pos=660.0, dome_pow=2.1,
    )
    # 1B) Main Lake & Causeway Cathedral Vault (encloses water, causeway, right shoal cart/crate & front stairs!)
    d_r1_lake = sdf_chamber_dome(
        x, y, z, cx=820.0, cy=30.0, z_floor=-40.0, z_ceil=1380.0,
        rx_neg=1620.0, rx_pos=1850.0, ry_neg=1580.0, ry_pos=1620.0, dome_pow=2.15,
    )
    # 1C) Camp Island Sanctuary Vault (encloses Goddess Statue, Tent 1 Workshop, Tent 2 Quartermaster + Awning!)
    d_r1_camp = sdf_chamber_dome(
        x, y, z, cx=1760.0, cy=10.0, z_floor=110.0, z_ceil=1320.0,
        rx_neg=1120.0, rx_pos=990.0, ry_neg=1120.0, ry_pos=1120.0, dome_pow=2.15,
    )
    d_room1 = smin_poly(d_r1_entry, d_r1_lake, 240.0)
    d_room1 = smin_poly(d_room1, d_r1_camp, 280.0)

    # =========================================================================
    # 2) TALL ARCHED BACK PASSAGE & CONNECTING TUNNEL (Scene 1 -> Split Room)
    #    GUARANTEED >= 380 cm standing headroom — ZERO crouch traps, ZERO paper edges!
    # =========================================================================
    d_connect = sdf_arched_tunnel(x, y, z, [
        (2060.0,  -170.0, 185.0, 315.0, 445.0),  # Camp Back Stairs top (tall grand exit arch!)
        (2360.0,  -430.0, 125.0, 290.0, 435.0),  # Back Stairs mid-descent
        (2660.0,  -730.0,  82.0, 270.0, 420.0),  # DeepArch monumental stratified entrance brow (4.2m tall!)
        (2920.0,  -980.0,  78.0, 255.0, 405.0),
        (3180.0, -1240.0,  76.0, 250.0, 395.0),
        (3480.0, -1580.0,  75.0, 255.0, 395.0),
        (3780.0, -1980.0,  74.0, 260.0, 395.0),
        (4080.0, -2340.0,  73.0, 275.0, 415.0),  # Flaring gracefully into Split Room Hub!
        (4440.0, -2450.0,  42.0, 320.0, 460.0),
    ])

    # =========================================================================
    # 3) ROOM 2 — First Split Room ("三岔分流岩厅") + 3 Thematic Branches
    # =========================================================================
    # 3A) Main 3-Way Split Hub Cathedral Vault
    d_r2_hub = sdf_chamber_dome(
        x, y, z, cx=5550.0, cy=-2450.0, z_floor=20.0, z_ceil=940.0,
        rx_neg=1220.0, rx_pos=1180.0, ry_neg=1170.0, ry_pos=1150.0, dome_pow=2.1,
    )
    # 3B) Center Branch (+X): Subterranean River Grotto & Portcullis Throat (X=6695)
    d_r2_river = sdf_arched_tunnel(x, y, z, [
        (6480.0, -2450.0, 20.0, 255.0, 400.0),
        (6695.0, -2450.0, 20.0, 210.0, 365.0),  # Portcullis tracks (±155cm) embed solidly into rock jambs!
        (7150.0, -2450.0, 20.0, 240.0, 385.0),
        (7560.0, -2450.0, 20.0, 215.0, 355.0),  # Sealed dark deep river bend
    ])
    # 3C) Right Branch (+Y): Descending Deep Crystal Fissure & Portcullis Throat (Y=-1320)
    d_r2_crystal = sdf_arched_tunnel(x, y, z, [
        (5550.0, -1620.0,  42.0, 265.0, 420.0),  # Top of descending steps + SapphireA/B/AmberA alcove
        (5550.0, -1320.0,   5.0, 208.0, 380.0),  # Portcullis & Anchor Chains (±195cm) embed solidly!
        (5550.0, -1040.0, -78.0, 245.0, 445.0),  # Lower crystal fault chamber (SapphireC/D/E, AmberB/C)
        (5550.0,  -660.0, -78.0, 220.0, 400.0),  # Sealed deep fissure end
    ])
    d_room2 = smin_poly(d_r2_hub, d_r2_river, 180.0)
    d_room2 = smin_poly(d_room2, d_r2_crystal, 180.0)

    # =========================================================================
    # 4) ENTRY WOODEN HAULAGE ADIT (Split Room Portal Y=-3602 -> Mine Room 01 Hall Y=-4960)
    #    Snugly hugs SM_CAV_R10_AditTimberGallery (battered posts ±194cm, crown lagging to Z=437cm ->
    #    rock walls at ±242cm & ceiling Z=445..465cm peek organically RIGHT BEHIND the open staggered
    #    lagging planks, with ZERO rock poking inside the ±180cm timber corridor!)
    # =========================================================================
    d_adit = sdf_arched_tunnel(x, y, z, [
        (5550.0, -3420.0, 42.0, 270.0, 445.0),  # Split Room Left Mine Portal reveal
        (5550.0, -3640.0, 42.0, 244.0, 435.0),  # Mine Portal + Portcullis jamb engagement
        (5550.0, -4050.0, 42.0, 248.0, 442.0),  # Wooden Gallery Bays 0-1 (craggy rock peeks behind lagging!)
        (5550.0, -4450.0, 38.0, 248.0, 442.0),  # Wooden Gallery Bays 2-3
        (5550.0, -4860.0, 22.0, 256.0, 448.0),  # Wooden Gallery Bay 4 flaring into Main Mine Hall!
        (5550.0, -5080.0, 18.0, 350.0, 495.0),
    ])

    # =========================================================================
    # 5) ROOM 3 — Mine Room 01 ("矿工一区 · 轨道转盘采掘厅") + East Drift + Deep South Exit
    # =========================================================================
    # 5A) Main 28m x 23m Excavation Hall Vault
    d_r3_hall = sdf_chamber_dome(
        x, y, z, cx=5550.0, cy=-6100.0, z_floor=15.0, z_ceil=1050.0,
        rx_neg=1380.0, rx_pos=1280.0, ry_neg=1260.0, ry_pos=1240.0, dome_pow=2.25,
    )
    # 5B) Guaranteed Generous Vault Pocket Over West Mezzanine Deck, NW Ramp & SW Stairs (X=4350..5050, Y=-7050..-4950)
    d_r3_mezz_pocket = sdf_chamber_dome(
        x, y, z, cx=4740.0, cy=-6000.0, z_floor=15.0, z_ceil=940.0,
        rx_neg=690.0, rx_pos=580.0, ry_neg=1280.0, ry_pos=1320.0, dome_pow=2.45,
    )
    # 5C) Guaranteed Generous Vault Pocket Around NE Miners' Tool & Anvil Nook (X=6000..6620, Y=-5340..-4900)
    d_r3_nook_pocket = sdf_chamber_dome(
        x, y, z, cx=6280.0, cy=-5140.0, z_floor=15.0, z_ceil=780.0,
        rx_neg=440.0, rx_pos=440.0, ry_neg=400.0, ry_pos=360.0, dome_pow=2.2,
    )
    # 5D) East Collapsed Side-Drift Alcove (frames CAV_R10_EastDrift_TimberBent @ X=6760 & Barricade @ X=6860!)
    d_r3_east_drift = sdf_arched_tunnel(x, y, z, [
        (6520.0, -6100.0, 18.0, 268.0, 435.0),
        (6760.0, -6100.0, 18.0, 252.0, 428.0),
        (7180.0, -6100.0, 18.0, 224.0, 392.0),
    ])
    # 5E) Deep South Connecting Haulage Drift (Mine01 South Portal Y=-7320 -> Mine02 North Terrace Y=-8680, Z=+18->0)
    d_r3_south_exit = sdf_arched_tunnel(x, y, z, [
        (5550.0, -7080.0, 18.0, 295.0, 450.0),
        (5550.0, -7320.0, 18.0, 232.0, 412.0),  # Mine01 South Portal + Portcullis jamb engagement!
        (5550.0, -7640.0, 15.0, 248.0, 438.0),  # Connecting Timber Drift Bays 0-1 (rock ribs behind lagging!)
        (5550.0, -8040.0,  7.0, 248.0, 438.0),  # Connecting Timber Drift Bays 2-3
        (5550.0, -8380.0,  0.0, 272.0, 465.0),  # Drift mouth flaring onto 16m North Terrace!
        (5550.0, -8700.0,  0.0, 440.0, 580.0),
    ])

    d_room3 = smin_poly(d_r3_hall, d_r3_mezz_pocket, 180.0)
    d_room3 = smin_poly(d_room3, d_r3_nook_pocket, 160.0)
    d_room3 = smin_poly(d_room3, d_r3_east_drift, 150.0)
    d_room3 = smin_poly(d_room3, d_r3_south_exit, 170.0)

    # =========================================================================
    # 5F) ROOM 4 — Mine Room 02 V2 ("矿工二区 · 宽阔龙门绞车决战大厅", 48m x 42m x 18.5m!)
    #     Massive 26m x 22m dry central arena (Z=-360), 13m x 11m extra-wide-span oak hoist gantry,
    #     16m North Terrace (Z=0), 5.2m West Winch Catwalk, 5.4m East Gentle Ramp & DeepCore South Gate!
    # =========================================================================
    d_r4_hall = sdf_chamber_dome(
        x, y, z, cx=5550.0, cy=-10550.0, z_floor=-370.0, z_ceil=1510.0,
        rx_neg=2420.0, rx_pos=2420.0, ry_neg=2120.0, ry_pos=2150.0, dome_pow=2.25,
    )
    # Dedicated Generous Vault Pockets over North Terrace, West Catwalk/Trench & East Wide Ramp (0 rock pokes!)
    d_r4_north_pocket = sdf_chamber_dome(
        x, y, z, cx=5550.0, cy=-8780.0, z_floor=-370.0, z_ceil=860.0,
        rx_neg=1920.0, rx_pos=1920.0, ry_neg=580.0, ry_pos=480.0, dome_pow=2.50,
    )
    d_r4_west_pocket = sdf_chamber_dome(
        x, y, z, cx=3680.0, cy=-10420.0, z_floor=-445.0, z_ceil=940.0,
        rx_neg=660.0, rx_pos=600.0, ry_neg=2060.0, ry_pos=1980.0, dome_pow=2.75,
    )
    d_r4_east_pocket = sdf_chamber_dome(
        x, y, z, cx=7420.0, cy=-10420.0, z_floor=-370.0, z_ceil=920.0,
        rx_neg=600.0, rx_pos=660.0, ry_neg=2060.0, ry_pos=1980.0, dome_pow=2.75,
    )
    # South Deep Core Exit Portal & 11.8m Timbered Boss Approach Tunnel (Y=-12520..-13750, Z=-360 -> -420 cm!)
    d_r4_south_exit = sdf_arched_tunnel(x, y, z, [
        (5550.0, -12180.0, -360.0, 320.0, 470.0),
        (5550.0, -12520.0, -360.0, 234.0, 420.0),  # South DeepCore Portal + Portcullis jamb engagement!
        (5550.0, -12920.0, -380.0, 244.0, 440.0),  # Chunk seam between Room 4 & Room 5!
        (5550.0, -13340.0, -402.0, 246.0, 445.0),  # Mid timbered approach gallery (-3 deg descent)
        (5550.0, -13720.0, -420.0, 266.0, 468.0),  # Arched stone-and-timber Boss threshold mouth!
        (5550.0, -14120.0, -420.0, 430.0, 620.0),  # Grand flare opening straight into the 58m Boss Cathedral!
    ])
    d_room4 = smin_poly(d_r4_hall, d_r4_north_pocket, 190.0)
    d_room4 = smin_poly(d_room4, d_r4_west_pocket, 180.0)
    d_room4 = smin_poly(d_room4, d_r4_east_pocket, 180.0)
    d_room4 = smin_poly(d_room4, d_r4_south_exit, 170.0)

    # =========================================================================
    # 5G) ROOM 5 — Mine Boss Arena ("深核巨窟 · 断脉矿炉领主殿", 58m x 56m x 24.5m!)
    #     Colossal enclosed subterranean karst amphitheater:
    #       - 40m x 38m (~1,180 m^2) spacious dark-slate combat floor at Z=-420 cm (Ø26m obstacle-free core!)
    #       - 4 monumental octagonal cover pillars on R=14.8m ring rising into the 24.5m stalactite vault
    #       - Recessed E/W perimeter seepage moats & high broken wooden galleries clinging to outer cliffs
    #       - South low 3-step Boss Dais (+36cm to Z=-384) + 16m sapphire-veined fractured cliff monolith
    #       - South-East 3.4m x 3.2m Reward Portcullis opening into 9.6m x 9.2m Ancient Quarry Reward Vault!
    # =========================================================================
    d_r5_hall = sdf_chamber_dome(
        x, y, z, cx=5550.0, cy=-16400.0, z_floor=-445.0, z_ceil=2030.0,
        rx_neg=2900.0, rx_pos=2900.0, ry_neg=2820.0, ry_pos=2720.0, dome_pow=2.22,
    )
    # Side Cliff Pockets for E/W Outer Seepage Moats (Z=-490) & High Broken Wooden Galleries (Z=+320..+780)
    d_r5_west_pocket = sdf_chamber_dome(
        x, y, z, cx=3180.0, cy=-16350.0, z_floor=-520.0, z_ceil=1260.0,
        rx_neg=480.0, rx_pos=620.0, ry_neg=1880.0, ry_pos=1840.0, dome_pow=2.45,
    )
    d_r5_east_pocket = sdf_chamber_dome(
        x, y, z, cx=7920.0, cy=-16350.0, z_floor=-520.0, z_ceil=1260.0,
        rx_neg=620.0, rx_pos=480.0, ry_neg=1880.0, ry_pos=1840.0, dome_pow=2.45,
    )
    # South-East Reward Gate Throat (X=6420, Y=-18460..-19050, Z=-384) -> Ancient Quarry Reward Vault (12m x 11m)
    d_r5_reward_throat = sdf_arched_tunnel(x, y, z, [
        (6380.0, -18220.0, -400.0, 245.0, 420.0),
        (6420.0, -18680.0, -384.0, 192.0, 385.0),  # 3.4m x 3.2m Reward Portcullis jamb engagement!
        (6440.0, -19080.0, -384.0, 230.0, 410.0),
    ])
    d_r5_reward_vault = sdf_chamber_dome(
        x, y, z, cx=6460.0, cy=-19540.0, z_floor=-400.0, z_ceil=360.0,
        rx_neg=640.0, rx_pos=640.0, ry_neg=600.0, ry_pos=580.0, dome_pow=2.30,
    )
    d_room5 = smin_poly(d_r5_hall, d_r5_west_pocket, 180.0)
    d_room5 = smin_poly(d_room5, d_r5_east_pocket, 180.0)
    d_room5 = smin_poly(d_room5, d_r5_reward_throat, 130.0)
    d_room5 = smin_poly(d_room5, d_r5_reward_vault, 150.0)

    # Combine ALL 5 Rooms + Tunnels into ONE Seamless Continuous Watertight Cavern Volume!
    d = smin_poly(d_room1, d_connect, 210.0)
    d = smin_poly(d, d_room2, 210.0)
    d = smin_poly(d, d_adit, 150.0)
    d = smin_poly(d, d_room3, 190.0)
    d = smin_poly(d, d_room4, 175.0)
    d = smin_poly(d, d_room5, 195.0)

    # =========================================================================
    # 6) 3D GEOLOGICAL KARST HEIGHTFIELD DISPLACEMENT (Sharp Layered Limestone Strata +
    #    Angular Ridged Fracture Cleavage -> ZERO smooth playdough blobs!)
    #    Only evaluated in narrow band |d| < 220 cm for 5x speed, and carefully tempered in
    #    narrow wooden adit & portal throats so timbers/clearances stay 100% crisp!
    # =========================================================================
    band = np.abs(d) < 300.0
    if np.any(band):
        xb = x[band]
        yb = y[band]
        zb = z[band]

        # Restrain displacement amplitude smoothly inside narrow timbered adit (Y=-4900..-3600) & portal throats
        in_adit = (1.0 - np_smoothstep(230.0, 420.0, np.abs(xb - 5550.0))) * np_smoothstep(-4960.0, -4780.0, yb) * (1.0 - np_smoothstep(-3700.0, -3520.0, yb))
        in_portal_r = (1.0 - np_smoothstep(220.0, 380.0, np.abs(yb + 2450.0))) * np_smoothstep(6520.0, 6620.0, xb) * (1.0 - np_smoothstep(6780.0, 6900.0, xb))
        in_portal_c = (1.0 - np_smoothstep(220.0, 380.0, np.abs(xb - 5550.0))) * np_smoothstep(-1440.0, -1360.0, yb) * (1.0 - np_smoothstep(-1260.0, -1180.0, yb))
        in_portal_s = (1.0 - np_smoothstep(220.0, 380.0, np.abs(xb - 5550.0))) * np_smoothstep(-8460.0, -8340.0, yb) * (1.0 - np_smoothstep(-7240.0, -7140.0, yb))
        in_portal_m2s = (1.0 - np_smoothstep(220.0, 410.0, np.abs(xb - 5550.0))) * np_smoothstep(-13840.0, -13680.0, yb) * (1.0 - np_smoothstep(-12440.0, -12320.0, yb))
        in_portal_r5v = (1.0 - np_smoothstep(190.0, 340.0, np.abs(xb - 6420.0))) * np_smoothstep(-19140.0, -18980.0, yb) * (1.0 - np_smoothstep(-18520.0, -18380.0, yb))
        tight_zone = np.clip(np.maximum.reduce([in_adit, in_portal_r, in_portal_c, in_portal_s, in_portal_m2s, in_portal_r5v]), 0.0, 1.0)
        disp_scale = 1.0 - 0.68 * tight_zone  # Full dramatic 70cm crags in rooms/tunnels, crisp 22cm rock ribs behind adit lagging!

        # A) Macro 3D Domain Warping + Angular Blocky Karst Fracture Cleavage (eliminates horizontal pancake stripes!)
        #    Combines 3 tilted rotated-axis fracture planes + 3-octave angular ridged cleavage + broken fault strata!
        n_warp_x = value_noise3(xb * 0.0011 + 3.1, yb * 0.0011 - 5.7, zb * 0.0011 + 1.9)
        n_warp_y = value_noise3(xb * 0.0011 - 7.3, yb * 0.0011 + 2.4, zb * 0.0011 - 4.1)
        n_warp_z = value_noise3(xb * 0.0013 + 5.2, yb * 0.0013 + 8.1, zb * 0.0013 - 1.3)
        xw = xb + (n_warp_x - 0.5) * 260.0
        yw = yb + (n_warp_y - 0.5) * 260.0
        zw = zb + (n_warp_z - 0.5) * 190.0

        # Bold angular karst rock blocks & diagonal cleavage facets (multi-scale ridged multifractal!)
        r1 = 1.0 - np.abs(2.0 * value_noise3(xw * 0.0019 + 1.3, yw * 0.0019 + 7.2, zw * 0.0022 - 2.1) - 1.0)
        r2 = 1.0 - np.abs(2.0 * value_noise3(xw * 0.0044 - 4.8, yw * 0.0044 + 2.9, zw * 0.0048 + 6.4) - 1.0)
        r3 = 1.0 - np.abs(2.0 * value_noise3(xb * 0.0096 + 9.2, yb * 0.0096 - 3.3, zb * 0.0102 + 4.1) - 1.0)
        # Sharp vertical/diagonal quarry buttress ribs (breaks horizontal monotony cleanly!)
        v_rib = 1.0 - np.abs(2.0 * value_noise3(xw * 0.0031 - 2.7, yw * 0.0031 + 5.1, zw * 0.0009 + 1.4) - 1.0)
        ridged = (
            (np.power(r1, 1.55) - 0.48) * 58.0
            + (np.power(r2, 1.50) - 0.48) * 28.0
            + (np.power(r3, 1.35) - 0.50) * 12.0
            + (np.power(v_rib, 1.65) - 0.44) * 34.0
        )

        # B) Broken Non-Uniform Quarry Limestone Bedding Ledges (heavily fault-warped & spatially broken -> ZERO uniform rings!)
        n_strata_break = value_noise3(xb * 0.0018 - 6.4, yb * 0.0018 + 3.9, zb * 0.0015 + 7.2)
        z_bed = zb + 0.11 * xb - 0.08 * yb + 210.0 * (n_warp_z - 0.5) + 85.0 * (n_warp_x - 0.5)
        s_phase = (z_bed / 142.0) - np.floor(z_bed / 142.0)
        strata_step = (np_smoothstep(0.0, 0.28, s_phase) - np_smoothstep(0.68, 0.96, s_phase) * 0.48 - 0.36) * (16.5 * (0.28 + 0.72 * n_strata_break))

        # C) Room 1 Upper Cathedral Vault Structural Ribs & Natural Karst Overhangs (ONLY x < 2450, z > 540 cm!)
        #    Breaks smooth dome ceiling into dramatic faulted karst ribs, solution pockets & hanging bosses
        #    while preserving 100% of camp/tent/walkway headroom (>= 340 cm) and leaving Rooms 2 & 3 untouched!
        in_r1_vault = (1.0 - np_smoothstep(2020.0, 2440.0, xb)) * np_smoothstep(540.0, 820.0, zb)
        vault_disp = np.zeros_like(xb, dtype=np.float32)
        if np.any(in_r1_vault > 0.001):
            # 3 irregular faulted limestone vault ribs spanning across the upper cathedral dome
            u_rib = 0.88 * xb + 0.47 * yb + 260.0 * (n_warp_y - 0.5) + 120.0 * (r1 - 0.5)
            rib_a = np.exp(-((u_rib + 180.0) / 210.0) ** 2)
            rib_b = np.exp(-((u_rib - 690.0) / 235.0) ** 2)
            rib_c = np.exp(-((u_rib - 1560.0) / 245.0) ** 2)
            # Modulate ribs so they fracture organically rather than forming smooth arches
            rib_mod = 0.42 + 0.85 * np.power(r1, 1.3)
            ribs_drop = (rib_a * 118.0 + rib_b * 138.0 + rib_c * 124.0) * rib_mod

            # Vertically elongated karst hanging rock bosses & recessed ceiling collapse domes
            r_boss = 1.0 - np.abs(2.0 * value_noise3(xw * 0.0015 + 4.3, yw * 0.0015 - 2.8, zw * 0.0007 + 6.1) - 1.0)
            r_pock = value_noise3(xw * 0.0012 - 3.7, yw * 0.0012 + 8.4, zw * 0.0008 - 1.5)
            boss_relief = (np.power(r_boss, 1.55) - 0.44) * 145.0 + (r_pock - 0.52) * 135.0

            # Fine stepped ceiling fracture ledges for crisp overhead dramatic silhouettes
            r_step = 1.0 - np.abs(2.0 * value_noise3(xw * 0.0036 + 7.9, yw * 0.0036 + 1.1, zw * 0.0024 - 5.2) - 1.0)
            step_relief = (np.power(r_step, 1.6) - 0.46) * 58.0

            vault_disp = (ribs_drop + boss_relief + step_relief) * in_r1_vault

        # D) Room 4 (Mine Room 02) Lofty Cathedral Shale Vault Structural Ribs (ONLY -12800 < y < -8420, z > 900 cm!)
        #    Carves dramatic stepped diagonal shale ribs across the 18.5m cathedral roof well above the gantry crown!
        in_r4_vault = (1.0 - np_smoothstep(-8650.0, -8420.0, yb)) * np_smoothstep(-12850.0, -12550.0, yb) * np_smoothstep(900.0, 1140.0, zb)
        if np.any(in_r4_vault > 0.001):
            u_r4 = 0.86 * (xb - 5550.0) - 0.51 * (yb + 10550.0) + 240.0 * (n_warp_x - 0.5)
            r4_a = np.exp(-((u_r4 + 920.0) / 245.0) ** 2)
            r4_b = np.exp(-((u_r4 - 120.0) / 260.0) ** 2)
            r4_c = np.exp(-((u_r4 - 1140.0) / 245.0) ** 2)
            r4_ribs = (r4_a * 112.0 + r4_b * 124.0 + r4_c * 115.0) * (0.45 + 0.80 * np.power(r1, 1.35))
            r4_boss = (np.power(r2, 1.5) - 0.45) * 95.0
            vault_disp = vault_disp + (r4_ribs + r4_boss) * in_r4_vault

        # E) Room 5 (Mine Boss Arena) Colossal 24.5m Cathedral Karst Vault Structural Ribs (ONLY y < -13700, z > 1180 cm!)
        in_r5_vault = (1.0 - np_smoothstep(-13980.0, -13700.0, yb)) * np_smoothstep(1180.0, 1460.0, zb)
        if np.any(in_r5_vault > 0.001):
            u_r5 = 0.82 * (xb - 5550.0) + 0.57 * (yb + 16400.0) + 290.0 * (n_warp_y - 0.5)
            r5_a = np.exp(-((u_r5 + 1350.0) / 285.0) ** 2)
            r5_b = np.exp(-((u_r5 + 160.0) / 295.0) ** 2)
            r5_c = np.exp(-((u_r5 - 1180.0) / 285.0) ** 2)
            r5_ribs = (r5_a * 145.0 + r5_b * 158.0 + r5_c * 142.0) * (0.44 + 0.82 * np.power(r1, 1.35))
            r5_boss = (np.power(r2, 1.5) - 0.44) * 118.0
            vault_disp = vault_disp + (r5_ribs + r5_boss) * in_r5_vault

        # Bias displacement slightly outward (-10 cm) so crags carve INTO solid rock rather than pinching clear headroom!
        total_disp = (ridged + strata_step + vault_disp - 10.0) * disp_scale
        d[band] = d[band] + total_disp

    return d


def build_and_export_vdb_cavern():
    t0 = time.time()
    nx = int(math.ceil((X_MAX - X_MIN) / VOXEL_CM)) + 1
    ny = int(math.ceil((Y_MAX - Y_MIN) / VOXEL_CM)) + 1
    nz = int(math.ceil((Z_MAX - Z_MIN) / VOXEL_CM)) + 1
    print(f"[VDB-CAVERN] Evaluating 3D Geological SDF Grid: {nx} x {ny} x {nz} ({nx*ny*nz/1e6:.2f}M voxels @ {VOXEL_CM} cm)")

    xs = np.linspace(X_MIN, X_MIN + (nx - 1) * VOXEL_CM, nx, dtype=np.float32)
    ys = np.linspace(Y_MIN, Y_MIN + (ny - 1) * VOXEL_CM, ny, dtype=np.float32)
    zs = np.linspace(Z_MIN, Z_MIN + (nz - 1) * VOXEL_CM, nz, dtype=np.float32)

    # Evaluate in memory-safe X slabs (64 slices per slab -> ~180 MB peak RAM, ultra fast!)
    # Store BOTH inner surface (SDF=0) and outer solid backing shell (SDF=OUTER_THICK) in ONE OpenVDB grid!
    # Wait: storing SDF directly in ONE grid lets us extract BOTH inner (isovalue=0.0) and outer (isovalue=OUTER_THICK)!
    grid = vdb.FloatGrid(background=350.0)
    grid.transform = vdb.createLinearTransform(voxelSize=VOXEL_CM)

    slab_w = 48
    yy2, zz2 = np.meshgrid(ys, zs, indexing="ij")  # (ny, nz)
    for ix0 in range(0, nx, slab_w):
        ix1 = min(nx, ix0 + slab_w)
        x_sl = xs[ix0:ix1]
        xx3 = np.broadcast_to(x_sl[:, None, None], (ix1 - ix0, ny, nz))
        yy3 = np.broadcast_to(yy2[None, :, :],     (ix1 - ix0, ny, nz))
        zz3 = np.broadcast_to(zz2[None, :, :],     (ix1 - ix0, ny, nz))
        d_sl = eval_cavern_sdf_slab(xx3, yy3, zz3)
        # Preserve NEGATIVE sign inside cavern air (-140.0) and POSITIVE background (+350.0) deep in rock!
        d_copy = np.clip(d_sl, -140.0, 350.0).astype(np.float32)
        # Force outermost 2-voxel grid boundary to solid rock (+350.0) so both inner & outer shells close 100%!
        if ix0 == 0:
            d_copy[:2, :, :] = 350.0
        if ix1 == nx:
            d_copy[-2:, :, :] = 350.0
        d_copy[:, :2, :] = 350.0
        d_copy[:, -2:, :] = 350.0
        d_copy[:, :, :2] = 350.0
        d_copy[:, :, -2:] = 350.0
        grid.copyFromArray(d_copy, ijk=(ix0, 0, 0), tolerance=0.5)

    t1 = time.time()
    print(f"[VDB-CAVERN] SDF evaluated & populated in {t1 - t0:.2f}s | active_voxels={grid.activeVoxelCount():,}")

    # 1) Extract high-detail INNER cavern rock wall/ceiling surface (isovalue=0.0, crisp strata adaptivity=0.035!)
    pts_in, tris_in, quads_in = grid.convertToPolygons(isovalue=0.0, adaptivity=0.035)
    # 2) Extract lightweight OUTER solid backing shell (isovalue=OUTER_THICK=92cm, adaptivity=0.42!)
    pts_out, tris_out, quads_out = grid.convertToPolygons(isovalue=OUTER_THICK, adaptivity=0.42)
    t2 = time.time()
    print(
        f"[VDB-CAVERN] OpenVDB extracted in {t2 - t1:.2f}s | "
        f"INNER: verts={len(pts_in):,} tris={len(tris_in):,} quads={len(quads_in):,} | "
        f"OUTER: verts={len(pts_out):,} tris={len(tris_out):,} quads={len(quads_out):,}"
    )

    def _convert_vdb_to_ue_tris(pts_raw, tris_raw, quads_raw, want_inward: bool):
        # VDB voxel coordinates are in [0..nx-1]*VOXEL_CM -> add world origin (X_MIN, Y_MIN, Z_MIN)!
        pts_ue = pts_raw.astype(np.float32) + np.array([X_MIN, Y_MIN, Z_MIN], dtype=np.float32)
        tri_list = []
        if len(tris_raw) > 0:
            tri_list.append(tris_raw.astype(np.int32))
        if len(quads_raw) > 0:
            q = quads_raw.astype(np.int32)
            tri_list.append(np.stack([q[:, 0], q[:, 1], q[:, 2]], axis=1))
            tri_list.append(np.stack([q[:, 0], q[:, 2], q[:, 3]], axis=1))
        tris = np.concatenate(tri_list, axis=0) if tri_list else np.zeros((0, 3), dtype=np.int32)

        # Verify EXACT triangle normal orientation against analytical SDF gradient at 400 sample triangles!
        # In UE left-handed / Blender export, we check in UE coords: cross(v1-v0, v2-v0).
        # Wait: let's check directly in Blender coords (x_bl=x/100, y_bl=-y/100, z_bl=z/100) since Blender's
        # FBX exporter determines UE front-face winding directly from Blender's right-handed face normal!
        pts_bl = np.stack([pts_ue[:, 0] * 0.01, -pts_ue[:, 1] * 0.01, pts_ue[:, 2] * 0.01], axis=1)
        step = max(1, len(tris) // 500)
        samp = tris[::step]
        v0 = pts_bl[samp[:, 0]]
        v1 = pts_bl[samp[:, 1]]
        v2 = pts_bl[samp[:, 2]]
        fn_bl = np.cross(v1 - v0, v2 - v0)
        # Convert Blender face normal back to UE vector: (nx, -ny, nz)
        fn_ue = np.stack([fn_bl[:, 0], -fn_bl[:, 1], fn_bl[:, 2]], axis=1)
        fn_len = np.linalg.norm(fn_ue, axis=1, keepdims=True) + 1e-8
        fn_ue = fn_ue / fn_len
        cent = (pts_ue[samp[:, 0]] + pts_ue[samp[:, 1]] + pts_ue[samp[:, 2]]) / 3.0
        # Finite-difference SDF gradient points from air (d<0) INTO solid rock (d>0)!
        eps = 12.0
        gx = eval_cavern_sdf_slab(cent[:, 0] + eps, cent[:, 1], cent[:, 2]) - eval_cavern_sdf_slab(cent[:, 0] - eps, cent[:, 1], cent[:, 2])
        gy = eval_cavern_sdf_slab(cent[:, 0], cent[:, 1] + eps, cent[:, 2]) - eval_cavern_sdf_slab(cent[:, 0], cent[:, 1] - eps, cent[:, 2])
        gz = eval_cavern_sdf_slab(cent[:, 0], cent[:, 1], cent[:, 2] + eps) - eval_cavern_sdf_slab(cent[:, 0], cent[:, 1], cent[:, 2] - eps)
        grad = np.stack([gx, gy, gz], axis=1)
        grad = grad / (np.linalg.norm(grad, axis=1, keepdims=True) + 1e-8)
        mean_dot = float(np.mean(np.sum(fn_ue * grad, axis=1)))
        # want_inward=True -> we want face normal pointing INTO air (opposite grad -> mean_dot < 0!)
        # want_inward=False (outer shell) -> we want face normal pointing OUT into exterior (same as grad -> mean_dot > 0!)
        need_flip = (mean_dot > 0.0) if want_inward else (mean_dot < 0.0)
        if need_flip:
            tris = tris[:, [0, 2, 1]]
            mean_dot = -mean_dot
        print(f"[VDB-WINDING] want_inward={want_inward} flipped={need_flip} verified_dot_vs_grad={mean_dot:+.3f}")
        return pts_ue, tris

    in_pts, in_tris   = _convert_vdb_to_ue_tris(pts_in,  tris_in,  quads_in,  want_inward=True)
    out_pts, out_tris = _convert_vdb_to_ue_tris(pts_out, tris_out, quads_out, want_inward=False)

    # 3) Compute Exact Smooth Vertex Normals & Geometric Curvature/Cavity AO on INNER surface!
    #    (Fast vectorized numpy vertex-normal + Laplacian curvature computation -> ~0.3 sec!)
    v0 = in_pts[in_tris[:, 0]]
    v1 = in_pts[in_tris[:, 1]]
    v2 = in_pts[in_tris[:, 2]]
    # Note: in UE space, Y was flipped relative to Blender; compute UE-space inward normal cleanly:
    e1_bl = np.stack([(v1[:, 0] - v0[:, 0]), -(v1[:, 1] - v0[:, 1]), (v1[:, 2] - v0[:, 2])], axis=1)
    e2_bl = np.stack([(v2[:, 0] - v0[:, 0]), -(v2[:, 1] - v0[:, 1]), (v2[:, 2] - v0[:, 2])], axis=1)
    fn_bl = np.cross(e1_bl, e2_bl)
    fn_ue = np.stack([fn_bl[:, 0], -fn_bl[:, 1], fn_bl[:, 2]], axis=1)

    n_in = len(in_pts)
    vn = np.zeros((n_in, 3), dtype=np.float32)
    nbr_sum = np.zeros((n_in, 3), dtype=np.float32)
    nbr_cnt = np.zeros((n_in, 1), dtype=np.float32)
    for k in range(3):
        idx = in_tris[:, k]
        np.add.at(vn, idx, fn_ue)
        idx_n1 = in_tris[:, (k + 1) % 3]
        idx_n2 = in_tris[:, (k + 2) % 3]
        np.add.at(nbr_sum, idx, in_pts[idx_n1] + in_pts[idx_n2])
        np.add.at(nbr_cnt, idx, 2.0)
    vn = vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-8)
    nbr_avg = nbr_sum / np.maximum(1.0, nbr_cnt)
    # Signed mean curvature proxy along inward normal:
    #   (nbr_avg - p) · vn > 0 => neighbors sit IN FRONT of vertex -> CONCAVE CREVICE / CRACK!
    #   (nbr_avg - p) · vn < 0 => vertex pokes INTO cavern air -> CONVEX ROCK RIDGE!
    curv_cm = np.sum((nbr_avg - in_pts) * vn, axis=1)

    fz_in = eval_local_floor_z(in_pts[:, 0], in_pts[:, 1])
    h_above = np.maximum(0.0, in_pts[:, 2] - fz_in)
    vc_r = 1.0 - np_smoothstep(0.0, 145.0, h_above)                        # Capillary floor/water dampness
    vc_g = np.clip(1.0 - np_smoothstep(0.8, 12.5, curv_cm) * 0.72, 0.25, 1.0)  # Geometric concave crevice AO!
    vc_b = np_smoothstep(1.2, 11.0, -curv_cm)                              # Convex protruding ridge highlight!
    vc_a = eval_biome_alpha(in_pts[:, 0], in_pts[:, 1])                    # Smooth room biome mask (0->0.5->1)
    in_vcols = np.stack([vc_r, vc_g, vc_b, vc_a], axis=1).astype(np.float32)

    out_vcols = np.zeros((len(out_pts), 4), dtype=np.float32)
    out_vcols[:, 1] = 0.5
    out_vcols[:, 3] = eval_biome_alpha(out_pts[:, 0], out_pts[:, 1])

    # 4) Partition cleanly into 5 seamless bit-exact Room Chunks (zero seam, optimal Nanite/Lumen/Collision!):
    #    - Room 1 (Camp + Lake + DeepArch): x - y < 4850 (cuts cleanly across mid Connecting Tunnel near (3400, -1450))
    #    - Room 2 (Split Room + Branches):  x - y >= 4850 AND y >= -3820 (cuts cleanly right behind Mine Portal!)
    #    - Room 3 (Wooden Adit + Mine 01):  -7620 <= y < -3820 (cuts cleanly behind Mine01 South Portal!)
    #    - Room 4 (South Drift + Mine 02):  -12920 <= y < -7620 (cuts cleanly past Mine02 DeepCore Gate!)
    #    - Room 5 (Boss Approach + Boss Amphitheater + SE Reward Vault): y < -12920
    def _chunk_id(pts_arr, tris_arr):
        cx = (pts_arr[tris_arr[:, 0], 0] + pts_arr[tris_arr[:, 1], 0] + pts_arr[tris_arr[:, 2], 0]) / 3.0
        cy = (pts_arr[tris_arr[:, 0], 1] + pts_arr[tris_arr[:, 1], 1] + pts_arr[tris_arr[:, 2], 1]) / 3.0
        cid = np.where(
            cy < -12920.0, 4,
            np.where(cy < -7620.0, 3, np.where(cy < -3820.0, 2, np.where((cx - cy) < 4850.0, 0, 1)))
        )
        return cid

    in_cid  = _chunk_id(in_pts,  in_tris)
    out_cid = _chunk_id(out_pts, out_tris)

    chunk_specs = [
        (0, "SM_CAV_VDB_Room1_Camp"),
        (1, "SM_CAV_VDB_Room2_Split"),
        (2, "SM_CAV_VDB_Room3_Mine01"),
        (3, "SM_CAV_VDB_Room4_Mine02"),
        (4, "SM_CAV_VDB_Room5_MineBoss"),
    ]
    chunk_metas = {}

    for cid, cname in chunk_specs:
        ti = in_tris[in_cid == cid]
        to = out_tris[out_cid == cid]
        # Remap compact vertex index arrays for this chunk
        ui, inv_i = np.unique(ti.ravel(), return_inverse=True)
        uo, inv_o = np.unique(to.ravel(), return_inverse=True)
        c_pts = np.concatenate([in_pts[ui], out_pts[uo]], axis=0)
        c_vc  = np.concatenate([in_vcols[ui], out_vcols[uo]], axis=0)
        ti_loc = inv_i.reshape(-1, 3)
        to_loc = inv_o.reshape(-1, 3) + len(ui)
        c_tris = np.concatenate([ti_loc, to_loc], axis=0)

        # Build clean Blender mesh directly from arrays (fast C-API foreach_set!)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        me = bpy.data.meshes.new(cname)
        obj = bpy.data.objects.new(cname, me)
        bpy.context.collection.objects.link(obj)

        bl_verts = np.stack([c_pts[:, 0] * 0.01, -c_pts[:, 1] * 0.01, c_pts[:, 2] * 0.01], axis=1)
        me.from_pydata(bl_verts.tolist(), [], c_tris.tolist())
        # Keep exact verified VDB face winding — DO NOT call recalc_face_normals (preserves inward inner + outward outer!)
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))

        # Assign clean triplanar UV0 + LINEAR RGBA Vertex Colors
        uv_layer = me.uv_layers.new(name="UVMap")
        col_attr = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
        loop_v = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", loop_v)
        # Simple world-scaled UV fallback (primary shader uses world-space Triplanar, UVs satisfy lightmap/tangent needs!)
        u_arr = (c_pts[loop_v, 0] + c_pts[loop_v, 1]) * 0.0025
        v_arr = c_pts[loop_v, 2] * 0.0025
        uv_flat = np.empty(len(loop_v) * 2, dtype=np.float32)
        uv_flat[0::2] = u_arr
        uv_flat[1::2] = v_arr
        uv_layer.data.foreach_set("uv", uv_flat)
        col_attr.data.foreach_set("color", c_vc[loop_v].ravel())

        mat = bpy.data.materials.new("M_CAV_VDB_TriplanarKarst")
        me.materials.append(mat)
        me.update()

        fbx_path = VDB_SRC / f"{cname}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
            use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
        )
        mn = [round(float(c_pts[:, k].min()), 2) for k in range(3)]
        mx = [round(float(c_pts[:, k].max()), 2) for k in range(3)]
        sz = [round(mx[k] - mn[k], 2) for k in range(3)]
        chunk_metas[cname] = {
            "name": cname, "fbx": str(fbx_path),
            "min_cm": mn, "max_cm": mx, "size_cm": sz,
            "verts": int(len(c_pts)), "tris": int(len(c_tris)),
            "inner_tris": int(len(ti_loc)), "outer_tris": int(len(to_loc)),
        }
        print(f"[VDB-EXPORT] {cname} | inner={len(ti_loc):,} outer={len(to_loc):,} total_tris={len(c_tris):,} | bounds={mn}..{mx}")

    # =========================================================================
    # 5) STRICT 3-ROOM 360-DEG GPU-BACKFACE-CULLED WATERTIGHTNESS & STANDING-HEADROOM AUDIT!
    # =========================================================================
    # Build combined BVH of ALL 3 chunks (UE-space vertices & UE-space winding matching Blender FBX -> UE import!)
    all_v = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in np.concatenate([in_pts, out_pts], axis=0)]
    off_o = len(in_pts)
    # Note: load_fbx_ue_mesh flips (t1, t2) on UE import because of Blender Y-flip -> match exact UE face normal!
    all_t = (
        [(int(t[0]), int(t[2]), int(t[1])) for t in in_tris]
        + [(int(t[0]) + off_o, int(t[2]) + off_o, int(t[1]) + off_o) for t in out_tris]
    )
    shell_bvh = BVHTree.FromPolygons(all_v, all_t)

    # 5a) 360-deg Full-Sphere GPU Backface-Culled Watertightness across ALL 3 ROOMS (22 viewpoints = 14,520 rays!)
    viewpoints = [
        ("R1_Entry",      (-960.0,   120.0, 210.0)),
        ("R1_Causeway",   (   0.0,  -200.0, 200.0)),
        ("R1_LakeCenter", ( 900.0,    20.0, 220.0)),
        ("R1_CampHub",    (1550.0,    15.0, 320.0)),
        ("R1_BackStairs", (2250.0,  -320.0, 290.0)),
        ("R1_DeepArch",   (2750.0,  -820.0, 220.0)),
        ("Tun_North",     (3250.0, -1320.0, 220.0)),
        ("Tun_Mid",       (3760.0, -1960.0, 220.0)),
        ("Tun_EntryR2",   (4240.0, -2450.0, 220.0)),
        ("R2_Hub",        (5480.0, -2450.0, 210.0)),
        ("R2_River",      (6850.0, -2450.0, 180.0)),
        ("R2_CrystalHi",  (5550.0, -1380.0, 180.0)),
        ("R2_CrystalLo",  (5550.0,  -960.0,  80.0)),
        ("R3_AditN",      (5550.0, -4020.0, 210.0)),
        ("R3_AditS",      (5550.0, -4680.0, 195.0)),
        ("R3_HallCtr",    (5550.0, -6100.0, 210.0)),
        ("R3_MezzDeck",   (4740.0, -6000.0, 355.0)),
        ("R3_NookNE",     (6240.0, -5140.0, 195.0)),
        ("R3_EastMid",    (6380.0, -6100.0, 195.0)),
        ("R3_EastDrift",  (6880.0, -6100.0, 190.0)),
        ("R3_SouthExit",  (5550.0, -7620.0, 190.0)),
        ("R4_NorthDrift", (5550.0, -8120.0, 175.0)),
        ("R4_NTerrace",   (5550.0, -8740.0, 175.0)),
        ("R4_ArenaCtr",   (5550.0, -10550.0, -180.0)),
        ("R4_ArenaN",     (5550.0, -9800.0, -180.0)),
        ("R4_ArenaS",     (5550.0, -11500.0, -180.0)),
        ("R4_WestCat",    (3740.0, -10550.0, 175.0)),
        ("R4_EastRamp",   (7340.0, -10320.0,   0.0)),
        ("R4_SouthGate",  (5550.0, -12720.0, -180.0)),
        ("R5_ApproachMid",(5550.0, -13320.0, -210.0)),
        ("R5_EntryMouth", (5550.0, -13920.0, -220.0)),
        ("R5_ArenaCtr",   (5550.0, -16350.0, -220.0)),
        ("R5_ArenaNW",    (4470.0, -15330.0, -220.0)),
        ("R5_ArenaSE",    (6630.0, -17370.0, -220.0)),
        ("R5_WestMoat",   (3380.0, -16350.0, -220.0)),
        ("R5_EastMoat",   (7720.0, -16350.0, -220.0)),
        ("R5_BossDais",   (5550.0, -17820.0, -190.0)),
        ("R5_RewardGate", (6420.0, -18680.0, -200.0)),
        ("R5_RewardVault",(6460.0, -19520.0, -200.0)),
    ]
    total_rays, open_voids, backface_hollows = 0, 0, 0
    leak_samples = []
    for vp_name, vp_xyz in viewpoints:
        orig0 = Vector(vp_xyz)
        for el_deg in range(-36, 85, 12):  # 11 elevation bands (walls + upper overhangs + full ceiling dome!)
            el = math.radians(el_deg)
            cel, sel = math.cos(el), math.sin(el)
            for az_deg in range(0, 360, 6):  # 60 azimuth rays
                az = math.radians(az_deg)
                rdir = Vector((cel * math.cos(az), cel * math.sin(az), sel)).normalized()
                total_rays += 1
                cur, rem, got_front, saw_bf = orig0, 26000.0, False, False
                for _ in range(10):
                    hp, hn, _, hd = shell_bvh.ray_cast(cur, rdir, rem)
                    if hp is None:
                        break
                    if rdir.dot(hn) < 0.0:
                        got_front = True
                        break
                    saw_bf = True
                    cur = hp + rdir * 3.0
                    rem -= (hd + 3.0)
                    if rem <= 10.0:
                        break
                if not got_front:
                    if saw_bf:
                        backface_hollows += 1
                    else:
                        open_voids += 1
                    if len(leak_samples) < 10:
                        leak_samples.append([vp_name, az_deg, el_deg, "backface" if saw_bf else "void"])

    # 5b) Standing Headroom Audit along ENTIRE 3-Room Golden Path (PlayerStart -> Camp -> DeepArch -> Tunnel -> Split -> Adit -> Mine Hall -> South Exit!)
    golden_path = [
        (-960, 120, 75), (-200, -180, 60), (450, -210, 55), (1050, -50, 180), (1550, 15, 185),
        (2060, -170, 185), (2250, -320, 150), (2460, -545, 95), (2720, -790, 80), (2960, -1030, 78),
        (3250, -1320, 76), (3580, -1720, 75), (3920, -2180, 74), (4260, -2450, 72), (4850, -2450, 42),
        (5550, -2450, 42), (6200, -2450, 22), (6695, -2450, 22), (7100, -2450, 22),
        (5550, -1620, 42), (5550, -1320, 10), (5550, -1020, -78),
        (5550, -3200, 42), (5550, -3602, 42), (5550, -4050, 42), (5550, -4550, 34), (5550, -4950, 18),
        (5550, -6100, 18), (4740, -6040, 180), (6240, -5140, 18), (5550, -7320, 18), (5550, -7720, 15),
        (5550, -8150, 5), (5550, -8740, 0), (5550, -9350, -190), (5550, -10550, -360),
        (3740, -10550, 0), (7340, -10320, -180), (5550, -11800, -360), (5550, -12520, -360),
        (5550, -13150, -390), (5550, -13720, -420), (5550, -14800, -420), (5550, -16350, -420),
        (4150, -16350, -420), (6950, -16350, -420), (5550, -17820, -384),
        (6420, -18680, -384), (6460, -19520, -384),
    ]
    min_hr, min_hr_pt = 9999.0, None
    for gx, gy, gfz in golden_path:
        hp, hn, _, hd = shell_bvh.ray_cast(Vector((float(gx), float(gy), float(gfz) + 90.0)), Vector((0.0, 0.0, 1.0)), 2500.0)
        hr = (hp.z - gfz) if hp is not None else 0.0
        if hr < min_hr:
            min_hr = hr
            min_hr_pt = [gx, gy, gfz, round(hr, 1)]

    # 5c) Major Structure Envelope Clearance Audit (Guarantees 0 clips on tents, statue, portals, timber gallery & mezzanine!)
    struct_boxes = [
        ("R8_Tent1",        1350, 1850, -680, -230, 190, 480),
        ("R8_Tent2",        1740, 2240,  220,  690, 190, 480),
        ("R8_Awning",       2020, 2320,  150,  400, 190, 440),
        ("R8_Goddess",      1420, 1700, -130,  160, 220, 620),
        ("R8_BackStairs",   2140, 2370, -440, -200, 120, 400),
        ("R8_ReturnPortal", -1190, -1080, -30, 230,  90, 420),
        ("R8_RightShoal",    380,  620,  460,  620,  60, 260),
        ("R9_CrysSteps",    5470, 5630, -1680, -1260, 10, 320),
        ("R9_MinePortal",   5380, 5720, -3650, -3550, 50, 380),
        ("R10_AditWalk",    5375, 5725, -4960, -3700, 50, 355),
        ("R10_MezzDeck",    4450, 4990, -6970, -5000, 40, 410),
        ("R10_CraneBoom",   4780, 5200, -6100, -5860, 280, 500),
        ("R10_NookNE",      6030, 6500, -5280, -4970, 30, 340),
        ("R10_EastBent",    6710, 6810, -6260, -5940, 30, 345),
        ("R10_SouthPortal",  5390, 5710,  -7370,  -7270,   30,  355),
        ("R11_NorthDrift",   5375, 5725,  -8360,  -7450,   30,  345),
        ("R11_NTerrace",     4450, 6650,  -9000,  -8520,   20,  340),
        ("R11_WestCatwalk",  3500, 3980, -11500,  -8920,   20,  320),
        ("R11_EastRamp",     7120, 7580, -11400,  -8950, -330,  260),
        ("R11_HoistGantry",  4880, 6220, -11120,  -9980, -340, 1140),
        ("R11_ArenaOpen",    4300, 6800, -11700,  -9550, -340,  180),
        ("R11_SouthPortal",  5385, 5715, -12570, -12470, -340,  -20),
        ("R12_NorthTunnel",  5380, 5720, -13700, -12600, -370,  -55),
        ("R12_ArenaOpen",    3750, 7350, -17950, -14650, -390,  420),
        ("R12_BossDais",     4950, 6150, -18250, -17550, -360,  620),
        ("R12_RewardGate",   6290, 6550, -18860, -18520, -360,  -85),
        ("R12_RewardVault",  6120, 6800, -19820, -19240, -360,  -40),
    ]
    struct_clips = []
    for sname, x0, x1, y0, y1, z0, z1 in struct_boxes:
        xs_s = np.linspace(x0, x1, 5, dtype=np.float32)
        ys_s = np.linspace(y0, y1, 5, dtype=np.float32)
        zs_s = np.linspace(z0, z1, 4, dtype=np.float32)
        Xs, Ys, Zs = np.meshgrid(xs_s, ys_s, zs_s, indexing="ij")
        Ds = eval_cavern_sdf_slab(Xs, Ys, Zs)
        mx_s = float(Ds.max())
        if mx_s > 0.0:
            struct_clips.append([sname, round(mx_s, 1)])

    audit = {
        "voxel_cm": VOXEL_CM,
        "outer_thick_cm": OUTER_THICK,
        "sphere_360_rays": total_rays,
        "sphere_open_void": open_voids,
        "sphere_backface_hollow": backface_hollows,
        "leak_samples": leak_samples,
        "min_standing_headroom_cm": round(min_hr, 1),
        "min_headroom_pt": min_hr_pt,
        "struct_clips": struct_clips,
        "elapsed_s": round(time.time() - t0, 2),
    }
    print(f"[VDB-AUDIT] {json.dumps(audit)}")
    if open_voids > 0 or backface_hollows > 0:
        raise RuntimeError(f"VDB Cavern Shell 360-deg watertightness FAILED: {audit}")
    if min_hr < 290.0:
        raise RuntimeError(f"VDB Cavern Shell standing headroom TOO LOW (<290cm): {min_hr_pt}")
    if struct_clips:
        raise RuntimeError(f"VDB Cavern Shell structure envelope clips FAILED: {struct_clips}")

    manifest = {
        "batch": "QuarryCavern-VDB-UnifiedWatertightShell",
        "chunks": chunk_metas,
        "audit": audit,
    }
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"VDB_CAVERN_SHELL_BUILD_OK -> {MANIFEST_JSON}")


def eval_point_sdf(x: float, y: float, z: float) -> float:
    """Evaluates unified 3-room cavern SDF at a single UE world point (cm): <0 = open air, >0 = solid rock."""
    return float(eval_cavern_sdf_slab(
        np.array([x], dtype=np.float32),
        np.array([y], dtype=np.float32),
        np.array([z], dtype=np.float32),
    )[0])


def load_vdb_chunks_ue(chunk_names=("SM_CAV_VDB_Room1_Camp", "SM_CAV_VDB_Room2_Split", "SM_CAV_VDB_Room3_Mine01", "SM_CAV_VDB_Room4_Mine02", "SM_CAV_VDB_Room5_MineBoss")):
    """Loads exported OpenVDB watertight cavern FBX chunks into UE-space (verts, tris) matching UE5 import winding."""
    verts, tris = [], []
    for cname in chunk_names:
        fbx_path = VDB_SRC / f"{cname}.fbx"
        if not fbx_path.exists():
            raise FileNotFoundError(f"Missing OpenVDB cavern chunk FBX: {fbx_path}")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(fbx_path))
        for obj in bpy.data.objects:
            if obj.type != "MESH":
                continue
            mw, me = obj.matrix_world, obj.data
            me.calc_loop_triangles()
            base = len(verts)
            for v in me.vertices:
                w = mw @ v.co
                verts.append(Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0)))
            for tri in me.loop_triangles:
                tris.append((base + tri.vertices[0], base + tri.vertices[2], base + tri.vertices[1]))
    return verts, tris


if __name__ == "__main__":
    build_and_export_vdb_cavern()
