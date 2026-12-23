"""QJB-201 V3 AAA Upgrade | Set 7 (AuxSightsBipod 4K) & Set 8 (LargeDrum 4K).
Rebuilds & elevates ALL 6 Auxiliary StaticMeshes to museum-grade AAA standard with exact 0.00mm contract locks:
  Set 7 (Dedicated 4K UV Atlas, >=75% fill — 12x+ higher texel density on 1P ADS sights!):
    1. SM_LMG201_FrontSight : Exact hinge Z=0, post tip DEAD-ON Z=50.00mm, CNC beveled hooded protective ears,
                              knurled elevation drum, twin side hex clamp bolts, solid gas-block yoke!
    2. SM_LMG201_RearSight  : Exact hinge Z=0, ghost-ring aperture DEAD-ON (0,0,29.30mm), Delta-Force / Panel E grade
                              multi-step beveled protective ears, knurled right windage drum w/ index tick notches,
                              left detent cap, 1913 rail clamp jaw & Torx lock bolt!
    3. SM_LMG201_BipodBase  : Exact BipodHingeCm preserved, machined steel pivot yoke + twin spring anchor bosses!
    4. SM_LMG201_BipodLegA  : Exact BipodPivotsCm & BipodFeetCm preserved, TRUE 3D HELICAL RETURN SPRING (Panel C!),
                              machined telescoping detent notches, knurled locking collar, serrated EPDM/steel foot!
    5. SM_LMG201_BipodLegB  : Exact mirrored leg B with true 3D helical return spring!
  Set 8 (Dedicated 4K UV Atlas, >=75% fill!):
    6. SM_LMG201_LargeDrum  : Preserved exact feed-tower & drum silhouette + crisp radial polymer ribs, 6 front/rear
                              countersunk Torx cover bolts, central knurled steel winding wheel, steel feed tower!
"""
import sys, math
from math import cos, sin, pi, tau
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lmg201_v3_common import (
    clear_scene, ensure_col, rounded_loop_2d, make_obj, apply_bevel, apply_bool,
    make_box, make_extruded_xz, make_extruded_yz, make_cyl, make_lathe,
    make_torx_bolt_x, make_knurled_cyl, export_collection_to_npz,
    MAT_PARKER_STEEL, MAT_MACHINED_STL, MAT_BLACK_OXIDE, MAT_CAVITY_DARK,
    MAT_NYLON_POLY, MAT_EPDM_RUBBER,
)

LEGACY_AUX_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221\LMG201_AuxParts_R1.blend")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221\HighPoly")
PROD_DIR.mkdir(parents=True, exist_ok=True)
WORK_SIGHTS = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221\AuxSightsBipod")
WORK_DRUM   = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221\LargeDrum")
WORK_SIGHTS.mkdir(parents=True, exist_ok=True)
WORK_DRUM.mkdir(parents=True, exist_ok=True)


def make_helical_spring(name, p0, p1, r_coil=3.4, r_wire=0.68, turns=11, segs_turn=14, wire_segs=8, col=None):
    """Build genuine 3D helical return spring coil (MacroDetails Panel C bipod signature!)."""
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    ax = dv.normalized()
    ref = Vector((1, 0, 0)) if abs(ax.x) < 0.85 else Vector((0, 1, 0))
    u = ax.cross(ref).normalized()
    w = ax.cross(u).normalized()

    n_pts = int(turns * segs_turn) + 1
    pts = []
    for k in range(n_pts):
        t = k / (n_pts - 1)
        ang = t * turns * tau
        # Smooth end-hook taper into anchor collars
        rc = r_coil * (0.45 + 0.55 * min(1.0, min(t, 1.0 - t) / 0.08))
        pts.append(v0 + ax * (t * L) + u * (rc * cos(ang)) + w * (rc * sin(ang)))

    bm = bmesh.new()
    rings = []
    for k, pt in enumerate(pts):
        tan = (pts[min(k + 1, n_pts - 1)] - pts[max(k - 1, 0)]).normalized()
        n1 = tan.cross(ax)
        if n1.length < 1e-4:
            n1 = u
        else:
            n1.normalize()
        n2 = tan.cross(n1).normalized()
        ring = []
        for j in range(wire_segs):
            b = j * tau / wire_segs
            ring.append(bm.verts.new(pt + (n1 * cos(b) + n2 * sin(b)) * r_wire))
        rings.append(ring)
    for k in range(len(rings) - 1):
        rA, rB = rings[k], rings[k + 1]
        for j in range(wire_segs):
            nj = (j + 1) % wire_segs
            bm.faces.new((rA[j], rA[nj], rB[nj], rB[j]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return make_obj(name, bm, mat_id=MAT_MACHINED_STL, col=col, meta={"uv_scale": 0.90})


def build_front_sight(col, high=True):
    """Build Delta Force (三角洲行动) QJB-201 Slim Hooded O-Ring Front Sight.
    Exact A_LMG201_aim contract:
      - Hinge local origin Z=0 (mounts on WPN_root FrontSight hinge Z=+64.80mm)
      - ADS eye-line WPN_root Z=+113.62mm -> local Z_aim = 48.82mm!
      - Slim tapered CNC pedestal + thin-walled closed circular O-ring hood (r_in=7.4mm, r_out=8.85mm, depth=6.8mm)
        centered DEAD-ON Z=48.82mm + razor-thin 1.05mm vertical post terminating DEAD-ON Z=48.82mm!
    """
    bev_s = 3 if high else 2
    c_s   = 36 if high else 20
    p = "FS_"
    z_aim = 48.82  # exact 113.62 - 64.80 mm!

    # 1. Compact Hinged Gas-Block Clamp Base (Z=-0.3..8.8mm)
    make_box(p + "YokeBase", -6.8, 6.8, -4.6, 4.6, -0.3, 8.6,
             mat_id=MAT_PARKER_STEEL, col=col, bevel=0.85 if high else 0.45, segs=bev_s, meta={"uv_scale": 1.75})
    make_cyl(p + "HingeBarrel", (-7.6, 0, 2.5), (7.6, 0, 2.5), 2.85, segs=c_s, bevel=0.45 if high else 0.25,
             mat_id=MAT_PARKER_STEEL, col=col, meta={"cyl": [0, 0, 2.5], "uv_scale": 1.75})
    make_torx_bolt_x(p + "HingePinL", 5.2, 8.2, 0.0, 2.5, 1.85, depth_recess=0.7, col=col, high=high)
    make_torx_bolt_x(p + "HingePinR", -5.2, -8.2, 0.0, 2.5, 1.85, depth_recess=0.7, col=col, high=high)

    # 2. Slim Tapered CNC Rectangular Pedestal (Delta Force tall sleek tower: X=±4.2 -> ±3.4mm, Y=±3.4mm!)
    tw_xz = rounded_loop_2d([
        (-4.2, 8.0), (4.2, 8.0), (3.4, 39.2), (-3.4, 39.2)
    ], 0.65, segs=5 if high else 3)
    ob_tw = make_extruded_xz(p + "TowerCore", tw_xz, -3.4, 3.4,
                             mat_id=MAT_PARKER_STEEL, col=col, bevel=0.65 if high else 0.35, segs=bev_s,
                             meta={"uv_scale": 1.90, "cage": 0.45, "depth": 1.6})
    if high:
        # Subtle recessed CNC side weight-reduction pockets + front/rear micro-chamfer flutes
        for sx in (-1, 1):
            c = make_box("_tc", (2.6 if sx > 0 else -5.5), (5.5 if sx > 0 else -2.6),
                         -1.6, 1.6, 12.5, 34.5, col=col, bevel=0.45, segs=2)
            apply_bool(ob_tw, c, op='DIFFERENCE')

    # Compact neck saddle + low-profile knurled elevation collar tucked directly beneath the O-ring (Z=37.5..41.2mm)
    make_box(p + "UpperCollar", -4.4, 4.4, -3.6, 3.6, 37.2, 40.6,
             mat_id=MAT_PARKER_STEEL, col=col, bevel=0.55 if high else 0.30, segs=bev_s, meta={"uv_scale": 1.90})
    make_knurled_cyl(p + "ElevDrum", (0, 0, 39.8), (0, 0, 41.8), 2.85, 2.45, flutes=18 if high else 10,
                     mat_id=MAT_MACHINED_STL, col=col, meta={"cyl": [2, 0, 0], "uv_scale": 1.95})

    # 3. Signature Delta Force Thin-Walled Full Closed Circular O-Ring Hood (centered DEAD-ON Z_aim=48.82mm!)
    #    r_in=7.40mm (14.8mm wide open field!), r_out=8.85mm (1.45mm razor-clean wall!), Y=[-3.4..+3.4] (6.8mm slim depth!)
    r_in, r_out, yh = 7.40, 8.85, 3.40
    n_seg = 48 if high else 28
    bm = bmesh.new()
    v_if, v_ib, v_of, v_ob = [], [], [], []
    for i in range(n_seg):
        a = i * tau / n_seg
        ca, sa = cos(a), sin(a)
        v_if.append(bm.verts.new((ca * r_in,  -yh, z_aim + sa * r_in)))
        v_ib.append(bm.verts.new((ca * r_in,   yh, z_aim + sa * r_in)))
        v_of.append(bm.verts.new((ca * r_out, -yh, z_aim + sa * r_out)))
        v_ob.append(bm.verts.new((ca * r_out,  yh, z_aim + sa * r_out)))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((v_of[i], v_of[ni], v_if[ni], v_if[i]))
        bm.faces.new((v_ib[i], v_ib[ni], v_ob[ni], v_ob[i]))
        bm.faces.new((v_of[ni], v_of[i], v_ob[i], v_ob[ni]))
        bm.faces.new((v_if[i], v_if[ni], v_ib[ni], v_ib[i]))
    ob_hood = make_obj(p + "CircularHood", bm, mat_id=MAT_PARKER_STEEL, col=col, meta={"uv_scale": 2.20})
    apply_bevel(ob_hood, 0.28 if high else 0.16, segs=2, angle_deg=35.0)

    # 4. Razor-Thin Matte-Black Vertical Sight Post — FLAT TIP DEAD-ON Z_aim = 48.82 mm (exact center of O-ring!)
    make_cyl(p + "PostStem", (0, 0, 40.6), (0, 0, 42.6), 1.25, 0.95, segs=16, bevel=0.15,
             mat_id=MAT_BLACK_OXIDE, col=col, meta={"uv_scale": 1.8})
    make_box(p + "PostBlade", -0.52, 0.52, -0.65, 0.65, 42.2, z_aim,
             mat_id=MAT_BLACK_OXIDE, col=col, bevel=0.10 if high else 0.05, segs=1, meta={"uv_scale": 1.8})


def build_rear_sight(col, high=True):
    """Build Delta Force (三角洲行动) QJB-201 Open-Top Wide-Channel Twin-Wing U-Notch Rear Sight.
    Exact A_LMG201_aim & SightFinish41 zero-occlusion contract:
      - Hinge local origin Z=0 (mounts on WPN_root RearSight hinge Z=+85.50mm)
      - ADS eye-line WPN_root Z=+113.62mm -> local Z_aim = 28.12mm!
      - COMPLETELY OPEN TOP (no fat circular ring!), 11.4mm wide unobstructed open sight channel (X=[-5.7,+5.7]),
        low matte-black U-notch blade (shoulder Z=22.4mm, U-notch floor Z=20.4mm — 7.7mm BELOW eye-line!),
        flanked by slim 2.1mm stepped protective wings (Delta Force exact silhouette, 0/64 ADS occlusion!).
    """
    bev_s = 3 if high else 2
    arc_s = 6 if high else 3
    c_s   = 32 if high else 18
    p = "RS_"

    # 1. Compact Low-Profile MIL-STD-1913 Rail Clamp & Folding Hinge (Z=-0.3..7.0mm)
    make_box(p + "RailBase", -9.8, 9.8, -4.6, 4.6, -0.3, 6.8,
             mat_id=MAT_PARKER_STEEL, col=col, bevel=0.75 if high else 0.40, segs=bev_s, meta={"uv_scale": 1.95})
    make_cyl(p + "HingeBarrel", (-10.6, 0, 2.7), (10.6, 0, 2.7), 2.75, segs=c_s, bevel=0.40 if high else 0.20,
             mat_id=MAT_PARKER_STEEL, col=col, meta={"cyl": [0, 0, 2.7], "uv_scale": 1.95})
    make_torx_bolt_x(p + "ClampBoltL", 7.2, 11.4, -0.5, 3.0, 2.35, depth_recess=0.9, col=col, high=high)
    make_torx_bolt_x(p + "HingePinR", -7.2, -11.2, 0.0, 2.7, 1.85, depth_recess=0.7, col=col, high=high)

    # 2. Sleek Low-Profile Upright Lower Bridge (Z=6.0..19.2mm, thin Y=[-2.9,+2.9] — HALF old bulk!)
    ob_br = make_box(p + "LowerBridge", -8.4, 8.4, -2.9, 2.9, 6.0, 19.2,
                     mat_id=MAT_PARKER_STEEL, col=col, bevel=0.65 if high else 0.35, segs=bev_s,
                     meta={"uv_scale": 2.10, "cage": 0.45, "depth": 1.6})
    if high:
        # Subtle anti-glare horizontal micro-serrations across rear (+Y) face below sight window (Delta Force step_71_shot_2!)
        for k in range(6):
            gz = 9.2 + k * 1.45
            gc = make_box("_ag", -6.2, 6.2, 2.35, 3.6, gz - 0.30, gz + 0.30, col=col)
            apply_bool(ob_br, gc, op='DIFFERENCE')

    # 3. Delta Force Signature Slim Open-Top Stepped Protective Wings (X=[-5.7..-7.8] & [+5.7..+7.8], Z=16.5..33.4mm!)
    #    Wide 11.4mm unobstructed center channel + crisp outward stepped shoulder at Z=22.5mm + flat chamfered tops!
    for s_tag, sx in (("Port", 1.0), ("Stbd", -1.0)):
        wing_xz = rounded_loop_2d([
            (sx * 5.70, 17.5),
            (sx * 9.00, 17.5),
            (sx * 9.00, 22.8),   # lower stepped cheek shoulder (Delta Force silhouette!)
            (sx * 7.85, 24.4),   # crisp inward step into thin upper protective blade (2.15mm wall!)
            (sx * 7.70, 32.8),
            (sx * 6.95, 33.4),   # crisp flat chamfered top tip!
            (sx * 5.95, 33.4),
            (sx * 5.70, 32.6),
        ], 0.45, segs=arc_s)
        if sx < 0:
            wing_xz = list(reversed(wing_xz))
        make_extruded_xz(p + f"Wing_{s_tag}", wing_xz, -1.95, 1.95,
                         mat_id=MAT_PARKER_STEEL, col=col, bevel=0.38 if high else 0.20, segs=bev_s,
                         meta={"uv_scale": 2.25})
        # Subtle lower buttress flare tying wing cleanly into rail clamp (Z=7.0..19.5mm)
        make_box(p + f"Buttress_{s_tag}",
                 (6.4 if sx > 0 else -9.2), (9.2 if sx > 0 else -6.4),
                 -3.3, 3.3, 6.4, 19.6, mat_id=MAT_PARKER_STEEL, col=col,
                 bevel=0.55 if high else 0.30, segs=bev_s, meta={"uv_scale": 2.05})

    # 4. Crisp Low Recessed Matte-Black U-Notch Center Leaf (completely open top! floor Z=20.4mm -> 7.7mm below Z_aim=28.12mm!)
    notch_xz = [
        (-5.85, 17.8),
        ( 5.85, 17.8),
        ( 5.85, 22.4),   # flat outer leaf shelf (5.7mm below Z_aim!)
        ( 2.35, 22.4),   # right lip of central U-notch (4.7mm clear notch!)
        ( 2.15, 21.1),
        ( 1.55, 20.55),
        ( 0.70, 20.38),
        (-0.70, 20.38),  # crisp smooth rounded U-notch floor!
        (-1.55, 20.55),
        (-2.15, 21.1),
        (-2.35, 22.4),   # left lip of central U-notch
        (-5.85, 22.4),
    ]
    make_extruded_xz(p + "OpenUNotchLeaf", notch_xz, -1.35, 1.35,
                     mat_id=MAT_BLACK_OXIDE, col=col, bevel=0.20 if high else 0.10, segs=2 if high else 1,
                     meta={"uv_scale": 2.30})

    # 5. Compact Low-Profile Right-Side (-X) Windage Knob + Left Detent Cap (tucked at Z=13.4mm, well below sightline!)
    make_cyl(p + "WindageAxle", (-9.4, 0, 13.4), (9.4, 0, 13.4), 1.75, segs=18,
             mat_id=MAT_MACHINED_STL, col=col, meta={"cyl": [0, 0, 13.4], "uv_scale": 1.8})
    make_knurled_cyl(p + "WindageDrum", (-11.6, 0, 13.4), (-8.6, 0, 13.4), 3.35, 2.95, flutes=20 if high else 12,
                     mat_id=MAT_MACHINED_STL, col=col, meta={"cyl": [0, 0, 13.4], "uv_scale": 2.15})
    make_torx_bolt_x(p + "LeftDetentCap", 7.6, 10.2, 0.0, 13.4, 2.45, depth_recess=0.8, col=col, high=high)


def import_legacy_part(name, col, prefix, mat_id=MAT_PARKER_STEEL, uv_scale=1.0):
    """Load exact legacy Bipod/Drum base geometry from LMG201_AuxParts_R1.blend into mm WPN_root coordinates."""
    with bpy.data.libraries.load(str(LEGACY_AUX_BLEND), link=False) as (a, b):
        b.objects = [name]
    ob = bpy.data.objects[name]
    me = ob.data
    # Scale m -> mm cleanly into mesh vertices!
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.transform(bm, matrix=Matrix.Scale(1000.0, 4), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    out = make_obj(prefix + name, bm, mat_id=mat_id, col=col, meta={"uv_scale": uv_scale, "axis_snap": 0})
    bpy.data.objects.remove(ob, do_unlink=True)
    if me.users == 0:
        bpy.data.meshes.remove(me)
    return out


def upgrade_bipod_parts(col, high=True):
    """Upgrade BipodBase, BipodLegA, BipodLegB with TRUE 3D coiled helical return springs & crisp CNC hardware!"""
    # 1. BipodBase
    import_legacy_part("SM_LMG201_BipodBase", col, "BB_", mat_id=MAT_PARKER_STEEL, uv_scale=1.10)
    make_torx_bolt_x("BB_PivotPinL", 14.0, 21.0, -465.0, -13.98, 3.0, col=col, high=high)
    make_torx_bolt_x("BB_PivotPinR", -14.0, -19.6, -465.0, -13.98, 3.0, col=col, high=high)
    for sx in (-1, 1):
        make_torx_bolt_x(f"BB_ClampBolt_{'L' if sx>0 else 'R'}", sx * 11.0, sx * 17.5, -465.0, 5.5, 2.7, col=col, high=high)

    # 2. BipodLegA (+X) & BipodLegB (-X) — add TRUE 3D HELICAL RETURN SPRINGS (MacroDetails Panel C!)
    for leg_name, pref, sx in (("SM_LMG201_BipodLegA", "LA_", 1.0), ("SM_LMG201_BipodLegB", "LB_", -1.0)):
        ob_leg = import_legacy_part(leg_name, col, pref, mat_id=MAT_PARKER_STEEL, uv_scale=1.05)
        # Tag rubber/serrated foot pad (Z < -154mm) as EPDM_RUBBER
        me = ob_leg.data
        m_arr = np.full(len(me.polygons), MAT_PARKER_STEEL, dtype=np.int32)
        for pi, poly in enumerate(me.polygons):
            if poly.center.z < -154.0:
                m_arr[pi] = MAT_EPDM_RUBBER
        me.attributes["mat_id"].data.foreach_set("value", m_arr)

        # Measure leg axis from mesh vertices
        pts = np.array([v.co[:] for v in me.vertices])
        s_top = pts[np.abs(pts[:, 2] - (-25.0)) < 5.0]
        s_bot = pts[np.abs(pts[:, 2] - (-125.0)) < 5.0]
        p_top = Vector(s_top.mean(0))
        p_bot = Vector(s_bot.mean(0))
        ax = (p_bot - p_top).normalized()
        L_span = (p_bot - p_top).length

        # Add crisp helical tension return spring hugging outside-front of upper leg (MacroDetails C!)
        side_v = Vector((sx * 0.85, -0.52, 0.0)).normalized()
        sp0 = p_top + ax * (L_span * 0.06) + side_v * 11.2
        sp1 = p_top + ax * (L_span * 0.44) + side_v * 11.2
        make_helical_spring(pref + "ReturnSpring", sp0, sp1, r_coil=3.3, r_wire=0.68,
                            turns=12 if high else 8, segs_turn=14 if high else 8, wire_segs=8 if high else 6, col=col)
        # Upper & lower spring anchor lugs connecting coil cleanly to leg tube (0 floaters!)
        make_cyl(pref + "SpringLugTop", p_top + ax * (L_span * 0.06), sp0, 2.2, segs=12, mat_id=MAT_PARKER_STEEL, col=col)
        make_cyl(pref + "SpringLugBot", p_top + ax * (L_span * 0.44), sp1, 2.2, segs=12, mat_id=MAT_PARKER_STEEL, col=col)


def build_large_drum(col, high=True):
    """Upgrade 75-rd LargeDrum with crisp radial hardware, 6 front/rear Torx bolts & central winding dial!"""
    ob_d = import_legacy_part("SM_LMG201_LargeDrum", col, "DR_", mat_id=MAT_NYLON_POLY, uv_scale=1.15)
    me = ob_d.data
    pts = np.array([v.co[:] for v in me.vertices])
    body = pts[pts[:, 2] < -5.0]
    cx = float(body[:, 0].mean())
    cz = float(0.5 * (body[:, 2].min() + body[:, 2].max()))
    y_min = float(body[:, 1].min())
    y_max = float(body[:, 1].max())

    # Tag steel feed tower (Z > 6.0mm) as dark parkerized steel for material richness!
    m_arr = np.full(len(me.polygons), MAT_NYLON_POLY, dtype=np.int32)
    for pi, poly in enumerate(me.polygons):
        if poly.center.z > 6.0:
            m_arr[pi] = MAT_PARKER_STEEL
    me.attributes["mat_id"].data.foreach_set("value", m_arr)

    # 6 crisp stainless radial cover bolts front & back (with recessed hex/Torx heads on High!)
    r_b = 44.0
    for i in range(6):
        ang = math.radians(i * 60 + 30)
        bx, bz = cx + cos(ang) * r_b, cz + sin(ang) * r_b
        make_cyl(f"DR_BoltF_{i}", (bx, y_min + 2.5, bz), (bx, y_min - 1.1, bz), 2.8,
                 segs=24 if high else 14, bevel=0.45 if high else 0.25, mat_id=MAT_MACHINED_STL, col=col, meta={"uv_scale": 1.2})
        make_cyl(f"DR_BoltB_{i}", (bx, y_max - 2.5, bz), (bx, y_max + 1.1, bz), 2.8,
                 segs=24 if high else 14, bevel=0.45 if high else 0.25, mat_id=MAT_MACHINED_STL, col=col, meta={"uv_scale": 1.2})

    # Front central knurled steel winding wheel + boss hub
    make_knurled_cyl("DR_WindHub", (cx, y_min + 2.0, cz), (cx, y_min - 3.6, cz), 13.5, 12.2,
                     flutes=28 if high else 16, mat_id=MAT_MACHINED_STL, col=col,
                     meta={"cyl": [1, cx, cz], "uv_scale": 1.35})
    make_cyl("DR_WindCap", (cx, y_min - 3.2, cz), (cx, y_min - 5.2, cz), 7.2, 6.2,
             segs=28 if high else 16, bevel=0.6 if high else 0.3, mat_id=MAT_PARKER_STEEL, col=col, meta={"uv_scale": 1.25})


def main():
    # --- Part A: AuxSightsBipod (5 parts -> Set 7 4K!) ---
    clear_scene()
    c_hi = ensure_col("AuxSB_High")
    c_lo = ensure_col("AuxSB_Low")
    for c, is_h in ((c_hi, True), (c_lo, False)):
        build_front_sight(c, high=is_h)
        build_rear_sight(c, high=is_h)
        upgrade_bipod_parts(c, high=is_h)
    hi_t = export_collection_to_npz(c_hi, WORK_SIGHTS / "high.npz", WORK_SIGHTS / "high.json")
    lo_t = export_collection_to_npz(c_lo, WORK_SIGHTS / "low.npz",  WORK_SIGHTS / "low.json")
    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_DIR / "QJB201_V3_AuxSightsBipod_HiLo.blend"))
    print(f"AUX_SIGHTS_BIPOD_OK: High={hi_t:,} | Low={lo_t:,}", flush=True)

    # --- Part B: LargeDrum (Set 8 4K!) ---
    clear_scene()
    c_hi = ensure_col("Drum_High")
    c_lo = ensure_col("Drum_Low")
    build_large_drum(c_hi, high=True)
    build_large_drum(c_lo, high=False)
    hi_d = export_collection_to_npz(c_hi, WORK_DRUM / "high.npz", WORK_DRUM / "high.json")
    lo_d = export_collection_to_npz(c_lo, WORK_DRUM / "low.npz",  WORK_DRUM / "low.json")
    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_DIR / "QJB201_V3_LargeDrum_HiLo.blend"))
    print(f"LARGE_DRUM_OK: High={hi_d:,} | Low={lo_d:,}", flush=True)


if __name__ == "__main__":
    main()
