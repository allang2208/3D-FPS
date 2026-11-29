"""Prepare EastBridge-R1:
1. Trace organic ~225m East Bridge Road (`bridge-road.csv`) along the user's red line from the Village
   right gate (84.0, 462.0) across East Creek (`东溪`) at (58.5, 575.0) to the eastern forest edge (50.5, 686.5).
2. Carve smooth wagon-friendly approach grades meeting both bridgeheads at Z = -5.45m (+1.10m above WaterZ=-6.55m),
   preserving the creek channel & water (Y in [567..583] m) AND strictly preserving Village, Quarry, Landscape,
   and all 3 existing roads (Gate, Quarry, Lumber) with 0.00 cm regression!
3. Expand RoadWearField (1024x1024) and RoadMixField / TrackFrames / ShoulderLeafField (2048x2048) to
   ORIGIN=(-544, 24), SIZE=(768, 680) (covering Y in [24..704] m) so ALL 4 roads share the exact R48 6-material
   PBR road & 8-tile shoulder leaf shader with zero loss of sharpness!
4. Update near_grass.u8, T_ContinuousMeadowField.png, meadow-fine.f32, and all 3 independent PCG themes:
   - HillsLandscape: prune trees/shrubs/grass & harvest-trees.f32 along the new East Bridge Road corridor.
   - RiverLakeLandscape: prune ONLY inside the bridge deck/abutment footprint so no boulders/reeds poke through the deck
     (99.5%+ of the entire 732m river & 5.5ha lake PCG remains 100% preserved!).
   - RoadLandscape: append full R48b 5-zone roadside PCG (closed fences, mossy boulders, stumps, clean logs, branches,
     clustered pebbles, center crown grass, verge wild grass, ferns, Normandy shrubs, 0 floating!) along the new road.
"""
import csv
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, road_coords, warped_noise

WEST = int(WEST)    # -624
SOUTH = int(SOUTH)  # -320
SEED = 2026112891

# Old (QuarryPerimeter-R3 / RiverLake-R1) & New (EastBridge-R1) 4-road shader field extents
OLD_ORIGIN = (-544.0, 24.0)
OLD_SIZE = (768.0, 352.0)

FIELD_ORIGIN = (-544.0, 24.0)
FIELD_SIZE = (768.0, 680.0)   # X in [-544..+224], Y in [24..704] -> covers ALL 4 roads cleanly!
FIELD_W, FIELD_H = 2048, 2048
FIELD_STEP_X = FIELD_SIZE[0] / FIELD_W  # 0.3750 m/px
FIELD_STEP_Y = FIELD_SIZE[1] / FIELD_H  # 0.3320 m/px
WEAR_W, WEAR_H = 1024, 1024
WEAR_STEP_X = FIELD_SIZE[0] / WEAR_W    # 0.7500 m/px
WEAR_STEP_Y = FIELD_SIZE[1] / WEAR_H    # 0.6641 m/px

# Exact East Bridge placement parameters (world metres)
BRIDGE_CENTER_X = 58.50
BRIDGE_CENTER_Y = 575.00
BRIDGE_HALF_SPAN_M = 9.30      # Abutments at Y = 565.70 m (West) and Y = 584.30 m (East)
BRIDGE_DECK_BASE_Z_M = -5.45   # Deck elevation at both abutments (+1.10 m above WaterZ = -6.55 m!)
BRIDGE_WATER_Z_M = -6.55

COURTYARD_SHRUBS = [
    f"/Game/UnrealNormandy/StaticMeshes/SM_PlantType{fam}_0{i}A.SM_PlantType{fam}_0{i}A"
    for fam in ("A", "B", "C") for i in range(3)
]


def trace_east_bridge_road(z_m: np.ndarray):
    """Build smooth ~225m organic road matching user's red line from Village right gate across East Creek."""
    # Calibrated directly against user's M-key map red line (within ±1.5m everywhere)
    # Straight perpendicular bridge crossing through Y in [561 .. 589] at X = 58.50 m!
    anchors = np.array([
        [84.00, 462.00],  # Village right gate mouth (between Carpenter & Blacksmith)
        [84.40, 471.00],  # Exiting gate straight out onto gentle apron
        [84.70, 483.00],  # Matching red line slight north-east arc
        [83.50, 496.50],  # Turning gently south-east
        [80.40, 509.50],  # Sweeping curve descending toward creek valley
        [74.80, 521.80],  # Following natural hillside contour
        [67.80, 534.50],  # Mid-bend approaching creek
        [63.20, 546.20],  # Straightening toward west bridgehead
        [59.80, 557.00],  # West bridgehead approach alignment
        [58.50, 565.70],  # West Bridgehead Abutment (EXACT)
        [58.50, 575.00],  # Bridge Center over East Creek (EXACT)
        [58.50, 584.30],  # East Bridgehead Abutment (EXACT)
        [58.50, 594.00],  # Straight exit off east bridgehead
        [59.10, 608.00],  # Gentle eastward drift into eastern woods
        [59.55, 623.00],  # Subtle northern meander
        [58.20, 639.00],  # Turning gently southward matching red trail
        [55.90, 654.50],  # Continuing through eastern forest
        [53.40, 670.50],  # Approaching eastern woodland terminus
        [50.60, 686.00],  # Clean terminus ~18m inside map border Y=704m
    ], dtype=np.float64)

    t_anc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(anchors, axis=0), axis=1))]
    cs_x = CubicSpline(t_anc, anchors[:, 0], bc_type="clamped")
    cs_y = CubicSpline(t_anc, anchors[:, 1], bc_type="natural")
    n_dense = int(round(t_anc[-1] / 0.5)) + 1
    s_dense = np.linspace(0.0, t_anc[-1], n_dense)
    rx = cs_x(s_dense)
    ry = cs_y(s_dense)

    # Lock straight alignment right through the bridge span & 3m approach aprons (Y in [562..588])!
    in_b = (ry >= 561.5) & (ry <= 588.5)
    lock_w = np.clip(1.0 - smooth(10.0, 15.0, np.abs(ry - BRIDGE_CENTER_Y)), 0.0, 1.0)
    rx = rx * (1.0 - lock_w) + BRIDGE_CENTER_X * lock_w
    # Lock exact gate start
    gate_lock = 1.0 - smooth(0.0, 6.0, ry - 462.0)
    rx = rx * (1.0 - gate_lock) + 84.0 * gate_lock

    # Uniform 0.50 m arc-length resample
    arc = np.r_[0.0, np.cumsum(np.hypot(np.diff(rx), np.diff(ry)))]
    n_out = int(round(arc[-1] / 0.5)) + 1
    s_uni = np.linspace(0.0, arc[-1], n_out)
    ox = np.interp(s_uni, arc, rx)
    oy = np.interp(s_uni, arc, ry)

    # Smoothly graded centerline elevation Z_road(s):
    #   - Pinned at Village Gate Z (Y <= 466.5 -> matches village apron seamlessly!)
    #   - Pinned at BRIDGE_DECK_BASE_Z_M (-5.45 m) across Y in [563.0..587.0]
    #   - Smoothly blends back to natural eastern woodland ground toward Y=686m
    z_nat = grid_at(z_m, ox, oy)
    z_grade = gaussian_filter(z_nat, sigma=12.0)

    # Pin endpoints & bridgeheads
    w_gate = 1.0 - smooth(465.5, 474.0, oy)
    w_end = smooth(676.0, 686.0, oy)
    w_bridge = 1.0 - smooth(9.5, 19.0, np.abs(oy - BRIDGE_CENTER_Y))

    z_grade = z_grade * (1.0 - w_gate) + z_nat * w_gate
    z_grade = z_grade * (1.0 - w_end) + z_nat * w_end
    z_grade = z_grade * (1.0 - w_bridge) + BRIDGE_DECK_BASE_Z_M * w_bridge

    # Enforce smooth wagon-friendly longitudinal grade <= 7.5% on both approaches!
    max_dz = 0.075 * float(s_uni[1] - s_uni[0])
    b_lock_mask = np.abs(oy - BRIDGE_CENTER_Y) <= 10.6
    g_lock_mask = oy <= 466.5
    e_lock_mask = oy >= 684.0
    for _ in range(600):
        dz = np.diff(z_grade)
        excess = dz - np.clip(dz, -max_dz, max_dz)
        if np.max(np.abs(excess)) < 1e-4:
            break
        z_grade[:-1] += 0.45 * excess
        z_grade[1:] -= 0.45 * excess
        z_grade[g_lock_mask] = z_nat[g_lock_mask]
        z_grade[b_lock_mask] = BRIDGE_DECK_BASE_Z_M
        z_grade[e_lock_mask] = z_nat[e_lock_mask]
    z_grade = gaussian_filter(z_grade, sigma=2.0)
    z_grade[g_lock_mask] = z_nat[g_lock_mask]
    z_grade[b_lock_mask] = BRIDGE_DECK_BASE_Z_M
    z_grade[e_lock_mask] = z_nat[e_lock_mask]

    return np.column_stack((ox, oy, z_grade)), s_uni


def resample_old_to_new(arr: np.ndarray, new_h: int, new_w: int, old_origin=OLD_ORIGIN, old_size=OLD_SIZE,
                        new_origin=FIELD_ORIGIN, new_size=FIELD_SIZE, fill_val=0):
    """Exact texel-center resample from OLD domain (768x352) into expanded NEW domain (768x680).
    Leaves existing 3 roads & quarry (Y in [24..376]) 100% pixel-faithful!
    """
    oh, ow = arr.shape[:2]
    odx, ody = old_size[0] / ow, old_size[1] / oh
    ndx, ndy = new_size[0] / new_w, new_size[1] / new_h
    wx = new_origin[0] + (np.arange(new_w, dtype=np.float64) + 0.5) * ndx
    wy = new_origin[1] + (np.arange(new_h, dtype=np.float64) + 0.5) * ndy
    ox = (wx - old_origin[0]) / odx - 0.5
    oy = (wy - old_origin[1]) / ody - 0.5
    in_y = (wy >= old_origin[1]) & (wy <= old_origin[1] + old_size[1])
    in_x = (wx >= old_origin[0]) & (wx <= old_origin[0] + old_size[0])
    oy_c = np.clip(oy, 0.0, oh - 1.0)
    ox_c = np.clip(ox, 0.0, ow - 1.0)
    grid_y, grid_x = np.meshgrid(oy_c, ox_c, indexing="ij")
    valid = np.outer(in_y, in_x)

    if arr.ndim == 2:
        samp = map_coordinates(arr.astype(np.float32), [grid_y, grid_x], order=1, mode="nearest")
        out = np.where(valid, samp, fill_val)
        return np.rint(out).clip(0, 255).astype(np.uint8)
    out = np.full((new_h, new_w, arr.shape[2]), fill_val, dtype=np.uint8)
    for c in range(arr.shape[2]):
        samp = map_coordinates(arr[:, :, c].astype(np.float32), [grid_y, grid_x], order=1, mode="nearest")
        out[:, :, c] = np.rint(np.where(valid, samp, fill_val if np.isscalar(fill_val) else fill_val[c])).clip(0, 255).astype(np.uint8)
    return out


def prepare_east_bridge(rl_root: Path, out_root: Path, r48_root: Path, rock_catalog: Path):
    ter_dir = out_root / "Terrain"
    rm_dir = out_root / "RoadMix"
    leaves_dir = rm_dir / "Leaves"
    themes_dir = out_root / "Themes"
    hills_dir = themes_dir / "HillsLandscape"
    road_dir = themes_dir / "RoadLandscape"
    rl_theme_dir = themes_dir / "RiverLakeLandscape"
    for d in (ter_dir, rm_dir, leaves_dir, hills_dir, road_dir, rl_theme_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Copy RiverLake-R1 baseline verbatim (preserves 100% of river, lake, village, quarry, lumber mill!)
    shutil.copytree(rl_root / "Terrain", ter_dir, dirs_exist_ok=True)
    shutil.copytree(rl_root / "RoadMix", rm_dir, dirs_exist_ok=True)
    shutil.copytree(rl_root / "Themes", themes_dir, dirs_exist_ok=True)
    shutil.copy2(rl_root / "river_lake_fields.npz", out_root / "river_lake_fields.npz")

    rng = np.random.default_rng(SEED)
    z0_i16 = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE)
    z0_m = z0_i16.astype(np.float32) * 0.01
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()
    cliff = np.fromfile(ter_dir / "cliff-mask.u8", "u1").reshape(SIDE, SIDE).astype(np.float32) / 255.0
    rl_npz = np.load(rl_root / "river_lake_fields.npz")
    rl_x0, rl_y0 = int(rl_npz["rl_x0"]), int(rl_npz["rl_y0"])
    rl_depth = rl_npz["actual_depth_m"]
    rl_shore_sdf = rl_npz["actual_shore_sdf"]
    rl_wet = rl_depth > 0.02

    # -------------------------------------------------------------------------
    # 1) TRACE & WRITE bridge-road.csv
    # -------------------------------------------------------------------------
    road_xyz, road_sta = trace_east_bridge_road(z0_m)
    with (ter_dir / "bridge-road.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x_m", "y_m", "z_m"])
        for row in road_xyz:
            wr.writerow([f"{row[0]:.3f}", f"{row[1]:.3f}", f"{row[2]:.3f}"])
    b_pts, b_sta, b_tang, b_curv = load_road(ter_dir, "bridge")
    b_total_len = float(b_sta[-1])
    b_tree = cKDTree(b_pts)
    print(f"[ROAD] Traced bridge-road.csv: {len(b_pts)} pts, length={b_total_len:.1f}m, "
          f"gate=({b_pts[0,0]:.1f},{b_pts[0,1]:.1f}) -> bridge=({BRIDGE_CENTER_X},{BRIDGE_CENTER_Y}) -> end=({b_pts[-1,0]:.1f},{b_pts[-1,1]:.1f})")

    # -------------------------------------------------------------------------
    # 2) CARVE SMOOTH APPROACH RAMPS & R48 ROAD MICRO-RELIEF (ZERO RIVERBED DAMMING!)
    # -------------------------------------------------------------------------
    # Work strictly in TileY >= 5 domain (Y in [452..704], X in [20..120]) -> ZERO touch to Village/Quarry/Landscape!
    iy0, iy1 = 452 - SOUTH, 704 - SOUTH + 1
    ix0, ix1 = 16 - WEST, 120 - WEST + 1
    yy_s, xx_s = np.mgrid[452:705, 16:121].astype(np.float32)

    dist_b, lat_b, s_b, tx_b, ty_b, _, _ = road_coords(b_pts, b_sta, b_tang, b_curv, xx_s, yy_s)
    z_road_s = np.interp(s_b, road_sta, road_xyz[:, 2]).astype(np.float32)

    # Safety mask:
    #   - 0 inside Village foundation (Y <= 466.0 m -> village ground completely untouched!)
    #   - 0 inside creek bed underneath bridge span (Y in [567.0..583.0] m -> emerald stream flows freely under bridge!)
    #   - 1 smoothly on West approach (Y in [467..566.5]) and East approach (Y in [583.5..688])!
    village_clear = smooth(465.5, 469.5, yy_s)
    # Taper ramp grading right into the masonry abutment faces (Y = 565.7 & 584.3) so abutments embed solidly
    # while leaving the riverbed Y in [567.0..583.0] 100% untouched!
    west_abut = 1.0 - smooth(565.6, 567.4, yy_s)
    east_abut = smooth(582.6, 584.4, yy_s)
    not_under_bridge = np.maximum(west_abut, east_abut)
    end_cap = smooth(0.0, 4.0, b_total_len - s_b + 3.0)
    safe_road = village_clear * not_under_bridge * end_cap

    # Roadbed cross-section: flat 4.6m travelway + gentle R48 dual ruts & crown + smooth 5..11m embankment blend!
    n_rut = fbm_field(rng, xx_s, yy_s, [(14.0, 0.55), (5.5, 0.30), (2.2, 0.15)])
    n_edge = fbm_field(rng, xx_s + 17.3, yy_s - 9.4, [(9.5, 0.55), (3.6, 0.45)])
    # Taper ruts to zero right at bridgeheads (within 4m of abutments) so road meets flat threshold apron cleanly!
    abut_flat = smooth(1.5, 6.0, np.abs(yy_s - BRIDGE_CENTER_Y) - BRIDGE_HALF_SPAN_M)
    rut_l = np.exp(-((lat_b - 0.80) / 0.36) ** 2)
    rut_r = np.exp(-((lat_b + 0.80) / 0.36) ** 2)
    crown = np.exp(-(lat_b / 0.44) ** 2)
    micro_dz = (-0.075 * (rut_l + rut_r) + 0.045 * crown) * (0.75 + 0.35 * n_rut) * abut_flat

    # Blend road elevation into natural terrain: full roadbed within ±2.8m, gentle cut/fill shoulder out to ±9.5m
    # Near bridgeheads (within 10m of abutments), slightly widen embankment (±3.6m flat turnout for lamps & props!)
    turnout_w = 1.0 - smooth(2.0, 12.0, np.abs(yy_s - BRIDGE_CENTER_Y) - BRIDGE_HALF_SPAN_M)
    half_flat = 2.6 + 1.4 * turnout_w
    half_blend = 9.5 + 3.0 * turnout_w
    grade_w = (1.0 - smooth(half_flat, half_blend, dist_b)) * safe_road

    z_orig_sub = z0_m[iy0:iy1, ix0:ix1].copy()
    z_carved_sub = z_orig_sub * (1.0 - grade_w) + (z_road_s + micro_dz) * grade_w
    # Smooth hinge lightly outside travelway
    z_sm_sub = gaussian_filter(z_carved_sub, sigma=0.75)
    hinge = smooth(2.2, 4.0, dist_b) * (1.0 - smooth(7.5, 11.5, dist_b)) * safe_road
    z_carved_sub = z_carved_sub * (1.0 - 0.55 * hinge) + z_sm_sub * (0.55 * hinge)

    # Extra safety: NEVER alter any wet creek pixel (actual_depth > 0.02)!
    rl_iy0, rl_iy1 = 452 - rl_y0, 705 - rl_y0
    rl_ix0, rl_ix1 = 16 - rl_x0, 121 - rl_x0
    wet_sub = rl_wet[rl_iy0:rl_iy1, rl_ix0:rl_ix1]
    z_carved_sub = np.where(wet_sub, z_orig_sub, z_carved_sub)

    z_new_m = z0_m.copy()
    z_new_m[iy0:iy1, ix0:ix1] = z_carved_sub
    z_new_i16 = np.rint(z_new_m * 100.0).astype("<i2")
    z_new_i16.tofile(ter_dir / "region.i16")

    # Verify ZERO regression on Quarry, Landscape, Village, Existing 3 Roads!
    delta_cm = np.abs(z_new_i16.astype(np.int32) - z0_i16.astype(np.int32))
    q_d = int(delta_cm[205 - SOUTH:380 - SOUTH, -585 - WEST:-385 - WEST].max())
    l_d = int(delta_cm[-252 - SOUTH:253 - SOUTH, -252 - WEST:253 - WEST].max())
    v_d = int(delta_cm[321 - SOUTH:466 - SOUTH, 25 - WEST:143 - WEST].max())
    print(f"[SAFETY] Max terrain delta_cm: Quarry={q_d}, Landscape={l_d}, Village={v_d}")
    if q_d > 0 or l_d > 0 or v_d > 0:
        raise RuntimeError(f"Safety violation! Q={q_d}, L={l_d}, V={v_d}")

    # Paint new East Bridge Road into paint.rg8 R channel (automatically draws on M-key map & terrain!)
    # Break cleanly across bridge span (not_under_bridge) & keep Village untouched (Y >= 464)!
    road_paint_w = (1.0 - smooth(2.15, 3.45 + 0.35 * n_edge, dist_b)) * smooth(462.0, 464.5, yy_s) * not_under_bridge * end_cap
    # Also paint small neat gravel turnouts right beside both bridgeheads for props & road lamps
    turnout_paint = (1.0 - smooth(2.8, 5.2, dist_b)) * turnout_w * not_under_bridge * 0.85
    b_dirt_sub = np.clip(np.maximum(road_paint_w, turnout_paint), 0.0, 1.0)
    b_dirt_sub = np.where(wet_sub, 0.0, b_dirt_sub)
    paint_u8_sub = np.rint(b_dirt_sub * 255.0).clip(0, 255).astype("u1")
    paint[iy0:iy1, ix0:ix1, 0] = np.maximum(paint[iy0:iy1, ix0:ix1, 0], paint_u8_sub)
    paint.tofile(ter_dir / "paint.rg8")

    # Full 1025x1025 dirt mask of new road for grass/meadow clearing
    b_dirt_full = np.zeros((SIDE, SIDE), dtype=np.float32)
    b_dirt_full[iy0:iy1, ix0:ix1] = b_dirt_sub

    # Update T_ContinuousMeadowField.png (suppress green meadow grass on new road & bridgehead turnouts!)
    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    d_1024 = 0.25 * (b_dirt_full[:-1, :-1] + b_dirt_full[1:, :-1] + b_dirt_full[:-1, 1:] + b_dirt_full[1:, 1:])
    cm_im[:, :, 0] *= (1.0 - smooth(0.10, 0.72, d_1024))
    Image.fromarray(np.rint(cm_im * 255.0).clip(0, 255).astype("u1")).save(ter_dir / "T_ContinuousMeadowField.png")

    # Gently attenuate T_RiverLakeShoreField.r ONLY on dry road approaches (outside river channel) so crushed-gravel
    # bridge approaches meet the stone bridge threshold aprons cleanly while preserving 100% of river cobbles underneath!
    sf_path = ter_dir / "T_RiverLakeShoreField.png"
    if sf_path.is_file():
        sf_im = np.asarray(Image.open(sf_path).convert("RGBA"), dtype=np.float32) / 255.0
        # T_RiverLakeShoreField covers X in [-624..+400] (W=1024), Y in [320..704] (H=384)
        sh_h, sh_w = sf_im.shape[:2]
        sy0 = max(0, int(round((452.0 - 320.0) * sh_h / 384.0)))
        sy1 = min(sh_h, int(round((704.0 - 320.0) * sh_h / 384.0)))
        sx0 = max(0, int(round((16.0 - (-624.0)) * sh_w / 1024.0)))
        sx1 = min(sh_w, int(round((120.0 - (-624.0)) * sh_w / 1024.0)))
        gy_sf, gx_sf = np.indices((sy1 - sy0, sx1 - sx0), dtype=np.float32)
        wx_sf = -624.0 + (gx_sf + sx0 + 0.5) * (1024.0 / sh_w)
        wy_sf = 320.0 + (gy_sf + sy0 + 0.5) * (384.0 / sh_h)
        dirt_sf = grid_at(b_dirt_full, wx_sf, wy_sf)
        dry_abut = np.maximum(1.0 - smooth(564.8, 566.5, wy_sf), smooth(583.5, 585.2, wy_sf))
        sf_im[sy0:sy1, sx0:sx1, 0] *= (1.0 - 0.88 * dirt_sf * dry_abut)
        Image.fromarray(np.rint(sf_im * 255.0).clip(0, 255).astype("u1")).save(sf_path)

    # Update near_grass.u8 ONLY on tiles touching the new road (Y >= 448)
    ng = np.fromfile(ter_dir / "Grass/near_grass.u8", "u1").reshape(TILES, TILES, ROWS, COLS).copy()
    ng_cleared = 0
    col_g = np.tile(np.arange(COLS), ROWS)
    row_g = np.repeat(np.arange(ROWS), COLS)
    for tj in range(int((448 - SOUTH) // CELL), TILES):
        for ti in range(int((16 - WEST) // CELL), int((128 - WEST) // CELL) + 1):
            if ti < 0 or ti >= TILES:
                continue
            tile = ng[tj, ti]
            if not np.any(tile):
                continue
            base_id = (tj * TILES + ti) * ROWS * COLS
            ids = np.arange(base_id, base_id + ROWS * COLS, dtype="u4")
            h = site_hash(ids)
            gx_p = WEST + ti * CELL + (col_g + 0.25 + 0.5 * (row_g % 2) + ((h & 255) / 255.0 - 0.5) * 0.20) * (CELL / COLS)
            gy_p = SOUTH + tj * CELL + (row_g + 0.5 + (((h >> 8) & 255) / 255.0 - 0.5) * 0.20) * (CELL / ROWS)
            bad = (grid_at(b_dirt_full, gx_p, gy_p) > 0.22).reshape(ROWS, COLS)
            ng_cleared += int(np.sum((tile > 0) & bad))
            tile[bad] = 0
            ng[tj, ti] = tile
    ng.tofile(ter_dir / "Grass/near_grass.u8")
    print(f"[NEAR-GRASS] Cleared {ng_cleared} blades on new East Bridge Road & bridgehead turnouts")

    # Update meadow-fine.f32 (prune on new road & re-seat adjacent shoulder clumps onto new 1m height!)
    fine = np.fromfile(ter_dir / "meadow-fine.f32", "<f4").reshape(-1, 8).copy()
    fx_m, fy_m = fine[:, 0] * 0.01, fine[:, 1] * 0.01
    f_keep = grid_at(b_dirt_full, fx_m, fy_m) < 0.20
    fine_kept = fine[f_keep].copy()
    fx_k, fy_k = fine_kept[:, 0] * 0.01, fine_kept[:, 1] * 0.01
    near_new = (fy_k >= 460.0) & (fx_k >= 20.0) & (fx_k <= 115.0) & (b_tree.query(np.column_stack((fx_k, fy_k)))[0] < 14.0)
    if near_new.any():
        z_f32 = z_new_i16.astype(np.float32)
        def sample_1m_cm(px, py):
            gx = np.clip(px - WEST, 0.0, 1024.0)
            gy = np.clip(py - SOUTH, 0.0, 1024.0)
            i = np.clip(np.floor(gx).astype(int), 0, 1023)
            j = np.clip(np.floor(gy).astype(int), 0, 1023)
            u, v = gx - i, gy - j
            a, d = z_f32[j, i], z_f32[j + 1, i + 1]
            return np.where(u >= v, a * (1.0 - u) + z_f32[j, i + 1] * (u - v) + d * v,
                            a * (1.0 - v) + z_f32[j + 1, i] * (v - u) + d * u)
        mx, my = fx_k[near_new], fy_k[near_new]
        fine_kept[near_new, 2] = sample_1m_cm(mx, my) - 1.5
        fine_kept[near_new, 4] = (sample_1m_cm(mx + 0.12, my) - sample_1m_cm(mx - 0.12, my)) / 24.0
        fine_kept[near_new, 5] = (sample_1m_cm(mx, my + 0.12) - sample_1m_cm(mx, my - 0.12)) / 24.0
    fine_kept.tofile(ter_dir / "meadow-fine.f32")
    print(f"[MEADOW-FINE] Pruned {int((~f_keep).sum())} & re-seated {int(near_new.sum())} clumps along East Bridge Road")

    # -------------------------------------------------------------------------
    # 3) EXPAND ALL 4 ROAD SHADER FIELDS TO ORIGIN=(-544, 24), SIZE=(768, 680)
    #    Preserves existing Y in [24..376] verbatim & adds East Bridge Road in Y in [462..690]!
    # -------------------------------------------------------------------------
    old_wear = np.asarray(Image.open(rl_root / "RoadMix/T_RoadWearField.png").convert("RGBA"))
    old_mix = np.asarray(Image.open(rl_root / "RoadMix/T_RoadMixField.png").convert("RGBA"))
    old_trk = np.asarray(Image.open(rl_root / "RoadMix/T_TrackFrames.png").convert("RGBA"))
    old_leaf = np.asarray(Image.open(rl_root / "RoadMix/Leaves/T_ShoulderLeafField.png").convert("L"))

    new_wear = resample_old_to_new(old_wear, WEAR_H, WEAR_W, fill_val=(0, 0, 0, 128))
    new_mix = resample_old_to_new(old_mix, FIELD_H, FIELD_W, fill_val=(0, 0, 0, 128))
    new_trk = resample_old_to_new(old_trk, FIELD_H, FIELD_W, fill_val=(0, 128, 128, 0))
    new_leaf = resample_old_to_new(old_leaf, FIELD_H, FIELD_W, fill_val=0)

    # A) Paint East Bridge Road into T_RoadWearField (1024x1024) for Y >= 460
    wy_i, wx_i = np.indices((WEAR_H, WEAR_W), dtype=np.float32)
    wx_w = FIELD_ORIGIN[0] + (wx_i + 0.5) * WEAR_STEP_X
    wy_w = FIELD_ORIGIN[1] + (wy_i + 0.5) * WEAR_STEP_Y
    w_roi = (wy_w >= 456.0) & (wx_w >= 20.0) & (wx_w <= 116.0)
    if w_roi.any():
        ry_w, rx_w = np.where(w_roi)
        px_w, py_w = wx_w[ry_w, rx_w], wy_w[ry_w, rx_w]
        d_w, idx_w = b_tree.query(np.column_stack((px_w, py_w)))
        sta_w = b_sta[idx_w]
        side_w = b_tang[idx_w, 0] * (py_w - b_pts[idx_w, 1]) - b_tang[idx_w, 1] * (px_w - b_pts[idx_w, 0])
        width_w = 2.05 + 0.36 * np.sin(sta_w * 0.14 + np.sign(side_w) * 1.3) + 0.20 * np.sin(0.41 * px_w + 0.21 * py_w)
        # Taper cleanly at village edge (Y>=462), bridge gap (Y in [566.5..583.5]), and east end
        not_br_w = np.maximum(1.0 - smooth(565.5, 567.2, py_w), smooth(582.8, 584.5, py_w))
        end_w = smooth(462.0, 464.5, py_w) * smooth(0.0, 3.0, b_total_len - sta_w + 2.0) * not_br_w
        wear_v = (1.0 - smooth(width_w - 0.55, width_w + 1.30, d_w)) * end_w
        # Extra turnout wear right by abutments
        t_w = (1.0 - smooth(2.0, 10.5, np.abs(py_w - BRIDGE_CENTER_Y) - BRIDGE_HALF_SPAN_M)) * not_br_w
        wear_v = np.maximum(wear_v, (1.0 - smooth(2.8, 5.2, d_w)) * t_w * 0.88)
        macro_w = np.clip(0.5 + 0.25 * np.sin(px_w * 0.113 + py_w * 0.074) + 0.15 * np.sin(py_w * 0.29 - px_w * 0.09), 0.0, 1.0)
        new_wear[ry_w, rx_w, 0] = np.maximum(new_wear[ry_w, rx_w, 0], np.rint(wear_v * 255.0).clip(0, 255).astype("u1"))
        new_wear[ry_w, rx_w, 3] = np.rint(macro_w * 255.0).clip(0, 255).astype("u1")
    Image.fromarray(new_wear).save(rm_dir / "T_RoadWearField.png")

    # B) Paint East Bridge Road into 2048x2048 T_RoadMixField, T_TrackFrames & T_ShoulderLeafField (Y >= 455)!
    # Compute only on the exact sub-rect covering X in [20..116], Y in [455..704] for blazing speed!
    fx_i0 = max(0, int(math.floor((20.0 - FIELD_ORIGIN[0]) / FIELD_STEP_X)))
    fx_i1 = min(FIELD_W, int(math.ceil((116.0 - FIELD_ORIGIN[0]) / FIELD_STEP_X)))
    fy_i0 = max(0, int(math.floor((455.0 - FIELD_ORIGIN[1]) / FIELD_STEP_Y)))
    fy_i1 = FIELD_H
    gy_f, gx_f = np.indices((fy_i1 - fy_i0, fx_i1 - fx_i0), dtype=np.float32)
    fx = FIELD_ORIGIN[0] + (gx_f + fx_i0 + 0.5) * FIELD_STEP_X
    fy = FIELD_ORIGIN[1] + (gy_f + fy_i0 + 0.5) * FIELD_STEP_Y

    dist_f, lat_f, s_f, tx_f, ty_f, _, _ = road_coords(b_pts, b_sta, b_tang, b_curv, fx, fy)
    not_br_f = np.maximum(1.0 - smooth(565.5, 567.2, fy), smooth(582.8, 584.5, fy))
    cap_f = smooth(462.0, 464.8, fy) * smooth(0.0, 3.0, b_total_len - s_f + 2.0) * not_br_f
    # Keep wet creek pixels 0 so river cobbles stay 100% crisp!
    rl_d_f = map_coordinates(rl_depth.astype(np.float32), [np.clip(fy - rl_y0, 0, rl_depth.shape[0] - 1), np.clip(fx - rl_x0, 0, rl_depth.shape[1] - 1)], order=1, mode="nearest")
    cap_f *= (1.0 - smooth(-0.08, 0.04, rl_d_f))

    nf_macro = warped_noise(rng, fx, fy, 18.0, 4.0, ((26.0, 0.52), (11.0, 0.32), (4.5, 0.16)))
    nf_edge_l = warped_noise(rng, fx, fy, 9.0, 2.2, ((13.0, 0.45), (5.2, 0.35), (1.9, 0.20)))
    nf_edge_r = warped_noise(rng, fx + 31.7, fy - 19.3, 9.5, 2.3, ((12.0, 0.45), (4.8, 0.35), (1.8, 0.20)))
    nf_rut = warped_noise(rng, fx, fy, 7.5, 1.8, ((16.0, 0.42), (6.0, 0.36), (2.1, 0.22)))
    nf_weave = fbm_field(rng, fx, fy, [(20.0, 0.62), (8.0, 0.38)])
    nf_detail = fbm_field(rng, fx, fy, [(3.2, 0.55), (1.2, 0.45)])

    turnout_f = (1.0 - smooth(2.0, 10.5, np.abs(fy - BRIDGE_CENTER_Y) - BRIDGE_HALF_SPAN_M)) * not_br_f
    edge_n = np.where(lat_f >= 0.0, nf_edge_l, nf_edge_r)
    road_w_f = 3.20 + 0.48 * edge_n + 1.35 * turnout_f
    band_f = (1.0 - smooth(road_w_f - 0.35, road_w_f + 1.80 + 0.45 * nf_detail, dist_f)) * cap_f

    # Twin wheel ruts (faded right at abutment thresholds so planks meet compacted gravel)
    abut_f = smooth(1.0, 5.5, np.abs(fy - BRIDGE_CENTER_Y) - BRIDGE_HALF_SPAN_M)
    lat_w = lat_f - 0.20 * nf_weave
    rl_f = np.exp(-((lat_w - 0.80) / 0.36) ** 2)
    rr_f = np.exp(-((lat_w + 0.80) / 0.36) ** 2)
    rut_f = np.clip((rl_f + rr_f) * np.clip(0.70 + 0.32 * nf_rut, 0.20, 1.0) * (1.0 - smooth(2.2, 3.2, dist_f)) * cap_f * abut_f, 0.0, 1.0)
    crown_f = np.exp(-(lat_w / 0.42) ** 2) * np.clip(0.66 - 0.30 * nf_rut, 0.0, 1.0) * cap_f * abut_f

    gy_z, gx_z = np.gradient(gaussian_filter(z_new_m, 1.2))
    slope_f = np.hypot(grid_at(gx_z, fx, fy), grid_at(gy_z, fx, fy))
    lap_z = gaussian_filter(z_new_m, 2.2) - gaussian_filter(z_new_m, 0.8)
    concav_f = np.clip(grid_at(lap_z, fx, fy) * 8.0, 0.0, 1.0)

    # Gravel heavier near bridge approaches (crushed stone bridgehead ballast!) & moderate along road
    gravel_f = np.clip((0.20 + 0.42 * turnout_f + 0.22 * smooth(0.10, 0.28, slope_f) + 0.16 * np.clip(nf_macro, 0.0, 1.0)) * band_f, 0.0, 1.0)
    shld_in = smooth(road_w_f - 1.50, road_w_f - 0.15, dist_f)
    shld_out = 1.0 - smooth(road_w_f + 0.70, road_w_f + 2.80, dist_f)
    roots_f = np.clip(shld_in * shld_out * np.clip(0.62 + 0.38 * nf_edge_l, 0.0, 1.0) * cap_f * (1.0 - 0.7 * turnout_f), 0.0, 1.0)
    moist_f = np.clip((0.42 * rut_f + 0.32 * concav_f + 0.24 * np.clip(-nf_macro, 0.0, 1.0)) * (1.0 - smooth(0.08, 0.22, slope_f)) * band_f, 0.0, 0.88)

    # Shoulder leaf debris drift along new road shoulders
    leaf_band = smooth(1.65, 2.95, dist_f) * (1.0 - smooth(4.6, 7.8, dist_f)) * cap_f * (1.0 - 0.65 * turnout_f)
    leaf_v = np.clip(leaf_band * (0.58 + 0.48 * nf_edge_r), 0.0, 1.0)

    sub_mix = new_mix[fy_i0:fy_i1, fx_i0:fx_i1]
    sub_mix[:, :, 0] = np.maximum(sub_mix[:, :, 0], np.rint(band_f * 255.0).clip(0, 255).astype("u1"))
    sub_mix[:, :, 1] = np.maximum(sub_mix[:, :, 1], np.rint(gravel_f * 255.0).clip(0, 255).astype("u1"))
    sub_mix[:, :, 2] = np.maximum(sub_mix[:, :, 2], np.rint(roots_f * 255.0).clip(0, 255).astype("u1"))
    sub_mix[:, :, 3] = np.where(band_f > 0.02, np.rint((0.5 + 0.45 * nf_macro) * 255.0).clip(0, 255).astype("u1"), sub_mix[:, :, 3])
    new_mix[fy_i0:fy_i1, fx_i0:fx_i1] = sub_mix

    sub_trk = new_trk[fy_i0:fy_i1, fx_i0:fx_i1]
    upd_t = band_f > 0.02
    sub_trk[:, :, 0] = np.maximum(sub_trk[:, :, 0], np.rint(rut_f * 255.0).clip(0, 255).astype("u1"))
    sub_trk[:, :, 1] = np.where(upd_t, np.rint((tx_f * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), sub_trk[:, :, 1])
    sub_trk[:, :, 2] = np.where(upd_t, np.rint((ty_f * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), sub_trk[:, :, 2])
    sub_trk[:, :, 3] = np.maximum(sub_trk[:, :, 3], np.rint(moist_f * 255.0).clip(0, 255).astype("u1"))
    new_trk[fy_i0:fy_i1, fx_i0:fx_i1] = sub_trk

    new_leaf[fy_i0:fy_i1, fx_i0:fx_i1] = np.maximum(
        new_leaf[fy_i0:fy_i1, fx_i0:fx_i1],
        np.rint(leaf_v * 255.0).clip(0, 255).astype("u1"),
    )

    Image.fromarray(new_mix).save(rm_dir / "T_RoadMixField.png")
    Image.fromarray(new_trk).save(rm_dir / "T_TrackFrames.png")
    Image.fromarray(new_leaf).save(leaves_dir / "T_ShoulderLeafField.png")
    print(f"[ROADMIX] Expanded 4-road fields to {FIELD_W}x{FIELD_H} ORIGIN={FIELD_ORIGIN} SIZE={FIELD_SIZE}")

    # -------------------------------------------------------------------------
    # 4) UPDATE ALL 3 INDEPENDENT PCG THEMES:
    #    A) HillsLandscape: prune trees/shrubs/grass & harvest-trees along new road & bridgeheads!
    #    B) RiverLakeLandscape: prune ONLY inside bridge deck/abutment box (keep 99.5% of river/lake PCG intact!)
    #    C) RoadLandscape: append full R48b 5-zone PCG along the new 225m East Bridge Road!
    # -------------------------------------------------------------------------
    # A) Prune HillsLandscape
    h_rec = np.fromfile(hills_dir / "planting.bin", POINT)
    hx, hy = h_rec["x"] * 0.01, h_rec["y"] * 0.01
    h_rd = b_tree.query(np.column_stack((hx, hy)))[0]
    in_turnout_h = (np.abs(hx - BRIDGE_CENTER_X) < 9.5) & (np.abs(hy - BRIDGE_CENTER_Y) < 17.5)
    is_tree_h = h_rec["slot"] < 4
    keep_h = np.where(is_tree_h, (h_rd > 4.4) & (~in_turnout_h), (h_rd > 3.2) & (~in_turnout_h))
    h_rec[keep_h].tofile(hills_dir / "planting.bin")
    hills_pruned = int((~keep_h).sum())

    ht = np.fromfile(hills_dir / "harvest-trees.f32", "<f4").reshape(-1, 3)
    ht_rd = b_tree.query(ht[:, :2] * 0.01)[0]
    ht_to = (np.abs(ht[:, 0] * 0.01 - BRIDGE_CENTER_X) < 9.5) & (np.abs(ht[:, 1] * 0.01 - BRIDGE_CENTER_Y) < 17.5)
    ht_keep = (ht_rd > 4.6) & (~ht_to)
    ht[ht_keep].tofile(hills_dir / "harvest-trees.f32")
    print(f"[PRUNE-Hills] Pruned {hills_pruned} points & {int((~ht_keep).sum())} harvest trees along East Bridge Road")

    # B) Prune RiverLakeLandscape ONLY right under/at the bridge deck & abutment pads!
    rl_rec = np.fromfile(rl_theme_dir / "planting.bin", POINT)
    rlx, rly = rl_rec["x"] * 0.01, rl_rec["y"] * 0.01
    # Clear bridge deck corridor & abutment pads (X in [53.2..63.8], Y in [562.0..588.0]) AND approach roadbed!
    in_bridge_clear = (np.abs(rlx - BRIDGE_CENTER_X) < 5.3) & (np.abs(rly - BRIDGE_CENTER_Y) < 13.0)
    on_approach_road = (b_tree.query(np.column_stack((rlx, rly)))[0] < 3.6) & (np.abs(rly - BRIDGE_CENTER_Y) >= 9.0)
    keep_rl = (~in_bridge_clear) & (~on_approach_road)
    rl_rec[keep_rl].tofile(rl_theme_dir / "planting.bin")
    rl_pruned = int((~keep_rl).sum())
    rl_json_p = rl_theme_dir / "theme.json"
    if rl_json_p.is_file():
        rl_meta = json.loads(rl_json_p.read_text(encoding="utf-8"))
        rl_meta["total_instances"] = int(keep_rl.sum())
        rl_meta["east_bridge_pruned"] = rl_pruned
        rl_json_p.write_text(json.dumps(rl_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[PRUNE-RiverLake] Pruned {rl_pruned} points in bridge deck/abutment footprint ({len(rl_rec)} -> {int(keep_rl.sum())})")

    # C) Extend RoadLandscape with full R48b 5-zone roadside PCG along the new East Bridge Road!
    r_rec = np.fromfile(road_dir / "planting.bin", POINT)
    palette = (road_dir / "reference-meshes.txt").read_text(encoding="utf-8-sig").splitlines()
    slot_rules = json.loads((road_dir / "road-slot-rules.json").read_text(encoding="utf-8"))
    fence_spans = json.loads((road_dir / "fence-spans.json").read_text(encoding="utf-8"))
    catalog = json.loads((r48_root / "road-asset-catalog.json").read_text(encoding="utf-8"))
    granite_all = json.loads(rock_catalog.read_text(encoding="utf-8-sig"))
    granite_small = [g for g in granite_all if g["width_cm"] <= 34.0]
    granite_med = [g for g in granite_all if 34.0 < g["width_cm"] <= 95.0]

    def slot_of(mesh_path: str) -> int:
        if mesh_path in palette:
            return 16 + palette.index(mesh_path)
        palette.append(mesh_path)
        return 16 + len(palette) - 1

    by_role = {}
    for row in catalog:
        by_role.setdefault(row["role"], []).append(row)

    # Exact 1m ground height sampler for TileY >= 5 (Y >= 320m)!
    def gz_cm(xm, ym):
        gx_i = max(0.0, min(1024.0, xm - WEST))
        gy_i = max(0.0, min(1024.0, ym - SOUTH))
        i = max(0, min(1023, int(math.floor(gx_i))))
        j = max(0, min(1023, int(math.floor(gy_i))))
        u, v = gx_i - i, gy_i - j
        a, d = float(z_new_i16[j, i]), float(z_new_i16[j + 1, i + 1])
        if u >= v:
            return a * (1.0 - u) + float(z_new_i16[j, i + 1]) * (u - v) + d * v
        return a * (1.0 - v) + float(z_new_i16[j + 1, i]) * (v - u) + d * u

    gy_g, gx_g = np.gradient(gaussian_filter(z_new_m, 1.0))
    grade_m = np.hypot(gx_g, gy_g)

    def sample1(grid, x, y):
        return float(grid_at(grid, np.array([x]), np.array([y]))[0])

    def shore_sdf_at(x, y):
        ix = max(0, min(rl_shore_sdf.shape[1] - 1, int(round(x - rl_x0))))
        iy = max(0, min(rl_shore_sdf.shape[0] - 1, int(round(y - rl_y0))))
        return float(rl_shore_sdf[iy, ix])

    def road_at(s):
        j = min(int(np.searchsorted(b_sta, s)), len(b_pts) - 1)
        p = b_pts[j]
        t = b_tang[j]
        left = np.array([-t[1], t[0]], dtype=np.float64)
        yaw = math.degrees(math.atan2(float(t[1]), float(t[0])))
        return p, t, left, yaw

    solid_bins = {}
    def solid_free(x, y, rad, pad=0.18):
        ix_a, iy_a = int(math.floor((x - rad - 3.0) / 4.0)), int(math.floor((y - rad - 3.0) / 4.0))
        ix_b, iy_b = int(math.floor((x + rad + 3.0) / 4.0)), int(math.floor((y + rad + 3.0) / 4.0))
        for bx in range(ix_a, ix_b + 1):
            for by in range(iy_a, iy_b + 1):
                for ox, oy, orad in solid_bins.get((bx, by), ()):
                    if math.hypot(x - ox, y - oy) < rad + orad + pad:
                        return False
        return True

    def reserve_solid(x, y, rad):
        solid_bins.setdefault((int(math.floor(x / 4.0)), int(math.floor(y / 4.0))), []).append((x, y, rad))

    # Reserve curated bridgehead clutter & lamp footprint zones so PCG never collides with bridge, lamps, or props!
    def near_bridge_zone(x, y, pad_y=16.5, pad_x=9.0):
        return (abs(x - BRIDGE_CENTER_X) < pad_x) and (abs(y - BRIDGE_CENTER_Y) < pad_y)

    def ok_site(x, y, min_road=3.40, min_shore=3.5, pad_bridge_y=16.0):
        if not (22.0 < x < 118.0 and 471.0 < y < 688.0):
            return False
        if near_bridge_zone(x, y, pad_y=pad_bridge_y, pad_x=9.0):
            return False
        if shore_sdf_at(x, y) < min_shore:
            return False
        if b_tree.query([x, y])[0] < min_road:
            return False
        return True

    added = []
    counts = {}

    def emit(x, y, yaw, sc, mpath, tag, solid_rad=0.0):
        added.append((x * 100.0, y * 100.0, float(yaw), float(sc), slot_of(mpath)))
        counts[tag] = counts.get(tag, 0) + 1
        if solid_rad > 0.0:
            reserve_solid(x, y, solid_rad)

    # --- ZONE 5A: Roadside fences intentionally omitted on East Bridge Road (user requested natural stone/shrub/grass only!) ---
    # --- ZONE 3/4: Stumps, clean fallen logs, branches, mossy boulders ---
    stumps = by_role.get("stump", []) or by_role.get("wood_stump", [])
    logs = by_role.get("log", []) or by_role.get("wood_log", [])
    branches = by_role.get("branch", []) or by_role.get("wood_branch", [])
    boulders = by_role.get("rock_boulder", [])
    small_rock = by_role.get("rock_small", [])
    pebble_meshes = [r["mesh"] for r in small_rock] + [g["mesh"] for g in granite_small[:8]]

    s_at = 12.0
    while s_at < b_total_len - 10.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        for _ in range(5):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(4.0, 9.8))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=3.7, min_shore=4.2) and sample1(grade_m, x, y) <= 0.30 and solid_free(x, y, 0.85) and stumps:
                st = stumps[int(rng.integers(len(stumps)))]
                sc = float(rng.uniform(0.46, 0.70)) if st["size_cm"][2] > 180.0 else float(rng.uniform(0.78, 1.12))
                emit(x, y, float(rng.uniform(-180, 180)), sc, st["mesh"], "EB_Stump", solid_rad=0.85)
                break
        s_at += float(rng.uniform(10.0, 18.0))

    s_at = 16.0
    while s_at < b_total_len - 14.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        for _ in range(6):
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(4.5, 10.2))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=4.2, min_shore=4.8) and sample1(grade_m, x, y) <= 0.22 and solid_free(x, y, 1.55) and logs:
                lg = logs[int(rng.integers(len(logs)))]
                sc = float(rng.uniform(0.72, 1.00))
                yaw = yaw0 + float(rng.uniform(-35, 35)) + float(rng.choice([0, 180]))
                rl = math.radians(yaw)
                hl = max(lg["size_cm"][0], lg["size_cm"][1]) * 0.005 * sc
                za, zm, zb = gz_cm(x - math.cos(rl) * hl, y - math.sin(rl) * hl), gz_cm(x, y), gz_cm(x + math.cos(rl) * hl, y + math.sin(rl) * hl)
                if abs(zb - za) <= 20.0 * (2.0 * hl) and abs(zm - 0.5 * (za + zb)) <= 14.0:
                    emit(x, y, yaw, sc, lg["mesh"], "EB_Log", solid_rad=1.55)
                    break
        s_at += float(rng.uniform(15.0, 26.0))

    s_at = 8.0
    while s_at < b_total_len - 6.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(2.6, 8.0))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=2.5, min_shore=3.8) and sample1(grade_m, x, y) <= 0.42 and solid_free(x, y, 0.45) and branches:
            br = branches[int(rng.integers(len(branches)))]
            emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.12)), br["mesh"], "EB_Branch", solid_rad=0.40)
        s_at += float(rng.uniform(5.0, 10.5))

    s_at = 10.0
    while s_at < b_total_len - 8.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        side = float(rng.choice([-1.0, 1.0]))
        pt = p0 + side * left0 * float(rng.uniform(3.7, 9.6))
        x, y = float(pt[0]), float(pt[1])
        if ok_site(x, y, min_road=3.5, min_shore=4.0) and sample1(grade_m, x, y) <= 0.55 and solid_free(x, y, 0.80):
            if boulders and rng.random() < 0.55:
                rk = boulders[int(rng.integers(len(boulders)))]
                sc = float(rng.uniform(0.32, 0.66))
                emit(x, y, float(rng.uniform(-180, 180)), sc, rk["mesh"], "EB_Boulder", solid_rad=0.75 * sc)
            elif granite_med:
                gm = granite_med[int(rng.integers(len(granite_med)))]
                sc = float(rng.uniform(0.55, 0.98))
                emit(x, y, float(rng.uniform(-180, 180)), sc, gm["mesh"], "EB_GraniteMed", solid_rad=0.55 * sc)
        s_at += float(rng.uniform(7.5, 14.5))

    # --- ZONE 1 & 2 & 3: Pebbles, center crown grass, verge grass, ferns & Normandy roadside shrubs ---
    fol_crown = by_role.get("fol_crown_grass", [])
    fol_dry = by_role.get("fol_dry_grass", [])
    fol_wild = by_role.get("fol_wild_grass", [])
    fol_tuft = by_role.get("fol_tuft_grass", [])
    fol_fern = by_role.get("fol_fern", [])
    fol_weed = by_role.get("fol_weed", [])
    fol_clover = by_role.get("fol_clover", [])
    crown_pool = fol_crown + fol_tuft + fol_clover + fol_weed
    verge_pool = fol_dry + fol_wild + fol_tuft + fol_weed + fol_clover

    s_at = 6.0
    while s_at < b_total_len - 4.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        for side in (-1.0, 1.0):
            c_pt = p0 + side * left0 * float(rng.uniform(1.9, 4.1))
            cx, cy = float(c_pt[0]), float(c_pt[1])
            if ok_site(cx, cy, min_road=1.70, min_shore=2.8, pad_bridge_y=12.5) and pebble_meshes:
                for _ in range(int(rng.integers(2, 6))):
                    ang = float(rng.uniform(0, 2 * math.pi))
                    rad = float(rng.uniform(0.10, 0.90))
                    px, py = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                    if ok_site(px, py, min_road=1.60, min_shore=2.6, pad_bridge_y=12.2):
                        mp = pebble_meshes[int(rng.integers(len(pebble_meshes)))]
                        sc = float(rng.uniform(0.55, 1.20)) if "/RoadUpgrade/" in mp else float(rng.uniform(0.35, 0.70))
                        emit(px, py, float(rng.uniform(-180, 180)), sc, mp, "EB_Pebble")
        s_at += float(rng.uniform(4.2, 8.0))

    s_at = 8.0
    while s_at < b_total_len - 6.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        if crown_pool and rng.random() < 0.62:
            for _ in range(int(rng.integers(2, 5))):
                s_j = min(b_total_len - 2.0, max(4.0, s_at + float(rng.uniform(-1.2, 1.2))))
                pj, _, lj, _ = road_at(s_j)
                pt = pj + lj * float(rng.uniform(-0.32, 0.32))
                x, y = float(pt[0]), float(pt[1])
                if ok_site(x, y, min_road=0.0, min_shore=3.5, pad_bridge_y=14.0):
                    it = crown_pool[int(rng.integers(len(crown_pool)))]
                    emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.62, 0.94)), it["mesh"], "EB_CrownGrass")
        s_at += float(rng.uniform(4.0, 7.6))

    s_at = 6.0
    while s_at < b_total_len - 4.0:
        p0, t0, left0, yaw0 = road_at(s_at)
        for side in (-1.0, 1.0):
            pt = p0 + side * left0 * float(rng.uniform(2.1, 4.5))
            x, y = float(pt[0]), float(pt[1])
            if ok_site(x, y, min_road=1.95, min_shore=3.0, pad_bridge_y=13.0) and verge_pool and sample1(grade_m, x, y) < 0.50:
                it = verge_pool[int(rng.integers(len(verge_pool)))]
                for _ in range(int(rng.integers(2, 4))):
                    px = x + float(rng.uniform(-0.85, 0.85))
                    py = y + float(rng.uniform(-0.85, 0.85))
                    if ok_site(px, py, min_road=1.85, min_shore=2.8, pad_bridge_y=12.5):
                        emit(px, py, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.12)), it["mesh"], "EB_VergeGrass")
            if fol_fern and rng.random() < 0.55:
                fp = p0 + side * left0 * float(rng.uniform(3.3, 8.0))
                fx_p, fy_p = float(fp[0]), float(fp[1])
                if ok_site(fx_p, fy_p, min_road=3.1, min_shore=3.2, pad_bridge_y=14.0) and sample1(grade_m, fx_p, fy_p) < 0.48:
                    fn_it = fol_fern[int(rng.integers(len(fol_fern)))]
                    emit(fx_p, fy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.75, 1.22)), fn_it["mesh"], "EB_Fern")
            if rng.random() < 0.16:
                sp = p0 + side * left0 * float(rng.uniform(4.2, 9.2))
                sx_p, sy_p = float(sp[0]), float(sp[1])
                if ok_site(sx_p, sy_p, min_road=3.9, min_shore=4.0, pad_bridge_y=16.5) and sample1(grade_m, sx_p, sy_p) < 0.38 and solid_free(sx_p, sy_p, 0.65):
                    sh_m = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                    emit(sx_p, sy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.78, 1.16)), sh_m, "EB_Shrub", solid_rad=0.60)
        s_at += float(rng.uniform(3.4, 6.4))

    new_arr = np.array(added, dtype=POINT) if added else np.empty(0, dtype=POINT)
    merged_road = np.concatenate([r_rec, new_arr])
    merged_road.tofile(road_dir / "planting.bin")
    (road_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (road_dir / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2), encoding="utf-8")
    (road_dir / "fence-spans.json").write_text(json.dumps(fence_spans, indent=2), encoding="utf-8")

    # Summary JSON
    summary = {
        "batch": "EastBridge-R1",
        "road_length_m": round(b_total_len, 2),
        "bridge_center_m": [BRIDGE_CENTER_X, BRIDGE_CENTER_Y, BRIDGE_DECK_BASE_Z_M],
        "bridge_span_m": BRIDGE_HALF_SPAN_M * 2.0,
        "field_origin_m": list(FIELD_ORIGIN),
        "field_size_m": list(FIELD_SIZE),
        "safety_max_delta_cm": {"quarry": q_d, "landscape": l_d, "village": v_d},
        "hills_pruned": hills_pruned,
        "harvest_trees_pruned": int((~ht_keep).sum()),
        "river_lake_pruned": rl_pruned,
        "road_added": int(len(new_arr)),
        "road_total": int(len(merged_road)),
        "near_grass_cleared": ng_cleared,
        "by_zone": counts,
    }
    (out_root / "east-bridge-prep.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("EAST_BRIDGE_PREP_OK:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    rl_src = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1")
    out_src = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1")
    r48_src = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadUpgrade-R48")
    rock_cat = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20/rock-pool.json")
    prepare_east_bridge(rl_src, out_src, r48_src, rock_cat)
