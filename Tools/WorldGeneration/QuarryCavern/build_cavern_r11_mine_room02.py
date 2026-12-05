"""Blender 5.1 Mine Room 02 V2 ("宽阔龙门绞车决战大厅") 2K-Relief Ground Heightmap,
Hero Sculptural Kit Assembly & Full BVH-Grounded Scene Solver.

Generates:
  - SM_CAV_R11_Mine02Terrain.fbx + R11_Mine02Terrain_Hillshade.png (2K-relief heightmap, 0.0 cm North seam!)
  - All 9 R11 Hero & Architectural FBX kits via sculpt_cavern_r11_kits.py
  - r11-mine-room02-plan.json (consumed by author_quarry_cavern_r8_camp.py & forensic_bvh_audit_r11_mine02.py)

Spacious Wide-Arena Geometry (Expanded per user feedback):
  - Grand OpenVDB Vault: 48m x 42m x 18.5m (Room 4 chunk SM_CAV_VDB_Room4_Mine02)
  - Massive Dry Central Combat Arena: 26m x 22m (~540 m^2) unobstructed crushed-shale floor at Z = -360 cm
  - 15m Extra-Wide-Span Hoist Gantry: 13m x 11m pier spacing (12m clear floor!) + Tilted Ore Cage at +4.95m headroom
  - 16m-Wide North Terrace (Z=0) + 7.0m Grand Stairs + 5.2m West Winch Catwalk (2 stairs) + 5.4m East 9-deg Ramp
  - Flanking West Seepage Trench strictly tucked beneath West Catwalk (X < 3960, Z=-428, Water Z=-392)
  - 100% Unified Mine Materials + Certified Quixel Props (lean_pyr_toward, 0 solo sacks) + 0 Lamp Fixtures!
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_r8_camp_and_terrain as R8
import build_cavern_vdb_shell as VDB
import cavern_heightmap_disp as HMD
import sculpt_cavern_r11_kits as KITS

R8_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
R9_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")
R10_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R10_MineRoom01")
R11_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R11_MineRoom02")
R11_SRC.mkdir(parents=True, exist_ok=True)
PLAN_JSON = R11_SRC / "r11-mine-room02-plan.json"

M2_CTR_X = KITS.M2_CTR_X
M2_CTR_Y = KITS.M2_CTR_Y
ENTRY_Z  = KITS.ENTRY_Z
UPPER_Z  = KITS.UPPER_Z
MID_Z    = KITS.MID_Z
PIT_Z    = KITS.PIT_Z
SUMP_Z   = KITS.SUMP_Z
WATER_Z  = KITS.WATER_Z


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def lean_pyr_toward(src_xy, target_xy, tilt_deg=11.0):
    """Computes (pitch, yaw, roll) so an upright Quixel sack leans physically into a host barrel/crate."""
    dx = target_xy[0] - src_xy[0]
    dy = target_xy[1] - src_xy[1]
    yaw = math.degrees(math.atan2(dy, dx))
    return (0.0, round(yaw - 90.0, 2), round(-abs(tilt_deg), 2))


# -----------------------------------------------------------------------------
# 1) Mine Room 02 2K-Relief Ground Heightmap Evaluator (4-Channel Vertex Colors for M_CAV_R10_MineFloor!)
#    R = Compacted Dark Shale & Battle Arena Dirt
#    G = Crushed Limestone Rail Ballast & Fine Grit
#    B = Damp Wheel Ruts & West Cliff Seepage Moisture
#    A = Hewn Karst Bedrock Outcrops & Outer Quarry Wall Skirt
# -----------------------------------------------------------------------------
def evaluate_mine02_terrain(x: float, y: float):
    w_huge  = R8.fbm2(x * 0.00052 + 2.7, y * 0.00052 - 4.1)
    w_macro = R8.fbm2(x * 0.00125 - 6.3, y * 0.00125 + 3.4)
    w_med   = R8.fbm2(x * 0.00380 + 4.1, y * 0.00380 - 2.8)
    w_fine  = R8.fbm2(x * 0.01200 - 2.2, y * 0.01200 + 5.3)
    # Ridged karst strata bands running diagonally across the excavated mine floor (authentic geological beds!)
    strata_t = (x * 0.62 + y * 0.78) * 0.0019 + w_macro * 1.45
    strata_ridge = (1.0 - abs(math.sin(strata_t))) ** 1.7 - 0.36  # [-0.36, +0.64]

    # Default pit bedrock floor outside central hall
    z = PIT_Z + 18.0 * w_macro + 6.5 * w_med
    m_shale, m_ballast, m_wet, m_rock = 0.20, 0.0, 0.14, 0.80

    # A) Main 48m x 42m Cathedral Pit Floor (genuine uneven blasted-shale quarry relief, Z ≈ -360 ± 18 cm!)
    dx = (x - M2_CTR_X) / 2450.0
    dy = (y - M2_CTR_Y) / 2150.0
    r_hall = math.hypot(dx, dy)
    m_hall = 1.0 - smoothstep(0.92, 1.18, r_hall)
    if m_hall > 0.001:
        skirt = smoothstep(0.56, 0.96, r_hall)
        # Broad, smooth geological bedrock swells, diagonal karst strata ledges & natural quarry hollows (zero oatmeal noise!)
        undul = (
            18.0 * w_huge
            + (13.5 + 9.5 * skirt) * w_macro
            + 10.5 * strata_ridge
            + (3.2 + 2.6 * skirt) * w_med
            + 0.65 * w_fine
        )
        # Keep arena hollows strictly >= -376 cm (dry!) while letting natural shale mounds rise to -330 cm (46 cm rolling relief!)
        z_h = PIT_Z + clamp(undul, -15.5, 28.0 + 12.0 * skirt)

        # SKILL Ground-Contact Foundation Berms: terrain swells organically up around large stone footings!
        berm_w = 0.0
        # 1) 4 Massive Gantry Stone Plinths (irregular compacted-shale collar mound +14..21 cm!)
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                px = M2_CTR_X + sx * KITS.GANTRY_HX
                py = M2_CTR_Y + sy * KITS.GANTRY_HY
                ang = math.atan2(y - py, x - px)
                rad_jit = 22.0 * math.sin(ang * 3.0 + sx * 1.7 + sy * 2.3) + 12.0 * w_med
                dp = math.hypot(x - px, y - py) + rad_jit
                m_pb = 1.0 - smoothstep(82.0, 248.0, dp)
                if m_pb > 0.001:
                    z_h += m_pb * (15.5 + 5.0 * max(0.0, w_med))
                    berm_w = max(berm_w, m_pb)

        # 2) North Retaining Wall Toe & Grand Stair Cheek Slumped Talus Apron (Y=-8980..-9260, away from Stair center!)
        in_nw_x = smoothstep(3980.0, 4180.0, x) * (1.0 - smoothstep(7020.0, 7200.0, x))
        clear_stair_x = smoothstep(355.0, 480.0, abs(x - M2_CTR_X))
        m_nwall = in_nw_x * clear_stair_x * (1.0 - smoothstep(-9280.0, -9000.0, -y if False else y))
        # Correct south-facing apron: Y increases toward -9000 (North wall face at Y=-9000, apron fades South to Y=-9320)
        m_nwall = in_nw_x * clear_stair_x * smoothstep(-9340.0 + 35.0 * w_med, -9015.0, y) * (1.0 - smoothstep(-8980.0, -8880.0, y))
        if m_nwall > 0.001:
            z_h += m_nwall * (17.5 + 6.5 * max(0.0, w_med))
            berm_w = max(berm_w, m_nwall)

        # 3) East Switchback Ramp Stone Retaining Foot Talus Shoulder (X=6740..7120, Y=-9100..-11650)
        m_eramp = smoothstep(6680.0 + 35.0 * w_med, 7040.0, x) * (1.0 - smoothstep(7140.0, 7260.0, x)) * smoothstep(-11680.0, -11450.0, y) * (1.0 - smoothstep(-9120.0, -8950.0, y))
        if m_eramp > 0.001:
            z_h += m_eramp * (14.5 + 5.5 * max(0.0, w_med))
            berm_w = max(berm_w, m_eramp)

        # 4) South Portal Flanking Rock Jamb Mounds (leaving central rail threshold clean!)
        for sx in (-1.0, 1.0):
            dsj = math.hypot(x - (M2_CTR_X + sx * 245.0), y - (-12480.0))
            m_sj = 1.0 - smoothstep(65.0, 195.0, dsj)
            if m_sj > 0.001:
                z_h += m_sj * (13.0 + 4.0 * max(0.0, w_med))
                berm_w = max(berm_w, m_sj)

        # Gentle undulating quarry haulage bed along N-S flush rail corridor (calmed slightly for smooth tracks, NOT ruler-flat!)
        d_rail = abs(x - M2_CTR_X)
        m_rail = (1.0 - smoothstep(90.0, 185.0, d_rail)) * (1.0 - smoothstep(-9620.0, -9420.0, y))
        z_rail_target = PIT_Z + 4.5 * w_huge + 2.8 * w_macro + 1.4 * w_med
        z_h = lerp(z_h, z_rail_target, m_rail * 0.65)

        # Calm stair-toe landing pads gently so bottom step treads never clip/float excessively
        for lx, ly, r0, r1 in [
            (M2_CTR_X, -9635.0, 210.0, 380.0),   # Grand Stair toe
            (4580.0,   -9610.0, 150.0, 290.0),   # Mid-West Stair toe
            (3720.0,  -12155.0, 170.0, 310.0),   # SW Stair toe
            (7120.0,  -11820.0, 190.0, 340.0),   # East Ramp toe
        ]:
            m_pad = 1.0 - smoothstep(r0, r1, math.hypot(x - lx, y - ly))
            if m_pad > 0.001:
                z_h = lerp(z_h, PIT_Z + 2.2 * w_med, m_pad * 0.72)

        # Recessed Flanking West-Wall Seepage Trench (strictly tucked under West Catwalk: X < 4060, Y=-9250..-11450!)
        # Organic water-cut rock bank edge (perturbed by w_med so it's NOT a ruler-straight rectangle!)
        bank_x = 3920.0 + 58.0 * w_med + 22.0 * w_fine
        in_tx = (1.0 - smoothstep(bank_x - 75.0, bank_x + 125.0, x)) * smoothstep(3020.0, 3220.0, x)
        in_ty = smoothstep(-11580.0, -11340.0, y) * (1.0 - smoothstep(-9340.0, -9120.0, y))
        m_trench = in_tx * in_ty
        if m_trench > 0.001:
            z_trench = SUMP_Z + 6.5 * w_med + 2.2 * w_fine
            z_h = lerp(z_h, z_trench, m_trench)
            m_wet = max(m_wet, 0.94 * m_trench)
            m_rock = max(m_rock, 0.76 * m_trench)

        z = lerp(z, z_h, m_hall)
        in_h = 1.0 - smoothstep(0.84, 1.08, r_hall)
        # Functional material zoning tied directly to REAL floor relief:
        #   Low hollows -> damp dark seepage shale (B), Mid/Rail/Berms -> crushed ballast (G), High ridges -> exposed bedrock (A)!
        low_hollow = smoothstep(-2.0, -13.0, z_h - PIT_Z)
        high_ridge = smoothstep(5.0, 18.0, z_h - PIT_Z)
        m_shale   = max(m_shale, in_h * (0.68 + 0.18 * max(0.0, w_med) - 0.34 * skirt - 0.25 * high_ridge) * (1.0 - 0.65 * m_trench))
        m_ballast = max(m_ballast, in_h * max(m_rail * 0.92, berm_w * 0.78, smoothstep(0.15, 0.65, w_med) * 0.32))
        m_wet     = max(m_wet, in_h * clamp(0.18 + 0.58 * low_hollow + 0.28 * berm_w - 0.14 * high_ridge, 0.08, 0.86))
        m_rock    = clamp(max(m_rock * (1.0 - in_h * 0.65), in_h * (0.20 + 0.55 * high_ridge + 0.55 * berm_w + 0.65 * smoothstep(0.58, 0.94, r_hall))), 0.0, 1.0)

    # B) South Deep Core Exit Corridor (Y = -12120 .. -13520, X = 5550 ± 260, flat Z = PIT_Z = -360 cm!)
    d_sc, lat_sc, _, _, _, _ = R8.query_polyline_signed(x, y, [(M2_CTR_X, -12050.0), (M2_CTR_X, -13520.0)])
    m_sc = 1.0 - smoothstep(210.0, 360.0, d_sc)
    if m_sc > 0.001:
        rut_s = math.exp(-((abs(lat_sc) - 48.0) / 28.0) ** 2) * 0.50
        z_sc = PIT_Z - 1.5 * rut_s + 1.2 * w_med + 0.35 * w_fine
        z = lerp(z, z_sc, m_sc)
        m_shale = max(m_shale, m_sc * 0.84)
        m_ballast = max(m_ballast, (1.0 - smoothstep(68.0, 132.0, abs(lat_sc))) * m_sc * 0.85)
        m_wet = max(m_wet, m_sc * (0.22 + 0.30 * rut_s))

    # C) North Connecting Drift Elevated Floor Shelf (Y = -7340 .. -8520, X = 5550 ± 290, Z = +18 -> 0 cm!)
    #    Raises cleanly ONLY inside the North Drift & immediately behind the North Terrace foundation so the
    #    drift floor meets the North Terrace deck (Z=0) at Y=-8400 with 0.0 cm step while dropping cleanly
    #    to PIT_Z=-360 behind the North Terrace stone retaining wall (Y < -8600)!
    d_nd, lat_nd, _, _, _, _ = R8.query_polyline_signed(x, y, [(M2_CTR_X, -7320.0), (M2_CTR_X, -8440.0)])
    m_nd_w = 1.0 - smoothstep(235.0, 385.0, d_nd)
    m_nd_y = smoothstep(-8620.0, -8410.0, y)
    m_nd = m_nd_w * m_nd_y
    if m_nd > 0.001:
        # Hold flat Z=+18.0 cm across Mine01's entire South Exit tail (Y=-7340..-7950 -> 0.0cm seam step!),
        # then slope gently -2.3 deg down from Y=-7950 (Z=+18) to North Terrace Y=-8380 (Z=0)!
        t_sl = 1.0 - smoothstep(-8380.0, -7950.0, y)
        rut_n = math.exp(-((abs(lat_nd) - 48.0) / 28.0) ** 2) * 0.50
        z_nd = lerp(ENTRY_Z, UPPER_Z, t_sl) - 1.5 * rut_n + 1.2 * w_med + 0.35 * w_fine
        z = lerp(z, z_nd, m_nd)
        m_shale = max(m_shale, m_nd * 0.86)
        m_ballast = max(m_ballast, (1.0 - smoothstep(68.0, 132.0, abs(lat_nd))) * m_nd * 0.86)
        m_wet = max(m_wet, m_nd * (0.22 + 0.30 * rut_n))

    r_col = clamp(m_shale, 0.0, 1.0)
    g_col = clamp(m_ballast, 0.0, 1.0)
    b_col = clamp(m_wet, 0.0, 1.0)
    a_col = clamp(max(m_rock * 0.82, (1.0 - max(r_col, g_col)) * 0.32), 0.0, 1.0)
    return z, (r_col, g_col, b_col, a_col)


def build_mine02_terrain_mesh(fbx_path: Path, mine01_terr_bvh=None):
    x0, x1 = 2950.0, 8150.0     # 52.0 m wide
    y0, y1 = -13560.0, -7340.0  # 62.2 m deep
    nx, ny = 370, 444           # ~14.0 cm vertex spacing (~328k tris, crisp 2K heightmap relief!)

    xs = np.linspace(x0, x1, nx + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    z_base = np.empty((ny + 1, nx + 1), dtype=np.float32)
    vc_arr = np.empty((ny + 1, nx + 1, 4), dtype=np.float32)
    for iy in range(ny + 1):
        y = float(ys[iy])
        for ix in range(nx + 1):
            x = float(xs[ix])
            z0, col = evaluate_mine02_terrain(x, y)
            z_base[iy, ix] = z0
            vc_arr[iy, ix, 0] = col[0]
            vc_arr[iy, ix, 1] = col[1]
            vc_arr[iy, ix, 2] = col[2]
            vc_arr[iy, ix, 3] = col[3]

    def _np_ss(e0, e1, v):
        t = np.clip((v - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # Bold authentic quarry floor relief: tactile ±10..18 cm undulations across combat arena & ±22 cm at rock skirts!
    r_h = np.hypot((xx - M2_CTR_X) / 2450.0, (yy - M2_CTR_Y) / 2150.0)
    amp = 0.68 + 0.56 * _np_ss(0.56, 0.96, r_h)
    # Calm rail bed & North drift handoff cleanly while keeping organic grit
    ns_rail = 1.0 - _np_ss(85.0, 175.0, np.abs(xx - M2_CTR_X))
    amp = amp * (1.0 - 0.58 * ns_rail)
    nd_calm = _np_ss(-8560.0, -8360.0, yy)
    amp = amp * (1.0 - 0.88 * nd_calm)
    # Soft calm ONLY at stair-toe landings (gentle 0.36 attenuation -> zero artificial circular flat spots!)
    pads = [
        1.0 - _np_ss(160.0, 340.0, np.hypot(xx - M2_CTR_X, yy + 9640.0)),   # Grand Stair toe
        1.0 - _np_ss(130.0, 270.0, np.hypot(xx - 4580.0, yy + 9610.0)),     # Mid-West Stair toe
        1.0 - _np_ss(150.0, 290.0, np.hypot(xx - 3720.0, yy + 12155.0)),    # SW Stair toe
        1.0 - _np_ss(150.0, 300.0, np.hypot(xx - 7120.0, yy + 11820.0)),    # East Ramp toe
    ]
    amp = amp * (1.0 - 0.36 * np.maximum.reduce(pads))

    # Broad smooth bedrock swells (macro_cm=10.5) + restrained stone grit (meso=2.2, fine=0.45 -> zero bumpy oatmeal!)
    rubble_bias = np.clip(0.36 + 0.30 * _np_ss(0.52, 0.94, r_h), 0.28, 0.76)
    rel = HMD.evaluate_world_height_relief_grid(
        xx, yy, amp_scale=amp, rubble_bias=rubble_bias,
        macro_cm=10.5, meso_cm=2.2, fine_cm=0.45,
    )
    z_final = z_base + rel["dz_cm"]
    # Guarantee dry central combat arena (X >= 4160, Y in [-11900..-9480]) never dips below WATER_Z + 14 cm (-378 cm)!
    dry_mask = (xx >= 4160.0) & (xx <= 6950.0) & (yy >= -11900.0) & (yy <= -9480.0)
    z_final = np.where(dry_mask, np.maximum(z_final, WATER_Z + 14.5), z_final)

    # Seamless Portal-Threshold Handoff over Mine Room 01's South Exit tail (Y = -7340..-7950):
    # Keeps Mine Room 02's floor cleanly +1.6 cm proud inside Y=-7480..-7950 while tucking flush beneath Mine01
    # right under the South Portal threshold (Y=-7340..-7460) -> 0.0 cm step!
    if mine01_terr_bvh is not None:
        for iy in range(ny + 1):
            y = float(ys[iy])
            if y < -7960.0 or y > -7335.0:
                continue
            in_cor = (1.0 - smoothstep(-7470.0, -7390.0, y)) * smoothstep(-7960.0, -7820.0, y)
            under_m1 = smoothstep(-7410.0, -7345.0, y)
            for ix in range(nx + 1):
                x = float(xs[ix])
                if abs(x - M2_CTR_X) > 360.0:
                    continue
                h1, _ = R8.bvh_ray_down(mine01_terr_bvh, x, y, start_z=450.0)
                if h1 is None:
                    continue
                if under_m1 > 0.001:
                    z_final[iy, ix] = lerp(float(z_final[iy, ix]), h1.z - 2.5, under_m1)
                elif in_cor > 0.001:
                    z_final[iy, ix] = max(float(z_final[iy, ix]), h1.z + 1.4 * in_cor)

    # Archive 2K Heightmap + Hillshade QA images!
    HMD.save_terrain_heightmap_artifacts(
        "R11_Mine02Terrain", z_final, rel["dz_cm"], (x1 - x0) / nx, (y1 - y0) / ny,
    )

    # Build Blender mesh & export FBX (exact UE cm 1:1)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    vgrid = [[None] * (nx + 1) for _ in range(ny + 1)]
    for iy in range(ny + 1):
        yb = -float(ys[iy]) * 0.01
        for ix in range(nx + 1):
            xb = float(xs[ix]) * 0.01
            zb = float(z_final[iy, ix]) * 0.01
            vgrid[iy][ix] = bm.verts.new((xb, yb, zb))
    bm.verts.ensure_lookup_table()
    for iy in range(ny):
        for ix in range(nx):
            v00 = vgrid[iy][ix]
            v10 = vgrid[iy][ix + 1]
            v11 = vgrid[iy + 1][ix + 1]
            v01 = vgrid[iy + 1][ix]
            # Blender right-handed +Z up winding (since ys increases -> yb decreases!)
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    # Assign UV + 4-channel vertex colors (SRGB matching Mine Room 01 M_CAV_R10_MineFloor!)
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    dx_step = (x1 - x0) / nx
    dy_step = (y1 - y0) / ny
    for f in bm.faces:
        for lp in f.loops:
            ux = lp.vert.co.x * 100.0
            uy = -lp.vert.co.y * 100.0
            lp[uv_lay].uv = (ux / 400.0, uy / 400.0)
            ix = int(clamp(round((ux - x0) / dx_step), 0, nx))
            iy = int(clamp(round((uy - y0) / dy_step), 0, ny))
            c = vc_arr[iy, ix]
            lp[col_lay] = (float(c[0]), float(c[1]), float(c[2]), float(c[3]))

    me = bpy.data.meshes.new("SM_CAV_R11_Mine02Terrain")
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_CAV_R10_MineFloor")
    me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new("SM_CAV_R11_Mine02Terrain", me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )

    mn = [round(float(x0), 2), round(float(y0), 2), round(float(z_final.min()), 2)]
    mx = [round(float(x1), 2), round(float(y1), 2), round(float(z_final.max()), 2)]
    print(f"[TERRAIN-R11] Exported {fbx_path.name} | bounds={mn}..{mx} tris={nx * ny * 2:,}")

    # Build UE-space BVH directly for instant exact prop & rail grounding!
    me.calc_loop_triangles()
    verts = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    tris = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    return {"min_cm": mn, "max_cm": mx, "size_cm": [round(mx[i] - mn[i], 2) for i in range(3)], "tris": nx * ny * 2}, BVHTree.FromPolygons(verts, tris)


def main():
    # 1) Load Mine01 Terrain BVH for seamless 0.0 cm North handoff + VDB Room 4 shell BVH for ceiling/wall queries!
    m1_terr_fbx = R10_SRC / "SM_CAV_R10_Mine01Terrain.fbx"
    m1_v, m1_t = KITS.load_fbx_ue_mesh(m1_terr_fbx)
    mine01_terr_bvh = BVHTree.FromPolygons(m1_v, m1_t)

    vdb_v, vdb_t = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room3_Mine01", "SM_CAV_VDB_Room4_Mine02"))
    vdb_bvh = BVHTree.FromPolygons(vdb_v, vdb_t)

    # 2) Build & Archive 2K-Relief Mine Room 02 Terrain Heightmap!
    terr_fbx = R11_SRC / "SM_CAV_R11_Mine02Terrain.fbx"
    terr_bounds, m2_terr_bvh = build_mine02_terrain_mesh(terr_fbx, mine01_terr_bvh=mine01_terr_bvh)

    # Exact terrain height sampler shared by ALL R11 kits (for ground-contact VC mud/grime skirts & rail ballast!)
    def sample_terr_z(rx: float, ry: float) -> float:
        h, _ = R8.bvh_ray_down(m2_terr_bvh, rx, ry, start_z=250.0)
        return h.z if h is not None else (UPPER_Z if ry > -8960.0 else PIT_Z)

    def sample_rail_z(rx: float, ry: float) -> float:
        if -8960.0 < ry < -8400.0:
            return UPPER_Z
        return sample_terr_z(rx, ry)

    # 3) Sculpt & Export All 9 Hero & Architectural FBX Kits (with staggered planks, PCA wood UVs & ground-contact VCs!)
    kit_metas = {}
    kit_specs = [
        ("r11_north_drift",     "SM_CAV_R11_NorthDriftGallery.fbx",     lambda p: KITS.sculpt_north_drift_gallery(p, sample_terr_z)),
        ("r11_north_terrace",   "SM_CAV_R11_NorthTerraceAndStairs.fbx", lambda p: KITS.sculpt_north_terrace_and_stairs(p, sample_terr_z)),
        ("r11_hoist_gantry",    "SM_CAV_R11_HoistGantry.fbx",           lambda p: KITS.sculpt_hoist_gantry(p, sample_terr_z)),
        ("r11_suspended_cage",  "SM_CAV_R11_SuspendedOreCage.fbx",      lambda p: KITS.sculpt_suspended_ore_cage(p)),
        ("r11_west_catwalk",    "SM_CAV_R11_WestCatwalkKit.fbx",        lambda p: KITS.sculpt_west_catwalk_kit(p, sample_terr_z)),
        ("r11_double_winch",    "SM_CAV_R11_DoubleDrumWinch.fbx",       lambda p: KITS.sculpt_double_drum_winch(p)),
        ("r11_east_ramp",       "SM_CAV_R11_EastSwitchbackRamp.fbx",    lambda p: KITS.sculpt_east_switchback_ramp(p, sample_terr_z)),
        ("r11_ore_hopper",      "SM_CAV_R11_OreBunkerHopper.fbx",       lambda p: KITS.sculpt_ore_bunker_hopper(p)),
    ]
    for kkey, fname, fn in kit_specs:
        meta, _ = fn(R11_SRC / fname)
        kit_metas[kkey] = meta

    rail_meta, _ = KITS.sculpt_floor_rail_line(R11_SRC / "SM_CAV_R11_FloorRailLine.fbx", sample_rail_z)
    kit_metas["r11_floor_rails"] = rail_meta

    # Load metadata for reused certified Quixel & R8/R9/R10 assets
    r8_plan  = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    r8_cat   = json.loads((R8_SRC / "r8-assets-catalog.json").read_text(encoding="utf-8"))
    r9_plan  = json.loads((R9_SRC / "r9-split-room-plan.json").read_text(encoding="utf-8"))
    r10_plan = json.loads((R10_SRC / "r10-mine-room01-plan.json").read_text(encoding="utf-8"))
    r3_cat   = json.loads((R8.R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    r8_probe = json.loads((R8.R8_PROD / "r8-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_prod = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R10_MineRoom01")
    r10_probe     = json.loads((r10_prod / "r10-reused-assets-probe.json").read_text(encoding="utf-8"))
    r10_aaa_probe = json.loads((r10_prod / "r10-aaa-props-probe.json").read_text(encoding="utf-8"))

    def get_meta(key: str):
        for d in (
            kit_metas,
            r10_plan.get("kit_metas", {}),
            r9_plan.get("kit_metas", {}),
            r8_plan.get("sculpted_props", {}),
            r8_cat.get("exact_rock_meshes", {}),
            r10_aaa_probe,
            r10_probe,
        ):
            if key in d and isinstance(d[key], dict) and "min_cm" in d[key]:
                return d[key]
        if key in r3_cat.get("fab_meshes", {}):
            return r3_cat["fab_meshes"][key]["variants"][0]
        raise KeyError(f"Missing bounds metadata for key '{key}'")

    # -------------------------------------------------------------------------
    # 4) Assemble Hero Structures & Certified Quixel Props (Zero Floating, Zero Overlaps!)
    # -------------------------------------------------------------------------
    hero_props = [
        # Core 1:1 world-authored architectural assemblies
        {"label": "CAV_R11_NorthDriftGallery",     "key": "r11_north_drift",    "loc": [0.0, 0.0, 0.0],            "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R11_NorthTerraceAndStairs", "key": "r11_north_terrace",  "loc": [0.0, 0.0, 0.0],            "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R11_HoistGantry",           "key": "r11_hoist_gantry",   "loc": [M2_CTR_X, M2_CTR_Y, 0.0],  "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R11_SuspendedOreCage",      "key": "r11_suspended_cage", "loc": [M2_CTR_X, M2_CTR_Y, 0.0],  "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R11_WestCatwalkKit",        "key": "r11_west_catwalk",   "loc": [0.0, 0.0, 0.0],            "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R11_EastSwitchbackRamp",    "key": "r11_east_ramp",      "loc": [0.0, 0.0, 0.0],            "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R11_FloorRailLine",         "key": "r11_floor_rails",    "loc": [0.0, 0.0, 0.0],            "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False},
        # Double-Drum Winch anchored squarely on West Catwalk (Z=0.0, facing +X toward central gantry!)
        {"label": "CAV_R11_DoubleDrumWinch",       "key": "r11_double_winch",   "loc": [KITS.WINCH_XY[0], KITS.WINCH_XY[1], UPPER_Z], "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # Elevated Ore-Bin Hopper & Chute anchored on Mid-East Platform against East cliff (Z=-180.0!)
        {"label": "CAV_R11_OreBunkerHopper",       "key": "r11_ore_hopper",     "loc": [7510.0, -10350.0, MID_Z],  "rot_pyr": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
    ]

    solid_circles = []

    def add_grounded_prop(label, key, xy, yaw=0.0, pitch=0.0, roll=0.0, scale=(1.0, 1.0, 1.0),
                          embed_cm=2.2, mat_tag="default", solid=True, explicit_z=None, tags=None):
        mm = get_meta(key)
        min_z_s = mm["min_cm"][2] * scale[2]
        rad = 0.50 * max((mm["max_cm"][0] - mm["min_cm"][0]) * scale[0], (mm["max_cm"][1] - mm["min_cm"][1]) * scale[1])
        if explicit_z is not None:
            z_base = explicit_z
        else:
            # 5-point footprint sampling on undulating terrain -> ZERO corner floating on sloped quarry ground!
            r_fp = min(rad * 0.65, 65.0)
            zs = []
            for ox, oy in [(0.0, 0.0), (r_fp, 0.0), (-r_fp, 0.0), (0.0, r_fp), (0.0, -r_fp)]:
                h, _ = R8.bvh_ray_down(m2_terr_bvh, xy[0] + ox, xy[1] + oy, start_z=250.0)
                if h is not None:
                    zs.append(h.z)
            z_base = min(zs) if zs else PIT_Z
        z_org = z_base - min_z_s - embed_cm
        rec = {
            "label": label, "key": key,
            "loc": [round(xy[0], 2), round(xy[1], 2), round(z_org, 2)],
            "rot_pyr": [round(pitch, 2), round(yaw, 2), round(roll, 2)],
            "scale": [round(scale[0], 3), round(scale[1], 3), round(scale[2], 3)],
            "mat_tag": mat_tag, "solid": bool(solid), "cast_shadow": True, "affect_df": bool(solid),
        }
        if tags:
            rec["tags"] = tags
        hero_props.append(rec)
        if solid:
            solid_circles.append((xy[0], xy[1], rad, label))
        return rec, z_org + mm["max_cm"][2] * scale[2]

    # A) North Terrace Flanking Supply Clusters (keeping full 7.0m Center Entry & Grand Stair lane 100% open!)
    #    NW Terrace bay (X=4350..4950, Y=-8660..-8880, Z=0.0)
    add_grounded_prop("CAV_R11_NT_OreCartNW",  "r10_mine_ore_cart",   (4760.0, -8700.0), yaw=12.0,  scale=(0.94, 0.94, 0.94), embed_cm=0.5, explicit_z=UPPER_Z)
    _, nw_cr_top = add_grounded_prop("CAV_R11_NT_CrateNW",    "qx_crate_a",    (4380.0, -8660.0), yaw=8.0,   scale=(1.0, 1.0, 1.0), embed_cm=0.4, mat_tag="cav_quixel", explicit_z=UPPER_Z)
    add_grounded_prop("CAV_R11_NT_RopeNW",     "qry_rope",      (4380.0, -8660.0), yaw=28.0,  scale=(1.05, 1.05, 1.05), embed_cm=0.4, mat_tag="cav_quixel", solid=False, explicit_z=nw_cr_top)
    nw_bar_xy = (4270.0, -8760.0)
    add_grounded_prop("CAV_R11_NT_BarrelNW",   "qx_barrel",     nw_bar_xy, yaw=22.0, scale=(0.98, 0.98, 0.98), embed_cm=0.4, mat_tag="cav_quixel", explicit_z=UPPER_Z)
    nw_sk_xy = (4345.0, -8810.0)
    _, ny_s, nr_s = lean_pyr_toward(nw_sk_xy, nw_bar_xy, tilt_deg=11.0)
    add_grounded_prop("CAV_R11_NT_SackNW",     "qx_sack_jute",  nw_sk_xy, yaw=ny_s, roll=nr_s, scale=(0.95, 0.95, 0.95), embed_cm=3.5, mat_tag="cav_quixel", explicit_z=UPPER_Z)

    #    NE Terrace bay (X=6250..6820, Y=-8660..-8880, Z=0.0)
    add_grounded_prop("CAV_R11_NT_OreCartNE",  "r10_mine_ore_cart",   (6360.0, -8710.0), yaw=-14.0, scale=(0.94, 0.94, 0.94), embed_cm=0.5, explicit_z=UPPER_Z)
    ne_cr_xy = (6710.0, -8670.0)
    add_grounded_prop("CAV_R11_NT_CrateNE",    "qx_crate_b",    ne_cr_xy, yaw=-12.0, scale=(1.0, 1.0, 1.0), embed_cm=0.4, mat_tag="cav_quixel", explicit_z=UPPER_Z)
    ne_sk_xy = (6625.0, -8720.0)
    _, ney, ner = lean_pyr_toward(ne_sk_xy, ne_cr_xy, tilt_deg=11.5)
    add_grounded_prop("CAV_R11_NT_SackNE",     "qx_sack_burlap", ne_sk_xy, yaw=ney, roll=ner, scale=(0.94, 0.94, 0.94), embed_cm=3.5, mat_tag="cav_quixel", explicit_z=UPPER_Z)

    # B) West Catwalk Supply Clusters (tucked cleanly along West edge X=3540..3660, leaving >3.4m wide running path!)
    wc_cr1 = (3555.0, -9220.0)
    _, wc1_top = add_grounded_prop("CAV_R11_WC_CrateN",  "qx_crate_a", wc_cr1, yaw=6.0, scale=(1.0, 1.0, 1.0), embed_cm=0.4, mat_tag="cav_quixel", explicit_z=UPPER_Z)
    add_grounded_prop("CAV_R11_WC_BucketN", "qry_bucket", (3555.0, -9220.0), yaw=40.0, scale=(1.0, 1.0, 1.0), embed_cm=0.4, mat_tag="cav_quixel", solid=False, explicit_z=wc1_top)
    wc_bar1 = (3555.0, -9340.0)
    add_grounded_prop("CAV_R11_WC_BarrelN", "qx_barrel", wc_bar1, yaw=18.0, scale=(0.98, 0.98, 0.98), embed_cm=0.4, mat_tag="cav_quixel", explicit_z=UPPER_Z)
    wc_sk1 = (3620.0, -9395.0)
    _, wsy1, wsr1 = lean_pyr_toward(wc_sk1, wc_bar1, tilt_deg=11.0)
    add_grounded_prop("CAV_R11_WC_SackN",   "qx_sack_jute", wc_sk1, yaw=wsy1, roll=wsr1, scale=(0.94, 0.94, 0.94), embed_cm=3.5, mat_tag="cav_quixel", explicit_z=UPPER_Z)

    wc_cr2 = (3555.0, -11150.0)
    add_grounded_prop("CAV_R11_WC_ChestS",  "qx_chest",  wc_cr2, yaw=88.0, scale=(1.0, 1.0, 1.0), embed_cm=0.4, mat_tag="cav_quixel", explicit_z=UPPER_Z)
    wc_bar2 = (3555.0, -11290.0)
    add_grounded_prop("CAV_R11_WC_BarrelS", "qx_barrel", wc_bar2, yaw=-26.0, scale=(0.98, 0.98, 0.98), embed_cm=0.4, mat_tag="cav_quixel", explicit_z=UPPER_Z)
    wc_sk2 = (3622.0, -11245.0)
    _, wsy2, wsr2 = lean_pyr_toward(wc_sk2, wc_bar2, tilt_deg=11.0)
    add_grounded_prop("CAV_R11_WC_SackS",   "qx_sack_burlap", wc_sk2, yaw=wsy2, roll=wsr2, scale=(0.94, 0.94, 0.94), embed_cm=3.5, mat_tag="cav_quixel", explicit_z=UPPER_Z)

    # C) Mid-East Ore Bunker Platform Props (Z = MID_Z = -180.0, tucked neatly beside hopper!)
    me_bar = (7530.0, -10575.0)
    add_grounded_prop("CAV_R11_ME_Barrel",  "qx_barrel", me_bar, yaw=15.0, scale=(0.96, 0.96, 0.96), embed_cm=0.4, mat_tag="cav_quixel", explicit_z=MID_Z)
    me_sk = (7460.0, -10565.0)
    _, mey, mer = lean_pyr_toward(me_sk, me_bar, tilt_deg=11.0)
    add_grounded_prop("CAV_R11_ME_Sack",    "qx_sack_jute", me_sk, yaw=mey, roll=mer, scale=(0.92, 0.92, 0.92), embed_cm=3.5, mat_tag="cav_quixel", explicit_z=MID_Z)

    # D) Sparse, Well-Spaced Waist-High Tactical Cover Islands across the MASSIVE 26m x 22m Dry Central Arena!
    #    (Leaves full 12m central lane under gantry & all stair/ramp toes 100% wide open!)
    #    1) Overturned Rusty Ore Cart on West-Center Arena flank — EXACT 3,660-vertex UE FRotator grounding against m2_terr_bvh!
    #       Rested cleanly on its heavy side frame & wheel rims at roll=82 deg (ZERO underground clipping, ZERO floating!)
    cart_fbx = R10_SRC / "SM_CAV_R10_MineOreCart.fbx"
    cart_v_local, _ = KITS.load_fbx_ue_mesh(cart_fbx)
    tc_xy = (4640.0, -10660.0)
    tc_pitch, tc_yaw, tc_roll = 0.0, 122.0, 82.0
    tc_scale = (0.96, 0.96, 0.96)
    # Exact UE FRotator(Pitch, Yaw, Roll) transform matrix matching UE 5.8 bit-for-bit!
    tc_mat0 = R8.ue_transform_matrix((tc_xy[0], tc_xy[1], 0.0), (tc_pitch, tc_yaw, tc_roll), tc_scale)
    rot_cart_pts = [tc_mat0 @ pv for pv in cart_v_local]
    cart_min_rz = min(p.z for p in rot_cart_pts)
    # Sample terrain under every bottom-contact vertex (within 12 cm of lowest rotated edge) to prevent ANY ground sink!
    z_req_list = []
    for pw in rot_cart_pts:
        if pw.z <= cart_min_rz + 12.0:
            h_tc, _ = R8.bvh_ray_down(m2_terr_bvh, pw.x, pw.y, start_z=250.0)
            if h_tc is not None:
                z_req_list.append(h_tc.z - pw.z)
    # Settle gently 1.8 cm into loose quarry shale dust -> ZERO buried hull, ZERO floating edge!
    tc_z_org = (max(z_req_list) if z_req_list else (PIT_Z - cart_min_rz)) - 1.8
    print(f"[CART-GROUND] CAV_R11_Arena_TippedCartW rot_min_z={cart_min_rz:.2f}cm -> z_org={tc_z_org:.2f}cm (contacts={len(z_req_list)})")
    hero_props.append({
        "label": "CAV_R11_Arena_TippedCartW", "key": "r10_mine_ore_cart",
        "loc": [round(tc_xy[0], 2), round(tc_xy[1], 2), round(tc_z_org, 2)],
        "rot_pyr": [round(tc_pitch, 2), round(tc_yaw, 2), round(tc_roll, 2)],
        "scale": [round(tc_scale[0], 3), round(tc_scale[1], 3), round(tc_scale[2], 3)],
        "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
    })
    solid_circles.append((tc_xy[0], tc_xy[1], 115.0, "CAV_R11_Arena_TippedCartW"))
    # Grounded spilled dark shale ore chunks tumbled right out of the overturned cart's open mouth!
    tc_mat_final = R8.ue_transform_matrix((tc_xy[0], tc_xy[1], tc_z_org), (tc_pitch, tc_yaw, tc_roll), tc_scale)
    mouth_w = tc_mat_final @ Vector((0.0, 0.0, 145.0))
    spill_dir = (Vector((mouth_w.x - tc_xy[0], mouth_w.y - tc_xy[1], 0.0))).normalized()
    spill_side = Vector((-spill_dir.y, spill_dir.x, 0.0))
    for si_o, (rkey_o, fwd_d, lat_d, osc, oyaw) in enumerate([
        ("qry_rubble",        24.0, -44.0, 0.78,  18.0),
        ("qry_rubble",        52.0, -10.0, 0.92,  76.0),
        ("qry_stone_chips_a", 38.0,  34.0, 0.84, 142.0),
        ("qry_stone_chips_a", 78.0, -28.0, 0.72, 215.0),
        ("qry_rubble",        70.0,  22.0, 0.68, 290.0),
    ]):
        ox = mouth_w.x + spill_dir.x * fwd_d + spill_side.x * lat_d
        oy = mouth_w.y + spill_dir.y * fwd_d + spill_side.y * lat_d
        add_grounded_prop(f"CAV_R11_Arena_TippedCartSpill_{si_o}", rkey_o, (ox, oy),
                          yaw=oyaw, scale=(osc, osc * 0.92, osc * 0.74), embed_cm=4.5,
                          mat_tag="mine_wall_rock_pit", solid=False)
    #    2) Cut Limestone Ashlar Stack Cover on East-Center Arena flank (pit-calibrated damp charcoal shale!)
    add_grounded_prop("CAV_R11_Arena_AshlarCoverE", "qry_ashlar_stack_b",   (6480.0, -10420.0), yaw=-22.0, scale=(0.94, 0.94, 0.94), embed_cm=6.5, mat_tag="mine_wall_rock_pit")
    #    3) Parked Loaded Ore Cart flanking South rail corridor
    add_grounded_prop("CAV_R11_Arena_CartSouth",    "r10_mine_ore_cart",    (6040.0, -11480.0), yaw=162.0, scale=(0.96, 0.96, 0.96), embed_cm=2.5)
    #    4) SW Arena Quixel Supply Cover Cluster (Barrel + CrateB + Leaning Sack snugly hugging Crate + Rope)
    sw_bar = (4740.0, -11620.0)
    sw_cr  = (4850.0, -11680.0)
    add_grounded_prop("CAV_R11_Arena_SWBarrel",     "qx_barrel",            sw_bar, yaw=30.0, scale=(1.0, 1.0, 1.0), embed_cm=2.5, mat_tag="cav_quixel")
    _, sw_ctop = add_grounded_prop("CAV_R11_Arena_SWCrate",      "qx_crate_b",           sw_cr, yaw=-16.0, scale=(1.0, 1.0, 1.0), embed_cm=2.5, mat_tag="cav_quixel")
    add_grounded_prop("CAV_R11_Arena_SWRope",       "qry_rope",             sw_cr, yaw=12.0, scale=(1.05, 1.05, 1.05), embed_cm=0.5, mat_tag="cav_quixel", solid=False, explicit_z=sw_ctop)
    sw_sk = (4816.0, -11634.0)
    _, swsy, swsr = lean_pyr_toward(sw_sk, sw_cr, tilt_deg=12.5)
    add_grounded_prop("CAV_R11_Arena_SWSack",       "qx_sack_jute",         sw_sk, yaw=swsy, roll=swsr, scale=(0.96, 0.96, 0.96), embed_cm=4.5, mat_tag="cav_quixel")
    #    5) NE Arena Shoring Log Pile + Ashlar Cover (outside Grand Stair & East Ramp flow!)
    add_grounded_prop("CAV_R11_Arena_LogPileNE",    "r10_shoring_log_pile", (6360.0, -9660.0),  yaw=-24.0, scale=(0.88, 0.88, 0.88), embed_cm=5.0)
    #    6) SE Perimeter Quixel Supply Cluster balancing SW flank (strictly tucked outside East Ramp toe!)
    se_bar = (6510.0, -11880.0)
    add_grounded_prop("CAV_R11_Arena_SEBarrel",     "qx_barrel",            se_bar, yaw=-22.0, scale=(1.0, 1.0, 1.0), embed_cm=2.5, mat_tag="cav_quixel")
    _, se_ctop = add_grounded_prop("CAV_R11_Arena_SECrate",      "qx_crate_a",           (6405.0, -11935.0), yaw=18.0, scale=(1.0, 1.0, 1.0), embed_cm=2.5, mat_tag="cav_quixel")
    add_grounded_prop("CAV_R11_Arena_SERope",       "qry_rope",             (6405.0, -11935.0), yaw=-28.0, scale=(1.05, 1.05, 1.05), embed_cm=0.5, mat_tag="cav_quixel", solid=False, explicit_z=se_ctop)
    se_sk = (6450.0, -11835.0)
    _, sesy, sesr = lean_pyr_toward(se_sk, se_bar, tilt_deg=11.5)
    add_grounded_prop("CAV_R11_Arena_SESack",       "qx_sack_burlap",       se_sk, yaw=sesy, roll=sesr, scale=(0.96, 0.96, 0.96), embed_cm=4.5, mat_tag="cav_quixel")

    # E) South Deep Core Exit Timber Portal + Raised Forged-Iron Portcullis Gate (MineBranch.DeepCore!)
    h_sp, _ = R8.bvh_ray_down(m2_terr_bvh, KITS.SOUTH_PORTAL_XY[0], KITS.SOUTH_PORTAL_XY[1], start_z=200.0)
    sp_z = h_sp.z if h_sp is not None else PIT_Z
    hero_props.append({
        "label": "CAV_R11_DeepCore_TimberPortal", "key": "r9_mine_portal",
        "loc": [KITS.SOUTH_PORTAL_XY[0], KITS.SOUTH_PORTAL_XY[1], round(sp_z, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "mine_oak", "solid": True, "cast_shadow": True, "affect_df": True,
        "tags": ["MineBranch.DeepCore"],
    })
    hero_props.append({
        "label": "CAV_R11_DeepCore_Portcullis", "key": "r9_portcullis",
        "loc": [KITS.SOUTH_PORTAL_XY[0], KITS.SOUTH_PORTAL_XY[1] - 42.0, round(sp_z + 232.0, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        "tags": ["DungeonRoomGate.Slot", "MineBranch.DeepCore"],
    })

    # -------------------------------------------------------------------------
    # 5) Perimeter Dark Karst Boulders, Ground-Matched 3D Rubble & High Overhead Stalactites!
    #    Strictly ZERO intrusion into the 26m x 22m wide-open dry central arena!
    # -------------------------------------------------------------------------
    hism_instances = []
    rng = random.Random(20261202)

    def clear_of_arena_and_structures(x: float, y: float, rad: float) -> bool:
        # Keep the MASSIVE central combat arena open (only allow boulders strictly on outer perimeter!)
        if 4420.0 - rad <= x <= 6680.0 + rad and -11880.0 - rad <= y <= -9420.0 + rad:
            return False
        # Keep North Terrace, Grand Stairs, West Catwalk/Stairs, East Ramp & South Exit corridor 100% clear!
        if y > -9120.0 - rad:
            return False
        if abs(x - M2_CTR_X) < 380.0 + rad and y < -11850.0 + rad:
            return False
        if x < 4680.0 + rad and -12300.0 - rad <= y <= -9280.0 + rad:
            return False
        if x > 6550.0 - rad and -11950.0 - rad <= y <= -8800.0 + rad:
            return False
        for sx, sy, sr, _ in solid_circles:
            if math.hypot(x - sx, y - sy) < sr + rad + 45.0:
                return False
        return True

    # 5a) Perimeter Wall-Foot Karst Boulders (SW & SE deep rock corners + South flank walls -> frame the arena!)
    boulder_keys = ["boulder_mossy_wet", "r8_boulder_wet_a", "r8_boulder_wet_b"]
    boulder_seeds = [
        (4280.0, -12240.0, 1.35), (4650.0, -12360.0, 1.25), (4980.0, -12400.0, 1.15),
        (6120.0, -12380.0, 1.18), (6480.0, -12280.0, 1.32), (6880.0, -12120.0, 1.28),
        (4140.0, -11850.0, 1.10), (7050.0, -11900.0, 1.16), (3420.0, -12220.0, 1.25),
    ]
    for bx, by, bsc in boulder_seeds:
        bkey = rng.choice(boulder_keys)
        mm = get_meta(bkey)
        scale = (bsc, bsc * rng.uniform(0.90, 1.12), bsc * rng.uniform(0.72, 0.86))
        rad = 0.50 * max(mm["max_cm"][0] - mm["min_cm"][0], mm["max_cm"][1] - mm["min_cm"][1]) * max(scale[0], scale[1])
        if not clear_of_arena_and_structures(bx, by, rad * 0.7):
            continue
        if VDB.eval_point_sdf(bx, by, PIT_Z + 45.0) > -(rad * 0.55):
            continue
        # 9-point footprint check for rock-solid grounding!
        zs = []
        for dx_o, dy_o in [(0, 0), (rad * 0.6, 0), (-rad * 0.6, 0), (0, rad * 0.6), (0, -rad * 0.6)]:
            hp, _ = R8.bvh_ray_down(m2_terr_bvh, bx + dx_o, by + dy_o, start_z=200.0)
            if hp is not None:
                zs.append(hp.z)
        if len(zs) < 5 or (max(zs) - min(zs)) > 36.0:
            continue
        z_lo = min(zs)
        h_s = (mm["max_cm"][2] - mm["min_cm"][2]) * scale[2]
        z_org = z_lo - mm["min_cm"][2] * scale[2] - h_s * 0.36
        hism_instances.append({
            "key": bkey, "loc": [round(bx, 2), round(by, 2), round(z_org, 2)],
            "rot_pyr": [round(rng.uniform(-4.0, 4.0), 2), round(rng.uniform(-180.0, 180.0), 2), round(rng.uniform(-4.0, 4.0), 2)],
            "scale": [round(scale[0], 3), round(scale[1], 3), round(scale[2], 3)],
            "mat_tag": "mine_boulder", "solid": True, "cast_shadow": True,
        })

    # 5b) SKILL Ground-Contact Bedded Talus Collars & Scattered Quarry Shale Debris
    #     Per terrain-and-surfaces.md & ground-surface-material.md:
    #     - Dense bedded stone collars (38-52% embedded!) hugging ALL 4 Gantry plinths, North Retaining Wall buttresses,
    #       East Ramp stone foot, West Catwalk outer pier line, South Portal jambs & cover props!
    #     - Pit-calibrated MI_CAV_R11_MineWallRockPit ("mine_wall_rock_pit") for natural damp ground-contact transition!
    def emit_bedded_rubble(px: float, py: float, sc_lo=0.70, sc_hi=1.18, embed_frac=0.42, allow_steep=False):
        hp, hn = R8.bvh_ray_down(m2_terr_bvh, px, py, start_z=200.0)
        if hp is None or hn.z < (0.72 if allow_steep else 0.84) or hp.z < WATER_Z + 8.0:
            return
        rkey = rng.choice(["qry_rubble", "qry_stone_chips_a"])
        mm = get_meta(rkey)
        sc_xy = rng.uniform(sc_lo, sc_hi)
        sc_z  = sc_xy * rng.uniform(0.58, 0.84)
        h_s = (mm["max_cm"][2] - mm["min_cm"][2]) * sc_z
        # Slope-aligned pitch/roll so bedded rubble hugs undulating terrain mounds naturally!
        z_org = hp.z - mm["min_cm"][2] * sc_z - max(4.5, h_s * embed_frac)
        hism_instances.append({
            "key": rkey, "loc": [round(px, 2), round(py, 2), round(z_org, 2)],
            "rot_pyr": [round(rng.uniform(-7.0, 7.0), 2), round(rng.uniform(-180.0, 180.0), 2), round(rng.uniform(-7.0, 7.0), 2)],
            "scale": [round(sc_xy, 3), round(sc_xy * rng.uniform(0.84, 1.16), 3), round(sc_z, 3)],
            "mat_tag": "mine_wall_rock_pit", "solid": False, "cast_shadow": True,
        })

    # Tight 360-deg bedded talus skirts hugging all 4 Gantry Stone Plinths (radius 95..155 cm around plinth base!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            gx, gy = M2_CTR_X + sx * KITS.GANTRY_HX, M2_CTR_Y + sy * KITS.GANTRY_HY
            for ai in range(7):
                ang = (2.0 * math.pi * ai / 7.0) + rng.uniform(-0.22, 0.22)
                dist = rng.uniform(96.0, 152.0)
                emit_bedded_rubble(gx + dist * math.cos(ang), gy + dist * math.sin(ang), 0.78, 1.28, 0.44, allow_steep=True)

    # North Retaining Wall & Buttress Toe Talus Skirt (X=4120..5140 & 5960..6960 along Y=-9080..-9220!)
    for bx in (4200.0, 4440.0, 4680.0, 4920.0, 5130.0, 5970.0, 6180.0, 6420.0, 6660.0, 6900.0):
        emit_bedded_rubble(bx + rng.uniform(-35, 35), -9125.0 + rng.uniform(-35, 25), 0.85, 1.32, 0.44, allow_steep=True)
        emit_bedded_rubble(bx + rng.uniform(-55, 55), -9215.0 + rng.uniform(-35, 25), 0.62, 1.02, 0.46, allow_steep=True)

    # Grand Stair Foot Newel Collars & East Switchback Ramp Stone Wall Foot Skirt
    for cx in (5140.0, 5960.0):
        for _ in range(3):
            emit_bedded_rubble(cx + rng.uniform(-55, 55), -9635.0 + rng.uniform(-55, 45), 0.68, 1.08, 0.44, allow_steep=True)
    for ey in (-9220.0, -9520.0, -9820.0, -10120.0, -10420.0, -10720.0, -11040.0, -11360.0):
        ex_base = 6960.0 if ey > -10650.0 else lerp(6960.0, 6780.0, (-10650.0 - ey) / 1150.0)
        emit_bedded_rubble(ex_base + rng.uniform(-55, 25), ey + rng.uniform(-45, 45), 0.78, 1.24, 0.44, allow_steep=True)

    # West Catwalk Outer Plinth Edge, South Portal Jambs, Tipped Cart Spill, Cover Bases & Rail Ballast Shoulders
    rubble_anchors = [
        # Tipped ore cart spilled ore rubble & East ashlar cover base
        (4560.0, -10520.0), (4740.0, -10610.0), (4760.0, -10780.0), (4640.0, -10500.0),
        (6560.0, -10320.0), (6360.0, -10540.0), (6520.0, -10560.0),
        # South portal jamb collars & SW/SE perimeter supply bases
        (5290.0, -12430.0), (5810.0, -12430.0), (5060.0, -12220.0), (6040.0, -12220.0),
        (4440.0, -11220.0), (4680.0, -11780.0), (6600.0, -11240.0), (6440.0, -11780.0),
        # West catwalk dry bank shoulder along seepage lip
        (4220.0, -9840.0), (4240.0, -10240.0), (4210.0, -10680.0), (4240.0, -11120.0),
        # Rail ballast flanking stone chips (hugging sculpted ballast berm shoulders!)
        (5365.0, -9840.0), (5735.0, -9960.0), (5365.0, -10360.0), (5735.0, -10640.0),
        (5365.0, -11120.0), (5735.0, -11460.0), (5365.0, -11920.0), (5735.0, -12080.0),
    ]
    for rx, ry in rubble_anchors:
        for _ in range(2):
            emit_bedded_rubble(rx + rng.uniform(-65.0, 65.0), ry + rng.uniform(-65.0, 65.0), 0.65, 1.08, 0.42)

    # 5c) Restrained High Overhead Dark Shale Stalactites (5-Point Ceiling Footprint Raycast -> 0 exposed top caps!)
    #     Bound directly to MI_CAV_R10_MineWallRock ("mine_wall_rock") so they match Room 4's deep charcoal shale ceiling
    #     (NOT Room 1's pale limestone VC.a=0.0 karst_stalactite material)!
    stal_keys = ["r8_stal_hero", "r8_stal_curtain", "r8_stal_med", "r8_stal_drip"]
    stal_candidates = [
        (4350.0, -9550.0, "r8_stal_curtain", 1.15), (6750.0, -9550.0, "r8_stal_curtain", 1.15),
        (4150.0, -10450.0, "r8_stal_hero",   1.05), (6950.0, -10450.0, "r8_stal_hero",   1.05),
        (4450.0, -11450.0, "r8_stal_curtain",1.10), (6650.0, -11450.0, "r8_stal_curtain",1.10),
        (5050.0, -9350.0, "r8_stal_med",     1.12), (6050.0, -9350.0, "r8_stal_med",     1.12),
        (4950.0, -11650.0, "r8_stal_med",    1.15), (6150.0, -11650.0, "r8_stal_med",    1.15),
        (5550.0, -9220.0, "r8_stal_drip",    1.18), (5550.0, -11850.0, "r8_stal_drip",   1.18),
        (4650.0, -10100.0, "r8_stal_med",    1.05), (6450.0, -10100.0, "r8_stal_med",    1.05),
        (4650.0, -11000.0, "r8_stal_med",    1.05), (6450.0, -11000.0, "r8_stal_med",    1.05),
        (5150.0, -10550.0, "r8_stal_drip",   1.08), (5950.0, -10550.0, "r8_stal_drip",   1.08),
        (3920.0, -9900.0, "r8_stal_drip",    1.05), (7180.0, -9900.0, "r8_stal_drip",    1.05),
    ]
    stal_count = 0
    for sx, sy, skey, ssc in stal_candidates:
        mm = get_meta(skey)
        rad = 0.42 * max(mm["max_cm"][0] - mm["min_cm"][0], mm["max_cm"][1] - mm["min_cm"][1]) * ssc
        hits = []
        for ox, oy in [(0, 0), (rad, 0), (-rad, 0), (0, rad), (0, -rad)]:
            hp, hn, _, _ = vdb_bvh.ray_cast(Vector((sx + ox, sy + oy, 300.0)), Vector((0.0, 0.0, 1.0)), 1800.0)
            if hp is not None and hn.z < -0.25:
                hits.append(hp.z)
        if len(hits) < 5 or (max(hits) - min(hits)) > 88.0:
            continue
        z_anchor = min(hits) + 18.0
        tip_z = z_anchor + mm["min_cm"][2] * ssc
        if tip_z < 680.0:  # Strictly stay high above gantry crossbeams & catwalks!
            continue
        hism_instances.append({
            "key": skey, "loc": [round(sx, 2), round(sy, 2), round(z_anchor, 2)],
            "rot_pyr": [round(rng.uniform(-2.0, 2.0), 2), round(rng.uniform(-180.0, 180.0), 2), round(rng.uniform(-2.0, 2.0), 2)],
            "scale": [round(ssc, 3), round(ssc * rng.uniform(0.92, 1.08), 3), round(ssc * rng.uniform(0.88, 1.08), 3)],
            "mat_tag": "mine_wall_rock", "solid": False, "cast_shadow": True,
        })
        stal_count += 1

    # -------------------------------------------------------------------------
    # 6) SUBTERRANEAN HORROR CHIAROSCURO LIGHTING PLAN (100% ue5-lighting-workflow!)
    #    Eliminates old flat low-k (2.2-2.6) giant-radius (25-44m) floodlights!
    #    Uses empirically calibrated high-falloff k=5.5..6.5 compact focal pools (InvExp=0.76, NoShadow, Vol=0, MaxDraw=6000)
    #    with ~50% intentional dark horror negative space so the player's Torch/Staff feels vital:
    #      - Warm-amber tactical beacons at Terrace stair head, West Winch, East Ramp/Hopper & SW Stairs
    #      - Cold eerie steel-mineral arena center & dramatic mineral-blue silhouettes on Ore Cage, Sheaves & Portcullis
    #      - Deep shadow voids along outer karst flanks, vault ribs & under catwalk (faint teal whisper on seepage water!)
    # -------------------------------------------------------------------------
    bounce_lights = [
        # 1) North Drift Tight Entry Reveal (narrow claustrophobic tunnel lead-in)
        {"label": "CAV_R11_Bounce_NorthDrift",       "loc": [5550.0,  -7940.0,  255.0], "intensity": 16.50, "radius": 1750.0, "falloff_exp": 6.2, "rgb": [174, 178, 184]},
        # 2) North Terrace Stair-Head Warm Amber Beacon (draws eye to 7m Grand Stairs & varied DeckPlanks!)
        {"label": "CAV_R11_Bounce_NorthTerrace",     "loc": [5550.0,  -8820.0,  245.0], "intensity": 23.50, "radius": 2300.0, "falloff_exp": 6.0, "rgb": [216, 174, 128]},
        # 3) Central Gantry Core Pool (carves undulating karst bedrock, ballast berm & dark sleepers; outer edges drop to abyss!)
        {"label": "CAV_R11_Bounce_ArenaCenter",      "loc": [5550.0, -10550.0,  210.0], "intensity": 25.50, "radius": 2950.0, "falloff_exp": 5.6, "rgb": [156, 176, 198]},
        # 4) Suspended Tilted Ore Cage Eerie Mineral Rim (rich weathered-oak gantry + dramatic cage silhouette against dark vault!)
        {"label": "CAV_R11_Bounce_GantryCageRim",    "loc": [5550.0, -10580.0,  560.0], "intensity": 19.50, "radius": 2350.0, "falloff_exp": 6.0, "rgb": [116, 158, 208]},
        # 5) High Cathedral Crown Sheaves Whisper (faint cold glint on twin 2.8m iron wheels & high stalactites!)
        {"label": "CAV_R11_Bounce_VaultSheaves",     "loc": [5550.0, -10550.0, 1260.0], "intensity": 22.00, "radius": 3100.0, "falloff_exp": 5.6, "rgb": [112, 154, 206]},
        # 6) West Catwalk Winch Focal Pool (warm-rust pinpoint catching geared iron winch drums & staggered catwalk planks!)
        {"label": "CAV_R11_Bounce_WestWinchFocal",   "loc": [3940.0, -10480.0,  265.0], "intensity": 26.00, "radius": 2050.0, "falloff_exp": 6.2, "rgb": [218, 176, 130]},
        # 7) West Seepage Trench Faint Abyssal Teal Sheen (reveals water & damp pier footings under dark catwalk!)
        {"label": "CAV_R11_Bounce_WestSumpWhisper",  "loc": [3920.0, -10500.0, -145.0], "intensity": 14.50, "radius": 1850.0, "falloff_exp": 6.4, "rgb": [ 96, 158, 206]},
        # 8) SW Stair Toe & Supply Cover Pool (warm-neutral orientation cue; deep corner behind stays dark!)
        {"label": "CAV_R11_Bounce_SWStairHint",      "loc": [4420.0, -11680.0,  -30.0], "intensity": 18.50, "radius": 1900.0, "falloff_exp": 6.3, "rgb": [186, 174, 156]},
        # 8b) Symmetric NW Corner Timber Landing Cue (mirrors EastRampTop so NW deck & WestCatwalk entry read clearly!)
        {"label": "CAV_R11_Bounce_NWCornerDeck",     "loc": [3820.0,  -8920.0,  210.0], "intensity": 18.50, "radius": 1850.0, "falloff_exp": 6.3, "rgb": [212, 174, 132]},
        # 9) East Upper Ramp Entry Cue (reveals staggered DeckPlanks & incline rails!)
        {"label": "CAV_R11_Bounce_EastRampTop",      "loc": [7240.0,  -9340.0,  200.0], "intensity": 18.50, "radius": 1850.0, "falloff_exp": 6.3, "rgb": [212, 174, 132]},
        # 10) Mid-East Ore Bunker Hopper Focal Pool (carves hopper chute silhouette out of dark East cliff!)
        {"label": "CAV_R11_Bounce_EastHopperFocal",  "loc": [7180.0, -10460.0,  145.0], "intensity": 24.50, "radius": 2200.0, "falloff_exp": 6.1, "rgb": [214, 172, 128]},
        # 11) SE Ramp Foot & Retaining Skirt Cue (grounds lower switchback leg into undulating pit!)
        {"label": "CAV_R11_Bounce_EastRampFoot",     "loc": [6860.0, -11580.0,  -60.0], "intensity": 16.00, "radius": 1900.0, "falloff_exp": 6.3, "rgb": [182, 174, 162]},
        # 12) South DeepCore Portal Threshold Dim Rim (reads portal jambs & ballast-buried dark sleepers!)
        {"label": "CAV_R11_Bounce_SouthGateFront",   "loc": [5550.0, -12240.0, -105.0], "intensity": 17.50, "radius": 1900.0, "falloff_exp": 6.3, "rgb": [146, 168, 194]},
        # 13) South DeepCore Abyss Backlight (ominous cold indigo glow behind raised forged-iron Portcullis teeth!)
        {"label": "CAV_R11_Bounce_SouthGateAbyss",   "loc": [5550.0, -13020.0, -150.0], "intensity": 30.00, "radius": 2150.0, "falloff_exp": 5.8, "rgb": [ 96, 154, 226]},
    ]

    plan = {
        "batch": "QuarryCavern-R11-MineRoom02-WideGantryArena",
        "terrain_fbx": str(terr_fbx),
        "terrain_bounds": terr_bounds,
        "pit_z": PIT_Z,
        "upper_z": UPPER_Z,
        "mid_z": MID_Z,
        "water_z": WATER_Z,
        "kit_metas": kit_metas,
        "hero_props": hero_props,
        "hism_instances": hism_instances,
        "bounce_lights": bounce_lights,
        "summary": {
            "kits": len(kit_metas),
            "hero_props": len(hero_props),
            "hism_total": len(hism_instances),
            "stalactites": stal_count,
            "bounce_lights": len(bounce_lights),
        },
    }
    PLAN_JSON.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MINE_ROOM02_BLENDER_BUILD_OK -> {PLAN_JSON} | {json.dumps(plan['summary'])}")


if __name__ == "__main__":
    main()
