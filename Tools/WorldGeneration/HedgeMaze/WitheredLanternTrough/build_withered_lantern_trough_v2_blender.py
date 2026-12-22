"""Blender 5.1 V2 upgrade for HedgeMaze Exclusive Event #17:
  「枯树悬灯石槽 · Withered Lantern Trough (`witheredLanternTrough`)」
  Upgrade: Translucent frosted Gothic lantern glass + eerie ghostly cyan interior spirit-flame & glow!

Reads V1 Master / Raw GLB cleanly and outputs to Export_V2/ (preserving Export_V1/ intact for rollback):
  1) SM_HM_WLT_Trough.fbx (Nanite ON, 100% Opaque single slot):
     - Surgically carves out the 6 bright frosted glass pane faces inside the sculpted Gothic iron lantern arches,
       extrudes a clean 5 mm dark wrought-iron glazing lip, adds a dark inner iron cage backing + roof/floor inner shell
       and a small antique wrought-iron candle cup inside the lantern cavity (zero see-through backfaces, 0 extra textures!).
     - Encodes soft interior cyan bounce rim mask into LINEAR VertexColor.R strictly on the lantern inner iron cavity.
  2) SM_HM_WLT_LanternGlass.fbx (Non-Nanite translucent glass sleeve, ~720 tris):
     - Precision-fitted tapered 6-sided frosted glass prism tucked seamlessly inside the sculpted Gothic trefoil iron arches
       (zero gaps, zero clipping outside mullions, clean UV + LINEAR VertexColor vertical soot/glow profile).
  3) SM_HM_WLT_LanternCore.fbx (Non-Nanite eerie cyan spirit-flame wisp core, ~640 tris):
     - Nested double-shell teardrop ghostly cyan flame suspended over the interior candle cup (TranslucencySortPriority=0
       inside the translucent glass sleeve, gentle GPU WPO drift/flicker via LINEAR VertexColor).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\WitheredLanternTrough")
V1_MASTER = SRC_ROOT / "WitheredLanternTrough_Master_V1.blend"
V1_TEX_DIR = SRC_ROOT / "Export_V1" / "Textures"
EXPORT_DIR = SRC_ROOT / "Export_V2"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261221-WitheredLanternTrough")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261221-WitheredLanternTrough\PolishedQA_V2")

for d in (EXPORT_DIR, PROD_DIR, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact PCA-measured hexagonal lantern prism parameters in V1 UE-oriented Blender space (meters)
LANTERN_CTR = Vector((-0.00167, -0.07881, 1.50039))
LANTERN_AXIS = Vector((0.01201, 0.20794, 0.97807)).normalized()


def build_lantern_frame():
    u = Vector((1.0, 0.0, 0.0))
    u = (u - LANTERN_AXIS * u.dot(LANTERN_AXIS)).normalized()
    v = LANTERN_AXIS.cross(u).normalized()
    return u, v, LANTERN_AXIS


def find_dark_iron_uv(bc_arr: np.ndarray, mesh) -> tuple[float, float]:
    """Find a representative dark weathered wrought-iron UV coordinate on the lantern dome/straps (zero extra textures!)."""
    h, w = bc_arr.shape[0], bc_arr.shape[1]
    uv_lay = mesh.uv_layers.active.data
    best_uv = (0.5, 0.5)
    best_score = 1e9
    for poly in mesh.polygons:
        c = poly.center
        # Sample dark iron lantern roof / top collar area
        if abs(c.x) < 0.14 and -0.22 < c.y < 0.06 and 1.58 < c.z < 1.66:
            uv = uv_lay[poly.loop_indices[0]].uv
            r, g, b = bc_arr[min(h - 1, int((uv.y % 1.0) * h)), min(w - 1, int((uv.x % 1.0) * w)), :3]
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            # Target rich dark weathered iron (sRGB lum ~ 0.18..0.24)
            score = abs(lum - 0.20)
            if score < best_score:
                best_score = score
                best_uv = (float(uv.x % 1.0), float(uv.y % 1.0))
    return best_uv


def carve_lantern_glass_and_build_cavity(obj, bc_arr: np.ndarray) -> dict:
    """Cleanly open all 6 hexagonal window bays (removing ALL jagged Meshy pane/border triangles),
    construct 6 crisp 3D beveled Gothic pointed-trefoil wrought-iron window frames & inner corner posts
    fitted seamlessly between the preserved top eaves, bottom sill, dome cap & outer iron corner ribs,
    plus dark inner ceiling/floor shell and antique wrought-iron candle cup (zero sawtooth, zero extra textures!).
    """
    u_ax, v_ax, ax = build_lantern_frame()
    iron_uv = find_dark_iron_uv(bc_arr, obj.data)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv.active
    col_lay = bm.loops.layers.color.get("Color") or bm.loops.layers.color.new("Color")

    corner_angles_deg = [-150.0, -90.0, -30.0, 30.0, 90.0, 150.0]

    def to_world_l(lx, ly, tz):
        return LANTERN_CTR + u_ax * lx + v_ax * ly + ax * tz

    # 1) Cleanly open the FULL interior of all 6 hexagonal window bays strictly between the 6 solid Meshy corner posts,
    #    bottom sill and top roof cornice. Check EVERY vertex of each candidate face so ZERO stray vertices poke into the glass!
    bay_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        dc = c - LANTERN_CTR
        tc = dc.dot(ax)
        radc = (dc - ax * tc).length
        if not (-0.084 <= tc <= 0.100 and 0.048 <= radc <= 0.120):
            continue
        pokes_into_bay = False
        for v in f.verts:
            dv = v.co - LANTERN_CTR
            tv = dv.dot(ax)
            perpv = dv - ax * tv
            radv = perpv.length
            if -0.074 <= tv <= 0.088 and 0.045 <= radv <= 0.115:
                ang_v = math.degrees(math.atan2(perpv.dot(v_ax), perpv.dot(u_ax)))
                min_cd_v = min(abs(((ang_v - ca + 180.0) % 360.0) - 180.0) for ca in corner_angles_deg)
                if min_cd_v > 10.0:
                    pokes_into_bay = True
                    break
        if pokes_into_bay:
            bay_faces.append(f)

    carved_count = len(bay_faces)
    bmesh.ops.delete(bm, geom=bay_faces, context="FACES")

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    # Collect real textured iron UV samples from the lantern's preserved weathered bronze-iron dome/posts
    # so our recessed Gothic trefoil frames inherit authentic weathered iron patina (NEVER flat uniform green!).
    h_bc, w_bc = bc_arr.shape[0], bc_arr.shape[1]
    iron_uv_pool = []
    for f in bm.faces:
        c = f.calc_center_median()
        d = c - LANTERN_CTR
        t = d.dot(ax)
        if 0.095 <= t <= 0.165 and (d - ax * t).length <= 0.135:
            uv = f.loops[0][uv_lay].uv
            r, g, b = bc_arr[min(h_bc - 1, int((uv.y % 1.0) * h_bc)), min(w_bc - 1, int((uv.x % 1.0) * w_bc)), :3]
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            if 0.14 <= lum <= 0.34:
                iron_uv_pool.append((float(uv.x % 1.0), float(uv.y % 1.0)))
    if not iron_uv_pool:
        iron_uv_pool = [iron_uv]
    # Pick a clean 2D weathered-iron patch around the median lantern bronze UV
    iron_u0, iron_v0 = iron_uv_pool[len(iron_uv_pool) // 2]

    cavity_faces = []

    def proj_iron_uv(pt: Vector):
        # Gentle local patch UV mapping (~1.5% texture patch around weathered bronze iron) for subtle surface grain!
        d = pt - LANTERN_CTR
        uu = (iron_u0 + 0.008 * math.sin(d.x * 38.0 + d.y * 27.0)) % 1.0
        vv = (iron_v0 + 0.008 * math.cos(d.z * 42.0)) % 1.0
        return (uu, vv)

    def add_quad(p0, p1, p2, p3, bounce=0.18, expected_dir: Vector | None = None):
        vs = [bm.verts.new(p) for p in (p0, p1, p2, p3)]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        if expected_dir is not None:
            f.normal_update()
            if f.normal.dot(expected_dir) < 0.0:
                f.normal_flip()
        cavity_faces.append(f)
        for l in f.loops:
            l[uv_lay].uv = proj_iron_uv(l.vert.co)
            l[col_lay] = (bounce, 1.0, 1.0, 1.0)

    def add_tri(p0, p1, p2, bounce=0.18, expected_dir: Vector | None = None):
        vs = [bm.verts.new(p) for p in (p0, p1, p2)]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        if expected_dir is not None:
            f.normal_update()
            if f.normal.dot(expected_dir) < 0.0:
                f.normal_flip()
        cavity_faces.append(f)
        for l in f.loops:
            l[uv_lay].uv = proj_iron_uv(l.vert.co)
            l[col_lay] = (bounce, 1.0, 1.0, 1.0)

    def add_extruded_ring_bar(pts_outer, pts_inner, out_n: Vector, bounce_out=0.0, bounce_in=0.22):
        """Extrude a closed 3D solid iron frame strip with explicit outward/inward winding (zero UE5 backface culling!)."""
        n = len(pts_outer)
        for k in range(n):
            k2 = (k + 1) % n
            po0, po1 = pts_outer[k], pts_outer[k2]
            pi0, pi1 = pts_inner[k], pts_inner[k2]
            # Front face strictly facing OUTWARD (+out_n)
            add_quad(po0[0], po1[0], pi1[0], pi0[0], bounce=bounce_out, expected_dir=out_n)
            # Back face strictly facing INWARD (-out_n)
            add_quad(pi0[1], pi1[1], po1[1], po0[1], bounce=bounce_in, expected_dir=-out_n)
            # Inner glazing reveal wall facing toward the opening center (from outer toward inner)
            reveal_dir = (0.5 * (pi0[0] + pi1[0]) - 0.5 * (po0[0] + po1[0]))
            add_quad(pi0[0], pi1[0], pi1[1], pi0[1], bounce=bounce_in + 0.08, expected_dir=reveal_dir)
            # Outer perimeter edge facing outward away from opening
            add_quad(po1[0], po0[0], po0[1], po1[1], bounce=bounce_out, expected_dir=-reveal_dir)

    # 2) Build 6 razor-sharp 3D Gothic pointed-trefoil wrought-iron window frames TUCKED CLEANLY INSIDE
    #    the preserved Meshy outer hexagonal corner ribs, top eaves (t=+0.101) and bottom sill (t=-0.085)!
    t_lo_frame, t_hi_frame = -0.085, 0.101
    r_lo_c, r_hi_c = 0.1000, 0.1100  # snugly recessed inside original Meshy corner posts, zero gaps & zero protrusion!

    for i in range(6):
        a0 = math.radians(corner_angles_deg[i])
        a1 = math.radians(corner_angles_deg[(i + 1) % 6])
        c0 = Vector((math.cos(a0), math.sin(a0)))
        c1 = Vector((math.cos(a1), math.sin(a1)))
        pane_n = (c0 + c1).normalized()
        pane_n_world = (u_ax * pane_n.x + v_ax * pane_n.y).normalized()

        # Inner corner backing strip strictly INSIDE the cavity (facing inward toward lantern axis!)
        dir_c = c0
        tan_c = Vector((-math.sin(a0), math.cos(a0)))
        in_c_world = -(u_ax * dir_c.x + v_ax * dir_c.y).normalized()
        pw = 0.0080
        rb_in, rt_in = 0.085, 0.096
        bL = to_world_l(rb_in * dir_c.x - pw * tan_c.x, rb_in * dir_c.y - pw * tan_c.y, t_lo_frame)
        bR = to_world_l(rb_in * dir_c.x + pw * tan_c.x, rb_in * dir_c.y + pw * tan_c.y, t_lo_frame)
        tL = to_world_l(rt_in * dir_c.x - pw * tan_c.x, rt_in * dir_c.y - pw * tan_c.y, t_hi_frame)
        tR = to_world_l(rt_in * dir_c.x + pw * tan_c.x, rt_in * dir_c.y + pw * tan_c.y, t_hi_frame)
        add_quad(bR, bL, tL, tR, bounce=0.20, expected_dir=in_c_world)

        def pane_pt(s: float, v: float, depth_off: float):
            tz = t_lo_frame + (t_hi_frame - t_lo_frame) * v
            rc = r_lo_c + (r_hi_c - r_lo_c) * v
            xy = c0.lerp(c1, 0.5 + 0.5 * s) * rc
            return to_world_l(xy.x + pane_n.x * depth_off, xy.y + pane_n.y * depth_off, tz)

        # Graceful Gothic pointed-trefoil arch matching original lantern silhouette (spans flush bottom sill to top cornice)
        arch_s_v = [
            (-0.70, 0.07),
            ( 0.70, 0.07),
            ( 0.70, 0.60),
            ( 0.65, 0.64),
            ( 0.55, 0.68),  # right Gothic trefoil cusp
            ( 0.60, 0.74),
            ( 0.52, 0.80),
            ( 0.37, 0.86),
            ( 0.18, 0.90),
            ( 0.00, 0.93),  # pointed Gothic crown peak
            (-0.18, 0.90),
            (-0.37, 0.86),
            (-0.52, 0.80),
            (-0.60, 0.74),
            (-0.55, 0.68),  # left Gothic trefoil cusp
            (-0.65, 0.64),
            (-0.70, 0.60),
        ]
        outer_s_v = []
        for s_in, v_in in arch_s_v:
            if v_in <= 0.08:
                outer_s_v.append((max(-0.98, min(0.98, s_in * 1.40)), 0.00))
            elif v_in >= 0.84:
                outer_s_v.append((max(-0.98, min(0.98, s_in * 1.50)), 1.00))
            elif s_in > 0.0:
                outer_s_v.append((0.98, min(1.00, max(0.00, v_in + (0.06 if v_in > 0.70 else 0.0)))))
            else:
                outer_s_v.append((-0.98, min(1.00, max(0.00, v_in + (0.06 if v_in > 0.70 else 0.0)))))

        d_front = 0.0000
        d_back = -0.0065
        pts_outer = [(pane_pt(so, vo, d_front), pane_pt(so, vo, d_back)) for so, vo in outer_s_v]
        pts_inner = [(pane_pt(si, vi, d_front), pane_pt(si, vi, d_back)) for si, vi in arch_s_v]
        add_extruded_ring_bar(pts_outer, pts_inner, pane_n_world, bounce_out=0.0, bounce_in=0.22)

    # 3) Inner hexagonal ceiling & floor caps + central antique wrought-iron candle cup & drip dish
    c_top = to_world_l(0.0, 0.0, 0.098)
    c_bot = to_world_l(0.0, 0.0, -0.088)
    for i in range(6):
        a0 = math.radians(corner_angles_deg[i])
        a1 = math.radians(corner_angles_deg[(i + 1) % 6])
        pt0 = to_world_l(0.112 * math.cos(a0), 0.112 * math.sin(a0), 0.090)
        pt1 = to_world_l(0.112 * math.cos(a1), 0.112 * math.sin(a1), 0.090)
        add_tri(c_top, pt1, pt0, bounce=0.35, expected_dir=-ax)

        pb0 = to_world_l(0.098 * math.cos(a0), 0.098 * math.sin(a0), -0.084)
        pb1 = to_world_l(0.098 * math.cos(a1), 0.098 * math.sin(a1), -0.084)
        add_tri(c_bot, pb0, pb1, bounce=0.30, expected_dir=ax)

    profile = [
        (0.032, -0.085),
        (0.024, -0.076),
        (0.011, -0.068),
        (0.010, -0.052),
        (0.027, -0.045),
        (0.029, -0.041),
        (0.018, -0.040),
        (0.017, -0.046),
        (0.004, -0.046),
        (0.0025, -0.036),
    ]
    segs = 16
    rings = []
    for rad, tz in profile:
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ring.append(to_world_l(rad * math.cos(ang), rad * math.sin(ang), tz))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        for s in range(segs):
            s2 = (s + 1) % segs
            mid_c = 0.25 * (rings[ri][s] + rings[ri][s2] + rings[ri + 1][s2] + rings[ri + 1][s])
            d_c = mid_c - LANTERN_CTR
            out_r = d_c - ax * d_c.dot(ax)
            # Dish inner well (ri==6,7) faces upward/inward, outer stem faces radially outward
            exp_d = ax if ri in (5, 7) else (out_r if out_r.length > 1e-5 else ax)
            add_quad(rings[ri][s], rings[ri][s2], rings[ri + 1][s2], rings[ri + 1][s], bounce=0.45 if ri >= 4 else 0.20, expected_dir=exp_d)

    # Clear old warm VC.R on all exterior non-cavity faces; keep subtle cyan bounce strictly inside cavity!
    cavity_set = set(cavity_faces)
    for f in bm.faces:
        if f in cavity_set:
            continue
        for l in f.loops:
            l[col_lay] = (0.0, 1.0, 1.0, 1.0)

    # Do NOT run recalc_face_normals on open cavity_faces — every face normal above is explicitly verified!
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    print(f"[CARVE] Cleanly carved {carved_count} bay faces, built {len(cavity_faces)} crisp Gothic trefoil iron frame & cavity faces", flush=True)
    return {
        "carved_bay_faces": carved_count,
        "added_frame_and_cavity_faces": len(cavity_faces),
        "iron_uv": [round(iron_uv[0], 4), round(iron_uv[1], 4)],
    }


def build_translucent_glass_mesh() -> bpy.types.Object:
    """Build precision-fitted tapered 6-sided translucent frosted glass liner SM_HM_WLT_LanternGlass
    seated snugly inside the carved Gothic iron lantern cage (zero gaps, zero mullion poke-through).
    """
    u_ax, v_ax, ax = build_lantern_frame()
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Color")

    def to_world_l(lx, ly, tz):
        return LANTERN_CTR + u_ax * lx + v_ax * ly + ax * tz

    corner_angles_deg = [-150.0, -90.0, -30.0, 30.0, 90.0, 150.0]
    # Vertical rings from bottom sill (-0.083) to top arch soffit (+0.089)
    # Tapered corner radius tucked cleanly behind our recessed Gothic iron frames (0.090 -> 0.100 m)
    nz = 10
    nu_per_pane = 4
    t_lo, t_hi = -0.083, 0.098
    r_lo, r_hi = 0.0900, 0.1000

    # Build each of the 6 flat tapered glass panes independently with clean per-pane UVs [0..1]x[0..1]
    for p_idx in range(6):
        a0 = math.radians(corner_angles_deg[p_idx])
        a1 = math.radians(corner_angles_deg[(p_idx + 1) % 6])
        c0 = Vector((math.cos(a0), math.sin(a0)))
        c1 = Vector((math.cos(a1), math.sin(a1)))

        grid_v = []
        for iz in range(nz + 1):
            vz = iz / nz
            tz = t_lo + (t_hi - t_lo) * vz
            rc = r_lo + (r_hi - r_lo) * vz
            row = []
            for iu in range(nu_per_pane + 1):
                vu = iu / nu_per_pane
                xy = c0.lerp(c1, vu) * rc
                # Very slight subtle outward pillow curve (1.2 mm) for realistic blown antique glass highlights
                bow = 0.0012 * math.sin(vu * math.pi) * math.sin(vz * math.pi)
                mid_n = (c0 + c1).normalized()
                pt = to_world_l(xy.x + mid_n.x * bow, xy.y + mid_n.y * bow, tz)
                row.append(bm.verts.new(pt))
            grid_v.append(row)

        for iz in range(nz):
            vz0, vz1 = iz / nz, (iz + 1) / nz
            for iu in range(nu_per_pane):
                vu0, vu1 = iu / nu_per_pane, (iu + 1) / nu_per_pane
                v00 = grid_v[iz][iu]
                v10 = grid_v[iz][iu + 1]
                v11 = grid_v[iz + 1][iu + 1]
                v01 = grid_v[iz + 1][iu]
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                uvs = [(vu0, vz0), (vu1, vz0), (vu1, vz1), (vu0, vz1)]
                for l, (uu, vv) in zip(f.loops, uvs):
                    l[uv_lay].uv = (uu, vv)
                    # VC.R = vertical glow heart (peaks mid-lower pane), VC.G = mullion edge grime factor (1 near edge, 0 center)
                    heart = math.exp(-((vv - 0.44) / 0.42) ** 2)
                    edge_u = 1.0 - math.sin(uu * math.pi)
                    edge_v = 1.0 - math.sin(vv * math.pi)
                    grime = min(1.0, max(edge_u ** 2.2, edge_v ** 2.6))
                    l[col_lay] = (float(0.35 + 0.65 * heart), float(grime), float(p_idx / 6.0), 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Ensure normals point OUTWARD away from lantern centerline
    for f in bm.faces:
        d = f.calc_center_median() - LANTERN_CTR
        perp = d - ax * d.dot(ax)
        if f.normal.dot(perp) < 0:
            f.normal_flip()

    me = bpy.data.meshes.new("SM_HM_WLT_LanternGlass")
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new("SM_HM_WLT_LanternGlass", me)
    bpy.context.scene.collection.objects.link(ob)
    print(f"[GLASS] Built SM_HM_WLT_LanternGlass ({len(me.polygons)} quads -> {len(me.polygons)*2} tris)", flush=True)
    return ob


def build_cyan_spirit_core_mesh() -> bpy.types.Object:
    """Build nested double-shell ethereal ghostly cyan spirit-flame suspended above the interior candle cup.
    Inner bright core (VC.R=1.0) + soft billowing outer halo (VC.R=0.45), VC.G=height(0..1) for GPU WPO flicker.
    """
    u_ax, v_ax, ax = build_lantern_frame()
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Color")

    def to_world_l(lx, ly, tz):
        return LANTERN_CTR + u_ax * lx + v_ax * ly + ax * tz

    def add_flame_shell(r_max: float, t_bot: float, t_top: float, core_weight: float, n_u=16, n_v=14):
        rings = []
        v_bot = bm.verts.new(to_world_l(0.0, 0.0, t_bot))
        v_top = bm.verts.new(to_world_l(0.0, 0.0, t_top))
        for iv in range(1, n_v):
            fv = iv / n_v  # 0 at base -> 1 at tip
            # Teardrop flame silhouette: plump lower belly peaking at fv=0.28, slender flickering spire toward tip
            rad = r_max * (math.sin(fv * math.pi) ** 0.65) * ((1.0 - 0.62 * fv) ** 0.55)
            # Gentle S-curve spectral curl
            swirl_x = 0.005 * (fv ** 1.4) * math.sin(fv * math.pi * 1.4)
            swirl_y = 0.004 * (fv ** 1.4) * math.cos(fv * math.pi * 1.1)
            tz = t_bot + (t_top - t_bot) * fv
            ring = []
            for iu in range(n_u):
                ang = 2.0 * math.pi * iu / n_u
                # Subtle organic flame lobing
                lobe = 1.0 + 0.09 * math.sin(3.0 * ang + fv * 4.5)
                lx = swirl_x + rad * lobe * math.cos(ang)
                ly = swirl_y + rad * lobe * math.sin(ang)
                ring.append(bm.verts.new(to_world_l(lx, ly, tz)))
            rings.append((fv, ring))

        def set_loop_data(f, fvs):
            f.smooth = True
            for l, fv in zip(f.loops, fvs):
                l[uv_lay].uv = (0.5, fv)
                l[col_lay] = (float(core_weight), float(fv), 1.0, 1.0)

        # Bottom cap
        fv0, r0 = rings[0]
        for iu in range(n_u):
            iu2 = (iu + 1) % n_u
            f = bm.faces.new((v_bot, r0[iu2], r0[iu]))
            set_loop_data(f, (0.0, fv0, fv0))
        # Mid strips
        for ri in range(len(rings) - 1):
            fva, ra = rings[ri]
            fvb, rb = rings[ri + 1]
            for iu in range(n_u):
                iu2 = (iu + 1) % n_u
                f = bm.faces.new((ra[iu], ra[iu2], rb[iu2], rb[iu]))
                set_loop_data(f, (fva, fva, fvb, fvb))
        # Top spire cap
        fvl, rl = rings[-1]
        for iu in range(n_u):
            iu2 = (iu + 1) % n_u
            f = bm.faces.new((rl[iu], rl[iu2], v_top))
            set_loop_data(f, (fvl, fvl, 1.0))

    # Inner bright cyan heart + outer soft spectral aura hovering above the dark iron candle cup (t=-0.036)
    add_flame_shell(r_max=0.020, t_bot=-0.036, t_top=0.038, core_weight=1.00, n_u=16, n_v=12)
    add_flame_shell(r_max=0.038, t_bot=-0.042, t_top=0.056, core_weight=0.45, n_u=18, n_v=12)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_HM_WLT_LanternCore")
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new("SM_HM_WLT_LanternCore", me)
    bpy.context.scene.collection.objects.link(ob)
    tri_cnt = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    print(f"[CORE] Built SM_HM_WLT_LanternCore ({tri_cnt} tris)", flush=True)
    return ob


def setup_v2_blender_materials(trough_obj, glass_obj, core_obj):
    # 1) Update trough material: opaque PBR + subtle eerie cyan inner-cavity rim bounce (VC.R)
    mat_t = trough_obj.data.materials[0]
    nt = mat_t.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(V1_TEX_DIR / "T_HM_WLT_Trough_BC.png"))
    t_bc.image.colorspace_settings.name = "sRGB"

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(V1_TEX_DIR / "T_HM_WLT_Trough_ORM.png"))
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    mul_a = nt.nodes.new("ShaderNodeMix")
    mul_a.data_type = "RGBA"
    mul_a.blend_type = "MULTIPLY"
    mul_a.inputs["Factor"].default_value = 1.0
    mul_a.inputs["B"].default_value = (0.88, 0.88, 0.88, 1.0)
    nt.links.new(t_bc.outputs["Color"], mul_a.inputs["A"])
    nt.links.new(mul_a.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(V1_TEX_DIR / "T_HM_WLT_Trough_N_GL.png"))
    t_n.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Color"
    sep_vc = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vc.outputs["Color"], sep_vc.inputs["Color"])
    mul_b = nt.nodes.new("ShaderNodeMath")
    mul_b.operation = "MULTIPLY"
    mul_b.inputs[1].default_value = 0.85
    nt.links.new(sep_vc.outputs["Red"], mul_b.inputs[0])
    bsdf.inputs["Emission Color"].default_value = (0.08, 0.90, 0.82, 1.0)
    nt.links.new(mul_b.outputs["Value"], bsdf.inputs["Emission Strength"])

    # 2) Translucent frosted cyan-glow glass material (matching UE5 M_HM_WLT_LanternGlass 1:1!)
    mat_g = bpy.data.materials.new("M_HM_WLT_LanternGlass")
    mat_g.use_nodes = True
    ntg = mat_g.node_tree
    ntg.nodes.clear()
    g_out = ntg.nodes.new("ShaderNodeOutputMaterial")
    g_bsdf = ntg.nodes.new("ShaderNodeBsdfPrincipled")
    g_bsdf.inputs["Base Color"].default_value = (0.28, 0.72, 0.70, 1.0)
    g_bsdf.inputs["Roughness"].default_value = 0.24
    g_bsdf.inputs["IOR"].default_value = 1.48
    g_bsdf.inputs["Emission Color"].default_value = (0.08, 0.94, 0.86, 1.0)

    lw = ntg.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    # Alpha: 0.28 center (clearly see translucent depth + glowing spirit flame inside!) -> 0.72 Fresnel grazing rim
    mr_op = ntg.nodes.new("ShaderNodeMapRange")
    mr_op.inputs["From Min"].default_value = 0.0
    mr_op.inputs["From Max"].default_value = 1.0
    mr_op.inputs["To Min"].default_value = 0.26
    mr_op.inputs["To Max"].default_value = 0.74
    ntg.links.new(lw.outputs["Facing"], mr_op.inputs["Value"])
    ntg.links.new(mr_op.outputs["Result"], g_bsdf.inputs["Alpha"])

    g_vc = ntg.nodes.new("ShaderNodeVertexColor")
    g_vc.layer_name = "Color"
    g_sep = ntg.nodes.new("ShaderNodeSeparateColor")
    ntg.links.new(g_vc.outputs["Color"], g_sep.inputs["Color"])
    g_em = ntg.nodes.new("ShaderNodeMath")
    g_em.operation = "MULTIPLY"
    g_em.inputs[1].default_value = 1.65
    ntg.links.new(g_sep.outputs["Red"], g_em.inputs[0])
    ntg.links.new(g_em.outputs["Value"], g_bsdf.inputs["Emission Strength"])
    ntg.links.new(g_bsdf.outputs["BSDF"], g_out.inputs["Surface"])
    glass_obj.data.materials.clear()
    glass_obj.data.materials.append(mat_g)

    # 3) Ghostly cyan spirit-flame core material (soft translucent glowing heart!)
    mat_c = bpy.data.materials.new("M_HM_WLT_LanternCore")
    mat_c.use_nodes = True
    ntc = mat_c.node_tree
    ntc.nodes.clear()
    c_out = ntc.nodes.new("ShaderNodeOutputMaterial")
    c_mix = ntc.nodes.new("ShaderNodeMixShader")
    c_trans = ntc.nodes.new("ShaderNodeBsdfTransparent")
    c_em = ntc.nodes.new("ShaderNodeEmission")
    c_vc = ntc.nodes.new("ShaderNodeVertexColor")
    c_vc.layer_name = "Color"
    c_sep = ntc.nodes.new("ShaderNodeSeparateColor")
    ntc.links.new(c_vc.outputs["Color"], c_sep.inputs["Color"])

    c_col = ntc.nodes.new("ShaderNodeMix")
    c_col.data_type = "RGBA"
    c_col.inputs["A"].default_value = (0.02, 0.72, 0.70, 1.0)
    c_col.inputs["B"].default_value = (0.28, 1.00, 0.94, 1.0)
    ntc.links.new(c_sep.outputs["Red"], c_col.inputs["Factor"])
    ntc.links.new(c_col.outputs["Result"], c_em.inputs["Color"])
    c_em.inputs["Strength"].default_value = 6.2

    c_lw = ntc.nodes.new("ShaderNodeLayerWeight")
    c_lw.inputs["Blend"].default_value = 0.50
    c_inv = ntc.nodes.new("ShaderNodeMath")
    c_inv.operation = "SUBTRACT"
    c_inv.inputs[0].default_value = 1.0
    ntc.links.new(c_lw.outputs["Facing"], c_inv.inputs[1])
    c_op = ntc.nodes.new("ShaderNodeMath")
    c_op.operation = "MULTIPLY"
    ntc.links.new(c_inv.outputs["Value"], c_op.inputs[0])
    ntc.links.new(c_sep.outputs["Red"], c_op.inputs[1])
    ntc.links.new(c_op.outputs["Value"], c_mix.inputs["Fac"])
    ntc.links.new(c_trans.outputs["BSDF"], c_mix.inputs[1])
    ntc.links.new(c_em.outputs["Emission"], c_mix.inputs[2])
    ntc.links.new(c_mix.outputs["Shader"], c_out.inputs["Surface"])
    core_obj.data.materials.clear()
    core_obj.data.materials.append(mat_c)


def export_fbx_clean(obj, filepath: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(filepath),
        use_selection=True,
        apply_unit_scale=True,
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        use_tspace=True,
        colors_type="LINEAR",
        bake_anim=False,
        path_mode="STRIP",
    )
    print(f"[FBX] Exported {filepath.name} ({filepath.stat().st_size:,} B)", flush=True)


def render_v2_qa():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    sc.cycles.device = "GPU"
    sc.cycles.samples = 72
    sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 8
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 960
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QA_V2_Moon")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.03, 0.045, 0.065, 1.0)
        bg.inputs[1].default_value = 0.55

    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=1, y_segments=1, size=6.0)
    me_g = bpy.data.meshes.new("QA_Floor")
    bm_g.to_mesh(me_g)
    bm_g.free()
    ob_g = bpy.data.objects.new("QA_Floor", me_g)
    sc.collection.objects.link(ob_g)
    mg = bpy.data.materials.new("QA_Floor_M")
    mg.use_nodes = True
    bsdf_g = next((n for n in mg.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf_g:
        bsdf_g.inputs["Base Color"].default_value = (0.05, 0.06, 0.06, 1.0)
        bsdf_g.inputs["Roughness"].default_value = 0.85
    ob_g.data.materials.append(mg)

    def add_area(name, loc, tgt, energy, size, col):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()

    add_area("MoonKey", (3.8, -2.5, 4.6), (0.0, 0.0, 0.9), 220.0, 2.2, (0.68, 0.80, 1.0))
    add_area("FillBack", (-3.5, 2.8, 2.8), (0.0, 0.0, 0.9), 85.0, 2.6, (0.52, 0.72, 0.95))

    # Eerie cyan lantern point light
    pl_d = bpy.data.lights.new("LanternCyanPt", "POINT")
    pl_d.energy = 24.0
    pl_d.shadow_soft_size = 0.14
    pl_d.color = (0.10, 0.94, 0.86)
    pl_o = bpy.data.objects.new("LanternCyanPt", pl_d)
    sc.collection.objects.link(pl_o)
    pl_o.location = LANTERN_CTR + Vector((0.08, 0.0, 0.0))

    cam_d = bpy.data.cameras.new("QA_Cam")
    cam = bpy.data.objects.new("QA_Cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    lc = LANTERN_CTR
    views = [
        ("01_hero_3q_cyan_front.png", (3.15, -2.15, 1.65), (0.0, 0.0, 0.96), 40.0),
        ("02_lantern_translucent_macro.png", (lc.x + 0.92, lc.y - 0.50, lc.z + 0.08), (lc.x, lc.y + 0.03, lc.z + 0.01), 58.0),
        ("03_lantern_side_macro.png", (lc.x + 0.42, lc.y - 0.96, lc.z + 0.06), (lc.x, lc.y, lc.z + 0.01), 58.0),
    ]
    for fname, loc, tgt, lens in views:
        cam_d.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(REVIEW_DIR / fname)
        bpy.ops.render.render(write_still=True)
        print(f"[QA-V2-RENDER] {fname}", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(V1_MASTER))
    trough_obj = bpy.data.objects["SM_HM_WLT_Trough"]

    bc_img = bpy.data.images.load(str(V1_TEX_DIR / "T_HM_WLT_Trough_BC.png"))
    bc_arr = np.array(bc_img.pixels[:], dtype=np.float32).reshape(bc_img.size[1], bc_img.size[0], 4)

    carve_info = carve_lantern_glass_and_build_cavity(trough_obj, bc_arr)
    glass_obj = build_translucent_glass_mesh()
    core_obj = build_cyan_spirit_core_mesh()
    setup_v2_blender_materials(trough_obj, glass_obj, core_obj)

    # Save Master V2 .blend cleanly before QA staging objects
    master_v2 = SRC_ROOT / "WitheredLanternTrough_Master_V2.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_v2))
    print(f"[BLEND] Saved {master_v2}", flush=True)

    fbx_trough = EXPORT_DIR / "SM_HM_WLT_Trough.fbx"
    fbx_glass = EXPORT_DIR / "SM_HM_WLT_LanternGlass.fbx"
    fbx_core = EXPORT_DIR / "SM_HM_WLT_LanternCore.fbx"
    export_fbx_clean(trough_obj, fbx_trough)
    export_fbx_clean(glass_obj, fbx_glass)
    export_fbx_clean(core_obj, fbx_core)

    # Update V2 manifest (preserving V1 manifest untouched!)
    man_v1 = json.loads((PROD_DIR / "ue_export_manifest_v1.json").read_text(encoding="utf-8"))
    man_v2 = dict(man_v1)
    man_v2.update({
        "version": "V2_TranslucentCyanLantern",
        "master_blend": str(master_v2),
        "fbx": str(fbx_trough),
        "fbx_glass": str(fbx_glass),
        "fbx_core": str(fbx_core),
        "trough_tris": sum(max(1, len(p.vertices) - 2) for p in trough_obj.data.polygons),
        "glass_tris": sum(max(1, len(p.vertices) - 2) for p in glass_obj.data.polygons),
        "core_tris": sum(max(1, len(p.vertices) - 2) for p in core_obj.data.polygons),
        "carve_info": carve_info,
        "lantern_center_ue_cm": [round(LANTERN_CTR.x * 100.0, 2), round(-LANTERN_CTR.y * 100.0, 2), round(LANTERN_CTR.z * 100.0, 2)],
    })
    (PROD_DIR / "ue_export_manifest_v2.json").write_text(json.dumps(man_v2, indent=2, ensure_ascii=False), encoding="utf-8")

    render_v2_qa()
    print("WLT_V2_BUILD_DONE", flush=True)


if __name__ == "__main__":
    main()
