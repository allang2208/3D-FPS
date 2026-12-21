"""RD-01 Model R2 | Step 1: Build High-Poly source (RD01_High.blend) and Game Low-Poly
geometry with 4 clean material slots:
  Slot 0 (Housing 4K PBR) : Outer hood, armor brow, billet chassis, front bumper, +/- keypad, RD-01 ID plate,
                            CR2032 knurled battery cap, flush clamp bar + twin Torx T20 cross-bolts,
                            and modular Picatinny lower jaws/recoil lug (dropped cleanly for LowPlate pistol/shoe mounts!)
  Slot 1 (Optics 4K PBR)  : Angled collimator emitter barrel + ruby LED, anti-glare baffles, micro-PV solar cell
                            array + silver busbars, rear tritium witness pips, brass windage & elevation click turrets
  Slot 2 (Lens AR Glass)  : Curved multi-coated emerald-cyan dichroic panoramic reflex lens & emitter sapphire lens
  Slot 3 (Reticle 2 MOA)  : Exact 2 MOA glowing ruby red dot centered at (-21.25, 0.0, +32.50) mm

Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/PanoramicRedDot_20261220/Model_R2/rd_high_low.py -- <dst-dir> <work-dir>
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

# Material IDs 1..20 (exact match to rd_bake.py PALETTE!)
MATS = {
    1:  make_mat('01_Graphite_7075',    (0.030, 0.034, 0.039), 1.0, 0.41),
    2:  make_mat('02_Midnight_Blasted', (0.016, 0.019, 0.023), 1.0, 0.37),
    3:  make_mat('03_Titanium_Armor',   (0.062, 0.068, 0.075), 1.0, 0.33),
    4:  make_mat('04_Machined_Ti',      (0.128, 0.138, 0.148), 1.0, 0.28),
    5:  make_mat('05_Bright_Steel',     (0.280, 0.296, 0.312), 1.0, 0.22),
    6:  make_mat('06_Hard_Brass',       (0.340, 0.258, 0.118), 1.0, 0.25),
    7:  make_mat('07_EPDM_Keypad',      (0.012, 0.014, 0.017), 0.0, 0.66),
    8:  make_mat('08_Nitrile_Gasket',   (0.005, 0.006, 0.007), 0.0, 0.54),
    9:  make_mat('09_Baffle_Black',     (0.002, 0.0025, 0.003), 0.0, 0.85),
    10: make_mat('10_Crimson_Anodized', (0.460, 0.032, 0.032), 1.0, 0.28),
    11: make_mat('11_Crimson_Enamel',   (0.660, 0.055, 0.050), 0.0, 0.32),
    12: make_mat('12_Laser_White',      (0.580, 0.605, 0.625), 0.0, 0.48),
    13: make_mat('13_Muted_Etch',       (0.245, 0.270, 0.292), 0.0, 0.52),
    14: make_mat('14_Ceramic_ID',       (0.014, 0.017, 0.021), 0.0, 0.50),
    15: make_mat('15_MicroPV_Silicon',  (0.012, 0.028, 0.072), 0.15, 0.11),
    16: make_mat('16_Emitter_RubyLED',  (0.950, 0.080, 0.060), 0.0, 0.14, emit=((1.0, 0.09, 0.06), 4.8)),
    17: make_mat('17_Tritium_Witness',  (0.880, 0.940, 0.910), 0.0, 0.18, emit=((0.85, 0.96, 0.90), 2.2)),
    18: make_mat('18_Dichroic_Lens',    (0.180, 0.860, 0.720), 0.0, 0.025),
    19: make_mat('19_Ruby_Reticle',     (1.000, 0.050, 0.035), 0.0, 0.05, emit=((1.0, 0.045, 0.025), 14.0)),
    20: make_mat('20_Adapter_Shoe',     (0.024, 0.027, 0.032), 1.0, 0.40),
}
MAT_ID_BY_NAME = {m.name: mid for mid, m in MATS.items()}

X, Y, Z = 0, 1, 2
def xyz(axis, d, u, v):
    return ((d, u, v), (u, d, v), (u, v, d))[axis]

def chamfer_rect(cx, cy, w, h, c):
    hw, hh = w * 0.5, h * 0.5
    c = min(c, hw * 0.8, hh * 0.8)
    return [
        (cx - hw + c, cy - hh), (cx + hw - c, cy - hh),
        (cx + hw, cy - hh + c), (cx + hw, cy + hh - c),
        (cx + hw - c, cy + hh), (cx - hw + c, cy + hh),
        (cx - hw, cy + hh - c), (cx - hw, cy - hh + c),
    ]

def circle_pts(cx, cy, r, n=48):
    return [(cx + r * cos(i * tau / n), cy + r * sin(i * tau / n)) for i in range(n)]

def arch_loop(w_half, z_bot, z_top, dome=0.80, r_top=7.3, r_bot=4.4, seg=10, n_top=14):
    pts = []
    w_top = w_half - 1.2
    for i in range(seg + 1):
        a = -pi * 0.5 + (pi * 0.5) * (i / seg)
        pts.append(((w_half - r_bot) + r_bot * cos(a), (z_bot + r_bot) + r_bot * sin(a)))
    for i in range(seg + 1):
        a = 0.0 + (pi * 0.44) * (i / seg)
        y = (w_top - r_top) + r_top * cos(a)
        z = (z_top - r_top) + r_top * sin(a)
        t = 1.0 - min(1.0, (y / w_half) ** 2)
        pts.append((y, z + dome * (t ** 1.3) * max(0.0, sin(a))))
    y_rt = (w_top - r_top) + r_top * cos(pi * 0.44)
    for i in range(1, n_top):
        frac = i / n_top
        y = y_rt * (1.0 - 2.0 * frac)
        t = 1.0 - (y / w_half) ** 2
        z = (z_top - r_top) + r_top * sin(pi * 0.44) + dome * (t ** 1.3) * sin(pi * 0.44) + 0.55 * (t ** 1.1)
        pts.append((y, z))
    for i in range(seg + 1):
        a = pi * 0.56 + (pi * 0.44) * (i / seg)
        y = -(w_top - r_top) + r_top * cos(a)
        z = (z_top - r_top) + r_top * sin(a)
        t = 1.0 - min(1.0, (y / w_half) ** 2)
        pts.append((y, z + dome * (t ** 1.3) * max(0.0, sin(a))))
    for i in range(seg + 1):
        a = pi + (pi * 0.5) * (i / seg)
        pts.append((-(w_half - r_bot) + r_bot * cos(a), (z_bot + r_bot) + r_bot * sin(a)))
    return pts

def build_variant(is_high):
    """Build either High-Poly (is_high=True) or Low-Poly LOD0 (is_high=False) in a dedicated collection."""
    col = bpy.data.collections.new('RD01_High' if is_high else 'RD01_Low')
    scene.collection.children.link(col)
    records = []  # list of (obj, meta_dict)

    seg_arch = 16 if is_high else 12
    ntop_arch = 22 if is_high else 16
    seg_cyl = 72 if is_high else 48
    seg_sm = 48 if is_high else 32
    seg_torx = 36 if is_high else 24
    bev_seg = 4 if is_high else 2
    bev_scale = 1.0 if is_high else 0.85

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
            v.width = b * bev_scale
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

    def loft_hollow(name, st_out, st_in, mat_id, b=0.08, force_bevel=False):
        n = len(st_out[0][1])
        verts, faces = [], []
        m = len(st_out)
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

    def torx_screw(name, axis, cx, cy, face_d, out_dir, r, mat_id, slot=0):
        d0 = face_d - out_dir * 0.42
        d1 = face_d + out_dir * 0.40
        d2 = face_d + out_dir * 0.58
        nn = seg_torx
        o = sweep(name, axis, [
            (d0, circle_pts(cx, cy, r, nn)),
            (d1, circle_pts(cx, cy, r, nn)),
            (d2, circle_pts(cx, cy, r * 0.78, nn)),
        ], mat_id, b=-1, smooth_cyl=True)
        # Real 3D 6-lobe Torx recess on BOTH High & Low LOD0 (just like FL-01's 18 real 3D Torx screws!)
        lobe = []
        n_lb = 36 if is_high else 18
        for i in range(n_lb):
            ang = i * tau / n_lb
            rr = r * (0.43 + 0.13 * cos(6 * ang))
            lobe.append((cx + rr * cos(ang), cy + rr * sin(ang)))
        c_in = face_d + out_dir * 0.10
        c_out = face_d + out_dir * 0.78
        tool = extr('__torx', axis, lobe, min(c_in, c_out), max(c_in, c_out), mat_id, -1)
        subtract(o, tool)
        finish(o, 0.03, 29, force_bevel=False)
        return register(o, name, slot, decal=0, cyl=(-1, axis, cx, cy))

    def add_stencil_decal(name, text, cx, cy_or_z, d_surf, height, mat_id, slot, plane='port', tracking=0.22, total_width=None, rot_z=0.0):
        """Only emitted on High-Poly (decal=1) so Embree bakes razor-sharp 4K lettering onto Low-Poly!"""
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
    # SLOT 0 — HOUSING 4K PBR (Outer Hood, Armor Brow, Chassis, Bumper, Controls, Clamp, Battery Cap)
    # ==========================================================================
    # 1) Optical Inner Frame
    in_bf = arch_loop(24.75, 18.85, 44.35, 0.80, 7.3, 4.4, seg_arch, ntop_arch)
    in_bs = arch_loop(24.20, 19.25, 43.95, 0.75, 7.1, 4.2, seg_arch, ntop_arch)
    in_br = arch_loop(24.75, 18.85, 44.35, 0.80, 7.3, 4.4, seg_arch, ntop_arch)
    in_of = arch_loop(26.55, 16.50, 45.75, 0.85, 8.1, 4.8, seg_arch, ntop_arch)
    in_om = arch_loop(26.85, 16.20, 45.90, 0.85, 8.2, 4.9, seg_arch, ntop_arch)
    in_or = arch_loop(26.45, 16.60, 45.60, 0.80, 8.0, 4.8, seg_arch, ntop_arch)
    register(loft_hollow('Optical inner frame',
                         [(-25.4, in_of), (-22.6, in_om), (-20.4, in_om), (-17.2, in_or)],
                         [(-25.4, in_bf), (-22.6, in_bs), (-20.4, in_bs), (-17.2, in_br)],
                         1, b=0.14, force_bevel=True), 'Optical inner frame', 0)

    # Lens Nitrile Gasket
    gsk_o = arch_loop(24.90, 18.75, 44.45, 0.80, 7.35, 4.45, seg_arch, ntop_arch)
    gsk_i = arch_loop(24.10, 19.35, 43.85, 0.75, 7.05, 4.15, seg_arch, ntop_arch)
    register(loft_hollow('Lens nitrile seal gasket',
                         [(-22.5, gsk_o), (-20.6, gsk_o)],
                         [(-22.5, gsk_i), (-20.6, gsk_i)], 8, b=0.05), 'Lens nitrile seal gasket', 0)

    # Titanium Armor Exoskeleton Hood (with twin top slots & sculpted side pockets)
    exo_o0 = arch_loop(27.05, 15.80, 46.05, 0.82, 8.3, 4.9, seg_arch, ntop_arch)
    exo_o1 = arch_loop(27.65, 15.00, 46.40, 0.86, 8.5, 5.0, seg_arch, ntop_arch)
    exo_o3 = arch_loop(27.00, 15.90, 45.85, 0.80, 8.2, 4.8, seg_arch, ntop_arch)
    exo_i0 = arch_loop(25.45, 18.20, 44.90, 0.80, 7.6, 4.5, seg_arch, ntop_arch)
    exo_i1 = arch_loop(26.15, 17.50, 45.30, 0.82, 7.8, 4.6, seg_arch, ntop_arch)
    exo_i3 = arch_loop(25.60, 18.10, 44.85, 0.80, 7.6, 4.5, seg_arch, ntop_arch)
    exo = loft_hollow('Titanium armor hood',
                      [(-26.8, exo_o0), (-24.8, exo_o1), (-18.6, exo_o1), (-15.8, exo_o3)],
                      [(-26.8, exo_i0), (-24.8, exo_i1), (-18.6, exo_i1), (-15.8, exo_i3)],
                      3, b=-1)
    for sy in (-10.5, 10.5):
        subtract(exo, slab('__bs', Z, -21.5, sy, 4.4, 9.2, 1.1, 43.5, 49.0, 3, -1))
    for sign in (-1, 1):
        subtract(exo, slab('__sp', Y, -21.5, 31.4, 3.8, 10.4, 0.9, sign * 26.75, sign * 28.6, 3, -1))
    finish(exo, 0.16, force_bevel=True)
    register(exo, 'Titanium armor hood', 0)

    # Lower Hood Buttresses, Shoulder Armor, Crimson Accents & 4x Hood Torx Bolts
    for sign, tag in ((-1, 'port'), (1, 'stbd')):
        b_prof = [(-27.6, 13.6), (-15.2, 13.6), (-14.2, 16.0), (-15.4, 22.8), (-26.0, 22.8), (-27.6, 16.6)]
        ay, cy = sign * 17.5, sign * 27.15
        register(extr(f'Hood buttress {tag}', Y, b_prof, min(ay, cy), max(ay, cy), 1, 0.28, force_bevel=True),
                 f'Hood buttress {tag}', 0)
        cap_prof = [(-26.8, 16.0), (-15.6, 16.0), (-16.2, 23.8), (-26.2, 23.8)]
        cy0, cy1 = sign * 25.0, sign * 27.65
        register(extr(f'Hood shoulder armor {tag}', Y, cap_prof, min(cy0, cy1), max(cy0, cy1), 3, 0.22, force_bevel=True),
                 f'Hood shoulder armor {tag}', 0)
        ey0, ey1 = sign * 27.42, sign * 27.82
        register(slab(f'Crimson hood accent {tag}', Y, -21.3, 18.8, 8.6, 1.35, 0.25, min(ey0, ey1), max(ey0, ey1), 10, 0.04),
                 f'Crimson hood accent {tag}', 0)
        for bx in (-24.6, -18.0):
            torx_screw(f'Hood Torx {tag} {bx}', Y, bx, 15.6, sign * 26.82, sign, 1.18, 4, slot=0)

    # Forward Lens Cradle Bridge & Armored CNC Front Nose Bumper
    bridge_prof = [(-28.6, 12.2), (-14.5, 12.2), (-14.5, 18.6), (-25.8, 18.6), (-28.6, 15.4)]
    register(extr('Front lens cradle bridge', Y, bridge_prof, -24.5, 24.5, 1, 0.24, force_bevel=True),
             'Front lens cradle bridge', 0)

    front_plate = slab('Front armor nose bumper', X, 0.0, 9.6, 29.2, 8.8, 1.8, -29.95, -28.05, 3, -1)
    for gz in (7.4, 9.6, 11.8):
        subtract(front_plate, slab('__fg', X, 0.0, gz, 18.4, 0.95, 0.22, -30.5, -29.15, 3, -1))
    finish(front_plate, 0.14, force_bevel=True)
    register(front_plate, 'Front armor nose bumper', 0)
    for fy in (-11.6, 11.6):
        torx_screw(f'Front bumper screw {fy}', X, fy, 9.6, -29.75, -1, 1.15, 4, slot=0)
    register(slab('Front optical datum stripe', X, 0.0, 14.8, 7.6, 0.85, 0.18, -29.25, -28.45, 11, 0.03),
             'Front optical datum stripe', 0)
    for gz in (13.6, 16.0):
        register(slab(f'Front prow rib {gz}', X, 0.0, gz, 24.0, 0.58, 0.12, -29.05, -28.45, 4, 0.03),
                 f'Front prow rib {gz}', 0)

    # Main Billet 7075-T6 Receiver Chassis (Z = 0.0 .. 17.5 mm — clean flat seating sole at Z = 0.0!)
    def chassis_sec(wh, zb, zm, zt, wt, ch=2.0):
        return [(-wh + ch, zb), (wh - ch, zb), (wh, zb + ch), (wh, zm), (wt, zt), (-wt, zt), (-wh, zm), (-wh, zb + ch)]
    main_body = sweep('Billet receiver chassis', X, [
        (-29.5, chassis_sec(16.6, 4.2, 11.4, 15.0, 13.4, 1.8)),
        (-27.2, chassis_sec(18.2, 2.2, 13.6, 17.2, 15.0, 2.0)),
        (-14.0, chassis_sec(18.4, 1.4, 13.85, 17.45, 15.2, 2.0)),
        ( 12.5, chassis_sec(18.4, 1.4, 13.85, 17.45, 15.2, 2.0)),
        ( 26.8, chassis_sec(18.0, 1.8, 12.95, 16.55, 14.8, 2.0)),
        ( 29.8, chassis_sec(16.0, 3.8, 11.20, 14.80, 12.8, 1.8)),
    ], 1, b=-1)
    subtract(main_body, slab('__ew', Z, -4.6, 0.0, 21.8, 14.8, 2.4, 10.8, 20.0, 1, -1))
    subtract(main_body, slab('__bp', Y, -7.0, 10.6, 11.4, 6.2, 0.9, -19.2, -17.45, 1, -1))
    subtract(main_body, slab('__ip', Y, 12.5, 10.6, 24.8, 7.6, 1.1, -19.2, -17.35, 1, -1))
    subtract(main_body, slab('__pv', Z, 21.2, 0.0, 10.8, 19.0, 1.6, 15.2, 20.0, 1, -1))
    finish(main_body, 0.20, force_bevel=True)
    register(main_body, 'Billet receiver chassis', 0)

    # Under-hood port cheek vents & rear diagonal grip ribs
    for vx in (-23.6, -21.2, -18.8):
        register(slab(f'Port cheek vent {vx}', Y, vx, 9.8, 1.1, 4.2, 0.25, -18.62, -18.15, 2, 0.03),
                 f'Port cheek vent {vx}', 0)
    for kx in (22.6, 24.4, 26.2):
        pts_g = [(kx, 8.2), (kx + 0.80, 8.2), (kx + 1.75, 12.6), (kx + 0.95, 12.6)]
        register(extr(f'Rear grip rib stbd {kx}', Y, pts_g, 18.0, 18.55, 2, 0.03), f'Rear grip rib stbd {kx}', 0)
    for kx in (25.6, 27.1):
        pts_g = [(kx, 8.4), (kx + 0.72, 8.4), (kx + 1.45, 12.4), (kx + 0.73, 12.4)]
        register(extr(f'Rear grip rib port {kx}', Y, pts_g, -18.55, -18.0, 2, 0.03), f'Rear grip rib port {kx}', 0)

    # Port Tactile Rubberized '+' / '-' Keypad (buttons real 3D; +/- glyphs baked sharp from High decals!)
    register(slab('Keypad anti-snag guard', Y, -7.0, 10.6, 11.0, 5.8, 0.85, -18.58, -17.48, 4, 0.08, force_bevel=True),
             'Keypad anti-snag guard', 0)
    register(slab('Keypad recess well', Y, -7.0, 10.6, 9.8, 4.6, 0.55, -18.66, -18.00, 2, 0.04),
             'Keypad recess well', 0)
    for bx, sym in ((-9.4, 'plus'), (-4.6, 'minus')):
        register(slab(f'Keypad button {sym}', Y, bx, 10.6, 4.15, 3.85, 0.45, -19.28, -18.30, 7, 0.14, force_bevel=True),
                 f'Keypad button {sym}', 0)
        if is_high:
            register(slab(f'Decal btn H {sym}', Y, bx, 10.6, 1.95, 0.46, 0.08, -19.48, -19.22, 12, 0.03),
                     f'Decal btn H {sym}', 0, decal=1)
            if sym == 'plus':
                register(slab('Decal btn V plus', Y, bx, 10.6, 0.46, 1.95, 0.08, -19.48, -19.22, 12, 0.03),
                         'Decal btn V plus', 0, decal=1)

    # Port Recessed Ceramic ID Nameplate (RD-01 / 1X 2 MOA / R020 / /// / DataMatrix QR baked crisp from High decals!)
    register(slab('Port ID ceramic plate', Y, 12.5, 10.6, 24.2, 7.1, 0.95, -17.95, -17.30, 14, 0.06),
             'Port ID ceramic plate', 0)
    for sx in (1.7, 23.3):
        torx_screw(f'ID plate screw {sx}', Y, sx, 10.6, -17.85, -1, 0.84, 4, slot=0)
    if is_high:
        for k in range(3):
            kx = 3.2 + k * 1.18
            register(extr(f'Decal ID stripe {k}', Y,
                          [(kx, 8.05), (kx + 0.50, 8.05), (kx + 1.12, 9.55), (kx + 0.62, 9.55)],
                          -18.14, -17.92, 11 if k == 0 else 12, 0.015), f'Decal ID stripe {k}', 0, decal=1)
        qr_bits = ['1010101', '1101010', '1011001', '1100110', '1001011', '1110100', '1111111']
        q0x, q0z, qs = 18.2, 13.15, 0.39
        for r_i, row in enumerate(qr_bits):
            for c_i, ch in enumerate(row):
                if ch == '1':
                    register(slab(f'Decal QR {r_i}_{c_i}', Y, q0x + c_i * qs, q0z - r_i * qs,
                                  qs * 0.90, qs * 0.90, 0.0, -18.10, -17.92, 13, -1),
                             f'Decal QR {r_i}_{c_i}', 0, decal=1)
    add_stencil_decal('Decal RD-01',   'RD-01',       9.6, 11.95, -17.95, 2.85, 12, 0, 'port', 0.22)
    add_stencil_decal('Decal 1X2MOA',  '1X / 2 MOA', 12.2,  8.85, -17.95, 1.12, 13, 0, 'port', 0.18)
    add_stencil_decal('Decal R020',    'R020',       19.6,  8.85, -17.95, 0.95, 13, 0, 'port', 0.16)

    # Top Port Accent Strip (symmetric counterpart to top elevation turret)
    register(slab('Top port accent strip', Z, 10.2, -10.6, 8.4, 2.2, 0.45, 17.25, 17.58, 14, 0.04),
             'Top port accent strip', 0)
    register(slab('Top port crimson dot', Z, 10.2, -10.6, 5.2, 0.72, 0.15, 17.55, 17.72, 11, 0.02),
             'Top port crimson dot', 0)

    # Starboard Side-Loading 36-Tooth Knurled CR2032 Battery Cap (Slot 0)
    bat_cx, bat_cz = 12.8, 10.0
    register(disc('Battery boss housing', Y, bat_cx, bat_cz, 6.95, 17.8, 19.6, 2, 0.14, seg_cyl),
             'Battery boss housing', 0, cyl=(Y, bat_cx, bat_cz))
    register(ring('Battery O-ring', Y, bat_cx, bat_cz, 6.70, 6.20, 19.52, 19.75, 8, 0.03, seg_cyl),
             'Battery O-ring', 0, cyl=(Y, bat_cx, bat_cz))
    # Real 36-tooth knurled CR2032 battery cap on BOTH High & LOD0!
    n_kn = 72
    knurl_pts = [(bat_cx + (6.55 if i % 2 == 0 else 6.18) * cos(i * tau / n_kn),
                  bat_cz + (6.55 if i % 2 == 0 else 6.18) * sin(i * tau / n_kn)) for i in range(n_kn)]
    register(extr('CR2032 knurled cap', Y, knurl_pts, 19.68, 21.35, 3, 0.05), 'CR2032 knurled cap', 0, cyl=(Y, bat_cx, bat_cz))
    cap_face = disc('CR2032 cap crown', Y, bat_cx, bat_cz, 5.75, 21.15, 21.75, 4, -1, seg_cyl)
    subtract(cap_face, slab('__cs', Y, bat_cx, bat_cz, 8.8, 1.45, 0.25, 20.65, 22.4, 4, -1))
    finish(cap_face, 0.06, force_bevel=True)
    register(cap_face, 'CR2032 cap crown', 0)
    add_stencil_decal('Decal CR2032', 'CR2032', bat_cx, bat_cz + 2.55, 21.75, 1.10, 12, 0, 'starboard', 0.18)
    add_stencil_decal('Decal CRPlus', '+',      bat_cx, bat_cz - 2.45, 21.75, 1.35, 11, 0, 'starboard', 0.18)

    # Flush Upper Rail Clamp Deck (Z = 0.0 .. +5.8 mm — KEPT on BOTH Picatinny & LowPlate variants!)
    # Ensures twin Torx T20 cross-bolts, '•020/R•' and '///' stay 100% intact even on compact pistol adapters!
    deck_prof = [(-16.6, 0.0), (16.6, 0.0), (16.8, 3.2), (15.8, 5.4), (-15.8, 5.4), (-16.8, 3.2)]
    register(extr('Upper rail clamp deck', X, deck_prof, -26.2, 26.2, 2, 0.14, force_bevel=True),
             'Upper rail clamp deck', 0)
    jaw_up = [(-24.8, 0.05), (24.8, 0.05), (25.6, 1.0), (25.6, 4.4), (24.0, 5.8), (-24.0, 5.8), (-25.6, 4.4), (-25.6, 1.0)]
    register(extr('Port rail clamp bar', Y, jaw_up, -18.85, -16.4, 2, 0.14, force_bevel=True),
             'Port rail clamp bar', 0)
    register(extr('Starboard rail clamp bar', Y, jaw_up, 16.4, 18.65, 2, 0.14, force_bevel=True),
             'Starboard rail clamp bar', 0)
    register(slab('Clamp relief recess', Y, 0.0, 1.85, 16.2, 2.05, 0.45, -18.94, -18.55, 14, 0.04),
             'Clamp relief recess', 0)
    if is_high:
        for k in range(3):
            kx = -1.9 + k * 1.40
            register(extr(f'Decal clamp stripe {k}', Y,
                          [(kx, 1.25), (kx + 0.50, 1.25), (kx + 0.98, 2.45), (kx + 0.48, 2.45)],
                          -19.06, -18.88, 11 if k == 0 else 5, 0.015), f'Decal clamp stripe {k}', 0, decal=1)
    add_stencil_decal('Decal 020R', '•020/R•', 0.0, 4.45, -18.85, 1.08, 13, 0, 'port', total_width=13.4)
    # Twin Recessed Torx T20 Cross-Bolts cleanly centered at Z = 2.65 mm (entirely above Z = 0.0 mm!)
    for bx in (-16.8, 16.8):
        register(disc(f'Clamp washer {bx}', Y, bx, 2.65, 2.55, -19.22, -18.40, 1, 0.06, seg_sm),
                 f'Clamp washer {bx}', 0, cyl=(Y, bx, 2.65))
        register(ring(f'Clamp bezel {bx}', Y, bx, 2.65, 2.30, 1.78, -19.32, -19.12, 4, 0.03, seg_sm),
                 f'Clamp bezel {bx}', 0, cyl=(Y, bx, 2.65))
        torx_screw(f'Clamp cross-bolt {bx}', Y, bx, 2.65, -19.22, -1, 1.65, 5, slot=0)
        register(disc(f'Starboard bolt nut {bx}', Y, bx, 2.65, 2.25, 18.40, 19.08, 4, 0.06, seg_sm),
                 f'Starboard bolt nut {bx}', 0, cyl=(Y, bx, 2.65))

    # MODULAR PICATINNY LOWER JAWS & RECOIL LUG (Z = -3.8 .. 0.0 mm — rail_only=1!)
    # Kept on all 15 Picatinny rail weapons; dropped cleanly on all 6 bespoke adapter/pistol slide weapons!
    for sign, tag in ((-1, 'port'), (1, 'stbd')):
        claw = [
            (sign * 10.65,  0.00), (sign * 11.90, -0.95), (sign * 10.65, -2.45),
            (sign * 11.20, -3.80), (sign * 14.50, -3.80), (sign * 16.60, -1.50), (sign * 16.60, 0.05),
        ]
        if sign < 0:
            claw = list(reversed(claw))
        register(extr(f'Picatinny lower jaw {tag}', X, claw, -25.8, 25.8, 2, 0.14, force_bevel=True),
                 f'Picatinny lower jaw {tag}', 0, rail_only=1)
    register(slab('Picatinny recoil lug', Z, 0.0, 0.0, 5.0, 21.0, 0.3, -2.1, 0.2, 4, 0.06),
             'Picatinny recoil lug', 0, rail_only=1)

    # ==========================================================================
    # SLOT 1 — OPTICS 4K PBR + EMISSIVE (Emitter Well, Collimator Barrel, Solar Cell, Tritium Pips, Brass Turrets)
    # ==========================================================================
    register(slab('Emitter canyon floor', Z, -4.6, 0.0, 21.2, 14.2, 2.1, 10.6, 11.3, 9, 0.04),
             'Emitter canyon floor', 1)
    for lx in (-13.6, -11.4, -9.2, -7.0):
        register(slab(f'Emitter baffle {lx}', Z, lx, 0.0, 0.85, 13.2, 0.15, 11.2, 12.4, 2, 0.03),
                 f'Emitter baffle {lx}', 1)

    # Emitter Canyon Titanium Surround Bezel
    ec_o = chamfer_rect(-4.6, 0.0, 22.8, 15.8, 2.7)
    ec_i = chamfer_rect(-4.6, 0.0, 21.4, 14.4, 2.2)
    v_ec, f_ec = [], []
    n_ec = len(ec_o)
    for zz in (16.8, 17.65):
        for lp in (ec_o, ec_i):
            v_ec.extend((px, py, zz) for px, py in lp)
    for i in range(n_ec):
        k = (i + 1) % n_ec
        f_ec.extend([
            (i, k, 2*n_ec + k, 2*n_ec + i), (n_ec + k, n_ec + i, 3*n_ec + i, 3*n_ec + k),
            (2*n_ec + i, 2*n_ec + k, 3*n_ec + k, 3*n_ec + i), (k, i, n_ec + i, n_ec + k),
        ])
    register(finish(mk_mesh('Emitter canyon bezel', v_ec, f_ec, 3), 0.08, force_bevel=True),
             'Emitter canyon bezel', 1)

    # Angled Optical Collimator Emitter Assembly (aimed directly at (-21.25, 0, +32.50)!)
    em_pivot = Vector((3.2, 0.0, 13.2))
    em_rot = (Vector((-21.25, 0.0, 32.50)) - em_pivot).to_track_quat('-X', 'Z').to_euler()
    def em_part(name, ro, ri, x0, x1, mid, b=0.05, slot=1):
        o = ring(name, X, 0.0, 0.0, ro, ri, x0, x1, mid, b, seg_sm) if ri > 0 else disc(name, X, 0.0, 0.0, ro, x0, x1, mid, b, seg_sm)
        o.location = em_pivot; o.rotation_euler = em_rot
        return register(o, name, slot)

    em_part('Collimator outer housing', 5.20, 3.60, -4.8,  3.2,  2, 0.10, slot=1)
    em_part('Collimator titanium bezel', 3.70, 2.75, -5.2, -3.4,  4, 0.05, slot=1)
    em_part('Collimator crimson trim',   3.95, 3.55, -4.6, -3.9, 10, 0.03, slot=1)
    # Dark inner optical chamber BEHIND LED die (-3.15..-1.60), ruby LED die cleanly in front (-3.68..-3.12)!
    em_part('Collimator inner cavity',   2.70, 0.00, -3.15, -1.60, 9,  0.04, slot=1)
    em_part('Collimator ruby LED die',   1.12, 0.00, -3.68, -3.12, 16, 0.05, slot=1)

    # Rear Micro-Photovoltaic Ambient Sensor Array (with silver busbars baked crisp as High decals!)
    register(slab('Ambient PV frame bezel', Z, 21.2, 0.0, 10.6, 18.8, 1.5, 15.2, 16.55, 4, 0.08, force_bevel=True),
             'Ambient PV frame bezel', 1)
    register(slab('Ambient PV silicon cell', Z, 21.2, 0.0, 9.2, 17.4, 1.0, 15.8, 16.65, 15, 0.03),
             'Ambient PV silicon cell', 1)
    if is_high:
        for gx in (18.2, 20.2, 22.2, 24.2):
            register(slab(f'Decal PV bar {gx}', Z, gx, 0.0, 0.18, 16.6, 0.02, 16.63, 16.73, 5, -1),
                     f'Decal PV bar {gx}', 1, decal=1)
        for gy in (-5.2, 0.0, 5.2):
            register(slab(f'Decal PV div {gy}', Z, 21.2, gy, 8.8, 0.24, 0.02, 16.63, 16.74, 2, -1),
                     f'Decal PV div {gy}', 1, decal=1)

    # Rear Backup Co-Witness Deck & Twin Emissive Tritium Witness Pips
    register(slab('Rear backup witness deck', Z, 28.1, 0.0, 3.0, 12.0, 0.6, 14.5, 16.3, 2, 0.08),
             'Rear backup witness deck', 1)
    for wy in (-2.6, 2.6):
        register(disc(f'Witness tritium pip {wy}', X, wy, 15.45, 0.46, 29.45, 29.88, 17, -1, 16),
                 f'Witness tritium pip {wy}', 1)

    # Starboard Brass Windage 1 MOA Click Turret (Slot 1 for extreme 4K texel sharpness!)
    w_cx, w_cz = -7.8, 10.6
    register(ring('Windage collar', Y, w_cx, w_cz, 4.35, 3.25, 17.8, 19.95, 2, 0.07, seg_cyl),
             'Windage collar', 1, cyl=(Y, w_cx, w_cz))
    w_dial = disc('Windage brass dial', Y, w_cx, w_cz, 3.15, 18.4, 19.72, 6, -1, seg_sm)
    subtract(w_dial, slab('__ws', Y, w_cx, w_cz, 4.6, 0.78, 0.12, 19.15, 20.2, 6, -1))
    finish(w_dial, 0.04, force_bevel=True)
    register(w_dial, 'Windage brass dial', 1)
    if is_high:
        for ti in range(12):
            ang = ti * tau / 12
            register(disc(f'Decal W_tick {ti}', Y, w_cx + 3.82 * cos(ang), w_cz + 3.82 * sin(ang),
                          0.20, 19.92, 20.06, 12, -1, 10), f'Decal W_tick {ti}', 1, decal=1)
    add_stencil_decal('Decal W_R', 'R', w_cx - 5.6, w_cz, 18.40, 1.45, 12, 0, 'starboard')

    # Top Rear Brass Elevation 1 MOA Click Turret (Slot 1)
    e_cx, e_cy = 10.2, 10.6
    register(ring('Elevation collar', Z, e_cx, e_cy, 3.95, 2.95, 16.6, 17.80, 2, 0.06, seg_cyl),
             'Elevation collar', 1, cyl=(Z, e_cx, e_cy))
    e_dial = disc('Elevation brass dial', Z, e_cx, e_cy, 2.85, 16.8, 17.68, 6, -1, seg_sm)
    subtract(e_dial, slab('__es', Z, e_cx, e_cy, 0.76, 4.2, 0.12, 17.20, 18.1, 6, -1))
    finish(e_dial, 0.04, force_bevel=True)
    register(e_dial, 'Elevation brass dial', 1)
    if is_high:
        for ti in range(12):
            ang = ti * tau / 12
            register(disc(f'Decal E_tick {ti}', Z, e_cx + 3.48 * cos(ang), e_cy + 3.48 * sin(ang),
                          0.18, 17.78, 17.90, 12, -1, 10), f'Decal E_tick {ti}', 1, decal=1)
    add_stencil_decal('Decal E_UP', 'UP', e_cx - 0.5, e_cy - 5.1, 17.46, 1.35, 12, 0, 'top', rot_z=90.0)

    # ==========================================================================
    # SLOT 2 — DICHROIC MULTI-COATED CURVED PANORAMIC AR LENS + EMITTER SAPPHIRE WINDOW
    # ==========================================================================
    lens_ring = arch_loop(24.65, 18.90, 44.30, 0.80, 7.25, 4.35, seg_arch, ntop_arch)
    n_lr = len(lens_ring)
    rings_n = 7 if is_high else 6
    l_verts, l_faces = [], []
    yc, zc = 0.0, 32.50
    R_curv = 145.0
    # Curved lens centered at X=-22.05 (+/-0.48 -> -22.53..-21.57 mm): seated inside titanium frame/gasket
    # with 0.30 mm optical clearance in front of the reticle at exact ballistic X=-21.25 mm (zero glass clash!)
    for x_off in (-0.48, 0.48):
        l_verts.append((-22.05 + x_off, yc, zc))
        for ri in range(1, rings_n + 1):
            frac = ri / rings_n
            for py, pz in lens_ring:
                yy = yc + (py - yc) * frac
                zz = zc + (pz - zc) * frac
                sag = ((yy - yc) ** 2 + (zz - zc) ** 2) / (2.0 * R_curv)
                l_verts.append((-22.05 + x_off + sag, yy, zz))
    stride = 1 + rings_n * n_lr
    for s_idx in range(2):
        b0 = s_idx * stride
        for i in range(n_lr):
            k = (i + 1) % n_lr
            l_faces.append((b0, b0 + 1 + k, b0 + 1 + i) if s_idx == 0 else (b0, b0 + 1 + i, b0 + 1 + k))
        for ri in range(rings_n - 1):
            r0, r1 = b0 + 1 + ri * n_lr, b0 + 1 + (ri + 1) * n_lr
            for i in range(n_lr):
                k = (i + 1) % n_lr
                l_faces.append((r0 + i, r0 + k, r1 + k, r1 + i) if s_idx == 0 else (r0 + k, r0 + i, r1 + i, r1 + k))
    ef, er = 1 + (rings_n - 1) * n_lr, stride + 1 + (rings_n - 1) * n_lr
    for i in range(n_lr):
        k = (i + 1) % n_lr
        l_faces.append((ef + i, ef + k, er + k, er + i))
    l_ob = mk_mesh('Dichroic AR panoramic lens', l_verts, l_faces, 18)
    for poly in l_ob.data.polygons:
        poly.use_smooth = True
    register(l_ob, 'Dichroic AR panoramic lens', 2)
    # Flat optical sapphire collimator window (crisp flat front/rear faces — ZERO smooth-cap pinwheel shading!)
    sap = extr('Collimator sapphire lens', X, circle_pts(0.0, 0.0, 2.72, seg_sm), -4.38, -3.85, 18, b=0.05, smooth_cyl=False, force_bevel=True)
    sap.location = em_pivot; sap.rotation_euler = em_rot
    register(sap, 'Collimator sapphire lens', 2)

    # ==========================================================================
    # SLOT 3 — PROMINENT 2 MOA RUBY LASER RETICLE + OPTICAL HALO (-21.25, 0.0, +32.50 mm!)
    # Exact ballistic centroid matches M4GunsmithVisual.cpp OpticLocalAimPoint() (+2.125, 0, +3.25) cm!
    # Radius 2.40 mm carries crisp 0.58 mm ruby hotcore + soft crimson optical glow halo cleanly behind lens.
    # ==========================================================================
    r_dot = 2.40
    n_rt = 32 if is_high else 24
    rt_ob = extr('Reticle 2 MOA ruby dot', X, circle_pts(0.0, 32.50, r_dot, n_rt), -21.27, -21.23, 19, b=-1, smooth_cyl=False)
    register(rt_ob, 'Reticle 2 MOA ruby dot', 3)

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
        # Loop split normals
        ln = np.empty(len(me.loops) * 3, dtype='f')
        me.corner_normals.foreach_get('vector', ln)
        ln = ln.reshape(-1, 3) @ np.array(M3, dtype='f').T
        ln /= np.maximum(1e-9, np.linalg.norm(ln, axis=1, keepdims=True))
        ln = ln.reshape(-1, 3, 3)
        # Material ID per triangle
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

    P = np.vstack(all_p)
    F = np.vstack(all_f)
    N = np.vstack(all_n)
    I = np.concatenate(all_i)
    S = np.concatenate(all_s)
    M_arr = np.concatenate(all_m)
    np.savez(npz_path, p=P, f=F, n=N, i=I, s=S, m=M_arr)
    json_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
    counts = [int((S == k).sum()) for k in range(4)]
    print(f'SAVED {npz_path.name}: total_tris={len(F)} slots={counts} bounds={np.round(P.min(0),2).tolist()}..{np.round(P.max(0),2).tolist()}', flush=True)


# 1) Build High-Poly & save RD01_High.blend
col_h, rec_h = build_variant(True)
export_eval(rec_h, work / 'high.npz', work / 'high.json')
bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'RD01_High.blend'), relative_remap=False)
print('SAVED RD01_High.blend', flush=True)

# 2) Clear High-Poly & build Low-Poly LOD0
for o in list(col_h.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.data.collections.remove(col_h)

col_l, rec_l = build_variant(False)
export_eval(rec_l, work / 'low.npz', work / 'low.json')
print('RD01_HIGH_LOW_DONE', flush=True)
