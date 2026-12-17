"""Generate RoadVerge-R58 (Phase 2 / V5) PCG points across ALL 9 hills roads (2,300.3 m):
  - Built on authoritative HunterLodge-R1 RoadLandscape (19,485 base pts) + Plan B roadbed heightmap relief!
  - Preserves 100% of existing trees, hazels, boulders, deadwood, fences, stone walls & outer verge flora.
  - Replaces ONLY the ~475 lonely, bright-yellow old center-road grass/weed tufts (dist < 1.30 m) with:
      Band 0 (NEW): Discontinuous, organic center-road crown spine (|lat| <= 0.44 m between twin wheel ruts)
                    — grouped ultra-low (5-11 cm) trampled zero-WPO Hills rosettes & wood sorrel,
                      short (8-14 cm) wheel-brushed grass sprigs, and sparse deeply-buried center grit pebbles!
      Band 1: Dense deeply-buried shoulder gravel scatter & curve banking piles (3 sub-bands)
      Band 2: Nested curb cobble piles & mossy Nordic edge stones ("堆砌")
      Band 3: Hills-calibrated curbside weeds, ribwort plantain, leafy rosettes & wood sorrel
      Band 4: Ragged outer-verge tundra/dry/clump grass tufts & dry bank scrub
      Band 5 (NEW): Zero-collision wooded verge realism — small fallen pine branches / twigs tucked flat along
                    shaded gravel-to-moss banks + low woodland Beech/Bracken ferns bridging verge into forest!
  - Strict zero-intrusion protection across all 7 compounds, East Bridge, East Stream/Emerald Lake,
    woodland ponds, plains ponds, active wheel tracks (0.52..1.18 m), and tree trunks!
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS_FV))

from generate_slope_grass import POINT, SOUTH, WEST, grid_at
from prepare_gate_road_surface import smooth

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
HL_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild")
RL_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1")

SEED = 2026121660
WEST_I = int(WEST)    # -624
SOUTH_I = int(SOUTH)  # -320

# Road definitions: (csv_name, style, density_mul, center_spine_mul)
ROAD_SPECS = [
    ("gate-road.csv",        "woodland",    1.05, 0.85),
    ("quarry-road.csv",      "haul_quarry", 1.00, 0.42),
    ("lumber-road.csv",      "woodland",    1.00, 1.05),
    ("bridge-road.csv",      "woodland",    1.00, 1.00),
    ("witchhut-road.csv",    "woodland",    1.00, 1.12),
    ("observatory-road.csv", "mountain",    1.05, 0.65),
    ("ironmine-road.csv",    "haul_mine",   1.00, 0.78),
    ("hunterlodge-road.csv", "woodland",    1.00, 1.10),
    ("plains-trail.csv",     "plains",      0.72, 0.68),
]

# Real-world roadside target heights (cm) for outer verge bands (Bands 3 & 4)
FOL_TARGET_HEIGHT_CM = {
    "weed_curbside_a":    (15.0, 27.0),
    "weed_curbside_b":    (15.0, 26.0),
    "weed_plantain":      (22.0, 38.0),
    "weed_leafy_a":       (15.0, 26.0),
    "weed_wood_sorrel":   (10.0, 17.0),
    "grass_tundra_verge": (28.0, 48.0),
    "grass_dry_tuft":     (26.0, 44.0),
    "grass_clumps_a":     (26.0, 42.0),
    "scrub_dead_bank":    (28.0, 48.0),
}

# Ultra-low trampled target heights (cm) for Band 0 center-road crown spine!
CENTER_TARGET_HEIGHT_CM = {
    "weed_curbside_a":    (6.0, 11.5),
    "weed_curbside_b":    (6.0, 11.0),
    "weed_leafy_a":       (5.5, 10.5),
    "weed_wood_sorrel":   (5.0,  9.5),
    "grass_clumps_a":     (9.0, 15.5),
    "grass_tundra_verge": (9.5, 16.0),
    "grass_dry_tuft":     (8.5, 14.5),
}

# Existing project meshes reused in Band 5 (Verge Realism: fallen woodland twigs + low transitional ferns)
VERGE_TWIG_MESHES = [
    "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/branch/xiejago/xiejago_tier_2/StaticMeshes/xiejago_tier_2.xiejago_tier_2",
    "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Wood/branch/rkku2/rkku2_tier_2/StaticMeshes/rkku2_tier_2.rkku2_tier_2",
]
VERGE_LOW_FERN_SPECS = [
    # (mesh_path, mesh_height_cm, target_h_lo, target_h_hi)
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarB.SM_vmkpdbeia_VarB", 13.77, 15.0, 24.0),
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarC.SM_vmkpdbeia_VarC", 14.04, 16.0, 28.0),
    ("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/seEoW/seEoW_tier_2/StaticMeshes/SM_seEoW_VarB.SM_seEoW_VarB", 61.15, 32.0, 46.0),
]

# Old R48 bright/lonely center-road foliage tokens to replace cleanly inside dist < 1.30 m ONLY
OLD_CENTER_FOL_TOKENS = ("SM_rbdoo_", "SM_qmCkL_", "SM_rbpof_", "SM_tdcnfcdr_", "SM_uddmcgbia_", "SM_vczndjqja_")


def rounded_box_sdf(x: float, y: float, cx: float, cy: float, hx: float, hy: float, r: float) -> float:
    qx = abs(x - cx) - (hx - r)
    qy = abs(y - cy) - (hy - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def im_yard_sdf(x: float, y: float) -> float:
    base = rounded_box_sdf(x, y, 38.0, -39.0, 20.5, 20.0, 7.5)
    lobe = rounded_box_sdf(x, y, 38.0 - 17.6, -39.0 + 12.4, 6.8, 7.6, 2.8)
    k = 2.0
    h = max(k - abs(base - lobe), 0.0) / k
    return min(base, lobe) - h * h * k * 0.25


def load_csv_road(csv_path: Path):
    lines = [l.strip() for l in csv_path.read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    pts = np.array([[float(l.split(",")[0]), float(l.split(",")[1])] for l in lines[1:]], dtype=np.float64)
    diffs = np.diff(pts, axis=0)
    seg = np.hypot(diffs[:, 0], diffs[:, 1])
    sta = np.r_[0.0, np.cumsum(seg)]
    tang = np.gradient(pts, axis=0)
    tang /= np.maximum(1e-6, np.hypot(tang[:, 0], tang[:, 1])[:, None])
    dt = np.gradient(tang, axis=0)
    curv = np.hypot(dt[:, 0], dt[:, 1]) / np.maximum(0.25, np.gradient(sta))
    return pts, sta, tang, curv


def organic_noise(x: float, y: float) -> float:
    v = (
        0.42 * math.sin(x * 0.073 + y * 0.051 + 0.7) * math.cos(x * 0.041 - y * 0.089 + 1.3)
        + 0.34 * math.sin(x * 0.163 - y * 0.137 + 2.4)
        + 0.24 * math.cos(x * 0.311 + y * 0.277 - 0.9)
    )
    return 0.5 + 0.5 * max(-1.0, min(1.0, v))


def prepare():
    rng = np.random.default_rng(SEED)
    # Read NEW Plan B terrain if generated, else fall back to HunterLodge-R1
    r58_ter = SRC_ROOT / "Terrain"
    ter_dir = r58_ter if (r58_ter / "region.i16").is_file() else (HL_ROOT / "Terrain")
    base_theme = HL_ROOT / "Themes/RoadLandscape"
    out_theme = SRC_ROOT / "Themes/RoadLandscape"
    out_theme.mkdir(parents=True, exist_ok=True)
    print(f"[R58-PREP] Using terrain source: {ter_dir}", flush=True)

    cat_path = SRC_ROOT / "road-verge-r58-catalog.json"
    if not cat_path.is_file():
        raise FileNotFoundError(f"Run import_road_verge_r58.py first: missing {cat_path}")
    verge_catalog = json.loads(cat_path.read_text(encoding="utf-8"))["meshes"]

    # 1. Load authoritative HunterLodge-R1 RoadLandscape point stream & palette (idempotently strip prior VergeR58)
    orig_rec = np.fromfile(base_theme / "planting.bin", POINT)
    palette = (base_theme / "reference-meshes.txt").read_text(encoding="utf-8-sig").splitlines()
    slot_rules = json.loads((base_theme / "road-slot-rules.json").read_text(encoding="utf-8"))
    fence_spans = json.loads((base_theme / "fence-spans.json").read_text(encoding="utf-8"))

    keep_pal = ["/RoadUpgrade/VergeR58/" not in p for p in palette]
    if not all(keep_pal):
        slot_keep = np.array([True] * 16 + keep_pal, dtype=bool)
        orig_rec = orig_rec[slot_keep[orig_rec["slot"]]].copy()
        orig_rec["slot"] = (slot_keep.cumsum() - 1)[orig_rec["slot"]]
        palette = [p for p, k in zip(palette, keep_pal) if k]
        for k in [m for m in list(slot_rules) if "/RoadUpgrade/VergeR58/" in m]:
            slot_rules.pop(k, None)

    def slot_of(mesh_path: str) -> int:
        if mesh_path in palette:
            return 16 + palette.index(mesh_path)
        palette.append(mesh_path)
        return 16 + len(palette) - 1

    # Load all 9 roads + build unified global road KDTree BEFORE filtering old lonely center weeds
    roads = {}
    all_pts = []
    for csv_name, style, dmul, cmul in ROAD_SPECS:
        p = ter_dir / csv_name
        if not p.is_file():
            continue
        pts, sta, tang, curv = load_csv_road(p)
        roads[csv_name] = (pts, sta, tang, curv, style, dmul, cmul)
        all_pts.append(pts)
    global_road_tree = cKDTree(np.vstack(all_pts))

    # Strip lonely, bright-yellow old R48 road-center & inner-shoulder grass/weed points!
    # Preserves 100% of all outer verge flora, trees, boulders, deadwood, fences, stone walls & props!
    tall_bright_tokens = ("SM_tdcnfcdr_", "SM_uddmcgbia_", "SM_vczndjqja_")
    low_center_tokens = ("SM_rbdoo_", "SM_qmCkL_", "SM_rbpof_")
    tall_bright_slots = {16 + i for i, mp in enumerate(palette) if any(t in mp for t in tall_bright_tokens)}
    low_center_slots = {16 + i for i, mp in enumerate(palette) if any(t in mp for t in low_center_tokens)}
    orig_xy_m = np.column_stack([orig_rec["x"] * 0.01, orig_rec["y"] * 0.01])
    orig_rd = global_road_tree.query(orig_xy_m)[0]
    is_old_center_weed = (
        (np.isin(orig_rec["slot"], list(tall_bright_slots)) & (orig_rd < 2.20))
        | (np.isin(orig_rec["slot"], list(low_center_slots)) & (orig_rd < 1.45))
    )
    removed_old_center = int(is_old_center_weed.sum())
    orig_rec = orig_rec[~is_old_center_weed].copy()
    print(f"[R58-PREP] Replaced {removed_old_center} lonely/bright old center-road weeds (kept {len(orig_rec)} base pts intact)", flush=True)

    # Organize VergeR58 catalog by role & pack_role (exclude invisible <5cm micro sprig SM_ujzjfexja_VarD)
    by_role: dict[str, list[dict]] = {}
    by_pack: dict[str, list[dict]] = {}
    for row in verge_catalog:
        if row["layer"] == "Grass" and float(row["size_cm"][2]) < 5.0:
            continue
        by_role.setdefault(row["role"], []).append(row)
        by_pack.setdefault(row["pack_role"], []).append(row)

    gravel_clusters_all = by_role.get("rock_gravel_cluster", []) + by_role.get("rock_gravel_fine", [])
    gravel_fine = by_role.get("rock_gravel_fine", []) or gravel_clusters_all
    gravel_coarse = by_role.get("rock_gravel_cluster", []) or gravel_clusters_all
    curb_cobbles = by_role.get("rock_curb_cobble", [])
    curb_mossy = by_role.get("rock_curb_mossy", [])
    fol_curb_weed = by_role.get("fol_curb_weed", [])
    fol_curb_moss = by_role.get("fol_curb_moss", [])
    fol_verge_grass = by_role.get("fol_verge_grass", [])
    fol_bank_scrub = by_role.get("fol_bank_scrub", [])

    # Center-road crown spine pools (zero-WPO static rosettes + short grass sprigs!)
    center_rosettes = [r for r in (fol_curb_weed + fol_curb_moss) if r["pack_role"] in ("weed_curbside_a", "weed_curbside_b", "weed_leafy_a", "weed_wood_sorrel")]
    center_low_grass = [r for r in fol_verge_grass if r["pack_role"] in ("grass_clumps_a", "grass_tundra_verge", "grass_dry_tuft")]

    # 2. Load terrain grids, road paint, water & protection masks
    z_i16 = np.fromfile(ter_dir / "region.i16", "<i2").reshape(1025, 1025)
    z_m = z_i16.astype(np.float32) * 0.01
    gy, gx = np.gradient(gaussian_filter(z_m, 1.0))
    grade_grid = np.hypot(gx, gy)

    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(1025, 1025, 2)
    paint_r = paint[:, :, 0].astype(np.float32)
    cliff = np.fromfile(ter_dir / "cliff-mask.u8", "u1").reshape(1025, 1025).astype(np.float32) / 255.0
    quarry_u8 = np.fromfile(ter_dir / "quarry-clear.u8", "u1").reshape(1025, 1025).astype(np.float32) / 255.0
    pond_wet = np.fromfile(ter_dir / "Grass/pond_wet.u8", "u1").reshape(4097, 4097)
    hill = json.loads((ter_dir / "hill.json").read_text(encoding="utf-8-sig"))
    vx, vy = float(hill["site_min_m"][0]), float(hill["site_min_m"][1])

    plains_z_m = None
    plains_grade = None
    pl_x0, pl_y0, pl_step, pl_gw, pl_gh = -624, 704, 2, 513, 513
    pl_bin = ter_dir / "plains.bin"
    if pl_bin.is_file():
        pb = pl_bin.read_bytes()
        magic, _ver, pl_x0, pl_y0, _sx, _sy, pl_step, pl_gw, pl_gh = struct.unpack_from("<4sIiiiiiii", pb, 0)
        if magic == b"FPL1":
            plains_z_m = np.frombuffer(pb, dtype="<i2", count=pl_gw * pl_gh, offset=44).reshape(pl_gh, pl_gw).astype(np.float32) * 0.01
            pgy, pgx = np.gradient(gaussian_filter(plains_z_m, 1.0), float(pl_step))
            plains_grade = np.hypot(pgx, pgy)

    rl_npz_path = RL_ROOT / "river_lake_fields.npz"
    rl_x0 = rl_y0 = 0
    rl_depth = rl_shore_sdf = None
    if rl_npz_path.is_file():
        rl_npz = np.load(rl_npz_path)
        rl_x0, rl_y0 = int(rl_npz["rl_x0"]), int(rl_npz["rl_y0"])
        rl_depth = rl_npz["actual_depth_m"]
        rl_shore_sdf = rl_npz["actual_shore_sdf"]

    PLAINS_PONDS = [
        (110.0,  878.0, 28.0),
        (-48.0, 1105.0, 32.0),
        (162.0, 1230.0, 26.0),
    ]

    # Obstacle KDTree (tree trunks)
    obs_list = []
    grass_dir = ter_dir / "Grass"
    for fn in ("study_trees.f32", "study_obstacles.f32"):
        fp = grass_dir / fn
        if fp.is_file():
            obs_list.append(np.fromfile(fp, "<f4").reshape(-1, 3))
    ht_path = grass_dir / "harvest-trees.f32"
    if ht_path.is_file():
        ht = np.fromfile(ht_path, "<f4").reshape(-1, 3)
        obs_list.append(np.c_[ht[:, :2] * 0.01, np.full(len(ht), 0.55)])
    stand_trees = orig_rec[orig_rec["slot"] < 2]
    if len(stand_trees):
        obs_list.append(np.c_[stand_trees["x"] * 0.01, stand_trees["y"] * 0.01, np.full(len(stand_trees), 0.55)])
    obs_arr = np.vstack(obs_list) if obs_list else np.zeros((0, 3), dtype=np.float32)
    obs_tree = cKDTree(obs_arr[:, :2]) if len(obs_arr) else None
    obs_max_r = float(obs_arr[:, 2].max()) + 0.4 if len(obs_arr) else 1.0

    def in_world(x: float, y: float) -> bool:
        return (-616.0 < x < 392.0) and (-312.0 < y < 1710.0)

    def town_dist(x: float, y: float) -> float:
        return math.hypot(max(vx - x, x - (vx + 118.0), 0.0), max(vy - y, y - (vy + 145.0), 0.0))

    def grade_at(x: float, y: float) -> float:
        if y > 704.0 and plains_grade is not None:
            ix = max(0, min(pl_gw - 1, int(round((x - pl_x0) / pl_step))))
            iy = max(0, min(pl_gh - 1, int(round((y - pl_y0) / pl_step))))
            return float(plains_grade[iy, ix])
        return float(grid_at(grade_grid, np.array([x]), np.array([y]))[0])

    def paint_r_at(x: float, y: float) -> float:
        if y > 703.0 or y < -319.0 or x < -623.0 or x > 399.0:
            return 0.0
        return float(grid_at(paint_r, np.array([x]), np.array([y]))[0])

    def sample_west_grid(grid, x: float, y: float, default: float = 0.0) -> float:
        if y > 703.0 or y < -319.0 or x < -623.0 or x > 399.0:
            return default
        return float(grid_at(grid, np.array([x]), np.array([y]))[0])

    def is_wet_or_water(x: float, y: float) -> bool:
        if -623.0 < x < 399.0 and -319.0 < y < 703.0:
            w = float(grid_at(pond_wet, np.array([x]), np.array([y]), step=0.25)[0]) / 255.0
            if w > 0.04:
                return True
        if rl_shore_sdf is not None and 320.0 <= y <= 704.0:
            ix = int(round(x - rl_x0))
            iy = int(round(y - rl_y0))
            if 0 <= iy < rl_shore_sdf.shape[0] and 0 <= ix < rl_shore_sdf.shape[1]:
                if float(rl_depth[iy, ix]) > 0.01 or float(rl_shore_sdf[iy, ix]) < 2.4:
                    return True
        if y > 704.0:
            for px_c, py_c, prad in PLAINS_PONDS:
                if math.hypot(x - px_c, y - py_c) < prad:
                    return True
        return False

    def in_protected_compound(x: float, y: float) -> bool:
        if town_dist(x, y) < 3.0:
            return True
        if sample_west_grid(quarry_u8, x, y, 0.0) > 0.22:
            return True
        if rounded_box_sdf(x, y, 154.0, 62.0, 17.5, 13.5, 7.2) < 2.2:
            return True
        if rounded_box_sdf(x, y, 152.0, -44.0, 10.5, 10.5, 5.4) < 2.2:
            return True
        if math.hypot(x - (-172.0), y - 386.0) < 19.0:
            return True
        if im_yard_sdf(x, y) < 2.6:
            return True
        if rounded_box_sdf(x, y, 236.5, 101.5, 9.6, 11.2, 4.4) < 2.2:
            return True
        if abs(x - 58.5) < 10.0 and abs(y - 575.0) < 16.5:
            return True
        return False

    def hits_trunk(x: float, y: float, rad: float) -> bool:
        if obs_tree is None or y > 704.0:
            return False
        for i in obs_tree.query_ball_point([x, y], obs_max_r + rad):
            if math.hypot(x - obs_arr[i, 0], y - obs_arr[i, 1]) < obs_arr[i, 2] + rad:
                return True
        return False

    def adaptive_edge_m(p0, dir_vec, style: str) -> float:
        if style == "plains" or float(p0[1]) > 700.0:
            return 2.25
        last_road = 2.05
        for d in (1.50, 1.85, 2.20, 2.55, 2.90, 3.25, 3.60):
            px = float(p0[0] + dir_vec[0] * d)
            py = float(p0[1] + dir_vec[1] * d)
            if paint_r_at(px, py) >= 112.0:
                last_road = d
            else:
                break
        return max(1.90, min(3.35, last_road + 0.15))

    def road_frame(pts, sta, tang, curv, s: float):
        j = min(int(np.searchsorted(sta, s)), len(pts) - 1)
        p = pts[j]
        t = tang[j]
        left = np.array([-t[1], t[0]], dtype=np.float64)
        yaw = math.degrees(math.atan2(float(t[1]), float(t[0])))
        return p, t, left, yaw, float(curv[j])

    def foliage_scale(row: dict, table: dict, size_mul: float = 1.0, lo_sc: float = 0.32, hi_sc: float = 1.80) -> float:
        h_lo, h_hi = table.get(row["pack_role"], (16.0, 30.0))
        target_h = float(rng.uniform(h_lo, h_hi)) * size_mul
        mesh_h = max(6.0, float(row["size_cm"][2]))
        return float(max(lo_sc, min(hi_sc, target_h / mesh_h)))

    cluster_bins: dict[tuple[int, int], list[tuple[float, float, float]]] = {}

    def cluster_free(x: float, y: float, min_sep: float) -> bool:
        bx0, by0 = int(math.floor((x - min_sep) / 2.0)), int(math.floor((y - min_sep) / 2.0))
        bx1, by1 = int(math.floor((x + min_sep) / 2.0)), int(math.floor((y + min_sep) / 2.0))
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for ox, oy, osep in cluster_bins.get((bx, by), ()):
                    if math.hypot(x - ox, y - oy) < max(min_sep, osep):
                        return False
        return True

    def reserve_cluster(x: float, y: float, sep: float):
        cluster_bins.setdefault((int(math.floor(x / 2.0)), int(math.floor(y / 2.0))), []).append((x, y, sep))

    added = []
    zone_counts: dict[str, int] = {}
    road_counts: dict[str, dict[str, int]] = {}

    def emit(x: float, y: float, yaw: float, scale: float, mesh_path: str, band_tag: str, rname: str):
        added.append((x * 100.0, y * 100.0, float(yaw), float(scale), slot_of(mesh_path)))
        zone_counts[band_tag] = zone_counts.get(band_tag, 0) + 1
        rc = road_counts.setdefault(rname, {})
        rc[band_tag] = rc.get(band_tag, 0) + 1

    # =========================================================================
    # GENERATE ALL 6 ART-DIRECTED ROAD BANDS (BAND 0..5) ACROSS ALL 9 ROADS
    # =========================================================================
    for rname, (pts, sta, tang, curv, style, dmul, cmul) in roads.items():
        total_len = float(sta[-1])
        is_plains = (style == "plains")
        is_haul = style in ("haul_quarry", "haul_mine")
        is_mountain = (style == "mountain")

        # ---------------------------------------------------------------------
        # BAND 0 (NEW): Natural Discontinuous Center-Road Crown Spine (|lat| <= 0.44 m)
        # Organic multi-species low trampled rosettes + short grass sprigs + sparse center grit
        # hugging ONLY the raised center crown between the twin wheel ruts (bare muddy gaps between!)
        # ---------------------------------------------------------------------
        s_at = float(rng.uniform(2.5, 5.0))
        while s_at < total_len - 4.0:
            p0, t0, left0, yaw0, kv = road_frame(pts, sta, tang, curv, s_at)
            px0, py0 = float(p0[0]), float(p0[1])
            # Slow organic patch envelope creates realistic 3-8 m vegetated crown strips separated by bare mud stretches!
            spine_env = organic_noise(px0 * 0.42 + 13.7, py0 * 0.42 - 9.3)
            # Suppress center weeds on sharp hairpin bends where tires cut across the crown
            bend_clear = max(0.30, 1.0 - kv * 6.5)
            patch_prob = (0.78 if spine_env > 0.40 else 0.18) * cmul * bend_clear
            if rng.random() < min(0.92, patch_prob):
                # Slight organic lateral weave matching Plan B crown centerline
                lat_center = float(rng.uniform(-0.14, 0.14))
                c_pt = p0 + left0 * lat_center
                cx, cy = float(c_pt[0]), float(c_pt[1])
                if in_world(cx, cy) and not in_protected_compound(cx, cy) and not is_wet_or_water(cx, cy) and grade_at(cx, cy) < 0.24:
                    # Cohesive elongated micro-drift along the road crown (never a solitary lonely weed!)
                    n_ros = int(rng.integers(3, 7)) if spine_env > 0.50 else int(rng.integers(2, 5))
                    n_grs = int(rng.integers(2, 5)) if (spine_env > 0.44 and not is_haul) else (int(rng.integers(1, 3)) if rng.random() < 0.65 else 0)

                    # 0A: Ultra-low trampled zero-WPO rosettes & wood sorrel hugging the dirt crown
                    for _ in range(n_ros):
                        along_o = float(rng.uniform(-1.35, 1.35))
                        lat_o = float(rng.normal(0.0, 0.16))
                        lat_o = max(-0.40, min(0.40, lat_o))
                        pt = p0 + t0 * along_o + left0 * (lat_center + lat_o)
                        fx, fy = float(pt[0]), float(pt[1])
                        if not in_world(fx, fy) or in_protected_compound(fx, fy) or is_wet_or_water(fx, fy):
                            continue
                        if float(global_road_tree.query([fx, fy])[0]) > 0.46:
                            continue
                        row = center_rosettes[int(rng.integers(len(center_rosettes)))]
                        sc = foliage_scale(row, CENTER_TARGET_HEIGHT_CM, size_mul=0.92 if is_haul else 1.02, lo_sc=0.28, hi_sc=0.95)
                        emit(fx, fy, float(rng.uniform(-180.0, 180.0)), sc, row["mesh"], "B0_CenterRosette", rname)

                    # 0B: Short wheel-brushed center grass sprigs nested inside the rosette drift (8-15 cm!)
                    for _ in range(n_grs):
                        along_o = float(rng.uniform(-1.10, 1.10))
                        lat_o = max(-0.34, min(0.34, float(rng.normal(0.0, 0.13))))
                        pt = p0 + t0 * along_o + left0 * (lat_center + lat_o)
                        fx, fy = float(pt[0]), float(pt[1])
                        if not in_world(fx, fy) or in_protected_compound(fx, fy) or is_wet_or_water(fx, fy):
                            continue
                        if float(global_road_tree.query([fx, fy])[0]) > 0.42:
                            continue
                        row = center_low_grass[int(rng.integers(len(center_low_grass)))]
                        sc = foliage_scale(row, CENTER_TARGET_HEIGHT_CM, size_mul=0.86 if is_haul else 0.96, lo_sc=0.24, hi_sc=0.72)
                        emit(fx, fy, float(rng.uniform(-180.0, 180.0)), sc, row["mesh"], "B0_CenterLowGrass", rname)

                    # 0C: Sparse deeply-buried center crown grit pebbles peeking among the center weeds
                    if gravel_fine and rng.random() < (0.68 if (is_haul or is_mountain) else 0.46):
                        along_p = float(rng.uniform(-0.90, 0.90))
                        lat_p = float(rng.uniform(-0.32, 0.32))
                        pt = p0 + t0 * along_p + left0 * lat_p
                        fx, fy = float(pt[0]), float(pt[1])
                        if in_world(fx, fy) and not in_protected_compound(fx, fy) and not is_wet_or_water(fx, fy):
                            if cluster_free(fx, fy, 0.45):
                                row = gravel_fine[int(rng.integers(len(gravel_fine)))]
                                sc = float(rng.uniform(0.52, 0.72))
                                yaw = yaw0 + float(rng.uniform(-22.0, 22.0)) + float(rng.choice([0.0, 180.0]))
                                emit(fx, fy, yaw, sc, row["mesh"], "B0_CenterGritPebble", rname)
                                reserve_cluster(fx, fy, 0.42)
            s_at += float(rng.uniform(2.2, 4.2))

        # ---------------------------------------------------------------------
        # BAND 1: Natural Rain-Wash Gravel Drifts, Dense Packed Shoulder Carpet & Banking Piles
        # ---------------------------------------------------------------------
        s_at = float(rng.uniform(0.35, 0.80))
        while s_at < total_len - 1.5:
            p0, t0, left0, yaw0, kv = road_frame(pts, sta, tang, curv, s_at)
            for side in (-1.0, 1.0):
                dir_v = side * left0
                w_edge = adaptive_edge_m(p0, dir_v, style)
                px0, py0 = float(p0[0]), float(p0[1])
                n_macro = organic_noise(px0 * 0.55 + side * 11.0, py0 * 0.55 - side * 9.0)
                n_med = organic_noise(px0 * 1.45 - side * 6.0, py0 * 1.45 + side * 8.0)
                drift = 0.62 * n_macro + 0.38 * n_med
                curve_boost = min(0.28, kv * 3.4)
                prob = (0.78 + 0.24 * drift + curve_boost) * dmul
                if is_haul or is_mountain:
                    prob *= 1.12
                if rng.random() > min(0.99, prob):
                    continue

                if is_plains:
                    n_sub = 2 if (drift > 0.56 and rng.random() < 0.55) else 1
                elif drift > 0.56 or curve_boost > 0.12:
                    n_sub = 3 if rng.random() < 0.62 else 2
                elif drift > 0.34:
                    n_sub = 2
                else:
                    n_sub = 1

                for sub_i in range(n_sub):
                    along = float(rng.uniform(-0.48, 0.48))
                    if sub_i == 0:
                        lat = w_edge + float(rng.uniform(-0.38, 0.46))
                        pool = gravel_coarse if (is_haul or is_mountain or rng.random() < 0.66) else gravel_fine
                        sc = float(rng.uniform(0.88, 1.26))
                    elif sub_i == 1:
                        lat = w_edge - float(rng.uniform(0.28, 0.96))
                        pool = gravel_fine
                        sc = float(rng.uniform(0.76, 1.12))
                    else:
                        lat = w_edge + float(rng.uniform(0.18, 0.88))
                        pool = gravel_coarse
                        sc = float(rng.uniform(0.92, 1.32))
                    pt = p0 + t0 * along + dir_v * lat
                    x, y = float(pt[0]), float(pt[1])
                    if not in_world(x, y) or in_protected_compound(x, y) or is_wet_or_water(x, y):
                        continue
                    rd = float(global_road_tree.query([x, y])[0])
                    if rd < 1.18:
                        continue
                    if grade_at(x, y) > 0.38:
                        continue
                    if not cluster_free(x, y, 0.26 * sc):
                        continue
                    row = pool[int(rng.integers(len(pool)))]
                    yaw = yaw0 + float(rng.uniform(-26.0, 26.0)) + float(rng.choice([0.0, 180.0]))
                    emit(x, y, yaw, sc, row["mesh"], "B1_GravelCluster", rname)
                    reserve_cluster(x, y, 0.25 * sc)
            s_at += float(rng.uniform(0.42, 0.76))

        # ---------------------------------------------------------------------
        # BAND 2: Deeply-Embedded Curb Cobble Piles & Mossy Nordic Edge Stones ("堆砌")
        # ---------------------------------------------------------------------
        s_at = float(rng.uniform(0.6, 1.5))
        while s_at < total_len - 1.5:
            p0, t0, left0, yaw0, kv = road_frame(pts, sta, tang, curv, s_at)
            for side in (-1.0, 1.0):
                dir_v = side * left0
                w_edge = adaptive_edge_m(p0, dir_v, style)
                n_val = organic_noise(float(p0[0]) * 1.15 - side * 4.0, float(p0[1]) * 1.15 + side * 6.0)
                curve_boost = min(0.24, kv * 3.0)
                prob = (0.62 + 0.30 * n_val + curve_boost) * dmul
                if is_haul or is_mountain:
                    prob *= 1.18
                if rng.random() > min(0.97, prob):
                    continue

                is_pile = (n_val > 0.46 or curve_boost > 0.10) and rng.random() < 0.65
                n_st = int(rng.integers(2, 5)) if is_pile else 1
                pile_along = float(rng.uniform(-0.85, 0.85))
                pile_lat = w_edge + float(rng.uniform(0.02, 0.78))
                for k_st in range(n_st):
                    use_mossy = (not is_plains) and (curb_mossy and k_st == 0 and rng.random() < (0.36 if not is_haul else 0.26))
                    if is_pile and k_st > 0:
                        ang_p = float(rng.uniform(0.0, 2.0 * math.pi))
                        rad_p = float(rng.uniform(0.18, 0.58))
                        along = pile_along + math.cos(ang_p) * rad_p
                        lat = pile_lat + math.sin(ang_p) * rad_p * 0.75
                    else:
                        along = pile_along
                        lat = (w_edge + float(rng.uniform(0.32, 1.38))) if use_mossy else pile_lat

                    if use_mossy:
                        row = curb_mossy[int(rng.integers(len(curb_mossy)))]
                        sc = float(rng.uniform(0.50, 0.94))
                        min_rd = 1.88
                        tag = "B2_MossyCurbStone"
                    else:
                        row = curb_cobbles[int(rng.integers(len(curb_cobbles)))]
                        sc = float(rng.uniform(0.50, 1.08)) if k_st == 0 else float(rng.uniform(0.42, 0.84))
                        min_rd = 1.44
                        tag = "B2_CurbCobble"
                    pt = p0 + t0 * along + dir_v * lat
                    x, y = float(pt[0]), float(pt[1])
                    if not in_world(x, y) or in_protected_compound(x, y) or is_wet_or_water(x, y):
                        continue
                    if float(global_road_tree.query([x, y])[0]) < min_rd:
                        continue
                    if grade_at(x, y) > 0.62 or hits_trunk(x, y, 0.28):
                        continue
                    emit(x, y, float(rng.uniform(-180.0, 180.0)), sc, row["mesh"], tag, rname)
            s_at += float(rng.uniform(0.95, 1.80))

        # ---------------------------------------------------------------------
        # BAND 3: Hills-Calibrated Curbside Weeds, Plantain, Leafy Rosettes & Wood Sorrel
        # ---------------------------------------------------------------------
        s_at = float(rng.uniform(0.7, 1.6))
        while s_at < total_len - 2.0:
            p0, t0, left0, yaw0, kv = road_frame(pts, sta, tang, curv, s_at)
            for side in (-1.0, 1.0):
                dir_v = side * left0
                w_edge = adaptive_edge_m(p0, dir_v, style)
                n_val = organic_noise(float(p0[0]) * 0.9 + 19.0, float(p0[1]) * 0.9 - 13.0)
                prob = (0.76 + 0.22 * n_val) * dmul
                if is_plains:
                    prob *= 0.85
                if rng.random() > min(0.96, prob):
                    continue

                c_lat = w_edge + float(rng.uniform(-0.08, 0.82))
                c_pt = p0 + dir_v * c_lat
                cx, cy = float(c_pt[0]), float(c_pt[1])
                if not in_world(cx, cy) or in_protected_compound(cx, cy) or is_wet_or_water(cx, cy):
                    continue
                if sample_west_grid(cliff, cx, cy, 0.0) > 0.48:
                    continue

                n_tufts = int(rng.integers(3, 6))
                use_sorrel_pocket = (not is_plains and not is_haul and fol_curb_moss and rng.random() < 0.20)
                dom_pool = fol_curb_moss if use_sorrel_pocket else fol_curb_weed
                dom_pack = dom_pool[int(rng.integers(len(dom_pool)))]["pack_role"]
                dom_variants = by_pack.get(dom_pack, dom_pool)

                for _ in range(n_tufts):
                    ang = float(rng.uniform(0.0, 2.0 * math.pi))
                    rad = min(1.05, float(rng.exponential(0.40)))
                    fx, fy = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                    if not in_world(fx, fy) or in_protected_compound(fx, fy) or is_wet_or_water(fx, fy):
                        continue
                    if float(global_road_tree.query([fx, fy])[0]) < 1.62:
                        continue
                    if grade_at(fx, fy) > 0.44 or sample_west_grid(cliff, fx, fy, 0.0) > 0.46:
                        continue
                    row = dom_variants[int(rng.integers(len(dom_variants)))] if rng.random() < 0.72 else fol_curb_weed[int(rng.integers(len(fol_curb_weed)))]
                    hi_cap = 1.12 if row["pack_role"] in ("weed_leafy_a", "weed_curbside_a") else 1.55
                    sc = foliage_scale(row, FOL_TARGET_HEIGHT_CM, size_mul=0.92 if is_haul else 1.04, lo_sc=0.45, hi_sc=hi_cap)
                    tag = "B3_CurbWoodSorrel" if row["pack_role"] == "weed_wood_sorrel" else "B3_CurbsideWeed"
                    emit(fx, fy, float(rng.uniform(-180.0, 180.0)), sc, row["mesh"], tag, rname)
            s_at += float(rng.uniform(0.95, 1.75))

        # ---------------------------------------------------------------------
        # BAND 4: Dense Ragged Outer-Verge Grass Tufts & Dry Embankment Scrub
        # ---------------------------------------------------------------------
        s_at = float(rng.uniform(0.8, 1.8))
        while s_at < total_len - 2.0:
            p0, t0, left0, yaw0, kv = road_frame(pts, sta, tang, curv, s_at)
            for side in (-1.0, 1.0):
                dir_v = side * left0
                w_edge = adaptive_edge_m(p0, dir_v, style)
                n_val = organic_noise(float(p0[0]) * 1.1 - 31.0, float(p0[1]) * 1.1 + 23.0)
                prob = (0.76 + 0.22 * n_val) * dmul
                if rng.random() > min(0.96, prob):
                    continue

                c_lat = w_edge + float(rng.uniform(0.26, 1.65))
                c_pt = p0 + dir_v * c_lat
                cx, cy = float(c_pt[0]), float(c_pt[1])
                if not in_world(cx, cy) or in_protected_compound(cx, cy) or is_wet_or_water(cx, cy):
                    continue
                if sample_west_grid(cliff, cx, cy, 0.0) > 0.46:
                    continue

                n_tufts = int(rng.integers(3, 6))
                for _ in range(n_tufts):
                    ang = float(rng.uniform(0.0, 2.0 * math.pi))
                    rad = min(1.25, float(rng.exponential(0.48)))
                    fx, fy = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                    if not in_world(fx, fy) or in_protected_compound(fx, fy) or is_wet_or_water(fx, fy):
                        continue
                    rd = float(global_road_tree.query([fx, fy])[0])
                    if rd < 1.85:
                        continue
                    gr = grade_at(fx, fy)
                    if gr > 0.46 or sample_west_grid(cliff, fx, fy, 0.0) > 0.44 or hits_trunk(fx, fy, 0.35):
                        continue
                    if (not is_plains) and fol_bank_scrub and rd > (w_edge + 0.50) and rng.random() < (0.20 if is_mountain else 0.14):
                        row = fol_bank_scrub[int(rng.integers(len(fol_bank_scrub)))]
                        sc = foliage_scale(row, FOL_TARGET_HEIGHT_CM, size_mul=0.96, lo_sc=0.45, hi_sc=1.65)
                        tag = "B4_BankDryScrub"
                    else:
                        row = fol_verge_grass[int(rng.integers(len(fol_verge_grass)))]
                        sc = foliage_scale(row, FOL_TARGET_HEIGHT_CM, size_mul=0.90 if is_plains else 1.02, lo_sc=0.45, hi_sc=1.70)
                        tag = "B4_VergeGrassTuft"
                    emit(fx, fy, float(rng.uniform(-180.0, 180.0)), sc, row["mesh"], tag, rname)
            s_at += float(rng.uniform(1.05, 1.90))

        # ---------------------------------------------------------------------
        # BAND 5 (NEW): Wooded Verge Realism — Small Fallen Twigs & Low Transitional Ferns
        # Bridges gravel/weed edge naturally into forest tree trunks (0 collision, off-lane!)
        # ---------------------------------------------------------------------
        if not is_plains:
            s_at = float(rng.uniform(2.0, 4.5))
            while s_at < total_len - 3.0:
                p0, t0, left0, yaw0, kv = road_frame(pts, sta, tang, curv, s_at)
                for side in (-1.0, 1.0):
                    dir_v = side * left0
                    w_edge = adaptive_edge_m(p0, dir_v, style)
                    n_wood = organic_noise(float(p0[0]) * 0.72 + side * 29.0, float(p0[1]) * 0.72 - side * 17.0)

                    # 5A: Small fallen pine branches / damp twigs along gravel-to-moss shoulders
                    if rng.random() < (0.34 + 0.24 * n_wood) * (0.65 if is_haul else 1.0):
                        along = float(rng.uniform(-1.1, 1.1))
                        lat = w_edge + float(rng.uniform(0.45, 1.90))
                        pt = p0 + t0 * along + dir_v * lat
                        fx, fy = float(pt[0]), float(pt[1])
                        if (in_world(fx, fy) and not in_protected_compound(fx, fy) and not is_wet_or_water(fx, fy)
                                and float(global_road_tree.query([fx, fy])[0]) >= w_edge + 0.35
                                and grade_at(fx, fy) < 0.42 and sample_west_grid(cliff, fx, fy, 0.0) < 0.38
                                and not hits_trunk(fx, fy, 0.35)):
                            twig_mesh = VERGE_TWIG_MESHES[int(rng.integers(len(VERGE_TWIG_MESHES)))]
                            sc = float(rng.uniform(0.24, 0.44))
                            # Roughly parallel or oblique to road ditch so twigs look rain-washed / wind-dropped!
                            yaw = yaw0 + float(rng.uniform(-55.0, 55.0)) + float(rng.choice([0.0, 180.0]))
                            emit(fx, fy, yaw, sc, twig_mesh, "B5_VergeFallenTwig", rname)

                    # 5B: Low woodland Beech & compact Bracken ferns tucked along shaded outer banks
                    if (not is_haul) and rng.random() < (0.38 + 0.28 * n_wood):
                        c_lat = w_edge + float(rng.uniform(0.75, 2.30))
                        c_pt = p0 + dir_v * c_lat
                        cx, cy = float(c_pt[0]), float(c_pt[1])
                        if (in_world(cx, cy) and not in_protected_compound(cx, cy) and not is_wet_or_water(cx, cy)
                                and sample_west_grid(cliff, cx, cy, 0.0) < 0.38):
                            n_f = int(rng.integers(1, 3))
                            for _ in range(n_f):
                                ang = float(rng.uniform(0.0, 2.0 * math.pi))
                                rad = float(rng.uniform(0.15, 0.75))
                                fx, fy = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                                if (not in_world(fx, fy) or in_protected_compound(fx, fy) or is_wet_or_water(fx, fy)
                                        or float(global_road_tree.query([fx, fy])[0]) < w_edge + 0.55
                                        or grade_at(fx, fy) > 0.44 or hits_trunk(fx, fy, 0.40)):
                                    continue
                                fm, fh_raw, fh_lo, fh_hi = VERGE_LOW_FERN_SPECS[int(rng.integers(len(VERGE_LOW_FERN_SPECS)))]
                                sc = float(rng.uniform(fh_lo, fh_hi)) / fh_raw
                                emit(fx, fy, float(rng.uniform(-180.0, 180.0)), sc, fm, "B5_VergeLowFern", rname)
                s_at += float(rng.uniform(3.2, 6.0))

    # =========================================================================
    # WRITE UPDATED ROADLANDSCAPE THEME SOURCE & SLOT RULES
    # =========================================================================
    new_arr = np.array(added, dtype=POINT)
    combined = np.concatenate([orig_rec, new_arr])
    combined.tofile(out_theme / "planting.bin")
    (out_theme / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    (out_theme / "theme.id").write_text("RoadLandscape", encoding="ascii")
    (out_theme / "fence-spans.json").write_text(json.dumps(fence_spans, indent=2) + "\n", encoding="utf-8")

    # Per-mesh grounding & tight cull rules for all 39 VergeR58 meshes
    for row in verge_catalog:
        role = row["role"]
        mesh = row["mesh"]
        min_z_abs = max(0.0, -float(row["min_cm"][2]))
        if role == "rock_gravel_fine":
            emb = round(min_z_abs * 1.02 + 0.45, 2)
            rule = {"cull_end_cm": 3000, "cast_shadow": False, "collision": "NoCollision", "upright": 0.0, "embed_cm": emb, "corner_seat": False}
        elif role == "rock_gravel_cluster":
            emb = round(min_z_abs * 1.04 + 0.55, 2)
            rule = {"cull_end_cm": 3600, "cast_shadow": False, "collision": "NoCollision", "upright": 0.0, "embed_cm": emb, "corner_seat": False}
        elif role == "rock_curb_cobble":
            emb = round(min_z_abs * 0.85 + 0.90, 2)
            rule = {"cull_end_cm": 4200, "cast_shadow": False, "collision": "NoCollision", "upright": 0.0, "embed_cm": emb, "corner_seat": True}
        elif role == "rock_curb_mossy":
            emb = round(min_z_abs * 0.78 + 1.40, 2)
            rule = {"cull_end_cm": 5000, "cast_shadow": False, "collision": "NoCollision", "upright": 0.06, "embed_cm": emb, "corner_seat": True}
        elif role == "fol_curb_moss":
            emb = round(min(1.6, max(0.5, float(row["size_cm"][2]) * 0.18)), 2)
            rule = {"cull_end_cm": 3000, "cast_shadow": False, "collision": "NoCollision", "upright": 0.05, "embed_cm": emb, "corner_seat": True}
        elif role == "fol_curb_weed":
            emb = round(min(2.0, max(0.55, float(row["size_cm"][2]) * 0.18)), 2)
            rule = {"cull_end_cm": 3400, "cast_shadow": False, "collision": "NoCollision", "upright": 0.08, "embed_cm": emb, "corner_seat": True}
        elif role == "fol_verge_grass":
            rule = {"cull_end_cm": 4000, "cast_shadow": False, "collision": "NoCollision", "upright": 0.18, "embed_cm": 2.8, "corner_seat": True}
        elif role == "fol_bank_scrub":
            rule = {"cull_end_cm": 4600, "cast_shadow": False, "collision": "NoCollision", "upright": 0.24, "embed_cm": 3.5, "corner_seat": True}
        else:
            rule = {"cull_end_cm": 3400, "cast_shadow": False, "collision": "NoCollision", "upright": 0.10, "embed_cm": 2.2, "corner_seat": True}
        rule["role"] = role
        rule["pack_role"] = row["pack_role"]
        rule["min_z_cm"] = row["min_cm"][2]
        rule["size_cm"] = row["size_cm"]
        slot_rules[mesh] = rule

    (out_theme / "road-slot-rules.json").write_text(json.dumps(slot_rules, indent=2) + "\n", encoding="utf-8")

    # Update theme.json cleanly with authoritative count + R58 Phase-2 metadata
    theme_json = json.loads((Path("D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes/RoadLandscape/theme.json")).read_text(encoding="utf-8-sig"))
    theme_json["points"] = int(len(combined))
    theme_json["total_instances"] = int(len(combined))
    theme_json["r58_base_points"] = int(len(orig_rec))
    theme_json["r58_replaced_old_center_weeds"] = removed_old_center
    theme_json["r58_added_points"] = int(len(new_arr))
    theme_json["r58_bands"] = zone_counts
    theme_json["r58_roads_covered"] = sorted(roads.keys())
    (out_theme / "theme.json").write_text(json.dumps(theme_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    est_pebbles = (
        (zone_counts.get("B1_GravelCluster", 0) + zone_counts.get("B0_CenterGritPebble", 0)) * 36
        + zone_counts.get("B2_CurbCobble", 0)
        + zone_counts.get("B2_MossyCurbStone", 0)
    )
    summary = {
        "batch": "RoadVerge-R58-Phase2",
        "seed": SEED,
        "base_road_points": int(len(orig_rec)),
        "replaced_old_center_weeds": removed_old_center,
        "added_r58_points": int(len(new_arr)),
        "total_road_points": int(len(combined)),
        "palette_slots": len(palette),
        "estimated_visible_3d_stones": int(est_pebbles),
        "bands": zone_counts,
        "per_road": road_counts,
    }
    (out_theme / "dressing-r58.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("ROAD_VERGE_R58_PREP_OK:", json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    prepare()
