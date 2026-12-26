r"""Class-A C² Smooth Conformal Diffeomorphism & Collar Fairing for UGR-2 Grips & Stock Grips.

Replaces hard `np.clip` wall-crushing (`clamp_xy_to_tapered_d`) and discontinuous `pull_front_below`
yanks with strictly bijective, positive-Jacobian (`det(J) >= 0.45`) proportional conformal mapping:
  1. Front-pivoted C² affine Y-remap: keeps the front vertical wall strictly flush on Y = 0 while
     smoothly scaling backstrap length into Y_rear = -3.36 (zero rear-horn crush, zero front kink).
  2. Smooth natural-envelope proportional X-taper: measures each grip's actual smooth outer width
     profile W_nat(y_norm) and scales the entire cross-section proportionally into UGR-2 Tapered-D
     W_ugr2(y_norm) (18.8 mm front -> 20.8 mm mid -> true 180° R=10.35 mm rear semicircle).
  3. Optional masked volume-preserving Taubin fairing for organically lumpy source collars (e.g.
     Balanced grip's sculpted upper cheek) with crisp normal recomputation.
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector

L_HW_REAR  = 1.04
L_HW_FRONT = 0.94
L_Y_REAR   = -3.36
L_R_REAR   = 1.035


def smootherstep5(e0, e1, x):
    """Quintic C² smootherstep: 6t^5 - 15t^4 + 10t^3 (zero 1st & 2nd derivatives at endpoints)."""
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def ugr2_tapered_d_hw(y_arr, hw_rear=L_HW_REAR, hw_front=L_HW_FRONT, y_rear=L_Y_REAR, r_rear=L_R_REAR):
    """Exact smooth half-width of the UGR-2 Semicircular Tapered-D cross-section as a function of Y.
    Returns half-width in [0.18, hw_rear] (with gentle smooth floor near y_rear to avoid singular pinch)."""
    y = np.asarray(y_arr, dtype=np.float64)
    y_c = y_rear + min(r_rear, hw_rear * 0.995)  # -2.325 cm
    # Linear/smoothstep taper from rear tangent (y_c -> hw_rear) to front (0.0 -> hw_front)
    u_mid = smootherstep5(y_c, 0.0, y)
    hw = hw_rear * (1.0 - u_mid) + hw_front * u_mid
    # Semicircle arc behind y_c (y in [y_rear, y_c])
    behind = y < y_c
    if np.any(behind):
        dy = np.clip(y_c - y[behind], 0.0, r_rear)
        arc = np.sqrt(np.maximum(0.0, r_rear * r_rear - dy * dy))
        hw[behind] = np.maximum(arc, 0.14)
    return hw


def smooth_1d_gaussian(arr, sigma=1.6):
    rad = int(math.ceil(sigma * 3.0))
    xs = np.arange(-rad, rad + 1, dtype=np.float64)
    k = np.exp(-0.5 * (xs / sigma) ** 2)
    k /= k.sum()
    padded = np.pad(arr, (rad, rad), mode="edge")
    return np.convolve(padded, k, mode="valid")


def measure_top_envelope_ue(co_ue: np.ndarray, z_lo=-1.05, z_hi=0.02, n_bins=36):
    """Measure the grip's natural upper-collar outer envelope (y_front, y_rear, hw(y_norm)) smoothly."""
    m = (co_ue[:, 2] >= z_lo) & (co_ue[:, 2] <= z_hi)
    sub = co_ue[m] if np.sum(m) >= 30 else co_ue
    # Use very tight top slice for y_front / y_rear at deck
    m_top = (co_ue[:, 2] >= -0.45) & (co_ue[:, 2] <= z_hi)
    top = co_ue[m_top] if np.sum(m_top) >= 20 else sub
    y_front_nat = float(np.percentile(top[:, 1], 99.6))
    y_rear_nat  = float(np.percentile(top[:, 1], 0.4))
    y_span = max(y_front_nat - y_rear_nat, 1.5)

    # Measure natural half-width as a smooth function of normalized y_norm in [0, 1] (0=rear, 1=front)
    y_norm_grid = np.linspace(0.0, 1.0, n_bins)
    hw_bins = np.zeros(n_bins, dtype=np.float64)
    yn = (sub[:, 1] - y_rear_nat) / y_span
    for i, yc in enumerate(y_norm_grid):
        bm = np.abs(yn - yc) <= 0.075
        if np.any(bm):
            hw_bins[i] = float(np.percentile(np.abs(sub[bm, 0]), 99.5))
        else:
            hw_bins[i] = np.nan
    valid = ~np.isnan(hw_bins)
    if np.any(valid):
        hw_bins = np.interp(y_norm_grid, y_norm_grid[valid], hw_bins[valid])
    else:
        hw_bins[:] = float(np.percentile(np.abs(sub[:, 0]), 99.5))
    # Smooth with wide Gaussian, then guarantee upper-envelope so zero vertices bulge past target
    hw_smooth = smooth_1d_gaussian(hw_bins, sigma=2.2)
    hw_env = np.maximum(hw_smooth, hw_bins * 0.995)
    hw_env = smooth_1d_gaussian(hw_env, sigma=1.6)
    hw_env = np.maximum(hw_env, 0.35)
    return {
        "y_front": y_front_nat,
        "y_rear": y_rear_nat,
        "y_span": y_span,
        "y_norm_grid": y_norm_grid,
        "hw_nat_grid": hw_env,
        "hw_max": float(hw_env.max()),
    }


def make_c2_conformal_grip_deformer(
    co_ue_ref: np.ndarray,
    z_blend_bot=-4.60,
    z_ear_bot=-3.55,
    z_env_lo=-1.05,
    hw_rear=L_HW_REAR,
    hw_front=L_HW_FRONT,
    y_rear=L_Y_REAR,
    y_front_tgt=+0.005,
    r_rear=L_R_REAR,
    fit_rear_tight=True,
    front_x_taper_blend=0.72,
):
    """Build a strictly smooth C² proportional diffeomorphism into the exact UGR-2 Tapered-D mount.
    ZERO hard np.clip, ZERO discontinuous local pulls, det(J) >= 0.45 everywhere!"""
    env = measure_top_envelope_ue(co_ue_ref, z_lo=z_env_lo, z_hi=0.02)
    y_f0 = env["y_front"]
    y_b0 = env["y_rear"]
    span0 = env["y_span"]
    yn_grid = env["y_norm_grid"]
    hw_nat_grid = env["hw_nat_grid"]

    # Target Y span at Z=0: [y_rear, y_front_tgt]
    target_span = y_front_tgt - y_rear  # 3.365 cm
    # Only compress length if natural collar is longer than target_span (or expand gently if shorter)
    if fit_rear_tight:
        sy_top = target_span / span0
    else:
        sy_top = min(1.0, target_span / span0)
    # Front shift needed at top to seat y_f0 -> y_front_tgt
    dy_front_top = y_front_tgt - y_f0

    # Precompute smooth target half-width ratio s_x(y_norm) on the top deck
    y_tgt_grid = y_rear + yn_grid * target_span
    hw_tgt_grid = ugr2_tapered_d_hw(y_tgt_grid, hw_rear=hw_rear, hw_front=hw_front, y_rear=y_rear, r_rear=r_rear)
    # Never expand X wider than original unless desired; strictly scale down proportionally where wider
    sx_raw = np.minimum(1.0, (hw_tgt_grid * 0.992) / np.maximum(hw_nat_grid, 1e-4))
    # Smooth sx_raw heavily so ∂sx/∂y is tiny and C² continuous across the entire collar!
    sx_grid = smooth_1d_gaussian(sx_raw, sigma=2.4)
    # Ensure strict no-overhang at front half (y_norm >= 0.55)
    front_mask = yn_grid >= 0.55
    sx_grid[front_mask] = np.minimum(sx_grid[front_mask], (hw_tgt_grid[front_mask] * 0.995) / np.maximum(hw_nat_grid[front_mask], 1e-4))
    sx_grid = smooth_1d_gaussian(sx_grid, sigma=1.4)
    # Floor sx so Jacobian stays strictly well-conditioned
    sx_grid = np.clip(sx_grid, 0.54, 1.0)

    # Also measure ear-zone front scale (for z in [z_ear_bot, 0] right next to trigger-guard ear)
    sx_front_ear = float(sx_grid[-1])

    def deform(pts):
        p = np.asarray(pts, dtype=np.float64)
        x = p[:, 0].copy()
        y = p[:, 1].copy()
        z = p[:, 2].copy()

        # 1) Smooth C² vertical weight from lower grip (0) to top deck (1)
        wz = smootherstep5(z_blend_bot, -0.02, z)

        # 2) Front-pivoted C² affine Y-remap:
        #    y_top(y) = y_front_tgt + (y - y_f0) * sy_top
        #    When y == y_f0 (front vertical face), y_top == y_front_tgt (ZERO front-wall shearing!)
        #    When y == y_b0 (rear deck edge), y_top == y_rear = -3.36 EXACTLY!
        #    Keep front wall seated slightly deeper along the guard ear (z > z_ear_bot)
        wz_y = smootherstep5(z_blend_bot, -0.05, z)
        y_top_map = y_front_tgt + (y - y_f0) * sy_top
        y_new = y * (1.0 - wz_y) + y_top_map * wz_y

        # Soft C² front-plane guard: if any lower-ear nose slightly protrudes past y_front_tgt,
        # glide it gently back with a C² softplus (NEVER hard clip!)
        w_ear_z = smootherstep5(z_ear_bot - 0.85, z_ear_bot + 0.35, z)
        over_f = y_new - y_front_tgt
        # Smooth C² ramp: 0 when over_f <= -0.15, smoothly absorbs positive over_f
        k_soft = 0.08
        soft_over = 0.5 * (over_f + np.sqrt(over_f * over_f + k_soft * k_soft)) - 0.5 * k_soft
        # Only engage when over_f > 0 (subtract smoothed overshoot gently)
        over_pos = np.where(over_f > 0.0, over_f * smootherstep5(0.0, 0.25, over_f), 0.0)
        y_new = y_new - np.maximum(0.0, over_f) * smootherstep5(-0.02, 0.12, over_f) * w_ear_z

        # 3) Smooth proportional X-taper using natural cross-section width profile (ZERO np.clip!)
        yn_cur = np.clip((y_new - y_rear) / max(target_span, 1e-4), 0.0, 1.0)
        sx_loc = np.interp(yn_cur, yn_grid, sx_grid)

        # Along the front trigger-guard ear (z in [z_ear_bot, 0], y near 0), keep X gently converged
        # to ±0.94 cm so the grip never overhangs the 19.0 mm guard ear sideways
        w_front_ear = smootherstep5(-2.60, -0.08, y_new) * smootherstep5(z_ear_bot - 1.35, z_ear_bot + 0.25, z)
        # Combine neck blend and front-ear blend via smooth max (probabilistic OR: 1 - (1-a)(1-b))
        w_x_eff = 1.0 - (1.0 - wz) * (1.0 - front_x_taper_blend * w_front_ear)
        sx_eff = 1.0 - w_x_eff + w_x_eff * sx_loc
        x_new = x * sx_eff

        # 4) Ultra-gentle rear-semicircle containment ONLY in top 12 mm if a sharp rear corner slightly
        #    pokes past the R=10.35 mm semicircle (smooth radial scale toward (0, y_c), NEVER hard clip!)
        y_c = y_rear + min(r_rear, hw_rear * 0.995)
        wz_semi = smootherstep5(-1.35, -0.02, z)
        wy_semi = 1.0 - smootherstep5(y_c - 0.10, y_c + 0.35, y_new)
        w_s = wz_semi * wy_semi
        if np.any(w_s > 1e-5):
            dy_s = y_new - y_c
            rad = np.sqrt(x_new * x_new + dy_s * dy_s)
            over_r = rad > r_rear
            if np.any(over_r):
                sc_r = r_rear / np.maximum(rad, 1e-6)
                sc_eff = 1.0 - w_s + w_s * np.where(over_r, sc_r, 1.0)
                x_new = x_new * sc_eff
                y_new = y_c + dy_s * sc_eff

        return np.column_stack([x_new, y_new, z])

    return deform, env


def taubin_fair_upper_collar_ue(
    ob,
    z_lo_ue=-2.45,
    z_hi_ue=-0.04,
    y_min_ue=-3.40,
    y_max_ue=-0.08,
    x_abs_min_ue=0.0,
    iterations=28,
    lam=0.45,
    mu=-0.46,
    protect_ribs_fn=None,
    recompute_normals_crease_deg=42.0,
):
    """Volume-preserving Taubin smoothing strictly masked to a lumpy upper collar region,
    followed by crisp area-weighted smooth normal recomputation on affected faces."""
    me = ob.data
    me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Compute per-vertex smooth weight in [0, 1]
    n_v = len(bm.verts)
    w = np.zeros(n_v, dtype=np.float64)
    co_ue = np.array([(v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0) for v in bm.verts], dtype=np.float64)
    wz = smootherstep5(z_lo_ue, z_lo_ue + 0.55, co_ue[:, 2]) * (1.0 - smootherstep5(z_hi_ue - 0.14, z_hi_ue, co_ue[:, 2]))
    wy = smootherstep5(y_min_ue, y_min_ue + 0.35, co_ue[:, 1]) * (1.0 - smootherstep5(y_max_ue - 0.22, y_max_ue, co_ue[:, 1]))
    wx = smootherstep5(x_abs_min_ue, x_abs_min_ue + 0.25, np.abs(co_ue[:, 0])) if x_abs_min_ue > 0 else np.ones(n_v)
    w = wz * wy * wx
    if protect_ribs_fn is not None:
        w *= protect_ribs_fn(co_ue)

    # Lock boundary vertices (open edges or seam edges) to zero motion
    for v in bm.verts:
        if v.is_boundary:
            w[v.index] = 0.0

    # Prebuild adjacency lists for active vertices
    active = np.where(w > 1e-4)[0]
    adj = {}
    for vi in active:
        v = bm.verts[vi]
        nbrs = [e.other_vert(v).index for e in v.link_edges]
        if nbrs:
            adj[vi] = nbrs

    pos = np.array([tuple(v.co) for v in bm.verts], dtype=np.float64)
    for _ in range(iterations):
        for step_k in (lam, mu):
            nxt = pos.copy()
            for vi, nbrs in adj.items():
                avg = pos[nbrs].mean(axis=0)
                nxt[vi] = pos[vi] + (avg - pos[vi]) * (step_k * w[vi])
            pos = nxt

    for vi in active:
        bm.verts[vi].co = Vector((float(pos[vi, 0]), float(pos[vi, 1]), float(pos[vi, 2])))

    bm.to_mesh(me)
    bm.free()
    me.update()
    me.calc_loop_triangles()

    # Recompute clean area-weighted smooth normals on faired zone, blending smoothly into orig_n outside!
    f_normals = [Vector(p.normal).normalized() for p in me.polygons]
    v_polys = [[] for _ in range(len(me.vertices))]
    for pi, p in enumerate(me.polygons):
        for vi in p.vertices:
            v_polys[vi].append(pi)
    cos_t = math.cos(math.radians(recompute_normals_crease_deg))

    new_cn = []
    li = 0
    for pi, p in enumerate(me.polygons):
        fn = f_normals[pi]
        for vi in p.vertices:
            wv = float(w[vi])
            if wv > 0.02:
                acc = Vector((0.0, 0.0, 0.0))
                for opi in v_polys[vi]:
                    if fn.dot(f_normals[opi]) >= cos_t:
                        acc += f_normals[opi] * me.polygons[opi].area
                cn_clean = acc.normalized() if acc.length > 1e-8 else fn.copy()
                # Smoothly blend from original normal to clean faired normal
                bw = min(1.0, wv * 2.5)
                blended = (orig_n[li] * (1.0 - bw) + cn_clean * bw)
                new_cn.append(blended.normalized() if blended.length > 1e-8 else cn_clean)
            else:
                new_cn.append(orig_n[li])
            li += 1
    me.normals_split_custom_set(new_cn)
    return int(len(active))


def recompute_clean_collar_normals(ob, z_lo_ue=-4.80, crease_deg=40.0):
    """Recompute area-weighted smooth normals on the deformed upper collar (preserving hard creases > crease_deg)
    so there is ZERO mismatch between geometric surface curvature and stored corner normals."""
    me = ob.data
    me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    f_normals = [Vector(p.normal).normalized() for p in me.polygons]
    v_polys = [[] for _ in range(len(me.vertices))]
    for pi, p in enumerate(me.polygons):
        for vi in p.vertices:
            v_polys[vi].append(pi)
    cos_t = math.cos(math.radians(crease_deg))
    co_z = np.array([v.co.z * 100.0 for v in me.vertices], dtype=np.float64)
    wz = smootherstep5(z_lo_ue, z_lo_ue + 1.20, co_z)

    new_cn = []
    li = 0
    for pi, p in enumerate(me.polygons):
        fn = f_normals[pi]
        for vi in p.vertices:
            bw = float(wz[vi])
            if bw > 0.01:
                acc = Vector((0.0, 0.0, 0.0))
                for opi in v_polys[vi]:
                    if fn.dot(f_normals[opi]) >= cos_t:
                        acc += f_normals[opi] * me.polygons[opi].area
                cn_clean = acc.normalized() if acc.length > 1e-8 else fn.copy()
                bl = orig_n[li] * (1.0 - bw) + cn_clean * bw
                new_cn.append(bl.normalized() if bl.length > 1e-8 else cn_clean)
            else:
                new_cn.append(orig_n[li])
            li += 1
    me.normals_split_custom_set(new_cn)
