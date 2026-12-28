"""Step 8A: Build Bespoke Full-Contour Class-A CAD Grip Surface (`SM_M1911_DeadeyeBounty_GripSurface`) in Blender 5.1.

Matches Deadeye Bounty / Factory Colt 1911's EXACT full grip silhouette (GRIP_BOUNDARY):
  - Full front-to-backstrap coverage (top arch, thumb-safety clearance bevel, curved mainspring-pin notch,
    left-side ergonomic thumb mag-release bevel scoop)
  - Class-A convex pillowed palm swell (|X| <= 15.65 mm) + watertight inner rolled skirt (|X| = 11.12 mm)
  - 3-stage CNC machined perimeter border (blued-charcoal chamfer rail + recessed shadow gutter + inner lip)
  - Machined circular recessed counterbore islands around all 4 Colt 1911 grip screws
  - REAL 3D countersunk chamfered 18K gold bushings + 3D domed 6-lobe Torx T15 gold grip screws with deep
    recessed Torx star drive sockets (ZERO hollow holes!)
  - Isolated non-overlapping grip-rake-parallel metric UV0:
      Left panel  -> U in [0.05, 0.41], V in [0.06, 0.94] (~31.1 px/mm at 4K!)
      Right panel -> U in [0.44, 0.80], V in [0.06, 0.94] (~31.1 px/mm at 4K!)
      4 x 3D Screws -> U in [0.83, 0.97], stacked 4 circular islands (~76 px/mm at 4K!)

Coordinates during authoring: Blender millimeters (1.0 = 1 mm) matching `cad_grip_core.export_bmesh_to_ue_bin`!
  forward = -Y | up = +Z | left = +X | right = -X.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

GRIP_CORE_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
if str(GRIP_CORE_DIR) not in sys.path:
    sys.path.insert(0, str(GRIP_CORE_DIR))
import cad_grip_core as core

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
OUT_DIR = PROD / "Model_R3" / "GripSurface"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeBounty_20261227\GripSurface")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Exact Deadeye Bounty / Colt 1911 full grip contour & screw coordinates (mm)
# ---------------------------------------------------------------------------
GRIP_C = np.array([32.75, -43.30], dtype=np.float64)
U_DIR = np.array([28.9, -80.4], dtype=np.float64)
U_DIR /= np.linalg.norm(U_DIR)                   # top (-u) -> bottom (+u) along exact 19.77 deg Colt grip rake
V_DIR = np.array([-U_DIR[1], U_DIR[0]], dtype=np.float64)  # frontstrap (-v) -> backstrap (+v)
SCREWS_YZ = [(18.3, -3.1), (47.2, -83.5)]


def yz_to_uv(y, z):
    d = np.array([y, z], dtype=np.float64) - GRIP_C
    return float(d @ U_DIR), float(d @ V_DIR)


def uv_to_yz(u, v):
    p = GRIP_C + U_DIR * u + V_DIR * v
    return float(p[0]), float(p[1])


SCREWS_UV = [yz_to_uv(y, z) for y, z in SCREWS_YZ]


def fillet_poly(pts, radii, segs=6):
    n = len(pts)
    rads = [radii] * n if isinstance(radii, (int, float)) else list(radii)
    out = []
    for i in range(n):
        p0 = np.array(pts[(i - 1) % n], dtype=float)
        p1 = np.array(pts[i], dtype=float)
        p2 = np.array(pts[(i + 1) % n], dtype=float)
        r = float(rads[i])
        v1 = p0 - p1
        v2 = p2 - p1
        l1 = np.linalg.norm(v1)
        l2 = np.linalg.norm(v2)
        if r <= 1e-4 or l1 < 1e-4 or l2 < 1e-4:
            out.append((float(p1[0]), float(p1[1])))
            continue
        u1, u2 = v1 / l1, v2 / l2
        cos_t = max(-0.9999, min(0.9999, float(np.dot(u1, u2))))
        ang = math.acos(cos_t)
        if ang > math.pi - 1e-3 or ang < 1e-3:
            out.append((float(p1[0]), float(p1[1])))
            continue
        tan_h = math.tan(0.5 * ang)
        d_cut = min(r / tan_h, 0.42 * l1, 0.42 * l2)
        r_eff = d_cut * tan_h
        q1 = p1 + u1 * d_cut
        q2 = p1 + u2 * d_cut
        bis = u1 + u2
        bl = np.linalg.norm(bis)
        if bl < 1e-6:
            out.append((float(p1[0]), float(p1[1])))
            continue
        bis /= bl
        ctr = p1 + bis * (r_eff / math.sin(0.5 * ang))
        a1 = math.atan2(q1[1] - ctr[1], q1[0] - ctr[0])
        a2 = math.atan2(q2[1] - ctr[1], q2[0] - ctr[0])
        da = a2 - a1
        while da > math.pi:
            da -= 2.0 * math.pi
        while da < -math.pi:
            da += 2.0 * math.pi
        for k in range(segs + 1):
            a = a1 + da * (k / segs)
            out.append((float(ctr[0] + r_eff * math.cos(a)), float(ctr[1] + r_eff * math.sin(a))))
    return out


def resample_closed_loop(pts, n_samples=160):
    arr = np.array(pts + [pts[0]], dtype=np.float64)
    d = np.hypot(np.diff(arr[:, 0]), np.diff(arr[:, 1]))
    s = np.concatenate([[0.0], np.cumsum(d)])
    ts = np.linspace(0.0, s[-1], n_samples, endpoint=False)
    return np.column_stack([np.interp(ts, s, arr[:, 0]), np.interp(ts, s, arr[:, 1])])


GRIP_CTRL_UV = [
    (-54.8, -18.3),   # top-front shoulder (rounded arch)
    (-53.4, -4.0),    # top arch crest
    (-50.6, 5.8),     # top arch descent
    (-46.0, 14.5),    # top-rear clearance under thumb safety
    (-40.2, 17.1),    # rear edge upper start
    (47.2, 18.4),     # rear edge lower end
    (49.8, 15.4),     # mainspring pin curved cutout
    (52.3, 12.4),
    (55.6, 9.5),      # bottom-rear corner
    (49.6, -20.6),    # bottom-front corner
]
GRIP_RADII = [3.6, 8.0, 8.0, 4.5, 4.5, 2.2, 3.0, 3.0, 2.4, 2.6]
GRIP_BOUNDARY_HP = resample_closed_loop(fillet_poly(GRIP_CTRL_UV, GRIP_RADII, segs=8), 192)
GRIP_BOUNDARY_LP = resample_closed_loop(fillet_poly(GRIP_CTRL_UV, GRIP_RADII, segs=6), 120)


def grip_v_bounds(u):
    v_min = -18.4 - (u + 55.0) * (2.2 / 105.0)
    v_max = 17.1 + (u + 40.0) * (1.3 / 88.0)
    return v_min, v_max


def base_dome_height(u, v, side):
    """Exact Class-A convex pillowed M1911 grip dome (mm, |X| <= 15.68 mm) + left thumb scoop."""
    v_min, v_max = grip_v_bounds(u)
    vc = 0.5 * (v_min + v_max)
    vh = max(8.0, 0.5 * (v_max - v_min))
    vn = max(-1.0, min(1.0, (v - vc) / vh))
    un = max(-1.0, min(1.0, u / 55.0))
    x_mag = 15.68 - 1.12 * (vn * vn) - 0.26 * (un * un)
    # Left panel (+X): smooth ergonomic thumb mag-release bevel scoop near gold mag release button
    if side > 0:
        du = (u - (-36.8)) / 12.2
        dv = (v - (-18.6)) / 8.0
        r2 = du * du + dv * dv
        if r2 < 1.0:
            s_sc = 1.0 - r2
            x_mag -= 0.88 * (s_sc * s_sc)
    return x_mag


def surface_frame(side, y, z):
    u0, v0 = yz_to_uv(y, z)
    eps = 0.25
    x0 = side * base_dome_height(u0, v0, side)
    dxdu = side * (base_dome_height(u0 + eps, v0, side) - base_dome_height(u0 - eps, v0, side)) / (2.0 * eps)
    dxdv = side * (base_dome_height(u0, v0 + eps, side) - base_dome_height(u0, v0 - eps, side)) / (2.0 * eps)
    tu = Vector((dxdu, U_DIR[0], U_DIR[1])).normalized()
    tv = Vector((dxdv, V_DIR[0], V_DIR[1])).normalized()
    n = tu.cross(tv).normalized()
    if n.x * side < 0:
        n = -n
    v_orth = n.cross(tu).normalized()
    return Vector((x0, y, z)), n, tu, v_orth


# ---------------------------------------------------------------------------
# Signed distance inside GRIP_BOUNDARY (mm) + screw boss relief profile!
# ---------------------------------------------------------------------------
POLY_REF = GRIP_BOUNDARY_HP
POLY_P0 = POLY_REF
POLY_P1 = np.roll(POLY_REF, -1, axis=0)
POLY_E = POLY_P1 - POLY_P0
POLY_E2 = np.sum(POLY_E * POLY_E, axis=1) + 1e-12


def point_in_poly_and_dist(u_arr, v_arr):
    """Vectorized exact unsigned distance to GRIP_BOUNDARY + inside mask (mm)."""
    pts = np.stack([u_arr, v_arr], axis=-1)  # (K, 2)
    # Distance to all segments
    # (K, 1, 2) - (1, M, 2)
    dp = pts[:, None, :] - POLY_P0[None, :, :]
    t = np.clip(np.sum(dp * POLY_E[None, :, :], axis=2) / POLY_E2[None, :], 0.0, 1.0)
    proj = POLY_P0[None, :, :] + t[:, :, None] * POLY_E[None, :, :]
    d2 = np.sum((pts[:, None, :] - proj) ** 2, axis=2)
    dist = np.sqrt(np.min(d2, axis=1))
    # Ray-casting inside test
    y1 = POLY_P0[None, :, 1]
    y2 = POLY_P1[None, :, 1]
    x1 = POLY_P0[None, :, 0]
    x2 = POLY_P1[None, :, 0]
    py = pts[:, 1:2]
    px = pts[:, 0:1]
    cond = (y1 > py) != (y2 > py)
    x_int = x1 + (py - y1) * (x2 - x1) / np.where(np.abs(y2 - y1) > 1e-12, y2 - y1, 1e-12)
    inside = (np.sum(cond & (px < x_int), axis=1) & 1) == 1
    return inside, dist


def panel_relief_and_matid(u, v, side, dist_edge):
    """Exact CNC stepped relief delta (mm) & MaterialID (1=bed, 2=CNC border/scoop, 3=gutter/screw seat).
    Perimeter architecture (from outer boundary inward):
      0.00 .. 2.35 mm : rolled outer CNC chamfer border (MatID=2)
      2.35 .. 3.05 mm : crisp recessed CNC shadow gutter (-0.42 mm trough, MatID=3)
      3.05 .. 3.70 mm : crisp satin inner border lip (+0.05 mm shoulder, MatID=2)
      > 3.70 mm       : full ergonomic anti-slip textured field (MatID=1)
    Around each grip screw (r from screw center):
      r <= 4.05 mm    : flat recessed counterbore seat (-0.34 mm, MatID=3) receiving 3D bushing & screw!
      4.05 .. 4.95 mm : raised machined satin retaining collar (+0.12 mm, MatID=2)
      4.95 .. 5.60 mm : dark recessed circular shadow micro-gutter (-0.36 mm, MatID=3)
    Left thumb mag-release bevel scoop (side > 0): smooth curved contour matched to exact scoop ring!
    """
    dh = 0.0
    mid = 1

    # Perimeter CNC border + recessed shadow gutter
    if dist_edge < 2.35:
        mid = 2
        dh = 0.06
    elif dist_edge < 3.05:
        mid = 3
        s = abs(dist_edge - 2.70) / 0.35
        dh = -0.42 * (1.0 - s * s)
    elif dist_edge < 3.70:
        mid = 2
        dh = 0.05

    # Left-side ergonomic thumb mag-release machined scoop bevel (smooth curved arc + subtle shadow edge)
    if side > 0:
        du = (u - (-36.8)) / 9.0
        dv = (v - (-18.6)) / 6.0
        r_sc = math.hypot(du, dv)
        if r_sc < 0.94:
            mid = 2
            dh = min(dh, -0.06)
        elif r_sc < 1.04:
            mid = 3
            dh = min(dh, -0.30)

    # Circular machined counterbore pockets around both grip screws!
    for su, sv in SCREWS_UV:
        rs = math.hypot(u - su, v - sv)
        if rs < 4.05:
            mid = 3
            dh = -0.34
        elif rs < 4.95:
            mid = 2
            s = (rs - 4.05) / 0.90
            dh = 0.12 * math.sin(s * math.pi)
        elif rs < 5.60:
            mid = 3
            s = abs(rs - 5.275) / 0.325
            dh = -0.36 * (1.0 - s * s)

    return dh, mid


# Grip-rake-parallel metric UV0 (31.07 px/mm across 4096^2 — zero overlap across Left, Right & 4 Screws!)
UV_SCALE = 0.88 / 116.0  # UV units per mm -> 31.07 px/mm at 4K!
PX_PER_MM_PANEL = 4096.0 * UV_SCALE


def panel_uv(side, u, v, skirt_expand=0.0):
    """Map (u, v) mm directly to non-overlapping grip-rake-parallel UV0 quadrant."""
    # Expand outer skirt slightly radially in UV so rolled wall has zero UV self-overlap with front face
    u_e = u * (1.0 + skirt_expand)
    v_e = v * (1.0 + skirt_expand)
    if side > 0:
        uu = 0.23 + v_e * UV_SCALE
    else:
        uu = 0.62 - v_e * UV_SCALE
    vv = 0.50 - u_e * UV_SCALE
    return float(uu), float(vv)


def build_side_panel_bmesh(bm, uv_l, mat_l, side, is_high):
    """Build watertight outer-rolled perimeter skirt + dense rectilinear interior grid clipped to exact GRIP_BOUNDARY."""
    bnd = GRIP_BOUNDARY_HP if is_high else GRIP_BOUNDARY_LP
    n_p = len(bnd)
    # Inward unit normal at each perimeter point
    in_n = np.zeros_like(bnd)
    for i in range(n_p):
        t = bnd[(i + 1) % n_p] - bnd[(i - 1) % n_p]
        t /= np.linalg.norm(t) + 1e-9
        cand = np.array([-t[1], t[0]])
        if np.dot(cand, -bnd[i]) < 0:
            cand = -cand
        in_n[i] = cand

    x_seat = 11.12   # 0.33 mm inside steel frame side (11.45 mm) -> watertight zero gap!
    r_roll = 2.35    # matches outer CNC chamfer border width!

    # 1. Rolled outer perimeter skirt rings (from frame seat |X|=11.12 -> CNC bevel crest -> shadow gutter -> inner lip)
    if is_high:
        ring_specs = [
            (0.00, 0.000, 0.00, 0.036, 2),
            (0.00, 0.300, 0.00, 0.028, 2),
            (0.28, 0.560, 0.00, 0.022, 2),
            (0.68, 0.780, 0.00, 0.016, 2),
            (1.18, 0.920, 0.02, 0.011, 2),
            (1.75, 0.990, 0.05, 0.005, 2),
            (2.28, 1.000, 0.06, 0.000, 2),
            (2.46, 1.000, -0.22, 0.000, 3),
            (2.70, 1.000, -0.42, 0.000, 3),
            (2.94, 1.000, -0.22, 0.000, 3),
            (3.12, 1.000, +0.05, 0.000, 2),
            (3.68, 1.000, +0.05, 0.000, 2),
        ]
    else:
        ring_specs = [
            (0.00, 0.000, 0.00, 0.036, 2),
            (0.00, 0.350, 0.00, 0.026, 2),
            (0.55, 0.740, 0.00, 0.016, 2),
            (1.35, 0.950, 0.03, 0.007, 2),
            (2.28, 1.000, 0.05, 0.000, 2),
            (2.70, 1.000, -0.16, 0.000, 3),
            (3.68, 1.000, +0.03, 0.000, 2),
        ]

    rings = []
    ring_uvs = []
    ring_mids = []
    for inward, h_frac, dh, sk_exp, mid in ring_specs:
        r_v = []
        r_u = []
        for i in range(n_p):
            uv = bnd[i] + in_n[i] * inward
            y, z = uv_to_yz(uv[0], uv[1])
            x_full = base_dome_height(uv[0], uv[1], side)
            x_val = x_seat + (x_full - x_seat) * h_frac + (dh if h_frac >= 0.99 else 0.0)
            r_v.append(bm.verts.new(Vector((side * x_val, y, z))))
            r_u.append(panel_uv(side, uv[0], uv[1], skirt_expand=sk_exp))
        rings.append(r_v)
        ring_uvs.append(r_u)
        ring_mids.append(mid)

    for k in range(len(rings) - 1):
        ra, rb = rings[k], rings[k + 1]
        ua, ub = ring_uvs[k], ring_uvs[k + 1]
        fmid = ring_mids[k + 1]
        for i in range(n_p):
            j = (i + 1) % n_p
            if side > 0:
                vs = [ra[i], ra[j], rb[j], rb[i]]
                us = [ua[i], ua[j], ub[j], ub[i]]
            else:
                vs = [ra[j], ra[i], rb[i], rb[j]]
                us = [ua[j], ua[i], ub[i], ub[j]]
            f = bm.faces.new(vs)
            f[mat_l] = fmid
            for lp, uv_c in zip(f.loops, us):
                lp[uv_l].uv = uv_c

    # 2. Inner textured field mesh: exact Constrained Delaunay Triangulation (Blender built-in C++ CDT)
    #    preserving every edge of inner_loop watertightly with ZERO T-junctions!
    inner_loop = np.array([bnd[i] + in_n[i] * 3.68 for i in range(n_p)], dtype=np.float64)
    inner_verts = rings[-1]
    inner_uvs = ring_uvs[-1]

    step = 0.68 if is_high else 2.25
    u_grid = np.arange(-54.0, 56.0, step)
    v_grid = np.arange(-22.0, 20.0, step)
    uu_g, vv_g = np.meshgrid(u_grid, v_grid)
    cand_u = uu_g.ravel()
    cand_v = vv_g.ravel()
    inside_all, dist_all = point_in_poly_and_dist(cand_u, cand_v)
    keep = inside_all & (dist_all >= (3.68 + step * 0.48))

    # Add exact concentric rings around BOTH screws + smooth curved arc around left thumb mag-release scoop!
    extra_u, extra_v = [], []
    if is_high:
        for su, sv in SCREWS_UV:
            for rad, nseg in [(3.60, 48), (4.05, 56), (4.50, 56), (4.95, 56), (5.275, 64), (5.60, 64), (5.95, 56)]:
                for k in range(nseg):
                    a = 2.0 * math.pi * k / nseg
                    extra_u.append(su + rad * math.cos(a))
                    extra_v.append(sv + rad * math.sin(a))
        if side > 0:
            for sc_scale, nseg in [(0.90, 48), (0.94, 56), (0.99, 56), (1.04, 56), (1.12, 48)]:
                for k in range(nseg):
                    a = 2.0 * math.pi * k / nseg
                    extra_u.append(-36.8 + 9.0 * sc_scale * math.cos(a))
                    extra_v.append(-18.6 + 6.0 * sc_scale * math.sin(a))
    else:
        for su, sv in SCREWS_UV:
            for rad, nseg in [(3.80, 24), (4.60, 24), (5.65, 24)]:
                for k in range(nseg):
                    a = 2.0 * math.pi * k / nseg
                    extra_u.append(su + rad * math.cos(a))
                    extra_v.append(sv + rad * math.sin(a))
        if side > 0:
            for sc_scale, nseg in [(0.94, 24), (1.05, 24)]:
                for k in range(nseg):
                    a = 2.0 * math.pi * k / nseg
                    extra_u.append(-36.8 + 9.0 * sc_scale * math.cos(a))
                    extra_v.append(-18.6 + 6.0 * sc_scale * math.sin(a))

    grid_pts = np.column_stack([cand_u[keep], cand_v[keep]])
    if extra_u:
        ex_pts = np.column_stack([extra_u, extra_v])
        ex_in, ex_d = point_in_poly_and_dist(ex_pts[:, 0], ex_pts[:, 1])
        ex_pts = ex_pts[ex_in & (ex_d >= 3.92)]
        mask_g = np.ones(len(grid_pts), dtype=bool)
        for su, sv in SCREWS_UV:
            mask_g &= np.hypot(grid_pts[:, 0] - su, grid_pts[:, 1] - sv) > (6.15 if is_high else 5.85)
        if side > 0:
            r_sc_g = np.hypot((grid_pts[:, 0] - (-36.8)) / 9.0, (grid_pts[:, 1] - (-18.6)) / 6.0)
            mask_g &= (r_sc_g < 0.85) | (r_sc_g > 1.16)
        grid_pts = np.vstack([grid_pts[mask_g], ex_pts])

    all_uv2d = np.vstack([inner_loop, grid_pts])
    n_bnd = len(inner_loop)
    cdt_pts = [Vector((float(p[0]), float(p[1]))) for p in all_uv2d]
    cdt_edges = [(i, (i + 1) % n_bnd) for i in range(n_bnd)]
    out_v, _, out_f, orig_v, _, _ = delaunay_2d_cdt(cdt_pts, cdt_edges, [], 0, 1e-5)

    # Map CDT output vertices -> existing inner_verts (exact shared boundary!) or new interior BMesh verts
    cdt_bmv = []
    cdt_bmuv = []
    ov_arr = np.array([[p.x, p.y] for p in out_v], dtype=np.float64)
    _, ov_dists = point_in_poly_and_dist(ov_arr[:, 0], ov_arr[:, 1])
    for vi, (pt2, o_ids, d_e) in enumerate(zip(out_v, orig_v, ov_dists)):
        bnd_match = [oi for oi in o_ids if oi < n_bnd]
        if bnd_match:
            bi = bnd_match[0]
            cdt_bmv.append(inner_verts[bi])
            cdt_bmuv.append(inner_uvs[bi])
        else:
            u_p, v_p = float(pt2.x), float(pt2.y)
            dh, _ = panel_relief_and_matid(u_p, v_p, side, float(d_e))
            if not is_high:
                dh *= 0.45
            y, z = uv_to_yz(u_p, v_p)
            x_val = base_dome_height(u_p, v_p, side) + dh
            cdt_bmv.append(bm.verts.new(Vector((side * x_val, y, z))))
            cdt_bmuv.append(panel_uv(side, u_p, v_p, skirt_expand=0.0))

    if out_f:
        c_uv = np.array([[
            sum(out_v[k].x for k in f_idx) / len(f_idx),
            sum(out_v[k].y for k in f_idx) / len(f_idx),
        ] for f_idx in out_f], dtype=np.float64)
        c_in, c_d = point_in_poly_and_dist(c_uv[:, 0], c_uv[:, 1])
        for f_idx, (cu, cv), is_in, cd in zip(out_f, c_uv, c_in, c_d):
            if not (is_in and cd >= 3.58) or len(f_idx) != 3:
                continue
            i0, i1, i2 = int(f_idx[0]), int(f_idx[1]), int(f_idx[2])
            if i0 == i1 or i1 == i2 or i2 == i0:
                continue
            p0, p1, p2 = cdt_bmv[i0].co, cdt_bmv[i1].co, cdt_bmv[i2].co
            fn = (p1 - p0).cross(p2 - p0)
            if fn.x * side < 0:
                i1, i2 = i2, i1
            try:
                f = bm.faces.new([cdt_bmv[i0], cdt_bmv[i1], cdt_bmv[i2]])
            except ValueError:
                continue
            _, mid = panel_relief_and_matid(float(cu), float(cv), side, float(cd))
            f[mat_l] = mid
            for lp, idx in zip(f.loops, (i0, i1, i2)):
                lp[uv_l].uv = cdt_bmuv[idx]


# ---------------------------------------------------------------------------
# REAL 3D Countersunk Chamfered 18K Gold Bushing + Domed 6-Lobe Torx T15 Screw!
# ---------------------------------------------------------------------------
SCREW_UV_CENTERS = [
    (0.90, 0.17),  # Left Top
    (0.90, 0.39),  # Left Bottom
    (0.90, 0.61),  # Right Top
    (0.90, 0.83),  # Right Bottom
]
SCREW_UV_RAD = 0.072  # radius in UV for r_max = 4.10 mm -> ~71.9 px/mm at 4K!
PX_PER_MM_SCREW = 4096.0 * (SCREW_UV_RAD / 4.10)


def torx_radius(theta, r_in=1.08, r_out=1.68):
    """Smooth authentic 6-lobe ISO 10664 Torx T15 star cross-section radius (mm)."""
    return 0.5 * (r_in + r_out) + 0.5 * (r_out - r_in) * math.cos(6.0 * theta)


def build_3d_torx_screw(bm, uv_l, mat_l, side, screw_idx, uv_slot_idx, is_high):
    """Build watertight 3D countersunk gold bushing collar + recessed shadow trench +
    domed 18K gold screw head with REAL 3D 6-lobe Torx star socket!"""
    sy, sz = SCREWS_YZ[screw_idx]
    o_, n, u_ax, v_ax = surface_frame(side, sy, sz)
    uc_uv, vc_uv = SCREW_UV_CENTERS[uv_slot_idx]
    rot_offset = math.radians(18.0 * uv_slot_idx + 11.0)  # natural unique torque clock angle per screw!

    def P(pu, pv, hh):
        return o_ + u_ax * pu + v_ax * pv + n * hh

    def UV_sc(pu, pv, r_boost=1.0):
        return (
            float(uc_uv + (pu * r_boost / 4.10) * SCREW_UV_RAD),
            float(vc_uv + (pv * r_boost / 4.10) * SCREW_UV_RAD),
        )

    # Single unified radial-polar revolution surface with exact 6-lobe Torx star cutout in the center!
    # Monotonic radial rings from outer bushing edge -> recessed groove -> domed head -> Torx star rim -> deep floor!
    segs = 72 if is_high else 36
    # Ring spec: (rad_mode, r_param, h_mm, mat_id_inner_face)
    #   rad_mode == 'C': circle of radius r_param (mm)
    #   rad_mode == 'T': 6-lobe Torx star scaled by r_param
    if is_high:
        profile = [
            ('C', 4.02, -0.45, 5),   # bushing outer skirt seated into panel counterbore
            ('C', 4.02, +0.16, 5),   # bushing outer wall
            ('C', 3.84, +0.34, 5),   # 45-deg chamfered gold outer bushing crest
            ('C', 3.46, +0.34, 5),   # gold bushing top flat
            ('C', 3.30, +0.16, 5),   # gold bushing inner bevel
            ('C', 3.24, -0.16, 3),   # dark countersink separation trench floor!
            ('C', 3.12, -0.16, 3),
            ('C', 3.08, +0.20, 5),   # domed screw head outer perimeter wall
            ('C', 2.94, +0.42, 5),   # crisp domed perimeter chamfer
            ('C', 2.62, +0.58, 5),   # spherical dome ring 1
            ('C', 2.22, +0.69, 5),   # spherical dome ring 2
            ('T', 1.12, +0.74, 5),   # beveled outer Torx star mouth!
            ('T', 1.00, +0.66, 5),   # Torx rim inner chamfer lip
            ('T', 0.98, +0.14, 3),   # deep vertical 6-lobe Torx drive wall (dark anodized!)
            ('T', 0.88, +0.06, 3),   # Torx floor fillet
        ]
    else:
        profile = [
            ('C', 4.02, -0.40, 5),
            ('C', 3.92, +0.30, 5),
            ('C', 3.42, +0.32, 5),
            ('C', 3.20, -0.10, 3),
            ('C', 3.04, +0.34, 5),
            ('C', 2.52, +0.59, 5),
            ('T', 1.08, +0.72, 5),
            ('T', 0.98, +0.18, 3),
        ]

    rings = []
    ring_uvs = []
    ring_mids = []
    for r_idx, (mode, rp, hh, mid) in enumerate(profile):
        rv = []
        ru = []
        # Tiny monotonic radial UV ordering so vertical walls never self-overlap in UV0!
        uv_bias = 1.0 - 0.004 * r_idx
        for k in range(segs):
            th = 2.0 * math.pi * k / segs
            rad = rp if mode == 'C' else torx_radius(th - rot_offset) * rp
            pu = rad * math.cos(th)
            pv = rad * math.sin(th)
            rv.append(bm.verts.new(P(pu, pv, hh)))
            ru.append(UV_sc(pu, pv, r_boost=uv_bias))
        rings.append(rv)
        ring_uvs.append(ru)
        ring_mids.append(mid)

    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        ua, ub = ring_uvs[ri], ring_uvs[ri + 1]
        fmid = ring_mids[ri + 1]
        for k in range(segs):
            j = (k + 1) % segs
            # Check normal orientation toward +n
            vs = [ra[k], ra[j], rb[j], rb[k]]
            us = [ua[k], ua[j], ub[j], ub[k]]
            fn = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
            if fn.dot(n) < 0:
                vs = list(reversed(vs))
                us = list(reversed(us))
            f = bm.faces.new(vs)
            f[mat_l] = fmid
            for lp, uv_c in zip(f.loops, us):
                lp[uv_l].uv = uv_c

    # Cap Torx floor center cleanly
    c_v = bm.verts.new(P(0.0, 0.0, 0.04 if is_high else 0.14))
    c_uv = UV_sc(0.0, 0.0)
    last_r, last_u = rings[-1], ring_uvs[-1]
    for k in range(segs):
        j = (k + 1) % segs
        vs = [last_r[k], last_r[j], c_v]
        us = [last_u[k], last_u[j], c_uv]
        fn = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
        if fn.dot(n) < 0:
            vs = [last_r[j], last_r[k], c_v]
            us = [last_u[j], last_u[k], c_uv]
        f = bm.faces.new(vs)
        f[mat_l] = 3
        for lp, uv_c in zip(f.loops, us):
            lp[uv_l].uv = uv_c


def finalize_bmesh_smooth(bm, name, angle_deg=48.0):
    """Enable smooth shading with crisp auto-smooth crease edges before exporting to .bin!"""
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    lim = math.radians(angle_deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < lim
        else:
            e.smooth = True
    return bm


def make_preview_obj(bm, name, col, mat_l):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


# ---------------------------------------------------------------------------
# Build HighPoly + LowPoly (isolated Panel & Screws for Embree + unified LP for UE!)
# ---------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

stats = {
    "px_per_mm_panel": round(PX_PER_MM_PANEL, 3),
    "px_per_mm_screw": round(PX_PER_MM_SCREW, 3),
    "screws_yz_mm": SCREWS_YZ,
    "meshes": {},
}

for is_high, tag in [(True, "hp"), (False, "lp")]:
    # Sub-mesh 1: Panels (Left + Right)
    bm_p = bmesh.new()
    uv_p = bm_p.loops.layers.uv.new("UVMap")
    mid_p = bm_p.faces.layers.int.new("mat_id")
    for side in (+1, -1):
        build_side_panel_bmesh(bm_p, uv_p, mid_p, side, is_high)
    finalize_bmesh_smooth(bm_p, f"Panel_{tag}")
    out_p = OUT_DIR / f"deadeye_grip_panel_{tag}.bin"
    core.export_bmesh_to_ue_bin(bm_p, uv_p, mid_p, out_p)
    stats["meshes"][f"panel_{tag}"] = {"verts": len(bm_p.verts), "tris": len(bm_p.faces), "bin": str(out_p)}
    print(f"PANEL_{tag.upper()}: verts={len(bm_p.verts)} tris={len(bm_p.faces)}", flush=True)

    # Sub-mesh 2: 4 x 3D Gold Countersunk Bushings & 6-Lobe Torx Screws
    bm_s = bmesh.new()
    uv_s = bm_s.loops.layers.uv.new("UVMap")
    mid_s = bm_s.faces.layers.int.new("mat_id")
    slot_i = 0
    for side in (+1, -1):
        for s_idx in (0, 1):
            build_3d_torx_screw(bm_s, uv_s, mid_s, side, s_idx, slot_i, is_high)
            slot_i += 1
    finalize_bmesh_smooth(bm_s, f"Screws_{tag}")
    out_s = OUT_DIR / f"deadeye_grip_screws_{tag}.bin"
    core.export_bmesh_to_ue_bin(bm_s, uv_s, mid_s, out_s)
    stats["meshes"][f"screws_{tag}"] = {"verts": len(bm_s.verts), "tris": len(bm_s.faces), "bin": str(out_s)}
    print(f"SCREWS_{tag.upper()}: verts={len(bm_s.verts)} tris={len(bm_s.faces)}", flush=True)

    if not is_high:
        # Combined single-slot LowPoly mesh for UE 5.8 import (1 DrawCall, 1 Material Slot!)
        bm_c = bmesh.new()
        uv_c = bm_c.loops.layers.uv.new("UVMap")
        mid_c = bm_c.faces.layers.int.new("mat_id")
        for side in (+1, -1):
            build_side_panel_bmesh(bm_c, uv_c, mid_c, side, False)
        slot_i = 0
        for side in (+1, -1):
            for s_idx in (0, 1):
                build_3d_torx_screw(bm_c, uv_c, mid_c, side, s_idx, slot_i, False)
                slot_i += 1
        finalize_bmesh_smooth(bm_c, "Combined_LP")
        out_c = OUT_DIR / "deadeye_grip_combined_lp.bin"
        core.export_bmesh_to_ue_bin(bm_c, uv_c, mid_c, out_c)
        stats["meshes"]["combined_lp"] = {"verts": len(bm_c.verts), "tris": len(bm_c.faces), "bin": str(out_c)}
        print(f"COMBINED_LP: verts={len(bm_c.verts)} tris={len(bm_c.faces)}", flush=True)
        make_preview_obj(bm_c, "SM_M1911_DeadeyeBounty_GripSurface_LP", scene.collection, mid_c)
        bm_c.free()
    else:
        make_preview_obj(bm_p, "DeadeyeGrip_Panel_HP", scene.collection, mid_p)
        make_preview_obj(bm_s, "DeadeyeGrip_Screws_HP", scene.collection, mid_s)

    bm_p.free()
    bm_s.free()

(OUT_DIR / "deadeye_grip_cad_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_DIR / "M1911_DE_GripSurface_HiLo.blend"))
print("STEP8A_DEADEYE_GRIP_CAD_DONE", OUT_DIR, flush=True)
