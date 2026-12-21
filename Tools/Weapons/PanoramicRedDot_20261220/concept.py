"""RD-01 | Panoramic Thin-Frame Reflex Red Dot Sight (全景薄框红点瞄具). Native, editable mm concept.
Matches RL-01 / BL-01 / FL-01 FPSGAME hard-surface tactical accessory family language while
preserving legacy SM_PanoramicRedDot exact outer envelope (59.3 x 55.3 x 47.5 mm), rail datum (Z=0),
wide open panoramic window (49.6 x 26.8 mm), and exact ADS optical aim center (-21.25, 0, +32.50) mm.
No game asset replacements or UE changes.
Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/PanoramicRedDot_20261220/concept.py -- <art-source-dir> <work-dir> [view ...]
"""
import bpy, bmesh, math, sys, json
from math import sin, cos, pi, tau, radians
from pathlib import Path
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from industrial_font import layout_word

root = Path(__file__).resolve().parents[3]
args = sys.argv[sys.argv.index('--') + 1:]
src, work = Path(args[0]).resolve(), Path(args[1]).resolve()
requested_views = args[2:]
src.mkdir(parents=True, exist_ok=True)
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
    p.inputs['Coat Roughness'].default_value = 0.08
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
        n.inputs['Detail'].default_value = 2.6
        t.links.new(cr.outputs['Object'], n.inputs['Vector'])
        b = t.nodes.new('ShaderNodeBump'); b.location = (-260, -220)
        b.inputs['Distance'].default_value = grain
        b.inputs['Strength'].default_value = 0.42
        t.links.new(n.outputs['Fac'], b.inputs['Height'])
        t.links.new(b.outputs['Normal'], p.inputs['Normal'])
        r = t.nodes.new('ShaderNodeMapRange'); r.location = (-275, 175)
        r.inputs['To Min'].default_value = max(0.02, rough - 0.08)
        r.inputs['To Max'].default_value = min(0.98, rough + 0.08)
        t.links.new(n.outputs['Fac'], r.inputs['Value'])
        t.links.new(r.outputs[0], p.inputs['Roughness'])
    return m

# ==============================================================================
# Material Palette — Cohesive FPSGAME Tactical Family (RL-01 / BL-01 / FL-01 -> RD-01)
# Graphite Hard-Anodized 7075-T6 + Titanium-Grey CNC Armor Brow + Tactical Crimson Accent
# ==============================================================================
body       = surface('01  /  Graphite 7075-T6  •  anodized',   (0.030, 0.034, 0.039), 1.0, 0.41, 0.011, 10.5)
cap        = surface('02  /  Midnight  •  bead blasted',       (0.016, 0.019, 0.023), 1.0, 0.37, 0.010, 12.0)
armor      = surface('03  /  Titanium gunmetal  •  exo brow',  (0.062, 0.068, 0.075), 1.0, 0.33, 0.009, 13.0)
steel      = surface('04  /  Machined titanium  •  satin',     (0.128, 0.138, 0.148), 1.0, 0.28, 0.005, 16.0)
silver     = surface('05  /  Bright chamfered steel',          (0.280, 0.296, 0.312), 1.0, 0.22, 0.004, 18.0)
brass_dial = surface('06  /  Hard brass  •  click turret',     (0.320, 0.245, 0.115), 1.0, 0.26, 0.004, 18.0)
rubber     = surface('07  /  EPDM  •  tactile keypad',         (0.012, 0.014, 0.017), 0.0, 0.66, 0.025,  7.0)
seal       = surface('08  /  Nitrile  •  lens gasket',         (0.005, 0.006, 0.007), 0.0, 0.54, 0.012, 11.0)
black      = surface('09  /  Anti-glare baffle black',         (0.002, 0.0025, 0.003), 0.0, 0.85)
accent_red = surface('10  /  Tactical crimson  •  anodized',   (0.460, 0.032, 0.032), 1.0, 0.28, 0.004, 13.5, coat=0.22)
red_ink    = surface('11  /  Crimson index enamel',            (0.660, 0.055, 0.050), 0.0, 0.32, 0.002, 12.0, coat=0.18)
ink        = surface('12  /  Laser etched white',              (0.580, 0.605, 0.625), 0.0, 0.48, 0.007, 12.0)
smoke      = surface('13  /  Muted technical etch',            (0.245, 0.270, 0.292), 0.0, 0.52, 0.008, 12.0)
plate      = surface('14  /  Ceramic ID field',                (0.014, 0.017, 0.021), 0.0, 0.50, 0.010, 12.5)
solar_si   = surface('15  /  Micro-PV silicon sensor',         (0.010, 0.022, 0.055), 0.15, 0.10, coat=0.65)
dot_ruby   = surface('16  /  2 MOA Ruby Reticle  •  emit',     (1.000, 0.060, 0.045), 0.0, 0.05, emit=((1.0, 0.055, 0.035), 14.0))
dot_halo   = surface('17  /  Reticle optical bloom',           (1.000, 0.080, 0.050), 0.0, 0.10, emit=((1.0, 0.075, 0.045), 2.8))
emitter_di = surface('18  /  Collimator LED diode',            (0.950, 0.080, 0.060), 0.0, 0.14, emit=((1.0, 0.09, 0.06), 4.2), coat=0.35)
tritium    = surface('19  /  Backup witness pip',              (0.880, 0.920, 0.900), 0.0, 0.20, emit=((0.85, 0.95, 0.90), 1.4))

# Dichroic Multi-Coated Emerald-Cyan Reflex Glass (crystal clear ADS, rich optical AR glint in 3/4!)
lens_mat = bpy.data.materials.new('20  /  Dichroic AR reflex lens')
lens_mat.use_nodes = True
lt = lens_mat.node_tree; lt.nodes.clear()
l_out = lt.nodes.new('ShaderNodeOutputMaterial'); l_out.location = (440, 0)
l_mix = lt.nodes.new('ShaderNodeMixShader'); l_mix.location = (200, 0)
l_trn = lt.nodes.new('ShaderNodeBsdfTransparent'); l_trn.location = (-120, 120)
l_trn.inputs['Color'].default_value = (0.93, 0.985, 0.975, 1.0)
l_gls = lt.nodes.new('ShaderNodeBsdfGlossy'); l_gls.location = (-120, -100)
l_gls.inputs['Color'].default_value = (0.18, 0.86, 0.72, 1.0)  # emerald-cyan multi-coat reflection!
l_gls.inputs['Roughness'].default_value = 0.025
l_lw = lt.nodes.new('ShaderNodeLayerWeight'); l_lw.location = (-360, 220)
l_lw.inputs['Blend'].default_value = 0.16
l_map = lt.nodes.new('ShaderNodeMapRange'); l_map.location = (-120, 260)
l_map.inputs['From Min'].default_value = 0.0; l_map.inputs['From Max'].default_value = 1.0
l_map.inputs['To Min'].default_value = 0.045; l_map.inputs['To Max'].default_value = 0.34
lt.links.new(l_lw.outputs['Facing'], l_map.inputs['Value'])
lt.links.new(l_map.outputs[0], l_mix.inputs['Fac'])
lt.links.new(l_trn.outputs[0], l_mix.inputs[1])
lt.links.new(l_gls.outputs[0], l_mix.inputs[2])
lt.links.new(l_mix.outputs[0], l_out.inputs['Surface'])

# Sapphire collimator emitter micro-lens (subtle ruby/violet AR coat)
em_glass = bpy.data.materials.new('21  /  Emitter sapphire window')
em_glass.use_nodes = True
et = em_glass.node_tree; et.nodes.clear()
e_out = et.nodes.new('ShaderNodeOutputMaterial'); e_out.location = (400, 0)
e_mix = et.nodes.new('ShaderNodeMixShader'); e_mix.location = (160, 0)
e_trn = et.nodes.new('ShaderNodeBsdfTransparent'); e_trn.location = (-120, 100)
e_trn.inputs['Color'].default_value = (0.96, 0.92, 0.95, 1.0)
e_gls = et.nodes.new('ShaderNodeBsdfGlossy'); e_gls.location = (-120, -100)
e_gls.inputs['Color'].default_value = (0.85, 0.25, 0.45, 1.0)
e_gls.inputs['Roughness'].default_value = 0.03
e_mix.inputs['Fac'].default_value = 0.22
et.links.new(e_trn.outputs[0], e_mix.inputs[1])
et.links.new(e_gls.outputs[0], e_mix.inputs[2])
et.links.new(e_mix.outputs[0], e_out.inputs['Surface'])

# Smooth Gaussian radial-falloff 2 MOA projected ruby red dot (zero hard disc edge or glass z-overlap!)
halo_mat = bpy.data.materials.new('22  /  Reticle optical bloom')
halo_mat.use_nodes = True
ht = halo_mat.node_tree; ht.nodes.clear()
h_out = ht.nodes.new('ShaderNodeOutputMaterial'); h_out.location = (620, 0)
h_mix = ht.nodes.new('ShaderNodeMixShader'); h_mix.location = (380, 0)
h_trn = ht.nodes.new('ShaderNodeBsdfTransparent'); h_trn.location = (120, 120)
h_emi = ht.nodes.new('ShaderNodeEmission'); h_emi.location = (120, -100)
h_emi.inputs['Color'].default_value = (1.0, 0.035, 0.020, 1.0)
h_emi.inputs['Strength'].default_value = 18.0
h_tc = ht.nodes.new('ShaderNodeTexCoord'); h_tc.location = (-560, 160)
h_gr = ht.nodes.new('ShaderNodeTexGradient'); h_gr.location = (-360, 160)
h_gr.gradient_type = 'QUADRATIC_SPHERE'
h_mp = ht.nodes.new('ShaderNodeMapping'); h_mp.location = (-460, 160)
h_mp.inputs['Location'].default_value = (0.0, -1.0, -1.0)
h_mp.inputs['Scale'].default_value = (0.0, 2.0, 2.0)
h_pw = ht.nodes.new('ShaderNodeMath'); h_pw.operation = 'POWER'; h_pw.location = (-120, 160)
h_pw.inputs[1].default_value = 2.6
ht.links.new(h_tc.outputs['Generated'], h_mp.inputs['Vector'])
ht.links.new(h_mp.outputs['Vector'], h_gr.inputs['Vector'])
ht.links.new(h_gr.outputs['Fac'], h_pw.inputs[0])
ht.links.new(h_pw.outputs[0], h_mix.inputs['Fac'])
ht.links.new(h_trn.outputs[0], h_mix.inputs[1])
ht.links.new(h_emi.outputs[0], h_mix.inputs[2])
ht.links.new(h_mix.outputs[0], h_out.inputs['Surface'])

# ==============================================================================
# Geometry Primitives & Helpers (mm)
# ==============================================================================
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

def finish(o, b=0.12, segments=3, ang=29):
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
    o = mesh(name, verts, faces, mat)
    if smooth_cyl:
        for poly in o.data.polygons:
            poly.use_smooth = True
    return finish(o, b) if b >= 0 else o

def extr(name, axis, pts, a, c, mat, b=-1, smooth_cyl=False):
    return sweep(name, axis, [(a, pts), (c, pts)], mat, b, smooth_cyl)

def chamfer_rect(cx, cy, w, h, c):
    hw, hh = w * 0.5, h * 0.5
    c = min(c, hw * 0.8, hh * 0.8)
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

def circle_pts(cx, cy, r, n=48):
    return [(cx + r * cos(i * tau / n), cy + r * sin(i * tau / n)) for i in range(n)]

def ring(name, axis, cx, cy, r_out, r_in, a, c, mat, b=0.05, n=64):
    verts, faces = [], []
    for z in (a, c):
        for r in (r_out, r_in):
            for i in range(n):
                ang = i * tau / n
                verts.append(xyz(axis, z, cx + r * cos(ang), cy + r * sin(ang)))
    for i in range(n):
        k = (i + 1) % n
        o0, o1 = i, k
        i0, i1 = n + i, n + k
        o2, o3 = 2 * n + i, 2 * n + k
        i2, i3 = 3 * n + i, 3 * n + k
        faces.extend([
            (o0, o1, o3, o2), (i1, i0, i2, i3),
            (o2, o3, i3, i2), (o1, o0, i0, i1),
        ])
    o = mesh(name, verts, faces, mat)
    for poly in o.data.polygons:
        poly.use_smooth = True
    return finish(o, b) if b >= 0 else o

def disc(name, axis, cx, cy, r, a, c, mat, b=0.05, n=48):
    return extr(name, axis, circle_pts(cx, cy, r, n), a, c, mat, b, smooth_cyl=True)

def slab(name, axis, cx, cy, w, h, r, a, c, mat, b=0.08):
    pts = chamfer_rect(cx, cy, w, h, r) if r > 0 else [
        (cx - w * 0.5, cy - h * 0.5), (cx + w * 0.5, cy - h * 0.5),
        (cx + w * 0.5, cy + h * 0.5), (cx - w * 0.5, cy + h * 0.5),
    ]
    return extr(name, axis, pts, a, c, mat, b)

def torx_screw(name, axis, cx, cy, face_d, out_dir, r, mat):
    """Recessed stainless Torx T-series fastener."""
    d0 = face_d - out_dir * 0.45
    d1 = face_d + out_dir * 0.42
    d2 = face_d + out_dir * 0.62
    s0, s1 = (min(d0, d1), max(d0, d1))
    o = sweep(name, axis, [
        (d0, circle_pts(cx, cy, r, 32)),
        (d1, circle_pts(cx, cy, r, 32)),
        (d2, circle_pts(cx, cy, r * 0.78, 32)),
    ], mat, b=-1, smooth_cyl=True)
    # 6-lobe Torx recess
    lobe = []
    for i in range(36):
        ang = i * tau / 36
        rr = r * (0.43 + 0.13 * cos(6 * ang))
        lobe.append((cx + rr * cos(ang), cy + rr * sin(ang)))
    c_in = face_d + out_dir * 0.12
    c_out = face_d + out_dir * 0.78
    tool = extr('__torx', axis, lobe, min(c_in, c_out), max(c_in, c_out), mat, -1)
    subtract(o, tool)
    return finish(o, 0.03, 2)

def arch_loop(w_half, z_bot, z_top, dome=1.1, r_top=7.5, r_bot=4.2, seg=10):
    """Smooth panoramic rounded-arch closed 2D profile in (Y, Z) plane."""
    # Sample rounded trapezoid/panoramic arch symmetrically in (Y, Z)
    pts = []
    # Bottom straight bar (-w_half+r_bot .. +w_half-r_bot)
    w_top = w_half - 1.2  # subtle sleek inward taper at upper corners
    # Lower-right corner (centered at +w_half - r_bot, z_bot + r_bot)
    for i in range(seg + 1):
        a = -pi * 0.5 + (pi * 0.5) * (i / seg)
        pts.append(((w_half - r_bot) + r_bot * cos(a), (z_bot + r_bot) + r_bot * sin(a)))
    # Upper-right corner
    for i in range(seg + 1):
        a = 0.0 + (pi * 0.44) * (i / seg)
        y = (w_top - r_top) + r_top * cos(a)
        z = (z_top - r_top) + r_top * sin(a)
        # Apply gentle crown dome across Y
        t = 1.0 - min(1.0, (y / w_half) ** 2)
        pts.append((y, z + dome * (t ** 1.3) * max(0.0, sin(a))))
    # Top domed arch sweep (right -> left)
    n_top = 14
    y_rt = (w_top - r_top) + r_top * cos(pi * 0.44)
    for i in range(1, n_top):
        frac = i / n_top
        y = y_rt * (1.0 - 2.0 * frac)
        t = 1.0 - (y / w_half) ** 2
        z = (z_top - r_top) + r_top * sin(pi * 0.44) + dome * (t ** 1.3) * sin(pi * 0.44) + 0.55 * (t ** 1.1)
        pts.append((y, z))
    # Upper-left corner
    for i in range(seg + 1):
        a = pi * 0.56 + (pi * 0.44) * (i / seg)
        y = -(w_top - r_top) + r_top * cos(a)
        z = (z_top - r_top) + r_top * sin(a)
        t = 1.0 - min(1.0, (y / w_half) ** 2)
        pts.append((y, z + dome * (t ** 1.3) * max(0.0, sin(a))))
    # Lower-left corner
    for i in range(seg + 1):
        a = pi + (pi * 0.5) * (i / seg)
        pts.append((-(w_half - r_bot) + r_bot * cos(a), (z_bot + r_bot) + r_bot * sin(a)))
    return pts

def loft_hollow_tube(name, stations_out, stations_in, mat, b=0.08):
    """Build a watertight hollow swept tube (e.g., panoramic thin-frame optical hood) along X."""
    n = len(stations_out[0][1])
    assert all(len(l) == n for _, l in stations_out) and all(len(l) == n for _, l in stations_in)
    verts, faces = [], []
    m = len(stations_out)
    # First m*n verts = outer stations; next m*n verts = inner stations
    for x, loop in stations_out:
        verts.extend((x, y, z) for y, z in loop)
    for x, loop in stations_in:
        verts.extend((x, y, z) for y, z in loop)
    off = m * n
    for j in range(m - 1):
        p0, p1 = j * n, (j + 1) * n
        q0, q1 = off + j * n, off + (j + 1) * n
        for i in range(n):
            k = (i + 1) % n
            faces.append((p0 + i, p0 + k, p1 + k, p1 + i))  # outer shell
            faces.append((q0 + k, q0 + i, q1 + i, q1 + k))  # inner bore
    # Front cap (j = 0) & rear cap (j = m - 1)
    for i in range(n):
        k = (i + 1) % n
        faces.append((i, off + i, off + k, k))
        e0, e1 = (m - 1) * n, off + (m - 1) * n
        faces.append((e0 + k, e1 + k, e1 + i, e0 + i))
    o = mesh(name, verts, faces, mat)
    for poly in o.data.polygons:
        poly.use_smooth = True
    return finish(o, b, 2) if b >= 0 else o

def stencil_on_port(text, cx, cz, y_surf, height, mat, depth=0.14, tracking=0.22, total_width=None, side=-1):
    """Place crisp cut-stencil industrial lettering on port (side=-1) or starboard (side=+1) wall."""
    polys = layout_word(text, height, tracking=tracking, total_width=total_width)
    cu = bpy.data.curves.new(f'Stencil_{text}', 'CURVE')
    cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = depth * 0.5
    cu.bevel_depth = 0.012; cu.bevel_resolution = 1
    for poly in polys:
        sp = cu.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for idx, (px, pz) in enumerate(poly):
            sp.points[idx].co = (px, pz, 0.0, 1.0)
        sp.use_cyclic_u = True
    ob = link(bpy.data.objects.new(f'Mark_{text}', cu))
    ob.data.materials.append(mat)
    if side < 0:
        # Port side (-Y): normal faces -Y, reading left-to-right (-X -> +X)
        ob.rotation_euler = (radians(90.0), 0.0, 0.0)
        ob.location = (cx, y_surf - depth * 0.45, cz)
    else:
        # Starboard side (+Y): normal faces +Y, reading left-to-right (+X -> -X)
        ob.rotation_euler = (radians(90.0), 0.0, radians(180.0))
        ob.location = (cx, y_surf + depth * 0.45, cz)
    return ob

def stencil_on_top(text, cx, cy, z_surf, height, mat, depth=0.12, tracking=0.22, rot_z=0.0):
    polys = layout_word(text, height, tracking=tracking)
    cu = bpy.data.curves.new(f'TopStencil_{text}', 'CURVE')
    cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = depth * 0.5
    cu.bevel_depth = 0.01; cu.bevel_resolution = 1
    for poly in polys:
        sp = cu.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for idx, (px, py) in enumerate(poly):
            sp.points[idx].co = (px, py, 0.0, 1.0)
        sp.use_cyclic_u = True
    ob = link(bpy.data.objects.new(f'TopMark_{text}', cu))
    ob.data.materials.append(mat)
    ob.rotation_euler = (0.0, 0.0, radians(rot_z))
    ob.location = (cx, cy, z_surf + depth * 0.42)
    return ob


# ==============================================================================
# 00 | Legacy Reference Model (M4 panoramic_red_dot.fbx, rotated 180° Z to match -X forward)
# ==============================================================================
reference = section('00   |   Reference   •   Legacy SM_PanoramicRedDot')
legacy_fbx = root / 'SourceAssets/WeaponAttachmentFinish20260913/FBX/M4/panoramic_red_dot.fbx'
neutral_leg = surface('99  /  Legacy studio neutral', (0.085, 0.092, 0.100), 0.35, 0.46)
neutral_gls = surface('99b /  Legacy studio glass',   (0.250, 0.480, 0.440), 0.0, 0.10, trans=0.78)
before_objs = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=str(legacy_fbx))
for lo in set(bpy.data.objects) - before_objs:
    for c_old in list(lo.users_collection):
        c_old.objects.unlink(lo)
    link(lo)
    if lo.type == 'MESH':
        me = lo.data
        me.transform(lo.matrix_world)
        lo.matrix_world = Matrix.Identity(4)
        # Auto-detect whether FBX importer already converted m -> mm (scene scale_length=0.001)
        xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
        span = max(max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs))
        unit_scale = 1000.0 if span < 2.0 else (10.0 if span < 12.0 else 1.0)
        me.transform(Matrix.Rotation(pi, 4, 'Z') @ Matrix.Scale(unit_scale, 4))
        xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
        print(f'LEGACY_BOUNDS min=[{min(xs):.2f},{min(ys):.2f},{min(zs):.2f}] max=[{max(xs):.2f},{max(ys):.2f},{max(zs):.2f}] (scale={unit_scale})', flush=True)
        for idx, slot in enumerate(lo.material_slots):
            sn = (slot.material.name if slot.material else slot.name).lower()
            if 'reticle' in sn or 'dot' in sn:
                lo.material_slots[idx].material = dot_ruby
            elif 'glass' in sn or 'lens' in sn:
                lo.material_slots[idx].material = neutral_gls
            else:
                lo.material_slots[idx].material = neutral_leg
reference.hide_render = True
reference.hide_viewport = True


# ==============================================================================
# 01 | Panoramic Thin-Bezel Optical Hood & Titanium-Grey Exoskeleton Brow
# Exact Legacy Envelope: X=[-26.8..-15.2], Y=[-27.6..+27.6], Z=[15.2..47.5] mm
# Clear Window: 49.6 mm W x 26.8 mm H (centered on Z=32.50 mm!)
# ==============================================================================
section('01   |   Panoramic Optical Hood & Titanium Armor Brow')

# Inner Precision Optical Frame (graphite anodized, houses lens & silicone gasket)
# Thin top crown (1.5 mm), sleek 2.0 mm side pillars -> ultra-open ADS sight picture, Z_max = 47.6 mm!
in_bore_front  = arch_loop(24.75, 18.85, 44.35, dome=0.80, r_top=7.3, r_bot=4.4)
in_bore_seat   = arch_loop(24.20, 19.25, 43.95, dome=0.75, r_top=7.1, r_bot=4.2)  # recessed glass stop
in_bore_rear   = arch_loop(24.75, 18.85, 44.35, dome=0.80, r_top=7.3, r_bot=4.4)

in_out_front   = arch_loop(26.55, 16.50, 45.75, dome=0.85, r_top=8.1, r_bot=4.8)
in_out_mid     = arch_loop(26.85, 16.20, 45.90, dome=0.85, r_top=8.2, r_bot=4.9)
in_out_rear    = arch_loop(26.45, 16.60, 45.60, dome=0.80, r_top=8.0, r_bot=4.8)

loft_hollow_tube(
    'Optical inner frame',
    [(-25.4, in_out_front), (-22.6, in_out_mid), (-20.4, in_out_mid), (-17.2, in_out_rear)],
    [(-25.4, in_bore_front), (-22.6, in_bore_seat), (-20.4, in_bore_seat), (-17.2, in_bore_rear)],
    body, b=0.14
)

# Silicone retention gasket ring hugging the lens perimeter
gsk_out = arch_loop(24.90, 18.75, 44.45, dome=0.80, r_top=7.35, r_bot=4.45)
gsk_in  = arch_loop(24.10, 19.35, 43.85, dome=0.75, r_top=7.05, r_bot=4.15)
loft_hollow_tube(
    'Lens nitrile seal gasket',
    [(-22.5, gsk_out), (-20.6, gsk_out)],
    [(-22.5, gsk_in), (-20.6, gsk_in)],
    seal, b=0.05
)

# Outer Machined Titanium-Grey Exoskeleton Armor Hood (swept aerodynamic protective arch!)
# Nests tightly on top (Z_max = 47.6 mm matching legacy 47.5 mm!) so ADS stays razor thin while side/3-4 look ultra rugged!
exo_out_0 = arch_loop(27.05, 15.80, 46.05, dome=0.82, r_top=8.3, r_bot=4.9)  # forward visor nose (-26.8)
exo_out_1 = arch_loop(27.65, 15.00, 46.40, dome=0.86, r_top=8.5, r_bot=5.0)  # peak crown (-24.8)
exo_out_2 = arch_loop(27.65, 15.00, 46.40, dome=0.86, r_top=8.5, r_bot=5.0)  # mid crown (-18.6)
exo_out_3 = arch_loop(27.00, 15.90, 45.85, dome=0.80, r_top=8.2, r_bot=4.8)  # rear bevel (-15.8)

exo_in_0  = arch_loop(25.45, 18.20, 44.90, dome=0.80, r_top=7.6, r_bot=4.5)
exo_in_1  = arch_loop(26.15, 17.50, 45.30, dome=0.82, r_top=7.8, r_bot=4.6)
exo_in_2  = arch_loop(26.15, 17.50, 45.30, dome=0.82, r_top=7.8, r_bot=4.6)
exo_in_3  = arch_loop(25.60, 18.10, 44.85, dome=0.80, r_top=7.6, r_bot=4.5)

exo_hood = loft_hollow_tube(
    'Titanium armor exoskeleton hood',
    [(-26.8, exo_out_0), (-24.8, exo_out_1), (-18.6, exo_out_2), (-15.8, exo_out_3)],
    [(-26.8, exo_in_0),  (-24.8, exo_in_1),  (-18.6, exo_in_2),  (-15.8, exo_in_3)],
    armor, b=0.18
)
# Mill crisp twin top weight-relief slots & flank cooling pockets into exoskeleton brow
for sy in (-10.5, 10.5):
    slot = slab('__brow_slot', Z, -21.5, sy, 4.4, 9.2, 1.1, 43.5, 49.0, armor, -1)
    subtract(exo_hood, slot)
for sign in (-1, 1):
    # Subtle sculpted side pocket on vertical armor pillar
    pocket = slab('__side_pkt', Y, -21.5, 31.4, 3.8, 10.4, 0.9, sign * 26.75, sign * 28.6, armor, -1)
    subtract(exo_hood, pocket)

# Lower Hood-to-Chassis Buttress Shoulders (sleek above Z=13.4 so port controls & nameplate are 100% clear!)
for sign in (-1, 1):
    # Outer buttress flange (compact, cleanly ends at X=-14.8!)
    b_prof = [
        (-27.6, 13.6), (-15.2, 13.6), (-14.2, 16.0), (-15.4, 22.8),
        (-26.0, 22.8), (-27.6, 16.6),
    ]
    a_y, c_y = (sign * 17.5, sign * 27.15)
    extr(f'Hood buttress {"port" if sign < 0 else "starboard"}', Y,
         b_prof, min(a_y, c_y), max(a_y, c_y), body, 0.32)
    # Tapered outer bevel cap matching armor brow
    cap_prof = [
        (-26.8, 16.0), (-15.6, 16.0), (-16.2, 23.8), (-26.2, 23.8),
    ]
    cy0, cy1 = (sign * 25.0, sign * 27.65)
    extr(f'Hood shoulder armor {"port" if sign < 0 else "starboard"}', Y,
         cap_prof, min(cy0, cy1), max(cy0, cy1), armor, 0.24)
    # Recessed tactical crimson index bar on lower armor shoulder (matching FL-01 / RL-01 DNA!)
    ey0, ey1 = (sign * 27.42, sign * 27.82)
    slab(f'Crimson hood accent {"port" if sign < 0 else "starboard"}', Y,
         -21.3, 18.8, 8.6, 1.35, 0.25, min(ey0, ey1), max(ey0, ey1), accent_red, 0.04)
    # Twin micro stainless M2 Torx hood anchor bolts
    for bx in (-24.6, -18.0):
        torx_screw(f'Hood anchor Torx {bx}', Y, bx, 15.6, sign * 26.82, sign, 1.18, steel)

# Forward Anti-Glare Lower Bridge Shelf & Armored CNC Front Prow Bumper
bridge_prof = [
    (-28.6, 12.2), (-14.5, 12.2), (-14.5, 18.6), (-25.8, 18.6), (-28.6, 15.4)
]
extr('Front lens cradle bridge', Y, bridge_prof, -24.5, 24.5, body, 0.26)
# Stepped titanium-grey front armor nose plate with 3 crisp CNC horizontal vent grooves & twin Torx screws!
front_plate = slab('Front armor nose bumper', X, 0.0, 9.6, 29.2, 8.8, 1.8, -29.95, -28.05, armor, -1)
for gz in (7.4, 9.6, 11.8):
    gcut = slab('__fgroove', X, 0.0, gz, 18.4, 0.95, 0.22, -30.5, -29.15, armor, -1)
    subtract(front_plate, gcut)
finish(front_plate, 0.16, 2)
# Front corner retention Torx screws + central crimson optical datum bar
for fy in (-11.6, 11.6):
    torx_screw(f'Front bumper screw {fy}', X, fy, 9.6, -29.75, -1, 1.15, steel)
slab('Front optical datum stripe', X, 0.0, 14.8, 7.6, 0.85, 0.18, -29.25, -28.45, red_ink, 0.03)
for gz in (13.6, 16.0):
    slab('Front prow rib', X, 0.0, gz, 24.0, 0.58, 0.12, -29.05, -28.45, steel, 0.03)


# ==============================================================================
# 02 | Dichroic Curved Reflex Glass & Exact 2 MOA Ruby Reticle (-21.25, 0, +32.50)
# ==============================================================================
section('02   |   Dichroic AR Reflex Lens & 2 MOA Ruby Reticle')

# Build gently curved optical meniscus glass spanning the entire panoramic arch!
lens_ring = arch_loop(24.65, 18.90, 44.30, dome=0.80, r_top=7.25, r_bot=4.35, seg=10)
n_lr = len(lens_ring)
rings_n = 7
l_verts, l_faces = [], []
yc, zc = 0.0, 32.50
R_curv = 145.0
for side_idx, x_off in enumerate((-0.65, 0.65)):
    l_verts.append((-21.65 + x_off, yc, zc))
    for ri in range(1, rings_n + 1):
        frac = ri / rings_n
        for (py, pz) in lens_ring:
            yy = yc + (py - yc) * frac
            zz = zc + (pz - zc) * frac
            d2 = (yy - yc) ** 2 + (zz - zc) ** 2
            sag = d2 / (2.0 * R_curv)
            l_verts.append((-21.65 + x_off + sag, yy, zz))

stride = 1 + rings_n * n_lr
for side_idx in range(2):
    base = side_idx * stride
    for i in range(n_lr):
        k = (i + 1) % n_lr
        if side_idx == 0:
            l_faces.append((base, base + 1 + k, base + 1 + i))
        else:
            l_faces.append((base, base + 1 + i, base + 1 + k))
    for ri in range(rings_n - 1):
        r0 = base + 1 + ri * n_lr
        r1 = base + 1 + (ri + 1) * n_lr
        for i in range(n_lr):
            k = (i + 1) % n_lr
            if side_idx == 0:
                l_faces.append((r0 + i, r0 + k, r1 + k, r1 + i))
            else:
                l_faces.append((r0 + k, r0 + i, r1 + i, r1 + k))
e_front = 1 + (rings_n - 1) * n_lr
e_rear  = stride + 1 + (rings_n - 1) * n_lr
for i in range(n_lr):
    k = (i + 1) % n_lr
    l_faces.append((e_front + i, e_front + k, e_rear + k, e_rear + i))

lens_ob = mesh('Dichroic AR panoramic lens', l_verts, l_faces, lens_mat)
for poly in lens_ob.data.polygons:
    poly.use_smooth = True

# Crisp 2 MOA Floating Ruby Red Dot cleanly behind rear glass surface (X = -20.60, Y = 0, Z = 32.50 mm)
# Smooth quadratic-sphere bloom card + tiny crisp ruby hotcore (zero glass surface intersection!)
hr = 1.65
h_quad = mesh('Reticle optical bloom', [
    (-20.58, -hr, 32.50 - hr), (-20.58,  hr, 32.50 - hr),
    (-20.58,  hr, 32.50 + hr), (-20.58, -hr, 32.50 + hr),
], [(0, 1, 2, 3)], halo_mat)
disc('Reticle 2 MOA ruby core', X, 0.0, 32.50, 0.42, -20.54, -20.48, dot_ruby, b=-1, n=32)


# ==============================================================================
# 03 | Lower Billet Receiver Chassis, Collimator Emitter Well & Solar Sensor
# X = [-29.5 .. +29.8], Y = [-18.4 .. +18.4], Z = [0.0 .. 17.6] mm
# ==============================================================================
section('03   |   Billet Lower Chassis & Collimator Emitter Well')

# Main stepped billet receiver (swept along X with clean chamfered aerospace shoulder!)
def chassis_section(w_half, z_bot, z_mid, z_top, w_top, ch=2.0):
    return [
        (-w_half + ch, z_bot), (w_half - ch, z_bot),
        (w_half, z_bot + ch), (w_half, z_mid),
        (w_top, z_top), (-w_top, z_top),
        (-w_half, z_mid), (-w_half, z_bot + ch),
    ]

main_body = sweep('Billet receiver chassis', X, [
    (-29.5, chassis_section(16.6, 4.2, 11.4, 15.2, 13.5, 1.8)),
    (-27.2, chassis_section(18.2, 2.2, 12.8, 17.2, 14.8, 2.0)),
    (-14.0, chassis_section(18.4, 1.4, 13.8, 17.5, 15.2, 2.0)),
    ( 12.5, chassis_section(18.4, 1.4, 13.8, 17.4, 15.2, 2.0)),
    ( 26.8, chassis_section(18.0, 1.8, 13.2, 16.4, 14.6, 2.0)),
    ( 29.8, chassis_section(16.0, 3.8, 11.2, 14.8, 12.8, 1.8)),
], body, b=-1)

# Mill deep protective collimator emitter trough into top center deck (X = -15.5 .. +6.2 mm)
emitter_well = slab('__em_well', Z, -4.6, 0.0, 21.8, 14.8, 2.4, 10.8, 20.0, body, -1)
subtract(main_body, emitter_well)

# Mill recessed port-side brightness button pocket cleanly BEHIND front hood (X = -12.6 .. -1.4, 100% unobstructed!)
btn_pocket = slab('__btn_pkt', Y, -7.0, 10.6, 11.4, 6.2, 0.9, -19.2, -17.45, body, -1)
subtract(main_body, btn_pocket)

# Mill recessed port-side nameplate pocket cleanly BEHIND buttons (X = +0.2 .. +24.8, 100% unobstructed!)
id_pocket = slab('__id_pkt', Y, 12.5, 10.6, 24.8, 7.6, 1.1, -19.2, -17.35, body, -1)
subtract(main_body, id_pocket)

# Mill rear upper micro-PV sensor recess (X = +15.8 .. +26.8, Y = -9.5 .. +9.5)
pv_pocket = slab('__pv_pkt', Z, 21.2, 0.0, 10.8, 19.0, 1.6, 15.2, 20.0, body, -1)
subtract(main_body, pv_pocket)

finish(main_body, 0.22, 3)

# Subtle sculpted front-port cheek vents cleanly beneath hood buttress (X = -26.0 .. -15.5)
for vx in (-23.6, -21.2, -18.8):
    slab(f'Port under-hood vent {vx}', Y, vx, 9.8, 1.1, 4.2, 0.25, -18.62, -18.15, cap, 0.04)

# Matte-black internal anti-glare emitter canyon floor & stepped louvers
slab('Emitter canyon floor', Z, -4.6, 0.0, 21.2, 14.2, 2.1, 10.6, 11.3, black, 0.05)
for lx in (-13.6, -11.4, -9.2, -7.0):
    slab('Emitter anti-glare baffle', Z, lx, 0.0, 0.85, 13.2, 0.15, 11.2, 12.4, cap, 0.04)

# Precision Angled Optical Collimator Emitter Assembly (aimed from X=+3.2, Z=13.5 toward (-21.25, 0, 32.50)!)
em_pivot = Vector((3.2, 0.0, 13.2))
em_aim = Vector((-21.25, 0.0, 32.50)) - em_pivot
em_rot = em_aim.to_track_quat('-X', 'Z').to_euler()  # local -X points along optical beam!

def make_emitter_part(name, r_out, r_in, x0, x1, mat, b=0.05):
    o = ring(name, X, 0.0, 0.0, r_out, r_in, x0, x1, mat, b, n=40) if r_in > 0 else disc(name, X, 0.0, 0.0, r_out, x0, x1, mat, b, n=40)
    o.location = em_pivot
    o.rotation_euler = em_rot
    return o

# Protective collimator shroud hood + turned titanium barrel + sapphire lens + crimson micro-LED!
make_emitter_part('Collimator outer housing', 5.2, 3.6, -4.8, 3.2, cap, 0.12)
make_emitter_part('Collimator titanium bezel', 3.7, 2.75, -5.2, -3.4, steel, 0.05)
make_emitter_part('Collimator crimson trim', 3.95, 3.55, -4.6, -3.9, accent_red, 0.03)
make_emitter_part('Collimator sapphire lens', 2.72, 0.0, -4.4, -3.7, em_glass, -1)
make_emitter_part('Collimator inner cavity', 2.70, 0.0, -3.6, -1.8, black, -1)
make_emitter_part('Collimator ruby LED die', 0.92, 0.0, -3.55, -3.15, emitter_di, -1)

# Recessed titanium emitter canyon top surround collar
e_col_out = chamfer_rect(-4.6, 0.0, 22.8, 15.8, 2.7)
e_col_in  = chamfer_rect(-4.6, 0.0, 21.4, 14.4, 2.2)
v_ec, f_ec = [], []
n_ec = len(e_col_out)
for zz in (16.8, 17.65):
    for lp in (e_col_out, e_col_in):
        v_ec.extend((px, py, zz) for px, py in lp)
for i in range(n_ec):
    k = (i + 1) % n_ec
    f_ec.extend([
        (i, k, 2*n_ec + k, 2*n_ec + i),
        (n_ec + k, n_ec + i, 3*n_ec + i, 3*n_ec + k),
        (2*n_ec + i, 2*n_ec + k, 3*n_ec + k, 3*n_ec + i),
        (k, i, n_ec + i, n_ec + k),
    ])
finish(mesh('Emitter canyon bezel', v_ec, f_ec, armor), 0.08, 2)

# Rear Micro-Photovoltaic / Auto-Brightness Ambient Sensor Array (X = +16.0 .. +26.4)
slab('Ambient PV frame bezel', Z, 21.2, 0.0, 10.6, 18.8, 1.5, 15.2, 16.55, steel, 0.08)
slab('Ambient PV silicon cell', Z, 21.2, 0.0, 9.2, 17.4, 1.0, 15.8, 16.65, solar_si, 0.04)
# Fine silver PV busbar collector lines across silicon strip
for gx in (18.2, 20.2, 22.2, 24.2):
    slab(f'PV collector bar {gx}', Z, gx, 0.0, 0.16, 16.6, 0.02, 16.62, 16.71, silver, -1)
for gy in (-5.2, 0.0, 5.2):
    slab(f'PV divider {gy}', Z, 21.2, gy, 8.8, 0.22, 0.02, 16.62, 16.72, cap, -1)

# Rear Deck Backup Co-Witness Notch & Twin Tritium Alignment Pips (visible in ADS!)
slab('Rear backup witness deck', Z, 28.1, 0.0, 3.0, 12.0, 0.6, 14.5, 16.3, cap, 0.10)
for wy in (-2.6, 2.6):
    disc(f'Witness tritium pip {wy}', X, wy, 15.45, 0.45, 29.45, 29.88, tritium, b=-1, n=20)
# Rear diagonal machined chamfer grip grooves on rear starboard flank & rear corner
for kx in (22.6, 24.4, 26.2):
    pts_g = [(kx, 8.2), (kx + 0.80, 8.2), (kx + 1.75, 12.6), (kx + 0.95, 12.6)]
    extr(f'Rear grip rib stbd_{kx}', Y, pts_g, 18.0, 18.55, cap, 0.04)
for kx in (25.6, 27.1):
    pts_g = [(kx, 8.4), (kx + 0.72, 8.4), (kx + 1.45, 12.4), (kx + 0.73, 12.4)]
    extr(f'Rear grip rib port_{kx}', Y, pts_g, -18.55, -18.0, cap, 0.04)


# ==============================================================================
# 04 | Port Side (-Y): Tactile +/- Keypad + Unobstructed RD-01 Cut-Stencil Nameplate & Rail Clamp
# ==============================================================================
section('04   |   Port Controls, RD-01 Industrial Nameplate & Picatinny Clamp')

# Tactile Rubberized '+' / '-' Brightness Push-Buttons cleanly behind front hood (X = -12.6 .. -1.4)
slab('Keypad anti-snag guard', Y, -7.0, 10.6, 11.0, 5.8, 0.85, -18.58, -17.48, steel, 0.08)
slab('Keypad recess well',     Y, -7.0, 10.6,  9.8, 4.6, 0.55, -18.66, -18.00, cap, 0.04)
for bx, sym in ((-9.4, '+'), (-4.6, '-')):
    slab(f'Button pad {sym}', Y, bx, 10.6, 4.15, 3.85, 0.45, -19.28, -18.30, rubber, 0.14)
    slab(f'Btn sym H {sym}', Y, bx, 10.6, 1.95, 0.46, 0.08, -19.50, -19.20, ink, 0.03)
    if sym == '+':
        slab('Btn sym V +', Y, bx, 10.6, 0.46, 1.95, 0.08, -19.50, -19.20, ink, 0.03)

# Ceramic-matte recessed ID plate 100% UNOBSTRUCTED (X = +0.4 .. +24.6, center +12.5 mm!)
slab('Port ID ceramic plate', Y, 12.5, 10.6, 24.2, 7.1, 0.95, -17.95, -17.30, plate, 0.06)
# Twin micro stainless retention Torx screws flanking the ID plate
for sx in (1.7, 23.3):
    torx_screw(f'ID plate screw {sx}', Y, sx, 10.6, -17.85, -1, 0.84, steel)

# Signature Tri-Stripe '///' Emblem on lower-left of ID field (crimson lead stripe + 2 silver)
for k in range(3):
    kx = 3.2 + k * 1.18
    extr(f'ID tri-stripe {k}', Y,
         [(kx, 8.05), (kx + 0.50, 8.05), (kx + 1.12, 9.55), (kx + 0.62, 9.55)],
         -18.14, -17.92, red_ink if k == 0 else ink, 0.015)

# Authentic Cut-Stencil Industrial Typography (100% unobstructed: RD-01 / 1X 2 MOA / R020 + QR!)
stencil_on_port('RD-01',      9.6, 11.95, -17.96, 2.85, ink,   depth=0.14, tracking=0.22, side=-1)
stencil_on_port('1X / 2 MOA', 12.2,  8.85, -17.96, 1.12, smoke, depth=0.12, tracking=0.18, side=-1)
stencil_on_port('R020',       19.6,  8.85, -17.96, 0.95, smoke, depth=0.11, tracking=0.16, side=-1)

# Micro DataMatrix 2D Barcode Square (7x7 crisp etched modules right of RD-01!)
qr_bits = [
    '1010101',
    '1101010',
    '1011001',
    '1100110',
    '1001011',
    '1110100',
    '1111111',
]
q0x, q0z, qs = 18.2, 13.15, 0.39
for r_idx, row in enumerate(qr_bits):
    for c_idx, ch in enumerate(row):
        if ch == '1':
            slab(f'QR_{r_idx}_{c_idx}', Y,
                 q0x + c_idx * qs, q0z - r_idx * qs, qs * 0.90, qs * 0.90, 0.0,
                 -18.10, -17.92, smoke, -1)

# ==============================================================================
# 04b | Flush Low-Profile MIL-STD-1913 Picatinny Clamp & Twin Cross-Bolts (Z = -4.5 .. +6.8)
# Note: Z = 0.0 is the exact Picatinny rail crown contact plane (matching legacy Z=0!)
# ==============================================================================
# Rail Saddle Base (sits cleanly at Z = 0.0 with chamfered Picatinny dovetail grip down to -4.5 mm)
rail_prof = [
    (-14.6, -4.4), (-11.2, -4.4), (-10.6, -2.6), (-12.0, -1.0), (-10.6, 0.0),
    ( 10.6,  0.0), ( 12.0, -1.0), ( 10.6, -2.6), ( 11.2, -4.4), ( 14.6, -4.4),
    ( 16.8, -1.8), ( 16.8,  2.8), ( 15.8,  4.8),
    (-15.8,  4.8), (-16.8,  2.8), (-16.8, -1.8),
]
extr('Picatinny rail saddle', X, rail_prof, -26.2, 26.2, cap, 0.16)

# Center recoil cross-lug (inside rail slot, Z = -2.4 .. +0.2 mm)
slab('Picatinny recoil lug', Z, 0.0, 0.0, 5.2, 21.0, 0.3, -2.2, 0.4, steel, 0.08)

# Port Side Clamping Jaw Bar with Twin Recessed Torx T20 Cross-Bolts & Datum Strip
jaw_prof = [
    (-24.8, -3.6), (24.8, -3.6), (25.6, -2.2), (25.6, 3.8),
    (24.0, 5.4), (-24.0, 5.4), (-25.6, 3.8), (-25.6, -2.2),
]
extr('Port rail clamp bar', Y, jaw_prof, -18.85, -16.4, cap, 0.18)
# Recessed center lightening pocket + micro tri-stripe on clamp bar
slab('Clamp relief recess', Y, 0.0, 0.2, 16.4, 2.6, 0.55, -18.92, -18.55, plate, 0.05)
for k in range(3):
    kx = -2.0 + k * 1.45
    extr(f'Clamp micro-stripe {k}', Y,
         [(kx, -0.55), (kx + 0.52, -0.55), (kx + 1.05, 0.95), (kx + 0.53, 0.95)],
         -19.04, -18.88, red_ink if k == 0 else silver, 0.015)

# Twin recessed Torx T20 rail cross-bolts with satin titanium thrust washers!
for bx in (-16.8, 16.8):
    disc(f'Clamp washer {bx}', Y, bx, 0.4, 3.25, -19.25, -18.40, body, 0.08, 48)
    ring(f'Clamp turned ring {bx}', Y, bx, 0.4, 2.95, 2.30, -19.35, -19.15, steel, 0.03, 48)
    torx_screw(f'Clamp cross-bolt {bx}', Y, bx, 0.4, -19.25, -1, 2.10, silver)

# Laser-etched rail datum legend on upper port clamp shoulder
stencil_on_port('•020/R•', 0.0, 3.85, -18.86, 1.15, smoke, depth=0.10, total_width=13.4, side=-1)

# Starboard opposing clamp rail skirt + cross-bolt threaded bosses
extr('Starboard rail clamp skirt', Y, jaw_prof, 16.4, 18.65, cap, 0.18)
for bx in (-16.8, 16.8):
    disc(f'Starboard bolt nut {bx}', Y, bx, 0.4, 2.65, 18.40, 19.10, steel, 0.08, 36)


# ==============================================================================
# 05 | Starboard Side (+Y) & Top Deck: CR2032 Battery Cap + Windage/Elevation Turrets
# ==============================================================================
section('05   |   CR2032 Side Battery Cap & 1 MOA Click Turrets')

# 5a) Side-Loading CR2032 Threaded Battery Cap (X = +12.8, Z = 10.2, Y = +18.4..+21.4, Ø 13.0 mm)
bat_cx, bat_cz = 12.8, 10.0
disc('Battery boss housing', Y, bat_cx, bat_cz, 6.95, 17.8, 19.6, cap, 0.15, 64)
ring('Battery IPX8 O-ring',  Y, bat_cx, bat_cz, 6.70, 6.20, 19.52, 19.75, seal, 0.03, 64)
# 36-tooth radial knurled titanium-grey coin-slot cap!
knurl_pts = []
for i in range(72):
    ang = i * tau / 72
    rr = 6.55 if (i % 2 == 0) else 6.18
    knurl_pts.append((bat_cx + rr * cos(ang), bat_cz + rr * sin(ang)))
bat_cap = extr('CR2032 knurled battery cap', Y, knurl_pts, 19.68, 21.35, armor, 0.05)
# Beveled outer cap face with deep coin-driver slot
cap_face = disc('CR2032 cap crown', Y, bat_cx, bat_cz, 5.75, 21.15, 21.75, steel, -1, 56)
coin_slot = slab('__coin_slot', Y, bat_cx, bat_cz, 8.8, 1.45, 0.25, 20.65, 22.4, steel, -1)
subtract(cap_face, coin_slot)
finish(cap_face, 0.06, 2)
# Crisp laser-etched 'CR2032 +' legend above & below coin slot
stencil_on_port('CR2032', bat_cx, bat_cz + 2.55, 21.76, 1.10, ink, depth=0.09, tracking=0.18, side=+1)
stencil_on_port('+',      bat_cx, bat_cz - 2.45, 21.76, 1.35, red_ink, depth=0.09, side=+1)

# 5b) Starboard Windage 1 MOA Click Turret (X = -7.8, Z = 10.6, Y = +18.2..+20.2, Ø 8.2 mm)
w_cx, w_cz = -7.8, 10.6
ring('Windage protective collar', Y, w_cx, w_cz, 4.35, 3.25, 17.8, 19.95, cap, 0.08, 48)
w_dial = disc('Windage click dial', Y, w_cx, w_cz, 3.15, 18.4, 19.72, brass_dial, -1, 40)
w_slot = slab('__w_slot', Y, w_cx, w_cz, 4.6, 0.78, 0.12, 19.15, 20.2, brass_dial, -1)
subtract(w_dial, w_slot)
finish(w_dial, 0.04, 2)
# Micro radial click tick marks around windage collar
for ti in range(12):
    ang = ti * tau / 12
    tx, tz = w_cx + 3.82 * cos(ang), w_cz + 3.82 * sin(ang)
    disc(f'W_tick_{ti}', Y, tx, tz, 0.18, 19.92, 20.04, ink, -1, 10)
stencil_on_port('R', w_cx - 5.6, w_cz, 18.42, 1.45, ink, depth=0.10, side=+1)

# 5c) Top Rear Elevation 1 MOA Click Turret (X = +10.2, Y = +10.6, Z = 16.4..17.8, Ø 7.6 mm)
# Strictly <= 17.8 mm so it stays cleanly below the Z=18.8 mm lower window edge in ADS!
e_cx, e_cy = 10.2, 10.6
ring('Elevation protective collar', Z, e_cx, e_cy, 3.95, 2.95, 16.6, 17.80, cap, 0.07, 48)
e_dial = disc('Elevation click dial', Z, e_cx, e_cy, 2.85, 16.8, 17.68, brass_dial, -1, 40)
e_slot = slab('__e_slot', Z, e_cx, e_cy, 0.76, 4.2, 0.12, 17.20, 18.1, brass_dial, -1)
subtract(e_dial, e_slot)
finish(e_dial, 0.04, 2)
for ti in range(12):
    ang = ti * tau / 12
    tx, ty = e_cx + 3.48 * cos(ang), e_cy + 3.48 * sin(ang)
    disc(f'E_tick_{ti}', Z, tx, ty, 0.16, 17.78, 17.88, ink, -1, 10)
stencil_on_top('UP', e_cx + 0.6, e_cy - 5.3, 17.45, 1.35, ink, depth=0.09, rot_z=90.0)

# Top deck subtle serial/model micro mark on port top shoulder (symmetric with elevation turret!)
slab('Top port accent strip', Z, 10.2, -10.6, 8.4, 2.2, 0.45, 17.25, 17.58, plate, 0.04)
slab('Top port crimson dot',  Z, 10.2, -10.6, 5.2, 0.72, 0.15, 17.55, 17.72, red_ink, 0.02)

# Convert all CURVE lettering objects to self-contained meshes (portable without external dependencies)
for ob in list(scene.objects):
    if ob.type == 'CURVE':
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ob.select_set(False)


# ==============================================================================
# 06 | Broad Strip Studio Lighting & Precision Camera Rig (Cycles OptiX GPU)
# ==============================================================================
studio = section('06   |   Broad strip studio lighting')
world = bpy.data.worlds.new('Pearl grey tent')
scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.58, 0.64, 0.72, 1.0)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.56

def softbox(label, pos, width, height, energy, tint, target=(0, 0, 22)):
    dat = bpy.data.lights.new(label, 'AREA')
    dat.color = tint; dat.shape = 'RECTANGLE'
    dat.size = width; dat.size_y = height; dat.energy = energy
    o = link(bpy.data.objects.new(label, dat))
    o.location = pos
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()

softbox('Key | silk',               (-68, -88, 128), 152, 66, 225000, (1.00, 0.97, 0.94))
softbox('Right | cool rim strip',   ( 68,  66,  92), 130, 22, 235000, (0.76, 0.88, 1.00))
softbox('Top | broad highlight',    ( 12,  46, 146), 125, 88, 108000, (1.00, 0.99, 0.98))
softbox('Port | machined edge',     ( 52, -106, 28),  92, 82,  82000, (0.86, 0.93, 1.00))
softbox('Starboard | turret fill',  ( 42,  106, 36),  92, 82,  86000, (0.94, 0.96, 1.00))
softbox('Front | dichroic sheen',   (-118, -36, 56),  64, 88,  92000, (0.82, 0.96, 0.98), target=(-21, 0, 32))
softbox('Rear | ADS edge kicker',   ( 116, -24, 58),  44, 72,  74000, (0.98, 0.94, 0.88), target=(-15, 0, 28))
softbox('Return | under clamp',     (-38, -52, -74), 124, 38,  48000, (0.88, 0.94, 1.00))
softbox('Glint | glass reflection', (-92,  62,  66),  42, 16,  38000, (0.76, 1.00, 0.94), target=(-21, 0, 32))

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
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.denoising_use_gpu = False
scene.cycles.adaptive_threshold = 0.015
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '8'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.12

def view(name, vec, scale, width, height, center=(0, 0, 21.5), persp=False):
    ca = bpy.data.cameras.new(name)
    camera = link(bpy.data.objects.new(name, ca))
    ca.clip_end = 2500.0; ca.clip_start = 0.4
    dist = 320.0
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
# Tuned for 59.8 x 55.6 x 47.6 mm envelope centered cleanly with generous studio breathing room
cams['hero']   = view('01 • Front quarter',   (-0.96, -1.08, 0.40), 106.0, 2800, 2100, ( 0.0, 0.0, 19.5), True)
cams['legacy'] = cams['hero']
cams['side']   = view('02 • Port side',       ( 0.00, -1.00, 0.00),  84.0, 2100, 1650, ( 0.0, 0.0, 21.5), False)
cams['front']  = view('03 • Front face',      (-1.00,  0.00, 0.00),  78.0, 1950, 1650, ( 0.0, 0.0, 21.5), False)
cams['top']    = view('04 • Top plan',        ( 0.00,  0.00, 1.00),  84.0, 2100, 1650, ( 0.0, 0.0, 21.5), False)
cams['ads']    = view('05 • ADS shooter eye', ( 1.00,  0.00, 0.00),  76.0, 1600, 1360, ( 0.0, 0.0, 25.0), True)
cams['rear']   = view('06 • Rear starboard',  ( 1.04,  1.02, 0.46), 106.0, 1920, 1440, ( 0.0, 0.0, 19.5), True)
cams['optics'] = view('07 • Optics macro',    (-0.88, -0.58, 0.36),  56.0, 1710, 1290, (-14.0, 0.0, 27.5), True)
cams['mid']    = view('08 • Controls & ID',   (-0.08, -1.00, 0.18),  56.0, 1710, 1290, (  5.5, -12.0, 8.8), True)

def setview(name):
    scene.camera, scene.render.resolution_x, scene.render.resolution_y = cams[name]
    scene.cycles.samples = 64 if name in ('hero', 'optics', 'mid', 'ads') else 48
    scene.render.filepath = str(work / (name + '.png'))

# Print exact RD-01 bounding box sanity telemetry
all_pts = []
for g in scene.collection.children:
    if g in (reference, studio):
        continue
    for o in g.objects:
        if o.type == 'MESH':
            deps = bpy.context.evaluated_depsgraph_get()
            eo = o.evaluated_get(deps)
            me = eo.to_mesh()
            for v in me.vertices:
                p = eo.matrix_world @ v.co
                all_pts.append((p.x, p.y, p.z))
            eo.to_mesh_clear()
import numpy as np
arr = np.array(all_pts)
mn, mx = arr.min(0), arr.max(0)
print(f'RD01_BOUNDS min={np.round(mn,2).tolist()} max={np.round(mx,2).tolist()} size={np.round(mx-mn,2).tolist()}', flush=True)

setview('hero')
scene.render.filepath = '//RD-01.png'
bpy.ops.wm.save_as_mainfile(filepath=str(src / 'RD01_concept.blend'), relative_remap=False)

render_list = requested_views if requested_views else list(cams.keys())
for name in render_list:
    print(f'Rendering RD-01 view: {name}', flush=True)
    setview(name)
    for group in list(scene.collection.children):
        if group != studio:
            group.hide_render = (group == reference) != (name == 'legacy')
    bpy.ops.render.render(write_still=True)

print('RD01_CONCEPT_RENDER_DONE', flush=True)
