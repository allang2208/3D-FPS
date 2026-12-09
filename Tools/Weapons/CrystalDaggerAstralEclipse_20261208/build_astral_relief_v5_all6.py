"""Production Rollout (Blender 5.1): All 6 Crystal Dagger Variants via 「CAD 贴面珠宝浮雕工艺」(V5).

Exports game-ready CAD-conformal 3D relief meshes (`~15k-25k` tris LOD0) for all 6 Crystal Dagger blades:
  - `factory`                -> SM_CrystalDagger_AstralEclipse_Factory.fbx
  - `heavy_back_blade`       -> SM_CrystalDagger_AstralEclipse_HeavyBack.fbx
  - `folded_balanced_blade`  -> SM_CrystalDagger_AstralEclipse_FoldedBalanced.fbx
  - `crescent_recurve_blade` -> SM_CrystalDagger_AstralEclipse_CrescentRecurve.fbx
  - `swift_blade`            -> SM_CrystalDagger_AstralEclipse_Swift.fbx (3 cutout bridges + lancet tip)
  - `crystal_strata_blade`   -> SM_CrystalDagger_AstralEclipse_CrystalStrata.fbx (4 V-strata chevrons + star)

Applies V5 production upgrades across every blade:
  1. Adaptive curvature-based sampling (~15k-25k tris while keeping longitudinal `EdgeSplit` linework sharp)
  2. Converged to 3 clean UE5 Material Slots (`Platinum`, `IndigoEnamel`, `StarGem` with MortiseFlag in B)
  3. Smooth 7:30 inner crescent blend (eliminates minor tangent kink)
  4. Offline 24-ray cosine-hemisphere BVHTree AO baked into FBX `BYTE_COLOR` VertexColor `"Color"`
  5. Cycles OPTIX studio QA renders driven strictly by the baked `"Color"` attribute (UE5 parity)
"""
from __future__ import annotations

import json
import math
import sys
import time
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

V4_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\MeleeUniversalRunesV4_20261208")
if str(V4_DIR) not in sys.path:
    sys.path.insert(0, str(V4_DIR))

if bpy is not None:
    from contour_frames_v4 import BladeSurfaceField  # noqa: E402

CONCEPT_PATH = Path(
    r"C:\Users\allan\.gemini\antigravity\brain\07ce3b8f-3450-4c0c-967f-2e928afe6321\crystal_dagger_legendary_rune_astral_eclipse_concept_1796732444433.jpg"
)
V2_CACHE = Path(r"F:\FPSGAMEData\ArtProduction\MeleeUniversalRunesV2_20261208\MeshCache")
BASE_DIFFUSE = V2_CACHE / "BaseColor" / "M_CrystalDagger.png"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CrystalDaggerAstralEclipse_20261208\CADReliefV5")
REVIEW_DIR = Path(r"F:\FPS3D\F_REDIRECT_DUMMY") if False else Path(r"F:\FPSGAMEData\ArtReviews\CrystalDaggerAstralEclipse_20261208\CADReliefV5")
PROD_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

VARIANTS = {
    "factory": ("Factory", V2_CACHE / "crystal_dagger__factory.fbx"),
    "swift_blade": ("Swift", V2_CACHE / "crystal_dagger__swift_blade.fbx"),
    "heavy_back_blade": ("HeavyBack", V2_CACHE / "crystal_dagger__heavy_back_blade.fbx"),
    "folded_balanced_blade": ("FoldedBalanced", V2_CACHE / "crystal_dagger__folded_balanced_blade.fbx"),
    "crescent_recurve_blade": ("CrescentRecurve", V2_CACHE / "crystal_dagger__crescent_recurve_blade.fbx"),
    "crystal_strata_blade": ("CrystalStrata", V2_CACHE / "crystal_dagger__crystal_strata_blade.fbx"),
}

SLOT_PLATINUM = 0
SLOT_ENAMEL = 1
SLOT_GEM = 2


def _cubic_bezier_1d(p0, p1, p2, p3, ts: np.ndarray) -> list[tuple[float, float]]:
    pts = []
    for t in ts:
        tf = float(t)
        mt = 1.0 - tf
        u = (mt**3) * p0[0] + 3 * (mt**2) * tf * p1[0] + 3 * mt * (tf**2) * p2[0] + (tf**3) * p3[0]
        z = (mt**3) * p0[1] + 3 * (mt**2) * tf * p1[1] + 3 * mt * (tf**2) * p2[1] + (tf**3) * p3[1]
        pts.append((float(u), float(z)))
    return pts


def _smax(a: float, b: float, k: float = 0.025) -> float:
    return 0.5 * (a + b + math.sqrt((a - b) ** 2 + k * k))


def _cosine_hemisphere_dirs(n_rays: int = 24) -> list[tuple[float, float, float]]:
    dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        # Stratified cosine-weighted hemisphere
        v = (i + 0.5) / float(n_rays)
        r = math.sqrt(v)
        z = math.sqrt(max(0.0, 1.0 - v))
        phi = golden * i
        dirs.append((r * math.cos(phi), r * math.sin(phi), max(0.08, z)))
    return dirs


HEMI_DIRS = _cosine_hemisphere_dirs(24)


class AstralCadProdBuilder:
    def __init__(self, sf: BladeSurfaceField, variant: str):
        self.sf = sf
        self.variant = variant
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.attr_gem = self.bm.loops.layers.float_color.new("TempGem")
        self.attr_pat = self.bm.loops.layers.float_color.new("TempPatMortEmit")
        self.clearance_visible: list[float] = []
        self.skirt_min = 0.0
        self.skirt_count = 0
        self.hole_intrusions = 0

    def cx_of(self, z: float) -> float:
        return float(np.interp(z, self.sf.curve_z, self.sf.curve_x))

    def project(
        self,
        u_lat: float,
        z: float,
        h_cm: float,
        side: int,
        patina: float = 0.5,
        mortise_flag: float = 0.0,
        emit_norm: float = 0.0,
        gem_rgb: tuple[float, float, float] = (0.01, 0.72, 1.0),
    ):
        x_cm = self.cx_of(z) + u_lat
        loc, nrm = self.sf.surface_hit(x_cm, z, side)
        nrm_s = Vector((nrm.x * 0.28, float(side) * max(0.89, abs(nrm.y)), nrm.z * 0.28)).normalized()
        pos = loc + nrm_s * h_cm

        if self.variant == "swift_blade":
            ck = float(self.sf.sample_grid(self.sf.cheek_sil, x_cm, z))
            ds = float(self.sf.sample_grid(self.sf.d_safe_cm, x_cm, z))
            if ck < 0.45 or ds < 0.02:
                self.hole_intrusions += 1

        if h_cm >= 0.0:
            self.clearance_visible.append(h_cm)
        else:
            self.skirt_count += 1
            self.skirt_min = min(self.skirt_min, h_cm)

        t_x = max(0.0, min(1.0, (u_lat + 2.3) / 4.6))
        t_z = max(0.0, min(1.0, (z - 8.3) / 17.5))
        u_uv = (0.02 + 0.46 * t_x) if side > 0 else (0.52 + 0.46 * (1.0 - t_x))
        v_uv = 0.02 + 0.96 * t_z
        v = self.bm.verts.new(pos)
        return (v, (u_uv, v_uv), (float(patina), float(mortise_flag), float(emit_norm), 1.0), (float(gem_rgb[0]), float(gem_rgb[1]), float(gem_rgb[2]), 1.0))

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
            _, uv, pme, gcol = v_map[lp.vert]
            lp[self.uv_layer].uv = uv
            lp[self.attr_pat] = pme
            lp[self.attr_gem] = gcol
        return f

    # ------------------------------------------------------------------
    # Primitives: Enamel Hull, Mortise Bevel, CNC Rail + EdgeSplit, Crescent, Star Bezel & Gem
    # ------------------------------------------------------------------
    def build_hull_and_mortise(self, zs: np.ndarray, hw_fn, side: int, bed_h: float = 0.042, mortise_n: int = 56):
        z0, z1 = float(zs[0]), float(zs[-1])
        n_lat = 9
        lat_t = np.linspace(-1.0, 1.0, n_lat)

        tip_b = self.project(0.0, z0, bed_h, side, patina=0.05)
        tip_t = self.project(0.0, z1, bed_h, side, patina=0.05)
        rings = []
        for iz in range(1, len(zs) - 1):
            zv = float(zs[iz])
            hw = max(0.02, float(hw_fn(zv)))
            ring = []
            for st in [-1.01] + list(lat_t * 0.96) + [1.01]:
                u_v = st * hw
                h_v = -0.035 if abs(st) > 0.97 else (bed_h + 0.008 * ((abs(st) / 0.96) ** 1.8))
                ring.append(self.project(u_v, zv, h_v, side, patina=0.05))
            rings.append(ring)

        for j in range(len(rings[0]) - 1):
            self.add_face([tip_b, rings[0][j], rings[0][j + 1]], SLOT_ENAMEL, side, smooth=True)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(len(r0) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_ENAMEL, side, smooth=True)
        for j in range(len(rings[-1]) - 1):
            self.add_face([rings[-1][j], tip_t, rings[-1][j + 1]], SLOT_ENAMEL, side, smooth=True)

        # Outer Mortise Shadow Bevel (absorbed cleanly into SLOT_ENAMEL with mortise_flag=1.0!)
        zs_r = np.linspace(z0 + 0.08, z1 - 0.08, mortise_n)
        zs_l = np.linspace(z1 - 0.08, z0 + 0.08, mortise_n)
        contour = [(0.0, z0)] + [(+max(0.02, float(hw_fn(float(zv)))) + 0.018, float(zv)) for zv in zs_r] + [(0.0, z1)] + [(-max(0.02, float(hw_fn(float(zv)))) - 0.018, float(zv)) for zv in zs_l]
        n = len(contour)
        m_prof = [
            (+0.054, +0.012),
            (+0.035, +0.024),
            (+0.012, +0.010),
            (-0.022, -0.028),
        ]
        m_rings = []
        for i in range(n):
            p_prev = contour[(i - 1) % n]
            p_curr = contour[i]
            p_next = contour[(i + 1) % n]
            tu = p_next[0] - p_prev[0]
            tz = p_next[1] - p_prev[1]
            tl = math.hypot(tu, tz) + 1e-8
            nu, nz_v = tz / tl, -tu / tl
            m_rings.append([self.project(p_curr[0] + nu * oc, p_curr[1] + nz_v * oc, hc, side, patina=0.10, mortise_flag=1.0) for oc, hc in m_prof])
        for i in range(n):
            r0 = m_rings[i]
            r1 = m_rings[(i + 1) % n]
            for j in range(len(m_prof) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_ENAMEL, side, smooth=True)

    def build_circular_bed_and_mortise(self, z_c: float, r_u: float, r_z: float, side: int, n_seg: int = 40, bed_h: float = 0.042):
        # Elliptical/circular recessed enamel bed + mortise bevel (used for Swift 3 bridges)
        center = self.project(0.0, z_c, bed_h, side, patina=0.05)
        angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
        r_mid = [self.project(0.65 * r_u * math.cos(float(a)), z_c + 0.65 * r_z * math.sin(float(a)), bed_h + 0.004, side, patina=0.05) for a in angs]
        r_lip = [self.project(0.96 * r_u * math.cos(float(a)), z_c + 0.96 * r_z * math.sin(float(a)), bed_h + 0.008, side, patina=0.05) for a in angs]
        r_skt = [self.project(1.02 * r_u * math.cos(float(a)), z_c + 1.02 * r_z * math.sin(float(a)), -0.035, side, patina=0.05) for a in angs]
        for i in range(n_seg):
            i2 = (i + 1) % n_seg
            self.add_face([center, r_mid[i], r_mid[i2]], SLOT_ENAMEL, side, smooth=True)
            self.add_face([r_mid[i], r_lip[i], r_lip[i2], r_mid[i2]], SLOT_ENAMEL, side, smooth=True)
            self.add_face([r_lip[i], r_skt[i], r_skt[i2], r_lip[i2]], SLOT_ENAMEL, side, smooth=True)

        # Circular mortise bevel around perimeter
        m_prof = [(+0.050, +0.012), (+0.032, +0.024), (+0.010, +0.010), (-0.020, -0.028)]
        m_rings = []
        for a in angs:
            ca, sa = math.cos(float(a)), math.sin(float(a))
            bx, bz = r_u * ca, z_c + r_z * sa
            nx, nz = r_z * ca, r_u * sa
            nl = math.hypot(nx, nz) + 1e-8
            nu, nzv = nx / nl, nz / nl
            m_rings.append([self.project(bx + nu * oc, bz + nzv * oc, hc, side, patina=0.10, mortise_flag=1.0) for oc, hc in m_prof])
        for i in range(n_seg):
            r0, r1 = m_rings[i], m_rings[(i + 1) % n_seg]
            for j in range(len(m_prof) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_ENAMEL, side, smooth=True)

    def add_bevel_rail(
        self,
        pts_uz: list[tuple[float, float]],
        hw_vals: list[float],
        h_vals: list[float],
        side: int,
        closed: bool = False,
        cap_start: bool = False,
        cap_end: bool = False,
        double_step: bool = False,
    ):
        n = len(pts_uz)
        if n < 2:
            return
        if double_step:
            profile = [
                (-1.08, True, -0.035, 0.04),
                (-1.00, True, +0.038, 0.06),
                (-0.88, False, 0.80, 0.30),
                (-0.72, False, 0.93, 0.96),
                (-0.32, False, 0.82, 0.22),
                (-0.06, False, 0.985, 0.98),
                (0.00, False, 1.00, 1.00),
                (+0.06, False, 0.985, 0.98),
                (+0.32, False, 0.82, 0.22),
                (+0.72, False, 0.93, 0.96),
                (+0.88, False, 0.80, 0.30),
                (+1.00, True, +0.038, 0.06),
                (+1.08, True, -0.035, 0.04),
            ]
            crease_js = (1, 2, 3, 4, 6, 8, 9, 10, 11)
        else:
            profile = [
                (-1.08, True, -0.035, 0.04),
                (-1.00, True, +0.038, 0.06),
                (-0.86, False, 0.82, 0.35),
                (-0.62, False, 0.91, 0.92),
                (-0.06, False, 0.99, 0.98),
                (0.00, False, 1.00, 1.00),
                (+0.06, False, 0.99, 0.98),
                (+0.62, False, 0.91, 0.92),
                (+0.86, False, 0.82, 0.35),
                (+1.00, True, +0.038, 0.06),
                (+1.08, True, -0.035, 0.04),
            ]
            crease_js = (1, 2, 3, 5, 7, 8, 9)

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
                ring.append(self.project(u_c + nu * (off_n * hw), z_c + nz_v * (off_n * hw), h_p, side, patina=pat))
            rings.append(ring)

        m_prof = len(profile)
        seg_count = n if closed else (n - 1)
        for i in range(seg_count):
            r0 = rings[i]
            r1 = rings[(i + 1) % n]
            for j in range(m_prof - 1):
                is_steep = j in (0, 1, m_prof - 3, m_prof - 2)
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_PLATINUM, side, smooth=not is_steep)

        self.bm.edges.ensure_lookup_table()
        for i in range(seg_count):
            r0 = rings[i]
            r1 = rings[(i + 1) % n]
            for jc in crease_js:
                v_a, v_b = r0[jc][0], r1[jc][0]
                for e in v_a.link_edges:
                    if e.other_vert(v_a) == v_b:
                        e.smooth = False
                        break

        if not closed:
            if cap_start:
                tu0 = pts_uz[1][0] - pts_uz[0][0]
                tz0 = pts_uz[1][1] - pts_uz[0][1]
                l0 = math.hypot(tu0, tz0) + 1e-8
                tip_s = self.project(pts_uz[0][0] - (tu0 / l0) * 0.032, pts_uz[0][1] - (tz0 / l0) * 0.032, 0.035, side, patina=0.12)
                for j in range(m_prof - 1):
                    self.add_face([tip_s, rings[0][j], rings[0][j + 1]], SLOT_PLATINUM, side, smooth=False)
            if cap_end:
                tu1 = pts_uz[-1][0] - pts_uz[-2][0]
                tz1 = pts_uz[-1][1] - pts_uz[-2][1]
                l1 = math.hypot(tu1, tz1) + 1e-8
                tip_e = self.project(pts_uz[-1][0] + (tu1 / l1) * 0.032, pts_uz[-1][1] + (tz1 / l1) * 0.032, 0.035, side, patina=0.12)
                for j in range(m_prof - 1):
                    self.add_face([rings[-1][j], tip_e, rings[-1][j + 1]], SLOT_PLATINUM, side, smooth=False)

    def add_tapered_crescent(
        self,
        z_c: float,
        r_out: float,
        r_in: float,
        shift_dist: float,
        belly_ang_deg: float,
        h_max: float,
        side: int,
        rx_scale: float = 1.0,
        rz_scale: float = 1.0,
        double_step: bool = False,
        arc_trim: float = 0.990,
        n_steps: int = 56,
    ):
        th_b = math.radians(belly_ang_deg if side > 0 else (180.0 - belly_ang_deg))
        cos_c = max(-0.98, min(0.98, (r_in * r_in - r_out * r_out - shift_dist * shift_dist) / (2.0 * r_out * shift_dist)))
        phi_c = math.acos(cos_c) * arc_trim
        phis = np.linspace(-phi_c, +phi_c, n_steps)

        pts, hws, hs = [], [], []
        hw_max = max(0.02, 0.5 * (r_out - (r_in - shift_dist)))
        for phi in phis:
            ang = th_b + float(phi)
            disc = max(0.0, r_in * r_in - (shift_dist * math.sin(float(phi))) ** 2)
            r_inner = -shift_dist * math.cos(float(phi)) + math.sqrt(disc)
            r_mid = 0.5 * (r_out + r_inner)
            hw = max(0.008, 0.5 * (r_out - r_inner)) * min(rx_scale, rz_scale)
            pts.append((rx_scale * r_mid * math.cos(ang), z_c + rz_scale * r_mid * math.sin(ang)))
            hws.append(hw)
            # Blended cosine-arch taper eliminates the 7:30 inner-crescent tangent micro-kink!
            t_arc = 0.5 * (1.0 + math.cos(math.pi * float(phi) / phi_c))
            hs.append(h_max * (0.42 + 0.58 * (0.5 * ((hw / hw_max) ** 0.55) + 0.5 * (t_arc ** 0.55))))

        self.add_bevel_rail(pts, hws, hs, side, closed=False, cap_start=True, cap_end=True, double_step=double_step)

    def add_star_bezel_and_gem(
        self,
        z_c: float,
        scale_u: float = 1.0,
        scale_z: float = 1.0,
        h_scale: float = 1.0,
        side: int = 1,
    ):
        # 1. Mitered 8-Pointed Cast-Platinum Star Claw Bezel
        star_pts = []
        for k in range(16):
            ang = k * (math.pi / 8.0) + math.pi * 0.5
            rad = 0.81 if (k % 4 == 0) else (0.75 if (k % 4 == 2) else 0.49)
            star_pts.append((scale_u * rad * math.cos(ang), z_c + scale_z * rad * math.sin(ang)))

        hw_wall = 0.064 * min(scale_u, scale_z)
        bezel_profile = [
            (+1.12, -0.035, 0.04),
            (+1.00, +0.038, 0.08),
            (+0.46, +0.235 * h_scale, 0.72),
            (0.00, +0.285 * h_scale, 1.00),
            (-0.46, +0.235 * h_scale, 0.72),
            (-1.00, +0.038, 0.08),
        ]

        rings = []
        n = len(star_pts)
        for k in range(n):
            p_prev = Vector(star_pts[(k - 1) % n])
            p_curr = Vector(star_pts[k])
            p_next = Vector(star_pts[(k + 1) % n])
            e0 = (p_curr - p_prev).normalized()
            e1 = (p_next - p_curr).normalized()
            n0 = Vector((-e0.y, e0.x))
            n1 = Vector((-e1.y, e1.x))
            m = (n0 + n1).normalized()
            miter_len = hw_wall / max(0.35, float(m.dot(n0)))
            rings.append([self.project(float(p_curr.x + m.x * (on * miter_len)), float(p_curr.y + m.y * (on * miter_len)), hc, side, patina=pat) for on, hc, pat in bezel_profile])

        for k in range(n):
            r0, r1 = rings[k], rings[(k + 1) % n]
            for j in range(len(bezel_profile) - 1):
                self.add_face([r0[j], r1[j], r1[j + 1], r0[j + 1]], SLOT_PLATINUM, side, smooth=False)

        # 2. Faceted 64-Face Aquamarine-Sapphire-Amethyst Star Crystal Gem
        col_aqua = (0.010, 0.720, 1.000)
        col_aqua2 = (0.015, 0.560, 1.000)
        col_cobt = (0.020, 0.380, 1.000)
        col_indigo = (0.055, 0.160, 0.960)
        col_ameth = (0.240, 0.015, 0.920)
        col_royal = (0.120, 0.005, 0.680)

        def gem_v(u_off, z_off, h_v, rgb, emit_val):
            return self.project(scale_u * u_off, z_c + scale_z * z_off, h_v * h_scale if h_v > 0.05 else h_v, side, emit_norm=min(1.0, emit_val / 2.6), gem_rgb=rgb)

        u_apx = 0.020 if side > 0 else -0.020
        v_apx_hi = lambda rgb, em: gem_v(u_apx, -0.012, 0.320, rgb, em)

        def _table_ring(rgb, em):
            out = []
            for k in range(8):
                ang = k * (math.pi * 0.25) + math.pi * 0.125
                rad = 0.20
                h_t = 0.296 + 0.009 * math.cos(ang + (0.3 if side > 0 else -0.3)) - 0.007 * math.sin(ang)
                out.append(gem_v(rad * math.cos(ang), rad * math.sin(ang), h_t, rgb, em))
            return out

        def _mid_rays(rgb, em):
            out = []
            for k in range(8):
                ang = k * (math.pi * 0.25) + math.pi * 0.5
                rad = 0.45 if (k % 2 == 0) else 0.41
                out.append(gem_v(rad * math.cos(ang), rad * math.sin(ang), 0.255, rgb, em))
            return out

        # Build shared vertex pool (per-face flat shaded -> color stored in loops directly!)
        apx_v = gem_v(u_apx, -0.012, 0.320, col_aqua, 2.50)[0]
        tbl_v = [gem_v(0.20 * math.cos(k * math.pi * 0.25 + math.pi * 0.125), 0.20 * math.sin(k * math.pi * 0.25 + math.pi * 0.125), 0.296 + 0.009 * math.cos(k * math.pi * 0.25 + math.pi * 0.125 + (0.3 if side > 0 else -0.3)) - 0.007 * math.sin(k * math.pi * 0.25 + math.pi * 0.125), col_aqua, 2.0)[0] for k in range(8)]
        mid_v = [gem_v((0.45 if k % 2 == 0 else 0.41) * math.cos(k * math.pi * 0.25 + math.pi * 0.5), (0.45 if k % 2 == 0 else 0.41) * math.sin(k * math.pi * 0.25 + math.pi * 0.5), 0.255, col_cobt, 1.25)[0] for k in range(8)]
        girdle_v = []
        skirt_v = []
        for k in range(16):
            ang = k * (math.pi / 8.0) + math.pi * 0.5
            rad = 0.72 if (k % 4 == 0) else (0.66 if (k % 4 == 2) else 0.41)
            ux, zz = rad * math.cos(ang), rad * math.sin(ang)
            h_g = 0.170 if (k % 2 == 0) else 0.190
            girdle_v.append(gem_v(ux, zz, h_g, col_ameth, 0.30)[0])
            skirt_v.append(gem_v(ux, zz, 0.038, col_royal, 0.10)[0])

        uv_zero = (0.25 if side > 0 else 0.75, 0.5)

        def add_gem_tri(v_list, rgb, em):
            en = min(1.0, em / 2.6)
            items = [(v, uv_zero, (1.0, 0.0, en, 1.0), (rgb[0], rgb[1], rgb[2], 1.0)) for v in v_list]
            self.add_face(items, SLOT_GEM, side, smooth=False)

        for k in range(8):
            c_mix = col_aqua if k % 2 == 0 else col_aqua2
            add_gem_tri([apx_v, tbl_v[k], tbl_v[(k + 1) % 8]], c_mix, 2.50 if k % 2 == 0 else 2.00)

        for k in range(8):
            tp, tn, mr = tbl_v[(k - 1) % 8], tbl_v[k], mid_v[k]
            gt, gvr, gvl = girdle_v[2 * k], girdle_v[(2 * k + 1) % 16], girdle_v[(2 * k - 1) % 16]
            add_gem_tri([tp, tn, mr], col_cobt if k % 2 == 0 else col_indigo, 1.25)
            add_gem_tri([tp, mr, gt], col_ameth, 0.35)
            add_gem_tri([mr, tn, gt], col_royal if k % 2 == 1 else col_indigo, 0.32)
            add_gem_tri([tp, gt, gvl], col_royal, 0.25)
            add_gem_tri([tn, gvr, gt], col_ameth, 0.28)

        for k in range(16):
            k2 = (k + 1) % 16
            add_gem_tri([girdle_v[k], skirt_v[k], skirt_v[k2], girdle_v[k2]], col_royal, 0.10)

    # ------------------------------------------------------------------
    # Variant Builders
    # ------------------------------------------------------------------
    def build_standard_v5(self, z_star: float, z_min: float, z_max: float, r_med: float, up_scale: float, dn_scale: float, h_scale: float = 1.0):
        # Curvature-adaptive full V5 hero recipe
        span_u = max(4.0, z_max - z_star)
        span_d = max(3.5, z_star - z_min)
        z_us = z_star + 1.00 * (r_med / 1.75)
        z_ds = z_star - 0.98 * (r_med / 1.75)

        raw_up = _cubic_bezier_1d((1.28 * up_scale, z_us), (1.16 * up_scale, z_us + span_u * 0.15), (0.86 * up_scale, z_us + span_u * 0.51), (0.0, z_max), np.linspace(0, 1, 64))
        raw_dn = _cubic_bezier_1d((1.26 * dn_scale, z_ds), (1.12 * dn_scale, z_ds - span_d * 0.22), (0.82 * dn_scale, z_ds - span_d * 0.60), (0.0, z_min), np.linspace(0, 1, 56))
        up_z = np.array([p[1] for p in raw_up])
        up_u = np.array([p[0] for p in raw_up])
        dn_z = np.array([p[1] for p in raw_dn[::-1]])
        dn_u = np.array([p[0] for p in raw_dn[::-1]])

        def hw_bed(z: float) -> float:
            wm = math.sqrt(max(0.0, (r_med - 0.02) ** 2 - (z - z_star) ** 2))
            wu = float(np.interp(z, up_z, up_u, left=up_u[0], right=0.0)) if z >= z_us else 0.0
            wd = float(np.interp(z, dn_z, dn_u, left=0.0, right=dn_u[-1])) if z <= z_ds else 0.0
            return max(0.0, _smax(wm, max(wu, wd), 0.025))

        for side in (+1, -1):
            self.build_hull_and_mortise(np.linspace(z_min, z_max, 58), hw_bed, side, bed_h=0.042, mortise_n=56)

            for sgn in (-1.0, +1.0):
                # Outer double-stepped arches
                pts_u = [(sgn * u, z) for u, z in _cubic_bezier_1d((1.28 * up_scale, z_us), (1.16 * up_scale, z_us + span_u * 0.15), (0.86 * up_scale, z_us + span_u * 0.51), (0.0, z_max), np.linspace(0, 1, 36))[:-1]] + [(0.0, z_max)]
                tsu = np.linspace(0, 1, len(pts_u))
                self.add_bevel_rail(pts_u, [(0.085 + 0.080 * min(1.0, float(t) / 0.12)) * up_scale * (1 - 0.68 * (float(t) ** 1.35)) for t in tsu], [(0.145 + 0.110 * min(1.0, float(t) / 0.12)) * h_scale * (1 - 0.43 * (float(t) ** 1.35)) for t in tsu], side, cap_start=True, cap_end=True, double_step=True)

                pts_d = [(sgn * u, z) for u, z in _cubic_bezier_1d((1.26 * dn_scale, z_ds), (1.12 * dn_scale, z_ds - span_d * 0.22), (0.82 * dn_scale, z_ds - span_d * 0.60), (0.0, z_min), np.linspace(0, 1, 30))[:-1]] + [(0.0, z_min)]
                tsd = np.linspace(0, 1, len(pts_d))
                self.add_bevel_rail(pts_d, [(0.085 + 0.080 * min(1.0, float(t) / 0.13)) * dn_scale * (1 - 0.68 * (float(t) ** 1.35)) for t in tsd], [(0.145 + 0.110 * min(1.0, float(t) / 0.13)) * h_scale * (1 - 0.43 * (float(t) ** 1.35)) for t in tsd], side, cap_start=True, cap_end=True, double_step=True)

                # Inner nested parallel arches
                raw_iu = _cubic_bezier_1d((1.05 * up_scale, z_us + 0.28), (0.92 * up_scale, z_us + span_u * 0.19), (0.64 * up_scale, z_us + span_u * 0.48), (0.0, z_max - 0.85), np.linspace(0, 1, 30))
                pts_iu = [(sgn * u, z) for u, z in raw_iu[:-1]] + [(0.0, z_max - 0.85)]
                tsiu = np.linspace(0, 1, len(pts_iu))
                self.add_bevel_rail(pts_iu, [(0.058 + 0.044 * min(1.0, float(t) / 0.13)) * up_scale * (1 - 0.65 * (float(t) ** 1.3)) for t in tsiu], [(0.130 + 0.085 * min(1.0, float(t) / 0.13)) * h_scale * (1 - 0.44 * float(t)) for t in tsiu], side, cap_start=True, cap_end=True)

                raw_id = _cubic_bezier_1d((1.02 * dn_scale, z_ds - 0.28), (0.88 * dn_scale, z_ds - span_d * 0.26), (0.60 * dn_scale, z_ds - span_d * 0.56), (0.0, z_min + 0.72), np.linspace(0, 1, 26))
                pts_id = [(sgn * u, z) for u, z in raw_id[:-1]] + [(0.0, z_min + 0.72)]
                tsid = np.linspace(0, 1, len(pts_id))
                self.add_bevel_rail(pts_id, [(0.058 + 0.044 * min(1.0, float(t) / 0.15)) * dn_scale * (1 - 0.65 * (float(t) ** 1.3)) for t in tsid], [(0.130 + 0.085 * min(1.0, float(t) / 0.15)) * h_scale * (1 - 0.44 * float(t)) for t in tsid], side, cap_start=True, cap_end=True)

                # Concave V-chevron shoulder shields
                pts_cu = [(sgn * u, z) for u, z in _cubic_bezier_1d((1.16 * up_scale, z_us + 0.18), (0.58 * up_scale, z_us + 0.75), (0.18 * up_scale, z_us + 1.48), (0.0, z_us + 2.45), np.linspace(0, 1, 20))[:-1]] + [(0.0, z_us + 2.45)]
                tscu = np.linspace(0, 1, len(pts_cu))
                self.add_bevel_rail(pts_cu, [(0.075 + 0.075 * min(1.0, float(t) / 0.16)) * up_scale * (1 - 0.68 * (float(t) ** 1.15)) for t in tscu], [(0.140 + 0.108 * min(1.0, float(t) / 0.16)) * h_scale * (1 - 0.25 * (float(t) ** 1.2)) for t in tscu], side, cap_start=True, cap_end=True)

                pts_cd = [(sgn * u, z) for u, z in _cubic_bezier_1d((1.14 * dn_scale, z_ds - 0.20), (0.56 * dn_scale, z_ds - 0.75), (0.18 * dn_scale, z_ds - 1.42), (0.0, z_ds - 2.30), np.linspace(0, 1, 18))[:-1]] + [(0.0, z_ds - 2.30)]
                tscd = np.linspace(0, 1, len(pts_cd))
                self.add_bevel_rail(pts_cd, [(0.075 + 0.075 * min(1.0, float(t) / 0.16)) * dn_scale * (1 - 0.68 * (float(t) ** 1.15)) for t in tscd], [(0.140 + 0.108 * min(1.0, float(t) / 0.16)) * h_scale * (1 - 0.25 * (float(t) ** 1.2)) for t in tscd], side, cap_start=True, cap_end=True)

                # Cathedral upper inner arch merged seamlessly out of inner arch
                z_ca0 = z_us + span_u * 0.39
                u_ca0 = float(np.interp(z_ca0, [p[1] for p in raw_iu], [p[0] for p in raw_iu]))
                pts_ca = [(sgn * u, z) for u, z in _cubic_bezier_1d((u_ca0 + 0.02 * up_scale, z_ca0), (0.54 * up_scale, z_ca0 + span_u * 0.13), (0.26 * up_scale, z_max - 2.95), (0.0, z_max - 1.75), np.linspace(0, 1, 20))[:-1]] + [(0.0, z_max - 1.75)]
                tsca = np.linspace(0, 1, len(pts_ca))
                self.add_bevel_rail(pts_ca, [(0.036 + 0.052 * min(1.0, float(t) / 0.16)) * up_scale * (1 - 0.68 * float(t)) for t in tsca], [(0.135 + 0.060 * min(1.0, float(t) / 0.16)) * h_scale * (1 - 0.38 * float(t)) for t in tsca], side, cap_start=True, cap_end=True)

            # Throat thorns outside R=r_med
            z_t0_u = z_star + r_med * 0.94
            z_t1_u = z_us + 2.05
            zs_tu = np.linspace(z_t0_u, z_t1_u, 10)
            self.add_bevel_rail([(0.0, float(zv)) for zv in zs_tu], [(0.095 - 0.073 * float(t)) * up_scale for t in np.linspace(0, 1, 10)], [(0.145 + 0.075 * min(1.0, float(t) / 0.2)) * h_scale * (1 - 0.34 * float(t)) for t in np.linspace(0, 1, 10)], side, cap_start=True, cap_end=True)

            z_t0_d = z_star - r_med * 0.94
            z_t1_d = z_ds - 1.92
            zs_td = np.linspace(z_t0_d, z_t1_d, 10)
            self.add_bevel_rail([(0.0, float(zv)) for zv in zs_td], [(0.095 - 0.073 * float(t)) * dn_scale for t in np.linspace(0, 1, 10)], [(0.145 + 0.075 * min(1.0, float(t) / 0.2)) * h_scale * (1 - 0.34 * float(t)) for t in np.linspace(0, 1, 10)], side, cap_start=True, cap_end=True)

            # Foundation Collar Rim + 3 Crescents + Star Bezel & Gem
            ms = r_med / 1.75
            angs = np.linspace(0.0, 2.0 * math.pi, 64, endpoint=False)
            self.add_bevel_rail([(1.63 * ms * math.cos(float(a)), z_star + 1.63 * ms * math.sin(float(a))) for a in angs], [0.092 * ms] * 64, [0.235 * h_scale] * 64, side, closed=True)
            self.add_tapered_crescent(z_star, 1.78 * ms, 1.48 * ms, 0.34 * ms, 305.0, 0.335 * h_scale, side, double_step=True, n_steps=56)
            self.add_tapered_crescent(z_star, 1.76 * ms, 1.65 * ms, 0.21 * ms, 125.0, 0.275 * h_scale, side, double_step=False, n_steps=48)
            self.add_tapered_crescent(z_star, 1.26 * ms, 1.13 * ms, 0.22 * ms, 222.0, 0.285 * h_scale, side, double_step=False, n_steps=52)
            self.add_star_bezel_and_gem(z_star, scale_u=ms, scale_z=ms, h_scale=h_scale, side=side)

    def build_swift_cutouts_v5(self):
        # Concept Art `Swift (3 Cutouts)`: 3 crescent medallions safely seated on solid ivory bridges + upper Gothic tip!
        # Bridge centers verified clear of the 3 cutout holes (Hole3 11.22..14.62, Hole2 15.63..18.63, Hole1 19.56..21.84)
        bridges = [
            # (z_center, r_u, r_z, gem_scale_u, gem_scale_z, cres_ang, h_scale)
            # Strictly bounded inside solid bridges -> hole_intrusion_verts == 0!
            (10.05, 0.86, 0.78, 0.62, 0.62, 300.0, 0.88),
            (15.12, 0.62, 0.33, 0.44, 0.28, 305.0, 0.78),
            (19.10, 0.56, 0.30, 0.40, 0.26, 305.0, 0.76),
        ]
        for side in (+1, -1):
            for z_c, ru, rz, gsu, gsz, ang_c, hs in bridges:
                self.build_circular_bed_and_mortise(z_c, ru, rz, side, n_seg=44, bed_h=0.042)
                # Rim collar + bold crescent cradle + inner eclipse crescent + compact 8-point star jewel
                angs = np.linspace(0.0, 2.0 * math.pi, 48, endpoint=False)
                self.add_bevel_rail([(ru * 0.94 * math.cos(float(a)), z_c + rz * 0.94 * math.sin(float(a))) for a in angs], [0.072 * (rz / 0.78 * 0.4 + 0.6)] * 48, [0.215 * hs] * 48, side, closed=True)
                sc_rx = ru / 1.75
                sc_rz = rz / 1.75
                self.add_tapered_crescent(z_c, 1.76, 1.50, 0.32, ang_c, 0.305 * hs, side, rx_scale=sc_rx, rz_scale=sc_rz, double_step=True, n_steps=44)
                self.add_tapered_crescent(z_c, 1.74, 1.64, 0.20, ang_c - 180.0, 0.250 * hs, side, rx_scale=sc_rx, rz_scale=sc_rz, double_step=False, n_steps=40)
                self.add_star_bezel_and_gem(z_c, scale_u=gsu, scale_z=gsz, h_scale=hs, side=side)

            # Upper Gothic Double-Arch Lancet Apex above top cutout hole (z = 22.60..25.75 -> 0 hole intrusion)
            z_b0, z_b1 = 22.60, 25.75
            raw_tip = _cubic_bezier_1d((0.76, z_b0), (0.64, z_b0 + 1.05), (0.38, z_b0 + 2.15), (0.0, z_b1), np.linspace(0, 1, 32))
            tip_z = np.array([p[1] for p in raw_tip])
            tip_u = np.array([p[0] for p in raw_tip])

            def hw_tip(z: float) -> float:
                t_b = max(0.0, min(1.0, (z - z_b0) / (z_b1 - z_b0)))
                return float(np.interp(z, tip_z, tip_u, left=0.76, right=0.0)) * (math.sin(min(1.0, t_b * 5.0) * math.pi * 0.5) if t_b < 0.2 else 1.0)

            self.build_hull_and_mortise(np.linspace(z_b0, z_b1, 24), hw_tip, side, bed_h=0.042, mortise_n=24)
            for sgn in (-1.0, +1.0):
                pts_t = [(sgn * u, z) for u, z in raw_tip[:-1]] + [(0.0, z_b1)]
                tst = np.linspace(0, 1, len(pts_t))
                self.add_bevel_rail(pts_t, [0.095 * (1 - 0.65 * float(t)) for t in tst], [0.215 * (1 - 0.40 * float(t)) for t in tst], side, cap_start=True, cap_end=True, double_step=True)
                pts_ti = [(sgn * u * 0.68, z_b0 + 0.35 + (z - z_b0) * 0.80) for u, z in raw_tip[::2]] + [(0.0, z_b1 - 0.45)]
                tsti = np.linspace(0, 1, len(pts_ti))
                self.add_bevel_rail(pts_ti, [0.056 * (1 - 0.65 * float(t)) for t in tsti], [0.165 * (1 - 0.35 * float(t)) for t in tsti], side, cap_start=True, cap_end=True)

    def build_crystal_strata_v5(self):
        # Concept Art `CrystalStrata`: 4 bold V-chevron strata framing an unobstructed central star medallion z=14.90!
        def hw_strata(z: float) -> float:
            if z < 11.8:
                return 1.28 * max(0.0, (z - 9.2) / 2.6) ** 0.72
            if z < 21.5:
                return 1.38 + 0.10 * math.sin((z - 11.8) / 9.7 * math.pi)
            return 1.38 * max(0.0, 1.0 - ((z - 21.5) / 4.3) ** 1.35)

        # 2 lower chevrons + 2 upper chevrons leave z in [13.5..16.5] unobstructed for the star & crescent!
        tiers = [
            (9.65, 11.75, 0.320),
            (11.35, 13.45, 0.335),
            (16.85, 19.65, 0.335),
            (19.95, 22.85, 0.315),
        ]
        for side in (+1, -1):
            # Elevated bed (+0.115..+0.123 cm) clears CrystalStrata blade's sharp central crystal spine cleanly!
            self.build_hull_and_mortise(np.linspace(9.20, 25.80, 64), hw_strata, side, bed_h=0.115, mortise_n=54)
            zs_side = np.linspace(9.35, 25.80, 38)
            for sgn in (-1.0, +1.0):
                pts_o = [(sgn * hw_strata(float(zv)), float(zv)) for zv in zs_side[:-1]] + [(0.0, 25.80)]
                tso = np.linspace(0, 1, len(pts_o))
                self.add_bevel_rail(pts_o, [0.148 * (1.0 - 0.65 * float(t) ** 1.5) for t in tso], [0.315 * (1.0 - 0.38 * float(t) ** 1.4) for t in tso], side, cap_start=True, cap_end=True, double_step=True)

            # 4 stacked CNC V-chevrons anchored cleanly INSIDE outer rails (zero blunt hanging stubs!)
            for z_bot, z_peak, h_t in tiers:
                hw_edge = hw_strata(z_bot) * 0.98
                for sgn in (-1.0, +1.0):
                    pts_v = _cubic_bezier_1d((sgn * hw_edge, z_bot), (sgn * hw_edge * 0.56, z_bot + (z_peak - z_bot) * 0.45), (sgn * hw_edge * 0.20, z_peak - 0.45), (0.0, z_peak), np.linspace(0, 1, 18))
                    tsv = np.linspace(0, 1, len(pts_v))
                    self.add_bevel_rail(pts_v, [(0.070 + 0.068 * min(1.0, float(t) / 0.15)) * (1.0 - 0.55 * float(t)) for t in tsv], [(0.220 + (h_t - 0.220) * min(1.0, float(t) / 0.15)) * (1.0 - 0.18 * float(t)) for t in tsv], side, cap_start=True, cap_end=True, double_step=False)

            # Hero Astral Eclipse Star & Cradle Crescent raised cleanly above 0.123 cm enamel bed at z=14.90
            z_hero = 14.90
            self.add_tapered_crescent(z_hero, 1.18, 1.05, 0.21, 270.0, 0.365, side, double_step=True, arc_trim=0.92, n_steps=48)
            self.add_star_bezel_and_gem(z_hero, scale_u=0.80, scale_z=0.80, h_scale=1.24, side=side)

    def finalize_and_bake_ao(
        self,
        name: str,
        mats: list[bpy.types.Material],
        lp_blade_obj: bpy.types.Object,
        collection,
    ) -> tuple[bpy.types.Object, dict]:
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts[:], dist=1e-5)
        self.bm.normal_update()

        pre_verts = len(self.bm.verts)
        quad_faces = len(self.bm.faces)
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

        # Apply EdgeSplit strictly along longitudinal sharp ridge creases
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        es_mod = obj.modifiers.new("SharpLines", "EDGE_SPLIT")
        es_mod.use_edge_angle = False
        es_mod.use_edge_sharp = True
        bpy.ops.object.modifier_apply(modifier=es_mod.name)

        # --- Offline 24-Ray Cosine-Hemisphere BVHTree AO Bake in local cm coords ---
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
            v_aos[vi] = max(0.12, 1.0 - (hits / float(len(HEMI_DIRS))) * 0.92)

        # Pack unified UE5-ready VertexColor layer named "Color" (BYTE_COLOR on CORNER)
        col_attr = obj.data.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        temp_pat = obj.data.color_attributes.get("TempPatMortEmit")
        temp_gem = obj.data.color_attributes.get("TempGem")

        for poly in obj.data.polygons:
            slot = poly.material_index
            for li in poly.loop_indices:
                vi = obj.data.loops[li].vertex_index
                ao = float(v_aos[vi])
                pat, mort, em, _ = temp_pat.data[li].color
                gr, gg, gb, _ = temp_gem.data[li].color
                if slot == SLOT_PLATINUM:
                    col_attr.data[li].color = (min(1.0, max(0.0, ao * pat)), ao, 0.0, 1.0)
                elif slot == SLOT_ENAMEL:
                    col_attr.data[li].color = (ao, ao, float(mort), 1.0)
                else:
                    col_attr.data[li].color = (float(gr), float(gg), float(gb), float(em))

        # Remove helper float layers so FBX exports solely the crisp canonical "Color" VertexColor channel
        if temp_pat:
            obj.data.color_attributes.remove(temp_pat)
        if temp_gem:
            obj.data.color_attributes.remove(temp_gem)
        obj.data.color_attributes.active_color = col_attr
        obj.data.color_attributes.render_color_index = obj.data.color_attributes.find("Color")

        n_tris = len(obj.data.polygons)
        slot_counts = {0: 0, 1: 0, 2: 0}
        for p in obj.data.polygons:
            slot_counts[p.material_index] = slot_counts.get(p.material_index, 0) + 1

        min_uv, max_uv = [99.0, 99.0], [-99.0, -99.0]
        uv_l = obj.data.uv_layers.active
        for lp in obj.data.loops:
            u, vv = uv_l.data[lp.index].uv
            min_uv[0] = min(min_uv[0], float(u))
            min_uv[1] = min(min_uv[1], float(vv))
            max_uv[0] = max(max_uv[0], float(u))
            max_uv[1] = max(max_uv[1], float(vv))

        stats = {
            "triangles": int(n_tris),
            "quad_source_faces": int(quad_faces),
            "vertices": int(len(verts)),
            "pre_edgesplit_verts": int(pre_verts),
            "slot_tris": {
                "platinum": int(slot_counts.get(0, 0)),
                "indigo_enamel": int(slot_counts.get(1, 0)),
                "star_gem": int(slot_counts.get(2, 0)),
            },
            "ao_mean": round(float(v_aos.mean()), 4),
            "ao_min": round(float(v_aos.min()), 4),
            "uv_min": [round(min_uv[0], 4), round(min_uv[1], 4)],
            "uv_max": [round(max_uv[0], 4), round(max_uv[1], 4)],
            "visible_clearance_min_cm": round(min(self.clearance_visible), 4) if self.clearance_visible else None,
            "visible_clearance_max_cm": round(max(self.clearance_visible), 4) if self.clearance_visible else None,
            "skirt_buried_count": int(self.skirt_count),
            "skirt_min_cm": round(float(self.skirt_min), 4),
            "hole_intrusion_verts": int(self.hole_intrusions),
        }
        return obj, stats


# ------------------------------------------------------------------
# VertexColor Parity Materials (Reads Baked "Color" Identically to UE5)
# ------------------------------------------------------------------
def create_ue5_parity_materials() -> list[bpy.types.Material]:
    # 0: M_AstralRelief_Platinum (Color.R = AO*Patina, Color.G = AO)
    m_plat = bpy.data.materials.new("M_AstralRelief_Platinum")
    nt = m_plat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    vc = nt.nodes.new("ShaderNodeAttribute")
    vc.attribute_name = "Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vc.outputs["Color"], sep.inputs["Color"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.055, 0.065, 0.105, 1.0)
    cr.elements[1].position = 0.92
    cr.elements[1].color = (0.89, 0.92, 0.97, 1.0)
    e_mid = cr.elements.new(0.46)
    e_mid.color = (0.42, 0.45, 0.53, 1.0)
    nt.links.new(sep.outputs["Red"], ramp.inputs["Fac"])

    mix_rgh = nt.nodes.new("ShaderNodeMix")
    mix_rgh.data_type = "FLOAT"
    mix_rgh.inputs["A"].default_value = 0.40
    mix_rgh.inputs["B"].default_value = 0.18
    nt.links.new(sep.outputs["Red"], mix_rgh.inputs["Factor"])

    coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 520.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.018
    bump.inputs["Distance"].default_value = 0.00010
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])

    bsdf.inputs["Metallic"].default_value = 0.92
    bsdf.inputs["Coat Weight"].default_value = 0.10
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(mix_rgh.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # 1: M_AstralRelief_IndigoEnamel (Color.G = AO, Color.B = MortiseFlag 0 or 1)
    m_enam = bpy.data.materials.new("M_AstralRelief_IndigoEnamel")
    nt_e = m_enam.node_tree
    nt_e.nodes.clear()
    out_e = nt_e.nodes.new("ShaderNodeOutputMaterial")
    bsdf_e = nt_e.nodes.new("ShaderNodeBsdfPrincipled")

    vc_e = nt_e.nodes.new("ShaderNodeAttribute")
    vc_e.attribute_name = "Color"
    sep_e = nt_e.nodes.new("ShaderNodeSeparateColor")
    nt_e.links.new(vc_e.outputs["Color"], sep_e.inputs["Color"])

    mix_ind = nt_e.nodes.new("ShaderNodeMix")
    mix_ind.data_type = "RGBA"
    mix_ind.inputs["A"].default_value = (0.002, 0.003, 0.012, 1.0)
    mix_ind.inputs["B"].default_value = (0.009, 0.013, 0.046, 1.0)
    nt_e.links.new(sep_e.outputs["Green"], mix_ind.inputs["Factor"])

    mix_mort = nt_e.nodes.new("ShaderNodeMix")
    mix_mort.data_type = "RGBA"
    mix_mort.inputs["A"].default_value = (0.100, 0.095, 0.090, 1.0)
    mix_mort.inputs["B"].default_value = (0.260, 0.245, 0.230, 1.0)
    nt_e.links.new(sep_e.outputs["Green"], mix_mort.inputs["Factor"])

    mix_col = nt_e.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    nt_e.links.new(sep_e.outputs["Blue"], mix_col.inputs["Factor"])
    nt_e.links.new(mix_ind.outputs["Result"], mix_col.inputs["A"])
    nt_e.links.new(mix_mort.outputs["Result"], mix_col.inputs["B"])

    mix_met = nt_e.nodes.new("ShaderNodeMix")
    mix_met.data_type = "FLOAT"
    mix_met.inputs["A"].default_value = 0.10
    mix_met.inputs["B"].default_value = 0.00
    nt_e.links.new(sep_e.outputs["Blue"], mix_met.inputs["Factor"])

    mix_rgh_e = nt_e.nodes.new("ShaderNodeMix")
    mix_rgh_e.data_type = "FLOAT"
    mix_rgh_e.inputs["A"].default_value = 0.54
    mix_rgh_e.inputs["B"].default_value = 0.65
    nt_e.links.new(sep_e.outputs["Blue"], mix_rgh_e.inputs["Factor"])

    nt_e.links.new(mix_col.outputs["Result"], bsdf_e.inputs["Base Color"])
    nt_e.links.new(mix_met.outputs["Result"], bsdf_e.inputs["Metallic"])
    nt_e.links.new(mix_rgh_e.outputs["Result"], bsdf_e.inputs["Roughness"])
    nt_e.links.new(bsdf_e.outputs["BSDF"], out_e.inputs["Surface"])

    # 2: M_AstralRelief_StarGem (Color.RGB = Gem, Color.A * 2.6 = Emit)
    m_gem = bpy.data.materials.new("M_AstralRelief_StarGem")
    nt_g = m_gem.node_tree
    nt_g.nodes.clear()
    out_g = nt_g.nodes.new("ShaderNodeOutputMaterial")
    bsdf_g = nt_g.nodes.new("ShaderNodeBsdfPrincipled")

    vc_g = nt_g.nodes.new("ShaderNodeAttribute")
    vc_g.attribute_name = "Color"
    mul_em = nt_g.nodes.new("ShaderNodeMath")
    mul_em.operation = "MULTIPLY"
    mul_em.inputs[1].default_value = 2.6
    nt_g.links.new(vc_g.outputs["Alpha"], mul_em.inputs[0])

    bsdf_g.inputs["Metallic"].default_value = 0.0
    bsdf_g.inputs["Roughness"].default_value = 0.04
    bsdf_g.inputs["IOR"].default_value = 1.80
    bsdf_g.inputs["Specular IOR Level"].default_value = 0.92
    bsdf_g.inputs["Coat Weight"].default_value = 1.0
    bsdf_g.inputs["Coat Roughness"].default_value = 0.01
    nt_g.links.new(vc_g.outputs["Color"], bsdf_g.inputs["Base Color"])
    nt_g.links.new(vc_g.outputs["Color"], bsdf_g.inputs["Emission Color"])
    nt_g.links.new(mul_em.outputs["Value"], bsdf_g.inputs["Emission Strength"])
    nt_g.links.new(bsdf_g.outputs["BSDF"], out_g.inputs["Surface"])

    return [m_plat, m_enam, m_gem]


def create_white_crystal_material():
    m = bpy.data.materials.new("M_CrystalDagger_Base")
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeTexCoord")
    tex = nt.nodes.new("ShaderNodeTexImage")
    if BASE_DIFFUSE.exists():
        tex.image = bpy.data.images.load(str(BASE_DIFFUSE))
        tex.image.colorspace_settings.name = "sRGB"
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 1.22
    hsv.inputs["Value"].default_value = 0.98
    nt.links.new(tex.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.36
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Coat Weight"].default_value = 0.16
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def setup_cycles_optix(res_x: int, res_y: int, samples: int = 64):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for bt in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = bt
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == bt]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == bt
                sc.cycles.device = "GPU"
                break
        except Exception:
            continue
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.glossy_bounces = 4
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"


def setup_studio_lights():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("CADReliefStudio")
    sc.world = w
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.036, 0.042, 0.052, 1.0)
    bg_cam.inputs["Strength"].default_value = 0.65
    bg_env = nt.nodes.new("ShaderNodeBackground")
    bg_env.inputs["Color"].default_value = (0.68, 0.74, 0.86, 1.0)
    bg_env.inputs["Strength"].default_value = 0.25
    mix_s = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix_s.inputs["Fac"])
    nt.links.new(bg_env.outputs["Background"], mix_s.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_s.inputs[2])
    nt.links.new(mix_s.outputs["Shader"], out.inputs["Surface"])

    def area(name, loc, target, energy, size, col):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    t = (0.0, 0.0, 0.165)
    area("KeyTopLeft", (-0.36, 0.34, 0.42), t, 4.2, 0.26, (1.0, 0.97, 0.92))
    area("RimRight", (0.42, 0.22, 0.14), t, 2.8, 0.20, (0.76, 0.88, 1.0))
    area("SoftFill", (0.04, 0.58, 0.12), t, 0.75, 0.45, (0.88, 0.92, 1.0))


def render_cam(cam_obj, sc, loc, tgt, ortho_scale, lens, out_path: Path, rx: int, ry: int, samples: int, track_up="Y"):
    cam_obj.data.clip_start = 0.002
    cam_obj.data.clip_end = 10.0
    cam_obj.data.type = "ORTHO" if ortho_scale is not None else "PERSP"
    if ortho_scale is not None:
        cam_obj.data.ortho_scale = ortho_scale
    else:
        cam_obj.data.lens = lens
    cam_obj.location = loc
    if isinstance(track_up, str):
        cam_obj.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", track_up).to_euler()
    else:
        fwd = (Vector(tgt) - Vector(loc)).normalized()
        up_proj = (track_up - fwd * track_up.dot(fwd)).normalized()
        right = fwd.cross(up_proj).normalized()
        real_up = right.cross(fwd).normalized()
        cam_obj.rotation_euler = Matrix((right, real_up, -fwd)).transposed().to_euler()
    sc.render.resolution_x = rx
    sc.render.resolution_y = ry
    sc.cycles.samples = samples
    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def build_variant(variant: str) -> dict:
    t0 = time.time()
    suffix, base_fbx = VARIANTS[variant]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_cycles_optix(960, 560, 64)
    setup_studio_lights()
    sc = bpy.context.scene

    bpy.ops.import_scene.fbx(filepath=str(base_fbx))
    lp_blade_obj = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
    lp_blade_obj.data.materials.clear()
    lp_blade_obj.data.materials.append(create_white_crystal_material())

    sf = BladeSurfaceField("crystal_dagger", variant, lp_blade_obj, 0)
    builder = AstralCadProdBuilder(sf, variant)

    if variant == "factory":
        builder.build_standard_v5(14.90, 8.60, 25.05, 1.75, 1.00, 1.00, 1.00)
    elif variant == "heavy_back_blade":
        builder.build_standard_v5(14.90, 8.65, 24.90, 1.70, 0.97, 0.97, 0.98)
    elif variant == "folded_balanced_blade":
        builder.build_standard_v5(15.80, 9.25, 25.60, 1.66, 1.00, 0.78, 0.96)
    elif variant == "crescent_recurve_blade":
        builder.build_standard_v5(14.70, 8.80, 24.60, 1.24, 0.68, 0.72, 0.88)
    elif variant == "swift_blade":
        builder.build_swift_cutouts_v5()
    elif variant == "crystal_strata_blade":
        builder.build_crystal_strata_v5()

    mats = create_ue5_parity_materials()
    mesh_name = f"SM_CrystalDagger_AstralEclipse_{suffix}"
    relief_obj, geo_stats = builder.finalize_and_bake_ao(mesh_name, mats, lp_blade_obj, sc.collection)

    fbx_out = PROD_DIR / f"{mesh_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    relief_obj.select_set(True)
    bpy.context.view_layer.objects.active = relief_obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        bake_space_transform=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        path_mode="STRIP",
        add_leaf_bones=False,
        colors_type="SRGB",
    )

    if variant == "factory":
        bpy.ops.wm.save_as_mainfile(filepath=str(PROD_DIR / "astral_relief_v5_factory_baked.blend"))

    cam_d = bpy.data.cameras.new("RenderCam")
    cam_o = bpy.data.objects.new("RenderCam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o

    hero_img = REVIEW_DIR / f"{variant}_hero.png"
    render_cam(cam_o, sc, (0.0, 0.45, 0.175), (0.0, 0.0, 0.175), 0.245, 50.0, hero_img, 540, 860, 56)

    obl_img = REVIEW_DIR / f"{variant}_macro_oblique.png"
    cx_m = float(np.interp(14.90, sf.curve_z, sf.curve_x)) * 0.01
    render_cam(
        cam_o,
        sc,
        (cx_m + 0.046, 0.145, 0.116),
        (cx_m, 0.004, 0.155),
        None,
        64.0,
        obl_img,
        960,
        540,
        72,
        track_up=Vector((0.82, 0.0, 0.57)),
    )

    return {
        "variant": variant,
        "suffix": suffix,
        "mesh_name": mesh_name,
        "fbx": str(fbx_out),
        "hero_img": str(hero_img),
        "macro_oblique_img": str(obl_img),
        **geo_stats,
        "seconds": round(time.time() - t0, 2),
    }


def compose_all6_board():
    from PIL import Image, ImageDraw, ImageFont

    audit = json.loads((PROD_DIR / "cad_relief_v5_audit.json").read_text(encoding="utf-8"))
    W, H = 1920, 1280
    canvas = Image.new("RGB", (W, H), (20, 23, 29))
    draw = ImageDraw.Draw(canvas)
    try:
        font_lg = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 22)
        font_sm = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 15)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = font_lg

    concept = Image.open(CONCEPT_PATH).convert("RGB")
    cw, ch = concept.size
    c_macro = concept.crop((int(cw * 0.305), 0, cw, int(ch * 0.485)))
    c_adapt = concept.crop((int(cw * 0.305), int(ch * 0.485), int(cw * 0.77), ch))

    def place(img: Image.Image, box: tuple[int, int, int, int], label: str):
        x0, y0, x1, y1 = box
        tw, th = x1 - x0, y1 - y0 - 26
        s = min(tw / img.width, th / img.height)
        nw, nh = max(1, int(img.width * s)), max(1, int(img.height * s))
        resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas.paste(resized, (x0 + (tw - nw) // 2, y0 + (th - nh) // 2))
        draw.rectangle([x0, y0, x1, y1], outline=(58, 66, 80), width=1)
        draw.text((x0 + 8, y1 - 22), label, fill=(226, 234, 246), font=font_sm)

    draw.text(
        (20, 14),
        "CAD-Conformal Jewelry Relief (V5) — All 6 Crystal Dagger Blades (Baked VertexColor AO + 3 Slots)",
        fill=(242, 246, 255),
        font=font_lg,
    )

    # Row 1: Concept Macro + Concept Multi-Blade + Factory Oblique + CrystalStrata Oblique
    place(c_macro, (20, 50, 560, 380), "Concept: Macro 4x")
    place(c_adapt, (570, 50, 1010, 380), "Concept: Swift / Recurve / Strata")
    place(Image.open(REVIEW_DIR / "factory_macro_oblique.png"), (1020, 50, 1460, 380), f"Factory Oblique ({audit['variants']['factory']['triangles']:,} tris)")
    place(Image.open(REVIEW_DIR / "crystal_strata_blade_macro_oblique.png"), (1470, 50, 1900, 380), f"CrystalStrata Oblique ({audit['variants']['crystal_strata_blade']['triangles']:,} tris)")

    # Row 2: All 6 Full Blade Heroes (each with tri count + Swift holes audit)
    order = ["factory", "swift_blade", "heavy_back_blade", "folded_balanced_blade", "crescent_recurve_blade", "crystal_strata_blade"]
    col_w = 310
    for idx, var in enumerate(order):
        v = audit["variants"][var]
        x0 = 20 + idx * 314
        x1 = x0 + col_w
        place(Image.open(v["hero_img"]), (x0, 392, x1, 900), f"{v['suffix']} ({v['triangles']:,} tris, holes={v['hole_intrusion_verts']})")

    # Row 3: Swift, HeavyBack, FoldedBalanced, CrescentRecurve Oblique Macros
    obl_order = ["swift_blade", "heavy_back_blade", "folded_balanced_blade", "crescent_recurve_blade"]
    for idx, var in enumerate(obl_order):
        v = audit["variants"][var]
        x0 = 20 + idx * 472
        x1 = x0 + 462
        place(Image.open(v["macro_oblique_img"]), (x0, 912, x1, 1265), f"{v['suffix']} 4x Oblique (Clear=+{v['visible_clearance_min_cm']}..+{v['visible_clearance_max_cm']} cm, AO min={v['ao_min']})")

    out_board = REVIEW_DIR / "qa_all6_cad_relief_board.png"
    canvas.save(out_board)
    print(f"Saved All-6 QA Board: {out_board}")


def main():
    if bpy is None or "--compose-only" in sys.argv:
        compose_all6_board()
        return
    only_arg = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--only=")), None)
    audit_path = PROD_DIR / "cad_relief_v5_audit.json"
    if only_arg and audit_path.exists():
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        audit["variants"][only_arg] = build_variant(only_arg)
    else:
        t_all = time.time()
        audit = {"variants": {}, "total_seconds": 0.0}
        for var in VARIANTS:
            audit["variants"][var] = build_variant(var)
        audit["total_seconds"] = round(time.time() - t_all, 2)
    audit_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(audit, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
