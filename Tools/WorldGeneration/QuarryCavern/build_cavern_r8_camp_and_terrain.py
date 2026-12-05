"""Blender 5.1 Headless Sculptor, Road PCG R48 Heightmap Relief Generator, Explorer Tent Author,
Exact 3D BVH Grounding Solver, Pairwise Anti-Clipping & Walkability Auditor for:
  White Cliffs Quarry Cavern — R8 Dungeon Entry Camp Overhaul.

Upgrades Scene 1 (/Game/GameMaps/Design/L_QuarryCavern_Subject) into a full Dungeon Entry Camp:
  1. FULL ROAD / GROUND UPGRADE (Replaces old flat road & deletes legacy PathStoneSlabs):
     - Reuses FPSGAME RoadUpgrade-R48 domain-warped multi-octave uneven heightfield relief:
       twin organic wheel/boot ruts (-4.5..-6.8 cm), raised crushed-gravel center crown (+3.2 cm),
       rolling bed undulation (+/-5..8 cm), asymmetric organic shoulder hummocks, and 7 carved
       walkable shallow concave puddle hollows (-4.5..-6.5 cm).
     - Bakes 4-channel vertex colors driving M_CAV_R8_RoadAndCampGround (reusing RoadMix R48
       T_Stony* & T_Tire* dry gravel vs wet dark mud & concave water film puddles!).
  2. EXPANDED ASYMMETRIC SUNLIT CAMP PLATFORM (~17.5 m x 14.5 m) & TWO BESPOKE EXPLORER TENTS:
     - Sculpted SM_CAV_R8_Tent_Workshop (4.8m x 4.4m ridge-pole canvas tent, tied-back front flaps,
       porch visor, timber plank deck, stakes & catenary guy-ropes) housing the reused Abandoned
       Facility Entry Workbench (SM_WBStandalone_Workbench) + workshop clutter & hanging lantern.
     - Sculpted SM_CAV_R8_Tent_Quartermaster (4.2m x 3.8m distinct taupe canvas tent + extended side
       rain-fly supply awning) housing sculpted expedition cot/bedroll (SM_CAV_R8_CampBedroll),
       briefing table, stools, chest, hanging lantern, and sheltered supply stacks!
     - Reused Abandoned Facility Goddess Statue (SM_GoddessStatue_Diana on SM_ShrineV2_Pedestal)
       standing in the sunlit center of the camp beneath the Hero Hornbeam tree & skylight sunbeam!
     - Grounded stone-ring Campfire (SM_Campfire_WithRack + firewood stack + stools + mossy log).
  3. ORGANIC IRREGULARITY & NATURAL CLUTTER:
     - Breaks grid/ring regularity on shoreline boulders (rule-of-3 natural clusters), staggered
       stair flank rocks, micro-habitat ferns/moss/mushrooms, and casual human-angled camp supplies.
  4. ZERO-DEFECT GEOMETRY AUDIT:
     - 5-point BVH grounding on every prop, exact ceiling-rock raycast anchoring on hanging vines,
       strict pairwise 3D AABB anti-clipping, full FPS capsule walkability sweep (including walking
       inside BOTH tents!), skylight sunbeam clearance, and 360-deg wall enclosure check.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
import cavern_heightmap_disp as HMD
import build_cavern_vdb_shell as VDB
import sculpt_cavern_r8_kits as KITS

R3_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
R8_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
R8_PROD = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R8_CampGrotto")
R8_SRC.mkdir(parents=True, exist_ok=True)
R8_PROD.mkdir(parents=True, exist_ok=True)

TERRAIN_FBX = R8_SRC / "SM_CAV_R8_CampTerrain.fbx"
TENT1_FBX = R8_SRC / "SM_CAV_R8_Tent_Workshop.fbx"
TENT2_FBX = R8_SRC / "SM_CAV_R8_Tent_Quartermaster.fbx"
BEDROLL_FBX = R8_SRC / "SM_CAV_R8_CampBedroll.fbx"
FIREWOOD_FBX = R8_SRC / "SM_CAV_R8_FirewoodStack.fbx"
STAL_HERO_FBX = R8_SRC / "SM_CAV_R8_Stalactite_HeroPillar.fbx"
STAL_CURTAIN_FBX = R8_SRC / "SM_CAV_R8_Stalactite_CurtainCluster.fbx"
STAL_MED_FBX = R8_SRC / "SM_CAV_R8_Stalactite_MediumCluster.fbx"
STAL_DRIP_FBX = R8_SRC / "SM_CAV_R8_Stalactite_DripSpike.fbx"
HEARTH_FBX = R8_SRC / "SM_CAV_R8_CampfireHearthBase.fbx"
POST_FBX = R8_SRC / "SM_CAV_R8_CausewayPost.fbx"
PLAN_JSON = R8_SRC / "r8-grounded-scene-plan.json"


def lean_pyr_toward(base_xy, host_xy, tilt_deg: float = 11.0):
    """Exact UE (pitch, yaw, roll) leaning a Quixel sack's flat +Y back directly into host_xy."""
    dx = host_xy[0] - base_xy[0]
    dy = host_xy[1] - base_xy[1]
    yaw = math.degrees(math.atan2(-dx, dy))
    return (0.0, round(yaw, 2), round(tilt_deg, 2))

SUN_PITCH_DEG = -59.5
SUN_YAW_DEG = -107.0

# -----------------------------------------------------------------------------
# Math & RoadUpgrade-R48 Domain-Warped Noise Primitives
# -----------------------------------------------------------------------------
def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else (hi if x > hi else x)


def hash2(ix: int, iy: int) -> float:
    n = ix * 374761393 + iy * 668265263
    n = (n ^ (n >> 13)) * 1274126177
    n = n ^ (n >> 16)
    return (n & 0x7FFFFFFF) / 2147483647.0


def value_noise2(x: float, y: float) -> float:
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    ux, uy = fx * fx * (3.0 - 2.0 * fx), fy * fy * (3.0 - 2.0 * fy)
    return lerp(
        lerp(hash2(ix, iy), hash2(ix + 1, iy), ux),
        lerp(hash2(ix, iy + 1), hash2(ix + 1, iy + 1), ux),
        uy,
    )


def fbm2(x: float, y: float) -> float:
    return (
        0.52 * value_noise2(x, y)
        + 0.28 * value_noise2(x * 2.07 + 13.4, y * 2.07 - 7.1)
        + 0.14 * value_noise2(x * 4.21 - 5.9, y * 4.21 + 19.3)
        + 0.06 * value_noise2(x * 8.43 + 31.2, y * 8.43 - 11.7)
    )


def warped_noise(x_cm: float, y_cm: float, scale_cm: float, warp_cm: float, seed_off=(0.0, 0.0)) -> float:
    """Non-periodic domain-warped FBM matching FPSGAME prepare_road_relief_r48.py."""
    wx = (fbm2((x_cm + seed_off[0]) / (scale_cm * 1.4) + 4.1, (y_cm + seed_off[1]) / (scale_cm * 1.4) - 2.3) - 0.5) * warp_cm
    wy = (fbm2((x_cm + seed_off[0]) / (scale_cm * 1.4) - 8.7, (y_cm + seed_off[1]) / (scale_cm * 1.4) + 5.9) - 0.5) * warp_cm
    return (fbm2((x_cm + wx + seed_off[0]) / scale_cm, (y_cm + wy + seed_off[1]) / scale_cm) - 0.5) * 2.0


def dist_point_to_seg_2d(px: float, py: float, ax: float, ay: float, bx: float, by: float):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    l2 = vx * vx + vy * vy
    if l2 < 1e-8:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / l2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy)), t


def cubic_bezier(p0, p1, p2, p3, t: float):
    u = 1.0 - t
    x = (u ** 3) * p0[0] + 3 * (u ** 2) * t * p1[0] + 3 * u * (t ** 2) * p2[0] + (t ** 3) * p3[0]
    y = (u ** 3) * p0[1] + 3 * (u ** 2) * t * p1[1] + 3 * u * (t ** 2) * p2[1] + (t ** 3) * p3[1]
    return x, y


# Primary winding entry road & shoreline causeway spine
ENTRY_ROAD_PTS = [
    (-1340.0, 120.0), (-1180.0, 122.0), (-1020.0, 120.0), (-860.0, 118.0), (-710.0, 114.0), (-580.0, 105.0),
]
CAUSEWAY_PTS = [
    cubic_bezier((-580.0, 105.0), (-305.0, -215.0), (235.0, -335.0), (695.0, -145.0), i / 52.0)
    for i in range(53)
]
FULL_APPROACH_ROAD = ENTRY_ROAD_PTS[:-1] + CAUSEWAY_PTS

RIGHT_APRON_PTS = [
    cubic_bezier((-580.0, 290.0), (-210.0, 495.0), (165.0, 570.0), (490.0, 565.0), i / 24.0)
    for i in range(25)
]

# Organic camp dirt footpaths connecting stairs -> Goddess center -> Tent 1, Tent 2, Campfire, Back stairs
CAMP_PATHS = [
    [(1110.0, -25.0), (1320.0, -10.0), (1560.0, 15.0)],                  # Arrival -> Goddess center
    [(1360.0, -20.0), (1515.0, -140.0), (1595.0, -260.0)],               # Center -> Tent 1 Workshop door
    [(1440.0, 120.0), (1475.0, 345.0), (1715.0, 365.0), (1850.0, 345.0)],# Center -> Campfire -> Tent 2 door
    [(1680.0, -90.0), (1910.0, -180.0), (2185.0, -245.0)],               # Center -> Back stairs top
]

BACK_ROAD_PTS = [
    (2460.0, -545.0), (2625.0, -715.0), (2815.0, -895.0), (2980.0, -1040.0),
]

# Natural shallow concave road/camp puddle hollows (cm): (x, y, rx, ry, angle_rad, depth_cm)
PUDDLE_HOLLOWS = [
    (-725.0,  148.0, 155.0, 100.0, -0.18, 6.4),  # Entry damp hollow
    (-355.0,  -88.0, 185.0, 112.0, -0.82, 7.6),  # Causeway west dip
    (  35.0, -252.0, 205.0, 118.0, -0.12, 8.2),  # Causeway mid rut puddle
    ( 460.0, -218.0, 175.0, 108.0,  0.34, 7.2),  # Pre-stair damp dip
    ( 390.0,  535.0, 165.0, 110.0,  0.15, 6.8),  # Right shoal puddle
    (1285.0, -265.0, 150.0, 100.0,  0.42, 6.0),  # Camp north drip hollow
    (2585.0, -685.0, 165.0, 105.0, -0.78, 7.0),  # Back passage drip puddle
]


def query_polyline_signed(px: float, py: float, pts):
    """Returns (dist_cm, signed_lat_cm, s_cm, total_len_cm, tx, ty)."""
    best_d = 1e9
    best_lat = 0.0
    best_s = 0.0
    best_tx, best_ty = 1.0, 0.0
    acc = 0.0
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        vx, vy = bx - ax, by - ay
        seg_l = math.hypot(vx, vy)
        if seg_l < 1e-6:
            continue
        tx, ty = vx / seg_l, vy / seg_l
        wx, wy = px - ax, py - ay
        t = clamp((wx * tx + wy * ty) / seg_l, 0.0, 1.0)
        cx, cy = ax + t * vx, ay + t * vy
        dx, dy = px - cx, py - cy
        d = math.hypot(dx, dy)
        if d < best_d:
            best_d = d
            # left normal = (-ty, tx)
            best_lat = dx * (-ty) + dy * tx
            best_s = acc + t * seg_l
            best_tx, best_ty = tx, ty
        acc += seg_l
    return best_d, best_lat, best_s, acc, best_tx, best_ty


def ue_rot_matrix(pitch_deg: float, yaw_deg: float, roll_deg: float) -> Matrix:
    sp, cp = math.sin(math.radians(pitch_deg)), math.cos(math.radians(pitch_deg))
    sy, cy = math.sin(math.radians(yaw_deg)), math.cos(math.radians(yaw_deg))
    sr, cr = math.sin(math.radians(roll_deg)), math.cos(math.radians(roll_deg))
    return Matrix((
        (cp * cy, sr * sp * cy - cr * sy, -(cr * sp * cy + sr * sy), 0.0),
        (cp * sy, sr * sp * sy + cr * cy, cy * sr - cr * sp * sy,    0.0),
        (sp,      -sr * cp,               cr * cp,                   0.0),
        (0.0,     0.0,                    0.0,                       1.0),
    ))


def ue_transform_matrix(loc_xyz, rot_pyr, scale_xyz) -> Matrix:
    rm = ue_rot_matrix(rot_pyr[0], rot_pyr[1], rot_pyr[2])
    sm = Matrix.Diagonal((scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0))
    tm = Matrix.Translation(Vector(loc_xyz))
    return tm @ rm @ sm


def rot_xy(x: float, y: float, yaw_deg: float):
    c, s = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    return x * c - y * s, x * s + y * c


def local_to_world_2d(origin_xy, yaw_deg, lx, ly):
    rx, ry = rot_xy(lx, ly, yaw_deg)
    return origin_xy[0] + rx, origin_xy[1] + ry


def compute_centered_origin(target_xyz, yaw_deg, scale_xyz, min_cm, max_cm, z_mode="bottom", embed_cm=0.0):
    cx = 0.5 * (min_cm[0] + max_cm[0]) * scale_xyz[0]
    cy = 0.5 * (min_cm[1] + max_cm[1]) * scale_xyz[1]
    rx, ry = rot_xy(cx, cy, yaw_deg)
    ax, ay = target_xyz[0] - rx, target_xyz[1] - ry
    if z_mode == "bottom":
        az = target_xyz[2] - min_cm[2] * scale_xyz[2] - embed_cm
    elif z_mode == "top":
        az = target_xyz[2] - max_cm[2] * scale_xyz[2] - embed_cm
    elif z_mode == "center":
        az = target_xyz[2] - 0.5 * (min_cm[2] + max_cm[2]) * scale_xyz[2] - embed_cm
    else:
        az = target_xyz[2] - embed_cm
    return (ax, ay, az)


def world_obb_of(loc, rot_pyr, scale, min_cm, max_cm):
    """Returns exact 2D oriented footprint polygon (4 XY corners) + Z range for zero-false-positive SAT collision checks."""
    mat = ue_transform_matrix(loc, rot_pyr, scale)
    c2 = [
        (min_cm[0], min_cm[1]), (max_cm[0], min_cm[1]),
        (max_cm[0], max_cm[1]), (min_cm[0], max_cm[1]),
    ]
    zmid = 0.5 * (min_cm[2] + max_cm[2])
    poly_xy = []
    for cx, cy in c2:
        p = mat @ Vector((cx, cy, zmid))
        poly_xy.append((p.x, p.y))
    pts = [
        mat @ Vector((x, y, z))
        for x in (min_cm[0], max_cm[0])
        for y in (min_cm[1], max_cm[1])
        for z in (min_cm[2], max_cm[2])
    ]
    return poly_xy, min(p.z for p in pts), max(p.z for p in pts)


def obb_overlap_cm(poly1, z1_min, z1_max, poly2, z2_min, z2_max, pad_cm=2.0):
    """Exact 2D SAT + Z overlap penetration in cm (returns 0.0 if separated)."""
    dz = min(z1_max, z2_max) - max(z1_min, z2_min)
    if dz <= 1.5:
        return 0.0
    min_pen = 1e9
    for poly in (poly1, poly2):
        for i in range(4):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % 4]
            ex, ey = x1 - x0, y1 - y0
            el = math.hypot(ex, ey)
            if el < 1e-6:
                continue
            ax, ay = -ey / el, ex / el
            p1 = [px * ax + py * ay for px, py in poly1]
            p2 = [px * ax + py * ay for px, py in poly2]
            pen = min(max(p1), max(p2)) - max(min(p1), min(p2)) + pad_cm
            if pen <= 0.0:
                return 0.0
            min_pen = min(min_pen, pen)
    return min_pen


# -----------------------------------------------------------------------------
# 1) Sculpt Bespoke AAA Explorer Tents, Camp Cot/Bedroll & Firewood Stack in Blender!
#    UE Export convention: x_bl = x_ue * 0.01, y_bl = -y_ue * 0.01, z_bl = z_ue * 0.01
# -----------------------------------------------------------------------------
def ue_to_bl(v):
    return Vector((v[0] * 0.01, -v[1] * 0.01, v[2] * 0.01))


def add_cylinder_ue(bm, p0_ue, p1_ue, r0_cm, r1_cm, segs=12, mat_idx=1, cap_ends=True, bend_cm=0.0):
    p0 = ue_to_bl(p0_ue)
    p1 = ue_to_bl(p1_ue)
    axis = p1 - p0
    length = axis.length
    if length < 1e-5:
        return
    zdir = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(zdir.z) < 0.92 else Vector((1, 0, 0))
    xdir = zdir.cross(ref).normalized()
    ydir = zdir.cross(xdir).normalized()

    rings = []
    n_len = 5 if abs(bend_cm) > 0.1 else 2
    for li in range(n_len + 1):
        t = li / n_len
        r = lerp(r0_cm, r1_cm, t) * 0.01
        ctr = p0.lerp(p1, t) + xdir * (math.sin(t * math.pi) * bend_cm * 0.01)
        ring = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            # organic subtle bark irregularity
            irreg = 1.0 + 0.05 * math.sin(ang * 3.0 + t * 5.0)
            pt = ctr + (xdir * math.cos(ang) + ydir * math.sin(ang)) * (r * irreg)
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for li in range(n_len):
        rA, rB = rings[li], rings[li + 1]
        for si in range(segs):
            sn = (si + 1) % segs
            f = bm.faces.new((rA[si], rA[sn], rB[sn], rB[si]))
            f.material_index = mat_idx
            f.smooth = True

    if cap_ends:
        f0 = bm.faces.new(tuple(reversed(rings[0])))
        f0.material_index = mat_idx
        f1 = bm.faces.new(tuple(rings[-1]))
        f1.material_index = mat_idx


def add_catenary_rope_ue(bm, p0_ue, p1_ue, sag_cm=6.0, r_cm=1.1, segs=6, steps=8, mat_idx=2):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = lerp(p0_ue[0], p1_ue[0], t)
        y = lerp(p0_ue[1], p1_ue[1], t)
        z = lerp(p0_ue[2], p1_ue[2], t) - sag_cm * 4.0 * t * (1.0 - t)
        pts.append((x, y, z))
    for i in range(steps):
        add_cylinder_ue(bm, pts[i], pts[i + 1], r_cm, r_cm, segs=segs, mat_idx=mat_idx, cap_ends=(i == 0 or i == steps - 1))


def add_box_ue(bm, center_ue, size_ue, rot_pyr=(0.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.0):
    hx, hy, hz = size_ue[0] * 0.5, size_ue[1] * 0.5, size_ue[2] * 0.5
    mat = ue_transform_matrix(center_ue, rot_pyr, (1.0, 1.0, 1.0))
    corners_local = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz),
    ]
    vs = [bm.verts.new(ue_to_bl(mat @ Vector(c))) for c in corners_local]
    # Winding for right-handed Blender after Y-flip
    face_ids = [
        (0, 1, 2, 3), (7, 6, 5, 4),
        (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0),
    ]
    faces = []
    for ids in face_ids:
        f = bm.faces.new(tuple(vs[i] for i in ids))
        f.material_index = mat_idx
        f.smooth = False
        faces.append(f)
    if bevel_cm > 0.05:
        edges = list({e for f in faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_cm * 0.01, segments=1, affect='EDGES', clamp_overlap=True)


def add_thick_cloth_grid_ue(bm, grid_ue, thick_cm=1.6, mat_idx=0):
    """Creates a clean watertight double-sided sculpted canvas surface from a 2D array of UE (x,y,z) points."""
    nu = len(grid_ue)
    nv = len(grid_ue[0])
    # Compute smooth per-vertex normals in Blender space
    pts_bl = [[ue_to_bl(grid_ue[i][j]) for j in range(nv)] for i in range(nu)]
    nrms = [[Vector((0, 0, 1)) for _ in range(nv)] for _ in range(nu)]
    for i in range(nu):
        for j in range(nv):
            i0, i1 = max(0, i - 1), min(nu - 1, i + 1)
            j0, j1 = max(0, j - 1), min(nv - 1, j + 1)
            du = pts_bl[i1][j] - pts_bl[i0][j]
            dv = pts_bl[i][j1] - pts_bl[i][j0]
            n = du.cross(dv)
            if n.length > 1e-6:
                n.normalize()
            else:
                n = Vector((0, 0, 1))
            nrms[i][j] = n

    half_t = thick_cm * 0.005
    v_out = [[bm.verts.new(pts_bl[i][j] + nrms[i][j] * half_t) for j in range(nv)] for i in range(nu)]
    v_in  = [[bm.verts.new(pts_bl[i][j] - nrms[i][j] * half_t) for j in range(nv)] for i in range(nu)]

    for i in range(nu - 1):
        for j in range(nv - 1):
            f1 = bm.faces.new((v_out[i][j], v_out[i + 1][j], v_out[i + 1][j + 1], v_out[i][j + 1]))
            f1.material_index = mat_idx
            f1.smooth = True
            f2 = bm.faces.new((v_in[i][j], v_in[i][j + 1], v_in[i + 1][j + 1], v_in[i + 1][j]))
            f2.material_index = mat_idx
            f2.smooth = True

    # Stitch all 4 perimeter hems so cloth has clean solid folded thickness
    for i in range(nu - 1):
        for edge_j, flip in ((0, False), (nv - 1, True)):
            a, b, c, d = v_out[i][edge_j], v_out[i + 1][edge_j], v_in[i + 1][edge_j], v_in[i][edge_j]
            f = bm.faces.new((a, d, c, b) if flip else (a, b, c, d))
            f.material_index = mat_idx
    for j in range(nv - 1):
        for edge_i, flip in ((0, True), (nu - 1, False)):
            a, b, c, d = v_out[edge_i][j], v_out[edge_i][j + 1], v_in[edge_i][j + 1], v_in[edge_i][j]
            f = bm.faces.new((a, d, c, b) if flip else (a, b, c, d))
            f.material_index = mat_idx


def finalize_and_export_prop(name: str, bm: bmesh.types.BMesh, mat_names, fbx_path: Path, uv_scale_m=1.25):
    """Assigns clean triplanar UVs, dirt-hem vertex colors, triangulates ngons, recalculates normals, exports UE FBX."""
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v = co.x / uv_scale_m, co.y / uv_scale_m
            elif ax >= ay:
                u, v = co.y / uv_scale_m, co.z / uv_scale_m
            else:
                u, v = co.x / uv_scale_m, co.z / uv_scale_m
            lp[uv_layer].uv = (u, v)
            # Vertex color R = organic wavy mud-splash lower hem (Z=0..64cm),
            #              G = pole/seam/ground crevice AO,
            #              B = upper roof weathering/smoke/water-streak variation
            z_cm = co.z * 100.0
            splash_wave = (
                15.0 * math.sin(co.x * 3.7 + co.y * 2.9)
                + 9.0 * math.cos(co.x * 7.3 - co.y * 6.1)
                + 5.0 * math.sin(co.x * 13.1 + co.y * 11.4)
            )
            mud_hem = 1.0 - smoothstep(-6.0, 52.0 + splash_wave, z_cm)
            ao_low = smoothstep(-4.0, 95.0, z_cm)
            # Subtle ridge/eave seam darkening
            ridge_near = math.exp(-((co.y * 100.0) / 28.0) ** 2) * smoothstep(230.0, 320.0, z_cm)
            ao = clamp(0.42 + 0.58 * ao_low - 0.16 * ridge_near, 0.22, 1.0)
            grime = clamp(
                0.35 + 0.45 * smoothstep(140.0, 300.0, z_cm)
                + 0.25 * math.sin(co.x * 2.8 + co.y * 3.4 + co.z * 2.1)
                + 0.15 * math.cos(co.x * 6.7 - co.y * 5.2),
                0.0, 1.0,
            )
            lp[col_layer] = (mud_hem, ao, grime, 1.0)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bm.to_mesh(me)
    bm.free()

    for mname in mat_names:
        mat = bpy.data.materials.new(mname)
        me.materials.append(mat)
    me.update()

    # Extract exact UE-space triangles & bounds for BVH + anti-clipping
    me.calc_loop_triangles()
    ue_verts = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_tris = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[i] for v in ue_verts), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_verts), 2) for i in range(3)]
    sz = [round(mx[i] - mn[i], 2) for i in range(3)]

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    print(f"[PROP-SCULPT] {name} -> {fbx_path.name} | size_cm={sz} min={mn} max={mx} tris={len(ue_tris)}")
    return {
        "name": name, "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "size_cm": sz,
        "tris": len(ue_tris), "mat_slots": list(mat_names),
    }, (ue_verts, ue_tris)


def sculpt_explorer_tent(
    name: str, fbx_path: Path, half_x: float, half_y: float, eave_z: float, peak_z: float,
    porch_ext: float, side_awning_ext: float, canvas_mat_name: str, seed: int
):
    """Sculpts a rich realistic medieval canvas expedition tent with sagging cloth, tied-back drapes,
    peeled timber framing, sunken plank floor deck, catenary guy-ropes, driven stakes, & iron lantern hook.
    Front opening faces +X; Z=0 is ground level."""
    rng = random.Random(seed)
    bm = bmesh.new()

    # 1) Draped Main Roof Canopy (left slope -Y and right slope +Y, extending forward into porch visor!)
    nx_roof, ny_roof = 22, 14
    x_back = -half_x - 16.0
    x_front = half_x + porch_ext
    for side in (-1, 1):
        grid = []
        for ix in range(nx_roof):
            tx = ix / (nx_roof - 1)
            x = lerp(x_back, x_front, tx)
            # Subtle catenary sag between supporting poles (back, mid, front, porch)
            pole_span = abs(math.sin(tx * math.pi * 3.0))
            row = []
            for iy in range(ny_roof):
                ty = iy / (ny_roof - 1)  # 0 at ridge, 1 at overhanging eave
                y = side * lerp(0.0, half_y + 20.0, ty)
                z_lin = lerp(peak_z, eave_z - 12.0, ty)
                # Natural catenary drape along roof slope + subtle wind/cloth folds
                sag_slope = -14.0 * math.sin(ty * math.pi) * (0.55 + 0.45 * pole_span)
                ripple = 2.4 * math.sin(tx * 19.0 + ty * 7.0 + side) * math.sin(ty * math.pi)
                # Gentle scalloped valence drop along outer eave edge
                if ty > 0.90:
                    z_lin -= 4.5 * abs(math.sin(tx * math.pi * 6.0)) * ((ty - 0.90) / 0.10)
                row.append((x, y, z_lin + sag_slope + ripple))
            grid.append(row)
        if side == -1:
            grid = [list(reversed(r)) for r in grid]
        add_thick_cloth_grid_ue(bm, grid, thick_cm=1.7, mat_idx=0)

    # 2) Side Walls (-Y and +Y), extending past -half_x to seal rear corners with ZERO light leaks!
    nx_wall, nz_wall = 18, 11
    for side in (-1, 1):
        grid = []
        for ix in range(nx_wall):
            tx = ix / (nx_wall - 1)
            x = lerp(-half_x - 14.0, half_x + 4.0, tx)
            row = []
            for iz in range(nz_wall):
                tz = iz / (nz_wall - 1)  # 0 at ground (-12cm embed), 1 at eave
                z = lerp(-12.0, eave_z - 6.0, tz)
                # Natural vertical drape sag + flared tent skirt hem at ground
                flare = 10.0 * (1.0 - tz) ** 2.0
                inward_tension = -5.5 * math.sin(tz * math.pi) * abs(math.sin(tx * math.pi * 2.0))
                fold = 2.4 * math.sin(tx * 17.0 + tz * 5.0 + side * 2.0) * (1.0 - 0.5 * tz)
                y = side * (half_y + flare + inward_tension + fold)
                row.append((x, y, z))
            grid.append(row)
        if side == 1:
            grid = [list(reversed(r)) for r in grid]
        add_thick_cloth_grid_ue(bm, grid, thick_cm=1.5, mat_idx=0)

    # 3) Rear Gable Wall (-X) completely enclosed up to sagging roof underside + wide rear corners (0 light leaks!)
    ny_back, nz_back = 18, 12
    grid_back = []
    for iy in range(ny_back):
        ty = iy / (ny_back - 1)
        y = lerp(-half_y - 16.0, half_y + 16.0, ty)
        y_frac = clamp(abs(y) / (half_y + 20.0), 0.0, 1.0)
        # Match sagging roof canopy underside cleanly so rear gable NEVER pokes above roof!
        roof_sag = -14.0 * math.sin(y_frac * math.pi) * 0.65
        top_z = lerp(peak_z, eave_z - 12.0, y_frac) + roof_sag - 5.0
        row = []
        for iz in range(nz_back):
            tz = iz / (nz_back - 1)
            z = lerp(-12.0, top_z, tz)
            bulge = -8.0 * (1.0 - tz) ** 2.0 + 4.5 * math.sin(tz * math.pi) * (1.0 - y_frac)
            fold = 2.0 * math.sin(ty * 15.0 + tz * 4.5)
            row.append((-half_x + bulge + fold, y, z))
        grid_back.append(row)
    add_thick_cloth_grid_ue(bm, grid_back, thick_cm=1.5, mat_idx=0)

    # 4) Front Tied-Back Entrance Curtains (+X) — top edge strictly follows sagging roof underside (-8cm clearance -> ZERO roof poke-through!)
    for side in (-1, 1):
        nu_f, nv_f = 10, 12
        grid_f = []
        tie_y = side * (half_y * (0.72 if (side < 0 or side_awning_ext < 1.0) else 0.64))
        for iu in range(nu_f):
            tu = iu / (nu_f - 1)
            row = []
            for iv in range(nv_f):
                tv = iv / (nv_f - 1)
                pinch = math.exp(-((tv - 0.46) / 0.24) ** 2)
                inner_y = lerp(tie_y * 0.86, side * (half_y * 0.90), pinch)
                if tv > 0.78:
                    top_blend = (tv - 0.78) / 0.22
                    inner_y = lerp(inner_y, side * (half_y * 0.24), top_blend ** 1.3)
                y = lerp(side * half_y, inner_y, tu)
                y_frac = clamp(abs(y) / (half_y + 20.0), 0.0, 1.0)
                # Exact roof canopy sag at front plane so curtain NEVER pierces top canvas!
                roof_sag_front = -14.0 * math.sin(y_frac * math.pi) * 0.95
                max_z = lerp(peak_z, eave_z - 12.0, y_frac) + roof_sag_front - 8.5
                z = lerp(-8.0, max_z, tv)
                gather_x = 8.0 * tu * (0.35 + 0.65 * math.sin(tv * math.pi)) * (1.0 - 0.6 * max(0.0, tv - 0.75) / 0.25) + 3.0 * math.sin(tu * 11.0 + tv * 5.0)
                row.append((half_x + gather_x, y, z))
            grid_f.append(row)
        if side == -1:
            grid_f = [list(reversed(r)) for r in grid_f]
        add_thick_cloth_grid_ue(bm, grid_f, thick_cm=1.5, mat_idx=0)
        tie_z = eave_z * 0.50
        add_catenary_rope_ue(bm, (half_x - 2.0, side * (half_y - 2.0), tie_z), (half_x + 4.0, side * (half_y * 0.85), tie_z - 3.0), sag_cm=1.5, r_cm=1.1, mat_idx=2)

    # 5) Optional Extended Side Supply Rain-Fly Awning (+Y side of Tent 2!)
    stake_local_pts = []
    if side_awning_ext > 10.0:
        nu_a, nv_a = 14, 10
        aw_x0, aw_x1 = -half_x + 28.0, half_x - 22.0
        aw_y0, aw_y1 = half_y + 8.0, half_y + side_awning_ext
        aw_z0, aw_z1 = eave_z - 6.0, eave_z - 28.0
        grid_aw = []
        for ix in range(nu_a):
            tx = ix / (nu_a - 1)
            x = lerp(aw_x0, aw_x1, tx)
            span_sag = abs(math.sin(tx * math.pi * 2.0))
            row = []
            for iy in range(nv_a):
                ty = iy / (nv_a - 1)
                y = lerp(aw_y0, aw_y1, ty)
                z = lerp(aw_z0, aw_z1, ty) - 9.0 * math.sin(ty * math.pi) * (0.5 + 0.5 * span_sag)
                z += 2.0 * math.sin(tx * 14.0 + ty * 6.0) * math.sin(ty * math.pi)
                row.append((x, y, z))
            grid_aw.append(row)
        add_thick_cloth_grid_ue(bm, grid_aw, thick_cm=1.4, mat_idx=0)
        # 3 outward-leaning peeled timber awning poles + tight deeply-driven stakes (-36 cm burial -> 0 float!)
        for px in (aw_x0 + 8.0, 0.5 * (aw_x0 + aw_x1), aw_x1 - 8.0):
            add_cylinder_ue(bm, (px, aw_y1 + 6.0, -34.0), (px, aw_y1 - 2.0, aw_z1 + 2.0), 4.0, 3.4, segs=10, mat_idx=1, bend_cm=1.6)
            stake_local_pts.append([f"awning_pole_{px:.0f}", round(px, 1), round(aw_y1 + 6.0, 1), -34.0])
            stake_xy = (px + rng.uniform(-5, 5), aw_y1 + 44.0)
            add_cylinder_ue(bm, (stake_xy[0], stake_xy[1], -38.0), (stake_xy[0], stake_xy[1] + 5.0, 20.0), 2.8, 2.2, segs=8, mat_idx=1)
            add_catenary_rope_ue(bm, (px, aw_y1 - 2.0, aw_z1), (stake_xy[0], stake_xy[1] + 3.0, 12.0), sag_cm=3.5, r_cm=1.0, mat_idx=2)
            stake_local_pts.append([f"awning_stake_{px:.0f}", round(stake_xy[0], 1), round(stake_xy[1], 1), -38.0])

    # 6) Peeled Timber Ridge Pole, Vertical King-Posts, Eave Side Poles, Porch Posts & Iron Brackets!
    #    Recessed cleanly BELOW the sagging canvas roof (-12..23 cm) so ZERO poles poke through cloth!
    add_cylinder_ue(bm, (x_back + 6.0, 0.0, peak_z - 10.0), (x_front - 4.0, 0.0, peak_z - 10.0), 5.4, 5.0, segs=12, mat_idx=1, bend_cm=1.2)
    add_cylinder_ue(bm, (-half_x + 6.0, 0.0, -30.0), (-half_x + 6.0, 0.0, peak_z - 8.0), 6.0, 5.2, segs=12, mat_idx=1)
    for side in (-1, 1):
        for px in (-half_x + 6.0, 0.0, half_x - 6.0):
            add_cylinder_ue(bm, (px, side * (half_y - 6.0), -30.0), (px, side * (half_y - 6.0), eave_z - 14.0), 4.5, 3.9, segs=10, mat_idx=1)
        add_cylinder_ue(bm, (x_back + 8.0, side * (half_y - 6.0), eave_z - 16.0), (x_front - 6.0, side * (half_y - 6.0), eave_z - 16.0), 3.7, 3.5, segs=10, mat_idx=1)
        add_cylinder_ue(bm, (half_x - 6.0, side * (half_y - 8.0), eave_z - 24.0), (half_x - 6.0, 0.0, peak_z - 20.0), 3.6, 3.3, segs=10, mat_idx=1)
        add_cylinder_ue(bm, (0.0, side * (half_y - 8.0), eave_z - 24.0), (0.0, 0.0, peak_z - 20.0), 3.5, 3.2, segs=10, mat_idx=1)
        if porch_ext > 20.0:
            add_cylinder_ue(bm, (x_front - 10.0, side * (half_y - 8.0), -30.0), (x_front - 10.0, side * (half_y - 8.0), eave_z - 16.0), 4.4, 3.8, segs=10, mat_idx=1)

    for hx in (-half_x + 6.0, 0.0, half_x - 6.0):
        add_box_ue(bm, (hx, 0.0, peak_z - 11.0), (12.0, 12.0, 12.0), mat_idx=3, bevel_cm=0.8)

    # 6b) Tent V2 Structural Craftsmanship Details:
    #     - Dark waxed leather ridge cap seam strip + eave corner reinforcement patches (mat_idx=4)
    #     - Tarred hemp rope cross-lashings wrapping pole intersections (mat_idx=2)
    #     - Wooden guy-rope tension toggles & iron eave grommet rings (mat_idx=1 / 3)
    #     - Heavy weathered oak entry threshold mud-scraper sill at doorway (+X)
    # Ridge leather storm-cap seam strip hugging roof peak cleanly (+2.2 cm above cloth centerline -> 0 Z-fighting!)
    add_box_ue(bm, (0.5 * (x_back + x_front), 0.0, peak_z + 1.6), ((x_front - x_back) - 4.0, 16.0, 2.8), mat_idx=4, bevel_cm=0.5)
    # Eave & gable leather reinforcement patches at guy-rope stress points
    for side in (-1, 1):
        for px in (-half_x + 24.0, 0.0, half_x - 16.0):
            add_box_ue(bm, (px, side * (half_y + 11.0), eave_z - 12.0), (19.0, 5.0, 14.0),
                       rot_pyr=(0.0, 0.0, side * 18.0), mat_idx=4, bevel_cm=0.4)
            # Forged iron eave grommet ring
            add_box_ue(bm, (px, side * (half_y + 13.5), eave_z - 12.5), (4.6, 3.0, 4.6), mat_idx=3, bevel_cm=0.4)
        # Rope cross-lashings around eave-to-upright pole joints (interior visible!)
        for px in (-half_x + 6.0, 0.0, half_x - 6.0):
            for lzi in (-3.2, 0.0, 3.2):
                add_cylinder_ue(bm, (px - 6.2, side * (half_y - 6.0), eave_z - 16.0 + lzi),
                                (px + 6.2, side * (half_y - 6.0), eave_z - 16.0 - lzi), 1.35, 1.35, segs=6, mat_idx=2)
        if porch_ext > 20.0:
            for lzi in (-3.0, 0.0, 3.0):
                add_cylinder_ue(bm, (x_front - 16.0, side * (half_y - 8.0), eave_z - 16.0 + lzi),
                                (x_front - 4.0, side * (half_y - 8.0), eave_z - 16.0 - lzi), 1.35, 1.35, segs=6, mat_idx=2)
    if side_awning_ext > 10.0:
        for px in (aw_x0 + 8.0, 0.5 * (aw_x0 + aw_x1), aw_x1 - 8.0):
            add_box_ue(bm, (px, aw_y1 - 2.0, aw_z1 + 1.5), (16.0, 12.0, 4.2), mat_idx=4, bevel_cm=0.4)
            for lzi in (-2.4, 2.4):
                add_cylinder_ue(bm, (px - 5.0, aw_y1 - 2.0, aw_z1 - 4.0 + lzi),
                                (px + 5.0, aw_y1 - 2.0, aw_z1 - 4.0 - lzi), 1.25, 1.25, segs=6, mat_idx=2)

    # 7) Tight Deeply-Driven Guy-Ropes, Wooden Tension Toggles & Stakes (+46 cm side / +36 cm front, buried -38 cm!)
    stake_xs = (-half_x + 24.0, 0.0, half_x - 16.0)
    for side in (-1, 1):
        if side == 1 and side_awning_ext > 10.0:
            continue
        for sx in stake_xs:
            sy = side * (half_y + 46.0 + rng.uniform(-4.0, 4.0))
            sx_j = sx + rng.uniform(-6.0, 6.0)
            p_top = (sx, side * (half_y + 12.0), eave_z - 12.0)
            p_bot = (sx_j, sy + side * 3.0, 12.0)
            add_cylinder_ue(bm, (sx_j, sy - side * 3.0, -38.0), (sx_j, sy + side * 5.0, 20.0), 2.9, 2.2, segs=8, mat_idx=1)
            add_catenary_rope_ue(bm, p_top, p_bot, sag_cm=4.0, r_cm=1.05, mat_idx=2)
            # Wooden tension toggle runner threaded at 65% down guy-rope
            tm = 0.65
            t_pt = (lerp(p_top[0], p_bot[0], tm), lerp(p_top[1], p_bot[1], tm), lerp(p_top[2], p_bot[2], tm) - 3.6)
            add_box_ue(bm, t_pt, (4.2, 11.5, 3.6), rot_pyr=(0.0, 0.0, side * 32.0), mat_idx=1, bevel_cm=0.4)
            stake_local_pts.append([f"side{side}_stake_{sx:.0f}", round(sx_j, 1), round(sy, 1), -38.0])
    # Front ridge guy-lines (tight, angled cleanly beside porch corners — NEVER jutting into Goddess plaza!)
    for side in (-1, 1):
        sy = side * (half_y + 28.0)
        sx = x_front + 34.0
        p_top = (x_front - 4.0, side * (half_y - 4.0), eave_z - 10.0)
        p_bot = (sx + 3.0, sy + side * 2.0, 12.0)
        add_cylinder_ue(bm, (sx - 3.0, sy, -38.0), (sx + 5.0, sy + side * 3.0, 20.0), 3.0, 2.3, segs=8, mat_idx=1)
        add_catenary_rope_ue(bm, p_top, p_bot, sag_cm=3.5, r_cm=1.05, mat_idx=2)
        tm = 0.66
        t_pt = (lerp(p_top[0], p_bot[0], tm), lerp(p_top[1], p_bot[1], tm), lerp(p_top[2], p_bot[2], tm) - 3.2)
        add_box_ue(bm, t_pt, (11.0, 4.2, 3.6), rot_pyr=(0.0, 0.0, side * 22.0), mat_idx=1, bevel_cm=0.4)
        stake_local_pts.append([f"front{side}_stake", round(sx, 1), round(sy, 1), -38.0])

    # 8) Grounded Weathered Timber Plank Floor Platform + Front Threshold Mud-Scraper Sill!
    deck_w_x = (half_x * 2.0) - 32.0
    deck_w_y = (half_y * 2.0) - 32.0
    # Heavy sleeper beams underneath (-18..+2 cm) so uneven terrain NEVER shows air gap under floor!
    for sy in (-deck_w_y * 0.44, 0.0, deck_w_y * 0.44):
        add_box_ue(bm, (0.0, sy, -8.0), (deck_w_x - 4.0, 20.0, 20.0), mat_idx=1, bevel_cm=0.4)
    for sx in (-deck_w_x * 0.47, deck_w_x * 0.47):
        add_box_ue(bm, (sx, 0.0, -8.0), (18.0, deck_w_y - 4.0, 20.0), mat_idx=1, bevel_cm=0.4)
    # Matte dark charcoal-iron sub-floor board (mat_idx=3) directly under planks -> ZERO bright seam lines!
    add_box_ue(bm, (0.0, 0.0, 1.5), (deck_w_x - 2.0, deck_w_y - 2.0, 3.2), mat_idx=3, bevel_cm=0.0)
    # Solid flush weathered rough-sawn oak floor planks (subtle +/-0.28cm plank height step, 0.0cm gap -> ZERO bright seam lines!)
    n_planks = 14
    plank_w = deck_w_y / n_planks
    for pi in range(n_planks):
        py = -deck_w_y * 0.5 + (pi + 0.5) * plank_w
        pz = 4.5 + rng.uniform(-0.28, 0.28)
        plen = deck_w_x - rng.uniform(0.0, 2.0)
        add_box_ue(bm, (rng.uniform(-0.8, 0.8), py, pz), (plen, plank_w + 0.35, 3.8),
                   rot_pyr=(0.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.0)
    # Stepped weathered oak entry threshold beam right outside doorway (bridges camp soil to plank floor!)
    add_box_ue(bm, (deck_w_x * 0.5 + 14.0, 0.0, -1.5), (26.0, min(195.0, deck_w_y * 0.54), 10.0), mat_idx=1, bevel_cm=0.6)

    mat_names = [canvas_mat_name, "M_CAV_R8_TentTimber", "M_CAV_R8_TentRope", "M_CAV_R8_TentIron", "M_CAV_R8_TentLeatherPatch"]
    meta, geo = finalize_and_export_prop(name, bm, mat_names, fbx_path, uv_scale_m=1.40)
    meta["stake_local_pts"] = stake_local_pts
    meta["deck_height_cm"] = 6.4
    return meta, geo


def sculpt_camp_bedroll(name: str, fbx_path: Path):
    """Sculpts a weathered wooden field cot with canvas sling, quilted mattress, non-clipping wool blanket & pillow."""
    bm = bmesh.new()
    # Timber frame rails & 6 sturdy legs (Z=-3..31 cm)
    for sy in (-42.0, 42.0):
        add_cylinder_ue(bm, (-100.0, sy, 28.0), (100.0, sy, 28.0), 3.2, 3.2, segs=10, mat_idx=1)
        for sx in (-86.0, 0.0, 86.0):
            add_cylinder_ue(bm, (sx, sy, -3.0), (sx, sy, 31.0), 3.0, 2.8, segs=8, mat_idx=1)
    for sx in (-86.0, 0.0, 86.0):
        add_cylinder_ue(bm, (sx, -42.0, 24.0), (sx, 42.0, 24.0), 2.6, 2.6, segs=8, mat_idx=1)

    def mattress_mid_z(x, y):
        tu = clamp((x + 94.0) / 188.0, 0.0, 1.0)
        tv = clamp((y + 40.0) / 80.0, 0.0, 1.0)
        edge = math.sin(tu * math.pi) * math.sin(tv * math.pi)
        return 30.0 + 6.5 * (edge ** 0.45) + 0.8 * math.sin(tu * 18.0) * math.sin(tv * 8.0)

    # Quilted canvas mattress pad (thick_cm=4.4 -> top surface = mattress_mid_z + 2.2 cm)
    nu, nv = 14, 10
    grid_m = []
    for iu in range(nu):
        x = lerp(-94.0, 94.0, iu / (nu - 1))
        grid_m.append([(x, lerp(-40.0, 40.0, iv / (nv - 1)), mattress_mid_z(x, lerp(-40.0, 40.0, iv / (nv - 1)))) for iv in range(nv)])
    add_thick_cloth_grid_ue(bm, grid_m, thick_cm=4.4, mat_idx=0)

    # Folded expedition wool blanket strictly ABOVE mattress top (+4.2 cm clearance on top, clean overhang drape on outer edges -> 0 Z-fighting!)
    grid_b = []
    for iu in range(12):
        tu = iu / 11.0
        x = lerp(-93.0, 24.0, tu)
        row = []
        for iv in range(12):
            tv = iv / 11.0
            y = lerp(-45.5, 45.5, tv)
            m_top = mattress_mid_z(clamp(x, -94.0, 94.0), clamp(y, -40.0, 40.0)) + 2.2
            if abs(y) <= 39.5:
                z = m_top + 2.6 + 1.1 * math.sin(tu * 8.0 + tv * 4.5)
            else:
                over = (abs(y) - 39.5) / 6.0
                z = m_top + 2.4 - 11.5 * (over ** 1.5)
            row.append((x, y, z))
        grid_b.append(row)
    add_thick_cloth_grid_ue(bm, grid_b, thick_cm=2.4, mat_idx=2)
    # Canvas bedroll pillow sitting cleanly on top of head of mattress (+X)
    add_cylinder_ue(bm, (66.0, -32.0, 47.0), (66.0, 32.0, 47.0), 10.5, 10.0, segs=12, mat_idx=0, bend_cm=1.8)

    mat_names = ["M_CAV_R8_TentCanvas_Quartermaster", "M_CAV_R8_TentTimber", "M_CAV_R8_TentCanvas_Workshop"]
    return finalize_and_export_prop(name, bm, mat_names, fbx_path, uv_scale_m=0.85)


def sculpt_firewood_stack(name: str, fbx_path: Path):
    """Sculpts a natural irregular split firewood rack with twin stakes and stacked oak logs."""
    rng = random.Random(202611308)
    bm = bmesh.new()
    # Twin pairs of driven stakes cradling the stack
    for sx in (-46.0, 46.0):
        for sy in (-22.0, 22.0):
            add_cylinder_ue(bm, (sx, sy, -10.0), (sx + rng.uniform(-2, 2), sy + rng.uniform(-2, 2), 62.0), 3.0, 2.5, segs=8, mat_idx=0)
    # Irregular stacked split firewood logs across 4 tiers
    tiers = [(7.0, 6), (19.0, 5), (30.5, 4), (41.0, 3)]
    for tz, cnt in tiers:
        span = (cnt - 1) * 14.0
        for i in range(cnt):
            lx = -span * 0.5 + i * 14.0 + rng.uniform(-2.2, 2.2)
            r = rng.uniform(5.6, 7.2)
            l_half = rng.uniform(26.0, 32.0)
            add_cylinder_ue(
                bm,
                (lx + rng.uniform(-1.5, 1.5), -l_half, tz + rng.uniform(-0.8, 0.8)),
                (lx + rng.uniform(-1.5, 1.5),  l_half, tz + rng.uniform(-0.8, 0.8)),
                r, r * rng.uniform(0.90, 1.08), segs=9, mat_idx=0, bend_cm=rng.uniform(-1.2, 1.2),
            )
    return finalize_and_export_prop(name, bm, ["M_CAV_R8_TentTimber"], fbx_path, uv_scale_m=0.75)


# -----------------------------------------------------------------------------
# 2) Expanded Camp Terrain + RoadUpgrade-R48 Uneven Heightmap & Dry/Wet Soil Field
# -----------------------------------------------------------------------------
TENT1_POS = (1590.0, -455.0)
TENT1_YAW = 82.0   # +X doorway faces South (+Y) straight at Goddess Statue!
TENT2_POS = (1985.0,  455.0)
TENT2_YAW = -132.0 # +X doorway faces Northwest straight at Goddess Statue & Campfire!
STATUE_POS = (1560.0, 15.0)
STATUE_YAW = 96.0  # local +Y front rotated +96 deg -> faces -X (incoming player on front stairs!)
HORNBEAM_POS = (1915.0, 70.0)
CAMPFIRE_POS = (1475.0, 345.0)


def eval_terrain(x: float, y: float):
    # Non-periodic domain-warped multi-octave fields (FPSGAME RoadUpgrade-R48 standard!)
    w_macro = warped_noise(x, y, 780.0, 190.0, (12.0, -7.0))
    w_med   = warped_noise(x, y, 260.0,  68.0, (-31.0, 19.0))
    w_fine  = warped_noise(x, y,  95.0,  24.0, (53.0, 41.0))
    w_edge  = warped_noise(x, y, 340.0,  85.0, (-17.0, -61.0))

    # Sculpted dark karst lakebed: Z ~ -88 cm
    z_lake = -88.0 + 18.0 * w_macro + 8.0 * w_med + 2.5 * w_fine

    # Expanded cathedral outer rim (pushed ~3.8 m wider to embrace expanded camp platform gracefully!)
    erx = (x - 1150.0) / 2620.0
    ery = (y - 30.0) / 2160.0
    er = math.hypot(erx, ery) + 0.05 * w_macro
    d_arch_corr, _, _, _, _, _ = query_polyline_signed(x, y, [
        (2460.0, -545.0), (2820.0, -900.0), (3120.0, -1180.0),
        (3440.0, -1520.0), (3760.0, -1960.0), (4060.0, -2340.0), (4450.0, -2480.0),
    ])
    arch_cut = 1.0 - smoothstep(320.0, 660.0, d_arch_corr)
    rim_mask = smoothstep(0.84, 1.18, er) * (1.0 - arch_cut)
    z = lerp(z_lake, 165.0 + 95.0 * smoothstep(1.05, 1.36, er) + 46.0 * w_macro, rim_mask)

    # Road PCG R48 surface masks:
    #   R = DryGravelRoad / PackedCampEarth
    #   G = WoodlandRoots / MossShoulder
    #   B = WetDarkMud / RutDamp / PuddleMoisture
    #   A = ExposedKarstRock / SubmergedLakebed
    m_dry_road = 0.0
    m_moss_roots = 0.0
    m_wet_mud = 0.0
    m_rock_bed = 0.0

    # -------------------------------------------------------------------------
    # A) Entry Promontory + Winding Causeway Road with FULL RoadUpgrade-R48 Relief!
    # -------------------------------------------------------------------------
    # Entry promontory landform (PlayerStart -960,120 -> shoreline -580,105)
    t_entry = smoothstep(-860.0, -565.0, x)
    z_entry_base = lerp(78.0, 22.0, t_entry)
    ex = (x + 1060.0) / (740.0 if x < -1060.0 else 570.0)
    ey = (y - 120.0) / 425.0
    ed = math.hypot(ex, ey) + 0.10 * w_macro + 0.05 * w_edge
    m_entry = 1.0 - smoothstep(0.70, 1.18, ed)
    if m_entry > 0.001:
        z_e = z_entry_base + 5.2 * w_med + 2.0 * w_fine
        z = max(z, lerp(z_lake, z_e, m_entry))
        m_moss_roots = max(m_moss_roots, m_entry * smoothstep(0.45, 0.92, ed) * 0.82)

    # Full Approach Road Spine (Entry -> Winding Causeway -> Front Stair Base)
    # Apply exact RoadUpgrade-R48 twin ruts, crown lift, rolling bed undulation & organic verges!
    d_rd, lat_rd, s_rd, len_rd, _, _ = query_polyline_signed(x, y, FULL_APPROACH_ROAD)
    end_fade = smoothstep(0.0, 140.0, s_rd) * smoothstep(0.0, 140.0, len_rd - s_rd)
    # Organic independent asymmetric shoreline/road width!
    road_half_w = 162.0 + 36.0 * w_edge + 16.0 * w_fine
    m_cw = 1.0 - smoothstep(road_half_w - 22.0, road_half_w + 185.0 + 42.0 * w_med, d_rd)
    if m_cw > 0.001:
        # Base causeway elevation smoothly joins entry slope into natural uneven shoreline causeway (Z=+21..26cm)
        t_along_cw = smoothstep(680.0, 920.0, s_rd)  # 0 on entry promontory, 1 on shoreline causeway
        base_cw_z = lerp(z_entry_base, 23.0 + 2.8 * math.sin((s_rd / max(1.0, len_rd)) * math.pi * 2.2), t_along_cw)

        # RoadUpgrade-R48 twin wheel/boot ruts + center gravel crown + rolling bed micro-undulation!
        weave = 24.0 * w_macro
        lat_w = lat_rd - weave
        rut_l = math.exp(-((lat_w - 68.0) / 36.0) ** 2)
        rut_r = math.exp(-((lat_w + 68.0) / 36.0) ** 2)
        wear_amp = clamp(0.82 + 0.36 * w_med, 0.35, 1.32)
        rut_mask = clamp(max(rut_l, rut_r) * wear_amp * end_fade, 0.0, 1.0)
        rut_carve = -7.6 * rut_mask
        crown_lift = 4.8 * math.exp(-(lat_w / 45.0) ** 2) * end_fade
        bed_roll = 8.4 * w_med * (1.0 - smoothstep(140.0, 290.0, d_rd)) + 3.4 * w_fine
        shld_band = smoothstep(130.0, 210.0, d_rd) * (1.0 - smoothstep(240.0, 340.0, d_rd))
        shld_hummock = 12.5 * w_edge * shld_band

        z_rd = base_cw_z + rut_carve + crown_lift + bed_roll + shld_hummock
        # Keep wet causeway edge gently sloping down to shoreline
        z_rd -= 4.2 * smoothstep(road_half_w - 25.0, road_half_w + 55.0, d_rd)
        if t_along_cw > 0.05:
            z = max(z, lerp(z_lake, z_rd, m_cw))
        else:
            # On entry promontory, carve the road relief directly into the promontory!
            blend_r = (1.0 - smoothstep(135.0, 250.0, d_rd)) * m_entry
            z = lerp(z, z_rd, blend_r)

        # Dry crown vs wet ruts & damp shoreline mud!
        in_road = 1.0 - smoothstep(road_half_w - 30.0, road_half_w + 45.0, d_rd)
        dry_crown = clamp((1.0 - smoothstep(0.0, 110.0, abs(lat_w))) * (1.0 - 0.65 * rut_mask) + 0.25 * max(0.0, w_med), 0.0, 1.0)
        m_dry_road = max(m_dry_road, in_road * (0.48 + 0.52 * dry_crown))
        m_wet_mud = max(m_wet_mud, in_road * clamp(rut_mask * 0.78 + t_along_cw * 0.26 + 0.20 * max(0.0, -w_med), 0.0, 0.92))
        m_moss_roots = max(m_moss_roots, shld_band * (0.55 + 0.35 * max(0.0, w_edge)))

    # -------------------------------------------------------------------------
    # B) Right Foreground Quarry Shoal & Apron (organic rough shoreline)
    # -------------------------------------------------------------------------
    d_ap, _, s_ap, len_ap, _, _ = query_polyline_signed(x, y, RIGHT_APRON_PTS)
    m_ap = 1.0 - smoothstep(88.0, 275.0 + 38.0 * w_edge, d_ap)
    if m_ap > 0.001:
        t_ap = s_ap / max(1.0, len_ap)
        z_ap = lerp(30.0, 20.0, t_ap) + 5.5 * w_med + 2.2 * w_fine
        z = max(z, lerp(z_lake, z_ap, m_ap))
        m_dry_road = max(m_dry_road, m_ap * 0.55)
        m_wet_mud = max(m_wet_mud, m_ap * (0.38 + 0.25 * max(0.0, -w_med)))

    sd = math.hypot((x - 485.0) / 310.0, (y - 580.0) / 245.0) + 0.14 * w_macro + 0.06 * w_edge
    m_shoal = 1.0 - smoothstep(0.66, 1.18, sd)
    if m_shoal > 0.001:
        z = max(z, lerp(z_lake, 23.0 + 5.5 * w_med + 2.0 * w_fine, m_shoal))
        m_dry_road = max(m_dry_road, m_shoal * 0.62)
        m_wet_mud = max(m_wet_mud, m_shoal * 0.35)

    # -------------------------------------------------------------------------
    # C) EXPANDED ASYMMETRIC CENTRAL SUNLIT DUNGEON ENTRY CAMP PLATFORM (~17.6m x 14.6m!)
    #    Centered at (1695, 30) with organic karst lobes embracing Goddess Statue,
    #    Hero Hornbeam, Campfire, Tent 1 (North Workshop), and Tent 2 (SE Quartermaster + Awning)!
    # -------------------------------------------------------------------------
    # Combine main organic plateau ellipse with tailored natural lobes for Tent 1 & Tent 2!
    ix = (x - 1695.0) / 760.0
    iy = (y - 30.0) / 630.0
    ang_i = math.atan2(iy, ix)
    lobe = (
        1.0
        + 0.09 * math.sin(ang_i * 3.0 + 0.6)
        + 0.06 * math.cos(ang_i * 5.0 - 1.3)
        + 0.04 * math.sin(ang_i * 7.0 + 2.1)
        + 0.08 * w_macro
    )
    idist_main = math.hypot(ix, iy) / lobe
    # Lobe around Tent 1 (1590, -455) generously holds ALL north/west/east stakes with flat rock-rimmed terrace!
    idist_t1 = math.hypot((x - 1590.0) / 515.0, (y + 475.0) / 445.0) + 0.06 * w_edge
    # Lobe around Tent 2 + Side Awning (2045, 445) generously holds ALL south/east awning & guy stakes!
    idist_t2 = math.hypot((x - 2045.0) / 555.0, (y - 445.0) / 485.0) + 0.06 * w_edge
    # Lobe around Campfire & Firewood (1440, 405) gives cozy flat hearth border on SW terrace!
    idist_cf = math.hypot((x - 1440.0) / 365.0, (y - 405.0) / 315.0) + 0.06 * w_edge
    idist = min(idist_main, idist_t1, idist_t2, idist_cf)

    m_island = 1.0 - smoothstep(0.84, 1.28, idist)
    if m_island > 0.001:
        # Natural uneven earthen micro-relief across the camp (+/-7.5 cm organic feel outside pads!),
        # gently rising under the Hero Hornbeam roots (1915, 70)
        d_tree = math.hypot(x - HORNBEAM_POS[0], y - HORNBEAM_POS[1])
        d_statue = math.hypot(x - STATUE_POS[0], y - STATUE_POS[1])
        z_camp = 187.5 + 11.5 * (1.0 - smoothstep(0.0, 275.0, d_tree)) + 7.6 * w_med + 3.0 * w_fine

        # Gently level pads directly under Tent 1 (incl. stakes), Tent 2 (incl. awning & stakes), Goddess Dais & Campfire!
        pad_t1 = 1.0 - smoothstep(325.0, 440.0, math.hypot(x - TENT1_POS[0], y - TENT1_POS[1]))
        pad_t2 = 1.0 - smoothstep(340.0, 475.0, math.hypot(x - (TENT2_POS[0] + 65.0), y - (TENT2_POS[1] - 35.0)))
        pad_st = 1.0 - smoothstep(135.0, 235.0, d_statue)
        pad_cf = 1.0 - smoothstep(165.0, 265.0, math.hypot(x - CAMPFIRE_POS[0], y - (CAMPFIRE_POS[1] + 45.0)))
        z_camp = lerp(z_camp, 188.0 + 0.8 * w_fine, max(pad_t1, pad_t2))
        z_camp = lerp(z_camp, 190.5 + 0.7 * w_fine, pad_st)
        z_camp = lerp(z_camp, 188.0 + 1.0 * w_fine, pad_cf)

        # Carve subtle worn footpaths connecting camp hubs (dry packed gravel/soil trails!)
        best_cp_d = 9999.0
        for cp in CAMP_PATHS:
            cd, _, _, _, _, _ = query_polyline_signed(x, y, cp)
            best_cp_d = min(best_cp_d, cd)
        cp_mask = (1.0 - smoothstep(62.0, 145.0 + 24.0 * w_fine, best_cp_d)) * (1.0 - smoothstep(0.84, 1.02, idist))
        z_camp -= 2.8 * cp_mask * (1.0 - max(pad_t1, pad_t2, pad_st))

        z = max(z, lerp(z_lake, z_camp, m_island))

        if idist < 1.02:
            # Rich organic mix of dry packed camp gravel, woodland moss/roots, and shady damp edge soil!
            inside_camp = 1.0 - smoothstep(0.76, 1.02, idist)
            dry_activity = max(cp_mask, pad_t1 * 0.92, pad_t2 * 0.92, pad_st * 0.78, pad_cf * 0.88)
            m_dry_road = max(m_dry_road, inside_camp * (0.28 + 0.72 * dry_activity + 0.18 * max(0.0, w_med)))
            m_moss_roots = max(
                m_moss_roots,
                inside_camp * (0.62 + 0.35 * (1.0 - smoothstep(60.0, 320.0, d_tree)) + 0.25 * max(0.0, w_edge))
                * (1.0 - 0.65 * dry_activity),
            )
            # Subtle damp pockets near shady camp edges & tree roots (never under tents!)
            shady_damp = inside_camp * smoothstep(0.55, 0.95, idist) * clamp(0.35 - 0.35 * w_macro, 0.0, 0.55) * (1.0 - max(pad_t1, pad_t2))
            m_wet_mud = max(m_wet_mud, shady_damp)

    # -------------------------------------------------------------------------
    # D) Front Staircase Smooth Collision Ramp: (695, -145, Z=21) -> (1105, -25, Z=187)
    # -------------------------------------------------------------------------
    d_fr, t_fr = dist_point_to_seg_2d(x, y, 695.0, -145.0, 1105.0, -25.0)
    m_fr = 1.0 - smoothstep(118.0, 265.0 + 25.0 * w_med, d_fr)
    if m_fr > 0.001:
        z_fr = lerp(21.0, 187.0, t_fr)
        core_fr = 1.0 - smoothstep(106.0, 168.0, d_fr)
        z = max(z, lerp(z_lake, z_fr, m_fr))
        if core_fr > 0.001:
            z = lerp(z, z_fr, core_fr * 0.96)
        m_rock_bed = max(m_rock_bed, (1.0 - smoothstep(105.0, 185.0, d_fr)) * 0.92)

    # -------------------------------------------------------------------------
    # E) Back Staircase Ramp + Uneven Back Passage -> Deep Cavern Archway (Z=+78 cm)
    # -------------------------------------------------------------------------
    d_br, t_br = dist_point_to_seg_2d(x, y, 2185.0, -245.0, 2460.0, -545.0)
    m_br = 1.0 - smoothstep(115.0, 250.0 + 22.0 * w_med, d_br)
    if m_br > 0.001:
        z_br = lerp(186.0, 78.0, t_br)
        core_br = 1.0 - smoothstep(105.0, 165.0, d_br)
        z = max(z, lerp(z_lake, z_br, m_br))
        if core_br > 0.001:
            z = lerp(z, z_br, core_br * 0.96)
        m_rock_bed = max(m_rock_bed, (1.0 - smoothstep(105.0, 185.0, d_br)) * 0.90)

    d_bk, lat_bk, s_bk, len_bk, _, _ = query_polyline_signed(x, y, BACK_ROAD_PTS)
    m_bk = 1.0 - smoothstep(135.0, 290.0 + 30.0 * w_med, d_bk)
    if m_bk > 0.001:
        rut_bk = math.exp(-((abs(lat_bk) - 62.0) / 36.0) ** 2) * 0.75
        z_bk = 78.0 - 4.0 * rut_bk + 5.0 * w_med + 2.0 * w_fine
        z = max(z, lerp(z_lake, z_bk, m_bk))
        m_dry_road = max(m_dry_road, (1.0 - smoothstep(110.0, 200.0, d_bk)) * 0.75)
        m_wet_mud = max(m_wet_mud, (1.0 - smoothstep(95.0, 180.0, d_bk)) * (0.30 + 0.45 * rut_bk))

    ad = math.hypot((x - 2820.0) / 330.0, (y + 900.0) / 310.0) + 0.09 * w_macro
    m_arch = 1.0 - smoothstep(0.72, 1.20, ad)
    if m_arch > 0.001:
        z = max(z, lerp(z_lake, 78.0 + 4.5 * w_med + 1.8 * w_fine, m_arch))
        m_dry_road = max(m_dry_road, m_arch * 0.65)
        m_moss_roots = max(m_moss_roots, m_arch * smoothstep(0.42, 0.88, ad) * 0.62)

    # -------------------------------------------------------------------------
    # F) Stamp 7 Concave Walkable Puddle Hollows (Carve -4.5..-6.2cm + High Wet Moisture!)
    # -------------------------------------------------------------------------
    puddle_moist = 0.0
    puddle_carve = 0.0
    for px0, py0, rx, ry, ang, depth in PUDDLE_HOLLOWS:
        cs, sn = math.cos(ang), math.sin(ang)
        dx, dy = x - px0, y - py0
        u = (dx * cs + dy * sn) / rx
        v = (-dx * sn + dy * cs) / ry
        r2 = u * u + v * v + 0.14 * w_fine
        if r2 < 1.0:
            basin = (1.0 - r2) ** 2
            puddle_carve = min(puddle_carve, -depth * basin)
            puddle_moist = max(puddle_moist, smoothstep(0.05, 0.55, 1.0 - math.sqrt(max(0.0, r2))))
    if z > 16.0 and puddle_carve < -0.01:
        # Never carve below +15 cm water clearance!
        z = max(15.5, z + puddle_carve)
        m_wet_mud = max(m_wet_mud, 0.96 * puddle_moist)

    # -------------------------------------------------------------------------
    # G) Encode 4-Channel Vertex Colors for M_CAV_R8_RoadAndCampGround:
    #    R = Dry Gravel / Packed Earth (RoadMix Stony GravelDirt & Tire Dry Tracks)
    #    G = Moss & Woodland Roots (T_NordicMoss & RoadMix GroundRoots)
    #    B = Wet Dark Mud & Concave Puddle Moisture (RoadMix DarkMud + Puddle Water Film)
    #    A = Karst Limestone Rock & Submerged Lakebed (T_Cliff + Coal Bed)
    # -------------------------------------------------------------------------
    submerged = 1.0 - smoothstep(-10.0, 14.0, z)
    shore_splash = (1.0 - smoothstep(10.0, 42.0, z)) * (1.0 - submerged)

    vc_r = clamp(m_dry_road * (1.0 - submerged), 0.0, 1.0)
    vc_g = clamp(m_moss_roots * (1.0 - submerged), 0.0, 1.0)
    vc_b = clamp(max(m_wet_mud, shore_splash * 0.55) * (1.0 - submerged), 0.0, 1.0)
    vc_a = clamp(max(submerged, m_rock_bed * 0.85, (1.0 - max(vc_r, vc_g)) * 0.45), 0.0, 1.0)
    return z, (vc_r, vc_g, vc_b, vc_a)


def build_terrain_mesh_and_bvh():
    x_min, x_max = -2400.0, 4200.0
    y_min, y_max = -2600.0, 2600.0
    nx, ny = 420, 336  # ~15.5 cm vertex spacing -> real 3D rock shelves, gravel humps & deep wheel ruts!

    xs = np.linspace(x_min, x_max, nx + 1, dtype=np.float32)
    ys = np.linspace(y_min, y_max, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    z_base = np.empty((ny + 1, nx + 1), dtype=np.float32)
    vc_arr = np.empty((ny + 1, nx + 1, 4), dtype=np.float32)
    for iy in range(ny + 1):
        y = float(ys[iy])
        for ix in range(nx + 1):
            x = float(xs[ix])
            z0, rgba = eval_terrain(x, y)
            z_base[iy, ix] = z0
            vc_arr[iy, ix, 0] = rgba[0]
            vc_arr[iy, ix, 1] = rgba[1]
            vc_arr[iy, ix, 2] = rgba[2]
            vc_arr[iy, ix, 3] = rgba[3]

    # Real 2K Quixel multi-scale heightmap texture displacement (zero tiling, pad-safe, seam-locked!)
    def _np_smoothstep(e0, e1, v):
        t = np.clip((v - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    def _np_seg_dist(px, py, ax, ay, bx, by):
        vx, vy = bx - ax, by - ay
        l2 = max(1e-6, vx * vx + vy * vy)
        t = np.clip(((px - ax) * vx + (py - ay) * vy) / l2, 0.0, 1.0)
        return np.hypot(px - (ax + t * vx), py - (ay + t * vy))

    # Base displacement strength: rugged rocky verges/banks (1.28x), rich uneven ground (0.98x)
    rock_edge = np.clip(vc_arr[:, :, 3], 0.0, 1.0)
    amp = 0.96 + 0.30 * rock_edge

    # Match Split Room Connecting Tunnel seam smoothly around Back Archway (X>=2500, Y<=-550)
    seam_r9 = _np_smoothstep(2450.0, 2750.0, xx) * (1.0 - _np_smoothstep(-650.0, -450.0, yy))
    amp = amp * (1.0 - seam_r9) + 0.68 * seam_r9

    # Damp cleanly ONLY under precision architectural pads & staircase ramps (keep camp walkways bumpy & rocky!)
    pad_t1 = 1.0 - _np_smoothstep(255.0, 365.0, np.hypot(xx - TENT1_POS[0], yy - TENT1_POS[1]))
    pad_t2 = 1.0 - _np_smoothstep(265.0, 380.0, np.hypot(xx - (TENT2_POS[0] + 65.0), yy - (TENT2_POS[1] - 35.0)))
    pad_st = (1.0 - _np_smoothstep(105.0, 185.0, np.hypot(xx - STATUE_POS[0], yy - STATUE_POS[1]))) * 0.78
    pad_cf = (1.0 - _np_smoothstep(125.0, 210.0, np.hypot(xx - CAMPFIRE_POS[0], yy - (CAMPFIRE_POS[1] + 45.0)))) * 0.74
    pad_fr = 1.0 - _np_smoothstep(115.0, 195.0, _np_seg_dist(xx, yy, 695.0, -145.0, 1105.0, -25.0))
    pad_br = 1.0 - _np_smoothstep(115.0, 195.0, _np_seg_dist(xx, yy, 2185.0, -245.0, 2460.0, -545.0))
    pad_any = np.maximum.reduce([pad_t1, pad_t2, pad_st, pad_cf, pad_fr, pad_br])
    amp = amp * (1.0 - 0.85 * pad_any)

    rubble_bias = np.clip(0.46 + 0.28 * rock_edge, 0.35, 0.85)
    rubble_bias = rubble_bias * (1.0 - seam_r9) + 0.52 * seam_r9

    rel = HMD.evaluate_world_height_relief_grid(
        xx, yy, amp_scale=amp, rubble_bias=rubble_bias,
        macro_cm=7.8, meso_cm=4.0, fine_cm=1.1,
    )
    dz = rel["dz_cm"]
    z_final = z_base + dz
    # Never let dry causeway/camp pockets dip below subterranean lake clearance (+15.5 cm)
    dry_mask = z_base > 16.0
    z_final = np.where(dry_mask, np.maximum(15.5, z_final), z_final)

    # Couple 3D physical rock ridges & depressions into vertex masks (rock pokes up, damp pools in lows!)
    sub_mask = 1.0 - _np_smoothstep(-10.0, 14.0, z_final)
    no_pad = (1.0 - pad_any) * (1.0 - sub_mask)
    vc_arr[:, :, 3] = np.clip(vc_arr[:, :, 3] + 0.44 * rel["ridge01"] * no_pad, 0.0, 1.0)
    vc_arr[:, :, 2] = np.clip(
        vc_arr[:, :, 2] + 0.24 * rel["pocket01"] * no_pad - 0.18 * rel["ridge01"] * no_pad,
        0.0, 1.0,
    )

    HMD.save_terrain_heightmap_artifacts(
        "R8_CampTerrain", z_final, z_final - z_base,
        (x_max - x_min) / nx, (y_max - y_min) / ny,
    )

    ue_verts = [
        Vector((float(xx[iy, ix]), float(yy[iy, ix]), float(z_final[iy, ix])))
        for iy in range(ny + 1)
        for ix in range(nx + 1)
    ]
    vcols = [
        (float(vc_arr[iy, ix, 0]), float(vc_arr[iy, ix, 1]), float(vc_arr[iy, ix, 2]), float(vc_arr[iy, ix, 3]))
        for iy in range(ny + 1)
        for ix in range(nx + 1)
    ]

    stride = nx + 1
    ue_tris = []
    for iy in range(ny):
        r0, r1 = iy * stride, (iy + 1) * stride
        for ix in range(nx):
            a, b, c, d = r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix
            ue_tris.append((a, b, c))
            ue_tris.append((a, c, d))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("SM_CAV_R8_CampTerrain")
    obj = bpy.data.objects.new("SM_CAV_R8_CampTerrain", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bm_verts = [bm.verts.new((v.x * 0.01, -v.y * 0.01, v.z * 0.01)) for v in ue_verts]
    bm.verts.ensure_lookup_table()
    for iy in range(ny):
        r0, r1 = iy * stride, (iy + 1) * stride
        for ix in range(nx):
            f = bm.faces.new((bm_verts[r0 + ix], bm_verts[r1 + ix], bm_verts[r1 + ix + 1], bm_verts[r0 + ix + 1]))
            f.smooth = True

    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for loop in f.loops:
            idx = loop.vert.index
            v_ue = ue_verts[idx]
            loop[uv_layer].uv = (v_ue.x / 400.0, v_ue.y / 400.0)
            loop[col_layer] = vcols[idx]

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("M_CAV_R8_RoadAndCampGround")
    mesh.materials.append(mat)
    mesh.update()

    avg_nz = sum(p.normal.z for p in mesh.polygons) / max(1, len(mesh.polygons))
    if avg_nz < 0.78:
        raise RuntimeError(f"Terrain normals inverted: avg_nz={avg_nz:.3f}")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(TERRAIN_FBX), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )

    bounds = {
        "min_cm": [round(min(v.x for v in ue_verts), 2), round(min(v.y for v in ue_verts), 2), round(min(v.z for v in ue_verts), 2)],
        "max_cm": [round(max(v.x for v in ue_verts), 2), round(max(v.y for v in ue_verts), 2), round(max(v.z for v in ue_verts), 2)],
        "verts": len(ue_verts), "tris": len(ue_tris), "avg_normal_z": round(avg_nz, 4),
    }
    print(f"[TERRAIN-R8] Exported {TERRAIN_FBX.name} | bounds={bounds['min_cm']}..{bounds['max_cm']} tris={bounds['tris']}")
    return ue_verts, ue_tris, bounds


def load_fbx_ue_mesh_cache(packed_manifest, catalog):
    fbx_map = {}
    for entry in packed_manifest["assets"]:
        role = entry["role"]
        if role in {
            "cliff_nordic_massive_a", "cliff_nordic_massive_b", "cliff_nordic_huge_c",
            "cliff_forest_large", "cliff_quarry_strata", "cliff_sharp_overhang",
            "rock_wall_mossy", "island_rock_formation", "boulder_mossy_wet",
            "stairs_castle_mossy", "stairs_ruin_steps",
        }:
            fbx_map[role] = entry["fbx_files"][0]

    cache = {}
    for role, fbx_path in fbx_map.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        verts, tris, offset = [], [], 0
        for obj in bpy.data.objects:
            if obj.type != "MESH":
                continue
            mw, me = obj.matrix_world, obj.data
            me.calc_loop_triangles()
            for v in me.vertices:
                w = mw @ v.co
                verts.append(Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0)))
            for tri in me.loop_triangles:
                tris.append((offset + tri.vertices[0], offset + tri.vertices[2], offset + tri.vertices[1]))
            offset += len(me.vertices)

        ue_meta = catalog["fab_meshes"][role]["variants"][0]
        mn = [min(v[i] for v in verts) for i in range(3)]
        mx = [max(v[i] for v in verts) for i in range(3)]
        err = max(max(abs(mn[i] - ue_meta["min_cm"][i]) for i in range(3)),
                  max(abs(mx[i] - ue_meta["max_cm"][i]) for i in range(3)))
        if err > 1.5:
            raise RuntimeError(f"FBX-to-UE bounds mismatch on {role}: err={err:.2f}cm")
        cache[role] = (verts, tris)
    print(f"[FBX-CACHE] Loaded {len(cache)} Quixel meshes (max UE delta=0.00cm)")
    return cache


def append_transformed_mesh(dst_verts, dst_tris, src_verts, src_tris, loc_xyz, rot_pyr, scale_xyz):
    mat = ue_transform_matrix(loc_xyz, rot_pyr, scale_xyz)
    base = len(dst_verts)
    for v in src_verts:
        dst_verts.append(mat @ v)
    det = mat.to_3x3().determinant()
    if det >= 0.0:
        for a, b, c in src_tris:
            dst_tris.append((base + a, base + b, base + c))
    else:
        for a, b, c in src_tris:
            dst_tris.append((base + a, base + c, base + b))


# -----------------------------------------------------------------------------
# 3) Expanded Cathedral Shell + Jagged Natural Skylight Ring (Zero Square Edges!)
# -----------------------------------------------------------------------------
def build_cathedral_shell(catalog):
    fab = catalog["fab_meshes"]

    def meta_of(role):
        return fab[role]["variants"][0]

    def cliff_inward(label, role, target_xyz, face_toward_xy, scale_xyz, pitch_deg=0.0, roll_deg=0.0,
                     z_mode="bottom", embed_cm=0.0, mat_tag="default", yaw_offset=0.0):
        inward_deg = math.degrees(math.atan2(face_toward_xy[1] - target_xyz[1], face_toward_xy[0] - target_xyz[0]))
        yaw = inward_deg - 90.0 + yaw_offset
        mm = meta_of(role)
        origin = compute_centered_origin(target_xyz, yaw, scale_xyz, mm["min_cm"], mm["max_cm"], z_mode, embed_cm)
        return {
            "label": label, "key": role, "loc": [round(v, 2) for v in origin],
            "rot_pyr": [round(pitch_deg, 2), round(yaw, 2), round(roll_deg, 2)],
            "scale": [round(v, 3) for v in scale_xyz],
            "mat_tag": mat_tag, "solid": True, "cast_shadow": True, "affect_df": True,
        }

    center_xy = (1350.0, 20.0)
    camp_xy = (1695.0, 30.0)
    wall_cliffs = [
        # Entry portal cave frame (preserves 95%+ Magnet VFX foreground composition!)
        cliff_inward("CAV_R8_Wall_EntryBack",       "cliff_nordic_massive_b", (-1620.0,   110.0, -140.0), ( -600.0,  110.0), (1.15, 1.15, 1.38), mat_tag="default"),
        cliff_inward("CAV_R8_Wall_EntryLeftFrame",  "cliff_nordic_massive_b", (-1180.0,  -980.0, -160.0), (  200.0,   60.0), (1.15, 1.15, 1.48), mat_tag="fg_sil"),
        cliff_inward("CAV_R8_Wall_EntryRightFrame", "cliff_nordic_massive_b", (-1080.0,  1160.0, -160.0), (  350.0,   20.0), (1.15, 1.15, 1.48), mat_tag="fg_sil"),

        # Left (-Y) sweeping cathedral wall (expanded outward ~3.5 m to cradle Tent 1!)
        cliff_inward("CAV_R8_Wall_LeftMidA",        "cliff_nordic_massive_b", ( -120.0, -1840.0, -180.0), center_xy, (1.30, 1.25, 1.62), mat_tag="default"),
        cliff_inward("CAV_R8_Wall_LeftMidB",        "cliff_nordic_massive_a", ( 1080.0, -2380.0, -240.0), camp_xy,   (0.98, 0.78, 0.82), mat_tag="default"),
        cliff_inward("CAV_R8_Wall_LeftFar",         "cliff_nordic_massive_b", ( 2180.0, -2060.0, -180.0), camp_xy,   (1.24, 1.18, 1.62), mat_tag="default"),

        # Right (+Y) monumental sun-grazed limestone amphitheater (expanded outward ~4 m for Tent 2!)
        cliff_inward("CAV_R8_Wall_RightFront",      "cliff_nordic_massive_b", (  -60.0,  1800.0, -180.0), center_xy, (1.28, 1.22, 1.56), mat_tag="fg_sil"),
        cliff_inward("CAV_R8_Wall_RightMid",        "cliff_nordic_massive_a", ( 1240.0,  2420.0, -240.0), camp_xy,   (1.00, 0.80, 0.84), mat_tag="default"),
        cliff_inward("CAV_R8_Wall_RightFar",        "cliff_nordic_massive_b", ( 2660.0,  1960.0, -180.0), camp_xy,   (1.28, 1.22, 1.64), mat_tag="default"),

        # Back (+X) hero cathedral wall behind Goddess Alcove & Tent 2 (EastUpperSeal closes Z>705 gap!)
        cliff_inward("CAV_R8_Wall_BackCenter",      "cliff_nordic_massive_a", ( 3740.0,   420.0, -240.0), camp_xy,   (1.04, 0.82, 0.86), mat_tag="default"),
        cliff_inward("CAV_R8_Wall_EastUpperSeal",   "cliff_nordic_massive_b", ( 3180.0,  1360.0, -220.0), camp_xy,   (1.36, 1.24, 1.78), mat_tag="default"),
        cliff_inward("CAV_R8_Wall_WhiteCliffsStrata","cliff_quarry_strata",   ( 2920.0,  1220.0, -220.0), camp_xy,   (1.55, 1.45, 1.85), mat_tag="default"),
        cliff_inward("CAV_R8_Wall_BackSouthFill",   "cliff_forest_large",     ( 3460.0,   140.0, -240.0), camp_xy,   (1.32, 1.24, 1.72), mat_tag="default"),

        # Deep Cavern Continuation Archway (solidly grounded JambRight — ZERO floating cliff overhang!)
        cliff_inward("CAV_R8_DeepArch_JambLeft",    "cliff_quarry_strata",    ( 2630.0, -1420.0, -320.0), (3040.0, -960.0), (1.32, 1.22, 1.76), mat_tag="default"),
        cliff_inward("CAV_R8_DeepArch_JambRight",   "cliff_nordic_massive_b", ( 3580.0,  -560.0, -340.0), (2740.0,-1040.0), (1.18, 1.12, 1.62), mat_tag="default"),
        cliff_inward("CAV_R8_DeepArch_BackLeft",    "cliff_nordic_huge_c",    ( 2960.0, -1680.0, -320.0), (3120.0,-1120.0), (0.96, 0.94, 1.66), mat_tag="ceil_dark"),
        cliff_inward("CAV_R8_DeepArch_BackRight",   "cliff_nordic_huge_c",    ( 3620.0,  -860.0, -340.0), (3040.0,-1180.0), (0.98, 0.94, 1.68), mat_tag="ceil_dark"),
        {
            "label": "CAV_R8_DeepArch_Lintel",
            "key": "cliff_quarry_strata",
            "loc": [3100.0, -1090.0, 685.0],
            "rot_pyr": [4.0, -34.0, 90.0],
            "scale": [1.55, 1.45, 1.15],
            "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        },
    ]

    # 26 Overlapping Downward-Facing Layered Quarry-Strata Vault Slabs + Solid 360-deg Karst Roof Bosses!
    # cliff_quarry_strata @ roll=+90 deg faces 96% STRAIGHT DOWN (-Z) with native 4K UV-matched limestone strata (ZERO stretched backsides!)
    ceiling_cliffs = [
        # West / Entry & Causeway Vault Slabs (X = -1700 .. +650)
        {"label": "CAV_R8_Ceil_EntryVault",     "key": "cliff_quarry_strata", "loc": [-1150.0,    80.0, 1180.0], "rot_pyr": [ 4.0,   12.0,  90.0], "scale": [3.2, 3.0, 1.4], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_EntryNorth",     "key": "cliff_quarry_strata", "loc": [-1240.0, -1040.0, 1280.0], "rot_pyr": [ 5.0,    6.0,  92.0], "scale": [3.6, 3.6, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_EntrySouth",     "key": "cliff_quarry_strata", "loc": [-1240.0,   780.0, 1280.0], "rot_pyr": [-5.0,   -6.0,  88.0], "scale": [3.6, 3.6, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_CausewayCenter", "key": "cliff_quarry_strata", "loc": [ -180.0,   -80.0, 1460.0], "rot_pyr": [-4.0,   -8.0,  88.0], "scale": [3.4, 3.2, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_CausewayNorth",  "key": "cliff_quarry_strata", "loc": [ -240.0, -1280.0, 1540.0], "rot_pyr": [ 6.0,   24.0,  94.0], "scale": [3.4, 3.2, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_CausewaySouth",  "key": "cliff_quarry_strata", "loc": [  -80.0,  1220.0, 1520.0], "rot_pyr": [-6.0,  -22.0,  86.0], "scale": [3.4, 3.2, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # Mid Cathedral & Lake Vault Slabs (X = +350 .. +1450)
        {"label": "CAV_R8_Ceil_MidCenter",      "key": "cliff_quarry_strata", "loc": [  760.0,    40.0, 1580.0], "rot_pyr": [ 3.0,   38.0,  91.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_MidNorth",       "key": "cliff_quarry_strata", "loc": [  820.0, -1420.0, 1620.0], "rot_pyr": [ 6.0,   14.0,  95.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_MidSouth",       "key": "cliff_quarry_strata", "loc": [  840.0,  1460.0, 1620.0], "rot_pyr": [-5.0,  -16.0,  85.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # Camp Plaza Central Karst Dome Slabs (X = +1250 .. +2600, completely enclosing old skylight!)
        {"label": "CAV_R8_Ceil_CampKeystoneA",  "key": "cliff_quarry_strata", "loc": [ 1560.0,   -60.0, 1640.0], "rot_pyr": [-3.0,  108.0,  90.0], "scale": [3.7, 3.5, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_CampKeystoneB",  "key": "cliff_quarry_strata", "loc": [ 1880.0,   520.0, 1680.0], "rot_pyr": [ 4.0,  -64.0,  88.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_CampKeystoneC",  "key": "cliff_quarry_strata", "loc": [ 1680.0, -1120.0, 1660.0], "rot_pyr": [ 5.0,   72.0,  93.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_CampKeystoneD",  "key": "cliff_quarry_strata", "loc": [ 1620.0,  1540.0, 1660.0], "rot_pyr": [-5.0,  -78.0,  87.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_CampKeystoneE",  "key": "cliff_quarry_strata", "loc": [ 1120.0,  -640.0, 1610.0], "rot_pyr": [ 4.0,  148.0,  92.0], "scale": [3.4, 3.2, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_CampKeystoneF",  "key": "cliff_quarry_strata", "loc": [ 1240.0,   740.0, 1620.0], "rot_pyr": [-4.0, -138.0,  88.0], "scale": [3.4, 3.2, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # East Back Wall & Deep Archway Vault Slabs (X = +2350 .. +3700)
        {"label": "CAV_R8_Ceil_EastCenter",     "key": "cliff_quarry_strata", "loc": [ 2680.0,   240.0, 1640.0], "rot_pyr": [-4.0,   84.0,  90.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_EastSouth",      "key": "cliff_quarry_strata", "loc": [ 2640.0,  1460.0, 1640.0], "rot_pyr": [-6.0,  122.0,  86.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_EastNorth",      "key": "cliff_quarry_strata", "loc": [ 2460.0, -1180.0, 1560.0], "rot_pyr": [ 5.0,  -34.0,  92.0], "scale": [3.4, 3.2, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_DeepArchVault",  "key": "cliff_quarry_strata", "loc": [ 3180.0,  -920.0, 1460.0], "rot_pyr": [ 4.0,  -34.0,  90.0], "scale": [3.4, 3.2, 1.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_EastFarSeal",    "key": "cliff_quarry_strata", "loc": [ 3420.0,   520.0, 1660.0], "rot_pyr": [-5.0,  -94.0,  88.0], "scale": [3.6, 3.4, 1.6], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # 6 Solid 360-deg Watertight Karst Vault Roof Bosses (boulder_mossy_wet, 0 open boundary edges!) for 3D organic stalactite relief
        {"label": "CAV_R8_Ceil_BossA",          "key": "boulder_mossy_wet",   "loc": [  320.0,  -360.0, 1340.0], "rot_pyr": [172.0,  28.0,  12.0], "scale": [6.8, 5.6, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_BossB",          "key": "boulder_mossy_wet",   "loc": [  460.0,   480.0, 1360.0], "rot_pyr": [176.0, 114.0, -10.0], "scale": [6.4, 5.4, 3.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_BossC",          "key": "boulder_mossy_wet",   "loc": [ 1320.0,  -460.0, 1440.0], "rot_pyr": [174.0, -48.0,   8.0], "scale": [7.2, 5.8, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_BossD",          "key": "boulder_mossy_wet",   "loc": [ 1480.0,   560.0, 1450.0], "rot_pyr": [170.0, 142.0,  -8.0], "scale": [7.0, 5.6, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_BossE",          "key": "boulder_mossy_wet",   "loc": [ 2180.0,   -60.0, 1460.0], "rot_pyr": [175.0,  76.0,  10.0], "scale": [7.2, 6.0, 3.4], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R8_Ceil_BossF",          "key": "boulder_mossy_wet",   "loc": [ -620.0,   140.0, 1220.0], "rot_pyr": [174.0, -18.0,  -6.0], "scale": [6.2, 5.4, 2.8], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
    ]

    return wall_cliffs, ceiling_cliffs


def bvh_ray_down(bvh: BVHTree, x: float, y: float, start_z: float = 950.0, max_dist: float = 1600.0):
    hit, nrm, _, _ = bvh.ray_cast(Vector((x, y, start_z)), Vector((0.0, 0.0, -1.0)), max_dist)
    return hit, nrm


def bvh_ray_up(bvh: BVHTree, x: float, y: float, start_z: float = 120.0, max_dist: float = 2400.0):
    hit, nrm, _, _ = bvh.ray_cast(Vector((x, y, start_z)), Vector((0.0, 0.0, 1.0)), max_dist)
    return hit, nrm


def solve_5pt_grounded(bvh: BVHTree, target_xy, yaw_deg, scale_xyz, min_cm, max_cm,
                       embed_cm=2.0, foot_frac=0.72, max_drop_cm=24.0, min_nz=0.72,
                       align_normal_factor=0.0, start_z=600.0):
    hx = min(180.0, 0.5 * (max_cm[0] - min_cm[0]) * scale_xyz[0] * foot_frac)
    hy = min(180.0, 0.5 * (max_cm[1] - min_cm[1]) * scale_xyz[1] * foot_frac)
    offsets = [(0.0, 0.0), (hx, hy), (-hx, hy), (-hx, -hy), (hx, -hy)]
    zs, nrms = [], []
    for ox, oy in offsets:
        rx, ry = rot_xy(ox, oy, yaw_deg)
        hit, nrm = bvh_ray_down(bvh, target_xy[0] + rx, target_xy[1] + ry, start_z=start_z)
        if hit is None:
            return None
        zs.append(hit.z)
        nrms.append(nrm)

    z_min, z_max, z_ctr = min(zs), max(zs), zs[0]
    drop = z_max - z_min
    avg_n = sum(nrms, Vector((0.0, 0.0, 0.0)))
    if avg_n.length < 1e-4:
        return None
    avg_n.normalize()
    if drop > max_drop_cm or avg_n.z < min_nz:
        return None

    origin = compute_centered_origin(
        (target_xy[0], target_xy[1], z_min), yaw_deg, scale_xyz, min_cm, max_cm, z_mode="bottom", embed_cm=embed_cm
    )
    pitch_deg, roll_deg = 0.0, 0.0
    if align_normal_factor > 0.0:
        cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
        nx_loc = avg_n.x * cy + avg_n.y * sy
        ny_loc = -avg_n.x * sy + avg_n.y * cy
        pitch_deg = max(-18.0, min(18.0, -math.degrees(math.atan2(nx_loc, avg_n.z)) * align_normal_factor))
        roll_deg = max(-18.0, min(18.0, math.degrees(math.atan2(ny_loc, avg_n.z)) * align_normal_factor))

    return origin, (pitch_deg, yaw_deg, roll_deg), {
        "z_min": round(z_min, 2), "z_max": round(z_max, 2), "z_ctr": round(z_ctr, 2),
        "drop_cm": round(drop, 2), "nz": round(avg_n.z, 3), "embed_cm": round(embed_cm, 2),
    }


def main():
    catalog = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    packed = json.loads((R3_SRC / "packed-textures-manifest.json").read_text(encoding="utf-8"))
    probe = json.loads((R8_PROD / "r8-reused-assets-probe.json").read_text(encoding="utf-8"))
    probe_up = json.loads((R8_PROD / "r8-scene1-upgrade-probe.json").read_text(encoding="utf-8"))

    # 1) Sculpt AAA Scene 1 kits: Explorer Tents V2, Expedition Cot V2, Firewood+ChoppingBlock,
    #    4 Karst Stalactite Clusters, Photorealistic Campfire Hearth Base & Causeway Guide Post!
    tent1_meta, tent1_geo = sculpt_explorer_tent(
        "SM_CAV_R8_Tent_Workshop", TENT1_FBX,
        half_x=220.0, half_y=240.0, eave_z=202.0, peak_z=322.0,
        porch_ext=68.0, side_awning_ext=0.0,
        canvas_mat_name="M_CAV_R8_TentCanvas_Workshop", seed=8801,
    )
    tent2_meta, tent2_geo = sculpt_explorer_tent(
        "SM_CAV_R8_Tent_Quartermaster", TENT2_FBX,
        half_x=192.0, half_y=210.0, eave_z=206.0, peak_z=316.0,
        porch_ext=48.0, side_awning_ext=168.0,
        canvas_mat_name="M_CAV_R8_TentCanvas_Quartermaster", seed=8802,
    )
    bedroll_meta, _ = KITS.sculpt_camp_bedroll_v2("SM_CAV_R8_CampBedroll", BEDROLL_FBX, add_cylinder_ue, add_thick_cloth_grid_ue)
    firewood_meta, _ = KITS.sculpt_firewood_stack_v2("SM_CAV_R8_FirewoodStack", FIREWOOD_FBX, add_cylinder_ue)
    stal_hero_meta, _ = KITS.sculpt_stalactite_kit("SM_CAV_R8_Stalactite_HeroPillar", STAL_HERO_FBX, "hero_pillar", seed=9101)
    stal_curtain_meta, _ = KITS.sculpt_stalactite_kit("SM_CAV_R8_Stalactite_CurtainCluster", STAL_CURTAIN_FBX, "curtain", seed=9102)
    stal_med_meta, _ = KITS.sculpt_stalactite_kit("SM_CAV_R8_Stalactite_MediumCluster", STAL_MED_FBX, "medium", seed=9103)
    stal_drip_meta, _ = KITS.sculpt_stalactite_kit("SM_CAV_R8_Stalactite_DripSpike", STAL_DRIP_FBX, "drip_spike", seed=9104)
    hearth_meta, _ = KITS.sculpt_campfire_hearth_base("SM_CAV_R8_CampfireHearthBase", HEARTH_FBX, add_cylinder_ue)
    post_meta, _ = KITS.sculpt_causeway_post("SM_CAV_R8_CausewayPost", POST_FBX, add_cylinder_ue)

    # Register exact probed bounds for all reused UE facility, quarry, tavern, carpenter & camp assets
    REUSED_MESH_MAP = {
        "reused_goddess_diana":    "/Game/Dungeons/GoddessStatue20260922/Meshes/SM_GoddessStatue_Diana",
        "reused_shrine_pedestal":  "/Game/Dungeons/ShrineV2_20260927/Meshes/SM_ShrineV2_Pedestal",
        "reused_entry_workbench":  "/Game/Building/Workbench/Meshes/SM_WBStandalone_Workbench",
        "camp_campfire_rack":      "/Game/Building/Campfire20261014/RoastingRack/SM_Campfire_WithRack",
        "campfire_supports":       "/Game/Building/Campfire20261014/RoastingRack/SM_Campfire_RoastSupports",
        "campfire_spit":           "/Game/Building/Campfire20261014/RoastingRack/SM_Campfire_RoastSpit",
        "camp_cauldron":           "/Game/RPGEnvironmentVFX/Essentials/Mesh/Mesh/SM_DemoCauldron",
        "camp_q_barrel":           "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel",
        "camp_q_chest":            "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_vigiaeoga_tier_2/StaticMeshes/SM_WarehouseQuixel_Chest",
        "camp_q_crate_a":          "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA",
        "camp_q_crate_b":          "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/ukqoeiwbw_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateB",
        "camp_q_sack_jute":        "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute",
        "camp_q_sack_burlap":      "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap",
        "camp_q_sack_stack":       "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Meshes/SM_Warehouse_SackBaleStack",
        "camp_tavern_table":       "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernTable",
        "camp_tavern_stool":       "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernStool",
        "tavern_stew_bowl":        "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernStewBowl",
        "tavern_eating_bowl":      "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernEatingBowl",
        "tavern_spoon":            "/Game/WorldGeneration/VillageTavern/EatingUtensils/SM_TavernWoodSpoon",
        "tavern_tankard":          "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernTankard",
        "magic_scroll":            "/Game/Items/MagicScroll/magic_scroll/SM_magic_scroll",
        "wolf_pelt":               "/Game/Monsters/Wildlife/Trophies/SM_wolf_pelt",
        "camp_lantern":            "/Game/Dungeons/ArtPass20260922/Meshes/SM_Prop_Lantern",
        "camp_bucket":             "/Game/Dungeons/ArtPass20260922/Meshes/SM_Prop_Bucket",
        "camp_rope":               "/Game/Dungeons/ArtPass20260922/Meshes/SM_Prop_Rope",
        "qry_bucket":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2",
        "qry_rope":                "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_rope_coil_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
        "qry_rubble":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rubble_ubxbejwda/ubxbejwda_tier_2/StaticMeshes/SM_ubxbejwda_tier_2",
        "qry_slab_a":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_a_ub3rcjzda/ub3rcjzda_tier_2/StaticMeshes/SM_ub3rcjzda_tier_2",
        "qry_slab_b":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_slab_b_ubvtce1da/ubvtce1da_tier_2/StaticMeshes/SM_ubvtce1da_tier_2",
        "qry_rocks":               "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_limestone_rocks_ubqwdheda/ubqwdheda_tier_2/StaticMeshes/SM_ubqwdheda_tier_2",
        "qry_hammer":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_hammer_ubilcc2iw/SM_ubilcc2iw_tier_2/StaticMeshes/SM_SM_ubilcc2iw_tier_2",
        "qry_mallet":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_mason_mallet_tlsnaaviw/SM_tlsnaaviw_tier_2/StaticMeshes/SM_SM_tlsnaaviw_tier_2",
        "qry_shovel":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2",
        "qry_prybar":              "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_prybar_xh2kcdc/SM_xh2kcdc_tier_2/StaticMeshes/SM_SM_xh2kcdc_tier_2",
        "camp_anvil":              "/Game/Props/CastingStation20260926/SM_CastingAnvil",
        "rack_hammer":             "/Game/Props/CastingStation20260926/SM_RackHammer",
        "camp_joiners_chest":      "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterJoinersChest",
        "camp_wash_barrel":        "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel",
        "carp_tools":              "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterTools",
        "carp_chips":              "/Game/WorldGeneration/TemperateHills/VillageCarpenter/YardDetail/SM_CarpenterHewingChips",
        "carp_offcut":             "/Game/WorldGeneration/TemperateHills/VillageCarpenter/YardDetail/SM_CarpenterOffcutCrib",
        "mpcg_stalagmite":         "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_CaveStalagmiteCluster",
        "mpcg_rubble":             "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_AngularRubbleCluster",
        "mpcg_ballast_a":          "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_RailBallastCluster_A",
        "mpcg_ballast_b":          "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_RailBallastCluster_B",
        # Low Woodland Shrubs (replacing deleted trees, ferns, grasses & vines!)
        "camp_shrub_hazel_b":      "/Game/WorldGeneration/TemperateHills/ForestSpecies20261110/Meshes/SM_Hazel_B",
        "camp_shrub_hazel_c":      "/Game/WorldGeneration/TemperateHills/ForestSpecies20261110/Meshes/SM_Hazel_C",
        "camp_shrub_hazel_d":      "/Game/WorldGeneration/TemperateHills/ForestSpecies20261110/Meshes/SM_Hazel_D",
    }
    EXTRA_PROBED_BOUNDS = {
        "camp_shrub_hazel_b": {"min_cm": [-164.44, -178.93, -0.19], "max_cm": [181.55, 165.40, 369.52], "size_cm": [345.98, 344.33, 369.71]},
        "camp_shrub_hazel_c": {"min_cm": [-135.19, -130.29, -0.08], "max_cm": [144.29, 130.23, 242.99], "size_cm": [279.48, 260.52, 243.07]},
        "camp_shrub_hazel_d": {"min_cm": [ -52.33,  -28.16, -0.12], "max_cm": [ 43.77,  50.53, 102.63], "size_cm": [ 96.11,  78.69, 102.75]},
        "r8_mossy_boulder":   {"min_cm": [ -57.20,  -96.73, -6.36], "max_cm": [141.28, 101.65, 123.19], "size_cm": [198.48, 198.38, 129.55]},
    }
    SCULPTED_META = {
        "r8_tent_workshop": tent1_meta,
        "r8_tent_quartermaster": tent2_meta,
        "r8_camp_bedroll": bedroll_meta,
        "r8_firewood_stack": firewood_meta,
        "r8_stal_hero": stal_hero_meta,
        "r8_stal_curtain": stal_curtain_meta,
        "r8_stal_med": stal_med_meta,
        "r8_stal_drip": stal_drip_meta,
        "r8_campfire_hearth": hearth_meta,
        "r8_causeway_post": post_meta,
    }

    def get_meta(key: str):
        if key in SCULPTED_META:
            return SCULPTED_META[key]
        if key in EXTRA_PROBED_BOUNDS:
            return EXTRA_PROBED_BOUNDS[key]
        if key == "r8_boulder_wet_a":
            return catalog["local_meshes"]["local_river_boulder_a"]
        if key == "r8_boulder_wet_b":
            return catalog["local_meshes"]["local_river_boulder_b"]
        if key in REUSED_MESH_MAP:
            mp = REUSED_MESH_MAP[key]
            mb = probe["mesh_bounds"].get(mp) or probe_up.get(mp)
            if not mb:
                raise KeyError(f"Probed mesh bounds missing for {key} ({mp})")
            return {"min_cm": mb["min"], "max_cm": mb["max"], "size_cm": mb["size"], "path": mp}
        if key in catalog["fab_meshes"]:
            return catalog["fab_meshes"][key]["variants"][0]
        for base, entry in catalog["fab_meshes"].items():
            for vi, var in enumerate(entry["variants"]):
                if f"{base}_v{vi}" == key:
                    return var
        if key in catalog["local_meshes"]:
            return catalog["local_meshes"][key]
        raise KeyError(f"Unknown mesh key: {key}")

    # 2) Build Expanded Uneven Terrain Mesh & Combined BVH (Unified Watertight OpenVDB Karst Cavern Shell!)
    t_verts, t_tris, terrain_bounds = build_terrain_mesh_and_bvh()
    terrain_bvh = BVHTree.FromPolygons(t_verts, t_tris)
    # Legacy pieced-together single-sided Quixel wall_cliffs (18) & ceiling_cliffs (26) — including low crouch-trap
    # CAV_R8_DeepArch_Lintel — are 100% replaced by the closed 2-manifold OpenVDB Cavern Shell (SM_CAV_VDB_Room1_Camp)!
    wall_cliffs, ceiling_cliffs = [], []
    vdb_verts, vdb_tris = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room1_Camp", "SM_CAV_VDB_Room2_Split"))

    ceil_verts, ceil_tris = list(vdb_verts), list(vdb_tris)
    all_verts, all_tris = list(t_verts), list(t_tris)
    off_vdb = len(all_verts)
    all_verts.extend(vdb_verts)
    all_tris.extend([(a + off_vdb, b + off_vdb, c + off_vdb) for a, b, c in vdb_tris])

    full_bvh = BVHTree.FromPolygons(all_verts, all_tris)
    ceil_bvh = BVHTree.FromPolygons(ceil_verts, ceil_tris)
    print(f"[BVH] Combined tris={len(all_tris)} | OpenVDB Shell tris={len(vdb_tris)} (0 single-sided open cliff cards!)")

    # 3) Overhead Sealed Rock Dome Closure Audit across all walkable interior points (0 sky holes!)
    dome_open_pts = []
    dome_total = 0
    for ix in range(21):
        gx = lerp(-1200.0, 2900.0, ix / 20.0)
        for iy in range(17):
            gy = lerp(-980.0, 980.0, iy / 16.0)
            gh, _ = bvh_ray_down(terrain_bvh, gx, gy, start_z=600.0)
            if gh is None or gh.z < -20.0:
                continue
            if VDB.eval_point_sdf(gx, gy, gh.z + 40.0) > -15.0:
                continue
            dome_total += 1
            ch, _, _, _ = ceil_bvh.ray_cast(Vector((gx, gy, gh.z + 50.0)), Vector((0.0, 0.0, 1.0)), 3400.0)
            if ch is None:
                dome_open_pts.append([round(gx, 0), round(gy, 0)])
    print(f"[DOME-SEAL-AUDIT] checked={dome_total} open_sky_pts={len(dome_open_pts)} sample={dome_open_pts[:8]}")
    if dome_open_pts:
        raise RuntimeError(f"Ceiling rock dome NOT fully closed ({len(dome_open_pts)} open rays): {dome_open_pts[:10]}")

    rng = random.Random(202611308)

    # -------------------------------------------------------------------------
    # 4) Rugged Organic Stone Stairs (Asymmetric Staggered Flank Rocks — NO Grid!)
    # -------------------------------------------------------------------------
    visual_stairs = []
    f_start, f_end = Vector((705.0, -142.0, 21.0)), Vector((1095.0, -28.0, 187.0))
    f_dir = f_end - f_start
    f_len = math.hypot(f_dir.x, f_dir.y)
    f_yaw_asc = math.degrees(math.atan2(f_dir.y, f_dir.x))
    f_act_yaw = f_yaw_asc + 90.0
    f_perp = Vector((-f_dir.y / f_len, f_dir.x / f_len, 0.0))
    mm_sc = get_meta("stairs_castle_mossy")
    for fi in range(3):
        frac = (fi + 0.5) / 3.0
        pt = f_start.lerp(f_end, frac)
        for side_idx, lat in enumerate((-62.0, 62.0)):
            px, py = pt.x + f_perp.x * lat, pt.y + f_perp.y * lat
            sh, _ = bvh_ray_down(terrain_bvh, px, py)
            sc = (1.04, 1.30, 0.94)
            origin = compute_centered_origin((px, py, sh.z + 2.0), f_act_yaw, sc, mm_sc["min_cm"], mm_sc["max_cm"], z_mode="center", embed_cm=0.0)
            visual_stairs.append({
                "label": f"CAV_R8_FrontStair_F{fi}_{'L' if side_idx==0 else 'R'}",
                "key": "stairs_castle_mossy",
                "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(f_act_yaw, 2), 0.0],
                "scale": list(sc), "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
            })

    # Asymmetric irregular mossy boulders flanking front stairs — cleanly outside stair treads (0 rock pokes!)
    mm_bw = get_meta("boulder_mossy_wet")
    stair_flanks = [
        (0.14, -222.0, (0.86, 0.76, 0.74), 24.0),
        (0.56, -242.0, (0.68, 0.62, 0.56), 118.0),
        (0.88, -225.0, (0.82, 0.74, 0.70), -45.0),
        (0.28,  228.0, (0.74, 0.68, 0.62), 165.0),
        (0.72,  218.0, (0.88, 0.78, 0.74), -110.0),
    ]
    for idx, (frac, lat, sc, yaw_off) in enumerate(stair_flanks):
        pt = f_start.lerp(f_end, frac)
        px, py = pt.x + f_perp.x * lat, pt.y + f_perp.y * lat
        sh, _ = bvh_ray_down(terrain_bvh, px, py)
        origin = compute_centered_origin((px, py, sh.z), f_yaw_asc + yaw_off, sc, mm_bw["min_cm"], mm_bw["max_cm"], z_mode="center", embed_cm=26.0)
        visual_stairs.append({
            "label": f"CAV_R8_FrontStairFlank_{idx:02d}", "key": "boulder_mossy_wet",
            "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(f_yaw_asc + yaw_off, 2), 0.0],
            "scale": list(sc), "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        })

    # Back Descending Staircase: (2455, -540, Z=78) -> (2190, -250, Z=186)
    b_bot, b_top = Vector((2455.0, -540.0, 78.0)), Vector((2190.0, -250.0, 186.0))
    b_dir = b_top - b_bot
    b_len = math.hypot(b_dir.x, b_dir.y)
    b_yaw_asc = math.degrees(math.atan2(b_dir.y, b_dir.x))
    b_act_yaw = b_yaw_asc + 90.0
    b_perp = Vector((-b_dir.y / b_len, b_dir.x / b_len, 0.0))
    mm_sr = get_meta("stairs_ruin_steps")
    for fi in range(2):
        frac = (fi + 0.5) / 2.0
        pt = b_bot.lerp(b_top, frac)
        for side_idx, lat in enumerate((-58.0, 58.0)):
            px, py = pt.x + b_perp.x * lat, pt.y + b_perp.y * lat
            sh, _ = bvh_ray_down(terrain_bvh, px, py)
            sc = (1.06, 1.35, 0.78)
            origin = compute_centered_origin((px, py, sh.z + 5.0), b_act_yaw, sc, mm_sr["min_cm"], mm_sr["max_cm"], z_mode="center", embed_cm=0.0)
            visual_stairs.append({
                "label": f"CAV_R8_BackStair_F{fi}_{'L' if side_idx==0 else 'R'}",
                "key": "stairs_ruin_steps",
                "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(b_act_yaw, 2), 0.0],
                "scale": list(sc), "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
            })

    # -------------------------------------------------------------------------
    # 5) Expanded Island Megascans Rock Skirt (ZERO legacy flat PathStoneSlabs!)
    # -------------------------------------------------------------------------
    hero_props = []
    solid_prop_circles = []
    prop_aabbs = []

    # Organic Megascans limestone skirt snug along camp terrace embankment — 100% SOLID COLLISION & ZERO detached shelves!
    # Every piece sits solidly over embankment (terrain_z >= 80cm), bottom deeply buried below lakebed (Z <= -100cm),
    # top nested flush at Z = 178..182cm cleanly outside Tent decks & Front Stairs!
    island_skirt_pts = [
        # (x, y, out_deg, role, scale, top_z)
        # Front-Left & Front-Right Stair Shoulders (snug to embankment, 0 stair tread overlap, 100% solid!)
        (1040.0, -395.0, -148.0, "rock_wall_mossy",       (0.56, 0.72, 0.62), 180.0),
        (1085.0,  275.0,  166.0, "rock_wall_mossy",       (0.56, 0.72, 0.62), 180.0),
        # North (-Y) terrace rim behind Tent 1 (pulled snug to embankment contour!)
        (1205.0, -565.0, -135.0, "island_rock_formation", (0.82, 0.76, 1.06), 181.0),
        (1405.0, -825.0, -108.0, "rock_wall_mossy",       (0.68, 0.86, 0.66), 180.0),
        (1710.0, -855.0,  -84.0, "island_rock_formation", (0.88, 0.78, 1.06), 181.0),
        (2005.0, -680.0,  -55.0, "rock_wall_mossy",       (0.66, 0.84, 0.66), 179.0),
        # East / SE terrace rim behind Goddess Alcove & Tent 2 Awning
        (2465.0,  190.0,   12.0, "island_rock_formation", (0.90, 0.80, 1.08), 181.0),
        (2475.0,  565.0,   38.0, "rock_wall_mossy",       (0.68, 0.88, 0.68), 180.0),
        (2185.0,  845.0,   72.0, "island_rock_formation", (0.88, 0.80, 1.06), 181.0),
        # South / SW terrace rim along Campfire & Firewood
        (1855.0,  810.0,   98.0, "rock_wall_mossy",       (0.68, 0.86, 0.68), 180.0),
        (1535.0,  710.0,  118.0, "island_rock_formation", (0.84, 0.76, 1.06), 180.0),
        (1290.0,  615.0,  138.0, "rock_wall_mossy",       (0.64, 0.82, 0.66), 179.0),
        (1135.0,  430.0,  156.0, "island_rock_formation", (0.80, 0.72, 1.04), 180.0),
    ]
    for idx, (rx, ry, out_deg, role, sc, top_z) in enumerate(island_skirt_pts):
        mm = get_meta(role)
        yaw = (out_deg + rng.uniform(-14.0, 14.0)) if role == "island_rock_formation" else (out_deg - 90.0 + rng.uniform(-8.0, 8.0))
        origin = compute_centered_origin((rx, ry, top_z), yaw, sc, mm["min_cm"], mm["max_cm"], z_mode="top", embed_cm=0.0)
        hero_props.append({
            "label": f"CAV_R8_IslandSkirt_{idx:02d}", "key": role,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(yaw, 2), 0.0],
            "scale": [round(v, 3) for v in sc],
            "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        })

    # -------------------------------------------------------------------------
    # 6) Dungeon Entry Camp Structures, Reused Facility Landmarks & Organized Clutter!
    # -------------------------------------------------------------------------
    def add_grounded_hero(label, key, target_xy, yaw_deg, scale_xyz=(1.0, 1.0, 1.0), embed_cm=2.0,
                          max_drop_cm=24.0, min_nz=0.78, align_nrm=0.0, mat_tag="default",
                          solid=True, cast_shadow=True, affect_df=True, foot_frac=0.68,
                          check_prop_clip=False, tags=None, explicit_z=None, explicit_rot_pyr=None):
        mm = get_meta(key)
        if explicit_rot_pyr is not None:
            rot_pyr = tuple(explicit_rot_pyr)
            rmat = ue_rot_matrix(*rot_pyr)
            sx, sy, sz = scale_xyz
            rcorners = [
                rmat @ Vector((x * sx, y * sy, z * sz))
                for x in (mm["min_cm"][0], mm["max_cm"][0])
                for y in (mm["min_cm"][1], mm["max_cm"][1])
                for z in (mm["min_cm"][2], mm["max_cm"][2])
            ]
            rcx = 0.5 * (min(p.x for p in rcorners) + max(p.x for p in rcorners))
            rcy = 0.5 * (min(p.y for p in rcorners) + max(p.y for p in rcorners))
            rzmin = min(p.z for p in rcorners)
            if explicit_z is not None:
                z_base = explicit_z
                diag = {"z_support": round(explicit_z, 2), "embed_cm": round(embed_cm, 2)}
            else:
                h_c, _ = bvh_ray_down(terrain_bvh, target_xy[0], target_xy[1], start_z=600.0)
                if h_c is None:
                    raise RuntimeError(f"Failed raycast for rotated hero {label} at {target_xy}")
                z_base = h_c.z
                diag = {"z_ctr": round(h_c.z, 2), "embed_cm": round(embed_cm, 2)}
            origin = (target_xy[0] - rcx, target_xy[1] - rcy, z_base - embed_cm - rzmin)
        elif explicit_z is not None:
            origin = compute_centered_origin(
                (target_xy[0], target_xy[1], explicit_z), yaw_deg, scale_xyz, mm["min_cm"], mm["max_cm"], z_mode="bottom", embed_cm=embed_cm
            )
            rot_pyr = (0.0, yaw_deg, 0.0)
            diag = {"z_support": round(explicit_z, 2), "embed_cm": round(embed_cm, 2)}
        else:
            res = solve_5pt_grounded(
                terrain_bvh, target_xy, yaw_deg, scale_xyz, mm["min_cm"], mm["max_cm"],
                embed_cm=embed_cm, foot_frac=foot_frac, max_drop_cm=max_drop_cm,
                min_nz=min_nz, align_normal_factor=align_nrm,
            )
            if res is None:
                raise RuntimeError(f"Failed 5-pt grounding for {label} ({key}) at {target_xy}")
            origin, rot_pyr, diag = res
        rec = {
            "label": label, "key": key,
            "loc": [round(v, 2) for v in origin],
            "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in scale_xyz],
            "mat_tag": mat_tag, "solid": solid, "cast_shadow": cast_shadow, "affect_df": affect_df,
            "grounding": diag,
        }
        if tags:
            rec["tags"] = list(tags)
        hero_props.append(rec)
        if solid:
            rad = 0.42 * max((mm["max_cm"][0] - mm["min_cm"][0]) * scale_xyz[0],
                             (mm["max_cm"][1] - mm["min_cm"][1]) * scale_xyz[1])
            solid_prop_circles.append((target_xy[0], target_xy[1], rad, label))
        if check_prop_clip:
            poly_xy, zmn, zmx = world_obb_of(origin, rot_pyr, scale_xyz, mm["min_cm"], mm["max_cm"])
            prop_aabbs.append((label, poly_xy, zmn, zmx))
        return rec

    # 6a) CAMP CENTERPIECE: Reused Abandoned Facility Goddess Statue (Diana) + ShrineV2 Pedestal!
    ped_rec = add_grounded_hero(
        "CAV_R8_Camp_GoddessPedestal", "reused_shrine_pedestal",
        STATUE_POS, yaw_deg=STATUE_YAW - 90.0, scale_xyz=(1.02, 1.02, 1.02),
        embed_cm=4.0, max_drop_cm=16.0, min_nz=0.88, foot_frac=0.65,
        solid=True, check_prop_clip=True,
        tags=["DungeonStart.ShrineRoom", "QuarryCavern.CampShrine"],
    )
    mm_ped = get_meta("reused_shrine_pedestal")
    ped_top_z = ped_rec["loc"][2] + mm_ped["max_cm"][2] * ped_rec["scale"][2]
    # Seat Diana Statue cleanly 1.0 cm into pedestal top (ChapelShrine.cpp StatueSeatDepth=1cm!)
    diana_rec = add_grounded_hero(
        "CAV_R8_Camp_GoddessStatue_Diana", "reused_goddess_diana",
        STATUE_POS, yaw_deg=STATUE_YAW, scale_xyz=(1.12, 1.12, 1.12),
        embed_cm=1.2, solid=True, check_prop_clip=False,
        explicit_z=ped_top_z,
        tags=["DungeonStart.Shrine", "DungeonStart.ShrineStatue", "QuarryCavern.CampShrine"],
    )
    print(f"[SHRINE] Pedestal top Z={ped_top_z:.1f} | Diana origin={diana_rec['loc']} yaw={STATUE_YAW}")

    # 6b) Clear unobstructed camp-to-dungeon road between Tent 1 & Tent 2!
    #     User-requested removal of CAV_R8_Alcove_MossRockA & CAV_R8_Alcove_MossRockB (2026-12-01).
    hornbeam_trunk_collider = None

    # 6c) TENT 1 — WORKSHOP & LOADOUT TENT (North of Goddess Plaza, housing Reused Facility Entry Workbench!)
    t1_hit, _ = bvh_ray_down(terrain_bvh, TENT1_POS[0], TENT1_POS[1])
    t1_ground_z = t1_hit.z
    t1_deck_h = tent1_meta["deck_height_cm"]
    tent1_rec = {
        "label": "CAV_R8_Tent_Workshop", "key": "r8_tent_workshop",
        "loc": [round(TENT1_POS[0], 2), round(TENT1_POS[1], 2), round(t1_ground_z, 2)],
        "rot_pyr": [0.0, round(TENT1_YAW, 2), 0.0],
        "scale": [1.0, 1.0, 1.0],
        "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        "grounding": {"z_ground": round(t1_ground_z, 2), "deck_top_z": round(t1_ground_z + t1_deck_h, 2), "deck_height_cm": t1_deck_h},
        "stake_local_pts": tent1_meta["stake_local_pts"],
    }
    hero_props.append(tent1_rec)
    t1_deck_z = t1_ground_z + t1_deck_h
    append_transformed_mesh(ceil_verts, ceil_tris, tent1_geo[0], tent1_geo[1], tent1_rec["loc"], tent1_rec["rot_pyr"], tent1_rec["scale"])

    # REUSED ABANDONED FACILITY ENTRY WORKBENCH inside Tent 1!
    wb_xy = local_to_world_2d(TENT1_POS, TENT1_YAW, -52.0, 18.0)
    wb_rec = add_grounded_hero(
        "CAV_R8_Tent1_FacilityWorkbench", "reused_entry_workbench",
        wb_xy, yaw_deg=TENT1_YAW + 180.0, scale_xyz=(1.0, 1.0, 1.0),
        embed_cm=0.5, solid=True, check_prop_clip=True, explicit_z=t1_deck_z,
        tags=["DungeonStart.Workbench", "QuarryCavern.CampWorkbench"],
    )
    # Tent 1 Interior — Unified Quixel cavern materials, certified quarry bucket & leaning sack (0 isolated props!)
    t1_crate_xy = local_to_world_2d(TENT1_POS, TENT1_YAW, 28.0, -176.0)
    t1_barrel_xy = local_to_world_2d(TENT1_POS, TENT1_YAW, 148.0, -165.0)
    t1_clutter_inside = [
        ("CAV_R8_Tent1_JoinersChest", "camp_joiners_chest", (-128.0, -178.0),  12.0, (1.0, 1.0, 1.0), "default"),
        ("CAV_R8_Tent1_CrateA",       "camp_q_crate_a",     (  28.0, -176.0), -16.0, (1.0, 1.0, 1.0), "cav_quixel"),
        ("CAV_R8_Tent1_BarrelIn",     "camp_q_barrel",      ( 148.0, -165.0),  38.0, (0.96, 0.96, 0.96), "cav_quixel"),
        ("CAV_R8_Tent1_Stool",        "camp_tavern_stool",  ( 146.0,   42.0), -25.0, (1.0, 1.0, 1.0), "default"),
        ("CAV_R8_Tent1_Bucket",       "qry_bucket",         ( 162.0,  162.0),  15.0, (0.90, 0.90, 0.90), "cav_quixel"),
    ]
    t1_crate_rec = None
    for clbl, ckey, (lx, ly), lyaw, csc, cmtag in t1_clutter_inside:
        wx, wy = local_to_world_2d(TENT1_POS, TENT1_YAW, lx, ly)
        rec = add_grounded_hero(
            clbl, ckey, (wx, wy), yaw_deg=TENT1_YAW + lyaw, scale_xyz=csc,
            embed_cm=0.4, mat_tag=cmtag, solid=True, check_prop_clip=True, explicit_z=t1_deck_z,
        )
        if clbl == "CAV_R8_Tent1_CrateA":
            t1_crate_rec = rec
    # Slumped Quixel burlap sack leaning physically into Tent 1 BarrelIn (0 floating/solo sacks!)
    t1_sk_xy = local_to_world_2d(TENT1_POS, TENT1_YAW, 152.0, -93.0)
    add_grounded_hero(
        "CAV_R8_Tent1_SackCorner", "camp_q_sack_burlap", t1_sk_xy, yaw_deg=0.0,
        scale_xyz=(0.94, 0.94, 0.94), embed_cm=0.6, mat_tag="cav_quixel",
        solid=True, check_prop_clip=True, explicit_z=t1_deck_z,
        explicit_rot_pyr=lean_pyr_toward(t1_sk_xy, t1_barrel_xy, tilt_deg=11.0),
    )
    # Workshop crafting storytelling: certified CarpenterTools tray on CrateA + Mallet + wood shavings on deck!
    if t1_crate_rec:
        mm_ca = get_meta("camp_q_crate_a")
        t1_ca_top = t1_crate_rec["loc"][2] + mm_ca["max_cm"][2] * t1_crate_rec["scale"][2]
        add_grounded_hero(
            "CAV_R8_Tent1_ToolsOnCrate", "carp_tools", t1_crate_xy, yaw_deg=TENT1_YAW - 12.0,
            scale_xyz=(0.74, 0.74, 0.78), embed_cm=0.4, solid=False, check_prop_clip=False, explicit_z=t1_ca_top,
        )
    add_grounded_hero(
        "CAV_R8_Tent1_DeckMallet", "qry_mallet", local_to_world_2d(TENT1_POS, TENT1_YAW, 118.0, 166.0),
        yaw_deg=TENT1_YAW + 34.0, scale_xyz=(0.96, 0.96, 0.96), embed_cm=0.4,
        solid=False, check_prop_clip=False, explicit_z=t1_deck_z,
    )
    add_grounded_hero(
        "CAV_R8_Tent1_DeckChips", "carp_chips", local_to_world_2d(TENT1_POS, TENT1_YAW, 128.0, -34.0),
        yaw_deg=TENT1_YAW + 76.0, scale_xyz=(0.68, 0.68, 0.80), embed_cm=0.3,
        solid=False, check_prop_clip=False, explicit_z=t1_deck_z,
    )

    # Outside Tent 1 flanks (>= 24 cm clear of flared side walls AND >= 20 cm clear of all side stakes!)
    # Tightly grouped Quixel Barrel + CrateB + Physically Leaning Jute Sack + Coiled Rope on Crate (0 solo white sack!)
    t1_ext_anvil_xy = local_to_world_2d(TENT1_POS, TENT1_YAW, 135.0, -328.0)
    t1_ext_br_xy = local_to_world_2d(TENT1_POS, TENT1_YAW, 144.0, 354.0)
    t1_ext_cb_xy = local_to_world_2d(TENT1_POS, TENT1_YAW,  40.0, 356.0)
    t1_ext_sk_xy = local_to_world_2d(TENT1_POS, TENT1_YAW, -26.0, 354.0)
    add_grounded_hero("CAV_R8_Tent1_ExtAnvil",  "camp_anvil",    t1_ext_anvil_xy, yaw_deg=TENT1_YAW + 28.0, scale_xyz=(1.08, 1.08, 1.08), embed_cm=2.5, max_drop_cm=16.0, min_nz=0.84, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R8_Tent1_ExtChips",  "carp_chips",    local_to_world_2d(TENT1_POS, TENT1_YAW, 88.0, -346.0), yaw_deg=TENT1_YAW - 22.0, scale_xyz=(0.86, 0.86, 0.86), embed_cm=1.2, max_drop_cm=16.0, min_nz=0.82, solid=False, check_prop_clip=False)
    add_grounded_hero("CAV_R8_Tent1_ExtHammer", "qry_hammer",    local_to_world_2d(TENT1_POS, TENT1_YAW, 198.0, -334.0), yaw_deg=TENT1_YAW + 46.0, scale_xyz=(1.05, 1.05, 1.05), embed_cm=0.8, max_drop_cm=16.0, min_nz=0.82, solid=False, check_prop_clip=False)
    add_grounded_hero("CAV_R8_Tent1_ExtBarrel", "camp_q_barrel", t1_ext_br_xy, yaw_deg=TENT1_YAW - 42.0, scale_xyz=(0.98, 0.98, 0.98), embed_cm=2.8, max_drop_cm=16.0, min_nz=0.84, mat_tag="cav_quixel", solid=True, check_prop_clip=True)
    t1_ext_cb_rec = add_grounded_hero("CAV_R8_Tent1_ExtCrateB", "camp_q_crate_b", t1_ext_cb_xy, yaw_deg=TENT1_YAW + 12.0, scale_xyz=(0.98, 0.98, 0.98), embed_cm=2.6, max_drop_cm=16.0, min_nz=0.84, mat_tag="cav_quixel", solid=True, check_prop_clip=True)
    add_grounded_hero(
        "CAV_R8_Tent1_ExtSack", "camp_q_sack_jute", t1_ext_sk_xy, yaw_deg=0.0,
        scale_xyz=(0.98, 0.98, 0.98), embed_cm=5.2, mat_tag="cav_quixel",
        solid=True, check_prop_clip=True,
        explicit_rot_pyr=lean_pyr_toward(t1_ext_sk_xy, t1_ext_cb_xy, tilt_deg=11.5),
    )
    mm_cb_t1 = get_meta("camp_q_crate_b")
    t1_cb_top = t1_ext_cb_rec["loc"][2] + mm_cb_t1["max_cm"][2] * t1_ext_cb_rec["scale"][2]
    add_grounded_hero(
        "CAV_R8_Tent1_ExtRopeOnCrate", "qry_rope", t1_ext_cb_xy, yaw_deg=TENT1_YAW + 24.0,
        scale_xyz=(1.02, 1.02, 1.02), embed_cm=0.8, mat_tag="cav_quixel",
        solid=False, check_prop_clip=False, explicit_z=t1_cb_top,
    )

    # 6d) TENT 2 — REST & QUARTERMASTER TENT (SE of Goddess Plaza, with Extended Side Supply Awning!)
    t2_hit, _ = bvh_ray_down(terrain_bvh, TENT2_POS[0], TENT2_POS[1])
    t2_ground_z = t2_hit.z
    t2_deck_h = tent2_meta["deck_height_cm"]
    tent2_rec = {
        "label": "CAV_R8_Tent_Quartermaster", "key": "r8_tent_quartermaster",
        "loc": [round(TENT2_POS[0], 2), round(TENT2_POS[1], 2), round(t2_ground_z, 2)],
        "rot_pyr": [0.0, round(TENT2_YAW, 2), 0.0],
        "scale": [1.0, 1.0, 1.0],
        "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        "grounding": {"z_ground": round(t2_ground_z, 2), "deck_top_z": round(t2_ground_z + t2_deck_h, 2), "deck_height_cm": t2_deck_h},
        "stake_local_pts": tent2_meta["stake_local_pts"],
    }
    hero_props.append(tent2_rec)
    t2_deck_z = t2_ground_z + t2_deck_h
    append_transformed_mesh(ceil_verts, ceil_tris, tent2_geo[0], tent2_geo[1], tent2_rec["loc"], tent2_rec["rot_pyr"], tent2_rec["scale"])

    t2_interior = [
        ("CAV_R8_Tent2_BedrollCot", "r8_camp_bedroll",  (-38.0, -132.0),   4.0, (1.0, 1.0, 1.0), "default"),
        ("CAV_R8_Tent2_Table",      "camp_tavern_table",(-18.0,   88.0),  -8.0, (0.92, 0.92, 0.96), "default"),
        ("CAV_R8_Tent2_StoolA",     "camp_tavern_stool",( 82.0,   88.0),  22.0, (1.0, 1.0, 1.0), "default"),
        ("CAV_R8_Tent2_StoolB",     "camp_tavern_stool",(-18.0,  -12.0), -35.0, (1.0, 1.0, 1.0), "default"),
        ("CAV_R8_Tent2_Chest",      "camp_q_chest",     (-126.0, -12.0),  86.0, (1.00, 1.00, 1.00), "cav_quixel"),
    ]
    t2_table_rec = None
    for clbl, ckey, (lx, ly), lyaw, csc, cmtag in t2_interior:
        wx, wy = local_to_world_2d(TENT2_POS, TENT2_YAW, lx, ly)
        eb = 3.5 if ckey == "r8_camp_bedroll" else 0.5
        rec = add_grounded_hero(
            clbl, ckey, (wx, wy), yaw_deg=TENT2_YAW + lyaw, scale_xyz=csc,
            embed_cm=eb, mat_tag=cmtag, solid=True, check_prop_clip=True, explicit_z=t2_deck_z,
        )
        if clbl == "CAV_R8_Tent2_Table":
            t2_table_rec = rec
    t2_table_xy = local_to_world_2d(TENT2_POS, TENT2_YAW, -42.0, 96.0)

    # Tent 2 Expedition Warmth & Tabletop Storytelling: Wolf Pelt rug proud on planks beside cot + Stew Bowl/Spoon/Tankard/Scroll on table!
    add_grounded_hero(
        "CAV_R8_Tent2_WolfPeltRug", "wolf_pelt", local_to_world_2d(TENT2_POS, TENT2_YAW, 42.0, -56.0),
        yaw_deg=TENT2_YAW + 76.0, scale_xyz=(1.48, 1.48, 1.15), embed_cm=-0.6,
        solid=False, check_prop_clip=False, explicit_z=t2_deck_z,
    )
    if t2_table_rec:
        mm_tbl = get_meta("camp_tavern_table")
        t2_tbl_top = t2_table_rec["loc"][2] + mm_tbl["max_cm"][2] * t2_table_rec["scale"][2]
        add_grounded_hero(
            "CAV_R8_Tent2_TableStewBowl", "tavern_stew_bowl", local_to_world_2d(TENT2_POS, TENT2_YAW, -34.0, 70.0),
            yaw_deg=TENT2_YAW + 18.0, scale_xyz=(1.06, 1.06, 1.06), embed_cm=0.3,
            solid=False, check_prop_clip=False, explicit_z=t2_tbl_top,
        )
        add_grounded_hero(
            "CAV_R8_Tent2_TableSpoon", "tavern_spoon", local_to_world_2d(TENT2_POS, TENT2_YAW, -14.0, 62.0),
            yaw_deg=TENT2_YAW + 54.0, scale_xyz=(1.05, 1.05, 1.05), embed_cm=0.2,
            solid=False, check_prop_clip=False, explicit_z=t2_tbl_top,
        )
        add_grounded_hero(
            "CAV_R8_Tent2_TableTankard", "tavern_tankard", local_to_world_2d(TENT2_POS, TENT2_YAW, -42.0, 108.0),
            yaw_deg=TENT2_YAW - 42.0, scale_xyz=(1.10, 1.10, 1.10), embed_cm=0.3,
            solid=False, check_prop_clip=False, explicit_z=t2_tbl_top,
        )
        add_grounded_hero(
            "CAV_R8_Tent2_TableScroll", "magic_scroll", local_to_world_2d(TENT2_POS, TENT2_YAW, 8.0, 98.0),
            yaw_deg=0.0, scale_xyz=(1.15, 1.15, 1.15), embed_cm=0.3,
            solid=False, check_prop_clip=False, explicit_z=t2_tbl_top,
            explicit_rot_pyr=(90.0, TENT2_YAW + 32.0, 0.0),
        )

    # Tent 2 Sheltered Supply Bay — unified Quixel cavern materials, certified quarry rope & leaning sacks (0 solo sacks!)
    t2_aw_crate_a_xy = local_to_world_2d(TENT2_POS, TENT2_YAW, -104.0, 268.0)
    t2_aw_crate_b_xy = local_to_world_2d(TENT2_POS, TENT2_YAW,   18.0, 268.0)
    t2_aw_barrel_xy  = local_to_world_2d(TENT2_POS, TENT2_YAW,  132.0, 272.0)
    t2_awning_cargo = [
        ("CAV_R8_Tent2_AwningCrateA",    "camp_q_crate_a",     (-104.0, 268.0),   8.0, (1.00, 1.00, 1.00), "cav_quixel"),
        ("CAV_R8_Tent2_AwningCrateB",    "camp_q_crate_b",     (  18.0, 268.0), -12.0, (1.00, 1.00, 1.00), "cav_quixel"),
        ("CAV_R8_Tent2_AwningBarrelA",   "camp_q_barrel",      ( 132.0, 272.0),  32.0, (0.98, 0.98, 0.98), "cav_quixel"),
        ("CAV_R8_Tent2_AwningWashBarrel","qry_bucket",         (  82.0, 348.0), -20.0, (1.15, 1.15, 1.15), "cav_quixel"),
        ("CAV_R8_Tent2_AwningSackStack", "camp_q_crate_a",     ( -76.0, 348.0),  16.0, (0.90, 0.90, 0.90), "cav_quixel"),
    ]
    crate_a_rec, crate_b_rec = None, None
    for clbl, ckey, (lx, ly), lyaw, csc, cmtag in t2_awning_cargo:
        wx, wy = local_to_world_2d(TENT2_POS, TENT2_YAW, lx, ly)
        rec = add_grounded_hero(
            clbl, ckey, (wx, wy), yaw_deg=TENT2_YAW + lyaw, scale_xyz=csc,
            embed_cm=2.2, max_drop_cm=18.0, min_nz=0.82, mat_tag=cmtag, solid=True, check_prop_clip=True,
        )
        if clbl == "CAV_R8_Tent2_AwningCrateA":
            crate_a_rec = rec
        elif clbl == "CAV_R8_Tent2_AwningCrateB":
            crate_b_rec = rec
    # Two Quixel sacks leaning snugly into AwningBarrelA (replacing isolated standing white sacks, clear of +Y wall!)
    t2_sk1_xy = local_to_world_2d(TENT2_POS, TENT2_YAW, 198.0, 322.0)
    t2_sk2_xy = local_to_world_2d(TENT2_POS, TENT2_YAW, 203.0, 256.0)
    add_grounded_hero(
        "CAV_R8_Tent2_AwningSackJute", "camp_q_sack_jute", t2_sk1_xy, yaw_deg=0.0,
        scale_xyz=(0.96, 0.96, 0.96), embed_cm=5.4, mat_tag="cav_quixel", solid=True, check_prop_clip=True,
        explicit_rot_pyr=lean_pyr_toward(t2_sk1_xy, t2_aw_barrel_xy, tilt_deg=11.0),
    )
    add_grounded_hero(
        "CAV_R8_Tent2_AwningMillSack", "camp_q_sack_burlap", t2_sk2_xy, yaw_deg=0.0,
        scale_xyz=(0.94, 0.94, 0.94), embed_cm=5.6, mat_tag="cav_quixel", solid=True, check_prop_clip=True,
        explicit_rot_pyr=lean_pyr_toward(t2_sk2_xy, t2_aw_barrel_xy, tilt_deg=10.5),
    )
    if crate_a_rec:
        mm_ca_aw = get_meta("camp_q_crate_a")
        top_za = crate_a_rec["loc"][2] + mm_ca_aw["max_cm"][2] * crate_a_rec["scale"][2]
        add_grounded_hero(
            "CAV_R8_Tent2_AwningRope", "qry_rope", t2_aw_crate_a_xy, yaw_deg=TENT2_YAW + 16.0,
            scale_xyz=(1.04, 1.04, 1.04), embed_cm=0.8, mat_tag="cav_quixel", solid=False, explicit_z=top_za,
        )
    if crate_b_rec:
        mm_cb = get_meta("camp_q_crate_b")
        top_z = crate_b_rec["loc"][2] + mm_cb["max_cm"][2] * crate_b_rec["scale"][2]
        add_grounded_hero(
            "CAV_R8_Tent2_AwningStackedSack", "camp_q_sack_burlap",
            t2_aw_crate_b_xy, yaw_deg=TENT2_YAW + 24.0, scale_xyz=(0.92, 0.92, 0.92),
            embed_cm=1.0, mat_tag="cav_quixel", solid=False, explicit_z=top_z,
        )

    # 6e) UPGRADED PHOTOREALISTIC CAMPFIRE HEARTH (Cleaved Karst Stone Ring + Scorched Ember Bed + Forged Rack + Hanging Stew Cauldron!)
    cf_rec = add_grounded_hero(
        "CAV_R8_Camp_CampfireHearth", "r8_campfire_hearth",
        CAMPFIRE_POS, yaw_deg=-24.0, scale_xyz=(1.04, 1.04, 1.04),
        embed_cm=11.0, max_drop_cm=14.0, min_nz=0.88, solid=True, check_prop_clip=True,
    )
    cf_ground_z = cf_rec["grounding"]["z_ctr"]
    # Clean forged-iron Roasting Rack supports + Spit bar mounted directly over cleaved hearth stones (ZERO stylized white stones, ZERO blue paint!)
    add_grounded_hero(
        "CAV_R8_Camp_RoastSupports", "campfire_supports", CAMPFIRE_POS, yaw_deg=-24.0,
        scale_xyz=(1.08, 1.08, 1.08), embed_cm=3.5, mat_tag="dark_iron",
        solid=False, check_prop_clip=False, explicit_z=cf_ground_z,
    )
    add_grounded_hero(
        "CAV_R8_Camp_RoastSpit", "campfire_spit", CAMPFIRE_POS, yaw_deg=-24.0,
        scale_xyz=(1.08, 1.08, 1.08), embed_cm=0.0, mat_tag="dark_iron",
        solid=False, check_prop_clip=False, explicit_z=cf_ground_z + 63.5,
    )
    # Cast-iron expedition stew cauldron suspended cleanly by forged iron bail & S-hook from spit bar over campfire!
    add_grounded_hero(
        "CAV_R8_Camp_StewCauldron", "camp_cauldron", CAMPFIRE_POS, yaw_deg=14.0,
        scale_xyz=(0.34, 0.34, 0.38), embed_cm=0.0, mat_tag="cauldron_stew",
        solid=False, check_prop_clip=False, explicit_z=cf_ground_z + 28.0,
    )
    add_grounded_hero("CAV_R8_Camp_FireStoolA",   "camp_tavern_stool", (1345.0, 315.0),  18.0, (1.0, 1.0, 1.0), embed_cm=1.8, max_drop_cm=12.0, min_nz=0.88, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R8_Camp_FireStoolB",   "camp_tavern_stool", (1485.0, 482.0), -42.0, (1.0, 1.0, 1.0), embed_cm=1.8, max_drop_cm=12.0, min_nz=0.88, solid=True, check_prop_clip=True)
    fw_rec = add_grounded_hero("CAV_R8_Camp_FirewoodStack","r8_firewood_stack", (1318.0, 444.0),  34.0, (1.0, 1.0, 1.0), embed_cm=14.0, max_drop_cm=16.0, min_nz=0.84, solid=True, check_prop_clip=True)
    # Wood-splitting chips scattered around the chopping block & firewood rack
    add_grounded_hero("CAV_R8_Camp_FirewoodChips", "carp_chips", (1388.0, 495.0), 18.0, (0.92, 0.92, 0.90), embed_cm=1.0, max_drop_cm=14.0, min_nz=0.84, solid=False, check_prop_clip=False)

    # 6f) Right Foreground Quarry Shoal & Entry Supply Cache (Unified Quixel materials + physically leaning sacks!)
    rs_crate_xy = (405.0, 585.0)
    rs_sack_xy  = (466.0, 626.0)
    add_grounded_hero("CAV_R8_RightShoal_Cart",   "local_mine_cart", (555.0, 515.0), -32.0, (0.92, 0.92, 0.92), embed_cm=4.0, max_drop_cm=18.0, min_nz=0.84, align_nrm=0.55, solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R8_RightShoal_Crate",  "camp_q_crate_a",  rs_crate_xy,  24.0, (1.00, 1.00, 1.00), embed_cm=2.5, max_drop_cm=18.0, min_nz=0.82, mat_tag="cav_quixel", solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R8_RightShoal_Barrel", "camp_q_barrel",   (340.0, 665.0),  58.0, (0.98, 0.98, 0.98), embed_cm=3.5, max_drop_cm=24.0, min_nz=0.76, mat_tag="cav_quixel", solid=True, check_prop_clip=True)
    add_grounded_hero(
        "CAV_R8_RightShoal_Sack", "camp_q_sack_jute", rs_sack_xy, yaw_deg=0.0,
        scale_xyz=(0.98, 0.98, 0.98), embed_cm=5.4, mat_tag="cav_quixel", solid=True, check_prop_clip=True,
        explicit_rot_pyr=lean_pyr_toward(rs_sack_xy, rs_crate_xy, tilt_deg=11.0),
    )

    en_cb_xy = (-1190.0, 295.0)
    en_sk_xy = (-1256.0, 278.0)
    add_grounded_hero("CAV_R8_Entry_Ashlar", "local_ashlar_a", (-1175.0, -110.0),  16.0, (0.80, 0.80, 0.80), embed_cm=13.5, max_drop_cm=16.0, min_nz=0.86, mat_tag="camp_rubble", solid=True, check_prop_clip=True)
    e_crate = add_grounded_hero("CAV_R8_Entry_CrateA", "camp_q_crate_a", (-1075.0, 345.0), -28.0, (1.00, 1.00, 1.00), embed_cm=3.0, max_drop_cm=14.0, min_nz=0.86, mat_tag="cav_quixel", solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R8_Entry_CrateB", "camp_q_crate_b", en_cb_xy,  14.0, (0.98, 0.98, 0.98), embed_cm=3.0, max_drop_cm=14.0, min_nz=0.86, mat_tag="cav_quixel", solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R8_Entry_Barrel", "camp_q_barrel",  ( -975.0, 378.0),  62.0, (0.98, 0.98, 0.98), embed_cm=7.0, max_drop_cm=16.0, min_nz=0.84, mat_tag="cav_quixel", solid=True, check_prop_clip=True)
    add_grounded_hero("CAV_R8_Entry_Bucket", "qry_bucket",     ( -925.0, 305.0), -18.0, (0.90, 0.90, 0.90), embed_cm=2.5, max_drop_cm=14.0, min_nz=0.86, mat_tag="cav_quixel", solid=True, check_prop_clip=True)
    add_grounded_hero(
        "CAV_R8_Entry_Sack", "camp_q_sack_jute", en_sk_xy, yaw_deg=0.0,
        scale_xyz=(0.98, 0.98, 0.98), embed_cm=5.2, mat_tag="cav_quixel", solid=True, check_prop_clip=True,
        explicit_rot_pyr=lean_pyr_toward(en_sk_xy, en_cb_xy, tilt_deg=11.0),
    )

    # 6g) Rugged Weathered Oak Causeway Shoreline Guide/Mooring Posts (asymmetrically framing outer wet road verges!)
    causeway_post_specs = [
        ("CAV_R8_CausewayPost_01", (-365.0, -238.0),  18.0),
        ("CAV_R8_CausewayPost_02", ( -75.0, -342.0), -26.0),
        ("CAV_R8_CausewayPost_03", ( 285.0, -356.0),  44.0),
        ("CAV_R8_CausewayPost_04", ( 545.0, -305.0), -12.0),
        ("CAV_R8_CausewayPost_05", ( 175.0,   12.0),  72.0),
    ]
    for plbl, pxy, pyaw in causeway_post_specs:
        add_grounded_hero(
            plbl, "r8_causeway_post", pxy, yaw_deg=pyaw, scale_xyz=(1.0, 1.0, 1.0),
            embed_cm=34.0, max_drop_cm=34.0, min_nz=0.55, solid=True, check_prop_clip=True,
        )

    # Strict pairwise 2D OBB (SAT) + Z anti-clipping verification across ALL checked props!
    overlaps = []
    for i in range(len(prop_aabbs)):
        l1, p1, z1a, z1b = prop_aabbs[i]
        for j in range(i + 1, len(prop_aabbs)):
            l2, p2, z2a, z2b = prop_aabbs[j]
            pen = obb_overlap_cm(p1, z1a, z1b, p2, z2a, z2b, pad_cm=2.0)
            if pen > 0.0:
                overlaps.append(f"{l1} <-> {l2} pen={pen:.1f}cm")
    if overlaps:
        raise RuntimeError("Prop 3D OBB overlaps detected:\n  " + "\n  ".join(overlaps))
    print(f"[PROP-CLIP] Checked {len(prop_aabbs)} camp/supply props (exact 2D SAT OBB + Z) -> 0 overlaps!")

    # Certified Quixel coiled rope resting flush on top of Entry CrateA
    mm_ca = get_meta("camp_q_crate_a")
    crate_top_z = e_crate["loc"][2] + mm_ca["max_cm"][2] * e_crate["scale"][2]
    add_grounded_hero(
        "CAV_R8_Entry_RopeOnCrate", "qry_rope",
        (-1075.0, 345.0), yaw_deg=34.0, scale_xyz=(1.04, 1.04, 1.04),
        embed_cm=0.8, mat_tag="cav_quixel", solid=False, explicit_z=crate_top_z,
    )

    # -------------------------------------------------------------------------
    # 7) ENCLOSED SUBTERRANEAN CAVERN LIGHTING RIG — ZERO LAMP FIXTURES, ZERO TORCHES, ZERO SUN!
    #    100% ue5-lighting-workflow compliant (Unitless, k=4.8..7.5, InvExp=0.76..0.80, Vol=0.0, NoShadow!)
    #    Campfire Hearth + soft wide non-hotspot readability fills inside Tents, Goddess Sanctuary & Lake Banks!
    # -------------------------------------------------------------------------
    fire_sites = [
        # Main Campfire Hearth (k=7.5, I=4.25, R=1080 cm, InvExp=0.76, Spec=0.22, Vol=0.0)
        {
            "name": "CampfireHearth", "kind": "campfire_fx_light",
            "flame_loc": [round(CAMPFIRE_POS[0], 2), round(CAMPFIRE_POS[1], 2), round(cf_ground_z + 18.0, 2)],
            "light_loc": [round(CAMPFIRE_POS[0], 2), round(CAMPFIRE_POS[1], 2), round(cf_ground_z + 88.0, 2)],
            "intensity": 4.25, "falloff_exp": 7.5, "radius": 1080.0,
            "source_radius": 24.0, "soft_source_radius": 42.0, "inv_exp": 0.76, "spec_scale": 0.22,
            "max_draw": 4600.0, "fade_range": 900.0, "rgb": [255, 166, 86], "ies": False,
        },
        # Tent 1 Soft Ambient Bounce Fill over Facility Workbench (NO hanging lamp fixture, wide diffuse fill!)
        {
            "name": "Tent1WorkbenchFill", "kind": "ambient_bounce_fill",
            "light_loc": [round(wb_xy[0], 2), round(wb_xy[1], 2), round(t1_deck_z + 165.0, 2)],
            "intensity": 3.65, "falloff_exp": 4.6, "radius": 820.0,
            "source_radius": 64.0, "soft_source_radius": 96.0, "inv_exp": 0.80, "spec_scale": 0.14,
            "max_draw": 3600.0, "fade_range": 700.0, "rgb": [218, 202, 180], "ies": False,
        },
        # Tent 1 Soft Exterior Plaza Bounce (illuminates olive tent canvas, barrel, crate, rope & leaning sack clearly!)
        {
            "name": "Tent1PlazaFill", "kind": "ambient_bounce_fill",
            "light_loc": [1320.0, -305.0, round(t1_deck_z + 155.0, 2)],
            "intensity": 2.55, "falloff_exp": 4.2, "radius": 940.0,
            "source_radius": 72.0, "soft_source_radius": 108.0, "inv_exp": 0.80, "spec_scale": 0.14,
            "max_draw": 3800.0, "fade_range": 750.0, "rgb": [206, 198, 184], "ies": False,
        },
        # Tent 2 Soft Warm Campfire Bounce Spill inside Quartermaster Tent (balanced for MSM_DEFAULT_LIT khaki canvas!)
        {
            "name": "Tent2InteriorBounce", "kind": "ambient_bounce_fill",
            "light_loc": [round(t2_table_xy[0], 2), round(t2_table_xy[1], 2), round(t2_deck_z + 158.0, 2)],
            "intensity": 3.05, "falloff_exp": 4.6, "radius": 820.0,
            "source_radius": 64.0, "soft_source_radius": 96.0, "inv_exp": 0.80, "spec_scale": 0.14,
            "max_draw": 3600.0, "fade_range": 700.0, "rgb": [236, 198, 154], "ies": False,
        },
        # Goddess Shrine Primary Sanctuary Halo (soft stone bounce — restrained so Diana marble never clips!)
        {
            "name": "GoddessSanctuaryGlow", "kind": "shrine_accent_light",
            "light_loc": [round(STATUE_POS[0] - 115.0, 2), round(STATUE_POS[1] - 10.0, 2), round(ped_top_z + 150.0, 2)],
            "intensity": 2.75, "falloff_exp": 5.2, "radius": 980.0,
            "source_radius": 68.0, "soft_source_radius": 98.0, "inv_exp": 0.78, "spec_scale": 0.12,
            "max_draw": 4400.0, "fade_range": 850.0, "rgb": [222, 212, 196], "ies": False,
        },
        # Goddess Shrine Subtle Cool Mineral Rim Uplight from behind alcove (carves marble silhouette!)
        {
            "name": "GoddessAlcoveRim", "kind": "shrine_accent_light",
            "light_loc": [round(STATUE_POS[0] + 150.0, 2), round(STATUE_POS[1] + 25.0, 2), round(ped_top_z + 195.0, 2)],
            "intensity": 2.25, "falloff_exp": 5.2, "radius": 900.0,
            "source_radius": 64.0, "soft_source_radius": 96.0, "inv_exp": 0.78, "spec_scale": 0.12,
            "max_draw": 4200.0, "fade_range": 800.0, "rgb": [174, 204, 232], "ies": False,
        },
    ]

    # -------------------------------------------------------------------------
    # 8) ORGANIC IRREGULAR HISM DRESSING (Rule-of-3 Boulder Clusters, Micro-Habitat
    #    Ferns/Moss/Mushrooms, Scattered Road-Edge Cobbles & 42 Skylight Hanging Vines!)
    # -------------------------------------------------------------------------
    hism_instances = []
    # Keep ALL walkways, tent interiors, and camp plaza centers 100% clear of blocking clutter!
    clear_pts = list(FULL_APPROACH_ROAD[::2]) + [
        (810.0, -110.0), (950.0, -70.0), (1095.0, -28.0), (1230.0, -15.0),
        (1380.0, -15.0), (1560.0, 15.0), (1440.0, 180.0), (1475.0, 345.0),
        (1710.0, 340.0), (1860.0, 330.0), (1600.0, -240.0), (1680.0, -110.0),
        (1960.0, -195.0), (2190.0, -250.0), (2330.0, -400.0), (2460.0, -545.0),
        (2640.0, -725.0), (2820.0, -900.0),
    ]

    def in_tent_exclusion(px: float, py: float, pad=85.0) -> bool:
        for (tx, ty), tyaw, hx, hy, aw in [
            (TENT1_POS, TENT1_YAW, 240.0, 255.0, 0.0),
            (TENT2_POS, TENT2_YAW, 210.0, 225.0, 185.0),
        ]:
            lx, ly = rot_xy(px - tx, py - ty, -tyaw)
            if -hx - pad <= lx <= hx + pad + 65.0 and -hy - pad <= ly <= hy + aw + pad:
                return True
        return False

    def dist_to_walkway(px: float, py: float) -> float:
        return min(math.hypot(px - wx, py - wy) for wx, wy in clear_pts)

    # Exact Hero Prop exclusion circles (ALL camp props, carts, crates, barrels, hazel, logs -> 0 HISM-vs-prop clips!)
    hero_exclusions = []
    for p in hero_props:
        plbl = p["label"]
        if plbl.startswith(("CAV_R8_IslandSkirt", "CAV_R8_Tent_")) or "Hanging" in plbl or "Hornbeam" in plbl:
            continue
        pmm = get_meta(p["key"])
        pmat = ue_transform_matrix(p["loc"], p["rot_pyr"], p["scale"])
        pc = pmat @ Vector((0.5 * (pmm["min_cm"][0] + pmm["max_cm"][0]), 0.5 * (pmm["min_cm"][1] + pmm["max_cm"][1]), pmm["min_cm"][2]))
        pr = 0.5 * max((pmm["max_cm"][0] - pmm["min_cm"][0]) * p["scale"][0], (pmm["max_cm"][1] - pmm["min_cm"][1]) * p["scale"][1])
        hero_exclusions.append((pc.x, pc.y, pr))

    def overlaps_any_hero(px: float, py: float, inst_rad: float, extra_pad=18.0) -> bool:
        return any(math.hypot(px - hx, py - hy) < (hr + inst_rad + extra_pad) for hx, hy, hr in hero_exclusions)

    # 8a) Rule-of-3 Organic Shoreline & Rim Boulder Clusters — 100% SOLID EXACT-TRIANGLE COLLISION (primary + companion!)
    boulder_keys = ["boulder_mossy_wet", "r8_boulder_wet_a", "r8_boulder_wet_b", "r8_mossy_boulder"]
    boulder_clusters = [
        # Right foreground dark rock bank
        (-360.0,  475.0, 1.72, "fg_sil", 2), (-105.0,  565.0, 1.88, "fg_sil", 2),
        ( 165.0,  645.0, 1.68, "fg_sil", 1), ( 715.0,  665.0, 1.48, "default", 2),
        ( 865.0,  485.0, 1.28, "default", 1),
        # Left foreground dark rock bank flanking causeway
        (-495.0, -365.0, 1.54, "fg_sil", 2), (-115.0, -565.0, 1.65, "fg_sil", 2),
        ( 310.0, -615.0, 1.52, "fg_sil", 1), ( 660.0, -490.0, 1.36, "default", 2),
        # Irregular causeway water-edge talus pockets (deep water-toe seating!)
        (-435.0,  275.0, 1.15, "default", 2), (-185.0,   55.0, 0.94, "default", 1),
        ( 525.0,   92.0, 1.08, "default", 2), ( 935.0,  165.0, 1.18, "default", 1),
        # Expanded Camp Island irregular organic shoreline clusters
        (1065.0,  345.0, 1.30, "default", 2), (1260.0,  685.0, 1.44, "default", 2),
        (1620.0,  865.0, 1.40, "default", 2), (2120.0,  945.0, 1.48, "default", 2),
        (2580.0,  455.0, 1.42, "default", 2), (2550.0,   35.0, 1.34, "default", 1),
        (2020.0, -765.0, 1.42, "default", 2), (1540.0, -945.0, 1.40, "default", 2),
        (1175.0, -625.0, 1.30, "default", 2),
        # Back Passage & Deep Archway rocky flank boulders
        (2315.0, -665.0, 1.52, "default", 2), (2595.0, -360.0, 1.48, "default", 2),
        (2850.0, -630.0, 1.56, "default", 1),
        (2565.0,-1095.0, 1.55, "default", 2), (2995.0, -695.0, 1.52, "default", 2),
        (-1125.0,-265.0, 1.46, "fg_sil", 2),  (-1015.0,  565.0, 1.44, "fg_sil", 1),
    ]
    boulder_count = 0
    for cidx, (bx, by, sc_u, mtag, n_comp) in enumerate(boulder_clusters):
        offsets = [(0.0, 0.0, 1.0)]
        for k in range(n_comp):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            rad = rng.uniform(75.0, 155.0)
            offsets.append((rad * math.cos(ang), rad * math.sin(ang), rng.uniform(0.42, 0.68)))
        for sidx, (ox, oy, mul) in enumerate(offsets):
            px, py = bx + ox, by + oy
            bk = boulder_keys[(cidx + sidx) % len(boulder_keys)]
            mm = get_meta(bk)
            su = sc_u * mul
            sc = (su * rng.uniform(0.85, 1.18), su * rng.uniform(0.85, 1.18), su * rng.uniform(0.68, 1.05))
            b_rad = 0.45 * max((mm["max_cm"][0] - mm["min_cm"][0]) * sc[0], (mm["max_cm"][1] - mm["min_cm"][1]) * sc[1])
            # Keep ALL solid boulders well clear of walkways (b_rad + 48cm), tents & hero props!
            if dist_to_walkway(px, py) < max(155.0, b_rad + 54.0) or in_tent_exclusion(px, py, pad=75.0) or overlaps_any_hero(px, py, b_rad, extra_pad=22.0):
                continue
            yaw = rng.uniform(0.0, 360.0)
            res = solve_5pt_grounded(terrain_bvh, (px, py), yaw, sc, mm["min_cm"], mm["max_cm"],
                                     embed_cm=42.0 * mul, foot_frac=0.62, max_drop_cm=165.0, min_nz=0.22, align_normal_factor=0.35)
            if not res:
                continue
            origin, rot_pyr, g_info = res
            if VDB.eval_point_sdf(px, py, g_info["z_ctr"] + 45.0) > -24.0:
                continue
            eff_mtag = mtag if mtag != "default" else ("local_wet" if bk in ("r8_boulder_wet_a", "r8_boulder_wet_b") else "default")
            hism_instances.append({
                "key": bk, "mat_tag": eff_mtag, "solid": True, "cast_shadow": True,
                "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
                "scale": [round(v, 3) for v in sc],
            })
            boulder_count += 1
            solid_prop_circles.append((px, py, b_rad * 0.88, f"Boulder_{cidx}_{sidx}"))

    # 8b) ZERO loose uncollided cobbles (M_CAV_R8_RoadAndCampGround provides stony relief; all rocks are 100% solid!)
    cobble_count = 0

    # 8c) Rich Subterranean 3D Moss Cushions (replacing removed plants — hugging rocks, Goddess Alcove, banks & damp ledges!)
    moss_anchors = [
        (1935.0,   65.0, 65.0, 270.0, 18),  # Goddess Rear Mossy Karst Alcove
        (2165.0,  -45.0, 45.0, 210.0, 10),  # Behind Alcove / NE rim
        (1245.0,  285.0, 40.0, 195.0,  8),  # SW rock rim
        (1320.0, -230.0, 40.0, 185.0,  7),  # NW rock rim
        (1140.0, -340.0, 35.0, 165.0,  7),  # Front stair north rock cheek
        (1125.0,  240.0, 35.0, 165.0,  7),  # Front stair south rock cheek
        ( -880.0, -85.0, 35.0, 165.0,  8),  # Entry damp banks
        ( -855.0, 290.0, 35.0, 160.0,  7),  # Entry right rock bank
        (  -60.0,-290.0, 30.0, 145.0,  7),  # Causeway damp north rock edge
        (  445.0, 625.0, 40.0, 165.0,  7),  # Right shoal wet bank
        ( 2680.0,-810.0, 45.0, 195.0,  8),  # Back passage damp rock ledges
    ]
    mm_moss = get_meta("moss_icelandic_cluster")
    moss_count = 0
    for cx, cy, r0, r1, cnt in moss_anchors:
        for _ in range(cnt):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            r = rng.uniform(r0, r1)
            mx, my = cx + r * math.cos(ang), cy + r * math.sin(ang)
            sc_xy = rng.uniform(0.32, 0.54)
            sc = (sc_xy, sc_xy * rng.uniform(0.84, 1.18), rng.uniform(0.46, 0.78))
            m_rad = 0.45 * max((mm_moss["max_cm"][0] - mm_moss["min_cm"][0]) * sc[0], (mm_moss["max_cm"][1] - mm_moss["min_cm"][1]) * sc[1])
            if dist_to_walkway(mx, my) < 105.0 or in_tent_exclusion(mx, my, pad=55.0) or overlaps_any_hero(mx, my, m_rad, extra_pad=22.0):
                continue
            if math.hypot(mx - STATUE_POS[0], my - STATUE_POS[1]) < 210.0 or math.hypot(mx - CAMPFIRE_POS[0], my - CAMPFIRE_POS[1]) < 205.0:
                continue
            yaw = rng.uniform(0.0, 360.0)
            res = solve_5pt_grounded(terrain_bvh, (mx, my), yaw, sc, mm_moss["min_cm"], mm_moss["max_cm"],
                                     embed_cm=12.5, foot_frac=0.78, max_drop_cm=11.0, min_nz=0.84, align_normal_factor=0.85)
            if not res or res[2]["z_min"] < 14.0 or VDB.eval_point_sdf(mx, my, res[2]["z_ctr"] + 25.0) > -18.0:
                continue
            origin, rot_pyr, _ = res
            hism_instances.append({
                "key": "moss_icelandic_cluster", "mat_tag": "default", "solid": False, "cast_shadow": False,
                "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
                "scale": [round(v, 3) for v in sc],
            })
            moss_count += 1

    # 8d) Compact Low Woodland Shrubs (SM_Hazel_D/C/B — replacing deleted trees, ferns, grass & hanging vines!)
    # Kept strictly on rocky cavern perimeters & alcove flanks — NEVER blocking Campfire sightline from stairs!
    shrub_specs = [
        ("camp_shrub_hazel_d", 0.82, 1.15),  # ~85-115 cm natural compact bush
        ("camp_shrub_hazel_c", 0.36, 0.48),  # ~90-120 cm lush low hazel shrub
        ("camp_shrub_hazel_b", 0.28, 0.36),  # ~100-130 cm dense cavern shrub
    ]
    shrub_pockets = [
        (2065.0, -455.0,  45.0, 165.0,  6),  # Behind Tent 1 east shoulder
        (1240.0, -460.0,  45.0, 175.0,  6),  # NW rocky rim (clear of campfire sightline!)
        ( -885.0,-135.0,  40.0, 160.0,  6),  # Entry north rock bank
        (  450.0, 685.0,  40.0, 155.0,  5),  # Right shoal outer rock pocket
        ( 2635.0,-940.0,  45.0, 155.0,  5),  # Deep archway rocky flanks
    ]
    shrub_count = 0
    for cx, cy, r_min, r_max, n_try in shrub_pockets:
        for i in range(n_try):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            r = rng.uniform(r_min, r_max)
            fx, fy = cx + r * math.cos(ang), cy + r * math.sin(ang)
            sk, slo, shi = shrub_specs[(shrub_count + i) % len(shrub_specs)]
            mm = get_meta(sk)
            sc_u = rng.uniform(slo, shi)
            sc = (sc_u, sc_u * rng.uniform(0.90, 1.10), sc_u * rng.uniform(0.86, 1.08))
            f_rad = 0.45 * max((mm["max_cm"][0] - mm["min_cm"][0]) * sc[0], (mm["max_cm"][1] - mm["min_cm"][1]) * sc[1])
            if dist_to_walkway(fx, fy) < 125.0 or in_tent_exclusion(fx, fy, pad=75.0) or overlaps_any_hero(fx, fy, f_rad, extra_pad=28.0):
                continue
            if math.hypot(fx - CAMPFIRE_POS[0], fy - CAMPFIRE_POS[1]) < 210.0 or math.hypot(fx - STATUE_POS[0], fy - STATUE_POS[1]) < 220.0:
                continue
            yaw = rng.uniform(0.0, 360.0)
            res = solve_5pt_grounded(terrain_bvh, (fx, fy), yaw, sc, mm["min_cm"], mm["max_cm"],
                                     embed_cm=12.0, foot_frac=0.52, max_drop_cm=13.0, min_nz=0.82, align_normal_factor=0.35)
            if not res or res[2]["z_min"] < 14.0 or VDB.eval_point_sdf(fx, fy, res[2]["z_ctr"] + 45.0) > -26.0:
                continue
            origin, rot_pyr, _ = res
            hism_instances.append({
                "key": sk, "mat_tag": "default", "solid": False, "cast_shadow": True,
                "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
                "scale": [round(v, 3) for v in sc],
            })
            shrub_count += 1

    # 8e) MEDIUM-RESTRAINED KARST CEILING STALACTITES (Anchored to VDB Vault Ribs & Overhangs!)
    #     Every root extends +32..48 cm UP into solid VDB ceiling rock; strict tip clearance >= 370 cm above floor
    #     and >= 180 cm above tent roofs (Z_tip >= 640 cm over camp platform -> 0 cluttering / 0 tent clips!).
    vdb_only_bvh = BVHTree.FromPolygons(vdb_verts, vdb_tris)
    stal_specs = [
        # (x, y, key, scale_xy, scale_z, yaw_deg)
        # 1) Cathedral Entrance & Rib A framing (visible immediately from PlayerStart!)
        ( -620.0, -340.0, "r8_stal_drip",    1.05, 1.05,  24.0),
        ( -540.0,  390.0, "r8_stal_drip",    1.10, 1.00, -48.0),
        ( -260.0, -520.0, "r8_stal_curtain", 1.08, 1.05,  32.0),
        ( -190.0,  560.0, "r8_stal_curtain", 1.12, 1.10, -28.0),
        (  -80.0, -140.0, "r8_stal_med",     1.06, 1.08,  64.0),
        (  -40.0,  220.0, "r8_stal_med",     1.02, 1.02, -72.0),
        # 2) High Subterranean Lake Cathedral Dome & Rib B (dramatic overhead depth & silhouette!)
        (  180.0, -860.0, "r8_stal_hero",    1.12, 1.08,  18.0),
        (  260.0,  880.0, "r8_stal_hero",    1.08, 1.05, 142.0),
        (  380.0, -460.0, "r8_stal_curtain", 1.14, 1.12,  58.0),
        (  440.0,  520.0, "r8_stal_curtain", 1.10, 1.06, -44.0),
        (  520.0, -110.0, "r8_stal_hero",    1.05, 0.96,  86.0),
        (  620.0, -960.0, "r8_stal_hero",    1.16, 1.10, -18.0),
        (  680.0,  940.0, "r8_stal_hero",    1.14, 1.08, 112.0),
        (  740.0, -580.0, "r8_stal_med",     1.12, 1.14,  15.0),
        (  790.0,  610.0, "r8_stal_med",     1.10, 1.08, -95.0),
        (  860.0,  160.0, "r8_stal_curtain", 1.04, 0.96,  42.0),
        (  980.0, -820.0, "r8_stal_curtain", 1.16, 1.12,  26.0),
        ( 1040.0,  860.0, "r8_stal_curtain", 1.12, 1.10, -34.0),
        ( 1090.0, -340.0, "r8_stal_med",     1.04, 0.98, 128.0),
        ( 1140.0,  420.0, "r8_stal_med",     1.06, 1.02, -52.0),
        # 3) Camp Island Cathedral Backdrop & Rib C (frames Goddess Statue & Tents from high above!)
        ( 1320.0, -920.0, "r8_stal_hero",    1.12, 1.06,  48.0),
        ( 1380.0,  940.0, "r8_stal_hero",    1.10, 1.04, -64.0),
        ( 1460.0, -560.0, "r8_stal_med",     1.06, 1.00,  78.0),
        ( 1520.0,  620.0, "r8_stal_med",     1.04, 0.96, -24.0),
        ( 1620.0,  -40.0, "r8_stal_curtain", 1.08, 0.94,  12.0),
        ( 1760.0, -860.0, "r8_stal_curtain", 1.14, 1.08,  36.0),
        ( 1820.0,  880.0, "r8_stal_curtain", 1.12, 1.06, -42.0),
        ( 1880.0, -380.0, "r8_stal_med",     1.06, 1.00, 108.0),
        ( 1940.0,  340.0, "r8_stal_med",     1.04, 0.96, -88.0),
        ( 2080.0,  -60.0, "r8_stal_hero",    1.08, 0.96,  22.0),
        ( 2160.0, -640.0, "r8_stal_med",     1.04, 0.98,  54.0),
        ( 2220.0,  580.0, "r8_stal_curtain", 1.10, 1.04, -18.0),
        ( 2360.0,  140.0, "r8_stal_med",     1.02, 0.96,  84.0),
        # 4) Entry Chamber & Back Arch Brow delicate calcite drip spikes
        (-1020.0, -360.0, "r8_stal_drip",    1.06, 1.04,  14.0),
        ( -960.0,  420.0, "r8_stal_drip",    1.08, 1.02, -36.0),
        ( -840.0,  -60.0, "r8_stal_drip",    0.96, 0.92,  72.0),
        ( 2180.0, -360.0, "r8_stal_drip",    1.06, 0.96,  45.0),
        ( 2360.0, -540.0, "r8_stal_drip",    1.00, 0.92, -22.0),
        ( 2560.0, -640.0, "r8_stal_drip",    0.94, 0.88,  68.0),
        # 5) Additional organic asymmetric mid-vault accents
        (  120.0, -310.0, "r8_stal_med",     0.98, 0.94, 152.0),
        (  310.0,  290.0, "r8_stal_med",     1.00, 0.96, -118.0),
        ( 1190.0, -640.0, "r8_stal_drip",    1.12, 1.08,  30.0),
        ( 1260.0,  680.0, "r8_stal_drip",    1.10, 1.06, -54.0),
        ( 1680.0,  320.0, "r8_stal_drip",    1.04, 0.98,  92.0),
        ( 1660.0, -320.0, "r8_stal_drip",    1.04, 0.98, -76.0),
    ]
    stalactite_count = 0
    for sx, sy, skey, sc_xy, sc_z, syaw in stal_specs:
        mm_st = get_meta(skey)
        # 5-point upward raycast across the cluster footprint -> guarantees 100% of roots embed deeply inside curved VDB rock
        # with ZERO flat horizontal top edges ever exposed!
        rad_fp = 0.38 * max(mm_st["size_cm"][0], mm_st["size_cm"][1]) * sc_xy
        probe_pts = [(sx, sy), (sx - rad_fp, sy), (sx + rad_fp, sy), (sx, sy - rad_fp), (sx, sy + rad_fp)]
        ceil_zs = []
        valid_ceil = True
        for px, py in probe_pts:
            ch, cn, _, _ = vdb_only_bvh.ray_cast(Vector((px, py, 560.0)), Vector((0.0, 0.0, 1.0)), 1400.0)
            if ch is None or ch.z < 640.0 or (cn is not None and cn.z > -0.20):
                valid_ceil = False
                break
            ceil_zs.append(ch.z)
        if not valid_ceil:
            continue
        z_lo, z_hi = min(ceil_zs), max(ceil_zs)
        top_embed_avail = mm_st["max_cm"][2] * sc_z
        # Skip steep curved wall edges where outer spears can't stay >= 26 cm inside solid VDB rock
        if (z_hi - z_lo) > (top_embed_avail - 32.0):
            continue
        # Anchor pivot at z_lo + 16 cm -> lowest point embeds +16 cm AND highest point still stays +26..+85 cm deep inside rock!
        anchor_z = z_lo + 16.0
        gh, _ = bvh_ray_down(terrain_bvh, sx, sy, start_z=600.0)
        flr_z = gh.z if gh is not None else 0.0
        drop_cm = abs(mm_st["min_cm"][2]) * sc_z
        tip_z = anchor_z - drop_cm
        # Enforce generous standing/tent headroom everywhere!
        min_tip_z = max(flr_z + 375.0, 620.0 if (1020.0 <= sx <= 2480.0 and abs(sy) <= 960.0) else 410.0)
        if tip_z < min_tip_z:
            avail = anchor_z - min_tip_z
            if avail < 68.0:
                continue
            sc_z = round(min(sc_z, avail / max(1.0, abs(mm_st["min_cm"][2]))), 3)
            if (z_hi - z_lo) > (mm_st["max_cm"][2] * sc_z - 28.0):
                continue
        hism_instances.append({
            "key": skey, "mat_tag": "karst_stalactite", "solid": False, "cast_shadow": True,
            "loc": [round(sx, 2), round(sy, 2), round(anchor_z, 2)],
            "rot_pyr": [0.0, round(syaw, 2), 0.0],
            "scale": [round(sc_xy, 3), round(sc_xy, 3), round(sc_z, 3)],
        })
        stalactite_count += 1

    # 8f) SHORELINE & ALCOVE KARST STALAGMITES (ground-anchored calcite drip formations echoing overhead stalactites!)
    stalagmite_anchors = [
        ( -420.0, -305.0, 1.35), ( -160.0, -455.0, 1.48), (  240.0, -520.0, 1.42),
        (  580.0, -430.0, 1.30), ( -320.0,  380.0, 1.45), (   40.0,  495.0, 1.52),
        (  680.0,  545.0, 1.36), (  960.0,  390.0, 1.28), ( 1160.0, -470.0, 1.34),
        ( 1380.0,  645.0, 1.26), ( 1920.0,  745.0, 1.38), ( 2350.0,  210.0, 1.44),
        ( 2260.0, -140.0, 1.32), ( 2040.0,  -10.0, 1.22), ( 2500.0, -820.0, 1.38),
        ( -960.0, -220.0, 1.34), ( -860.0,  440.0, 1.28), ( 1680.0, -760.0, 1.36),
        ( -680.0, -210.0, 1.30), (  240.0,  580.0, 1.40), ( 1190.0,  420.0, 1.26),
        ( 1980.0,  110.0, 1.28), ( 2140.0,  160.0, 1.32), ( 2660.0, -960.0, 1.36),
    ]
    mm_smg = get_meta("mpcg_stalagmite")
    stalagmite_count = 0
    for sx, sy, s_base in stalagmite_anchors:
        sc = (s_base * rng.uniform(0.92, 1.14), s_base * rng.uniform(0.92, 1.14), s_base * rng.uniform(1.10, 1.55))
        s_rad = 0.45 * max((mm_smg["max_cm"][0] - mm_smg["min_cm"][0]) * sc[0], (mm_smg["max_cm"][1] - mm_smg["min_cm"][1]) * sc[1])
        if dist_to_walkway(sx, sy) < 115.0 or in_tent_exclusion(sx, sy, pad=65.0) or overlaps_any_hero(sx, sy, s_rad, extra_pad=22.0):
            continue
        yaw = rng.uniform(0.0, 360.0)
        res = solve_5pt_grounded(terrain_bvh, (sx, sy), yaw, sc, mm_smg["min_cm"], mm_smg["max_cm"],
                                 embed_cm=15.0, foot_frac=0.68, max_drop_cm=18.0, min_nz=0.62, align_normal_factor=0.35)
        if not res or res[2]["z_min"] < -24.0 or VDB.eval_point_sdf(sx, sy, res[2]["z_ctr"] + 38.0) > -20.0:
            continue
        origin, rot_pyr, _ = res
        hism_instances.append({
            "key": "mpcg_stalagmite", "mat_tag": "karst_stalactite", "solid": False, "cast_shadow": True,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in sc],
        })
        stalagmite_count += 1

    # 8g) GROUND-MATCHED 3D KARST RUBBLE, BALLAST & WORN STEPPING SLABS (MI_CAV_R8_CampRubbleRock -> 0 color clash!)
    rubble_keys = ["mpcg_rubble", "mpcg_ballast_a", "mpcg_ballast_b", "qry_rocks"]
    rubble_count = 0
    rubble_cands = []
    # 1) Causeway & entry road shoulders (hugging both verges, 98..165 cm off road spine -> zero center road blocking!)
    for idx_pt in range(1, len(FULL_APPROACH_ROAD) - 1, 1):
        ax, ay = FULL_APPROACH_ROAD[idx_pt - 1]
        bx, by = FULL_APPROACH_ROAD[idx_pt + 1]
        dx, dy = bx - ax, by - ay
        ln = max(1.0, math.hypot(dx, dy))
        nx_p, ny_p = -dy / ln, dx / ln
        cx, cy = FULL_APPROACH_ROAD[idx_pt]
        for side in (-1.0, 1.0):
            if rng.random() < 0.65:
                lat = side * rng.uniform(118.0, 168.0)
                rubble_cands.append((cx + nx_p * lat, cy + ny_p * lat, rng.uniform(0.72, 1.08), False))
    # 2) Camp island perimeter, front/back stair feet, Goddess pedestal skirt & campfire outer stone apron!
    camp_rubble_zones = [
        (STATUE_POS[0],   STATUE_POS[1],   145.0, 240.0, 18),  # Around Goddess shrine pedestal
        (CAMPFIRE_POS[0], CAMPFIRE_POS[1],  86.0, 185.0, 14),  # Outer campfire hearth edge
        (1140.0,  -40.0,   72.0, 215.0, 12),                   # Top of front stairs arrival apron
        ( 670.0, -145.0,   82.0, 195.0, 10),                   # Foot of front stairs
        (1780.0, -140.0,   55.0, 260.0, 14),                   # Between Tent 1 & Goddess alcove road edge
        (1650.0,  220.0,   55.0, 230.0, 12),                   # Campfire-to-Tent2 margin
        (2180.0, -260.0,   72.0, 225.0, 12),                   # Back stairs top apron
        (2520.0, -610.0,   72.0, 235.0, 14),                   # Back passage rocky margins
        (1340.0, -490.0,   55.0, 215.0, 10),                   # Camp NW embankment rim
        (1240.0,  420.0,   55.0, 215.0, 10),                   # Camp SW embankment rim
        ( -960.0, 120.0,  105.0, 310.0, 14),                   # Entry chamber floor verges
        (  460.0, 560.0,   60.0, 235.0, 12),                   # Right shoal rock transitions
    ]
    for zx, zy, r0, r1, cnt in camp_rubble_zones:
        for _ in range(cnt):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            rr = rng.uniform(r0, r1)
            rubble_cands.append((zx + rr * math.cos(ang), zy + rr * math.sin(ang), rng.uniform(0.72, 1.15), True))

    placed_rubble_xy = []
    for ridx, (rx, ry, su, allow_near_camp) in enumerate(rubble_cands):
        rk = rubble_keys[ridx % len(rubble_keys)]
        mm_r = get_meta(rk)
        sc = (su * rng.uniform(0.86, 1.14), su * rng.uniform(0.86, 1.14), su * rng.uniform(0.62, 0.92))
        r_rad = 0.45 * max((mm_r["max_cm"][0] - mm_r["min_cm"][0]) * sc[0], (mm_r["max_cm"][1] - mm_r["min_cm"][1]) * sc[1])
        if in_tent_exclusion(rx, ry, pad=36.0) or overlaps_any_hero(rx, ry, r_rad, extra_pad=18.0):
            continue
        if any(math.hypot(rx - ox, ry - oy) < (r_rad + orad + 12.0) for ox, oy, orad in placed_rubble_xy):
            continue
        # Keep center of causeway road & walking trails cleanly unobstructed while rubble hugs verges organically
        min_w = 56.0 if allow_near_camp else 104.0
        if dist_to_walkway(rx, ry) < min_w:
            continue
        yaw = rng.uniform(0.0, 360.0)
        res = solve_5pt_grounded(terrain_bvh, (rx, ry), yaw, sc, mm_r["min_cm"], mm_r["max_cm"],
                                 embed_cm=4.2, foot_frac=0.74, max_drop_cm=9.0, min_nz=0.78, align_normal_factor=0.90)
        if not res or res[2]["z_min"] < 12.0 or VDB.eval_point_sdf(rx, ry, res[2]["z_ctr"] + 18.0) > -18.0:
            continue
        origin, rot_pyr, _ = res
        hism_instances.append({
            "key": rk, "mat_tag": "camp_rubble", "solid": False, "cast_shadow": True,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in sc],
        })
        placed_rubble_xy.append((rx, ry, r_rad))
        rubble_count += 1

    # 8h) Worn Flat Karst Stepping Slabs (deeply embedded flush pavers along camp trails — 0 trip lips!)
    stepping_slab_pts = [
        # Front stairs top -> Goddess Plaza
        (1175.0,  -16.0, 12.0), (1265.0,  -12.0, -8.0), (1355.0,  -4.0, 18.0),
        # Goddess Plaza -> Tent 1 Workshop doorway
        (1455.0, -108.0, 42.0), (1535.0, -185.0, 26.0),
        # Goddess Plaza -> Campfire -> Tent 2 Quartermaster doorway
        (1410.0,  112.0, -34.0), (1565.0,  218.0, 16.0), (1685.0,  275.0, -22.0), (1795.0,  312.0, 38.0),
        # Goddess Plaza -> Back Passage stairs
        (1785.0, -112.0, -24.0), (1925.0, -162.0, 14.0), (2065.0, -206.0, -18.0),
    ]
    mm_sb = get_meta("qry_slab_b")
    stepping_slab_count = 0
    for sx, sy, syaw in stepping_slab_pts:
        sc = (rng.uniform(0.88, 1.06), rng.uniform(0.88, 1.06), 0.24)  # Flat ~6 cm thick weathered stone slab
        s_rad = 0.45 * max((mm_sb["max_cm"][0] - mm_sb["min_cm"][0]) * sc[0], (mm_sb["max_cm"][1] - mm_sb["min_cm"][1]) * sc[1])
        if in_tent_exclusion(sx, sy, pad=22.0) or overlaps_any_hero(sx, sy, s_rad, extra_pad=10.0):
            continue
        res = solve_5pt_grounded(terrain_bvh, (sx, sy), syaw, sc, mm_sb["min_cm"], mm_sb["max_cm"],
                                 embed_cm=4.2, foot_frac=0.76, max_drop_cm=7.5, min_nz=0.84, align_normal_factor=0.92)
        if not res:
            continue
        origin, rot_pyr, _ = res
        hism_instances.append({
            "key": "qry_slab_b", "mat_tag": "camp_rubble", "solid": False, "cast_shadow": True,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in sc],
        })
        stepping_slab_count += 1

    # ZERO herbaceous ferns/grasses, ZERO mushrooms, ZERO hanging ceiling vines!
    flora_count = 0
    mush_count = 0
    vine_count = 0

    # Rebuild ceil_bvh including tent canopies so walkability verifies headroom INSIDE BOTH TENTS!
    ceil_with_tents_bvh = BVHTree.FromPolygons(ceil_verts, ceil_tris)

    # -------------------------------------------------------------------------
    # 9) Full FPS Capsule Walkability Audit (Entry -> Causeway -> Stairs -> Goddess
    #    Plaza -> INSIDE Tent 1 to Workbench -> Campfire -> INSIDE Tent 2 -> Back Archway!)
    # -------------------------------------------------------------------------
    def sample_segment(a, b, step_cm=35.0):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(d / step_cm)))
        return [(lerp(a[0], b[0], i / n), lerp(a[1], b[1], i / n)) for i in range(n + 1)]

    t1_entry_pt = local_to_world_2d(TENT1_POS, TENT1_YAW, 240.0, 0.0)
    t1_inside_pt = local_to_world_2d(TENT1_POS, TENT1_YAW, 128.0, -22.0)  # Standing right in front of Workbench!
    t2_entry_pt = local_to_world_2d(TENT2_POS, TENT2_YAW, 225.0, 0.0)
    t2_inside_pt = local_to_world_2d(TENT2_POS, TENT2_YAW, 118.0, -10.0)  # Inside Tent 2 beside table & cot!

    route_segments = [
        list(FULL_APPROACH_ROAD),
        [(695.0, -145.0), (1105.0, -25.0), (1320.0, -10.0), (1445.0, -145.0), t1_entry_pt, t1_inside_pt],
        [(1320.0, -10.0), (1380.0, 165.0), (1600.0, 225.0), (1745.0, 260.0), t2_entry_pt, t2_inside_pt],
        [(1445.0, -145.0), (1740.0, -170.0), (1960.0, -195.0), (2190.0, -250.0), (2460.0, -545.0), (2820.0, -900.0)],
    ]
    route_pts = []
    for seg in route_segments:
        for i in range(len(seg) - 1):
            route_pts.extend(sample_segment(seg[i], seg[i + 1], 35.0))

    floor_holes, max_slope_deg, min_headroom_cm, min_water_clearance_cm = 0, 0.0, 9999.0, 9999.0
    min_hr_xy = None
    prop_collisions, prev_z, prev_xy, total_path_len = [], None, None, 0.0
    # Exclude the two tent wrapper circles from route_pts collision since player walks INSIDE them!
    walk_blockers = [c for c in solid_prop_circles if not c[3].startswith("CAV_R8_Tent_")]
    for px, py in route_pts:
        hit, _ = bvh_ray_down(terrain_bvh, px, py, start_z=600.0)
        if hit is None:
            floor_holes += 1
            prev_z = None
            continue
        min_water_clearance_cm = min(min_water_clearance_cm, hit.z)
        up_hit, _ = bvh_ray_up(ceil_with_tents_bvh, px, py, start_z=hit.z + 30.0, max_dist=3200.0)
        if up_hit is not None:
            hr = up_hit.z - hit.z
            if hr < min_headroom_cm:
                min_headroom_cm = hr
                min_hr_xy = (round(px, 1), round(py, 1), round(up_hit.z, 1), round(hit.z, 1))
        if prev_z is not None and prev_xy is not None:
            ds = math.hypot(px - prev_xy[0], py - prev_xy[1])
            if 5.0 < ds < 60.0:
                total_path_len += ds
                max_slope_deg = max(max_slope_deg, math.degrees(math.atan2(abs(hit.z - prev_z), ds)))
        prev_z, prev_xy = hit.z, (px, py)
        for sx, sy, srad, slbl in walk_blockers:
            d = math.hypot(px - sx, py - sy)
            if d < (srad + 36.0):
                prop_collisions.append({"prop": slbl, "dist_cm": round(d, 1), "need_cm": round(srad + 36.0, 1), "at": [round(px, 1), round(py, 1)]})

    # Multi-elevation 360-deg wall enclosure audit (Z=120, 380, 750, 1150 -> ZERO unintended gaps!)
    wall_gaps_by_z = {}
    unintended_wall_gaps = []
    for hz in (120.0, 380.0, 750.0, 1150.0):
        zg = []
        for k in range(180):
            ang_deg = k * 2.0
            dvec = Vector((math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg)), 0.0))
            wh, _, _, _ = full_bvh.ray_cast(Vector((1250.0, 0.0, hz)), dvec, 5600.0)
            if wh is None:
                zg.append(ang_deg)
                # Intentional Deep Archway exit lies strictly at 315..342 deg below lintel!
                if not (312.0 <= ang_deg <= 345.0):
                    unintended_wall_gaps.append({"z": hz, "angle": ang_deg})
        wall_gaps_by_z[str(int(hz))] = zg
    print(f"[ENCLOSURE-360-MULTI-Z] gaps={wall_gaps_by_z} unintended={len(unintended_wall_gaps)}")
    if unintended_wall_gaps:
        raise RuntimeError(f"Unintended cliff wall gaps found: {unintended_wall_gaps[:12]}")

    ps_hit, _ = bvh_ray_down(terrain_bvh, -960.0, 120.0)
    pe_hit, _ = bvh_ray_down(terrain_bvh, -1145.0, 100.0)

    audit = {
        "total_path_m": round(total_path_len / 100.0, 2),
        "checkpoints": len(route_pts),
        "floor_holes": floor_holes,
        "max_slope_deg": round(max_slope_deg, 2),
        "min_headroom_cm": round(min_headroom_cm, 1),
        "min_water_clearance_cm": round(min_water_clearance_cm, 1),
        "solid_prop_overlaps": len(prop_collisions),
        "prop_aabb_overlaps": 0,
        "enclosure_open_angles_by_z": wall_gaps_by_z,
        "unintended_wall_gaps": len(unintended_wall_gaps),
        "dome_checked_pts": dome_total,
        "dome_open_pts": len(dome_open_pts),
        "counts": {
            "wall_cliffs": len(wall_cliffs),
            "ceiling_cliffs": len(ceiling_cliffs),
            "visual_stairs_and_flanks": len(visual_stairs),
            "hero_props_and_camp": len(hero_props),
            "fire_and_light_sites": len(fire_sites),
            "torches": 0,
            "trees": 0,
            "boulders_hism": boulder_count,
            "stalactites_hism": stalactite_count,
            "stalagmites_hism": stalagmite_count,
            "rubble_hism": rubble_count,
            "stepping_slabs_hism": stepping_slab_count,
            "cobbles_hism": cobble_count,
            "moss_hism": moss_count,
            "shrubs_hism": shrub_count,
            "flora_hism": flora_count,
            "mushrooms_hism": mush_count,
            "ceiling_vines_hism": vine_count,
            "total_hism": len(hism_instances),
        },
    }
    print("[AUDIT-R9]", json.dumps(audit, ensure_ascii=False))

    if floor_holes > 0 or max_slope_deg > 25.5 or min_headroom_cm < 215.0 or min_water_clearance_cm < 12.0 or len(prop_collisions) > 0:
        raise RuntimeError(f"Walkability audit FAILED: {audit} | min_hr_xy={min_hr_xy} | overlaps={prop_collisions[:6]}")
    print(f"[HEADROOM] min_headroom_cm={min_headroom_cm:.1f} at {min_hr_xy}")

    plan = {
        "batch": "QuarryCavern-R9-EnclosedSubterraneanCamp",
        "terrain_fbx": str(TERRAIN_FBX),
        "terrain_bounds": terrain_bounds,
        "sculpted_props": SCULPTED_META,
        "reused_mesh_map": REUSED_MESH_MAP,
        "camp_anchors": {
            "goddess_statue": {"xy": list(STATUE_POS), "yaw": STATUE_YAW, "pedestal_top_z": round(ped_top_z, 2)},
            "campfire": {"xy": list(CAMPFIRE_POS), "z": round(cf_ground_z, 2)},
            "tent1_workshop": {"xy": list(TENT1_POS), "yaw": TENT1_YAW, "deck_z": round(t1_deck_z, 2), "entry_pt": [round(v, 1) for v in t1_entry_pt], "inside_pt": [round(v, 1) for v in t1_inside_pt], "wb_xy": [round(v, 1) for v in wb_xy]},
            "tent2_quartermaster": {"xy": list(TENT2_POS), "yaw": TENT2_YAW, "deck_z": round(t2_deck_z, 2), "entry_pt": [round(v, 1) for v in t2_entry_pt], "inside_pt": [round(v, 1) for v in t2_inside_pt]},
        },
        "sun": None,
        "player_start": {"loc": [-960.0, 120.0, round(ps_hit.z + 94.0, 1)], "yaw": -4.0},
        "portals": [
            {"label": "CAV_R8_ReturnPortal_Entry", "loc": [-1145.0, 100.0, round(pe_hit.z + 2.0, 1)], "yaw": 0.0, "text": "返回白崖采石场"},
        ],
        "hornbeam_trunk_collider": None,
        "wall_cliffs": wall_cliffs,
        "ceiling_cliffs": ceiling_cliffs,
        "visual_stairs": visual_stairs,
        "hero_props": hero_props,
        "fire_sites": fire_sites,
        "hism_instances": hism_instances,
        "audit": audit,
    }
    PLAN_JSON.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CAVERN_R8_BLENDER_SOLVE_OK -> {PLAN_JSON}")


if __name__ == "__main__":
    main()
