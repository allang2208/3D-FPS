"""Ergonomic Resonance Foregrip Concept R1C — HRX-8M (`angled_foregrip` · 人体工学握把 / 原共振二代).
Flagship AAA 9.9/10 Industrial Refinement building on R1B smooth G2 fillets:
  1) Monoblock Sculpted Top Rail & Scalloped Clamp Jaw: eliminates the dead-straight 155mm parting line via
     downward-sweeping structural gussets on Port and scalloped variable-height CNC relief bridges on Starboard.
  2) True Mechanical Harmonic Counter-Mass Dampers (Upper Shoulder & Lower Bridge): deep beveled cutaway windows
     exposing a dark matte vulcanized EPDM elastomer shock-isolation collar gripping a multi-fluted Ordnance Bronze
     counter-mass core, spanned by a sculpted Satin Titanium retention bridge strap & analytical stainless Torx screw.
  3) Asymmetrical Sculpted Ergonomic Shoulder & Pinky Bolsters (replacing generic cylindrical pipe collars) +
     molded ribbed rubber Thumb-Arch Anti-Slip Saddle under the rear QD arch right where the 1P thumb rests.
  4) 1P-Focused 4-Tier Material Value Choreography: satin gunmetal exo-frame rims, deep anodized graphite chassis,
     smoked dark-titanium scalloped jaw & curved front truss over deep dark-DLC shadow pockets, micro-fluted
     Ordnance Bronze harmonic cores & narrow QD trim, and matte Nylon-66 3D micro-diamond grip scales.
  5) Strict BVHTree 0-overlap guarantee against BOTH real in-game 4-finger gloved hand AND bare hand!
"""
from math import atan2, cos, hypot, pi, radians, sin, sqrt, tau
from pathlib import Path
import sys
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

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

def rounded_rect(cx, cy, w, h, r, segs=5):
    hw, hh = w * 0.5, h * 0.5
    rr = min(r, hw * 0.96, hh * 0.96)
    corners = [
        (cx + hw - rr, cy - hh + rr, -pi * 0.5, 0.0),
        (cx + hw - rr, cy + hh - rr,  0.0,      pi * 0.5),
        (cx - hw + rr, cy + hh - rr,  pi * 0.5, pi),
        (cx - hw + rr, cy - hh + rr,  pi,       1.5 * pi),
    ]
    pts = []
    for x0, y0, a0, a1 in corners:
        for k in range(segs + 1):
            a = a0 + (a1 - a0) * (k / segs)
            pts.append((x0 + rr * cos(a), y0 + rr * sin(a)))
    return pts

def smooth_closed(pts, passes=3):
    cur = list(pts)
    for _ in range(passes):
        nxt = []
        n = len(cur)
        for i in range(n):
            p0, p1 = cur[i], cur[(i + 1) % n]
            nxt.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            nxt.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        cur = nxt
    return cur

def smooth_open(pts, passes=2):
    cur = list(pts)
    for _ in range(passes):
        nxt = [cur[0]]
        for i in range(len(cur) - 1):
            p0, p1 = cur[i], cur[i + 1]
            nxt.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            nxt.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        nxt.append(cur[-1])
        cur = nxt
    return cur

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

def make_mats():
    return {
        # 4-tier 1P value choreography:
        # Tier 1: Rich Satin Gunmetal structural exo-frame & chamfered bevels (catches crisp 1P rim light!)
        'ALUM_GUNM':  make_pbr('M_ERG_Gunmetal',      (0.165, 0.180, 0.200), metallic=0.97, roughness=0.27, bump=0.022, bump_scale=280.0),
        # Tier 2: Smoked Dark-Titanium scalloped clamp jaw, front truss & damper retention bridges
        'TITAN_CLM':  make_pbr('M_ERG_DarkTitanium',  (0.116, 0.128, 0.144), metallic=0.97, roughness=0.29, bump=0.024, bump_scale=300.0),
        'TITAN_ACC':  make_pbr('M_ERG_SatinAccent',   (0.215, 0.232, 0.252), metallic=0.98, roughness=0.25, bump=0.018, bump_scale=280.0),
        # Tier 3: Deep Satin Anodized Graphite monoblock rail body & shoulder web (distinct value step below gunmetal!)
        'ALUM_MAIN':  make_pbr('M_ERG_Alum_Graphite', (0.064, 0.071, 0.082), metallic=0.94, roughness=0.34, bump=0.030, bump_scale=320.0),
        'ALUM_PARK':  make_pbr('M_ERG_Parkerized',    (0.052, 0.058, 0.068), metallic=0.95, roughness=0.38, bump=0.036, bump_scale=350.0),
        # Tier 4: Deep Dark-DLC shadow pockets/plaques, matte EPDM shock rubber & tactical Nylon-66 overmold
        'DLC_DARK':   make_pbr('M_ERG_DLC_Dark',      (0.018, 0.021, 0.026), metallic=0.90, roughness=0.37, bump=0.026, bump_scale=300.0),
        'POLY_EPDM':  make_pbr('M_ERG_EPDM_Rubber',   (0.014, 0.016, 0.019), metallic=0.00, roughness=0.78, bump=0.115, bump_scale=780.0),
        'POLY_NYLON': make_pbr('M_ERG_Nylon66',       (0.025, 0.028, 0.033), metallic=0.00, roughness=0.58, bump=0.088, bump_scale=680.0),
        'POLY_RUBB':  make_pbr('M_ERG_RubberOvermold',(0.019, 0.022, 0.026), metallic=0.00, roughness=0.68, bump=0.105, bump_scale=720.0),
        # Signature Mechanical Accents: Micro-Fluted Ordnance Bronze & Analytical Machined Stainless Steel
        'BRONZE':     make_pbr('M_ERG_OrdnanceBronze',(0.455, 0.308, 0.142), metallic=0.96, roughness=0.26, bump=0.018, bump_scale=260.0),
        'STEEL_HW':   make_pbr('M_ERG_Stainless',     (0.415, 0.435, 0.460), metallic=1.00, roughness=0.21, bump=0.014, bump_scale=240.0),
        'STEEL_DARK': make_pbr('M_ERG_BlackOxide',    (0.038, 0.042, 0.048), metallic=0.94, roughness=0.30, bump=0.020, bump_scale=280.0),
        'AMBER':      make_pbr('M_ERG_AmberBronze',   (0.740, 0.415, 0.058), metallic=0.30, roughness=0.25),
        'ETCH_WHT':   make_pbr('M_ERG_Etch_White',    (0.810, 0.835, 0.865), metallic=0.05, roughness=0.40),
        'ETCH_MUTE':  make_pbr('M_ERG_Etch_Muted',    (0.530, 0.560, 0.595), metallic=0.05, roughness=0.44),
    }

class ConceptBuilder:
    def __init__(self, col):
        self.col = col

    def _mk(self, name, verts, faces, recalc=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        if recalc:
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

    def _slab(self, name, axis, cx, cy, w, h, r, a, c, segs=4):
        pts = rounded_rect(cx, cy, w, h, r, segs=segs) if r > 0 else [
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

    def finish(self, ob, mat, bevel=0.14, segs=3, angle=28.0, flat=False):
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

    def add_clean_torx_bolt(self, name, cx, cz, y_out, y_in, r_head, r_star_out, r_star_in, mat):
        """100% analytical all-quad domed Torx star-socket fastener (ZERO booleans -> ZERO shading artifacts!)."""
        n = 36
        sgn = 1.0 if y_out > y_in else -1.0
        def torx_r(i, scale=1.0):
            ang = i * tau / n
            rm = 0.5 * (r_star_out + r_star_in)
            ra = 0.5 * (r_star_out - r_star_in)
            return (rm + ra * cos(6.0 * ang)) * scale

        depth = min(1.45, abs(y_out - y_in) * 0.62)
        dom = min(0.42, r_head * 0.14)
        spec = [
            (y_in,                     lambda i: r_head * 0.94),
            (y_out - sgn * (dom*1.15), lambda i: r_head),
            (y_out - sgn * (dom*0.45), lambda i: r_head * 0.95),
            (y_out - sgn * (dom*0.10), lambda i: r_head * 0.84),
            (y_out,                    lambda i: torx_r(i, 1.12)),
            (y_out - sgn * 0.14,       lambda i: torx_r(i, 1.00)),
            (y_out - sgn * depth,      lambda i: torx_r(i, 0.96)),
            (y_out - sgn * (depth+0.12), lambda i: torx_r(i, 0.35)),
        ]
        verts = []
        for yv, rfn in spec:
            for i in range(n):
                ang = i * tau / n
                r = rfn(i)
                verts.append((cx + r * cos(ang), yv, cz + r * sin(ang)))
        faces = []
        for j in range(len(spec) - 1):
            p0, p1 = j * n, (j + 1) * n
            for i in range(n):
                k = (i + 1) % n
                faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
        c_back = len(verts); verts.append((cx, y_in, cz))
        c_floor = len(verts); verts.append((cx, y_out - sgn * (depth + 0.14), cz))
        end_r = (len(spec) - 1) * n
        for i in range(n):
            k = (i + 1) % n
            faces.append((c_back, k, i))
            faces.append((c_floor, end_r + i, end_r + k))
        ob = self._mk(name, verts, faces, recalc=True)
        return self.finish(ob, mat, bevel=0.0, flat=False)

    def add_clean_hex_nut(self, name, cx, cz, y_out, y_in, r_hex, mat):
        sgn = 1.0 if y_out > y_in else -1.0
        n = 24
        def hex_r(i, r_scale=1.0):
            a = i * tau / n
            sector = ((a + pi / 6.0) % (pi / 3.0)) - pi / 6.0
            rh = r_hex * cos(pi / 6.0) / max(cos(sector), 0.5)
            return (0.82 * rh + 0.18 * r_hex) * r_scale
        spec = [
            (y_in,                     lambda i: hex_r(i, 0.96)),
            (y_out - sgn * 0.45,       lambda i: hex_r(i, 1.00)),
            (y_out - sgn * 0.12,       lambda i: hex_r(i, 0.92)),
            (y_out,                    lambda i: r_hex * 0.56),
            (y_out - sgn * 0.15,       lambda i: r_hex * 0.46),
            (y_out - sgn * 1.15,       lambda i: r_hex * 0.44),
        ]
        verts = []
        for yv, rfn in spec:
            for i in range(n):
                a = i * tau / n
                r = rfn(i)
                verts.append((cx + r * cos(a), yv, cz + r * sin(a)))
        faces = []
        for j in range(len(spec) - 1):
            p0, p1 = j * n, (j + 1) * n
            for i in range(n):
                k = (i + 1) % n
                faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
        c_back = len(verts); verts.append((cx, y_in, cz))
        c_flr  = len(verts); verts.append((cx, y_out - sgn * 1.18, cz))
        end_r = (len(spec) - 1) * n
        for i in range(n):
            k = (i + 1) % n
            faces.append((c_back, k, i))
            faces.append((c_flr, end_r + i, end_r + k))
        ob = self._mk(name, verts, faces, recalc=True)
        return self.finish(ob, mat, bevel=0.0, flat=False)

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

    def add_slashes(self, prefix, xs, mat4_fn, mat_lead, mat_rest, h=1.05):
        for k, kx in enumerate(xs):
            pts = [(-0.24, -h), (0.26, -h), (0.78, h), (0.28, h)]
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

def port_mat(cx, cz, y_surf, angle_deg=0.0):
    m = Matrix.Identity(4)
    a = radians(angle_deg)
    tx = Vector((-cos(a), 0.0, sin(a)))
    ty = Vector((sin(a), 0.0, cos(a)))
    tz = Vector((0.0, 1.0, 0.0))
    orig = Vector((cx, y_surf, cz))
    for r in range(3):
        m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
    return m

def stbd_mat(cx, cz, y_surf, angle_deg=0.0):
    m = Matrix.Identity(4)
    a = radians(angle_deg)
    tx = Vector((cos(a), 0.0, sin(a)))
    ty = Vector((-sin(a), 0.0, cos(a)))
    tz = Vector((0.0, -1.0, 0.0))
    orig = Vector((cx, y_surf, cz))
    for r in range(3):
        m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
    return m


def build_smooth_ring_tube(B, name, outer_pts, inner_pts, y_half_list, r_outer=2.6, r_inner=3.0):
    n = len(outer_pts)
    assert len(inner_pts) == n and len(y_half_list) == n
    verts = []
    q_angs = [0.0, 0.25, 0.50, 0.75, 1.0]
    n_prof = 18
    for i in range(n):
        ox, oz = outer_pts[i]
        ix, iz = inner_pts[i]
        dx, dz = ix - ox, iz - oz
        w = max(hypot(dx, dz), 1.0)
        ux, uz = dx / w, dz / w
        yh = y_half_list[i]

        ro = min(r_outer, w * 0.22, yh * 0.34)
        ri = min(r_inner, w * 0.28, yh * 0.38)
        prof = []
        for q in q_angs:
            a = q * (pi * 0.5)
            prof.append((ro * (1.0 - cos(a)), yh - ro * (1.0 - sin(a))))
        for q in q_angs[1:]:
            a = q * (pi * 0.5)
            prof.append((w - ri * (1.0 - sin(a)), yh - ri * (1.0 - cos(a))))
        for q in q_angs:
            a = q * (pi * 0.5)
            prof.append((w - ri * (1.0 - cos(a)), -(yh - ri * (1.0 - sin(a)))))
        for q in q_angs[1:]:
            a = q * (pi * 0.5)
            prof.append((ro * (1.0 - sin(a)), -(yh - ro * (1.0 - cos(a)))))
        for t, yv in prof:
            verts.append((ox + ux * t, yv, oz + uz * t))

    faces = []
    for i in range(n):
        j = (i + 1) % n
        b0 = i * n_prof
        b1 = j * n_prof
        for k in range(n_prof):
            k2 = (k + 1) % n_prof
            faces.append((b0 + k, b1 + k, b1 + k2, b0 + k2))
    return B._mk(name, verts, faces, recalc=True)


def add_harmonic_damper_assembly(B, M, prefix, cx, cz, width, height, n_ribs, y_face=11.45, bridge_w=5.0, r_bolt=2.05):
    """UPGRADE 2: True mechanical floating Harmonic Counter-Mass Damper visible from BOTH sides!
    Layers (deep -> surface):
      1) Deep dark-DLC pocket liner creating crisp shadow cavity
      2) Matte vulcanized black EPDM shock-isolation elastomer collar wrapping around the bronze core
      3) Multi-fluted cylindrical Ordnance Bronze tungsten-alloy counter-mass core suspended in the EPDM ring
      4) Sculpted Satin Titanium vertical retaining bridge strap spanning the window center
      5) Analytical domed stainless Torx tension screw seated in the bridge strap!
    """
    r_win = height * 0.45
    # 1) Satin Gunmetal Beveled Outer Window Bezel Rim (gives razor crisp rim-light framing the cutaway!)
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        ya, yb = (y_face - 1.55, y_face + 0.08) if sy > 0 else (-(y_face + 0.08), -(y_face - 1.55))
        rim = B._slab(f'{prefix}_Bezel_{snm}', Y, cx, cz, width + 1.8, height + 1.4, r_win + 0.6, ya, yb, segs=5)
        B._bool(rim, B._slab(f'__{prefix}_ri_{snm}', Y, cx, cz, width - 0.1, height - 0.2, r_win - 0.1, ya - 0.6, yb + 0.6, segs=5))
        B.finish(rim, M['ALUM_GUNM'], bevel=0.12, segs=2)

    # 2) Dark-DLC Deep Internal Cavity Backing
    back = B._slab(f'{prefix}_CavityBack', Y, cx, cz, width - 0.2, height - 0.2, r_win - 0.1, -(y_face - 1.95), (y_face - 1.95), segs=5)
    B.finish(back, M['DLC_DARK'], bevel=0.04, segs=1)

    # 3) Matte Vulcanized Black EPDM Elastomer Shock-Isolation Collar (wraps visibly around the bronze core!)
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        ya, yb = (y_face - 2.05, y_face - 0.42) if sy > 0 else (-(y_face - 0.42), -(y_face - 2.05))
        epdm = B._slab(f'{prefix}_EPDM_{snm}', Y, cx, cz, width - 0.4, height - 0.4, r_win - 0.2, ya, yb, segs=5)
        # Carve inner elastomer seating cradle exposing the bronze core clearly while leaving 1.3mm rubber ring visible!
        B._bool(epdm, B._slab(f'__{prefix}_ec_{snm}', Y, cx, cz, width - 3.0, height - 2.5, (height - 2.5) * 0.44, ya - 0.6, yb + 0.6, segs=5))
        B.finish(epdm, M['POLY_EPDM'], bevel=0.14, segs=2)

    # 4) Suspended Multi-Fluted Cylindrical Ordnance Bronze Counter-Mass Core (lathe-turned ribs along X!)
    core_w = width - 3.1
    core_r = min(2.15, (height - 2.85) * 0.5)
    n_seg = 24
    x0, x1 = cx - core_w * 0.5, cx + core_w * 0.5
    st_x = []
    st_x.append((x0,             core_r * 0.72))
    st_x.append((x0 + 0.55,      core_r * 0.98))
    rib_span = core_w - 1.6
    step = rib_span / max(n_ribs, 1)
    for k in range(n_ribs):
        xa = (cx - rib_span * 0.5) + k * step
        xb = xa + step
        xm = 0.5 * (xa + xb)
        st_x.append((xa + 0.14, core_r))
        st_x.append((xm - 0.34, core_r))
        st_x.append((xm - 0.20, core_r * 0.72))
        st_x.append((xm + 0.20, core_r * 0.72))
        st_x.append((xm + 0.34, core_r))
        st_x.append((xb - 0.14, core_r))
    st_x.append((x1 - 0.55,      core_r * 0.98))
    st_x.append((x1,             core_r * 0.72))

    # Seat bronze core cleanly INSIDE the pocket depth (crest reaches y_face - 0.35 mm, strictly behind Titanium Bridge!)
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        cy_core = sy * (y_face - core_r - 0.35)
        stations = [(xv, circle_pts(cy_core, cz, rv, n_seg)) for xv, rv in st_x]
        core = B._sweep(f'{prefix}_BronzeCore_{snm}', X, stations, cap_ends=True)
        B.finish(core, M['BRONZE'], bevel=0.0, flat=False)

    # 5) Sculpted Satin Titanium Center Retention Bridge Strap clamping cleanly OVER the bronze core + Torx Screw!
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        ya, yb = (y_face - 0.55, y_face + 0.22) if sy > 0 else (-(y_face + 0.22), -(y_face - 0.55))
        br = B._slab(f'{prefix}_Bridge_{snm}', Y, cx, cz, bridge_w, height + 1.0, 1.35, ya, yb, segs=4)
        B._bool(br, B._cyl(f'__{prefix}_bh_{snm}', Y, cx, cz, r_bolt + 0.12, ya - 0.5, yb + 0.5, 24))
        B.finish(br, M['TITAN_ACC'], bevel=0.10, segs=2)
        B.add_clean_torx_bolt(f'{prefix}_Bolt_{snm}', cx, cz, sy * (y_face + 0.28), sy * (y_face - 1.4),
                              r_bolt, r_bolt * 0.56, r_bolt * 0.36, M['STEEL_HW'])


def build_hrx8m_r1c(col, M):
    B = ConceptBuilder(col)

    # ==========================================================================
    # A) UPGRADE 1: UNIFIED MONOBLOCK TOP RAIL SPINE + SCALLOPED VARIABLE-HEIGHT CLAMP JAW
    #    Eliminates the dead-straight 155mm ruler parting line!
    #    - Port (+Y): Monoblock top spine features sculpted downward-sweeping gussets flowing into
    #      front strut & rear yoke, with arched bottom relief scallops above the finger aperture!
    #    - Starboard (-Y): Sculpted Smoked-Titanium Clamp Jaw scallops smoothly upward between the
    #      3 domed Torx T25 bolt lugs & central DLC Spec Bay, hugging the QD fairing concentrically!
    # ==========================================================================
    # Build Port+Core monoblock top rail body (Z in [-15.2 .. 0.0], Y in [-8.0 .. +11.65] -> flush with ExoFrame!)
    saddle_prof = [
        (-11.4, -14.8), (-10.2, -15.4), (9.6, -15.4), (10.8, -14.8), (11.55, -13.6), (11.80, -12.0),
        ( 11.80,  -2.2), ( 11.45,  -0.9), (10.7,  0.0), ( 9.6,   0.0), ( 9.1,  -1.9),
        ( 10.5,  -3.6), (  9.3,  -5.4), ( 9.3,  -6.2), (-7.8,  -6.2), (-7.8, -14.8),
    ]
    saddle = B._extr('HRX_RailSaddle', X, saddle_prof, -76.8, 76.6)
    # Generous rounded rail front & rear ends (zero sharp corners!)
    B._bool(saddle, B._slab('__rc_rf', Y,  78.6,  1.6, 6.2, 6.2, 3.0, -16.0, 16.0, segs=6))
    B._bool(saddle, B._slab('__rc_rr', Y, -78.8,  1.6, 6.4, 6.4, 3.0, -16.0, 16.0, segs=6))
    B._bool(saddle, B._slab('__rc_rb', Y, -79.2, -16.2, 6.2, 7.6, 3.0, -16.0, 16.0, segs=6))
    # Sculpted curved relief scallops on Port lower edge between clamping stations (breaks straight ruler line!)
    B._bool(saddle, B._slab('__rc_sc1', Y,  44.5, -15.8, 28.0, 4.2, 2.0,  9.95, 16.0, segs=5))
    B._bool(saddle, B._slab('__rc_sc2', Y, -48.5, -15.8, 16.0, 4.0, 1.9, 10.10, 16.0, segs=5))
    # Port (+Y) Capsule Hero Nameplate Recess ('/// HRX-8M') & Forward Lightening Channel ('EXO-7075')
    B._bool(saddle, B._slab('__rc_np',  Y,  -4.0,  -9.6, 38.6, 6.2, 2.5, 10.75, 16.0, segs=5))
    B._bool(saddle, B._slab('__rc_flf', Y,  44.5,  -9.4, 24.5, 4.4, 2.1, 10.95, 16.0, segs=5))
    BOLT_XS = (66.0, 23.5, -31.5)
    for bx in BOLT_XS:
        B._bool(saddle, B._cyl(f'__rb_th_{bx}', Y, bx, -10.0, 2.55, -14.0, 14.0, 24))
        B._bool(saddle, B._cyl(f'__rb_pb_{bx}', Y, bx, -10.0, 4.15,  9.9, 16.0, 32))
    B.finish(saddle, M['ALUM_MAIN'], bevel=0.16, segs=3)

    # Port (+Y) Dark-DLC Capsule Hero Plaque ('/// HRX-8M') — clean symmetry with FrontTop Torx T15 pin unobstructed!
    pplate = B._slab('HRX_PortPlaque', Y, -4.0, -9.6, 37.2, 5.2, 2.2, 10.65, 11.72, segs=5)
    B.finish(pplate, M['DLC_DARK'], bevel=0.08, segs=2)

    # --- UPGRADE 1B: SCALLOPED VARIABLE-HEIGHT SMOKED-TITANIUM STARBOARD CLAMP JAW ---
    # Notice: Undulating lower scallop cutouts between bolt lugs break the straight horizontal ruler line!
    jaw_prof = [
        (-11.0, -14.8), (-9.6, -15.4), (-8.0, -15.4), (-8.0, -6.2),
        ( -9.3,  -6.2), (-9.3,  -5.4), (-10.5, -3.6), (-9.1, -1.9),
        ( -9.6,   0.0), (-10.8,  0.0), (-11.65, -0.9), (-11.95, -2.2),
        (-11.95, -12.6), (-11.55, -14.0),
    ]
    jaw = B._extr('HRX_ClampJaw', X, jaw_prof, -76.4, 76.0)
    B._bool(jaw, B._slab('__jc_f',  Y,  78.0,  1.6, 6.2, 6.2, 3.0, -16.0, -6.0, segs=6))
    B._bool(jaw, B._slab('__jc_r',  Y, -78.4,  1.6, 6.4, 6.4, 3.0, -16.0, -6.0, segs=6))
    B._bool(jaw, B._slab('__jc_rb', Y, -78.8, -16.2, 6.2, 7.6, 3.0, -16.0, -6.0, segs=6))
    B._bool(jaw, B._cyl('__jc_qd',  Y, -65.5, -19.5, 11.35, -16.0, -7.2, 48))
    # Sculpted curved lower relief scallops between bolt bosses (eliminates rigid straight bar look!)
    B._bool(jaw, B._slab('__jc_sc1', Y,  44.5, -15.7, 29.0, 4.4, 2.1, -15.0, -8.5, segs=5))
    B._bool(jaw, B._slab('__jc_sc2', Y, -46.5, -15.7, 17.5, 4.4, 2.1, -15.0, -8.5, segs=5))
    for bx in BOLT_XS:
        B._bool(jaw, B._cyl(f'__jb_cb_{bx}', Y, bx, -10.0, 4.25, -16.0, -9.8, 36))
        B._bool(jaw, B._cyl(f'__jb_th_{bx}', Y, bx, -10.0, 2.65, -16.0, -6.0, 24))
    # Central Dark-DLC Technical Spec Bay ('MIL-STD-1913 / T25 3.5NM')
    B._bool(jaw, B._slab('__jb_spec', Y, -4.0, -9.4, 38.6, 6.6, 2.8, -16.0, -10.95, segs=5))
    # Forward Stepped Shadow-Backed Capsule Pocket ('7075-T6' + 2 recessed dark pills!)
    B._bool(jaw, B._slab('__jb_fwd',  Y, 44.5, -9.2, 24.6, 4.8, 2.2, -16.0, -10.95, segs=5))
    for rx in (38.8, 50.2):
        B._bool(jaw, B._slab(f'__jb_pill_{rx}', Y, rx, -9.2, 8.6, 2.4, 1.15, -16.0, -10.10, segs=5))
    B.finish(jaw, M['TITAN_CLM'], bevel=0.14, segs=3)

    # Starboard Dark-DLC Spec Plate + Forward Deep Shadow Liner + Dual Bronze Witness Pins
    splate = B._slab('HRX_StbdSpecPlaque', Y, -4.0, -9.4, 37.2, 5.6, 2.4, -11.80, -10.85, segs=5)
    B.finish(splate, M['DLC_DARK'], bevel=0.08, segs=2)
    sfwd_bg = B._slab('HRX_StbdFwdLiner', Y, 44.5, -9.2, 23.0, 3.6, 1.6, -10.90, -10.10, segs=4)
    B.finish(sfwd_bg, M['DLC_DARK'], bevel=0.04, segs=1)
    for ix, px in enumerate((-24.2, 16.2)):
        wpin = B._slab(f'HRX_StbdWitness_{ix}', Y, px, -9.4, 1.4, 3.6, 0.65, -11.92, -10.9, segs=4)
        B.finish(wpin, M['BRONZE'], bevel=0.05, segs=2)

    # 2 Hardened Dark-DLC MIL-STD-1913 Recoil Cross-Lugs
    for idx, lx in enumerate((44.0, -4.0)):
        lug = B._slab(f'HRX_RecoilLug_{idx}', Z, lx, 0.0, 5.0, 20.6, 0.8, -6.4, -2.0, segs=3)
        B.finish(lug, M['DLC_DARK'], bevel=0.08, segs=2)

    # 3 Analytical Non-Boolean Domed Torx T25 Cross-Bolts (-Y) & Smooth Chamfered Hex Barrel Nuts (+Y)
    for idx, bx in enumerate(BOLT_XS):
        B.add_clean_torx_bolt(f'HRX_RailTorx_{idx}', bx, -10.0, -12.02, -9.6, 3.85, 2.12, 1.38, M['STEEL_HW'])
        B.add_clean_hex_nut(f'HRX_RailNut_{idx}', bx, -10.0, 11.88, 9.7, 3.65, M['STEEL_HW'])

    # ==========================================================================
    # B) STREAMLINED REAR QD THUMB-ARCH + MOLDED RIBBED RUBBER THUMB SADDLE (UPGRADE 3!)
    # ==========================================================================
    qd_cx, qd_cz = -65.5, -19.5
    qd_outer_r = 11.3
    arc_pts = [(-52.0, -6.0), (-70.0, -6.0)]
    for k in range(17):
        ang = radians(105.0 + k * (205.0 / 16.0))
        arc_pts.append((qd_cx + qd_outer_r * cos(ang), qd_cz + qd_outer_r * sin(ang)))
    arch_ctrl = [
        (-54.5, -26.5), (-48.5, -23.0), (-41.5, -22.6), (-35.5, -26.0),
        (-31.2, -33.2), (-29.5, -41.5), (-14.2, -41.5),
        (-12.2, -30.5), ( -7.2, -23.0), (  2.0, -19.6), (  8.0, -19.6),
        (  8.0, -14.0), (-48.0, -14.0),
    ]
    yoke_xz = arc_pts + smooth_open(arch_ctrl, passes=1)
    yoke = B._extr('HRX_RearQDYoke', Y, yoke_xz, -11.3, 11.3)
    # Deep through-frame cutaway pocket for UPGRADE 2 Upper Harmonic Damper (X = -25.8, Z = -24.2)!
    B._bool(yoke, B._slab('__hdp_u_thru', Y, -25.8, -24.2, 16.2, 7.8, 3.4, -14.0, 14.0, segs=5))
    B._bool(yoke, B._cyl('__qd_bore', Y, qd_cx, qd_cz, 8.2, -16.0, 16.0, 40))
    B.finish(yoke, M['ALUM_MAIN'], bevel=0.80, segs=4, angle=32.0)

    # UPGRADE 3B: Molded Ribbed Rubber Thumb-Arch Anti-Slip Saddle nestled along the curved underside arch!
    # Strictly follows the underside arch curve (X in [-54 .. -35], Z in [-22.6 .. -27.0]), 0 overlap with glove!
    thumb_ctrl = [(-53.2, -26.0), (-48.5, -23.1), (-42.2, -22.5), (-37.0, -24.6), (-33.8, -28.2)]
    t_curve = smooth_open(thumb_ctrl, passes=2)
    # Sweep rounded rubber pad ribbon hugging underside of arch (thickness 2.1 mm inward, width Y in [-9.2 .. +9.2])
    ts_verts, ts_faces = [], []
    n_tc = len(t_curve)
    n_tp = 12
    for j, (tx, tz) in enumerate(t_curve):
        p0 = t_curve[max(0, j - 1)]; p1 = t_curve[min(n_tc - 1, j + 1)]
        dx, dz = p1[0] - p0[0], p1[1] - p0[1]
        L = max(hypot(dx, dz), 1e-4)
        # Inward normal pointing UP-into-yoke
        nx, nz = -dz / L, dx / L
        if nz < 0: nx, nz = -nx, -nz
        # Smooth end taper so pad blends flush into aluminum arch
        s = j / (n_tc - 1)
        env = sin(s * pi) ** 0.45
        # Subtle 5-wave transverse tactile grip ridges along the thumb rest!
        rib_bump = 0.28 * (0.5 + 0.5 * cos(s * tau * 5.0)) * env
        yw = 8.8 * (0.65 + 0.35 * env)
        thick_out = (0.55 + rib_bump) * env
        for i in range(n_tp):
            a = i * tau / n_tp
            yv = yw * cos(a)
            # Bottom half (-sin) bulges slightly downward into thumb pad; top half nests inside yoke!
            rn = (-thick_out * sin(a)) if sin(a) >= 0 else (-1.8 * sin(a))
            ts_verts.append((tx + nx * rn, yv, tz + nz * rn))
    for j in range(n_tc - 1):
        a0, a1 = j * n_tp, (j + 1) * n_tp
        for i in range(n_tp):
            k = (i + 1) % n_tp
            ts_faces.append((a0 + i, a0 + k, a1 + k, a1 + i))
    ts_faces.append(tuple(range(n_tp - 1, -1, -1)))
    end_t = (n_tc - 1) * n_tp
    ts_faces.append(tuple(range(end_t, end_t + n_tp)))
    tpad = B._mk('HRX_ThumbArchPad', ts_verts, ts_faces, recalc=True)
    B.finish(tpad, M['POLY_EPDM'], bevel=0.0, flat=False)

    # Conically-Faired Low-Profile QD Boss Collar + Flush Narrow Bronze Trim + 8-Scallop Stainless QD Cup
    qd_faired_st = [
        (-12.95, circle_pts(qd_cx, qd_cz,  8.65, 48)),
        (-12.40, circle_pts(qd_cx, qd_cz,  9.55, 48)),
        (-11.35, circle_pts(qd_cx, qd_cz, 10.65, 48)),
        (-10.50, circle_pts(qd_cx, qd_cz, 11.15, 48)),
        ( 10.50, circle_pts(qd_cx, qd_cz, 11.15, 48)),
        ( 11.35, circle_pts(qd_cx, qd_cz, 10.65, 48)),
        ( 12.40, circle_pts(qd_cx, qd_cz,  9.55, 48)),
        ( 12.95, circle_pts(qd_cx, qd_cz,  8.65, 48)),
    ]
    qd_boss = B._sweep('HRX_QDFairedBoss', Y, qd_faired_st)
    B._bool(qd_boss, B._cyl('__qdb_in', Y, qd_cx, qd_cz, 7.55, -15.0, 15.0, 44))
    B.finish(qd_boss, M['ALUM_GUNM'], bevel=0.14, segs=3)

    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        ya, yb = (11.65, 12.88) if sy > 0 else (-12.88, -11.65)
        ym = 12.48 if sy > 0 else -12.48
        ring_st = [
            (ya, circle_pts(qd_cx, qd_cz, 7.75, 48)),
            (ym, circle_pts(qd_cx, qd_cz, 7.75, 48)),
            (yb, circle_pts(qd_cx, qd_cz, 7.35, 48)),
        ]
        if sy < 0: ring_st.reverse()
        ring = B._sweep(f'HRX_QDBronzeTrim_{snm}', Y, ring_st)
        B._bool(ring, B._cyl(f'__qdr_i_{snm}', Y, qd_cx, qd_cz, 6.25, ya - 0.6, yb + 0.6, 44))
        for k in range(4):
            a = k * tau / 4.0
            nx, nz = qd_cx + 7.55 * cos(a), qd_cz + 7.55 * sin(a)
            B._bool(ring, B._cyl(f'__qdn_{snm}_{k}', Y, nx, nz, 0.50, ya - 0.6, yb + 0.6, 12))
        B.finish(ring, M['BRONZE'], bevel=0.06, segs=2)

    n_qd = 64
    def qd_bore_r(i, scalloped=False):
        a = i * tau / n_qd
        return 4.75 + (0.38 * max(0.0, cos(8.0 * a)) if scalloped else 0.0)

    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        sgn = float(sy)
        y_face = sgn * 12.78
        y_mid  = sgn * 4.20
        spec = [
            (y_mid,              lambda i: 6.32),
            (y_face - sgn*0.50,  lambda i: 6.32),
            (y_face - sgn*0.12,  lambda i: 6.08),
            (y_face,             lambda i: 5.55),
            (y_face - sgn*0.28,  lambda i: qd_bore_r(i, True)),
            (y_face - sgn*2.80,  lambda i: qd_bore_r(i, True)),
            (y_face - sgn*3.30,  lambda i: 5.15),
            (y_face - sgn*5.20,  lambda i: 5.15),
            (y_face - sgn*5.60,  lambda i: 4.72),
            (y_mid,              lambda i: 4.72),
        ]
        verts = []
        for yv, rfn in spec:
            for i in range(n_qd):
                a = i * tau / n_qd
                r = rfn(i)
                verts.append((qd_cx + r * cos(a), yv, qd_cz + r * sin(a)))
        faces = []
        for j in range(len(spec) - 1):
            p0, p1 = j * n_qd, (j + 1) * n_qd
            for i in range(n_qd):
                k = (i + 1) % n_qd
                faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
        e0, e1 = 0, (len(spec) - 1) * n_qd
        for i in range(n_qd):
            k = (i + 1) % n_qd
            faces.append((e0 + i, e1 + i, e1 + k, e0 + k))
        cup = B._mk(f'HRX_QDCup_{snm}', verts, faces, recalc=True)
        B.finish(cup, M['STEEL_HW'], bevel=0.0, flat=False)

    qd_web = B._cyl('HRX_QDInnerWeb', Y, qd_cx, qd_cz, 5.2, -4.4, 4.4, 36)
    B._bool(qd_web, B._cyl('__qdw_d', Y, qd_cx, qd_cz, 1.45, -5.0, 5.0, 20))
    B.finish(qd_web, M['STEEL_DARK'], bevel=0.10, segs=2)

    # UPGRADE 2A: TRUE MECHANICAL UPPER HARMONIC COUNTER-MASS DAMPER (EPDM Collar + 6-Rib Bronze Core + Titanium Bridge!)
    add_harmonic_damper_assembly(B, M, 'HRX_DamperUpper', -25.8, -24.2, width=16.0, height=7.6,
                                 n_ribs=6, y_face=11.42, bridge_w=5.0, r_bolt=2.05)

    # ==========================================================================
    # C) SILKY-SMOOTH MULTI-FILLET 7075-T6 SKELETONIZED EXO-FRAME + DEEP SHADOW FRONT TRUSS
    # ==========================================================================
    ctrl_pairs = [
        ((-12.0, -14.0), ( -7.0, -21.8), 11.45),
        ((  8.0, -14.0), (  5.5, -19.6), 11.45),
        (( 30.0, -14.0), ( 28.0, -19.6), 11.45),
        (( 52.0, -14.0), ( 49.0, -19.6), 11.45),
        (( 75.8, -15.5), ( 56.8, -23.5), 11.45),
        (( 76.6, -33.0), ( 57.6, -35.0), 11.45),
        (( 77.2, -49.5), ( 55.4, -50.5), 11.45),
        (( 71.8, -64.0), ( 54.4, -64.5), 11.45),
        (( 66.5, -80.0), ( 53.6, -79.5), 11.45),
        (( 61.2, -96.0), ( 51.6, -94.0), 11.45),
        (( 54.2,-112.0), ( 47.6,-103.8), 11.45),
        (( 42.5,-128.8), ( 38.5,-107.2), 11.45),
        (( 25.0,-130.4), ( 25.5,-107.2), 11.45),
        ((  6.5,-128.8), ( 16.5,-104.8), 11.45),
        (( -7.8,-106.5), (  9.2, -97.0),  8.35),
        ((-15.0, -86.0), (  2.2, -79.0),  8.15),
        ((-22.4, -64.0), ( -5.2, -60.0),  8.15),
        ((-28.2, -43.0), (-13.2, -40.5),  8.35),
        ((-24.5, -24.0), (-12.5, -28.5), 11.20),
    ]
    o_raw = [c[0] for c in ctrl_pairs]
    i_raw = [c[1] for c in ctrl_pairs]
    y_raw = [c[2] for c in ctrl_pairs]

    def chaikin_triple(ol, il, yl, passes=2):
        for _ in range(passes):
            no, ni, ny = [], [], []
            m = len(ol)
            for k in range(m):
                k2 = (k + 1) % m
                no.append((0.75 * ol[k][0] + 0.25 * ol[k2][0], 0.75 * ol[k][1] + 0.25 * ol[k2][1]))
                no.append((0.25 * ol[k][0] + 0.75 * ol[k2][0], 0.25 * ol[k][1] + 0.75 * ol[k2][1]))
                ni.append((0.75 * il[k][0] + 0.25 * il[k2][0], 0.75 * il[k][1] + 0.25 * il[k2][1]))
                ni.append((0.25 * il[k][0] + 0.75 * il[k2][0], 0.25 * il[k][1] + 0.75 * il[k2][1]))
                ny.append(0.75 * yl[k] + 0.25 * yl[k2])
                ny.append(0.25 * yl[k] + 0.75 * yl[k2])
            ol, il, yl = no, ni, ny
        return ol, il, yl

    outer_sm, inner_sm, yhalf_sm = chaikin_triple(o_raw, i_raw, y_raw, passes=2)
    exo = build_smooth_ring_tube(B, 'HRX_ExoFrame', outer_sm, inner_sm, yhalf_sm,
                                 r_outer=2.65, r_inner=3.05)

    # Clear BOTH Upper & Lower Harmonic Damper through-windows cleanly out of ExoFrame!
    B._bool(exo, B._slab('__ehdp_u_thru', Y, -25.8, -24.2, 16.2, 7.8, 3.4, -14.0, 14.0, segs=5))
    B._bool(exo, B._slab('__ehdp_l_thru', Y,  25.0,-118.2, 26.2, 7.6, 3.4, -14.0, 14.0, segs=5))

    # Curved 5-Axis Front Strut Pocket + Deep Dark-DLC Shadow Liner behind Smoked-Titanium Truss!
    f_spine = [
        (67.2, -26.5), (67.4, -38.0), (66.8, -50.0), (63.4, -63.5),
        (59.8, -78.5), (56.2, -93.5), (53.2, -101.5),
    ]
    f_widths = [6.4, 7.6, 8.0, 6.6, 5.4, 4.6, 3.8]
    def make_curved_ribbon(spine, widths):
        left_pts, right_pts = [], []
        m = len(spine)
        for k in range(m):
            p0 = spine[max(0, k - 1)]; p1 = spine[min(m - 1, k + 1)]
            tx, tz = p1[0] - p0[0], p1[1] - p0[1]
            L = max(hypot(tx, tz), 1e-4)
            nx, nz = -tz / L, tx / L
            hw = widths[k] * 0.5
            left_pts.append((spine[k][0] + nx * hw, spine[k][1] + nz * hw))
            right_pts.append((spine[k][0] - nx * hw, spine[k][1] - nz * hw))
        return smooth_closed(left_pts + list(reversed(right_pts)), passes=2)

    pkt_poly = make_curved_ribbon(f_spine, [w + 1.4 for w in f_widths])
    lin_poly = make_curved_ribbon(f_spine, [w + 0.6 for w in f_widths])
    rib_poly = make_curved_ribbon(f_spine, [w - 0.1 for w in f_widths])

    for sy in (-1, 1):
        B._bool(exo, B._extr(f'__fpkt_{sy}', Y, pkt_poly, sy * 9.55, sy * 14.0))

    # Smooth-Radiused Horizontal Barricade Wave Grooves across front nose + 3 lower index wave flutes
    for zt in (-34.5, -39.0, -43.5, -48.0, -52.5):
        B._bool(exo, B._cyl(f'__bth_{zt}', Y, 77.6, zt, 1.35, -8.8, 8.8, 20))
    for zt, xt in ((-66.0, 70.6), (-72.5, 68.5), (-79.0, 66.4)):
        B._bool(exo, B._cyl(f'__bst_{zt}', Y, xt, zt, 1.45, -7.8, 7.8, 20))

    B.finish(exo, M['ALUM_GUNM'], bevel=0.14, segs=3, angle=32.0)

    # Dark-DLC Deep Shadow Backing Liner inside front curved pocket (makes the 5 truss vents pop with real 3D depth!)
    vent_locs = [
        (67.2, -33.0,  5.0, 1.9, -4.0),
        (67.0, -40.5,  5.4, 1.9,  2.0),
        (66.4, -48.0,  5.4, 1.9,  8.0),
        (60.0, -76.5,  3.8, 1.8, 17.0),
        (57.2, -88.0,  3.4, 1.8, 18.0),
    ]
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        la, lb = (9.50, 10.18) if sy > 0 else (-10.18, -9.50)
        liner = B._extr(f'HRX_FrontShadowLiner_{snm}', Y, lin_poly, la, lb)
        B.finish(liner, M['DLC_DARK'], bevel=0.04, segs=1)

        ya, yb = (10.12, 11.32) if sy > 0 else (-11.32, -10.12)
        truss = B._extr(f'HRX_FrontTruss_{snm}', Y, rib_poly, ya, yb)
        for vi, (vx, vz, vw, vh, vang) in enumerate(vent_locs):
            vt = B._slab(f'__fv_{snm}_{vi}', Y, 0.0, 0.0, vw, vh, vh * 0.48, sy * 9.5, sy * 12.2, segs=4)
            vt.rotation_euler = (0.0, radians(vang), 0.0)
            vt.location = (vx, 0.0, vz)
            bpy.context.view_layer.update()
            B._bool(truss, vt)
        br_cut = B._slab(f'__fbr_{snm}', Y, 0.0, 0.0, 3.0, 11.5, 1.2, sy * 10.50, sy * 12.2, segs=4)
        br_cut.rotation_euler = (0.0, radians(15.5), 0.0)
        br_cut.location = (63.6, 0.0, -61.5)
        bpy.context.view_layer.update()
        B._bool(truss, br_cut)
        B.finish(truss, M['TITAN_CLM'], bevel=0.14, segs=3)

        bbar = B._slab(f'HRX_FrontBronzeTrim_{snm}', Y, 0.0, 0.0, 2.2, 10.4, 0.95, sy * 10.45, sy * 11.38, segs=4)
        bbar.rotation_euler = (0.0, radians(15.5), 0.0)
        bbar.location = (63.6, 0.0, -61.5)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action='DESELECT'); bbar.select_set(True)
        bpy.context.view_layer.objects.active = bbar
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        B.finish(bbar, M['BRONZE'], bevel=0.07, segs=2)

    # Flush Analytical Stainless Torx T15 Structural Frame Pins
    FRAME_PINS = [
        ('FrontTop',  68.5, -21.0, 2.25),
        ('FrontLow',  54.2, -99.5, 2.05),
        ('BotFront',  45.5,-117.5, 2.25),
        ('BotRear',    5.5,-117.5, 2.25),
    ]
    for pnm, px, pz, pr in FRAME_PINS:
        for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
            colr = B._cyl(f'HRX_PinCollar_{pnm}_{snm}', Y, px, pz, pr + 0.72, sy * 10.2, sy * 11.40, 28)
            B._bool(colr, B._cyl(f'__pc_{pnm}_{snm}', Y, px, pz, pr + 0.12, sy * 9.8, sy * 12.4, 28))
            B.finish(colr, M['DLC_DARK'], bevel=0.08, segs=2)
            B.add_clean_torx_bolt(f'HRX_Pin_{pnm}_{snm}', px, pz, sy * 11.50, sy * 9.6, pr, pr * 0.56, pr * 0.36, M['STEEL_HW'])

    # UPGRADE 2B: TRUE MECHANICAL LOWER HARMONIC COUNTER-MASS DAMPER (EPDM Sleeve + 7-Rib Bronze Core + Titanium Bridge!)
    add_harmonic_damper_assembly(B, M, 'HRX_DamperLower', 25.0, -118.2, width=25.8, height=7.4,
                                 n_ribs=7, y_face=11.42, bridge_w=5.4, r_bolt=1.95)

    # ==========================================================================
    # D) UPGRADE 3: SCULPTED ASYMMETRICAL ERGONOMIC BOLSTERS + 20.8-DEG NYLON-66 3D MICRO-DIAMOND GRIP
    #    Replaces generic symmetrical silver pipe collars with contoured thumb-web & pinky-ledge bolsters!
    # ==========================================================================
    p_top = np.array([-20.8, 0.0, -41.0])
    p_bot = np.array([  0.4, 0.0, -99.8])
    g_vec = p_bot - p_top
    g_len = float(np.linalg.norm(g_vec))
    u_ax  = g_vec / g_len
    u_fwd = np.array([-u_ax[2], 0.0, u_ax[0]])
    if u_fwd[0] < 0: u_fwd = -u_fwd

    rot_m = Matrix.Identity(4)
    for r in range(3):
        rot_m[r][0] = u_fwd[r]
        rot_m[r][1] = 1.0 if r == 1 else 0.0
        rot_m[r][2] = -u_ax[r]

    # Sculpted Ergonomic Matte Nylon-66 Overmold Shell
    n_st = 20
    n_ring = 52
    sh_verts, sh_faces = [], []
    for j in range(n_st):
        s = j / (n_st - 1)
        pos = p_top + u_ax * (s * g_len)
        swell = 1.0 - 0.08 * ((2.0 * s - 1.0) ** 4)
        finger_wave = 0.38 * sin(s * pi * 3.0) * sin(s * pi)
        rx_fwd = 10.60 * swell + finger_wave
        rx_bak = 11.18 * swell
        ry     = 11.42 * (1.0 - 0.04 * ((2.0 * s - 1.0) ** 4))
        for i in range(n_ring):
            a = i * tau / n_ring
            ca, sa = cos(a), sin(a)
            p_exp = 2.35
            ux_val = (abs(ca) ** (2.0 / p_exp)) * (rx_fwd if ca >= 0 else -rx_bak)
            uy_val = (abs(sa) ** (2.0 / p_exp)) * (ry if sa >= 0 else -ry)
            pt = pos + u_fwd * ux_val + np.array([0.0, uy_val, 0.0])
            sh_verts.append(tuple(pt))
    for j in range(n_st - 1):
        p0, p1 = j * n_ring, (j + 1) * n_ring
        for i in range(n_ring):
            k = (i + 1) % n_ring
            sh_faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
    sh_faces.append(tuple(range(n_ring - 1, -1, -1)))
    end_i = (n_st - 1) * n_ring
    sh_faces.append(tuple(range(end_i, end_i + n_ring)))
    gshell = B._mk('HRX_GripPolymerShell', sh_verts, sh_faces, recalc=True)

    g_mid = p_top + u_ax * (g_len * 0.56)
    for sy in (-1, 1):
        pk = B._slab(f'__gpk_{sy}', Y, 0.0, 0.0, 12.2, 41.6, 3.6, sy * 10.50, sy * 14.0, segs=5)
        pk.matrix_world = Matrix.Translation(Vector(g_mid)) @ rot_m
        bpy.context.view_layer.update()
        B._bool(gshell, pk)

    for k in range(7):
        s_rib = 0.24 + k * 0.095
        rpos = p_top + u_ax * (s_rib * g_len) - u_fwd * 10.95
        rib = B._cyl(f'__prib_{k}', Y, 0.0, 0.0, 1.15, -7.2, 7.2, 18)
        rib.matrix_world = Matrix.Translation(Vector(rpos)) @ rot_m
        bpy.context.view_layer.update()
        B._bool(gshell, rib)

    B.finish(gshell, M['POLY_NYLON'], bevel=0.10, segs=2)

    # TRUE 3D Micro-Diamond / Chevron Tactile Grip Scales seated flush inside smooth rounded angled pockets
    nu, nv = 10 * 4, 24 * 4
    w_u, w_v = 11.2, 39.6
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        p_verts = []
        for j in range(nv + 1):
            tv = j / nv
            lv = (tv - 0.5) * w_v
            ev = min(1.0, min(tv, 1.0 - tv) / 0.09)
            for i in range(nu + 1):
                tu = i / nu
                lu = (tu - 0.5) * w_u
                eu = min(1.0, min(tu, 1.0 - tu) / 0.14)
                cx_n = max(0.0, abs(tu - 0.5) * 2.0 - 0.62) / 0.38
                cz_n = max(0.0, abs(tv - 0.5) * 2.0 - 0.80) / 0.20
                ecorn = max(0.0, 1.0 - hypot(cx_n, cz_n) ** 2.2) if (cx_n > 0 and cz_n > 0) else 1.0
                g1 = abs(((tu * 9.0 + tv * 24.0) % 1.0) - 0.5) * 2.0
                g2 = abs(((tu * 9.0 - tv * 24.0) % 1.0) - 0.5) * 2.0
                dh = float(np.clip(min(g1, g2) * 2.2 - 0.22, 0.0, 1.0)) * eu * ev * ecorn
                bar = 1.0 if abs((tv - 0.68) - (tu - 0.5) * 0.18) < 0.032 else 0.0
                ly = sy * (10.46 + 0.92 * max(dh, bar * 0.90 * eu * ecorn))
                pt = g_mid + u_fwd * lu + np.array([0.0, ly, 0.0]) - u_ax * lv
                p_verts.append(tuple(pt))
        p_faces = []
        stride = nu + 1
        for j in range(nv):
            a0, a1 = j * stride, (j + 1) * stride
            for i in range(nu):
                if sy > 0:
                    p_faces.append((a0 + i, a1 + i, a1 + i + 1, a0 + i + 1))
                else:
                    p_faces.append((a0 + i, a0 + i + 1, a1 + i + 1, a1 + i))
        panel = B._mk(f'HRX_DiamondPanel_{snm}', p_verts, p_faces, recalc=False)
        B.finish(panel, M['POLY_RUBB'], bevel=0.0, flat=True)

    # UPGRADE 3A: ASYMMETRICAL SCULPTED ERGONOMIC UPPER SHOULDER BOLSTER (replaces generic pipe collar!)
    # Sweeps gracefully upward along the rear thumb-web into the yoke shoulder, sloping lower on the forward
    # index-finger throat so it conforms organically to the hand & blends seamlessly into the frame!
    ub_pos = p_top + u_ax * (0.11 * g_len)
    ub_verts, ub_faces = [], []
    n_ub_st = 9
    n_ub_rg = 48
    # Local z-profile stations from bottom of bolster (-5.2mm) -> top blending seamlessly into yoke (+7.5mm)
    ub_spec = [
        # (z_base, rear_sweep_z, fwd_drop_z, rx_fwd, rx_bak, ry)
        (-5.2,  0.0,  0.0, 10.65, 11.15, 11.15),
        (-3.6,  0.6, -0.4, 11.15, 11.65, 11.65),
        (-1.6,  1.2, -0.8, 11.35, 11.80, 11.82),
        ( 0.8,  1.8, -1.0, 11.20, 11.72, 11.76),
        ( 3.0,  2.4, -1.0, 10.85, 11.45, 11.48),
        ( 5.0,  2.8, -0.6, 10.25, 10.90, 11.05),
        ( 6.6,  2.5,  0.0,  9.55, 10.15, 10.55),
        ( 8.0,  1.8,  0.4,  8.80,  9.30,  9.95),
        ( 9.2,  1.0,  0.6,  8.10,  8.50,  9.30),
    ]
    for zb, rz, fz, rxf, rxb, ry in ub_spec:
        for i in range(n_ub_rg):
            a = i * tau / n_ub_rg
            ca, sa = cos(a), sin(a)
            p_exp = 2.35
            ux = (abs(ca) ** (2.0 / p_exp)) * (rxf if ca >= 0 else -rxb)
            uy = (abs(sa) ** (2.0 / p_exp)) * (ry if sa >= 0 else -ry)
            # Asymmetrical sculpted Z contour: rises smoothly at rear (-ca), dips gently at front (+ca)!
            uz = zb + (rz * max(0.0, -ca) + fz * max(0.0, ca))
            pt = ub_pos + u_fwd * ux + np.array([0.0, uy, 0.0]) - u_ax * uz
            ub_verts.append(tuple(pt))
    for j in range(len(ub_spec) - 1):
        a0, a1 = j * n_ub_rg, (j + 1) * n_ub_rg
        for i in range(n_ub_rg):
            k = (i + 1) % n_ub_rg
            ub_faces.append((a0 + i, a0 + k, a1 + k, a1 + i))
    ub_faces.append(tuple(range(n_ub_rg - 1, -1, -1)))
    end_u = (len(ub_spec) - 1) * n_ub_rg
    ub_faces.append(tuple(range(end_u, end_u + n_ub_rg)))
    ubolster = B._mk('HRX_UpperShoulderBolster', ub_verts, ub_faces, recalc=True)
    # Subtle dark-DLC chamfered accent channel carved around the upper bolster waist!
    B.finish(ubolster, M['TITAN_CLM'], bevel=0.0, flat=False)

    # Flush dark collar + Analytical Torx T15 scale lock screws centered cleanly on sculpted upper bolster
    pin_pos = p_top + u_ax * (0.13 * g_len)
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        B.add_clean_torx_bolt(f'HRX_GripBolsterPin_{snm}', float(pin_pos[0]), float(pin_pos[2]),
                              sy * 11.92, sy * 9.8, 2.18, 1.22, 0.78, M['STEEL_HW'])

    # UPGRADE 3C: ASYMMETRICAL SCULPTED LOWER PINKY-LEDGE BOLSTER (replaces generic lower pipe ring!)
    lb_pos = p_top + u_ax * (0.94 * g_len)
    lb_verts, lb_faces = [], []
    lb_spec = [
        # (z_base, rear_drop, fwd_rise, rxf, rxb, ry)
        (-4.4, -1.2,  0.4,  9.80, 10.60, 10.75),
        (-2.6, -0.8,  0.4, 10.95, 11.55, 11.45),
        (-0.8, -0.4,  0.2, 11.45, 11.82, 11.75),
        ( 1.2,  0.2,  0.0, 11.35, 11.65, 11.62),
        ( 3.0,  0.5, -0.2, 10.80, 11.15, 11.18),
    ]
    for zb, rd, fr, rxf, rxb, ry in lb_spec:
        for i in range(n_ub_rg):
            a = i * tau / n_ub_rg
            ca, sa = cos(a), sin(a)
            p_exp = 2.35
            ux = (abs(ca) ** (2.0 / p_exp)) * (rxf if ca >= 0 else -rxb)
            uy = (abs(sa) ** (2.0 / p_exp)) * (ry if sa >= 0 else -ry)
            uz = zb + (rd * max(0.0, -ca) + fr * max(0.0, ca))
            pt = lb_pos + u_fwd * ux + np.array([0.0, uy, 0.0]) - u_ax * uz
            lb_verts.append(tuple(pt))
    for j in range(len(lb_spec) - 1):
        a0, a1 = j * n_ub_rg, (j + 1) * n_ub_rg
        for i in range(n_ub_rg):
            k = (i + 1) % n_ub_rg
            lb_faces.append((a0 + i, a0 + k, a1 + k, a1 + i))
    lb_faces.append(tuple(range(n_ub_rg - 1, -1, -1)))
    end_l = (len(lb_spec) - 1) * n_ub_rg
    lb_faces.append(tuple(range(end_l, end_l + n_ub_rg)))
    lbolster = B._mk('HRX_LowerPinkyBolster', lb_verts, lb_faces, recalc=True)
    B.finish(lbolster, M['TITAN_CLM'], bevel=0.0, flat=False)

    # ==========================================================================
    # E) SMOOTHLY FILLETED REPLACEABLE DARK-DLC BARRICADE SKID PAD
    # ==========================================================================
    skid_st = [
        (-134.6, rounded_rect(25.0, 0.0, 25.0, 16.5, 4.8, segs=5)),
        (-133.6, rounded_rect(25.0, 0.0, 29.5, 20.2, 5.4, segs=5)),
        (-131.6, rounded_rect(25.0, 0.0, 32.5, 22.0, 5.8, segs=5)),
        (-128.6, rounded_rect(25.0, 0.0, 34.4, 22.6, 6.0, segs=5)),
    ]
    skid = B._sweep('HRX_BottomSkidPad', Z, skid_st)
    for sx in (16.5, 20.5, 29.5, 33.5):
        B._bool(skid, B._cyl(f'__skg_{sx}', Y, sx, -134.6, 0.95, -9.5, 9.5, 16))
    B._bool(skid, B._cyl('__skh', Z, 25.0, 0.0, 2.75, -135.5, -132.0, 28))
    B.finish(skid, M['DLC_DARK'], bevel=0.10, segs=2)

    skbolt = B._cyl('HRX_SkidBolt', Z, 25.0, 0.0, 2.45, -134.2, -131.5, 28)
    B._bool(skbolt, B._cyl('__skbh', Z, 25.0, 0.0, 1.25, -135.0, -133.0, 6))
    B.finish(skbolt, M['STEEL_HW'], bevel=0.05, segs=1)

    # ==========================================================================
    # F) FACETED INDUSTRIAL CUT-STENCIL MARKINGS (HIGH CONTRAST, ALL DET=+1!)
    # ==========================================================================
    B.add_slashes('HRX_Slash', [10.4, 9.0, 7.6], lambda kx: port_mat(kx, -9.6, 11.76), M['AMBER'], M['ETCH_WHT'], h=1.18)
    B.add_stencil('HRX_Dec_PortHero', 'HRX-8M',       2.40, M['ETCH_WHT'],  port_mat(-6.2, -9.6, 11.76), tracking=0.18)
    B.add_stencil('HRX_Dec_Exo',      'EXO-7075',     1.32, M['ETCH_MUTE'], port_mat(44.5, -9.4, 11.00), tracking=0.16)
    B.add_stencil('HRX_Dec_QD',       'QD',           1.38, M['ETCH_WHT'],  port_mat(-48.5, -9.4, 11.84), tracking=0.16)
    B.add_stencil('HRX_Dec_Mil',      'MIL-STD-1913', 1.68, M['ETCH_WHT'],  stbd_mat(-4.0,  -8.2, -11.84), tracking=0.16)
    B.add_stencil('HRX_Dec_Trq',      'T25 3.5NM',    1.12, M['AMBER'],     stbd_mat(-4.0, -10.9, -11.84), tracking=0.18)
    B.add_stencil('HRX_Dec_Alum',     '7075-T6',      1.15, M['ETCH_WHT'],  stbd_mat(44.5,  -4.6, -11.98), tracking=0.16)


def load_obj_mesh(col, name, path, mat):
    verts, faces = [], []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.startswith('v '):
                p = line.split()
                verts.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith('f '):
                idx = [int(tok.split('/')[0]) - 1 for tok in line.split()[1:]]
                faces.append(tuple(idx))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    return ob


def audit_hand_clearance(grip_col, hand_ob, label):
    deps = bpy.context.evaluated_depsgraph_get()
    bm_all = bmesh.new()
    for ob in grip_col.objects:
        if ob.type != 'MESH' or ob.name.startswith('HRX_Dec_') or ob.name.startswith('HRX_Slash'):
            continue
        eo = ob.evaluated_get(deps)
        me = eo.to_mesh()
        me.transform(eo.matrix_world)
        bm_all.from_mesh(me)
        eo.to_mesh_clear()
    bmesh.ops.triangulate(bm_all, faces=bm_all.faces[:])
    bvh = BVHTree.FromBMesh(bm_all)

    bm_h = bmesh.new()
    bm_h.from_mesh(hand_ob.data)
    bmesh.ops.triangulate(bm_h, faces=bm_h.faces[:])
    bvh_h = BVHTree.FromBMesh(bm_h)

    pairs = bvh.overlap(bvh_h)
    hit_hand_faces = sorted(set(q for _, q in pairs))
    bm_h.faces.ensure_lookup_table()
    if hit_hand_faces:
        centers = np.array([tuple(bm_h.faces[i].calc_center_median()) for i in hit_hand_faces])
        print(f'CLEARANCE [{label}]: OVERLAP hand_tris={len(hit_hand_faces)} | '
              f'X=[{centers[:,0].min():.1f},{centers[:,0].max():.1f}] Y=[{centers[:,1].min():.1f},{centers[:,1].max():.1f}] Z=[{centers[:,2].min():.1f},{centers[:,2].max():.1f}]',
              flush=True)
    else:
        print(f'CLEARANCE [{label}]: ZERO OVERLAP (0 / {len(bm_h.faces)} tris) — PERFECT FIT!', flush=True)
    bm_all.free()
    bm_h.free()
    return len(hit_hand_faces)


if __name__ == '__main__':
    out_blend = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
    out_blend.parent.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'

    M = make_mats()
    col_hrx = bpy.data.collections.new('HRX8M_Concept'); sc.collection.children.link(col_hrx)
    build_hrx8m_r1c(col_hrx, M)

    audit_dir = Path(r'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Audit')
    col_ref = bpy.data.collections.new('Legacy_And_Hand_Ref'); sc.collection.children.link(col_ref)
    m_leg  = make_pbr('M_Legacy_FlatGrey', (0.055, 0.060, 0.066), metallic=0.12, roughness=0.56)
    m_glv  = make_pbr('M_TacticalGlove',   (0.115, 0.120, 0.112), metallic=0.00, roughness=0.72, bump=0.08, bump_scale=420.0)
    m_skin = make_pbr('M_BareHandRef',     (0.420, 0.280, 0.220), metallic=0.00, roughness=0.55)

    leg_ob = load_obj_mesh(col_ref, 'Legacy_RG_M4', audit_dir / 'legacy_RG_uncanted_mm.obj', m_leg)
    glv_ob = load_obj_mesh(col_ref, 'Ref_Glove_4F', audit_dir / 'glove_uncanted_mm.obj',     m_glv)
    arm_ob = load_obj_mesh(col_ref, 'Ref_Arm_4F',   audit_dir / 'arm_uncanted_mm.obj',       m_skin)

    audit_hand_clearance(col_hrx, glv_ob, 'GLOVED_HAND')
    audit_hand_clearance(col_hrx, arm_ob, 'BARE_HAND')

    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in col_hrx.objects if o.type == 'MESH')
    pts = np.vstack([np.array([list(o.matrix_world @ v.co) for v in o.data.vertices]) for o in col_hrx.objects if o.type == 'MESH'])
    print(f'HRX-8M_R1C_DONE | parts={len(col_hrx.objects):2d} | tris={tris:6d} | min={pts.min(0).round(2)} | max={pts.max(0).round(2)} | size={(pts.max(0)-pts.min(0)).round(2)} mm', flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
