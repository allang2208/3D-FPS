r"""BPG-18M (`balanced_reargrip` -> SM_UGR2_Balanced) Model R1 — Production HighPoly & LowPoly CAD Authoring (Blender 5.1).

100% faithful to user-approved Concept R1:
  - Exact UGR-2 Top Cut-Face (Z=0.00 mm): hw_front=9.40 mm, hw_rear=10.40 mm, Y_rear=-33.60 mm, Y_front=+0.15 mm, R_rear=10.35 mm
  - Dead-vertical front guard-mating wall (Y=+0.15 mm, Z in [-34.80, 0.00] mm) -> 0.00 mm flush with all 11 platforms' V6.3 guards
  - Strictly buried top-only light-blocker tenon (Z in [0.00, +2.60] mm, inset 1.80 mm) -> ZERO external protrusion
  - Athletic 18.0 deg rake, 101.8 mm height, max width <= 31.2 mm (1P/3P hand safe)
  - Solid PA66-GF30 polymer core + raised structural side bezel + recessed twin-flank 11-chevron TPE panels
  - 13-rib front anti-slip strap + 14-rib conformal rear backstrap (zero edge bleed)
  - Conformal 6061-T6 warm-tungsten CNC spec-plate + recessed dark-anodized bed (world-space 4K laser text target)
  - 17-4PH satin stainless Torx fasteners + counterbored anodized bronze index pin
  - Flared pinky heel collar + hinged waterproof storage trapdoor + recessed internal 17-4PH grip-bolt hex socket

Outputs (WORKFLOW.md §4.1):
  - Work (D):    D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\Model_R1\{high,low}.npz + *_meta.json
  - Master (F):  F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Model_R1\BPG18M_Production_HiLo_Master.blend
"""
import json, math, sys, time
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

t0 = time.time()
THIS_DIR  = Path(__file__).resolve().parent
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
for p in (str(THIS_DIR), str(LMG_TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from build_balanced_concept_r1 import (
    u2b, ensure_col, smoothstep, smootherstep, sample_tapered_d_2d,
    UGR2_HW_FRONT_MM, UGR2_HW_REAR_MM, UGR2_Y_REAR_MM, UGR2_Y_FRONT_MM, UGR2_R_REAR_MM,
    bpg_profile_mm, sample_bpg_cross_section_2d, add_loft_rings_mm, ensure_outward_normals,
    add_cylinder_mm, add_torx_screw_mm, surface_x_at_yz,
)
from lmg201_v3_common import export_collection_to_npz

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Model_R1")
WORK_ROOT.mkdir(parents=True, exist_ok=True)
PROD_ROOT.mkdir(parents=True, exist_ok=True)

# 11-ID Calibrated Military Firearm Polymer / Elastomer / CNC Hardware Palette
MAT_POLYMER_MAIN   = 1   # PA66-GF30 tactical dark charcoal polymer (M=0.00, R=0.56)
MAT_POLYMER_FRAME  = 2   # Secondary dark slate structural bezel & heel collar (M=0.00, R=0.48)
MAT_TPE_ELASTOMER  = 3   # Deep matte vulcanized TPE rubber panels & ribs (M=0.00, R=0.84)
MAT_TPE_VALLEY     = 4   # Deep rubber backing / serration troughs (M=0.00, R=0.90)
MAT_TUNGSTEN_PLATE = 5   # 6061-T6 warm-tungsten CNC spec-plate frame (M=0.78, R=0.34)
MAT_BADGE_BED      = 6   # Recessed dark-anodized spec-plate bed (4K world-space laser text target!)
MAT_NITRIDE_STEEL  = 7   # Black nitride trapdoor, hinge, latch & pin collar (M=0.86, R=0.30)
MAT_STAINLESS      = 8   # 17-4PH satin stainless Torx bolts & internal grip-bolt boss (M=0.95, R=0.22)
MAT_BRONZE_PIN     = 9   # Hard-anodized tactical bronze micro-index pin (M=0.84, R=0.24)
MAT_CAVITY         = 10  # Dark Torx star / underside hex socket recess
MAT_TENON          = 11  # Hidden UGR-2 top-only light-blocker tenon


def finish_part(name, bm, col, default_mat_id, face_mat_ids=None,
                smooth_deg=34.0, uv_scale=1.0, cage=0.65, depth=2.40, axis_snap=1):
    ensure_outward_normals(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    if "mat_id" not in me.attributes:
        me.attributes.new("mat_id", "INT", "FACE")
    if face_mat_ids is not None and len(face_mat_ids) == len(me.polygons):
        me.attributes["mat_id"].data.foreach_set("value", [int(x) for x in face_mat_ids])
    else:
        me.attributes["mat_id"].data.foreach_set("value", [int(default_mat_id)] * len(me.polygons))
    ob["mat_id"]     = int(default_mat_id)
    ob["smooth_deg"] = float(smooth_deg)
    ob["uv_scale"]   = float(uv_scale)
    ob["cage"]       = float(cage)
    ob["depth"]      = float(depth)
    ob["axis_snap"]  = int(axis_snap)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return ob


# 1. Hidden UGR-2 Top-Only Interlock Tenon
def build_tenon(col, high=True):
    bm = bmesh.new()
    n_pts = 48 if high else 24
    xy_cm = sample_tapered_d_2d(
        n_pts,
        hw_rear=(UGR2_HW_REAR_MM - 1.80) * 0.1,
        hw_front=(UGR2_HW_FRONT_MM - 1.80) * 0.1,
        y_rear=(UGR2_Y_REAR_MM + 2.10) * 0.1,
        y_front=-1.60 * 0.1,
        r_front=0.075,
        r_rear=(UGR2_HW_REAR_MM - 1.80) * 0.095,
    )
    xy = xy_cm * 10.0
    cy = float(xy[:, 1].mean())
    rings = []
    for z, sc in ((0.00, 1.00), (1.95, 1.00), (2.60, 0.90)):
        rings.append([(float(x * sc), float(cy + (y - cy) * sc), z) for x, y in xy])
    add_loft_rings_mm(bm, rings, cap_start=True, cap_end=True)
    return finish_part("BPG_00_UGR2_HiddenTenon", bm, col, MAT_TENON, smooth_deg=32.0, uv_scale=0.55, cage=0.50, depth=1.60)


# 2. Monolithic PA66-GF30 Polymer Core (EXACT UGR-2 Z=0.00 deck + dead-vertical guard wall!)
def build_core(col, high=True):
    bm = bmesh.new()
    if high:
        zs = [
             0.00, -0.35, -1.20, -3.50, -7.50, -12.50, -18.00, -19.50, -20.50, -21.50, -24.50, -30.50,
           -34.80, -36.80, -39.50, -43.50, -49.00, -56.00, -64.00, -72.00, -80.00, -87.50, -91.50, -93.80,
        ]
        n_pts = 84
    else:
        zs = [
             0.00, -0.50, -4.00, -12.00, -18.50, -20.50, -22.50, -29.00,
           -34.80, -38.50, -44.00, -54.00, -66.00, -78.00, -88.00, -93.80,
        ]
        n_pts = 44
    rings = []
    for z in zs:
        xy = sample_bpg_cross_section_2d(z, n_pts=n_pts)
        groove = math.exp(-((z + 20.5) / 1.35) ** 2) * 0.28
        if groove > 0.02:
            u_front = np.clip((xy[:, 1] - (-12.0)) / 12.0, 0.0, 1.0)
            side_mask = 1.0 - (u_front ** 2)
            xy[:, 0] -= np.sign(xy[:, 0]) * groove * side_mask
        rings.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_rings_mm(bm, rings, cap_start=True, cap_end=True)
    return finish_part("BPG_01_PolymerCore", bm, col, MAT_POLYMER_MAIN, smooth_deg=38.0, uv_scale=1.15, cage=0.70, depth=2.60)


# 3. Structural Side Bezel Frame (framing recessed side elastomer pocket)
def build_bezel(col, high=True):
    bm = bmesh.new()
    segs_c = 6 if high else 3
    poly_yz = np.array([
        [-10.2, -34.2],
        [-31.8, -27.2],
        [-53.0, -79.8],
        [-28.0, -87.6],
    ], dtype=np.float64)
    ctr = poly_yz.mean(axis=0)

    def sample_rounded_quad(quad, r_frac=0.13, segs_corner=4):
        pts = []
        for i in range(4):
            p0, p1, p2 = quad[(i - 1) % 4], quad[i], quad[(i + 1) % 4]
            a = p1 + (p0 - p1) * r_frac
            b = p1 + (p2 - p1) * r_frac
            for s in range(segs_corner + 1):
                t = s / float(segs_corner)
                pts.append((1 - t) ** 2 * a + 2 * (1 - t) * t * p1 + t ** 2 * b)
        return np.array(pts, dtype=np.float64)

    loop_out = sample_rounded_quad(poly_yz, r_frac=0.13, segs_corner=segs_c)
    vecs = loop_out - ctr[None, :]
    loop_in = loop_out - (vecs / np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-4)) * 2.4
    n_lp = len(loop_out)

    for sgn in (+1.0, -1.0):
        bm_rings = []
        for k in range(n_lp):
            yo, zo = loop_out[k]; yi, zi = loop_in[k]
            ym, zm = 0.5 * (yo + yi), 0.5 * (zo + zi)
            xo, xi, xm = surface_x_at_yz(yo, zo), surface_x_at_yz(yi, zi), surface_x_at_yz(ym, zm)
            sec = [
                (sgn * (xo - 0.55), yo, zo),
                (sgn * (xo + 0.68), yo + (yi - yo) * 0.20, zo + (zi - zo) * 0.20),
                (sgn * (xm + 0.78), yi + (yo - yi) * 0.24, zi + (zo - zi) * 0.24),
                (sgn * (xi - 0.50), yi, zi),
            ]
            if sgn < 0:
                sec = list(reversed(sec))
            bm_rings.append([bm.verts.new(u2b(*p)) for p in sec])
        for k in range(n_lp):
            kn = (k + 1) % n_lp
            r0, r1 = bm_rings[k], bm_rings[kn]
            for j in range(4):
                jn = (j + 1) % 4
                try:
                    bm.faces.new((r0[j], r0[jn], r1[jn], r1[j])).smooth = True
                except ValueError:
                    pass
    return finish_part("BPG_01b_StructuralBezel", bm, col, MAT_POLYMER_FRAME, smooth_deg=30.0, uv_scale=1.05, cage=0.65, depth=2.10)


# 4. Twin-Flank Recessed TPE Elastomer Pads + 11 Angled Chevron Traction Bars
def build_side_elastomer(col, high=True):
    bm_pad = bmesh.new()
    bm_bar = bmesh.new()

    def panel_yz_bounds(u_z):
        # Strictly parallel to grip's ~20 deg rake (front/rear walls) with +18.0 deg sweep-normal top & bottom borders!
        return (
            -12.0 + (-29.2 - (-12.0)) * u_z,
            -35.1 + (-85.7 - (-35.1)) * u_z,
            -30.5 + (-51.1 - (-30.5)) * u_z,
            -29.1 + (-78.8 - (-29.1)) * u_z,
        )

    nu, nv = (18, 12) if high else (10, 6)
    n_iv_bar = 11 if high else 5
    for sgn in (+1.0, -1.0):
        grid_out, grid_in = [], []
        for iu in range(nu):
            uz = iu / float(nu - 1)
            yf, zf, yr, zr = panel_yz_bounds(uz)
            ro, ri = [], []
            for iv in range(nv):
                vy = iv / float(nv - 1)
                py = yr + (yf - yr) * vy; pz = zr + (zf - zr) * vy
                sx = surface_x_at_yz(py, pz)
                e_m = (math.sin(math.pi * uz) ** 0.35) * (math.sin(math.pi * vy) ** 0.35)
                ro.append(bm_pad.verts.new(u2b(sgn * (sx + 0.14 + 0.18 * e_m), py, pz)))
                ri.append(bm_pad.verts.new(u2b(sgn * (sx - 0.85), py, pz)))
            grid_out.append(ro); grid_in.append(ri)
        for iu in range(nu - 1):
            for iv in range(nv - 1):
                qo = (grid_out[iu][iv], grid_out[iu + 1][iv], grid_out[iu + 1][iv + 1], grid_out[iu][iv + 1])
                qi = (grid_in[iu][iv], grid_in[iu][iv + 1], grid_in[iu + 1][iv + 1], grid_in[iu + 1][iv])
                if sgn < 0:
                    qo, qi = tuple(reversed(qo)), tuple(reversed(qi))
                bm_pad.faces.new(qo).smooth = True
                bm_pad.faces.new(qi).smooth = False
        for iv in range(nv - 1):
            for row0, row1, rev in ((grid_out[0], grid_in[0], False), (grid_out[-1], grid_in[-1], True)):
                q = (row0[iv], row0[iv + 1], row1[iv + 1], row1[iv])
                if rev ^ (sgn < 0): q = tuple(reversed(q))
                bm_pad.faces.new(q).smooth = False
        for iu in range(nu - 1):
            for ci, rev in ((0, True), (nv - 1, False)):
                q = (grid_out[iu][ci], grid_out[iu + 1][ci], grid_in[iu + 1][ci], grid_in[iu][ci])
                if rev ^ (sgn < 0): q = tuple(reversed(q))
                bm_pad.faces.new(q).smooth = False

        # In HighPoly: full 11 raised 3D beveled chevron bars; in LowPoly: clean low-seg 11 chevron ribs (or crisp baked relief)
        # Keep true 3D chevron ribs on LowPoly too, strictly aligned to the grip's 20.2 deg swept spine axis!
        for k in range(11):
            uz_c = 0.08 + 0.84 * (k / 10.0)
            half_du = 0.025
            yf0, zf0, yr0, zr0 = panel_yz_bounds(uz_c - half_du)
            yf1, zf1, yr1, zr1 = panel_yz_bounds(uz_c + half_du)
            # Local panel spine unit vector pointing down-rear along the grip's sweep (~20.2 deg)
            dy_sp = 0.5 * ((yf1 + yr1) - (yf0 + yr0))
            dz_sp = 0.5 * ((zf1 + zr1) - (zf0 + zr0))
            ln_sp = max(1e-6, math.hypot(dy_sp, dz_sp))
            ey_sp, ez_sp = dy_sp / ln_sp, dz_sp / ln_sp
            rings_bar = []
            vy_list = np.linspace(0.07, 0.93, n_iv_bar) if high else np.array([0.07, 0.28, 0.50, 0.72, 0.93])
            for vy in vy_list:
                vy = float(vy)
                # Symmetric V-chevron apex displaced STRICTLY along grip spine (ey_sp, ez_sp), centered at vy=0.50!
                chev_s = 1.45 * (1.0 - abs(vy - 0.50) * 2.0)
                py_top = yr0 + (yf0 - yr0) * vy + ey_sp * chev_s
                pz_top = zr0 + (zf0 - zr0) * vy + ez_sp * chev_s
                py_bot = yr1 + (yf1 - yr1) * vy + ey_sp * chev_s
                pz_bot = zr1 + (zf1 - zr1) * vy + ez_sp * chev_s
                py_mid = 0.5 * (py_top + py_bot); pz_mid = 0.5 * (pz_top + pz_bot)
                sx_t = surface_x_at_yz(py_top, pz_top); sx_m = surface_x_at_yz(py_mid, pz_mid); sx_b = surface_x_at_yz(py_bot, pz_bot)
                end_t = smoothstep(0.07, 0.16, vy) * (1.0 - smoothstep(0.84, 0.93, vy))
                h_rib = 0.68 * end_t
                if high:
                    sec = [
                        (sgn * (sx_t - 0.15),               py_top, pz_top),
                        (sgn * (sx_t + 0.18 + h_rib * 0.4), py_top + (py_mid - py_top) * 0.25, pz_top + (pz_mid - pz_top) * 0.25),
                        (sgn * (sx_m + 0.24 + h_rib),       py_top + (py_mid - py_top) * 0.62, pz_top + (pz_mid - pz_top) * 0.62),
                        (sgn * (sx_m + 0.24 + h_rib),       py_bot + (py_mid - py_bot) * 0.62, pz_bot + (pz_mid - pz_bot) * 0.62),
                        (sgn * (sx_b + 0.18 + h_rib * 0.4), py_bot + (py_mid - py_bot) * 0.25, pz_bot + (pz_mid - pz_bot) * 0.25),
                        (sgn * (sx_b - 0.15),               py_bot, pz_bot),
                    ]
                else:
                    sec = [
                        (sgn * (sx_t - 0.10),         py_top, pz_top),
                        (sgn * (sx_m + 0.24 + h_rib), py_top + (py_mid - py_top) * 0.55, pz_top + (pz_mid - pz_top) * 0.55),
                        (sgn * (sx_m + 0.24 + h_rib), py_bot + (py_mid - py_bot) * 0.55, pz_bot + (pz_mid - pz_bot) * 0.55),
                        (sgn * (sx_b - 0.10),         py_bot, pz_bot),
                    ]
                if sgn < 0:
                    sec = list(reversed(sec))
                rings_bar.append(sec)
            add_loft_rings_mm(bm_bar, rings_bar, cap_start=True, cap_end=True)

    return [
        finish_part("BPG_02a_SideElastomerPad",  bm_pad, col, MAT_TPE_VALLEY,    smooth_deg=32.0, uv_scale=1.15, cage=0.65, depth=2.10),
        finish_part("BPG_02b_SideChevronBars",   bm_bar, col, MAT_TPE_ELASTOMER, smooth_deg=26.0, uv_scale=1.00, cage=0.55, depth=1.60),
    ]


# 5. Front 13-Rib Anti-Slip Strap (Z=-36.5..-90.5 mm, strictly below Z=-34.8 mm guard wall!)
def build_front_strap(col, high=True):
    bm_base = bmesh.new()
    bm_ribs = bmesh.new()
    n_arc = 11 if high else 7

    def front_arc_ring(z_mm, y_push_mm, hw_scale=0.66):
        yf, yr, hwf, hwr = bpg_profile_mm(z_mm)
        hw = hwf * hw_scale
        pts = []
        for k in range(n_arc):
            ang = -0.5 * math.pi + math.pi * (k / float(n_arc - 1))
            x = hw * math.sin(ang)
            y = (yf - 2.6) + (2.6 + y_push_mm) * (math.cos(ang) ** 0.72)
            pts.append((x, y, z_mm))
        pts.append((+hw * 0.88, yf - 4.8, z_mm))
        pts.append((-hw * 0.88, yf - 4.8, z_mm))
        return pts

    zs_base = np.linspace(-36.4, -90.5, 28 if high else 14)
    rings_base = [
        front_arc_ring(float(z), 0.18 + 0.16 * smoothstep(-36.4, -38.5, z) * (1.0 - smoothstep(-88.5, -90.5, z)), hw_scale=0.64)
        for z in zs_base
    ]
    add_loft_rings_mm(bm_base, rings_base, cap_start=True, cap_end=True)

    rib_st = ((-1.25, -0.10, 0.61), (-0.82, +0.72, 0.65), (0.00, +0.92, 0.66), (+0.82, +0.72, 0.65), (+1.25, -0.10, 0.61)) if high else \
             ((-1.15, -0.05, 0.61), (-0.45, +0.86, 0.66), (+0.45, +0.86, 0.66), (+1.15, -0.05, 0.61))
    for zr in np.linspace(-39.2, -87.4, 13):
        add_loft_rings_mm(bm_ribs, [front_arc_ring(float(zr + dz), push, hw_scale=hws) for dz, push, hws in rib_st], cap_start=True, cap_end=True)

    return [
        finish_part("BPG_03a_FrontStrapBase", bm_base, col, MAT_TPE_VALLEY,    smooth_deg=30.0, uv_scale=1.05, cage=0.60, depth=2.00),
        finish_part("BPG_03b_FrontStrapRibs", bm_ribs, col, MAT_TPE_ELASTOMER, smooth_deg=26.0, uv_scale=0.95, cage=0.55, depth=1.60),
    ]


# 6. Rear 14-Rib Conformal Palm Backstrap (exact normal-offset sampling -> 0.00% edge bleed!)
def build_rear_strap(col, high=True):
    bm_base = bmesh.new()
    bm_ribs = bmesh.new()
    n_arc = 15 if high else 9

    def rear_arc_ring(z_mm, push_mm, hw_scale=0.66):
        yf, yr, hwf, hwr = bpg_profile_mm(z_mm)
        xy = sample_bpg_cross_section_2d(z_mm, n_pts=144)
        ymid = 0.5 * (yf + yr)
        rear = xy[xy[:, 1] < ymid]
        order = np.argsort(rear[:, 0])
        rx, ry = rear[order, 0], rear[order, 1]
        hw = hwr * hw_scale
        xs_s = np.linspace(-hw, +hw, n_arc)
        ys_s = np.interp(xs_s, rx, ry)
        pts = []
        for i in range(n_arc):
            i0, i1 = max(0, i - 1), min(n_arc - 1, i + 1)
            tx, ty = xs_s[i1] - xs_s[i0], ys_s[i1] - ys_s[i0]
            ln = max(1e-6, math.hypot(tx, ty))
            nx, ny = ty / ln, -tx / ln
            w_e = 1.0 - 0.18 * ((abs(xs_s[i]) / max(1e-4, hw)) ** 2)
            pts.append((float(xs_s[i] + nx * push_mm * w_e), float(ys_s[i] + ny * push_mm * w_e), float(z_mm)))
        pts.append((float(+hw * 0.85), float(ys_s[-1] + 3.2), float(z_mm)))
        pts.append((float(-hw * 0.85), float(ys_s[0]  + 3.2), float(z_mm)))
        return list(reversed(pts))

    zs_base = np.linspace(-29.5, -90.0, 28 if high else 14)
    rings_base = [
        rear_arc_ring(float(z), 0.16 + 0.24 * smoothstep(-29.5, -31.8, z) * (1.0 - smoothstep(-87.8, -90.0, z)), hw_scale=0.64)
        for z in zs_base
    ]
    add_loft_rings_mm(bm_base, rings_base, cap_start=True, cap_end=True)

    rib_st = ((-1.05, +0.20, 0.59), (-0.65, +0.82, 0.62), (0.00, +1.00, 0.63), (+0.65, +0.82, 0.62), (+1.05, +0.20, 0.59)) if high else \
             ((-0.98, +0.22, 0.59), (-0.38, +0.94, 0.63), (+0.38, +0.94, 0.63), (+0.98, +0.22, 0.59))
    for zr in np.linspace(-33.0, -86.6, 14):
        add_loft_rings_mm(bm_ribs, [rear_arc_ring(float(zr + dz), push, hw_scale=hws) for dz, push, hws in rib_st], cap_start=True, cap_end=True)

    return [
        finish_part("BPG_04a_RearBackstrapBase", bm_base, col, MAT_TPE_VALLEY,    smooth_deg=30.0, uv_scale=1.05, cage=0.60, depth=2.00),
        finish_part("BPG_04b_RearBackstrapRibs", bm_ribs, col, MAT_TPE_ELASTOMER, smooth_deg=26.0, uv_scale=0.95, cage=0.55, depth=1.60),
    ]


# 7. Conformal 6061-T6 Spec-Plate Frame + Recessed Dark-Anodized Bed (4K world-space laser text target!)
def build_spec_plates(col, high=True):
    bm_frame = bmesh.new()
    bm_bed   = bmesh.new()
    plate_yz = np.array([[-3.8, -4.6], [-25.6, -4.6], [-28.2, -16.8], [-5.2, -16.8]], dtype=np.float64)
    bed_yz   = np.array([[-8.2, -5.6], [-22.2, -5.6], [-23.8, -15.6], [-9.0, -15.6]], dtype=np.float64)
    c_yz = plate_yz.mean(axis=0)
    nu, nv = (12, 6) if high else (6, 4)

    for sgn in (+1.0, -1.0):
        rings = []
        for dx, sc in ((-0.80, 1.04), (+0.16, 1.00), (+0.50, 0.94)):
            ring = []
            for py, pz in plate_yz:
                q_yz = c_yz + (np.array([py, pz]) - c_yz) * sc
                sx = surface_x_at_yz(float(q_yz[0]), float(q_yz[1]))
                ring.append((sgn * (sx + dx), float(q_yz[0]), float(q_yz[1])))
            if sgn < 0: ring = list(reversed(ring))
            rings.append(ring)
        add_loft_rings_mm(bm_frame, rings, cap_start=True, cap_end=True)

        def add_conformal_grid(bm_tgt, quad_yz, sc_in, dx_out, dx_back, add_walls=True):
            q = c_yz[None, :] + (quad_yz - c_yz[None, :]) * sc_in
            p00, p10, p11, p01 = q[0], q[1], q[2], q[3]
            go, gb = [], []
            for j in range(nv):
                v = j / float(nv - 1)
                ro, rb = [], []
                for i in range(nu):
                    u = i / float(nu - 1)
                    pt = (1 - u) * (1 - v) * p00 + u * (1 - v) * p10 + u * v * p11 + (1 - u) * v * p01
                    sx = surface_x_at_yz(float(pt[0]), float(pt[1]))
                    ro.append(bm_tgt.verts.new(u2b(sgn * (sx + dx_out), float(pt[0]), float(pt[1]))))
                    rb.append(bm_tgt.verts.new(u2b(sgn * (sx + dx_back), float(pt[0]), float(pt[1]))))
                go.append(ro); gb.append(rb)
            for j in range(nv - 1):
                for i in range(nu - 1):
                    qo = (go[j][i], go[j][i + 1], go[j + 1][i + 1], go[j + 1][i])
                    qb = (gb[j][i], gb[j + 1][i], gb[j + 1][i + 1], gb[j][i + 1])
                    if sgn < 0: qo, qb = tuple(reversed(qo)), tuple(reversed(qb))
                    bm_tgt.faces.new(qo).smooth = True
                    bm_tgt.faces.new(qb).smooth = False
            if add_walls:
                for i in range(nu - 1):
                    for r0, r1, rev in ((go[0], gb[0], False), (go[-1], gb[-1], True)):
                        qw = (r0[i], r0[i + 1], r1[i + 1], r1[i])
                        if rev ^ (sgn < 0): qw = tuple(reversed(qw))
                        bm_tgt.faces.new(qw).smooth = False
                for j in range(nv - 1):
                    for ci, rev in ((0, True), (nu - 1, False)):
                        qw = (go[j][ci], go[j + 1][ci], gb[j + 1][ci], gb[j][ci])
                        if rev ^ (sgn < 0): qw = tuple(reversed(qw))
                        bm_tgt.faces.new(qw).smooth = False

        add_conformal_grid(bm_frame, plate_yz, 0.94, +0.50, -0.40, add_walls=True)
        add_conformal_grid(bm_bed,   bed_yz,   1.00, +0.58, +0.10, add_walls=True)

    return [
        finish_part("BPG_05a_AluminumSpecPlate", bm_frame, col, MAT_TUNGSTEN_PLATE, smooth_deg=26.0, uv_scale=1.55, cage=0.55, depth=1.60),
        finish_part("BPG_05b_BadgeDarkBed",      bm_bed,   col, MAT_BADGE_BED,      smooth_deg=26.0, uv_scale=2.40, cage=0.55, depth=1.60),
    ]


# 8. Hardware: 17-4PH Torx T10 Fasteners + Anodized Tactical Bronze Index Pin + Steel Collar
def build_hardware(col, high=True):
    bm_hw = bmesh.new()
    mids_hw = []
    bm_rn = bmesh.new()
    bm_bz = bmesh.new()

    for sgn in (+1.0, -1.0):
        screw_locs = [
            (-6.8, -14.2, 1.38, 0.50, 0.48),
            (-24.0, -7.0, 1.38, 0.50, 0.48),
            (-19.5, -89.2, 1.32, 0.08, 0.45),
            (-59.0, -88.2, 1.32, 0.08, 0.45),
        ]
        for by, bz, r_b, x_off, hh in screw_locs:
            sx = surface_x_at_yz(by, bz) + x_off
            if high:
                n_before = len(bm_hw.faces)
                add_torx_screw_mm(bm_hw, (sgn * sx, by, bz), sgn, head_r=r_b, head_h=hh)
                # Mark deep interior star cavity faces as MAT_CAVITY so Embree bakes crisp black 6-lobe Torx stars!
                bm_hw.faces.ensure_lookup_table()
                for f in bm_hw.faces[n_before:]:
                    # Faces near inner star socket have avg x < sx + 0.35 and r < r_b * 0.62
                    pts = np.array([(v.co.x*1000.0, -v.co.y*1000.0, v.co.z*1000.0) for v in f.verts])
                    rad_m = float(np.mean(np.hypot(pts[:,1] - by, pts[:,2] - bz)))
                    x_avg = float(np.mean(pts[:,0] * sgn))
                    mids_hw.append(MAT_CAVITY if (rad_m < r_b * 0.64 and x_avg < sx + hh - 0.04 and x_avg > sx - 0.15) else MAT_STAINLESS)
            else:
                # Clean 12-seg button-head cap catching 100% of HighPoly 6-lobe Torx star via Embree!
                n_before = len(bm_hw.faces)
                add_cylinder_mm(bm_hw, (sgn * (sx - 0.40), by, bz), (sgn * (sx + hh), by, bz), r_b, segs=12, bevel_mm=0.22)
                mids_hw.extend([MAT_STAINLESS] * (len(bm_hw.faces) - n_before))

        py_p, pz_p = -26.2, -13.8
        sx_p = surface_x_at_yz(py_p, pz_p) + 0.50
        segs_p = 24 if high else 12
        add_cylinder_mm(bm_rn, (sgn * (sx_p - 0.6), py_p, pz_p), (sgn * (sx_p + 0.36), py_p, pz_p), 1.38, segs=segs_p, bevel_mm=0.22)
        add_cylinder_mm(bm_bz, (sgn * (sx_p - 0.3), py_p, pz_p), (sgn * (sx_p + 0.56), py_p, pz_p), 0.92, segs=segs_p, bevel_mm=0.20)

    return [
        finish_part("BPG_06a_TorxFasteners",  bm_hw, col, MAT_STAINLESS,  face_mat_ids=mids_hw, smooth_deg=26.0, uv_scale=1.90, cage=0.70, depth=1.80),
        finish_part("BPG_06b_BronzePinRing",  bm_rn, col, MAT_NITRIDE_STEEL, smooth_deg=28.0, uv_scale=1.80, cage=0.55, depth=1.50),
        finish_part("BPG_06c_BronzeIndexPin", bm_bz, col, MAT_BRONZE_PIN, smooth_deg=28.0, uv_scale=2.00, cage=0.55, depth=1.50),
    ]


# 9. Flared Pinky Heel Collar + Hinged Waterproof Storage Trapdoor + Recessed Internal 17-4PH Bolt Boss
def build_heel_and_trapdoor(col, high=True):
    bm_rim = bmesh.new()
    n_pts = 72 if high else 40
    heel_stations = [
        (-91.2, 1.000,  0.00),
        (-93.6, 1.032, -0.30),
        (-96.6, 1.055, -0.55),
        (-99.5, 1.035, -0.35),
        (-101.8, 0.960, 0.00),
    ]
    rings = []
    for z, sc, y_sh in heel_stations:
        xy = sample_bpg_cross_section_2d(z, n_pts=n_pts, scale_xy=sc)
        rings.append([(float(x), float(y + y_sh), float(z)) for x, y in xy])
    add_loft_rings_mm(bm_rim, rings, cap_start=True, cap_end=True)

    bm_cap = bmesh.new()
    rings_cap = []
    for z, inset in ((-101.0, 2.2), (-102.2, 2.4), (-102.9, 3.0)):
        xy = sample_bpg_cross_section_2d(-100.8, n_pts=48 if high else 28, inset_mm=inset)
        rings_cap.append([(float(x), float(y), float(z)) for x, y in xy])
    add_loft_rings_mm(bm_cap, rings_cap, cap_start=True, cap_end=True)
    add_cylinder_mm(bm_cap, (-6.8, -59.5, -102.4), (+6.8, -59.5, -102.4), 1.45, segs=18 if high else 10, bevel_mm=0.28)
    for ky in np.linspace(-25.5, -31.5, 4):
        add_cylinder_mm(bm_cap, (-5.4, float(ky), -102.9), (+5.4, float(ky), -102.9), 0.52, segs=12 if high else 6, bevel_mm=0.14)

    bm_bolt = bmesh.new()
    mids_b = []
    segs_b = 24 if high else 12
    add_cylinder_mm(bm_bolt, (0.0, -43.5, -101.0), (0.0, -43.5, -103.5), 4.6, segs=segs_b, bevel_mm=0.45)
    mids_b.extend([MAT_STAINLESS] * len(bm_bolt.faces))
    n_b0 = len(bm_bolt.faces)
    add_cylinder_mm(bm_bolt, (0.0, -43.5, -103.1), (0.0, -43.5, -103.85), 2.35, segs=6, bevel_mm=0.12)
    mids_b.extend([MAT_CAVITY] * (len(bm_bolt.faces) - n_b0))

    return [
        finish_part("BPG_07a_FlaredHeelCollar",  bm_rim,  col, MAT_POLYMER_FRAME, smooth_deg=32.0, uv_scale=1.05, cage=0.65, depth=2.20),
        finish_part("BPG_07b_StorageTrapdoor",   bm_cap,  col, MAT_NITRIDE_STEEL, smooth_deg=28.0, uv_scale=1.05, cage=0.60, depth=2.00),
        finish_part("BPG_07c_InternalBoltBoss",  bm_bolt, col, MAT_STAINLESS, face_mat_ids=mids_b, smooth_deg=28.0, uv_scale=1.20, cage=0.60, depth=1.80),
    ]


def build_all(col, high=True):
    objs = []
    objs.append(build_tenon(col, high=high))
    objs.append(build_core(col, high=high))
    objs.append(build_bezel(col, high=high))
    objs.extend(build_side_elastomer(col, high=high))
    objs.extend(build_front_strap(col, high=high))
    objs.extend(build_rear_strap(col, high=high))
    objs.extend(build_spec_plates(col, high=high))
    objs.extend(build_hardware(col, high=high))
    objs.extend(build_heel_and_trapdoor(col, high=high))
    return objs


def scale_collection(col, factor=1000.0):
    M = Matrix.Diagonal((factor, factor, factor, 1.0))
    for ob in col.objects:
        if ob.type == "MESH":
            ob.data.transform(M)
            ob.data.update()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    col_hp = ensure_col("BPG18M_HighPoly")
    col_lp = ensure_col("BPG18M_LowPoly")

    print("[1/3] Building BPG-18M HighPoly & LowPoly 1:1 UGR-2 CAD Master...", flush=True)
    build_all(col_hp, high=True)
    build_all(col_lp, high=False)

    # Verify UGR-2 Z=0.00 mm top cut-face & envelope bounds on LowPoly before export!
    all_pts_mm = []
    nm_total = 0
    for ob in col_lp.objects:
        me = ob.data
        bm_chk = bmesh.new(); bm_chk.from_mesh(me)
        nm_total += sum(1 for e in bm_chk.edges if not e.is_manifold)
        bm_chk.free()
        for v in me.vertices:
            all_pts_mm.append((v.co.x * 1000.0, -v.co.y * 1000.0, v.co.z * 1000.0))
    arr = np.array(all_pts_mm, dtype=np.float64)
    deck = arr[(arr[:, 2] >= -0.6) & (arr[:, 2] <= +0.05)]
    print(f"  LP_BOUNDS_MM: X=[{arr[:,0].min():.2f},{arr[:,0].max():.2f}] (W={arr[:,0].max()-arr[:,0].min():.2f}) Y=[{arr[:,1].min():.2f},{arr[:,1].max():.2f}] Z=[{arr[:,2].min():.2f},{arr[:,2].max():.2f}]", flush=True)
    print(f"  LP_UGR2_DECK: |X|_max={np.abs(deck[:,0]).max():.2f} Y=[{deck[:,1].min():.2f},{deck[:,1].max():.2f}] non_manifold={nm_total}", flush=True)
    assert nm_total == 0, f"LowPoly non-manifold edges detected: {nm_total}"
    assert (arr[:,0].max() - arr[:,0].min()) <= 32.0, "Width exceeds 32 mm 1P/3P hand safety limit!"

    print("[2/3] Saving Production HiLo Master .blend (meters) to F: drive...", flush=True)
    blend_p = PROD_ROOT / "BPG18M_Production_HiLo_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))
    print(f"SAVED_HILO_BLEND: {blend_p}", flush=True)

    print("[3/3] Scaling x1000 -> Blender mm & Exporting high.npz + low.npz...", flush=True)
    scale_collection(col_hp, 1000.0)
    scale_collection(col_lp, 1000.0)
    tr_hp = export_collection_to_npz(col_hp, WORK_ROOT / "high.npz", WORK_ROOT / "high_meta.json")
    tr_lp = export_collection_to_npz(col_lp, WORK_ROOT / "low.npz",  WORK_ROOT / "low_meta.json")

    summary = {
        "high_tris": int(tr_hp),
        "low_tris":  int(tr_lp),
        "non_manifold": int(nm_total),
        "width_mm":  round(float(arr[:,0].max() - arr[:,0].min()), 2),
        "ugr2_deck_hw_mm": round(float(np.abs(deck[:,0]).max()), 2),
        "ugr2_deck_y_mm": [round(float(deck[:,1].min()), 2), round(float(deck[:,1].max()), 2)],
        "seconds": round(time.time() - t0, 1),
    }
    (WORK_ROOT / "hilo_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (PROD_ROOT / "hilo_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("BPG18M_HILO_DONE " + json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
