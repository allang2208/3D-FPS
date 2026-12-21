"""FPSGAME | Three-Tier Universal Suppressor Upgrade — Concept R1
  1) NT4-S       (`suppressor` / `true` — 消音器): Welded military tube can, 6-prong flash endcap, hex QD mount (L=191.0 mm, Ø41.0 mm)
  2) KESTREL-9K  (`tactical_suppressor` — 战术消音器): 3D helical diagonal-knurl tactical body, gunmetal collars, spring-latch QD collar (L=190.2 mm, Ø37.6 mm)
  3) VEX-30M     (`multi_caliber_suppressor` — 多口径消音器 · Special): Faceted Ti-6Al-4V + DLC cooling armor, TiN HUB rear collar, 12-port Flow-Through burnt-Ti open muzzle (L=195.5 mm, Ø39.2 mm)

Coordinate convention (millimeters, scale_length=0.001, matching Concept R1 family DNA):
  -X : Muzzle outlet (forward downrange)
  +X : Barrel rear mount collar (inlet)
  -Y : Port (left side facing hero studio camera)
  +Z : Top (12 o'clock)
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
src_dir = Path(args[0]).resolve() if len(args) > 0 else Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Concept_R1')
work_dir = Path(args[1]).resolve() if len(args) > 1 else Path(r'D:\FPS3D\FPSGAME\Work\Suppressors_20261220\Concept_R1')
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
# 01 | Physically-Based Studio Materials (Cohesive with M7-3B / KRS-42 Family)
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

def make_heat_titanium(name, x0=-193.0, x1=-150.0):
    """Burnt-titanium heat-anodized vortex core & weld-heat patina (heat-blue -> straw -> champagne)."""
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
    el[0].position = 0.00; el[0].color = (0.14, 0.20, 0.32, 1.0)  # heat-blue tip
    el[1].position = 0.45; el[1].color = (0.36, 0.27, 0.14, 1.0)  # warm straw bronze
    e2 = cr.color_ramp.elements.new(0.80); e2.color = (0.48, 0.36, 0.17, 1.0)  # champagne gold
    e3 = cr.color_ramp.elements.new(1.00); e3.color = (0.28, 0.25, 0.20, 1.0)
    t.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    t.links.new(sep.outputs['X'], mp.inputs['Value'])
    t.links.new(mp.outputs['Result'], cr.inputs['Fac'])
    t.links.new(cr.outputs['Color'], bsdf.inputs['Base Color'])
    return m

# NT4-S Military Welded Materials
nt_body    = pbr('NT4S_ParkerizedSteel',  (0.042, 0.046, 0.052), 1.0, 0.42, 0.02, 0.016, 480.0)
nt_weld    = pbr('NT4S_LaserWeldBead',    (0.082, 0.086, 0.092), 1.0, 0.31, 0.08, 0.012, 540.0)
nt_dark    = pbr('NT4S_DLC_Mount',        (0.020, 0.023, 0.028), 1.0, 0.44, 0.00, 0.014, 500.0)
nt_steel   = pbr('NT4S_StainlessGate',    (0.290, 0.305, 0.320), 1.0, 0.24, 0.10, 0.006, 360.0)
nt_bore    = pbr('Sup_CarbonBore',        (0.007, 0.007, 0.008), 0.7, 0.78, 0.00, 0.020, 680.0)
m_crimson  = pbr('Sup_CrimsonIndex',      (0.580, 0.040, 0.036), 0.25, 0.28, 0.16, 0.004, 300.0)
etch_wht   = pbr('Sup_LaserEtchWhite',    (0.680, 0.705, 0.730), 0.08, 0.44, 0.00, 0.004, 320.0)
etch_mute  = pbr('Sup_LaserEtchMuted',    (0.320, 0.345, 0.375), 0.08, 0.48, 0.00, 0.004, 320.0)

# KESTREL-9K Tactical Diagonal-Knurl Materials
ks_core    = pbr('KS9K_DeepCharcoalCore', (0.019, 0.022, 0.027), 1.0, 0.46, 0.00, 0.016, 520.0)
ks_knurl   = pbr('KS9K_GunmetalKnurl',    (0.098, 0.108, 0.120), 1.0, 0.28, 0.08, 0.010, 420.0)
ks_band    = pbr('KS9K_SatinArmorRing',   (0.135, 0.146, 0.160), 1.0, 0.26, 0.10, 0.008, 380.0)
ks_latch   = pbr('KS9K_SpringSteelLatch', (0.340, 0.356, 0.374), 1.0, 0.21, 0.12, 0.005, 340.0)

# VEX-30M Special Multi-Caliber Flow-Through Titanium Materials
vx_ti_raw  = pbr('VX30_Ti6Al4V_Raw',      (0.450, 0.468, 0.492), 1.0, 0.27, 0.10, 0.008, 420.0)
vx_ti_sat  = pbr('VX30_Ti6Al4V_Satin',    (0.280, 0.296, 0.316), 1.0, 0.33, 0.06, 0.011, 480.0)
vx_dlc     = pbr('VX30_DLC_ArmorShroud',  (0.024, 0.028, 0.035), 1.0, 0.32, 0.10, 0.010, 460.0)
vx_tin     = pbr('VX30_TiN_Champagne',    (0.555, 0.415, 0.168), 1.0, 0.20, 0.14, 0.005, 340.0)
vx_heat    = make_heat_titanium('VX30_HeatVortexTi', -194.0, -162.0)
vx_cobalt  = pbr('VX30_CobaltAccent',     (0.105, 0.255, 0.510), 1.0, 0.22, 0.16, 0.005, 340.0)
vx_etch    = pbr('VX30_DarkLaserEtch',    (0.022, 0.026, 0.032), 0.18, 0.50, 0.00, 0.004, 320.0)

# Legacy Neutral Comparison Material
leg_std    = pbr('Legacy_SupSteel',       (0.088, 0.094, 0.104), 1.0, 0.38, 0.00, 0.006, 300.0)
leg_tac    = pbr('Legacy_TacGrey',        (0.115, 0.122, 0.132), 1.0, 0.35, 0.00, 0.006, 300.0)
leg_mc     = pbr('Legacy_MC_Matte',       (0.068, 0.073, 0.080), 1.0, 0.42, 0.00, 0.006, 300.0)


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

def oct_pts(rx, rz, ch):
    return [
        (-rx + ch, -rz), ( rx - ch, -rz),
        ( rx, -rz + ch), ( rx,  rz - ch),
        ( rx - ch,  rz), (-rx + ch,  rz),
        (-rx,  rz - ch), (-rx, -rz + ch),
    ]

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

def add_stencil(name, text, cx, cz_or_y, d_surf, height, mat, plane='port', depth=0.10, tracking=0.20, rot_x=0.0, loc_override=None):
    polys = layout_word(text, height, tracking=tracking)
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = depth * 0.5
    cu.bevel_depth = 0.010; cu.bevel_resolution = 1
    for poly in polys:
        sp = cu.splines.new('POLY')
        sp.points.add(len(poly) - 1)
        for idx, (px, pz) in enumerate(poly):
            sp.points[idx].co = (px, pz, 0.0, 1.0)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    active_col.objects.link(ob)
    ob.data.materials.append(mat)
    if loc_override is not None:
        ob.rotation_euler = (radians(rot_x), 0.0, 0.0)
        ob.location = loc_override
    elif plane == 'port':
        ob.rotation_euler = (radians(90.0), 0.0, 0.0)
        ob.location = (cx, d_surf - depth * 0.45, cz_or_y)
    elif plane == 'top':
        ob.rotation_euler = (0.0, 0.0, 0.0)
        ob.location = (cx, cz_or_y, d_surf + depth * 0.45)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target='MESH')
    ob.select_set(False)
    return ob

def make_helical_diamond_sleeve(name, x0, x1, r_base, r_peak, n_circ=24, n_ax=14, mat=None):
    """Build a crisp, watertight 3D diamond-faceted diagonal knurl sleeve along X!
    Each axial ring twists by half a tooth pitch and alternates deep V-grooves with raised CNC diamond peaks."""
    # Sample high-res angular x axial grid on cylinder with exact criss-cross helical cosine ridge height!
    na = n_ax * 4
    nc = n_circ * 4
    verts = []
    # Exact 35-deg criss-cross double helix ridge formula
    L = x1 - x0
    k_th = float(n_circ)
    k_ax = float(n_ax) * tau / L
    for j in range(na + 1):
        t = j / na
        x = x0 + t * L
        # Taper knurl smoothly to base radius at very ends (4% margin)
        env = min(1.0, min(t, 1.0 - t) / 0.055)
        for i in range(nc):
            th = i * tau / nc
            # Criss-cross double-diagonal V-flutes (sharp crisp CNC machined diamond pyramids!)
            g1 = abs(((th * k_th / tau + (x - x0) * (n_ax / L)) % 1.0) - 0.5) * 2.0
            g2 = abs(((th * k_th / tau - (x - x0) * (n_ax / L)) % 1.0) - 0.5) * 2.0
            # Flat-topped CNC machined diamond facets with crisp 45-deg V-grooves between them!
            h = np.clip(min(g1, g2) * 2.2 - 0.30, 0.0, 1.0)
            r = r_base + (r_peak - r_base) * h * env
            verts.append((x, r * cos(th), r * sin(th)))
    faces = []
    for j in range(na):
        p0, p1 = j * nc, (j + 1) * nc
        for i in range(nc):
            k = (i + 1) % nc
            faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
    # Cap front & rear to inner bore r_in = r_base - 2.0
    r_in = r_base - 2.0
    v_in0 = len(verts)
    for x_cap in (x0, x1):
        for i in range(nc):
            th = i * tau / nc
            verts.append((x_cap, r_in * cos(th), r_in * sin(th)))
    v_in1 = v_in0 + nc
    for i in range(nc):
        k = (i + 1) % nc
        faces.append((i, v_in0 + i, v_in0 + k, k))
        faces.append((na * nc + i, na * nc + k, v_in1 + k, v_in1 + i))
        faces.append((v_in0 + i, v_in1 + i, v_in1 + k, v_in0 + k))
    ob = mk_mesh(name, verts, faces, mat)
    # Keep diamond facets sharp! (flat shade for crisp metallic sparkle!)
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


# ==============================================================================
# 03 | 1. NT4-S MILITARY WELDED TUBE SUPPRESSOR (`suppressor` / `true` — 消音器)
# Envelope: X in [-186.0 .. +5.0] mm (L=191.0 mm, Ø41.0 mm)
# ==============================================================================
col_nt = make_col('01  NT4-S  |  Military Welded Suppressor')

# 1) Main Parkerized Ordnance Steel Tube with Front/Rear Relief Grooves & Side Nameplate Flat
nt_tube = sweep('NT4S_MainTube', X, [
    (-179.0, circle_pts(0, 0, 19.6, 64)),
    (-176.8, circle_pts(0, 0, 20.5, 64)),
    (-160.0, circle_pts(0, 0, 20.5, 64)),
    (-158.6, circle_pts(0, 0, 19.8, 64)),
    (-155.2, circle_pts(0, 0, 19.8, 64)),
    (-153.8, circle_pts(0, 0, 20.5, 64)),
    ( -31.0, circle_pts(0, 0, 20.5, 64)),
    ( -29.6, circle_pts(0, 0, 19.8, 64)),
    ( -26.2, circle_pts(0, 0, 19.8, 64)),
    ( -24.8, circle_pts(0, 0, 20.5, 64)),
    ( -16.5, circle_pts(0, 0, 20.5, 64)),
    ( -13.5, circle_pts(0, 0, 18.6, 64)),
], nt_body, -1)
# Mill clean flat military marking pad on -Y port flank (X=-138..-42, Y=-19.7) so stencil sits dead flat!
bool_op(nt_tube, slab('__nt_flat', Y, -92.0, 0.0, 88.0, 11.5, 1.2, -23.0, -19.65, nt_body, -1))
bool_op(nt_tube, cyl('__nt_bore', X, 0, 0, 6.2, -190.0, 10.0, nt_body, -1, 48))
finish(nt_tube, 0.12, 3)

# 2) Five Raised Orbital Laser-Weld Baffle Seam Ribs (signature military welded-stack visual!)
for idx, wx in enumerate((-144.0, -118.0, -92.0, -66.0, -40.0)):
    # Leave subtle flat relief across the port marking pad on middle ribs? Better: ribs wrap full 360° & nameplate sits between/over cleanly -> place nameplate X=-135..-48 on raised pad or ribs at (-150, -128, -56, -34)!
    pass
# Clean 6 welded baffle ribs spaced symmetrically leaving clean center military ID band (-116..-68 mm)!
for idx, wx in enumerate((-166.0, -148.0, -130.0, -54.0, -36.0)):
    wb = sweep(f'NT4S_WeldRib_{idx}', X, [
        (wx - 1.35, circle_pts(0, 0, 20.4, 64)),
        (wx - 0.55, circle_pts(0, 0, 20.95, 64)),
        (wx + 0.55, circle_pts(0, 0, 20.95, 64)),
        (wx + 1.35, circle_pts(0, 0, 20.4, 64)),
    ], nt_weld, -1)
    bool_op(wb, cyl(f'__wbh_{idx}', X, 0, 0, 18.0, wx - 2.0, wx + 2.0, nt_weld, -1, 48))
    finish(wb, 0.05, 2)

# Subtle recessed military serialization plaque frame on -Y port flat (X=-124..-60)
slab('NT4S_IDFrame', Y, -92.0, 0.0, 66.0, 8.8, 0.8, -19.95, -19.40, nt_dark, 0.06)

# 3) Front 6-Prong Tactical Flash-Hider Endcap + 6 Stainless Retention Screws (X=-186.0..-178.5 mm)
nt_cap = sweep('NT4S_FrontCap', X, [
    (-186.0, circle_pts(0, 0, 17.6, 64)),
    (-184.5, circle_pts(0, 0, 19.6, 64)),
    (-178.5, circle_pts(0, 0, 19.8, 64)),
], nt_dark, -1)
bool_op(nt_cap, cyl('__ntc_cup', X, 0, 0, 12.6, -187.0, -182.0, nt_dark, -1, 48))
bool_op(nt_cap, cyl('__ntc_b', X, 0, 0, 6.2, -187.5, -176.0, nt_dark, -1, 48))
# Carve 6 radial flash-suppression crown notches around the muzzle lip
for k in range(3):
    ang = k * 60.0 + 30.0
    sl = slab(f'__nt_cn_{k}', X, 0, 0, 4.0, 42.0, 0.5, -187.0, -182.8, nt_dark, -1)
    sl.rotation_euler = (radians(ang), 0, 0)
    bool_op(nt_cap, sl)
finish(nt_cap, 0.10, 3)
ring_tube('NT4S_BoreLiner', X, 0, 0, 7.6, 5.8, -183.6, -177.0, nt_bore, 0.04, 48)
# 6 recessed endcap spanner/retention pins on front shoulder
for k in range(6):
    a = k * tau / 6.0
    cyl(f'NT4S_CapPin_{k}', X, 15.6 * cos(a), 15.6 * sin(a), 1.35, -185.1, -183.0, nt_steel, 0.04, 16)

# 4) Heavy Rear Military QD Mount Base: 24-Tooth Ratchet Ring + Hex Wrench Base + Stainless Gate Latch (X=-14.0..+5.0 mm)
n_r = 48
r_pts = [((19.5 if i % 2 == 0 else 18.4) * cos(i * tau / n_r),
          (19.5 if i % 2 == 0 else 18.4) * sin(i * tau / n_r)) for i in range(n_r)]
nt_ratchet = extr('NT4S_QDRatchet', X, r_pts, -14.2, -7.8, nt_dark, -1)
bool_op(nt_ratchet, cyl('__ntr', X, 0, 0, 11.0, -16.0, -6.0, nt_dark, -1, 48))
finish(nt_ratchet, 0.06, 2)

# Stainless steel QD locking gate collar + bottom thumb-pull lug (classic NT4 gate!)
nt_gate = ring_tube('NT4S_QDGateRing', X, 0, 0, 18.2, 11.5, -7.8, -3.4, nt_steel, 0.06, 48)
slab('NT4S_QDGateTab', X, 0.0, -18.2, 11.0, 4.8, 0.8, -7.5, -3.7, nt_steel, 0.08)
# Crimson TDC alignment witness index on rear mount top
slab('NT4S_TDC_Crimson', Z, -11.0, 0.0, 4.8, 1.4, 0.25, 19.3, 19.75, m_crimson, 0.03)

# Rear heavy 6-sided wrench mount hub seating directly onto rifle barrel (X=-3.4..+5.0 mm)
nt_hub = sweep('NT4S_RearHexMount', X, [
    (-3.6, circle_pts(0, 0, 16.2, 6, pi / 6.0)),
    (-2.2, circle_pts(0, 0, 16.8, 6, pi / 6.0)),
    ( 3.6, circle_pts(0, 0, 16.8, 6, pi / 6.0)),
    ( 5.0, circle_pts(0, 0, 14.8, 6, pi / 6.0)),
], nt_dark, -1)
bool_op(nt_hub, cyl('__nth', X, 0, 0, 9.5, -5.0, 6.5, nt_dark, -1, 48))
finish(nt_hub, 0.12, 3)

# 5) Cut-Stencil Military Markings on Port Plaque ('/// NT4-S  5.56/7.62  MIL-SPEC')
for k in range(3):
    kx = -121.0 + k * 1.45
    extr(f'NT4S_Stripe_{k}', Y,
         [(kx, -1.6), (kx + 0.58, -1.6), (kx + 1.32, 1.6), (kx + 0.74, 1.6)],
         -20.12, -19.88, m_crimson if k == 0 else etch_wht, 0.01)
add_stencil('NT4S_ID',   'NT4-S',     -104.5, 0.0, -19.98, 3.4, etch_wht,  'port', 0.12, 0.20)
add_stencil('NT4S_Cal',  '5.56/7.62',  -81.0, 1.3, -19.98, 1.85, etch_mute, 'port', 0.10, 0.16)
add_stencil('NT4S_Spec', 'MIL-SPEC',   -81.0, -1.5, -19.98, 1.65, etch_mute, 'port', 0.10, 0.18)


# ==============================================================================
# 04 | 2. KESTREL-9K TACTICAL DIAGONAL-KNURL SUPPRESSOR (`tactical_suppressor` — 战术消音器)
# Envelope: X in [-186.2 .. +4.0] mm (L=190.2 mm, Ø37.6 mm)
# Honors description: 「精细斜纹战术消音器。」
# ==============================================================================
col_ks = make_col('02  KESTREL-9K  |  Tactical Diagonal-Knurl Suppressor')

# 1) Inner Structural Core Tube (dark matte recessed floor beneath knurl & stabilizer rings)
ks_core_tube = sweep('KS9K_CoreTube', X, [
    (-180.0, circle_pts(0, 0, 17.5, 64)),
    (-175.0, circle_pts(0, 0, 18.0, 64)),
    ( -20.0, circle_pts(0, 0, 18.0, 64)),
    ( -16.0, circle_pts(0, 0, 17.2, 64)),
], ks_core, -1)
bool_op(ks_core_tube, cyl('__ksb', X, 0, 0, 6.0, -190.0, 8.0, ks_core, -1, 48))
finish(ks_core_tube, 0.08, 2)

# 2) Signature 3D Precision Diagonal Diamond-Knurl Tactical Sleeves (Front & Rear Long Segments!)
# Front diagonal-knurl grip/heat sleeve (X = -170.0 .. -108.0 mm)
make_helical_diamond_sleeve('KS9K_DiagKnurl_Front', -170.0, -108.0, 17.65, 18.88, n_circ=22, n_ax=9, mat=ks_knurl)
# Rear diagonal-knurl grip/heat sleeve (X = -70.0 .. -24.0 mm)
make_helical_diamond_sleeve('KS9K_DiagKnurl_Rear', -70.0, -24.0, 17.65, 18.88, n_circ=22, n_ax=7, mat=ks_knurl)

# 3) Center CNC-Machined Tactical Armor Band & Flat Port/Starboard Nameplate Bridge (X = -108.5 .. -69.5 mm)
ks_mid = sweep('KS9K_CenterArmorBand', X, [
    (-108.5, circle_pts(0, 0, 18.3, 64)),
    (-106.5, circle_pts(0, 0, 19.0, 64)),
    ( -71.5, circle_pts(0, 0, 19.0, 64)),
    ( -69.5, circle_pts(0, 0, 18.3, 64)),
], ks_band, -1)
# Mill clean flat port/starboard nameplate flanks (Y = ±17.8 mm) + top/bottom mirage-break grooves!
for sgn in (-1, 1):
    bool_op(ks_mid, slab(f'__ks_mf_{sgn}', Y, -89.0, 0.0, 35.0, 10.6, 1.0, sgn * 17.85, sgn * 22.0, ks_band, -1))
    bool_op(ks_mid, slab(f'__ks_mt_{sgn}', Z, -89.0, 0.0, 31.0, 4.4, 0.6, sgn * 18.15, sgn * 22.0, ks_band, -1))
bool_op(ks_mid, cyl('__ksm_h', X, 0, 0, 15.0, -110.0, -68.0, ks_band, -1, 48))
finish(ks_mid, 0.12, 3)

# Front & Rear Satin Gunmetal Stabilizer Rings framing the diagonal knurl sleeves
for idx, (xa, xb) in enumerate(((-178.0, -169.5), (-24.5, -17.5))):
    sr = sweep(f'KS9K_StabRing_{idx}', X, [
        (xa, circle_pts(0, 0, 18.2, 64)),
        (xa + 1.2, circle_pts(0, 0, 18.95, 64)),
        (xb - 1.2, circle_pts(0, 0, 18.95, 64)),
        (xb, circle_pts(0, 0, 18.2, 64)),
    ], ks_band, -1)
    # Carve 8 subtle perimeter cooling dimples around each stabilizer ring
    for k in range(8):
        ang = k * 45.0
        dm = slab(f'__ksd_{idx}_{k}', Z, (xa + xb) * 0.5, 0.0, 3.6, 2.2, 0.4, 18.3, 21.0, ks_band, -1)
        dm.rotation_euler = (radians(ang), 0, 0)
        bool_op(sr, dm)
    bool_op(sr, cyl(f'__ksrh_{idx}', X, 0, 0, 15.0, xa - 1.0, xb + 1.0, ks_band, -1, 48))
    finish(sr, 0.08, 2)

# 4) Low-Vis 4-Vane Recessed Swirl Endcap (X = -186.2 .. -178.0 mm)
ks_cap = sweep('KS9K_SwirlEndcap', X, [
    (-186.2, circle_pts(0, 0, 16.5, 64)),
    (-184.6, circle_pts(0, 0, 18.3, 64)),
    (-178.0, circle_pts(0, 0, 18.3, 64)),
], ks_core, -1)
bool_op(ks_cap, cyl('__ksc_c', X, 0, 0, 12.2, -187.0, -183.2, ks_core, -1, 48))
bool_op(ks_cap, cyl('__ksc_b', X, 0, 0, 5.8, -187.5, -176.0, ks_core, -1, 48))
# 4 crisp angled radial swirl notches on front bevel
for k in range(4):
    ang = k * 90.0 + 22.5
    sn = slab(f'__kssw_{k}', X, 0, 0, 3.0, 26.0, 0.4, -187.0, -183.6, ks_core, -1)
    sn.rotation_euler = (radians(ang), 0, 0)
    bool_op(ks_cap, sn)
finish(ks_cap, 0.09, 3)
ring_tube('KS9K_BoreThroat', X, 0, 0, 7.2, 5.6, -184.2, -178.0, nt_bore, 0.04, 48)
for k in range(4):
    a = k * tau / 4.0
    ring_tube(f'KS9K_CapSpanner_{k}', X, 14.3 * cos(a), 14.3 * sin(a), 1.55, 0.9, -185.4, -183.5, ks_latch, 0.03, 16)

# 5) Tactical Scalloped DLC QD Collar + Bright Spring Latch Lever + Crimson Lock Index (X = -17.8 .. +4.0 mm)
n_sc = 48
sc_pts = [((18.6 if i % 2 == 0 else 17.5) * cos(i * tau / n_sc),
           (18.6 if i % 2 == 0 else 17.5) * sin(i * tau / n_sc)) for i in range(n_sc)]
ks_qd = extr('KS9K_QDCollar', X, sc_pts, -17.6, -5.8, ks_core, -1)
bool_op(ks_qd, cyl('__ksqh', X, 0, 0, 11.0, -19.0, -4.0, ks_core, -1, 48))
finish(ks_qd, 0.07, 2)

# Prominent side-mounted spring-steel QD release latch lever (port-lower side!)
slab('KS9K_QDLatchArm', Y, -11.5, -6.5, 11.2, 4.6, 0.7, -19.8, -16.8, ks_latch, 0.08)
cyl('KS9K_QDLatchPin', Y, -15.2, -6.5, 1.35, -20.1, -16.5, ks_core, 0.04, 16)
# Crimson unlock pip & rear tapered barrel seat collar (X = -5.8 .. +4.0 mm)
slab('KS9K_UnlockCrimson', Y, -7.8, 0.0, 2.2, 5.2, 0.3, -18.85, -18.1, m_crimson, 0.03)
ks_rear = sweep('KS9K_RearCollar', X, [
    (-6.0, circle_pts(0, 0, 17.2, 48)),
    (-4.2, circle_pts(0, 0, 16.0, 48)),
    ( 2.4, circle_pts(0, 0, 15.6, 48)),
    ( 4.0, circle_pts(0, 0, 14.2, 48)),
], ks_band, -1)
bool_op(ks_rear, cyl('__ksrh', X, 0, 0, 9.2, -7.0, 5.5, ks_band, -1, 48))
finish(ks_rear, 0.10, 3)

# 6) Cut-Stencil Tactical Markings on Center Port Flat ('/// KESTREL-9K  TACTICAL QD')
for k in range(3):
    kx = -104.2 + k * 0.95
    extr(f'KS9K_Stripe_{k}', Y,
         [(kx, -1.1), (kx + 0.38, -1.1), (kx + 0.85, 1.1), (kx + 0.47, 1.1)],
         -18.06, -17.82, m_crimson if k == 0 else etch_wht, 0.01)
add_stencil('KS9K_ID',   'KESTREL-9K', -87.0,  1.2, -17.90, 2.25, etch_wht,  'port', 0.10, 0.16)
add_stencil('KS9K_Spec', 'TACTICAL QD', -87.0, -1.6, -17.90, 1.50, etch_mute, 'port', 0.10, 0.16)


# ==============================================================================
# 05 | 3. VEX-30M SPECIAL MULTI-CALIBER FLOW-THROUGH SUPPRESSOR (`multi_caliber_suppressor` — 多口径消音器)
# Envelope: X in [-193.5 .. +2.0] mm (L=195.5 mm, Ø39.2 mm octagonal faceted Ti-6Al-4V + DLC shroud)
# Honors description: 「长筒外壳配开放式管口，尾端接环贴合枪管。」 + Special Tier!
# ==============================================================================
col_vx = make_col('03  VEX-30M  |  Multi-Caliber Flow-Through Titanium Suppressor')

# 1) Multi-Faceted Aerospace Ti-6Al-4V Octagonal Core Body (X = -186.5 .. -15.0 mm)
vx_core = sweep('VX30_TiCore', X, [
    (-186.5, oct_pts(18.0, 18.0, 5.8)),
    (-183.5, oct_pts(19.4, 19.4, 6.2)),
    ( -18.5, oct_pts(19.4, 19.4, 6.2)),
    ( -14.8, oct_pts(17.8, 17.8, 5.6)),
], vx_ti_raw, -1)
# Carve crisp deep stepped side pockets for the dark-DLC cooling armor plates (leaving gleaming upper/lower 45-deg Ti bevels exposed!)
for sgn in (-1, 1):
    # Port & Starboard vertical flank armor pocket (X=-174..-28, Z=-8.8..+8.8)
    bool_op(vx_core, slab(f'__vx_sp_{sgn}', Y, -101.0, 0.0, 146.0, 16.4, 1.8, sgn * 17.2, sgn * 22.0, vx_ti_raw, -1))
    # Top & Bottom flat channel pockets (X=-172..-30, Y=-6.4..+6.4)
    bool_op(vx_core, slab(f'__vx_tp_{sgn}', Z, -101.0, 0.0, 142.0, 12.2, 1.6, sgn * 17.4, sgn * 22.0, vx_ti_raw, -1))
# Carve 3 lower-shoulder CNC cooling lightening pockets (keeps upper-port 45-deg titanium bevel 100% clean for '/// VEX-30M'!)
for xc in (-150.0, -101.0, -52.0):
    for sy in (-1, 1):
        lp = slab(f'__vx_lp_{xc}_{sy}', Z, xc, 0.0, 32.0, 4.4, 0.9, -2.5, 2.5, vx_ti_raw, -1)
        lp.location = (0.0, sy * 16.3, -16.3)
        lp.rotation_euler = (radians(sy * 45.0), 0.0, 0.0)
        bool_op(vx_core, lp)
bool_op(vx_core, cyl('__vxb', X, 0, 0, 7.0, -196.0, 6.0, vx_ti_raw, -1, 48))
finish(vx_core, 0.14, 3)

# 2) Interlocking Dark-DLC Slotted Cooling Armor Shroud Plates + Champagne-TiN Axial Inlay Rails!
for sgn in (-1, 1):
    y0, y1 = (17.1, 19.65) if sgn > 0 else (-19.65, -17.1)
    plate = slab(f'VX30_DLC_SideArmor_{sgn}', Y, -101.0, 0.0, 144.8, 15.8, 1.6, y0, y1, vx_dlc, -1)
    # Carve 3 pairs of angled CNC ventilation slots revealing inner satin titanium heat-sink core!
    for idx, xc in enumerate((-148.0, -101.0, -54.0)):
        for sz in (-1, 1):
            bool_op(plate, slab(f'__vxs_{sgn}_{idx}_{sz}', Y, xc, sz * 3.8, 34.0, 3.2, 0.9, y0 - 1.0, y1 + 1.0, vx_dlc, -1))
    finish(plate, 0.10, 3)

    # Signature thin champagne-TiN center competition inlay bar spanning the DLC side armor!
    yt0, yt1 = (19.0, 19.72) if sgn > 0 else (-19.72, -19.0)
    slab(f'VX30_TiN_SideRail_{sgn}', Y, -101.0, 0.0, 132.0, 1.25, 0.25, yt0, yt1, vx_tin, 0.03)

    # Top & Bottom DLC mirage-dissipation spine rails
    z0, z1 = (17.3, 19.60) if sgn > 0 else (-19.60, -17.3)
    tp = slab(f'VX30_DLC_Spine_{sgn}', Z, -101.0, 0.0, 140.8, 11.6, 1.4, z0, z1, vx_dlc, -1)
    for xc in (-154.0, -134.0, -114.0, -94.0, -74.0, -54.0):
        bool_op(tp, slab(f'__vxt_{sgn}_{xc}', Z, xc, 0.0, 11.0, 6.2, 1.0, z0 - 1.0, z1 + 1.0, vx_dlc, -1))
    finish(tp, 0.09, 2)

# 3) Signature Flow-Through 12-Port Open Muzzle Cap & Burnt-Titanium Vortex Core! (X = -193.5 .. -185.5 mm)
# Honors: 「开放式管口」
vx_cap = sweep('VX30_FlowThruCap', X, [
    (-193.5, oct_pts(15.8, 15.8, 5.0)),
    (-191.4, oct_pts(17.8, 17.8, 5.6)),
    (-185.8, oct_pts(18.1, 18.1, 5.8)),
], vx_ti_raw, -1)
# Shallow recessed expansion dish on front face (keeps 12 circular port rims clearly exposed!)
bool_op(vx_cap, cyl('__vxc_cup', X, 0, 0, 14.2, -194.5, -191.6, vx_ti_raw, -1, 48))
# 12 crisp open radial flow-through gas exit ports (r=11.0 mm, Ø3.4 mm) piercing deep into front cap!
for k in range(12):
    a = k * tau / 12.0
    bool_op(vx_cap, cyl(f'__vx_fp_{k}', X, 11.2 * cos(a), 11.2 * sin(a), 1.75, -195.0, -184.5, vx_ti_raw, -1, 20))
# Central multi-caliber open bore (Ø 13.0 mm)
bool_op(vx_cap, cyl('__vxc_b', X, 0, 0, 6.5, -195.0, -182.0, vx_ti_raw, -1, 48))
finish(vx_cap, 0.09, 3)

# Exposed Burnt-Titanium Heat-Anodized Inner Bore Nozzle & Outer Cup Liner Ring (leaves ALL 12 radial ports 100% OPEN!)
ring_tube('VX30_HeatOuterCupRing', X, 0, 0, 14.3, 13.3, -193.0, -190.8, vx_heat, 0.05, 48)
ring_tube('VX30_HeatInnerNozzle',  X, 0, 0,  8.8,  6.55, -192.8, -188.2, vx_heat, 0.06, 48)
ring_tube('VX30_OpenBoreLiner',    X, 0, 0,  6.9,  6.40, -192.4, -185.0, nt_bore, 0.03, 48)
# 6 crisp burnt-titanium vortex turbine fins between the inner bore nozzle and outer ring (positioned cleanly between pairs of ports!)
for k in range(6):
    a = k * tau / 6.0 + pi / 12.0
    fin = slab(f'VX30_VortexFin_{k}', X, 0.0, 0.0, 1.10, 4.6, 0.15, -192.6, -190.6, vx_heat, 0.03)
    fin.location = (0.0, 11.0 * cos(a), 11.0 * sin(a))
    fin.rotation_euler = (a + radians(15.0), 0.0, 0.0)

# 4) Rear Multi-Caliber Champagne-TiN HUB Interface Ring + 12-Faceted Lock Nut + Barrel-Seating Collar! (X = -15.5 .. +2.0 mm)
# Honors: 「尾端接环贴合枪管」
vx_hub_tin = ring_tube('VX30_TiN_HUB_Ring', X, 0, 0, 18.6, 12.0, -15.5, -10.5, vx_tin, -1, 48)
for ang_d in (0, 60, 120, 180, 240, 300):
    sh = cyl(f'__vxsh_{ang_d}', Z, -13.0, 0.0, 1.35, 14.0, 20.5, vx_tin, -1, 16)
    sh.rotation_euler = (radians(ang_d), 0, 0)
    bool_op(vx_hub_tin, sh)
finish(vx_hub_tin, 0.06, 2)

# 12-faceted satin titanium HUB mount nut (X = -10.6 .. -2.6 mm)
vx_nut = sweep('VX30_HUB_FacetNut', X, [
    (-10.6, circle_pts(0, 0, 17.6, 12, pi / 12.0)),
    ( -9.2, circle_pts(0, 0, 18.8, 12, pi / 12.0)),
    ( -4.0, circle_pts(0, 0, 18.8, 12, pi / 12.0)),
    ( -2.6, circle_pts(0, 0, 17.0, 12, pi / 12.0)),
], vx_ti_sat, -1)
bool_op(vx_nut, cyl('__vxnh', X, 0, 0, 11.2, -12.0, -1.0, vx_ti_sat, -1, 48))
finish(vx_nut, 0.10, 3)

# Seamless tapered rear barrel-seating collar (X = -2.8 .. +2.0 mm)
vx_seat = sweep('VX30_BarrelSeatCollar', X, [
    (-2.8, circle_pts(0, 0, 16.4, 48)),
    ( 0.8, circle_pts(0, 0, 15.6, 48)),
    ( 2.0, circle_pts(0, 0, 14.0, 48)),
], vx_dlc, -1)
bool_op(vx_seat, cyl('__vxsh2', X, 0, 0, 10.2, -4.0, 3.5, vx_dlc, -1, 48))
finish(vx_seat, 0.08, 2)

# 5) Crisp Dark Laser-Etched Industrial Stencils on Gleaming Upper-Port 45-deg Titanium Bevel!
# Upper-port bevel of oct_pts(19.4, 19.4, 6.2): midpoint (-16.3, +16.3), normal (-0.7071, +0.7071)!
for k in range(3):
    kx = -168.0 + k * 1.55
    st = extr(f'VX30_Stripe_{k}', Z,
              [(kx, -1.25), (kx + 0.62, -1.25), (kx + 1.45, 1.25), (kx + 0.83, 1.25)],
              -0.04, 0.10, vx_cobalt if k == 0 else vx_dlc, 0.01)
    st.rotation_euler = (radians(45.0), 0.0, 0.0)
    st.location = (0.0, -16.3, 16.3)

vx_loc = lambda cx: (cx, -16.3 - 0.7071 * 0.07, 16.3 + 0.7071 * 0.07)
add_stencil('VX30_ID',   'VEX-30M',   -142.0, 0.0, 0.0, 3.10, vx_etch, rot_x=45.0, loc_override=vx_loc(-142.0), tracking=0.20)
add_stencil('VX30_Cal',  'MULTI-CAL',  -94.0, 0.0, 0.0, 2.25, vx_etch, rot_x=45.0, loc_override=vx_loc(-94.0),  tracking=0.18)
add_stencil('VX30_Flow', 'FLOW-THRU',  -48.0, 0.0, 0.0, 2.00, vx_etch, rot_x=45.0, loc_override=vx_loc(-48.0),  tracking=0.16)


# ==============================================================================
# 06 | Import Actual Legacy Suppressors for Exact Side-by-Side Comparison Plate!
# ==============================================================================
col_leg = make_col('04  Legacy Suppressors (Audit Reference)')
leg_dir = Path(r'D:\FPS3D\FPSGAME\Work\Suppressors_20261220\Audit\LegacyFBX')

def import_legacy(fbx_name, mat, target_x_rear=5.0, rot_z_deg=90.0):
    fn = leg_dir / f'{fbx_name}.fbx'
    if not fn.exists():
        return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fn))
    imp = [o for o in set(bpy.data.objects) - before if o.type == 'MESH']
    if not imp:
        return None
    # Join if multiple mesh objects
    bpy.ops.object.select_all(action='DESELECT')
    for o in imp:
        o.select_set(True)
    bpy.context.view_layer.objects.active = imp[0]
    if len(imp) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = f'Legacy_{fbx_name}'
    # Remove from default scene col, move to col_leg
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col_leg.objects.link(ob)
    # Apply scale/rot and ensure millimeter units (if max dim < 5.0 -> meters -> *1000)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if max(ob.dimensions) < 5.0:
        ob.scale = (1000.0, 1000.0, 1000.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    # Rotate so muzzle points -X (legacy M4/Tactical have +Y forward in Blender -> rot_z=+90 maps +Y to -X; Common MC has +X forward -> rot_z=180 maps +X to -X!)
    ob.rotation_euler = (0.0, 0.0, radians(rot_z_deg))
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    # Center Y/Z to 0 and align rear face X_max = target_x_rear
    pts = np.array([list(v.co) for v in ob.data.vertices])
    cx, cy, cz = pts[:, 0].max(), 0.5 * (pts[:, 1].min() + pts[:, 1].max()), 0.5 * (pts[:, 2].min() + pts[:, 2].max())
    ob.location = (target_x_rear - cx, -cy, -cz)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob

leg_s1 = import_legacy('M4_suppressor',                   leg_std,  5.0,  90.0)
leg_s2 = import_legacy('M4_tactical_suppressor',          leg_tac,  4.0,  90.0)
leg_s3 = import_legacy('Common_multi_caliber_suppressor', leg_mc,   2.0, 180.0)
col_leg.hide_render = True
col_leg.hide_viewport = True

# Save Editable CAD Source on F: BEFORE moving objects for studio photography
bpy.ops.wm.save_as_mainfile(filepath=str(src_dir / 'Suppressors_concept.blend'))
print('SAVED_CONCEPT_BLEND ->', src_dir / 'Suppressors_concept.blend', flush=True)


# ==============================================================================
# 07 | Cycles CPU Studio Photography (Zero GPU VRAM Contention, OIDN CPU!)
# ==============================================================================
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 56
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.025
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.denoising_use_gpu = False
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.30

world = bpy.data.worlds.new('SupStudio')
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.042, 0.048, 0.058, 1.0)
bg.inputs['Strength'].default_value = 0.70
scene.world = world

def add_area(name, loc, tgt, energy, sx, sy, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy; ld.shape = 'RECTANGLE'; ld.size = sx; ld.size_y = sy; ld.color = color
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob

add_area('Key',   (-210, -290, 230), (-92, 0, 0), 620000, 280, 180, (1.0, 0.98, 0.95))
add_area('Top',   ( -92,  -45, 290), (-92, 0, 10), 420000, 300, 180, (1.0, 1.0, 1.0))
add_area('Fill',  ( 150, -270, 140), (-92, 0, 0), 240000, 300, 180, (0.88, 0.93, 1.0))
add_area('Rim',   (-110,  260, 195), (-92, 0, 8), 420000, 320, 130, (0.94, 0.97, 1.0))
add_area('Front', (-360,  -55,  45), (-188, 0, 0), 480000, 180, 160, (1.0, 0.98, 0.95))

cd = bpy.data.cameras.new('Cam')
cam = bpy.data.objects.new('Cam', cd)
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.image_settings.file_format = 'PNG'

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

def shift_col(col, dx=0.0, dy=0.0, dz=0.0):
    for o in col.objects:
        o.location.x += dx; o.location.y += dy; o.location.z += dz

def show_only(*cols):
    for c in (col_nt, col_ks, col_vx, col_leg):
        vis = c in cols
        c.hide_render = not vis
        c.hide_viewport = not vis

def render_shot(fname, w, h):
    if req_views and fname not in req_views:
        return
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    out = work_dir / f'{fname}.png'
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f'RENDERED {fname} ({w}x{h})', flush=True)

# 1) Plate 1: Hero Trio (Full Muzzle-to-Mount Framing: Front-Port 3/4 + Rear-Port 3/4!)
show_only(col_nt, col_ks, col_vx)
shift_col(col_nt, 0, -54.0, 0)
shift_col(col_ks, 0,   0.0, 0)
shift_col(col_vx, 0, +54.0, 0)
aim((-330, -285, 132), (-92, 0, 0), lens=50.0)
render_shot('hero_front_trio', 1920, 1080)
aim(( 145, -285, 134), (-90, 0, 0), lens=50.0)
render_shot('hero_rear_trio', 1920, 1080)
shift_col(col_nt, 0, +54.0, 0)
shift_col(col_vx, 0, -54.0, 0)

# 2) Plate 2: Orthographic Technical Views (Port Side + Top + Well-Lit Front Muzzle Face for all 3!)
for tag, col in (('nt', col_nt), ('ks', col_ks), ('vx', col_vx)):
    show_only(col)
    aim((-92, -320, 0), (-92, 0, 0), ortho_scale=228.0)
    render_shot(f'ortho_{tag}_side', 1200, 420)
    aim((-92, 0, 320), (-92, 0, 0), ortho_scale=228.0)
    render_shot(f'ortho_{tag}_top', 1200, 420)
    aim((-335, -36, 22), (-186, 0, 0), lens=105.0)
    render_shot(f'ortho_{tag}_front', 540, 540)

# 3) Plate 3: Same-Camera New vs Legacy Side-by-Side Comparison (Full Length Framed!)
for tag, col_new, ob_leg in (('nt', col_nt, leg_s1), ('ks', col_ks, leg_s2), ('vx', col_vx, leg_s3)):
    show_only(col_new, col_leg)
    for o in col_leg.objects:
        o.hide_render = (o != ob_leg)
    shift_col(col_new, 0, 0, +29.0)
    if ob_leg:
        ob_leg.location.z = -29.0
    aim((-275, -315, 68), (-94, 0, 0), lens=52.0)
    render_shot(f'cmp_{tag}', 1400, 720)
    shift_col(col_new, 0, 0, -29.0)
    if ob_leg:
        ob_leg.location.z = 0.0
for o in col_leg.objects:
    o.hide_render = False

# 4) Plate 4: 4-Quadrant Macro Craftsmanship Details!
# (A) NT4-S Full Front 6-prong flash crown + welded ribs + full '/// NT4-S' stencil
show_only(col_nt)
aim((-255, -148, 52), (-132, -6, 0), lens=65.0)
render_shot('macro_a_nt4s', 1200, 720)
# (B) KESTREL-9K 3D diagonal diamond knurl + center stencil + bright steel QD spring latch!
show_only(col_ks)
aim((-72, -162, 42), (-52, -4, 0), lens=60.0)
render_shot('macro_b_ks9k', 1200, 720)
# (C) VEX-30M 12-port Flow-Through open muzzle + burnt-titanium vortex fins + DLC armor
show_only(col_vx)
aim((-280, -82, 42), (-186, -2, 0), lens=95.0)
render_shot('macro_c_vx30_front', 1200, 720)
# (D) VEX-30M Champagne-TiN HUB multi-caliber rear collar + 12-facet nut + upper-port '/// VEX-30M' bevel
aim(( 45, -142, 68), (-64, -4, 4), lens=60.0)
render_shot('macro_d_vx30_rear', 1200, 720)

print('SUP_CONCEPT_R1_ALL_RENDERS_DONE', flush=True)
