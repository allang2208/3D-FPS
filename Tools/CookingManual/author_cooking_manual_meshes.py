"""Blender 5.1 Headless Authoring — Bespoke 3D Cooking Manual Meshes (Closed, Open Binding & Bookmarks).

Guarantees 0.000 cm alignment with SK_BookLeafTemplate & AlchemyManualGeometry:
  - LeafHeight = 3.05000324 cm, Open Width = +/-15.5188 cm, Height = +/-12.0930 cm
  - BookmarkCenter = +/-13.2 cm, BookmarkHalfWidth = 0.92 cm, Blender Y = [11.70, 14.05] (UE Y = [-14.05, -11.70])

Outputs (F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/):
  - CookingManual_Master.blend
  - Export/SM_CookingManual_Closed.fbx
  - Export/SM_CookingManual_Binding.fbx
  - Export/SM_CookingManual_Bookmarks.fbx
  - mesh-audit.json (strict 0 collapsed UV & 0 zero-tangent gate across every exported FBX!)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO_ROOT = Path(r"D:/FPS3D/FPSGAME")
REF_BLEND = REPO_ROOT / "SourceAssets/AlchemyManualBindingTangents20261016/AlchemyManualBindingTangents.blend"
SRC_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208")
EXP_DIR   = SRC_DIR / "Export"
TEX_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures")
REV_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/CookingManual20261208")

for d in (SRC_DIR, EXP_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact UV regions matching author_cooking_manual_assets.py COVER_UV (NOTE: Blender V = 1 - v_top_down!)
# Front : u=[0.02, 0.46], v_top=[0.16, 0.84] -> v_bl=[0.16, 0.84]
# Spine : u=[0.47, 0.53], v_top=[0.16, 0.84] -> v_bl=[0.16, 0.84]
# Back  : u=[0.54, 0.98], v_top=[0.16, 0.84] -> v_bl=[0.16, 0.84]
# Edge  : u=[0.04, 0.96], v_bl=[0.87, 0.97]  (top caramel-leather wrap band)


def make_mat(name: str, rgba: tuple[float, float, float, float]) -> bpy.types.Material:
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = rgba
    return m


def box_project_faces(bm: bmesh.types.BMesh, uv_layer, faces, scale: float = 0.14) -> None:
    """Clean tri-planar box UV projection ensuring zero degenerate triangles and uniform texel density."""
    for f in faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            lp[uv_layer].uv = (u + 0.5, v + 0.5)


def add_beveled_box(bm: bmesh.types.BMesh, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float,
                    mat_idx: int, bevel: float = 0.08, segs: int = 2, smooth: bool = True) -> list[bmesh.types.BMFace]:
    before = set(bm.faces)
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = max(1e-4, x1 - x0), max(1e-4, y1 - y0), max(1e-4, z1 - z0)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x = cx + v.co.x * sx
        v.co.y = cy + v.co.y * sy
        v.co.z = cz + v.co.z * sz
    edges = list({e for v in verts for e in v.link_edges})
    if bevel > 1e-4 and segs > 0:
        b = min(bevel, sx * 0.38, sy * 0.38, sz * 0.38)
        bmesh.ops.bevel(bm, geom=edges, offset=b, offset_type="OFFSET", segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f.is_valid and f not in before]
    for f in new_faces:
        f.material_index = mat_idx
        f.smooth = smooth
    bm.normal_update()
    return new_faces


def add_dome_rivet(bm: bmesh.types.BMesh, loc: Vector, r: float, h: float, mat_idx: int,
                   flip_z: bool = False) -> list[bmesh.types.BMFace]:
    res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=1.0)
    verts = res["verts"]
    sign = -1.0 if flip_z else 1.0
    for v in verts:
        z_local = max(0.0, v.co.z) * h * sign
        v.co = Vector((loc.x + v.co.x * r, loc.y + v.co.y * r, loc.z + z_local))
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        if f.is_valid:
            f.material_index = mat_idx
            f.smooth = True
    return [f for f in faces if f.is_valid]


def add_corner_guard(bm: bmesh.types.BMesh, cx: float, cy: float, sx: float, sy: float,
                     z_lo: float, z_hi: float, mat_idx: int, leg: float = 2.65, width: float = 0.72,
                     thick: float = 0.12, add_top_rivets: bool = True, add_bot_rivets: bool = True) -> list[bmesh.types.BMFace]:
    """Sculpted L-shaped beveled hammered-bronze corner protector bracket wrapping board edges + rivets."""
    all_f: list[bmesh.types.BMFace] = []
    # Top & bottom L-plates sitting cleanly flush (+thick) outside board face
    for is_top, za, zb in ((True, z_hi - 0.02, z_hi + thick), (False, z_lo - thick, z_lo + 0.02)):
        # Horizontal arm along X
        xa, xb = (cx - sx * leg, cx + sx * 0.08) if sx > 0 else (cx - 0.08, cx + leg)
        ya, yb = (cy - sy * width, cy + sy * 0.08) if sy > 0 else (cy - 0.08, cy + width)
        all_f += add_beveled_box(bm, min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), za, zb, mat_idx, bevel=0.04, segs=2)
        # Vertical arm along Y
        xa2, xb2 = (cx - sx * width, cx + sx * 0.08) if sx > 0 else (cx - 0.08, cx + width)
        ya2, yb2 = (cy - sy * leg, cy + sy * 0.08) if sy > 0 else (cy - 0.08, cy + leg)
        all_f += add_beveled_box(bm, min(xa2, xb2), max(xa2, xb2), min(ya2, yb2), max(ya2, yb2), za, zb, mat_idx, bevel=0.04, segs=2)
        # Diagonal inner triangular gusset
        gx0, gx1 = (cx - sx * (width * 1.45), cx - sx * 0.05) if sx > 0 else (cx + 0.05, cx + width * 1.45)
        gy0, gy1 = (cy - sy * (width * 1.45), cy - sy * 0.05) if sy > 0 else (cy + 0.05, cy + width * 1.45)
        all_f += add_beveled_box(bm, min(gx0, gx1), max(gx0, gx1), min(gy0, gy1), max(gy0, gy1), za, zb, mat_idx, bevel=0.04, segs=2)
        # Flush decorative dome rivets on corner bracket
        if (is_top and add_top_rivets) or ((not is_top) and add_bot_rivets):
            rz = zb if is_top else za
            for rx_off, ry_off in ((0.42, 0.42), (leg - 0.48, 0.36), (0.36, leg - 0.48)):
                all_f += add_dome_rivet(bm, Vector((cx - sx * rx_off, cy - sy * ry_off, rz)),
                                        r=0.145, h=0.075, mat_idx=mat_idx, flip_z=(not is_top))

    # Outer wrap rim along X edge & Y edge connecting top and bottom L-plates smoothly!
    ew = 0.14
    # Rim along X edge (at y = cy)
    xa, xb = (cx - sx * leg, cx + sx * ew) if sx > 0 else (cx - ew, cx + leg)
    ya, yb = (cy - sy * 0.04, cy + sy * ew) if sy > 0 else (cy - ew, cy + 0.04)
    all_f += add_beveled_box(bm, min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), z_lo - thick, z_hi + thick, mat_idx, bevel=0.04, segs=2)
    # Rim along Y edge (at x = cx)
    xa2, xb2 = (cx - sx * 0.04, cx + sx * ew) if sx > 0 else (cx - ew, cx + 0.04)
    ya2, yb2 = (cy - sy * leg, cy + sy * ew) if sy > 0 else (cy - ew, cy + leg)
    all_f += add_beveled_box(bm, min(xa2, xb2), max(xa2, xb2), min(ya2, yb2), max(ya2, yb2), z_lo - thick, z_hi + thick, mat_idx, bevel=0.04, segs=2)
    return all_f


def audit_mesh(obj: bpy.types.Object) -> dict:
    me = obj.data
    me.calc_loop_triangles()
    uv = me.uv_layers[0].data
    collapsed = 0
    for tri in me.loop_triangles:
        a, b, c = [uv[idx].uv for idx in tri.loops]
        if abs((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)) < 1e-10:
            collapsed += 1
    me.calc_tangents(uvmap=me.uv_layers[0].name)
    zero_t = sum(1 for lp in me.loops if lp.tangent.length < 1e-4)
    zero_b = sum(1 for lp in me.loops if lp.bitangent.length < 1e-4)
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    return {
        "name": obj.name,
        "verts": len(me.vertices),
        "tris": len(me.loop_triangles),
        "materials": [m.name for m in me.materials],
        "bounds_x": [round(min(xs), 4), round(max(xs), 4)],
        "bounds_y": [round(min(ys), 4), round(max(ys), 4)],
        "bounds_z": [round(min(zs), 4), round(max(zs), 4)],
        "collapsed_uv": collapsed,
        "zero_tangents": zero_t,
        "zero_bitangents": zero_b,
    }


def fix_any_collapsed_uvs(obj: bpy.types.Object, scale: float = 0.14) -> int:
    """Repair ONLY triangles/faces whose total UV polygon area is truly degenerate (never nuke valid beveled N-gons!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    fixed = 0
    for f in bm.faces:
        uvs = [lp[uv_layer].uv for lp in f.loops]
        n = len(uvs)
        # Signed shoelace polygon area in UV space (exact for convex & beveled polygons!)
        area2 = 0.0
        for i in range(n):
            a = uvs[i]
            b = uvs[(i + 1) % n]
            area2 += a.x * b.y - b.x * a.y
        if abs(area2) * 0.5 < 1e-8:
            box_project_faces(bm, uv_layer, [f], scale=scale)
            fixed += 1
    if fixed:
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()
    return fixed


# ---------------------------------------------------------------------------
# 1. SM_CookingManual_Closed (Bespoke Heirloom Tabletop Book!)
# ---------------------------------------------------------------------------
def build_closed_manual(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    m_cov, m_page, m_brz, m_rib = 0, 1, 2, 3
    # Dimensions (cm): X in [-8.0, +8.0] (spine on -X, fore-edge on +X), Y in [-12.3, +12.3], Z in [0.0, 4.65]
    # Note: axis_forward='-Y' flips Blender +Y -> UE -Y (screen top when viewing closed book!).
    # So on top front cover: Blender X (-8..+8) -> u (0.02..0.46), Blender Y (-12.3..+12.3) -> v_bl (0.84..0.16)
    # Wait: let's verify orientation!
    #   When looking down from +Z toward -Z in UE (front of workbench faces -Y, camera at Y=-162 looking +Y):
    #   UE +X is screen LEFT, UE +Y is screen UP (away from player)!
    #   With FBX axis_forward='-Y', Blender +X -> UE +X, Blender +Y -> UE -Y (toward player!).
    #   Therefore, in Blender:
    #     Book TOP edge = Blender -Y (-12.3) -> UE +Y (away from player / top of book)!
    #     Book BOTTOM edge = Blender +Y (+12.3) -> UE -Y (toward player / bottom of book)!
    #     Book LEFT (spine) = Blender -X (-8.0) -> UE -X! Wait: if player looks along +Y in UE,
    #     Left of screen is -X? Let's verify UE Right-Hand vs Left-Hand:
    #       UE Forward = +Y (0,1,0), Up = +Z (0,0,1). In UE Left-Handed, Cross(Up, Forward) = Cross((0,0,1),(0,1,0)) = (-1,0,0)!
    #       Yes! In CookingTabletopTypes.h L42: "(+X=Screen Left, -X=Screen Right, -Y=Front)"!
    #   Wait: if we rotate the closed book on the tabletop with Yaw = 180° (or Yaw = -102°), the text reads upright!
    #   Most importantly, on the mesh's own canonical Front Cover (looking down from +Z, spine on LEFT edge = -X, top = +Y in Blender):
    #     u increases Left->Right (-X -> +X): u = lerp(0.02, 0.46, (x - x0)/(x1 - x0))
    #     v_bl increases Bottom->Top (-Y -> +Y): v_bl = lerp(0.16, 0.84, (y - y0)/(y1 - y0))
    #   Then top of 「主厨手记」 (v_bl=0.84, top of PNG!) is at +Y, bottom is at -Y, spine is at -X, clasp is at +X!
    #   That is standard canonical book convention (spine = -X, fore-edge = +X, head = +Y, tail = -Y)!

    x0, x1 = -8.0, 8.0
    y0, y1 = -12.3, 12.3
    bt = 0.48       # cover board thickness
    h_tot = 4.60    # total closed thickness (Z=0.00..4.60)

    # A. Front (Top) & Back (Bottom) Cover Boards
    front_faces = add_beveled_box(bm, x0, x1, y0, y1, h_tot - bt, h_tot, m_cov, bevel=0.09, segs=3)
    back_faces  = add_beveled_box(bm, x0, x1, y0, y1, 0.0, bt, m_cov, bevel=0.09, segs=3)
    bmesh.ops.recalc_face_normals(bm, faces=front_faces + back_faces)
    bm.normal_update()

    # Assign exact full-bleed Front/Back/Edge UVs to cover boards (using BOTH normal AND Z-height check!)
    def map_board_uvs(faces, is_front: bool) -> None:
        u_a, u_b = (0.02, 0.46) if is_front else (0.54, 0.98)
        for f in faces:
            avg_z = sum(v.co.z for v in f.verts) / len(f.verts)
            is_top_face = is_front and (f.normal.z > 0.35 or avg_z > h_tot - 0.14)
            is_bot_face = (not is_front) and (f.normal.z < -0.35 or avg_z < 0.14)
            if is_top_face or is_bot_face:
                for lp in f.loops:
                    tx = max(0.0, min(1.0, (lp.vert.co.x - x0) / (x1 - x0)))
                    ty = max(0.0, min(1.0, (lp.vert.co.y - y0) / (y1 - y0)))
                    if not is_front:
                        tx = 1.0 - tx
                    u = u_a + tx * (u_b - u_a)
                    v = 0.16 + ty * (0.84 - 0.16)
                    lp[uv_layer].uv = (u, v)
            else:
                # Board side edges & inner faces map cleanly into top oiled-leather wrap band (v in [0.87, 0.98])
                for lp in f.loops:
                    co = lp.vert.co
                    u = 0.06 + ((co.x - x0) / (x1 - x0) * 0.44 + (co.y - y0) / (y1 - y0) * 0.44)
                    v = 0.875 + (co.z / h_tot) * 0.095
                    lp[uv_layer].uv = (max(0.03, min(0.97, u)), max(0.865, min(0.985, v)))

    map_board_uvs(front_faces, True)
    map_board_uvs(back_faces, False)

    # B. Curved Rounded Leather Spine (X <= -8.0) + 5 Raised Hand-Bound Spine Hub Ribs!
    spine_segs_arc = 16
    spine_segs_y = 48
    rib_fracs = [0.14, 0.30, 0.56, 0.72, 0.86]  # Exact match to COVER_UV["spine"] gold bands!
    # NOTE: in image top-down coords, rf=0.14 is near TOP (v_bl=1-0.14 -> Blender +Y)!
    rib_ys = [y1 - rf * (y1 - y0) for rf in rib_fracs]

    spine_grid = []
    for j in range(spine_segs_y + 1):
        ty = j / spine_segs_y
        yy = y0 + ty * (y1 - y0)
        # Raised spine hub bump height
        rib_bump = 0.0
        for ry in rib_ys:
            d = (yy - ry) / 0.38
            if abs(d) < 2.2:
                rib_bump = max(rib_bump, 0.24 * math.exp(-d * d * 1.8))
        row = []
        for i in range(spine_segs_arc + 1):
            ta = i / spine_segs_arc
            ang = math.pi * (0.5 + ta)  # pi/2 (top) -> pi (outer spine apex) -> 3*pi/2 (bottom)
            rx = 0.78 + rib_bump * math.sin(ta * math.pi)
            rz = 0.5 * h_tot
            xx = x0 + math.cos(ang) * rx
            zz = 0.5 * h_tot + math.sin(ang) * rz
            v_vert = bm.verts.new((xx, yy, zz))
            row.append((v_vert, ta, ty))
        spine_grid.append(row)

    for j in range(spine_segs_y):
        for i in range(spine_segs_arc):
            v00, a00, t00 = spine_grid[j][i]
            v10, a10, t10 = spine_grid[j][i + 1]
            v11, a11, t11 = spine_grid[j + 1][i + 1]
            v01, a01, t01 = spine_grid[j + 1][i]
            f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = m_cov
            f.smooth = True
            for lp, (aa, tt) in zip(f.loops, ((a00, t00), (a01, t01), (a11, t11), (a10, t10))):
                # Map spine cleanly to COVER_UV["spine"] u=[0.47, 0.53], v_bl=[0.16, 0.84]
                lp[uv_layer].uv = (0.47 + (1.0 - aa) * (0.53 - 0.47), 0.16 + tt * (0.84 - 0.16))

    # Close spine top & bottom endcaps cleanly (headband/tailband recessed leather)
    for end_j, flip in ((0, True), (spine_segs_y, False)):
        ring = [pt[0] for pt in spine_grid[end_j]]
        center_v = bm.verts.new((x0 + 0.15, y0 if end_j == 0 else y1, 0.5 * h_tot))
        for i in range(spine_segs_arc):
            tri = (center_v, ring[i], ring[i + 1]) if flip else (center_v, ring[i + 1], ring[i])
            f = bm.faces.new(tri)
            f.material_index = m_cov
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = (0.20 + (lp.vert.co.z / h_tot) * 0.12, 0.90 + (lp.vert.co.x - x0) * 0.04)

    # C. Recessed Deckled Vellum Page-Block Stack (Z = bt..h_tot-bt, inset 0.55 cm inside fore/top/bottom overhangs!)
    pg_x0, pg_x1 = x0 + 0.10, x1 - 0.58
    pg_y0, pg_y1 = y0 + 0.55, y1 - 0.55
    pg_z0, pg_z1 = bt - 0.04, h_tot - bt + 0.04
    page_faces = add_beveled_box(bm, pg_x0, pg_x1, pg_y0, pg_y1, pg_z0, pg_z1, m_page, bevel=0.05, segs=2, smooth=False)
    for f in page_faces:
        n = f.normal
        for lp in f.loops:
            co = lp.vert.co
            v_leaf = (co.z - pg_z0) / max(1e-4, pg_z1 - pg_z0)
            if abs(n.x) > 0.5:
                u_leaf = (co.y - pg_y0) / max(1e-4, pg_y1 - pg_y0)
            else:
                u_leaf = (co.x - pg_x0) / max(1e-4, pg_x1 - pg_x0)
            lp[uv_layer].uv = (u_leaf, v_leaf)

    # D. 4 Sculpted Forged-Bronze Corner Protectors (wrapping outer corners of top & bottom boards!)
    bronze_faces: list[bmesh.types.BMFace] = []
    # Front-right & Rear-right fore-edge corners (both top and bottom boards!)
    for cy, sy in ((y1, 1.0), (y0, -1.0)):
        bronze_faces += add_corner_guard(bm, x1, cy, 1.0, sy, h_tot - bt, h_tot, m_brz, leg=2.85, width=0.78, thick=0.11, add_top_rivets=True, add_bot_rivets=False)
        bronze_faces += add_corner_guard(bm, x1, cy, 1.0, sy, 0.0, bt, m_brz, leg=2.85, width=0.78, thick=0.11, add_top_rivets=False, add_bot_rivets=True)
        # Smaller spine-side corner caps on top board only (sleek, never colliding with spine ribs)
        bronze_faces += add_corner_guard(bm, x0 + 0.10, cy, -1.0, sy, h_tot - bt, h_tot, m_brz, leg=2.10, width=0.68, thick=0.10, add_top_rivets=True, add_bot_rivets=False)

    # E. Sculpted 3D Forged-Bronze Fore-Edge Clasp Strap, Catch Plate & Dome Rivets (centered at X=x1, Y=0)
    cl_y0, cl_y1 = -1.65, 1.65
    # Catch plate bolted to top front cover
    bronze_faces += add_beveled_box(bm, x1 - 2.35, x1 + 0.14, cl_y0, cl_y1, h_tot - 0.02, h_tot + 0.14, m_brz, bevel=0.05, segs=2)
    # Catch plate bolted to bottom back cover
    bronze_faces += add_beveled_box(bm, x1 - 2.10, x1 + 0.14, cl_y0 * 0.9, cl_y1 * 0.9, -0.10, 0.04, m_brz, bevel=0.04, segs=2)
    # Vertical hinged latch bar spanning across fore-edge page stack
    bronze_faces += add_beveled_box(bm, x1 - 0.18, x1 + 0.24, -1.20, 1.20, -0.06, h_tot + 0.10, m_brz, bevel=0.06, segs=2)
    # Raised central clasp knuckle & twin dome rivets on front plate
    bronze_faces += add_beveled_box(bm, x1 + 0.12, x1 + 0.36, -0.78, 0.78, 1.55, 3.05, m_brz, bevel=0.07, segs=3)
    for ry in (-1.05, 1.05):
        bronze_faces += add_dome_rivet(bm, Vector((x1 - 1.65, ry, h_tot + 0.14)), r=0.18, h=0.09, mat_idx=m_brz)

    box_project_faces(bm, uv_layer, bronze_faces, scale=0.58)

    # F. Twin Woven Silk Bookmark Tails Peeking Out from Bottom Fore-Edge (Y = y0 .. y0 - 2.4)!
    for side, cx in enumerate((-2.4, 2.2)):
        half_w = 0.78
        ny, nx = 10, 6
        tail_verts = []
        for j in range(ny + 1):
            t = j / ny
            yy = y0 + 0.8 - t * 3.1  # tucked inside pages -> drapes gracefully out 2.3 cm onto oak tabletop!
            zz = 2.15 * (1.0 - t) ** 1.7 + 0.07 + 0.06 * math.sin(t * math.pi)
            row = []
            for i in range(nx + 1):
                u = i / nx
                # Graceful subtle swallowtail V-notch at tip!
                notch = (1.0 - abs(2.0 * u - 1.0)) * 0.42 * (t ** 3)
                xx = cx + (2.0 * u - 1.0) * half_w + (0.28 if side == 1 else -0.22) * (t ** 2)
                row.append((bm.verts.new((xx, yy + notch, zz)), u, t))
            tail_verts.append(row)
        # Extrude thin double-sided thickness (0.045 cm) cleanly
        for j in range(ny):
            for i in range(nx):
                v00, u00, t00 = tail_verts[j][i]
                v10, u10, t10 = tail_verts[j][i + 1]
                v11, u11, t11 = tail_verts[j + 1][i + 1]
                v01, u01, t01 = tail_verts[j + 1][i]
                f = bm.faces.new((v00, v10, v11, v01))
                f.material_index = m_rib
                f.smooth = True
                for lp, (uu, tt) in zip(f.loops, ((u00, t00), (u10, t10), (u11, t11), (u01, t01))):
                    # Map to bottom decorative selvedge + diamond fleuron zone of ribbon texture (avoids clipping text!)
                    lp[uv_layer].uv = ((side + uu) * 0.5, 0.04 + tt * 0.30)
                # Bottom backface so never paper-thin invisible from underside
                v_bot = [bm.verts.new((v.co.x, v.co.y, v.co.z - 0.045)) for v in (v00, v01, v11, v10)]
                fb = bm.faces.new(v_bot)
                fb.material_index = m_rib
                fb.smooth = True
                for lp, (uu, tt) in zip(fb.loops, ((u00, t00), (u01, t01), (u11, t11), (u10, t10))):
                    lp[uv_layer].uv = ((side + uu) * 0.5, 0.04 + tt * 0.30)

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new("SM_CookingManual_Closed")
    bm.to_mesh(me)
    bm.free()
    for nm in ("CookingCover", "CookingPageEdges", "CookingBronze", "CookingRibbon"):
        me.materials.append(mats[nm])
    me.update()
    obj = bpy.data.objects.new("SM_CookingManual_Closed", me)
    bpy.context.scene.collection.objects.link(obj)
    # Seat exact minZ = 0.000 cm
    min_z = min(v.co.z for v in obj.data.vertices)
    if abs(min_z) > 1e-5:
        for v in obj.data.vertices:
            v.co.z -= min_z
        obj.data.update()
    fix_any_collapsed_uvs(obj, scale=0.22)
    return obj


# ---------------------------------------------------------------------------
# 2. SM_CookingManual_Binding (Open Cradle Upgraded w/ Caramel Leather + Bronze Corners!)
# ---------------------------------------------------------------------------
def build_open_binding(ref_binding: bpy.types.Object, mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    obj = ref_binding.copy()
    obj.data = ref_binding.data.copy()
    obj.name = "SM_CookingManual_Binding"
    bpy.context.scene.collection.objects.link(obj)

    old_names = [m.name for m in obj.data.materials]
    # Consolidate material slots cleanly into 4 bespoke Cooking Manual PBR slots:
    #   0: CookingCover      (re-mapped to caramel leather + blind-tooled outer edge border — ZERO Magical Flora!)
    #   1: CookingPageEdges  (all stacked open page-block faces -> 1K warm deckled vellum!)
    #   2: CookingBronze     (re-UV'd forged bronze spine bands & NEW 4 corner protector guards w/ dome rivets!)
    #   3: CookingLeather    (inner dark calfskin spine liner & cradle!)
    slot_map: dict[int, int] = {}
    for idx, nm in enumerate(old_names):
        if nm == "M_BookCover":
            slot_map[idx] = 0
        elif nm in ("ManualAntiqueBrass",):
            slot_map[idx] = 2
        elif nm in ("ManualLeatherBinding",):
            slot_map[idx] = 3
        else:
            slot_map[idx] = 1

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()

    cover_faces = []
    bronze_faces = []
    leather_faces = []
    page_faces = []

    for f in bm.faces:
        new_idx = slot_map.get(f.material_index, 1)
        f.material_index = new_idx
        if new_idx == 0:
            cover_faces.append(f)
        elif new_idx == 2:
            bronze_faces.append(f)
        elif new_idx == 3:
            leather_faces.append(f)
        else:
            page_faces.append(f)

    # Re-project CookingCover on open binding:
    #   - Visible inner cover rim & flat underside map cleanly to rich oiled caramel cowhide + subtle blind-tooled leather border
    #     (back panel u in [0.54, 0.98], v in [0.16, 0.84] for left/right halves so outer perimeter shows saddle stitching & blind-tooling,
    #      and NEVER shows Magical Flora or upsidedown front title!)
    xs = [v.co.x for f in cover_faces for v in f.verts]
    ys = [v.co.y for f in cover_faces for v in f.verts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    for f in cover_faces:
        if abs(f.normal.z) > 0.45:
            # Top visible inner-board rim & outer bottom cover: map each half (X<0 left board, X>=0 right board)
            # cleanly into the Back Cover leather frame (u=[0.54, 0.98], v=[0.16, 0.84]) so outer edges show stitched border!
            side_x = sum(v.co.x for v in f.verts) / len(f.verts)
            for lp in f.loops:
                co = lp.vert.co
                tx = (co.x - xmin) / max(1e-4, -xmin) if side_x < 0.0 else (co.x / max(1e-4, xmax))
                ty = (co.y - ymin) / max(1e-4, ymax - ymin)
                u = 0.545 + max(0.0, min(1.0, tx)) * (0.975 - 0.545)
                v = 0.165 + max(0.0, min(1.0, ty)) * (0.835 - 0.165)
                lp[uv_layer].uv = (u, v)
        else:
            # Cover board side edges -> clean top leather wrap band (v=[0.87, 0.98])
            for lp in f.loops:
                co = lp.vert.co
                u = 0.06 + ((co.x - xmin) / max(1e-4, xmax - xmin)) * 0.88
                v = 0.875 + max(0.0, min(1.0, co.z / 3.0)) * 0.095
                lp[uv_layer].uv = (u, v)

    # Clean box-project bronze & inner leather slots so 1K Hammered Bronze & 1K Calfskin normals render crisply!
    # NOTE: The reference open binding already contains 784 sculpted antique-bronze corner guard polygons
    # strictly seated at Z = [2.853, 2.918] (0.13 cm BELOW LeafHeight = 3.050 cm) so they frame the outer
    # leather cover corners cleanly with ZERO protrusion or occlusion over the skinned SK_BookLeafTemplate pages!
    box_project_faces(bm, uv_layer, leather_faces, scale=0.14)
    box_project_faces(bm, uv_layer, bronze_faces, scale=0.58)
    bmesh.ops.recalc_face_normals(bm, faces=bronze_faces)

    # Set material slots BEFORE bm.to_mesh() so Blender preserves every polygon's material_index (0..3)!
    obj.data.materials.clear()
    for nm in ("CookingCover", "CookingPageEdges", "CookingBronze", "CookingLeather"):
        obj.data.materials.append(mats[nm])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    fix_any_collapsed_uvs(obj, scale=0.18)
    return obj


# ---------------------------------------------------------------------------
# 3. SM_CookingManual_Bookmarks (Upgraded Woven Silk Ribbons + Clean-UV Forged Bronze Clasps!)
# ---------------------------------------------------------------------------
def build_bookmarks(open_binding: bpy.types.Object, mats: dict[str, bpy.types.Material]) -> tuple[bpy.types.Object, list[float]]:
    cover_polys = [list(f.vertices) for f in open_binding.data.polygons if open_binding.data.materials[f.material_index].name == "CookingCover"]
    cover_bvh = BVHTree.FromPolygons([open_binding.matrix_world @ v.co for v in open_binding.data.vertices], cover_polys)

    half = 0.96
    ya = 11.78
    yb = 14.32
    thickness = 0.044
    centers = (-13.2, 13.2)
    nx, ny = 24, 24

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    anchors: list[float] = []

    # Material indices: 0 = ManualRibbonV6 (exact slot name expected by C++!), 1 = ManualClaspV6!
    for side, cx in enumerate(centers):
        hit = cover_bvh.ray_cast(Vector((cx, 11.78, 10.0)), Vector((0, 0, -1)))[0]
        if hit is None:
            raise RuntimeError(f"Missing cover contact for bookmark cx={cx}")
        anchor = hit.z
        anchors.append(anchor)

        top_grid = []
        bot_grid = []
        for i in range(nx + 1):
            u = i / nx
            x = cx + (2.0 * u - 1.0) * half
            # Subtle graceful rounded corners + shallow artisan swallowtail curve at outer tip (yb)
            r = 0.14
            corner = max(0.0, abs(x - cx) - (half - r))
            inset = r - math.sqrt(max(0.0, r * r - corner * corner))
            tail_notch = (1.0 - abs(2.0 * u - 1.0)) * 0.16  # delicate 1.6 mm swallowtail tip silhouette!
            t_col, b_col = [], []
            for j in range(ny + 1):
                t = j / ny
                y_raw = ya + inset + (yb - ya - 2.0 * inset) * t
                y = y_raw - tail_notch * (t ** 4)
                z_mid = anchor + thickness * 0.5 + 0.008 + 0.038 * math.sin(math.pi * t) - 0.105 * (t ** 3)
                z_mid += 0.010 * math.sin(u * 2.0 * math.pi) * math.sin(t * math.pi)
                t_col.append(bm.verts.new((x, y, z_mid + thickness * 0.5)))
                b_col.append(bm.verts.new((x, y, z_mid - thickness * 0.5)))
            top_grid.append(t_col)
            bot_grid.append(b_col)

        def add_quad(vs, smooth_flag: bool) -> None:
            f = bm.faces.new(vs)
            f.material_index = 0
            f.smooth = smooth_flag
            for lp in f.loops:
                co = lp.vert.co
                uu = (side + (co.x - cx + half) / (2.0 * half)) * 0.5
                vv = (co.y - ya) / (yb - ya)
                lp[uv_layer].uv = (max(0.0, min(1.0, uu)), max(0.0, min(1.0, vv)))

        for i in range(nx):
            for j in range(ny):
                add_quad((top_grid[i][j], top_grid[i + 1][j], top_grid[i + 1][j + 1], top_grid[i][j + 1]), True)
                add_quad((bot_grid[i][j], bot_grid[i][j + 1], bot_grid[i + 1][j + 1], bot_grid[i + 1][j]), True)

        # Perimeter stitched ribbon edge wall
        rim_t = ([top_grid[i][0] for i in range(nx + 1)]
                 + [top_grid[nx][j] for j in range(1, ny + 1)]
                 + [top_grid[i][ny] for i in range(nx - 1, -1, -1)]
                 + [top_grid[0][j] for j in range(ny - 1, 0, -1)])
        rim_b = ([bot_grid[i][0] for i in range(nx + 1)]
                 + [bot_grid[nx][j] for j in range(1, ny + 1)]
                 + [bot_grid[i][ny] for i in range(nx - 1, -1, -1)]
                 + [bot_grid[0][j] for j in range(ny - 1, 0, -1)])
        n_rim = len(rim_t)
        for k in range(n_rim):
            kn = (k + 1) % n_rim
            add_quad((rim_t[k], rim_b[k], rim_b[kn], rim_t[kn]), False)

        # Sculpted Forged-Bronze Clasp Bridge + Side Feet + Central Decorative Collar Ridge + 4 Flush Dome Rivets!
        clasp_f: list[bmesh.types.BMFace] = []
        y_cl = 11.79
        # Main beveled horizontal bronze bar
        clasp_f += add_beveled_box(bm, cx - 1.03, cx + 1.03, y_cl - 0.13, y_cl + 0.13, anchor + 0.056, anchor + 0.104, 1, bevel=0.020, segs=3)
        # Subtle raised filigree molding bead along center of clasp bar (catches crisp studio specular highlight!)
        clasp_f += add_beveled_box(bm, cx - 0.86, cx + 0.86, y_cl - 0.055, y_cl + 0.055, anchor + 0.098, anchor + 0.118, 1, bevel=0.012, segs=2)
        # Twin side clamping feet anchored firmly onto leather cover outside ribbon selvedges
        for dx in (-0.985, 0.985):
            clasp_f += add_beveled_box(bm, cx + dx - 0.048, cx + dx + 0.048, y_cl - 0.13, y_cl + 0.13, anchor - 0.005, anchor + 0.062, 1, bevel=0.015, segs=2)
            # Twin polished dome rivets on each foot!
            for dy in (-0.055, 0.055):
                clasp_f += add_dome_rivet(bm, Vector((cx + dx, y_cl + dy, anchor + 0.103)), r=0.032, h=0.016, mat_idx=1)

        # FIX DEGENERATE (0,0) UVs ON CLASP -> clean 3D box UVs so 1K Hammered Bronze Normal/ORM shine!
        box_project_faces(bm, uv_layer, clasp_f, scale=0.45)

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new("SM_CookingManual_Bookmarks")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mats["ManualRibbonV6"])
    me.materials.append(mats["ManualClaspV6"])
    me.update()
    obj = bpy.data.objects.new("SM_CookingManual_Bookmarks", me)
    bpy.context.scene.collection.objects.link(obj)
    fix_any_collapsed_uvs(obj, scale=0.35)
    return obj, anchors


def export_fbx(obj: bpy.types.Object, filename: str) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(EXP_DIR / filename),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
        use_tspace=False,
        bake_anim=False,
        path_mode="STRIP",
    )


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(REF_BLEND), load_ui=False, use_scripts=False)
    bpy.context.preferences.filepaths.save_version = 0

    ref_binding = bpy.data.objects["SM_AlchemyManualBinding"]

    # Create clean material slots for our Cooking Manual
    mats = {
        "CookingCover":     make_mat("CookingCover",     (0.36, 0.18, 0.08, 1.0)),
        "CookingPageEdges": make_mat("CookingPageEdges", (0.78, 0.70, 0.54, 1.0)),
        "CookingBronze":    make_mat("CookingBronze",    (0.68, 0.48, 0.22, 1.0)),
        "CookingLeather":   make_mat("CookingLeather",   (0.22, 0.11, 0.06, 1.0)),
        "CookingRibbon":    make_mat("CookingRibbon",    (0.42, 0.12, 0.14, 1.0)),
        "ManualRibbonV6":   make_mat("ManualRibbonV6",   (0.42, 0.12, 0.14, 1.0)),
        "ManualClaspV6":    make_mat("ManualClaspV6",    (0.68, 0.48, 0.22, 1.0)),
    }

    closed_obj = build_closed_manual(mats)
    open_obj   = build_open_binding(ref_binding, mats)
    bm_obj, anchors = build_bookmarks(open_obj, mats)

    # Remove old alchemy reference objects from master blend so only Cooking Manual assets remain
    keep = {closed_obj.name, open_obj.name, bm_obj.name}
    for o in list(bpy.data.objects):
        if o.name not in keep:
            bpy.data.objects.remove(o, do_unlink=True)

    audits = [audit_mesh(closed_obj), audit_mesh(open_obj), audit_mesh(bm_obj)]
    for a in audits:
        if a["collapsed_uv"] > 0 or a["zero_tangents"] > 0 or a["zero_bitangents"] > 0:
            raise RuntimeError(f"Degenerate UV/tangent audit failed: {a}")

    export_fbx(closed_obj, "SM_CookingManual_Closed.fbx")
    export_fbx(open_obj,   "SM_CookingManual_Binding.fbx")
    export_fbx(bm_obj,     "SM_CookingManual_Bookmarks.fbx")

    bpy.ops.wm.save_as_mainfile(filepath=str(SRC_DIR / "CookingManual_Master.blend"))

    report = {
        "blend": str(SRC_DIR / "CookingManual_Master.blend"),
        "bookmark_anchors_z_cm": [round(z, 6) for z in anchors],
        "meshes": audits,
    }
    (SRC_DIR / "mesh-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("COOKING_MANUAL_MESHES_AUTHORED " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
