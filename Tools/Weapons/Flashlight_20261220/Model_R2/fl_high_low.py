"""FL-01 Model R2 | Step 1: Build canonical symmetrical High-Poly source (FL01_High.blend)
and performance-tuned Game Low-Poly geometry with 3 clean material slots:
  Slot 0 (Housing 4K PBR) : Outer bezel, head, cooling fins, armored tube, controls, tailcap, symmetrical rail clamp
  Slot 1 (Optics 4K PBR)  : Deep parabolic mirror reflector, baffle, O-ring, LED ceramic MCPCB, gold pads, quad-die 5500K LED
  Slot 2 (Lens AR Glass)  : Convex AR-coated crystal front lens & LED primary silicone dome

Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/Flashlight_20261220/Model_R2/fl_high_low.py -- <dst-dir> <work-dir>
"""
import bpy, bmesh, math, sys, json, re
import numpy as np
from math import sin, cos, pi, tau, radians, sqrt
from pathlib import Path
from collections import defaultdict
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

coll = None
def section(name):
    global coll
    coll = bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    return coll

def link(o, c=None):
    (c or coll).objects.link(o)
    return o

def surface(name, rgb, metal, rough, grain=0.0, pitch=12.0, emit=None, coat=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.0)
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*rgb, 1.0)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = 0.09
    if emit:
        p.inputs['Emission Color'].default_value = (*emit[0], 1.0)
        p.inputs['Emission Strength'].default_value = emit[1]
    if grain > 0.0:
        cr = t.nodes.new('ShaderNodeTexCoord'); cr.location = (-910, 130)
        n = t.nodes.new('ShaderNodeTexNoise'); n.location = (-700, 130)
        n.inputs['Scale'].default_value = pitch
        n.inputs['Detail'].default_value = 2.5
        t.links.new(cr.outputs['Object'], n.inputs['Vector'])
        b = t.nodes.new('ShaderNodeBump'); b.location = (-260, -220)
        b.inputs['Distance'].default_value = grain
        b.inputs['Strength'].default_value = 0.44
        t.links.new(n.outputs['Fac'], b.inputs['Height'])
        t.links.new(b.outputs['Normal'], p.inputs['Normal'])
        r = t.nodes.new('ShaderNodeMapRange'); r.location = (-275, 175)
        r.inputs['To Min'].default_value = max(0.02, rough - 0.085)
        r.inputs['To Max'].default_value = min(0.98, rough + 0.085)
        t.links.new(n.outputs['Fac'], r.inputs['Value'])
        t.links.new(r.outputs[0], p.inputs['Roughness'])
    return m

# Material IDs (1..21) match FL-01 palette exactly:
# 01..14 + 21 -> Housing (Slot 0) | 07,08,05,15..19 -> Optics (Slot 1) | 20 -> AR Lens (Slot 2)
body     = surface('01  /  Graphite  •  clean anodized',    (0.030, 0.035, 0.040), 1.0, 0.42, 0.012, 9.5)
cap      = surface('02  /  Midnight  •  bead blasted',      (0.016, 0.019, 0.024), 1.0, 0.37, 0.010, 11.5)
armor    = surface('03  /  Smoked gunmetal  •  shroud',     (0.052, 0.059, 0.067), 1.0, 0.35, 0.010, 12.0)
steel    = surface('04  /  Machined titanium  •  satin',    (0.115, 0.128, 0.142), 1.0, 0.29, 0.006, 15.0)
silver   = surface('05  /  Bright chamfered steel',         (0.265, 0.285, 0.302), 1.0, 0.23, 0.004, 18.0)
rubber   = surface('06  /  EPDM  •  tactile switch',        (0.011, 0.013, 0.016), 0.0, 0.68, 0.028, 6.5)
seal     = surface('07  /  Nitrile  •  IPX8 seal',          (0.004, 0.005, 0.006), 0.0, 0.56, 0.014, 10.0)
black    = surface('08  /  Inner optical baffle',           (0.002, 0.0025, 0.003), 0.0, 0.82)
accent   = surface('09  /  Tactical ice-cyan  •  anodized', (0.035, 0.280, 0.480), 1.0, 0.29, 0.004, 13.0, coat=0.18)
cyan_ink = surface('10  /  Cyan index enamel',              (0.060, 0.440, 0.720), 0.0, 0.34, 0.002, 11.0, coat=0.16)
amber_w  = surface('11  /  Thermal caution enamel',         (0.680, 0.340, 0.020), 0.0, 0.36, 0.002, 11.0, coat=0.14)
ink      = surface('12  /  Laser etched white',             (0.540, 0.570, 0.590), 0.0, 0.52, 0.008, 12.0)
smoke    = surface('13  /  Muted technical etch',           (0.230, 0.260, 0.285), 0.0, 0.54, 0.009, 12.0)
plate    = surface('14  /  Ceramic ID field',               (0.014, 0.017, 0.021), 0.0, 0.52, 0.011, 12.0)
mirror   = surface('15  /  Parabolic reflector  •  Al',     (0.880, 0.905, 0.930), 1.0, 0.055, 0.0012, 48.0, coat=0.35)
ceramic  = surface('16  /  LED MCPCB ceramic',              (0.760, 0.780, 0.800), 0.0, 0.34, 0.003, 20.0)
gold_pad = surface('17  /  Gold solder pad',                (0.780, 0.540, 0.180), 1.0, 0.24, 0.002, 18.0)
led_die  = surface('18  /  Quad-die 5500K LED',             (1.000, 0.840, 0.420), 0.0, 0.18, emit=((1.0, 0.89, 0.64), 3.6), coat=0.35)
led_core = surface('19  /  LED active phosphor hotcore',    (1.000, 0.950, 0.820), 0.0, 0.14, emit=((1.0, 0.95, 0.84), 6.8), coat=0.25)
rib_mat  = surface('21  /  EPDM  •  raised ribs',           (0.014, 0.016, 0.019), 0.0, 0.61, 0.022, 7.5)

lens_mat = bpy.data.materials.new('20  /  AR coated optical crystal')
lens_mat.use_nodes = True
lt = lens_mat.node_tree
lt.nodes.clear()
l_out = lt.nodes.new('ShaderNodeOutputMaterial'); l_out.location = (420, 0)
l_mix = lt.nodes.new('ShaderNodeMixShader'); l_mix.location = (180, 0)
l_trn = lt.nodes.new('ShaderNodeBsdfTransparent'); l_trn.location = (-120, 120)
l_trn.inputs['Color'].default_value = (0.96, 0.98, 1.0, 1.0)
l_gls = lt.nodes.new('ShaderNodeBsdfGlossy'); l_gls.location = (-120, -100)
l_gls.inputs['Color'].default_value = (0.42, 0.78, 1.0, 1.0)
l_gls.inputs['Roughness'].default_value = 0.030
l_lw = lt.nodes.new('ShaderNodeLayerWeight'); l_lw.location = (-360, 220)
l_lw.inputs['Blend'].default_value = 0.14
l_map = lt.nodes.new('ShaderNodeMapRange'); l_map.location = (-120, 260)
l_map.inputs['To Min'].default_value = 0.04; l_map.inputs['To Max'].default_value = 0.28
lt.links.new(l_lw.outputs['Facing'], l_map.inputs['Value'])
lt.links.new(l_map.outputs[0], l_mix.inputs['Fac'])
lt.links.new(l_trn.outputs[0], l_mix.inputs[1])
lt.links.new(l_gls.outputs[0], l_mix.inputs[2])
lt.links.new(l_mix.outputs[0], l_out.inputs['Surface'])

MATS_BY_ID = {int(m.name[:2]): m for m in bpy.data.materials if m.name[:2].isdigit()}

X, Y, Z = 0, 1, 2
def xyz(axis, d, u, v):
    return ((d, u, v), (u, d, v), (u, v, d))[axis]

def mesh(name, verts, faces, mat=None, slot=0, is_decal=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
    ob['slot'] = int(slot)
    ob['decal'] = int(bool(is_decal))
    return ob

def finish(o, b=0.1, segments=3, ang=29):
    if b > 0:
        v = o.modifiers.new('Cut radius', 'BEVEL')
        v.width = b; v.segments = segments
        v.limit_method = 'ANGLE'; v.angle_limit = radians(ang)
        v.harden_normals = True; v.use_clamp_overlap = True
    if b >= 0:
        n = o.modifiers.new('Planar shading', 'WEIGHTED_NORMAL')
        n.keep_sharp = True; n.weight = 48
    return o

def subtract(o, tool):
    m = o.modifiers.new('Mill', 'BOOLEAN')
    m.operation = 'DIFFERENCE'; m.solver = 'EXACT'; m.object = tool
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool, do_unlink=True)

def sweep(name, axis, stations, mat, b=-1, smooth_cyl=False, slot=0, is_decal=False):
    verts, faces = [], []
    n = len(stations[0][1])
    for i, (d, profile2) in enumerate(stations):
        verts.extend(xyz(axis, d, u, v) for u, v in profile2)
        if i:
            a = (i - 1) * n
            faces.extend((a + j, a + (j + 1) % n, a + n + (j + 1) % n, a + n + j) for j in range(n))
    end = len(verts) - n
    faces.extend([list(range(n - 1, -1, -1)), list(range(end, end + n))])
    o = mesh(name, verts, faces, mat, slot=slot, is_decal=is_decal)
    if smooth_cyl:
        for f in o.data.polygons:
            f.use_smooth = True
        bm = bmesh.new(); bm.from_mesh(o.data)
        for e in bm.edges:
            if e.calc_face_angle(0) > radians(26):
                e.smooth = False
        bm.to_mesh(o.data); bm.free()
    return finish(o, b)

def extr(name, ax, contour, d, e, mat, b=-1, slot=0, is_decal=False):
    return sweep(name, ax, [(d, contour), (e, contour)], mat, b, slot=slot, is_decal=is_decal)

def octagon(x, y, w, h, c):
    a = x - w / 2; t = x + w / 2; f = y - h / 2; g = y + h / 2
    return [(a + c, f), (t - c, f), (t, f + c), (t, g - c), (t - c, g), (a + c, g), (a, g - c), (a, f + c)]

def rounded(x, y, w, h, r, k=6):
    pts = []
    for j, (sx, sy) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
        for i in range(k + 1):
            a = pi * 0.5 * (j + i / k)
            pts.append((x + sx * (w / 2 - r) + r * cos(a), y + sy * (h / 2 - r) + r * sin(a)))
    return pts

def circle(u, v, r, n=96, start=0.0):
    return [(u + r * cos(start + i * tau / n), v + r * sin(start + i * tau / n)) for i in range(n)]

def disc(name, ax, u, v, r, d, e, mat, b=0.06, n=96, slot=0, is_decal=False):
    o = sweep(name, ax, [(d, circle(u, v, r, n)), (e, circle(u, v, r, n))], mat, b, smooth_cyl=True, slot=slot, is_decal=is_decal)
    o['cyl_meta'] = [ax, u, v, n]
    return o

def slab(name, ax, x, y, w, h, c, d, e, mat, b=0.06, slot=0, is_decal=False):
    return extr(name, ax, octagon(x, y, w, h, c), d, e, mat, b, slot=slot, is_decal=is_decal)

def rotated(points, x, y, a):
    return [(x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a)) for u, v in points]

def inset(P, x, y, k):
    return [(x + (a - x) * k, y + (b - y) * k) for a, b in P]

def turn(name, ax, u, v, profile3, mat, n=144, b=-1, slot=0, is_decal=False):
    verts, faces = [], []
    for d, r in profile3:
        verts.extend(xyz(ax, d, a, c) for a, c in circle(u, v, r, n))
    for i in range(len(profile3)):
        a = i * n; w = (i + 1) % len(profile3) * n
        faces.extend((a + j, a + (j + 1) % n, w + (j + 1) % n, w + j) for j in range(n))
    o = mesh(name, verts, faces, mat, slot=slot, is_decal=is_decal)
    for f in o.data.polygons:
        f.use_smooth = True
    bm = bmesh.new(); bm.from_mesh(o.data)
    for e in bm.edges:
        if e.calc_face_angle(0) > radians(26):
            e.smooth = False
    bm.to_mesh(o.data); bm.free()
    o['turn_meta'] = [ax, u, v, n, len(profile3)]
    return finish(o, b)

def ring(name, ax, u, v, r, s, d, e, mat, b=0.044, n=128, slot=0, is_decal=False):
    return turn(name, ax, u, v, [(d, r), (e, r), (e, s), (d, s)], mat, n, b, slot=slot, is_decal=is_decal)

def ridged(name, ax, u, v, r, depth, d, e, count, mat, b=0.05, slot=0):
    pts = []
    for i in range(count):
        for f, h in ((0.0, -depth), (0.18, 0.0), (0.64, 0.0), (0.82, -depth)):
            a = tau * (i + f) / count
            pts.append((u + (r + h) * cos(a), v + (r + h) * sin(a)))
    o = extr(name, ax, pts, d, e, mat, b, slot=slot)
    o['knurl_meta'] = [ax, len(pts)]
    return o

def ridged_ring(name, ax, u, v, r_out, r_in, depth, d, e, count, mat, b=0.05, slot=0):
    outer_pts, inner_pts = [], []
    for i in range(count):
        for f, h in ((0.0, -depth), (0.18, 0.0), (0.64, 0.0), (0.82, -depth)):
            a = tau * (i + f) / count
            outer_pts.append((u + (r_out + h) * cos(a), v + (r_out + h) * sin(a)))
            inner_pts.append((u + r_in * cos(a), v + r_in * sin(a)))
    n = len(outer_pts)
    loops = [(d, outer_pts), (e, outer_pts), (e, inner_pts), (d, inner_pts)]
    verts = [xyz(ax, depth_v, *pt) for depth_v, pts in loops for pt in pts]
    faces = []
    for k in range(4):
        a0 = k * n; a1 = ((k + 1) % 4) * n
        faces.extend((a0 + j, a0 + (j + 1) % n, a1 + (j + 1) % n, a1 + j) for j in range(n))
    o = mesh(name, verts, faces, mat, slot=slot)
    o['turn_meta'] = [ax, u, v, n, 4]
    return finish(o, b)

def line(ax, points, d, e, mat, w=0.11, slot=0, is_decal=True):
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        a = math.atan2(y1 - y0, x1 - x0)
        l = math.hypot(x1 - x0, y1 - y0)
        extr('Print', ax, rotated(rounded(0, 0, l + w, w, 0.46 * w, 3), (x0 + x1) / 2, (y0 + y1) / 2, a), d, e, mat, slot=slot, is_decal=is_decal)

def stencil_mark(word, loc, height, mat=ink, tracking=0.24, total_width=None, other=False, slot=0):
    cv = bpy.data.curves.new('Stencil • ' + word, 'CURVE')
    cv.dimensions = '2D'; cv.fill_mode = 'BOTH'; cv.extrude = 0.004
    for poly in layout_word(word, height, tracking=tracking, total_width=total_width):
        sp = cv.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for p, (xx, zz) in zip(sp.points, poly):
            p.co = (xx, zz, 0.0, 1.0)
        sp.use_cyclic_u = True
    cv.materials.append(mat)
    ob = link(bpy.data.objects.new('Etch • ' + word, cv))
    ob.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(pi if other else 0.0, 4, 'Z') @ Matrix.Rotation(pi / 2, 4, 'X')
    ob['slot'] = int(slot); ob['decal'] = 1
    ob['typeface'] = 'FPSGAME BL-01 B / RL-01 R5 custom cut stencil'
    return ob

def solid_rings(name, c_target, vertices, rings, n, finishes, smooth=False, slot=0):
    faces = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i)
             for k in range(rings - 1) for i in range(n)]
    faces += [list(range(n - 1, -1, -1)), list(range((rings - 1) * n, rings * n))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(vertices, [], faces); me.update()
    ob = link(bpy.data.objects.new(name, me), c_target)
    for m in dict.fromkeys(finishes):
        me.materials.append(m)
    for i, poly in enumerate(me.polygons):
        idx = i // n if i < (rings - 1) * n else (rings - 1 if i == len(faces) - 2 else rings)
        poly.material_index = me.materials.find(finishes[idx].name)
        poly.use_smooth = idx < rings - 1
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for edge in bm.edges:
        if not edge.is_manifold:
            continue
        a, b = edge.verts
        same_ring = a.index // n == b.index // n
        if smooth:
            edge.smooth = not same_ring or a.index // n not in (0, rings - 1)
        else:
            edge.smooth = not same_ring or edge.calc_face_angle(0) < 0.15
    bm.to_mesh(me); bm.free()
    ob['slot'] = int(slot); ob['decal'] = 0
    return ob

# ==============================================================================
# Build the complete parametric FL-01 geometry (parameterized by high=True/False)
# ==============================================================================
def build_fl01(high=True):
    # Clear existing objects/collections/meshes while keeping materials intact
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(scene.collection.children):
        bpy.data.collections.remove(c)
    for me in list(bpy.data.meshes):
        if not me.users:
            bpy.data.meshes.remove(me)

    # Angular resolution budgets: High = smooth 144-168; Low LOD0 = crisp silhouette 48-64
    N_BIG   = 168 if high else 60
    N_MED   = 128 if high else 48
    N_SML   = 96  if high else 36
    N_REFL  = 160 if high else 64
    N_LENS  = 144 if high else 64
    R_SEG   = 5   if high else 2   # rounded corner segments
    B_SEG   = 4   if high else 2   # major bevel segments

    # ------------------------------------------------------------------
    # 01 | Optical sockets (canonical M4 optical axis, Emitter at -60.50)
    # ------------------------------------------------------------------
    section('01   |   Optical axis & sockets')
    for name, x in [('SOCKET_Emitter', -60.50), ('SOCKET_AimGuide', -90.50)]:
        o = link(bpy.data.objects.new(name, None))
        o.location = (x, 0.0, 0.0); o.empty_display_type = 'PLAIN_AXES'; o.empty_display_size = 2.5

    # ------------------------------------------------------------------
    # 02 | Strike Bezel, Octagonal Head & Deep Parabolic LED Optics
    # ------------------------------------------------------------------
    c02 = section('02   |   Strike bezel & parabolic LED optics')

    bezel_prof = [
        (-56.20, 18.25), (-58.60, 18.25), (-59.45, 17.55), (-59.45, 16.05),
        (-58.85, 15.45), (-55.80, 15.45), (-55.80, 16.95), (-56.20, 17.35),
    ]
    bezel = turn('Strike bezel  /  crown', X, 0, 0, bezel_prof, steel, 168 if high else 72, -1, slot=0)
    # Boolean 6 crenulation scallops; clear turn_meta after boolean so planar/cylindrical unwrapper handles scalloped faces cleanly!
    del bezel['turn_meta']
    bezel['cyl_bezel'] = 1
    for i in range(6):
        a = i * tau / 6.0 + pi / 6.0
        cut_box = extr('Scallop', X, rotated(rounded(16.8, 0.0, 4.8, 6.2, 1.35, 5 if high else 3), 0.0, 0.0, a), -60.5, -57.75, None)
        subtract(bezel, cut_box)
    finish(bezel, 0.14 if high else 0.12, 3 if high else 1, 24)

    turn('Optical accent ring  /  cyan', X, 0, 0, [
        (-57.60, 15.62), (-58.28, 15.62), (-58.52, 15.32), (-58.52, 14.52),
        (-58.10, 14.18), (-57.10, 14.18), (-57.10, 15.20),
    ], accent, N_MED, 0.045 if high else -1, slot=0)
    if high:
        for i in range(12):
            a = i * tau / 12.0
            extr('Bezel index notch', X, rotated(rounded(15.05, 0.0, 0.48, 0.72, 0.16, 3), 0.0, 0.0, a), -58.55, -58.42, cap, 0.012, slot=0, is_decal=True)

    ring('Head seal  /  front', X, 0, 0, 17.85, 15.40, -56.45, -55.55, seal, 0.08 if high else -1, N_MED, slot=0)
    ridged_ring('Head grip ring  /  64 flutes', X, 0, 0, 18.55, 14.70, 0.36, -55.65, -51.40, 64, cap, 0.055 if high else -1, slot=0)
    ring('Head step collar', X, 0, 0, 18.05, 14.60, -51.55, -50.10, steel, 0.09 if high else -1, N_MED, slot=0)

    head_oct = sweep('Lamp head  /  octagonal anti-roll shroud', X, [
        (-50.25, octagon(0, 0, 35.6, 35.6, 8.2)),
        (-48.10, octagon(0, 0, 37.8, 37.8, 8.6)),
        (-34.60, octagon(0, 0, 37.8, 37.8, 8.6)),
        (-31.60, octagon(0, 0, 33.4, 33.4, 7.6)),
    ], body, slot=0)
    subtract(head_oct, disc('Chamber bore', X, 0, 0, 14.65, -52.0, -32.2, None, -1, N_MED))
    for side in (-1, 1):
        for j in range(3):
            xx = -46.8 + j * 2.65
            flute = rounded(xx, 0.0, 1.38, 11.2, 0.58, R_SEG)
            subtract(head_oct, extr('Head vent', Y, flute, side * 17.65, side * 20.5, None))
            extr(f'Head vent floor {side:+d}_{j}', Y, inset(flute, xx, 0.0, 0.94), side * 17.55, side * 17.78, cap, 0.025 if high else -1, slot=0)
        for j in range(2):
            xx = -44.2 + j * 4.8
            top_cut = rounded(xx, 0.0, 2.2, 10.6, 0.85, R_SEG)
            subtract(head_oct, extr('Head top vent', Z, top_cut, side * 17.75, side * 20.5, None))
            extr(f'Head top floor {side:+d}_{j}', Z, inset(top_cut, xx, 0.0, 0.94), side * 17.65, side * 17.86, cap, 0.025 if high else -1, slot=0)
    finish(head_oct, 0.24, B_SEG, 22)

    if high:
        for s in (-1, 1):
            slab('Head index bar', Y, -35.40, 0.0, 0.72, 7.6, 0.20, s * 18.88, s * 19.04, cyan_ink, 0.02, slot=0, is_decal=True)
            def hstroke(pts, m=ink, w=0.14):
                line(Y, pts, s * 18.90, s * 18.96, m, w, slot=0, is_decal=True)
            hstroke([(-39.55, -1.55), (-38.05, 1.45), (-36.55, -1.55), (-39.55, -1.55)], amber_w, 0.19)
            hstroke([(-38.05, 0.48), (-38.05, -0.52)], amber_w, 0.21)
            disc('Caution dot', Y, -38.05, -1.02, 0.13, s * 18.89, s * 18.96, amber_w, 0.01, 20, slot=0, is_decal=True)

    # --- SLOT 1: Internal Optical Chamber (Dedicated 4K PBR + Emissive Atlas!) ---
    for i in range(4):
        ring(f'Baffle flute 0{i+1}', X, 0, 0, 14.70, 13.85 + i * 0.08, -57.10 + i * 0.52, -56.82 + i * 0.52, black, 0.04 if high else -1, N_MED, slot=1)
    ring('Lens O-ring', X, 0, 0, 14.55, 13.35, -55.05, -53.85, seal, 0.08 if high else -1, N_MED, slot=1)
    ring('Lens retainer', X, 0, 0, 13.90, 13.25, -55.35, -54.75, silver, 0.04 if high else -1, N_MED, slot=1)

    refl_pts = []
    r_base, r_rim = 3.65, 13.55
    x_base, x_rim = -36.40, -53.95
    N_steps = 28 if high else 14
    for i in range(N_steps + 1):
        t = 1.0 - i / N_steps
        x_pos = x_base + (x_rim - x_base) * t
        r_pos = r_base + (r_rim - r_base) * (t ** 0.56)
        refl_pts.append((x_pos, r_pos))
    refl_pts.extend([(-35.40, 4.10), (-35.40, 14.20), (-53.95, 14.20)])
    turn('Deep parabolic reflector  /  Al mirror', X, 0, 0, refl_pts, mirror, N_REFL, -1, slot=1)

    disc('Optical floor', X, 0, 0, 14.25, -35.60, -34.20, black, 0.05 if high else -1, N_SML, slot=1)
    ring('LED centering gasket', X, 0, 0, 3.72, 2.38, -36.85, -35.80, cap, 0.08 if high else -1, 64 if high else 32, slot=1)
    slab('LED ceramic MCPCB', X, 0, 0, 4.45, 4.45, 0.45, -36.60, -35.95, ceramic, 0.04 if high else -1, slot=1)
    for sz in (-1, 1):
        slab(f'MCPCB solder pad {sz:+d}', X, 0.0, sz * 1.68, 2.1, 0.52, 0.08, -36.68, -36.52, gold_pad, 0.015 if high else -1, slot=1)
    for sy in (-1, 1):
        for sz in (-1, 1):
            slab(f'LED die {sy:+d}_{sz:+d}', X, sy * 0.68, sz * 0.68, 1.12, 1.12, 0.10, -37.05, -36.56, led_die, 0.03 if high else -1, slot=1)
            if high:
                slab(f'LED hotcore {sy:+d}_{sz:+d}', X, sy * 0.68, sz * 0.68, 0.62, 0.62, 0.06, -37.09, -36.96, led_core, 0.02, slot=1, is_decal=True)

    # --- SLOT 2: AR-Coated Crystal Lens & LED Dome (Dedicated Transparent Glass Slot!) ---
    dome_r = [0.12, 0.45, 0.85, 1.25, 1.58, 1.85] if high else [0.18, 0.72, 1.32, 1.85]
    dome = sweep('LED silicone primary dome', X, [
        (-37.08 - 0.55 * (1.0 - (r / 1.85) ** 2), circle(0, 0, r, 64 if high else 28))
        for r in dome_r
    ] + [(-36.62, circle(0, 0, 1.85, 64 if high else 28))], lens_mat, -1, smooth_cyl=True, slot=2)
    dome['lens_disc'] = 1

    lens_r = [0.25, 1.5, 3.2, 5.2, 7.2, 9.2, 11.2, 12.6, 13.45] if high else [0.45, 3.2, 6.8, 10.4, 12.5, 13.45]
    glass_win = sweep('AR coated optical crystal lens', X, [
        (-54.85 - 0.55 * (1.0 - (r / 13.45) ** 2), circle(0, 0, r, N_LENS))
        for r in lens_r
    ] + [(-54.05, circle(0, 0, 13.45, N_LENS))], lens_mat, -1, smooth_cyl=True, slot=2)
    glass_win['lens_disc'] = 1

    # ------------------------------------------------------------------
    # 03 | CNC Finned Heatsink Collar (Slot 0)
    # ------------------------------------------------------------------
    section('03   |   CNC finned heatsink neck')
    disc('Heatsink core', X, 0, 0, 12.85, -32.2, -10.5, cap, 0.08 if high else -1, N_MED, slot=0)
    ring('Head-neck seal', X, 0, 0, 15.10, 12.60, -31.85, -31.10, seal, 0.06 if high else -1, N_MED, slot=0)

    fin_x0, fin_pitch = -30.15, 2.95
    for i in range(6):
        fx = fin_x0 + i * fin_pitch
        fr = 15.65 - i * 0.22
        fin = turn(f'Cooling fin  /  0{i+1}', X, 0, 0, [
            (fx - 0.82, 12.75), (fx - 0.72, fr - 0.18), (fx - 0.52, fr),
            (fx + 0.52, fr), (fx + 0.72, fr - 0.18), (fx + 0.82, 12.75),
        ], body, N_MED, -1, slot=0)
        del fin['turn_meta']
        for s in (-1, 1):
            subtract(fin, slab('Fin relief', Y, fx, 0.0, 3.0, 22.0, 0.5, s * 14.45, s * 18.0, None, -1))
        finish(fin, 0.06 if high else -1, 2, 24)

    turn('Heatsink transition collar', X, 0, 0, [
        (-13.40, 12.70), (-13.10, 14.25), (-11.75, 14.25), (-11.40, 13.20), (-11.40, 12.50),
    ], steel, N_MED, 0.05 if high else -1, slot=0)

    # ------------------------------------------------------------------
    # 04 | 18650 Battery Tube, Armored Shroud, Ceramic Nameplate & Top Switch (Slot 0)
    # ------------------------------------------------------------------
    c04 = section('04   |   Battery tube & armored ID shroud')
    disc('18650 battery tube', X, 0, 0, 12.85, -11.8, 36.8, body, 0.08 if high else -1, N_MED, slot=0)

    jacket = sweep('Armored mid-body shroud', X, [
        (-11.40, octagon(0, 0, 26.8, 26.6, 5.4)),
        (-9.20,  octagon(0, 0, 28.4, 27.6, 5.5)),
        (33.20,  octagon(0, 0, 28.4, 27.6, 5.5)),
        (35.80,  octagon(0, 0, 26.6, 26.2, 5.3)),
    ], body, slot=0)

    id_field = [
        (-5.80, -6.15), (19.60, -6.15), (24.40, -1.35), (24.40, 4.95),
        (23.15, 6.20), (-1.40, 6.20), (-6.80, 0.80), (-6.80, -5.15),
    ]
    for side in (-1, 1):
        S = lambda d: side * d
        subtract(jacket, extr('ID pocket', Y, id_field, S(13.35), S(16.5), None))
        extr(f'ID seam {side:+d}', Y, inset(id_field, 8.8, 0.0, 0.992), S(13.28), S(13.44), seal, 0.028 if high else -1, slot=0)
        extr(f'ID ceramic field {side:+d}', Y, inset(id_field, 8.8, 0.0, 0.946), S(13.36), S(13.84), plate, 0.11, slot=0)
        for j in range(3):
            xx = 26.4 + j * 2.25
            sl = [(xx + u + 0.36 * v, v) for u, v in rounded(0, 0, 1.15, 10.6, 0.50, R_SEG)]
            subtract(jacket, extr('Rear grip slot', Y, sl, S(13.25), S(16.5), None))
            extr(f'Grip floor {side:+d}_{j}', Y, inset(sl, xx, 0.0, 0.96), S(13.20), S(13.32), cap, 0.018 if high else -1, slot=0)
        for j in range(2):
            xx = -9.65 + j * 1.48
            sl = rotated(rounded(0, 0, 3.4, 0.72, 0.34, R_SEG), xx, -5.25, -pi / 4)
            subtract(jacket, extr('Front grip slot', Y, sl, S(13.55), S(16.5), None))
            extr(f'Front floor {side:+d}_{j}', Y, inset(sl, xx, -5.25, 0.94), S(13.50), S(13.62), cap, 0.018 if high else -1, slot=0)
        if high:
            slab('Status bar', Y, -4.2, 7.65, 2.8, 0.55, 0.12, S(14.16), S(14.25), cyan_ink, 0.015, slot=0, is_decal=True)
            slab('Status bar aft', Y, 24.0, 7.65, 1.8, 0.55, 0.12, S(14.16), S(14.25), cyan_ink, 0.015, slot=0, is_decal=True)

    top_slot = octagon(10.5, 0.0, 26.5, 12.6, 2.5)
    subtract(jacket, extr('Top switch bay', Z, top_slot, 12.90, 16.0, None))
    finish(jacket, 0.22, B_SEG, 24)

    # Top tactile momentary switch + TRUE 3D rounded-racetrack EPDM rubber traction ribs (RL-01 R3 standard!)
    slab('Switch bed', Z, 10.5, 0.0, 26.3, 12.4, 2.45, 12.82, 13.15, seal, 0.05 if high else -1, slot=0)
    slab('Switch metal bezel', Z, 10.5, 0.0, 25.4, 11.6, 2.30, 13.05, 14.08, steel, 0.16 if high else 0.12, slot=0)
    slab('Switch inner gasket', Z, 10.5, 0.0, 24.4, 10.7, 2.05, 13.90, 14.32, seal, 0.12 if high else -1, slot=0)
    slab('Switch rubber pad', Z, 10.5, 0.0, 23.0, 9.5, 1.90, 14.12, 14.88, rubber, 0.25 if high else 0.18, slot=0)

    def make_ridge(label, ax, base_d, center, length, width, height_mm, target_c):
        k = 10 if high else 4
        stations = [(-.10, 1.0), (.045, .99), (.45, .885), (.72, .79), (.91, .62), (.98, .43), (1.0, .27)]
        if not high:
            stations = [stations[i] for i in (0, 2, 3, 4, 6)]
        vv = []; half = max(0.05, (length - width) / 2.0)
        for frac, r in stations:
            for sign in (1, -1):
                for i in range(k + 1):
                    a = i * pi / k
                    uv = (center + sign * width * 0.5 * r * cos(a), sign * (half + width * 0.5 * r * sin(a)))
                    vv.append(xyz(ax, base_d + frac * height_mm, *uv))
        ob = solid_rings(label, target_c, vv, len(stations), 2 * (k + 1), [rib_mat] * (len(stations) + 1), True, slot=0)
        ob['lathe'] = [-2.0, float(2 * (k + 1)), float(half), float(width), float(height_mm)]
        return ob

    for s in (-1, 1):
        for j in range(3):
            make_ridge(f'Top pad rib {s:+d}_{j}', Z, 14.88, 10.5 + s * (5.2 + j * 1.75), 7.4 - j * 0.65, 0.96, 0.58, c04)

    if high:
        line(Z, [(10.5 + 1.85 * cos(radians(a)), 1.85 * sin(radians(a))) for a in range(130, 412, 8)], 14.86, 14.92, smoke, 0.26, slot=0, is_decal=True)
        extr('Top icon stem', Z, rounded(10.5, 1.48, 0.34, 2.25, 0.15, 3), 14.86, 14.93, smoke, 0.015, slot=0, is_decal=True)
        stencil_mark('FL-01', (7.6, -13.855, 2.05), 4.45, ink, total_width=15.6, slot=0)
        stencil_mark('1200 LM / 5500K', (7.6, -13.855, -2.75), 1.35, smoke, tracking=0.24, slot=0)
        line(Y, [(-1.8, -1.05), (17.2, -1.05)], -13.848, -13.864, smoke, 0.09, slot=0, is_decal=True)
        for i in range(3):
            xx = -5.65 + i * 1.28
            extr('ID  /  strike', Y, [(xx, -3.95), (xx + 0.80, -3.95), (xx + 1.98, -1.38), (xx + 1.18, -1.38)],
                 -13.862, -13.838, cyan_ink if i == 0 else ink, slot=0, is_decal=True)
        for u in range(11):
            for v in range(11):
                if u == 0 or v == 0 or (v == 10 and u % 2 == 0) or (u == 10 and v % 2 == 0) or (0 < u < 10 and 0 < v < 10 and ((u * 193 + v * 997 + u * v * 53) % 79) < 39):
                    extr('Matrix', Y, [(18.2 + 0.30 * u + a, 1.05 + 0.30 * v + b) for a, b in [(0, 0), (0.29, 0), (0.29, 0.29), (0, 0.29)]],
                         -13.858, -13.842, smoke, slot=0, is_decal=True)
        stencil_mark('F020', (19.85, -13.855, -0.22), 1.02, smoke, total_width=3.30, slot=0)
        stencil_mark('FL-01 / TACTICAL', (8.8, 13.855, 1.55), 1.85, smoke, tracking=0.22, other=True, slot=0)
        stencil_mark('CS 020 • IPX8', (8.8, 13.855, -2.05), 1.28, smoke, tracking=0.24, other=True, slot=0)

    # ------------------------------------------------------------------
    # 05 | Shrouded Tactical Tailcap & 9-Rib Plunger (Slot 0)
    # ------------------------------------------------------------------
    c05 = section('05   |   Shrouded tailcap & tactical switch')
    ring('Tail O-ring seal', X, 0, 0, 13.05, 11.40, 35.60, 36.45, seal, 0.08 if high else -1, N_MED, slot=0)
    disc('Tailcap base collar', X, 0, 0, 13.45, 36.35, 38.45, cap, 0.16 if high else -1, N_MED, slot=0)
    ridged('Tailcap knurl  /  56 flutes', X, 0, 0, 13.95, 0.45, 38.20, 44.80, 56, body, 0.06 if high else -1, slot=0)
    turn('Tailcap step  /  titanium', X, 0, 0, [
        (44.60, 13.65), (45.80, 13.65), (46.45, 12.95), (46.45, 10.60), (44.60, 10.60),
    ], steel, N_MED, 0.06 if high else -1, slot=0)
    ring('Tailcap cyan accent', X, 0, 0, 13.32, 12.88, 45.60, 46.22, accent, 0.03 if high else -1, N_MED, slot=0)

    shroud = turn('Tailcap shroud  /  anti-AD guard', X, 0, 0, [
        (46.20, 12.85), (56.80, 12.65), (57.75, 11.70), (57.75, 9.65), (56.90, 9.15), (46.20, 9.15),
    ], cap, 144 if high else 56, -1, slot=0)
    del shroud['turn_meta']
    for side in (-1, 1):
        cut_u = rounded(54.8, 0.0, 10.8, 12.6, 3.6, 6 if high else 3)
        subtract(shroud, extr('Thumb cutout', Y, cut_u, side * 6.5, side * 16.0, None))
    lanyard_cut = rounded(51.8, 0.0, 5.2, 1.9, 0.85, 4 if high else 2)
    subtract(shroud, extr('Lanyard slot', Z, lanyard_cut, 8.2, 14.5, None))
    finish(shroud, 0.18 if high else 0.14, 3 if high else 1, 24)

    disc('Switch inner housing', X, 0, 0, 9.25, 45.80, 53.60, seal, 0.12 if high else -1, N_SML, slot=0)
    ring('Switch steel bezel', X, 0, 0, 9.18, 7.95, 53.20, 54.40, steel, 0.08 if high else -1, N_SML, slot=0)
    disc('Tail plunger  /  body', X, 0, 0, 8.15, 53.40, 59.35, rubber, 0.65 if high else 0.45, N_SML, slot=0)
    for i in range(-4, 5):
        u = i * 1.38
        span = 2.0 * sqrt(max(1.5, 42.0 - u * u))
        make_ridge(f'Tail grip rib {i:+d}', X, 59.35, u, span, 0.88, 0.62, c05)

    # ------------------------------------------------------------------
    # 06 | SYMMETRICAL Integral Direct-Lock Picatinny Rail Clamp (Y_RAIL = 0.0, Slot 0)
    #      Clean universal fit across ALL 20 weapons / 49 rail seats!
    # ------------------------------------------------------------------
    c06 = section('06   |   Integral direct-lock rail clamp')
    Y_RAIL = 0.0
    slab('Saddle reveal  /  seal', Z, 3.8, Y_RAIL, 36.8, 17.6, 2.0, -14.85, -13.10, seal, 0.14 if high else -1, slot=0)
    slab('Saddle carrier  /  bridge', Z, 3.6, Y_RAIL, 37.6, 19.2, 2.3, -16.85, -14.55, cap, 0.24 if high else 0.16, slot=0)

    bracket_side = [
        (-16.2, -16.40), (22.6, -16.40), (21.4, -18.75), (18.2, -22.20),
        (-14.6, -22.20), (-16.2, -18.85),
    ]
    extr('Rail bracket  /  core', Y, bracket_side, Y_RAIL - 8.45, Y_RAIL + 8.45, body, 0.28 if high else 0.20, slot=0)
    slab('Picatinny recoil lug', Z, 1.7, Y_RAIL, 9.2, 13.0, 0.8, -23.55, -21.90, cap, 0.12 if high else -1, slot=0)

    for sign in (-1, 1):
        sd = lambda d: Y_RAIL + sign * d
        jaw_side = [
            (-15.6, -19.20), (19.6, -19.20), (19.6, -21.95), (17.2, -23.92),
            (-14.2, -23.92), (-15.6, -21.95),
        ]
        extr('Clamp jaw  /  ' + ('port' if sign < 0 else 'starboard'), Y, jaw_side, sd(6.45), sd(9.25), cap, 0.20 if high else 0.14, slot=0)
        if high:
            line(Y, [(-14.8, -20.55), (18.6, -20.55)], sd(9.22), sd(9.30), seal, 0.36, slot=0, is_decal=True)
        for bx in (-9.6, 13.0):
            disc(f'Clamp thrust washer {sign:+d}_{bx:+.0f}', Y, bx, -21.25, 2.95, sd(8.92), sd(9.72), body, 0.10 if high else -1, 64 if high else 32, slot=0)
            ring(f'Clamp turned bezel {sign:+d}_{bx:+.0f}', Y, bx, -21.25, 2.72, 2.15, sd(9.64), sd(9.84), steel, 0.04 if high else -1, 64 if high else 32, slot=0)
        slab(f'Clamp relief recess {sign:+d}', Y, 1.7, -21.65, 13.4, 2.05, 0.65, sd(9.18), sd(9.34), plate, 0.05 if high else -1, slot=0)
        if high:
            for k in range(3):
                kx = -0.35 + k * 1.45
                extr('Clamp micro-stripe', Y, [(kx, -22.25), (kx + 0.52, -22.25), (kx + 1.05, -21.05), (kx + 0.53, -21.05)],
                     sd(9.32), sd(9.46), cyan_ink if k == 0 else silver, 0.015, slot=0, is_decal=True)

    if high:
        stencil_mark('•020/A•', (1.7, Y_RAIL - 8.50, -17.95), 1.28, smoke, total_width=14.6, slot=0)

    # ------------------------------------------------------------------
    # True 3D Recessed Torx Fasteners + Genuine Counterbore Cuts (18 fasteners!)
    # Exact RL-01 R3 / BL-01 R2 12-station recessed hex-lobe drive geometry
    # ------------------------------------------------------------------
    holes = defaultdict(list)
    def fastener(label, ax, u, v, surf_d, sg, r, phase, target_c, hosts):
        n = 72 if high else (36 if r > 1.8 else 24)
        rows = [
            (1.025, -.79, 0), (1.020, -.046, 0), (.985, .009, 0),
            (.892, -.086, 0), (.881, -.41, 0), (.802, -.41, 0),
            (.799, -.274, 0), (.726, -.205, 0), (.442, -.205, .067),
            (.375, -.272, .067), (.365, -.619, .065), (.312, -.674, .056),
        ]
        shift = phase / 6.0
        vv = []
        for rad_f, h_f, wave in rows:
            for j in range(n):
                a = tau * j / n
                rho = r * (rad_f + wave * (cos(6 * a) + 0.115 * cos(12 * a)))
                vv.append(xyz(ax, surf_d + sg * h_f * r, u + rho * cos(a + shift), v + rho * sin(a + shift)))
        seq = [2, 4, 4, 2, 8, 2, 4, 4, 4, 2, 2, 8, 8]
        ob = solid_rings(label, target_c, vv, len(rows), n, [MATS_BY_ID[i] for i in seq], False, slot=0)
        ob['lathe'] = [-1.0, float(n), float(r), float(sg), float(ax)]
        for hname in hosts:
            holes[hname].append((ax, u, v, surf_d, sg, r))
        return ob

    # 6 side armor Torx T10 screws
    for side in (-1, 1):
        for idx, (x, z) in enumerate(((-8.6, 5.6), (29.8, 6.1), (29.8, -6.1))):
            fastener(f'Recessed socket side {side:+d}_{idx}', Y, x, z, side * 14.20, side, 1.24, x, c04, ['Armored mid-body shroud'])
    # 4 top switch Torx T8 screws
    for dx in (-11.2, 11.2):
        for dy in (-7.2, 7.2):
            fastener(f'Recessed socket top {dx:+.0f}_{dy:+.0f}', Z, 10.5 + dx, dy, 13.80, 1, 0.88, dx * dy, c04, ['Armored mid-body shroud'])
    # 4 rear shoulder Torx T8 screws
    for yy in (-8.45, 8.45):
        for zz in (-8.25, 8.25):
            fastener(f'Recessed socket rear {yy:+.0f}_{zz:+.0f}', X, yy, zz, 35.80, 1, 0.96, yy + zz, c05, ['Armored mid-body shroud'])
    # 4 heavy rail clamp Torx T20 cross-bolts
    for sign in (-1, 1):
        sd = lambda d: Y_RAIL + sign * d
        jaw_name = 'Clamp jaw  /  ' + ('port' if sign < 0 else 'starboard')
        for bx in (-9.6, 13.0):
            wname = f'Clamp thrust washer {sign:+d}_{bx:+.0f}'
            fastener(f'Recessed socket clamp {sign:+d}_{bx:+.0f}', Y, bx, -21.25, sd(9.82), sign, 2.08, bx, c06,
                     [jaw_name, wname, 'Rail bracket  /  core'])

    # Apply host modifiers then cut crisp recessed counterbores into every host solid
    bpy.context.view_layer.update()
    for hname, cuts in holes.items():
        if hname not in bpy.data.objects:
            continue
        o = bpy.data.objects[hname]
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        n = 48 if high else 20
        verts, faces = [], []
        for ax, u, v, d_s, sg, r in cuts:
            b0 = len(verts)
            for h_f in (-0.84, 0.46):
                for j in range(n):
                    a = tau * j / n
                    verts.append(xyz(ax, d_s + sg * h_f * r, u + r * 0.996 * cos(a), v + r * 0.996 * sin(a)))
            faces.extend((b0 + j, b0 + (j + 1) % n, b0 + (j + 1) % n + n, b0 + j + n) for j in range(n))
            faces.extend((list(range(b0 + n - 1, b0 - 1, -1)), list(range(b0 + n, b0 + n * 2))))
        me = bpy.data.meshes.new('Counterbore_cutters')
        me.from_pydata(verts, [], faces); me.update()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); bm.to_mesh(me); bm.free()
        tool = bpy.data.objects.new('Counterbores', me)
        o.users_collection[0].objects.link(tool)
        bm_mod = o.modifiers.new('Counterbores', 'BOOLEAN'); bm_mod.solver = 'EXACT'; bm_mod.operation = 'DIFFERENCE'; bm_mod.object = tool
        bpy.ops.object.modifier_apply(modifier=bm_mod.name)
        bpy.data.objects.remove(tool, do_unlink=True)
        bpy.data.meshes.remove(me)
        if not high:
            # Clean tiny coplanar slivers left by boolean on flat faces without touching beveled borders
            bm = bmesh.new(); bm.from_mesh(o.data)
            bmesh.ops.dissolve_limit(bm, angle_limit=radians(0.02), verts=list(bm.verts), edges=list(bm.edges), delimit={'NORMAL', 'MATERIAL'})
            bm.to_mesh(o.data); bm.free(); o.data.update()

    # Convert all CURVE lettering objects to self-contained meshes
    for ob in list(scene.objects):
        if ob.type == 'CURVE':
            bpy.ops.object.select_all(action='DESELECT')
            bpy.context.view_layer.objects.active = ob
            ob.select_set(True)
            bpy.ops.object.convert(target='MESH')
            ob.select_set(False)

    # Apply remaining modifiers on low-poly meshes cleanly? No, evaluated_depsgraph extracts them cleanly AND preserves custom normals!
    # For low-poly, set crisp auto-angle smoothing on planar parts so split normals are spotless
    if not high:
        for ob in list(scene.objects):
            if ob.type == 'MESH' and not ob.get('lathe'):
                bm = bmesh.new(); bm.from_mesh(ob.data)
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                for f in bm.faces:
                    f.smooth = True
                for e in bm.edges:
                    e.smooth = e.is_manifold and e.calc_face_angle(0) < radians(30)
                bm.to_mesh(ob.data); bm.free(); ob.data.update()

def extract_all(tag_name):
    deps = bpy.context.evaluated_depsgraph_get()
    P_list, F_list, N_list, M_list, I_list, S_list = [], [], [], [], [], []
    meta = []
    v_off = 0
    objs = sorted([o for o in scene.objects if o.type == 'MESH'], key=lambda o: (o.users_collection[0].name, o.name))
    for o in objs:
        ev = o.evaluated_get(deps)
        me = ev.to_mesh()
        me.transform(o.matrix_world)
        me.calc_loop_triangles()
        nv = len(me.vertices)
        nt = len(me.loop_triangles)
        if nt == 0:
            ev.to_mesh_clear()
            continue
        pts = np.empty(nv * 3, 'f'); me.vertices.foreach_get('co', pts); pts = pts.reshape(-1, 3)
        tris = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('vertices', tris); tris = tris.reshape(-1, 3)
        lids = np.empty(nt * 3, 'i'); me.loop_triangles.foreach_get('loops', lids); lids = lids.reshape(-1, 3)
        cn = np.empty(len(me.loops) * 3, 'f'); me.corner_normals.foreach_get('vector', cn); cn = cn.reshape(-1, 3)
        tn = cn[lids]
        # Per-triangle material ID from leading 2-digit material name
        mat_ids = []
        for mat in me.materials:
            mat_ids.append(int(mat.name[:2]) if (mat and mat.name[:2].isdigit()) else 1)
        if not mat_ids:
            mat_ids = [1]
        p_idx = np.empty(nt, 'i'); me.loop_triangles.foreach_get('material_index', p_idx)
        m_arr = np.array([mat_ids[min(k, len(mat_ids) - 1)] for k in p_idx], dtype=np.uint8)

        oid = len(meta)
        cat = int(o.users_collection[0].name[:2]) if o.users_collection[0].name[:2].isdigit() else 2
        slot = int(o.get('slot', 0))
        is_dec = int(o.get('decal', 0))
        info_rec = {
            'name': o.name,
            'cat': cat,
            'slot': slot,
            'decal': is_dec,
            'lathe': list(o['lathe']) if 'lathe' in o else None,
            'turn': list(o['turn_meta']) if 'turn_meta' in o else None,
            'knurl': list(o['knurl_meta']) if 'knurl_meta' in o else None,
            'cyl': list(o['cyl_meta']) if 'cyl_meta' in o else None,
            'lens_disc': int(o.get('lens_disc', 0)),
            'cyl_bezel': int(o.get('cyl_bezel', 0)),
            'tris': int(nt),
        }
        meta.append(info_rec)
        P_list.append(pts)
        F_list.append(tris + v_off)
        N_list.append(tn)
        M_list.append(m_arr)
        I_list.append(np.full(nt, oid, dtype=np.int32))
        S_list.append(np.full(nt, slot, dtype=np.uint8))
        v_off += nv
        ev.to_mesh_clear()

    P = np.vstack(P_list).astype('float32')
    F = np.vstack(F_list).astype('int32')
    N = np.vstack(N_list).astype('float32')
    M = np.concatenate(M_list)
    I = np.concatenate(I_list)
    S = np.concatenate(S_list)
    np.savez(work / f'{tag_name}.npz', p=P, f=F, n=N, m=M, i=I, s=S)
    (work / f'{tag_name}.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    counts = {s: int((S == s).sum()) for s in (0, 1, 2)}
    print(f'[{tag_name.upper()}] objects={len(meta)} total_tris={len(F)} per_slot={counts}', flush=True)

# 1) Build & save High-Poly editable Blender master (FL01_High.blend) + dump high.npz
build_fl01(high=True)
scene['Artwork'] = 'FL-01 Model R2 | Canonical High-Poly Editable Source (Symmetrical Rail Clamp, Industrial Cut-Stencil)'
scene['Status'] = 'Blender High-Poly Source. No UE import.'
bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'FL01_High.blend'), relative_remap=False, compress=True)
extract_all('high')

# 2) Build & dump performance-tuned Game Low-Poly (LOD0 base)
build_fl01(high=False)
extract_all('low')
print('FL01_HIGH_LOW_DONE', flush=True)
