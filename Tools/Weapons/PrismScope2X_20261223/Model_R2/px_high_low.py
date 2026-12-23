"""PX-20 (prism_scope_2x) Model R2 | Step 1: Build High-Poly source (PX20_High.blend) and Game Low-Poly LOD0
with 4 clean material slots matching ScopeOpticalPresentation::ResolveFittedGlass:
  Slot 0 (M_PX20_Housing_4K)  : Optical main tube, 8 objective flutes, internal baffles, titanium exo-armor collars,
                                central CNC prism saddle, port ceramic ID plate (PX-20 / 2X24 / QR), starboard spec
                                plate (IPX8 / N2 / 0.5 MOA), skeletonized cantilever riser, flush upper rail deck
                                (Z >= 0), and modular Picatinny lower jaws/recoil lugs (rail_only=1, dropped cleanly
                                for M16A2 / ASH12 LowPlate bespoke adapters!).
  Slot 1 (M_PX20_Controls_4K) : Top 0.5 MOA capped elevation turret (UP), starboard 0.5 MOA windage turret (R),
                                port illumination rheostat & CR2032 battery cap (2X / NV / CR2032), 48-tooth EPDM
                                diopter grip ring (+ / 0 / -), top backup iron sight + glowing green tritium pip,
                                port QD throw lever + crimson safety catch + real 3D Torx T20 cross-bolts.
  Slot 2 (Scope2X_Glass)      : Multi-coated emerald-indigo objective AR lens (X=-52.1 mm) + expanded wide-FOV
                                Ø 36.0 mm (R=18.0 mm) flat rear ocular PiP display glass (X=+58.4 mm).
  Slot 3 (Scope2X_Reticle)    : Non-ADS / 3P / Gunsmith inspection fallback CQB-BDC etched reticle disk at X=+57.8 mm
                                (hidden automatically during ADS by ScopeOpticalPresentation Out.OriginalReticle).

Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/PrismScope2X_20261223/Model_R2/px_high_low.py -- <dst-dir> <work-dir>
"""
import bpy, bmesh, math, sys, json
import numpy as np
from math import sin, cos, pi, tau, radians
from pathlib import Path
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from industrial_font import layout_word

args = sys.argv[sys.argv.index('--') + 1:]
dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
dst.mkdir(parents=True, exist_ok=True)
work.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = 'MILLIMETERS'

def make_mat(name, rgb, metal=1.0, rough=0.38, emit=None):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.0)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*rgb, 1.0)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if emit:
        p.inputs['Emission Color'].default_value = (*emit[0], 1.0)
        p.inputs['Emission Strength'].default_value = emit[1]
    return m

# Material IDs 1..20 (exact match to px_bake.py PALETTE!)
MATS = {
    1:  make_mat('01_Graphite_7075',    (0.030, 0.034, 0.039), 1.0, 0.40),
    2:  make_mat('02_Midnight_Blasted', (0.016, 0.019, 0.023), 1.0, 0.37),
    3:  make_mat('03_Titanium_Armor',   (0.064, 0.070, 0.078), 1.0, 0.32),
    4:  make_mat('04_Machined_Ti',      (0.132, 0.142, 0.152), 1.0, 0.27),
    5:  make_mat('05_Bright_Steel',     (0.285, 0.300, 0.316), 1.0, 0.21),
    6:  make_mat('06_Hard_Brass',       (0.325, 0.248, 0.116), 1.0, 0.25),
    7:  make_mat('07_EPDM_Diopter',     (0.012, 0.014, 0.017), 0.0, 0.66),
    8:  make_mat('08_Nitrile_Seal',     (0.005, 0.006, 0.007), 0.0, 0.54),
    9:  make_mat('09_Baffle_Black',     (0.002, 0.0025, 0.003), 0.0, 0.88),
    10: make_mat('10_Crimson_Anodized', (0.470, 0.032, 0.032), 1.0, 0.27),
    11: make_mat('11_Crimson_Enamel',   (0.680, 0.055, 0.050), 0.0, 0.30),
    12: make_mat('12_Laser_White',      (0.600, 0.625, 0.645), 0.0, 0.46),
    13: make_mat('13_Muted_Etch',       (0.255, 0.280, 0.305), 0.0, 0.52),
    14: make_mat('14_Ceramic_ID',       (0.014, 0.017, 0.021), 0.0, 0.50),
    15: make_mat('15_Tritium_Green',    (0.180, 0.960, 0.360), 0.0, 0.14, emit=((0.16, 1.0, 0.34), 5.0)),
    16: make_mat('16_Ruby_Index_LED',   (0.950, 0.080, 0.060), 0.0, 0.14, emit=((1.0, 0.09, 0.06), 4.5)),
    17: make_mat('17_Etched_Reticle',   (1.000, 0.025, 0.015), 0.0, 0.08, emit=((1.0, 0.02, 0.01), 4.0)),
    18: make_mat('18_AR_Lens_Glass',    (0.160, 0.820, 0.800), 0.0, 0.022),
    19: make_mat('19_Dark_Nitride',     (0.010, 0.012, 0.015), 1.0, 0.34),
    20: make_mat('20_Adapter_Shoe',     (0.024, 0.027, 0.032), 1.0, 0.40),
}
MAT_ID_BY_NAME = {m.name: mid for mid, m in MATS.items()}

X, Y, Z = 0, 1, 2
OPT_Z = 40.0  # Exact legacy optical centerline Z = 40.00 mm!

def xyz(axis, d, u, v):
    return ((d, u, v), (u, d, v), (u, v, d))[axis]

def chamfer_rect(cx, cy, w, h, c):
    hw, hh = w * 0.5, h * 0.5
    c = min(c, hw * 0.85, hh * 0.85)
    return [
        (cx - hw + c, cy - hh), (cx + hw - c, cy - hh),
        (cx + hw, cy - hh + c), (cx + hw, cy + hh - c),
        (cx + hw - c, cy + hh), (cx - hw + c, cy + hh),
        (cx - hw, cy + hh - c), (cx - hw, cy - hh + c),
    ]

def rrect(cx, cy, w, h, r, seg=5):
    hw, hh = w * 0.5, h * 0.5
    r = min(r, hw * 0.9, hh * 0.9)
    pts = []
    corners = [
        (cx + hw - r, cy - hh + r, -pi * 0.5, 0.0),
        (cx + hw - r, cy + hh - r, 0.0, pi * 0.5),
        (cx - hw + r, cy + hh - r, pi * 0.5, pi),
        (cx - hw + r, cy - hh + r, pi, 1.5 * pi),
    ]
    for ox, oy, a0, a1 in corners:
        for i in range(seg + 1):
            a = a0 + (a1 - a0) * i / seg
            pts.append((ox + r * cos(a), oy + r * sin(a)))
    return pts

def round_poly(pts, radii, seg=5):
    """Replace sharp 2D polygon corners with true multi-segment circular arc fillets."""
    n = len(pts)
    r_list = [radii] * n if isinstance(radii, (int, float)) else list(radii)
    out = []
    for i in range(n):
        p0 = pts[(i - 1) % n]; p = pts[i]; p1 = pts[(i + 1) % n]
        r = float(r_list[i])
        v1x, v1y = p0[0] - p[0], p0[1] - p[1]
        v2x, v2y = p1[0] - p[0], p1[1] - p[1]
        l1 = math.hypot(v1x, v1y); l2 = math.hypot(v2x, v2y)
        if r <= 1e-4 or l1 < 1e-5 or l2 < 1e-5:
            out.append(p); continue
        e1x, e1y = v1x / l1, v1y / l1
        e2x, e2y = v2x / l2, v2y / l2
        dot = max(-0.9999, min(0.9999, e1x * e2x + e1y * e2y))
        ha = 0.5 * math.acos(dot)
        if ha < 1e-3 or ha > pi * 0.499:
            out.append(p); continue
        tan_ha = math.tan(ha)
        d = min(r / tan_ha, 0.46 * l1, 0.46 * l2)
        r_eff = d * tan_ha
        bx, by = e1x + e2x, e1y + e2y
        bl = math.hypot(bx, by)
        if bl < 1e-6:
            out.append(p); continue
        bx /= bl; by /= bl
        cx = p[0] + bx * (r_eff / math.sin(ha))
        cy = p[1] + by * (r_eff / math.sin(ha))
        t1x, t1y = p[0] + e1x * d, p[1] + e1y * d
        t2x, t2y = p[0] + e2x * d, p[1] + e2y * d
        a1 = math.atan2(t1y - cy, t1x - cx)
        a2 = math.atan2(t2y - cy, t2x - cx)
        da = (a2 - a1 + pi) % tau - pi
        for k in range(seg + 1):
            a = a1 + da * k / seg
            out.append((cx + r_eff * cos(a), cy + r_eff * sin(a)))
    return out

def inset_poly(pts, inset_dist):
    """Uniformly inset a 2D closed polygon along smooth vertex miter normals (handles CW or CCW)."""
    if abs(inset_dist) < 1e-6:
        return list(pts)
    n = len(pts)
    area2 = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sgn = 1.0 if area2 >= 0 else -1.0
    out = []
    for i in range(n):
        p0 = pts[(i - 1) % n]; p = pts[i]; p1 = pts[(i + 1) % n]
        dx1, dy1 = p[0] - p0[0], p[1] - p0[1]; l1 = max(1e-8, math.hypot(dx1, dy1))
        dx2, dy2 = p1[0] - p[0], p1[1] - p[1]; l2 = max(1e-8, math.hypot(dx2, dy2))
        n1x, n1y = sgn * (-dy1 / l1), sgn * (dx1 / l1)
        n2x, n2y = sgn * (-dy2 / l2), sgn * (dx2 / l2)
        mx, my = n1x + n2x, n1y + n2y
        ml = math.hypot(mx, my)
        if ml < 1e-6:
            out.append((p[0] + n1x * inset_dist, p[1] + n1y * inset_dist))
        else:
            mx /= ml; my /= ml
            denom = max(0.62, mx * n1x + my * n1y)
            sc = inset_dist / denom
            out.append((p[0] + mx * sc, p[1] + my * sc))
    return out

def curved_wrap_stations(pts, d0, d1, r_wrap, arc_segs=4):
    """Build smooth quarter-circle curved-arc wrap stations from d0 to d1 around any 2D profile!"""
    r_w = min(r_wrap, abs(d1 - d0) * 0.42)
    sts = []
    for k in range(arc_segs + 1):
        th = (pi * 0.5) * k / arc_segs
        d = d0 + r_w * (1.0 - cos(th))
        ins = r_w * (1.0 - sin(th))
        sts.append((d, inset_poly(pts, ins)))
    for k in range(arc_segs, -1, -1):
        th = (pi * 0.5) * k / arc_segs
        d = d1 - r_w * (1.0 - cos(th))
        ins = r_w * (1.0 - sin(th))
        sts.append((d, inset_poly(pts, ins)))
    return sts

def circle_pts(cx, cy, r, n=48):
    return [(cx + r * cos(i * tau / n), cy + r * sin(i * tau / n)) for i in range(n)]

def knurl_pts(cx, cy, r_outer, r_inner, teeth=36):
    n = teeth * 2
    return [(cx + (r_outer if i % 2 == 0 else r_inner) * cos(i * tau / n),
             cy + (r_outer if i % 2 == 0 else r_inner) * sin(i * tau / n)) for i in range(n)]


def build_variant(is_high):
    col = bpy.data.collections.new('PX20_High' if is_high else 'PX20_Low')
    scene.collection.children.link(col)
    records = []

    seg_tube = 72 if is_high else 56
    seg_cyl  = 64 if is_high else 44
    seg_sm   = 44 if is_high else 28
    seg_torx = 36 if is_high else 24
    bev_seg  = 3 if is_high else 2
    bev_sc   = 1.0 if is_high else 0.82

    def register(ob, name, slot, decal=0, rail_only=0, cyl=None):
        records.append((ob, {
            'name': name,
            'slot': int(slot),
            'decal': int(decal),
            'rail_only': int(rail_only),
            'cyl': cyl,
        }))
        return ob

    def mk_mesh(name, verts, faces, mat_id):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.update()
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        col.objects.link(ob)
        me.materials.append(MATS[mat_id])
        return ob

    def finish(o, b=0.12, ang=29, force_bevel=False):
        if b > 0 and (is_high or force_bevel):
            v = o.modifiers.new('Bevel', 'BEVEL')
            v.width = b * bev_sc
            v.segments = bev_seg
            v.limit_method = 'ANGLE'; v.angle_limit = radians(ang)
            v.harden_normals = True; v.use_clamp_overlap = True
        if b >= 0:
            n = o.modifiers.new('WN', 'WEIGHTED_NORMAL')
            n.keep_sharp = True; n.weight = 48
        return o

    def subtract(o, tool):
        m = o.modifiers.new('Bool', 'BOOLEAN')
        m.operation = 'DIFFERENCE'; m.solver = 'EXACT'; m.object = tool
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(tool, do_unlink=True)

    def sweep(name, axis, stations, mat_id, b=-1, smooth_cyl=False, force_bevel=False):
        verts, faces = [], []
        n = len(stations[0][1])
        for d, loop in stations:
            verts.extend(xyz(axis, d, u, v) for u, v in loop)
        for j in range(len(stations) - 1):
            p, q = j * n, (j + 1) * n
            for i in range(n):
                k = (i + 1) % n
                faces.append((p + i, p + k, q + k, q + i))
        faces.append(tuple(range(n - 1, -1, -1)))
        end = (len(stations) - 1) * n
        faces.append(tuple(range(end, end + n)))
        o = mk_mesh(name, verts, faces, mat_id)
        if smooth_cyl:
            for poly in o.data.polygons:
                poly.use_smooth = True
        return finish(o, b, force_bevel=force_bevel) if b >= 0 else o

    def extr(name, axis, pts, a, c, mat_id, b=-1, smooth_cyl=False, force_bevel=False):
        return sweep(name, axis, [(a, pts), (c, pts)], mat_id, b, smooth_cyl, force_bevel)

    def slab(name, axis, cx, cy, w, h, r, a, c, mat_id, b=0.08, force_bevel=False):
        pts = chamfer_rect(cx, cy, w, h, r) if r > 0 else [
            (cx - w * 0.5, cy - h * 0.5), (cx + w * 0.5, cy - h * 0.5),
            (cx + w * 0.5, cy + h * 0.5), (cx - w * 0.5, cy + h * 0.5),
        ]
        return extr(name, axis, pts, a, c, mat_id, b, force_bevel=force_bevel)

    def disc(name, axis, cx, cy, r, a, c, mat_id, b=0.05, n=None, force_bevel=False):
        return extr(name, axis, circle_pts(cx, cy, r, n or seg_sm), a, c, mat_id, b, True, force_bevel)

    def ring(name, axis, cx, cy, r_out, r_in, a, c, mat_id, b=0.05, n=None, force_bevel=False):
        nn = n or seg_cyl
        verts, faces = [], []
        for z in (a, c):
            for r in (r_out, r_in):
                for i in range(nn):
                    ang = i * tau / nn
                    verts.append(xyz(axis, z, cx + r * cos(ang), cy + r * sin(ang)))
        for i in range(nn):
            k = (i + 1) % nn
            o0, o1 = i, k; i0, i1 = nn + i, nn + k
            o2, o3 = 2 * nn + i, 2 * nn + k; i2, i3 = 3 * nn + i, 3 * nn + k
            faces.extend([(o0, o1, o3, o2), (i1, i0, i2, i3), (o2, o3, i3, i2), (o1, o0, i0, i1)])
        o = mk_mesh(name, verts, faces, mat_id)
        for poly in o.data.polygons:
            poly.use_smooth = True
        return finish(o, b, force_bevel=force_bevel) if b >= 0 else o

    def loft_tube(name, st_out, st_in, mat_id, b=0.06, force_bevel=False):
        n = len(st_out[0][1])
        m = len(st_out)
        verts, faces = [], []
        for x, lp in st_out:
            verts.extend((x, y, z) for y, z in lp)
        for x, lp in st_in:
            verts.extend((x, y, z) for y, z in lp)
        off = m * n
        for j in range(m - 1):
            p0, p1 = j * n, (j + 1) * n
            q0, q1 = off + j * n, off + (j + 1) * n
            for i in range(n):
                k = (i + 1) % n
                faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
                faces.append((q0 + k, q0 + i, q1 + i, q1 + k))
        for i in range(n):
            k = (i + 1) % n
            faces.append((i, off + i, off + k, k))
            e0, e1 = (m - 1) * n, off + (m - 1) * n
            faces.append((e0 + k, e1 + k, e1 + i, e0 + i))
        o = mk_mesh(name, verts, faces, mat_id)
        for poly in o.data.polygons:
            poly.use_smooth = True
        return finish(o, b, force_bevel=force_bevel) if b >= 0 else o

    def torx_screw(name, axis, cx, cy, face_d, out_dir, r, mat_id, slot=1):
        d0 = face_d - out_dir * 0.45
        d1 = face_d + out_dir * 0.42
        d2 = face_d + out_dir * 0.60
        o = sweep(name, axis, [
            (d0, circle_pts(cx, cy, r, seg_torx)),
            (d1, circle_pts(cx, cy, r, seg_torx)),
            (d2, circle_pts(cx, cy, r * 0.78, seg_torx)),
        ], mat_id, b=-1, smooth_cyl=True)
        n_lb = 36 if is_high else 18
        lobe = [(cx + r * (0.43 + 0.13 * cos(6 * i * tau / n_lb)) * cos(i * tau / n_lb),
                 cy + r * (0.43 + 0.13 * cos(6 * i * tau / n_lb)) * sin(i * tau / n_lb)) for i in range(n_lb)]
        c_in, c_out = face_d + out_dir * 0.10, face_d + out_dir * 0.78
        subtract(o, extr('__torx', axis, lobe, min(c_in, c_out), max(c_in, c_out), mat_id, -1))
        finish(o, 0.03, 29, force_bevel=False)
        return register(o, name, slot, decal=0, cyl=(-1, axis, cx, cy))

    def add_stencil_decal(name, text, cx, cy_or_z, d_surf, height, mat_id, slot, plane='port', tracking=0.22, total_width=None, rot_z=0.0):
        """High-poly solid laser-stencil decals baked crisp into 4K PBR textures via Embree."""
        if not is_high:
            return None
        polys = layout_word(text, height, tracking=tracking, total_width=total_width)
        cu = bpy.data.curves.new(name, 'CURVE')
        cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
        cu.extrude = 0.09
        cu.bevel_depth = 0.012; cu.bevel_resolution = 1
        for poly in polys:
            sp = cu.splines.new('POLY')
            sp.points.add(len(poly) - 1)
            for idx, (px, pz) in enumerate(poly):
                sp.points[idx].co = (px, pz, 0.0, 1.0)
            sp.use_cyclic_u = True
        ob = bpy.data.objects.new(name, cu)
        col.objects.link(ob)
        ob.data.materials.append(MATS[mat_id])
        if plane == 'port':
            ob.rotation_euler = (radians(90.0), 0.0, 0.0)
            ob.location = (cx, d_surf - 0.08, cy_or_z)
        elif plane == 'starboard':
            ob.rotation_euler = (radians(90.0), 0.0, radians(180.0))
            ob.location = (cx, d_surf + 0.08, cy_or_z)
        elif plane == 'top':
            ob.rotation_euler = (0.0, 0.0, radians(rot_z))
            ob.location = (cx, cy_or_z, d_surf + 0.08)
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ob.select_set(False)
        return register(ob, name, slot, decal=1)

    # ==========================================================================
    # SLOT 0 — HOUSING 4K PBR (Optical Tube, Prism Saddle, Exo-Armor, ID Plates, Cantilever Base)
    # ==========================================================================
    # 1) Continuous Hollow Optical Main Tube (Objective -63.5 .. Ultra-Thin 2.2 mm Ocular Rim +62.0 mm!)
    outer_st = [
        (-63.5, circle_pts(0, OPT_Z, 18.6, seg_tube)),
        (-62.0, circle_pts(0, OPT_Z, 19.4, seg_tube)),
        (-40.0, circle_pts(0, OPT_Z, 19.4, seg_tube)),
        (-35.5, circle_pts(0, OPT_Z, 17.6, seg_tube)),
        (-26.0, circle_pts(0, OPT_Z, 17.8, seg_tube)),
        ( 16.0, circle_pts(0, OPT_Z, 18.2, seg_tube)),
        ( 23.0, circle_pts(0, OPT_Z, 20.8, seg_tube)),
        ( 44.0, circle_pts(0, OPT_Z, 21.0, seg_tube)),
        ( 47.0, circle_pts(0, OPT_Z, 20.2, seg_tube)),
        ( 60.5, circle_pts(0, OPT_Z, 20.2, seg_tube)),
        ( 62.0, circle_pts(0, OPT_Z, 19.4, seg_tube)),
    ]
    inner_st = [
        (-63.5, circle_pts(0, OPT_Z, 17.2, seg_tube)),
        (-62.0, circle_pts(0, OPT_Z, 16.6, seg_tube)),
        (-40.0, circle_pts(0, OPT_Z, 15.4, seg_tube)),
        (-35.5, circle_pts(0, OPT_Z, 14.6, seg_tube)),
        (-26.0, circle_pts(0, OPT_Z, 14.8, seg_tube)),
        ( 16.0, circle_pts(0, OPT_Z, 15.4, seg_tube)),
        ( 23.0, circle_pts(0, OPT_Z, 17.2, seg_tube)),
        ( 44.0, circle_pts(0, OPT_Z, 18.0, seg_tube)),
        ( 47.0, circle_pts(0, OPT_Z, 18.0, seg_tube)),
        ( 60.5, circle_pts(0, OPT_Z, 18.0, seg_tube)),
        ( 62.0, circle_pts(0, OPT_Z, 18.1, seg_tube)),
    ]
    register(loft_tube('PX20 optical main tube', outer_st, inner_st, 1, b=0.06),
             'PX20 optical main tube', 0, cyl=(X, 0.0, OPT_Z))

    # Internal Anti-Glare Optical Baffles (4 matte-black rings inside objective/ocular cones)
    for bx, ri, ro in [(-59.5, 16.2, 17.0), (-56.0, 15.8, 16.6), (-52.5, 15.5, 16.3), (56.8, 17.95, 18.15)]:
        register(ring(f'Optical baffle {bx}', X, 0, OPT_Z, ro, ri, bx - 0.65, bx + 0.65, 9, b=0.02, n=seg_cyl),
                 f'Optical baffle {bx}', 0, cyl=(X, 0.0, OPT_Z))

    # Objective Protective Titanium Crown, Crimson Accent Band & 8 Radial CNC Cooling Flutes
    register(ring('Objective titanium crown', X, 0, OPT_Z, 19.65, 17.30, -63.8, -61.6, 3, b=0.08, n=seg_tube, force_bevel=True),
             'Objective titanium crown', 0, cyl=(X, 0.0, OPT_Z))
    register(ring('Objective crimson ring', X, 0, OPT_Z, 19.55, 19.15, -42.6, -41.4, 10, b=0.03, n=seg_cyl),
             'Objective crimson ring', 0, cyl=(X, 0.0, OPT_Z))
    for fi in range(8):
        ang = fi * tau / 8 + pi / 8
        fy, fz = 19.2 * cos(ang), OPT_Z + 19.2 * sin(ang)
        register(disc(f'Objective flute {fi}', X, fy, fz, 0.85, -58.5, -44.5, 2, b=0.04, n=16),
                 f'Objective flute {fi}', 0)

    # Ultra-Thin Chamfered 2.2 mm Titanium Ocular Eyecup Lip & Rear Crimson Thread
    register(ring('Ocular thin titanium lip', X, 0, OPT_Z, 20.25, 18.02, 59.8, 62.2, 3, b=0.05, n=seg_tube, force_bevel=True),
             'Ocular thin titanium lip', 0, cyl=(X, 0.0, OPT_Z))
    register(ring('Ocular crimson thread', X, 0, OPT_Z, 20.38, 20.05, 55.2, 56.2, 10, b=0.02, n=seg_cyl),
             'Ocular crimson thread', 0, cyl=(X, 0.0, OPT_Z))

    # 2) Sculpted Curved-Arc Central Prism Saddle & Front/Rear Titanium Exo-Armor Shoulder Collars!
    # Replaces harsh 90-deg stepped octagons with smooth rounded cross-sections + quarter-circle front/rear barrel wraps!
    saddle_prof = round_poly([
        (-14.0, 17.5), ( 14.0, 17.5),
        ( 19.2, 24.5), ( 19.2, 51.5),
        ( 13.8, 59.2), (-13.8, 59.2),
        (-19.2, 51.5), (-19.2, 24.5),
    ], 5.4, seg=5 if is_high else 4)
    saddle = sweep('Prism central saddle', X, curved_wrap_stations(saddle_prof, -27.5, 21.0, 1.8, arc_segs=4 if is_high else 3), 1, -1, smooth_cyl=True)
    subtract(saddle, disc('__bore', X, 0, OPT_Z, 15.0, -32.0, 26.0, 1, -1, 48))
    finish(saddle, 0.14, force_bevel=True)
    register(saddle, 'Prism central saddle', 0)

    exo_prof = round_poly([
        (-15.6, 20.5), ( 15.6, 20.5),
        ( 20.4, 27.0), ( 20.4, 51.2),
        ( 14.6, 60.4), (-14.6, 60.4),
        (-20.4, 51.2), (-20.4, 27.0),
    ], 5.8, seg=5 if is_high else 4)
    for rx0, rx1, rtag in [(-29.2, -19.5, 'Front'), (12.8, 22.4, 'Rear')]:
        rib = sweep(f'Exo armor collar {rtag}', X, curved_wrap_stations(exo_prof, rx0, rx1, 2.0, arc_segs=4 if is_high else 3), 3, -1, smooth_cyl=True)
        subtract(rib, disc(f'__exo_{rtag}', X, 0, OPT_Z, 17.5, rx0 - 2.0, rx1 + 2.0, 3, -1, 48))
        finish(rib, 0.14, force_bevel=True)
        register(rib, f'Exo armor collar {rtag}', 0)

    # 4x Flush Titanium Torx T10 Shoulder Bolts on Front/Rear Exo Collars (upper chamfer flanks!)
    for sgn, tag in ((-1, 'port'), (1, 'stbd')):
        for bx in (-24.3, 17.6):
            torx_screw(f'Exo bolt {tag} {bx}', Y, bx, 46.8, sgn * 20.32, sgn, 1.15, 4, slot=0)

    # Port Recessed Ceramic ID Nameplate (smooth curved arc corners matching rounded exo collar!)
    register(extr('Port ceramic ID plate', Y, rrect(-24.2, 34.5, 10.2, 9.8, 1.8, seg=4), -20.58, -20.15, 14, 0.05, smooth_cyl=True),
             'Port ceramic ID plate', 0)
    add_stencil_decal('Decal PX20',  'PX-20', -24.2, 36.8, -20.58, 1.85, 12, 0, 'port', total_width=8.2)
    add_stencil_decal('Decal 2X24',  '2X24',  -24.2, 33.4, -20.58, 1.30, 13, 0, 'port', total_width=6.6)
    if is_high:
        # Micro QR matrix under 2X24 on front port ceramic plate
        qr5 = ['11101', '10110', '11001', '10011', '11111']
        for r_i, row in enumerate(qr5):
            for c_i, ch in enumerate(row):
                if ch == '1':
                    register(slab(f'Decal QR_p_{r_i}_{c_i}', Y, -25.8 + c_i * 0.48, 31.8 - r_i * 0.42,
                                  0.40, 0.36, 0.0, -20.68, -20.54, 13, -1), f'Decal QR_p_{r_i}_{c_i}', 0, decal=1)
        # Rear port exo shoulder signature crimson/silver tri-stripe
        for k in range(3):
            kx = 15.0 + k * 1.65
            register(extr(f'Decal shoulder stripe {k}', Y,
                          [(kx, 33.2), (kx + 0.65, 33.2), (kx + 1.45, 37.8), (kx + 0.80, 37.8)],
                          -20.68, -20.36, 11 if k == 0 else 5, 0.015), f'Decal shoulder stripe {k}', 0, decal=1)

    # Starboard Recessed Spec Plate (IPX8 / N2 PURGED / 0.5 MOA) — smooth curved corners!
    register(extr('Starboard ceramic spec plate', Y, rrect(-24.2, 34.5, 10.2, 9.8, 1.8, seg=4), 20.15, 20.58, 14, 0.05, smooth_cyl=True),
             'Starboard ceramic spec plate', 0)
    add_stencil_decal('Decal IPX8',   'IPX8',   -24.2, 36.8, 20.58, 1.60, 12, 0, 'starboard', total_width=7.8)
    add_stencil_decal('Decal 05MOA',  '0.5 MOA',-24.2, 33.4, 20.58, 1.12, 13, 0, 'starboard', total_width=8.2)
    add_stencil_decal('Decal N2',     'N2',     -24.2, 31.0, 20.58, 0.95, 11, 0, 'starboard', total_width=2.8)
    if is_high:
        for k in range(3):
            kx = 15.0 + k * 1.65
            register(extr(f'Decal stbd stripe {k}', Y,
                          [(kx, 33.2), (kx + 0.65, 33.2), (kx + 1.45, 37.8), (kx + 0.80, 37.8)],
                          20.36, 20.68, 11 if k == 0 else 5, 0.015), f'Decal stbd stripe {k}', 0, decal=1)

    # 3) Sculpted Curved-Arc Skeletonized Cantilever Riser & Centered 50.0 mm MIL-STD-1913 Rail Base
    riser_prof = round_poly([
        (-25.0,  5.0), ( 25.0,  5.0), ( 25.0, 11.5), ( 18.5, 20.5),
        (-23.5, 20.5), (-25.0, 11.5),
    ], [2.4, 2.4, 3.8, 3.2, 3.2, 3.8], seg=4)
    riser = sweep('Mount cantilever bridge', Y, curved_wrap_stations(riser_prof, -14.8, 14.8, 1.8, arc_segs=3), 1, -1, smooth_cyl=True)
    cut_f = round_poly([(-18.5, 8.6), (-3.0, 8.6), (-4.8, 16.2), (-15.5, 16.2)], 2.4, seg=4)
    cut_r = round_poly([(  3.0, 8.6), (17.5, 8.6), (14.2, 16.2), (  4.8, 16.2)], 2.4, seg=4)
    subtract(riser, extr('__cut_f', Y, cut_f, -18.0, 18.0, 1, -1))
    subtract(riser, extr('__cut_r', Y, cut_r, -18.0, 18.0, 1, -1))
    finish(riser, 0.24, force_bevel=True)
    register(riser, 'Mount cantilever bridge', 0)

    # Flush Upper Rail Clamp Deck (Smooth Curved-Arc Wrap!)
    deck_prof = round_poly([(-15.4, 0.0), (15.4, 0.0), (16.4, 2.8), (15.4, 6.0), (-15.4, 6.0), (-16.4, 2.8)],
                           [0.6, 0.6, 2.0, 1.8, 1.8, 2.0], seg=4)
    register(sweep('Upper rail clamp deck', X, curved_wrap_stations(deck_prof, -25.0, 25.0, 1.3, arc_segs=3), 2, 0.10, smooth_cyl=True, force_bevel=True),
             'Upper rail clamp deck', 0)

    # Port & Starboard Upper Clamp Bars (Smooth Curved-Arc Ends!)
    bar_up = round_poly([(-24.2, 0.05), (24.2, 0.05), (24.8, 1.2), (24.8, 4.4), (23.4, 6.0), (-23.4, 6.0), (-24.8, 4.4), (-24.8, 1.2)],
                        [0.8, 0.8, 1.6, 1.6, 1.8, 1.8, 1.6, 1.6], seg=4)
    register(sweep('Port rail clamp bar', Y, curved_wrap_stations(bar_up, -18.8, -16.0, 0.70, arc_segs=2), 2, 0.08, smooth_cyl=True, force_bevel=True),
             'Port rail clamp bar', 0)
    register(sweep('Starboard rail clamp bar', Y, curved_wrap_stations(bar_up, 16.0, 18.4, 0.65, arc_segs=2), 2, 0.08, smooth_cyl=True, force_bevel=True),
             'Starboard rail clamp bar', 0)

    # MODULAR PICATINNY LOWER JAWS & DUAL RECOIL LUGS (Z = -3.8 .. 0.0 mm — rail_only=1!)
    # Inner rail clearance ±12.10 mm top -> ±11.00 mm dovetail hook: hugs BOTH ±10.6 mm Picatinny & ±12.25 mm M870/RSH12 seats!
    for sign, tag in ((-1, 'port'), (1, 'stbd')):
        claw = [
            (sign * 11.20,  0.00), (sign * 12.20, -0.95), (sign * 11.05, -2.55),
            (sign * 11.45, -3.80), (sign * 14.60, -3.80), (sign * 16.40, -1.50), (sign * 16.40, 0.05),
        ]
        if sign < 0:
            claw = list(reversed(claw))
        register(extr(f'Picatinny lower jaw {tag}', X, claw, -24.5, 24.5, 2, 0.12, force_bevel=True),
                 f'Picatinny lower jaw {tag}', 0, rail_only=1)
    for lx in (-13.5, 13.5):
        register(slab(f'Picatinny recoil lug {lx}', Z, lx, 0.0, 5.0, 21.6, 0.3, -2.1, 0.2, 4, 0.06),
                 f'Picatinny recoil lug {lx}', 0, rail_only=1)

    # ==========================================================================
    # SLOT 1 — CONTROLS 4K PBR + EMISSIVE (Turrets, Rheostat, Diopter, Backup Tritium, QD Hardware)
    # ==========================================================================
    t_x = -3.5

    # 1) Top Low-Profile 0.5 MOA Capped Elevation Turret (Z = 58.2 .. 65.7 mm)
    register(disc('Elev turret base boss', Z, t_x, 0.0, 9.6, 58.2, 60.4, 2, 0.10, seg_cyl),
             'Elev turret base boss', 1, cyl=(Z, t_x, 0.0))
    register(ring('Elev crimson zero ring', Z, t_x, 0.0, 9.25, 8.50, 60.2, 61.1, 10, 0.03, seg_cyl),
             'Elev crimson zero ring', 1, cyl=(Z, t_x, 0.0))
    register(ring('Elev brass collar', Z, t_x, 0.0, 8.55, 7.60, 60.9, 61.4, 6, 0.02, seg_cyl),
             'Elev brass collar', 1, cyl=(Z, t_x, 0.0))
    register(extr('Elev knurled cap', Z, knurl_pts(t_x, 0.0, 9.0, 8.45, 36), 61.2, 65.2, 3, 0.05),
             'Elev knurled cap', 1, cyl=(Z, t_x, 0.0))
    register(disc('Elev cap crown', Z, t_x, 0.0, 7.6, 65.0, 65.7, 4, 0.08, seg_cyl, force_bevel=True),
             'Elev cap crown', 1, cyl=(Z, t_x, 0.0))
    add_stencil_decal('Decal Elev UP',    'UP',      t_x - 0.6, 0.0, 65.70, 2.35, 12, 1, 'top', rot_z=90.0)
    add_stencil_decal('Decal Elev MOA',   '0.5 MOA', t_x + 3.4, 0.0, 65.70, 0.95, 13, 1, 'top', rot_z=90.0)
    if is_high:
        for ti in range(12):
            ang = ti * tau / 12
            register(disc(f'Decal E_tick {ti}', Z, t_x + 6.4 * cos(ang), 6.4 * sin(ang), 0.20, 65.68, 65.80, 12, -1, 10),
                     f'Decal E_tick {ti}', 1, decal=1)
    for sy in (-11.2, 11.2):
        register(extr(f'Elev guard {sy}', Z, rrect(t_x, sy, 14.5, 2.8, 1.2, seg=4), 58.5, 62.8, 2, 0.24, smooth_cyl=True, force_bevel=True),
                 f'Elev guard {sy}', 1)

    # 2) Starboard (+Y) 0.5 MOA Capped Windage Turret (Y = +18.4 .. +26.5 mm)
    register(disc('Wind turret base boss', Y, t_x, OPT_Z, 9.6, 18.4, 21.0, 2, 0.10, seg_cyl),
             'Wind turret base boss', 1, cyl=(Y, t_x, OPT_Z))
    register(ring('Wind crimson zero ring', Y, t_x, OPT_Z, 9.25, 8.50, 20.8, 21.7, 10, 0.03, seg_cyl),
             'Wind crimson zero ring', 1, cyl=(Y, t_x, OPT_Z))
    register(ring('Wind brass collar', Y, t_x, OPT_Z, 8.55, 7.60, 21.5, 22.0, 6, 0.02, seg_cyl),
             'Wind brass collar', 1, cyl=(Y, t_x, OPT_Z))
    register(extr('Wind knurled cap', Y, knurl_pts(t_x, OPT_Z, 9.0, 8.45, 36), 21.8, 26.0, 3, 0.05),
             'Wind knurled cap', 1, cyl=(Y, t_x, OPT_Z))
    register(disc('Wind cap crown', Y, t_x, OPT_Z, 7.6, 25.8, 26.5, 4, 0.08, seg_cyl, force_bevel=True),
             'Wind cap crown', 1, cyl=(Y, t_x, OPT_Z))
    add_stencil_decal('Decal Wind R',   'R',       t_x, OPT_Z + 1.0, 26.50, 2.55, 12, 1, 'starboard')
    add_stencil_decal('Decal Wind MOA', '0.5 MOA', t_x, OPT_Z - 2.6, 26.50, 0.95, 13, 1, 'starboard')
    if is_high:
        for ti in range(12):
            ang = ti * tau / 12
            register(disc(f'Decal W_tick {ti}', Y, t_x + 6.4 * cos(ang), OPT_Z + 6.4 * sin(ang), 0.20, 26.48, 26.60, 12, -1, 10),
                     f'Decal W_tick {ti}', 1, decal=1)

    # 3) Port (-Y) Illumination Rheostat Drum + CR2032 Coin-Slot Battery Cap
    register(disc('Rheostat boss', Y, t_x, OPT_Z, 10.4, -21.2, -18.4, 2, 0.12, seg_cyl),
             'Rheostat boss', 1, cyl=(Y, t_x, OPT_Z))
    register(ring('Rheostat O-ring', Y, t_x, OPT_Z, 10.15, 9.50, -21.35, -21.05, 8, 0.02, seg_cyl),
             'Rheostat O-ring', 1, cyl=(Y, t_x, OPT_Z))
    register(extr('Rheostat knurl drum', Y, knurl_pts(t_x, OPT_Z, 10.1, 9.35, 32), -25.4, -21.1, 1, 0.05),
             'Rheostat knurl drum', 1, cyl=(Y, t_x, OPT_Z))
    register(ring('Rheostat crimson band', Y, t_x, OPT_Z, 9.5, 8.6, -26.0, -25.1, 10, 0.03, seg_cyl),
             'Rheostat crimson band', 1, cyl=(Y, t_x, OPT_Z))
    bat_c = disc('Rheostat CR2032 face', Y, t_x, OPT_Z, 8.2, -26.8, -25.8, 4, -1, seg_cyl)
    subtract(bat_c, slab('__bat_slot', Y, t_x, OPT_Z, 11.2, 1.50, 0.25, -27.4, -26.15, 4, -1))
    finish(bat_c, 0.06, force_bevel=True)
    register(bat_c, 'Rheostat CR2032 face', 1)
    add_stencil_decal('Decal Rheo 2X', '2X',     t_x, OPT_Z + 2.8, -26.80, 1.45, 12, 1, 'port')
    add_stencil_decal('Decal Rheo NV', 'NV',     t_x, OPT_Z - 2.8, -26.80, 1.35, 11, 1, 'port')
    add_stencil_decal('Decal CR2032',  'CR2032', t_x, OPT_Z + 5.1, -26.80, 0.92, 13, 1, 'port')
    if is_high:
        for ti in range(10):
            a = radians(-135 + ti * 30)
            register(disc(f'Decal Rheo_dot {ti}', Y, t_x + 9.2 * cos(a), OPT_Z + 9.2 * sin(a),
                          0.34, -21.35, -21.12, 11 if ti in (0, 5, 9) else 12, -1, 12),
                     f'Decal Rheo_dot {ti}', 1, decal=1)

    # 4) Quick-Focus 48-Tooth EPDM Diopter Ring & Index Collar
    register(extr('Diopter knurl ring', X, knurl_pts(0, OPT_Z, 21.15, 20.40, 48), 47.5, 55.2, 7, 0.04),
             'Diopter knurl ring', 1, cyl=(X, 0.0, OPT_Z))
    register(ring('Diopter index collar', X, 0, OPT_Z, 20.85, 20.10, 46.2, 47.6, 3, 0.05, seg_cyl),
             'Diopter index collar', 1, cyl=(X, 0.0, OPT_Z))
    add_stencil_decal('Decal Diop Plus', '+', 46.9, -2.8, OPT_Z + 20.85, 1.05, 12, 1, 'top', rot_z=90.0)
    add_stencil_decal('Decal Diop Zero', '0', 46.9,  0.0, OPT_Z + 20.85, 1.05, 11, 1, 'top', rot_z=90.0)
    add_stencil_decal('Decal Diop Min',  '-', 46.9,  2.8, OPT_Z + 20.85, 1.05, 12, 1, 'top', rot_z=90.0)

    # 5) Low-Profile Top Backup Iron Sight Ridge (Smooth Curved-Arc Contours!) + Tritium Pip
    register(extr('Top backup sight rib', Z, rrect(-24.0, 0.0, 18.0, 8.8, 3.2, seg=5), 59.0, 62.6, 2, 0.35, smooth_cyl=True, force_bevel=True),
             'Top backup sight rib', 1)
    register(extr('Backup sight left ear',  Y, rrect(-29.0, 63.4, 4.4, 3.2, 1.2, seg=4), -4.2, -2.0, 3, 0.20, smooth_cyl=True, force_bevel=True),
             'Backup sight left ear', 1)
    register(extr('Backup sight right ear', Y, rrect(-29.0, 63.4, 4.4, 3.2, 1.2, seg=4),  2.0,  4.2, 3, 0.20, smooth_cyl=True, force_bevel=True),
             'Backup sight right ear', 1)
    register(disc('Backup tritium fiber pip', X, 0.0, 63.1, 0.68, -30.5, -27.2, 15, -1, 20),
             'Backup tritium fiber pip', 1)

    # 6) Port QD Locking Throw Lever (Smooth Curved-Arc Arm!) & Twin Real 3D Torx T20 Cross-Bolts
    qd_px_prof = round_poly([
        (-21.0, 0.4), ( 7.5, 0.4), ( 9.5, 1.8), ( 9.5, 4.4),
        (  7.5, 5.4), (-19.2, 5.4), (-21.0, 3.6),
    ], 1.8, seg=4)
    register(sweep('QD throw lever', Y, curved_wrap_stations(qd_px_prof, -22.0, -18.8, 0.75, arc_segs=3), 3, 0.08, smooth_cyl=True, force_bevel=True), 'QD throw lever', 1)
    register(extr('QD crimson safety catch', Y, rrect(3.2, 2.9, 6.8, 2.8, 1.1, seg=4), -22.7, -21.6, 10, 0.12, smooth_cyl=True),
             'QD crimson safety catch', 1)
    register(disc('QD pivot barrel', Y, -16.0, 2.9, 2.75, -22.3, -18.6, 4, 0.06, seg_sm),
             'QD pivot barrel', 1, cyl=(Y, -16.0, 2.9))
    torx_screw('QD pivot Torx', Y, -16.0, 2.9, -22.25, -1, 1.65, 5, slot=1)
    register(disc('Rear bolt washer', Y, 15.5, 2.9, 2.65, -19.1, -18.4, 4, 0.05, seg_sm),
             'Rear bolt washer', 1, cyl=(Y, 15.5, 2.9))
    torx_screw('Rear cross-bolt', Y, 15.5, 2.9, -19.05, -1, 1.75, 5, slot=1)
    for bx in (-16.0, 15.5):
        register(disc(f'Starboard nut {bx}', Y, bx, 2.9, 2.55, 18.2, 19.3, 4, 0.06, seg_sm),
                 f'Starboard nut {bx}', 1, cyl=(Y, bx, 2.9))
    add_stencil_decal('Decal QD PX20', 'PX-20', -6.8, 2.9, -22.0, 1.45, 12, 1, 'port', total_width=9.2)

    # ==========================================================================
    # SLOT 2 — Scope2X_Glass (Objective AR Lens + Wide-FOV Ø 36.0 mm Flat Rear Ocular PiP Glass!)
    # CRITICAL PiP CONTRACT:
    #   - Ocular disk at X_pres = +58.4 mm (UE X = -5.84 cm, within 0.31 cm of SightRear -6.15 cm < Depth 1.0 cm!)
    #   - Radius = 18.00 mm (exact match to ScopeOpticalPresentation.cpp Radius = 1.80f!)
    #   - Objective disk at X_pres = -52.1 mm (UE X = +5.21 cm, outside Depth 1.0 cm -> stays transparent AR glass!)
    # ==========================================================================
    register(extr('Objective AR lens', X, circle_pts(0, OPT_Z, 15.60, seg_tube), -52.6, -51.6, 18, b=-1, smooth_cyl=False),
             'Objective AR lens', 2)
    register(extr('Ocular wide-FOV PiP glass', X, circle_pts(0, OPT_Z, 18.00, seg_tube), 58.15, 58.65, 18, b=-1, smooth_cyl=False),
             'Ocular wide-FOV PiP glass', 2)

    # ==========================================================================
    # SLOT 3 — Scope2X_Reticle (Non-ADS / 3P / Gunsmith fallback reticle disk right inside ocular glass!)
    # Hidden automatically during ADS by ScopeOpticalPresentation::ResolveFittedGlass (Out.OriginalReticle)!
    # ==========================================================================
    register(extr('Scope2X fallback reticle disk', X, circle_pts(0, OPT_Z, 17.50, 48 if is_high else 36), 57.75, 57.85, 17, b=-1, smooth_cyl=False),
             'Scope2X fallback reticle disk', 3)

    return col, records


def export_eval(records, npz_path, json_path):
    deps = bpy.context.evaluated_depsgraph_get()
    all_p, all_f, all_n, all_i, all_s, all_m = [], [], [], [], [], []
    meta = []
    v_off = 0
    for oi, (ob, info) in enumerate(records):
        eo = ob.evaluated_get(deps)
        me = eo.to_mesh()
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.to_mesh(me); bm.free()
        if len(me.polygons) == 0:
            eo.to_mesh_clear()
            continue
        M = eo.matrix_world
        M3 = M.to_3x3().inverted().transposed()
        verts = np.array([M @ v.co for v in me.vertices], dtype='f')
        faces = np.empty((len(me.polygons), 3), dtype='i')
        me.polygons.foreach_get('vertices', faces.ravel())
        ln = np.empty(len(me.loops) * 3, dtype='f')
        me.corner_normals.foreach_get('vector', ln)
        ln = ln.reshape(-1, 3) @ np.array(M3, dtype='f').T
        ln /= np.maximum(1e-9, np.linalg.norm(ln, axis=1, keepdims=True))
        ln = ln.reshape(-1, 3, 3)
        m_idx = np.empty(len(me.polygons), dtype='i')
        me.polygons.foreach_get('material_index', m_idx)
        slot_mids = [MAT_ID_BY_NAME.get(m.name, 1) if m else 1 for m in me.materials]
        tri_mid = np.array([slot_mids[min(k, len(slot_mids) - 1)] for k in m_idx], dtype=np.uint8)

        idx_out = len(meta)
        all_p.append(verts)
        all_f.append(faces + v_off)
        all_n.append(ln)
        all_i.append(np.full(len(faces), idx_out, dtype=np.int32))
        all_s.append(np.full(len(faces), info['slot'], dtype=np.uint8))
        all_m.append(tri_mid)
        v_off += len(verts)
        rec = dict(info)
        rec['tris'] = int(len(faces))
        meta.append(rec)
        eo.to_mesh_clear()

    P = np.vstack(all_p); F = np.vstack(all_f); N = np.vstack(all_n)
    I = np.concatenate(all_i); S = np.concatenate(all_s); M_arr = np.concatenate(all_m)
    np.savez(npz_path, p=P, f=F, n=N, i=I, s=S, m=M_arr)
    json_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
    counts = [int((S == k).sum()) for k in range(4)]
    print(f'SAVED {npz_path.name}: total_tris={len(F)} slots={counts} bounds={np.round(P.min(0),2).tolist()}..{np.round(P.max(0),2).tolist()}', flush=True)


col_h, rec_h = build_variant(True)
export_eval(rec_h, work / 'high.npz', work / 'high.json')
bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'PX20_High.blend'), relative_remap=False)
print('SAVED PX20_High.blend', flush=True)

for o in list(col_h.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.data.collections.remove(col_h)

col_l, rec_l = build_variant(False)
export_eval(rec_l, work / 'low.npz', work / 'low.json')
print('PX20_HIGH_LOW_DONE', flush=True)
