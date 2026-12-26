"""Blender 5.1 Master V4 Museum-Grade Sculptural Authoring Script
for HedgeMaze Exclusive Event #19 「午夜无人茶会 (`phantomTeaParty`)」.

V4 AAA Close-Up Overhaul matching the 4K Meshy Hero Dolls 1:1 (preserving EXACT locked V3.3
chair/table/doll/wick coordinates so ZERO C++ rebuild is required!):
  1. Tabletop Hero Tea Service (`SM_HM_PTP_TeaServiceIntact` + offline 3-LOD):
       - 48-seg Royal English Bone-China teacups & scalloped saucers w/ explicit lip-aligned tea-rose
         & 24k gold filigree UVs, 28-pt Catmull-Rom smooth Rococo S-scroll handles w/ thumb spur,
         deep cupped blood-ruby tea meniscus, and TRUE 3D sculpted concave Victorian fiddle teaspoons!
       - 48-seg fluted Baroque chased sterling silver teapot w/ 28-pt S-curved gooseneck spout &
         acanthus collar, Baroque handle w/ thermal rings, hinged domed rosebud-finial lid & pie-crust salver!
       - Ornate 3-tier silver pastry stand w/ 3D pierced vertical gallery rails, turned baluster stem,
         top carry ring handle & authentic 3D patisserie (fluted golden-baked berry tarts w/ 3D berries
         & mint leaves, dark-chocolate ganache petit-fours w/ gold leaf, ruffled-foot rose macarons)!
       - 48-seg sculpted Victorian antique brass calling bell w/ sound-bow rim, double waist beads,
         chased shoulder & ornate turned baluster handle w/ Gothic trefoil ring finial!
       - High-craft open 00:00 pocket watch w/ 48-flute coin-edge case, 3-knuckle barrel hinge, ribbed
         onion crown & bow ring, concave chased inner lid, razor-sharp Roman enamel dial, 3D sculpted
         Breguet moon-tip filigree hands & 44 REAL interlocking 3D oval chain links + watch-key fob!
       - 6 organically sculpted melted-crater dripping honey-beeswax floating candles (exact locked wicks)!
  2. Flowers, Vines, Medici Urns, Ornate Wrought-Iron Mast & Grand Parasol (`SM_HM_PTP_GazeboPavilion`, Nanite):
       - True 24-petal curved botanical garden roses + 8-petal half-open rosebuds + arched compound
         3-leaflet veined rose sprays + curved botanical thorns mapped to photoreal 2K T_HM_PTP_RoseBotanical!
       - 36-seg carved classical fluted stone Medici urns w/ twin scrolled handles & paneled Gothic plinths!
       - Fluted cast-iron & hand-forged wrought-iron S/C-scroll filigree cantilever parasol post w/ lotus brass collars!
       - 16x14 high-subdivision pagoda Grand Parasol mapped to RGBA Belgian Chantilly lace cutout +
         gold bullion acanthus galloon + 16 fluted multi-strand bullion silk tassels!
  3. Furniture & Lady's Handheld Parasol (`SM_HM_PTP_BanquetTableAndChairs`, Nanite):
       - 4 matching-height Victorian Salon Chairs (EXACT 46.2 cm seat crown & open waist preserved!):
         REAL 3D physically sculpted diamond-tufted velvet cushion & watertight cameo backrest w/ recessed
         3D buttons, sculpted carved Baroque floral scrollwork crest crown (replacing cone!), knee acanthus
         scrolls, central carved front apron shell ornament & 32+20 antique-brass upholstery studs!
       - Carved fluted walnut urn-baluster table pedestal w/ brass claw-foot scrolls, high-res 96x26
         organically pleated tablecloth w/ RGBA Chantilly lace edge & gold-bullion embroidered oxblood runner!
       - Lady's Handheld Lace Parasol w/ ivory-inlaid crook handle, brass ferrule/ribs & sculpted silk bow!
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

V3_FBX_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PhantomTeaParty/V3/FBX")
V3_TEX_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PhantomTeaParty/V3/Textures")
V4_ROOT    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PhantomTeaParty/V4")
TEX_DIR    = V4_ROOT / "Textures"
FBX_DIR    = V4_ROOT / "FBX"
QA_BL_DIR  = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261226-PhantomTeaParty-V4/blender_preflight")
FBX_DIR.mkdir(parents=True, exist_ok=True)
QA_BL_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# EXACT LOCKED V3.3 Shared Dimensions (ZERO C++ Coordinate Drift!)
# ---------------------------------------------------------------------------
DAIS_TOP_Z   = 12.0
SEAT_TOP_Z   = DAIS_TOP_Z + 46.2   # 58.2 cm world Z
TABLE_TOP_Z  = DAIS_TOP_Z + 75.5   # 87.5 cm world Z
TABLE_R      = 62.0

CHAIR_SPECS = [
    {"role": "Matron", "xy": (   0.0,  105.0), "yaw": -90.0, "back_off": 24.5},
    {"role": "Lady",   "xy": (-106.0,    0.0), "yaw":   0.0, "back_off": 23.0},
    {"role": "Baron",  "xy": (   0.0, -101.0), "yaw":  90.0, "back_off": 23.5},
    {"role": "Empty4", "xy": ( 115.0,   -4.0), "yaw": 194.0, "back_off": 21.5},
]

# EXACT LOCKED Floating Candle Coordinates (matches C++ FloatingCandleWicks[6]!)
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


def catmull_rom_chain(ctrl: list[tuple[float, float, float]], total_samples: int) -> list[tuple[float, float, float]]:
    """Ultra-smooth Catmull-Rom spline interpolation (eliminates all polygonal handle/spout kinks!)."""
    n = len(ctrl)
    if n < 2:
        return list(ctrl)
    pts = [Vector(p) for p in ctrl]
    # Extrapolate virtual endpoints cleanly
    p_ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    n_seg = n - 1
    out = []
    for k in range(total_samples):
        u_all = (k / float(max(1, total_samples - 1))) * n_seg
        si = min(n_seg - 1, int(u_all))
        t = u_all - si
        p0, p1, p2, p3 = p_ext[si], p_ext[si + 1], p_ext[si + 2], p_ext[si + 3]
        t2, t3 = t * t, t * t * t
        v = 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * t
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
        )
        out.append((v.x, v.y, v.z))
    return out


def new_bm_with_layers() -> tuple[bmesh.types.BMesh, object, object]:
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.verify()
    uv_tag = bm.faces.layers.int.new("uv_explicit")
    return bm, uv_lay, uv_tag


def map_quadrant_uv(u01: float, v01: float, quad: str) -> tuple[float, float]:
    """Exact UV sub-region mapper into V4.1 Zero-Stretch T_HM_PTP_TeaServiceAtlas (2048x2048),
    T_HM_PTP_Patisserie (2048x2048 2x2 heightmap food atlas), and T_HM_PTP_RoseBotanical!
    Reminder: v01=0 -> TOP of sub-region (PIL smaller y -> Blender larger V); v01=1 -> BOTTOM!
    """
    m = 0.008
    u = m + (1.0 - 2.0 * m) * clamp01(u01)
    v = m + (1.0 - 2.0 * m) * clamp01(v01)

    if quad == "silver_smooth":       # TL y[0..224] clean brushed satin silver
        return (u * 0.48 + 0.01, 0.898 + (1.0 - v) * 0.094)
    elif quad == "silver_chased":     # TL y[224..1024] un-squashed 1.28:1 repoussé Baroque silver
        return (u * 0.492 + 0.004, 0.506 + (1.0 - v) * 0.378)
    elif quad == "silver":            # Alias -> chased silver
        return (u * 0.492 + 0.004, 0.506 + (1.0 - v) * 0.378)
    elif quad == "brass_smooth":      # TR y[0..224] clean spun satin 18k gilt brass
        return (0.51 + u * 0.48, 0.898 + (1.0 - v) * 0.094)
    elif quad == "brass_chased":      # TR y[224..1024] un-squashed 1.28:1 chased Baroque brass
        return (0.504 + u * 0.492, 0.506 + (1.0 - v) * 0.378)
    elif quad == "brass":             # Default brass -> spun smooth satin gilt brass
        return (0.51 + u * 0.48, 0.898 + (1.0 - v) * 0.094)
    elif quad == "porcelain":         # BL top half x[0..1024], y[1024..1536] = EXACT 2.00:1 native Royal Bone-China band!
        return (0.003 + u * 0.494, 0.256 + (1.0 - v) * 0.240)
    elif quad == "porcelain_plain":   # BL bottom-left x[0..640], y[1536..2048] clean ivory bone-china glaze
        return (0.010 + u * 0.290, 0.012 + (1.0 - v) * 0.226)
    elif quad == "beeswax":           # BL bottom-right x[640..1024], y[1536..2048] melted honey beeswax
        return (0.322 + u * 0.170, 0.012 + (1.0 - v) * 0.226)
    elif quad == "watch_dial":        # BR exact 00:00 Roman Enamel Watch Dial
        return (0.5 + clamp01(u01) * 0.5, (1.0 - clamp01(v01)) * 0.5)
    elif quad == "patisserie_tl":     # Patisserie TL: Fluted Berry Tartlet (UV U[0..0.5], V[0.5..1.0])
        return (clamp01(u01) * 0.5, 0.5 + (1.0 - clamp01(v01)) * 0.5)
    elif quad == "patisserie_tr":     # Patisserie TR: Square Dark-Chocolate Opera Petit-Four (UV U[0.5..1.0], V[0.5..1.0])
        return (0.5 + clamp01(u01) * 0.5, 0.5 + (1.0 - clamp01(v01)) * 0.5)
    elif quad == "patisserie_bl":     # Patisserie BL: Parisian Dusty-Rose French Macaron (UV U[0..0.5], V[0..0.5])
        return (clamp01(u01) * 0.5, (1.0 - clamp01(v01)) * 0.5)
    elif quad == "patisserie_br":     # Patisserie BR: Puff-Pastry Chantilly Cream & Redcurrant Tart (UV U[0.5..1.0], V[0..0.5])
        return (0.5 + clamp01(u01) * 0.5, (1.0 - clamp01(v01)) * 0.5)
    elif quad == "stand_tray_top":    # T_HM_PTP_CakeStand TL: Planar engraved matte pewter tray well (U[0..0.5], V[0.5..1.0])
        return (clamp01(u01) * 0.492 + 0.004, 0.504 + (1.0 - clamp01(v01)) * 0.492)
    elif quad == "stand_pewter_matte":# T_HM_PTP_CakeStand TR: Matte lathe-brushed & patina pewter (U[0.5..1.0], V[0.5..1.0])
        return (0.506 + u * 0.488, 0.506 + (1.0 - v) * 0.488)
    elif quad == "stand_chased_pewter":# T_HM_PTP_CakeStand BL top 1024x512 (EXACT 2.00:1 chased pewter frieze!)
        return (0.004 + u * 0.492, 0.256 + (1.0 - v) * 0.238)
    elif quad == "stand_fluted_pewter":# T_HM_PTP_CakeStand BL bot 1024x512 (gadroon-rib patina valleys!)
        return (0.004 + u * 0.492, 0.006 + (1.0 - v) * 0.238)
    elif quad == "stand_aged_brass":  # T_HM_PTP_CakeStand BR top 1024x512 (matte antique museum bronze-gold!)
        return (0.506 + u * 0.488, 0.256 + (1.0 - v) * 0.238)
    elif quad == "stand_chased_brass":# T_HM_PTP_CakeStand BR bot 1024x512 (2.00:1 oxidized chased bronze collar!)
        return (0.504 + u * 0.492, 0.006 + (1.0 - v) * 0.238)
    elif quad == "rose_petal":        # T_HM_PTP_RoseBotanical LEFT half
        return (0.02 + u * 0.46, 0.02 + (1.0 - v) * 0.96)
    elif quad == "rose_leaf":         # T_HM_PTP_RoseBotanical RIGHT half
        return (0.52 + u * 0.46, 0.02 + (1.0 - v) * 0.96)
    return (u01, 1.0 - v01)


# ---------------------------------------------------------------------------
# High-Craft Solid Modeling Primitives w/ Explicit UVs
# ---------------------------------------------------------------------------
def add_box_ue(bm, center_ue, size_ue, rot_pyr_deg=(0.0, 0.0, 0.0), mat_idx=0, bevel_cm=0.0, smooth=False, uv_lay=None, uv_tag=None, uv_quad=None):
    sx, sy, sz = size_ue
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x *= sx * 0.01
        v.co.y *= sy * 0.01
        v.co.z *= sz * 0.01
    orig_faces = list({f for v in verts for f in v.link_faces})
    if bevel_cm > 0.03:
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_cm * 0.01, offset_type="OFFSET", segments=2 if bevel_cm > 0.4 else 1, profile=0.5, affect="EDGES", clamp_overlap=True)
        faces = list(set([f for f in orig_faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})
    else:
        faces = orig_faces

    if uv_lay is not None and uv_tag is not None and uv_quad is not None:
        for f in faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                p = lp.vert.co
                if az >= ax and az >= ay:
                    uu, vv = (p.x / max(0.01, sx * 0.01)) + 0.5, (p.y / max(0.01, sy * 0.01)) + 0.5
                elif ax >= ay:
                    uu, vv = (p.y / max(0.01, sy * 0.01)) + 0.5, (p.z / max(0.01, sz * 0.01)) + 0.5
                else:
                    uu, vv = (p.x / max(0.01, sx * 0.01)) + 0.5, (p.z / max(0.01, sz * 0.01)) + 0.5
                lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad)
            f[uv_tag] = 1

    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    xf = Matrix.Translation(ue_to_bl(*center_ue)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    for v in verts:
        v.co = xf @ v.co
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_beam_ue(bm, p0_ue, p1_ue, width_cm, height_cm, mat_idx=0, bevel_cm=0.15, uv_lay=None, uv_tag=None, uv_quad=None):
    a, b = ue_to_bl(*p0_ue), ue_to_bl(*p1_ue)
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
    if bevel_cm > 0.03:
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_cm * 0.01, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
        faces = list(set([f for f in orig_faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})
    else:
        faces = orig_faces
    if uv_lay is not None and uv_tag is not None:
        for f in faces:
            for lp in f.loops:
                p = lp.vert.co
                uu = clamp01((p.y / max(0.005, width_cm * 0.01)) + 0.5)
                vv = clamp01((p.x / max(0.005, length)) + 0.5)
                lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad) if uv_quad else (p.y * 2.5 + 0.5, p.x * 2.0 + 0.5)
            f[uv_tag] = 1
    xf = Matrix.Translation(mid) @ rot_m
    for v in verts:
        v.co = xf @ v.co
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    return faces


def add_cylinder_ue(bm, p0_ue, p1_ue, r0_cm, r1_cm, segs=12, mat_idx=0, smooth=True, uv_lay=None, uv_tag=None, uv_quad=None):
    a, b = ue_to_bl(*p0_ue), ue_to_bl(*p1_ue)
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
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0_cm * 0.01, radius2=r1_cm * 0.01, depth=length, matrix=Matrix.Identity(4))
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    if uv_lay is not None and uv_tag is not None:
        for f in faces:
            for lp in f.loops:
                p = lp.vert.co
                ang = (math.atan2(p.y, p.x) / math.tau) % 1.0
                vt = clamp01(0.5 - p.z / max(1e-4, length))
                lp[uv_lay].uv = map_quadrant_uv(ang, vt, uv_quad) if uv_quad else (ang, vt * max(0.3, length * 2.2))
            f[uv_tag] = 1
    xf = Matrix.Translation(mid) @ rot_m
    for v in verts:
        v.co = xf @ v.co
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_lathe_ue(
    bm, origin_ue, profile_rz_cm, segs=32, mat_idx=0, smooth=True,
    cap_bottom=True, cap_top=True, close_profile_loop=False,
    rot_pyr_deg=(0.0, 0.0, 0.0), flute_amp_cm=0.0, flute_freq=0,
    uv_lay=None, uv_tag=None, uv_quad=None, uv_v_flip=False, uv_v_scale=1.0,
    custom_ring_vs: list[float] | None = None,
    custom_ring_quads: list[str] | None = None,
    u_repeats: int = 1,
    planar_xy_scale_cm: tuple[float, float] | None = None,
):
    ox, oy, oz = origin_ue
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    xf = Matrix.Translation(ue_to_bl(ox, oy, oz)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()

    cum = [0.0]
    for i in range(1, len(profile_rz_cm)):
        dr = profile_rz_cm[i][0] - profile_rz_cm[i - 1][0]
        dz = profile_rz_cm[i][1] - profile_rz_cm[i - 1][1]
        cum.append(cum[-1] + math.hypot(dr, dz))
    tot_len = max(1e-4, cum[-1])

    rings, ring_vs, ring_local_xy = [], [], []
    for ri, (r_cm, z_cm) in enumerate(profile_rz_cm):
        r_safe = max(0.04, r_cm)
        ring = []
        lxy = []
        for s in range(segs):
            ang = (s / float(segs)) * math.tau
            dr = flute_amp_cm * math.cos(ang * flute_freq) if flute_freq > 0 else 0.0
            rr = max(0.03, r_safe + dr)
            lx_cm, ly_cm = rr * math.cos(ang), rr * math.sin(ang)
            local = Vector((lx_cm * 0.01, -ly_cm * 0.01, z_cm * 0.01))
            ring.append(bm.verts.new(xf @ local))
            lxy.append((lx_cm, ly_cm))
        rings.append(ring)
        ring_local_xy.append(lxy)
        if custom_ring_vs is not None:
            ring_vs.append(custom_ring_vs[ri])
        else:
            vt = cum[ri] / tot_len
            ring_vs.append(vt if uv_v_flip else (1.0 - vt))

    faces = []
    n_rings = len(rings)
    segs_per_rep = max(1, segs // max(1, u_repeats))

    def set_quad_uv(f, ri0, ri1, s0, s1, v0, v1, q_override=None):
        if uv_lay is None or uv_tag is None:
            return
        q = q_override if q_override is not None else uv_quad
        if planar_xy_scale_cm is not None:
            sx_cm, sy_cm = planar_xy_scale_cm
            pts_xy = [ring_local_xy[ri0][s0], ring_local_xy[ri0][s1], ring_local_xy[ri1][s1], ring_local_xy[ri1][s0]]
            for lp, (lx_c, ly_c) in zip(f.loops, pts_xy):
                uu = clamp01(0.5 + lx_c / sx_cm)
                vv = clamp01(0.5 + ly_c / sy_cm)
                lp[uv_lay].uv = map_quadrant_uv(uu, vv, q) if q else (uu, vv)
            f[uv_tag] = 1
            return
        # Seamless per-repeat [0..1] horizontal UV inside atlas sub-quadrant (ZERO bleeding & 1:1 zero stretch!)
        s_loc = s0 % segs_per_rep
        u0 = s_loc / float(segs_per_rep)
        u1 = (s_loc + 1) / float(segs_per_rep)
        for lp, (uu, vv) in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
            lp[uv_lay].uv = map_quadrant_uv(uu, vv, q) if q else (uu, vv * uv_v_scale)
        f[uv_tag] = 1

    for ri in range(n_rings - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        qo = custom_ring_quads[ri] if custom_ring_quads is not None else None
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            set_quad_uv(f, ri, ri + 1, s, sn, ring_vs[ri], ring_vs[ri + 1], qo)
            faces.append(f)
    if close_profile_loop and n_rings >= 3:
        r0, r1 = rings[-1], rings[0]
        qo = custom_ring_quads[-1] if custom_ring_quads is not None else None
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            set_quad_uv(f, n_rings - 1, 0, s, sn, ring_vs[-1], ring_vs[0], qo)
            faces.append(f)
    else:
        if cap_bottom and n_rings > 0:
            f = bm.faces.new(list(reversed(rings[0])))
            if uv_lay is not None and uv_tag is not None:
                q = custom_ring_quads[0] if custom_ring_quads is not None else uv_quad
                for k, lp in enumerate(f.loops):
                    a = (k / float(segs)) * math.tau
                    uu, vv = 0.5 + 0.40 * math.cos(a), 0.5 + 0.40 * math.sin(a)
                    lp[uv_lay].uv = map_quadrant_uv(uu, vv, q) if q else (uu, vv)
                f[uv_tag] = 1
            faces.append(f)
        if cap_top and n_rings > 0:
            f = bm.faces.new(list(rings[-1]))
            if uv_lay is not None and uv_tag is not None:
                q = custom_ring_quads[-1] if custom_ring_quads is not None else uv_quad
                for k, lp in enumerate(f.loops):
                    a = (k / float(segs)) * math.tau
                    uu, vv = 0.5 + 0.40 * math.cos(a), 0.5 + 0.40 * math.sin(a)
                    lp[uv_lay].uv = map_quadrant_uv(uu, vv, q) if q else (uu, vv)
                f[uv_tag] = 1
            faces.append(f)
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_tube_path_ue(
    bm, pts_ue, radii_cm, segs=12, mat_idx=0, smooth=True,
    uv_lay=None, uv_tag=None, uv_quad=None, uv_v_scale=1.0,
    aspect_y: float = 1.0, closed_loop: bool = False,
):
    """Smooth swept tube along 3D path supporting oval/elliptical cross-sections (aspect_y) & closed loops!"""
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
        if closed_loop:
            t0 = (pts[i] - pts[(i - 1) % n]).normalized()
            t1 = (pts[(i + 1) % n] - pts[i]).normalized()
            tang = (t0 + t1)
            tang = tang.normalized() if tang.length > 1e-5 else t0
        elif i == 0:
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
            p = pts[i] + (side * math.cos(ang) * rad + up * math.sin(ang) * rad * aspect_y)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    faces = []
    n_pairs = n if closed_loop else (n - 1)
    for i in range(n_pairs):
        inxt = (i + 1) % n
        r0, r1 = rings[i], rings[inxt]
        v0, v1 = cum[i] / tot, (1.0 if (closed_loop and i == n - 1) else cum[inxt] / tot)
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            if uv_lay is not None and uv_tag is not None:
                u0, u1 = s / float(segs), (s + 1) / float(segs)
                for lp, (uu, vv) in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    lp[uv_lay].uv = map_quadrant_uv(uu, vv, uv_quad) if uv_quad else (uu, vv * uv_v_scale)
                f[uv_tag] = 1
            faces.append(f)
    if not closed_loop:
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


def add_sculpted_bullion_tassel_ue(bm, uv_lay, uv_tag, top_ue, scale=1.0, rot_pyr_deg=(0.0, 0.0, 0.0), mat_idx=0):
    """High-craft multi-component Victorian bullion silk tassel: slender braided hanging cord,
    knotted spherical bead, double-ringed bullion neck collar & 16-fluted flared multi-strand silk fringe!"""
    s = scale
    prof = [
        (0.26 * s,  1.8 * s),  # Braided hanging cord
        (0.28 * s,  0.4 * s),
        (1.05 * s, -0.3 * s),  # Wrapped upper bullion bead
        (1.22 * s, -1.0 * s),
        (0.92 * s, -1.7 * s),
        (0.76 * s, -2.1 * s),  # Banded neck groove
        (1.18 * s, -2.5 * s),  # Braided collar ring
        (1.04 * s, -3.1 * s),
        (1.45 * s, -5.2 * s),  # Flared multi-strand bullion skirt
        (1.82 * s, -7.8 * s),
        (1.62 * s, -9.2 * s),
        (1.15 * s, -9.6 * s),  # Recessed bottom skirt rim
        (0.35 * s, -8.8 * s),
    ]
    add_lathe_ue(
        bm, top_ue, prof, segs=20, mat_idx=mat_idx, smooth=True,
        rot_pyr_deg=rot_pyr_deg, flute_amp_cm=0.14 * s, flute_freq=14,
        uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased",
    )


# ---------------------------------------------------------------------------
# MUSEUM-GRADE BOTANICAL SCULPTED ROSES, ROSEBUDS, COMPOUND LEAVES & THORNS!
# (Watertight smooth double-sided curved meshes mapped to 2K T_HM_PTP_RoseBotanical!)
# ---------------------------------------------------------------------------
def add_watertight_curved_sheet(bm, uv_lay, uv_tag, grid_top: list[list[Vector]], grid_bot: list[list[Vector]], grid_uv: list[list[tuple[float, float]]], mat_idx: int):
    """Stitch a watertight closed double-sided smooth curved surface (petal or serrated leaf) with explicit UVs!"""
    nr = len(grid_top)
    nc = len(grid_top[0])
    # Top verts & interior bottom verts (share outer perimeter verts so edge is razor-thin & 100% watertight!)
    vt = [[bm.verts.new(grid_top[r][c]) for c in range(nc)] for r in range(nr)]
    vb = [[None] * nc for _ in range(nr)]
    for r in range(nr):
        for c in range(nc):
            if r == 0 or r == nr - 1 or c == 0 or c == nc - 1:
                vb[r][c] = vt[r][c]  # Welded razor-delicate petal/leaf perimeter edge!
            else:
                vb[r][c] = bm.verts.new(grid_bot[r][c])

    for r in range(nr - 1):
        for c in range(nc - 1):
            # Top face
            f_t = bm.faces.new((vt[r][c], vt[r][c + 1], vt[r + 1][c + 1], vt[r + 1][c]))
            f_t.material_index = mat_idx
            f_t.smooth = True
            for lp, uvc in zip(f_t.loops, [grid_uv[r][c], grid_uv[r][c + 1], grid_uv[r + 1][c + 1], grid_uv[r + 1][c]]):
                lp[uv_lay].uv = uvc
            f_t[uv_tag] = 1
            # Bottom face (skip degenerate edge-only triangles automatically; safe when at least 3 distinct verts!)
            b_quad = (vb[r][c], vb[r + 1][c], vb[r + 1][c + 1], vb[r][c + 1])
            if len({v for v in b_quad}) == 4:
                f_b = bm.faces.new(b_quad)
                f_b.material_index = mat_idx
                f_b.smooth = True
                for lp, uvc in zip(f_b.loops, [grid_uv[r][c], grid_uv[r + 1][c], grid_uv[r + 1][c + 1], grid_uv[r][c + 1]]):
                    lp[uv_lay].uv = uvc
                f_b[uv_tag] = 1


def add_sculpted_botanical_leaflet_ue(bm, uv_lay, uv_tag, base_xf: Matrix, pos_local_cm, rot_local_deg, length_cm: float, width_cm: float, leaf_mat: int):
    """Smooth 6x5 watertight arched serrated rose leaflet mapped to T_HM_PTP_RoseBotanical RIGHT half!"""
    pitch, yaw, roll = [math.radians(a) for a in rot_local_deg]
    xf = base_xf @ Matrix.Translation(ue_to_bl(*pos_local_cm)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()

    nr, nc = 6, 5  # 6 along length (petiole -> pointed apex), 5 across width (-W -> midrib -> +W)
    grid_t, grid_b, grid_uv = [], [], []
    # Width envelope of realistic elliptical pointed rose leaf with subtle organic serration
    w_env = [0.10, 0.64, 0.96, 1.00, 0.56, 0.04]
    for r in range(nr):
        tv = r / float(nr - 1)  # 0 at stem, 1 at pointed tip
        x_m = tv * length_cm * 0.01
        arch_z = (math.sin(tv * math.pi) * 0.65 - (tv ** 2.2) * 0.72) * (length_cm / 6.0) * 0.01
        half_w = 0.5 * width_cm * w_env[r] * 0.01
        row_t, row_b, row_uv = [], [], []
        for c in range(nc):
            tu = c / float(nc - 1)  # 0..1 across width
            su = (tu - 0.5) * 2.0   # -1..+1
            y_m = su * half_w
            # Natural V-fold trough along central midrib + subtle upward curl at edges
            vfold_z = abs(su) * half_w * 0.28 + (su * su) * 0.0012
            th = 0.0014 * (1.0 - 0.65 * abs(su)) * (1.0 - 0.5 * tv)
            p_t = xf @ Vector((x_m, -y_m, arch_z + vfold_z + th))
            p_b = xf @ Vector((x_m, -y_m, arch_z + vfold_z - th))
            row_t.append(p_t)
            row_b.append(p_b)
            # v01=0 -> tip (top of leaf texture), v01=1 -> stem base!
            row_uv.append(map_quadrant_uv(tu, 1.0 - tv, "rose_leaf"))
        grid_t.append(row_t)
        grid_b.append(row_b)
        grid_uv.append(row_uv)
    add_watertight_curved_sheet(bm, uv_lay, uv_tag, grid_t, grid_b, grid_uv, leaf_mat)


def add_compound_rose_leaf_spray_ue(bm, uv_lay, uv_tag, origin_ue, rot_pyr_deg, scale: float, leaf_mat: int, vine_mat: int):
    """Authentic compound 3-leaflet arched Victorian rose spray on slender reddish-green petiole stem!"""
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    xf = Matrix.Translation(ue_to_bl(*origin_ue)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    # Petiole stem
    p0 = bl_to_ue(xf @ Vector((0.0, 0.0, 0.0)))
    p1 = bl_to_ue(xf @ Vector((0.055 * scale, 0.0, 0.004 * scale)))
    add_cylinder_ue(bm, p0, p1, 0.24 * scale, 0.16 * scale, segs=6, mat_idx=vine_mat, smooth=True)
    # Terminal large leaflet + twin flanking lateral leaflets
    add_sculpted_botanical_leaflet_ue(bm, uv_lay, uv_tag, xf, (5.2 * scale, 0.0, 0.4 * scale), (10.0, 0.0, 0.0), 6.2 * scale, 3.8 * scale, leaf_mat)
    add_sculpted_botanical_leaflet_ue(bm, uv_lay, uv_tag, xf, (2.6 * scale, 0.8 * scale, 0.2 * scale), (14.0, 56.0, -8.0), 4.6 * scale, 2.9 * scale, leaf_mat)
    add_sculpted_botanical_leaflet_ue(bm, uv_lay, uv_tag, xf, (2.6 * scale, -0.8 * scale, 0.2 * scale), (14.0, -56.0, 8.0), 4.6 * scale, 2.9 * scale, leaf_mat)


def add_sculpted_rose_petal_ue(
    bm, uv_lay, uv_tag, base_xf: Matrix,
    ang_rad: float, rad_cm: float, z_cm: float, tilt_deg: float,
    pw_cm: float, ph_cm: float, curl_back_cm: float, cup_depth_cm: float,
    petal_mat: int, ruffle_phase: float = 0.0,
):
    """Smooth 5x5 curved double-sided heirloom garden rose petal (cupped bowl + softly rolled-back ruffled lip!)
    explicitly UV-mapped to T_HM_PTP_RoseBotanical LEFT half (dusty-crimson heart -> antique blush -> rose lip!)."""
    xf = (
        base_xf
        @ Matrix.Translation(Vector((rad_cm * math.cos(ang_rad) * 0.01, -rad_cm * math.sin(ang_rad) * 0.01, z_cm * 0.01)))
        @ Euler((0.0, math.radians(tilt_deg), -ang_rad), "XYZ").to_matrix().to_4x4()
    )
    nr, nc = 6, 5
    # Authentic broad softly-rounded cabbage/garden rose petal width profile (full rounded upper edge, NOT pointy!)
    w_prof = [0.32, 0.78, 1.02, 1.08, 0.98, 0.62]
    grid_t, grid_b, grid_uv = [], [], []
    for r in range(nr):
        tv = r / float(nr - 1)  # 0 at narrow claw base, 1 at rounded curled upper petal lip!
        z_m = tv * ph_cm * 0.01
        half_w = 0.5 * pw_cm * w_prof[r] * 0.01
        # Smooth soft outward reflex curl near upper petal lip
        curl_x = (tv ** 2.3) * curl_back_cm * 0.01
        row_t, row_b, row_uv = [], [], []
        for c in range(nc):
            tu = c / float(nc - 1)
            su = (tu - 0.5) * 2.0  # -1..+1
            y_m = su * half_w
            # Deep lush cupped rose bowl wrapping gracefully inward
            cup_x = -(1.0 - su * su * 0.85) * cup_depth_cm * math.sin(tv * math.pi * 0.90) * 0.01
            # Soft rounded organic upper petal arc (no sharp spikes!)
            top_round = -0.14 * ph_cm * (su * su) * (tv ** 2.5) * 0.01
            ruffle = math.sin(su * 2.6 + ruffle_phase) * 0.09 * (tv ** 2) * (pw_cm / 4.0) * 0.01
            x_m = curl_x + cup_x + ruffle
            th = 0.0012 * (1.0 - 0.5 * tv) * (1.0 - 0.6 * abs(su))
            row_t.append(xf @ Vector((x_m + th, -y_m, z_m + top_round)))
            row_b.append(xf @ Vector((x_m - th, -y_m, z_m + top_round)))
            row_uv.append(map_quadrant_uv(tu, 1.0 - tv, "rose_petal"))
        grid_t.append(row_t)
        grid_b.append(row_b)
        grid_uv.append(row_uv)
    add_watertight_curved_sheet(bm, uv_lay, uv_tag, grid_t, grid_b, grid_uv, petal_mat)


def add_botanical_garden_rose_ue(
    bm, uv_lay, uv_tag, center_ue, scale: float = 1.0, rot_pyr_deg=(0.0, 0.0, 0.0),
    petal_mat: int = 4, vine_mat: int = 3, is_bud: bool = False, seed: int = 0,
):
    """High-craft botanical heirloom Victorian garden rose (22 curved petals for full bloom, 9 for half-open bud!)
    with golden-angle Fibonacci spiral phyllotaxis & 5 pointed emerald calyx sepals!"""
    ox, oy, oz = center_ue
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    base_xf = Matrix.Translation(ue_to_bl(ox, oy, oz)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()

    # Botanical calyx receptacle cup
    add_lathe_ue(bm, center_ue, [(0.45 * scale, -2.0 * scale), (1.35 * scale, -0.4 * scale), (1.75 * scale, 0.7 * scale), (0.8 * scale, 1.1 * scale)], segs=10, mat_idx=petal_mat, smooth=True, rot_pyr_deg=rot_pyr_deg, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="rose_leaf")
    # 5 pointed arched botanical calyx sepals cradling underneath
    for si in range(5):
        sang = si * 72.0 + 18.0 + (seed * 17)
        s_tilt = 22.0 if is_bud else 54.0
        add_sculpted_botanical_leaflet_ue(bm, uv_lay, uv_tag, base_xf, (1.4 * scale * math.cos(math.radians(sang)), 1.4 * scale * math.sin(math.radians(sang)), 0.3 * scale), (s_tilt, sang, 0.0), 3.4 * scale, 1.3 * scale, petal_mat)

    golden = math.radians(137.508)
    phase0 = seed * 1.17
    if is_bud:
        # Half-open sculptural rosebud: 9 tightly furled overlapping spiral petals
        for k in range(9):
            t = k / 8.0
            ang = phase0 + k * golden
            rad = lerp(0.35, 1.35, t) * scale
            zh  = lerp(1.0, 0.55, t) * scale
            tilt = lerp(4.0, 26.0, t ** 1.3)
            pw = lerp(1.55, 2.75, t) * scale
            ph = lerp(2.8, 3.2, t) * scale
            curl = lerp(-0.25, 0.45, t) * scale
            cup = lerp(0.55, 0.75, t) * scale
            add_sculpted_rose_petal_ue(bm, uv_lay, uv_tag, base_xf, ang, rad, zh, tilt, pw, ph, curl, cup, petal_mat, ruffle_phase=k * 0.9)
    else:
        # Full heirloom garden rose: 26 lush overlapping golden-angle Fibonacci petals (plump velvety cupped spiral!)
        for k in range(26):
            t = k / 25.0
            ang = phase0 + k * golden
            rad  = lerp(0.28, 2.35, t ** 1.08) * scale
            zh   = lerp(1.30, 0.55, t) * scale
            tilt = lerp(5.0, 56.0, t ** 1.32)
            pw   = lerp(1.65, 4.35, t ** 0.82) * scale
            ph   = lerp(2.55, 3.65, t ** 0.72) * scale
            curl = lerp(-0.18, 1.15, t ** 1.45) * scale
            cup  = lerp(0.65, 1.12, math.sin(t * math.pi * 0.85)) * scale
            add_sculpted_rose_petal_ue(bm, uv_lay, uv_tag, base_xf, ang, rad, zh, tilt, pw, ph, curl, cup, petal_mat, ruffle_phase=k * 1.3)


def add_curved_vine_thorn_ue(bm, p_base_ue, dir_ue, scale: float, vine_mat: int):
    """Sculpted curved botanical rose thorn growing seamlessly from gnarled vine stem."""
    v0 = Vector(p_base_ue)
    d = Vector(dir_ue)
    if d.length < 1e-4:
        return
    d.normalize()
    pts = [
        tuple(v0),
        tuple(v0 + d * (0.65 * scale) + Vector((0, 0, -0.15 * scale))),
        tuple(v0 + d * (1.25 * scale) + Vector((0, 0, -0.55 * scale))),
    ]
    add_tube_path_ue(bm, pts, [0.36 * scale, 0.18 * scale, 0.04 * scale], segs=5, mat_idx=vine_mat, smooth=True)


# ---------------------------------------------------------------------------
# Winding, Fallback Box UVs, 20-Ray BVH AO & Export Helpers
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


def apply_fallback_box_uvs(bm, mat_names, island_offsets, uv_lay, uv_tag):
    scales = []
    for nm in mat_names:
        if "Iron" in nm: scales.append(0.72)
        elif "CryptArchStone" in nm: scales.append(2.20)
        elif "GateAshlar" in nm: scales.append(1.45)
        elif "CarvedWood" in nm: scales.append(0.55)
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


def bake_vertex_colors_and_bvh_ao(bm, mat_names, island_hashes, ray_dist_m=0.38, samples=16):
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
        origin = v.co + n * 0.0025
        occ = 0.0
        for hx, hy, hz in hemi:
            d = (t1 * hx + t2 * hy + n * hz).normalized()
            hit_loc, _, _, hit_dist = bvh.ray_cast(origin, d, ray_dist_m)
            if hit_loc is not None:
                occ += 1.0 - (hit_dist / ray_dist_m) * 0.55
        vert_ao[v.index] = max(0.32, min(1.0, 1.0 - (occ / samples) * 0.72))

    for f in bm.faces:
        mi = f.material_index
        is_chamfer = f.calc_area() < 0.015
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

    v4_map = {
        "ParasolCanopy":    (TEX_DIR, "T_HM_PTP_ParasolCanopy", True),
        "Tablecloth":       (TEX_DIR, "T_HM_PTP_Tablecloth", True),
        "CarvedWood":       (TEX_DIR, "T_HM_PTP_CarvedWood", False),
        "TuftedVelvet":     (TEX_DIR, "T_HM_PTP_TuftedVelvet", False),
        "TeaServiceAtlas":  (TEX_DIR, "T_HM_PTP_TeaServiceAtlas", False),
        "RoseBotanical":    (TEX_DIR, "T_HM_PTP_RoseBotanical", False),
        "PatisserieRelief": (TEX_DIR, "T_HM_PTP_Patisserie", False),
        "CakeStandPewter":  (TEX_DIR, "T_HM_PTP_CakeStand", False),
        "GuestLady":        (V3_TEX_DIR, "T_HM_PTP_GuestLady", False),
        "GuestBaron":       (V3_TEX_DIR, "T_HM_PTP_GuestBaron", False),
        "GuestMatron":      (V3_TEX_DIR, "T_HM_PTP_GuestMatron", False),
    }
    if name in v4_map:
        tdir, prefix, has_alpha = v4_map[name]
        if (tdir / f"{prefix}_BC.png").exists():
            t_bc = nt.nodes.new("ShaderNodeTexImage")
            t_bc.image = bpy.data.images.load(str(tdir / f"{prefix}_BC.png"), check_existing=True)
            t_bc.image.colorspace_settings.name = "sRGB"
            if name == "CakeStandPewter":
                vc_n = nt.nodes.new("ShaderNodeVertexColor")
                map_ao = nt.nodes.new("ShaderNodeMapRange")
                map_ao.inputs["To Min"].default_value = 0.42
                map_ao.inputs["To Max"].default_value = 1.00
                mix_ao = nt.nodes.new("ShaderNodeMix")
                mix_ao.data_type = "RGBA"
                mix_ao.blend_type = "MULTIPLY"
                mix_ao.inputs["Factor"].default_value = 1.0
                nt.links.new(vc_n.outputs["Color"], map_ao.inputs["Value"])
                nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
                nt.links.new(map_ao.outputs["Result"], mix_ao.inputs["B"])
                nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
            else:
                nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
            if has_alpha:
                nt.links.new(t_bc.outputs["Alpha"], bsdf.inputs["Alpha"])
                try:
                    mat.surface_render_method = "DITHERED"
                except Exception:
                    pass
            t_orm = nt.nodes.new("ShaderNodeTexImage")
            t_orm.image = bpy.data.images.load(str(tdir / f"{prefix}_ORM.png"), check_existing=True)
            t_orm.image.colorspace_settings.name = "Non-Color"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

            t_n = nt.nodes.new("ShaderNodeTexImage")
            t_n.image = bpy.data.images.load(str(tdir / f"{prefix}_N.png"), check_existing=True)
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
            return mat

    palette = {
        "CryptArchStone":   ((0.18, 0.19, 0.20, 1), 0.78, 0.0),
        "GateAshlar":       ((0.22, 0.22, 0.21, 1), 0.80, 0.0),
        "ForgedGothicIron": ((0.06, 0.06, 0.07, 1), 0.36, 0.88),
        "VineBark":         ((0.09, 0.07, 0.055, 1), 0.85, 0.0),
        "CrimsonTea":       ((0.06, 0.004, 0.006, 1), 0.02, 0.0),
        "CandleWick":       ((0.02, 0.02, 0.02, 1), 0.92, 0.0),
        "CandleFlame":      ((1.00, 0.72, 0.22, 1), 0.20, 0.0),
        "TeaSteam":         ((0.88, 0.62, 0.66, 1), 0.90, 0.0),
    }
    col, rgh, met = palette.get(name, ((0.5, 0.5, 0.5, 1), 0.5, 0.0))
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = rgh
    bsdf.inputs["Metallic"].default_value = met
    if name == "CandleFlame":
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.65, 0.18, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 5.5
    elif name == "CrimsonTea":
        bsdf.inputs["Emission Color"].default_value = (0.12, 0.005, 0.008, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.25
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
    return mat


def export_obj_to_fbx(obj: bpy.types.Object, fbx_path: Path, linear_vc: bool = True) -> dict:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False,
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
    print(f"[PTP_V4] {obj.name}: tris={info['tris']} verts={info['verts']} bounds={info['min_cm']}..{info['max_cm']}", flush=True)
    return info


def export_offline_lods(src_obj: bpy.types.Object, base_name: str, ratios=(0.48, 0.22)) -> list[dict]:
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
        lod_infos.append(export_obj_to_fbx(dup, FBX_DIR / f"{base_name}_LOD{li}.fbx", linear_vc=True))
        bpy.data.objects.remove(dup, do_unlink=True)
    return lod_infos


def finalize_bmesh_object(bm, name, mat_names, uv_lay, uv_tag, fbx_path, keep_vc=False, ao_ray_dist_m=0.38, ao_samples=16) -> tuple[bpy.types.Object, dict]:
    if not keep_vc:
        ih, io = enforce_outward_winding_and_hash_islands(bm)
        bm.normal_update()
        apply_fallback_box_uvs(bm, mat_names, io, uv_lay, uv_tag)
        bake_vertex_colors_and_bvh_ao(bm, mat_names, ih, ray_dist_m=ao_ray_dist_m, samples=ao_samples)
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
# High-Craft Victorian Pagoda Parasol Canopy (RGBA Chantilly Lace + Fluted Tassels!)
# ---------------------------------------------------------------------------
def add_parasol_canopy_ue(
    bm, uv_lay, uv_tag, apex_ue, radius_cm, drop_cm, valance_cm, n_gores,
    canopy_mat, wood_mat, brass_mat, rot_pyr_deg=(0.0, 0.0, 0.0),
    add_tassels=True, add_stretchers=True, thickness_cm=0.75,
):
    ox, oy, oz = apex_ue
    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    xf = Matrix.Translation(ue_to_bl(ox, oy, oz)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()

    def loc_to_bl(lx, ly, lz) -> Vector:
        return xf @ Vector((lx * 0.01, -ly * 0.01, lz * 0.01))

    n_u = 16  # Silk-smooth dome curvature & lace valance drape!
    n_v = 14  # 10 dome rings + 4 valance rings (aligned cleanly with V=0.81 lace header!)

    for gi in range(n_gores):
        a0 = (gi / float(n_gores)) * math.tau
        a1 = ((gi + 1) / float(n_gores)) * math.tau
        grid_top, grid_bot, uv_grid = [], [], []
        for iv in range(n_v + 1):
            tv = iv / float(n_v)  # 0 at apex, 0.808 at eaves/gold galloon end, 1.0 at lace valance bottom!
            row_t, row_b, row_uv = [], [], []
            for iu in range(n_u + 1):
                tu = iu / float(n_u)
                ang = lerp(a0, a1, tu)
                rib_sag = math.sin(tu * math.pi)
                if tv <= 0.808:
                    s = tv / 0.808
                    # Graceful Victorian concave pagoda bell silhouette
                    r_cur = lerp(2.0, radius_cm, s ** 0.90) - rib_sag * (radius_cm * 0.024) * (s ** 1.35)
                    z_cur = -drop_cm * (s ** 1.44) - rib_sag * (drop_cm * 0.042) * (s ** 1.1)
                    th_loc = thickness_cm
                else:
                    sv = (tv - 0.808) / 0.192
                    # Gentle organic ruffled sway in hanging Belgian Chantilly lace valance
                    ruffle_r = 1.6 * math.sin(tu * math.pi * 6.0) * sv
                    r_cur = radius_cm * (1.0 + 0.016 * sv) - rib_sag * (radius_cm * 0.024) + ruffle_r * (radius_cm / 168.0)
                    z_cur = -drop_cm - rib_sag * (drop_cm * 0.042) - valance_cm * sv
                    th_loc = thickness_cm * 0.35

                lx, ly = r_cur * math.cos(ang), r_cur * math.sin(ang)
                row_t.append(bm.verts.new(loc_to_bl(lx, ly, z_cur)))
                row_b.append(bm.verts.new(loc_to_bl(lx * 0.996, ly * 0.996, z_cur - th_loc)))
                row_uv.append((tu, 1.0 - tv))
            grid_top.append(row_t)
            grid_bot.append(row_b)
            uv_grid.append(row_uv)

        for iv in range(n_v):
            for iu in range(n_u):
                f = bm.faces.new((grid_top[iv][iu], grid_top[iv][iu + 1], grid_top[iv + 1][iu + 1], grid_top[iv + 1][iu]))
                f.material_index = canopy_mat; f.smooth = True
                for lp, uvc in zip(f.loops, [uv_grid[iv][iu], uv_grid[iv][iu + 1], uv_grid[iv + 1][iu + 1], uv_grid[iv + 1][iu]]):
                    lp[uv_lay].uv = uvc
                f[uv_tag] = 1
                fb = bm.faces.new((grid_bot[iv][iu], grid_bot[iv + 1][iu], grid_bot[iv + 1][iu + 1], grid_bot[iv][iu + 1]))
                fb.material_index = canopy_mat; fb.smooth = True
                for lp, uvc in zip(fb.loops, [uv_grid[iv][iu], uv_grid[iv + 1][iu], uv_grid[iv + 1][iu + 1], uv_grid[iv][iu + 1]]):
                    lp[uv_lay].uv = uvc
                fb[uv_tag] = 1
        # Close outer edges along bottom hem cleanly
        for iu in range(n_u):
            fe = bm.faces.new((grid_top[n_v][iu], grid_top[n_v][iu + 1], grid_bot[n_v][iu + 1], grid_bot[n_v][iu]))
            fe.material_index = canopy_mat; fe.smooth = False
            for lp, uvc in zip(fe.loops, [uv_grid[n_v][iu], uv_grid[n_v][iu + 1], uv_grid[n_v][iu + 1], uv_grid[n_v][iu]]):
                lp[uv_lay].uv = uvc
            fe[uv_tag] = 1

        # Finer carved walnut rib + turned antique-brass rib tip finial + articulated brass stretcher!
        rib_pts = []
        for k in range(13):
            s = k / 12.0
            r_c = lerp(3.0, radius_cm + 2.5, s ** 0.90)
            z_c = -drop_cm * (s ** 1.44) - 1.4
            rib_pts.append(bl_to_ue(loc_to_bl(r_c * math.cos(a0), r_c * math.sin(a0), z_c)))
        rib_r = max(0.45, radius_cm * 0.0095)
        add_tube_path_ue(bm, rib_pts, [rib_r * (1.18 - 0.38 * (k / 12.0)) for k in range(13)], segs=10, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=2.8)
        # Turned antique-brass rib-tip acorn cap
        tip_p0 = rib_pts[-2]
        tip_p1 = bl_to_ue(loc_to_bl((radius_cm + 5.8) * math.cos(a0), (radius_cm + 5.8) * math.sin(a0), -drop_cm - 2.0))
        add_cylinder_ue(bm, tip_p0, tip_p1, rib_r * 1.18, rib_r * 0.30, segs=10, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

        if add_stretchers:
            hub_z = -drop_cm * 0.58
            p_hub = bl_to_ue(loc_to_bl(4.5 * math.cos(a0), 4.5 * math.sin(a0), hub_z))
            p_mid = rib_pts[7]
            add_cylinder_ue(bm, p_hub, p_mid, rib_r * 0.65, rib_r * 0.55, segs=8, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
            # Tiny brass hinge knuckle at mid-rib stretcher joint
            add_lathe_ue(bm, p_mid, [(rib_r * 1.25, -0.7), (rib_r * 1.45, 0.0), (rib_r * 1.25, 0.7)], segs=10, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

        if add_tassels:
            # 16 High-Craft Fluted Multi-Strand Bullion Silk Tassels (generous luxury silhouette!)
            for t_ang, t_sc in ((a0, 1.38), (0.5 * (a0 + a1), 1.15)):
                tx = (radius_cm + 0.8) * math.cos(t_ang)
                ty = (radius_cm + 0.8) * math.sin(t_ang)
                tz = -drop_cm - valance_cm * 0.88
                add_sculpted_bullion_tassel_ue(bm, uv_lay, uv_tag, bl_to_ue(loc_to_bl(tx, ty, tz)), scale=t_sc, rot_pyr_deg=rot_pyr_deg, mat_idx=brass_mat)

    # Ornate Multi-Tiered Turned Brass Sliding Runner Hub & Baroque Finial Spire!
    hub_h = drop_cm * 0.68
    hs = max(0.24, radius_cm / 168.0)
    add_lathe_ue(
        bm, apex_ue,
        [
            (2.8 * hs, -hub_h - 6.5 * hs), (5.0 * hs, -hub_h - 3.0 * hs), (6.8 * hs, -hub_h + 1.0 * hs),
            (5.4 * hs, -hub_h + 5.0 * hs), (3.6 * hs, -hub_h + 9.0 * hs), (3.4 * hs, -hub_h * 0.35),
            (7.8 * hs, -4.5 * hs), (11.2 * hs, 0.8 * hs), (8.4 * hs, 4.8 * hs), (4.4 * hs, 8.2 * hs),
        ],
        segs=24, mat_idx=brass_mat, smooth=True, rot_pyr_deg=rot_pyr_deg, flute_amp_cm=0.25 * hs, flute_freq=12,
        uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased",
    )
    fin_h = max(10.0, radius_cm * 0.24)
    add_lathe_ue(
        bm, apex_ue,
        [
            (7.6 * hs, 2.0 * hs), (5.2 * hs, fin_h * 0.18), (8.6 * hs, fin_h * 0.36), (6.0 * hs, fin_h * 0.48),
            (3.4 * hs, fin_h * 0.62), (4.8 * hs, fin_h * 0.72), (2.2 * hs, fin_h * 0.86), (0.30 * hs, fin_h),
        ],
        segs=20, mat_idx=brass_mat, smooth=True, rot_pyr_deg=rot_pyr_deg,
        uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth",
    )


# ---------------------------------------------------------------------------
# Mesh 1: SM_HM_PTP_GazeboPavilion (Nanite=True)
#   - Octagonal Flagstone Dais
#   - Ornate Victorian Cast-Iron & Forged Wrought-Iron S/C-Scrollwork Cantilever Parasol Standard
#   - Hero 3.36m Pagoda Parasol w/ RGBA Belgian Chantilly Lace & 16 Fluted Bullion Tassels
#   - Twin 36-seg Carved Fluted Stone Medici Urns w/ Twin Scrolled Handles & Paneled Gothic Plinths
#   - Museum-Grade 22-Petal Sculpted Botanical Heirloom Roses, Half-Open Buds, Compound Veined Leaves & Thorns!
# ---------------------------------------------------------------------------
def build_parasol_pavilion() -> tuple[bpy.types.Object, dict]:
    # Slots:
    #   0 = CryptArchStone   (M_HM_HP_CryptArchStone)
    #   1 = GateAshlar       (M_HM_A22_Ashlar)
    #   2 = ForgedGothicIron (M_HM_V8_ForgedGothicIron)
    #   3 = VineBark         (M_HM_V11_NaturalVineBark)
    #   4 = RoseBotanical    (M_HM_PTP_RoseBotanical — NEW 2K Photoreal Rose Petals & Veined Leaves!)
    #   5 = ParasolCanopy    (M_HM_PTP_ParasolCanopy — V4 RGBA Brocade + Galloon + Chantilly Lace!)
    #   6 = CarvedWood       (M_HM_PTP_CarvedWood — V4 French-Polished Figured Walnut!)
    #   7 = TeaServiceAtlas  (M_HM_PTP_TeaServiceAtlas — V4 Repoussé Brass!)
    bm, uv_lay, uv_tag = new_bm_with_layers()
    rng = random.Random(20261204)

    # 1) Crisp 2-Tier Carved Octagonal Radial Flagstone Dais (exact locked footprint!)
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

    # 2) Ornate Victorian Cast-Iron & Forged Wrought-Iron Scrollwork Cantilever Parasol Standard (NW 135 deg)
    mast_ang = math.radians(135.0)
    ca, sa = math.cos(mast_ang), math.sin(mast_ang)
    # Tangent perpendicular to radial direction for decorative wrought-iron reliefs
    ta_x, ta_y = -sa, ca
    mx, my = 148.0 * ca, 148.0 * sa

    # Paneled Carved Gothic Stone Counterweight Plinth (stepped base + corner pilasters + molded cornice cap!)
    add_box_ue(bm, (mx, my, 17.5), (48.0, 48.0, 15.0), rot_pyr_deg=(0.0, 135.0, 0.0), mat_idx=0, bevel_cm=1.5)
    add_box_ue(bm, (mx, my, 38.0), (35.0, 35.0, 28.0), rot_pyr_deg=(0.0, 135.0, 0.0), mat_idx=1, bevel_cm=1.0)
    # 4 corner Gothic stone pilasters framing recessed shaft panels
    for pi in range(4):
        pa = mast_ang + math.radians(pi * 90.0 + 45.0)
        add_box_ue(bm, (mx + 20.5 * math.cos(pa), my + 20.5 * math.sin(pa), 38.0), (7.5, 7.5, 27.5), rot_pyr_deg=(0.0, 135.0, 0.0), mat_idx=0, bevel_cm=0.7)
    add_box_ue(bm, (mx, my, 54.5), (44.0, 44.0, 6.2), rot_pyr_deg=(0.0, 135.0, 0.0), mat_idx=0, bevel_cm=1.4)

    # Sculpted Fluted Victorian Cast-Iron Lamp-Post Pedestal Base (Z = 57..102 cm) + Brass Lotus Collars!
    add_lathe_ue(
        bm, (mx, my, 57.5),
        [(17.5, 0.0), (16.5, 3.5), (12.8, 7.5), (14.2, 12.0), (10.2, 20.0), (9.4, 34.0), (11.5, 39.0), (7.8, 44.5)],
        segs=24, mat_idx=2, smooth=True, flute_amp_cm=0.55, flute_freq=12,
    )
    add_lathe_ue(bm, (mx, my, 96.5), [(10.8, 0.0), (11.8, 2.5), (9.4, 5.5), (8.2, 7.5)], segs=24, mat_idx=7, smooth=True, flute_amp_cm=0.35, flute_freq=16, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")

    # Gracefully Sweeping Twin-Chord Forged Wrought-Iron Swan-Neck Cantilever Arch (smooth 28-pt arch!)
    n_arch = 26
    outer_pts, inner_pts = [], []
    for k in range(n_arch + 1):
        t = k / float(n_arch)
        if t <= 0.44:
            s = t / 0.44
            r_c = lerp(148.0, 137.0, s * s)
            z_c = lerp(98.0, 248.0, s)
        else:
            s = (t - 0.44) / 0.56
            r_c = 137.0 * ((1.0 - s) ** 1.14)
            z_c = 248.0 + 82.0 * math.sin(s * math.pi * 0.52)
        outer_pts.append((r_c * ca, r_c * sa, z_c))
        off_in = lerp(16.5, 4.5, t)
        r_in = max(0.0, r_c - off_in * math.cos(t * math.pi * 0.42))
        z_in = z_c - off_in * math.sin(t * math.pi * 0.42) - 4.0 * (1.0 - t)
        inner_pts.append((r_in * ca, r_in * sa, z_in))

    add_tube_path_ue(bm, outer_pts, [lerp(3.8, 2.5, k / n_arch) for k in range(n_arch + 1)], segs=12, mat_idx=2, smooth=True)
    add_tube_path_ue(bm, inner_pts, [lerp(2.7, 1.9, k / n_arch) for k in range(n_arch + 1)], segs=10, mat_idx=2, smooth=True)

    # Hand-Forged Victorian Wrought-Iron S-Scroll Filigree Volutes between Twin Arch Chords (ZERO crude toothpicks!)
    for si in range(10):
        t0 = 0.04 + si * 0.088
        t1 = min(0.95, t0 + 0.085)
        scroll_pts = []
        for j in range(13):
            u = j / 12.0
            tk = lerp(t0, t1, u)
            idx_f = tk * n_arch
            i0 = min(n_arch - 1, int(idx_f))
            po = lerp_pt(outer_pts[i0], outer_pts[i0 + 1], idx_f - i0)
            pi = lerp_pt(inner_pts[i0], inner_pts[i0 + 1], idx_f - i0)
            # Graceful S-scroll oscillating cleanly between outer & inner chords with tight curled volute tips!
            w_s = 0.5 + 0.44 * math.sin((u - 0.5) * math.pi * 1.65) * (1.0 if si % 2 == 0 else -1.0)
            p_cur = lerp_pt(pi, po, clamp01(w_s))
            scroll_pts.append(p_cur)
        add_tube_path_ue(bm, scroll_pts, [1.25] * len(scroll_pts), segs=8, mat_idx=2, smooth=True)
        # Decorative turned antique-brass rosette collar bands at 4 rhythm points along the swan-neck!
        if si in (1, 4, 7, 9):
            mid_idx = min(n_arch, int(round(lerp(t0, t1, 0.5) * n_arch)))
            p_m = lerp_pt(outer_pts[mid_idx], inner_pts[mid_idx], 0.5)
            add_lathe_ue(bm, p_m, [(6.5, -2.0), (7.6, 0.0), (6.5, 2.0)], segs=16, mat_idx=7, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")

    # Ornate Forged-Iron Swan-Neck Spandrel Console Bracket w/ Twin Curled Volutes supporting the overhead bend!
    brace_ctrl = [(134.0 * ca, 134.0 * sa, 184.0), (118.0 * ca, 118.0 * sa, 224.0), (96.0 * ca, 96.0 * sa, 260.0), (68.0 * ca, 68.0 * sa, 286.0)]
    brace_pts = catmull_rom_chain(brace_ctrl, 18)
    add_tube_path_ue(bm, brace_pts, [lerp(2.2, 1.5, k / 17.0) for k in range(18)], segs=8, mat_idx=2, smooth=True)
    # Two curled iron C-volute medallions nestled cleanly inside the spandrel triangle
    for (vr, vz, rad_v) in ((120.0, 236.0, 12.5), (96.0, 268.0, 10.0)):
        c_pts = []
        for j in range(19):
            a = (j / 18.0) * math.pi * 2.25
            rr_s = rad_v * (1.0 - 0.52 * (j / 18.0))
            c_pts.append(((vr + rr_s * math.cos(a)) * ca, (vr + rr_s * math.cos(a)) * sa, vz + rr_s * math.sin(a)))
        add_tube_path_ue(bm, c_pts, [1.15] * len(c_pts), segs=6, mat_idx=2, smooth=True)

    # 3) Hero Grand 8-Ribbed Scalloped Victorian Gothic Courtyard Parasol Canopy (exact locked apex Z=326, R=168!)
    add_parasol_canopy_ue(
        bm, uv_lay, uv_tag,
        apex_ue=(0.0, 0.0, 326.0), radius_cm=168.0, drop_cm=78.0, valance_cm=19.0, n_gores=8,
        canopy_mat=5, wood_mat=6, brass_mat=7, rot_pyr_deg=(0.0, 22.5, 0.0),
        add_tassels=True, add_stretchers=True, thickness_cm=0.85,
    )

    # 4) Twin Museum-Grade Carved Gothic Fluted Stone Medici Urns (NE 45 deg & SW 225 deg!)
    for urn_idx, urn_ang_deg in enumerate((45.0, 225.0)):
        ua = math.radians(urn_ang_deg)
        ux, uy = 148.0 * math.cos(ua), 148.0 * math.sin(ua)
        # Paneled Carved Gothic Stone Pedestal Plinth (Z = 12..50 cm)
        add_box_ue(bm, (ux, uy, 17.0), (36.0, 36.0, 11.0), rot_pyr_deg=(0.0, urn_ang_deg, 0.0), mat_idx=0, bevel_cm=1.3)
        add_box_ue(bm, (ux, uy, 33.5), (24.5, 24.5, 22.5), rot_pyr_deg=(0.0, urn_ang_deg, 0.0), mat_idx=1, bevel_cm=0.9)
        for pi in range(4):
            pa = ua + math.radians(pi * 90.0 + 45.0)
            add_box_ue(bm, (ux + 14.5 * math.cos(pa), uy + 14.5 * math.sin(pa), 33.5), (5.5, 5.5, 21.5), rot_pyr_deg=(0.0, urn_ang_deg, 0.0), mat_idx=0, bevel_cm=0.6)
        add_box_ue(bm, (ux, uy, 46.8), (32.5, 32.5, 4.8), rot_pyr_deg=(0.0, urn_ang_deg, 0.0), mat_idx=0, bevel_cm=1.1)

        # 36-Segment Classical Carved Gadrooned Fluted Stone Medici Urn (Z = 49..76 cm!)
        add_lathe_ue(
            bm, (ux, uy, 49.0),
            [
                (12.2, 0.0), (13.4, 2.2), (10.5, 4.2), (7.6, 6.8), (9.8, 9.2),
                (14.5, 13.5), (16.8, 17.8), (16.0, 21.2), (18.6, 24.4), (19.6, 26.2),
                (18.0, 27.6), (15.4, 26.5), (13.8, 22.0), (3.0, 19.5),
            ],
            segs=36, mat_idx=0, smooth=True, flute_amp_cm=0.65, flute_freq=18,
        )
        # Beaded antique-bronze/stone decorative collar molding around urn waist
        add_lathe_ue(bm, (ux, uy, 69.5), [(16.2, -0.6), (17.0, 0.0), (16.2, 0.6)], segs=36, mat_idx=1, smooth=True, close_profile_loop=True)
        # Twin Sculpted Classical Scrolled Medici Side Handles!
        for h_side in (-1.0, 1.0):
            ha = ua + math.pi * 0.5 * h_side
            hca, hsa = math.cos(ha), math.sin(ha)
            h_ctrl = [
                (ux + 15.2 * hca, uy + 15.2 * hsa, 63.0),
                (ux + 21.5 * hca, uy + 21.5 * hsa, 64.5),
                (ux + 22.8 * hca, uy + 22.8 * hsa, 71.5),
                (ux + 18.2 * hca, uy + 18.2 * hsa, 74.5),
            ]
            add_tube_path_ue(bm, catmull_rom_chain(h_ctrl, 16), [1.45 - 0.30 * (k / 15.0) for k in range(16)], segs=10, mat_idx=0, smooth=True)

        # Dark Organic Mossy Earth Soil Bed recessed slightly inside Medici Urn (covered richly by lush rose foliage!)
        add_lathe_ue(bm, (ux, uy, 68.5), [(15.0, 0.0), (14.2, 2.6), (9.8, 5.2), (4.2, 6.4), (0.8, 6.8)], segs=18, mat_idx=3, smooth=True, flute_amp_cm=0.35, flute_freq=7)

        # Lush, Full, Overflowing Victorian Botanical Rose Arrangement in Medici Urn (ZERO exposed flat soil!)
        # 1) 18 Layered Arched Compound 3-Leaflet Veined Dark-Emerald Rose Foliage Sprays blanketing soil & spilling over rim!
        for li in range(18):
            la = ua + math.radians(li * 20.0 + urn_idx * 19.0)
            r_l = 4.2 + (li % 3) * 4.0
            z_l = 73.2 + (li % 3) * 1.8
            add_compound_rose_leaf_spray_ue(bm, uv_lay, uv_tag, (ux + r_l * math.cos(la), uy + r_l * math.sin(la), z_l), (rng.uniform(14, 38), math.degrees(la), rng.uniform(-14, 14)), scale=rng.uniform(1.05, 1.38), leaf_mat=4, vine_mat=3)
        # 2) 6 Lush Sculpted 26-Petal Heirloom Roses at natural staggered heights + 5 Graceful Half-Open Rosebuds!
        bloom_layout = [
            ( 1.2,  15.0, 81.8, 1.38,   8.0, False),  # Tall hero centerpiece bloom
            ( 7.2,  65.0, 79.2, 1.22,  26.0, False),
            ( 7.8, 138.0, 78.6, 1.18,  30.0, False),
            ( 8.2, 212.0, 78.4, 1.20,  32.0, False),
            ( 8.0, 285.0, 78.0, 1.15,  30.0, False),
            ( 8.8, 345.0, 77.2, 1.12,  36.0, False),
            ( 5.4, 102.0, 84.0, 1.05,  18.0, True),   # Tall slender arching rosebud
            (11.6,  32.0, 76.8, 0.98,  48.0, True),   # Rim-spilling rosebud
            (11.8, 174.0, 76.4, 0.96,  50.0, True),   # Rim-spilling rosebud
            (11.4, 250.0, 76.8, 0.98,  46.0, True),   # Rim-spilling rosebud
            ( 5.0, 310.0, 83.4, 0.95,  16.0, True),   # Upper inner bud
        ]
        for bi, (br, ba_deg, bz, bsc, bpit, is_bud) in enumerate(bloom_layout):
            ba = ua + math.radians(ba_deg + urn_idx * 35.0)
            bx, by = ux + br * math.cos(ba), uy + br * math.sin(ba)
            add_cylinder_ue(bm, (ux + br * 0.40 * math.cos(ba), uy + br * 0.40 * math.sin(ba), 72.0), (bx, by, bz - 1.4), 0.42, 0.32, segs=6, mat_idx=3, smooth=True)
            add_botanical_garden_rose_ue(bm, uv_lay, uv_tag, (bx, by, bz), scale=bsc, rot_pyr_deg=(bpit, math.degrees(ba), rng.uniform(-12, 12)), petal_mat=4, vine_mat=3, is_bud=is_bud, seed=urn_idx * 40 + bi)
        # 3) 4 Cascading Gnarled Thorny Rose Tendrils arching CLEANLY OVER the fluted stone rim (ZERO rim clipping!)
        for ti in range(4):
            ta = ua + math.radians(ti * 90.0 + 38.0)  # Offset cleanly away from Medici side handles!
            t_ctrl = [
                (ux + 10.5 * math.cos(ta), uy + 10.5 * math.sin(ta), 74.5),
                (ux + 17.5 * math.cos(ta), uy + 17.5 * math.sin(ta), 78.6),  # Arches cleanly OVER lip Z=76.6!
                (ux + 21.8 * math.cos(ta + 0.06), uy + 21.8 * math.sin(ta + 0.06), 72.5),
                (ux + 22.4 * math.cos(ta + 0.14), uy + 22.4 * math.sin(ta + 0.14), 56.0),
                (ux + 19.6 * math.cos(ta + 0.22), uy + 19.6 * math.sin(ta + 0.22), 38.0),
            ]
            t_pts = catmull_rom_chain(t_ctrl, 16)
            add_tube_path_ue(bm, t_pts, [lerp(0.82, 0.34, k / 15.0) for k in range(16)], segs=6, mat_idx=3, smooth=True)
            for tk in (5, 9, 13):
                add_compound_rose_leaf_spray_ue(bm, uv_lay, uv_tag, t_pts[tk], (58.0, math.degrees(ta) + (28 if tk % 2 == 0 else -28), 0.0), scale=0.84, leaf_mat=4, vine_mat=3)
                add_curved_vine_thorn_ue(bm, t_pts[tk], (math.cos(ta), math.sin(ta), -0.3), scale=0.85, vine_mat=3)
            if ti % 2 == 0:
                add_botanical_garden_rose_ue(bm, uv_lay, uv_tag, t_pts[10], scale=0.84, rot_pyr_deg=(70.0, math.degrees(ta), 0.0), petal_mat=4, vine_mat=3, is_bud=True, seed=90 + ti)

    # 5) Lush Climbing Gnarled Thorny Rose Vines coiling organically up the NW Wrought-Iron Parasol Standard!
    for v_strand, (spin_off, rad_mul, r_scale) in enumerate(((0.0, 1.0, 1.0), (2.4, 0.78, 0.72))):
        v_pts, v_rads = [], []
        n_v = 34
        for k in range(n_v):
            t = k / float(n_v - 1)
            idx_f = t * (n_arch - 2)
            i0 = min(n_arch - 1, int(idx_f))
            p_base = lerp_pt(outer_pts[i0], outer_pts[i0 + 1], idx_f - i0)
            spin = spin_off + t * math.tau * 3.2
            rad_o = 11.2 * rad_mul * (1.0 - 0.35 * t)
            vx = p_base[0] + rad_o * math.cos(spin)
            vy = p_base[1] + rad_o * math.sin(spin)
            vz = p_base[2] + 2.8 * math.sin(spin)
            v_pts.append((vx, vy, vz))
            v_rads.append(lerp(2.1 * r_scale, 0.75 * r_scale, t))
            if k >= 3 and k % 3 == 0:
                add_curved_vine_thorn_ue(bm, (vx, vy, vz), (math.cos(spin), math.sin(spin), 0.1), scale=1.15, vine_mat=3)
            if k >= 4 and k % 4 == (1 if v_strand == 0 else 3):
                add_compound_rose_leaf_spray_ue(bm, uv_lay, uv_tag, (vx, vy, vz), (rng.uniform(25, 55), math.degrees(spin) + rng.uniform(-25, 25), 0.0), scale=rng.uniform(0.95, 1.25), leaf_mat=4, vine_mat=3)
            if v_strand == 0 and k in (5, 9, 13, 17, 21, 25, 29):
                add_botanical_garden_rose_ue(bm, uv_lay, uv_tag, (vx + 1.8 * math.cos(spin), vy + 1.8 * math.sin(spin), vz), scale=rng.uniform(1.0, 1.25), rot_pyr_deg=(rng.uniform(45, 75), math.degrees(spin), 0.0), petal_mat=4, vine_mat=3, is_bud=(k in (9, 21, 29)), seed=200 + k)
            elif v_strand == 1 and k in (7, 15, 23):
                add_botanical_garden_rose_ue(bm, uv_lay, uv_tag, (vx + 1.5 * math.cos(spin), vy + 1.5 * math.sin(spin), vz), scale=rng.uniform(0.88, 1.05), rot_pyr_deg=(rng.uniform(40, 72), math.degrees(spin), 0.0), petal_mat=4, vine_mat=3, is_bud=True, seed=300 + k)
        add_tube_path_ue(bm, v_pts, v_rads, segs=7, mat_idx=3, smooth=True)

    mats = [
        "CryptArchStone", "GateAshlar", "ForgedGothicIron", "VineBark",
        "RoseBotanical", "ParasolCanopy", "CarvedWood", "TeaServiceAtlas",
    ]
    return finalize_bmesh_object(bm, "SM_HM_PTP_GazeboPavilion", mats, uv_lay, uv_tag, FBX_DIR / "SM_HM_PTP_GazeboPavilion.fbx")


# ---------------------------------------------------------------------------
# REAL 3D PHYSICALLY DIAMOND-TUFTED VICTORIAN GOTHIC SALON CHAIR!
# (Preserves EXACT 46.2 cm seat crown & open waist clearance for all 3 Meshy dolls!)
# ---------------------------------------------------------------------------
def eval_diamond_tuft_height(u_t: float, v_t: float) -> tuple[float, bool]:
    """Exact matching diamond-tuft displacement synchronized 1:1 with T_HM_PTP_TuftedVelvet UV grid!
    Returns (disp_01 in [0..1] where 1.0 = puff crown and 0.0 = deep recessed button dimple, is_button_center).
    Note: v_t in [0.30..0.96] maps to PIL y_frac = (1.0 - v_t) / 0.72!
    """
    du = u_t * 4.0
    dv = ((1.0 - v_t) / 0.72) * 3.0
    p1 = (du + dv) % 1.0 - 0.5
    p2 = (du - dv) % 1.0 - 0.5
    d_btn = math.hypot(p1, p2)
    crease = min(1.0, math.exp(-((abs(p1) / 0.065) ** 2)) + math.exp(-((abs(p2) / 0.065) ** 2)))
    dimple = math.exp(-((d_btn / 0.145) ** 2))
    puff = clamp01(1.0 - 0.78 * dimple - 0.24 * crease * (1.0 - dimple))
    return puff, (d_btn < 0.06)


def add_victorian_cameo_chair_ue(
    bm, uv_lay, uv_tag, center_ue, face_yaw_deg, back_offset_cm,
    wood_mat, velvet_mat, brass_mat,
):
    cx, cy, cz = center_ue
    yr = math.radians(face_yaw_deg)
    cy_m, sy_m = math.cos(yr), math.sin(yr)

    def to_w(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (cx + lx * cy_m - ly * sy_m, cy + lx * sy_m + ly * cy_m, cz + lz)

    seat_apron_z = 42.0
    # 1) 4 Sculpted Baroque S-Curved Cabriole Legs w/ Knee Acanthus Scrolls & Scroll-Claw Feet!
    leg_defs = [
        ( 18.5, -19.5,  21.8, -21.8,  19.0, -19.5, True),
        ( 18.5,  19.5,  21.8,  21.8,  19.0,  19.5, True),
        (-back_offset_cm + 2.5, -17.5, -back_offset_cm - 1.5, -19.2, -back_offset_cm - 3.0, -19.5, False),
        (-back_offset_cm + 2.5,  17.5, -back_offset_cm - 1.5,  19.2, -back_offset_cm - 3.0,  19.5, False),
    ]
    for tx, ty, mx, my, bx, by, is_front in leg_defs:
        ctrl = [
            to_w(bx, by, 0.8),
            to_w(lerp(bx, mx, 0.40), lerp(by, my, 0.40), 10.5),
            to_w(mx, my, 24.5),
            to_w(lerp(mx, tx, 0.55), lerp(my, ty, 0.55), 35.0),
            to_w(tx, ty, seat_apron_z),
        ]
        pts = catmull_rom_chain(ctrl, 16)
        rads = [lerp(1.45, 3.25, (k / 15.0) ** 0.85) + (0.45 * math.sin((k / 15.0) * math.pi) if k > 7 else 0.0) for k in range(16)]
        add_tube_path_ue(bm, pts, rads, segs=12, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=1.8)
        # Carved Baroque scroll-toe foot resting flush at Z=0 + ankle collar ring
        add_lathe_ue(bm, to_w(bx, by, 0.0), [(2.3, 0.0), (2.7, 1.2), (2.1, 2.5), (1.55, 3.6)], segs=14, mat_idx=wood_mat, smooth=True, flute_amp_cm=0.14, flute_freq=8, uv_lay=uv_lay, uv_tag=uv_tag)
        # Carved knee acanthus volute boss on front cabriole legs!
        if is_front:
            k_ang = math.degrees(math.atan2(my, mx)) + face_yaw_deg
            add_lathe_ue(bm, to_w(mx * 1.02, my * 1.02, 34.5), [(2.2, 0.0), (2.9, 1.8), (2.4, 3.8), (1.2, 5.2)], segs=12, mat_idx=wood_mat, smooth=True, rot_pyr_deg=(12.0, k_ang, 0.0), flute_amp_cm=0.22, flute_freq=6, uv_lay=uv_lay, uv_tag=uv_tag)

    # Curved Carved H-Stretchers bracing legs cleanly + central turned walnut finial drop
    add_tube_path_ue(bm, catmull_rom_chain([to_w(-back_offset_cm - 1.5, -18.5, 14.5), to_w(0.0, -19.8, 16.0), to_w(20.0, -20.2, 14.5)], 10), [1.35 + 0.3 * math.sin(k / 9.0 * math.pi) for k in range(10)], segs=10, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    add_tube_path_ue(bm, catmull_rom_chain([to_w(-back_offset_cm - 1.5,  18.5, 14.5), to_w(0.0,  19.8, 16.0), to_w(20.0,  20.2, 14.5)], 10), [1.35 + 0.3 * math.sin(k / 9.0 * math.pi) for k in range(10)], segs=10, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    add_tube_path_ue(bm, catmull_rom_chain([to_w(-2.0, -19.2, 15.6), to_w(-5.5, 0.0, 18.2), to_w(-2.0, 19.2, 15.6)], 12), [1.35 + 0.5 * math.sin(k / 11.0 * math.pi) for k in range(12)], segs=10, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    add_lathe_ue(bm, to_w(-5.5, 0.0, 15.5), [(0.4, 0.0), (1.8, 2.2), (2.4, 4.2), (1.4, 6.2), (0.3, 8.2)], segs=12, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)

    # 2) Double-Molded Serpentine Carved Walnut Seat Apron Frame + Carved Central Front Shell Medallion!
    n_seg = 40
    apron_x_mid = 0.5 * (21.5 - back_offset_cm)
    rx_seat = 0.5 * (21.5 + back_offset_cm)
    ry_seat = 22.8

    def seat_contour(ang: float, inset: float = 0.0) -> tuple[float, float]:
        ca, sa = math.cos(ang), math.sin(ang)
        taper = 1.0 + 0.09 * ca
        return (apron_x_mid + (rx_seat - inset) * ca, (ry_seat * taper - inset) * sa)

    # Richer double-beaded stepped apron molding
    prof_apron = [(-0.2, 38.0), (0.7, 39.2), (0.35, 40.5), (1.05, 42.0), (0.75, 43.4), (0.35, 44.3), (-2.6, 44.3), (-2.8, 39.0)]
    a_rings = []
    for rad_off, zl in prof_apron:
        ring = []
        for s in range(n_seg):
            ang = (s / float(n_seg)) * math.tau
            # Gentle graceful serpentine dip along front apron center
            front_dip = -1.6 * (max(0.0, math.cos(ang)) ** 4) if zl < 41.0 else 0.0
            lx, ly = seat_contour(ang, inset=-rad_off)
            ring.append(bm.verts.new(ue_to_bl(*to_w(lx, ly, zl + front_dip))))
        a_rings.append(ring)
    for ri in range(len(a_rings)):
        r0, r1 = a_rings[ri], a_rings[(ri + 1) % len(a_rings)]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = wood_mat; f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(s / n_seg * 3.0, ri / 8.0), ((s + 1) / n_seg * 3.0, ri / 8.0), ((s + 1) / n_seg * 3.0, (ri + 1) / 8.0), (s / n_seg * 3.0, (ri + 1) / 8.0)]):
                lp[uv_lay].uv = (uu, vv)
            f[uv_tag] = 1
    # Carved Baroque shell cartouche + antique-brass rose boss centering front seat apron!
    fx_a, fy_a = seat_contour(0.0, inset=-0.9)
    add_lathe_ue(bm, to_w(fx_a + 0.6, fy_a, 39.6), [(3.2, 0.0), (3.8, 0.9), (2.8, 1.8), (1.0, 2.2)], segs=16, mat_idx=wood_mat, smooth=True, rot_pyr_deg=(90.0, face_yaw_deg, 0.0), flute_amp_cm=0.35, flute_freq=9, uv_lay=uv_lay, uv_tag=uv_tag)
    add_lathe_ue(bm, to_w(fx_a + 1.8, fy_a, 39.6), [(1.4, 0.0), (1.5, 0.5), (0.6, 0.9)], segs=12, mat_idx=brass_mat, smooth=True, rot_pyr_deg=(90.0, face_yaw_deg, 0.0), uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")

    # 3) REAL 3D PHYSICALLY DIAMOND-TUFTED VELVET SEAT CUSHION (Crown strictly locked at Z = 46.2 cm!)
    n_c_rad = 10
    cush_rings, cush_uvs = [], []
    for ri in range(n_c_rad):
        step_r = 1.0 - (ri / float(n_c_rad)) * 0.90  # 1.0 at rim -> 0.10 near center
        # Smooth domed pillow profile peaking at 46.25 cm
        base_z = 43.85 + 2.40 * math.sin((1.0 - step_r) * math.pi * 0.52)
        ring, ruvs = [], []
        for s in range(n_seg):
            ang = (s / float(n_seg)) * math.tau
            lx_e, ly_e = seat_contour(ang, inset=1.7)
            lx = lerp(apron_x_mid, lx_e, step_r)
            ly = ly_e * step_r
            u_t = clamp01(0.5 + ((lx - apron_x_mid) / (rx_seat * 2.1)))
            v_t = 0.30 + 0.66 * clamp01(0.5 + (ly / (ry_seat * 2.2)))
            puff, _ = eval_diamond_tuft_height(u_t, v_t)
            # Physically displace cushion vertices into REAL 3D diamond puffs & pinched dimples!
            edge_fade = smoothstep(0.08, 0.32, 1.0 - step_r)
            z_3d = base_z - (1.0 - puff) * 0.95 * edge_fade
            ring.append(bm.verts.new(ue_to_bl(*to_w(lx, ly, z_3d))))
            ruvs.append((u_t, v_t))
        cush_rings.append(ring)
        cush_uvs.append(ruvs)
    puff_c, _ = eval_diamond_tuft_height(0.5, 0.63)
    v_center = bm.verts.new(ue_to_bl(*to_w(apron_x_mid, 0.0, 46.25 - (1.0 - puff_c) * 0.95)))
    for ri in range(n_c_rad - 1):
        r0, r1 = cush_rings[ri], cush_rings[ri + 1]
        u0, u1 = cush_uvs[ri], cush_uvs[ri + 1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = velvet_mat; f.smooth = True
            for lp, uvc in zip(f.loops, [u0[s], u0[sn], u1[sn], u1[s]]):
                lp[uv_lay].uv = uvc
            f[uv_tag] = 1
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        f = bm.faces.new((cush_rings[-1][s], cush_rings[-1][sn], v_center))
        f.material_index = velvet_mat; f.smooth = True
        for lp, uvc in zip(f.loops, [cush_uvs[-1][s], cush_uvs[-1][sn], (0.5, 0.63)]):
            lp[uv_lay].uv = uvc
        f[uv_tag] = 1
    f_bot = bm.faces.new(list(reversed(cush_rings[0])))
    f_bot.material_index = wood_mat; f_bot.smooth = False
    for lp in f_bot.loops: lp[uv_lay].uv = (0.5, 0.5)
    f_bot[uv_tag] = 1

    # Real 3D Recessed Antique-Brass Rimmed Velvet Upholstery Buttons at exact diamond intersections on seat!
    for iu_b in range(-2, 3):
        for iv_b in range(-2, 3):
            if (iu_b + iv_b) % 2 != 0:
                continue
            u_b = 0.5 + iu_b * 0.125
            v_b = 0.64 + iv_b * 0.120
            lx_b = apron_x_mid + (u_b - 0.5) * (rx_seat * 2.1)
            ly_b = ((v_b - 0.30) / 0.66 - 0.5) * (ry_seat * 2.2)
            # Only place inside seat ellipse with margin
            if ((lx_b - apron_x_mid) / (rx_seat * 0.72)) ** 2 + (ly_b / (ry_seat * 0.72)) ** 2 <= 1.0:
                r_frac = math.hypot((lx_b - apron_x_mid) / max(1.0, rx_seat), ly_b / max(1.0, ry_seat))
                bz_btn = 43.85 + 2.40 * math.sin((1.0 - r_frac) * math.pi * 0.52) - 0.85
                add_lathe_ue(bm, to_w(lx_b, ly_b, bz_btn), [(0.82, 0.0), (0.76, 0.38), (0.25, 0.58)], segs=10, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # 32 Tightly Spaced Authentic Antique-Brass Nailhead Upholstery Tacks ringing the seat welt!
    for ti in range(32):
        ang = (ti / 32.0) * math.tau
        lx, ly = seat_contour(ang, inset=0.85)
        add_lathe_ue(bm, to_w(lx, ly, 44.32), [(0.62, 0.0), (0.58, 0.36), (0.20, 0.58)], segs=8, mat_idx=brass_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # 4) Sculpted Open-Waist Side Stiles + Double-Molded Beaded Cameo Medallion + CARVED BAROQUE CREST CROWN!
    bx_base = -back_offset_cm
    for side in (-1.0, 1.0):
        st_ctrl = [
            to_w(bx_base + 1.5, side * 17.5, 42.0),
            to_w(bx_base - 1.2, side * 18.2, 56.0),
            to_w(bx_base - 3.6, side * 19.3, 74.0),
            to_w(bx_base - 5.4, side * 18.2, 93.0),
            to_w(bx_base - 6.8, side * 12.2, 108.0),
            to_w(bx_base - 7.4, side * 2.5,  114.2),
        ]
        st_pts = catmull_rom_chain(st_ctrl, 18)
        add_tube_path_ue(bm, st_pts, [lerp(2.6, 1.8, k / 17.0) for k in range(18)], segs=12, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=2.4)
        # Sculpted Baroque side acanthus scroll ear where stile meets lower cameo shoulder
        ear_ctrl = [
            to_w(bx_base - 3.0, side * 19.2, 69.0),
            to_w(bx_base - 3.5, side * 22.0, 74.5),
            to_w(bx_base - 4.0, side * 20.6, 79.5),
            to_w(bx_base - 4.4, side * 18.2, 81.5),
        ]
        add_tube_path_ue(bm, catmull_rom_chain(ear_ctrl, 12), [1.35, 1.25, 1.1, 0.95, 0.9, 0.85, 0.8, 0.8, 0.85, 0.9, 1.0, 1.1], segs=8, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)

    cam_zc, cam_ry, cam_rz = 88.0, 15.6, 21.0
    n_c = 36

    def cameo_pt(ang: float, r_mul: float, x_thick: float) -> tuple[float, float, float]:
        ca, sa = math.cos(ang), math.sin(ang)
        z_rel = cam_rz * sa * r_mul
        if sa > 0.0:
            z_rel += 2.6 * (sa ** 3) * r_mul
        y_rel = cam_ry * ca * r_mul * (1.0 - 0.14 * max(0.0, sa))
        z_abs = cam_zc + z_rel
        x_back = bx_base - 1.8 - 0.088 * (z_abs - 46.0)
        return (x_back + x_thick, y_rel, z_abs)

    # Double-Molded Stepped Carved Walnut Cameo Frame Hoop
    hoop_prof = [(1.14, 2.3), (1.19, 1.2), (1.18, 0.0), (1.19, -1.2), (1.14, -2.3), (1.02, -2.5), (0.94, -1.8), (0.94, 1.8), (1.02, 2.5)]
    h_rings = [[bm.verts.new(ue_to_bl(*to_w(*cameo_pt((s / float(n_c)) * math.tau, rm, xt)))) for s in range(n_c)] for rm, xt in hoop_prof]
    for ri in range(len(h_rings)):
        r0, r1 = h_rings[ri], h_rings[(ri + 1) % len(h_rings)]
        for s in range(n_c):
            sn = (s + 1) % n_c
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = wood_mat; f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(s / n_c * 3.0, ri / 9.0), ((s + 1) / n_c * 3.0, ri / 9.0), ((s + 1) / n_c * 3.0, (ri + 1) / 9.0), (s / n_c * 3.0, (ri + 1) / 9.0)]):
                lp[uv_lay].uv = (uu, vv)
            f[uv_tag] = 1

    # WATERTIGHT CLOSED REAL 3D PHYSICALLY DIAMOND-TUFTED VELVET CAMEO BACKREST PAD (deeper 1.65 cm 3D diamond tufts!)
    rim_ring = [bm.verts.new(ue_to_bl(*to_w(*cameo_pt((s / float(n_c)) * math.tau, 0.97, 0.0)))) for s in range(n_c)]
    rim_uvs  = [(clamp01(0.5 + 0.44 * math.cos((s / float(n_c)) * math.tau)), 0.30 + 0.66 * clamp01(0.5 + 0.44 * math.sin((s / float(n_c)) * math.tau))) for s in range(n_c)]
    for side_sign in (1.0, -1.0):
        pad_rings, pad_uvs = [rim_ring], [rim_uvs]
        for rm_idx in range(1, 11):
            rm = 0.97 - (rm_idx / 10.5) * 0.89
            base_xt = (1.1 + 3.05 * math.sin((1.0 - rm) * math.pi * 0.54)) * side_sign
            ring, ruvs = [], []
            for s in range(n_c):
                a = (s / float(n_c)) * math.tau
                u_t = clamp01(0.5 + 0.44 * math.cos(a) * rm)
                v_t = 0.30 + 0.66 * clamp01(0.5 + 0.44 * math.sin(a) * rm)
                puff, _ = eval_diamond_tuft_height(u_t, v_t)
                # Pronounced 1.65 cm 3D sculpted diamond tufting on front face (+1) & subtle tufted back (-1)!
                tuft_off = (1.0 - puff) * 1.65 * smoothstep(0.08, 0.30, 1.0 - rm) if side_sign > 0 else 0.0
                ring.append(bm.verts.new(ue_to_bl(*to_w(*cameo_pt(a, rm, base_xt - tuft_off)))))
                ruvs.append((u_t, v_t))
            pad_rings.append(ring)
            pad_uvs.append(ruvs)
        puff_0, _ = eval_diamond_tuft_height(0.5, 0.63)
        vc_xt = (4.15 - ((1.0 - puff_0) * 1.65 if side_sign > 0 else 0.0)) * side_sign
        vc_pad = bm.verts.new(ue_to_bl(*to_w(*cameo_pt(0.0, 0.0, vc_xt))))
        for ri in range(len(pad_rings) - 1):
            r0, r1 = pad_rings[ri], pad_rings[ri + 1]
            u0, u1 = pad_uvs[ri], pad_uvs[ri + 1]
            for s in range(n_c):
                sn = (s + 1) % n_c
                vf = (r0[s], r0[sn], r1[sn], r1[s]) if side_sign > 0 else (r0[s], r1[s], r1[sn], r0[sn])
                uf = [u0[s], u0[sn], u1[sn], u1[s]] if side_sign > 0 else [u0[s], u1[s], u1[sn], u0[sn]]
                f = bm.faces.new(vf)
                f.material_index = velvet_mat; f.smooth = True
                for lp, uvc in zip(f.loops, uf): lp[uv_lay].uv = uvc
                f[uv_tag] = 1
        for s in range(n_c):
            sn = (s + 1) % n_c
            vf = (pad_rings[-1][s], pad_rings[-1][sn], vc_pad) if side_sign > 0 else (pad_rings[-1][sn], pad_rings[-1][s], vc_pad)
            uf = [pad_uvs[-1][s], pad_uvs[-1][sn], (0.5, 0.63)] if side_sign > 0 else [pad_uvs[-1][sn], pad_uvs[-1][s], (0.5, 0.63)]
            f = bm.faces.new(vf)
            f.material_index = velvet_mat; f.smooth = True
            for lp, uvc in zip(f.loops, uf): lp[uv_lay].uv = uvc
            f[uv_tag] = 1

    # 3D Recessed Brass Upholstery Buttons seated EXACTLY at the UV diamond dimple minima ((k_u + k_v) % 2 == 1)!
    for k_u in range(1, 8):
        for k_v in range(1, 6):
            if (k_u + k_v) % 2 == 0:
                continue
            u_b = k_u * 0.125
            v_b = 1.0 - k_v * 0.120
            nx_uv = (u_b - 0.5) / 0.44
            ny_uv = ((v_b - 0.30) / 0.66 - 0.5) / 0.44
            rm_b = math.hypot(nx_uv, ny_uv)
            if rm_b <= 0.72:
                ang_b = math.atan2(ny_uv, nx_uv)
                xt_b = 1.1 + 3.05 * math.sin((1.0 - rm_b) * math.pi * 0.54) - 1.55
                px_b, py_b, pz_b = cameo_pt(ang_b, rm_b, xt_b)
                add_lathe_ue(bm, to_w(px_b, py_b, pz_b), [(0.82, 0.0), (0.76, 0.36), (0.24, 0.56)], segs=10, mat_idx=brass_mat, smooth=True, rot_pyr_deg=(90.0, face_yaw_deg, 0.0), uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # 20 Tightly Spaced Antique-Brass Nailheads encircling the cameo bezel!
    for ti in range(20):
        a = (ti / 20.0) * math.tau
        px, py, pz = cameo_pt(a, 1.04, 2.25)
        add_lathe_ue(bm, to_w(px, py, pz), [(0.55, 0.0), (0.52, 0.34), (0.18, 0.52)], segs=8, mat_idx=brass_mat, smooth=True, rot_pyr_deg=(90.0, face_yaw_deg, 0.0), uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # SCULPTED BAROQUE FLORAL SCROLLWORK CREST CROWN (100% REPLACING THE OLD POINTY WOOD CONE!)
    cx_f, cy_f, cz_f = cameo_pt(math.pi * 0.5, 1.10, 0.0)
    # 1) Twin Symmetrical Sweeping Baroque C-Scroll Acanthus Volutes framing the crown!
    for side in (-1.0, 1.0):
        crest_ctrl = [
            to_w(cx_f - 0.4, side * 12.2, cz_f - 4.8),
            to_w(cx_f - 0.6, side * 10.6, cz_f + 0.8),
            to_w(cx_f - 0.5, side *  5.6, cz_f + 4.8),
            to_w(cx_f - 0.3, side *  2.4, cz_f + 2.8),
            to_w(cx_f - 0.2, side *  4.2, cz_f + 0.8),
        ]
        c_pts = catmull_rom_chain(crest_ctrl, 16)
        add_tube_path_ue(bm, c_pts, [lerp(1.9, 0.85, k / 15.0) for k in range(16)], segs=10, mat_idx=wood_mat, smooth=True, aspect_y=0.72, uv_lay=uv_lay, uv_tag=uv_tag)
        # Upper smaller reverse S-scroll accent curling elegantly up toward crest apex
        up_ctrl = [
            to_w(cx_f - 0.4, side * 6.8, cz_f + 3.2),
            to_w(cx_f - 0.5, side * 4.5, cz_f + 7.2),
            to_w(cx_f - 0.4, side * 1.4, cz_f + 8.6),
            to_w(cx_f - 0.3, side * 0.2, cz_f + 6.4),
        ]
        add_tube_path_ue(bm, catmull_rom_chain(up_ctrl, 12), [lerp(1.35, 0.72, k / 11.0) for k in range(12)], segs=8, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    # 2) Carved Central Victorian Floral Shell Cartouche Medallion + Chased Antique-Brass Rose Boss Inlay (BOTH front & rear!)
    add_lathe_ue(bm, to_w(cx_f - 1.4, 0.0, cz_f + 3.6), [(4.4, 0.0), (5.0, 1.5), (4.2, 3.0), (2.4, 3.8), (0.6, 4.1)], segs=20, mat_idx=wood_mat, smooth=True, rot_pyr_deg=(90.0, face_yaw_deg, 0.0), flute_amp_cm=0.45, flute_freq=10, uv_lay=uv_lay, uv_tag=uv_tag)
    add_lathe_ue(bm, to_w(cx_f + 2.2, 0.0, cz_f + 3.6), [(2.4, 0.0), (2.6, 0.65), (1.8, 1.2), (0.7, 1.45)], segs=16, mat_idx=brass_mat, smooth=True, rot_pyr_deg=(90.0, face_yaw_deg, 0.0), flute_amp_cm=0.18, flute_freq=8, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")
    add_lathe_ue(bm, to_w(cx_f - 2.0, 0.0, cz_f + 3.6), [(2.2, 0.0), (2.4, 0.60), (1.6, 1.05), (0.6, 1.25)], segs=16, mat_idx=brass_mat, smooth=True, rot_pyr_deg=(-90.0, face_yaw_deg, 0.0), flute_amp_cm=0.16, flute_freq=8, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")


# ---------------------------------------------------------------------------
# Lady's Handheld Lace Parasol (with Carved Ivory Pommel Crook & Sculpted Silk Bow!)
# ---------------------------------------------------------------------------
def add_ladys_handheld_parasol_ue(bm, uv_lay, uv_tag, canopy_mat, wood_mat, brass_mat, velvet_mat):
    rot_p = (44.0, 26.0, -10.0)
    apex = (-122.0, -64.0, 54.0)
    add_parasol_canopy_ue(
        bm, uv_lay, uv_tag, apex_ue=apex, radius_cm=42.0, drop_cm=16.5, valance_cm=6.5, n_gores=8,
        canopy_mat=canopy_mat, wood_mat=wood_mat, brass_mat=brass_mat, rot_pyr_deg=rot_p,
        add_tassels=False, add_stretchers=True, thickness_cm=0.38,
    )
    pitch, yaw, roll = [math.radians(a) for a in rot_p]
    xf = Matrix.Translation(ue_to_bl(*apex)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    add_cylinder_ue(bm, bl_to_ue(xf @ Vector((0, 0, -0.62))), bl_to_ue(xf @ Vector((0, 0, 0.08))), 0.92, 0.62, segs=14, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    # Turned chased brass sliding runner & decorative cuff collar
    add_lathe_ue(bm, bl_to_ue(xf @ Vector((0, 0, -0.22))), [(1.15, -2.5), (1.48, -1.0), (1.35, 1.5), (1.05, 2.8)], segs=14, mat_idx=brass_mat, smooth=True, rot_pyr_deg=rot_p, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")
    # Smooth J-crook handle with bone-ivory carved pommel tip!
    crook_pts = [bl_to_ue(xf @ Vector((3.8 * (1.0 - math.cos((k / 14.0) * math.pi * 1.18)) * 0.01, 0.0, (-62.0 - 3.8 * math.sin((k / 14.0) * math.pi * 1.18)) * 0.01))) for k in range(15)]
    add_tube_path_ue(bm, crook_pts, [lerp(0.95, 1.18, k / 14.0) for k in range(15)], segs=12, mat_idx=wood_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag)
    add_lathe_ue(bm, crook_pts[-1], [(0.95, -0.8), (1.35, 0.0), (1.10, 1.1), (0.35, 1.8)], segs=12, mat_idx=brass_mat, smooth=True, rot_pyr_deg=rot_p, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="porcelain_plain")
    # Sculpted Burgundy Silk Ribbon Bow tied gracefully around the parasol shaft!
    bow_orig = bl_to_ue(xf @ Vector((0.0, 0.0, -0.46)))
    add_lathe_ue(bm, bow_orig, [(1.25, -1.2), (1.45, 0.0), (1.25, 1.2)], segs=12, mat_idx=velvet_mat, smooth=True, rot_pyr_deg=rot_p)
    for side in (-1.0, 1.0):
        loop_pts = [bl_to_ue(xf @ Vector((0.0, side * 5.2 * math.sin((k / 12.0) * math.pi) * 0.01, (-46.0 + 2.4 * math.sin((k / 12.0) * math.tau)) * 0.01))) for k in range(13)]
        add_tube_path_ue(bm, loop_pts, [0.95] * len(loop_pts), segs=8, mat_idx=velvet_mat, smooth=True, aspect_y=0.35)
        tail_pts = [bl_to_ue(xf @ Vector((0.0, side * (1.0 + 3.2 * (k / 8.0)) * 0.01, (-46.5 - 9.5 * (k / 8.0)) * 0.01))) for k in range(9)]
        add_tube_path_ue(bm, tail_pts, [lerp(0.85, 1.25, k / 8.0) for k in range(9)], segs=8, mat_idx=velvet_mat, smooth=True, aspect_y=0.25)


# ---------------------------------------------------------------------------
# Mesh 2: SM_HM_PTP_BanquetTableAndChairs (Nanite=True)
# ---------------------------------------------------------------------------
def build_table_and_chairs() -> tuple[bpy.types.Object, dict]:
    bm, uv_lay, uv_tag = new_bm_with_layers()

    # 1) Sculpted 36-Seg Fluted Baroque Carved Walnut Urn-Baluster Table Pedestal & Claw-Scroll Feet!
    add_lathe_ue(
        bm, (0.0, 0.0, 0.0),
        [
            (19.5, DAIS_TOP_Z + 0.5), (18.5, DAIS_TOP_Z + 5.5), (14.2, DAIS_TOP_Z + 10.5),
            (13.0, DAIS_TOP_Z + 14.5), (17.8, DAIS_TOP_Z + 21.0), (16.4, DAIS_TOP_Z + 27.5),
            (11.4, DAIS_TOP_Z + 35.0), (10.2, DAIS_TOP_Z + 44.5), (13.8, DAIS_TOP_Z + 52.0),
            (17.5, DAIS_TOP_Z + 60.0), (24.0, DAIS_TOP_Z + 66.5),
            (58.4, TABLE_TOP_Z - 4.2), (59.6, TABLE_TOP_Z - 1.8), (58.8, TABLE_TOP_Z - 1.0),
        ],
        segs=36, mat_idx=0, smooth=True, flute_amp_cm=0.85, flute_freq=16,
        uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=2.4,
    )
    # Chased antique-brass accent rings around table pedestal waist
    for z_ring, r_ring in ((DAIS_TOP_Z + 14.5, 13.4), (DAIS_TOP_Z + 35.0, 11.8)):
        add_lathe_ue(bm, (0.0, 0.0, z_ring), [(r_ring - 0.2, -0.9), (r_ring + 0.65, 0.0), (r_ring - 0.2, 0.9)], segs=36, mat_idx=3, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")
    # 4 Deeply Sculpted Baroque Scroll Cabriole Pedestal Feet w/ Brass Claw Sabots (at 45/135/225/315 deg!)
    for fi in range(4):
        fa = math.radians(fi * 90.0 + 45.0)
        ca, sa = math.cos(fa), math.sin(fa)
        f_ctrl = [
            (11.0 * ca, 11.0 * sa, DAIS_TOP_Z + 18.0),
            (19.5 * ca, 19.5 * sa, DAIS_TOP_Z + 15.0),
            (28.5 * ca, 28.5 * sa, DAIS_TOP_Z + 6.8),
            (36.8 * ca, 36.8 * sa, DAIS_TOP_Z + 2.4),
        ]
        add_tube_path_ue(bm, catmull_rom_chain(f_ctrl, 14), [lerp(4.4, 2.3, k / 13.0) for k in range(14)], segs=12, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_v_scale=1.6)
        add_lathe_ue(bm, (37.2 * ca, 37.2 * sa, DAIS_TOP_Z), [(3.1, 0.0), (3.4, 1.5), (2.7, 3.2), (1.9, 4.4)], segs=14, mat_idx=3, smooth=True, flute_amp_cm=0.22, flute_freq=6, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")

    # 2) High-Res 96x26 Organically Pleated Damask & Belgian Chantilly Lace Tablecloth (EXACT knee clearance locked!)
    n_ang = 96
    n_rad = 26
    top_rings, bot_rings, uv_rings = [], [], []
    v_top_c = bm.verts.new(ue_to_bl(0.0, 0.0, TABLE_TOP_Z))
    v_bot_c = bm.verts.new(ue_to_bl(0.0, 0.0, TABLE_TOP_Z - 1.0))

    for ri in range(1, n_rad + 1):
        row_t, row_b, row_uv = [], [], []
        for si in range(n_ang):
            ang = (si / float(n_ang)) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            denom_uv = (abs(ca) ** 4 + abs(sa) ** 4) ** 0.25
            r_uv_max = 0.490 / max(0.5, denom_uv)

            if ri <= 8:
                t_top = ri / 8.0
                r_cm = TABLE_R * t_top
                z_cm = TABLE_TOP_Z
                r_uv = 0.292 * t_top
                r_in = max(0.5, r_cm - 0.55)
                z_in = z_cm - 0.75
            else:
                sd = (ri - 8) / float(n_rad - 8)  # 0 at table rim -> 1 at Belgian Chantilly lace hem
                corner_w = abs(math.sin(ang * 2.0)) ** 1.35
                max_drop = lerp(15.5, 38.5, corner_w)
                # Natural multi-harmonic heavy woven linen gravity pleats (deepest down diagonal shawls!)
                fold = (
                    0.48 * math.sin(ang * 12.0 + 0.25)
                    + 0.28 * math.cos(ang * 20.0 - 0.90)
                    + 0.16 * math.sin(ang * 28.0 + 1.40)
                    + 0.10 * math.cos(ang * 8.0 + 0.60)
                )
                fold_amp = (1.5 + 3.2 * corner_w) * (sd ** 1.22)
                rim_roll = smoothstep(0.0, 0.14, sd)
                r_cm = TABLE_R + 1.7 * math.sin(min(1.0, sd * 4.5) * math.pi * 0.5) + 2.4 * (sd ** 1.45) + fold_amp * fold
                z_cm = TABLE_TOP_Z - (1.2 * (1.0 - rim_roll) + max_drop * (sd ** 1.07))
                r_uv = lerp(0.292, r_uv_max, sd)
                r_in = r_cm - 0.72
                z_in = z_cm + 0.28

            row_t.append(bm.verts.new(ue_to_bl(r_cm * ca, r_cm * sa, z_cm)))
            row_b.append(bm.verts.new(ue_to_bl(r_in * ca, r_in * sa, z_in)))
            row_uv.append((clamp01(0.5 + r_uv * ca), clamp01(0.5 - r_uv * sa)))
        top_rings.append(row_t)
        bot_rings.append(row_b)
        uv_rings.append(row_uv)

    for si in range(n_ang):
        sn = (si + 1) % n_ang
        ft = bm.faces.new((v_top_c, top_rings[0][si], top_rings[0][sn]))
        ft.material_index = 1; ft.smooth = True
        for lp, uvc in zip(ft.loops, [(0.5, 0.5), uv_rings[0][si], uv_rings[0][sn]]): lp[uv_lay].uv = uvc
        ft[uv_tag] = 1
        fb = bm.faces.new((v_bot_c, bot_rings[0][sn], bot_rings[0][si]))
        fb.material_index = 1; fb.smooth = True
        for lp, uvc in zip(fb.loops, [(0.5, 0.5), uv_rings[0][sn], uv_rings[0][si]]): lp[uv_lay].uv = uvc
        fb[uv_tag] = 1

    for ri in range(len(top_rings) - 1):
        for si in range(n_ang):
            sn = (si + 1) % n_ang
            ft = bm.faces.new((top_rings[ri][si], top_rings[ri + 1][si], top_rings[ri + 1][sn], top_rings[ri][sn]))
            ft.material_index = 1; ft.smooth = True
            for lp, uvc in zip(ft.loops, [uv_rings[ri][si], uv_rings[ri + 1][si], uv_rings[ri + 1][sn], uv_rings[ri][sn]]): lp[uv_lay].uv = uvc
            ft[uv_tag] = 1
            fb = bm.faces.new((bot_rings[ri][si], bot_rings[ri][sn], bot_rings[ri + 1][sn], bot_rings[ri + 1][si]))
            fb.material_index = 1; fb.smooth = True
            for lp, uvc in zip(fb.loops, [uv_rings[ri][si], uv_rings[ri][sn], uv_rings[ri + 1][sn], uv_rings[ri + 1][si]]): lp[uv_lay].uv = uvc
            fb[uv_tag] = 1
    for si in range(n_ang):
        sn = (si + 1) % n_ang
        fe = bm.faces.new((top_rings[-1][si], bot_rings[-1][si], bot_rings[-1][sn], top_rings[-1][sn]))
        fe.material_index = 1; fe.smooth = False
        for lp, uvc in zip(fe.loops, [uv_rings[-1][si], uv_rings[-1][si], uv_rings[-1][sn], uv_rings[-1][sn]]): lp[uv_lay].uv = uvc
        fe[uv_tag] = 1

    # 4 High-Craft Fluted Multi-Strand Gold Bullion Corner Tassels hanging from diagonal shawl tips!
    for ci in range(4):
        ang = math.radians(ci * 90.0 + 45.0)
        add_sculpted_bullion_tassel_ue(bm, uv_lay, uv_tag, (67.2 * math.cos(ang), 67.2 * math.sin(ang), TABLE_TOP_Z - 39.2), scale=0.92, mat_idx=3)

    # 3) Museum-Grade Gold-Bullion Embroidered Deep Oxblood Velvet Table Runner (1:1 U in [0..1] showing BOTH ornate embroidered ends!)
    n_run = 48
    run_w = 27.6
    run_top, run_bot = [], []
    for k in range(n_run + 1):
        t = k / float(n_run)  # 0 (West end) -> 1 (East end)
        s = (t - 0.5) * 2.0
        if abs(s) <= 0.76:
            x_r = (s / 0.76) * (TABLE_R + 1.0)
            z_r = TABLE_TOP_Z + 0.44
        else:
            drop_t = (abs(s) - 0.76) / 0.24
            sign = 1.0 if s > 0 else -1.0
            x_r = sign * (TABLE_R + 2.4 + 4.0 * (drop_t ** 1.15))
            z_r = TABLE_TOP_Z + 0.36 - 15.6 * (drop_t ** 1.06)
        run_top.append((bm.verts.new(ue_to_bl(x_r, -run_w * 0.5, z_r)), bm.verts.new(ue_to_bl(x_r, run_w * 0.5, z_r)), t))
        run_bot.append((bm.verts.new(ue_to_bl(x_r, -run_w * 0.5, z_r - 0.40)), bm.verts.new(ue_to_bl(x_r, run_w * 0.5, z_r - 0.40)), t))
    for k in range(n_run):
        a0, a1, u0 = run_top[k]; b0, b1, u1 = run_top[k + 1]
        # Map 1:1 U in [0.005..0.995] across the entire embroidered runner so ornate gold corner scrolls frame both East & West hanging ends!
        uu0, uu1 = 0.005 + u0 * 0.990, 0.005 + u1 * 0.990
        f = bm.faces.new((a0, b0, b1, a1))
        f.material_index = 2; f.smooth = True
        for lp, uvc in zip(f.loops, [(uu0, 0.008), (uu1, 0.008), (uu1, 0.272), (uu0, 0.272)]): lp[uv_lay].uv = uvc
        f[uv_tag] = 1
        c0, c1, _ = run_bot[k]; d0, d1, _ = run_bot[k + 1]
        for qv in ((c0, c1, d1, d0), (a0, c0, d0, b0), (a1, b1, d1, c1)):
            fs = bm.faces.new(qv)
            fs.material_index = 2; fs.smooth = False
            for lp in fs.loops: lp[uv_lay].uv = (uu0, 0.14)
            fs[uv_tag] = 1
    # 14 Delicate Sculpted Bullion Fringe Tassels (7 on East drop + 7 on West drop!)
    for sx in (-1.0, 1.0):
        for ty in (-12.0, -8.0, -4.0, 0.0, 4.0, 8.0, 12.0):
            add_sculpted_bullion_tassel_ue(bm, uv_lay, uv_tag, (sx * (TABLE_R + 6.4), ty, TABLE_TOP_Z - 15.2), scale=0.58, mat_idx=3)

    # 4) 4 Matching-Height Real-3D-Tufted Victorian Salon Chairs!
    for cs in CHAIR_SPECS:
        add_victorian_cameo_chair_ue(bm, uv_lay, uv_tag, (cs["xy"][0], cs["xy"][1], DAIS_TOP_Z), cs["yaw"], cs["back_off"], wood_mat=0, velvet_mat=2, brass_mat=3)

    # 5) Lady's Handheld Lace Parasol w/ Carved Ivory Crook & Silk Ribbon Bow!
    add_ladys_handheld_parasol_ue(bm, uv_lay, uv_tag, canopy_mat=4, wood_mat=0, brass_mat=3, velvet_mat=2)

    mats = ["CarvedWood", "Tablecloth", "TuftedVelvet", "TeaServiceAtlas", "ParasolCanopy"]
    return finalize_bmesh_object(bm, "SM_HM_PTP_BanquetTableAndChairs", mats, uv_lay, uv_tag, FBX_DIR / "SM_HM_PTP_BanquetTableAndChairs.fbx")


# ---------------------------------------------------------------------------
# Mesh 3: SM_HM_PTP_TeaServiceIntact (Non-Nanite Hero Close-Up Craft + Offline 3-LOD!)
# ---------------------------------------------------------------------------
def add_sculpted_victorian_teaspoon_ue(bm, uv_lay, uv_tag, pos_ue, yaw_deg: float, sc: float, atlas_mat: int):
    """TRUE 3D sculpted Victorian fiddle-pattern sterling silver teaspoon (concave teardrop bowl + arched neck + flared Baroque handle)!"""
    xf = Matrix.Translation(ue_to_bl(*pos_ue)) @ Euler((0.0, 0.0, math.radians(-yaw_deg)), "XYZ").to_matrix().to_4x4()
    # 1) Concave Oval Teardrop Spoon Bowl (watertight 6x5 smooth curved thin silver dish!)
    nr, nc = 6, 5
    bowl_len = 3.2 * sc
    bowl_w   = 1.85 * sc
    w_env = [0.22, 0.78, 1.00, 0.94, 0.62, 0.08]
    grid_t, grid_b, grid_uv = [], [], []
    for r in range(nr):
        tv = r / float(nr - 1)  # 0 at stem junction -> 1 at bowl tip
        x_m = (tv * bowl_len) * 0.01
        hw = 0.5 * bowl_w * w_env[r] * 0.01
        dip_z = -0.34 * sc * math.sin(tv * math.pi) * 0.01
        row_t, row_b, row_uv = [], [], []
        for c in range(nc):
            tu = c / float(nc - 1)
            su = (tu - 0.5) * 2.0
            y_m = su * hw
            cup_z = dip_z * (1.0 - su * su * 0.92)
            th = 0.0007 * sc
            row_t.append(xf @ Vector((x_m, -y_m, cup_z + th)))
            row_b.append(xf @ Vector((x_m, -y_m, cup_z - th)))
            row_uv.append(map_quadrant_uv(tu, tv, "silver_smooth"))
        grid_t.append(row_t); grid_b.append(row_b); grid_uv.append(row_uv)
    add_watertight_curved_sheet(bm, uv_lay, uv_tag, grid_t, grid_b, grid_uv, atlas_mat)

    # 2) Slender Gracefully Arched Stem & Flared Baroque Fiddle Handle (12-segment swept elliptical solid!)
    handle_ctrl = [
        ( 0.1 * sc, 0.0,  0.05 * sc),
        (-1.8 * sc, 0.0,  0.48 * sc),
        (-4.8 * sc, 0.0,  0.72 * sc),
        (-7.6 * sc, 0.0,  0.42 * sc),
        (-9.0 * sc, 0.0,  0.18 * sc),
    ]
    h_pts_loc = catmull_rom_chain(handle_ctrl, 14)
    h_pts_ue = [bl_to_ue(xf @ ue_to_bl(*p)) for p in h_pts_loc]
    # Fiddle-pattern width taper: narrow neck -> slight fiddle waist flare -> rounded Baroque terminal paddle!
    fiddle_r = [0.28, 0.24, 0.23, 0.25, 0.29, 0.35, 0.42, 0.50, 0.58, 0.64, 0.66, 0.62, 0.48, 0.22]
    add_tube_path_ue(bm, h_pts_ue, [r * sc for r in fiddle_r], segs=8, mat_idx=atlas_mat, smooth=True, aspect_y=0.34, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_smooth")


def add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, pos_ue, handle_yaw_deg, atlas_mat, tea_mat, is_hero=False):
    x, y, z = pos_ue
    sc = 1.18 if is_hero else 1.0
    # 1) 48-Seg Delicately Scalloped Royal English Bone-China Saucer (EXACT 1:1 ZERO-STRETCH u_repeats=3!)
    # Outer flared rim (r=6.4..9.6 cm, H=3.8 cm, C=50.9 cm): u_repeats=3 on 2.00:1 porcelain_band -> Δv=0.448 (1.01:1!)
    saucer_prof = [
        (4.3 * sc, 0.0), (4.6 * sc, 0.45), (6.5 * sc, 0.88), (9.35 * sc, 1.85),
        (9.6 * sc, 2.15), (9.2 * sc, 2.35), (6.4 * sc, 1.32), (4.5 * sc, 0.92), (0.3, 0.88),
    ]
    saucer_vs = [0.5, 0.5, 0.44, 0.06, 0.01, 0.01, 0.44, 0.5, 0.5]
    saucer_qs = ["porcelain_plain", "porcelain_plain", "porcelain_plain", "porcelain_plain", "porcelain", "porcelain", "porcelain_plain", "porcelain_plain", "porcelain_plain"]
    add_lathe_ue(bm, (x, y, z), saucer_prof, segs=48, mat_idx=atlas_mat, smooth=True, flute_amp_cm=0.10 * sc, flute_freq=16, uv_lay=uv_lay, uv_tag=uv_tag, custom_ring_vs=saucer_vs, custom_ring_quads=saucer_qs, u_repeats=3)
    # Crisp 24k burnished gold scalloped lip ring on saucer
    add_lathe_ue(bm, (x, y, z), [(9.30 * sc, 1.92), (9.65 * sc, 2.18), (9.32 * sc, 2.40), (9.02 * sc, 2.14)], segs=48, mat_idx=atlas_mat, smooth=True, close_profile_loop=True, flute_amp_cm=0.10 * sc, flute_freq=16, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # 2) 48-Seg Gracefully Flared English Bone-China Footed Teacup (EXACT 1:1 ZERO-STRETCH u_repeats=2!)
    # Outer wall (r_mean=5.3 cm -> C=33.3 cm, H_arc=7.8 cm): u_repeats=2 on 2.00:1 porcelain_band -> Δv=0.937 (1.00:1 ZERO STRETCH!)
    cup_prof = [
        (2.85 * sc, 0.0), (3.15 * sc, 0.85 * sc), (2.40 * sc, 1.55 * sc),
        (3.85 * sc, 2.85 * sc), (5.05 * sc, 4.75 * sc), (5.80 * sc, 6.65 * sc), (6.38 * sc, 8.05 * sc),
        (6.05 * sc, 8.20 * sc), (5.58 * sc, 7.95 * sc), (5.05 * sc, 6.40 * sc),
        (4.05 * sc, 3.30 * sc), (2.25 * sc, 1.90 * sc), (0.25, 1.85 * sc),
    ]
    # Exact true arc-length V mapping from lip (idx 6 -> v=0.01) down to foot junction (idx 2 -> v=0.95)!
    cup_vs = [0.50, 0.50, 0.95, 0.72, 0.45, 0.21, 0.01, 0.01, 0.50, 0.50, 0.50, 0.50, 0.50]
    cup_qs = ["porcelain_plain", "porcelain_plain", "porcelain", "porcelain", "porcelain", "porcelain", "porcelain_plain", "porcelain_plain", "porcelain_plain", "porcelain_plain", "porcelain_plain", "porcelain_plain", "porcelain_plain"]
    add_lathe_ue(bm, (x, y, z + 0.88), cup_prof, segs=48, mat_idx=atlas_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, custom_ring_vs=cup_vs, custom_ring_quads=cup_qs, u_repeats=2)
    # Fine 24k burnished gold lip rim + pedestal foot gold pinstripe
    add_lathe_ue(bm, (x, y, z + 0.88), [(6.22 * sc, 7.82 * sc), (6.46 * sc, 8.08 * sc), (6.12 * sc, 8.26 * sc), (5.88 * sc, 8.02 * sc)], segs=48, mat_idx=atlas_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    add_lathe_ue(bm, (x, y, z + 0.88), [(3.06 * sc, 0.62 * sc), (3.24 * sc, 0.85 * sc), (3.04 * sc, 1.06 * sc), (2.92 * sc, 0.85 * sc)], segs=40, mat_idx=atlas_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # 3) Deep Mirror-Gloss Blood-Ruby Tea w/ Capillary Meniscus Lip!
    add_lathe_ue(bm, (x, y, z + 0.88), [(5.32 * sc, 7.05 * sc), (5.26 * sc, 6.85 * sc), (4.65 * sc, 6.76 * sc), (2.2 * sc, 6.74 * sc), (0.15, 6.74 * sc)], segs=36, mat_idx=tea_mat, smooth=True)

    # 4) Ultra-Smooth 26-Segment Catmull-Rom French-Rococo Scrolled Ear Handle w/ Thumb Spur (ZERO angular kinks!)
    hr = math.radians(handle_yaw_deg)
    ch, sh = math.cos(hr), math.sin(hr)
    h_ctrl = [
        (x + 5.75 * sc * ch, y + 5.75 * sc * sh, z + 0.88 + 7.25 * sc),
        (x + 7.45 * sc * ch, y + 7.45 * sc * sh, z + 0.88 + 7.95 * sc),
        (x + 8.95 * sc * ch, y + 8.95 * sc * sh, z + 0.88 + 6.75 * sc),
        (x + 8.65 * sc * ch, y + 8.65 * sc * sh, z + 0.88 + 4.70 * sc),
        (x + 7.15 * sc * ch, y + 7.15 * sc * sh, z + 0.88 + 3.25 * sc),
        (x + 4.55 * sc * ch, y + 4.55 * sc * sh, z + 0.88 + 2.65 * sc),
    ]
    h_pts = catmull_rom_chain(h_ctrl, 26)
    h_rads = [(0.34 + 0.14 * math.sin((k / 25.0) * math.pi) + (0.08 if 3 <= k <= 7 else 0.0)) * sc for k in range(26)]
    add_tube_path_ue(bm, h_pts, h_rads, segs=12, mat_idx=atlas_mat, smooth=True, aspect_y=0.65, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    spur_ctrl = [h_pts[4], (h_pts[4][0] + 0.65 * sc * ch, h_pts[4][1] + 0.65 * sc * sh, h_pts[4][2] + 0.55 * sc), (h_pts[4][0] + 0.25 * sc * ch, h_pts[4][1] + 0.25 * sc * sh, h_pts[4][2] + 0.85 * sc)]
    add_tube_path_ue(bm, catmull_rom_chain(spur_ctrl, 8), [0.24 * sc, 0.21 * sc, 0.18 * sc, 0.16 * sc, 0.14 * sc, 0.12 * sc, 0.10 * sc, 0.07 * sc], segs=8, mat_idx=atlas_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # 5) TRUE 3D Sculpted Victorian Fiddle-Pattern Silver Teaspoon resting cleanly on the saucer rim!
    sr = math.radians(handle_yaw_deg + 132.0)
    cs, ss = math.cos(sr), math.sin(sr)
    add_sculpted_victorian_teaspoon_ue(bm, uv_lay, uv_tag, (x + 6.35 * sc * cs, y + 6.35 * sc * ss, z + 2.02), handle_yaw_deg + 42.0, sc=sc * 0.92, atlas_mat=atlas_mat)


# ---------------------------------------------------------------------------
# HEIGHTMAP-DRIVEN 3D PATISSERIE BUILDER (FPSGAME Food Workflow!)
# Reads T_HM_PTP_Patisserie_HMask.png directly in Blender and physically displaces
# high-craft polar/grid pastry shells so berries, piped cream, swirls & flaky crimps POP in 3D!
# ---------------------------------------------------------------------------
_HMASK_CACHE: tuple[int, int, list[float]] | None = None


def sample_patisserie_height(u_bl: float, v_bl: float) -> float:
    """Bilinear sample of T_HM_PTP_Patisserie_HMask.png Red channel at Blender UV (u_bl, v_bl)."""
    global _HMASK_CACHE
    if _HMASK_CACHE is None:
        im = bpy.data.images.load(str(TEX_DIR / "T_HM_PTP_Patisserie_HMask.png"), check_existing=True)
        w, h = im.size[0], im.size[1]
        # Extract Red channel (every 4th float from RGBA pixel buffer!)
        px = list(im.pixels)[0::4]
        _HMASK_CACHE = (w, h, px)
    w, h, px = _HMASK_CACHE
    # Blender image.pixels is stored bottom-to-top (row 0 = V=0, row h-1 = V=1!) -> direct UV match!
    fx = clamp01(u_bl) * (w - 1.0)
    fy = clamp01(v_bl) * (h - 1.0)
    x0 = min(w - 2, int(fx)); y0 = min(h - 2, int(fy))
    tx, ty = fx - x0, fy - y0
    h00 = px[y0 * w + x0]
    h10 = px[y0 * w + x0 + 1]
    h01 = px[(y0 + 1) * w + x0]
    h11 = px[(y0 + 1) * w + x0 + 1]
    return (h00 * (1.0 - tx) + h10 * tx) * (1.0 - ty) + (h01 * (1.0 - tx) + h11 * tx) * ty


def add_heightmap_patisserie_ue(bm, uv_lay, uv_tag, pos_ue, kind: int, yaw_deg: float, pat_mat: int):
    """Heightmap-displaced photoreal 3D luxury Victorian French patisserie (ALL 4 varieties!):
      kind 0 (TL): Fluted Golden-Baked Berry Tartlet (18 fluted crimps + popping 3D blackberries/raspberries/mint!)
      kind 1 (TR): Square Dark-Chocolate Opera Petit-Four (layered side walls + piped swirls + 24k gold + 3D raspberry!)
      kind 2 (BL): Parisian Dusty-Rose French Macaron (double domed shells + ruffled porous pied feet + buttercream!)
      kind 3 (BR): Flaky Golden Puff-Pastry Chantilly Cream & Glistening Redcurrant Tart!
    """
    x, y, z = pos_ue
    yr = math.radians(yaw_deg)
    xf = Matrix.Translation(ue_to_bl(x, y, z)) @ Euler((0.0, 0.0, -yr), "XYZ").to_matrix().to_4x4()

    def build_circular_hm_pastry(rad_cm: float, side_h_cm: float, disp_cm: float, quad: str, flute_freq: int = 0, flute_amp: float = 0.0, side_taper: float = 0.84, uv_r_max: float = 0.468):
        n_a = 36
        n_r = 12
        # Side skirt rings (z = 0 -> side_h_cm) tapering gracefully upward from tray to crisp top rim
        side_z = [0.0, side_h_cm * 0.45, side_h_cm]
        side_r = [rad_cm * side_taper, rad_cm * lerp(side_taper, 0.96, 0.55), rad_cm]
        s_rings, s_uvs = [], []
        for szi, (rz, zz) in enumerate(zip(side_r, side_z)):
            ring, ruvs = [], []
            for a_i in range(n_a):
                ang = (a_i / float(n_a)) * math.tau
                fl = flute_amp * math.cos(ang * flute_freq) if flute_freq > 0 else 0.0
                rr = rz + fl
                u_l = 0.5 + uv_r_max * (0.94 + 0.06 * (szi / 2.0)) * math.cos(ang)
                v_l = 0.5 + uv_r_max * (0.94 + 0.06 * (szi / 2.0)) * math.sin(ang)
                uv_q = map_quadrant_uv(u_l, v_l, quad)
                h_edge = sample_patisserie_height(*uv_q) if szi == 2 else 0.0
                z_cur = zz + (h_edge - 0.36) * disp_cm * (1.0 if szi == 2 else 0.0)
                ring.append(bm.verts.new(xf @ Vector((rr * math.cos(ang) * 0.01, -rr * math.sin(ang) * 0.01, z_cur * 0.01))))
                ruvs.append(uv_q)
            s_rings.append(ring); s_uvs.append(ruvs)
        for ri in range(len(s_rings) - 1):
            for a_i in range(n_a):
                an = (a_i + 1) % n_a
                f = bm.faces.new((s_rings[ri][a_i], s_rings[ri][an], s_rings[ri + 1][an], s_rings[ri + 1][a_i]))
                f.material_index = pat_mat; f.smooth = True
                for lp, uvc in zip(f.loops, [s_uvs[ri][a_i], s_uvs[ri][an], s_uvs[ri + 1][an], s_uvs[ri + 1][a_i]]): lp[uv_lay].uv = uvc
                f[uv_tag] = 1
        # Flat watertight bottom cap
        f_bot = bm.faces.new(list(reversed(s_rings[0])))
        f_bot.material_index = pat_mat; f_bot.smooth = False
        for lp in f_bot.loops: lp[uv_lay].uv = map_quadrant_uv(0.92, 0.5, quad)
        f_bot[uv_tag] = 1

        # High-Res 36x12 Polar Top Surface PHYSICALLY DISPLACED from HMask.R!
        top_rings, top_uvs = [s_rings[-1]], [s_uvs[-1]]
        for ri in range(1, n_r):
            frac = 1.0 - (ri / float(n_r))
            ring, ruvs = [], []
            for a_i in range(n_a):
                ang = (a_i / float(n_a)) * math.tau
                fl = flute_amp * math.cos(ang * flute_freq) * (frac ** 3) if flute_freq > 0 else 0.0
                rr = rad_cm * frac + fl
                u_l = 0.5 + uv_r_max * frac * math.cos(ang)
                v_l = 0.5 + uv_r_max * frac * math.sin(ang)
                uv_q = map_quadrant_uv(u_l, v_l, quad)
                hv = sample_patisserie_height(*uv_q)
                z_cur = side_h_cm + (hv - 0.36) * disp_cm
                ring.append(bm.verts.new(xf @ Vector((rr * math.cos(ang) * 0.01, -rr * math.sin(ang) * 0.01, z_cur * 0.01))))
                ruvs.append(uv_q)
            top_rings.append(ring); top_uvs.append(ruvs)
        uv_c = map_quadrant_uv(0.5, 0.5, quad)
        hc = sample_patisserie_height(*uv_c)
        v_c = bm.verts.new(xf @ Vector((0.0, 0.0, (side_h_cm + (hc - 0.36) * disp_cm) * 0.01)))
        for ri in range(len(top_rings) - 1):
            for a_i in range(n_a):
                an = (a_i + 1) % n_a
                f = bm.faces.new((top_rings[ri][a_i], top_rings[ri][an], top_rings[ri + 1][an], top_rings[ri + 1][a_i]))
                f.material_index = pat_mat; f.smooth = True
                for lp, uvc in zip(f.loops, [top_uvs[ri][a_i], top_uvs[ri][an], top_uvs[ri + 1][an], top_uvs[ri + 1][a_i]]): lp[uv_lay].uv = uvc
                f[uv_tag] = 1
        for a_i in range(n_a):
            an = (a_i + 1) % n_a
            f = bm.faces.new((top_rings[-1][a_i], top_rings[-1][an], v_c))
            f.material_index = pat_mat; f.smooth = True
            for lp, uvc in zip(f.loops, [top_uvs[-1][a_i], top_uvs[-1][an], uv_c]): lp[uv_lay].uv = uvc
            f[uv_tag] = 1

    if kind == 0:
        # TL: Fluted Golden-Baked Berry Tartlet (18 fluted crimps + dramatic popping 3D blackberries, raspberries & mint!)
        build_circular_hm_pastry(rad_cm=3.25, side_h_cm=1.32, disp_cm=2.15, quad="patisserie_tl", flute_freq=18, flute_amp=0.15, side_taper=0.78, uv_r_max=0.474)
    elif kind == 3:
        # BR: Flaky Puff-Pastry Chantilly Cream & Glistening Redcurrant Tart!
        build_circular_hm_pastry(rad_cm=3.20, side_h_cm=1.42, disp_cm=1.88, quad="patisserie_br", flute_freq=12, flute_amp=0.05, side_taper=0.86, uv_r_max=0.470)
    elif kind == 1:
        # TR: Square Dark-Chocolate Opera Petit-Four (20x20 Heightmap-Displaced Ganache + Gold Leaf + 3D Central Raspberry!)
        ng = 20
        half_w = 2.10  # 4.2 x 4.2 cm luxury square petit-four
        base_h = 2.15
        disp_h = 1.95
        uv_lim = 0.464
        top_grid, top_uvs = [], []
        for iy in range(ng + 1):
            ty = (iy / float(ng)) * 2.0 - 1.0  # -1..+1
            row_v, row_u = [], []
            for ix in range(ng + 1):
                tx = (ix / float(ng)) * 2.0 - 1.0  # -1..+1
                u_l = 0.5 + uv_lim * tx
                v_l = 0.5 + uv_lim * ty
                uv_q = map_quadrant_uv(u_l, v_l, "patisserie_tr")
                hv = sample_patisserie_height(*uv_q)
                edge_bev = 1.0 - 0.14 * max(0.0, max(abs(tx), abs(ty)) - 0.84) / 0.16
                z_cur = base_h * edge_bev + max(0.0, hv - 0.56) * disp_h
                row_v.append(bm.verts.new(xf @ Vector((tx * half_w * 0.01, -ty * half_w * 0.01, z_cur * 0.01))))
                row_u.append(uv_q)
            top_grid.append(row_v); top_uvs.append(row_u)
        for iy in range(ng):
            for ix in range(ng):
                f = bm.faces.new((top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]))
                f.material_index = pat_mat; f.smooth = True
                for lp, uvc in zip(f.loops, [top_uvs[iy][ix], top_uvs[iy][ix + 1], top_uvs[iy + 1][ix + 1], top_uvs[iy + 1][ix]]): lp[uv_lay].uv = uvc
                f[uv_tag] = 1
        # Watertight Chocolate-Glazed Perimeter Side Walls down to z = 0 (sample rich glossy chocolate rim!)
        perim_top = (
            [(top_grid[0][ix], top_uvs[0][ix]) for ix in range(ng)]
            + [(top_grid[iy][ng], top_uvs[iy][ng]) for iy in range(ng)]
            + [(top_grid[ng][ix], top_uvs[ng][ix]) for ix in range(ng, 0, -1)]
            + [(top_grid[iy][0], top_uvs[iy][0]) for iy in range(ng, 0, -1)]
        )
        perim_bot = []
        for vt, uv_e in perim_top:
            loc = xf.inverted() @ vt.co
            perim_bot.append(bm.verts.new(xf @ Vector((loc.x * 0.985, loc.y * 0.985, 0.0))))
        uv_choc_side = map_quadrant_uv(0.14, 0.86, "patisserie_tr")  # Clean un-piped glossy dark chocolate ganache!
        np_p = len(perim_top)
        for i in range(np_p):
            inxt = (i + 1) % np_p
            f = bm.faces.new((perim_bot[i], perim_bot[inxt], perim_top[inxt][0], perim_top[i][0]))
            f.material_index = pat_mat; f.smooth = False
            for lp in f.loops: lp[uv_lay].uv = uv_choc_side
            f[uv_tag] = 1
        f_bot = bm.faces.new(list(reversed(perim_bot)))
        f_bot.material_index = pat_mat; f_bot.smooth = False
        for lp in f_bot.loops: lp[uv_lay].uv = map_quadrant_uv(0.95, 0.5, "patisserie_tr")
        f_bot[uv_tag] = 1
    else:
        # BL: Authentic 3D Double-Shell Parisian Dusty-Rose French Macaron (Ruffled Pied Feet + Cream + Heightmap Dome!)
        rad = 2.75
        n_a = 36
        # 1) Lower domed shell + porous ruffled meringue feet + buttercream layer (profiled lathe sampling BL macaron shell & rim!)
        mac_bot_prof = [
            (rad * 0.72, 0.00), (rad * 0.92, 0.22), (rad * 0.99, 0.52),  # Lower domed meringue shell
            (rad * 1.03, 0.66), (rad * 0.98, 0.84),                      # Lower airy ruffled pied feet
            (rad * 0.94, 0.92), (rad * 0.97, 1.12), (rad * 0.94, 1.28),  # Creamy rose-ivory buttercream filling
            (rad * 1.03, 1.38), (rad * 1.01, 1.56),                      # Upper airy ruffled pied feet
        ]
        # Map outer shell rings cleanly onto BL smooth shell (r=0.30) and ruffled feet rings onto BL pied ring (r=0.45)!
        mac_uv_r = [0.22, 0.30, 0.34, 0.45, 0.46, 0.44, 0.44, 0.44, 0.45, 0.44]
        m_rings, m_uvs = [], []
        for mi, ((rr_b, zz), ur) in enumerate(zip(mac_bot_prof, mac_uv_r)):
            is_feet = mi in (3, 4, 8, 9)
            ring, ruvs = [], []
            for a_i in range(n_a):
                ang = (a_i / float(n_a)) * math.tau
                ruff = (0.07 * math.sin(ang * 18.0 + mi * 1.3) + 0.04 * math.cos(ang * 29.0)) if is_feet else 0.0
                rr = rr_b + ruff
                uv_q = map_quadrant_uv(0.5 + ur * math.cos(ang), 0.5 + ur * math.sin(ang), "patisserie_bl")
                ring.append(bm.verts.new(xf @ Vector((rr * math.cos(ang) * 0.01, -rr * math.sin(ang) * 0.01, zz * 0.01))))
                ruvs.append(uv_q)
            m_rings.append(ring); m_uvs.append(ruvs)
        for ri in range(len(m_rings) - 1):
            for a_i in range(n_a):
                an = (a_i + 1) % n_a
                f = bm.faces.new((m_rings[ri][a_i], m_rings[ri][an], m_rings[ri + 1][an], m_rings[ri + 1][a_i]))
                f.material_index = pat_mat; f.smooth = True
                for lp, uvc in zip(f.loops, [m_uvs[ri][a_i], m_uvs[ri][an], m_uvs[ri + 1][an], m_uvs[ri + 1][a_i]]): lp[uv_lay].uv = uvc
                f[uv_tag] = 1
        f_bot = bm.faces.new(list(reversed(m_rings[0])))
        f_bot.material_index = pat_mat; f_bot.smooth = False
        for lp in f_bot.loops: lp[uv_lay].uv = map_quadrant_uv(0.5, 0.5, "patisserie_bl")
        f_bot[uv_tag] = 1

        # 2) Upper Almond Meringue Shell Dome (36x10 Polar Grid Displaced from BL Heightmap!)
        n_r = 10
        top_rings, top_uvs = [m_rings[-1]], [m_uvs[-1]]
        for ri in range(1, n_r):
            frac = 1.0 - (ri / float(n_r))
            ring, ruvs = [], []
            for a_i in range(n_a):
                ang = (a_i / float(n_a)) * math.tau
                rr = rad * frac
                uv_q = map_quadrant_uv(0.5 + 0.44 * frac * math.cos(ang), 0.5 + 0.44 * frac * math.sin(ang), "patisserie_bl")
                hv = sample_patisserie_height(*uv_q)
                z_cur = 1.48 + max(0.0, hv - 0.22) * 1.18
                ring.append(bm.verts.new(xf @ Vector((rr * math.cos(ang) * 0.01, -rr * math.sin(ang) * 0.01, z_cur * 0.01))))
                ruvs.append(uv_q)
            top_rings.append(ring); top_uvs.append(ruvs)
        uv_c = map_quadrant_uv(0.5, 0.5, "patisserie_bl")
        v_c = bm.verts.new(xf @ Vector((0.0, 0.0, (1.48 + max(0.0, sample_patisserie_height(*uv_c) - 0.22) * 1.18) * 0.01)))
        for ri in range(len(top_rings) - 1):
            for a_i in range(n_a):
                an = (a_i + 1) % n_a
                f = bm.faces.new((top_rings[ri][a_i], top_rings[ri][an], top_rings[ri + 1][an], top_rings[ri + 1][a_i]))
                f.material_index = pat_mat; f.smooth = True
                for lp, uvc in zip(f.loops, [top_uvs[ri][a_i], top_uvs[ri][an], top_uvs[ri + 1][an], top_uvs[ri + 1][a_i]]): lp[uv_lay].uv = uvc
                f[uv_tag] = 1
        for a_i in range(n_a):
            an = (a_i + 1) % n_a
            f = bm.faces.new((top_rings[-1][a_i], top_rings[-1][an], v_c))
            f.material_index = pat_mat; f.smooth = True
            for lp, uvc in zip(f.loops, [top_uvs[-1][a_i], top_uvs[-1][an], uv_c]): lp[uv_lay].uv = uvc
            f[uv_tag] = 1


def build_tea_service_intact() -> tuple[bpy.types.Object, dict]:
    # Slots:
    #   0 = TeaServiceAtlas  (M_HM_PTP_TeaServiceAtlas — Zero-Stretch Repoussé Silver/Brass, Royal Bone-China, Beeswax, Watch Dial!)
    #   1 = CrimsonTea       (M_HM_PTP_CrimsonTea — Deep Mirror-Gloss Blood-Ruby Tea!)
    #   2 = PatisserieRelief (M_HM_PTP_PatisserieRelief — 2K Heightmap-Driven ClearCoat Luxury Patisserie!)
    #   3 = CandleWick       (MI_HM_LHW_CandleWick)
    #   4 = ForgedGothicIron (M_HM_V8_ForgedGothicIron — Blued-Black Breguet Watch Hands & Bell Rim!)
    #   5 = CakeStandPewter  (M_HM_PTP_CakeStand — V4.2 Matte Aged Pewter, Engraved Trays & Dark-Side Patina!)
    bm, uv_lay, uv_tag = new_bm_with_layers()
    z0 = TABLE_TOP_Z + 0.55
    stand_mat = 5

    # 1) V4.2 MUSEUM-GRADE 3-Tier Matte Aged-Pewter & Antique-Bronze Victorian Étagère Stand (X=-8, Y=+8)
    sx, sy = -8.0, 8.0
    # A) Stepped Molded Plinth Foot + Single Watertight 24-Gadroon Fluted Pewter Dome (ZERO Z-fighting!)
    add_lathe_ue(bm, (sx, sy, z0), [(13.5, 0.0), (13.65, 0.55), (13.15, 0.95), (12.6, 1.15)], segs=48, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_pewter_matte")
    add_lathe_ue(bm, (sx, sy, z0 + 0.92), [(13.15, -0.26), (13.62, 0.0), (13.15, 0.26), (12.85, 0.0)], segs=48, mat_idx=stand_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")
    # 24-flute gadrooned antique pewter pedestal bell aligned 1:1 with stand_fluted_pewter dark valley patina (u_repeats=2 -> 24 ribs!)
    add_lathe_ue(
        bm, (sx, sy, z0),
        [(12.65, 1.05), (11.8, 2.35), (9.8, 3.85), (7.2, 5.25), (5.5, 6.45)],
        segs=48, mat_idx=stand_mat, smooth=True, flute_amp_cm=0.24, flute_freq=24,
        uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_fluted_pewter", custom_ring_vs=[0.96, 0.72, 0.48, 0.24, 0.04], u_repeats=2,
    )
    # Turned bronze collar + Chased Pewter Frieze Waist + Baroque Urn Baluster Lower Stem (Z = 6.3..15.8 cm)
    add_lathe_ue(bm, (sx, sy, z0 + 6.45), [(5.35, -0.28), (5.88, 0.0), (5.35, 0.28), (5.05, 0.0)], segs=48, mat_idx=stand_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")
    add_lathe_ue(
        bm, (sx, sy, z0),
        [(5.35, 6.45), (4.45, 7.6), (3.55, 9.0), (2.75, 10.6)],
        segs=40, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_chased_pewter", custom_ring_vs=[0.92, 0.65, 0.36, 0.08], u_repeats=3,
    )
    add_lathe_ue(
        bm, (sx, sy, z0),
        [(2.75, 10.55), (3.65, 11.95), (3.85, 13.05), (3.25, 14.15), (2.55, 15.10), (4.20, 15.75)],
        segs=40, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_pewter_matte",
    )
    add_lathe_ue(bm, (sx, sy, z0 + 13.05), [(3.62, -0.58), (4.18, 0.0), (3.62, 0.58), (3.32, 0.0)], segs=36, mat_idx=stand_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_chased_brass", u_repeats=2)

    # B) Carved Baroque Turned Urn Baluster Columns between Tier 1->2 & Tier 2->3!
    def add_baroque_baluster_column(z_bot: float, z_top: float, r_base: float, r_bulb: float):
        h_col = z_top - z_bot
        # Lower flared pedestal foot + concave cove
        add_lathe_ue(
            bm, (sx, sy, z0 + z_bot),
            [(r_base * 1.48, 0.0), (r_base * 1.15, h_col * 0.09), (r_base * 0.88, h_col * 0.22), (r_bulb * 0.96, h_col * 0.36)],
            segs=36, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_pewter_matte",
        )
        # Central chased baroque pewter urn bulb (EXACT zero-stretch u_repeats=2!)
        add_lathe_ue(
            bm, (sx, sy, z0 + z_bot),
            [(r_bulb * 0.95, h_col * 0.35), (r_bulb * 1.14, h_col * 0.48), (r_bulb * 1.06, h_col * 0.62), (r_base * 0.84, h_col * 0.74)],
            segs=36, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_chased_pewter", custom_ring_vs=[0.90, 0.62, 0.34, 0.08], u_repeats=2,
        )
        # Upper concave neck + lotus capital supporting tray underside
        add_lathe_ue(
            bm, (sx, sy, z0 + z_bot),
            [(r_base * 0.85, h_col * 0.73), (r_base * 0.78, h_col * 0.84), (r_base * 1.08, h_col * 0.93), (r_base * 1.45, h_col)],
            segs=36, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_pewter_matte",
        )
        # Oxidized chased antique-bronze waist collar + upper/lower bronze bead rings
        add_lathe_ue(bm, (sx, sy, z0 + z_bot + h_col * 0.48), [(r_bulb * 1.06, -0.52), (r_bulb * 1.24, 0.0), (r_bulb * 1.06, 0.52), (r_bulb * 0.92, 0.0)], segs=36, mat_idx=stand_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_chased_brass", u_repeats=2)
        add_lathe_ue(bm, (sx, sy, z0 + z_bot + h_col * 0.22), [(r_base * 0.82, -0.22), (r_base * 1.02, 0.0), (r_base * 0.82, 0.22)], segs=32, mat_idx=stand_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")
        add_lathe_ue(bm, (sx, sy, z0 + z_bot + h_col * 0.84), [(r_base * 0.75, -0.22), (r_base * 0.96, 0.0), (r_base * 0.75, 0.22)], segs=32, mat_idx=stand_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")

    add_baroque_baluster_column(16.6, 30.8, r_base=2.55, r_bulb=3.15)
    add_baroque_baluster_column(31.8, 45.3, r_base=2.10, r_bulb=2.60)

    # C) 3 Sculpted Matte Aged-Pewter Trays w/ Stepped Cavetto Undersides, Planar Engraved Medallions & Turned Baluster Galleries!
    tier_specs = [
        (21.2, 16.7, 24, 32, 8),  # Bottom tier: R=21.2, Z_top=16.7, 24 spindles, 32 rim flutes, 8 corner finials
        (15.9, 31.9, 20, 24, 5),  # Middle tier: R=15.9, Z_top=31.9, 20 spindles, 24 rim flutes, 5 corner finials
        (10.8, 46.3, 16, 16, 4),  # Top tier:    R=10.8, Z_top=46.3, 16 spindles, 16 rim flutes, 4 corner finials
    ]
    for tr, tz, n_posts, rim_flutes, n_fin in tier_specs:
        # 1) Stepped Baroque Cavetto Underside + Gadrooned Rim Wall (cap_top=False so planar engraved well sits cleanly on top!)
        under_prof = [
            (2.2, -1.65), (tr * 0.42, -1.55), (tr * 0.56, -1.25), (tr * 0.82, -1.08),
            (tr * 0.94, -0.78), (tr * 0.99, -0.35), (tr + 0.22, 0.12), (tr + 0.06, 0.48), (tr - 0.55, 0.45), (tr - 0.82, -0.02),
        ]
        add_lathe_ue(
            bm, (sx, sy, z0 + tz), under_prof, segs=48, mat_idx=stand_mat, smooth=True, cap_top=False,
            flute_amp_cm=0.14, flute_freq=rim_flutes, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_pewter_matte",
        )
        # 2) Watertight Planar Top-Down Engraved Matte Pewter Medallion Tray Well (positive signed volume -> guaranteed +Z upward normal!)
        well_r = tr - 0.72
        add_lathe_ue(
            bm, (sx, sy, z0 + tz),
            [(0.3, -0.08), (well_r, -0.08), (well_r, 0.03), (well_r * 0.88, 0.01), (well_r * 0.58, 0.00), (well_r * 0.28, 0.01), (0.3, 0.01)],
            segs=48, mat_idx=stand_mat, smooth=True,
            uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_tray_top", planar_xy_scale_cm=(well_r * 2.02, well_r * 2.02),
        )
        # 3) Matte Antique-Bronze Outer Rim Molding + Twin Molded Gallery Rails (lower curb + upper handrail!)
        add_lathe_ue(bm, (sx, sy, z0 + tz + 0.34), [(tr - 0.22, -0.20), (tr + 0.28, 0.0), (tr - 0.12, 0.24), (tr - 0.42, 0.0)], segs=48, mat_idx=stand_mat, smooth=True, close_profile_loop=True, flute_amp_cm=0.14, flute_freq=rim_flutes, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")
        gal_r = tr - 0.42
        add_lathe_ue(bm, (sx, sy, z0 + tz + 1.88), [(gal_r - 0.22, -0.22), (gal_r + 0.26, 0.0), (gal_r - 0.22, 0.26), (gal_r - 0.44, 0.0)], segs=48, mat_idx=stand_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")
        add_lathe_ue(bm, (sx, sy, z0 + tz + 0.92), [(gal_r - 0.14, -0.10), (gal_r + 0.14, 0.0), (gal_r - 0.14, 0.10)], segs=48, mat_idx=stand_mat, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")
        # 4) Turned Victorian Baluster Gallery Spindles + Corner Acorn Finials (ZERO plain toothpick cylinders!)
        fin_step = max(1, n_posts // n_fin)
        for pi in range(n_posts):
            pa = (pi / float(n_posts)) * math.tau
            px, py = sx + gal_r * math.cos(pa), sy + gal_r * math.sin(pa)
            is_fin = (pi % fin_step == 0)
            if is_fin:
                # Slightly bolder antique-bronze corner post crowned w/ turned acorn finial!
                add_lathe_ue(
                    bm, (px, py, z0 + tz + 0.35),
                    [(0.34, 0.0), (0.24, 0.35), (0.36, 0.78), (0.22, 1.25), (0.34, 1.55), (0.38, 1.82), (0.28, 2.15), (0.08, 2.38)],
                    segs=8, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass",
                )
            else:
                # Turned miniature matte-pewter baluster spindle w/ central pearl swell!
                add_lathe_ue(
                    bm, (px, py, z0 + tz + 0.35),
                    [(0.28, 0.0), (0.17, 0.32), (0.27, 0.76), (0.16, 1.20), (0.26, 1.54)],
                    segs=8, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_pewter_matte",
                )

    # D) Ornate Cast Victorian Lotus Socket & Pierced Gothic-Scroll Trefoil Carry Handle (Z = 46.3..59.8 cm!)
    add_lathe_ue(
        bm, (sx, sy, z0 + 46.3),
        [(2.65, 0.0), (2.05, 0.9), (1.55, 2.1), (2.45, 3.3), (2.75, 4.3), (1.85, 5.2), (1.35, 5.7)],
        segs=24, mat_idx=stand_mat, smooth=True, flute_amp_cm=0.14, flute_freq=12, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_chased_brass", u_repeats=2,
    )
    # Pinched Victorian Gothic-heart scroll carry ring + twin curled lower side volutes + top acorn crown!
    ring_pts, ring_rads = [], []
    for k in range(28):
        t = (k / 28.0) * math.tau
        # Graceful pinched Victorian gothic-arch ring silhouette (wider lower cheeks, poised ogee crest!)
        rx_h = 3.55 * math.sin(t) * (1.0 - 0.22 * max(0.0, math.cos(t)))
        rz_h = 4.25 * math.cos(t) + 0.65 * (max(0.0, math.cos(t)) ** 3)
        ring_pts.append((sx + rx_h, sy, z0 + 55.3 + rz_h))
        ring_rads.append(0.42 + 0.16 * abs(math.sin(t)))
    add_tube_path_ue(bm, ring_pts, ring_rads, segs=10, mat_idx=stand_mat, smooth=True, closed_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")
    # Twin cast C-scroll base ears flanking the handle socket + turned acorn top finial!
    for sgn in (-1.0, 1.0):
        ear_ctrl = [(sx + sgn * 1.5, sy, z0 + 51.2), (sx + sgn * 3.8, sy, z0 + 51.8), (sx + sgn * 4.4, sy, z0 + 53.6), (sx + sgn * 3.1, sy, z0 + 54.4)]
        add_tube_path_ue(bm, catmull_rom_chain(ear_ctrl, 12), [lerp(0.36, 0.20, k / 11.0) for k in range(12)], segs=8, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")
    add_lathe_ue(bm, (sx, sy, z0 + 59.9), [(0.55, 0.0), (0.88, 0.55), (0.72, 1.25), (0.18, 1.85)], segs=12, mat_idx=stand_mat, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="stand_aged_brass")

    # 13 Heightmap-Displaced Luxury 3D Parisian Patisserie across all 3 Silver Tiers (ALL 4 varieties: Berry Tart, Opera Cake, Macaron, Puff Cream Tart!)
    tier_patterns = [
        (16.7, 13.0, [0, 2, 1, 3, 2, 0]),  # Bottom tier: 6 alternating pastries!
        (31.9,  9.2, [1, 3, 2, 0]),        # Middle tier: 4 pastries!
        (46.3,  5.0, [2, 0, 3]),           # Top tier: 3 pastries!
    ]
    for tier_z, tier_r, kinds in tier_patterns:
        cnt = len(kinds)
        for pi, knd in enumerate(kinds):
            ang = (pi / float(cnt)) * math.tau + tier_z * 0.11
            px, py = sx + tier_r * math.cos(ang), sy + tier_r * math.sin(ang)
            add_heightmap_patisserie_ue(bm, uv_lay, uv_tag, (px, py, z0 + tier_z), kind=knd, yaw_deg=math.degrees(ang) + pi * 37.0, pat_mat=2)

    # 2) MUSEUM-GRADE 48-Seg Fluted Baroque Chased Sterling Silver Teapot & PLANAR Zero-Stretch Salver (X=-17, Y=-23)
    tx, ty = -17.0, -23.0
    # Scalloped Pie-Crust Silver Salver Tray — PLANAR TOP-DOWN XY UVs (ZERO radial stretching!)
    add_lathe_ue(bm, (tx, ty, z0), [(12.2, 0.0), (14.4, 0.65), (15.0, 1.35), (14.4, 1.65), (12.8, 1.15), (0.4, 1.05)], segs=48, mat_idx=0, smooth=True, flute_amp_cm=0.32, flute_freq=16, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_chased", planar_xy_scale_cm=(30.0, 24.0))
    add_lathe_ue(bm, (tx, ty, z0), [(14.7, 1.32), (15.15, 1.52), (14.65, 1.74), (14.3, 1.52)], segs=48, mat_idx=0, smooth=True, close_profile_loop=True, flute_amp_cm=0.32, flute_freq=16, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # Teapot Part A: Gleaming Brushed Satin Sterling Silver Pedestal Foot + Neck Collar (ZERO stretching or seam clipping!)
    add_lathe_ue(bm, (tx, ty, z0 + 1.05), [(7.4, 0.0), (7.8, 0.7), (6.4, 1.8), (5.4, 3.2), (7.6, 5.2)], segs=48, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_smooth")
    # Teapot Part B: Main Baroque Repoussé Belly (EXACT 1:1 ZERO-STRETCH u_repeats=3, true arc-length V 0.07..0.93, ZERO seam Z-fighting!)
    belly_prof = [(7.5, 5.1), (10.6, 8.2), (12.3, 11.6), (12.2, 14.8), (10.2, 18.2), (7.8, 20.2)]
    belly_vs   = [0.93, 0.73, 0.51, 0.33, 0.16, 0.07]
    add_lathe_ue(bm, (tx, ty, z0 + 1.05), belly_prof, segs=48, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_chased", custom_ring_vs=belly_vs, u_repeats=3)
    # Teapot Part C: Smooth Brushed Silver Neck Collar + Chased Domed Lid Skirt (EXACT 1:1 ZERO-STRETCH u_repeats=4!) + Smooth Crown!
    add_lathe_ue(bm, (tx, ty, z0 + 1.05), [(7.85, 20.15), (6.55, 21.8), (7.6, 22.5)], segs=48, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_smooth")
    lid_skirt_prof = [(7.6, 22.4), (7.1, 23.8), (5.8, 25.3), (4.2, 26.4)]
    lid_skirt_vs   = [0.80, 0.62, 0.40, 0.20]
    add_lathe_ue(bm, (tx, ty, z0 + 1.05), lid_skirt_prof, segs=48, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_chased", custom_ring_vs=lid_skirt_vs, u_repeats=4)
    add_lathe_ue(bm, (tx, ty, z0 + 1.05), [(4.3, 26.3), (2.2, 27.2), (1.0, 27.6)], segs=48, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_smooth")
    # Sculpted 3D Miniature Rosebud Finial & Clean Jeweler Gilt Collar Rings framing Belly-to-Neck & Lid Rim (ZERO clipping!)
    add_lathe_ue(bm, (tx, ty, z0 + 28.4), [(1.4, 0.0), (0.85, 0.8), (2.1, 1.8), (2.3, 2.8), (1.5, 3.7), (0.4, 4.3)], segs=18, mat_idx=0, smooth=True, flute_amp_cm=0.22, flute_freq=7, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    add_lathe_ue(bm, (tx, ty, z0 + 21.25), [(7.72, -0.34), (8.28, 0.0), (7.72, 0.34), (7.45, 0.0)], segs=48, mat_idx=0, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    add_lathe_ue(bm, (tx, ty, z0 + 23.48), [(7.45, -0.22), (7.95, 0.0), (7.45, 0.22), (7.22, 0.0)], segs=48, mat_idx=0, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # Ultra-Smooth 26-Pt Catmull-Rom Gooseneck Spout & Baroque Handle
    sp_ang = math.radians(28.0)
    cs, ss = math.cos(sp_ang), math.sin(sp_ang)
    sp_ctrl = [
        (tx + 9.2 * cs,  ty + 9.2 * ss,  z0 + 8.6),
        (tx + 14.2 * cs, ty + 14.2 * ss, z0 + 10.2),
        (tx + 17.2 * cs, ty + 17.2 * ss, z0 + 15.8),
        (tx + 19.8 * cs, ty + 19.8 * ss, z0 + 21.8),
        (tx + 22.8 * cs, ty + 22.8 * ss, z0 + 24.4),
        (tx + 24.6 * cs, ty + 24.6 * ss, z0 + 24.8),
    ]
    sp_pts = catmull_rom_chain(sp_ctrl, 26)
    sp_rads = [lerp(2.85, 0.88, (k / 25.0) ** 0.78) + (0.28 if k == 25 else 0.0) for k in range(26)]
    add_tube_path_ue(bm, sp_pts, sp_rads, segs=16, mat_idx=0, smooth=True, aspect_y=0.86, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_smooth")
    add_lathe_ue(bm, (tx + 10.8 * cs, ty + 10.8 * ss, z0 + 9.2), [(3.5, -0.8), (3.7, 0.4), (2.9, 1.4)], segs=18, mat_idx=0, smooth=True, rot_pyr_deg=(68.0, 28.0, 0.0), flute_amp_cm=0.25, flute_freq=10, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    hdl_ctrl = [
        (tx - 8.4 * cs,  ty - 8.4 * ss,  z0 + 20.2),
        (tx - 14.8 * cs, ty - 14.8 * ss, z0 + 22.4),
        (tx - 18.8 * cs, ty - 18.8 * ss, z0 + 18.2),
        (tx - 18.4 * cs, ty - 18.4 * ss, z0 + 11.8),
        (tx - 15.2 * cs, ty - 15.2 * ss, z0 + 8.0),
        (tx - 10.4 * cs, ty - 10.4 * ss, z0 + 7.4),
    ]
    h_tp_pts = catmull_rom_chain(hdl_ctrl, 26)
    h_tp_rads = [1.05 + 0.25 * math.sin((k / 25.0) * math.pi) for k in range(26)]
    add_tube_path_ue(bm, h_tp_pts, h_tp_rads, segs=12, mat_idx=0, smooth=True, aspect_y=0.68, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="silver_smooth")
    for hi in (3, 22):
        add_lathe_ue(bm, h_tp_pts[hi], [(1.42, -0.55), (1.50, 0.0), (1.42, 0.55)], segs=12, mat_idx=4, smooth=True)
    add_tube_path_ue(bm, catmull_rom_chain([h_tp_pts[5], (h_tp_pts[5][0] - 1.4 * cs, h_tp_pts[5][1] - 1.4 * ss, h_tp_pts[5][2] + 1.8), (h_tp_pts[5][0] - 0.3 * cs, h_tp_pts[5][1] - 0.3 * ss, h_tp_pts[5][2] + 2.4)], 8), [lerp(0.75, 0.22, k / 7.0) for k in range(8)], segs=8, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # 3) 4 Zero-Stretch Royal English Bone-China Teacups w/ Smooth Rococo Handles & 3D Fiddle Teaspoons!
    add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, (  4.0,  44.0, z0),  15.0, atlas_mat=0, tea_mat=1, is_hero=False)
    add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, (-44.0,   4.0, z0), -75.0, atlas_mat=0, tea_mat=1, is_hero=False)
    add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, (  4.0, -44.0, z0), 165.0, atlas_mat=0, tea_mat=1, is_hero=False)
    add_teacup_and_saucer_ue(bm, uv_lay, uv_tag, ( 44.0,  -2.0, z0), -55.0, atlas_mat=0, tea_mat=1, is_hero=True)

    # 4) Hero Prop #2: 48-Seg Zero-Stretch Victorian Antique Brass Calling Bell (u_repeats=4 on chased shoulder!)
    bx, by = 40.0, 19.0
    add_lathe_ue(bm, (bx, by, z0), [(6.8, 0.0), (7.2, 0.55), (6.8, 1.15), (6.1, 1.35)], segs=48, mat_idx=4, smooth=True)
    # Bell rim skirt (smooth spun brass) + chased shoulder (EXACT 1:1 u_repeats=4, V 0.08..0.92!) + turned handle (smooth spun brass!)
    add_lathe_ue(bm, (bx, by, z0 + 1.25), [(6.65, 0.0), (6.85, 0.35), (6.30, 0.85), (5.75, 1.45)], segs=48, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    add_lathe_ue(bm, (bx, by, z0 + 1.25), [(5.78, 1.40), (5.52, 2.05), (5.20, 3.05), (4.68, 4.35), (3.72, 5.65), (2.45, 6.55)], segs=48, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased", custom_ring_vs=[0.92, 0.80, 0.62, 0.40, 0.20, 0.08], u_repeats=4)
    add_lathe_ue(bm, (bx, by, z0 + 1.25), [(2.50, 6.50), (1.35, 7.25), (1.95, 7.80), (1.15, 8.45), (1.05, 9.65), (1.72, 10.95), (1.42, 12.15), (0.85, 13.05), (1.30, 13.65), (0.65, 14.35)], segs=48, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    for z_b, r_b in ((1.95, 6.05), (2.40, 5.72)):
        add_lathe_ue(bm, (bx, by, z0 + z_b), [(r_b - 0.14, -0.14), (r_b + 0.18, 0.0), (r_b - 0.14, 0.14)], segs=48, mat_idx=0, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    fin_pts = [(bx + 1.35 * math.cos((k / 18.0) * math.tau), by, z0 + 16.5 + 1.55 * math.sin((k / 18.0) * math.tau)) for k in range(18)]
    add_tube_path_ue(bm, fin_pts, [0.30 + 0.08 * abs(math.sin((k / 18.0) * math.tau)) for k in range(18)], segs=8, mat_idx=0, smooth=True, closed_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # 5) Hero Prop #3: Museum-Grade Open 00:00 Midnight Pocket Watch + 44 Interlocking 3D Chain Links + Watch-Key Fob! (X=+42, Y=-20)
    wx, wy = 42.0, -20.0
    # 48-Flute Milled Coin-Edge Gold Watch Case Base
    add_lathe_ue(bm, (wx, wy, z0), [(5.8, 0.0), (6.55, 0.45), (6.72, 1.15), (6.72, 1.85), (6.35, 2.15)], segs=48, mat_idx=0, smooth=True, flute_amp_cm=0.10, flute_freq=48, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    # Razor-Sharp Circular Enamel 00:00 Watch Dial Plate (exact locked V3 orientation: XII -> -X hinge, clockwise!)
    R_dial = 5.75
    v_dc = bm.verts.new(ue_to_bl(wx, wy, z0 + 2.18))
    d_ring, d_uvs = [], []
    for s in range(44):
        ang = (s / 44.0) * math.tau
        d_ring.append(bm.verts.new(ue_to_bl(wx + R_dial * math.cos(ang), wy + R_dial * math.sin(ang), z0 + 2.18)))
        # Viewer looks from +X toward -X: -X = 12 o'clock (top), -Y = 3 o'clock (RIGHT!), +Y = 9 o'clock (LEFT!)
        u_d = 0.5 - 0.465 * math.sin(ang)
        v_d = 0.5 + 0.465 * math.cos(ang)
        d_uvs.append(map_quadrant_uv(u_d, v_d, "watch_dial"))
    uv_dc = map_quadrant_uv(0.5, 0.5, "watch_dial")
    for s in range(44):
        sn = (s + 1) % 44
        f = bm.faces.new((v_dc, d_ring[s], d_ring[sn]))
        f.material_index = 0; f.smooth = True
        for lp, uvc in zip(f.loops, [uv_dc, d_uvs[s], d_uvs[sn]]): lp[uv_lay].uv = uvc
        f[uv_tag] = 1
    # Stepped Chamfered Gold Outer Bezel Frame
    add_lathe_ue(bm, (wx, wy, z0 + 2.22), [(5.55, -0.22), (6.72, -0.18), (6.68, 0.36), (6.20, 0.54), (5.62, 0.44)], segs=48, mat_idx=0, smooth=True, close_profile_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # TRUE 3D Sculpted Breguet Moon-Tip Filigree Watch Hands pointing straight to XII (00:00 Midnight!)
    add_lathe_ue(bm, (wx, wy, z0 + 2.18), [(0.52, 0.0), (0.46, 0.48), (0.22, 0.62)], segs=16, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    # Minute hand (slender needle + pierced Breguet moon ring near tip!)
    add_beam_ue(bm, (wx + 0.95, wy, z0 + 2.40), (wx - 3.35, wy + 0.06, z0 + 2.40), 0.24, 0.12, mat_idx=4, bevel_cm=0.0)
    add_beam_ue(bm, (wx - 4.10, wy + 0.08, z0 + 2.40), (wx - 4.85, wy + 0.09, z0 + 2.40), 0.14, 0.10, mat_idx=4, bevel_cm=0.0)
    add_lathe_ue(bm, (wx - 3.72, wy + 0.07, z0 + 2.40), [(0.34, -0.06), (0.50, -0.06), (0.50, 0.06), (0.34, 0.06)], segs=14, mat_idx=4, smooth=True, close_profile_loop=True)
    # Hour hand (slightly shorter & wider w/ Breguet moon ring!)
    add_beam_ue(bm, (wx + 0.75, wy, z0 + 2.52), (wx - 2.35, wy - 0.14, z0 + 2.52), 0.34, 0.12, mat_idx=4, bevel_cm=0.0)
    add_beam_ue(bm, (wx - 3.05, wy - 0.18, z0 + 2.52), (wx - 3.65, wy - 0.22, z0 + 2.52), 0.16, 0.10, mat_idx=4, bevel_cm=0.0)
    add_lathe_ue(bm, (wx - 2.70, wy - 0.16, z0 + 2.52), [(0.32, -0.06), (0.50, -0.06), (0.50, 0.06), (0.32, 0.06)], segs=14, mat_idx=4, smooth=True, close_profile_loop=True)

    # Articulated 3-Knuckle Barrel Hinge connecting Watch Base to Concave Chased Open Hunter Lid!
    for hy_off in (-1.15, 0.0, 1.15):
        add_cylinder_ue(bm, (wx - 6.75, wy + hy_off - 0.42, z0 + 2.05), (wx - 6.75, wy + hy_off + 0.42, z0 + 2.05), 0.46, 0.46, segs=12, mat_idx=0, smooth=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    # Ribbed Antique Onion Winding Crown + Swiveling Elliptical Bow Ring (at +Y side = 3 o'clock / pendant!)
    add_lathe_ue(bm, (wx - 6.9, wy, z0 + 1.15), [(0.55, 0.0), (0.55, 0.75), (1.15, 1.15), (1.28, 1.75), (0.95, 2.30), (0.35, 2.45)], segs=18, mat_idx=0, smooth=True, rot_pyr_deg=(-90.0, 0.0, 0.0), flute_amp_cm=0.14, flute_freq=18, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    bow_pts = [(wx - 8.7 - 1.55 * math.cos((k / 18.0) * math.tau), wy + 1.75 * math.sin((k / 18.0) * math.tau), z0 + 1.15) for k in range(18)]
    add_tube_path_ue(bm, bow_pts, [0.26] * 18, segs=8, mat_idx=0, smooth=True, closed_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")
    # Sculpted Concave Engine-Turned Chased Open Hunter Lid (open ~74 deg toward -X, BOTH inside & outside chased gold!)
    lid_prof = [(5.75, -0.15), (6.58, 0.10), (6.58, 0.58), (5.85, 0.96), (3.60, 1.38), (0.35, 1.52)]
    add_lathe_ue(bm, (wx - 7.85, wy, z0 + 7.45), lid_prof, segs=40, mat_idx=0, smooth=True, rot_pyr_deg=(-74.0, 0.0, 0.0), uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")

    # 44 REAL INTERLOCKING 3D SCULPTED OVAL GOLD CHAIN LINKS coiled gracefully CLEAR of hero saucer (3+ cm margin!) + Watch-Key Fob!
    ch_ctrl = [
        (wx - 10.1, wy + 0.2,  z0 + 0.34),
        (wx -  9.6, wy - 7.4,  z0 + 0.22),
        (wx -  2.8, wy - 11.2, z0 + 0.20),
        (wx +  6.2, wy -  9.8, z0 + 0.20),
        (wx + 11.2, wy -  3.6, z0 + 0.20),
        (wx + 10.2, wy +  2.4, z0 + 0.20),
        (wx +  7.8, wy +  5.2, z0 + 0.20),
    ]
    n_links = 44
    ch_path = catmull_rom_chain(ch_ctrl, n_links + 1)
    for li in range(n_links):
        p0 = Vector(ch_path[li])
        p1 = Vector(ch_path[li + 1])
        mid = (p0 + p1) * 0.5
        d = (p1 - p0)
        yaw_l = math.atan2(d.y, d.x)
        # Alternate flat-resting (+16 deg roll) and upright-interlocked (-74 deg roll) oval links so EVERY link threads cleanly through its neighbor!
        roll_l = math.radians(16.0 if (li % 2 == 0) else -74.0)
        # Raise upright links slightly by 0.14 cm so bottom edge kisses cloth flush without sinking
        z_l = mid.z + (0.04 if li % 2 == 0 else 0.16)
        cy_l, sy_l = math.cos(yaw_l), math.sin(yaw_l)
        cr_l, sr_l = math.cos(roll_l), math.sin(roll_l)
        # Oval link: half-length 0.68 cm along path, half-width 0.38 cm
        l_pts = []
        for k in range(10):
            a = (k / 10.0) * math.tau
            lx = 0.68 * math.cos(a)
            ly_loc = 0.36 * math.sin(a)
            ly = ly_loc * cr_l
            lz = ly_loc * sr_l
            wx_l = mid.x + lx * cy_l - ly * sy_l
            wy_l = mid.y + lx * sy_l + ly * cy_l
            l_pts.append((wx_l, wy_l, z_l + lz))
        add_tube_path_ue(bm, l_pts, [0.13] * 10, segs=6, mat_idx=0, smooth=True, closed_loop=True, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_smooth")

    # Sculpted Antique Victorian Brass Watch-Key / Gothic Seal Fob resting flat at chain end!
    fob_p = ch_path[-1]
    fob_d = Vector(ch_path[-1]) - Vector(ch_path[-2])
    fob_yaw = math.degrees(math.atan2(fob_d.y, fob_d.x))
    add_lathe_ue(bm, (fob_p[0], fob_p[1], z0 + 0.55), [(0.30, 0.0), (0.85, 0.8), (0.45, 1.6), (1.35, 2.6), (1.45, 3.8), (0.75, 4.6), (0.25, 4.9)], segs=14, mat_idx=0, smooth=True, rot_pyr_deg=(90.0, fob_yaw, 0.0), flute_amp_cm=0.14, flute_freq=6, uv_lay=uv_lay, uv_tag=uv_tag, uv_quad="brass_chased")

    # 6) 6 Organically Sculpted Melted-Crater Dripping Honey-Beeswax Floating Candles (EXACT LOCKED WICKS!)
    wick_coords = []
    for ci, (cx, cy, zb, h_cm, r_cm, tp, tr) in enumerate(FLOATING_CANDLES):
        # 28-seg organically sculpted melted candle body w/ dished molten wax crater & scalloped overflow lip!
        n_s = 28
        n_z = 22
        pitch, yaw, roll = math.radians(tp), 0.0, math.radians(tr)
        cxf = Matrix.Translation(ue_to_bl(cx, cy, zb)) @ Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
        c_rings = []
        c_vs = []
        # Profile: organically rounded melted wax stalactite drip bottom (-2.8 cm, ZERO sharp geometric cone!) -> pillar -> scalloped melted crater!
        z_stops = [-2.8, -2.2, -1.2, 0.0] + [lerp(0.6, h_cm - 0.6, j / 14.0) for j in range(15)] + [h_cm + 0.15, h_cm - 0.45, h_cm - 1.45]
        r_stops = [0.22, 0.62, 0.88, 0.99] + [1.02 - 0.04 * math.sin((j / 14.0) * math.pi) for j in range(15)] + [0.92, 0.68, 0.18]
        for zi, (zl, rm) in enumerate(zip(z_stops, r_stops)):
            ring = []
            # Sculpt 6 organic tear-drop wax drip bulges clinging directly to the candle body!
            t_h = clamp01(zl / max(1.0, h_cm))
            for s in range(n_s):
                ang = (s / float(n_s)) * math.tau
                # Organic hand-dipped irregular wave
                org = 1.0 + 0.045 * math.sin(ang * 3.0 + ci * 1.7 + t_h * 4.0) + 0.025 * math.cos(ang * 5.0 - t_h * 6.0)
                drip_bulge = 0.0
                if 0.05 < t_h < 0.99 and rm > 0.75:
                    for di in range(6):
                        da = (di * 1.047 + ci * 0.73) % math.tau
                        d_len = 0.22 + 0.42 * ((di * 7 + ci * 3) % 5) / 4.0
                        d_bot = 1.0 - d_len
                        if t_h >= d_bot:
                            d_ang = math.atan2(math.sin(ang - da), math.cos(ang - da))
                            ang_w = math.exp(-((d_ang / 0.16) ** 2))
                            # Tear-drop swell at drip bottom tip!
                            u_d = (t_h - d_bot) / max(0.05, d_len)
                            prof_d = 0.55 + 0.55 * math.exp(-(((u_d - 0.14) / 0.14) ** 2))
                            drip_bulge += ang_w * prof_d * 0.18 * smoothstep(0.0, 0.08, u_d)
                # Scalloped melted top rim dip
                rim_scallop = 0.0
                if zi == len(z_stops) - 3:
                    rim_scallop = 0.65 * math.sin(ang * 3.0 + ci * 1.4) + 0.35 * math.cos(ang * 5.0 - ci)
                rr = max(0.08, r_cm * rm * org + r_cm * drip_bulge)
                ring.append(bm.verts.new(cxf @ Vector((rr * math.cos(ang) * 0.01, -rr * math.sin(ang) * 0.01, (zl + rim_scallop) * 0.01))))
            c_rings.append(ring)
            c_vs.append(clamp01(1.0 - t_h))
        for zi in range(len(c_rings) - 1):
            r0, r1 = c_rings[zi], c_rings[zi + 1]
            for s in range(n_s):
                sn = (s + 1) % n_s
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = 0; f.smooth = True
                u0, u1 = s / float(n_s), (s + 1) / float(n_s)
                for lp, (uu, vv) in zip(f.loops, [(u0, c_vs[zi]), (u1, c_vs[zi]), (u1, c_vs[zi + 1]), (u0, c_vs[zi + 1])]):
                    lp[uv_lay].uv = map_quadrant_uv(uu, vv, "beeswax")
                f[uv_tag] = 1
        for cap in (list(reversed(c_rings[0])), list(c_rings[-1])):
            fc = bm.faces.new(cap)
            fc.material_index = 0; fc.smooth = True
            for lp in fc.loops: lp[uv_lay].uv = map_quadrant_uv(0.5, 0.1, "beeswax")
            fc[uv_tag] = 1

        # Exact locked wick position matching C++ FloatingCandleWicks[6]!
        z_wick_top = zb + h_cm + 2.0
        add_cylinder_ue(bm, (cx, cy, zb + h_cm - 1.45), (cx, cy, z_wick_top), 0.30, 0.18, segs=8, mat_idx=3, smooth=True)
        wick_coords.append([round(cx, 2), round(cy, 2), round(z_wick_top + 0.6, 2)])

    mats = ["TeaServiceAtlas", "CrimsonTea", "PatisserieRelief", "CandleWick", "ForgedGothicIron", "CakeStandPewter"]
    obj, info = finalize_bmesh_object(bm, "SM_HM_PTP_TeaServiceIntact", mats, uv_lay, uv_tag, FBX_DIR / "SM_HM_PTP_TeaServiceIntact.fbx", ao_ray_dist_m=0.22, ao_samples=28)
    info["lods"] = export_offline_lods(obj, "SM_HM_PTP_TeaServiceIntact", ratios=(0.46, 0.20))
    info["candle_flame_anchors_ue_cm"] = wick_coords
    return obj, info


# ---------------------------------------------------------------------------
# Refined Candle Flames & Slender Ethereal Tea Steam (ZERO milky cone blocking pastries!)
# ---------------------------------------------------------------------------
def build_candle_flames(wick_coords: list[list[float]]) -> tuple[bpy.types.Object, dict]:
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    for ci, (wx, wy, wz) in enumerate(wick_coords):
        phase = (ci * 0.173 + 0.09) % 1.0
        flame_h = 7.6 + (ci % 3) * 0.55
        flame_r = 1.65 + (ci % 2) * 0.18
        profile = [(0.00, 0.22), (0.12, 0.78), (0.28, 1.00), (0.48, 0.84), (0.68, 0.52), (0.86, 0.22), (1.00, 0.04)]
        segs = 14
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
    """Slender, delicate curling steam ribbons rising gracefully from the 4th seat teacup (ZERO pastry obstruction!)."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    cx, cy, z0 = 44.0, -2.0, TABLE_TOP_Z + 10.2
    for wi, yaw_deg in enumerate((25.0, 115.0)):
        yr = math.radians(yaw_deg)
        cy_m, sy_m = math.cos(yr), math.sin(yr)
        n_v = 12
        rows = []
        for iv in range(n_v + 1):
            t = iv / float(n_v)
            w = lerp(2.2, 6.2, t ** 0.90)  # Delicate slender wisps instead of giant wide cone!
            z = z0 + t * 38.0
            sway = math.sin(t * math.pi * 2.1 + wi * 2.2) * 2.6 * t
            p0 = ue_to_bl(cx + sway * cy_m - w * sy_m, cy + sway * sy_m + w * cy_m, z)
            p1 = ue_to_bl(cx + sway * cy_m + w * sy_m, cy + sway * sy_m - w * cy_m, z)
            rows.append((bm.verts.new(p0), bm.verts.new(p1), t))
        for iv in range(n_v):
            a0, a1, t0 = rows[iv]; b0, b1, t1 = rows[iv + 1]
            f = bm.faces.new((a0, a1, b1, b0))
            f.material_index = 0; f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(0.0, t0), (1.0, t0), (1.0, t1), (0.0, t1)]):
                lp[uv_lay].uv = (uu, vv)
                lp[col_lay] = (vv, wi * 0.37 + 0.15, 1.0, 1.0)
    return finalize_bmesh_object(bm, "SM_HM_PTP_TeaSteam", ["TeaSteam"], uv_lay, None, FBX_DIR / "SM_HM_PTP_TeaSteam.fbx", keep_vc=True)


# ---------------------------------------------------------------------------
# Import Approved V3 Meshy Dolls (Read-Only Reference for Macro Harmony Preflight!)
# ---------------------------------------------------------------------------
def load_approved_v3_meshy_dolls_for_preview():
    pivots = [
        ("Matron", (   0.0,  105.5, 133.0), -90.0),
        ("Lady",   (-105.5,    0.0, 129.8),   0.0),
        ("Baron",  (   0.0, -105.8, 135.8),  90.0),
    ]
    mat_lookup = {
        "GuestLady":   get_or_build_preview_material("GuestLady"),
        "GuestBaron":  get_or_build_preview_material("GuestBaron"),
        "GuestMatron": get_or_build_preview_material("GuestMatron"),
    }

    def bind_doll_mats(obj):
        for i, m in enumerate(obj.data.materials):
            if m:
                for k, mv in mat_lookup.items():
                    if k.lower() in m.name.lower():
                        obj.data.materials[i] = mv
                        break

    fbx_bodies = V3_FBX_DIR / "SM_HM_PTP_GuestBodies.fbx"
    if fbx_bodies.exists():
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(fbx_bodies))
        for o in bpy.context.scene.objects:
            if o not in before and o.type == "MESH":
                bind_doll_mats(o)

    for role, pos_ue, yaw_deg in pivots:
        fbx_h = V3_FBX_DIR / f"SM_HM_PTP_GuestHead_{role}.fbx"
        if fbx_h.exists():
            before = set(bpy.context.scene.objects)
            bpy.ops.import_scene.fbx(filepath=str(fbx_h))
            for o in bpy.context.scene.objects:
                if o not in before and o.type == "MESH":
                    o.location = ue_to_bl(*pos_ue)
                    o.rotation_euler = Euler((0.0, 0.0, math.radians(-yaw_deg)), "XYZ")
                    bind_doll_mats(o)


# ---------------------------------------------------------------------------
# V4 Macro Pre-Flight Full-PBR Inspection Renders (6 Targeted Shots!)
# ---------------------------------------------------------------------------
def render_v4_macro_preflight():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 680
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.35

    world = bpy.data.worlds.new("QAWorldV4")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.05, 0.07, 1.0)
        bg.inputs[1].default_value = 0.90

    lights = [
        ("KeyTable",  "POINT", (0.12, 0.0, 1.56), (1.0, 0.80, 0.50), 280.0, 0.32),
        ("FillFront", "AREA",  (2.6,  0.8, 2.2),  (0.78, 0.86, 1.0), 340.0, 1.50),
        ("FillSide",  "AREA",  (-1.8, -2.4, 2.0), (0.88, 0.84, 0.92), 240.0, 1.40),
        ("RimBack",   "AREA",  (-2.5, 2.2, 2.8),  (0.95, 0.82, 0.68), 220.0, 1.20),
    ]
    for nm, ltype, loc, col, eng, sz in lights:
        ld = bpy.data.lights.new(nm, type=ltype)
        ld.color = col; ld.energy = eng
        if ltype == "POINT": ld.shadow_soft_size = sz
        else: ld.size = sz
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        if ltype == "AREA":
            lo.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("QACamV4")
    cam_o = bpy.data.objects.new("QACamV4", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def shoot(fname: str, cam_ue, look_ue, lens: float = 42.0):
        cam_d.lens = lens
        cam_o.location = ue_to_bl(*cam_ue)
        cam_o.rotation_euler = (ue_to_bl(*look_ue) - cam_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
        p = QA_BL_DIR / fname
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        print(f"[PTP_V4_BL_QA] {p}", flush=True)

    steam_obj = bpy.data.objects.get("SM_HM_PTP_TeaSteam")
    if steam_obj:
        steam_obj.hide_render = True

    # 1) Macro: East Hero Teacup (Rococo handle + fiddle spoon), Brass Bell & 00:00 Watch w/ 44 Interlocking Links!
    shoot("01_macro_tabletop_hero.png",     ( 92.0, -24.0, 118.0), ( 38.0,  -4.0,  90.0), lens=50.0)
    # 2) Macro: Fluted Chased Silver Teapot (Gooseneck spout + rosebud lid) & 3-Tier Pierced Stand w/ Real 3D Patisserie!
    shoot("02_macro_teapot_pastries.png",   ( 46.0, -52.0, 128.0), (-12.0,  -6.0, 108.0), lens=50.0)
    # 3) Macro: Carved Fluted Stone Medici Urn + 22-Petal Heirloom Roses, Rosebuds, Veined Leaves & Trailing Vines!
    shoot("03_macro_urn_and_roses.png",     (185.0,  62.0, 106.0), (104.6, 104.6,  72.0), lens=52.0)
    # 4) Macro: Empty 4th Victorian Salon Chair (Carved Baroque Scrollwork Crest + Real 3D Diamond Tufting + Brass Tacks!)
    shoot("04_macro_chair_carving_tuft.png",( 38.0, -44.0, 106.0), (114.0,  -4.0,  86.0), lens=48.0)
    # 5) Macro: Grand Parasol Underside (Brocade + Gold Galloon + Chantilly Lace + Fluted Tassels + Wrought-Iron Scrollwork!)
    shoot("05_macro_parasol_lace_iron.png", ( 95.0, -85.0, 182.0), (-82.0,  82.0, 232.0), lens=36.0)
    # 6) Hero Establishing Harmony (All 3 Meshy Dolls + V4 Table, Chairs, Tea Service, Roses, Urns & Grand Parasol!)
    shoot("06_hero_full_harmony.png",       (365.0, -76.0, 170.0), (-12.0,   0.0, 126.0), lens=32.0)

    if steam_obj:
        steam_obj.hide_render = False


def main():
    import sys
    tea_only = "--tea-service-only" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    if tea_only:
        _, info_tea = build_tea_service_intact()
        # Import existing V4 table + Meshy dolls for ultra-fast macro preflight of shots 01 & 02!
        for fbx_p in (FBX_DIR / "SM_HM_PTP_BanquetTableAndChairs.fbx",):
            if fbx_p.exists():
                before = set(bpy.context.scene.objects)
                bpy.ops.import_scene.fbx(filepath=str(fbx_p))
                for o in bpy.context.scene.objects:
                    if o not in before and o.type == "MESH":
                        for i, m in enumerate(o.data.materials):
                            if m:
                                for k in ("CarvedWood", "Tablecloth", "TuftedVelvet", "TeaServiceAtlas", "ParasolCanopy"):
                                    if k.lower() in m.name.lower():
                                        o.data.materials[i] = get_or_build_preview_material(k)
        load_approved_v3_meshy_dolls_for_preview()
        render_v4_macro_preflight()
        print("PTP_V4_1_TEA_SERVICE_OK", info_tea["tris"], [l["tris"] for l in info_tea["lods"]], flush=True)
        return

    _, info_pav   = build_parasol_pavilion()
    _, info_table = build_table_and_chairs()
    _, info_tea   = build_tea_service_intact()
    _, info_flm   = build_candle_flames(info_tea["candle_flame_anchors_ue_cm"])
    _, info_stm   = build_tea_steam()

    # Load approved V3 Meshy dolls for full-scene visual harmony check before rendering preflight shots!
    load_approved_v3_meshy_dolls_for_preview()
    render_v4_macro_preflight()

    blend_path = V4_ROOT / "HedgeMaze_PhantomTeaParty_Master_V4.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[PTP_V4] Saved Master Blend: {blend_path}", flush=True)

    meta = {
        "version": "V4_AAA_CloseUp_Overhaul",
        "blend": str(blend_path),
        "dimensions_cm": {"dais_top_z": DAIS_TOP_Z, "seat_top_z": SEAT_TOP_Z, "table_top_z": TABLE_TOP_Z, "table_r": TABLE_R},
        "gazebo_parasol": info_pav,
        "table_and_chairs": info_table,
        "tea_service": info_tea,
        "candle_flames": info_flm,
        "tea_steam": info_stm,
    }
    meta_path = V4_ROOT / "phantom_tea_party_v4_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PTP_V4_BLENDER_ALL_OK {meta_path}", flush=True)


if __name__ == "__main__":
    main()
