r"""All-New Pure Hard-Surface CAD PHANTOM-SL V3.1 ("幻影后握把 · 军工五轴 CNC 精密重建").

Refinements from V3.0 turnaround self-audit:
  1. Remove protruding front tenon completely — replace with strictly-buried top-only UGR-2 light-blocker tenon
     (Z in [+0.01, +0.25], inset 2 mm inside Tapered-D perimeter) -> 100% razor-clean top & vertical front mating wall!
  2. Replace pot-bellied curved backstrap with sleek, taut, athletic 18-deg straight-raked tactical AR-15 silhouette
     (Tyrant Designs MOD / Fortis Torque / Strike Industries precision billet aesthetic) with crisp angled CNC baseplate!
  3. True jet-black vulcanized rubber (BC=0.008) for 13 crisp low-profile front finger slats + flush-inlaid micro-ribbed
     backstrap palm pad (eliminating bulky tire-treads!), creating dramatic tungsten-silver vs jet-black material contrast!
  4. Razor-crisp 34-deg CNC chamfered Warren aerospace truss (3 bold open see-through cutouts), recessed dark-Ti
     side spec-plate with sharp laser-etched graphics, flush Torx T6 titanium bolts & crimson micro-index pin!
"""
import json, math, sys, time
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector

RIFLE_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_Rifles")
sys.path.insert(0, str(RIFLE_TOOLS))
from step2_build_all18_rifles_blender import (
    L_HW_REAR, L_HW_FRONT, L_Y_REAR, L_R_REAR,
    sample_tapered_d_2d, export_ue_bin,
)
from ugr2_cnc_guard_builder_v2 import add_loft_to_bm, smoothstep

t0 = time.time()
WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_CleanV4_M4Pilot\PhantomV3_CAD")
TEX_DIR  = WORK_DIR / "Textures"
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\RearGripUGR2_CleanV4_M4Pilot")
for d in (TEX_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


def eval_pchip_1d(ctrl_z, ctrl_v, z_arr):
    """Monotone-preserving PCHIP cubic interpolation (zero overshoot, zero ripples!)."""
    cz = np.asarray(ctrl_z, dtype=np.float64)[::-1]
    cv = np.asarray(ctrl_v, dtype=np.float64)[::-1]
    n = len(cz)
    m = np.zeros(n, dtype=np.float64)
    for i in range(n):
        if i == 0:
            m[i] = (cv[1] - cv[0]) / (cz[1] - cz[0])
        elif i == n - 1:
            m[i] = (cv[-1] - cv[-2]) / (cz[-1] - cz[-2])
        else:
            d0 = (cv[i] - cv[i-1]) / (cz[i] - cz[i-1])
            d1 = (cv[i+1] - cv[i]) / (cz[i+1] - cz[i])
            m[i] = 0.0 if (d0 * d1 <= 0.0) else (2.0 / (1.0 / d0 + 1.0 / d1))
    zs = np.clip(np.asarray(z_arr, dtype=np.float64), cz[0], cz[-1])
    idx = np.clip(np.searchsorted(cz, zs) - 1, 0, n - 2)
    h = cz[idx + 1] - cz[idx]
    t = (zs - cz[idx]) / h
    t2 = t * t; t3 = t2 * t
    return (2*t3 - 3*t2 + 1)*cv[idx] + (t3 - 2*t2 + t)*h*m[idx] + (-2*t3 + 3*t2)*cv[idx+1] + (t3 - t2)*h*m[idx+1]


# =============================================================================
# SLEEK, TAUT 18-DEG TACTICAL AR-15 BILLET GRIP ENVELOPE (exact Manny hand grasp!)
# =============================================================================
CTRL_Z   = [ 0.00, -1.00, -2.05, -3.48, -4.40, -6.00, -7.80, -9.35, -10.15]
# Dead-vertical front mating wall Y=+0.015 from Z=0.00 down to Z=-3.48 (0.00 mm flush with rectangular guard!),
# then taut straight 17-deg tactical front rake down to Z=-10.15 (NO forward bulge!)
CTRL_YF  = [+0.015, +0.015, +0.015, +0.010, -0.22, -0.72, -1.30, -1.80, -2.02]
# Exact UGR-2 rear Y=-3.36 at Z=0.00, flowing smoothly into taut athletic 18-deg tactical backstrap (NO pot-belly!)
CTRL_YR  = [-3.36, -3.42, -3.76, -4.38, -4.78, -5.42, -6.08, -6.58, -6.40]
# Half-width: exact UGR-2 Tapered-D (0.94 / 1.04) at Z=0.00 -> ergonomic 1.44 cm athletic billet palm width!
CTRL_HWF = [ 0.94,  0.96,  1.00,  1.08,  1.18,  1.30,  1.34,  1.34,  1.26]
CTRL_HWR = [ 1.04,  1.07,  1.14,  1.26,  1.36,  1.45,  1.46,  1.44,  1.32]


def grip_profile(z):
    yf  = float(eval_pchip_1d(CTRL_Z, CTRL_YF,  z))
    yr  = float(eval_pchip_1d(CTRL_Z, CTRL_YR,  z))
    hwf = float(eval_pchip_1d(CTRL_Z, CTRL_HWF, z))
    hwr = float(eval_pchip_1d(CTRL_Z, CTRL_HWR, z))
    return yf, yr, hwf, hwr


def sample_cnc_rail_xy(hw_back: float, hw_front: float, y_back: float, y_front: float,
                       c_b: float = 0.085, c_f: float = 0.085, round_back: bool = False):
    """Crisp flat-cheeked 5-axis CNC machined 2D section in (X, Y) with sharp 45-deg chamfers!"""
    span = max(0.18, y_front - y_back)
    cf = min(c_f, hw_front * 0.42, span * 0.36)
    cb = min(c_b, hw_back  * 0.42, span * 0.36)
    if round_back:
        # Faceted ergonomic CNC backstrap (flat parallel side cheeks + crisp chamfered rounded back arch!)
        r_b = min(hw_back * 0.72, span * 0.55)
        y_c = y_back + r_b
        pts = []
        for k in range(11):
            ang = math.pi * (k / 10.0)
            pts.append((hw_back * math.cos(ang), y_c - r_b * math.sin(ang)))
        pts.extend([
            (-hw_front,      y_front - cf),
            (-hw_front + cf, y_front),
            (+hw_front - cf, y_front),
            (+hw_front,      y_front - cf),
        ])
        return np.array(pts, dtype=np.float64)
    else:
        # Pure crisp 8-point CNC octagon (flat cheeks, flat front/back, crisp 45-deg bevels!)
        pts_r = [
            (+hw_back - cb,  y_back),
            (+hw_back,       y_back + cb),
            (+hw_front,      y_front - cf),
            (+hw_front - cf, y_front),
        ]
        pts_l = [(-x, y) for (x, y) in reversed(pts_r)]
        return np.array(pts_r + pts_l, dtype=np.float64)


def add_cylinder_ue(bm, p0_ue, p1_ue, radius_ue, segs=18, mat_tag=0, cap_bevel=0.022):
    v0 = np.asarray(p0_ue, dtype=np.float64); v1 = np.asarray(p1_ue, dtype=np.float64)
    axis = v1 - v0; L = float(np.linalg.norm(axis))
    if L < 1e-5: return
    ez = axis / L
    ref = np.array([0.0, 0.0, 1.0]) if abs(ez[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    ex = np.cross(ref, ez); ex /= np.linalg.norm(ex)
    ey = np.cross(ez, ex)
    angs = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
    cb = min(cap_bevel, L * 0.25, radius_ue * 0.35)
    rings = []
    for s, r in ((0.0, radius_ue - cb), (cb, radius_ue), (L - cb, radius_ue), (L, radius_ue - cb)):
        c = v0 + ez * s
        rings.append([tuple(c + (math.cos(a) * ex + math.sin(a) * ey) * r) for a in angs])
    add_loft_to_bm(bm, rings, mat_tag=mat_tag, cap_ends=True)


def add_torx_screw_ue(bm, center_ue, normal_x_sign: float, head_r=0.140, head_h=0.048, mat_bolt=2):
    cx, cy, cz = center_ue
    sgn = 1.0 if normal_x_sign >= 0 else -1.0
    angs = np.linspace(0.0, 2.0 * math.pi, 24, endpoint=False)
    rings = []
    for dx, r_base, star_amp in (
        (-0.08,           head_r * 0.95, 0.0),
        (+0.008,          head_r,        0.0),
        (+head_h,         head_r * 0.84, 0.0),
        (+head_h + 0.003, head_r * 0.54, 0.14),
        (+0.006,          head_r * 0.42, 0.18),
    ):
        ring = [(cx + sgn * dx, cy + r_base * (1.0 + star_amp * math.cos(6.0 * a)) * math.cos(a),
                 cz + r_base * (1.0 + star_amp * math.cos(6.0 * a)) * math.sin(a)) for a in angs]
        if sgn < 0: ring = list(reversed(ring))
        rings.append(ring)
    add_loft_to_bm(bm, rings, mat_tag=mat_bolt, cap_ends=True)


def build_phantom_v3_geometry():
    bm_m = bmesh.new()
    bm_r = bmesh.new()

    # =========================================================================
    # 0. STRICTLY BURIED TOP-ONLY LIGHT-BLOCKER TENON (Z in [+0.01, +0.26], inset 2 mm -> ZERO front protrusion!)
    # =========================================================================
    xy_ten = sample_tapered_d_2d(
        36, hw_rear=L_HW_REAR - 0.18, hw_front=L_HW_FRONT - 0.18,
        y_rear=L_Y_REAR + 0.22, y_front=-0.16, r_front=0.08, r_rear=(L_HW_REAR - 0.18) * 0.95,
    )
    rings_ten = [
        [(float(x), float(y), +0.00) for x, y in xy_ten],
        [(float(x), float(y), +0.20) for x, y in xy_ten],
        [(float(x * 0.90), float(y * 0.96), +0.26) for x, y in xy_ten],
    ]
    add_loft_to_bm(bm_m, rings_ten, mat_tag=1, cap_ends=True)

    # =========================================================================
    # 1. MONOLITHIC UPPER CNC MOUNTING COLLAR (Z in [-2.18, +0.01])
    #    Top deck Z=0.00 = EXACT UGR-2 Tapered-D; Front wall Y=+0.015 = DEAD-VERTICAL 0.00 mm flush!
    # =========================================================================
    zs_up = np.linspace(+0.01, -2.18, 18)
    rings_up = []
    for z in zs_up:
        yf, yr, hwf, hwr = grip_profile(z)
        t_top = smoothstep(-1.35, -0.02, z)
        xy = sample_tapered_d_2d(
            48, hw_rear=hwr, hw_front=hwf, y_rear=yr, y_front=yf,
            r_front=0.075 + 0.035 * (1.0 - t_top),
            r_rear=min(hwr * 0.985, L_R_REAR + 0.10 * (1.0 - t_top)),
        )
        rings_up.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_to_bm(bm_m, rings_up, mat_tag=0, cap_ends=True)

    # =========================================================================
    # 2. CONTINUOUS FRONT CNC BILLET RAIL (Z in [-9.45, -1.98])
    #    Razor-flat billet cheeks + crisp 45-deg chamfers + dead-vertical Y=+0.015 down to Z=-3.48!
    # =========================================================================
    zs_rail = np.linspace(-1.98, -9.45, 36)
    rings_fr = []
    for z in zs_rail:
        yf, yr, hwf, hwr = grip_profile(z)
        span = yf - yr
        rail_depth = max(1.06, min(1.34, span * 0.27))
        # Crisp corner fillets merging seamlessly into upper collar (Z>-2.55) & lower baseplate (Z<-8.95)
        w_gus = smoothstep(-2.65, -2.02, z) + (1.0 - smoothstep(-9.42, -8.85, z))
        rail_depth += 0.36 * min(1.0, w_gus)
        yb = yf - rail_depth
        # Gently inset front aluminum face below Z=-3.55 so jet-black rubber finger slats nest cleanly!
        w_rib = smoothstep(-3.48, -3.68, z) * (1.0 - smoothstep(-8.98, -9.24, z))
        yf_m = yf - 0.12 * w_rib
        hw_b = hwf + (hwr - hwf) * 0.28
        xy = sample_cnc_rail_xy(hw_b, hwf, yb, yf_m, c_b=0.085, c_f=0.085, round_back=False)
        rings_fr.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_to_bm(bm_m, rings_fr, mat_tag=0, cap_ends=True)

    # =========================================================================
    # 3. CONTINUOUS REAR CNC BILLET BACKSTRAP RAIL (Z in [-9.45, -1.98])
    # =========================================================================
    rings_rr = []
    for z in zs_rail:
        yf, yr, hwf, hwr = grip_profile(z)
        span = yf - yr
        rail_depth = max(1.10, min(1.38, span * 0.27))
        w_gus = smoothstep(-2.65, -2.02, z) + (1.0 - smoothstep(-9.42, -8.85, z))
        rail_depth += 0.38 * min(1.0, w_gus)
        yf_r = yr + rail_depth
        w_pad = smoothstep(-2.30, -2.62, z) * (1.0 - smoothstep(-8.90, -9.22, z))
        yr_m = yr + 0.10 * w_pad
        xy = sample_cnc_rail_xy(hwr, hwr * 0.96, yr_m, yf_r, c_b=0.09, c_f=0.085, round_back=True)
        rings_rr.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_to_bm(bm_m, rings_rr, mat_tag=0, cap_ends=True)

    # =========================================================================
    # 4. 2 CRISP AEROSPACE WARREN-TRUSS CROSS-STRUTS (3 RAZOR-CLEAN HOLLOW CNC WINDOWS!)
    # =========================================================================
    truss_defs = [
        (-4.15, 0.80, -5.60, 0.82, 0.22),   # Upper diagonal strut (clean ~35-deg aerospace angle!)
        (-8.05, 0.80, -6.55, 0.82, 0.21),   # Lower counter-diagonal strut -> crisp Warren Z-Truss!
    ]
    for zf_s, off_f, zr_s, off_r, ht_s in truss_defs:
        yf0, _, _, _ = grip_profile(zf_s)
        _, yr1, _, _ = grip_profile(zr_s)
        p_start = np.array([yf0 - off_f, zf_s], dtype=np.float64)
        p_end   = np.array([yr1 + off_r, zr_s], dtype=np.float64)
        d_vec = p_end - p_start; L_s = float(np.linalg.norm(d_vec))
        e_t = d_vec / L_s; e_n = np.array([-e_t[1], e_t[0]])
        rings_tr = []
        for k in range(13):
            u = k / 12.0
            c_yz = p_start + d_vec * u
            _, _, hwf_k, hwr_k = grip_profile(c_yz[1])
            hw_k = (hwf_k * (1.0 - u) + hwr_k * u) - 0.080  # Crisp 0.8 mm recessed 5-axis machined relief!
            fl = 1.0 + 0.36 * ((1.0 - smoothstep(0.0, 0.22, u)) + smoothstep(0.78, 1.0, u))
            ht = ht_s * fl
            ch = min(0.068, hw_k * 0.22, ht * 0.42)
            sec_2d = np.array([
                (+hw_k - ch, -ht), (+hw_k, -ht + ch), (+hw_k, +ht - ch), (+hw_k - ch, +ht),
                (-hw_k + ch, +ht), (-hw_k, +ht - ch), (-hw_k, -ht + ch), (-hw_k + ch, -ht),
            ], dtype=np.float64)
            rings_tr.append([(float(sx), float((c_yz + e_n * sn)[0]), float((c_yz + e_n * sn)[1])) for sx, sn in sec_2d])
        add_loft_to_bm(bm_m, rings_tr, mat_tag=0, cap_ends=True)

    # =========================================================================
    # 5. CRISP ANGULAR FLARED CNC BASEPLATE (Z in [-10.18, -9.12] — sharp tactical heel, NOT round potato!)
    # =========================================================================
    zs_base = [-9.12, -9.32, -9.55, -9.85, -10.06, -10.18]
    rings_bs = []
    for i, z in enumerate(zs_base):
        yf, yr, hwf, hwr = grip_profile(z)
        flare = 0.085 if i in (2, 3) else (0.025 if i == 1 else -0.07 * max(0, i - 3))
        # Crisp angular base collar extending cleanly rearward along the tactical rake!
        yr_b = yr - 0.14 * (1 if i in (2, 3) else 0)
        xy = sample_cnc_rail_xy(hwr + flare, hwf + flare, yr_b - flare*0.4, yf + flare*0.5, c_b=0.11, c_f=0.11, round_back=True)
        rings_bs.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_to_bm(bm_m, rings_bs, mat_tag=0, cap_ends=True)

    # =========================================================================
    # 6. RECESSED DARK-TI SIDE SPEC-PLATES + FLUSH TORX T6 TITANIUM BOLTS + CRIMSON MICRO-PIN
    # =========================================================================
    for sgn in (-1.0, +1.0):
        # Sharp chamfered parallelogram dark-Ti spec plate on flat upper billet cheek
        plate_yz = np.array([
            [-0.42, -0.48],
            [-2.48, -0.48],
            [-2.78, -1.68],
            [-0.58, -1.68],
        ], dtype=np.float64)
        c_yz = plate_yz.mean(axis=0)
        rings_pl = []
        for dx, sc in ((-0.08, 1.04), (+0.016, 1.00), (+0.040, 0.93)):
            ring = []
            for py, pz in plate_yz:
                q_yz = c_yz + (np.array([py, pz]) - c_yz) * sc
                yf_q, yr_q, hwf_q, hwr_q = grip_profile(q_yz[1])
                u_q = np.clip((q_yz[0] - yr_q) / max(0.5, yf_q - yr_q), 0.0, 1.0)
                hw_q = hwr_q * (1.0 - u_q) + hwf_q * u_q
                ring.append((float(sgn * (hw_q - 0.012 + dx)), float(q_yz[0]), float(q_yz[1])))
            if sgn < 0: ring = list(reversed(ring))
            rings_pl.append(ring)
        add_loft_to_bm(bm_m, rings_pl, mat_tag=1, cap_ends=True)

        # 2 Crisp titanium accent racing-grooves embossed slightly on the dark-Ti spec plate (clean machined aesthetic!)
        for gz, gy0, gy1 in ((-0.88, -0.78, -2.18), (-1.18, -0.84, -1.85)):
            yf_q, yr_q, hwf_q, hwr_q = grip_profile(gz)
            u0 = np.clip((gy0 - yr_q) / max(0.5, yf_q - yr_q), 0.0, 1.0)
            u1 = np.clip((gy1 - yr_q) / max(0.5, yf_q - yr_q), 0.0, 1.0)
            x0 = sgn * ((hwr_q*(1-u0) + hwf_q*u0) + 0.025)
            x1 = sgn * ((hwr_q*(1-u1) + hwf_q*u1) + 0.025)
            add_cylinder_ue(bm_m, (x0, gy0, gz), (x1, gy1, gz), 0.024, segs=8, mat_tag=2, cap_bevel=0.008)

        # 2 Flush Torx T6 titanium bolts on upper collar
        for by, bz, r_b in ((-0.70, -1.46, 0.130), (-2.34, -0.70, 0.130)):
            yf_q, yr_q, hwf_q, hwr_q = grip_profile(bz)
            u_q = np.clip((by - yr_q) / max(0.5, yf_q - yr_q), 0.0, 1.0)
            hw_q = hwr_q * (1.0 - u_q) + hwf_q * u_q + 0.016
            add_torx_screw_ue(bm_m, (sgn * hw_q, by, bz), sgn, head_r=r_b, head_h=0.046, mat_bolt=2)

        # 1 Tiny crimson-anodized titanium micro-index pin
        py_c, pz_c = -2.54, -1.42
        yf_c, yr_c, hwf_c, hwr_c = grip_profile(pz_c)
        u_c = np.clip((py_c - yr_c) / max(0.5, yf_c - yr_c), 0.0, 1.0)
        hw_c = hwr_c * (1.0 - u_c) + hwf_c * u_c + 0.016
        add_cylinder_ue(bm_m, (sgn * (hw_c - 0.06), py_c, pz_c), (sgn * (hw_c + 0.044), py_c, pz_c), 0.084, segs=18, mat_tag=3, cap_bevel=0.022)

        # 4 Lower frame rail Torx T6 panel-retention bolts
        for bz_l, is_front in ((-4.15, True), (-8.50, True), (-5.20, False), (-8.50, False)):
            yf_q, yr_q, hwf_q, hwr_q = grip_profile(bz_l)
            by_l = (yf_q - 0.56) if is_front else (yr_q + 0.64)
            hw_q = (hwf_q if is_front else hwr_q) - 0.008
            add_torx_screw_ue(bm_m, (sgn * hw_q, by_l, bz_l), sgn, head_r=0.118, head_h=0.042, mat_bolt=2)

    # =========================================================================
    # 7. JET-BLACK VULCANIZED RUBBER FRONT GRIP INSERT + 13 CRISP LOW-PROFILE ANTI-SLIP SLATS!
    #    Strictly below Z=-3.55 -> ZERO trigger guard overlap, razor-crisp horizontal tactile slats!
    # =========================================================================
    zs_fpad = np.linspace(-3.55, -9.15, 26)
    rings_fp = []
    for z in zs_fpad:
        yf, yr, hwf, hwr = grip_profile(z)
        end_t = smoothstep(-3.55, -3.72, z) * (1.0 - smoothstep(-8.96, -9.15, z))
        hw_p = hwf * (0.76 + 0.06 * end_t)
        xy = sample_cnc_rail_xy(hw_p, hw_p * 0.90, yf - 0.50, yf - 0.02 + 0.03 * end_t, c_b=0.05, c_f=0.12, round_back=False)
        rings_fp.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_to_bm(bm_r, rings_fp, mat_tag=0, cap_ends=True)

    # 13 razor-crisp, tight, precision-beveled front rubber anti-slip slats (Z=-3.76..-8.86)!
    for zr in np.linspace(-3.76, -8.86, 13):
        yf, _, hwf, _ = grip_profile(zr)
        hw_r = hwf * 0.84
        rings_rb = []
        for dz, dy_out, hw_sc in ((-0.125, -0.02, 0.96), (-0.090, +0.072, 1.00), (0.0, +0.092, 1.00), (+0.090, +0.072, 1.00), (+0.125, -0.02, 0.96)):
            z_k = zr + dz
            yf_k, _, _, _ = grip_profile(z_k)
            hw_k = hw_r * hw_sc
            xy = sample_cnc_rail_xy(hw_k, hw_k * 0.84, yf_k - 0.38, yf_k + dy_out, c_b=0.04, c_f=0.14, round_back=False)
            rings_rb.append([(float(x), float(y), float(z_k)) for x, y in xy])
        add_loft_to_bm(bm_r, rings_rb, mat_tag=0, cap_ends=True)

    # =========================================================================
    # 8. FLUSH-INLAID JET-BLACK RUBBER BACKSTRAP PALM PAD + 14 LOW-PROFILE TACTILE PALM SLATS!
    #    Cleanly inset inside aluminum rail edges (ZERO bulky tire-treads!)
    # =========================================================================
    zs_rpad = np.linspace(-2.40, -9.05, 26)
    rings_rp = []
    for z in zs_rpad:
        yf, yr, hwf, hwr = grip_profile(z)
        end_t = smoothstep(-2.40, -2.65, z) * (1.0 - smoothstep(-8.82, -9.05, z))
        hw_p = hwr * (0.72 + 0.06 * end_t)
        xy = sample_cnc_rail_xy(hw_p, hw_p * 0.90, yr + 0.02 - 0.03 * end_t, yr + 0.52, c_b=0.14, c_f=0.05, round_back=True)
        rings_rp.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_to_bm(bm_r, rings_rp, mat_tag=0, cap_ends=True)

    for zr in np.linspace(-2.82, -8.68, 14):
        _, yr, _, hwr = grip_profile(zr)
        hw_r = hwr * 0.72
        rings_br = []
        for dz, dy_out, hw_sc in ((-0.105, +0.02, 0.96), (-0.072, -0.048, 1.00), (0.0, -0.062, 1.00), (+0.072, -0.048, 1.00), (+0.105, +0.02, 0.96)):
            z_k = zr + dz
            _, yr_k, _, _ = grip_profile(z_k)
            hw_k = hw_r * hw_sc
            xy = sample_cnc_rail_xy(hw_k, hw_k * 0.86, yr_k + dy_out, yr_k + 0.40, c_b=0.12, c_f=0.04, round_back=True)
            rings_br.append([(float(x), float(y), float(z_k)) for x, y in xy])
        add_loft_to_bm(bm_r, rings_br, mat_tag=0, cap_ends=True)

    return bm_m, bm_r


def make_bake_mat(name: str, bc, dark, wear, rough, r_var, metal, g_scl, g_amp, w_str, mode: str, img=None):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 32; ao.inputs["Distance"].default_value = 0.024
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = g_scl
    n_micro.inputs["Detail"].default_value = 9.0
    n_micro.inputs["Roughness"].default_value = 0.56
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    cr_w = nt.nodes.new("ShaderNodeValToRGB")
    cr_w.color_ramp.elements[0].position = 0.520; cr_w.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr_w.color_ramp.elements[1].position = 0.595; cr_w.color_ramp.elements[1].color = (w_str, w_str, w_str, 1)
    nt.links.new(geom.outputs["Pointiness"], cr_w.inputs["Fac"])

    cr_ao = nt.nodes.new("ShaderNodeValToRGB")
    cr_ao.color_ramp.elements[0].position = 0.22; cr_ao.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr_ao.color_ramp.elements[1].position = 0.88; cr_ao.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(ao.outputs["AO"], cr_ao.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission"); nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    if mode == "BC":
        m1 = nt.nodes.new("ShaderNodeMix"); m1.data_type = "RGBA"
        m1.inputs["A"].default_value = dark; m1.inputs["B"].default_value = bc
        nt.links.new(cr_ao.outputs["Color"], m1.inputs["Factor"])
        m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"
        m2.inputs["B"].default_value = wear
        nt.links.new(cr_w.outputs["Color"], m2.inputs["Factor"])
        nt.links.new(m1.outputs["Result"], m2.inputs["A"])
        nt.links.new(m2.outputs["Result"], em.inputs["Color"])
    elif mode == "ORM":
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.22; mr.inputs["From Max"].default_value = 0.78
        mr.inputs["To Min"].default_value = max(0.14, rough - r_var); mr.inputs["To Max"].default_value = min(0.92, rough + r_var)
        nt.links.new(n_micro.outputs["Fac"], mr.inputs["Value"])
        m_r = nt.nodes.new("ShaderNodeMix"); m_r.data_type = "FLOAT"
        m_r.inputs["B"].default_value = max(0.14, rough - 0.12)
        nt.links.new(cr_w.outputs["Color"], m_r.inputs["Factor"])
        nt.links.new(mr.outputs["Result"], m_r.inputs["A"])
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(cr_ao.outputs["Color"], comb.inputs["Red"])
        nt.links.new(m_r.outputs["Result"], comb.inputs["Green"])
        comb.inputs["Blue"].default_value = metal
        nt.links.new(comb.outputs["Color"], em.inputs["Color"])
    elif mode == "N":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = g_amp; bump.inputs["Distance"].default_value = 0.00020
        nt.links.new(n_micro.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if img is not None:
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img
        nt.nodes.active = tn
    return mat


def finalize_and_bake_part(bm, name: str, sub_palettes: list, tex_prefix: str, res: int, crease_deg: float = 34.0):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) >= math.radians(crease_deg)]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.uv_layers.new(name="UVMap")
    for idx in range(len(sub_palettes)):
        me.materials.append(bpy.data.materials.new(f"_tmp_{name}_{idx}"))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.012, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"; prefs.get_devices()
    for d in prefs.devices: d.use = (d.type != "CPU")
    sc.cycles.samples = 32; sc.cycles.use_denoising = False
    sc.render.bake.margin = 16; sc.render.bake.use_clear = True

    paths = {}
    for mode, cs, btype, is_n in (("BC", "sRGB", "EMIT", False), ("ORM", "Non-Color", "EMIT", False), ("N", "Non-Color", "NORMAL", True)):
        out_p = TEX_DIR / f"{tex_prefix}_{mode}.png"
        img = bpy.data.images.new(f"_img_{tex_prefix}_{mode}", res, res, alpha=False)
        img.colorspace_settings.name = cs
        tmp_mats = []
        for si, sp in enumerate(sub_palettes):
            m = make_bake_mat(f"_bm_{tex_prefix}_{mode}_{si}", *sp, mode=mode, img=img)
            me.materials[si] = m; tmp_mats.append(m)
        for o in bpy.data.objects: o.select_set(False)
        ob.select_set(True); bpy.context.view_layer.objects.active = ob
        if is_n:
            sc.render.bake.normal_space = "TANGENT"
            sc.render.bake.normal_r = "POS_X"; sc.render.bake.normal_g = "NEG_Y"; sc.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type=btype)
        img.filepath_raw = str(out_p); img.file_format = "PNG"; img.save()
        bpy.data.images.remove(img)
        for m in tmp_mats: bpy.data.materials.remove(m)
        paths[mode.lower()] = str(out_p)

    me.materials.clear()
    me.materials.append(bpy.data.materials.new(f"M_{tex_prefix}"))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    me.uv_layers.new(name="UVMap_Aux")
    uv0 = np.empty(len(me.loops) * 2, dtype=np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv0)
    me.uv_layers[1].data.foreach_set("uv", uv0)
    me.update()
    return ob, paths


def render_standalone_turntable(ob_combined, tex_metal, tex_rubber):
    def bind_pbr(slot_idx, texs):
        mat = ob_combined.data.materials[slot_idx]; mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        im_bc = bpy.data.images.load(texs["bc"]); im_bc.colorspace_settings.name = "sRGB"
        t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = im_bc
        nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

        im_orm = bpy.data.images.load(texs["orm"]); im_orm.colorspace_settings.name = "Non-Color"
        t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = im_orm
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        im_n = bpy.data.images.load(texs["n"]); im_n.colorspace_settings.name = "Non-Color"
        t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = im_n
        sep_n = nt.nodes.new("ShaderNodeSeparateColor"); comb_n = nt.nodes.new("ShaderNodeCombineColor")
        inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
        nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
        nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1]); nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    bind_pbr(0, tex_metal)
    bind_pbr(1, tex_rubber)

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"; sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 560; sc.render.resolution_y = 640
    sc.world = bpy.data.worlds.new("StudioW"); sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.042, 0.048, 0.058, 1.0)

    ctr = Vector((0.0, 0.032, -0.050))
    for ln, pos, e in [("Key", (0.28, -0.22, 0.24), 4.0), ("Fill", (-0.26, -0.10, 0.14), 2.0), ("Rim", (0.05, 0.30, 0.10), 2.8)]:
        ld = bpy.data.lights.new(ln, "AREA"); ld.energy = e; ld.size = 0.16
        lo = bpy.data.objects.new(ln, ld); bpy.context.collection.objects.link(lo)
        lo.location = ctr + Vector(pos)
        lo.rotation_euler = (ctr - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("C"); cam_d.lens = 75.0
    cam = bpy.data.objects.new("C", cam_d); bpy.context.collection.objects.link(cam)
    sc.camera = cam

    for tag, off in (
        ("side",      (0.28,  0.00, 0.00)),
        ("front_q34", (0.20, -0.20, 0.05)),
        ("rear_q34",  (0.20, +0.20, 0.06)),
        ("top_q34",   (0.16, -0.15, 0.22)),
    ):
        cam.location = ctr + Vector(off)
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(WORK_DIR / f"preview_{tag}.png")
        bpy.ops.render.render(write_still=True)
    print("PHANTOM_V3_TURNTABLE_RAW_DONE", flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0

    bm_m, bm_r = build_phantom_v3_geometry()

    # Aerospace bead-blasted tungsten-titanium billet + dark-Ti spec plate + polished Ti bolts + crimson micro-pin
    metal_pals = [
        ((0.235, 0.252, 0.278, 1.0), (0.095, 0.104, 0.118, 1.0), (0.485, 0.510, 0.545, 1.0), 0.32, 0.035, 0.88, 1500.0, 0.020, 0.28),
        ((0.058, 0.064, 0.074, 1.0), (0.022, 0.025, 0.030, 1.0), (0.165, 0.178, 0.198, 1.0), 0.36, 0.035, 0.82, 1800.0, 0.018, 0.22),
        ((0.520, 0.540, 0.568, 1.0), (0.200, 0.212, 0.228, 1.0), (0.760, 0.780, 0.805, 1.0), 0.20, 0.025, 0.95, 2200.0, 0.012, 0.32),
        ((0.460, 0.024, 0.030, 1.0), (0.160, 0.008, 0.010, 1.0), (0.680, 0.095, 0.105, 1.0), 0.26, 0.030, 0.84, 1800.0, 0.012, 0.22),
    ]
    # True jet-black tactical vulcanized rubber (dramatic contrast against tungsten-titanium CNC skeleton!)
    rubber_pals = [
        ((0.007, 0.008, 0.009, 1.0), (0.003, 0.003, 0.004, 1.0), (0.022, 0.024, 0.027, 1.0), 0.82, 0.05, 0.03, 2800.0, 0.075, 0.06),
    ]

    ob_m, tex_m = finalize_and_bake_part(bm_m, "PhantomV3_Billet", metal_pals, "T_PhantomV3_Billet", res=2048, crease_deg=34.0)
    ob_r, tex_r = finalize_and_bake_part(bm_r, "PhantomV3_Rubber", rubber_pals, "T_PhantomV3_Rubber", res=1024, crease_deg=44.0)

    for o in bpy.data.objects: o.select_set(False)
    ob_m.select_set(True); ob_r.select_set(True)
    bpy.context.view_layer.objects.active = ob_m
    bpy.ops.object.join()
    ob_m.name = "SM_UGR2_PhantomSL_V3"
    ob_m.data.update()

    bin_path = WORK_DIR / "SM_UGR2_PhantomSL_V3.bin"
    meta = export_ue_bin(ob_m, bin_path, ["M_PhantomSL_V3_Billet", "M_PhantomSL_V3_Rubber"])
    (WORK_DIR / "phantom_v3_manifest.json").write_text(json.dumps({
        "bin": str(bin_path), "meta": meta, "tex_billet": tex_m, "tex_rubber": tex_r,
    }, indent=2), encoding="utf-8")
    print(f"PHANTOM_V3_CAD_BUILT: verts={meta['vertices']} tris={meta['triangles']} ({time.time()-t0:.1f}s)", flush=True)

    render_standalone_turntable(ob_m, tex_m, tex_r)


if __name__ == "__main__":
    main()
