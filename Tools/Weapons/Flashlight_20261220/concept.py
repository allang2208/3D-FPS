"""FL-01 | Tactical Weapon Flashlight. Native, editable mm concept.
Matches RL-01 / BL-01 industrial family language while retaining M4-flashlight-1 optical axis & bearing face.
No game asset replacements or UE changes.
Run in Blender 5.1 background with:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/Flashlight_20261220/concept.py -- <art-source-dir> <work-dir> [view ...]
"""
import bpy, bmesh, math, sys, json, os
from math import sin, cos, pi, tau, radians
from pathlib import Path
from mathutils import Matrix, Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from industrial_font import layout_word

root = Path(__file__).resolve().parents[3]
args = sys.argv[sys.argv.index('--') + 1:]
src, work = Path(args[0]).resolve(), Path(args[1]).resolve()
requested_views = args[2:]
src.mkdir(parents=True, exist_ok=True)
work.mkdir(parents=True, exist_ok=True)

ref = root / 'SourceAssets/DualTactical20261008/FitReview/Repaired'
profile = json.loads((ref / 'manifest.json').read_text(encoding='utf-8'))['M4-flashlight-1']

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

def link(o):
    coll.objects.link(o)
    return o

def surface(name, rgb, metal, rough, grain=0.0, pitch=12.0, emit=None, coat=0.0, trans=0.0, ior=1.52):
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
    if trans > 0.0:
        p.inputs['Transmission Weight'].default_value = trans
        p.inputs['IOR'].default_value = ior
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

# Material palette — cohesive FPSGAME hard-surface tactical family (Graphite + Titanium Steel + Tactical Cyan Index + Mirror Reflector + 5500K LED)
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

# AR-coated crystal glass lens (real transmissive glass with subtle sky-cyan dielectric AR sheen!)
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
l_map.inputs['From Min'].default_value = 0.0
l_map.inputs['From Max'].default_value = 1.0
l_map.inputs['To Min'].default_value = 0.04
l_map.inputs['To Max'].default_value = 0.28
lt.links.new(l_lw.outputs['Facing'], l_map.inputs['Value'])
lt.links.new(l_map.outputs[0], l_mix.inputs['Fac'])
lt.links.new(l_trn.outputs[0], l_mix.inputs[1])
lt.links.new(l_gls.outputs[0], l_mix.inputs[2])
lt.links.new(l_mix.outputs[0], l_out.inputs['Surface'])

X, Y, Z = 0, 1, 2

def xyz(axis, d, u, v):
    return ((d, u, v), (u, d, v), (u, v, d))[axis]

def mesh(name, verts, faces, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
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

def sweep(name, axis, stations, mat, b=-1, smooth_cyl=False):
    verts, faces = [], []
    n = len(stations[0][1])
    for i, (d, profile2) in enumerate(stations):
        verts.extend(xyz(axis, d, u, v) for u, v in profile2)
        if i:
            a = (i - 1) * n
            faces.extend((a + j, a + (j + 1) % n, a + n + (j + 1) % n, a + n + j) for j in range(n))
    end = len(verts) - n
    faces.extend([list(range(n - 1, -1, -1)), list(range(end, end + n))])
    o = mesh(name, verts, faces, mat)
    if smooth_cyl:
        for f in o.data.polygons:
            f.use_smooth = True
        bm = bmesh.new(); bm.from_mesh(o.data)
        for e in bm.edges:
            if e.calc_face_angle(0) > radians(26):
                e.smooth = False
        bm.to_mesh(o.data); bm.free()
    return finish(o, b)

def extr(name, ax, contour, d, e, mat, b=-1):
    return sweep(name, ax, [(d, contour), (e, contour)], mat, b)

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

def disc(name, ax, u, v, r, d, e, mat, b=0.06, n=96):
    return sweep(name, ax, [(d, circle(u, v, r, n)), (e, circle(u, v, r, n))], mat, b, smooth_cyl=True)

def slab(name, ax, x, y, w, h, c, d, e, mat, b=0.06):
    return extr(name, ax, octagon(x, y, w, h, c), d, e, mat, b)

def soft(name, ax, x, y, w, h, r, d, e, mat, b=0.045):
    return extr(name, ax, rounded(x, y, w, h, r), d, e, mat, b)

def rotated(points, x, y, a):
    return [(x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a)) for u, v in points]

def inset(P, x, y, k):
    return [(x + (a - x) * k, y + (b - y) * k) for a, b in P]

def turn(name, ax, u, v, profile3, mat, n=144, b=-1):
    verts, faces = [], []
    for d, r in profile3:
        verts.extend(xyz(ax, d, a, c) for a, c in circle(u, v, r, n))
    for i in range(len(profile3)):
        a = i * n; w = (i + 1) % len(profile3) * n
        faces.extend((a + j, a + (j + 1) % n, w + (j + 1) % n, w + j) for j in range(n))
    o = mesh(name, verts, faces, mat)
    for f in o.data.polygons:
        f.use_smooth = True
    bm = bmesh.new(); bm.from_mesh(o.data)
    for e in bm.edges:
        if e.calc_face_angle(0) > radians(26):
            e.smooth = False
    bm.to_mesh(o.data); bm.free()
    return finish(o, b)

def ring(name, ax, u, v, r, s, d, e, mat, b=0.044, n=128):
    return turn(name, ax, u, v, [(d, r), (e, r), (e, s), (d, s)], mat, n, b)

def ridged(name, ax, u, v, r, depth, d, e, count, mat, b=0.05):
    pts = []
    for i in range(count):
        for f, h in ((0.0, -depth), (0.18, 0.0), (0.64, 0.0), (0.82, -depth)):
            a = tau * (i + f) / count
            pts.append((u + (r + h) * cos(a), v + (r + h) * sin(a)))
    return extr(name, ax, pts, d, e, mat, b)

def ridged_ring(name, ax, u, v, r_out, r_in, depth, d, e, count, mat, b=0.05):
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
    o = mesh(name, verts, faces, mat)
    return finish(o, b)

def line(ax, points, d, e, mat, w=0.11):
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        a = math.atan2(y1 - y0, x1 - x0)
        l = math.hypot(x1 - x0, y1 - y0)
        extr('Print', ax, rotated(rounded(0, 0, l + w, w, 0.46 * w, 3), (x0 + x1) / 2, (y0 + y1) / 2, a), d, e, mat)

def screw(ax, u, v, d, sign, r=1.45, face=steel, orient=0.0):
    at = lambda t: d + sign * t * r
    disc('Bore', ax, u, v, r * 1.10, at(-0.12), at(0.032), black, 0.013, 48)
    ring('Countersink', ax, u, v, r * 1.12, r * 0.90, at(0.012), at(0.088), cap, 0.025, 64)
    F = []
    for i in range(60):
        a = tau * i / 60
        s = r * (0.397 + 0.068 * cos(6 * a + orient) + 0.012 * cos(12 * a + 2 * orient))
        F.append((u + s * cos(a), v + s * sin(a)))
    crown = circle(u, v, r * 0.865, 60)
    bevel = circle(u, v, r * 0.76, 60)
    loops = [(at(0.04), crown), (at(0.133), crown), (at(0.215), bevel), (at(0.215), F), (at(0.058), F)]
    verts = [xyz(ax, depth, *pt) for depth, pts in loops for pt in pts]
    fcs = [(j + k * 60, (j + 1) % 60 + k * 60, (j + 1) % 60 + (k + 1) * 60, j + (k + 1) * 60) for k in range(4) for j in range(60)]
    fcs.extend([list(range(59, -1, -1)), list(range(240, 300))])
    head = mesh('Six lobe  /  captive', verts, fcs, face)
    head.data.materials.append(black)
    for p in list(head.data.polygons)[180:240] + [head.data.polygons[-1]]:
        p.material_index = 1
    finish(head, 0.016, 2)

def stencil_mark(word, loc, height, mat=ink, tracking=0.24, total_width=None, other=False):
    cv = bpy.data.curves.new('Stencil • ' + word, 'CURVE')
    cv.dimensions = '2D'; cv.fill_mode = 'BOTH'; cv.extrude = 0.003
    for poly in layout_word(word, height, tracking=tracking, total_width=total_width):
        sp = cv.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for p, (xx, zz) in zip(sp.points, poly):
            p.co = (xx, zz, 0.0, 1.0)
        sp.use_cyclic_u = True
    cv.materials.append(mat)
    ob = link(bpy.data.objects.new('Etch • ' + word, cv))
    ob.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(pi if other else 0.0, 4, 'Z') @ Matrix.Rotation(pi / 2, 4, 'X')
    ob['typeface'] = 'FPSGAME BL-01 B / RL-01 R5 custom cut stencil'
    return ob

# ==============================================================================
# 00 | Legacy M4-flashlight-1 reference (hidden during FL-01 renders, shown for Comparison)
# ==============================================================================
CX = 60.50
reference = section('00   |   M4 • legacy flashlight reference')
with bpy.data.libraries.load(str(ref / 'M4-flashlight-1.blend'), link=False) as (a, loaded):
    loaded.objects = ['SM_flashlight_1']
old = link(loaded.objects[0])
old.data.transform(Matrix.Translation((-CX, 0.0, 0.0)) @ Matrix.Diagonal((-1000.0, 1000.0, -1000.0, 1.0)))
old.name = 'Original M4 Flashlight   |   neutral finish reference'
srcmat = list(old.data.materials)
seat_i = next(i for i, m in enumerate(srcmat) if m.name.startswith('Tactical_Fitted'))
seat_polys = [p for p in old.data.polygons if p.material_index == seat_i]
seat_ids = sorted({j for p in seat_polys for j in p.vertices})
seat_lookup = {j: i for i, j in enumerate(seat_ids)}
# Keep only the lower rail-contact bearing lands (Z <= -13.5 mm) so the legacy internal stump does not pierce the new tube
low_polys = [p for p in seat_polys if all(old.data.vertices[j].co.z <= -13.5 for j in p.vertices)]
low_ids = sorted({j for p in low_polys for j in p.vertices})
low_lookup = {j: i for i, j in enumerate(low_ids)}
legacy_verts = [tuple(old.data.vertices[j].co) for j in low_ids]
legacy_faces = [[low_lookup[j] for j in p.vertices] for p in low_polys]
for i in range(len(srcmat)):
    old.data.materials[i] = cap if i == seat_i else body
reference.hide_render = True
reference.hide_viewport = True

# ==============================================================================
# 01 | Retained M4 rail bearing lands & optical sockets
# ==============================================================================
section('01   |   M4 • original contact & optical axis')
seat = mesh('M4 01  /  retained bearing lands', legacy_verts, legacy_faces, cap)
for name, x in [('Emitter', -60.50), ('AimGuide', -90.50)]:
    o = link(bpy.data.objects.new(name, None))
    o.location = (x, 0.0, 0.0); o.empty_display_type = 'PLAIN_AXES'; o.empty_display_size = 2.5
    o['reference_cm'] = profile['sockets'][name]
scene['purpose'] = 'Concept R1b • FL-01 Tactical Weapon Light (FPSGAME industrial cut-stencil lettering). M4-flashlight-1 optical axis & contact retained. No UE changes.'
scene['presentation_to_legacy_mm'] = '(-x - 60.50, y, -z)'
scene['source'] = str(ref.relative_to(root)).replace('\\', '/') + '/M4-flashlight-1.blend'

# ==============================================================================
# 02 | Crenellated Strike Bezel, Octagonal Head Crown & True Parabolic Reflector Optics
#      X = -59.5 .. -30.5  (Head max radius = 19.0 mm <= legacy 19.23 mm)
# ==============================================================================
section('02   |   Strike bezel & parabolic LED optics')

# Turned outer bezel ring (titanium-gunmetal satin finish) with 6 shallow tactical crenulations
bezel_prof = [
    (-56.20, 18.25), (-58.60, 18.25), (-59.45, 17.55), (-59.45, 16.05),
    (-58.85, 15.45), (-55.80, 15.45), (-55.80, 16.95), (-56.20, 17.35),
]
bezel = turn('Strike bezel  /  crown', X, 0, 0, bezel_prof, steel, 168, -1)
# Mill 6 shallow tactical crenulation scallops + spill notches around the front bezel
for i in range(6):
    a = i * tau / 6.0 + pi / 6.0
    # Wide scallop cut on front face
    cut_box = extr('Scallop', X, rotated(rounded(16.8, 0.0, 4.8, 6.2, 1.35, 5), 0.0, 0.0, a), -60.5, -57.75, None)
    subtract(bezel, cut_box)
finish(bezel, 0.14, 3, 24)

# Inner anodized ice-cyan optical retaining ring (signature FL-01 visual identifier!)
turn('Optical accent ring  /  cyan', X, 0, 0, [
    (-57.60, 15.62), (-58.28, 15.62), (-58.52, 15.32), (-58.52, 14.52),
    (-58.10, 14.18), (-57.10, 14.18), (-57.10, 15.20),
], accent, 144, 0.045)
# 12 tiny spanner wrench pits on inner bezel shoulder
for i in range(12):
    a = i * tau / 12.0
    extr('Bezel index notch', X, rotated(rounded(15.05, 0.0, 0.48, 0.72, 0.16, 3), 0.0, 0.0, a), -58.55, -58.42, cap, 0.012)

# Stepped outer head housing: front knurled ring (HOLLOW so optics remain open!) + octagonal anti-roll armor crown
ring('Head seal  /  front', X, 0, 0, 17.85, 15.40, -56.45, -55.55, seal, 0.08)
ridged_ring('Head grip ring  /  64 flutes', X, 0, 0, 18.55, 14.70, 0.36, -55.65, -51.40, 64, cap, 0.055)
ring('Head step collar', X, 0, 0, 18.05, 14.60, -51.55, -50.10, steel, 0.09)

# Main octagonal anti-roll lamp head shroud (X = -50.3 .. -31.8)
head_oct = sweep('Lamp head  /  octagonal anti-roll shroud', X, [
    (-50.25, octagon(0, 0, 35.6, 35.6, 8.2)),
    (-48.10, octagon(0, 0, 37.8, 37.8, 8.6)),
    (-34.60, octagon(0, 0, 37.8, 37.8, 8.6)),
    (-31.60, octagon(0, 0, 33.4, 33.4, 7.6)),
], body)
# Bore out the optical chamber cleanly
subtract(head_oct, disc('Chamber bore', X, 0, 0, 14.65, -52.0, -32.2, None, -1, 144))
# Mill 3 crisp side recessed cooling flutes on ±Y flats (shifted forward for clean separation from caution icon & cyan index)
for side in (-1, 1):
    for j in range(3):
        xx = -46.8 + j * 2.65
        flute = rounded(xx, 0.0, 1.38, 11.2, 0.58, 5)
        subtract(head_oct, extr('Head vent', Y, flute, side * 17.65, side * 20.5, None))
        extr('Head vent floor', Y, inset(flute, xx, 0.0, 0.94), side * 17.55, side * 17.78, cap, 0.025)
    # Top & bottom machined relief pockets on head
    for j in range(2):
        xx = -44.2 + j * 4.8
        top_cut = rounded(xx, 0.0, 2.2, 10.6, 0.85, 5)
        subtract(head_oct, extr('Head top vent', Z, top_cut, side * 17.75, side * 20.5, None))
        extr('Head top floor', Z, inset(top_cut, xx, 0.0, 0.94), side * 17.65, side * 17.86, cap, 0.025)
finish(head_oct, 0.24, 4, 22)

# Twin cardinal side accent bars & thermal warning on head rear flat (1.0+ mm clean separation, zero overlap!)
for s in (-1, 1):
    slab('Head index bar', Y, -35.40, 0.0, 0.72, 7.6, 0.20, s * 18.88, s * 19.04, cyan_ink, 0.02)
    def hstroke(pts, m=ink, w=0.14):
        line(Y, pts, s * 18.90, s * 18.96, m, w)
    hstroke([(-39.55, -1.55), (-38.05, 1.45), (-36.55, -1.55), (-39.55, -1.55)], amber_w, 0.19)
    hstroke([(-38.05, 0.48), (-38.05, -0.52)], amber_w, 0.21)
    disc('Caution dot', Y, -38.05, -1.02, 0.13, s * 18.89, s * 18.96, amber_w, 0.01, 20)

# Anti-glare inner baffle ribs + waterproof glass gasket
for i in range(4):
    ring('Baffle flute', X, 0, 0, 14.70, 13.85 + i * 0.08, -57.10 + i * 0.52, -56.82 + i * 0.52, black, 0.04)
ring('Lens O-ring', X, 0, 0, 14.55, 13.35, -55.05, -53.85, seal, 0.08)
ring('Lens retainer', X, 0, 0, 13.90, 13.25, -55.35, -54.75, silver, 0.04)

# TRUE DEEP PARABOLIC MIRROR REFLECTOR (X = -53.9 front rim to X = -36.0 LED base)
# Parabolic profile: r(t) = r_base + (r_rim - r_base) * t^0.56 (authentic deep-throw tactical reflector curve!)
refl_pts = []
r_base, r_rim = 3.65, 13.55
x_base, x_rim = -36.40, -53.95
N_steps = 28
# Inner mirror surface (front to back)
for i in range(N_steps + 1):
    t = 1.0 - i / N_steps
    x_pos = x_base + (x_rim - x_base) * t
    r_pos = r_base + (r_rim - r_base) * (t ** 0.56)
    refl_pts.append((x_pos, r_pos))
# Outer backing wall of reflector cup (solid closed revolution)
refl_pts.extend([(-35.40, 4.10), (-35.40, 14.20), (-53.95, 14.20)])
turn('Deep parabolic reflector  /  Al mirror', X, 0, 0, refl_pts, mirror, 160, -1)

# Closed dark rear housing floor behind reflector
disc('Optical floor', X, 0, 0, 14.25, -35.60, -34.20, black, 0.05)

# EXPOSED QUAD-DIE HIGH-LUMEN TACTICAL SMD LED ASSEMBLY at reflector focus (X = -36.4)
ring('LED centering gasket', X, 0, 0, 3.72, 2.38, -36.85, -35.80, cap, 0.08, 64)
slab('LED ceramic MCPCB', X, 0, 0, 4.45, 4.45, 0.45, -36.60, -35.95, ceramic, 0.04)
# Twin micro gold anode/cathode contact pads on MCPCB
for sz in (-1, 1):
    slab('MCPCB solder pad', X, 0.0, sz * 1.68, 2.1, 0.52, 0.08, -36.68, -36.52, gold_pad, 0.015)
# Quad-die tactical LED emitter (4 distinct phosphor dies separated by crisp dark crosshairs!)
for sy in (-1, 1):
    for sz in (-1, 1):
        slab('LED die  /  5500K', X, sy * 0.68, sz * 0.68, 1.12, 1.12, 0.10, -37.05, -36.56, led_die, 0.03)
        slab('LED hotcore', X, sy * 0.68, sz * 0.68, 0.62, 0.62, 0.06, -37.09, -36.96, led_core, 0.02)
# Fine dome optic over LED die
led_dome = sweep('LED silicone primary dome', X, [
    (-37.08 - 0.55 * (1.0 - (r / 1.85) ** 2), circle(0, 0, r, 64))
    for r in [0.12, 0.45, 0.85, 1.25, 1.58, 1.85]
] + [(-36.62, circle(0, 0, 1.85, 64))], lens_mat, -1, smooth_cyl=True)

# AR-coated crystal front window (slightly convex outer face for realistic studio highlight)
glass_win = sweep('AR coated optical crystal lens', X, [
    (-54.85 - 0.55 * (1.0 - (r / 13.45) ** 2), circle(0, 0, r, 144))
    for r in [0.25, 1.5, 3.2, 5.2, 7.2, 9.2, 11.2, 12.6, 13.45]
] + [(-54.05, circle(0, 0, 13.45, 144))], lens_mat, -1, smooth_cyl=True)

# ==============================================================================
# 03 | CNC Finned Heatsink Collar (X = -31.8 .. -11.8, Ø 31.6 mm)
# ==============================================================================
section('03   |   CNC finned heatsink neck')

# Solid central heatpipe core
disc('Heatsink core', X, 0, 0, 12.85, -32.2, -10.5, cap, 0.08, 128)
# Front neck sealing O-ring
ring('Head-neck seal', X, 0, 0, 15.10, 12.60, -31.85, -31.10, seal, 0.06)

# 6 crisp CNC circumferential cooling fins with top/side flat milled reliefs!
fin_x0 = -30.15
fin_pitch = 2.95
for i in range(6):
    fx = fin_x0 + i * fin_pitch
    # Slightly stepped outer radius taper from head toward battery tube (15.65 -> 14.55)
    fr = 15.65 - i * 0.22
    fin = turn(f'Cooling fin  /  0{i+1}', X, 0, 0, [
        (fx - 0.82, 12.75), (fx - 0.72, fr - 0.18), (fx - 0.52, fr),
        (fx + 0.52, fr), (fx + 0.72, fr - 0.18), (fx + 0.82, 12.75),
    ], body, 128, -1)
    # Mill flat lateral tactical reliefs on ±Y so the fins merge visually with the octagonal side cheeks
    for s in (-1, 1):
        subtract(fin, slab('Fin relief', Y, fx, 0.0, 3.0, 22.0, 0.5, s * 14.45, s * 18.0, None, -1))
    finish(fin, 0.06, 2, 24)

# Narrow gunmetal transition ring between heatsink and main battery tube
turn('Heatsink transition collar', X, 0, 0, [
    (-13.40, 12.70), (-13.10, 14.25), (-11.75, 14.25), (-11.40, 13.20), (-11.40, 12.50),
], steel, 128, 0.05)

# ==============================================================================
# 04 | Main 18650 Battery Tube, Octagonal Armor Shroud & Recessed Nameplate (X = -11.5 .. +36.5)
# ==============================================================================
section('04   |   Battery tube & armored ID shroud')

# Precision 1-inch cylindrical battery tube
tube = disc('18650 battery tube', X, 0, 0, 12.85, -11.8, 36.8, body, 0.08, 128)
# Longitudinal machined anti-slip flutes on upper-rear tube crown
for i in range(-2, 3):
    a = pi * 0.5 + i * radians(14.5)
    # Only on rear exposed section (+16 .. +34) behind top tactile switch
    cy = 12.85 * cos(a); cz = 12.85 * sin(a)
    pass

# Architectural octagonal-chamfered center armor jacket wrapping the battery tube (X = -11.2 .. +35.6)
# Gives FL-01 unmistakable shared manufacturer DNA with RL-01 & BL-01 while keeping the cylindrical scout-light silhouette!
jacket = sweep('Armored mid-body shroud', X, [
    (-11.40, octagon(0, 0, 26.8, 26.6, 5.4)),
    (-9.20,  octagon(0, 0, 28.4, 27.6, 5.5)),
    (33.20,  octagon(0, 0, 28.4, 27.6, 5.5)),
    (35.80,  octagon(0, 0, 26.6, 26.2, 5.3)),
], body)

# Recessed polygonal ID plate pocket on port & starboard sides (matching RL-01's crisp recessed field!)
id_field = [
    (-5.80, -6.15), (19.60, -6.15), (24.40, -1.35), (24.40, 4.95),
    (23.15, 6.20), (-1.40, 6.20), (-6.80, 0.80), (-6.80, -5.15),
]
for side in (-1, 1):
    S = lambda d: side * d
    subtract(jacket, extr('ID pocket', Y, id_field, S(13.35), S(16.5), None))
    extr('ID seam', Y, inset(id_field, 8.8, 0.0, 0.992), S(13.28), S(13.44), seal, 0.028)
    extr('ID ceramic field', Y, inset(id_field, 8.8, 0.0, 0.946), S(13.36), S(13.84), plate, 0.11)
    # 3 crisp diagonal rear grip vents behind the ID field
    for j in range(3):
        xx = 26.4 + j * 2.25
        sl = [(xx + u + 0.36 * v, v) for u, v in rounded(0, 0, 1.15, 10.6, 0.50)]
        subtract(jacket, extr('Rear grip slot', Y, sl, S(13.25), S(16.5), None))
        extr('Grip floor', Y, inset(sl, xx, 0.0, 0.96), S(13.20), S(13.32), cap, 0.018)
    # 2 compact forward relief slots on front lower cheek (strictly forward of ID field!)
    for j in range(2):
        xx = -9.65 + j * 1.48
        sl = rotated(rounded(0, 0, 3.4, 0.72, 0.34), xx, -5.25, -pi / 4)
        subtract(jacket, extr('Front grip slot', Y, sl, S(13.55), S(16.5), None))
        extr('Front floor', Y, inset(sl, xx, -5.25, 0.94), S(13.50), S(13.62), cap, 0.018)
    # Flush Torx T10 captive screws framing the side armor
    for x, z in ((-8.6, 5.6), (29.8, 6.1), (29.8, -6.1)):
        screw(Y, x, z, S(14.18), side, 1.18, steel, x)
    # Cyan status witness bars at top chamfer border
    slab('Status bar', Y, -4.2, 7.65, 2.8, 0.55, 0.12, S(14.16), S(14.25), cyan_ink, 0.015)
    slab('Status bar aft', Y, 24.0, 7.65, 1.8, 0.55, 0.12, S(14.16), S(14.25), cyan_ink, 0.015)

# Recessed top tactical momentary pressure switch bay (ergonomic thumb pad!)
top_slot = octagon(10.5, 0.0, 26.5, 12.6, 2.5)
subtract(jacket, extr('Top switch bay', Z, top_slot, 12.90, 16.0, None))
finish(jacket, 0.22, 4, 24)

# Top tactile momentary switch & mode indicator pad
slab('Switch bed', Z, 10.5, 0.0, 26.3, 12.4, 2.45, 12.82, 13.15, seal, 0.05)
slab('Switch metal bezel', Z, 10.5, 0.0, 25.4, 11.6, 2.30, 13.05, 14.08, steel, 0.16)
slab('Switch inner gasket', Z, 10.5, 0.0, 24.4, 10.7, 2.05, 13.90, 14.32, seal, 0.12)
slab('Switch rubber pad', Z, 10.5, 0.0, 23.0, 9.5, 1.90, 14.12, 14.88, rubber, 0.25)
for s in (-1, 1):
    for j in range(3):
        soft('Top pad rib', Z, 10.5 + s * (5.2 + j * 1.75), 0.0, 0.88, 7.2 - j * 0.65, 0.40, 14.68, 15.26, rubber, 0.18)
# Subtle power/beam icon on top switch center
line(Z, [(10.5 + 1.85 * cos(radians(a)), 1.85 * sin(radians(a))) for a in range(130, 412, 8)], 14.86, 14.92, smoke, 0.26)
soft('Top icon stem', Z, 10.5, 1.48, 0.34, 2.25, 0.15, 14.86, 14.93, smoke, 0.015)
for dx in (-11.2, 11.2):
    for dy in (-7.2, 7.2):
        screw(Z, 10.5 + dx, dy, 13.78, 1, 0.82, steel, dx * dy)

# Crisp laser-etched industrial cut-stencil markings (BL-01 B / RL-01 R5 typeface) on port (-Y) & starboard (+Y) ceramic fields
stencil_mark('FL-01', (7.6, -13.855, 2.05), 4.45, ink, total_width=15.6)
stencil_mark('1200 LM / 5500K', (7.6, -13.855, -2.75), 1.35, smoke, tracking=0.24)
line(Y, [(-1.8, -1.05), (17.2, -1.05)], -13.848, -13.864, smoke, 0.09)
# FPSGAME triple-slash maker's mark (first slash in tactical ice-cyan!)
for i in range(3):
    xx = -5.65 + i * 1.28
    extr('ID  /  strike', Y, [(xx, -3.95), (xx + 0.80, -3.95), (xx + 1.98, -1.38), (xx + 1.18, -1.38)],
         -13.862, -13.838, cyan_ink if i == 0 else ink)
# Abstract DataMatrix mark + batch code
for u in range(11):
    for v in range(11):
        if u == 0 or v == 0 or (v == 10 and u % 2 == 0) or (u == 10 and v % 2 == 0) or (0 < u < 10 and 0 < v < 10 and ((u * 193 + v * 997 + u * v * 53) % 79) < 39):
            extr('Matrix', Y, [(18.2 + 0.30 * u + a, 1.05 + 0.30 * v + b) for a, b in [(0, 0), (0.29, 0), (0.29, 0.29), (0, 0.29)]],
                 -13.858, -13.842, smoke)
stencil_mark('F020', (19.85, -13.855, -0.22), 1.02, smoke, total_width=3.30)

# Starboard (+Y) reverse marking
stencil_mark('FL-01 / TACTICAL', (8.8, 13.855, 1.55), 1.85, smoke, tracking=0.22, other=True)
stencil_mark('CS 020 • IPX8', (8.8, 13.855, -2.05), 1.28, smoke, tracking=0.24, other=True)

# ==============================================================================
# 05 | Shrouded Tactical Tailcap, Knurled Collar, Lockout Index & Micro-Ribbed Clicky Button
#      X = +35.8 .. +60.3 (strictly within legacy 60.54 mm!)
# ==============================================================================
section('05   |   Shrouded tailcap & tactical switch')

# Waterproof rear sealing seam + stepped collar
ring('Tail O-ring seal', X, 0, 0, 13.05, 11.40, 35.60, 36.45, seal, 0.08)
disc('Tailcap base collar', X, 0, 0, 13.45, 36.35, 38.45, cap, 0.16, 128)
# Heavy 56-flute knurled twist-lock collar
ridged('Tailcap knurl  /  56 flutes', X, 0, 0, 13.95, 0.45, 38.20, 44.80, 56, body, 0.06)
# Satin gunmetal transition step + tactical ice-cyan lockout ring
turn('Tailcap step  /  titanium', X, 0, 0, [
    (44.60, 13.65), (45.80, 13.65), (46.45, 12.95), (46.45, 10.60), (44.60, 10.60),
], steel, 128, 0.06)
ring('Tailcap cyan accent', X, 0, 0, 13.32, 12.88, 45.60, 46.22, accent, 0.03)

# Shrouded rear anti-accidental-discharge guard ring with twin thumb cutout windows (port/starboard access!)
shroud = turn('Tailcap shroud  /  anti-AD guard', X, 0, 0, [
    (46.20, 12.85), (56.80, 12.65), (57.75, 11.70), (57.75, 9.65), (56.90, 9.15), (46.20, 9.15),
], cap, 144, -1)
# Cut ergonomic left/right thumb-access U-windows so the recessed rubber clicky switch is clearly visible and easy to press
for side in (-1, 1):
    cut_u = rounded(54.8, 0.0, 10.8, 12.6, 3.6, 6)
    subtract(shroud, extr('Thumb cutout', Y, cut_u, side * 6.5, side * 16.0, None))
# Cut small lanyard pass-through slot in the upper guard ear
lanyard_cut = rounded(51.8, 0.0, 5.2, 1.9, 0.85, 4)
subtract(shroud, extr('Lanyard slot', Z, lanyard_cut, 8.2, 14.5, None))
finish(shroud, 0.18, 3, 24)

# Recessed EPDM rubber tactical clicky plunger with 9 graduated traction ribs
disc('Switch inner housing', X, 0, 0, 9.25, 45.80, 53.60, seal, 0.12, 96)
ring('Switch steel bezel', X, 0, 0, 9.18, 7.95, 53.20, 54.40, steel, 0.08, 96)
disc('Tail plunger  /  body', X, 0, 0, 8.15, 53.40, 59.35, rubber, 0.65, 96)
for i in range(-4, 5):
    u = i * 1.38
    span = 2.0 * math.sqrt(max(1.0, 42.0 - u * u))
    soft('Tail grip rib', X, u, 0.0, 0.78, span, 0.36, 59.15, 59.95, rubber, 0.14)

# Four tiny screws on rear shoulder of octagonal shroud
for yy in (-8.45, 8.45):
    for zz in (-8.25, 8.25):
        screw(X, yy, zz, 35.75, 1, 0.92, steel, yy + zz)

# ==============================================================================
# 06 | Integral Direct-Lock Picatinny Rail Clamp Saddle (X = -17.2 .. +21.0, Z_bottom = -23.96)
#      Bridges seamlessly from armored body straight to retained M4 rail bearing lands — ZERO gap!
# ==============================================================================
section('06   |   Integral direct-lock rail clamp')

# Seamless upper structural saddle neck merging cleanly into jacket bottom (Z = -13.8), leaving all 6 cooling fins clear!
# Note legacy M4 rail Y offset is -2.0 mm (bearing Y in [-10.5, +6.5])
Y_RAIL = -2.0
slab('Saddle reveal  /  seal', Z, 3.8, Y_RAIL * 0.35, 36.8, 17.6, 2.0, -14.85, -13.10, seal, 0.14)
slab('Saddle carrier  /  bridge', Z, 3.6, Y_RAIL * 0.65, 37.6, 19.2, 2.3, -16.85, -14.55, cap, 0.24)

# Main longitudinal direct-lock bracket (R3 DirectFit silhouette: angled chamfered U-jaws, twin Torx cross-bolts, weight-relief slot)
bracket_side = [
    (-16.2, -16.40), (22.6, -16.40), (21.4, -18.75), (18.2, -22.20),
    (-14.6, -22.20), (-16.2, -18.85),
]
extr('Rail bracket  /  core', Y, bracket_side, Y_RAIL - 8.45, Y_RAIL + 8.45, body, 0.28)
# Machined central Picatinny cross-slot recoil lug inside the rail channel
slab('Picatinny recoil lug', Z, 1.7, Y_RAIL, 9.2, 13.0, 0.8, -23.55, -21.90, cap, 0.12)

for sign in (-1, 1):
    sd = lambda d: Y_RAIL + sign * d
    jaw_side = [
        (-15.6, -19.20), (19.6, -19.20), (19.6, -21.95), (17.2, -23.92),
        (-14.2, -23.92), (-15.6, -21.95),
    ]
    extr('Clamp jaw  /  ' + ('port' if sign < 0 else 'starboard'), Y, jaw_side, sd(6.45), sd(9.25), cap, 0.20)
    line(Y, [(-14.8, -20.55), (18.6, -20.55)], sd(9.22), sd(9.30), seal, 0.36)
    # Twin recessed six-lobe cross-bolts with satin titanium thrust washers
    for bx in (-9.6, 13.0):
        disc('Clamp thrust washer', Y, bx, -21.25, 2.95, sd(8.92), sd(9.72), body, 0.10, 64)
        ring('Clamp turned bezel', Y, bx, -21.25, 2.72, 2.15, sd(9.64), sd(9.84), steel, 0.04, 64)
        screw(Y, bx, -21.25, sd(9.80), sign, 1.92, steel, bx)
    # Center recessed milled lightening slot with triple cyan/white micro-stripes
    slab('Clamp relief recess', Y, 1.7, -21.65, 13.4, 2.05, 0.65, sd(9.18), sd(9.34), plate, 0.05)
    for k in range(3):
        kx = -0.35 + k * 1.45
        extr('Clamp micro-stripe', Y, [(kx, -22.25), (kx + 0.52, -22.25), (kx + 1.05, -21.05), (kx + 0.53, -21.05)],
             sd(9.32), sd(9.46), cyan_ink if k == 0 else silver, 0.015)

stencil_mark('•020/A•', (1.7, Y_RAIL - 8.50, -17.95), 1.28, smoke, total_width=14.6)

# Convert all CURVE lettering objects to self-contained meshes (portable without external dependencies)
for ob in list(scene.objects):
    if ob.type == 'CURVE':
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ob.select_set(False)

# ==============================================================================
# 07 | Studio Strip Lighting & Precision Camera Rig (matching RL-01 / BL-01)
# ==============================================================================
studio = section('07   |   Broad strip studio lighting')
world = bpy.data.worlds.new('Pearl grey tent')
scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.56, 0.63, 0.72, 1.0)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.56

def softbox(label, pos, width, height, energy, tint, target=(0, 0, -2)):
    dat = bpy.data.lights.new(label, 'AREA')
    dat.color = tint; dat.shape = 'RECTANGLE'
    dat.size = width; dat.size_y = height; dat.energy = energy
    o = link(bpy.data.objects.new(label, dat))
    o.location = pos
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()

softbox('Key | silk',              (-72, -92, 128), 168, 68, 235000, (1.00, 0.97, 0.93))
softbox('Right | cool rim strip',  (74,   64,  88), 135, 18, 255000, (0.74, 0.87, 1.00))
softbox('Top | broad highlight',   (22,   56, 138), 130, 92, 110000, (1.00, 0.99, 0.98))
softbox('Side | brushed edge',     (68, -108,  14),  96, 86,  78000, (0.85, 0.92, 1.00))
softbox('Aperture | optical strip',(-115, 48,  -4),  28, 96,  48000, (0.96, 0.98, 1.00))
softbox('Front | soft fill',       (-140,-48,  36),  68, 92,  76000, (0.84, 0.91, 1.00))
softbox('Return | low kicker',     (-46, -54, -98), 138, 36,  52000, (0.86, 0.93, 1.00))
softbox('Heel | warm strip',       (128,  10,  26),  16, 88,  72000, (1.00, 0.92, 0.82))
softbox('Glass | crisp glint',     (-98,  76, -34),  34, 10,  11000, (0.88, 0.95, 1.00))
softbox('Reflector | deep rim',    (-165,-38,  42),  44, 44,  58000, (0.94, 0.97, 1.00), target=(-46, 0, 0))
softbox('Foot | clamp accent',     (96,  -66, -54),  42, 16,  28000, (0.95, 0.97, 1.00))

scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
devices = prefs.get_devices_for_type('OPTIX')
if any(d.type == 'OPTIX' for d in devices):
    for d in devices:
        d.use = (d.type == 'OPTIX')
    scene.cycles.device = 'GPU'
scene.render.film_transparent = True
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 6
scene.cycles.transmission_bounces = 6
scene.cycles.transparent_max_bounces = 8
scene.cycles.use_denoising = True
scene.cycles.adaptive_threshold = 0.015
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '8'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.08

def view(name, vec, scale, width, height, center=(0, 0, -2.5), persp=False):
    ca = bpy.data.cameras.new(name)
    camera = link(bpy.data.objects.new(name, ca))
    ca.clip_end = 2500.0; ca.clip_start = 0.4
    dist = 340.0
    camera.location = Vector(center) + Vector(vec).normalized() * dist
    camera.rotation_euler = (-Vector(vec)).to_track_quat('-Z', 'Y').to_euler()
    if vec == (0, 0, 1):
        camera.rotation_euler = (0.0, 0.0, 0.0)
    ca.type = 'PERSP' if persp else 'ORTHO'
    ca.lens = dist * 36.0 / scale
    ca.ortho_scale = scale
    ca.sensor_fit = 'HORIZONTAL'
    return camera, width, height

cams = {}
# Scale tuned for 120 mm total length (RL-01 was 85 mm at scale 96 -> FL-01 uses scale 134 for exact margin harmony!)
cams['hero']   = view('01 • Front quarter',  (-1.02, -1.00, 0.46), 148, 2800, 2100, (0, 0, -2.5), True)
cams['legacy'] = cams['hero']
cams['side']   = view('02 • Port',           ( 0.00, -1.00, 0.00), 136, 2400, 1368, (0, 0, -2.5), False)
cams['front']  = view('03 • Face',           (-1.00,  0.00, 0.00),  57.12, 1008, 1368, (0, 0, -2.5), False)
cams['top']    = view('04 • Plan',           ( 0.00,  0.00, 1.00), 136, 2400,  936, (0, 0, -2.5), False)
cams['rear']   = view('05 • Rear quarter',   ( 1.15, -1.00, 0.56), 144, 1880, 1410, (4, 0, -2.5), True)
cams['optics'] = view('06 • Optics detail',  (-1.00, -0.44, 0.24),  52, 1710, 1290, (-48, -1.0, 0.5), True)
cams['mid']    = view('07 • Heatsink & ID',  (-0.18, -1.00, 0.24),  66, 1710, 1290, (-2, -8.0, 0.0), True)

def setview(name):
    scene.camera, scene.render.resolution_x, scene.render.resolution_y = cams[name]
    scene.cycles.samples = 64 if name in ('hero', 'optics') else 44
    scene.render.filepath = str(work / (name + '.png'))

setview('hero')
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        area.spaces.active.region_3d.view_location = (0, 0, -2)
        area.spaces.active.region_3d.view_distance = 170
        area.spaces.active.region_3d.view_rotation = cams['hero'][0].rotation_euler.to_quaternion()
        area.spaces.active.overlay.show_overlays = False
        area.spaces.active.shading.color_type = 'MATERIAL'
        area.spaces.active.shading.light = 'STUDIO'

scene.render.filepath = '//FL-01.png'
bpy.ops.wm.save_as_mainfile(filepath=str(src / 'FL01_concept.blend'), relative_remap=False)

render_list = requested_views if requested_views else list(cams.keys())
for name in render_list:
    print(f'Rendering FL-01 plate: {name}', flush=True)
    setview(name)
    for group in list(scene.collection.children):
        if group != studio:
            group.hide_render = (group == reference) != (name == 'legacy')
    bpy.ops.render.render(write_still=True)

print('FL01_CONCEPT_RENDER_DONE', flush=True)
