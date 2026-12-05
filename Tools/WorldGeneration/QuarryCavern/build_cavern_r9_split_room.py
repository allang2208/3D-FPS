"""Blender 5.1 Headless Sculptor & Exact 3D BVH Grounding / Enclosure / Walkability Solver
for Quarry Cavern R9 — First Branching Split Room ("三岔分流岩厅" / ShaftJunction),
seamlessly attached behind Scene 1's Back Archway (DeepArch) in /Game/GameMaps/Design/L_QuarryCavern_Subject.

Strictly follows R9 Enclosed Subterranean Cavern Design Language & Approved Concept01:
  - 100% enclosed downward-facing 4K layered quarry limestone ceiling (cliff_quarry_strata @ roll=+90 deg)
    + watertight 360-deg karst roof bosses (boulder_mossy_wet) -> 0 skylight, 0 sunbeams, 0 stretched backsides!
  - ZERO open-flame torches, ZERO trees, ZERO ferns/grass, ZERO hanging vines.
  - RoadUpgrade-R48 dry/wet stony mud undulating floor + dark reflective shallow subterranean stream
    + mossy quarry stepping stones + descending right crystal-fissure steps.
  - 3 Distinct Thematic Branch Portals (360x320 cm rock arch + 300x280 cm DungeonRoomGate drop-portcullis):
      * Left  (-Y): Abandoned Mine Galleries (oak timber portal, curved narrow-gauge rails, SM_CAV_MineCart)
      * Center(+X): Subterranean River Grotto (jagged limestone arch, reflective stream, stepping stones)
      * Right (+Y): Deep Crystal Fissure (fractured rock fault, descending steps, iron anchor chains,
                    restrained realistic dark sapphire & muted amber mineral crystal seams)
  - 100% solid exact collision (CTF_USE_COMPLEX_AS_SIMPLE) on ALL walls, ceiling slabs, boulders & portals!
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
import build_cavern_r8_camp_and_terrain as R8
import cavern_heightmap_disp as HMD
import build_cavern_vdb_shell as VDB

R3_SRC = R8.R3_SRC
R8_SRC = R8.R8_SRC
R8_PROD = R8.R8_PROD
R9_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")
R9_SRC.mkdir(parents=True, exist_ok=True)
PLAN_JSON = R9_SRC / "r9-split-room-plan.json"

# -----------------------------------------------------------------------------
# Master Spatial Anchors (Seamless Extension from Scene 1 Back Passage!)
# Scene 1 Back Passage ends at (2820, -900, Z=78) heading SE through DeepArch.
# Connecting tunnel curves smoothly into Split Room Entry at (4360, -2450, Z=72),
# facing due East (+X): Left=-Y (Mine), Center=+X (River), Right=+Y (Crystal)!
# -----------------------------------------------------------------------------
SPLIT_CTR = (5550.0, -2450.0)
FLOOR_Z = 42.0          # Main split hub floor elevation (cm)
WATER_Z = 20.0          # Shallow subterranean river water elevation (cm, wadeable!)
ENTRY_Z = 72.0          # Connecting tunnel floor elevation (bridges smoothly from Scene 1 Z=78)
FISSURE_LOW_Z = -78.0   # Descending Right Crystal Fissure floor (-1.20 m below hub!)

# Connecting tunnel centerline (Scene 1 Back Passage -> Split Room Entry Threshold)
CONNECT_TUNNEL_PTS = [
    (2820.0,  -900.0),
    (3120.0, -1180.0),
    (3440.0, -1520.0),
    (3760.0, -1960.0),
    (4060.0, -2340.0),
    (4360.0, -2450.0),
]

# Branch Portal Centers (360x320 cm Rock Arch + 300x280 cm Drop-Portcullis)
PORTAL_MINE_XY    = (5550.0, -3560.0)   # Left  (-Y), branch extends to Y = -4320
PORTAL_RIVER_XY   = (6680.0, -2450.0)   # Center(+X), branch extends to X =  7480
PORTAL_CRYSTAL_XY = (5550.0, -1340.0)   # Right (+Y), branch extends to Y =  -560
CAIRN_XY          = (5490.0, -2465.0)   # Central mossy rock wayfinder plinth

# Walkable corridors inside Split Room for clearance & walkability audit
SPLIT_WALK_PATHS = [
    CONNECT_TUNNEL_PTS + [(4650.0, -2450.0), (5080.0, -2450.0)],
    [(5080.0, -2450.0), (5280.0, -2780.0), (5550.0, -3120.0), (5550.0, -3560.0), (5550.0, -3960.0)],  # -> Left Mine
    [(5080.0, -2450.0), (5320.0, -2200.0), (5850.0, -2420.0), (6280.0, -2450.0), (6680.0, -2450.0), (7080.0, -2450.0)],  # -> Center River
    [(5080.0, -2450.0), (5300.0, -2100.0), (5550.0, -1720.0), (5550.0, -1340.0), (5550.0,  -940.0)],  # -> Right Crystal
]

# Subterranean Stream Centerline (flows out of Center River Portal across stepping stones into gentle damp NW basin)
STREAM_PTS = [
    (7680.0, -2450.0),
    (7050.0, -2450.0),
    (6680.0, -2450.0),
    (6260.0, -2460.0),
    (5920.0, -2515.0),
    (5690.0, -2640.0),
    (5480.0, -2775.0),
]

# Concave walkable seepage puddles in Split Hub (RoadUpgrade-R48 wet mud film)
SPLIT_PUDDLES = [
    (4960.0, -2740.0, 155.0,  85.0, -0.35, 5.0),
    (5120.0, -2120.0, 145.0,  78.0,  0.42, 4.8),
    (5860.0, -2060.0, 130.0,  72.0, -0.20, 4.6),
    (5780.0, -2980.0, 135.0,  75.0,  0.28, 4.8),
    (3620.0, -1760.0, 120.0,  65.0, -0.78, 4.5),
]


def clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def export_kit(bm, name: str, fbx_path: Path, mat_names):
    meta, geo = R8.finalize_and_export_prop(name, bm, mat_names, fbx_path)
    # Signed-volume sanity check in UE space (positive when triangles face outward!)
    verts, tris = geo
    vol6 = 0.0
    for i0, i1, i2 in tris:
        v0, v1, v2 = verts[i0], verts[i1], verts[i2]
        vol6 += v0.dot(v1.cross(v2))
    # Note: UE is left-handed while finalize_and_export_prop swapped (t1,t2), so check non-degenerate geometry
    print(f"[KIT-R9] {name} | tris={len(tris)} | bounds={meta['min_cm']}..{meta['max_cm']} | vol6={vol6:.1f}")
    return meta, geo


# Reuse R8's exact right-handed Blender box builder (100% outward-facing normals before bevel!)
add_box_ue = R8.add_box_ue


def ue_pyr_for_local_z(dir_ue: Vector, spin_deg: float = 0.0):
    """Returns UE (pitch, yaw, roll) rotating local +Z=(0,0,1) onto unit dir_ue (exact matrix verified!)."""
    u = dir_ue.normalized()
    h = math.hypot(u.x, u.y)
    if h < 1e-5:
        pitch = 0.0 if u.z >= 0.0 else 180.0
        yaw = spin_deg
    else:
        yaw = math.degrees(math.atan2(u.y, u.x))
        pitch = -math.degrees(math.atan2(h, u.z))
    chk = R8.ue_rot_matrix(pitch, yaw, 0.0) @ Vector((0.0, 0.0, 1.0))
    if (chk - u).length > 1e-3:
        raise RuntimeError(f"ue_pyr_for_local_z mismatch: target={u} got={chk}")
    return (round(pitch, 2), round(yaw, 2), 0.0)


def add_prism_ue(bm, p0_ue, p1_ue, r0_cm, r1_cm, segs=6, mat_idx=0, tip_len_cm=0.0):
    """Adds a realistic faceted hexagonal crystal prism (optional pyramidal termination) in UE cm."""
    p0 = R8.ue_to_bl(p0_ue)
    p1 = R8.ue_to_bl(p1_ue)
    axis = p1 - p0
    length = axis.length
    if length < 1e-5:
        return
    zdir = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(zdir.z) < 0.92 else Vector((1, 0, 0))
    xdir = zdir.cross(ref).normalized()
    ydir = zdir.cross(xdir).normalized()
    r0, r1 = r0_cm * 0.01, r1_cm * 0.01
    ring0, ring1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        ring0.append(bm.verts.new(p0 + (xdir * ca + ydir * sa) * r0))
        ring1.append(bm.verts.new(p1 + (xdir * ca + ydir * sa) * r1))
    for k in range(segs):
        kn = (k + 1) % segs
        try:
            f = bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
            f.material_index = mat_idx
            f.smooth = False
        except ValueError:
            pass
    try:
        fb = bm.faces.new(list(reversed(ring0)))
        fb.material_index = mat_idx
    except ValueError:
        pass
    if tip_len_cm > 0.5:
        tip = bm.verts.new(p1 + zdir * (tip_len_cm * 0.01))
        for k in range(segs):
            kn = (k + 1) % segs
            try:
                f = bm.faces.new((ring1[k], ring1[kn], tip))
                f.material_index = mat_idx
                f.smooth = False
            except ValueError:
                pass
    else:
        try:
            ft = bm.faces.new(ring1)
            ft.material_index = mat_idx
        except ValueError:
            pass


def add_chain_link_ue(bm, center_ue, dir_ue, normal_ue, link_len_cm=9.5, link_w_cm=5.2, wire_r_cm=1.05, mat_idx=0):
    """Builds a real 3D forged-iron oval chain link along dir_ue with loop plane spanned by (dir_ue, normal_ue)."""
    d = Vector(dir_ue).normalized()
    n = Vector(normal_ue).normalized()
    b = d.cross(n).normalized()
    n = b.cross(d).normalized()
    cx, cy, cz = center_ue
    n_pts = 10
    pts = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        u = 0.5 * link_len_cm * math.cos(ang)
        v = 0.5 * link_w_cm * math.sin(ang)
        p = Vector((cx, cy, cz)) + d * u + n * v
        pts.append((p.x, p.y, p.z))
    for i in range(n_pts):
        p0 = pts[i]
        p1 = pts[(i + 1) % n_pts]
        R8.add_cylinder_ue(bm, p0, p1, wire_r_cm, wire_r_cm, segs=6, mat_idx=mat_idx, cap_ends=False)


# -----------------------------------------------------------------------------
# 1) Sculpt Bespoke AAA Split Room Architectural & Storytelling Kits
# -----------------------------------------------------------------------------
def sculpt_mine_timber_portal(fbx_path: Path):
    """Heavy medieval quarry oak portal frame + knee braces + overhead timber cribbing + forged iron straps & lantern hook.
    Local +Y faces INTO the hub; clear opening 310 cm wide (X=-155..+155) x 285 cm tall (Z=0..285)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=Oak, 2=Endgrain, 3=ScaleIron
    # Twin heavy main posts (left X=-178, right X=+178, embedded -35 cm into mud)
    for sx in (-1, 1):
        add_box_ue(bm, (sx * 178.0, 0.0, 148.0), (38.0, 40.0, 366.0), mat_idx=0, bevel_cm=2.2)
        # Secondary deeper frame post at Y=-110 cm (creates deep mine portal reveal!)
        add_box_ue(bm, (sx * 176.0, -110.0, 145.0), (34.0, 36.0, 360.0), mat_idx=0, bevel_cm=2.0)
        # Diagonal knee braces in X-Z plane (front & rear, bottom embedded in post, top embedded in lintel!)
        add_box_ue(bm, (sx * 128.0, 0.0, 274.0), (22.0, 26.0, 118.0), rot_pyr=(sx * 45.0, 0.0, 0.0), mat_idx=0, bevel_cm=1.5)
        add_box_ue(bm, (sx * 128.0, -110.0, 270.0), (20.0, 24.0, 114.0), rot_pyr=(sx * 45.0, 0.0, 0.0), mat_idx=0, bevel_cm=1.5)
        # Side timber lagging planks between front & back posts
        for lz in (35.0, 95.0, 155.0, 215.0, 275.0):
            add_box_ue(bm, (sx * 194.0, -55.0, lz), (12.0, 128.0, 44.0), mat_idx=0, bevel_cm=0.8)
        # Forged iron post base shoes & corner gusset brackets + bolts
        add_box_ue(bm, (sx * 178.0, 0.0, 18.0), (43.0, 45.0, 32.0), mat_idx=3, bevel_cm=0.8)
        add_box_ue(bm, (sx * 178.0, 0.0, 316.0), (44.0, 46.0, 24.0), mat_idx=3, bevel_cm=0.8)
        add_box_ue(bm, (sx * 178.0, 22.0, 294.0), (14.0, 6.0, 56.0), mat_idx=3, bevel_cm=0.5)

    # Massive overhanging header lintel beams (front & rear)
    add_box_ue(bm, (0.0, 0.0, 332.0), (436.0, 44.0, 40.0), mat_idx=0, bevel_cm=2.5)
    add_box_ue(bm, (0.0, -110.0, 328.0), (424.0, 40.0, 38.0), mat_idx=0, bevel_cm=2.2)
    # Overhead roof timber lagging poles spanning between front & back lintels (dark weathered mossy timber!)
    for ix in range(-4, 5):
        px = ix * 44.0
        R8.add_cylinder_ue(bm, (px, -155.0, 356.0), (px, 28.0, 358.0), 14.0, 13.5, segs=8, mat_idx=0, bend_cm=1.8)
    # Forged iron center lintel reinforcing strap (NO hanging lamp hook!)
    add_box_ue(bm, (0.0, 0.0, 332.0), (24.0, 48.0, 44.0), mat_idx=3, bevel_cm=0.8)
    return export_kit(
        bm, "SM_CAV_R9_MineTimberPortal", R9_SRC / "SM_CAV_R9_MineTimberPortal.fbx",
        ["DarkWood", "Oak", "Endgrain", "ScaleIron"],
    )


def sculpt_portcullis_gate(fbx_path: Path):
    """Heavy dungeon forged-iron drop portcullis grille (306 cm wide x 285 cm tall).
    Origin sits at BOTTOM of raised pike tips (Z=0), so placing at Z=225 cm suspends the spiked lower grille
    visibly at Z=225..310 cm (above player headroom 225 cm!) while side guide tracks anchor cleanly down to ground!"""
    bm = bmesh.new()
    # Slots: 0=ScaleIron, 1=Steel
    # Grille bars spanning Z = 10..135 cm (raised top portion visible inside 320 cm arch!)
    bar_xs = [-142.0 + i * 28.4 for i in range(11)]
    for bx in bar_xs:
        # Vertical square iron bar
        add_box_ue(bm, (bx, 0.0, 82.0), (5.2, 5.2, 138.0), mat_idx=0, bevel_cm=0.5)
        # Sharp forged pike tip at bottom (Z = -10..+14 cm)
        add_prism_ue(bm, (bx, 0.0, 14.0), (bx, 0.0, 2.0), 3.4, 2.6, segs=4, mat_idx=1, tip_len_cm=14.0)
    # 3 heavy riveted horizontal crossbars
    for bz in (22.0, 68.0, 114.0):
        add_box_ue(bm, (0.0, 0.0, bz), (304.0, 8.5, 9.5), mat_idx=0, bevel_cm=0.7)
        for bx in bar_xs:
            add_box_ue(bm, (bx, 4.8, bz), (4.2, 2.2, 4.2), mat_idx=1, bevel_cm=0.3)
    # Side recessed iron drop-gate guide channels extending down into rock jambs (Z = -245..+145 cm!)
    for sx in (-1, 1):
        add_box_ue(bm, (sx * 155.0, 0.0, -50.0), (12.0, 18.0, 390.0), mat_idx=0, bevel_cm=0.8)
    return export_kit(
        bm, "SM_CAV_R9_PortcullisGate", R9_SRC / "SM_CAV_R9_PortcullisGate.fbx",
        ["ScaleIron", "Steel"],
    )


def sculpt_mine_rails_curved(fbx_path: Path, world_origin_xyz=(0.0, 0.0, 0.0), terrain_bvh=None):
    """Curved narrow-gauge forged-iron mine tracks (5.4 m arc, 96 cm gauge) conformed directly to exact terrain_bvh!
    Every single oak sleeper left/mid/right end buries -8.5 cm into mud (0.0 cm floating!), and continuous swept
    iron rails drape smoothly across the exact terrain heightfield."""
    bm = bmesh.new()
    # Slots: 0=ScaleIron, 1=Steel, 2=DarkWood
    ox0, oy0, oz0 = world_origin_xyz
    n_seg = 22
    pts = []
    for i in range(n_seg + 1):
        t = i / n_seg
        # Smooth natural curve emerging from Left Mine Portal (+Y = 0..540 cm, sweeping -X = 0..-195 cm) — 100% on dry/damp flat hub earth!
        y = t * 540.0
        x = -195.0 * (t ** 1.75)
        pts.append((x, y))

    tangents = []
    for i in range(len(pts)):
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(len(pts) - 1, i + 1)]
        dx, dy = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        l = max(1e-5, math.hypot(dx, dy))
        tangents.append((dx / l, dy / l))

    def local_ground_z(lx, ly):
        if terrain_bvh is None:
            return 0.0
        h, _ = R8.bvh_ray_down(terrain_bvh, ox0 + lx, oy0 + ly, start_z=450.0)
        return (h.z - oz0) if h is not None else 0.0

    # Rough weathered oak sleepers every ~50 cm — buried -8.5 cm below lowest of left/mid/right terrain -> 0.0 cm floating!
    for i in range(0, len(pts), 2):
        cx, cy = pts[i]
        tx, ty = tangents[i]
        nx, ny = -ty, tx
        yaw = math.degrees(math.atan2(ty, tx))
        z_l = local_ground_z(cx - nx * 70.0, cy - ny * 70.0)
        z_m = local_ground_z(cx, cy)
        z_r = local_ground_z(cx + nx * 70.0, cy + ny * 70.0)
        z_top = max(z_l, z_m, z_r) + 3.2
        z_bot = min(z_l, z_m, z_r) - 9.0
        sh_z = max(12.0, z_top - z_bot)
        add_box_ue(bm, (cx, cy, 0.5 * (z_top + z_bot)), (15.0, 144.0, sh_z), rot_pyr=(0.0, yaw, 0.0), mat_idx=2, bevel_cm=1.0)
        for side in (-1, 1):
            px_t, py_t = cx + nx * (48.0 * side), cy + ny * (48.0 * side)
            add_box_ue(bm, (px_t, py_t, z_top + 1.0), (11.0, 12.0, 2.2), rot_pyr=(0.0, yaw, 0.0), mat_idx=0, bevel_cm=0.3)

    # Continuous seamless swept twin forged-iron rails draped along exact terrain heightfield!
    profile = [
        (-3.6,  0.0),
        ( 3.6,  0.0),
        ( 3.2,  1.8),
        ( 1.9,  2.4),
        ( 1.9,  5.4),
        ( 3.0,  6.0),
        ( 2.8,  8.4),
        (-2.8,  8.4),
        (-3.0,  6.0),
        (-1.9,  5.4),
        (-1.9,  2.4),
        (-3.2,  1.8),
    ]
    np = len(profile)
    # Precompute smooth centerline rail base Z along track so rails never kink
    base_zs = []
    for i in range(len(pts)):
        cx, cy = pts[i]
        tx, ty = tangents[i]
        nx, ny = -ty, tx
        base_zs.append(max(local_ground_z(cx - nx * 48.0, cy - ny * 48.0), local_ground_z(cx, cy), local_ground_z(cx + nx * 48.0, cy + ny * 48.0)) + 3.8)
    # 1-pass neighbor smooth on rail Z (within 1 cm)
    smooth_zs = [
        0.25 * base_zs[max(0, i - 1)] + 0.50 * base_zs[i] + 0.25 * base_zs[min(len(base_zs) - 1, i + 1)]
        for i in range(len(base_zs))
    ]
    for side in (-1, 1):
        rings = []
        for i in range(len(pts)):
            x0, y0 = pts[i]
            tx, ty = tangents[i]
            nx, ny = -ty, tx
            base_x = x0 + nx * (48.0 * side)
            base_y = y0 + ny * (48.0 * side)
            rz0 = smooth_zs[i]
            ring = []
            for loff, zc in profile:
                px = base_x + nx * loff
                py = base_y + ny * loff
                ring.append(bm.verts.new(R8.ue_to_bl((px, py, rz0 + zc))))
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(np):
                kn = (k + 1) % np
                f = bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
                f.material_index = 1 if (5 <= k <= 7) else 0
                f.smooth = False
        for r_end, rev in ((rings[0], False), (rings[-1], True)):
            f = bm.faces.new(tuple(reversed(r_end)) if rev else tuple(r_end))
            f.material_index = 0

    return export_kit(
        bm, "SM_CAV_R9_MineRailsCurved", fbx_path,
        ["ScaleIron", "Steel", "DarkWood"],
    )


def sculpt_mine_ore_cart(fbx_path: Path):
    """Crisp medieval quarry timber & forged-iron ore cart (16-seg flanged iron wheels, oak hopper, dark limestone rubble)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=Oak, 2=ScaleIron, 3=HostRock
    # Heavy chassis frame beams (Z = 24..34 cm)
    for sy in (-46.0, 46.0):
        add_box_ue(bm, (0.0, sy, 29.0), (156.0, 11.0, 11.0), mat_idx=0, bevel_cm=0.8)
    for sx in (-66.0, 0.0, 66.0):
        add_box_ue(bm, (sx, 0.0, 29.0), (11.0, 102.0, 10.0), mat_idx=0, bevel_cm=0.6)
    # Iron bumpers & coupling hook at both ends
    for sx in (-80.0, 80.0):
        add_box_ue(bm, (sx, 0.0, 29.0), (8.0, 84.0, 10.0), mat_idx=2, bevel_cm=0.6)

    # 2 steel axles & 4 smooth 16-segment flanged forged-iron wheels (bottom of wheels at Z=0.0 cm!)
    for ax in (-46.0, 46.0):
        R8.add_cylinder_ue(bm, (ax, -56.0, 19.0), (ax, 56.0, 19.0), 3.6, 3.6, segs=12, mat_idx=2)
        for sy in (-48.0, 48.0):
            # Main wheel tread (radius 19 cm -> bottom cleanly at Z=0!)
            R8.add_cylinder_ue(bm, (ax, sy - 3.6, 19.0), (ax, sy + 3.6, 19.0), 19.0, 19.0, segs=16, mat_idx=2)
            # Inner guide flange (radius 21.5 cm)
            s_in = -1.0 if sy > 0 else 1.0
            R8.add_cylinder_ue(bm, (ax, sy + s_in * 3.0, 19.0), (ax, sy + s_in * 5.2, 19.0), 21.2, 21.2, segs=16, mat_idx=2)
            # Axle hub cap
            R8.add_cylinder_ue(bm, (ax, sy - s_in * 3.5, 19.0), (ax, sy - s_in * 6.5, 19.0), 6.2, 5.2, segs=12, mat_idx=2)

    # Hopper bed floor (Z = 34..39 cm) + sturdy vertical flared timber plank side walls (Z = 38..94 cm)
    add_box_ue(bm, (0.0, 0.0, 36.5), (144.0, 96.0, 5.5), mat_idx=0, bevel_cm=0.5)
    for row_z, half_y, half_x, tilt in [
        (46.0, 49.0, 72.0, 6.0),
        (60.0, 51.0, 74.0, 6.0),
        (74.0, 53.0, 76.0, 6.0),
        (88.0, 55.0, 78.0, 6.0),
    ]:
        for sy in (-1, 1):
            add_box_ue(bm, (0.0, sy * half_y, row_z), (half_x * 2.0, 5.0, 13.2), rot_pyr=(0.0, 0.0, -sy * tilt), mat_idx=0, bevel_cm=0.5)
        for sx in (-1, 1):
            add_box_ue(bm, (sx * half_x, 0.0, row_z), (5.0, half_y * 2.0 + 2.0, 13.2), rot_pyr=(sx * tilt, 0.0, 0.0), mat_idx=0, bevel_cm=0.5)

    # Forged-iron top rim rail + vertical corner & side reinforcement straps
    for sy in (-1, 1):
        add_box_ue(bm, (0.0, sy * 56.5, 95.5), (160.0, 7.0, 4.5), mat_idx=2, bevel_cm=0.4)
        for sx in (-74.0, -28.0, 28.0, 74.0):
            add_box_ue(bm, (sx, sy * 53.5, 65.0), (5.5, 3.2, 62.0), rot_pyr=(0.0, 0.0, -sy * 6.0), mat_idx=2, bevel_cm=0.3)
    for sx in (-1, 1):
        add_box_ue(bm, (sx * 79.0, 0.0, 95.5), (7.0, 118.0, 4.5), mat_idx=2, bevel_cm=0.4)

    # Quarried dark limestone & coal ore heap inside hopper (irregular faceted boulders, Z=70..112 cm)
    rng = random.Random(9973)
    for _ in range(18):
        ox = rng.uniform(-54.0, 54.0)
        oy = rng.uniform(-34.0, 34.0)
        oz = rng.uniform(74.0, 98.0) - 0.14 * (abs(ox) + abs(oy))
        r = rng.uniform(11.0, 19.0)
        add_prism_ue(bm, (ox, oy, oz - r * 0.6), (ox + rng.uniform(-5, 5), oy + rng.uniform(-5, 5), oz + r * 0.7),
                     r, r * 0.72, segs=6, mat_idx=3, tip_len_cm=r * 0.4)

    return export_kit(
        bm, "SM_CAV_R9_MineOreCart", fbx_path,
        ["DarkWood", "Oak", "ScaleIron", "HostRock"],
    )


def sculpt_wayfinder_signpost(fbx_path: Path):
    """Hand-hewn weathered dark oak 3-way cavern signpost (tapered arrow-pointed signboards + iron straps & bolts, 0 text)."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=Oak, 2=ScaleIron
    # Main rugged vertical oak post (embedded -42 cm into mossy rock plinth, rising to +196 cm)
    R8.add_cylinder_ue(bm, (0.0, 0.0, -42.0), (0.0, 0.0, 198.0), 8.6, 7.2, segs=8, mat_idx=0, bend_cm=2.0)
    # Iron base ferrule collar where post enters rock
    R8.add_cylinder_ue(bm, (0.0, 0.0, -6.0), (0.0, 0.0, 14.0), 9.4, 9.2, segs=10, mat_idx=2)

    # 3 hand-hewn tapered arrow-pointed boards pointing Left (-Y), Center (+X), Right (+Y)
    arms = [
        (-90.0, 168.0, 62.0, 18.0,  2.5),   # Left -> Mine Galleries (-Y)
        (  0.0, 145.0, 58.0, 17.0, -1.8),   # Center -> River Grotto (+X)
        ( 90.0, 122.0, 60.0, 18.0,  2.2),   # Right -> Crystal Fissure (+Y)
    ]
    for yaw, z, body_len, tip_len, roll_tilt in arms:
        rad = math.radians(yaw)
        ca, sa = math.cos(rad), math.sin(rad)
        # Main weathered dark-oak board body (offset forward along arm direction)
        cx, cy = ca * (body_len * 0.34), sa * (body_len * 0.34)
        add_box_ue(bm, (cx, cy, z), (body_len, 4.4, 15.6), rot_pyr=(roll_tilt, yaw, 0.0), mat_idx=0, bevel_cm=1.0)
        # Sculpted bevelled triangular arrow-point tip at outer end of signboard!
        x_tip0 = body_len * 0.84
        x_tip1 = x_tip0 + tip_len
        p_t0 = (ca * x_tip0, sa * x_tip0, z - math.sin(math.radians(roll_tilt)) * 14.0)
        p_t1 = (ca * x_tip1, sa * x_tip1, z - math.sin(math.radians(roll_tilt)) * 18.0)
        add_prism_ue(bm, p_t0, p_t1, 7.8, 1.0, segs=4, mat_idx=0, tip_len_cm=2.0)
        # Forged iron strap band + twin bolt heads wrapping post at each plank
        R8.add_cylinder_ue(bm, (0.0, 0.0, z - 4.2), (0.0, 0.0, z + 4.2), 9.0, 9.0, segs=10, mat_idx=2)
        for boff in (12.0, 20.0):
            add_box_ue(bm, (ca * boff, sa * boff, z), (3.0, 5.8, 3.0), rot_pyr=(roll_tilt, yaw, 0.0), mat_idx=2, bevel_cm=0.3)
    # Forged iron conical post cap
    R8.add_cylinder_ue(bm, (0.0, 0.0, 196.0), (0.0, 0.0, 205.0), 8.4, 4.8, segs=8, mat_idx=2)
    return export_kit(
        bm, "SM_CAV_R9_WayfinderSignpost", R9_SRC / "SM_CAV_R9_WayfinderSignpost.fbx",
        ["DarkWood", "Oak", "ScaleIron"],
    )


def sculpt_quarry_pickaxe(fbx_path: Path):
    """Photorealistic medieval miner's pickaxe (worn hickory shaft + forged-iron tapered double head)."""
    bm = bmesh.new()
    # Slots: 0=Oak, 1=ScaleIron, 2=Steel
    R8.add_cylinder_ue(bm, (0.0, 0.0, 0.0), (0.0, 0.0, 88.0), 2.2, 2.5, segs=10, mat_idx=0, bend_cm=0.6)
    # Center iron eye collar
    add_box_ue(bm, (0.0, 0.0, 80.0), (9.5, 6.8, 8.2), mat_idx=1, bevel_cm=0.8)
    # Curved pick point (+X) & chisel adze blade (-X)
    add_prism_ue(bm, (4.0, 0.0, 80.0), (24.0, 0.0, 74.5), 3.6, 1.8, segs=4, mat_idx=1, tip_len_cm=9.0)
    add_box_ue(bm, (-14.5, 0.0, 77.5), (22.0, 5.6, 3.2), rot_pyr=(14.0, 0.0, 0.0), mat_idx=2, bevel_cm=0.4)
    return export_kit(
        bm, "SM_CAV_R9_QuarryPickaxe", R9_SRC / "SM_CAV_R9_QuarryPickaxe.fbx",
        ["Oak", "ScaleIron", "Steel"],
    )


def sculpt_fissure_chains_and_bracket(fbx_path: Path, x_west_local=-195.0, x_east_local=195.0):
    """Heavy forged-iron diagonal anchor chains spanning exact BVH rock-wall-to-wall across Right Crystal Fissure."""
    bm = bmesh.new()
    # Slots: 0=ScaleIron, 1=DarkWood
    # Two dramatic catenary iron anchor chains bolted -16 cm INSIDE the real West & East rock walls!
    chain_spans = [
        ((x_west_local - 14.0, -32.0, 298.0), (x_east_local + 14.0,  22.0, 266.0), 36.0),
        ((x_west_local - 16.0,  28.0, 256.0), (x_east_local + 16.0, -24.0, 290.0), 28.0),
    ]
    for p0, p1, sag in chain_spans:
        # Rock-bolted forged-iron piton plates anchored into cliff faces at both ends
        for ep in (p0, p1):
            add_box_ue(bm, ep, (18.0, 18.0, 18.0), mat_idx=0, bevel_cm=1.5)
        span_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        n_links = max(28, int(span_len / 9.8))
        prev = None
        for i in range(n_links + 1):
            t = i / n_links
            px = lerp(p0[0], p1[0], t)
            py = lerp(p0[1], p1[1], t)
            pz = lerp(p0[2], p1[2], t) - sag * math.sin(t * math.pi)
            cur = Vector((px, py, pz))
            if prev is not None:
                mid = 0.5 * (prev + cur)
                d = (cur - prev).normalized()
                n = Vector((0, 0, 1)) if (i % 2 == 0) else Vector((0, 1, 0))
                add_chain_link_ue(bm, (mid.x, mid.y, mid.z), d, n, link_len_cm=12.5, link_w_cm=6.4, wire_r_cm=1.35, mat_idx=0)
            prev = cur
    return export_kit(
        bm, "SM_CAV_R9_FissureChains", fbx_path,
        ["ScaleIron", "DarkWood"],
    )


def sculpt_lantern_gibbet(fbx_path: Path):
    """Grounded heavy oak & forged-iron miner's lantern gibbet post (cantilever hook at local (56, 0, 250))."""
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=Oak, 2=ScaleIron
    # Vertical chamfered oak post buried -36 cm into earth, rising to Z=268 cm
    add_box_ue(bm, (0.0, 0.0, 116.0), (18.0, 18.0, 304.0), mat_idx=0, bevel_cm=1.4)
    # Stone-weighted timber base collar & iron ground band
    add_box_ue(bm, (0.0, 0.0, 12.0), (24.0, 24.0, 22.0), mat_idx=2, bevel_cm=0.8)
    # Horizontal overhanging timber cross-arm extending +X to X=+66 cm at Z=256 cm (dark weathered timber!)
    add_box_ue(bm, (28.0, 0.0, 256.0), (84.0, 14.0, 14.0), mat_idx=0, bevel_cm=1.0)
    # 45-deg diagonal timber knee brace supporting cross-arm in X-Z plane (bottom in post, top in arm!)
    add_box_ue(bm, (26.0, 0.0, 226.0), (11.0, 11.0, 66.0), rot_pyr=(-45.0, 0.0, 0.0), mat_idx=0, bevel_cm=0.8)
    # Forged-iron cap collar + hanging hook rod descending to Z=238 cm at X=+56 cm
    add_box_ue(bm, (0.0, 0.0, 256.0), (22.0, 22.0, 18.0), mat_idx=2, bevel_cm=0.6)
    add_box_ue(bm, (56.0, 0.0, 256.0), (10.0, 17.0, 17.0), mat_idx=2, bevel_cm=0.5)
    R8.add_cylinder_ue(bm, (56.0, 0.0, 248.0), (56.0, 0.0, 232.0), 1.8, 1.5, segs=8, mat_idx=2)
    return export_kit(
        bm, "SM_CAV_R9_LanternGibbet", fbx_path,
        ["DarkWood", "Oak", "ScaleIron"],
    )


def sculpt_crystal_vein(name: str, fbx_path: Path, mat_name: str, seed: int):
    """Natural fractured geological mineral quartz cluster (12 slender faceted prisms, NO blocky host chunk!).
    Local +Z is outward growth normal; root extends down to Z=-22 cm so embedding into BVH cliff faces is 100% seamless."""
    rng = random.Random(seed)
    bm = bmesh.new()
    # Single slot: 0=CrystalMineral (direct insertion into real scanned Quixel limestone wall cracks!)
    specs = [
        # (r_offset_lo, r_offset_hi, tilt_lo, tilt_hi, h_lo, h_hi, rad_lo, rad_hi)
        (0.0,  2.5, 0.04, 0.14, 38.0, 56.0, 5.2, 7.6),
        (3.0,  9.0, 0.14, 0.30, 32.0, 48.0, 4.4, 6.6),
        (4.0, 12.0, 0.18, 0.38, 26.0, 42.0, 3.8, 5.8),
        (6.0, 16.0, 0.24, 0.50, 20.0, 34.0, 3.2, 5.0),
        (6.0, 18.0, 0.28, 0.58, 16.0, 28.0, 2.8, 4.4),
        (8.0, 20.0, 0.32, 0.64, 14.0, 26.0, 2.4, 4.0),
        (5.0, 15.0, 0.20, 0.45, 18.0, 32.0, 2.6, 4.2),
        (8.0, 22.0, 0.35, 0.68, 12.0, 24.0, 2.2, 3.6),
        (3.0, 11.0, 0.12, 0.28, 22.0, 36.0, 3.0, 4.6),
        (7.0, 19.0, 0.30, 0.62, 12.0, 22.0, 2.0, 3.4),
        (9.0, 23.0, 0.38, 0.72, 10.0, 20.0, 1.8, 3.0),
        (4.0, 13.0, 0.16, 0.36, 15.0, 26.0, 2.4, 3.8),
    ]
    for k, (d0, d1, t0, t1, h0, h1, r0a, r0b) in enumerate(specs):
        ang = k * 2.39996 + rng.uniform(-0.22, 0.22)  # golden-angle natural phyllotaxis spread
        dist = rng.uniform(d0, d1)
        bx, by = dist * math.cos(ang), dist * math.sin(ang)
        tilt = rng.uniform(t0, t1)
        h = rng.uniform(h0, h1)
        rad = rng.uniform(r0a, r0b)
        tip_x = bx + math.cos(ang) * h * math.sin(tilt)
        tip_y = by + math.sin(ang) * h * math.sin(tilt)
        tip_z = h * math.cos(tilt)
        add_prism_ue(bm, (bx * 0.55, by * 0.55, -20.0), (tip_x, tip_y, tip_z), rad, rad * 0.78, segs=6, mat_idx=0, tip_len_cm=rad * 1.9)
    return export_kit(bm, name, fbx_path, [mat_name])


# -----------------------------------------------------------------------------
# 2) Sculpt Continuous Uneven Split Room + Connecting Tunnel Terrain
#    RoadUpgrade-R48 4-Channel Vertex Colors (R=Dry, G=Moss, B=WetMud, A=Bedrock)
# -----------------------------------------------------------------------------
def evaluate_split_terrain(x: float, y: float):
    w_macro = R8.fbm2(x * 0.0014 + 3.1, y * 0.0014 - 2.4)
    w_med   = R8.fbm2(x * 0.0048 - 1.7, y * 0.0048 + 4.3)
    w_fine  = R8.fbm2(x * 0.015  + 5.2, y * 0.015  - 1.9)

    # Base deep bedrock outside corridors & chamber
    z = -120.0 + 18.0 * w_macro + 6.0 * w_med
    m_dry = 0.0
    m_moss = 0.0
    m_wet = 0.0
    m_rock = 0.0

    # A) Connecting Tunnel from Scene 1 Back Passage (2820,-900, Z=78) -> Entry (4360,-2450, Z=72)
    d_ct, lat_ct, s_ct, len_ct, _, _ = R8.query_polyline_signed(x, y, CONNECT_TUNNEL_PTS)
    t_ct = clamp(s_ct / max(1.0, len_ct), 0.0, 1.0)
    # Taper connecting-tunnel flat plateau cleanly past X=4340 so the broad entry ramp slopes gently (~5 deg!)
    m_ct = (1.0 - smoothstep(230.0, 445.0 + 30.0 * w_med, d_ct)) * (1.0 - smoothstep(4320.0, 4520.0, x))
    if m_ct > 0.001:
        rut = math.exp(-((abs(lat_ct) - 62.0) / 36.0) ** 2) * 0.72
        z_ct = lerp(78.0, ENTRY_Z, smoothstep(0.05, 0.95, t_ct)) - 4.2 * rut + 4.5 * w_med + 1.8 * w_fine
        z = max(z, lerp(-120.0, z_ct, m_ct))
        core = 1.0 - smoothstep(145.0, 260.0, d_ct)
        m_dry = max(m_dry, core * 0.78)
        m_wet = max(m_wet, core * (0.28 + 0.45 * rut))
        m_moss = max(m_moss, m_ct * (1.0 - core) * 0.52)

    # B) Entry Ramp & Wide Throat Apron descending smoothly from Entry (4180,-2360, Z=72) -> Main Hub (4740,-2450, Z=42)
    #    Generous lateral width (420..680 cm) guarantees ZERO drop-off ditch along the inner right curve (~4.5 deg slope!)
    d_er, t_er = R8.dist_point_to_seg_2d(x, y, 4120.0, -2340.0, 4740.0, -2450.0)
    m_er = 1.0 - smoothstep(420.0, 680.0, d_er)
    if m_er > 0.001:
        z_er = lerp(ENTRY_Z, FLOOR_Z, smoothstep(0.08, 0.95, t_er)) + 2.2 * w_med + 1.4 * w_fine
        z = max(z, lerp(-120.0, z_er, m_er))
        core_er = 1.0 - smoothstep(220.0, 380.0, d_er)
        m_dry = max(m_dry, core_er * 0.72)
        m_rock = max(m_rock, core_er * 0.52)
        m_moss = max(m_moss, m_er * (1.0 - core_er) * 0.50)

    # C) Main 24m x 22m Organic Split Cavern Hub Floor (centered at SPLIT_CTR = (5550, -2450))
    dx = (x - SPLIT_CTR[0]) / 1240.0
    dy = (y - SPLIT_CTR[1]) / 1160.0
    ang = math.atan2(dy, dx)
    lobe = 1.0 + 0.07 * math.cos(ang * 4.0) + 0.04 * math.sin(ang * 3.0 + 0.8) + 0.05 * w_macro
    r_hub = math.hypot(dx, dy) / lobe
    m_hub = 1.0 - smoothstep(0.86, 1.18, r_hub)
    if m_hub > 0.001:
        # Natural undulating stony earth (+/- 6.5 cm) with subtly level pad around Central Cairn
        d_cairn = math.hypot(x - CAIRN_XY[0], y - CAIRN_XY[1])
        z_hub = FLOOR_Z + 6.2 * w_med + 2.4 * w_fine
        z_hub = lerp(z_hub, FLOOR_Z + 3.0, 1.0 - smoothstep(110.0, 210.0, d_cairn))
        z = max(z, lerp(-120.0, z_hub, m_hub))
        in_hub = 1.0 - smoothstep(0.75, 1.05, r_hub)
        m_dry = max(m_dry, in_hub * (0.52 + 0.32 * max(0.0, w_med)))
        m_moss = max(m_moss, in_hub * smoothstep(0.45, 0.96, r_hub) * (0.45 + 0.35 * max(0.0, w_macro)))
        m_wet = max(m_wet, in_hub * clamp(0.28 - 0.25 * w_med, 0.0, 0.55))

    # D) Left Branch: Mine Galleries Corridor (5550, -3350 -> 5550, -4450, flat Z=42)
    d_mn, lat_mn, _, _, _, _ = R8.query_polyline_signed(x, y, [(5550.0, -3250.0), (5550.0, -4480.0)])
    m_mn = 1.0 - smoothstep(185.0, 320.0, d_mn)
    if m_mn > 0.001:
        rut_m = math.exp(-((abs(lat_mn) - 48.0) / 30.0) ** 2) * 0.65
        z_mn = FLOOR_Z - 3.2 * rut_m + 3.0 * w_med + 1.5 * w_fine
        z = max(z, lerp(-120.0, z_mn, m_mn))
        core_m = 1.0 - smoothstep(140.0, 230.0, d_mn)
        m_dry = max(m_dry, core_m * 0.80)
        m_wet = max(m_wet, core_m * (0.30 + 0.40 * rut_m))

    # E) Center Branch: Subterranean River Corridor (6350, -2450 -> 7700, -2450)
    d_rv, _, _, _, _, _ = R8.query_polyline_signed(x, y, [(6350.0, -2450.0), (7720.0, -2450.0)])
    m_rv = 1.0 - smoothstep(195.0, 340.0, d_rv)
    if m_rv > 0.001:
        z_rv = FLOOR_Z - 4.0 + 3.8 * w_med + 1.6 * w_fine
        z = max(z, lerp(-120.0, z_rv, m_rv))
        m_rock = max(m_rock, m_rv * 0.72)
        m_moss = max(m_moss, m_rv * 0.48)

    # F) Right Branch: Crystal Fissure Descending Ramp & Deep Alcove!
    #    Smooth linear ramp from (5550, -1680, Z=42) -> (5550, -1040, Z=-78) (~10.6 deg butter-smooth stairs!)
    d_cf_ramp, t_cf = R8.dist_point_to_seg_2d(x, y, 5550.0, -1680.0, 5550.0, -1040.0)
    m_cfr = 1.0 - smoothstep(175.0, 315.0, d_cf_ramp)
    if m_cfr > 0.001:
        z_cfr = lerp(FLOOR_Z, FISSURE_LOW_Z, t_cf) + 1.0 * w_fine
        core_cfr = 1.0 - smoothstep(145.0, 235.0, d_cf_ramp)
        z = max(z, lerp(-120.0, z_cfr, m_cfr))
        if core_cfr > 0.001:
            z = lerp(z, z_cfr, core_cfr)
        m_rock = max(m_rock, core_cfr * 0.92)
        m_dry = max(m_dry, core_cfr * 0.35)

    d_cf_deep, _, _, _, _, _ = R8.query_polyline_signed(x, y, [(5550.0, -1040.0), (5550.0, -450.0)])
    m_cfd = 1.0 - smoothstep(185.0, 320.0, d_cf_deep)
    if m_cfd > 0.001 and y > -1060.0:
        z_cfd = FISSURE_LOW_Z + 2.5 * w_med + 1.0 * w_fine
        core_cfd = (1.0 - smoothstep(145.0, 235.0, d_cf_deep)) * smoothstep(-1060.0, -980.0, y)
        z = max(z, lerp(-120.0, z_cfd, m_cfd))
        if core_cfd > 0.001:
            z = lerp(z, z_cfd, core_cfd)
        m_rock = max(m_rock, m_cfd * 0.90)

    # G) Carve Shallow Subterranean Stream Channel (gentle walkable mossy banks, smooth natural end-taper, wadeable bed Z=-12 cm!)
    d_st, _, s_st, len_st, _, _ = R8.query_polyline_signed(x, y, STREAM_PTS)
    t_st = clamp(s_st / max(1.0, len_st), 0.0, 1.0)
    end_fade = 1.0 - smoothstep(0.84, 1.0, t_st)
    st_w = lerp(175.0, 118.0, t_st) + 22.0 * w_med
    m_stream = (1.0 - smoothstep(st_w * 0.25, st_w * 1.78, d_st)) * end_fade
    if m_stream > 0.001 and z > -40.0:
        bed_z = -12.0 + 3.5 * w_fine
        z = lerp(z, min(z, bed_z), m_stream * 0.90)
        m_wet = max(m_wet, smoothstep(0.05, 0.55, m_stream) * 0.92)
        m_rock = max(m_rock, m_stream * 0.78)
        bank = smoothstep(0.05, 0.35, m_stream) * (1.0 - smoothstep(0.45, 0.82, m_stream))
        m_moss = max(m_moss, bank * 0.75)

    # H) Stamp Organic Irregular Damp Seepage Patches (domain-warped irregular contour, NO oval dark spots!)
    for px0, py0, rx, ry, pang, depth in SPLIT_PUDDLES:
        cs, sn = math.cos(pang), math.sin(pang)
        ux = ((x - px0) * cs + (y - py0) * sn) / (rx * 1.15)
        uy = (-(x - px0) * sn + (y - py0) * cs) / (ry * 1.15)
        r2 = ux * ux + uy * uy + 0.52 * w_med + 0.28 * w_fine
        if r2 < 1.0 and z > WATER_Z + 12.0:
            basin = (1.0 - max(0.0, r2)) ** 2
            z = max(WATER_Z + 10.0, z - (depth * 0.72) * basin)
            m_wet = max(m_wet, 0.58 * smoothstep(0.05, 0.70, 1.0 - math.sqrt(max(0.0, r2))))

    # Encode 4-channel vertex color for M_CAV_R8_RoadAndCampGround (matching Scene 1 RoadUpgrade-R48 balance!)
    # Scope submerged STRICTLY to stream channel so dry descending Right Crystal Fissure (Z=+42->-78) stays dry rock/gravel!
    submerged = (1.0 - smoothstep(WATER_Z - 8.0, WATER_Z + 8.0, z)) * smoothstep(0.05, 0.45, m_stream)
    r_col = clamp(m_dry * (1.0 - 0.85 * submerged), 0.0, 1.0)
    g_col = clamp(m_moss * (1.0 - 0.90 * submerged), 0.0, 1.0)
    b_col = clamp(max(m_wet * (1.0 - submerged), submerged * 0.60), 0.0, 1.0)
    a_col = clamp(max(submerged * 0.95, m_rock * 0.85, (1.0 - max(r_col, g_col)) * 0.42), 0.0, 1.0)
    return z, (r_col, g_col, b_col, a_col)


def build_split_terrain_mesh(fbx_path: Path):
    """Exports continuous high-density uneven split-room + connecting-tunnel terrain mesh
    with real 2K Quixel multi-scale heightmap texture displacement."""
    x0, x1 = 2700.0, 7800.0
    y0, y1 = -4600.0, -360.0
    nx, ny = 400, 336  # ~12.7 cm vertex spacing -> jagged karst bedrock ledges, rubble humps & ruts!

    xs = np.linspace(x0, x1, nx + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    z_base = np.empty((ny + 1, nx + 1), dtype=np.float32)
    vc_arr = np.empty((ny + 1, nx + 1, 4), dtype=np.float32)
    for iy in range(ny + 1):
        y = float(ys[iy])
        for ix in range(nx + 1):
            x = float(xs[ix])
            z0, col = evaluate_split_terrain(x, y)
            z_base[iy, ix] = z0
            vc_arr[iy, ix, 0] = col[0]
            vc_arr[iy, ix, 1] = col[1]
            vc_arr[iy, ix, 2] = col[2]
            vc_arr[iy, ix, 3] = col[3]

    def _np_smoothstep(e0, e1, v):
        t = np.clip((v - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    def _np_seg_dist(px, py, ax, ay, bx, by):
        vx, vy = bx - ax, by - ay
        l2 = max(1e-6, vx * vx + vy * vy)
        t = np.clip(((px - ax) * vx + (py - ay) * vy) / l2, 0.0, 1.0)
        return np.hypot(px - (ax + t * vx), py - (ay + t * vy))

    # Bold uneven cavern bedrock floor across Split Hub (1.08x..1.36x along rocky margins!)
    r_hub = np.hypot((xx - SPLIT_CTR[0]) / 1240.0, (yy - SPLIT_CTR[1]) / 1160.0)
    amp = 1.06 + 0.30 * _np_smoothstep(0.52, 0.96, r_hub)

    # Seam 1 (Connecting Tunnel <-> Scene 1 Back Passage): exact match amp=0.68, rubble=0.52!
    seam_r8 = 1.0 - _np_smoothstep(3450.0, 4250.0, xx)
    amp = amp * (1.0 - seam_r8) + 0.68 * seam_r8

    # Seam 2 (Left Mine Corridor <-> Mine Room 01 Entry Adit): exact match amp=0.62, rail ballast=0.36!
    seam_r10 = 1.0 - _np_smoothstep(-3950.0, -3550.0, yy)
    adit_rail_band = 1.0 - _np_smoothstep(82.0, 155.0, np.abs(xx - 5550.0))
    amp_r10 = 0.62 * (1.0 - 0.42 * adit_rail_band)  # 0.36 on rail bed, 0.62 on shoulders
    amp = amp * (1.0 - seam_r10) + amp_r10 * seam_r10

    # Curved mine rail bed inside Split Hub: gently seat sleepers on uneven crushed ballast
    rail_pts = [(5550.0 - 195.0 * ((k / 8.0) ** 1.75), -3560.0 + 540.0 * (k / 8.0)) for k in range(9)]
    d_rail = np.full_like(xx, 9999.0)
    for k in range(len(rail_pts) - 1):
        ax, ay = rail_pts[k]
        bx, by = rail_pts[k + 1]
        d_rail = np.minimum(d_rail, _np_seg_dist(xx, yy, ax, ay, bx, by))
    hub_rail_band = (1.0 - _np_smoothstep(75.0, 155.0, d_rail)) * (1.0 - seam_r10)
    amp = amp * (1.0 - 0.62 * hub_rail_band)

    # Precision architectural pads: Cairn, Mine Portal sill, Parked Ore Cart, Crystal Fissure Descending Ramp
    pad_cairn = 1.0 - _np_smoothstep(115.0, 215.0, np.hypot(xx - CAIRN_XY[0], yy - CAIRN_XY[1]))
    pad_fiss = 1.0 - _np_smoothstep(155.0, 245.0, _np_seg_dist(xx, yy, 5550.0, -1680.0, 5550.0, -1040.0))
    pad_portal = 1.0 - _np_smoothstep(155.0, 245.0, np.hypot(xx - 5550.0, yy + 3560.0))
    pad_cart = 1.0 - _np_smoothstep(105.0, 185.0, np.hypot(xx - 5175.0, yy + 3230.0))
    pad_any = np.maximum.reduce([pad_cairn, pad_fiss, pad_portal * 0.72, pad_cart * 0.88])
    amp = amp * (1.0 - 0.85 * pad_any)

    rubble_bias = np.clip(0.56 + 0.24 * _np_smoothstep(0.45, 0.92, r_hub), 0.42, 0.86)
    rubble_bias = rubble_bias * (1.0 - seam_r8) + 0.52 * seam_r8
    rubble_bias = rubble_bias * (1.0 - seam_r10) + 0.55 * seam_r10

    rel = HMD.evaluate_world_height_relief_grid(
        xx, yy, amp_scale=amp, rubble_bias=rubble_bias,
        macro_cm=7.8, meso_cm=4.0, fine_cm=1.1,
    )
    z_final = z_base + rel["dz_cm"]
    # Keep dry hub walkable floor above subterranean stream surface (+28 cm) outside stream/fissure
    in_fiss = (yy > -1720.0) & (np.abs(xx - 5550.0) < 340.0)
    dry_hub = (z_base > WATER_Z + 11.0) & (~in_fiss)
    z_final = np.where(dry_hub, np.maximum(WATER_Z + 9.0, z_final), z_final)

    # Couple protruding rock ridges & damp depressions into vertex masks
    no_pad = (1.0 - pad_any) * np.where(z_base > WATER_Z + 4.0, 1.0, 0.25)
    vc_arr[:, :, 3] = np.clip(vc_arr[:, :, 3] + 0.48 * rel["ridge01"] * no_pad, 0.0, 1.0)
    vc_arr[:, :, 2] = np.clip(
        vc_arr[:, :, 2] + 0.16 * rel["pocket01"] * no_pad - 0.15 * rel["ridge01"] * no_pad,
        0.0, 1.0,
    )

    HMD.save_terrain_heightmap_artifacts(
        "R9_SplitTerrain", z_final, z_final - z_base,
        (x1 - x0) / nx, (y1 - y0) / ny,
    )

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("SM_CAV_R9_SplitTerrain")
    obj = bpy.data.objects.new("SM_CAV_R9_SplitTerrain", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    ue_verts, vcols, bm_verts = [], [], []
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            x = float(xx[iy, ix])
            y = float(yy[iy, ix])
            z = float(z_final[iy, ix])
            ue_verts.append(Vector((x, y, z)))
            vcols.append((
                float(vc_arr[iy, ix, 0]), float(vc_arr[iy, ix, 1]),
                float(vc_arr[iy, ix, 2]), float(vc_arr[iy, ix, 3]),
            ))
            bm_verts.append(bm.verts.new(R8.ue_to_bl((x, y, z))))

    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    stride = nx + 1
    ue_tris = []
    for iy in range(ny):
        r0, r1 = iy * stride, (iy + 1) * stride
        for ix in range(nx):
            v00, v10, v11, v01 = bm_verts[r0 + ix], bm_verts[r0 + ix + 1], bm_verts[r1 + ix + 1], bm_verts[r1 + ix]
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            i00, i10, i11, i01 = r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix
            ue_tris.append((i00, i10, i11))
            ue_tris.append((i00, i11, i01))

    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    hub_cols = []
    for f in bm.faces:
        for loop in f.loops:
            idx = loop.vert.index
            if idx < 0:
                raise RuntimeError("Uninitialized bmesh vertex index (-1) during SplitTerrain vcol bake!")
            v_ue = ue_verts[idx]
            loop[uv_layer].uv = (v_ue.x / 400.0, v_ue.y / 400.0)
            c = vcols[idx]
            loop[col_layer] = c
            if 4600.0 <= v_ue.x <= 6400.0 and -3300.0 <= v_ue.y <= -1600.0:
                hub_cols.append(c)

    hub_avg = [round(sum(c[i] for c in hub_cols) / max(1, len(hub_cols)), 3) for i in range(4)]
    print(f"[SPLIT-TERRAIN-VCOL] hub_samples={len(hub_cols)} avg_RGBA={hub_avg}")
    if hub_avg[0] < 0.25 or hub_avg[2] > 0.55:
        raise RuntimeError(f"SplitTerrain hub vertex colors out of range (expected dry stony earth): {hub_avg}")

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("M_CAV_R8_RoadAndCampGround")
    mesh.materials.append(mat)
    mesh.update()

    avg_nz = sum(p.normal.z for p in mesh.polygons) / max(1, len(mesh.polygons))
    if avg_nz < 0.72:
        raise RuntimeError(f"Split terrain normals inverted: avg_nz={avg_nz:.3f}")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    bounds = {
        "min_cm": [round(min(v.x for v in ue_verts), 2), round(min(v.y for v in ue_verts), 2), round(min(v.z for v in ue_verts), 2)],
        "max_cm": [round(max(v.x for v in ue_verts), 2), round(max(v.y for v in ue_verts), 2), round(max(v.z for v in ue_verts), 2)],
        "verts": len(ue_verts), "tris": len(ue_tris), "avg_normal_z": round(avg_nz, 4),
    }
    print(f"[SPLIT-TERRAIN] Exported {fbx_path.name} | bounds={bounds['min_cm']}..{bounds['max_cm']} tris={bounds['tris']}")
    return ue_verts, ue_tris, bounds


# -----------------------------------------------------------------------------
# 3) Build 100% Enclosed Layered Quarry-Strata Shell & Ceiling Vault for Split Room + Tunnel
# -----------------------------------------------------------------------------
def build_split_cavern_shell(catalog):
    fab = catalog["fab_meshes"]

    def meta_of(role):
        return fab[role]["variants"][0]

    def cliff_inward(label, role, target_xyz, face_toward_xy, scale_xyz, pitch_deg=0.0, roll_deg=0.0,
                     z_mode="bottom", embed_cm=0.0, mat_tag="default", yaw_offset=0.0):
        inward_deg = math.degrees(math.atan2(face_toward_xy[1] - target_xyz[1], face_toward_xy[0] - target_xyz[0]))
        yaw = inward_deg - 90.0 + yaw_offset
        mm = meta_of(role)
        origin = R8.compute_centered_origin(target_xyz, yaw, scale_xyz, mm["min_cm"], mm["max_cm"], z_mode, embed_cm)
        return {
            "label": label, "key": role, "loc": [round(v, 2) for v in origin],
            "rot_pyr": [round(pitch_deg, 2), round(yaw, 2), round(roll_deg, 2)],
            "scale": [round(v, 3) for v in scale_xyz],
            "mat_tag": mat_tag, "solid": True, "cast_shadow": True, "affect_df": True,
        }

    cx, cy = SPLIT_CTR  # (5550, -2450)
    wall_cliffs = [
        # ---- Connecting Tunnel Walls (generous ~5m wide rocky drift from DeepArch -> Entry X=4360, Y=-2450) ----
        # Outer curve walls (SW side of connecting drift)
        cliff_inward("CAV_R9_Tun_SouthA", "cliff_nordic_huge_c",    (3020.0, -2360.0, -240.0), (3450.0, -1550.0), (0.86, 0.82, 1.35)),
        cliff_inward("CAV_R9_Tun_SouthB", "cliff_quarry_strata",    (3260.0, -2900.0, -240.0), (3820.0, -2120.0), (1.28, 1.18, 1.85)),
        cliff_inward("CAV_R9_Tun_SouthC", "cliff_nordic_huge_c",    (3960.0, -3220.0, -260.0), (4360.0, -2450.0), (0.86, 0.82, 1.32)),
        # Inner curve walls (NE side of connecting drift — snug against smooth entry apron, 0 chasm, 0 backface cull!)
        cliff_inward("CAV_R9_Tun_NorthA",     "cliff_quarry_strata", (4380.0, -1060.0, -260.0), (3550.0, -1720.0), (1.26, 1.18, 1.85)),
        cliff_inward("CAV_R9_Tun_NorthB",     "cliff_nordic_huge_c", (4475.0, -1605.0, -280.0), (4080.0, -2380.0), (0.80, 0.76, 1.34)),
        # Double-sided tunnel-facing mouth jambs (100% FRONT-FACING rock from connecting tunnel -> ZERO backface-cull see-through!)
        cliff_inward("CAV_R9_Tun_MouthRight", "cliff_quarry_strata", (4340.0, -1870.0, -280.0), (3760.0, -2340.0), (1.10, 1.04, 1.85)),
        cliff_inward("CAV_R9_Tun_MouthLeft",  "cliff_quarry_strata", (4260.0, -3090.0, -280.0), (3840.0, -2380.0), (1.10, 1.04, 1.85)),

        # ---- Main 24m x 22m Octagonal Split Room Walls (4 Quadrant Buttresses + 3 Branch Alcoves) ----
        # Entry West Wall (compact 8.8m quarry-strata jambs flanking 4.2m Entry Arch; tucked cleanly behind Tun_MouthRight -> 0 edge sliver!)
        cliff_inward("CAV_R9_Wall_EntryLeft",  "cliff_quarry_strata", (4380.0, -3010.0, -280.0), (cx, -2620.0), (1.10, 1.02, 1.85)),
        cliff_inward("CAV_R9_Wall_EntryRight", "cliff_quarry_strata", (4490.0, -1845.0, -280.0), (cx, -2280.0), (1.08, 1.00, 1.85)),

        # NW Corner Buttress (between Entry & Left Mine Portal)
        cliff_inward("CAV_R9_Wall_CornerNW",   "cliff_quarry_strata",    (4780.0, -3720.0, -260.0), (cx, cy), (1.36, 1.24, 1.95)),
        # NE Corner Buttress (between Left Mine Portal & Center River Portal)
        cliff_inward("CAV_R9_Wall_CornerNE",   "cliff_nordic_massive_b", (6520.0, -3660.0, -260.0), (cx, cy), (1.06, 0.98, 1.35)),
        # SE Corner Buttress (between Center River Portal & Right Crystal Portal)
        cliff_inward("CAV_R9_Wall_CornerSE",   "cliff_nordic_massive_b", (6520.0, -1240.0, -260.0), (cx, cy), (1.06, 0.98, 1.35)),
        # SW Corner Buttress (between Right Crystal Portal & Entry)
        cliff_inward("CAV_R9_Wall_CornerSW",   "cliff_quarry_strata",    (4780.0, -1180.0, -260.0), (cx, cy), (1.36, 1.24, 1.95)),
        # High-elevation backing cliffs behind NW & SW quarry-strata corners (pulled cleanly BACK & WEST clear of Mine Room 01 Entry Adit!)
        cliff_inward("CAV_R9_Wall_UpperNorthSeal","cliff_nordic_huge_c", (4620.0, -4320.0, -280.0), (cx, cy), (1.02, 0.94, 1.52)),
        cliff_inward("CAV_R9_Wall_UpperSouthSeal","cliff_nordic_huge_c", (4860.0,  -580.0, -280.0), (cx, cy), (1.02, 0.94, 1.52)),

        # ---- Branch A (Left, -Y): Mine Galleries Tight Rock Jambs + Snug Portal Cheek Piers & Deep 8m Alcove ----
        cliff_inward("CAV_R9_Mine_JambW",      "cliff_quarry_strata",    (5190.0, -3960.0, -260.0), (5550.0, -3960.0), (1.28, 1.12, 1.88)),
        cliff_inward("CAV_R9_Mine_JambE",      "cliff_quarry_strata",    (5910.0, -3960.0, -260.0), (5550.0, -3960.0), (1.28, 1.12, 1.88)),
        cliff_inward("CAV_R9_Mine_CheekW",     "cliff_quarry_strata",    (5240.0, -3640.0, -180.0), (5550.0, -3560.0), (0.68, 0.72, 1.48)),
        cliff_inward("CAV_R9_Mine_CheekE",     "cliff_quarry_strata",    (5860.0, -3640.0, -180.0), (5550.0, -3560.0), (0.68, 0.72, 1.48)),
        cliff_inward("CAV_R9_Mine_EndBack",    "cliff_nordic_huge_c",    (5550.0, -4720.0, -260.0), (5550.0, -3560.0), (0.98, 0.90, 1.35), mat_tag="ceil_dark"),

        # ---- Branch B (Center, +X): Subterranean River Jagged Karst Arch + Snug Portcullis Cheek Piers ----
        cliff_inward("CAV_R9_River_JambN",     "cliff_nordic_huge_c",    (7060.0, -3000.0, -280.0), (7060.0, -2450.0), (0.96, 0.92, 1.34)),
        cliff_inward("CAV_R9_River_JambS",     "cliff_nordic_huge_c",    (7060.0, -1900.0, -280.0), (7060.0, -2450.0), (0.96, 0.92, 1.34)),
        cliff_inward("CAV_R9_River_CheekN",    "cliff_quarry_strata",    (6720.0, -2740.0, -190.0), (6680.0, -2450.0), (0.66, 0.76, 1.50)),
        cliff_inward("CAV_R9_River_CheekS",    "cliff_quarry_strata",    (6720.0, -2160.0, -190.0), (6680.0, -2450.0), (0.66, 0.76, 1.50)),
        cliff_inward("CAV_R9_River_EndBack",   "cliff_nordic_huge_c",    (7920.0, -2450.0, -280.0), (6680.0, -2450.0), (0.98, 0.90, 1.35), mat_tag="ceil_dark"),
        # Natural jagged limestone arch brow over Center River Portal (roll=90: scale=(span_x, thick_z, span_y)!)
        {
            "label": "CAV_R9_River_ArchBrow", "key": "cliff_quarry_strata",
            "loc": [6660.0, -2450.0, 680.0], "rot_pyr": [4.0, 90.0, 90.0],
            "scale": [1.35, 1.05, 1.35], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        },

        # ---- Branch C (Right, +Y): Deep Crystal Fissure Tight Fractured Fault Walls + Snug Portcullis Cheek Piers ----
        cliff_inward("CAV_R9_Crys_JambW",      "cliff_quarry_strata",    (5215.0, -1120.0, -360.0), (5550.0, -1120.0), (1.36, 1.18, 2.08)),
        cliff_inward("CAV_R9_Crys_JambE",      "cliff_quarry_strata",    (5885.0, -1120.0, -360.0), (5550.0, -1120.0), (1.36, 1.18, 2.08)),
        cliff_inward("CAV_R9_Crys_CheekW",     "cliff_quarry_strata",    (5270.0, -1330.0, -260.0), (5550.0, -1330.0), (0.64, 0.72, 1.58)),
        cliff_inward("CAV_R9_Crys_CheekE",     "cliff_quarry_strata",    (5830.0, -1330.0, -260.0), (5550.0, -1330.0), (0.64, 0.72, 1.58)),
        cliff_inward("CAV_R9_Crys_EndBack",    "cliff_nordic_huge_c",    (5550.0,  -180.0, -360.0), (5550.0, -1340.0), (0.98, 0.90, 1.40), mat_tag="ceil_dark"),
        # Steep fractured quarry brow over Right Crystal Fissure (3.4m+ headroom!)
        {
            "label": "CAV_R9_Crys_ArchBrow", "key": "cliff_quarry_strata",
            "loc": [5550.0, -1320.0, 660.0], "rot_pyr": [-4.0, 0.0, 90.0],
            "scale": [1.35, 1.05, 1.35], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        },
        # Entry Arch Brow framing arrival into Split Room (high 3.8m+ rock brow clearance!)
        {
            "label": "CAV_R9_Entry_ArchBrow", "key": "cliff_quarry_strata",
            "loc": [4340.0, -2450.0, 690.0], "rot_pyr": [-3.0, 90.0, 90.0],
            "scale": [1.35, 1.05, 1.35], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        },
    ]

    # 23 Overlapping Downward-Facing 4K Layered Quarry-Strata Ceiling Slabs (roll=+90 deg -> 96% downward -Z!)
    # Note: at roll=+90 deg, scale=(span_x, vertical_thickness, span_y) -> keep scale_y=1.10..1.25 (~320cm slab thickness)!
    # + 5 Watertight 360-deg Karst Vault Bosses (boulder_mossy_wet, 0 open boundary edges!)
    ceiling_cliffs = [
        # Connecting Tunnel Layered Ceiling (Z_bottom ~ 440..540 cm -> dramatic 4.5m rock tunnel, smoothly bridges DeepArch!)
        {"label": "CAV_R9_Ceil_TunA",    "key": "cliff_quarry_strata", "loc": [3190.0, -1380.0,  760.0], "rot_pyr": [ 4.0, -42.0, 90.0], "scale": [2.6, 1.15, 2.9], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_TunJoinBoss","key":"boulder_mossy_wet", "loc": [3060.0, -1255.0,  625.0], "rot_pyr": [174.0, -34.0, 6.0], "scale": [3.8, 3.2, 2.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_TunB",    "key": "cliff_quarry_strata", "loc": [3720.0, -2060.0,  810.0], "rot_pyr": [-3.0, -48.0, 90.0], "scale": [2.4, 1.12, 2.8], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_TunC",    "key": "cliff_quarry_strata", "loc": [4160.0, -2520.0,  840.0], "rot_pyr": [ 3.0, -12.0, 90.0], "scale": [2.4, 1.12, 2.8], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_HubEntryW","key": "cliff_quarry_strata","loc": [4620.0, -3080.0, 1020.0], "rot_pyr": [ 4.0,  22.0, 90.0], "scale": [2.6, 1.18, 3.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # Main Split Room Layered Limestone Vault (Z_bottom ~ 760..920 cm -> dramatic 8-9.5m cathedral rock vault!)
        {"label": "CAV_R9_Ceil_HubNW",   "key": "cliff_quarry_strata", "loc": [4920.0, -3580.0, 1080.0], "rot_pyr": [ 5.0,  14.0, 92.0], "scale": [2.8, 1.20, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_HubSW",   "key": "cliff_quarry_strata", "loc": [4920.0, -2120.0, 1080.0], "rot_pyr": [-5.0, -14.0, 88.0], "scale": [2.8, 1.20, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_HubCtrA", "key": "cliff_quarry_strata", "loc": [5520.0, -2980.0, 1180.0], "rot_pyr": [ 2.0,  48.0, 90.0], "scale": [3.0, 1.25, 3.4], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_HubCtrB", "key": "cliff_quarry_strata", "loc": [5620.0, -2060.0, 1190.0], "rot_pyr": [-2.0, -44.0, 90.0], "scale": [3.0, 1.25, 3.4], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_HubNE",   "key": "cliff_quarry_strata", "loc": [6320.0, -3620.0, 1100.0], "rot_pyr": [ 5.0,  82.0, 92.0], "scale": [2.9, 1.20, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_HubSE",   "key": "cliff_quarry_strata", "loc": [6320.0, -2080.0, 1100.0], "rot_pyr": [-5.0, -82.0, 88.0], "scale": [2.9, 1.20, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # Branch Alcoves Vault Slabs (Left Mine, Center River, Right Crystal)
        {"label": "CAV_R9_Ceil_MineA",   "key": "cliff_quarry_strata", "loc": [5550.0, -4420.0,  940.0], "rot_pyr": [ 4.0,   6.0, 90.0], "scale": [2.6, 1.15, 3.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_RiverA",  "key": "cliff_quarry_strata", "loc": [7180.0, -2860.0,  980.0], "rot_pyr": [ 3.0,  88.0, 90.0], "scale": [2.8, 1.15, 3.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_RiverB",  "key": "cliff_quarry_strata", "loc": [7220.0, -2120.0,  980.0], "rot_pyr": [-3.0, -88.0, 90.0], "scale": [2.8, 1.15, 3.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_CrysA",   "key": "cliff_quarry_strata", "loc": [5550.0, -1180.0,  960.0], "rot_pyr": [-4.0,  -8.0, 90.0], "scale": [2.6, 1.15, 3.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # Extra high-margin perimeter seal slabs covering outer corners (zero sky leakage!)
        {"label": "CAV_R9_Ceil_OuterN",  "key": "cliff_quarry_strata", "loc": [4680.0, -4120.0, 1080.0], "rot_pyr": [ 5.0,  10.0, 90.0], "scale": [2.8, 1.18, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_OuterS",  "key": "cliff_quarry_strata", "loc": [4680.0, -1120.0, 1080.0], "rot_pyr": [-5.0, -10.0, 90.0], "scale": [2.8, 1.18, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_OuterNE", "key": "cliff_quarry_strata", "loc": [6520.0, -4080.0, 1080.0], "rot_pyr": [ 5.0, -12.0, 90.0], "scale": [2.8, 1.18, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_OuterSE", "key": "cliff_quarry_strata", "loc": [6520.0, -1080.0, 1080.0], "rot_pyr": [-5.0,  12.0, 90.0], "scale": [2.8, 1.18, 3.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        # 5 Watertight 360-deg Karst Vault Roof Bosses (boulder_mossy_wet, 0 open boundary edges!) for 3D organic relief
        {"label": "CAV_R9_Ceil_BossA",  "key": "boulder_mossy_wet",   "loc": [4980.0, -3080.0, 1010.0], "rot_pyr": [174.0,  22.0,  8.0], "scale": [5.2, 4.4, 2.4], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_BossB",  "key": "boulder_mossy_wet",   "loc": [4980.0, -1820.0, 1010.0], "rot_pyr": [176.0, 128.0, -8.0], "scale": [5.2, 4.4, 2.4], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_BossC",  "key": "boulder_mossy_wet",   "loc": [6120.0, -3060.0, 1020.0], "rot_pyr": [172.0, -56.0,  6.0], "scale": [5.4, 4.6, 2.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_BossD",  "key": "boulder_mossy_wet",   "loc": [6120.0, -1840.0, 1020.0], "rot_pyr": [175.0, 152.0, -6.0], "scale": [5.4, 4.6, 2.5], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
        {"label": "CAV_R9_Ceil_BossE",  "key": "boulder_mossy_wet",   "loc": [5560.0, -2450.0, 1090.0], "rot_pyr": [174.0,  74.0,  4.0], "scale": [5.8, 4.8, 2.2], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True},
    ]

    return wall_cliffs, ceiling_cliffs


def main():
    catalog = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))
    packed  = json.loads((R3_SRC / "packed-textures-manifest.json").read_text(encoding="utf-8"))
    probe   = json.loads((R8_PROD / "r8-reused-assets-probe.json").read_text(encoding="utf-8"))
    r2_kit  = json.loads(Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R2/ArchFBX/cavern-kit-manifest.json").read_text(encoding="utf-8"))
    mine_cart_meta = next(e for e in r2_kit if e["name"] == "SM_CAV_MineCart")

    # 1) Sculpt bespoke Split Room kits (NO lantern gibbet! MineRails after terrain_bvh; FissureChains after wall_bvh!)
    kit_metas = {}
    for k, fn in [
        ("r9_mine_portal",      lambda: sculpt_mine_timber_portal(R9_SRC / "SM_CAV_R9_MineTimberPortal.fbx")),
        ("r9_portcullis",       lambda: sculpt_portcullis_gate(R9_SRC / "SM_CAV_R9_PortcullisGate.fbx")),
        ("r9_mine_ore_cart",    lambda: sculpt_mine_ore_cart(R9_SRC / "SM_CAV_R9_MineOreCart.fbx")),
        ("r9_signpost",         lambda: sculpt_wayfinder_signpost(R9_SRC / "SM_CAV_R9_WayfinderSignpost.fbx")),
        ("r9_pickaxe",          lambda: sculpt_quarry_pickaxe(R9_SRC / "SM_CAV_R9_QuarryPickaxe.fbx")),
        ("r9_crystal_sapphire", lambda: sculpt_crystal_vein("SM_CAV_R9_CrystalVein_Sapphire", R9_SRC / "SM_CAV_R9_CrystalVein_Sapphire.fbx", "CrystalSapphire", 9901)),
        ("r9_crystal_amber",    lambda: sculpt_crystal_vein("SM_CAV_R9_CrystalVein_Amber",    R9_SRC / "SM_CAV_R9_CrystalVein_Amber.fbx",    "CrystalAmber",    9902)),
    ]:
        meta, _ = fn()
        kit_metas[k] = meta

    # 2) Build continuous Split Room + Connecting Tunnel uneven terrain mesh
    terrain_verts, terrain_tris, terrain_bounds = build_split_terrain_mesh(R9_SRC / "SM_CAV_R9_SplitTerrain.fbx")
    terrain_bvh = BVHTree.FromPolygons(terrain_verts, terrain_tris)

    # 2b) Sculpt Terrain-Conformed Curved Mine Rails (0.0 cm floating sleepers guaranteed!)
    mine_portal_y = PORTAL_MINE_XY[1] - 42.0
    h_mine, _ = R8.bvh_ray_down(terrain_bvh, PORTAL_MINE_XY[0], mine_portal_y, start_z=450.0)
    rails_world_origin = (PORTAL_MINE_XY[0] - 8.0, mine_portal_y - 45.0, round(h_mine.z, 2))
    kit_metas["r9_mine_rails"], _ = sculpt_mine_rails_curved(
        R9_SRC / "SM_CAV_R9_MineRailsCurved.fbx", world_origin_xyz=rails_world_origin, terrain_bvh=terrain_bvh
    )

    # 3) Load Unified Watertight OpenVDB Karst Cavern Shell (replaces all 57 single-sided open Quixel cliff/ceiling cards!)
    wall_cliffs, ceiling_cliffs = [], []
    vdb_verts, vdb_tris = VDB.load_vdb_chunks_ue(("SM_CAV_VDB_Room1_Camp", "SM_CAV_VDB_Room2_Split", "SM_CAV_VDB_Room3_Mine01"))

    ceil_verts, ceil_tris = list(vdb_verts), list(vdb_tris)
    wall_only_verts, wall_only_tris = list(vdb_verts), list(vdb_tris)
    full_verts, full_tris = list(terrain_verts), list(terrain_tris)
    off_vdb = len(full_verts)
    full_verts.extend(vdb_verts)
    full_tris.extend([(a + off_vdb, b + off_vdb, c + off_vdb) for a, b, c in vdb_tris])

    ceil_bvh = BVHTree.FromPolygons(ceil_verts, ceil_tris)
    wall_bvh = BVHTree.FromPolygons(wall_only_verts, wall_only_tris)
    full_bvh = BVHTree.FromPolygons(full_verts, full_tris)

    # Sculpt BVH wall-bolted Fissure Anchor Chains so both piton plates embed into real scanned rock walls!
    ch_origin = Vector((PORTAL_CRYSTAL_XY[0], PORTAL_CRYSTAL_XY[1] - 40.0, FLOOR_Z + 12.0))
    hw_ch, _, _, _ = wall_bvh.ray_cast(Vector((ch_origin.x, ch_origin.y, ch_origin.z + 280.0)), Vector((-1.0, 0.0, 0.0)), 800.0)
    he_ch, _, _, _ = wall_bvh.ray_cast(Vector((ch_origin.x, ch_origin.y, ch_origin.z + 280.0)), Vector(( 1.0, 0.0, 0.0)), 800.0)
    xw_loc = (hw_ch.x - ch_origin.x) if hw_ch else -210.0
    xe_loc = (he_ch.x - ch_origin.x) if he_ch else  210.0
    print(f"[SPLIT-CHAINS-BVH] Crystal fissure span local X={xw_loc:.1f}..{xe_loc:.1f} cm")
    kit_metas["r9_fissure_chains"], _ = sculpt_fissure_chains_and_bracket(
        R9_SRC / "SM_CAV_R9_FissureChains.fbx", x_west_local=xw_loc, x_east_local=xe_loc
    )

    # 3b) Strict Upward Rock Dome Seal Audit across Tunnel + Split Hub + all 3 Branches!
    dome_checked, dome_open = 0, []
    # Check 1) Tunnel centerline
    for px, py in CONNECT_TUNNEL_PTS[1:]:
        dome_checked += 1
        h, _ = R8.bvh_ray_up(full_bvh, px, py, start_z=120.0, max_dist=2000.0)
        if h is None:
            dome_open.append([round(px, 1), round(py, 1)])
    # Check 2) Split Hub interior grid (22m x 20m circle)
    for gx in range(4400, 6750, 200):
        for gy in range(-3550, -1300, 200):
            if math.hypot((gx - SPLIT_CTR[0]) / 1200.0, (gy - SPLIT_CTR[1]) / 1120.0) <= 1.0:
                dome_checked += 1
                h, _ = R8.bvh_ray_up(full_bvh, float(gx), float(gy), start_z=120.0, max_dist=2000.0)
                if h is None:
                    dome_open.append([gx, gy])
    # Check 3) Branch alcoves
    for px, py in [(5550, -3900), (5550, -4200), (7000, -2450), (7350, -2450), (5550, -1000), (5550, -700)]:
        dome_checked += 1
        h, _ = R8.bvh_ray_up(full_bvh, float(px), float(py), start_z=120.0, max_dist=2000.0)
        if h is None:
            dome_open.append([px, py])
    print(f"[SPLIT-DOME-SEAL] checked={dome_checked} open_sky_pts={len(dome_open)} sample={dome_open[:8]}")
    if dome_open:
        raise RuntimeError(f"Split room ceiling NOT fully sealed ({len(dome_open)} open pts): {dome_open[:10]}")

    # Helper to look up exact bounds for all asset types
    extra_bounds = {
        "r8_boulder_wet_a":   {"min_cm": [-59.78, -51.25, -12.49], "max_cm": [ 60.06,  52.38,  90.45]},
        "r8_boulder_wet_b":   {"min_cm": [-48.10, -40.93, -20.06], "max_cm": [ 48.18,  38.46,  86.53]},
        "r8_mossy_boulder":   {"min_cm": [-57.20, -96.73,  -6.36], "max_cm": [141.28, 101.65, 123.19]},
        "camp_shrub_hazel_b": {"min_cm": [-164.44, -178.93, -0.19], "max_cm": [181.55, 165.40, 369.52]},
        "camp_shrub_hazel_c": {"min_cm": [-135.19, -130.29, -0.08], "max_cm": [144.29, 130.23, 242.99]},
        "camp_shrub_hazel_d": {"min_cm": [ -52.33,  -28.16, -0.12], "max_cm": [ 43.77,  50.53, 102.63]},
        "r2_mine_cart":       {"min_cm": mine_cart_meta["bounds_min_cm"], "max_cm": mine_cart_meta["bounds_max_cm"]},
    }

    r8_plan = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    reused_map = r8_plan["reused_mesh_map"]
    r10_prod = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R10_MineRoom01")
    r10_probe = json.loads((r10_prod / "r10-reused-assets-probe.json").read_text(encoding="utf-8")) if (r10_prod / "r10-reused-assets-probe.json").exists() else {}
    r10_aaa_probe = json.loads((r10_prod / "r10-aaa-props-probe.json").read_text(encoding="utf-8")) if (r10_prod / "r10-aaa-props-probe.json").exists() else {}

    def get_meta(key):
        if key in kit_metas:
            return kit_metas[key]
        if key in r10_aaa_probe and r10_aaa_probe[key].get("ok"):
            p = r10_aaa_probe[key]
            return {"min_cm": p["min_cm"], "max_cm": p["max_cm"], "size_cm": p["size_cm"]}
        if key in r10_probe and r10_probe[key].get("ok"):
            p = r10_probe[key]
            return {"min_cm": p["min_cm"], "max_cm": p["max_cm"], "size_cm": p["size_cm"]}
        if key in extra_bounds:
            return extra_bounds[key]
        if key in reused_map:
            mb = probe["mesh_bounds"][reused_map[key]]
            return {"min_cm": mb["min"], "max_cm": mb["max"], "size_cm": mb["size"]}
        if key in catalog["fab_meshes"]:
            return catalog["fab_meshes"][key]["variants"][0]
        if key in catalog["local_meshes"]:
            return catalog["local_meshes"][key]
        raise KeyError(f"Unknown mesh key: {key}")

    def dist_to_walkways(x, y):
        best = 9999.0
        for pl in SPLIT_WALK_PATHS:
            d, _, _, _, _, _ = R8.query_polyline_signed(x, y, pl)
            best = min(best, d)
        return best

    hero_props = []
    solid_circles = []
    prop_obbs = []

    def add_prop(label, key, xy, yaw=0.0, scale=(1.0, 1.0, 1.0), pitch=0.0, roll=0.0,
                 embed_cm=3.0, mat_tag="default", solid=True, cast_shadow=True,
                 explicit_z=None, check_clip=False, tags=None, align_n=0.0, foot_frac=0.68, max_drop=24.0):
        mm = get_meta(key)
        if explicit_z is not None:
            origin = R8.compute_centered_origin((xy[0], xy[1], explicit_z), yaw, scale, mm["min_cm"], mm["max_cm"], "bottom", embed_cm)
            rot_pyr = (pitch, yaw, roll)
            g_info = {"explicit_z": round(explicit_z, 2)}
        else:
            res = R8.solve_5pt_grounded(terrain_bvh, xy, yaw, scale, mm["min_cm"], mm["max_cm"],
                                        embed_cm=embed_cm, foot_frac=foot_frac, max_drop_cm=max_drop, min_nz=0.65,
                                        align_normal_factor=align_n, start_z=450.0)
            if res is None:
                hit, _ = R8.bvh_ray_down(terrain_bvh, xy[0], xy[1], start_z=450.0)
                if hit is None:
                    raise RuntimeError(f"Grounding failed for {label} at {xy}")
                origin = R8.compute_centered_origin((xy[0], xy[1], hit.z), yaw, scale, mm["min_cm"], mm["max_cm"], "bottom", embed_cm)
                rot_pyr = (pitch, yaw, roll)
                g_info = {"fallback_hit_z": round(hit.z, 2)}
            else:
                origin, rot_pyr, g_info = res
                if pitch != 0.0 or roll != 0.0:
                    rot_pyr = (pitch, yaw, roll)

        rec = {
            "label": label, "key": key,
            "loc": [round(v, 2) for v in origin],
            "rot_pyr": [round(v, 2) for v in rot_pyr],
            "scale": [round(v, 3) for v in scale],
            "mat_tag": mat_tag, "solid": solid, "cast_shadow": cast_shadow, "affect_df": solid,
            "grounding": g_info,
        }
        if tags:
            rec["tags"] = list(tags)
        hero_props.append(rec)

        w_cm = (mm["max_cm"][0] - mm["min_cm"][0]) * scale[0]
        d_cm = (mm["max_cm"][1] - mm["min_cm"][1]) * scale[1]
        if solid:
            solid_circles.append((xy[0], xy[1], 0.45 * max(w_cm, d_cm), label))
        if check_clip:
            poly, z0, z1 = R8.world_obb_of(rec["loc"], rec["rot_pyr"], rec["scale"], mm["min_cm"], mm["max_cm"])
            prop_obbs.append((label, poly, z0, z1))
        return rec

    # -------------------------------------------------------------------------
    # 4) Place Hero Split-Room Structures, Portcullis Gates, Mine Rails, Stepping Stones & Wayfinder Cairn!
    # -------------------------------------------------------------------------
    # 4a) Natural RoadUpgrade-R48 Entry Ramp (4220..4680, Z=72->42, ~4.5 deg smooth wide gravel/bedrock slope —
    #     NO narrow protruding EntrySteps bar cutting across tunnel mouth!)
    mm_sr = get_meta("stairs_ruin_steps")

    # 4b) Left Branch (Mine Galleries, Y=-3560): Heavy Oak Timber Portal + Raised Iron Portcullis + Terrain-Conformed Curved Rails + Sculpted Ore Cart!
    hero_props.append({
        "label": "CAV_R9_Mine_TimberPortal", "key": "r9_mine_portal",
        "loc": [PORTAL_MINE_XY[0], mine_portal_y, round(h_mine.z, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        "tags": ["SplitBranch.MineGalleries"],
    })
    hero_props.append({
        "label": "CAV_R9_Mine_Portcullis", "key": "r9_portcullis",
        "loc": [PORTAL_MINE_XY[0], mine_portal_y - 42.0, round(h_mine.z + 232.0, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        "tags": ["DungeonRoomGate.Slot", "SplitBranch.MineGalleries"],
    })
    # Continuous Curved Forged-Iron Mine Rails conformed directly to terrain_bvh (0 floating sleepers!)
    hero_props.append({
        "label": "CAV_R9_Mine_CurvedRails", "key": "r9_mine_rails",
        "loc": list(rails_world_origin), "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
    })
    # Sculpted Medieval Timber & Forged-Iron Ore Cart parked solidly on mud beside curved rails!
    add_prop("CAV_R9_Mine_OreCart", "r9_mine_ore_cart", (5175.0, -3230.0), yaw=68.0, scale=(1.0, 1.0, 1.0),
             embed_cm=3.6, mat_tag="mine_prop_harmonize", solid=True, check_clip=True, align_n=0.45)
    # Tightly grouped cavern-harmonized Quixel supply vignettes flanking Mine Portal (0 bright orange barrels, 0 solo props!)
    add_prop("CAV_R9_Mine_CrateA",  "camp_q_crate_a",    (5272.0, -3348.0), yaw=18.0,  scale=(1.0, 1.0, 1.0),
             embed_cm=3.0, mat_tag="cav_quixel", solid=True, check_clip=True)
    add_prop("CAV_R9_Mine_Bucket",  "qry_bucket",        (5258.0, -3294.0), yaw=15.0,  scale=(0.86, 0.86, 0.86),
             embed_cm=2.2, mat_tag="cav_quixel", solid=True, check_clip=True)
    # Right portal cluster: Quixel Crate B + darkened Quixel Barrel + physically leaning Quixel Burlap Sack tightly nested!
    r9_cb_xy = (5822.0, -3312.0)
    r9_br_xy = (5892.0, -3272.0)
    add_prop("CAV_R9_Mine_CrateB",  "camp_q_crate_b",    r9_cb_xy, yaw=-24.0, scale=(0.98, 0.98, 0.98),
             embed_cm=3.0, mat_tag="cav_quixel", solid=True, check_clip=True)
    add_prop("CAV_R9_Mine_Barrel",  "camp_q_barrel",     r9_br_xy, yaw=42.0,  scale=(0.96, 0.96, 0.96),
             embed_cm=3.6, mat_tag="cav_quixel", solid=True, check_clip=True)
    r9_sk_xy = (5838.0, -3252.0)
    r9_dx, r9_dy = r9_br_xy[0] - r9_sk_xy[0], r9_br_xy[1] - r9_sk_xy[1]
    r9_ll = max(1e-4, math.hypot(r9_dx, r9_dy))
    r9_sk_yaw = round(math.degrees(math.atan2(-r9_dx / r9_ll, r9_dy / r9_ll)), 2)
    add_prop("CAV_R9_Mine_Sack",    "qx_sack_burlap",    r9_sk_xy, yaw=r9_sk_yaw, pitch=0.0, roll=12.0, scale=(0.96, 0.96, 0.96),
             embed_cm=3.8, mat_tag="cav_quixel", solid=True)

    # 4c) Center Branch (Subterranean River, X=6680): Raised Iron Portcullis + 6 Photorealistic Quixel Mossy Stepping Stones!
    hero_props.append({
        "label": "CAV_R9_River_Portcullis", "key": "r9_portcullis",
        "loc": [PORTAL_RIVER_XY[0] + 15.0, PORTAL_RIVER_XY[1], round(FLOOR_Z + 224.0, 2)], "rot_pyr": [0.0, 90.0, 0.0],
        "scale": [1.06, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        "tags": ["DungeonRoomGate.Slot", "SplitBranch.SubterraneanRiver"],
    })
    stepping_pts = [
        (5855.0, -2515.0,  18.0, "r8_mossy_boulder",  106.0,  94.0, 28.0),
        (6010.0, -2455.0, -34.0, "boulder_mossy_wet", 104.0,  96.0, 27.5),
        (6170.0, -2515.0,  46.0, "r8_mossy_boulder",  110.0,  98.0, 28.5),
        (6330.0, -2448.0, -22.0, "boulder_mossy_wet", 106.0,  94.0, 27.5),
        (6490.0, -2505.0,  32.0, "r8_mossy_boulder",  102.0,  92.0, 28.0),
        (6640.0, -2452.0, -16.0, "boulder_mossy_wet", 108.0,  96.0, 28.5),
    ]
    for si, (sx, sy, syaw, sbkey, tgt_w, tgt_d, top_z) in enumerate(stepping_pts):
        mm_st = get_meta(sbkey)
        bed_hit, _ = R8.bvh_ray_down(terrain_bvh, sx, sy, start_z=450.0)
        bed_z = bed_hit.z if bed_hit else -14.0
        req_h = max(48.0, (top_z - bed_z) + 12.0)  # Bottom guaranteed >= 12 cm below riverbed!
        sc_x = tgt_w / max(1.0, mm_st["max_cm"][0] - mm_st["min_cm"][0])
        sc_y = tgt_d / max(1.0, mm_st["max_cm"][1] - mm_st["min_cm"][1])
        sc_z = req_h / max(1.0, mm_st["max_cm"][2] - mm_st["min_cm"][2])
        origin = R8.compute_centered_origin((sx, sy, top_z), syaw, (sc_x, sc_y, sc_z), mm_st["min_cm"], mm_st["max_cm"], z_mode="top", embed_cm=0.0)
        hero_props.append({
            "label": f"CAV_R9_River_StepStone_{si:02d}", "key": sbkey,
            "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(syaw, 2), 0.0],
            "scale": [round(sc_x, 3), round(sc_y, 3), round(sc_z, 3)],
            "mat_tag": "split_boulder", "solid": True, "cast_shadow": True, "affect_df": True,
        })

    # 4d) Right Branch (Deep Crystal Fissure, Y=-1340): Raised Portcullis + BVH Wall-Bolted Chains + Quixel Quarry Stairs + BVH-Embedded Crystal Veins!
    hero_props.append({
        "label": "CAV_R9_Crys_Portcullis", "key": "r9_portcullis",
        "loc": [PORTAL_CRYSTAL_XY[0], PORTAL_CRYSTAL_XY[1] + 20.0, round(FLOOR_Z + 210.0, 2)], "rot_pyr": [0.0, 180.0, 0.0],
        "scale": [1.04, 1.0, 1.0], "mat_tag": "default", "solid": True, "cast_shadow": True, "affect_df": True,
        "tags": ["DungeonRoomGate.Slot", "SplitBranch.CrystalFissure"],
    })
    hero_props.append({
        "label": "CAV_R9_Crys_AnchorChains", "key": "r9_fissure_chains",
        "loc": [PORTAL_CRYSTAL_XY[0], PORTAL_CRYSTAL_XY[1] - 40.0, round(FLOOR_Z + 12.0, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
    })
    # 3 consecutive flights of photorealistic Quixel stairs_ruin_steps seated flush into descending ramp (0 proud slab lip!)
    c_bot, c_top = Vector((5550.0, -1060.0, FISSURE_LOW_Z)), Vector((5550.0, -1660.0, FLOOR_Z))
    c_dir = c_top - c_bot
    c_len = math.hypot(c_dir.x, c_dir.y)
    c_act_yaw = math.degrees(math.atan2(c_dir.y, c_dir.x)) + 90.0
    c_perp = Vector((-c_dir.y / c_len, c_dir.x / c_len, 0.0))
    for fi in range(3):
        frac = (fi + 0.5) / 3.0
        pt = c_bot.lerp(c_top, frac)
        z_drop = -6.5 if fi == 2 else -3.5  # Top flight (fi=2 near c_top) sits 100% flush with hub floor!
        for side_idx, lat in enumerate((-68.0, 68.0)):
            px, py = pt.x + c_perp.x * lat, pt.y + c_perp.y * lat
            sh, _ = R8.bvh_ray_down(terrain_bvh, px, py, start_z=450.0)
            sc = (1.22, 1.48, 0.68)
            origin = R8.compute_centered_origin((px, py, sh.z + z_drop), c_act_yaw, sc, mm_sr["min_cm"], mm_sr["max_cm"], z_mode="center", embed_cm=0.0)
            hero_props.append({
                "label": f"CAV_R9_Crys_DescStep_F{fi}_{'L' if side_idx == 0 else 'R'}", "key": "stairs_ruin_steps",
                "loc": [round(v, 2) for v in origin], "rot_pyr": [0.0, round(c_act_yaw, 2), 0.0],
                "scale": list(sc), "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
            })

    # BVH-Anchored Dark Geological Mineral Crystal Veins embedded -16 cm DEEP INSIDE real scanned limestone cliff cracks (ZERO floating!)
    crystal_ray_specs = [
        # (label, key, y, z, ray_dx, tilt_up, scale)
        ("CAV_R9_Crys_SapphireA", "r9_crystal_sapphire", -1510.0, 128.0, -1.0, 0.28, (0.95, 0.95, 1.05)),
        ("CAV_R9_Crys_SapphireB", "r9_crystal_sapphire", -1440.0, 142.0,  1.0, 0.24, (1.02, 1.00, 1.12)),
        ("CAV_R9_Crys_SapphireC", "r9_crystal_sapphire", -1180.0,  58.0, -1.0, 0.30, (0.92, 0.90, 1.02)),
        ("CAV_R9_Crys_SapphireD", "r9_crystal_sapphire", -1090.0,  72.0,  1.0, 0.26, (0.98, 0.96, 1.08)),
        ("CAV_R9_Crys_SapphireE", "r9_crystal_sapphire",  -940.0,  32.0, -1.0, 0.24, (0.86, 0.86, 0.96)),
        ("CAV_R9_Crys_AmberA",    "r9_crystal_amber",    -1595.0, 178.0, -1.0, 0.22, (0.84, 0.84, 0.94)),
        ("CAV_R9_Crys_AmberB",    "r9_crystal_amber",    -1290.0, 108.0,  1.0, 0.26, (0.88, 0.86, 0.98)),
        ("CAV_R9_Crys_AmberC",    "r9_crystal_amber",     -990.0,  46.0,  1.0, 0.28, (0.82, 0.82, 0.92)),
    ]
    for clbl, ckey, cy_r, cz_r, rdx, tilt_up, csc in crystal_ray_specs:
        r_start = Vector((5550.0, cy_r, cz_r))
        r_dir = Vector((rdx, 0.0, 0.0))
        chit, cnrm, _, cdist = wall_bvh.ray_cast(r_start, r_dir, 900.0)
        if chit is None:
            raise RuntimeError(f"Crystal wall raycast missed for {clbl} at ({5550.0}, {cy_r}, {cz_r}) dir={rdx}")
        # Ensure normal faces inward toward fissure centerline (opposite to ray_dir)
        inward_n = cnrm.normalized()
        if inward_n.dot(r_dir) > 0.0:
            inward_n = -inward_n
        # Blend slight upward geological angle while anchoring root -16 cm INSIDE solid rock!
        grow_dir = (inward_n * 0.86 + Vector((-rdx * 0.25, 0.0, tilt_up))).normalized()
        embed_loc = chit - inward_n * 16.0
        crot = ue_pyr_for_local_z(grow_dir)
        print(f"[SPLIT-CRYSTAL-BVH] {clbl}: wall_hit=({chit.x:.1f},{chit.y:.1f},{chit.z:.1f}) dist={cdist:.1f} -> embed={tuple(round(v,1) for v in embed_loc)} rot={crot}")
        hero_props.append({
            "label": clbl, "key": ckey,
            "loc": [round(embed_loc.x, 2), round(embed_loc.y, 2), round(embed_loc.z, 2)],
            "rot_pyr": list(crot), "scale": list(csc),
            "mat_tag": "default", "solid": False, "cast_shadow": True, "affect_df": False,
        })

    # 4e) Central Wayfinder Landmark (Cool Mineral-Slate Boulder Plinth matching VDB walls — ZERO lime-yellow pop!)
    cairn_rock = add_prop(
        "CAV_R9_Center_WayfinderPlinth", "r8_mossy_boulder", CAIRN_XY, yaw=24.0, scale=(0.94, 0.90, 0.88),
        embed_cm=48.0, foot_frac=0.85, max_drop=14.0, mat_tag="split_boulder", solid=True, check_clip=True,
    )
    mm_mb = get_meta("r8_mossy_boulder")
    cairn_top_z = cairn_rock["loc"][2] + mm_mb["max_cm"][2] * cairn_rock["scale"][2] - 12.0
    # 3-Way Signpost driven straight into center of slate boulder plinth
    hero_props.append({
        "label": "CAV_R9_Center_Signpost", "key": "r9_signpost",
        "loc": [CAIRN_XY[0] + 6.0, CAIRN_XY[1] - 4.0, round(cairn_top_z - 10.0, 2)], "rot_pyr": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0], "mat_tag": "mine_prop_harmonize", "solid": True, "cast_shadow": True, "affect_df": True,
    })
    # Approved Quixel coiled rope & cavern-harmonized Quixel crate seated snugly inside flat plinth top
    add_prop("CAV_R9_Center_Crate", "camp_q_crate_b", (CAIRN_XY[0] + 20.0, CAIRN_XY[1] + 40.0), yaw=-16.0,
             scale=(0.74, 0.74, 0.74), embed_cm=8.0, explicit_z=cairn_top_z - 4.0, mat_tag="cav_quixel", solid=True)
    add_prop("CAV_R9_Center_Rope",  "qry_rope",       (CAIRN_XY[0] - 32.0, CAIRN_XY[1] - 10.0), yaw=28.0,
             scale=(1.02, 1.02, 1.02), embed_cm=4.5, explicit_z=cairn_top_z - 4.0, mat_tag="cav_quixel", solid=False)
    # Sculpted miner's pickaxe buried -5 cm into gravel, leaning snugly against front-right rock shoulder (0 floating!)
    h_pk, _ = R8.bvh_ray_down(terrain_bvh, CAIRN_XY[0] - 36.0, CAIRN_XY[1] + 50.0, start_z=450.0)
    hero_props.append({
        "label": "CAV_R9_Center_Pickaxe", "key": "r9_pickaxe",
        "loc": [CAIRN_XY[0] - 36.0, CAIRN_XY[1] + 50.0, round(h_pk.z - 5.0, 2)], "rot_pyr": [-28.0, 134.0, 14.0],
        "scale": [1.02, 1.02, 1.02], "mat_tag": "mine_prop_harmonize", "solid": False, "cast_shadow": True, "affect_df": False,
    })

    # -------------------------------------------------------------------------
    # 5) ZERO-FIXTURE SUBTERRANEAN GEOLOGY LIGHTING — ZERO LANTERNS, ZERO LAMPS, ZERO TORCHES!
    #    Only subtle natural mineral crystal sheen deep inside the Right Crystal Fissure cleft!
    # -------------------------------------------------------------------------
    fire_sites = [
        # Restrained deep sapphire-mineral sheen emerging from real embedded crystal veins (subtle geology, ZERO neon!)
        {
            "name": "Split_CrystalMineralSheen", "kind": "shrine_accent_light",
            "light_loc": [5550.0, -1240.0, 72.0],
            "intensity": 2.95, "falloff_exp": 5.8, "radius": 1020.0,
            "source_radius": 44.0, "soft_source_radius": 72.0, "inv_exp": 0.78, "spec_scale": 0.20,
            "max_draw": 4400.0, "fade_range": 850.0, "rgb": [116, 158, 220], "ies": False,
        },
    ]

    # Pairwise OBB check across checked props
    overlaps = []
    for i in range(len(prop_obbs)):
        l1, p1, z1a, z1b = prop_obbs[i]
        for j in range(i + 1, len(prop_obbs)):
            l2, p2, z2a, z2b = prop_obbs[j]
            pen = R8.obb_overlap_cm(p1, z1a, z1b, p2, z2a, z2b, pad_cm=2.0)
            if pen > 0.0:
                overlaps.append(f"{l1} <-> {l2} pen={pen:.1f}cm")
    if overlaps:
        raise RuntimeError("Split Room Prop OBB overlaps:\n  " + "\n  ".join(overlaps))
    print(f"[SPLIT-PROP-CLIP] Checked {len(prop_obbs)} hero props -> 0 overlaps!")

    # -------------------------------------------------------------------------
    # 6) Curated Solid Exact-Collision Deep-Buried Mossy Boulders, 3D Moss Cushions & Low Shrubs (HISM)
    #    STRICT 17-POINT FLAT-GROUND + 44% EQUATOR DEEP-EMBED RULE -> 0 FLOATING/UNDERCUT STONES!
    # -------------------------------------------------------------------------
    rng = random.Random(20261139)
    hism_instances = []
    # Broad natural mossy dome boulders ONLY (eliminates narrow black pointed cone tips when deeply buried!)
    boulder_keys = ["boulder_mossy_wet", "r8_mossy_boulder"]

    def overlaps_any_prop(px, py, rad, pad=28.0):
        for sx, sy, srad, _ in solid_circles:
            if math.hypot(px - sx, py - sy) < (srad + rad + pad):
                return True
        if math.hypot(px - CAIRN_XY[0], py - CAIRN_XY[1]) < (rad + 145.0):
            return True
        return False

    def solve_deep_flat_boulder(px, py, yaw, sc, mm):
        """Samples center + 16 perimeter points at 92% of scaled boulder footprint.
        Rejects ANY cliff drop-off (>14 cm) or stream-edge overhang, and buries 44% of scaled height
        below min_17pt_z so the boulder's widest equator slices cleanly into solid flat earth (0 floating!)."""
        rx = 0.5 * (mm["max_cm"][0] - mm["min_cm"][0]) * sc[0] * 0.92
        ry = 0.5 * (mm["max_cm"][1] - mm["min_cm"][1]) * sc[1] * 0.92
        zs, nrms = [], []
        pts = [(0.0, 0.0)] + [(rx * math.cos(2.0 * math.pi * k / 16.0), ry * math.sin(2.0 * math.pi * k / 16.0)) for k in range(16)]
        for ox, oy in pts:
            wx, wy = R8.local_to_world_2d((px, py), yaw, ox, oy)
            h, n = R8.bvh_ray_down(terrain_bvh, wx, wy, start_z=450.0)
            if h is None or h.z < WATER_Z + 10.0:
                return None
            zs.append(h.z)
            nrms.append(n)
        z_min, z_max = min(zs), max(zs)
        if (z_max - z_min) > 14.0:
            return None
        avg_n = sum(nrms, Vector((0.0, 0.0, 0.0)))
        if avg_n.length < 1e-4:
            return None
        avg_n.normalize()
        if avg_n.z < 0.78:
            return None
        scaled_h = (mm["max_cm"][2] - mm["min_cm"][2]) * sc[2]
        # Deep equator bury (44% of scaled height, min 42 cm!) -> ZERO curved lower belly hover!
        deep_embed = max(42.0, 0.44 * scaled_h)
        origin = R8.compute_centered_origin((px, py, z_min), yaw, sc, mm["min_cm"], mm["max_cm"], "bottom", deep_embed)
        cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        nx_loc = avg_n.x * cy + avg_n.y * sy
        ny_loc = -avg_n.x * sy + avg_n.y * cy
        pitch_deg = clamp(-math.degrees(math.atan2(nx_loc, avg_n.z)) * 0.30, -8.0, 8.0)
        roll_deg  = clamp( math.degrees(math.atan2(ny_loc, avg_n.z)) * 0.30, -8.0, 8.0)
        return origin, (pitch_deg, yaw, roll_deg)

    # All boulder anchors strictly on FLAT interior hub earth (well clear of outer cliff drop-offs & stream trench!)
    # Richer organic cluster density breaks up bare foreground gravel, stream banks & Right Fissure cheek corners!
    boulder_anchors = [
        # Foreground entry flank mossy boulders (framing arrival into hub on flat earth!)
        (4690.0, -2840.0, 1.05, 1), (4700.0, -2030.0, 1.08, 1),
        (4890.0, -2960.0, 0.78, 1), (4910.0, -1950.0, 0.80, 1),
        # NW & NE interior perimeter boulders flanking Left Mine & Center River (100% flat hub floor!)
        (4980.0, -3150.0, 1.02, 1), (6090.0, -3120.0, 1.10, 1),
        (6340.0, -2910.0, 1.12, 1), (6340.0, -2010.0, 1.14, 1),
        # SE & SW interior perimeter boulders flanking Right Crystal Fissure
        (6060.0, -1760.0, 1.08, 1), (5020.0, -1720.0, 1.04, 1),
        # Gently-set flat river-shoulder mossy boulders (breaking up stream tail bank cleanly back from trench!)
        (5930.0, -2950.0, 0.96, 1), (6120.0, -2080.0, 0.94, 1),
        (5635.0, -2985.0, 0.72, 1), (5860.0, -2100.0, 0.68, 0),
        # Flanking stones neatly framing Right Crystal Fissure stair shoulders & cheek bases (hides straight cheek/stair edges!)
        (5365.0, -1690.0, 0.72, 0), (5745.0, -1755.0, 0.74, 0),
        (5225.0, -1690.0, 0.82, 0), (5845.0, -1655.0, 0.78, 0),
    ]
    boulder_count = 0
    for cidx, (bx, by, sc_u, n_comp) in enumerate(boulder_anchors):
        offsets = [(0.0, 0.0, 1.0)]
        for _ in range(n_comp):
            a = rng.uniform(0.0, 2.0 * math.pi)
            r = rng.uniform(95.0, 150.0)
            offsets.append((r * math.cos(a), r * math.sin(a), rng.uniform(0.55, 0.76)))
        for sidx, (ox, oy, mul) in enumerate(offsets):
            px, py = bx + ox, by + oy
            bk = boulder_keys[(cidx + sidx) % len(boulder_keys)]
            mm = get_meta(bk)
            su = sc_u * mul
            sc = (su * rng.uniform(0.90, 1.10), su * rng.uniform(0.90, 1.10), su * rng.uniform(0.88, 1.08))
            brad = 0.45 * max((mm["max_cm"][0] - mm["min_cm"][0]) * sc[0], (mm["max_cm"][1] - mm["min_cm"][1]) * sc[1])
            if dist_to_walkways(px, py) < max(155.0, brad + 52.0) or overlaps_any_prop(px, py, brad, pad=22.0):
                continue
            yaw = rng.uniform(0.0, 360.0)
            res = solve_deep_flat_boulder(px, py, yaw, sc, mm)
            if not res:
                continue
            origin, rot_pyr = res
            mtag = "split_boulder"
            hism_instances.append({
                "key": bk, "mat_tag": mtag, "solid": True, "cast_shadow": True,
                "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr], "scale": [round(v, 3) for v in sc],
            })
            solid_circles.append((px, py, brad * 0.88, f"SplitBoulder_{cidx}_{sidx}"))
            boulder_count += 1

    # 6b) Rich Subterranean 3D Moss Cushions (strictly flat damp earth, buried -15 cm -> 0 floating edges!)
    mm_moss = get_meta("moss_icelandic_cluster")
    moss_pockets = [
        (5940.0, -2980.0, 35.0, 165.0, 14), (6240.0, -2060.0, 35.0, 165.0, 14),
        (4760.0, -2840.0, 35.0, 155.0, 12), (4760.0, -2040.0, 35.0, 155.0, 12),
        (6300.0, -2860.0, 35.0, 155.0, 10), (5980.0, -1780.0, 35.0, 155.0, 10),
        (5100.0, -1740.0, 35.0, 155.0, 10), (5120.0, -2880.0, 35.0, 155.0, 10),
        (5580.0, -2960.0, 35.0, 140.0,  8), (5780.0, -2100.0, 35.0, 140.0,  8),
        (4920.0, -2640.0, 35.0, 130.0,  6), (4920.0, -2220.0, 35.0, 130.0,  6),
    ]
    moss_count = 0
    for cx0, cy0, r0, r1, cnt in moss_pockets:
        for _ in range(cnt):
            a = rng.uniform(0.0, 2.0 * math.pi)
            r = rng.uniform(r0, r1)
            mx, my = cx0 + r * math.cos(a), cy0 + r * math.sin(a)
            sc_xy = rng.uniform(0.32, 0.50)
            sc = (sc_xy, sc_xy * rng.uniform(0.86, 1.14), rng.uniform(0.46, 0.72))
            mrad = 0.45 * max((mm_moss["max_cm"][0] - mm_moss["min_cm"][0]) * sc[0], (mm_moss["max_cm"][1] - mm_moss["min_cm"][1]) * sc[1])
            if dist_to_walkways(mx, my) < 115.0 or overlaps_any_prop(mx, my, mrad, pad=22.0):
                continue
            yaw = rng.uniform(0.0, 360.0)
            res = R8.solve_5pt_grounded(terrain_bvh, (mx, my), yaw, sc, mm_moss["min_cm"], mm_moss["max_cm"],
                                        embed_cm=15.0, foot_frac=0.84, max_drop_cm=8.5, min_nz=0.86, align_normal_factor=0.85, start_z=450.0)
            if not res or res[2]["z_min"] < WATER_Z + 12.0:
                continue
            origin, rot_pyr, _ = res
            # Verify full perimeter ring against jagged 12cm displaced terrain -> 0.0 cm floating edges!
            mmat = R8.ue_transform_matrix(origin, rot_pyr, sc)
            mx0, mx1 = mm_moss["min_cm"][0], mm_moss["max_cm"][0]
            my0, my1 = mm_moss["min_cm"][1], mm_moss["max_cm"][1]
            mz0 = mm_moss["min_cm"][2]
            m_float = False
            for fx in (0.1, 0.5, 0.9):
                for fy in (0.1, 0.5, 0.9):
                    wp = mmat @ Vector((lerp(mx0, mx1, fx), lerp(my0, my1, fy), mz0 + 2.0))
                    th, _ = R8.bvh_ray_down(terrain_bvh, wp.x, wp.y, start_z=450.0)
                    if th is None or (wp.z - th.z) > 2.2:
                        m_float = True
                        break
                if m_float:
                    break
            if m_float:
                continue
            hism_instances.append({
                "key": "moss_icelandic_cluster", "mat_tag": "default", "solid": False, "cast_shadow": False,
                "loc": [round(v, 2) for v in origin], "rot_pyr": [round(v, 2) for v in rot_pyr], "scale": [round(v, 3) for v in sc],
            })
            moss_count += 1

    # 6c) Deep Enclosed Subterranean Cavern: 0 trees, 0 ferns, 0 vines, 0 autumn hazel alpha-card shrubs!
    #     Only authentic damp limestone moss cushions + wet mossy boulders thrive in 100%-enclosed darkness.
    shrub_count = 0

    # -------------------------------------------------------------------------
    # 7) Full FPS Capsule Walkability Audit (Scene 1 Back Passage -> Connecting Tunnel
    #    -> Split Room Center -> Left Mine / Center River / Right Crystal Branch Portals!)
    # -------------------------------------------------------------------------
    def sample_seg(a, b, step=35.0):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(d / step)))
        return [(lerp(a[0], b[0], i / n), lerp(a[1], b[1], i / n)) for i in range(n + 1)]

    route_pts = []
    for pl in SPLIT_WALK_PATHS:
        for i in range(len(pl) - 1):
            route_pts.extend(sample_seg(pl[i], pl[i + 1], 35.0))

    floor_holes, max_slope_deg, min_headroom_cm, total_len = 0, 0.0, 9999.0, 0.0
    max_slope_at, min_hr_at = None, None
    prev_z, prev_xy = None, None
    wall_blocks = []
    for px, py in route_pts:
        h, _ = R8.bvh_ray_down(terrain_bvh, px, py, start_z=500.0)
        if h is None:
            floor_holes += 1
            prev_z = None
            continue
        uh, _ = R8.bvh_ray_up(full_bvh, px, py, start_z=h.z + 40.0, max_dist=2500.0)
        if uh is not None and (uh.z - h.z) < min_headroom_cm:
            min_headroom_cm = uh.z - h.z
            min_hr_at = [round(px, 1), round(py, 1), round(h.z, 1), round(uh.z, 1)]
        if prev_z is not None and prev_xy is not None:
            ds = math.hypot(px - prev_xy[0], py - prev_xy[1])
            if 5.0 < ds < 60.0:
                total_len += ds
                sl = math.degrees(math.atan2(abs(h.z - prev_z), ds))
                if sl > max_slope_deg:
                    max_slope_deg = sl
                    max_slope_at = [round(px, 1), round(py, 1), round(prev_z, 1), round(h.z, 1)]
                # Check if any rock cliff wall physically cuts across the walkway at player chest height (Z+110 cm)!
                dvec = Vector((px - prev_xy[0], py - prev_xy[1], 0.0)).normalized()
                wh, _, _, wdist = full_bvh.ray_cast(Vector((prev_xy[0], prev_xy[1], h.z + 115.0)), dvec, ds)
                if wh is not None and wdist < ds - 2.0:
                    wall_blocks.append({"actor": "vdb_cavern_or_terrain", "at": [round(px, 1), round(py, 1)], "hit": [round(wh.x, 1), round(wh.y, 1), round(wh.z, 1)]})
        prev_z, prev_xy = h.z, (px, py)

    # 7b) JOINT Scene 1 + Connecting Tunnel + Split Room BVH Clearance Audit!
    #     Loads Scene 1 SM_CAV_R8_CampTerrain.fbx + Scene 1 DeepArch cliffs to PROVE ZERO rim/cliff obstruction!
    joint_terr_verts, joint_terr_tris = list(terrain_verts), list(terrain_tris)
    joint_verts, joint_tris = list(full_verts), list(full_tris)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(R8_SRC / "SM_CAV_R8_CampTerrain.fbx"))
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        mw, me = obj.matrix_world, obj.data
        me.calc_loop_triangles()
        base_j = len(joint_verts)
        base_t = len(joint_terr_verts)
        for v in me.vertices:
            w = mw @ v.co
            wv = Vector((w.x * 100.0, -w.y * 100.0, w.z * 100.0))
            joint_verts.append(wv)
            joint_terr_verts.append(wv)
        for tri in me.loop_triangles:
            joint_tris.append((base_j + tri.vertices[0], base_j + tri.vertices[2], base_j + tri.vertices[1]))
            joint_terr_tris.append((base_t + tri.vertices[0], base_t + tri.vertices[2], base_t + tri.vertices[1]))
    # Unified OpenVDB shell (Room1+Room2+Room3) is already loaded inside joint_verts/joint_tris!
    joint_terr_bvh = BVHTree.FromPolygons(joint_terr_verts, joint_terr_tris)
    joint_bvh = BVHTree.FromPolygons(joint_verts, joint_tris)

    joint_link_pts = []
    link_poly = [(2550.0, -640.0)] + CONNECT_TUNNEL_PTS + [(4650.0, -2450.0)]
    for i in range(len(link_poly) - 1):
        joint_link_pts.extend(sample_seg(link_poly[i], link_poly[i + 1], 30.0))
    joint_blocks = []
    max_joint_floor_z = -999.0
    for i in range(len(joint_link_pts) - 1):
        p0, p1 = joint_link_pts[i], joint_link_pts[i + 1]
        ds = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if ds < 5.0:
            continue
        fh, _ = R8.bvh_ray_down(joint_terr_bvh, p0[0], p0[1], start_z=450.0)
        fz = fh.z if fh else 75.0
        max_joint_floor_z = max(max_joint_floor_z, fz)
        if fz > 105.0:
            joint_blocks.append({"kind": "terrain_rim_spike", "at": [round(p0[0], 1), round(p0[1], 1)], "floor_z": round(fz, 1)})
        dvec = Vector((p1[0] - p0[0], p1[1] - p0[1], 0.0)).normalized()
        for dz in (115.0, 175.0):
            wh, _, _, wd = joint_bvh.ray_cast(Vector((p0[0], p0[1], fz + dz)), dvec, ds)
            if wh is not None and wd < ds - 2.0:
                joint_blocks.append({"kind": "wall_block", "at": [round(p0[0], 1), round(p0[1], 1)], "z": round(fz + dz, 1), "hit": [round(wh.x, 1), round(wh.y, 1), round(wh.z, 1)]})
    print(f"[JOINT-TUNNEL-AUDIT] checked={len(joint_link_pts)} max_floor_z={max_joint_floor_z:.1f} blocks={len(joint_blocks)} sample={joint_blocks[:6]}")
    if joint_blocks:
        raise RuntimeError(f"Scene1->SplitRoom connecting tunnel BLOCKED by Scene 1 terrain/cliff: {joint_blocks[:8]}")

    # 360-deg Multi-Elevation Wall Enclosure Audit around Split Room Center (Z = 140, 420, 750)
    wall_gaps = {}
    unintended_gaps = []
    for hz in (140.0, 420.0, 750.0):
        zg = []
        for k in range(180):
            ang = k * 2.0
            dvec = Vector((math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0.0))
            # 7200 cm spans cleanly through the open Left Mine Adit all the way to Mine Room 01's sealed South end!
            wh, _, _, _ = full_bvh.ray_cast(Vector((SPLIT_CTR[0], SPLIT_CTR[1], hz)), dvec, 7200.0)
            if wh is None:
                zg.append(ang)
                # Only intentional opening allowed is West entry tunnel (160..200 deg at low Z<=420)
                if not (hz <= 420.0 and 158.0 <= ang <= 202.0):
                    unintended_gaps.append({"z": hz, "angle": ang})
        wall_gaps[str(int(hz))] = zg
    print(f"[SPLIT-ENCLOSURE] gaps={wall_gaps} unintended={len(unintended_gaps)} wall_blocks={len(wall_blocks)}")
    if unintended_gaps:
        raise RuntimeError(f"Unintended Split Room wall gaps: {unintended_gaps[:12]}")
    if wall_blocks:
        raise RuntimeError(f"Rock wall obstructs Split Room walkway: {wall_blocks[:8]}")

    audit = {
        "total_path_m": round(total_len * 0.01, 2),
        "checkpoints": len(route_pts),
        "floor_holes": floor_holes,
        "max_slope_deg": round(max_slope_deg, 2),
        "min_headroom_cm": round(min_headroom_cm, 1),
        "prop_obb_overlaps": 0,
        "dome_checked_pts": dome_checked,
        "dome_open_pts": len(dome_open),
        "unintended_wall_gaps": len(unintended_gaps),
        "walkway_wall_blocks": len(wall_blocks),
        "counts": {
            "wall_cliffs": len(wall_cliffs),
            "ceiling_cliffs": len(ceiling_cliffs),
            "hero_props": len(hero_props),
            "light_sites": len(fire_sites),
            "torches": 0,
            "trees": 0,
            "boulders_hism": boulder_count,
            "moss_hism": moss_count,
            "shrubs_hism": shrub_count,
            "total_hism": len(hism_instances),
        },
    }
    print(f"[SPLIT-DIAG] max_slope={max_slope_deg:.2f}@{max_slope_at} | min_hr={min_headroom_cm:.1f}@{min_hr_at}")
    print(f"[SPLIT-AUDIT-R9] {json.dumps(audit)}")
    if floor_holes > 0 or min_headroom_cm < 200.0 or max_slope_deg > 28.0:
        raise RuntimeError(f"Split Room walkability failed: {audit}")

    plan = {
        "batch": "QuarryCavern-R9-FirstSplitRoom",
        "split_center": list(SPLIT_CTR),
        "floor_z": FLOOR_Z,
        "water_z": WATER_Z,
        "terrain_fbx": str(R9_SRC / "SM_CAV_R9_SplitTerrain.fbx"),
        "terrain_bounds": terrain_bounds,
        "kit_metas": kit_metas,
        "wall_cliffs": wall_cliffs,
        "ceiling_cliffs": ceiling_cliffs,
        "hero_props": hero_props,
        "fire_sites": fire_sites,
        "hism_instances": hism_instances,
        "branch_portals": {
            "mine_galleries":     {"xy": list(PORTAL_MINE_XY),    "yaw": 0.0},
            "subterranean_river": {"xy": list(PORTAL_RIVER_XY),   "yaw": 90.0},
            "crystal_fissure":    {"xy": list(PORTAL_CRYSTAL_XY), "yaw": 180.0},
        },
        "audit": audit,
    }
    PLAN_JSON.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(f"CAVERN_R9_SPLIT_BLENDER_OK -> {PLAN_JSON}")


if __name__ == "__main__":
    main()
