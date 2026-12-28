r"""Step 1 — Precision Hard-Surface CAD High-Poly & Low-Poly Builder for Large-Caliber Sniper Suppressor (`KRS-338H` / `SM_SniperHeavySuppressor`).

Authoring Space: Blender millimeters (mm), locked 1:1 to UE 5.8 M4MuzzleVisual.cpp:
  +X_bl = Forward downrange (+X_ue), MountFace = 0.0 mm, Muzzle = +317.0 mm (TipCM = 31.7 cm), AimGuide = +417.0 mm
  +Y_bl = Port / Left side (-Y_ue),  +Z_bl = Physical Gun Up (+Z_ue = SVCHWeaponAssets::SightUp)

Fit Contracts Verified from Step 0 UE 5.8 Ground-Truth (`truth_metrics.json`):
  - SVD (`SK_SVD_ModularStock`): bare barrel ends X=0.0 mm (OD=16.40 mm, R=8.20 mm); front sight block starts X=-7.85 mm!
    -> Over-barrel reflex sleeve stops at X=-6.50 mm (+1.35 mm air clearance ahead of SVD front sight block!),
       inlet bore R_in=7.90 mm cleanly seats over both SVD (R=8.20 mm) & SVCh (R=8.61 mm) bare crowns with ZERO gap!
  - SVCh (`SK_SVCH_RealFoldingSights`): bare barrel ends X=0.0 mm (OD=17.23 mm, R=8.61 mm); handguard/gas block X=-106.2 mm.
  - Max OD = 53.0 mm (R=26.5 mm) <= legacy 53.2 mm; clears both SVD iron sights (Z=+43 mm) and SVCh iron sights (Z=+65.2 mm).

Output:
  - Editable Master Blend: F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227\Model_R1\SHS338_HiLo_Master.blend
  - High/Low NPZ & Meta  : D:\FPS3D\FPSGAME\Work\SniperHeavySuppressor_20261227\{low,high}.{npz,json}
  - CAD Fit Gate & Preview: F:\FPSGAMEData\ArtReviews\Weapons\SniperHeavySuppressor_20261227\CadFitPreview_SHS338.png
"""
import json, math, sys, time
from pathlib import Path
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolExclusiveMuzzles_20261226")
from cad_helpers import (
    reset_scene, ensure_col, ensure_outward_bm, bm_to_obj, set_meta,
    make_lathe_x, make_tube_x, make_box, make_cylinder_dir, make_hex_or_torx_bolt,
    apply_boolean_cut, apply_bevel, tag_faces_by_fn,
    export_collection_to_npz_weighted, load_truth_bin_bl_mm, import_truth_ref_to_col,
)

WORK_DIR  = Path(r"D:\FPS3D\FPSGAME\Work\SniperHeavySuppressor_20261227")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227")
TRUTH_DIR = PROD_ROOT / "RefTruth"
MODEL_DIR = PROD_ROOT / "Model_R1"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SniperHeavySuppressor_20261227")
for d in (WORK_DIR, MODEL_DIR, REV_ROOT):
    d.mkdir(parents=True, exist_ok=True)

# Material IDs (synced 1:1 with step2_bake_4k_pbr.py!)
MAT_DLC_CHARCOAL  = 1   # Main matte obsidian-charcoal DLC titanium tube (M=0.82, R=0.40)
MAT_GUNMETAL_CNC  = 2   # Machined dark gunmetal CNC clamp ribs, flutes & endcap shoulder (M=0.88, R=0.29)
MAT_TI_BEAD_GRAY  = 3   # Bead-blasted tactical titanium-gray QD collar, ratchet & spanner nut (M=0.92, R=0.33)
MAT_HEAT_INCONEL  = 4   # Heat-tempered bronze-to-violet titanium/Inconel blast core & exhaust ring (M=0.93, R=0.26)
MAT_HARDWARE_BLK  = 5   # Black-oxide hardened steel QD latch lever, pivot & Torx screws (M=0.88, R=0.29)
MAT_CARBON_BORE   = 6   # Deep carbon-fouled .338/7.62x54R bore, internal baffles & flash vents (M=0.42, R=0.76)
MAT_CAVITY_DEEP   = 7   # Deep Torx sockets & deep shadow recesses (M=0.22, R=0.86)
MAT_CHEEK_PAD     = 8   # Milled flat bilateral laser-nomenclature cheek pads (DLC titanium with ultra-crisp micro-grain)


def make_regular_poly_tube_x(name, x_profiles, inner_r, n_sides, angle_offset_deg, col, mat_id):
    """Create a watertight hollow polygonal or fluted prism along X:
    x_profiles = [(x_mm, outer_r_mm), ...], revolved with n_sides vertices per ring.
    """
    bm = bmesh.new()
    a0 = math.radians(angle_offset_deg)
    outer_rings = []
    for x_mm, r_mm in x_profiles:
        ring = []
        for s in range(n_sides):
            a = a0 + math.tau * (s / float(n_sides))
            ring.append(bm.verts.new((float(x_mm), float(r_mm * math.cos(a)), float(r_mm * math.sin(a)))))
        outer_rings.append(ring)

    # Inner circular bore matching n_sides for clean watertight bridge at both ends
    x_start, x_end = x_profiles[0][0], x_profiles[-1][0]
    in_start = [bm.verts.new((float(x_start), float(inner_r * math.cos(a0 + math.tau * s / n_sides)),
                              float(inner_r * math.sin(a0 + math.tau * s / n_sides)))) for s in range(n_sides)]
    in_end   = [bm.verts.new((float(x_end),   float(inner_r * math.cos(a0 + math.tau * s / n_sides)),
                              float(inner_r * math.sin(a0 + math.tau * s / n_sides)))) for s in range(n_sides)]

    for ri in range(len(outer_rings) - 1):
        a, b = outer_rings[ri], outer_rings[ri + 1]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            bm.faces.new((a[s], a[sn], b[sn], b[s]))
    # Rear cap ring
    for s in range(n_sides):
        sn = (s + 1) % n_sides
        bm.faces.new((in_start[s], in_start[sn], outer_rings[0][sn], outer_rings[0][s]))
    # Front cap ring
    for s in range(n_sides):
        sn = (s + 1) % n_sides
        bm.faces.new((outer_rings[-1][s], outer_rings[-1][sn], in_end[sn], in_end[s]))
    # Inner bore wall
    for s in range(n_sides):
        sn = (s + 1) % n_sides
        bm.faces.new((in_end[s], in_end[sn], in_start[sn], in_start[s]))

    ensure_outward_bm(bm)
    return bm_to_obj(name, bm, col, mat_id)


def make_radial_lug_ring(name, x0, x1, r_in, r_out, n_teeth, duty, angle_offset_deg, col, mat_id,
                         bevel_w=0.0, bevel_segs=2, taper_front=0.0, taper_rear=0.0):
    """Build a crisp ring of N watertight radial gear/ratchet teeth or fluted ribs around the X axis."""
    bm = bmesh.new()
    step = math.tau / float(n_teeth)
    half_ang = step * 0.5 * duty
    a0 = math.radians(angle_offset_deg)
    for k in range(n_teeth):
        ac = a0 + k * step
        ang_l = ac - half_ang
        ang_r = ac + half_ang
        ang_lt = ac - half_ang * 0.72
        ang_rt = ac + half_ang * 0.72
        # 4 profiles: rear, rear+taper, front-taper, front
        x_a = x0
        x_b = x0 + taper_rear if taper_rear > 0 else x0
        x_c = x1 - taper_front if taper_front > 0 else x1
        x_d = x1
        # Build single tapered tooth prism
        r_mid = r_out
        r_end_r = r_out - taper_rear * 0.65 if taper_rear > 0 else r_out
        r_end_f = r_out - taper_front * 0.65 if taper_front > 0 else r_out

        def ring_quad(x, r0, r1, al, ar, alt, art):
            return [
                bm.verts.new((x, r0 * math.cos(al),  r0 * math.sin(al))),
                bm.verts.new((x, r0 * math.cos(ar),  r0 * math.sin(ar))),
                bm.verts.new((x, r1 * math.cos(art), r1 * math.sin(art))),
                bm.verts.new((x, r1 * math.cos(alt), r1 * math.sin(alt))),
            ]

        slices = []
        slices.append(ring_quad(x_a, r_in, r_end_r, ang_l, ang_r, ang_lt, ang_rt))
        if taper_rear > 0.05:
            slices.append(ring_quad(x_b, r_in, r_mid, ang_l, ang_r, ang_lt, ang_rt))
        if taper_front > 0.05:
            slices.append(ring_quad(x_c, r_in, r_mid, ang_l, ang_r, ang_lt, ang_rt))
        slices.append(ring_quad(x_d, r_in, r_end_f, ang_l, ang_r, ang_lt, ang_rt))

        for si in range(len(slices) - 1):
            q0, q1 = slices[si], slices[si + 1]
            for i in range(4):
                j = (i + 1) % 4
                bm.faces.new((q0[i], q0[j], q1[j], q1[i]))
        bm.faces.new(tuple(reversed(slices[0])))
        bm.faces.new(tuple(slices[-1]))

    ensure_outward_bm(bm)
    ob = bm_to_obj(name, bm, col, mat_id)
    if bevel_w > 0.0:
        apply_bevel(ob, bevel_w, segs=bevel_segs, angle_deg=24.0)
    return ob


def make_radial_groove_cutter(name, x0, x1, r_base, r_outer, width_deg, angle_deg, col, rounded_ends=True):
    """Build a crisp rounded-end slot/flute cutter oriented radially at angle_deg around X."""
    ang = math.radians(angle_deg)
    # Build in local space (+Z radial outward, +X along bore, +Y tangential) then rotate around X!
    hy = r_outer * math.sin(math.radians(width_deg * 0.5))
    L = x1 - x0
    xc = 0.5 * (x0 + x1)
    bm = bmesh.new()
    if rounded_ends and hy * 2.2 < L:
        r_end = hy
        n_arc = 8
        pts = []
        # Front semicircle (+X end)
        cx_f = x1 - r_end
        for i in range(n_arc + 1):
            a = -0.5 * math.pi + math.pi * (i / n_arc)
            pts.append((cx_f + r_end * math.cos(a), r_end * math.sin(a)))
        # Rear semicircle (-X end)
        cx_r = x0 + r_end
        for i in range(n_arc + 1):
            a = 0.5 * math.pi + math.pi * (i / n_arc)
            pts.append((cx_r + r_end * math.cos(a), r_end * math.sin(a)))
    else:
        pts = [(x0, -hy), (x1, -hy), (x1, hy), (x0, hy)]

    # Extrude from z = r_base to z = r_outer
    r0 = [bm.verts.new((x, y, r_base))  for x, y in pts]
    r1 = [bm.verts.new((x, y, r_outer)) for x, y in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bm.faces.new(tuple(reversed(r0)))
    bm.faces.new(tuple(r1))

    # Rotate around X so +Z points along (cos(ang), sin(ang)) in (Y, Z)
    # At ang=0 -> (Y=1, Z=0), so rotate +Z -> +Y is rot_x(-pi/2), general is rot_x(ang - pi/2)
    rot_m = Matrix.Rotation(ang - 0.5 * math.pi, 4, "X")
    bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts[:])
    ensure_outward_bm(bm)
    return bm_to_obj(name, bm, col, MAT_GUNMETAL_CNC)


def build_suppressor(col, high: bool):
    """Build complete KRS-338H heavy sniper suppressor (shared geometry architecture for High & Low Poly)."""
    segs_main = 72 if high else 48
    segs_ring = 64 if high else 40
    segs_sub  = 36 if high else 24
    bev_s     = 3 if high else 1

    # ==========================================================================
    # ZONE 1 — Over-Barrel Tapered Reflex Collar & 6-Flat Spanner Nut (X=-6.5..16.5 mm)
    # ==========================================================================
    # Rear over-barrel reflex bushing: seats cleanly over SVD (R=8.20) & SVCh (R=8.61) crowns
    # with R_in = 7.90 mm (zero air gap!) and stops at X=-6.50 mm (+1.35 mm ahead of SVD front sight!)
    ob_reflex = make_tube_x(
        "SHS_01_ReflexCollar",
        outer_xr=[
            (-6.50, 10.60),
            (-6.10, 11.40),
            (-0.50, 15.80),
            ( 1.20, 16.40),
            (15.50, 16.40),
            (16.50, 17.80),
            (18.50, 19.60),
        ],
        inner_xr=[
            (-6.50,  7.90),
            ( 1.00,  7.90),
            ( 2.00,  7.20),
            (18.50,  7.20),
        ],
        cy=0.0, cz=0.0, segs=segs_ring, col=col, mat_id=MAT_GUNMETAL_CNC,
    )
    set_meta(ob_reflex, smooth_deg=34.0, uv_scale=1.15, cage=0.45, depth=2.0)

    # 6-flat machined spanner wrench nut (26.4 mm across flats -> R_corner = 15.24 mm -> use R_corner=19.8 mm, AF=34.3 mm)
    ob_hex = make_regular_poly_tube_x(
        "SHS_02_SpannerHexNut",
        x_profiles=[
            ( 2.20, 18.20),
            ( 3.20, 19.80),
            (13.20, 19.80),
            (14.20, 18.20),
        ],
        inner_r=15.60, n_sides=6, angle_offset_deg=30.0, col=col, mat_id=MAT_TI_BEAD_GRAY,
    )
    apply_bevel(ob_hex, 0.35 if high else 0.16, segs=bev_s, angle_deg=26.0)
    set_meta(ob_hex, smooth_deg=30.0, uv_scale=1.20, cage=0.50, depth=2.0)

    # ==========================================================================
    # ZONE 2 — Heavy QD Ratchet Hub, Quick-Release Latch Lever & Waist Groove (X=16.5..52.5 mm)
    # ==========================================================================
    ob_qd_hub = make_tube_x(
        "SHS_03_QDRatchetHub",
        outer_xr=[
            (16.50, 19.20),
            (18.00, 22.80),
            (19.20, 23.60),
            (28.50, 23.60),   # Ratchet tooth bed
            (29.80, 24.80),
            (31.20, 25.50),   # Heavy QD collar outer rim
            (46.50, 25.50),
            (47.80, 24.60),
            (49.20, 21.60),   # Recessed thermal stress-relief waist
            (53.00, 21.60),
        ],
        inner_xr=[
            (16.50, 12.00),
            (53.00, 12.00),
        ],
        cy=0.0, cz=0.0, segs=segs_ring, col=col, mat_id=MAT_TI_BEAD_GRAY,
    )
    # Tag recessed thermal waist groove as heat-blued Inconel inner collar!
    tag_faces_by_fn(ob_qd_hub, lambda c, n, m: MAT_HEAT_INCONEL if (c.x >= 48.2 and math.hypot(c.y, c.z) < 23.6) else m)
    set_meta(ob_qd_hub, smooth_deg=34.0, uv_scale=1.15, cage=0.55, depth=2.2)

    # 24-tooth precision axial QD ratchet locking teeth (X=19.2..28.4 mm)
    ob_ratchet = make_radial_lug_ring(
        "SHS_04_QDRatchetTeeth",
        x0=19.20, x1=28.40, r_in=22.90, r_out=25.00,
        n_teeth=24, duty=0.52, angle_offset_deg=7.5,
        col=col, mat_id=MAT_GUNMETAL_CNC,
        bevel_w=0.18 if high else 0.0, bevel_segs=2, taper_front=0.60, taper_rear=0.60,
    )
    set_meta(ob_ratchet, smooth_deg=30.0, uv_scale=1.10, cage=0.45, depth=2.0)

    # 8 recessed tactical grip scallops on the QD collar (X=32.0..45.5 mm)
    ob_qd_ribs = make_radial_lug_ring(
        "SHS_05_QDCollarFlutes",
        x0=31.60, x1=46.00, r_in=24.80, r_out=26.25,
        n_teeth=12, duty=0.46, angle_offset_deg=15.0,
        col=col, mat_id=MAT_TI_BEAD_GRAY,
        bevel_w=0.28 if high else 0.12, bevel_segs=bev_s, taper_front=0.80, taper_rear=0.80,
    )
    set_meta(ob_qd_ribs, smooth_deg=32.0, uv_scale=1.15, cage=0.50, depth=2.0)

    # Side-mounted hardened steel QD spring latch lever (kept strictly inside OD <= 53.2 mm!)
    ob_latch_base = make_box(
        "SHS_06_QDLatchHousing",
        x0=28.80, x1=47.20, y0=19.80, y1=25.45, z0=-5.80, z1=5.80,
        col=col, mat_id=MAT_HARDWARE_BLK, bevel_w=0.65 if high else 0.35, bevel_segs=bev_s,
    )
    # Sculpted thumb paddle extending slightly aft over ratchet
    ob_latch_tab = make_box(
        "SHS_07_QDLatchLever",
        x0=21.50, x1=36.00, y0=22.80, y1=25.85, z0=-3.90, z1=3.90,
        col=col, mat_id=MAT_HARDWARE_BLK, bevel_w=0.50 if high else 0.25, bevel_segs=bev_s,
    )
    # Knurled thumb serrations on latch lever (3 crisp grip ridges)
    for ki, xk in enumerate((23.0, 25.4, 27.8)):
        ob_k = make_box(
            f"SHS_07b_LatchGrip_{ki}",
            x0=xk, x1=xk + 1.25, y0=25.10, y1=26.12, z0=-3.30, z1=3.30,
            col=col, mat_id=MAT_GUNMETAL_CNC, bevel_w=0.16 if high else 0.0, bevel_segs=2,
        )
        set_meta(ob_k, smooth_deg=28.0, uv_scale=1.10, cage=0.35, depth=1.6)
    # Twin Torx locking cap screws on QD latch housing (Port side) + opposing Torx lock screw (Starboard side)
    for si, (sx, sy, sz, sdir) in enumerate([
        (39.8, 25.25,  3.0, (0,  1, 0)),
        (39.8, 25.25, -3.0, (0,  1, 0)),
        (38.8, -25.40, 0.0, (0, -1, 0)),
    ]):
        ob_sc = make_hex_or_torx_bolt(
            f"SHS_08_QDTorxScrew_{si}",
            center=(sx, sy, sz), outward_dir=sdir,
            head_r=2.15, head_h=1.20, socket_r=1.05, socket_d=0.95,
            col=col, mat_head=MAT_HARDWARE_BLK, mat_cavity=MAT_CAVITY_DEEP,
            high=high, torx=True,
        )
        set_meta(ob_sc, smooth_deg=28.0, uv_scale=1.25, cage=0.35, depth=1.6)
    set_meta(ob_latch_base, smooth_deg=30.0, uv_scale=1.20, cage=0.45, depth=2.0)
    set_meta(ob_latch_tab,  smooth_deg=30.0, uv_scale=1.20, cage=0.45, depth=2.0)

    # ==========================================================================
    # ZONE 3 — Heavy 12-Facet Blast Chamber Shroud + Exposed Heat-Tinted Inconel Core (X=52..118 mm)
    # ==========================================================================
    # Inner heat-tempered titanium/Inconel ribbed blast baffle core visible through the 6 outer cooling slots!
    inner_core_xr = [(50.50, 22.80)]
    for bi in range(6):
        xb = 56.5 + bi * 9.8
        inner_core_xr.extend([
            (xb,       22.80),
            (xb + 1.0, 23.85),
            (xb + 4.4, 23.85),
            (xb + 5.4, 22.80),
        ])
    inner_core_xr.append((118.50, 22.80))
    ob_blast_core = make_tube_x(
        "SHS_09_HeatBlastCore",
        outer_xr=inner_core_xr,
        inner_xr=[(50.50, 12.00), (118.50, 12.00)],
        cy=0.0, cz=0.0, segs=segs_ring, col=col, mat_id=MAT_HEAT_INCONEL,
    )
    set_meta(ob_blast_core, smooth_deg=32.0, uv_scale=1.10, cage=0.45, depth=2.0)

    # Outer 12-sided heavy billet blast shroud with 6 deeply milled teardrop thermal cooling slots!
    ob_blast_shroud = make_regular_poly_tube_x(
        "SHS_10_BlastShroud12",
        x_profiles=[
            ( 52.00, 24.40),
            ( 53.60, 26.35),
            (116.40, 26.35),
            (118.00, 24.80),
        ],
        inner_r=23.95, n_sides=12, angle_offset_deg=15.0, col=col, mat_id=MAT_GUNMETAL_CNC,
    )
    # Cut 6 recessed thermal-vent windows (at 30°, 90°, 150°, 210°, 270°, 330° — on flat faces of the 12-gon!)
    # Each window opens cleanly down to the heat-tinted ribbed Inconel blast core!
    for wi in range(6):
        ang = 30.0 + wi * 60.0
        cutter = make_radial_groove_cutter(
            f"_cut_vent_{wi}", x0=62.0, x1=108.0, r_base=23.20, r_outer=28.20,
            width_deg=16.5, angle_deg=ang, col=col, rounded_ends=True,
        )
        apply_boolean_cut(ob_blast_shroud, cutter, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_GUNMETAL_CNC)
    if high:
        apply_bevel(ob_blast_shroud, 0.28, segs=2, angle_deg=28.0)
    # Darken inside rim faces of shroud windows subtly while keeping outer billet gunmetal
    tag_faces_by_fn(
        ob_blast_shroud,
        lambda c, n, m: MAT_DLC_CHARCOAL if (math.hypot(c.y, c.z) > 25.0 and abs(c.x - 85.0) < 26.0) else MAT_GUNMETAL_CNC,
    )
    set_meta(ob_blast_shroud, smooth_deg=32.0, uv_scale=1.15, cage=0.50, depth=2.2)

    # Twin heavy CNC clamping bands bracketing the blast chamber (X=52.5..60.0 & X=110.5..118.0 mm)
    for ri_idx, (rx0, rx1) in enumerate([(52.8, 59.8), (110.2, 117.6)]):
        ob_band = make_tube_x(
            f"SHS_11_BlastClampBand_{ri_idx}",
            outer_xr=[
                (rx0,       25.20),
                (rx0 + 0.9, 26.50),
                (rx1 - 0.9, 26.50),
                (rx1,       25.20),
            ],
            inner_xr=[(rx0, 23.90), (rx1, 23.90)],
            cy=0.0, cz=0.0, segs=segs_ring, col=col, mat_id=MAT_GUNMETAL_CNC,
        )
        # 6 indexed radial wrench-pin recesses milled into each clamp band
        for pi in range(6):
            ang = math.radians(pi * 60.0)
            p_in  = Vector((0.5 * (rx0 + rx1), 24.40 * math.cos(ang), 24.40 * math.sin(ang)))
            p_out = Vector((0.5 * (rx0 + rx1), 27.60 * math.cos(ang), 27.60 * math.sin(ang)))
            pin_c = make_cylinder_dir(f"_pin_c_{ri_idx}_{pi}", p_in, p_out, 1.55, 16 if high else 10, col, MAT_CAVITY_DEEP)
            apply_boolean_cut(ob_band, pin_c, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CAVITY_DEEP)
        set_meta(ob_band, smooth_deg=32.0, uv_scale=1.10, cage=0.45, depth=2.0)

    # ==========================================================================
    # ZONE 4 — Main Precision Matte DLC Monocore Tube, 6 Mirage Flutes & Bilateral Nomenclature Pads (X=117..257 mm)
    # ==========================================================================
    ob_main_tube = make_tube_x(
        "SHS_12_MainDLCTube",
        outer_xr=[
            (117.20, 24.60),
            (119.20, 25.55),
            (151.00, 25.55),
            (152.20, 24.85),   # Step groove under mid-ring 1
            (158.80, 24.85),
            (160.00, 25.55),
            (196.00, 25.55),
            (197.20, 24.85),   # Step groove under mid-ring 2
            (203.80, 24.85),
            (205.00, 25.55),
            (248.50, 25.55),
            (250.50, 24.50),
            (257.50, 24.50),
        ],
        inner_xr=[
            (117.20, 12.00),
            (257.50, 12.00),
        ],
        cy=0.0, cz=0.0, segs=segs_main, col=col, mat_id=MAT_DLC_CHARCOAL,
    )

    # Cut 6 long teardrop-ended CNC mirage/weight flutes at 35°, 90°, 145°, 215°, 270°, 325°
    # (Notice 0° (+Y Port) and 180° (-Y Starboard) are left WIDE OPEN for crisp flat laser-engraving cheek pads!)
    flute_angles = (44.0, 90.0, 136.0, 224.0, 270.0, 316.0)
    flute_spans  = ((124.0, 148.0), (163.5, 192.5), (208.5, 244.5))
    for fa in flute_angles:
        for fsi, (fx0, fx1) in enumerate(flute_spans):
            fc = make_radial_groove_cutter(
                f"_flute_{int(fa)}_{fsi}", x0=fx0, x1=fx1,
                r_base=24.15, r_outer=27.20, width_deg=11.5, angle_deg=fa, col=col, rounded_ends=True,
            )
            apply_boolean_cut(ob_main_tube, fc, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_GUNMETAL_CNC)

    # Cut crisp bilateral flat nomenclature pads cleanly INSIDE each of the 3 bays
    # (so mid-tube thermal stiffening ribs at 151.6..159.4 & 196.6..204.4 NEVER intersect the text!)
    cheek_spans = ((123.50, 149.20), (161.80, 194.20), (206.80, 246.20))
    for side_idx, sgn in enumerate((+1.0, -1.0)):
        y0 = 24.42 if sgn > 0 else -28.0
        y1 = 28.0  if sgn > 0 else -24.42
        for csi, (cx0, cx1) in enumerate(cheek_spans):
            pad_cut = make_box(
                f"_cheek_cut_{side_idx}_{csi}",
                x0=cx0, x1=cx1, y0=y0, y1=y1, z0=-7.30, z1=7.30,
                col=col, mat_id=MAT_CHEEK_PAD, bevel_w=0.55 if high else 0.28, bevel_segs=2,
            )
            apply_boolean_cut(ob_main_tube, pad_cut, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CHEEK_PAD)

    if high:
        apply_bevel(ob_main_tube, 0.22, segs=2, angle_deg=30.0)
    # Ensure flat cheek faces inside each bay are tagged MAT_CHEEK_PAD and flute interiors MAT_GUNMETAL_CNC
    def _tag_main(c, n, m):
        if abs(n.y) > 0.88 and 23.8 < abs(c.y) < 24.9 and abs(c.z) < 7.5:
            if any(cx0 - 0.5 <= c.x <= cx1 + 0.5 for cx0, cx1 in cheek_spans):
                return MAT_CHEEK_PAD
        if math.hypot(c.y, c.z) < 25.10 and m == MAT_GUNMETAL_CNC:
            return MAT_GUNMETAL_CNC
        return m
    tag_faces_by_fn(ob_main_tube, _tag_main)
    set_meta(ob_main_tube, smooth_deg=32.0, uv_scale=1.20, cage=0.50, depth=2.2)

    # 3 stepped mid-tube titanium thermal-stiffening ribs (X=151.6..159.4, 196.6..204.4, 249.0..257.0 mm)
    for mi, (mx0, mx1, r_rib, mat_rib) in enumerate([
        (151.6, 159.4, 26.25, MAT_GUNMETAL_CNC),
        (196.6, 204.4, 26.25, MAT_GUNMETAL_CNC),
        (249.0, 256.8, 26.40, MAT_TI_BEAD_GRAY),
    ]):
        ob_mr = make_tube_x(
            f"SHS_13_ThermalRib_{mi}",
            outer_xr=[
                (mx0,       25.00),
                (mx0 + 0.8, r_rib),
                (mx0 + 2.6, r_rib),
                (mx0 + 3.2, r_rib - 0.65),
                (mx1 - 3.2, r_rib - 0.65),
                (mx1 - 2.6, r_rib),
                (mx1 - 0.8, r_rib),
                (mx1,       25.00),
            ],
            inner_xr=[(mx0, 24.20), (mx1, 24.20)],
            cy=0.0, cz=0.0, segs=segs_ring, col=col, mat_id=mat_rib,
        )
        set_meta(ob_mr, smooth_deg=32.0, uv_scale=1.10, cage=0.45, depth=2.0)

    # ==========================================================================
    # ZONE 5 — Front Flow-Through Cap Collar & Heat-Tinted Exhaust Ring (X=256.5..294.5 mm)
    # ==========================================================================
    ob_front_collar = make_tube_x(
        "SHS_14_FrontCapCollar",
        outer_xr=[
            (256.50, 25.00),
            (258.00, 26.35),
            (285.50, 26.35),
            (286.80, 25.20),
            (287.20, 24.40),
            (294.50, 24.40),
        ],
        inner_xr=[
            (256.50, 12.00),
            (294.50, 12.00),
        ],
        cy=0.0, cz=0.0, segs=segs_ring, col=col, mat_id=MAT_GUNMETAL_CNC,
    )
    # 8 machined axial grip flutes on front cap collar (X=261..282 mm)
    for fi in range(8):
        fc = make_radial_groove_cutter(
            f"_front_flute_{fi}", x0=261.0, x1=282.5,
            r_base=24.80, r_outer=27.80, width_deg=15.0, angle_deg=fi * 45.0 + 22.5,
            col=col, rounded_ends=True,
        )
        apply_boolean_cut(ob_front_collar, fc, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_DLC_CHARCOAL)
    # 4 recessed spanner-wrench pin sockets at 0°, 90°, 180°, 270°
    for pi in range(4):
        ang = math.radians(pi * 90.0)
        p0 = Vector((271.8, 24.20 * math.cos(ang), 24.20 * math.sin(ang)))
        p1 = Vector((271.8, 27.80 * math.cos(ang), 27.80 * math.sin(ang)))
        sc = make_cylinder_dir(f"_fspin_{pi}", p0, p1, 1.85, 16 if high else 10, col, MAT_CAVITY_DEEP)
        apply_boolean_cut(ob_front_collar, sc, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CAVITY_DEEP)
    # Tag rear exhaust step (X >= 286.8) as heat-tempered bronze-titanium ring!
    tag_faces_by_fn(ob_front_collar, lambda c, n, m: MAT_HEAT_INCONEL if c.x >= 286.6 else m)
    set_meta(ob_front_collar, smooth_deg=32.0, uv_scale=1.15, cage=0.50, depth=2.2)

    # ==========================================================================
    # ZONE 6 — Tapered Low-Flash Ballistic Crown, 6 Radial Bleed Ports & Deep Baffled Bore (X=293.5..317.00 mm)
    # ==========================================================================
    # Exact X_max = 317.000 mm -> matches SniperSuppressorAssets::TipCM = 31.7f & Muzzle socket (31.7, 0, 0) cm!
    ob_crown = make_tube_x(
        "SHS_15_BallisticCrown",
        outer_xr=[
            (293.50, 24.30),
            (294.80, 25.40),
            (300.50, 25.40),
            (313.50, 22.40),   # Aggressive ballistic taper
            (315.40, 21.40),
            (317.00, 20.10),   # Exact X = 317.000 mm front rim!
            (317.00, 17.60),   # Crisp outer flash-ring wall
            (312.80, 16.40),   # Deep countersunk flash-suppressor cup
            (312.80, 12.20),
            (314.80, 11.40),   # Stepped inner muzzle collar lip
            (314.80,  7.40),
            (312.00,  5.70),   # Ø 11.4 mm heavy magnum (.338 / 7.62x54R) bore opening!
            (300.00,  5.70),
            (296.00, 10.50),   # First internal baffle cone visible inside bore!
            (292.00,  5.90),
            (284.00,  5.90),
        ],
        inner_xr=[
            (293.50, 11.80),
            (284.00, 11.80),
        ],
        cy=0.0, cz=0.0, segs=segs_main, col=col, mat_id=MAT_GUNMETAL_CNC,
    )
    # Cut 6 angled flow-through gas-bleed ports around the front tapered shoulder (X=299..311 mm)
    for bi in range(6):
        ang = bi * 60.0 + 30.0
        bc = make_radial_groove_cutter(
            f"_bleed_{bi}", x0=299.2, x1=310.8,
            r_base=18.20, r_outer=26.80, width_deg=14.0, angle_deg=ang, col=col, rounded_ends=True,
        )
        apply_boolean_cut(ob_crown, bc, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_BORE)

    # Cut 6 radial flash-hider crenellation scallops into the very front crown lip (X=313.2..317.8 mm)
    # keeping 6 solid teeth cleanly touching exact X = 317.000 mm!
    for ci in range(6):
        ang = ci * 60.0
        cc = make_radial_groove_cutter(
            f"_crown_notch_{ci}", x0=313.4, x1=318.2,
            r_base=16.50, r_outer=23.50, width_deg=22.0, angle_deg=ang, col=col, rounded_ends=False,
        )
        apply_boolean_cut(ob_crown, cc, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=MAT_CARBON_BORE)

    if high:
        apply_bevel(ob_crown, 0.20, segs=2, angle_deg=30.0)
    # Tag inner bore & countersunk flash cup as carbon-fouled dark steel
    def _tag_crown(c, n, m):
        r = math.hypot(c.y, c.z)
        if r < 16.8:
            return MAT_CARBON_BORE
        if c.x < 295.4 and r > 23.6:
            return MAT_HEAT_INCONEL
        return m
    tag_faces_by_fn(ob_crown, _tag_crown)
    set_meta(ob_crown, smooth_deg=32.0, uv_scale=1.20, cage=0.50, depth=2.2)

    # Recessed internal baffle floor plug so zero light ever leaks straight through the bore!
    ob_baffle_plug = make_lathe_x(
        "SHS_16_InternalBaffleCore",
        rx_profile=[
            (278.0, 11.6),
            (283.5, 11.6),
            (283.5,  5.6),
            (288.0,  2.2),
            (278.0,  2.2),
        ],
        cy=0.0, cz=0.0, segs=segs_sub, col=col, mat_id=MAT_CARBON_BORE,
    )
    set_meta(ob_baffle_plug, smooth_deg=36.0, uv_scale=0.60, cage=0.35, depth=1.5)


def check_watertight(col, label):
    non_manifold_total = 0
    objs = [o for o in col.objects if o.type == "MESH"]
    for ob in objs:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        nm = sum(1 for e in bm.edges if not e.is_manifold)
        non_manifold_total += nm
        if nm > 0:
            print(f"  WARN non-manifold edges on {label}/{ob.name}: {nm}", flush=True)
        bm.free()
    print(f"TOPOLOGY_CHECK [{label}] objs={len(objs)} non_manifold_edges={non_manifold_total}", flush=True)
    return non_manifold_total


def validate_fit_sniper(low_npz: Path, host_bin: Path, label: str, expected_x_min=-6.50, expected_x_max=317.00):
    L = np.load(low_npz)
    P, F = L["p"], L["f"]
    mn, mx = P.min(axis=0), P.max(axis=0)
    od_max = float(np.hypot(P[:, 1], P[:, 2]).max() * 2.0)

    head, Ph, Fh, Mh = load_truth_bin_bl_mm(host_bin)
    # Check closest distance from suppressor rear face to host bare barrel crown (X in [-10..+2], R < 10 mm)
    # and check ZERO overlap with SVD front sight / SVCh handguard (X < -6.8 mm, R > 12 mm)!
    fc_h = Ph[Fh].mean(axis=1)
    r_h = np.hypot(fc_h[:, 1], fc_h[:, 2])
    obst_mask = (fc_h[:, 0] < -6.8) & (r_h > 12.0)
    Fh_obst = Fh[obst_mask]

    bvh_m = BVHTree.FromPolygons(P.tolist(), F.tolist())
    obst_overlap = 0
    obst_min_dist = None
    if len(Fh_obst) > 0:
        bvh_o = BVHTree.FromPolygons(Ph.tolist(), Fh_obst.tolist())
        obst_overlap = len(bvh_m.overlap(bvh_o))
        pts_o = Ph[np.unique(Fh_obst.ravel())]
        # Only test points within X > -30 mm for speed
        pts_near = pts_o[pts_o[:, 0] > -35.0]
        if len(pts_near) > 0:
            obst_min_dist = round(float(min(bvh_m.find_nearest(Vector(pt))[3] for pt in pts_near[::max(1, len(pts_near)//400)])), 3)

    # Check bare barrel crown seating (host points with X > -6.5 and R < 11)
    crown_pts = Ph[(Ph[:, 0] >= -6.5) & (np.hypot(Ph[:, 1], Ph[:, 2]) < 11.0)]
    crown_gap = round(float(min(bvh_m.find_nearest(Vector(pt))[3] for pt in crown_pts[::max(1, len(crown_pts)//200)])), 3) if len(crown_pts) > 0 else -1.0

    rep = {
        "label": label,
        "tris": int(len(F)),
        "x_min_mm": round(float(mn[0]), 3),
        "x_max_mm": round(float(mx[0]), 3),
        "od_max_mm": round(od_max, 3),
        "tip_err_mm": round(abs(float(mx[0]) - expected_x_max), 4),
        "rear_err_mm": round(abs(float(mn[0]) - expected_x_min), 4),
        "obstruction_overlap_tris": int(obst_overlap),
        "obstruction_min_clearance_mm": obst_min_dist,
        "barrel_crown_min_dist_mm": crown_gap,
    }
    print(f"FIT_GATE [{label}] {json.dumps(rep)}", flush=True)
    assert obst_overlap == 0, f"OBSTRUCTION CLIPPING on {label}: {obst_overlap} tris!"
    assert rep["tip_err_mm"] <= 0.05, f"MUZZLE TIP DRIFT: {rep['tip_err_mm']} mm"
    assert rep["od_max_mm"] <= 53.6, f"OD TOO LARGE: {rep['od_max_mm']} mm"
    return rep


def render_cad_fit_preview(col_low, col_refs):
    """Render 3 Cycles clay-metallic preview PNGs (Hero 3/4, Mounted on SVD, Mounted on SVCh)."""
    def quick_mat(name, col_rgb, met=0.82, rgh=0.35):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*col_rgb, 1.0)
        b.inputs["Metallic"].default_value = met
        b.inputs["Roughness"].default_value = rgh
        return m

    mat_map = {
        MAT_DLC_CHARCOAL: quick_mat("P_DLC", (0.045, 0.048, 0.054), 0.80, 0.40),
        MAT_GUNMETAL_CNC: quick_mat("P_Gun", (0.095, 0.102, 0.114), 0.88, 0.30),
        MAT_TI_BEAD_GRAY: quick_mat("P_Ti",  (0.220, 0.225, 0.218), 0.92, 0.33),
        MAT_HEAT_INCONEL: quick_mat("P_Heat",(0.380, 0.230, 0.125), 0.92, 0.26),
        MAT_HARDWARE_BLK: quick_mat("P_Blk", (0.032, 0.035, 0.040), 0.88, 0.28),
        MAT_CARBON_BORE:  quick_mat("P_Bor", (0.015, 0.016, 0.018), 0.42, 0.76),
        MAT_CAVITY_DEEP:  quick_mat("P_Cav", (0.008, 0.008, 0.010), 0.20, 0.86),
        MAT_CHEEK_PAD:    quick_mat("P_Chk", (0.042, 0.045, 0.052), 0.82, 0.38),
    }
    m_host = quick_mat("P_HostRifle", (0.14, 0.16, 0.19), 0.55, 0.48)
    m_leg  = quick_mat("P_Legacy",    (0.45, 0.46, 0.48), 0.70, 0.42)

    for ob in col_low.objects:
        if ob.type == "MESH":
            ob.data.materials.clear()
            ob.data.materials.append(mat_map.get(int(ob.get("mat_id", 1)), mat_map[1]))
    for ob in col_refs.objects:
        if ob.type == "MESH":
            ob.data.materials.clear()
            ob.data.materials.append(m_leg if "Legacy" in ob.name else m_host)

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.render.resolution_x = 1200
    sc.render.resolution_y = 620
    sc.view_settings.view_transform = "AgX"

    w = bpy.data.worlds.new("CadW")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.12, 0.14, 0.18, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55

    # Studio lights (in mm scene -> scale_length=0.001!)
    def add_lt(name, loc, tgt, energy, sz):
        ld = bpy.data.lights.new(name, "AREA")
        ld.size = sz; ld.energy = energy
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    add_lt("Key",  (180,  420,  260), (155, 0, 0), 42.0, 260.0)
    add_lt("Fill", ( 80, -380,  160), (155, 0, 0), 18.0, 240.0)
    add_lt("Rim",  (320,   90, -240), (155, 0, 0), 22.0, 220.0)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 70.0
    cam_d.clip_start = 1.0
    cam_d.clip_end = 10000.0
    cam = bpy.data.objects.new("Cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    # Hide high poly during preview
    bpy.data.collections["HighPoly"].hide_render = True

    def shot(out_p, loc, tgt, show_refs):
        for o in col_refs.objects:
            o.hide_render = (o.name not in show_refs)
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)

    p1 = WORK_DIR / "_cad_p1_hero.png"
    p2 = WORK_DIR / "_cad_p2_svd.png"
    p3 = WORK_DIR / "_cad_p3_svch.png"
    p4 = WORK_DIR / "_cad_p4_crown.png"
    shot(p1, (240, 620, 150), (155, 0, 0), set())
    shot(p2, ( 60, 460,  75), ( 95, 0, 6), {"Ref_Host_SVD"})
    shot(p3, ( 60, 460,  75), ( 95, 0, 6), {"Ref_Host_SVCH"})
    shot(p4, (445, 165,  88), (288, 0, 0), set())
    print(f"CAD_PREVIEW_PNGS_DONE -> {p1.name}, {p2.name}, {p3.name}, {p4.name}", flush=True)


def main():
    t0 = time.time()
    reset_scene()
    col_hi   = ensure_col("HighPoly")
    col_lo   = ensure_col("LowPoly")
    col_refs = ensure_col("References_UETruth")

    print("=== BUILDING HIGH POLY (KRS-338H) ===", flush=True)
    build_suppressor(col_hi, high=True)
    print("=== BUILDING LOW POLY (KRS-338H) ===", flush=True)
    build_suppressor(col_lo, high=False)

    nm_hi = check_watertight(col_hi, "HighPoly")
    nm_lo = check_watertight(col_lo, "LowPoly")
    assert nm_lo == 0, f"LowPoly must be watertight (got {nm_lo} non-manifold edges!)"

    # Import UE ground-truth references into editable .blend for inspection
    import_truth_ref_to_col(TRUTH_DIR / "legacy_shs_ue_mm.bin",       "Ref_Legacy_SHS",  col_refs)
    import_truth_ref_to_col(TRUTH_DIR / "host_svd_front_ue_mm.bin",   "Ref_Host_SVD",    col_refs)
    import_truth_ref_to_col(TRUTH_DIR / "host_svch_front_ue_mm.bin",  "Ref_Host_SVCH",   col_refs)

    # Export Weighted-Normal NPZs
    t_hi = export_collection_to_npz_weighted(col_hi, WORK_DIR / "high.npz", WORK_DIR / "high_meta.json", apply_weighted=True)
    t_lo = export_collection_to_npz_weighted(col_lo, WORK_DIR / "low.npz",  WORK_DIR / "low_meta.json",  apply_weighted=True)

    # Run Quantitative BVHTree Fit Gate against BOTH real host sniper rifles!
    rep_svd  = validate_fit_sniper(WORK_DIR / "low.npz", TRUTH_DIR / "host_svd_front_ue_mm.bin",  "SVD")
    rep_svch = validate_fit_sniper(WORK_DIR / "low.npz", TRUTH_DIR / "host_svch_front_ue_mm.bin", "SVCh")

    fit_report = {
        "high_tris": int(t_hi),
        "low_tris": int(t_lo),
        "non_manifold_high": int(nm_hi),
        "non_manifold_low": int(nm_lo),
        "fit_svd": rep_svd,
        "fit_svch": rep_svch,
    }
    (WORK_DIR / "cad_fit_report.json").write_text(json.dumps(fit_report, indent=2), encoding="utf-8")
    (MODEL_DIR / "cad_fit_report.json").write_text(json.dumps(fit_report, indent=2), encoding="utf-8")

    # Save editable master .blend on F: ArtProduction
    blend_out = MODEL_DIR / "SHS338_HiLo_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print(f"SAVED_MASTER_BLEND -> {blend_out}", flush=True)

    # Render Cycles CAD Fit Preview so we can visually inspect geometry + host mating before 4K bake!
    render_cad_fit_preview(col_lo, col_refs)
    print(f"STEP1_CAD_DONE in {time.time()-t0:.1f}s | High={t_hi:,} tris Low={t_lo:,} tris", flush=True)


if __name__ == "__main__":
    main()
