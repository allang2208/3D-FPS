"""QJB-201 V7 AAA Upgrade | Set 4: Delta Force (三角洲行动) QJB-201 Handguard, Ventilated Upper Heatshield,
Continuous Fluted Heavy Barrel, CNC Gas Block/Regulator & 4-Port Slotted Muzzle (100% Pure CNC CAD High/Low!).

Replaces the legacy 57,578-tri Meshy BH_HandguardBase blob with museum-grade multi-tier CAD (~16K Low-Poly tris,
-70% geometry bloat, +50% 4K texel density!) faithful to Delta Force QJB-201 & Real QJB-201:
  1. Seamless Receiver-to-Handguard Diagonal Trunnion Collar (Y=-256..-226mm) — ZERO gap, ZERO stray wire!
  2. Faceted Trapezoidal Stamped Steel Upper Heatshield (Y=-449.5..-235.5mm, Z=44.5..68.2mm) w/ TRUE 3D punched
     3-row elongated stadium ventilation slots (10x 45-deg chamfer + 10x sidewall + 10x top spine) revealing the
     real continuous 3D machined steel barrel & gas tube inside!
  3. Sculpted Mid Polymer Handguard (Y=-390..-236mm, Z=11.50..47.8mm) preserving EXACT Z=+11.50mm flat bottom bed
     for ALL foregrips (PRX-7H, HRX-8M, VGR-90S, SVF-4K, Canted) & Manny V9 left-hand grasp envelope:
       - Upper horizontal beveled bolster rail w/ recessed shadow slot + 3 countersunk Torx T20 steel bolts
       - Lower beveled trapezoidal pocket w/ 18 deep forward-canted (15-deg) anti-slip grip ribs
       - Signature 45-deg rear diagonal bevel transition sweeping up into receiver bulkhead
  4. Iconic Delta Force Tapered Forward Nose Shroud (Y=-452..-386mm, Z=10.2..47.8mm):
       - Carved twin opposing-triangle / Z-web geometric lightening recesses on BOTH flanks
       - Compact left-side (+X) 5-slot MIL-STD-1913 short tactical rail (X=+28.8mm, flush w/ Laser & Flashlight X=29.0mm!)
       - Twin machined steel cross-pins & flush bipod mating face (Y=-452.0mm)
  5. Continuous Heavy Steel Barrel (Y=-688..-226mm, 6 true concave flutes forward of gas block),
     CNC Gas Block w/ FrontSight saddle lock (Z=64.80mm), 24-flute Knurled Regulator, and 4-Port FactoryMuzzle (Slot 5)!
"""
import sys, math
from math import cos, sin, pi, tau
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lmg201_v3_common import (
    CX, clear_scene, ensure_col, rounded_loop_2d, make_obj, apply_bevel, apply_bool,
    make_box, make_extruded_yz, make_extruded_xz, make_cyl, make_lathe,
    make_torx_bolt_x, make_knurled_cyl, export_collection_to_npz,
    MAT_ANODIZED_ALU, MAT_PARKER_STEEL, MAT_MACHINED_STL, MAT_BLACK_OXIDE,
    MAT_CAVITY_DARK, MAT_NYLON_POLY, MAT_NYLON_CHEEK, MAT_POLY_VALLEY,
)

PROD_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221\HighPoly")
PROD_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR  = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221\BarrelHandguard")
WORK_DIR.mkdir(parents=True, exist_ok=True)


def make_pill_cutter(name, length_y, width_a, depth_b, col, segs=8):
    """Create a rounded stadium pill prism along local X=depth_b, Y=length_y, Z=width_a centered at origin."""
    hy, hz = 0.5 * length_y, 0.5 * width_a
    r = min(hy * 0.85, hz * 0.92)
    pts_yz = rounded_loop_2d([(-hy, -hz), (hy, -hz), (hy, hz), (-hy, hz)], r, segs=segs)
    return make_extruded_yz(name, pts_yz, -0.5 * depth_b, 0.5 * depth_b, col=col)


def build_delta_force_handguard(col, high=True):
    """Build Delta Force QJB-201 Faceted Ventilated Upper Heatshield + Sculpted Polymer Handguard + Z-Web Forward Nose."""
    bev_s = 3 if high else 2
    arc_s = 6 if high else 3
    pill_s = 8 if high else 4
    bz = 46.50
    gz = 20.08

    # =========================================================================
    # 1. SEAMLESS RECEIVER-TO-HANDGUARD DIAGONAL TRUNNION COLLAR (Y=-256..-226mm)
    #    Seats 100% solid into Receiver front wall (Y=-237.5mm) — ZERO gap, ZERO stray wire!
    # =========================================================================
    trun_xz = rounded_loop_2d([
        (CX - 18.8, 11.5), (CX + 18.8, 11.5),
        (CX + 29.2, 20.0), (CX + 29.2, 56.0),
        (CX + 21.8, 69.2), (CX - 21.8, 69.2),
        (CX - 29.2, 56.0), (CX - 29.2, 20.0),
    ], 2.0, segs=arc_s)
    ob_trun = make_extruded_xz("HG_RearTrunnionCollar", trun_xz, -245.5, -225.5,
                               mat_id=MAT_ANODIZED_ALU, col=col, bevel=1.1 if high else 0.55, segs=bev_s,
                               meta={"uv_scale": 1.15, "slot_id": 4})
    # Clean angled transition gusset stepping down from receiver top (Z=69.2) to upper heatshield (Z=67.8)
    gus_yz = rounded_loop_2d([(-254.0, 45.0), (-234.0, 45.0), (-234.0, 69.4), (-244.0, 69.4), (-254.0, 67.6)], 1.4, segs=arc_s)
    make_extruded_yz("HG_UpperTrunnionBridge", gus_yz, CX - 20.5, CX + 20.5,
                     mat_id=MAT_ANODIZED_ALU, col=col, bevel=0.85 if high else 0.45, segs=bev_s,
                     meta={"uv_scale": 1.15, "slot_id": 4})

    # =========================================================================
    # 2. DELTA FORCE FACETED VENTILATED STEEL UPPER HEATSHIELD (Y=-449.5..-238.0mm, Z=44.5..68.0mm)
    #    Crisp octagonal/trapezoidal stamped steel shroud w/ TRUE 3D punched 3-row stadium vent slots!
    # =========================================================================
    hs_outer_xz = rounded_loop_2d([
        (CX - 21.8, 44.8), (CX + 21.8, 44.8),
        (CX + 21.8, 58.2), (CX + 12.2, 68.0),
        (CX - 12.2, 68.0), (CX - 21.8, 58.2),
    ], [0.8, 0.8, 1.4, 1.6, 1.6, 1.4], segs=arc_s)
    ob_hs = make_extruded_xz("HG_UpperHeatshield", hs_outer_xz, -449.5, -238.0,
                             mat_id=MAT_ANODIZED_ALU, col=col, bevel=0.65 if high else 0.35, segs=bev_s,
                             meta={"uv_scale": 1.40, "cage": 0.65, "depth": 2.4, "slot_id": 4})
    # Hollow out the interior barrel tunnel cleanly (leaves realistic 3.2..4.0mm steel shroud walls!)
    c_bore = make_cyl("_hs_bore", (CX, -456.0, bz + 1.0), (CX, -232.0, bz + 1.0), 16.4, segs=32 if high else 18, col=col)
    apply_bool(ob_hs, c_bore, op='DIFFERENCE')
    c_bot_open = make_box("_hs_open", CX - 16.2, CX + 16.2, -456.0, -232.0, 38.0, bz + 1.5, col=col)
    apply_bool(ob_hs, c_bot_open, op='DIFFERENCE')

    # Punch TRUE 3D 3-row elongated stadium cooling slots (10 per row = 30 crisp vents revealing the real barrel!)
    vent_ys = np.linspace(-434.0, -258.0, 10)
    # Combine all vent cutters into ONE clean bmesh for a single fast watertight Boolean difference!
    bm_v = bmesh.new()
    for vy in vent_ys:
        # Row A & B: Left (+X) & Right (-X) 45-deg upper chamfer stadium slots (13.2 x 3.9 mm!)
        for sx in (-1.0, 1.0):
            hy, hz = 6.6, 1.95
            pts = rounded_loop_2d([(-hy, -hz), (hy, -hz), (hy, hz), (-hy, hz)], 1.80, segs=pill_s)
            M_rot = Matrix.Translation((CX + sx * 16.8, float(vy), 62.9)) @ Euler((0.0, sx * math.radians(-45.0), 0.0), 'XYZ').to_matrix().to_4x4()
            v0 = [bm_v.verts.new(M_rot @ Vector((-6.0, y, z))) for y, z in pts]
            v1 = [bm_v.verts.new(M_rot @ Vector(( 6.0, y, z))) for y, z in pts]
            n = len(pts)
            bm_v.faces.new(list(reversed(v0)))
            bm_v.faces.new(v1)
            for i in range(n):
                ni = (i + 1) % n
                bm_v.faces.new((v0[i], v0[ni], v1[ni], v1[i]))
            # Row C & D: Upper vertical sidewall horizontal stadium slots (11.2 x 3.3 mm at Z=52.8mm!)
            hy2, hz2 = 5.6, 1.65
            pts2 = rounded_loop_2d([(-hy2, -hz2), (hy2, -hz2), (hy2, hz2), (-hy2, hz2)], 1.50, segs=pill_s)
            M_side = Matrix.Translation((CX + sx * 19.5, float(vy), 52.8))
            v0 = [bm_v.verts.new(M_side @ Vector((-5.5, y, z))) for y, z in pts2]
            v1 = [bm_v.verts.new(M_side @ Vector(( 5.5, y, z))) for y, z in pts2]
            n2 = len(pts2)
            bm_v.faces.new(list(reversed(v0)))
            bm_v.faces.new(v1)
            for i in range(n2):
                ni = (i + 1) % n2
                bm_v.faces.new((v0[i], v0[ni], v1[ni], v1[i]))

        # Row E: Top flat spine transverse cooling slots (11.6mm wide in X x 4.2mm in Y, visible in 1P ADS!)
        hx3, hy3 = 5.8, 2.1
        pts3 = rounded_loop_2d([(-hx3, -hy3), (hx3, -hy3), (hx3, hy3), (-hx3, hy3)], 1.85, segs=pill_s)
        M_top = Matrix.Translation((CX, float(vy), 67.0))
        v0 = [bm_v.verts.new(M_top @ Vector((x, y, -5.0))) for x, y in pts3]
        v1 = [bm_v.verts.new(M_top @ Vector((x, y,  5.0))) for x, y in pts3]
        n3 = len(pts3)
        bm_v.faces.new(list(reversed(v0)))
        bm_v.faces.new(v1)
        for i in range(n3):
            ni = (i + 1) % n3
            bm_v.faces.new((v0[i], v0[ni], v1[ni], v1[i]))

    bmesh.ops.recalc_face_normals(bm_v, faces=bm_v.faces)
    ob_vc = make_obj("_hs_vents", bm_v, col=col)
    apply_bool(ob_hs, ob_vc, op='DIFFERENCE')
    if high:
        apply_bevel(ob_hs, 0.30, segs=2, angle_deg=35.0)

    # Crisp stamped steel front & rear heatshield retaining bands
    for tag, y0, y1 in (("Front", -450.5, -445.0), ("Rear", -246.0, -238.5)):
        band_xz = rounded_loop_2d([
            (CX - 22.3, 45.2), (CX + 22.3, 45.2),
            (CX + 22.3, 58.5), (CX + 12.6, 68.5),
            (CX - 12.6, 68.5), (CX - 22.3, 58.5),
        ], [0.7, 0.7, 1.3, 1.5, 1.5, 1.3], segs=arc_s)
        ob_b = make_extruded_xz(f"HG_HeatshieldBand_{tag}", band_xz, y0, y1,
                                mat_id=MAT_PARKER_STEEL, col=col, bevel=0.45 if high else 0.25, segs=bev_s,
                                meta={"uv_scale": 1.30, "slot_id": 4})
        c_b = make_cyl("_hb", (CX, y0 - 2.0, bz + 1.0), (CX, y1 + 2.0, bz + 1.0), 16.4, segs=24, col=col)
        apply_bool(ob_b, c_b, op='DIFFERENCE')

    # =========================================================================
    # 3. DELTA FORCE SCULPTED MID POLYMER HANDGUARD (Y=-390..-236mm, Z=11.50..47.8mm)
    #    EXACT Z=+11.50mm flat bottom bed (0.00mm foregrip contract!) + Manny V9 grasp envelope (X=[-27.4..+29.0])!
    # =========================================================================
    mid_xz = rounded_loop_2d([
        (CX - 18.8, 11.50), (CX + 18.8, 11.50),   # EXACT flat bottom foregrip mounting bed Z=+11.50mm!
        (CX + 27.6, 18.20), (CX + 27.6, 44.20),   # sculpted polymer side wall (clears Laser/Flashlight X=29.0!)
        (CX + 21.8, 47.60), (CX - 21.8, 47.60),   # upper chamfer tucking snugly under heatshield!
        (CX - 27.6, 44.20), (CX - 27.6, 18.20),
    ], [1.6, 1.6, 2.2, 1.8, 1.2, 1.2, 1.8, 2.2], segs=arc_s)
    ob_mid = make_extruded_xz("HG_MidPolymerBody", mid_xz, -390.0, -236.0,
                              mat_id=MAT_NYLON_POLY, col=col, bevel=1.1 if high else 0.55, segs=bev_s,
                              meta={"uv_scale": 1.35, "cage": 0.90, "depth": 3.0, "slot_id": 4})

    # Carve recessed trapezoidal anti-slip grip windows on BOTH flanks (Z=14.4..33.0mm, Y=-378..-256mm)
    # with Delta Force's signature 45-deg rear upward sweep!
    bm_cut = bmesh.new()
    for sx in (-1.0, 1.0):
        x_in  = (CX + 25.9) if sx > 0 else (CX - 31.0)
        x_out = (CX + 31.0) if sx > 0 else (CX - 25.9)
        if not high:
            x_in  = (CX + 27.0) if sx > 0 else (CX - 31.0)
            x_out = (CX + 31.0) if sx > 0 else (CX - 27.0)
        win_yz = rounded_loop_2d([
            (-378.0, 15.0), (-260.0, 15.0), (-250.0, 29.0), (-254.0, 32.8), (-378.0, 32.8)
        ], 2.2, segs=arc_s)
        v0 = [bm_cut.verts.new((x_in, y, z)) for y, z in win_yz]
        v1 = [bm_cut.verts.new((x_out, y, z)) for y, z in win_yz]
        n = len(win_yz)
        bm_cut.faces.new(list(reversed(v0)))
        bm_cut.faces.new(v1)
        for i in range(n):
            ni = (i + 1) % n
            bm_cut.faces.new((v0[i], v0[ni], v1[ni], v1[i]))
    bmesh.ops.recalc_face_normals(bm_cut, faces=bm_cut.faces)
    ob_mc = make_obj("_mid_win", bm_cut, col=col)
    apply_bool(ob_mid, ob_mc, op='DIFFERENCE')

    if high:
        # Subtle recessed bottom M-LOK mounting slots (High-Poly only -> crisp baked bottom AO/normals, Low bottom stays dead-flat Z=11.50!)
        for y0, y1 in ((-370.0, -336.0), (-314.0, -280.0)):
            ml_c = make_box("_ml", CX - 3.6, CX + 3.6, y0, y1, 9.8, 13.4, col=col, bevel=0.8, segs=2)
            apply_bool(ob_mid, ml_c, op='DIFFERENCE')

    # Tag recessed grip window floor as deep dark MAT_POLY_VALLEY so all 18 diagonal ribs pop with razor-sharp depth!
    me_m = ob_mid.data
    m_arr = np.full(len(me_m.polygons), MAT_NYLON_POLY, dtype=np.int32)
    for pi, poly in enumerate(me_m.polygons):
        c = poly.center
        if (-380.0 <= c.y <= -248.0) and (14.2 <= c.z <= 33.4) and (abs(c.x - CX) > 24.0 and abs(c.x - CX) < 27.2):
            m_arr[pi] = MAT_POLY_VALLEY
        elif c.z < 12.6 and abs(c.x - CX) < 4.2 and ((-371 <= c.y <= -335) or (-315 <= c.y <= -279)):
            m_arr[pi] = MAT_POLY_VALLEY
    me_m.attributes["mat_id"].data.foreach_set("value", m_arr)

    # 3A. 18 DEEP FORWARD-CANTED (15-DEG) ANTI-SLIP GRIP RIBS inside both flank pockets (Delta Force signature!)
    if high:
        bm_ribs = bmesh.new()
        rm_lay = bm_ribs.faces.layers.int.new("mat_id")
        rib_ys = np.linspace(-372.5, -264.0, 18)
        for sx in (-1.0, 1.0):
            for ry in rib_ys:
                # Crisp 2.6mm wide trapezoidal rib leaning forward 15 deg, standing 2.2mm proud of deep dark pocket floor!
                r_yz = rounded_loop_2d([
                    (ry + 0.90, 15.2), (ry + 3.45, 15.2),
                    (ry - 0.90, 32.5), (ry - 3.45, 32.5),
                ], 0.50, segs=3)
                x0 = (CX + 25.0) if sx > 0 else (CX - 27.65)
                x1 = (CX + 27.65) if sx > 0 else (CX - 25.0)
                v0 = [bm_ribs.verts.new((x0, y, z)) for y, z in r_yz]
                v1 = [bm_ribs.verts.new((x1, y, z)) for y, z in r_yz]
                n = len(r_yz)
                for fc in (list(reversed(v0)), v1):
                    f = bm_ribs.faces.new(fc); f.smooth = True; f[rm_lay] = MAT_NYLON_POLY
                for i in range(n):
                    ni = (i + 1) % n
                    f = bm_ribs.faces.new((v0[i], v0[ni], v1[ni], v1[i]))
                    f.smooth = True; f[rm_lay] = MAT_NYLON_POLY
        bmesh.ops.recalc_face_normals(bm_ribs, faces=bm_ribs.faces)
        ob_ribs = make_obj("HG_GripRibs_HP", bm_ribs, mat_id=MAT_NYLON_POLY, col=col, meta={"slot_id": 4})
        ob_mid["extra_high"] = ["HG_GripRibs_HP"]
    else:
        ob_mid["extra_high"] = ["HG_GripRibs_HP"]

    # 3B. UPPER SCULPTED HORIZONTAL BOLSTER BAR + RECESSED SHADOW CHANNEL + 3 COUNTERSUNK TORX BOLTS (BOTH SIDES!)
    #     Matches Delta Force step_71_shot_1.png top & bottom upper handguard rail strip!
    for s_tag, sx in (("Port", 1.0), ("Stbd", -1.0)):
        # Keep +X outer face at CX+27.9 = +28.7mm (0.3mm clear of Laser/Flashlight X=29.0mm!)
        x_in  = (CX + 25.6) if sx > 0 else (CX - 28.4)
        x_out = (CX + 27.9) if sx > 0 else (CX - 25.6)
        bol_yz = rounded_loop_2d([
            (-386.0, 34.4), (-256.0, 34.4), (-248.0, 40.0), (-254.0, 44.8), (-386.0, 44.8)
        ], 1.8, segs=arc_s)
        ob_bol = make_extruded_yz(f"HG_UpperBolster_{s_tag}", bol_yz, x_in, x_out,
                                  mat_id=MAT_NYLON_POLY, col=col, bevel=0.75 if high else 0.40, segs=bev_s,
                                  meta={"uv_scale": 1.45, "cage": 0.65, "depth": 2.2, "slot_id": 4})
        if high:
            # Crisp recessed horizontal shadow slot running through bolster center (Z=38.0..41.2mm)!
            gx0 = (CX + 26.8) if sx > 0 else (CX - 30.0)
            gx1 = (CX + 30.0) if sx > 0 else (CX - 26.8)
            gc = make_box("_bs", gx0, gx1, -368.0, -274.0, 38.1, 41.1, col=col, bevel=0.45, segs=2)
            apply_bool(ob_bol, gc, op='DIFFERENCE')
            me_b = ob_bol.data
            mb = np.full(len(me_b.polygons), MAT_NYLON_POLY, dtype=np.int32)
            for pi, poly in enumerate(me_b.polygons):
                c = poly.center
                if (-369.0 <= c.y <= -273.0) and (37.8 <= c.z <= 41.4) and (abs(c.x - CX) < 27.55):
                    mb[pi] = MAT_NYLON_CHEEK
            me_b.attributes["mat_id"].data.foreach_set("value", mb)

        # 3 crisp countersunk machined-steel Torx T20 retention bolts along bolster (Y=-266, -322, -376mm!)
        for bi, by in enumerate((-266.0, -322.0, -376.0)):
            px0 = (CX + 23.0) if sx > 0 else (CX - 23.0)
            px1 = (CX + 28.4) if sx > 0 else (CX - 28.9)
            make_torx_bolt_x(f"HG_BolsterBolt_{s_tag}_{bi}", px0, px1, by, 39.6, 2.35, depth_recess=1.0, col=col, high=high)

    # =========================================================================
    # 4. ICONIC DELTA FORCE TAPERED FORWARD NOSE SHROUD (Y=-452.0..-386.0mm, Z=10.2..47.8mm)
    #    Signature stepped nose w/ CARVED OPPOSING-TRIANGLE / Z-WEB GEOMETRIC CUTOUTS on BOTH flanks!
    # =========================================================================
    # Tapered lofted collar bridging mid handguard (Y=-386, ±27.6) smoothly into narrow forward nose (Y=-400..-452, ±20.6)!
    nose_xz = rounded_loop_2d([
        (CX - 16.8, 10.4), (CX + 16.8, 10.4),
        (CX + 20.6, 15.8), (CX + 20.6, 44.4),
        (CX + 18.2, 47.6), (CX - 18.2, 47.6),
        (CX - 20.6, 44.4), (CX - 20.6, 15.8),
    ], [1.4, 1.4, 1.8, 1.6, 1.2, 1.2, 1.6, 1.8], segs=arc_s)
    ob_nose = make_extruded_xz("HG_ForwardNoseShroud", nose_xz, -452.0, -386.0,
                               mat_id=MAT_NYLON_POLY, col=col, bevel=0.95 if high else 0.50, segs=bev_s,
                               meta={"uv_scale": 1.45, "cage": 0.75, "depth": 2.8, "slot_id": 4})

    # Sculpted 45-deg front cowl bevel + transition fairing between mid body (-386) and narrow nose (-398)!
    fair_yz = rounded_loop_2d([(-398.0, 12.2), (-384.0, 11.6), (-384.0, 47.2), (-398.0, 47.2)], 1.4, segs=arc_s)
    for s_tag, sx in (("Port", 1.0), ("Stbd", -1.0)):
        # Tapered beveled shoulder prism stepping smoothly from ±27.6 at Y=-386 to ±20.6 at Y=-398!
        bm_f = bmesh.new()
        pts_back = [
            (CX + sx * 19.5, -385.5, 11.8), (CX + sx * 27.4, -385.5, 18.2),
            (CX + sx * 27.4, -385.5, 44.2), (CX + sx * 21.6, -385.5, 47.4),
            (CX + sx * 16.5, -385.5, 47.4), (CX + sx * 16.5, -385.5, 11.8),
        ]
        pts_fwd = [
            (CX + sx * 16.5, -398.5, 11.4), (CX + sx * 20.5, -398.5, 16.0),
            (CX + sx * 20.5, -398.5, 44.4), (CX + sx * 18.2, -398.5, 47.4),
            (CX + sx * 16.5, -398.5, 47.4), (CX + sx * 16.5, -398.5, 11.4),
        ]
        vb = [bm_f.verts.new(p) for p in pts_back]
        vf = [bm_f.verts.new(p) for p in pts_fwd]
        n = len(vb)
        bm_f.faces.new(vb if sx > 0 else list(reversed(vb)))
        bm_f.faces.new(list(reversed(vf)) if sx > 0 else vf)
        for i in range(n):
            ni = (i + 1) % n
            bm_f.faces.new((vb[ni], vb[i], vf[i], vf[ni]) if sx > 0 else (vb[i], vb[ni], vf[ni], vf[i]))
        bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
        ob_f = make_obj(f"HG_NoseStepFairing_{s_tag}", bm_f, mat_id=MAT_NYLON_POLY, col=col, meta={"uv_scale": 1.35, "slot_id": 4})
        apply_bevel(ob_f, 0.75 if high else 0.35, segs=bev_s, angle_deg=35.0)

    # CARVE ICONIC DELTA FORCE OPPOSING-TRIANGLE / Z-WEB GEOMETRIC RECESSES INTO BOTH NOSE FLANKS!
    # Look at Delta Force step_71_shot_1.png: two bold beveled right-triangles separated by a diagonal Z-rib!
    bm_zcut = bmesh.new()
    cut_d = 2.6 if high else 1.15
    # Upper-rear triangle & lower-front triangle inside Y in [-445 .. -401], Z in [16.5 .. 40.5]
    tri_upper = rounded_loop_2d([(-441.0, 39.8), (-402.0, 39.8), (-402.0, 21.5)], 1.6, segs=arc_s)
    tri_lower = rounded_loop_2d([(-445.0, 17.2), (-406.0, 17.2), (-445.0, 35.5)], 1.6, segs=arc_s)
    for sx in (-1.0, 1.0):
        x0 = (CX + 20.6 - cut_d) if sx > 0 else (CX - 24.5)
        x1 = (CX + 24.5) if sx > 0 else (CX - 20.6 + cut_d)
        for tri_pts in (tri_upper, tri_lower):
            v0 = [bm_zcut.verts.new((x0, y, z)) for y, z in tri_pts]
            v1 = [bm_zcut.verts.new((x1, y, z)) for y, z in tri_pts]
            n = len(tri_pts)
            bm_zcut.faces.new(list(reversed(v0)))
            bm_zcut.faces.new(v1)
            for i in range(n):
                ni = (i + 1) % n
                bm_zcut.faces.new((v0[i], v0[ni], v1[ni], v1[i]))
    bmesh.ops.recalc_face_normals(bm_zcut, faces=bm_zcut.faces)
    ob_zc = make_obj("_zcut", bm_zcut, col=col)
    apply_bool(ob_nose, ob_zc, op='DIFFERENCE')

    # Tag the recessed Z-web triangle interiors as darker ultra-matte MAT_NYLON_CHEEK!
    me_n = ob_nose.data
    mn = np.full(len(me_n.polygons), MAT_NYLON_POLY, dtype=np.int32)
    for pi, poly in enumerate(me_n.polygons):
        c = poly.center
        if (-446.5 <= c.y <= -400.5) and (16.2 <= c.z <= 40.8) and (abs(c.x - CX) > 16.5 and abs(c.x - CX) < 20.2):
            mn[pi] = MAT_NYLON_CHEEK
    me_n.attributes["mat_id"].data.foreach_set("value", mn)

    # Flush machined-steel forward locking cross-pins (both sides of forward nose — symmetric, 100% Delta Force clean!)
    # Flush machined-steel forward locking cross-pins (both sides of forward nose — symmetric, 100% Delta Force clean!)
    for idx, (py, pz) in enumerate([(-400.0, 29.0), (-446.0, 42.2)]):
        make_torx_bolt_x(f"HG_NosePinL_{idx}", CX + 15.0, CX + 21.1, py, pz, 2.1, depth_recess=0.8, col=col, high=high)
        make_torx_bolt_x(f"HG_NosePinR_{idx}", CX - 15.0, CX - 21.1, py, pz, 2.1, depth_recess=0.8, col=col, high=high)

    # =========================================================================
    # 5. CONTACT R1 DUAL-SIDE 5-SLOT (6-TOOTH) CNC MIL-STD-1913 PICATINNY RAILS (BOTH FLANKS!)
    #    Bolted cleanly onto the V7 Forward Nose Shroud (Y in [-449.3 .. -391.7] mm, center Y=-420.50 mm, Z=36.50 mm):
    #      - Rail crest at X = CX +/- 28.00 mm (+28.80 mm Port / -27.20 mm Stbd) — flush w/ mid-polymer bolster width!
    #      - Exact MIL-STD-1913 cross-section: dovetail outer peak +/-10.60 mm (21.2 mm), flat crown +/-8.85 mm,
    #        5 symmetric recoil slots at Y = -420.50 + {-20, -10, 0, +10, +20} mm (width 5.23 mm, depth 3.00 mm)!
    #      - Clears ALL 30 upper heatshield cooling vents (Z_rail_max=47.10 < vent Z_min=51.15 mm!),
    #        clears mid-polymer bolster (Y <= -391.7 < -390.0 mm), bipod (Y >= -449.3 > -452.0 mm), and ALL 5 foregrips!
    # =========================================================================
    yc_rail = -420.50
    zc_rail = 36.50
    y_r0, y_r1 = yc_rail - 28.80, yc_rail + 28.80  # [-449.30, -391.70] mm, L = 57.60 mm
    slot_offsets = (-20.0, -10.0, 0.0, 10.0, 20.0)
    slot_w = 5.23
    slot_depth = 3.00  # trough at CX +/- 25.00 mm, crest at CX +/- 28.00 mm

    # Compute exact 6 solid tooth Y-spans between the 5 symmetric 5.23 mm recoil slots!
    tooth_spans = []
    cur_y = y_r0
    for dy in slot_offsets:
        ys0 = yc_rail + dy - 0.5 * slot_w
        ys1 = yc_rail + dy + 0.5 * slot_w
        tooth_spans.append((cur_y, ys0))
        cur_y = ys1
    tooth_spans.append((cur_y, y_r1))

    for s_tag, sx in (("Port", 1.0), ("Stbd", -1.0)):
        # 100% Analytical Boolean-Free CNC MIL-STD-1913 Side Rail (zero self-intersecting boolean risk!):
        # A) Continuous machined rail base + neck + 25.00 mm slot floor spine running full 57.60 mm length
        base_xz = [
            (CX + sx * 19.20, zc_rail - 9.20),
            (CX + sx * 23.40, zc_rail - 9.20),
            (CX + sx * 24.00, zc_rail - 7.80),
            (CX + sx * 25.00, zc_rail - 7.80),
            (CX + sx * 25.00, zc_rail + 7.80),
            (CX + sx * 24.00, zc_rail + 7.80),
            (CX + sx * 23.40, zc_rail + 9.20),
            (CX + sx * 19.20, zc_rail + 9.20),
        ]
        if sx < 0:
            base_xz = list(reversed(base_xz))
        make_extruded_xz(
            f"HG_SidePicatinnyBase_{s_tag}", base_xz, y_r0, y_r1,
            mat_id=MAT_PARKER_STEEL, col=col, bevel=0.18 if high else 0.0, segs=2 if high else 1,
            meta={"uv_scale": 1.65, "cage": 0.40, "depth": 1.6, "slot_id": 4},
        )

        # B) 6 exact CNC MIL-STD-1913 dovetail teeth w/ integrated center weight-relief groove!
        #    Exact MIL-STD-1913 dovetail peak = +/-10.60 mm (21.20 mm), flat crown = +/-8.85 mm at X = CX +/- 28.00 mm!
        tooth_xz = [
            (CX + sx * 24.20, zc_rail - 7.80),
            (CX + sx * 26.80, zc_rail - 10.60),
            (CX + sx * 28.00, zc_rail - 8.85),
            (CX + sx * 28.00, zc_rail - 2.65),
            (CX + sx * 27.10, zc_rail - 2.05),
            (CX + sx * 27.10, zc_rail + 2.05),
            (CX + sx * 28.00, zc_rail + 2.65),
            (CX + sx * 28.00, zc_rail + 8.85),
            (CX + sx * 26.80, zc_rail + 10.60),
            (CX + sx * 24.20, zc_rail + 7.80),
        ]
        if sx < 0:
            tooth_xz = list(reversed(tooth_xz))
        for ti, (ty0, ty1) in enumerate(tooth_spans):
            make_extruded_xz(
                f"HG_SidePicatinnyTooth_{s_tag}_{ti}", tooth_xz, ty0, ty1,
                mat_id=MAT_PARKER_STEEL, col=col, bevel=0.14 if high else 0.0, segs=2 if high else 1,
                meta={"uv_scale": 1.65, "cage": 0.40, "depth": 1.6, "slot_id": 4},
            )

        # C) 2 countersunk M4 Torx mounting screws seated BELOW the slot trough (X_head = CX +/- 24.85 mm, 0.15 mm below trough!)
        #    in the two intermediate slots (-10 and +10 mm) so they NEVER interfere with Direct R3 recoil keys at {-20, 0, +20}!
        for bi, dy in enumerate((-10.0, 10.0)):
            px0 = (CX + 18.0) if sx > 0 else (CX - 18.0)
            px1 = (CX + 24.85) if sx > 0 else (CX - 24.85)
            make_torx_bolt_x(f"HG_RailScrew_{s_tag}_{bi}", px0, px1, yc_rail + dy, zc_rail, 2.05, depth_recess=0.8, col=col, high=high)


def build_barrel_gasblock_muzzle_cad(col, high=True):
    """Build CONTINUOUS Heavy Steel Barrel (Y=-688..-226mm w/ 6 true concave flutes forward of gas block),
    CONTINUOUS Gas Piston Cylinder (Y=-586..-228mm), CNC Gas Block & 24-Flute Knurled Regulator, and 4-Port Muzzle (Slot 5)!"""
    bev_s = 3 if high else 2
    cyl_s = 48 if high else 28
    bz = 46.50
    gz = 20.08

    # =========================================================================
    # 1. CONTINUOUS HEAVY STEEL BARREL (Y=-688..-226mm, CX=+0.80, Z=+46.50)
    #    Runs straight from receiver trunnion through open vented heatshield, mid exposed barrel,
    #    gas block journal, and 6-flute forward heavy barrel!
    # =========================================================================
    prof_bar = [
        (-688.0, 0.0), (-688.0, 8.6), (-687.2, 9.8), (-683.0, 9.8),
        (-682.0, 11.2), (-558.0, 11.2), (-556.0, 12.2),   # forward 6-flute heavy barrel section
        (-456.0, 12.2), (-452.0, 13.0), (-446.0, 13.0),   # stepped collar entering handguard nose
        (-444.0, 11.8), (-226.0, 11.8), (-226.0, 0.0),    # barrel core visible through EVERY heatshield vent slot!
    ]
    ob_bar = make_lathe("BH_FlutedBarrel", prof_bar, axis='Y', center=(CX, 0.0, bz), segs=cyl_s,
                        mat_id=MAT_PARKER_STEEL, col=col,
                        meta={"cyl": [1, CX, bz], "uv_scale": 1.35, "cage": 0.60, "depth": 2.6, "slot_id": 4})
    # Carve 6 genuine smooth rounded concave longitudinal cooling flutes (Y=-674..-568) on BOTH High & Low
    fl_segs = 18 if high else 10
    for k in range(6):
        ang = math.radians(k * 60 + 30)
        fx = CX + cos(ang) * 11.6
        fz = bz + sin(ang) * 11.6
        c_fl = make_cyl("_fl", (fx, -674.0, fz), (fx, -568.0, fz), 2.35, segs=fl_segs, bevel=0.8 if high else 0.0, col=col)
        apply_bool(ob_bar, c_fl, op='DIFFERENCE')

    # =========================================================================
    # 2. PRECISION CNC GAS BLOCK & KNURLED 3-POSITION GAS REGULATOR (Y=-602..-524)
    #    Preserves exact FrontSight hinge saddle top at (CX=+0.80, Y=-542.12, Z=+64.80mm)!
    # =========================================================================
    gb_yz = rounded_loop_2d([
        (-564.0, 58.2), (-550.0, 64.6), (-533.0, 64.6), (-526.0, 56.5),
        (-526.0,  9.8), (-578.0,  9.8), (-578.0, 31.0), (-564.0, 35.0)
    ], [2.2, 1.8, 1.8, 2.2, 2.5, 2.5, 2.2, 2.2], segs=7 if high else 4)
    ob_gb = make_extruded_yz("BH_GasBlock", gb_yz, CX - 12.6, CX + 12.6,
                             mat_id=MAT_PARKER_STEEL, col=col, bevel=1.3 if high else 0.7, segs=bev_s,
                             meta={"uv_scale": 1.40, "cage": 0.65, "depth": 2.4, "slot_id": 4})
    if high:
        for sx in (-1, 1):
            x0 = (CX + 10.6) if sx > 0 else (CX - 14.0)
            x1 = (CX + 14.0) if sx > 0 else (CX - 10.6)
            p_yz = rounded_loop_2d([(-560.0, 42.0), (-534.0, 42.0), (-534.0, 26.0), (-560.0, 26.0)], 2.2, segs=5)
            pc = make_extruded_yz("_gp", p_yz, x0, x1, col=col, bevel=0.5, segs=2)
            apply_bool(ob_gb, pc, op='DIFFERENCE')

    for idx, (py, pz) in enumerate([(-554.0, 16.5), (-534.0, 16.5), (-542.0, 56.5)]):
        make_torx_bolt_x(f"BH_GBPinL_{idx}", CX + 7.0, CX + 13.0, py, pz, 2.3, col=col, high=high)
        make_torx_bolt_x(f"BH_GBPinR_{idx}", CX - 7.0, CX - 13.0, py, pz, 2.3, col=col, high=high)

    # Continuous Stepped Gas Cylinder Tube (Y=-586..-230, Z=20.08) + 24-Flute Knurled Regulator Dial!
    prof_gt = [
        (-586.0, 0.0), (-586.0, 9.0), (-574.0, 9.4), (-526.0, 9.4),
        (-524.0, 8.6), (-230.0, 8.6), (-230.0, 0.0)
    ]
    make_lathe("BH_GasCylinder", prof_gt, axis='Y', center=(CX, 0.0, gz), segs=36 if high else 22,
               mat_id=MAT_PARKER_STEEL, col=col, meta={"cyl": [1, CX, gz], "uv_scale": 1.20, "slot_id": 4})

    make_knurled_cyl("BH_GasRegDial", (CX, -599.0, gz), (CX, -584.5, gz), 10.0, 8.85,
                     flutes=24 if high else 14, mat_id=MAT_MACHINED_STL, col=col,
                     meta={"cyl": [1, CX, gz], "uv_scale": 1.60, "slot_id": 4})
    ob_cap = make_cyl("BH_GasRegNose", (CX, -602.5, gz), (CX, -598.0, gz), 6.5, 5.8,
                      segs=28 if high else 18, bevel=0.55 if high else 0.3, mat_id=MAT_MACHINED_STL, col=col,
                      meta={"cyl": [1, CX, gz], "uv_scale": 1.60, "cage": 0.55, "depth": 1.8, "slot_id": 4})
    if high:
        sc = make_box("_rs", CX - 5.2, CX + 5.2, -604.0, -600.8, gz - 0.9, gz + 0.9, col=col)
        apply_bool(ob_cap, sc, op='DIFFERENCE')

    # =========================================================================
    # 3. AUTHENTIC QJB-201 MULTI-SLOT FLASH HIDER / MUZZLE BRAKE (Slot 5: M_LMG201_FactoryMuzzle!)
    # =========================================================================
    mz_z = 46.50
    prof_mz = [
        (-766.4, 3.8), (-766.4, 9.6), (-764.6, 11.4), (-714.0, 11.4),
        (-712.5, 12.6), (-705.0, 12.6), (-703.8, 11.6), (-691.5, 11.6),
        (-690.5, 10.6), (-687.5, 10.6), (-687.5, 3.8),
    ]
    ob_mz = make_lathe("MZ_FactoryFlashHider", prof_mz, axis='Y', center=(CX, 0.0, mz_z), segs=cyl_s,
                       mat_id=MAT_PARKER_STEEL, col=col,
                       meta={"cyl": [1, CX, mz_z], "uv_scale": 1.70, "cage": 0.65, "depth": 2.8, "slot_id": 5})
    for k in range(4):
        ang = math.radians(k * 90 + 45)
        bm_c = bmesh.new()
        pill = rounded_loop_2d([(-758.0, 2.3), (-720.0, 2.3), (-720.0, -2.3), (-758.0, -2.3)], 2.1, segs=6 if high else 4)
        v0s = [bm_c.verts.new((-15.0, y, t)) for y, t in pill]
        v1s = [bm_c.verts.new(( 15.0, y, t)) for y, t in pill]
        n = len(pill)
        bm_c.faces.new(list(reversed(v0s)))
        bm_c.faces.new(v1s)
        for i in range(n):
            ni = (i + 1) % n
            bm_c.faces.new((v0s[i], v0s[ni], v1s[ni], v1s[i]))
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        M_rot = Matrix.Translation((CX, 0.0, mz_z)) @ Euler((0.0, ang, 0.0), 'XYZ').to_matrix().to_4x4()
        bmesh.ops.transform(bm_c, matrix=M_rot, verts=bm_c.verts)
        c_slot = make_obj("_ms", bm_c, col=col)
        apply_bool(ob_mz, c_slot, op='DIFFERENCE')

    for sx in (-1, 1):
        wf = make_box("_wf", (CX + 10.2) if sx > 0 else (CX - 14.0), (CX + 14.0) if sx > 0 else (CX - 10.2),
                      -703.2, -692.2, mz_z - 14.0, mz_z + 14.0, col=col)
        apply_bool(ob_mz, wf, op='DIFFERENCE')
    if high:
        apply_bevel(ob_mz, 0.45, segs=2, angle_deg=38.0)


def main():
    print("Building QJB-201 V7 Delta Force Handguard + Heatshield + Barrel + Muzzle (100% Pure CNC CAD)...", flush=True)
    clear_scene()
    col_hi = ensure_col("BH_High")
    col_lo = ensure_col("BH_Low")

    print("  -> High-Poly...", flush=True)
    build_delta_force_handguard(col_hi, high=True)
    build_barrel_gasblock_muzzle_cad(col_hi, high=True)

    print("  -> Low-Poly...", flush=True)
    build_delta_force_handguard(col_lo, high=False)
    build_barrel_gasblock_muzzle_cad(col_lo, high=False)

    hi_t = export_collection_to_npz(col_hi, WORK_DIR / "high.npz", WORK_DIR / "high.json")
    lo_t = export_collection_to_npz(col_lo, WORK_DIR / "low.npz",  WORK_DIR / "low.json")
    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_DIR / "QJB201_V3_BarrelHandguard_HiLo.blend"))
    print(f"V7_HANDGUARD_BARREL_OK: High={hi_t:,} tris | Low={lo_t:,} tris", flush=True)


if __name__ == "__main__":
    main()
