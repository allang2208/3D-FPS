"""QJB-201 V4 AAA Upgrade | HERO 1: Museum-Grade QJB-201 Folding Telescoping Stock (MacroDetails Panel E × VKT-68S R2).
Eliminates ALL blocky CAD slab feel! Key V4 upgrades over V3:
  1. 5-Tier Multi-Material Choreography:
     - Forged dark manganese-phosphate steel hinge block, knuckle barrel & toothed lower rail (MAT_PARKER_STEEL)
     - Bright machined hardened steel upper buffer guide rod, Torx T20/T15 bolts, roll pins & 8-scallop QD cup (MAT_MACHINED_STL)
     - Satin-matte charcoal PA66-GF30 structural truss chassis (MAT_NYLON_POLY) w/ plush 2.0-2.4mm 5-seg rounded fillets!
     - Darker coarser ultra-matte overmold Cheek Riser Saddle (MAT_NYLON_CHEEK) w/ G2 domed arch, sleek tapered nose & crisp rear drop!
     - Jet-black vulcanized EPDM Recoil Buttpad (MAT_EPDM_RUBBER) w/ REAL 3D SILHOUETTE wrap-around horizontal shock ribs (10 ribs on BOTH Hi & Lo!)
  2. Dense Authentic Panel E Mechanical Detailing:
     - Upper horizontal twin recessed M-LOK / cooling slots directly beneath cheek saddle!
     - Stepped contoured I-beam structural truss ribs w/ real recessed injection-mold witness circles!
     - Sleek recessed spring-loaded LOP squeeze paddle inside sculpted lower shroud w/ exposed steel pivot roll pin & 8 deep finger serrations!
     - Countersunk steel bushings surrounding QD cup & hinge pivot bolts!
     - Exact receiver trunnion lock (Y=+70.0..+336.5mm, CX=+0.80mm, ZERO gap, 100% compatible w/ all 5 custom stocks!).
"""
import sys, math
from math import cos, sin, pi, tau
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lmg201_v3_common import (
    CX, clear_scene, ensure_col, dedup_loop, cubic_bezier, rounded_loop_2d,
    make_obj, set_obj_mat_id, apply_bevel, apply_bool, make_box, make_extruded_yz,
    make_extruded_xz, make_cyl, make_lathe, make_torx_bolt_x, make_loft,
    export_collection_to_npz,
    MAT_PARKER_STEEL, MAT_MACHINED_STL, MAT_BLACK_OXIDE, MAT_CAVITY_DARK,
    MAT_NYLON_POLY, MAT_NYLON_CHEEK, MAT_POLY_VALLEY, MAT_EPDM_RUBBER,
)

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221\HighPoly")
PROD_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221\FactoryStock")
WORK_DIR.mkdir(parents=True, exist_ok=True)


def smoothstep_s(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-9, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def build_stock_assembly(col, high=True):
    """Build Panel E × VKT-68S R2 grade QJB-201 Folding Telescoping Stock at High (~95K) & Game-Low (~15K)."""
    bev_s = 5 if high else 2
    arc_s = 10 if high else 5
    cyl_s = 48 if high else 24
    c_s   = 36 if high else 18

    # =========================================================================
    # 1. FORGED STEEL TRUNNION ADAPTER & 3-KNUCKLE FOLDING HINGE (Y=70..103)
    # =========================================================================
    adapt_yz = rounded_loop_2d([
        (70.0, 57.4), (86.4, 57.4), (86.4, 12.2), (70.0, 12.2)
    ], [1.4, 2.2, 2.2, 1.4], segs=arc_s)
    ob_adp = make_extruded_yz("STK_AdapterBlock", adapt_yz, CX - 13.5, CX + 13.5,
                              mat_id=MAT_PARKER_STEEL, col=col, bevel=1.35 if high else 0.75, segs=bev_s,
                              meta={"uv_scale": 1.20, "cage": 0.45, "depth": 1.8})
    if high:
        # Twin stepped CNC side lightening pockets + beveled vertical hinge parting chamfer!
        for sx in (-1, 1):
            x0 = (CX + 11.9) if sx > 0 else (CX - 14.5)
            x1 = (CX + 14.5) if sx > 0 else (CX - 11.9)
            p_yz = rounded_loop_2d([(73.6, 51.5), (83.0, 51.5), (83.0, 17.5), (73.6, 17.5)], 2.2, segs=6)
            cut = make_extruded_yz("_ac", p_yz, x0, x1, col=col, bevel=0.7, segs=2)
            apply_bool(ob_adp, cut, op='DIFFERENCE')

    # Rear forged steel folding yoke block (Y=85.5..103.0)
    yoke_yz = rounded_loop_2d([
        (85.4, 56.6), (102.6, 56.0), (102.6, 13.2), (85.4, 12.6)
    ], [1.5, 2.4, 2.4, 1.5], segs=arc_s)
    ob_yoke = make_extruded_yz("STK_FoldingYoke", yoke_yz, CX - 12.8, CX + 12.8,
                               mat_id=MAT_PARKER_STEEL, col=col, bevel=1.25 if high else 0.70, segs=bev_s,
                               meta={"uv_scale": 1.20, "cage": 0.45, "depth": 1.8})
    if high:
        # Crisp hinge parting gap + rear stepped shoulder pocket
        cut_g = make_box("_gap", CX - 14.2, CX + 14.2, 85.4, 86.5, 11.0, 58.0, col=col)
        apply_bool(ob_yoke, cut_g, op='DIFFERENCE')
        for sx in (-1, 1):
            x0 = (CX + 11.4) if sx > 0 else (CX - 14.0)
            x1 = (CX + 14.0) if sx > 0 else (CX - 11.4)
            yc_p = rounded_loop_2d([(90.0, 52.0), (99.8, 52.0), (99.8, 17.5), (90.0, 17.5)], 2.0, segs=5)
            apply_bool(ob_yoke, make_extruded_yz("_yp", yc_p, x0, x1, col=col, bevel=0.6, segs=2), op='DIFFERENCE')

    # Right-Side (-X) Heavy 3-Knuckle Interlocking Steel Hinge Barrel + Knurled Cap & Bright Steel Shaft!
    hx, hy = CX - 13.8, 86.4
    for idx, (z0, z1, rk) in enumerate([(12.8, 24.4, 6.5), (25.1, 44.3, 7.1), (45.0, 56.6, 6.5)]):
        make_cyl(f"STK_HingeKnuckle_{idx}", (hx, hy, z0), (hx, hy, z1), rk, segs=c_s,
                 bevel=0.85 if high else 0.45, bevel_segs=bev_s, mat_id=MAT_PARKER_STEEL, col=col,
                 meta={"cyl": [2, hx, hy], "uv_scale": 1.25})
    prof_pin = [
        (10.8, 0.0), (10.8, 2.8), (11.8, 4.1), (12.8, 4.1), (13.2, 3.6),
        (56.4, 3.6), (56.8, 4.1), (57.8, 4.1), (58.6, 2.8), (58.6, 0.0)
    ]
    make_lathe("STK_HingePin", prof_pin, axis='Z', center=(hx, hy, 0.0), segs=c_s,
               mat_id=MAT_MACHINED_STL, col=col, meta={"cyl": [2, hx, hy], "uv_scale": 1.25})

    # Left-Side (+X) Protective Beveled Latch Housing + Deeply Recessed 7-Rib Steel Folding Release Button
    shroud_yz = rounded_loop_2d([
        (76.2, 45.8), (96.6, 45.8), (96.6, 24.4), (76.2, 24.4)
    ], 2.6, segs=arc_s)
    ob_shr = make_extruded_yz("STK_LatchShroud", shroud_yz, CX + 11.4, CX + 16.6,
                              mat_id=MAT_PARKER_STEEL, col=col, bevel=1.15 if high else 0.60, segs=bev_s,
                              meta={"uv_scale": 1.30})
    if high:
        pock_yz = rounded_loop_2d([(79.0, 42.8), (93.6, 42.8), (93.6, 27.4), (79.0, 27.4)], 1.8, segs=6)
        apply_bool(ob_shr, make_extruded_yz("_pock", pock_yz, CX + 14.0, CX + 18.0, col=col), op='DIFFERENCE')

    btn_yz = rounded_loop_2d([(80.0, 41.8), (92.6, 41.8), (92.6, 28.4), (80.0, 28.4)], 1.6, segs=arc_s)
    ob_btn = make_extruded_yz("STK_LatchButton", btn_yz, CX + 13.5, CX + 18.4,
                              mat_id=MAT_MACHINED_STL, col=col, bevel=0.80 if high else 0.45, segs=bev_s,
                              meta={"uv_scale": 1.40, "cage": 0.45, "depth": 1.5})
    if high:
        for k in range(7):
            gy = 81.8 + k * 1.48
            apply_bool(ob_btn, make_box("_bg", CX + 17.3, CX + 19.2, gy - 0.36, gy + 0.36, 29.2, 41.0, col=col), op='DIFFERENCE')

    # Twin recessed steel Torx T20 cross-bolts w/ bright machined bushings
    for idx, (py, pz) in enumerate([(77.5, 49.8), (77.5, 20.2)]):
        make_torx_bolt_x(f"STK_PinL_{idx}", CX + 8.0, CX + 14.0, py, pz, 2.8, col=col, high=high)
        make_torx_bolt_x(f"STK_PinR_{idx}", CX - 8.0, CX - 14.0, py, pz, 2.8, col=col, high=high)

    # =========================================================================
    # 2. TWIN PRECISION STEEL TELESCOPING GUIDE RAILS (Y=96..176)
    # =========================================================================
    # 2a. Bright Satin Hardened Steel Upper Guide Tube w/ Stepped Front Collar & Milled Indexing Flutes
    prof_rod = [
        (95.0, 0.0), (95.0, 10.6), (105.5, 10.6), (107.0, 8.5),
        (144.0, 8.5), (145.6, 10.2), (153.5, 10.2), (155.0, 8.6), (176.0, 8.6), (176.0, 0.0)
    ]
    ob_rod = make_lathe("STK_UpperGuideRod", prof_rod, axis='Y', center=(CX, 0.0, 47.0), segs=cyl_s,
                        mat_id=MAT_MACHINED_STL, col=col, meta={"cyl": [1, CX, 47.0], "uv_scale": 1.30, "cage": 0.50, "depth": 1.8})
    if high:
        # Subtle machined longitudinal side weight-relief flats along upper guide tube!
        for sx in (-1, 1):
            fx0 = (CX + 7.6) if sx > 0 else (CX - 10.0)
            fx1 = (CX + 10.0) if sx > 0 else (CX - 7.6)
            apply_bool(ob_rod, make_box("_rf", fx0, fx1, 110.0, 141.0, 44.6, 49.4, col=col, bevel=0.4, segs=2), op='DIFFERENCE')

    # 2b. Dark Parkerized Steel Lower I-Beam Position Rail + 8 Bright Machined Steel Position Teeth!
    ob_lrail = make_box("STK_LowerRailBar", CX - 5.8, CX + 5.8, 95.5, 174.0, 19.0, 28.0,
                        mat_id=MAT_PARKER_STEEL, col=col, bevel=0.85 if high else 0.45, segs=bev_s,
                        meta={"uv_scale": 1.30, "cage": 0.50, "depth": 2.2})
    if high:
        for sx in (-1, 1):
            x0 = (CX + 3.8) if sx > 0 else (CX - 6.8)
            x1 = (CX + 6.8) if sx > 0 else (CX - 3.8)
            apply_bool(ob_lrail, make_box("_ib", x0, x1, 101.5, 152.5, 21.2, 25.8, col=col, bevel=0.5, segs=2), op='DIFFERENCE')

    for k in range(8):
        ty = 104.5 + k * 7.6
        make_box(f"STK_RailTooth_{k:02d}", CX - 4.5, CX + 4.5, ty - 2.15, ty + 2.15, 14.5, 20.4,
                 mat_id=MAT_MACHINED_STL, col=col, bevel=0.50 if high else 0.25, segs=2,
                 meta={"uv_scale": 1.15})

    # =========================================================================
    # 3. SCULPTED FRONT CLAMP HOUSING COLLAR (Y=145..192, Z=5..54) — Flowing Bezier Front!
    # =========================================================================
    col_pts = (
        [(145.5, 52.5), (192.0, 52.5), (192.0, 10.5)]
        + cubic_bezier((192.0, 10.5), (176.0, 3.5), (160.0, 4.5), (149.0, 10.5), n=10, include_end=True)
        + [(145.5, 19.0)]
    )
    collar_yz = rounded_loop_2d(col_pts, [4.2, 2.5, 3.0] + [0.0] * 11 + [4.0], segs=arc_s)
    ob_col = make_extruded_yz("STK_FrontCollar", collar_yz, CX - 14.2, CX + 14.2,
                              mat_id=MAT_NYLON_POLY, col=col, bevel=2.1 if high else 1.15, segs=bev_s,
                              meta={"uv_scale": 1.25, "cage": 0.65, "depth": 2.4})
    if high:
        # Molded recessed side grip panel w/ 5 crisp vertical tactile flutes & bevel border!
        for sx in (-1, 1):
            x0 = (CX + 12.2) if sx > 0 else (CX - 15.5)
            x1 = (CX + 15.5) if sx > 0 else (CX - 12.2)
            p_yz = rounded_loop_2d([(152.5, 39.5), (180.5, 39.5), (180.5, 15.5), (155.0, 13.5)], 3.0, segs=6)
            apply_bool(ob_col, make_extruded_yz("_cc", p_yz, x0, x1, col=col, bevel=0.7, segs=2), op='DIFFERENCE')
            for fk in range(5):
                fy = 156.0 + fk * 4.9
                fcut = make_box("_cf", (CX + 11.2) if sx > 0 else (CX - 13.2), (CX + 13.2) if sx > 0 else (CX - 11.2),
                                fy - 1.05, fy + 1.05, 17.5, 37.0, col=col, bevel=0.35, segs=2)
                apply_bool(ob_col, fcut, op='DIFFERENCE')

    # Recessed machined steel front-collar clamp bolts + roll pin
    for idx, (by, bz) in enumerate([(154.0, 44.8), (163.5, 14.8)]):
        make_torx_bolt_x(f"STK_ColBoltL_{idx}", CX + 8.0, CX + 14.4, by, bz, 2.85, col=col, high=high)
        make_torx_bolt_x(f"STK_ColBoltR_{idx}", CX - 8.0, CX - 14.4, by, bz, 2.85, col=col, high=high)

    # =========================================================================
    # 4. PLUSH-FILLETED MULTI-LAYER TRUSS CHASSIS (Y=158..314, Z=-73..+46) — Panel E Signature!
    # =========================================================================
    outer_pts = (
        [(160.0, 47.0), (313.5, 47.0), (313.5, -73.0), (285.0, -73.0)]
        + cubic_bezier((285.0, -73.0), (244.0, -50.0), (206.0, -21.0), (163.0, 6.0), n=16, include_end=True)
        + [(160.0, 16.5)]
    )
    outer_sm = rounded_loop_2d(outer_pts, [3.2, 2.8, 5.5, 7.0] + [0.0] * 17 + [4.5], segs=arc_s)
    ob_frame = make_extruded_yz("STK_MainChassis", outer_sm, CX - 13.2, CX + 13.2,
                                mat_id=MAT_NYLON_POLY, col=col, bevel=2.3 if high else 1.25, segs=bev_s,
                                meta={"uv_scale": 1.30, "axis_snap": 0, "cage": 1.30, "depth": 3.6})

    # 4a. TRUE Through-Hole Sleek Angled Trapezoidal Truss Cutout (generous R=8.5mm plush corners!)
    win_pts = rounded_loop_2d([
        (192.0,  21.5),
        (276.0,  21.5),
        (276.0, -48.0),
        (262.0, -48.0),
        (192.0,   1.5),
    ], [8.5, 8.5, 8.5, 7.5, 8.5], segs=arc_s)
    apply_bool(ob_frame, make_extruded_yz("_win_cut", win_pts, CX - 17.0, CX + 17.0, col=col), op='DIFFERENCE')

    # 4b. TRUE Through-Hole Rear Stadium Pill Web-Sling Slot (Y=290..301, Z=-46..-9)
    sling_pts = rounded_loop_2d([
        (290.2, -9.0), (300.6, -9.0), (300.6, -47.0), (290.2, -47.0)
    ], 4.8, segs=arc_s)
    apply_bool(ob_frame, make_extruded_yz("_sling_cut", sling_pts, CX - 17.0, CX + 17.0, col=col), op='DIFFERENCE')

    # 4c. HIGH-POLY SCULPTED MULTI-LAYER ARCHITECTURAL POCKETS (Panel E Signature Details!)
    if high:
        apply_bevel(ob_frame, 1.55, segs=4, angle_deg=34.0)

        for sx in (-1, 1):
            x_in_s = (CX + 10.2) if sx > 0 else (CX - 15.8)
            x_out_s = (CX + 15.8) if sx > 0 else (CX - 10.2)
            x_in_d = (CX + 8.8) if sx > 0 else (CX - 15.8)
            x_out_d = (CX + 15.8) if sx > 0 else (CX - 8.8)

            # Detail 1: Twin crisp horizontal M-LOK / Panel E relief slots directly below cheek riser!
            for s_y0, s_y1 in ((188.0, 232.0), (239.0, 281.0)):
                mlok_yz = rounded_loop_2d([(s_y0, 32.8), (s_y1, 32.8), (s_y1, 26.2), (s_y0, 26.2)], 2.8, segs=6)
                apply_bool(ob_frame, make_extruded_yz("_mlok", mlok_yz, x_in_d, x_out_d, col=col, bevel=0.75, segs=3), op='DIFFERENCE')

            # Detail 2: Deep stepped I-beam lightening channel hugging the entire angled lower diagonal strut!
            p_bot = rounded_loop_2d([
                (185.0, -4.5), (271.5, -56.5), (275.5, -64.5), (179.0, -11.0)
            ], 2.6, segs=6)
            apply_bool(ob_frame, make_extruded_yz("_pb", p_bot, x_in_s, x_out_s, col=col, bevel=0.70, segs=3), op='DIFFERENCE')

            # Detail 3: Subtle authentic circular injection-mold ejector-pin witness pockets inside diagonal channel!
            for ej_y, ej_z in ((204.0, -21.0), (234.0, -39.0), (260.0, -55.0)):
                ej = make_cyl("_ej", (CX + sx * 9.6, ej_y, ej_z), (CX + sx * 12.0, ej_y, ej_z), 1.85, segs=18, col=col)
                apply_bool(ob_frame, ej, op='DIFFERENCE')

            # Detail 4: Sculpted recessed bezel surround around the vertical rear sling slot!
            p_sl = rounded_loop_2d([
                (285.2, -4.0), (305.4, -4.0), (305.4, -52.0), (285.2, -52.0)
            ], 5.5, segs=6)
            apply_bool(ob_frame, make_extruded_yz("_ps", p_sl, (CX + 11.4) if sx > 0 else (CX - 15.8),
                                                  (CX + 15.8) if sx > 0 else (CX - 11.4), col=col, bevel=0.65, segs=2), op='DIFFERENCE')

            # Detail 5: Recessed rear upper structural pocket between sling bezel & cheek crown!
            p_ru = rounded_loop_2d([(285.5, 34.5), (306.5, 34.5), (306.5, 3.0), (285.5, 3.0)], 3.2, segs=6)
            apply_bool(ob_frame, make_extruded_yz("_pru", p_ru, (CX + 11.5) if sx > 0 else (CX - 15.8),
                                                  (CX + 15.8) if sx > 0 else (CX - 11.5), col=col, bevel=0.6, segs=2), op='DIFFERENCE')

    # 4d. Sculpted Internal Diagonal Truss Strut + Protective LOP Squeeze Lever (Panel E!)
    brace_pts = rounded_loop_2d([
        (228.0, -23.5), (279.0, 17.5), (279.0, 6.5), (242.5, -33.0)
    ], 3.2, segs=arc_s)
    ob_br = make_extruded_yz("STK_InnerTrussBrace", brace_pts, CX - 9.0, CX + 9.0,
                             mat_id=MAT_NYLON_POLY, col=col, bevel=1.55 if high else 0.75, segs=bev_s,
                             meta={"uv_scale": 1.20})
    if high:
        # Molded side stiffening rib channel along inner brace
        for sx in (-1, 1):
            bx0 = (CX + 7.2) if sx > 0 else (CX - 11.0)
            bx1 = (CX + 11.0) if sx > 0 else (CX - 7.2)
            bp = rounded_loop_2d([(238.0, -21.0), (273.0, 11.0), (273.0, 7.0), (242.0, -25.0)], 1.2, segs=4)
            apply_bool(ob_br, make_extruded_yz("_bc", bp, bx0, bx1, col=col), op='DIFFERENCE')

    # Ergonomic Recessed LOP Squeeze Adjustment Lever (darker MAT_NYLON_CHEEK for crisp mechanical contrast!)
    lop_pts = rounded_loop_2d([
        (187.5, 24.0), (253.5, 24.0), (253.5, 13.5), (206.5, -4.5), (187.5, 4.5)
    ], [2.8, 2.8, 3.6, 4.2, 2.8], segs=arc_s)
    ob_lop = make_extruded_yz("STK_LOP_Paddle", lop_pts, CX - 8.4, CX + 8.4,
                              mat_id=MAT_NYLON_CHEEK, col=col, bevel=1.25 if high else 0.70, segs=bev_s,
                              meta={"uv_scale": 1.30, "cage": 0.55, "depth": 2.0})
    if high:
        for k in range(8):
            t = (k + 0.5) / 8.0
            sy = 204.0 + t * 44.0
            sz = -3.2 + t * 16.8
            gc = make_box("_lg", CX - 9.4, CX + 9.4, sy - 1.15, sy + 1.15, sz - 2.2, sz + 2.2, col=col)
            gc.rotation_euler = (-0.37, 0.0, 0.0)
            apply_bool(ob_lop, gc, op='DIFFERENCE')

    # Machined Steel Pivot Roll Pin + Countersunk Torx T15 Hardware Bolts (in machined steel bosses!)
    for idx, (py, pz) in enumerate([(192.5, 17.5), (295.0, -61.5), (270.0, 35.0)]):
        make_torx_bolt_x(f"STK_FrameTorxL_{idx}", CX + 6.0, CX + 13.6, py, pz, 2.8, col=col, high=high)
        make_torx_bolt_x(f"STK_FrameTorxR_{idx}", CX - 6.0, CX - 13.6, py, pz, 2.8, col=col, high=high)

    # 4e. Dual Flush 8-Scallop Anti-Rotation Stainless QD Sling Cups w/ Dark Steel Bushing Rings!
    qdy, qdz = 295.5, 19.5
    for s_tag, sx in (("Port", 1.0), ("Stbd", -1.0)):
        x_in = CX + sx * 6.5
        x_out = CX + sx * 14.1
        # Outer dark anodized steel bushing flange ring (multi-tone hardware layering!)
        prof_bsh = [
            (x_out - sx * 3.2, 6.4), (x_out - sx * 3.2, 8.3), (x_out - sx * 0.9, 8.3),
            (x_out - sx * 0.3, 7.6), (x_out - sx * 0.3, 6.4)
        ]
        make_lathe(f"STK_QDBushing_{s_tag}", prof_bsh, axis='X', center=(0.0, qdy, qdz), segs=c_s,
                   mat_id=MAT_PARKER_STEEL, col=col, meta={"cyl": [0, qdy, qdz], "uv_scale": 1.35})
        # Inner bright machined stainless 8-scallop QD swivel socket cup (proud specular chamfer ring!)
        prof_qd = [
            (x_in, 0.0), (x_in, 6.6), (x_out - sx * 0.5, 6.6),
            (x_out + sx * 0.25, 6.1), (x_out + sx * 0.25, 4.75), (x_out - sx * 4.0, 4.75), (x_out - sx * 4.0, 0.0)
        ]
        ob_qd = make_lathe(f"STK_QDCup_{s_tag}", prof_qd, axis='X', center=(0.0, qdy, qdz), segs=c_s,
                           mat_id=MAT_MACHINED_STL, col=col, meta={"cyl": [0, qdy, qdz], "uv_scale": 1.40})
        if high:
            # 8 crisp internal anti-rotation ball-detent scallop cuts!
            for k in range(8):
                a = math.radians(k * 45 + 22.5)
                sc = make_cyl("_sc", (x_out - sx * 3.4, qdy + cos(a) * 5.05, qdz + sin(a) * 5.05),
                              (x_out + sx * 0.6, qdy + cos(a) * 5.05, qdz + sin(a) * 5.05), 0.85, segs=12, col=col)
                apply_bool(ob_qd, sc, op='DIFFERENCE')
        make_cyl(f"STK_QDBack_{s_tag}", (x_out - sx * 4.5, qdy, qdz), (x_out - sx * 3.8, qdy, qdz), 4.6,
                 segs=16, mat_id=MAT_BLACK_OXIDE, col=col, meta={"uv_scale": 0.6})

    # =========================================================================
    # 5. SCULPTED G2-SMOOTH OVERHANGING CHEEK RISER SADDLE (MAT_NYLON_CHEEK — Two-Tone Contrast!)
    #    Sleek tapered nose, plush superellipse domed crown, crisp sculpted lower skirt & rear step!
    # =========================================================================
    n_chk = 52 if high else 28
    chk_stations = [
        (149.0, 41.0, 52.8,  7.2, 12.6, 12.6),  # sleek tapered nose
        (156.0, 38.0, 57.6,  8.8, 14.8, 14.6),  # S-curve climb
        (168.0, 35.8, 61.8, 10.6, 16.4, 15.8),  # front cheek crest
        (192.0, 35.2, 63.0, 11.4, 17.0, 16.2),  # full comb arch
        (232.0, 35.0, 63.0, 11.4, 17.0, 16.2),  # mid cheek rest
        (272.0, 35.2, 62.4, 11.0, 16.6, 15.8),  # rear cheek rest
        (296.0, 35.8, 61.0, 10.2, 15.8, 15.2),  # rear taper
        (306.5, 37.0, 58.6,  9.0, 14.6, 14.2),  # crisp rear bevel step into buttpad crown!
        (311.5, 39.2, 55.2,  7.6, 13.2, 13.0),  # flush mate into backing flange
    ]
    chk_rings = []
    for y_s, zb, zt, wt, wm, wb in chk_stations:
        zc = 0.5 * (zb + zt)
        rz = 0.5 * (zt - zb)
        ring = []
        for i in range(n_chk):
            a = i * tau / n_chk
            ca, sa = cos(a), sin(a)
            tv = 0.5 * (sa + 1.0)
            if tv < 0.25:
                u = tv / 0.25
                hw = wb * (0.92 + 0.08 * u)
            elif tv < 0.54:
                u = (tv - 0.25) / 0.29
                hw = wb + (wm - wb) * u
            else:
                u = (tv - 0.54) / 0.46
                hw = wm * (1.0 - u ** 1.8) + wt * (u ** 1.8)
            # Crisp Panel E twin longitudinal architectural crease step on cheek flanks!
            env_y = smoothstep_s(160.0, 172.0, y_s) * (1.0 - smoothstep_s(292.0, 304.0, y_s))
            step_in = (1.15 * math.exp(-((tv - 0.30) / 0.055) ** 2)
                       + 0.45 * math.exp(-((tv - 0.52) / 0.055) ** 2)) * env_y
            sx = math.copysign(abs(ca) ** 0.70, ca)
            sz = math.copysign(abs(sa) ** 0.86, sa)
            ring.append((CX + sx * (hw - step_in), y_s, zc + sz * rz))
        chk_rings.append(ring)

    make_loft("STK_CheekRiser", chk_rings, cap_start=True, cap_end=True,
              mat_id=MAT_NYLON_CHEEK, col=col,
              meta={"cyl": [1, CX, 48.0], "uv_scale": 1.35, "cage": 0.90, "depth": 2.4})

    # =========================================================================
    # 6. STEPPED BACKING FLANGE + REAL 3D WRAP-RIBBED EPDM RUBBER BUTTPAD (Y=309..337)
    #    Panel E × VKT-68S Signature: REAL 3D sculpted side/rear rubber shock ribs on BOTH Hi & Lo!
    # =========================================================================
    flg_pts = rounded_loop_2d([
        (309.0, 60.2), (316.8, 60.2), (316.8, -73.4), (309.0, -73.4)
    ], 2.5, segs=arc_s)
    make_extruded_yz("STK_ButtpadFlange", flg_pts, CX - 14.0, CX + 14.0,
                     mat_id=MAT_PARKER_STEEL, col=col, bevel=1.25 if high else 0.65, segs=bev_s,
                     meta={"uv_scale": 1.20})

    # Thick ergonomic curved jet-black EPDM rubber recoil pad (Y=315.8..337.0)
    pad_pts = (
        [(315.8, 61.0), (332.5, 58.8)]
        + cubic_bezier((332.5, 58.8), (337.5, 34.0), (331.2, -10.0), (336.8, -52.0), n=14, include_end=True)
        + [(332.0, -74.0), (315.8, -73.8)]
    )
    pad_sm = rounded_loop_2d(pad_pts, [2.0, 6.2] + [0.0] * 15 + [6.2, 2.0], segs=arc_s)
    ob_pad = make_extruded_yz("STK_RubberButtpad", pad_sm, CX - 15.2, CX + 15.2,
                              mat_id=MAT_EPDM_RUBBER, col=col, bevel=2.6 if high else 1.4, segs=bev_s,
                              meta={"uv_scale": 1.35, "axis_snap": 0, "cage": 1.20, "depth": 3.8})

    # Carve 10 REAL 3D wrap-around horizontal rubber shock-absorbing rib grooves on BOTH High & Low so silhouette pops!
    for k in range(10):
        tz = -60.0 + k * 12.2
        # Rear-to-side wrap groove (deeper on High, crisp clean silhouette step on Low!)
        y_start = 323.5 if high else 326.0
        g_h = 1.65 if high else 1.45
        tcut = make_box("_tr", CX - 16.6, CX + 16.6, y_start, 340.0, tz - g_h, tz + g_h, col=col,
                        bevel=0.45 if high else 0.0, segs=2 if high else 1)
        apply_bool(ob_pad, tcut, op='DIFFERENCE')

    if high:
        # 6 deep sculpted side honeycomb compression pockets between ribs (Panel E!)
        for k in range(6):
            rz = -54.0 + k * 19.5
            for sx in (-1, 1):
                x0 = (CX + 12.8) if sx > 0 else (CX - 17.2)
                x1 = (CX + 17.2) if sx > 0 else (CX - 12.8)
                slot_yz = rounded_loop_2d([(318.5, rz + 3.0), (326.5, rz + 3.0), (326.5, rz - 3.0), (318.5, rz - 3.0)], 1.4, segs=4)
                apply_bool(ob_pad, make_extruded_yz("_ps", slot_yz, x0, x1, col=col), op='DIFFERENCE')
        # Central vertical split channel down rear shoulder tread face
        apply_bool(ob_pad, make_box("_vc", CX - 1.5, CX + 1.5, 331.0, 340.0, -68.0, 55.0, col=col), op='DIFFERENCE')
        # 2 deeply countersunk rear buttpad screw bores
        for sc_z in (38.0, -48.0):
            apply_bool(ob_pad, make_cyl("_hs", (CX, 324.0, sc_z), (CX, 340.0, sc_z), 3.2, segs=24, col=col), op='DIFFERENCE')

    for idx, sc_z in enumerate((38.0, -48.0)):
        make_cyl(f"STK_PadScrew_{idx}", (CX, 323.0, sc_z), (CX, 330.0, sc_z), 2.5, segs=18,
                 mat_id=MAT_MACHINED_STL, col=col, meta={"uv_scale": 0.85})


def main():
    clear_scene()
    col_hi = ensure_col("Stock_High")
    col_lo = ensure_col("Stock_Low")

    print("Building QJB-201 V4 AAA FactoryStock HIGH-POLY...", flush=True)
    build_stock_assembly(col_hi, high=True)
    print("Building QJB-201 V4 AAA FactoryStock LOW-POLY...", flush=True)
    build_stock_assembly(col_lo, high=False)

    hi_tris = export_collection_to_npz(col_hi, WORK_DIR / "high.npz", WORK_DIR / "high.json")
    lo_tris = export_collection_to_npz(col_lo, WORK_DIR / "low.npz",  WORK_DIR / "low.json")

    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_DIR / "QJB201_V3_FactoryStock_HiLo.blend"))
    print(f"HERO_STOCK_V4_BUILD_OK: High={hi_tris:,} tris | Low={lo_tris:,} tris", flush=True)


if __name__ == "__main__":
    main()
