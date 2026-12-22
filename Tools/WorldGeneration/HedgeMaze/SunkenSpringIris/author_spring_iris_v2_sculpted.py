"""Blender 5.1 High-Detail Sculpted Botanical Builder + 3-LOD Exporter + 1x2 Icon Renderer
for 「圣泉白鸢尾 (sunken_spring_iris)」 V2 (2K Botanical PBR Atlas + Sculpted Ruffled Petals).

Replaces the low-poly PlanA39 origami petals & flat Constant3Vector materials with:
  - True botanical White Flag Iris anatomy:
      * 3 wide ruffled Outer Falls (Q0: alabaster-ivory + golden nectar guide + radiating amber veins)
      * 3 plush 3D Golden-Amber Beards with fine velvety bristle tufts (Q2-left)
      * 3 arching domed Inner Standards (Q1: glacial pearl-white + sacred spring ice-aqua throat)
      * 3 forked petaloid Style Arms nestled over the beards (Q1)
      * Swollen trigonal ribbed Ovary + 2 clasping papery parchment Spathe Bracts (Q2-right)
      * Organically curved fibrous Stem + equitant keeled Sword Leaves (Q3) + spirally furled Side Bud
  - Shared single material slot `M_HM_SpringIris` driven by 2048x2048 PBR maps:
      T_HM_SpringIris_BC.png / T_HM_SpringIris_N.png / T_HM_SpringIris_ORS.png
  - Exact 3 handcrafted parametric LODs (LOD0 / LOD1 / LOD2) per FBX via UE5 LODGroup!
  - Preserves 100% EXACT root offsets & blossom positions from ue_stalks_table.json (zero pool drift!).
  - Renders official 512x1024 1x2 RGBA backpack icon (1024x2048 supersampled Cycles GPU) from the exact
    textured hero specimen so 3D world mesh and backpack icon match 1:1.

Modes:
  blender --background --python author_spring_iris_v2_sculpted.py -- --mode build
  blender --background --python author_spring_iris_v2_sculpted.py -- --mode icon
  python author_spring_iris_v2_sculpted.py --mode qa
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

HM_SOURCE   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
OUT_SRC     = HM_SOURCE / "SunkenSpringIris"
TEX_DIR     = OUT_SRC / "Textures"
OUT_EXPORT  = OUT_SRC / "ExportV2"
OUT_ICON    = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/sunken_spring_iris.png")
BOLETE_ICON = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/Forageables/bolete_mushroom.png")
REVIEW_DIR  = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261221-SunkenSpringIris")

STALKS_JSON = OUT_SRC / "ue_stalks_table.json"
MANIFEST_V2 = OUT_SRC / "spring_iris_v2_manifest.json"
MASTER_BLND = OUT_SRC / "SM_HM_T3_SpringIris_V2_Master.blend"
RAW_ICON    = OUT_SRC / "sunken_spring_iris_v2_raw_1024x2048.png"
RAW_MACRO   = REVIEW_DIR / "sunken_spring_iris_v2_macro_blossom.png"
QA_SHEET    = REVIEW_DIR / "sunken_spring_iris_v2_icon_QA.png"

TEX_BC  = TEX_DIR / "T_HM_SpringIris_BC.png"
TEX_N   = TEX_DIR / "T_HM_SpringIris_N.png"
TEX_ORS = TEX_DIR / "T_HM_SpringIris_ORS.png"

for d in (OUT_SRC, OUT_EXPORT, OUT_ICON.parent, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(e1 - e0, 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# UV Atlas Mapping Helpers (exact 2% guard inset per quadrant -> zero mip bleeding!)
# ---------------------------------------------------------------------------
def uv_q0_fall(u_loc: float, v_loc: float) -> tuple[float, float]:
    """Top-Left Q0: Outer Fall Petal (u_loc=0..1 across width, v_loc=0..1 throat->tip)."""
    return (0.015 + 0.470 * clamp(u_loc, 0.0, 1.0), 0.515 + 0.470 * clamp(v_loc, 0.0, 1.0))


def uv_q1_standard(u_loc: float, v_loc: float) -> tuple[float, float]:
    """Top-Right Q1: Inner Standard / Style Arm / Furled Bud."""
    return (0.515 + 0.470 * clamp(u_loc, 0.0, 1.0), 0.515 + 0.470 * clamp(v_loc, 0.0, 1.0))


def uv_q2_beard(u_loc: float, v_loc: float) -> tuple[float, float]:
    """Bottom-Left (Left Half) Q2: Fuzzy Golden-Amber Beard."""
    return (0.012 + 0.226 * clamp(u_loc, 0.0, 1.0), 0.015 + 0.470 * clamp(v_loc, 0.0, 1.0))


def uv_q2_spathe(u_loc: float, v_loc: float) -> tuple[float, float]:
    """Bottom-Left (Right Half) Q2: Papery Translucent Spathe Bract."""
    return (0.262 + 0.226 * clamp(u_loc, 0.0, 1.0), 0.015 + 0.470 * clamp(v_loc, 0.0, 1.0))


def uv_q3_leaf(u_loc: float, v_loc: float) -> tuple[float, float]:
    """Bottom-Right Q3: Aquatic Sword Leaf & Stem (u=0.5 is central keel, v=0 wet base -> 1 tip)."""
    return (0.515 + 0.470 * clamp(u_loc, 0.0, 1.0), 0.015 + 0.470 * clamp(v_loc, 0.0, 1.0))


# ---------------------------------------------------------------------------
# Sculpted Botanical Geometry Primitives (Blender bmesh)
# ---------------------------------------------------------------------------

def _add_grid_surface(bm, uv_layer, grid_pts, grid_uvs, flip_winding: bool = False):
    """Connect a 2D array of Vector points [ny][nx] and UVs [ny][nx] into smooth quads."""
    ny = len(grid_pts)
    nx = len(grid_pts[0])
    vgrid = [[bm.verts.new(grid_pts[iy][ix]) for ix in range(nx)] for iy in range(ny)]
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            v00 = vgrid[iy][ix]
            v10 = vgrid[iy][ix + 1]
            v11 = vgrid[iy + 1][ix + 1]
            v01 = vgrid[iy + 1][ix]
            u00 = grid_uvs[iy][ix]
            u10 = grid_uvs[iy][ix + 1]
            u11 = grid_uvs[iy + 1][ix + 1]
            u01 = grid_uvs[iy + 1][ix]
            verts = (v00, v01, v11, v10) if flip_winding else (v00, v10, v11, v01)
            uvs   = (u00, u01, u11, u10) if flip_winding else (u00, u10, u11, u01)
            try:
                f = bm.faces.new(verts)
                f.smooth = True
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv
            except ValueError:
                pass


def add_curved_tube_uv(bm, uv_layer, pts, radii, uv_fn, segs: int = 16,
                       v0: float = 0.0, v1: float = 1.0,
                       cap_start: bool = True, cap_end: bool = True,
                       trigonal_amp: float = 0.0, bevel_start_tilt: float = 0.0):
    """Build a smooth cylindrical (or subtle 3-lobed trigonal ovary) tube with clean seamless UVs."""
    from mathutils import Vector

    n = len(pts)
    rings = []
    # Compute smooth parallel-transport frames to prevent twisting seams!
    t0 = (pts[1] - pts[0]).normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(t0.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    u_vec = t0.cross(ref).normalized()
    v_vec = t0.cross(u_vec).normalized()

    for i in range(n):
        p = pts[i]
        r = radii[i]
        t_cur = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        # Re-orthogonalize frame cleanly
        u_vec = (u_vec - t_cur * u_vec.dot(t_cur))
        if u_vec.length < 1e-6:
            ref2 = Vector((1.0, 0.0, 0.0)) if abs(t_cur.x) < 0.85 else Vector((0.0, 1.0, 0.0))
            u_vec = t_cur.cross(ref2).normalized()
        else:
            u_vec.normalize()
        v_vec = t_cur.cross(u_vec).normalized()

        ring = []
        for s in range(segs):
            ang = (s / segs) * math.tau
            rmod = r * (1.0 + trigonal_amp * math.cos(3.0 * ang))
            off = (u_vec * math.cos(ang) + v_vec * math.sin(ang)) * rmod
            if i == 0 and abs(bevel_start_tilt) > 1e-5:
                off += t_cur * (math.cos(ang) * r * bevel_start_tilt)
            ring.append(bm.verts.new(p + off))
        rings.append(ring)

    for i in range(n - 1):
        va = v0 + (v1 - v0) * (i / (n - 1))
        vb = v0 + (v1 - v0) * ((i + 1) / (n - 1))
        for s in range(segs):
            sn = (s + 1) % segs
            ua = s / segs
            ub = (s + 1) / segs
            try:
                f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
                f.smooth = True
                for lp, (uu, vv) in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                    lp[uv_layer].uv = uv_fn(uu, vv)
            except ValueError:
                pass

    if cap_start:
        c0 = bm.verts.new(pts[0])
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = bm.faces.new((rings[0][sn], rings[0][s], c0))
                f.smooth = False
                for lp in f.loops:
                    lp[uv_layer].uv = uv_fn(0.5, v0)
            except ValueError:
                pass
    if cap_end:
        c1 = bm.verts.new(pts[-1])
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = bm.faces.new((rings[-1][s], rings[-1][sn], c1))
                f.smooth = False
                for lp in f.loops:
                    lp[uv_layer].uv = uv_fn(0.5, v1)
            except ValueError:
                pass


def add_spathe_bract(bm, uv_layer, origin, axis_z, az_rad: float,
                     length: float, max_width: float, cup_r: float,
                     flare_out: float, lod: int, seed: int):
    """Build a translucent papery boat-shaped iris spathe bract clasping the ovary/bud."""
    from mathutils import Matrix, Vector

    rng = random.Random(seed)
    nu = (10, 6, 4)[lod]
    nv = (14, 8, 5)[lod]

    # Build orthonormal frame aligned to axis_z and rotated by az_rad
    z_dir = axis_z.normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(z_dir.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    x0 = z_dir.cross(ref).normalized()
    y0 = z_dir.cross(x0).normalized()
    rad_dir = x0 * math.cos(az_rad) + y0 * math.sin(az_rad)
    tan_dir = -x0 * math.sin(az_rad) + y0 * math.cos(az_rad)

    ph = rng.uniform(0.0, math.tau)
    grid_pts, grid_uvs = [], []
    for iy in range(nv + 1):
        s = iy / nv
        # Lanceolate boat silhouette: clasps tightly around base, swells slightly, tapers to sharp papery point
        w = max_width * math.sin(math.pow(max(s, 0.004), 0.62) * math.pi)
        w = max(w, 0.0005 if iy == nv else max_width * 0.35 * (1.0 - s))
        # Radial arch: wraps ovary at base, gently flares outward near pointed papery tip
        r_mid = cup_r * (1.0 + 0.16 * math.sin(s * math.pi)) + flare_out * (s ** 2.1)
        z_cur = length * (s - 0.04 * (s ** 2.4))
        row_p, row_u = [], []
        for ix in range(nu + 1):
            u_loc = ix / nu
            t = 2.0 * u_loc - 1.0  # -1..+1
            # Curved wrap angle around the ovary
            wrap_ang = t * (0.95 * (1.0 - 0.55 * s))
            local_r = r_mid - cup_r * (1.0 - math.cos(wrap_ang)) * 0.72
            local_t = w * 0.5 * t
            # Delicate papery dry-edge curl near upper margins
            curl = 0.0014 * (abs(t) ** 2.0) * smoothstep(0.45, 1.0, s) * math.sin(s * 9.0 + ph)
            pt = origin + z_dir * z_cur + rad_dir * (local_r + curl) + tan_dir * local_t
            row_p.append(pt)
            row_u.append(uv_q2_spathe(u_loc, s))
        grid_pts.append(row_p)
        grid_uvs.append(row_u)
    _add_grid_surface(bm, uv_layer, grid_pts, grid_uvs)


def add_outer_fall_and_beard(bm, uv_layer, throat, frame_rot, az_rad: float,
                             scale: float, lod: int, seed: int):
    """Build 1 wide ruffled White Flag Iris Outer Fall (Q0) + sculpted fuzzy Golden-Amber Beard (Q2-left)."""
    from mathutils import Matrix, Vector

    rng = random.Random(seed)
    nu = (20, 10, 6)[lod]
    nv = (32, 16, 9)[lod]

    L = 0.098 * scale * rng.uniform(0.96, 1.05)
    W_max = 0.060 * scale * rng.uniform(0.95, 1.06)
    droop_ext = rng.uniform(0.92, 1.10)
    twist_deg = rng.uniform(-6.5, 6.5)
    ph1 = rng.uniform(0.0, math.tau)
    ph2 = rng.uniform(0.0, math.tau)

    rot_z = Matrix.Rotation(az_rad, 3, "Z")

    def fall_spine(s: float) -> tuple[float, float]:
        """Return (radial_r, height_z) in meters along the outer fall midline s in [0..1].
        Botanical Iris Fall curve:
          - s=0.00..0.28: rises diagonally outward from perianth throat (+46 deg)
          - s=0.28..0.52: arches gracefully over the rounded shoulder
          - s=0.52..1.00: cascades gracefully downward & gently flares out near tip!
        """
        # Smooth analytic spline matching real Iris pseudacorus / germanica fall silhouette
        r = L * (0.04 + 0.94 * math.sin(s * math.pi * 0.56) + 0.14 * (s ** 2.2))
        z = L * (
            0.015
            + 0.44 * math.sin(s * math.pi * 0.88) * (1.0 - 0.35 * s)
            - 0.72 * droop_ext * (max(0.0, s - 0.24) ** 1.72)
            + 0.06 * smoothstep(0.75, 1.0, s)
        )
        return r, z

    def fall_width(s: float) -> float:
        """Slender cupped claw (s<0.28) flaring smoothly into a lush ROUNDED obovate spoon blade."""
        claw = 0.22 + 0.20 * smoothstep(0.0, 0.32, s)
        # Power 0.58 on sin gives a broad, plush, naturally rounded obovate iris fall tip (never a spear point!)
        blade = math.pow(math.sin(math.pow(clamp((s - 0.05) / 0.95, 0.0, 1.0), 0.72) * math.pi), 0.58)
        w = W_max * (claw * (1.0 - smoothstep(0.24, 0.52, s)) + 1.0 * blade * smoothstep(0.06, 0.44, s))
        return max(w, 0.0018 * scale)

    grid_pts, grid_uvs = [], []
    spine_pts = []
    spine_normals = []

    for iy in range(nv + 1):
        s = iy / nv
        r0, z0 = fall_spine(s)
        r_m, z_m = fall_spine(max(0.0, s - 0.01))
        r_p, z_p = fall_spine(min(1.0, s + 0.01))
        # Local tangent & upward normal in the petal's (R, Z) plane
        tang_2d = Vector((r_p - r_m, 0.0, z_p - z_m)).normalized()
        up_2d = Vector((-tang_2d.z, 0.0, tang_2d.x)).normalized()  # perpendicular upward from petal surface

        w_cur = fall_width(s)
        tw = math.radians(twist_deg * (s ** 1.4))
        ctw, stw = math.cos(tw), math.sin(tw)

        spine_pts.append(throat + frame_rot @ (rot_z @ Vector((r0, 0.0, z0))))
        spine_normals.append(frame_rot @ (rot_z @ up_2d))

        row_p, row_u = [], []
        for ix in range(nu + 1):
            u_loc = ix / nu
            t = 2.0 * u_loc - 1.0  # -1..+1
            at = abs(t)

            # Transverse profile:
            # - Deeply cupped V/U trough at claw (s < 0.34)
            # - Gentle graceful recurved dome across wide outer blade (s > 0.42), with delicate central vein dip
            cup_claw = (1.0 - smoothstep(0.18, 0.48, s)) * 0.0085 * scale * (at ** 1.6)
            arch_blade = -smoothstep(0.32, 0.72, s) * 0.0105 * scale * (at ** 1.85)
            mid_groove = -0.0016 * scale * math.exp(-((t / 0.16) ** 2)) * (1.0 - 0.7 * s)

            # Authentic silky botanical ruffled margins (butter-smooth organic waves, ZERO jagged zigzags!)
            ruffle_env = smoothstep(0.26, 0.68, s) * (at ** 1.9)
            ruffle = (
                0.0034 * scale * math.sin(s * math.pi * 3.6 + ph1)
                + 0.0014 * scale * math.sin(s * math.pi * 6.8 + ph2 + t * 1.1)
            ) * ruffle_env
            rad_wave = 0.0018 * scale * math.sin(s * math.pi * 3.8 + ph1 * 0.7) * ruffle_env
            tip_dip = -0.0022 * scale * smoothstep(0.86, 1.0, s) * (1.0 - at)

            y_lat = t * w_cur * 0.5
            n_off = cup_claw + arch_blade + mid_groove + ruffle

            # Apply gentle longitudinal twist around spine
            y_tw = y_lat * ctw - n_off * stw
            n_tw = y_lat * stw + n_off * ctw

            local_p = Vector((r0, y_tw, z0)) + up_2d * n_tw + tang_2d * (rad_wave + tip_dip)
            world_p = throat + frame_rot @ (rot_z @ local_p)
            row_p.append(world_p)
            row_u.append(uv_q0_fall(u_loc, s))
        grid_pts.append(row_p)
        grid_uvs.append(row_u)

    _add_grid_surface(bm, uv_layer, grid_pts, grid_uvs)

    # --- Sculpted 3D Plush Velvety Golden-Amber Iris Beard along fall claw/shoulder (s = 0.05 .. 0.44) ---
    # Soft organic clustered caterpillar-crest + 3 staggered rows of tiny rounded downy micro-tufts (ZERO spikes!)
    b_segs = (20, 10, 6)[lod]
    b_u = (8, 5, 3)[lod]
    b_pts, b_uvs = [], []
    for iy in range(b_segs + 1):
        f = iy / b_segs
        s = 0.05 + 0.39 * f
        r0, z0 = fall_spine(s)
        r_m, z_m = fall_spine(max(0.0, s - 0.01))
        r_p, z_p = fall_spine(min(1.0, s + 0.01))
        t2 = Vector((r_p - r_m, 0.0, z_p - z_m)).normalized()
        u2 = Vector((-t2.z, 0.0, t2.x)).normalized()

        # Lush velvety caterpillar-shaped golden beard cushion with gentle organic pillow undulations
        env = math.sin(math.pow(max(f, 0.001), 0.72) * math.pi)
        bw = 0.0066 * scale * (0.28 + 0.86 * env)
        bh = 0.0056 * scale * (0.20 + 0.92 * env)
        row_p, row_u = [], []
        for ix in range(b_u + 1):
            uu = ix / b_u
            ang = uu * math.pi  # 0..pi plush dome over the midline
            y_b = -math.cos(ang) * bw
            h_b = math.sin(ang) * bh + 0.0005 * scale
            # Soft multi-frequency velvety pollen surface undulation
            fuzz = (
                0.0007 * scale * math.sin(f * 34.0 + uu * 9.0 + ph2)
                + 0.0004 * scale * math.cos(f * 58.0 - uu * 14.0 + ph1)
            ) * math.sin(ang)
            lp = Vector((r0, y_b, z0)) + u2 * (h_b + fuzz)
            row_p.append(throat + frame_rot @ (rot_z @ lp))
            row_u.append(uv_q2_beard(uu, 0.12 + 0.84 * math.sin(ang)))
        b_pts.append(row_p)
        b_uvs.append(row_u)
    _add_grid_surface(bm, uv_layer, b_pts, b_uvs)

    # Dense miniature rounded downy pollen-hair nodules in 3 staggered soft rows on LOD0 (reads as soft plush velvet!)
    if lod == 0:
        for row_idx, y_frac in enumerate((-0.42, 0.0, 0.42)):
            n_dots = 16 if row_idx == 1 else 13
            for k in range(n_dots):
                f = (k + 0.35 + 0.25 * (row_idx % 2)) / n_dots
                if f <= 0.05 or f >= 0.95:
                    continue
                s = 0.07 + 0.35 * f
                r0, z0 = fall_spine(s)
                r_m, z_m = fall_spine(max(0.0, s - 0.01))
                r_p, z_p = fall_spine(min(1.0, s + 0.01))
                t2 = Vector((r_p - r_m, 0.0, z_p - z_m)).normalized()
                u2 = Vector((-t2.z, 0.0, t2.x)).normalized()
                env = math.sin(f * math.pi)
                bw_c = 0.0062 * scale * (0.28 + 0.86 * env)
                bh_c = 0.0054 * scale * (0.20 + 0.92 * env)
                y_pos = y_frac * bw_c + rng.uniform(-0.0005, 0.0005) * scale
                h_base = math.sqrt(max(0.05, 1.0 - (y_frac * 0.85) ** 2)) * bh_c * 0.78
                rad_n = 0.0011 * scale * (0.65 + 0.55 * env)
                ht_n  = 0.0028 * scale * (0.55 + 0.65 * env)
                # Miniature 4-sided rounded velvety club (real iris beard hairs have tiny clubbed pollen tips!)
                c_b = Vector((r0, y_pos, z0)) + u2 * h_base
                c_t = c_b + u2 * ht_n + t2 * (ht_n * rng.uniform(-0.18, 0.22))
                ring_b, ring_t = [], []
                for q in range(4):
                    qa = q * (math.pi * 0.5) + 0.4
                    off_b = t2 * (math.cos(qa) * rad_n * 0.85) + Vector((0.0, math.sin(qa) * rad_n * 0.85, 0.0))
                    off_t = t2 * (math.cos(qa) * rad_n * 0.95) + Vector((0.0, math.sin(qa) * rad_n * 0.95, 0.0))
                    ring_b.append(bm.verts.new(throat + frame_rot @ (rot_z @ (c_b + off_b))))
                    ring_t.append(bm.verts.new(throat + frame_rot @ (rot_z @ (c_t + off_t))))
                tip_v = bm.verts.new(throat + frame_rot @ (rot_z @ (c_t + u2 * (rad_n * 0.65))))
                for q in range(4):
                    qn = (q + 1) % 4
                    try:
                        f1 = bm.faces.new((ring_b[q], ring_b[qn], ring_t[qn], ring_t[q]))
                        f1.smooth = True
                        for lp, uv in zip(f1.loops, (uv_q2_beard(0.2, 0.25), uv_q2_beard(0.8, 0.25), uv_q2_beard(0.8, 0.88), uv_q2_beard(0.2, 0.88))):
                            lp[uv_layer].uv = uv
                        f2 = bm.faces.new((ring_t[q], ring_t[qn], tip_v))
                        f2.smooth = True
                        for lp in f2.loops:
                            lp[uv_layer].uv = uv_q2_beard(0.5, 0.97)
                    except ValueError:
                        pass


def add_inner_standard(bm, uv_layer, throat, frame_rot, az_rad: float,
                       scale: float, lod: int, seed: int):
    """Build 1 upright arched royal Iris Inner Standard petal forming the luminous domed crown (Q1)."""
    from mathutils import Matrix, Vector

    rng = random.Random(seed)
    nu = (18, 9, 5)[lod]
    nv = (28, 14, 8)[lod]

    H = 0.088 * scale * rng.uniform(0.96, 1.05)
    W_max = 0.050 * scale * rng.uniform(0.95, 1.06)
    open_r = 0.034 * scale * rng.uniform(0.94, 1.08)
    twist_deg = rng.uniform(-10.0, 10.0)
    ph1 = rng.uniform(0.0, math.tau)
    ph2 = rng.uniform(0.0, math.tau)

    rot_z = Matrix.Rotation(az_rad, 3, "Z")

    def std_spine(s: float) -> tuple[float, float]:
        """Rises steeply from throat, billows smoothly outward at mid-dome, then curves gracefully inward at crown!"""
        r = 0.005 * scale + open_r * math.sin(math.pow(s, 0.72) * math.pi * 0.90) + 0.004 * scale * s
        z = H * (0.04 + 0.96 * math.sin(s * math.pi * 0.52))
        return r, z

    grid_pts, grid_uvs = [], []
    for iy in range(nv + 1):
        s = iy / nv
        r0, z0 = std_spine(s)
        r_m, z_m = std_spine(max(0.0, s - 0.01))
        r_p, z_p = std_spine(min(1.0, s + 0.01))
        t2 = Vector((r_p - r_m, 0.0, z_p - z_m)).normalized()
        inward_2d = Vector((-t2.z, 0.0, t2.x)).normalized()  # points inward toward crown center

        # Narrow claw opening into a plush ROUNDED goblet dome petal (never a sharp diamond point!)
        claw_w = 0.16 * (1.0 - smoothstep(0.08, 0.34, s))
        dome_w = math.pow(math.sin(math.pow(clamp((s - 0.03) / 0.97, 0.0, 1.0), 0.72) * math.pi), 0.68)
        w_cur = max(W_max * (claw_w + 1.0 * dome_w * smoothstep(0.03, 0.32, s)), 0.0014 * scale)

        tw = math.radians(twist_deg * (s ** 1.3))
        ctw, stw = math.cos(tw), math.sin(tw)

        row_p, row_u = [], []
        for ix in range(nu + 1):
            u_loc = ix / nu
            t = 2.0 * u_loc - 1.0
            at = abs(t)

            # Deeply cupped concave bowl curving gracefully inward toward the crown center!
            cup = 0.0130 * scale * (at ** 1.75) * (0.35 + 0.65 * math.sin(s * math.pi))
            # Silky smooth botanical ruffled upper rim (zero polygonal zig-zags!)
            r_env = smoothstep(0.28, 0.72, s) * (at ** 1.85)
            ruffle = (
                0.0028 * scale * math.sin(s * math.pi * 3.5 + ph1)
                + 0.0012 * scale * math.sin(s * math.pi * 6.5 + ph2)
            ) * r_env

            y_lat = t * w_cur * 0.5
            n_off = cup + ruffle
            y_tw = y_lat * ctw - n_off * stw
            n_tw = y_lat * stw + n_off * ctw

            lp = Vector((r0, y_tw, z0)) + inward_2d * n_tw
            row_p.append(throat + frame_rot @ (rot_z @ lp))
            row_u.append(uv_q1_standard(u_loc, s))
        grid_pts.append(row_p)
        grid_uvs.append(row_u)
    _add_grid_surface(bm, uv_layer, grid_pts, grid_uvs)


def add_style_arm(bm, uv_layer, throat, frame_rot, az_rad: float,
                  scale: float, lod: int, seed: int):
    """Build 1 graceful arching petaloid Iris Style Arm hovering just above each golden beard (Q1)."""
    from mathutils import Matrix, Vector

    if lod == 2:
        return  # Micro center organ omitted at distant LOD2
    nu = (6, 4, 3)[lod]
    nv = (10, 6, 4)[lod]
    L = 0.040 * scale
    W = 0.015 * scale
    rot_z = Matrix.Rotation(az_rad, 3, "Z")

    grid_pts, grid_uvs = [], []
    for iy in range(nv + 1):
        s = iy / nv
        # Arches upward and outward directly over the golden beard, with delicately upturned crested tip!
        r0 = 0.004 * scale + L * 0.88 * (s ** 0.92)
        z0 = 0.008 * scale + L * (0.58 * math.sin(s * math.pi * 0.75) + 0.12 * smoothstep(0.70, 1.0, s))
        w_cur = W * (0.45 + 0.65 * math.sin(s * math.pi * 0.88))
        row_p, row_u = [], []
        for ix in range(nu + 1):
            u_loc = ix / nu
            t = 2.0 * u_loc - 1.0
            at = abs(t)
            # Arched hood over the beard + slight central cleft at crested tip
            hood_z = -0.0032 * scale * (at ** 1.6) + 0.0030 * scale * smoothstep(0.75, 1.0, s) * at
            lp = Vector((r0, t * w_cur * 0.5, z0 + hood_z))
            row_p.append(throat + frame_rot @ (rot_z @ lp))
            row_u.append(uv_q1_standard(0.15 + 0.70 * u_loc, 0.08 + 0.84 * s))
        grid_pts.append(row_p)
        grid_uvs.append(row_u)
    _add_grid_surface(bm, uv_layer, grid_pts, grid_uvs)


def add_full_iris_blossom(bm, uv_layer, stem_top, blossom_axis, scale: float,
                          yaw_rad: float, lod: int, seed: int):
    """Assemble a complete botanical White Flag Iris flower:
    ovary + 2 papery spathes + 3 outer falls + 3 fuzzy beards + 3 inner standards + 3 style arms.
    """
    from mathutils import Matrix, Vector

    rng = random.Random(seed)
    z_dir = blossom_axis.normalized()
    # Build frame_rot mapping local +Z to z_dir with yaw_rad around it
    up = Vector((0.0, 0.0, 1.0))
    q_align = up.rotation_difference(z_dir)
    frame_rot = q_align.to_matrix() @ Matrix.Rotation(yaw_rad, 3, "Z")

    # 1. Swollen trigonal ribbed ovary & floral tube sitting cleanly on stem_top
    ov_len = 0.030 * scale
    ov_segs = (14, 10, 6)[lod]
    ov_steps = (8, 5, 4)[lod]
    ov_pts, ov_rads = [], []
    for k in range(ov_steps + 1):
        f = k / ov_steps
        p = stem_top + z_dir * (-0.004 * scale + f * ov_len)
        # Smooth swollen botanical ovary tapering gently into the floral throat
        r = (0.0052 + 0.0042 * math.sin(f * math.pi * 0.92)) * scale
        ov_pts.append(p)
        ov_rads.append(r)
    add_curved_tube_uv(
        bm, uv_layer, ov_pts, ov_rads, uv_q3_leaf,
        segs=ov_segs, v0=0.34, v1=0.68, cap_start=False, cap_end=True, trigonal_amp=0.11,
    )

    # 2. Pair of authentic translucent papery clasping spathe bracts right beneath the bloom!
    spathe_base = stem_top - z_dir * (0.014 * scale)
    add_spathe_bract(bm, uv_layer, spathe_base, z_dir, yaw_rad + 0.35,
                     length=0.056 * scale, max_width=0.022 * scale, cup_r=0.0085 * scale,
                     flare_out=0.014 * scale, lod=lod, seed=seed + 11)
    add_spathe_bract(bm, uv_layer, spathe_base - z_dir * (0.005 * scale), z_dir, yaw_rad + math.pi + 0.15,
                     length=0.048 * scale, max_width=0.019 * scale, cup_r=0.0082 * scale,
                     flare_out=0.012 * scale, lod=lod, seed=seed + 17)

    # 3. Floral throat origin where all 6 tepals & 3 style arms emerge seamlessly
    throat = stem_top + z_dir * (ov_len - 0.007 * scale)

    for k in range(3):
        az_fall = k * (math.tau / 3.0) + rng.uniform(-0.10, 0.10)
        add_outer_fall_and_beard(bm, uv_layer, throat, frame_rot, az_fall, scale, lod, seed + 100 + k * 23)
        add_style_arm(bm, uv_layer, throat, frame_rot, az_fall + rng.uniform(-0.04, 0.04), scale, lod, seed + 200 + k * 19)

        az_std = (k + 0.5) * (math.tau / 3.0) + rng.uniform(-0.10, 0.10)
        add_inner_standard(bm, uv_layer, throat, frame_rot, az_std, scale, lod, seed + 300 + k * 29)


def add_furled_iris_bud(bm, uv_layer, bud_base, bud_dir, scale: float, lod: int, seed: int):
    """Build a realistic spirally furled unopened white iris bud emerging from 2 papery spathe bracts!"""
    from mathutils import Matrix, Vector

    z_dir = bud_dir.normalized()
    q_align = Vector((0.0, 0.0, 1.0)).rotation_difference(z_dir)
    frame_rot = q_align.to_matrix()

    # 2 overlapping papery parchment spathe bracts sheathing the lower half of the bud
    add_spathe_bract(bm, uv_layer, bud_base - z_dir * (0.008 * scale), z_dir, 0.4,
                     length=0.046 * scale, max_width=0.020 * scale, cup_r=0.0072 * scale,
                     flare_out=0.008 * scale, lod=lod, seed=seed + 5)
    add_spathe_bract(bm, uv_layer, bud_base - z_dir * (0.012 * scale), z_dir, math.pi + 0.25,
                     length=0.039 * scale, max_width=0.018 * scale, cup_r=0.0070 * scale,
                     flare_out=0.009 * scale, lod=lod, seed=seed + 9)

    # 3 spirally overlapping tightly furled ivory tepal wraps (REAL twisted bud, NOT a clay cone!)
    nu = (8, 5, 4)[lod]
    nv = (14, 8, 5)[lod]
    L = 0.068 * scale
    R_max = 0.0145 * scale
    for k in range(3):
        az0 = k * (math.tau / 3.0)
        grid_pts, grid_uvs = [], []
        for iy in range(nv + 1):
            s = iy / nv
            # Graceful plump teardrop-lanceolate profile tapering cleanly to twisted pointed apex
            r_env = R_max * math.sin(math.pow(max(s, 0.003), 0.62) * math.pi) * (1.0 - 0.22 * s)
            r_env = max(r_env, 0.0005 * scale if iy == nv else 0.0035 * scale)
            twist = 1.15 * s  # ~66 deg spiral furl!
            z_cur = 0.006 * scale + L * s
            # Slight graceful bend toward tip
            bend_x = 0.004 * scale * (s ** 2.2)
            row_p, row_u = [], []
            for ix in range(nu + 1):
                u_loc = ix / nu
                # Each tepal wraps ~155 deg around the bud core so edges slightly overlap like real folded petals!
                ang = az0 + twist + (u_loc - 0.5) * 2.65
                # Outer overlapping margin sits 1.2mm prouder for realistic visible spiral seam!
                r_cur = r_env * (1.0 + 0.09 * u_loc * math.sin(s * math.pi))
                lp = Vector((bend_x + r_cur * math.cos(ang), r_cur * math.sin(ang), z_cur))
                row_p.append(bud_base + frame_rot @ lp)
                row_u.append(uv_q1_standard(u_loc, s))
            grid_pts.append(row_p)
            grid_uvs.append(row_u)
        _add_grid_surface(bm, uv_layer, grid_pts, grid_uvs)


def add_keeled_sword_leaf(bm, uv_layer, root_pt, length: float, max_width: float,
                          arch_dir_xy, arch_amount: float, twist_deg: float,
                          droop_tip: float, lod: int, seed: int, v_start: float = 0.06):
    """Build a botanically accurate equitant V-keeled Iris sword leaf (6-vert keeled cross-section, Q3 UV!)."""
    from mathutils import Vector

    rng = random.Random(seed)
    steps = (24, 14, 8)[lod]
    dxy = Vector((arch_dir_xy[0], arch_dir_xy[1], 0.0))
    if dxy.length < 1e-6:
        dxy = Vector((1.0, 0.0, 0.0))
    else:
        dxy.normalize()
    perp = Vector((-dxy.y, dxy.x, 0.0))
    up = Vector((0.0, 0.0, 1.0))

    # Subtle organic lateral sway so no two blades feel straight/mechanical
    sway_amp = rng.uniform(-0.012, 0.012) * length
    sway_ph = rng.uniform(0.0, math.tau)

    rings = []
    # 6-vertex keeled iris blade profile: [LeftEdge, FrontKeel, RightEdge, BackKeel] -> wait, 6 verts around
    # perimeter for smooth crisp specular along the raised central keel!
    sec_u = [0.0, 0.25, 0.50, 0.75, 1.0, 0.75, 0.50, 0.25] if lod == 0 else [0.0, 0.50, 1.0, 0.50]
    n_sec = len(sec_u)

    for k in range(steps + 1):
        s = k / steps
        # True sword-iris silhouette: clasps tightly at base (0.48w), widens smoothly to full blade,
        # then tapers gracefully to a slender razor-sharp monocot tip!
        if k == steps:
            w = 0.0004
        else:
            w = max_width * (0.42 * (1.0 - s) + 0.88 * math.sin(math.pow(max(s, 0.005), 0.58) * math.pi)) * (1.0 - 0.16 * s)
        keel_t = 0.0024 * (1.0 - 0.82 * s)
        mid_t  = 0.0012 * (1.0 - 0.84 * s)

        # Graceful natural outward arch + gentle gravity tip droop + subtle organic sway
        r_out = arch_amount * (s ** 1.48)
        z_h = length * (s - droop_tip * (s ** 2.7))
        sway = sway_amp * math.sin(s * math.pi * 1.15 + sway_ph) * smoothstep(0.10, 0.65, s)
        center = root_pt + dxy * r_out + perp * sway + up * z_h

        # Local blade orientation (flat face turns gracefully with organic twist!)
        ang = math.radians(twist_deg * (0.18 + 0.82 * s))
        ca, sa = math.cos(ang), math.sin(ang)
        # Blade width axis primarily tangent (perp), thickness axis primarily radial (dxy), rotated by twist
        w_axis = perp * ca + dxy * sa
        t_axis = -perp * sa + dxy * ca
        # Subtle longitudinal gentle concave fold along the sword blade
        fold = 0.0022 * (1.0 - 0.65 * s)

        if n_sec == 8:
            local_offsets = [
                (-w * 0.50,  fold),           # left sharp margin
                (-w * 0.24, -mid_t * 0.8),    # front left
                ( 0.0,      -keel_t),         # front central keel (crisp highlight!)
                ( w * 0.24, -mid_t * 0.8),    # front right
                ( w * 0.50,  fold),           # right sharp margin
                ( w * 0.24,  mid_t * 0.8),    # back right
                ( 0.0,       keel_t * 1.05),  # back central keel
                (-w * 0.24,  mid_t * 0.8),    # back left
            ]
        else:
            local_offsets = [
                (-w * 0.50,  fold),
                ( 0.0,      -keel_t),
                ( w * 0.50,  fold),
                ( 0.0,       keel_t * 1.05),
            ]
        ring = [bm.verts.new(center + w_axis * ow + t_axis * ot) for (ow, ot) in local_offsets]
        rings.append(ring)

    for k in range(steps):
        va = v_start + (0.98 - v_start) * (k / steps)
        vb = v_start + (0.98 - v_start) * ((k + 1) / steps)
        for q in range(n_sec):
            qn = (q + 1) % n_sec
            ua = sec_u[q]
            ub = sec_u[qn]
            try:
                f = bm.faces.new((rings[k][q], rings[k][qn], rings[k + 1][qn], rings[k + 1][q]))
                f.smooth = True
                for lp, (uu, vv) in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                    lp[uv_layer].uv = uv_q3_leaf(uu, vv)
            except ValueError:
                pass


# ---------------------------------------------------------------------------
# Build Master Material Wired to the 2K Botanical PBR Atlas
# ---------------------------------------------------------------------------

def build_blender_iris_material():
    import bpy

    for path in (TEX_BC, TEX_N, TEX_ORS):
        if not path.exists():
            raise FileNotFoundError(f"Missing 2K PBR texture: {path}")

    mat = bpy.data.materials.get("M_HM_SpringIris") or bpy.data.materials.new("M_HM_SpringIris")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_img(p: Path, cs: str):
        img = bpy.data.images.load(str(p), check_existing=True)
        img.colorspace_settings.name = cs
        return img

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = load_img(TEX_BC, "sRGB")

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = load_img(TEX_N, "Non-Color")

    tex_ors = nt.nodes.new("ShaderNodeTexImage")
    tex_ors.image = load_img(TEX_ORS, "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_ors.outputs["Color"], sep.inputs["Color"])

    # Subtle AO multiply into BaseColor for Cycles studio depth (UE5 uses MP_AMBIENT_OCCLUSION directly!)
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.45
    nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness from ORS.G
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])

    # Tangent Normal from T_HM_SpringIris_N (OpenGL +Y native in Blender!)
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 1.35
    nt.links.new(tex_n.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    # Realistic Botanical Subsurface Scattering driven by ORS.B (petals glow, veins attenuate!)
    if "Subsurface Weight" in bsdf.inputs:
        mul_sss = nt.nodes.new("ShaderNodeMath")
        mul_sss.operation = "MULTIPLY"
        mul_sss.inputs[1].default_value = 0.65
        nt.links.new(sep.outputs["Blue"], mul_sss.inputs[0])
        nt.links.new(mul_sss.outputs["Value"], bsdf.inputs["Subsurface Weight"])
        bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.95, 1.00)
        bsdf.inputs["Subsurface Scale"].default_value = 0.008

    # Subtle satin-wax botanical sheen / specular IOR
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.46
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.08
        bsdf.inputs["Coat Roughness"].default_value = 0.24

    return mat


# ---------------------------------------------------------------------------
# Assemble 1) Pool Stalk Mesh (01..08), 2) Ground Pickup Mesh, 3) Hero Icon Specimen
# ---------------------------------------------------------------------------

def build_pool_stalk_mesh(name: str, spec: dict, mat, lod: int):
    """Build 1 sculpted harvestable pool iris stalk matching exact ue_stalks_table.json geometry coordinates!
    Coordinate mapping for standard FBX export (axis_forward='-Y', axis_up='Z'):
      Blender (X_m, Y_m, Z_m) -> UE (+X_m*100, -Y_m*100, +Z_m*100).
      Therefore Blender local coordinates from UE cm:
        bx = +ue_x / 100.0
        by = -ue_y / 100.0
        bz = +ue_z / 100.0
    """
    import bpy
    import bmesh
    from mathutils import Vector

    idx = int(spec["index"])
    rng = random.Random(20261221 + idx * 137)

    # Exact target blossom throat & root in Blender local meters!
    ue_bl = spec["ue_blossom_local_cm"]
    bx = float(ue_bl[0]) / 100.0
    by = -float(ue_bl[1]) / 100.0
    bz_mid = float(ue_bl[2]) / 100.0
    z_root = float(spec["lo"][2]) / 100.0  # -0.4071 m (sits cleanly on pool floor!)
    # Blossom sits slightly above stem top (~3.8cm above ovary base)
    stem_top = Vector((bx, by, bz_mid - 0.036))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Smooth organically arched cylindrical flower stem from pool floor (z_root) to stem_top
    n_stem = (22, 14, 8)[lod]
    stem_segs = (14, 10, 6)[lod]
    s_pts, s_rads = [], []
    bow_x = rng.uniform(-0.012, 0.012)
    bow_y = rng.uniform(-0.012, 0.012)
    for k in range(n_stem + 1):
        t = k / n_stem
        # Gentle organic S-bow curving cleanly to exact stem_top!
        px = bx * (t ** 1.25) + bow_x * math.sin(t * math.pi)
        py = by * (t ** 1.25) + bow_y * math.sin(t * math.pi)
        pz = z_root + (stem_top.z - z_root) * t
        r = 0.0084 * (1.0 - 0.34 * t)
        s_pts.append(Vector((px, py, pz)))
        s_rads.append(r)
    add_curved_tube_uv(
        bm, uv_layer, s_pts, s_rads, uv_q3_leaf,
        segs=stem_segs, v0=0.02, v1=0.76, cap_start=True, cap_end=False,
    )

    # 2. Full sculpted White Flag Iris blossom anchored at stem_top!
    # Slight natural lean following the stem's upper direction + subtle outward open tilt
    upper_dir = (s_pts[-1] - s_pts[-3]).normalized()
    blossom_axis = (upper_dir * 0.55 + Vector((0.0, 0.0, 1.0)) * 0.45).normalized()
    blossom_scale = rng.uniform(0.96, 1.08)
    yaw_rad = rng.uniform(0.0, math.tau)
    add_full_iris_blossom(bm, uv_layer, stem_top, blossom_axis, blossom_scale, yaw_rad, lod, seed=5000 + idx * 97)

    # 3. 2 slender clasping cauline stem leaves emerging above the waterline (-0.30m) for rich organic silhouette!
    water_z = -0.30
    stem_h_above = max(0.16, stem_top.z - water_z)
    for li in range(2):
        frac = 0.25 + 0.28 * li
        # Interpolate stem attachment point above waterline
        attach_z = water_z + stem_h_above * frac * 0.55
        t_att = clamp((attach_z - z_root) / max(stem_top.z - z_root, 0.05), 0.15, 0.72)
        att_i = min(n_stem - 1, int(t_att * n_stem))
        att_pt = s_pts[att_i].copy()
        ang_l = yaw_rad + li * math.pi + rng.uniform(-0.45, 0.45)
        leaf_len = clamp(stem_h_above * (0.58 - 0.14 * li), 0.14, 0.30)
        add_keeled_sword_leaf(
            bm, uv_layer, att_pt,
            length=leaf_len,
            max_width=0.019 * rng.uniform(0.9, 1.12),
            arch_dir_xy=(math.cos(ang_l), math.sin(ang_l)),
            arch_amount=leaf_len * rng.uniform(0.24, 0.36),
            twist_deg=rng.uniform(-22.0, 22.0),
            droop_tip=0.14,
            lod=lod,
            seed=6000 + idx * 31 + li * 13,
            v_start=0.22,
        )

    # 4. Selectively add an emerging companion side bud on the 3 tallest stalks (01, 03, 05) for lush natural variety!
    if idx in (0, 2, 4) and stem_top.z > 0.20:
        node_idx = int(n_stem * 0.68)
        node_pt = s_pts[node_idx].copy()
        bud_az = yaw_rad + 1.35 + rng.uniform(-0.3, 0.3)
        b_dir_xy = Vector((math.cos(bud_az), math.sin(bud_az), 0.0))
        b_pts, b_rads = [], []
        b_steps = (10, 6, 4)[lod]
        for k in range(b_steps + 1):
            t = k / b_steps
            p = node_pt + b_dir_xy * (0.056 * (t ** 0.85)) + Vector((0.0, 0.0, 0.095 * t))
            b_pts.append(p)
            b_rads.append(0.0042 * (1.0 - 0.25 * t))
        add_curved_tube_uv(bm, uv_layer, b_pts, b_rads, uv_q3_leaf, segs=(10, 6, 5)[lod], v0=0.35, v1=0.72, cap_start=False, cap_end=False)
        bud_dir = (b_pts[-1] - b_pts[-2]).normalized()
        add_furled_iris_bud(bm, uv_layer, b_pts[-1], bud_dir, blossom_scale * 0.82, lod, seed=7000 + idx * 41)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.uv_layers.active_index = 0
    me.uv_layers[0].active_render = True
    me.update(calc_edges=True)
    return me


def build_hero_specimen_mesh(name: str, mat, lod: int, for_pickup: bool = False):
    """Build the museum-grade freshly harvested single-plant botanical White Flag Iris specimen:
    - Used directly for BOTH the 1x2 Backpack Icon (Cycles GPU) AND SM_HM_T3_SpringIris_Pickup (UE5 world drop)!
    - Clean natural oblique-cut harvested stem base clasped by 5 organically curved keeled sword leaves (ZERO bulb!)
    - Full sculpted high-detail White Flag Iris blossom tilted gracefully toward camera/viewer
    - Spirally furled companion side bud emerging from translucent papery spathes
    """
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Gracefully S-curved harvested flower stem (clean 32-deg oblique botanical stem cut at Z=0.006m!)
    n_stem = (26, 14, 8)[lod]
    stem_segs = (18, 10, 6)[lod]
    stem_pts, stem_rads = [], []
    for k in range(n_stem + 1):
        t = k / n_stem
        z = 0.006 + t * 0.305
        x = -0.015 * (t ** 1.18) - 0.007 * math.sin(t * math.pi)
        y = 0.006 * math.sin(t * math.pi)
        r = 0.0074 * (1.0 - 0.24 * t)
        stem_pts.append(Vector((x, y, z)))
        stem_rads.append(r)
    add_curved_tube_uv(
        bm, uv_layer, stem_pts, stem_rads, uv_q3_leaf,
        segs=stem_segs, v0=0.05, v1=0.78, cap_start=True, cap_end=False, bevel_start_tilt=0.55,
    )

    # 2. Hero Sculpted White Flag Iris Blossom anchored cleanly on stem_pts[-1]
    # Classic botanical masterpiece 3/4 pose (yaw=+16 deg):
    # - 1 lush front-right Outer Fall cascading toward the viewer showing its full golden-veined throat & plush velvet beard!
    # - 1 sweeping left Outer Fall + 1 framing back-right Fall
    # - 3 rounded luminous Inner Standards crowning gracefully behind & above the open glowing golden heart!
    blossom_axis = Vector((-0.05, -0.36, 0.93)).normalized()
    add_full_iris_blossom(
        bm, uv_layer,
        stem_top=stem_pts[-1],
        blossom_axis=blossom_axis,
        scale=1.18,
        yaw_rad=math.radians(16.0),
        lod=lod,
        seed=8801,
    )

    # 3. Companion spirally furled unopened white iris bud branching gracefully from mid-stem node to the right!
    node_pt = stem_pts[int(n_stem * 0.36)]
    b_steps = (14, 8, 5)[lod]
    b_pts, b_rads = [], []
    for k in range(b_steps + 1):
        t = k / b_steps
        p = Vector((
            node_pt.x + 0.088 * (t ** 0.86),
            node_pt.y + 0.008 * math.sin(t * math.pi),
            node_pt.z + 0.118 * (t - 0.08 * (t ** 2.2)),
        ))
        b_pts.append(p)
        b_rads.append(0.0046 * (1.0 - 0.24 * t))
    add_curved_tube_uv(bm, uv_layer, b_pts, b_rads, uv_q3_leaf, segs=(12, 8, 5)[lod], v0=0.28, v1=0.76, cap_start=False, cap_end=False)
    bud_dir = (b_pts[-1] - b_pts[-2]).normalized()
    bud_dir = (bud_dir * 0.78 + Vector((0.10, -0.14, 0.62)).normalized() * 0.22).normalized()
    add_furled_iris_bud(bm, uv_layer, b_pts[-1], bud_dir, scale=1.02, lod=lod, seed=8823)

    # Authentic clasping cauline nodal bract wrapping the exact side-bud fork (eliminates any bare T-pipe stem junction!)
    add_spathe_bract(
        bm, uv_layer,
        origin=node_pt - Vector((0.0, 0.0, 0.018)),
        axis_z=Vector((0.28, -0.05, 0.96)).normalized(),
        az_rad=math.radians(-65.0),
        length=0.072,
        max_width=0.021,
        cup_r=0.0076,
        flare_out=0.015,
        lod=lod,
        seed=8849,
    )

    # 4. Lush asymmetric botanical fan of 7 equitant keeled aquatic sword leaves sheathing the harvested stem base!
    leaf_specs = [
        # (root_offset, length, max_width, arch_dir_xy, arch_amount, twist_deg, droop_tip, seed, v_start)
        (Vector((-0.003,  0.001, 0.007)), 0.325, 0.0285, (-0.98, -0.16), 0.104,  22.0, 0.17, 9101, 0.05),
        (Vector((-0.005, -0.003, 0.010)), 0.235, 0.0255, (-0.94, -0.34), 0.120, -24.0, 0.24, 9102, 0.07),
        (Vector((-0.001,  0.004, 0.013)), 0.360, 0.0230, (-0.86,  0.48), 0.054,  14.0, 0.13, 9103, 0.09),
        (Vector(( 0.003, -0.002, 0.008)), 0.295, 0.0275, ( 0.96, -0.24), 0.096, -24.0, 0.19, 9104, 0.05),
        (Vector(( 0.004,  0.003, 0.011)), 0.215, 0.0240, ( 0.92,  0.38), 0.110,  28.0, 0.23, 9105, 0.08),
        # 2 shorter outer basal sheathing blades wrapping the lower stem naturally like real wild iris fans!
        (Vector((-0.004, -0.005, 0.006)), 0.165, 0.0240, (-0.88, -0.46), 0.068, -16.0, 0.16, 9106, 0.04),
        (Vector(( 0.004, -0.005, 0.006)), 0.155, 0.0230, ( 0.85, -0.52), 0.062,  18.0, 0.15, 9107, 0.04),
    ]
    for roff, llen, lw, adir, aamt, tw, drp, lsd, vst in leaf_specs:
        add_keeled_sword_leaf(
            bm, uv_layer, roff, llen, lw, adir, aamt, tw, drp, lod, lsd, v_start=vst
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # For world ground pickup: lay freshly plucked sprig gently resting on ground (~44 cm long, blossom slightly propped!)
    if for_pickup:
        tf = Matrix.Rotation(math.radians(79.0), 4, "X") @ Matrix.Rotation(math.radians(12.0), 4, "Z") @ Matrix.Scale(0.92, 4)
        bmesh.ops.transform(bm, matrix=tf, verts=bm.verts)
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        bmesh.ops.translate(bm, vec=Vector((-(min(xs) + max(xs)) * 0.5, -(min(ys) + max(ys)) * 0.5, -min(zs))), verts=bm.verts)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.uv_layers.active_index = 0
    me.uv_layers[0].active_render = True
    me.update(calc_edges=True)
    return me


def export_lodgroup_fbx(base_name: str, lod_meshes: list, out_path: Path):
    """Export an UE5-compliant LODGroup FBX (Empty parent with fbx_type='LodGroup' + LOD0/LOD1/LOD2 children)."""
    import bpy

    scene = bpy.context.scene
    root = bpy.data.objects.new(f"LODGroup_{base_name}", None)
    root.empty_display_type = "PLAIN_AXES"
    root["fbx_type"] = "LodGroup"
    scene.collection.objects.link(root)

    objs = [root]
    lod_tris = []
    for li, me in enumerate(lod_meshes):
        me.calc_loop_triangles()
        lod_tris.append(len(me.loop_triangles))
        ob = bpy.data.objects.new(f"{base_name}_LOD{li}", me)
        scene.collection.objects.link(ob)
        ob.parent = root
        objs.append(ob)

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root

    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"EMPTY", "MESH"},
        use_custom_props=True,
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        axis_forward="-Y",
        axis_up="Z",
        use_tspace=True,
        path_mode="STRIP",
    )

    for o in reversed(objs):
        bpy.data.objects.remove(o, do_unlink=True)
    return lod_tris


# ---------------------------------------------------------------------------
# Stage 1: Build All 8 Pool Stalks + Ground Pickup (3 LODs each) & Master .blend
# ---------------------------------------------------------------------------

def run_build():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"

    stalks = json.loads(STALKS_JSON.read_text(encoding="utf-8"))
    mat = build_blender_iris_material()

    manifest = {
        "revision": "SunkenSpringIris_V2_20261221",
        "textures": {
            "bc":  str(TEX_BC),
            "n":   str(TEX_N),
            "ors": str(TEX_ORS),
        },
        "stalks": [],
    }

    # 1. Export all 8 individual sculpted 3-LOD pool stalks preserving exact ue_stalks_table coordinates!
    for spec in stalks:
        sname = spec["name"]
        lod_meshes = [build_pool_stalk_mesh(f"{sname}_LOD{li}", spec, mat, li) for li in (0, 1, 2)]
        fbx_p = OUT_EXPORT / f"{sname}.fbx"
        tris = export_lodgroup_fbx(sname, lod_meshes, fbx_p)
        for me in lod_meshes:
            bpy.data.meshes.remove(me, do_unlink=True)
        manifest["stalks"].append({
            "index": spec["index"],
            "name": sname,
            "fbx": str(fbx_p),
            "lods_tris": tris,
            "ue_root_cm": spec["ue_root_cm"],
            "ue_blossom_local_cm": spec["ue_blossom_local_cm"],
            "ue_blossom_z_cm": spec["ue_blossom_z_cm"],
        })
        print(f"[V2 Build] Exported {sname} LOD_tris={tris}", flush=True)

    # 2. Export sculpted 3-LOD ground pickup sprig SM_HM_T3_SpringIris_Pickup.fbx
    pick_lods = [build_hero_specimen_mesh(f"SM_HM_T3_SpringIris_Pickup_LOD{li}", mat, li, for_pickup=True) for li in (0, 1, 2)]
    pick_fbx = OUT_EXPORT / "SM_HM_T3_SpringIris_Pickup.fbx"
    pick_tris = export_lodgroup_fbx("SM_HM_T3_SpringIris_Pickup", pick_lods, pick_fbx)
    for me in pick_lods:
        bpy.data.meshes.remove(me, do_unlink=True)
    manifest["pickup"] = {"name": "SM_HM_T3_SpringIris_Pickup", "fbx": str(pick_fbx), "lods_tris": pick_tris}
    print(f"[V2 Build] Exported SM_HM_T3_SpringIris_Pickup LOD_tris={pick_tris}", flush=True)

    # 3. Build upright LOD0 Hero Specimen object and save Master .blend for Cycles GPU icon + macro shots!
    me_hero = build_hero_specimen_mesh("SpringIris_V2_Hero_Mesh", mat, lod=0, for_pickup=False)
    me_hero.calc_loop_triangles()
    ob_hero = bpy.data.objects.new("SpringIris_V2_Hero", me_hero)
    scene.collection.objects.link(ob_hero)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLND))

    MANIFEST_V2.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"SPRING_IRIS_V2_BUILD_OK=1 hero_tris={len(me_hero.loop_triangles)} stalks={len(manifest['stalks'])}", flush=True)


# ---------------------------------------------------------------------------
# Stage 2: Render Photorealistic 1x2 Icon (1024x2048 -> 512x1024) + Macro Blossom Shot
# ---------------------------------------------------------------------------

def run_icon():
    import bpy
    from mathutils import Vector

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLND))
    scene = bpy.context.scene
    ob = bpy.data.objects["SpringIris_V2_Hero"]

    # Configure Cycles GPU (RTX 3080 Ti CUDA) with AgX cinematic tone mapping
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 160
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 10
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 6
    scene.cycles.transmission_bounces = 4
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
        scene.cycles.device = "GPU"
    except Exception:
        pass

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.05

    world = bpy.data.worlds.new("IrisV2StudioWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.18, 0.22, 1.0)
        bg.inputs["Strength"].default_value = 0.24
    scene.world = world

    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    lo = Vector([min(v[i] for v in pts) for i in range(3)])
    hi = Vector([max(v[i] for v in pts) for i in range(3)])
    ctr = (lo + hi) * 0.5
    span = hi - lo

    def add_light(name, pos, energy, sx, sy, rgb):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.color = rgb
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        lo_o = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo_o)
        lo_o.location = ctr + Vector(pos)
        lo_o.rotation_euler = (ctr - lo_o.location).to_track_quat("-Z", "Y").to_euler()

    # Botanical 4-point macro studio rig:
    # Strong raking key light carves petal ruffles & leaf keels; strong cool-warm backlight illuminates SSS veins!
    add_light("KeyRakingLeft", (-1.05, -1.15,  0.85), 62.0, 0.65, 0.90, (1.00, 0.97, 0.92))
    add_light("FillSoftRight", ( 1.15, -1.25, -0.10), 20.0, 0.95, 0.95, (0.82, 0.92, 1.00))
    add_light("BackSSS_Top",   ( 0.15,  1.10,  0.55), 72.0, 0.65, 0.95, (0.94, 0.98, 1.00))
    add_light("RimLowLeft",    (-1.15,  0.45, -0.25), 28.0, 0.50, 0.90, (0.90, 0.98, 0.96))

    cam_d = bpy.data.cameras.new("IrisV2Cam")
    cam_d.type = "ORTHO"
    cam_o = bpy.data.objects.new("IrisV2Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    # --- Render 1: Official 1x2 Icon (1024x2048 supersampled -> 512x1024 RGBA) ---
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 2048
    scene.render.resolution_percentage = 100

    cam_o.location = Vector((ctr.x, lo.y - 1.50, ctr.z + 0.005))
    cam_o.rotation_euler = (Vector((ctr.x, ctr.y, ctr.z)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    # Fit 1:2 aspect cleanly with ~82% visual fill (matching bolete_mushroom.png!)
    need_w = span.x / 0.84
    need_h = span.z / 0.86
    cam_d.ortho_scale = max(need_h, need_w * 2.0)

    scene.render.filepath = str(RAW_ICON)
    bpy.ops.render.render(write_still=True)

    # --- Render 2: High-Resolution Macro Blossom Close-up (1024x1024 on dark slate backdrop) for QA! ---
    scene.render.film_transparent = False
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.055, 0.068, 1.0)
        bg.inputs["Strength"].default_value = 0.35
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.cycles.samples = 128

    blossom_ctr = Vector((ctr.x - 0.015, ctr.y, hi.z - 0.095))
    cam_o.location = blossom_ctr + Vector((-0.09, -0.68, 0.14))
    cam_o.rotation_euler = (blossom_ctr - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.ortho_scale = 0.225
    scene.render.filepath = str(RAW_MACRO)
    bpy.ops.render.render(write_still=True)

    print(f"SPRING_IRIS_V2_ICON_RENDER_OK=1 raw={RAW_ICON} macro={RAW_MACRO}", flush=True)


# ---------------------------------------------------------------------------
# Stage 3: Downsample to Official 512x1024 RGBA Icon + Build Visual QA Comparison Sheet
# ---------------------------------------------------------------------------

def run_qa():
    from PIL import Image, ImageDraw
    import numpy as np

    im = Image.open(RAW_ICON).convert("RGBA")
    arr = np.asarray(im)
    alpha = arr[..., 3]
    ys, xs = np.where(alpha > 12)
    if len(xs) == 0:
        raise RuntimeError("Rendered icon is empty!")

    # Tight alpha-crop & recenter cleanly inside 512x1024 (82-86% canvas fill, matching bolete_mushroom.png!)
    pad = 12
    x0, x1 = max(0, int(xs.min()) - pad), min(im.width, int(xs.max()) + pad)
    y0, y1 = max(0, int(ys.min()) - pad), min(im.height, int(ys.max()) + pad)
    crop = im.crop((x0, y0, x1, y1))

    out_w, out_h = 512, 1024
    max_w, max_h = int(out_w * 0.88), int(out_h * 0.88)
    scale = min(max_w / crop.width, max_h / crop.height)
    nw = max(1, int(round(crop.width * scale)))
    nh = max(1, int(round(crop.height * scale)))
    resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    px = (out_w - nw) // 2
    py = (out_h - nh) // 2
    canvas.alpha_composite(resized, (px, py))
    canvas.save(OUT_ICON, optimize=True)

    # Build 4-panel visual QA sheet:
    # [Bolete Reference (dark UI)] | [Iris V2 (dark UI)] | [Iris V2 (slate UI)] | [Macro Blossom 1024]
    H = 640
    slot_w = 320
    macro_im = Image.open(RAW_MACRO).convert("RGB").resize((H, H), Image.Resampling.LANCZOS)
    sheet = Image.new("RGB", (slot_w * 3 + H + 48, H + 52), (18, 22, 26))
    draw = ImageDraw.Draw(sheet)

    def paste_slot(x_off: int, icon_im: Image.Image, bg_rgb: tuple[int, int, int], label: str):
        box = Image.new("RGBA", (slot_w, H), (*bg_rgb, 255))
        sc = icon_im.resize((slot_w, H), Image.Resampling.LANCZOS)
        box.alpha_composite(sc)
        sheet.paste(box.convert("RGB"), (x_off, 38))
        draw.rectangle([x_off, 38, x_off + slot_w - 1, 38 + H - 1], outline=(78, 92, 108), width=2)
        draw.text((x_off + 10, 12), label, fill=(230, 236, 244))

    if BOLETE_ICON.exists():
        paste_slot(12, Image.open(BOLETE_ICON).convert("RGBA"), (24, 28, 34), "Ref: bolete_mushroom (1x2)")
    paste_slot(12 + slot_w + 8, canvas, (24, 28, 34), "V2: sunken_spring_iris (Dark UI)")
    paste_slot(12 + (slot_w + 8) * 2, canvas, (64, 72, 82), "V2: sunken_spring_iris (Mid Slate)")
    mx = 12 + (slot_w + 8) * 3
    sheet.paste(macro_im, (mx, 38))
    draw.rectangle([mx, 38, mx + H - 1, 38 + H - 1], outline=(78, 92, 108), width=2)
    draw.text((mx + 10, 12), "V2 Macro Blossom (2K PBR Atlas)", fill=(230, 236, 244))
    sheet.save(QA_SHEET)

    fill_x = nw / out_w
    fill_y = nh / out_h
    print(f"SPRING_IRIS_V2_QA_OK=1 icon={OUT_ICON} fill=({fill_x:.2f},{fill_y:.2f}) qa={QA_SHEET}", flush=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    mode = "build"
    if "--mode" in args:
        mode = args[args.index("--mode") + 1]
    if mode == "build":
        run_build()
    elif mode == "icon":
        run_icon()
    elif mode == "qa":
        run_qa()
    else:
        raise ValueError(f"Unknown mode: {mode}")


if __name__ == "__main__":
    main()
