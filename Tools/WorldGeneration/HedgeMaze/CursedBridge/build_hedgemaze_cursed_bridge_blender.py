"""Blender 5.1 V2 Authoring Script: HedgeMaze Exclusive Crimson Event #18
「诡异的深渊断桥 (hedgeCursedBridge)」— Gothic Stone-Slab Bridge (石板桥),
Arched Voussoir Substructure, CAD-Locked Railing Joinery, 24-Ray BVH Cavity AO,
and 6-Layer Dark Abyss Parallax Mist.

Bound exclusively to 2 water-pool-free HedgeMaze transition room templates:
  - HM_TR_BroadRect_5x4   (16.0 x 12.8 m, full Y in [-640..+640] cm)
  - HM_TR_CloisterBay_6x4 (19.2 x 12.8 m, North hedge buttress at Y=+320 cm, Y in [-640..+320] cm)

Shared CAD Datum (UE cm, room-center origin, +X East, +Y North, +Z Up):
  - Chasm inner opening     : X in [-300.0 .. +300.0] cm (6.0 m sheer pitch-black abyss, Z = 0..-2400)
  - Bridge stone deck top   : Z_top = +4.0 cm (thick 20 cm dressed limestone slabs, Z = -16..+4)
  - Flush threshold ramp    : X in [+-326 .. +-368], smoothly meeting courtyard Z = 0.0
  - Carved stone parapets   : Y = +-198.0 cm (width 24 cm, Y in [186..210], Z_top = +30.0, cap Z = +31.0)
  - 4 Gothic Newel Pillars  : X = +-322.0, Y = +-204.0 (shaft 46x46 cm -> X in [299..345], Y in [181..227])
  - Chasm Flank Coping Curb : X = +-322.0, Z_top = +30.0 (cap +31.0), embeds 5 cm into Newel footing (Y = +-226)
  - Flank Iron Guardrail    : X = +-322.0 (dead-center on Newel N/S face!), rails at Z = 35 / 68 / 106,
                              embedded 5 cm into Newel stone (Y = +-222) through bolted rosette flange plates!
  - Bridge Iron Balustrade  : Y = +-198.0, rails at EXACT Z = 35 / 68 / 106, embedded 6 cm into Newel inner face
                              (X = +-305) through flange plates -> passes through break-edge forged stanchion post
                              at X = +-184.0 -> terminates in clean 10 cm straight stub (X = +-174, 0 deg yaw/pitch)!
  - Repair Span Balustrade  : Y = +-198.0, rails at EXACT Z = 35 / 68 / 106, heavy bolted splice collar sleeves
                              wrapping X = +-184.0 posts & stubs cleanly + central carved stone keystone pier at X = 0!

Approved HedgeMaze Materials (+0 MB new texture VRAM, 100% SM6 Nanite-ready):
  - CryptArchStone    -> /Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_CryptArchStone
                         (discrete cut-stone shader: per-block 3-variant quarry hash VC.g, 24-ray BVH AO VC.r,
                          mortar/dressed/bevel catchlight VC.b — ZERO horizontal diagonal streaks!)
  - GateAshlar        -> /Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Ashlar
  - WallAshlar        -> /Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_WallAshlar
  - ForgedGothicIron  -> /Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron
  - RustedWroughtIron -> /Game/Dungeons/HedgeMaze/Materials/M_HM_RustedWroughtIron
  - NordicRoot        -> /Game/Dungeons/HedgeMaze/Materials/M_HM_NordicRoot
  - AbyssVoid         -> /Game/Dungeons/HedgeMaze/CursedBridge/Materials/M_HM_CB_AbyssVoid
  - AbyssDarkMist     -> /Game/Dungeons/HedgeMaze/CursedBridge/Materials/M_HM_CB_AbyssDarkMist

Outputs (V1 preserved intact on F: for rollback!):
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CursedBridge/V2/
    - HedgeMaze_CursedBridge_StoneSlab_V2.blend
    - SM_HM_CB_AbyssShaft_5x4.fbx
    - SM_HM_CB_AbyssShaft_6x4.fbx
    - SM_HM_CB_BrokenBridge.fbx
    - SM_HM_CB_BridgeRepairSpan.fbx
    - SM_HM_CB_AbyssMist_5x4.fbx
    - SM_HM_CB_AbyssMist_6x4.fbx
    - hedgemaze_cursed_bridge_blender_v2_meta.json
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

OUT_DIR = Path(
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CursedBridge/V2"
)
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Shared CAD Datum Constants (UE cm) — NEVER diverge across the 3 solid meshes
# ---------------------------------------------------------------------------
CHASM_X = 300.0            # Sheer chasm opening X in [-300 .. +300]
DECK_Z_TOP = 4.0           # Walkable dressed stone bridge slab top
PARAPET_Y = 198.0          # Bridge stone parapet & balustrade centerline Y
PARAPET_W = 24.0           # Parapet wall thickness (Y in [186 .. 210])
PARAPET_Z_TOP = 30.0       # Parapet wall top; coping cap reaches +31.0
PARAPET_CAP_Z = 31.0       # Top surface of beveled stone coping cap

NEWEL_X = 322.0            # Bridge corner stone newel X centerline (= Flank guardrail X!)
NEWEL_Y = 204.0            # Bridge corner stone newel Y centerline
NEWEL_SHAFT_HALF = 23.0    # 46x46 cm shaft -> X in [299..345], Y in [181..227]
NEWEL_FOOT_HALF = 27.0     # 54x54 cm plinth -> X in [295..349], Y in [177..231]

RAIL_Z_BOT = 35.0          # Bottom forged-iron rail Z (4 cm above stone coping cap!)
RAIL_Z_MID = 68.0          # Mid forged-iron rail Z
RAIL_Z_FRIEZE = 97.5       # Gothic top-frieze ring bar centerline Z (between 91 and 104)
RAIL_Z_TOP = 106.0         # Sculpted top forged-iron handrail Z

POST_BREAK_X = 184.0       # Break-edge heavy forged stanchion post X
STUB_END_X = 174.0         # Clean 10 cm straight snapped iron rail stub inward from post
SLAB_BREAK_X = 168.0       # Clean stone deck mortar seam where RepairSpan meets BrokenBridge
PARAPET_SEAM_X = 174.0     # Clean stone parapet seam where RepairSpan parapet meets BrokenBridge


def ue_to_bl(x_cm: float, y_cm: float, z_cm: float) -> Vector:
    return Vector((x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp01((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def hash2(ix: int, iy: int, seed: int = 0) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 16777215.0


def fbm2(x: float, y: float, octaves: int = 3, seed: int = 0) -> float:
    val, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
    for o in range(octaves):
        fx, fy = x * freq, y * freq
        ix, iy = math.floor(fx), math.floor(fy)
        tx, ty = fx - ix, fy - iy
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        a = hash2(ix, iy, seed + o * 31)
        b = hash2(ix + 1, iy, seed + o * 31)
        c = hash2(ix, iy + 1, seed + o * 31)
        d = hash2(ix + 1, iy + 1, seed + o * 31)
        v = (a + (b - a) * tx) * (1.0 - ty) + (c + (d - c) * tx) * ty
        val += v * amp
        norm += amp
        amp *= 0.5
        freq *= 2.03
    return val / max(1e-6, norm)


# ---------------------------------------------------------------------------
# Solid Geometry Primitives (Blender 5.1 Bevel-Safe!)
# ---------------------------------------------------------------------------
def add_box_ue(
    bm: bmesh.types.BMesh,
    center_ue: tuple[float, float, float],
    size_ue: tuple[float, float, float],
    rot_pyr_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_idx: int = 0,
    bevel_cm: float = 0.0,
    smooth: bool = False,
) -> list[bmesh.types.BMFace]:
    """Create a solid oriented beveled box in UE cm converted into Blender meters."""
    sx, sy, sz = size_ue
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x *= sx * 0.01
        v.co.y *= sy * 0.01
        v.co.z *= sz * 0.01

    orig_faces = list({f for v in verts for f in v.link_faces})
    if bevel_cm > 0.05:
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel_cm * 0.01,
            offset_type="OFFSET",
            segments=1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        faces = list(set([f for f in orig_faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})
    else:
        faces = orig_faces

    pitch, yaw, roll = [math.radians(a) for a in rot_pyr_deg]
    rot_m = Euler((roll, pitch, -yaw), "XYZ").to_matrix().to_4x4()
    trans_m = Matrix.Translation(ue_to_bl(*center_ue))
    xf = trans_m @ rot_m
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
    bevel_cm: float = 0.3,
) -> list[bmesh.types.BMFace]:
    """Create an oriented rectangular bar/beam connecting p0_ue -> p1_ue."""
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
    if bevel_cm > 0.05:
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel_cm * 0.01,
            offset_type="OFFSET",
            segments=1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        faces = list(set([f for f in orig_faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})
    else:
        faces = orig_faces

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
    segs: int = 8,
    mat_idx: int = 0,
    smooth: bool = True,
) -> list[bmesh.types.BMFace]:
    """Create a solid closed tapered cylinder/pyramidion from p0_ue to p1_ue."""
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
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r0_cm * 0.01,
        radius2=r1_cm * 0.01,
        depth=length,
        matrix=Matrix.Translation(mid) @ rot_m,
    )
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return faces


def add_z_subdivided_box_ue(
    bm: bmesh.types.BMesh,
    center_ue: tuple[float, float, float],
    size_ue: tuple[float, float, float],
    z_segs: int = 8,
    mat_idx: int = 0,
) -> list[bmesh.types.BMFace]:
    """Create a solid closed vertical box subdivided into z_segs horizontal bands so vertex-color abyss fade is silky smooth!"""
    cx, cy, cz = center_ue
    sx, sy, sz = size_ue
    x0, x1 = cx - sx * 0.5, cx + sx * 0.5
    y0, y1 = cy - sy * 0.5, cy + sy * 0.5
    z0, z1 = cz - sz * 0.5, cz + sz * 0.5
    rings = []
    for k in range(z_segs + 1):
        zk = lerp(z0, z1, k / float(z_segs))
        ring = [
            bm.verts.new(ue_to_bl(x0, y0, zk)),
            bm.verts.new(ue_to_bl(x1, y0, zk)),
            bm.verts.new(ue_to_bl(x1, y1, zk)),
            bm.verts.new(ue_to_bl(x0, y1, zk)),
        ]
        rings.append(ring)
    faces = []
    for k in range(z_segs):
        r0, r1 = rings[k], rings[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    faces.append(bm.faces.new(tuple(reversed(rings[0]))))
    faces.append(bm.faces.new(tuple(rings[-1])))
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    return faces


def add_prism_xy_ue(
    bm: bmesh.types.BMesh,
    poly_xy_cm: list[tuple[float, float]],
    z_bot_cm: float,
    z_top_cm: float,
    mat_idx: int = 0,
    bevel_cm: float = 0.0,
    pitch_deg: float = 0.0,
    pivot_xy_cm: tuple[float, float] | None = None,
) -> list[bmesh.types.BMFace]:
    """Extrude an arbitrary 2D CCW polygon in UE XY into a solid stone slab/block with optional bevel & droop."""
    n = len(poly_xy_cm)
    if n < 3:
        return []
    # Compute signed area in UE XY to enforce CCW winding
    area2 = 0.0
    for i in range(n):
        x0, y0 = poly_xy_cm[i]
        x1, y1 = poly_xy_cm[(i + 1) % n]
        area2 += x0 * y1 - x1 * y0
    pts = list(poly_xy_cm) if area2 > 0 else list(reversed(poly_xy_cm))

    if pivot_xy_cm is None:
        px = sum(p[0] for p in pts) / n
        py = sum(p[1] for p in pts) / n
    else:
        px, py = pivot_xy_cm
    pz = 0.5 * (z_bot_cm + z_top_cm)

    pr = math.radians(pitch_deg)
    cp, sp = math.cos(pr), math.sin(pr)

    def xform(x: float, y: float, z: float) -> Vector:
        dx, dy, dz = x - px, y - py, z - pz
        rx = dx * cp + dz * sp
        rz = -dx * sp + dz * cp
        return ue_to_bl(px + rx, py + dy, pz + rz)

    bot_v = [bm.verts.new(xform(x, y, z_bot_cm)) for (x, y) in pts]
    top_v = [bm.verts.new(xform(x, y, z_top_cm)) for (x, y) in pts]

    faces = []
    # Note: ue_to_bl flips Y -> handedness flips! Let's let recalc_face_normals unify outward winding!
    faces.append(bm.faces.new(top_v))
    faces.append(bm.faces.new(list(reversed(bot_v))))
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((bot_v[i], bot_v[j], top_v[j], top_v[i])))

    if bevel_cm > 0.05:
        verts = list({v for f in faces for v in f.verts})
        edges = list({e for v in verts for e in v.link_edges})
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel_cm * 0.01,
            offset_type="OFFSET",
            segments=1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        faces = list(set([f for f in faces if f.is_valid] + list(bev.get("faces", []))))
        verts = list({v for f in faces for v in f.verts})
        faces = list({f for v in verts for f in v.link_faces})

    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    return faces


def add_forged_ring_ue(
    bm: bmesh.types.BMesh,
    center_ue: tuple[float, float, float],
    axis: str,
    radius_cm: float,
    bar_cm: float = 2.0,
    segs: int = 8,
    mat_idx: int = 2,
):
    """Add an octagonal forged-iron decorative Gothic frieze ring lying in plane perpendicular to axis ('X' or 'Y')."""
    cx, cy, cz = center_ue
    pts = []
    for i in range(segs):
        ang = (i / float(segs)) * math.tau
        ca, sa = math.cos(ang) * radius_cm, math.sin(ang) * radius_cm
        if axis == "Y":
            pts.append((cx + ca, cy, cz + sa))
        else:
            pts.append((cx, cy + ca, cz + sa))
    for i in range(segs):
        p0 = pts[i]
        p1 = pts[(i + 1) % segs]
        add_beam_ue(bm, p0, p1, bar_cm, bar_cm, mat_idx=mat_idx, bevel_cm=0.15)


def add_rosette_flange_ue(
    bm: bmesh.types.BMesh,
    pos_ue: tuple[float, float, float],
    face_axis: str,
    mat_idx: int,
    compact: bool = False,
):
    """Forged-iron wall-socket collar plate + 4 corner rivets bolted squarely onto a stone Newel Pillar face."""
    x, y, z = pos_ue
    pw = 10.6 if compact else 14.0
    ph = 10.0 if compact else 13.0
    sw = 6.8 if compact else 9.0
    sh = 6.4 if compact else 8.6
    ro = 3.6 if compact else 4.8
    rz_o = 3.3 if compact else 4.4
    if face_axis == "Y":
        add_box_ue(bm, (x, y, z), (pw, 3.6, ph), mat_idx=mat_idx, bevel_cm=0.35)
        add_box_ue(bm, (x, y, z), (sw, 6.2, sh), mat_idx=mat_idx, bevel_cm=0.3)
        for dx in (-ro, ro):
            for dz in (-rz_o, rz_o):
                add_box_ue(bm, (x + dx, y, z + dz), (1.7, 5.2, 1.7), mat_idx=mat_idx, bevel_cm=0.15)
    else:
        add_box_ue(bm, (x, y, z), (3.6, pw, ph), mat_idx=mat_idx, bevel_cm=0.35)
        add_box_ue(bm, (x, y, z), (6.2, sw, sh), mat_idx=mat_idx, bevel_cm=0.3)
        for dy in (-ro, ro):
            for dz in (-rz_o, rz_o):
                add_box_ue(bm, (x, y + dy, z + dz), (5.2, 1.7, 1.7), mat_idx=mat_idx, bevel_cm=0.15)


def add_stanchion_post_ue(
    bm: bmesh.types.BMesh,
    x_cm: float,
    y_cm: float,
    z_base_cm: float,
    z_top_cm: float,
    mat_idx: int,
    post_w: float = 9.4,
    with_finial: bool = True,
):
    """Heavy square forged-iron Gothic balustrade stanchion post with bolted stone base shoe, collars & finial."""
    # Bolted forged base plate seated dead-flush onto stone parapet cap
    add_box_ue(bm, (x_cm, y_cm, z_base_cm + 1.8), (post_w + 7.6, post_w + 7.6, 3.8), mat_idx=mat_idx, bevel_cm=0.4)
    for dx in (-0.5, 0.5):
        for dy in (-0.5, 0.5):
            add_box_ue(
                bm,
                (x_cm + dx * (post_w + 3.6), y_cm + dy * (post_w + 3.6), z_base_cm + 4.0),
                (2.0, 2.0, 1.8),
                mat_idx=mat_idx,
                bevel_cm=0.15,
            )
    # Tapered forged foot socket
    add_box_ue(bm, (x_cm, y_cm, z_base_cm + 5.8), (post_w + 3.4, post_w + 3.4, 5.0), mat_idx=mat_idx, bevel_cm=0.35)
    # Main post shaft (embeds 2 cm down into stone cap so zero floating gap ever!)
    shaft_h = (z_top_cm - z_base_cm) + 2.0
    add_box_ue(bm, (x_cm, y_cm, z_base_cm - 2.0 + shaft_h * 0.5), (post_w, post_w, shaft_h), mat_idx=mat_idx, bevel_cm=0.45)
    # Molded collar bands at all 4 horizontal rail intersection heights
    for rz in (RAIL_Z_BOT, RAIL_Z_MID, RAIL_Z_TOP - 15.0, RAIL_Z_TOP):
        if z_base_cm + 3.0 < rz < z_top_cm - 2.0:
            add_box_ue(bm, (x_cm, y_cm, rz), (post_w + 3.2, post_w + 3.2, 5.4), mat_idx=mat_idx, bevel_cm=0.3)
    # Top cornice collar + Gothic spear/pyramid finial
    add_box_ue(bm, (x_cm, y_cm, z_top_cm + 1.6), (post_w + 4.4, post_w + 4.4, 3.6), mat_idx=mat_idx, bevel_cm=0.35)
    if with_finial:
        add_cylinder_ue(bm, (x_cm, y_cm, z_top_cm + 3.2), (x_cm, y_cm, z_top_cm + 10.5), 5.6, 3.2, segs=4, mat_idx=mat_idx, smooth=False)
        add_cylinder_ue(bm, (x_cm, y_cm, z_top_cm + 10.0), (x_cm, y_cm, z_top_cm + 20.0), 4.6, 0.7, segs=4, mat_idx=mat_idx, smooth=False)


def add_rail_bay_along_y(
    bm: bmesh.types.BMesh,
    x_cm: float,
    y0_cm: float,
    y1_cm: float,
    mat_idx: int,
    include_frieze: bool = True,
):
    """Build one complete 3-rail + gothic picket + top-frieze forged iron balustrade bay running along Y."""
    span = abs(y1_cm - y0_cm)
    if span < 12.0:
        return
    ya, yb = min(y0_cm, y1_cm), max(y0_cm, y1_cm)
    # Sculpted top handrail (double profile: lower bar + wide beveled cap bar)
    add_beam_ue(bm, (x_cm, ya, RAIL_Z_TOP), (x_cm, yb, RAIL_Z_TOP), 6.2, 4.4, mat_idx=mat_idx, bevel_cm=0.45)
    add_beam_ue(bm, (x_cm, ya, RAIL_Z_TOP - 15.0), (x_cm, yb, RAIL_Z_TOP - 15.0), 3.6, 3.2, mat_idx=mat_idx, bevel_cm=0.25)
    # Mid & bottom horizontal rails
    add_beam_ue(bm, (x_cm, ya, RAIL_Z_MID), (x_cm, yb, RAIL_Z_MID), 4.2, 3.8, mat_idx=mat_idx, bevel_cm=0.3)
    add_beam_ue(bm, (x_cm, ya, RAIL_Z_BOT), (x_cm, yb, RAIL_Z_BOT), 4.8, 4.2, mat_idx=mat_idx, bevel_cm=0.3)

    # Vertical gothic pickets + decorative top-frieze rings seated cleanly inside bottom & top rails
    inner_a, inner_b = ya + 12.0, yb - 12.0
    if inner_b > inner_a + 8.0:
        n_pickets = max(1, int(round((inner_b - inner_a) / 24.0)))
        step = (inner_b - inner_a) / float(n_pickets)
        for i in range(n_pickets + 1):
            py = inner_a + i * step
            # Picket runs from stone coping (+30.5) solidly through bottom rail (+35) to top handrail (+105.5)
            add_box_ue(bm, (x_cm, py, 68.0), (2.8, 2.8, 75.5), mat_idx=mat_idx, bevel_cm=0.2)
            # Small central decorative forged knuckle at mid-rail
            add_box_ue(bm, (x_cm, py, RAIL_Z_MID), (4.6, 4.6, 5.0), mat_idx=mat_idx, bevel_cm=0.25)
            if include_frieze and i < n_pickets:
                ring_y = py + 0.5 * step
                add_forged_ring_ue(bm, (x_cm, ring_y, RAIL_Z_TOP - 7.5), axis="X", radius_cm=6.2, bar_cm=2.0, segs=8, mat_idx=mat_idx)
        # Support shoe feet under bottom rail resting squarely on stone coping cap every ~72 cm
        n_feet = max(1, int(round((inner_b - inner_a) / 72.0)))
        for fi in range(n_feet + 1):
            fy = lerp(inner_a, inner_b, fi / max(1, n_feet))
            add_box_ue(bm, (x_cm, fy, PARAPET_CAP_Z + 1.8), (6.4, 5.4, 4.8), mat_idx=mat_idx, bevel_cm=0.25)


def add_rail_bay_along_x(
    bm: bmesh.types.BMesh,
    y_cm: float,
    x0_cm: float,
    x1_cm: float,
    mat_idx: int,
    picket_pad_a: float = 12.0,
    picket_pad_b: float = 12.0,
    include_frieze: bool = True,
):
    """Build one complete 3-rail + gothic picket + top-frieze forged iron balustrade bay running along X."""
    xa, xb = min(x0_cm, x1_cm), max(x0_cm, x1_cm)
    if (xb - xa) < 12.0:
        return
    # Top handrail + frieze sub-bar + mid rail + bottom rail
    add_beam_ue(bm, (xa, y_cm, RAIL_Z_TOP), (xb, y_cm, RAIL_Z_TOP), 6.2, 4.4, mat_idx=mat_idx, bevel_cm=0.45)
    add_beam_ue(bm, (xa, y_cm, RAIL_Z_TOP - 15.0), (xb, y_cm, RAIL_Z_TOP - 15.0), 3.6, 3.2, mat_idx=mat_idx, bevel_cm=0.25)
    add_beam_ue(bm, (xa, y_cm, RAIL_Z_MID), (xb, y_cm, RAIL_Z_MID), 4.2, 3.8, mat_idx=mat_idx, bevel_cm=0.3)
    add_beam_ue(bm, (xa, y_cm, RAIL_Z_BOT), (xb, y_cm, RAIL_Z_BOT), 4.8, 4.2, mat_idx=mat_idx, bevel_cm=0.3)

    inner_a, inner_b = xa + picket_pad_a, xb - picket_pad_b
    if inner_b > inner_a + 8.0:
        n_pickets = max(1, int(round((inner_b - inner_a) / 23.0)))
        step = (inner_b - inner_a) / float(n_pickets)
        for i in range(n_pickets + 1):
            px = inner_a + i * step
            add_box_ue(bm, (px, y_cm, 68.0), (2.8, 2.8, 75.5), mat_idx=mat_idx, bevel_cm=0.2)
            add_box_ue(bm, (px, y_cm, RAIL_Z_MID), (4.6, 4.6, 5.0), mat_idx=mat_idx, bevel_cm=0.25)
            if include_frieze and i < n_pickets:
                ring_x = px + 0.5 * step
                add_forged_ring_ue(bm, (ring_x, y_cm, RAIL_Z_TOP - 7.5), axis="Y", radius_cm=6.2, bar_cm=2.0, segs=8, mat_idx=mat_idx)
        n_feet = max(1, int(round((inner_b - inner_a) / 68.0)))
        for fi in range(n_feet + 1):
            fx = lerp(inner_a, inner_b, fi / max(1, n_feet))
            add_box_ue(bm, (fx, y_cm, PARAPET_CAP_Z + 1.8), (5.4, 6.4, 4.8), mat_idx=mat_idx, bevel_cm=0.25)


def add_chain_ue(
    bm: bmesh.types.BMesh,
    top_ue: tuple[float, float, float],
    length_cm: float,
    sway_x: float,
    sway_y: float,
    link_len_cm: float = 26.0,
    mat_idx: int = 3,
):
    """Vertical plunging Gothic iron chain made of alternating interlocking rectangular links."""
    n_links = max(3, int(length_cm / (link_len_cm * 0.72)))
    for i in range(n_links):
        t = i / max(1, n_links - 1)
        z = top_ue[2] - i * link_len_cm * 0.72
        x = top_ue[0] + sway_x * (t ** 1.6)
        y = top_ue[1] + sway_y * (t ** 1.6)
        w = 12.2
        th = 3.2
        if i % 2 == 0:
            add_box_ue(bm, (x - w * 0.5, y, z), (th, th, link_len_cm), mat_idx=mat_idx)
            add_box_ue(bm, (x + w * 0.5, y, z), (th, th, link_len_cm), mat_idx=mat_idx)
            add_box_ue(bm, (x, y, z + link_len_cm * 0.5 - th * 0.5), (w + th, th, th), mat_idx=mat_idx)
            add_box_ue(bm, (x, y, z - link_len_cm * 0.5 + th * 0.5), (w + th, th, th), mat_idx=mat_idx)
        else:
            add_box_ue(bm, (x, y - w * 0.5, z), (th, th, link_len_cm), mat_idx=mat_idx)
            add_box_ue(bm, (x, y + w * 0.5, z), (th, th, link_len_cm), mat_idx=mat_idx)
            add_box_ue(bm, (x, y, z + link_len_cm * 0.5 - th * 0.5), (th, w + th, th), mat_idx=mat_idx)
            add_box_ue(bm, (x, y, z - link_len_cm * 0.5 + th * 0.5), (th, w + th, th), mat_idx=mat_idx)


def add_hanging_root_ue(
    bm: bmesh.types.BMesh,
    anchor_ue: tuple[float, float, float],
    dir_into_chasm_x: float,
    length_cm: float,
    seed_val: int,
    mat_idx: int = 3,
):
    """Organic gnarled dead hedge root arching over the stone chasm lip and plunging into the abyss."""
    rng = random.Random(seed_val)
    segs = 7
    pts = [anchor_ue]
    cur = list(anchor_ue)
    for i in range(1, segs + 1):
        t = i / float(segs)
        dx = dir_into_chasm_x * (24.0 if i == 1 else (18.0 if i == 2 else rng.uniform(-7.0, 9.0)))
        dy = rng.uniform(-16.0, 16.0) * (1.0 - 0.35 * t)
        dz = -(length_cm / float(segs)) * (0.45 if i == 1 else 1.09)
        cur = [cur[0] + dx, cur[1] + dy, cur[2] + dz]
        pts.append(tuple(cur))
    r_base = rng.uniform(5.8, 9.2)
    for i in range(segs):
        t0 = i / float(segs)
        t1 = (i + 1) / float(segs)
        r0 = lerp(r_base, 1.4, t0 ** 0.85)
        r1 = lerp(r_base, 1.0, t1 ** 0.85)
        add_cylinder_ue(bm, pts[i], pts[i + 1], r0, r1, segs=6, mat_idx=mat_idx, smooth=True)


# ---------------------------------------------------------------------------
# Gothic Arch Curve Helper (shared by BrokenBridge & BridgeRepairSpan!)
# ---------------------------------------------------------------------------
def arch_intrados_z(x_cm: float) -> float:
    """Segmental-Gothic bridge arch soffit height Z(x) in UE cm.
    At X = +-300 (abutment springing): Z = -228 cm.
    At X = +-168 (fracture / repair seam): Z = -92 cm.
    At X = 0 (crown keystone): Z = -46 cm.
    """
    t = clamp01(abs(x_cm) / 300.0)
    # Slight pointed Gothic arch profile (exponent 1.72 gives subtle Gothic crown lift!)
    return -46.0 - 182.0 * (t ** 1.72)


def add_arch_rib_segment(
    bm: bmesh.types.BMesh,
    y_cm: float,
    rib_w_cm: float,
    x_start: float,
    x_end: float,
    n_voussoirs: int,
    stone_mat: int,
    spandrel_mat: int,
    fill_spandrel: bool = True,
):
    """Build arched Gothic stone voussoir rib blocks + watertight spandrel fill up to deck soffit Z=-16."""
    for i in range(n_voussoirs):
        xa = lerp(x_start, x_end, i / float(n_voussoirs))
        xb = lerp(x_start, x_end, (i + 1) / float(n_voussoirs))
        xm = 0.5 * (xa + xb)
        za = arch_intrados_z(xa)
        zb = arch_intrados_z(xb)
        zm = 0.5 * (za + zb)

        # Tangent & radial depth of carved stone voussoir block (38 cm thick arch ring!)
        dx = xb - xa
        dz = zb - za
        seg_len = math.hypot(dx, dz) + 2.5  # +2.5 cm tight overlap inside mortar reveal
        pitch_deg = math.degrees(math.atan2(dz, dx))
        ring_h = 36.0
        # Slight alternating proud/recessed voussoir depth (3.5 cm) for unmistakable carved stonework!
        w_vous = rib_w_cm + (4.0 if (i % 2 == 0) else 0.0)
        # Center shifted upward along local normal
        nx = -dz / max(1e-4, math.hypot(dx, dz))
        nz = dx / max(1e-4, math.hypot(dx, dz))
        if nz < 0.0:
            nx, nz = -nx, -nz
        cx = xm + nx * (ring_h * 0.48)
        cz = zm + nz * (ring_h * 0.48)
        add_box_ue(
            bm,
            (cx, y_cm, cz),
            (seg_len, w_vous, ring_h),
            rot_pyr_deg=(-pitch_deg, 0.0, 0.0),
            mat_idx=stone_mat,
            bevel_cm=1.35,
        )

        # Vertical spandrel masonry wall recessed 6 cm behind outer voussoirs, tying arch cleanly to deck soffit!
        if fill_spandrel:
            sp_top = -12.0
            sp_bot = cz - 6.0
            if sp_top > sp_bot + 4.0:
                add_box_ue(
                    bm,
                    (xm, y_cm, 0.5 * (sp_top + sp_bot)),
                    (abs(xb - xa) + 2.0, rib_w_cm - 10.0, sp_top - sp_bot),
                    mat_idx=spandrel_mat,
                    bevel_cm=0.8,
                )


def add_stone_deck_slabs(
    bm: bmesh.types.BMesh,
    x_min: float,
    x_max: float,
    n_courses: int,
    stone_mat: int,
    rng: random.Random,
    seam_gap_cm: float = 1.6,
):
    """Build dressed beveled interlocking limestone bridge slabs (Z = -6.0 .. +4.0 cm) in running bond."""
    step_x = (x_max - x_min) / float(n_courses)
    # Walkable clear deck spans Y in [-186 .. +186] -> split into staggered 3-4 dressed limestone courses
    patterns = [
        [(-185.0, -76.0), (-74.2, 54.0), (55.8, 185.0)],
        [(-185.0, -42.0), (-40.2, 86.0), (87.8, 185.0)],
        [(-185.0, -102.0), (-100.2, 16.0), (17.8, 108.0), (109.8, 185.0)],
    ]
    for ci in range(n_courses):
        xa = x_min + ci * step_x + seam_gap_cm * 0.5
        xb = x_min + (ci + 1) * step_x - seam_gap_cm * 0.5
        cx = 0.5 * (xa + xb)
        sx = xb - xa
        pat = patterns[ci % len(patterns)]
        for ya, yb in pat:
            cy = 0.5 * (ya + yb)
            sy = yb - ya
            # Subtle hand-laid medieval elevation tolerance (+-0.22 cm, zero player snag!)
            dz = rng.uniform(-0.22, 0.22)
            # Slab top sits at DECK_Z_TOP (+4.0 cm); thickness 10.6 cm embeds down to Z=-6.6 into solid sub-deck
            add_box_ue(
                bm,
                (cx, cy, (DECK_Z_TOP - 5.3) + dz),
                (sx, sy, 10.6),
                rot_pyr_deg=(rng.uniform(-0.2, 0.2), rng.uniform(-0.25, 0.25), 0.0),
                mat_idx=stone_mat,
                bevel_cm=1.15,
            )


def add_stone_parapet_course(
    bm: bmesh.types.BMesh,
    y_cm: float,
    x_min: float,
    x_max: float,
    n_blocks: int,
    stone_mat: int,
    ashlar_mat: int,
    rng: random.Random,
    add_corbels: bool = True,
):
    """Build dressed Gothic stone parapet curb plinth (Z=-18..+30) + overhanging chamfered coping cap (Z=+26..+31) + outer corbels."""
    step_x = (x_max - x_min) / float(n_blocks)
    y_sign = 1.0 if y_cm > 0 else -1.0
    for bi in range(n_blocks):
        xa = x_min + bi * step_x + 0.8
        xb = x_min + (bi + 1) * step_x - 0.8
        cx = 0.5 * (xa + xb)
        sx = xb - xa
        # Lower parapet plinth masonry (Z = -18 .. +26.5)
        add_box_ue(
            bm,
            (cx, y_cm, 4.25),
            (sx, PARAPET_W, 44.5),
            mat_idx=ashlar_mat,
            bevel_cm=1.2,
        )
        # Molded overhanging dressed stone coping cap (Z = +25.5 .. +31.0, width 29 cm)
        add_box_ue(
            bm,
            (cx, y_cm, 28.25 + rng.uniform(-0.15, 0.15)),
            (sx + 0.4, PARAPET_W + 5.0, 5.5),
            mat_idx=stone_mat,
            bevel_cm=1.25,
        )
        # Outer gothic carved stone corbel bracket under coping lip facing the abyss!
        if add_corbels:
            add_box_ue(
                bm,
                (cx, y_cm + y_sign * 13.0, -8.0),
                (16.0, 14.0, 20.0),
                mat_idx=stone_mat,
                bevel_cm=1.2,
            )
            add_box_ue(
                bm,
                (cx, y_cm + y_sign * 11.0, -22.0),
                (12.0, 10.0, 14.0),
                mat_idx=stone_mat,
                bevel_cm=1.0,
            )


# ---------------------------------------------------------------------------
# UV Projection, 24-Ray Fibonacci BVH Cavity AO & V8 Shader Vertex Colors
# ---------------------------------------------------------------------------
def apply_slot_box_uvs(bm: bmesh.types.BMesh, mat_names: list[str], island_offsets: dict[int, tuple[float, float]]):
    """Per-material box UV projection tuned to HedgeMaze approved shader tile scales (+ per-stone UV offset)."""
    uv_lay = bm.loops.layers.uv.verify()
    scales_m = []
    for nm in mat_names:
        if "Iron" in nm:
            scales_m.append(0.72)     # 72 cm forged iron grain (M_HM_V8_ForgedGothicIron)
        elif "Root" in nm:
            scales_m.append(1.10)
        elif "CryptArchStone" in nm:
            scales_m.append(2.40)     # 2.40 m -> detUV*6.35 = exact 38 cm chiseled stone micro-grain!
        elif "WallAshlar" in nm or "AbyssWallFade" in nm:
            scales_m.append(2.20)
        else:
            scales_m.append(1.35)     # GateAshlar (M_HM_A22_Ashlar)

    for f in bm.faces:
        nm = mat_names[f.material_index] if f.material_index < len(mat_names) else ""
        sc = scales_m[f.material_index] if f.material_index < len(scales_m) else 1.35
        inv = 1.0 / max(0.1, sc)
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


def bake_v8_vertex_colors_and_bvh_ao(
    bm: bmesh.types.BMesh,
    mat_names: list[str],
    island_hashes: dict[int, float],
    ray_dist_m: float = 0.56,
    samples: int = 24,
):
    """Paint exact per-shader VertexColor channels + 24-ray Fibonacci BVH cavity AO:
      - CryptArchStone (M_HM_HP_CryptArchStone):
          VC.r = 24-ray BVH contact AO (0.36..1.0)
          VC.g = Per-island deterministic quarry hash (0.05..0.95 -> selects Weathered/Cracked/DampEroded + stone tone!)
          VC.b = 0.50 dressed stone face / 0.90 45-deg beveled chamfer catchlight / 0.08 recessed sub-deck mortar bed
      - ForgedGothicIron / RustedWroughtIron (M_HM_V8_ForgedGothicIron):
          VC.r = 0.24, VC.g = edge rub sheen, VC.b = 24-ray BVH cavity AO (drives crevice rust!), VC.a = 0.0
      - GateAshlar / WallAshlar / NordicRoot:
          VC = (0.24, 0.50, AO, 0.0)
    """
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

    void_slots  = {i for i, nm in enumerate(mat_names) if "AbyssVoid" in nm}
    fade_slots  = {i for i, nm in enumerate(mat_names) if "AbyssWallFade" in nm}
    iron_slots  = {i for i, nm in enumerate(mat_names) if "Iron" in nm}
    crypt_slots = {i for i, nm in enumerate(mat_names) if "CryptArchStone" in nm}

    vert_ao = {}
    for v in bm.verts:
        if all(f.material_index in void_slots for f in v.link_faces):
            vert_ao[v.index] = 0.20
            continue
        n = v.normal
        if n.length < 1e-5:
            vert_ao[v.index] = 0.88
            continue
        n = n.normalized()
        ref = Vector((1.0, 0.0, 0.0)) if abs(n.x) < 0.85 else Vector((0.0, 1.0, 0.0))
        t1 = (ref - n * ref.dot(n)).normalized()
        t2 = n.cross(t1).normalized()
        origin = v.co + n * 0.0045
        occ = 0.0
        for hx, hy, hz in hemi:
            d = (t1 * hx + t2 * hy + n * hz).normalized()
            hit_loc, _, _, hit_dist = bvh.ray_cast(origin, d, ray_dist_m)
            if hit_loc is not None:
                occ += 1.0 - (hit_dist / ray_dist_m) * 0.55
        vert_ao[v.index] = max(0.24, min(1.0, 1.0 - (occ / samples) * 0.84))

    for f in bm.faces:
        mi = f.material_index
        if mi in void_slots:
            for lp in f.loops:
                lp[vc_lay] = (0.0, 0.0, 0.0, 0.0)
            continue

        area_m2 = f.calc_area()
        is_iron = mi in iron_slots
        is_crypt = mi in crypt_slots
        is_fade = mi in fade_slots
        is_chamfer = area_m2 < 0.022
        h_blk = island_hashes.get(f.index, 0.42)

        for lp in f.loops:
            p = lp.vert.co
            ao = vert_ao.get(lp.vert.index, 0.88)
            n_val = fbm2(p.x * 1.15 + p.z * 0.45, p.y * 1.15 - p.z * 0.35, octaves=3, seed=41)

            if is_fade:
                # Elevation-independent seamless abyss depth fade baked into VC.r!
                # Z >= -14 cm -> 1.0 (full gothic ashlar at chasm lip); Z <= -215 cm -> 0.0 (absolute pitch-black void!)
                z_cm = p.z * 100.0
                wave = (fbm2(p.x * 0.48, p.y * 0.48, octaves=2, seed=77) - 0.5) * 34.0
                fade = smoothstep(-215.0, -14.0, z_cm + wave) ** 1.85
                lp[vc_lay] = (clamp01(fade), 0.50, clamp01(ao), 1.0)
            elif is_iron:
                top_rub = smoothstep(0.88, 1.12, p.z) * 0.24
                g_val = clamp01((0.76 if is_chamfer else 0.48) + top_rub + (n_val - 0.5) * 0.14)
                lp[vc_lay] = (0.24, g_val, ao, 0.0)
            elif is_crypt:
                # M_HM_HP_CryptArchStone contract: VC.r = BVH AO, VC.g = per-block quarry selector, VC.b = bevel/dressed/mortar
                edge_code = 0.88 if is_chamfer else 0.50
                lp[vc_lay] = (clamp01(ao), clamp01(h_blk), edge_code, 1.0)
            else:
                lp[vc_lay] = (0.24, 0.50, ao, 0.0)


def signed_volume_faces(faces) -> float:
    vol = 0.0
    for f in faces:
        if len(f.verts) >= 3:
            v0 = f.verts[0].co
            for i in range(1, len(f.verts) - 1):
                vol += v0.dot(f.verts[i].co.cross(f.verts[i + 1].co)) / 6.0
    return vol


def enforce_outward_winding_and_hash_islands(
    bm: bmesh.types.BMesh,
) -> tuple[dict[int, float], dict[int, tuple[float, float]]]:
    """Guarantee every closed solid island has strictly positive signed volume AND return deterministic per-island hashes."""
    bm.faces.index_update()
    seen = set()
    island_hashes: dict[int, float] = {}
    island_offsets: dict[int, tuple[float, float]] = {}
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
        # Deterministic quarry variant & UV offset based on island centroid (identical across mirrored / repeated runs!)
        cx = sum(fc.calc_center_median().x for fc in isl) / max(1, len(isl))
        cy = sum(fc.calc_center_median().y for fc in isl) / max(1, len(isl))
        cz = sum(fc.calc_center_median().z for fc in isl) / max(1, len(isl))
        h = hash2(int(round(cx * 37.0 + cz * 19.0)), int(round(cy * 41.0 + isl_idx)), seed=907)
        ou = hash2(int(round(cx * 53.0)), int(round(cy * 29.0 + cz * 17.0)), seed=313)
        ov = hash2(int(round(cy * 61.0)), int(round(cx * 23.0 - cz * 31.0)), seed=619)
        for fc in isl:
            island_hashes[fc.index] = 0.08 + 0.86 * h
            island_offsets[fc.index] = (ou, ov)
        isl_idx += 1
    return island_hashes, island_offsets


def export_bmesh_to_fbx(
    bm: bmesh.types.BMesh,
    name: str,
    mat_names: list[str],
    fbx_path: Path,
    keep_vertex_colors: bool = False,
) -> tuple[bpy.types.Object, dict]:
    if not keep_vertex_colors:
        island_hashes, island_offsets = enforce_outward_winding_and_hash_islands(bm)
        bm.normal_update()
        apply_slot_box_uvs(bm, mat_names, island_offsets)
        bake_v8_vertex_colors_and_bvh_ao(bm, mat_names, island_hashes)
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
        mat = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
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
        colors_type="LINEAR" if keep_vertex_colors else "SRGB",
    )

    me.calc_loop_triangles()
    xs = [v.co.x * 100.0 for v in me.vertices]
    ys = [-v.co.y * 100.0 for v in me.vertices]
    zs = [v.co.z * 100.0 for v in me.vertices]
    info = {
        "name": name,
        "fbx": str(fbx_path),
        "tris": len(me.loop_triangles),
        "verts": len(me.vertices),
        "slots": mat_names,
        "min_cm": [round(min(xs), 1), round(min(ys), 1), round(min(zs), 1)],
        "max_cm": [round(max(xs), 1), round(max(ys), 1), round(max(zs), 1)],
    }
    print(f"[BLENDER_V2] {name}: tris={info['tris']} verts={info['verts']} bounds={info['min_cm']}..{info['max_cm']}", flush=True)
    return obj, info


# ---------------------------------------------------------------------------
# Mesh 1 & 2: Watertight Pitch-Black Abyss Shaft + CAD-Locked Flank Guardrail
# ---------------------------------------------------------------------------
def build_abyss_shaft(
    variant_tag: str,
    y_min_cm: float,
    y_max_cm: float,
    has_north_buttress: bool,
) -> tuple[bpy.types.Object, dict]:
    """Chasm retaining masonry + matched-height Gothic coping + CAD-locked flank iron fence + 24m pitch-black void."""
    # Slots:
    #   0 = WallAshlar        (M_HM_HP_WallAshlar)
    #   1 = GothicStoneV32    (M_HM_V8_GothicStoneV32)
    #   2 = ForgedGothicIron  (M_HM_V8_ForgedGothicIron)
    #   3 = NordicRoot        (M_HM_NordicRoot)
    #   4 = AbyssVoid         (M_HM_CB_AbyssVoid - Unlit pure black)
    #   5 = RustedWroughtIron (M_HM_RustedWroughtIron - deep abyss chains)
    bm = bmesh.new()
    rng = random.Random(5402 if variant_tag == "5x4" else 6402)

    y_span = y_max_cm - y_min_cm
    y_mid = 0.5 * (y_min_cm + y_max_cm)

    for side in (-1.0, 1.0):
        # 1) Continuous sub-lip stone apron sealing the flagstone floor cutout cleanly (Z = -18 .. +0.2)
        cx_apron = side * (CHASM_X + 24.0)
        add_box_ue(bm, (cx_apron, y_mid, -9.0), (54.0, y_span + 16.0, 18.4), mat_idx=1, bevel_cm=0.9)

        # 2) Raised Gothic Stone Flank Coping Curb aligned to NEWEL_X (= +-322) & matching bridge parapet height (Z_top=+31)!
        #    Embeds 5 cm directly into the Bridge Newel Pillar footing at Y = +-226 -> ZERO seam gap!
        flank_x = side * NEWEL_X
        for seg_y0, seg_y1, newel_at_max in ((y_min_cm, -225.0, True), (225.0, y_max_cm, False)):
            seg_len = seg_y1 - seg_y0
            if seg_len < 30.0:
                continue
            n_blocks = max(2, int(round(seg_len / 102.0)))
            step = seg_len / float(n_blocks)
            for bi in range(n_blocks):
                by = seg_y0 + (bi + 0.5) * step
                # Plinth body (Z = -14 .. +26.5, width 44 cm)
                add_box_ue(
                    bm,
                    (flank_x, by, 6.25),
                    (44.0, step - 1.6, 40.5),
                    mat_idx=1,
                    bevel_cm=1.3,
                )
                # Overhanging molded stone coping cap (Z = +25.5 .. +31.0, width 50 cm)
                add_box_ue(
                    bm,
                    (flank_x, by, 28.25 + rng.uniform(-0.15, 0.15)),
                    (50.0, step - 1.4, 5.5),
                    mat_idx=1,
                    bevel_cm=1.25,
                )

            # Outer end-pier plinth block anchoring the far hedge-wall end of the flank balustrade
            far_y = seg_y0 + 18.0 if newel_at_max else seg_y1 - 18.0
            add_box_ue(bm, (flank_x, far_y, 20.0), (48.0, 34.0, 44.0), mat_idx=1, bevel_cm=1.4)

            # 3) CAD-LOCKED Forged Gothic Iron Flank Guardrail at EXACT X = +-322 (dead-center on Bridge Newel N/S face!)
            #    Sockets 5 cm INSIDE the Newel Pillar shaft (Y = +-222) through 3 bolted rosette flange plates at Y = +-227.5!
            if newel_at_max:
                # South flank: runs from far_y (near y_min) up to Newel South face (-227) -> socketed to -222!
                y_flange = -(NEWEL_Y + NEWEL_SHAFT_HALF + 0.5)  # -227.5
                y_socket = -(NEWEL_Y + NEWEL_SHAFT_HALF - 5.0)  # -222.0
                for rz, comp in ((RAIL_Z_BOT, False), (RAIL_Z_MID, False), (RAIL_Z_TOP - 15.0, True), (RAIL_Z_TOP, False)):
                    add_rosette_flange_ue(bm, (flank_x, y_flange, rz), face_axis="Y", mat_idx=2, compact=comp)
                # End stanchion post near South hedge wall
                add_stanchion_post_ue(bm, flank_x, far_y, PARAPET_CAP_Z, 114.0, mat_idx=2, post_w=9.4, with_finial=True)
                # Subdivide long flank into architectural bays (~190 cm max per bay) with intermediate stanchion posts
                rail_span = y_flange - far_y
                n_bays = max(1, int(round(rail_span / 195.0)))
                bay_ys = [lerp(far_y, y_flange, k / float(n_bays)) for k in range(n_bays + 1)]
                for k in range(1, n_bays):
                    add_stanchion_post_ue(bm, flank_x, bay_ys[k], PARAPET_CAP_Z, 114.0, mat_idx=2, post_w=9.0, with_finial=True)
                # Build bays (last bay extends into y_socket inside Newel masonry!)
                for k in range(n_bays):
                    yb0 = bay_ys[k]
                    yb1 = y_socket if (k == n_bays - 1) else bay_ys[k + 1]
                    add_rail_bay_along_y(bm, flank_x, yb0, yb1, mat_idx=2, include_frieze=True)
            else:
                # North flank: runs from Newel North face (+227, socketed to +222) up to far_y (near y_max)
                y_flange = (NEWEL_Y + NEWEL_SHAFT_HALF + 0.5)   # +227.5
                y_socket = (NEWEL_Y + NEWEL_SHAFT_HALF - 5.0)   # +222.0
                for rz, comp in ((RAIL_Z_BOT, False), (RAIL_Z_MID, False), (RAIL_Z_TOP - 15.0, True), (RAIL_Z_TOP, False)):
                    add_rosette_flange_ue(bm, (flank_x, y_flange, rz), face_axis="Y", mat_idx=2, compact=comp)
                add_stanchion_post_ue(bm, flank_x, far_y, PARAPET_CAP_Z, 114.0, mat_idx=2, post_w=9.4, with_finial=True)
                rail_span = far_y - y_flange
                n_bays = max(1, int(round(rail_span / 195.0)))
                bay_ys = [lerp(y_flange, far_y, k / float(n_bays)) for k in range(n_bays + 1)]
                for k in range(1, n_bays):
                    add_stanchion_post_ue(bm, flank_x, bay_ys[k], PARAPET_CAP_Z, 114.0, mat_idx=2, post_w=9.0, with_finial=True)
                for k in range(n_bays):
                    yb0 = y_socket if (k == 0) else bay_ys[k]
                    yb1 = bay_ys[k + 1]
                    add_rail_bay_along_y(bm, flank_x, yb0, yb1, mat_idx=2, include_frieze=True)

        # 4) Upper gothic ashlar retaining wall subdivided along Z (Z = -14 .. -265 cm) with seamless AbyssWallFade -> pure black!
        wall_x = side * (CHASM_X + 34.0)
        add_z_subdivided_box_ue(bm, (wall_x, y_mid, -139.5), (68.0, y_span + 40.0, 251.0), z_segs=10, mat_idx=0)
        # Single subtle Gothic stone drip-molding right beneath the coping lip (Z = -18 .. -30 cm)
        add_box_ue(bm, (side * (CHASM_X + 8.0), y_mid, -23.0), (24.0, y_span + 16.0, 12.0), mat_idx=1, bevel_cm=1.0)

        # 5) Deep Unlit pitch-black abyss shaft wall (Z = -255 .. -2420 cm, seamlessly merges with AbyssWallFade!)
        add_box_ue(bm, (side * (CHASM_X + 26.0), y_mid, -1337.5), (68.0, y_span + 90.0, 2165.0), mat_idx=4)

        # 6) Hanging dead hedge roots curling over the stone chasm rim into the pitch-black abyss
        root_ys = [y for y in (-540.0, -390.0, -265.0, 265.0, 410.0, 555.0) if y_min_cm + 40.0 < y < y_max_cm - 40.0]
        for ri, ry in enumerate(root_ys):
            add_hanging_root_ue(
                bm,
                (side * (CHASM_X + 12.0), ry, -12.0),
                dir_into_chasm_x=-side,
                length_cm=rng.uniform(210.0, 420.0),
                seed_val=int(7000 + ri * 31 + (100 if side > 0 else 0)),
                mat_idx=3,
            )

        # 7) Plunging heavy rusted iron abyss chains anchored neatly under the chasm rim molding (Z = -34)
        chain_ys = [y for y in (-460.0, -260.0, 260.0, 460.0) if y_min_cm + 55.0 < y < y_max_cm - 55.0]
        for cy in chain_ys:
            add_box_ue(bm, (side * (CHASM_X - 2.0), cy, -36.0), (12.0, 20.0, 20.0), mat_idx=5, bevel_cm=0.4)
            add_chain_ue(
                bm,
                (side * (CHASM_X - 9.0), cy, -48.0),
                length_cm=rng.uniform(1150.0, 1550.0),
                sway_x=-side * rng.uniform(14.0, 32.0),
                sway_y=rng.uniform(-18.0, 18.0),
                mat_idx=5,
            )

    # 8) South & North vertical end-walls closing the chasm cleanly beneath perimeter hedge walls (seamless AbyssWallFade!)
    for end_y, end_sign in ((y_min_cm, -1.0), (y_max_cm, 1.0)):
        add_z_subdivided_box_ue(bm, (0.0, end_y + end_sign * 42.0, -129.5), (CHASM_X * 2.0 + 130.0, 84.0, 271.0), z_segs=10, mat_idx=0)
        add_box_ue(bm, (0.0, end_y + end_sign * 14.0, 4.0), (CHASM_X * 2.0 + 40.0, 34.0, 14.0), mat_idx=1, bevel_cm=1.2)
        add_box_ue(bm, (0.0, end_y + end_sign * 34.0, -1337.5), (CHASM_X * 2.0 + 140.0, 76.0, 2165.0), mat_idx=4)
        if has_north_buttress and end_sign > 0:
            for px in (-210.0, 0.0, 210.0):
                add_z_subdivided_box_ue(bm, (px, end_y - 10.0, -132.5), (62.0, 36.0, 265.0), z_segs=10, mat_idx=0)

    # 9) Watertight pitch-black abyss bottom cap at Z = -2400 cm
    add_box_ue(bm, (0.0, y_mid, -2410.0), (CHASM_X * 2.0 + 180.0, y_span + 180.0, 40.0), mat_idx=4)

    mats = ["AbyssWallFade", "CryptArchStone", "ForgedGothicIron", "NordicRoot", "AbyssVoid", "RustedWroughtIron"]
    fbx = OUT_DIR / f"SM_HM_CB_AbyssShaft_{variant_tag}.fbx"
    return export_bmesh_to_fbx(bm, f"SM_HM_CB_AbyssShaft_{variant_tag}", mats, fbx)


# ---------------------------------------------------------------------------
# Mesh 3: Gothic Broken Stone-Slab Bridge (石板桥, 100% Stone + Forged Iron!)
# ---------------------------------------------------------------------------
def build_broken_bridge() -> tuple[bpy.types.Object, dict]:
    """Gothic arched stone-slab bridge severed at the center, with fractured limestone overhangs & CAD-locked balustrades."""
    # Slots:
    #   0 = GothicStoneV32    (M_HM_V8_GothicStoneV32 - slabs, parapets, voussoirs, newels, corbels)
    #   1 = GateAshlar        (M_HM_A22_Ashlar - abutment piers, spandrel walls, sub-deck masonry)
    #   2 = ForgedGothicIron  (M_HM_V8_ForgedGothicIron - balustrades, stanchions, flanges, bands)
    #   3 = RustedWroughtIron (M_HM_RustedWroughtIron - plunging abyss chains & exposed tie-rods)
    bm = bmesh.new()
    rng = random.Random(202618)

    for side in (-1.0, 1.0):
        # 1) Recessed Gothic Stone Abutment Pier flush with chasm wall (inner face X = +-296, ZERO jutting shallow shelf!)
        #    Subdivided along Z with AbyssWallFade (Z=-14..-265) seamlessly dissolving into pure pitch-black AbyssVoid (Z=-255..-1320)!
        ax = side * NEWEL_X
        pier_cx = side * 344.0  # width 96 -> inner face at +-296 (flush with chasm lip!)
        add_z_subdivided_box_ue(bm, (pier_cx, 0.0, -139.5), (96.0, 444.0, 251.0), z_segs=10, mat_idx=4)
        add_box_ue(bm, (pier_cx, 0.0, -787.5), (104.0, 452.0, 1065.0), mat_idx=5)
        # Sculpted Gothic cutwater pier buttresses on outer North/South flanks (Z=-18..-265 AbyssWallFade + dressed stone cap!)
        for cy_sign in (-1.0, 1.0):
            add_box_ue(bm, (ax - side * 12.0, cy_sign * 228.0, -14.0), (48.0, 36.0, 16.0), mat_idx=0, bevel_cm=1.4)
            add_z_subdivided_box_ue(bm, (ax - side * 12.0, cy_sign * 228.0, -142.5), (44.0, 32.0, 245.0), z_segs=10, mat_idx=4)

        # 2) Flush Carved Stone Approach Threshold Ramp (X = +-326 .. +-370, transitions Z=0.0 -> Z=+4.0 smoothly!)
        #    3 massive dressed threshold limestone slabs flush with courtyard floor (0.0 cm) and bridge deck (+4.0 cm)!
        for ti, (ya, yb) in enumerate(((-185.0, -64.0), (-62.4, 62.4), (64.0, 185.0))):
            add_box_ue(
                bm,
                (side * 348.0, 0.5 * (ya + yb), -3.8),
                (48.0, yb - ya, 12.0),
                rot_pyr_deg=(-4.6 if side < 0 else 4.6, 0.0, 0.0),
                mat_idx=0,
                bevel_cm=1.1,
            )

        # 3) Twin Monumental Outer Gothic Stone Arch Ribs (Y = -178 & +178, 52 cm wide proud carved voussoirs!)
        #    Clean open center void beneath the fractured bridge slabs -> ZERO boxy center pillar staring across the gap!
        x_arch_a = -300.0 if side < 0 else 156.0
        x_arch_b = -156.0 if side < 0 else 300.0
        for ry, rw in ((-178.0, 52.0), (178.0, 52.0)):
            add_arch_rib_segment(
                bm, ry, rw, x_arch_a, x_arch_b, n_voussoirs=6,
                stone_mat=0, spandrel_mat=1, fill_spandrel=True,
            )
        # Recessed deeply shadowed stone underside apron between the 2 outer arch haunches (set back at X=+-296..+-176!)
        add_box_ue(bm, (side * 238.0, 0.0, -24.0), (124.0, 310.0, 18.0), mat_idx=4, bevel_cm=0.8)

        # 4) Solid Watertight Stone Sub-Deck Slab on intact approaches (X in [-326..-168] & [+168..+326])
        add_box_ue(bm, (side * 247.0, 0.0, -11.5), (160.0, 396.0, 11.5), mat_idx=1, bevel_cm=0.8)

        # 5) Intact Dressed Beveled Limestone Bridge Deck Slabs (Z_top = +4.0 cm, 4 transverse courses per side)
        if side < 0:
            add_stone_deck_slabs(bm, -326.0, -SLAB_BREAK_X, n_courses=4, stone_mat=0, rng=rng)
        else:
            add_stone_deck_slabs(bm, SLAB_BREAK_X, 326.0, n_courses=4, stone_mat=0, rng=rng)

        # 6) Fractured Jagged Stone Slab Overhangs protruding inward from X=+-168 into the abyss (X -> +-126)!
        #    CRITICAL: Top Z slopes gently DOWN from +3.0 to -2.5 cm so when BridgeRepairSpan (Z_top=+4.0) toggles ON,
        #    zero jagged broken stone ever pokes up through the repaired road surface!
        dir_in = -side  # +1 on West, -1 on East
        if side < 0:
            fracture_polys = [
                # South broken slab tongue
                ([(-170.0, -184.0), (-132.0, -182.0), (-124.0, -142.0), (-148.0, -96.0), (-170.0, -82.0)], 3.8),
                # Center recessed shattered slab edge
                ([(-170.0, -78.0), (-148.0, -68.0), (-158.0, -14.0), (-142.0, 38.0), (-170.0, 52.0)], 2.2),
                # North jagged broken slab tongue
                ([(-170.0, 58.0), (-136.0, 68.0), (-126.0, 118.0), (-144.0, 174.0), (-170.0, 184.0)], 4.5),
            ]
        else:
            fracture_polys = [
                # South jagged broken slab tongue
                ([(170.0, -184.0), (144.0, -172.0), (128.0, -124.0), (138.0, -72.0), (170.0, -62.0)], -4.2),
                # Center recessed shattered edge
                ([(170.0, -56.0), (144.0, -40.0), (156.0, 18.0), (146.0, 66.0), (170.0, 76.0)], -2.4),
                # North broken slab tongue
                ([(170.0, 82.0), (146.0, 96.0), (125.0, 144.0), (134.0, 182.0), (170.0, 184.0)], -3.6),
            ]
        for poly, droop_p in fracture_polys:
            add_prism_xy_ue(
                bm, poly, z_bot_cm=-11.5, z_top_cm=2.6, mat_idx=0, bevel_cm=1.0,
                pitch_deg=droop_p, pivot_xy_cm=(side * 168.0, 0.0),
            )

        # Exposed sheared voussoir ends on the 2 outer Gothic arch ribs ONLY (clean open black abyss at center Y=0!)
        for ry, ext in ((-178.0, 18.0), (178.0, 16.0)):
            tip_x = side * (156.0 - ext * 0.45)
            z_arch = arch_intrados_z(side * 156.0) + 16.0
            add_box_ue(
                bm,
                (tip_x, ry, z_arch - 3.0),
                (ext + 10.0, 44.0, 28.0),
                rot_pyr_deg=(side * 22.0, rng.uniform(-2.5, 2.5), 0.0),
                mat_idx=0,
                bevel_cm=1.4,
            )

        # 7) Twin Carved Gothic Stone Newel Pillars at EXACT X = +-322, Y = +-204
        for ny in (-NEWEL_Y, NEWEL_Y):
            # Stepped footing plinth (54x54 cm, Z = -24 .. +28) — merges seamlessly with Flank Coping & Bridge Parapet!
            add_box_ue(bm, (ax, ny, 2.0), (NEWEL_FOOT_HALF * 2.0, NEWEL_FOOT_HALF * 2.0, 52.0), mat_idx=0, bevel_cm=1.6)
            # Molded transition neck (50x50 cm, Z = +26 .. +34)
            add_box_ue(bm, (ax, ny, 30.0), (50.0, 50.0, 8.0), mat_idx=0, bevel_cm=1.2)
            # Main dressed shaft (46x46 cm, Z = +32 .. +128)
            add_box_ue(bm, (ax, ny, 80.0), (NEWEL_SHAFT_HALF * 2.0, NEWEL_SHAFT_HALF * 2.0, 96.0), mat_idx=0, bevel_cm=1.5)
            # Sculpted Gothic vertical corner pilasters projecting 2.6 cm cleanly proud of shaft (0 grazing seams!)
            for cdx in (-20.6, 20.6):
                for cdy in (-20.6, 20.6):
                    add_box_ue(bm, (ax + cdx, ny + cdy, 80.0), (10.0, 10.0, 92.0), mat_idx=0, bevel_cm=0.95)
            # Forged-iron structural neck band cleanly beneath cornice cap at Z = +120 (zero overlap with 4 rail flanges!)
            add_box_ue(bm, (ax, ny, 120.0), (54.0, 54.0, 6.8), mat_idx=2, bevel_cm=0.45)
            # Solid 4-tier stepped Gothic capstone finial (cleanly beveled flat-shaded stone, zero dark hollow top!)
            add_box_ue(bm, (ax, ny, 130.0), (54.0, 54.0, 8.0), mat_idx=0, bevel_cm=1.3)
            add_box_ue(bm, (ax, ny, 138.0), (60.0, 60.0, 10.0), mat_idx=0, bevel_cm=1.6)
            add_box_ue(bm, (ax, ny, 146.5), (42.0, 42.0, 7.5), mat_idx=0, bevel_cm=1.3)
            add_box_ue(bm, (ax, ny, 153.5), (26.0, 26.0, 7.0), mat_idx=0, bevel_cm=1.2)
            add_box_ue(bm, (ax, ny, 160.0), (14.0, 14.0, 7.0), mat_idx=0, bevel_cm=1.6)

        # 8) Carved Stone Parapet Curb Plinths + CAD-LOCKED Forged-Iron Balustrades (Y = +-198.0)
        for sy in (-PARAPET_Y, PARAPET_Y):
            if side < 0:
                add_stone_parapet_course(bm, sy, -308.0, -PARAPET_SEAM_X, n_blocks=2, stone_mat=0, ashlar_mat=1, rng=rng, add_corbels=True)
            else:
                add_stone_parapet_course(bm, sy, PARAPET_SEAM_X, 308.0, n_blocks=2, stone_mat=0, ashlar_mat=1, rng=rng, add_corbels=True)

            # Newel inner-face socket flange plates at X = +-298.5 for ALL 4 horizontal rails!
            x_flange = side * (NEWEL_X - NEWEL_SHAFT_HALF - 0.5)   # +-298.5
            x_socket = side * (NEWEL_X - NEWEL_SHAFT_HALF + 6.0)   # +-305.0 (6 cm inside Newel stone!)
            for rz, comp in ((RAIL_Z_BOT, False), (RAIL_Z_MID, False), (RAIL_Z_TOP - 15.0, True), (RAIL_Z_TOP, False)):
                add_rosette_flange_ue(bm, (x_flange, sy, rz), face_axis="X", mat_idx=2, compact=comp)

            # Heavy Break-Edge Forged Stanchion Post at EXACT X = +-184.0, Y = +-198.0!
            add_stanchion_post_ue(bm, side * POST_BREAK_X, sy, PARAPET_CAP_Z, 114.0, mat_idx=2, post_w=9.8, with_finial=True)

            # Main intact iron balustrade bay from Newel socket (X=+-305) -> Break Post (X=+-184)
            add_rail_bay_along_x(
                bm, sy, x_socket, side * POST_BREAK_X, mat_idx=2,
                picket_pad_a=15.0 if side < 0 else 12.0,
                picket_pad_b=12.0 if side < 0 else 15.0,
                include_frieze=True,
            )

            # Clean 10 cm straight snapped iron rail stubs protruding inward (ALL 4 rails, EXACT 0 deg yaw/pitch!)
            # Enveloped cleanly by BridgeRepairSpan's forged splice collar sleeves when repaired!
            x_post = side * POST_BREAK_X
            x_stub = side * STUB_END_X
            add_beam_ue(bm, (x_post, sy, RAIL_Z_TOP), (x_stub, sy, RAIL_Z_TOP), 6.0, 4.2, mat_idx=2, bevel_cm=0.3)
            add_beam_ue(bm, (x_post, sy, RAIL_Z_TOP - 15.0), (x_stub, sy, RAIL_Z_TOP - 15.0), 3.4, 3.0, mat_idx=2, bevel_cm=0.2)
            add_beam_ue(bm, (x_post, sy, RAIL_Z_MID), (x_stub, sy, RAIL_Z_MID), 4.0, 3.6, mat_idx=2, bevel_cm=0.25)
            add_beam_ue(bm, (x_post, sy, RAIL_Z_BOT), (x_stub, sy, RAIL_Z_BOT), 4.6, 4.0, mat_idx=2, bevel_cm=0.25)

            # Plunging rusted abyss chain anchored to OUTER stone spandrel eye-plate (Y = +-214, Z = -8)
            # -> NEVER clips through balustrade or walkable bridge deck!
            y_outer = sy + (16.0 if sy > 0 else -16.0)
            add_box_ue(bm, (side * 184.0, y_outer - (3.0 if sy > 0 else -3.0), -8.0), (18.0, 8.0, 18.0), mat_idx=3, bevel_cm=0.35)
            add_chain_ue(
                bm,
                (side * 184.0, y_outer + (4.0 if sy > 0 else -4.0), -18.0),
                length_cm=rng.uniform(440.0, 580.0),
                sway_x=-side * 24.0,
                sway_y=(10.0 if sy > 0 else -10.0),
                link_len_cm=22.0,
                mat_idx=3,
            )

    mats = ["CryptArchStone", "GateAshlar", "ForgedGothicIron", "RustedWroughtIron", "AbyssWallFade", "AbyssVoid"]
    fbx = OUT_DIR / "SM_HM_CB_BrokenBridge.fbx"
    return export_bmesh_to_fbx(bm, "SM_HM_CB_BrokenBridge", mats, fbx)


# ---------------------------------------------------------------------------
# Mesh 4: Restored Central Stone-Slab Bridge Span (Non-Nanite 3-LOD, BlockAll on Repair!)
# ---------------------------------------------------------------------------
def build_bridge_repair_span() -> tuple[bpy.types.Object, dict]:
    """Completes the twin outer Gothic keystone stone arches, flush stone deck slabs, stone parapets & spliced iron balustrades."""
    # Slots:
    #   0 = CryptArchStone   (M_HM_HP_CryptArchStone)
    #   1 = GateAshlar       (M_HM_A22_Ashlar)
    #   2 = ForgedGothicIron (M_HM_V8_ForgedGothicIron)
    bm = bmesh.new()
    rng = random.Random(202648)

    # 1) Complete the Twin Monumental Outer Gothic Stone Arch Ribs (Y = +-178, X in [-160 .. +160]) + Proud Central Keystones!
    for ry, rw in ((-178.0, 52.0), (178.0, 52.0)):
        add_arch_rib_segment(
            bm, ry, rw, -160.0, 160.0, n_voussoirs=12,
            stone_mat=0, spandrel_mat=1, fill_spandrel=True,
        )
        # Sculpted Proud Central Gothic Keystone locking each arch crown at X = 0!
        add_box_ue(
            bm,
            (0.0, ry, -28.0),
            (36.0, rw + 10.0, 48.0),
            mat_idx=0,
            bevel_cm=1.6,
        )
        # Carved lower keystone pendant boss
        add_box_ue(
            bm,
            (0.0, ry, -52.0),
            (22.0, rw + 14.0, 12.0),
            mat_idx=0,
            bevel_cm=1.1,
        )

    # 2) Transverse under-deck stone cross-ribs stiffening the central span
    for bx in (-112.0, 0.0, 112.0):
        add_box_ue(bm, (bx, 0.0, -24.0), (24.0, 356.0, 22.0), mat_idx=1, bevel_cm=1.0)

    # 3) Watertight Solid Stone Sub-Deck Slab (X in [-169.0 .. +169.0], Z = -17.0 .. -5.5 -> 0 ray-drop collision!)
    add_box_ue(bm, (0.0, 0.0, -11.25), (338.0, 396.0, 11.5), mat_idx=1, bevel_cm=0.8)

    # 4) Interlocking Dressed Beveled Limestone Bridge Deck Slabs (X in [-167.2 .. +167.2], Z_top = +4.0 cm!)
    #    Aligns to the EXACT millimeter with BrokenBridge intact slabs (X = +-168.0) -> crisp 1.6 cm mortar line!
    add_stone_deck_slabs(bm, -(SLAB_BREAK_X - 0.8), (SLAB_BREAK_X - 0.8), n_courses=8, stone_mat=0, rng=rng)

    # 5) Central Stone Parapets + Mid-Span Carved Stone Keystone Pier + CAD-Locked Spliced Forged-Iron Balustrades
    for sy in (-PARAPET_Y, PARAPET_Y):
        # Continuous stone parapet plinth & coping cap (X in [-173.4 .. +173.4]) meeting BrokenBridge parapet cleanly!
        add_stone_parapet_course(bm, sy, -(PARAPET_SEAM_X - 0.6), (PARAPET_SEAM_X - 0.6), n_blocks=4, stone_mat=0, ashlar_mat=1, rng=rng, add_corbels=True)

        # Hero Center Gothic Stone Pedestal Pier crowning the central keystone at X = 0, Y = +-198!
        add_box_ue(bm, (0.0, sy, 14.0), (34.0, 34.0, 68.0), mat_idx=0, bevel_cm=1.5)
        add_box_ue(bm, (0.0, sy, 50.0), (38.0, 38.0, 7.0), mat_idx=0, bevel_cm=1.2)
        # Center Heavy Forged-Iron Stanchion Post bolted squarely onto the center stone pier cap (Z = +53.5 -> +118)
        add_stanchion_post_ue(bm, 0.0, sy, 53.5, 118.0, mat_idx=2, post_w=10.2, with_finial=True)
        # Rosette flange plates on West/East faces of the center stone pier for bottom rail (Z = +35)!
        add_rosette_flange_ue(bm, (-17.5, sy, RAIL_Z_BOT), face_axis="X", mat_idx=2)
        add_rosette_flange_ue(bm, ( 17.5, sy, RAIL_Z_BOT), face_axis="X", mat_idx=2)

        # Two Symmetrical Forged-Iron Balustrade Bays: [-184 .. 0] and [0 .. +184]!
        add_rail_bay_along_x(bm, sy, -POST_BREAK_X, -12.0, mat_idx=2, picket_pad_a=15.0, picket_pad_b=14.0, include_frieze=True)
        add_rail_bay_along_x(bm, sy, 12.0, POST_BREAK_X, mat_idx=2, picket_pad_a=14.0, picket_pad_b=15.0, include_frieze=True)
        # Continuous top & mid bars crossing cleanly through the center forged post (X = -14 .. +14)
        add_beam_ue(bm, (-14.0, sy, RAIL_Z_TOP), (14.0, sy, RAIL_Z_TOP), 6.2, 4.4, mat_idx=2, bevel_cm=0.4)
        add_beam_ue(bm, (-14.0, sy, RAIL_Z_TOP - 15.0), (14.0, sy, RAIL_Z_TOP - 15.0), 3.6, 3.2, mat_idx=2, bevel_cm=0.25)
        add_beam_ue(bm, (-14.0, sy, RAIL_Z_MID), (14.0, sy, RAIL_Z_MID), 4.2, 3.8, mat_idx=2, bevel_cm=0.3)

        # Heavy Forged-Iron Bolted Splice Collar Sleeves wrapping X = -184 & X = +184 posts AND ALL 4 snapped stubs!
        # Proud outer profile -> ZERO Z-fighting, ZERO air gap, authentic structural join across all 4 bars!
        for side in (-1.0, 1.0):
            sleeve_cx = side * (POST_BREAK_X - 4.0)  # centered over post (184) + stub (184->174) -> spans 170..190!
            for rz, sw, sh in (
                (RAIL_Z_TOP, 9.6, 7.8),
                (RAIL_Z_TOP - 15.0, 6.8, 5.8),
                (RAIL_Z_MID, 7.6, 7.0),
                (RAIL_Z_BOT, 8.2, 7.4),
            ):
                add_box_ue(bm, (sleeve_cx, sy, rz), (20.0, sw, sh), mat_idx=2, bevel_cm=0.4)
                for bx_off in (-6.5, 6.5):
                    for by_s in (-1.0, 1.0):
                        add_box_ue(
                            bm,
                            (sleeve_cx + bx_off, sy + by_s * (sw * 0.5 + 0.6), rz),
                            (2.2, 1.6, 2.2),
                            mat_idx=2,
                            bevel_cm=0.15,
                        )

    mats = ["CryptArchStone", "GateAshlar", "ForgedGothicIron"]
    fbx = OUT_DIR / "SM_HM_CB_BridgeRepairSpan.fbx"
    return export_bmesh_to_fbx(bm, "SM_HM_CB_BridgeRepairSpan", mats, fbx)


# ---------------------------------------------------------------------------
# Mesh 5 & 6: 8-Layer Silky Graduated Pitch-Black Abyss Mist (ZERO sharp ink waterline!)
# ---------------------------------------------------------------------------
def build_abyss_mist(variant_tag: str, y_min_cm: float, y_max_cm: float) -> tuple[bpy.types.Object, dict]:
    """8-layer vertical parallax pitch-black DepthFade abyss mist stack (Z = -85 .. -1500 cm)."""
    bm = bmesh.new()
    col_lay = bm.loops.layers.color.new("Col")
    uv_lay = bm.loops.layers.uv.new("UVMap")

    # (z_cm, opacity_R, depth_fade_weight_G [1=165cm soft wall feather, 0=40cm deep seal], swirl_phase_B)
    layers = [
        (-85.0,   0.22, 1.00, 0.09),
        (-145.0,  0.34, 0.94, 0.23),
        (-215.0,  0.48, 0.86, 0.37),
        (-305.0,  0.66, 0.72, 0.51),
        (-420.0,  0.82, 0.56, 0.64),
        (-620.0,  0.93, 0.38, 0.77),
        (-960.0,  0.98, 0.20, 0.88),
        (-1480.0, 1.00, 0.05, 0.96),
    ]
    x0, x1 = -318.0, 318.0
    y0, y1 = y_min_cm - 14.0, y_max_cm + 14.0
    nx, ny = 8, 12

    for z_cm, op_r, tint_g, phase_b in layers:
        grid = []
        for iy in range(ny + 1):
            row = []
            ty = iy / float(ny)
            yy = lerp(y0, y1, ty)
            for ix in range(nx + 1):
                tx = ix / float(nx)
                xx = lerp(x0, x1, tx)
                dz = 14.0 * math.sin(tx * math.tau + phase_b * 8.0) * math.cos(ty * math.tau * 1.5)
                row.append(bm.verts.new(ue_to_bl(xx, yy, z_cm + dz)))
            grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    lp[uv_lay].uv = (lp.vert.co.x * 0.25, lp.vert.co.y * 0.25)
                    lp[col_lay] = (op_r, tint_g, phase_b, 1.0)

    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0.0:
            f.normal_flip()
    bm.normal_update()

    fbx = OUT_DIR / f"SM_HM_CB_AbyssMist_{variant_tag}.fbx"
    return export_bmesh_to_fbx(
        bm, f"SM_HM_CB_AbyssMist_{variant_tag}", ["AbyssDarkMist"], fbx, keep_vertex_colors=True
    )


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    meta = {"version": "V2_StoneSlabBridge", "assets": []}

    _, info_5x4 = build_abyss_shaft("5x4", y_min_cm=-640.0, y_max_cm=640.0, has_north_buttress=False)
    meta["assets"].append(info_5x4)

    _, info_6x4 = build_abyss_shaft("6x4", y_min_cm=-640.0, y_max_cm=320.0, has_north_buttress=True)
    meta["assets"].append(info_6x4)

    _, info_brk = build_broken_bridge()
    meta["assets"].append(info_brk)

    _, info_rep = build_bridge_repair_span()
    meta["assets"].append(info_rep)

    _, info_m5 = build_abyss_mist("5x4", y_min_cm=-640.0, y_max_cm=640.0)
    meta["assets"].append(info_m5)

    _, info_m6 = build_abyss_mist("6x4", y_min_cm=-640.0, y_max_cm=320.0)
    meta["assets"].append(info_m6)

    blend_path = OUT_DIR / "HedgeMaze_CursedBridge_StoneSlab_V2.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    meta_path = OUT_DIR / "hedgemaze_cursed_bridge_blender_v2_meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HEDGEMAZE_CURSED_BRIDGE_BLENDER_V2_OK", str(blend_path), flush=True)


if __name__ == "__main__":
    main()
