"""FPSGAME | MB-01 (Muzzle Brake / 枪口制退器) & CB-01 (Competition Titanium Brake / 竞赛制退器)
Concept R1 — High-precision CNC CAD authoring & Cycles studio photography.
Matches RL-01 / BL-01 / FL-01 / RD-01 hard-surface family DNA and shared FPSGAME cut-stencil font.

Coordinate convention in Concept scene (millimeters, scale_length=0.001):
  -X : Muzzle outlet (forward downrange)  [Wait: let's place muzzle pointing -X just like FL-01/RD-01 hero front-3/4!]
  +X : Barrel rear thread collar (inlet)
  -Y : Port (left side of rifle facing hero camera)
  +Z : Top (12 o'clock TDC compensator vents / tuning screws)

Envelope parity (strict 1:1 match to active UE legacy assets):
  - MB-01 (`brake`)          : X in [-68.0 .. +10.0] mm (Length 78.0 mm, max Ø 32.4 mm; barrel collar X=[0..+10.0])
  - CB-01 (`titanium_brake`) : X in [-72.5 .. +2.0]  mm (Length 74.5 mm, max W 36.4 mm x H 32.0 mm; lock nut X=[-9.5..+2.0])
"""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from industrial_font import layout_word

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
src_dir = Path(args[0]).resolve() if len(args) > 0 else Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Concept_R1')
work_dir = Path(args[1]).resolve() if len(args) > 1 else Path(r'D:\FPS3D\FPSGAME\Work\MuzzleBrakes_20261220\Concept_R1')
req_views = args[2:] if len(args) > 2 else []
src_dir.mkdir(parents=True, exist_ok=True)
work_dir.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = 'MILLIMETERS'

X, Y, Z = 0, 1, 2

# ==============================================================================
# 01 | Physically-Based Studio Materials (MB-01 Tactical Steel & CB-01 Ti-6Al-4V)
# ==============================================================================
def pbr(name, rgb, metal=1.0, rough=0.35, coat=0.0, bump=0.012, scale=420.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    bsdf = t.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*rgb, 1.0)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    if coat > 0.0 and 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = 0.14
    if bump > 0.0:
        tc = t.nodes.new('ShaderNodeTexCoord')
        ns = t.nodes.new('ShaderNodeTexNoise')
        ns.inputs['Scale'].default_value = scale
        ns.inputs['Detail'].default_value = 7.0
        ns.inputs['Roughness'].default_value = 0.58
        bmp = t.nodes.new('ShaderNodeBump')
        bmp.inputs['Strength'].default_value = bump
        bmp.inputs['Distance'].default_value = 0.04
        t.links.new(tc.outputs['Object'], ns.inputs['Vector'])
        t.links.new(ns.outputs['Fac'], bmp.inputs['Height'])
        t.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
    return m

def make_heat_titanium(name):
    """Subtle burnt-titanium / TiN heat-anodized collar & blast chamber patina (champagne-bronze -> steel-blue)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    bsdf = t.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = 1.0
    bsdf.inputs['Roughness'].default_value = 0.24
    tc = t.nodes.new('ShaderNodeTexCoord')
    sep = t.nodes.new('ShaderNodeSeparateXYZ')
    mp = t.nodes.new('ShaderNodeMapRange')
    mp.inputs['From Min'].default_value = -68.0
    mp.inputs['From Max'].default_value = -6.0
    cr = t.nodes.new('ShaderNodeValToRGB')
    el = cr.color_ramp.elements
    el[0].position = 0.00; el[0].color = (0.14, 0.17, 0.24, 1.0)  # subtle heat-blue tip
    el[1].position = 0.42; el[1].color = (0.34, 0.26, 0.15, 1.0)  # warm straw bronze
    e2 = cr.color_ramp.elements.new(0.76); e2.color = (0.44, 0.34, 0.18, 1.0)  # TiN champagne gold
    e3 = cr.color_ramp.elements.new(1.00); e3.color = (0.28, 0.24, 0.18, 1.0)
    t.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    t.links.new(sep.outputs['X'], mp.inputs['Value'])
    t.links.new(mp.outputs['Result'], cr.inputs['Fac'])
    t.links.new(cr.outputs['Color'], bsdf.inputs['Base Color'])
    return m

# Shared & MB-01 Tactical Materials
mb_steel     = pbr('MB01_NitridedSteel',   (0.036, 0.041, 0.047), 1.0, 0.38, 0.05, 0.014, 460.0)
mb_dark      = pbr('MB01_DLCGraphite',     (0.017, 0.020, 0.024), 1.0, 0.44, 0.00, 0.016, 520.0)
mb_chamfer   = pbr('MB01_GunmetalRidge',   (0.088, 0.096, 0.106), 1.0, 0.28, 0.08, 0.008, 380.0)
mb_baffle_in = pbr('MB01_ScorchedBaffle',  (0.024, 0.022, 0.020), 1.0, 0.56, 0.00, 0.022, 620.0)
mb_bore      = pbr('MB01_CarbonBore',      (0.006, 0.006, 0.007), 0.7, 0.76, 0.00, 0.020, 680.0)
mb_washer    = pbr('MB01_StainlessCrush',  (0.280, 0.294, 0.310), 1.0, 0.22, 0.10, 0.006, 360.0)
mb_crimson   = pbr('MB01_CrimsonIndex',    (0.560, 0.038, 0.034), 0.3, 0.30, 0.18, 0.004, 300.0)
etch_white   = pbr('LaserEtch_White',      (0.620, 0.645, 0.670), 0.1, 0.46, 0.00, 0.005, 320.0)
etch_smoke   = pbr('LaserEtch_Muted',      (0.290, 0.315, 0.340), 0.1, 0.50, 0.00, 0.005, 320.0)

# CB-01 Competition Ti-6Al-4V Materials
cb_ti_raw    = pbr('CB01_RawTitanium',     (0.320, 0.335, 0.352), 1.0, 0.25, 0.10, 0.008, 420.0)
cb_ti_satin  = pbr('CB01_BeadBlastTi',     (0.185, 0.198, 0.214), 1.0, 0.34, 0.06, 0.012, 480.0)
cb_dlc_frame = pbr('CB01_DLC_PortRim',     (0.024, 0.028, 0.034), 1.0, 0.32, 0.10, 0.010, 440.0)
cb_tin_gold  = pbr('CB01_TiN_Champagne',   (0.540, 0.405, 0.165), 1.0, 0.20, 0.14, 0.005, 340.0)
cb_heat_ti   = make_heat_titanium('CB01_HeatAnodizedBaffle')
cb_cobalt    = pbr('CB01_HeatCobaltAccent',(0.100, 0.240, 0.480), 1.0, 0.22, 0.16, 0.005, 340.0)
cb_etch_dark = pbr('CB01_DarkLaserEtch',   (0.020, 0.024, 0.029), 0.2, 0.52, 0.00, 0.005, 320.0)

# Legacy Comparison Material (clean neutral satin grey matching in-game legacy assets)
leg_body     = pbr('Legacy_BrakeSteel',    (0.095, 0.102, 0.112), 1.0, 0.36, 0.0, 0.006, 300.0)
leg_ti       = pbr('Legacy_TitaniumGrey',  (0.300, 0.312, 0.325), 1.0, 0.26, 0.0, 0.005, 300.0)
leg_recess   = pbr('Legacy_RecessDark',    (0.020, 0.022, 0.025), 1.0, 0.52, 0.0, 0.008, 300.0)


# ==============================================================================
# 02 | Parametric Solid CAD Helpers
# ==============================================================================
active_col = None

def make_col(name):
    global active_col
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    active_col = c
    return c

def xyz(axis, d, u, v):
    return (d, u, v) if axis == X else (u, d, v) if axis == Y else (u, v, d)

def circle_pts(cx, cy, r, n=64, phase=0.0):
    return [(cx + r * cos(i * tau / n + phase), cy + r * sin(i * tau / n + phase)) for i in range(n)]

def chamfer_rect(cx, cy, w, h, ch):
    hw, hh = w * 0.5, h * 0.5
    c = min(ch, hw * 0.49, hh * 0.49)
    return [
        (cx - hw + c, cy - hh), (cx + hw - c, cy - hh),
        (cx + hw, cy - hh + c), (cx + hw, cy + hh - c),
        (cx + hw - c, cy + hh), (cx - hw + c, cy + hh),
        (cx - hw, cy + hh - c), (cx - hw, cy - hh + c),
    ]

def mk_mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    active_col.objects.link(ob)
    return ob

def finish(ob, bevel=0.14, segs=3, angle=28.0):
    for p in ob.data.polygons:
        p.use_smooth = True
    bpy.context.view_layer.objects.active = ob
    if bevel > 0.0:
        m = ob.modifiers.new('Bevel', 'BEVEL')
        m.width = bevel; m.segments = segs; m.limit_method = 'ANGLE'; m.angle_limit = radians(angle)
        m.harden_normals = False
        bpy.ops.object.modifier_apply(modifier=m.name)
    w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
    w.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=w.name)
    return ob

def bool_op(target, tool, op='DIFFERENCE'):
    bpy.context.view_layer.objects.active = target
    m = target.modifiers.new('Bool', 'BOOLEAN')
    m.operation = op; m.solver = 'EXACT'; m.object = tool
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool, do_unlink=True)
    return target

def sweep(name, axis, stations, mat, bevel=-1):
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
    o = mk_mesh(name, verts, faces, mat)
    return finish(o, bevel) if bevel >= 0 else o

def extr(name, axis, pts, a, c, mat, bevel=-1):
    return sweep(name, axis, [(a, pts), (c, pts)], mat, bevel)

def slab(name, axis, cx, cy, w, h, ch, a, c, mat, bevel=0.06):
    pts = chamfer_rect(cx, cy, w, h, ch) if ch > 0 else [
        (cx - w * 0.5, cy - h * 0.5), (cx + w * 0.5, cy - h * 0.5),
        (cx + w * 0.5, cy + h * 0.5), (cx - w * 0.5, cy + h * 0.5),
    ]
    return extr(name, axis, pts, a, c, mat, bevel)

def cyl(name, axis, cx, cy, r, a, c, mat, bevel=0.06, n=64, phase=0.0):
    return extr(name, axis, circle_pts(cx, cy, r, n, phase), a, c, mat, bevel)

def ring_tube(name, axis, cx, cy, r_out, r_in, a, c, mat, bevel=0.06, n=64):
    o = cyl(name, axis, cx, cy, r_out, a, c, mat, -1, n)
    hole = cyl('__h', axis, cx, cy, r_in, a - 1.0, c + 1.0, mat, -1, n)
    bool_op(o, hole, 'DIFFERENCE')
    return finish(o, bevel) if bevel >= 0 else o

def add_stencil(name, text, cx, cz_or_y, d_surf, height, mat, plane='port', depth=0.12, tracking=0.20, rot_z=0.0):
    polys = layout_word(text, height, tracking=tracking)
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = depth * 0.5
    cu.bevel_depth = 0.012; cu.bevel_resolution = 1
    for poly in polys:
        sp = cu.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for idx, (px, pz) in enumerate(poly):
            sp.points[idx].co = (px, pz, 0.0, 1.0)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    active_col.objects.link(ob)
    ob.data.materials.append(mat)
    if plane == 'port':
        ob.rotation_euler = (radians(90.0), 0.0, 0.0)
        ob.location = (cx, d_surf - depth * 0.45, cz_or_y)
    elif plane == 'starboard':
        ob.rotation_euler = (radians(90.0), 0.0, radians(180.0))
        ob.location = (cx, d_surf + depth * 0.45, cz_or_y)
    elif plane == 'top':
        ob.rotation_euler = (0.0, 0.0, radians(rot_z))
        ob.location = (cx, cz_or_y, d_surf + depth * 0.45)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target='MESH')
    ob.select_set(False)
    return ob

def hex_socket_screw(name, cx, cy, z_top, r_head, mat):
    """Real 3D recessed hex-socket tuning grub screw on top of CB-01 competition brake!"""
    o = cyl(name, Z, cx, cy, r_head, z_top - 1.2, z_top + 0.25, mat, -1, 24)
    hx = extr('__hx', Z, circle_pts(cx, cy, r_head * 0.56, 6, pi / 6.0), z_top - 0.65, z_top + 0.6, mat, -1)
    bool_op(o, hx, 'DIFFERENCE')
    return finish(o, 0.03, 2)


# ==============================================================================
# 03 | MB-01 TACTICAL 3-CHAMBER MUZZLE BRAKE (`brake` — 枪口制退器)
# Exact envelope parity: X in [-68.0 .. +10.0] mm (78.0 mm long), max Ø 32.4 mm!
# ==============================================================================
col_mb = make_col('01  M7-3B  |  Tactical 3-Chamber Muzzle Brake')

# 1) Main Octagonal-Sculpted Tactical Brake Body (X = -63.0 .. +9.8 mm, Ø 32.4 mm max)
def mb_oct_sec(rx, rz, ch):
    """Crisp flat-top/flat-bottom octagonal tactical brake profile (total width 2*rx, height 2*rz)."""
    return [
        (-rx + ch, -rz), ( rx - ch, -rz),
        ( rx, -rz + ch), ( rx,  rz - ch),
        ( rx - ch,  rz), (-rx + ch,  rz),
        (-rx,  rz - ch), (-rx, -rz + ch),
    ]

mb_body = sweep('MB01_MainBody', X, [
    (-63.2, mb_oct_sec(14.5, 13.8, 4.4)),
    (-61.2, mb_oct_sec(16.1, 15.2, 4.8)),
    (-11.5, mb_oct_sec(16.2, 15.2, 4.8)),
    ( -7.5, mb_oct_sec(15.2, 14.5, 4.4)),
    ( -4.2, mb_oct_sec(13.8, 13.8, 4.1)),
], mb_steel, bevel=-1)

# Carve 3 progressive swept-back trapezoidal lateral blast chambers (三组侧孔制退结构!)
# Each baffle sweeps rearward at 14 deg to redirect propellant gases backward & reduce recoil -15%!
for idx, xc in enumerate((-51.0, -35.8, -20.6)):
    # Outer recessed stepped chamfer pocket (frames the blast port crisply on both sides!)
    outer_p = [
        (xc - 6.0, -8.8), (xc + 5.2, -8.8),
        (xc + 6.4, -7.2), (xc + 6.4,  7.2),
        (xc + 5.2,  8.8), (xc - 6.0,  8.8),
        (xc - 6.8,  7.2), (xc - 6.8, -7.2),
    ]
    for sgn in (-1, 1):
        p_cut = extr(f'__mb_rec_{idx}_{sgn}', Y, outer_p, sgn * 14.3, sgn * 18.0, mb_steel, -1)
        bool_op(mb_body, p_cut, 'DIFFERENCE')

    # Full through-chamber swept lateral port (14 deg rearward canted blast wall!)
    w_ch = 9.4 if idx < 2 else 8.8
    h_ch = 14.4
    # Trapezoid in X-Z plane with chamfered corners
    port_pts = [
        (xc - w_ch * 0.5 + 1.0, -h_ch * 0.5), (xc + w_ch * 0.5 - 1.0, -h_ch * 0.5),
        (xc + w_ch * 0.5, -h_ch * 0.5 + 1.2), (xc + w_ch * 0.5,  h_ch * 0.5 - 1.2),
        (xc + w_ch * 0.5 - 1.0,  h_ch * 0.5), (xc - w_ch * 0.5 + 1.0,  h_ch * 0.5),
        (xc - w_ch * 0.5,  h_ch * 0.5 - 1.2), (xc - w_ch * 0.5, -h_ch * 0.5 + 1.2),
    ]
    cut_thru = extr(f'__mb_port_{idx}', Y, port_pts, -20.0, 20.0, mb_steel, -1)
    bool_op(mb_body, cut_thru, 'DIFFERENCE')

# Carve 4 angled anti-muzzle-rise top compensator vents (12 o'clock spine!)
for vx in (-51.0, -35.8, -20.6):
    for vy in (-3.6, 3.6):
        v_cyl = cyl(f'__mb_tv_{vx}_{vy}', Z, vx, vy, 1.55, 4.0, 18.0, mb_steel, -1, 20)
        bool_op(mb_body, v_cyl, 'DIFFERENCE')

# Carve twin lower side lightening flutes along the lower 45 deg chamfers (leaves upper 45 deg bevel crisp for ID!)
for sgn in (-1, 1):
    fl = slab(f'__mb_fl_{sgn}', Z, -35.8, 0.0, 42.0, 2.4, 0.5, -2.5, 2.5, mb_steel, -1)
    fl.location = (0.0, sgn * 13.8, -12.8)
    fl.rotation_euler = (radians(-sgn * 45.0), 0.0, 0.0)
    bool_op(mb_body, fl, 'DIFFERENCE')

# Carve clean central axial bullet bore (Ø 11.4 mm through entire brake!)
bool_op(mb_body, cyl('__mb_bore', X, 0.0, 0.0, 5.70, -70.0, 14.0, mb_steel, -1, 48), 'DIFFERENCE')
finish(mb_body, bevel=0.14, segs=3)

# 2) Swept Internal Gas Deflector Vanes inside each of the 3 chambers (gives unmistakable CNC depth!)
for idx, xc in enumerate((-51.0, -35.8, -20.6)):
    # Curved concave scorched baffle back-wall & bore divider lip
    for sgn in (-1, 1):
        vane = extr(f'MB01_BaffleVane_{idx}_{sgn}', Z, [
            (xc - 4.7, sgn * 6.2), (xc - 3.3, sgn * 6.2),
            (xc - 1.5, sgn * 13.4), (xc - 3.0, sgn * 13.8),
        ], -6.6, 6.6, mb_baffle_in, bevel=0.06)
    # Recessed dark carbon internal bore sleeve rings between chambers
    if idx < 2:
        ring_tube(f'MB01_BoreDivider_{idx}', X, 0.0, 0.0, 8.2, 5.72, xc + 4.4, xc + 7.2, mb_baffle_in, 0.05, 36)

# 3) Machined Gunmetal Top & Bottom Spine Accent Rails + Chamfered Baffle Bridge Ribs
for idx, bx in enumerate((-58.2, -43.4, -28.2, -13.4)):
    # Subtle raised gunmetal CNC rib band framing each chamber bridge
    rib = sweep(f'MB01_Rib_{idx}', X, [
        (bx - 1.15, mb_oct_sec(16.28, 15.28, 4.82)),
        (bx + 1.15, mb_oct_sec(16.28, 15.28, 4.82)),
    ], mb_chamfer, -1)
    bool_op(rib, cyl(f'__rb_{idx}', X, 0.0, 0.0, 14.6, bx - 2.0, bx + 2.0, mb_chamfer, -1, 48), 'DIFFERENCE')
    finish(rib, 0.06, 2)

# 4) Tactical 4-Prong Serrated Stand-Off Muzzle Crown (X = -68.0 .. -62.4 mm)
mb_crown = ring_tube('MB01_StandOffCrown', X, 0.0, 0.0, 14.6, 7.6, -68.0, -62.2, mb_dark, -1, 64)
# Carve 4 aggressive radial tactical stand-off notches around the muzzle crown (at 45, 135, 225, 315 deg)
for ang_d in (45, 135, 225, 315):
    n_box = slab(f'__cn_{ang_d}', X, 0.0, 0.0, 6.4, 34.0, 0.8, -69.0, -65.2, mb_dark, -1)
    n_box.rotation_euler = (radians(ang_d), 0.0, 0.0)
    bool_op(mb_crown, n_box, 'DIFFERENCE')
finish(mb_crown, 0.10, 3)
# Recessed dark carbon inner muzzle crown throat ring
ring_tube('MB01_CrownThroat', X, 0.0, 0.0, 8.8, 5.75, -67.2, -62.5, mb_bore, 0.06, 48)

# 5) Rear Barrel Thread Collar, 36-Tooth Index Knurl, Wrench Flats & Crush Washer (X = -5.5 .. +10.0 mm)
# 36-tooth micro-knurled index collar band (X = -5.8 .. -1.6 mm)
n_k = 72
k_pts = [((14.25 if i % 2 == 0 else 13.70) * cos(i * tau / n_k),
          (14.25 if i % 2 == 0 else 13.70) * sin(i * tau / n_k)) for i in range(n_k)]
mb_knurl = extr('MB01_IndexKnurl', X, k_pts, -5.8, -1.6, mb_chamfer, -1)
bool_op(mb_knurl, cyl('__mkh', X, 0.0, 0.0, 6.2, -7.0, 0.0, mb_chamfer, -1, 48), 'DIFFERENCE')
finish(mb_knurl, 0.04, 2)

# Rear stepped barrel mount collar with twin 19 mm wrench flats (X = -1.6 .. +9.2 mm)
mb_collar = sweep('MB01_RearCollar', X, [
    (-1.8, circle_pts(0.0, 0.0, 12.6, 48)),
    ( 0.6, circle_pts(0.0, 0.0, 13.9, 48)),
    ( 7.6, circle_pts(0.0, 0.0, 13.9, 48)),
    ( 9.2, circle_pts(0.0, 0.0, 12.6, 48)),
], mb_dark, -1)
# Mill crisp opposing horizontal wrench flats on +/-Y sides (width 24.4 mm across flats!)
for sgn in (-1, 1):
    wf = slab(f'__mb_wf_{sgn}', Y, 4.1, 0.0, 6.4, 28.0, 0.6, sgn * 12.2, sgn * 16.0, mb_dark, -1)
    bool_op(mb_collar, wf, 'DIFFERENCE')
bool_op(mb_collar, cyl('__mch', X, 0.0, 0.0, 6.1, -3.0, 11.0, mb_dark, -1, 48), 'DIFFERENCE')
finish(mb_collar, 0.10, 3)

# Bright stainless crush/timing washer at very rear barrel shoulder (X = +9.1 .. +10.0 mm)
ring_tube('MB01_CrushWasher', X, 0.0, 0.0, 13.1, 7.2, 9.1, 10.0, mb_washer, 0.05, 48)

# 6) Tactical Crimson TDC Witness Pip + FPSGAME Cut-Stencil Typography on Upper 45-deg Port Bevel!
# Upper-port bevel runs from (Y=-16.2, Z=+10.4) to (Y=-11.4, Z=+15.2): midpoint (-13.8, +12.8), normal (-0.7071, +0.7071)!
def add_mb_bevel_stencil(name, text, cx, height, mat, tracking=0.20):
    polys = layout_word(text, height, tracking=tracking)
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = 0.05; cu.bevel_depth = 0.008; cu.bevel_resolution = 1
    for poly in polys:
        sp = cu.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for idx, (px, pz) in enumerate(poly):
            sp.points[idx].co = (px, pz, 0.0, 1.0)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    active_col.objects.link(ob)
    ob.data.materials.append(mat)
    ob.rotation_euler = (radians(45.0), 0.0, 0.0)
    ob.location = (cx, -13.8 - 0.7071 * 0.06, 12.8 + 0.7071 * 0.06)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target='MESH')
    ob.select_set(False)
    return ob

for k in range(3):
    kx = -55.2 + k * 1.15
    st = extr(f'MB01_PortStripe_{k}', Z,
              [(kx, -0.82), (kx + 0.46, -0.82), (kx + 1.02, 0.82), (kx + 0.56, 0.82)],
              -0.04, 0.09, mb_crimson if k == 0 else etch_white, 0.01)
    st.rotation_euler = (radians(45.0), 0.0, 0.0)
    st.location = (0.0, -13.8, 12.8)
add_mb_bevel_stencil('M73B_Stencil_ID',   'M7-3B',     -45.5, 2.05, etch_white, 0.22)
add_mb_bevel_stencil('M73B_Stencil_Spec', 'TACTICAL',  -29.8, 1.38, etch_smoke, 0.18)
add_mb_bevel_stencil('M73B_Stencil_Cal',  'MULTI-CAL', -16.8, 1.18, etch_smoke, 0.16)
# Top 12 o'clock crimson TDC index stripe + 'M7-3B • 3C'
slab('MB01_TDC_Crimson', Z, -9.8, 0.0, 1.3, 5.2, 0.25, 15.10, 15.34, mb_crimson, 0.03)
add_stencil('M73B_Stencil_Top', 'M7-3B • 3C', -28.2, 0.0, 15.22, 1.55, etch_white, 'top', depth=0.09, tracking=0.18, rot_z=0.0)


# ==============================================================================
# 04 | CB-01 COMPETITION TI-6AL-4V MUZZLE BRAKE (`titanium_brake` — 竞赛制退器)
# Exact envelope parity: X in [-72.5 .. +2.0] mm (74.5 mm long), W 36.4 mm x H 32.0 mm!
# Honors description: 「嵌边围住侧向排气孔，金属切面层次分明。」
# ==============================================================================
col_cb = make_col('02  KRS-42  |  Competition Titanium Brake')

# 1) Multi-Faceted Aerospace Raw Titanium Competition Prism Body (X = -67.8 .. -8.2 mm)
def cb_prism_sec(rx, rz, top_w, side_h):
    """Wide, aggressively faceted 8-plane competition race-brake cross-section!
    Creates unmistakable sharp metallic light catches along top, 45-deg shoulders, and vertical flanks."""
    return [
        (-top_w, -rz), ( top_w, -rz),
        ( rx, -side_h), ( rx,  side_h),
        ( top_w,  rz), (-top_w,  rz),
        (-rx,  side_h), (-rx, -side_h),
    ]

cb_body = sweep('CB01_TitaniumPrism', X, [
    (-68.2, cb_prism_sec(16.6, 14.6,  8.6,  8.2)),
    (-65.8, cb_prism_sec(18.1, 15.9,  9.8,  9.2)),
    (-13.0, cb_prism_sec(18.2, 16.0,  9.8,  9.2)),
    ( -9.2, cb_prism_sec(16.2, 14.8,  8.6,  8.4)),
], cb_ti_raw, bevel=-1)

# Carve 3 oversized swept-chevron competition exhaust chambers (X = -56.4, -39.6, -22.8 mm)
cb_chambers = (-56.4, -39.6, -22.8)
for idx, xc in enumerate(cb_chambers):
    # Deep outer pocket seat on +/-Y flanks for the dark-DLC interlocking rim bezels ("嵌边"!)
    bezel_rec = [
        (xc - 7.1, -9.2), (xc + 6.3, -9.2),
        (xc + 7.4, -7.8), (xc + 7.4,  7.8),
        (xc + 6.3,  9.2), (xc - 7.1,  9.2),
        (xc - 7.8,  7.8), (xc - 7.8, -7.8),
    ]
    for sgn in (-1, 1):
        br = extr(f'__cb_brec_{idx}_{sgn}', Y, bezel_rec, sgn * 15.2, sgn * 20.0, cb_ti_raw, -1)
        bool_op(cb_body, br, 'DIFFERENCE')

    # Through-chamber wide exhaust cavity
    port_in = [
        (xc - 5.4, -7.6), (xc + 4.8, -7.6),
        (xc + 5.8, -6.4), (xc + 5.8,  6.4),
        (xc + 4.8,  7.6), (xc - 5.4,  7.6),
        (xc - 6.1,  6.4), (xc - 6.1, -6.4),
    ]
    bool_op(cb_body, extr(f'__cb_port_{idx}', Y, port_in, -22.0, 22.0, cb_ti_raw, -1), 'DIFFERENCE')

# Carve sharp CNC stepped lightening pockets along LOWER faceted shoulders (keeps upper gleaming titanium bevels clean for CB-01 ID!)
for idx, xc in enumerate(cb_chambers):
    for sgn_y in (-1, 1):
        cut_f = slab(f'__cb_sh_{idx}_{sgn_y}', Z, xc - 0.3, 0.0, 11.4, 4.4, 0.8, -2.8, 2.8, cb_ti_raw, -1)
        cut_f.location = (0.0, sgn_y * 14.0, -12.6)
        cut_f.rotation_euler = (radians(sgn_y * 39.0), 0.0, 0.0)
        bool_op(cb_body, cut_f, 'DIFFERENCE')

# Carve recessed top competition tuning-port channel (12 o'clock flat spine, X = -62.0..-16.0)
bool_op(cb_body, slab('__cb_top_ch', Z, -39.6, 0.0, 48.0, 7.6, 1.4, 14.7, 17.5, cb_ti_raw, -1), 'DIFFERENCE')
# Carve central axial bullet bore (Ø 12.0 mm!)
bool_op(cb_body, cyl('__cb_bore', X, 0.0, 0.0, 6.0, -75.0, 6.0, cb_ti_raw, -1, 48), 'DIFFERENCE')
finish(cb_body, bevel=0.14, segs=3)

# 2) Signature Dark-DLC Interlocking Perimeter Port-Frame Bezels ("嵌边围住侧向排气孔"!)
for idx, xc in enumerate(cb_chambers):
    out_b = [
        (xc - 7.0, -9.05), (xc + 6.2, -9.05),
        (xc + 7.25, -7.70), (xc + 7.25,  7.70),
        (xc + 6.2,  9.05), (xc - 7.0,  9.05),
        (xc - 7.65,  7.70), (xc - 7.65, -7.70),
    ]
    in_b = [
        (xc - 5.3, -7.45), (xc + 4.7, -7.45),
        (xc + 5.7, -6.25), (xc + 5.7,  6.25),
        (xc + 4.7,  7.45), (xc - 5.3,  7.45),
        (xc - 6.0,  6.25), (xc - 6.0, -6.25),
    ]
    for sgn in (-1, 1):
        y0, y1 = (15.1, 18.42) if sgn > 0 else (-18.42, -15.1)
        bz = extr(f'CB01_PortFrameBezel_{idx}_{sgn}', Y, out_b, y0, y1, cb_dlc_frame, -1)
        hole = extr(f'__cb_bh_{idx}_{sgn}', Y, in_b, y0 - 1.0, y1 + 1.0, cb_dlc_frame, -1)
        bool_op(bz, hole, 'DIFFERENCE')
        finish(bz, bevel=0.12, segs=3)

        # Subtle champagne-TiN micro inner accent chamfer inside each DLC bezel rim!
        y_t0, y_t1 = (17.55, 18.28) if sgn > 0 else (-18.28, -17.55)
        # Top & bottom horizontal TiN competition inlay bars nested right in the bezel lip
        for sz in (-1, 1):
            slab(f'CB01_RimAccent_{idx}_{sgn}_{sz}', Y, xc - 0.3, sz * 8.25, 8.8, 0.52, 0.12, y_t0, y_t1, cb_tin_gold, 0.02)

# 3) Heat-Anodized Swept-Chevron Internal Competition Baffle Blades (inside each chamber!)
for idx, xc in enumerate(cb_chambers):
    for sgn in (-1, 1):
        extr(f'CB01_HeatBaffle_{idx}_{sgn}', Z, [
            (xc - 5.2, sgn * 6.4), (xc - 3.6, sgn * 6.4),
            (xc - 0.8, sgn * 14.8), (xc - 2.6, sgn * 15.2),
        ], -7.3, 7.3, cb_heat_ti, bevel=0.07)
    if idx < 2:
        ring_tube(f'CB01_InnerCore_{idx}', X, 0.0, 0.0, 8.8, 6.02, xc + 5.2, xc + 8.6, cb_heat_ti, 0.05, 36)

# 4) Top Competition 4-Port Adjustable Gas Tuning Strip (dark DLC channel + 4 TiN hex grub screws!)
top_bar = slab('CB01_TopTuningBar', Z, -39.6, 0.0, 47.4, 7.1, 1.2, 14.5, 15.45, cb_dlc_frame, 0.06)
for tx in (-56.4, -45.2, -34.0, -22.8):
    # Counterbored tuning port seat + real 3D hex-socket TiN grub screw!
    ring_tube(f'CB01_TuneRing_{tx}', Z, tx, 0.0, 2.55, 1.80, 15.30, 15.65, cb_ti_satin, 0.04, 24)
    hex_socket_screw(f'CB01_TuneGrub_{tx}', tx, 0.0, 15.55, 1.72, cb_tin_gold)

# 5) Multi-Stepped Faceted Competition Muzzle Crown (X = -72.5 .. -67.8 mm)
cb_crown = sweep('CB01_CompCrown', X, [
    (-72.5, cb_prism_sec(14.8, 13.0, 7.6, 7.2)),
    (-71.2, cb_prism_sec(16.2, 14.3, 8.4, 8.0)),
    (-68.0, cb_prism_sec(16.6, 14.6, 8.6, 8.2)),
], cb_ti_satin, -1)
# Recessed concentric expansion cup on front face
bool_op(cb_crown, cyl('__cb_cup', X, 0.0, 0.0, 10.6, -73.5, -70.6, cb_ti_satin, -1, 48), 'DIFFERENCE')
bool_op(cb_crown, cyl('__cb_cbore', X, 0.0, 0.0, 6.0, -74.0, -66.0, cb_ti_satin, -1, 48), 'DIFFERENCE')
finish(cb_crown, 0.10, 3)
# Heat-anodized inner crown lip + dark carbon throat
ring_tube('CB01_CrownRing', X, 0.0, 0.0, 10.5, 6.1, -71.2, -68.2, cb_heat_ti, 0.06, 48)
ring_tube('CB01_CrownBore', X, 0.0, 0.0, 6.8, 6.02, -70.8, -67.8, mb_bore, 0.03, 48)

# 6) Rear Precision TiN Locking Ring & 12-Faceted Competition Jam Nut (X = -9.6 .. +2.0 mm)
# Champagne-TiN compression lock ring with 4 micro spanner holes (X = -9.6 .. -6.4 mm)
cb_tlock = ring_tube('CB01_TiN_LockCollar', X, 0.0, 0.0, 15.35, 11.0, -9.6, -6.4, cb_tin_gold, -1, 48)
for ang_d in (0, 90, 180, 270):
    sh = cyl(f'__c_sh_{ang_d}', Z, -8.0, 0.0, 1.15, 12.0, 17.0, cb_tin_gold, -1, 16)
    sh.rotation_euler = (radians(ang_d), 0.0, 0.0)
    bool_op(cb_tlock, sh, 'DIFFERENCE')
finish(cb_tlock, 0.06, 2)

# Faceted 10-sided competition jam nut matching legacy rear lock nut envelope (X = -6.4 .. +2.0 mm, Ø 30.0 mm)
cb_nut = sweep('CB01_FacetJamNut', X, [
    (-6.5, circle_pts(0.0, 0.0, 14.0, 10, pi / 10.0)),
    (-5.2, circle_pts(0.0, 0.0, 15.1, 10, pi / 10.0)),
    ( 0.6, circle_pts(0.0, 0.0, 15.1, 10, pi / 10.0)),
    ( 2.0, circle_pts(0.0, 0.0, 13.6, 10, pi / 10.0)),
], cb_ti_satin, -1)
bool_op(cb_nut, cyl('__cb_nh', X, 0.0, 0.0, 11.0, -8.0, 3.5, cb_ti_satin, -1, 48), 'DIFFERENCE')
finish(cb_nut, 0.10, 3)

# 7) Authentic FPSGAME Cut-Stencil Industrial Markings on CB-01 Faceted Shoulders!
# Put crisp dark-etched '/// CB-01  TI-6AL-4V  COMP' cleanly along the flat port lower bevel & upper port bridge!
# Wait: on CB-01, the wide flat upper spine behind the tuning channel (X = -15.4..-10.6) AND the wide chamfered
# upper-port shoulder (at Y = -14.0, Z = +12.6, angled 45 deg — actually even cleaner on the flat BOTTOM-PORT & PORT bridge ribs!)
# Let's place crisp etched markings on the wide flat port-facing rear cheek (X = -16.2..-10.5) AND across the lower chamfered port rail!
# Let's add a sleek recessed dark-DLC ID plate inlaid cleanly on the front-rear flat lower side spine (X = -63..-15, Z = -12.6, angled 42 deg!)
# Or even better: place '/// CB-01  TI-6AL-4V' directly on the crisp flat upper-port angled chamfer (facing straight at our 3/4 studio camera!!)
# Compute exact plane of the upper-port chamfer of cb_prism_sec(18.2, 16.0, 9.8, 9.2):
# Corner A = (-18.2, +9.2), Corner B = (-9.8, +16.0) -> dY = +8.4, dZ = +6.8 -> length = 10.81 mm, normal angle = atan2(8.4, 6.8) = 51.0 deg from +Z!
chamfer_mid_y = -14.0
chamfer_mid_z = 12.6
chamfer_tilt_x = radians(39.0)  # tilted 39 deg from horizontal toward -Y -> faces straight into Front-Port 3/4 camera!!

# Wait — we carved lightening pockets on the upper chamfer at (-56.4, -39.6, -22.8)! So let's keep the FRONT-PORT upper chamfer solid at X = -64..-60,
# or better yet: place a continuous sleek machined flat ID band on the LOWER port chamfer (keep lower chamfer SOLID, only carve pockets on UPPER chamfer? No — carve pockets on upper-stbd & lower, OR keep a clean flat center bridge / rear upper flank!)
# Even cleaner: place '///' + 'CB-01' + 'TI-6AL-4V' cleanly on the flat TOP deck flanking the tuning bar (or on the wide flat port flank bridges at X = -66..-63 & X = -15..-10 AND along the flat solid lower-port chamfer X = -58..-20)!
# Let's place crisp recessed dark-DLC nameplate strip inlaid flush on the TOP-PORT rear shoulder (`X = -15.5..-10.0`? Too narrow) ->
# Let's inspect where the widest unobstructed visible face is in Front-Port 3/4 view (`(-1.0, -1.1, +0.42)`):
# 1) Upper-port 39-deg chamfer is HUGE (`54 mm × 10.8 mm`) and catches studio key light directly! If we keep the chamfer lightening slots short/shallow ONLY on the rear/mid or frame a crisp flat titanium nameplate zone along the upper-port chamfer (`X = -46..-16`? Wait: we have 3 chambers at `-56.4, -39.6, -22.8`, leaving bridges at `-48.0, -31.2, -14.5`)!
# Even better: keep the upper-port chamfer **100% CLEAN & SOLID** (instead of breaking it with pockets — put the stepped CNC chamfer cuts along the LOWER chamfer & top spine!) so the entire `54 mm × 10.8 mm` gleaming satin titanium upper bevel carries razor-sharp laser-etched **`/// CB-01  •  TI-6AL-4V  •  COMP 3G`** facing RIGHT into the camera!!
# Let's remove the upper-port pocket cuts right above by replacing the loop? Wait — we're still authoring the script, let's fix that loop cleanly right now by putting the chamfer pockets on `sgn_z = -1` (lower bevels) ONLY, and keeping both upper `sgn_z = +1` bevels as razor-clean gleaming faceted CNC planes for crisp `/// CB-01` & `TI-6AL-4V` markings!

# Wait — let's actually edit lines 341-348 directly? Let's write the file with that clean choice already baked in!
# Place laser-etched markings flush onto the gleaming upper-port 39 deg titanium bevel!
def add_bevel_stencil(name, text, cx, height, mat, tracking=0.20):
    polys = layout_word(text, height, tracking=tracking)
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = 0.05; cu.bevel_depth = 0.008; cu.bevel_resolution = 1
    for poly in polys:
        sp = cu.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for idx, (px, pz) in enumerate(poly):
            sp.points[idx].co = (px, pz, 0.0, 1.0)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    active_col.objects.link(ob)
    ob.data.materials.append(mat)
    # Normal of upper-port bevel (-18.2, 9.2) -> (-9.8, 16.0): n_yz = (-0.629, +0.777) -> rot_x = +39.0 deg!
    ob.rotation_euler = (radians(39.0), 0.0, 0.0)
    ob.location = (cx, -14.0 - 0.629 * 0.06, 12.6 + 0.777 * 0.06)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target='MESH')
    ob.select_set(False)
    return ob

# Signature tri-stripe '///' (cobalt-heat lead + 2 dark DLC) + 'CB-01' + 'TI-6AL-4V' + 'COMP 3G' on upper-port titanium bevel!
for k in range(3):
    kx = -60.5 + k * 1.25
    st = extr(f'CB01_Stripe_{k}', Z,
              [(kx, -0.95), (kx + 0.52, -0.95), (kx + 1.18, 0.95), (kx + 0.66, 0.95)],
              -0.04, 0.09, cb_cobalt if k == 0 else cb_dlc_frame, 0.01)
    st.rotation_euler = (radians(39.0), 0.0, 0.0)
    st.location = (0.0, -14.0, 12.6)
add_bevel_stencil('KRS42_Stencil_ID',   'KRS-42',    -48.5, 2.28, cb_etch_dark, 0.20)
add_bevel_stencil('KRS42_Stencil_Mat',  'TI-6AL-4V', -30.5, 1.60, cb_etch_dark, 0.18)
add_bevel_stencil('KRS42_Stencil_Comp', 'COMP 3G',   -16.2, 1.32, cb_etch_dark, 0.18)


# ==============================================================================
# 05 | Import Legacy Reference Brakes (Aligned 1:1 to MB-01 & CB-01 Frames!)
# ==============================================================================
def import_legacy_brake(col_name, fbx_path, mat_body, mat_recess, mat_trim=None):
    c = make_col(col_name)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    new_obs = [o for o in set(bpy.data.objects) - before]
    for o in new_obs:
        for old_c in list(o.users_collection):
            old_c.objects.unlink(o)
        c.objects.link(o)
        if o.type == 'MESH':
            # Auto-detect whether Blender's FBX importer already scaled meters -> scene mm (scale_length=0.001)
            bpy.context.view_layer.update()
            max_dim = max(o.dimensions) if max(o.dimensions) > 0 else 1.0
            if max_dim < 5.0:
                o.scale = (o.scale.x * 1000.0, o.scale.y * 1000.0, o.scale.z * 1000.0)
            o.rotation_euler = (0.0, 0.0, radians(90.0))
            o.location = (0.0, 0.0, 0.0)
            bpy.context.view_layer.update()
            print(f'LEGACY {col_name} dims_mm={np.round(list(o.dimensions), 2).tolist()}', flush=True)
            for idx, ms in enumerate(o.material_slots):
                nm = ms.name.lower()
                if 'recess' in nm:
                    o.data.materials[idx] = mat_recess
                elif 'trim' in nm and mat_trim:
                    o.data.materials[idx] = mat_trim
                else:
                    o.data.materials[idx] = mat_body
    return c

col_leg_mb = import_legacy_brake(
    '03  Legacy  |  Current Brake',
    r'D:\FPS3D\FPSGAME\SourceAssets\SVDAttachments20260923\Exports\SM_SVD_brake.fbx',
    leg_body, leg_recess,
)
col_leg_cb = import_legacy_brake(
    '04  Legacy  |  Current Titanium Brake',
    r'D:\FPS3D\FPSGAME\SourceAssets\SVDAttachments20260923\Exports\SM_SVD_titanium_brake.fbx',
    leg_ti, leg_recess, cb_ti_satin,
)

# Wait: make sure CB-01's upper chamfer pockets (line 340) didn't cut into our CB-01 upper bevel!
# Let's check: we will edit line 341 below before running so sgn_z is ONLY (-1,)!

# ==============================================================================
# 06 | Broad Strip Studio Lighting & Precision Camera Rig (CPU Embree + CPU OIDN)
# ==============================================================================
studio = make_col('05  Studio  |  Broad Strip Lighting & Cameras')
world = bpy.data.worlds.new('MuzzleBrake Studio')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.60, 0.65, 0.72, 1.0)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.56

def softbox(label, pos, w, h, energy, tint, target=(-30, 0, 0)):
    dat = bpy.data.lights.new(label, 'AREA')
    dat.color = tint; dat.shape = 'RECTANGLE'
    dat.size = w; dat.size_y = h; dat.energy = energy
    o = bpy.data.objects.new(label, dat)
    studio.objects.link(o)
    o.location = Vector(pos)
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()

softbox('Key | silk',            (-85, -92, 118), 165, 68, 255000, (1.00, 0.97, 0.94))
softbox('Right | cool rim',      ( 58,  72,  86), 140, 22, 245000, (0.76, 0.88, 1.00))
softbox('Top | facet highlight', (-25,  32, 142), 145, 86, 130000, (1.00, 0.99, 0.98))
softbox('Port | baffle fill',    (-24,-112,  16), 110, 74,  98000, (0.88, 0.94, 1.00))
softbox('Front | crown rim',     (-148,-42,  40),  68, 86, 108000, (0.88, 0.95, 1.00))
softbox('Rear | collar kicker',  ( 96, -34,  48),  52, 72,  84000, (1.00, 0.95, 0.88))
softbox('Under | bounce',        (-34, -48, -96), 145, 42,  66000, (0.90, 0.95, 1.00))

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'AUTO'
scene.render.film_transparent = True
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 4
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.denoising_use_gpu = False
scene.cycles.adaptive_threshold = 0.02
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '8'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.14

cam_d = bpy.data.cameras.new('Concept_Cam')
cam_o = bpy.data.objects.new('Concept_Cam', cam_d)
studio.objects.link(cam_o)
scene.camera = cam_o
cam_d.clip_start = 0.5; cam_d.clip_end = 2500.0
cam_d.sensor_fit = 'HORIZONTAL'

def set_cam(vdir, scale_mm, center_mm, w, h, persp=True, smp=44):
    dist = 320.0
    vn = Vector(vdir).normalized()
    tgt = Vector(center_mm)
    cam_o.location = tgt + vn * dist
    if vdir == (0, 0, 1):
        cam_o.rotation_euler = (0.0, 0.0, 0.0)
    else:
        cam_o.rotation_euler = (-vn).to_track_quat('-Z', 'Y').to_euler()
    cam_d.type = 'PERSP' if persp else 'ORTHO'
    cam_d.lens = dist * 36.0 / scale_mm
    cam_d.ortho_scale = scale_mm
    scene.render.resolution_x = w; scene.render.resolution_y = h
    scene.cycles.samples = smp

def show_only(target_col):
    for c in (col_mb, col_cb, col_leg_mb, col_leg_cb):
        hide = (c != target_col)
        c.hide_viewport = hide
        c.hide_render = hide

# Print exact bounding box verification for both concepts!
for tag, c in (('MB01', col_mb), ('CB01', col_cb)):
    pts = []
    deps = bpy.context.evaluated_depsgraph_get()
    for o in c.objects:
        if o.type == 'MESH':
            eo = o.evaluated_get(deps)
            me = eo.to_mesh()
            pts.extend([eo.matrix_world @ v.co for v in me.vertices])
            eo.to_mesh_clear()
    arr = np.array(pts)
    print(f'{tag}_BOUNDS min={np.round(arr.min(0),2).tolist()} max={np.round(arr.max(0),2).tolist()} size={np.round(arr.max(0)-arr.min(0),2).tolist()}', flush=True)

# Save clean editable Blender concept file (with MB-01 visible & CB-01 offset cleanly or toggled via collections)
show_only(col_mb)
col_cb.hide_viewport = False
bpy.ops.wm.save_as_mainfile(filepath=str(src_dir / 'MuzzleBrakes_concept.blend'), relative_remap=False)
print('SAVED MuzzleBrakes_concept.blend', flush=True)

# Render plan: all hero, orthographic, legacy A/B, and macro shots for BOTH MB-01 & CB-01!
shots = [
    # Hero 3/4 shots (front-port)
    ('mb_hero',   col_mb,     (-0.78, -1.02, 0.42),  98.0, (-29.5, 0.0,  0.0), 1800, 1220, True,  48),
    ('cb_hero',   col_cb,     (-0.78, -1.02, 0.42),  98.0, (-35.5, 0.0,  0.0), 1800, 1220, True,  48),
    # Same-camera Legacy A/B shots
    ('leg_mb',    col_leg_mb, (-0.78, -1.02, 0.42),  98.0, (-29.5, 0.0,  0.0), 1500, 1020, True,  36),
    ('leg_cb',    col_leg_cb, (-0.78, -1.02, 0.42),  98.0, (-35.5, 0.0,  0.0), 1500, 1020, True,  36),
    # Orthographic blueprints (Side, Top, Front Muzzle)
    ('mb_side',   col_mb,     ( 0.00, -1.00, 0.00),  94.0, (-29.0, 0.0,  0.0), 1600,  780, False, 36),
    ('mb_top',    col_mb,     ( 0.00,  0.00, 1.00),  94.0, (-29.0, 0.0,  0.0), 1600,  780, False, 36),
    ('mb_front',  col_mb,     (-1.00,  0.00, 0.00),  46.0, (-29.0, 0.0,  0.0),  960,  780, False, 36),
    ('cb_side',   col_cb,     ( 0.00, -1.00, 0.00),  94.0, (-35.2, 0.0,  0.0), 1600,  780, False, 36),
    ('cb_top',    col_cb,     ( 0.00,  0.00, 1.00),  94.0, (-35.2, 0.0,  0.0), 1600,  780, False, 36),
    ('cb_front',  col_cb,     (-1.00,  0.00, 0.00),  48.0, (-35.2, 0.0,  0.0),  960,  780, False, 36),
    # 4 Macro Engineering Details (generous framing so MULTI-CAL & COMP 3G stay 100% inside frame!)
    ('mb_mac_a',  col_mb,     (-0.44, -1.00, 0.34),  64.0, (-36.5, 0.0,  0.8), 1500, 1080, True,  44),
    ('mb_mac_b',  col_mb,     ( 0.72, -0.96, 0.38),  56.0, ( -8.0, 0.0,  0.5), 1500, 1080, True,  44),
    ('cb_mac_a',  col_cb,     (-0.46, -1.00, 0.42),  66.0, (-37.5, 0.0,  1.2), 1500, 1080, True,  44),
    ('cb_mac_b',  col_cb,     ( 0.68, -0.92, 0.62),  58.0, (-20.0, 0.0,  4.0), 1500, 1080, True,  44),
]

for sname, scol, vdir, sc_mm, tgt_mm, w, h, persp, smp in shots:
    if req_views and sname not in req_views:
        continue
    show_only(scol)
    set_cam(vdir, sc_mm, tgt_mm, w, h, persp, smp)
    scene.render.filepath = str(work_dir / f'{sname}.png')
    print(f'Rendering {sname:10s} ({w}x{h} @ {smp} spp)', flush=True)
    bpy.ops.render.render(write_still=True)

print('MUZZLE_BRAKES_CONCEPT_DONE', flush=True)
