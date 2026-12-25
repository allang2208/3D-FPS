r"""SVD Dragunov AAA Upgrade (SVDUpgrade_20261225) | Precision Sculpted Millimeter CAD Assemblies (V2 Full-Rifle Polish).

Full-rifle visual & mechanical refinements applied:
  1. Seamless Grip <-> Receiver Junction:
     - Sculpted cubic-Bezier receiver lower belly (removing abrupt stair-step & blocky front grip wedge!)
     - Chamfered rear receiver trunnion mating shoulder + authentic milled SVD upper rear tang & slotted tang screw!
     - Monobloc 360-deg closed-loop polymer grip/stock smoothly flares in width (hw: 12.6 -> 14.8 mm) and morphs
       superellipse cross-section (squircle exp=0.48 -> rounded oval exp=0.86) flush into the receiver trunnion & underside!
  2. Smooth 24-Point Arched Stamped Dust Cover & Sculpted Rear Tangent Sight:
     - True smooth stamped dome with curved starboard ejection-port arch clearance + recessed rear guide-rod locking button!
     - Swept forged rear sight base + recessed channel + knurled dual-button elevation slider!
  3. Forged Front Sight Tower, Sculpted Gas Block, Handguard Ferrules w/ Retainer Lever & Perforated Heatshield:
     - Eliminated stacked boxy bricks under sight hood & gas block; seamless curved handguard belly/roof continuity
       + smoothly tapered 9-rib tactile foregrip + curved perforated brushed-steel inner heatshield liner!
  4. Receiver Details & Fixed Safety Lever:
     - Fixed floating safety thumb-tab: ergonomic folded finger-shelf now sweeps directly out of the diagonal safety arm!
     - Curved CNC pocket corners, sculpted takedown latch, fluted bolt carrier + organic root-fillet swept charging handle,
       and contoured serrations on the magazine release paddle!
  5. Stock, Cheek Pad & Buttpad:
     - Low-profile tapered Izhmash rubber recoil-pad ribs + recessed rear screws, sleek tapered steel sling-bar cups,
       and hinged cam-bail cheek-pad clasp!
  6. Magazines & Optic Bridge:
     - Tapered-end stamped waffle ribs + 3 rear-spine witness dimples + floorplate retainer button;
       knurled 24-tooth QD cam drum & chamfered arch lightening grooves on SM_SVD_optic_bridge (Z_top = +86.00 mm exact)!
"""
import math
from math import cos, sin, pi, tau
import bpy
import bmesh
from mathutils import Vector, Matrix

from svd_cad_common import (
    CX, BZ, S,
    ensure_col, dedup_2d, rounded_poly_2d, cubic_bezier_2d,
    finish_mesh, add_box, add_extruded_yz, add_extruded_xz,
    add_loft_rings, add_lathe_y, add_hollow_tube_y,
    add_cyl_x, add_cyl_z, add_torx_bolt_x, add_picatinny_1913_y,
    add_rivet_domed_x, add_knurled_cyl_y,
)


def _add_knurled_cyl_x(bm, x0, x1, cy, cz, r_base, r_tip, n_teeth=24):
    """Create a knurled cylindrical drum oriented along the X axis (e.g., OpticBridge QD castle nut)."""
    n_ring = n_teeth * 2
    rings = []
    for x, sc in ((x0, 0.90), (x0 + 0.55, 1.0), (x1 - 0.55, 1.0), (x1, 0.90)):
        ring = []
        for k in range(n_ring):
            a = tau * k / n_ring
            r = (r_tip if (k % 2 == 0) else r_base) * sc
            ring.append((x, cy + r * cos(a), cz + r * sin(a)))
        rings.append(ring)
    return add_loft_rings(bm, rings, cap_start=True, cap_end=True)


def _add_stadium_slot_wall_x(bm, sx, y_lo, y_hi, z_lo, z_hi, x_in_fn, x_out_fn, slots_yz):
    """Build a smoothly curved-flank polymer wall strip along Y with TRUE stadium (oval-ended) through-slots."""
    z_mid = 0.5 * (z_lo + z_hi)
    r_slot = 0.5 * (z_hi - z_lo)
    slots = sorted(slots_yz, key=lambda s: s[0])
    y_cur = y_lo
    for (ya, yb) in slots:
        if ya > y_cur + 0.5:
            pts = [(y_cur, z_lo), (ya, z_lo)]
            n_arc = 8
            for k in range(n_arc + 1):
                a = -pi * 0.5 + pi * (k / n_arc)
                pts.append((ya + r_slot * (1.0 - cos(a)), z_mid + r_slot * sin(a)))
            pts.append((ya, z_hi))
            pts.append((y_cur, z_hi))
            if y_cur > y_lo + 0.5:
                for k in range(n_arc + 1):
                    a = pi * 0.5 - pi * (k / n_arc)
                    pts.append((y_cur - r_slot * (1.0 - cos(a)), z_mid + r_slot * sin(a)))
            pts = dedup_2d(pts, 0.05)
            v_in  = [bm.verts.new((CX + sx * x_in_fn(y, z),  y, z)) for y, z in pts]
            v_out = [bm.verts.new((CX + sx * x_out_fn(y, z), y, z)) for y, z in pts]
            n = len(pts)
            try:
                if sx > 0:
                    bm.faces.new(list(reversed(v_in)))
                    f_out = bm.faces.new(v_out)
                else:
                    bm.faces.new(v_in)
                    f_out = bm.faces.new(list(reversed(v_out)))
            except ValueError:
                f_out = None
            for i in range(n):
                j = (i + 1) % n
                if sx > 0:
                    bm.faces.new((v_in[i], v_in[j], v_out[j], v_out[i]))
                else:
                    bm.faces.new((v_out[i], v_out[j], v_in[j], v_in[i]))
            if f_out:
                bmesh.ops.bevel(bm, geom=list(f_out.edges), offset=0.52, offset_type='OFFSET',
                                segments=2, profile=0.5, affect='EDGES', clamp_overlap=True)
        y_cur = yb

    if y_hi > y_cur + 0.5:
        # Split long rear solid bay cleanly into intermediate quad columns so zero long diagonal shading bands occur!
        y_mid_end = y_cur + r_slot + 14.0
        if y_hi > y_mid_end + 8.0:
            # First segment: semicircular slot end -> y_mid_end
            pts = [(y_cur, z_lo), (y_mid_end, z_lo), (y_mid_end, z_hi), (y_cur, z_hi)]
            n_arc = 8
            for k in range(n_arc + 1):
                a = pi * 0.5 - pi * (k / n_arc)
                pts.append((y_cur - r_slot * (1.0 - cos(a)), z_mid + r_slot * sin(a)))
            pts = dedup_2d(pts, 0.05)
            v_in  = [bm.verts.new((CX + sx * x_in_fn(y, z),  y, z)) for y, z in pts]
            v_out = [bm.verts.new((CX + sx * x_out_fn(y, z), y, z)) for y, z in pts]
            n = len(pts)
            try:
                if sx > 0:
                    bm.faces.new(list(reversed(v_in)))
                    f_out = bm.faces.new(v_out)
                else:
                    bm.faces.new(v_in)
                    f_out = bm.faces.new(list(reversed(v_out)))
            except ValueError:
                f_out = None
            for i in range(n):
                j = (i + 1) % n
                if sx > 0:
                    bm.faces.new((v_in[i], v_in[j], v_out[j], v_out[i]))
                else:
                    bm.faces.new((v_out[i], v_out[j], v_in[j], v_in[i]))
            if f_out:
                bmesh.ops.bevel(bm, geom=list(f_out.edges), offset=0.52, offset_type='OFFSET',
                                segments=2, profile=0.5, affect='EDGES', clamp_overlap=True)
            # Clean multi-station lofted curved rear handguard flank from y_mid_end - 0.5 -> y_hi (100% pure quads!)
            n_q_rear = 4
            r_list = []
            for rq in range(n_q_rear + 1):
                yr = (y_mid_end - 0.5) + (y_hi - (y_mid_end - 0.5)) * (rq / n_q_rear)
                r_list.append([
                    (CX + sx * x_in_fn(yr, z_lo),  yr, z_lo),
                    (CX + sx * x_out_fn(yr, z_lo), yr, z_lo),
                    (CX + sx * x_out_fn(yr, z_mid), yr, z_mid),
                    (CX + sx * x_out_fn(yr, z_hi), yr, z_hi),
                    (CX + sx * x_in_fn(yr, z_hi),  yr, z_hi),
                ])
            add_loft_rings(bm, r_list, True, True)
        else:
            pts = [(y_cur, z_lo), (y_hi, z_lo), (y_hi, z_hi), (y_cur, z_hi)]
            n_arc = 8
            for k in range(n_arc + 1):
                a = pi * 0.5 - pi * (k / n_arc)
                pts.append((y_cur - r_slot * (1.0 - cos(a)), z_mid + r_slot * sin(a)))
            pts = dedup_2d(pts, 0.05)
            v_in  = [bm.verts.new((CX + sx * x_in_fn(y, z),  y, z)) for y, z in pts]
            v_out = [bm.verts.new((CX + sx * x_out_fn(y, z), y, z)) for y, z in pts]
            n = len(pts)
            try:
                if sx > 0:
                    bm.faces.new(list(reversed(v_in)))
                    f_out = bm.faces.new(v_out)
                else:
                    bm.faces.new(v_in)
                    f_out = bm.faces.new(list(reversed(v_out)))
            except ValueError:
                f_out = None
            for i in range(n):
                j = (i + 1) % n
                if sx > 0:
                    bm.faces.new((v_in[i], v_in[j], v_out[j], v_out[i]))
                else:
                    bm.faces.new((v_out[i], v_out[j], v_in[j], v_in[i]))
            if f_out:
                bmesh.ops.bevel(bm, geom=list(f_out.edges), offset=0.52, offset_type='OFFSET',
                                segments=2, profile=0.5, affect='EDGES', clamp_overlap=True)


# ==============================================================================
# 1. BARREL, 5-SLOT FLASH HIDER, SCULPTED FORGED FRONT SIGHT & 2-POS GAS BLOCK
# ==============================================================================
def build_barrel_and_muzzle(col_body, col_muzzle, mats):
    objs = []

    # 1A. Stepped Chrome-Lined Heavy Barrel (Y = -801.2 .. -195.0 mm)
    bm = bmesh.new()
    barrel_prof = [
        (-801.20, 4.00), (-801.20, 7.60), (-800.40, 8.12),
        (-768.00, 8.12), (-766.50, 8.35),
        (-568.00, 8.45), (-565.00, 9.15),
        (-495.00, 9.15), (-492.00, 9.45),
        (-442.00, 9.55), (-436.00, 10.10),
        (-255.00, 10.40), (-235.00, 11.40), (-195.00, 11.60),
    ]
    add_lathe_y(bm, barrel_prof, cx=CX, cz=BZ, segs=48, cap_start=False, cap_end=True)
    bm_bore = bmesh.new()
    add_lathe_y(bm_bore, [(-801.10, 4.00), (-745.00, 3.85)], cx=CX, cz=BZ, segs=32, cap_start=False, cap_end=True)
    objs.append(finish_mesh(bm, "SVD_Barrel", col_body, mats["barrel_steel"], smooth_deg=32.0))
    objs.append(finish_mesh(bm_bore, "SVD_Barrel_Bore", col_body, mats["cavity_dark"], smooth_deg=35.0, weighted=False))

    # 1B. Factory 5-Slot Conical Birdcage Flash Hider (SVD_FactoryMuzzle, Y = -876.97 .. -801.20 mm)
    bm_m = bmesh.new()
    add_hollow_tube_y(bm_m, -814.50, -801.20, r_out=9.40, r_in=6.80, cx=CX, cz=BZ, segs=48, bevel_ends=0.45)
    add_lathe_y(bm_m, [(-818.50, 9.45), (-814.20, 9.40), (-813.80, 8.90)], cx=CX, cz=BZ, segs=48, cap_start=False, cap_end=False)
    r_o, r_i = 9.45, 6.20
    rib_half_ang = math.radians(17.5)
    for k in range(5):
        a0 = tau * k / 5.0 + math.radians(18.0)
        angs = [a0 - rib_half_ang, a0 - rib_half_ang*0.75, a0 + rib_half_ang*0.75, a0 + rib_half_ang]
        ring_xz = [
            (CX + (r_o - 0.35)*cos(angs[0]), BZ + (r_o - 0.35)*sin(angs[0])),
            (CX + r_o*cos(angs[1]),          BZ + r_o*sin(angs[1])),
            (CX + r_o*cos(angs[2]),          BZ + r_o*sin(angs[2])),
            (CX + (r_o - 0.35)*cos(angs[3]), BZ + (r_o - 0.35)*sin(angs[3])),
            (CX + (r_i + 0.30)*cos(angs[3]), BZ + (r_i + 0.30)*sin(angs[3])),
            (CX + r_i*cos(angs[2]),          BZ + r_i*sin(angs[2])),
            (CX + r_i*cos(angs[1]),          BZ + r_i*sin(angs[1])),
            (CX + (r_i + 0.30)*cos(angs[0]), BZ + (r_i + 0.30)*sin(angs[0])),
        ]
        add_extruded_xz(bm_m, ring_xz, -862.50, -814.00, bevel_caps=0.35, segs=1)
    crown_prof = [
        (-862.00, 6.20), (-862.00, 9.45), (-866.50, 9.48),
        (-868.00, 8.65), (-871.20, 8.65),
        (-872.60, 9.48), (-875.80, 9.42), (-876.97, 8.45),
        (-876.97, 5.40), (-875.50, 4.95), (-862.00, 6.20),
    ]
    rings = [[(CX + r*cos(tau*i/48), y, BZ + r*sin(tau*i/48)) for i in range(48)] for y, r in crown_prof]
    vrings = [[bm_m.verts.new(p) for p in rg] for rg in rings]
    for k in range(len(rings) - 1):
        for i in range(48):
            j = (i + 1) % 48
            bm_m.faces.new((vrings[k][i], vrings[k][j], vrings[k+1][j], vrings[k+1][i]))
    add_cyl_x(bm_m, CX - 9.6, CX + 9.6, -806.5, BZ - 6.8, 1.35, segs=16, bevel=0.2)
    objs.append(finish_mesh(bm_m, "SVD_FactoryMuzzle_FlashHider", col_muzzle, mats["stamped_steel"], smooth_deg=30.0))

    # 1C. Sculpted Forged Hooded Front Sight Tower, Tapered Struts & Co-Aligned Precision Sight Post (Z_sight = 75.80 mm EXACT!)
    bm_fs = bmesh.new()
    # Barrel collar sleeve with chamfered ends
    add_hollow_tube_y(bm_fs, -792.8, -768.5, r_out=10.55, r_in=7.95, cx=CX, cz=BZ, segs=44, bevel_ends=0.60)
    # Sculpted lower bayonet lug spine (smoothly chamfered T-lug)
    lug_base_yz = rounded_poly_2d([
        (-792.2, 27.6), (-769.2, 27.6), (-769.2, 39.0), (-792.2, 39.0),
    ], 1.2, 4)
    add_extruded_yz(bm_fs, lug_base_yz, CX - 6.8, CX + 6.8, bevel_caps=0.95, segs=2)
    bayo_t_xz = rounded_poly_2d([
        (CX - 3.0, 27.0), (CX + 3.0, 27.0),
        (CX + 5.3, 25.8), (CX + 5.3, 24.1),
        (CX - 5.3, 24.1), (CX - 5.3, 25.8),
    ], 0.55, 3)
    add_extruded_xz(bm_fs, bayo_t_xz, -791.5, -769.4, bevel_caps=0.50, segs=2)
    # Sculpted tapered forged upper pedestal sweeping smoothly from barrel sleeve (hw=7.6) into sight struts (hw=4.5)
    fs_ped_rings = []
    for z_st, y0_s, y1_s, hw_s in [
        (45.0, -792.4, -768.8, 7.6),
        (48.6, -792.2, -769.0, 6.2),
        (51.8, -791.8, -769.4, 4.6),
    ]:
        ring = []
        for k in range(16):
            a = tau * k / 16.0
            ca, sa = cos(a), sin(a)
            x_v = CX + hw_s * math.copysign(abs(ca) ** 0.42, ca)
            y_v = 0.5 * (y0_s + y1_s) + 0.5 * (y1_s - y0_s) * math.copysign(abs(sa) ** 0.42, sa)
            ring.append((x_v, y_v, z_st))
        fs_ped_rings.append(ring)
    add_loft_rings(bm_fs, fs_ped_rings, cap_start=True, cap_end=True)
    # Swept forged twin sight-tower struts curving organically into windage drum housing & circular hood (Z_center = 75.80!)
    front_strut_yz = rounded_poly_2d([
        (-792.2, 50.2), (-786.4, 50.2), (-786.6, 70.6), (-792.2, 70.6),
    ], 1.1, 4)
    add_extruded_yz(bm_fs, front_strut_yz, CX - 4.35, CX + 4.35, bevel_caps=0.80, segs=2)
    rear_strut_yz = rounded_poly_2d([
        (-776.6, 50.2), (-769.4, 50.2), (-777.0, 70.2), (-782.0, 70.2),
    ], 1.1, 4)
    add_extruded_yz(bm_fs, rear_strut_yz, CX - 4.35, CX + 4.35, bevel_caps=0.80, segs=2)
    # Sculpted curved cradle hugging the windage drum & bottom arc of circular hood (Z = 66.2 .. 71.4 mm)
    hood_cradle_xz = rounded_poly_2d([
        (CX - 4.5, 66.2), (CX + 4.5, 66.2),
        (CX + 5.8, 71.2), (CX + 4.5, 71.6),
        (CX - 4.5, 71.6), (CX - 5.8, 71.2),
    ], 0.85, 3)
    add_extruded_xz(bm_fs, hood_cradle_xz, -792.6, -777.2, bevel_caps=0.60, segs=2)
    # Precision Co-Aligned Circular Protective Sight Hood (centered EXACTLY on Z_sight = 75.80 mm!)
    add_hollow_tube_y(bm_fs, -793.35, -777.00, r_out=6.20, r_in=4.70, cx=CX, cz=75.80, segs=48, bevel_ends=0.45)
    # Authentic Soviet SVD top sight-adjustment recessed ring boss on crown of hood (Y = -785.0, Z = 81.8 mm)
    adj_rings = []
    for z_a, r_a in [(81.0, 2.35), (82.05, 2.25), (82.20, 1.85), (81.45, 1.50)]:
        adj_rings.append([(CX + r_a * cos(tau * k / 24), -785.0 + r_a * sin(tau * k / 24), z_a) for k in range(24)])
    add_loft_rings(bm_fs, adj_rings, cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_fs, "SVD_FrontSight_Tower", col_body, mats["receiver_steel"], smooth_deg=28.0))

    bm_fsp = bmesh.new()
    # Transverse steel windage drum at Z = 69.2 mm
    add_cyl_x(bm_fsp, CX - 6.4, CX + 6.4, -784.8, 69.2, 2.45, segs=24, bevel=0.38)
    # Authentic stepped threaded front sight post base + precision pin ending at EXACT Z_sight = 75.80 mm!
    add_cyl_z(bm_fsp, CX, -784.8, 70.0, 72.1, 1.38, segs=20, bevel=0.25)
    add_cyl_z(bm_fsp, CX, -784.8, 72.0, 75.80, 0.72, segs=20, bevel=0.08)
    add_cyl_x(bm_fsp, CX - 8.2, CX + 8.2, -787.0, 31.2, 1.40, segs=16, bevel=0.22)
    add_cyl_x(bm_fsp, CX - 8.2, CX + 8.2, -773.5, 31.2, 1.40, segs=16, bevel=0.22)
    objs.append(finish_mesh(bm_fsp, "SVD_FrontSight_Hardware", col_body, mats["machined_steel"], smooth_deg=28.0))

    # 1D. Sculpted Forged SVD Gas Block, 2-Position Knurled Gas Regulator, Detent & Piston Tube (leveled to Z_spine = 65.4 mm!)
    bm_gb = bmesh.new()
    add_hollow_tube_y(bm_gb, -578.0, -536.0, r_out=11.4, r_in=8.3, cx=CX, cz=BZ, segs=44, bevel_ends=0.65)
    gb_yz = (
        [(-575.5, 43.5), (-534.0, 43.5), (-534.0, 65.4), (-548.5, 65.4)]
        + cubic_bezier_2d((-548.5, 65.4), (-558.0, 64.2), (-567.0, 56.5), (-575.5, 47.0), n=10, include_end=True)
    )
    add_extruded_yz(bm_gb, rounded_poly_2d(gb_yz, 1.4, 4), CX - 7.8, CX + 7.8, bevel_caps=1.15, segs=3)
    add_hollow_tube_y(bm_gb, -552.5, -531.0, r_out=8.15, r_in=5.5, cx=CX, cz=57.8, segs=40, bevel_ends=0.50)
    lug_yz = rounded_poly_2d([(-564.0, 21.2), (-540.0, 21.2), (-537.0, 31.8), (-567.0, 31.8)], 2.2, 5)
    add_extruded_yz(bm_gb, lug_yz, CX - 6.4, CX + 6.4, bevel_caps=0.85, segs=2)
    objs.append(finish_mesh(bm_gb, "SVD_GasBlock", col_body, mats["receiver_steel"], smooth_deg=28.0))

    bm_gt = bmesh.new()
    add_knurled_cyl_y(bm_gt, -533.0, -516.0, cx=CX, cz=57.8, r_base=7.00, r_tip=7.55, n_teeth=28)
    add_box(bm_gt, CX + 4.8, CX + 8.6, -543.0, -529.0, 59.0, 62.6, bevel=0.55, segs=2)
    add_lathe_y(bm_gt, [(-516.0, 7.3), (-514.6, 6.5), (-504.0, 6.5), (-498.0, 6.0)], cx=CX, cz=57.8, segs=36, cap_start=False, cap_end=False)
    add_lathe_y(bm_gt, [(-500.0, 5.95), (-485.0, 5.95)], cx=CX, cz=57.8, segs=36, cap_start=True, cap_end=True)
    add_lathe_y(bm_gt, [(-485.0, 4.3), (-212.0, 4.3)], cx=CX, cz=57.8, segs=24, cap_start=True, cap_end=True)
    add_cyl_x(bm_gt, CX - 8.8, CX + 8.8, -566.0, 30.0, 1.40, segs=16, bevel=0.22)
    add_cyl_x(bm_gt, CX - 8.8, CX + 8.8, -544.0, 30.0, 1.40, segs=16, bevel=0.22)
    add_cyl_x(bm_gt, CX - 8.0, CX + 8.0, -552.0, 24.5, 1.65, segs=16, bevel=0.25)
    objs.append(finish_mesh(bm_gt, "SVD_GasRegulator_And_Tube", col_body, mats["machined_steel"], smooth_deg=28.0))

    return objs


# ==============================================================================
# 2. CURVED IZHMASH 6-SLOT CAPSULE-VENT POLYMER HANDGUARD + PERFORATED HEATSHIELD
#    1:1 Silhouette-Locked to Original SVD (Y = -498 .. -204 mm, tapered belly Z=13.4 -> 7.2 mm!)
# ==============================================================================
def build_handguard(col_body, mats):
    objs = []

    # 2A. Sculpted Front & Rear Stamped Steel Handguard Retainer Ferrules — LEVELED ON EXACT HORIZONTAL SPINE Z = 65.4 mm!
    bm_fer = bmesh.new()
    front_fer_xz = rounded_poly_2d([
        (CX - 13.8, 13.4), (CX + 13.8, 13.4),
        (CX + 16.9, 24.5), (CX + 16.9, 51.8),
        (CX + 10.6, 65.4), (CX - 10.6, 65.4),
        (CX - 16.9, 51.8), (CX - 16.9, 24.5),
    ], 5.2, 12)
    add_extruded_xz(bm_fer, front_fer_xz, -498.5, -483.5, bevel_caps=1.10, segs=3)
    # Authentic Starboard (-X) front handguard retainer locking lever & pivot boss!
    add_cyl_x(bm_fer, CX - 18.8, CX - 15.8, -491.0, 35.5, 3.8, segs=22, bevel=0.55)
    ret_lev_yz = rounded_poly_2d([(-494.0, 25.5), (-488.0, 25.5), (-487.5, 45.0), (-494.5, 45.0)], 1.6, 4)
    add_extruded_yz(bm_fer, ret_lev_yz, CX - 18.6, CX - 16.4, bevel_caps=0.60, segs=2)

    # Rear retainer ferrule sits DEAD-LEVEL at Z_top = 65.4 mm (flowing seamlessly into dust cover at Z_top = 65.2 mm!)
    rear_fer_xz = rounded_poly_2d([
        (CX - 14.5,  7.2), (CX + 14.5,  7.2),
        (CX + 17.0, 21.5), (CX + 17.0, 51.8),
        (CX + 11.4, 65.4), (CX - 11.4, 65.4),
        (CX - 17.0, 51.8), (CX - 17.0, 21.5),
    ], 4.6, 12)
    add_extruded_xz(bm_fer, rear_fer_xz, -217.5, -203.0, bevel_caps=1.10, segs=3)
    objs.append(finish_mesh(bm_fer, "SVD_Handguard_Ferrules", col_body, mats["stamped_steel"], smooth_deg=30.0))

    # 2B. Curved Brushed-Steel Perforated Inner Heatshield Liner (concentric curved sleeve visible through all 12 capsule vents!)
    bm_hs = bmesh.new()
    for sx in (-1.0, 1.0):
        for z0, z1 in ((23.8, 27.2), (35.5, 43.0), (52.5, 56.8)):
            r_list = []
            for y_v in (-478.0, -350.0, -220.0):
                r_list.append([
                    (CX + sx * 11.4, y_v, z0),
                    (CX + sx * 12.7, y_v, z0 + 0.5),
                    (CX + sx * 12.7, y_v, z1 - 0.5),
                    (CX + sx * 11.4, y_v, z1),
                ])
            add_loft_rings(bm_hs, r_list, True, True)
        for yb in range(-470, -224, 22):
            add_box(bm_hs, CX + sx * 11.4, CX + sx * 12.6, yb, yb + 5.8, 24.0, 56.5, bevel=0.35, segs=1)
    objs.append(finish_mesh(bm_hs, "SVD_Handguard_Heatshield", col_body, mats["machined_steel"], smooth_deg=28.0))

    # 2C. Smooth Curved Teardrop Izhmash Polymer Handguard (DEAD-LEVEL Z_top = 65.4 mm matching Dust Cover Z = 65.2 mm!)
    def hg_x_out(y, z):
        t_y = max(0.0, min(1.0, (y - (-484.0)) / 267.0))
        base_hw = 16.05 + 0.60 * (t_y ** 2.0)
        dz = (z - 39.2) / 26.5
        curve = math.sqrt(max(0.20, 1.0 - 0.30 * dz * dz))
        return base_hw * curve

    def hg_x_in(y, z):
        return hg_x_out(y, z) - 2.95

    bm_hg = bmesh.new()

    belly_ys = [-484.2, -430.0, -355.0, -290.0, -268.0, -245.0, -228.0, -217.2]
    belly_zb = [  13.4,   13.4,   13.4,   13.3,   12.0,    9.8,    8.0,    7.2]
    b_rings = []
    for y, zb in zip(belly_ys, belly_zb):
        zt = 26.2
        xo_t = hg_x_out(y, zt)
        xi_t = hg_x_in(y, zt)
        h_b = zt - zb
        outer_arc = []
        for k in range(13):
            th = pi + pi * (k / 12.0)
            ct, st = cos(th), sin(th)
            xv = CX + xo_t * math.copysign(abs(ct) ** 0.72, ct)
            zv = zt + h_b * math.copysign(abs(st) ** 0.72, st)
            outer_arc.append((xv, y, zv))
        inner_arc = [
            (CX + xi_t, y, zt),
            (CX + xi_t * 0.65, y, zb + 3.0),
            (CX - xi_t * 0.65, y, zb + 3.0),
            (CX - xi_t, y, zt),
        ]
        b_rings.append(outer_arc + inner_arc)
    add_loft_rings(bm_hg, b_rings, True, True)

    # Smooth 16-pt curved upper roof arch — DEAD-LEVEL HORIZONTAL Z_top = 65.4 mm!
    top_ys = [-484.2, -400.0, -310.0, -260.0, -217.2]
    top_zt = [  65.4,   65.4,   65.4,   65.4,   65.4]
    t_rings = []
    for y, zt in zip(top_ys, top_zt):
        zb = 52.8
        xo_b = hg_x_out(y, zb)
        xi_b = hg_x_in(y, zb)
        h_t = zt - zb
        outer_arc = []
        for k in range(13):
            th = pi - pi * (k / 12.0)
            ct, st = cos(th), sin(th)
            xv = CX + xo_b * math.copysign(abs(ct) ** 0.78, ct)
            zv = zb + h_t * math.copysign(abs(st) ** 0.78, st)
            outer_arc.append((xv, y, zv))
        inner_arc = [
            (CX + xi_b, y, zb),
            (CX + xi_b * 0.68, y, zt - 2.6),
            (CX - xi_b * 0.68, y, zt - 2.6),
            (CX - xi_b, y, zb),
        ]
        t_rings.append(outer_arc + inner_arc)
    add_loft_rings(bm_hg, t_rings, True, True)

    # Central divider rail + 6 TRUE CAPSULE/OVAL vents + Smooth Tapered Forward Izhmash Molding Ribs!
    for sx in (-1.0, 1.0):
        mid_ys = [-484.2, -415.0, -340.0, -270.0, -217.2]
        m_rings = []
        for y in mid_ys:
            m_rings.append([
                (CX + sx * hg_x_in(y, 34.4), y, 34.4),
                (CX + sx * hg_x_out(y, 34.4), y, 34.4),
                (CX + sx * hg_x_out(y, 37.0), y, 37.0),
                (CX + sx * hg_x_out(y, 39.5), y, 39.5),
                (CX + sx * hg_x_out(y, 42.0), y, 42.0),
                (CX + sx * hg_x_out(y, 44.6), y, 44.6),
                (CX + sx * hg_x_in(y, 44.6), y, 44.6),
            ])
        add_loft_rings(bm_hg, m_rings, True, True)

        _add_stadium_slot_wall_x(
            bm_hg, sx, -484.2, -217.2, 26.0, 34.6, hg_x_in, hg_x_out,
            slots_yz=[(-418.0, -386.0), (-366.0, -334.0), (-314.0, -282.0)],
        )
        _add_stadium_slot_wall_x(
            bm_hg, sx, -484.2, -217.2, 44.4, 53.0, hg_x_in, hg_x_out,
            slots_yz=[(-418.0, -386.0), (-366.0, -334.0), (-314.0, -282.0)],
        )

        # 9 Smoothly Tapered Rounded Izhmash Forward Molding Ribs cleanly spaced in Z = 19..54.5 mm
        for rz in (19.0, 22.5, 26.5, 30.2, 36.2, 39.5, 42.8, 48.5, 54.4):
            r_rings = []
            for uk in range(7):
                u = -1.0 + 2.0 * (uk / 6.0)
                y = -453.0 + 29.5 * u
                lift = 0.82 * ((1.0 - u * u) ** 0.50)
                xo = hg_x_out(y, rz)
                r_rings.append([
                    (CX + sx * (xo - 0.55), y, rz - 1.15),
                    (CX + sx * (xo + lift), y, rz - 0.55),
                    (CX + sx * (xo + lift), y, rz + 0.55),
                    (CX + sx * (xo - 0.55), y, rz + 1.15),
                ])
            add_loft_rings(bm_hg, r_rings, True, True)

    objs.append(finish_mesh(bm_hg, "SVD_Polymer_Handguard", col_body, mats["polyamide"], smooth_deg=32.0))
    return objs


# ==============================================================================
# 3. SLEEK MILLED RECEIVER w/ SCULPTED GRIP SOCKET & REAR TANG, SMOOTH 24-PT DUST COVER,
#    FORGED REAR SIGHT, FLUTED BOLT/HANDLE, FIXED SAFETY LEVER & CONTOURED MAG RELEASE
# ==============================================================================
def build_receiver_and_controls(col_body, col_bolt, col_trigger, col_safety, mats):
    objs = []

    # 3A. Sleek CNC Milled Forged Steel Receiver with Smooth Bezier Grip Underbelly & Rear Stock Tang!
    bm_rc = bmesh.new()

    # Smooth cubic-Bezier lower belly transition behind trigger guard (eliminates abrupt stair-step cliff!)
    grip_sweep_yz = cubic_bezier_2d((37.5, -5.6), (48.0, -5.4), (52.5, 5.8), (68.0, 8.4), n=10, include_end=True)
    lower_spine_yz = (
        [(-204.5, 7.2), (-170.0, 7.2), (-166.5, -2.8), (-65.5, -2.8), (-60.0, -5.6)]
        + grip_sweep_yz
        + [(98.5, 9.0), (100.0, 11.2), (100.0, 24.5), (-204.5, 24.5)]
    )
    add_extruded_yz(bm_rc, rounded_poly_2d(lower_spine_yz, 0.8, 2), CX - 14.7, CX + 14.7, bevel_caps=0.80, segs=2)

    # Left (+X) full-length upper wall & Right (-X) upper wall behind ejection port
    add_box(bm_rc, CX + 8.5, CX + 14.7, -204.5, 99.5, 23.0, 45.8, bevel=0.75, segs=2)
    add_box(bm_rc, CX - 14.7, CX - 8.5, -108.0, 99.5, 23.0, 45.8, bevel=0.75, segs=2)
    # Front trunnion collar (Y = -204.5 .. -184.0) & Chamfered Rear Trunnion Shoulder (Y = +74 .. +100.2)
    add_box(bm_rc, CX - 15.6, CX + 15.6, -204.5, -184.0,  7.4, 53.0, bevel=0.95, segs=2)
    # Rear trunnion seamlessly continues outer flank (16.05) with crisp square-chamfer match into low_rail_yz, then chamfers smoothly inward!
    rt_rings = []
    for y_rt, hw_rt, zb_rt, zt_rt, exp_rt in [
        ( 74.0, 16.05,  8.8, 45.8, 0.14),
        ( 95.5, 16.05,  8.9, 45.8, 0.16),
        ( 98.8, 15.35,  9.5, 45.2, 0.24),
        (100.6, 14.65, 10.6, 44.2, 0.30),
    ]:
        ring = []
        zm_r = 0.5 * (zb_rt + zt_rt)
        hz_r = 0.5 * (zt_rt - zb_rt)
        for k in range(24):
            a = tau * k / 24.0
            ca, sa = cos(a), sin(a)
            ring.append((
                CX + hw_rt * math.copysign(abs(ca) ** exp_rt, ca),
                y_rt,
                zm_r + hz_r * math.copysign(abs(sa) ** exp_rt, sa),
            ))
        rt_rings.append(ring)
    add_loft_rings(bm_rc, rt_rings, cap_start=True, cap_end=True)

    # Authentic Izhmash Milled Steel Upper Receiver Rear Tang (seated 100% flush onto flared polymer stock wrist — ZERO shadow crack!)
    tang_rings = []
    for y_tg, hw_tg, zb_tg, zt_tg in [
        ( 93.0, 7.6, 30.2, 38.4),
        (100.5, 7.2, 30.4, 37.6),
        (108.0, 6.2, 30.0, 36.0),
        (114.5, 4.6, 29.4, 34.2),
        (117.5, 2.2, 29.0, 32.6),
    ]:
        zm_t = 0.5 * (zb_tg + zt_tg)
        hz_t = 0.5 * (zt_tg - zb_tg)
        ring = []
        for k in range(14):
            a = tau * k / 14.0
            ca, sa = cos(a), sin(a)
            ring.append((
                CX + hw_tg * math.copysign(abs(ca) ** 0.50, ca),
                y_tg,
                zm_t + hz_t * math.copysign(abs(sa) ** 0.55, sa),
            ))
        tang_rings.append(ring)
    add_loft_rings(bm_rc, tang_rings, cap_start=True, cap_end=True)

    # Sleek Milled Receiver Flank Walls terminating cleanly at Y=95.5 (exact flush join into rt_rings — ZERO double-lip!)
    for sx in (-1.0, 1.0):
        xs = sorted([CX + sx * 14.5, CX + sx * 16.05])
        low_rail_yz = (
            [(-203.0, 7.3), (-169.5, 7.3), (-166.0, -2.4), (-65.5, -2.4), (-59.5, -5.2)]
            + cubic_bezier_2d((37.5, -5.2), (47.5, -5.0), (52.0, 6.0), (67.5, 8.6), n=8, include_end=True)
            + [(95.6, 8.9), (95.6, 13.8), (-203.0, 13.8)]
        )
        add_extruded_yz(bm_rc, rounded_poly_2d(low_rail_yz, 0.7, 2), xs[0], xs[1], bevel_caps=0.45, segs=2)
        if sx > 0:
            add_box(bm_rc, xs[0], xs[1], -203.0, 95.6, 39.2, 45.8, bevel=0.55, segs=2)
            for ya, yb in ((-203.0, -184.0), (-126.0, -108.0), (74.0, 95.6)):
                add_box(bm_rc, xs[0], xs[1], ya, yb, 13.5, 39.4, bevel=0.55, segs=2)
        else:
            add_box(bm_rc, xs[0], xs[1], -108.0, 95.6, 39.2, 45.8, bevel=0.55, segs=2)
            add_box(bm_rc, xs[0], xs[1], -203.0, -184.0, 13.5, 45.0, bevel=0.55, segs=2)
            add_box(bm_rc, xs[0], xs[1], -126.0, -108.0, 13.5, 24.5, bevel=0.55, segs=2)
            add_box(bm_rc, xs[0], xs[1],   74.0,   95.6, 13.5, 39.4, bevel=0.55, segs=2)

    # Sleek Chamfered Magazine Well Rim (Z = -5.8 .. +3.5 mm — ZERO hanging square brick!)
    mw_xz = rounded_poly_2d([
        (CX - 14.9, -5.8), (CX + 14.9, -5.8),
        (CX + 15.8,  3.5), (CX - 15.8,  3.5),
    ], 1.4, 4)
    add_extruded_xz(bm_rc, mw_xz, -168.0, -65.5, bevel_caps=0.85, segs=2)

    # Integral Left-Side Milled SVD Dovetail Optic Rail (+X side, Y = -124.0 .. +30.0)
    dt_xz = [
        (CX + 14.5, 17.5), (CX + 17.9, 17.5),
        (CX + 18.2, 20.5), (CX + 16.6, 22.8),
        (CX + 16.6, 39.2),
        (CX + 18.2, 41.5), (CX + 17.9, 44.5),
        (CX + 14.5, 44.5),
    ]
    add_extruded_xz(bm_rc, dt_xz, -124.0, -34.0, bevel_caps=0.45, segs=1)
    add_extruded_xz(bm_rc, dt_xz, -24.0,   30.0, bevel_caps=0.45, segs=1)

    # Compact Authentic Teardrop Milled Trigger Guard Bow (Y = -20 .. +41 mm, Z_bot = -42.3 mm — 1:1 Original!)
    tg_c = (
        [(-20.0, -5.0), (-20.0, -21.0)]
        + cubic_bezier_2d((-20.0, -21.0), (-19.5, -39.5), (-10.0, -41.2), ( 8.0, -41.2), n=12, include_end=False)
        + cubic_bezier_2d((  8.0, -41.2), ( 26.0, -41.2), ( 38.0, -37.5), (41.0, -18.0), n=12, include_end=True)
        + [(41.0, -4.0)]
    )
    tg_c = dedup_2d(tg_c, 0.2)
    tg_rings = []
    for i, (yc, zc) in enumerate(tg_c):
        p_prev = Vector(tg_c[max(0, i - 1)])
        p_next = Vector(tg_c[min(len(tg_c) - 1, i + 1)])
        t = (p_next - p_prev).normalized()
        n = Vector((-t.y, t.x))
        th = 1.75
        hw = 5.6
        tg_rings.append([
            (CX - hw + 0.8, yc - n.x*th, zc - n.y*th),
            (CX + hw - 0.8, yc - n.x*th, zc - n.y*th),
            (CX + hw,       yc - n.x*(th-0.6), zc - n.y*(th-0.6)),
            (CX + hw,       yc + n.x*(th-0.6), zc + n.y*(th-0.6)),
            (CX + hw - 0.8, yc + n.x*th, zc + n.y*th),
            (CX - hw + 0.8, yc + n.x*th, zc + n.y*th),
            (CX - hw,       yc + n.x*(th-0.6), zc + n.y*(th-0.6)),
            (CX - hw,       yc - n.x*(th-0.6), zc - n.y*(th-0.6)),
        ])
    add_loft_rings(bm_rc, tg_rings, cap_start=True, cap_end=True)

    # Sleek Contoured Trigger-Guard Rear Tang Collar (hugs guard bow tightly -> seamless transition to grip frontstrap!)
    tg_boss_yz = rounded_poly_2d([
        (37.5, -5.4), (44.0, -5.2), (44.0, -12.6), (39.5, -12.6), (37.5, -9.0),
    ], 1.8, 4)
    add_extruded_yz(bm_rc, tg_boss_yz, CX - 6.2, CX + 6.2, bevel_caps=0.95, segs=3)

    # Protective U-guard ears flanking magazine release paddle (chamfered rounded profile!)
    for sx in (-1.0, 1.0):
        xs = sorted([CX + sx * 6.5, CX + sx * 9.5])
        ear_yz = rounded_poly_2d([(-72.5, -2.5), (-56.0, -2.5), (-56.5, -18.5), (-71.0, -18.5)], 1.6, 4)
        add_extruded_yz(bm_rc, ear_yz, xs[0], xs[1], bevel_caps=0.55, segs=2)

    bm_cav = bmesh.new()
    add_box(bm_cav, CX - 11.0, CX + 11.0, -184.0, 68.0, 8.0, 44.5)
    objs.append(finish_mesh(bm_cav, "SVD_Receiver_Cavity", col_body, mats["cavity_dark"], smooth_deg=30.0, weighted=False))

    # Exact Legacy-matched Trigger Blade (Y = 10.5..18.2 mm, hw = 1.80 mm -> flush against Manny V9 right index finger pad!)
    bm_trb = bmesh.new()
    trig_pts  = cubic_bezier_2d((11.6, -5.0), (15.0, -14.0), (14.4, -23.5), (10.5, -30.5), n=12, include_end=True)
    trig_back = cubic_bezier_2d((13.6, -30.8), (17.6, -24.0), (18.2, -14.0), (15.2, -5.0), n=12, include_end=True)
    add_extruded_yz(bm_trb, trig_pts + trig_back, CX - 1.80, CX + 1.80, bevel_caps=0.48, segs=2)
    objs.append(finish_mesh(bm_trb, "SVD_Trigger_Blade", col_body, mats["machined_steel"], smooth_deg=26.0))

    bm_pins = bmesh.new()
    for py, pz, pr in [(-32.0, 10.5, 2.0), (10.0, 10.5, 2.0), (48.0, 16.5, 2.1), (-166.0, 18.0, 2.0), (-192.0, 32.0, 2.0)]:
        add_cyl_x(bm_pins, CX - 16.5, CX + 16.5, py, pz, pr, segs=22, bevel=0.38)
    # Recessed countersunk tang mounting screw on top of the steel rear tang!
    add_cyl_z(bm_pins, CX, 106.5, 34.8, 37.2, 2.35, segs=22, bevel=0.42)
    # Authentic rear recoil-spring guide-rod locking button protruding cleanly from dust-cover tail!
    add_box(bm_pins, CX - 4.4, CX + 4.4, 94.5, 102.2, 46.6, 51.8, bevel=0.85, segs=2)
    # Sculpted starboard dust-cover takedown latch (Y = 53 .. 92 mm)
    add_cyl_x(bm_pins, CX - 19.0, CX - 14.5, 56.0, 26.5, 4.9, segs=26, bevel=0.65)
    latch_yz = rounded_poly_2d([(53.0, 22.8), (90.5, 25.0), (92.0, 33.2), (76.0, 34.4), (53.0, 30.6)], 1.8, 5)
    add_extruded_yz(bm_pins, latch_yz, CX - 18.8, CX - 15.4, bevel_caps=0.65, segs=2)
    for kz in range(4):
        add_box(bm_pins, CX - 19.7, CX - 18.4, 81.5, 89.8, 26.4 + kz * 1.8, 27.5 + kz * 1.8, bevel=0.22, segs=1)
    objs.append(finish_mesh(bm_pins, "SVD_Receiver_PinsAndLatch", col_body, mats["machined_steel"], smooth_deg=26.0))
    objs.append(finish_mesh(bm_rc, "SVD_Milled_Receiver", col_body, mats["receiver_steel"], smooth_deg=28.0))

    # 3B. SMOOTH 24-POINT ARCHED STAMPED DUST COVER — LEVELED ON SAME HORIZONTAL LINE (Z_top = 65.2 mm vs Handguard 65.4 mm!)
    #     Authentic sleek Soviet SVD ogive dome (hw=14.1, exp_x=0.90, exp_z=0.92 -> 100% positive clearance under PSO-1 mount!)
    bm_dc = bmesh.new()
    dc_stations = [
        (-206.5, 13.65, 45.2, 64.4),  # tucks cleanly into rear ferrule / sight block at exact horizontal line!
        (-196.0, 14.05, 45.2, 65.2),
        (-108.0, 14.10, 45.2, 65.2),
        (  64.0, 14.10, 45.2, 65.2),
        (  77.0, 13.85, 45.2, 63.4),
        (  87.5, 13.35, 45.2, 58.2),
        (  95.0, 12.65, 45.2, 51.8),
        (  98.5, 11.95, 45.2, 47.0),
    ]
    n_dc_arc = 24
    dc_rings = []
    for y, hw, zb, zt in dc_stations:
        h_dc = max(1.2, zt - zb)
        ring = []
        for k in range(n_dc_arc):
            th = pi - pi * (k / (n_dc_arc - 1))  # pi -> 0
            ct, st = cos(th), sin(th)
            xv = CX + hw * math.copysign(abs(ct) ** 0.90, ct)
            zv = zb + h_dc * (abs(st) ** 0.92)
            ring.append((xv, y, zv))
        ring.append((CX + hw * 0.65, y, zb))
        ring.append((CX - hw * 0.65, y, zb))
        dc_rings.append(ring)
    add_loft_rings(bm_dc, dc_rings, True, True)

    # 3 Smooth Stamped Transverse Reinforcing Ribs tapering seamlessly into lower dust-cover skirt (ZERO bottom step!)
    for ry in (-78.0, -28.0, 24.0):
        rib_rings = []
        for dy, lift in ((-5.4, 0.0), (-2.6, 0.62), (0.0, 0.74), (2.6, 0.62), (5.4, 0.0)):
            zb = 45.4
            ring = []
            for k in range(n_dc_arc):
                th = pi - pi * (k / (n_dc_arc - 1))
                ct, st = cos(th), sin(th)
                env = (max(0.0, st) ** 0.88)
                hw = 14.10 + lift * 0.60 * env
                zt = 65.20 + lift * 0.42 * env
                h_dc = zt - zb
                xv = CX + hw * math.copysign(abs(ct) ** 0.90, ct)
                zv = zb + h_dc * (abs(st) ** 0.92)
                ring.append((xv, ry + dy, zv))
            ring.append((CX + 14.10 * 0.65, ry + dy, zb))
            ring.append((CX - 14.10 * 0.65, ry + dy, zb))
            rib_rings.append(ring)
        add_loft_rings(bm_dc, rib_rings, True, True)
    objs.append(finish_mesh(bm_dc, "SVD_Stamped_DustCover", col_body, mats["stamped_steel"], smooth_deg=36.0))

    # 3C. PRECISION MILLED IZHMASH SVD REAR TANGENT IRON SIGHT (CO-ALIGNED EXACTLY WITH FRONT SIGHT AT Z_sight = 75.80 mm!)
    #     - Flush forged base seated seamlessly on leveled Z = 65.4 mm upper spine (ZERO drop cliff!)
    #     - Sculpted side ramp walls + recessed leaf spring + flat graduation deck (Z = 73.60 mm for crisp 4K П..12 ladder!)
    #     - Authentic full-width rear aiming bar (Z_top = 75.80 mm) w/ precision center U-notch (1.70 mm wide x 1.50 mm deep,
    #       notch bottom Z = 74.30 mm, 30-deg anti-glare rear face — ZERO crude rabbit-ear nubs!)
    bm_rs = bmesh.new()
    # Forged twin side guard walls sweeping smoothly from handguard roof (Z=65.4) along authentic curved tangent profile!
    rs_wall_yz = (
        [(-268.0, 58.0), (-203.2, 58.0), (-203.2, 65.4)]
        + cubic_bezier_2d((-203.2, 65.4), (-204.2, 71.8), (-208.5, 73.4), (-216.0, 73.4), n=12, include_end=True)
        + [(-252.0, 73.4)]
        + cubic_bezier_2d((-252.0, 73.4), (-260.0, 72.8), (-265.5, 69.2), (-268.0, 65.4), n=12, include_end=True)
    )
    for sx in (-1.0, 1.0):
        xs = sorted([CX + sx * 6.5, CX + sx * 12.2])
        add_extruded_yz(bm_rs, rounded_poly_2d(rs_wall_yz, 1.1, 3), xs[0], xs[1], bevel_caps=0.65, segs=2)
    # Recessed internal elevation ramp bed & flat leaf spring channel (Z = 58.0 .. 70.0 mm)
    add_box(bm_rs, CX - 6.7, CX + 6.7, -267.0, -204.0, 58.0, 69.8, bevel=0.55, segs=2)
    # Authentic curved internal tangent elevation ramp block under the sight leaf
    ramp_yz = rounded_poly_2d([(-254.0, 69.4), (-212.0, 69.4), (-212.0, 71.2), (-232.0, 71.6), (-254.0, 70.4)], 0.6, 3)
    add_extruded_yz(bm_rs, ramp_yz, CX - 5.2, CX + 5.2, bevel_caps=0.35, segs=1)
    # Single coherent milled tangent sight leaf deck (flat top at EXACT Z = 73.60 mm for crisp 4K П..12 ladder engraving!)
    add_box(bm_rs, CX - 6.1, CX + 6.1, -263.5, -209.5, 70.8, 73.60, bevel=0.32, segs=2)
    # Crisp raised side elevation-stop rail borders along leaf flanks (leaving flat X=[-5.4..+5.4] graduation bed!)
    for sx in (-1.0, 1.0):
        xs = sorted([CX + sx * 5.4, CX + sx * 6.35])
        add_box(bm_rs, xs[0], xs[1], -262.0, -210.0, 73.3, 74.15, bevel=0.18, segs=1)
    # Integral Rear Aiming Blade with Precision Center U-Notch & 30-deg Anti-Glare Rear Slope (Z_top = 75.80 mm EXACT!)
    # Left & Right aiming bar shoulders flanking the 1.70 mm wide center U-notch (X = +-0.85 .. +-6.55 mm)
    blade_yz = rounded_poly_2d([
        (-211.2, 71.2), (-205.2, 71.2), (-204.4, 73.8), (-206.0, 75.80), (-209.4, 75.80), (-211.2, 73.6),
    ], 0.35, 3)
    add_extruded_yz(bm_rs, blade_yz, CX - 6.55, CX - 0.85, bevel_caps=0.20, segs=2)
    add_extruded_yz(bm_rs, blade_yz, CX + 0.85, CX + 6.55, bevel_caps=0.20, segs=2)
    # Crisp U-notch floor bridge between the two aiming shoulders (exact notch bottom Z = 74.30 mm -> 1.50 mm deep U-notch!)
    notch_floor_yz = rounded_poly_2d([
        (-211.2, 71.2), (-205.2, 71.2), (-205.2, 74.30), (-210.2, 74.30),
    ], 0.30, 2)
    add_extruded_yz(bm_rs, notch_floor_yz, CX - 1.15, CX + 1.15, bevel_caps=0.15, segs=1)
    objs.append(finish_mesh(bm_rs, "SVD_RearSight_Block", col_body, mats["receiver_steel"], smooth_deg=28.0))

    # Sculpted SVD Squeeze-Release Elevation Slider with LOW center trough (Z = 73.85 mm -> 100% unobstructed 1P sightline!)
    bm_rsl = bmesh.new()
    # Left & right slider jaws hugging leaf sides + thin underside bridge
    for sx in (-1.0, 1.0):
        xs = sorted([CX + sx * 6.0, CX + sx * 9.3])
        add_box(bm_rsl, xs[0], xs[1], -246.5, -236.5, 70.0, 74.55, bevel=0.45, segs=2)
    add_box(bm_rsl, CX - 6.4, CX + 6.4, -246.0, -237.0, 73.20, 73.85, bevel=0.20, segs=1)
    # Dual authentic knurled side squeeze-release buttons
    _add_knurled_cyl_x(bm_rsl, CX - 13.0, CX - 8.8, -241.5, 72.3, 1.95, 2.28, n_teeth=16)
    _add_knurled_cyl_x(bm_rsl, CX +  8.8, CX + 13.0, -241.5, 72.3, 1.95, 2.28, n_teeth=16)
    # Flush front sight-leaf pivot hinge pin
    add_cyl_x(bm_rsl, CX - 12.6, CX + 12.6, -261.5, 70.8, 1.45, segs=18, bevel=0.25)
    objs.append(finish_mesh(bm_rsl, "SVD_RearSight_Slider", col_body, mats["machined_steel"], smooth_deg=28.0))

    # 3D. Sculpted Fluted Hardened-Steel Bolt Carrier & Organic Swept Upturned Charging Handle!
    bm_bc = bmesh.new()
    bc_xz = rounded_poly_2d([
        (CX - 15.2, 24.5), (CX - 6.0, 24.5),
        (CX - 6.0, 44.8),  (CX - 13.6, 44.8),
        (CX - 15.6, 39.5), (CX - 15.6, 29.0),
    ], 1.4, 4)
    add_extruded_xz(bm_bc, bc_xz, -202.0, -110.0, bevel_caps=0.85, segs=2)
    # Sculpted upper & lower guide rails creating a genuine machined lightening flute along the visible flank!
    bc_rail_hi_yz = rounded_poly_2d([(-198.0, 37.6), (-113.5, 37.6), (-113.5, 43.2), (-198.0, 43.2)], 1.2, 3)
    bc_rail_lo_yz = rounded_poly_2d([(-198.0, 25.0), (-113.5, 25.0), (-113.5, 30.0), (-198.0, 30.0)], 1.2, 3)
    add_extruded_yz(bm_bc, bc_rail_hi_yz, CX - 16.35, CX - 14.7, bevel_caps=0.55, segs=2)
    add_extruded_yz(bm_bc, bc_rail_lo_yz, CX - 16.35, CX - 14.7, bevel_caps=0.55, segs=2)
    # Forward piston stem boss
    add_box(bm_bc, CX - 15.8, CX - 10.0, -208.0, -192.0, 26.5, 42.0, bevel=0.80, segs=2)
    objs.append(finish_mesh(bm_bc, "SVD_BoltCarrier", col_bolt, mats["machined_steel"], smooth_deg=28.0))

    # Organic 9-station swept upturned Izhmash charging handle with flared root fillet (zero abrupt tube step!)
    bm_ch = bmesh.new()
    ch_stations = [
        (CX - 14.8, -193.0, 34.4, 7.2, 5.2),   # flared forged root hugging bolt carrier!
        (CX - 16.8, -192.8, 34.5, 5.6, 4.0),
        (CX - 19.8, -192.6, 34.8, 4.6, 3.2),
        (CX - 24.0, -192.3, 35.4, 4.2, 2.9),
        (CX - 28.5, -192.1, 36.4, 4.2, 2.8),
        (CX - 32.2, -192.0, 37.6, 4.6, 3.0),
        (CX - 35.0, -192.0, 38.9, 4.5, 2.8),
        (CX - 36.6, -192.0, 39.8, 3.4, 2.1),
    ]
    ch_rings_eq = []
    for x, cy, cz, hy, hz in ch_stations:
        ring = []
        for k in range(20):
            a = tau * k / 20.0
            ca, sa = cos(a), sin(a)
            ring.append((x, cy + math.copysign(abs(ca)**0.62, ca)*hy, cz + math.copysign(abs(sa)**0.62, sa)*hz))
        ch_rings_eq.append(ring)
    add_loft_rings(bm_ch, ch_rings_eq, cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_ch, "SVD_ChargingHandle", col_bolt, mats["machined_steel"], smooth_deg=32.0))

    # 3E. FIXED Oversized Stamped SVD Safety Lever (100% physically attached folded thumb-shelf — ZERO floating bar!)
    bm_sf = bmesh.new()
    add_cyl_x(bm_sf, CX - 19.0, CX - 14.8, 10.0, 16.0, 8.2, segs=32, bevel=0.80)
    add_cyl_x(bm_sf, CX - 19.7, CX - 18.2, 10.0, 16.0, 4.2, segs=24, bevel=0.45)
    # Single continuous stamped lever arm sweeping smoothly forward toward П/О detent notches!
    arm_yz = rounded_poly_2d([
        ( 12.0, 10.5), (  4.0, 10.5), (-30.0, 21.5), (-62.0, 32.0),
        (-88.5, 32.5), (-90.0, 35.5), (-88.5, 38.4), (-60.5, 38.4), (-28.5, 28.2), (12.0, 21.5),
    ], 1.8, 4)
    add_extruded_yz(bm_sf, arm_yz, CX - 18.6, CX - 15.6, bevel_caps=0.58, segs=2)
    # Stamped longitudinal stiffening bead cleanly centered on the arm
    rib_yz = rounded_poly_2d([
        (-2.0, 14.6), (-60.0, 33.8), (-84.5, 34.4), (-84.5, 36.8), (-60.0, 36.5), (-2.0, 17.6),
    ], 0.85, 3)
    add_extruded_yz(bm_sf, rib_yz, CX - 19.4, CX - 18.2, bevel_caps=0.32, segs=1)
    # ATTACHED folded ergonomic thumb-shelf projecting smoothly outward DIRECTLY along the lower edge of the arm!
    # At Y=-56..-32, arm lower edge runs from (-32, 22.1) to (-56, 30.0) -> shelf hugs & projects seamlessly outward!
    shelf_rings = []
    for t_s in (0.0, 0.14, 0.50, 0.86, 1.0):
        y_s = -32.0 + (-56.0 - (-32.0)) * t_s
        z_arm_lo = 22.2 + (30.1 - 22.2) * t_s
        out_ext = 21.8 if (0.14 <= t_s <= 0.86) else 19.2
        shelf_rings.append([
            (CX - 16.4,   y_s, z_arm_lo + 3.2),
            (CX - 16.4,   y_s, z_arm_lo - 0.6),
            (CX - out_ext, y_s, z_arm_lo - 0.9),
            (CX - out_ext, y_s, z_arm_lo + 2.4),
        ])
    add_loft_rings(bm_sf, shelf_rings, cap_start=True, cap_end=True)
    # Circular recessed detent dimple tip at Y = -81.0 mm
    add_cyl_x(bm_sf, CX - 19.3, CX - 17.5, -81.0, 35.4, 1.85, segs=18, bevel=0.35)
    objs.append(finish_mesh(bm_sf, "SVD_SafetyLever", col_safety, mats["stamped_steel"], smooth_deg=28.0))

    # 3F. Contoured Magazine Release Paddle (sculpted angled tactile ribs, zero blocky Lego steps!)
    bm_mr = bmesh.new()
    paddle_yz = rounded_poly_2d([
        (-74.5, -7.5), (-61.5, -7.5), (-59.5, -34.5), (-67.5, -36.5), (-72.5, -22.0),
    ], 1.4, 4)
    add_extruded_yz(bm_mr, paddle_yz, CX - 4.8, CX + 4.8, bevel_caps=0.60, segs=2)
    for k in range(5):
        zk = -32.2 + k * 3.5
        # Smooth tapered serration bar contoured flush across paddle spine
        sr_rings = []
        for x_v, lift in ((CX - 4.6, 0.0), (CX - 3.6, 1.05), (CX + 3.6, 1.05), (CX + 4.6, 0.0)):
            sr_rings.append([
                (x_v, -60.2, zk - 1.15),
                (x_v, -60.2 + lift, zk - 0.55),
                (x_v, -60.2 + lift, zk + 0.55),
                (x_v, -60.2, zk + 1.15),
            ])
        add_loft_rings(bm_mr, sr_rings, cap_start=True, cap_end=True)
    add_cyl_x(bm_mr, CX - 10.2, CX + 10.2, -67.5, -13.5, 1.55, segs=18, bevel=0.25)
    objs.append(finish_mesh(bm_mr, "SVD_MagRelease_Paddle", col_trigger, mats["machined_steel"], smooth_deg=28.0))

    return objs


# ==============================================================================
# 4. 360-DEGREE CLOSED-LOOP MONOBLOC GRIP + SKELETON STOCK w/ SEAMLESS RECEIVER-MATED COLLAR,
#    COMPACT SADDLE-LEATHER CHEEK PAD & FLUSH TAPERED EPDM BUTTPAD
# ==============================================================================
def _eval_poly_chain(pts, t):
    pts = [Vector(p) for p in pts]
    if len(pts) == 1:
        return pts[0]
    lens = [0.0]
    for i in range(1, len(pts)):
        lens.append(lens[-1] + (pts[i] - pts[i - 1]).length)
    total = max(1e-6, lens[-1])
    target = max(0.0, min(1.0, t)) * total
    for i in range(1, len(pts)):
        if lens[i] >= target - 1e-9:
            seg = max(1e-6, lens[i] - lens[i - 1])
            u = (target - lens[i - 1]) / seg
            return pts[i - 1].lerp(pts[i], u)
    return pts[-1]


def _smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _add_flush_butt_loft(bm, y_stations, z_bot=-84.6, z_top=53.6, n_ring=36):
    rings = []
    for y_fn, hw_scale, z_in_top, z_in_bot, exp_x, exp_z in y_stations:
        zt = z_top - z_in_top
        zb = z_bot + z_in_bot
        zm = 0.5 * (zt + zb)
        hz = max(4.0, 0.5 * (zt - zb))
        hw = 12.05 * hw_scale
        ring = []
        for k in range(n_ring):
            a = tau * k / n_ring
            ca, sa = cos(a), sin(a)
            z_val = zm + hz * math.copysign(abs(sa) ** exp_z, sa)
            x_val = CX + hw * math.copysign(abs(ca) ** exp_x, ca)
            y_val = y_fn(z_val, ca, sa)
            ring.append((x_val, y_val, z_val))
        rings.append(ring)
    return add_loft_rings(bm, rings, cap_start=True, cap_end=True)


def build_grip_and_stock(col_grip, col_stock, mats):
    objs = []

    # --------------------------------------------------------------------------
    # 4A + 4B. TRUE 360-DEGREE CLOSED-LOOP ALL-QUAD MONOBLOC GRIP + SKELETON STOCK!
    #   V2 SEAMLESS RECEIVER-MATED COLLAR:
    #     - Phase 0 (Grip): ergonomic palm swell (hw=11.95..12.65) sweeping cleanly into trigger-guard web (41.2, -5.2),
    #       flaring smoothly up to hw=14.45 mm right beneath receiver underside -> ZERO 3.5 mm box overhang!
    #     - Phase 1 (Receiver-Tang Collar -> Upper Stock Wrist):
    #       * Hugs flush along receiver underside & rear trunnion shoulder (Y=96..102: hw=14.75 mm, Z_top=36.8 mm,
    #         cross-section morphs smoothly from squircle exp=0.46 to organic oval exp=0.86!)
    #       * Flows smoothly beneath the steel upper receiver rear tang (Y=95..116) via silky S-curve down to
    #         cheek-pad upper beam (Y=150, hw=11.75 mm, Z_top=31.6 mm) -> ZERO pipe-jammed-in-flat-wall cliff!
    #     - Shared unbroken 360-deg closed-loop split custom normals (`keep_custom_normals=1`) -> 0.000 mm & <0.02 deg seam!
    # --------------------------------------------------------------------------
    phases = [
        # Phase 0: 1:1 Manny V9 Glove-Fit Pistol Grip (strictly slim inside closed hand, ZERO thumb/knuckle/web clip!)
        (
            cubic_bezier_2d((73.2, -87.0), (71.5, -60.0), (60.5, -30.0), (41.2, -4.5), n=22, include_end=True),
            cubic_bezier_2d((130.5, -58.0), (113.5, -40.0), (105.0, -20.0), (105.5,  2.5), n=22, include_end=True),
            22, 11.40, 13.75, "grip",
        ),
        # Phase 1: Seamless Receiver-Hugging Polymer Saddle -> Flared Rear Trunnion Collar (ABOVE Manny thumb!) -> Organic Upper Stock Neck
        (
            cubic_bezier_2d((41.2, -4.5), (56.0, 27.5), (96.0, 41.2), (150.0, 31.6), n=26, include_end=True),
            cubic_bezier_2d((105.5,  2.5), (111.0,  8.8), (126.0,  7.8), (150.0,  7.5), n=26, include_end=True),
            26, 13.75, 11.75, "upper_blend",
        ),
        # Phase 2: Sturdy Straight Upper Beam under Cheek Pad (Y=150..268, Z=+7.5..+31.6)
        (
            [(150.0, 31.6), (209.0, 31.6), (268.0, 32.0)],
            [(150.0,  7.5), (209.0,  7.5), (268.0,  7.5)],
            14, 11.75, 11.75, "upper_beam",
        ),
        # Phase 3: Authoritative Organic Upper Comb Sweep to Sniper Heel (Y=331.5, Z=+54.3)
        (
            cubic_bezier_2d((268.0, 32.0), (288.0, 35.5), (311.0, 49.0), (331.5, 54.3), n=20, include_end=True),
            cubic_bezier_2d((268.0,  7.5), (285.0,  6.5), (294.5,  0.5), (294.5, -9.0), n=20, include_end=True),
            20, 11.75, 12.18, "comb_flare",
        ),
        # Phase 4: Full-Height Rear Buttstock Shoulder Web (O glides flush along Y=331.5!)
        (
            [(331.5, 54.3), (331.5, 12.0), (331.5, -34.0), (331.5, -85.0)],
            cubic_bezier_2d((294.5, -9.0), (296.5, -21.0), (296.5, -35.0), (294.0, -47.5), n=24, include_end=True),
            24, 12.18, 12.18, "rear_web",
        ),
        # Phase 5: Smooth Organic Lower Toe -> Horizontal Lower Strut
        (
            cubic_bezier_2d((331.5, -85.0), (312.0, -84.2), (291.0, -81.6), (270.0, -81.0), n=20, include_end=True),
            cubic_bezier_2d((294.0, -47.5), (291.5, -56.5), (283.5, -60.8), (270.0, -61.0), n=20, include_end=True),
            20, 12.18, 11.15, "lower_toe",
        ),
        # Phase 6: Straight Confident Horizontal Lower Strut (Exact Original Blue Z=-81..-61 mm!)
        (
            [(270.0, -81.0), (208.0, -81.0), (148.0, -81.0)],
            [(270.0, -61.0), (208.0, -61.0), (148.0, -61.0)],
            16, 11.15, 11.35, "lower_strut",
        ),
        # Phase 7: Silky G2 Monobloc Heel Sweep closing DIRECTLY into Phase 0 t=0 (ZERO step/seam & Manny pinky-clear!)
        (
            cubic_bezier_2d((148.0, -81.0), (125.0, -81.4), (99.0, -85.4), (73.2, -87.0), n=18, include_end=True),
            cubic_bezier_2d((148.0, -61.0), (141.0, -61.0), (135.0, -60.2), (130.5, -58.0), n=18, include_end=True),
            18, 11.35, 11.40, "heel_blend",
        ),
    ]

    st_samples = []
    idx_hi = None  # clean modular split ring right behind rear receiver tang collar (Y_o ~ 110 mm)
    idx_lo = None  # clean modular split ring at rear grip heel (Y_o ~ 129 mm)
    for p_idx, (o_poly, i_poly, n_seg, hw0, hw1, tag) in enumerate(phases):
        start_k = 0 if p_idx == 0 else 1
        end_k = n_seg if p_idx < len(phases) - 1 else (n_seg - 1)
        for k in range(start_k, end_k + 1):
            t = k / n_seg
            o_pt = _eval_poly_chain(o_poly, t)
            i_pt = _eval_poly_chain(i_poly, t)
            fl = 0.0
            hol = 0.0
            sq_blend = 0.0  # squircle receiver-mating shoulder morph (0=organic oval, 1=receiver-matched squircle!)
            if tag == "grip":
                # Keep shaft strictly slim inside Manny V9 closed hand (hw=11.40..11.80 mm),
                # flaring smoothly ONLY above Manny's thumb web (t > 0.84 -> hw=14.45 mm flush under receiver)!
                palm = 11.40 + 0.36 * math.sin(pi * min(1.0, t * 1.15))
                top_flare = 2.75 * (_smoothstep(0.82, 1.0, t) ** 1.30)
                hw = palm + top_flare
                sq_blend = 0.68 * _smoothstep(0.84, 1.0, t)
            elif tag == "upper_blend":
                # Peak width (14.70 mm) & squircle bevel right at rear receiver trunnion (t=0.35..0.52, Y~94..104 mm),
                # then smooth graceful S-taper down to cheek-pad upper beam (11.75 mm at t=1.0)!
                base_hw = 14.00 + (11.75 - 14.00) * _smoothstep(0.32, 1.0, t)
                collar_bump = 0.72 * math.exp(-((t - 0.36) / 0.24) ** 2)
                hw = min(14.75, base_hw + collar_bump)
                sq_blend = 0.68 * (1.0 - _smoothstep(0.35, 0.85, t))
            elif tag == "rear_web":
                hw = 12.18
                edge_t = min(t, 1.0 - t)
                fl = 0.55 + 0.45 * _smoothstep(0.0, 0.16, edge_t)
                hol = 0.80 * math.sin(pi * t)
            elif tag == "comb_flare":
                hw = hw0 + (hw1 - hw0) * _smoothstep(0.0, 1.0, t)
                fl = 0.55 * _smoothstep(0.65, 1.0, t)
            elif tag == "lower_toe":
                hw = hw0 + (hw1 - hw0) * _smoothstep(0.0, 1.0, t)
                fl = 0.55 * (1.0 - _smoothstep(0.0, 0.35, t))
            else:
                hw = hw0 + (hw1 - hw0) * _smoothstep(0.0, 1.0, t)
            cur_idx = len(st_samples)
            st_samples.append((o_pt, i_pt, hw, fl, hol, sq_blend, tag))
            if tag == "upper_blend" and idx_hi is None and o_pt.x >= 109.5:
                idx_hi = cur_idx
            if tag == "heel_blend" and idx_lo is None and o_pt.x <= 129.0:
                idx_lo = cur_idx

    # Light Laplacian smoothing (2 passes) along closed loop (preserving flush buttwall!) for C2 curvature flow!
    n_st = len(st_samples)
    for _ in range(2):
        nxt = []
        for idx in range(n_st):
            o0, i0, hw0, fl0, hol0, sq0, tag0 = st_samples[idx]
            if tag0 == "rear_web":
                nxt.append(st_samples[idx])
                continue
            op, ip, hwp, _, _, sqp, _ = st_samples[(idx - 1) % n_st]
            on, in_, hwn, _, _, sqn, _ = st_samples[(idx + 1) % n_st]
            o_sm  = o0 * 0.54 + (op + on) * 0.23
            i_sm  = i0 * 0.54 + (ip + in_) * 0.23
            hw_sm = hw0 * 0.54 + (hwp + hwn) * 0.23
            sq_sm = sq0 * 0.54 + (sqp + sqn) * 0.23
            nxt.append((o_sm, i_sm, hw_sm, fl0, hol0, sq_sm, tag0))
        st_samples = nxt

    n_cs = 36
    mono_rings = []
    for o_pt, i_pt, hw, fl, hol, sq, tag in st_samples:
        mid = 0.5 * (o_pt + i_pt)
        half_vec = 0.5 * (o_pt - i_pt)
        # Blend outer shape smoothly between organic oval (0.86), receiver-matched squircle (0.50), and flat buttplate (0.20)!
        e_out_u = (0.86 * (1.0 - sq) + 0.52 * sq) * (1.0 - fl) + 0.20 * fl
        e_out_x = (0.86 * (1.0 - sq) + 0.46 * sq) * (1.0 - fl) + 0.34 * fl
        e_in    = 0.88 * (1.0 - sq) + 0.62 * sq
        ring = []
        for k in range(n_cs):
            a = tau * k / n_cs
            ca, sa = cos(a), sin(a)
            if ca >= 0.0:
                u_val = (ca ** e_out_u)
                x_raw = math.copysign(abs(sa) ** e_out_x, sa)
            else:
                u_val = -((-ca) ** e_in)
                x_raw = math.copysign(abs(sa) ** e_in, sa)
            hollow_mod = 0.0
            if hol > 1e-4 and (-0.60 < u_val < 0.65):
                u_n = (u_val + 0.60) / 1.25
                hollow_mod = -hol * (math.sin(pi * u_n) ** 1.4) * (abs(sa) ** 1.6)
            x_val = CX + x_raw * max(1.0, hw + hollow_mod)
            yz_pt = mid + half_vec * u_val
            ring.append(Vector((x_val, yz_pt.x, yz_pt.y)))
        mono_rings.append(ring)

    # Compute EXACT area-weighted smooth vertex normals on the UNBROKEN 360-deg closed loop!
    v_norms = [[Vector((0.0, 0.0, 0.0)) for _ in range(n_cs)] for _ in range(n_st)]
    for i in range(n_st):
        in_ = (i + 1) % n_st
        r0 = mono_rings[i]
        r1 = mono_rings[in_]
        for k in range(n_cs):
            kn = (k + 1) % n_cs
            p00, p01, p11, p10 = r0[k], r0[kn], r1[kn], r1[k]
            fn = (p10 - p00).cross(p01 - p00) + (p11 - p10).cross(p01 - p10)
            v_norms[i][k]    += fn
            v_norms[i][kn]   += fn
            v_norms[in_][kn] += fn
            v_norms[in_][k]  += fn
    test_i = next(idx for idx, s in enumerate(st_samples) if s[6] == "rear_web")
    flip_winding = v_norms[test_i][0].y < 0.0
    for i in range(n_st):
        for k in range(n_cs):
            nrm = v_norms[i][k]
            if flip_winding:
                nrm = -nrm
            v_norms[i][k] = nrm.normalized() if nrm.length > 1e-9 else Vector((1.0, 0.0, 0.0))

    def _build_monobloc_half(name, col, mat, quad_indices):
        verts = []
        v_nrm_list = []
        idx_map = {}
        faces = []
        for i in quad_indices:
            in_ = (i + 1) % n_st
            for ri in (i, in_):
                for k in range(n_cs):
                    key = (ri, k)
                    if key not in idx_map:
                        idx_map[key] = len(verts)
                        verts.append(mono_rings[ri][k] * S)
                        v_nrm_list.append(v_norms[ri][k])
            for k in range(n_cs):
                kn = (k + 1) % n_cs
                q = (idx_map[(i, k)], idx_map[(in_, k)], idx_map[(in_, kn)], idx_map[(i, kn)])
                faces.append(tuple(reversed(q)) if flip_winding else q)
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in verts], [], faces)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()
        me.normals_split_custom_set_from_vertices([tuple(n) for n in v_nrm_list])
        ob = bpy.data.objects.new(name, me)
        ob["keep_custom_normals"] = 1
        col.objects.link(ob)
        ob.data.materials.append(mat)
        return ob

    grip_q  = list(range(idx_lo, n_st)) + list(range(0, idx_hi))
    stock_q = list(range(idx_hi, idx_lo))
    objs.append(_build_monobloc_half("SVD_RetainedGrip_Body", col_grip, mats["polyamide"], grip_q))
    objs.append(_build_monobloc_half("SVD_FactoryStock_Frame", col_stock, mats["polyamide"], stock_q))

    # Recessed Modular Cut Interface Caps — inset strictly 0.95 mm INWARD along exact surface normal (-v_norms)!
    bm_cut = bmesh.new()
    for cut_idx in (idx_hi, idx_lo):
        ring_c = mono_rings[cut_idx]
        nrm_c  = v_norms[cut_idx]
        p_prev = sum(mono_rings[(cut_idx - 1) % n_st], Vector((0.0, 0.0, 0.0))) / n_cs
        p_next = sum(mono_rings[(cut_idx + 1) % n_st], Vector((0.0, 0.0, 0.0))) / n_cs
        in_dir = (p_prev - p_next).normalized() if cut_idx == idx_hi else (p_next - p_prev).normalized()
        r_a = [p - n * 0.95 + in_dir * 0.85 for p, n in zip(ring_c, nrm_c)]
        r_b = [p - n * 1.35 + in_dir * 2.10 for p, n in zip(ring_c, nrm_c)]
        add_loft_rings(bm_cut, [[tuple(p) for p in r_a], [tuple(p) for p in r_b]], cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_cut, "SVD_StockCut_InterfaceCap", col_grip, mats["polyamide"], smooth_deg=26.0))

    # 9 Softly Tapered Ergonomic Molded Horizontal Grip Ribs (conformed strictly onto Phase 0 grip flank!)
    grip_flank = []
    for o_pt, i_pt, hw, _, _, _, tag in st_samples:
        if tag == "grip":
            z_mid = 0.5 * (o_pt.y + i_pt.y)
            grip_flank.append((z_mid, o_pt.x, i_pt.x, hw))
    grip_flank.sort(key=lambda r: r[0])

    def grip_interp(z):
        for i in range(len(grip_flank) - 1):
            z0, yf0, yb0, hw0 = grip_flank[i]
            z1, yf1, yb1, hw1 = grip_flank[i + 1]
            if z0 <= z <= z1:
                t = (z - z0) / max(1e-6, z1 - z0)
                return yf0 + (yf1 - yf0) * t, yb0 + (yb1 - yb0) * t, hw0 + (hw1 - hw0) * t
        return grip_flank[len(grip_flank) // 2][1:]

    bm_chk = bmesh.new()
    for sx in (-1.0, 1.0):
        for k in range(9):
            zp = -17.0 - k * 5.5
            yf, yb, hw = grip_interp(zp)
            ym = 0.5 * (yf + yb) - 1.2
            env = math.sin(pi * (k + 1.0) / 10.0) ** 0.55
            hy = (0.33 * (yb - yf)) * (0.66 + 0.34 * env)
            r_rings = []
            for uk in range(7):
                u = -1.0 + 2.0 * (uk / 6.0)
                yv = ym + hy * u
                x_wall = hw * max(0.70, (1.0 - (u * 0.44) ** 2) ** 0.52)
                lift = 0.40 * ((1.0 - u * u) ** 0.58)
                r_rings.append([
                    (CX + sx * (x_wall - 0.65), yv, zp - 1.12),
                    (CX + sx * (x_wall + lift), yv, zp - 0.54),
                    (CX + sx * (x_wall + lift), yv, zp + 0.54),
                    (CX + sx * (x_wall - 0.65), yv, zp + 1.12),
                ])
            add_loft_rings(bm_chk, r_rings, cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_chk, "SVD_RetainedGrip_TexturePanel", col_grip, mats["poly_checkered"], smooth_deg=38.0))

    # Rear Vertical Brushed-Steel Sling-Swivel Bar with Sleek Tapered Escutcheon Cups (Exact Original Y = 286 mm!)
    bm_sl = bmesh.new()
    add_cyl_z(bm_sl, CX, 286.0, -63.0, 9.5, 2.25, segs=24, bevel=0.35)
    # Sleek tapered steel swivel cups flush-seated into upper & lower inner thumbhole walls (replaces chunky drum collars!)
    for z_lo, z_mid, z_hi, r_wide, r_nar in (
        (-63.8, -60.2, -57.2, 3.35, 2.55),
        (  3.2,   6.2,   9.8, 2.55, 3.35),
    ):
        cup_rings = []
        for z_v, r_v in ((z_lo, r_wide), (z_mid, 0.5 * (r_wide + r_nar)), (z_hi, r_nar)):
            cup_rings.append([(CX + r_v * cos(tau * j / 24), 286.0 + r_v * sin(tau * j / 24), z_v) for j in range(24)])
        add_loft_rings(bm_sl, cup_rings, cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_sl, "SVD_FactoryStock_SlingBar", col_stock, mats["machined_steel"], smooth_deg=32.0))

    # --------------------------------------------------------------------------
    # 4C. COMPACT FLUSH-SEATED ROUNDED STEEL SADDLE & FULL-GRAIN LEATHER CHEEK PAD!
    # --------------------------------------------------------------------------
    bm_cc = bmesh.new()
    y_mid_cp = 210.0
    saddle_z_stations = [
        ( 5.8, 52.5, 11.4,  8.5),
        ( 8.2, 56.8, 13.5, 10.5),
        (12.2, 59.8, 14.6, 12.0),
        (17.5, 61.5, 15.05, 13.2),
        (27.0, 62.0, 15.10, 13.8),
        (37.5, 62.0, 15.10, 14.0),
        (41.8, 61.8, 15.05, 14.0),
        (43.8, 61.2, 14.80, 13.8),
        (44.4, 60.0, 14.05, 13.2),
    ]
    n_sd_ring = 48
    sd_rings = []
    for zs, hly, hwx, r_c in saddle_z_stations:
        r_eff = min(r_c, hwx - 0.4, hly - 2.0)
        hy_s = max(1.0, hly - r_eff)
        hx_s = max(0.2, hwx - r_eff)
        ring = []
        n_q = n_sd_ring // 4
        for k in range(n_q):
            t = k / n_q
            ring.append((CX + hwx, y_mid_cp - hy_s + 2.0 * hy_s * t, zs))
        for k in range(n_q):
            th = pi * k / n_q
            ring.append((CX + hx_s * (1.0 if cos(th) >= 0 else -1.0) * abs(cos(th)) + r_eff * cos(th),
                         y_mid_cp + hy_s + r_eff * sin(th), zs))
        for k in range(n_q):
            t = k / n_q
            ring.append((CX - hwx, y_mid_cp + hy_s - 2.0 * hy_s * t, zs))
        for k in range(n_q):
            th = pi + pi * k / n_q
            ring.append((CX + hx_s * (1.0 if cos(th) >= 0 else -1.0) * abs(cos(th)) + r_eff * cos(th),
                         y_mid_cp - hy_s + r_eff * sin(th), zs))
        sd_rings.append(ring)
    add_loft_rings(bm_cc, sd_rings, cap_start=True, cap_end=True)

    for sx in (-1.0, 1.0):
        bead_pts = rounded_poly_2d([
            (162.0, 31.4), (258.0, 31.4), (258.0, 35.6), (162.0, 35.6),
        ], 2.05, segs=8)
        v_in  = [bm_cc.verts.new((CX + sx * 14.55, y, z)) for y, z in bead_pts]
        v_out = [bm_cc.verts.new((CX + sx * 15.50, y, z)) for y, z in bead_pts]
        nb = len(bead_pts)
        try:
            f_out = bm_cc.faces.new(v_out if sx > 0 else list(reversed(v_out)))
            bm_cc.faces.new(list(reversed(v_in)) if sx > 0 else v_in)
        except ValueError:
            f_out = None
        for i in range(nb):
            j = (i + 1) % nb
            if sx > 0:
                bm_cc.faces.new((v_in[i], v_in[j], v_out[j], v_out[i]))
            else:
                bm_cc.faces.new((v_out[i], v_out[j], v_in[j], v_in[i]))
        if f_out:
            bmesh.ops.bevel(bm_cc, geom=list(f_out.edges), offset=0.80, offset_type='OFFSET',
                            segments=3, profile=0.5, affect='EDGES', clamp_overlap=True)
    objs.append(finish_mesh(bm_cc, "SVD_CheekPad_SteelClamp", col_stock, mats["stamped_steel"], smooth_deg=42.0))

    # Sculpted SVD Hinged Cheek-Pad Clasp Bail, Cam Pivot & Domed Rivets
    bm_cr = bmesh.new()
    for sx in (-1.0, 1.0):
        for ry in (163.0, 257.0):
            add_rivet_domed_x(bm_cr, CX + sx * 14.85, ry, 38.8, sign_x=sx, r=1.95, h=1.05, segs=20)
    # Hinge pin & contoured spring-loaded cam release paddle on port (+X) flank
    add_cyl_x(bm_cr, CX + 14.2, CX + 18.0, 212.0, 17.6, 2.35, segs=22, bevel=0.58)
    clasp_yz = rounded_poly_2d([
        (182.0, 15.0), (214.0, 15.0), (215.5, 20.4), (186.0, 20.6), (180.5, 18.2),
    ], 2.2, segs=8)
    add_extruded_yz(bm_cr, clasp_yz, CX + 14.9, CX + 17.4, bevel_caps=0.90, segs=3)
    # Thumb catch lip at forward end of clasp
    add_box(bm_cr, CX + 16.4, CX + 18.4, 181.5, 188.0, 15.6, 19.8, bevel=0.65, segs=2)
    objs.append(finish_mesh(bm_cr, "SVD_CheekPad_Hardware", col_stock, mats["machined_steel"], smooth_deg=32.0))

    bm_lt = bmesh.new()
    lt_z_layers = [
        (43.5, 61.0, 14.75, 13.7, 0.00),
        (44.4, 61.8, 15.15, 14.0, 0.00),
        (46.2, 61.7, 15.20, 14.0, 0.15),
        (48.8, 60.7, 14.80, 13.6, 0.35),
        (51.5, 58.6, 13.85, 12.8, 0.52),
        (53.9, 55.3, 12.10, 11.2, 0.72),
        (55.7, 51.0,  9.55,  8.9, 0.88),
        (56.9, 45.5,  6.15,  5.8, 0.98),
        (57.55, 39.0, 2.75,  2.6, 1.04),
        (57.72, 33.0, 0.45,  0.4, 1.06),
    ]
    n_lt_ring = 48
    lt_rings = []
    for zl, hly, hwx, r_c, c_boost in lt_z_layers:
        r_eff = min(r_c, hwx - 0.15, hly - 1.0)
        hy_s = max(0.5, hly - r_eff)
        hx_s = max(0.05, hwx - r_eff)
        ring = []
        n_q = n_lt_ring // 4
        def _pt_with_crown(x_v, y_v):
            yn = (y_v - y_mid_cp) / 62.0
            zc = zl + c_boost * max(0.0, 1.0 - yn * yn)
            return (x_v, y_v, zc)
        for k in range(n_q):
            t = k / n_q
            ring.append(_pt_with_crown(CX + hwx, y_mid_cp - hy_s + 2.0 * hy_s * t))
        for k in range(n_q):
            th = pi * k / n_q
            ring.append(_pt_with_crown(CX + hx_s * (1.0 if cos(th) >= 0 else -1.0) * abs(cos(th)) + r_eff * cos(th),
                                       y_mid_cp + hy_s + r_eff * sin(th)))
        for k in range(n_q):
            t = k / n_q
            ring.append(_pt_with_crown(CX - hwx, y_mid_cp + hy_s - 2.0 * hy_s * t))
        for k in range(n_q):
            th = pi + pi * k / n_q
            ring.append(_pt_with_crown(CX + hx_s * (1.0 if cos(th) >= 0 else -1.0) * abs(cos(th)) + r_eff * cos(th),
                                       y_mid_cp - hy_s + r_eff * sin(th)))
        lt_rings.append(ring)
    add_loft_rings(bm_lt, lt_rings, cap_start=True, cap_end=True)

    hy_w, r_w, x_w = 47.8, 14.0, 15.10
    welt_pts = []
    for k in range(14):
        t = k / 14.0
        welt_pts.append(Vector((CX + x_w, y_mid_cp - hy_w + 2.0 * hy_w * t, 44.2)))
    for k in range(18):
        th = pi * k / 18.0
        welt_pts.append(Vector((CX + (x_w - r_w) * cos(th) + r_w * cos(th), y_mid_cp + hy_w + r_w * sin(th), 44.2)))
    for k in range(14):
        t = k / 14.0
        welt_pts.append(Vector((CX - x_w, y_mid_cp + hy_w - 2.0 * hy_w * t, 44.2)))
    for k in range(18):
        th = pi + pi * k / 18.0
        welt_pts.append(Vector((CX + (x_w - r_w) * cos(th) + r_w * cos(th), y_mid_cp - hy_w + r_w * sin(th), 44.2)))

    n_w = len(welt_pts)
    n_tube = 12
    r_pipe = 0.86
    v_w_rings = []
    for i in range(n_w):
        p_prev = welt_pts[(i - 1) % n_w]
        p_curr = welt_pts[i]
        p_next = welt_pts[(i + 1) % n_w]
        t_dir = (p_next - p_prev).normalized()
        up_ref = Vector((0.0, 0.0, 1.0))
        side_dir = t_dir.cross(up_ref).normalized()
        up_dir = side_dir.cross(t_dir).normalized()
        ring_v = []
        for j in range(n_tube):
            ang = tau * j / n_tube
            ring_v.append(bm_lt.verts.new(p_curr + side_dir * (r_pipe * cos(ang)) + up_dir * (r_pipe * sin(ang))))
        v_w_rings.append(ring_v)
    for i in range(n_w):
        r0 = v_w_rings[i]
        r1 = v_w_rings[(i + 1) % n_w]
        for j in range(n_tube):
            jn = (j + 1) % n_tube
            bm_lt.faces.new((r0[j], r0[jn], r1[jn], r1[j]))

    objs.append(finish_mesh(bm_lt, "SVD_CheekPad_Leather", col_stock, mats["leather_cheek"], smooth_deg=48.0))

    bm_stch = bmesh.new()
    for sx in (-1.0, 1.0):
        for k in range(17):
            ys = 161.5 + k * 5.8
            xs = sorted([CX + sx * 15.00, CX + sx * 15.54])
            add_box(bm_stch, xs[0], xs[1], ys, ys + 2.8, 45.15, 45.82, bevel=0.26, segs=2)
    objs.append(finish_mesh(bm_stch, "SVD_CheekPad_Stitching", col_stock, mats["stitch_thread"], smooth_deg=30.0, weighted=False))

    # --------------------------------------------------------------------------
    # 4D. 100% FLUSH-CONTOUR STEEL BACKING BAND & SLEEK TAPERED-RIB EPDM BUTTPAD!
    # --------------------------------------------------------------------------
    bm_bp = bmesh.new()
    bp_stations = [
        (lambda z, ca, sa: 331.0, 0.992, 0.3, 0.3, 0.36, 0.62),
        (lambda z, ca, sa: 331.6, 1.010, 0.0, 0.0, 0.34, 0.60),
        (lambda z, ca, sa: 334.2, 1.010, 0.0, 0.0, 0.34, 0.60),
        (lambda z, ca, sa: 334.7, 0.992, 0.3, 0.3, 0.36, 0.62),
    ]
    _add_flush_butt_loft(bm_bp, bp_stations, z_bot=-85.0, z_top=54.3, n_ring=40)
    objs.append(finish_mesh(bm_bp, "SVD_Buttpad_SteelPlate", col_stock, mats["stamped_steel"], smooth_deg=34.0))

    bm_rub = bmesh.new()
    def _rub_face_y(z, depth_t):
        y_conc = 345.6 + 0.00080 * ((z + 14.0) ** 2)
        return 334.3 + (y_conc - 334.3) * depth_t

    rub_stations = [
        (lambda z, ca, sa: 334.2,                1.015,  0.0,  0.0, 0.34, 0.60),
        (lambda z, ca, sa: _rub_face_y(z, 0.20), 1.022,  0.0,  0.0, 0.42, 0.64),
        (lambda z, ca, sa: _rub_face_y(z, 0.48), 1.012,  0.4,  0.4, 0.54, 0.70),
        (lambda z, ca, sa: _rub_face_y(z, 0.74), 0.975,  1.5,  1.5, 0.66, 0.76),
        (lambda z, ca, sa: _rub_face_y(z, 0.90), 0.895,  3.2,  3.2, 0.78, 0.84),
        (lambda z, ca, sa: _rub_face_y(z, 0.98), 0.770,  5.4,  5.4, 0.86, 0.88),
        (lambda z, ca, sa: _rub_face_y(z, 1.00), 0.580,  8.2,  8.2, 0.90, 0.90),
    ]
    _add_flush_butt_loft(bm_rub, rub_stations, z_bot=-85.0, z_top=54.3, n_ring=40)

    # 9 Sleek Low-Profile Tapered EPDM Recoil-Pad Tread Ribs (smooth organic side profile — zero chunky beads!)
    for k in range(9):
        rz = -62.5 + k * 12.2
        ry_face = 345.6 + 0.00080 * ((rz + 14.0) ** 2)
        z_norm = abs((rz + 13.0) / 56.0)
        rib_hw = 7.4 * max(0.62, 1.0 - 0.34 * (z_norm ** 2))
        t_rings = []
        for uk in range(7):
            u = -1.0 + 2.0 * (uk / 6.0)
            xv = CX + rib_hw * u
            lift = 1.08 * ((1.0 - u * u) ** 0.52)
            t_rings.append([
                (xv, ry_face - 1.10, rz - 1.55),
                (xv, ry_face + lift, rz - 0.72),
                (xv, ry_face + lift, rz + 0.72),
                (xv, ry_face - 1.10, rz + 1.55),
            ])
        add_loft_rings(bm_rub, t_rings, cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_rub, "SVD_Buttpad_Rubber", col_stock, mats["epdm_rubber"], smooth_deg=44.0))

    bm_bps = bmesh.new()
    for sz in (-64.0, 34.0):
        add_cyl_x(bm_bps, CX - 12.40, CX + 12.40, 332.9, sz, 1.30, segs=16, bevel=0.30)
    # 2 Countersunk stainless buttpad screws on rear face
    for sz in (-52.0, 26.0):
        ry_s = 345.6 + 0.00080 * ((sz + 14.0) ** 2)
        add_lathe_y(bm_bps, [(ry_s - 1.5, 2.35), (ry_s + 0.45, 2.35), (ry_s + 0.70, 1.80)], cx=CX, cz=sz, segs=18, cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_bps, "SVD_Buttpad_Screws", col_stock, mats["machined_steel"], smooth_deg=28.0))

    return objs


# ==============================================================================
# 5. AUTHENTIC CURVED & SLANTED-BASEPLATE SVD WAFFLE 10-RD & 20-RD MAGAZINES
#    w/ Tapered-End Stamped Waffle Ribs, 3 Rear Witness Dimples & Floorplate Retainer!
# ==============================================================================
def _build_svd_mag_shell(name_prefix, col, mats, n_tiers=2, z_rear_bot=-94.2, slant_dz=13.0, curve_fwd=-5.0):
    objs = []
    bm = bmesh.new()

    n_st = 10 if n_tiers == 2 else 14
    z_top = 5.6
    stations = []
    for k in range(n_st):
        t = k / (n_st - 1)
        z_r = z_top + (z_rear_bot + 4.2 - z_top) * t
        z_f = z_r + slant_dz * t
        sweep_f = (t ** 1.45) * curve_fwd
        sweep_r = (t ** 1.45) * (curve_fwd * 1.15) - 5.0 * t
        yf = -163.5 + sweep_f
        yb =  -72.0 + sweep_r
        hw = 11.75 if k == 0 else (12.15 + 0.12 * t)
        stations.append((t, z_f, z_r, yf, yb, hw))

    rings = []
    for t, z_f, z_r, yf, yb, hw in stations:
        hw_f = hw * 0.72
        def zy(y_val):
            u = (y_val - yf) / max(1e-5, yb - yf)
            return z_f + (z_r - z_f) * u
        y_pts = [
            (CX - hw_f, yf), (CX + hw_f, yf),
            (CX + hw, yf + 15.0), (CX + hw, yb - 4.0),
            (CX + hw - 2.0, yb), (CX - hw + 2.0, yb),
            (CX - hw, yb - 4.0), (CX - hw, yf + 15.0),
        ]
        rings.append([(x, y, zy(y)) for x, y in y_pts])
    add_loft_rings(bm, rings, cap_start=False, cap_end=True)

    for sx in (-1.0, 1.0):
        xs = sorted([CX + sx * 6.8, CX + sx * 11.8])
        add_box(bm, xs[0], xs[1], -138.0, -70.0, 1.0, 6.2, bevel=0.55, segs=2)
    add_box(bm, CX - 6.5, CX + 6.5, -167.5, -162.0, -14.0, -3.5, bevel=0.55, segs=2)
    add_box(bm, CX - 6.2, CX + 6.2, -73.0,  -67.5,  -14.5, -6.5, bevel=0.55, segs=2)

    def mag_wall(t_val, u_frac):
        z_r = z_top + (z_rear_bot + 4.2 - z_top) * t_val
        z_f = z_r + slant_dz * t_val
        yf = -163.5 + (t_val ** 1.45) * curve_fwd + 11.0
        yb =  -72.0 + (t_val ** 1.45) * (curve_fwd * 1.15) - 5.0 * t_val - 6.0
        y_val = yf + (yb - yf) * u_frac
        z_val = z_f + (z_r - z_f) * u_frac
        return y_val, z_val

    for sx in (-1.0, 1.0):
        # Smoothly tapered-end vertical stamped waffle ribs
        for u_frac in (0.22, 0.50, 0.78):
            vr_rings = []
            for k in range(9):
                u_t = -1.0 + 2.0 * (k / 8.0)
                tv = 0.15 + 0.64 * (k / 8.0)
                lift = 1.15 * ((1.0 - u_t * u_t) ** 0.35)
                yc, zc = mag_wall(tv, u_frac)
                x0_w = CX + sx * 11.65
                x1_w = CX + sx * (12.05 + lift)
                vr_rings.append([
                    (x0_w, yc - 3.1, zc), (x1_w, yc - 1.9, zc),
                    (x1_w, yc + 1.9, zc), (x0_w, yc + 3.1, zc),
                ])
            add_loft_rings(bm, vr_rings, cap_start=True, cap_end=True)

        # Smoothly tapered-end horizontal stamped waffle ribs
        h_ts = [0.24 + 0.46 * (tr / max(1, n_tiers - 1)) for tr in range(n_tiers)] if n_tiers > 1 else [0.46]
        h_ts_all = h_ts + [0.84, 0.91]
        for th in h_ts_all:
            hr_rings = []
            for uk in range(8):
                u_s = -1.0 + 2.0 * (uk / 7.0)
                uf = 0.06 + 0.88 * (uk / 7.0)
                lift = 1.28 * ((1.0 - u_s * u_s) ** 0.32)
                yc, zc = mag_wall(th, uf)
                half_h = 2.4 if th < 0.80 else 1.85
                x0_w = CX + sx * 11.65
                x1_w = CX + sx * (12.05 + lift)
                hr_rings.append([
                    (x0_w, yc, zc - half_h), (x1_w, yc, zc - half_h * 0.62),
                    (x1_w, yc, zc + half_h * 0.62), (x0_w, yc, zc + half_h),
                ])
            add_loft_rings(bm, hr_rings, cap_start=True, cap_end=True)

    # 3 Rear-spine stamped ammo-witness hole rings
    for tw in (0.35, 0.56, 0.77):
        z_r = z_top + (z_rear_bot + 4.2 - z_top) * tw
        yb = -72.0 + (tw ** 1.45) * (curve_fwd * 1.15) - 5.0 * tw
        add_lathe_y(bm, [(yb - 0.8, 2.2), (yb + 0.55, 2.1), (yb + 0.70, 1.5)], cx=CX, cz=z_r, segs=16, cap_start=True, cap_end=True)

    _, zf_b, zr_b, yf_b, yb_b, hw_b = stations[-1]
    yf_fp = yf_b - 2.0
    yb_fp = yb_b + 2.8
    fp_rings = []
    for uk in range(6):
        uf = uk / 5.0
        yv = yf_fp + (yb_fp - yf_fp) * uf
        zv = (zf_b - 4.2) + ((zr_b - 4.2) - (zf_b - 4.2)) * uf
        hw_fp = 13.35 if uk > 0 else 11.2
        fp_rings.append([
            (CX - hw_fp * 0.78, yv, zv), (CX + hw_fp * 0.78, yv, zv),
            (CX + hw_fp, yv, zv + 2.0),  (CX + hw_fp, yv, zv + 5.6),
            (CX - hw_fp, yv, zv + 5.6),  (CX - hw_fp, yv, zv + 2.0),
        ])
    add_loft_rings(bm, fp_rings, cap_start=True, cap_end=True)
    # Underside stamped floorplate retainer button
    y_btn = 0.5 * (yf_fp + yb_fp) + 6.0
    z_btn = 0.5 * (zf_b + zr_b) - 4.4
    add_cyl_z(bm, CX, y_btn, z_btn - 0.8, z_btn + 1.2, 3.1, segs=18, bevel=0.35)

    objs.append(finish_mesh(bm, f"{name_prefix}_Body", col, mats["stamped_steel"], smooth_deg=28.0))

    bm_br = bmesh.new()
    cart_z = 2.0
    brass_prof = [
        (-73.0, 7.15), (-74.6, 7.15), (-74.8, 6.15),
        (-112.0, 5.70), (-117.5, 4.35), (-125.8, 4.25),
    ]
    add_lathe_y(bm_br, brass_prof, cx=CX, cz=cart_z, segs=28, cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_br, f"{name_prefix}_Cartridge_Brass", col, mats["brass_case"], smooth_deg=32.0))

    bm_cu = bmesh.new()
    bullet_prof = [
        (-125.5, 3.92), (-133.0, 3.92), (-141.0, 3.10), (-147.5, 1.65), (-151.5, 0.35),
    ]
    add_lathe_y(bm_cu, bullet_prof, cx=CX, cz=cart_z, segs=28, cap_start=True, cap_end=True)
    objs.append(finish_mesh(bm_cu, f"{name_prefix}_Cartridge_Bullet", col, mats["copper_bullet"], smooth_deg=32.0))

    return objs


def build_magazines(col_mag10, col_mag20, mats):
    o10 = _build_svd_mag_shell("SVD_Mag10", col_mag10, mats, n_tiers=2, z_rear_bot=-94.2, slant_dz=13.0, curve_fwd=-5.0)
    o20 = _build_svd_mag_shell("SVD_Mag20", col_mag20, mats, n_tiers=3, z_rear_bot=-151.5, slant_dz=15.5, curve_fwd=-14.5)
    return o10, o20


# ==============================================================================
# 6. CNC 7075-T6 SIDE-DOVETAIL-TO-1913 OPTIC BRIDGE (EXACT Z_top = +86.00 mm!)
# ==============================================================================
def build_optic_bridge(col_bridge, mats):
    objs = []
    bm = bmesh.new()

    # 6A. Full-Length 22-Slot MIL-STD-1913 Top Picatinny Rail (Z_top = +86.00 mm EXACT!)
    add_picatinny_1913_y(bm, y0=-150.0, y1=75.0, cx=CX, z_top=86.00, width=21.2, height=9.4, pitch=10.0, slot_w=5.23, slot_d=3.05)

    # 6B. Continuous Upper Rail Spine Beam (Y = -150 .. +75)
    add_box(bm, CX - 8.6, CX + 13.5, -149.5, 74.5, 72.2, 77.2, bevel=0.80, segs=2)

    # 6C. 3 Heavy CNC Cantilever Arch Legs stepping cleanly proud at X = +24.8 mm
    arch_xz = rounded_poly_2d([
        (CX - 8.2, 72.4), (CX + 9.2, 72.4),
        (CX + 24.4, 61.5), (CX + 25.1, 51.0),
        (CX + 25.1, 71.5), (CX + 18.0, 77.4),
        (CX - 8.2, 77.4),
    ], 1.5, 4)
    for ya, yb in ((-122.0, -96.0), (-58.0, -34.0), (0.0, 26.0)):
        add_extruded_xz(bm, arch_xz, ya, yb, bevel_caps=1.0, segs=2)
    add_box(bm, CX + 18.2, CX + 23.8, -123.5, 27.5, 51.2, 61.8, bevel=0.80, segs=2)

    # 6D. Precision Sculpted Dovetail Jaw Clamp with CNC Lightening Frame
    clamp_xz = [
        (CX + 16.4, 16.5), (CX + 23.6, 16.5),
        (CX + 24.0, 21.0), (CX + 24.0, 51.2),
        (CX + 18.0, 51.2), (CX + 18.0, 44.6),
        (CX + 16.3, 41.8), (CX + 18.2, 39.2),
        (CX + 18.2, 22.8), (CX + 16.3, 20.0),
    ]
    add_extruded_xz(bm, clamp_xz, -124.0, 28.0, bevel_caps=0.75, segs=2)
    add_box(bm, CX + 23.6, CX + 25.1, -123.5, 27.5, 44.8, 51.2, bevel=0.55, segs=2)
    add_box(bm, CX + 23.6, CX + 25.1, -123.5, 27.5, 16.8, 22.8, bevel=0.55, segs=2)
    add_box(bm, CX + 23.6, CX + 25.1, -123.5, -106.0, 22.4, 45.2, bevel=0.55, segs=2)
    add_box(bm, CX + 23.6, CX + 25.1,   10.0,   27.5, 22.4, 45.2, bevel=0.55, segs=2)

    objs.append(finish_mesh(bm, "SVD_OpticBridge_CNC_Body", col_bridge, mats["bridge_alu"], smooth_deg=26.0))

    # 6E. Knurled 24-Tooth QD Cam Tension Drum, Throw Lever & 4 Torx T20 Cross-Bolts!
    bm_hw = bmesh.new()
    _add_knurled_cyl_x(bm_hw, CX + 23.8, CX + 28.6, -46.0, 33.8, 6.85, 7.35, n_teeth=24)
    add_cyl_x(bm_hw, CX + 28.2, CX + 29.6, -46.0, 33.8, 4.2, segs=20, bevel=0.45)
    qd_yz = rounded_poly_2d([
        (-49.0, 28.8), (-40.0, 28.8), (4.0, 30.2), (11.5, 33.8),
        (4.0, 38.4),  (-40.0, 38.4), (-49.0, 38.4),
    ], 1.7, 4)
    add_extruded_yz(bm_hw, qd_yz, CX + 25.2, CX + 28.4, bevel_caps=0.68, segs=2)
    for k in range(5):
        add_box(bm_hw, CX + 28.1, CX + 29.2, -4.0 + k*2.6, -2.6 + k*2.6, 30.8, 37.2, bevel=0.22, segs=1)
    for by in (-114.0, -103.0, -46.0, 13.0):
        add_torx_bolt_x(bm_hw, CX + 25.0, by, 56.5, sign_x=1.0, head_r=2.45, head_h=1.35)
    for by in (-114.5, 18.5):
        add_torx_bolt_x(bm_hw, CX + 25.0, by, 19.8, sign_x=1.0, head_r=2.1, head_h=1.1)
    objs.append(finish_mesh(bm_hw, "SVD_OpticBridge_QD_Hardware", col_bridge, mats["machined_steel"], smooth_deg=26.0))

    return objs
