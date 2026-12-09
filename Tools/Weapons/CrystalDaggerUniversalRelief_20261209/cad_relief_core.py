"""Shared CAD-Conformal 3D Jewelry Relief Engine (Blender 5.1) for Crystal Dagger Universal Runes.

Follows FPSGAME skill `ue5-weapon-cad-relief-workflow`:
- Zero pixel heightmaps, zero Decimate; pure analytic bmesh lofting + bevel cross-sections.
- Conformal +Y/-Y projection via `BladeSurfaceField` with strict clearance & swift hole-intrusion gates.
- Longitudinal-only `EdgeSplit` (`edge.smooth=False`, `use_edge_angle=False, use_edge_sharp=True`).
- Offline 24-ray cosine-hemisphere `BVHTree` AO bake into canonical `BYTE_COLOR` attribute `"Color"`.
- Strict 3-material-slot convergence (`Metal`, `Bed`, `Emissive`) driving zero-texture UE5 SM6 materials.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

try:
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
except ImportError:
    bmesh = None
    bpy = None
    Matrix = None
    Vector = None
    BVHTree = None

SLOT_METAL = 0
SLOT_BED = 1
SLOT_EMISSIVE = 2


def cubic_bezier_uz(p0, p1, p2, p3, n_pts: int) -> list[tuple[float, float]]:
    ts = np.linspace(0.0, 1.0, n_pts)
    pts = []
    for t in ts:
        tf = float(t)
        mt = 1.0 - tf
        u = (mt**3) * p0[0] + 3.0 * (mt**2) * tf * p1[0] + 3.0 * mt * (tf**2) * p2[0] + (tf**3) * p3[0]
        z = (mt**3) * p0[1] + 3.0 * (mt**2) * tf * p1[1] + 3.0 * mt * (tf**2) * p2[1] + (tf**3) * p3[1]
        pts.append((float(u), float(z)))
    return pts


def smax(a: float, b: float, k: float = 0.025) -> float:
    return 0.5 * (a + b + math.sqrt((a - b) ** 2 + k * k))


def _cosine_hemisphere_dirs(n_rays: int = 24) -> list[tuple[float, float, float]]:
    dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        v = (i + 0.5) / float(n_rays)
        r = math.sqrt(v)
        z = math.sqrt(max(0.0, 1.0 - v))
        phi = golden * i
        dirs.append((r * math.cos(phi), r * math.sin(phi), max(0.08, z)))
    return dirs


HEMI_DIRS = _cosine_hemisphere_dirs(24)


def lerp_rgb(c0: tuple[float, float, float], c1: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    t = max(0.0, min(1.0, float(t)))
    return (
        c0[0] + (c1[0] - c0[0]) * t,
        c0[1] + (c1[1] - c0[1]) * t,
        c0[2] + (c1[2] - c0[2]) * t,
    )


def _smoothstep01(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def resample_curve_and_scalars_xz(
    pts_xz: list[tuple[float, float]],
    scalars_list: list[list[float]] | None = None,
    ds_cm: float = 0.08,
    closed: bool = False,
) -> tuple[list[tuple[float, float]], list[list[float]]]:
    """Resample 2D curve to uniform Euclidean arc length while interpolating scalar channels."""
    n = len(pts_xz)
    scalars_list = scalars_list or []
    if n < 2 or ds_cm <= 0.0:
        return list(pts_xz), [list(s) for s in scalars_list]

    work_pts = list(pts_xz) + ([pts_xz[0]] if closed else [])
    work_sc = [list(s) + ([s[0]] if closed else []) for s in scalars_list]
    cum = [0.0]
    for i in range(len(work_pts) - 1):
        seg = math.hypot(work_pts[i + 1][0] - work_pts[i][0], work_pts[i + 1][1] - work_pts[i][1])
        cum.append(cum[-1] + seg)
    total_len = cum[-1]
    if total_len < 1e-5:
        return list(pts_xz), [list(s) for s in scalars_list]

    cum_arr = np.asarray(cum, dtype=np.float64)
    n_steps = max(4 if closed else 2, int(round(total_len / ds_cm)) + (0 if closed else 1))
    s_targets = np.linspace(0.0, total_len, n_steps, endpoint=not closed)

    xs_w = np.asarray([p[0] for p in work_pts], dtype=np.float64)
    zs_w = np.asarray([p[1] for p in work_pts], dtype=np.float64)
    xs_r = np.interp(s_targets, cum_arr, xs_w)
    zs_r = np.interp(s_targets, cum_arr, zs_w)
    out_pts = [(float(xs_r[i]), float(zs_r[i])) for i in range(len(s_targets))]

    out_sc = []
    for s_arr in work_sc:
        val_r = np.interp(s_targets, cum_arr, np.asarray(s_arr, dtype=np.float64))
        out_sc.append([float(v) for v in val_r])
    return out_pts, out_sc


def resample_arclength_xz(
    pts_xz: list[tuple[float, float]],
    ds_cm: float = 0.08,
    closed: bool = False,
) -> list[tuple[float, float]]:
    pts, _ = resample_curve_and_scalars_xz(pts_xz, None, ds_cm=ds_cm, closed=closed)
    return pts


def smooth_polyline_xz(
    pts_xz: list[tuple[float, float]],
    passes: int = 1,
    closed: bool = False,
) -> list[tuple[float, float]]:
    pts = list(pts_xz)
    n = len(pts)
    if n < 3 or passes <= 0:
        return pts
    for _ in range(passes):
        nxt = list(pts)
        i_start = 0 if closed else 1
        i_end = n if closed else (n - 1)
        for i in range(i_start, i_end):
            p0 = pts[(i - 1) % n]
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            nxt[i] = (0.25 * p0[0] + 0.50 * p1[0] + 0.25 * p2[0], 0.25 * p0[1] + 0.50 * p1[1] + 0.25 * p2[1])
        pts = nxt
    return pts


def compute_miter_normals_xz(
    pts_xz: list[tuple[float, float]],
    closed: bool = False,
    miter_limit: float = 1.75,
) -> list[tuple[float, float, float]]:
    """Return (nx, nz, miter_scale) at each node using (-ez, ex) left/inward normal convention."""
    n = len(pts_xz)
    if n == 0:
        return []
    if n == 1:
        return [(1.0, 0.0, 1.0)]

    seg_n = []
    seg_cnt = n if closed else (n - 1)
    for i in range(seg_cnt):
        p0 = pts_xz[i]
        p1 = pts_xz[(i + 1) % n]
        ex, ez = p1[0] - p0[0], p1[1] - p0[1]
        el = math.hypot(ex, ez)
        if el < 1e-8:
            seg_n.append(seg_n[-1] if seg_n else (1.0, 0.0))
        else:
            seg_n.append((-ez / el, ex / el))

    out = []
    for i in range(n):
        if not closed and i == 0:
            out.append((seg_n[0][0], seg_n[0][1], 1.0))
            continue
        if not closed and i == n - 1:
            out.append((seg_n[-1][0], seg_n[-1][1], 1.0))
            continue
        n0 = seg_n[(i - 1) % seg_cnt]
        n1 = seg_n[i % seg_cnt]
        mx, mz = n0[0] + n1[0], n0[1] + n1[1]
        ml = math.hypot(mx, mz)
        if ml < 1e-6:
            out.append((n1[0], n1[1], 1.0))
        else:
            mx /= ml
            mz /= ml
            dot = mx * n1[0] + mz * n1[1]
            mscale = min(float(miter_limit), 1.0 / max(0.57, dot))
            out.append((mx, mz, mscale))
    return out


class UniversalCadReliefBuilder:
    def __init__(self, sf, variant: str):
        self.sf = sf
        self.variant = variant
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        # TempAlbedo: (r, g, b, ao_influence_or_emit_norm)
        # TempCrevice: (crev_r, crev_g, crev_b, use_ao_flag: 1.0=shade by AO, 0.0=fixed emissive)
        self.attr_hi = self.bm.loops.layers.float_color.new("TempHiCol")
        self.attr_lo = self.bm.loops.layers.float_color.new("TempLoCol")
        self.clearance_visible: list[float] = []
        self.skirt_min = 0.0
        self.skirt_count = 0
        self.hole_intrusions = 0
        self.bed_h = 0.125 if variant == "crystal_strata_blade" else (0.082 if variant in ("folded_balanced_blade", "heavy_back_blade") else 0.064)

    def cx_of(self, z: float) -> float:
        return float(np.interp(z, self.sf.curve_z, self.sf.curve_x))

    def cheek_half_width(self, z: float, sgn: float, margin_cm: float = 0.32) -> float:
        """Query exact solid outer blade cheek half-width by scanning inward from outer edge minus margin."""
        cx = self.cx_of(z)
        for u in np.linspace(3.40, 0.20, 65):
            ck = float(self.sf.sample_grid(self.sf.cheek_sil, cx + sgn * float(u), z))
            if ck >= 0.48:
                return max(0.18, float(u) - margin_cm)
        return 0.25

    def safe_u_outside_holes(
        self,
        z: float,
        target_abs_u: float,
        sgn: float,
        hole_margin_cm: float = 0.16,
        edge_margin_cm: float = 0.28,
    ) -> float:
        """Clamp lateral offset u outside all 3 swift_blade cutouts while staying cleanly inside blade cheeks."""
        u_max = self.cheek_half_width(z, sgn, margin_cm=edge_margin_cm)
        u_cand = min(u_max, max(0.0, float(target_abs_u)))
        if self.variant != "swift_blade":
            return sgn * u_cand
        if self.swift_is_safe(sgn * u_cand, z, margin_cm=hole_margin_cm):
            return sgn * u_cand
        for du in np.linspace(0.03, 1.40, 42):
            u_try = min(u_max, u_cand + float(du))
            if self.swift_is_safe(sgn * u_try, z, margin_cm=hole_margin_cm):
                return sgn * u_try
        # Fallback scan whole safe cheek band from outer edge inward
        for u_try in np.linspace(u_max, 0.0, 48):
            if self.swift_is_safe(sgn * float(u_try), z, margin_cm=hole_margin_cm):
                return sgn * float(u_try)
        return sgn * u_max

    def swift_is_safe(self, u_lat: float, z: float, margin_cm: float = 0.025) -> bool:
        if self.variant != "swift_blade":
            return True
        x_cm = self.cx_of(z) + u_lat
        ck = float(self.sf.sample_grid(self.sf.cheek_sil, x_cm, z))
        ds = float(self.sf.sample_grid(self.sf.d_safe_cm, x_cm, z))
        return ck >= 0.48 and ds >= margin_cm

    def project_xz(
        self,
        x_cm: float,
        z: float,
        h_cm: float,
        side: int,
        hi_rgb: tuple[float, float, float],
        lo_rgb: tuple[float, float, float],
        alpha_val: float = 1.0,
        ao_mode: float = 1.0,
        smooth_crest: bool = False,
    ):
        loc, nrm = self.sf.surface_hit(x_cm, z, side)
        if smooth_crest:
            loc_l, _ = self.sf.surface_hit(x_cm - 0.28, z, side)
            loc_r, _ = self.sf.surface_hit(x_cm + 0.28, z, side)
            y_avg = 0.25 * loc_l.y + 0.50 * loc.y + 0.25 * loc_r.y
            # Envelope max(|y_raw|, |y_avg|) prevents any blade ridge poke-through while smoothing facet steps
            if abs(y_avg) > abs(loc.y) and (y_avg * side > 0.0):
                loc = Vector((loc.x, y_avg, loc.z))
            nrm_s = Vector((0.08 * nrm.x, float(side) * 0.99, 0.08 * nrm.z)).normalized()
        else:
            nrm_s = Vector((nrm.x * 0.20, float(side) * max(0.94, abs(nrm.y)), nrm.z * 0.20)).normalized()
        pos = loc + nrm_s * h_cm

        if self.variant == "swift_blade":
            ck = float(self.sf.sample_grid(self.sf.cheek_sil, x_cm, z))
            ds = float(self.sf.sample_grid(self.sf.d_safe_cm, x_cm, z))
            if ck < 0.45 or ds < 0.015:
                self.hole_intrusions += 1

        if h_cm >= 0.0:
            self.clearance_visible.append(h_cm)
        else:
            self.skirt_count += 1
            self.skirt_min = min(self.skirt_min, h_cm)

        u_rel = x_cm - self.cx_of(z)
        t_x = max(0.0, min(1.0, (u_rel + 2.5) / 5.0))
        t_z = max(0.0, min(1.0, (z - 8.0) / 18.5))
        u_uv = (0.02 + 0.46 * t_x) if side > 0 else (0.52 + 0.46 * (1.0 - t_x))
        v_uv = 0.02 + 0.96 * t_z
        v = self.bm.verts.new(pos)
        return (
            v,
            (u_uv, v_uv),
            (float(hi_rgb[0]), float(hi_rgb[1]), float(hi_rgb[2]), float(alpha_val)),
            (float(lo_rgb[0]), float(lo_rgb[1]), float(lo_rgb[2]), float(ao_mode)),
        )

    def project(
        self,
        u_lat: float,
        z: float,
        h_cm: float,
        side: int,
        hi_rgb: tuple[float, float, float],
        lo_rgb: tuple[float, float, float],
        alpha_val: float = 1.0,
        ao_mode: float = 1.0,
    ):
        return self.project_xz(self.cx_of(z) + u_lat, z, h_cm, side, hi_rgb, lo_rgb, alpha_val, ao_mode)

    def add_face(self, items: list[tuple], slot: int, side: int, smooth: bool = True):
        verts = [it[0] for it in items]
        v_map = {it[0]: it for it in items}
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        f.material_index = slot
        f.smooth = smooth
        f.normal_update()
        if f.normal.y * side < 0.0:
            f.normal_flip()
            f.normal_update()
        for lp in f.loops:
            _, uv, hic, loc = v_map[lp.vert]
            lp[self.uv_layer].uv = uv
            lp[self.attr_hi] = hic
            lp[self.attr_lo] = loc
        return f

    # ------------------------------------------------------------------
    # Recessed Beds & Warm Stone Mortise Bevels
    # ------------------------------------------------------------------
    def build_hull_and_mortise(
        self,
        zs: np.ndarray,
        hw_fn,
        side: int,
        bed_hi: tuple[float, float, float],
        bed_lo: tuple[float, float, float],
        mort_hi: tuple[float, float, float] = (0.28, 0.26, 0.24),
        mort_lo: tuple[float, float, float] = (0.11, 0.10, 0.095),
        bed_h: float | None = None,
        mortise_n: int = 44,
    ):
        bh = self.bed_h if bed_h is None else bed_h
        z0, z1 = float(zs[0]), float(zs[-1])
        lat_t = np.array([-0.96, -0.72, -0.45, -0.22, -0.07, 0.0, 0.07, 0.22, 0.45, 0.72, 0.96])

        tip_b = self.project(0.0, z0, bh, side, bed_hi, bed_lo)
        tip_t = self.project(0.0, z1, bh, side, bed_hi, bed_lo)
        rings = []
        for iz in range(1, len(zs) - 1):
            zv = float(zs[iz])
            hw = max(0.02, float(hw_fn(zv)))
            ring = []
            for st in [-1.01] + list(lat_t) + [1.01]:
                u_v = float(st) * hw
                h_v = -0.036 if abs(st) > 0.97 else (bh + 0.008 * ((abs(st) / 0.96) ** 1.6))
                ring.append(self.project(u_v, zv, h_v, side, bed_hi, bed_lo))
            rings.append(ring)

        for j in range(len(rings[0]) - 1):
            self.add_face([tip_b, rings[0][j], rings[0][j + 1]], SLOT_BED, side, smooth=True)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(len(r0) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_BED, side, smooth=True)
        for j in range(len(rings[-1]) - 1):
            self.add_face([rings[-1][j], tip_t, rings[-1][j + 1]], SLOT_BED, side, smooth=True)

        zs_r = np.linspace(z0 + 0.08, z1 - 0.08, mortise_n)
        zs_l = np.linspace(z1 - 0.08, z0 + 0.08, mortise_n)
        contour = (
            [(0.0, z0)]
            + [(+max(0.02, float(hw_fn(float(zv)))) + 0.016, float(zv)) for zv in zs_r]
            + [(0.0, z1)]
            + [(-max(0.02, float(hw_fn(float(zv)))) - 0.016, float(zv)) for zv in zs_l]
        )
        n = len(contour)
        m_prof = [(+0.048, +0.012), (+0.028, +0.022), (-0.018, -0.028)]
        m_rings = []
        for i in range(n):
            p_prev = contour[(i - 1) % n]
            p_curr = contour[i]
            p_next = contour[(i + 1) % n]
            tu = p_next[0] - p_prev[0]
            tz = p_next[1] - p_prev[1]
            tl = math.hypot(tu, tz) + 1e-8
            nu, nz_v = tz / tl, -tu / tl
            m_rings.append(
                [self.project(p_curr[0] + nu * oc, p_curr[1] + nz_v * oc, hc, side, mort_hi, mort_lo) for oc, hc in m_prof]
            )
        for i in range(n):
            r0, r1 = m_rings[i], m_rings[(i + 1) % n]
            for j in range(len(m_prof) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_BED, side, smooth=True)

    def build_elliptical_bed_and_mortise(
        self,
        z_c: float,
        r_u: float,
        r_z: float,
        side: int,
        bed_hi: tuple[float, float, float],
        bed_lo: tuple[float, float, float],
        mort_hi: tuple[float, float, float] = (0.28, 0.26, 0.24),
        mort_lo: tuple[float, float, float] = (0.11, 0.10, 0.095),
        n_seg: int = 32,
        bed_h: float | None = None,
    ):
        bh = self.bed_h if bed_h is None else bed_h
        center = self.project(0.0, z_c, bh, side, bed_hi, bed_lo)
        angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
        r_mid = [self.project(0.65 * r_u * math.cos(float(a)), z_c + 0.65 * r_z * math.sin(float(a)), bh + 0.004, side, bed_hi, bed_lo) for a in angs]
        r_lip = [self.project(0.96 * r_u * math.cos(float(a)), z_c + 0.96 * r_z * math.sin(float(a)), bh + 0.008, side, bed_hi, bed_lo) for a in angs]
        r_skt = [self.project(1.02 * r_u * math.cos(float(a)), z_c + 1.02 * r_z * math.sin(float(a)), -0.035, side, bed_hi, bed_lo) for a in angs]
        for i in range(n_seg):
            i2 = (i + 1) % n_seg
            self.add_face([center, r_mid[i], r_mid[i2]], SLOT_BED, side, smooth=True)
            self.add_face([r_mid[i], r_lip[i], r_lip[i2], r_mid[i2]], SLOT_BED, side, smooth=True)
            self.add_face([r_lip[i], r_skt[i], r_skt[i2], r_lip[i2]], SLOT_BED, side, smooth=True)

        m_prof = [(+0.044, +0.012), (+0.025, +0.022), (-0.018, -0.028)]
        m_rings = []
        for a in angs:
            ca, sa = math.cos(float(a)), math.sin(float(a))
            bx, bz = r_u * ca, z_c + r_z * sa
            nx, nz = r_z * ca, r_u * sa
            nl = math.hypot(nx, nz) + 1e-8
            nu, nzv = nx / nl, nz / nl
            m_rings.append([self.project(bx + nu * oc, bz + nzv * oc, hc, side, mort_hi, mort_lo) for oc, hc in m_prof])
        for i in range(n_seg):
            r0, r1 = m_rings[i], m_rings[(i + 1) % n_seg]
            for j in range(len(m_prof) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_BED, side, smooth=True)

    # ------------------------------------------------------------------
    # CNC Double-Stepped / Steep Bevel Rails + Longitudinal EdgeSplit
    # ------------------------------------------------------------------
    def add_bevel_rail(
        self,
        pts_uz: list[tuple[float, float]],
        hw_vals: list[float],
        h_vals: list[float],
        side: int,
        hi_rgb: tuple[float, float, float],
        lo_rgb: tuple[float, float, float],
        slot: int = SLOT_METAL,
        closed: bool = False,
        cap_start: bool = False,
        cap_end: bool = False,
        double_step: bool = False,
        grooved_celtic: bool = False,
        emit_alpha: float = 1.0,
        ao_mode: float = 1.0,
    ):
        n = len(pts_uz)
        if n < 2:
            return
        if grooved_celtic:
            # 11-node twin raised silver Celtic rails flanking a crisp dark recessed fuller groove
            profile = [
                (-1.08, True, -0.038, 0.08),
                (-0.96, True, +0.036, 0.20),
                (-0.84, False, 0.86, 0.65),
                (-0.58, False, 1.00, 1.00),
                (-0.28, False, 0.80, 0.42),
                (0.00, False, 0.68, 0.18),
                (+0.28, False, 0.80, 0.42),
                (+0.58, False, 1.00, 1.00),
                (+0.84, False, 0.86, 0.65),
                (+0.96, True, +0.036, 0.20),
                (+1.08, True, -0.038, 0.08),
            ]
            crease_js = (1, 2, 3, 4, 5, 6, 7, 8, 9)
        elif double_step:
            # 11-node crisp CNC double-stepped jewelry bevel
            profile = [
                (-1.07, True, -0.035, 0.12),
                (-0.98, True, +0.038, 0.25),
                (-0.84, False, 0.80, 0.42),
                (-0.68, False, 0.93, 0.94),
                (-0.32, False, 0.82, 0.28),
                (0.00, False, 1.00, 1.00),
                (+0.32, False, 0.82, 0.28),
                (+0.68, False, 0.93, 0.94),
                (+0.84, False, 0.80, 0.42),
                (+0.98, True, +0.038, 0.25),
                (+1.07, True, -0.035, 0.12),
            ]
            crease_js = (1, 2, 3, 4, 5, 6, 7, 8, 9)
        else:
            # 9-node steep crisp CNC single-ridge bevel
            profile = [
                (-1.07, True, -0.035, 0.12),
                (-0.98, True, +0.038, 0.24),
                (-0.82, False, 0.82, 0.45),
                (-0.52, False, 0.92, 0.92),
                (0.00, False, 1.00, 1.00),
                (+0.52, False, 0.92, 0.92),
                (+0.82, False, 0.82, 0.45),
                (+0.98, True, +0.038, 0.24),
                (+1.07, True, -0.035, 0.12),
            ]
            crease_js = (1, 2, 3, 4, 5, 6, 7)

        rings = []
        for i in range(n):
            u_c, z_c = pts_uz[i]
            p_prev = pts_uz[(i - 1) % n] if closed else pts_uz[max(0, i - 1)]
            p_next = pts_uz[(i + 1) % n] if closed else pts_uz[min(n - 1, i + 1)]
            tu = p_next[0] - p_prev[0]
            tz = p_next[1] - p_prev[1]
            tl = math.hypot(tu, tz) + 1e-8
            nu, nz_v = -tz / tl, tu / tl
            hw = max(0.008, float(hw_vals[i]))
            H = max(0.035, float(h_vals[i]))
            ring = []
            for off_n, is_abs, h_par, pat in profile:
                h_p = float(h_par) if is_abs else max(0.032, H * float(h_par))
                c_mix = lerp_rgb(lo_rgb, hi_rgb, pat)
                ring.append(self.project(u_c + nu * (off_n * hw), z_c + nz_v * (off_n * hw), h_p, side, c_mix, lo_rgb, emit_alpha, ao_mode))
            rings.append(ring)

        m = len(profile)
        i_end = n if closed else (n - 1)
        for i in range(i_end):
            r0 = rings[i]
            r1 = rings[(i + 1) % n]
            for j in range(m - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], slot, side, smooth=True)
            for cj in crease_js:
                e = self.bm.edges.get((r0[cj][0], r1[cj][0]))
                if e is not None:
                    e.smooth = False

        if not closed and cap_start:
            self.add_face([rings[0][k] for k in range(m)][::-1], slot, side, smooth=False)
        if not closed and cap_end:
            self.add_face([rings[-1][k] for k in range(m)], slot, side, smooth=False)

    # ------------------------------------------------------------------
    # Wing Primitive: Sculpted 3D Plume w/ Central Quill Ridge & Curved Tip
    # ------------------------------------------------------------------
    def add_sculpted_feather(
        self,
        pts_uz: list[tuple[float, float]],
        w_left_vals: list[float],
        w_right_vals: list[float],
        h_vals: list[float],
        side: int,
        hi_rgb: tuple[float, float, float],
        lo_rgb: tuple[float, float, float],
        emissive_seam: bool = False,
        emissive_rgb: tuple[float, float, float] = (1.0, 0.56, 0.10),
        emissive_val: float = 1.25,
        fluted_gold: bool = True,
        barb_freq: float = 0.0,
    ):
        """11-node art-nouveau sculpted gold feather with double concave vane flutes & razor quill (`EdgeSplit`)."""
        n = len(pts_uz)
        if n < 3:
            return
        if fluted_gold:
            prof_spec = [
                (-1.06, True, -0.036, 0.08),   # left buried skirt
                (-0.94, False, 0.46, 0.22),    # upturned dark-gold feather rim
                (-0.58, False, 0.64, 0.38),    # concave sculpted vane valley
                (-0.32, False, 0.84, 0.84),    # secondary vane ridge
                (-0.14, False, 0.76, 0.34),    # dark quill shoulder groove
                (0.00, False, 1.00, 1.00),     # central sharp rachis quill
                (+0.14, False, 0.76, 0.34),    # dark quill shoulder groove
                (+0.32, False, 0.84, 0.84),    # secondary vane ridge
                (+0.58, False, 0.64, 0.38),    # concave sculpted vane valley
                (+0.94, False, 0.48, 0.24),    # upturned dark-gold feather rim
                (+1.06, True, -0.036, 0.08),   # right buried skirt
            ]
            crease_js = (1, 2, 3, 4, 5, 6, 7, 8, 9)
        else:
            prof_spec = [
                (-1.05, True, -0.032, 0.10),
                (-0.96, False, 0.38, 0.25),
                (-0.46, False, 0.72, 0.72),
                (-0.10, False, 0.90, 0.90),
                (0.00, False, 1.00, 1.00),
                (+0.10, False, 0.90, 0.90),
                (+0.46, False, 0.76, 0.76),
                (+0.96, False, 0.42, 0.28),
                (+1.05, True, -0.032, 0.10),
            ]
            crease_js = (1, 3, 4, 5, 7)

        rings = []
        for i in range(n):
            t_f = i / float(max(1, n - 1))
            u_c, z_c = pts_uz[i]
            p_prev = pts_uz[max(0, i - 1)]
            p_next = pts_uz[min(n - 1, i + 1)]
            tu = p_next[0] - p_prev[0]
            tz = p_next[1] - p_prev[1]
            tl = math.hypot(tu, tz) + 1e-8
            nu, nz_v = -tz / tl, tu / tl
            wl = max(0.002, float(w_left_vals[i]))
            wr = max(0.002, float(w_right_vals[i]))
            H = max(0.035, float(h_vals[i]))
            barb_mod = 1.0 + (0.055 * math.sin(t_f * barb_freq * math.pi) if barb_freq > 0.0 else 0.0)
            ring = []
            for off, is_abs, h_par, pat in prof_spec:
                w = wl if off < 0.0 else wr
                hm = barb_mod if (fluted_gold and abs(abs(off) - 0.32) < 0.05) else 1.0
                h_p = float(h_par) if is_abs else max(0.025, H * float(h_par) * hm)
                c_mix = lerp_rgb(lo_rgb, hi_rgb, pat)
                ring.append(self.project(u_c + nu * (off * w), z_c + nz_v * (off * w), h_p, side, c_mix, lo_rgb))
            rings.append(ring)

        m = len(prof_spec)
        for i in range(n - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(m - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_METAL, side, smooth=True)
            for cj in crease_js:
                e = self.bm.edges.get((r0[cj][0], r1[cj][0]))
                if e is not None:
                    e.smooth = False
        self.add_face([rings[0][k] for k in range(m)][::-1], SLOT_METAL, side, smooth=False)
        self.add_face([rings[-1][k] for k in range(m)], SLOT_METAL, side, smooth=False)

        if emissive_seam:
            sub = pts_uz[1 : max(3, int(n * 0.45))]
            if len(sub) >= 2:
                eh = [0.088 for _ in sub]
                ew = [0.020 for _ in sub]
                self.add_bevel_rail(
                    sub,
                    ew,
                    eh,
                    side,
                    emissive_rgb,
                    emissive_rgb,
                    slot=SLOT_EMISSIVE,
                    cap_start=True,
                    cap_end=True,
                    emit_alpha=min(1.0, emissive_val / 2.4),
                    ao_mode=0.0,
                )

    def add_radiant_enamel_pool(
        self,
        z_c: float,
        r_u: float,
        r_z: float,
        side: int,
        bed_h: float | None = None,
        n_seg: int = 24,
    ):
        """Recessed soft glowing cyan arcane pool floating cleanly over dark sapphire enamel bed (Concept Panel 2)."""
        bh = (self.bed_h if bed_h is None else bed_h) + 0.030
        c_out = (0.025, 0.065, 0.190)
        c_halo = (0.050, 0.340, 0.780)
        c_mid = (0.180, 0.800, 1.000)
        c_core = (0.740, 0.970, 1.000)

        center = self.project(0.0, z_c, bh + 0.054, side, c_core, c_core, alpha_val=1.0, ao_mode=0.0)
        angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
        specs = [
            (0.18, 0.046, c_core, 1.00),
            (0.44, 0.034, c_mid, 0.78),
            (0.72, 0.018, c_halo, 0.38),
            (1.00, 0.006, c_out, 0.02),
        ]
        rings = []
        for rs, hz, rgb, alp in specs:
            rings.append([
                self.project(rs * r_u * math.cos(float(a)), z_c + rs * r_z * math.sin(float(a)), bh + hz, side, rgb, rgb, alpha_val=alp, ao_mode=0.0)
                for a in angs
            ])
        for i in range(n_seg):
            i2 = (i + 1) % n_seg
            self.add_face([center, rings[0][i], rings[0][i2]], SLOT_EMISSIVE, side, smooth=True)
            for k in range(len(rings) - 1):
                self.add_face([rings[k][i], rings[k + 1][i], rings[k + 1][i2], rings[k][i2]], SLOT_EMISSIVE, side, smooth=True)

    def add_volcanic_armor_slab(
        self,
        outer_poly_uz: list[tuple[float, float]],
        ridge_pts_uz: list[tuple[float, float]],
        h_wall: float,
        h_ridge: float,
        side: int,
        steel_hi: tuple[float, float, float],
        steel_lo: tuple[float, float, float],
        obs_hi: tuple[float, float, float],
        obs_lo: tuple[float, float, float],
        bed_h: float | None = None,
        facet_seed: int = 0,
    ):
        """Subdivided polygonal forged-gunmetal-chamfered volcanic obsidian massif / splinter shard w/ rock terrace."""
        bh = self.bed_h if bed_h is None else bed_h
        n0 = len(outer_poly_uz)
        if n0 < 3 or len(ridge_pts_uz) < 1:
            return
        area2 = sum(
            outer_poly_uz[i][0] * outer_poly_uz[(i + 1) % n0][1] - outer_poly_uz[(i + 1) % n0][0] * outer_poly_uz[i][1]
            for i in range(n0)
        )
        base_poly = list(outer_poly_uz) if area2 > 0.0 else list(reversed(outer_poly_uz))

        # Subdivide each polygon edge once with micro rock-chipping perturbation for crisp carved basalt density
        poly = []
        for i in range(n0):
            p0 = base_poly[i]
            p1 = base_poly[(i + 1) % n0]
            poly.append(p0)
            eu, ez = p1[0] - p0[0], p1[1] - p0[1]
            el = math.hypot(eu, ez) + 1e-8
            nu, nz_v = -ez / el, eu / el  # inward for CCW
            chip = 0.016 * math.sin((i + 1) * 3.1 + facet_seed * 2.3) if el > 0.35 else 0.0
            poly.append((0.5 * (p0[0] + p1[0]) + nu * chip, 0.5 * (p0[1] + p1[1]) + nz_v * chip))

        n = len(poly)
        us = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        min_span = min(max(us) - min(us), max(zs) - min(zs))
        inset = min(0.110, max(0.030, 0.24 * min_span))

        in_pts = []
        sk_pts = []
        for i in range(n):
            p_prev = poly[(i - 1) % n]
            p_curr = poly[i]
            p_next = poly[(i + 1) % n]
            e1u, e1z = p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]
            e2u, e2z = p_next[0] - p_curr[0], p_next[1] - p_curr[1]
            l1, l2 = math.hypot(e1u, e1z) + 1e-8, math.hypot(e2u, e2z) + 1e-8
            n1u, n1z = -e1z / l1, e1u / l1
            n2u, n2z = -e2z / l2, e2u / l2
            mu, mz = n1u + n2u, n1z + n2z
            ml = math.hypot(mu, mz) + 1e-8
            mu, mz = mu / ml, mz / ml
            cos_h = max(0.45, n1u * mu + n1z * mz)
            sc = min(1.9 * inset, inset / cos_h)
            in_pts.append((p_curr[0] + mu * sc, p_curr[1] + mz * sc))
            sk_pts.append((p_curr[0] - mu * (inset * 0.22), p_curr[1] - mz * (inset * 0.22)))

        ring_sk = [self.project(u, z, -0.038, side, steel_lo, steel_lo) for u, z in sk_pts]
        ring_bs = [self.project(u, z, max(0.025, bh), side, steel_lo, steel_lo) for u, z in poly]
        ring_rm = [
            self.project(
                in_pts[i][0] * 0.35 + poly[i][0] * 0.65,
                in_pts[i][1] * 0.35 + poly[i][1] * 0.65,
                h_wall,
                side,
                steel_hi,
                steel_lo,
            )
            for i in range(n)
        ]
        ring_in_m = [self.project(in_pts[i][0], in_pts[i][1], h_wall * 0.92, side, steel_lo, steel_lo) for i in range(n)]
        ring_in_o = [
            self.project(
                in_pts[i][0],
                in_pts[i][1],
                h_wall * 0.92 + 0.015 * math.sin((i + 1) * 1.9 + facet_seed),
                side,
                obs_lo,
                obs_lo,
            )
            for i in range(n)
        ]

        for i in range(n):
            i2 = (i + 1) % n
            self.add_face([ring_sk[i], ring_bs[i], ring_bs[i2], ring_sk[i2]], SLOT_METAL, side, smooth=False)
            self.add_face([ring_bs[i], ring_rm[i], ring_rm[i2], ring_bs[i2]], SLOT_METAL, side, smooth=False)
            self.add_face([ring_rm[i], ring_in_m[i], ring_in_m[i2], ring_rm[i2]], SLOT_METAL, side, smooth=False)

        nr = len(ridge_pts_uz)
        v_ridge = []
        for j, (ru, rz) in enumerate(ridge_pts_uz):
            t_r = abs((j / float(max(1, nr - 1))) - 0.5) * 2.0
            jitter = 0.022 * math.sin((j + 1) * 2.3 + facet_seed * 1.7)
            h_r = max(h_wall + 0.025, h_ridge * (1.0 - 0.14 * (t_r ** 1.6)) + jitter)
            v_ridge.append(self.project(ru, rz, h_r, side, obs_hi, obs_lo))

        map_j = [
            min(range(nr), key=lambda j: (in_pts[i][0] - ridge_pts_uz[j][0]) ** 2 + (in_pts[i][1] - ridge_pts_uz[j][1]) ** 2)
            for i in range(n)
        ]
        # Intermediate fractured basalt terrace ring between inner wall and central mountain ridge
        ring_mid_o = []
        for i in range(n):
            j = map_j[i]
            mu = 0.5 * (in_pts[i][0] + ridge_pts_uz[j][0])
            mz = 0.5 * (in_pts[i][1] + ridge_pts_uz[j][1])
            hm = 0.5 * (h_wall * 0.94 + h_ridge) + 0.028 * math.sin((i + 1) * 2.1 + facet_seed)
            c_mid = lerp_rgb(obs_lo, obs_hi, 0.45 + 0.25 * math.sin(i * 1.7 + facet_seed))
            ring_mid_o.append(self.project(mu, mz, hm, side, c_mid, obs_lo))

        for i in range(n):
            i2 = (i + 1) % n
            self.add_face([ring_in_o[i], ring_in_o[i2], ring_mid_o[i2], ring_mid_o[i]], SLOT_BED, side, smooth=False)
            j0, j1 = map_j[i], map_j[i2]
            if j0 == j1:
                self.add_face([ring_mid_o[i], ring_mid_o[i2], v_ridge[j0]], SLOT_BED, side, smooth=False)
            else:
                step = 1 if j1 > j0 else -1
                cur = j0
                while cur != j1:
                    nxt = cur + step
                    self.add_face([ring_mid_o[i], v_ridge[nxt], v_ridge[cur]], SLOT_BED, side, smooth=False)
                    cur = nxt
                self.add_face([ring_mid_o[i], ring_mid_o[i2], v_ridge[j1]], SLOT_BED, side, smooth=False)

    def add_magma_crack(
        self,
        pts_uz: list[tuple[float, float]],
        hw_vals: list[float],
        h_vals: list[float],
        side: int,
        ember_hi: tuple[float, float, float] = (1.00, 0.48, 0.06),
        ember_lo: tuple[float, float, float] = (0.52, 0.09, 0.01),
        glow_alpha: float = 0.98,
    ):
        """9-node recessed volcanic V-chasm lava fissure flanked by raised jagged obsidian cliff lips."""
        n = len(pts_uz)
        if n < 2:
            return
        # 9-node chasm cross-section: outer rock lip -> steep inner cliff -> deep molten trough
        rock_lip = (0.018, 0.020, 0.026)
        rock_dark = (0.008, 0.009, 0.012)
        ember_mid = (0.95, 0.34, 0.03)
        prof = [
            (-2.40, -0.050, rock_dark, 1.00),
            (-1.45, +0.026, rock_lip, 1.00),
            (-0.85, -0.010, ember_lo, 0.22),
            (-0.38, -0.022, ember_mid, glow_alpha * 0.74),
            (0.00, -0.028, ember_hi, glow_alpha),
            (+0.38, -0.022, ember_mid, glow_alpha * 0.74),
            (+0.85, -0.010, ember_lo, 0.22),
            (+1.45, +0.026, rock_lip, 1.00),
            (+2.40, -0.050, rock_dark, 1.00),
        ]
        rings = []
        for i in range(n):
            uc, zc = pts_uz[i]
            pp, pn = pts_uz[max(0, i - 1)], pts_uz[min(n - 1, i + 1)]
            tu, tz = pn[0] - pp[0], pn[1] - pp[1]
            tl = math.hypot(tu, tz) + 1e-8
            nu, nz_v = -tz / tl, tu / tl
            # Subtle jagged lightning fracture offset on interior points
            jit = 0.020 * math.sin(i * 2.7) if (0 < i < n - 1) else 0.0
            hw = max(0.006, float(hw_vals[i]))
            H = float(h_vals[i])
            row = []
            for idx_p, (off, dh, rgb, alp) in enumerate(prof):
                is_rock = idx_p in (0, 1, 7, 8)
                lo_c = rock_dark if is_rock else rgb
                ao_m = 1.0 if is_rock else 0.0
                row.append(self.project(uc + nu * (off * hw + jit), zc + nz_v * (off * hw + jit), max(0.04, H + dh), side, rgb, lo_c, alpha_val=alp, ao_mode=ao_m))
            rings.append(row)

        for i in range(n - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(len(prof) - 1):
                if j in (0, 1, 6, 7):
                    self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_BED, side, smooth=False)
                else:
                    self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_EMISSIVE, side, smooth=True)

    # ------------------------------------------------------------------
    # Knot Primitive: Faceted Arcane Marquise/Diamond Cabochon Jewel
    # ------------------------------------------------------------------
    def add_arcane_cabochon(
        self,
        z_c: float,
        r_u: float,
        r_z: float,
        h_base: float,
        h_peak: float,
        side: int,
        rim_rgb: tuple[float, float, float] = (0.04, 0.30, 0.68),
        mid_rgb: tuple[float, float, float] = (0.12, 0.72, 0.98),
        core_rgb: tuple[float, float, float] = (0.68, 0.96, 1.00),
        n_seg: int = 12,
    ):
        apx = self.project(0.0, z_c, h_peak, side, core_rgb, core_rgb, alpha_val=1.0, ao_mode=0.0)
        tbl = []
        mid = []
        skt = []
        angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
        for i, a in enumerate(angs):
            ca, sa = math.cos(float(a)), math.sin(float(a))
            tbl.append(self.project(0.32 * r_u * ca, z_c + 0.32 * r_z * sa, h_peak - 0.022, side, mid_rgb, mid_rgb, alpha_val=0.88, ao_mode=0.0))
            mid.append(self.project(0.68 * r_u * ca, z_c + 0.68 * r_z * sa, 0.5 * (h_base + h_peak), side, mid_rgb, rim_rgb, alpha_val=0.58, ao_mode=0.0))
            skt.append(self.project(1.00 * r_u * ca, z_c + 1.00 * r_z * sa, h_base, side, rim_rgb, rim_rgb, alpha_val=0.28, ao_mode=0.0))
        for i in range(n_seg):
            i2 = (i + 1) % n_seg
            self.add_face([apx, tbl[i], tbl[i2]], SLOT_EMISSIVE, side, smooth=False)
            self.add_face([tbl[i], mid[i], mid[i2], tbl[i2]], SLOT_EMISSIVE, side, smooth=False)
            self.add_face([mid[i], skt[i], skt[i2], mid[i2]], SLOT_EMISSIVE, side, smooth=False)

    # ------------------------------------------------------------------
    # Peaks Primitive: Chiseled Volcanic Obsidian Chevron + Cold-Steel Rim + Ember Crack
    # ------------------------------------------------------------------
    def add_shatter_peak_chevron(
        self,
        z_wing: float,
        z_apex: float,
        hw_outer: float,
        hw_wing_notch: float,
        h_rim: float,
        h_peak: float,
        side: int,
        steel_hi: tuple[float, float, float] = (0.76, 0.80, 0.86),
        steel_lo: tuple[float, float, float] = (0.14, 0.16, 0.21),
        obs_hi: tuple[float, float, float] = (0.17, 0.19, 0.24),
        obs_lo: tuple[float, float, float] = (0.032, 0.036, 0.048),
        ember_hi: tuple[float, float, float] = (1.00, 0.48, 0.06),
        ember_lo: tuple[float, float, float] = (0.85, 0.18, 0.015),
        bed_h: float | None = None,
        add_ember: bool = True,
    ):
        """Discrete angular Shatter-Peaks block matching Concept Panels 3 & 5:
        1. Buried/beveled volcanic obsidian massif w/ steep faceted ridge crest
        2. CNC double-stepped cold-steel outer chevron frame rim
        3. Deep recessed glowing copper-ember fissure veins cleanly tucked under the ridge
        """
        bh = self.bed_h if bed_h is None else bed_h
        z_inner_apex = z_apex - (z_apex - z_wing) * 0.44
        z_mid = 0.5 * (z_wing + z_apex)

        # Opaque Dark Forged Pocket Foundation filling 100% of chevron interior (zero white crystal leak!)
        p_bed_apx = self.project(0.0, z_apex - 0.02, bh + 0.015, side, obs_lo, obs_lo)
        p_bed_in = self.project(0.0, z_inner_apex + 0.02, bh + 0.015, side, obs_lo, obs_lo)
        p_bed_l = self.project(-hw_outer * 0.96, z_wing + 0.04, bh + 0.015, side, obs_lo, obs_lo)
        p_bed_r = self.project(+hw_outer * 0.96, z_wing + 0.04, bh + 0.015, side, obs_lo, obs_lo)
        p_bed_nl = self.project(-hw_wing_notch * 0.65, z_wing + 0.25, bh + 0.015, side, obs_lo, obs_lo)
        p_bed_nr = self.project(+hw_wing_notch * 0.65, z_wing + 0.25, bh + 0.015, side, obs_lo, obs_lo)
        p_bed_sk_l = self.project(-hw_outer * 1.02, z_wing - 0.02, -0.035, side, obs_lo, obs_lo)
        p_bed_sk_r = self.project(+hw_outer * 1.02, z_wing - 0.02, -0.035, side, obs_lo, obs_lo)
        p_bed_sk_a = self.project(0.0, z_apex + 0.05, -0.035, side, obs_lo, obs_lo)
        p_bed_sk_i = self.project(0.0, z_inner_apex - 0.05, -0.035, side, obs_lo, obs_lo)
        self.add_face([p_bed_apx, p_bed_r, p_bed_nr, p_bed_in], SLOT_BED, side, smooth=False)
        self.add_face([p_bed_apx, p_bed_in, p_bed_nl, p_bed_l], SLOT_BED, side, smooth=False)
        self.add_face([p_bed_sk_a, p_bed_sk_r, p_bed_r, p_bed_apx], SLOT_BED, side, smooth=False)
        self.add_face([p_bed_sk_l, p_bed_sk_a, p_bed_apx, p_bed_l], SLOT_BED, side, smooth=False)
        self.add_face([p_bed_l, p_bed_nl, p_bed_in, p_bed_sk_i, p_bed_sk_l], SLOT_BED, side, smooth=False)
        self.add_face([p_bed_in, p_bed_nr, p_bed_r, p_bed_sk_r, p_bed_sk_i], SLOT_BED, side, smooth=False)

        # 1. Stepped Cleaved Obsidian Crown (10 facets meeting along crisp spine)
        obs_wing_z = z_wing + 0.14
        obs_apex_z = z_apex - 0.16
        obs_in_z = z_inner_apex + 0.18
        obs_spine_z = 0.5 * (obs_apex_z + obs_in_z)

        p_sk_apx = self.project(0.0, obs_apex_z + 0.08, bh - 0.01, side, obs_lo, obs_lo)
        p_sk_in = self.project(0.0, obs_in_z - 0.08, bh - 0.01, side, obs_lo, obs_lo)
        p_sk_l = self.project(-hw_outer * 0.90, obs_wing_z, bh - 0.01, side, obs_lo, obs_lo)
        p_sk_r = self.project(+hw_outer * 0.90, obs_wing_z, bh - 0.01, side, obs_lo, obs_lo)
        p_sk_nl = self.project(-hw_wing_notch * 0.88, obs_wing_z + 0.28, bh - 0.01, side, obs_lo, obs_lo)
        p_sk_nr = self.project(+hw_wing_notch * 0.88, obs_wing_z + 0.28, bh - 0.01, side, obs_lo, obs_lo)

        p_sh_apx = self.project(0.0, obs_apex_z - 0.04, bh + 0.075, side, obs_lo, obs_lo)
        p_sh_in = self.project(0.0, obs_in_z + 0.04, bh + 0.065, side, obs_lo, obs_lo)
        p_sh_l = self.project(-hw_outer * 0.72, obs_wing_z + 0.12, bh + 0.055, side, obs_lo, obs_lo)
        p_sh_r = self.project(+hw_outer * 0.72, obs_wing_z + 0.12, bh + 0.055, side, obs_lo, obs_lo)
        p_sh_nl = self.project(-hw_wing_notch * 0.65, obs_wing_z + 0.34, bh + 0.055, side, obs_lo, obs_lo)
        p_sh_nr = self.project(+hw_wing_notch * 0.65, obs_wing_z + 0.34, bh + 0.055, side, obs_lo, obs_lo)

        # Raised acute obsidian ridge crest (cool steel-gray specular catch on apex edge)
        p_rdg_top = self.project(0.0, obs_apex_z - 0.28, h_peak * 0.92, side, obs_hi, obs_lo)
        p_rdg_mid = self.project(0.0, obs_spine_z + 0.04, h_peak, side, obs_hi, obs_lo)
        p_rdg_l = self.project(-hw_outer * 0.34, obs_wing_z + 0.42, h_peak * 0.82, side, obs_hi, obs_lo)
        p_rdg_r = self.project(+hw_outer * 0.34, obs_wing_z + 0.42, h_peak * 0.82, side, obs_hi, obs_lo)

        ring_sk = [p_sk_apx, p_sk_r, p_sk_nr, p_sk_in, p_sk_nl, p_sk_l]
        ring_sh = [p_sh_apx, p_sh_r, p_sh_nr, p_sh_in, p_sh_nl, p_sh_l]
        for i in range(6):
            i2 = (i + 1) % 6
            self.add_face([ring_sk[i], ring_sh[i], ring_sh[i2], ring_sk[i2]], SLOT_BED, side, smooth=False)

        # Cleaved angular facets rising from shoulders to mountain ridges
        self.add_face([p_sh_apx, p_sh_r, p_rdg_top], SLOT_BED, side, smooth=False)
        self.add_face([p_sh_r, p_rdg_r, p_rdg_mid, p_rdg_top], SLOT_BED, side, smooth=False)
        self.add_face([p_sh_r, p_sh_nr, p_rdg_r], SLOT_BED, side, smooth=False)
        self.add_face([p_sh_nr, p_sh_in, p_rdg_mid, p_rdg_r], SLOT_BED, side, smooth=False)
        self.add_face([p_sh_in, p_sh_nl, p_rdg_l, p_rdg_mid], SLOT_BED, side, smooth=False)
        self.add_face([p_sh_nl, p_sh_l, p_rdg_l], SLOT_BED, side, smooth=False)
        self.add_face([p_sh_l, p_sh_apx, p_rdg_top, p_rdg_l], SLOT_BED, side, smooth=False)

        # 2. Crisp Cold-Steel Chiseled Chevron Rim (upper V + notched outer wings)
        for sgn in (-1.0, +1.0):
            pts_up = [
                (sgn * hw_outer, z_wing),
                (sgn * hw_outer * 0.72, z_wing + (z_apex - z_wing) * 0.36),
                (sgn * hw_outer * 0.36, z_wing + (z_apex - z_wing) * 0.72),
                (0.0, z_apex),
            ]
            hw_u = [0.068, 0.088, 0.082, 0.048]
            h_u = [h_rim * 0.86, h_rim * 0.98, h_rim * 1.00, h_rim * 0.90]
            self.add_bevel_rail(pts_up, hw_u, h_u, side, steel_hi, steel_lo, double_step=True, cap_start=True, cap_end=True)

            # Lower notch V-return anchoring inside inner valley
            pts_dn = [
                (sgn * hw_outer * 0.94, z_wing + 0.04),
                (sgn * hw_wing_notch * 0.65, z_wing + 0.25),
                (0.0, z_inner_apex),
            ]
            self.add_bevel_rail(pts_dn, [0.056, 0.062, 0.044], [h_rim * 0.80, h_rim * 0.86, h_rim * 0.82], side, steel_hi, steel_lo, cap_start=True, cap_end=True)

            # 3. Recessed Glowing Copper-Ember Fissure tucked cleanly deep under rim & ridge
            if add_ember:
                pts_em = [
                    (sgn * hw_outer * 0.68, z_wing + 0.30),
                    (sgn * hw_outer * 0.44, z_wing + (z_apex - z_wing) * 0.48),
                    (sgn * hw_outer * 0.12, obs_apex_z - 0.14),
                ]
                self.add_bevel_rail(
                    pts_em,
                    [0.018, 0.022, 0.014],
                    [bh + 0.095, bh + 0.110, bh + 0.095],
                    side,
                    ember_hi,
                    ember_lo,
                    slot=SLOT_EMISSIVE,
                    cap_start=True,
                    cap_end=True,
                    emit_alpha=0.88,
                    ao_mode=0.0,
                )

    # ------------------------------------------------------------------
    # V3 Blade-Streamline Conformal CAD Primitives (Zero Jitter, Mitered, Arclength Uniform)
    # ------------------------------------------------------------------
    def build_streamline_bed_and_mortise_xz(
        self,
        zs: np.ndarray,
        xL_fn,
        xR_fn,
        side: int,
        bed_hi: tuple[float, float, float],
        bed_lo: tuple[float, float, float],
        mort_hi: tuple[float, float, float] = (0.28, 0.26, 0.24),
        mort_lo: tuple[float, float, float] = (0.11, 0.10, 0.095),
        bed_h: float | None = None,
        mortise_n: int = 44,
    ):
        """Asymmetric blade-streamline enamel bed + mitered stone mortise channel."""
        bh = self.bed_h if bed_h is None else bed_h
        z0, z1 = float(zs[0]), float(zs[-1])
        lat_u = np.array([-0.96, -0.72, -0.45, -0.22, -0.07, 0.0, 0.07, 0.22, 0.45, 0.72, 0.96])

        tip_b = self.project_xz(0.5 * (float(xL_fn(z0)) + float(xR_fn(z0))), z0, bh, side, bed_hi, bed_lo)
        tip_t = self.project_xz(0.5 * (float(xL_fn(z1)) + float(xR_fn(z1))), z1, bh, side, bed_hi, bed_lo)
        rings = []
        for iz in range(1, len(zs) - 1):
            zv = float(zs[iz])
            xl = float(xL_fn(zv))
            xr = float(xR_fn(zv))
            if xl > xr:
                xm = 0.5 * (xl + xr)
                xl, xr = xm - 0.02, xm + 0.02
            xm = 0.5 * (xl + xr)
            hw = max(0.02, 0.5 * (xr - xl))
            ring = []
            for st in [-1.01] + list(lat_u) + [1.01]:
                xv = xm + float(st) * hw
                h_v = -0.036 if abs(st) > 0.97 else (bh + 0.008 * ((abs(st) / 0.96) ** 1.6))
                ring.append(self.project_xz(xv, zv, h_v, side, bed_hi, bed_lo))
            rings.append(ring)

        for j in range(len(rings[0]) - 1):
            self.add_face([tip_b, rings[0][j], rings[0][j + 1]], SLOT_BED, side, smooth=True)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(len(r0) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_BED, side, smooth=True)
        for j in range(len(rings[-1]) - 1):
            self.add_face([rings[-1][j], tip_t, rings[-1][j + 1]], SLOT_BED, side, smooth=True)

        zs_r = np.linspace(z0 + 0.06, z1 - 0.06, mortise_n)
        zs_l = np.linspace(z1 - 0.06, z0 + 0.06, mortise_n)
        contour = (
            [(0.5 * (float(xL_fn(z0)) + float(xR_fn(z0))), z0)]
            + [(float(xR_fn(float(zv))) + 0.015, float(zv)) for zv in zs_r]
            + [(0.5 * (float(xL_fn(z1)) + float(xR_fn(z1))), z1)]
            + [(float(xL_fn(float(zv))) - 0.015, float(zv)) for zv in zs_l]
        )
        n = len(contour)
        miters = compute_miter_normals_xz(contour, closed=True, miter_limit=1.65)
        m_prof = [(+0.048, +0.012), (+0.028, +0.022), (-0.018, -0.028)]
        m_rings = []
        for i in range(n):
            cx_p, cz_p = contour[i]
            nx, nz_v, mscale = miters[i]
            # Wait: contour goes bottom->right(+X)->top->left(-X), which is CCW; (-ez, ex) points inward, so outward is -(nx, nz_v)
            ox, oz = -nx * mscale, -nz_v * mscale
            m_rings.append(
                [self.project_xz(cx_p + ox * oc, cz_p + oz * oc, hc, side, mort_hi, mort_lo) for oc, hc in m_prof]
            )
        for i in range(n):
            r0, r1 = m_rings[i], m_rings[(i + 1) % n]
            for j in range(len(m_prof) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_BED, side, smooth=True)

    def add_bevel_rail_xz(
        self,
        pts_xz: list[tuple[float, float]],
        hw_vals: list[float] | float,
        h_vals: list[float] | float,
        side: int,
        hi_rgb: tuple[float, float, float],
        lo_rgb: tuple[float, float, float],
        slot: int = SLOT_METAL,
        closed: bool = False,
        cap_start: bool = False,
        cap_end: bool = False,
        double_step: bool = False,
        grooved_celtic: bool = False,
        emit_alpha: float = 1.0,
        ao_mode: float = 1.0,
        resample_ds: float = 0.20,
        taper_start_frac: float = 0.0,
        taper_end_frac: float = 0.0,
        miter_limit: float = 1.65,
    ):
        """Arclength-resampled, miter-clamped constant-width CNC rail in blade-local (x, z)."""
        if len(pts_xz) < 2:
            return
        hw_in = [float(hw_vals)] * len(pts_xz) if isinstance(hw_vals, (int, float)) else list(hw_vals)
        h_in = [float(h_vals)] * len(pts_xz) if isinstance(h_vals, (int, float)) else list(h_vals)

        if resample_ds > 0.0:
            pts_u, sc_u = resample_curve_and_scalars_xz(pts_xz, [hw_in, h_in], ds_cm=resample_ds, closed=closed)
            hw_u, h_u = sc_u[0], sc_u[1]
        else:
            pts_u, hw_u, h_u = list(pts_xz), hw_in, h_in

        n = len(pts_u)
        if n < 2:
            return

        if grooved_celtic:
            profile = [
                (-1.08, True, -0.038, 0.08),
                (-0.96, True, +0.036, 0.20),
                (-0.84, False, 0.86, 0.65),
                (-0.58, False, 1.00, 1.00),
                (-0.28, False, 0.80, 0.42),
                (0.00, False, 0.68, 0.18),
                (+0.28, False, 0.80, 0.42),
                (+0.58, False, 1.00, 1.00),
                (+0.84, False, 0.86, 0.65),
                (+0.96, True, +0.036, 0.20),
                (+1.08, True, -0.038, 0.08),
            ]
            crease_js = (1, 2, 3, 4, 5, 6, 7, 8, 9)
        elif double_step:
            profile = [
                (-1.07, True, -0.035, 0.12),
                (-0.98, True, +0.038, 0.25),
                (-0.84, False, 0.80, 0.42),
                (-0.68, False, 0.93, 0.94),
                (-0.32, False, 0.82, 0.28),
                (0.00, False, 1.00, 1.00),
                (+0.32, False, 0.82, 0.28),
                (+0.68, False, 0.93, 0.94),
                (+0.84, False, 0.80, 0.42),
                (+0.98, True, +0.038, 0.25),
                (+1.07, True, -0.035, 0.12),
            ]
            crease_js = (1, 2, 3, 4, 5, 6, 7, 8, 9)
        else:
            profile = [
                (-1.07, True, -0.035, 0.12),
                (-0.98, True, +0.038, 0.24),
                (-0.82, False, 0.82, 0.45),
                (-0.52, False, 0.92, 0.92),
                (0.00, False, 1.00, 1.00),
                (+0.52, False, 0.92, 0.92),
                (+0.82, False, 0.82, 0.45),
                (+0.98, True, +0.038, 0.24),
                (+1.07, True, -0.035, 0.12),
            ]
            crease_js = (1, 2, 3, 4, 5, 6, 7)

        miters = compute_miter_normals_xz(pts_u, closed=closed, miter_limit=miter_limit)
        rings = []
        for i in range(n):
            t_arc = i / float(max(1, n - 1))
            tap_s = _smoothstep01(t_arc / max(1e-4, taper_start_frac)) if taper_start_frac > 0.0 and not closed else 1.0
            tap_e = _smoothstep01((1.0 - t_arc) / max(1e-4, taper_end_frac)) if taper_end_frac > 0.0 and not closed else 1.0
            tap = min(tap_s, tap_e)

            x_c, z_c = pts_u[i]
            nx, nz_v, mscale = miters[i]
            hw = max(0.006, float(hw_u[i]) * (0.55 + 0.45 * tap))
            H_base = float(h_u[i])
            H = H_base * tap + (self.bed_h * 0.55) * (1.0 - tap)
            ring = []
            for off_n, is_abs, h_par, pat in profile:
                if is_abs:
                    h_p = float(h_par)
                else:
                    h_p = max(0.022 if tap > 0.5 else -0.010, H * float(h_par))
                c_mix = lerp_rgb(lo_rgb, hi_rgb, pat)
                off_cm = off_n * hw * mscale
                ring.append(self.project_xz(x_c + nx * off_cm, z_c + nz_v * off_cm, h_p, side, c_mix, lo_rgb, emit_alpha, ao_mode))
            rings.append(ring)

        m = len(profile)
        i_end = n if closed else (n - 1)
        for i in range(i_end):
            r0 = rings[i]
            r1 = rings[(i + 1) % n]
            for j in range(m - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], slot, side, smooth=True)
            for cj in crease_js:
                e = self.bm.edges.get((r0[cj][0], r1[cj][0]))
                if e is not None:
                    e.smooth = False

        if not closed and cap_start:
            self.add_face([rings[0][k] for k in range(m)][::-1], slot, side, smooth=False)
        if not closed and cap_end:
            self.add_face([rings[-1][k] for k in range(m)], slot, side, smooth=False)

    def add_clean_plume_xz(
        self,
        pts_xz: list[tuple[float, float]],
        wl_max: float,
        wr_max: float,
        h_max: float,
        side: int,
        hi_rgb: tuple[float, float, float],
        lo_rgb: tuple[float, float, float],
        bed_h: float | None = None,
        root_bury: bool = True,
        tip_sharp: bool = True,
        emissive_seam: bool = False,
        emissive_rgb: tuple[float, float, float] = (1.0, 0.56, 0.10),
        emissive_val: float = 0.85,
        resample_ds: float = 0.20,
        smooth_crest: bool = False,
    ):
        """Zero-jitter sculpted architectural golden plume with crisp concave flutes and rachis quill."""
        if len(pts_xz) < 3:
            return
        bh = self.bed_h if bed_h is None else bed_h
        total_len = sum(math.hypot(pts_xz[i + 1][0] - pts_xz[i][0], pts_xz[i + 1][1] - pts_xz[i][1]) for i in range(len(pts_xz) - 1))
        if resample_ds > 0.0:
            eff_ds = min(float(resample_ds), max(0.06, total_len / 10.0))
            pts_u = resample_arclength_xz(pts_xz, ds_cm=eff_ds, closed=False)
        else:
            pts_u = list(pts_xz)
        n = len(pts_u)
        if n < 3:
            return

        prof_spec = [
            (-1.06, True, -0.036, 0.08),
            (-0.94, False, 0.48, 0.22),
            (-0.58, False, 0.66, 0.38),
            (-0.32, False, 0.85, 0.86),
            (-0.14, False, 0.75, 0.32),
            (0.00, False, 1.00, 1.00),
            (+0.14, False, 0.75, 0.32),
            (+0.32, False, 0.85, 0.86),
            (+0.58, False, 0.66, 0.38),
            (+0.94, False, 0.48, 0.24),
            (+1.06, True, -0.036, 0.08),
        ]
        crease_js = (1, 2, 3, 4, 5, 6, 7, 8, 9)
        miters = compute_miter_normals_xz(pts_u, closed=False, miter_limit=1.55)

        rings = []
        for i in range(n):
            tf = i / float(max(1, n - 1))
            # Sharp sleek crescent plume width envelope converging smoothly to a razor needle tip
            env_w = max(0.02 if not tip_sharp else 0.008, (math.sin(tf * math.pi) ** 0.68) * ((max(0.02, 1.0 - 0.96 * tf)) ** 0.45))
            if not root_bury and tf < 0.25:
                env_w = max(env_w, 0.62)
            wl = 0.002 if (tip_sharp and i == n - 1) else max(0.003, wl_max * env_w)
            wr = 0.002 if (tip_sharp and i == n - 1) else max(0.003, wr_max * env_w)

            root_ramp = _smoothstep01(tf / 0.16) if root_bury else 1.0
            tip_ramp = _smoothstep01((1.0 - tf) / 0.20) if tip_sharp else 1.0
            H = bh + (h_max - bh) * (0.24 + 0.76 * (math.sin(tf * math.pi) ** 0.62)) * root_ramp * (0.34 + 0.66 * tip_ramp)
            if root_bury and tf < 0.10:
                H = bh * 0.65
            if tip_sharp and i == n - 1:
                H = bh * 0.72

            x_c, z_c = pts_u[i]
            nx, nz_v, mscale = miters[i]
            ring = []
            for off, is_abs, h_par, pat in prof_spec:
                w = wl if off < 0.0 else wr
                h_p = float(h_par) if is_abs else max(0.020 if tf > 0.10 else -0.008, H * float(h_par))
                c_mix = lerp_rgb(lo_rgb, hi_rgb, pat)
                off_cm = off * w * mscale
                ring.append(self.project_xz(x_c + nx * off_cm, z_c + nz_v * off_cm, h_p, side, c_mix, lo_rgb, smooth_crest=smooth_crest))
            rings.append(ring)

        m = len(prof_spec)
        for i in range(n - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(m - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_METAL, side, smooth=True)
            for cj in crease_js:
                e = self.bm.edges.get((r0[cj][0], r1[cj][0]))
                if e is not None:
                    e.smooth = False
        self.add_face([rings[0][k] for k in range(m)][::-1], SLOT_METAL, side, smooth=False)
        self.add_face([rings[-1][k] for k in range(m)], SLOT_METAL, side, smooth=False)

        if emissive_seam and n >= 6:
            sub = pts_u[max(1, int(n * 0.12)) : max(4, int(n * 0.44))]
            if len(sub) >= 2:
                self.add_bevel_rail_xz(
                    sub,
                    0.015,
                    bh + 0.068,
                    side,
                    emissive_rgb,
                    emissive_rgb,
                    slot=SLOT_EMISSIVE,
                    cap_start=True,
                    cap_end=True,
                    emit_alpha=min(1.0, emissive_val / 2.4),
                    ao_mode=0.0,
                    resample_ds=0.0,
                )

    def add_machined_obsidian_plate_xz(
        self,
        outer_poly_xz: list[tuple[float, float]],
        ridge_pts_xz: list[tuple[float, float]],
        rim_w_cm: float,
        h_rim: float,
        h_peak: float,
        side: int,
        steel_hi: tuple[float, float, float],
        steel_lo: tuple[float, float, float],
        obs_hi: tuple[float, float, float],
        obs_lo: tuple[float, float, float],
        bed_h: float | None = None,
        ember_v_wings: bool = False,
        ember_hi: tuple[float, float, float] = (1.00, 0.44, 0.05),
        ember_lo: tuple[float, float, float] = (0.48, 0.09, 0.01),
    ):
        """Zero-jitter CNC-machined faceted obsidian armor plate with crisp constant-width steel chamfer rim."""
        bh = self.bed_h if bed_h is None else bed_h
        if len(outer_poly_xz) < 3 or len(ridge_pts_xz) < 1:
            return

        # Clean near-duplicate vertices
        cleaned = []
        for p in outer_poly_xz:
            if not cleaned or math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) >= 0.04:
                cleaned.append((float(p[0]), float(p[1])))
        if len(cleaned) >= 2 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) < 0.04:
            cleaned.pop()
        n = len(cleaned)
        if n < 3:
            return

        area2 = sum(
            cleaned[i][0] * cleaned[(i + 1) % n][1] - cleaned[(i + 1) % n][0] * cleaned[i][1]
            for i in range(n)
        )
        poly = cleaned if area2 > 0.0 else list(reversed(cleaned))
        miters = compute_miter_normals_xz(poly, closed=True, miter_limit=1.65)

        in_pts = []
        sk_pts = []
        for i in range(n):
            p = poly[i]
            nx, nz_v, mscale = miters[i]
            d_ridge = min(math.hypot(p[0] - r[0], p[1] - r[1]) for r in ridge_pts_xz)
            # Clamp local rim width only near tight acute corners so inner ring never inverts
            eff_rim = min(float(rim_w_cm), max(0.022, 0.72 * d_ridge))
            sc = eff_rim * mscale
            in_pts.append((p[0] + nx * sc, p[1] + nz_v * sc))
            sk_pts.append((p[0] - nx * (eff_rim * 0.25), p[1] - nz_v * (eff_rim * 0.25)))

        ring_sk = [self.project_xz(u, z, -0.036, side, steel_lo, steel_lo) for u, z in sk_pts]
        ring_bs = [self.project_xz(u, z, max(0.024, bh), side, steel_lo, steel_lo) for u, z in poly]
        ring_lip = [
            self.project_xz(
                in_pts[i][0] * 0.35 + poly[i][0] * 0.65,
                in_pts[i][1] * 0.35 + poly[i][1] * 0.65,
                h_rim,
                side,
                steel_hi,
                steel_lo,
            )
            for i in range(n)
        ]
        steel_top = lerp_rgb(steel_lo, steel_hi, 0.85)
        ring_top = [
            self.project_xz(
                in_pts[i][0] * 0.74 + poly[i][0] * 0.26,
                in_pts[i][1] * 0.74 + poly[i][1] * 0.26,
                h_rim * 0.97,
                side,
                steel_top,
                steel_lo,
            )
            for i in range(n)
        ]
        ring_in_m = [self.project_xz(in_pts[i][0], in_pts[i][1], h_rim * 0.82, side, steel_lo, steel_lo) for i in range(n)]
        ring_in_o = [self.project_xz(in_pts[i][0], in_pts[i][1], h_rim * 0.82, side, obs_lo, obs_lo) for i in range(n)]

        for i in range(n):
            i2 = (i + 1) % n
            self.add_face([ring_sk[i], ring_bs[i], ring_bs[i2], ring_sk[i2]], SLOT_METAL, side, smooth=False)
            self.add_face([ring_bs[i], ring_lip[i], ring_lip[i2], ring_bs[i2]], SLOT_METAL, side, smooth=False)
            self.add_face([ring_lip[i], ring_top[i], ring_top[i2], ring_lip[i2]], SLOT_METAL, side, smooth=False)
            self.add_face([ring_top[i], ring_in_m[i], ring_in_m[i2], ring_top[i2]], SLOT_METAL, side, smooth=False)

        nr = len(ridge_pts_xz)
        v_ridge = []
        for j, (ru, rz) in enumerate(ridge_pts_xz):
            t_r = abs((j / float(max(1, nr - 1))) - 0.5) * 2.0
            h_r = max(h_rim + 0.025, h_peak * (1.0 - 0.12 * (t_r ** 1.5)))
            v_ridge.append(self.project_xz(ru, rz, h_r, side, obs_hi, obs_lo))

        map_j = [
            min(range(nr), key=lambda j: (in_pts[i][0] - ridge_pts_xz[j][0]) ** 2 + (in_pts[i][1] - ridge_pts_xz[j][1]) ** 2)
            for i in range(n)
        ]
        obs_mid_c = lerp_rgb(obs_lo, obs_hi, 0.52)
        hm = 0.52 * (h_rim * 0.84) + 0.48 * h_peak
        mid_coords = []
        ring_mid_o = []
        for i in range(n):
            j = map_j[i]
            mu = 0.56 * in_pts[i][0] + 0.44 * ridge_pts_xz[j][0]
            mz = 0.56 * in_pts[i][1] + 0.44 * ridge_pts_xz[j][1]
            mid_coords.append((mu, mz))
            ring_mid_o.append(self.project_xz(mu, mz, hm, side, obs_mid_c, obs_lo))

        for i in range(n):
            i2 = (i + 1) % n
            self.add_face([ring_in_o[i], ring_in_o[i2], ring_mid_o[i2], ring_mid_o[i]], SLOT_BED, side, smooth=False)
            j0, j1 = map_j[i], map_j[i2]
            if j0 == j1:
                self.add_face([ring_mid_o[i], ring_mid_o[i2], v_ridge[j0]], SLOT_BED, side, smooth=False)
            else:
                step = 1 if j1 > j0 else -1
                cur = j0
                while cur != j1:
                    nxt = cur + step
                    self.add_face([ring_mid_o[i], v_ridge[nxt], v_ridge[cur]], SLOT_BED, side, smooth=False)
                    cur = nxt
                self.add_face([ring_mid_o[i], ring_mid_o[i2], v_ridge[j1]], SLOT_BED, side, smooth=False)

        if ember_v_wings and n >= 4:
            i_apex = max(range(n), key=lambda k: poly[k][1])
            p0_m = mid_coords[i_apex]
            for i_side in ((i_apex - 1) % n, (i_apex + 1) % n):
                p1_m = mid_coords[i_side]
                if math.hypot(p1_m[0] - p0_m[0], p1_m[1] - p0_m[1]) < 0.35:
                    continue
                em_pts = [
                    (p0_m[0] + (p1_m[0] - p0_m[0]) * f, p0_m[1] + (p1_m[1] - p0_m[1]) * f)
                    for f in (0.18, 0.50, 0.82)
                ]
                self.add_precision_ember_channel_xz(
                    em_pts,
                    [0.014, 0.020, 0.011],
                    [hm + 0.004, hm + 0.004, hm + 0.004],
                    side,
                    ember_hi,
                    ember_lo,
                    glow_alpha=0.96,
                )

    def add_precision_ember_channel_xz(
        self,
        pts_xz: list[tuple[float, float]],
        hw_vals: list[float] | float,
        h_vals: list[float] | float,
        side: int,
        ember_hi: tuple[float, float, float] = (1.00, 0.46, 0.06),
        ember_lo: tuple[float, float, float] = (0.50, 0.09, 0.01),
        glow_alpha: float = 0.96,
    ):
        """Zero-jitter 7-node precision CNC recessed magma hairline channel flanked by dark basalt lips."""
        n = len(pts_xz)
        if n < 2:
            return
        hw_list = [float(hw_vals)] * n if isinstance(hw_vals, (int, float)) else list(hw_vals)
        h_list = [float(h_vals)] * n if isinstance(h_vals, (int, float)) else list(h_vals)

        rock_lip = (0.018, 0.020, 0.026)
        rock_dark = (0.008, 0.009, 0.012)
        ember_mid = (0.94, 0.34, 0.03)
        prof = [
            (-2.05, -0.014, rock_dark, 1.00),
            (-1.15, +0.014, rock_lip, 1.00),
            (-0.58, +0.005, ember_lo, 0.36),
            (0.00, +0.003, ember_hi, glow_alpha),
            (+0.58, +0.005, ember_lo, 0.36),
            (+1.15, +0.014, rock_lip, 1.00),
            (+2.05, -0.014, rock_dark, 1.00),
        ]
        # Replace middle ember_mid transition implicitly by clean 7-node linear interpolation
        _ = ember_mid
        miters = compute_miter_normals_xz(pts_xz, closed=False, miter_limit=1.60)
        rings = []
        for i in range(n):
            xc, zc = pts_xz[i]
            nx, nz_v, mscale = miters[i]
            hw = max(0.005, hw_list[i])
            H = h_list[i]
            row = []
            for idx_p, (off, dh, rgb, alp) in enumerate(prof):
                is_rock = idx_p in (0, 1, 5, 6)
                lo_c = rock_dark if is_rock else rgb
                ao_m = 1.0 if is_rock else 0.0
                off_cm = off * hw * mscale
                row.append(self.project_xz(xc + nx * off_cm, zc + nz_v * off_cm, max(0.04, H + dh), side, rgb, lo_c, alpha_val=alp, ao_mode=ao_m))
            rings.append(row)

        for i in range(n - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(len(prof) - 1):
                if j in (0, 1, 4, 5):
                    self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_BED, side, smooth=False)
                else:
                    self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_EMISSIVE, side, smooth=True)

    def add_radiant_enamel_pool_xz(
        self,
        x_c: float,
        z_c: float,
        r_u: float,
        r_z: float,
        side: int,
        bed_h: float | None = None,
        n_seg: int = 20,
    ):
        """Recessed soft glowing cyan arcane pool centered at (x_c, z_c) over sapphire bed."""
        bh = (self.bed_h if bed_h is None else bed_h) + 0.024
        c_out = (0.016, 0.038, 0.130)
        c_halo = (0.035, 0.280, 0.760)
        c_mid = (0.140, 0.780, 1.000)
        c_core = (0.680, 0.960, 1.000)

        center = self.project_xz(x_c, z_c, bh + 0.048, side, c_core, c_core, alpha_val=1.0, ao_mode=0.0)
        angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
        specs = [
            (0.22, 0.042, c_core, 1.00),
            (0.48, 0.030, c_mid, 0.78),
            (0.76, 0.014, c_halo, 0.28),
            (1.00, 0.002, c_out, 0.00),
        ]
        rings = []
        for rs, hz, rgb, alp in specs:
            rings.append([
                self.project_xz(
                    x_c + rs * r_u * math.cos(float(a)),
                    z_c + rs * r_z * math.sin(float(a)),
                    bh + hz,
                    side,
                    rgb,
                    rgb,
                    alpha_val=alp,
                    ao_mode=0.0,
                )
                for a in angs
            ])
        for i in range(n_seg):
            i2 = (i + 1) % n_seg
            self.add_face([center, rings[0][i], rings[0][i2]], SLOT_EMISSIVE, side, smooth=True)
            for k in range(len(rings) - 1):
                self.add_face([rings[k][i], rings[k + 1][i], rings[k + 1][i2], rings[k][i2]], SLOT_EMISSIVE, side, smooth=True)

    # ------------------------------------------------------------------
    # Triangulate + Longitudinal EdgeSplit + 24-ray BVHTree AO + Pack "Color"
    # ------------------------------------------------------------------
    def finalize_and_bake_ao(
        self,
        name: str,
        mats: list,
        lp_blade_obj,
        collection,
    ):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts[:], dist=1e-5)
        self.bm.normal_update()

        pre_verts = len(self.bm.verts)
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces[:])
        self.bm.normal_update()

        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        for m in mats:
            mesh.materials.append(m)

        obj = bpy.data.objects.new(name, mesh)
        obj.matrix_world = lp_blade_obj.matrix_world.copy()
        collection.objects.link(obj)

        # EdgeSplit strictly along sharp longitudinal feature ridges
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        es_mod = obj.modifiers.new("SharpLines", "EDGE_SPLIT")
        es_mod.use_edge_angle = False
        es_mod.use_edge_sharp = True
        bpy.ops.object.modifier_apply(modifier=es_mod.name)

        # Offline 24-Ray Cosine-Hemisphere BVHTree AO Bake
        bm_bvh = bmesh.new()
        bm_bvh.from_mesh(lp_blade_obj.data)
        bm_bvh.from_mesh(obj.data)
        bvh = BVHTree.FromBMesh(bm_bvh)
        bm_bvh.free()

        obj.data.update()
        verts = obj.data.vertices
        v_aos = np.ones(len(verts), dtype=np.float32)
        for vi, v in enumerate(verts):
            n = v.normal.normalized()
            if n.length_squared < 0.5:
                continue
            ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            tx = n.cross(ref).normalized()
            ty = n.cross(tx).normalized()
            origin = v.co + n * 0.012
            hits = 0
            for dx, dy, dz in HEMI_DIRS:
                rdir = (tx * dx + ty * dy + n * dz).normalized()
                loc_h, _n_h, _idx_h, _d_h = bvh.ray_cast(origin, rdir, 0.55)
                if loc_h is not None:
                    hits += 1
            v_aos[vi] = max(0.12, 1.0 - (hits / float(len(HEMI_DIRS))) * 0.88)

        # Pack canonical UE5 BYTE_COLOR CORNER attribute "Color"
        col_attr = obj.data.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        temp_hi = obj.data.color_attributes.get("TempHiCol")
        temp_lo = obj.data.color_attributes.get("TempLoCol")

        for poly in obj.data.polygons:
            slot = poly.material_index
            for li in poly.loop_indices:
                vi = obj.data.loops[li].vertex_index
                ao = float(v_aos[vi])
                hr, hg, hb, ha = temp_hi.data[li].color
                lr, lg, lb, ao_mode = temp_lo.data[li].color
                if slot == SLOT_EMISSIVE or ao_mode < 0.5:
                    col_attr.data[li].color = (min(1.0, max(0.0, hr)), min(1.0, max(0.0, hg)), min(1.0, max(0.0, hb)), min(1.0, max(0.0, ha)))
                else:
                    # Patina blends crevices subtly by BVH AO while storing AO in Alpha for UE5 SM6 AO channel!
                    cr_t = min(1.0, max(0.0, (ao - 0.12) / 0.88))
                    rr = lr + (hr - lr) * cr_t
                    rg = lg + (hg - lg) * cr_t
                    rb = lb + (hb - lb) * cr_t
                    col_attr.data[li].color = (min(1.0, max(0.0, rr)), min(1.0, max(0.0, rg)), min(1.0, max(0.0, rb)), ao)

        if temp_hi:
            obj.data.color_attributes.remove(temp_hi)
        if temp_lo:
            obj.data.color_attributes.remove(temp_lo)
        obj.data.color_attributes.active_color = col_attr
        obj.data.color_attributes.render_color_index = obj.data.color_attributes.find("Color")

        n_tris = len(obj.data.polygons)
        slot_counts = {0: 0, 1: 0, 2: 0}
        for p in obj.data.polygons:
            slot_counts[p.material_index] = slot_counts.get(p.material_index, 0) + 1

        stats = {
            "triangles": int(n_tris),
            "vertices": int(len(verts)),
            "pre_edgesplit_verts": int(pre_verts),
            "slot_tris": {
                "metal": int(slot_counts.get(0, 0)),
                "bed": int(slot_counts.get(1, 0)),
                "emissive": int(slot_counts.get(2, 0)),
            },
            "ao_mean": round(float(v_aos.mean()), 4),
            "ao_min": round(float(v_aos.min()), 4),
            "visible_clearance_min_cm": round(min(self.clearance_visible), 4) if self.clearance_visible else None,
            "visible_clearance_max_cm": round(max(self.clearance_visible), 4) if self.clearance_visible else None,
            "skirt_buried_count": int(self.skirt_count),
            "skirt_min_cm": round(float(self.skirt_min), 4),
            "hole_intrusion_verts": int(self.hole_intrusions),
        }
        return obj, stats


# ------------------------------------------------------------------
# Cycles OPTIX Materials Matching UE 5.8 3 Shared SM6 Shaders 1:1
# ------------------------------------------------------------------
def create_ue5_parity_materials():
    # 0: M_CrystalRuneRelief_Metal
    m_met = bpy.data.materials.new("M_CrystalRuneRelief_Metal")
    nt = m_met.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vc = nt.nodes.new("ShaderNodeAttribute")
    vc.attribute_name = "Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vc.outputs["Color"], sep.inputs["Color"])
    lum = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(vc.outputs["Color"], lum.inputs["Color"])

    mix_r = nt.nodes.new("ShaderNodeMix")
    mix_r.data_type = "FLOAT"
    mix_r.inputs["A"].default_value = 0.42
    mix_r.inputs["B"].default_value = 0.18
    nt.links.new(lum.outputs["Val"], mix_r.inputs["Factor"])

    coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 480.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.016
    bump.inputs["Distance"].default_value = 0.0001
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])

    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Coat Weight"].default_value = 0.08
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(mix_r.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # 1: M_CrystalRuneRelief_Bed (dark obsidian glossy vs matte ivory mortise skirt)
    m_bed = bpy.data.materials.new("M_CrystalRuneRelief_Bed")
    nt_b = m_bed.node_tree
    nt_b.nodes.clear()
    out_b = nt_b.nodes.new("ShaderNodeOutputMaterial")
    bsdf_b = nt_b.nodes.new("ShaderNodeBsdfPrincipled")
    vc_b = nt_b.nodes.new("ShaderNodeAttribute")
    vc_b.attribute_name = "Color"

    lum_b = nt_b.nodes.new("ShaderNodeRGBToBW")
    nt_b.links.new(vc_b.outputs["Color"], lum_b.inputs["Color"])
    ramp_r = nt_b.nodes.new("ShaderNodeMapRange")
    ramp_r.inputs["From Min"].default_value = 0.05
    ramp_r.inputs["From Max"].default_value = 0.25
    ramp_r.inputs["To Min"].default_value = 0.44
    ramp_r.inputs["To Max"].default_value = 0.62
    nt_b.links.new(lum_b.outputs["Val"], ramp_r.inputs["Value"])

    bsdf_b.inputs["Metallic"].default_value = 0.05
    bsdf_b.inputs["Specular IOR Level"].default_value = 0.35
    nt_b.links.new(vc_b.outputs["Color"], bsdf_b.inputs["Base Color"])
    nt_b.links.new(ramp_r.outputs["Result"], bsdf_b.inputs["Roughness"])
    nt_b.links.new(bsdf_b.outputs["BSDF"], out_b.inputs["Surface"])

    # 2: M_CrystalRuneRelief_Emissive (radiant cyan pools, cabochons & magma fissure bleed)
    m_em = bpy.data.materials.new("M_CrystalRuneRelief_Emissive")
    nt_e = m_em.node_tree
    nt_e.nodes.clear()
    out_e = nt_e.nodes.new("ShaderNodeOutputMaterial")
    bsdf_e = nt_e.nodes.new("ShaderNodeBsdfPrincipled")
    vc_e = nt_e.nodes.new("ShaderNodeAttribute")
    vc_e.attribute_name = "Color"

    pow_e = nt_e.nodes.new("ShaderNodeMath")
    pow_e.operation = "POWER"
    pow_e.inputs[1].default_value = 1.15
    nt_e.links.new(vc_e.outputs["Alpha"], pow_e.inputs[0])

    mul_e = nt_e.nodes.new("ShaderNodeMath")
    mul_e.operation = "MULTIPLY"
    mul_e.inputs[1].default_value = 2.4
    nt_e.links.new(pow_e.outputs["Value"], mul_e.inputs[0])

    rgh_e = nt_e.nodes.new("ShaderNodeMapRange")
    rgh_e.inputs["From Min"].default_value = 0.0
    rgh_e.inputs["From Max"].default_value = 1.0
    rgh_e.inputs["To Min"].default_value = 0.32
    rgh_e.inputs["To Max"].default_value = 0.05
    nt_e.links.new(vc_e.outputs["Alpha"], rgh_e.inputs["Value"])

    bsdf_e.inputs["Metallic"].default_value = 0.0
    bsdf_e.inputs["IOR"].default_value = 1.78
    bsdf_e.inputs["Coat Weight"].default_value = 0.85
    bsdf_e.inputs["Coat Roughness"].default_value = 0.04
    nt_e.links.new(vc_e.outputs["Color"], bsdf_e.inputs["Base Color"])
    nt_e.links.new(rgh_e.outputs["Result"], bsdf_e.inputs["Roughness"])
    nt_e.links.new(vc_e.outputs["Color"], bsdf_e.inputs["Emission Color"])
    nt_e.links.new(mul_e.outputs["Value"], bsdf_e.inputs["Emission Strength"])
    nt_e.links.new(bsdf_e.outputs["BSDF"], out_e.inputs["Surface"])

    return [m_met, m_bed, m_em]


def create_white_crystal_material(base_diffuse_path: Path):
    m = bpy.data.materials.new("M_CrystalDagger")
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if base_diffuse_path.exists():
        img = bpy.data.images.load(str(base_diffuse_path))
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.72, 0.70, 0.65, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.25
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m
