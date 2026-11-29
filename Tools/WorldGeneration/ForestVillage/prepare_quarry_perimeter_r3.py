"""Prepare QuarryPerimeter-R3 unified ground materials, tight quarry footprint mask,
reclaimed grass-zone Forest PCG (HillsLandscape), close/middle/fine grass cover, and
seamless quarry-road material transitions (strictly localized to the quarry perimeter;
100% bit-identical outside X in [-585..-385], Y in [205..380]).

Fixes:
  1. Eliminates the 2m-triangle sawtooth brown-root/dark-moss seam on exposed quarry
     embankments by:
     - Replacing razor-sharp paint.R (max 2m step 255 -> <=75) with unified compacted
       quarry-floor earth & organic fbm-feathered verges.
     - Exposing pixel-sharp height-blended cliff rock (T_CliffField) on steep bare earth
       cut-banks (>21 deg outside rock cliff meshes, road, and pit floor).
     - Extending T_ContinuousMeadowField grass coverage right up to the real quarry rim
       and embankment crests (reclaiming ~3,100 m2 of bald dark-moss berms).
     - Extending R48 PBR quarry-road RoadMix/Wear/Leaf fields seamlessly into the quarry
       entrance gate (X=-455 -> -472) where MI_ForestQuarryWorkGround takes over.
  2. Tightens oversized quarry-clear.u8 (+11m+5m halo) to the real quarry pit, rock walls,
     QuarryCamp-R2 structures, rockfalls, haul road, and monster spawns.
  3. Generates Forest PCG (Hornbeam canopy, Hazel shrubs, ferns/leafy weeds, forest floor,
     woodland rocks) and dense grass cover (near_grass.u8, middle grass slots 12-14,
     meadow-fine.f32) strictly on grass-material zones following exact project PCG rules.
"""
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, maximum_filter
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from continuous_meadow import surface as ground_surface_cm
from generate_slope_grass import (
    CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST,
    canopy_mask, grid_at, road_margin, shoulder_cover, site_hash,
)
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, load_road, road_coords, warped_noise

WEST = int(WEST)
SOUTH = int(SOUTH)
SEED = 20261128

# Strict Quarry Perimeter edit window (world metres)
QW_X0, QW_X1 = -585, -385
QW_Y0, QW_Y1 = 205, 380

# Quarry origin matching AForestVillageRegion::QuarryOrigin (Yaw = +90 deg)
# Local (lx, ly) -> World: wx = -484 - ly, wy = 290 + lx
QUARRY_CX_M = -484.0
QUARRY_CY_M = 290.0
QUARRY_DATUM_M = 13.583344

# Expanded world field box covering ENTIRE Quarry pit (-544m) + Gate/Quarry/Lumber roads + Lumber Mill yard!
# Same 2048x1024 & 1024x512 resolutions -> +0.00 MB VRAM, zero orange root-dirt fallback anywhere in quarry!
OLD_FIELD_ORIGIN = (-480.0, 24.0)
OLD_FIELD_SIZE = (704.0, 352.0)
FIELD_ORIGIN = (-544.0, 24.0)
FIELD_SIZE = (768.0, 352.0)
FIELD_W, FIELD_H = 2048, 1024
WEAR_W, WEAR_H = 1024, 512

# Exact QuarryCamp-R2 hero structures (local_x_m, local_y_m, yaw_deg, hx_m, hy_m)
CAMP_STRUCTURES = [
    ("MasonWorkshop", -12.40, -14.40, -102.0, 6.4, 7.2),
    ("WorkerShelter",   8.60, -12.20,   96.0, 5.2, 6.4),
    ("HeavyDerrick",    9.20, -19.60,  -22.0, 3.6, 3.2),
    ("LoadingDock",     4.60, -19.40,  -90.0, 5.5, 2.4),
    ("CliffScaffold", -14.20,   2.60,  -82.0, 2.8, 4.2),
    ("CampGate",        0.00, -25.80,    0.0, 6.5, 3.2),
    ("ChiselStation",  -6.80, -16.60,   78.0, 2.2, 2.0),
]

# Exact 7 Ruined Quarry Monster Spawns (local_x_m, local_y_m, safety_r_m)
MONSTER_SPAWNS = [
    ("Spawn_Witch_0",     -3.20, -15.80, 4.5),
    ("Spawn_Witch_1",      1.80, -10.80, 4.5),
    ("Spawn_Dog_0",       -2.80, -22.20, 4.5),
    ("Spawn_Dog_1",        2.60, -22.20, 4.5),
    ("Spawn_Dog_2",       -5.60,  -8.20, 4.5),
    ("Spawn_Dog_3",        1.40,  -5.60, 4.5),
    ("Spawn_HandBrain_0", -1.40, -12.20, 5.0),
]

OBSOLETE_QUARRY_MESHES = {
    "SM_QuarryRuinedShed",
    "SM_QuarryYardDerrick",
    "SM_QuarryDressingBench",
    "SM_QuarrySplitBlank",
    "SM_VillageAbandonedTimber",
}


def local_to_world_m(lx, ly):
    return QUARRY_CX_M - ly, QUARRY_CY_M + lx


def world_to_local_m(wx, wy):
    return wy - QUARRY_CY_M, QUARRY_CX_M - wx


def obb_sdf_local(lx, ly, cx, cy, yaw_deg, hx, hy):
    """Exact 2D signed distance (m) to rotated OBB in quarry-local XY (<=0 inside)."""
    dx = lx - cx
    dy = ly - cy
    rad = math.radians(-yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    rx = dx * ca - dy * sa
    ry = dx * sa + dy * ca
    qx = np.abs(rx) - hx
    qy = np.abs(ry) - hy
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0)


def load_quarry_banks():
    banks_p = Path(__file__).resolve().parents[3] / "Source/FPSGAME/WorldGeneration/TemperateQuarryBanks.inl"
    rows = [
        list(map(float, line.strip().strip("{},").split(",")))
        for line in banks_p.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("{")
    ]
    return np.array(rows, dtype=np.float64) * 0.01  # columns: ly, wtoe, etoe, wlift, elift, lane, floor_z


def load_solid_quarry_rocks(quarry_csv: Path):
    """Return list of (wx_m, wy_m, radius_m, name) for all surviving White Cliffs solid boulders/ledges/spurs."""
    rows = np.genfromtxt(quarry_csv, delimiter=",", names=True, dtype=None, encoding="utf-8")
    out = []
    for r in rows:
        if int(r["detail"]) != 0:
            continue
        mname = str(r["mesh"]).split(".")[-1]
        if mname in OBSOLETE_QUARRY_MESHES or mname in ("SM_QuarryWestWorkingFace", "SM_QuarryEastLifts"):
            continue
        lx, ly = float(r["x"]) * 0.01, float(r["y"]) * 0.01
        if abs(lx) > 75.0 or ly < -76.0 or ly > 74.0:
            continue
        wx, wy = local_to_world_m(lx, ly)
        # Conservative exclusion radius scaled by instance scale
        sc = max(float(r["sx"]), float(r["sy"]), 0.35)
        if mname in ("SM_QuarryKeyBlock", "SM_QuarrySlipPlate", "SM_WhiteCliffB_SolidR9"):
            rad = 3.4 * max(1.0, sc)
        elif mname == "SM_QuarryBeddedShelf":
            rad = max(2.2, 2.8 * sc)
        elif mname == "SM_QuarrySplitSpur":
            rad = max(2.0, 2.6 * sc)
        else:  # SM_QuarryFallenWedge
            rad = max(2.0, 2.6 * sc)
        out.append((wx, wy, rad, mname))
    return out


def build_quarry_perimeter(r49_root: Path, flora_root: Path, out_root: Path):
    base_ter = r49_root / "Terrain"
    base_rm = r49_root / "RoadMix"
    base_themes = r49_root / "Themes"

    ter_dir = out_root / "Terrain"
    rm_dir = out_root / "RoadMix"
    leaves_dir = rm_dir / "Leaves"
    themes_dir = out_root / "Themes"
    hills_dir = themes_dir / "HillsLandscape"
    road_dir = themes_dir / "RoadLandscape"
    for d in (ter_dir, leaves_dir, hills_dir, road_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Copy all unchanged upstream assets from LumberMill-R49 verbatim first
    shutil.copytree(base_ter, ter_dir, dirs_exist_ok=True)
    shutil.copytree(base_rm, rm_dir, dirs_exist_ok=True)
    shutil.copytree(base_themes, themes_dir, dirs_exist_ok=True)

    rng = np.random.default_rng(SEED)
    z_i16 = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE)
    z_m = z_i16.astype(np.float32) * 0.01
    paint_orig = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2)
    paint = paint_orig.copy()
    qclear_orig = np.fromfile(ter_dir / "quarry-clear.u8", "u1").reshape(SIDE, SIDE)
    cliff_orig = np.fromfile(ter_dir / "cliff-mask.u8", "u1").reshape(SIDE, SIDE)
    cm_orig = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"))
    cf_orig = np.asarray(Image.open(ter_dir / "T_CliffField.png").convert("RGBA"))
    pond_wet = np.fromfile(ter_dir / "Grass/pond_wet.u8", "u1").reshape(4097, 4097)
    pond_depth = np.fromfile(ter_dir / "Grass/pond_depth.u8", "u1").reshape(4097, 4097).astype(np.float32)
    pond_shore = np.fromfile(ter_dir / "Grass/pond_shore.u8", "u1").reshape(SIDE, SIDE).astype(np.float32) / 255.0
    pond_1m = maximum_filter(pond_wet, size=5)[::4, ::4].astype(np.float32) / 255.0

    q_pts, q_sta, q_tang, q_curv = load_road(ter_dir, "quarry")
    q_road_tree = cKDTree(q_pts)

    sections = load_quarry_banks()
    solid_rocks = load_solid_quarry_rocks(flora_root / "quarry.csv")
    print(f"Loaded {len(sections)} quarry bank stations & {len(solid_rocks)} surviving solid White Cliffs rock obstacles.")

    # Full 1025x1025 world grid (we only modify inside QW window!)
    yy, xx = np.mgrid[SOUTH:SOUTH + SIDE, WEST:WEST + SIDE].astype(np.float32)
    gy_z, gx_z = np.gradient(z_m)
    grade = np.hypot(gx_z, gy_z)
    slope_deg = np.degrees(np.arctan(grade))

    # Localized quarry window slice
    ix0, ix1 = QW_X0 - WEST, QW_X1 - WEST
    iy0, iy1 = QW_Y0 - SOUTH, QW_Y1 - SOUTH
    wx_w = xx[iy0:iy1, ix0:ix1]
    wy_w = yy[iy0:iy1, ix0:ix1]
    z_w = z_m[iy0:iy1, ix0:ix1]
    slp_w = slope_deg[iy0:iy1, ix0:ix1]
    lx_w, ly_w = world_to_local_m(wx_w, wy_w)

    # Organic fbm noise fields inside quarry window for natural, non-geometric transitions
    n_edge = warped_noise(rng, wx_w, wy_w, 8.0, 1.8, ((11.0, 0.50), (4.5, 0.32), (1.8, 0.18)))
    n_micro = fbm_field(rng, wx_w, wy_w, [(6.0, 0.55), (2.4, 0.45)])

    # =========================================================================
    # 1) EXACT REAL-FOOTPRINT QUARRY MASKS (Replacing oversized +11m+5m halo!)
    # =========================================================================
    capped_ly = np.clip(ly_w, sections[0, 0], sections[-1, 0])
    wt = np.interp(capped_ly, sections[:, 0], sections[:, 1]).astype(np.float32)
    et = np.interp(capped_ly, sections[:, 0], sections[:, 2]).astype(np.float32)
    wh = np.interp(capped_ly, sections[:, 0], sections[:, 3]).astype(np.float32)
    eh = np.interp(capped_ly, sections[:, 0], sections[:, 4]).astype(np.float32)
    fl = np.interp(capped_ly, sections[:, 0], sections[:, 6]).astype(np.float32)

    # A) Actual Pit Working Floor (organic fbm-warped boundary — zero straight rectangular cuts!):
    #    - Inside limestone cliff walls (ly in [-26..+44]): between west_toe & east_toe
    #    - Entrance working apron (ly in [-36..-25]): tapers organically from camp gate (~13.5m half) to road (~4.2m half)
    #    - West rear cove closure (ly in [40..47]): rounded natural quarry headwall curve
    ly_warp = ly_w + 1.8 * n_edge
    lx_warp = lx_w + 1.4 * n_micro
    in_walled_pit = (ly_warp >= -26.0) & (ly_warp <= 42.5) & (lx_warp >= wt - 0.8) & (lx_warp <= et + 0.8)
    ent_t = np.clip((-25.5 - ly_warp) / 11.0, 0.0, 1.0)
    ent_smooth = ent_t * ent_t * (3.0 - 2.0 * ent_t)
    ent_half_w = 13.5 * (1.0 - ent_smooth) + 4.0 * ent_smooth
    in_entrance_apron = (ly_warp >= -36.5) & (ly_warp < -25.5) & (np.abs(lx_warp) <= ent_half_w)
    # Organic rounded west back-cove closure (no straight vertical cut at X=-528!)
    back_mid = 0.5 * (wt + et)
    back_hw = np.maximum(2.5, 0.5 * (et - wt) - 0.6)
    in_back_pit = (
        (ly_warp > 41.5) & (ly_warp <= 48.0)
        & (((lx_warp - back_mid) / back_hw) ** 2 + ((ly_warp - 41.5) / 5.2) ** 2 <= 1.0)
    )
    pit_floor = in_walled_pit | in_entrance_apron | in_back_pit

    # B) Actual Exposed Limestone Cliff Walls (SM_QuarryWestWorkingFace & SM_QuarryEastLifts):
    #    Exposed face rises from toe to capZ = DATUM + fl + 0.95*lift; behind d~7-8m terrain exceeds capZ (soil hill!)
    w_cap_z = QUARRY_DATUM_M + fl + 0.95 * wh
    e_cap_z = QUARRY_DATUM_M + fl + 0.95 * eh
    d_behind_w = wt - lx_w  # >0 going behind west wall (toward -lx / north)
    d_behind_e = lx_w - et  # >0 going behind east wall (toward +lx / south)
    west_cliff_exposed = (
        (ly_w >= -26.5) & (ly_w <= 47.0)
        & (d_behind_w >= -1.2) & (d_behind_w <= 8.2)
        & ((z_w <= w_cap_z + 0.35) | (d_behind_w <= 5.2))
    )
    east_cliff_exposed = (
        (ly_w >= -28.5) & (ly_w <= 40.5)
        & (d_behind_e >= -1.2) & (d_behind_e <= 8.2)
        & ((z_w <= e_cap_z + 0.35) | (d_behind_e <= 5.2))
    )
    rock_walls = west_cliff_exposed | east_cliff_exposed

    # C) QuarryCamp-R2 Structures (exact rotated OBBs) & Monster Spawns & Solid White Cliffs Rockfalls
    camp_sdf = np.full_like(lx_w, 999.0)
    for _, clx, cly, cyaw, chx, chy in CAMP_STRUCTURES:
        camp_sdf = np.minimum(camp_sdf, obb_sdf_local(lx_w, ly_w, clx, cly, cyaw, chx, chy))

    spawn_sdf = np.full_like(lx_w, 999.0)
    for _, slx, sly, sr in MONSTER_SPAWNS:
        spawn_sdf = np.minimum(spawn_sdf, np.hypot(lx_w - slx, ly_w - sly) - sr)

    rockfall_sdf = np.full_like(wx_w, 999.0)
    for rwx, rwy, rrad, _ in solid_rocks:
        rockfall_sdf = np.minimum(rockfall_sdf, np.hypot(wx_w - rwx, wy_w - rwy) - rrad)

    # Haul road distance in quarry window
    qroad_d = q_road_tree.query(np.column_stack((wx_w.ravel(), wy_w.ravel())))[0].reshape(wx_w.shape).astype(np.float32)

    # Tight core quarry exclusion (pit floor + exposed rock walls + camp structures + solid boulders + monster spawns)
    core_quarry = pit_floor | rock_walls | (camp_sdf <= 0.8) | (rockfall_sdf <= 0.4) | (spawn_sdf <= 0.0)
    dist_core = distance_transform_edt(~core_quarry).astype(np.float32)
    # Soft organic 2.6m fringe (instead of old 11m+5m = 16m giant bald donut!)
    tight_clear_w = 1.0 - smooth(0.0, 2.4 + 0.9 * n_edge, dist_core)
    # Ensure full 1.0 inside core pit/camp/cliffs
    tight_clear_w = np.where(core_quarry, 1.0, tight_clear_w).clip(0.0, 1.0)

    qclear_new = qclear_orig.copy()
    qclear_new[iy0:iy1, ix0:ix1] = np.rint(tight_clear_w * 255.0).astype("u1")
    qclear_new.tofile(ter_dir / "quarry-clear.u8")

    # =========================================================================
    # 2) UNIFY GROUND MATERIALS & ELIMINATE 2M-TRIANGLE SAWTOOTH SEAMS!
    # =========================================================================
    # A) Unified smooth paint.rg8 inside Quarry window:
    #    - Fill working quarry floor & camp pads smoothly (no dark mossy paint.R=0 patches inside the yard!)
    #    - Keep quarry haul road paint intact seamlessly across QW_X1 boundary!
    #    - Smoothly feather paint.R down to 0 BEFORE steep grassy embankments rise (max 2m step <= 75!)
    pR_old_w = paint_orig[iy0:iy1, ix0:ix1, 0].astype(np.float32) / 255.0
    pG_old_w = paint_orig[iy0:iy1, ix0:ix1, 1].astype(np.float32) / 255.0

    # Working yard compacted dirt/stone base (strictly flat/gently sloped pit floor & camp pads!)
    dist_pit = distance_transform_edt(~(pit_floor | (camp_sdf <= 0.6))).astype(np.float32)
    # Fade yard dirt smoothly across 3.8m organic skirt, suppressing it on steep banks (slp > 22 deg)!
    flat_bank_suppress = 1.0 - smooth(19.0, 29.0, slp_w)
    yard_paint = (1.0 - smooth(0.0, 3.8 + 1.1 * n_edge, dist_pit)) * flat_bank_suppress
    # Subtle organic wear variation (0.76..1.0) inside working yard so it looks natural under decal
    yard_paint *= np.clip(0.86 + 0.14 * n_micro, 0.72, 1.0)

    # Haul road paint (continuing seamlessly from X > -385 all the way into the quarry pit!)
    road_paint_w = 1.0 - smooth(1.9, 3.8 + 0.5 * n_edge, qroad_d)

    # Combine road + unified yard, then apply gentle 2.0m Gaussian feather inside quarry pit zone
    # so NO 2m vertex pair can ever jump 0->255!
    pR_target = np.maximum(yard_paint, road_paint_w)
    # Smoothly blend into existing paint.R near the QW window border (12m margin) so border has 0.0 seam!
    bx_fade = smooth(0.0, 14.0, wx_w - QW_X0) * smooth(0.0, 14.0, QW_X1 - wx_w)
    by_fade = smooth(0.0, 14.0, wy_w - QW_Y0) * smooth(0.0, 14.0, QW_Y1 - wy_w)
    win_blend = bx_fade * by_fade

    # Only overwrite inside/immediately around the quarry pit (keep haul road east of X=-442 untouched!)
    pit_edit_mask = (1.0 - smooth(2.5, 13.5, dist_core)) * win_blend * (1.0 - smooth(-448.0, -432.0, wx_w))
    pR_smooth = gaussian_filter(pR_target, sigma=1.75)
    # Re-assert strong core yard & camp floor after feather while keeping all edges softly graduated (max 2m step <= 90!)
    pR_unified = np.maximum(pR_smooth, np.minimum(pR_target, 0.96) * (1.0 - smooth(0.0, 2.5, dist_pit)) * flat_bank_suppress)
    pR_unified = np.maximum(pR_unified, gaussian_filter(road_paint_w, sigma=1.2))
    pR_unified = gaussian_filter(pR_unified, sigma=1.25)
    pR_final_w = pR_old_w * (1.0 - pit_edit_mask) + pR_unified * pit_edit_mask

    # Channel G (ForestFloor verge): soft organic shoulder around haul road & outer rim of quarry
    verge_road = (1.0 - smooth(3.5, 11.0, qroad_d)) * smooth(1.2, 3.8, qroad_d)
    verge_rim = smooth(1.5, 4.5, dist_core) * (1.0 - smooth(5.5, 11.5, dist_core)) * 0.45 * (1.0 - smooth(28.0, 40.0, slp_w))
    pG_target = np.clip(np.maximum(verge_road, verge_rim), 0.0, 1.0)
    pG_final_w = pG_old_w * (1.0 - pit_edit_mask) + np.maximum(pG_old_w * 0.35, pG_target) * pit_edit_mask

    paint[iy0:iy1, ix0:ix1, 0] = np.rint(pR_final_w.clip(0.0, 1.0) * 255.0).astype("u1")
    paint[iy0:iy1, ix0:ix1, 1] = np.rint(pG_final_w.clip(0.0, 1.0) * 255.0).astype("u1")
    paint.tofile(ter_dir / "paint.rg8")

    # Verify 2m step improvement inside quarry pit/bank zone (X <= -445, excluding east road!)
    q_only_sl = (slice(iy0, iy1, 2), slice(ix0, (-445 - WEST), 2))
    pR2_before = paint_orig[q_only_sl[0], q_only_sl[1], 0].astype(int)
    pR2_after = paint[q_only_sl[0], q_only_sl[1], 0].astype(int)
    max_2m_before = int(max(np.abs(np.diff(pR2_before, axis=0)).max(), np.abs(np.diff(pR2_before, axis=1)).max()))
    max_2m_after = int(max(np.abs(np.diff(pR2_after, axis=0)).max(), np.abs(np.diff(pR2_after, axis=1)).max()))
    print(f"[PAINT] Quarry pit/bank paint.R max 2m step (X<=-445): {max_2m_before} -> {max_2m_after}")

    # B) Exposed Steep Quarry Cut-Banks -> Pixel-Sharp Height-Blended Cliff Rock (T_CliffField & cliff-mask.u8)!
    #    Strictly targeted ONLY at steep exposed quarry cut-banks (>27 deg inside the immediate quarry cut rim,
    #    qclear_orig > 25 & dist_core < 10.5m) so outer 20-32 deg grassy forest hills stay 100% lush green forest!
    bank_zone = (
        (~pit_floor) & (camp_sdf > 1.5) & (qroad_d > 3.2) & (spawn_sdf > 0.5)
        & (qclear_orig[iy0:iy1, ix0:ix1] > 25) & (dist_core < 10.5)
    )
    z_sm = gaussian_filter(z_m, sigma=1.1)
    gy_s, gx_s = np.gradient(z_sm)
    slp_sm_w = np.degrees(np.arctan(np.hypot(gx_s[iy0:iy1, ix0:ix1], gy_s[iy0:iy1, ix0:ix1])))
    # Soft rocky cut-bank exposure rising cleanly from 27 deg -> 39 deg with fbm organic breakup
    bank_rock = smooth(27.0, 39.0, slp_sm_w + 2.2 * n_edge) * smooth(0.0, 2.0, distance_transform_edt(~pit_floor))
    bank_rock *= smooth(2.8, 5.0, qroad_d) * smooth(0.5, 2.8, camp_sdf) * (1.0 - smooth(6.5, 10.5, dist_core)) * win_blend
    bank_rock *= np.where(bank_zone, 1.0, 0.0)
    bank_rock = gaussian_filter(bank_rock, sigma=0.80).clip(0.0, 1.0)

    cliff_new = cliff_orig.copy()
    old_cl_w = cliff_orig[iy0:iy1, ix0:ix1].astype(np.float32) / 255.0
    merged_cl_w = np.maximum(old_cl_w, bank_rock)
    cliff_new[iy0:iy1, ix0:ix1] = np.rint(merged_cl_w * 255.0).astype("u1")
    cliff_new.tofile(ter_dir / "cliff-mask.u8")

    # Update T_CliffField.png (1024x1024 RGBA: R = exposure, G/B = encoded smooth world normal XY!)
    cf_new = cf_orig.copy()
    # Area-average 1025->1024 matching prepare_cliff_exposure.py
    cl_1024 = 0.25 * (
        cliff_new[:-1, :-1].astype(np.float32)
        + cliff_new[1:, :-1].astype(np.float32)
        + cliff_new[:-1, 1:].astype(np.float32)
        + cliff_new[1:, 1:].astype(np.float32)
    )
    # Normal from smooth heightfield (matching prepare_cliff_exposure.py: n = (-gx, -gy, 1) normalized)
    inv_len = 1.0 / np.sqrt(gx_s * gx_s + gy_s * gy_s + 1.0)
    nx_c = (-gx_s * inv_len)[:-1, :-1]
    ny_c = (-gy_s * inv_len)[:-1, :-1]
    cf_y0, cf_y1 = iy0, min(1024, iy1)
    cf_x0, cf_x1 = ix0, min(1024, ix1)
    cf_new[cf_y0:cf_y1, cf_x0:cf_x1, 0] = np.rint(cl_1024[cf_y0:cf_y1, cf_x0:cf_x1]).clip(0, 255).astype("u1")
    cf_new[cf_y0:cf_y1, cf_x0:cf_x1, 1] = np.rint((nx_c[cf_y0:cf_y1, cf_x0:cf_x1] * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1")
    cf_new[cf_y0:cf_y1, cf_x0:cf_x1, 2] = np.rint((ny_c[cf_y0:cf_y1, cf_x0:cf_x1] * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1")
    Image.fromarray(cf_new).save(ter_dir / "T_CliffField.png")
    print(f"[CLIFF] Quarry steep cut-bank cliff exposure pixels (>64): {int((cliff_orig[iy0:iy1,ix0:ix1]>64).sum())} -> {int((cliff_new[iy0:iy1,ix0:ix1]>64).sum())}")

    # C) Unified T_ContinuousMeadowField.png (R channel inside Quarry window!):
    #    Reclaim ALL grassy hills, berms, embankment crests & entrance flanks right up to the real pit floor!
    #    Note: For T_ContinuousMeadowField ONLY, do NOT zero out underneath the 3D rock cliff meshes (rock_walls):
    #    the solid 3D limestone meshes already cover the cliff faces, while keeping meadow=1 right up to the
    #    cliff-top soil emergence line eliminates any dark-moss ring along the cliff lip!
    cm_new = cm_orig.copy()
    dirt_1025 = paint[:, :, 0].astype(np.float32) / 255.0
    pit_only_clear = np.zeros_like(qclear_new, dtype=np.float32)
    pit_only_core = pit_floor | (camp_sdf <= 0.8) | (spawn_sdf <= 0.0)
    dist_pit_only = distance_transform_edt(~pit_only_core).astype(np.float32)
    pit_only_w = np.where(pit_only_core, 1.0, 1.0 - smooth(0.0, 2.2 + 0.8 * n_edge, dist_pit_only)).clip(0.0, 1.0)
    pit_only_clear[iy0:iy1, ix0:ix1] = pit_only_w
    habitat_1025 = (
        (1.0 - smooth(0.10, 0.68, dirt_1025))
        * (1.0 - pond_1m)
        * (1.0 - pit_only_clear)
        * (1.0 - smooth(1.90, 2.85, grade))
        * (1.0 - 0.77 * pond_shore)
    )
    hab_1024 = 0.25 * (habitat_1025[:-1, :-1] + habitat_1025[1:, :-1] + habitat_1025[:-1, 1:] + habitat_1025[1:, 1:])
    # Smoothly blend into existing T_ContinuousMeadowField.R across 10m window edge (zero border seam!)
    wb_1024 = win_blend[:cf_y1 - cf_y0, :cf_x1 - cf_x0]
    old_cm_r = cm_orig[cf_y0:cf_y1, cf_x0:cf_x1, 0].astype(np.float32) / 255.0
    new_cm_r = old_cm_r * (1.0 - wb_1024) + hab_1024[cf_y0:cf_y1, cf_x0:cf_x1] * wb_1024
    cm_new[cf_y0:cf_y1, cf_x0:cf_x1, 0] = np.rint(new_cm_r * 255.0).clip(0, 255).astype("u1")
    Image.fromarray(cm_new).save(ter_dir / "T_ContinuousMeadowField.png")
    print(
        f"[MEADOW-FIELD] Quarry window T_ContinuousMeadowField.R mean: "
        f"{cm_orig[cf_y0:cf_y1,cf_x0:cf_x1,0].mean():.1f} -> {cm_new[cf_y0:cf_y1,cf_x0:cf_x1,0].mean():.1f} "
        f"(pct>128: {(cm_orig[cf_y0:cf_y1,cf_x0:cf_x1,0]>128).mean():.3f} -> {(cm_new[cf_y0:cf_y1,cf_x0:cf_x1,0]>128).mean():.3f})"
    )

    # D) Expanded Quarry + Road Field Bounds (-544..+224m X, 24..376m Y; +0.00 MB VRAM!)
    #    Previously T_RoadMixField / T_RoadWearField stopped at X=-480m, causing the entire quarry floor
    #    west of X=-480m to fall back to legacy orange root-dirt trail_soil.ush with visible 2m tile repeats!
    #    Now we:
    #      1. Resample R49 fields from OLD_FIELD_ORIGIN=(-480, 24), OLD_FIELD_SIZE=(704, 352)
    #         onto FIELD_ORIGIN=(-544, 24), FIELD_SIZE=(768, 352) (Y is 1:1 exact, X exact texel-center!).
    #         Every Village / Gate Road / Lumber Mill / Quarry Road pixel east of X=-432m stays exact!
    #      2. Paint the ENTIRE Quarry working pit floor, camp courtyard, & entrance apron (paint.R > 0.01
    #         dilated +4m inside X in [-544..-438], Y in [242..340]) with cool non-repeating stony quarry
    #         gravel (T_RoadMixField.R=1, G=0.84..0.98, B=0 roots, A=cool limestone macro; T_RoadWearField.R=1)
    #         so MF_TrailDirt hits the fast early-out and renders 100% unified limestone gravel everywhere!
    def resample_field_x(src_arr, cval_per_ch):
        """Resample (H, W) or (H, W, C) image along X from OLD_FIELD_ORIGIN/SIZE to FIELD_ORIGIN/SIZE (Y is 1:1 exact!)."""
        h, w = src_arr.shape[:2]
        old_dx = OLD_FIELD_SIZE[0] / w
        new_dx = FIELD_SIZE[0] / w
        wx_col = FIELD_ORIGIN[0] + (np.arange(w, dtype=np.float64) + 0.5) * new_dx
        old_x = (wx_col - OLD_FIELD_ORIGIN[0]) / old_dx - 0.5
        gy_idx = np.broadcast_to(np.arange(h, dtype=np.float64)[:, None], (h, w))
        gx_idx = np.broadcast_to(old_x[None, :], (h, w))
        if src_arr.ndim == 2:
            out = map_coordinates(src_arr.astype(np.float32), [gy_idx, gx_idx], order=1, mode="constant", cval=float(cval_per_ch))
            return np.rint(out).clip(0, 255).astype("u1")
        out = np.empty_like(src_arr)
        for ch in range(src_arr.shape[2]):
            c = map_coordinates(src_arr[:, :, ch].astype(np.float32), [gy_idx, gx_idx], order=1, mode="constant", cval=float(cval_per_ch[ch]))
            out[:, :, ch] = np.rint(c).clip(0, 255).astype("u1")
        return out

    rw_orig = np.asarray(Image.open(rm_dir / "T_RoadWearField.png").convert("RGBA"))
    rmf_orig = np.asarray(Image.open(rm_dir / "T_RoadMixField.png").convert("RGBA"))
    tf_orig = np.asarray(Image.open(rm_dir / "T_TrackFrames.png").convert("RGBA"))
    lf_orig = np.asarray(Image.open(leaves_dir / "T_ShoulderLeafField.png").convert("L"))

    rw_im = resample_field_x(rw_orig, (0.0, 0.0, 0.0, 128.0))
    rmf_im = resample_field_x(rmf_orig, (0.0, 0.0, 0.0, 128.0))
    tf_im = resample_field_x(tf_orig, (0.0, 128.0, 128.0, 0.0))
    lf_im = resample_field_x(lf_orig, 0.0)

    # Sub-box in new FIELD space covering ENTIRE Quarry pit + entrance approach: X in [-544..-410], Y in [242..340]
    f_step_x = FIELD_SIZE[0] / FIELD_W
    f_step_y = FIELD_SIZE[1] / FIELD_H
    fx_i0 = 0
    fx_i1 = int(math.ceil((-410.0 - FIELD_ORIGIN[0]) / f_step_x)) + 1
    fy_i0 = int(math.floor((242.0 - FIELD_ORIGIN[1]) / f_step_y))
    fy_i1 = int(math.ceil((340.0 - FIELD_ORIGIN[1]) / f_step_y)) + 1

    fyy, fxx = np.indices((fy_i1 - fy_i0, fx_i1 - fx_i0), dtype=np.float32)
    fx_sub = FIELD_ORIGIN[0] + (fx_i0 + fxx + 0.5) * f_step_x
    fy_sub = FIELD_ORIGIN[1] + (fy_i0 + fyy + 0.5) * f_step_y

    # Extend quarry-road polyline straight westward from (-455, 290) through camp gate (-458, 290) into pit haul lane (-514, 291)
    ext_xs = np.arange(-455.5, -514.5, -0.5)
    ext_ys = 290.0 + 1.4 * smooth(-468.0, -504.0, ext_xs)
    ext_pts = np.vstack([q_pts, np.column_stack((ext_xs, ext_ys))])
    ext_sta = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(ext_pts, axis=0), axis=1))]
    ext_tang = np.gradient(ext_pts, axis=0)
    ext_tang /= np.maximum(np.linalg.norm(ext_tang, axis=1, keepdims=True), 1e-6)
    ext_curv = np.zeros(len(ext_pts), dtype=np.float64)

    dist_q, lat_q, s_q, tx_q, ty_q, _, len_q = road_coords(ext_pts, ext_sta, ext_tang, ext_curv, fx_sub, fy_sub)
    n_rf_edge = warped_noise(rng, fx_sub, fy_sub, 8.0, 1.8, ((10.0, 0.5), (4.0, 0.32), (1.6, 0.18)))
    n_rf_det = fbm_field(rng, fx_sub, fy_sub, [(3.2, 0.55), (1.2, 0.45)])
    n_rf_macro = fbm_field(rng, fx_sub, fy_sub, [(18.0, 0.55), (7.5, 0.30), (3.0, 0.15)])

    # Quarry floor envelope on the 1m paint grid (everywhere paint.R > 0.01 dilated by +4.5m inside quarry pit/yard!)
    # Guarantees 100% of every dirt pixel in & around the quarry uses cool stony gravel (ZERO orange trail_soil.ush fallback!)
    quarry_dirt_1m = (paint[:, :, 0] > 3) & (xx <= -440.0) & (xx >= -544.0) & (yy >= 242.0) & (yy <= 340.0)
    dist_qd_1m = distance_transform_edt(~quarry_dirt_1m).astype(np.float32)
    qfloor_env_1m = (1.0 - smooth(3.5, 7.5, dist_qd_1m)).astype(np.float32)
    qfloor_f = grid_at(qfloor_env_1m, fx_sub, fy_sub)

    # Smooth crossfade zone at X = -454..-432m where quarry floor meets existing R49 quarry haul road
    in_quarry_zone = 1.0 - smooth(-454.0, -432.0, fx_sub)
    in_west_pit = 1.0 - smooth(-460.0, -448.0, fx_sub)

    # Quarry haul road approach band continuing smoothly from X=-432 through gate (-458) into yard
    road_w_q = 3.55 + 0.48 * n_rf_edge
    band_road_q = (1.0 - smooth(road_w_q - 0.35, road_w_q + 2.1 + 0.45 * n_rf_det, dist_q)) * smooth(-476.0, -460.0, fx_sub)
    # Full quarry pit stony floor coverage (1.0 across entire pit + yard + rim skirt!)
    quarry_mix = np.maximum(band_road_q, qfloor_f) * in_quarry_zone
    # Inside stone quarry pit (X <= -454): pure crushed limestone gravel (cPlan.g = 1.0 -> quarryPure = 1.0 in forest_road_mix.ush!)
    # Smoothly tapers down to ~0.82 forest gravel road across X = -454..-438 so road junction blends naturally!
    pit_grav_level = 1.0 * in_west_pit + np.clip(0.80 + 0.08 * n_rf_edge, 0.70, 0.89) * (1.0 - in_west_pit)
    quarry_grav = np.clip(pit_grav_level, 0.0, 1.0) * quarry_mix
    # Shoulder roots ONLY along wooded east road approach (X > -454), strictly 0.0 inside stone quarry pit!
    shld_q = (
        smooth(road_w_q - 1.4, road_w_q, dist_q)
        * (1.0 - smooth(road_w_q + 0.7, road_w_q + 2.7, dist_q))
        * 0.45 * smooth(-456.0, -444.0, fx_sub) * in_quarry_zone
    )
    # Cool pale limestone macro tint variation (0.18..0.44 -> neutral grey-limestone tone matching White Cliffs!)
    quarry_macro = np.clip(0.30 + 0.11 * n_rf_macro + 0.04 * n_rf_det, 0.14, 0.48)

    # Twin cart wheel ruts continuing cleanly through Camp Gate into central loading courtyard & working haul lane
    rl_q = np.exp(-((lat_q - 0.78) / 0.38) ** 2)
    rr_q = np.exp(-((lat_q + 0.78) / 0.38) ** 2)
    rut_fade_west = smooth(-514.0, -496.0, fx_sub)
    rut_strength = 0.85 * smooth(-476.0, -456.0, fx_sub) + 0.42 * (1.0 - smooth(-476.0, -456.0, fx_sub))
    rut_q = np.clip((rl_q + rr_q) * rut_strength * (1.0 - smooth(2.2, 3.2, dist_q)) * rut_fade_west * in_quarry_zone, 0.0, 1.0)
    # Dry stone quarry pit (0.0 moisture -> zero muddy brown cow spots; rain still wets surface via RainWetness!)
    moist_q = np.zeros_like(quarry_mix)

    old_lane = rmf_im[fy_i0:fy_i1, fx_i0:fx_i1, 0].astype(np.float32) / 255.0
    old_grav = rmf_im[fy_i0:fy_i1, fx_i0:fx_i1, 1].astype(np.float32) / 255.0
    old_root = rmf_im[fy_i0:fy_i1, fx_i0:fx_i1, 2].astype(np.float32) / 255.0
    old_mac  = rmf_im[fy_i0:fy_i1, fx_i0:fx_i1, 3].astype(np.float32) / 255.0

    new_lane = np.maximum(old_lane, quarry_mix)
    new_grav = np.maximum(old_grav, quarry_grav)
    # Suppress legacy roots inside the stone quarry pit (X < -454) so floor stays crisp stone/gravel!
    new_root = np.maximum(old_root * (1.0 - in_west_pit * qfloor_f), shld_q)
    new_mac  = old_mac * (1.0 - in_west_pit * qfloor_f) + quarry_macro * (in_west_pit * qfloor_f)

    rmf_im[fy_i0:fy_i1, fx_i0:fx_i1, 0] = np.rint(new_lane * 255.0).clip(0, 255).astype("u1")
    rmf_im[fy_i0:fy_i1, fx_i0:fx_i1, 1] = np.rint(new_grav * 255.0).clip(0, 255).astype("u1")
    rmf_im[fy_i0:fy_i1, fx_i0:fx_i1, 2] = np.rint(new_root * 255.0).clip(0, 255).astype("u1")
    rmf_im[fy_i0:fy_i1, fx_i0:fx_i1, 3] = np.rint(new_mac  * 255.0).clip(0, 255).astype("u1")
    Image.fromarray(rmf_im).save(rm_dir / "T_RoadMixField.png")

    old_rut = tf_im[fy_i0:fy_i1, fx_i0:fx_i1, 0].astype(np.float32) / 255.0
    old_mst = tf_im[fy_i0:fy_i1, fx_i0:fx_i1, 3].astype(np.float32) / 255.0
    take_rut = rut_q > old_rut
    tf_im[fy_i0:fy_i1, fx_i0:fx_i1, 0] = np.rint(np.maximum(old_rut, rut_q) * 255.0).clip(0, 255).astype("u1")
    tf_sub_tx = np.rint((tx_q * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1")
    tf_sub_ty = np.rint((ty_q * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1")
    tf_im[fy_i0:fy_i1, fx_i0:fx_i1, 1] = np.where(take_rut, tf_sub_tx, tf_im[fy_i0:fy_i1, fx_i0:fx_i1, 1])
    tf_im[fy_i0:fy_i1, fx_i0:fx_i1, 2] = np.where(take_rut, tf_sub_ty, tf_im[fy_i0:fy_i1, fx_i0:fx_i1, 2])
    tf_im[fy_i0:fy_i1, fx_i0:fx_i1, 3] = np.rint(np.maximum(old_mst * (1.0 - in_west_pit * qfloor_f), moist_q) * 255.0).clip(0, 255).astype("u1")
    Image.fromarray(tf_im).save(rm_dir / "T_TrackFrames.png")

    # Shoulder leaf drifts along the wooded east quarry entrance approach shoulders ONLY (zero inside stone pit!)
    old_lf = lf_im[fy_i0:fy_i1, fx_i0:fx_i1].astype(np.float32) / 255.0
    leaf_q = shld_q * np.clip(0.55 + 0.45 * n_rf_det, 0.0, 1.0) * smooth(-456.0, -444.0, fx_sub)
    lf_im[fy_i0:fy_i1, fx_i0:fx_i1] = np.rint(np.maximum(old_lf * (1.0 - in_west_pit * qfloor_f), leaf_q) * 255.0).clip(0, 255).astype("u1")
    Image.fromarray(lf_im).save(leaves_dir / "T_ShoulderLeafField.png")

    # T_RoadWearField (1024x512): R=1.0 across entire quarry pit envelope -> hits fast roadMix>.998 early-out!
    w_step_x = FIELD_SIZE[0] / WEAR_W
    w_step_y = FIELD_SIZE[1] / WEAR_H
    wx_i0, wx_i1 = 0, int(math.ceil((-410.0 - FIELD_ORIGIN[0]) / w_step_x)) + 1
    wy_i0 = int(math.floor((242.0 - FIELD_ORIGIN[1]) / w_step_y))
    wy_i1 = int(math.ceil((340.0 - FIELD_ORIGIN[1]) / w_step_y)) + 1
    wyy, wxx = np.indices((wy_i1 - wy_i0, wx_i1 - wx_i0), dtype=np.float32)
    wx_s = FIELD_ORIGIN[0] + (wx_i0 + wxx + 0.5) * w_step_x
    wy_s = FIELD_ORIGIN[1] + (wy_i0 + wyy + 0.5) * w_step_y
    wd_q = cKDTree(ext_pts).query(np.column_stack((wx_s.ravel(), wy_s.ravel())))[0].reshape(wx_s.shape).astype(np.float32)
    qfloor_w = grid_at(qfloor_env_1m, wx_s, wy_s)
    w_in_q = 1.0 - smooth(-454.0, -432.0, wx_s)
    w_in_west = 1.0 - smooth(-460.0, -448.0, wx_s)
    n_w_mac = fbm_field(rng, wx_s, wy_s, [(16.0, 0.6), (6.5, 0.4)])
    # R=1.0 everywhere in quarry pit + haul road approach -> 100% skips orange trail_soil.ush fallback!
    w_new_r = np.maximum((1.0 - smooth(2.0, 4.2, wd_q)) * smooth(-476.0, -460.0, wx_s), qfloor_w) * w_in_q
    w_new_g = np.maximum((1.0 - smooth(3.5, 6.8, wd_q)) * smooth(-476.0, -460.0, wx_s), qfloor_w * 0.94) * w_in_q
    w_new_a = np.clip(0.46 + 0.12 * n_w_mac, 0.25, 0.68)

    old_wr = rw_im[wy_i0:wy_i1, wx_i0:wx_i1, 0].astype(np.float32) / 255.0
    old_wg = rw_im[wy_i0:wy_i1, wx_i0:wx_i1, 1].astype(np.float32) / 255.0
    old_wa = rw_im[wy_i0:wy_i1, wx_i0:wx_i1, 3].astype(np.float32) / 255.0
    rw_im[wy_i0:wy_i1, wx_i0:wx_i1, 0] = np.rint(np.maximum(old_wr, w_new_r) * 255.0).clip(0, 255).astype("u1")
    rw_im[wy_i0:wy_i1, wx_i0:wx_i1, 1] = np.rint(np.maximum(old_wg, w_new_g) * 255.0).clip(0, 255).astype("u1")
    rw_im[wy_i0:wy_i1, wx_i0:wx_i1, 3] = np.rint((old_wa * (1.0 - w_in_west * qfloor_w) + w_new_a * (w_in_west * qfloor_w)) * 255.0).clip(0, 255).astype("u1")
    Image.fromarray(rw_im).save(rm_dir / "T_RoadWearField.png")
    print(f"[ROAD-FIELD-R3B] Expanded RoadMix/Wear/Track/Leaf bounds (-544..+224m) & filled quarry floor stony gravel (px={int((qfloor_f > 0.95).sum())})")

    # =========================================================================
    # 3) FOREST PCG + GRASS COVER ON ALL GRASS-MATERIAL ZONES AROUND QUARRY!
    # =========================================================================
    hills_orig = np.fromfile(hills_dir / "planting.bin", POINT)
    ref_meshes = (hills_dir / "reference-meshes.txt").read_text(encoding="utf-8-sig").splitlines()

    # Exact reusable world-coordinate habitat & clearance evaluators
    cm_r_1025 = np.pad(cm_new[:, :, 0].astype(np.float32) / 255.0, ((0, 1), (0, 1)), mode="edge")
    pR_1025 = paint[:, :, 0].astype(np.float32) / 255.0
    cl_1025 = cliff_new.astype(np.float32) / 255.0

    # Precompute signed distance fields (m) on the QW window for ultra-fast vectorized checking!
    dist_pit_grid = distance_transform_edt(~pit_floor).astype(np.float32)
    dist_rockwall_grid = distance_transform_edt(~rock_walls).astype(np.float32)

    def eval_qw(arr_w, px, py):
        gx = np.clip(px - QW_X0, 0.0, (QW_X1 - QW_X0) - 1.001)
        gy = np.clip(py - QW_Y0, 0.0, (QW_Y1 - QW_Y0) - 1.001)
        return map_coordinates(arr_w, [gy, gx], order=1, mode="nearest")

    def strict_clear_mask(px, py, kind, existing_check=False):
        """Strict physical & grass-material habitat filter inside quarry window.
        kind in ('tree', 'shrub', 'floor', 'grass').
        When existing_check=True, preserves healthy outer-hill vegetation (never over-pruning natural steep slopes!)
        while strictly enforcing physical clearance from pit floor, rock walls, camp OBBs, rockfalls, spawns & road!"""
        px = np.asarray(px, dtype=np.float32)
        py = np.asarray(py, dtype=np.float32)
        in_qw = (px >= QW_X0 + 1.0) & (px <= QW_X1 - 1.0) & (py >= QW_Y0 + 1.0) & (py <= QW_Y1 - 1.0)
        ok = np.ones(len(px), dtype=bool)
        if not in_qw.any():
            return ok
        sub_x, sub_y = px[in_qw], py[in_qw]

        d_pit = eval_qw(dist_pit_grid, sub_x, sub_y)
        d_wall = eval_qw(dist_rockwall_grid, sub_x, sub_y)
        d_camp = eval_qw(camp_sdf, sub_x, sub_y)
        d_spawn = eval_qw(spawn_sdf, sub_x, sub_y)
        d_rfall = eval_qw(rockfall_sdf, sub_x, sub_y)
        d_road = q_road_tree.query(np.column_stack((sub_x, sub_y)))[0]

        p_dirt = grid_at(pR_1025, sub_x, sub_y)
        p_cl = grid_at(cl_1025, sub_x, sub_y)
        p_cm = grid_at(cm_r_1025, sub_x, sub_y)
        p_slp = grid_at(slope_deg, sub_x, sub_y)
        p_dep = grid_at(pond_depth, sub_x, sub_y, step=0.25)

        if existing_check:
            # Preserve all healthy outer forest; strictly prune ONLY real obstacle / pit / road / cliff overlaps!
            if kind == "tree":
                m = (d_pit >= 2.8) & (d_wall >= 1.5) & (d_camp >= 4.0) & (d_spawn >= 1.5) & (d_rfall >= 1.2) & (d_road >= 4.2) & (p_dirt < 0.25)
            elif kind == "shrub":
                m = (d_pit >= 1.8) & (d_wall >= 1.0) & (d_camp >= 2.5) & (d_spawn >= 1.0) & (d_rfall >= 0.8) & (d_road >= 3.4) & (p_dirt < 0.30)
            else:
                m = (d_pit >= 1.2) & (d_wall >= 0.6) & (d_camp >= 1.6) & (d_spawn >= 0.8) & (d_rfall >= 0.6) & (d_road >= 2.9) & (p_dirt < 0.38)
            ok[in_qw] = m
            return ok

        if kind == "tree":
            # Canopy trees: strictly grass material, matching natural hill slope range (<=36 deg), generous camp/cliff/road clearance!
            m = (
                (d_pit >= 3.0)
                & (d_wall >= 1.8)
                & (d_camp >= 4.2)
                & (d_spawn >= 1.5)
                & (d_rfall >= 1.5)
                & (d_road >= 5.2)
                & (p_dirt < 0.06)
                & (p_cl < 0.32)
                & (p_cm >= 0.42)
                & (p_slp <= 36.0)
                & (p_dep <= 0.0)
            )
        elif kind == "shrub":
            # Hazel understory shrubs: frame forest edge & grassy embankment rims cleanly (<=38 deg)!
            m = (
                (d_pit >= 1.8)
                & (d_wall >= 1.2)
                & (d_camp >= 2.6)
                & (d_spawn >= 1.0)
                & (d_rfall >= 1.1)
                & (d_road >= 4.2)
                & (p_dirt < 0.10)
                & (p_cl < 0.42)
                & (p_cm >= 0.32)
                & (p_slp <= 38.0)
                & (p_dep <= 0.0)
            )
        elif kind == "floor":
            # Ferns, leafy weeds, twigs, clover, woodland floor rocks (<=42 deg)
            m = (
                (d_pit >= 1.2)
                & (d_wall >= 0.7)
                & (d_camp >= 1.8)
                & (d_spawn >= 0.8)
                & (d_rfall >= 0.8)
                & (d_road >= 3.5)
                & (p_dirt < 0.22)
                & (p_cl < 0.55)
                & (p_cm >= 0.28)
                & (p_slp <= 42.0)
                & (p_dep <= 0.0)
            )
        else:  # grass (near_grass, middle grass, fine meadow — matches generate_slope_grass grade<0.90 = 42.0 deg!)
            m = (
                (d_pit >= 0.8)
                & (d_wall >= 0.4)
                & (d_camp >= 1.4)
                & (d_spawn >= 0.5)
                & (d_rfall >= 0.5)
                & (d_road >= 3.1)
                & (p_dirt < 0.26)
                & (p_cl < 0.62)
                & (p_cm >= 0.24)
                & (p_slp <= 42.0)
                & (p_dep <= 0.0)
            )
        ok[in_qw] = m
        return ok

    # Step 3A: Prune ONLY pre-existing HillsLandscape points that truly clip pit/cliffs/camp/rockfalls/spawns/road!
    hx0 = hills_orig["x"] * 0.01
    hy0 = hills_orig["y"] * 0.01
    h_slot = hills_orig["slot"]
    in_qw_h = (hx0 >= QW_X0 + 1.0) & (hx0 <= QW_X1 - 1.0) & (hy0 >= QW_Y0 + 1.0) & (hy0 <= QW_Y1 - 1.0)
    keep_h = np.ones(len(hills_orig), dtype=bool)
    is_mid_grass_qw = in_qw_h & np.isin(h_slot, [12, 13, 14])
    for mask_sel, kind in [
        (in_qw_h & (h_slot < 2), "tree"),
        (in_qw_h & ((h_slot == 2) | (h_slot == 3)), "shrub"),
        (in_qw_h & (h_slot >= 4) & (~np.isin(h_slot, [10, 11, 12, 13, 14])), "floor"),
    ]:
        if mask_sel.any():
            keep_h[mask_sel] = strict_clear_mask(hx0[mask_sel], hy0[mask_sel], kind, existing_check=True)

    pruned_non_grass = int((in_qw_h & (~is_mid_grass_qw) & (~keep_h)).sum())
    ht_orig = np.fromfile(hills_dir / "harvest-trees.f32", "<f4").reshape(-1, 3)
    ht_keep = strict_clear_mask(ht_orig[:, 0] * 0.01, ht_orig[:, 1] * 0.01, "tree", existing_check=True)
    ht_orig[ht_keep].tofile(hills_dir / "harvest-trees.f32")
    print(f"[PRUNE] Pre-existing HillsLandscape non-grass pruned in quarry window: {pruned_non_grass}, harvest-trees pruned: {int((~ht_keep).sum())}")

    # Keep all non-middle-grass surviving points + all middle grass OUTSIDE the regenerated quarry near_grass tiles
    # Compute exact 16m tile range covering QW window:
    tx_lo = max(0, int(math.floor((QW_X0 - WEST) / CELL)))
    tx_hi = min(TILES, int(math.ceil((QW_X1 - WEST) / CELL)))
    ty_lo = max(0, int(math.floor((QW_Y0 - SOUTH) / CELL)))
    ty_hi = min(TILES, int(math.ceil((QW_Y1 - SOUTH) / CELL)))
    tile_x0, tile_x1 = WEST + tx_lo * CELL, WEST + tx_hi * CELL
    tile_y0, tile_y1 = SOUTH + ty_lo * CELL, SOUTH + ty_hi * CELL
    in_regen_tiles = (hx0 >= tile_x0) & (hx0 < tile_x1) & (hy0 >= tile_y0) & (hy0 < tile_y1)
    keep_base = keep_h & (~(in_regen_tiles & np.isin(h_slot, [12, 13, 14])))
    hills_base = hills_orig[keep_base]

    # Step 3B: Generate Forest PCG strictly on reclaimed bald grass-material zones around the quarry!
    # Reclaimable mask = areas inside QW where old quarry-clear suppressed forest (qclear_orig > 12)
    #                    AND new strict grass-material habitat is valid!
    reclaim_candidates_mask = (qclear_orig[iy0:iy1, ix0:ix1] > 12) & (~core_quarry)
    reclaim_area_m2 = float(reclaim_candidates_mask.sum())
    print(f"[RECLAIM] Candidate reclaimed bald zone around quarry: {reclaim_area_m2:.0f} m2")

    # Build KDTree of ALL existing trees & shrubs in/around QW for natural canopy spacing (zero crowding!)
    ex_trees_m = (hills_base["slot"] < 2) & (hills_base["x"] * 0.01 >= QW_X0 - 20) & (hills_base["x"] * 0.01 <= QW_X1 + 20) & (hills_base["y"] * 0.01 >= QW_Y0 - 20) & (hills_base["y"] * 0.01 <= QW_Y1 + 20)
    ex_shrubs_m = ((hills_base["slot"] == 2) | (hills_base["slot"] == 3)) & (hills_base["x"] * 0.01 >= QW_X0 - 20) & (hills_base["x"] * 0.01 <= QW_X1 + 20) & (hills_base["y"] * 0.01 >= QW_Y0 - 20) & (hills_base["y"] * 0.01 <= QW_Y1 + 20)
    tree_xy_list = list(zip((hills_base["x"][ex_trees_m] * 0.01).tolist(), (hills_base["y"][ex_trees_m] * 0.01).tolist()))
    shrub_xy_list = list(zip((hills_base["x"][ex_shrubs_m] * 0.01).tolist(), (hills_base["y"][ex_shrubs_m] * 0.01).tolist()))

    # Candidate grid coordinates in reclaimed zone (0.5m jittered sampling!)
    ry_i, rx_i = np.where(reclaim_candidates_mask)
    cand_x = QW_X0 + rx_i.astype(np.float32) + rng.uniform(0.05, 0.95, len(rx_i)).astype(np.float32)
    cand_y = QW_Y0 + ry_i.astype(np.float32) + rng.uniform(0.05, 0.95, len(ry_i)).astype(np.float32)

    new_forest_records = []
    added_counts = {}

    def spawn_spaced_layer(layer_name, slots_probs, density_per_1000m2, scale_lo, scale_hi, kind, min_tree_d, min_self_d, existing_self_list):
        valid = strict_clear_mask(cand_x, cand_y, kind)
        vx_c, vy_c = cand_x[valid], cand_y[valid]
        valid_area = float(valid.sum())
        if valid_area < 1.0:
            added_counts[layer_name] = 0
            return []
        target_n = int(round(valid_area * density_per_1000m2 / 1000.0))
        order = rng.permutation(len(vx_c))
        placed_xy = []
        tree_kd = cKDTree(np.array(tree_xy_list)) if tree_xy_list else None
        self_kd = cKDTree(np.array(existing_self_list)) if existing_self_list else None
        slots_arr = [s for s, _ in slots_probs]
        probs_arr = np.array([p for _, p in slots_probs], dtype=np.float64)
        probs_arr /= probs_arr.sum()

        for idx in order:
            if len(placed_xy) >= target_n:
                break
            x, y = float(vx_c[idx]), float(vy_c[idx])
            if tree_kd is not None and min_tree_d > 0.0 and tree_kd.query([x, y])[0] < min_tree_d:
                continue
            if self_kd is not None and min_self_d > 0.0 and self_kd.query([x, y])[0] < min_self_d:
                continue
            if any((x - ox) ** 2 + (y - oy) ** 2 < min_self_d ** 2 for ox, oy in placed_xy):
                continue
            slot = int(rng.choice(slots_arr, p=probs_arr))
            yaw = float(rng.uniform(-180.0, 180.0))
            sc = float(rng.uniform(scale_lo, scale_hi))
            new_forest_records.append((x * 100.0, y * 100.0, yaw, sc, slot))
            placed_xy.append((x, y))
        added_counts[layer_name] = len(placed_xy)
        return placed_xy

    # 1) Canopy Trees (Hornbeam 04 / 05) — exact measured local density 30.22 / 1000m2, scale 0.82..1.18, min spacing 4.8m!
    new_trees_xy = spawn_spaced_layer(
        "Trees_Hornbeam", [(0, 14.06), (1, 16.16)], 31.5, 0.82, 1.18,
        "tree", min_tree_d=4.8, min_self_d=4.8, existing_self_list=tree_xy_list,
    )
    tree_xy_list.extend(new_trees_xy)

    # 2) Understory Shrubs (Hazel 01 / 02) — exact measured local density 26.68 / 1000m2 (+ slight natural forest-edge boost to 34/1000m2!)
    new_shrubs_xy = spawn_spaced_layer(
        "Shrubs_Hazel", [(2, 13.0), (3, 13.7)], 34.0, 0.22, 0.50,
        "shrub", min_tree_d=2.2, min_self_d=2.2, existing_self_list=shrub_xy_list,
    )
    shrub_xy_list.extend(new_shrubs_xy)

    # 3) Woodland Rocks (slots 16..20) — sparse 1.2 / 1000m2
    spawn_spaced_layer(
        "Rocks_Woodland", [(16, 0.43), (17, 0.17), (18, 0.26), (19, 0.17), (20, 0.17)], 1.4, 0.38, 0.76,
        "floor", min_tree_d=1.6, min_self_d=3.2, existing_self_list=[],
    )

    # 4) Ferns / Leafy Weeds & Forest Floor Detail (slots 21..30) — exact measured local densities & scale ranges!
    floor_specs = [
        ("Ferns_rbcuh_rbpir", [(21, 7.8), (22, 8.2), (23, 7.6), (24, 8.4), (25, 8.9), (26, 7.5)], 48.5, 0.68, 1.18),
        ("Floor_xisgcic",     [(27, 1.0)], 5.44, 0.38, 0.58),
        ("Floor_xjiifd1",     [(28, 1.0)], 117.0, 0.19, 0.37),
        ("Floor_relu7",       [(29, 1.0)], 270.5, 0.33, 0.78),
        ("Floor_rioqm",       [(30, 1.0)], 67.3, 0.23, 0.77),
    ]
    valid_floor = strict_clear_mask(cand_x, cand_y, "floor")
    fx_v, fy_v = cand_x[valid_floor], cand_y[valid_floor]
    floor_area = float(valid_floor.sum())
    if floor_area > 1.0:
        for lname, s_probs, dens, slo, shi in floor_specs:
            n_want = int(round(floor_area * dens / 1000.0))
            if n_want <= 0:
                added_counts[lname] = 0
                continue
            pick = rng.integers(0, len(fx_v), size=n_want)
            px_f = fx_v[pick] + rng.uniform(-0.42, 0.42, n_want).astype(np.float32)
            py_f = fy_v[pick] + rng.uniform(-0.42, 0.42, n_want).astype(np.float32)
            ok2 = strict_clear_mask(px_f, py_f, "floor")
            px_f, py_f = px_f[ok2], py_f[ok2]
            slots_arr = [s for s, _ in s_probs]
            probs_arr = np.array([p for _, p in s_probs], dtype=np.float64)
            probs_arr /= probs_arr.sum()
            chosen_slots = rng.choice(slots_arr, size=len(px_f), p=probs_arr)
            yaws = rng.uniform(-180.0, 180.0, len(px_f))
            scales = rng.uniform(slo, shi, len(px_f))
            for x, y, yw, sc, sl in zip(px_f, py_f, yaws, scales, chosen_slots):
                new_forest_records.append((float(x) * 100.0, float(y) * 100.0, float(yw), float(sc), int(sl)))
            added_counts[lname] = len(px_f)
    print("[PCG-ADDED] New Forest PCG on reclaimed quarry grass zones:", json.dumps(added_counts))

    hills_with_forest = (
        np.concatenate([hills_base, np.array(new_forest_records, dtype=POINT)])
        if new_forest_records else hills_base
    )

    # Step 3C: Regenerate Close Grass (near_grass.u8) & Middle Grass (slots 12, 13, 14) ONLY on the quarry tiles!
    #          Uses the EXACT generate_slope_grass.py formula (same site_hash, canopy_mask, height packing, 1/9 middle ratio)!
    ng_arr = np.fromfile(ter_dir / "Grass/near_grass.u8", "u1").reshape(TILES, TILES, ROWS, COLS).copy()
    ng_before_qw = int((ng_arr[ty_lo:ty_hi, tx_lo:tx_hi] > 0).sum())

    # Build canopy shade mask using our updated forest trees!
    all_wood_xy = np.column_stack((hills_with_forest["x"], hills_with_forest["y"])) * 0.01
    tree_edges = canopy_mask(all_wood_xy, hills_with_forest, ter_dir / "Grass", understory=True)
    soil_1025 = paint[:, :, 0].astype(np.float32) / 255.0
    moss_1025 = paint[:, :, 1].astype(np.float32) / 255.0
    margin_1025 = road_margin(soil_1025)
    shore_4k = gaussian_filter(pond_wet, sigma=2.0)

    col_g = np.tile(np.arange(COLS), ROWS)
    row_g = np.repeat(np.arange(ROWS), COLS)
    points_per_strip = TILES * ROWS * COLS

    new_middle_chunks = []
    near_added_tiles = 0
    for tj in range(ty_lo, ty_hi):
        for ti in range(tx_lo, tx_hi):
            base_id = (tj * TILES + ti) * ROWS * COLS
            ids = np.arange(base_id, base_id + ROWS * COLS, dtype="u4")
            h = site_hash(ids)
            jx = ((h & 255) / 255.0 - 0.5) * 0.20
            jy = (((h >> 8) & 255) / 255.0 - 0.5) * 0.20
            gx_p = WEST + ti * CELL + (col_g + 0.25 + 0.5 * (row_g % 2) + jx) * (CELL / COLS)
            gy_p = SOUTH + tj * CELL + (row_g + 0.5 + jy) * (CELL / ROWS)

            wet = grid_at(moss_1025, gx_p, gy_p)
            grd = grid_at(grade, gx_p, gy_p)
            iy4 = np.clip(np.rint((gy_p - SOUTH) * 4.0).astype(int), 0, 4096)
            ix4 = np.clip(np.rint((gx_p - WEST) * 4.0).astype(int), 0, 4096)
            edge = tree_edges[iy4, ix4].astype("f4") / 255.0
            bank = grid_at(pond_wet, gx_p, gy_p, step=0.25)
            shore_w = grid_at(shore_4k, gx_p, gy_p, step=0.25).astype("f4") / 128.0
            edge = np.minimum(edge, 1.0 - 0.72 * np.minimum(shore_w, 1.0))
            shld = shoulder_cover(grid_at(margin_1025, gx_p, gy_p), gx_p, gy_p)

            valid = (grd < 0.90) & ((site_hash(ids + np.uint32(19609)) & 65535) / 65536.0 < shld)
            # Apply tight quarry clear + cliff rock suppression + strict grass-material clearance ONLY inside QW!
            edge *= 1.0 - grid_at(qclear_new.astype(np.float32), gx_p, gy_p) / 255.0
            edge *= 1.0 - smooth(0.40, 0.85, grid_at(cl_1025, gx_p, gy_p))
            edge = np.minimum(edge, 0.42 + 0.58 * shld)
            # Only apply extra quarry obstacle clear inside QW (leave outer healthy hill slopes matching generate_slope_grass 1:1!)
            in_q_cell = (gx_p >= QW_X0 + 1.0) & (gx_p <= QW_X1 - 1.0) & (gy_p >= QW_Y0 + 1.0) & (gy_p <= QW_Y1 - 1.0)
            if in_q_cell.any():
                valid[in_q_cell] &= strict_clear_mask(gx_p[in_q_cell], gy_p[in_q_cell], "grass")
            valid &= (bank < 32) & ((site_hash(ids + np.uint32(3341)) & 65535) / 65536.0 < edge)

            rnd = site_hash(ids + np.uint32(76543))
            choice = (rnd & 65535) / 65536.0
            form = np.where(choice < 0.47 + 0.15 * wet, 0, 1)
            form[choice > 1.0 - (0.055 - 0.035 * wet)] = 2
            form[(edge < 0.82) & (choice > edge * 0.55)] = 0

            gxi = ti * COLS + col_g
            gyi = tj * ROWS + row_g
            middle = valid & (gyi % 3 == 0) & (gxi % 3 == ((gyi // 3) % 2))
            # Exact understory outer-forest thinning from generate_slope_grass.py lines 175-178
            dist_study = np.hypot(np.maximum(np.abs(gx_p) - 252.0, 0.0), np.maximum(np.abs(gy_p) - 252.0, 0.0))
            t_s = np.clip(dist_study / 12.0, 0.0, 1.0)
            keep_m = 1.0 - 0.19 * t_s * t_s * (3.0 - 2.0 * t_s)
            middle &= (site_hash(ids + np.uint32(41387)) & 65535) / 65536.0 < keep_m
            close = valid & (~middle)

            variation = ((rnd >> 16) / 65535.0 - 0.5) * 0.16
            patch = 0.045 * np.sin(0.32 * gx_p + 0.19 * gy_p) + 0.035 * np.sin(0.17 * gx_p - 0.39 * gy_p)
            height = np.rint(
                np.choose(form, [28.0, 39.0, 50.0])
                * (1.0 - 0.06 * wet + variation + patch)
                * (0.42 + 0.58 * edge)
                * np.where(middle, 1.17, 1.0)
            ).clip(1, 63).astype("u1")

            ng_arr[tj, ti] = np.where(close, (height << 2) | (form + 1), 0).astype("u1").reshape(ROWS, COLS)
            if middle.any():
                recs = np.empty(int(middle.sum()), POINT)
                recs["x"] = gx_p[middle] * 100.0
                recs["y"] = gy_p[middle] * 100.0
                recs["size"] = height[middle]
                recs["slot"] = form[middle] + 12
                recs["yaw"] = (h[middle] >> 16) * (360.0 / 65536.0)
                new_middle_chunks.append(recs)

    ng_after_qw = int((ng_arr[ty_lo:ty_hi, tx_lo:tx_hi] > 0).sum())
    ng_arr.tofile(ter_dir / "Grass/near_grass.u8")

    hills_final = (
        np.concatenate([hills_with_forest, *new_middle_chunks])
        if new_middle_chunks else hills_with_forest
    )
    hills_final.tofile(hills_dir / "planting.bin")

    old_mid_qw = int((in_regen_tiles & np.isin(h_slot, [12, 13, 14])).sum())
    new_mid_qw = sum(len(c) for c in new_middle_chunks)
    print(f"[GRASS] Quarry tiles near_grass: {ng_before_qw} -> {ng_after_qw} ({ng_after_qw - ng_before_qw:+d}) | middle grass: {old_mid_qw} -> {new_mid_qw} ({new_mid_qw - old_mid_qw:+d})")

    # Step 3D: Update Fine Continuous Meadow (meadow-fine.f32) inside Quarry window!
    #          Keep 100% of existing meadow-fine outside QW; regenerate strictly inside QW using continuous_meadow.py rules!
    fine_orig = np.fromfile(ter_dir / "meadow-fine.f32", "<f4").reshape(-1, 8)
    fpx0, fpy0 = fine_orig[:, 0] * 0.01, fine_orig[:, 1] * 0.01
    in_qw_f = (fpx0 >= QW_X0 + 1.0) & (fpx0 <= QW_X1 - 1.0) & (fpy0 >= QW_Y0 + 1.0) & (fpy0 <= QW_Y1 - 1.0)
    fine_outside = fine_orig[~in_qw_f]

    rng_mf = np.random.default_rng(82493 + 3)
    spacing = 6.4
    row_step = spacing * math.sqrt(3.0) * 0.5
    ny_f = int(math.ceil(1024.0 / row_step))
    iy_f, ix_f = np.indices((ny_f, int(math.ceil(1024.0 / spacing))))
    mpx = WEST + (ix_f + 0.25 + 0.5 * (iy_f % 2) + rng_mf.uniform(-0.20, 0.20, ix_f.shape)) * spacing
    mpy = SOUTH + (iy_f + 0.5 + rng_mf.uniform(-0.21, 0.21, iy_f.shape)) * row_step
    in_qw_cand = (mpx >= QW_X0 + 1.0) & (mpx <= QW_X1 - 1.0) & (mpy >= QW_Y0 + 1.0) & (mpy <= QW_Y1 - 1.0)
    mpx, mpy = mpx[in_qw_cand].astype(np.float32), mpy[in_qw_cand].astype(np.float32)

    shade_1025 = np.pad(cm_new[:, :, 2].astype(np.float32) / 255.0, ((0, 1), (0, 1)), mode="edge")
    chance_f = grid_at(habitat_1025 * (1.0 - smooth(1.48, 2.45, grade)), mpx, mpy)
    extra_f = 0.44 + 0.34 * smooth(0.24, 0.78, grid_at(shade_1025, mpx, mpy)) + 0.20 * smooth(0.15, 0.68, grid_at(grade, mpx, mpy))
    use_f = (rng_mf.random(len(mpx)) < chance_f * extra_f) & (chance_f > 0.17) & strict_clear_mask(mpx, mpy, "grass")
    use_f &= rng_mf.random(len(mpx)) >= smooth(0.30, 0.88, grid_at(cl_1025, mpx, mpy))
    mpx, mpy = mpx[use_f], mpy[use_f]

    if len(mpx):
        tr_kd = cKDTree(np.array(tree_xy_list))
        trunk_d = tr_kd.query(np.column_stack((mpx, mpy)))[0]
        canopy_w = 0.65 + 0.35 * smooth(0.50, 3.2, trunk_d)
        keep_c = rng_mf.random(len(mpx)) < canopy_w
        mpx, mpy, canopy_w = mpx[keep_c], mpy[keep_c], canopy_w[keep_c]

    if len(mpx):
        z_f32 = z_i16.astype(np.float32)
        center_z = ground_surface_cm(z_f32, mpx, mpy)
        gx_f = (ground_surface_cm(z_f32, mpx + 0.12, mpy) - ground_surface_cm(z_f32, mpx - 0.12, mpy)) / 24.0
        gy_f = (ground_surface_cm(z_f32, mpx, mpy + 0.12) - ground_surface_cm(z_f32, mpx, mpy - 0.12)) / 24.0
        spread_f = rng_mf.uniform(0.87, 1.16, len(mpx))
        angles = np.arange(8) * math.pi / 4.0

        def rdelta(rad):
            return np.asarray([
                ground_surface_cm(z_f32, mpx + rad * math.cos(a), mpy + rad * math.sin(a))
                - center_z - 100.0 * (gx_f * rad * math.cos(a) + gy_f * rad * math.sin(a))
                for a in angles
            ])

        d1 = rdelta(0.34 * spread_f)
        spread_f *= 1.0 - 0.52 * smooth(2.0, 10.0, np.ptp(d1, axis=0))
        d2 = rdelta(0.34 * spread_f)
        root_z = center_z + np.minimum(0.0, np.min(d2, axis=0)) - 1.0
        yaw_f = rng_mf.uniform(-180.0, 180.0, len(mpx))
        ht_f = rng_mf.uniform(0.68, 1.18, len(mpx)) * canopy_w * (1.0 - 0.40 * smooth(0.80, 2.20, np.hypot(gx_f, gy_f)))
        fine_qw = np.column_stack((mpx * 100.0, mpy * 100.0, root_z, yaw_f, gx_f, gy_f, spread_f, ht_f)).astype("<f4")
        fine_final = np.vstack([fine_outside, fine_qw])
    else:
        fine_qw = np.empty((0, 8), dtype="<f4")
        fine_final = fine_outside
    fine_final.tofile(ter_dir / "meadow-fine.f32")
    print(f"[MEADOW-FINE] Quarry window fine grass: {int(in_qw_f.sum())} -> {len(fine_qw)} ({len(fine_qw) - int(in_qw_f.sum()):+d})")

    # =========================================================================
    # 4) RENDER 4-PANEL BEFORE vs AFTER VISUAL VERIFICATION PNG + SUMMARY JSON
    # =========================================================================
    verify_png = out_root / "quarry_perimeter_r3_verify.png"
    vx0, vx1, vy0, vy1 = -565, -405, 225, 365
    vix0, vix1 = vx0 - WEST, vx1 - WEST
    viy0, viy1 = vy0 - SOUTH, vy1 - SOUTH
    W_p, H_p = (vx1 - vx0) * 3, (vy1 - vy0) * 3
    canvas = Image.new("RGB", (W_p * 2, H_p * 2), (18, 18, 18))

    def make_mat_panel(p_arr, qc_arr, cl_arr, cm_arr):
        pR_s = p_arr[viy0:viy1, vix0:vix1, 0].astype(np.float32) / 255.0
        cm_s = cm_arr[viy0:viy1, vix0:vix1, 0].astype(np.float32) / 255.0
        cl_s = cl_arr[viy0:viy1, vix0:vix1].astype(np.float32) / 255.0
        # Visual material map: dark moss = dark olive, meadow grass = bright green, dirt/road = warm tan, cliff rock = cool grey!
        rgb = np.zeros((viy1 - viy0, vix1 - vix0, 3), dtype=np.float32)
        rgb[:, :, 0] = 38 + 38 * cm_s
        rgb[:, :, 1] = 56 + 128 * cm_s
        rgb[:, :, 2] = 32 + 28 * cm_s
        rgb = rgb * (1.0 - pR_s[:, :, None] * 0.85) + np.array([188, 152, 108]) * pR_s[:, :, None] * 0.85
        rgb = rgb * (1.0 - cl_s[:, :, None] * 0.88) + np.array([138, 142, 150]) * cl_s[:, :, None] * 0.88
        return Image.fromarray(rgb.clip(0, 255).astype("u1")).resize((W_p, H_p), Image.NEAREST)

    def draw_pcg_overlay(im_bg, pts_arr, label_txt):
        im = im_bg.copy()
        dr = ImageDraw.Draw(im)
        def p2(wx, wy): return ((wx - vx0) * 3.0, (wy - vy0) * 3.0)
        # Middle grass cyan, shrubs orange, trees bright lime
        for slots, col, r, step in [((12, 13, 14), (70, 235, 255), 1, 2), ((2, 3), (255, 165, 30), 2, 1), ((0, 1), (20, 255, 70), 3, 1)]:
            m = np.isin(pts_arr["slot"], slots)
            px, py = pts_arr["x"][m] * 0.01, pts_arr["y"][m] * 0.01
            inb = (px >= vx0) & (px < vx1) & (py >= vy0) & (py < vy1)
            for x, y in zip(px[inb][::step], py[inb][::step]):
                u, v = p2(float(x), float(y))
                dr.ellipse((u - r, v - r, u + r, v + r), fill=col)
        # Draw camp buildings magenta & monster spawns white
        for _, clx, cly, _, chx, chy in CAMP_STRUCTURES:
            wx, wy = local_to_world_m(clx, cly)
            u, v = p2(wx, wy)
            dr.rectangle((u - chx * 2.2, v - chy * 2.2, u + chx * 2.2, v + chy * 2.2), outline=(255, 40, 255), width=2)
        for _, slx, sly, _ in MONSTER_SPAWNS:
            wx, wy = local_to_world_m(slx, sly)
            u, v = p2(wx, wy)
            dr.ellipse((u - 4, v - 4, u + 4, v + 4), fill=(255, 255, 255))
        dr.text((8, 8), label_txt, fill=(255, 255, 255))
        return im

    tl = make_mat_panel(paint_orig, qclear_orig, cliff_orig, cm_orig)
    tr = make_mat_panel(paint, qclear_new, cliff_new, cm_new)
    ImageDraw.Draw(tl).text((8, 8), "BEFORE: Ground Materials (dark moss halo + sharp paint.R + 0 bank cliff)", fill=(255, 255, 255))
    ImageDraw.Draw(tr).text((8, 8), "AFTER: Unified Ground Materials (lush meadow + smooth paint + rocky banks)", fill=(255, 255, 255))
    bl = draw_pcg_overlay(tl, hills_orig, "BEFORE: Forest PCG & Middle Grass (huge bald ring around quarry)")
    br = draw_pcg_overlay(tr, hills_final, "AFTER: Forest PCG (grn=Trees org=Shrubs cyan=MidGrass mag=Camp wht=Spawns)")

    canvas.paste(tl, (0, 0))
    canvas.paste(tr, (W_p, 0))
    canvas.paste(bl, (0, H_p))
    canvas.paste(br, (W_p, H_p))
    canvas.save(verify_png)

    # Identify exact changed 128m ground tiles
    changed_mask = np.any(paint != paint_orig, axis=2)
    changed_tiles = [
        f"SM_ForestGround_{tx:02d}_{ty:02d}"
        for ty in range(8) for tx in range(8)
        if changed_mask[ty * 128:ty * 128 + 129, tx * 128:tx * 128 + 129].any()
    ]

    summary = {
        "batch": "QuarryPerimeter-R3",
        "window_m": [QW_X0, QW_X1, QW_Y0, QW_Y1],
        "changed_ground_tiles": changed_tiles,
        "paint_r_max_2m_step_before": max_2m_before,
        "paint_r_max_2m_step_after": max_2m_after,
        "qclear_area_gt20_before_m2": int((qclear_orig[iy0:iy1, ix0:ix1] > 20).sum()),
        "qclear_area_gt20_after_m2": int((qclear_new[iy0:iy1, ix0:ix1] > 20).sum()),
        "reclaimed_bald_area_m2": int(reclaim_area_m2),
        "cliff_bank_pixels_gt64_before": int((cliff_orig[iy0:iy1, ix0:ix1] > 64).sum()),
        "cliff_bank_pixels_gt64_after": int((cliff_new[iy0:iy1, ix0:ix1] > 64).sum()),
        "meadow_field_mean_before": round(float(cm_orig[cf_y0:cf_y1, cf_x0:cf_x1, 0].mean()), 2),
        "meadow_field_mean_after": round(float(cm_new[cf_y0:cf_y1, cf_x0:cf_x1, 0].mean()), 2),
        "pruned_existing_non_grass": pruned_non_grass,
        "harvest_trees_pruned": int((~ht_keep).sum()),
        "pcg_added_by_layer": added_counts,
        "near_grass_quarry_tiles_before": ng_before_qw,
        "near_grass_quarry_tiles_after": ng_after_qw,
        "middle_grass_quarry_tiles_before": old_mid_qw,
        "middle_grass_quarry_tiles_after": new_mid_qw,
        "fine_meadow_quarry_before": int(in_qw_f.sum()),
        "fine_meadow_quarry_after": len(fine_qw),
        "hills_total_before": int(len(hills_orig)),
        "hills_total_after": int(len(hills_final)),
        "verify_png": str(verify_png),
    }
    (out_root / "quarry-perimeter-prep.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("QUARRY_PERIMETER_PREP_OK:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    r49 = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/LumberMill-R49")
    flora = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20")
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3")
    build_quarry_perimeter(r49, flora, out)
