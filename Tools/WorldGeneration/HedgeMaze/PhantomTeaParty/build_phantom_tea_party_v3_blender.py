"""Blender 5.1 Master High-Craft AAA Authoring Script (V3 — 1:1 Meshy Hero Dolls + Bespoke PBR Furniture & Parasol)
for HedgeMaze Exclusive Event #19 「午夜无人茶会 (`phantomTeaParty`)」.

Key V3 Upgrades:
  1. Integrates the 3 user-provided 4K quad-remeshed Meshy hero dolls (cleaned, seated flush on dais & chairs,
     surgically head-separated w/ porcelain ball-joint neck sockets for live Stage 1/2 synchronous head-swivel):
       - Seat 0 (North, +Y, faces -Y): The_Duchess_Doll      (Veiled Cloaked Matron, scale 0.82)
       - Seat 1 (West,  -X, faces +X): The_Porcelain_Duchess (Lace Gown Aristocrat Lady, scale 0.78)
       - Seat 2 (South, -Y, faces +Y): Clockwork_Masquerade  (Victorian Tailcoat Baron, scale 0.86)
  2. Finely models 4 matching-height Victorian Gothic Cameo-Back Salon Chairs (seat cushion crown 46.2 cm above dais,
     S-curved cabriole walnut legs, diamond-tufted oxblood velvet cushion & oval cameo backrest, open lower-back waist
     cutout giving Baron's hanging tailcoats & Lady's bustle 100% zero-clipping clearance, antique brass tacks!).
  3. Finely models matching-height Carved Gothic Walnut Round Banquet Table (tabletop 75.5 cm above dais = Z 87.5 cm,
     100% seamless polar-UV sculpted square-over-round scalloped damask & Chantilly lace tablecloth clearing all knees
     at 0/90/180/270 deg while draping gracefully with gold corner tassels at 45/135/225/315 deg + embroidered oxblood
     velvet gold-trimmed table runner!).
  4. Finely models Hero Grand 8-Ribbed Scalloped Victorian Gothic Courtyard Parasol Canopy (3.36m dia, full underside
     walnut ribs, brass stretchers, sliding runner hub, finial spire & 16 gold tassels, supported by rear NW cantilevered
     forged-iron rose-entwined swan-neck standard so the entire +X front 180 deg view of all 3 guests is 100% unobstructed!)
     PLUS an intimate Victorian Lady's Handheld Lace Parasol leaning gracefully beside the Duchess's chair!
  5. Upgrades entire Tea Service with real explicit unwrapped UVs mapped to the 4-quadrant 2K PBR TeaServiceAtlas
     (chased sterling silver teapot & 3-tier pastry stand, guilloche antique brass calling bell & watch case,
     rose-gold craquelure bone-china hollow teacups w/ ruby crimson tea, crisp Roman-numeral 00:00 Midnight Enamel
     Watch Dial w/ 3D hands, and 6 levitating honey-beeswax dripping candles hovering beneath the parasol canopy!).
  6. Exports Nanite-ready static meshes + offline Blender-decimated 3-LOD FBX sets for Non-Nanite dynamic/small props,
     plus renders 6 full-PBR pre-flight Blender QA shots (including per-guest side-profile chair-fit & Stage 2 swivel test!).
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

RAW_MESHY_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PhantomTeaParty/RawMeshy")
V3_ROOT       = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PhantomTeaParty/V3")
TEX_DIR       = V3_ROOT / "Textures"
FBX_DIR       = V3_ROOT / "FBX"
QA_BL_DIR     = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261226-PhantomTeaParty-V3/blender_preflight")
FBX_DIR.mkdir(parents=True, exist_ok=True)
QA_BL_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Master Shared Dimensions (UE cm: +X East/Player Approach, +Y North, +Z Up)
# ---------------------------------------------------------------------------
DAIS_TOP_Z   = 12.0
SEAT_TOP_Z   = DAIS_TOP_Z + 46.2   # 58.2 cm world Z (exact match to all 3 dolls' 46.2..46.8 cm seat underside!)
TABLE_TOP_Z  = DAIS_TOP_Z + 75.5   # 87.5 cm world Z (clears 64..68 cm knees, greets 76..83 cm poised hands!)
TABLE_R      = 62.0

# 3 Seated Meshy Hero Guests — Seat order matches C++ PtpGuestHeadComps[0..2]:
#   0 = North (+Y, faces -Y): Veiled Cloaked Matron (The_Duchess_Doll)
#   1 = West  (-X, faces +X): Lace Gown Aristocrat Lady (The_Porcelain_Duchess) — Hero Center facing player!
#   2 = South (-Y, faces +Y): Victorian Tailcoat Baron (Clockwork_Masquerade)
GUEST_SPECS = [
    {
        "idx": 0, "seat": "North", "role": "Matron", "stem": "The_Duchess_Doll",
        "chair_xy": (0.0, 105.0), "face_yaw_deg": -90.0,
        "scale": 0.82, "y_seat_cm": 18.0,
        "chair_back_offset_cm": 24.5,  # clean clearance for wide capelet & skirt hip fullness
        # Surgical cylindrical neck well inside flared standing pleated lace ruff!
        "neck_cut_mode": "cylinder",
        "neck_z_inner_cm": 119.5,      # bare porcelain neck inside ruff
        "neck_z_outer_cm": 128.0,      # above ruff edge, catches earrings & headdress
        "neck_cyl_r_cm": 7.6,
        "neck_pivot_z_cm": 121.0,
        "neck_pivot_y_local_cm": 18.5, # raw scaled y center of neck cylinder
    },
    {
        "idx": 1, "seat": "West", "role": "Lady", "stem": "The_Porcelain_Duchess",
        "chair_xy": (-106.0, 0.0), "face_yaw_deg": 0.0,
        "scale": 0.78, "y_seat_cm": 18.0,
        "chair_back_offset_cm": 23.0,  # bustle tucks cleanly into open lower-back waist cutout
        "neck_cut_mode": "plane",
        "neck_z_plane_cm": 117.2,
        "neck_plane_slope_y": 0.14,    # slight upward slope toward nape behind lace collar
        "neck_pivot_z_cm": 117.8,
        "neck_pivot_y_local_cm": 17.5,
    },
    {
        "idx": 2, "seat": "South", "role": "Baron", "stem": "Clockwork_Masquerade",
        "chair_xy": (0.0, -101.0), "face_yaw_deg": 90.0,
        "scale": 0.86, "y_seat_cm": 13.0,
        "chair_back_offset_cm": 23.5,  # hanging coattails drop cleanly through open waist cutout!
        "neck_cut_mode": "baron_collar",
        "neck_z_plane_cm": 123.4,
        "neck_plane_slope_y": 0.24,    # follows starched shirt collar slope cleanly
        "neck_pivot_z_cm": 123.8,
        "neck_pivot_y_local_cm": 17.8,
    },
]

# 6 Levitating Dripping Natural Beeswax Candles hovering beneath the Grand Parasol Canopy (eaves Z=238..248 cm)!
FLOATING_CANDLES = [
    ( 52.0,  54.0, 156.0, 23.0, 3.0,  2.2, -1.5),
    (-56.0,  50.0, 168.0, 26.0, 3.3, -1.8,  2.2),
    (-68.0, -34.0, 158.0, 21.0, 2.9,  1.6,  2.5),
    ( 56.0, -52.0, 164.0, 24.0, 3.1, -2.3, -1.4),
    ( 12.0,  72.0, 178.0, 20.0, 2.8,  2.0,  1.2),
    (-16.0, -72.0, 174.0, 23.0, 3.0, -1.7, -2.0),
]


def ue_to_bl(x_cm: float, y_cm: float, z_cm: float) -> Vector:
    return Vector((x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01))


def bl_to_ue(v: Vector) -> tuple[float, float, float]:
    return (v.x * 100.0, -v.y * 100.0, v.z * 100.0)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_pt(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp01((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def hash2(ix: int, iy: int, seed: int = 0) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 16777215.0


def new_bm_with_layers() -> tuple[bmesh.types.BMesh, object, object]:
    """Create BMesh with UV layer and explicit-UV face tag layer BEFORE adding any geometry (Blender 5.1 safe!)."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.verify()
    uv_tag = bm.faces.layers.int.new("uv_explicit")
    return bm, uv_lay, uv_tag


def map_quadrant_uv(u01: float, v01: float, quad: str) -> tuple[float, float]:
    """Map [0,1]^2 into a padded sub-region of T_HM_PTP_TeaServiceAtlas (Blender UV V=1 is image top!).
    Note: Image top-left (PIL y=0..Q) corresponds to Blender UV V in [0.5, 1.0]!
    Image bottom-right (PIL y=Q..2Q) corresponds to Blender UV V in [0.0, 0.5]!
    """
    m = 0.012
    u = m + (1.0 - 2.0 * m) * clamp01(u01)
    v = m + (1.0 - 2.0 * m) * clamp01(v01)
    if quad == "silver":       # PIL TL -> UV U[0..0.5], V[0.5..1.0]
        return (u * 0.5, 0.5 + (1.0 - v) * 0.5)
    elif quad == "brass":      # PIL TR -> UV U[0.5..1.0], V[0.5..1.0]
        return (0.5 + u * 0.5, 0.5 + (1.0 - v) * 0.5)
    elif quad == "porcelain":  # PIL BL left 76% -> UV U[0..0.37], V[0..0.5]
        return (u * 0.365 + 0.006, (1.0 - v) * 0.485 + 0.008)
    elif quad == "beeswax":    # PIL BL right 24% -> UV U[0.39..0.49], V[0..0.5]
        return (0.392 + u * 0.098, (1.0 - v) * 0.485 + 0.008)
    elif quad == "watch_dial": # PIL BR -> UV U[0.5..1.0], V[0..0.5]
        return (0.5 + clamp01(u01) * 0.5, (1.0 - clamp01(v01)) * 0.5)
    return (u01, 1.0 - v01)


# ---------------------------------------------------------------------------
# Solid Modeling Primitives w/ Explicit Clean Parametric UV Unwrapping!
# ---------------------------------------------------------------------------
def add_box_ue(
    bm: bmesh.types.BMesh,
    center_ue: tuple[float, float, float],
    size_ue: tuple[float, float, float],
    rot_pyr_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_idx: int = 0,
    bevel_cm: float = 0.0,
    smooth: bool = False,
    uv_lay=None,
    uv_tag=None,
    uv_quad: str | None = None,
    uv_scale_m: float = 0.5,
) -> list[bmesh.types.BMFace]:
    sx, sy, sz = size_ue
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x *= sx * 0.01
        v.co.y *= sy * 0.01
        v.co.z *= sz * 0.01

    orig_faces = list({f for v in verts for f in v.link_faces})
    if bevel_cm > 0.04:
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(
            bm, geom=edges, offset=bevel_cm * 0.01, offset_type="OFFSET",
            segments=1, profile=0.5, affect="EDGES", clamp_overlap=True,
        )
        faces = list(set([f for f in orig_faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})
    else:
        faces = orig_faces

    # Assign local-space clean box UVs BEFORE world transform if uv_quad specified!
    if uv_lay is not None and uv_tag is not None and uv_quad is not None:
        for f in faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                p = lp.vert.co
                if az >= ax and az >= ay:
                    uu, vv = (p.x / max(0.02, sx * 0.01)) + 0.5, (p.y / max(0.02, sy * 0.01)) + 0.5
                elif ax >= ay:
                    uu, vv = (p.y / max(0.02, sy * 0.01)) + 0.5, (p.z / max(0.02, sz * 0.01)) + 0.5
                else:
                    uu, vv = (p.x / max(0.02, sx * 0.01)) + 0.5, (p.z / max(0.02, sz * 0.01)) + 0.5
                lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad)
            f[uv_tag] = 1

    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    rot_m = Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    xf = Matrix.Translation(ue_to_bl(*center_ue)) @ rot_m
    for v in verts:
        v.co = xf @ v.co
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_beam_ue(
    bm: bmesh.types.BMesh,
    p0_ue: tuple[float, float, float],
    p1_ue: tuple[float, float, float],
    width_cm: float,
    height_cm: float,
    mat_idx: int = 0,
    bevel_cm: float = 0.25,
    uv_lay=None,
    uv_tag=None,
    uv_quad: str | None = None,
) -> list[bmesh.types.BMFace]:
    a = ue_to_bl(*p0_ue)
    b = ue_to_bl(*p1_ue)
    d = b - a
    length = d.length
    if length < 1e-4:
        return []
    x_ax = d.normalized()
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(x_ax.z) < 0.94 else Vector((1.0, 0.0, 0.0))
    y_ax = up_ref.cross(x_ax).normalized()
    z_ax = x_ax.cross(y_ax).normalized()
    rot_m = Matrix((
        (x_ax.x, y_ax.x, z_ax.x, 0.0),
        (x_ax.y, y_ax.y, z_ax.y, 0.0),
        (x_ax.z, y_ax.z, z_ax.z, 0.0),
        (0.0,    0.0,    0.0,    1.0),
    ))
    mid = (a + b) * 0.5
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x *= length
        v.co.y *= width_cm * 0.01
        v.co.z *= height_cm * 0.01

    orig_faces = list({f for v in verts for f in v.link_faces})
    if bevel_cm > 0.04:
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(
            bm, geom=edges, offset=bevel_cm * 0.01, offset_type="OFFSET",
            segments=1, profile=0.5, affect="EDGES", clamp_overlap=True,
        )
        faces = list(set([f for f in orig_faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})
    else:
        faces = orig_faces

    if uv_lay is not None and uv_tag is not None:
        for f in faces:
            for lp in f.loops:
                p = lp.vert.co
                uu = clamp01((p.y / max(0.01, width_cm * 0.01)) + 0.5)
                vv = clamp01((p.x / max(0.01, length)) + 0.5)
                if uv_quad is not None:
                    lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad)
                else:
                    lp[uv_lay].uv = (p.y * 2.5 + 0.5, p.x * 2.0 + 0.5)
            f[uv_tag] = 1

    xf = Matrix.Translation(mid) @ rot_m
    for v in verts:
        v.co = xf @ v.co
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    return faces


def add_cylinder_ue(
    bm: bmesh.types.BMesh,
    p0_ue: tuple[float, float, float],
    p1_ue: tuple[float, float, float],
    r0_cm: float,
    r1_cm: float,
    segs: int = 12,
    mat_idx: int = 0,
    smooth: bool = True,
    uv_lay=None,
    uv_tag=None,
    uv_quad: str | None = None,
) -> list[bmesh.types.BMFace]:
    a = ue_to_bl(*p0_ue)
    b = ue_to_bl(*p1_ue)
    d = b - a
    length = d.length
    if length < 1e-4:
        return []
    z_ax = d.normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(z_ax.x) < 0.9 else Vector((0.0, 1.0, 0.0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rot_m = Matrix((
        (x_ax.x, y_ax.x, z_ax.x, 0.0),
        (x_ax.y, y_ax.y, z_ax.y, 0.0),
        (x_ax.z, y_ax.z, z_ax.z, 0.0),
        (0.0,    0.0,    0.0,    1.0),
    ))
    mid = (a + b) * 0.5
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r0_cm * 0.01, radius2=r1_cm * 0.01, depth=length,
        matrix=Matrix.Identity(4),
    )
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    if uv_lay is not None and uv_tag is not None:
        for f in faces:
            for lp in f.loops:
                p = lp.vert.co
                ang = (math.atan2(p.y, p.x) / math.tau) % 1.0
                vt = clamp01(0.5 - p.z / max(1e-4, length))
                if uv_quad is not None:
                    lp[uv_lay].uv = map_quadrant_uv(ang, vt, uv_quad)
                else:
                    lp[uv_lay].uv = (ang, vt * max(0.3, length * 2.2))
            f[uv_tag] = 1

    xf = Matrix.Translation(mid) @ rot_m
    for v in verts:
        v.co = xf @ v.co
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_lathe_ue(
    bm: bmesh.types.BMesh,
    origin_ue: tuple[float, float, float],
    profile_rz_cm: list[tuple[float, float]],
    segs: int = 24,
    mat_idx: int = 0,
    smooth: bool = True,
    cap_bottom: bool = True,
    cap_top: bool = True,
    close_profile_loop: bool = False,
    rot_pyr_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    flute_amp_cm: float = 0.0,
    flute_freq: int = 0,
    uv_lay=None,
    uv_tag=None,
    uv_quad: str | None = None,
    uv_v_flip: bool = False,
    uv_v_scale: float = 1.0,
) -> list[bmesh.types.BMFace]:
    ox, oy, oz = origin_ue
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    rot_m = Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    xf = Matrix.Translation(ue_to_bl(ox, oy, oz)) @ rot_m

    # Cumulative arc length along profile for distortion-free V UVs!
    cum = [0.0]
    for i in range(1, len(profile_rz_cm)):
        dr = profile_rz_cm[i][0] - profile_rz_cm[i - 1][0]
        dz = profile_rz_cm[i][1] - profile_rz_cm[i - 1][1]
        cum.append(cum[-1] + math.hypot(dr, dz))
    tot_len = max(1e-4, cum[-1])

    rings = []
    ring_vs = []
    for ri, (r_cm, z_cm) in enumerate(profile_rz_cm):
        r_safe = max(0.05, r_cm)
        ring = []
        for s in range(segs):
            ang = (s / float(segs)) * math.tau
            dr = flute_amp_cm * math.cos(ang * flute_freq) if flute_freq > 0 else 0.0
            rr = max(0.04, r_safe + dr)
            local = Vector((rr * math.cos(ang) * 0.01, -rr * math.sin(ang) * 0.01, z_cm * 0.01))
            ring.append(bm.verts.new(xf @ local))
        rings.append(ring)
        vt = cum[ri] / tot_len
        ring_vs.append(vt if uv_v_flip else (1.0 - vt))

    faces = []
    n_rings = len(rings)

    def set_quad_uv(f, s0, s1, v0, v1):
        if uv_lay is None or uv_tag is None:
            return
        u0 = s0 / float(segs)
        u1 = (s0 + 1) / float(segs)
        coords = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        for lp, (uu, vv) in zip(f.loops, coords):
            if uv_quad is not None:
                lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad)
            else:
                lp[uv_lay].uv = (uu, vv * uv_v_scale)
        f[uv_tag] = 1

    for ri in range(n_rings - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            set_quad_uv(f, s, sn, ring_vs[ri], ring_vs[ri + 1])
            faces.append(f)
    if close_profile_loop and n_rings >= 3:
        r0, r1 = rings[-1], rings[0]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            set_quad_uv(f, s, sn, ring_vs[-1], ring_vs[0])
            faces.append(f)
    else:
        if cap_bottom and n_rings > 0:
            f = bm.faces.new(list(reversed(rings[0])))
            if uv_lay is not None and uv_tag is not None:
                for k, lp in enumerate(f.loops):
                    a = (k / float(segs)) * math.tau
                    uu, vv = 0.5 + 0.42 * math.cos(a), 0.5 + 0.42 * math.sin(a)
                    lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad) if uv_quad else (uu, vv)
                f[uv_tag] = 1
            faces.append(f)
        if cap_top and n_rings > 0:
            f = bm.faces.new(list(rings[-1]))
            if uv_lay is not None and uv_tag is not None:
                for k, lp in enumerate(f.loops):
                    a = (k / float(segs)) * math.tau
                    uu, vv = 0.5 + 0.42 * math.cos(a), 0.5 + 0.42 * math.sin(a)
                    lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad) if uv_quad else (uu, vv)
                f[uv_tag] = 1
            faces.append(f)

    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_tube_path_ue(
    bm: bmesh.types.BMesh,
    pts_ue: list[tuple[float, float, float]],
    radii_cm: list[float],
    segs: int = 10,
    mat_idx: int = 0,
    smooth: bool = True,
    uv_lay=None,
    uv_tag=None,
    uv_quad: str | None = None,
    uv_v_scale: float = 1.0,
) -> list[bmesh.types.BMFace]:
    n = len(pts_ue)
    if n < 2:
        return []
    pts = [ue_to_bl(*p) for p in pts_ue]
    cum = [0.0]
    for i in range(1, n):
        cum.append(cum[-1] + (pts[i] - pts[i - 1]).length)
    tot = max(1e-4, cum[-1])

    rings = []
    prev_up = None
    for i in range(n):
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            t0 = (pts[i] - pts[i - 1]).normalized()
            t1 = (pts[i + 1] - pts[i]).normalized()
            tang = (t0 + t1)
            tang = tang.normalized() if tang.length > 1e-5 else t0
        if prev_up is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            side = tang.cross(ref).normalized()
            up = side.cross(tang).normalized()
        else:
            side = tang.cross(prev_up)
            if side.length < 1e-4:
                ref = Vector((1.0, 0.0, 0.0)) if abs(tang.x) < 0.9 else Vector((0.0, 1.0, 0.0))
                side = tang.cross(ref)
            side.normalize()
            up = side.cross(tang).normalized()
        prev_up = up

        rad = radii_cm[i] * 0.01
        ring = []
        for s in range(segs):
            ang = (s / float(segs)) * math.tau
            p = pts[i] + (side * math.cos(ang) + up * math.sin(ang)) * rad
            ring.append(bm.verts.new(p))
        rings.append(ring)

    faces = []
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0, v1 = cum[i] / tot, cum[i + 1] / tot
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            if uv_lay is not None and uv_tag is not None:
                u0, u1 = s / float(segs), (s + 1) / float(segs)
                for lp, (uu, vv) in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad) if uv_quad else (uu, vv * uv_v_scale)
                f[uv_tag] = 1
            faces.append(f)
    for cap in (list(reversed(rings[0])), list(rings[-1])):
        f = bm.faces.new(cap)
        if uv_lay is not None and uv_tag is not None:
            for k, lp in enumerate(f.loops):
                a = (k / float(segs)) * math.tau
                uu, vv = 0.5 + 0.4 * math.cos(a), 0.5 + 0.4 * math.sin(a)
                lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad) if uv_quad else (uu, vv)
            f[uv_tag] = 1
        faces.append(f)
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_rose_leaf_ue(bm, base_xf, pos_local_cm, rot_local_deg, length_cm, width_cm, leaf_mat):
    pitch, yaw, roll = [math.radians(a) for a in rot_local_deg]
    l_xf = base_xf @ Matrix.Translation(ue_to_bl(*pos_local_cm)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    profile = [(0.0, 0.18, 0.16), (0.25, 0.72, 0.14), (0.52, 1.00, 0.12), (0.78, 0.65, 0.10), (1.0, 0.06, 0.06)]
    rings = []
    for t, w_mul, th in profile:
        x = t * length_cm * 0.01
        w = 0.5 * width_cm * w_mul * 0.01
        arch_z = math.sin(t * math.pi) * 0.45 * 0.01 - (t * t) * 0.35 * 0.01
        hh = th * 0.01
        pts = [Vector((x, 0.0, arch_z + hh * 0.5)), Vector((x, -w, arch_z + hh * 1.1)), Vector((x, 0.0, arch_z - hh * 0.9)), Vector((x, w, arch_z + hh * 1.1))]
        rings.append([bm.verts.new(l_xf @ p) for p in pts])
    fs = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(4):
            sn = (s + 1) % 4
            fs.append(bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
    fs.append(bm.faces.new(list(reversed(rings[0]))))
    fs.append(bm.faces.new(list(rings[-1])))
    for f in fs:
        f.material_index = leaf_mat
        f.smooth = True


def add_sculpted_rose_ue(bm, center_ue, scale=1.0, rot_pyr_deg=(0.0, 0.0, 0.0), petal_mat=4, vine_mat=3, leaf_mat=6):
    ox, oy, oz = center_ue
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    base_xf = Matrix.Translation(ue_to_bl(ox, oy, oz)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    add_lathe_ue(bm, center_ue, [(0.6 * scale, -2.2 * scale), (2.8 * scale, 0.0), (2.2 * scale, 1.5 * scale)], segs=8, mat_idx=vine_mat, smooth=True, rot_pyr_deg=rot_pyr_deg)
    for li in range(4):
        lang = li * 90.0 + 22.0
        add_rose_leaf_ue(bm, base_xf, (2.2 * scale * math.cos(math.radians(lang)), 2.2 * scale * math.sin(math.radians(lang)), -0.3 * scale), (18.0, lang, 0.0), 7.5 * scale, 4.2 * scale, leaf_mat)
    add_lathe_ue(bm, center_ue, [(0.8 * scale, 1.2 * scale), (2.2 * scale, 2.8 * scale), (1.7 * scale, 4.6 * scale), (0.4 * scale, 5.2 * scale)], segs=10, mat_idx=petal_mat, smooth=True, rot_pyr_deg=rot_pyr_deg)
    whorls = [(6, 3.6 * scale, 1.5 * scale, 56.0, 4.8 * scale, 3.6 * scale, 0.0), (5, 2.5 * scale, 2.2 * scale, 36.0, 4.0 * scale, 3.2 * scale, 30.0), (4, 1.5 * scale, 2.8 * scale, 18.0, 2.9 * scale, 2.7 * scale, 15.0)]
    for cnt, rad_cm, z_off, tilt_deg, pw, ph, phase_deg in whorls:
        for i in range(cnt):
            ang = math.radians(phase_deg + i * (360.0 / cnt))
            xf = base_xf @ Matrix.Translation(Vector((rad_cm * math.cos(ang) * 0.01, -rad_cm * math.sin(ang) * 0.01, z_off * 0.01))) @ Euler((0.0, math.radians(tilt_deg), -ang), "XYZ").to_matrix().to_4x4()
            rings = []
            for tz, w_m, curl_x, th in ((0.0, 0.36, 0.0, 0.28), (0.35, 0.88, 0.15, 0.24), (0.72, 1.05, 0.55, 0.18), (1.0, 0.55, 1.05, 0.10)):
                z_l, w_l, cx_l, th_l, cup = tz * ph * 0.01, 0.5 * pw * w_m * 0.01, curl_x * scale * 0.01, th * scale * 0.01, 0.32 * w_m * scale * 0.01
                rings.append([bm.verts.new(xf @ p) for p in [Vector((cx_l + th_l, 0.0, z_l)), Vector((cx_l - cup, -w_l, z_l)), Vector((cx_l - th_l, 0.0, z_l)), Vector((cx_l - cup, w_l, z_l))]])
            fs = []
            for ri in range(len(rings) - 1):
                r0, r1 = rings[ri], rings[ri + 1]
                for s in range(4):
                    sn = (s + 1) % 4
                    fs.append(bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
            fs.append(bm.faces.new(list(reversed(rings[0]))))
            fs.append(bm.faces.new(list(rings[-1])))
            for f in fs:
                f.material_index = petal_mat
                f.smooth = True


# ---------------------------------------------------------------------------
# Winding, Fallback Box UVs (respects explicit UVs!), 24-Ray BVH AO & Export
# ---------------------------------------------------------------------------
def signed_volume_faces(faces) -> float:
    vol = 0.0
    for f in faces:
        if len(f.verts) >= 3:
            v0 = f.verts[0].co
            for i in range(1, len(f.verts) - 1):
                vol += v0.dot(f.verts[i].co.cross(f.verts[i + 1].co)) / 6.0
    return vol


def enforce_outward_winding_and_hash_islands(bm: bmesh.types.BMesh):
    bm.faces.index_update()
    seen = set()
    island_hashes, island_offsets = {}, {}
    isl_idx = 0
    for f in bm.faces:
        if f in seen:
            continue
        st, isl = [f], []
        seen.add(f)
        while st:
            cur = st.pop()
            isl.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in seen:
                        seen.add(nf)
                        st.append(nf)
        bmesh.ops.recalc_face_normals(bm, faces=isl)
        bm.normal_update()
        if signed_volume_faces(isl) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=isl)
            bm.normal_update()
        cx = sum(fc.calc_center_median().x for fc in isl) / max(1, len(isl))
        cy = sum(fc.calc_center_median().y for fc in isl) / max(1, len(isl))
        cz = sum(fc.calc_center_median().z for fc in isl) / max(1, len(isl))
        h = hash2(int(round(cx * 37.0 + cz * 19.0)), int(round(cy * 41.0 + isl_idx)), seed=1919)
        ou = hash2(int(round(cx * 53.0)), int(round(cy * 29.0 + cz * 17.0)), seed=317)
        ov = hash2(int(round(cy * 61.0)), int(round(cx * 23.0 - cz * 31.0)), seed=613)
        for fc in isl:
            island_hashes[fc.index] = 0.08 + 0.86 * h
            island_offsets[fc.index] = (ou, ov)
        isl_idx += 1
    return island_hashes, island_offsets


def apply_fallback_box_uvs(bm: bmesh.types.BMesh, mat_names: list[str], island_offsets: dict, uv_lay, uv_tag):
    """Apply crisp box UVs ONLY to faces not explicitly unwrapped (uv_tag == 0)."""
    scales = []
    for nm in mat_names:
        if "Iron" in nm: scales.append(0.72)
        elif "CryptArchStone" in nm: scales.append(2.20)
        elif "GateAshlar" in nm: scales.append(1.45)
        elif "CarvedWood" in nm: scales.append(0.65)
        elif "CrimsonTea" in nm: scales.append(0.14)
        else: scales.append(0.85)

    for f in bm.faces:
        if uv_tag is not None and f[uv_tag] == 1:
            continue
        nm = mat_names[f.material_index] if f.material_index < len(mat_names) else ""
        sc = scales[f.material_index] if f.material_index < len(scales) else 1.0
        inv = 1.0 / max(0.05, sc)
        ou, ov = island_offsets.get(f.index, (0.0, 0.0)) if "CryptArchStone" in nm else (0.0, 0.0)
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            p = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_lay].uv = (p.x * inv + ou, p.y * inv + ov)
            elif ax >= ay:
                lp[uv_lay].uv = (p.y * inv + ou, p.z * inv + ov)
            else:
                lp[uv_lay].uv = (p.x * inv + ou, p.z * inv + ov)


def bake_vertex_colors_and_bvh_ao(bm: bmesh.types.BMesh, mat_names: list[str], island_hashes: dict, ray_dist_m: float = 0.42, samples: int = 20):
    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    bvh = BVHTree.FromBMesh(bm)
    vc_lay = bm.loops.layers.color.verify()

    golden = math.pi * (3.0 - math.sqrt(5.0))
    hemi = []
    for k in range(samples):
        z = 0.14 + 0.84 * ((k + 0.5) / samples)
        r = math.sqrt(max(0.0, 1.0 - z * z))
        ang = k * golden
        hemi.append((r * math.cos(ang), r * math.sin(ang), z))

    iron_slots  = {i for i, nm in enumerate(mat_names) if "Iron" in nm}
    crypt_slots = {i for i, nm in enumerate(mat_names) if "CryptArchStone" in nm}

    vert_ao = {}
    for v in bm.verts:
        n = v.normal
        if n.length < 1e-5:
            vert_ao[v.index] = 0.90
            continue
        n = n.normalized()
        ref = Vector((1.0, 0.0, 0.0)) if abs(n.x) < 0.85 else Vector((0.0, 1.0, 0.0))
        t1 = (ref - n * ref.dot(n)).normalized()
        t2 = n.cross(t1).normalized()
        origin = v.co + n * 0.0035
        occ = 0.0
        for hx, hy, hz in hemi:
            d = (t1 * hx + t2 * hy + n * hz).normalized()
            hit_loc, _, _, hit_dist = bvh.ray_cast(origin, d, ray_dist_m)
            if hit_loc is not None:
                occ += 1.0 - (hit_dist / ray_dist_m) * 0.55
        vert_ao[v.index] = max(0.32, min(1.0, 1.0 - (occ / samples) * 0.72))

    for f in bm.faces:
        mi = f.material_index
        area_m2 = f.calc_area()
        is_chamfer = area_m2 < 0.015
        h_blk = island_hashes.get(f.index, 0.45)
        for lp in f.loops:
            p = lp.vert.co
            ao = vert_ao.get(lp.vert.index, 0.90)
            if mi in crypt_slots:
                lp[vc_lay] = (clamp01(ao), clamp01(h_blk), 0.88 if is_chamfer else 0.50, 1.0)
            elif mi in iron_slots:
                g_val = clamp01((0.76 if is_chamfer else 0.50) + smoothstep(0.8, 2.8, p.z) * 0.18)
                lp[vc_lay] = (0.22, g_val, clamp01(ao), 0.0)
            else:
                lp[vc_lay] = (clamp01(ao), clamp01(ao), clamp01(ao), 1.0)


def get_or_build_preview_material(name: str) -> bpy.types.Material:
    """Create a real Principled BSDF material hooked up to our generated V3 2K PBR PNGs for Blender visual QA!"""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_map = {
        "ParasolCanopy":   "T_HM_PTP_ParasolCanopy",
        "Tablecloth":      "T_HM_PTP_Tablecloth",
        "CarvedWood":      "T_HM_PTP_CarvedWood",
        "TuftedVelvet":    "T_HM_PTP_TuftedVelvet",
        "TeaServiceAtlas": "T_HM_PTP_TeaServiceAtlas",
        "GuestLady":       "T_HM_PTP_GuestLady",
        "GuestBaron":      "T_HM_PTP_GuestBaron",
        "GuestMatron":     "T_HM_PTP_GuestMatron",
    }
    prefix = tex_map.get(name)
    if prefix and (TEX_DIR / f"{prefix}_BC.png").exists():
        # BaseColor
        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = bpy.data.images.load(str(TEX_DIR / f"{prefix}_BC.png"), check_existing=True)
        t_bc.image.colorspace_settings.name = "sRGB"
        nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
        # ORM
        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = bpy.data.images.load(str(TEX_DIR / f"{prefix}_ORM.png"), check_existing=True)
        t_orm.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        # Normal (stored as DX -Y -> invert G back to GL for Blender preview!)
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = bpy.data.images.load(str(TEX_DIR / f"{prefix}_N.png"), check_existing=True)
        t_n.image.colorspace_settings.name = "Non-Color"
        s_n = nt.nodes.new("ShaderNodeSeparateColor")
        c_n = nt.nodes.new("ShaderNodeCombineColor")
        inv_g = nt.nodes.new("ShaderNodeMath")
        inv_g.operation = "SUBTRACT"
        inv_g.inputs[0].default_value = 1.0
        nt.links.new(t_n.outputs["Color"], s_n.inputs["Color"])
        nt.links.new(s_n.outputs["Red"], c_n.inputs["Red"])
        nt.links.new(s_n.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], c_n.inputs["Green"])
        nt.links.new(s_n.outputs["Blue"], c_n.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.9
        nt.links.new(c_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        # Shared HedgeMaze/VFX fallback preview colors
        palette = {
            "CryptArchStone":   ((0.18, 0.19, 0.20, 1), 0.78, 0.0),
            "GateAshlar":       ((0.22, 0.22, 0.21, 1), 0.80, 0.0),
            "ForgedGothicIron": ((0.06, 0.06, 0.07, 1), 0.42, 0.85),
            "VineBark":         ((0.11, 0.09, 0.07, 1), 0.85, 0.0),
            "PaleRose":         ((0.72, 0.62, 0.65, 1), 0.58, 0.0),
            "RoseFoliage":      ((0.06, 0.14, 0.08, 1), 0.55, 0.0),
            "CrimsonTea":       ((0.35, 0.02, 0.03, 1), 0.05, 0.0),
            "CandleWick":       ((0.03, 0.03, 0.03, 1), 0.90, 0.0),
            "CandleFlame":      ((1.00, 0.72, 0.22, 1), 0.20, 0.0),
            "TeaSteam":         ((0.88, 0.62, 0.66, 1), 0.90, 0.0),
            "NeckVoid":         ((0.02, 0.015, 0.018, 1), 0.95, 0.0),
        }
        col, rgh, met = palette.get(name, ((0.5, 0.5, 0.5, 1), 0.5, 0.0))
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = rgh
        bsdf.inputs["Metallic"].default_value = met
        if name == "CandleFlame":
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.65, 0.18, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 6.0
        elif name == "CrimsonTea":
            bsdf.inputs["Emission Color"].default_value = (0.38, 0.02, 0.03, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 0.6
    return mat


def export_obj_to_fbx(obj: bpy.types.Object, fbx_path: Path, linear_vc: bool = True) -> dict:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        add_leaf_bones=False,
        colors_type="LINEAR" if linear_vc else "SRGB",
    )
    me = obj.data
    me.calc_loop_triangles()
    xs = [v.co.x * 100.0 for v in me.vertices]
    ys = [-v.co.y * 100.0 for v in me.vertices]
    zs = [v.co.z * 100.0 for v in me.vertices]
    info = {
        "name": obj.name,
        "fbx": str(fbx_path),
        "tris": len(me.loop_triangles),
        "verts": len(me.vertices),
        "slots": [m.name for m in me.materials if m],
        "min_cm": [round(min(xs), 1), round(min(ys), 1), round(min(zs), 1)] if xs else [0, 0, 0],
        "max_cm": [round(max(xs), 1), round(max(ys), 1), round(max(zs), 1)] if xs else [0, 0, 0],
    }
    print(f"[PTP_V3] {obj.name}: tris={info['tris']} verts={info['verts']} bounds={info['min_cm']}..{info['max_cm']}", flush=True)
    return info


def export_offline_lods(src_obj: bpy.types.Object, base_name: str, ratios: tuple[float, float] = (0.50, 0.24)) -> list[dict]:
    """Generate Blender Collapse-Decimated LOD1 & LOD2 FBX files (preserving UVs!) for reliable UE 5.8 import_lod."""
    lod_infos = []
    for li, ratio in enumerate(ratios, start=1):
        dup = src_obj.copy()
        dup.data = src_obj.data.copy()
        dup.name = f"{base_name}_LOD{li}"
        bpy.context.collection.objects.link(dup)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        mod = dup.modifiers.new("DecimLOD", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        try:
            mod.delimit = {"UV", "MATERIAL"}
        except Exception:
            pass
        bpy.ops.object.modifier_apply(modifier=mod.name)
        fbx = FBX_DIR / f"{base_name}_LOD{li}.fbx"
        lod_infos.append(export_obj_to_fbx(dup, fbx, linear_vc=True))
        bpy.data.objects.remove(dup, do_unlink=True)
    return lod_infos


def finalize_bmesh_object(bm, name: str, mat_names: list[str], uv_lay, uv_tag, fbx_path: Path, keep_vc: bool = False) -> tuple[bpy.types.Object, dict]:
    if not keep_vc:
        ih, io = enforce_outward_winding_and_hash_islands(bm)
        bm.normal_update()
        apply_fallback_box_uvs(bm, mat_names, io, uv_lay, uv_tag)
        bake_vertex_colors_and_bvh_ao(bm, mat_names, ih)
    else:
        bm.normal_update()

    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for mname in mat_names:
        me.materials.append(get_or_build_preview_material(mname))
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    info = export_obj_to_fbx(obj, fbx_path, linear_vc=True)
    return obj, info


# ---------------------------------------------------------------------------
# Reusable Hero Victorian Scalloped Pagoda Parasol Canopy Builder (Real Gore UVs!)
# ---------------------------------------------------------------------------
def add_parasol_canopy_ue(
    bm,
    uv_lay,
    uv_tag,
    apex_ue: tuple[float, float, float],
    radius_cm: float,
    drop_cm: float,
    valance_cm: float,
    n_gores: int,
    canopy_mat: int,
    wood_mat: int,
    brass_mat: int,
    rot_pyr_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    add_tassels: bool = True,
    add_stretchers: bool = True,
    thickness_cm: float = 0.85,
):
    """Build a true double-sided 8-gore concave Victorian pagoda parasol with explicit per-gore [0,1]x[0,1] UVs,
    3D scalloped lace valance edge, carved interior walnut ribs, articulated brass stretcher struts, runner hub & gold tassels!"""
    ox, oy, oz = apex_ue
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    xf = Matrix.Translation(ue_to_bl(ox, oy, oz)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()

    def loc_to_bl(lx: float, ly: float, lz: float) -> Vector:
        return xf @ Vector((lx * 0.01, -ly * 0.01, lz * 0.01))

    n_u = 8   # subdivisions across each gore (smooth concave sag & 3D scalloped fringe!)
    n_v = 10  # subdivisions apex -> eaves -> scalloped valance

    for gi in range(n_gores):
        a0 = (gi / float(n_gores)) * math.tau
        a1 = ((gi + 1) / float(n_gores)) * math.tau
        grid_top = []
        grid_bot = []
        uv_grid  = []
        for iv in range(n_v + 1):
            tv = iv / float(n_v)  # 0 at apex, 0.80 at eaves, 1.0 at scalloped valance bottom
            row_t, row_b, row_uv = [], [], []
            for iu in range(n_u + 1):
                tu = iu / float(n_u)  # 0 left rib -> 1 right rib
                ang = lerp(a0, a1, tu)
                # Gentle natural fabric tension sag between ribs
                rib_sag = math.sin(tu * math.pi)
                if tv <= 0.80:
                    s = tv / 0.80  # 0..1 from apex to eaves
                    # Pagoda Victorian sweep (gently concave graceful dome curve!)
                    r_cur = lerp(2.2, radius_cm, s ** 0.90) - rib_sag * (radius_cm * 0.025) * (s ** 1.3)
                    z_cur = -drop_cm * (s ** 1.42) - rib_sag * (drop_cm * 0.045) * (s ** 1.1)
                else:
                    sv = (tv - 0.80) / 0.20  # 0..1 hanging scalloped lace valance
                    # Subtle 3D scallop arch wave along the bottom hem (matches 6-scallop lace texture!)
                    scallop = 0.62 + 0.38 * abs(math.sin(tu * math.pi * 3.0))
                    r_cur = radius_cm * (1.0 + 0.015 * sv) - rib_sag * (radius_cm * 0.025)
                    z_cur = -drop_cm - rib_sag * (drop_cm * 0.045) - valance_cm * sv * scallop

                lx, ly = r_cur * math.cos(ang), r_cur * math.sin(ang)
                # Thickness normal offset downward/inward
                p_top = loc_to_bl(lx, ly, z_cur)
                p_bot = loc_to_bl(lx * 0.996, ly * 0.996, z_cur - thickness_cm * (0.45 if tv > 0.80 else 1.0))
                row_t.append(bm.verts.new(p_top))
                row_b.append(bm.verts.new(p_bot))
                # Blender UV: V=1 is image top (apex), V=0 is image bottom (scalloped lace hem!)
                row_uv.append((tu, 1.0 - tv))
            grid_top.append(row_t)
            grid_bot.append(row_b)
            uv_grid.append(row_uv)

        # Top surface faces
        for iv in range(n_v):
            for iu in range(n_u):
                f = bm.faces.new((grid_top[iv][iu], grid_top[iv][iu + 1], grid_top[iv + 1][iu + 1], grid_top[iv + 1][iu]))
                f.material_index = canopy_mat
                f.smooth = True
                for lp, uvc in zip(f.loops, [uv_grid[iv][iu], uv_grid[iv][iu + 1], uv_grid[iv + 1][iu + 1], uv_grid[iv + 1][iu]]):
                    lp[uv_lay].uv = uvc
                f[uv_tag] = 1
                # Underside surface faces (reversed winding so both sides face outward!)
                fb = bm.faces.new((grid_bot[iv][iu], grid_bot[iv + 1][iu], grid_bot[iv + 1][iu + 1], grid_bot[iv][iu + 1]))
                fb.material_index = canopy_mat
                fb.smooth = True
                for lp, uvc in zip(fb.loops, [uv_grid[iv][iu], uv_grid[iv + 1][iu], uv_grid[iv + 1][iu + 1], uv_grid[iv][iu + 1]]):
                    lp[uv_lay].uv = uvc
                fb[uv_tag] = 1

        # Close bottom valance hem thickness edge cleanly
        for iu in range(n_u):
            fe = bm.faces.new((grid_top[n_v][iu], grid_top[n_v][iu + 1], grid_bot[n_v][iu + 1], grid_bot[n_v][iu]))
            fe.material_index = canopy_mat
            fe.smooth = False
            for lp, uvc in zip(fe.loops, [uv_grid[n_v][iu], uv_grid[n_v][iu + 1], uv_grid[n_v][iu + 1], uv_grid[n_v][iu]]):
                lp[uv_lay].uv = uvc
            fe[uv_tag] = 1

        # Carved interior walnut rib along seam a0 + brass rib tip finial + articulated brass stretcher!
        rib_pts = []
        for k in range(9):
            s = k / 8.0
            r_c = lerp(3.2, radius_cm + 2.8, s ** 0.90)
            z_c = -drop_cm * (s ** 1.42) - 1.6
            rib_pts.append(bl_to_ue(loc_to_bl(r_c * math.cos(a0), r_c * math.sin(a0), z_c)))
        rib_r = max(0.55, radius_cm * 0.0115)
        add_tube_path_ue(bm, rib_pts, [rib_r * (1.15 - 0.35 * (k / 8.0)) for k in range(9)], segs=8, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=2.5)
        # Brass rib tip finial
        tip_p0 = rib_pts[-2]
        tip_p1 = bl_to_ue(loc_to_bl((radius_cm + 6.0) * math.cos(a0), (radius_cm + 6.0) * math.sin(a0), -drop_cm - 2.2))
        add_cylinder_ue(bm, tip_p0, tip_p1, rib_r * 1.15, rib_r * 0.35, segs=8, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

        if add_stretchers:
            # Articulated antique-brass stretcher from sliding hub collar (Z = -drop*0.62) out to mid-rib (s = 0.56)!
            hub_z = -drop_cm * 0.60
            p_hub = bl_to_ue(loc_to_bl(4.5 * math.cos(a0), 4.5 * math.sin(a0), hub_z))
            p_mid = rib_pts[5]
            add_cylinder_ue(bm, p_hub, p_mid, rib_r * 0.72, rib_r * 0.62, segs=8, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

        if add_tassels:
            # Sculpted antique-gold silk tassels hanging at rib corners + mid-gore scallops!
            for t_ang, t_drop in ((a0, 0.0), (0.5 * (a0 + a1), valance_cm * 0.14)):
                tx = (radius_cm + 0.5) * math.cos(t_ang)
                ty = (radius_cm + 0.5) * math.sin(t_ang)
                tz = -drop_cm - valance_cm * 0.92 - t_drop
                t_orig = bl_to_ue(loc_to_bl(tx, ty, tz))
                add_lathe_ue(
                    bm, t_orig,
                    [(0.35, 2.0), (1.35, 0.2), (1.10, -1.2), (1.85, -5.8), (1.30, -8.5), (0.35, -9.2)],
                    segs=10, mat_idx=brass_mat, smooth=True, rot_pyr_deg=rot_pyr_deg,
                    uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass",
                )

    # Central turned walnut & brass runner hub + tall turned antique-brass crown finial spire (SCALED proportionally to canopy radius!)
    hub_h = drop_cm * 0.68
    hs = max(0.24, radius_cm / 168.0)
    add_lathe_ue(
        bm, apex_ue,
        [
            (3.0 * hs, -hub_h - 6.0 * hs), (4.6 * hs, -hub_h - 2.0 * hs), (6.5 * hs, -hub_h + 2.0 * hs), (4.4 * hs, -hub_h + 6.5 * hs),
            (3.6 * hs, -hub_h * 0.35), (7.5 * hs, -4.0 * hs), (10.5 * hs, 0.8 * hs), (8.2 * hs, 4.5 * hs), (4.2 * hs, 8.0 * hs),
        ],
        segs=16, mat_idx=brass_mat, smooth=True, rot_pyr_deg=rot_pyr_deg,
        uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass",
    )
    # Turned spire finial crowning apex (delicate needle-tip on Lady's parasol, grand spire on Courtyard parasol!)
    fin_h = max(10.0, radius_cm * 0.22)
    add_lathe_ue(
        bm, apex_ue,
        [
            (7.5 * hs, 2.0 * hs), (5.5 * hs, fin_h * 0.22), (8.2 * hs, fin_h * 0.42), (4.2 * hs, fin_h * 0.62),
            (2.2 * hs, fin_h * 0.84), (0.35 * hs, fin_h),
        ],
        segs=14, mat_idx=brass_mat, smooth=True, rot_pyr_deg=rot_pyr_deg,
        uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass",
    )


# ---------------------------------------------------------------------------
# Mesh 1: SM_HM_PTP_GazeboPavilion — Octagonal Flagstone Dais + Rear Cantilevered
#         Rose-Entwined Forged-Iron Swan-Neck Standard + Hero Grand Victorian Parasol!
# ---------------------------------------------------------------------------
def build_parasol_pavilion() -> tuple[bpy.types.Object, dict]:
    # Slots:
    #   0 = CryptArchStone   (M_HM_HP_CryptArchStone)
    #   1 = GateAshlar       (M_HM_A22_Ashlar)
    #   2 = ForgedGothicIron (M_HM_V8_ForgedGothicIron)
    #   3 = VineBark         (M_HM_V11_NaturalVineBark)
    #   4 = PaleRose         (M_HM_PTP_PaleRose)
    #   5 = RoseFoliage      (M_HM_PTP_RoseFoliage)
    #   6 = ParasolCanopy    (M_HM_PTP_ParasolCanopy — 2K PBR!)
    #   7 = CarvedWood       (M_HM_PTP_CarvedWood — 2K PBR!)
    #   8 = TeaServiceAtlas  (M_HM_PTP_TeaServiceAtlas — TR Brass quadrant!)
    bm, uv_lay, uv_tag = new_bm_with_layers()
    rng = random.Random(202612)

    # 1) Crisp 2-Tier Carved Octagonal Radial Flagstone Dais (R=176 cm, Z=-2.5..+12.0 cm)
    add_lathe_ue(bm, (0.0, 0.0, 0.0), [(178.0, -2.5), (176.0, 5.4), (170.0, 6.4)], segs=8, mat_idx=0, smooth=False, rot_pyr_deg=(0.0, 22.5, 0.0))
    add_lathe_ue(bm, (0.0, 0.0, 0.0), [(160.0, 5.6), (158.0, 11.4), (155.0, 11.9)], segs=8, mat_idx=0, smooth=False, rot_pyr_deg=(0.0, 22.5, 0.0))
    for i in range(16):
        ang_deg = i * 22.5 + 11.25
        ang = math.radians(ang_deg)
        add_box_ue(bm, (112.0 * math.cos(ang), 112.0 * math.sin(ang), 11.6), (54.0, 40.0, 1.8), rot_pyr_deg=(0.0, ang_deg, 0.0), mat_idx=0, bevel_cm=0.75)
    for i in range(8):
        ang = math.radians(i * 45.0)
        add_box_ue(bm, (150.0 * math.cos(ang), 150.0 * math.sin(ang), 9.4), (24.0, 120.0, 7.2), rot_pyr_deg=(0.0, i * 45.0, 0.0), mat_idx=0, bevel_cm=1.1)
    add_lathe_ue(bm, (0.0, 0.0, 0.0), [(84.0, 11.2), (82.0, 12.2), (76.0, 12.3)], segs=16, mat_idx=0, smooth=False)

    # 2) Sculptural Rear NW Cantilevered Swan-Neck Parasol Standard (at 135 deg, R=148 cm -> 100% OPEN FRONT +X!)
    mast_ang = math.radians(135.0)
    ca, sa = math.cos(mast_ang), math.sin(mast_ang)
    mx, my = 148.0 * ca, 148.0 * sa  # (-104.6, +104.6)

    # Heavy Gothic carved stone counterweight plinth + brass heraldic collar
    add_box_ue(bm, (mx, my, 21.0), (46.0, 46.0, 22.0), rot_pyr_deg=(0.0, 135.0, 0.0), mat_idx=0, bevel_cm=1.5)
    add_box_ue(bm, (mx, my, 40.0), (36.0, 36.0, 26.0), rot_pyr_deg=(0.0, 135.0, 0.0), mat_idx=1, bevel_cm=1.2)
    add_box_ue(bm, (mx, my, 55.0), (42.0, 42.0, 6.5),  rot_pyr_deg=(0.0, 135.0, 0.0), mat_idx=0, bevel_cm=1.3)
    add_lathe_ue(bm, (mx, my, 58.0), [(16.0, 0.0), (14.5, 4.0), (10.5, 10.0), (8.2, 16.0)], segs=12, mat_idx=2, smooth=False)
    add_lathe_ue(bm, (mx, my, 73.0), [(9.2, 0.0), (10.0, 3.0), (8.6, 6.0)], segs=16, mat_idx=8, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

    # Sweeping Twin-Chord Forged-Iron Lattice Swan-Neck Cantilever Arch rising cleanly over table center (0, 0, 326)!
    # Outer chord + inner chord + diagonal Gothic lattice struts!
    n_arch = 22
    outer_pts, inner_pts = [], []
    for k in range(n_arch + 1):
        t = k / float(n_arch)
        # Smooth cantilever curve: straight rise from t=0..0.48 (Z=62..255), graceful overhead arch t=0.48..1.0 -> (0,0,328)
        if t <= 0.45:
            s = t / 0.45
            r_c = lerp(148.0, 138.0, s * s)
            z_c = lerp(62.0, 248.0, s)
        else:
            s = (t - 0.45) / 0.55
            r_c = 138.0 * ((1.0 - s) ** 1.15)
            z_c = 248.0 + 82.0 * math.sin(s * math.pi * 0.52)
        outer_pts.append((r_c * ca, r_c * sa, z_c))
        # Inner tension chord offset inward by 14 cm (tapering to 4 cm at apex crown)
        off_in = lerp(15.0, 4.0, t)
        r_in = max(0.0, r_c - off_in * math.cos(t * math.pi * 0.42))
        z_in = z_c - off_in * math.sin(t * math.pi * 0.42) - 4.0 * (1.0 - t)
        inner_pts.append((r_in * ca, r_in * sa, z_in))

    add_tube_path_ue(bm, outer_pts, [lerp(4.4, 2.8, k / n_arch) for k in range(n_arch + 1)], segs=10, mat_idx=2, smooth=True)
    add_tube_path_ue(bm, inner_pts, [lerp(3.2, 2.2, k / n_arch) for k in range(n_arch + 1)], segs=8,  mat_idx=2, smooth=True)
    # Cross-bracing lattice struts & antique-brass collar rings along the swan-neck mast
    for k in range(1, n_arch):
        add_beam_ue(bm, outer_pts[k], inner_pts[k], 2.0, 2.0, mat_idx=2, bevel_cm=0.15)
        if k < n_arch - 1:
            add_beam_ue(bm, outer_pts[k], inner_pts[k + 1], 1.6, 1.6, mat_idx=2, bevel_cm=0.12)
        if k in (4, 9, 14, 19):
            mid_p = lerp_pt(outer_pts[k], inner_pts[k], 0.5)
            add_box_ue(bm, mid_p, (10.5, 10.5, 4.2), rot_pyr_deg=(0.0, 135.0, 0.0), mat_idx=8, bevel_cm=0.35, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

    # Sculptural Gothic C-scroll iron brace bracket supporting the neck bend
    scroll_pts = []
    for k in range(13):
        t = k / 12.0
        r_s = 132.0 - 52.0 * t + 14.0 * math.sin(t * math.pi)
        z_s = 192.0 + 96.0 * (t ** 0.72)
        scroll_pts.append((r_s * ca, r_s * sa, z_s))
    add_tube_path_ue(bm, scroll_pts, [2.2] * len(scroll_pts), segs=8, mat_idx=2, smooth=True)

    # 3) Hero Grand 8-Ribbed Scalloped Victorian Gothic Courtyard Parasol Canopy!
    # Apex at (0, 0, 326 cm), R=168 cm, eaves at Z=248 cm, scalloped Chantilly lace valance down to Z=230 cm, tassels Z=221 cm!
    add_parasol_canopy_ue(
        bm, uv_lay, uv_tag,
        apex_ue=(0.0, 0.0, 326.0),
        radius_cm=168.0,
        drop_cm=78.0,
        valance_cm=18.0,
        n_gores=8,
        canopy_mat=6,
        wood_mat=7,
        brass_mat=8,
        rot_pyr_deg=(0.0, 22.5, 0.0),
        add_tassels=True,
        add_stretchers=True,
        thickness_cm=1.0,
    )

    # 4) Twin Low Carved Gothic Stone Rose-Urn Corner Pedestals (SW 225 deg & NE 45 deg, height ~76 cm -> frames tableau with ZERO blocking!)
    rose_spots = []
    for urn_ang_deg in (45.0, 225.0):
        ua = math.radians(urn_ang_deg)
        ux, uy = 148.0 * math.cos(ua), 148.0 * math.sin(ua)
        add_box_ue(bm, (ux, uy, 22.0), (34.0, 34.0, 20.0), rot_pyr_deg=(0.0, urn_ang_deg, 0.0), mat_idx=0, bevel_cm=1.2)
        add_box_ue(bm, (ux, uy, 40.0), (26.0, 26.0, 18.0), rot_pyr_deg=(0.0, urn_ang_deg, 0.0), mat_idx=1, bevel_cm=1.0)
        # Carved Gothic stone planter urn bowl filled with dark foliage soil mound + lush bouquet of 7 roses all around!
        add_lathe_ue(
            bm, (ux, uy, 49.0),
            [(13.0, 0.0), (14.5, 2.5), (8.5, 6.5), (15.5, 16.0), (18.5, 24.0), (16.5, 26.0), (13.0, 21.0), (2.0, 18.0)],
            segs=16, mat_idx=0, smooth=True, flute_amp_cm=0.55, flute_freq=10,
        )
        # Lush dark emerald foliage dome filling the urn bowl cleanly
        add_lathe_ue(bm, (ux, uy, 68.0), [(14.5, 0.0), (15.2, 4.0), (12.0, 8.5), (6.0, 11.2), (1.0, 12.0)], segs=12, mat_idx=5, smooth=True)
        # Center tall rose + 6 surrounding pale moonlit roses overflowing the entire urn rim!
        rose_spots.append((ux, uy, 80.5, rng.uniform(1.22, 1.38), (rng.uniform(4, 14), rng.uniform(0, 360), 0.0)))
        for ri in range(6):
            ra = ua + math.radians(ri * 60.0 + 15.0)
            rx = ux + 11.5 * math.cos(ra)
            ry = uy + 11.5 * math.sin(ra)
            rz = 74.5 + (ri % 2) * 3.8
            rose_spots.append((rx, ry, rz, rng.uniform(1.02, 1.24), (rng.uniform(28, 52), math.degrees(ra), 0.0)))
            if ri % 2 == 0:
                tv_pts = [(ux + 9.0 * math.cos(ra), uy + 9.0 * math.sin(ra), 72.0), (ux + 18.5 * math.cos(ra), uy + 18.5 * math.sin(ra), 56.0), (ux + 19.5 * math.cos(ra + 0.14), uy + 19.5 * math.sin(ra + 0.14), 34.0)]
                add_tube_path_ue(bm, tv_pts, [1.5, 1.1, 0.75], segs=6, mat_idx=3, smooth=True)

    # 5) Climbing Gnarled Rose Vines coiling organically up the NW Swan-Neck Parasol Standard + 9 pale moonlit roses!
    v_pts, v_rads = [], []
    n_v = 26
    for k in range(n_v):
        t = k / float(n_v - 1)
        idx_f = t * (n_arch - 2)
        i0 = min(n_arch - 1, int(idx_f))
        p_base = lerp_pt(outer_pts[i0], outer_pts[i0 + 1], idx_f - i0)
        spin = t * math.tau * 3.0
        rad_o = 11.5 * (1.0 - 0.35 * t)
        vx = p_base[0] + rad_o * math.cos(spin)
        vy = p_base[1] + rad_o * math.sin(spin)
        vz = p_base[2] + 3.5 * math.sin(spin)
        v_pts.append((vx, vy, vz))
        v_rads.append(lerp(2.8, 1.1, t))
        if k in (4, 7, 10, 13, 16, 19, 22, 24):
            rose_spots.append((vx, vy, vz, rng.uniform(1.05, 1.38), (rng.uniform(35, 78), math.degrees(spin), 0.0)))
    add_tube_path_ue(bm, v_pts, v_rads, segs=6, mat_idx=3, smooth=True)

    for rx, ry, rz, rsc, rrot in rose_spots:
        add_sculpted_rose_ue(bm, (rx, ry, rz), scale=rsc, rot_pyr_deg=rrot, petal_mat=4, vine_mat=3, leaf_mat=5)

    mats = [
        "CryptArchStone", "GateAshlar", "ForgedGothicIron", "VineBark",
        "PaleRose", "RoseFoliage", "ParasolCanopy", "CarvedWood", "TeaServiceAtlas",
    ]
    return finalize_bmesh_object(bm, "SM_HM_PTP_GazeboPavilion", mats, uv_lay, uv_tag, FBX_DIR / "SM_HM_PTP_GazeboPavilion.fbx")


# ---------------------------------------------------------------------------
# Hero Matching-Height Victorian Gothic Cameo-Back Salon Chair Builder!
# ---------------------------------------------------------------------------
def add_victorian_cameo_chair_ue(
    bm,
    uv_lay,
    uv_tag,
    center_ue: tuple[float, float, float],
    face_yaw_deg: float,
    back_offset_cm: float,
    wood_mat: int,
    velvet_mat: int,
    brass_mat: int,
):
    """Sculpted Victorian Gothic Salon Chair matched to the millimeter to our 3 Meshy dolls:
      - Seat cushion crown Z = 46.2 cm above dais (matches Lady 46.8, Baron 46.3, Matron 46.2!)
      - 4 S-curved carved walnut cabriole legs + curved stretchers resting flush on dais Z=0!
      - Diamond-tufted oxblood velvet cushion + 16 brass nailhead upholstery tacks!
      - Open Victorian waist cutout (Z = 46..64 cm) giving Baron's tailcoats & Lady's bustle 100% clearance!
      - Pointed-oval diamond-tufted velvet cameo medallion backrest (Z = 65..107 cm) + carved rose crest finial (Z=118 cm)!
    """
    cx, cy, cz = center_ue
    yr = math.radians(face_yaw_deg)
    cy_m, sy_m = math.cos(yr), math.sin(yr)

    def to_w(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (cx + lx * cy_m - ly * sy_m, cy + lx * sy_m + ly * cy_m, cz + lz)

    seat_apron_z = 42.0
    # 1) 4 Sculpted S-Curved French/Victorian Cabriole Legs (front wider 21cm, rear 18.5cm)
    leg_defs = [
        # (top_x, top_y, mid_x, mid_y, bot_x, bot_y)
        ( 18.5, -19.5,  21.5, -21.5,  19.0, -19.5),  # Front-Right
        ( 18.5,  19.5,  21.5,  21.5,  19.0,  19.5),  # Front-Left
        (-back_offset_cm + 2.5, -17.5, -back_offset_cm - 1.5, -19.0, -back_offset_cm - 3.0, -19.5),  # Rear-Right
        (-back_offset_cm + 2.5,  17.5, -back_offset_cm - 1.5,  19.0, -back_offset_cm - 3.0,  19.5),  # Rear-Left
    ]
    for tx, ty, mx, my, bx, by in leg_defs:
        pts = [
            to_w(bx, by, 0.0),
            to_w(lerp(bx, mx, 0.45), lerp(by, my, 0.45), 11.0),
            to_w(mx, my, 24.0),
            to_w(lerp(mx, tx, 0.55), lerp(my, ty, 0.55), 34.5),
            to_w(tx, ty, seat_apron_z),
        ]
        add_tube_path_ue(bm, pts, [1.55, 1.95, 2.35, 2.85, 3.15], segs=10, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=1.6)
        # Carved scroll toe foot pad resting flush at Z = 0.0
        add_lathe_ue(bm, to_w(bx, by, 0.0), [(2.1, 0.0), (2.4, 1.4), (1.7, 3.0)], segs=10, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)

    # Curved Carved H-Stretchers (Z = 14.5 cm) bracing legs cleanly
    add_tube_path_ue(bm, [to_w(-back_offset_cm - 1.5, -18.5, 14.5), to_w(0.0, -19.5, 15.8), to_w(20.0, -20.2, 14.5)], [1.45, 1.65, 1.45], segs=8, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    add_tube_path_ue(bm, [to_w(-back_offset_cm - 1.5,  18.5, 14.5), to_w(0.0,  19.5, 15.8), to_w(20.0,  20.2, 14.5)], [1.45, 1.65, 1.45], segs=8, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    add_tube_path_ue(bm, [to_w(-2.0, -19.2, 15.6), to_w(-5.0, 0.0, 17.5), to_w(-2.0, 19.2, 15.6)], [1.45, 1.75, 1.45], segs=8, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)

    # 2) Molded Serpentine Carved Walnut Seat Apron Frame (Z = 38.5..44.2 cm)
    # Build smooth rounded-trapezoid perimeter ring (32 segments)
    n_seg = 32
    apron_x_mid = 0.5 * (21.5 - back_offset_cm)
    rx_seat = 0.5 * (21.5 + back_offset_cm)
    ry_seat = 22.8

    def seat_contour(ang: float, inset: float = 0.0) -> tuple[float, float]:
        ca, sa = math.cos(ang), math.sin(ang)
        # Slightly wider at front (+X), gracefully tapered at back (-X)
        taper = 1.0 + 0.09 * ca
        lx = apron_x_mid + (rx_seat - inset) * ca
        ly = (ry_seat * taper - inset) * sa
        return (lx, ly)

    # Carved walnut molded frame rail
    prof_apron = [(-0.2, 38.5), (0.6, 40.0), (0.9, 42.2), (0.5, 44.2), (-2.6, 44.2), (-2.8, 39.2)]
    a_rings = []
    for rad_off, zl in prof_apron:
        ring = []
        for s in range(n_seg):
            ang = (s / float(n_seg)) * math.tau
            lx, ly = seat_contour(ang, inset=-rad_off)
            ring.append(bm.verts.new(ue_to_bl(*to_w(lx, ly, zl))))
        a_rings.append(ring)
    for ri in range(len(a_rings)):
        r0, r1 = a_rings[ri], a_rings[(ri + 1) % len(a_rings)]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = wood_mat
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(s / n_seg * 3.0, ri / 6.0), ((s + 1) / n_seg * 3.0, ri / 6.0), ((s + 1) / n_seg * 3.0, (ri + 1) / 6.0), (s / n_seg * 3.0, (ri + 1) / 6.0)]):
                lp[uv_lay].uv = (uu, vv)
            f[uv_tag] = 1

    # 3) Plush Crowned Diamond-Tufted Oxblood Velvet Seat Cushion (Z_rim=43.8 -> Z_crown=46.2 cm!)
    # Explicit planar UV into upper tufted-velvet zone V in [0.30, 0.96] (PIL y in [0..0.70]!)
    cush_rings = []
    cush_uvs = []
    for step_r, z_cush in ((1.00, 43.8), (0.94, 45.2), (0.72, 45.95), (0.40, 46.20)):
        ring = []
        ruvs = []
        for s in range(n_seg):
            ang = (s / float(n_seg)) * math.tau
            lx_e, ly_e = seat_contour(ang, inset=1.8)
            lx = lerp(apron_x_mid, lx_e, step_r)
            ly = ly_e * step_r
            ring.append(bm.verts.new(ue_to_bl(*to_w(lx, ly, z_cush))))
            # Map cleanly onto diamond-tufted velvet region (Blender UV V in [0.30, 0.98] -> top 70% of image!)
            u_t = clamp01(0.5 + ((lx - apron_x_mid) / (rx_seat * 2.1)))
            v_t = 0.30 + 0.66 * clamp01(0.5 + (ly / (ry_seat * 2.2)))
            ruvs.append((u_t, v_t))
        cush_rings.append(ring)
        cush_uvs.append(ruvs)
    v_center = bm.verts.new(ue_to_bl(*to_w(apron_x_mid, 0.0, 46.25)))
    for ri in range(len(cush_rings) - 1):
        r0, r1 = cush_rings[ri], cush_rings[ri + 1]
        u0, u1 = cush_uvs[ri], cush_uvs[ri + 1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = velvet_mat
            f.smooth = True
            for lp, uvc in zip(f.loops, [u0[s], u0[sn], u1[sn], u1[s]]):
                lp[uv_lay].uv = uvc
            f[uv_tag] = 1
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        f = bm.faces.new((cush_rings[-1][s], cush_rings[-1][sn], v_center))
        f.material_index = velvet_mat
        f.smooth = True
        for lp, uvc in zip(f.loops, [cush_uvs[-1][s], cush_uvs[-1][sn], (0.5, 0.63)]):
            lp[uv_lay].uv = uvc
        f[uv_tag] = 1
    # Solid underside closure under cushion (prevents underside view hole)
    f_bot = bm.faces.new(list(reversed(cush_rings[0])))
    f_bot.material_index = wood_mat
    f_bot.smooth = False
    for lp in f_bot.loops:
        lp[uv_lay].uv = (0.5, 0.5)
    f_bot[uv_tag] = 1

    # 16 Domed Antique Brass Nailhead Upholstery Tacks ringing the seat cushion border!
    for ti in range(16):
        ang = (ti / 16.0) * math.tau
        lx, ly = seat_contour(ang, inset=0.8)
        add_lathe_ue(
            bm, to_w(lx, ly, 44.3), [(0.75, 0.0), (0.70, 0.45), (0.25, 0.72)],
            segs=8, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass",
        )

    # 4) Sculpted Open-Waist Backrest Side Stiles + Gothic Pointed-Oval Velvet Cameo Medallion!
    # Open lower-back clearance from Z=44..64 cm -> Baron's tailcoats & Lady's bustle pass cleanly with ZERO collision!
    bx_base = -back_offset_cm
    for side in (-1.0, 1.0):
        stile_pts = [
            to_w(bx_base + 1.5, side * 17.5, 42.0),
            to_w(bx_base - 1.2, side * 18.2, 56.0),
            to_w(bx_base - 3.6, side * 19.2, 74.0),
            to_w(bx_base - 5.4, side * 18.0, 93.0),
            to_w(bx_base - 6.8, side * 12.0, 108.0),
            to_w(bx_base - 7.4, side * 2.5,  114.5),
        ]
        add_tube_path_ue(bm, stile_pts, [2.7, 2.5, 2.4, 2.3, 2.1, 1.9], segs=10, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=2.2)

    # Sculpted Carved Walnut Oval Medallion Frame + Plump Diamond-Tufted Velvet Cameo Pad (Z = 67..109 cm -> extra bustle/tailcoat waist room!)
    cam_zc = 88.0
    cam_ry = 15.6
    cam_rz = 21.0
    n_c = 28

    def cameo_pt(ang: float, r_mul: float, x_thick: float) -> tuple[float, float, float]:
        # Gothic slightly pointed upper arch on the cameo medallion!
        ca, sa = math.cos(ang), math.sin(ang)
        z_rel = cam_rz * sa * r_mul
        if sa > 0.0:
            z_rel += 2.6 * (sa ** 3) * r_mul
        y_rel = cam_ry * ca * r_mul * (1.0 - 0.14 * max(0.0, sa))
        z_abs = cam_zc + z_rel
        # Follow chair backrest recline smoothly
        x_back = bx_base - 1.8 - 0.088 * (z_abs - 46.0)
        return (x_back + x_thick, y_rel, z_abs)

    # Carved walnut molded frame hoop encircling cameo pad
    hoop_prof = [(1.12, 2.2), (1.16, 0.0), (1.12, -2.2), (0.95, -2.0), (0.95, 2.0)]
    h_rings = []
    for rm, xt in hoop_prof:
        ring = [bm.verts.new(ue_to_bl(*to_w(*cameo_pt((s / float(n_c)) * math.tau, rm, xt)))) for s in range(n_c)]
        h_rings.append(ring)
    for ri in range(len(h_rings)):
        r0, r1 = h_rings[ri], h_rings[(ri + 1) % len(h_rings)]
        for s in range(n_c):
            sn = (s + 1) % n_c
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = wood_mat
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(s / n_c * 3.0, ri / 5.0), ((s + 1) / n_c * 3.0, ri / 5.0), ((s + 1) / n_c * 3.0, (ri + 1) / 5.0), (s / n_c * 3.0, (ri + 1) / 5.0)]):
                lp[uv_lay].uv = (uu, vv)
            f[uv_tag] = 1

    # Plump WATERTIGHT CLOSED Diamond-Tufted Velvet Cameo Cushion Pad (shared outer rim -> 100% outward normals on BOTH faces!)
    rim_ring = [bm.verts.new(ue_to_bl(*to_w(*cameo_pt((s / float(n_c)) * math.tau, 0.97, 0.0)))) for s in range(n_c)]
    rim_uvs  = [(clamp01(0.5 + 0.44 * math.cos((s / float(n_c)) * math.tau)), 0.30 + 0.66 * clamp01(0.5 + 0.44 * math.sin((s / float(n_c)) * math.tau))) for s in range(n_c)]
    for side_sign in (1.0, -1.0):
        pad_rings, pad_uvs = [rim_ring], [rim_uvs]
        for rm, xt in ((0.88, 1.8 * side_sign), (0.64, 3.0 * side_sign), (0.34, 3.6 * side_sign)):
            ring, ruvs = [], []
            for s in range(n_c):
                a = (s / float(n_c)) * math.tau
                ring.append(bm.verts.new(ue_to_bl(*to_w(*cameo_pt(a, rm, xt)))))
                u_t = clamp01(0.5 + 0.44 * math.cos(a) * rm)
                v_t = 0.30 + 0.66 * clamp01(0.5 + 0.44 * math.sin(a) * rm)
                ruvs.append((u_t, v_t))
            pad_rings.append(ring)
            pad_uvs.append(ruvs)
        vc_pad = bm.verts.new(ue_to_bl(*to_w(*cameo_pt(0.0, 0.0, 3.8 * side_sign))))
        for ri in range(len(pad_rings) - 1):
            r0, r1 = pad_rings[ri], pad_rings[ri + 1]
            u0, u1 = pad_uvs[ri], pad_uvs[ri + 1]
            for s in range(n_c):
                sn = (s + 1) % n_c
                verts_f = (r0[s], r0[sn], r1[sn], r1[s]) if side_sign > 0 else (r0[s], r1[s], r1[sn], r0[sn])
                uvs_f   = [u0[s], u0[sn], u1[sn], u1[s]] if side_sign > 0 else [u0[s], u1[s], u1[sn], u0[sn]]
                f = bm.faces.new(verts_f)
                f.material_index = velvet_mat
                f.smooth = True
                for lp, uvc in zip(f.loops, uvs_f):
                    lp[uv_lay].uv = uvc
                f[uv_tag] = 1
        for s in range(n_c):
            sn = (s + 1) % n_c
            verts_f = (pad_rings[-1][s], pad_rings[-1][sn], vc_pad) if side_sign > 0 else (pad_rings[-1][sn], pad_rings[-1][s], vc_pad)
            uvs_f   = [pad_uvs[-1][s], pad_uvs[-1][sn], (0.5, 0.63)] if side_sign > 0 else [pad_uvs[-1][sn], pad_uvs[-1][s], (0.5, 0.63)]
            f = bm.faces.new(verts_f)
            f.material_index = velvet_mat
            f.smooth = True
            for lp, uvc in zip(f.loops, uvs_f):
                lp[uv_lay].uv = uvc
            f[uv_tag] = 1

    # 12 Brass Nailhead Studs around front cameo bezel + Carved Rose Crest Finial (Z = 114..121 cm)!
    for ti in range(12):
        a = (ti / 12.0) * math.tau
        px, py, pz = cameo_pt(a, 1.04, 2.0)
        add_lathe_ue(bm, to_w(px, py, pz), [(0.65, 0.0), (0.60, 0.4), (0.2, 0.65)], segs=8, mat_idx=brass_mat, smooth=True, rot_pyr_deg=(0.0, face_yaw_deg, 90.0), uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    # Carved crest crown finial
    cx_f, cy_f, cz_f = cameo_pt(math.pi * 0.5, 1.12, 0.0)
    add_lathe_ue(bm, to_w(cx_f, cy_f, cz_f - 1.5), [(4.8, 0.0), (5.5, 2.5), (3.8, 5.5), (2.2, 8.2), (0.5, 10.5)], segs=12, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    add_lathe_ue(bm, to_w(cx_f + 2.2, cy_f, cz_f + 1.5), [(2.4, 0.0), (2.6, 0.8), (1.4, 1.5)], segs=12, mat_idx=brass_mat, smooth=True, rot_pyr_deg=(90.0, face_yaw_deg, 0.0), uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")


# ---------------------------------------------------------------------------
# Hero Intimate Victorian Lady's Handheld Lace Parasol (leaning gracefully by Duchess's chair!)
# ---------------------------------------------------------------------------
def add_ladys_handheld_parasol_ue(bm, uv_lay, uv_tag, canopy_mat: int, wood_mat: int, brass_mat: int, velvet_mat: int):
    """Ornate Victorian Lady's Lace & Oxblood-Silk Handheld Parasol resting gracefully on the open SW dais
    edge behind-left of Baron & beside the Duchess (-124, -68), completely clear of ALL guests & chairs!"""
    rot_p = (44.0, 26.0, -10.0)
    apex = (-122.0, -64.0, 54.0)
    add_parasol_canopy_ue(
        bm, uv_lay, uv_tag,
        apex_ue=apex,
        radius_cm=42.0,
        drop_cm=16.5,
        valance_cm=6.0,
        n_gores=8,
        canopy_mat=canopy_mat,
        wood_mat=wood_mat,
        brass_mat=brass_mat,
        rot_pyr_deg=rot_p,
        add_tassels=False,
        add_stretchers=True,
        thickness_cm=0.42,
    )
    # Slender carved walnut handle shaft + brass runner collar + hooked Victorian J-crook handle resting cleanly on dais!
    pitch, yaw, roll = [math.radians(a) for a in rot_p]
    xf = Matrix.Translation(ue_to_bl(*apex)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    p_top = bl_to_ue(xf @ Vector((0.0, 0.0, 0.08)))
    p_bot = bl_to_ue(xf @ Vector((0.0, 0.0, -0.62)))
    add_cylinder_ue(bm, p_bot, p_top, 0.95, 0.65, segs=12, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    p_mid = bl_to_ue(xf @ Vector((0.0, 0.0, -0.20)))
    add_cylinder_ue(bm, bl_to_ue(xf @ Vector((0.0, 0.0, -0.24))), p_mid, 1.35, 1.35, segs=12, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    crook_pts = []
    for k in range(11):
        a = (k / 10.0) * math.pi * 1.15
        lx = 3.8 * (1.0 - math.cos(a))
        lz = -62.0 - 3.8 * math.sin(a)
        crook_pts.append(bl_to_ue(xf @ Vector((lx * 0.01, 0.0, lz * 0.01))))
    add_tube_path_ue(bm, crook_pts, [1.05] * len(crook_pts), segs=10, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)


# ---------------------------------------------------------------------------
# Mesh 2: SM_HM_PTP_BanquetTableAndChairs — Carved Gothic Walnut Round Table,
#         Seamless Polar-UV Square-Over-Round Damask & Lace Cloth, Gold-Trimmed Velvet Runner,
#         4 Tailored Matching-Height Victorian Salon Chairs + Lady's Lace Parasol!
# ---------------------------------------------------------------------------
def build_table_and_chairs() -> tuple[bpy.types.Object, dict]:
    # Slots (ALL REAL 2K PBR!):
    #   0 = CarvedWood       (M_HM_PTP_CarvedWood)
    #   1 = Tablecloth       (M_HM_PTP_Tablecloth)
    #   2 = TuftedVelvet     (M_HM_PTP_TuftedVelvet)
    #   3 = TeaServiceAtlas  (M_HM_PTP_TeaServiceAtlas — TR Brass quadrant!)
    #   4 = ParasolCanopy    (M_HM_PTP_ParasolCanopy — for Lady's Lace Parasol!)
    bm, uv_lay, uv_tag = new_bm_with_layers()

    # 1) Sculpted Carved Gothic Walnut Table Pedestal + 4 Lion-Scroll Claw Feet (Z = DAIS_TOP_Z..TABLE_TOP_Z-0.6)
    # Turned fluted central baluster pedestal column (clears all seated feet/shoes R >= 42 cm!)
    add_lathe_ue(
        bm, (0.0, 0.0, 0.0),
        [
            (18.0, DAIS_TOP_Z + 1.0), (16.5, DAIS_TOP_Z + 8.0), (13.0, DAIS_TOP_Z + 14.0),
            (16.8, DAIS_TOP_Z + 22.0), (12.0, DAIS_TOP_Z + 32.0), (10.5, DAIS_TOP_Z + 44.0),
            (15.2, DAIS_TOP_Z + 56.0), (19.5, DAIS_TOP_Z + 63.0), (26.0, DAIS_TOP_Z + 68.0),
            (58.2, TABLE_TOP_Z - 4.4), (59.4, TABLE_TOP_Z - 1.8), (58.8, TABLE_TOP_Z - 1.2),
        ],
        segs=24, mat_idx=0, smooth=True, flute_amp_cm=0.75, flute_freq=12,
        uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=2.2,
    )
    # 4 Sweeping Carved Scroll Tripod-Quad Pedestal Feet (oriented at 45/135/225/315 deg -> ZERO conflict with seated boots at 0/90/180/270!)
    for fi in range(4):
        fa = math.radians(fi * 90.0 + 45.0)
        ca, sa = math.cos(fa), math.sin(fa)
        f_pts = [
            (11.0 * ca, 11.0 * sa, DAIS_TOP_Z + 16.0),
            (20.0 * ca, 20.0 * sa, DAIS_TOP_Z + 12.5),
            (30.0 * ca, 30.0 * sa, DAIS_TOP_Z + 5.5),
            (36.5 * ca, 36.5 * sa, DAIS_TOP_Z + 2.2),
        ]
        add_tube_path_ue(bm, f_pts, [4.2, 3.6, 3.0, 2.4], segs=10, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=1.5)
        # Antique brass lion-paw foot cap resting flush on dais
        add_lathe_ue(bm, (37.0 * ca, 37.0 * sa, DAIS_TOP_Z), [(2.8, 0.0), (3.0, 1.8), (2.2, 3.6)], segs=10, mat_idx=3, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

    # 2) Seamless Polar-UV Sculpted Square-Over-Round Damask & Chantilly Lace Tablecloth!
    # Parameterized in (theta, s) -> directly mapped to T_HM_PTP_Tablecloth (0..1)^2 with ZERO seams!
    # At 0/90/180/270 deg (facing seated knees): hangs 15.5 cm (Z = 87.5 -> 72.0 cm, clears ALL knees Z<=68 cm!)
    # At 45/135/225/315 deg (between chairs): hangs gracefully 38 cm (Z = 87.5 -> 49.5 cm) w/ sculpted gold tassels!
    n_ang = 64
    n_rad = 18
    # Rings: 0..6 flat tabletop (r_uv = 0..0.292 -> R = 0..62.0 cm), 7..18 hanging draped skirt & corner shawls!
    top_rings, bot_rings, uv_rings = [], [], []
    v_top_c = bm.verts.new(ue_to_bl(0.0, 0.0, TABLE_TOP_Z))
    v_bot_c = bm.verts.new(ue_to_bl(0.0, 0.0, TABLE_TOP_Z - 1.2))

    for ri in range(1, n_rad + 1):
        row_t, row_b, row_uv = [], [], []
        for si in range(n_ang):
            ang = (si / float(n_ang)) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            # Superellipse UV radius at edge (aligned at 45 deg diagonal corners!)
            # Rotate UV angle by 45 deg so the 4 square cloth corners fall at 45/135/225/315 deg BETWEEN the 4 chairs!
            ang_sq = ang - math.pi * 0.25
            csq, ssq = math.cos(ang_sq), math.sin(ang_sq)
            denom = (abs(csq) ** 4 + abs(ssq) ** 4) ** 0.25
            r_uv_edge = 0.486 / max(0.5, denom)  # 0.486 at 0/90/180/270 -> 0.578 at 45/135/225/315!
            # Convert into actual UV space (unrotated so East +X tea stain aligns at u=0.705, v=0.50!)
            # Wait: our Tablecloth_BC lace superellipse has corners at 45/135/225/315 ALREADY (where |dx|=|dy|)!
            # Let's check! In Tablecloth_BC: dx=u-0.5, dy=v-0.5 -> corners are at 45/135/225/315 deg ALREADY!!
            # So NO rotation needed — 0/90/180/270 are the short mid-sides AND 45/135/225/315 are the long corners!
            denom_uv = (abs(ca) ** 4 + abs(sa) ** 4) ** 0.25
            r_uv_max = 0.484 / max(0.5, denom_uv)

            if ri <= 6:
                t_top = ri / 6.0
                r_cm = TABLE_R * t_top
                z_cm = TABLE_TOP_Z
                r_uv = 0.292 * t_top
                r_in = max(0.5, r_cm - 0.6)
                z_in = z_cm - 0.8
            else:
                sd = (ri - 6) / float(n_rad - 6)  # 0 at table rim -> 1 at scalloped lace bottom hem
                # Drop length is 15.5 cm facing chairs (0/90/180/270), sweeping up to 38.0 cm at diagonal corners!
                corner_w = abs(math.sin(ang * 2.0)) ** 1.35  # 0 at 0/90/180/270, 1 at 45/135/225/315!
                max_drop = lerp(15.5, 38.0, corner_w)
                # Graceful organic draping cloth folds (deeper toward hem & diagonal corners)
                fold = (
                    0.55 * math.sin(ang * 12.0 + 0.3)
                    + 0.30 * math.cos(ang * 20.0 - 0.8)
                    + 0.15 * math.sin(ang * 8.0 + 1.7)
                )
                fold_amp = (1.6 + 2.6 * corner_w) * (sd ** 1.25)
                # Round cleanly over the table rim for first 15% of drop, then drape gracefully
                rim_roll = smoothstep(0.0, 0.16, sd)
                r_cm = TABLE_R + 1.8 * math.sin(min(1.0, sd * 4.0) * math.pi * 0.5) + 2.2 * (sd ** 1.4) + fold_amp * fold
                z_cm = TABLE_TOP_Z - (1.4 * (1.0 - rim_roll) + max_drop * (sd ** 1.08)) - 0.85 * abs(math.sin(ang * 16.0)) * (sd ** 2)
                r_uv = lerp(0.292, r_uv_max, sd)
                r_in = r_cm - 0.9
                z_in = z_cm + 0.35

            row_t.append(bm.verts.new(ue_to_bl(r_cm * ca, r_cm * sa, z_cm)))
            row_b.append(bm.verts.new(ue_to_bl(r_in * ca, r_in * sa, z_in)))
            # Note: in PIL y=0 (top) is Blender V=1; our tea stain is at dx=+0.205, dy=-0.010 -> +X East!
            u_c = clamp01(0.5 + r_uv * ca)
            v_c = clamp01(0.5 - r_uv * sa)
            row_uv.append((u_c, v_c))
        top_rings.append(row_t)
        bot_rings.append(row_b)
        uv_rings.append(row_uv)

    # Center disk fan
    for si in range(n_ang):
        sn = (si + 1) % n_ang
        ft = bm.faces.new((v_top_c, top_rings[0][si], top_rings[0][sn]))
        ft.material_index = 1; ft.smooth = True
        for lp, uvc in zip(ft.loops, [(0.5, 0.5), uv_rings[0][si], uv_rings[0][sn]]):
            lp[uv_lay].uv = uvc
        ft[uv_tag] = 1
        fb = bm.faces.new((v_bot_c, bot_rings[0][sn], bot_rings[0][si]))
        fb.material_index = 1; fb.smooth = True
        for lp, uvc in zip(fb.loops, [(0.5, 0.5), uv_rings[0][sn], uv_rings[0][si]]):
            lp[uv_lay].uv = uvc
        fb[uv_tag] = 1

    # Concentric quads (top & inner underside)
    for ri in range(len(top_rings) - 1):
        for si in range(n_ang):
            sn = (si + 1) % n_ang
            ft = bm.faces.new((top_rings[ri][si], top_rings[ri + 1][si], top_rings[ri + 1][sn], top_rings[ri][sn]))
            ft.material_index = 1; ft.smooth = True
            for lp, uvc in zip(ft.loops, [uv_rings[ri][si], uv_rings[ri + 1][si], uv_rings[ri + 1][sn], uv_rings[ri][sn]]):
                lp[uv_lay].uv = uvc
            ft[uv_tag] = 1
            fb = bm.faces.new((bot_rings[ri][si], bot_rings[ri][sn], bot_rings[ri + 1][sn], bot_rings[ri + 1][si]))
            fb.material_index = 1; fb.smooth = True
            for lp, uvc in zip(fb.loops, [uv_rings[ri][si], uv_rings[ri][sn], uv_rings[ri + 1][sn], uv_rings[ri + 1][si]]):
                lp[uv_lay].uv = uvc
            fb[uv_tag] = 1

    # Close outer scalloped cloth hem seam
    for si in range(n_ang):
        sn = (si + 1) % n_ang
        fe = bm.faces.new((top_rings[-1][si], bot_rings[-1][si], bot_rings[-1][sn], top_rings[-1][sn]))
        fe.material_index = 1; fe.smooth = False
        for lp, uvc in zip(fe.loops, [uv_rings[-1][si], uv_rings[-1][si], uv_rings[-1][sn], uv_rings[-1][sn]]):
            lp[uv_lay].uv = uvc
        fe[uv_tag] = 1

    # 4 Sculpted Antique-Gold Corner Tassels hanging from the 4 diagonal shawl tips (45/135/225/315 deg)!
    for ci in range(4):
        ang = math.radians(ci * 90.0 + 45.0)
        tx, ty = 66.5 * math.cos(ang), 66.5 * math.sin(ang)
        tz = TABLE_TOP_Z - 39.0
        add_lathe_ue(bm, (tx, ty, tz), [(0.3, 1.8), (1.3, 0.2), (1.0, -1.0), (1.75, -5.0), (1.2, -7.2), (0.3, -8.0)], segs=10, mat_idx=3, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

    # 3) Embroidered Oxblood Velvet Gold-Filigree Table Runner (drapes cleanly +2.2 cm outside cloth rim folds -> ZERO poke-through!)
    n_run = 40
    run_w = 27.0
    run_top, run_bot = [], []
    for k in range(n_run + 1):
        t = k / float(n_run)  # 0 (West end) -> 1 (East end)
        s = (t - 0.5) * 2.0   # -1..+1
        if abs(s) <= 0.76:
            x_r = (s / 0.76) * (TABLE_R + 1.0)
            z_r = TABLE_TOP_Z + 0.44
        else:
            drop_t = (abs(s) - 0.76) / 0.24  # 0..1 hanging drop
            sign = 1.0 if s > 0 else -1.0
            # Curve cleanly over rim outside maximum cloth fold amplitude (+2.6 cm margin)
            x_r = sign * (TABLE_R + 2.4 + 3.8 * (drop_t ** 1.15))
            z_r = TABLE_TOP_Z + 0.35 - 15.2 * (drop_t ** 1.06)
        p_t0 = bm.verts.new(ue_to_bl(x_r, -run_w * 0.5, z_r))
        p_t1 = bm.verts.new(ue_to_bl(x_r,  run_w * 0.5, z_r))
        p_b0 = bm.verts.new(ue_to_bl(x_r, -run_w * 0.5, z_r - 0.45))
        p_b1 = bm.verts.new(ue_to_bl(x_r,  run_w * 0.5, z_r - 0.45))
        run_top.append((p_t0, p_t1, t))
        run_bot.append((p_b0, p_b1, t))
    for k in range(n_run):
        a0, a1, u0 = run_top[k]
        b0, b1, u1 = run_top[k + 1]
        # Top runner face (Blender UV V in [0.01, 0.27] = PIL bottom 28% embroidered gold runner!)
        f = bm.faces.new((a0, b0, b1, a1))
        f.material_index = 2; f.smooth = True
        for lp, uvc in zip(f.loops, [(u0 * 1.4, 0.012), (u1 * 1.4, 0.012), (u1 * 1.4, 0.268), (u0 * 1.4, 0.268)]):
            lp[uv_lay].uv = uvc
        f[uv_tag] = 1
        # Underside & sides
        c0, c1, _ = run_bot[k]; d0, d1, _ = run_bot[k + 1]
        for qv in ((c0, c1, d1, d0), (a0, c0, d0, b0), (a1, b1, d1, c1)):
            fs = bm.faces.new(qv)
            fs.material_index = 2; fs.smooth = False
            for lp in fs.loops: lp[uv_lay].uv = (u0, 0.14)
            fs[uv_tag] = 1
    # Gold tassels along East & West runner drops (5 per end)
    for sx in (-1.0, 1.0):
        for ty in (-11.0, -5.5, 0.0, 5.5, 11.0):
            add_lathe_ue(bm, (sx * (TABLE_R + 6.2), ty, TABLE_TOP_Z - 14.8), [(0.3, 0.8), (1.0, -0.2), (1.35, -3.5), (0.35, -5.2)], segs=8, mat_idx=3, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

    # 4) 4 Matching-Height Victorian Gothic Cameo-Back Salon Chairs!
    for gs in GUEST_SPECS:
        add_victorian_cameo_chair_ue(
            bm, uv_lay, uv_tag,
            center_ue=(gs["chair_xy"][0], gs["chair_xy"][1], DAIS_TOP_Z),
            face_yaw_deg=gs["face_yaw_deg"],
            back_offset_cm=gs["chair_back_offset_cm"],
            wood_mat=0, velvet_mat=2, brass_mat=3,
        )
    # 4th Empty Hero Chair (East +X, invitingly pulled back for the player, exposing full tufted velvet craftsmanship!)
    add_victorian_cameo_chair_ue(
        bm, uv_lay, uv_tag,
        center_ue=(115.0, -4.0, DAIS_TOP_Z),
        face_yaw_deg=194.0,
        back_offset_cm=21.5,
        wood_mat=0, velvet_mat=2, brass_mat=3,
    )

    # 5) Hero Close-Up Intimate Victorian Lady's Handheld Lace Parasol leaning beside Guest 1 (Duchess)!
    add_ladys_handheld_parasol_ue(bm, uv_lay, uv_tag, canopy_mat=4, wood_mat=0, brass_mat=3, velvet_mat=2)

    mats = ["CarvedWood", "Tablecloth", "TuftedVelvet", "TeaServiceAtlas", "ParasolCanopy"]
    return finalize_bmesh_object(bm, "SM_HM_PTP_BanquetTableAndChairs", mats, uv_lay, uv_tag, FBX_DIR / "SM_HM_PTP_BanquetTableAndChairs.fbx")


# ---------------------------------------------------------------------------
# Mesh 3: SM_HM_PTP_TeaServiceIntact (Real Explicit Quadrant UVs + 3 Offline LODs!)
# ---------------------------------------------------------------------------
def add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, pos_ue, handle_yaw_deg, atlas_mat, tea_mat, is_hero=False):
    x, y, z = pos_ue
    sc = 1.18 if is_hero else 1.0
    # Hollow recessed bone-china saucer (BL porcelain quadrant!)
    add_lathe_ue(bm, (x, y, z), [(4.4, 0.0), (6.4, 0.45), (9.4, 1.9), (9.1, 2.25), (6.0, 1.05), (4.2, 0.85), (0.3, 0.85)], segs=28, mat_idx=atlas_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="porcelain")
    # Open gold lip torus on saucer (TR brass quadrant!)
    add_lathe_ue(bm, (x, y, z), [(9.20, 1.85), (9.55, 2.15), (9.22, 2.35), (8.92, 2.08)], segs=28, mat_idx=atlas_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    # Hollow bone-china footed teacup (V mapped top-to-bottom so gold-rose frieze sits cleanly right below upper cup lip!)
    add_lathe_ue(
        bm, (x, y, z + 0.85),
        [
            (2.8 * sc, 0.0), (3.1 * sc, 0.9 * sc), (2.4 * sc, 1.5 * sc),
            (4.7 * sc, 3.6 * sc), (5.7 * sc, 6.4 * sc), (6.3 * sc, 7.9 * sc),
            (5.75 * sc, 8.0 * sc), (5.15 * sc, 6.4 * sc), (4.1 * sc, 3.2 * sc),
            (2.2 * sc, 1.9 * sc), (0.25, 1.85 * sc),
        ],
        segs=28, mat_idx=atlas_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="porcelain", uv_v_flip=False,
    )
    # Open gold lip ring encircling cup mouth
    add_lathe_ue(bm, (x, y, z + 0.85), [(6.15 * sc, 7.55 * sc), (6.42 * sc, 7.95 * sc), (6.05 * sc, 8.15 * sc), (5.72 * sc, 7.90 * sc)], segs=28, mat_idx=atlas_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    # Gleaming blood-ruby midnight tea surface inside hollow cup!
    add_lathe_ue(bm, (x, y, z + 0.85), [(4.4 * sc, 5.8 * sc), (5.32 * sc, 6.85 * sc), (0.15, 6.95 * sc)], segs=24, mat_idx=tea_mat, smooth=True)
    # Scrolled gold ear handle
    hr = math.radians(handle_yaw_deg)
    ch, sh = math.cos(hr), math.sin(hr)
    h_pts = [(x + lx * ch, y + lx * sh, z + 0.85 + lz) for lx, lz in ((5.4 * sc, 7.1 * sc), (8.2 * sc, 7.4 * sc), (9.0 * sc, 5.2 * sc), (7.6 * sc, 3.2 * sc), (4.6 * sc, 2.8 * sc))]
    add_tube_path_ue(bm, h_pts, [0.50 * sc] * len(h_pts), segs=8, mat_idx=atlas_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    # Silver teaspoon on saucer
    sr = math.radians(handle_yaw_deg + 125.0)
    cs, ss = math.cos(sr), math.sin(sr)
    add_beam_ue(bm, (x + 6.4 * cs - 5.2 * ss, y + 6.4 * ss + 5.2 * cs, z + 1.9), (x + 6.4 * cs + 5.6 * ss, y + 6.4 * ss - 5.6 * cs, z + 2.35), 0.95, 0.42, mat_idx=atlas_mat, bevel_cm=0.1, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver")


def build_tea_service_intact() -> tuple[bpy.types.Object, dict]:
    # Slots:
    #   0 = TeaServiceAtlas  (M_HM_PTP_TeaServiceAtlas — 2K 4-Quadrant PBR: Silver, Brass, Bone-China/Beeswax, 00:00 Watch Dial!)
    #   1 = CrimsonTea       (M_HM_PTP_CrimsonTea)
    #   2 = TuftedVelvet     (M_HM_PTP_TuftedVelvet — dark cocoa berry tart crusts)
    #   3 = CandleWick       (MI_HM_LHW_CandleWick)
    #   4 = ForgedGothicIron (M_HM_V8_ForgedGothicIron — crisp 3D watch hands & bell base)
    bm, uv_lay, uv_tag = new_bm_with_layers()
    z0 = TABLE_TOP_Z + 0.55

    # 1) Ornate 3-Tier Chased Sterling Silver Pastry Stand (X=-8, Y=+8)
    sx, sy = -8.0, 8.0
    add_lathe_ue(
        bm, (sx, sy, z0),
        [
            (12.5, 0.0), (11.8, 2.0), (5.2, 5.2), (2.5, 11.5), (2.1, 15.0),
            (20.5, 15.6), (21.0, 17.2), (19.6, 17.5), (2.8, 16.5),
            (2.1, 24.0), (2.4, 30.6),
            (15.2, 31.1), (15.7, 32.6), (14.4, 32.9), (2.4, 32.0),
            (1.7, 40.0), (1.9, 45.2),
            (10.2, 45.6), (10.6, 46.8), (9.5, 47.0), (1.9, 46.2),
            (1.4, 50.6), (3.1, 53.2), (0.7, 56.2),
        ],
        segs=28, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver",
    )
    for tr, tz in ((20.9, 17.2), (15.6, 32.6), (10.5, 46.8)):
        add_lathe_ue(bm, (sx, sy, z0), [(tr - 0.3, tz - 0.25), (tr + 0.45, tz + 0.15), (tr + 0.1, tz + 0.55), (tr - 0.45, tz + 0.2)], segs=28, mat_idx=0, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    for tier_z, tier_r, cnt in ((16.8, 12.6, 6), (32.2, 9.0, 4), (46.4, 4.8, 3)):
        for pi in range(cnt):
            ang = (pi / float(cnt)) * math.tau + tier_z * 0.12
            px, py = sx + tier_r * math.cos(ang), sy + tier_r * math.sin(ang)
            add_lathe_ue(bm, (px, py, z0 + tier_z), [(2.5, 0.0), (3.0, 1.4), (2.9, 2.3), (2.3, 2.5)], segs=16, mat_idx=(2 if pi % 2 == 0 else 0), smooth=True, flute_amp_cm=0.14, flute_freq=10, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad=("porcelain" if pi % 2 else None))
            add_lathe_ue(bm, (px, py, z0 + tier_z + 2.3), [(2.1, 0.0), (1.7, 0.65), (0.4, 0.95)], segs=12, mat_idx=1, smooth=True)

    # 2) Hero Chased Victorian Sterling Silver Goose-Neck Teapot (X=-17, Y=-23)
    tx, ty = -17.0, -23.0
    add_lathe_ue(bm, (tx, ty, z0), [(13.0, 0.0), (14.2, 1.0), (13.0, 1.3)], segs=28, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver")
    add_lathe_ue(
        bm, (tx, ty, z0 + 1.0),
        [(6.8, 0.0), (5.8, 2.2), (9.8, 6.2), (12.0, 11.2), (11.6, 15.0), (8.6, 19.2), (6.4, 21.2), (7.4, 22.0), (6.2, 24.4), (2.8, 26.6), (3.6, 28.4), (0.9, 30.6)],
        segs=28, mat_idx=0, smooth=True, flute_amp_cm=0.35, flute_freq=12, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver",
    )
    add_lathe_ue(bm, (tx, ty, z0 + 1.0), [(11.8, 12.6), (12.4, 13.6), (12.0, 14.6), (11.5, 13.6)], segs=28, mat_idx=0, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    sp_ang = math.radians(28.0)
    cs, ss = math.cos(sp_ang), math.sin(sp_ang)
    spout_pts = [(tx + d * cs, ty + d * ss, z0 + zh) for d, zh in ((9.2, 8.5), (14.5, 10.5), (17.8, 16.5), (20.5, 22.4), (23.2, 23.6))]
    add_tube_path_ue(bm, spout_pts, [2.7, 2.1, 1.65, 1.3, 1.05], segs=12, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver")
    hdl_pts = [(tx - d * cs, ty - d * ss, z0 + zh) for d, zh in ((8.6, 19.6), (15.8, 20.2), (18.6, 14.8), (16.5, 8.6), (10.4, 7.4))]
    add_tube_path_ue(bm, hdl_pts, [1.25, 1.35, 1.25, 1.15, 1.1], segs=10, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

    # 3) 4 Hollow Bone-China Teacups w/ Ruby Crimson Tea (aligned right in front of each guest & East 4th player seat!)
    add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, (  4.0,  44.0, z0),  15.0, atlas_mat=0, tea_mat=1, is_hero=False)
    add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, (-44.0,   4.0, z0), -75.0, atlas_mat=0, tea_mat=1, is_hero=False)
    add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, (  4.0, -44.0, z0), 165.0, atlas_mat=0, tea_mat=1, is_hero=False)
    add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, ( 44.0,  -2.0, z0), -55.0, atlas_mat=0, tea_mat=1, is_hero=True)

    # 4) Hero Prop #2: Smooth 32-Seg Hand-Engraved Antique Brass Victorian Calling Bell (X=+40, Y=+19)
    bx, by = 40.0, 19.0
    add_lathe_ue(bm, (bx, by, z0), [(6.8, 0.0), (7.1, 0.7), (6.6, 1.3), (5.6, 1.5)], segs=32, mat_idx=4, smooth=True)
    add_lathe_ue(
        bm, (bx, by, z0 + 1.3),
        [(6.4, 0.0), (6.5, 0.5), (5.8, 1.4), (5.1, 2.8), (4.6, 4.4), (3.7, 5.8), (2.2, 6.8), (1.1, 7.6), (1.7, 8.3), (1.0, 9.2), (1.6, 10.8), (2.1, 12.2), (1.5, 13.4), (0.4, 14.3)],
        segs=32, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass",
    )

    # 5) Hero Prop #3: Open Engraved Gold Pocket Watch w/ Crisp Printed 00:00 Roman-Numeral Enamel Dial (X=+42, Y=-20)
    wx, wy = 42.0, -20.0
    add_lathe_ue(bm, (wx, wy, z0), [(5.8, 0.0), (6.6, 0.8), (6.6, 1.8), (6.1, 2.0)], segs=32, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    # Crisp Circular Enamel Dial Plate mapped 1:1 to BR Watch Dial quadrant (XII aligned straight to -X hinge!)
    R_dial = 5.65
    v_dc = bm.verts.new(ue_to_bl(wx, wy, z0 + 2.15))
    d_ring = []
    d_uvs = []
    for s in range(32):
        ang = (s / 32.0) * math.tau
        px = wx + R_dial * math.cos(ang)
        py = wy + R_dial * math.sin(ang)
        d_ring.append(bm.verts.new(ue_to_bl(px, py, z0 + 2.15)))
        # Player views from +X looking toward -X: -X = 12 o'clock (PIL top v_d=0.035), +Y = right (3 o'clock u_d=0.965 -> clockwise!)
        u_d = 0.5 + 0.465 * math.sin(ang)
        v_d = 0.5 + 0.465 * math.cos(ang)
        d_uvs.append(map_quadrant_uv(u_d, v_d, "watch_dial"))
    uv_dc = map_quadrant_uv(0.5, 0.5, "watch_dial")
    for s in range(32):
        sn = (s + 1) % 32
        f = bm.faces.new((v_dc, d_ring[s], d_ring[sn]))
        f.material_index = 0; f.smooth = True
        for lp, uvc in zip(f.loops, [uv_dc, d_uvs[s], d_uvs[sn]]):
            lp[uv_lay].uv = uvc
        f[uv_tag] = 1
    # Open gold outer bezel rim framing the enamel dial cleanly
    add_lathe_ue(bm, (wx, wy, z0 + 2.18), [(5.45, -0.25), (6.65, -0.20), (6.55, 0.48), (5.55, 0.45)], segs=32, mat_idx=0, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    # Crisp 3D Black-Iron Clock Hands hovering 2mm above enamel face pointing straight to XII (00:00 Midnight!)
    add_lathe_ue(bm, (wx, wy, z0 + 2.15), [(0.52, 0.0), (0.42, 0.55)], segs=12, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    add_beam_ue(bm, (wx + 0.6, wy, z0 + 2.40), (wx - 4.2, wy + 0.10, z0 + 2.40), 0.32, 0.16, mat_idx=4, bevel_cm=0.0)
    add_beam_ue(bm, (wx + 0.4, wy, z0 + 2.52), (wx - 2.9, wy - 0.16, z0 + 2.52), 0.46, 0.16, mat_idx=4, bevel_cm=0.0)
    # Winding crown, hinged open gold hunter lid & draped beaded gold watch chain!
    add_cylinder_ue(bm, (wx - 6.4, wy, z0 + 1.2), (wx - 8.2, wy, z0 + 1.2), 0.85, 1.05, segs=12, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    add_lathe_ue(bm, (wx - 7.8, wy, z0 + 7.2), [(5.9, -0.35), (6.5, 0.2), (5.8, 0.75), (3.5, 1.15), (0.4, 1.3)], segs=28, mat_idx=0, smooth=True, rot_pyr_deg=(-74.0, 0.0, 0.0), uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    ch_pts = []
    for k in range(19):
        t = k / 18.0
        ang = t * math.pi * 1.48 - 0.25
        rad = 7.4 + 4.2 * math.sin(t * math.pi * 0.85) + 2.4 * t
        px, py = wx + rad * math.cos(ang), wy - 3.4 + rad * math.sin(ang)
        ch_pts.append((px, py, z0 + 0.45))
        if k % 2 == 0:
            add_lathe_ue(bm, (px, py, z0 + 0.05), [(0.45, 0.0), (0.68, 0.42), (0.45, 0.82)], segs=8, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")
    add_tube_path_ue(bm, ch_pts, [0.36] * len(ch_pts), segs=6, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass")

    # 6) 6 Levitating Dripping Honey-Beeswax Candles (mapped to BL Beeswax PBR strip -> ZERO world-Z blackening!)
    wick_coords = []
    for ci, (cx, cy, zb, h_cm, r_cm, tp, tr) in enumerate(FLOATING_CANDLES):
        add_lathe_ue(
            bm, (cx, cy, zb),
            [(r_cm * 0.25, -4.0), (r_cm * 0.72, -1.5), (r_cm * 1.08, 0.5), (r_cm * 0.96, h_cm * 0.5), (r_cm * 1.04, h_cm - 1.2), (r_cm * 0.84, h_cm), (r_cm * 0.52, h_cm - 1.4)],
            segs=16, mat_idx=0, smooth=True, rot_pyr_deg=(tp, 0.0, tr), flute_amp_cm=0.24, flute_freq=5,
            uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="beeswax",
        )
        for d_ang, d_len in ((0.6 + ci * 1.1, 8.2), (2.8 + ci * 0.9, 5.6), (4.9 + ci * 1.3, 4.0)):
            add_cylinder_ue(bm, (cx + r_cm * 0.98 * math.cos(d_ang), cy + r_cm * 0.98 * math.sin(d_ang), zb + h_cm - 1.2), (cx + r_cm * 1.08 * math.cos(d_ang), cy + r_cm * 1.08 * math.sin(d_ang), zb + h_cm - 1.2 - d_len), 0.74, 0.45, segs=8, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="beeswax")
        z_wick_top = zb + h_cm + 2.0
        add_cylinder_ue(bm, (cx, cy, zb + h_cm - 1.3), (cx, cy, z_wick_top), 0.34, 0.22, segs=6, mat_idx=3, smooth=False)
        wick_coords.append([round(cx, 2), round(cy, 2), round(z_wick_top + 0.6, 2)])

    mats = ["TeaServiceAtlas", "CrimsonTea", "TuftedVelvet", "CandleWick", "ForgedGothicIron"]
    obj, info = finalize_bmesh_object(bm, "SM_HM_PTP_TeaServiceIntact", mats, uv_lay, uv_tag, FBX_DIR / "SM_HM_PTP_TeaServiceIntact.fbx")
    info["lods"] = export_offline_lods(obj, "SM_HM_PTP_TeaServiceIntact", ratios=(0.52, 0.26))
    info["candle_flame_anchors_ue_cm"] = wick_coords
    return obj, info


# ---------------------------------------------------------------------------
# Mesh 3B & 3C: Sculpted WPO-Flickering Candle Flames & Rising Crimson-Ivory Tea Steam
# ---------------------------------------------------------------------------
def build_candle_flames(wick_coords: list[list[float]]) -> tuple[bpy.types.Object, dict]:
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    for ci, (wx, wy, wz) in enumerate(wick_coords):
        phase = (ci * 0.173 + 0.09) % 1.0
        flame_h = 8.2 + (ci % 3) * 0.6
        flame_r = 1.95 + (ci % 2) * 0.22
        profile = [(0.00, 0.25), (0.12, 0.82), (0.28, 1.00), (0.48, 0.86), (0.68, 0.56), (0.86, 0.26), (1.00, 0.05)]
        segs = 12
        rings = []
        for t, rm in profile:
            ring = []
            for s in range(segs):
                ang = (s / float(segs)) * math.tau
                rr = flame_r * rm
                ring.append((bm.verts.new(ue_to_bl(wx + rr * math.cos(ang), wy + rr * math.sin(ang), wz + t * flame_h)), t, s / float(segs)))
            rings.append(ring)
        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((r0[s][0], r0[sn][0], r1[sn][0], r1[s][0]))
                f.material_index = 0; f.smooth = True
                for lp, (_, tv, uvx) in zip(f.loops, (r0[s], r0[sn], r1[sn], r1[s])):
                    lp[uv_lay].uv = (uvx, tv)
                    lp[col_lay] = (tv, phase, 1.0, 1.0)
        f_top = bm.faces.new([v for v, _, _ in rings[-1]])
        f_top.material_index = 0; f_top.smooth = True
        for lp in f_top.loops:
            lp[uv_lay].uv = (0.5, 1.0)
            lp[col_lay] = (1.0, phase, 1.0, 1.0)
    return finalize_bmesh_object(bm, "SM_HM_PTP_CandleFlames", ["CandleFlame"], uv_lay, None, FBX_DIR / "SM_HM_PTP_CandleFlames.fbx", keep_vc=True)


def build_tea_steam() -> tuple[bpy.types.Object, dict]:
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    cx, cy, z0 = 44.0, -2.0, TABLE_TOP_Z + 10.2
    for wi, yaw_deg in enumerate((18.0, 78.0, 138.0)):
        yr = math.radians(yaw_deg)
        cy_m, sy_m = math.cos(yr), math.sin(yr)
        n_v = 10
        rows = []
        for iv in range(n_v + 1):
            t = iv / float(n_v)
            w = lerp(3.8, 12.5, t ** 0.85)
            z = z0 + t * 52.0
            sway = math.sin(t * math.pi * 1.6 + wi * 2.1) * 3.2 * t
            p0 = ue_to_bl(cx + sway * cy_m - w * sy_m, cy + sway * sy_m + w * cy_m, z)
            p1 = ue_to_bl(cx + sway * cy_m + w * sy_m, cy + sway * sy_m - w * cy_m, z)
            rows.append((bm.verts.new(p0), bm.verts.new(p1), t))
        for iv in range(n_v):
            a0, a1, t0 = rows[iv]; b0, b1, t1 = rows[iv + 1]
            f = bm.faces.new((a0, a1, b1, b0))
            f.material_index = 0; f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(0.0, t0), (1.0, t0), (1.0, t1), (0.0, t1)]):
                lp[uv_lay].uv = (uu, vv)
                lp[col_lay] = (vv, wi * 0.31 + 0.12, 1.0, 1.0)
    return finalize_bmesh_object(bm, "SM_HM_PTP_TeaSteam", ["TeaSteam"], uv_lay, None, FBX_DIR / "SM_HM_PTP_TeaSteam.fbx", keep_vc=True)


# ---------------------------------------------------------------------------
# Meshes 4 & 5A/B/C: 3 User Meshy Hero Dolls — Cleaned, Seated, Surgically Split!
#   - SM_HM_PTP_GuestBodies (Nanite=True, combined 3-slot static seated bodies!)
#   - SM_HM_PTP_GuestHead_{Matron,Lady,Baron} (Non-Nanite 3-LOD swivel heads, pivot=(0,0,0), faces +X!)
# ---------------------------------------------------------------------------
def process_meshy_guests() -> tuple[bpy.types.Object, list[bpy.types.Object], dict]:
    body_objs = []
    head_objs = []
    head_metas = []
    neck_pivots = []

    for gs in GUEST_SPECS:
        role = gs["role"]
        stem = gs["stem"]
        sc   = gs["scale"]
        glb  = RAW_MESHY_DIR / f"Meshy_AI_{stem}_20261226_texture_remesh_quad.glb"
        mat_name = f"Guest{role}"
        mat_guest = get_or_build_preview_material(mat_name)
        mat_void  = get_or_build_preview_material("NeckVoid")

        # Import GLB into isolated temp objects
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        added = [o for o in bpy.context.scene.objects if o not in before]
        mesh_objs = [o for o in added if o.type == "MESH"]
        for o in added:
            if o.type != "MESH":
                bpy.data.objects.remove(o, do_unlink=True)
        raw_obj = mesh_objs[0]
        bpy.context.view_layer.update()

        # Bake world matrix & normalize to UE-cm-aligned Blender meters:
        # Raw GLB faces -Y, floor at zmin. Let's first bake raw_obj into a clean local frame:
        #   - Floor at Z = 0
        #   - Scale by `sc`
        #   - Keep raw local (-Y forward, +Y back) during clean surgical neck cut!
        me_raw = raw_obj.data
        M_raw = raw_obj.matrix_world.copy()
        raw_obj.matrix_world = Matrix.Identity(4)

        bm_src = bmesh.new()
        bm_src.from_mesh(me_raw)
        for v in bm_src.verts:
            v.co = M_raw @ v.co
        zmin = min(v.co.z for v in bm_src.verts)
        for v in bm_src.verts:
            v.co = Vector((v.co.x * sc, v.co.y * sc, (v.co.z - zmin) * sc))
        bm_src.faces.ensure_lookup_table()
        bm_src.verts.ensure_lookup_table()

        # Clean micro-debris shells ONLY (< 60 faces on welded connectivity graph) — preserves UV seams 100%!
        bm_chk = bm_src.copy()
        bmesh.ops.remove_doubles(bm_chk, verts=bm_chk.verts[:], dist=0.0003)
        bm_chk.faces.ensure_lookup_table()
        # Use spatial hash of face centers to identify faces belonging to micro shells
        seen_c = set()
        micro_centers = []
        for f in bm_chk.faces:
            if f in seen_c: continue
            st = [f]; isl = []; seen_c.add(f)
            while st:
                cur = st.pop(); isl.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf not in seen_c:
                            seen_c.add(nf); st.append(nf)
            if len(isl) < 60:
                for fc in isl:
                    micro_centers.append(fc.calc_center_median().copy())
        bm_chk.free()

        if micro_centers:
            del_faces = []
            for f in bm_src.faces:
                fc = f.calc_center_median()
                for mc in micro_centers:
                    if (fc - mc).length < 0.002:
                        del_faces.append(f)
                        break
            if del_faces:
                bmesh.ops.delete(bm_src, geom=del_faces, context="FACES")
                print(f"[PTP_MESHY] {role}: removed {len(del_faces)} micro-debris faces", flush=True)

        # Classify every face into HEAD vs BODY (in scaled meters, floor=0, facing -Y, back=+Y)!
        yc_neck = gs["neck_pivot_y_local_cm"] * 0.01
        mode = gs["neck_cut_mode"]

        def is_head_pt(p: Vector) -> bool:
            z_cm = p.z * 100.0
            y_cm = p.y * 100.0
            x_cm = p.x * 100.0
            if mode == "cylinder":
                # Matron: full face/chin/jawline + bare porcelain neck inside the open V-bowl of her standing lace ruff!
                # Side ruff wings (|x|>8.2, z<127.6) and rear nape ruff (y>24.2, z<127.6) remain stationary on body!
                if z_cm >= 127.6:
                    return True
                if z_cm >= 119.8 and abs(x_cm) <= 8.2 and y_cm <= 24.2:
                    return True
                return False
            elif mode == "baron_collar":
                # Baron: sloped starched shirt-collar plane cleanly below jaw & above cravat
                z_cut = gs["neck_z_plane_cm"] + gs["neck_plane_slope_y"] * (y_cm - gs["neck_pivot_y_local_cm"])
                return z_cm >= z_cut
            else:
                # Lady: sloped bare porcelain neck cleanly above lace collar & brooch
                z_cut = gs["neck_z_plane_cm"] + gs["neck_plane_slope_y"] * (y_cm - gs["neck_pivot_y_local_cm"])
                return z_cm >= z_cut

        # Build separate HEAD and BODY BMesh copies preserving 100% original Meshy UVs!
        bm_body = bm_src.copy()
        bm_head = bm_src.copy()
        bm_src.free()

        body_del = [f for f in bm_body.faces if is_head_pt(f.calc_center_median())]
        head_del = [f for f in bm_head.faces if not is_head_pt(f.calc_center_median())]
        bmesh.ops.delete(bm_body, geom=body_del, context="FACES")
        bmesh.ops.delete(bm_head, geom=head_del, context="FACES")

        # For Baron: cleanly remove thin floating lower monocle-wire tip left on body side (x < -4.5, y < 12, z > 113)
        # AND trim any disconnected lower wire dangle hanging below collar on head so head-turn looks 100% clean!
        if role == "Baron":
            stub_b = [f for f in bm_body.faces if f.calc_center_median().z * 100.0 > 113.0 and f.calc_center_median().x * 100.0 < -4.5 and f.calc_center_median().y * 100.0 < 12.5]
            if stub_b:
                bmesh.ops.delete(bm_body, geom=stub_b, context="FACES")
            # Remove tiny disconnected wire fragments on head after cut (keep largest connected head shell!)
            bm_h_chk = bm_head.copy()
            bmesh.ops.remove_doubles(bm_h_chk, verts=bm_h_chk.verts[:], dist=0.0005)
            bm_h_chk.faces.ensure_lookup_table()
            seen_h = set()
            h_islands = []
            for f in bm_h_chk.faces:
                if f in seen_h: continue
                st = [f]; isl = []; seen_h.add(f)
                while st:
                    cur = st.pop(); isl.append(cur)
                    for e in cur.edges:
                        for nf in e.link_faces:
                            if nf not in seen_h:
                                seen_h.add(nf); st.append(nf)
                h_islands.append(isl)
            h_islands.sort(key=len, reverse=True)
            small_h_pts = [fc.calc_center_median().copy() for isl in h_islands[1:] if len(isl) < 400 for fc in isl]
            bm_h_chk.free()
            if small_h_pts:
                del_h = [f for f in bm_head.faces if any((f.calc_center_median() - sp).length < 0.003 for sp in small_h_pts)]
                if del_h:
                    bmesh.ops.delete(bm_head, geom=del_h, context="FACES")

        # Sample a representative porcelain UV from the neck cut boundary vertices so the ball-joint cap matches skin tone!
        uv_h = bm_head.loops.layers.uv.verify()
        sample_uv = Vector((0.5, 0.5))
        for f in bm_head.faces:
            c = f.calc_center_median()
            if abs(c.z * 100.0 - gs["neck_pivot_z_cm"]) < 2.2 and abs(c.x * 100.0) < 4.5:
                sample_uv = f.loops[0][uv_h].uv.copy()
                break

        # Add smooth porcelain ball-joint neck sphere plug at head base (seated cleanly inside collar, 0mm side-profile gap!)
        piv_local_m = Vector((0.0, yc_neck, gs["neck_pivot_z_cm"] * 0.01))
        ball_r = 0.052 if role == "Baron" else 0.046
        res_ball = bmesh.ops.create_uvsphere(bm_head, u_segments=16, v_segments=10, radius=ball_r, matrix=Matrix.Translation(piv_local_m + Vector((0.0, 0.0, -0.006))))
        ball_faces = list({f for v in res_ball["verts"] for f in v.link_faces})
        for f in ball_faces:
            f.material_index = 0
            f.smooth = True
            for lp in f.loops:
                lp[uv_h].uv = sample_uv

        # Add dark collar cavity shadow cap on body neck opening (prevents hollow peek-through from any angle!)
        uv_b = bm_body.loops.layers.uv.verify()
        res_plug = bmesh.ops.create_uvsphere(bm_body, u_segments=14, v_segments=8, radius=0.048, matrix=Matrix.Translation(piv_local_m + Vector((0.0, 0.0, -0.022))))
        plug_faces = list({f for v in res_plug["verts"] for f in v.link_faces})
        for f in plug_faces:
            f.material_index = 0
            f.smooth = True
            for lp in f.loops:
                lp[uv_b].uv = sample_uv

        # ---- Transform HEAD to local swivel space: pivot=(0,0,0), faces UE +X (Blender +X)! ----
        # Currently GLB faces Blender -Y -> rotate +90 deg around Z so -Y maps to +X!
        rot_to_posX = Matrix.Rotation(math.radians(90.0), 4, "Z")
        for v in bm_head.verts:
            v.co = rot_to_posX @ (v.co - piv_local_m)
        bm_head.normal_update()

        head_name = f"SM_HM_PTP_GuestHead_{role}"
        me_h = bpy.data.meshes.new(head_name)
        bm_head.to_mesh(me_h)
        bm_head.free()
        me_h.materials.append(mat_guest)
        me_h.update()

        obj_h = bpy.data.objects.new(head_name, me_h)
        bpy.context.collection.objects.link(obj_h)
        # Gentle clean decimation for crisp ~20k tri LOD0 head (preserving UVs!)
        bpy.ops.object.select_all(action="DESELECT")
        obj_h.select_set(True)
        bpy.context.view_layer.objects.active = obj_h
        me_h.calc_loop_triangles()
        if len(me_h.loop_triangles) > 22000:
            mod = obj_h.modifiers.new("DecimHead", "DECIMATE")
            mod.ratio = 20000.0 / float(len(me_h.loop_triangles))
            mod.use_collapse_triangulate = True
            try:
                mod.delimit = {"UV"}
            except Exception:
                pass
            bpy.ops.object.modifier_apply(modifier=mod.name)

        h_info = export_obj_to_fbx(obj_h, FBX_DIR / f"{head_name}.fbx", linear_vc=True)
        h_info["lods"] = export_offline_lods(obj_h, head_name, ratios=(0.48, 0.22))
        head_metas.append(h_info)
        head_objs.append(obj_h)

        # ---- Transform BODY to exact seated world position on its chair! ----
        # Shift seat center (0, y_seat_cm, 0) to origin -> rotate -Y to +X -> rotate to face_yaw_deg -> translate to chair_xy + DAIS_TOP_Z!
        # In UE: yaw = face_yaw_deg -> in Blender Z rotation = -face_yaw_deg (since Blender Y = -UE Y)!
        seat_shift = Vector((0.0, gs["y_seat_cm"] * 0.01, 0.0))
        rot_seat_bl = Matrix.Rotation(math.radians(-gs["face_yaw_deg"]), 4, "Z") @ rot_to_posX
        trans_seat_bl = Matrix.Translation(ue_to_bl(gs["chair_xy"][0], gs["chair_xy"][1], DAIS_TOP_Z))
        M_seat = trans_seat_bl @ rot_seat_bl

        for v in bm_body.verts:
            v.co = M_seat @ (v.co - seat_shift)
        bm_body.normal_update()

        # Compute exact world UE neck pivot coordinate for C++ PtpGuestHeadComps!
        piv_world_bl = M_seat @ (piv_local_m - seat_shift)
        piv_world_ue = bl_to_ue(piv_world_bl)
        neck_pivots.append({
            "idx": gs["idx"],
            "seat": gs["seat"],
            "role": role,
            "head_asset": head_name,
            "pos_ue_cm": [round(piv_world_ue[0], 2), round(piv_world_ue[1], 2), round(piv_world_ue[2], 2)],
            "idle_yaw_deg": gs["face_yaw_deg"],
        })

        # Create temp body object, decimate cleanly to ~58k tris (Nanite hero quality w/ sharp folds & fingers!), then join!
        me_b = bpy.data.meshes.new(f"TmpBody_{role}")
        bm_body.to_mesh(me_b)
        bm_body.free()
        me_b.materials.append(mat_guest)
        me_b.update()
        obj_b = bpy.data.objects.new(f"TmpBody_{role}", me_b)
        bpy.context.collection.objects.link(obj_b)

        bpy.ops.object.select_all(action="DESELECT")
        obj_b.select_set(True)
        bpy.context.view_layer.objects.active = obj_b
        me_b.calc_loop_triangles()
        if len(me_b.loop_triangles) > 60000:
            mod = obj_b.modifiers.new("DecimBody", "DECIMATE")
            mod.ratio = 56000.0 / float(len(me_b.loop_triangles))
            mod.use_collapse_triangulate = True
            try:
                mod.delimit = {"UV"}
            except Exception:
                pass
            bpy.ops.object.modifier_apply(modifier=mod.name)

        body_objs.append(obj_b)
        bpy.data.objects.remove(raw_obj, do_unlink=True)

        # Position head object in master scene at its Stage 0 world seat pose (for Blender preflight QA!)
        obj_h.location = piv_world_bl
        obj_h.rotation_euler = Euler((0.0, 0.0, math.radians(-gs["face_yaw_deg"])), "XYZ")

    # Join all 3 headless Meshy bodies into ONE single multi-material Nanite mesh SM_HM_PTP_GuestBodies!
    bpy.ops.object.select_all(action="DESELECT")
    for ob in body_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = body_objs[0]
    bpy.ops.object.join()
    bodies_combined = bpy.context.view_layer.objects.active
    bodies_combined.name = "SM_HM_PTP_GuestBodies"
    bodies_combined.data.name = "SM_HM_PTP_GuestBodies"
    bodies_info = export_obj_to_fbx(bodies_combined, FBX_DIR / "SM_HM_PTP_GuestBodies.fbx", linear_vc=True)

    return bodies_combined, head_objs, {
        "bodies": bodies_info,
        "heads": head_metas,
        "guest_neck_pivots": neck_pivots,
    }


# ---------------------------------------------------------------------------
# Blender Full-PBR Pre-Flight Multi-Angle QA Renders (Fit Check + Stage 2 Swivel!)
# ---------------------------------------------------------------------------
def render_blender_preflight_qa(head_objs: list[bpy.types.Object], neck_pivots: list[dict]):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.055, 0.075, 1.0)
        bg.inputs[1].default_value = 0.85

    # Warm candlelight key inside parasol + soft cool moonlit fill + rim (mirrors UE5 courtyard!)
    lights = [
        ("KeyTable",  "POINT", (0.14, 0.0, 1.62), (1.0, 0.78, 0.45), 260.0, 0.35),
        ("FillFront", "AREA",  (2.8,  0.8, 2.2),  (0.76, 0.84, 1.0), 320.0, 1.50),
        ("FillSide",  "AREA",  (-1.8, -2.4, 2.1), (0.85, 0.82, 0.90), 220.0, 1.40),
        ("RimBack",   "AREA",  (-2.6, 2.2, 2.8),  (0.95, 0.80, 0.65), 180.0, 1.20),
    ]
    for nm, ltype, loc, col, eng, sz in lights:
        ld = bpy.data.lights.new(nm, type=ltype)
        ld.color = col
        ld.energy = eng
        if ltype == "POINT":
            ld.shadow_soft_size = sz
        else:
            ld.size = sz
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        if ltype == "AREA":
            d = (Vector((0, 0, 1.0)) - Vector(loc)).normalized()
            lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("QACam")
    cam_o = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def shoot(fname: str, cam_ue: tuple[float, float, float], look_ue: tuple[float, float, float], lens: float = 36.0):
        cam_d.lens = lens
        cam_o.location = ue_to_bl(*cam_ue)
        target = ue_to_bl(*look_ue)
        cam_o.rotation_euler = (target - cam_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
        p = QA_BL_DIR / fname
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        print(f"[PTP_BL_QA] {p}", flush=True)

    # Hide opaque preview TeaSteam card during Blender preflight so face/tabletop closeups are crystal clear!
    steam_obj = bpy.data.objects.get("SM_HM_PTP_TeaSteam")
    if steam_obj:
        steam_obj.hide_render = True

    # 1) Hero Establishing Approach (+X front entrance showing Grand Parasol, 3 Meshy Dolls, Table, 4th Chair & Lady's Parasol!)
    shoot("01_hero_approach.png", (375.0, -78.0, 175.0), (-12.0, 0.0, 126.0), lens=30.0)
    # 2) Side-Profile Chair & Table Fit: Lady (West Seat, viewed from South-East!)
    shoot("02_fit_lady_side.png", (-62.0, -185.0, 96.0), (-82.0, 0.0, 82.0), lens=44.0)
    # 3) Side-Profile Chair & Table Fit: Baron (South Seat, viewed from East -> check tailcoats through open chair back & raised hand!)
    shoot("03_fit_baron_side.png", (175.0, -82.0, 96.0), (0.0, -82.0, 82.0), lens=44.0)
    # 4) Side-Profile Chair & Table Fit: Matron (North Seat, viewed from East -> check lace ruff & raised hand!)
    shoot("04_fit_matron_side.png", (175.0, 86.0, 96.0), (0.0, 86.0, 84.0), lens=44.0)
    # 5) Tabletop & 00:00 Watch Dial Craft Closeup (Watch Dial, Crimson Teacup, Brass Bell, Silver Teapot, Lace Cloth!)
    shoot("05_tabletop_and_chair4.png", (135.0, -48.0, 146.0), (14.0, -6.0, 91.0), lens=44.0)

    # 6) Stage 2 Synchronous Head-Swivel Verification (ALL 3 Meshy heads turned straight toward East player seat!)
    stage2_rots_ue = [
        (-8.0, -36.0,  11.0),  # Matron (North)
        (-10.0,  0.0,  12.0),  # Lady   (West)
        (-8.0,  36.0, -11.0),  # Baron  (South)
    ]
    for hi, (pitch, yaw, roll) in enumerate(stage2_rots_ue):
        head_objs[hi].rotation_euler = Euler((math.radians(roll), math.radians(pitch), math.radians(-yaw)), "XYZ")
    shoot("06_stage2_head_swivel.png", (235.0, -18.0, 152.0), (-36.0, 0.0, 134.0), lens=36.0)

    if steam_obj:
        steam_obj.hide_render = False

    # Restore Stage 0 idle head poses before saving master .blend
    for hi, npiv in enumerate(neck_pivots):
        head_objs[hi].rotation_euler = Euler((0.0, 0.0, math.radians(-npiv["idle_yaw_deg"])), "XYZ")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    _, info_pav   = build_parasol_pavilion()
    _, info_table = build_table_and_chairs()
    _, info_tea   = build_tea_service_intact()
    _, info_flm   = build_candle_flames(info_tea["candle_flame_anchors_ue_cm"])
    _, info_stm   = build_tea_steam()
    _, head_objs, info_guests = process_meshy_guests()

    render_blender_preflight_qa(head_objs, info_guests["guest_neck_pivots"])

    blend_path = V3_ROOT / "HedgeMaze_PhantomTeaParty_Master_V3.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[PTP_V3] Saved Master Blend: {blend_path}", flush=True)

    meta = {
        "version": "V3_Meshy_PBR_Parasol",
        "blend": str(blend_path),
        "dimensions_cm": {
            "dais_top_z": DAIS_TOP_Z,
            "seat_top_z": SEAT_TOP_Z,
            "table_top_z": TABLE_TOP_Z,
            "table_r": TABLE_R,
        },
        "gazebo_parasol": info_pav,
        "table_and_chairs": info_table,
        "tea_service": info_tea,
        "candle_flames": info_flm,
        "tea_steam": info_stm,
        "guests": info_guests,
    }
    meta_path = V3_ROOT / "phantom_tea_party_v3_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PTP_V3_BLENDER_ALL_OK {meta_path}", flush=True)


if __name__ == "__main__":
    main()
