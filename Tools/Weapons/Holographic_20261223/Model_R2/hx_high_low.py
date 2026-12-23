"""HX-10 (holographic R3) Model R2 | Step 1: Build High-Poly source (HX10_High.blend) and Game Low-Poly LOD0
with 4 clean material slots:
  Slot 0 (M_HX10_Housing_4K)  : Frustum-flared zero-tunnel inner optical frame (rear 41.2x30.4 -> front 48.0x35.4 mm,
                                3.1 mm single clean rim in ADS!), frustum-matched slim titanium roll-cage hood (flush
                                7.18 deg port HX-10 & tri-stripe), lower CNC optical bench, lowered transverse CR123A
                                battery drum (Z_top=32.6 mm, 3.95 mm below glass!), port ceramic ID plate (HX-10 / 65 MOA
                                / 1X HOLO NV IPX8 / QR), flush upper rail deck (Z >= 0, X_pres in [-18, +42] mm), and
                                modular Picatinny lower jaws/recoil lugs (rail_only=1, dropped cleanly for LowPlate
                                adapters on AKM, M16A2, ASH12, M1911, G18, PitViper2011, DanWesson715!).
  Slot 1 (M_HX10_Controls_4K) : Rear shooter-facing guarded EPDM keypad (+ / - / NV + emissive green NV status LED),
                                starboard flush 0.5 MOA brass click adjusters (UP / R + 12 radial ticks), starboard
                                36-tooth knurled CR123A cap + coin-slotted crown + tether stud, port QD throw lever +
                                crimson safety catch + QD-1913 stencil + real 3D Torx T20 cross-bolts & hood Torx screws.
  Slot 2 (M_HX10_Lens_AR)     : Single ultra-clear low-tint Fresnel AR viewing glass pane at rear aperture (X=+17.5 mm).
  Slot 3 (M_HX10_Reticle)     : Eye-facing unit-square analytical SDF holographic reticle plane at EXACT ballistic
                                optical axis X=+6.53782 mm, Z=+51.75324 mm (UE SightRear = (-0.65378, 0, 5.17532) cm!).

Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/Holographic_20261223/Model_R2/hx_high_low.py -- <dst-dir> <work-dir>
"""
import bpy, bmesh, math, sys, json
import numpy as np
from math import sin, cos, pi, tau, radians
from pathlib import Path
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "Tools/Weapons/PrismScope2X_20261223"))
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

MATS = {
    1:  make_mat('01_Graphite_7075',    (0.030, 0.034, 0.039), 1.0, 0.40),
    2:  make_mat('02_Midnight_Blasted', (0.016, 0.019, 0.023), 1.0, 0.37),
    3:  make_mat('03_Titanium_Armor',   (0.066, 0.072, 0.080), 1.0, 0.31),
    4:  make_mat('04_Machined_Ti',      (0.132, 0.142, 0.152), 1.0, 0.27),
    5:  make_mat('05_Bright_Steel',     (0.285, 0.300, 0.316), 1.0, 0.21),
    6:  make_mat('06_Hard_Brass',       (0.325, 0.248, 0.116), 1.0, 0.25),
    7:  make_mat('07_EPDM_Keypad',      (0.012, 0.014, 0.017), 0.0, 0.66),
    8:  make_mat('08_Nitrile_Seal',     (0.005, 0.006, 0.007), 0.0, 0.54),
    9:  make_mat('09_Baffle_Black',     (0.002, 0.0025, 0.003), 0.0, 0.88),
    10: make_mat('10_Crimson_Anodized', (0.470, 0.032, 0.032), 1.0, 0.27),
    11: make_mat('11_Crimson_Enamel',   (0.680, 0.055, 0.050), 0.0, 0.30),
    12: make_mat('12_Laser_White',      (0.600, 0.625, 0.645), 0.0, 0.46),
    13: make_mat('13_Muted_Etch',       (0.255, 0.280, 0.305), 0.0, 0.52),
    14: make_mat('14_Ceramic_ID',       (0.014, 0.017, 0.021), 0.0, 0.50),
    15: make_mat('15_NV_Status_LED',    (0.180, 0.960, 0.420), 0.0, 0.14, emit=((0.16, 1.0, 0.40), 5.0)),
    16: make_mat('16_Laser_Warn_Red',   (0.950, 0.080, 0.060), 0.0, 0.14, emit=((1.0, 0.09, 0.06), 4.2)),
    17: make_mat('17_Holo_Reticle',     (1.000, 0.015, 0.008), 0.0, 0.04, emit=((1.0, 0.01, 0.005), 8.0)),
    18: make_mat('18_AR_Lens_Glass',    (0.160, 0.880, 0.780), 0.0, 0.025),
    19: make_mat('19_Dark_Nitride',     (0.010, 0.012, 0.015), 1.0, 0.34),
    20: make_mat('20_Adapter_Shoe',     (0.024, 0.027, 0.032), 1.0, 0.40),
}
MAT_ID_BY_NAME = {m.name: mid for mid, m in MATS.items()}

X, Y, Z = 0, 1, 2
OPT_X =  6.53782  # Exact legacy SightRear / AimCenter (-6.53782 mm UE -> +6.53782 mm presentation!)
OPT_Z = 51.75324  # Exact legacy optical centerline Z = 51.75324 mm!
WIN_W_REAR,  WIN_H_REAR  = 41.2, 30.4
WIN_W_FRONT, WIN_H_FRONT = 48.0, 35.4
X_WIN_F, X_WIN_R = -2.0, 18.0
RET_HALF = 11.5   # 23.0 x 23.0 mm square reticle projection plane (R_ring = 8.8 mm sits at r_uv = 0.3826!)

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

def rrect(cx, cy, w, h, r, seg=6):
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
        p0 = pts[(i - 1) % n]
        p  = pts[i]
        p1 = pts[(i + 1) % n]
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
    sgn = 1.0 if area2 >= 0 else -1.0  # CCW -> inward normal is (-dy, +dx)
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
    col = bpy.data.collections.new('HX10_High' if is_high else 'HX10_Low')
    scene.collection.children.link(col)
    records = []

    seg_rrect = 8 if is_high else 6
    seg_cyl   = 60 if is_high else 44
    seg_sm    = 44 if is_high else 28
    seg_torx  = 36 if is_high else 24
    bev_seg   = 3 if is_high else 2
    bev_sc    = 1.0 if is_high else 0.82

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

    def loft_hollow(name, st_out, st_in, mat_id, b=0.06, force_bevel=False):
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
            ob.rotation_euler = (radians(90.0), 0.0, rot_z)
            ob.location = (cx, d_surf - 0.08, cy_or_z)
        elif plane == 'starboard':
            ob.rotation_euler = (radians(90.0), 0.0, radians(180.0) + rot_z)
            ob.location = (cx, d_surf + 0.08, cy_or_z)
        elif plane == 'rear':
            ob.rotation_euler = (radians(90.0), 0.0, radians(90.0))
            ob.location = (d_surf + 0.08, cx, cy_or_z)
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
    # SLOT 0 — HOUSING 4K PBR (Zero-Tunnel Frustum Frame, Slim Titanium Roll-Cage, Lower Bench, CR123A Drum, Base)
    # ==========================================================================
    # 1) Frustum-Flared Zero-Tunnel Inner Optical Frame (Rear 41.2x30.4 -> Front 48.0x35.4 mm over 20 mm!)
    in_out_f = rrect(0.0, OPT_Z, WIN_W_FRONT + 2.7, WIN_H_FRONT + 2.7, 3.6, seg=seg_rrect)
    in_in_f  = rrect(0.0, OPT_Z, WIN_W_FRONT,       WIN_H_FRONT,       2.6, seg=seg_rrect)
    in_out_r = rrect(0.0, OPT_Z, WIN_W_REAR  + 2.7, WIN_H_REAR  + 2.7, 3.2, seg=seg_rrect)
    in_in_r  = rrect(0.0, OPT_Z, WIN_W_REAR,        WIN_H_REAR,        2.4, seg=seg_rrect)
    register(loft_hollow('Frustum optical frame',
                         [(X_WIN_F, in_out_f), (X_WIN_R, in_out_r)],
                         [(X_WIN_F, in_in_f),  (X_WIN_R, in_in_r)],
                         1, b=0.06), 'Frustum optical frame', 0)

    # Flush Nitrile Rear Glass Seal (0.0 mm inward protrusion!)
    register(loft_hollow('Rear flush glass gasket',
                         [(X_WIN_R - 1.2, rrect(0.0, OPT_Z, WIN_W_REAR + 0.4, WIN_H_REAR + 0.4, 2.5, seg_rrect)),
                          (X_WIN_R + 0.2, rrect(0.0, OPT_Z, WIN_W_REAR + 0.4, WIN_H_REAR + 0.4, 2.5, seg_rrect))],
                         [(X_WIN_R - 1.2, in_in_r),
                          (X_WIN_R + 0.2, in_in_r)],
                         8, b=-1), 'Rear flush glass gasket', 0)

    # 2) Frustum-Matched Ultra-Slim Titanium Roll-Cage Hood (Explicit Pure-Quad U-Arch, 100% Guaranteed Open Window!)
    def u_arch_loops(y_out, z_top, y_in, z_in, z_bot, r_out=5.6, r_in=3.9, seg=None):
        """Return matched (outer_arc, inner_arc) open polylines from port foot over curved top arch to stbd foot."""
        s = seg or seg_rrect
        out_p = [(-y_out, z_bot)]
        for k in range(s + 1):
            a = pi - (pi * 0.5) * k / s
            out_p.append((-y_out + r_out + r_out * cos(a), z_top - r_out + r_out * sin(a)))
        for k in range(s + 1):
            a = pi * 0.5 - (pi * 0.5) * k / s
            out_p.append((y_out - r_out + r_out * cos(a), z_top - r_out + r_out * sin(a)))
        out_p.append((y_out, z_bot))

        in_p = [(-y_in, z_bot)]
        for k in range(s + 1):
            a = pi - (pi * 0.5) * k / s
            in_p.append((-y_in + r_in + r_in * cos(a), z_in - r_in + r_in * sin(a)))
        for k in range(s + 1):
            a = pi * 0.5 - (pi * 0.5) * k / s
            in_p.append((y_in - r_in + r_in * cos(a), z_in - r_in + r_in * sin(a)))
        in_p.append((y_in, z_bot))
        return out_p, in_p

    def lerp_loop(a, b, t):
        return [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for p, q in zip(a, b)]

    def sweep_u_arch(name, stations_x_out_in, mat_id):
        """Watertight pure-quad manifold U-arch sweep (front/rear rims are explicit outer<->inner quads, NEVER concave N-gons!)."""
        m = len(stations_x_out_in)
        n = len(stations_x_out_in[0][1])
        verts, faces = [], []
        for x, op, ip in stations_x_out_in:
            verts.extend((x, y, z) for y, z in op)
            verts.extend((x, y, z) for y, z in ip)
        def oi(j, k): return j * (2 * n) + k
        def ii(j, k): return j * (2 * n) + n + k
        for j in range(m - 1):
            for k in range(n - 1):
                faces.append((oi(j, k), oi(j, k + 1), oi(j + 1, k + 1), oi(j + 1, k)))
                faces.append((ii(j, k + 1), ii(j, k), ii(j + 1, k), ii(j + 1, k + 1)))
            # Port & starboard bottom foot strips
            faces.append((ii(j, 0), oi(j, 0), oi(j + 1, 0), ii(j + 1, 0)))
            faces.append((oi(j, n - 1), ii(j, n - 1), ii(j + 1, n - 1), oi(j + 1, n - 1)))
        # Explicit quad front (j=0) and rear (j=m-1) arch rims — 100% open window!
        for k in range(n - 1):
            faces.append((oi(0, k + 1), oi(0, k), ii(0, k), ii(0, k + 1)))
            faces.append((oi(m - 1, k), oi(m - 1, k + 1), ii(m - 1, k + 1), ii(m - 1, k)))
        o = mk_mesh(name, verts, faces, mat_id)
        for poly in o.data.polygons:
            poly.use_smooth = True
        return o

    fo, fi = u_arch_loops(27.10, 72.10, 25.55, 70.65, 31.8, 5.8, 4.1)
    ro, ri = u_arch_loops(23.70, 70.10, 22.15, 68.65, 31.8, 5.2, 3.6)
    flo, fli = u_arch_loops(26.55, 71.55, 25.95, 71.05, 32.0, 5.6, 4.2)
    rlo, rli = u_arch_loops(23.15, 69.55, 22.55, 69.05, 32.0, 5.0, 3.7)
    hood = sweep_u_arch('Armored titanium roll-cage hood', [
        (-5.5, flo, fli),
        (-4.5, lerp_loop(fo, ro, 1.0 / 27.0), lerp_loop(fi, ri, 1.0 / 27.0)),
        (20.5, lerp_loop(fo, ro, 26.0 / 27.0), lerp_loop(fi, ri, 26.0 / 27.0)),
        (21.5, rlo, rli),
    ], 3)
    subtract(hood, extr('__f_rake', Y, [(-9.0, 30.0), (-9.0, 54.0), (-2.0, 30.0)], -32.0, 32.0, 3, -1))
    subtract(hood, extr('__r_rake', Y, [(25.0, 30.0), (25.0, 52.0), (18.5, 30.0)], -32.0, 32.0, 3, -1))
    subtract(hood, extr('__side_cut', Y, rrect(8.0, 51.5, 13.5, 13.0, 3.6, seg=5), -32.0, 32.0, 3, -1))
    subtract(hood, extr('__top_cut',  Z, rrect(8.0,  0.0, 13.5, 25.0, 4.2, seg=5), 67.5, 74.0, 3, -1))
    finish(hood, 0.36, force_bevel=True)
    register(hood, 'Armored titanium roll-cage hood', 0)

    # Flush +7.18 deg Port Hood HX-10 & Tri-Stripe + Starboard 'HX-10' High-Poly Decals
    def hood_port_y(x):
        return -27.10 + (x + 5.5) * (3.40 / 27.0)
    slope_ang = math.atan2(3.40, 27.0)
    if is_high:
        for k in range(3):
            kx = -2.0 + k * 1.60
            ky = hood_port_y(kx + 0.6)
            st_ob = extr(f'Decal hood stripe {k}', Y,
                         [(-0.30, 60.6), (0.30, 60.6), (1.05, 64.2), (0.45, 64.2)],
                         -0.14, 0.08, 11 if k == 0 else 5, 0.015)
            st_ob.location = (kx + 0.30, ky, 0.0)
            st_ob.rotation_euler = (0.0, 0.0, slope_ang)
            register(st_ob, f'Decal hood stripe {k}', 0, decal=1)
    add_stencil_decal('Decal Hood HX10', 'HX-10', 10.8, 62.4, hood_port_y(10.8) + 0.03, 2.05, 12, 0, 'port', total_width=11.0, rot_z=slope_ang)
    add_stencil_decal('Decal Stbd Hood', 'HX-10', 10.8, 62.4, -hood_port_y(10.8) - 0.03, 2.05, 13, 0, 'starboard', total_width=11.0, rot_z=-slope_ang)

    # 3) Sculpted Curved-Arc CNC Optical Chassis (ZERO boxy front slab, continuous arc wrap hugging CR123A!)
    bat_x, bat_z = -31.5, 22.8
    # Build smooth semicircular curved bullnose concentric with CR123A cylinder (R = 10.6 mm -> X_front = -42.1 mm!)
    # seamlessly blending into smooth rounded rear/top/bottom chassis profile!
    r_nose = 10.6
    nose_arc = [
        (bat_x + r_nose * cos(radians(ang)), bat_z + r_nose * sin(radians(ang)))
        for ang in np.linspace(98.0, 262.0, 13 if is_high else 9)
    ]
    rear_poly_raw = [
        (-22.0, 12.4), (38.0, 12.4), (45.8, 17.4),
        (47.6, 27.6), (45.0, 32.8), (30.0, 33.6), (-14.0, 33.6),
    ]
    # Round all rear/top/bottom bends smoothly while preserving exact circular front nose arc!
    rear_rounded = round_poly([nose_arc[-1]] + rear_poly_raw + [nose_arc[0]],
                              [0.0, 4.5, 4.5, 4.2, 4.2, 3.8, 4.0, 4.5, 0.0],
                              seg=5 if is_high else 4)[1:-1]
    chassis_side = nose_arc + rear_rounded
    # Continuous quarter-circle curved-arc edge wrap (R = 2.2 mm) around ENTIRE Y=-21.8..+21.8 perimeter!
    ch_sts = curved_wrap_stations(chassis_side, -21.8, 21.8, 2.2, arc_segs=4 if is_high else 3)
    chassis = sweep('Lower CNC optical chassis', Y, ch_sts, 1, -1, smooth_cyl=True)
    subtract(chassis, extr('__id_rec', Y, rrect(6.5, 22.8, 34.4, 11.2, 2.2, seg=5), -22.5, -21.2, 1, -1))
    finish(chassis, 0.14, force_bevel=True)
    register(chassis, 'Lower CNC optical chassis', 0)

    # Front Lowered Transverse CR123A Battery Drum (Z_top = 32.6 mm -> 3.95 mm BELOW viewing glass!)
    register(disc('CR123A transverse housing', Y, bat_x, bat_z, 9.4, -23.5, 21.5, 2, 0.16, seg_cyl),
             'CR123A transverse housing', 0, cyl=(Y, bat_x, bat_z))
    for bi in (-3, -1, 1, 3):
        register(ring(f'Battery rib {bi}', Y, bat_x, bat_z, 9.80, 9.0, bi * 5.2 - 1.0, bi * 5.2 + 1.0, 3, 0.05, seg_cyl),
                 f'Battery rib {bi}', 0, cyl=(Y, bat_x, bat_z))
    register(disc('CR123A port endcap', Y, bat_x, bat_z, 8.6, -24.8, -23.2, 1, 0.16, seg_cyl),
             'CR123A port endcap', 0, cyl=(Y, bat_x, bat_z))
    register(ring('CR123A port crimson ring', Y, bat_x, bat_z, 7.9, 7.2, -25.1, -24.5, 10, 0.04, seg_cyl),
             'CR123A port crimson ring', 0, cyl=(Y, bat_x, bat_z))
    add_stencil_decal('Decal CR123', 'CR123', bat_x, bat_z, -24.80, 1.75, 12, 0, 'port', total_width=8.8)

    # Port Recessed Ceramic ID Nameplate (smooth rounded corners matching chassis arc!)
    register(extr('Port ceramic ID plate', Y, rrect(6.5, 22.8, 34.0, 10.8, 2.0, seg=5), -22.05, -21.25, 14, 0.06, smooth_cyl=True),
             'Port ceramic ID plate', 0)
    add_stencil_decal('Decal ID Title', 'HX-10 / 65 MOA',       2.0, 25.0, -22.05, 2.00, 12, 0, 'port', total_width=21.5)
    add_stencil_decal('Decal ID Sub',   '1X HOLO • NV • IPX8',  2.0, 20.4, -22.05, 1.38, 13, 0, 'port', total_width=21.5)
    if is_high:
        qr = ['11101', '10110', '11001', '10011', '11111']
        for r_i, row in enumerate(qr):
            for c_i, ch in enumerate(row):
                if ch == '1':
                    register(slab(f'Decal QR {r_i}_{c_i}', Y, 15.8 + c_i * 1.10, 25.0 - r_i * 1.10,
                                  0.98, 0.98, 0.0, -22.14, -22.00, 13, -1), f'Decal QR {r_i}_{c_i}', 0, decal=1)

    # 4) Rear-Centered High-Rise Integrated QD MIL-STD-1913 Base (Smooth Curved-Arc Deck & Clamp Bars!)
    deck_prof = round_poly([(-16.0, 0.0), (16.0, 0.0), (17.6, 2.8), (17.6, 10.5), (16.0, 13.5), (-16.0, 13.5), (-17.6, 10.5), (-17.6, 2.8)],
                           [0.6, 0.6, 2.4, 2.4, 2.0, 2.0, 2.4, 2.4], seg=4)
    register(sweep('Upper rail clamp deck', X, curved_wrap_stations(deck_prof, -18.0, 42.0, 1.4, arc_segs=3), 2, 0.10, smooth_cyl=True, force_bevel=True),
             'Upper rail clamp deck', 0)

    bar_up = round_poly([(-17.0, 0.05), (40.5, 0.05), (41.2, 1.5), (41.2, 8.8), (39.4, 10.8), (-15.5, 10.8), (-17.0, 8.8), (-17.0, 1.5)],
                        [0.8, 0.8, 1.8, 2.0, 2.2, 2.2, 2.0, 1.8], seg=4)
    register(sweep('Port rail clamp bar', Y, curved_wrap_stations(bar_up, -20.4, -17.2, 0.75, arc_segs=2), 2, 0.08, smooth_cyl=True, force_bevel=True),
             'Port rail clamp bar', 0)
    register(sweep('Starboard rail clamp bar', Y, curved_wrap_stations(bar_up, 17.2, 19.6, 0.70, arc_segs=2), 2, 0.08, smooth_cyl=True, force_bevel=True),
             'Starboard rail clamp bar', 0)

    # MODULAR PICATINNY LOWER JAWS & DUAL RECOIL LUGS (Z = -3.8 .. 0.0 mm — rail_only=1!)
    # Cleanly dropped on LowPlate adapters (AKM, M16A2, ASH12, M1911, G18, PitViper2011, DanWesson715)!
    for sign, tag in ((-1, 'port'), (1, 'stbd')):
        claw = [
            (sign * 11.20,  0.00), (sign * 12.20, -0.95), (sign * 11.05, -2.55),
            (sign * 11.45, -3.80), (sign * 14.80, -3.80), (sign * 17.20, -1.50), (sign * 17.20, 0.05),
        ]
        if sign < 0:
            claw = list(reversed(claw))
        register(extr(f'Picatinny lower jaw {tag}', X, claw, -17.5, 41.5, 2, 0.12, force_bevel=True),
                 f'Picatinny lower jaw {tag}', 0, rail_only=1)
    for lx in (-6.0, 26.0):
        register(slab(f'Picatinny recoil lug {lx}', Z, lx, 0.0, 5.0, 21.6, 0.3, -2.1, 0.2, 4, 0.06),
                 f'Picatinny recoil lug {lx}', 0, rail_only=1)

    # ==========================================================================
    # SLOT 1 — CONTROLS 4K PBR + EMISSIVE (Rear Keypad + NV LED, Brass Dials, CR123A Cap, QD Lever, Torx)
    # ==========================================================================
    # 1) Rear Shooter-Facing Guarded Tactile EPDM Keypad (Smooth Curved-Arc Shroud & Buttons!)
    register(extr('Rear keypad bezel', X, rrect(0.0, 24.6, 32.0, 11.8, 3.2, seg=5), 44.5, 47.4, 2, 0.35, smooth_cyl=True, force_bevel=True),
             'Rear keypad bezel', 1)
    for gy in (-15.0, 15.0):
        register(extr(f'Keypad guard {gy}', X, rrect(gy, 24.6, 2.6, 11.6, 1.0, seg=4), 46.2, 48.6, 3, 0.25, smooth_cyl=True, force_bevel=True),
                 f'Keypad guard {gy}', 1)
    register(extr('Btn_Bright_Up',   X, rrect(-7.8, 26.8, 9.2, 4.4, 1.6, seg=4), 47.0, 48.4, 7, 0.18, smooth_cyl=True, force_bevel=True), 'Btn_Bright_Up',   1)
    register(extr('Btn_Bright_Down', X, rrect( 7.8, 26.8, 9.2, 4.4, 1.6, seg=4), 47.0, 48.4, 7, 0.18, smooth_cyl=True, force_bevel=True), 'Btn_Bright_Down', 1)
    register(extr('Btn_NV_Mode',     X, rrect( 0.0, 21.2, 13.5, 3.8, 1.5, seg=4), 47.0, 48.4, 7, 0.18, smooth_cyl=True, force_bevel=True), 'Btn_NV_Mode',     1)
    register(disc('NV_Status_LED',   X,  0.0, 26.8, 0.85, 47.2, 47.95, 15, -1, 20), 'NV_Status_LED', 1)
    if is_high:
        register(slab('Decal Plus H', X, -7.8, 26.8, 3.2, 0.72, 0.08, 48.32, 48.62, 12, 0.02), 'Decal Plus H', 1, decal=1)
        register(slab('Decal Plus V', X, -7.8, 26.8, 0.72, 3.2, 0.08, 48.32, 48.62, 12, 0.02), 'Decal Plus V', 1, decal=1)
        register(slab('Decal Minus',  X,  7.8, 26.8, 3.2, 0.72, 0.08, 48.32, 48.62, 12, 0.02), 'Decal Minus',  1, decal=1)
    add_stencil_decal('Decal NV Btn', 'NV', 0.0, 21.2, 48.40, 1.85, 12, 1, 'rear')

    # 2) Starboard (+Y) Flush 0.5 MOA Brass Windage & Elevation Click Adjusters
    for ax, lbl in [(8.0, 'UP'), (24.5, 'R')]:
        register(ring(f'Adj collar {lbl}', Y, ax, 23.0, 4.7, 3.4, 21.4, 23.3, 2, 0.07, seg_cyl),
                 f'Adj collar {lbl}', 1, cyl=(Y, ax, 23.0))
        dl = disc(f'Adj dial {lbl}', Y, ax, 23.0, 3.3, 21.8, 23.0, 6, -1, seg_sm)
        subtract(dl, slab(f'__aslot_{lbl}', Y, ax, 23.0, 4.8, 0.82, 0.14, 22.4, 23.5, 6, -1))
        finish(dl, 0.04, force_bevel=True)
        register(dl, f'Adj dial {lbl}', 1)
        if is_high:
            for ti in range(12):
                ang = ti * tau / 12
                register(disc(f'Decal Tick_{lbl}_{ti}', Y, ax + 4.1 * cos(ang), 23.0 + 4.1 * sin(ang),
                              0.18, 23.28, 23.42, 12, -1, 10), f'Decal Tick_{lbl}_{ti}', 1, decal=1)
        add_stencil_decal(f'Decal Adj {lbl}', lbl, ax, 16.6, 21.82, 1.75, 12, 0, 'starboard')
    add_stencil_decal('Decal Stbd MOA', '0.5 MOA', 36.2, 23.0, 21.82, 1.35, 13, 0, 'starboard', total_width=8.2)

    # 3) Starboard CR123A Knurled Battery Cap, IPX8 O-Ring, Coin Crown & Tether Stud
    register(ring('CR123A IPX8 O-ring', Y, bat_x, bat_z, 8.8, 8.1, 21.4, 22.1, 8, 0.03, seg_cyl),
             'CR123A IPX8 O-ring', 1, cyl=(Y, bat_x, bat_z))
    register(extr('CR123A knurled cap', Y, knurl_pts(bat_x, bat_z, 9.0, 8.3, 36), 22.0, 25.6, 3, 0.05),
             'CR123A knurled cap', 1, cyl=(Y, bat_x, bat_z))
    cap_t = disc('CR123A coin cap face', Y, bat_x, bat_z, 7.8, 25.4, 26.6, 4, -1, seg_cyl)
    subtract(cap_t, slab('__cslot', Y, bat_x, bat_z, 10.2, 1.6, 0.3, 25.8, 27.2, 4, -1))
    finish(cap_t, 0.06, force_bevel=True)
    register(cap_t, 'CR123A coin cap face', 1)
    add_stencil_decal('Decal Cap Plus', '+', bat_x, bat_z + 3.6, 26.60, 1.85, 11, 1, 'starboard')
    register(disc('Cap tether stud', Y, bat_x + 9.8, bat_z - 4.6, 1.9, 21.2, 24.4, 4, 0.06, 24),
             'Cap tether stud', 1, cyl=(Y, bat_x + 9.8, bat_z - 4.6))

    # 4) Hood Anchor Torx Screws (Z = 32.0 mm, tucked cleanly below viewing glass!)
    for sgn, tag in ((-1, 'port'), (1, 'stbd')):
        for bx, by_off in [(0.5, 25.5), (15.5, 24.1)]:
            torx_screw(f'Hood Torx {tag} {bx}', Y, bx, 32.0, sgn * by_off, sgn, 1.45, 5, slot=1)

    # 5) Port QD Locking Throw Lever (Smooth Curved-Arc Lever Arm!) & Twin Real 3D Torx T20 Cross-Bolts
    qd_arm_prof = round_poly([
        (-13.5, 1.2), (24.0, 1.2), (26.5, 3.2), (26.5, 7.4),
        ( 23.8, 8.8), (-11.5, 8.8), (-13.5, 6.6),
    ], 2.2, seg=4)
    register(sweep('QD throw lever arm', Y, curved_wrap_stations(qd_arm_prof, -24.2, -20.4, 0.85, arc_segs=3), 3, 0.08, smooth_cyl=True, force_bevel=True), 'QD throw lever arm', 1)
    register(extr('QD crimson safety button', Y, rrect(19.0, 5.0, 8.2, 3.8, 1.4, seg=4), -25.1, -23.8, 10, 0.14, smooth_cyl=True),
             'QD crimson safety button', 1)
    register(disc('QD pivot pin', Y, -7.5, 5.0, 3.6, -24.6, -20.0, 4, 0.06, seg_sm),
             'QD pivot pin', 1, cyl=(Y, -7.5, 5.0))
    torx_screw('QD pivot Torx', Y, -7.5, 5.0, -24.55, -1, 1.95, 5, slot=1)
    register(disc('Rear base washer', Y, 33.5, 4.8, 3.1, -20.8, -19.8, 4, 0.05, seg_sm),
             'Rear base washer', 1, cyl=(Y, 33.5, 4.8))
    torx_screw('Rear base bolt', Y, 33.5, 4.8, -20.75, -1, 2.05, 5, slot=1)
    for bx in (-7.5, 33.5):
        register(disc(f'Starboard nut {bx}', Y, bx, 4.8, 3.1, 19.4, 20.8, 4, 0.06, seg_sm),
                 f'Starboard nut {bx}', 1, cyl=(Y, bx, 4.8))
    add_stencil_decal('Decal QD1913', 'QD-1913', 5.5, 5.0, -24.20, 1.85, 12, 1, 'port', total_width=14.8)

    # ==========================================================================
    # SLOT 2 — M_HX10_Lens_AR (Single Ultra-Clear Low-Tint Fresnel AR Viewing Glass Pane!)
    # ==========================================================================
    register(slab('Viewing AR glass pane', X, 0.0, OPT_Z, WIN_W_REAR + 0.1, WIN_H_REAR + 0.1, 2.4, X_WIN_R - 0.7, X_WIN_R - 0.2, 18, -1),
             'Viewing AR glass pane', 2)

    # ==========================================================================
    # SLOT 3 — M_HX10_Reticle (Eye-Facing Unit-Square Analytical SDF Holographic Reticle Plane!)
    # Exact ballistic centroid: Presentation (OPT_X=+6.53782, 0, OPT_Z=51.75324) -> UE (-0.65378, 0, +5.17532) cm!
    # Winding normal = +X_pres -> after 180 deg Z rotation = -X_ue (directly eye-facing for TwoSided=False Unlit Additive!)
    # ==========================================================================
    h = RET_HALF
    rt_v = [
        (OPT_X, -h, OPT_Z - h),
        (OPT_X,  h, OPT_Z - h),
        (OPT_X,  h, OPT_Z + h),
        (OPT_X, -h, OPT_Z + h),
    ]
    rt_f = [(0, 1, 2), (0, 2, 3)]
    me_rt = bpy.data.meshes.new('HX10_Reticle_Plane')
    me_rt.from_pydata(rt_v, [], rt_f)
    me_rt.update()
    ob_rt = bpy.data.objects.new('HX10_Reticle_Plane', me_rt)
    col.objects.link(ob_rt)
    me_rt.materials.append(MATS[17])
    register(ob_rt, 'HX10_Reticle_Plane', 3)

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
bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'HX10_High.blend'), relative_remap=False)
print('SAVED HX10_High.blend', flush=True)

for o in list(col_h.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.data.collections.remove(col_h)

col_l, rec_l = build_variant(False)
export_eval(rec_l, work / 'low.npz', work / 'low.json')
print('HX10_HIGH_LOW_DONE', flush=True)
