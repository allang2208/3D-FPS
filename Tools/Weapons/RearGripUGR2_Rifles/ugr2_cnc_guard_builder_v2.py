r"""UGR-2 Production 5-Axis CNC / Forged-Steel `倒 L` Trigger Guard Builder + 2K Cycles PBR Baker (All 18 Rifles).
Supports:
  - Variable guard drop height (`guard_z_bot`: -3.43 cm standard, -2.35 cm for M16A2 magwell alignment).
  - Three precision architectures:
      * `upgrade_bar_only` : Keeps untouched 4K Mil-Spec receiver ears (M4A1 Factory, HK416 x3), upgrades bar + hollow pins.
      * `ar_billet`        : 5-axis CNC chamfered rear & front ears with recessed side pockets + milled fuller bar + hollow pins.
      * `akm_swept`        : Swept forged front strut + beveled receiver flange + 4 Soviet domed rivets + recessed pockets + bar.
  - 17 tailored 2K Cycles GPU PBR palettes (BC + DirectX Normal + ORM) matched to every factory & legendary rifle finish!
"""
import math
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TEX_OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Textures_Rifles")
TEX_OUT_DIR.mkdir(parents=True, exist_ok=True)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def quat_to_mat3(q):
    x, y, z, w = q
    xx, yy, zz = x*x, y*y, z*z
    xy, xz, yz = x*y, x*z, y*z
    wx, wy, wz = w*x, w*y, w*z
    return np.array([
        [1-2*(yy+zz),   2*(xy-wz),   2*(xz+wy)],
        [  2*(xy+wz), 1-2*(xx+zz),   2*(yz-wx)],
        [  2*(xz-wy),   2*(yz+wx), 1-2*(xx+yy)],
    ], dtype=np.float64)


def apply_mount_pts(pts_ue: np.ndarray, mount: dict) -> np.ndarray:
    R = quat_to_mat3(mount["q"])
    S = np.array(mount["s"], dtype=np.float64)
    T = np.array(mount["t"], dtype=np.float64)
    return (pts_ue * S) @ R.T + T


def sample_pocketed_ear_2d(
    hw: float, y_back: float, y_front: float,
    cham_back: float = 0.055, cham_front: float = 0.14,
    pocket_depth: float = 0.0, front_is_inner: bool = True,
) -> np.ndarray:
    span = max(0.28, y_front - y_back)
    cb = min(cham_back, hw * 0.32, span * 0.18)
    cf = min(cham_front, hw * 0.44, span * 0.28)
    pd = pocket_depth if span >= 0.62 else 0.0
    p_y0 = y_back + max(cb + 0.12, min(0.20, span * 0.24))
    p_y1 = p_y0 + 0.065
    p_y3 = y_front - max(cf + 0.10, min(0.24, span * 0.28))
    p_y2 = p_y3 - 0.065
    if p_y2 <= p_y1 + 0.04:
        pd = 0.0
        mid = 0.5 * (y_back + cb + y_front - cf)
        p_y0, p_y1, p_y2, p_y3 = mid - 0.04, mid - 0.015, mid + 0.015, mid + 0.04
    hw_p = hw - pd

    n_arch = 12
    pts = []
    if front_is_inner:
        pts.append((+hw - cb, y_back))
        pts.append((+hw,      y_back + cb))
        pts.append((+hw,      p_y0))
        pts.append((+hw_p,    p_y1))
        pts.append((+hw_p,    p_y2))
        pts.append((+hw,      p_y3))
        for s in range(n_arch + 1):
            u = s / float(n_arch)
            if u < 0.25:
                t = u / 0.25
                pts.append((hw - cf * t, y_front - cf * (1.0 - t)))
            elif u <= 0.75:
                t = (u - 0.25) / 0.50
                x_s = (hw - cf) * (1.0 - 2.0 * t)
                y_s = y_front + 0.032 * math.sin(math.pi * t)
                pts.append((x_s, y_s))
            else:
                t = (u - 0.75) / 0.25
                pts.append((-(hw - cf) - cf * t, y_front - cf * t))
        pts.append((-hw,      p_y3))
        pts.append((-hw_p,    p_y2))
        pts.append((-hw_p,    p_y1))
        pts.append((-hw,      p_y0))
        pts.append((-hw,      y_back + cb))
        pts.append((-hw + cb, y_back))
    else:
        pts.append((+hw - cb, y_front))
        pts.append((-hw + cb, y_front))
        pts.append((-hw,      y_front - cb))
        pts.append((-hw,      p_y3))
        pts.append((-hw_p,    p_y2))
        pts.append((-hw_p,    p_y1))
        pts.append((-hw,      p_y0))
        for s in range(n_arch + 1):
            u = s / float(n_arch)
            if u < 0.25:
                t = u / 0.25
                pts.append((-hw + cf * t, y_back + cf * (1.0 - t)))
            elif u <= 0.75:
                t = (u - 0.25) / 0.50
                x_s = -(hw - cf) * (1.0 - 2.0 * t)
                y_s = y_back - 0.032 * math.sin(math.pi * t)
                pts.append((x_s, y_s))
            else:
                t = (u - 0.75) / 0.25
                pts.append(((hw - cf) + cf * t, y_back + cf * t))
        pts.append((+hw,      p_y0))
        pts.append((+hw_p,    p_y1))
        pts.append((+hw_p,    p_y2))
        pts.append((+hw,      p_y3))
        pts.append((+hw,      y_front - cb))
        pts = list(reversed(pts))
    return np.array(pts, dtype=np.float64)


def add_loft_to_bm(bm: bmesh.types.BMesh, rings_ue: list, mat_tag: int = 0, cap_ends: bool = True):
    bm_rings = [
        [bm.verts.new(Vector((float(px) * 0.01, -float(py) * 0.01, float(pz) * 0.01))) for (px, py, pz) in ring]
        for ring in rings_ue
    ]
    n_seg = len(bm_rings[0])
    for r0, r1 in zip(bm_rings[:-1], bm_rings[1:]):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.smooth = True
            f.material_index = mat_tag
    if cap_ends:
        fb = bm.faces.new(tuple(reversed(bm_rings[0])))
        fb.smooth = False; fb.material_index = mat_tag
        ft = bm.faces.new(tuple(bm_rings[-1]))
        ft.smooth = False; ft.material_index = mat_tag


def add_hollow_roll_pin(bm: bmesh.types.BMesh, yc: float, zc: float, half_len: float, mount: dict,
                        r_boss=0.195, r_pin=0.145, r_bore=0.072, n_seg=24):
    for side in (-1.0, +1.0):
        prof = [
            (side * (half_len - 0.045), r_boss),
            (side * (half_len + 0.014), r_boss * 0.86),
            (side * (half_len + 0.018), r_pin),
            (side * (half_len - 0.012), r_pin * 0.84),
            (side * (half_len - 0.018), r_bore),
            (side * (half_len - 0.145), r_bore * 0.90),
            (side * (half_len - 0.145), 0.008),
        ]
        if side < 0:
            prof = list(reversed(prof))
        rings = []
        for px, rr in prof:
            ring = [(px, yc + rr * math.cos(2.0 * math.pi * k / n_seg), zc + rr * math.sin(2.0 * math.pi * k / n_seg))
                    for k in range(n_seg)]
            rings.append([tuple(p) for p in apply_mount_pts(np.array(ring), mount)])
        add_loft_to_bm(bm, rings, mat_tag=1, cap_ends=True)


def add_domed_steel_rivet(bm: bmesh.types.BMesh, xc: float, yc: float, z_base: float, mount: dict,
                          r_riv=0.175, h_riv=0.095, n_seg=20):
    prof = [
        (z_base + 0.08,         r_riv * 1.04),
        (z_base - 0.01,         r_riv),
        (z_base - h_riv * 0.45, r_riv * 0.92),
        (z_base - h_riv * 0.82, r_riv * 0.62),
        (z_base - h_riv,        r_riv * 0.25),
    ]
    rings = []
    for pz, rr in prof:
        ring = [(xc + rr * math.cos(2.0 * math.pi * k / n_seg), yc + rr * math.sin(2.0 * math.pi * k / n_seg), pz)
                for k in range(n_seg)]
        rings.append([tuple(p) for p in apply_mount_pts(np.array(ring), mount)])
    add_loft_to_bm(bm, rings, mat_tag=1, cap_ends=True)


def add_sculpted_guard_bar(bm: bmesh.types.BMesh, mount: dict, y0: float, y1: float,
                           hw_bar=0.58, z_bot=-3.43, z_top=-3.09):
    cham = 0.072
    n_y = 32
    rings = []
    for i in range(n_y):
        u = i / float(n_y - 1)
        y = y0 + (y1 - y0) * u
        end_w = 1.0 + 0.05 * ((1.0 - smoothstep(0.0, 0.14, u)) + smoothstep(0.86, 1.0, u))
        hw = hw_bar * end_w
        g_w = smoothstep(0.16, 0.23, u) * (1.0 - smoothstep(0.77, 0.84, u))
        hw_g = hw - 0.055 * g_w
        zc_t = z_top - 0.025 * math.sin(math.pi * u)
        zm   = 0.5 * (z_bot + zc_t)
        gh   = 0.055
        xz = np.array([
            (+hw - cham, z_bot),
            (+hw,        z_bot + cham),
            (+hw,        zm - gh - 0.025),
            (+hw_g,      zm - gh),
            (+hw_g,      zm + gh),
            (+hw,        zm + gh + 0.025),
            (+hw,        zc_t - cham),
            (+hw - cham, zc_t),
            (+hw * 0.35, zc_t + 0.024),
            (-hw * 0.35, zc_t + 0.024),
            (-hw + cham, zc_t),
            (-hw,        zc_t - cham),
            (-hw,        zm + gh + 0.025),
            (-hw_g,      zm + gh),
            (-hw_g,      zm - gh),
            (-hw,        zm - gh - 0.025),
            (-hw,        z_bot + cham),
            (-hw + cham, z_bot),
        ], dtype=np.float64)
        rings.append([tuple(p) for p in apply_mount_pts(np.column_stack([xz[:, 0], np.full(len(xz), y), xz[:, 1]]), mount)])
    add_loft_to_bm(bm, rings, mat_tag=0, cap_ends=True)


# 17 Tailored PBR Palettes tuned directly against UE 5.8 live D3D12 receivers!
# Each entry: (body_base, body_dark, body_wear, body_r(base,var,wear), body_m(base,wear),
#              hw_base, hw_dark, hw_wear, hw_r(base,var,wear), hw_m(base,wear), grain_scale, grain_amp, wear_strength)
PALETTES = {
    "m4_milspec": (
        (0.072,0.075,0.080,1),(0.025,0.027,0.030,1),(0.320,0.328,0.340,1),(0.46,0.12,0.26),(0.78,0.94),
        (0.036,0.038,0.042,1),(0.016,0.017,0.020,1),(0.220,0.225,0.235,1),(0.40,0.10,0.24),(0.88,0.95),
        520.0, 0.14, 0.62,
    ),
    "m4_frost": (
        (0.320,0.380,0.455,1),(0.155,0.195,0.250,1),(0.680,0.755,0.835,1),(0.30,0.06,0.18),(0.74,0.92),
        (0.085,0.105,0.130,1),(0.030,0.040,0.055,1),(0.360,0.420,0.485,1),(0.32,0.07,0.20),(0.90,0.96),
        620.0, 0.09, 0.45,
    ),
    "energy_billet": (
        (0.760,0.785,0.805,1),(0.480,0.505,0.530,1),(0.880,0.900,0.920,1),(0.36,0.06,0.24),(0.26,0.55),
        (0.085,0.095,0.110,1),(0.025,0.028,0.034,1),(0.240,0.255,0.275,1),(0.34,0.08,0.22),(0.88,0.95),
        680.0, 0.08, 0.35,
    ),
    "hk416_milspec": (
        (0.044,0.047,0.052,1),(0.016,0.018,0.021,1),(0.185,0.192,0.202,1),(0.48,0.10,0.30),(0.76,0.90),
        (0.024,0.026,0.030,1),(0.010,0.011,0.014,1),(0.155,0.162,0.172,1),(0.42,0.08,0.26),(0.88,0.95),
        560.0, 0.12, 0.38,
    ),
    "hk416_silenthunter": (
        (0.020,0.022,0.025,1),(0.008,0.009,0.011,1),(0.095,0.102,0.112,1),(0.46,0.08,0.28),(0.70,0.88),
        (0.016,0.018,0.021,1),(0.007,0.008,0.010,1),(0.105,0.112,0.124,1),(0.40,0.06,0.24),(0.86,0.94),
        640.0, 0.09, 0.28,
    ),
    "hk416_hydraulic": (
        (0.046,0.048,0.052,1),(0.016,0.018,0.020,1),(0.240,0.248,0.258,1),(0.38,0.10,0.22),(0.86,0.96),
        (0.180,0.135,0.080,1),(0.065,0.045,0.025,1),(0.460,0.360,0.220,1),(0.30,0.06,0.18),(0.92,0.98),
        580.0, 0.12, 0.56,
    ),
    "m16_milspec": (
        (0.066,0.069,0.074,1),(0.022,0.024,0.028,1),(0.295,0.302,0.315,1),(0.46,0.12,0.26),(0.76,0.92),
        (0.034,0.036,0.040,1),(0.014,0.015,0.018,1),(0.210,0.215,0.225,1),(0.40,0.10,0.24),(0.88,0.95),
        500.0, 0.14, 0.60,
    ),
    "m16_dawn": (
        (0.058,0.064,0.076,1),(0.020,0.023,0.030,1),(0.210,0.225,0.250,1),(0.38,0.08,0.22),(0.82,0.94),
        (0.600,0.470,0.220,1),(0.280,0.205,0.085,1),(0.860,0.720,0.380,1),(0.26,0.05,0.16),(0.94,0.98),
        660.0, 0.08, 0.40,
    ),
    "m16_astral": (
        (0.038,0.046,0.068,1),(0.014,0.018,0.028,1),(0.165,0.190,0.240,1),(0.36,0.07,0.20),(0.84,0.95),
        (0.600,0.470,0.215,1),(0.280,0.205,0.085,1),(0.860,0.720,0.380,1),(0.24,0.05,0.15),(0.95,0.98),
        660.0, 0.08, 0.36,
    ),
    "qbz_factory": (
        (0.048,0.050,0.054,1),(0.018,0.019,0.022,1),(0.205,0.212,0.222,1),(0.48,0.10,0.28),(0.55,0.82),
        (0.028,0.030,0.034,1),(0.012,0.013,0.015,1),(0.185,0.192,0.202,1),(0.38,0.08,0.22),(0.88,0.95),
        560.0, 0.13, 0.48,
    ),
    "qbz_obsidian": (
        (0.022,0.024,0.028,1),(0.009,0.010,0.012,1),(0.135,0.142,0.155,1),(0.38,0.08,0.22),(0.76,0.92),
        (0.018,0.019,0.022,1),(0.008,0.009,0.011,1),(0.150,0.158,0.170,1),(0.34,0.06,0.20),(0.90,0.96),
        640.0, 0.09, 0.40,
    ),
    "qbz_argent": (
        (0.340,0.360,0.390,1),(0.150,0.165,0.185,1),(0.640,0.660,0.700,1),(0.34,0.08,0.20),(0.84,0.95),
        (0.065,0.072,0.082,1),(0.024,0.028,0.034,1),(0.230,0.242,0.260,1),(0.34,0.07,0.20),(0.90,0.96),
        660.0, 0.09, 0.38,
    ),
    "akm_forged": (
        (0.042,0.044,0.048,1),(0.015,0.016,0.019,1),(0.280,0.285,0.295,1),(0.44,0.14,0.24),(0.86,0.96),
        (0.024,0.025,0.028,1),(0.010,0.011,0.013,1),(0.200,0.205,0.215,1),(0.38,0.10,0.22),(0.90,0.96),
        420.0, 0.18, 0.72,
    ),
    "akm_firelance": (
        (0.032,0.031,0.034,1),(0.012,0.011,0.013,1),(0.195,0.188,0.182,1),(0.42,0.11,0.24),(0.84,0.95),
        (0.095,0.058,0.038,1),(0.032,0.018,0.012,1),(0.280,0.195,0.135,1),(0.34,0.08,0.20),(0.90,0.96),
        520.0, 0.14, 0.54,
    ),
    "a762_forged": (
        (0.038,0.040,0.043,1),(0.014,0.015,0.017,1),(0.235,0.248,0.268,1),(0.48,0.12,0.26),(0.86,0.96),
        (0.022,0.024,0.027,1),(0.010,0.011,0.013,1),(0.185,0.195,0.210,1),(0.40,0.10,0.24),(0.90,0.96),
        460.0, 0.16, 0.64,
    ),
    "a762_emrail": (
        (0.042,0.045,0.050,1),(0.016,0.018,0.021,1),(0.185,0.205,0.230,1),(0.44,0.10,0.24),(0.78,0.94),
        (0.420,0.220,0.120,1),(0.180,0.085,0.045,1),(0.680,0.400,0.230,1),(0.28,0.06,0.18),(0.94,0.98),
        580.0, 0.11, 0.46,
    ),
    "a762_amethyst": (
        (0.760,0.750,0.820,1),(0.480,0.460,0.560,1),(0.900,0.890,0.950,1),(0.32,0.06,0.20),(0.24,0.52),
        (0.640,0.500,0.220,1),(0.300,0.220,0.090,1),(0.880,0.740,0.380,1),(0.24,0.05,0.15),(0.95,0.98),
        660.0, 0.08, 0.34,
    ),
    # --- Phase 2 Non-Rifle Long Guns (5 tailored 2K Cycles PBR guard finishes!) ---
    "m249_parksteel": (
        (0.044,0.047,0.050,1),(0.016,0.018,0.020,1),(0.220,0.232,0.245,1),(0.48,0.12,0.26),(0.78,0.94),
        (0.024,0.026,0.029,1),(0.010,0.011,0.013,1),(0.175,0.185,0.198,1),(0.40,0.09,0.22),(0.88,0.96),
        480.0, 0.14, 0.54,
    ),
    "pkm_sovietsteel": (
        (0.040,0.042,0.046,1),(0.014,0.015,0.018,1),(0.265,0.272,0.285,1),(0.44,0.14,0.24),(0.86,0.96),
        (0.024,0.025,0.028,1),(0.010,0.011,0.013,1),(0.195,0.202,0.215,1),(0.38,0.10,0.22),(0.90,0.96),
        420.0, 0.18, 0.70,
    ),
    "lmg201_billet": (
        (0.048,0.052,0.058,1),(0.018,0.020,0.024,1),(0.215,0.228,0.248,1),(0.42,0.10,0.24),(0.76,0.92),
        (0.026,0.028,0.032,1),(0.011,0.012,0.014,1),(0.180,0.190,0.205,1),(0.36,0.08,0.20),(0.90,0.96),
        560.0, 0.11, 0.46,
    ),
    "saiga12k_forged": (
        (0.036,0.038,0.042,1),(0.013,0.014,0.016,1),(0.230,0.238,0.252,1),(0.46,0.13,0.25),(0.84,0.95),
        (0.022,0.023,0.026,1),(0.009,0.010,0.012,1),(0.180,0.188,0.200,1),(0.38,0.09,0.22),(0.90,0.96),
        460.0, 0.16, 0.62,
    ),
    "m24_esr24m_graphite": (
        (0.056,0.060,0.066,1),(0.021,0.023,0.027,1),(0.225,0.238,0.258,1),(0.38,0.08,0.22),(0.74,0.92),
        (0.025,0.027,0.030,1),(0.010,0.011,0.013,1),(0.175,0.185,0.200,1),(0.34,0.07,0.18),(0.90,0.96),
        620.0, 0.09, 0.40,
    ),
}


def build_refined_ugr2_guard_and_bake(spec: dict, recv_bvh: BVHTree, sample_tapered_d_2d_fn, L_HW_REAR, L_HW_FRONT, L_Y_REAR):
    mount    = spec["mount"]
    style    = spec["guard_style"]
    arch     = spec.get("guard_arch", "ar_billet")  # "upgrade_bar_only", "ar_billet", "akm_swept"
    mat_name = spec["mat_name"]
    z_top    = spec.get("guard_z_top", 0.38)
    z_bot    = spec.get("guard_z_bot", -3.43)
    z_bar_t  = z_bot + 0.34
    z_pin    = z_bot + 0.19
    h_guard  = abs(z_bot)
    yf       = spec["guard_y_front"]

    bm = bmesh.new()

    if arch == "upgrade_bar_only":
        by0 = spec.get("bar_y0", 1.48)
        by1 = spec.get("bar_y1", 6.04)
        p_hw = spec.get("pin_hw", 0.952)
        add_sculpted_guard_bar(bm, mount, y0=by0, y1=by1, hw_bar=spec.get("bar_hw", 0.58), z_bot=z_bot, z_top=z_bar_t)
        add_hollow_roll_pin(bm, yc=spec.get("pin_r_y", by0 + 0.08), zc=z_pin, half_len=p_hw, mount=mount)
        add_hollow_roll_pin(bm, yc=spec.get("pin_f_y", by1 - 0.08), zc=z_pin, half_len=p_hw, mount=mount)
    elif arch == "m24_cadex_stepped":
        # ESR-24M Cadex Monolithic Swept CNC Winter `倒 L` Guard (ZERO step/kink at Z=-3.43!):
        # 1) Single continuous C² swept rear ear from winter floor (Z=-6.38) through UGR-2 locking wall (Z in [-3.43, +z_top])
        z_ear_bot  = -3.43
        z_drop_bot = spec.get("guard_z_bot", -6.38)
        h_ear      = abs(z_ear_bot)
        h_drop     = z_ear_bot - z_drop_bot
        n_low = 32; n_hi = 44
        z_low = [float(z_drop_bot + h_drop * (i / float(n_low))) for i in range(n_low)]
        z_hi  = [float(z_ear_bot + h_ear * (0.5 - 0.5 * math.cos(math.pi * i / (n_hi - 1)))) for i in range(n_hi)]
        z_all = z_low + z_hi + [+0.12, +z_top]
        rings_r = []
        for z in z_all:
            if z >= z_ear_bot:
                u = max(0.0, min(1.0, (z - z_ear_bot) / h_ear))
                arch_s = math.sin(math.pi * u)
                y_back = 0.00
                # Smoothly meet drop-strut at u=0 with y_in=1.12, swell nicely into upper receiver at u=1
                y_in   = 0.80 + 0.32 * ((1.0 - arch_s) ** 1.8) + 0.82 * smoothstep(0.45, 1.0, u)
                if z > 0.0:
                    y_in = 1.94 + 0.12 * min(1.0, z / max(0.05, z_top))
                hw = 0.95 + 0.05 * smoothstep(-0.24, +0.05, z)
                cf = 0.10 + 0.07 * arch_s
                pz = smoothstep(z_ear_bot + 0.55, z_ear_bot + 0.95, z) * (1.0 - smoothstep(-0.55, -0.35, z))
                xy = sample_pocketed_ear_2d(hw=hw, y_back=y_back, y_front=y_in, cham_back=0.055, cham_front=cf,
                                            pocket_depth=0.062 * pz, front_is_inner=True)
            else:
                # C² tangent-continuous sweep down-forward from (y_back=0.00, y_in=1.12, hw=0.95) at z=-3.43
                # to sturdy Cadex winter elbow (y_back=1.22, y_in=2.12, hw=0.72) at z=z_drop_bot
                t = max(0.0, min(1.0, (z_ear_bot - z) / max(h_drop, 1e-4)))  # 0 at ear bottom -> 1 at floor
                st = t * t * t * (t * (t * 6.0 - 15.0) + 10.0)               # C² smootherstep!
                y_back = 1.22 * st
                thick  = 1.12 * (1.0 - st) + 0.90 * st
                y_in   = y_back + thick + 0.10 * math.sin(math.pi * t)
                hw     = 0.95 * (1.0 - st) + 0.70 * st
                cb     = 0.055 + 0.045 * st
                cf     = 0.10 + 0.02 * st
                xy = sample_pocketed_ear_2d(hw=hw, y_back=y_back, y_front=y_in, cham_back=cb, cham_front=cf,
                                            pocket_depth=0.0, front_is_inner=True)
            rings_r.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy, np.full(len(xy), z)]), mount)])
        add_loft_to_bm(bm, rings_r, mat_tag=0, cap_ends=True)

        # 2) Sculpted CNC fuller horizontal winter guard bar (Z in [z_drop_bot, z_drop_bot+0.38])
        add_sculpted_guard_bar(bm, mount, y0=1.75, y1=yf - 0.42, hw_bar=0.64, z_bot=z_drop_bot, z_top=z_drop_bot + 0.38)
        add_hollow_roll_pin(bm, yc=1.68, zc=z_drop_bot + 0.20, half_len=0.71, mount=mount)

        # 3) Front DBM Magwell CNC Billet Ear rising deeply & flush into ESR-24M DBM underside
        z_front_top = spec.get("guard_front_z_top", -1.55)
        h_fr = z_front_top - z_drop_bot
        n_fz = 36
        rings_f = []
        for i in range(n_fz):
            u = i / float(n_fz - 1)
            zc = z_drop_bot + h_fr * u
            arch_s = math.sin(math.pi * u)
            y_fmax = yf + 0.18 * smoothstep(0.0, 0.35, u) + 0.16 * smoothstep(0.60, 1.0, u)
            y_back = y_fmax - (0.76 + 0.40 * ((1.0 - arch_s) ** 2.0) + 0.28 * smoothstep(0.65, 1.0, u))
            hw_f = 0.72 + 0.22 * smoothstep(0.30, 1.0, u)
            xy = sample_pocketed_ear_2d(hw=hw_f, y_back=y_back, y_front=y_fmax, cham_back=0.09, cham_front=0.10,
                                        pocket_depth=0.0, front_is_inner=False)
            rings_f.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy, np.full(len(xy), zc)]), mount)])
        add_loft_to_bm(bm, rings_f, mat_tag=0, cap_ends=True)
        add_hollow_roll_pin(bm, yc=yf - 0.38, zc=z_drop_bot + 0.20, half_len=0.73, mount=mount)
    else:
        # 1) 48-STATION C² SMOOTH REAR EAR WITH PARAMETRIC 3D CNC SIDE-CHEEK LIGHTENING POCKET!
        n_rz = 48
        z_list_r = [float(z_bot + h_guard * (0.5 - 0.5 * math.cos(math.pi * i / (n_rz - 1)))) for i in range(n_rz)]
        z_list_r.extend([+0.12, +z_top])
        rings_r = []
        pkt_max = 0.072 if arch == "akm_swept" else 0.068
        p_z0 = z_bot + max(0.45, h_guard * 0.18)
        p_z1 = -max(0.36, h_guard * 0.14)
        for z in z_list_r:
            u = max(0.0, min(1.0, (z - z_bot) / h_guard))
            arch_s = math.sin(math.pi * u)
            y_in = 0.68 + 0.94 * ((1.0 - arch_s) ** 2.15) + 0.26 * smoothstep(0.52, 1.0, u)
            if z < z_bot + 0.13:
                t_bot = (z - z_bot) / 0.13
                y_in -= 0.07 * (1.0 - math.sqrt(max(0.0, 1.0 - (1.0 - t_bot) ** 2)))
            if z > 0.0:
                y_in = 1.88 + 0.12 * min(1.0, z / max(0.05, z_top))
            hw = 0.95 + 0.04 * smoothstep(-0.24, +0.04, z)
            cf = 0.095 + 0.08 * arch_s
            pz = smoothstep(p_z0 - 0.12, p_z0 + 0.06, z) * (1.0 - smoothstep(p_z1 - 0.08, p_z1 + 0.08, z))
            xy = sample_pocketed_ear_2d(hw=hw, y_back=0.00, y_front=y_in, cham_back=0.055, cham_front=cf,
                                        pocket_depth=pkt_max * pz, front_is_inner=True)
            rings_r.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy, np.full(len(xy), z)]), mount)])
        add_loft_to_bm(bm, rings_r, mat_tag=0, cap_ends=True)
        add_hollow_roll_pin(bm, yc=0.82, zc=z_pin, half_len=0.954, mount=mount)

        # 2) SCULPTED BILLET HORIZONTAL GUARD BAR
        y_bar_end = (yf - 0.56) if arch == "akm_swept" else (yf - 0.44)
        add_sculpted_guard_bar(bm, mount, y0=0.82, y1=y_bar_end, hw_bar=0.58, z_bot=z_bot, z_top=z_bar_t)

        # 3) SCULPTED FRONT STRUT / EAR
        n_fz = 44
        z_list_f = [float(z_bot + h_guard * (0.5 - 0.5 * math.cos(math.pi * i / (n_fz - 1)))) for i in range(n_fz)]
        z_list_f.extend([+0.12, +z_top])
        rings_f = []
        if arch == "akm_swept":
            # Swept forged-steel front strut flowing smoothly into mag-release housing (`yf` parameterized cleanly!)
            for z in z_list_f:
                u = max(0.0, min(1.0, (z - z_bot) / h_guard))
                arch_s = math.sin(math.pi * u)
                sweep = smoothstep(z_bot, z_bot + 1.12, z)
                y_fmax = (yf - 0.53) + 0.72 * (sweep ** 0.72) + 0.08 * smoothstep(-0.45, +0.10, z)
                y_back = y_fmax - (0.64 + 0.44 * ((1.0 - arch_s) ** 2.0) + 0.36 * smoothstep(0.55, 1.0, u))
                if z < z_bot + 0.13:
                    t_bot = (z - z_bot) / 0.13
                    y_back += 0.06 * (1.0 - math.sqrt(max(0.0, 1.0 - (1.0 - t_bot) ** 2)))
                if z > 0.0:
                    y_back = (yf - 1.27) - 0.08 * min(1.0, z / max(0.05, z_top))
                hw = 0.88 + 0.08 * smoothstep(-0.35, +0.02, z)
                cf = 0.095 + 0.075 * arch_s
                pz = smoothstep(z_bot + 0.95, z_bot + 1.15, z) * (1.0 - smoothstep(-0.55, -0.38, z))
                xy = sample_pocketed_ear_2d(hw=hw, y_back=y_back, y_front=y_fmax, cham_back=0.11, cham_front=cf,
                                            pocket_depth=0.055 * pz, front_is_inner=False)
                rings_f.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy, np.full(len(xy), z)]), mount)])
            add_loft_to_bm(bm, rings_f, mat_tag=0, cap_ends=True)
            add_hollow_roll_pin(bm, yc=yf - 0.87, zc=z_pin, half_len=0.884, mount=mount)

            if spec.get("add_flange_rivets", True):
                flange_rings = []
                for z, hw_fl, y0_fl, y1_fl in [
                    (-0.24, 0.96, +0.04, yf + 0.11),
                    (-0.18, 1.05, +0.00, yf + 0.19),
                    (-0.02, 1.05, +0.00, yf + 0.19),
                    (+0.18, 0.98, +0.02, yf + 0.15),
                ]:
                    c = 0.08
                    poly = np.array([
                        (+hw_fl - c, y0_fl), (+hw_fl, y0_fl + c), (+hw_fl, y1_fl - c), (+hw_fl - c, y1_fl),
                        (-hw_fl + c, y1_fl), (-hw_fl, y1_fl - c), (-hw_fl, y0_fl + c), (-hw_fl + c, y0_fl),
                    ], dtype=np.float64)
                    flange_rings.append([tuple(p) for p in apply_mount_pts(np.column_stack([poly, np.full(len(poly), z)]), mount)])
                add_loft_to_bm(bm, flange_rings, mat_tag=0, cap_ends=True)
                for sx in (-0.70, +0.70):
                    add_domed_steel_rivet(bm, xc=sx, yc=0.46,      z_base=-0.24, mount=mount)
                    add_domed_steel_rivet(bm, xc=sx, yc=yf - 0.43, z_base=-0.24, mount=mount)
        else:
            # AR / Tactical Billet Front Ear
            for z in z_list_f:
                u = max(0.0, min(1.0, (z - z_bot) / h_guard))
                arch_s = math.sin(math.pi * u)
                toe = 1.0 - smoothstep(z_bot, z_bot + 0.40, z)
                y_fmax = yf + 0.16 - 0.18 * (toe ** 1.4) + 0.04 * smoothstep(-1.0, +0.2, z)
                y_back = yf - (0.54 + 0.64 * ((1.0 - arch_s) ** 2.05) + 0.26 * smoothstep(0.52, 1.0, u))
                if z < z_bot + 0.13:
                    t_bot = (z - z_bot) / 0.13
                    y_back += 0.06 * (1.0 - math.sqrt(max(0.0, 1.0 - (1.0 - t_bot) ** 2)))
                if z > 0.0:
                    y_back = yf - 1.44 - 0.08 * min(1.0, z / max(0.05, z_top))
                hw = 0.92 + 0.06 * smoothstep(-0.35, +0.05, z)
                cf = 0.095 + 0.075 * arch_s
                pz = smoothstep(p_z0 - 0.10, p_z0 + 0.06, z) * (1.0 - smoothstep(p_z1 - 0.08, p_z1 + 0.08, z))
                xy = sample_pocketed_ear_2d(hw=hw, y_back=y_back, y_front=y_fmax, cham_back=0.06, cham_front=cf,
                                            pocket_depth=0.062 * pz, front_is_inner=False)
                rings_f.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy, np.full(len(xy), z)]), mount)])
            add_loft_to_bm(bm, rings_f, mat_tag=0, cap_ends=True)
            add_hollow_roll_pin(bm, yc=yf - 0.54, zc=z_pin, half_len=0.924, mount=mount)

        # Optional forged Soviet mounting tang block bridging above Z=0 to high receiver undersides (e.g. PKM!)
        tang_h = spec.get("tang_block_height", 0.0)
        if tang_h > 0.05:
            xy_td = sample_tapered_d_2d_fn(
                48, hw_rear=L_HW_REAR + 0.06, hw_front=L_HW_FRONT + 0.06,
                y_rear=L_Y_REAR - 0.04, y_front=+0.12, r_front=0.10, r_rear=L_HW_REAR + 0.05,
            )
            rings_tb = []
            for zt, sc in ((0.00, 0.96), (0.06, 1.00), (tang_h - 0.06, 1.03), (tang_h + 0.14, 1.00)):
                rings_tb.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy_td[:,0]*sc, xy_td[:,1], np.full(len(xy_td), zt)]), mount)])
            add_loft_to_bm(bm, rings_tb, mat_tag=0, cap_ends=True)
            # Riveted front bridge bar continuing from tang block forward to front guard strut along receiver underside
            rings_fb = []
            for zt, hw_b in ((0.00, 0.96), (0.08, 1.04), (tang_h - 0.04, 1.06), (tang_h + 0.14, 1.00)):
                c = 0.08; y0_b = -0.10; y1_b = yf + 0.20
                poly = np.array([
                    (+hw_b-c, y0_b), (+hw_b, y0_b+c), (+hw_b, y1_b-c), (+hw_b-c, y1_b),
                    (-hw_b+c, y1_b), (-hw_b, y1_b-c), (-hw_b, y0_b+c), (-hw_b+c, y0_b),
                ], dtype=np.float64)
                rings_fb.append([tuple(p) for p in apply_mount_pts(np.column_stack([poly, np.full(len(poly), zt)]), mount)])
            add_loft_to_bm(bm, rings_fb, mat_tag=0, cap_ends=True)

        # 4) Inset Internal Ceiling Light-Blocker Seal (strictly inside Semicircular Tapered-D footprint!)
        if spec.get("seal_ceiling") and recv_bvh is not None:
            R = quat_to_mat3(mount["q"])
            up_vec = Vector(tuple((R @ np.array([0.0, 0.0, 1.0])).tolist())).normalized()
            n_pts = 48
            xy_c = sample_tapered_d_2d_fn(
                n_pts, hw_rear=L_HW_REAR * 0.90, hw_front=L_HW_FRONT * 0.90,
                y_rear=L_Y_REAR * 0.94, y_front=+0.04, r_front=0.09, r_rear=L_HW_REAR * 0.89,
            )
            hits = np.full(n_pts, np.nan)
            for k in range(n_pts):
                for s in (0.95, 0.70, 0.45):
                    pw = apply_mount_pts(np.array([[xy_c[k, 0] * s, xy_c[k, 1], -0.05]]), mount)[0]
                    loc, _, _, dist = recv_bvh.ray_cast(Vector(tuple(pw.tolist())), up_vec, 1.60)
                    if loc is not None and (float(dist) - 0.05) >= 0.0:
                        hits[k] = float(dist) - 0.05
                        break
            valid = np.where(~np.isnan(hits))[0]
            if len(valid) == 0:
                hits = np.full(n_pts, 0.35)
            elif len(valid) < n_pts:
                ei = np.concatenate([valid - n_pts, valid, valid + n_pts])
                ev = np.concatenate([hits[valid], hits[valid], hits[valid]])
                hits = np.interp(np.arange(n_pts), ei, ev)
            for _ in range(2):
                hits = 0.25 * np.roll(hits, 1) + 0.50 * hits + 0.25 * np.roll(hits, -1)
            final_z = np.clip(hits + 0.16, 0.16, 1.10)
            rings_s = []
            for si in range(5):
                u = si / 4.0
                xs = 1.0 - 0.06 * u
                rings_s.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy_c[:, 0] * xs, xy_c[:, 1], final_z * u]), mount)])
            add_loft_to_bm(bm, rings_s, mat_tag=0, cap_ends=True)

    # Crease-split sharp normals BEFORE triangulation & UV unwrap
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    rad_lim = math.radians(33.0)
    sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) >= rad_lim]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")

    me = bpy.data.meshes.new(f"_ugr2_guard_{spec['key']}")
    bm.to_mesh(me); bm.free()
    me.uv_layers.new(name="UVMap")
    me.materials.append(bpy.data.materials.new(f"_bake_{style}_body"))
    me.materials.append(bpy.data.materials.new(f"_bake_{style}_hw"))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    ob = bpy.data.objects.new(f"_ugr2_guard_{spec['key']}", me)
    bpy.context.collection.objects.link(ob)

    bpy.context.view_layer.objects.active = ob
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.008, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    tex_key = spec.get("tex_key", style)
    tex_info = bake_guard_pbr_2k_cycles(ob, style, tex_key, mat_name, force_rebake=spec.get("force_rebake", True))

    me.materials.clear()
    me.materials.append(bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    me.update()
    return ob, tex_info


def _build_cycles_pbr_material(name: str, style: str, is_hw: bool, mode: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    pal = PALETTES[style]
    if not is_hw:
        base_col, dark_col, wear_col = pal[0], pal[1], pal[2]
        r_base, r_var, r_wear = pal[3]
        m_base, m_wear = pal[4]
    else:
        base_col, dark_col, wear_col = pal[5], pal[6], pal[7]
        r_base, r_var, r_wear = pal[8]
        m_base, m_wear = pal[9]
    grain_scale, grain_amp, wear_strength = pal[10], pal[11], pal[12]

    tc = nt.nodes.new("ShaderNodeTexCoord")

    mp_brush = nt.nodes.new("ShaderNodeMapping")
    mp_brush.inputs["Scale"].default_value = (grain_scale, grain_scale * 0.14, grain_scale)
    nt.links.new(tc.outputs["Object"], mp_brush.inputs["Vector"])
    n_brush = nt.nodes.new("ShaderNodeTexNoise")
    n_brush.inputs["Scale"].default_value = 1.0
    n_brush.inputs["Detail"].default_value = 8.0
    n_brush.inputs["Roughness"].default_value = 0.65
    nt.links.new(mp_brush.outputs["Vector"], n_brush.inputs["Vector"])

    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 135.0
    n_macro.inputs["Detail"].default_value = 6.0
    n_macro.inputs["Roughness"].default_value = 0.60
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16; ao.only_local = True
    ao.inputs["Distance"].default_value = 0.012
    ao_pow = nt.nodes.new("ShaderNodeMath"); ao_pow.operation = "POWER"; ao_pow.inputs[1].default_value = 1.65
    nt.links.new(ao.outputs["AO"], ao_pow.inputs[0])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    bev  = nt.nodes.new("ShaderNodeBevel"); bev.samples = 8; bev.inputs["Radius"].default_value = 0.0014
    v_sub = nt.nodes.new("ShaderNodeVectorMath"); v_sub.operation = "DISTANCE"
    nt.links.new(geom.outputs["Normal"], v_sub.inputs[0])
    nt.links.new(bev.outputs["Normal"],  v_sub.inputs[1])
    n_scr = nt.nodes.new("ShaderNodeTexNoise")
    n_scr.inputs["Scale"].default_value = 260.0; n_scr.inputs["Detail"].default_value = 8.0; n_scr.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n_scr.inputs["Vector"])
    w_mul = nt.nodes.new("ShaderNodeMath"); w_mul.operation = "MULTIPLY"
    nt.links.new(v_sub.outputs["Value"], w_mul.inputs[0])
    nt.links.new(n_scr.outputs["Fac"],   w_mul.inputs[1])
    w_ramp = nt.nodes.new("ShaderNodeMapRange")
    w_ramp.inputs["From Min"].default_value = 0.055; w_ramp.inputs["From Max"].default_value = 0.24
    w_ramp.inputs["To Min"].default_value = 0.0; w_ramp.inputs["To Max"].default_value = wear_strength
    nt.links.new(w_mul.outputs["Value"], w_ramp.inputs["Value"])
    w_final = nt.nodes.new("ShaderNodeMath"); w_final.operation = "MULTIPLY"
    nt.links.new(w_ramp.outputs["Result"], w_final.inputs[0])
    nt.links.new(ao_pow.outputs["Value"],  w_final.inputs[1])

    if mode == "BC":
        m_var = nt.nodes.new("ShaderNodeMix"); m_var.data_type = "RGBA"
        m_var.inputs["A"].default_value = dark_col; m_var.inputs["B"].default_value = base_col
        mr_m = nt.nodes.new("ShaderNodeMapRange"); mr_m.inputs["From Min"].default_value = 0.25; mr_m.inputs["From Max"].default_value = 0.78
        mr_m.inputs["To Min"].default_value = 0.35; mr_m.inputs["To Max"].default_value = 1.0
        nt.links.new(n_macro.outputs["Fac"], mr_m.inputs["Value"])
        nt.links.new(mr_m.outputs["Result"], m_var.inputs["Factor"])

        m_ao = nt.nodes.new("ShaderNodeMix"); m_ao.data_type = "RGBA"
        m_ao.inputs["A"].default_value = dark_col
        ao_col_fac = nt.nodes.new("ShaderNodeMapRange"); ao_col_fac.inputs["From Min"].default_value = 0.15; ao_col_fac.inputs["From Max"].default_value = 0.95
        nt.links.new(ao_pow.outputs["Value"], ao_col_fac.inputs["Value"])
        nt.links.new(ao_col_fac.outputs["Result"], m_ao.inputs["Factor"])
        nt.links.new(m_var.outputs["Result"], m_ao.inputs["B"])

        m_wear = nt.nodes.new("ShaderNodeMix"); m_wear.data_type = "RGBA"
        m_wear.inputs["B"].default_value = wear_col
        nt.links.new(w_final.outputs["Value"], m_wear.inputs["Factor"])
        nt.links.new(m_ao.outputs["Result"],   m_wear.inputs["A"])

        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(m_wear.outputs["Result"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    elif mode == "ORM":
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["From Min"].default_value = 0.20; r_map.inputs["From Max"].default_value = 0.80
        r_map.inputs["To Min"].default_value = max(0.15, r_base - r_var * 0.5)
        r_map.inputs["To Max"].default_value = min(0.88, r_base + r_var * 0.5)
        nt.links.new(n_macro.outputs["Fac"], r_map.inputs["Value"])

        r_mix = nt.nodes.new("ShaderNodeMix"); r_mix.data_type = "FLOAT"
        r_mix.inputs["B"].default_value = r_wear
        nt.links.new(w_final.outputs["Value"], r_mix.inputs["Factor"])
        nt.links.new(r_map.outputs["Result"],  r_mix.inputs["A"])

        m_mix = nt.nodes.new("ShaderNodeMix"); m_mix.data_type = "FLOAT"
        m_mix.inputs["A"].default_value = m_base; m_mix.inputs["B"].default_value = m_wear
        nt.links.new(w_final.outputs["Value"], m_mix.inputs["Factor"])

        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(ao_pow.outputs["Value"],  comb.inputs["Red"])
        nt.links.new(r_mix.outputs["Result"],  comb.inputs["Green"])
        nt.links.new(m_mix.outputs["Result"],  comb.inputs["Blue"])
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(comb.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    else:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bev_n = nt.nodes.new("ShaderNodeBevel"); bev_n.samples = 8; bev_n.inputs["Radius"].default_value = 0.00055
        g_mix = nt.nodes.new("ShaderNodeMix"); g_mix.data_type = "FLOAT"; g_mix.inputs["Factor"].default_value = 0.45
        nt.links.new(n_brush.outputs["Fac"], g_mix.inputs["A"])
        nt.links.new(n_macro.outputs["Fac"], g_mix.inputs["B"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = grain_amp
        bump.inputs["Distance"].default_value = 0.00045
        nt.links.new(g_mix.outputs["Result"], bump.inputs["Height"])
        nt.links.new(bev_n.outputs["Normal"], bump.inputs["Normal"])
        nt.links.new(bump.outputs["Normal"],  bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"],    out.inputs["Surface"])

    return mat


def bake_guard_pbr_2k_cycles(ob, style: str, tex_key: str, mat_name: str, res: int = 2048, force_rebake: bool = True) -> dict:
    prefix = f"T_UGR2_{tex_key}"
    paths = {
        "bc":  TEX_OUT_DIR / f"{prefix}_BC.png",
        "orm": TEX_OUT_DIR / f"{prefix}_ORM.png",
        "n":   TEX_OUT_DIR / f"{prefix}_N.png",
    }
    if (not force_rebake) and all(p.exists() for p in paths.values()):
        print(f"  REUSE 2K PBR {prefix}", flush=True)
        return {"style": style, "tex_key": tex_key, "mat_name": mat_name, "bc": str(paths["bc"]), "orm": str(paths["orm"]), "n": str(paths["n"])}

    old_scene = bpy.context.scene
    sc = bpy.data.scenes.new(f"_bake_sc_{tex_key}")
    bpy.context.window.scene = sc
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices: d.use = (d.type == dev_type)
                    sc.cycles.device = "GPU"
                    break
            except Exception:
                pass
    except Exception:
        pass
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 16
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0

    ob_b = ob.copy(); ob_b.data = ob.data.copy()
    sc.collection.objects.link(ob_b)
    bpy.context.view_layer.objects.active = ob_b
    for o in sc.objects: o.select_set(False)
    ob_b.select_set(True)

    for mode, key, btype, cs in (
        ("BC",  "bc",  "EMIT",   "sRGB"),
        ("ORM", "orm", "EMIT",   "Non-Color"),
        ("N",   "n",   "NORMAL", "Non-Color"),
    ):
        img = bpy.data.images.new(f"_{prefix}_{mode}", width=res, height=res, alpha=False)
        img.colorspace_settings.name = cs
        m0 = _build_cycles_pbr_material(f"_m_{tex_key}_{mode}_body", style, False, mode)
        m1 = _build_cycles_pbr_material(f"_m_{tex_key}_{mode}_hw",   style, True,  mode)
        for mm in (m0, m1):
            ti = mm.node_tree.nodes.new("ShaderNodeTexImage")
            ti.image = img
            mm.node_tree.nodes.active = ti
        ob_b.data.materials[0] = m0
        ob_b.data.materials[1] = m1
        if btype == "NORMAL":
            sc.render.bake.normal_space = "TANGENT"
            sc.render.bake.normal_r = "POS_X"
            sc.render.bake.normal_g = "NEG_Y"
            sc.render.bake.normal_b = "POS_Z"
            bpy.ops.object.bake(type="NORMAL")
        else:
            bpy.ops.object.bake(type="EMIT")
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        sc.render.image_settings.color_depth = "8"
        img.filepath_raw = str(paths[key])
        img.save()
        bpy.data.images.remove(img)
        bpy.data.materials.remove(m0); bpy.data.materials.remove(m1)

    dev_used = sc.cycles.device
    bpy.context.window.scene = old_scene
    bpy.data.objects.remove(ob_b, do_unlink=True)
    bpy.data.scenes.remove(sc)
    print(f"  BAKED 2K PBR ({dev_used}) {prefix} -> {TEX_OUT_DIR.name}", flush=True)
    return {
        "style": style, "tex_key": tex_key, "mat_name": mat_name,
        "bc": str(paths["bc"]), "orm": str(paths["orm"]), "n": str(paths["n"]),
    }
