"""FPSGAME | 12-Gauge Shotgun Exclusive Muzzles Upgrade — Concept R1
Four cohesive Special-tier CNC hard-surface designs matching M7-3B / KRS-42 / VEX-30M / BPG-18M family DNA:
  1) CK-12F (`shotgun_choke` — 收束器): Precision extended wad-stripper choke (118.0 x 31.2 x 29.2 mm, Z_min=-13.6)
  2) BC-12V (`shotgun_birdcage_flash_hider` — 鸟笼消焰器): 5-slot tactical breacher birdcage + internal burnt-Ti diffuser (78.0 x 34.4 x 30.8 mm, Z_min=-13.6)
  3) SV-12X (`shotgun_suppressor` — 散弹枪消音器): 4-segment modular Salvo-12 eccentric suppressor (242.0 x 48.0 x 70.0 mm) + SV-12X-LP low-profile tube-fit variant (242.0 x 66.0 x 27.2 mm, Z_min=-13.6)
  4) DB-12W (`shotgun_duckbill` — 鸭舌收束器): 5-axis CNC flared horizontal duckbill + Ti cheek plates + internal splitter ribs (110.0 x 68.0 x 27.2 mm, Z_min=-13.6)

Coordinate convention (millimeters, scale_length=0.001):
  -X : Muzzle outlet (forward downrange)
  +X : Barrel rear mount collar (X = +2.0 mm rear overlap matching UE -0.2 cm)
  -Y : Port side (facing hero studio camera)
  +Z : Top (12 o'clock; Super90 Extended Tube clearance plane sits at Z = -13.98 mm)
"""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import json
import sys
import bpy, bmesh
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sup_dir = here.parent / 'Suppressors_20261220'
sys.path.insert(0, str(sup_dir))
from industrial_font import layout_word

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
src_dir = Path(args[0]).resolve() if len(args) > 0 else Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Concept_R1')
work_dir = Path(args[1]).resolve() if len(args) > 1 else Path(r'D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Concept_R1')
req_views = args[2:] if len(args) > 2 else []
render_dir = work_dir / 'Renders'
legacy_fbx_dir = Path(r'D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Audit\LegacyFBX')

src_dir.mkdir(parents=True, exist_ok=True)
render_dir.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = 'MILLIMETERS'

X, Y, Z = 0, 1, 2

# ==============================================================================
# 01 | Calibrated Special-Tier Hard-Surface PBR Materials (Linear Studio AgX)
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

def make_heat_titanium(name, x0=-116.0, x1=-40.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    bsdf = t.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = 1.0
    bsdf.inputs['Roughness'].default_value = 0.24
    tc = t.nodes.new('ShaderNodeTexCoord')
    sep = t.nodes.new('ShaderNodeSeparateXYZ')
    mp = t.nodes.new('ShaderNodeMapRange')
    mp.inputs['From Min'].default_value = x0
    mp.inputs['From Max'].default_value = x1
    cr = t.nodes.new('ShaderNodeValToRGB')
    el = cr.color_ramp.elements
    el[0].position = 0.00; el[0].color = (0.14, 0.21, 0.34, 1.0)  # heat-blued crown
    el[1].position = 0.42; el[1].color = (0.37, 0.27, 0.14, 1.0)  # straw bronze
    e2 = cr.color_ramp.elements.new(0.76); e2.color = (0.50, 0.37, 0.17, 1.0)  # champagne gold
    e3 = cr.color_ramp.elements.new(1.00); e3.color = (0.28, 0.25, 0.21, 1.0)
    t.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    t.links.new(sep.outputs['X'], mp.inputs['Value'])
    t.links.new(mp.outputs['Result'], cr.inputs['Fac'])
    t.links.new(cr.outputs['Color'], bsdf.inputs['Base Color'])
    return m

m_steel    = pbr('SG_4140_NitridedSteel',  (0.068, 0.075, 0.084), 1.0, 0.35, 0.06, 0.013, 460.0)
m_dlc      = pbr('SG_DLC_ArmorBlack',      (0.032, 0.037, 0.045), 1.0, 0.32, 0.10, 0.011, 480.0)
m_gunmetal = pbr('SG_GunmetalChamfer',     (0.155, 0.168, 0.184), 1.0, 0.27, 0.09, 0.008, 400.0)
m_ti_satin = pbr('SG_Ti6Al4V_Satin',       (0.325, 0.342, 0.364), 1.0, 0.30, 0.08, 0.009, 440.0)
m_ti_raw   = pbr('SG_Ti6Al4V_Brushed',     (0.470, 0.488, 0.512), 1.0, 0.23, 0.12, 0.006, 380.0)
m_stain    = pbr('SG_StainlessHardware',   (0.600, 0.618, 0.640), 1.0, 0.19, 0.12, 0.005, 340.0)
m_tin      = pbr('SG_TiN_ChampagneGold',   (0.610, 0.455, 0.185), 1.0, 0.19, 0.15, 0.005, 340.0)
m_bore     = pbr('SG_CarbonBore',          (0.007, 0.007, 0.009), 0.7, 0.76, 0.00, 0.018, 660.0)
m_crimson  = pbr('SG_CrimsonIndex',        (0.580, 0.042, 0.038), 0.25, 0.28, 0.16, 0.004, 300.0)
m_cobalt   = pbr('SG_CobaltAccent',        (0.105, 0.260, 0.520), 1.0, 0.22, 0.16, 0.005, 340.0)
m_etch_lt  = pbr('SG_LaserEtchWhite',      (0.700, 0.725, 0.750), 0.10, 0.44, 0.00, 0.004, 320.0)
m_etch_dk  = pbr('SG_LaserEtchDark',       (0.022, 0.026, 0.032), 0.18, 0.50, 0.00, 0.004, 320.0)
m_heat_ck  = make_heat_titanium('SG_HeatTi_CK', -116.0, -78.0)
m_heat_bc  = make_heat_titanium('SG_HeatTi_BC', -76.0, -24.0)
m_heat_sv  = make_heat_titanium('SG_HeatTi_SV', -240.0, -210.0)
m_heat_db  = make_heat_titanium('SG_HeatTi_DB', -108.0, -56.0)

m_legacy   = pbr('Legacy_ShotgunGrey',     (0.110, 0.118, 0.128), 1.0, 0.38, 0.00, 0.008, 300.0)

# ==============================================================================
# 02 | Parametric Solid CAD Helpers (Clean BMesh + EXACT Boolean + Auto Bevel)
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
    c = min(ch, hw * 0.48, hh * 0.48)
    return [
        (cx - hw + c, cy - hh), (cx + hw - c, cy - hh),
        (cx + hw, cy - hh + c), (cx + hw, cy + hh - c),
        (cx + hw - c, cy + hh), (cx - hw + c, cy + hh),
        (cx - hw, cy + hh - c), (cx - hw, cy - hh + c),
    ]

def asym_oct_pts(ry, z_bot, z_top, ch_top, ch_bot=None):
    if ch_bot is None:
        ch_bot = ch_top
    return [
        (-ry + ch_bot, z_bot), ( ry - ch_bot, z_bot),
        ( ry, z_bot + ch_bot), ( ry, z_top - ch_top),
        ( ry - ch_top, z_top), (-ry + ch_top, z_top),
        (-ry, z_top - ch_top), (-ry, z_bot + ch_bot),
    ]

def mk_mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    active_col.objects.link(ob)
    ob.data.materials.append(mat)
    return ob

def finish(ob, bevel=0.0, segs=2):
    if bevel > 0.0:
        mod = ob.modifiers.new('Bevel', 'BEVEL')
        mod.width = bevel
        mod.segments = segs
        mod.limit_method = 'ANGLE'
        mod.angle_limit = radians(26.0)
        mod.harden_normals = False
        mod.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
    me = ob.data
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    if hasattr(me, 'set_sharp_from_angle'):
        me.set_sharp_from_angle(angle=radians(36.0))
    me.update()
    return ob

def bool_op(dst, cutter, op='DIFFERENCE'):
    mod = dst.modifiers.new('Bool', 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.context.view_layer.objects.active = dst
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return dst

def sweep(name, axis, sections, mat, bevel=0.0, segs=2, cap=True):
    verts, faces = [], []
    n = len(sections[0][1])
    for d, pts in sections:
        assert len(pts) == n
        for u, v in pts:
            verts.append(xyz(axis, d, u, v))
    for k in range(len(sections) - 1):
        a, b = k * n, (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
    if cap:
        faces.append(tuple(range(n - 1, -1, -1)))
        base = (len(sections) - 1) * n
        faces.append(tuple(range(base, base + n)))
    ob = mk_mesh(name, verts, faces, mat)
    return finish(ob, bevel, segs) if bevel >= 0.0 else ob

def extr(name, axis, pts, d0, d1, mat, bevel=0.0, segs=2):
    return sweep(name, axis, [(d0, pts), (d1, pts)], mat, bevel, segs)

def slab(name, axis, cu, cv, w, h, ch, d0, d1, mat, bevel=0.0, segs=2):
    return extr(name, axis, chamfer_rect(cu, cv, w, h, ch), d0, d1, mat, bevel, segs)

def cyl(name, axis, cu, cv, r, d0, d1, mat, bevel=0.0, n=48, phase=0.0):
    return extr(name, axis, circle_pts(cu, cv, r, n, phase), d0, d1, mat, bevel)

def ring_tube(name, axis, cu, cv, r_out, r_in, d0, d1, mat, bevel=0.0, n=64, phase=0.0):
    ob = cyl(name, axis, cu, cv, r_out, d0, d1, mat, -1, n, phase)
    cut = cyl(f'__{name}_in', axis, cu, cv, r_in, min(d0, d1) - 1.5, max(d0, d1) + 1.5, mat, -1, n, phase)
    bool_op(ob, cut, 'DIFFERENCE')
    return finish(ob, bevel, 2) if bevel >= 0.0 else ob

def knurl_ring(name, x0, x1, r_out, r_in, teeth, mat, bevel=0.04):
    n = teeth * 2
    pts = [((r_out if i % 2 == 0 else r_out - 0.55) * cos(i * tau / n),
            (r_out if i % 2 == 0 else r_out - 0.55) * sin(i * tau / n)) for i in range(n)]
    ob = extr(name, X, pts, x0, x1, mat, -1)
    bool_op(ob, cyl(f'__{name}_h', X, 0.0, 0.0, r_in, x0 - 1.5, x1 + 1.5, mat, -1, 48), 'DIFFERENCE')
    return finish(ob, bevel, 2)

def add_hex_bolt(name, axis, loc, r_head, depth, mat):
    """True 3D CNC socket-head cap screw with real recessed hexagonal socket."""
    ob = cyl(name, axis, 0.0, 0.0, r_head, 0.0, depth, mat, -1, 24)
    sock = extr(f'__{name}_hx', axis, circle_pts(0.0, 0.0, r_head * 0.54, 6), depth * 0.35, depth + 0.6, mat, -1)
    bool_op(ob, sock, 'DIFFERENCE')
    finish(ob, 0.08, 2)
    ob.location = Vector(loc)
    return ob

def add_stencil(name, text, height, loc, rot_deg, mat, tracking=0.20, depth=0.06):
    polys = layout_word(text, height, tracking=tracking)
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = depth; cu.bevel_depth = 0.008; cu.bevel_resolution = 1
    for poly in polys:
        sp = cu.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for idx, (px, pz) in enumerate(poly):
            sp.points[idx].co = (px, pz, 0.0, 1.0)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    active_col.objects.link(ob)
    ob.data.materials.append(mat)
    ob.rotation_euler = tuple(radians(a) for a in rot_deg)
    ob.location = Vector(loc)
    return ob

def add_12g_rear_interface(prefix, x_collar_start=-12.0, x_back=2.0, r_collar=13.1, r_bore=9.3):
    """Shared 12-Gauge barrel collar interface (Ø26.2 mm OD, twin wrench flats, stainless crush washer; Z_min >= -13.6 mm)."""
    col_ob = sweep(f'{prefix}_RearCollar', X, [
        (x_collar_start,       circle_pts(0.0, 0.0, r_collar + 0.45, 48)),
        (x_collar_start + 2.0, circle_pts(0.0, 0.0, r_collar + 0.20, 48)),
        (x_back - 1.2,         circle_pts(0.0, 0.0, r_collar, 48)),
        (x_back - 0.8,         circle_pts(0.0, 0.0, r_collar - 0.4, 48)),
    ], m_dlc, -1)
    for sgn in (-1, 1):
        wf = slab(f'__{prefix}_wf_{sgn}', Y, (x_collar_start + x_back) * 0.5, 0.0,
                  abs(x_back - x_collar_start) * 0.52, 24.0, 0.5,
                  sgn * (r_collar - 1.1), sgn * (r_collar + 3.5), m_dlc, -1)
        bool_op(col_ob, wf, 'DIFFERENCE')
    bool_op(col_ob, cyl(f'__{prefix}_cb', X, 0.0, 0.0, r_bore, x_collar_start - 2.0, x_back + 2.0, m_dlc, -1, 48), 'DIFFERENCE')
    finish(col_ob, 0.10, 2)
    ring_tube(f'{prefix}_CrushWasher', X, 0.0, 0.0, r_collar - 0.2, r_bore + 0.4, x_back - 0.85, x_back, m_stain, 0.04, 48)
    return col_ob


# ==============================================================================
# 03 | MODEL 01: CK-12F — 收束器 (`shotgun_choke` · Special)
#   Envelope: X in [-116.0, +2.0] mm (L=118.0 mm), W=31.2 mm, Z in [-13.6, +15.6] mm
# ==============================================================================
col_ck = make_col('01_CK12F_Choke')
add_12g_rear_interface('CK12F', x_collar_start=-10.0, x_back=2.0)

# 36-tooth hand-index knurl band + Champagne-TiN calibrated constriction ring (strict Z_min = -13.6 mm)
ck_kn = knurl_ring('CK12F_KnurlRing', -16.2, -10.0, 14.3, 9.4, 36, m_gunmetal, -1)
bool_op(ck_kn, slab('__ck_knf', Z, -13.1, 0.0, 10.0, 40.0, 0.2, -20.0, -13.6, m_gunmetal, -1), 'DIFFERENCE')
finish(ck_kn, 0.04, 2)
tin_ring = sweep('CK12F_TiNCalibBand', X, [
    (-24.2, circle_pts(0.0, 0.0, 14.3, 64)),
    (-23.2, circle_pts(0.0, 0.0, 15.1, 64)),
    (-17.2, circle_pts(0.0, 0.0, 15.1, 64)),
    (-16.2, circle_pts(0.0, 0.0, 14.3, 64)),
], m_tin, -1)
bool_op(tin_ring, cyl('__ck_trh', X, 0.0, 0.0, 9.4, -26.0, -14.0, m_tin, -1, 48), 'DIFFERENCE')
bool_op(tin_ring, slab('__ck_trc', Z, -20.0, 0.0, 20.0, 40.0, 0.2, -20.0, -13.6, m_tin, -1), 'DIFFERENCE')
finish(tin_ring, 0.08, 2)

# Main 8-sided chamfered nitrided choke housing (X = -98.0 .. -24.0 mm, Z_bot = -13.6 mm clears ExtendedTube!)
ck_sec_a = asym_oct_pts(15.6, -13.6, 15.6, 4.4, 3.6)
ck_sec_b = asym_oct_pts(14.8, -13.4, 14.8, 4.0, 3.4)
ck_body = sweep('CK12F_MainBody', X, [
    (-98.0, ck_sec_b),
    (-95.0, ck_sec_a),
    (-26.5, ck_sec_a),
    (-24.0, ck_sec_b),
], m_steel, -1)

# 3 rings x 6 angled wad-stripper gas-bleed ports (18 ports, canted 22 deg rearward, bottom 6 o'clock solid!)
for px in (-41.0, -54.0, -67.0):
    for ang_deg in (-55, -20, 20, 55, 125, 160):
        # Upper/side hemisphere only (leaving bottom keel solid & clean!)
        a = radians(ang_deg)
        p_cut = cyl(f'__ck_p_{px}_{ang_deg}', Z, 0.0, 0.0, 2.15, 6.0, 22.0, m_steel, -1, 20)
        p_cut.rotation_euler = (a - pi * 0.5, radians(-22.0), 0.0)
        p_cut.location = (px, 0.0, 0.0)
        bool_op(ck_body, p_cut, 'DIFFERENCE')

# Machined side lightening channels along port/starboard faces (X = -92 .. -74 mm)
for sgn in (-1, 1):
    fl = slab(f'__ck_fl_{sgn}', Y, -82.5, 0.0, 18.0, 6.4, 1.4, sgn * 14.3, sgn * 17.5, m_steel, -1)
    bool_op(ck_body, fl, 'DIFFERENCE')

# Central 12G choke bore (18.6 mm internal)
bool_op(ck_body, cyl('__ck_bh', X, 0.0, 0.0, 9.3, -100.0, -22.0, m_steel, -1, 48), 'DIFFERENCE')
finish(ck_body, 0.14, 3)

# Satin Ti-6Al-4V precision outer strengthening ribs framing the port cluster (X = -73.5, -33.5)
for idx, rx in enumerate((-73.2, -33.2)):
    rib = sweep(f'CK12F_TiRib_{idx}', X, [
        (rx - 1.5, asym_oct_pts(15.95, -13.6, 15.95, 4.5, 3.6)),
        (rx + 1.5, asym_oct_pts(15.95, -13.6, 15.95, 4.5, 3.6)),
    ], m_ti_satin, -1)
    bool_op(rib, cyl(f'__ck_rh_{idx}', X, 0.0, 0.0, 14.4, rx - 3.0, rx + 3.0, m_ti_satin, -1, 48), 'DIFFERENCE')
    finish(rib, 0.08, 2)

# Front precision choke sleeve & 4-slot wrench crown (X = -116.0 .. -98.0 mm; bottom milled flat at Z=-13.6!)
ck_front = sweep('CK12F_FrontConstrictionSleeve', X, [
    (-116.0, circle_pts(0.0, 0.0, 13.5, 64)),
    (-114.2, circle_pts(0.0, 0.0, 14.4, 64)),
    (-100.0, circle_pts(0.0, 0.0, 14.4, 64)),
    (-98.0,  circle_pts(0.0, 0.0, 13.6, 64)),
], m_ti_satin, -1)
# 4 crisp radial choke-wrench notches on crown face
for ang_d in (0, 90, 180, 270):
    nc = slab(f'__ck_wn_{ang_d}', X, 0.0, 0.0, 4.2, 34.0, 0.5, -117.5, -111.5, m_ti_satin, -1)
    nc.rotation_euler = (radians(ang_d), 0.0, 0.0)
    bool_op(ck_front, nc, 'DIFFERENCE')
# Decorative 16-groove forward grip ring around sleeve (X = -109..-102)
for i in range(16):
    a = i * tau / 16.0
    gc = cyl(f'__ck_fg_{i}', X, 14.8 * cos(a), 14.8 * sin(a), 0.72, -109.0, -102.0, m_ti_satin, -1, 12)
    bool_op(ck_front, gc, 'DIFFERENCE')
bool_op(ck_front, cyl('__ck_fb', X, 0.0, 0.0, 9.8, -118.0, -96.0, m_ti_satin, -1, 48), 'DIFFERENCE')
bool_op(ck_front, slab('__ck_fflat', Z, -107.0, 0.0, 24.0, 40.0, 0.2, -20.0, -13.6, m_ti_satin, -1), 'DIFFERENCE')
finish(ck_front, 0.10, 2)

# Internal stepped mirror-stainless / burnt-Ti constriction funnel (Ø19.0 -> Ø17.5 mm choke taper!)
ck_liner = sweep('CK12F_ConstrictionLiner', X, [
    (-115.6, circle_pts(0.0, 0.0, 10.1, 48)),
    (-100.0, circle_pts(0.0, 0.0, 10.1, 48)),
    (-96.0,  circle_pts(0.0, 0.0, 9.6, 48)),
], m_heat_ck, -1)
# Tapered inner bore cut (narrower at exit = real FULL CHOKE constriction!)
ck_taper_cut = sweep('__ck_tc', X, [
    (-117.0, circle_pts(0.0, 0.0, 8.75, 48)),
    (-103.0, circle_pts(0.0, 0.0, 8.75, 48)),
    (-94.0,  circle_pts(0.0, 0.0, 9.45, 48)),
], m_heat_ck, -1)
bool_op(ck_liner, ck_taper_cut, 'DIFFERENCE')
finish(ck_liner, 0.06, 2)
ring_tube('CK12F_InnerBore', X, 0.0, 0.0, 9.32, 8.95, -96.0, -10.0, m_bore, 0.0, 48)

# Crimson 12-o'clock TDC pip & clean non-overlapping industrial cut-stencil on upper-port 45 deg bevel!
slab('CK12F_CrimsonTDC', Z, -20.2, 0.0, 2.2, 4.2, 0.4, 14.9, 15.45, m_crimson, 0.04)
# Front smooth zone X in [-94.5 .. -75.0] (100% clear of Ti rib at -73.2!)
add_stencil('CK12F_Txt', '/// CK-12F', 2.25, (-84.8, -13.52, 13.52), (45.0, 0.0, 0.0), m_etch_lt, 0.18)
# Center-rear top spine clean stamp between ribs (X in [-70 .. -36] -> clean top flat!)
add_stencil('CK12F_TxtTop', 'FULL • 18.0MM • 12GA', 2.05, (-53.5, 0.0, 15.66), (0.0, 0.0, 0.0), m_etch_lt, 0.20)


# ==============================================================================
# 04 | MODEL 02: BC-12V — 鸟笼消焰器 (`shotgun_birdcage_flash_hider` · Special)
#   Envelope: X in [-76.0, +2.0] mm (L=78.0 mm), W=34.4 mm, Z in [-13.6, +17.2] mm
# ==============================================================================
col_bc = make_col('02_BC12V_Birdcage')
add_12g_rear_interface('BC12V', x_collar_start=-10.5, x_back=2.0)

# Hexagonal heavy locking collar + Champagne-TiN shim ring + 32-tooth index knurl
bc_hex = extr('BC12V_HexNut', X, circle_pts(0.0, 0.0, 15.2, 6, pi / 6.0), -14.5, -9.8, m_dlc, -1)
bool_op(bc_hex, cyl('__bc_hh', X, 0.0, 0.0, 9.4, -16.0, -8.0, m_dlc, -1, 48), 'DIFFERENCE')
bool_op(bc_hex, slab('__bc_hflat', Z, -12.0, 0.0, 10.0, 40.0, 0.2, -20.0, -13.6, m_dlc, -1), 'DIFFERENCE')
finish(bc_hex, 0.14, 2)

bc_tin = ring_tube('BC12V_TiNLockRing', X, 0.0, 0.0, 15.5, 9.5, -17.5, -14.5, m_tin, -1, 64)
bool_op(bc_tin, slab('__bc_tf', Z, -16.0, 0.0, 8.0, 40.0, 0.2, -20.0, -13.6, m_tin, -1), 'DIFFERENCE')
finish(bc_tin, 0.06, 2)

bc_kn = knurl_ring('BC12V_KnurlCollar', -22.5, -17.5, 16.0, 9.5, 32, m_gunmetal, -1)
bool_op(bc_kn, slab('__bc_kf', Z, -20.0, 0.0, 10.0, 40.0, 0.2, -20.0, -13.6, m_gunmetal, -1), 'DIFFERENCE')
finish(bc_kn, 0.04, 2)

# Main Heavy-Duty Tactical Birdcage Drum (X = -65.5 .. -22.5 mm, closed bottom anti-dust flat at Z=-13.6!)
bc_sec_mid = asym_oct_pts(17.2, -13.6, 17.2, 5.2, 3.8)
bc_sec_end = asym_oct_pts(16.2, -13.4, 16.2, 4.6, 3.4)
bc_cage = sweep('BC12V_CageBody', X, [
    (-65.5, bc_sec_end),
    (-63.0, bc_sec_mid),
    (-25.0, bc_sec_mid),
    (-22.5, bc_sec_end),
], m_steel, -1)

# Carve 5 deep elongated radial birdcage flash slots across upper 240° (authentic closed 6 o'clock dust shield!)
for idx, ang_deg in enumerate((-12, 32, 90, 148, 192)):
    # Elongated stadium-profile radial flash slot
    slot_pts = chamfer_rect(-44.0, 0.0, 31.0, 6.4, 2.2)
    sc = extr(f'__bc_sl_{idx}', Z, slot_pts, 7.5, 22.0, m_steel, -1)
    # Slight 6-deg helical twist for signature tactical swirl + cleaner stress distribution
    sc.rotation_euler = (radians(ang_deg - 90.0), 0.0, 0.0)
    bool_op(bc_cage, sc, 'DIFFERENCE')

# Carve 3 precision angled recoil-comp micro-vents on rear upper shoulder (X = -27.5 mm)
for vy in (-5.2, 0.0, 5.2):
    mv = cyl(f'__bc_mv_{vy}', Z, -27.5, vy, 1.45, 7.0, 20.0, m_steel, -1, 18)
    bool_op(bc_cage, mv, 'DIFFERENCE')

# Central expanded flash-suppression chamber bore (Ø 22.8 mm internal to reveal diffuser ring!)
bool_op(bc_cage, cyl('__bc_bh', X, 0.0, 0.0, 11.4, -67.0, -21.0, m_steel, -1, 48), 'DIFFERENCE')
finish(bc_cage, 0.14, 3)

# Internal Heat-Anodized Burnt-Titanium Flash-Dispersal Diffuser Core (visible through all 5 birdcage slots!)
bc_diff = ring_tube('BC12V_BurntTiDiffuser', X, 0.0, 0.0, 11.5, 9.6, -61.0, -27.0, m_heat_bc, -1, 48)
# Carve 12 staggered triangular/oval swirl ports into the internal burnt-Ti diffuser core!
for rx in (-54.0, -44.0, -34.0):
    for j in range(6):
        ang = radians(j * 60.0 + (30.0 if rx == -44.0 else 0.0))
        dh = cyl(f'__bc_dh_{rx}_{j}', Z, rx, 0.0, 2.6, -15.0, 15.0, m_heat_bc, -1, 18)
        dh.rotation_euler = (ang, 0.0, 0.0)
        bool_op(bc_diff, dh, 'DIFFERENCE')
finish(bc_diff, 0.06, 2)

# Satin Titanium front/rear cage armor collar bands framing the slots
for idx, rx in enumerate((-62.5, -25.5)):
    band = sweep(f'BC12V_ArmorBand_{idx}', X, [
        (rx - 1.4, asym_oct_pts(17.55, -13.6, 17.55, 5.3, 3.8)),
        (rx + 1.4, asym_oct_pts(17.55, -13.6, 17.55, 5.3, 3.8)),
    ], m_ti_satin, -1)
    bool_op(band, cyl(f'__bc_abh_{idx}', X, 0.0, 0.0, 15.4, rx - 3.0, rx + 3.0, m_ti_satin, -1, 48), 'DIFFERENCE')
    finish(band, 0.08, 2)

# Front 6-Prong CNC Breacher Stand-Off Crown (X = -76.0 .. -65.0 mm)
bc_crown = sweep('BC12V_BreacherCrown', X, [
    (-76.0, circle_pts(0.0, 0.0, 15.2, 48)),
    (-73.5, circle_pts(0.0, 0.0, 16.0, 48)),
    (-65.0, circle_pts(0.0, 0.0, 16.0, 48)),
], m_gunmetal, -1)
# Carve 6 aggressive trapezoidal breacher stand-off teeth notches around front face!
for j in range(6):
    ang = radians(j * 60.0 + 30.0)
    nt = slab(f'__bc_bt_{j}', X, 0.0, 0.0, 5.8, 38.0, 0.8, -77.5, -70.2, m_gunmetal, -1)
    nt.rotation_euler = (ang, 0.0, 0.0)
    bool_op(bc_crown, nt, 'DIFFERENCE')
bool_op(bc_crown, cyl('__bc_cb', X, 0.0, 0.0, 10.6, -78.0, -64.0, m_gunmetal, -1, 48), 'DIFFERENCE')
bool_op(bc_crown, slab('__bc_cf', Z, -70.5, 0.0, 14.0, 40.0, 0.2, -20.0, -13.6, m_gunmetal, -1), 'DIFFERENCE')
finish(bc_crown, 0.10, 2)

# Recessed burnt-titanium inner throat lip at front crown
ring_tube('BC12V_CrownThroat', X, 0.0, 0.0, 10.7, 9.65, -72.0, -64.5, m_heat_bc, 0.05, 48)
ring_tube('BC12V_RearBore', X, 0.0, 0.0, 9.6, 9.1, -28.0, -10.0, m_bore, 0.0, 48)

# Crimson TDC witness & upright industrial stencil on lower-port 45-deg bevel (facing port hero camera!)
slab('BC12V_CrimsonTDC', Z, -25.5, 0.0, 2.0, 4.4, 0.3, 17.25, 17.85, m_crimson, 0.04)
add_stencil('BC12V_Txt', '/// BC-12V • 12GA', 2.10, (-44.0, -15.32, -11.72), (135.0, 0.0, 0.0), m_etch_lt, 0.18)


# ==============================================================================
# 05 | MODEL 03: SV-12X — 散弹枪消音器 (`shotgun_suppressor` · Special)
#   Standard Eccentric Salvo-12 Architecture:
#     X in [-240.0, +2.0] mm (L=242.0 mm), W=48.0 mm (Y in [-24, +24]), H=70.0 mm (Z in [-52, +18])
#     Bore centered at (Y=0, Z=0) for zero optic/sight obstruction!
# ==============================================================================
col_sv = make_col('03_SV12X_Suppressor')
add_12g_rear_interface('SV12X', x_collar_start=-10.0, x_back=2.0)

# HUB Rear QD Interface: Champagne-TiN knurled lock collar + 12-facet DLC rear adapter
sv_tin_hub = knurl_ring('SV12X_TiN_HUB_Ring', -16.5, -10.0, 15.8, 9.6, 36, m_tin, 0.05)
sv_rear_cap = sweep('SV12X_RearEndcap', X, [
    (-26.0, asym_oct_pts(24.0, -52.0, 18.0, 6.2, 6.2)),
    (-19.5, asym_oct_pts(24.0, -52.0, 18.0, 6.2, 6.2)),
    (-16.5, asym_oct_pts(21.5, -48.5, 16.5, 5.4, 5.4)),
], m_ti_satin, -1)
bool_op(sv_rear_cap, cyl('__sv_rh', X, 0.0, 0.0, 9.5, -28.0, -14.0, m_ti_satin, -1, 48), 'DIFFERENCE')
finish(sv_rear_cap, 0.16, 3)

# 4 Modular Interlocking Suppressor Segments (X = -226.0 .. -26.0 mm, each 50.0 mm pitch)
seg_bounds = [(-26.0, -74.0), (-76.0, -124.0), (-126.0, -174.0), (-176.0, -226.0)]
for idx, (x1, x0) in enumerate(seg_bounds):
    # Inner deep-black DLC armor housing per modular section
    seg = sweep(f'SV12X_DLC_Seg_{idx}', X, [
        (x0,       asym_oct_pts(23.3, -51.3, 17.3, 5.8, 5.8)),
        (x0 + 1.8, asym_oct_pts(23.8, -51.8, 17.8, 6.0, 6.0)),
        (x1 - 1.8, asym_oct_pts(23.8, -51.8, 17.8, 6.0, 6.0)),
        (x1,       asym_oct_pts(23.3, -51.3, 17.3, 5.8, 5.8)),
    ], m_dlc, -1)
    # Carve 3 crisp longitudinal cooling flutes on BOTH port and starboard sides of every DLC module!
    for sgn in (-1, 1):
        for fz in (-14.0, -24.5, -35.0):
            fl = slab(f'__sv_fl_{idx}_{sgn}_{fz}', Y, (x0 + x1) * 0.5, fz,
                      (x1 - x0) - 9.0, 4.4, 1.1, sgn * 21.8, sgn * 25.5, m_dlc, -1)
            bool_op(seg, fl, 'DIFFERENCE')
        # Tie-rod longitudinal recessed channel at Z = -43.5 mm
        trc = cyl(f'__sv_trc_{idx}_{sgn}', X, sgn * 23.0, -43.5, 2.9, x0 - 1.0, x1 + 1.0, m_dlc, -1, 20)
        bool_op(seg, trc, 'DIFFERENCE')
    # Carve bore through segment
    bool_op(seg, cyl(f'__sv_sb_{idx}', X, 0.0, 0.0, 9.8, x0 - 2.0, x1 + 2.0, m_dlc, -1, 36), 'DIFFERENCE')
    finish(seg, 0.14, 2)

# Inter-segment Ti-6Al-4V Satin Titanium Exoskeleton Bulkhead Ribs (at X = -75, -125, -175 mm)
for idx, bx in enumerate((-75.0, -125.0, -175.0)):
    rib = sweep(f'SV12X_TiBulkhead_{idx}', X, [
        (bx - 2.6, asym_oct_pts(24.3, -52.3, 18.3, 6.2, 6.2)),
        (bx + 2.6, asym_oct_pts(24.3, -52.3, 18.3, 6.2, 6.2)),
    ], m_ti_satin, -1)
    bool_op(rib, cyl(f'__sv_brb_{idx}', X, 0.0, 0.0, 10.0, bx - 4.0, bx + 4.0, m_ti_satin, -1, 36), 'DIFFERENCE')
    finish(rib, 0.12, 2)

# Upper Titanium Tactical Spine Bridge + Anti-Glare Ribbed Top Rail (X = -226 .. -26 mm)
sv_spine = sweep('SV12X_TopTiSpine', X, [
    (-226.0, [(-15.5, 16.5), (15.5, 16.5), (12.8, 19.2), (-12.8, 19.2)]),
    (-26.0,  [(-15.5, 16.5), (15.5, 16.5), (12.8, 19.2), (-12.8, 19.2)]),
], m_ti_raw, -1)
# Anti-glare shallow longitudinal sight groove down 12 o'clock center
bool_op(sv_spine, slab('__sv_sg', Z, -126.0, 0.0, 194.0, 6.4, 0.8, 18.1, 20.5, m_ti_raw, -1), 'DIFFERENCE')
finish(sv_spine, 0.10, 2)

# Twin External Stainless Modular Clamping Tie-Rods (left & right lower side channels at Z=-43.5 mm!)
for sgn in (-1, 1):
    cyl(f'SV12X_TieRod_{sgn}', X, sgn * 22.8, -43.5, 2.25, -234.0, -19.5, m_stain, 0.05, 24)
    # Recessed TiN collar nuts anchoring tie-rods at rear endcap
    add_hex_bolt(f'SV12X_RearRodNut_{sgn}', X, (-18.5, sgn * 22.8, -43.5), 3.1, 2.2, m_tin)

# Front Modular Muzzle Endcap (X = -240.0 .. -226.0 mm) with Burnt-Ti Bore Exit + 6 Flow-Through Relief Vents + 4 TiN Bolts!
sv_front = sweep('SV12X_FrontEndcap', X, [
    (-240.0, asym_oct_pts(22.2, -50.2, 16.6, 5.6, 5.6)),
    (-237.2, asym_oct_pts(24.0, -52.0, 18.0, 6.2, 6.2)),
    (-226.0, asym_oct_pts(24.0, -52.0, 18.0, 6.2, 6.2)),
], m_ti_satin, -1)
# Upper coaxial 12G muzzle opening
bool_op(sv_front, cyl('__sv_fb', X, 0.0, 0.0, 11.8, -242.0, -224.0, m_ti_satin, -1, 48), 'DIFFERENCE')
# 6 lower Flow-Through pressure-bleed relief slots on front face (2 cols x 3 rows)
for fy in (-9.0, 9.0):
    for fz in (-19.0, -28.0, -37.0):
        fv = slab(f'__sv_fv_{fy}_{fz}', X, fy, fz, 8.2, 3.8, 1.0, -242.0, -232.0, m_ti_satin, -1)
        bool_op(sv_front, fv, 'DIFFERENCE')
finish(sv_front, 0.14, 3)

# Burnt-Titanium coaxial front muzzle exit crown bushing (with 6 radial heat-vent scallops!)
sv_exit = ring_tube('SV12X_BurntTiMuzzleCap', X, 0.0, 0.0, 11.75, 9.75, -240.4, -228.0, m_heat_sv, -1, 48)
for j in range(6):
    a = j * tau / 6.0
    sc = cyl(f'__sv_es_{j}', X, 11.2 * cos(a), 11.2 * sin(a), 1.35, -241.5, -236.0, m_heat_sv, -1, 14)
    bool_op(sv_exit, sc, 'DIFFERENCE')
finish(sv_exit, 0.06, 2)
ring_tube('SV12X_BoreTube', X, 0.0, 0.0, 9.7, 9.2, -230.0, -10.0, m_bore, 0.0, 48)

# 4 Champagne-TiN socket-head cap bolts locking the modular front endcap!
for idx, (by, bz) in enumerate([(-14.5, 9.0), (14.5, 9.0), (-15.0, -43.5), (15.0, -43.5)]):
    add_hex_bolt(f'SV12X_FrontBolt_{idx}', X, (-240.6, by, bz), 2.85, 2.2, m_tin)

# Clean per-segment laser-etched cut-stencil typography (100% inside each DLC segment, zero rib collision!)
add_stencil('SV12X_Txt1', '/// SV-12X', 4.6, (-50.0, -23.88, -1.5), (90.0, 0.0, 0.0), m_etch_lt, 0.20)
add_stencil('SV12X_Txt2', 'SALVO-12', 4.4, (-100.0, -23.88, -1.5), (90.0, 0.0, 0.0), m_ti_raw, 0.20)
add_stencil('SV12X_Txt3', '12GA • TI', 4.2, (-150.0, -23.88, -1.5), (90.0, 0.0, 0.0), m_etch_lt, 0.20)
add_stencil('SV12X_Txt4', 'MODULAR', 3.4, (-201.0, -23.88, -1.5), (90.0, 0.0, 0.0), m_ti_raw, 0.20)
slab('SV12X_CrimsonTDC', Z, -20.5, 0.0, 2.4, 5.2, 0.3, 18.8, 19.35, m_crimson, 0.04)

# Also build SV-12X-LP (Horizontal Low-Profile Super90 Extended-Tube Fit variant) in its own collection!
col_svlp = make_col('03B_SV12X_LP_TubeFit')
add_12g_rear_interface('SV12XLP', x_collar_start=-10.0, x_back=2.0)
knurl_ring('SV12XLP_TiN_HUB', -16.5, -10.0, 13.5, 9.6, 36, m_tin, 0.05)
svlp_cap_r = sweep('SV12XLP_RearCap', X, [
    (-26.0, asym_oct_pts(33.0, -13.6, 13.6, 4.8, 4.8)),
    (-19.5, asym_oct_pts(33.0, -13.6, 13.6, 4.8, 4.8)),
    (-16.5, asym_oct_pts(18.0, -13.2, 13.2, 4.0, 4.0)),
], m_ti_satin, -1)
bool_op(svlp_cap_r, cyl('__svlp_rh', X, 0.0, 0.0, 9.5, -28.0, -14.0, m_ti_satin, -1, 48), 'DIFFERENCE')
finish(svlp_cap_r, 0.14, 2)
for idx, (x1, x0) in enumerate(seg_bounds):
    seg = sweep(f'SV12XLP_Seg_{idx}', X, [
        (x0,       asym_oct_pts(32.3, -13.1, 13.1, 4.6, 4.6)),
        (x0 + 1.8, asym_oct_pts(32.8, -13.6, 13.6, 4.8, 4.8)),
        (x1 - 1.8, asym_oct_pts(32.8, -13.6, 13.6, 4.8, 4.8)),
        (x1,       asym_oct_pts(32.3, -13.1, 13.1, 4.6, 4.6)),
    ], m_dlc, -1)
    for sgn in (-1, 1):
        fl = slab(f'__svlp_fl_{idx}_{sgn}', Z, (x0 + x1) * 0.5, sgn * 17.5,
                  (x1 - x0) - 9.0, 9.0, 1.4, 12.2, 15.0, m_dlc, -1)
        bool_op(seg, fl, 'DIFFERENCE')
    bool_op(seg, cyl(f'__svlp_bh_{idx}', X, 0.0, 0.0, 9.8, x0 - 2.0, x1 + 2.0, m_dlc, -1, 36), 'DIFFERENCE')
    finish(seg, 0.12, 2)
for idx, bx in enumerate((-75.0, -125.0, -175.0)):
    rib = sweep(f'SV12XLP_Rib_{idx}', X, [
        (bx - 2.5, asym_oct_pts(33.2, -13.6, 13.6, 4.8, 4.8)),
        (bx + 2.5, asym_oct_pts(33.2, -13.6, 13.6, 4.8, 4.8)),
    ], m_ti_satin, -1)
    bool_op(rib, cyl(f'__svlp_rb_{idx}', X, 0.0, 0.0, 10.0, bx - 4.0, bx + 4.0, m_ti_satin, -1, 36), 'DIFFERENCE')
    finish(rib, 0.10, 2)
svlp_f = sweep('SV12XLP_FrontCap', X, [
    (-240.0, asym_oct_pts(31.2, -12.6, 12.6, 4.4, 4.4)),
    (-237.0, asym_oct_pts(33.0, -13.6, 13.6, 4.8, 4.8)),
    (-226.0, asym_oct_pts(33.0, -13.6, 13.6, 4.8, 4.8)),
], m_ti_satin, -1)
bool_op(svlp_f, cyl('__svlp_fb', X, 0.0, 0.0, 11.4, -242.0, -224.0, m_ti_satin, -1, 48), 'DIFFERENCE')
for fy in (-20.0, 20.0):
    for fz in (-3.6, 3.6):
        bool_op(svlp_f, slab(f'__svlp_fv_{fy}_{fz}', X, fy, fz, 8.0, 3.2, 0.8, -242.0, -232.0, m_ti_satin, -1), 'DIFFERENCE')
finish(svlp_f, 0.12, 2)
ring_tube('SV12XLP_Exit', X, 0.0, 0.0, 11.35, 9.75, -240.3, -228.0, m_heat_sv, 0.06, 48)
for sgn in (-1, 1):
    cyl(f'SV12XLP_Rod_{sgn}', X, sgn * 32.0, 0.0, 2.0, -234.0, -19.5, m_stain, 0.04, 20)
    add_hex_bolt(f'SV12XLP_FBolt_{sgn}', X, (-240.4, sgn * 25.5, 0.0), 2.6, 2.0, m_tin)
add_stencil('SV12XLP_Txt', '/// SV-12X-LP • TUBE-FIT', 3.4, (-126.0, 0.0, 13.66), (0.0, 0.0, 0.0), m_etch_lt, 0.22)


# ==============================================================================
# 06 | MODEL 04: DB-12W — 鸭舌收束器 (`shotgun_duckbill` · Special)
#   Envelope: X in [-108.0, +2.0] mm (L=110.0 mm), W=68.0 mm (Y in [-34,+34]), Z in [-13.6, +13.6] mm
# ==============================================================================
col_db = make_col('04_DB12W_Duckbill')
add_12g_rear_interface('DB12W', x_collar_start=-10.0, x_back=2.0)

# 32-tooth knurled locking collar + Champagne-TiN timing ring (all Z within [-13.6, +13.6]!)
knurl_ring('DB12W_KnurlRing', -15.5, -10.0, 13.6, 9.4, 32, m_gunmetal, 0.04)
ring_tube('DB12W_TiNTimingRing', X, 0.0, 0.0, 13.6, 9.4, -19.0, -15.5, m_tin, 0.06, 48)

# Rear hexagonal transition shoulder (X = -38.0 .. -19.0 mm)
db_neck = sweep('DB12W_TransitionNeck', X, [
    (-38.0, asym_oct_pts(18.8, -13.5, 13.5, 4.4, 4.4)),
    (-28.0, asym_oct_pts(15.2, -13.5, 13.5, 4.2, 4.2)),
    (-19.0, asym_oct_pts(13.6, -13.5, 13.5, 4.0, 4.0)),
], m_dlc, -1)
bool_op(db_neck, cyl('__db_nh', X, 0.0, 0.0, 9.5, -40.0, -17.0, m_dlc, -1, 48), 'DIFFERENCE')
finish(db_neck, 0.14, 2)

# Flared 5-Axis CNC Duckbill Expansion Body (X = -108.0 .. -38.0 mm)
# Smooth aerodynamic flare from W=37.6 mm to W=68.0 mm while flattening H=27.0 -> 23.6 mm!
db_body = sweep('DB12W_FlaredShell', X, [
    (-108.0, asym_oct_pts(34.0, -11.8, 11.8, 3.6, 3.6)),
    (-102.0, asym_oct_pts(34.0, -12.0, 12.0, 3.8, 3.8)),
    ( -72.0, asym_oct_pts(31.2, -12.8, 12.8, 4.0, 4.0)),
    ( -50.0, asym_oct_pts(24.5, -13.3, 13.3, 4.2, 4.2)),
    ( -38.0, asym_oct_pts(18.8, -13.5, 13.5, 4.4, 4.4)),
], m_steel, -1)

# Carve wide hollow internal horizontal dispersion funnel!
db_cavity = sweep('__db_cav', X, [
    (-110.0, asym_oct_pts(28.8, -6.8, 6.8, 1.8, 1.8)),
    ( -98.0, asym_oct_pts(28.0, -6.8, 6.8, 1.8, 1.8)),
    ( -68.0, asym_oct_pts(24.0, -7.6, 7.6, 2.2, 2.2)),
    ( -46.0, asym_oct_pts(14.5, -8.8, 8.8, 2.8, 2.8)),
    ( -36.0, asym_oct_pts( 9.6, -9.4, 9.4, 3.2, 3.2)),
], m_steel, -1)
bool_op(db_body, db_cavity, 'DIFFERENCE')

# Carve twin top & bottom longitudinal lightening/cooling grooves + 4 lateral flank gas relief windows!
for sz in (-1, 1):
    for fy in (-14.5, 14.5):
        gr = slab(f'__db_gr_{sz}_{fy}', Z, -78.0, fy, 46.0, 4.8, 1.2, sz * 10.6, sz * 15.0, m_steel, -1)
        bool_op(db_body, gr, 'DIFFERENCE')
for sy in (-1, 1):
    for wx in (-92.0, -78.0, -64.0):
        win = slab(f'__db_win_{sy}_{wx}', Y, wx, 0.0, 8.2, 7.4, 1.8, sy * 22.0, sy * 37.0, m_steel, -1)
        bool_op(db_body, win, 'DIFFERENCE')
finish(db_body, 0.14, 3)

# Internal Burnt-Titanium Horizontal Shot-Dispersion Deflector Wedges & Liner Plates (visible inside front slot!)
for sy in (-1, 1):
    wedge = extr(f'DB12W_SplitterWedge_{sy}', Z, [
        (-105.0, sy * 10.2), (-103.5, sy * 8.4), (-76.0, sy * 5.8), (-76.0, sy * 8.2),
    ], -6.75, 6.75, m_heat_db, 0.08)
# Upper & lower internal burnt-titanium guide liners inside the wide muzzle mouth
for sz in (-1, 1):
    slab(f'DB12W_MouthLiner_{sz}', Z, -96.0, 0.0, 22.0, 56.0, 1.2, sz * 6.7, sz * 7.4, m_heat_db, 0.05)

# Front Hardened DLC Beveled Impact Bumper Frame framing the wide exit slot (X = -108.5 .. -101.5 mm)
db_bumper = sweep('DB12W_FrontBumperLip', X, [
    (-108.6, asym_oct_pts(34.5, -12.1, 12.1, 3.8, 3.8)),
    (-101.5, asym_oct_pts(34.5, -12.4, 12.4, 3.9, 3.9)),
], m_dlc, -1)
bool_op(db_bumper, sweep('__db_bc', X, [
    (-110.0, asym_oct_pts(29.0, -7.0, 7.0, 1.8, 1.8)),
    (-100.0, asym_oct_pts(29.0, -7.0, 7.0, 1.8, 1.8)),
], m_dlc, -1), 'DIFFERENCE')
finish(db_bumper, 0.12, 2)

# Ti-6Al-4V Satin Titanium Cheek Armor Reinforcement Clamps on both flared wings + 4 Champagne-TiN Hex Bolts!
for sy in (-1, 1):
    cheek = sweep(f'DB12W_TiCheekPlate_{sy}', X, [
        (-98.0, [ (sy * 32.0, -10.5), (sy * 35.0, -8.5), (sy * 35.0, 8.5), (sy * 32.0, 10.5) ]),
        (-60.0, [ (sy * 26.8, -10.8), (sy * 30.2, -8.8), (sy * 30.2, 8.8), (sy * 26.8, 10.8) ]),
    ], m_ti_satin, -1)
    # Match lateral gas-vent cutouts cleanly through cheek armor!
    for wx in (-92.0, -78.0, -64.0):
        wc = slab(f'__db_cwin_{sy}_{wx}', Y, wx, 0.0, 8.6, 7.8, 1.8, sy * 20.0, sy * 38.0, m_ti_satin, -1)
        bool_op(cheek, wc, 'DIFFERENCE')
    finish(cheek, 0.12, 2)

# Top & Bottom Satin-Titanium Central Stiffening Bridge + 4 real 3D Champagne-TiN Hex Bolts!
for sz in (-1, 1):
    bridge = sweep(f'DB12W_TopBridge_{sz}', Z, [
        (sz * 11.7, [(-101.5, -9.8), (-42.0, -7.6), (-42.0, 7.6), (-101.5, 9.8)]),
        (sz * 13.45, [(-100.2, -8.6), (-43.2, -6.6), (-43.2, 6.6), (-100.2, 8.6)]),
    ], m_ti_raw, 0.10)
for idx, (bx, by) in enumerate([(-94.0, -21.5), (-94.0, 21.5), (-60.0, -18.5), (-60.0, 18.5)]):
    add_hex_bolt(f'DB12W_TopBolt_{idx}', Z, (bx, by, 11.4), 2.55, 2.0, m_tin)
    add_hex_bolt(f'DB12W_BotBolt_{idx}', Z, (bx, by, -13.4), 2.55, 2.0, m_tin)

# Crimson TDC witness & bold FPSGAME cut-stencil lettering across top satin titanium deck!
slab('DB12W_CrimsonTDC', Z, -29.0, 0.0, 2.4, 4.6, 0.3, 13.2, 13.65, m_crimson, 0.04)
add_stencil('DB12W_TxtTop', '/// DB-12W • WIDE • 12GA', 3.4, (-72.0, 0.0, 13.52), (0.0, 0.0, 0.0), m_etch_dk, 0.20)


# ==============================================================================
# 07 | Import Actual Live UE 5.8 Legacy Shotgun Muzzles for 1:1 Comparison
# ==============================================================================
col_leg = make_col('99_Legacy_UE_Reference')

def import_legacy(fbx_stem):
    fp = legacy_fbx_dir / f'{fbx_stem}.fbx'
    if not fp.exists():
        print('WARN missing legacy FBX:', fp)
        return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fp))
    added = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    if not added:
        return None
    bpy.ops.object.select_all(action='DESELECT')
    for o in added:
        o.select_set(True)
    bpy.context.view_layer.objects.active = added[0]
    if len(added) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = f'Legacy_{fbx_stem}'
    # Link exclusively to col_leg
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col_leg.objects.link(ob)
    # Apply import transforms, check units (UE cm -> meters -> scene mm)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    xs = [v.co.x for v in ob.data.vertices]
    span_x = max(xs) - min(xs)
    if span_x < 2.0:
        # Imported in meters -> scale x1000 to mm!
        ob.scale = (1000.0, 1000.0, 1000.0)
        bpy.ops.object.transform_apply(scale=True)
    # Rotate 180 deg around Z so UE +X forward maps to Concept -X forward!
    ob.rotation_euler = (0.0, 0.0, pi)
    bpy.ops.object.transform_apply(rotation=True)
    ob.data.materials.clear()
    ob.data.materials.append(m_legacy)
    ob.data.polygons.foreach_set('use_smooth', [True] * len(ob.data.polygons))
    if hasattr(ob.data, 'set_sharp_from_angle'):
        ob.data.set_sharp_from_angle(angle=radians(36.0))
    return ob

leg_ck = import_legacy('Common_Choke')
leg_bc = import_legacy('Common_Birdcage')
leg_sv = import_legacy('Common_Suppressor')
leg_db = import_legacy('Common_Duckbill')

# Measure exact world bboxes & save concept_r1_meta.json
def col_bbox(col):
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    tris = 0
    for o in col.objects:
        if o.type == 'MESH':
            tris += sum(max(0, len(p.vertices) - 2) for p in o.data.polygons)
            for corner in o.bound_box:
                w = o.matrix_world @ Vector(corner)
                for i in range(3):
                    mn[i] = min(mn[i], w[i])
                    mx[i] = max(mx[i], w[i])
    return {
        'min_mm': [round(mn.x, 2), round(mn.y, 2), round(mn.z, 2)],
        'max_mm': [round(mx.x, 2), round(mx.y, 2), round(mx.z, 2)],
        'size_mm': [round(mx.x - mn.x, 2), round(mx.y - mn.y, 2), round(mx.z - mn.z, 2)],
        'concept_tris': tris,
    }

meta = {
    'CK12F': col_bbox(col_ck),
    'BC12V': col_bbox(col_bc),
    'SV12X': col_bbox(col_sv),
    'SV12X_LP': col_bbox(col_svlp),
    'DB12W': col_bbox(col_db),
}
for tag, ob in (('Legacy_Choke', leg_ck), ('Legacy_Birdcage', leg_bc), ('Legacy_Suppressor', leg_sv), ('Legacy_Duckbill', leg_db)):
    if ob:
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        mn = [round(min(p[i] for p in pts), 2) for i in range(3)]
        mx = [round(max(p[i] for p in pts), 2) for i in range(3)]
        meta[tag] = {'min_mm': mn, 'max_mm': mx, 'size_mm': [round(mx[i] - mn[i], 2) for i in range(3)]}

(src_dir / 'concept_r1_meta.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf-8')
print('META_MEASURED:', json.dumps(meta, ensure_ascii=False), flush=True)

col_leg.hide_render = True; col_leg.hide_viewport = True
col_svlp.hide_render = True; col_svlp.hide_viewport = True

# Save Editable Blender 5.1 CAD Source on F: BEFORE moving collections for photography
blend_path = src_dir / 'ShotgunMuzzles_concept.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
print('SAVED_CONCEPT_BLEND ->', blend_path, flush=True)


# ==============================================================================
# 08 | Cycles CPU Studio Photography (Transparent Film, AgX Medium High Contrast)
# ==============================================================================
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 48
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.025
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.denoising_use_gpu = False
scene.render.film_transparent = True
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.48

world = bpy.data.worlds.new('SGStudio')
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.46, 0.48, 0.52, 1.0)
bg.inputs['Strength'].default_value = 0.78
scene.world = world

def add_area(name, loc, tgt, energy, sx, sy, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy; ld.shape = 'RECTANGLE'; ld.size = sx; ld.size_y = sy; ld.color = color
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob

add_area('Key',   (-220, -290, 240), (-90, 0, -5), 760000, 340, 220, (1.0, 0.98, 0.95))
add_area('Top',   ( -90,  -40, 310), (-90, 0,  0), 520000, 360, 220, (1.0, 1.0, 1.0))
add_area('Fill',  ( 160, -280, 140), (-90, 0, -5), 340000, 320, 200, (0.88, 0.94, 1.0))
add_area('Rim',   (-110,  270, 200), (-90, 0,  0), 520000, 340, 160, (0.94, 0.97, 1.0))
add_area('Front', (-390,  -75,  55), (-130, 0, -5), 680000, 240, 200, (1.0, 0.98, 0.95))
add_area('Under', (-140, -180, -180), (-90, 0, -15), 220000, 280, 180, (0.92, 0.95, 1.0))

cd = bpy.data.cameras.new('Cam')
cam = bpy.data.objects.new('Cam', cd)
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'

def aim(loc, tgt, lens=78.0, ortho_scale=None):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if ortho_scale is not None:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho_scale
    else:
        cd.type = 'PERSP'
        cd.lens = lens
    cd.clip_start = 1.0
    cd.clip_end = 10000.0

all_cols = (col_ck, col_bc, col_sv, col_svlp, col_db, col_leg)

def show_only(*cols):
    for c in all_cols:
        vis = c in cols
        c.hide_render = not vis
        c.hide_viewport = not vis

def render_shot(fname, w, h):
    if req_views and fname not in req_views:
        return
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    out = render_dir / f'{fname}.png'
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f'RENDERED {fname} ({w}x{h})', flush=True)

# --- PLATE 01: Individual Hero 3/4 Studio Shots (generous studio framing, zero clipping!) ---
show_only(col_ck)
aim((-196, -168, 86), (-57, 0, 1), lens=58.0)
render_shot('ck_hero', 1100, 720)

show_only(col_bc)
aim((-146, -126, 66), (-37, 0, 2), lens=62.0)
render_shot('bc_hero', 1100, 720)

show_only(col_sv)
aim((-385, -295, 138), (-118, 0, -17), lens=56.0)
render_shot('sv_hero', 1100, 720)

show_only(col_db)
aim((-205, -165, 96), (-54, 0, 0), lens=58.0)
render_shot('db_hero', 1100, 720)

# --- PLATE 02: Orthographic Blueprints (Port Side + Top Plan + Muzzle Front) + SV-12X-LP inset ---
ortho_cfgs = [
    ('ck', col_ck, -57.0,   1.0, 144.0, -210.0, 44.0),
    ('bc', col_bc, -37.0,   1.8, 102.0, -170.0, 46.0),
    ('sv', col_sv, -119.0, -17.0, 276.0, -345.0, 88.0),
    ('db', col_db, -53.0,   0.0, 138.0, -205.0, 82.0),
]
for tag, col, cx, cz, os_s, fx, fos in ortho_cfgs:
    show_only(col)
    aim((cx, -320.0, cz), (cx, 0.0, cz), ortho_scale=os_s)
    render_shot(f'{tag}_side', 980, 340)
    aim((cx, 0.0, 320.0), (cx, 0.0, 0.0), ortho_scale=os_s)
    render_shot(f'{tag}_top', 980, 340)
    aim((fx, -12.0, cz + 3.0), (cx - os_s * 0.4, 0.0, cz), ortho_scale=fos)
    render_shot(f'{tag}_front', 440, 340)

# Also render SV-12X-LP hero 3/4 for tube-clearance inset on Plate 02 (generous full-length framing!)
show_only(col_svlp)
aim((-370, -285, 165), (-118, 0, 0), lens=52.0)
render_shot('svlp_hero', 960, 440)

# --- PLATE 03: Same-Camera 1:1 Legacy UE Reference Shots (100% uncropped!) ---
show_only(col_leg)
for tag, ob, loc, tgt, lens in [
    ('leg_ck', leg_ck, (-395, -305, 142), (-122, 0, -12), 54.0),
    ('leg_bc', leg_bc, (-146, -126,  66), ( -37, 0,   2), 62.0),
    ('leg_sv', leg_sv, (-445, -340, 155), (-138, 0, -22), 52.0),
    ('leg_db', leg_db, (-205, -165,  96), ( -54, 0,   0), 58.0),
]:
    if not ob:
        continue
    for o in col_leg.objects:
        o.hide_render = (o != ob)
    aim(loc, tgt, lens=lens)
    render_shot(tag, 1100, 720)
for o in col_leg.objects:
    o.hide_render = False

# --- PLATE 04: 4-Quadrant Macro Craftsmanship Closeups (Showcase key crowns, internal cores, vents & bolts!) ---
show_only(col_ck)
aim((-188, -82, 48), (-82, -2, 1), lens=72.0)
render_shot('mac_ck', 1100, 680)

show_only(col_bc)
aim((-132, -62, 34), (-52, -2, 1), lens=78.0)
render_shot('mac_bc', 1100, 680)

show_only(col_sv)
aim((-335, -148, 38), (-196, -4, -18), lens=66.0)
render_shot('mac_sv', 1100, 680)

show_only(col_db)
aim((-186, -86, 54), (-82, -2, 0), lens=68.0)
render_shot('mac_db', 1100, 680)

print('SHOTGUN_MUZZLES_CONCEPT_R1_RENDERS_DONE', flush=True)
