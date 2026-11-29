"""Prepare Plains-R1: East-of-creek +1024m map expansion (Y in [704..1728] m -> total 1024x2048 m),
Chlorophyll-Engine high grassland rolling topography, east-bank creek-to-plains opening,
clustered deciduous broadleaf tree groves + island copses + stepped swale bushes + slope rock outcrops,
and streaming 0.50m-lattice tall grass + golden/white wildflower drifts (`plains_grass.u8`).

Starts from EastBridge-R1 baseline and strictly preserves:
  - Village, Quarry, LumberMill, Landscape, RiverLake water & west shore, East Bridge & 6 lamps & 92 natural props
  with 0.00 cm regression!
"""
import csv
import json
import math
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_slope_grass import CELL, COLS, POINT, ROWS, SIDE, SOUTH, TILES, WEST, grid_at, site_hash
from prepare_gate_road_surface import smooth
from prepare_road_relief_r48 import fbm_field, road_coords, warped_noise

WEST = int(WEST)    # -624
SOUTH = int(SOUTH)  # -320
SEED = 2026112899

# New Eastern Plains expansion domain (exact 1024x1024 m east of Y=704 m -> 8x8 tiles of 128 m!)
PL_X0 = -624
PL_Y0 = 704
PL_SX = 1024
PL_SY = 1024
PL_STEP = 2
PL_GW = PL_SX // PL_STEP + 1   # 513
PL_GH = PL_SY // PL_STEP + 1   # 513

# Streaming high-grassland lattice covering east bank of East Creek + entire new Eastern Plains!
# 42x46 hex-jittered sites per 16x16m cell = 1,932 sites/cell (7.55 clumps/m^2, matching & exceeding forest carpet grass!)
PG_ORIGIN_X = -624
PG_ORIGIN_Y = 592              # Starts right east of East Creek / East Bridge!
PG_CELL_M = 16
PG_TX = 64                     # 64 * 16 = 1024 m (X in [-624..+400])
PG_TY = 71                     # 71 * 16 = 1136 m (Y in [592..1728])
PG_COLS = 42
PG_ROWS = 46
PG_PER_TILE = PG_COLS * PG_ROWS

COURTYARD_SHRUBS = [
    f"/Game/UnrealNormandy/StaticMeshes/SM_PlantType{fam}_0{i}A.SM_PlantType{fam}_0{i}A"
    for fam in ("A", "B", "C") for i in range(3)
]
SHORE_ALDERS = [
    "/Game/WorldGeneration/TemperateHills/WetBank/SM_ShoreAlderSapling_01.SM_ShoreAlderSapling_01",
    "/Game/WorldGeneration/TemperateHills/WetBank/SM_ShoreAlderSapling_03.SM_ShoreAlderSapling_03",
]


def plains_site_hash(idx: np.ndarray) -> np.ndarray:
    h = (idx.astype(np.uint64) + np.uint64(841297)) * np.uint64(0x9e3779b1)
    h = (h & np.uint64(0xFFFFFFFF))
    h ^= (h >> np.uint64(16))
    h = (h * np.uint64(0x85ebca6b)) & np.uint64(0xFFFFFFFF)
    h ^= (h >> np.uint64(13))
    return h.astype(np.uint32)


def plains_intrusion_w(xm: np.ndarray, ym: np.ndarray) -> np.ndarray:
    """Organic domain-warped meandering biome-intrusion weight across Y in [594..835] m,
    including the Bridge-Gateway Meadow Funnel around X=52m so crossing East Bridge opens
    immediately into continuous sunlit meadow & far-grass carpet (zero bald dark-green band!).
    Matches ForestVillagePlains::PlainsOpenWeight, plains_meadow_blend.ush & M_PlainsFarGrassCard 1:1!
    """
    bridge_pull = -112.0 * np.exp(-(((xm - 52.0) / 175.0) ** 2))
    y_edge = (
        696.0 + bridge_pull
        + 46.0 * np.sin(xm * 0.0115 + 0.65)
        + 28.0 * np.cos(xm * 0.0245 - 1.15)
        + 16.0 * np.sin(xm * 0.0530 + 2.10)
        +  9.0 * np.cos(xm * 0.0970 - 0.45)
    )
    patch = (
        24.0 * np.sin(xm * 0.029 + ym * 0.025) * np.cos(xm * 0.021 - ym * 0.033)
        + 14.0 * np.sin(xm * 0.063 - ym * 0.055 + 1.4)
        +  8.0 * np.cos(xm * 0.115 + ym * 0.095 - 0.7)
    )
    return smooth(-32.0, 38.0, (ym - y_edge) + patch).astype(np.float32)


def trace_plains_meadow_trail():
    """Unbroken sunlit road continuing seamlessly from East Bridge Road (55.9, 654.5) -> (50.6, 686.0) -> (49.0, 704.0) -> (5.0, 922.0)."""
    anchors = np.array([
        [55.9, 654.5],
        [53.4, 670.5],
        [50.6, 686.0],
        [49.0, 704.0],
        [47.5, 728.0],
        [45.0, 758.0],
        [40.0, 795.0],
        [32.0, 838.0],
        [20.0, 882.0],
        [ 5.0, 922.0],
    ], dtype=np.float64)
    t_anc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(anchors, axis=0), axis=1))]
    cs_x = CubicSpline(t_anc, anchors[:, 0], bc_type="natural")
    cs_y = CubicSpline(t_anc, anchors[:, 1], bc_type="natural")
    s_uni = np.linspace(0.0, t_anc[-1], int(round(t_anc[-1] / 0.5)) + 1)
    pts = np.column_stack((cs_x(s_uni), cs_y(s_uni)))
    return pts, s_uni


def prepare_plains(eb_root: Path, out_root: Path, asset_catalog_path: Path = None):
    ter_dir = out_root / "Terrain"
    themes_dir = out_root / "Themes"
    hills_dir = themes_dir / "HillsLandscape"
    road_dir = themes_dir / "RoadLandscape"
    rl_dir = themes_dir / "RiverLakeLandscape"
    pl_dir = themes_dir / "PlainsLandscape"
    for d in (ter_dir, hills_dir, road_dir, rl_dir, pl_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Copy EastBridge-R1 baseline verbatim (guarantees 0.00 cm regression on Village/Quarry/LumberMill/RiverLake/Bridge!)
    shutil.copytree(eb_root / "Terrain", ter_dir, dirs_exist_ok=True)
    shutil.copytree(eb_root / "Themes", themes_dir, dirs_exist_ok=True)
    rm_dir = out_root / "RoadMix"
    if (eb_root / "RoadMix").is_dir():
        shutil.copytree(eb_root / "RoadMix", rm_dir, dirs_exist_ok=True)
    if (eb_root / "river_lake_fields.npz").is_file():
        shutil.copy2(eb_root / "river_lake_fields.npz", out_root / "river_lake_fields.npz")

    rng = np.random.default_rng(SEED)
    z0_i16 = np.fromfile(ter_dir / "region.i16", "<i2").reshape(SIDE, SIDE).copy()
    z0_m = z0_i16.astype(np.float32) * 0.01

    # Load East Creek / Lake SDF so east-bank transition never overlaps wet water!
    rl_npz = np.load(eb_root / "river_lake_fields.npz")
    rl_x0, rl_y0 = int(rl_npz["rl_x0"]), int(rl_npz["rl_y0"])
    rl_depth = rl_npz["actual_depth_m"]
    rl_shore_sdf = rl_npz["actual_shore_sdf"]

    # Load East Bridge Road so transition clearing & grass respect roadbed!
    b_pts_list = []
    with (ter_dir / "bridge-road.csv").open("r", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        for row in rd:
            b_pts_list.append([float(row["x_m"]), float(row["y_m"])])
    b_pts = np.array(b_pts_list, dtype=np.float64)
    b_tree = cKDTree(b_pts)

    # =========================================================================
    # 1) EXACT C0+C1 SEAM PREPARATION AT Y = 704 m (0.00 cm west of Y=702 m!)
    # =========================================================================
    # Enforce exact linear midpoint collinearity on odd-X vertices along Y=704 m (row J=1024)
    # so TileY=7's 1m eastern edge matches PlainsTileY=0's 2m western edge with 0.000 cm crack!
    z_seam_i16 = z0_i16.copy()
    for i in range(1, SIDE - 1, 2):
        z_seam_i16[SIDE - 1, i] = int(round(0.5 * (int(z_seam_i16[SIDE - 1, i - 1]) + int(z_seam_i16[SIDE - 1, i + 1]))))
    z_seam_i16.tofile(ter_dir / "region.i16")

    # Verify ZERO regression on Quarry, Landscape, Village, River, Bridge!
    d_cm = np.abs(z_seam_i16.astype(np.int32) - z0_i16.astype(np.int32))
    west_702_d = int(d_cm[:1022, :].max())
    seam_max_d = int(d_cm[1024, :].max())
    print(f"[SEAM] Max terrain delta west of Y=702m: {west_702_d} cm (must be 0); Y=704m collinearity max shift: {seam_max_d} cm")
    if west_702_d > 0:
        raise RuntimeError(f"Unexpected delta west of Y=702m: {west_702_d} cm")

    # =========================================================================
    # 2) GENERATE ROLLING CHLOROPHYLL-STYLE PLAINS TOPOGRAPHY (513x513 @ 2m)
    # =========================================================================
    xs = np.linspace(PL_X0, PL_X0 + PL_SX, PL_GW, dtype=np.float32)  # -624 .. +400 (step 2m)
    ys = np.linspace(PL_Y0, PL_Y0 + PL_SY, PL_GH, dtype=np.float32)  #  704 .. 1728 (step 2m)
    py_g, px_g = np.meshgrid(ys, xs, indexing="ij")                  # (PL_GH, PL_GW) = (513, 513)

    # Exact edge height & C1 continuous eastward slope along Y=704 m (preserves road grade seamlessly!)
    z_edge_m = (z_seam_i16[SIDE - 1, 0::2].astype(np.float32)) * 0.01
    z_prev_m = (z_seam_i16[SIDE - 3, 0::2].astype(np.float32)) * 0.01
    edge_slope = np.clip((z_edge_m - z_prev_m) * 0.5, -0.06, 0.06)
    edge_slope = gaussian_filter(edge_slope, sigma=1.5)

    # Broad sweeping rolling upland pastures (Chlorophyll Engine smooth green domes & gentle valleys!)
    n_broad = warped_noise(rng, px_g, py_g, 85.0, 22.0, ((340.0, 0.58), (175.0, 0.28), (88.0, 0.14)))
    n_swell = warped_noise(rng, px_g + 137.0, py_g - 89.0, 42.0, 11.0, ((140.0, 0.55), (68.0, 0.30), (34.0, 0.15)))
    n_micro = fbm_field(rng, px_g, py_g, [(24.0, 0.55), (11.0, 0.30), (5.5, 0.15)])

    # Base rolling plain: rises gently from creek valley (~ -4..+6 m) onto sunlit broad rolling swells (+4..+26 m)
    dy = py_g - float(PL_Y0)  # 0 .. 1024 m eastward
    u_east = np.clip(dy / float(PL_SY), 0.0, 1.0)
    v_north = np.clip((px_g - float(PL_X0)) / float(PL_SX), 0.0, 1.0)

    # Scenic broad central meadow domes + two sinuous drainage swales!
    # Swale 1 curves gently from (X=+180, Y=760) through (X=-60, Y=1120) to (X=-280, Y=1540)
    swale1_x = 180.0 - 460.0 * smooth(0.0, 920.0, dy) + 75.0 * np.sin(dy * 0.0085 + 0.5)
    d_swale1 = np.abs(px_g - swale1_x)
    swale1 = np.exp(-((d_swale1 / 52.0) ** 2)) * smooth(60.0, 180.0, dy) * (1.0 - smooth(820.0, 960.0, dy))

    # Swale 2 curves gently in the northern plain from (X=+240, Y=980) -> (X=+95, Y=1360) -> (X=-80, Y=1620)
    swale2_x = 240.0 - 320.0 * smooth(200.0, 960.0, dy) + 55.0 * np.cos(dy * 0.011 - 0.8)
    d_swale2 = np.abs(px_g - swale2_x)
    swale2 = np.exp(-((d_swale2 / 44.0) ** 2)) * smooth(240.0, 380.0, dy) * (1.0 - smooth(880.0, 990.0, dy))

    # Broad rolling dome hills (great panoramic lookout vantage points!)
    # Vista Knoll 1 right past the East Bridge (~(40, 880)) so stepping across the bridge gives an epic vista!
    knoll_vista = 9.5 * np.exp(-(((px_g - 30.0) / 145.0) ** 2 + ((py_g - 910.0) / 155.0) ** 2))
    knoll_south = 14.0 * np.exp(-(((px_g + 260.0) / 195.0) ** 2 + ((py_g - 1180.0) / 210.0) ** 2))
    knoll_ne = 16.0 * np.exp(-(((px_g - 175.0) / 185.0) ** 2 + ((py_g - 1340.0) / 195.0) ** 2))

    # Enclosing scenic highland rim hills along far East (Y>1440), far North (X>240), far South (X<-460)
    # Rising gracefully to +36..+54m so wooded horizon ridges enclose the valley like Chlorophyll Engine (ZERO ocean dropoff!)
    rim_e = smooth(1410.0, 1720.0, py_g) * (36.0 + 10.0 * np.clip(n_broad, -1.0, 1.0))
    rim_n = smooth(235.0, 398.0, px_g) * smooth(740.0, 910.0, py_g) * (24.0 + 7.0 * np.clip(n_swell, -1.0, 1.0))
    rim_s = (1.0 - smooth(-620.0, -455.0, px_g)) * smooth(740.0, 910.0, py_g) * (24.0 + 7.0 * np.clip(n_swell, -1.0, 1.0))
    rim_all = np.maximum.reduce([rim_e, rim_n, rim_s])

    # Combine rolling plains height (graceful Chlorophyll-Engine broad pastures Z in [-9..+45]m!)
    z_target = (
        5.5
        + 7.8 * np.clip(n_broad, -1.2, 1.2)
        + 3.2 * np.clip(n_swell, -1.2, 1.2)
        + 0.55 * np.clip(n_micro, -1.2, 1.2)
        + knoll_vista * 0.85 + knoll_south * 0.85 + knoll_ne * 0.85
        - 4.6 * swale1 - 3.8 * swale2
        + rim_all
    )

    # Smooth C1 Hermite transition over Y in [704..776] m from exact edge height + slope!
    t_blend = smooth(0.0, 76.0, dy)
    z_extrap = z_edge_m[None, :] + edge_slope[None, :] * np.minimum(dy, 48.0) * (1.0 - 0.5 * smooth(0.0, 48.0, dy))
    z_pl_m = z_extrap * (1.0 - t_blend) + z_target * t_blend
    # Lock exact row J=0 to z_edge_m bit-for-bit!
    z_pl_m[0, :] = z_edge_m

    # Unified Forest Road continuing UNBROKEN across Y=686..704m onto the sunlit ridge (5, 922)
    # Maintains exact R48 Forest Road width all the way (zero sudden material/width swap at Y=704m!)
    trail_pts, trail_s = trace_plains_meadow_trail()
    trail_tree = cKDTree(trail_pts)
    t_dist, t_idx = trail_tree.query(np.column_stack((px_g.ravel(), py_g.ravel())))
    t_dist = t_dist.reshape(px_g.shape).astype(np.float32)
    t_sta = trail_s[t_idx].reshape(px_g.shape).astype(np.float32)
    trail_fade = 1.0 - smooth(float(trail_s[-1]) - 18.0, float(trail_s[-1]), t_sta)
    trail_n = fbm_field(rng, px_g, py_g, [(10.0, 0.6), (4.0, 0.4)])
    r_inner = 2.65 + 0.35 * trail_n
    r_outer = 4.65 + 0.45 * trail_n
    trail_w = (1.0 - smooth(r_inner, r_outer, t_dist)) * trail_fade
    # Generous RoadWeight vertex-UV mask (exact match to paint.rg8 across Y=704m so MF_TrailDirt never clips early!)
    road_uv_w = (1.0 - smooth(3.00, 5.40 + 0.35 * trail_n, t_dist)) * trail_fade
    # Subtle smooth grading along road so walking/riding feels natural
    z_pl_sm = gaussian_filter(z_pl_m, sigma=2.2)
    trail_grade = (1.0 - smooth(2.5, 8.5, t_dist)) * trail_fade * smooth(4.0, 18.0, dy)
    z_pl_m = z_pl_m * (1.0 - 0.45 * trail_grade) + z_pl_sm * (0.45 * trail_grade)
    z_pl_m[0, :] = z_edge_m

    # =========================================================================
    # 2B) CARVE 3 NATURAL SUNLIT SWALE MEADOW PONDS (0.6..1.32m wadeable!)
    #     1) Mirror Meadow Pond  (X=+110, Y=878, ~44x31m, hero pond off Vista Trail!)
    #     2) Iris Swale Pond     (X=-48,  Y=1105, ~54x35m, central Swale 1 lagoon!)
    #     3) Water-Lily Pool     (X=+162, Y=1230, ~36x27m, northern Swale 2 cove!)
    #     Strictly preserves Y=704m seam (0cm delta!) & meadow footpath!
    # =========================================================================
    POND_SPECS = [
        # (name, cx_m, cy_m, rx_m, ry_m, rot_deg, max_depth_m, phase)
        ("MirrorMeadowPond",  110.0,  878.0, 22.0, 15.5,  24.0, 1.18, 0.4),
        ("IrisSwalePond",     -48.0, 1105.0, 27.0, 17.5, -28.0, 1.32, 1.7),
        ("WaterLilyGrovePool", 162.0, 1230.0, 18.0, 13.5,  16.0, 1.05, 3.1),
    ]
    pond_water_z = np.zeros_like(z_pl_m, dtype=np.float32)
    pond_depth_m = np.zeros_like(z_pl_m, dtype=np.float32)
    pond_flags = np.zeros(z_pl_m.shape, dtype=np.uint8)
    pond_sdf_m = np.full(z_pl_m.shape, 999.0, dtype=np.float32)  # <0 inside water, >0 dry shore dist (m)
    pond_audio_pts = []
    pond_meta = []

    for pname, cx, cy, rx, ry, rot_deg, max_d, ph in POND_SPECS:
        ra = math.radians(rot_deg)
        ca, sa = math.cos(ra), math.sin(ra)
        dx_p = px_g - cx
        dy_p = py_g - cy
        ux = (dx_p * ca + dy_p * sa) / rx
        uy = (-dx_p * sa + dy_p * ca) / ry
        r_raw = np.hypot(ux, uy)
        ang = np.arctan2(uy, ux)
        # Organic natural scalloped coastline harmonics (never cookie-cutter circles!)
        scallop = (
            1.0
            + 0.14 * np.sin(2.0 * ang + ph)
            + 0.09 * np.cos(3.0 * ang - ph * 1.3)
            + 0.05 * np.sin(5.0 * ang + ph * 0.7)
        )
        r_eff = r_raw / np.maximum(0.65, scallop)
        mean_rad = 0.5 * (rx + ry)
        signed_m = (r_eff - 1.0) * mean_rad  # <0 inside pond, >0 dry bank distance (m)

        # Anchor flat water plane slightly below the lowest rim sector so water sits naturally recessed in the valley!
        rim_mask = (r_eff >= 1.05) & (r_eff <= 1.35)
        rim_z = float(np.percentile(z_pl_m[rim_mask], 32))
        wz = round(rim_z - 0.32, 2)

        # Smoothly grade bank apron (r_eff in 1.0..1.85) & dish wadeable basin floor (0..max_d)
        in_apron = r_eff < 1.95
        if np.any(in_apron):
            # Subtle shore pebble/berm micro-relief (+-14cm)
            shore_micro = 0.14 * np.clip(n_micro, -1.0, 1.0)
            # Inside basin (r_eff <= 1.0): gentle shallow beach -> smooth wadeable center
            bowl_t = np.clip(1.0 - r_eff, 0.0, 1.0)
            bed_z = wz - max_d * (bowl_t ** 0.72) + shore_micro * 0.45 * (1.0 - bowl_t)
            # Gentle walkable bank rising smoothly from wz -> natural pasture terrain across r_eff in [1.0..1.85]
            bank_t = smooth(1.0, 1.85, r_eff)
            bank_target = (wz + 0.04 + 1.15 * (np.maximum(0.0, r_eff - 1.0) ** 1.15) + shore_micro) * (1.0 - bank_t) + z_pl_m * bank_t
            # Blend basin vs bank seamlessly right across r_eff = 1.0
            carve_w = 1.0 - smooth(1.45, 1.92, r_eff)
            carved_z = np.where(r_eff <= 1.0, bed_z, bank_target)
            z_pl_m = np.where(in_apron, z_pl_m * (1.0 - carve_w) + carved_z * carve_w, z_pl_m)

        # Record exact water depth & flags after terrain carving!
        local_depth = np.where(r_eff < 1.15, wz - z_pl_m, -1.0)
        wet_here = local_depth > 0.02
        pond_water_z = np.where(wet_here, wz, pond_water_z)
        pond_depth_m = np.where(wet_here, np.maximum(pond_depth_m, local_depth), pond_depth_m)
        pond_flags = np.where(wet_here, pond_flags | 9, pond_flags)  # FlagLake(1) | FlagWet(8)
        # Signed distance from actual shoreline (in meters)
        pond_sdf_m = np.minimum(pond_sdf_m, signed_m.astype(np.float32))

        # 12 shoreline ambient audio anchors per pond
        for k_a in range(12):
            a_rad = (2.0 * math.pi * k_a) / 12.0
            sc_a = 1.0 + 0.14 * math.sin(2.0 * a_rad + ph) + 0.09 * math.cos(3.0 * a_rad - ph * 1.3) + 0.05 * math.sin(5.0 * a_rad + ph * 0.7)
            lx = rx * sc_a * math.cos(a_rad)
            ly = ry * sc_a * math.sin(a_rad)
            ax = cx + lx * ca - ly * sa
            ay = cy + lx * sa + ly * ca
            pond_audio_pts.append((float(ax * 100.0), float(ay * 100.0), float(wz * 100.0 + 40.0)))

        area_m2 = float(np.sum(wet_here) * (PL_STEP * PL_STEP))
        pond_meta.append({
            "name": pname, "center_m": [cx, cy], "water_z_m": wz,
            "max_depth_m": round(float(local_depth[wet_here].max()) if np.any(wet_here) else 0.0, 2),
            "area_m2": round(area_m2, 1),
        })

    # Re-lock exact Y=704m seam row bit-for-bit!
    z_pl_m[0, :] = z_edge_m
    z_pl_i16 = np.rint(z_pl_m * 100.0).clip(-30000, 30000).astype("<i2")
    gy_p, gx_p = np.gradient(z_pl_m, float(PL_STEP))
    slope_p = np.hypot(gx_p, gy_p).astype(np.float32)

    # Write plains-ponds.bin (FPP1 header + int16 WaterZCm + int16 DepthCm + uint8 Flags + FVector3f AudioPts)
    wz_i16 = np.rint(pond_water_z * 100.0).clip(-30000, 30000).astype("<i2")
    dp_i16 = np.rint(np.maximum(0.0, pond_depth_m) * 100.0).clip(0, 30000).astype("<i2")
    p_hdr = struct.pack(
        "<4sIiiIff",
        b"FPP1", 1, PL_GW, PL_GH, len(pond_audio_pts),
        float(POND_SPECS[0][1] * 100.0), float(POND_SPECS[0][2] * 100.0),
    )
    with (ter_dir / "plains-ponds.bin").open("wb") as fh:
        fh.write(p_hdr)
        fh.write(wz_i16.tobytes())
        fh.write(dp_i16.tobytes())
        fh.write(pond_flags.tobytes())
        for ax, ay, az in pond_audio_pts:
            fh.write(struct.pack("<fff", ax, ay, az))
    print(f"[PONDS] Carved 3 sunlit swale meadow ponds -> {json.dumps(pond_meta)}")

    # =========================================================================
    # 3) CHLOROPHYLL-ENGINE CLUSTERED TREE GROVE & WILDFLOWER ECOLOGY FIELDS
    #    Computed on unified 2m grid over X in [-624..+400], Y in [592..1728]!
    # =========================================================================
    # Wait: compute ecology on Plains (513x513, Y in [704..1728]) + east-bank transition (Y in [592..704])!
    # Grove Affinity Field `grove_w` in [0..1]:
    #   > 0.52 = dense overlapping deciduous broadleaf woodland belt / copse core
    #   0.25..0.52 = stepped sub-canopy saplings & rounded pasture bushes
    #   < 0.25 = sweeping sunlit waist-high tall grassland!
    n_eco_a = warped_noise(rng, px_g * 0.85, py_g * 0.85, 48.0, 16.0, ((190.0, 0.55), (85.0, 0.30), (38.0, 0.15)))
    n_eco_b = warped_noise(rng, px_g - 211.0, py_g + 163.0, 32.0, 10.0, ((110.0, 0.52), (48.0, 0.32), (22.0, 0.16)))
    n_macro_tint = np.clip(0.5 + 0.55 * warped_noise(rng, px_g + 44.0, py_g + 91.0, 36.0, 9.0, ((150.0, 0.55), (62.0, 0.30), (26.0, 0.15))), 0.0, 1.0)

    # 3A) Enclosing horizon woodland belts along far ridges (like Chlorophyll Engine lush distant wooded crests!)
    rim_wood = np.maximum.reduce([
        smooth(1515.0, 1650.0, py_g + 42.0 * n_eco_a),
        smooth(275.0, 368.0, px_g + 35.0 * n_eco_a) * smooth(725.0, 810.0, py_g),
        (1.0 - smooth(-585.0, -485.0, px_g + 35.0 * n_eco_a)) * smooth(725.0, 810.0, py_g),
    ])

    # 3B) Sinuous Swale Grove Belts (broadleaf belts snaking organically along Swale 1 & Swale 2, leaving open bowls!)
    swale1_wood = np.exp(-((d_swale1 / (26.0 + 14.0 * np.clip(n_eco_b, -0.5, 1.0))) ** 2)) * smooth(-0.15, 0.35, n_eco_a) * smooth(95.0, 195.0, dy)
    swale2_wood = np.exp(-((d_swale2 / (24.0 + 12.0 * np.clip(n_eco_a, -0.5, 1.0))) ** 2)) * smooth(-0.20, 0.30, n_eco_b) * smooth(240.0, 340.0, dy)

    # 3C) Curated Hero Island Copses (28 organic rounded tree clusters dotted across the open rolling plain!)
    #     Carefully keep the central East-Bridge vista corridor (X in [-60..+120], Y in [704..960]) sweeping & open
    #     with dramatic flanking groves on left & right + distant stepped island copses across the sunlit plain!
    copse_defs = [
        # (cx, cy, rx, ry, angle_deg, strength)
        # Flanking East-Bridge meadow vista (left/right picturesque tree clusters!)
        ( 165.0,  795.0, 26.0, 22.0,  20.0, 1.00),
        ( -95.0,  810.0, 30.0, 24.0, -35.0, 1.00),
        ( 140.0,  945.0, 18.0, 15.0,  40.0, 0.96),
        (-135.0,  965.0, 24.0, 19.0, -15.0, 0.98),
        ( -18.0, 1025.0, 14.0, 12.0,  10.0, 0.92),  # Iconic small foreground island copse right in the vista!
        # Mid-plain rolling pasture island copses (classic Chlorophyll Engine clusters!)
        ( 220.0, 1085.0, 32.0, 24.0,  55.0, 1.00),
        (  62.0, 1130.0, 20.0, 16.0, -25.0, 0.95),
        (-245.0, 1060.0, 28.0, 22.0,  30.0, 0.98),
        (-380.0,  920.0, 34.0, 26.0, -40.0, 1.00),
        (-340.0, 1190.0, 22.0, 18.0,  15.0, 0.95),
        (-160.0, 1245.0, 26.0, 20.0, -50.0, 0.98),
        (  10.0, 1295.0, 17.0, 14.0,  25.0, 0.92),
        ( 175.0, 1270.0, 28.0, 22.0, -10.0, 0.98),
        (-420.0, 1365.0, 32.0, 24.0,  45.0, 1.00),
        (-225.0, 1410.0, 22.0, 18.0, -20.0, 0.96),
        ( -55.0, 1435.0, 26.0, 21.0,  35.0, 0.98),
        ( 130.0, 1455.0, 24.0, 18.0, -30.0, 0.96),
        ( 265.0, 1420.0, 30.0, 24.0,  15.0, 1.00),
        # Compact mini-copses (3-6 trees each, adding multi-scale cluster rhythm!)
        (  85.0,  865.0,  9.5,  8.5,   0.0, 0.88),
        ( -62.0,  912.0, 10.5,  9.0,  25.0, 0.88),
        ( -95.0, 1110.0, 11.5, 10.0, -40.0, 0.90),
        ( 115.0, 1040.0, 10.0,  9.0,  12.0, 0.88),
        (-295.0,  830.0, 14.0, 11.0,  35.0, 0.92),
        ( 260.0,  920.0, 16.0, 13.0, -18.0, 0.92),
        (-110.0, 1345.0, 11.0,  9.5,  48.0, 0.90),
        (  75.0, 1375.0, 12.0, 10.0, -22.0, 0.90),
        (-365.0, 1045.0, 13.0, 11.0,  18.0, 0.90),
        (-460.0, 1185.0, 18.0, 14.0, -32.0, 0.94),
    ]
    copse_field = np.zeros_like(px_g, dtype=np.float32)
    for cx, cy, rx, ry, ang, st in copse_defs:
        ra = math.radians(ang)
        ca, sa = math.cos(ra), math.sin(ra)
        dx_c = px_g - cx
        dy_c = py_g - cy
        ux = (dx_c * ca + dy_c * sa) / rx
        uy = (-dx_c * sa + dy_c * ca) / ry
        r2 = ux * ux + uy * uy
        # Add organic scalloped perimeter modulation
        w = st * np.exp(-np.maximum(0.0, r2 - 0.12 * n_eco_b) * 1.35)
        copse_field = np.maximum(copse_field, w.astype(np.float32))

    # Combined grove affinity (0 = pure open tall-grass meadow, 1 = dense dark grove core)
    # Add picturesque single-sided NE/N shade copses beside each meadow pond (leaving S/SW bank wide open & sunlit!)
    pond_shade_copse = np.zeros_like(px_g, dtype=np.float32)
    for _, cx, cy, rx, ry, _, _, _ in POND_SPECS:
        gx_c = cx + rx * 0.92
        gy_c = cy + ry * 0.85
        d2_c = ((px_g - gx_c) / 14.5) ** 2 + ((py_g - gy_c) / 13.0) ** 2
        pond_shade_copse = np.maximum(pond_shade_copse, (0.94 * np.exp(-d2_c * 1.25)).astype(np.float32))
    grove_w = np.clip(np.maximum.reduce([rim_wood, swale1_wood * 0.95, swale2_wood * 0.92, copse_field, pond_shade_copse]), 0.0, 1.0)
    # Keep meadow trail AND all 3 meadow pond basins/immediate open shores clear of trees!
    grove_w *= (1.0 - smooth(0.0, 0.35, (1.0 - smooth(6.5, 13.0, t_dist)) * trail_fade))
    grove_w *= smooth(3.8, 9.2, pond_sdf_m)

    # Open meadow mask: smooth organic feathering matched strictly to actual dense woodland footprints!
    open_w = np.clip(1.0 - smooth(0.38, 0.72, grove_w), 0.0, 1.0)
    open_w = gaussian_filter(open_w.astype(np.float32), sigma=2.5)

    # Multi-Species Botanical Wildflower Colonies (11 distinct open-meadow species grouped into natural overlapping drifts!)
    n_fl_y = warped_noise(rng, px_g + 312.0, py_g - 144.0, 26.0, 8.0, ((110.0, 0.56), (44.0, 0.28), (18.0, 0.16)))
    n_fl_w = warped_noise(rng, px_g - 188.0, py_g + 275.0, 24.0, 7.0, ((96.0, 0.54), (38.0, 0.30), (16.0, 0.16)))
    n_fl_b = warped_noise(rng, px_g + 540.0, py_g + 190.0, 25.0, 8.0, ((102.0, 0.55), (42.0, 0.29), (17.0, 0.16)))
    n_fl_r = warped_noise(rng, px_g - 420.0, py_g - 310.0, 22.0, 7.0, ((92.0, 0.54), (36.0, 0.30), (15.0, 0.16)))
    # Curated hero botanical drifts around Vista Knoll, Mirror Meadow Pond & sunlit slopes!
    hero_yellow = np.exp(-(((px_g + 16.0) / 72.0) ** 2 + ((py_g - 855.0) / 68.0) ** 2))
    hero_white  = np.exp(-(((px_g - 102.0) / 64.0) ** 2 + ((py_g - 958.0) / 68.0) ** 2))
    hero_blue   = np.exp(-(((px_g - 68.0) / 68.0) ** 2 + ((py_g - 872.0) / 62.0) ** 2)) + 0.90 * np.exp(-(((px_g + 42.0) / 72.0) ** 2 + ((py_g - 1095.0) / 65.0) ** 2))
    hero_red    = np.exp(-(((px_g - 18.0) / 56.0) ** 2 + ((py_g - 825.0) / 52.0) ** 2)) + 0.90 * np.exp(-(((px_g - 40.0) / 66.0) ** 2 + ((py_g - 1015.0) / 60.0) ** 2))
    pond_halo_w = smooth(0.8, 3.2, pond_sdf_m) * (1.0 - smooth(5.5, 13.5, pond_sdf_m))
    dry_meadow  = open_w * (1.0 - trail_w) * smooth(0.6, 2.8, pond_sdf_m)

    yellow_w = np.clip(np.maximum(smooth(0.18, 0.52, n_fl_y), hero_yellow * 0.95) * dry_meadow, 0.0, 1.0)
    white_w  = np.clip(np.maximum(smooth(0.22, 0.56, n_fl_w), hero_white * 0.92) * dry_meadow, 0.0, 1.0)
    blue_w   = np.clip(np.maximum.reduce([smooth(0.20, 0.54, n_fl_b), hero_blue * 0.95, pond_halo_w * 0.95]) * dry_meadow, 0.0, 1.0)
    red_w    = np.clip(np.maximum(smooth(0.24, 0.58, n_fl_r), hero_red * 0.92) * dry_meadow, 0.0, 1.0)
    iris_w   = np.clip(np.maximum(pond_halo_w * 1.0, smooth(0.45, 0.78, n_fl_b) * (swale1 + swale2) * 0.85) * dry_meadow, 0.0, 1.0)

    # Curated steeper-slope rocky outcrop zones (3D Nanite granite/lichen boulder clusters — cleared around ponds!)
    n_rock = fbm_field(rng, px_g, py_g, [(22.0, 0.6), (9.0, 0.4)])
    rock_w = np.clip(smooth(0.29, 0.46, slope_p + 0.05 * n_rock) * open_w * (1.0 - trail_w) * smooth(75.0, 150.0, dy) * smooth(6.0, 14.0, pond_sdf_m), 0.0, 1.0)

    # Encode T_PlainsField.png covering unified Y in [592..1728] m (569x513 @ 2m -> 1024x1024 RGBA, Alpha >= 0.20)
    # so BOTH M_ForestRiverTile (Y<=704m) and M_PlainsMeadowTile (Y>=704m) sample 100% continuous open/flower fields!
    ys_ext = np.arange(592.0, 704.0, float(PL_STEP), dtype=np.float32)  # 56 rows (592..702)
    py_ext, px_ext = np.meshgrid(ys_ext, xs, indexing="ij")
    k_ext = (
        0.5 + 0.5 * np.sin(px_ext * 0.036 + 0.8) * np.cos(py_ext * 0.042 - 0.4)
        - 0.55 * smooth(602.0, 680.0, py_ext) * np.exp(-(((px_ext - 52.0) / 145.0) ** 2))
    )
    open_ext_raw = (1.0 - smooth(0.50, 0.74, k_ext)) * smooth(594.0, 622.0, py_ext) * smooth(-275.0, -185.0, px_ext)
    # Feather smoothly into exact open_w[0, :] row over Y in [676..704] m so 0.000 discontinuity at Y=704m!
    t_ext_seam = smooth(676.0, 704.0, py_ext)
    open_ext = np.clip(open_ext_raw * (1.0 - t_ext_seam) + open_w[0:1, :] * t_ext_seam, 0.0, 1.0)
    yl_ext = np.clip(open_ext * 0.28 * smooth(635.0, 695.0, py_ext) * np.exp(-(((px_ext - 15.0) / 85.0) ** 2)) * (1.0 - t_ext_seam) + yellow_w[0:1, :] * t_ext_seam, 0.0, 1.0)
    wh_ext = np.clip(open_ext * 0.24 * smooth(640.0, 695.0, py_ext) * np.exp(-(((px_ext - 125.0) / 75.0) ** 2)) * (1.0 - t_ext_seam) + white_w[0:1, :] * t_ext_seam, 0.0, 1.0)
    alpha_ext = np.full_like(open_ext, 0.20, dtype=np.float32)

    alpha_trail = 0.20 + 0.80 * np.clip(trail_w, 0.0, 1.0)
    fld_ext = np.stack([open_ext, yl_ext, wh_ext, alpha_ext], axis=-1)
    fld_513 = np.stack([open_w, yellow_w, white_w, alpha_trail], axis=-1)
    fld_full = np.concatenate([fld_ext, fld_513], axis=0)  # (569, 513, 4) covering Y in [592..1728] m!
    fld_u8 = np.rint(np.clip(fld_full, 0.0, 1.0) * 255.0).astype(np.uint8)
    Image.fromarray(fld_u8, mode="RGBA").resize((1024, 1024), Image.BILINEAR).save(ter_dir / "T_PlainsField.png")

    # Encode T_PlainsPondField.png (512x512 RGBA, Alpha >= 0.20):
    #   R: pond_wet    (1.0 inside basin & tapering 0..1.8m up capillary wet shore)
    #   G: purpleBlue  (Blue Lupin / Wall Iris / Native Violet distant meadow wash)
    #   B: redPink     (Field Poppy / Herb Robert crimson-rose distant meadow wash)
    #   A: 0.20 + 0.80 * pond_bed (submerged gravelly-sand pond basin floor strictly inside & at water edge!)
    pond_wet_f = np.clip(1.0 - smooth(-0.3, 1.8, pond_sdf_m), 0.0, 1.0)
    pond_bed_f = np.clip(1.0 - smooth(-0.8, 0.35, pond_sdf_m), 0.0, 1.0)
    pf_513 = np.stack([pond_wet_f, np.maximum(blue_w, iris_w), red_w, 0.20 + 0.80 * pond_bed_f], axis=-1)
    pf_u8 = np.rint(np.clip(pf_513, 0.0, 1.0) * 255.0).astype(np.uint8)
    Image.fromarray(pf_u8, mode="RGBA").resize((512, 512), Image.BILINEAR).save(ter_dir / "T_PlainsPondField.png")

    # Defer writing plains.bin until Section 5B updates paint.rg8 so row 0 of PlainsRoadPaint locks bit-for-bit to paint.rg8!
    road_u8 = np.rint(np.clip(road_uv_w, 0.0, 1.0) * 255.0).astype(np.uint8)
    open_u8 = np.rint(np.clip(open_w, 0.0, 1.0) * 255.0).astype(np.uint8)

    # =========================================================================
    # 4) UNIFIED GROUND HEIGHT & ECOLOGY SAMPLERS ACROSS Y in [592..1728] m
    # =========================================================================
    z_main_f32 = z_seam_i16.astype(np.float32) * 0.01

    def gz_m(xm: float, ym: float) -> float:
        if ym > float(PL_Y0):
            gx = max(0.0, min(float(PL_GW - 1), (xm - PL_X0) / PL_STEP))
            gy = max(0.0, min(float(PL_GH - 1), (ym - PL_Y0) / PL_STEP))
            i = min(PL_GW - 2, int(math.floor(gx)))
            j = min(PL_GH - 2, int(math.floor(gy)))
            u, v = gx - i, gy - j
            a, b = float(z_pl_m[j, i]), float(z_pl_m[j, i + 1])
            c, d = float(z_pl_m[j + 1, i]), float(z_pl_m[j + 1, i + 1])
            return a * (1 - u) + b * (u - v) + d * v if u >= v else a * (1 - v) + c * (v - u) + d * u
        gx = max(0.0, min(1024.0, xm - WEST))
        gy = max(0.0, min(1024.0, ym - SOUTH))
        i = min(1023, int(math.floor(gx)))
        j = min(1023, int(math.floor(gy)))
        u, v = gx - i, gy - j
        a, d = float(z_main_f32[j, i]), float(z_main_f32[j + 1, i + 1])
        return a * (1 - u) + float(z_main_f32[j, i + 1]) * (u - v) + d * v if u >= v else a * (1 - v) + float(z_main_f32[j + 1, i]) * (v - u) + d * u

    def sample_pl(arr: np.ndarray, xm: np.ndarray, ym: np.ndarray) -> np.ndarray:
        gx = np.clip((xm - PL_X0) / PL_STEP, 0.0, PL_GW - 1.0)
        gy = np.clip((ym - PL_Y0) / PL_STEP, 0.0, PL_GH - 1.0)
        return map_coordinates(arr.astype(np.float32), [gy, gx], order=1, mode="nearest")

    def shore_sdf_vec(xm: np.ndarray, ym: np.ndarray) -> np.ndarray:
        in_rl = ym <= 704.0
        out = np.full(xm.shape, 99.0, dtype=np.float32)
        if np.any(in_rl):
            ix = np.clip(xm[in_rl] - rl_x0, 0.0, rl_shore_sdf.shape[1] - 1.0)
            iy = np.clip(ym[in_rl] - rl_y0, 0.0, rl_shore_sdf.shape[0] - 1.0)
            out[in_rl] = map_coordinates(rl_shore_sdf.astype(np.float32), [iy, ix], order=1, mode="nearest")
        return out

    # =========================================================================
    # 5) EAST-BANK TRANSITION OPENING IN HillsLandscape (Y in [596..704] m, X > -265 m)
    #    Opens sweeping sunlit tall-grass vista right past East Bridge while keeping
    #    100% of west bank, village, quarry, lumber mill, and lake perimeter untouched!
    # =========================================================================
    # Define organic east-bank transition clearing mask (keeps clustered copses near creek & north/south flanks!)
    def east_bank_keep_tree(xm: np.ndarray, ym: np.ndarray) -> np.ndarray:
        in_trans = (ym >= 596.0) & (xm > -265.0)
        if not np.any(in_trans):
            return np.ones(len(xm), dtype=bool)
        # Keep clustered pockets on the east bank, clear the broad meadow opening around the bridge & east toward Y=704!
        # Cluster pockets around (X=225, Y=645), (X=-145, Y=645), (X=340, Y=650)
        k_val = (
            0.5 + 0.5 * np.sin(xm * 0.036 + 0.8) * np.cos(ym * 0.042 - 0.4)
            - 0.55 * smooth(602.0, 680.0, ym) * np.exp(-(((xm - 52.0) / 145.0) ** 2))
        )
        # Keep natural riparian fringe right near bank (Y < 606) and clustered pockets (k_val > 0.58)
        keep_t = (~in_trans) | (ym < 606.0) | (k_val > 0.58)
        return keep_t

    h_rec = np.fromfile(hills_dir / "planting.bin", POINT)
    hx, hy = h_rec["x"] * 0.01, h_rec["y"] * 0.01
    # Only thin trees/shrubs/grass in the dry east-bank transition strip north of lake
    keep_h = east_bank_keep_tree(hx, hy)
    # Keep bridgehead/roadside & west-of-creek 100% untouched
    keep_h |= (hy < 596.0) | (hx <= -265.0)
    h_rec[keep_h].tofile(hills_dir / "planting.bin")

    ht = np.fromfile(hills_dir / "harvest-trees.f32", "<f4").reshape(-1, 3)
    ht_keep = east_bank_keep_tree(ht[:, 0] * 0.01, ht[:, 1] * 0.01) | (ht[:, 1] * 0.01 < 596.0) | (ht[:, 0] * 0.01 <= -265.0)
    ht[ht_keep].tofile(hills_dir / "harvest-trees.f32")
    print(f"[TRANSITION] Thinned East-Bank forest wall (Y in [596..704], X>-265): "
          f"Hills {len(h_rec)}->{int(keep_h.sum())}, HarvestTrees {len(ht)}->{int(ht_keep.sum())}")

    # =========================================================================
    # 5B) UNIFIED CONTINUOUS FOREST ROAD (Y in [676..922] m) — 100% R48 FOREST ROAD SHADER + PCG!
    #     1) Extends paint.rg8 across Y in [676..704] m & locks PlainsRoadPaint[0,:] bit-for-bit -> writes plains.bin!
    #     2) Resamples all 4 EastBridge R48 road shader fields from (768, 680) -> (768, 936) (Y in [24..960] m)
    #        and paints the exact R48 Forest Road (ruts, gravel, roots, puddles, shoulder leaves) across Y=676..922 m!
    #     3) Clears residual near_grass.u8 & meadow-fine.f32 across Y=676..704 m roadbed!
    #     4) Appends authentic R48b Forest Road PCG (Themes/RoadLandscape/planting.bin) along Y=684..918 m!
    # =========================================================================
    t_tang = np.gradient(trail_pts, axis=0)
    t_tnorm = np.maximum(1e-6, np.hypot(t_tang[:, 0], t_tang[:, 1]))
    t_tang = t_tang / t_tnorm[:, None]
    t_curv = np.zeros(len(trail_pts), dtype=np.float64)

    # 1) Extend paint.rg8 R channel smoothly across Y in [676..704] m (M-key map & terrain UV3/UV4 road weight!)
    paint = np.fromfile(ter_dir / "paint.rg8", "u1").reshape(SIDE, SIDE, 2).copy()
    iy0_r, iy1_r = 676 - SOUTH, 704 - SOUTH + 1
    ix0_r, ix1_r = 26 - WEST, 76 - WEST + 1
    yy_r, xx_r = np.mgrid[676:705, 26:77].astype(np.float32)
    dist_r, lat_r, s_r, tx_r, ty_r, _, _ = road_coords(trail_pts, trail_s, t_tang, t_curv, xx_r, yy_r)
    n_re = fbm_field(rng, xx_r + 17.3, yy_r - 9.4, [(9.5, 0.55), (3.6, 0.45)])
    conn_fade_y = smooth(676.0, 682.0, yy_r)
    conn_paint = (1.0 - smooth(3.00, 5.40 + 0.35 * n_re, dist_r)) * conn_fade_y
    paint[iy0_r:iy1_r, ix0_r:ix1_r, 0] = np.maximum(
        paint[iy0_r:iy1_r, ix0_r:ix1_r, 0],
        np.rint(conn_paint * 255.0).clip(0, 255).astype("u1"),
    )
    paint.tofile(ter_dir / "paint.rg8")

    # Lock PlainsRoadPaint row 0 bit-for-bit to paint.rg8 row 1024 so UV3/UV4 road weight has 0.000 seam at Y=704m!
    road_u8[0, :] = paint[SIDE - 1, 0::2, 0]
    hdr = struct.pack(
        "<4sIiiiiiiiff",
        b"FPL1", 1, PL_X0, PL_Y0, PL_SX, PL_SY, PL_STEP, PL_GW, PL_GH,
        -4000.0, 116000.0,
    )
    with (ter_dir / "plains.bin").open("wb") as fh:
        fh.write(hdr)
        fh.write(z_pl_i16.tobytes())
        fh.write(road_u8.tobytes())
        fh.write(open_u8.tobytes())
    print(f"[TERRAIN] Wrote plains.bin: {PL_GW}x{PL_GH} ({PL_SX}x{PL_SY}m @ {PL_STEP}m), "
          f"Z in [{z_pl_m.min():.1f}..{z_pl_m.max():.1f}]m, open_meadow={100.0 * float((open_w > 0.5).mean()):.1f}%")

    # 2) Resample all 4 EastBridge R48 road shader fields from (768, 680) -> (768, 936) (Y in [24..960] m!)
    #    Preserves Village/Quarry/Lumber/EastBridge west of Y=676 m verbatim & paints identical R48 road to Y=922 m!
    if rm_dir.is_dir() and (eb_root / "RoadMix/T_RoadMixField.png").is_file():
        OLD_ORIGIN = (-544.0, 24.0)
        OLD_SIZE = (768.0, 680.0)
        NEW_ORIGIN = (-544.0, 24.0)
        NEW_SIZE = (768.0, 936.0)

        def resample_eb_to_plains(old_arr: np.ndarray, fill_val):
            oh, ow = old_arr.shape[:2]
            wy_n = NEW_ORIGIN[1] + (np.arange(oh, dtype=np.float32) + 0.5) * (NEW_SIZE[1] / oh)
            oy_f = (wy_n - OLD_ORIGIN[1]) / OLD_SIZE[1] * oh - 0.5
            valid_y = (oy_f >= -0.5) & (oy_f <= oh - 0.5)
            oy_c = np.clip(oy_f, 0.0, oh - 1.0)
            y0 = np.floor(oy_c).astype(np.int32)
            y1 = np.minimum(oh - 1, y0 + 1)
            fy = (oy_c - y0).astype(np.float32)
            if old_arr.ndim == 2:
                out = np.full((oh, ow), fill_val, dtype=np.uint8)
                blended = old_arr[y0, :].astype(np.float32) * (1.0 - fy[:, None]) + old_arr[y1, :].astype(np.float32) * fy[:, None]
                out[valid_y, :] = np.rint(blended[valid_y, :]).clip(0, 255).astype(np.uint8)
                return out
            out = np.empty((oh, ow, old_arr.shape[2]), dtype=np.uint8)
            out[:, :, :] = np.array(fill_val, dtype=np.uint8)
            blended = old_arr[y0, :, :].astype(np.float32) * (1.0 - fy[:, None, None]) + old_arr[y1, :, :].astype(np.float32) * fy[:, None, None]
            out[valid_y, :, :] = np.rint(blended[valid_y, :, :]).clip(0, 255).astype(np.uint8)
            return out

        eb_wear = np.asarray(Image.open(eb_root / "RoadMix/T_RoadWearField.png").convert("RGBA"))
        eb_mix  = np.asarray(Image.open(eb_root / "RoadMix/T_RoadMixField.png").convert("RGBA"))
        eb_trk  = np.asarray(Image.open(eb_root / "RoadMix/T_TrackFrames.png").convert("RGBA"))
        eb_leaf = np.asarray(Image.open(eb_root / "RoadMix/Leaves/T_ShoulderLeafField.png").convert("L"))

        wear_im = resample_eb_to_plains(eb_wear, (0, 0, 0, 128))
        mix_im  = resample_eb_to_plains(eb_mix,  (0, 0, 0, 128))
        trk_im  = resample_eb_to_plains(eb_trk,  (0, 128, 128, 0))
        leaf_im = resample_eb_to_plains(eb_leaf, 0)

        trail_end_s = float(trail_s[-1])

        # A) Paint unified road Y in [676..930] m into T_RoadWearField (1024x1024)
        wh, ww = wear_im.shape[:2]
        wy_i, wx_i = np.indices((wh, ww), dtype=np.float32)
        wx_w = NEW_ORIGIN[0] + (wx_i + 0.5) * (NEW_SIZE[0] / ww)
        wy_w = NEW_ORIGIN[1] + (wy_i + 0.5) * (NEW_SIZE[1] / wh)
        w_roi = (wy_w >= 676.0) & (wy_w <= 936.0) & (wx_w >= -12.0) & (wx_w <= 75.0)
        if w_roi.any():
            ry_w, rx_w = np.where(w_roi)
            px_w, py_w = wx_w[ry_w, rx_w], wy_w[ry_w, rx_w]
            dw, latw, sw, _, _, _, _ = road_coords(trail_pts, trail_s, t_tang, t_curv, px_w, py_w)
            w_rad = 2.15 + 0.32 * np.sin(sw * 0.14 + np.sign(latw) * 1.3) + 0.18 * np.sin(0.41 * px_w + 0.21 * py_w)
            cap_w = smooth(676.0, 682.0, py_w) * (1.0 - smooth(trail_end_s - 18.0, trail_end_s, sw))
            wv = (1.0 - smooth(w_rad - 0.55, w_rad + 1.30, dw)) * cap_w
            macro_w = np.clip(0.5 + 0.25 * np.sin(px_w * 0.113 + py_w * 0.074) + 0.15 * np.sin(py_w * 0.29 - px_w * 0.09), 0.0, 1.0)
            wear_im[ry_w, rx_w, 0] = np.maximum(wear_im[ry_w, rx_w, 0], np.rint(wv * 255.0).clip(0, 255).astype("u1"))
            wear_im[ry_w, rx_w, 3] = np.where(wv > 0.02, np.rint(macro_w * 255.0).clip(0, 255).astype("u1"), wear_im[ry_w, rx_w, 3])
        Image.fromarray(wear_im).save(rm_dir / "T_RoadWearField.png")

        # B) Paint unified Forest R48 Road Y in [676..936] m into T_RoadMixField, T_TrackFrames & T_ShoulderLeafField
        fh, fw = mix_im.shape[:2]
        dx_f, dy_f = NEW_SIZE[0] / fw, NEW_SIZE[1] / fh
        fx0 = max(0, int(math.floor((-12.0 - NEW_ORIGIN[0]) / dx_f)))
        fx1 = min(fw, int(math.ceil((75.0 - NEW_ORIGIN[0]) / dx_f)))
        fy0 = max(0, int(math.floor((676.0 - NEW_ORIGIN[1]) / dy_f)))
        fy1 = min(fh, int(math.ceil((936.0 - NEW_ORIGIN[1]) / dy_f)))
        gy_f, gx_f = np.indices((fy1 - fy0, fx1 - fx0), dtype=np.float32)
        fx = NEW_ORIGIN[0] + (gx_f + fx0 + 0.5) * dx_f
        fy = NEW_ORIGIN[1] + (gy_f + fy0 + 0.5) * dy_f
        df, latf, sf, txf, tyf, _, _ = road_coords(trail_pts, trail_s, t_tang, t_curv, fx, fy)
        cap_c = smooth(676.0, 682.5, fy) * (1.0 - smooth(trail_end_s - 18.0, trail_end_s, sf))
        nf_m = warped_noise(rng, fx, fy, 18.0, 4.0, ((26.0, 0.52), (11.0, 0.32), (4.5, 0.16)))
        nf_el = warped_noise(rng, fx, fy, 9.0, 2.2, ((13.0, 0.45), (5.2, 0.35), (1.9, 0.20)))
        nf_er = warped_noise(rng, fx + 31.7, fy - 19.3, 9.5, 2.3, ((12.0, 0.45), (4.8, 0.35), (1.8, 0.20)))
        nf_r = warped_noise(rng, fx, fy, 7.5, 1.8, ((16.0, 0.42), (6.0, 0.36), (2.1, 0.22)))
        nf_d = fbm_field(rng, fx, fy, [(3.2, 0.55), (1.2, 0.45)])
        rw_f = 3.10 + 0.42 * np.where(latf >= 0.0, nf_el, nf_er)
        band_c = (1.0 - smooth(rw_f - 0.35, rw_f + 1.75 + 0.42 * nf_d, df)) * cap_c
        rut_c = np.clip((np.exp(-((latf - 0.80) / 0.36) ** 2) + np.exp(-((latf + 0.80) / 0.36) ** 2))
                        * np.clip(0.72 + 0.30 * nf_r, 0.25, 1.0) * (1.0 - smooth(2.2, 3.2, df)) * cap_c, 0.0, 1.0)
        grav_c = np.clip((0.22 + 0.16 * np.clip(nf_m, 0.0, 1.0)) * band_c, 0.0, 1.0)
        # Taper fallen woodland roots & dead leaves gently as road enters open meadow while preserving mud, ruts & gravel!
        wood_shld_fade = 1.0 - 0.55 * smooth(740.0, 860.0, fy)
        roots_c = np.clip(smooth(rw_f - 1.4, rw_f - 0.1, df) * (1.0 - smooth(rw_f + 0.7, rw_f + 2.6, df)) * cap_c * 0.55 * wood_shld_fade, 0.0, 1.0)
        moist_c = np.clip((0.40 * rut_c + 0.24 * np.clip(-nf_m, 0.0, 1.0)) * band_c, 0.0, 0.82)
        leaf_c = np.clip(smooth(1.7, 3.0, df) * (1.0 - smooth(4.5, 7.5, df)) * cap_c * (0.55 + 0.42 * nf_er) * wood_shld_fade, 0.0, 1.0)

        smix = mix_im[fy0:fy1, fx0:fx1]
        smix[:, :, 0] = np.maximum(smix[:, :, 0], np.rint(band_c * 255.0).clip(0, 255).astype("u1"))
        smix[:, :, 1] = np.maximum(smix[:, :, 1], np.rint(grav_c * 255.0).clip(0, 255).astype("u1"))
        smix[:, :, 2] = np.maximum(smix[:, :, 2], np.rint(roots_c * 255.0).clip(0, 255).astype("u1"))
        macro_a = np.clip(0.52 + 0.34 * np.clip(nf_m, -1.0, 1.0), 0.20, 0.88)
        smix[:, :, 3] = np.where(band_c > 0.05, np.rint(macro_a * 255.0).clip(0, 255).astype("u1"), smix[:, :, 3])
        mix_im[fy0:fy1, fx0:fx1] = smix

        strk = trk_im[fy0:fy1, fx0:fx1]
        upd_c = band_c > 0.05
        strk[:, :, 0] = np.maximum(strk[:, :, 0], np.rint(rut_c * 255.0).clip(0, 255).astype("u1"))
        strk[:, :, 1] = np.where(upd_c, np.rint((txf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 1])
        strk[:, :, 2] = np.where(upd_c, np.rint((tyf * 0.5 + 0.5) * 255.0).clip(0, 255).astype("u1"), strk[:, :, 2])
        strk[:, :, 3] = np.maximum(strk[:, :, 3], np.rint(moist_c * 255.0).clip(0, 255).astype("u1"))
        trk_im[fy0:fy1, fx0:fx1] = strk

        leaf_im[fy0:fy1, fx0:fx1] = np.maximum(leaf_im[fy0:fy1, fx0:fx1], np.rint(leaf_c * 255.0).clip(0, 255).astype("u1"))
        (rm_dir / "Leaves").mkdir(parents=True, exist_ok=True)
        Image.fromarray(mix_im).save(rm_dir / "T_RoadMixField.png")
        Image.fromarray(trk_im).save(rm_dir / "T_TrackFrames.png")
        Image.fromarray(leaf_im).save(rm_dir / "Leaves/T_ShoulderLeafField.png")
        print("[ROAD-UNIFY] Expanded all 4 R48 Forest Road fields to (768x936) & painted unbroken road Y=676..922m!")

    # 3) Clear ALL residual Hills near_grass.u8 & meadow-fine.f32 on the Y in [674..704]m road connector!
    ng_p = ter_dir / "Grass/near_grass.u8"
    ng_cleared_conn = 0
    if ng_p.is_file():
        ng = np.fromfile(ng_p, "u1").reshape(TILES, TILES, ROWS, COLS).copy()
        col_n = np.tile(np.arange(COLS), ROWS)
        row_n = np.repeat(np.arange(ROWS), COLS)
        for tj in range(int((672 - SOUTH) // CELL), TILES):
            for ti in range(int((26 - WEST) // CELL), int((76 - WEST) // CELL) + 1):
                if not (0 <= ti < TILES and 0 <= tj < TILES):
                    continue
                tile = ng[tj, ti]
                if not np.any(tile):
                    continue
                base_id = (tj * TILES + ti) * ROWS * COLS
                ids_n = np.arange(base_id, base_id + ROWS * COLS, dtype="u4")
                hn = site_hash(ids_n)
                gxn = WEST + ti * CELL + (col_n + 0.25 + 0.5 * (row_n % 2) + ((hn & 255) / 255.0 - 0.5) * 0.20) * (CELL / COLS)
                gyn = SOUTH + tj * CELL + (row_n + 0.5 + (((hn >> 8) & 255) / 255.0 - 0.5) * 0.20) * (CELL / ROWS)
                dn = trail_tree.query(np.column_stack((gxn, gyn)))[0]
                bad = ((gyn >= 674.0) & (dn < 4.1)).reshape(ROWS, COLS)
                ng_cleared_conn += int(np.sum((tile > 0) & bad))
                tile[bad] = 0
                ng[tj, ti] = tile
        ng.tofile(ng_p)
        print(f"[NEAR-GRASS] Cleared {ng_cleared_conn} forest grass blades on Y=674..704m roadbed!")
    mf_p = ter_dir / "meadow-fine.f32"
    if mf_p.is_file():
        fine = np.fromfile(mf_p, "<f4").reshape(-1, 8)
        fxm, fym = fine[:, 0] * 0.01, fine[:, 1] * 0.01
        dfm = trail_tree.query(np.column_stack((fxm, fym)))[0]
        keep_mf = ~((fym >= 674.0) & (dfm < 4.1))
        fine[keep_mf].tofile(mf_p)
        print(f"[MEADOW-FINE] Cleared {int((~keep_mf).sum())} fine meadow clumps on Y=674..704m roadbed!")

    # 4) Extend Forest Road PCG (`Themes/RoadLandscape/planting.bin`) seamlessly along Y=684..918 m!
    #    Uses 100% authentic R48b Forest Road PCG assets (pebbles, verge/crown grass, granite stones, mossy boulders,
    #    natural stumps/branches/ferns near woodland edge, Normandy shrubs — ZERO fences, ZERO clutter!)
    r48_root = eb_root.parent / "RoadUpgrade-R48"
    rock_cat_p = eb_root.parent / "VillageFlora-R20/rock-pool.json"
    road_pcg_added_plains = 0
    if (road_dir / "planting.bin").is_file() and (r48_root / "road-asset-catalog.json").is_file() and rock_cat_p.is_file():
        r_rec = np.fromfile(road_dir / "planting.bin", POINT)
        r_palette = (road_dir / "reference-meshes.txt").read_text(encoding="utf-8-sig").splitlines()
        r_cat = json.loads((r48_root / "road-asset-catalog.json").read_text(encoding="utf-8"))
        gran_all = json.loads(rock_cat_p.read_text(encoding="utf-8-sig"))
        gran_sm = [g for g in gran_all if g["width_cm"] <= 34.0]
        gran_md = [g for g in gran_all if 34.0 < g["width_cm"] <= 95.0]
        r_by_role = {}
        for row in r_cat:
            r_by_role.setdefault(row["role"], []).append(row)

        def r_slot_of(mp: str) -> int:
            if mp in r_palette:
                return 16 + r_palette.index(mp)
            r_palette.append(mp)
            return 16 + len(r_palette) - 1

        r_stumps = r_by_role.get("stump", []) or r_by_role.get("wood_stump", [])
        r_branches = r_by_role.get("branch", []) or r_by_role.get("wood_branch", [])
        r_boulders = r_by_role.get("rock_boulder", [])
        r_sm_rock = r_by_role.get("rock_small", [])
        r_pebbles = [r["mesh"] for r in r_sm_rock] + [g["mesh"] for g in gran_sm[:8]]
        r_crown = r_by_role.get("fol_crown_grass", []) + r_by_role.get("fol_tuft_grass", []) + r_by_role.get("fol_clover", []) + r_by_role.get("fol_weed", [])
        r_verge = r_by_role.get("fol_dry_grass", []) + r_by_role.get("fol_wild_grass", []) + r_by_role.get("fol_tuft_grass", []) + r_by_role.get("fol_weed", []) + r_by_role.get("fol_clover", [])
        r_ferns = r_by_role.get("fol_fern", [])

        r_solid = []
        def r_solid_free(x, y, rad):
            for ox, oy, orad in r_solid:
                if math.hypot(x - ox, y - oy) < rad + orad + 0.20:
                    return False
            return True

        def r_road_at(s):
            j = min(int(np.searchsorted(trail_s, s)), len(trail_pts) - 1)
            p = trail_pts[j]
            t = t_tang[j]
            left = np.array([-t[1], t[0]], dtype=np.float64)
            return p, t, left

        def r_ok(x, y, min_road=2.0):
            if y < 684.5 or y > 916.0:
                return False
            if float(trail_tree.query([x, y])[0]) < min_road:
                return False
            if y >= 704.0 and float(sample_pl(pond_sdf_m, np.array([x], dtype=np.float32), np.array([y], dtype=np.float32))[0]) < 4.5:
                return False
            return True

        r_added = []
        def r_emit(x, y, yaw, sc, mp, solid_rad=0.0):
            r_added.append((float(x * 100.0), float(y * 100.0), float(yaw), float(sc), r_slot_of(mp)))
            if solid_rad > 0.0:
                r_solid.append((x, y, solid_rad))

        s_start_pl = float(trail_s[int(np.searchsorted(trail_pts[:, 1], 685.0))])
        s_end_pl = float(trail_s[-1]) - 8.0

        # Pebbles & crushed shoulder stones along the entire Forest->Plains road (Y=685..916m)
        s_at = s_start_pl
        while s_at < s_end_pl:
            p0, _, left0 = r_road_at(s_at)
            for side in (-1.0, 1.0):
                c_pt = p0 + side * left0 * float(rng.uniform(2.1, 4.3))
                cx, cy = float(c_pt[0]), float(c_pt[1])
                if r_ok(cx, cy, min_road=1.85) and r_pebbles:
                    for _ in range(int(rng.integers(2, 6))):
                        ang = float(rng.uniform(0, 2 * math.pi))
                        rad = float(rng.uniform(0.10, 0.90))
                        px, py = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                        if r_ok(px, py, min_road=1.75):
                            mp = r_pebbles[int(rng.integers(len(r_pebbles)))]
                            sc = float(rng.uniform(0.55, 1.18)) if "/RoadUpgrade/" in mp else float(rng.uniform(0.35, 0.68))
                            r_emit(px, py, float(rng.uniform(-180, 180)), sc, mp)
            s_at += float(rng.uniform(4.4, 8.2))

        # Subtle center-crown grass tufts between wagon ruts (exact R48 Forest Road signature!)
        s_at = s_start_pl + 2.0
        while s_at < s_end_pl:
            p0, _, left0 = r_road_at(s_at)
            if r_crown and rng.random() < 0.58:
                for _ in range(int(rng.integers(2, 4))):
                    sj = min(s_end_pl, max(s_start_pl, s_at + float(rng.uniform(-1.2, 1.2))))
                    pj, _, lj = r_road_at(sj)
                    pt = pj + lj * float(rng.uniform(-0.30, 0.30))
                    x, y = float(pt[0]), float(pt[1])
                    if r_ok(x, y, min_road=0.0):
                        it = r_crown[int(rng.integers(len(r_crown)))]
                        r_emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.62, 0.92)), it["mesh"])
            s_at += float(rng.uniform(4.2, 7.8))

        # Verge grass, roadside ferns (woodland transition) & natural shrubs
        s_at = s_start_pl
        while s_at < s_end_pl:
            p0, _, left0 = r_road_at(s_at)
            wood_p = float(1.0 - smooth(730.0, 845.0, float(p0[1])))
            for side in (-1.0, 1.0):
                pt = p0 + side * left0 * float(rng.uniform(2.4, 4.8))
                x, y = float(pt[0]), float(pt[1])
                if r_ok(x, y, min_road=2.20) and r_verge:
                    it = r_verge[int(rng.integers(len(r_verge)))]
                    for _ in range(int(rng.integers(2, 4))):
                        px = x + float(rng.uniform(-0.85, 0.85))
                        py = y + float(rng.uniform(-0.85, 0.85))
                        if r_ok(px, py, min_road=2.10):
                            r_emit(px, py, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.12)), it["mesh"])
                if r_ferns and rng.random() < (0.48 * wood_p + 0.08):
                    fp = p0 + side * left0 * float(rng.uniform(3.8, 8.2))
                    if r_ok(float(fp[0]), float(fp[1]), min_road=3.5):
                        fn_it = r_ferns[int(rng.integers(len(r_ferns)))]
                        r_emit(float(fp[0]), float(fp[1]), float(rng.uniform(-180, 180)), float(rng.uniform(0.75, 1.18)), fn_it["mesh"])
                if rng.random() < (0.14 * wood_p + 0.06):
                    sp = p0 + side * left0 * float(rng.uniform(4.6, 9.6))
                    sx_p, sy_p = float(sp[0]), float(sp[1])
                    if r_ok(sx_p, sy_p, min_road=4.3) and r_solid_free(sx_p, sy_p, 0.70):
                        sh_m = COURTYARD_SHRUBS[int(rng.integers(len(COURTYARD_SHRUBS)))]
                        r_emit(sx_p, sy_p, float(rng.uniform(-180, 180)), float(rng.uniform(0.76, 1.12)), sh_m, solid_rad=0.65)
            s_at += float(rng.uniform(3.8, 6.8))

        # Roadside granite boulders, weathered stones, and woodland-edge stumps/branches
        s_at = s_start_pl + 4.0
        while s_at < s_end_pl:
            p0, _, left0 = r_road_at(s_at)
            wood_p = float(1.0 - smooth(725.0, 830.0, float(p0[1])))
            side = float(rng.choice([-1.0, 1.0]))
            pt = p0 + side * left0 * float(rng.uniform(4.1, 9.8))
            x, y = float(pt[0]), float(pt[1])
            if r_ok(x, y, min_road=3.8) and r_solid_free(x, y, 0.85):
                if r_boulders and rng.random() < 0.48:
                    rk = r_boulders[int(rng.integers(len(r_boulders)))]
                    sc = float(rng.uniform(0.32, 0.64))
                    r_emit(x, y, float(rng.uniform(-180, 180)), sc, rk["mesh"], solid_rad=0.75 * sc)
                elif gran_md:
                    gm = gran_md[int(rng.integers(len(gran_md)))]
                    sc = float(rng.uniform(0.55, 0.95))
                    r_emit(x, y, float(rng.uniform(-180, 180)), sc, gm["mesh"], solid_rad=0.55 * sc)
            if wood_p > 0.12 and rng.random() < (0.45 * wood_p) and r_stumps:
                pt2 = p0 - side * left0 * float(rng.uniform(4.5, 9.8))
                x2, y2 = float(pt2[0]), float(pt2[1])
                if r_ok(x2, y2, min_road=4.2) and r_solid_free(x2, y2, 0.90):
                    st = r_stumps[int(rng.integers(len(r_stumps)))]
                    sc = float(rng.uniform(0.46, 0.68)) if st["size_cm"][2] > 180.0 else float(rng.uniform(0.76, 1.08))
                    r_emit(x2, y2, float(rng.uniform(-180, 180)), sc, st["mesh"], solid_rad=0.85)
            if wood_p > 0.10 and rng.random() < (0.55 * wood_p) and r_branches:
                pt3 = p0 + side * left0 * float(rng.uniform(3.2, 8.2))
                x3, y3 = float(pt3[0]), float(pt3[1])
                if r_ok(x3, y3, min_road=2.9) and r_solid_free(x3, y3, 0.45):
                    br = r_branches[int(rng.integers(len(r_branches)))]
                    r_emit(x3, y3, float(rng.uniform(-180, 180)), float(rng.uniform(0.68, 1.08)), br["mesh"], solid_rad=0.40)
            s_at += float(rng.uniform(8.5, 15.5))

        if r_added:
            # Remove any stale points with Y > 684.5 from prior runs before appending cleanly
            r_keep = (r_rec["y"] * 0.01) <= 684.5
            r_merged = np.concatenate([r_rec[r_keep], np.array(r_added, dtype=POINT)])
            r_merged.tofile(road_dir / "planting.bin")
            (road_dir / "reference-meshes.txt").write_text("\n".join(r_palette) + "\n", encoding="utf-8")
            road_pcg_added_plains = len(r_added)
            print(f"[ROAD-PCG] Extended Forest RoadLandscape PCG into Plains (Y=685..916m): +{road_pcg_added_plains} pts (total={len(r_merged)})!")

    # Organic natural-intrusion T_ContinuousMeadowField.png across Y in [596..704] m (ZERO straight Y=704m border!)
    # Matches ForestVillagePlains::PlainsOpenWeight & plains_meadow_blend.ush identically, suppressing roadbed cleanly!
    cm_im = np.asarray(Image.open(ter_dir / "T_ContinuousMeadowField.png").convert("RGBA"), dtype=np.float32) / 255.0
    iy_cm, ix_cm = np.indices((1024, 1024), dtype=np.float32)
    wx_cm = WEST + ix_cm + 0.5
    wy_cm = SOUTH + iy_cm + 0.5
    intr_cm = plains_intrusion_w(wx_cm[918:, :], wy_cm[918:, :])
    east_open_sub = smooth(596.0, 622.0, wy_cm[918:, :]) * smooth(-285.0, -200.0, wx_cm[918:, :]) * intr_cm
    b_d_cm = b_tree.query(np.column_stack((wx_cm[918:, :].ravel(), wy_cm[918:, :].ravel())))[0].reshape(106, 1024)
    t_d_cm = trail_tree.query(np.column_stack((wx_cm[918:, :].ravel(), wy_cm[918:, :].ravel())))[0].reshape(106, 1024)
    rd_cm = np.minimum(b_d_cm, t_d_cm)
    eo_sub = east_open_sub * smooth(3.0, 6.2, rd_cm)
    sd_sub = shore_sdf_vec(wx_cm[918:, :], wy_cm[918:, :])
    eo_sub *= smooth(2.0, 6.5, sd_sub)
    # Suppress meadow grass completely on the extended Y=674..704m roadbed (matches Y<674m cmR=0!)
    road_sup = (1.0 - smooth(2.6, 4.6, t_d_cm)) * smooth(674.0, 681.0, wy_cm[918:, :])
    cm_im[918:, :, 0] = np.maximum(cm_im[918:, :, 0], eo_sub * 0.94) * (1.0 - road_sup)
    cm_im[918:, :, 2] = np.clip(cm_im[918:, :, 2] + eo_sub * 0.28, 0.0, 1.0)
    Image.fromarray(np.rint(cm_im * 255.0).clip(0, 255).astype(np.uint8)).save(ter_dir / "T_ContinuousMeadowField.png")

    # =========================================================================
    # 6) BUILD STREAMING HIGH-GRASSLAND LATTICE MASK (`plains_grass.u8`)
    #    64x71 cells (16m each, X in [-624..+400], Y in [592..1728]), 42x46 sites/cell!
    #    Uses 100% SYMMETRIC unified road clearance & organic ecotone across Y=704m (ZERO straight grass cut!)
    # =========================================================================
    mask = np.zeros((PG_TY, PG_TX, PG_ROWS, PG_COLS), dtype=np.uint8)
    col_g = np.tile(np.arange(PG_COLS, dtype=np.float32), PG_ROWS)
    row_g = np.repeat(np.arange(PG_ROWS, dtype=np.float32), PG_COLS)
    step_c = float(PG_CELL_M) / float(PG_COLS)
    step_r = float(PG_CELL_M) / float(PG_ROWS)

    slot_counts = np.zeros(16, dtype=np.int64)
    active_tiles = 0

    for ty in range(PG_TY):
        y_cell0 = PG_ORIGIN_Y + ty * PG_CELL_M
        for tx in range(PG_TX):
            x_cell0 = PG_ORIGIN_X + tx * PG_CELL_M
            # Skip lake south-east corner inside Y < 704 & X < -265!
            if y_cell0 + PG_CELL_M <= 704 and x_cell0 + PG_CELL_M < -265:
                continue

            base_id = (ty * PG_TX + tx) * PG_PER_TILE
            ids = np.arange(base_id, base_id + PG_PER_TILE, dtype=np.uint32)
            h = plains_site_hash(ids)
            jx = ((h & 255).astype(np.float32) / 255.0 - 0.5) * 0.42
            jy = (((h >> 8) & 255).astype(np.float32) / 255.0 - 0.5) * 0.42
            wx_p = x_cell0 + (col_g + 0.25 + 0.5 * (row_g.astype(np.int32) & 1) + jx) * step_c
            wy_p = y_cell0 + (row_g + 0.5 + jy) * step_r

            # Evaluate biome & pond fields at every grass/wildflower site!
            in_new = wy_p >= 704.0
            op_v = np.zeros(PG_PER_TILE, dtype=np.float32)
            yl_v = np.zeros(PG_PER_TILE, dtype=np.float32)
            wh_v = np.zeros(PG_PER_TILE, dtype=np.float32)
            bl_v = np.zeros(PG_PER_TILE, dtype=np.float32)
            rd_v = np.zeros(PG_PER_TILE, dtype=np.float32)
            ir_v = np.zeros(PG_PER_TILE, dtype=np.float32)
            ps_v = np.full(PG_PER_TILE, 99.0, dtype=np.float32)
            rk_v = np.zeros(PG_PER_TILE, dtype=np.float32)
            mv_v = np.full(PG_PER_TILE, 0.65, dtype=np.float32)

            # 100% unified road-bed clearance across BOTH sides of Y=704m (zero step or shoulder jump!)
            tr_v = np.zeros(PG_PER_TILE, dtype=np.float32)
            if y_cell0 <= 936 and (x_cell0 + PG_CELL_M >= -16) and (x_cell0 <= 86):
                xy_all = np.column_stack((wx_p, wy_p))
                bd_all = b_tree.query(xy_all)[0].astype(np.float32)
                td_all, ti_all = trail_tree.query(xy_all)
                td_all = td_all.astype(np.float32)
                tfade_all = 1.0 - smooth(float(trail_s[-1]) - 18.0, float(trail_s[-1]), trail_s[ti_all].astype(np.float32))
                rd_bridge = np.where(wy_p <= 686.0, bd_all, 99.0)
                rd_trail = np.where(tfade_all > 0.05, td_all, 99.0)
                rd_eff = np.minimum(rd_bridge, rd_trail)
                tr_v = (1.0 - smooth(2.90, 4.95, rd_eff)) * np.where(wy_p <= 686.0, 1.0, tfade_all)

            if np.any(in_new):
                xm_n, ym_n = wx_p[in_new], wy_p[in_new]
                intr_n = plains_intrusion_w(xm_n, ym_n)
                seam_n = intr_n * (1.0 - smooth(735.0, 835.0, ym_n)) + smooth(735.0, 835.0, ym_n)
                ecotone_mul = 0.28 + 0.72 * seam_n
                op_v[in_new] = sample_pl(open_w, xm_n, ym_n) * ecotone_mul
                yl_v[in_new] = sample_pl(yellow_w, xm_n, ym_n) * ecotone_mul
                wh_v[in_new] = sample_pl(white_w, xm_n, ym_n) * ecotone_mul
                bl_v[in_new] = sample_pl(blue_w, xm_n, ym_n) * ecotone_mul
                rd_v[in_new] = sample_pl(red_w, xm_n, ym_n) * ecotone_mul
                ir_v[in_new] = sample_pl(iris_w, xm_n, ym_n)
                ps_v[in_new] = sample_pl(pond_sdf_m, xm_n, ym_n)
                rk_v[in_new] = sample_pl(rock_w, xm_n, ym_n)
                mv_v[in_new] = sample_pl(n_macro_tint, xm_n, ym_n)

            if np.any(~in_new):
                xm_e, ym_e = wx_p[~in_new], wy_p[~in_new]
                sd_e = shore_sdf_vec(xm_e, ym_e)
                intr_e = plains_intrusion_w(xm_e, ym_e)
                # Matches Y >= 704m 1:1 (road clearance handled identically via unified tr_v!)
                ok_e = smooth(2.6, 7.5, sd_e) * smooth(-275.0, -185.0, xm_e) * smooth(594.0, 622.0, ym_e) * (0.28 + 0.72 * intr_e)
                op_v[~in_new] = ok_e * sample_pl(open_w, xm_e, np.full_like(ym_e, 704.0))
                yl_v[~in_new] = ok_e * 0.28 * smooth(635.0, 695.0, ym_e) * np.exp(-(((xm_e - 15.0) / 85.0) ** 2))
                wh_v[~in_new] = ok_e * 0.24 * smooth(640.0, 695.0, ym_e) * np.exp(-(((xm_e - 125.0) / 75.0) ** 2))
                bl_v[~in_new] = ok_e * 0.22 * smooth(645.0, 700.0, ym_e) * np.exp(-(((xm_e - 80.0) / 80.0) ** 2))
                rd_v[~in_new] = ok_e * 0.18 * smooth(645.0, 700.0, ym_e) * np.exp(-(((xm_e + 10.0) / 70.0) ** 2))

            # Clear grass/flowers on footpath, rock outcrops, POND WATER BASINS (ps_v < 0.25m -> 0 drowned grass!), and border rim
            pond_clear = smooth(0.25, 1.85, ps_v)
            border_fade = (
                smooth(-622.0, -614.0, wx_p)
                * (1.0 - smooth(392.0, 400.0, wx_p))
                * (1.0 - smooth(1718.0, 1728.0, wy_p))
            )
            valid_w = (1.0 - smooth(0.18, 0.45, tr_v)) * (1.0 - smooth(0.32, 0.65, rk_v)) * pond_clear * border_fade

            # Occupancy probability: ~98% on sunlit open meadow (~7.4 lush overlapping forest-grass clumps/m^2!),
            # ~70% grove margin, ~22% deep grove — completely eliminates bare ground gaps!
            occ_prob = np.where(op_v > 0.42, 0.98, np.where(op_v > 0.16, 0.70, 0.22)) * valid_w
            r0 = ((h >> 16) & 1023).astype(np.float32) / 1023.0
            r1 = ((h >> 26) & 63).astype(np.float32) / 63.0
            r2 = ((h >> 11) & 31).astype(np.float32) / 31.0
            alive = (r0 < occ_prob) & (valid_w > 0.08)
            if not np.any(alive):
                continue

            # 4-bit 15-Slot Assignment (1..15, where 0=empty):
            #   1: TallMeadowA    (elevated SM_RainforestGrassTall)
            #   2: TallMeadowB    (elevated SM_RainforestGrassSpreading)
            #   3: LushUnderstory (elevated SM_RainforestGrassLow)
            #   4: TallPrairieMid (mid-range SM_RainforestGrassTall out to 92 m, 1/6 density)
            #   5: FlGoldenrod    (Goldenrods - tall golden plumes!)
            #   6: FlButtercup    (Bermuda Buttercup - sunny yellow blooms!)
            #   7: FlRushDaffodil (Rush Daffodil - slender golden narcissus!)
            #   8: FlChamomile    (Tall Chamomile VarA - white-and-gold daisies!)
            #   9: FlSeaCampion   (Sea Campion - frothy white clusters!)
            #  10: FlWindflower   (White Windflower - graceful tall white blooms!)
            #  11: FlBlueLupin    (Blue Lupin - tall blue-violet spikes!)
            #  12: FlFieldPoppy   (Field Poppy - vivid scarlet-red poppies!)
            #  13: FlHerbRobert   (Herb Robert - rosy-pink wildflowers!)
            #  14: FlNativeViolet (Native Violet - deep purple edge/meadow blooms!)
            #  15: FlWallIris     (Wall Iris - dramatic pond-halo & moist swale blue-purple irises!)
            slot = np.zeros(PG_PER_TILE, dtype=np.uint8)
            fl_clear = (1.0 - smooth(0.01, 0.12, tr_v)) * smooth(0.8, 2.4, ps_v)

            # Organic multi-species flower budget (peaks ~26% in dense wildflower drifts, ~7% subtle multi-species meadow mix elsewhere)
            w_gold = np.clip(yl_v * 0.11 + 0.016 * op_v, 0.0, 0.12) * fl_clear
            w_wht  = np.clip(wh_v * 0.10 + 0.014 * op_v, 0.0, 0.11) * fl_clear
            w_blue = np.clip(bl_v * 0.11 + 0.014 * op_v, 0.0, 0.12) * fl_clear
            w_red  = np.clip(rd_v * 0.095 + 0.010 * op_v, 0.0, 0.10) * fl_clear
            w_iris = np.clip(ir_v * 0.18, 0.0, 0.18) * fl_clear
            # Cap total flower share per site at 28% so lush emerald forest grass ALWAYS remains dominant (>=72%)!
            fl_sum = w_gold + w_wht + w_blue + w_red + w_iris
            fl_scale = np.where(fl_sum > 0.28, 0.28 / np.maximum(fl_sum, 1e-5), 1.0)
            p_gold = w_gold * fl_scale
            p_wht  = w_wht  * fl_scale
            p_blue = w_blue * fl_scale
            p_red  = w_red  * fl_scale
            p_iris = w_iris * fl_scale

            # Sub-species selector inside each color guild using independent hash r2 -> rich 11-species diversity!
            s_gold = np.where(r2 < 0.42, 5, np.where(r2 < 0.74, 6, 7))     # Goldenrod / Buttercup / Rush Daffodil
            s_wht  = np.where(r2 < 0.42, 8, np.where(r2 < 0.72, 9, 10))    # Chamomile / Sea Campion / Windflower
            s_blue = np.where(r2 < 0.62, 11, 14)                           # Blue Lupin / Native Violet
            s_red  = np.where(r2 < 0.62, 12, 13)                           # Field Poppy / Herb Robert
            s_iris = np.full(PG_PER_TILE, 15, dtype=np.int32)              # Wall Iris

            c1 = p_iris
            c2 = c1 + p_blue
            c3 = c2 + p_red
            c4 = c3 + p_gold
            c5 = c4 + p_wht
            grass_rem = np.maximum(0.0, 1.0 - c5)

            is_mid = (ids % 6 == 0) & (op_v > 0.26) & (ps_v > 2.2)
            s_pick = np.where(
                is_mid,
                4,
                np.where(
                    r1 < c1,
                    s_iris,
                    np.where(
                        r1 < c2,
                        s_blue,
                        np.where(
                            r1 < c3,
                            s_red,
                            np.where(
                                r1 < c4,
                                s_gold,
                                np.where(
                                    r1 < c5,
                                    s_wht,
                                    np.where(
                                        r1 < c5 + grass_rem * 0.48,
                                        1,
                                        np.where(r1 < c5 + grass_rem * 0.80, 2, 3),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ).astype(np.uint8)
            slot[alive] = s_pick[alive]

            # 4-bit Height scale encoding (0..15): tall waist-to-chest billowing waves, stepping smoothly down along pond shore & trail!
            trail_edge_short = 1.0 - 0.58 * smooth(0.02, 0.25, tr_v)
            pond_edge_short  = 0.42 + 0.58 * smooth(0.4, 3.8, ps_v)
            east_bank_ramp   = 0.52 + 0.48 * smooth(602.0, 648.0, wy_p)
            h_norm = np.clip((0.48 + 0.42 * op_v + 0.14 * mv_v + 0.18 * (r1 - 0.5)) * trail_edge_short * pond_edge_short * east_bank_ramp, 0.08, 1.0)
            sc4 = np.rint(h_norm * 15.0).clip(0, 15).astype(np.uint8)

            packed = np.where(alive, (sc4 << 4) | slot, 0).astype(np.uint8)
            mask[ty, tx] = packed.reshape(PG_ROWS, PG_COLS)
            active_tiles += 1
            for k in range(1, 16):
                slot_counts[k] += int(np.sum(slot == k))

    (ter_dir / "plains_grass.u8").write_bytes(mask.tobytes())
    fl_total = int(slot_counts[5:16].sum())
    print(f"[PLAINS-GRASS] Wrote 15-slot plains_grass.u8: {PG_TX}x{PG_TY} tiles (active={active_tiles}), "
          f"total_sites={int(slot_counts.sum()):,} (flowers={fl_total:,}) | "
          f"Grass=[{slot_counts[1]:,},{slot_counts[2]:,},{slot_counts[3]:,},{slot_counts[4]:,}] | "
          f"Gold=[{slot_counts[5]:,},{slot_counts[6]:,},{slot_counts[7]:,}] "
          f"White=[{slot_counts[8]:,},{slot_counts[9]:,},{slot_counts[10]:,}] "
          f"Blue/Purp=[{slot_counts[11]:,},{slot_counts[14]:,},{slot_counts[15]:,}] "
          f"Red/Pink=[{slot_counts[12]:,},{slot_counts[13]:,}]")

    # =========================================================================
    # 7) GENERATE 4TH STANDALONE PCG THEME: `PlainsLandscape` (100% Photorealistic Megascans Broadleaf Groves!)
    #    Uses FULL-CROWN Field Black Alder (12.6m wide, 7 real LODs + Impostor!) + Hornbeam cores
    #    + 100% SUMMER-GREEN Megascans Common Hazel 01/02 (6..7.5m domes) & Black Alder Saplings & Dwarf Birch!
    #    ZERO square-card backdrop meshes & ZERO autumn-red bushes!
    # =========================================================================
    field_alder = "/Game/ForestPathStudy/VillageRegion/Plains/Trees/SM_PlainsFieldAlder.SM_PlainsFieldAlder"

    if asset_catalog_path and asset_catalog_path.is_file():
        cat = json.loads(asset_catalog_path.read_text(encoding="utf-8"))
        dwarf_meshes = [r["mesh"] for r in cat if r["role"] == "plains_dwarf_birch"]
        rock_meshes = [r["mesh"] for r in cat if r["category"] == "rock_outcrop"]
        lily_valley_meshes = [r["mesh"] for r in cat if r["role"] == "plains_fl_lily_valley"]
        pond_lily_meshes = [r["mesh"] for r in cat if r["category"] == "pond_lily"]
        pond_shore_meshes = [r["mesh"] for r in cat if r["category"] == "pond_shore"]
        far_grass_meshes = [r["mesh"] for r in cat if r["category"] == "far_grass_patch"]
        oak_meshes = [r["mesh"] for r in cat if r["role"] == "plains_tree_english_oak"]
        birch_meshes = [r["mesh"] for r in cat if r["role"] == "plains_tree_silver_birch"]
        willow_meshes = [r["mesh"] for r in cat if r["role"] == "plains_tree_goat_willow"]
        beach_rose_meshes = [r["mesh"] for r in cat if r["role"] == "plains_shrub_beach_rose"]
        rose_hip_meshes = [r["mesh"] for r in cat if r["role"] == "plains_shrub_rose_hip"]
        elder_bloom_meshes = [r["mesh"] for r in cat if r["role"] == "plains_shrub_elder_bloom"]
    else:
        dwarf_meshes = [
            "/Game/ForestPathStudy/VillageRegion/Plains/Shrubs/plains_dwarf_birch/xblnaabqx_tier_2/StaticMeshes/SM_xblnaabqx_VarA.SM_xblnaabqx_VarA",
            "/Game/ForestPathStudy/VillageRegion/Plains/Shrubs/plains_dwarf_birch/xblnaabqx_tier_2/StaticMeshes/SM_xblnaabqx_VarB.SM_xblnaabqx_VarB",
        ]
        rock_meshes = [
            "/Game/ForestPathStudy/VillageRegion/Plains/Rocks/plains_rock_granite/pjtsT_tier_2/StaticMeshes/pjtsT_tier_2.pjtsT_tier_2",
            "/Game/ForestPathStudy/VillageRegion/Plains/Rocks/plains_rock_lichen/rcjsg_tier_2/StaticMeshes/rcjsg_tier_2.rcjsg_tier_2",
        ]
        lily_valley_meshes = []
        pond_lily_meshes = []
        pond_shore_meshes = []
        far_grass_meshes = ["/Game/ForestPathStudy/VillageRegion/Plains/FarGrass/SM_PlainsFarGrassPatch.SM_PlainsFarGrassPatch"]
        oak_meshes = []
        birch_meshes = []
        willow_meshes = []
        beach_rose_meshes = []
        rose_hip_meshes = []
        elder_bloom_meshes = []
    pond_willow_meshes = [m for m in willow_meshes if "pondwillow" in m.lower()] or willow_meshes
    goat_willow_meshes = [m for m in willow_meshes if "goatwillow" in m.lower()] or willow_meshes
    flowering_rose_meshes = list(beach_rose_meshes) + list(rose_hip_meshes)

    # Zero-VRAM reused RiverLake pond-margin reeds, mossy shoreline stones & smooth pebbles!
    pond_reeds = [
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_giant_reed/sjllX_tier_2/StaticMeshes/SM_sjllX_VarA.SM_sjllX_VarA",
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_reed_grass/slBjG_tier_2/StaticMeshes/SM_slBjG_VarA.SM_slBjG_VarA",
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_swamp_grass/tefocd1r_tier_2/StaticMeshes/SM_tefocd1r_VarA.SM_tefocd1r_VarA",
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_sword_sedge/ueyoebmia_tier_2/StaticMeshes/SM_ueyoebmia_VarA.SM_ueyoebmia_VarA",
    ]
    pond_stones = [
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/shore_rock_shelf/wepoefs_tier_2/StaticMeshes/wepoefs_tier_2.wepoefs_tier_2",
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2.vgincgwmw_tier_2",
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2.uknmedo_tier_2",
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_pebbles_pack/ukhkbediw_tier_2/StaticMeshes/ukhkbediw_LOD0_TIER2_000.ukhkbediw_LOD0_TIER2_000",
    ]
    grove_ferns = [
        "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA.SM_xf5lebcqx_VarA",
        "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/seEoW/seEoW_tier_2/StaticMeshes/SM_seEoW_VarA.SM_seEoW_VarA",
    ]
    palette = (
        [field_alder] + list(oak_meshes) + list(birch_meshes) + list(willow_meshes)
        + list(SHORE_ALDERS) + list(dwarf_meshes) + list(beach_rose_meshes)
        + list(rose_hip_meshes) + list(elder_bloom_meshes) + list(rock_meshes)
        + grove_ferns + list(lily_valley_meshes) + list(pond_lily_meshes)
        + list(pond_shore_meshes) + list(far_grass_meshes) + pond_reeds + pond_stones
    )

    def slot_of(mp: str) -> int:
        if mp not in palette:
            palette.append(mp)
        return 16 + palette.index(mp)

    records = []
    stats = {}

    occ_bins = {}
    def is_free(x, y, rad):
        ix0, iy0 = int(math.floor((x - rad - 4.0) / 6.0)), int(math.floor((y - rad - 4.0) / 6.0))
        ix1, iy1 = int(math.floor((x + rad + 4.0) / 6.0)), int(math.floor((y + rad + 4.0) / 6.0))
        for bx in range(ix0, ix1 + 1):
            for by in range(iy0, iy1 + 1):
                for ox, oy, orad in occ_bins.get((bx, by), ()):
                    if math.hypot(x - ox, y - oy) < rad + orad:
                        return False
        return True

    def reserve(x, y, rad):
        occ_bins.setdefault((int(math.floor(x / 6.0)), int(math.floor(y / 6.0))), []).append((x, y, rad))

    def emit(x, y, yaw, sc, slot, tag, rad=0.0):
        records.append((float(x * 100.0), float(y * 100.0), float(yaw), float(sc), int(slot)))
        stats[tag] = stats.get(tag, 0) + 1
        if rad > 0.0:
            reserve(x, y, rad)

    def sample1(arr, x, y):
        return float(sample_pl(arr, np.array([x], dtype=np.float32), np.array([y], dtype=np.float32))[0])

    size_by_mesh = {}
    if asset_catalog_path and asset_catalog_path.is_file():
        for r in cat:
            if r.get("mesh") and r.get("size_cm"):
                size_by_mesh[r["mesh"]] = [float(v) * 0.01 for v in r["size_cm"]]  # meters

    def norm_scale(mp: str, target_h_m: float, lo: float, hi: float, use_xy: bool = False) -> float:
        sz = size_by_mesh.get(mp)
        if not sz:
            return float(rng.uniform(lo, hi))
        ref_m = (0.5 * (sz[0] + sz[1])) if use_xy else sz[2]
        base = target_h_m / max(0.35, ref_m)
        return float(np.clip(base * rng.uniform(lo, hi), 0.15, 3.5))

    # Smooth spatial species-dominance field so each of the 28 hero copses & horizon lobes has authentic
    # botanical species clustering (Oak-crowned groves, Silver Birch bright pockets, Field Alder domes, damp Willows)
    # rather than uniform random confetti!
    n_species_grove = warped_noise(rng, px_g + 412.0, py_g - 285.0, 42.0, 12.0, ((165.0, 0.58), (74.0, 0.28), (34.0, 0.14)))
    n_bloom_colony  = warped_noise(rng, px_g - 310.0, py_g + 420.0, 22.0,  7.0, (( 68.0, 0.55), (28.0, 0.30), (14.0, 0.15)))

    # 7A) DENSE DIVERSIFIED BROADLEAF CANOPY GROVES & HORIZON WOODLAND BELTS!
    #     Broad-Crown English Oak + Silvery-White Silver Birch + Full-Crown Field Black Alder + Hornbeam + Swale Goat Willow!
    # Curated Foreground Hero Accents in iconic East-Bridge & central vista copses so silhouettes pop immediately!
    hero_canopy_accents = [
        # (x_m, y_m, kind, sc_mult) — carefully placed inside existing hero copses, clear of trail & ponds
        ( -15.0, 1020.0, "oak",   1.14),  # Iconic central vista island copse: majestic spreading English Oak!
        ( -24.0, 1026.0, "birch", 1.06),  # Paired gleaming white-barked Silver Birch beside central oak!
        ( -10.0, 1030.0, "birch", 0.96),
        ( 156.0,  796.0, "oak",   1.16),  # East-Bridge north-flanking hero grove: broad pasture oak + birch edge!
        ( 148.0,  788.0, "birch", 1.04),
        ( 152.0,  806.0, "birch", 0.98),
        ( -88.0,  808.0, "oak",   1.15),  # East-Bridge south-flanking hero grove: oak + twin silver birches!
        ( -78.0,  816.0, "birch", 1.08),
        ( -84.0,  824.0, "birch", 0.95),
        ( 134.0,  942.0, "oak",   1.12),  # Mid-north copse overlooking Mirror Meadow Pond!
        ( 128.0,  950.0, "birch", 1.05),
        (  56.0, 1126.0, "oak",   1.18),  # Mid-plain ridge broad-crown oak silhouette!
        (  64.0, 1136.0, "birch", 1.04),
        ( -58.0,  910.0, "birch", 1.05),  # Compact foreground birch accent copse!
        ( -66.0,  916.0, "oak",   1.06),
        (  82.0,  862.0, "oak",   1.08),  # Compact oak/birch pocket west of Mirror Meadow Pond!
    ]
    for hx_t, hy_t, hkind, hmul in hero_canopy_accents:
        if sample1(trail_w, hx_t, hy_t) > 0.04 or sample1(pond_sdf_m, hx_t, hy_t) < 3.6:
            continue
        if not is_free(hx_t, hy_t, 2.8):
            continue
        if hkind == "oak" and oak_meshes:
            mp = oak_meshes[int(rng.integers(len(oak_meshes)))]
            sc = norm_scale(mp, 14.8 * hmul, 0.96, 1.06)
            emit(hx_t, hy_t, float(rng.uniform(-180, 180)), sc, slot_of(mp), "EnglishOakCanopy", rad=3.2)
        elif hkind == "birch" and birch_meshes:
            mp = birch_meshes[int(rng.integers(len(birch_meshes)))]
            sc = norm_scale(mp, 13.8 * hmul, 0.95, 1.06)
            emit(hx_t, hy_t, float(rng.uniform(-180, 180)), sc, slot_of(mp), "SilverBirchCanopy", rad=2.6)

    tree_step = 5.8
    for y0 in np.arange(PL_Y0 + 6.0, PL_Y0 + PL_SY - 6.0, tree_step):
        for x0 in np.arange(PL_X0 + 6.0, PL_X0 + PL_SX - 6.0, tree_step):
            x = float(x0 + rng.uniform(-2.4, 2.4))
            y = float(y0 + rng.uniform(-2.4, 2.4))
            gw = sample1(grove_w, x, y)
            if gw < 0.42:
                continue
            if sample1(trail_w, x, y) > 0.04:
                continue
            sl = sample1(slope_p, x, y)
            if sl > 0.65:
                continue
            core_t = max(0.0, min(1.0, (gw - 0.42) / 0.42))
            if rng.random() > (0.64 + 0.34 * core_t):
                continue
            min_r = 2.6 if core_t > 0.50 else 3.1
            if not is_free(x, y, min_r):
                continue

            sp_v = sample1(n_species_grove, x, y)
            ds1 = sample1(d_swale1, x, y)
            ds2 = sample1(d_swale2, x, y)
            in_damp_swale = (min(ds1, ds2) < 22.0)

            p_tr = rng.random()
            if oak_meshes and birch_meshes:
                # Ecological zoning:
                # - Sunlit grove margins & birch-dominant pockets -> Silvery-White Silver Birch (~22%)
                # - Upland/mid-plain broad crown anchors -> Broad-Crown English Oak (~28%)
                # - Damp drainage swales -> lush waterside Goat Willow (~4%)
                # - Deep lush canopy core -> Full-Crown Field Black Alder (~37%) & Hornbeam (~9%)
                birch_prob = (0.38 if sp_v > 0.20 else 0.14) + (0.14 if core_t < 0.38 else 0.0)
                oak_prob   = (0.42 if sp_v < -0.10 else 0.24) + (0.08 if core_t > 0.45 else 0.0)
                willow_prob = 0.24 if (in_damp_swale and goat_willow_meshes and core_t < 0.55) else 0.0
                if p_tr < willow_prob:
                    mp = goat_willow_meshes[int(rng.integers(len(goat_willow_meshes)))]
                    sc = norm_scale(mp, 8.8, 0.86, 1.16)
                    emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(mp), "SwaleGoatWillow", rad=min_r)
                elif p_tr < willow_prob + birch_prob:
                    mp = birch_meshes[int(rng.integers(len(birch_meshes)))]
                    sc = norm_scale(mp, 13.8 if core_t > 0.35 else 11.4, 0.84, 1.16)
                    emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(mp), "SilverBirchCanopy", rad=min_r)
                elif p_tr < willow_prob + birch_prob + oak_prob:
                    mp = oak_meshes[int(rng.integers(len(oak_meshes)))]
                    sc = norm_scale(mp, 15.2 if core_t > 0.42 else 12.2, 0.86, 1.22)
                    emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(mp), "EnglishOakCanopy", rad=min_r)
                elif p_tr < 0.91:
                    sc = float(rng.uniform(0.84, 1.40)) if core_t > 0.42 else float(rng.uniform(0.60, 0.96))
                    emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(field_alder), "FieldAlderCanopy", rad=min_r)
                else:
                    sc = float(rng.uniform(0.86, 1.24))
                    emit(x, y, float(rng.uniform(-180, 180)), sc, int(rng.integers(0, 2)), "HornbeamAccent", rad=min_r)
            else:
                if p_tr < 0.88:
                    sc = float(rng.uniform(0.84, 1.42)) if core_t > 0.42 else float(rng.uniform(0.60, 0.96))
                    emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(field_alder), "FieldAlderCanopy", rad=min_r)
                else:
                    sc = float(rng.uniform(0.86, 1.24))
                    emit(x, y, float(rng.uniform(-180, 180)), sc, int(rng.integers(0, 2)), "HornbeamAccent", rad=min_r)

    # 7B) LUSH GROUND-TO-CANOPY SUB-CANOPY DOMES (Megascans Common Hazel 01/02 = 6..7.5m spherical green domes!)
    sub_step = 5.8
    for y0 in np.arange(PL_Y0 + 6.0, PL_Y0 + PL_SY - 6.0, sub_step):
        for x0 in np.arange(PL_X0 + 6.0, PL_X0 + PL_SX - 6.0, sub_step):
            x = float(x0 + rng.uniform(-2.4, 2.4))
            y = float(y0 + rng.uniform(-2.4, 2.4))
            gw = sample1(grove_w, x, y)
            if not (0.24 <= gw <= 0.78):
                continue
            if sample1(trail_w, x, y) > 0.04 or sample1(slope_p, x, y) > 0.60:
                continue
            if rng.random() > 0.60:
                continue
            if not is_free(x, y, 1.8):
                continue
            slot = int(rng.integers(2, 4))  # Built-in Megascans Common Hazel 01/02!
            sc = float(rng.uniform(0.68, 1.18))
            emit(x, y, float(rng.uniform(-180, 180)), sc, slot, "HazelDomeSkirt", rad=1.7)

    # 7C) 100% SUMMER-GREEN PASTURE BUSHES + FLOWERING WOODLAND-EDGE SHRUBS (Wild Beach Rose, Rose Hip & White-Blooming Elderberry!)
    # Curated hero flowering woodland-edge thicket along the sunlit western rim of East-Bridge flanking copse (144..158, 784..810)!
    hero_edge_blooms = [
        (145.0, 792.0, "elder"),
        (143.5, 796.5, "beach_rose"),
        (146.5, 800.0, "rose_hip"),
        (149.0, 794.5, "elder"),
        (144.8, 803.2, "beach_rose"),
        (151.5, 799.0, "rose_hip"),
        (142.0, 790.0, "rose_hip"),
    ]
    for fx_b, fy_b, bkind in hero_edge_blooms:
        if not is_free(fx_b, fy_b, 1.0):
            continue
        if bkind == "elder" and elder_bloom_meshes:
            mp = elder_bloom_meshes[int(rng.integers(len(elder_bloom_meshes)))]
            emit(fx_b, fy_b, float(rng.uniform(-180, 180)), norm_scale(mp, 2.25, 0.92, 1.12), slot_of(mp), "ElderBloomShrub", rad=1.15)
        elif bkind == "beach_rose" and beach_rose_meshes:
            mp = beach_rose_meshes[int(rng.integers(len(beach_rose_meshes)))]
            emit(fx_b, fy_b, float(rng.uniform(-180, 180)), norm_scale(mp, 1.75, 0.90, 1.14), slot_of(mp), "BeachRoseShrub", rad=1.05)
        elif bkind == "rose_hip" and rose_hip_meshes:
            mp = rose_hip_meshes[int(rng.integers(len(rose_hip_meshes)))]
            emit(fx_b, fy_b, float(rng.uniform(-180, 180)), norm_scale(mp, 1.65, 0.90, 1.14), slot_of(mp), "RoseHipShrub", rad=1.0)

    shrub_step = 6.0
    for y0 in np.arange(PL_Y0 + 6.0, PL_Y0 + PL_SY - 6.0, shrub_step):
        for x0 in np.arange(PL_X0 + 6.0, PL_X0 + PL_SX - 6.0, shrub_step):
            x = float(x0 + rng.uniform(-2.5, 2.5))
            y = float(y0 + rng.uniform(-2.5, 2.5))
            gw = sample1(grove_w, x, y)
            if not (0.14 <= gw <= 0.46):
                continue
            if sample1(trail_w, x, y) > 0.05 or sample1(slope_p, x, y) > 0.56:
                continue
            if rng.random() > 0.56:
                continue
            if not is_free(x, y, 1.25):
                continue
            bv = sample1(n_bloom_colony, x, y)
            p_sh = rng.random()
            # Natural flowering colonies along sunlit woodland margins (~42% flowering shrubs: Wild Rose + White Elderberry!)
            if flowering_rose_meshes and elder_bloom_meshes and p_sh < (0.48 if bv > 0.05 else 0.34):
                if (bv > 0.12 and rng.random() < 0.65) or (bv <= 0.12 and rng.random() < 0.48):
                    # White-Blooming Elderberry bridging tall wildflowers up into tree skirts!
                    mp = elder_bloom_meshes[int(rng.integers(len(elder_bloom_meshes)))]
                    sc = norm_scale(mp, 2.15, 0.80, 1.24)
                    emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(mp), "ElderBloomShrub", rad=1.2)
                else:
                    # Pink-Blooming Wild Rose (60% dense Beach Rose mound, 40% arching Rose Hip canes!)
                    if beach_rose_meshes and (not rose_hip_meshes or rng.random() < 0.60):
                        mp = beach_rose_meshes[int(rng.integers(len(beach_rose_meshes)))]
                        sc = norm_scale(mp, 1.65, 0.82, 1.22)
                        emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(mp), "BeachRoseShrub", rad=1.1)
                    else:
                        mp = rose_hip_meshes[int(rng.integers(len(rose_hip_meshes)))]
                        sc = norm_scale(mp, 1.60, 0.82, 1.20)
                        emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(mp), "RoseHipShrub", rad=1.05)
            elif p_sh < 0.68:
                # Compact Common Hazel dome acting as lush rounded pasture bush (2.6..4.2m wide!)
                emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.38, 0.64)), int(rng.integers(2, 4)), "CompactHazelBush", rad=1.3)
            elif p_sh < 0.87:
                mp = SHORE_ALDERS[int(rng.integers(len(SHORE_ALDERS)))]
                sc = float(rng.uniform(1.05, 1.85))
                emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(mp), "AlderBush", rad=1.1)
            else:
                mp = dwarf_meshes[int(rng.integers(len(dwarf_meshes)))]
                sc = float(rng.uniform(1.05, 1.75))
                emit(x, y, float(rng.uniform(-180, 180)), sc, slot_of(mp), "DwarfBirchShrub", rad=1.1)

    # Curated Swale Accent Clusters (solitary broad-crown English Oak / Silver Birch / Field Alder / Swale Willow + flowering & green stepped bushes!)
    for k in range(38):
        sy = float(rng.uniform(PL_Y0 + 75.0, PL_Y0 + PL_SY - 110.0))
        if k % 2 == 0:
            sx = float(180.0 - 460.0 * smooth(0.0, 920.0, sy - PL_Y0) + 75.0 * math.sin((sy - PL_Y0) * 0.0085 + 0.5) + rng.uniform(-65.0, 65.0))
        else:
            sx = float(rng.uniform(PL_X0 + 95.0, PL_X0 + PL_SX - 95.0))
        if not (PL_X0 + 30.0 < sx < PL_X0 + PL_SX - 30.0):
            continue
        if sample1(grove_w, sx, sy) > 0.30 or sample1(trail_w, sx, sy) > 0.04 or sample1(pond_sdf_m, sx, sy) < 4.5:
            continue
        if not is_free(sx, sy, 3.5):
            continue
        if rng.random() < 0.62:
            p_sp = rng.random()
            if oak_meshes and p_sp < 0.42:
                mp_s = oak_meshes[int(rng.integers(len(oak_meshes)))]
                emit(sx, sy, float(rng.uniform(-180, 180)), norm_scale(mp_s, 14.5, 0.90, 1.18), slot_of(mp_s), "SpecimenEnglishOak", rad=3.2)
            elif birch_meshes and p_sp < 0.66:
                mp_s = birch_meshes[int(rng.integers(len(birch_meshes)))]
                emit(sx, sy, float(rng.uniform(-180, 180)), norm_scale(mp_s, 13.4, 0.88, 1.12), slot_of(mp_s), "SpecimenSilverBirch", rad=2.6)
                # Twin white-barked companion birch for picturesque meadow cluster!
                bx2, by2 = sx + float(rng.uniform(-2.6, 2.6)), sy + float(rng.uniform(-2.6, 2.6))
                if is_free(bx2, by2, 1.8):
                    mp_s2 = birch_meshes[int(rng.integers(len(birch_meshes)))]
                    emit(bx2, by2, float(rng.uniform(-180, 180)), norm_scale(mp_s2, 10.6, 0.88, 1.10), slot_of(mp_s2), "SpecimenSilverBirch", rad=2.0)
            elif willow_meshes and k % 2 == 0 and p_sp < 0.78:
                mp_s = willow_meshes[int(rng.integers(len(willow_meshes)))]
                emit(sx, sy, float(rng.uniform(-180, 180)), norm_scale(mp_s, 10.6, 0.88, 1.14), slot_of(mp_s), "SpecimenWillow", rad=2.8)
            else:
                emit(sx, sy, float(rng.uniform(-180, 180)), float(rng.uniform(0.75, 1.12)), slot_of(field_alder), "SpecimenFieldAlder", rad=3.0)
            emit(sx + float(rng.uniform(-2.2, 2.2)), sy + float(rng.uniform(-2.2, 2.2)), float(rng.uniform(-180, 180)), float(rng.uniform(0.55, 0.85)), int(rng.integers(2, 4)), "SpecimenSkirt", rad=1.2)
        n_b = int(rng.integers(3, 7))
        ang_drift = float(rng.uniform(0, 2 * math.pi))
        for bi in range(n_b):
            dist_b = 3.8 + bi * float(rng.uniform(3.0, 5.6))
            ang_b = ang_drift + float(rng.uniform(-0.42, 0.42))
            bx, by = sx + math.cos(ang_b) * dist_b, sy + math.sin(ang_b) * dist_b
            if (PL_X0 + 14.0 < bx < PL_X0 + PL_SX - 14.0) and (PL_Y0 + 14.0 < by < PL_Y0 + PL_SY - 14.0):
                if sample1(trail_w, bx, by) < 0.04 and sample1(pond_sdf_m, bx, by) > 2.5 and is_free(bx, by, 1.3):
                    p_sb = rng.random()
                    if elder_bloom_meshes and p_sb < 0.22:
                        mp = elder_bloom_meshes[int(rng.integers(len(elder_bloom_meshes)))]
                        emit(bx, by, float(rng.uniform(-180, 180)), norm_scale(mp, 2.05, 0.82, 1.18), slot_of(mp), "SwaleElderBloom", rad=1.15)
                    elif flowering_rose_meshes and p_sb < 0.42:
                        mp = flowering_rose_meshes[int(rng.integers(len(flowering_rose_meshes)))]
                        emit(bx, by, float(rng.uniform(-180, 180)), norm_scale(mp, 1.58, 0.82, 1.18), slot_of(mp), "SwaleWildRose", rad=1.05)
                    elif bi % 2 == 0:
                        emit(bx, by, float(rng.uniform(-180, 180)), float(rng.uniform(0.36, 0.62)), int(rng.integers(2, 4)), "SwaleGreenBush", rad=1.3)
                    else:
                        mp = SHORE_ALDERS[int(rng.integers(len(SHORE_ALDERS)))]
                        emit(bx, by, float(rng.uniform(-180, 180)), float(rng.uniform(1.15, 1.85)), slot_of(mp), "SwaleGreenBush", rad=1.1)

    # 7D) CLUSTERED PALE-GRAY PRAIRIE SLOPE ROCK OUTCROPS (3-5 grouped boulders on steeper grassy banks!)
    if rock_meshes:
        # Include one hero rocky hillside outcrop cluster along the southern slope vista (-215, 1145) for crisp inspection!
        hero_rocks = [(-215.0, 1145.0), (-245.0, 1170.0)]
        for hx_r, hy_r in hero_rocks:
            if is_free(hx_r, hy_r, 2.0):
                emit(hx_r, hy_r, float(rng.uniform(-180, 180)), 2.15, slot_of(rock_meshes[0]), "SlopeOutcropRock", rad=2.4)
                for _ in range(4):
                    ang_r = float(rng.uniform(0, 2 * math.pi))
                    rad_r = float(rng.uniform(2.2, 5.5))
                    rx, ry = hx_r + math.cos(ang_r) * rad_r, hy_r + math.sin(ang_r) * rad_r
                    if is_free(rx, ry, 1.0):
                        emit(rx, ry, float(rng.uniform(-180, 180)), float(rng.uniform(0.85, 1.65)), slot_of(rock_meshes[int(rng.integers(len(rock_meshes)))]), "SlopeOutcropRock", rad=1.1)
        rock_step = 20.0
        for y0 in np.arange(PL_Y0 + 60.0, PL_Y0 + PL_SY - 28.0, rock_step):
            for x0 in np.arange(PL_X0 + 28.0, PL_X0 + PL_SX - 28.0, rock_step):
                x = float(x0 + rng.uniform(-7.0, 7.0))
                y = float(y0 + rng.uniform(-7.0, 7.0))
                rw = sample1(rock_w, x, y)
                if rw < 0.25 or sample1(trail_w, x, y) > 0.04:
                    continue
                if rng.random() > (0.45 + 0.45 * rw):
                    continue
                if not is_free(x, y, 2.4):
                    continue
                mp0 = rock_meshes[int(rng.integers(len(rock_meshes)))]
                sc0 = float(rng.uniform(1.35, 2.45))
                emit(x, y, float(rng.uniform(-180, 180)), sc0, slot_of(mp0), "SlopeOutcropRock", rad=1.5 * sc0)
                for _ in range(int(rng.integers(2, 5))):
                    ang_r = float(rng.uniform(0, 2 * math.pi))
                    rad_r = float(rng.uniform(1.8, 5.2))
                    rx, ry = x + math.cos(ang_r) * rad_r, y + math.sin(ang_r) * rad_r
                    if (PL_X0 + 16.0 < rx < PL_X0 + PL_SX - 16.0) and (PL_Y0 + 16.0 < ry < PL_Y0 + PL_SY - 16.0):
                        if sample1(trail_w, rx, ry) < 0.04 and is_free(rx, ry, 1.1):
                            mp1 = rock_meshes[int(rng.integers(len(rock_meshes)))]
                            sc1 = float(rng.uniform(0.65, 1.45))
                            emit(rx, ry, float(rng.uniform(-180, 180)), sc1, slot_of(mp1), "SlopeOutcropRock", rad=0.9 * sc1)

    # 7E) SHADE FERNS & LILY-OF-THE-VALLEY STRICTLY UNDER DENSE GROVE CANOPIES (Species #12!)
    fern_step = 9.0
    for y0 in np.arange(PL_Y0 + 12.0, PL_Y0 + PL_SY - 12.0, fern_step):
        for x0 in np.arange(PL_X0 + 12.0, PL_X0 + PL_SX - 12.0, fern_step):
            x = float(x0 + rng.uniform(-3.8, 3.8))
            y = float(y0 + rng.uniform(-3.8, 3.8))
            if sample1(grove_w, x, y) < 0.56 or sample1(trail_w, x, y) > 0.02 or sample1(pond_sdf_m, x, y) < 2.2:
                continue
            if rng.random() > 0.36:
                continue
            if lily_valley_meshes and rng.random() < 0.42:
                mp = lily_valley_meshes[int(rng.integers(len(lily_valley_meshes)))]
                emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(1.15, 1.85)), slot_of(mp), "GroveLilyOfValley")
            else:
                mp = grove_ferns[int(rng.integers(len(grove_ferns)))]
                emit(x, y, float(rng.uniform(-180, 180)), float(rng.uniform(0.78, 1.25)), slot_of(mp), "GroveFern")

    # 7F) MEADOW PONDS ECOLOGY (`Themes/Plains/PCG_Wetland` inside PlainsLandscape!):
    #     - Floating Carolana & Rembrandt Water Lilies clustered in sheltered calm coves (depth 0.25..1.18m, ~32% cove coverage!)
    #     - Semi-open pocketed shoreline Arrowhead, Bog Marshcress, Giant Reed, Reed Grass & Marsh Grass (~40% arc coverage
    #       leaving 60% sunlit open mirror-clear viewing & wading shore!)
    #     - Natural mossy shoreline boulders, flat stepping slabs & smooth river pebbles!
    rembrandt_lilies = [m for m in pond_lily_meshes if "rembrandt" in m.lower()]
    carolana_lilies  = [m for m in pond_lily_meshes if "carolana" in m.lower()]
    arrowhead_meshes = [m for m in pond_shore_meshes if "arrowhead" in m.lower()]
    marsh_meshes     = [m for m in pond_shore_meshes if "marshcress" in m.lower()]

    for pname, cx, cy, rx, ry, rot_deg, max_d, ph in POND_SPECS:
        ra = math.radians(rot_deg)
        ca, sa = math.cos(ra), math.sin(ra)
        # 1) Floating Water Lilies in 4 sheltered organic coves per pond (keeps central water mirror-clear!)
        if pond_lily_meshes:
            cove_angles = [0.45 + ph, 2.05 + ph, -0.85 + ph, -2.85 + ph]
            for c_ang in cove_angles:
                sc_c = 1.0 + 0.14 * math.sin(2.0 * c_ang + ph) + 0.09 * math.cos(3.0 * c_ang - ph * 1.3)
                cr = float(rng.uniform(0.42, 0.78))
                lx_c = rx * sc_c * cr * math.cos(c_ang)
                ly_c = ry * sc_c * cr * math.sin(c_ang)
                ccx = cx + lx_c * ca - ly_c * sa
                ccy = cy + lx_c * sa + ly_c * ca
                n_pads = int(rng.integers(20, 32))
                for _ in range(n_pads):
                    a_j = float(rng.uniform(0, 2 * math.pi))
                    d_j = float(rng.uniform(0.3, 6.8))
                    px_l = ccx + math.cos(a_j) * d_j
                    py_l = ccy + math.sin(a_j) * d_j
                    dp_l = sample1(pond_depth_m, px_l, py_l)
                    if dp_l < 0.20:
                        continue
                    if not is_free(px_l, py_l, 0.68):
                        continue
                    # Use Rembrandt floating pads/blooms in open calm water, Carolana in shallower edge coves!
                    if rembrandt_lilies and (dp_l > 0.38 or not carolana_lilies or rng.random() < 0.74):
                        mp = rembrandt_lilies[int(rng.integers(len(rembrandt_lilies)))]
                        sc = float(rng.uniform(0.85, 1.38))
                    else:
                        mp = carolana_lilies[int(rng.integers(len(carolana_lilies)))]
                        sc = float(rng.uniform(0.82, 1.25))
                    emit(px_l, py_l, float(rng.uniform(-180, 180)), sc, slot_of(mp), "PondWaterLily", rad=0.65)

        # 2) Semi-Open Pocketed Shoreline Reeds, Arrowhead, Marshcress & Mossy Stones!
        #    Keep SW/W player-approach arc (approx angle -2.45..-1.35 rad) wide open for crystal-clear mirror vistas!
        n_ring = int(round(2.0 * math.pi * 0.5 * (rx + ry) / 0.80))
        for ri in range(n_ring):
            a = -math.pi + (2.0 * math.pi * ri) / float(n_ring) + float(rng.uniform(-0.04, 0.04))
            sc_a = 1.0 + 0.14 * math.sin(2.0 * a + ph) + 0.09 * math.cos(3.0 * a - ph * 1.3) + 0.05 * math.sin(5.0 * a + ph * 0.7)
            # Open scenic approach window on south-west bank (leaves mirror water view completely unobstructed!)
            pocket_wave = 0.5 + 0.5 * math.sin(3.0 * a + ph * 1.7)
            in_open_view = (-2.45 < a < -1.35)
            shore_r = sc_a
            # Place smooth flat shore stones, mossy boulders & pebbles framing the shoreline!
            if rng.random() < (0.32 if in_open_view else 0.52):
                off_s = float(rng.uniform(-1.5, 1.6))
                rad_x = max(1.0, rx * shore_r + off_s)
                rad_y = max(1.0, ry * shore_r + off_s)
                sx = cx + (rad_x * math.cos(a)) * ca - (rad_y * math.sin(a)) * sa
                sy = cy + (rad_x * math.cos(a)) * sa + (rad_y * math.sin(a)) * ca
                st_pick = rng.random()
                if st_pick < 0.20 and not in_open_view and is_free(sx, sy, 1.3):
                    emit(sx, sy, float(rng.uniform(-180, 180)), float(rng.uniform(0.75, 1.35)), slot_of(pond_stones[0]), "PondMossBoulder", rad=1.2)
                elif st_pick < 0.38 and is_free(sx, sy, 0.9):
                    emit(sx, sy, float(rng.uniform(-180, 180)), float(rng.uniform(0.70, 1.25)), slot_of(pond_stones[1]), "PondShoreSlab", rad=0.85)
                elif st_pick < 0.68:
                    emit(sx, sy, float(rng.uniform(-180, 180)), float(rng.uniform(0.85, 1.55)), slot_of(pond_stones[2]), "PondCobble")
                else:
                    emit(sx, sy, float(rng.uniform(-180, 180)), float(rng.uniform(0.95, 1.65)), slot_of(pond_stones[3]), "PondPebble")

            if in_open_view or pocket_wave < 0.44:
                continue

            # Lush pocketed wetland flora clusters (Arrowhead + Marshcress + Giant Reed / Reed Grass / Swamp Grass / Sword Sedge)
            for k_f in range(int(rng.integers(2, 5))):
                off_f = float(rng.uniform(-0.7, 2.2))
                rad_x = max(1.0, rx * shore_r + off_f)
                rad_y = max(1.0, ry * shore_r + off_f)
                fx = cx + (rad_x * math.cos(a + rng.uniform(-0.06, 0.06))) * ca - (rad_y * math.sin(a + rng.uniform(-0.06, 0.06))) * sa
                fy = cy + (rad_x * math.cos(a + rng.uniform(-0.06, 0.06))) * sa + (rad_y * math.sin(a + rng.uniform(-0.06, 0.06))) * ca
                pf = rng.random()
                if off_f < 0.55 and arrowhead_meshes and pf < 0.44:
                    emit(fx, fy, float(rng.uniform(-180, 180)), float(rng.uniform(0.85, 1.32)), slot_of(arrowhead_meshes[int(rng.integers(len(arrowhead_meshes)))]), "PondArrowhead")
                elif off_f < 1.15 and marsh_meshes and pf < 0.64:
                    emit(fx, fy, float(rng.uniform(-180, 180)), float(rng.uniform(1.25, 2.05)), slot_of(marsh_meshes[int(rng.integers(len(marsh_meshes)))]), "PondMarshcress")
                elif pf < 0.80:
                    emit(fx, fy, float(rng.uniform(-180, 180)), float(rng.uniform(0.88, 1.38)), slot_of(pond_reeds[0]), "PondGiantReed")
                elif pf < 0.88:
                    emit(fx, fy, float(rng.uniform(-180, 180)), float(rng.uniform(0.92, 1.42)), slot_of(pond_reeds[1]), "PondReedGrass")
                elif pf < 0.94:
                    emit(fx, fy, float(rng.uniform(-180, 180)), float(rng.uniform(0.92, 1.42)), slot_of(pond_reeds[2]), "PondSwampGrass")
                else:
                    emit(fx, fy, float(rng.uniform(-180, 180)), float(rng.uniform(0.92, 1.42)), slot_of(pond_reeds[3]), "PondSwordSedge")

        # 3) Pondside Arching/Weeping Willows & Flowering Pondbank Shrubs (NE/E/N sheltered shore only — keeps SW viewing arc wide open!)
        if willow_meshes:
            # 3 graceful riparian willows arching over calm water-lily coves on each pond!
            willow_arcs = [(0.35, 3.8, "pond"), (1.15, 4.2, "pond"), (2.15, 4.4, "goat")]
            for w_ang, w_off, w_kind in willow_arcs:
                sc_w = 1.0 + 0.14 * math.sin(2.0 * w_ang + ph) + 0.09 * math.cos(3.0 * w_ang - ph * 1.3)
                wx_p = cx + ((rx * sc_w + w_off) * math.cos(w_ang)) * ca - ((ry * sc_w + w_off) * math.sin(w_ang)) * sa
                wy_p = cy + ((rx * sc_w + w_off) * math.cos(w_ang)) * sa + ((ry * sc_w + w_off) * math.sin(w_ang)) * ca
                if sample1(pond_depth_m, wx_p, wy_p) <= 0.02 and sample1(trail_w, wx_p, wy_p) < 0.04 and is_free(wx_p, wy_p, 2.4):
                    wpool = pond_willow_meshes if w_kind == "pond" else goat_willow_meshes
                    mp_w = wpool[int(rng.integers(len(wpool)))]
                    sc_w_m = norm_scale(mp_w, 8.8 if w_kind == "pond" else 8.6, 0.90, 1.12)
                    emit(wx_p, wy_p, float(rng.uniform(-180, 180)), sc_w_m, slot_of(mp_w), "PondsideWillow", rad=2.6)

        if flowering_rose_meshes or elder_bloom_meshes:
            # 7 flowering pondbank shrubs tucked organically behind reeds & beneath pondside willows (White Elderflower + Pink Wild Rose!)
            shore_bloom_angles = [-0.45, 0.05, 0.65, 1.52, 2.48, 2.95, -0.95]
            for bi_p, b_ang in enumerate(shore_bloom_angles):
                sc_b = 1.0 + 0.14 * math.sin(2.0 * b_ang + ph) + 0.09 * math.cos(3.0 * b_ang - ph * 1.3)
                b_off = float(rng.uniform(2.4, 5.2))
                bx_p = cx + ((rx * sc_b + b_off) * math.cos(b_ang)) * ca - ((ry * sc_b + b_off) * math.sin(b_ang)) * sa
                by_p = cy + ((rx * sc_b + b_off) * math.cos(b_ang)) * sa + ((ry * sc_b + b_off) * math.sin(b_ang)) * ca
                if sample1(pond_depth_m, bx_p, by_p) > 0.02 or sample1(trail_w, bx_p, by_p) > 0.04:
                    continue
                if not is_free(bx_p, by_p, 1.1):
                    continue
                if elder_bloom_meshes and (bi_p % 2 == 0 or not flowering_rose_meshes):
                    mp_b = elder_bloom_meshes[int(rng.integers(len(elder_bloom_meshes)))]
                    emit(bx_p, by_p, float(rng.uniform(-180, 180)), norm_scale(mp_b, 2.05, 0.85, 1.15), slot_of(mp_b), "PondsideElderBloom", rad=1.15)
                elif flowering_rose_meshes:
                    mp_b = flowering_rose_meshes[int(rng.integers(len(flowering_rose_meshes)))]
                    emit(bx_p, by_p, float(rng.uniform(-180, 180)), norm_scale(mp_b, 1.55, 0.85, 1.18), slot_of(mp_b), "PondsideWildRose", rad=1.05)

    # 7G) FULL-HORIZON 850m ZERO-COST FAR GRASS OCEAN (`SM_PlainsFarGrassPatch` inside Themes/Plains/PCG_Grass!)
    #     Jittered 4.8x4.2m hex lattice of 6.0m feathered domes across ALL sunlit open rolling hills starting
    #     right past East Bridge (Y>=598m) along the organic Bridge-Gateway Meadow Funnel — 100% solid carpet
    #     with smooth scale taper along outer forest edge (ZERO bald hillside gap & ZERO patchy blobs!).
    if far_grass_meshes:
        fg_slot = slot_of(far_grass_meshes[0])
        fg_step_x = 4.8
        fg_step_y = 4.2
        row_idx = 0
        for y0 in np.arange(598.0, PL_Y0 + PL_SY - 6.0, fg_step_y):
            row_idx += 1
            x_off = (0.5 * fg_step_x) if (row_idx & 1) else 0.0
            for x0 in np.arange(PL_X0 + 6.0 + x_off, PL_X0 + PL_SX - 6.0, fg_step_x):
                x = float(x0 + rng.uniform(-1.8, 1.8))
                y = float(y0 + rng.uniform(-1.5, 1.5))
                if y < float(PL_Y0):
                    # Continuous east-bank sunlit meadow funnel right past East Bridge (clear of lake, creek, road & tree pockets!)
                    if x < -200.0:
                        continue
                    east_r = float(smooth(594.0, 622.0, y))
                    intr_v = float(plains_intrusion_w(np.array([x], dtype=np.float32), np.array([y], dtype=np.float32))[0]) * east_r
                    if intr_v < 0.24:
                        continue
                    if float(shore_sdf_vec(np.array([x], dtype=np.float32), np.array([y], dtype=np.float32))[0]) < 4.5:
                        continue
                    if float(b_tree.query([x, y])[0]) < 4.6 or float(trail_tree.query([x, y])[0]) < 4.6:
                        continue
                    if east_bank_keep_tree(np.array([x]), np.array([y]))[0]:
                        continue  # Avoid placing far grass under kept east-bank tree pockets!
                    # Solid continuous carpet wherever intr_v >= 0.40; gentle feathered taper only at very outer forest rim!
                    if intr_v < 0.40 and rng.random() > ((intr_v - 0.22) / 0.18):
                        continue
                    sc = float(rng.uniform(0.86, 1.20)) * (0.76 + 0.26 * intr_v)
                    emit(x, y, float(rng.uniform(-180, 180)), sc, fg_slot, "FarGrassPatch")
                    continue
                op = sample1(open_w, x, y)
                if op < 0.30:
                    continue
                if sample1(trail_w, x, y) > 0.06 or sample1(pond_sdf_m, x, y) < 2.6 or sample1(rock_w, x, y) > 0.45:
                    continue
                # Continuous carpet along Bridge-Gateway Meadow Funnel; gentle feathered rim only inside deep flanking forest tongues!
                if y < 835.0:
                    intr_v = float(plains_intrusion_w(np.array([x], dtype=np.float32), np.array([y], dtype=np.float32))[0])
                    seam_v = intr_v + (1.0 - intr_v) * float(smooth(735.0, 835.0, y))
                    if seam_v < 0.26:
                        continue
                    if seam_v < 0.44 and rng.random() > ((seam_v - 0.24) / 0.20):
                        continue
                if op < 0.55 and rng.random() > ((op - 0.25) / 0.35):
                    continue
                sc = float(rng.uniform(0.86, 1.24)) * (0.80 + 0.24 * op)
                emit(x, y, float(rng.uniform(-180, 180)), sc, fg_slot, "FarGrassPatch")

    # Write Themes/PlainsLandscape/
    rec_arr = np.array(records, dtype=POINT)
    rec_arr.tofile(pl_dir / "planting.bin")
    (pl_dir / "theme.id").write_text("PlainsLandscape\n", encoding="ascii")
    (pl_dir / "reference-meshes.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")

    # Save meadow trail CSV & full prep summary JSON
    with (ter_dir / "plains-trail.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x_m", "y_m", "z_m"])
        for pt in trail_pts:
            wr.writerow([f"{pt[0]:.3f}", f"{pt[1]:.3f}", f"{gz_m(float(pt[0]), float(pt[1])):.3f}"])

    summary = {
        "plains_bounds_m": [PL_X0, PL_Y0, PL_X0 + PL_SX, PL_Y0 + PL_SY],
        "total_world_bounds_m": [WEST, SOUTH, WEST + 1024, PL_Y0 + PL_SY],
        "plains_grid": [PL_GW, PL_GH, PL_STEP],
        "z_range_m": [round(float(z_pl_m.min()), 2), round(float(z_pl_m.max()), 2)],
        "open_meadow_pct": round(100.0 * float((open_w > 0.5).mean()), 1),
        "yellow_flower_pct": round(100.0 * float((yellow_w > 0.15).mean()), 1),
        "white_flower_pct": round(100.0 * float((white_w > 0.15).mean()), 1),
        "blue_purple_flower_pct": round(100.0 * float((blue_w > 0.15).mean()), 1),
        "red_pink_flower_pct": round(100.0 * float((red_w > 0.15).mean()), 1),
        "meadow_ponds": pond_meta,
        "seam_west_702_max_delta_cm": west_702_d,
        "seam_704_collinear_max_shift_cm": seam_max_d,
        "plains_grass_active_tiles": active_tiles,
        "plains_grass_total_sites": int(slot_counts.sum()),
        "plains_grass_flower_sites": int(slot_counts[5:16].sum()),
        "plains_pcg_total": len(records),
        "plains_pcg_breakdown": stats,
        "palette_count": len(palette),
    }
    (out_root / "plains-prep.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[PLAINS-PCG] Wrote PlainsLandscape: {len(records)} instances -> {json.dumps(stats)}")
    print(f"PREPARE_PLAINS_R1_COMPLETE -> {out_root / 'plains-prep.json'}")


if __name__ == "__main__":
    eb_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1")
    out_root = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
    cat_p = out_root / "plains-asset-catalog.json"
    prepare_plains(eb_root, out_root, cat_p if cat_p.is_file() else None)
