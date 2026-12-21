"""Vertical Foregrips Concept R1 Duo — VGR-90S (`vertical_foregrip`) & SVF-4K (`tactical_vertical_foregrip`).
Exact 1:1 drop-in envelopes matching UE 5.8 legacy SM_VerticalForegrip & SM_TacticalVerticalForegrip:
  - Coordinate system: millimeters (scale_length=0.001), +X forward along barrel, +Y shooter-left (port), +Z up
  1) VGR-90S (`vertical_foregrip` · 垂直握把):
     - Heavy Straight-Tube Mil-Spec Grip (`36.0 x 33.0 x 103.5 mm`, Z in [-102.8 .. +0.7] mm)
     - QD Cam-Lock rail saddle + Ordnance Bronze neck ring + 3D heavy waffle/cross-hatch polymer + serrated CNC spine
       + 4 ordnance lower traction grooves + flared pinky collar + lanyard pin + EPDM O-ring + 12-flute CR123 battery endcap
  2) SVF-4K (`tactical_vertical_foregrip` · 战术垂直握把):
     - Pinched-Neck Quick-ADS Polymer + Satin CNC Metal Clamp Grip (`51.4 x 30.6 x 107.9 mm`, Z in [-103.5 .. +4.38] mm)
     - 51.4 mm two-piece satin gunmetal billet clamp + twin stainless Torx T25 bolts + pinched-neck reinforcement bridge
       + sleek oval Nylon-66 polymer chassis with recessed side frames + 3D micro-diamond grip panels + directional index ribs
       + beveled quick-latch oval baseplate
"""
from math import cos, pi, radians, sin, sqrt, tau
from pathlib import Path
import sys
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sup_tools = Path(__file__).resolve().parents[1] / 'Suppressors_20261220'
sys.path.insert(0, str(sup_tools))
from industrial_font import layout_word

X, Y, Z = 0, 1, 2

def xyz(axis, d, u, v):
    return (d, u, v) if axis == X else (u, d, v) if axis == Y else (u, v, d)

def circle_pts(cx, cy, r, n=48, phase=0.0):
    return [(cx + r * cos(i * tau / n + phase), cy + r * sin(i * tau / n + phase)) for i in range(n)]

def superellipse_pts(cx, cy, rx, ry, n=48, p=2.35):
    pts = []
    for i in range(n):
        a = i * tau / n
        ca, sa = cos(a), sin(a)
        x = cx + rx * (abs(ca) ** (2.0 / p)) * (1.0 if ca >= 0 else -1.0)
        y = cy + ry * (abs(sa) ** (2.0 / p)) * (1.0 if sa >= 0 else -1.0)
        pts.append((x, y))
    return pts

def chamfer_rect(cx, cy, w, h, ch):
    hw, hh = w * 0.5, h * 0.5
    c = min(ch, hw * 0.49, hh * 0.49)
    return [
        (cx - hw + c, cy - hh), (cx + hw - c, cy - hh),
        (cx + hw, cy - hh + c), (cx + hw, cy + hh - c),
        (cx + hw - c, cy + hh), (cx - hw + c, cy + hh),
        (cx - hw, cy + hh - c), (cx - hw, cy - hh + c),
    ]

def make_pbr(name, color, metallic=0.0, roughness=0.45, bump=0.0, bump_scale=280.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if bump > 0.0:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        ns = nt.nodes.new('ShaderNodeTexNoise')
        ns.inputs['Scale'].default_value = bump_scale
        ns.inputs['Detail'].default_value = 8.0
        ns.inputs['Roughness'].default_value = 0.65
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.06
        nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
        nt.links.new(ns.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], bsdf.inputs['Normal'])
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m

class ConceptBuilder:
    def __init__(self, col):
        self.col = col

    def _mk(self, name, verts, faces):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        self.col.objects.link(ob)
        return ob

    def _sweep(self, name, axis, stations, cap_ends=True):
        verts, faces = [], []
        n = len(stations[0][1])
        for d, loop in stations:
            verts.extend(xyz(axis, d, u, v) for u, v in loop)
        for j in range(len(stations) - 1):
            p, q = j * n, (j + 1) * n
            for i in range(n):
                k = (i + 1) % n
                faces.append((p + i, p + k, q + k, q + i))
        if cap_ends:
            faces.append(tuple(range(n - 1, -1, -1)))
            end = (len(stations) - 1) * n
            faces.append(tuple(range(end, end + n)))
        return self._mk(name, verts, faces)

    def _extr(self, name, axis, pts, a, c):
        if a > c:
            a, c = c, a
        return self._sweep(name, axis, [(a, pts), (c, pts)])

    def _slab(self, name, axis, cx, cy, w, h, ch, a, c):
        pts = chamfer_rect(cx, cy, w, h, ch) if ch > 0 else [
            (cx - w * 0.5, cy - h * 0.5), (cx + w * 0.5, cy - h * 0.5),
            (cx + w * 0.5, cy + h * 0.5), (cx - w * 0.5, cy + h * 0.5),
        ]
        return self._extr(name, axis, pts, a, c)

    def _cyl(self, name, axis, cx, cy, r, a, c, n=48, phase=0.0):
        return self._extr(name, axis, circle_pts(cx, cy, r, n, phase), a, c)

    def _bool(self, target, tool, op='DIFFERENCE'):
        bpy.context.view_layer.objects.active = target
        m = target.modifiers.new('Bool', 'BOOLEAN')
        m.operation = op; m.solver = 'EXACT'; m.object = tool
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(tool, do_unlink=True)
        return target

    def finish(self, ob, mat, bevel=0.12, segs=3, angle=28.0, flat=False):
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        for p in ob.data.polygons:
            p.use_smooth = not flat
        if bevel > 0.0 and not flat:
            bpy.context.view_layer.objects.active = ob
            m = ob.modifiers.new('Bevel', 'BEVEL')
            m.width = bevel; m.segments = segs
            m.limit_method = 'ANGLE'; m.angle_limit = radians(angle)
            m.harden_normals = False
            bpy.ops.object.modifier_apply(modifier=m.name)
            w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
            w.keep_sharp = True; w.weight = 100
            bpy.ops.object.modifier_apply(modifier=w.name)
        return ob

    def add_stencil(self, name, text, height, mat, mat4, depth=0.08, tracking=0.16):
        polys = layout_word(text, height, tracking=tracking)
        cu = bpy.data.curves.new(name, 'CURVE')
        cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
        cu.extrude = depth * 0.5
        cu.bevel_depth = 0.008; cu.bevel_resolution = 1
        for poly in polys:
            sp = cu.splines.new('POLY')
            sp.points.add(len(poly) - 1)
            for idx, (px, pz) in enumerate(poly):
                sp.points[idx].co = (px, pz, 0.0, 1.0)
            sp.use_cyclic_u = True
        ob = bpy.data.objects.new(name, cu)
        self.col.objects.link(ob)
        ob.matrix_world = mat4
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ob.select_set(False)
        for p in ob.data.polygons:
            p.use_smooth = False
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        return ob

    def add_slashes(self, prefix, xs, mat4_fn, mat_lead, mat_rest, h=0.95):
        for k, kx in enumerate(xs):
            pts = [(-0.22, -h), (0.24, -h), (0.74, h), (0.28, h)]
            cu = bpy.data.curves.new(f'{prefix}_{k}', 'CURVE')
            cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = 0.04
            sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
            for idx, (px, py) in enumerate(pts): sp.points[idx].co = (px, py, 0.0, 1.0)
            sp.use_cyclic_u = True
            ob = bpy.data.objects.new(f'{prefix}_{k}', cu); self.col.objects.link(ob)
            ob.matrix_world = mat4_fn(kx)
            bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
            bpy.ops.object.convert(target='MESH'); ob.select_set(False)
            ob.data.materials.append(mat_lead if k == 0 else mat_rest)

def port_mat(cx, cz, y_surf):
    m = Matrix.Identity(4)
    tx, ty, tz = Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))
    orig = Vector((cx, y_surf, cz))
    for r in range(3):
        m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
    return m

def stbd_mat(cx, cz, y_surf):
    m = Matrix.Identity(4)
    tx, ty, tz = Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0))
    orig = Vector((cx, y_surf, cz))
    for r in range(3):
        m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
    return m

def make_shared_mats():
    return {
        'ALUM_MAIN':  make_pbr('M_VG_Alum_Charcoal', (0.062, 0.068, 0.078), metallic=0.94, roughness=0.36, bump=0.035, bump_scale=320.0),
        'ALUM_PARK':  make_pbr('M_VG_Parkerized',    (0.054, 0.060, 0.065), metallic=0.95, roughness=0.40, bump=0.042, bump_scale=360.0),
        'ALUM_GUNM':  make_pbr('M_VG_Gunmetal',      (0.165, 0.178, 0.195), metallic=0.98, roughness=0.29, bump=0.025, bump_scale=280.0),
        'TITAN_CLM':  make_pbr('M_VG_SatinTitanium', (0.240, 0.256, 0.275), metallic=0.98, roughness=0.27, bump=0.024, bump_scale=280.0),
        'DLC_DARK':   make_pbr('M_VG_DLC_Dark',      (0.024, 0.028, 0.034), metallic=0.90, roughness=0.38, bump=0.030, bump_scale=300.0),
        'BRONZE':     make_pbr('M_VG_OrdnanceBronze',(0.420, 0.285, 0.135), metallic=0.96, roughness=0.28, bump=0.020, bump_scale=260.0),
        'POLY_NYLON': make_pbr('M_VG_Nylon66',       (0.028, 0.031, 0.036), metallic=0.00, roughness=0.58, bump=0.090, bump_scale=680.0),
        'POLY_RUBB':  make_pbr('M_VG_RubberOvermold',(0.022, 0.025, 0.028), metallic=0.00, roughness=0.68, bump=0.105, bump_scale=720.0),
        'STEEL_HW':   make_pbr('M_VG_Stainless',     (0.430, 0.450, 0.475), metallic=1.00, roughness=0.22, bump=0.015, bump_scale=240.0),
        'ORING':      make_pbr('M_VG_ORing',         (0.012, 0.013, 0.015), metallic=0.00, roughness=0.74),
        'AMBER':      make_pbr('M_VG_AmberAccent',   (0.680, 0.360, 0.045), metallic=0.25, roughness=0.28),
        'CRIMSON':    make_pbr('M_VG_Crimson',       (0.600, 0.038, 0.032), metallic=0.20, roughness=0.28),
        'ETCH_WHT':   make_pbr('M_VG_Etch_White',    (0.760, 0.785, 0.815), metallic=0.05, roughness=0.42),
        'ETCH_MUTE':  make_pbr('M_VG_Etch_Muted',    (0.460, 0.490, 0.525), metallic=0.05, roughness=0.46),
    }

# ==============================================================================
# 1) VGR-90S (`vertical_foregrip` · 垂直握把) — Heavy Straight-Tube Mil-Spec Grip
#    Exact 1:1 envelope with Legacy_VG_M4: 36.0 x 33.0 x 103.5 mm, Z in [-102.8 .. +0.7] mm
# ==============================================================================
def build_vgr90s(col, M):
    B = ConceptBuilder(col)

    def r_vg(z):
        # Strictly <= legacy VG_M4 measured radial profile (Z=-20:11.2 -> -60..-84:13.7 -> -92:13.35)
        zs = np.array([-93.0, -84.0, -76.0, -68.0, -60.0, -52.0, -44.0, -36.0, -28.0, -18.0])
        rr = np.array([ 13.30, 13.68, 13.68, 13.58, 13.65, 13.08, 12.68, 12.05, 11.22, 11.22])
        return float(np.interp(z, zs, rr))

    # A) Heavy Mil-Spec Picatinny Saddle with Integrated QD Cam-Lock Throw Lever (Z in [-15.8 .. +0.7] mm)
    saddle_prof = [
        (-15.8, -15.4), (-14.2, -15.8), (14.4, -15.8), (15.8, -14.2),
        ( 15.8,   0.0), ( 14.9,   0.7), (11.1,   0.7), (10.5,  -1.8),
        ( 12.1,  -3.6), ( 10.6,  -5.6), (10.6,  -6.5), (-8.2,  -6.5),
        ( -8.2, -15.4),
    ]
    saddle = B._extr('VGR_RailSaddle', X, saddle_prof, -18.0, 18.0)
    for sx in (-1, 1):
        B._bool(saddle, B._slab(f'__vgc_{sx}', Y, sx * 18.2, -15.8, 3.4, 3.4, 0.2, -18.0, 18.0))
    # Upper port (+Y) recessed nameplate strip (unobstructed above QD lever!)
    B._bool(saddle, B._slab('__vg_np', Y, 0.0, -3.5, 31.2, 4.6, 0.65, 14.95, 18.0))
    # Lower port (+Y) recessed pocket housing the QD cam throw lever!
    B._bool(saddle, B._slab('__vg_qdp', Y, -2.5, -11.0, 26.5, 5.4, 1.0, 13.5, 18.0))
    # Pivot bore at X = +11.2, Z = -11.0 through full saddle
    B._bool(saddle, B._cyl('__vg_piv', Y, 11.2, -11.0, 3.4, -18.0, 18.0, 24))
    B._bool(saddle, B._cyl('__vg_piv2', Y, -10.5, -11.0, 2.8, -18.0, 18.0, 20))
    B.finish(saddle, M['ALUM_PARK'], bevel=0.14, segs=3)

    # Port (+Y) Dark-DLC Hero Plaque ('/// VGR-90S')
    pplate = B._slab('VGR_PortPlate', Y, 0.0, -3.5, 30.2, 3.9, 0.5, 14.90, 15.65)
    B.finish(pplate, M['DLC_DARK'], bevel=0.06, segs=2)

    # Floating Starboard (-Y) Gunmetal Clamping Jaw with Tension Star-Nut & Lock Pin
    jaw_prof = [
        (-16.2, -14.2), (-15.2, -15.4), (-8.5, -15.4), (-8.5, -6.5),
        (-10.6,  -6.5), (-10.6,  -5.6), (-12.1, -3.6), (-10.5, -1.8),
        (-11.1,   0.7), (-15.2,   0.7), (-16.2,  0.0),
    ]
    jaw = B._extr('VGR_ClampJaw', X, jaw_prof, -17.8, 17.8)
    B._bool(jaw, B._cyl('__vg_j1', Y,  11.2, -11.0, 4.4, -18.0, -13.4, 24))
    B._bool(jaw, B._cyl('__vg_j2', Y, -10.5, -11.0, 3.8, -18.0, -13.6, 20))
    B._bool(jaw, B._slab('__vg_jplq', Y, 0.0, -3.5, 29.0, 4.0, 0.6, -18.0, -15.65))
    B.finish(jaw, M['ALUM_GUNM'], bevel=0.12, segs=3)

    # Hardened DLC Recoil Cross-Lug centered at X = 0
    lug = B._slab('VGR_RecoilLug', Z, 0.0, 0.0, 4.8, 21.0, 0.35, -6.7, -2.5)
    B.finish(lug, M['DLC_DARK'], bevel=0.08, segs=2)

    # Signature Quick-Detach (QD) Cam Throw Lever on Port (+Y) side (strictly <= Y = +16.45 mm!)
    qd_piv = B._cyl('VGR_QDPivot', Y, 11.2, -11.0, 3.8, 13.0, 16.40, 24)
    B._bool(qd_piv, B._cyl('__qd_hx', Y, 11.2, -11.0, 1.8, 15.2, 17.0, 6))
    B.finish(qd_piv, M['STEEL_HW'], bevel=0.07, segs=2)

    # Sculpted throw lever arm sweeping rearward from X=+11.2 to X=-15.5 with finger tab & safety release button!
    lev_pts = [
        ( 11.2, -13.2), (-14.5, -13.5), (-16.2, -12.4), (-16.2, -9.6),
        (-14.5,  -8.5), ( 11.2,  -8.8),
    ]
    lever = B._extr('VGR_QDLever', Y, lev_pts, 13.6, 16.35)
    # Anti-slip serrations on rear throw tab
    for rx in (-13.6, -11.8, -10.0):
        B._bool(lever, B._slab(f'__qds_{rx}', Y, rx, -11.0, 0.85, 4.6, 0.15, 15.6, 17.0))
    B.finish(lever, M['ALUM_GUNM'], bevel=0.10, segs=2)

    # Safety spring-loaded bronze release latch on QD lever
    latch = B._slab('VGR_QDLatch', Y, -2.0, -11.0, 5.2, 2.8, 0.45, 15.6, 16.48)
    B.finish(latch, M['BRONZE'], bevel=0.05, segs=2)

    # Starboard (-Y) 8-tooth Adjustable QD Tension Star-Nut + Rear Stainless Indexing Screw
    sn_pts = [((4.10 if i % 2 == 0 else 3.35) * cos(i * tau / 16.0) + 11.2,
               (4.10 if i % 2 == 0 else 3.35) * sin(i * tau / 16.0) - 11.0) for i in range(16)]
    starnut = B._extr('VGR_StarNut', Y, sn_pts, -16.25, -13.5)
    B._bool(starnut, B._cyl('__sn_c', Y, 11.2, -11.0, 1.65, -17.0, -15.0, 16))
    B.finish(starnut, M['STEEL_HW'], bevel=0.06, segs=2)

    sbolt = B._cyl('VGR_StbdBolt', Y, -10.5, -11.0, 3.55, -16.0, -13.6, 24)
    B._bool(sbolt, B._cyl('__sb_h', Y, -10.5, -11.0, 1.85, -16.6, -14.8, 6))
    B.finish(sbolt, M['STEEL_HW'], bevel=0.06, segs=2)

    # B) Octagonal Billet Turret Neck + Satin Ordnance Bronze Tension Ring (Z in [-15.4 .. -33.5] mm)
    oct8 = circle_pts(0, 0, 11.20, 8, pi / 8.0)
    oct16 = []
    for i in range(8):
        a, b = oct8[i], oct8[(i + 1) % 8]
        oct16.append(a)
        oct16.append(((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5))
    neck = B._sweep('VGR_NeckTurret', Z, [
        (-15.2, circle_pts(0, 0, 11.30, 16, pi / 8.0)),
        (-17.5, oct16),
        (-26.8, oct16),
        (-28.0, circle_pts(0, 0, 11.15, 16, pi / 8.0)),
    ])
    # 4 vertical CNC lightening flutes on diagonal faces of turret neck
    for k in range(4):
        a = k * tau / 4.0 + pi / 4.0
        fl = B._cyl(f'__vnf_{k}', Z, 11.9 * cos(a), 11.9 * sin(a), 1.65, -26.2, -18.0, 14)
        B._bool(neck, fl)
    B.finish(neck, M['ALUM_PARK'], bevel=0.09, segs=2)

    # Signature Ordnance Bronze Recoil-Rated Collar Ring (Z in [-27.8 .. -33.6] mm)
    b_ring = B._sweep('VGR_BronzeCollar', Z, [
        (-27.8, circle_pts(0, 0, 11.15, 36)),
        (-28.6, circle_pts(0, 0, 11.55, 36)),
        (-32.8, circle_pts(0, 0, 11.75, 36)),
        (-33.6, circle_pts(0, 0, 11.35, 36)),
    ])
    # Subtle 12 index notches around bronze collar
    for k in range(12):
        a = k * tau / 12.0
        B._bool(b_ring, B._cyl(f'__brn_{k}', Z, 12.25 * cos(a), 12.25 * sin(a), 0.72, -33.8, -27.5, 10))
    B.finish(b_ring, M['BRONZE'], bevel=0.06, segs=2)

    # C) Heavy Straight-Tube Structural Core + Front/Rear Billet Guard Spines + 3D Heavy Cross-Hatch Overmold
    #    (Z in [-33.0 .. -89.0] mm, strictly <= r_vg(z)!)
    core_zs = [-33.0, -38.0, -48.0, -60.0, -72.0, -84.0, -90.5]
    core = B._sweep('VGR_AlumCore', Z, [(z, circle_pts(0, 0, r_vg(z) - 0.65, 48)) for z in core_zs])
    B.finish(core, M['ALUM_PARK'], bevel=0.06, segs=2)

    # Heavy Front (+X) & Rear (-X) Billet Finger-Rest Guard Spines (with crisp finger-index notches!)
    for sx, tag, mat_use in ((1, 'Front', M['ALUM_GUNM']), (-1, 'Rear', M['ALUM_PARK'])):
        rst = []
        for z in (-33.5, -36.0, -44.0, -54.0, -62.0, -72.0, -82.0, -87.5):
            rr = r_vg(z)
            hw = 3.5 if sx > 0 else 3.1
            x0, x1 = sorted((sx * (rr - 2.3), sx * rr))
            rst.append((z, [(x0, -hw), (x1, -hw * 0.74), (x1, hw * 0.74), (x0, hw)]))
        rib = B._sweep(f'VGR_Spine_{tag}', Z, rst)
        for zn in range(-38, -86, -5):
            B._bool(rib, B._slab(f'__vsp_{tag}_{zn}', Z, sx * (r_vg(zn) + 0.15), 0.0, 2.2, 8.8, 0.25, zn - 0.9, zn + 0.9))
        B.finish(rib, mat_use, bevel=0.07, segs=2)

    # True 3D Heavy Orthogonal Waffle / Tactical Grid Rubber-Polymer Overmold (Z in [-33.8 .. -66.5] mm)
    # Distinct from KAG-45M's 45° diamond stipple — heavy rectangular military waffle blocks + recessed side tape-switch channel!
    z0, z1 = -66.5, -33.8
    L = z1 - z0
    n_c, n_z = 20, 7
    nc, nz = n_c * 5, n_z * 5
    verts = []
    for j in range(nz + 1):
        t = j / nz; z = z0 + t * L; rb = r_vg(z)
        ez = min(1.0, min(t, 1.0 - t) / 0.06)
        for i in range(nc):
            th = i * tau / nc
            erib = float(np.clip((abs(sin(th)) - 0.26) / 0.12, 0.0, 1.0))
            # Recessed vertical pressure-switch / thumb channel right along port/starboard centerlines (|cos(th)| < 0.18)!
            in_ch = float(np.clip((abs(cos(th)) - 0.14) / 0.10, 0.0, 1.0))
            # Heavy military waffle blocks
            gu = abs(((th * n_c / tau) % 1.0) - 0.5) * 2.0
            gv = abs((((z - z0) * n_z / L) % 1.0) - 0.5) * 2.0
            block = float(np.clip(min(gu, gv) * 3.0 - 0.45, 0.0, 1.0))
            dh = (0.30 * (1.0 - in_ch) + block * in_ch) * ez * erib
            r = (rb - 0.68) + 0.68 * dh
            verts.append((r * cos(th), r * sin(th), z))
    faces = []
    for j in range(nz):
        p0, p1 = j * nc, (j + 1) * nc
        for i in range(nc):
            k = (i + 1) % nc
            faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
    waffle = B._mk('VGR_WafflePolymer', verts, faces)
    B.finish(waffle, M['POLY_RUBB'], bevel=0.0, flat=True)

    # 4 Deep Wide Ordnance Lower Traction Grooves (Z in [-87.8 .. -66.2] mm)
    rpts = [(-88.0, r_vg(-88.0) - 0.68)]
    for k in range(4):
        za = -86.8 + k * 5.0
        rm = r_vg(za + 2.0) - 0.18
        rpts.extend([(za, rm - 0.85), (za + 0.55, rm), (za + 3.25, rm), (za + 3.80, rm - 0.85)])
    rpts.append((-66.0, r_vg(-66.0) - 0.68))
    rings = B._sweep('VGR_LowerRings', Z, [(z, circle_pts(0, 0, r, 48)) for z, r in rpts])
    for sy in (-1, 1):
        B._bool(rings, B._slab(f'__vrf_{sy}', Y, 0.0, -76.8, 5.2, 23.0, 0.8, sy * 12.3, sy * 16.0))
    B.finish(rings, M['DLC_DARK'], bevel=0.07, segs=2)

    # D) Heavy Flared Pinky Collar + Lanyard Cross-Pin + EPDM O-Ring + 12-Flute CR123 Waterproof Battery Cap
    #    (Z in [-102.7 .. -87.8] mm)
    bfl = B._sweep('VGR_BaseCollar', Z, [
        (-93.8, circle_pts(0, 0, 11.20, 48)),
        (-92.2, circle_pts(0, 0, 13.35, 48)),
        (-88.8, circle_pts(0, 0, 13.45, 48)),
        (-87.8, circle_pts(0, 0, 12.70, 48)),
    ])
    for k in range(6):
        a = k * tau / 6.0 + pi / 6.0
        B._bool(bfl, B._cyl(f'__vbc_{k}', Z, 14.3 * cos(a), 14.3 * sin(a), 1.9, -94.5, -87.0, 16))
    B.finish(bfl, M['ALUM_GUNM'], bevel=0.08, segs=2)

    # Stainless lanyard / retention cross-pin through base collar
    lpin = B._cyl('VGR_LanyardPin', X, 0.0, -90.5, 1.45, -13.15, 13.15, 18)
    B.finish(lpin, M['STEEL_HW'], bevel=0.05, segs=2)

    # Matte waterproof EPDM O-ring seal
    oring = B._sweep('VGR_ORing', Z, [
        (-94.3, circle_pts(0, 0, 9.7, 36)),
        (-93.8, circle_pts(0, 0, 10.45, 36)),
        (-93.3, circle_pts(0, 0, 9.7, 36)),
    ])
    B.finish(oring, M['ORING'], bevel=0.04, segs=1)

    # 12-Flute Heavy Knurled CR123 Battery Storage Endcap (Z in [-102.7 .. -94.2] mm, Ø20.0 mm!)
    nf = 24
    cpts = [((10.05 if i % 2 == 0 else 9.15) * cos(i * tau / nf),
             (10.05 if i % 2 == 0 else 9.15) * sin(i * tau / nf)) for i in range(nf)]
    cap = B._sweep('VGR_BatteryCap', Z, [
        (-102.6, circle_pts(0, 0, 8.70, nf)),
        (-101.0, cpts),
        ( -95.0, cpts),
        ( -94.2, circle_pts(0, 0, 9.55, nf)),
    ])
    B._bool(cap, B._cyl('__vcap_r', Z, 0.0, 0.0, 7.1, -104.0, -101.8, 32))
    B._bool(cap, B._slab('__vcap_s', Z, 0.0, 0.0, 11.2, 2.3, 0.45, -104.0, -100.0))
    B.finish(cap, M['ALUM_PARK'], bevel=0.08, segs=2)

    # Amber-bronze center detent stud inside cap coin-slot
    cstud = B._cyl('VGR_CapDetent', Z, 0.0, 0.0, 2.1, -100.5, -99.2, 20)
    B.finish(cstud, M['BRONZE'], bevel=0.05, segs=1)

    # E) Industrial Faceted Cut-Stencil Markings (ALL DET=+1, UNOBSTRUCTED)
    B.add_slashes('VGR_Slash', [11.2, 10.05, 8.90], lambda kx: port_mat(kx, -3.5, 15.68), M['AMBER'], M['ETCH_WHT'], h=0.90)
    B.add_stencil('VGR_Dec_PortHero', 'VGR-90S',      1.80, M['ETCH_WHT'],  port_mat(-2.2, -3.5, 15.68), tracking=0.18)
    B.add_stencil('VGR_Dec_QD',       'QD',           1.15, M['ETCH_WHT'],  port_mat( 4.0, -11.0, 16.38), tracking=0.16)
    B.add_stencil('VGR_Dec_Mil',      'MIL-STD-1913', 1.28, M['ETCH_WHT'],  stbd_mat( 0.0, -3.5, -15.68), tracking=0.15)
    B.add_stencil('VGR_Dec_Spec',     'HD-7075',      1.05, M['ETCH_MUTE'], stbd_mat( 0.0, -11.0, -16.23), tracking=0.14)


# ==============================================================================
# 2) SVF-4K (`tactical_vertical_foregrip` · 战术垂直握把)
#    Pinched-Neck Quick-ADS Polymer + 51.4 mm CNC Satin Titanium-Gunmetal Clamp
#    Exact 1:1 envelope with Legacy_TVG_M4: 51.4 x 30.6 x 107.9 mm, Z in [-103.5 .. +4.38] mm
# ==============================================================================
def build_svf4k(col, M):
    B = ConceptBuilder(col)

    def oval_env(z):
        # Strictly inside measured Legacy_TVG_M4 oval cross-section (rx along X, ry along Y, cx slight forward sweep!)
        zs  = np.array([-103.2, -96.0, -84.0, -72.0, -60.0, -48.0, -36.0, -28.0, -20.0, -14.0])
        rxs = np.array([ 19.70, 19.85, 19.75, 19.45, 19.05, 18.75, 17.75, 16.20, 20.60, 23.60])
        rys = np.array([ 11.75, 11.65, 11.45, 11.30, 11.15, 10.95, 10.45,  9.95, 11.55, 13.80])
        cxs = np.array([  0.00,  0.15,  0.22,  0.25,  0.28,  0.22,  0.10,  0.00,  0.00,  0.00])
        return float(np.interp(z, zs, rxs)), float(np.interp(z, zs, rys)), float(np.interp(z, zs, cxs))

    # A) 51.4 mm Low-Profile Two-Piece CNC Satin Titanium-Gunmetal Rail Clamp (Z in [-14.2 .. +4.35] mm)
    # Exact match to Legacy_TVG_M4 rail profile (top ears Z=+4.35, rail channel floor Z=-4.0, clamp body Z in [-14.2..-4.0])
    clamp_prof = [
        (-14.4, -13.6), (-13.2, -14.2), (13.4, -14.2), (14.5, -13.2),
        ( 14.5,  -5.5), ( 15.2,  -4.4), (15.2,   2.8), (13.6,   4.35),
        ( 11.0,   4.35),( 10.5,   2.0), (12.0,   0.0), (10.6,  -2.2),
        ( 10.6,  -4.0), ( -7.8,  -4.0), (-7.8, -13.6),
    ]
    clamp = B._extr('SVF_ClampMain', X, clamp_prof, -25.4, 25.4)
    for sx in (-1, 1):
        B._bool(clamp, B._slab(f'__svc2_{sx}', Y, sx * 25.8, -14.2, 4.6, 4.6, 0.2, -18.0, 18.0))
    for bx in (-18.6, 18.6):
        B._bool(clamp, B._cyl(f'__svbh2_{bx}', Y, bx, -9.2, 2.9, -17.0, 17.0, 22))
        B._bool(clamp, B._cyl(f'__svnh2_{bx}', Y, bx, -9.2, 3.8, 12.3, 17.0, 6))
    B._bool(clamp, B._slab('__sv_pnp2', Y, 0.0, -9.2, 26.8, 5.2, 0.8, 13.7, 17.0))
    B._bool(clamp, B._slab('__sv_ear2', Y, 0.0, -0.4, 41.0, 2.4, 0.5, 14.4, 17.0))
    B.finish(clamp, M['TITAN_CLM'], bevel=0.13, segs=3)

    pplate = B._slab('SVF_PortPlate', Y, 0.0, -9.2, 25.8, 4.4, 0.65, 13.65, 14.42)
    B.finish(pplate, M['DLC_DARK'], bevel=0.06, segs=2)

    # Separate Starboard (-Y) Dark-Charcoal Billet Clamping Jaw (striking two-tone CNC contrast!)
    jaw_prof = [
        (-14.5, -13.0), (-13.5, -14.2), (-8.1, -14.2), (-8.1, -4.0),
        (-10.6,  -4.0), (-10.6,  -2.2), (-12.0,  0.0), (-10.5,  2.0),
        (-11.0,   4.35),(-13.6,   4.35),(-15.2,  2.8), (-15.2, -4.4),
        (-14.5,  -5.5),
    ]
    jaw = B._extr('SVF_ClampJaw', X, jaw_prof, -25.2, 25.2)
    for sx in (-1, 1):
        B._bool(jaw, B._slab(f'__svjc_{sx}', Y, sx * 25.6, -14.2, 4.4, 4.4, 0.2, -18.0, -7.0))
    for bx in (-18.6, 18.6):
        B._bool(jaw, B._cyl(f'__svjcb_{bx}', Y, bx, -9.2, 4.15, -17.0, -12.0, 26))
        B._bool(jaw, B._cyl(f'__svjbh_{bx}', Y, bx, -9.2, 2.65, -17.0,  -6.0, 18))
    # 4 sleek angled/vertical weight-relief slots on starboard jaw center bay
    for rx in (-6.0, -2.0, 2.0, 6.0):
        B._bool(jaw, B._slab(f'__svjr_{rx}', Y, rx, -8.8, 1.5, 5.2, 0.35, -17.0, -13.75))
    B.finish(jaw, M['ALUM_MAIN'], bevel=0.12, segs=3)

    # Hardened Picatinny Recoil Lug at X = 0
    lug = B._slab('SVF_RecoilLug', Z, 0.0, 0.0, 5.0, 21.0, 0.35, -4.2, 0.2)
    B.finish(lug, M['DLC_DARK'], bevel=0.08, segs=2)

    # Twin Stainless Torx T25 Cross-Bolts (-Y) & Hex Barrels (+Y) at X = +/-18.6, Z = -9.2
    for idx, bx in enumerate((-18.6, 18.6)):
        bolt = B._cyl(f'SVF_TorxBolt_{idx}', Y, bx, -9.2, 3.80, -14.45, -12.0, 28)
        star = [((bx + (2.05 if k % 2 == 0 else 1.32) * cos(k * tau / 12.0)),
                 (-9.2 + (2.05 if k % 2 == 0 else 1.32) * sin(k * tau / 12.0))) for k in range(12)]
        B._bool(bolt, B._extr(f'__svst_{idx}', Y, star, -15.2, -13.2))
        B.finish(bolt, M['STEEL_HW'], bevel=0.06, segs=2)

        nut = B._cyl(f'SVF_HexNut_{idx}', Y, bx, -9.2, 3.55, 12.2, 14.35, 6)
        B._bool(nut, B._cyl(f'__svnhc_{idx}', Y, bx, -9.2, 1.75, 13.2, 15.0, 14))
        B.finish(nut, M['STEEL_HW'], bevel=0.07, segs=2)

    # B) Pinched-Neck CNC Reinforcement Collar & Cross-Pin Bridge (Z in [-13.8 .. -26.5] mm)
    #    Smoothly transitions 51.4 mm metal clamp into 33x20 mm pinched ergonomic polymer neck!
    n_st = []
    for z in (-13.8, -16.2, -19.5, -23.0, -26.2):
        rx, ry, cx = oval_env(z)
        n_st.append((z, superellipse_pts(cx, 0.0, rx - 0.15, ry - 0.10, 48, p=2.8 if z > -18 else 2.3)))
    neck_sh = B._sweep('SVF_NeckBridge', Z, n_st)
    # Sculpted weight-relief scallop pockets on port/starboard flanks of metal collar
    for sy in (-1, 1):
        B._bool(neck_sh, B._slab(f'__svnp_{sy}', Y, 0.0, -19.0, 24.0, 4.6, 1.1, sy * 10.6, sy * 15.0))
    B.finish(neck_sh, M['ALUM_GUNM'], bevel=0.09, segs=2)

    # Crimson high-speed index stripe inset on port side of pinched-neck bridge
    cpip = B._slab('SVF_CrimsonIndex', Y, 0.0, -19.0, 10.5, 1.45, 0.25, 10.55, 11.45)
    B.finish(cpip, M['CRIMSON'], bevel=0.04, segs=1)

    # Stainless structural lock-pin joining metal clamp bridge to Nylon-66 polymer chassis (Z = -25.0 mm)
    npin = B._cyl('SVF_NeckPin', Y, 0.0, -25.2, 1.85, -10.2, 10.2, 20)
    B.finish(npin, M['STEEL_HW'], bevel=0.05, segs=2)

    # C) Sleek Pinched-Neck Oval Matte Nylon-66 Polymer Body (Z in [-96.5 .. -24.5] mm)
    #    Strictly conforms to oval_env(z) — narrow 20->23 mm side profile, 33->40 mm front-rear!
    body_zs = [-96.8, -92.0, -82.0, -70.0, -58.0, -46.0, -36.0, -30.5, -27.5, -24.8]
    body_st = []
    for z in body_zs:
        rx, ry, cx = oval_env(z)
        body_st.append((z, superellipse_pts(cx, 0.0, rx - 0.10, ry - 0.05, 56, p=2.35)))
    body = B._sweep('SVF_PolymerBody', Z, body_st)

    # Sculpted recessed beveled grip-panel framing pockets on BOTH Port (+Y) & Starboard (-Y) flanks!
    for sy in (-1, 1):
        # Upper flank recessed window (Z in [-37 .. -56]) + Lower flank recessed window (Z in [-59 .. -91])
        # Actually one sleek continuous tapered ergonomic recess (Z in [-37 .. -91], width 21 mm) with angled ribs!
        B._bool(body, B._slab(f'__svfp_{sy}', Y, 0.2, -64.0, 21.5, 52.0, 3.6, sy * 9.85, sy * 14.0))

    # Aggressive Horizontal Directional Finger-Index Serrations on Front (+X) & Rear (-X) curved edges!
    for sx in (-1, 1):
        for zn in range(-36, -93, -4):
            rx, ry, cx = oval_env(zn)
            B._bool(body, B._slab(f'__svfr_{sx}_{zn}', Z, cx + sx * (rx + 0.15), 0.0, 2.3, 13.5, 0.35, zn - 0.85, zn + 0.85))
    B.finish(body, M['POLY_NYLON'], bevel=0.08, segs=2)

    # True 3D Fine Micro-Diamond Tactical Grip Panels seated flush inside Port & Starboard oval flank pockets!
    z0, z1 = -88.5, -39.5
    Lz = z1 - z0
    x0, x1 = -9.4, 9.8
    Lx = x1 - x0
    nx, nz = 12 * 4, 24 * 4
    for sy, side_nm in ((1, 'Port'), (-1, 'Stbd')):
        verts = []
        for j in range(nz + 1):
            tz = j / nz; z = z0 + tz * Lz
            rx, ry, cx = oval_env(z)
            ez = min(1.0, min(tz, 1.0 - tz) / 0.06)
            for i in range(nx + 1):
                tx = i / nx; x = x0 + tx * Lx
                ex = min(1.0, min(tx, 1.0 - tx) / 0.08)
                # Diagonal chevron/diamond micro-stippling!
                g1 = abs(((tx * 12.0 + tz * 24.0) % 1.0) - 0.5) * 2.0
                g2 = abs(((tx * 12.0 - tz * 24.0) % 1.0) - 0.5) * 2.0
                dh = float(np.clip(min(g1, g2) * 2.2 - 0.25, 0.0, 1.0)) * ex * ez
                # Subtle structural diagonal divider bar across mid-panel (Z around -56 mm)
                mid_bar = 1.0 if abs(z - (-56.0 + (x * 0.25))) < 1.35 else 0.0
                y_val = sy * (9.78 + 0.68 * max(dh, mid_bar * 0.92 * ex))
                verts.append((x, y_val, z))
        faces = []
        stride = nx + 1
        for j in range(nz):
            p0, p1 = j * stride, (j + 1) * stride
            for i in range(nx):
                faces.append((p0 + i, p0 + i + 1, p1 + i + 1, p1 + i))
        panel = B._mk(f'SVF_DiamondPanel_{side_nm}', verts, faces)
        B.finish(panel, M['POLY_RUBB'], bevel=0.0, flat=True)

    # D) Beveled Gunmetal Quick-Latch Oval Tactical Baseplate / Hand-Stop Bumper (Z in [-103.5 .. -96.4] mm)
    #    Matches Legacy_TVG_M4 exact 39.8 x 23.8 mm flared floorplate (NOT a round cap!)
    bp_st = [
        (-103.4, superellipse_pts(0.0, 0.0, 18.6, 10.6, 48, p=2.5)),
        (-102.0, superellipse_pts(0.0, 0.0, 19.75, 11.75, 48, p=2.5)),
        ( -97.6, superellipse_pts(0.0, 0.0, 19.85, 11.70, 48, p=2.5)),
        ( -96.4, superellipse_pts(0.0, 0.0, 19.30, 11.40, 48, p=2.5)),
    ]
    bplate = B._sweep('SVF_BasePlate', Z, bp_st)
    # Recessed internal storage latch floor + press-tab cutout on underside
    B._bool(bplate, B._slab('__svbp_r', Z, 0.0, 0.0, 26.0, 13.5, 3.2, -104.5, -102.3))
    B._bool(bplate, B._slab('__svbp_t', Z, -9.5, 0.0, 5.2, 7.2, 1.0, -104.5, -100.8))
    # Rear angled lanyard loop slot on baseplate rear
    B._bool(bplate, B._slab('__svbp_l', Y, -16.8, -99.8, 3.6, 3.4, 0.7, -14.0, 14.0))
    B.finish(bplate, M['TITAN_CLM'], bevel=0.08, segs=2)

    # Dark-DLC press-release latch button inside oval baseplate underside
    blatch = B._slab('SVF_BaseLatch', Z, -9.5, 0.0, 4.2, 6.2, 0.8, -102.7, -101.2)
    B.finish(blatch, M['DLC_DARK'], bevel=0.05, segs=1)

    # E) Industrial Faceted Cut-Stencil Markings (ALL DET=+1, UNOBSTRUCTED)
    B.add_slashes('SVF_Slash', [9.6, 8.45, 7.30], lambda kx: port_mat(kx, -9.2, 14.45), M['CRIMSON'], M['ETCH_WHT'], h=0.95)
    B.add_stencil('SVF_Dec_PortHero', 'SVF-4K',       1.92, M['ETCH_WHT'],  port_mat(-2.4, -9.2, 14.45), tracking=0.18)
    B.add_stencil('SVF_Dec_Poly',     'POLY-7075',    1.15, M['ETCH_MUTE'], port_mat( 0.0, -32.2, 10.22), tracking=0.14)
    B.add_stencil('SVF_Dec_Mil',      'MIL-STD-1913', 1.32, M['ETCH_WHT'],  stbd_mat( 0.0,  -1.2, -15.23), tracking=0.15)
    B.add_stencil('SVF_Dec_Trq',      'T25 3.5NM',    1.08, M['ETCH_WHT'],  stbd_mat( 0.0, -13.1, -14.53), tracking=0.14)


if __name__ == '__main__':
    out_blend = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
    out_blend.parent.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'

    M = make_shared_mats()
    col_vg  = bpy.data.collections.new('VGR90S_Concept'); sc.collection.children.link(col_vg)
    col_tvg = bpy.data.collections.new('SVF4K_Concept');  sc.collection.children.link(col_tvg)

    build_vgr90s(col_vg, M)
    print('BUILD_VGR90S_OK', flush=True)
    build_svf4k(col_tvg, M)
    print('BUILD_SVF4K_OK', flush=True)

    # Append legacy VG_M4 & TVG_M4 for exact 1:1 comparison plate
    leg_path = Path(r'D:\FPS3D\FPSGAME\Work\VerticalGrips_20261220\Audit\Legacy_VerticalGrips_MM.blend')
    col_leg = bpy.data.collections.new('Legacy_VerticalGrips'); sc.collection.children.link(col_leg)
    with bpy.data.libraries.load(str(leg_path), link=False) as (a, b):
        b.objects = ['Legacy_VG_M4', 'Legacy_TVG_M4']
    m_leg = make_pbr('M_Legacy_FlatGrey', (0.055, 0.060, 0.066), metallic=0.10, roughness=0.58)
    for nm in ('Legacy_VG_M4', 'Legacy_TVG_M4'):
        o = bpy.data.objects[nm]
        col_leg.objects.link(o)
        o.data.materials.clear()
        o.data.materials.append(m_leg)

    for nm, col in (('VGR-90S', col_vg), ('SVF-4K', col_tvg)):
        tris = sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in col.objects if o.type == 'MESH')
        pts = np.vstack([np.array([list(o.matrix_world @ v.co) for v in o.data.vertices]) for o in col.objects if o.type == 'MESH'])
        print(f'{nm:8s}_CONCEPT_DONE | parts={len(col.objects):2d} | tris={tris:5d} | min={pts.min(0).round(2)} | max={pts.max(0).round(2)} | size={(pts.max(0)-pts.min(0)).round(2)} mm', flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
